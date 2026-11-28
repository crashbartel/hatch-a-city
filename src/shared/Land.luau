--!strict
-- Plot expansion ("land"), themes pass section 5 (docs/THEMES_PASS.md, docs/LAND_NOTES.md). Pure: no services.
-- Lives at ReplicatedStorage.HAC.Shared.Land. Everything is driven by Tuning.LAND, so sizes and prices can change
-- without code changes:
--   Tuning.LAND = { {price, bounds = {x0, x1, z0, z1}, camera = {landscape = {offset, target}, portrait = {...}}?}, ... }
--   level 1 = the free start area: it CONTAINS the START 8x8 (cells 0..7 x 0..7, the Floor; M14: level 1 is larger,
--   its ring outside the Floor is Land.startRing); every later level must CONTAIN the one before it.
-- Cells are plot-local integers (Grid); z = 7 is the porch-side row, negative z is away from the street.
--
-- Profile field: profile.land = {level = n}. A missing / garbage field reads as level 1 everywhere (old saves).
-- A saved level above the number of levels in Tuning reads as the top level, and is never written lower.
--
-- Bounds returned by this module are fresh tables with named fields {x0 =, x1 =, z0 =, z1 =} (Grid accepts both shapes).
--
-- API
--   Land.levels(T) -> {{level, price, bounds}}           validated copy of T.LAND (stops at the first bad entry)
--   Land.count(T) -> n                                    number of levels
--   Land.level(profile, T) -> n                           the profile's level, 1..count
--   Land.bounds(level, T) -> bounds                       (level clamped to 1..count)
--   Land.boundsFor(profile, T) -> bounds                  the profile's current bounds
--   Land.inBounds(x, z, level, T) -> boolean
--   Land.price(level, T) -> number?                       nil outside 2..count
--   Land.cells(level, T?) -> number                       cells inside that level's bounds
--   Land.gain(level, T?) -> number                        cells added by buying `level` (0 for level 1 / unknown)
--   Land.strips(level, T) -> {bounds}                     the rectangles `level` adds (level 1: its whole area)
--   Land.startRing(T) -> {bounds}                         level 1 minus the START 8x8 (M14: its own ground strips)
--   Land.maxBounds(T) -> bounds                           union of every level (world building)
--   Land.next(profile, T) -> {level, price, bounds, gain}?   nil when fully expanded
--   Land.canBuy(profile, level, T) -> (ok, err?)          err: "max_level" | "not_next_level" | "not_enough_coins"
--   Land.applyPurchase(profile, level, T) -> price        RAISES ("Land.applyPurchase refused: <err>") on anything
--                                                         canBuy refuses, before touching the profile; charges once,
--                                                         sets profile.land.level; never touches lifetimeCoins
--   Land.ensure(profile) -> land                          repairs profile.land in place ({level = 1} when missing)
--   Land.publicView(profile, T) -> {level, bounds, max, next = {level, price, gain}?}   for PublicState
--   Land.camera(level, T, portrait, fov?) -> {offset = {x, y, z}, target = {x, y, z}, fov}   Build / Plot view,
--                                                         plot-local; fov omitted = 70; Land.FOV = the mode's preferred
--   Land.focusCamera(level, T, portrait, cx, cz, fov?) -> same shape: frames a window of the owned land around cell
--                                                         (cx, cz) (Config camera.window cols x rows), follow-the-ghost
--   Land.studRect(bounds) -> x0, x1, z0, z1               plot-local studs at the active cell size
--   Computed Build view (free-build pass, worker 05; the tables above are the fallback; see the section near the end):
--   Land.placingBar(w, h, insets, scale) -> {x0, y0, x1, y1}, slots      the placing bar block, viewport px
--   Land.freeRects(view) -> {{x0, y0, x1, y1}}           safe area minus the bar, one per side of the bar
--   Land.fitInRect(studRect, free, w, h, fov, pitch) -> Camera?   closed-form fit of a ground rectangle
--   Land.fitView(view, bounds) -> result?                 whole-land fit (mode "fit")
--   Land.planView(view, bounds, gx, gz, currentWindow?) -> result?   "fit" or "follow" (window around the ghost)
--   Land.projectPoint(cam, w, h, px, pz) -> sx?, sy?      Land.cellPx(cam, w, h, x, z) -> px
--   Land.rectHitsQuad({x0, y0, x1, y1}, quad) -> boolean
-- `T` is the Tuning table; when omitted, ReplicatedStorage.HAC.Shared.Tuning (script.Parent.Tuning) is required.
-- Grid mode (docs/GRID_NOTES.md): bounds, prices and levels are cells and never change with Config.GRID_MODE; the stud
-- rectangles and the camera table do (one table per mode, all fitted by the same Python).

local Grid = require(script.Parent.Grid)

export type Bounds = { x0: number, x1: number, z0: number, z1: number }
export type Level = { level: number, price: number, bounds: Bounds, camera: any? }
export type Vec = { x: number, y: number, z: number }
export type Camera = { offset: Vec, target: Vec, fov: number }

local Land = {}

Land.ERRORS = { "max_level", "not_next_level", "not_enough_coins" }
Land.START = { x0 = 0, x1 = Grid.SIZE - 1, z0 = 0, z1 = Grid.SIZE - 1 } :: Bounds

local defaultTuning: any = nil
local function tuning(T: any?): any
	if T ~= nil then
		return T
	end
	if defaultTuning == nil then
		local ok, mod = pcall(function()
			return require((script.Parent :: any).Tuning)
		end)
		defaultTuning = if ok and type(mod) == "table" then mod else {}
	end
	return defaultTuning
end

local function isInt(v: any): boolean
	return type(v) == "number" and v == v and v == math.floor(v) and math.abs(v) < 1e9
end

local function finite(v: any): boolean
	return type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge
end

local function copyBounds(b: Bounds): Bounds
	return { x0 = b.x0, x1 = b.x1, z0 = b.z0, z1 = b.z1 }
end

local function contains(outer: Bounds, inner: Bounds): boolean
	return outer.x0 <= inner.x0 and outer.x1 >= inner.x1 and outer.z0 <= inner.z0 and outer.z1 >= inner.z1
end

local function area(b: Bounds): number
	return (b.x1 - b.x0 + 1) * (b.z1 - b.z0 + 1)
end

-- levels ------------------------------------------------------------------------------------------------------------
-- Validated copy of T.LAND. An entry is accepted when its bounds are integer cell ranges, its price is a finite
-- integer >= 0 and its area contains the previous level (level 1: contains the start 8x8, so saved cells stay valid)
-- and is strictly larger (every purchase adds cells). The list stops at the first entry that fails. With no usable
-- T.LAND the only level is the start 8x8.
function Land.levels(T: any?): { Level }
	local src = tuning(T).LAND
	local out: { Level } = {}
	if type(src) == "table" then
		for i, e in ipairs(src) do
			if type(e) ~= "table" then
				break
			end
			local x0, x1, z0, z1 = Grid.unpackBounds(e.bounds)
			local price = if i == 1 then (if e.price == nil then 0 else e.price) else e.price
			if x0 == nil or not (isInt(price) and price >= 0) then
				break
			end
			local b: Bounds = { x0 = x0 :: number, x1 = x1 :: number, z0 = z0 :: number, z1 = z1 :: number }
			local prev = if i == 1 then Land.START else out[i - 1].bounds
			if not contains(b, prev) or (i > 1 and area(b) <= area(prev)) then
				break
			end
			table.insert(out, { level = i, price = price, bounds = b, camera = e.camera })
		end
	end
	if #out == 0 then
		table.insert(out, { level = 1, price = 0, bounds = copyBounds(Land.START) })
	end
	return out
end

function Land.count(T: any?): number
	return #Land.levels(T)
end

local function clampLevel(level: any, n: number): number
	if not isInt(level) or level < 1 then
		return 1
	end
	return math.min(level, n)
end

-- The profile's land level, 1..count. Tolerant of a missing / garbage profile.land.
function Land.level(profile: any, T: any?): number
	local land = if type(profile) == "table" then profile.land else nil
	local lv = if type(land) == "table" then land.level else nil
	return clampLevel(lv, Land.count(T))
end

function Land.bounds(level: number, T: any?): Bounds
	local levels = Land.levels(T)
	return copyBounds(levels[clampLevel(level, #levels)].bounds)
end

function Land.boundsFor(profile: any, T: any?): Bounds
	return Land.bounds(Land.level(profile, T), T)
end

function Land.inBounds(x: number, z: number, level: number, T: any?): boolean
	return Grid.inBoundsFor(x, z, Land.bounds(level, T))
end

-- Price of buying `level` (nil for level 1, which is free and owned from the start, and for unknown levels).
function Land.price(level: number, T: any?): number?
	local levels = Land.levels(T)
	if not isInt(level) or level < 2 or level > #levels then
		return nil
	end
	return levels[level].price
end

function Land.cells(level: number, T: any?): number
	return area(Land.bounds(level, T))
end

-- Cells added by buying `level`. 0 for level 1 (owned from the start) and for levels outside 2..count.
function Land.gain(level: number, T: any?): number
	local levels = Land.levels(T)
	if not isInt(level) or level < 2 or level > #levels then
		return 0
	end
	return area(levels[level].bounds) - area(levels[level - 1].bounds)
end

-- The rectangles `level` adds to the level before it (level 1: its whole area). Levels contain each other, so the
-- difference is at most four bands: behind (z below), in front (z above, full new width), then the left and right
-- columns over the old z range. Empty for unknown levels.
local function bands(n: Bounds, o: Bounds): { Bounds }
	local out: { Bounds } = {}
	if n.z0 < o.z0 then
		table.insert(out, { x0 = n.x0, x1 = n.x1, z0 = n.z0, z1 = o.z0 - 1 })
	end
	if n.z1 > o.z1 then
		table.insert(out, { x0 = n.x0, x1 = n.x1, z0 = o.z1 + 1, z1 = n.z1 })
	end
	if n.x0 < o.x0 then
		table.insert(out, { x0 = n.x0, x1 = o.x0 - 1, z0 = o.z0, z1 = o.z1 })
	end
	if n.x1 > o.x1 then
		table.insert(out, { x0 = o.x1 + 1, x1 = n.x1, z0 = o.z0, z1 = o.z1 })
	end
	return out
end

function Land.strips(level: number, T: any?): { Bounds }
	local levels = Land.levels(T)
	if not isInt(level) or level < 1 or level > #levels then
		return {}
	end
	if level == 1 then
		return { copyBounds(levels[1].bounds) }
	end
	return bands(levels[level].bounds, levels[level - 1].bounds)
end

-- M14 P1: the part of level 1 outside the START 8x8 (the Floor), as at most four bands (empty when level 1 IS the
-- start). BuildWorld lays these as the always-open `Level1` ground; the Floor stays the 8x8 on the same centre, so
-- every saved cell keeps its world position.
function Land.startRing(T: any?): { Bounds }
	return bands(Land.levels(T)[1].bounds, Land.START)
end

-- Union of every level's bounds (the area BuildWorld lays ground on).
function Land.maxBounds(T: any?): Bounds
	local levels = Land.levels(T)
	local u = copyBounds(levels[1].bounds)
	for _, l in levels do
		u.x0 = math.min(u.x0, l.bounds.x0)
		u.x1 = math.max(u.x1, l.bounds.x1)
		u.z0 = math.min(u.z0, l.bounds.z0)
		u.z1 = math.max(u.z1, l.bounds.z1)
	end
	return u
end

-- purchase ----------------------------------------------------------------------------------------------------------
local function readCoins(profile: any): number
	local c = if type(profile) == "table" then profile.coins else nil
	return if finite(c) and c > 0 then c else 0
end

-- The next purchasable level, or nil when the profile owns every level.
function Land.next(profile: any, T: any?): { level: number, price: number, bounds: Bounds, gain: number }?
	local levels = Land.levels(T)
	local cur = Land.level(profile, T)
	if cur >= #levels then
		return nil
	end
	local l = levels[cur + 1]
	return { level = l.level, price = l.price, bounds = copyBounds(l.bounds), gain = Land.gain(l.level, T) }
end

-- error priority: max_level, not_next_level, not_enough_coins. Returns (err?, price?, coins?).
local function evaluate(profile: any, level: any, T: any?): (string?, number?, number?)
	local levels = Land.levels(T)
	local cur = Land.level(profile, T)
	if cur >= #levels then
		return "max_level", nil, nil
	end
	if not isInt(level) or level ~= cur + 1 then
		return "not_next_level", nil, nil
	end
	local price = levels[level].price
	local coins = readCoins(profile)
	if coins < price then
		return "not_enough_coins", nil, nil
	end
	return nil, price, coins
end

function Land.canBuy(profile: any, level: any, T: any?): (boolean, string?)
	local err = evaluate(profile, level, T)
	if err then
		return false, err
	end
	return true, nil
end

-- Charges `level`'s price once and records the level. Raises before touching anything when canBuy would refuse, so a
-- buggy caller can never get free land or negative coins (Rules checks canBuy + the client's price first).
function Land.applyPurchase(profile: any, level: any, T: any?): number
	local err, price, coins = evaluate(profile, level, T)
	if err then
		error("Land.applyPurchase refused: " .. err, 2)
	end
	-- commit (nothing below can fail)
	local land = profile.land
	if type(land) ~= "table" then
		land = {}
		profile.land = land
	end
	land.level = level
	profile.coins = (coins :: number) - (price :: number)
	return price :: number
end

-- Repairs profile.land in place for migration: a missing / non-table field becomes {level = 1}; a level that is not an
-- integer >= 1 becomes 1. A valid level is left alone, even above the current number of levels (never lowered).
function Land.ensure(profile: any): any
	if type(profile.land) ~= "table" then
		profile.land = { level = 1 }
	elseif not (isInt(profile.land.level) and profile.land.level >= 1) then
		profile.land.level = 1
	end
	return profile.land
end

-- PublicState shape: land = {level, bounds, max, next = {level, price, gain}?}
function Land.publicView(profile: any, T: any?): any
	local nx = Land.next(profile, T)
	return {
		level = Land.level(profile, T),
		bounds = Land.boundsFor(profile, T),
		max = Land.count(T),
		next = if nx then { level = nx.level, price = nx.price, gain = nx.gain } else nil,
	}
end


-- camera (Build view / Plot view) -----------------------------------------------------------------------------------
-- Plot-local offsets (studs, plot centre = origin, +Z = entrance / street side). Placement puts the camera at
-- origin:PointToWorldSpace(offset) looking at origin:PointToWorldSpace(target), so every plot rotation gets the same
-- view, and sets Camera.FieldOfView = c.fov while the view is open (restoring it after).
-- One table per grid mode AND FieldOfView: Land.camera(level, T, portrait) (no fov) returns the FieldOfView 70 camera,
-- exactly what an old caller that never touches FieldOfView needs; Land.camera(level, T, portrait, Land.FOV) returns the
-- mode's preferred narrower view (A / B: 55, more even cell sizes, docs/GRID_NOTES.md section 3).
-- Fitted in Python (docs/GRID_NOTES.md appendix; LEGACY = docs/LAND_NOTES.md section 2) so the whole unlocked area lies
-- inside the safe screen box (HUD strips excluded) of an 844 x 390 (landscape) and a 390 x 844 (portrait) view. A camera
-- fitted for a narrower FieldOfView still frames the area at 70 (only smaller).
-- Lookup order: T.LAND[level].camera[landscape|portrait] -> the mode's table for that fov by exact bounds -> fitCamera.
-- Free-build pass: these tables and the fixed safe boxes are now the FALLBACK. Placement frames the Build view with
-- Land.planView (computed from the real viewport, safe insets and placing bar; section at the end of this file).
type CamTable = { [string]: { landscape: { number }, portrait: { number } } }
local CAMERA_TABLES: { [string]: { [number]: CamTable } } = {
	-- key "x0,x1,z0,z1" = { offset x, y, z, target x, y, z }
	LEGACY = {
		[70] = { -- shipped (themes pass)
			["0,7,0,7"] = { landscape = { 0, 46, 40, 0, 0, 4 }, portrait = { 0, 90, 86, 0, 0, 19 } },
			["0,7,-2,7"] = { landscape = { 0, 54, 41, 0, 0, -2 }, portrait = { 0, 94, 81, 0, 0, 12 } },
			["0,7,-4,7"] = { landscape = { 0, 65, 43, 0, 0, -8 }, portrait = { 0, 98, 75, 0, 0, 2 } },
			["-1,8,-4,7"] = { landscape = { 0, 65, 43, 0, 0, -8 }, portrait = { 0, 119, 91, 0, 0, 3 } },
			["-1,8,-7,7"] = { landscape = { 0, 81, 46, 0, 0, -18 }, portrait = { 0, 125, 82, 0, 0, -10 } },
		},
	},
	A = { -- 8-stud cells, pitch 56. M14 P1: re-fitted for the new land ladder (Tuning.LAND) with the same loop
		-- (Land.fitCamera, 844 x 390 / 390 x 844 safe boxes); the M13 entries were keyed by the old bounds and are gone
		[70] = {
			["-1,8,-2,7"] = { landscape = { 0, 61, 38, 0, 0, -4 }, portrait = { 0, 118, 90, 0, 0, 11 } },
			["-2,9,-4,7"] = { landscape = { 0, 73, 39, 0, 0, -11 }, portrait = { 0, 143, 100, 0, 0, 4 } },
			["-2,9,-8,7"] = { landscape = { 0, 97, 41, 0, 0, -25 }, portrait = { 0, 151, 88, 0, 0, -14 } },
			["-3,10,-10,7"] = { landscape = { 0, 109, 42, 0, 0, -32 }, portrait = { 0, 176, 98, 0, 0, -21 } },
			["-4,11,-12,7"] = { landscape = { 0, 121, 43, 0, 0, -39 }, portrait = { 0, 201, 107, 0, 0, -29 } },
		},
		[55] = {
			["-1,8,-2,7"] = { landscape = { 0, 83, 49, 0, 0, -7 }, portrait = { 0, 155, 116, 0, 0, 11 } },
			["-2,9,-4,7"] = { landscape = { 0, 99, 54, 0, 0, -14 }, portrait = { 0, 188, 130, 0, 0, 3 } },
			["-2,9,-8,7"] = { landscape = { 0, 132, 59, 0, 0, -30 }, portrait = { 0, 195, 119, 0, 0, -12 } },
			["-3,10,-10,7"] = { landscape = { 0, 148, 64, 0, 0, -37 }, portrait = { 0, 228, 133, 0, 0, -21 } },
			["-4,11,-12,7"] = { landscape = { 0, 165, 67, 0, 0, -45 }, portrait = { 0, 261, 147, 0, 0, -30 } },
		},
	},
	B = { -- 6-stud cells, pitch 56 (same screen sizes as A: the whole picture is 0.75 x)
		[70] = {
			["0,7,0,7"] = { landscape = { 0, 36, 28, 0, 0, 3 }, portrait = { 0, 67, 65, 0, 0, 20 } }, -- 23-50; 28-41
			["0,7,-2,7"] = { landscape = { 0, 46, 28, 0, 0, -3 }, portrait = { 0, 70, 60, 0, 0, 14 } }, -- 18-41; 26-42
			["0,7,-4,7"] = { landscape = { 0, 55, 29, 0, 0, -8 }, portrait = { 0, 73, 56, 0, 0, 7 } }, -- 15-34; 24-43
			["-1,8,-4,7"] = { landscape = { 0, 55, 29, 0, 0, -8 }, portrait = { 0, 89, 67, 0, 0, 7 } }, -- 15-34; 21-34
			["-1,8,-7,7"] = { landscape = { 0, 68, 30, 0, 0, -16 }, portrait = { 0, 93, 61, 0, 0, -2 } }, -- 12-28; 20-35
		},
		[55] = {
			["0,7,0,7"] = { landscape = { 0, 50, 35, 0, 0, 1 }, portrait = { 0, 90, 79, 0, 0, 19 } }, -- 25-45; 31-41
			["0,7,-2,7"] = { landscape = { 0, 62, 37, 0, 0, -5 }, portrait = { 0, 92, 76, 0, 0, 14 } }, -- 20-37; 29-42
			["0,7,-4,7"] = { landscape = { 0, 75, 39, 0, 0, -11 }, portrait = { 0, 95, 72, 0, 0, 8 } }, -- 17-31; 27-42
			["-1,8,-4,7"] = { landscape = { 0, 75, 39, 0, 0, -11 }, portrait = { 0, 117, 86, 0, 0, 7 } }, -- 17-31; 24-34
			["-1,8,-7,7"] = { landscape = { 0, 94, 43, 0, 0, -20 }, portrait = { 0, 121, 80, 0, 0, -2 } }, -- 13-25; 22-35
		},
	},
}
Land.CAMERA_TABLES = CAMERA_TABLES
local MODE_TABLES: { [number]: CamTable } = CAMERA_TABLES[Grid.MODE] or {}
Land.CAMERA_DEFAULTS = MODE_TABLES[70] or {} -- the active mode's FieldOfView 70 table (what Land.camera returns without fov)

-- The fit's view model (mirrors the Python in docs/GRID_NOTES.md): pitch from the mode (Config GRID_MODES[mode].camera),
-- vertical FieldOfView (70 unless asked), safe box {left, right, top, bottom} in px.
local CAM: any = Grid.CAMERA
local VIEWS = {
	landscape = { w = 844, h = 390, safe = { 24, 820, 90, 350 }, pitch = math.rad(CAM.pitchLandscape), fov = 70 },
	portrait = { w = 390, h = 844, safe = { 10, 380, 150, 700 }, pitch = math.rad(CAM.pitchPortrait), fov = 70 },
}
Land.VIEWS = VIEWS
Land.FOV = CAM.fov -- the mode's preferred Build view FieldOfView (pass it to Land.camera / focusCamera, then apply c.fov)
local CELL = Grid.CELL_STUDS
local HALF = Grid.HALF

-- Plot-local stud rectangle of cell bounds: x from x0 * CELL - HALF to (x1 + 1) * CELL - HALF (same for z).
function Land.studRect(b: Bounds): (number, number, number, number)
	return b.x0 * CELL - HALF, (b.x1 + 1) * CELL - HALF, b.z0 * CELL - HALF, (b.z1 + 1) * CELL - HALF
end

-- screen px of plot-local point (px, 0, pz) seen from cam looking at tgt; nil when behind / too close.
-- view.fov (vertical degrees) defaults to 70.
local function project(cx: number, cy: number, cz: number, tx: number, ty: number, tz: number, px: number, pz: number, view: any): (number?, number?)
	local fx, fy, fz = tx - cx, ty - cy, tz - cz
	local fl = math.sqrt(fx * fx + fy * fy + fz * fz)
	if fl < 1e-6 then
		return nil, nil
	end
	fx, fy, fz = fx / fl, fy / fl, fz / fl
	local rx, rz = -fz, fx -- right = forward x up (up = +Y), y = 0
	local rl = math.sqrt(rx * rx + rz * rz)
	if rl < 1e-6 then
		return nil, nil
	end
	rx, rz = rx / rl, rz / rl
	local ux, uy, uz = -rz * fy, rz * fx - rx * fz, rx * fy -- up = right x forward (right y = 0)
	local dx, dy, dz = px - cx, 0 - cy, pz - cz
	local depth = dx * fx + dy * fy + dz * fz
	if depth <= 1 then
		return nil, nil
	end
	local xr = dx * rx + dz * rz
	local yu = dx * ux + dy * uy + dz * uz
	local aspect = view.w / view.h
	local tanHalf = math.tan(math.rad((view.fov or 70) / 2))
	return view.w / 2 * (1 + xr / depth / (tanHalf * aspect)), view.h / 2 * (1 - yu / depth / tanHalf)
end
Land._project = project -- exposed for LandSpec

local function fits(cam: { number }, tgt: { number }, rect: { number }, view: any): boolean
	local s = view.safe
	for _, px in { rect[1], rect[2] } do
		for _, pz in { rect[3], rect[4] } do
			local sx, sy = project(cam[1], cam[2], cam[3], tgt[1], tgt[2], tgt[3], px, pz, view)
			if sx == nil or sy == nil or sx < s[1] or sx > s[2] or sy < s[3] or sy > s[4] then
				return false
			end
		end
	end
	return true
end
Land._fits = fits -- exposed for LandSpec

local function round(v: number): number
	return if v >= 0 then math.floor(v + 0.5) else -math.floor(-v + 0.5)
end

-- Smallest camera distance (the mode's pitch, look-at point slid along z by -20..20 studs around the rectangle's
-- centre) that keeps the four ground corners of the stud rectangle inside the view's safe box. Integer offsets, like
-- the tables. Same loop as the Python (docs/GRID_NOTES.md appendix), so it reproduces the tables.
local fitCache: { [string]: Camera } = {}
local function fitRect(x0: number, x1: number, z0: number, z1: number, portrait: boolean, fov: number): Camera
	local key = `{x0},{x1},{z0},{z1},{portrait},{fov}`
	local cached = fitCache[key]
	if cached then
		return cached
	end
	local view = table.clone(if portrait then VIEWS.portrait else VIEWS.landscape)
	view.fov = fov
	local rect = { x0, x1, z0, z1 }
	local cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
	local sp, cp = math.sin(view.pitch), math.cos(view.pitch)
	local best: Camera? = nil
	local bestDist = math.huge
	for shift2 = -40, 40 do
		local tz = cz + shift2 / 2
		local tgt = { round(cx), 0, round(tz) }
		for dist = 10, 399 do
			if dist >= bestDist then
				break
			end
			local cam = { round(cx), round(dist * sp), round(tz + dist * cp) }
			if fits(cam, tgt, rect, view) then
				bestDist = dist
				best = { offset = { x = cam[1], y = cam[2], z = cam[3] }, target = { x = tgt[1], y = tgt[2], z = tgt[3] }, fov = view.fov }
				break
			end
		end
	end
	local result: Camera = best or {
		-- nothing fits (absurd bounds): far and high over the entrance side, looking at the centre
		offset = { x = round(cx), y = round(400 * sp), z = round(cz + 400 * cp) },
		target = { x = round(cx), y = 0, z = round(cz) },
		fov = view.fov,
	}
	fitCache[key] = result
	return result
end

-- fov: vertical FieldOfView to fit for (default 70)
function Land.fitCamera(b: Bounds, portrait: boolean, fov: number?): Camera
	local x0, x1, z0, z1 = Land.studRect(b)
	return fitRect(x0, x1, z0, z1, portrait, if finite(fov) and (fov :: number) > 1 and (fov :: number) < 120 then fov :: number else 70)
end

local function fromList(l: any, fov: number): Camera?
	if type(l) ~= "table" then
		return nil
	end
	-- {offset = {x, y, z}, target = {x, y, z}, fov?} (arrays) or a flat list of six numbers (+ optional 7th = fov)
	if type(l.offset) == "table" and type(l.target) == "table" then
		local o, t = l.offset, l.target
		if finite(o[1]) and finite(o[2]) and finite(o[3]) and finite(t[1]) and finite(t[2]) and finite(t[3]) then
			return { offset = { x = o[1], y = o[2], z = o[3] }, target = { x = t[1], y = t[2], z = t[3] }, fov = if finite(l.fov) then l.fov else fov }
		end
		return nil
	end
	for i = 1, 6 do
		if not finite(l[i]) then
			return nil
		end
	end
	return { offset = { x = l[1], y = l[2], z = l[3] }, target = { x = l[4], y = l[5], z = l[6] }, fov = if finite(l[7]) then l[7] else fov }
end

-- Build view / Plot view camera for a land level: plot-local offset, look-at target and the FieldOfView to set.
-- `fov` (optional): the FieldOfView the caller will apply; omitted = 70 (callers that never touch FieldOfView).
-- Worker 9 (Placement): local c = Land.camera(level, Tuning, portrait, Land.FOV); cam.FieldOfView = c.fov.
function Land.camera(level: number, T: any?, portrait: boolean, fov: number?): Camera
	local want = if finite(fov) and (fov :: number) > 1 and (fov :: number) < 120 then fov :: number else 70
	local levels = Land.levels(T)
	local l = levels[clampLevel(level, #levels)]
	local which = if portrait then "portrait" else "landscape"
	local fromTuning = if type(l.camera) == "table" then fromList(l.camera[which], want) else nil
	if fromTuning then
		return fromTuning
	end
	local b = l.bounds
	local tbl = MODE_TABLES[want]
	local d = if tbl then tbl[`{b.x0},{b.x1},{b.z0},{b.z1}`] else nil
	local fromDefaults = if d then fromList(d[which], want) else nil
	if fromDefaults then
		return fromDefaults
	end
	return Land.fitCamera(b, portrait, want)
end

-- The cell window Land.focusCamera frames at `level` around cell (cx, cz): at most cols x rows (Config camera.window),
-- inside the level's bounds, containing the focus cell, centred on it where the bounds allow. Bounds shape.
function Land.focusWindow(level: number, T: any?, portrait: boolean, cx: number, cz: number): Bounds
	local b = Land.bounds(level, T)
	local win = CAM.window and CAM.window[if portrait then "portrait" else "landscape"]
	local cols = if win then win[1] else b.x1 - b.x0 + 1
	local rows = if win then win[2] else b.z1 - b.z0 + 1
	local function span(lo: number, hi: number, n: number, c: number): (number, number)
		if hi - lo + 1 <= n then
			return lo, hi
		end
		local c2 = math.clamp(if isInt(c) then c else math.floor((lo + hi) / 2), lo, hi)
		local a = math.clamp(c2 - math.floor((n - 1) / 2), lo, hi - n + 1)
		return a, a + n - 1
	end
	local x0, x1 = span(b.x0, b.x1, cols, cx)
	local z0, z1 = span(b.z0, b.z1, rows, cz)
	return { x0 = x0, x1 = x1, z0 = z0, z1 = z1 }
end

-- Build view that frames only a window of the owned land around the focus cell (bigger cells on screen at high
-- levels; docs/GRID_NOTES.md section 3). Same shape and `fov` rule as Land.camera. When the window is the whole level,
-- the level's table camera is returned, so callers can always use this one.
function Land.focusCamera(level: number, T: any?, portrait: boolean, cx: number, cz: number, fov: number?): Camera
	local b = Land.bounds(level, T)
	local w = Land.focusWindow(level, T, portrait, cx, cz)
	if w.x0 == b.x0 and w.x1 == b.x1 and w.z0 == b.z0 and w.z1 == b.z1 then
		return Land.camera(level, T, portrait, fov)
	end
	return Land.fitCamera(w, portrait, fov)
end

-- computed Build view fit (free-build pass, worker 05; docs/PLACEMENT_NOTES.md section 13) ------------------------------
-- The tables above were fitted into fixed "safe boxes" (VIEWS) that assumed one HUD layout on one 844 x 390 / 390 x 844
-- screen. While a ghost is out the HUD now collapses to the placing bar only, so the view is fitted to the screen that
-- is REALLY free: the viewport minus the safe insets (notch, Roblox top bar, home indicator; + PAD) minus the placing
-- bar's rectangle (+ MARGIN). The tables stay as the fallback (no viewport / bar known, or Land.planView missing).
--
-- Fit (Land.fitInRect): the camera never yaws (it looks toward -Z, the street side behind it) and its pitch is fixed per
-- try, so "corner i lies inside edge e of the free rectangle" is LINEAR in the camera position written in the camera's
-- own basis C = a * right + b * up + c * forward. The closest camera (largest c) is the minimum of the pairwise bounds;
-- a and b are then centred in their feasible ranges (the land sits in the middle of the free rectangle). Exact, no
-- search. Land.fitView tries every free rectangle around the bar (above / below / left / right) and the mode's pitch,
-- then steeper pitches (+PITCH_STEP up to MAX_PITCH) until the far row's cells reach MIN_CELL_PX. When even the steepest
-- whole-land view stays below that (big land on a small phone), Land.planView switches to FOLLOW: the largest window of
-- cells that reaches MIN_CELL_PX, framed around the ghost and re-centred only when the ghost reaches the window's edge.
--   view = { w, h (viewport px), insets = {left, top, right, bottom} (px, viewport edge -> safe area),
--            bar = {x0, y0, x1, y1}? (viewport px), fov (vertical degrees), pitch? (degrees; default the mode's) }
--   result = { mode = "fit" | "follow", offset, target, fov, pitch, cellPx (smallest framed cell, px),
--              free = {x0, y0, x1, y1}, bounds (the framed cells), window (follow only) }
-- Offsets / targets are plot-local studs (same shape as Land.camera), so Placement applies them the same way.
Land.VIEW_FIT = { MIN_CELL_PX = 34, PAD = 8, MARGIN = 8, MAX_PITCH = 64, PITCH_STEP = 4, NEAR = 4, MIN_WINDOW = 3 }
-- The placing bar block (Placement's ConfirmBar), design px at phone scale 1, drawn x UI.scale(): row 1 Cancel / Store,
-- row 2 Snap-Free / Rotate, row 3 Place; bottom-right of the safe area in EVERY shape (right thumb on Rotate, Snap / Free
-- and Place). Placing and moving use the same block, so starting a Move never re-frames the camera.
-- QA 22 bug 13 (lead ruling): every control is a worded button (word inside, no caption under it): 88 x 55 gems,
-- Place spans the block's width.
Land.BAR_BLOCK = { gemW = 88, gemH = 55, placeW = 188, placeH = 59, gap = 12, rowGap = 8, edge = 8 }

local function numOr(v: any, d: number): number
	return if finite(v) then v else d
end

-- Placing bar rectangle (viewport px) for a viewport w x h with safe insets {left, top, right, bottom} and the HUD
-- scale; slots = design-px offsets of each control inside the block (+ w, h of the block).
function Land.placingBar(w: number, h: number, insets: { number }?, scale: number?): ({ number }, any)
	local B = Land.BAR_BLOCK
	local ins = insets or {}
	local s = if finite(scale) and (scale :: number) > 0 then scale :: number else 1
	local bw = math.max(2 * B.gemW + B.gap, B.placeW)
	local bh = 2 * B.gemH + 2 * B.rowGap + B.placeH
	local x1 = w - numOr(ins[3], 0) - B.edge
	local y1 = h - numOr(ins[4], 0) - B.edge
	local col2 = bw - B.gemW
	local row2 = B.gemH + B.rowGap
	local slots = {
		cancel = { x = 0, y = 0 }, store = { x = col2, y = 0 },
		mode = { x = 0, y = row2 }, rotate = { x = col2, y = row2 },
		place = { x = 0, y = 2 * row2 },
		w = bw, h = bh,
	}
	return { x1 - bw * s, y1 - bh * s, x1, y1 }, slots
end

-- The free rectangles a view can use: the safe area (minus PAD) cut on each side of the bar (+ MARGIN). Each one is
-- disjoint from the bar, so a land quad inside one of them never sits under a control.
function Land.freeRects(view: any): { { number } }
	local F = Land.VIEW_FIT
	local ins = view.insets or {}
	local s = { numOr(ins[1], 0) + F.PAD, numOr(ins[2], 0) + F.PAD, view.w - numOr(ins[3], 0) - F.PAD, view.h - numOr(ins[4], 0) - F.PAD }
	local out: { { number } } = {}
	local function add(r: { number })
		if r[3] - r[1] > 40 and r[4] - r[2] > 40 then
			table.insert(out, r)
		end
	end
	local bar = view.bar
	if type(bar) ~= "table" then
		add(s)
		return out
	end
	local m = F.MARGIN
	add({ s[1], s[2], s[3], math.min(s[4], bar[2] - m) }) -- above
	add({ s[1], math.max(s[2], bar[4] + m), s[3], s[4] }) -- below
	add({ s[1], s[2], math.min(s[3], bar[1] - m), s[4] }) -- left
	add({ math.max(s[1], bar[3] + m), s[2], s[3], s[4] }) -- right
	return out
end

-- Closed-form fit of stud rectangle {x0, x1, z0, z1} (ground, y = 0) into screen rectangle `free` (viewport px) of a
-- w x h viewport at FieldOfView `fov` and pitch `pitchDeg`. nil when it cannot fit (degenerate rectangle).
function Land.fitInRect(rect: { number }, free: { number }, w: number, h: number, fov: number, pitchDeg: number): Camera?
	local p = math.rad(pitchDeg)
	local fy, fz = -math.sin(p), -math.cos(p) -- forward (0, fy, fz)
	local uy, uz = math.cos(p), -math.sin(p) -- up (0, uy, uz); right = (1, 0, 0)
	local t = math.tan(math.rad(fov / 2))
	local asp = w / h
	local kx0, kx1 = (2 * free[1] / w - 1) * t * asp, (2 * free[3] / w - 1) * t * asp
	local kyl, kyh = (1 - 2 * free[4] / h) * t, (1 - 2 * free[2] / h) * t
	if not (kx1 > kx0 and kyh > kyl) then
		return nil
	end
	local R, U, D = {}, {}, {}
	for _, px in { rect[1], rect[2] } do
		for _, pz in { rect[3], rect[4] } do
			table.insert(R, px) -- P . right
			table.insert(U, pz * uz) -- P . up (P.y = 0)
			table.insert(D, pz * fz) -- P . forward
		end
	end
	local c = math.huge
	for i = 1, 4 do
		c = math.min(c, D[i] - Land.VIEW_FIT.NEAR)
		for j = 1, 4 do
			c = math.min(c, (R[j] - R[i] - kx0 * D[j] + kx1 * D[i]) / (kx1 - kx0))
			c = math.min(c, (U[j] - U[i] - kyl * D[j] + kyh * D[i]) / (kyh - kyl))
		end
	end
	local alo, ahi, blo, bhi = -math.huge, math.huge, -math.huge, math.huge
	for i = 1, 4 do
		local d = D[i] - c
		alo = math.max(alo, R[i] - kx1 * d)
		ahi = math.min(ahi, R[i] - kx0 * d)
		blo = math.max(blo, U[i] - kyh * d)
		bhi = math.min(bhi, U[i] - kyl * d)
	end
	local a, b = (alo + ahi) / 2, (blo + bhi) / 2
	local cx, cy, cz = a, b * uy + c * fy, b * uz + c * fz
	if not (finite(cx) and finite(cy) and finite(cz) and cy > 1) then
		return nil
	end
	local s = -cy / fy
	return { offset = { x = cx, y = cy, z = cz }, target = { x = cx, y = 0, z = cz + fz * s }, fov = fov }
end

-- viewport px of plot-local ground point (px, pz) under camera `cam` in a w x h viewport (nil behind the camera)
function Land.projectPoint(cam: Camera, w: number, h: number, px: number, pz: number): (number?, number?)
	local o, tg = cam.offset, cam.target
	return project(o.x, o.y, o.z, tg.x, tg.y, tg.z, px, pz, { w = w, h = h, fov = cam.fov })
end

-- on-screen size (px, sqrt(w * h)) of a cell of row z (cells) at column x. A row lies at one depth (no yaw), so the
-- far row (bounds.z0) holds the smallest cells of a view. 0 when a corner is behind the camera.
function Land.cellPx(cam: Camera, w: number, h: number, x: number, z: number): number
	local x0, z0 = x * CELL - HALF, z * CELL - HALF
	local sx, sy = {}, {}
	for _, xx in { x0, x0 + CELL } do
		for _, zz in { z0, z0 + CELL } do
			local a, b = Land.projectPoint(cam, w, h, xx, zz)
			if a == nil or b == nil then
				return 0
			end
			table.insert(sx, a)
			table.insert(sy, b)
		end
	end
	local cw = math.min(math.abs(sx[3] - sx[1]), math.abs(sx[4] - sx[2]))
	local ch = math.min(math.abs(sy[2] - sy[1]), math.abs(sy[4] - sy[3]))
	return math.sqrt(cw * ch)
end

local function basePitch(view: any): number
	if finite(view.pitch) then
		return view.pitch
	end
	return if view.h > view.w then CAM.pitchPortrait else CAM.pitchLandscape
end

local function viewKey(view: any): string
	local ins, bar = view.insets or {}, view.bar
	local function r(v: any): string
		return if finite(v) then string.format("%.1f", v) else "-"
	end
	return table.concat({ r(view.w), r(view.h), r(ins[1]), r(ins[2]), r(ins[3]), r(ins[4]),
		if type(bar) == "table" then `{r(bar[1])},{r(bar[2])},{r(bar[3])},{r(bar[4])}` else "nobar", r(view.fov), r(basePitch(view)) }, "|")
end

local planCache: { [string]: any } = {}
local planCacheN = 0
local function cached(key: string, make: () -> any): any
	local v = planCache[key]
	if v == nil then
		if planCacheN > 512 then
			table.clear(planCache)
			planCacheN = 0
		end
		v = make()
		planCache[key] = if v == nil then false else v
		planCacheN += 1
	end
	return if v == false then nil else v
end

-- Whole-area fit of `b` (cell bounds) for `view`: the shallowest pitch (mode pitch, then +PITCH_STEP .. MAX_PITCH)
-- whose best free rectangle shows the far row at >= MIN_CELL_PX; else the steepest try. mode = "fit". nil = no fit.
function Land.fitView(view: any, b: Bounds): any
	return cached(viewKey(view) .. `|fit|{b.x0},{b.x1},{b.z0},{b.z1}`, function()
		local F = Land.VIEW_FIT
		local fov = if finite(view.fov) then view.fov else 70
		local frees = Land.freeRects(view)
		local rect = { Land.studRect(b) }
		local best: any = nil
		local p = basePitch(view)
		while p <= F.MAX_PITCH + 1e-6 do
			local here: any = nil
			for _, fr in frees do
				local cam = Land.fitInRect(rect, fr, view.w, view.h, fov, p)
				if cam then
					local px = Land.cellPx(cam, view.w, view.h, (b.x0 + b.x1) // 2, b.z0)
					if here == nil or px > here.cellPx + 1e-9 then
						here = { mode = "fit", offset = cam.offset, target = cam.target, fov = fov, pitch = p, cellPx = px, free = fr, bounds = copyBounds(b) }
					end
				end
			end
			if here then
				best = here
				if here.cellPx >= F.MIN_CELL_PX then
					break
				end
			end
			p += F.PITCH_STEP
		end
		return best
	end)
end

-- follow window size (cols, rows) for a level of nx x nz cells in free rectangle `free` at `pitch`: the largest area
-- whose far row reaches MIN_CELL_PX (at least MIN_WINDOW x MIN_WINDOW; the biggest cells when nothing reaches it)
local function followDims(view: any, nx: number, nz: number, free: { number }, fov: number, pitch: number): (number, number)
	local key = `{viewKey(view)}|dims|{nx},{nz}|{free[1]},{free[2]},{free[3]},{free[4]}|{pitch}`
	local d = cached(key, function()
		local F = Land.VIEW_FIT
		local best: { number }?, bestOk, bestScore, bestPx = nil, false, -1, -1
		for cols = nx, math.min(F.MIN_WINDOW, nx), -1 do
			for rows = nz, math.min(F.MIN_WINDOW, nz), -1 do
				local cam = Land.fitInRect({ Land.studRect({ x0 = 0, x1 = cols - 1, z0 = 0, z1 = rows - 1 }) }, free, view.w, view.h, fov, pitch)
				if cam then
					local px = Land.cellPx(cam, view.w, view.h, (cols - 1) // 2, 0)
					local ok = px >= F.MIN_CELL_PX
					local score = if ok then cols * rows else px
					local better = (ok and not bestOk) or (ok == bestOk and (score > bestScore or (score == bestScore and px > bestPx)))
					if best == nil or better then
						best, bestOk, bestScore, bestPx = { cols, rows }, ok, score, px
					end
				end
			end
		end
		return best or { math.min(F.MIN_WINDOW, nx), math.min(F.MIN_WINDOW, nz) }
	end)
	return d[1], d[2]
end

local function spanAround(lo: number, hi: number, n: number, c: number): (number, number)
	if hi - lo + 1 <= n then
		return lo, hi
	end
	local a = math.clamp(c - (n - 1) // 2, lo, hi - n + 1)
	return a, a + n - 1
end

-- The Build view for cell bounds `b` and ghost cell (fx, fz): "fit" (Land.fitView: the whole land, when its far row
-- reaches MIN_CELL_PX at some pitch) or "follow" (a window around the ghost). `current` = the window in use: it
-- is KEPT while the ghost is inside it and not on an edge row / column that could still scroll (so the camera does not
-- move on every cell); otherwise the window is re-centred on the ghost (clamped to the land). nil when nothing fits.
function Land.planView(view: any, b: Bounds, fx: number?, fz: number?, current: Bounds?): any
	local full = Land.fitView(view, b)
	if full == nil then
		return nil
	end
	local F = Land.VIEW_FIT
	if full.cellPx >= F.MIN_CELL_PX then
		return full
	end
	local nx, nz = b.x1 - b.x0 + 1, b.z1 - b.z0 + 1
	local cols, rows = followDims(view, nx, nz, full.free, full.fov, full.pitch)
	local gx = math.clamp(if finite(fx) then math.floor(fx :: number) else (b.x0 + b.x1) // 2, b.x0, b.x1)
	local gz = math.clamp(if finite(fz) then math.floor(fz :: number) else b.z1, b.z0, b.z1)
	local w: Bounds
	local cur = current
	if cur and cur.x1 - cur.x0 + 1 == cols and cur.z1 - cur.z0 + 1 == rows and contains(b, cur)
		and gx >= cur.x0 and gx <= cur.x1 and gz >= cur.z0 and gz <= cur.z1
		and (gx > cur.x0 or cur.x0 == b.x0) and (gx < cur.x1 or cur.x1 == b.x1)
		and (gz > cur.z0 or cur.z0 == b.z0) and (gz < cur.z1 or cur.z1 == b.z1) then
		w = copyBounds(cur)
	else
		local x0, x1 = spanAround(b.x0, b.x1, cols, gx)
		local z0, z1 = spanAround(b.z0, b.z1, rows, gz)
		w = { x0 = x0, x1 = x1, z0 = z0, z1 = z1 }
	end
	local cam = Land.fitInRect({ Land.studRect(w) }, full.free, view.w, view.h, full.fov, full.pitch)
	if cam == nil then
		return full
	end
	return {
		mode = "follow", offset = cam.offset, target = cam.target, fov = full.fov, pitch = full.pitch,
		cellPx = Land.cellPx(cam, view.w, view.h, (w.x0 + w.x1) // 2, w.z0), free = full.free, bounds = w, window = w,
	}
end

-- true when screen rectangle {x0, y0, x1, y1} overlaps the convex quad (4 points {x, y}, any winding); separating
-- axis test. A quad with a missing point (behind the camera) counts as overlapping everything.
function Land.rectHitsQuad(r: { number }, quad: { any }): boolean
	if #quad < 4 then
		return true
	end
	for i = 1, 4 do
		if quad[i] == nil or not finite(quad[i].x) or not finite(quad[i].y) then
			return true
		end
	end
	local qx0, qx1, qy0, qy1 = math.huge, -math.huge, math.huge, -math.huge
	for i = 1, 4 do
		qx0, qx1 = math.min(qx0, quad[i].x), math.max(qx1, quad[i].x)
		qy0, qy1 = math.min(qy0, quad[i].y), math.max(qy1, quad[i].y)
	end
	if qx1 <= r[1] or qx0 >= r[3] or qy1 <= r[2] or qy0 >= r[4] then
		return false
	end
	local corners = { { r[1], r[2] }, { r[3], r[2] }, { r[3], r[4] }, { r[1], r[4] } }
	for i = 1, 4 do
		local a, b = quad[i], quad[i % 4 + 1]
		local nx, ny = b.y - a.y, a.x - b.x -- edge normal
		local qmin, qmax = math.huge, -math.huge
		for k = 1, 4 do
			local v = quad[k].x * nx + quad[k].y * ny
			qmin, qmax = math.min(qmin, v), math.max(qmax, v)
		end
		local rmin, rmax = math.huge, -math.huge
		for _, c in corners do
			local v = c[1] * nx + c[2] * ny
			rmin, rmax = math.min(rmin, v), math.max(rmax, v)
		end
		if rmax <= qmin or rmin >= qmax then
			return false
		end
	end
	return true
end

return Land
