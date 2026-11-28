# Hatch a City

A cozy, all-ages, chat-free city builder for Roblox. Players buy eggs with coins they earn, hatch them into
buildings, and place those buildings freely on their own plot along a shared street. Buildings earn coins, like
their neighbours, and light up at night.

**Status (November 2026):** in private playtest, not publicly released. Saves are in memory only. This repository
is a source snapshot for portfolio review; see "What is not here" before trying to build it.

![The 32 buildings added in one content pass](docs/images/new_buildings.jpg)

## How it was built

I (William Bartel) designed the game, wrote the briefs, reviewed every result and approved each part before the
next one started. The code, the Blender art generators and the tests were written by Claude (Anthropic) coding
agents working under my direction: one "director" agent planned and reviewed, worker agents built in separate
copies of the tree, and separate agents that had not written a change did the QA. Commits in this repository
carry that co-authorship.

## What is in the game

- **Eggs and buildings.** Themed eggs (suburban, modern, cyberpunk, Victorian, art deco, medieval, Japanese,
  industrial, a gem-priced Void egg and a Christmas egg) hatch into buildings of six rarities. Earned currency
  only: nothing random can be bought with Robux.
- **Free placement.** Buildings and decorations are placed on a 1/16-cell lattice with 15 degree turns, in third
  person on desktop, touch and gamepad, with an optional top view. The preview and the server run the same fit
  rule; a spec compares their verdicts on tens of thousands of poses.
- **Economy.** Income per building from rarity, theme and "Neighbor Likes" stars; a city level; goals that award
  gems; Rebirths that unlock city walls; a simulator for pacing.
- **A shared street.** Six plots, moving lanes, an Egg Shop and Garden Stall with animated sellers, leaderboards,
  day and night, snowfall.
- **Performance work.** Far plots are drawn as simple blocks under a triangle budget; building motion and seller
  animation are posed on the client without Humanoids.

![Rarity marks and added detail](docs/images/rarity_marks_and_detail.jpg)

| Third-person placing on an emulated phone | Decoration scale study |
|---|---|
| ![Placing a house in third person](docs/images/third_person_placing_phone.jpg) | ![Four decoration scales side by side](docs/images/decoration_scale.jpg) |

## Repository layout

| Path | What it holds |
|---|---|
| `src/shared/` | Pure game rules shared by server and client: `Economy`, `Footprint`, `PlaceCheck`, `Grid`, `Land`, `Roads`, `Shop`, `Wishes`, tuning tables |
| `src/server/` | Server authority: `Rules` (every player action through one request path), `Game`, `PlotService`, profiles, the leaderboard feed |
| `src/client/` | HUD, placement, world drawing, shop panels, character and building motion |
| `src/tests/` | 28 spec suites, about 17,900 checks at the last recorded run (2026-11-23) |
| `studio/` | Roblox Studio recipes: world and street builders, art import manifests, in-Studio QA scripts |
| `tools/` | Python tooling: script sync into Studio, place verification, static QA, economy simulators, mesh converters |
| `art/blender/` | Blender Python generators (every mesh is built by script) and their `.blend` files |
| `art/export/` | Generated meshes in Roblox's `.mesh` format, palettes and manifests |
| `art/audio/` | Sound effects synthesised by the scripts in `tools/` |
| `docs/` | Design and system notes: economy, placement, grid, art pipeline, UI plans |

Size: 151 Luau modules, about 102,000 lines.

## A few places to start reading

- `src/shared/Footprint.luau`: oriented-rectangle fit test used by both the placement preview and the server.
- `src/shared/Economy.luau`: income in whole milli-coins with an explicit remainder, so ticks never drift.
- `src/server/Rules.luau`: the server-side rules for every action, and save migration.
- `src/tests/PlacementAgreeSpec.luau`: checks that the client's verdict and the server's answer agree.
- `art/blender/hac_vendors_v3.py` and its siblings: characters built and animated from Python.
- `tools/sync.py`, `tools/lane.py`, `tools/verify_place.py`: how disk stays the source of truth for a Studio place.
- `docs/ARCHITECTURE.md`, `docs/PLACEMENT_NOTES.md`, `docs/ECONOMY_PASS.md`, `docs/ART_PIPELINE.md`.

## What is not here

- The Roblox place file, checkpoints and playtest captures.
- The third-party UI component pack and icon packs the game uses. They are not mine to redistribute, so the place
  cannot be rebuilt from this repository alone.
- Working logs (handoffs, rulings, worker reports).
- In `src/server/Console.luau` the admin user id is replaced by a placeholder.

Some scripts and notes mention local folders such as `D:\Vault\Roblox\Hatch a City Dev`; that was the project root
on the development PC.

## Credits

The game's buttons, panels and other UI components come from **UIPack Plus by sebattfg**, a purchased, proprietary
UI pack. Its licence does not allow redistribution, so none of its files are in this repository.

## Licence

No open-source licence is attached. The code and art are shown for review.
