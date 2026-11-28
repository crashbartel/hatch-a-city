# Neighborhood blockout: shared contract (owner: Fable)

Milestone: a playable neighborhood blockout. Six player plots around one long central street, a closed shop landmark at the
left end, sidewalks and crossings, light cozy dressing. No traffic, no working shop, no purchases, no currency.
Blockout first: simple Parts, flat colours, readable shapes. Detailed art comes only after the user has seen a top-down and a
street-level capture. No Roblox saves beyond what Team Create does on its own, no publishing, no uploads. Vault read-only.
Existing hatching, placement, City Charm and saved-layout behaviour must keep working. One Studio writer at a time (assigned by Fable).

The user's sketch did not arrive as an image; this layout follows their written description.

## Layout (studs; +X = right/east, +Z = toward the bottom row/south, ground top at Y = 0)

```
                 x = -84            x = 0             x = +84
   z = -73   [  Plot 1  ]      [  Plot 2  ]      [  Plot 3  ]      (top row, entrances face +Z, toward the street)
   z = -34   porch / cradles strip of each top plot (z -41 .. -27), 4-stud front path to the sidewalk
   z = -23 .. -15   north sidewalk (8 wide)
   z = -15 ..  -3   upper lane (12 wide)  ←  arrows point LEFT (-X)
   z =  -3 ..  +3   median (6 wide, raised 0.6, planters/trees; gaps at crossings)
   z =  +3 .. +15   lower lane (12 wide)  →  arrows point RIGHT (+X)
   z = +15 .. +23   south sidewalk (8 wide)
   z = +34   porch / cradles strip of each bottom plot (z +27 .. +41)
   z = +73   [  Plot 4  ]      [  Plot 5  ]      [  Plot 6  ]      (bottom row, rotated 180 degrees, entrances face -Z)
 SHOP at the left end: building centred near x = -168, z = 0, storefront facing +X (down the street)
 Street runs x = -150 .. +150. Crosswalks (8 wide, striped) at x = -42 and x = +42 (between plot columns) and one in front of the shop at x = -138.
 Mayor's show plot (existing solo "visit" target): moved to the RIGHT end of the street, centred x = +215, z = 0, entrance facing -X.
```

- Every plot is the SAME existing plot model: Floor 64 x 1 x 64 (the 8x8 grid of 8-stud cells), a 14-deep Porch on the entrance
  side holding Cradle1..3, Spawn and the Sign, Items/Decor folders, attribute `OwnerUserId`. Plot-local maths always goes through
  `Floor.CFrame` (plot centre = `Floor.CFrame * CFrame.new(0, 0.5, 0)`), so the bottom row is the same model rotated 180 degrees
  about Y. Nothing may assume a plot's world orientation.
- Plot names stay `Plot1..Plot6` under `Workspace.HAC_World.Plots`, numbered as in the layout above (1-3 top left→right, 4-6 bottom left→right).
  New attribute `PlotNumber` (1..6). The Mayor plot stays `Workspace.HAC_World.MayorPlot`.
- Room around each plot: >= 20 studs between neighbouring plots (x), the porch strip plus a 4-stud front path between plot and
  sidewalk, and clear sky above (the placement "Build view" camera sits high over the plot and must not clip a prop).
- Street pieces live under `Workspace.HAC_World.Street` (Road, Lanes, Median, Sidewalks, Crossings, Arrows, Props) and the shop
  under `Workspace.HAC_World.Shop`. Everything anchored. Road surfaces flush and walkable; median low enough to step over at
  crossings only via the gaps; no invisible walls on crossings; kerbs <= 0.6 so characters never get stuck.
- Dressing (blockout level): a few trees, lamp posts, planters, street-name sign ("Maple Lane"), a numbered post at each plot
  entrance. Keep total new parts under ~600. No interiors: the shop is a closed shell with a shuttered storefront, an awning,
  a blank sign board and a "Closed" hanging sign (preset text only; no free text, no prompts, no ProximityPrompt that suggests buying).

## Ownership, spawns, wayfinding

- Saves do not store a plot number: a profile holds plot-local cells only (`plot.items`, `plot.decor`). Assignment = first free
  plot on join. A returning player may land in a different slot; their city must render identically there (including rotated plots).
- Spawn: the player appears on their own porch facing their cradles (as today), in whichever slot they got.
- "Which plot is mine": the owner's plot shows their display name on the entrance post, a "Your plot" marker the owner sees
  (client-side, e.g. a soft beacon/arrow above the porch for the first seconds after join and whenever they are away from it),
  and the Home button. "How to reach someone else's": plot number posts, crossings, and the existing Visit list showing
  "Plot n · DisplayName". Chat-free. No free text.
- The Mayor sentinel `OwnerUserId = -1` collides with Studio test players (Local Server players get ids -1, -2, ...).
  Replace the sentinel with something that cannot be a user id (attribute `IsMayor = true` and a non-user owner marker), and
  keep the `visit` wish working for the Mayor plot.

## File ownership

| Worker | Owns |
|---|---|
| N1 Street and shop | `studio/BuildStreet.luau` (recipe: builds `HAC_World.Street` and `HAC_World.Shop`; idempotent; replaces only what it owns), `docs/STREET_NOTES.md` |
| N2 Plots and spawns | `studio/BuildWorld.luau` (six plots at the layout positions, bottom row rotated, Mayor plot moved, `PlotNumber`), `src/server/PlotService.luau`, `src/server/Game.luau` (assignment, visit, Studio-only `assignPlot`), `src/server/Rules.luau` + `src/tests/RulesSpec.luau` only if the Mayor sentinel requires it, client wayfinding in `src/client/World.luau` / `Hud.luau`, `docs/PLOTS_NOTES.md` |
| N3 QA | `studio/QA_Neighborhood.luau`, `tools/qa_neighborhood.py`, `docs/QA_NEIGHBORHOOD.md`, `evidence/2026-11-12/neighborhood/**` |
