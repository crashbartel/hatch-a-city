# Research: Classic Suburban modelling briefs + what makes high-tier pulls rewarding

Owner: assignment 2 (files only). Inputs: `docs/SUBURBAN_PASS.md` section 2, `docs/reference/suburban_ref_craftsman.png`,
`evidence/2026-11-12/themes/{modern,wildwest}_lineup_final.png`, seven vault notes, public web (read 2026-11-12).
Labels: **Observed** (source + date), **Secondary** (fan wiki / guide / retailer), **Hypothesis** (mine, untested).

## 1. Twelve modelling briefs (for workers 5, 6, 7)

**Camera rule (Hypothesis, from the line-up renders):** from the high three-quarter camera the roof is the silhouette and
the porch is the face. Spend triangles there; paint muntins, shingles, half-timber and stone joints into the texture.
Exaggerate Craftsman details 1.5-2x or they vanish. Every house keeps the photo's recipe: lit windows, one stone/brick
accent, a path, a hedge or bed, white trim.

**Style facts:** Craftsman = low gables, wide eaves, exposed rafter tails, knee braces, short tapered columns on heavy
stone/brick piers, deep porch ([Santa Barbara guide](https://santabarbaraca.gov/sites/default/files/2022-05/Historic-Architectural-Styles-Guide_Craftsman.pdf);
[Vancouver Heritage Foundation](https://www.vancouverheritagefoundation.org/house-styles/craftsman-bungalow/); [Duluth
Preservation](https://duluthpreservation.org/resources/architectural-guide/), which also covers Foursquare, Cape Cod,
Ranch, Colonial and Tudor below). Windows: double-hung with divided upper sash (4-over-1, 6-over-1), grouped in twos and
threes ([Fine Homebuilding](https://www.finehomebuilding.com/2011/11/10/character-defining-windows)). Historic palettes
were earth tones with cream trim ([houseplans.co](https://houseplans.co/articles/colors-painting-historic-craftsman-home-plans/),
Secondary); the contract palette is the modern version and matches the photo.
**Kit:** `tapered_column_on_pier`, `rafter_tail_strip`, `knee_brace`, `window_4over1` (1/2/3), `shutter`, `gable_vent`,
`chimney_stone`, `chimney_brick`, `hedge_block`, `flower_bed`, `path_flagstone`, `tree_round`, `lamp_post`.

Pitch shorthand: low = about 25-30 deg, moderate = 35-40 deg, steep = 45-60 deg. Envelope 7.4 x 7.4 studs (build to `FOOT`).

Each brief: features (5-8), **Exaggerate / Drop**, **Differs**. Heights are targets inside the contract caps.

### Common (h <= 8, <= 1,300 tris)

**`sb_porch_bungalow` Porchlight Bungalow** (Craftsman bungalow). *Silhouette: one low, wide front gable sitting on a full-width porch.*
- Single front gable, low pitch, 0.5-stud eave overhang; h about 5.5.
- Full-width porch under the main roof; 2 tapered columns on fieldstone piers, no middle post (Vancouver HF).
- Rafter-tail strips; 2 knee braces under the gable; attic vent.
- Triple 4-over-1 window beside the door; one porch lantern (the "porchlight").
- Sage siding, charcoal roof.
- **Exaggerate** porch depth (about 35% of footprint), column taper. **Drop** second storey, chimney.
- **Differs:** the only Common whose porch is the whole front; lowest gable in the set.

**`sb_cape_cottage` Cape Cottage** (Cape Cod). *Silhouette: steep side-gabled triangle with two dormer "ears".*
- Steep (about 50 deg) side gable, 1.5 storey; h about 7.
- Two symmetrical gable dormers; brick chimney on the ridge.
- Centre door with tiny pediment and stoop, no porch; multi-pane windows with shutters (Duluth).
- Cream clapboard, slate-blue roof, blue shutters; short white picket fence.
- **Exaggerate** roof steepness, dormers. **Drop** rafter tails, columns (Capes are plain).
- **Differs:** only Common with no porch and a side gable: a triangle, not a wedge.

**`sb_maple_ranch` Maple Ranch** (ranch). *Silhouette: a long, low hip roof across the whole cell, with a garage notch.*
- Single storey, low hip roof (about 22 deg), wide eaves; h about 4.5 (lowest in the set).
- Garage/carport wing at one end under a slightly lower roof, panelled door.
- One big single-pane picture window with shutters.
- Brick wainscot, warm-grey siding, charcoal roof.
- Round red-orange maple in the yard (the name).
- **Exaggerate** width (full 7.4), roof flatness. **Drop** gables, dormers, columns.
- **Differs:** the only horizontal bar; no gable triangle anywhere.

**`sb_twin_gable` Twin Gable Duplex** (Craftsman duplex). *Silhouette: two identical front gables side by side, an "M".*
- Two mirrored front gables, moderate pitch, valley between; h about 7.
- Two doors (blue and red: two homes), two pairs of 4-over-1 windows.
- Shared porch, 3 tapered columns on brick piers, middle one on the party line.
- Knee braces in each gable, rafter tails.
- **Exaggerate** symmetry and the valley notch. **Drop** chimney.
- **Differs:** the only double peak; mirrored, never mistaken for the bungalow.

### Rare (h <= 11, <= 1,600 tris)

**`sb_foursquare` Craftsman Foursquare** (American Foursquare). *Silhouette: a tall cube with a pyramid hat and one dormer "eye".*
- Two-storey square box, low hip roof, wide eaves (Duluth); h about 10.
- One centred hipped dormer.
- Full-width one-storey porch, square tapered columns on red brick piers, broad steps.
- Symmetrical windows: 2 up; door + window down. Cream siding, charcoal roof.
- **Exaggerate** boxiness, eave depth. **Drop** gables, bays.
- **Differs:** the only pyramid roof; vs Garden Colonial no side gable, no portico.

**`sb_stone_cottage` Stone Chimney Cottage** (Tudor-ish storybook). *Silhouette: steep crossed gables leaning on one fat stone chimney.*
- Steep (55-60 deg) cross-gable, one eave dropping low; h about 9.
- Huge tapered fieldstone chimney on the front-side face, above the ridge.
- Round-arched door (Tudor: arched doors, steep gables, big chimneys; Duluth).
- Half-timber painted in the front gable; one diamond-pane window (painted); window box; curved flagstone path.
- **Exaggerate** chimney mass, roof steepness. **Drop** porch, rafter tails.
- **Differs:** the fairy-tale outline; its chimney foreshadows Stonegate's stone.

**`sb_garden_colonial` Garden Colonial** (Colonial Revival). *Silhouette: a symmetrical two-storey box with a white columned entry and a glass box on one side.*
- Side gable, moderate pitch, two storeys; h about 9.5.
- Centre door under a pediment on 2 round white columns.
- Strict symmetry: 2 windows each side below, 3 above, black shutters.
- One-storey glass sunroom wing (flat roof, white rail).
- Two clipped hedge cones at the path, low box hedge in front.
- **Exaggerate** symmetry, white trim. **Drop** knee braces, tapered columns (wrong style).
- **Differs:** the only formal classical house; the sunroom breaks the box sideways.

**`sb_dormer_house` Blue Dormer House** (1.5-storey Craftsman, like the photo). *Silhouette: a long roof sweeping low to the front, broken by one wide shed dormer.*
- Side gable whose front slope sweeps down over an integral porch; h about 8.5.
- Shed dormer across about 70% of the front, 3 windows.
- Low fieldstone porch wall with short tapered columns on it.
- Three-sided bay window on the porch-free end.
- Slate-blue shingle siding (the photo's blue-grey), white trim.
- **Exaggerate** the sweep and the dormer's flat line. **Drop** chimney if over budget.
- **Differs:** the only roof sweeping onto the porch; the blue house.

### Legendary (h <= 15, <= 2,400 tris): wide-L, tall-round, broad-arch

**`sb_wraparound` Wraparound Porch House** (Craftsman / late Queen Anne). *Silhouette: a wide L of porch roof wrapping two faces, stacked gables climbing at the corner.*
- Two storeys + attic gable stacked over a larger gable (the photo's centre); h about 12.
- L-shaped porch on front and one side, one continuous low roof turning the corner.
- 6-7 tapered columns on stone piers, white rail.
- Porch swing at the corner (the `stage3_resident` can sit there).
- Grouped 4-over-1s on both floors, knee braces, rafter tails.
- **Exaggerate** porch length and the corner turn (reads at every rotation). **Drop** chimney, bay.
- **Differs:** widest Legendary; the only porch on two faces; pointy but not tall.

**`sb_turret_house` Turret Corner House** (Queen Anne). *Silhouette: a tall round tower with a witch's-hat cone, the tallest point on the street.*
- 8-10-sided turret at the front corner above the main roof; steep cone + finial; h about 14.5.
- Fish-scale shingle band painted on turret and front gable (Queen Anne: towers, patterned shingles, asymmetry; [Wikipedia](https://www.wikipedia.org/wiki/Queen_Anne_Style_(US))).
- Steep front gable on a two-storey body, bay window under it.
- Small entry porch, turned posts, little spindle frieze.
- Blue-grey body, cream trim, slate cone, one accent colour on the shingle band.
- **Exaggerate** turret height, cone steepness. **Drop** wide porch, stone.
- **Differs:** narrowest and tallest Legendary; the only round form in the theme.

**`sb_stonegate_lodge` Stonegate Lodge** (Adirondack lodge). *Silhouette: a broad, heavy stone front pierced by a big arch, two chimneys like bookends.*
- Fieldstone ground storey, dark-stained timber/shingle upper, wide moderate gable; h about 12.
- Porte-cochere: projecting round stone arch on two piers with its own small gable.
- Twin stone chimneys at both gable ends (Great Camps: massive stone chimneys, granite bases, deep timber eaves; [Hamilton College](https://courses.hamilton.edu/history-of-adirondack-architecture/great-camp-style)).
- Exposed log purlin ends; log rail on a short balcony; lamp post at the arch.
- Warm-grey stone, brown timber, charcoal roof.
- **Exaggerate** width, stone mass, the arch opening (a dark hole reads at any size). **Drop** tapered columns.
- **Differs:** heaviest, most horizontal Legendary; the only one with a hole through it.

### Mythic (h <= 19, <= 3,200 tris)

**`sb_lantern_estate` Lantern Hill Estate** (the photo, distilled). *Silhouette: a stepped pyramid of three nested gables crowned by a glowing lantern cupola, framed by two stone gate piers.*
- Three roof tiers stepping back: porch roof, second-storey cross-gables, attic gable with a 4-over-1 (photo centre); h about 17-18 to the finial.
- Deep porch: tapered timber columns on half-height stone piers; stone accent wing with blue shutters (photo right).
- Lantern cupola on the top ridge: glazed box, tiny hip roof.
- Two stone gate piers with lantern caps at the footprint's front edge, flagstone path between.
- Layered yard: hedges, two flower beds, one small tree (photo left).
- Most warm windows in the set, grouped by level for `estate_lights`: porch lantern, level 1, level 2, attic, cupola.
- Part split suggestion (worker 7 decides, <= 10 mesh parts): `_anim_Level1..3`, `_anim_Cupola`, glow per level.
- **Exaggerate** tier stepping and cupola. **Drop** upper-tier rafter tails if over budget.
- **Differs:** the only three-tier roof, cupola and gate piers; uses the Legendaries' language (porch, stone, height) without copying a massing.

## 2. Reward findings

### (a) Observed

1. **Honest tell.** Hearthstone: face-down cards glow by rarity on hover (orange = legendary); new cards say "NEW!" ([Hearthstone Wiki](https://hearthstone.wiki.gg/wiki/Card_packs), Secondary, read 2026-11-12). The tell comes from the result, so suspense never lies.
2. **Guarantees, duplicates.** Hearthstone: legendary duplicate protection from 2017-08-10, all rarities 2020-03-26, a legendary in the first 10 packs, pity at 40 (same wiki; announced 2017-06-22, [Game Informer](https://www.gameinformer.com/b/news/archive/2017/06/22/hearthstone-update-aims-to-keep-legendary-cards-fresh.aspx)). Adopt Me fuses four duplicates into a Neon, four Neons into a Mega (vault, citing Wikipedia). Sol's RNG crafts gear from auras (vault, 2026-10-29).
3. **Visible status.** Sol's RNG: equipped auras are status, rare rolls announced server-wide, "hide others' auras" offered (vault, 2026-10-29). Adopt Me: house visiting is a social hook (vault).
4. **Usefulness.** Steal An Egg pets earn per second by rarity, size, mutation (vault, 2026-10-29). Vault pacing note: power 1.25-1.5x per tier; top tiers special through presentation; its reference project animated every Legendary+.
5. **Pacing.** Vault: tier ladder 0.3-0.5 s (Common) to 5-6 s (top); each tier adds layers; world dimming only for the top two; full sequence for firsts, compressed repeats; skip after about 0.5 s; under about 10% of play time in reveals.
6. **Collection.** The last items dominate completion; reward at 50/75/100% (vault, Rarity Ladders).
7. **Trust.** Paid random items need real numerical odds before purchase, pity included ([Roblox Creator Docs](https://create.roblox.com/docs/production/monetization/paid-random-items), read 2026-11-12). PS99 sells luck passes (vault, observed 2026-10-27): the counterexample. Adopt Me's starter egg has only good outcomes.

### (b) Hypotheses (mine, untested)

- H1. In a builder the reward is the building standing in the city; if a Legendary does not look better on the plot, the reveal oversold it.
- H2. With effects off, rarity reads from height band, roof-tier count, warm-window count and one unique piece.
- H3. Commons stay welcome when every pull visibly moves a bar (n/12, stamps), duplicates included.
- H4. A Mythic in the 30-coin egg is a good early story if odds are shown and nothing sells luck.

## 3. Recommendations for Hatch a City

**Legendaries vs Rares at the game camera.** Height band (Rares 8.5-10, Legendaries 12-14.5) plus the unique-piece rule: Wraparound = wide L, Turret = tall round, Stonegate = broad arch. Legendaries get the lamp post or lantern and the resident in `stage3`, Rares do not. Same palette, so the street stays one neighbourhood.

**Mythic standout with effects off.** Three roof tiers, the cupola and the gate piers: the cupola is the highest point of the theme, and the gate piers are the only objects that reach the cell's front edge. The estate has the most warm windows, lit at rest (night or day). `estate_lights` only replays that order; the building looks finished without it.

**Ordinary pulls.** Keep the contract's four payoffs visible on every Common reveal card: income per minute, "First in your city! +XP" (first placement only), "Classic Suburban 5/12", "+2 stamps (14/30 to a Legendary pick)" on duplicates. Add collection milestones at 6/12 and 9/12 as well as 12/12 (vault: last items dominate).

**Reveal pacing by tier (presentation only, reward granted first):**

| Tier | Length | Adds |
|---|---|---|
| Common | about 0.4 s | card pop, soft chime, progress line |
| Rare | about 1.2 s | blue crack glow during anticipation, small burst |
| Legendary | about 3 s | gold crack glow from the result, ring + sparkle, name banner |
| Mythic | 4-5 s first time | world dims, HUD hides, `estate_lights` `full`; `reduced` <= 0.5 s |

First-of-a-kind gets the full length; repeats are compressed to about half. Tap to skip to the payoff after 0.5 s. Crack-glow colour comes from the server result, never randomised.

**Display.**
- The Build view suggests (never forces) front-row cells nearest the entrance post for Legendary/Mythic.
- At dusk, the porch lights of every building switch on; a Mythic's cupola is visible from the street.
- NPC visitors walking past pause and look up at a Legendary/Mythic for about 1 s (client-side, cheap).
- The plot's name plate shows a small "Classic Suburban 12/12" badge when complete.
- The existing Charm board stays the leaderboard. No board ranks rarity counts or spending.

**All-ages check:** earned coins only; odds on every egg behind "Odds"; no paid luck, no paid rerolls; stock and "Not today" are the real shop rules, never "only 1 left!" pressure; no retired or limited buildings; no near-miss reels; no timers on rewards; reduced motion and skip everywhere; tier shown by colour + word + shape.

**Unverified:** Genshin's wish colours (page blocked); Hearthstone rules after 2023 (fan wiki only); historic paint schedules; porte-cochere as traditional Adirondack (one modern example only); all of 2(b). Nothing here was measured in this game.
