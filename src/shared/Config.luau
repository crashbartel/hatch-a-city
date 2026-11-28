--!strict
-- Hatch a City: every locked number from docs/ARCHITECTURE.md as a named field.
-- Pure module: no services. Lives at ReplicatedStorage.HAC.Shared.Config.

-- Plot grid mode (docs/GRID_NOTES.md, worker 8, Suburban pass section 4). THE ONE SWITCH for cell size, art scale,
-- porch strip, plot / street layout, ground colours and the Build view camera model. Saved cells (integers) and land
-- levels mean the same cells in every mode; only their size in studs and the art scale change at render time.
--   "LEGACY" = the shipped world before this pass (8-stud cells, art as authored, 14-deep porch, rows at z +-73);
--              kept for "before" captures and as the rollback.
--   "A"      = 8-stud cells, tighter feel: art fitted to its cell at render time, quieter checker, 10-deep porch,
--              Build view at pitch 50 / FieldOfView 55.
--   "B"      = 6-stud cells: every building / decor model x0.75 at render time, 48-stud plots, compact street.
-- After changing it: sync src, re-run BuildWorld then BuildStreet (studio/), restart Play. No save migration.
local GRID_MODE = "A"

-- Per mode (all lengths in studs; colours as {r, g, b}):
--   cell              studs per cell
--   art.mode          "none" (as authored) | "fit" (per-model factor from its bounds, see Grid.artFactor) | "scale"
--   art.fit / maxUp   fit: the model's widest reach from its pivot becomes fit / 2 (any rotation stays inside a centred
--                     fit x fit square), never scaled up more than maxUp, never down, and never above its height band
--   art.decorFit / decorMaxUp   the same for decor
--   art.scale         scale: one uniform factor for every building and decor model (and egg miniatures, see Grid.ART_SCALE)
--   porch             depth (strip in front of the floor), cradleGap (centre to centre), cradleZ (cradle centre from the
--                     floor edge), pathLen (front path porch -> sidewalk), lip (white Border margin)
--   layout            columns (plot centre x), street = {x0, x1}, streetProps ("wide" | "compact" prop set in BuildStreet)
--   colors            ground / tile (unlocked checker), lockedGround / lockedTile, line (placing grid lines, LandView)
--   camera            pitchLandscape / pitchPortrait (degrees, Build view fit), fov (FieldOfView the table was fitted
--                     for), window = Land.focusCamera's {cols, rows} per orientation
local GRID_MODES: { [string]: any } = {
	LEGACY = {
		cell = 8,
		art = { mode = "none" },
		porch = { depth = 14, cradleGap = 9, cradleZ = 5, pathLen = 4, lip = 2 },
		layout = { columns = { -84, 0, 84 }, street = { -150, 150 }, streetProps = "wide" },
		colors = { ground = { 126, 204, 96 }, tile = { 108, 188, 82 }, lockedGround = { 158, 170, 146 }, lockedTile = { 146, 158, 134 }, line = { 92, 160, 72 } },
		-- pitches = atan2(46, 36) and atan2(84, 62), the shipped views
		camera = { pitchLandscape = 51.952957, pitchPortrait = 53.569142, fov = 70, window = { landscape = { 8, 6 }, portrait = { 7, 8 } } },
	},
	A = {
		cell = 8,
		-- M15 A2 (W2): decorScale = the draw-time factor of decoration art (Grid.decorFactor: x the Decor row's optional
		-- `scale`; `path` exempt). ONE number, the owner picks it from the 1.0 / 0.65 / 0.55 / 0.5 / 0.45 capture row.
		art = { mode = "fit", fit = 7.7, maxUp = 1.4, decorFit = 7.7, decorMaxUp = 1.25, decorScale = 0.5 },
		porch = { depth = 10, cradleGap = 7, cradleZ = 4, pathLen = 4, lip = 1 },
		-- M12 B31 (owner change 3): columns +-92 (was +-84), so fully expanded neighbours are 12 studs apart (was 4).
		-- M14 P1 (owner, contract 4.3): ONE number, `pitch` = column centre to centre (columns -pitch / 0 / pitch). The
		-- street ends are derived in Grid: pitch + the widest land level's half width (Tuning.LAND) + streetSpare, so the
		-- street, crossings, street props, shop, plaza, Garden Stall and Santa (BuildStreet) and the landscape
		-- (BuildLandscape, measured) all follow it. Blockout study: 160 / 192 / 224 (the owner picks).
		layout = { pitch = 192, streetSpare = 18, streetProps = "wide" },
		-- M14 P1 (contract 4.4): one green for the Floor and every land strip, matched to the lawn under the buildings
		-- (palette #8DC765 = 141,199,101, compared as rendered in docs/m14/L1_layout.md); tile = ground: no checker (the
		-- cells show as grid lines in the Build view only); locked land keeps its greyed pair, also without a checker.
		colors = { ground = { 141, 199, 101 }, tile = { 141, 199, 101 }, lockedGround = { 158, 170, 146 }, lockedTile = { 158, 170, 146 }, line = { 92, 160, 72 } },
		camera = { pitchLandscape = 56, pitchPortrait = 56, fov = 55, window = { landscape = { 8, 6 }, portrait = { 7, 8 } } },
	},
	B = {
		cell = 6,
		art = { mode = "scale", scale = 0.75 },
		porch = { depth = 9, cradleGap = 6.5, cradleZ = 4, pathLen = 4, lip = 1 },
		layout = { columns = { -64, 0, 64 }, street = { -120, 120 }, streetProps = "compact" },
		colors = { ground = { 126, 204, 96 }, tile = { 118, 197, 90 }, lockedGround = { 158, 170, 146 }, lockedTile = { 152, 164, 140 }, line = { 92, 160, 72 } },
		camera = { pitchLandscape = 56, pitchPortrait = 56, fov = 55, window = { landscape = { 8, 6 }, portrait = { 7, 8 } } },
	},
}
local GRID = GRID_MODES[GRID_MODE] or GRID_MODES.LEGACY

local Config = {
	PROFILE_VERSION = 1,

	-- Plot
	GRID_SIZE = 8, -- cells per side of the START area (x, z in 0..7); bought land extends it (Tuning.LAND, Land.luau). Same in every mode.
	CELL_STUDS = GRID.cell, -- studs per cell: from GRID_MODE (never write a literal; Grid.CELL_STUDS is the same value)
	ROTATIONS = 4, -- r in 0..3, cosmetic
	GRID_MODE = if GRID_MODES[GRID_MODE] then GRID_MODE else "LEGACY",
	GRID_MODES = GRID_MODES,
	GRID = GRID, -- the active mode's table (read through Grid.luau's derived fields)

	-- Neighbor Likes
	MAX_STARS = 3, -- per building
	MAPLE_LANE_JOY = 20, -- plus one placed building of each family (old saves only: unlocks nothing since the themes pass)

	-- Eggs and hatching
	FIRST_RANDOM_HATCH_SECONDS = 60, -- first random egg of each family
	CRADLES_START = 2,
	CRADLES_MAX = 5, -- 3rd / 4th / 5th unlocked at City Level 2 / 4 / 7 (CityLevel.CRADLE_LEVELS; Maple Lane holders keep theirs)
	SHELF_CAP = 6, -- waiting eggs
	HATCH_LOG_SIZE = 20, -- eggUid -> result, for idempotent replies

	-- Blueprint (per family)
	BLUEPRINT_COST = 24,
	STAMPS_NEW = 1,
	STAMPS_DUPLICATE = 2,
	STAMPS_STARTER = 0,

	-- Wish Board
	WISH_SLOT_CAP = 2, -- wishes held per family slot
	WISH_REFILL_SECONDS = 1800, -- one wish regained per interval while below cap (online or offline)
	WISH_RETRY_SECONDS = 60, -- a refill that found nothing doable tries again this soon (a retry, not a reward timer)
	WISH_TEXT_MAX = 40, -- describe() text length limit

	-- Server request guard
	ACTION_MIN_INTERVAL = 0.08, -- seconds between actions

	FAMILIES = { "Home", "Green", "Shop" },
	RARITIES = { "Common", "Uncommon", "Rare" },
}

return Config
