# Hatch a City: first playable architecture (owner: Fable)

Working title: Hatch a City. Studio place: "Grow a City" (placeId 78764142489156, universe 10776072095).
Disk is the source of truth. Studio only receives copies through `tools/sync.ps1`.
No publishing, no asset uploads, no store, no live data. Vault (`D:\Vault\Roblox\LihFolk Vault V1`) is read-only.

## Folder layout

```
src/shared/   pure ModuleScripts, no services (usable from server, client and tests)
src/server/   server modules + Main.server.luau
src/client/   client modules + Client.client.luau
src/tests/    Luau test modules (pure tests run in Edit mode; integration tests run in Play on the server)
studio/       authoring recipes run in Edit mode (build plot, placeholders, UI install)
tools/        sync and helper scripts
art/blender/  editable .blend sources;  art/export/  exported meshes + export settings
checkpoints/  place baselines and uninstall recipe;  evidence/  captures and test logs
ui_inputs/    copies of UIPackPlus.rbxm, FOLK icons, folk-stud-ui skill (originals stay in Downloads)
```

Studio destinations: `ReplicatedStorage.HAC.Shared.*`, `ReplicatedStorage.HAC.Remotes`, `ReplicatedStorage.HAC.Assets`,
`ServerScriptService.HAC.*`, `StarterPlayer.StarterPlayerScripts.HACClient` (+ child modules), `ServerStorage.HAC_Tests.*`,
`Workspace.HAC_World`. Everything the project adds lives under an `HAC`-named container so it can be removed cleanly.

## Locked rules (first playable)

- Plot: 8x8 cells, cell = 8 studs, every building is 1x1, rotation r in 0..3 (cosmetic). Cells are plot-local integers x,z in 0..7.
- Families: `Home`, `Green`, `Shop`. Rarities: `Common`, `Uncommon`, `Rare`.
- Neighbor Likes: a building gets +1 star per edge-touching (4-neighbour) building whose family is in its `likes`, max 3.
  A `wildcard` building counts as every family for its neighbours. Joy = sum of stars. Decor never counts toward Joy.
  - Home likes Green, Shop. Green likes Home. Shop likes Home. Rare buildings: `wildcard = true`, likes all three families.
  - Check: Tree-Cottage-Bakery in a row = Joy 4. Cottage-Tree-Bakery = Joy 2.
- Buildings (id, name, family, rarity):
  - Home: `cozy_cottage` Cozy Cottage C, `brick_rowhouse` Brick Rowhouse C, `blue_townhouse` Blue Townhouse U, `treehouse_flat` Treehouse Flat U, `clocktower_manor` Clocktower Manor R
  - Green: `oak_tree` Oak Tree C, `flower_garden` Flower Garden C, `lily_pond` Lily Pond U, `topiary_arch` Topiary Arch U, `rainbow_fountain` Rainbow Fountain R
  - Shop: `corner_bakery` Corner Bakery C, `fruit_stand` Fruit Stand C, `book_nook` Book Nook U, `ice_cream_parlor` Ice Cream Parlor U, `grand_market_hall` Grand Market Hall R
- Egg types and weights (weights are integer percent, each table sums to 100):
  - `starter_cozy`: hatch 0 s, cozy_cottage 100. `starter_sprout`: 25 s, oak_tree 100. `starter_market`: 60 s, corner_bakery 100.
  - `sprout` (Green) 300 s: oak_tree 30, flower_garden 30, lily_pond 16, topiary_arch 16, rainbow_fountain 8
  - `cozy` (Home) 900 s: cozy_cottage 32, brick_rowhouse 32, blue_townhouse 15, treehouse_flat 15, clocktower_manor 6
  - `market` (Shop) 1800 s: corner_bakery 32, fruit_stand 32, book_nook 15, ice_cream_parlor 15, grand_market_hall 6
- Timer conflict in the brief, resolved: the three starter eggs are their own guaranteed egg types (0 s / 25 s / 60 s).
  Separately, the first RANDOM egg of each family hatches in `firstRandomHatchSeconds = 60`. Every later egg uses the family time.
- Nothing speeds up an egg. The result is rolled on the server at the moment of the Hatch tap, never earlier.
- Cradles: 2 at start, 3rd awarded exactly once by Maple Lane. Egg shelf holds waiting eggs, cap 6.
- Blueprint (per family): hatch of a building the player did not own before = +1 stamp, duplicate = +2. Starter eggs give
  ownership but 0 stamps. At 24 stamps the player may pick any building of that family (rare included); picking spends 24.
- Wish Board: one slot per family, each holds up to 2 wishes. A slot regains 1 wish every 1800 s (online or offline) while
  below 2. Wishes never expire. Completing a wish pays one egg of that slot's family onto the shelf (blocked with a friendly
  message when the shelf is full). Wish kinds: `neighbor` (building X has a neighbour of family F), `decor` (N free decor
  pieces placed, optionally next to building X), `joy` (total Joy >= N), `visit` (wave at another plot or the Mayor demo plot).
  Free decor may satisfy wishes but never counts toward Joy. (Future paid decor must satisfy neither.)
- Tutorial order: hatch starter_cozy -> place Cottage -> starter_sprout hatches (25 s) -> place Oak next to it (Joy 2) ->
  tutorial wish "Put a flowerbed by my door" (free decor next to the Cottage) -> pays starter_market -> 60 s -> Corner Bakery.
- Maple Lane goal: Joy >= 20 AND at least one placed building of each family. Reward once: 3rd cradle + `brick_path` decor style flag.
- Moves are free and unlimited. Buildings can be returned to storage.
- Chat-free core. No free text anywhere. Rarity cue = shape + word + (sound) : Common circle, Uncommon diamond, Rare star.

## Profile schema v1 (server-owned, saved as one table)

```lua
{
  v = 1,
  tutorial = { step = "hatch_cottage", done = false },        -- step ids, see Tutorial section
  plot = { items = { {id="cozy_cottage", x=3, z=4, r=0}, ... }, decor = { {id="flowerbed", x=3, z=5, r=0}, ... } },
  storage = { cozy_cottage = 1, ... },                          -- unplaced building counts
  owned = { cozy_cottage = true, ... },                         -- ever hatched/picked (collection + stamp rule)
  cradles = { unlocked = 2, slots = { [1] = {eggUid="g1", eggType="cozy", startedAt=..., readyAt=...} or false, ... } },
  shelf = { {eggUid="g2", eggType="sprout"}, ... },             -- waiting eggs, max 6
  hatchLog = { g1 = "cozy_cottage", ... },                      -- last 20 eggUid -> result, for idempotent replies
  firstRandomDone = { Home=false, Green=false, Shop=false },
  stamps = { Home = 0, Green = 0, Shop = 0 },
  wishes = { Home = { list = { {uid, kind, params} }, nextRefillAt = t }, Green = {...}, Shop = {...} },
  goals = { mapleLane = false },
  guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
  settings = { reducedMotion = false },
  lastSeen = t,
}
```

All time comes from `Clock.now()` on the server (os.time() plus a test-only offset that is refused outside Studio).

## Shared module contracts (pure, `--!strict`)

- `Config`: every number above as named fields (`GRID_SIZE`, `CELL_STUDS`, `BLUEPRINT_COST`, `WISH_REFILL_SECONDS`, `WISH_SLOT_CAP`,
  `SHELF_CAP`, `MAPLE_LANE_JOY`, `FIRST_RANDOM_HATCH_SECONDS`, `HATCH_LOG_SIZE`, ...).
- `Buildings`: `Buildings.byId[id] = {id, name, family, rarity, likes = {Family}, wildcard = boolean}`, `Buildings.byFamily[family] = {id...}`, `Buildings.FAMILIES`.
- `Eggs`: `Eggs.types[eggType] = {family?, hatchSeconds, weights = {{id, weight}}, starter = boolean}`;
  `Eggs.roll(eggType, rand01: number): string` (cumulative weights, rand01 in [0,1));
  `Eggs.odds(eggType): {{id, percent}}` (same table the roll uses);
  `Eggs.hatchSeconds(eggType, firstRandomDone: boolean): number`;
  `Eggs.familyEgg(family): string` ("cozy"/"sprout"/"market").
- `Joy`: `Joy.compute(items): {total: number, stars: {[index]: number}}` where items = array of `{id, x, z}`;
  `Joy.familiesPlaced(items): {[Family]: boolean}`; `Joy.mapleLaneMet(items): boolean`.
- `Blueprint`: `Blueprint.stampsFor(wasOwned: boolean, isStarter: boolean): number`; `Blueprint.canPick(stamps)`; `Blueprint.COST`.
- `Grid`: `Grid.inBounds(x,z)`, `Grid.key(x,z)`, `Grid.cellToLocal(x,z): Vector3` (cell centre, measured from the plot centre), `Grid.localToCell(v3): (x,z)`, `Grid.neighbours(x,z)`.
- `Wishes`: `Wishes.generate(family, profileView, rand01Fn): Wish` (only wishes the player can actually do right now, never one
  already satisfied at creation except tutorial), `Wishes.isSatisfied(wish, profileView, extra): boolean`, `Wishes.describe(wish): {text, icon}`
  (text <= 40 chars, built from preset fragments only), `Wishes.TUTORIAL` (the flowerbed wish).
- `Decor`: free decor catalogue: `flowerbed`, `lamp_post`, `bench`, `hedge`, `path` (ids, names). Decor occupies a cell too
  (one thing per cell), except `path` which is flat and can sit under nothing else in v1 (treat as a normal occupant).

## Server (ServerScriptService.HAC)

- `Clock`, `Store` (interface `load(userId)`, `save(userId, data)`; default `MemoryStore` table that survives within one server;
  `DataStoreBackend` only when `ServerStorage.HAC_Config:GetAttribute("UseDevDataStore") == true`, store name `HAC_DEV_v1`),
  `Profiles` (load on join, save on leave + after every grant, per-player mutation queue), `PlotService` (assign plot, render items),
  `Game` (all rules; every mutation is one synchronous function over the profile), `Main.server.luau` (wires remotes).
- Remotes (`ReplicatedStorage.HAC.Remotes`): one RemoteFunction `Request` (client -> server: `(action: string, payload: table)` ->
  `{ok: boolean, err: string?, state: PublicState?, result: any?}`) and one RemoteEvent `StateChanged` (server -> client full PublicState).
  Actions: `Hatch{cradle}`, `LoadCradle{cradle, eggUid}`, `Place{kind="building"|"decor", id, x, z, r}`, `Move{fromX, fromZ, x, z, r}`,
  `Store{x, z}`, `ClaimWish{family, uid}`, `BlueprintPick{family, id}`, `React{targetUserId, kind}`, `VisitWave{target}`,
  `Visit{target}`, `SetSetting{key, value}`, `TutorialAck{step}`. Server validates types, bounds, ownership, rate (>= 0.08 s between actions).
  Build step 3: `Place/Move/Store` only ever change the sender's own plot; a payload naming another plot (`plotOwner` other
  than the sender) is refused `not_your_plot`. `Visit{target = "home" | "mayor" | userId}` (another player in this
  server, never self) moves the character to that plot's `Spawn`. `React` targets another player in this server or the
  Mayor plot (marker `"mayor"` = `Rules.MAYOR`, never a UserId; see docs/PLOTS_NOTES.md), 1 per 3 s per sender (`react_wait`); the target's guestbook counts; RemoteEvent `Reacted`
  `{from, fromName, target, kind}` goes to all clients (emote pop over the sender, toast for the owner).
- Hatch idempotency: `Hatch` on a cradle whose egg is ready rolls once, moves the egg out of the cradle, grants the building,
  records `hatchLog[eggUid]`, saves. A repeat (double tap, retry, reconnect) finds no ready egg and returns the logged result
  for the client-supplied `eggUid` with `repeat = true` and grants nothing.

- `Rules` (server module, NO services): the whole rule set as functions over a profile table, so it runs in Edit-mode tests:
  `Rules.newProfile(now)`, `Rules.catchUp(profile, now)` (wish refills; called on load and before every action),
  `Rules.apply(profile, action, payload, ctx): {ok, err?, result?}` with `ctx = {now: number, rand: () -> number, newUid: () -> string, extra: {visitTargets: ...}?}`,
  `Rules.publicState(profile, now): PublicState`. `Game` is the thin service wrapper (players, remotes, saving, plots).
- PublicState (what the client gets): `{now, tutorial, items, decor, storage, owned, cradles = {unlocked, slots = {{eggUid, eggType, family, startedAt, readyAt} | false}},
  shelf, stamps, wishes = {[family] = {list = {{uid, kind, text, icon, satisfied}}, nextRefillAt}}, goals, joy = {total, stars = {[index]: number}},
  mapleLane = {joy, need, families = {Home, Green, Shop}}, guestbook, settings, odds = {[eggType] = {{id, percent}}}}`. Never includes `hatchLog`.

## World contract (built by `studio/BuildWorld.luau`, owner: Fable)

```
Workspace.HAC_World
  Plots/Plot1..Plot4 (Model)   attributes: OwnerUserId (number, 0 = free)
    Floor (Part 64 x 1 x 64, anchored)        plot origin = Floor.CFrame * CFrame.new(0, 0.5, 0)  (plot CENTRE, top surface); cell centre = origin * CFrame.new(Grid.cellToLocal(x, z))
    Items (Folder)   building models, attributes: BuildingId, CellX, CellZ, Rot, Stars, Index
    Decor (Folder)   decor models, attributes: DecorId, CellX, CellZ, Rot
    Cradles/Cradle1..Cradle3 (Model, PrimaryPart Base)  attributes: Unlocked, EggUid, EggType, Family, StartedAt, ReadyAt
    Sign (Model)     neighbourhood sign, attribute MapleLane (boolean)
    Spawn (Part)     where the owner spawns, facing Cradle1
  MayorPlot (Model)  a small fixed demo plot, same shape, IsMayor = true, OwnerUserId = "mayor" (string marker), used for the solo `visit` wish; the server
                     renders a fixed read-only street there on start (PlotService.MAYOR_LAYOUT, commons 3x3, Joy 23)
ReplicatedStorage.HAC.Assets
  Buildings/<building id> (Model, PrimaryPart Root, pivot at bottom centre; children stage1_lights, stage2_flowers, stage3_resident)
  Decor/<decor id> (Model, PrimaryPart Root)
  Egg (Model: Snug, Crack, Peek, Ready stage parts + RoofTip), Cradle (Model)
  EggArt (Model: child Models Snug/Crack/Peek/Ready, RoofTip parts) and CradleArt (Model with EggAnchor) from
  studio/ImportArt.luau; the client prefers them (see docs/CLIENT_NOTES.md, build step 3). Blender art is modelled
  front = -Z; PlotService / the ghost turn its pivot half a turn so Rot 0 faces the porch like the placeholders.
ReplicatedStorage.HAC (Folder) attribute ClockOffset (number; client time = workspace:GetServerTimeNow() + ClockOffset)
```

The server only sets attributes and parents/removes models. Clients render egg stages, star-stage add-ons, Likes bubbles and
all motion locally from those attributes (so visitors see the same thing and reduced motion is a local choice).

## Client

- `HACClient` LocalScript + modules: `State` (holds PublicState, signals), `Placement` (ghost, drag, Confirm/Cancel/Rotate buttons,
  touch = drag then confirm, never place on finger-up), `Hud` (Joy meter, goal card, storage tray, cradle timers, Wish Board,
  hatch reveal, tutorial pointer, welcome-back card), `World` (cradle models, egg stage visuals, star stage visuals, Likes bubbles).
- UI is built from the UIPackPlus (ShardUI) components first; FOLK icons for iconography; folk-stud-ui references for styling gaps.
- Touch targets >= 48 px at phone size. Labels of 1-2 words. Reduced-motion setting skips idle motion and shortens reveals.

## Test evidence required before "first playable complete"

1. Fresh join through Bakery (Play, server log of tutorial steps + captures).
2. Saved reconnect with an egg ready (profile saved, player re-added, egg `Ready`, hatch works).
3. Duplicate-claim prevention (repeat `Hatch`, repeat `ClaimWish`, reconnect mid-hatch).
4. Maple Lane reachable with commons only (rule test + in-game placement), 3rd cradle granted exactly once.
Simulated-clock checks are labelled as simulated. Studio phone emulation is labelled as emulation, not a physical phone.
