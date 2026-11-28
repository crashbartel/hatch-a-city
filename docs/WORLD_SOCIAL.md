# World and social: economy pass (owner: E5)

Worker E5 (claude-opus-5-5), 2026-11-12. Contract: `docs/ECONOMY_PASS.md`. Files only: nothing was run (no Studio, no
Luau runner). Everything below is code-read; see section 9.

## 1. What changed, per file

| File | Change |
|---|---|
| `studio/BuildWorld.luau` | No `MayorPlot` any more. `buildPlot` owner is a number only. D5: new entrance post (section 3). Run-order note in the header. |
| `studio/BuildStreet.luau` | Mayor path and Mayor footprint removed. Open storefront (shutter rolled up, counter, 3 pedestals, status plates, stock board, `ShopCounter`, `ShopSpawn`, "Egg Shop" sign; the "Closed" sign and its rods are gone). New `HAC_World.Plaza` (leaderboard plaza). D6: three street-end trees moved to the sidewalk's outer edge. Street benches moved outward too (seat z 20.9..22.3). Specs gained `transparency`, `attrs`, `sub`/`subAttrs` (board stand Models). Destroys a stale `HAC_World.MayorPlot` if one is left. Returns `plazaBounds` and `partsByContainer`. |
| `src/server/PlotService.luau` | Removed `mayorPlot`, `MAYOR_LAYOUT`, `renderMayor`. Kept `renderLayout` (QA `fillPlot`). New `PLACES`, `placeSpawn(place)`, `moveToPlace(player, place)` (`RequestStreamAroundAsync` in a pcall, 2 s). `qaPlot` refuses non-number owners. |
| `src/server/Game.luau` | Rewritten (section 5): no Mayor or VisitWave. Visit `"shop"` / `"plaza"`. Income tick. BuyEgg nonce replay. Save after every purchase. Leaderboard feed. New debug commands. |
| `src/server/Main.server.luau` | Requires `Tuning`, `Economy`, `Shop` too and passes them in `Shared` to `Rules.init` (`WaitForChild(name, 10)`, warns if missing). Hook routes `incomeTick` / `leaderboard` with no player. |
| `src/server/Leaderboard.luau` | New: the current-server feed (section 6). |
| `src/client/World.luau` | Own cradles register with E4's `Prompts`. The old always-on panels are now only the fallback. Mayor lookups removed (`plotAtCharacter`, `applyPlate`, `scan`, observer comment). D4 fix (section 4). `World.start` starts `Boards`. |
| `src/client/Boards.luau` | New: storefront eggs, status plates, stock board, the one shop prompt, and the two leaderboards (section 7). |

## 2. Final coordinates and part counts

+X = east, +Z = south, ground top Y 0, sidewalk/plaza top Y 0.4. Plots are unchanged (Plot1..6 at x -84 / 0 / 84,
z -73 / +73; porch ends |z| 27; front paths x = column +-2).

### Shop (`HAC_World.Shop`, Model, attribute `Open = true`): facade x = -157

| Part | Where |
|---|---|
| `StoreBack` (warm back wall), `BackShelf` | x -157..-156.9, z -9..9, Y 0.4..8; shelf Y 6.0..6.2 |
| `ShutterRolled` (cylinder along Z, contains "Shutter" for QA G7) | centre (-156.4, 7.7, 0), dia 1, length 18 |
| `Counter` / `CounterTop` | x -157..-155, Y 0.4..3.0, z -8..8 / slab to x -154.7, Y 3.0..3.25, z -8.3..8.3 |
| `Pedestal_Green` / `_Home` / `_Shop` (cylinder, attr `Family`) | x -155.85, Y 3.25..3.6, dia 2.4, z +5.5 / 0 / -5.5 (left to right seen from the plaza: cheapest first) |
| `PedestalTag_<Family>` (plate on the counter front, attr `Family`, CanCollide false) | x -155..-154.88, Y 0.9..2.7, z = pedestal z +-2.3, client face Right (+X) |
| `StockBoard` (attr `Board = "Stock"`) / `StockBoardHeader` ("Today's eggs", preset) | x -157..-156.75, z 11..14.6, Y 3.6..7.6 / 7.7..8.8, face Right (+X) |
| `ShopCounter` (transparent, no collide/query, attr `Prompt = "shop"`) | centre (-153.6, 3.0, 0), 1 x 1 x 1 |
| `ShopSpawn` (transparent, no collide) | (-151.5, 0.5, 0), looking -X (at the counter) |
| `SignBoard` | "Egg Shop" preset on its Right (+X) face, red on cream |

No interior: the counter stands at the facade line on the plaza. There is no door and no ProximityPrompt, ClickDetector or TextBox.

### Leaderboard plaza (`HAC_World.Plaza`, Model, PrimaryPart `PlazaPad`)

| Part | Where |
|---|---|
| `PlazaPad` | x 158..192, z -17..17 (34 x 34), top 0.4, flush with the east landing (x 150..158) |
| `Board_Charm` (Model, attrs `Board = "Charm"`, `Title = "City Charm"`) | `Panel` centre (186, 6.5, -7.5), 11 wide (z -13..-2) x 8 tall (Y 2.5..10.5) x 0.5, turned +90 deg about Y so its Front face looks WEST (-X); `TitlePlate` Y 10.6..12.2 with preset "City Charm"; `LegA`/`LegB` x 186.3..186.9, Y 0.4..14.8 at z -13.3 / -1.7 |
| `Board_Coins` (Model, attrs `Board = "Coins"`, `Title = "Coins Earned"`) | same at z +7.5 (z 2..13), legs z 1.7 / 13.3, title "Coins Earned" |
| `TownSign` ("Town Board", preset) | x 186, Y 12.8..14.8, z -13.6..13.6, facing -X |
| `PlazaSpawn` (transparent, no collide) | (166, 0.5, 0), looking +X (at the boards, 20 studs) |
| props | lamps (189.5, +-15.5) (no PointLight: the 4-light budget is spent), planters (161, +-15) framing the entrance, benches (173, +-14.5) facing the centre |

Plots 3 and 6 end at x 116, so the plaza clears them by 42 studs. Board panels are 11 x 8 studs at 50 px/stud. From the
east crosswalk (x 42) the stands sit ~144 studs away along the street. The boards face it. The median trees are at
z 0 and the boards at |z| 2..13, so the trees cover at most the inner edges.

### Street changes

- Trees 6/7/8: (-147, -21.5), (138, -21.5), (138, 21.5). Trunk at z 21..22, off the sidewalk centre line (D6).
- Benches 1/2: (-128, -21.6) / (-128, 21.6).
- `FrontPath_Mayor_Flat` / `_Ramp` removed.

### Part counts (from the recipe's spec list; to be confirmed by the first build's return)

| Container | Parts |
|---|---|
| Street (road 1, lanes 52, arrows 36, median 8, sidewalks 23, crossings 42, props 88) | 250 (was 252: no Mayor path) |
| Shop | 46 (was 47: -16 shutter slats/backing + Closed sign, +15 storefront) |
| Plaza | 33 (pad 1, 2 stands x 4, TownSign 1, PlazaSpawn 1, 2 lamps x 3, 2 planters x 4, 2 benches x 4) |
| **Street + Shop + Plaza** | **329** of the 600 budget (`partsByContainer`; the recipe adds a warning above 600) |

SurfaceGuis from recipes: Street 2 (Maple Lane), Shop 2 ("Egg Shop", "Today's eggs"), Plaza 3 (two titles, "Town Board").
Each plot's entrance post: 6 (number x 4, name plate x 2). Every recipe SurfaceGui now sets `MaxDistance = 400`.

## 3. D5: entrance post (BuildWorld)

`EntrancePost` (Model) at plot-local (5, z 49) on the ground, right of the front path (path x -2..2), between the
porch edge (z 46) and the sidewalk (z 50):

- `Pole` 0.6 x 5.6 x 0.6 (Y 0..5.6).
- `NumberBoard`: a 2.6-stud cube (Y 5.6..8.2). The preset number is on all four faces: Back = street, Front = porch, Left/Right = along the street both ways. SurfaceGui `Label<Face>`, TextLabel `Number`.
- `NumberCap` 3.1 x 0.3 x 3.1 on top.
- `NamePlate` 5.2 x 1.3 (Y 4.0..5.3, x 2.4..7.6). TextLabel `OwnerName` on Back and Front, blank. Clients write the owner name.

The old board was 2.2 x 1.8, two faces, top Y 4.9. Sight line: the camera behind a player arriving at local (-4.5, z 45)
looks at Cradle 3 (local 9, z 37) along a line that crosses z 49 at about local x 1. The block spans x 3.7..6.3, so it
stays off that line. Its bottom is 5.6 above the ground, so nobody on the sidewalk edge bumps into it. Names kept for QA
and the client: `EntrancePost`, `NumberBoard`, `NamePlate`, `OwnerName`, attribute `PlotLabel`.

## 4. D4: "Your plot" tag (World)

The tag (`YourPlotMarker`, home icon + "Your plot") is no longer a pin in `HAC_Pins` (DisplayOrder 5, under
`HAC_Coach` 30). It now lives in its own `PlayerGui.HAC_YourPlot` (DisplayOrder 6, IgnoreGuiInset). It is placed every
frame by `BindToRenderStep("HAC_YourPlotMarker", Camera + 1)`. Its bottom edge is clamped to at least the coach chip's
bottom + 8 px + the tag's height. The coach bottom is read from `PlayerGui.HAC_Coach`: its visible pieces that are not
full-screen and start in the top 40%, with the inset corrected. It is cached 0.25 s. The tag also stays on screen.
QA reads `World.marker.visible`, `.tagPos`, `.screenY` and `.coachBottom`. Beacon, timings, reduced motion and the
scripted-camera hide are unchanged.

## 5. Server: Game

- **Visit**: `"home"`, `"shop"`, `"plaza"`, or another player in this server.
  - Rules validates (`Rules.PLACES`). If an older Rules has no `PLACES`, Game accepts the two places itself.
  - Game moves the character: places via `PlotService.moveToPlace` (spawn CFrame + 3 up, facing the counter / boards), players via `moveToPlot`. A place visit is not a plot visit: build controls stay off only because the player is not on their own plot.
  - Player-to-player Visit and React are unchanged. React targets must be numbers.
  - `Reacted.target` is the target's UserId, or 0 if they left mid-delivery.
- **Gate**: `allowed` comes from `Rules.ACTIONS`, minus `VisitWave`. The request gate, lock wait and netSim are unchanged.
- **Income tick**: every `Tuning.INCOME_TICK_SECONDS` (default 5), `Rules.catchUp(profile, now, ctx)` runs with `ctx.online = true`, for every loaded profile whose lock is free.
  - It pushes only when coins changed or catchUp returned events (wish refills). This replaces the old 5 s wish loop.
  - Every request also catches up first, with `online = true`.
- **Load**: Profiles calls `Rules.onLoad` once per join with Game's `makeCtx`. `onLoad` forces `online = false` itself.
- **BuyEgg**:
  - Replay memory is `Rules.newNonceMemory(10)` per player. If Rules lacks it, Game uses its own copy with the same behaviour.
  - A string `payload.nonce` (1..64 chars) seen before returns the first reply (ok or refused), with `state` refreshed and `repeat = true` on the reply and on `result`. Nothing is applied again.
  - The memory is cleared on leave, `resetProfile`, `loadFixture` and `wipe`.
  - Every successful BuyEgg calls `Profiles.save` (and so does any `grant = true` result).
- **Leaderboard**: `Leaderboard.start` in `Game.start`; `refresh()` after a join's first push; `remove()` on leave.

### Debug commands (Studio only, via `ServerStorage.HAC_Debug:Invoke(cmd, player, a, b)`)

Everything that existed still works: `advanceClock`, `reconnect`, `grant` (now also `coins`), `fakeReact`,
`forceNextRoll`, `netSim`, `loadFixture`, `fillPlot`, `clearPlot`, `assignPlot`, `getProfile` and `wipe`. New:

| Command | What |
|---|---|
| `setCoins(player, n, lifetime?)` | Catches up first, sets the wallet to n (0..`WALLET_CAP`), optionally raises `lifetimeCoins` to at least `lifetime`. Saves and pushes. Label "Studio-only fixture". |
| `shopWindow(player, index)` | **SIMULATED clock**: sets the Clock offset so `Clock.now()` is the start of window `index`. `index = "rare_present"` / `"rare_absent"` picks the next window after the current one whose lineup has / lacks the Shop (Market) egg. Re-bases every loaded profile's `incomeAt` to the new now, so no income is paid for jumped time. Returns `{window, startsAt, endsAt, offset, lineup, shop}`. |
| `resetProfile(player)` | In-memory store only. Erases this player's save inside `Profiles.reload`, so the load runs the brand-new-player path (`Rules.newProfile` + `Rules.onLoad`): exactly the two starter eggs. Also clears nonces, forced roll, netSim, react timer and rate gate. Returns `{eggs, state}`. |
| `incomeTick()` | Runs one online catch-up for all players now. Returns `{pushed}`. |
| `leaderboard()` | Refreshes the feed and returns its rows (attribute tables). |

## 6. Leaderboard data shape (`src/server/Leaderboard.luau`)

`ReplicatedStorage.HAC.Leaderboard` (Folder, cleared on server start). One Folder per player with a loaded profile,
named `u<UserId>` (for example `u-1` in Local Server). Attributes:

| Attribute | Value |
|---|---|
| `UserId` | number |
| `DisplayName` | `player.DisplayName` (no player text input anywhere) |
| `Charm` | `Rules.cityScore(profile)`, floored and >= 0. If the function is missing: 0, with one warning |
| `LifetimeCoins` | `profile.lifetimeCoins`, floored and >= 0 (spending never lowers it) |
| `PlotNumber` | `PlotService.plotNumber(getPlot(player))`, 0 = none |

- Written every 5 s, at once on join (`refresh`) and on leave (`remove`, plus Game's onRemoving).
- Attributes are written only when they change.
- No DataStores. No ranking on the server: the client sorts.

## 7. Client: Boards (`src/client/Boards.luau`, started by `World.start`)

- **Pedestal eggs**:
  - Source: `state.shop.offers`. If the 5-minute window rolled over since the last push, the client rebuilds the view the way `Shop.view` does: the pure `Shop.lineup(newWindow, Tuning)`, allowance back to 0, the same lifetime prices.
  - Art: `Assets.Eggs/<egg>`, else `Assets.Egg`, else a plain ball. Only the Snug stage child is visible. Scaled 80% with `Model:ScaleTo`, bottom on the pedestal top, front turned to +X.
  - Clones live in `HAC_ClientFX` as `ShopEgg_<Family>`.
  - `in_stock`: egg. `sold_out`: greyed egg (60% transparent, colour towards grey) plus "Sold out". `not_this_time`: empty pedestal plus "Not today".
- **Status plates**: SurfaceGuis in PlayerGui (`HAC_ShopTag_<Family>`), adorned to `PedestalTag_<Family>`, face Right. Two lines: "Sprout egg", then "30 coins · 2 left" / "Sold out" / "Not today".
- **Stock board**: `HAC_ShopStock` on `StockBoard`. One row per family (family icon + "Sprout egg: 30 coins" or a status), then "New eggs in m:ss" (or "New eggs now").
- **Shop prompt**:
  - Exactly one: `Prompts.register("shop", {kind = "shop", anchor = fn, getState = fn, onActivate = fn})`.
  - The anchor is above the middle egg (`Pedestal_Home` top + 3.2), so the prompt never covers an egg.
  - State: `{status = "Egg Shop", action = "Shop", icon = "shop", enabled = true, target = "shop"}`.
  - `onActivate` calls `ShopPanel.open("shop")` (guarded require, debounced 0.5 s). Nothing opens by itself.
- **Leaderboards**:
  - `HAC_Board_Charm` / `HAC_Board_Coins` are SurfaceGuis in PlayerGui on `Plaza.<Board_*>.Panel`, Front face, 50 px/stud, `MaxDistance` 300.
  - Up to 6 rows: rank, name (`World.shortName(name, 14)`, cut by characters with an ellipsis), value (`Boards.abbreviate`: 999 / 1.2K / 15K / 2.5M, rounded down).
  - Sorting: value descending, then lower plot number, then name.
  - When you are below the cut, row 6 is yours with your real rank.
  - Your row has a star icon + "You" chip, a light background, a gold outline and row attribute `Local = true`. It never relies on colour alone.
  - "Just you so far" shows when the feed has 0 or 1 entries.
  - The title is drawn inside the panel only when the preset `TitlePlate` is missing.
  - Redrawn on feed changes (at most twice a second) and re-acquired if a board part streams back in as a new instance.
  - Boards have no prompt.
- **QA read**: `Boards.debugInfo()` (rows, pedestals, plates, stock footer, `shopPrompt`) and `Boards.rowsFor(list, attr, me)` (pure).

## 8. What I call in E3's and E4's code, and the guards

| Call | Owner | Guard when absent |
|---|---|---|
| `Rules.init(Shared)` with `Tuning`, `Economy`, `Shop` | E3 | Main warns per missing module; `Rules.init` asserts |
| `Rules.ACTIONS`, `Rules.apply`, `Rules.catchUp(profile, now, ctx)` (ctx.online), `Rules.publicState`, `Rules.addReaction`, `Rules.REACTIONS`, `Rules.newRateGate`, `Rules.deepCopy`, `Rules.devGrant`, `Rules.forcedRand`, `Rules.rollableEgg` | E3 | none (they existed before) |
| `Rules.PLACES` | E3 | Game validates "shop"/"plaza" itself |
| `Rules.newNonceMemory(10)` -> `get/put/forget` | E3 | Game's own identical memory |
| `Rules.cityScore(profile)` | E3 | Leaderboard shows 0 and warns once |
| `Rules.onLoad` (called by Profiles, not by me) | E3 | n/a. I pass `makeCtx`; onLoad sets `online = false` |
| `Profiles.start/get/forEach/withLock/isBusy/save/reload/loadSaved/wipe/away` | E3 | none |
| `Store.new()`, `store.kind`, `store:save(id, nil)` | (shared) | resetProfile refuses unless `kind == "memory"` |
| `Shop.lineup(idx, Tuning)` (server `shopWindow`, client rollover) | E2 | server: `no_shop_module` error for the named searches; client: uses the pushed view as is |
| `Prompts.register(id, opts)`, `Prompts.unregister(id)`, `Prompts.setSuppressed("world_quiet", on)` | E4 | cradles: old always-on panels (`buildBillboard`); shop: no prompt (warns), storefront still renders |
| `ShopPanel.open("shop")` | E4 | warns "ShopPanel missing" |

I reconciled against `docs/UI_ECONOMY.md` section 9 ("For E5") and `docs/SAVES_MIGRATION.md` section 5 ("E5: what
Game must do") at the end:

- Cradle prompts `cradle1..3` with targets `hatch<i>` / `warm<i>`, panels kept only as the fallback, and the D4 tag (E4 removed their own copies).
- The shop prompt `"shop"` with target `"shop"` (`Prompts.anchorOf("shop")` returns my anchor).
- The World members Hud calls are all kept.
- Visit "shop"/"plaza" moves the character.
- `Rules.onLoad` is used only by Profiles; Game never calls catchUp with `online = false`.
- `Rules.newNonceMemory(10)` is used for BuyEgg replay.
- No `Rules.MAYOR` use remains.
- `loadFixture` now passes the current shop window as `build`'s 2nd argument.

Hud's Visit list (Shop, Plaza, players, empty state) is E4's and is already in their working copy.

### Mismatches and notes

- **E4**: Placement suppresses prompts itself (reason "build"). World's own `"world_quiet"` suppression is redundant but harmless.
- **E4 nice-to-have** (UI_ECONOMY 9.5): a state push at each shop-window rollover. Not added: the client storefront rebuilds the new window itself from `Shop.lineup` (section 7), and the 5 s income tick pushes while a city earns. A player with no placed buildings gets no push at rollover. Their storefront is still right; whether ShopPanel copes is E4's to check.
- `World.setPointer` only drives the fallback panels' hand. With prompts, the pointer finds the prompt buttons via `target`.
- **E6 (`QA_Economy`)**: `shopWindow`'s first argument is the player. "rare_present" / "rare_absent" are accepted, and QA's numeric index works as written.
- The board stands are Models `Board_Charm` / `Board_Coins` with a `Panel`, so QA's "two objects named *Board*" count is 2, because `TownSign` has no "Board" in its name.

## 9. Studio build order for the lead

1. `loadstring(game.ServerStorage.HAC_Recipes.BuildWorld.Source)()({ assets = false })`. Destroys and rebuilds `HAC_World` (6 plots, no Mayor).
2. `loadstring(game.ServerStorage.HAC_Recipes.BuildStreet.Source)()()`. Builds Street + Shop + Plaza. Check that `warnings` is empty and `partsByContainer` is Street 250 / Shop 46 / Plaza 33.
3. Nothing else. No Mayor render: `PlotService.renderMayor` is gone, and nothing errors when `MayorPlot` is absent.

`BuildStreet({ dryRun = true })` returns the same counts without creating instances.

## 10. Expected changes in `QA_Neighborhood.geometry()` (and friends)

- **Drop**:
  - G3 (all Mayor plot checks: `HAC_World.MayorPlot`, `IsMayor`, owner marker, `checkPlot(..., MAYOR)`).
  - O5 Mayor sentinel checks.
  - V1 `moveToPlot MayorPlot`.
  - V3 the Mayor visit wish (the `visit` wish kind is gone).
  - R0 "Mayor plot has a Spawn" and the "Mayor porch" reachability point. Use `HAC_World.Plaza.PlazaSpawn` / `PlazaPad` as the east point instead.
  - `CLIENT_WALK` target "mayor" (use the plaza).
  - W4 "Visit list has the Mayor's street" (expect Shop / Plaza rows, E4).
- **Changes**:
  - G5 `shop shows a preset "Closed" sign` will FAIL by design. Expect "Egg Shop" instead (and "Today's eggs").
  - G5 counts Street + Shop only (296 now). Add `HAC_World.Plaza` (33) for the 600 budget: 329.
- **Still expected to pass**:
  - G5 no ProximityPrompt / ClickDetector / TextBox.
  - G7 storefront: the part `ShutterRolled` sits on the +X side.
  - G7 numbered posts: four faces now, same text.
  - G1, G2, G4, G6 unchanged. The post moved from local x 3.5 to x 5 and grew taller. It stays outside the front-path column and the arrival column, and is off the porch strip.
- **Shop reachability**: `plazaPoint` finds the clear part of `Shop.Plaza` (x -154.7..-150 is free of the counter for |z| <= 8.3, and all of it beyond).
- **D6 re-walk**: the west walk along the north sidewalk should no longer be deflected at x -147.
- `QA_BusyPlot` line 136 still prints a "MayorPlot" census line. It is harmless: it prints nil.

## 11. Not verified (nothing was run)

- No Luau was executed or type-checked. Everything above was re-read by hand.
- **Geometry and orientation**:
  - The rolled-shutter cylinder axis.
  - The board panels' Front face pointing -X after `CFrame.Angles(0, pi/2, 0)`.
  - `CFrame.lookAt` spawns facing the counter / boards.
  - Pedestal tag faces (Right = +X).
  - Egg facing (`FACE_PLAZA`) and egg scale/pivot (`Model:ScaleTo` on the v2 egg models; whether it also scales SpecialMesh-based eggs is unchecked).
- **Readability**:
  - Text sizes on the boards and plates, and the "Egg Shop" / "Town Board" / number-block legibility from the opposite sidewalk and the street ends.
  - Whether the number block hides Cradle 3 on join (worked out from the arrival camera only).
- **Behaviour**:
  - Visit "shop"/"plaza" with real clients (character, `RequestStreamAroundAsync`, camera turn).
  - Prompt focus between the shop prompt and nothing else nearby.
  - The coach-chip clamp (structure of `HAC_Coach` assumed).
  - The leaderboard with two real clients.
  - `resetProfile`, `shopWindow`, `setCoins` end to end.
- Part counts are from the spec list; the build's return value is the real number.
