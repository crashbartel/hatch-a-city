# Plot expansion ("land"): map check, geometry and interfaces (owner: T2)

Worker T2 (claude-opus-5-5), 2026-11-12. Contract: `docs/THEMES_PASS.md` section 5 (land) and section 9 (ownership).
FILES ONLY: nothing was run in Studio, no Luau was executed or type-checked (no local runner). The map check and the
camera fit were run in Python (section 1, script in the appendix).

Files: new `src/shared/Land.luau`, new `src/tests/LandSpec.luau`, new `src/client/LandView.luau`, changed
`src/shared/Grid.luau`, `src/client/Placement.luau`, `src/server/PlotService.luau`, `studio/BuildWorld.luau`.

## 1. Map check: every `Tuning.LAND` level fits all six slots

Coordinates: cells are 8 studs; cell c spans plot-local studs `[8c - 32, 8c - 24)` (Grid, unchanged). Plot-local +Z is
the entrance (porch, street); z = 7 is the porch-side row, negative z is away from the street. Top row (Plots 1-3,
centres x -84 / 0 / 84, z -73) maps local (lx, lz) to world (cx + lx, -73 + lz); the bottom row (Plots 4-6, z +73) is
turned 180 degrees: world (cx - lx, 73 - lz). Obstacles are taken from `studio/BuildStreet.luau` LAYOUT and
`studio/BuildWorld.luau` (porch local z 32..46, front path x -2..2 z 46..50, entrance post block/plate local x 2.4..7.6
z 47.45..50.55, Border local x -34..34 z -34..48, shop x -179..-153 z -15..15, shop plaza x -157..-150, east landing
x 150..158, leaderboard plaza x 158..192 z -17..17, sidewalks |z| 15..23, road |z| < 15).

| Level | Price | Cells (x0..x1, z0..z1) | Plot-local studs | Cells | Gain | Strips it adds |
|---|---|---|---|---|---|---|
| 1 | 0 | 0..7, 0..7 | x -32..32, z -32..32 | 64 | - | (the Floor) |
| 2 | 400 | 0..7, -2..7 | x -32..32, z -48..32 | 80 | +16 | x 0..7, z -2..-1 |
| 3 | 1,500 | 0..7, -4..7 | x -32..32, z -64..32 | 96 | +16 | x 0..7, z -4..-3 |
| 4 | 5,000 | -1..8, -4..7 | x -40..40, z -64..32 | 120 | +24 | x -1, z -4..7 and x 8, z -4..7 |
| 5 | 15,000 | -1..8, -7..7 | x -40..40, z -88..32 | 150 | +30 | x -1..8, z -7..-5 |

World rectangles (fully expanded, level 5): Plot1 x -124..-44 z -161..-41; Plot2 x -40..40 z -161..-41; Plot3 x 44..124
z -161..-41; Plot4/5/6 the same x, z 41..161. Results:

- **Every level fits every slot. No corrected bounds are needed.**
- The land never moves toward the street (z1 stays 7): its street-side edge is the porch edge (|z| 41), 18 studs from the
  sidewalk; it never touches a front path, an entrance post, the road or a sidewalk.
- Neighbours: fully expanded land of adjacent plots is exactly **4.0 studs** apart (x -44 | -40 and 40 | 44, both rows),
  the contract minimum. That is why the side growth is one column only, and why the new `LandBorder` lip has NO x
  overhang (section 3). The rows are 82 studs apart.
- Ends of the rows: Plots 1/4 stay 38.9 studs from the shop body and 31.6 from the shop plaza; Plots 3/6 stay 41.6 from
  the leaderboard plaza and 31.6 from the east landing.
- Behind the plots nothing is built (z beyond -105 / +105 was empty; land reaches |z| 161). The ground below (baseplate
  or terrain, not built by our recipes) must reach |z| >= 163 under x -126..126: **not checked** (section 8).
- QA G4 (gap between Floors >= 20) is unchanged (Floors are not touched).

## 2. Build view / Plot view camera per level

Model: FieldOfView 70 (vertical, Roblox default), camera at plot-local `offset` looking at plot-local `target`
(Placement applies both through `World.plotOrigin(plot)`, so it hangs over the entrance side on every rotation).
Pitch kept from the shipped views (landscape atan2(46, 36) = 52 deg, portrait atan2(84, 62) = 54 deg). The four ground
corners of the unlocked area must lie in a safe box that keeps the HUD strips clear: landscape 844 x 390, x 24..820,
y 90..350 (the shipped level-1 view puts the plot at y 97..344); portrait 390 x 844, x 10..380, y 150..700. The fit takes
the smallest distance (look-at point slid -20..20 studs along z, integer offsets).

| Level | Landscape offset -> target | Screen (844 x 390) | Portrait offset -> target | Screen (390 x 844) |
|---|---|---|---|---|
| 1 | (0, 46, 40) -> (0, 0, 4) (unchanged) | x 205..639, y 97..344 | (0, 90, 86) -> (0, 0, 19) | x 10..380, y 249..482 |
| 2 | (0, 54, 41) -> (0, 0, -2) | x 236..608, y 92..350 | (0, 94, 81) -> (0, 0, 12) | x 11..379, y 230..515 |
| 3 | (0, 65, 43) -> (0, 0, -8) | x 268..576, y 90..346 | (0, 98, 75) -> (0, 0, 2) | x 10..380, y 225..561 |
| 4 | (0, 65, 43) -> (0, 0, -8) | x 230..614, y 90..346 | (0, 119, 91) -> (0, 0, 3) | x 11..379, y 249..529 |
| 5 | (0, 81, 46) -> (0, 0, -18) | x 268..576, y 91..346 | (0, 125, 82) -> (0, 0, -10) | x 10..380, y 234..578 |

- **Finding: the shipped portrait view (0, 84, 66) -> (0, 0, 4) does NOT fit the 8x8 in 390 x 844**: the two porch-side
  floor corners project to x -25 and 415 (cut by 25 px each side). Level 1 portrait therefore changes to (0, 90, 86) ->
  (0, 0, 19). Landscape level 1 is kept exactly as shipped (it fits).
- Clearance: every camera is 46..125 studs up (every built top is <= 31: shop finial 30.6, Celestial building 27 + 1).
  World xz e.g. Plot1 level 5 portrait (-84, 9) is over the road, Plot5 (0, -9): open sky. Segments from each camera to an
  11 x 11 grid of points over the unlocked ground are not blocked by the entrance post, the own Sign or the cradles.
- The table lives in `Land.CAMERA_DEFAULTS` (keyed by exact bounds). Lookup order in `Land.camera(level, T, portrait)`:
  `Tuning.LAND[level].camera.landscape/portrait` (`{offset = {x, y, z}, target = {x, y, z}}` or six numbers, if the lead
  ever adds one) -> the default table -> `Land.fitCamera(bounds, portrait)`, a Luau port of the same fit (cached), so
  changed sizes still get a framing camera without code changes.
- Placement re-frames when the level changes while the Build / Plot view is open.

## 3. World (`studio/BuildWorld.luau`)

Unchanged: `Floor` (64 x 1 x 64), `Tiles`, `Porch`, `Border`, `Items`, `Decor`, `Cradles`, `Sign`, `Spawn`,
`EntrancePost`, every attribute (`OwnerUserId`, `PlotNumber`, ...). New per plot:

- Plot attribute `LandLevel = 1`.
- `Land` (Folder; attributes `X0, X1, Z0, Z1` = `Land.maxBounds`):
  - `Level2` .. `LevelN` (Folders; attributes `Level`, `Cells` = gain, `Unlocked = false`), each holding
    `Strip1`, `Strip2`, ... (one per rectangle from `Land.strips(level)`; 8-stud cells, Y 0..1 like the Floor, anchored,
    CanCollide, **CanQuery true** for the placement ray; attributes `Level`, `X0, X1, Z0, Z1`, `OpenColor`, `LockedColor`)
    and checker `Tile` parts continuing the Floor's (x + z) even pattern (CanCollide/CanQuery false; `OpenColor`,
    `LockedColor`).
  - `LandBorder`: the white lip (Y -0.1..0.5, like `Border`) under the land beyond local z -34, 2 studs past the back
    edge, flush on the x sides (keeps the 4-stud neighbour gap).
- Built locked for everyone: ground (158, 170, 146), tiles (146, 158, 134); open = the Floor's (126, 204, 96) /
  (108, 188, 82).
- Sizes come from `ReplicatedStorage.HAC.Shared.Land` + `Tuning` (required by the recipe). Without them the recipe warns
  and builds the plots without land. Note: `require` in the command bar caches modules for the Studio session; after
  editing Tuning.LAND, restart Studio (or re-sync) before re-running BuildWorld.
- Parts: per plot 5 strips + 43 tiles + 1 lip = 49; **294 for six plots** (returned as `counts.landParts`).

## 4. Server (`src/server/PlotService.luau`)

- `PlotService.applyLand(plot, level)`: sets `LandLevel`, recolours each `Land.Level<n>` part to its `OpenColor`
  (n <= level) or `LockedColor`, sets the level folder's `Unlocked`. Server-side, so every player sees it. Writes only
  changed properties.
- `PlotService.render(player, state)` calls it first with `state.land.level` (missing -> 1).
- `release` and `clearQaPlot` reset the plot to level 1; `renderLayout(plot, layout, Joy)` takes optional
  `layout.landLevel`.
- `PlotService.landLevel(plot)` reads the attribute; `PlotService.cellCFrame` is now exposed.
- `cellCFrame` outside 0..7: `Grid.cellToLocal` is linear, so cell (0, -1) -> local (-28, 0, -36), (-1, -7) ->
  (-36, 0, -84), (8, 0) -> (36, 0, -28): items sit on the strips, through `Floor.CFrame`, on rotated plots too. The sync
  key `id@x,z` works with negative numbers.

## 5. Client

`src/client/Placement.luau`:
- `Placement.ownBounds()` = `state.land.bounds` if valid, else `Land.bounds(level)`, else the start 8x8;
  `Placement.landLevel()` = `state.land.level`, else the plot's `LandLevel`, else 1.
- Ghost validity (`free`), `moveTo`, `suggestCell` (loops the owner's bounds), and the floor-ray clamp all use them.
- The floor ray includes `Floor` and the plot's `Land` folder (locked strips too, clamped to the owned area).
- Build / Plot view camera from `Land.camera` (section 2). Placement starts `LandView` (guarded).

`src/client/LandView.luau` (owner plot only, all local):
- The next level's strips get a soft warm overlay (`LandNextGlow` in `HAC_ClientFX`) and a price sign (BillboardGui
  `HAC_LandSign`: "+16 cells" / "400 coins").
- One compact prompt `Prompts.register("land", {kind = "land", owner, anchor, getState, onActivate})`: status "+16 cells",
  action "Expand", icon "lock", target "land". The anchor is the point of the next strip nearest the player (+3 up), so
  the 16-stud prompt range works along a 64-stud strip. Hidden when fully expanded.
- After a successful purchase: a warm overlay on the new strips fades out over 0.9 s, plus guarded `Fx.play` of
  "land_unlock" when `Fx.has("land_unlock")` exists (T7), else the existing "building_land" puff. With reduced motion,
  neither plays; the ground still changes colour (server).

## 6. Interfaces

### For T3 (Rules; already mostly integrated in their working copy, checked against it)

- Shared: `Rules.init` gets `Shared.Land` (pure; requires `script.Parent.Grid`).
- Migration default: `Land.ensure(profile)` (missing / garbage `land` -> `{level = 1}`; a valid level is never lowered).
- Bounds in Place / Move / Store: `Land.inBounds(x, z, Land.level(profile, Tuning), Tuning)` (or once per action:
  `local b = Land.boundsFor(profile, Tuning)` then `Grid.inBoundsFor(x, z, b)`). Cells 0..7 are inside every level.
- `BuyLand{level, price, nonce?}`: `Land.canBuy(profile, level, Tuning)` -> (`max_level` | `not_next_level` |
  `not_enough_coins`); then `Land.price(level, Tuning)` vs `payload.price` -> `price_changed` with `{price, level}`;
  then `Land.applyPurchase(profile, level, Tuning)` (raises on anything canBuy refuses; charges once; never touches
  `lifetimeCoins`); `Land.gain(level, Tuning)` for "+n cells". Your handler matches this.
- PublicState: `land = Land.publicView(profile, Tuning)` -> `{level, bounds = {x0, x1, z0, z1}, max, next = {level,
  price, gain}?}`. Placement and LandView read `state.land.level`, `state.land.bounds`, `state.land.next` (nil = fully
  expanded); PlotService reads `state.land.level`.
- Scoring / wishes: `Grid.neighbours(x, z, bounds?)` takes bounds now (omitted = start 8x8, the old behaviour).
- Test runner: add `LandSpec` (`require(LandSpec)(Shared)` with `Shared.Land`, `Grid`, `Tuning`) to `studio/RunTests.luau`
  (T8 owns it).

### For T1 (Hud: confirm dialog)

- `LandView.setConfirmHandler(function(offer) ... end)`: called when the player activates "Expand". (`LandView.requested`
  fires as well.) Without a handler, LandView warns once and nothing opens.
- `LandView.offer()` -> `{level?, price?, gain, coins, canBuy, reason?, current, max, text, short, priceText}`;
  `text` = "Unlock +16 cells for 400 coins?", `short` = "+16 cells", `priceText` = "400 coins" (thousands with commas).
  `reason`: `"max_level"` / `"not_enough_coins"` / `"busy"` / nil. Show the price AND the area before confirming.
- `LandView.buy(nonce?)` YIELDS and returns the reply `{ok, err?, state?, result?, friendly?}`. Disable the confirm
  button while `LandView.pending` (listen to `LandView.changed`). A lost reply is retried once with the same nonce
  inside `buy`. `price_changed`: the new offer arrives in `reply.state`; re-read `LandView.offer()` and ask again.
- `LandView.friendly(err)` gives the preset words ("All land unlocked", "Not enough coins yet", "Price changed", ...).
  `State.friendly` has no land words (State is T1's: add them there if you prefer).
- Where the prompt's button sits: `Prompts.anchorOf("land")`, target tag "land".

### For the lead (Game wiring, build order)

- `Game.luau`: the BuyEgg nonce replay must also cover BuyLand: `local nonce = if action == "BuyEgg" or action ==
  "BuyLand" then payload.nonce else nil`, and save at once on BuyLand (T3's handler returns `grant = true`, so the
  existing `if res.grant or action == "BuyEgg"` already saves). Nothing else: `push` -> `PlotService.render` applies
  the land colours from `state.land`.
- Main: `Rules.init(Shared)` needs `Shared.Land` (T3 asserts it).
- Studio build order: sync `src` (so `ReplicatedStorage.HAC.Shared.Land` and `Tuning` exist), then
  `BuildWorld({assets = false})`, then `BuildStreet`. Check `counts.landParts == 294` and no "[HAC] BuildWorld" warning.
- Callers of the old 8x8 helpers that still assume the start area (file:line, current tree):

| Caller | Owner | What to switch |
|---|---|---|
| `src/shared/Wishes.luau:290-292` (cell loop over `GRID_SIZE`) | T3 | loop the land bounds if it must see bought cells |
| `src/client/World.luau:1287-1288` `plotAtCharacter` (floor + porch box) | T7 | include `plot.Land` attributes `X0..Z1` (studs = 8c - 32): a player on bought land counts as "not on a plot" (Hud `:2587`, `:2826` use it) |
| `src/client/World.luau:1423-1425` `plotDistance` (beacon) | T7 | same box |
| `src/tests/SharedSpec.luau:115-124`, `:458`, `:477`, `:526` | T3 | still valid (old meaning kept); switch `:526` if fixtures place bought cells |
| `studio/QA_Neighborhood.luau:100`, `:1544` (`localToCell`), `:1519-1549` | T8 | maths unchanged; see section 7 |
| `src/server/Rules.luau` (bounds), `src/shared/Joy.luau` | T3 | already switched in the working copy |

## 7. Expected changes in `QA_Neighborhood.geometry()` (and the client camera checks)

- Still pass: Floor 64 x 1 x 64, Tiles, Porch, Spawn, entrance post, G4 gaps (Floors unchanged), shared
  `Grid.cellToLocal(0, 0) = (-28, 0, -28)`, corner-cell round trips, zoneA clearance (the own Land is inside the plot model; zoneA spans
  local x -34..34, a neighbour's land starts 44 studs from this plot's centre).
- New checks worth adding: each plot has `Land` with `Level2..Level5`; strips match `Land.strips`; neighbour Land gap
  >= 4; `LandLevel` attribute = owner's level; locked colours on a free plot.
- Client camera block (C1..C8, lines ~1506-1549): C4 "camera looks at the plot centre within 10 deg" holds at level 1
  (landscape unchanged; portrait now targets (0, 0, 19): ~7 deg off the centre) but NOT at higher levels (the target
  moves to the unlocked area's centre): compare against `Land.camera(level).target` instead. C5 corners and C8
  (64 visible cells hit the Floor) are level-1 checks; at level >= 2 include the `Land` strips in the ray filter and
  loop `Land.bounds(level)`.
- Build view clearance probe (`BUILD_VIEW` offsets, ~line 462): use the per-level table (section 2).

## 8. Not verified (nothing was run)

- No Luau was executed or type-checked (strict-mode warnings are possible in `Land.luau`, `Grid.luau`, `LandSpec.luau`).
  `LandSpec` has not run.
- Camera numbers are from the Python model (FOV 70, pitch/safe boxes above); the real HUD rectangles, the Roblox top-bar
  inset and real phones were not measured. The old portrait clipping is a computed finding.
- BuildWorld land parts, colours and the lip were not built or looked at; the ground under |z| up to 163 was not checked.
- Placement ray over the strips, clamping, the prompt anchor following the player, the price sign size/legibility,
  the accent fade, the Fx fallback name, and `UI.label` styling on a BillboardGui: code-read only.
- Game nonce replay for BuyLand is a lead change (not made here).

## Appendix A: map-check output (python land_mapcheck.py)

```
== land rectangles (world studs x0..x1, z0..z1) ==
P1 L1 cells x0..7 z0..7 local x-32..32 z-32..32 world x-116..-52 z-105..-41  nearest land_max_2 12.00  OK
P1 L2 cells x0..7 z-2..7 local x-32..32 z-48..32 world x-116..-52 z-121..-41  nearest land_max_2 12.00  OK
P1 L3 cells x0..7 z-4..7 local x-32..32 z-64..32 world x-116..-52 z-137..-41  nearest land_max_2 12.00  OK
P1 L4 cells x-1..8 z-4..7 local x-40..40 z-64..32 world x-124..-44 z-137..-41  nearest land_max_2 4.00  OK
P1 L5 cells x-1..8 z-7..7 local x-40..40 z-88..32 world x-124..-44 z-161..-41  nearest land_max_2 4.00  OK
P2 L1 cells x0..7 z0..7 local x-32..32 z-32..32 world x-32..32 z-105..-41  nearest land_max_1 12.00  OK
P2 L2 cells x0..7 z-2..7 local x-32..32 z-48..32 world x-32..32 z-121..-41  nearest land_max_1 12.00  OK
P2 L3 cells x0..7 z-4..7 local x-32..32 z-64..32 world x-32..32 z-137..-41  nearest land_max_1 12.00  OK
P2 L4 cells x-1..8 z-4..7 local x-40..40 z-64..32 world x-40..40 z-137..-41  nearest land_max_1 4.00  OK
P2 L5 cells x-1..8 z-7..7 local x-40..40 z-88..32 world x-40..40 z-161..-41  nearest land_max_1 4.00  OK
P3 L1 cells x0..7 z0..7 local x-32..32 z-32..32 world x52..116 z-105..-41  nearest land_max_2 12.00  OK
P3 L2 cells x0..7 z-2..7 local x-32..32 z-48..32 world x52..116 z-121..-41  nearest land_max_2 12.00  OK
P3 L3 cells x0..7 z-4..7 local x-32..32 z-64..32 world x52..116 z-137..-41  nearest land_max_2 12.00  OK
P3 L4 cells x-1..8 z-4..7 local x-40..40 z-64..32 world x44..124 z-137..-41  nearest land_max_2 4.00  OK
P3 L5 cells x-1..8 z-7..7 local x-40..40 z-88..32 world x44..124 z-161..-41  nearest land_max_2 4.00  OK
P4 L1 cells x0..7 z0..7 local x-32..32 z-32..32 world x-116..-52 z41..105  nearest land_max_5 12.00  OK
P4 L2 cells x0..7 z-2..7 local x-32..32 z-48..32 world x-116..-52 z41..121  nearest land_max_5 12.00  OK
P4 L3 cells x0..7 z-4..7 local x-32..32 z-64..32 world x-116..-52 z41..137  nearest land_max_5 12.00  OK
P4 L4 cells x-1..8 z-4..7 local x-40..40 z-64..32 world x-124..-44 z41..137  nearest land_max_5 4.00  OK
P4 L5 cells x-1..8 z-7..7 local x-40..40 z-88..32 world x-124..-44 z41..161  nearest land_max_5 4.00  OK
P5 L1 cells x0..7 z0..7 local x-32..32 z-32..32 world x-32..32 z41..105  nearest land_max_4 12.00  OK
P5 L2 cells x0..7 z-2..7 local x-32..32 z-48..32 world x-32..32 z41..121  nearest land_max_4 12.00  OK
P5 L3 cells x0..7 z-4..7 local x-32..32 z-64..32 world x-32..32 z41..137  nearest land_max_4 12.00  OK
P5 L4 cells x-1..8 z-4..7 local x-40..40 z-64..32 world x-40..40 z41..137  nearest land_max_4 4.00  OK
P5 L5 cells x-1..8 z-7..7 local x-40..40 z-88..32 world x-40..40 z41..161  nearest land_max_4 4.00  OK
P6 L1 cells x0..7 z0..7 local x-32..32 z-32..32 world x52..116 z41..105  nearest land_max_5 12.00  OK
P6 L2 cells x0..7 z-2..7 local x-32..32 z-48..32 world x52..116 z41..121  nearest land_max_5 12.00  OK
P6 L3 cells x0..7 z-4..7 local x-32..32 z-64..32 world x52..116 z41..137  nearest land_max_5 12.00  OK
P6 L4 cells x-1..8 z-4..7 local x-40..40 z-64..32 world x44..124 z41..137  nearest land_max_5 4.00  OK
P6 L5 cells x-1..8 z-7..7 local x-40..40 z-88..32 world x44..124 z41..161  nearest land_max_5 4.00  OK
P1 max land vs shop 38.9, shop plaza 31.6, lb plaza 203.4, east landing 194.8, N/S sidewalk 18.0
P2 max land vs shop 116.0, shop plaza 111.5, lb plaza 120.4, east landing 111.5, N/S sidewalk 18.0
P3 max land vs shop 198.7, shop plaza 194.8, lb plaza 41.6, east landing 31.6, N/S sidewalk 18.0
P4 max land vs shop 38.9, shop plaza 31.6, lb plaza 203.4, east landing 194.8, N/S sidewalk 18.0
P5 max land vs shop 116.0, shop plaza 111.5, lb plaza 120.4, east landing 111.5, N/S sidewalk 18.0
P6 max land vs shop 198.7, shop plaza 194.8, lb plaza 41.6, east landing 31.6, N/S sidewalk 18.0
neighbour gaps (max land):  [4.0, 4.0, 4.0, 4.0, 82.0]
ALL LEVELS FIT: True

== baseline (current Placement offsets) at level 1 ==
landscape (0, 46, 40) fits [(311, 97), (205, 344), (533, 97), (639, 344)]
portrait (0, 84, 66) DOES NOT FIT [(42, 283), (-25, 577), (348, 283), (415, 577)]

== solved camera table (plot-local studs; camera = offset, look-at = target) ==
L1 landscape offset (0, 46, 40) target (0, 0, 4) screen x 205..639 y 97..344 fits
L1 portrait  offset (0, 90, 86) target (0, 0, 19) screen x 10..380 y 249..482 fits
L2 landscape offset (0, 54, 41) target (0, 0, -2) screen x 236..608 y 92..350 fits
L2 portrait  offset (0, 94, 81) target (0, 0, 12) screen x 11..379 y 230..515 fits
L3 landscape offset (0, 65, 43) target (0, 0, -8) screen x 268..576 y 90..346 fits
L3 portrait  offset (0, 98, 75) target (0, 0, 2) screen x 10..380 y 225..561 fits
L4 landscape offset (0, 65, 43) target (0, 0, -8) screen x 230..614 y 90..346 fits
L4 portrait  offset (0, 119, 91) target (0, 0, 3) screen x 11..379 y 249..529 fits
L5 landscape offset (0, 81, 46) target (0, 0, -18) screen x 268..576 y 91..346 fits
L5 portrait  offset (0, 125, 82) target (0, 0, -10) screen x 10..380 y 234..578 fits

== camera clearance (world camera position per slot; occluders between camera and land) ==
L1 landscape cam y 46 world xz P1 (-84, -33) P5 (0, 33); above all built tops (<= 31)? True; occluders: none
L1 portrait  cam y 90 world xz P1 (-84, 13) P5 (0, -13); above all built tops (<= 31)? True; occluders: none
L2 landscape cam y 54 world xz P1 (-84, -32) P5 (0, 32); above all built tops (<= 31)? True; occluders: none
L2 portrait  cam y 94 world xz P1 (-84, 8) P5 (0, -8); above all built tops (<= 31)? True; occluders: none
L3 landscape cam y 65 world xz P1 (-84, -30) P5 (0, 30); above all built tops (<= 31)? True; occluders: none
L3 portrait  cam y 98 world xz P1 (-84, 2) P5 (0, -2); above all built tops (<= 31)? True; occluders: none
L4 landscape cam y 65 world xz P1 (-84, -30) P5 (0, 30); above all built tops (<= 31)? True; occluders: none
L4 portrait  cam y 119 world xz P1 (-84, 18) P5 (0, -18); above all built tops (<= 31)? True; occluders: none
L5 landscape cam y 81 world xz P1 (-84, -27) P5 (0, 27); above all built tops (<= 31)? True; occluders: none
L5 portrait  cam y 125 world xz P1 (-84, 9) P5 (0, -9); above all built tops (<= 31)? True; occluders: none
```

## Appendix B: the script

```python
# Hatch a City: land map check (T2). Mirrors studio/BuildWorld.luau + studio/BuildStreet.luau numbers.
import math, itertools
CELL=8; HALF=32
LAND=[(0,(0,7,0,7)),(400,(0,7,-2,7)),(1500,(0,7,-4,7)),(5000,(-1,8,-4,7)),(15000,(-1,8,-7,7))]
SLOTS=[(1,-84,-73,0),(2,0,-73,0),(3,84,-73,0),(4,-84,73,180),(5,0,73,180),(6,84,73,180)]
def local_rect(b):
    x0,x1,z0,z1=b
    return (x0*CELL-HALF,(x1+1)*CELL-HALF,z0*CELL-HALF,(z1+1)*CELL-HALF)
def to_world(slot,lx,lz):
    _,cx,cz,rot=slot
    return (cx+lx,cz+lz) if rot==0 else (cx-lx,cz-lz)
def world_rect(slot,lr):
    a=to_world(slot,lr[0],lr[2]); b=to_world(slot,lr[1],lr[3])
    return (min(a[0],b[0]),max(a[0],b[0]),min(a[1],b[1]),max(a[1],b[1]))
def sep(a,b):  # rect separation (0 if touching, negative = overlap depth)
    dx=max(b[0]-a[1],a[0]-b[1]); dz=max(b[2]-a[3],a[2]-b[3])
    if dx<0 and dz<0: return max(dx,dz)
    return math.hypot(max(dx,0),max(dz,0))
# fixed world obstacles (x0,x1,z0,z1)
OBS={'road':(-150,150,-15,15),'sidewalk_N':(-150,150,-23,-15),'sidewalk_S':(-150,150,15,23),
     'east_landing':(150,158,-23,23),'shop_body+awning':(-179,-153,-15,15),'shop_plaza':(-157,-150,-23,23),
     'lb_plaza':(158,192,-17,17)}
for s in SLOTS:
    n=s[0]
    OBS[f'frontpath_{n}']=world_rect(s,(-2,2,46,50))
    OBS[f'porch_{n}']=world_rect(s,(-32,32,32,46))
    OBS[f'entrancepost_{n}']=world_rect(s,(2.4,7.6,47.45,50.55))
maxb=LAND[-1][1]
print("== land rectangles (world studs x0..x1, z0..z1) ==")
worst={}
ok=True
for s in SLOTS:
    for lv,(price,b) in enumerate(LAND,1):
        lr=local_rect(b); wr=world_rect(s,lr)
        cand=dict(OBS)
        for o in SLOTS:
            if o[0]!=s[0]:
                cand[f'land_max_{o[0]}']=world_rect(o,local_rect(maxb))
                cand[f'border_{o[0]}']=world_rect(o,(-34,34,-34,48))
        mins=sorted(((sep(wr,r),k) for k,r in cand.items()))
        d,k=mins[0]
        # neighbour land needs >= 4 studs; the OWN porch is the land's z1 edge by design (touching, 0, allowed);
        # everything else must not touch (> 0)
        own=f'porch_{s[0]}'
        bad=[(round(dd,2),kk) for dd,kk in mins if (dd<4 if kk.startswith('land_max') else (dd<0 if kk==own else dd<=0))]
        mins=[m for m in mins if m[1]!=own]; d,k=mins[0]
        if bad: ok=False
        print(f"P{s[0]} L{lv} cells x{b[0]}..{b[1]} z{b[2]}..{b[3]} local x{lr[0]}..{lr[1]} z{lr[2]}..{lr[3]} world x{wr[0]}..{wr[1]} z{wr[2]}..{wr[3]}  nearest {k} {d:.2f}  {'OK' if not bad else 'FAIL '+str(bad)}")
    # specific: shop/plaza for end plots
for s in SLOTS:
    wr=world_rect(s,local_rect(maxb))
    print(f"P{s[0]} max land vs shop {sep(wr,OBS['shop_body+awning']):.1f}, shop plaza {sep(wr,OBS['shop_plaza']):.1f}, lb plaza {sep(wr,OBS['lb_plaza']):.1f}, east landing {sep(wr,OBS['east_landing']):.1f}, N/S sidewalk {min(sep(wr,OBS['sidewalk_N']),sep(wr,OBS['sidewalk_S'])):.1f}")
print("neighbour gaps (max land): ", [round(sep(world_rect(a,local_rect(maxb)),world_rect(b,local_rect(maxb))),2) for a,b in [(SLOTS[0],SLOTS[1]),(SLOTS[1],SLOTS[2]),(SLOTS[3],SLOTS[4]),(SLOTS[4],SLOTS[5]),(SLOTS[0],SLOTS[3])]])
print("ALL LEVELS FIT:",ok)

# ---------- camera ----------
FOV=70
def proj(cam,tgt,P,W,H):
    f=[tgt[i]-cam[i] for i in range(3)];n=math.sqrt(sum(a*a for a in f));f=[a/n for a in f]
    r=[-f[2],0,f[0]];n=math.hypot(r[0],r[2]);r=[a/n for a in r]
    u=[r[1]*f[2]-r[2]*f[1],r[2]*f[0]-r[0]*f[2],r[0]*f[1]-r[1]*f[0]]
    d=[P[i]-cam[i] for i in range(3)]
    zf=sum(d[i]*f[i] for i in range(3)); xr=sum(d[i]*r[i] for i in range(3)); yu=sum(d[i]*u[i] for i in range(3))
    t=math.tan(math.radians(FOV/2)); a=W/H
    if zf<=1: return (-1e9,-1e9,zf)
    return W/2*(1+xr/zf/(t*a)), H/2*(1-yu/zf/t), zf
# safe screen boxes (px): HUD top strip / bottom confirm bar or tray stay clear of the land
VIEWS={'landscape':dict(W=844,H=390,safe=(24,820,90,350),pitch=math.atan2(46,36)),
       'portrait':dict(W=390,H=844,safe=(10,380,150,700),pitch=math.atan2(84,62))}
def corners(lr): return [(x,0,z) for x in (lr[0],lr[1]) for z in (lr[2],lr[3])]
def fits(cam,tgt,lr,v):
    W,H=v['W'],v['H'];sx0,sx1,sy0,sy1=v['safe']
    pts=[proj(cam,tgt,p,W,H) for p in corners(lr)]
    if any(p[2]<=1 for p in pts): return False,pts
    return all(sx0<=p[0]<=sx1 and sy0<=p[1]<=sy1 for p in pts),pts
print("\n== baseline (current Placement offsets) at level 1 ==")
for name,off in [('landscape',(0,46,40)),('portrait',(0,84,66))]:
    f,pts=fits(off,(0,0,4),local_rect(LAND[0][1]),VIEWS[name])
    print(name,off,'fits' if f else 'DOES NOT FIT', [(round(p[0]),round(p[1])) for p in pts])
TABLE={}
print("\n== solved camera table (plot-local studs; camera = offset, look-at = target) ==")
for lv,(price,b) in enumerate(LAND,1):
    lr=local_rect(b); cx=(lr[0]+lr[1])/2; cz=(lr[2]+lr[3])/2
    for name,v in VIEWS.items():
        best=None
        if lv==1 and name=='landscape':
            best=(0,(0,46,40),(0,0,4))  # keep the shipped, playtested landscape view at level 1 (it fits)
        for shift10 in range(-200,201,5):
            tz=cz+shift10/10
            for dist in range(30,400):
                cam=(cx,dist*math.sin(v['pitch']),tz+dist*math.cos(v['pitch']))
                camr=(round(cam[0]),round(cam[1]),round(cam[2])); tgt=(round(cx),0,round(tz))
                f,_=fits(camr,tgt,lr,v)
                if f:
                    if best is None or dist<best[0]: best=(dist,camr,tgt)
                    break
            if best and best[0]==0: break
        dist,camr,tgt=best
        f,pts=fits(camr,tgt,lr,v)
        TABLE[(lv,name)]=(camr,tgt)
        xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
        print(f"L{lv} {name:9s} offset {camr} target {tgt} screen x {min(xs):.0f}..{max(xs):.0f} y {min(ys):.0f}..{max(ys):.0f} {'fits' if f else 'NO'}")
# camera clearance: world camera position per slot, and occlusion of the plot by the entrance post / own sign
def seg_hits_box(p,q,box):
    (x0,x1,y0,y1,z0,z1)=box; t0,t1=0.0,1.0
    for i,(lo,hi) in enumerate([(x0,x1),(y0,y1),(z0,z1)]):
        d=q[i]-p[i]
        if abs(d)<1e-9:
            if p[i]<lo or p[i]>hi: return False
        else:
            a=(lo-p[i])/d; b=(hi-p[i])/d
            if a>b: a,b=b,a
            t0=max(t0,a); t1=min(t1,b)
            if t0>t1: return False
    return True
LOCAL_BOXES={'EntrancePost':(2.4,7.6,-1,7.6,47.45,50.55),'Sign':(-32,-26,0,6.2,42.5,43.5),
             'Cradles':(-11.3,11.3,0,1.5,34.7,39.3)}
print("\n== camera clearance (world camera position per slot; occluders between camera and land) ==")
for (lv,name),(cam,tgt) in TABLE.items():
    lr=local_rect(LAND[lv-1][1]); occl=set()
    for i in range(11):
        for j in range(11):
            p=(lr[0]+(lr[1]-lr[0])*i/10,0.05,lr[2]+(lr[3]-lr[2])*j/10)
            for k,bx in LOCAL_BOXES.items():
                if seg_hits_box(cam,p,bx): occl.add(k)
    ws=[tuple(round(c) for c in to_world(s,cam[0],cam[2])) for s in SLOTS]
    print(f"L{lv} {name:9s} cam y {cam[1]} world xz P1 {ws[0]} P5 {ws[4]}; above all built tops (<= 31)? {cam[1]>31}; occluders: {sorted(occl) or 'none'}")
```
