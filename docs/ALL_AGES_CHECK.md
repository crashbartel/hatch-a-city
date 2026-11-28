# All-ages checks (build step 3)

Author: Opus worker (claude-opus-5-5), 2026-11-11. Place "Grow a City" (78764142489156), disk sources as synced
(29 scripts identical in Studio and on disk at the time of writing).

**What this is not.** These checks are our own design and code checks. They do **not** determine the Roblox content
maturity label: that comes only from Roblox's content questionnaire (Experience Questionnaire) filled in for the
experience. No physical phone and no real touch input were used: phone sizes below are a SIMULATED 844x390 / 390x844
frame inside the Studio window (`UI.setPreview`), and every tap was a Studio mouse click.

## 1. No TextBox or free-text input anywhere in our GUI

- Repo grep `TextBox` over `src/` and `studio/`: **0 hits**.
- Place scan (Edit mode, Workspace, ReplicatedStorage, ServerScriptService, ServerStorage, StarterGui, StarterPlayer,
  ReplicatedFirst, StarterPack, Lighting): **0 TextBox instances**. All our GUI is built at runtime by `src/client/*`
  from `UI.new` / ShardUI pieces (Button, IconButton, Slot, Chip, Badge, Panel, Bar, Toggle, Card); none of them
  creates a TextBox.
- The only words a player sees that did not come from our presets are Roblox **display names** (Visit list,
  "<DisplayName> waved" toast). These are Roblox's own filtered display names, the same text Roblox shows over avatars;
  players cannot type anything in our UI.
- Reactions are four presets (`Rules.REACTIONS = wave, cozy, wow, love`); the server refuses any other kind
  (RulesSpec: "react: free text kind refused" -> `bad_kind`).

## 2. No chat dependence

- Repo grep for `TextChatService`, `Chat` service use, `:Chat(`: **0 hits** in `src/` (the only "chat" word is a
  comment in `Hud.luau`: "No chat, no free text").
- Place scan of every script Source for `TextChatService`, `GetService("Chat")`, `Chat:`: **0 hits**.
- Every feature (tutorial, wishes, visits, reactions, guestbook) works through our own buttons and the `Request`
  remote; nothing reads or sends chat. Roblox chat was **not** disabled globally (not required, not done).

## 3. No purchases, ads, external links, Discord screen

- Repo grep for `MarketplaceService`, `Prompt` (PromptPurchase/ProductPurchase/GamePass), `AdService`,
  `http://`/`https://`, `RequestAsync`, `HttpService:Get/Post`, `discord`: **0 hits** in `src/`.
  `HttpService` is used only for `JSONEncode` (client state dedupe, `State.luau`) and `GenerateGUID` (server uids,
  `Game.luau`); `studio/ImportArt.luau` uses `JSONDecode` on the manifest text in Edit mode. No HTTP requests.
- Place scan of every script Source for `MarketplaceService`, `PromptPurchase`, `PromptProductPurchase`,
  `PromptGamePass`, `HttpService:GetAsync/PostAsync`, `RequestAsync`, `SocialService`, `AdService`,
  `TeleportService`: **0 hits**.
- `discord`: one hit, `ReplicatedStorage.HAC.ShardUI.Shared.License` (a ModuleScript holding the pack's licence text,
  which forbids re-uploading the pack "to any Discord server"). It is not a screen and is never shown.
  No instance named or labelled "discord" exists; `ShardUI.Kits` holds only `Confirm` and `Window`; StarterGui is empty.
  The pack's Discord screen is **not** in the place.

## 4. No building interiors, no private spaces

- Blender art (`cozy_cottage`, `oak_tree`, `corner_bakery`): visual parts are CanCollide false; one invisible
  `CollisionBox` (CanCollide true) covers the whole asset (base + add-ons), so the model is a solid block: you cannot
  walk inside. Place scan: each has exactly 1 colliding part, the CollisionBox.
- The 12 placeholder buildings are solid Parts / WedgeParts (Body, Roof, ...) with no hollow volume (5 to 8 colliding
  parts each, all solid). No doors open, no rooms exist.
- Plots are open 8x8 grids with a porch; the Mayor street is the same shape. There are no closed rooms, no hidden
  areas, no teleport-to-private-space. Visits move a character only to a plot's public `Spawn` on the porch.

## 5. Not described as a "hangout"

- Repo grep `hangout` (case-insensitive) over `src/`, `studio/`: **0 hits**. Place scan of every TextLabel/TextButton
  text: **0 hits**. `game.Name` = "Grow a City" (working title "Hatch a City"). The published experience
  title/description were not changed or checked here (no publishing in this phase): check them before release.

## 6. Rarity and family cues work without colour and without sound

- Rarity = shape + word everywhere: Common circle, Uncommon diamond (rotated square), Rare 5-point star glyph, each with
  the word ("Common"/"Uncommon"/"Rare") on reveal, in the Book cells and in the Odds list (`UI.rarityTag`, `UI.shape`).
- Family = icon + word: Home house / Shop bag / Green leaf, plus the words "Home"/"Shop"/"Green" on tabs, chips, egg
  labels; icons have word fallbacks when the image does not load (`UI.icon`).
- Egg family on the new EggArt: the RoofTip is tinted by family (colour) **and** the cradle panel, shelf slot and
  reward chip name the family in words with the family icon.
- Star stages: the Likes bubble shows the count as three star shapes (filled amber vs small dark) **and** the number
  (e.g. "2"), not only through the art add-ons.
- Disabled vs enabled: words or icons change, not colour alone (Claim vs "Not yet"; tray end arrows fade their arrow;
  Book "???" silhouettes).
- Sound: the game adds no sounds of its own; nothing depends on audio (the ShardUI pack plays its hover/click sfx).

## 7. Interactive controls >= 48 px at 844x390 (SIMULATED frame, scale 1)

Measured with `AbsoluteSize` inside the simulated 844x390 frame in Studio Play (run 6 of
`evidence/2026-11-11/final/log.txt`, plus the step-2 table in `docs/CLIENT_NOTES.md`). Not a device.

| Control | Size (px) | New this step |
|---|---|---|
| Left row: Book / Plot / Visit / Guests | 59 x 59 each | Visit, Guests |
| Top-right: Wishes / Eggs / Settings | 59 x 59 each | |
| Tray page arrows (left / right) | 52 x 84 | yes |
| Tray slots | 68 x 68 | |
| Reaction buttons Wave / Cozy! / Wow! / Love it | 116 x 55 each | yes |
| Home (while visiting) | 116 x 55 | yes |
| Visit list entries (Mayor's street, players, Home) | 270 x 55 | yes |
| Visit dialog close / Guests dialog close | 59 x 59 | yes |
| Cradle Hatch / Add egg (world pin, real viewport) | 130 x 55 | |
| Place / Cancel / Rotate / Store (placement bar) | 130 x 55 / 59 x 59 | |
| Wish Board close / tabs / Claim | 59 x 59 / 108-124 x 55 / 100 x 55 | |
| Shelf egg slots / Warm in 1-3 | 68 x 68 / 150 x 55 | |
| Reveal Place / Store | 168 x 55 / 146 x 55 | |
| Book tabs / Odds / Pick / cells / Back / Confirm | 108-124 x 55 / 90 x 55 / 96 x 55 / 80 x 92 / 100 x 55 / 116 x 55 | |
| Welcome back "Let's go" | 200 x 55 | |
| Settings "Less motion" tap pad | 100 x 56 | |

Not tappable (static): Guestbook count cells 140 x 66, chips/badges 36-51 tall, Likes bubbles, emote pops.
At 390x844 the same controls keep these sizes (reaction bar wraps to 3 + 2, tray pages 3 slots, 382 wide).

## 8. Reduced Motion ("Less motion" setting, or the OS reduced-motion flag)

| Motion | With Less motion | Evidence |
|---|---|---|
| Idle rock of a Ready egg | off | run 6: egg rotation samples 0.0 deg x 8 (before: -3.6 .. +3.5) |
| Hatch (egg_hatch motion) | short: squash / pop / vanish only, 0.4 s, building at 0.3 s | run 6: peak planned 0.300 s, measured 0.316 s |
| Hatch reveal | no rays, no pop, no stamp token flight, no Rare 0.8 s build-up | run 6: no `Rays` in the reveal; code `Hud.showReveal`, `onHatch` |
| Star stage pop | off (add-on appears at once) | run 6: `World.pops` unchanged after stars changed |
| Maple Lane celebration | banner without pop, 2.5 s; no cradle ring | code `Hud.celebrateMaple`, `World.celebrateCradle` |
| Reaction emote pop | appears at full size, no grow-in | run 6: emote `PhoneScale` = target right after the event |
| Tray paging | jumps, no slide | code `setTrayPage` |
| Dialog open | no open animation (`animate = not reduced`) | code; the pack Window close still plays its 0.14 s shrink (known gap) |

## Not verified here

- Physical phones, real touch, gamepad.
- A real second client (Studio tools here start Play Solo only); the owner side of reactions was driven by the
  Studio-only `Game.debug.fakeReact`.
- The content questionnaire / maturity label, the published title and description.
- How the local-only meshes look on any other machine (they do not load there).
