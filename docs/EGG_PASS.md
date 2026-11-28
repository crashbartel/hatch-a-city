# Egg redesign pass: shared contract (owner: Fable)

Goal: redesign the eggs (chunky stepped voxel shells, bright stripes/checkers, bold silhouettes, occasional glow ring;
original designs, the reference image is style only), make hatching the showpiece, rename player-facing "Joy" to "City Charm".
No Roblox saves, publishes, uploads or purchases. Vault read-only. Game rules, tuning numbers and save keys do not change.
Studio writes are done by ONE agent at a time, assigned by Fable. Until Fable says so, every workstream is files-only.

## Art direction (Fable)

- Voxel-stepped egg: built from cubes on a 0.2-stud grid, egg about 2.6 wide x 3.2 tall (Roblox studs), origin bottom centre,
  silhouette readable at 60 px. 2-3 flat colours per egg plus one accent; pattern in big bands (2+ voxels thick), never noise.
- Six egg types, each recognisable in greyscale by silhouette + pattern, not colour alone:
  - `sprout` (Green): fresh greens, leaf/chevron band, chunky two-leaf sprout cap.
  - `cozy` (Home): warm brick + cream, roof-tile scallop bands, small chimney nub on one shoulder, one window motif.
  - `market` (Shop): bold vertical awning stripes (sunny yellow/white + coral), scalloped awning rim, small hanging shop-sign motif.
  - `starter_cozy`, `starter_sprout`, `starter_market`: simpler, cheerful two-colour versions of their family with a big
    friendly band and a soft glow ring floating around the middle (the ring marks "starter / guaranteed").
- Stages (all four are visibly different in silhouette or surface, not just colour):
  `Snug` plain shell; `Crack` dark stepped crack lines + one chipped voxel; `Peek` a hole near the top with a GENERIC family
  motif poking out (leaf tuft / roof-tile corner / awning corner), same for every egg of that family;
  `Ready` wider cracks, slight lean, cracks carry an emissive seam mesh. Nothing in any stage depends on the rolled building
  or its rarity (the roll happens on the Hatch tap).
- Rarity is shown only after the result: Common = small star puff; Uncommon = a coloured ring + double chime;
  Rare = biggest ring, sparkle burst, musical flourish. Shape + word always accompany it (circle / diamond / star).

## Asset interface (W1 produces; ImportArt v2 consumes)

`art/blender/hac_eggs_v2.blend` (+ generator `hac_eggs_v2.py`), exports under `art/export/eggs_v2/`:
- Per egg type `<egg>`: objects `<egg>_Snug`, `<egg>_Crack`, `<egg>_Peek`, `<egg>_Ready` (whole-egg stage meshes),
  `<egg>_ShellTop`, `<egg>_ShellBottom` (the Ready shell split at the seam y = 1.9, for the pop), `<egg>_Shard1..3`
  (small loose chunks), `<egg>_CrackGlow` (thin emissive seam geometry for Ready), `<egg>_Ring` (starters only).
- Budget: each stage mesh <= 900 tris after greedy/face-culling of hidden voxel faces; ShellTop + ShellBottom <= 900 together;
  whole egg type <= 5,000 tris across all objects. Only one stage (plus glow/ring) is ever visible at once.
- Colour: ONE shared palette texture `art/export/eggs_v2/hac_egg_palette.png` (e.g. 16x16 px, each texel block one colour),
  UVs point at palette texels, so each object is ONE mesh part with one texture (no per-material part explosion).
  Also emit the per-material split meshes + colours as a fallback (same manifest), in case local textures do not load.
- `.mesh` v2.00 files (36-byte vertices with real UVs) in `art/export/eggs_v2/rbxmesh/`, and
  `art/export/eggs_v2/manifest.json`: per egg → per object `{mesh, tris, bbox, pivot:[x,y,z], emissive, textured:true, fallback:[{mesh,color,emissive}]}`.
  Pivots (Roblox axes, relative to egg origin): stage meshes, ShellBottom, CrackGlow, Ring: (0,0,0); ShellTop: (0,1.9,0);
  shards: their own centroid. Geometry is stored relative to the egg origin (do not recentre).
- Lineup render FIRST: `evidence/2026-11-12/eggs/lineup_v1.png` (all six eggs, Snug stage, side by side, labelled) and
  `stages_<egg>.png` (four stages of one egg per family), before polishing variants.

## Motion interface (W2 authors in background Blender; W2's sequencer consumes)

`art/blender/hac_hatch_motion_v2.blend` (proxy boxes named `ShellTop`, `ShellBottom`, `Shard1..3`, `Egg`, `Cradle`, `Building`,
authored actions) → `art/export/hatch_motion_v2.json` → generated `src/client/HatchMotionData.luau` (via `tools/motion_to_luau.py`).
Tracks: per piece keyframes `{t, pos:[x,y,z], rotDeg:[x,y,z], scale:[x,y,z], ease}` in Roblox axes relative to the cradle's
EggAnchor; markers (seconds): `wake`, `squash`, `crack1`, `crack2`, `crack3`, `pop`, `rise`, `land`, `card`, `end`.
Variants: `common` (card at <= 2.2 s), `uncommon` (<= 2.5 s), `rare` (<= 3.2 s), `reduced` (<= 0.5 s: no rocking, a cross-fade
from egg to building, then the card). The player can tap to skip to the card at any time.

Sequence: tap Hatch → cradle wake (small bounce + straw rustle) → egg squash and rock (ramping) → cracks light 1, 2, 3 →
shell pops (top flies up and back, bottom drops into the cradle, shards arc out and fade) → miniature building rises from the
shell, overshoots, lands with a bounce → name + rarity card → Place / Store available immediately.

## Sequencer / FX / SFX / UI call contract (client)

- Server is unchanged: `Hatch` returns the result immediately. The client fires `Hatch` at tap; the sequence is pure
  presentation. If the request fails, the sequence cancels and the egg is restored. If the sequence is interrupted
  (skip, leave, respawn, error), the result card or at least a toast still appears and the building is already in storage.
  The animation never grants anything and never blocks input for longer than the skip tap.
- `HatchSequence.play(ctx): handle` with `ctx = {cradle: Model, eggModel: Model, eggType, family, result: {buildingId, family,
  rarity, wasOwned, stampsAdded, ["repeat"]}?, resultPromise, reducedMotion, onCard: (result) -> ()}`; `handle:skip()`,
  `handle:cancel()`. At most 3 sequences run at once (one per cradle); extra visual load is shed by `Fx` caps. Other players'
  hatches (seen on their plots) play a cheap version: pop + building rise, no card, no sound beyond 60 studs.
- `Fx` (W3, `src/client/Fx.luau`): `Fx.init({reducedMotion: () -> boolean})`, `Fx.play(name: string, at: CFrame | BasePart, opts: {family: string?, rarity: string?, scale: number?}?)`,
  `Fx.stopAll()`. Names: `egg_ready_pulse`, `cradle_wake`, `crack_light`, `hatch_pop` (rarity in opts), `building_land`,
  `rarity_ring` (uncommon/rare), `star_pop`, `wish_claim`, `maple_lane`. Hard caps inside Fx: <= 6 emitters alive, <= 250
  particles alive, <= 2 PointLights, no full-screen flash, no camera shake, brightness changes ramp over >= 0.15 s.
  Reduced motion: every effect collapses to at most one static glyph/soft fade or nothing.
- `Sfx` (W3, `src/client/Sfx.luau`): `Sfx.play(name, opts)`; names mirror Fx plus `chime_common`, `chime_uncommon`,
  `flourish_rare`, `ui_tap`. No uploads: use only sounds that already exist without uploading (Roblox built-in
  `rbxasset://sounds/...` files and the sound ids already inside the installed UI pack subset, pitch/sequence them for chimes).
  Volume modest, one voice per name, Rare flourish <= 2.5 s. All gameplay information is also visual.
- `Hud.showReveal(result, opts)` (W4) is what `onCard` calls: reveal card built from the UI pack (Card/Badge/Chip/Button), with
  building name, family icon + word, rarity shape + word, New!/duplicate, stamps gained, Place and Store buttons.
- Call sites: W2 calls `Fx`/`Sfx` from `World.luau`/`HatchSequence.luau` (egg ready, hatch, star pop on neighbour bonus);
  W4 calls them from `Hud.luau` (wish claim, Maple Lane, card). Guard every call: `if Fx then`.

## City Charm rename (W4)

Player-facing "Joy" → "City Charm" everywhere (HUD, tutorial coach lines, wish text, tooltips, goal card, milestone banner,
toasts). Short form where space is tight: "Charm". Internal names stay: `state.joy`, `Joy.luau`, `MAPLE_LANE_JOY`, wish kind `joy`,
save keys. Maple Lane still needs 20 City Charm and all three families. Wish text limit stays 40 characters.
`tools/check_player_text.py` greps client + shared string literals for a leftover whole-word "Joy".

## File ownership for this pass

| Workstream | Owns (only these) |
|---|---|
| W1 Egg art (Blender bridge) | `art/blender/hac_eggs_v2.*`, `art/export/eggs_v2/**`, `tools/vox_to_rbxmesh.py`, `studio/ImportEggs.luau`, `studio/EggManifest.luau`, `evidence/2026-11-12/eggs/**`, `docs/EGG_ART.md` |
| W2 Hatch animation | `art/blender/hac_hatch_motion_v2.*`, `art/export/hatch_motion_v2.json`, `tools/motion_to_luau.py`, `src/client/HatchSequence.luau`, `src/client/HatchMotionData.luau`, `src/client/World.luau`, `docs/HATCH_SEQUENCE.md` |
| W3 Effects and sound | `src/client/Fx.luau`, `src/client/Sfx.luau`, `docs/FX_SFX.md` |
| W4 UI and naming | `src/client/Hud.luau`, `src/client/UI.luau`, `src/client/State.luau`, `src/client/Placement.luau`, `src/client/HACClient.client.luau`, `src/shared/Wishes.luau`, `src/tests/SharedSpec.luau`, `tools/check_player_text.py`, `docs/CITY_CHARM.md` |
| W5 QA and performance | `src/server/**`, `src/tests/RulesSpec.luau`, `studio/QA_*.luau`, `tools/qa_*.py`, `docs/QA_EGG_PASS.md`, `evidence/2026-11-12/qa/**` |
