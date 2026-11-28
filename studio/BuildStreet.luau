-- Edit-mode recipe (owner: N1; economy pass: E5): builds Workspace.HAC_World.Street, Workspace.HAC_World.Shop (the OPEN
-- egg shop at the west end) and Workspace.HAC_World.Plaza (the leaderboard plaza at the east end, where the Mayor plot
-- was) for the neighborhood blockout (docs/NEIGHBORHOOD.md, docs/WORLD_SOCIAL.md). Plain anchored Parts / WedgeParts /
-- cylinders, SmoothPlastic, flat colours, no uploads, no ProximityPrompt / ClickDetector / TextBox, preset text only.
-- M15 PB ST2: the street dressing (lamps, median modules, sidewalk trees and planters, street-name blades, fingerposts)
-- are clones of the local street_v1 meshes (ReplicatedStorage.HAC.Assets.Street, studio/ImportStreet.luau, run it
-- first); every word goes through Shared.SignKit; docs/STREET_NOTES.md has the lamp table and the median module. Idempotent: destroys and rebuilds ONLY HAC_World.Street, .Shop and .Plaza (and removes a
-- stale HAC_World.MayorPlot left by an older BuildWorld: the plaza stands where it was); never touches Plots, Lighting
-- or anything else.
-- Run with: loadstring(game.ServerStorage.HAC_Recipes.BuildStreet.Source)()()
-- Dry run:  loadstring(game.ServerStorage.HAC_Recipes.BuildStreet.Source)()({ dryRun = true })  -- no instances created
-- NOTE: BuildWorld.luau destroys the whole HAC_World, so run this AFTER BuildWorld.
-- Every number lives in makeLayout / PROPS / PALETTE below (docs/STREET_NOTES.md, docs/WORLD_SOCIAL.md, docs/GRID_NOTES.md). +X = east/right,
-- +Z = south/bottom row, ground top at Y = 0.
-- Names the game code relies on (docs/WORLD_SOCIAL.md, docs/GRID_NOTES.md section 6):
-- M12 (B34, owner change 4): no egg pedestals, eggs or price plates any more (nothing per egg is built). The open counter
-- is empty; behind it stand the Egg Shop's vendors, one per Shared.Shop.EGG_SHOP entry spread evenly left -> right seen
-- from the plaza: Shop.VendorStand_<vendor> (attributes Vendor, Ladder; feet at its centre, facing +X; the client puts
-- the NPC and its prompt there, src/client/Vendors.luau) and Shop.VendorSign_<vendor> (nameplate on the counter front
-- under it: the Shop.VENDORS word, preset).
-- Shop.StockBoard, Shop.ShopSpawn,
-- Street.Santa.SantaSpawn (M11 B11: Visit "santa" arrival; Santa's corner itself is client-side, B12),
-- Plaza.Board_Charm / Plaza.Board_Coins (Models, attributes Board + Title; child Panel = the part the client draws on,
-- child TitlePlate = preset title), Plaza.TownSign, Plaza.PlazaSpawn.
-- Grid mode (worker 8, docs/GRID_NOTES.md): plot columns, row distance, porch end and the street length come from
-- ReplicatedStorage.HAC.Shared.Grid (Config.GRID_MODE); the shop, the plazas and the crossings follow the street ends and
-- the columns. LEGACY: street x -150..150, crossings -138 / -42 / 42; A: the same street, columns +-92 (M12), crossings
-- -138 / -46 / 46; B: street x -120..120, crossings
-- -108 / -32 / 32 and the "compact" prop set. Without Shared.Grid the recipe refuses to run (sync src first).

-- street props per Grid.STREET_PROPS (world x / z; the plaza props are placed from the street ends in makeLayout)
local PROPS = {
	wide = { -- street x -150..150, columns -84 / 0 / 84 (A: -92 / 0 / 92), crossings -138 / -42 / 42 (A: -46 / 46)
		-- M14 P1: the x values below are DESIGN positions for street +-150 and columns +-92; makeLayout maps them piecewise
		-- linearly onto the live street (end -> end, column -> column, centre stays), so a prop between a column and the
		-- street end keeps its place between them at any column pitch (Grid.PITCH)
		design = { street = 150, column = 92 },
		-- M15 PB ST2: the median trees, the lamps, the median planters and the old street sign are no longer listed here:
		-- the lamp table (plan 3.1), the median modules (plan 3.2) and the Maple Lane blades (plan 4.3) are laid out from
		-- the grid in makeLayout (`lampRows`, `medianTrees`, `blade`). Only the sidewalk trees stay design positions.
		trees = {
			-- D6: the street-end trunks stood on the sidewalk centre line (z +-19); now at the outer edge (trunk z 21..22)
			{ x = -147, z = -21.5, on = "sidewalk" },
			{ x = 138, z = -21.5, on = "sidewalk" },
			{ x = 138, z = 21.5, on = "sidewalk" },
		},
		-- seat faces +Z (the road); toward the outer edge (seat z 20.9..22.3) so the sidewalk centre line stays clear
		-- M12 B31: x -132 (was -128): with columns +-92 the old spot was inside Plots 1 / 4's propClear; now the seat
		-- (x -134..-130) touches both the clearance (-130) and the West crossing (-134)
		benches = { { x = -132, z = -21.6, face = 1 }, { x = -132, z = 21.6, face = -1 } },
		arrows = { -112, -75, -12, 12, 75, 112 },
	},
	compact = { -- street x -120..120, columns -64 / 0 / 64, crossings -108 / -32 / 32 (gridcheck.py: no prop within 6 of
		-- a floor + porch, none on a crossing or in a front-path corridor)
		trees = {
			{ x = -117, z = -21.5, on = "sidewalk" },
			{ x = 110, z = -21.5, on = "sidewalk" },
			{ x = 110, z = 21.5, on = "sidewalk" },
		},
		benches = { { x = -100, z = -21.6, face = 1 }, { x = -100, z = 21.6, face = -1 } },
		arrows = { -90, -60, -10, 10, 60, 90 },
	},
}

-- M15 PB ST2 (plan 3.2, docs/m15/ST1_street_set.md): the street_v1 pieces BuildStreet places, their bounding boxes
-- relative to the base point (art/export/street_v1/manifest.json `bbox`; min x, y, z, max x, y, z), mesh parts and
-- triangles. The templates themselves are ReplicatedStorage.HAC.Assets.Street.<id> (studio/ImportStreet.luau).
local SET = {
	st1_lamp = { -0.658, 0, -0.76, 0.658, 9.58, 0.76, parts = 2, tris = 158 },
	st1_bollard = { -0.381, 0, -0.44, 0.381, 2.56, 0.44, parts = 2, tris = 98 },
	st1_tree_a = { -2.074, 0, -2.006, 2.058, 9.038, 2.006, parts = 1, tris = 216 },
	st1_tree_b = { -2.361, 0, -2.398, 2.315, 8.45, 2.205, parts = 1, tris = 220 },
	st1_planter = { -1.4, 0, -1.4, 1.4, 1.796, 1.4, parts = 1, tris = 116 },
	st1_planter_nose = { -2.62, 0, -2.62, 2.62, 1.633, 1.42, parts = 1, tris = 144 },
	st1_hedge = { -5, 0, -0.937, 5, 1.81, 0.94, parts = 1, tris = 176 },
	st1_shrub = { -1.145, 0.014, -1.076, 1.145, 1.906, 1.076, parts = 1, tris = 100 },
	st1_topiary = { -0.761, 0, -0.761, 0.761, 2.88, 0.761, parts = 1, tris = 140 },
	st1_post = { -0.52, 0, -0.6, 0.52, 9.78, 0.6, parts = 1, tris = 118 },
	st1_blade_post = { -1, 0, -0.6, 1, 8.72, 0.6, parts = 1, tris = 160 },
	st1_blade_cap = { -0.14, -0.16, -0.2, 2.646, 2.96, 0.2, parts = 1, tris = 108 },
	st1_finger_tip = { -0.12, -0.06, -0.17, 1.05, 1.76, 0.17, parts = 1, tris = 16 },
}

local function concat(a: { any }, b: { any }): { any }
	local out = table.clone(a)
	for _, v in b do
		table.insert(out, v)
	end
	return out
end

-- Every number of the build, from the grid mode (Grid = ReplicatedStorage.HAC.Shared.Grid).
local function makeLayout(Grid: any)
	local x0, x1 = Grid.STREET_X0, Grid.STREET_X1
	local cols = Grid.COLUMNS
	local P = PROPS[Grid.STREET_PROPS] or PROPS.wide
	-- M14 P1: design x -> live x (identity when the street and columns are the design ones)
	if P.design then
		local ds, dc, ls, lc = P.design.street, P.design.column, x1, cols[3]
		local function mapX(x: number): number
			local a = math.abs(x)
			local m = if a <= dc then a * lc / dc else lc + (a - dc) * (ls - lc) / (ds - dc)
			return if x < 0 then -m else m
		end
		local function mapList(list: { any }): { any }
			local out = {}
			for i, v in list do
				local c = table.clone(v)
				c.x = mapX(v.x)
				out[i] = c
			end
			return out
		end
		local arrows = {}
		for i, a in P.arrows do
			arrows[i] = mapX(a)
		end
		P = { trees = mapList(P.trees), benches = mapList(P.benches), arrows = arrows }
	end
	local front = x0 - 7 -- shop facade (LEGACY / A -157)
	local east = x1 + 8 -- leaderboard plaza west edge (LEGACY / A 158)
	local layout = {
		placeId = 78764142489156,
		street = { x0 = x0, x1 = x1 },
		road = { z0 = -15, z1 = 15, topY = 0.1, thick = 1 },
		lanes = {
			{ name = "Upper", z0 = -15, z1 = -3, dir = -1 }, -- arrows point LEFT (-X)
			{ name = "Lower", z0 = 3, z1 = 15, dir = 1 }, -- arrows point RIGHT (+X)
		},
		-- M15 PB ST2 (plan 3.2, BI1 finding 4): grassLift 0.02 -> 0.04
		median = { z0 = -3, z1 = 3, rise = 0.6, grassInset = 0.5, grassLift = 0.04 }, -- kerb top = road top + rise
		sidewalk = {
			north = { z0 = -Grid.SIDEWALK_OUTER, z1 = -15 },
			south = { z0 = 15, z1 = Grid.SIDEWALK_OUTER },
			topY = 0.4, -- kerb height above the road = 0.3
			thick = 1,
			kerbWidth = 0.6,
		},
		crossing = {
			-- West: in front of the shop plaza; Left / Right: halfway between the plot columns
			xs = { x0 + 12, (cols[1] + cols[2]) / 2, (cols[2] + cols[3]) / 2 },
			names = { "West", "Left", "Right" },
			width = 8,
			rampRun = 2, -- kerb ramp: sidewalk top -> road top over this many studs (cut into the sidewalk)
			barWidth = 1.5,
			barPitch = 3,
			barLength = 7.6,
			-- M14 D1 (lead ruling): the moving lanes (src/server/RoadLanes.luau) run on through the inner crossings, so there no
			-- bar may lie on a lane: only the bars on the still median gap stay, and the zebra continues on the still kerb
			-- landings (`apronBars` per landing, from the ramp top outward). A crossing at a street end (the West one, a still
			-- landing for the belts) keeps its full zebra.
			apronBars = 2,
			-- M15 PB ST2 (plan 3.1, lead's call): the doubled "cue" lamp pairs are gone; a wayfinding fingerpost stands at
			-- each landing of an inner crossing instead (`finger` below)
		},
		plots = { columns = cols, rowZ = Grid.ROW_Z, half = Grid.HALF, porchEndZ = Grid.PORCH_END_Z, porchTopY = 1.0 },
		frontPath = { width = 4 },
		eastLanding = { x0 = x1, x1 = east }, -- sidewalk-height landing at the right end of the road
		-- the shop is 46 wide (z -23..23, the plaza's width)
		shop = { frontX = front, backX = front - 22, z0 = -23, z1 = 23, height = 16 },
		plaza = { x0 = front, x1 = x0, z0 = -23, z1 = 23 }, -- in front of the shop, sidewalk height
		-- open storefront (M12 B34): an empty counter with the vendors standing behind it (x offsets from the facade,
		-- frontX), a nameplate under each on the counter front, the stock board, the Visit arrival
		shopOpen = {
			-- M15 PB SK1 (plan 2.5): the counter body starts 2.6 out (was 2.4) and is 1.0 deep (was 1.2), so its FRONT stays at
			-- F + 3.6 (nameplates, plaza, awning line unchanged); the slab's back edge is at F + 2.3; the vendors' feet stand
			-- standBack 1.15 behind it (F + 1.15, 1.05 in front of the back wall's face)
			keeperDepth = 2.6, -- the strip between the facade and the counter where the vendors stand
			counterDepth = 1.0, counterTopY = 3.0, slabTop = 3.25, slabOver = 0.3,
			standBack = 1.15, -- feet (VendorStand_<vendor> centre) to the slab's back edge
			openHalfZ = 17, counterHalfZ = 16, -- shutter opening z -17..17 between the pillars; counter z -16..16
			-- nameplate on the counter front under each vendor; M15 PB SK1 (SG1's numbers): SignKit's counter style needs
			-- 8.4 x 1.7 for "Standard Eggs" at 1.3-stud text, so the plate is 8.4 wide (halfZ 3.6 -> 4.2)
			vendorSign = { halfZ = 4.2, y0 = 0.9, y1 = 2.7 },
			-- M15 PB SK2 fix round 1 (R15-54, ST3 / RE1's counter step-over): invisible colliders that keep players out of the
			-- sellers' strip: over the slab up to guardTop (the shutter housing's foot; a jump from the plaza reaches about
			-- 7.6) and a 0.3-thick wall at each counter end from the back wall's face (F + 0.1) to the slab's front edge
			guard = { top = 9.0, endThick = 0.3 },
			-- M15 PB SK3 (QF1 S2): one invisible cap over the awning's footprint (facade to the valance's outer face, the
			-- shutter housing's z span) from the valance top (9.4) up to y `top`, so nobody can stand on the awning: a
			-- default-size avatar holding jump at the counter cleared the awning's front edge (top 9.43) and walked over the
			-- roof. 31 = above the tower cap and the finial's foot (nothing of the shop to jump from reaches over it)
			awningGuard = { top = 31 },
			stock = { z0 = 19, z1 = 22.6, y0 = 3.6, y1 = 7.6, headerY1 = 8.8 }, -- facade, south of the opening
			spawn = { x = x0 - 1.5, z = 0 }, -- Visit "shop": arrive here facing the counter (-X)
		},
		-- leaderboard plaza (economy pass): where the Mayor plot was, joined to the east landing
		eastPlaza = {
			x0 = east, x1 = east + 34, z0 = -17, z1 = 17,
			-- M15 PB (SG1 section 5): headerY1 14.8 -> 15.4, the kit's 2.0 text + 0.3 padding needs a 2.6 tall header
			boardX = east + 28, boardW = 11, boardY0 = 2.5, boardY1 = 10.5, titleY1 = 12.2, headerY0 = 12.8, headerY1 = 15.4,
			boards = { { name = "Board_Charm", key = "Charm", title = "City Level", z = -7.5 }, { name = "Board_Coins", key = "Coins", title = "Coins Earned", z = 7.5 } },
			spawn = { x = east + 8, z = 0 }, -- Visit "plaza": arrive here facing the boards (+X)
		},
		-- M11 (B11, ruling R11-2, docs/m11/B11_santa_spot.md): Santa stands just behind the south sidewalk between the shop
		-- plaza and the West crossing, facing the street (-Z); his corner (about 16.7 x 11.5, Santa 4.4 from its front)
		-- lies behind the sidewalk, clear of the plaza lamp / planter and the crossing landing. Visit "santa" arrives
		-- 8 studs in front of him, on the sidewalk, facing him (+Z).
		santa = { x = x0 + 4, z = Grid.SIDEWALK_OUTER + 4.5, spawnX = x0 + 10, spawnZ = Grid.SIDEWALK_OUTER - 3.5 }, -- arrive 6 studs east facing south: facing Santa, the avatar hid him (lead capture)
		-- M13P2 B51 (P5): the Garden Stall (Assets.GardenStall.garden_stall, studio/ImportDecor.luau) behind the NORTH
		-- sidewalk, facing the street (+Z), right behind the West crossing's north landing (crossing x -142..-134): booth
		-- x -146..-134, z -33.9..-26.8 (A / LEGACY). Clear of the sidewalk (outer edge z -23), the shop plaza (x -150), Plot1's
		-- land even at level 5 (x >= -132) and the street-end tree (canopy to z -24); always there (not seasonal).
		garden = { x = x0 + 10, z = -(Grid.SIDEWALK_OUTER + 7.5), vendor = { 0, 0.3, 0.7 }, -- vendor = VendorSpot (B52)
			-- M15 PB SK3 (QF1 S1): the gardener's stand guard, in her feet frame (CharacterPose.GARDEN_OPEN): `front` studs
			-- before her feet (her torso leans to 1.24, her rose pot reaches 1.43), back to the booth guard's front face (no
			-- gap behind her), from her feet up to `top` (Santa's StandGuard: 20). Round 2 (QF1 re-check R1, G6): wider than
			-- her arms, so nobody rests behind her shoulder with her arm through him: `left` studs to her left (the street's
			-- east; her left arm reaches 2.19 at rest: 1.8 of air to the face; PLAY: at 3.0 a held jump on her front drifted
			-- along it and came to rest with the avatar's swinging hand 0.1 from her arm) and, to her right, out to the booth's
			-- own end (her right arm 2.19, her rose pot 3.47; nothing left between her and the booth's west end to wedge into)
			guard = { left = 4.0, front = 1.5, top = 20 } },
		marks = { thick = 0.1, topY = 0.13, step = 0.02 }, -- markings sit 0.03 above the road top; arrow heads +0.02 / +0.04
		dashes = { z = { -14.4, 14.4 }, width = 0.4, length = 4, period = 10, start = x0 + 2, margin = 1 },
		arrows = { xs = P.arrows, length = 7, head = 3.2, stroke = 0.8 },
		propClear = 6, -- props keep this far (XZ box distance) from every plot floor/porch
		trees = P.trees, -- the three sidewalk trees (street_v1 trees since M15 PB ST2); the median trees: `medianTrees`
		-- M15 PB ST2: the four planters off the median (street_v1 flower planters, same spots)
		planters = {
			-- shop plaza: beside the counter, under the stock board / at the north end (the old z +-12.5 spots are counter now)
			{ x = front + 1.5, z = -21, on = "sidewalk" },
			{ x = front + 1.5, z = 21, on = "sidewalk" },
			{ x = east + 3, z = -15, on = "sidewalk", plaza = true }, -- framing the leaderboard plaza entrance
			{ x = east + 3, z = 15, on = "sidewalk", plaza = true },
		},
		benches = concat(P.benches, {
			{ x = east + 15, z = -14.5, face = 1, plaza = true }, -- leaderboard plaza, facing its centre
			{ x = east + 15, z = 14.5, face = -1, plaza = true },
		}),
		-- M15 PB ST2 (plan 3.1): every post carries one PointLight (no shadows), enabled by the client at night only
		-- (src/client/World.luau registerLights). Tuned on the night captures (docs/m15/ST2_street_lamps_median.md).
		-- Tuned (plan's start 24 / 1.5): 24 / 1.5 merged the pools into one lit band from above; 18 / 2.2 gave hard discs
		-- with dark sidewalk between; 21 / 1.8 lights the whole sidewalk width under each post with a soft dimmer gap
		-- midway, the same at every pair (night top-down and eye-height captures, ST2 report)
		lampLight = { range = 21, brightness = 1.8 },
		-- M15 PB ST2: the sign hardware (blade caps and post, fingerpost post and arrow tips) went dark at night beside
		-- the self-lit kit boards (a Neon material on the textured cap mesh changed nothing): one soft light per sign,
		-- night only, `at` = the light points relative to the post's foot. The blade needs one each side: a light in the
		-- board's plane only grazes the flat maple-leaf caps (one cap stayed dark red in the night capture)
		-- M15 PB ST3 (QB2 N5): the blade's two lights at the board centre (0, 9.8, +-2; range 9, brightness 0.8) left the
		-- west leaf dark red and the east leaf orange at night (luma 54 / 102 from 12 studs south): the night's directional
		-- moonlight comes from +X and the leaves' faces turn outward, so a light at the centre only grazes both and the
		-- moon decides. Now one small light in front of each leaf on each side (x = +-(half the 10.5 blade + 1.15), at the
		-- leaf's height), so each leaf face gets its own light: 104 / 128 (ST3 report). 4 lights per blade (was 2)
		signLight = {
			blade = { at = { Vector3.new(-6.4, 10.4, -1.6), Vector3.new(6.4, 10.4, -1.6), Vector3.new(-6.4, 10.4, 1.6), Vector3.new(6.4, 10.4, 1.6) },
				range = 6, brightness = 1.6 },
			finger = { at = { Vector3.new(0, 7.4, 0) }, range = 10, brightness = 0.7 },
		},
		-- M15 PB ST3 (QB2 F5): the inner crossings sit midway between two lamp pairs (24 studs each way), the darkest road
		-- at night. A pair of street_v1 lit bollards (the gap parks' family, knee high, one PointLight each, night only)
		-- flanks each kerb ramp of the Left / Right crossings, just behind the kerb strip, outside the ramp (x = crossing +-
		-- (half the band + `out`), z +-`z`): 8 bollards, 8 lights (street lights 40 -> 48; 56 at night with the 8 gap-park
		-- bollards). No lamp post is added and the lamp pitch is unchanged. ON since the lead's ruling R15-53 (it was the
		-- ST3 proposal, default off); switch off here or for one build with BuildStreet({ crossingBollards = false }).
		crossingBollards = { on = true, out = 0.9, z = 16.3, range = 14, brightness = 1.2 },
		-- the lantern is 8.0 above the post's foot (street_v1 manifest `light.position`)
		-- M15 PB ST2 (plan 4.3, lead's ruling R15-21): the street-name blade runs PARALLEL to the street on the median,
		-- centred on its post, lower edge `y0` above the post's foot, text 2.0 (SignKit "street"); the post stands
		-- `back` + half the blade + the cap's reach behind the median end at the inner crossings, the nose planter in front
		blade = { text = "Maple Lane", y0 = 8.5, thick = 0.3, capReach = 2.646, back = 1 },
		-- fingerposts at the inner crossings' landings (plan 4.2 wayfinding, text 1.2), where the cue posts stood (x: `off`
		-- out from the band edge, on the side away from the street centre) but on the OUTER edge of the sidewalk (z
		-- +-`z`), so no arm hangs over a walking line at head height: "Egg Shop" (west) and "Town Board" (east) at lower
		-- edge `highY` above the sidewalk (top 8.8, above every head, also over the crossing), "Park" at `lowY` pointing
		-- out over the verge into the gap park
		finger = { off = 1.4, z = 22.3, highY = 7.2, lowY = 5.3, thick = 0.3 },
	}
	-- M15 PB ST2 (plan 3.1): ONE lamp table of mirrored PAIRS (north z = -z, south z = +z), replacing PROPS.lamps, the four
	-- appended lamps and the cue loop. Regular pairs stand on one pitch (column pitch / 4 = 48 studs), so every plot
	-- front has the same four pairs (column -72, -24, +24, +72) and both inner crossings fall midway between two pairs;
	-- every other spacing is a NAMED exception (`why`).
	local CR = layout.crossing
	local pitch = (cols[2] - cols[1]) / 4
	layout.pitch = pitch
	-- the shop pair stands at the plaza's outer edge (z +-22.5): at z 18.5 (B25's spot, the plan's row) its lantern hid the
	-- middle of the new "In stock now" plate from the street (ST2 still E_stockheader_20_day)
	local rows = { { x = front + 5.5, z = 22.5, why = "shop entrance: on the shop plaza's outer edge, clear of the stock board header" } }
	for _, c in cols do
		for _, k in { -1.5, -0.5, 0.5, 1.5 } do
			local x = c + k * pitch
			local moved = nil
			for ci, cx in CR.xs do
				if math.abs(x - cx) < CR.width / 2 + 1 then
					-- inside a crossing band: the pair stands 6 studs out from the band edge, toward the street centre
					x = cx + (if cx < 0 then 1 else -1) * (CR.width / 2 + 6)
					moved = CR.names[ci] .. " crossing: the grid position lies inside the band, the pair stands 6 studs out"
				end
			end
			if x <= x1 then
				table.insert(rows, { x = x, z = 16.5, why = moved, entrance = math.abs(x1 - x) < pitch / 4 or nil })
			end
		end
	end
	table.insert(rows, { x = east + 31.5, z = 15.5, plaza = true, why = "Town Board: the two plaza lamps, unchanged in place" })
	table.sort(rows, function(a, b)
		return a.x < b.x
	end)
	layout.lampRows = rows
	-- M15 PB ST2 (plan 3.2): median trees on the lamp pitch, half a step off the lamps (column - pitch, column,
	-- column + pitch): in each section pine, round, pine
	local trees = {}
	for _, c in cols do
		for _, k in { -1, 0, 1 } do
			table.insert(trees, { x = c + k * pitch, kind = if k == 0 then "st1_tree_a" else "st1_tree_b" })
		end
	end
	layout.medianTrees = trees
	return layout
end

local PALETTE = {
	road = "#4B5162",
	marking = "#F4F1E6",
	crossingBar = "#FBF8EF",
	sidewalk = "#D9D2C5",
	kerb = "#B8B2A7",
	ramp = "#E9C46A",
	frontPath = "#E2C496",
	plaza = "#E9D9BC",
	medianGrass = "#7CC46A",
	shopWall = "#FFCFA8",
	shopTrim = "#8A5A44",
	shopTower = "#3FA7A0",
	shopCap = "#E8505B",
	awningA = "#E8505B",
	awningB = "#FFF6E8",
	shutter = "#AEB6C2",
	shutterBack = "#6E7684",
	signBoard = "#FFFBF0",
	signText = "#C8414B", -- "Egg Shop" on the sign board
	interior = "#FBE7C6", -- warm lit back wall behind the open counter
	counterWood = "#C98B5A",
	boardFace = "#2E4A5C", -- leaderboard panels (the client draws light text on them)
	boardTitle = "#3FA7A0",
	boardText = "#FFF6E0",
	warm = "#FFDD78",
	pole = "#3A3F4B",
	trunk = "#7C522E",
	leafA = "#4FB060",
	leafB = "#3E9A55",
	planterWood = "#A8714A",
	soil = "#6E4A30",
	bush = "#5DBB63",
	bloom = "#FF7AB0",
	streetSign = "#2E7D5B",
	streetSignText = "#FFF6E0",
	benchWood = "#B07C48",
}

return function(opts: { dryRun: boolean?, testLamp: { x: number, z: number }?, testOldHedges: boolean?, crossingBollards: boolean? }?)
	assert(game.PlaceId == 0, "wrong place")
	local o = opts or {}
	local dry = o.dryRun == true
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local shared = hac and hac:FindFirstChild("Shared")
	local gridModule = shared and shared:FindFirstChild("Grid")
	assert(gridModule, "ReplicatedStorage.HAC.Shared.Grid missing: sync src before running BuildStreet")
	local Grid = require(gridModule) :: any
	local signKitModule = shared and shared:FindFirstChild("SignKit")
	assert(signKitModule, "ReplicatedStorage.HAC.Shared.SignKit missing: sync src before running BuildStreet")
	local SignKit = require(signKitModule) :: any
	local L = makeLayout(Grid)
	local C = {}
	for k, hex in PALETTE do
		C[k] = Color3.fromHex(hex)
	end

	------------------------------------------------------------------ plan (pure: specs only, no instances)
	local specs = {}
	local function add(group: string, folder: string?, class: string, name: string, size: Vector3, cf: CFrame, color: Color3, extra: { [string]: any }?)
		local s: { [string]: any } = { group = group, folder = folder, class = class, name = name, size = size, cframe = cf, color = color }
		if extra then
			for k, v in extra do
				s[k] = v
			end
		end
		table.insert(specs, s)
		return s
	end
	-- axis-aligned box from ranges
	local function box(group, folder, name, x0, x1, y0, y1, z0, z1, color, extra)
		local ax, bx = math.min(x0, x1), math.max(x0, x1)
		local az, bz = math.min(z0, z1), math.max(z0, z1)
		return add(group, folder, "Part", name, Vector3.new(bx - ax, y1 - y0, bz - az), CFrame.new((ax + bx) / 2, (y0 + y1) / 2, (az + bz) / 2), color, extra)
	end
	-- Walkable wedge ramp, bottom at Y = 0. Its high (vertical) edge sits at `highAt` on `axis` ("x" or "z") with top
	-- `topHigh`; it descends in direction `down` (+1 / -1 along the axis) by (topHigh - topLow) over `run` studs, then keeps
	-- going down to Y = 0 hidden inside the lower surface. A WedgePart's tall face is its local +Z (Back) face, so local +Z
	-- must point at -down: CFrame.Angles(0, t, 0) maps local +Z to (sin t, 0, cos t).
	local function ramp(group, folder, name, axis, highAt, down, lo, hi, topHigh, topLow, run, color, extra)
		local h = topHigh
		local len = h * run / (topHigh - topLow)
		local mid = highAt + down * len / 2
		local cf, size
		if axis == "z" then
			local t = (down == 1) and math.pi or 0 -- local +Z -> (0, 0, -down)
			cf = CFrame.new((lo + hi) / 2, h / 2, mid) * CFrame.Angles(0, t, 0)
		else
			local t = -down * math.pi / 2 -- local +Z -> (-down, 0, 0)
			cf = CFrame.new(mid, h / 2, (lo + hi) / 2) * CFrame.Angles(0, t, 0)
		end
		size = Vector3.new(hi - lo, h, len)
		return add(group, folder, "Wedge", name, size, cf, color, extra)
	end
	local MARK = { collide = false, query = false, shadow = false, mark = true }
	-- flat marking bar, long axis = local X turned by `ang` about Y (local X -> (cos ang, 0, -sin ang))
	local function flatBar(folder, name, cx, cz, len, width, ang, top, color)
		local t = L.marks.thick
		return add("Street", folder, "Part", name, Vector3.new(len, t, width), CFrame.new(cx, top - t / 2, cz) * CFrame.Angles(0, ang, 0), color, MARK)
	end
	-- x ranges of [x0, x1] that are not inside any crossing band
	local half = L.crossing.width / 2
	local function openRanges(x0, x1)
		local cuts = {}
		for _, cx in L.crossing.xs do
			table.insert(cuts, { cx - half, cx + half })
		end
		table.sort(cuts, function(a, b)
			return a[1] < b[1]
		end)
		local out, cur = {}, x0
		for _, c in cuts do
			if c[1] > cur then
				table.insert(out, { cur, math.min(c[1], x1) })
			end
			cur = math.max(cur, c[2])
		end
		if cur < x1 then
			table.insert(out, { cur, x1 })
		end
		return out
	end

	local roadTop, swTop = L.road.topY, L.sidewalk.topY
	local medianTop = roadTop + L.median.rise
	local grassTop = medianTop + L.median.grassLift
	local function baseY(on)
		return on == "median" and grassTop or swTop
	end

	--------------------------------------------------- Road
	box("Street", "Road", "Asphalt", L.street.x0, L.street.x1, roadTop - L.road.thick, roadTop, L.road.z0, L.road.z1, C.road)

	--------------------------------------------------- Lanes: dashed lane-edge markings (kerb side of each lane)
	local D = L.dashes
	for li, dz in D.z do
		local x = D.start
		local n = 0
		while x + D.length <= L.street.x1 do
			local blocked = false
			for _, cx in L.crossing.xs do
				if x < cx + half + D.margin and x + D.length > cx - half - D.margin then
					blocked = true
				end
			end
			if not blocked then
				n += 1
				flatBar("Lanes", string.format("Dash_%s_%02d", li == 1 and "Upper" or "Lower", n), x + D.length / 2, dz, D.length, D.width, 0, L.marks.topY, C.marking)
			end
			x += D.period
		end
	end

	--------------------------------------------------- Arrows: shaft + two 45-degree head bars, tip toward lane.dir
	local A = L.arrows
	for _, lane in L.lanes do
		local d = lane.dir
		local cz = (lane.z0 + lane.z1) / 2
		for i, cx in A.xs do
			local base = string.format("Arrow_%s_%d", lane.name, i)
			local tipX = cx + d * A.length / 2
			local tailX = cx - d * A.length / 2
			local s0 = tipX - d * 1
			flatBar("Arrows", base .. "_Shaft", (s0 + tailX) / 2, cz, math.abs(s0 - tailX), A.stroke, 0, L.marks.topY, C.marking)
			for k, side in { 1, -1 } do
				local dx, dz = -d * math.cos(math.pi / 4), side * math.sin(math.pi / 4) -- from the tip back and out
				local r = A.head / 2 - 0.3 -- bar overshoots the tip by 0.3 so the point is closed
				local ang = math.atan2(-dz, dx)
				flatBar("Arrows", base .. (k == 1 and "_HeadA" or "_HeadB"), tipX + dx * r, cz + dz * r, A.head, A.stroke, ang, L.marks.topY + k * L.marks.step, C.marking)
			end
		end
	end

	--------------------------------------------------- Median: kerb box + grass inset per segment, gaps at the crossings
	local segs = openRanges(L.street.x0, L.street.x1)
	for i, r in segs do
		box("Street", "Median", "MedianKerb_" .. i, r[1], r[2], 0, medianTop, L.median.z0, L.median.z1, C.kerb)
		local gi = L.median.grassInset
		box("Street", "Median", "MedianGrass_" .. i, r[1] + gi, r[2] - gi, 0, grassTop, L.median.z0 + gi, L.median.z1 - gi, C.medianGrass)
	end

	--------------------------------------------------- Sidewalks (paving + kerb strip, split at the crossings)
	local SW = L.sidewalk
	local sides = {
		{ name = "North", sign = -1, outer = SW.north.z0, inner = SW.north.z1 },
		{ name = "South", sign = 1, outer = SW.south.z1, inner = SW.south.z0 },
	}
	for _, sd in sides do
		local kerbLine = sd.inner + sd.sign * SW.kerbWidth -- between paving and kerb strip
		for i, r in segs do
			box("Street", "Sidewalks", string.format("Sidewalk_%s_%d", sd.name, i), r[1], r[2], swTop - SW.thick, swTop, sd.outer, kerbLine, C.sidewalk)
			box("Street", "Sidewalks", string.format("Kerb_%s_%d", sd.name, i), r[1], r[2], swTop - SW.thick, swTop, kerbLine, sd.inner, C.kerb)
		end
	end
	box("Street", "Sidewalks", "EastLanding", L.eastLanding.x0, L.eastLanding.x1, swTop - SW.thick, swTop, SW.north.z0, SW.south.z1, C.plaza)

	--------------------------------------------------- Front paths: porch (Y porchTopY) down to sidewalk (Y swTop), 4 wide
	local P = L.plots
	local fw = L.frontPath.width
	local frontPaths = {}
	for row = 1, 2 do
		local sign = row == 1 and -1 or 1 -- row 1 = top (z < 0), row 2 = bottom
		for ci, px in P.columns do
			local num = (row - 1) * 3 + ci
			local name = "FrontPath_Plot" .. num
			local highAt = sign * P.porchEndZ
			local sidewalkEdge = sign == -1 and SW.north.z0 or SW.south.z1
			ramp("Street", "Sidewalks", name, "z", highAt, -sign, px - fw / 2, px + fw / 2, P.porchTopY, swTop, math.abs(highAt - sidewalkEdge), C.frontPath)
			table.insert(frontPaths, { name = name, plot = "Plot" .. num, x0 = px - fw / 2, x1 = px + fw / 2, z0 = math.min(highAt, sidewalkEdge), z1 = math.max(highAt, sidewalkEdge), yHigh = P.porchTopY, yLow = swTop })
		end
	end
	-- (no Mayor path any more: the east landing joins the leaderboard plaza pad directly at x = 158)

	--------------------------------------------------- Crossings: landing + kerb ramp each side, striped bars on the road
	local CR = L.crossing
	local crossings = {}
	for ci, cx in CR.xs do
		local cname = "Crossing" .. CR.names[ci]
		for _, sd in sides do
			local rampHigh = sd.inner + sd.sign * CR.rampRun -- e.g. z = -17 on the north side
			box("Street", "Crossings", cname .. "_Landing" .. sd.name, cx - half, cx + half, swTop - SW.thick, swTop, sd.outer, rampHigh, C.sidewalk)
			ramp("Street", "Crossings", cname .. "_Ramp" .. sd.name, "z", rampHigh, -sd.sign, cx - half, cx + half, swTop, roadTop, CR.rampRun, C.ramp)
		end
		local inner = ci ~= 1 -- M14 D1: the lanes move through the inner crossings (see CR.apronBars)
		local n = 0
		local z = L.road.z0 + CR.barPitch / 2
		while z + CR.barWidth / 2 <= L.road.z1 do
			local onLane = false
			for _, lane in L.lanes do
				if z + CR.barWidth / 2 > lane.z0 and z - CR.barWidth / 2 < lane.z1 then
					onLane = true
				end
			end
			if not (inner and onLane) then
				n += 1
				flatBar("Crossings", string.format("%s_Bar%02d", cname, n), cx, z, CR.barLength, CR.barWidth, 0, L.marks.topY, C.crossingBar)
			end
			z += CR.barPitch
		end
		if inner then
			-- the zebra goes on over the still kerb landings: bars from the ramp top outward, at the markings' height
			-- above the sidewalk
			local lift = L.marks.topY - roadTop
			for _, sd in sides do
				local rampHigh = sd.inner + sd.sign * CR.rampRun
				for k = 1, CR.apronBars do
					local bz = rampHigh + sd.sign * (CR.barPitch * (k - 1) + CR.barPitch / 2)
					if math.abs(bz) + CR.barWidth / 2 <= math.abs(sd.outer) then
						n += 1
						flatBar("Crossings", string.format("%s_Apron%s_Bar%02d", cname, sd.name, k), cx, bz, CR.barLength, CR.barWidth, 0, swTop + lift, C.crossingBar)
					end
				end
			end
		end
		table.insert(crossings, { name = cname, x = cx, x0 = cx - half, x1 = cx + half, z0 = SW.north.z0, z1 = SW.south.z1, bars = n })
	end

	--------------------------------------------------- Props
	local PROP = { prop = true }
	local function cyl(group, folder, name, x, y0, y1, z, dia, color, extra)
		-- a Cylinder's axis is its local X: turn it upright with a 90-degree roll about Z
		local e = extra and table.clone(extra) or {}
		e.shape = Enum.PartType.Cylinder
		return add(group, folder, "Part", name, Vector3.new(y1 - y0, dia, dia), CFrame.new(x, (y0 + y1) / 2, z) * CFrame.Angles(0, 0, math.pi / 2), color, e)
	end
	local function ball(group, folder, name, x, y, z, dia, color, extra)
		local e = extra and table.clone(extra) or {}
		e.shape = Enum.PartType.Ball
		return add(group, folder, "Part", name, Vector3.new(dia, dia, dia), CFrame.new(x, y, z), color, e)
	end
	-- props marked `plaza = true` go into the leaderboard plaza (group "Plaza", no folder) with a "Plaza" name prefix
	local function propHome(e): (string, string?, string)
		if e.plaza then
			return "Plaza", nil, "Plaza"
		end
		return "Street", "Props", ""
	end
	-- M15 PB ST2 (plan 3.2, docs/m15/ST1_street_set.md): street_v1 pieces, cloned from ReplicatedStorage.HAC.Assets.Street
	-- (studio/ImportStreet.luau) at build time; in the plan a piece is its bounding box (SET) so every check below sees it
	local function piece(group, folder, name, id, cf: CFrame, extra)
		local b = SET[id]
		local lo, hi = Vector3.new(b[1], b[2], b[3]), Vector3.new(b[4], b[5], b[6])
		local e = extra and table.clone(extra) or {}
		e.template, e.pivot, e.tris, e.meshParts = id, cf, b.tris, b.parts
		return add(group, folder, "Clone", name, hi - lo, cf * CFrame.new((lo + hi) / 2), C.pole, e)
	end
	-- the meshes collide with nothing; an invisible upright collider keeps what the old posts and trunks did (nobody
	-- walks through a lamp post, a tree trunk or a sign post). Low pieces (hedges, planters) are walked through, as the
	-- gap parks' kit pieces are.
	local HIDE = { shadow = false, transparency = 1, collider = true }
	local function collider(group, folder, name, x, y0, y1, z, dia)
		return cyl(group, folder, name, x, y0, y1, z, dia, C.pole, HIDE)
	end
	-- the three sidewalk trees: street_v1 trees in place. M15 PB ST3 (QB2 N2): all three round (st1_tree_a). Tree2 /
	-- Tree3 are twins across the street end (x 257, z -+21.5) and were a pine and a round tree (round, pine, round by
	-- index); twins now match, like the lamp pairs. Tree1 (no twin, beside the Garden Stall) stays round as it was.
	for i, t in L.trees do
		local y = baseY(t.on)
		piece("Street", "Props", "Tree" .. i, "st1_tree_a", CFrame.new(t.x, y, t.z), PROP)
		collider("Street", "Props", "Tree" .. i .. "_Collider", t.x, y, y + 4, t.z, 0.7)
	end
	-- M15 PB ST2 (plan 3.1): the lamp table. Every row is a PAIR: Lamp<row>_N on the north kerb and its twin Lamp<row>_S at
	-- the same x on the south kerb (the plaza pair in the Plaza: PlazaLamp<row>_N / _S). Each post carries ONE PointLight
	-- "Light" in its lantern (no shadows); the client enables it at night only. The lantern front (-Z) faces the road.
	local lights = 0
	local posts = {}
	for r, row in L.lampRows do
		for _, side in { { "N", -1 }, { "S", 1 } } do
			local z = side[2] * row.z
			local g, fo, pre = propHome(row)
			local tag = string.format("%sLamp%02d_%s", pre, r, side[1])
			local turn = if side[2] < 0 then CFrame.Angles(0, math.pi, 0) else CFrame.identity
			piece(g, fo, tag, "st1_lamp", CFrame.new(row.x, swTop, z) * turn,
				{ prop = true, light = L.lampLight, attrs = { LampRow = r, LampKind = row.why or (if row.entrance then "regular (plaza entrance)" else "regular") } })
			collider(g, fo, tag .. "_Collider", row.x, swTop, swTop + 7.4, z, 0.5)
			table.insert(posts, { name = tag, x = row.x, z = z, why = row.why })
			lights += 1
		end
	end
	-- the four planters off the median: street_v1 flower planters in place
	for i, pl in L.planters do
		local g, fo, pre = propHome(pl)
		piece(g, fo, pre .. "Planter" .. i, "st1_planter", CFrame.new(pl.x, baseY(pl.on), pl.z), PROP)
	end
	-- M15 PB ST2 (plan 3.2): the median, to the gap parks' standard. One module per tree (L.medianTrees: on the lamp
	-- pitch, half a step off the lamp pairs): the tree, a 10-stud hedge each side (centred tree +- 9), and at every module
	-- boundary (in line with a lamp pair) an accent between two flower planters (boundary +- 4). An accent between two
	-- modules of one section is a round shrub; one that closes a section (next to a crossing or the street end) is a
	-- topiary ball. Each median end at a crossing or the street end gets a rounded nose planter pointing at it; the
	-- ends next to the inner crossings on the street-centre side carry a Maple Lane blade behind their nose. Everything
	-- stands on the grass (y grassTop) inside z -2.5..2.5 (tree canopy radius <= 2.4, so nothing overhangs a lane).
	local planNotes: { string } = {}
	local count = {}
	-- M15 PB ST3 (QB2 F1, ruling R15-47): the LOW median pieces (hedges, planters, nose planters, accents) were
	-- walk-through, so an avatar carried onto the median by a lane belt stood inside a hedge. Each now gets ONE invisible
	-- box collider: the piece's own bounding box (SET, turned with the piece), inset COLLIDE_INSET on the four sides and
	-- never taller than the piece, so a player bumps into it or hops onto it. Never mesh collision. Trees stay
	-- pass-through above their trunk collider, like every tree in the game.
	local LOW = { Hedge = true, Planter = true, Nose = true, Accent = true }
	local COLLIDE_INSET = 0.1
	local function med(kind: string, id: string, x: number, cf: CFrame?)
		count[kind] = (count[kind] or 0) + 1
		local name = string.format("Median%s%02d", kind, count[kind])
		local at = cf or CFrame.new(x, grassTop, 0)
		local b = SET[id]
		-- fix round 2 (RE1 N-f): the piece's top above its foot from the manifest, so QA can check "no taller than the piece"
		local s = piece("Street", "Props", name, id, at, { prop = true, attrs = { PieceHeight = b[5] } })
		if LOW[kind] then
			local lo, hi = Vector3.new(b[1], b[2], b[3]), Vector3.new(b[4], b[5], b[6])
			local size = hi - lo - Vector3.new(2 * COLLIDE_INSET, 0, 2 * COLLIDE_INSET)
			add("Street", "Props", "Part", name .. "_Collider", size, at * CFrame.new((lo + hi) / 2), C.pole,
				{ shadow = false, transparency = 1, collider = true })
		end
		return s
	end
	local function segOf(x0: number, x1: number): { number }?
		for _, sg in segs do
			if x0 >= sg[1] + 0.3 and x1 <= sg[2] - 0.3 then
				return sg
			end
		end
		return nil
	end
	local NOSE_TIP, NOSE_BACK = 2.62, 1.42 -- st1_planter_nose: round tip at local -Z, flat back at +Z (from its D centre)
	local HEDGE_GAP = 0.25 -- M15 PB ST3 (QB2 F4): a hedge keeps this far from a nose planter (the east end's planter-nose gap is 0.26)
	local medianLines: { string } = {}
	-- M15 PB ST3 (QB2 N3): why the two median ends are not mirrored. The module is laid out from the plot columns (x0 =
	-- -192 / 0 / 192, pitch 48), which ARE symmetric about x 0, but the two street ends are not: the west end of the long
	-- median stops at the West crossing band (x -258, the crossing at x0 + 12 in front of the shop plaza), the east end
	-- runs on to the street end (x 274, no crossing there: the road ends at the leaderboard plaza). So the west section
	-- closes 18 studs after its last tree (-240: hedge, then the nose; no room for an accent cluster) and the east one 34
	-- after (240: hedge, planter, topiary, planter, nose). Mirroring would need the West crossing moved (a grid change)
	-- or the east cluster dropped; both change the approved module, so the ends stay as the rule builds them.
	local noses, blades = {}, {}
	for _, sg in segs do
		if sg[2] - sg[1] < 20 then
			med("Planter", "st1_planter", (sg[1] + sg[2]) / 2) -- the short piece in front of the shop plaza: one planter
			continue
		end
		for _, e in { { sg[1], -1 }, { sg[2], 1 } } do
			local endX, dir = e[1], e[2]
			local nx = endX - dir * (0.3 + NOSE_TIP) -- the tip 0.3 inside the median end
			-- local -Z -> world (dir, 0, 0): CFrame.Angles(0, t, 0) maps -Z to (-sin t, 0, -cos t)
			med("Nose", "st1_planter_nose", nx, CFrame.new(nx, grassTop, 0) * CFrame.Angles(0, -dir * math.pi / 2, 0))
			table.insert(noses, { lo = math.min(nx + dir * NOSE_TIP, nx - dir * NOSE_BACK), hi = math.max(nx + dir * NOSE_TIP, nx - dir * NOSE_BACK) })
			-- a Maple Lane blade where this end faces an inner crossing from the street-centre side (x -92, 92)
			for ci = 2, #CR.xs do
				local band = CR.xs[ci] - dir * half -- the band edge this end touches
				if math.abs(endX - band) < 0.01 and math.abs(endX) < math.abs(CR.xs[ci]) then
					table.insert(blades, { endX = endX, inward = -dir })
				end
			end
		end
	end
	local function clearOfNoses(x0: number, x1: number): boolean
		for _, n in noses do
			if x1 > n.lo - 0.1 and x0 < n.hi + 0.1 then
				return false
			end
		end
		return true
	end
	local treeSeg = {}
	for _, t in L.medianTrees do
		treeSeg[t.x] = segOf(t.x - 2.4, t.x + 2.4)
	end
	for _, t in L.medianTrees do
		local sg = treeSeg[t.x]
		if not sg then
			table.insert(planNotes, string.format("median tree x %.1f is not on a median segment: skipped", t.x))
			continue
		end
		med("Tree", t.kind, t.x)
		collider("Street", "Props", string.format("MedianTree%02d_Collider", count.Tree), t.x, grassTop, grassTop + 4, 0, 0.7)
		for _, s in { -1, 1 } do
			local hx = t.x + s * 9
			if segOf(hx - 5, hx + 5) == sg then
				-- M15 PB ST3 (QB2 F4): a hedge run whose outer end reaches into a nose planter (MedianHedge01 at the West
				-- crossing: 0.34 inside MedianNose01) slides toward its tree until it is HEDGE_GAP clear of the nose; the
				-- tree side keeps at least 1 stud to the canopy. testOldHedges (dry run only) keeps the old place, to show
				-- that the overlap check below fails on it.
				if not o.testOldHedges then
					for _, n in noses do
						if hx + 5 > n.lo - HEDGE_GAP and hx - 5 < n.hi + HEDGE_GAP then
							local want = if s > 0 then n.lo - HEDGE_GAP - 5 else n.hi + HEDGE_GAP + 5
							local inner = want - s * 5 -- the hedge end facing the tree
							if math.abs(inner - t.x) >= 2.4 + 1 then
								table.insert(medianLines, string.format("hedge at x %.2f moved to %.2f, %.2f clear of a nose planter", hx, want, HEDGE_GAP))
								hx = want
							end
						end
					end
				end
				med("Hedge", "st1_hedge", hx)
			end
		end
	end
	local accents = {}
	for _, t in L.medianTrees do
		local sg = treeSeg[t.x]
		for _, s in { -1, 1 } do
			local bx = t.x + s * L.pitch / 2
			if sg and not accents[bx] and segOf(bx - 1.2, bx + 1.2) == sg then
				accents[bx] = true
				local internal = treeSeg[t.x + s * L.pitch] == sg
				med("Accent", if internal then "st1_shrub" else "st1_topiary", bx)
				for _, ps in { -1, 1 } do
					local px = bx + ps * 4
					if segOf(px - 1.4, px + 1.4) == sg and clearOfNoses(px - 1.4, px + 1.4) then
						med("Planter", "st1_planter", px)
					end
				end
			end
		end
	end
	-- M15 PB ST2 (plan 4.3, ruling R15-21): the Maple Lane blades. ST1's post (no rotation: its saddle and the board run
	-- along x, the street), the board drawn by the kit ("street", 2.0 studs) centred on the post, its lower edge B.y0
	-- above the post's foot, ST1's maple-leaf caps at both board ends (reaching capReach beyond each). The post stands
	-- half the blade + capReach + back from the median end, so nothing hangs over the crossing; the nose planter is in
	-- front of it. Front face (-Z) reads from the north sidewalk, Back (+Z) from the south one.
	local BL = L.blade
	local bs = SignKit.boardSize("street", BL.text)
	table.sort(blades, function(a, b)
		return a.endX < b.endX
	end)
	for k, bl in blades do
		local tag = if k == 1 then "StreetSign" else "StreetSign" .. k
		local px = bl.endX + bl.inward * (bs.X / 2 + BL.capReach + BL.back)
		local y0 = grassTop + BL.y0
		-- night: ST1's caps and the post went dark beside the self-lit board (the nearest lamp pair is 11 studs off), so
		-- the post carries a soft sign light at the board's centre (night only)
		-- M15 PB ST3 (R15-55): signUnit = one sign unit for the camera fade: board, post and caps
		piece("Street", "Props", tag .. "_Post", "st1_blade_post", CFrame.new(px, grassTop, 0),
			{ prop = true, signLight = L.signLight.blade, signUnit = tag })
		lights += #L.signLight.blade.at
		collider("Street", "Props", tag .. "_Collider", px, grassTop, y0 - 0.4, 0, 0.45)
		box("Street", "Props", tag .. "_Board", px - bs.X / 2, px + bs.X / 2, y0, y0 + bs.Y, -BL.thick / 2, BL.thick / 2, Color3.fromHex(SignKit.STYLES.street.board),
			{ prop = true, collide = false, query = false, signUnit = tag, labels = { { face = Enum.NormalId.Front, style = "street", text = BL.text }, { face = Enum.NormalId.Back, style = "street", text = BL.text } } })
		piece("Street", "Props", tag .. "_CapE", "st1_blade_cap", CFrame.new(px + bs.X / 2, y0, 0), { prop = true, signUnit = tag })
		piece("Street", "Props", tag .. "_CapW", "st1_blade_cap", CFrame.new(px - bs.X / 2, y0, 0) * CFrame.Angles(0, math.pi, 0), { prop = true, signUnit = tag })
	end
	-- M15 PB ST2 (plan 4.2 wayfinding, lead's call in the plan review): a fingerpost at each landing of the two inner
	-- crossings instead of the doubled cue lamps. ST1's post; arms are kit boards ("wayfinding", 1.2 studs) from the
	-- post axis outward with ST1's arrow tip at the far end; both faces carry the word.
	local FG = L.finger
	local up = Vector3.yAxis
	for ci = 2, #CR.xs do
		local cx = CR.xs[ci]
		local away = if cx < 0 then -1 else 1
		local px = cx + away * (half + FG.off)
		for _, sd in { { "N", -1 }, { "S", 1 } } do
			local pz = sd[2] * FG.z
			local tag = string.format("Fingerpost_%s%s", CR.names[ci], sd[1])
			-- M15 PB ST3 (R15-55): signUnit = one sign unit for the camera fade: the pole, its three arms and their tips
			piece("Street", "Props", tag, "st1_post", CFrame.new(px, swTop, pz), { prop = true, signLight = L.signLight.finger, signUnit = tag })
			lights += #L.signLight.finger.at
			collider("Street", "Props", tag .. "_Collider", px, swTop, swTop + 9, pz, 0.45)
			for _, arm in { { "Egg Shop", Vector3.new(-1, 0, 0), FG.highY }, { "Town Board", Vector3.new(1, 0, 0), FG.highY }, { "Park", Vector3.new(0, 0, sd[2]), FG.lowY } } do
				local word, d, ay = arm[1], arm[2], arm[3]
				local ab = SignKit.boardSize("wayfinding", word)
				local base = Vector3.new(px, swTop + ay, pz)
				local an = tag .. "_" .. string.gsub(word, " ", "")
				add("Street", "Props", "Part", an, Vector3.new(ab.X, ab.Y, FG.thick), CFrame.fromMatrix(base + d * (ab.X / 2) + up * (ab.Y / 2), d, up),
					Color3.fromHex(SignKit.STYLES.wayfinding.board),
					{ collide = false, query = false, signUnit = tag, labels = { { face = Enum.NormalId.Front, style = "wayfinding", text = word }, { face = Enum.NormalId.Back, style = "wayfinding", text = word } } })
				piece("Street", "Props", an .. "_Tip", "st1_finger_tip", CFrame.fromMatrix(base + d * ab.X, d, up), { signUnit = tag })
			end
		end
	end
	-- M15 PB ST3 (QB2 F5, ON since R15-53: L.crossingBollards.on, or opts.crossingBollards for one build): a lit
	-- bollard each side of every kerb ramp of the inner crossings (8 bollards, 8 night lights). Fix round 2 (RE1 N-g): the
	-- collider is the bollard's own footprint box (the manifest bbox, 0.76 x 0.88, its full height), not a 0.5 cylinder
	local CB = L.crossingBollards
	local cbOn = if o.crossingBollards ~= nil then o.crossingBollards == true else CB.on
	if cbOn then
		for ci = 2, #CR.xs do
			local cx = CR.xs[ci]
			for _, sd in { { "N", -1 }, { "S", 1 } } do
				for _, e in { { "W", -1 }, { "E", 1 } } do
					local bx, bz = cx + e[2] * (half + CB.out), sd[2] * CB.z
					local tag = string.format("CrossingBollard_%s%s%s", CR.names[ci], sd[1], e[1])
					local bcf = CFrame.new(bx, swTop, bz) * (if sd[2] < 0 then CFrame.Angles(0, math.pi, 0) else CFrame.identity)
					piece("Street", "Props", tag, "st1_bollard", bcf,
						{ prop = true, light = { range = CB.range, brightness = CB.brightness }, attrs = { LampKind = "crossing bollard" } })
					local bb = SET.st1_bollard
					local blo, bhi = Vector3.new(bb[1], bb[2], bb[3]), Vector3.new(bb[4], bb[5], bb[6])
					add("Street", "Props", "Part", tag .. "_Collider", bhi - blo, bcf * CFrame.new((blo + bhi) / 2), C.pole,
						{ shadow = false, transparency = 1, collider = true })
					lights += 1
				end
			end
		end
	end
	for i, b in L.benches do
		local y = swTop
		local g, fo, pre = propHome(b)
		local tag = pre .. "Bench" .. i
		local f = b.face
		box(g, fo, tag .. "_Seat", b.x - 2, b.x + 2, y + 0.9, y + 1.2, b.z - 0.7, b.z + 0.7, C.benchWood, PROP)
		box(g, fo, tag .. "_Back", b.x - 2, b.x + 2, y + 1.2, y + 2.4, b.z - f * 0.725, b.z - f * 0.475, C.benchWood, PROP)
		box(g, fo, tag .. "_LegA", b.x - 1.75, b.x - 1.45, y, y + 0.9, b.z - 0.6, b.z + 0.6, C.pole, PROP)
		box(g, fo, tag .. "_LegB", b.x + 1.45, b.x + 1.75, y, y + 0.9, b.z - 0.6, b.z + 0.6, C.pole, PROP)
	end
	--------------------------------------------------- Shop (shell with an OPEN storefront facing +X; no interior to enter)
	local SH = L.shop
	local F, B, H = SH.frontX, SH.backX, SH.height
	local function sbox(name, x0, x1, y0, y1, z0, z1, color, extra)
		return box("Shop", nil, name, x0, x1, y0, y1, z0, z1, color, extra)
	end
	local body = sbox("Body", B, F, 0, H, SH.z0, SH.z1, C.shopWall)
	body.primary = true
	sbox("BaseTrim", B - 0.2, F - 0.4, 0, 1.2, SH.z0 - 0.2, SH.z1 + 0.2, C.shopTrim) -- stops behind the storefront plane
	sbox("Cornice", B - 0.4, F + 0.4, H, H + 1, SH.z0 - 0.4, SH.z1 + 0.4, C.shopTrim)
	-- front gable (triangle above the cornice): two wedges, tall faces meeting at z = 0
	local gHalf = (SH.z1 - SH.z0) / 2
	for k, side in { -1, 1 } do
		local cz = (SH.z0 + SH.z1) / 2 + side * gHalf / 2
		add("Shop", nil, "Wedge", k == 1 and "GableN" or "GableS", Vector3.new(1, 4, gHalf), CFrame.new(F - 0.5, H + 1 + 2, cz) * CFrame.Angles(0, side == 1 and math.pi or 0, 0), C.shopWall)
	end
	-- sign tower behind the gable
	local tx = F - 6
	sbox("Tower", tx - 3, tx + 3, H + 1, H + 11, -4, 4, C.shopTower)
	sbox("TowerBand", tx - 3.2, tx + 3.2, H + 10.6, H + 11.2, -4.2, 4.2, C.awningB)
	for k, side in { -1, 1 } do
		add("Shop", nil, "Wedge", k == 1 and "TowerCapN" or "TowerCapS", Vector3.new(6.8, 3, 4.4), CFrame.new(tx, H + 11 + 1.5, side * 2.2) * CFrame.Angles(0, side == 1 and math.pi or 0, 0), C.shopCap)
	end
	-- blank round sign on the tower front (Cylinder axis = local X = +X, so it already faces down the street)
	add("Shop", nil, "Part", "TowerDisc", Vector3.new(0.4, 4.6, 4.6), CFrame.new(tx + 3.2, H + 7.5, 0), C.signBoard, { shape = Enum.PartType.Cylinder })
	add("Shop", nil, "Part", "TowerDiscInner", Vector3.new(0.2, 3.4, 3.4), CFrame.new(tx + 3.45, H + 7.5, 0), C.awningA, { shape = Enum.PartType.Cylinder })
	ball("Shop", nil, "Finial", tx, H + 14.6, 0, 1.6, C.warm, { collide = false, query = false, shadow = false, material = Enum.Material.Neon })
	-- open storefront: the roller shutter is rolled up under its housing; behind the counter a warm lit back wall (the
	-- facade itself: the shell has no interior and nothing opens into it)
	local shY0, shY1 = swTop, 9 -- free-build pass: 8 -> 9 (the crown pedestals then; M12 B34: room over the vendors' heads)
	local SO = L.shopOpen
	local OH = SO.openHalfZ
	sbox("StoreBack", F, F + 0.1, shY0, shY1, -OH, OH, C.interior)
	-- rolled shutter: a cylinder lying along Z (axis = local X turned 90 degrees about Y), half inside the housing
	add("Shop", nil, "Part", "ShutterRolled", Vector3.new(2 * OH, 1, 1), CFrame.new(F + 0.6, shY1 - 0.3, 0) * CFrame.Angles(0, math.pi / 2, 0), C.shutter,
		{ shape = Enum.PartType.Cylinder })
	-- M12 (B34): an empty counter (on the plaza, keeperDepth in front of the facade) with a cream top slab; behind it one
	-- stand per Egg Shop vendor (Shared.Shop.EGG_SHOP), its nameplate (Shop.VENDORS word) on the counter front below it,
	-- spread evenly. Nothing per egg.
	local cx0 = F + SO.keeperDepth
	sbox("Counter", cx0, cx0 + SO.counterDepth, swTop, SO.counterTopY, -SO.counterHalfZ, SO.counterHalfZ, C.counterWood)
	sbox("CounterTop", cx0 - SO.slabOver, cx0 + SO.counterDepth + SO.slabOver, SO.counterTopY, SO.slabTop, -SO.counterHalfZ - SO.slabOver, SO.counterHalfZ + SO.slabOver, C.awningB)
	-- M15 PB SK2 fix round 1: the counter guard (see shopOpen.guard). Transparency 1, CanCollide true (it must stop
	-- avatars), CanQuery true (Roblox allows CanQuery false only on non-colliding parts; nothing of the game raycasts the
	-- shop: prompts and the panel are screen UI, Placement / PlaceAim cast against plot parts only, and the follow
	-- camera's occlusion ignores fully transparent parts), CanTouch false (`touch = false`, read in the part loop)
	do
		local GD = SO.guard
		local gx0, gx1 = cx0 - SO.slabOver, cx0 + SO.counterDepth + SO.slabOver -- the slab's footprint
		local gz = SO.counterHalfZ + SO.slabOver
		local inv = { shadow = false, transparency = 1, touch = false, attrs = { Guard = true } }
		sbox("CounterGuard", gx0, gx1, SO.slabTop, GD.top, -gz, gz, C.awningB, inv)
		sbox("CounterGuardN", F + 0.1, gx1, swTop, GD.top, -gz - GD.endThick, -gz, C.awningB, inv)
		sbox("CounterGuardS", F + 0.1, gx1, swTop, GD.top, gz, gz + GD.endThick, C.awningB, inv)
	end
	local shopModule = shared and shared:FindFirstChild("Shop")
	assert(shopModule, "ReplicatedStorage.HAC.Shared.Shop missing: sync src before running BuildStreet")
	local ShopRules = require(shopModule) :: any
	local VS = SO.vendorSign
	local nV = #ShopRules.EGG_SHOP
	for i, v in ShopRules.EGG_SHOP do
		local z = SO.counterHalfZ * (1 - (2 * i - 1) / nV) -- left -> right seen from the plaza = +Z -> -Z
		local feetX = F + SO.keeperDepth - SO.slabOver - SO.standBack -- M15 PB SK1: standBack behind the slab's back edge
		add("Shop", nil, "Part", "VendorStand_" .. v, Vector3.new(2 * (feetX - F), 0.2, 2),
			CFrame.lookAt(Vector3.new(feetX, swTop + 0.1, z), Vector3.new(F + 10, swTop + 0.1, z)), C.signBoard,
			{ collide = false, query = false, shadow = false, transparency = 1, attrs = { Vendor = v, Ladder = i } })
		-- M15 PB SK1 (gate G1): the nameplate's word through the one sign kit (src/shared/SignKit.luau, `counter` style:
		-- board, colours, FredokaOne at 1.3 studs, self-lit), called here for this plate and not through `label`. The plan
		-- above only lists parts, so the call runs once this build has made the part (deferred to the end of the build;
		-- the part without a kit gui is the new one: an old plate still standing already has its "LabelRight")
		local plate = sbox("VendorSign_" .. v, cx0 + SO.counterDepth, cx0 + SO.counterDepth + 0.12, VS.y0, VS.y1, z - VS.halfZ, z + VS.halfZ, C.signBoard,
			{ attrs = { Vendor = v } })
		if not dry then
			local kitModule = shared and shared:FindFirstChild("SignKit")
			assert(kitModule, "ReplicatedStorage.HAC.Shared.SignKit missing: sync src before running BuildStreet")
			local SignKit = require(kitModule) :: any
			local word, plateName = ShopRules.VENDORS[v] or v, plate.name
			task.defer(function()
				for _ = 1, 200 do
					local world = workspace:FindFirstChild("HAC_World")
					local shopModel = world and world:FindFirstChild("Shop")
					local p = shopModel and shopModel:FindFirstChild(plateName)
					if p and p:IsA("BasePart") and not p:FindFirstChild("LabelRight") then
						SignKit.apply(p, Enum.NormalId.Right, "counter", word)
						return
					end
					task.wait(0.05)
				end
				warn("[BuildStreet] " .. plateName .. ": no new plate found for its SignKit word")
			end)
		end
	end
	-- M15 PB SG2 fix round 1 (lead's R15-50 C, QS1 SF2 / SF4): the stock board is ONE notice board of the sign family,
	-- standing on two legs at the NORTH end of the shop front, at right angles to the facade (its face looks south, +Z,
	-- over the plaza and the counter), beside the stall opening and not over it. Why there: rows of 0.60+ studs need a
	-- board 12 wide or more (the longest row is 19.2 x the text height, wrapped onto two lines) and the facade beside
	-- the opening has 4.4; the south flank is Santa's corner (arch z 24.4, brazier, Planter2). Here it stands z -19.0,
	-- from the facade (x F + 0.5) 12 east (to x -268.5: further east it hid "Garden Stall" from the street), in front of
	-- Planter1 (z <= -19.6) and Tree1's canopy (z <= -19.44), clear of PillarN (z >= -18.6) and the awning (|z| <= 18);
	-- the north shop lamp (z -22.5) is behind it. Panel y 1.0 .. 10.4 (SignKit.STOCK_BOARD 12 x 9.4: rows 0.66, at least
	-- 0.60), its title strip "In stock now" (counter style, 1.3) on top, y 10.4 .. 12.1, as wide as the panel; legs to
	-- the title's top. The panel
	-- part's Right face (local +X) is turned to +Z, so Boards.luau draws on the same face as before. shopOpen.stock
	-- stays as it was (not this package's numbers; nothing reads it now).
	local ST = SignKit.STOCK_BOARD
	local SBZ, SBX0, SBY0 = ST.z, F + ST.xFromFacade, ST.y0
	local TITLE_H = SignKit.boardSize("counter", "In stock now").Y -- 1.7
	local faceSouth = CFrame.Angles(0, -math.pi / 2, 0) -- local +X (Right) -> world +Z
	local midX = SBX0 + ST.w / 2
	local sb = add("Shop", nil, "Part", "StockBoard", Vector3.new(0.25, ST.h, ST.w), CFrame.new(midX, SBY0 + ST.h / 2, SBZ) * faceSouth, C.boardFace)
	sb.attrs = { Board = "Stock" }
	-- fix round 2 (R15-54 3): the title on the back (Left, north) face too; Boards.luau draws the rows on both faces
	add("Shop", nil, "Part", "StockBoardHeader", Vector3.new(0.25, TITLE_H, ST.w), CFrame.new(midX, SBY0 + ST.h + TITLE_H / 2, SBZ) * faceSouth, C.signBoard,
		{ labels = { { face = Enum.NormalId.Right, style = "counter", text = "In stock now" }, { face = Enum.NormalId.Left, style = "counter", text = "In stock now" } } })
	for k, lx in { SBX0 - 0.2, SBX0 + ST.w + 0.2 } do
		box("Shop", nil, k == 1 and "StockBoardLegW" or "StockBoardLegE", lx - 0.2, lx + 0.2, swTop, SBY0 + ST.h + TITLE_H + 0.1, SBZ - 0.2, SBZ + 0.2, C.pole)
	end
	-- Visit "shop" arrival: on the plaza, facing the counter
	add("Shop", nil, "Part", "ShopSpawn", Vector3.new(4, 0.2, 4),
		CFrame.lookAt(Vector3.new(SO.spawn.x, swTop + 0.1, SO.spawn.z), Vector3.new(F, swTop + 0.1, SO.spawn.z)), C.signBoard,
		{ collide = false, query = false, shadow = false, transparency = 1 })
	sbox("PillarN", F, F + 0.8, 0, shY1, -OH - 1.6, -OH, C.shopTrim)
	sbox("PillarS", F, F + 0.8, 0, shY1, OH, OH + 1.6, C.shopTrim)
	sbox("ShutterHousing", F, F + 1, shY1, shY1 + 1.2, -OH - 1.6, OH + 1.6, C.shopTrim)
	-- striped awning: sloped 3-wide stripes over the opening and its pillars, 4 out from the wall, dropping 1.5
	local run, drop = 4, 1.5
	local slope = math.atan2(drop, run)
	local slen = math.sqrt(run * run + drop * drop)
	local topY = 10.8
	local nStripes = math.ceil((OH + 1) * 2 / 3)
	local aHalf = nStripes * 3 / 2
	for i = 1, nStripes do
		local zc = -aHalf + 3 * (i - 0.5)
		add("Shop", nil, "Part", string.format("AwningStripe%d", i), Vector3.new(slen, 0.25, 3),
			CFrame.new(F + run / 2, topY - drop / 2, zc) * CFrame.Angles(0, 0, -slope), i % 2 == 1 and C.awningA or C.awningB)
	end
	sbox("AwningValance", F + run - 0.1, F + run + 0.1, topY - drop - 0.7, topY - drop + 0.1, -aHalf, aHalf, C.awningA)
	-- M15 PB SK3 (QF1 S2): the awning guard (see shopOpen.awningGuard); the counter guards' properties (Transparency 1,
	-- collide, query, touch false, no shadow, attribute Guard). Its bottom is the valance's top, so it never reaches down
	-- to the plaza in front of the counter (an avatar there meets the valance and the awning first, as before)
	do
		-- the awning (z +-18), the shutter housing / pillars (z +-18.6) and, SK3 round 2 (QF1 re-check R2), out to the
		-- Cornice's ends (z +-23.4): from the corner lamp's collider (top 7.8) a default avatar jumped onto the cornice corner
		local AZ = math.max(aHalf, OH + 1.6, (SH.z1 - SH.z0) / 2 + 0.4)
		sbox("AwningGuard", F, F + run + 0.1, topY - drop + 0.1, SO.awningGuard.top, -AZ, AZ, C.awningB,
			{ shadow = false, transparency = 1, touch = false, attrs = { Guard = true } })
	end
	-- sign board above the awning: preset "Egg Shop" on its +X (Right) face (replaces the old blank board + "Closed")
	sbox("SignFrame", F, F + 0.4, 11.4, 15.6, -11.5, 11.5, C.shopTower)
	sbox("SignBoard", F + 0.35, F + 0.65, 11.8, 15.2, -11, 11, C.signBoard,
		{ labels = { { face = Enum.NormalId.Right, style = "shop", text = "Egg Shop" } } })
	-- shuttered side windows (closed shell, nothing to enter)
	for _, side in { -1, 1 } do
		local zf = side == -1 and SH.z0 or SH.z1
		for j, wx in { B + 6, B + 15 } do
			sbox(string.format("SideShutter%s%d", side == -1 and "N" or "S", j), wx - 2, wx + 2, 5, 10, math.min(zf, zf + side * 0.3), math.max(zf, zf + side * 0.3), C.shutter)
		end
	end
	-- plaza in front of the shop, sidewalk height, joins both sidewalks and the West crossing
	local PZ = L.plaza
	sbox("Plaza", PZ.x0, PZ.x1, swTop - SW.thick, swTop, PZ.z0, PZ.z1, C.plaza)

	--------------------------------------------------- Leaderboard plaza (east end, where the Mayor plot was)
	-- Pad joined flush to the east landing; two board stands at x = boardX facing WEST (-X, down the street), each a panel
	-- the client fills (Board_Charm / Board_Coins, SurfaceGui on the Front face) under a preset title plate, and one
	-- "Town Board" header across both stands. A panel turned +90 degrees about Y has its local -Z (Front) toward -X and its
	-- width (local X) along world Z.
	local EP = L.eastPlaza
	local pad = box("Plaza", nil, "PlazaPad", EP.x0, EP.x1, swTop - SW.thick, swTop, EP.z0, EP.z1, C.plaza)
	pad.primary = true
	local FACE_WEST = CFrame.Angles(0, math.pi / 2, 0)
	local THICK = 0.5
	-- each stand is a Model (Board_Charm / Board_Coins, attributes Board + Title) holding Panel (the client draws the
	-- rows on its Front face), TitlePlate (preset title), LegA, LegB
	for _, bd in EP.boards do
		local stand = { sub = bd.name, subAttrs = { Board = bd.key, Title = bd.title } }
		local h = EP.boardY1 - EP.boardY0
		local panel = add("Plaza", nil, "Part", "Panel", Vector3.new(EP.boardW, h, THICK), CFrame.new(EP.boardX, EP.boardY0 + h / 2, bd.z) * FACE_WEST, C.boardFace, stand)
		panel.attrs = { Board = bd.key, Title = bd.title }
		panel.primary = true
		local th = EP.titleY1 - EP.boardY1 - 0.1
		add("Plaza", nil, "Part", "TitlePlate", Vector3.new(EP.boardW, th, THICK), CFrame.new(EP.boardX, EP.boardY1 + 0.1 + th / 2, bd.z) * FACE_WEST, C.boardTitle,
			{ sub = bd.name, labels = { { face = Enum.NormalId.Front, style = "boardTitle", text = bd.title } } })
		for k, side in { -1, 1 } do
			local lz = bd.z + side * (EP.boardW / 2 + 0.3)
			box("Plaza", nil, k == 1 and "LegA" or "LegB", EP.boardX + 0.3, EP.boardX + 0.9, swTop, EP.headerY1, lz - 0.3, lz + 0.3, C.pole, { sub = bd.name })
		end
	end
	do
		local zA, zB = EP.boards[1].z - EP.boardW / 2 - 0.6, EP.boards[#EP.boards].z + EP.boardW / 2 + 0.6
		local hh = EP.headerY1 - EP.headerY0
		add("Plaza", nil, "Part", "TownSign", Vector3.new(zB - zA, hh, THICK), CFrame.new(EP.boardX, EP.headerY0 + hh / 2, (zA + zB) / 2) * FACE_WEST, C.streetSign,
			{ labels = { { face = Enum.NormalId.Front, style = "boardHeader", text = "Town Board" } } })
	end
	-- Visit "plaza" arrival: on the pad, facing the boards
	add("Plaza", nil, "Part", "PlazaSpawn", Vector3.new(4, 0.2, 4),
		CFrame.lookAt(Vector3.new(EP.spawn.x, swTop + 0.1, EP.spawn.z), Vector3.new(EP.boardX, swTop + 0.1, EP.spawn.z)), C.plaza,
		{ collide = false, query = false, shadow = false, transparency = 1 })

	-- M11 (B11, moved by the lead): Visit "santa" arrival, on the south sidewalk 6 studs east of Santa's line, facing south
	add("Street", "Santa", "Part", "SantaSpawn", Vector3.new(4, 0.2, 4),
		CFrame.lookAt(Vector3.new(L.santa.spawnX, swTop + 0.1, L.santa.spawnZ), Vector3.new(L.santa.spawnX, swTop + 0.1, L.santa.z)), C.plaza,
		{ collide = false, query = false, shadow = false, transparency = 1, attrs = { SantaStand = CFrame.new(L.santa.x, 0, L.santa.z) } })

	-- M13P2 B51: the Garden Stall's vendor stand (feet at its centre, facing the street): Vendors.luau puts the NPC and
	-- the prompt there; the booth model itself is cloned below (build)
	local gardenCF = CFrame.new(L.garden.x, 0, L.garden.z) * CFrame.Angles(0, math.pi, 0) -- template front -Z -> world +Z
	local gv = L.garden.vendor
	add("Street", "Garden", "Part", "VendorStand_garden", Vector3.new(2.4, 0.2, 2), gardenCF * CFrame.new(gv[1], gv[2] + 0.1, gv[3]), C.plaza,
		{ collide = false, query = false, shadow = false, transparency = 1, attrs = { Vendor = "garden" } })

	------------------------------------------------------------------ checks + bounds (pure)
	local function aabb(s)
		local cf, sz = s.cframe, s.size
		local r, u, b = cf.RightVector, cf.UpVector, -cf.LookVector
		local hx, hy, hz = sz.X / 2, sz.Y / 2, sz.Z / 2
		local e = Vector3.new(
			math.abs(r.X) * hx + math.abs(u.X) * hy + math.abs(b.X) * hz,
			math.abs(r.Y) * hx + math.abs(u.Y) * hy + math.abs(b.Y) * hz,
			math.abs(r.Z) * hx + math.abs(u.Z) * hy + math.abs(b.Z) * hz
		)
		return cf.Position - e, cf.Position + e
	end
	local footprints = {}
	for row = 1, 2 do
		local sign = row == 1 and -1 or 1
		for ci, px in P.columns do
			local zA, zB = sign * P.porchEndZ, sign * (P.rowZ + P.half)
			table.insert(footprints, { name = "Plot" .. ((row - 1) * 3 + ci), x0 = px - P.half, x1 = px + P.half, z0 = math.min(zA, zB), z1 = math.max(zA, zB) })
		end
	end
	local warnings: { string } = {}
	local groups: { [string]: number } = {}
	local bounds = {}
	local EPS = 0.01
	for _, s in specs do
		local key = s.folder or s.group
		groups[key] = (groups[key] or 0) + 1
		local mn, mx = aabb(s)
		local bb = bounds[s.group]
		if bb then
			bounds[s.group] = { min = bb.min:Min(mn), max = bb.max:Max(mx) }
		else
			bounds[s.group] = { min = mn, max = mx }
		end
		local pad = s.prop and L.propClear or 0
		for _, f in footprints do
			if mn.X < f.x1 + pad - EPS and mx.X > f.x0 - pad + EPS and mn.Z < f.z1 + pad - EPS and mx.Z > f.z0 - pad + EPS then
				table.insert(warnings, string.format("%s overlaps %s%s", s.name, f.name, pad > 0 and " clearance" or ""))
			end
		end
		if s.prop then
			for _, c in crossings do
				if mn.X < c.x1 - EPS and mx.X > c.x0 + EPS and mn.Z < c.z1 - EPS and mx.Z > c.z0 + EPS then
					table.insert(warnings, s.name .. " sits on " .. c.name)
				end
			end
			for _, fp in frontPaths do
				-- keep the whole approach clear: path plus the sidewalk strip in front of it
				local z0, z1 = fp.z0, fp.z1
				z0, z1 = math.min(z0, z0 < 0 and SW.north.z1 or SW.south.z0), math.max(z1, z1 > 0 and SW.south.z0 or SW.north.z1)
				if mn.X < fp.x1 - EPS and mx.X > fp.x0 + EPS and mn.Z < z1 - EPS and mx.Z > z0 + EPS then
					table.insert(warnings, s.name .. " blocks " .. fp.name)
				end
			end
		end
	end
	for _, n in planNotes do
		table.insert(warnings, n)
	end
	-- M15 PB ST2 (plan 3.1, "proof"): the lamp table check. Fails LOUDLY (error) in a dry run and in a build: every post
	-- has a twin at the same x on the other kerb; along each kerb every spacing is the pitch or touches a NAMED exception;
	-- no two posts are within 12 studs of each other.
	local lampLines: { string } = {}
	if o.testLamp then
		-- proof that the check bites: a stray post (dry run only, e.g. { x = -100, z = -16.5 }) must make it fail
		assert(dry, "testLamp is for a dry run only")
		table.insert(posts, { name = "TestLamp", x = o.testLamp.x, z = o.testLamp.z })
	end
	do
		local errs: { string } = {}
		for _, a in posts do
			local twin = nil
			for _, b in posts do
				if b ~= a and math.abs(b.x - a.x) < 0.01 and math.abs(b.z + a.z) < 0.01 then
					twin = b
				end
			end
			if not twin then
				table.insert(errs, a.name .. " has no twin across the street")
			end
		end
		for _, side in { -1, 1 } do
			local kerb = {}
			for _, p in posts do
				if p.z * side > 0 then
					table.insert(kerb, p)
				end
			end
			table.sort(kerb, function(a, b)
				return a.x < b.x
			end)
			for i = 2, #kerb do
				local a, b = kerb[i - 1], kerb[i]
				local d = b.x - a.x
				local regular = math.abs(d - L.pitch) < 0.01
				local why = if regular then nil elseif a.why and b.why and a.why ~= b.why then a.why .. " / " .. b.why else (b.why or a.why)
				if not regular and not why then
					table.insert(errs, string.format("%s -> %s: spacing %.1f is neither %d nor a named exception", a.name, b.name, d, L.pitch))
				end
				table.insert(lampLines, string.format("%s x %.1f -> %s x %.1f: %.1f%s", a.name, a.x, b.name, b.x, d, if regular then "" else "  EXCEPTION " .. tostring(why)))
			end
		end
		local closest = math.huge
		for i, a in posts do
			for j = i + 1, #posts do
				local b = posts[j]
				local dd = math.sqrt((a.x - b.x) ^ 2 + (a.z - b.z) ^ 2)
				closest = math.min(closest, dd)
				if dd < 12 then
					table.insert(errs, string.format("%s and %s are %.1f apart (< 12)", a.name, b.name, dd))
				end
			end
		end
		table.insert(lampLines, string.format("posts %d (%d pairs, one PointLight each), street PointLights in all %d (posts, sign lights, crossing bollards), closest two posts %.1f apart", #posts, #posts / 2, lights, closest))
		if #errs > 0 then
			error("[BuildStreet] lamp table check FAILED:\n" .. table.concat(errs, "\n"))
		end
		table.insert(lampLines, "lamp table check OK: every post has its twin, every spacing is " .. L.pitch .. " or a named exception, none within 12")
	end
	-- M15 PB ST3 (QB2 F4): the median overlap check. Fails LOUDLY (error) in a dry run and in a build when two street_v1
	-- pieces standing on the median (centre |z| < median half-width: trees, hedges, planters, accents, noses, the blade
	-- posts and caps) overlap, box against box (the manifest bounding boxes, turned with the piece). Proof that it bites:
	-- BuildStreet({ dryRun = true, testOldHedges = true }) keeps MedianHedge01 where it was and must fail.
	if o.testOldHedges then
		assert(dry, "testOldHedges is for a dry run only")
	end
	do
		local onMedian = {}
		for _, s in specs do
			if s.class == "Clone" and s.folder == "Props" and math.abs(s.cframe.Position.Z) < L.median.z1 then
				local mn, mx = aabb(s)
				table.insert(onMedian, { name = s.name, mn = mn, mx = mx })
			end
		end
		local errs: { string } = {}
		local closest, closestPair = math.huge, ""
		for i, a in onMedian do
			for j = i + 1, #onMedian do
				local b = onMedian[j]
				local ox = math.min(a.mx.X, b.mx.X) - math.max(a.mn.X, b.mn.X)
				local oy = math.min(a.mx.Y, b.mx.Y) - math.max(a.mn.Y, b.mn.Y)
				local oz = math.min(a.mx.Z, b.mx.Z) - math.max(a.mn.Z, b.mn.Z)
				if ox > 0.001 and oy > 0.001 and oz > 0.001 then
					table.insert(errs, string.format("%s and %s overlap by %.2f (x) x %.2f (z)", a.name, b.name, ox, oz))
				elseif oy > 0.001 and oz > 0.001 and -ox < closest then
					closest, closestPair = -ox, a.name .. " / " .. b.name
				end
			end
		end
		table.insert(medianLines, string.format("median pieces %d, closest two along the street %.2f apart (%s)", #onMedian, closest, closestPair))
		if #errs > 0 then
			error("[BuildStreet] median overlap check FAILED:\n" .. table.concat(errs, "\n"))
		end
		table.insert(medianLines, "median overlap check OK: no two median pieces overlap")
	end
	local tris = { Street = 0, Shop = 0, Plaza = 0 }
	for _, s in specs do
		tris[s.group] = (tris[s.group] or 0) + (s.tris or (if s.shape == Enum.PartType.Ball or s.shape == Enum.PartType.Cylinder then 0 else 12))
	end
	local result = {
		dryRun = dry,
		parts = #specs,
		lampCheck = lampLines,
		medianCheck = medianLines, -- M15 PB ST3: the median overlap check and the moved hedges
		crossingBollards = cbOn, -- M15 PB ST3: the crossing bollards (ON since R15-53; false only when switched off)
		meshTris = tris, -- street_v1 triangles (manifest) + 12 per plain box / wedge (balls and cylinders: engine meshes, not counted)
		groups = groups,
		streetBounds = bounds.Street,
		shopBounds = bounds.Shop,
		plazaBounds = bounds.Plaza,
		partsByContainer = { Street = 0, Shop = 0, Plaza = 0 },
		crossings = crossings,
		frontPaths = frontPaths,
		pointLights = lights,
		warnings = warnings,
		gridMode = Grid.MODE,
		vendors = nV, -- M12 B34: vendor stands at the Egg Shop counter (was pedestals = 8)
	}
	for _, s in specs do
		result.partsByContainer[s.group] = (result.partsByContainer[s.group] or 0) + (s.meshParts or 1) -- a street_v1 clone: its mesh parts
	end
	if result.partsByContainer.Street + result.partsByContainer.Shop + result.partsByContainer.Plaza > 600 then
		table.insert(warnings, "part budget: Street + Shop + Plaza exceeds 600")
	end
	if dry then
		return result
	end
	-- M15 PB ST2: refuse BEFORE anything is destroyed when a street_v1 template is missing
	local streetAssets = hac and hac:FindFirstChild("Assets") and hac.Assets:FindFirstChild("Street")
	for _, s in specs do
		if s.class == "Clone" then
			local tpl = streetAssets and streetAssets:FindFirstChild(s.template)
			assert(tpl and tpl:IsA("Model"), `ReplicatedStorage.HAC.Assets.Street.{s.template} missing: run studio/ImportStreet.luau first`)
		end
	end

	------------------------------------------------------------------ build (replaces only Street and Shop)
	local world = workspace:FindFirstChild("HAC_World")
	if not world then
		world = Instance.new("Folder")
		world.Name = "HAC_World"
		world.Parent = workspace
	end
	-- MayorPlot: only a stale one from an older BuildWorld; the leaderboard plaza stands where it was
	for _, n in { "Street", "Shop", "Plaza", "MayorPlot" } do
		local old = world:FindFirstChild(n)
		if old then
			old:Destroy()
		end
	end
	local street = Instance.new("Folder")
	street.Name = "Street"
	street:SetAttribute("HAC_Blockout", true)
	local sub = {}
	for _, n in { "Road", "Lanes", "Median", "Sidewalks", "Crossings", "Arrows", "Props", "Santa", "Garden" } do
		local f = Instance.new("Folder")
		f.Name = n
		f.Parent = street
		sub[n] = f
	end
	local shop = Instance.new("Model")
	shop.Name = "Shop"
	shop:SetAttribute("HAC_Blockout", true)
	shop:SetAttribute("Open", true)
	local plaza = Instance.new("Model")
	plaza.Name = "Plaza"
	plaza:SetAttribute("HAC_Blockout", true)

	-- M15 PB (SG1): every word with a `style` goes through the one sign kit (src/shared/SignKit.luau): its style fixes
	-- board, colours, font and text height; the gui draws the board too, self-lit. A label without a style (the two
	-- counter nameplates, SK1's lines, still to move to the kit's "counter" style in SK1's package) keeps the old face.
	local function label(p: BasePart, lab)
		if lab.style then
			SignKit.apply(p, lab.face, lab.style, lab.text)
			return
		end
		local g = Instance.new("SurfaceGui")
		g.Name = "Label" .. lab.face.Name
		g.Face = lab.face
		g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
		g.PixelsPerStud = 50
		g.LightInfluence = 0
		g.MaxDistance = 400
		g.Parent = p
		local t = Instance.new("TextLabel")
		t.Name = "Text"
		t.Size = UDim2.fromScale(1, 1)
		t.BackgroundTransparency = 1
		t.Text = lab.text
		t.TextScaled = true
		t.Font = Enum.Font.FredokaOne
		t.TextColor3 = lab.color
		t.Parent = g
		local pad = Instance.new("UIPadding")
		pad.PaddingLeft = UDim.new(0.08, 0)
		pad.PaddingRight = UDim.new(0.08, 0)
		pad.PaddingTop = UDim.new(0.12, 0)
		pad.PaddingBottom = UDim.new(0.12, 0)
		pad.Parent = t
	end

	local made = 0
	for _, s in specs do
		if s.class == "Clone" then
			-- M15 PB ST2: a street_v1 piece (template checked above); its lantern gets the post's PointLight "Light"
			local m = (streetAssets :: Instance):FindFirstChild(s.template):Clone() :: Model
			m.Name = s.name
			m:PivotTo(s.pivot)
			m:SetAttribute("StreetPiece", s.template)
			for k, v in s.attrs or {} do
				m:SetAttribute(k, v)
			end
			if s.signUnit then
				SignKit.markUnit(m, s.signUnit) -- M15 PB ST3 (R15-55): one sign unit for the camera fade
			end
			if s.light then
				local node = m:FindFirstChild("stage1_lights")
				local lantern = node and node:FindFirstChildWhichIsA("BasePart")
				assert(lantern, s.template .. " has no stage1_lights part for its light")
				local l = Instance.new("PointLight")
				l.Name = "Light"
				l.Color = C.warm
				l.Brightness = s.light.brightness
				l.Range = s.light.range
				l.Shadows = false
				l.Parent = lantern
			end
			if s.signLight then
				-- a sign's own soft light (night only, like a lamp): an invisible Neon part in the piece's stage1_lights
				-- node, so the client registers it and switches its Light with the lamps
				local node = m:FindFirstChild("stage1_lights")
				if not node then
					node = Instance.new("Model")
					node.Name = "stage1_lights"
					node.Parent = m
				end
				for k, at in s.signLight.at do
					local sp = Instance.new("Part")
					sp.Name = "SignLight" .. k
					sp.Anchored, sp.CanCollide, sp.CanQuery, sp.CanTouch, sp.CastShadow = true, false, false, false, false
					sp.Transparency = 1
					sp.Material = Enum.Material.Neon
					sp.Size = Vector3.new(0.2, 0.2, 0.2)
					sp.CFrame = s.pivot * CFrame.new(at)
					sp.Color = C.warm
					sp:SetAttribute("Emissive", true)
					local l = Instance.new("PointLight")
					l.Name = "Light"
					l.Color = C.warm
					l.Brightness = s.signLight.brightness
					l.Range = s.signLight.range
					l.Shadows = false
					l.Parent = sp
					sp.Parent = node
				end
			end
			if s.group == "Plaza" then
				m.Parent = plaza
			else
				m.Parent = sub[s.folder]
			end
			made += 1
			if made % 80 == 0 then
				task.wait()
			end
			continue
		end
		local p: BasePart
		if s.class == "Wedge" then
			p = Instance.new("WedgePart")
		else
			local part = Instance.new("Part")
			if s.shape then
				part.Shape = s.shape -- set before Size so a Ball/Cylinder keeps the planned size
			end
			p = part
		end
		p.Name = s.name
		p.Anchored = true
		p.Material = s.material or Enum.Material.SmoothPlastic
		p.TopSurface = Enum.SurfaceType.Smooth
		p.BottomSurface = Enum.SurfaceType.Smooth
		p.Size = s.size
		p.CFrame = s.cframe
		p.Color = s.color
		if s.collide == false then
			p.CanCollide = false
			p.CanTouch = false
			p.CanQuery = s.query == true -- only settable after CanCollide = false
		end
		if s.shadow == false then
			p.CastShadow = false
		end
		if s.touch == false then
			p.CanTouch = false -- M15 PB SK2 fix round 2 (RD1 R7): a colliding part that nothing should touch (the guards)
		end
		if s.transparency then
			p.Transparency = s.transparency
		end
		if s.attrs then
			for k, v in s.attrs do
				p:SetAttribute(k, v)
			end
		end
		if s.signUnit then
			SignKit.markUnit(p, s.signUnit) -- M15 PB ST3 (R15-55): before the labels, so their own mark keeps this group
		end
		if s.labels then
			for _, lab in s.labels do
				label(p, lab)
			end
		end
		if s.group == "Shop" then
			p.Parent = shop
			if s.primary then
				shop.PrimaryPart = p
			end
		elseif s.group == "Plaza" then
			local holder: Model = plaza
			if s.sub then
				-- a board stand: its own Model inside the plaza
				local m = plaza:FindFirstChild(s.sub)
				if not m then
					m = Instance.new("Model")
					m.Name = s.sub
					m.Parent = plaza
				end
				if s.subAttrs then
					for k, v in s.subAttrs do
						m:SetAttribute(k, v)
					end
				end
				holder = m :: Model
			end
			p.Parent = holder
			if s.primary then
				holder.PrimaryPart = p
			end
		else
			p.Parent = sub[s.folder]
		end
		made += 1
		if made % 80 == 0 then
			task.wait()
		end
	end
	-- M13P2 B51: the booth (decor_v1 art) with "Garden Stall" on its SignFace; without the template only the stand
	local gTpl = hac and hac:FindFirstChild("Assets") and hac.Assets:FindFirstChild("GardenStall")
	gTpl = gTpl and gTpl:FindFirstChild("garden_stall")
	if gTpl and gTpl:IsA("Model") then
		local booth = gTpl:Clone()
		booth.Name = "GardenStall"
		booth:PivotTo(gardenCF)
		local face = booth:FindFirstChild("SignFace")
		if face and face:IsA("BasePart") then
			-- M15 PB (SG1 section 5): the mesh SignFace is 4 x 1.2, the word needs 11.2 x 2.6 at the kit's shop height: a kit
			-- board just in front of the face, centred on it in x.
			-- M15 PB SG2 (lead's item 7): MOUNTED ON the top bar, its lower edge 0.1 above the face's top (y 8.71 .. 11.31
			-- today), so the v3 gardener in the open in front (feet -265.0, 0, -25.9; straw hat top 7.12) does not hide
			-- it: over her hat a child's eye (3.5) at 10 studs sees from y 8.33 up, an adult's (5.9) from 7.53 (SG2 stills)
			local gb = SignKit.boardSize("shop", "Garden Stall")
			local raise = face.Size.Y / 2 + 0.1 + gb.Y / 2
			local board = Instance.new("Part")
			board.Name = "GardenSign"
			board.Anchored, board.CanCollide, board.CanQuery, board.CanTouch, board.CastShadow = true, false, false, false, false
			board.Material = Enum.Material.SmoothPlastic
			board.Size = Vector3.new(gb.X, gb.Y, 0.2)
			board.CFrame = face.CFrame * CFrame.new(0, raise, -(face.Size.Z / 2 + 0.1))
			board.Color = Color3.fromHex(SignKit.STYLES.shop.board)
			board.Parent = booth
			label(board, { face = Enum.NormalId.Front, style = "shop", text = "Garden Stall" })
			-- M15 PB SG2 fix round 1 (QS1 N1): the art's own blank face under the raised board read as an empty second
			-- sign: hidden (kept for its name and size; nothing else reads it)
			face.Transparency = 1
			-- fix round 2 (R15-54 2): hiding the face left the mesh's own framed board (decor_v1 dc_garden_stall: 4.4 x 1.3,
			-- sage frame, centred on the face) showing as an empty sign: a cover plate in the booth's beam wood (dc_timber
			-- #A8703F) slightly larger than that board, just in front of it, so it reads as a timber panel of the booth
			local cover = Instance.new("Part")
			cover.Name = "SignBoardCover"
			cover.Anchored, cover.CanCollide, cover.CanQuery, cover.CanTouch, cover.CastShadow = true, false, false, false, false
			cover.Material = Enum.Material.SmoothPlastic
			cover.Size = Vector3.new(4.5, 1.4, 0.1)
			cover.CFrame = face.CFrame * CFrame.new(0, 0, -(face.Size.Z / 2 + 0.06))
			cover.Color = Color3.fromHex("#A8703F")
			cover.Parent = booth
		end
		booth.Parent = sub.Garden
		made += 1
		-- M15 PB SK2 fix round 2 (R15-56): the booth's only collider (CollisionBox, 2.9 tall) is lower than a tall
		-- avatar's 3.06 step, so players walked onto its counter and over the booth. An invisible guard on the same
		-- footprint from its top to y 16 (PLAY: the 9.2-tall test avatar, jumping, stepped onto a top at 12; its feet reach
		-- about 8.4 in a jump and step up about 3.6 more, so 16 leaves a margin; the booth's art has no collider above it). Collide true, query true (Roblox), touch false, as the counter guards
		local cb = booth:FindFirstChild("CollisionBox")
		if cb and cb:IsA("BasePart") then
			local top = cb.Position.Y + cb.Size.Y / 2
			local h = 16 - top
			local g = Instance.new("Part")
			g.Name = "BoothGuard"
			g.Anchored, g.CanCollide, g.CanQuery, g.CanTouch, g.CastShadow = true, true, true, false, false
			g.Transparency = 1
			g.Size = Vector3.new(cb.Size.X, h, cb.Size.Z)
			g.CFrame = cb.CFrame * CFrame.new(0, cb.Size.Y / 2 + h / 2, 0)
			g:SetAttribute("Guard", true)
			g.Parent = sub.Garden
			made += 1
			-- M15 PB SK3 (QF1 S1): the gardener stands in the open in front of the booth (Vendors.luau: VendorStand_garden *
			-- CharacterPose.GARDEN_OPEN, the same spot for her v3 and v2 figure) and never collides, so players walked
			-- through her and stood between her back and the booth. As Santa's StandGuard: an invisible box at her feet,
			-- her torso wide (arms and can outside), from `front` before her feet back to BoothGuard's front face (the gap
			-- behind her closed by the same part), from her feet up to `top`
			local poseModule = shared and shared:FindFirstChild("CharacterPose")
			if poseModule then
				local GG = L.garden.guard
				local gvs = L.garden.vendor
				local feetCF = gardenCF * CFrame.new(gvs[1], gvs[2] + 0.1, gvs[3]) * (require(poseModule) :: any).GARDEN_OPEN
				local look = feetCF.LookVector
				local c, hs = g.CFrame, g.Size / 2
				local reach = math.abs(c.RightVector:Dot(look)) * hs.X + math.abs(c.UpVector:Dot(look)) * hs.Y + math.abs(c.LookVector:Dot(look)) * hs.Z
				local back = -((g.Position - feetCF.Position):Dot(look) + reach) -- feet to BoothGuard's near face, behind her
				-- round 2: her right (local +X) out to BoothGuard's end on that side
				local rv = feetCF.RightVector
				local rreach = math.abs(c.RightVector:Dot(rv)) * hs.X + math.abs(c.UpVector:Dot(rv)) * hs.Y + math.abs(c.LookVector:Dot(rv)) * hs.Z
				local right = (g.Position - feetCF.Position):Dot(rv) + rreach
				local sg = Instance.new("Part")
				sg.Name = "GardenerGuard"
				sg.Anchored, sg.CanCollide, sg.CanQuery, sg.CanTouch, sg.CastShadow = true, true, true, false, false
				sg.Transparency = 1
				sg.Size = Vector3.new(right + GG.left, GG.top, back + GG.front)
				sg.CFrame = feetCF * CFrame.new((right - GG.left) / 2, GG.top / 2, (back - GG.front) / 2)
				sg:SetAttribute("Guard", true)
				sg.Parent = sub.Garden
				made += 1
			else
				table.insert(warnings, "no ReplicatedStorage.HAC.Shared.CharacterPose: no GardenerGuard (sync src first)")
			end
		end
	else
		table.insert(warnings, "no Assets.GardenStall.garden_stall (run studio/ImportDecor.luau first): only the vendor stand")
	end
	shop.Parent = world
	plaza.Parent = world
	street.Parent = world
	result.parts = made
	return result
end
