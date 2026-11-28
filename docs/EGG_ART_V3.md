# Egg art v3: the seven new shop egg shells + pedestal proposal (worker 20, free-build pass)

Seven new egg shells for the free-build shop ladder (`docs/FREEBUILD_PASS.md` section 1): `contemporary` (shown as
"Modern"), `cyberpunk`, `victorian`, `artdeco`, `medieval`, `japanese`, `industrial`. The existing `suburban` shell
(eggs_v2) is unchanged and not re-exported; it appears in the renders only (rebuilt in memory from the unchanged v2 code).

Same structure as `docs/EGG_ART.md` in every respect HatchSequence can see: 0.2-stud voxels, 2.6 x 3.2 body outline,
stages Snug / Crack / Peek / Ready (5 degree lean), ShellTop (pivot (0, 1.9, 0)) / ShellBottom split on the same seam,
Shard1..3 at 50 / 170 / 290 degrees (pivot = own centre), CrackGlow (Neon) in the Ready channels, no Ring. Same mesh
format (.mesh v2.00, 36-byte vertices, UVs into one palette texture, per-colour fallback meshes), same manifest shape and
format string (`hac-eggs-v2/1`, plus `"set": "eggs_v3"`), same Studio instance shape.

How: `art/blender/hac_eggs_v3.py` loads `hac_eggs_v2.py` READ-ONLY as a library (importlib, its `main()` never runs)
and re-points its module globals (palette, egg list, paint / extra specs, features, Peek motifs, export folder) in its
own process. Stage construction, mesher, lean, UVs and OBJ export are therefore the v2 code, unmodified. The conversion
calls `tools/vox_to_rbxmesh.py`'s `convert_egg` (read-only import, re-pointed at `eggs_v3`), which asserts the budgets
(stage <= 900, ShellTop + ShellBottom <= 900, egg <= 5,000), UV columns/bands per face, outward winding and split
totals; the script then re-reads every listed file again (header `version 2.00`, face counts, 36-byte vertices, positive
signed volume, split sum == textured). Last run: **404 .mesh files re-read OK** (70 textured + 334 split).

## Renders (`evidence/2026-11-12/freebuild/`)

| File | What |
|---|---|
| `art_eggs_v3_lineup.png` / `_grey.png` | the eight shop eggs (Snug) in price order 1-8 incl. the existing suburban, colour + greyscale |
| `art_eggs_v3_icons64.png` | 64 px icons (box-filtered from 256 px) on a light and a dark UI background, then the same icons 3x (nearest) for review |
| `art_eggs_v3_stages_<egg>.png` | per egg: Snug, Crack, Peek, Ready + CrackGlow, ShellTop raised / ShellBottom / shards exploded |
| `art_eggs_v3_pedestals.png` | pedestal proposal sketch (section "Shop pedestals"), Medieval shown as "Not today" |

Renders use the exported Blender objects with the palette texture sampled through their UVs (Closest), so they also
show the UVs land on the right colours. Suburban is drawn with flat materials of its v2 colours.

## Design per egg (price order)

| # | Egg (player name) | Dominant colours | Silhouette / cap | Peek motif |
|---|---|---|---|---|
| 1 | suburban (Classic Suburban), unchanged | cream + slate blue | gabled roof cap, chimney | porch gable |
| 2 | contemporary (Modern) | white concrete + sky-blue glass | **flat**: body cut at 2.8, overhanging WHITE flat roof slab with a thin dark edge (its lower layer), small white roof pavilion with a glass front and white roof, green roof-garden block, pool-blue pool block; clear glass band (k6-9) with white mullions, white lower body with sky-blue glass panels; wood door | glass pavilion (wood deck, glass walls, green roof) |
| 3 | cyberpunk | night indigo + cyan / magenta / violet | antenna spire with magenta tip, magenta glow ledge, cyan foot line, violet strips, lit window dots, blade sign out of the +X side | magenta-framed cyan neon sign |
| 4 | victorian | painted-lady rose + plum | steep plum fish-scale roof to a needle spire with gold finial; **turret nub** front-left (plum cone, gold tip, warm windows); cream gingerbread trim; bay window | mini turret |
| 5 | artdeco (Art Deco) | jade + ivory + lots of gold | straight walls then sharp setbacks (ziggurat), gold edge on each setback, ivory piers, gold door, **brass/gold sunburst fan crown** with jade hub | mini sunburst |
| 6 | medieval (Medieval Fantasy) | cream plaster + dark timber, slate-blue cone | **timber framing** (sill, mid rail and eave beams + eight posts) on cream plaster over a two-course cobble base band; slate-blue roof terraces under a **tall turret cap** (plaster drum on a timber band, lit window, slate-blue cone to 4.6, gold pole, red pennant); arched door, leaded window, wall lantern; no battlements / grey mass any more | tiny tower (blue cone, pennant) |
| 7 | japanese (Traditional Japanese) | vermilion + white, indigo tiles, pink | broad tile eave with **raised corner blocks** (light tile + gold tip on each of the four eave tips, readable from the front), **second smaller roof tier** (red storey, 5 x 5 tile roof, 3 x 3 cap) under the gold finial; cherry-blossom branch (one puff + light petals); hanging red lantern | roof corner with blossom |
| 8 | industrial | red brick, steel, concrete, copper, gold | **tall smokestack** with gold rim, sawtooth north-light roof (lit glass strips), steel window grids (front + side), copper pipe with steel flanges, copper band | mini smokestack with gold rim |

Price ladder on the egg itself: height and crown grow along the ladder (Snug height 3.4 Modern -> 4.4 Cyberpunk /
Victorian -> 4.8 Art Deco -> 5.0 Medieval -> 4.4 Japanese (two-tier roof) -> 4.6 Industrial), gold accents appear from #4
(finial) and grow (Art Deco gold crown, Medieval gold pole, Japanese gold ridge + finial, Industrial gold rim + lit
roof). The pedestals carry the rest of the ladder (below).

## Triangles and sizes (from the re-read .mesh files)

Budgets: stage <= 900, ShellTop + ShellBottom <= 900, egg <= 5,000 (asserted). Size = Roblox X x Y x Z studs.

| Egg | Snug | Crack | Peek | Ready | ShellTop | ShellBottom | Shell | Shard1/2/3 | CrackGlow | Total | Snug size | Ready size | parts textured / fallback |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| contemporary | 348 | 414 | 450 | 604 | 280 | 276 | 556 | 20/12/12 | 252 | 2,668 | 2.6 x 3.4 x 2.6 | 2.80 x 3.54 x 3.0 | 10 / 47 |
| cyberpunk | 372 | 442 | 494 | 630 | 306 | 324 | 630 | 12/12/12 | 240 | 2,844 | 3.0 x 4.4 x 2.6 | 3.13 x 4.47 x 2.6 | 10 / 42 |
| victorian | 378 | 430 | 508 | 672 | 356 | 290 | 646 | 20/12/20 | 240 | 2,926 | 2.8 x 4.4 x 2.6 | 2.74 x 4.47 x 2.6 | 10 / 50 |
| artdeco | 366 | 462 | 602 | 776 | 390 | 282 | 672 | 12/12/12 | 298 | 3,212 | 2.6 x 4.8 x 2.6 | 2.87 x 4.87 x 2.6 | 10 / 37 |
| medieval | 488 | 534 | 624 | 742 | 316 | 388 | 704 | 12/12/12 | 240 | 3,368 | 2.6 x 5.0 x 2.6 | 2.73 x 5.07 x 2.6 | 10 / 46 |
| japanese | 512 | 570 | 716 | 888 | 494 | 348 | 842 | 20/20/26 | 314 | 3,908 | 2.8 x 4.4 x 2.8 | 3.05 x 4.47 x 2.8 | 10 / 57 |
| industrial | 534 | 580 | 670 | 808 | 370 | 428 | 798 | 20/12/12 | 240 | 3,674 | 3.0 x 4.6 x 2.6 | 3.11 x 4.65 x 2.6 | 10 / 55 |
| (suburban, v2) | 608 max stage | | | | | | 584 | | | 2,706 | 2.6 x 3.4 x 2.8 | | |

Size notes for HatchSequence / Boards: the shell body is still 2.6 x 3.2 everywhere; extra width is a feature
(cyberpunk blade sign +X to 1.7, industrial copper pipe -X to -1.5, victorian turret, japanese lantern front Z to 1.6,
contemporary Peek motif front Z). Heights go up to 5.0 (medieval flag) vs 3.4-4.2 for the v2 eggs: anything that frames
the egg by a fixed height (shop scale 80 %, hatch camera) should use the bounding box, or allow 5.1 studs.
Pivots: ShellTop (0, 1.9, 0) for all; shard pivots are each egg's own chunk centre (in the manifest, they differ by
<= 0.1 from egg to egg because the outlines differ).

## Palette

`art/export/eggs_v3/hac_egg_palette_v3_freebuild.png`: NEW file name, 256 x 256, 32 columns x 8 px, two bands exactly as
eggs_v2 (band 0 = rows 64-191, uv v = 0.5; band 1 = rows 0-63 + 192-255, v = 0.125). 52 colours: band 0 = `crack_dark`,
`crack_glow` (Neon) + contemporary, cyberpunk, victorian, artdeco, medieval (first 6); band 1 = medieval (rest),
japanese, industrial, `cy_crack`, `ct_pool`. `mv_roof` is slate blue `#4F6FA8` (lead review). Full list with hex in `art/export/eggs_v3/manifest.json` (`palette`). The cyberpunk
egg uses light-lilac crack lines (`cy_crack`) instead of `crack_dark`, which disappeared on the night shell; interior and
cut faces stay `crack_dark` on every egg.

## Files

| Path | What |
|---|---|
| `art/blender/hac_eggs_v3.py` | generator (deterministic); `-- all` = build + export + convert + renders; `-- export`; `-- look` (lineup + icons only); `-- ped` (pedestal sketch only) |
| `art/blender/hac_eggs_v3.blend` | scene `hac_eggs` (one collection per egg + `ref_suburban_v2`) + render scenes |
| `art/export/eggs_v3/hac_egg_palette_v3_freebuild.png` | palette |
| `art/export/eggs_v3/rbxmesh/<egg>_<Role>.mesh` | 70 textured meshes |
| `art/export/eggs_v3/rbxmesh_split/<egg>_<Role>__<colour>.mesh` | 334 fallback meshes |
| `art/export/eggs_v3/manifest.json`, `eggs_v3_build.json`, `_tri_summary.json`, `obj/` | manifest, build info, tri summary, OBJ (installer skips `obj/`) |
| `studio/Eggs3Manifest.luau` | generated: `return [==[<manifest json>]==]` |
| `studio/ImportEggs3.luau` | Edit-mode recipe, asserts `game.PlaceId == 0`; replaces only `Assets.Eggs/<the seven>` |

## Regenerate, copy, import

1. `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup --python art/blender/hac_eggs_v3.py -- all`
   (about 10 s; prints per-egg tris, "RE-READ OK: 404 .mesh files"; writes manifest + `studio/Eggs3Manifest.luau`).
2. Copy into Studio's content folder (flat folders; after every Studio update):
   `python tools/install_content.py` (already maps `art/export/eggs_v3/**` -> `content/HAC/eggs_v3/` (meshes + the
   palette PNG) and `rbxmesh_split` -> `content/HAC/eggs_v3_split/`), then `python tools/sync.py --icons`. Manual
   equivalent:
   ```powershell
   $exe = (Get-Process RobloxStudioBeta | Select-Object -First 1).Path
   $c = Join-Path (Split-Path $exe) "content\HAC"
   New-Item -ItemType Directory -Force "$c\eggs_v3", "$c\eggs_v3_split" | Out-Null
   Copy-Item "art\export\eggs_v3\rbxmesh\*.mesh", "art\export\eggs_v3\hac_egg_palette_v3_freebuild.png" "$c\eggs_v3" -Force
   Copy-Item "art\export\eggs_v3\rbxmesh_split\*.mesh" "$c\eggs_v3_split" -Force
   ```
3. Studio, LOCAL place only (`HatchACity_local.rbxlx`, PlaceId 0), Edit mode, after BuildWorld and ImportEggs:
   ModuleScripts `ServerStorage.HAC_Recipes.ImportEggs3` + `Eggs3Manifest` with the two files' text, then
   `local R = game.ServerStorage.HAC_Recipes; loadstring(R.ImportEggs3.Source)()(require(R.Eggs3Manifest), {textured = true})`.
   Expected output: seven lines `Eggs/<egg>: 10 mesh parts (textured) + Root, <total> tris`.

## Shop pedestals (proposal for worker 10, `studio/BuildStreet.luau`; doc + sketch only)

Sketch: `art_eggs_v3_pedestals.png` (front view, eggs at 80 % as Boards shows them; text in the sketch is Blender text).

- **Keep** the slot geometry that works: 8 pedestals, 4 studs apart, 2.4 dia footprint (bottom drum 2.6 including the
  rim lip), plates `PedestalTag_<ShopKey>` 3.6 x 1.8 on the counter front, eggs on the pedestal top, `Ladder` = 1..8.
- **Three tiers, shape + colour + height** (never colour alone):

  | Ladder | Eggs | Tier | Pedestal | Top above counter slab (now 0.35) | Rim / plate frame |
  |---|---|---|---|---|---|
  | 1-2 | Suburban, Modern | Street | one drum | 0.35 | cream `#E9DCC6` |
  | 3-5 | Cyberpunk, Victorian, Art Deco | Plaza | two stepped drums (dia 2.6, 2.36) | 0.65 | silver `#B8C2CF` |
  | 6-8 | Medieval, Japanese, Industrial | Crown | three stepped drums (2.6, 2.36, 2.12) | 0.95 | gold `#E8B23A` (Metal or SmoothPlastic + the colour) |

  Each step is a cylinder of the tier body colour (cream `#FFF6E8` / cool white `#EDEFF3` / warm ivory `#FFF4DA`) with a
  0.06-tall rim ring of the tier rim colour on its top edge. Pedestal tops then rise 3.60 / 3.90 / 4.20 (slabTop 3.25 +
  height), so the egg tops step up along the counter as well (check against the shutter roll at `shY1` and the back
  shelf: tallest egg 5.0 x 0.8 = 4.0 on a 4.2 top -> 8.2).
- **Theme accent disc**: a thin (0.03) disc, dia 1.9, flush on the pedestal top in the egg's accent colour (suburban
  `#5E80AE`, modern `#86D0F2`, cyberpunk `#FF3FC9`, victorian `#73407F`, art deco `#1F8070`, medieval `#3E62C2`,
  japanese `#E2422F`, industrial `#DB8440`): ties egg and pedestal and stays visible when the egg is absent.
- **Plates**: the tag frame uses the tier rim colour (cream / silver / gold) with the cream face; a row of 1-8 small
  ladder pips (0.2 squares in the frame colour) across the top edge of the plate tells the rank without words; the
  two text lines stay as Boards writes them ("Modern egg" / "250 coins · 2 left"). Name + price on the plate only, never
  floating above the egg (the egg silhouette is the art).
- **"Not today"** (`not_this_time`): pedestal, accent disc and plate stay (the ladder never has a gap); the egg is
  replaced by a low **empty nest ring** (dia 1.7, 0.22 tall, tier rim colour, dark `#5A4636` inside), and the plate
  reads "Not today · new eggs in m:ss" (existing Boards wording). No ghost egg: grey see-through stays reserved for
  "Sold out" as today. Shown on Medieval in the sketch.
- Idle shimmer (`shop_egg_idle`) unchanged; anchor it at the new pedestal top heights.
- Part cost: tier 3 = 3 drums + 3 rims + disc = 7 parts per pedestal; whole counter about 8 + 16 + 21 + 8 discs = 47
  parts (vs 8 today). If that is too many, drop the rim rings on tiers 1-2 and use one rim on top of each drum stack
  (about 30 parts).

## Iterations (from reading the renders)

1. First lineup: Modern's charcoal mullions read as black stripes -> white concrete mullions (glass + white reads
   "modern"). Medieval checkerboard cobbles + timber were noisy and pushed Ready to 976 tris (over 900) -> alternating
   course stripes, posts on the diagonals only, single eave beam, darker roof inside the battlements. Industrial's
   rounded concrete cap read as a rock -> flat deck + sawtooth north-light roof with lit glass strips, copper band.
2. Medieval cone made larger and the top a gold-tipped pole + flag; leaded window added; trimmed back under budget
   (Ready 928 -> 906 -> 812).
3. Stage renders: Modern's Peek motif (white box) vanished in the white/charcoal hole -> wood deck, glass, green roof.
   Medieval's Peek motif (grey keep) vanished in the grey battlements -> tiny plaster tower with blue cone + pennant.
   Cyberpunk's Crack stage was unreadable (dark crack on dark shell) -> light-lilac crack lines for that egg only.
4. Pedestal sketch first render had every pedestal at x = 0 (bug in the sketch code) -> fixed.
5. Lead review (Modern / Medieval / Japanese):
   - Modern looked like a dark hat on a blue blob -> white slab with a thin dark edge, white pavilion roof, green
     roof-garden block + pool block, glass only in a band (white mullions) and as panels in a white lower body.
   - Medieval was a grey lump -> battlements removed, timber framing (3 beams + 8 posts) on cream plaster over a
     cobble base band, slate-blue roof + taller cone turret with the red pennant (Ready 812 -> 742).
   - Japanese corners only read from 3/4 -> raised corner blocks with gold tips on the eave tips (the old k12 corner
     bulge removed) + a second smaller roof tier under the finial. First try was 1,060 tris on Ready (over 900):
     dropped the tier's corner cells, the second blossom puff, the low red beam and half the lantern -> 888.

## Weakest (own critique)

- **Medieval** (after the lead review): reads as timber-frame + cone turret now; the cobble base band sits under the
  narrow foot and barely shows at the shop camera; the slate cone still renders fairly blue.
- **Modern**: the plainest egg (by design, #2), boxy; now mostly white, so it relies on the glass band + roof props.
- **Japanese**: Ready is 888 / 900 tris (no headroom left); the blossom is small after the budget trim; the eave
  corner tips are single gold cells (read as tips, not as a smooth curve).
- Art Deco's sunburst is a flat fan: strong from the front and 3/4, thin from the side (the shop shows the front).
- All new eggs are boxier than the v2 eggs (walls, slabs, setbacks), which helps them read as buildings but makes them
  less "egg". Cyberpunk keeps the most egg-like outline.
- Industrial as the top (most expensive) egg relies on gold rim / lit roof / copper for "precious"; Art Deco still looks
  the richest egg on its own. The pedestal tiers are what make #6-8 read as the top of the ladder.

## Unverified (nothing was seen in Studio; no Studio tools used)

1. ImportEggs3 has never been run; `game.PlaceId == 0` assert and instance shape are by construction (copy of
   ImportEggs with the eggs_v3 prefixes, `ArtSource = "eggs_v3/<egg>"`, refuses a manifest without `set = "eggs_v3"`).
2. Texture load from `rbxasset://HAC/eggs_v3/hac_egg_palette_v3_freebuild.png`, UV orientation and mip fringe (same
   scheme as eggs_v2, so the same risks as `docs/EGG_ART.md` "Unverified" 1-3).
3. Whether HatchSequence / Boards / the hatch camera assume a maximum egg height (new eggs reach 5.0 studs) or width
   (up to 3.13 for Ready).
4. Neon CrackGlow over the new shells, culling of 1x1x1 parts with 5-stud meshes, T-junction sparkles.
5. The 64 px icons are Blender renders box-filtered by numpy, not Roblox ViewportFrames; nothing exports them as game
   icons.
6. The pedestal sketch is a Blender mock-up; heights against the shutter / shelf in the real BuildStreet layout are
   not checked.
