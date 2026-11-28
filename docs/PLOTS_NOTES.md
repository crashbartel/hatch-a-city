# Plots, spawns, ownership and wayfinding (owner: N2)

Worker N2 (claude-opus-5-5), 2026-11-12. Contract: `docs/NEIGHBORHOOD.md`. Fix list: N3's
`evidence/2026-11-12/neighborhood/qa_static_baseline.txt`. Street and shop: N1's `studio/BuildStreet.luau` (not changed).

## 1. How saves identify plots (checked before touching assignment)

**A save holds plot-local cells only. Nothing in a profile names a plot, a slot or a world position.**

| Evidence | What it shows |
|---|---|
| `src/server/Rules.luau:345` (`Rules.newProfile`) | `plot = { items = {}, decor = {} }`. Each entry is `{id, x, z, r}`: a cell 0..7 on the 8x8 grid plus a quarter-turn |
| `src/server/Rules.luau:843` (`Rules.migrate`) | fills fields added after v1; no plot / slot field is added |
| `src/server/Profiles.luau:32`, `:60`, `:126` | the profile is loaded and saved by `player.UserId` only |
| `src/server/Store.luau:62`, `:73` | DataStore key `"u_" .. userId` (opt-in dev backend; the in-memory store is what runs here) |
| `src/server/Fixtures.luau:35`, `:57`, `:101`, `:145`, `:195` | every saved fixture has the same `plot = {items, decor}` shape and no plot number |
| `src/server/PlotService.luau:157` (`assign`) | the slot is picked at join time (first free), never read from the save |

Things that *look* like slots but are not plot slots: `profile.cradles.slots` (the 3 egg cradles on the porch) and
`Sign.MapleLane` (a world attribute rewritten from `state.goals` on every render). Nothing stores a slot.
Consequence: a returning player can land in any slot; `PlotService.render` maps cells through `Floor.CFrame`, so the city is
identical in plot-local space and correct in world space on rotated plots (verified in section 6).

## 2. Final coordinates (built by `studio/BuildWorld.luau`)

All plot maths goes through `Floor.CFrame` (plot centre = `Floor.CFrame * (0, 0.5, 0)`); plot-local +Z is the entrance.

| Plot | Centre (x, z) | Rotation about Y | Entrance faces | Porch (world) | Entrance post (plot-local) |
|---|---|---|---|---|---|
| Plot1 / 2 / 3 | (-84 / 0 / 84, -73) | 0 | +Z | z -41 .. -27 | (3.5, z 49) |
| Plot4 / 5 / 6 | (-84 / 0 / 84, +73) | 180 deg | -Z | z +41 .. +27 | (3.5, z 49) |
| MayorPlot | (215, 0) | -90 deg | -X | x 183 .. 169 | (3.5, z 49) |

- Floor 64 x 1 x 64, top Y 1.0. Porch 64 x 1 x 14 at plot-local z 32..46, top **Y 1.0**, ends at **|z| = 27** (rows) and
  **x = 169** (Mayor): exactly N1's `LAYOUT.plots.porchTopY / porchEndZ` and `LAYOUT.mayor.x0`. N1's numbers were right, so
  `BuildStreet.luau` is unchanged.
- Attributes: `PlotNumber` 1..6 on Plot1..Plot6 (`BuildWorld.luau:333-343`); MayorPlot `IsMayor = true`, `OwnerUserId = "mayor"`
  (`:346-348`).
- Spawn part: plot-local (-9, 1.1, z 40), looking into the plot (`:275`). Arrival = `Spawn * (4.5, 3, 5)` = plot-local
  (-4.5, z 45): **on the porch** (32..46) between Cradles 1 and 2, facing the cradles (was z 48, on the Border lip beside the
  front path). Same spot on every plot, any rotation.
- Entrance post `EntrancePost` (`BuildWorld.luau:283`): pole + `NamePlate` (blank SurfaceGui `OwnerName` on both faces; every
  client writes the owner's display name) + `NumberBoard` (preset number "1".."6", "Mayor" on the Mayor plot, both faces; the
  Mayor plate is preset "Mayor's street"). It stands on the ground beside the front path between the porch edge and the
  sidewalk, top at Y 4.9: a first version on the porch at Y 9 hid Cradle 3 from the default camera on join, so it was moved
  and lowered.
- Stock `SpawnLocation`: transparent, non-colliding, parked at (-200, 0.5, 0) behind the shop (`:357`).
- World part count: `HAC_World` 826 descendants (plots + Mayor 505, street + shop 299 parts + guis).

## 3. Mayor marker design

The old sentinel `OwnerUserId = -1` is the UserId of Studio Local Server Player1. New design:

- `Rules.MAYOR = "mayor"` (`src/server/Rules.luau:39`): a **string**. Real UserIds are positive numbers, Local Server ids are
  -1, -2, ...; a string can never equal either. It is the Mayor's React / Visit / VisitWave target (`isVisitTarget`, `:327`;
  `Visit` returns `target = "mayor"`; `VisitWave` `:702`).
- MayorPlot carries `IsMayor = true` and `OwnerUserId = "mayor"` (set by BuildWorld and again by `PlotService.renderMayor`,
  `PlotService.luau:336-337`). The client sends that owner value as the React target, so QA's "React with targetUserId =
  MayorPlot.OwnerUserId" works.
- `-1` is now just a player id: refused unless such a player is in this server, then it is that player (RulesSpec).
- Reacted broadcast target for the Mayor is `Rules.MAYOR` (`Game.luau:135`), so no client takes it as a reaction to itself.
- fakeReact's SIMULATED sender id is `0` (`Game.luau:299`, `:355`): never a UserId, so it can't look like Local Server Player2.
- QA fills keep their `<= -1000` ids (never a Local Server id).

## 4. Orientation / wayfinding fixes (file:line, before -> after)

| Finding (baseline) | Fix |
|---|---|
| `BuildWorld.luau:277` 4 unrotated plots | 6 plots from a `LAYOUT` table, bottom row `CFrame.Angles(0, pi, 0)`, `PlotNumber` (`:333-343`) |
| `BuildWorld.luau:282` Mayor at (0, -160), owner -1 | (215, 0), turned -90 deg, `IsMayor`, owner `"mayor"` (`:346-348`) |
| `BuildWorld.luau:291` stock spawn at (-57, 3, 23) (now on the south sidewalk) | (-200, 0.5, 0) behind the shop (`:357`) |
| `PlotService.luau:130` sort by Name | `PlotService.plots()` sorts by `PlotNumber` (`:133`); `assign` = first free by number (`:157`) |
| `PlotService.luau:305` Mayor owner -1 | `IsMayor` + string marker (`:336-337`) |
| arrival at plot-local z 48 (Border lip, beside the path) | Spawn moved to z 40, arrival z 45 on the porch (`BuildWorld.luau:275`, comment `PlotService.luau:262-267`) |
| `Game.luau:135/216/221` -1 Mayor | `Rules.MAYOR` |
| `Game.luau:352` fake sender -2 | `SIMULATED_SENDER = 0` |
| `Rules.luau:36/37/324/690` -1 | `MAYOR = "mayor"`; no `"mayor" -> -1` conversion any more |
| `RulesSpec.luau:646-660` | updated + 16 new checks (section 6) |
| `Placement.luau:139-142` Build/Plot view camera in world axes | `origin:PointToWorldSpace(offset)` looking at `origin:PointToWorldSpace((0, 0, 4))` (`Placement.luau:143-144`): entrance side on every rotation |
| `Placement.luau:234` Free/Taken mark +Z in world | `plotOrigin:VectorToWorldSpace((0, 0, 4.5))` (`Placement.luau:243`) |
| `Hud.luau:2266/2272/2430` `MAYOR_ID = -1` | `MAYOR = "mayor"` (`Hud.luau:2290`); `checkVisiting` uses `IsMayor` (`:2558`); VisitWave sends `v.ownerId` |
| `Hud.luau:2292` `id > 0` drops negative ids | Visit list built from `Players:GetPlayers()` (`Hud.luau:2320-2340`), any id sign, sorted by plot number |
| `Hud.luau:2339` cut at 16 bytes | rows read `Plot n · DisplayName`; names cut by characters (`World.shortName`, `World.luau:1215`), ellipsis only past 20 |
| `World.luau:841` owner -> Player on the Mayor | number check first (`World.luau:842`) |
| `World.luau:1202` plot zone to local z 52 (2 studs onto the sidewalk) | z <= 50 (porch + front path), `World.luau:1204` |
| (found in Play) after a Visit the camera kept its old yaw: on the bottom row it looked at the street | `World.cameraBehindCharacter()` (`World.luau:1353`), called 0.15 s after a successful Visit (`Hud.luau:2355`) |

Wayfinding added (all client, chat-free, preset words only):
- Entrance post name plate: every client writes the owner's display name (`applyPlate`, `World.luau:1229`; on track and
  re-checked at 1 Hz, `:1474`, because a post can replicate after its owner attribute).
- "Your plot" marker, owner only: `YourPlotBeacon` (soft warm neon column over the porch, client-only part in
  `HAC_ClientFX`) + `YourPlotMarker` (screen pin: home icon + "Your plot") (`updateMarker`, `World.luau:1302`). Shown for 10 s
  after the own plot is assigned (and again when it changes), and whenever the character is more than 40 studs from the
  floor+porch rectangle. Hidden while the camera is scripted (Build / Plot view). Far away the column grows to 60 studs and
  the tag rides on top, above the own cradle panels (which stay pinned over the porch from far). Reduced motion: the tag
  does not bob (checked: pin Y constant with `reducedMotion = true`, +-2 px bob with it off).
- Home button unchanged (react bar while visiting, and "Home" in the Visit list).

Remaining hits from `tools/qa_neighborhood.py` after the change are pattern false positives: B7 still reads the camera
offset literals as world offsets (Placement now applies them through `PointToWorldSpace`; Play measured the Plot 5 camera
at world (0, 47, 33) = entrance side); A7 flags `GetPlayerByUserId` calls that are now behind a number check or reached only
for player ids; RulesSpec `-1` lines are the new negative tests; `World.luau:1273` is a vertical offset.

## 5. BuildStreet

Run after BuildWorld `{assets = false}`: **parts 299, warnings 0** (every build this session). Nothing changed in
`studio/BuildStreet.luau`. Checked in Studio: kerb ramps and front-path wedges slope the right way (raycast tops: crossing
ramp 0.37 at |z| 16.8 -> 0.13 at |z| 15.2; front paths 0.92 at the porch -> 0.47 at the sidewalk; Mayor ramp 0.92 -> 0.47),
upper-lane arrows point -X and lower-lane +X (top-down capture), "Closed", "Maple Lane" and the post numbers read unmirrored.

## 6. What was verified, and how

Studio Play Solo, one player (UserId positive), PC window. Labels as in `docs/QA_NEIGHBORHOOD.md` section 1.

| Item | Result | Method |
|---|---|---|
| Edit tests | SharedSpec 173/0, RulesSpec 397/0 (was 381; +16 Mayor marker / Local Server id checks) | `studio/RunTests.luau` |
| Fresh join lands on an owned porch facing the cradles | Plot1, plot-local (-4.5, z 45), look (0, -1) toward the cradles; 0 HAC errors/warnings (server and client LogService) | real join, server read |
| "Which plot is mine" on join | name on the post, beacon + "Your plot" tag | capture 04 |
| Hatch + place + City Charm, top row (Plot1) | hatched Cozy Cottage and Oak Tree, dragged the ghost to (5,2) / (4,2), Place; City Charm 2 | **real** mouse input |
| Build view camera Plot1 / Plot5 | plot-local (0, 46, 40) on both; Plot5 world (0, 47, 33) = entrance side | client read |
| `assignPlot(player, 5)` | ownership + city moved, character on the Plot5 porch facing the cradles | Studio-only fixture (server) |
| Placement on Plot5 (rotated) | Flowerbed dragged to (1,5): ghost followed the cursor onto the right cell, Free mark on the porch side, model at world (20, 61) = local (-20, 12) | **real** mouse input, capture 06 |
| Hatch + place + Charm on Plot5 | fixture `eggs_and_wishes`; real click on Hatch (Blue Townhouse), dragged to (5,4), Place; City Charm 4 -> 6 | Studio-only fixture + **real** input |
| City in another slot | `post_tutorial` (Tree-Cottage-Bakery + flowerbed) in slot 1 -> Charm 4; assignPlot 3 and 5: same cells, same local pivots and facing, Charm 4, world positions mirrored on Plot5 (local (4,4) -> world (-4, 69)) | Studio-only fixture, capture 07 |
| QA.slots (N3) | 176/0; post_tutorial and maple_lane identical plot-local render in 6/6 slots | Studio-only fixture |
| QA.geometry (N3, Play) | 310/0 | server |
| QA.visit (N3) | 44/0 | server Request / module copy |
| Visit "Mayor's street" | real click: arrival Mayor-local (-4.5, z 45) facing the cradles, camera behind; "Visiting Mayor's street"; real click Cozy -> React ok, VisitWave visits = 1 | **real** input |
| Home button | real click: back on the Plot5 porch | **real** input |
| Walk Plot5 porch -> crosswalk x = 42 -> Plot2 porch | 11 waypoints all reached, 9.5 s, ends on the Plot2 porch | client `Humanoid:MoveTo` (scripted walk, not real keys) |
| Walk Plot2 porch -> ramp at x = -42 -> road -> shop plaza | 9 waypoints all reached, 11.5 s, ends on the plaza (Y 0.4 + hip) | client `Humanoid:MoveTo` |
| Name truncation | 20 chars kept, 21 -> 19 + "…", umlauts and CJK counted as characters | Edit-mode run of `World.shortName` |
| Reduced motion | tag static with `reducedMotion = true`, bobs with it off | server Request SetSetting + client read |

## 7. Known gaps

- **Visit list player rows not seen.** Play Solo has one player, so the list shows only "Mayor's street" (capture 05). The
  "Plot n · DisplayName" rows, negative-id players and the fit of a 20-character name in the 270 px button are code-read and
  string-tested only.
- `QA.reachability` reports 14 FAIL for every route to the shop plaza: its probe point is the plaza centre, and the
  downward ray hits the awning (Y 9.6), so the probe floats above the awning. A path from (-152, 3.4, 8) to Plot1, Plot5 and
  the Mayor porch computes fine, and the scripted walk reached the plaza. QA probe issue for N3, not a world defect.
- Pathfinding routes between rows step over the 0.6 median away from the crossings (15 WARN). The contract allows kerbs up
  to 0.6; whether the median should block walking is a design call for the lead/N1.
- After `assignPlot` (Studio-only) the camera keeps its old yaw until a Visit / Home; players never hit this path.
- The default camera after a respawn is Roblox's; only Visit re-aims it.

## 8. Not verified

- Two real clients (Studio Local Server, negative ids, each seeing the other's name on a post, Visit rows, reactions between
  players): not run. No multiplayer behaviour is claimed.
- Phone / touch / portrait layout of the marker and the Visit rows.
- Real keyboard walking (the walks used client `Humanoid:MoveTo`).
