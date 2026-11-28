# Art pipeline (asset set v1, local-only meshes)

How the Blender art reaches Studio in this phase, what it costs, and what it cannot do. No uploads: every mesh is
read from Studio's local content folder through `rbxasset://`, so **the art is visible only on this PC**.

## Steps

1. **Generate** (Blender 5.2.2): `art/blender/hac_set_v1.py` builds every asset into `hac_set_v1.blend`;
   `hac_preview_v1.py` renders previews; `hac_export_v1.py` writes `art/export/<asset>.obj/.mtl/.fbx`,
   `egg_motions.json`, `hac_set_v1_stats.json` and `EXPORT_SETTINGS.md` (units, axes, palette, per-object tris).
2. **Convert, split by material**: `python tools/obj_to_rbxmesh_split.py`
   - writes one Roblox mesh v2.00 per (object, material) to `art/export/rbxmesh_split/<object>__<material>.mesh`
     (36-byte vertices, no colour; same axes/scale/winding as `tools/obj_to_rbxmesh.py`, which stays as is and
     still writes the unsplit, vertex-coloured files to `art/export/rbxmesh/`);
   - writes `art/export/rbxmesh_split/manifest.json`: per asset -> objects -> meshes
     `{mesh, material, color [r,g,b] sRGB 0-255, emissive, tint, tris, verts, bbox_min, bbox_max}`, plus per-object
     `role`, `tris`, bounding box and the asset's overall bounding box/size (Roblox axes, studs, origin = bottom
     centre of the footprint);
   - self-check: every file is re-read (header, byte size, index range, unit normals), its triangle count must
     equal the OBJ faces of that material, and each object's split total must equal the unsplit `.mesh`
     (it raises otherwise). Why split: a `SpecialMesh` without `TextureId` renders in `Part.Color` and ignores
     baked vertex colours, so each palette colour needs its own part.
   - `emissive` = material name has a `lit`/`glow`/`neon`/`lamp`/`emissive` token, or MTL `Ke` > 0 (today only
     `window_lit`). `tint` = the egg roof tip (`roof_tip_tint`), built white so the client can colour it.
3. **Copy** `art/export/rbxmesh_split/*.mesh` into Studio's local content folder `content\HAC\meshes_split\`
   (the `content` folder next to `RobloxStudioBeta.exe`, normally
   `%LOCALAPPDATA%\Roblox\Versions\version-<hash>\content`). Studio updates install into a new
   `version-<hash>` folder, so **copy again after every Studio update** (meshes then render as missing). PowerShell:

   ```powershell
   $exe = Get-ChildItem "$env:LOCALAPPDATA\Roblox\Versions" -Recurse -Filter RobloxStudioBeta.exe | Sort-Object LastWriteTime | Select-Object -Last 1
   $dst = Join-Path $exe.DirectoryName "content\HAC\meshes_split"
   New-Item -ItemType Directory -Force $dst | Out-Null
   Copy-Item "art\export\rbxmesh_split\*.mesh" $dst -Force
   ```
   Restart Studio (or reopen the place) if a mesh was already loaded under the same name before it changed.
4. **Import in Studio** (Edit mode, place 78764142489156): put `studio/ImportArt.luau` into
   `ServerStorage.HAC_Recipes.ImportArt` and the text of `manifest.json` into a StringValue
   `ServerStorage.HAC_Recipes.ArtManifest` (or pass it as a `[==[ ... ]==]` long string), then:

   ```lua
   loadstring(game.ServerStorage.HAC_Recipes.ImportArt.Source)()(game.ServerStorage.HAC_Recipes.ArtManifest.Value)
   ```
   It returns (and prints) one line per built asset. It is idempotent: it replaces `Buildings/cozy_cottage`,
   `Buildings/oak_tree`, `Buildings/corner_bakery`, `EggArt` and `CradleArt` and nothing else. Re-running
   `BuildWorld` with assets on recreates the placeholders, so run `ImportArt` again after it.

## What ImportArt builds (ReplicatedStorage.HAC.Assets)

Every visual piece is an anchored 1x1x1 `Part` (CanCollide/CanQuery/CanTouch false, CastShadow true, SmoothPlastic,
or Neon when `emissive`), `Color` from the manifest, at `CFrame.new(0,0,0)` relative to the model pivot (the mesh
vertices carry their own offsets), with a `SpecialMesh` FileMesh `MeshId = rbxasset://HAC/meshes_split/<file>`.
Each built model has `Placeholder = false`, `LocalOnlyMeshes = true`, `WorldPivot = CFrame.new(0,0,0)` (bottom
centre, front = -Z).

| Model | Children | Mesh parts | Other parts | Tris |
|---|---|---|---|---|
| `Buildings/cozy_cottage` | `Base` 7, `stage1_lights` 1, `stage2_flowers` 7, `stage3_resident` 5 | 20 | `Root`, `CollisionBox` | 1,380 |
| `Buildings/oak_tree` | `Base` 4, `stage1_lights` 2, `stage2_flowers` 5, `stage3_resident` 3 | 14 | `Root`, `CollisionBox` | 1,288 |
| `Buildings/corner_bakery` | `Base` 9, `stage1_lights` 1, `stage2_flowers` 7, `stage3_resident` 4 | 21 | `Root`, `CollisionBox` | 1,452 |
| `EggArt` | `Snug` 2, `Crack` 3, `Peek` 3 + `RoofTip`, `Ready` 3 + `RoofTip` | 13 | `Root` | 996 (all stages) |
| `CradleArt` | straw_dark, straw, straw_light | 3 | `Root`, `EggAnchor` (y 0.40) | 236 |

71 mesh files are used (72 written; the extra one is the 4-stud calibration cube). Part names are the material
names (`RoofTip` for the tint parts). `Root` = invisible 7 x 0.2 x 7 part centred at y 0.1 (PrimaryPart; 0.2 cube
for the egg and cradle). `CollisionBox` = invisible, CanCollide true part sized to the asset's overall bounds
(base + all add-ons), also the part the placement selection raycast hits.

Client compatibility (written before build step 3; all four points are now done in the client, see
`docs/CLIENT_NOTES.md` "Build step 3": EggArt + both motions, CradleArt rendered client-side, ghost fix, and the art's
front (-Z) turned to face the porch by a pivot offset at clone time):
- **Star stages work as-is.** `World.applyStars` finds `stage1_lights` etc. recursively and, when the node is not a
  BasePart, toggles all its descendant parts, so the stage Models are handled.
- **Placement ghost (cosmetic):** `Placement.makeGhost` hides add-ons only when the found node is a BasePart, so the
  ghost of an imported building shows all add-ons (at 0.35 transparency). Smallest fix: use the same
  `if node:IsA("BasePart") then {node} else node:GetDescendants()` loop as `World.applyStars`.
- **Egg: not used yet.** `World.renderEgg` clones `Assets.Egg` and toggles parts named `Crack1..3`, `RoofTip`,
  `Glow`; the Blender egg is four separate whole-egg meshes, so it cannot map onto that and `EggArt` sits next to
  the untouched `Egg`. Client change needed: clone `EggArt` when present; on a stage change set every descendant
  BasePart of the child Model named `STAGE_WORD[stage]` to Transparency 0 and of the other three to 1; tint every
  descendant named `RoofTip` with the family colour; keep (or drop) the `Glow` behaviour (EggArt has no Glow).
- **Cradle: not used yet.** World cradles are built by `BuildWorld` (`Base`/`Nest`/`EggAnchor` per plot). To use
  the art, clone `CradleArt` there instead; its `EggAnchor` is the egg pivot (egg bottom 0.40 above cradle pivot).

## Limits

- **Local-only:** `rbxasset://HAC/...` reads Studio's install folder. The meshes show only on this PC, in Studio
  (Edit and Play Solo). Other machines and the live game get the 1x1x1 parts without their mesh (what that looks
  like is unverified). Do not publish these models as the shipping art.
- **Shipping** needs real `MeshPart`s from the 3D Importer / Open Cloud asset upload (FBX in `art/export/` is
  ready for that, with vertex colours, so one MeshPart per object and `Color` white), which is not allowed in this
  phase.
- **Collision:** a SpecialMesh has no per-triangle collision; the visual parts are non-colliding and the
  `CollisionBox` is a plain box around the whole asset.
- **Culling/bounds:** each visual part is 1x1x1 while its mesh is up to 7.6 studs; Roblox may cull or LOD using
  the part, not the mesh (unverified). If parts pop at screen edges, size the parts to the mesh bbox and set
  `SpecialMesh.Scale = 1/size` per axis (keeps the rendered mesh the same).
- **Part count:** 14 to 23 parts per building instead of one MeshPart per object; fine for a few plots, revisit
  with MeshParts.
- `GetExtentsSize()`/`GetBoundingBox()` of these models measure parts (1x1x1 at the origin plus Root and
  CollisionBox), not meshes; the CollisionBox makes the result equal to the asset bounds.

## Egg motions as Roblox tweens

Source: `art/export/egg_motions.json` (30 fps). Pivot = the egg's bottom centre (EggArt pivot, which the client
puts on the cradle's `EggAnchor`). Rotation is about the egg's own **Z** axis (Roblox `angles_deg_xyz` z, already
sign-converted from Blender Y). Each step is one tween from the previous key with
`TweenInfo.new(duration, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut)` (Blender Bezier auto-clamped =
ease in/out on every segment). Drive the pose with a value: `egg:PivotTo(anchorCF * CFrame.new(0, lift, 0) *
CFrame.Angles(0, 0, math.rad(z)))`. Scale (non-uniform) goes on every visible part's `SpecialMesh.Scale`
(Roblox order X, Y(up), Z); because each part sits at the egg pivot, the mesh scales about the egg's bottom
centre, exactly like Blender. (`Model:ScaleTo` is uniform only.)

### egg_idle (2.0 s, loop)

| Step | Ends at | Duration | Rot Z (deg) |
|---|---|---|---|
| 1 | 0.5 s | 0.5 | -4 |
| 2 | 1.0 s | 0.5 | 0 |
| 3 | 1.5 s | 0.5 | +4 |
| 4 | 2.0 s | 0.5 | 0 |

Run the four steps in a loop (each eases to rest at 0 as well as at the extremes, so one reversing tween from -4
to +4 is close but not identical). Scale and lift stay 1 / 0. Note the current client wobble on Ready eggs is
different (+-7 deg, 0.45 s, reversing); it is not changed by this pipeline.

### egg_hatch (2.5 s, once)

| Step | Frame | Ends at | Duration | Rot Z (deg) | Lift Y (studs) | Scale (X, Y, Z) |
|---|---|---|---|---|---|---|
| 1 | 9 | 0.267 s | 0.267 | -3 | 0 | 1, 1, 1 |
| 2 | 17 | 0.533 s | 0.267 | +3 | 0 | 1, 1, 1 |
| 3 | 24 | 0.767 s | 0.233 | -5 | 0 | 1, 1, 1 |
| 4 | 31 | 1.000 s | 0.233 | +5 | 0 | 1, 1, 1 |
| 5 | 37 | 1.200 s | 0.200 | -8 | 0 | 1, 1, 1 |
| 6 | 43 | 1.400 s | 0.200 | +8 | 0 | 1, 1, 1 |
| 7 | 48 | 1.567 s | 0.167 | -11 | 0 | 1, 1, 1 |
| 8 | 53 | 1.733 s | 0.167 | +11 | 0 | 1, 1, 1 |
| 9 | 57 | 1.867 s | 0.133 | -14 | 0 | 1, 1, 1 |
| 10 | 58 | 1.900 s | 0.033 | -7 | 0 | 1, 1, 1 |
| 11 | 61 | 2.000 s | 0.100 | +14 | 0 | 1.075, 0.9, 1.075 |
| 12 | 64 | 2.100 s | 0.100 | 0 | 0 | 1.15, 0.8, 1.15 (squash) |
| 13 | 70 | 2.300 s | 0.200 | 0 | 0.6 | 1.3, 1.35, 1.3 (pop peak: swap in the building here) |
| 14 | 76 | 2.500 s | 0.200 | 0 | 0.9 | 0, 0, 0 (gone) |

Start pose (frame 1): rot 0, lift 0, scale 1. Keys 10 and 11 are Blender's sampled in-between values around the
squash start; dropping key 10 (tween 57 -> 61 in 0.133 s) looks the same. With reduced motion, skip the wobble
(steps 1-11) and play only 12-14, or cut straight to the building.
