# Inventory, plot expansion, City Level, themed eggs: shared contract (owner: Fable)

Starts only after the economy pass checkpoint is verified. Earned coins only; no Robux, uploads, publishing or spending.
Vault read-only. One Studio writer at a time (assigned by Fable); until then files only. Existing saves keep everything they own.

Reference images (style only; never copy a specific building): `docs/reference/theme_ref_2_modern.webp` (Modern),
`theme_ref_3_adobe_a.webp` + `theme_ref_4_adobe_b.webp` (Wild West). `theme_ref_1_storybook_town.webp` is unassigned.

## 1. Rarity ladder and themes

One ladder: `Common < Uncommon < Rare < Legendary < Mythic < Celestial`. Cue = shape + word, never colour alone:
Common circle, Uncommon diamond, Rare star, Legendary crown, Mythic gem (hexagon), Celestial sunburst (8 points + ring).
Themes: `classic` (the existing 15 buildings: Common/Uncommon/Rare; eggs sprout/cozy/market and the starters; unchanged),
`wildwest`, `modern`. A themed egg hatches ONLY buildings of its theme.
Every building still has a family (`Home`, `Green`, `Shop`) for Neighbor Likes, with the classic like-rules.

## 2. Building catalog (IDs are final; names are original and all-ages)

| id | name | theme | family | rarity | signature |
|---|---|---|---|---|---|
| `ww_adobe_casita` | Adobe Casita | wildwest | Home | Rare | |
| `ww_general_store` | Dusty General Store | wildwest | Shop | Rare | |
| `ww_pueblo_tower` | Pueblo Tower | wildwest | Home | Legendary | |
| `ww_soda_parlor` | Sarsaparilla Parlor | wildwest | Shop | Legendary | |
| `ww_goldwind_mill` | Goldwind Mill | wildwest | Green | Mythic | `mill_unfold` (sails unfold and spin up in a puff of golden dust) |
| `ww_sunset_depot` | Sunset Depot | wildwest | Shop | Mythic | `depot_lanterns` (clock hands sweep, lanterns light one by one, a steam puff) |
| `ww_starfall_lodge` | Starfall Mesa Lodge | wildwest | Home | Celestial | `lodge_stack` (stacked towers rise tier by tier, star lantern ignites on top) |
| `ww_sunstone_observatory` | Sunstone Observatory | wildwest | Green | Celestial | `observatory_open` (dome petals open, a sunstone rises and glows) |
| `md_maple_bungalow` | Maple Bungalow | modern | Home | Rare | |
| `md_corner_cafe` | Glass Corner Cafe | modern | Shop | Rare | |
| `md_balcony_row` | Balcony Row | modern | Home | Legendary | |
| `md_pocket_park` | Rooftop Pocket Park | modern | Green | Legendary | |
| `md_lantern_lofts` | Lantern Lofts | modern | Home | Mythic | `lofts_lightup` (floors pop up one by one, windows light row by row) |
| `md_skylight_market` | Skylight Market | modern | Shop | Mythic | `market_unfold` (glass roof panels unfold, awnings roll out) |
| `md_aurora_tower` | Aurora Tower | modern | Home | Celestial | `tower_rise` (rises in sections, windows light floor by floor, aurora crown) |
| `md_garden_spire` | Sky Garden Spire | modern | Green | Celestial | `spire_bloom` (terraces fan out and bloom, a light ribbon climbs) |

No saloon/alcohol, weapons, gambling or real brands. No interiors (closed shells). No text on buildings.

Catalog fields (`src/shared/Buildings.luau` gains them for ALL buildings; classic ones get `theme = "classic"`):
`{id, name, theme, family, rarity, likes, wildcard = false, footprint = {1, 1}, maxHeight, signature: string?, art = "blender" | "placeholder"}`.
Footprints: EVERY building stays 1 x 1 cell (8 x 8 studs) in this pass; `footprint` exists so multi-cell can come later as data.
Model envelope: footprint <= 7.4 x 7.4 studs; height Rare <= 11, Legendary <= 15, Mythic <= 19, Celestial <= 27 studs.
Rarity must read with effects OFF through silhouette, materials and detail (taller/stacked/crowned; richer trim; a unique
roof shape). A Celestial must look special standing still.

## 3. Art interface (Blender → Studio, local-only meshes like the eggs)

- Sources: `art/blender/hac_wildwest_v1.blend` (+ generator `hac_wildwest_v1.py`) and `art/blender/hac_modern_v1.blend`
  (+ `hac_modern_v1.py`); built with reusable kit pieces (walls, roofs, windows, timber/trim, balconies) but each building has
  its own silhouette. 1 unit = 1 stud, origin bottom centre, FRONT faces Blender +Y (door/entrance side).
- One palette texture per theme (`art/export/<theme>_v1/hac_<theme>_palette.png`, colour columns like the egg palette) and UVs,
  so each object is ONE textured mesh part. Emissive pieces (lit windows, lanterns, glow) are separate objects.
- Objects per building `<id>`: `<id>_Base` (static shell), `<id>_stage1_lights` (lit windows/lanterns; shown at >= 1 star),
  optional `<id>_stage2_extras` and `<id>_stage3_resident`, and for signature buildings the animated pieces
  `<id>_anim_<PartName>` (each with its own pivot) whose REST pose equals the finished building.
- Budgets (triangles, all objects of a building): Rare <= 1,600, Legendary <= 2,400, Mythic <= 3,200, Celestial <= 4,200.
  Mesh parts per building <= 10.
- Exports: `art/export/<theme>_v1/rbxmesh/*.mesh` (v2.00, 36-byte vertices with UVs, same axis conversion and winding as
  `tools/obj_to_rbxmesh.py`), `manifest.json` (per building → objects {mesh, tris, bbox, pivot, emissive, role}), FBX + OBJ,
  and `studio/Import<Theme>.luau` + `studio/<Theme>Manifest.luau` (recipe building `ReplicatedStorage.HAC.Assets.Buildings/<id>`
  Models compatible with the existing client: PrimaryPart `Root`, `CollisionBox`, child Models `Base`, `stage1_lights`, …, and
  `Anim` (folder of the animated parts, each a Part with `PivotOffset` at its authored pivot)). Mesh ids `rbxasset://HAC/<theme>_v1/<file>`.
- Signature motion: authored as Blender actions in the same .blend, exported to `art/export/<theme>_v1/signature_motion.json`
  with the hatch-motion schema (`tracks[part] = {{t, pos, rotDeg, scale, ease}}`, `markers`, per building, variants `full`
  (2.0-3.5 s) and `reduced` (<= 0.5 s: parts fade/settle in place, lights simply on)). Parts start hidden/folded and end at rest.
- Renders first: a rarity line-up per theme (`evidence/<date>/themes/<theme>_lineup.png`, Rare → Celestial left to right, plus
  a greyscale copy) before polishing; the lead reviews it.
- Themed egg shells (`wildwest`, `modern`, four stages + shell pieces, voxel style of the existing eggs): Fable, in
  `art/blender/hac_eggs_v2.py`.

## 4. Themed eggs, odds, prices (initial; W4 simulates and proposes, numbers live in Tuning/Eggs tables)

- Egg types `wildwest` and `modern`: weights Rare 35 + 35, Legendary 11 + 11, Mythic 3.5 + 3.5, Celestial 0.5 + 0.5 (sum 100).
  Hatch time 2,700 s (45 min); first themed egg of each theme 300 s.
- Shop: `Tuning.SHOP` gains `WildWest = {egg = "wildwest", base = 600, chance = 0.5, qty = {1, 2}}` and
  `Modern = {egg = "modern", base = 600, chance = 0.5, qty = {1, 2}}` (the shop already iterates families generically).
- Blueprint per theme (stamps keyed by theme id next to the family keys; +1 new / +2 duplicate): pick cost by rarity —
  Rare 12, Legendary 30, Mythic 80, Celestial 200 stamps — so every building is reachable with earned coins and no luck.
- Income per minute: `Legendary = 55, Mythic = 100, Celestial = 180` added to `INCOME_PER_MIN`.
- Target: both themes completable with earned coins; W4 reports typical and unlucky time to first Mythic, first Celestial and
  full sets, and sizes prices/land costs against the income surplus found in `docs/ECONOMY_SIM.md`.

## 5. Plot expansion ("land")

- Start area stays cells x 0..7, z 0..7 (z = 7 is the row next to the porch/street). Existing saves keep their cells unchanged.
- Map check (from `docs/NEIGHBORHOOD.md`): neighbouring floors are 20 studs apart (16 clear between borders); nothing is behind
  the plots (top row extends to z = -105, bottom row mirrored); the porch and street are on the entrance side. Therefore land
  grows AWAY from the street first and at most ONE column to each side (leaving >= 4 studs between fully expanded neighbours).
- `Tuning.LAND = { {price = 0, bounds = {0,7,0,7}}, {price = 400, bounds = {0,7,-2,7}}, {price = 1500, bounds = {0,7,-4,7}},
  {price = 5000, bounds = {-1,8,-4,7}}, {price = 15000, bounds = {-1,8,-7,7}} }` (bounds = x0, x1, z0, z1; cells may be negative;
  W2 verifies every level fits all six slots with camera clearance and adjusts sizes, W4 tunes prices).
- Profile: `land = {level = 1}`. Action `BuyLand{level, price, nonce?}`: next level only, exact server price check
  (`price_changed`), coins charged once, nonce replay like `BuyEgg`. Saved with the city (follows the player to any slot).
- Locked land is visible on the owner's plot (dimmed tiles + a price sign); buying shows price and area gained
  ("+16 cells") before confirming. Bounds checks everywhere use the profile's land level, never a constant 8.

## 6. City Level (replaces City Charm as the progress number)

- `profile.city = {xp = 0, level = 1, placedPeak = 0, distinct = {[buildingId] = true}, signatures = {[buildingId] = true}}`.
- XP only from persistent building milestones (no farming, never decreases): first time each distinct building id is placed
  (collection), new high-water mark of simultaneously placed buildings (`placedPeak`), each land level bought, each theme set
  tier completed. Moving, storing and re-placing give nothing; rearranging never lowers the level. Levels reachable without
  any Rare+ pull (common classics and land are enough for the core unlocks).
- Existing unlocks map onto levels: the 3rd cradle moves from Maple Lane to a City Level (W3 picks the level so a fresh player
  reaches it in about the time Maple Lane took); saves with `goals.mapleLane = true` keep the 3rd cradle and are granted at
  least that level. Migration back-fills XP from what the save already has (distinct buildings owned+placed, placed count).
- `Rules.cityScore(profile)` now returns the City Level; leaderboard board "City Level"; HUD meter "City Level n" with progress
  to the next. Neighbor Likes stays as local feedback (stars, lit windows, income bonus) with no Charm meter or Charm goals.
  Player-facing "City Charm"/"Charm" disappears (checker updated); internal `joy` identifiers may remain.

## 7. Inventory and decorations

- The bottom tray is removed. One compact "Inventory" button opens a menu with tabs Eggs / Buildings / Decor showing everything
  owned: counts, theme and rarity (shape + word), filters by theme. Select a building → menu closes → placement starts.
  Select an egg → choose a cradle (or it goes to the nearest free one) → warms. Phone-first (844x390 and 390x844), >= 48 px targets.
- No free decorations any more: the free decor catalogue is gone, the tutorial has no decor step (already true), wishes never
  ask for decor. Decor a player already has PLACED stays theirs: migration counts placed decor into `decorOwned`; storing a
  decor returns it to the inventory; placing requires an owned copy. No decor shop in this pass.

## 8. Signature placement moments (Mythic and Celestial)

- Server: on `Place`, if the building has a `signature` and `profile.city.signatures[id]` is not set, set it and add
  `{kind = "signature", id, x, z}` to `result.events` (once per save per building id; never on load, reconnect, move or re-place).
- Client: `Signature.play(model, id, {reducedMotion})` drives the `Anim` parts from the motion data and calls guarded
  `Fx.play("signature_<name>")` / `Sfx`; colourful and playful; <= 3.5 s; never blocks input or placement; at most 1 signature
  playing per client at a time (others queue or are skipped to the finished pose); observers within 80 studs see a cheap version.
  Reduced motion: the building appears finished with one soft static accent. Fx caps from the egg pass still apply.

## 9. File ownership (eight workers)

| Worker | Owns |
|---|---|
| T1 Inventory + phone | `src/client/Hud.luau`, `UI.luau`, `State.luau`, `HACClient.client.luau`, new `src/client/Inventory.luau`, `tools/icons.txt`, `docs/INVENTORY_UI.md` |
| T2 Plot expansion | new `src/shared/Land.luau` (pure), `src/tests/LandSpec.luau`, `src/shared/Grid.luau`, `src/client/Placement.luau`, new `src/client/LandView.luau`, `src/server/PlotService.luau`, `studio/BuildWorld.luau`, `docs/LAND_NOTES.md` |
| T3 City Level + saves | new `src/shared/CityLevel.luau` (pure), `src/tests/CityLevelSpec.luau`, `src/server/Rules.luau` (the ONLY Rules editor: integrates Land, CityLevel, themes, decor ownership, signature event), `Profiles.luau`, `Fixtures.luau`, `src/shared/Wishes.luau`, `Config.luau`, `Joy.luau`, `src/tests/RulesSpec.luau`, `SharedSpec.luau`, `src/server/Leaderboard.luau`, `src/client/Boards.luau`, `docs/CITY_LEVEL.md` |
| T4 Catalog, stock, odds | `src/shared/Buildings.luau`, `Eggs.luau`, `Blueprint.luau`, `Decor.luau`, `Tuning.luau` proposals (Fable applies), `src/shared/Shop.luau` + `Economy.luau` only if a generic fix is needed, `src/tests/CatalogSpec.luau`, `tools/themes_sim.py`, `docs/THEMES_SIM.md` |
| T5 Wild West set | `art/blender/hac_wildwest_v1.*`, `art/export/wildwest_v1/**`, `studio/ImportWildWest.luau`, `studio/WildWestManifest.luau`, `docs/ART_WILDWEST.md`, `evidence/<date>/themes/wildwest_*` |
| T6 Modern set | `art/blender/hac_modern_v1.*`, `art/export/modern_v1/**`, `studio/ImportModern.luau`, `studio/ModernManifest.luau`, `docs/ART_MODERN.md`, `evidence/<date>/themes/modern_*` |
| T7 Signature moments | new `src/client/Signature.luau`, `src/client/SignatureData.luau` (generated), `tools/signature_to_luau.py`, `src/client/Fx.luau`, `Sfx.luau`, `src/client/World.luau`, `HatchSequence.luau`, `docs/SIGNATURES.md` |
| T8 QA | `studio/QA_Themes.luau`, `tools/qa_themes.py`, `studio/RunTests.luau`, `docs/QA_THEMES.md`, `evidence/<date>/themes/qa/**` |
| Fable | `src/shared/Tuning.luau`, themed egg shells in `art/blender/hac_eggs_v2.py`, `src/server/Game.luau` + `Main.server.luau` wiring, this contract, integration, review |

## Tuning rulings (Fable, after T4's simulation; applied in `src/shared/Tuning.luau`)

- Themed eggs: base 1,000, +2,500 per earlier egg of that theme (`step = 2.5`), capped after 72 steps (181,000); chance 0.5, qty 1-2.
- Income per minute: Legendary 45, Mythic 65, Celestial 90. Pick costs: 10 / 25 / 60 / 120 stamps.
- Land: 2,500 / 20,000 / 80,000 / 250,000. T4 proposed 30,000 / 60,000 / 120,000 / 250,000 (bought when the plot fills, hours in);
  Fable lowered the first two so the first expansion is an early visible goal (inside the first hour) and the later ones are the long sinks.
- Wildcards stay classic-Rare only. `byFamily` stays classic-only (`byFamilyAll` for everything).
- Specs to fix at integration (their owners are done): SharedSpec building count/wildcard loop → `byTheme.classic`; EconomySpec
  "future rarity fallback" must use a made-up rarity; ShopSpec family count 3 → iterate `Tuning.SHOP`.
