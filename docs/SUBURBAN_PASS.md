# Classic Suburban pass: eight eggs, tighter grid, better placement (shared contract, owner: Fable)

Builds on the verified themes pass. Baseline: `checkpoints/2026-11-12_suburban_pass_baseline/` (sources + `HatchACity_baseline.rbxm`).
Earned coins only. No Robux, paid randomness, stealing, login pressure, uploads, publishing or spending. Vault read-only.
ONE Studio writer at a time, assigned by Fable. Until Fable says otherwise every assignment is FILES ONLY.
The Blender MCP bridge is DOWN this session: all Blender work uses background Blender
(`"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python <script> -- <args>`), one .blend per worker.
Studio is the Team Create place "Grow a City" (78764142489156); disk is the source of truth; sync with `tools/sync.py` + loader.

## 1. The eight shop eggs (ids final; numbers are STARTING values, worker 3 tunes, Fable applies to `Tuning.luau`)

The two free starter eggs (`starter_cozy`, `starter_sprout`) are separate and unchanged. Old egg types stay valid forever for
anything a save already holds. Each shop egg has its own theme and rolls ONLY buildings of that theme.

| # | Shop key | Egg id | Theme id | Player name | Pool | Top rarity | Start price | Stock |
|---|---|---|---|---|---|---|---|---|
| 1 | `Suburban` | `suburban` | `suburban` | Classic Suburban egg | 12 NEW (4 Common, 4 Rare, 3 Legendary, 1 Mythic) | Mythic | 30 | always, qty 2-3 |
| 2 | `Garden` | `sprout` (existing id) | `garden` | Garden Park egg | existing 5 Green classics | Rare | 150 | chance 0.8, qty 1-2 |
| 3 | `Cottage` | `cozy` (existing id) | `cottage` | Cottage Lane egg | existing 5 Home classics | Rare | 400 | chance 0.7, qty 1-2 |
| 4 | `Market` | `market` (existing id) | `marketstreet` | Market Street egg | existing 5 Shop classics | Rare | 900 | chance 0.6, qty 1-2 |
| 5 | `Storybook` | `storybook` | `storybook` | Storybook Village egg | 8 NEW (2 Rare, 2 Legendary, 2 Mythic, 2 Celestial), PLACEHOLDER art this pass | Celestial | 2,000 | chance 0.5, qty 1-2 |
| 6 | `WildWest` | `wildwest` | `wildwest` | Wild West egg | existing 8 | Celestial | 4,500 | chance 0.45, qty 1-2 |
| 7 | `Modern` | `modern` | `modern` | Modern egg | existing 8 | Celestial | 10,000 | chance 0.4, qty 1 |
| 8 | `Seaside` | `seaside` | `seaside` | Seaside Boardwalk egg | 8 NEW (2 Rare, 2 Legendary, 2 Mythic, 2 Celestial), PLACEHOLDER art this pass | Celestial | 25,000 | chance 0.3, qty 1 |

- The classic 15 buildings keep their ids, families and rarities; their `theme` field changes from `classic` to `garden` /
  `cottage` / `marketstreet` by family (`Buildings.byTheme.classic` must keep working as the union for old callers and tests).
  Starters still hatch `cozy_cottage` and `oak_tree`.
- Existing saves: everything owned stays; stamps keyed `Home`/`Green`/`Shop` stay valid as the books for cottage/garden/marketstreet.
- Each shop row shows: theme, exact price now, the next price after this purchase, stock ("n left" / "Sold out" / "Not today"),
  hatch time, odds per rarity and per building behind a labelled "Odds" button, and "working toward" (the theme's top building
  silhouette + collection progress n/N + stamps toward a pick).
- Every pull must be useful: any building earns coins, counts for City Level the first time, fills the theme collection, and a
  duplicate gives +2 stamps toward a guaranteed pick (existing Blueprint rule). Collection tiers give City XP (existing rule).

## 2. Classic Suburban catalog (ids and names final; all family `Home`; all 1 x 1 cell)

| id | name | rarity | idea (each needs its own silhouette) |
|---|---|---|---|
| `sb_porch_bungalow` | Porchlight Bungalow | Common | low single gable, full-width porch on tapered columns |
| `sb_cape_cottage` | Cape Cottage | Common | steep roof, two dormers, centre door, shutters |
| `sb_maple_ranch` | Maple Ranch | Common | long low hip roof, carport/garage wing, picture window |
| `sb_twin_gable` | Twin Gable Duplex | Common | two mirrored front gables, two doors, shared porch |
| `sb_foursquare` | Craftsman Foursquare | Rare | boxy two-storey, hip roof with a centre dormer, deep porch, brick piers |
| `sb_stone_cottage` | Stone Chimney Cottage | Rare | storybook cross-gable, big stone chimney, arched door |
| `sb_garden_colonial` | Garden Colonial | Rare | symmetrical two-storey, columned entry, side sunroom, clipped hedges |
| `sb_dormer_house` | Blue Dormer House | Rare | 1.5-storey with a long shed dormer, stone porch wall, bay window |
| `sb_wraparound` | Wraparound Porch House | Legendary | L-shaped porch wrapping two sides, stacked gables, porch swing |
| `sb_turret_house` | Turret Corner House | Legendary | round corner turret with a cone roof, patterned shingles, bay |
| `sb_stonegate_lodge` | Stonegate Lodge | Legendary | wide stone-and-timber lodge front, porte-cochère arch, twin chimneys |
| `sb_lantern_estate` | Lantern Hill Estate | Mythic | the showpiece Craftsman estate: layered cross-gables on three levels, deep porch on tapered stone-and-timber columns, a lantern cupola, stone gate piers; signature `estate_lights` |

Art direction (Fable): the user's photo (`docs/reference/suburban_ref_craftsman.png`): layered pitched roofs, deep porch,
tapered columns on stone or brick piers, shingle + stone accents, warm lit windows, a welcoming yard (path, hedges, flower
beds, a small tree) inside the footprint. One neighbourhood: shared palette (slate-blue and charcoal roofs, cream/sage/blue/
warm-grey siding, white trim, fieldstone, warm amber windows) and shared kit pieces, but every building reads by silhouette.
Same toy-like low-poly style as the themes pass. Envelope: footprint <= 7.4 x 7.4 studs at the CURRENT 8-stud cell (worker 8
may change the cell/scale: build to a parametric `FOOT` so a rescale is one number); heights Common <= 8, Rare <= 11,
Legendary <= 15, Mythic <= 19. Tri budgets: Common <= 1,300, Rare <= 1,600, Legendary <= 2,400, Mythic <= 3,200; <= 10 mesh
parts each. Rarity must read with effects OFF. The three Legendaries must be told apart at the normal game camera
(different massing: wide-L, tall-round-turret, broad-stone-arch). The Mythic must look special standing still.
Objects per building follow `docs/THEMES_PASS.md` section 3 exactly (`<id>_Base`, `<id>_stage1_lights`, optional
`<id>_stage2_extras`, `<id>_stage3_resident`; the Mythic also `<id>_anim_<Part>` + `signature_motion.json` with variants
`full` 2.5-3.5 s and `reduced` <= 0.5 s). Palette texture + UVs, `.mesh` v2.00 36-byte vertices, manifest, import recipe:
copy the pattern of `art/blender/hac_modern_v1.py` and `studio/ImportModern.luau`. Mesh ids `rbxasset://HAC/suburban_v1/<file>`.
`estate_lights`: the estate rises one level at a time, windows warm up level by level from the porch lantern upward, the
cupola lantern lights last; warm amber, cozy, not flashy.

Art files (three workers share ONE theme): each worker has its own generator and .blend and exports into its own subfolder,
all using the SHARED kit + palette module `art/blender/hac_suburban_kit.py` (owner: worker 5; workers 6 and 7 import it
read-only and may request additions in their notes; if the kit is not ready, start from your own copy of the helpers and
converge at the end). Worker 5: `hac_suburban_common_v1.*` → `art/export/suburban_v1/common/`; worker 6:
`hac_suburban_rare_v1.*` → `.../rare/`; worker 7: `hac_suburban_high_v1.*` → `.../high/`. Worker 7 also writes the merged
`art/export/suburban_v1/manifest.json`, `studio/SuburbanManifest.luau` and `studio/ImportSuburban.luau` over all three
subfolders, and the 12-building line-up render.

## 3. Catalog fields and effect triggers

- `Buildings` entry: `{id, name, theme, family, rarity, likes, wildcard, footprint = {1,1}, maxHeight, signature?, art}`.
  `art = "blender"` for the 12 Suburban + existing Blender ones; `"placeholder"` for the 16 Storybook/Seaside (worker 4 picks
  ids `st_*` / `ss_*`, names, families, 2 per rarity Rare..Celestial, all-ages, no text) and the 12 remaining classics.
- Effect triggers (client; all skippable, never delay the reward, never replay on rejoin/move/re-render, reduced-motion form):
  - Shop: egg pedestal idle shimmer by top rarity (static under reduced motion).
  - Hatch: existing sequence; rarity variants Common, Rare, Legendary, Mythic, Celestial (Uncommon maps to Common+).
  - Reveal card: existing; add collection progress line ("Classic Suburban 3/12") and stamps.
  - `place_settle` (EVERY placement and move): <= 0.35 s squash-and-settle of the building + a small dust ring mesh; reduced
    motion = none. Triggered locally at confirm (optimistic), corrected if the server refuses.
  - `place_first_<rarity>` (first time a building id is ever placed; from the server's `city_xp` first-placement event):
    Common/Rare a small star puff; Legendary a ring + sparkle; Mythic/Celestial = the existing signature path.
  - Mesh VFX pack (worker 10): Blender-built meshes with painted alpha textures, local-only
    (`rbxasset://HAC/vfx_v1/…`): `ring_soft`, `ring_stepped`, `dust_puff`, `sparkle_star`, `light_beam`, `confetti_sheet`,
    `crack_glow_arc`. Used through `Fx` with the existing caps (<= 6 emitters, <= 250 particles, <= 2 lights, plus <= 12 VFX
    mesh parts alive). No camera shake, no full-screen flash, brightness ramps >= 0.15 s.

## 4. Grid and placement

- The user says the plot grid feels too big. Cells are 8 studs; buildings are <= 7.4 wide; the camera sits high. Saved cell
  coordinates (integers) and land levels must stay valid. Worker 8 measures (cell size, gaps between buildings, overlay,
  camera framing, building scale vs avatar) and prepares TWO switchable options behind `Config`:
  A) keep 8-stud cells; make it feel tighter: buildings fill the cell (art scale-up at render time toward ~7.8), quieter
  overlay, closer/steeper Build view, smaller porch gap; B) 6-stud cells with all building art scaled 0.75 and the plot,
  land strips, borders, camera and map re-fitted (plots become 48 wide; street/front paths adjust). Nothing may hard-code 8.
  Fable picks after seeing before/after at normal play distance and in a phone frame.
- Placement (worker 9): clean snap (ghost eases to the cell in <= 60 ms, logical cell exact), readable valid/blocked preview
  (shape + word + colour: "Free" tick / "Taken" cross; blocked cells outlined), stable rotation (90-degree steps, no drift,
  rotation kept between placements), immediate confirmation (optimistic local place + settle, server-corrected), pick up /
  move / cancel / store on phone (drag then confirm; big buttons) and desktop (click, R rotate, Esc cancel, drag to move),
  camera does not jump, Likes preview on the ghost. Never place on finger-up.

## 5. File ownership (12 assignments)

| # | Assignment | Owns |
|---|---|---|
| 1 | Vault research + egg-loop comparison | `docs/RESEARCH_EGG_LOOP.md` |
| 2 | Reward + Craftsman research | `docs/RESEARCH_REWARDS_CRAFTSMAN.md` |
| 3 | Economy model | `tools/eggs8_sim.py`, `docs/ECONOMY_8EGGS.md` (proposes Tuning; Fable applies) |
| 4 | Egg shop + catalog | `src/shared/{Buildings,Eggs,Blueprint,Shop}.luau`, `src/server/{Rules,Fixtures,Profiles}.luau`, `src/tests/{CatalogSpec,ShopSpec,RulesSpec,SharedSpec}.luau`, `src/client/{ShopPanel,Boards,Inventory}.luau`, `studio/BuildPlaceholders.luau` (Storybook/Seaside placeholder models + 2 egg placeholders), `docs/CATALOG_8EGGS.md` |
| 5 | Suburban Commons (Blender) | `art/blender/hac_suburban_kit.py`, `hac_suburban_common_v1.*`, `art/export/suburban_v1/common/**`, `docs/ART_SUBURBAN_COMMON.md` |
| 6 | Suburban Rares (Blender) | `art/blender/hac_suburban_rare_v1.*`, `art/export/suburban_v1/rare/**`, `docs/ART_SUBURBAN_RARE.md` |
| 7 | Suburban Legendaries + Mythic (Blender) | `art/blender/hac_suburban_high_v1.*`, `art/export/suburban_v1/high/**`, merged manifest + `studio/SuburbanManifest.luau` + `studio/ImportSuburban.luau`, `docs/ART_SUBURBAN_HIGH.md`, `evidence/2026-11-12/suburban/art_*` |
| 8 | Plot grid | `src/shared/{Config,Grid,Land}.luau`, `src/tests/LandSpec.luau`, `src/server/PlotService.luau`, `studio/{BuildWorld,BuildStreet}.luau`, `src/client/LandView.luau`, `docs/GRID_NOTES.md` |
| 9 | Placement controls | `src/client/{Placement,Hud,UI,State,HACClient.client}.luau`, `docs/PLACEMENT_NOTES.md` |
| 10 | Animation + VFX | `art/blender/hac_vfx_v1.*`, `art/export/vfx_v1/**`, `src/client/{Fx,Sfx,HatchSequence,HatchMotionData,Signature,SignatureData,World}.luau`, `tools/{motion_to_luau,signature_to_luau}.py`, the Suburban + Storybook + Seaside egg shells in `art/blender/hac_eggs_v2.py` and `tools/vox_to_rbxmesh.py`, `studio/{ImportEggs,EggManifest,ImportVfx}.luau`, `docs/VFX_NOTES.md` |
| 11 | QA: economy, shop, pool | `studio/QA_Eggs8.luau`, `tools/qa_eggs8.py`, `docs/QA_EGGS8.md`, `evidence/2026-11-12/suburban/qa_a/**` |
| 12 | QA: placement, saves, perf, regressions | `studio/QA_Placement.luau`, `tools/qa_placement.py`, `studio/RunTests.luau`, `docs/QA_PLACEMENT.md`, `evidence/2026-11-12/suburban/qa_b/**` |
| Fable | `src/shared/Tuning.luau`, `src/server/{Game,Main.server}.luau`, this contract, integration, review |

## Rulings after the reward + Craftsman research (Fable)

- ADOPT: per-tier height bands inside the envelope (Rares about 8.5-10 studs, Legendaries 12-14.5, Mythic 17-18); each
  Legendary carries one unique piece (wide-L porch / round turret / stone arch); the estate alone has three roof tiers, a
  lantern cupola and gate piers at the front edge of the cell. The modelling briefs in `docs/RESEARCH_REWARDS_CRAFTSMAN.md`
  are the per-building direction for workers 5-7.
- ADOPT: every reveal card shows the four payoffs: coins per minute, "First in your city! +XP" (first placement only),
  "<Theme> n/N", and stamps on duplicates. Collection milestones at half, three quarters and complete.
- ADOPT: crack-glow colour comes from the server result only (never random, never a near-miss).
- NOT ADOPTED: a 4-5 s Mythic reveal with the world dimmed and HUD hidden. Timings stay as built (card <= 2.2 s Common,
  <= 3.2 s top tier, tap to skip at any time); the reward is granted before any animation.
- NOT IN THIS PASS: NPC visitors, dusk porch lights, name-plate set badges, suggested front-row cells.

## Rulings after the egg-loop research (Fable)

- ADOPT: all eight eggs visible in the world (pedestal + price plate per row; #8 builds the pedestals, #4 renders them,
  #10 adds the idle shimmer). Today `Boards.luau` only renders the three classic pedestals: fix.
- ADOPT: no reachable egg price may exceed the wallet cap (999,999). #3 proposes ladders that stay under it; #4 adds a
  ShopSpec check that every reachable price for every key is <= `Tuning.WALLET_CAP`.
- ADOPT: stamps are shown as a guarantee counted in eggs ("about 13 more eggs, then pick any Legendary") on the shop row and
  in the Book; the reveal card says New (with collection n/N) or Again (+2 stamps and its coins per minute).
- ADOPT, narrowly: a tier hint during the hatch is allowed ONLY after the server has replied and ONLY on the last crack beat
  (`crack3`): the crack glow takes the result tier's colour and shape cue. Nothing before the Hatch tap may hint at the result
  (the roll does not exist yet); the Peek stage stays generic.
- NOT IN THIS PASS: a server-wide banner when another player hatches a Mythic or Celestial; any feed, treadmill or stealing mechanic.

## Ruling on old purchase history (Fable)

- The old rows `Green`/`Home`/`Shop` become `Garden`/`Cottage`/`Market` at much higher base prices. Their lifetime repeat
  counts (`shop.count`) are RESET TO ZERO on migration (old purchases were made on a different, cheaper ladder; carrying the
  count would punish existing players). The in-window allowance (`shop.bought`) maps across unchanged. `WildWest`/`Modern`
  counts are kept. #4: implement and test; #11: check for it.
- Egg names come from one place (`Eggs.nameOf`): #9 fix `UI.luau`, #4 fix `Boards.luau`. `Hud.luau` must not read
  `Tuning.SHOP.Green`: use the first ladder row.

## Tuning applied (Fable, from `docs/ECONOMY_8EGGS.md`)

`Tuning.SHOP` now has the eight rows with the proposed bases, steps and caps (30 / 150 / 600 / 2,000 / 10,000 / 40,000 /
120,000 / 300,000), `Tuning.SHOP_LADDER` gives the order, Uncommon income is 20, `THEME_PICK_COST.Common = 5`.
Land is 20,000 / 120,000 / 350,000 / 800,000 (the model proposed 40,000 for the first level; Fable halved it so the first
expansion lands in a regular player's second or third session). Egg weights and hatch times (per-type `firstHatchSeconds`:
suburban 20 s, sprout 45, cozy 60, market 90, storybook 180, themed 300) are #4's to put in `Eggs.luau` from that doc.
The Studio-only `shopWindow("rare_present" | "rare_absent")` now keys on the Seaside row.
