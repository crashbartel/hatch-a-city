# Seaside Boardwalk art v1 (8 ss_* buildings, replaces the placeholders)

Generator `art/blender/hac_seaside_v1.py` (+ `hac_seaside_v1.blend`), background Blender 5.2 only. Same pipeline as the
Suburban set: the shared kit `art/blender/hac_suburban_kit.py` is imported READ-ONLY and re-pointed at runtime (never
edited). Files only: nothing was opened in Studio.

## 1. Files

| File | What |
|---|---|
| `art/blender/hac_seaside_v1.py` / `.blend` | generator (modes `lineup [tag]`, `close [ids]`, `plot`, `all`; plain Python `--check`) |
| `art/export/seaside_v1/rbxmesh/*.mesh` | 32 meshes, Roblox .mesh v2.00, 36-byte vertices with UVs (4 per building) |
| `art/export/seaside_v1/hac_seaside_palette.png` | 512 x 512 palette, 8-px columns: suburban columns 0-38 unchanged + 21 seaside columns 39-59 |
| `art/export/seaside_v1/manifest.json` | format `hac-seaside-v1/1`, same per-object schema as the suburban manifest |
| `art/export/seaside_v1/{obj,fbx}/`, `seaside_build.json` | OBJ/FBX per building (Roblox axes) + the kit build json |
| `studio/SeasideManifest.luau` | generated: `return [==[<manifest json>]==]` |
| `studio/ImportSeaside.luau` | import recipe |
| `evidence/2026-11-12/suburban/art_seaside_*.png` | line-ups (colour, `_grey`, `_silhouette`, `_0stars`, `_800`), `plotview`, `close_a/b`; `v1`/`v2` = iterations |

Rebuild: `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_seaside_v1.py -- all`
(build, stats, export, convert + self-check, manifest + Luau, .blend, renders). Re-check only: `python art/blender/hac_seaside_v1.py --check`.

## 2. Copy step + import (lead)

1. Copy into ONE flat folder `<Studio content>/HAC/seaside_v1/`: `art/export/seaside_v1/rbxmesh/*.mesh` (32) and
   `art/export/seaside_v1/hac_seaside_palette.png`.
2. Put `studio/ImportSeaside.luau` and `studio/SeasideManifest.luau` as ModuleScripts in `ServerStorage.HAC_Recipes`, then
   in the command bar (Edit mode, place 78764142489156):
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportSeaside.Source)()(require(R.SeasideManifest))`
3. It replaces `ReplicatedStorage.HAC.Assets.Buildings/<id>` for the 8 ids in exactly the ImportSuburban shape (Root,
   CollisionBox, Base / stage1_lights / stage2_extras / stage3_resident child Models with one `Mesh` part each, same
   attributes, `Theme = "seaside"`, `Placeholder = false`). BuildPlaceholders then keeps its hands off (it only rebuilds
   models whose `Placeholder` is true). Refuses to run outside place 78764142489156 or without `Assets.Buildings`.

## 3. The buildings (front = Blender +Y = Roblox -Z, footprint <= 7.4, origin bottom centre)

| id | rarity | tris / budget | height / max (band) | read |
|---|---|---|---|---|
| ss_beach_hut | Rare | 1,568 / 1,600 | 9.70 / 11 (8.5-10) | white hut with aqua board stripes on stilts, coral gable, wide plank deck, towel, surfboard, flag |
| ss_shell_shop | Rare | 1,568 / 1,600 | 9.53 / 11 (8.5-10) | tall cream/pink conch with a coral spiral band, pink lip, striped awning counter |
| ss_boathouse | Legendary | 2,334 / 2,400 | 13.60 / 15 (12-14.5) | tall sky-blue boathouse on piles over water, navy gable, boat slip with coral boat, hoist, coral lean-to, flag |
| ss_tide_pool_park | Legendary | 2,230 / 2,400 | 12.60 / 15 (12-14.5) | two rock pools, palm, tall white lifeguard tower with coral cabin and striped roof, umbrella |
| ss_carousel_pier | Mythic | 2,926 / 3,200 | 17.23 / 19 (17-18.5) | pier deck over water, two-tier aqua/coral striped carousel, 8 horses, lit bulb rim + lantern drum, flag |
| ss_kite_dunes | Mythic | 2,034 / 3,200 | 17.60 / 19 (17-18.5) | wind-blown dunes, striped mast with lit lantern + star, maypole bunting, four big kites, sand fence |
| ss_ferris_wheel | Celestial | 3,516 / 4,200 | 20.35 / 27 (19-26) | two-storey striped pavilion with kiosk towers carrying a raised Ferris wheel, 8 gondolas, lit rim, gold star |
| ss_coral_lighthouse | Celestial | 2,376 / 4,200 | 24.70 / 27 (19-26) | coral/white banded lighthouse on rocks, navy gallery, lit lantern room, coral cap, gold star, keeper's cottage |

Suburban comparison: Rares 1,550-1,600, Legendaries 2,300-2,386, Mythic 3,160. Celestial budget 4,200 (THEMES_PASS
section 3). Every building has 4 parts (Base, stage1_lights, stage2_extras, stage3_resident). The height bands come
from the Suburban rulings (Rare 8.5-10, Legendary 12-14.5, Mythic 17-18). Celestial has no ruling, so I used 19-26:
taller than every Mythic and under 27.

## 4. Signatures: generic `mythic` / `celestial`, deliberately NO Anim parts

`src/client/Signature.luau` (around lines 500-545): a generic entry (`entryFor` with no SignatureData row) has
`tracks = {}` and no `generic` layer. For a model WITH Anim parts, each Anim part "stays at rest" and the whole-model
rise is skipped (`#anim > 0`), so nothing would move. The rise only plays for models without Anim parts. The 4
high-tier buildings therefore export no `_anim_` objects. Their lights are ordinary `stage1_lights` (shown from 1 star
by World), and the focal point is the bounding-box top: the star of the lighthouse / wheel / kite mast, the carousel
flag. `tools/signature_to_luau.py` has no seaside entry, so the generic path is what runs. Authoring per-part motion
would need a named signature or a seaside source in that tool, which is out of scope (no new named signatures). Each
manifest entry carries a `signatureNote` saying this.

## 5. Kit re-pointing (runtime only, kit file untouched)

`K.PALETTE` = first 39 kit colours + seaside colours (`sand, sand_dark, sea, sea_deep, aqua, coral, coral_dark, plank,
plank_grey, navy, sky_blue, sunny, shell_pink, shell_cream, rock, rock_dark, dune_grass, kite_red, kite_purple, rope,
gold`). `PIDX` / `EMISSIVE` are recomputed. `PALETTE_FILE`, `PALETTE_PATH`, `EXPORT_ROOT` and `MESH_PREFIX`
(`rbxasset://HAC/seaside_v1/`) are set, `HEIGHT_LIMIT` / `BUDGET` gain Celestial 27 / 4,200, and the manifest
`format` / `theme` are rewritten after `K.convert_set`. Mesh writing and checking are the kit's (`tools/obj_to_rbxmesh.py`
v2.00 writer). Every file is re-read: face count, 36-byte vertices, positive signed volume (outward winding), UV
columns == listed colours, budget, parts, footprint, height. `--check` also verifies the Luau copy equals the JSON.

## 6. Iteration log (renders looked at)

- v1: the Seashell Shop read as a tiered cake (over budget 1,804, back whorl outside the footprint). The Kite Dunes
  were a thin pole with tiny kites on an igloo-like dune (and the windsock left the footprint). The Carousel Pier was
  14.3 tall, Legendary height for a Mythic, and its canopy left the footprint. The Tide Pool Park was 11.4 tall (under
  the band). Rocks and buoys dipped below ground.
- v2: shell rebuilt as a near-continuous cone with a 3-turn raised spiral band; dunes drift downwind in 4 tiers; thicker
  mast; maypole bunting to the lot corners; bigger kites; carousel raised in every tier (17.2); lifeguard tower raised
  (12.6); rocks seated.
- final: the shell spiral switched to coral with alternating cream/pink whorls (the pink-on-cream band vanished at line-up
  size), tris trimmed to 1,568; the Ferris hub was raised 1 stud so the Celestial clearly tops both Mythics.

## 7. Weakest pieces

- Seashell Shop: the spiral reads at line-up size but the shop opening is mostly hidden behind the counter/awning at
  the 3/4 view; it is the plainest silhouette (a cone).
- Kite Hill Dunes: much of its mass is thin lines (strings, bunting, mast). It has the lowest tris of the Mythics and
  could thin out at phone distance; the dunes are still faceted tiers.
- Tide Pool Park: the boulder rings are busy/dark next to the pastel set.
- Ferris Wheel and Lighthouse stars face front only (flat slabs); edge-on views show a sliver.

## 8. Unverified (nothing has been seen in Studio)

- The import recipe was not run; meshes, palette texture, Neon lights, CollisionBox and star-stage visibility were never
  seen in Studio. Axis / winding conventions are the kit's (as verified for earlier sets, not re-verified here).
- That the generic signature rise looks right on these tall models, and the HatchSequence miniature cap on a 24.7-stud
  lighthouse.
- Thin parts (kite strings 0.03, bunting 0.035, rail wires) may shimmer or vanish at game distance in Studio.
- The placeholder heights in CATALOG_8EGGS.md were ~7.3-26.4; the real art differs (e.g. Ferris 20.35 vs ~22, Shell 9.5
  vs ~7.7). Nothing in code reads those numbers except BuildPlaceholders' own WARN lines.
