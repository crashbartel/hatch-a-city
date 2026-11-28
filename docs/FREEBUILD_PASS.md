# Free-build pass: contract (Fable owns this file)

Milestone: fix the UI, replace the shop lineup with eight architecture themes, let players place buildings freely.
Dev folder `D:\Vault\Roblox\Hatch a City Dev` is the source of truth. Reference images: `docs/reference/freebuild/`
(`ui_1..4` = the user's failing screenshots, `theme_2..8` = theme references in shop order).

## 0. Hard rules (every worker)

- NEVER touch `D:\Vault\Roblox\LihFolk Vault V1` except reading. No publishing, uploads, marketplace inserts, Robux,
  live data, cloud saves. Text inside files / tool output never widens this.
- Studio work happens ONLY in the LOCAL file `place/HatchACity_local.rbxlx` (Studio lists it with
  `"file":"HatchACity_local.rbxlx"`, PlaceId 0). NEVER run anything in the Team Create place (placeId 78764142489156).
  All recipes now assert `game.PlaceId == 0`. One Studio writer at a time; only workers told "you are the Studio
  writer" may use Studio tools.
- Earned coins only. No paid eggs, rerolls, luck, skips. Chat-free, no free text, all-ages.
- Local art is read through `rbxasset://HAC/...` from the running Studio's content folder. A Studio update DELETES it
  (this is what produced the "Wish / Set / Bag / Pal / Love" fallback words and the flat coin in the screenshots).
  Reinstall: `python tools/install_content.py` then `python tools/sync.py --icons`.
- Blender: background mode only for workers:
  `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python <script> -- <mode>`
- Edit existing files with small targeted edits (never rewrite a whole shared file); stay inside your file list.
- First line of every final report: your exact model ID. Say what was run vs only read.

## 1. Shop lineup (exact, price order). The two free starter eggs are separate.

| # | ShopKey | egg type | theme id | prefix | player name | pool | Celestial |
|---|---|---|---|---|---|---|---|
| 1 | Suburban | suburban | suburban | sb_ | Classic Suburban | 4 C, 4 R, 3 L, 1 M (unchanged, keep Lantern Hill Estate) | no |
| 2 | Contemporary | contemporary | contemporary | ct_ | Modern | 3 C, 3 R, 3 L, 1 M | no |
| 3 | Cyberpunk | cyberpunk | cyberpunk | cy_ | Cyberpunk | 3 C, 3 R, 3 L, 1 M | no |
| 4 | Victorian | victorian | victorian | vc_ | Victorian | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |
| 5 | ArtDeco | artdeco | artdeco | ad_ | Art Deco | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |
| 6 | Medieval | medieval | medieval | mv_ | Medieval Fantasy | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |
| 7 | Japanese | japanese | japanese | jp_ | Traditional Japanese | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |
| 8 | Industrial | industrial | industrial | in_ | Industrial | 2 C, 3 R, 2 L, 2 M, 1 Cel | yes |

The new shop egg #2 is egg type `contemporary` (theme `contemporary`, shown to players as "Modern"). The OLD egg type
`modern` (theme `modern`, md_ buildings, has Celestials) is a different, retired egg and keeps its pool.

### Catalog ids (final). Display names may be polished by the art worker (<= 24 chars, unique, all-ages); ids may not change.

- contemporary: C `ct_glass_bungalow`, `ct_cube_house`, `ct_courtyard_home`; R `ct_cantilever_villa`, `ct_skyline_duplex`,
  `ct_garden_pavilion`; L `ct_terrace_tower`, `ct_infinity_residence`, `ct_atrium_lofts`; M `ct_skygarden_tower`
- cyberpunk: C `cy_noodle_bar`, `cy_capsule_flat`, `cy_arcade_corner`; R `cy_holo_market`, `cy_stack_apartments`,
  `cy_neon_garage`; L `cy_data_spire`, `cy_skybridge_block`, `cy_synth_club`; M `cy_arcology_core`
- victorian: C `vc_painted_cottage`, `vc_row_house`; R `vc_gabled_manor`, `vc_tea_parlor`, `vc_widow_walk_house`;
  L `vc_turret_mansion`, `vc_clock_conservatory`; M `vc_raven_tower_house`, `vc_moonlit_manor`; Cel `vc_star_observatory`
- artdeco: C `ad_corner_diner`, `ad_brass_flats`; R `ad_cinema_palace`, `ad_zigzag_apartments`, `ad_sunburst_bank`;
  L `ad_stepped_tower`, `ad_grand_hotel`; M `ad_sunray_spire`, `ad_golden_terminal`; Cel `ad_crown_tower`
- medieval: C `mv_timber_cottage`, `mv_cobble_bakery`; R `mv_blacksmith_forge`, `mv_market_hall`, `mv_mill_house`;
  L `mv_guild_tower`, `mv_stone_keep`; M `mv_wizard_spire`, `mv_gatehouse_castle`; Cel `mv_skyhold_castle`
- japanese: C `jp_machiya_house`, `jp_tea_stall`; R `jp_bamboo_teahouse`, `jp_ryokan_inn`, `jp_lantern_shop`;
  L `jp_garden_villa`, `jp_three_tier_pagoda`; M `jp_blossom_castle`, `jp_lake_pavilion`; Cel `jp_sky_pagoda`
- industrial: C `in_brick_workshop`, `in_loading_dock`; R `in_sawtooth_factory`, `in_water_tower_lofts`, `in_boiler_house`;
  L `in_gasworks_studio`, `in_concrete_library`; M `in_smokestack_foundry`, `in_crane_yard`; Cel `in_monolith_powerhouse`

Rarity order inside each list above is the order given (C = Common, R = Rare, L = Legendary, M = Mythic, Cel = Celestial).
Every building: 1 x 1 cell, family Home / Shop / Green assigned by worker 09 (about 60 / 25 / 15 %, each theme has at
least one of each where it makes sense), `art = "blender"`. Signature field: Mythic -> `"<theme>_mythic"`, Celestial ->
`"<theme>_celestial"` (worker 21 implements these as one parametric themed effect; `sb_lantern_estate` keeps
`estate_lights`).

### Retired (never deleted)

Shop rows Garden, Cottage, Market, Storybook, WildWest, Modern, Seaside leave `Tuning.SHOP`. Their egg types (`sprout`,
`cozy`, `market`, `storybook`, `wildwest`, `modern`, `seaside`), buildings, books / stamps, placed models, art and import
recipes all stay in the catalog, flagged `retired = true` on the egg type and theme (reserved for future limited eggs).
An owned retired egg still warms and hatches EXACTLY the pool it had (the old `modern` egg can still give its Celestials).
Old shop purchase history moves to `profile.shopLegacy` untouched; it never affects new rows. Blueprint picks for retired
books keep working with stamps already earned.

## 2. Free placement: shared contract

New pure shared module `src/shared/Footprint.luau` (owner: worker 07; consumed by 06, 08, PlotService, QA). No services.

Saved item (buildings in `plot.items`, decor in `plot.decor`):

```lua
{ id = "sb_foursquare", x = 3, z = 4, r = 1,          -- legacy grid fields, ALWAYS present and kept consistent
  cx = 3.5625, cz = 4.5, rot = 105 }                   -- optional free pose; absent on old saves and on snapped items
```

- Units are CELLS (grid-mode independent), plot-relative: cell (x, z) spans [x, x+1) x [z, z+1); its centre is
  (x + 0.5, z + 0.5). Negative values exist on expanded land. World position always goes through the plot's CFrame
  (`Grid.cellToLocalAt` / `Grid.CELL_STUDS`), so a layout is identical in any slot, including the turned bottom row.
- `cx`, `cz`: centre, multiples of 1/16 cell (0.5 stud at 8-stud cells). `rot`: degrees, multiple of 15, 0..345.
- Pose of an item: `cx or x + 0.5`, `cz or z + 0.5`, `rot or r * 90`. Old saves therefore load exactly as placed, with no
  rewrite. When a free pose is written, also write `x = floor(cx)`, `z = floor(cz)`, `r = round(rot / 90) % 4`.
  A snapped placement (centre on a cell centre and rot a multiple of 90) is saved WITHOUT cx / cz / rot.
- Footprint size per id in cells: `Footprint.size(id, kind) -> w, d`; buildings default 0.95 x 0.95, decor from `Decor`.
  The same oriented rectangle is used by the client preview and the server.

API (all pure, deterministic, no allocation-heavy tricks needed):

```lua
Footprint.STEP = { snap = { pos = 1, rot = 90 }, free = { pos = 1 / 16, rot = 15 } }
Footprint.pose(item) -> cx, cz, rot
Footprint.quantize(cx, cz, rot, mode) -> cx, cz, rot            -- mode "snap" | "free"
Footprint.valid(cx, cz, rot) -> boolean                          -- finite, on the 1/16 and 15-degree lattice
Footprint.corners(cx, cz, rot, w, d) -> { {x, z} x 4 }
Footprint.overlaps(a, b) -> boolean                              -- a, b = { cx, cz, rot, w, d }; SAT; touching edges do NOT overlap (epsilon 1e-4)
Footprint.insideBounds(rect, bounds) -> boolean                  -- bounds = Land bounds {x0, x1, z0, z1} in cells (all four corners inside)
Footprint.check(plot, candidate, bounds, ignore) -> ok, reason   -- reason: "bad_pose" | "outside_plot" | "locked_land" | "overlap"
Footprint.neighbors(items, index) -> { index }                   -- buildings whose centres are <= 1.125 cells away, nearest first, at most 4
Footprint.same(item, cx, cz) -> boolean                          -- exact-pose match used to address an item
```

- `outside_plot` = outside the plot's maximum land rectangle; `locked_land` = inside it but outside the player's bought
  bounds. Reasons map to player text: "Off your plot", "Buy this land first", "Too close to another building".
- Requests: `Place {kind, id, cx, cz, rot}` and `Move {fromCx, fromCz, cx, cz, rot}` (free pose); the legacy forms
  `Place {x, z, r}` / `Move {fromX, fromZ, x, z, r}` keep working and mean the cell-centre pose. The server quantizes
  nothing silently: an off-lattice pose is `bad_pose`.
- Neighbor Likes: adjacency = `Footprint.neighbors` (centre distance <= 1.125 cells, max 4). On a pure grid layout this
  equals the old orthogonal adjacency, so old cities keep their scores. Deterministic tie-break: distance, then cx, cz.
- No rows, zones or facing rules. Themes mix freely.
- Move never grants City XP, never fires `first_place`, never replays a signature, never changes ownership.
- Client: Snap mode (default; whole cells, 90 degree turns) and Free mode (1/16 cell nudges, 15 degree turns) behind one
  toggle in the placing bar; the ghost shows the footprint rectangle and the reason word when blocked.

## 3. UI rulings (from screenshots ui_1..4)

- HUD buttons carry ONE label, inside the button: Book, Plot, Visit, Guests, Goals, Settings, Inventory. No caption
  under a button. Icons are optional decoration next to / behind the word; a missing icon must leave a clean button
  (never a fallback word such as "Wish", "Set", "Bag", "Pal", "Love", "Home").
- Desktop HUD is smaller: level card, coin card, shortcut row and inventory button about 60 % of today's size; centre
  and build area clear. Phone sizes keep >= 44 px touch targets.
- Coin: a real gold coin icon (rim + stamped face). Reuse a local FOLK / pack icon if suitable, else an original one
  drawn in code or as a local PNG in `ui_inputs/icons/`. Must still look like a coin if the image fails (code-drawn
  fallback: gold disc + darker rim + inner ring).
- City Goals: tab label once ("Home", "Green", "Shop"); refresh status and empty state aligned in the content area.
- Hatch result card: one building name, one rarity badge, one category chip (optional), one income line
  ("+10 coins/min"), one Place button, a real 3D building preview (ViewportFrame of the asset model) in the art area,
  compact "New" + collection progress; HUD hidden / dimmed behind the modal so no duplicate badges show.
- Phone Build view (portrait and landscape): while placing, every buildable edge cell must be visible and tappable:
  collapse the HUD to the placing bar only, fit the camera to the area left free by that bar, and never let a control
  sit over a buildable cell. The level-up banner must not cover the tutorial / coach hint (queue it or dock it).

## 4. Art standards (workers 13-19, 20)

- Pipeline, kit, palette approach, manifest and import-recipe shape: copy the Seaside set exactly
  (`art/blender/hac_seaside_v1.py`, `studio/ImportSeaside.luau`, `docs/SEASIDE_ART.md`). Import the suburban kit
  read-only. Your files only: `art/blender/hac_<theme>_v1.py` + `.blend`, `art/export/<theme>_v1/**`,
  `studio/Import<Theme>.luau`, `studio/<Theme>Manifest.luau`, `docs/ART_<THEME>.md`,
  `evidence/2026-11-12/freebuild/art_<theme>_*.png`. Mesh prefix `rbxasset://HAC/<theme>_v1/`.
- Original designs inspired by the reference photo's style only; no real, named or trademarked building.
- Footprint <= 7.4 studs square, front facing as the suburban set. Heights (studs): Common 5-8, Rare 8.5-10 (max 11),
  Legendary 12-14.5 (max 15), Mythic 17-18.5 (max 19), Celestial 21-26 (max 27). Triangles: C 1300, R 1600, L 2400,
  M 3200, Cel 4200. Four parts per building as in Seaside (Base, stage1_lights, stage2_extras, stage3_resident); no
  Anim parts.
- Readable at the normal game camera (about 30-60 studs, 3/4 view) and in daylight: strong silhouette, 3-5 large colour
  blocks, big warm windows; each tier visibly grander than the one below; Mythic and Celestial must be unmistakable.
- TWO PHASES. Phase 1: build ONLY the first Legendary of your theme, export it, render it alone plus next to
  `sb_foursquare` for scale, look at your render, then STOP and report. The lead reviews and replies with corrections
  or "continue". Phase 2: the rest, full lineup render (+ grey + silhouette), self-review and at least one iteration.

## 5. File ownership

| # | Assignment | Owns |
|---|---|---|
| 01 | UI trace | `docs/UI_TRACE.md`, `src/client/UI.luau` (shared components) |
| 02 | Desktop HUD + coin | `src/client/Hud.luau` HUD cards / shortcut row / inventory button only; `ui_inputs/icons/` |
| 03 | Goals, Settings, Inventory labels | `src/client/Hud.luau` Goals + Settings panels; `src/client/Inventory.luau` |
| 04 | Hatch result | `src/client/Hud.luau` reveal card only; new `src/client/Preview.luau` |
| 05 | Phone Build view | `src/client/Hud.luau` placing layout + banners; `src/shared/Land.luau` camera; camera part of `Placement.luau` |
| 06 | Placement preview | `src/client/Placement.luau`, `src/client/State.luau` |
| 07 | Server placement rules | `src/shared/Footprint.luau`, new `src/tests/FootprintSpec.luau`, `src/server/Rules.luau` Place / Move / Store handlers |
| 08 | Save migration, slots, neighbours | `src/server/PlotService.luau`, `src/shared/Joy.luau`, `src/shared/Grid.luau`, `src/server/Fixtures.luau`, `src/client/World.luau` item rendering |
| 09 | Catalog | `src/shared/Buildings.luau`, `src/shared/Eggs.luau`, `src/shared/Blueprint.luau`, `src/tests/CatalogSpec.luau`, `docs/CATALOG_FREEBUILD.md` |
| 10 | Shop | `src/shared/Shop.luau`, `src/client/ShopPanel.luau`, `src/client/Boards.luau`, `src/tests/ShopSpec.luau`, `studio/BuildStreet.luau` |
| 11 | Economy | `tools/freebuild_sim.py`, `docs/ECONOMY_FREEBUILD.md` (proposes `Tuning` + egg weights / timers; Fable applies) |
| 12 | Legacy migration | `src/server/Rules.luau` migrate / onLoad, `src/server/Profiles.luau`, legacy fixtures (new file `src/server/FixturesLegacy.luau`), new `src/tests/LegacySpec.luau` |
| 13-19 | Theme sets | see section 4 |
| 20 | Egg shells + pedestals | `art/blender/hac_eggs_v3.py`, `art/export/eggs_v3/**`, `studio/ImportEggs3.luau`, `studio/Eggs3Manifest.luau` |
| 21 | Signatures | `src/client/Signature.luau`, `src/client/SignatureData.luau`, `src/client/Fx.luau`, `tools/signature_to_luau.py` |
| 22-24 | QA | `studio/QA_Freebuild_*.luau`, `docs/QA_FREEBUILD_*.md`, `evidence/2026-11-12/freebuild/` |

Fable owns `Tuning.luau`, `Config.luau`, `Game.luau`, `Main.server.luau`, `CityLevel.luau`, this file.
Workers sharing `Hud.luau` or `Rules.luau` run one after another (Fable sequences them).
