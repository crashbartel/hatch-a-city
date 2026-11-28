--!strict
-- Hatch a City: the whole rule set as pure functions over a profile table. NO services.
-- Call Rules.init(Shared) once (Shared = {Config, Buildings, Eggs, Joy, Blueprint, Grid, Decor, Wishes, Tuning,
-- Economy, Shop, CityLevel, Land, Footprint}).
--
-- Contract notes (see docs/ARCHITECTURE.md, docs/ECONOMY_PASS.md, docs/SAVES_MIGRATION.md):
--  * apply() validates first, then mutates with no yields; a failed action leaves the profile untouched.
--  * apply() does NOT call catchUp (that would mutate on failure); the caller runs catchUp just before apply.
--  * Income: catchUp accrues first (online rate unless ctx.online == false). Place / Move / Store accrue again at
--    commit time (after validation, before the layout changes), so income always uses the layout that stood.
--    Load uses Rules.onLoad (migrate -> offline accrue -> wish refills -> away summary), exactly once per load.
--  * Eggs: newProfile issues the two starters (starterGranted = true); BuyEgg is the ONLY other in-game source.
--    Rules.devGrant (Studio-only, Game.debug.grant) can add shelf eggs for QA. Nothing else creates an egg.
--  * First random egg of a family: the 60 s promise is consumed at LOAD time (firstRandomDone[family] is set
--    by LoadCradle), so two eggs loaded back to back can never both get 60 s. Hatch sets it too (no-op).
--  * Wish slot timer: nextRefillAt = 0 means "stopped" (slot at cap, or tutorial not done).
--  * Schema additions: profile.visits (old VisitWave count, kept, no longer changes), goals.brickPath (Maple Lane
--    style flag), hatchLog entries are {id, wasOwned, stamps, n} tables (n = insertion order for eviction),
--    wish entries may carry visitsAt (old saves) and tutorial = true (old tutorial wish).
--    Economy pass: coins, lifetimeCoins, incomeAt, incomeRemainder (Economy), starterGranted, shop = {window, bought, count}.
--  * Themes pass (docs/THEMES_PASS.md, docs/CITY_LEVEL.md): Shared also holds CityLevel and Land. Profile gains
--    city (CityLevel), land = {level}, decorOwned = {[decorId] = copies owned, placed ones included}, stamps and
--    firstRandomDone keys per theme ("wildwest", "modern" next to the family keys). The city score is the City Level;
--    the 3rd cradle is a City Level unlock (Maple Lane no longer unlocks anything; goals.mapleLane stays in saves).
--    Bounds come from the profile's land level (Land), never a constant 8. Decor must be owned to be placed.
--  * Suburban pass (worker 4, docs/SUBURBAN_PASS.md, docs/CATALOG_8EGGS.md): eight shop rows / eggs / themes. The 15
--    original buildings are themes garden / cottage / marketstreet now (Buildings.byTheme.classic is their union); their
--    books stay the saved family keys Home / Green / Shop (Blueprint.canonicalBook maps garden -> Green, ...), their eggs
--    keep the family firstRandomDone keys. Rules.THEMES = the themes with their OWN book and first-egg key (suburban,
--    storybook, wildwest, modern, seaside). Rules.migrate moves old shop row keys Green / Home / Shop onto Garden /
--    Cottage / Market (Shop.migrateKeys) once Tuning has them. publicState.collection[theme] = {name, have, total, tiers}.
--    Hatch results carry the theme's collection progress and the book's stamps for the reveal card.
--  * Free-build pass, legacy (worker 12, docs/FREEBUILD_PASS.md section 1 "Retired"): the old shop rows are retired, never
--    deleted. Eggs on the shelf / in cradles keep their egg type and hatch EXACTLY their own table (Hatch / LoadCradle read
--    Eggs.types[eggType] only; nothing here looks at the shop list or maps an egg by name). BuyEgg refuses every retired /
--    stale row key ("egg_retired"). Old shop history moves to profile.shopLegacy (Shop.migrateKeys). publicState lists the
--    active eight themes / books first (ladder order), then each retired one the player holds anything of (retired = true).
--    Rules.migrate repairs placed poses with Footprint (bad free pose -> legacy cell; outside / overlapping -> storage).

export type Profile = { [string]: any }
-- loading (M13 B40): set only by Rules.onLoad for its catch-up (tutorial steps met on load pay no reward, D8)
export type Ctx = { now: number, rand: () -> number, newUid: () -> string, extra: any?, online: boolean?, loading: boolean? }
export type ApplyResult = { ok: boolean, err: string?, result: any?, grant: boolean? }

local Rules = {}

local Config: any, Buildings: any, Eggs: any, Joy: any, Blueprint: any, Grid: any, Decor: any, Wishes: any
local Tuning: any, Economy: any, Shop: any
local Events: any -- M10 (A25): seasonal events (optional in init): the seasonal book is listed while its event is on
local CityLevel: any, Land: any
local Roads: any -- M13P2 B53: player roads (src/shared/Roads.luau)
local Walls: any -- M13P3 B70: wall tier names (Walls.TIERS) for the Charter plan
local Footprint: any -- free-build pass (worker 07): Place / Move / Store footprints (src/shared/Footprint.luau)
local SharedRef: any -- the table given to init (Economy.accrue reads Buildings / Joy / Tuning from it)

local FAMILIES = { "Home", "Green", "Shop" }
-- Non-classic theme ids, from the catalogue at init (Buildings.byId[*].theme): stamp / firstRandomDone keys.
local THEMES: { string } = {}
Rules.THEMES = THEMES
local TUTORIAL_STEPS = {
	"hatch_cottage", "place_cottage", "hatch_tree", "place_tree", "earn_coins", "buy_egg", "warm_egg", "done",
}
Rules.TUTORIAL_STEPS = TUTORIAL_STEPS
-- Old (pre-economy) step ids -> new step ids. Total over every old id; no target is also a source, so applying it
-- twice is the same as once (docs/SAVES_MIGRATION.md, "Tutorial step mapping").
local OLD_STEP_MAP: { [string]: string } = {
	wish_flowerbed = "earn_coins",
	load_bakery_egg = "earn_coins",
	hatch_bakery = "earn_coins",
	place_bakery = "earn_coins",
}
Rules.OLD_STEP_MAP = OLD_STEP_MAP
local INFO_STEPS: { [string]: boolean } = {} -- steps a TutorialAck may close (none in v1)
local REACTIONS = { wave = true, cozy = true, wow = true, love = true }
local DECOR_CAP = 40 -- M15 (W1): the number lives in Shared.Decor.CAP (PlaceCheck reads the same one); this is its fallback
local ACTIONS = {
	"Hatch", "LoadCradle", "Place", "Move", "Store", "ClaimWish", "BlueprintPick",
	"React", "BuyEgg", "Visit", "SetSetting", "TutorialAck", "BuyLand",
	"BuyDecor", -- M13P2 B51 (P5)
	"LayRoad", "EraseRoad", -- M13P2 B54: player roads (contract P8)
	"Charter", -- M13P3 B70: sign the next Charter (handlers.Charter)
}
-- Fixed places a Visit can go to besides "home" and other players (Game moves the character there).
-- M11 (B11): "santa" = Santa's spot by the Egg Shop, open only while it snows (handlers.Visit).
local PLACES: { [string]: boolean } = { shop = true, plaza = true, santa = true }
Rules.PLACES = PLACES
Rules.ACTIONS = ACTIONS
Rules.REACTIONS = REACTIONS

function Rules.init(Shared: { [string]: any })
	Config, Buildings, Eggs, Joy = Shared.Config, Shared.Buildings, Shared.Eggs, Shared.Joy
	Blueprint, Grid, Decor, Wishes = Shared.Blueprint, Shared.Grid, Shared.Decor, Shared.Wishes
	Tuning, Economy, Shop = Shared.Tuning, Shared.Economy, Shared.Shop
	Events = Shared.Events -- M10: optional (without it a seasonal book shows only when one of its buildings is owned)
	CityLevel, Land = Shared.CityLevel, Shared.Land
	Footprint = Shared.Footprint
	Roads = Shared.Roads -- M13P2 B53
	Walls = Shared.Walls -- M13P3 B70
	SharedRef = Shared
	assert(Config and Buildings and Eggs and Joy and Blueprint and Grid and Decor and Wishes, "Rules.init: missing shared module")
	assert(Tuning and Economy and Shop, "Rules.init: missing Tuning / Economy / Shop")
	assert(CityLevel and Land, "Rules.init: missing CityLevel / Land (themes pass)")
	assert(Footprint, "Rules.init: missing Footprint (free-build pass: add \"Footprint\" to the Shared list)")
	assert(Roads, "Rules.init: missing Roads (M13P2: add \"Roads\" to the Shared list)")
	assert(Walls, "Rules.init: missing Walls (M13P3: add \"Walls\" to the Shared list)")
	table.clear(THEMES)
	local seen: { [string]: boolean } = {}
	local function classicTheme(th: string): boolean
		if type(Buildings.isClassicTheme) == "function" then
			return Buildings.isClassicTheme(th)
		end
		return th == "classic"
	end
	for _, b in Buildings.byId do
		local th = b.theme
		if type(th) == "string" and not classicTheme(th) and not seen[th] then
			seen[th] = true
			table.insert(THEMES, th)
		end
	end
	table.sort(THEMES)
end

-- helpers ---------------------------------------------------------------------------------

local function deepCopy(v: any): any
	if type(v) ~= "table" then
		return v
	end
	local t = {}
	for k, x in v do
		t[k] = deepCopy(x)
	end
	return t
end
Rules.deepCopy = deepCopy

local function isInt(v: any): boolean
	return type(v) == "number" and v == v and v == math.floor(v) and math.abs(v) < 1e6
end

-- M13 B40 (D3): a coin amount: a whole number >= 0 of any size (isInt's 1e6 limit is for cells, never for coins)
local function isCoins(v: any): boolean
	return type(v) == "number" and v == v and v >= 0 and v ~= math.huge and v == math.floor(v)
end

local function isUserId(v: any): boolean
	return type(v) == "number" and v == v and v == math.floor(v) and math.abs(v) < 2 ^ 53
end

-- themes pass: the profile's land level decides the bounds (Land; level 1 = cells 0..7 x 0..7, as before)
local function landLevel(profile: Profile): number
	return Land.level(profile, Tuning)
end

local function inBounds(profile: Profile, x: number, z: number): boolean
	return isInt(x) and isInt(z) and Land.inBounds(x, z, landLevel(profile), Tuning)
end

-- A decor id the player may hold: in the catalogue, or already owned (old free decor stays valid for the copies the
-- player has even if the catalogue drops it).
local function isDecorId(profile: Profile, id: any): boolean
	if type(id) ~= "string" then
		return false
	end
	if Decor.byId and Decor.byId[id] ~= nil then
		return true
	end
	local owned = profile.decorOwned
	return type(owned) == "table" and type(owned[id]) == "number" and owned[id] > 0
end

local function decorPlacedCount(profile: Profile, id: string): number
	local n = 0
	for _, d in profile.plot.decor do
		if d.id == id then
			n += 1
		end
	end
	return n
end

local function isFamily(f: any): boolean
	return f == "Home" or f == "Green" or f == "Shop"
end

local function isTheme(t: any): boolean
	return type(t) == "string" and table.find(THEMES, t) ~= nil
end

-- The building's theme (garden / cottage / marketstreet for the original 15 since the Suburban pass; "classic" only for
-- a catalogue row without a theme field)
local function themeOf(b: any): string
	return if type(b) == "table" and type(b.theme) == "string" and b.theme ~= "" then b.theme else "classic"
end

-- Stamp book a building's hatches feed and its pick is paid from (Blueprint.bookOf, T4): its family for classic
-- buildings, its theme for themed ones.
local function stampKey(b: any): string
	return Blueprint.bookOf(b.id) or b.family
end

-- Theme of an egg type (Eggs.themeOf, T4): "classic" for the family and starter eggs.
local function eggTheme(def: any): string
	return Eggs.themeOf(def.id) or "classic"
end

-- firstRandomDone key of an egg type (Eggs.firstKey, T4): family (classic), theme (themed), nil (starters keep their
-- own time).
local function firstRandomKey(def: any): string?
	if def == nil then
		return nil
	end
	return Eggs.firstKey(def.id)
end

-- Has the 60 s / first-themed promise for this egg type already been spent? (true for starters and unknown keys)
local function firstDoneFor(profile: Profile, eggType: string): boolean
	local key = firstRandomKey(Eggs.types[eggType])
	if key == nil then
		return true
	end
	return type(profile.firstRandomDone) == "table" and profile.firstRandomDone[key] == true
end

-- Free placement helpers (free-build pass, worker 07; docs/FREEBUILD_PASS.md section 2) ----------------------------
-- Place / Move / Store take a free pose {cx, cz, rot} (Move: fromCx / fromCz; Store: fromCx / fromCz or cx / cz) or the
-- legacy cell form {x, z, r} (Move: fromX / fromZ; Store: x, z), which means the cell-centre pose. Validation is
-- Footprint.check (same rectangle as the client preview) against the bought land, the plot's maximum land and every
-- placed building AND decor (decision: today's rule is one occupant per cell, decor included, so nothing may overlap
-- anything; Footprint sizes keep grid layouts exactly as legal as before).
-- Errors: a request that uses any free field gets the Footprint reasons ("bad_pose", "outside_plot", "locked_land",
-- "overlap"); a purely legacy request keeps its old codes ("bad_cell", "out_of_bounds", "occupied") so older clients and
-- RulesSpec keep working. Both carry result.reason = the Footprint reason when the refusal came from a footprint test.
local LEGACY_ERR: { [string]: string } = {
	bad_pose = "bad_cell",
	outside_plot = "out_of_bounds",
	locked_land = "out_of_bounds",
	overlap = "occupied",
}

local function poseFail(reason: string, legacy: boolean): ApplyResult
	return { ok = false, err = if legacy then (LEGACY_ERR[reason] or reason) else reason, result = { reason = reason } }
end

-- the request uses the free form (any free-pose field present)
local function isFreeRequest(p: any): boolean
	return p.cx ~= nil or p.cz ~= nil or p.rot ~= nil or p.fromCx ~= nil or p.fromCz ~= nil
end

-- The placed item a request addresses: ("building" | "decor", index) or nil. Free address = exact pose (Footprint.same);
-- legacy cell (x, z) = first an item whose pose is exactly that cell's centre, else the first item saved on that cell
-- (a free item whose x = floor(cx), z = floor(cz)). Buildings before decor, list order, like the old occupantAt.
local function findItem(profile: Profile, cx: number, cz: number, legacyX: number?, legacyZ: number?): (string?, number?)
	for i, it in profile.plot.items do
		if Footprint.same(it, cx, cz) then
			return "building", i
		end
	end
	for i, d in profile.plot.decor do
		if Footprint.same(d, cx, cz) then
			return "decor", i
		end
	end
	if legacyX ~= nil and legacyZ ~= nil then
		for i, it in profile.plot.items do
			if it.x == legacyX and it.z == legacyZ then
				return "building", i
			end
		end
		for i, d in profile.plot.decor do
			if d.x == legacyX and d.z == legacyZ then
				return "decor", i
			end
		end
	end
	return nil, nil
end

-- Footprint.check for a candidate pose of `kind` / `id` on this profile's plot. `plotOverride` = {items = {}, decor = {}}
-- runs the bounds part only. Returns (ok, reason?).
local function footprintCheck(profile: Profile, kind: string, id: any, cx: number, cz: number, rot: number, ignore: any?, plotOverride: any?): (boolean, string?)
	local w, d = Footprint.size(id, if kind == "decor" then "decor" else "building")
	local level = landLevel(profile)
	return Footprint.check(plotOverride or profile.plot, { cx = cx, cz = cz, rot = rot, w = w, d = d }, Land.bounds(level, Tuning), ignore, Land.maxBounds(Tuning))
end

local EMPTY_PLOT = table.freeze({ items = table.freeze({}), decor = table.freeze({}) })

local function isPlaced(profile: Profile, id: string): boolean
	for _, it in profile.plot.items do
		if it.id == id then
			return true
		end
	end
	return false
end

-- starter eggs may have no family; fall back to the family of their guaranteed building
local function eggFamily(eggType: string): string?
	local def = Eggs.types[eggType]
	if not def then
		return nil
	end
	if def.family then
		return def.family
	end
	if type(def.theme) == "string" and def.theme ~= "classic" then
		return nil -- themed eggs hatch three families
	end
	local first = def.weights and def.weights[1]
	local b = first and Buildings.byId[first.id]
	return b and b.family or nil
end

-- The city score: THE one place it is computed. Themes pass: the City Level (CityLevel; was the City Charm = Joy
-- total). The leaderboard and the HUD read it through here.
function Rules.cityScore(profile: Profile): number
	return CityLevel.progress(profile.city).level
end

-- Neighbor Likes total (sum of stars): local feedback only since the themes pass (publicState.joy.total)
local function joyTotal(profile: Profile): number
	return Joy.compute(profile.plot.items).total
end

-- what Wishes.generate / Wishes.isSatisfied get to look at
local function view(profile: Profile): any
	return {
		items = profile.plot.items,
		decor = profile.plot.decor,
		storage = profile.storage,
		owned = profile.owned,
		joy = joyTotal(profile),
		tutorialDone = profile.tutorial.done,
		cells = Land.cells(landLevel(profile), Tuning), -- land cells (free-cell checks for city goals)
		bounds = Land.bounds(landLevel(profile), Tuning), -- owned land rectangle (layout suggestions)
		roads = profile.plot.roads, -- M15 (lead, R15-7): a road cell takes no building (Wishes.freeCells)
		city = profile.city, -- City Level goals
	}
end

local function isFinite(v: any): boolean
	return type(v) == "number" and v == v and v ~= math.huge and v ~= -math.huge
end

-- Brings coins / lifetimeCoins / incomeAt up to date with the layout as it stands now (Economy owns the maths).
-- Returns the coins earned (0 when nothing changed). Adds an "income" event when something was earned.
local function accrue(profile: Profile, now: number, online: boolean, events: { any }?): number
	local r = Economy.accrue(profile, now, online, SharedRef)
	local earned = if type(r) == "table" and isFinite(r.earned) then r.earned else 0
	if earned > 0 and events then
		table.insert(events, { kind = "income", earned = earned, seconds = r.seconds, online = online })
	end
	return earned
end

-- Adds coins to the wallet (M13 B40, D3: no cap); lifetimeCoins grows by the same amount.
local function credit(profile: Profile, amount: number): number
	if not isFinite(amount) or amount <= 0 then
		return 0
	end
	profile.coins = (profile.coins or 0) + amount
	profile.lifetimeCoins = (profile.lifetimeCoins or 0) + amount
	return amount
end

-- M14 P3 S1 (contract M14_PART3 4.1, 5, 5b): earned gems. ----------------------------------------------------------
-- Saved fields: profile.gems (whole number >= 0), profile.gemsEarned (lifetime total, only ever raised by a payment),
-- profile.goalsClaimed (goals claimed since this part), profile.migrations.gemsRebirths (how many Rebirths have had their
-- gems paid). Gems change only here: creditGems (goal claims, Rebirths, Studio devGrant), Shop.applyPurchase (a gem row)
-- and Rules.devGrant's setGems (Studio only). Every caller runs inside Rules.apply / Rules.migrate (Game: under the
-- player's lock).
-- Adds earned gems: gems += n and gemsEarned += n (n a whole number >= 1; anything else adds nothing). Returns n added.
local function creditGems(profile: Profile, amount: any): number
	if not (isCoins(amount) and amount > 0) then
		return 0
	end
	profile.gems = Shop.readGems(profile) + amount -- M14 P3 S2 (F3): the balance as the shop reads it (a fraction rounds down)
	profile.gemsEarned = (if isCoins(profile.gemsEarned) then profile.gemsEarned else 0) + amount
	return amount
end

-- The Rebirth-gems marker as the payer reads it (never mutates): a whole number >= 0 as saved; missing = 0 (nothing
-- paid yet: the back-fill pays every Rebirth done); a fractional number >= 0 rounds UP (never pays a Rebirth that may
-- already be paid); anything else present (NaN, +-inf, negative, a non-number such as `true`) reads as "paid up to the
-- Rebirths done now" (pays nothing: never raise a balance by guesswork).
local function rebirthsDone(profile: Profile): number
	return if isCoins(profile.rebirths) then profile.rebirths else 0
end
local function gemsMarker(profile: Profile): number
	local m = if type(profile.migrations) == "table" then profile.migrations.gemsRebirths else nil
	if m == nil then
		return 0
	end
	if isFinite(m) and m >= 0 then
		return math.ceil(m)
	end
	return rebirthsDone(profile)
end

-- Gems Rebirths (marker, upTo] pay (Tuning.REBIRTH_GEMS[n]; a Rebirth past the list pays 0). Pure.
local function rebirthGemsBetween(marker: number, upTo: number): number
	local list = if type(Tuning.REBIRTH_GEMS) == "table" then Tuning.REBIRTH_GEMS else {}
	local sum = 0
	for n = marker + 1, math.min(upTo, #list) do
		local g = list[n]
		if isCoins(g) then
			sum += g
		end
	end
	return sum
end

-- THE one Rebirth-gems payer (contract 5b). Pays every Rebirth in (marker, profile.rebirths] once, then sets the marker
-- to profile.rebirths when that is higher (the marker is never lowered; a marker above rebirths pays nothing and stays).
-- Called by handlers.Charter (after rebirths is raised) and by Rules.migrate (every load); nothing else pays Rebirth
-- gems. Returns the gems paid. Running it twice in a row pays 0 the second time.
function Rules.payRebirthGems(profile: Profile): number
	if type(profile.migrations) ~= "table" then
		profile.migrations = {}
	end
	local marker = gemsMarker(profile)
	local done = rebirthsDone(profile)
	local paid = creditGems(profile, rebirthGemsBetween(marker, done))
	profile.migrations.gemsRebirths = math.max(marker, done)
	return paid
end

-- the gems signing the NEXT Rebirth (rebirths + 1) now pays: exactly what payRebirthGems pays right after the Charter
-- raises rebirths (after a load the marker equals rebirths, so this is Tuning.REBIRTH_GEMS[next], or 0)
local function nextRebirthGems(profile: Profile): number
	return rebirthGemsBetween(gemsMarker(profile), rebirthsDone(profile) + 1)
end
Rules.nextRebirthGems = nextRebirthGems

-- The tutorial's earn_coins target: the price of the cheapest row (the always-stocked one: Green before the Suburban
-- pass Tuning, Suburban after). Shop.priceFor reads the profile's lifetime count for it.
local function sproutPrice(profile: Profile): number
	local cheapest = Shop.families(Tuning)[1]
	if cheapest == nil then
		return math.huge
	end
	return Shop.priceFor(profile, cheapest, Tuning)
end

local function eggsBought(profile: Profile): number
	local n = 0
	for _, c in (profile.shop and profile.shop.count) or {} do
		if isFinite(c) and c > 0 then
			n += c
		end
	end
	-- free-build pass: purchases under retired rows moved to shopLegacy still count as "an egg was bought" (tutorial)
	local legacy = profile.shopLegacy
	for _, c in (if type(legacy) == "table" and type(legacy.count) == "table" then legacy.count else {}) do
		if isFinite(c) and c > 0 then
			n += c
		end
	end
	return n
end

local function anyRandomLoaded(profile: Profile): boolean
	for _, v in profile.firstRandomDone do -- family and theme keys alike
		if v == true then
			return true
		end
	end
	return false
end

-- coins a goal pays. Wishes.reward says whether the kind pays at all (Tuning.WISH_COIN_REWARD, defaults for the city-goal
-- kinds); M13 B40 (D9): a paying goal pays max(WISH_REWARD_MIN, WISH_REWARD_MINUTES x the profile's current income per
-- minute incl. the old-city top-up), whole coins. The board (publicState) and ClaimWish both read it here.
local function wishReward(profile: Profile, wish: any): number
	local r = Wishes.reward(wish)
	if not (isFinite(r) and r > 0) then
		return 0
	end
	return math.max(Tuning.WISH_REWARD_MIN, math.floor(Tuning.WISH_REWARD_MINUTES * Economy.rateOf(profile, SharedRef)))
end

local function stepIndex(step: string): number
	for i, s in TUTORIAL_STEPS do
		if s == step then
			return i
		end
	end
	return #TUTORIAL_STEPS
end

local function stepComplete(profile: Profile, step: string): boolean
	if step == "hatch_cottage" then
		return profile.owned.cozy_cottage == true
	elseif step == "place_cottage" then
		return isPlaced(profile, "cozy_cottage")
	elseif step == "hatch_tree" then
		-- M13 B40 (D7): new profiles get the bakery (starter_market) as the second starter; old saves the oak
		return profile.owned.oak_tree == true or profile.owned.corner_bakery == true
	elseif step == "place_tree" then
		return isPlaced(profile, "oak_tree") or isPlaced(profile, "corner_bakery")
	elseif step == "earn_coins" then
		-- the wallet reaches the Sprout price (or the player already bought an egg, so nobody can get stuck here)
		return (profile.coins or 0) >= sproutPrice(profile) or eggsBought(profile) > 0
	elseif step == "buy_egg" then
		return eggsBought(profile) > 0
	elseif step == "warm_egg" then
		-- a random (bought) egg went into a cradle: LoadCradle sets firstRandomDone for its family
		return anyRandomLoaded(profile)
	end
	return false
end

local function addWish(profile: Profile, family: string, wish: any, ctx: Ctx, events: { any })
	local w = deepCopy(wish)
	w.uid = ctx.newUid()
	table.insert(profile.wishes[family].list, w)
	table.insert(events, { kind = "wish_added", family = family, uid = w.uid })
end

local function onEnterStep(profile: Profile, step: string, ctx: Ctx, events: { any })
	if step == "done" then
		profile.tutorial.done = true
		local v = view(profile)
		for _, fam in FAMILIES do
			local slot = profile.wishes[fam]
			local found = true
			if #slot.list == 0 then
				local w = Wishes.generate(fam, v, ctx.rand)
				if w then
					addWish(profile, fam, w, ctx, events)
				else
					found = false
				end
			end
			-- nothing doable yet (e.g. the two starters side by side meet every Like): retry soon, not after a full refill
			slot.nextRefillAt = if #slot.list >= Config.WISH_SLOT_CAP then 0
				else ctx.now + (if found then Config.WISH_REFILL_SECONDS else Config.WISH_RETRY_SECONDS)
		end
	end
end

-- M13 B40 (D8): a step listed in Tuning.TUTORIAL_REWARD pays its coins once, when it completes during play (never in
-- the load-time catch-up: ctx.loading). The step pointer only moves forward, so each reward is paid at most once.
-- Returns true when coins were paid (the caller saves: grant = true).
local function advanceTutorial(profile: Profile, ctx: Ctx, events: { any }): boolean
	local t = profile.tutorial
	local paid = false
	while not t.done and stepComplete(profile, t.step) do
		local reward = (Tuning.TUTORIAL_REWARD or {})[t.step]
		if not ctx.loading and isFinite(reward) and reward > 0 then
			table.insert(events, { kind = "tutorial_reward", step = t.step, coins = credit(profile, reward) })
			paid = true
		end
		local nextStep = TUTORIAL_STEPS[stepIndex(t.step) + 1] or "done"
		t.step = nextStep
		table.insert(events, { kind = "tutorial_step", step = nextStep })
		onEnterStep(profile, nextStep, ctx, events)
	end
	return paid
end

-- City Level unlocks (CityLevel.UNLOCKS), applied from the stored level: idempotent, never takes anything back.
-- Runs after every level-up and in migrate. A cradle already unlocked (Maple Lane holders) is simply kept.
function Rules.applyCityUnlocks(profile: Profile)
	local level = CityLevel.progress(profile.city).level
	-- cradles 3..5 (CityLevel.CRADLE_LEVELS); never fewer than before, never above Config.CRADLES_MAX
	local want = math.min(Config.CRADLES_MAX, CityLevel.cradlesAt(level, Config.CRADLES_START))
	if (profile.cradles.unlocked or Config.CRADLES_START) < want then
		profile.cradles.unlocked = want
	end
	for i = 1, profile.cradles.unlocked do
		if profile.cradles.slots[i] == nil then
			profile.cradles.slots[i] = false
		end
	end
	-- hooks: later unlock ids (CityLevel.UNLOCKS) are applied here
end

-- City Level gain record -> events. Returns true when the level rose (the caller saves: grant = true).
local function cityEvents(profile: Profile, g: any, events: { any }): boolean
	if g.xpGained > 0 then
		table.insert(events, { kind = "city_xp", gained = g.xpGained, xp = profile.city.xp, level = profile.city.level })
	end
	if g.leveledTo then
		Rules.applyCityUnlocks(profile)
		table.insert(events, { kind = "city_level", level = g.leveledTo, unlocks = g.unlocks })
		return true
	end
	return false
end

-- shared tail for placement changes. Maple Lane no longer unlocks anything (themes pass): the 3rd cradle is a City
-- Level unlock. joy_changed stays (Neighbor Likes feedback).
local function afterPlacement(profile: Profile, joyBefore: number, ctx: Ctx, events: { any }): boolean
	local joyAfter = joyTotal(profile)
	if joyAfter ~= joyBefore then
		table.insert(events, { kind = "joy_changed", from = joyBefore, to = joyAfter })
	end
	return advanceTutorial(profile, ctx, events) -- true when a tutorial reward was paid (M13 B40)
end

local function logHatch(profile: Profile, eggUid: string, entry: any)
	local maxN, count = 0, 0
	for _, e in profile.hatchLog do
		count += 1
		maxN = math.max(maxN, e.n or 0)
	end
	entry.n = maxN + 1
	profile.hatchLog[eggUid] = entry
	count += 1
	while count > Config.HATCH_LOG_SIZE do
		local oldKey: string?, oldN = nil, math.huge
		for k, e in profile.hatchLog do
			if (e.n or 0) < oldN then
				oldKey, oldN = k, e.n or 0
			end
		end
		if oldKey == nil then
			break
		end
		profile.hatchLog[oldKey] = nil
		count -= 1
	end
end

-- Collection progress of one theme: distinct buildings owned / pool size, and per rarity (ladder order, only rarities
-- the theme has) {rarity, have, total, done}. `done` = the City Level tier for that group is credited (CityLevel keys
-- tiers by building.tierTheme, "classic" for the original 15; the theme key is accepted too).
local function collectionOf(profile: Profile, theme: string): any
	local ids = Buildings.byTheme[theme] or {}
	local have = 0
	local per: { [string]: any } = {}
	for _, id in ids do
		local b = Buildings.byId[id]
		local r = per[b.rarity]
		if not r then
			r = { rarity = b.rarity, have = 0, total = 0, tierTheme = b.tierTheme or theme }
			per[b.rarity] = r
		end
		r.total += 1
		if profile.owned[id] == true then
			have += 1
			r.have += 1
		end
	end
	local tiers = {}
	local cityTiers = if type(profile.city) == "table" and type(profile.city.tiers) == "table" then profile.city.tiers else {}
	for _, rar in Buildings.RARITIES do
		local r = per[rar]
		if r then
			local done = cityTiers[CityLevel.tierKey(r.tierTheme, rar)] == true or cityTiers[CityLevel.tierKey(theme, rar)] == true
			table.insert(tiers, { rarity = rar, have = r.have, total = r.total, done = done })
		end
	end
	local name = if type(Buildings.themeName) == "function" then Buildings.themeName(theme) else theme
	return { theme = theme, name = name, have = have, total = #ids, tiers = tiers }
end

local function hatchResult(entry: any, isRepeat: boolean, profile: Profile?): any
	local def = Buildings.byId[entry.id]
	local th = def and themeOf(def)
	local r: any = {
		buildingId = entry.id,
		family = def and def.family,
		theme = th,
		themeName = if th and type(Buildings.themeName) == "function" then Buildings.themeName(th) else th,
		rarity = def and def.rarity,
		wasOwned = entry.wasOwned,
		stampsAdded = entry.stamps,
		["repeat"] = isRepeat,
	}
	if profile and def then
		-- reveal card: "Classic Suburban 3/12" and the book's stamps (+ the cheapest pick still missing)
		local c = collectionOf(profile, th :: string)
		r.collection = { theme = c.theme, name = c.name, have = c.have, total = c.total }
		local book = Blueprint.bookOf(entry.id)
		if book then
			r.book = { book = book, stamps = profile.stamps[book] or 0, pick = Blueprint.cheapestMissing(book, profile.owned, Tuning) }
		end
	end
	return r
end

local function fail(err: string): ApplyResult
	return { ok = false, err = err }
end

-- Comfort pass (M1): a coin / stamp refusal says how many are still missing. Additive: result = {need, have, ...}
-- (need >= 1); the client words are "Need 94 more coins" / "Need 3 more stamps". Nothing else changes.
local function amountOf(v: any): number
	return if isFinite(v) and v > 0 then math.floor(v) else 0
end
local function failShort(err: string, cost: any, have: any, extra: { [string]: any }?): ApplyResult
	local h = amountOf(have)
	local c = if isFinite(cost) then math.floor(cost) else h + 1
	local result: { [string]: any } = { need = math.max(1, c - h), have = h }
	for k, v in extra or {} do
		result[k] = v
	end
	return { ok = false, err = err, result = result }
end

-- Build actions (Place / Move / Store) only ever change the SENDER's own plot: the payload has no plot field the
-- server follows. A payload that names a plot owner (`plotOwner`) other than the sender is refused outright, so a
-- visitor (or a modified client) can never even ask to build on someone else's plot.
local function foreignPlot(p: any, ctx: Ctx): boolean
	if p.plotOwner == nil then
		return false
	end
	local self = ctx.extra and ctx.extra.selfUserId
	return not (isUserId(p.plotOwner) and self ~= nil and p.plotOwner == self)
end

-- another player in this server (ctx.extra.visitTargets never holds the sender; any id sign)
local function isVisitTarget(target: any, ctx: Ctx): boolean
	local targets = ctx.extra and ctx.extra.visitTargets
	return isUserId(target) and type(targets) == "table" and targets[target] == true
end

-- profile -----------------------------------------------------------------------------------

-- {[row] = 0} for every row of Tuning.SHOP (new profiles; old saves without a shop)
local function zeroRows(): { [string]: number }
	local out: { [string]: number } = {}
	for _, f in Shop.families(Tuning) do
		out[f] = 0
	end
	return out
end

function Rules.newProfile(now: number): Profile
	local wishes = {}
	for _, fam in FAMILIES do
		wishes[fam] = { list = {}, nextRefillAt = 0 }
	end
	local market = Eggs.types.starter_market -- M13 B40 (D7): the second starter is the Corner Bakery
	local firstDone: { [string]: boolean } = { Home = false, Green = false, Shop = false }
	local stamps: { [string]: number } = { Home = 0, Green = 0, Shop = 0 }
	for _, th in THEMES do
		firstDone[th] = false
		stamps[th] = 0
	end
	return {
		v = 1,
		tutorial = { step = "hatch_cottage", done = false },
		plot = { items = {}, decor = {} },
		storage = {},
		owned = {},
		cradles = {
			unlocked = 2,
			slots = {
				{ eggUid = "starter_cozy_1", eggType = "starter_cozy", startedAt = now, readyAt = now },
				{ eggUid = "starter_market_1", eggType = "starter_market", startedAt = now, readyAt = now + market.hatchSeconds },
				false,
			},
		},
		shelf = {},
		hatchLog = {},
		firstRandomDone = firstDone, -- family keys + one key per theme (first themed egg of a theme: short hatch)
		stamps = stamps, -- family books + one book per theme
		wishes = wishes,
		goals = { mapleLane = false, brickPath = false },
		guestbook = { wave = 0, cozy = 0, wow = 0, love = 0 },
		settings = { reducedMotion = false },
		visits = 0,
		lastSeen = now,
		-- economy pass: the two starters above are the only free eggs this save will ever get
		coins = 0,
		lifetimeCoins = 0,
		incomeAt = now,
		incomeRemainder = 0, -- Economy: unpaid fraction of a coin, in [0, 1)
		starterGranted = true,
		shop = { window = 0, bought = zeroRows(), count = zeroRows() }, -- one 0 per Tuning.SHOP row
		-- themes pass
		city = CityLevel.new(),
		land = { level = 1 },
		decorOwned = {},
		-- free-build pass: born after the Suburban retune, so no egg here is ever retyped to suburban_classic
		-- M13 B40 (D6): born under the M13 income rule, so no old-city top-up (decorLikes marker set, no incomeLegacy)
		-- M14 P3 S1: gemsRebirths = Rebirths whose gems are paid (Rules.payRebirthGems); born with 0 Rebirths, 0 paid
		migrations = { freebuildEggs = true, decorLikes = true, gemsRebirths = 0 },
		rebirths = 0, -- M13 B40 (D2): rebirths done (Shop rows unlock by it); missing in old saves reads 0
		-- M14 P3 S1 (contract 4.1, 5): earned gems (balance), lifetime gems earned, goals claimed
		gems = 0,
		gemsEarned = 0,
		goalsClaimed = 0,
	}
end

local fallbackUidN = 0
local function fallbackCtx(now: number): Ctx
	return {
		now = now,
		rand = function(): number
			return math.random()
		end,
		newUid = function()
			fallbackUidN += 1
			return "w" .. tostring(now) .. "_" .. tostring(fallbackUidN)
		end,
	}
end

-- Income, then tutorial progress from real state, then wish refills (online or offline).
-- Income: Economy.accrue at the online rate, unless ctx.online == false (load after an absence: Rules.onLoad sets
-- that; nothing else should). ctx is optional (load-time callers may pass only now).
-- Events: {kind = "income", earned, seconds, online} when coins were earned, "tutorial_step", "wish_added".
function Rules.catchUp(profile: Profile, now: number, ctx: Ctx?): { any }
	local events = {}
	local c: Ctx = ctx or fallbackCtx(now)
	accrue(profile, now, not (ctx ~= nil and ctx.online == false), events)
	if not profile.tutorial.done then
		advanceTutorial(profile, c, events) -- earn_coins completes here when the wallet reaches the Sprout price
		if not profile.tutorial.done then
			return events
		end
	end
	local cap, refill = Config.WISH_SLOT_CAP, Config.WISH_REFILL_SECONDS
	for _, fam in FAMILIES do
		local slot = profile.wishes[fam]
		if #slot.list >= cap then
			slot.nextRefillAt = 0
		elseif slot.nextRefillAt <= 0 then
			slot.nextRefillAt = now + refill -- repair a stopped timer on a slot below cap
		elseif now >= slot.nextRefillAt then
			local due = math.floor((now - slot.nextRefillAt) / refill) + 1
			local added, found = 0, true
			while added < due and #slot.list < cap do
				local w = Wishes.generate(fam, view(profile), c.rand)
				if not w then
					found = false
					break
				end
				addWish(profile, fam, w, c, events)
				added += 1
			end
			-- M10 A22: a refill that found nothing doable retries after WISH_RETRY_SECONDS instead of burning a whole
			-- interval; a refill that succeeded keeps the WISH_REFILL_SECONDS cadence exactly as before
			slot.nextRefillAt = if #slot.list >= cap then 0
				elseif not found then now + Config.WISH_RETRY_SECONDS
				else slot.nextRefillAt + due * refill
		end
	end
	return events
end

function Rules.addReaction(profile: Profile, kind: string): boolean
	if not REACTIONS[kind] then
		return false
	end
	profile.guestbook[kind] = (profile.guestbook[kind] or 0) + 1
	return true
end

-- actions -------------------------------------------------------------------------------------

local handlers: { [string]: (Profile, any, Ctx) -> ApplyResult } = {}

-- Hatch and LoadCradle read ONLY Eggs.types[<the saved eggType>] (free-build pass: never the shop list, never a lookup
-- by name), so a retired egg (old `modern` included, with its Celestials) warms and hatches exactly its old table.
handlers.Hatch = function(profile, p, ctx)
	local cradle = p.cradle
	if not isInt(cradle) or cradle < 1 or cradle > profile.cradles.unlocked then
		return fail("bad_cradle")
	end
	if p.eggUid ~= nil and type(p.eggUid) ~= "string" then
		return fail("bad_egg")
	end
	local slot = profile.cradles.slots[cradle]
	if not slot or (p.eggUid ~= nil and slot.eggUid ~= p.eggUid) then
		local logged = p.eggUid and profile.hatchLog[p.eggUid]
		if logged then
			return { ok = true, result = hatchResult(logged, true, profile) }
		end
		return fail("no_egg")
	end
	if ctx.now < slot.readyAt then
		return fail("not_ready")
	end
	local def = Eggs.types[slot.eggType]
	if not def then
		return fail("bad_egg")
	end
	local id = Eggs.roll(slot.eggType, ctx.rand())
	local b = Buildings.byId[id]
	if not b then
		return fail("bad_roll")
	end
	-- a themed egg hatches ONLY its theme (the tables guarantee it; this refuses a broken table instead of granting)
	if eggTheme(def) ~= themeOf(b) then
		return fail("bad_roll")
	end
	-- commit
	local wasOwned = profile.owned[id] == true
	local stamps = Blueprint.stampsFor(wasOwned, def.starter == true)
	local book = stampKey(b) -- family book for classic buildings, theme book for themed ones
	profile.cradles.slots[cradle] = false
	profile.storage[id] = (profile.storage[id] or 0) + 1
	profile.owned[id] = true
	profile.stamps[book] = (profile.stamps[book] or 0) + stamps
	local frKey = firstRandomKey(def)
	if frKey then
		profile.firstRandomDone[frKey] = true
	end
	local entry = { id = id, wasOwned = wasOwned, stamps = stamps }
	logHatch(profile, slot.eggUid, entry)
	local events = {}
	advanceTutorial(profile, ctx, events)
	local r = hatchResult(entry, false, profile)
	r.eggUid = slot.eggUid
	r.events = events
	return { ok = true, result = r, grant = true }
end

handlers.LoadCradle = function(profile, p, ctx)
	local cradle = p.cradle
	-- M12 B36 (owner change 6): with no `cradle` the server picks the lowest-index free unlocked nest (index order =
	-- left to right from the street; a Ready egg is not free) and refuses `all_busy` when none is; and the egg may be
	-- named by `eggType` (the Inventory row: one egg of that type, the first on the shelf) instead of `eggUid`
	local byType = p.eggUid == nil and type(p.eggType) == "string"
	if cradle == nil then
		for i = 1, profile.cradles.unlocked do
			if not profile.cradles.slots[i] then
				cradle = i
				break
			end
		end
		if cradle == nil then
			return fail("all_busy")
		end
	end
	if not isInt(cradle) or cradle < 1 or cradle > profile.cradles.unlocked then
		return fail("bad_cradle")
	end
	if profile.cradles.slots[cradle] then
		return fail("cradle_busy")
	end
	if type(p.eggUid) ~= "string" and not byType then
		return fail("bad_egg")
	end
	local idx: number? = nil
	for i, e in profile.shelf do
		if (byType and e.eggType == p.eggType) or (not byType and e.eggUid == p.eggUid) then
			idx = i
			break
		end
	end
	if not idx then
		return fail("no_egg")
	end
	local egg = profile.shelf[idx]
	local def = Eggs.types[egg.eggType]
	if not def then
		return fail("bad_egg")
	end
	local frKey = firstRandomKey(def) -- family (classic) or theme (themed eggs); nil for starters
	local firstDone = firstDoneFor(profile, egg.eggType)
	local secs = Eggs.hatchSeconds(egg.eggType, firstDone)
	-- commit
	table.remove(profile.shelf, idx)
	profile.cradles.slots[cradle] = { eggUid = egg.eggUid, eggType = egg.eggType, startedAt = ctx.now, readyAt = ctx.now + secs }
	if frKey then
		profile.firstRandomDone[frKey] = true -- the short first-egg promise is spent on this egg
	end
	local events = {}
	advanceTutorial(profile, ctx, events)
	return { ok = true, result = { readyAt = ctx.now + secs, events = events, cradle = cradle, eggUid = egg.eggUid } } -- M12 B36: which nest, which egg
end

handlers.Place = function(profile, p, ctx)
	if foreignPlot(p, ctx) then
		return fail("not_your_plot")
	end
	local kind, id = p.kind, p.id
	-- pose: free {cx, cz, rot} or legacy {x, z, r} (= the cell-centre pose); never quantized here
	local legacy = not isFreeRequest(p)
	local cx: number, cz: number, rot: number
	if legacy then
		local x, z = p.x, p.z
		local r = if p.r == nil then 0 else p.r
		if not (isInt(x) and isInt(z) and isInt(r)) or r < 0 or r > 3 then
			return fail("bad_cell")
		end
		cx, cz, rot = x + 0.5, z + 0.5, r * 90
	else
		cx, cz, rot = p.cx, p.cz, if p.rot == nil then 0 else p.rot
		if not Footprint.valid(cx, cz, rot) then
			return poseFail("bad_pose", false)
		end
	end
	-- bounds first (old order: bounds before id / storage checks), with the empty plot so overlap is not tested yet
	do
		local inside, why = footprintCheck(profile, if kind == "decor" then "decor" else "building", id, cx, cz, rot, nil, EMPTY_PLOT)
		if not inside then
			return poseFail(why or "bad_pose", legacy)
		end
	end
	if kind == "building" then
		if type(id) ~= "string" or not Buildings.byId[id] then
			return fail("bad_id")
		end
		if (profile.storage[id] or 0) <= 0 then
			return fail("not_in_storage")
		end
	elseif kind == "decor" then
		if not isDecorId(profile, id) then
			return fail("bad_id")
		end
		-- decor must be owned: copies owned minus copies already placed (themes pass: no free decor)
		local owned = if type(profile.decorOwned) == "table" then profile.decorOwned[id] else nil
		if (if type(owned) == "number" then owned else 0) - decorPlacedCount(profile, id) <= 0 then
			return fail("not_owned")
		end
		if #profile.plot.decor >= (if type(Decor.CAP) == "number" then Decor.CAP else DECOR_CAP) then
			return fail("decor_full") -- M15 (W1): the client's ghost says so first (Shared.PlaceCheck, same number)
		end
	else
		return fail("bad_kind")
	end
	do
		local free, why = footprintCheck(profile, kind, id, cx, cz, rot, nil, nil)
		if not free then
			return poseFail(why or "overlap", legacy)
		end
	end
	-- the saved entry: legacy fields always, cx / cz / rot only when not snapped (Footprint.write)
	local entry = Footprint.write({ id = id }, cx, cz, rot)
	local x, z = entry.x, entry.z
	-- commit: income up to now uses the layout as it stood before this change
	local events = {}
	accrue(profile, ctx.now, true, events)
	local joyBefore = joyTotal(profile)
	local grant = false
	if kind == "building" then
		local left = profile.storage[id] - 1
		profile.storage[id] = if left > 0 then left else nil
		table.insert(profile.plot.items, entry)
		-- City Level: only a never-placed id or a new peak of standing buildings adds XP (moves never reach here)
		CityLevel.sanitize(profile.city)
		local firstPlace = not profile.city.distinct[id]
		grant = cityEvents(profile, CityLevel.onPlaced(profile.city, profile.plot.items, id, SharedRef), events)
		-- first placement of this building id in this save (Suburban pass): the client's place_first_<rarity> moment.
		-- Never on Move (own handler), on load, or for a duplicate / re-place (id already in city.distinct).
		if firstPlace and profile.city.distinct[id] then
			table.insert(events, { kind = "first_place", id = id, rarity = Buildings.byId[id].rarity, x = x, z = z, cx = cx, cz = cz, rot = rot })
		end
		-- signature moment: the first Place of this building id in this save, never again (not on Move / load)
		local sig = Buildings.byId[id].signature
		if type(sig) == "string" and not profile.city.signatures[id] then
			profile.city.signatures[id] = true
			table.insert(events, { kind = "signature", id = id, signature = sig, x = x, z = z, cx = cx, cz = cz, rot = rot })
			grant = true
		end
	else
		table.insert(profile.plot.decor, entry)
	end
	grant = afterPlacement(profile, joyBefore, ctx, events) or grant -- M13 B40: a tutorial reward saves at once
	return { ok = true, result = { events = events }, grant = grant }
end

handlers.Move = function(profile, p, ctx)
	if foreignPlot(p, ctx) then
		return fail("not_your_plot")
	end
	-- {fromCx, fromCz, cx, cz, rot} (free) or {fromX, fromZ, x, z, r} (legacy); the two halves may be mixed
	-- (fromX / fromZ with cx / cz is a free request). rot / r omitted = keep the item's current turn.
	local legacy = not isFreeRequest(p)
	local function badShape(): ApplyResult
		return if legacy then fail("bad_cell") else poseFail("bad_pose", false)
	end
	local fromCx: number, fromCz: number
	local fromX: number?, fromZ: number? = nil, nil
	if p.fromCx ~= nil or p.fromCz ~= nil then
		if not (isFinite(p.fromCx) and isFinite(p.fromCz)) then
			return badShape()
		end
		fromCx, fromCz = p.fromCx, p.fromCz
	else
		if not (isInt(p.fromX) and isInt(p.fromZ)) then
			return badShape()
		end
		fromX, fromZ = p.fromX, p.fromZ
		fromCx, fromCz = p.fromX + 0.5, p.fromZ + 0.5
	end
	local destFree = p.cx ~= nil or p.cz ~= nil or p.rot ~= nil
	local cx: number, cz: number
	if destFree then
		if not (isFinite(p.cx) and isFinite(p.cz)) then
			return badShape()
		end
		cx, cz = p.cx, p.cz
	else
		if not (isInt(p.x) and isInt(p.z)) then
			return badShape()
		end
		cx, cz = p.x + 0.5, p.z + 0.5
	end
	if legacy and (not inBounds(profile, fromX :: number, fromZ :: number) or not inBounds(profile, p.x, p.z)) then
		return fail("out_of_bounds") -- old order: cell bounds before the lookup
	end
	local kind, idx = findItem(profile, fromCx, fromCz, fromX, fromZ)
	if not kind or not idx then
		return fail("nothing_there")
	end
	local list = if kind == "building" then profile.plot.items else profile.plot.decor
	local entry = list[idx]
	-- QA-A bug 2: an optional id (and kind) names WHICH item the request means; a different item now at that pose is
	-- refused (a stale Move / Undo never moves another building). No id = the old pose-only address (legacy).
	if (p.id ~= nil and p.id ~= entry.id) or (p.kind ~= nil and p.kind ~= kind) then
		return fail("wrong_item")
	end
	local _, _, keepRot = Footprint.pose(entry)
	local rot: number
	if destFree then
		rot = if p.rot == nil then keepRot else p.rot
	elseif p.r == nil then
		rot = keepRot
	else
		if not isInt(p.r) or p.r < 0 or p.r > 3 then
			return badShape()
		end
		rot = p.r * 90
	end
	if not Footprint.valid(cx, cz, rot) then
		return poseFail("bad_pose", legacy)
	end
	-- the moved item itself is ignored (rotate / nudge in place)
	local ok, why = footprintCheck(profile, kind, entry.id, cx, cz, rot, entry, nil)
	if not ok then
		return poseFail(why or "overlap", legacy)
	end
	-- commit: income up to now uses the layout as it stood before this move. Only the pose changes: same entry, same id,
	-- same list (ownership, storage, City XP, first_place, signatures untouched).
	local events = {}
	accrue(profile, ctx.now, true, events)
	local joyBefore = joyTotal(profile)
	Footprint.write(entry, cx, cz, rot)
	afterPlacement(profile, joyBefore, ctx, events) -- no City XP, no signature: a move is never a placement
	return { ok = true, result = { events = events } }
end

handlers.Store = function(profile, p, ctx)
	if foreignPlot(p, ctx) then
		return fail("not_your_plot")
	end
	-- {fromCx, fromCz} or {cx, cz} (free: exact pose) or legacy {x, z} (cell)
	local kind: string?, idx: number?
	if isFreeRequest(p) then
		local cx = if p.fromCx ~= nil then p.fromCx else p.cx
		local cz = if p.fromCz ~= nil then p.fromCz else p.cz
		if not (isFinite(cx) and isFinite(cz)) then
			return poseFail("bad_pose", false)
		end
		kind, idx = findItem(profile, cx, cz, nil, nil)
	else
		local x, z = p.x, p.z
		if not (isInt(x) and isInt(z)) then
			return fail("bad_cell")
		end
		if not inBounds(profile, x, z) then
			return fail("out_of_bounds")
		end
		kind, idx = findItem(profile, x + 0.5, z + 0.5, x, z)
	end
	if not kind or not idx then
		return fail("nothing_there")
	end
	-- QA-A bug 2: optional id / kind, as in Move
	local stored = if kind == "building" then profile.plot.items[idx] else profile.plot.decor[idx]
	if (p.id ~= nil and p.id ~= stored.id) or (p.kind ~= nil and p.kind ~= kind) then
		return fail("wrong_item")
	end
	-- commit: the stored building earned up to now, nothing after. A stored decor stays in decorOwned, so it is back
	-- in the inventory (owned - placed). City XP never goes down.
	local events = {}
	accrue(profile, ctx.now, true, events)
	local joyBefore = joyTotal(profile)
	if kind == "building" then
		local entry = table.remove(profile.plot.items, idx)
		profile.storage[entry.id] = (profile.storage[entry.id] or 0) + 1
	else
		table.remove(profile.plot.decor, idx)
	end
	afterPlacement(profile, joyBefore, ctx, events)
	return { ok = true, result = { events = events } }
end

handlers.ClaimWish = function(profile, p, ctx)
	local fam, uid = p.family, p.uid
	if not isFamily(fam) or type(uid) ~= "string" then
		return fail("bad_wish")
	end
	local slot = profile.wishes[fam]
	local idx: number? = nil
	for i, w in slot.list do
		if w.uid == uid then
			idx = i
			break
		end
	end
	if not idx then
		return fail("no_wish")
	end
	local wish = slot.list[idx]
	if not Wishes.isSatisfied(wish, view(profile), nil) then
		return fail("not_satisfied")
	end
	-- commit: wishes pay coins only (never an egg), so a full shelf no longer blocks a claim
	local wasAtCap = #slot.list >= Config.WISH_SLOT_CAP
	-- M14 P3 S2 (F2 review F6): everything that can throw runs before the goal leaves the list (a throw keeps the goal)
	local reward = wishReward(profile, wish)
	local restartRefill = profile.tutorial.done and (wasAtCap or slot.nextRefillAt <= 0)
	table.remove(slot.list, idx)
	if restartRefill then
		slot.nextRefillAt = ctx.now + Config.WISH_REFILL_SECONDS
	end
	local paid = credit(profile, reward)
	-- M14 P3 S1 (contract 4.1.2): every claimed goal also pays Tuning.WISH_GEMS earned gems and is counted
	local gemsPaid = creditGems(profile, Tuning.WISH_GEMS)
	profile.goalsClaimed = (if isCoins(profile.goalsClaimed) then profile.goalsClaimed else 0) + 1
	local events = {}
	advanceTutorial(profile, ctx, events)
	return {
		ok = true,
		result = {
			coinsAdded = paid, coins = profile.coins, kind = wish.kind, events = events,
			gemsAdded = gemsPaid, gems = profile.gems, goalsClaimed = profile.goalsClaimed, -- M14 P3 S1
		},
		grant = true,
	}
end

-- Buy one egg at the shop. payload {key | family, price, nonce?} (key = the Tuning.SHOP row: "Suburban", "Contemporary",
-- ...; `family` is the old name of the same field). The nonce is NOT handled here: Game keeps a per-player memory of
-- recent nonces (Rules.newNonceMemory) and answers a repeat with the first reply, before calling apply.
-- Free-build pass: a retired / stale row key ("Green" .. "Shop", "Garden" .. "Seaside", incl. "Modern") is refused with
-- "egg_retired" (result = {key, retired = true}) and nothing charged; it is NEVER mapped onto a new row (no "Modern" ->
-- "Contemporary" by name). A Tuning row that names a retired or starter egg is refused the same way.
local RETIRED_ROW_FALLBACK: { [string]: boolean } = {
	Green = true, Home = true, Shop = true, Garden = true, Cottage = true, Market = true,
	Storybook = true, WildWest = true, Modern = true, Seaside = true,
}
local function isRetiredRow(key: any): boolean
	if type(key) ~= "string" then
		return false
	end
	if type(Shop.isRetiredKey) == "function" and Shop.isRetiredKey(key) then
		return true
	end
	-- a key Tuning still sells is never "retired" here unless Shop says so; the fallback list covers an older Shop module
	return RETIRED_ROW_FALLBACK[key] == true and Shop.resolveKey(key, Tuning) == nil
end
handlers.BuyEgg = function(profile, p, ctx)
	local raw = if p.key ~= nil then p.key else p.family
	if isRetiredRow(raw) then
		return { ok = false, err = "egg_retired", result = { key = raw, retired = true } }
	end
	local fam = Shop.resolveKey(raw, Tuning) or raw
	local row = if type(fam) == "string" and type(Tuning.SHOP) == "table" then Tuning.SHOP[fam] else nil
	if type(row) == "table" and type(row.egg) == "string" and (Eggs.isRetired(row.egg) or Eggs.isStarter(row.egg)) then
		return { ok = false, err = "egg_retired", result = { key = fam, retired = true } }
	end
	local ok, err = Shop.canBuy(profile, fam, ctx.now, #profile.shelf, Tuning, Config)
	if not ok then
		if err == "not_enough_coins" then
			-- M1: result {need, have, price, key} (Shop.priceFor = the price canBuy just compared against)
			local okP, price = pcall(Shop.priceFor, profile, fam, Tuning)
			if okP and type(price) == "number" then
				return failShort("not_enough_coins", price, profile.coins, { price = price, key = fam })
			end
		elseif err == "not_enough_gems" then
			-- M14 P3 S1: result {need, have, price, currency = "gems", key} (need / have / price in gems)
			local okP, price = pcall(Shop.priceFor, profile, fam, Tuning)
			if okP and type(price) == "number" then
				return failShort("not_enough_gems", price, Shop.readGems(profile), { price = price, currency = "gems", key = fam })
			end
		end
		return fail(err or "bad_family")
	end
	local count = profile.shop and profile.shop.count and profile.shop.count[fam] or 0
	local price = Shop.price(fam, count, Tuning)
	-- M14 P3 S1: a gem row is bought only with the gem price the client showed in `gems` (payload.price is ignored for it,
	-- so a stale coin price or an older client that knows nothing of gems is refused price_changed and charged nothing);
	-- a coin row keeps `price` exactly as before and never reads `gems`.
	local currency = Shop.currency(fam, Tuning)
	if currency == "gems" then
		if p.gems ~= price then
			return { ok = false, err = "price_changed", result = { price = price, currency = "gems", family = fam, key = fam } }
		end
	elseif p.price ~= price then
		-- the client showed another price (stale state): nothing charged, here is the real one
		return { ok = false, err = "price_changed", result = { price = price, family = fam } }
	end
	local eggType = Tuning.SHOP[fam].egg
	if type(eggType) ~= "string" or not Eggs.types[eggType] then
		return fail("bad_family")
	end
	-- commit (Shop.applyPurchase re-checks, charges coins and records the allowance / lifetime count)
	local charged = Shop.applyPurchase(profile, fam, ctx.now, Tuning)
	local eggUid = ctx.newUid()
	table.insert(profile.shelf, { eggUid = eggUid, eggType = eggType })
	local events = {}
	advanceTutorial(profile, ctx, events)
	return {
		ok = true,
		result = {
			eggUid = eggUid, eggType = eggType, family = fam, key = fam, price = charged, coins = profile.coins, events = events,
			nextPrice = Shop.priceFor(profile, fam, Tuning),
			currency = currency, gems = Shop.readGems(profile), -- M14 P3 S1: price / nextPrice are in `currency`; gems = balance after
		},
		grant = true,
	}
end

-- payload {book, id} (book = "Home" | "Green" | "Shop" | a theme id). The old shape {family, id} still works for the
-- classic books (`theme` is accepted as an alias of `book`). The building must belong to that book (Blueprint.bookOf):
-- a themed Home is never pickable from the classic Home book. Cost: Blueprint.costFor (classic 24; themed by rarity).
-- Suburban pass: a classic theme id is an alias of its family book (book = "garden" pays from stamps.Green).
handlers.BlueprintPick = function(profile, p, ctx)
	local rawBook = p.book or p.theme or p.family
	local id = p.id
	if not Blueprint.isBook(rawBook) or type(id) ~= "string" then
		return fail("bad_pick")
	end
	local book = if type(Blueprint.canonicalBook) == "function" then Blueprint.canonicalBook(rawBook) else rawBook
	local b = Buildings.byId[id]
	if not b or Blueprint.bookOf(id) ~= book then
		return fail("bad_pick")
	end
	local cost = Blueprint.costFor(id, Tuning)
	if type(cost) ~= "number" then
		return fail("bad_pick") -- a rarity Tuning does not price is never free
	end
	local have = profile.stamps[book] or 0
	if not isFinite(have) or have < cost then
		return failShort("not_enough_stamps", cost, have, { cost = cost, book = book }) -- M1: {need, have, cost, book}
	end
	-- commit
	profile.stamps[book] = have - cost
	profile.storage[id] = (profile.storage[id] or 0) + 1
	profile.owned[id] = true
	return { ok = true, result = { buildingId = id, book = book, cost = cost, stampsLeft = profile.stamps[book] }, grant = true }
end

-- M13P2 B51 (P5) BuyDecor ------------------------------------------------------------------------------------------
-- The Garden Stall: one decor copy for earned coins. payload {id, price, nonce?}. Same order as BuyEgg where it applies:
-- a known shop id (Tuning.DECOR_SHOP and Decor.byId; `path`, a building id or anything else: "bad_id"), enough coins
-- ("not_enough_coins" with {need, have, price, id}), then the shown price must equal the server's ("price_changed" with
-- {price, id}, nothing charged). No stock, limit or shelf. Commit: coins -= price, decorOwned[id] += 1 (decorOwned
-- counts placed copies too). The nonce is Game's, exactly as BuyEgg (Rules.NONCE_ACTIONS).
local function decorShopPrice(id: any): number?
	for _, row in (if type(Tuning.DECOR_SHOP) == "table" then Tuning.DECOR_SHOP else {}) do
		if row.id == id then
			return row.price
		end
	end
	return nil
end
handlers.BuyDecor = function(profile, p, ctx)
	local id = p.id
	local price = if type(id) == "string" and Decor.byId[id] ~= nil then decorShopPrice(id) else nil
	if price == nil then
		return fail("bad_id")
	end
	local coins = profile.coins
	if not isCoins(coins) or coins < price then
		return failShort("not_enough_coins", price, coins, { price = price, id = id })
	end
	if p.price ~= price then
		return { ok = false, err = "price_changed", result = { price = price, id = id } }
	end
	-- commit (spending never lowers lifetimeCoins)
	profile.coins = coins - price
	if type(profile.decorOwned) ~= "table" then
		profile.decorOwned = {}
	end
	profile.decorOwned[id] = Decor.ownedCount(profile.decorOwned, id) + 1
	return { ok = true, result = { id = id, price = price, coins = profile.coins, owned = profile.decorOwned[id] }, grant = true }
end

-- publicState.decorShop: { {id, name, price, owned, group}, ... } in Tuning.DECOR_SHOP order (owned = decorOwned, placed
-- included; group = Decor's group, the stall's tab: M14 P4 DC1)
local function decorShopView(profile: Profile): { any }
	local out = {}
	for _, row in (if type(Tuning.DECOR_SHOP) == "table" then Tuning.DECOR_SHOP else {}) do
		local d = Decor.byId[row.id]
		if d then
			table.insert(out, { id = row.id, name = d.name, price = row.price, owned = Decor.ownedCount(profile.decorOwned, row.id),
				group = d.group })
		end
	end
	return out
end
Rules.decorShopView = decorShopView
-- M13P2 B51 end -----------------------------------------------------------------------------------------------------

-- Buy the next land level. payload {level, price, nonce?}. Same semantics as BuyEgg: Land.canBuy errors first
-- ("max_level", "not_next_level", "not_enough_coins"), then the client-shown price must equal the server price
-- (else "price_changed" with {price, level}, nothing charged). Coins are charged once (Land.applyPurchase), the plot
-- grows (bounds from the new level), City XP for the level; grant = true (Game saves at once). The nonce is handled by
-- Game exactly like BuyEgg (Rules.newNonceMemory).
handlers.BuyLand = function(profile, p, ctx)
	local level = p.level
	local ok, err = Land.canBuy(profile, level, Tuning)
	if not ok then
		if err == "not_enough_coins" then
			local price = Land.price(level, Tuning) -- M1: {need, have, price, level}
			if type(price) == "number" then
				return failShort("not_enough_coins", price, profile.coins, { price = price, level = level })
			end
		end
		return fail(err or "not_next_level")
	end
	local price = Land.price(level, Tuning)
	if price == nil then
		return fail("not_next_level")
	end
	if p.price ~= price then
		return { ok = false, err = "price_changed", result = { price = price, level = level } }
	end
	-- commit (spending never lowers lifetimeCoins; buying land changes no layout, so no accrue is needed)
	local charged = Land.applyPurchase(profile, level, Tuning)
	local events = {}
	table.insert(events, { kind = "land", level = level, gain = Land.gain(level, Tuning) })
	cityEvents(profile, CityLevel.onLand(profile.city, level), events)
	return {
		ok = true,
		result = {
			level = level, price = charged, coins = profile.coins, gain = Land.gain(level, Tuning),
			bounds = Land.bounds(level, Tuning), events = events,
		},
		grant = true,
	}
end

-- M13P3 B70: the Charter (player name of a rebirth, R13-27; contract M13_PART3 4B). ---------------------------------
-- The wall tier a profile has earned: min(rebirths, #Walls.TIERS), nil at 0 (Game sets the plot attribute WallTier).
function Rules.wallTier(profile: Profile): number?
	local n = if isCoins(profile.rebirths) then profile.rebirths else 0
	return if n >= 1 then math.min(n, #Walls.TIERS) else nil
end

-- THE plan: publicState.charter and the Charter action both read it, so the preview cannot drift from the result.
-- -> { next, fee, coins, coinsAfter, canAfford, unlocks = { rows, wallTier, wallName }, rewardGems }. next / fee / wallTier /
-- wallName are nil when no Charter is left (rebirths >= #REBIRTH_FEES, old profiles at 4 too); coinsAfter = coins - fee
-- only when canAfford. rows = Tuning.SHOP keys whose `rebirths` is `next`, in SHOP_LADDER order, then "Void" when it opens.
-- lead (Q30 F1; owner: "don't enable a live Charter"): Game.start sets this false outside the local place (PlaceId 0).
-- Closed = no next Charter for anyone: nothing is offered (publicState.charter.next = nil) and the action refuses.
Rules.CHARTER_OPEN = true
function Rules.charterPlan(profile: Profile): any
	local n = if isCoins(profile.rebirths) then profile.rebirths else 0
	local coins = if isFinite(profile.coins) then profile.coins else 0
	local fee = if Rules.CHARTER_OPEN then (Tuning.REBIRTH_FEES or {})[n + 1] else nil
	if not isFinite(fee) then
		return { coins = coins, canAfford = false, unlocks = { rows = {} } } -- rewardGems nil: no next Rebirth
	end
	local nxt = n + 1
	local rows = {}
	for _, k in Tuning.SHOP_LADDER or {} do
		if Tuning.SHOP[k] and Tuning.SHOP[k].rebirths == nxt then
			table.insert(rows, k)
		end
	end
	if Tuning.SHOP.Void and Tuning.SHOP.Void.rebirths == nxt then
		table.insert(rows, "Void")
	end
	local wt = math.min(nxt, #Walls.TIERS)
	local can = coins >= fee
	return {
		next = nxt, fee = fee, coins = coins, coinsAfter = if can then coins - fee else nil, canAfford = can,
		unlocks = { rows = rows, wallTier = wt, wallName = Walls.TIERS[wt].name },
		rewardGems = nextRebirthGems(profile), -- M14 P3 S1: gems this Rebirth pays when signed (0 when already paid)
	}
end

-- Sign the next Charter. payload {charter = the number the player saw, nonce}. Refusals (nothing charged): charter_max
-- (none left), charter_stale (charter ~= rebirths + 1), not_enough_coins {need, have, fee, charter}. Charges exactly
-- charterPlan(profile).fee; changes only coins and rebirths, then (M14 P3 S1) Rules.payRebirthGems pays the Rebirth's
-- gems once (gems, gemsEarned, migrations.gemsRebirths; = plan.rewardGems). Nonce replay: Game, like BuyLand
-- (Rules.NONCE_ACTIONS).
handlers.Charter = function(profile, p, ctx)
	local plan = Rules.charterPlan(profile)
	if plan.next == nil then
		return fail("charter_max")
	end
	if p.charter ~= plan.next then
		return fail("charter_stale")
	end
	if not plan.canAfford then
		return failShort("not_enough_coins", plan.fee, plan.coins, { fee = plan.fee, charter = plan.next })
	end
	profile.coins = plan.coinsAfter
	profile.rebirths = plan.next
	local gemsPaid = Rules.payRebirthGems(profile) -- M14 P3 S1: the one payer (contract 5b)
	return {
		ok = true,
		result = { charter = plan.next, fee = plan.fee, coins = profile.coins, gemsAdded = gemsPaid, gems = profile.gems },
		grant = true,
	}
end
-- M13P3 B70 end ----------------------------------------------------------------------------------------------------

-- Sender-side validation only; Game increments the TARGET's guestbook via Rules.addReaction (and applies the
-- 1-per-3-s limit, which needs a wall clock). Target: another player in this server (any id sign).
handlers.React = function(profile, p, ctx)
	if type(p.kind) ~= "string" or not REACTIONS[p.kind] then
		return fail("bad_kind")
	end
	if not isVisitTarget(p.targetUserId, ctx) then
		return fail("bad_target")
	end
	return { ok = true, result = { kind = p.kind, targetUserId = p.targetUserId } }
end

-- Go somewhere: "home" (own plot), a fixed place ("shop" = the egg shop plaza, "plaza" = the leaderboard plaza) or
-- another player in this server (any id sign: Studio Local Server ids are negative).
-- Validation only (no profile change); Game moves the character there.
handlers.Visit = function(profile, p, ctx)
	local target = p.target
	if target == "home" or (type(target) == "string" and PLACES[target]) then
		if target == "santa" and not (Events ~= nil and Events.active("snowfall", ctx.now, Tuning)) then
			return fail("bad_target") -- no snow, no Santa ("Not here now. Pick another place")
		end
		return { ok = true, result = { target = target } }
	end
	if not isVisitTarget(target, ctx) then
		return fail("bad_target")
	end
	return { ok = true, result = { target = target } }
end

handlers.SetSetting = function(profile, p, ctx)
	if p.key == "reducedMotion" and type(p.value) == "boolean" then
		profile.settings.reducedMotion = p.value
		return { ok = true }
	end
	if p.key == "sounds" and type(p.value) == "boolean" then -- M13P3 B61: the Sounds switch (missing reads true)
		profile.settings.sounds = p.value
		return { ok = true }
	end
	return fail("bad_setting")
end

handlers.TutorialAck = function(profile, p, ctx)
	if type(p.step) ~= "string" or p.step ~= profile.tutorial.step or not INFO_STEPS[p.step] then
		return fail("bad_step")
	end
	local events = {}
	local nextStep = TUTORIAL_STEPS[stepIndex(p.step) + 1] or "done"
	profile.tutorial.step = nextStep
	table.insert(events, { kind = "tutorial_step", step = nextStep })
	onEnterStep(profile, nextStep, ctx, events)
	return { ok = true, result = { events = events } }
end

-- M13P2 B54: player roads (contract P8). payload {cells = {{x, z}, ...} (1 to ROAD_MAX_CELLS), nonce}. All or nothing:
-- every cell must pass Footprint.roadCheck (whole cell of the Roads frame, on bought land, and for laying under no
-- building / decor footprint), else the whole request is refused with the worst code (bad_cells, then out_of_land, then
-- road_blocked) and nothing changes. Cells already in the wanted state are fine. Free and cosmetic: coins, income, XP,
-- goals and stamps never change. result = {roads (the saved string or nil), changed = {{x, z}} actually flipped, count}.
local ROAD_MAX_CELLS = 64
Rules.ROAD_MAX_CELLS = ROAD_MAX_CELLS
local ROAD_RANK = { bad_cells = 1, out_of_land = 2, road_blocked = 3 }
local function roadStroke(profile: Profile, p: any, ctx: Ctx, erase: boolean): ApplyResult
	if foreignPlot(p, ctx) then
		return fail("not_your_plot")
	end
	local cells = p.cells
	if type(cells) ~= "table" then
		return fail("bad_cells")
	end
	local n = 0
	for k, c in cells do
		n += 1
		if not (isInt(k) and type(c) == "table" and isInt(c[1]) and isInt(c[2])) then
			return fail("bad_cells")
		end
	end
	if n < 1 or n > ROAD_MAX_CELLS or n ~= #cells then
		return fail("bad_cells")
	end
	local bounds = Land.bounds(landLevel(profile), Tuning)
	local worst: string? = nil
	for _, c in cells do
		local ok, code = Footprint.roadCheck(profile.plot, c[1], c[2], bounds, erase)
		if not ok and (worst == nil or ROAD_RANK[code :: string] < ROAD_RANK[worst :: string]) then
			worst = code
		end
	end
	if worst then
		return { ok = false, err = worst, result = { reason = worst } }
	end
	if not Roads.valid(profile.plot.roads) then
		return fail("bad_cells") -- M14 P1: never overwrite a roads string this build cannot read (existing reply code)
	end
	local set = Roads.decode(profile.plot.roads)
	local changed = {}
	for _, c in cells do
		local i = Roads.index(c[1], c[2]) :: number
		if (set[i] == true) == erase then
			set[i] = if erase then nil else true
			table.insert(changed, { c[1], c[2] })
		end
	end
	profile.plot.roads = Roads.encode(set) -- nil when no road is left: the save looks like an old one
	return { ok = true, result = { roads = profile.plot.roads, changed = changed, count = Roads.count(set) } }
end
handlers.LayRoad = function(profile, p, ctx)
	return roadStroke(profile, p, ctx, false)
end
handlers.EraseRoad = function(profile, p, ctx)
	return roadStroke(profile, p, ctx, true)
end

function Rules.apply(profile: Profile, action: string, payload: any, ctx: Ctx): ApplyResult
	local h = handlers[action]
	if not h then
		return fail("bad_action")
	end
	if type(payload) ~= "table" then
		return fail("bad_payload")
	end
	return h(profile, payload, ctx)
end

-- public state ---------------------------------------------------------------------------------

-- shelf eggs with their family and the hatch time loading them NOW would take (first random egg of a family: 60 s)
local function shelfView(profile: Profile): { any }
	local out = {}
	for _, e in profile.shelf do
		local def = Eggs.types[e.eggType]
		local fam = eggFamily(e.eggType)
		table.insert(out, {
			eggUid = e.eggUid,
			eggType = e.eggType,
			family = fam, -- nil for themed eggs (they hatch three families)
			theme = if def then eggTheme(def) else nil,
			hatchSeconds = if def then Eggs.hatchSeconds(e.eggType, firstDoneFor(profile, e.eggType)) else 0,
			-- free-build pass: the egg's own name ("Modern Avenue egg" for the old modern) and whether it is retired
			name = Eggs.nameOf(e.eggType),
			retired = Eggs.isRetired(e.eggType),
		})
	end
	return out
end

-- Inventory (themes pass, for the Inventory menu): buildings in storage with their catalogue fields (catalogue order,
-- unknown ids last), decor available to place (owned - placed) with the owned / placed counts.
local function inventoryView(profile: Profile, shelf: { any }): any
	local buildings = {}
	local listed: { [string]: boolean } = {}
	local function addBuilding(id: string, n: any)
		if type(n) == "number" and n > 0 then
			local b = Buildings.byId[id]
			table.insert(buildings, {
				id = id, count = n, theme = if b then themeOf(b) else nil, family = b and b.family, rarity = b and b.rarity,
			})
		end
		listed[id] = true
	end
	for _, id in Buildings.order or {} do
		addBuilding(id, profile.storage[id])
	end
	local rest = {}
	for id in profile.storage do
		if not listed[id] then
			table.insert(rest, id)
		end
	end
	table.sort(rest)
	for _, id in rest do
		addBuilding(id, profile.storage[id])
	end
	local decor = {}
	local ids = {}
	for id, n in (if type(profile.decorOwned) == "table" then profile.decorOwned else {}) do
		if type(n) == "number" and n > 0 then
			table.insert(ids, id)
		end
	end
	table.sort(ids)
	for _, id in ids do
		local owned = profile.decorOwned[id]
		local placed = decorPlacedCount(profile, id)
		table.insert(decor, { id = id, count = math.max(0, owned - placed), owned = owned, placed = placed })
	end
	return { eggs = shelf, buildings = buildings, decor = decor }
end

-- Free-build pass: does the player hold anything of this theme? A building owned / stored / placed, a stamp in its book,
-- or an egg of it on the shelf or in a cradle. Retired themes and books show only then (never anything taken away).
local function holdsTheme(profile: Profile, theme: string): boolean
	local owned = if type(profile.owned) == "table" then profile.owned else {}
	local storage = if type(profile.storage) == "table" then profile.storage else {}
	for _, id in Buildings.byTheme[theme] or {} do
		local n = storage[id]
		if owned[id] == true or (type(n) == "number" and n > 0) then
			return true
		end
	end
	for _, it in profile.plot.items do
		local b = type(it) == "table" and Buildings.byId[it.id]
		if b and b.theme == theme then
			return true
		end
	end
	local book = Blueprint.canonicalBook(theme)
	local st = if book and type(profile.stamps) == "table" then profile.stamps[book] else nil
	if isFinite(st) and st > 0 then
		return true
	end
	for _, e in profile.shelf do
		if type(e) == "table" and Eggs.themeOf(e.eggType) == theme then
			return true
		end
	end
	for _, s in profile.cradles.slots do
		if type(s) == "table" and Eggs.themeOf(s.eggType) == theme then
			return true
		end
	end
	return false
end

-- Book display order: the active eight (Blueprint.ACTIVE_BOOKS, ladder order), then the retired ones, then any other
-- book Blueprint.BOOKS knows (a future book is listed, never dropped).
local function bookOrder(): { string }
	local out: { string } = {}
	local seen: { [string]: boolean } = {}
	for _, list in { Blueprint.ACTIVE_BOOKS or {}, Blueprint.RETIRED_BOOKS or {}, Blueprint.BOOKS } do
		for _, book in list do
			if not seen[book] then
				seen[book] = true
				table.insert(out, book)
			end
		end
	end
	return out
end

-- Blueprint books (classic family books + one per theme): stamps and the price of every pick. Suburban pass: each book
-- also names its theme (Green -> garden, "Garden Park") and the cheapest pick still missing ({id, cost, rarity} or nil).
-- Free-build pass: active books first (ladder order), each always listed; a retired book (retired = true) is listed
-- when the player holds anything of its theme (holdsTheme: stamps included), so saved stamps stay visible and spendable.
-- M10 (A25): a seasonal book (Buildings.EVENT_THEMES; christmas) is listed while its event is on (Events.active at
-- `now`) or when the player holds anything of its theme (holdsTheme: eggs included); never otherwise.
local function booksView(profile: Profile, now: number): { any }
	local out = {}
	for _, book in bookOrder() do
		local retired = type(Blueprint.isRetiredBook) == "function" and Blueprint.isRetiredBook(book) == true
		local bookTheme = if type(Blueprint.themeOfBook) == "function" then Blueprint.themeOfBook(book) else book
		if table.find(Buildings.EVENT_THEMES or {}, bookTheme) then
			-- M10 (lead, A28 bug): holdsTheme, like a retired book, so a held Christmas egg also lists the book (its odds
			-- showed nowhere off-season for a player with an egg but no Christmas building)
			if not (Events ~= nil and Events.active(bookTheme, now, Tuning)) and not holdsTheme(profile, bookTheme) then
				continue
			end
		elseif retired and not holdsTheme(profile, bookTheme or book) then
			continue
		end
		local picks = {}
		for _, id in Blueprint.idsInBook(book) do
			local b = Buildings.byId[id]
			table.insert(picks, { id = id, rarity = b and b.rarity, cost = Blueprint.costFor(id, Tuning) })
		end
		local theme = if type(Blueprint.themeOfBook) == "function" then Blueprint.themeOfBook(book) else book
		table.insert(out, {
			book = book,
			kind = if isFamily(book) then "family" else "theme",
			theme = theme,
			name = if theme and type(Buildings.themeName) == "function" then Buildings.themeName(theme) else book,
			stamps = profile.stamps[book] or 0,
			picks = picks,
			cheapestMissing = if type(Blueprint.cheapestMissing) == "function" then Blueprint.cheapestMissing(book, profile.owned, Tuning) else nil,
			retired = retired, -- free-build pass: an old shop theme's book (still valid, still spendable)
		})
	end
	return out
end

-- The themes publicState.collection lists, in display order: every active theme (Buildings.THEMES, ladder order), then
-- each retired theme (Buildings.RETIRED_THEMES) the player holds anything of, then each seasonal theme (EVENT_THEMES,
-- M10) the player holds anything of. Buildings.ALL_THEMES = THEMES + RETIRED + EVENT.
local function collectionThemes(profile: Profile): { string }
	local out: { string } = {}
	local active: { [string]: boolean } = {}
	for _, th in Buildings.THEMES do
		if th ~= "classic" then
			active[th] = true
			table.insert(out, th)
		end
	end
	for _, th in Buildings.ALL_THEMES or Buildings.THEMES do
		if th ~= "classic" and not active[th] and holdsTheme(profile, th) then
			table.insert(out, th)
		end
	end
	return out
end

-- publicState.collection: [theme] = {theme, name, have, total, tiers = {{rarity, have, total, done}}, retired, rank} for
-- the themes of collectionThemes (rank = display position; publicState.collectionOrder lists the same ids in order).
local function collectionView(profile: Profile, order: { string }): any
	local out = {}
	for i, th in order do
		local c = collectionOf(profile, th)
		c.retired = type(Buildings.isRetiredTheme) == "function" and Buildings.isRetiredTheme(th) == true
		c.rank = i
		out[th] = c
	end
	return out
end

-- Shop.view plus, per offer, the hatch time an egg bought now would take once warmed (the first random egg of a
-- family hatches in FIRST_RANDOM_HATCH_SECONDS), so the shop panel never promises the wrong time.
local function shopView(profile: Profile, now: number): any
	local view = Shop.view(profile, now, Tuning)
	for _, o in (if type(view) == "table" and type(view.offers) == "table" then view.offers else {}) do
		if type(o) == "table" and Eggs.types[o.egg] then
			-- keyed by the EGG (family or theme), not by the shop row name ("WildWest" is a row, "wildwest" the key)
			o.hatchSeconds = Eggs.hatchSeconds(o.egg, firstDoneFor(profile, o.egg))
			o.theme = eggTheme(Eggs.types[o.egg])
		end
	end
	return view
end

-- M14 P3 S1 (contract 4.1.5): what the "not enough gems" card says, from this profile now (pure; publicState.gemSources).
-- { goalsReady = goals that can be claimed right now (satisfied), gemsPerGoal = Tuning.WISH_GEMS,
--   gemsReady = goalsReady * gemsPerGoal, nextGoalAt = the earliest server time a goal slot refills (nil when no slot's
--   timer runs: every slot full, or the tutorial not done), nextRebirth = the next Rebirth's number (nil when none is
--   offered), nextRebirthGems = what it pays (nil when none is offered) }.
function Rules.gemSources(profile: Profile, now: number): any
	local per = if isCoins(Tuning.WISH_GEMS) then Tuning.WISH_GEMS else 0
	local ready = 0
	local nextAt: number? = nil
	local v = view(profile)
	for _, fam in FAMILIES do
		local slot = profile.wishes[fam]
		for _, w in slot.list do
			if Wishes.isSatisfied(w, v, nil) == true then
				ready += 1
			end
		end
		local t = slot.nextRefillAt
		if profile.tutorial.done and isFinite(t) and t > 0 and (nextAt == nil or t < nextAt) then
			nextAt = t
		end
	end
	local plan = Rules.charterPlan(profile)
	return {
		goalsReady = ready, gemsPerGoal = per, gemsReady = ready * per, nextGoalAt = nextAt,
		nextRebirth = plan.next, nextRebirthGems = plan.rewardGems,
	}
end

function Rules.publicState(profile: Profile, now: number, extra: any?): any
	-- Neighbor Likes (stars per item + their sum) stay as local feedback; the progress number is the City Level
	local joy = Joy.compute(profile.plot.items)
	local city = CityLevel.progress(profile.city)
	local slots = {}
	for i = 1, Config.CRADLES_MAX do
		local s = profile.cradles.slots[i]
		slots[i] = if s
			then {
				eggUid = s.eggUid, eggType = s.eggType, family = eggFamily(s.eggType),
				theme = if Eggs.types[s.eggType] then eggTheme(Eggs.types[s.eggType]) else nil,
				name = Eggs.nameOf(s.eggType), retired = Eggs.isRetired(s.eggType),
				startedAt = s.startedAt, readyAt = s.readyAt,
			}
			else false
	end
	local v = view(profile)
	local wishes = {}
	for _, fam in FAMILIES do
		local slot = profile.wishes[fam]
		local list = {}
		for _, w in slot.list do
			local d = Wishes.describe(w)
			local wp = w.params or {}
			table.insert(list, {
				uid = w.uid,
				kind = w.kind,
				text = d and d.text or "",
				icon = d and d.icon or "",
				satisfied = Wishes.isSatisfied(w, v, nil) == true,
				tutorial = w.tutorial == true,
				-- structured fields for icons (plain values; nil when the kind has none)
				family = wp.family, -- neighbor: target family
				building = wp.building, -- neighbor / decor: the building the wish is about
				decor = wp.decor, -- decor: which free decor (old saves only)
				count = wp.count, -- decor: how many / place_more: how many more
				joy = wp.joy, -- joy (old saves only): Neighbor Likes target
				near = wp.near, -- pair: the family it must stand next to (family = the one to place)
				level = wp.level, -- city_level: the City Level to reach
				target = if type(wp.target) == "number" then wp.target else nil, -- place_more: buildings standing
				-- coins paid on claim (wishes never pay eggs; M13 B40 D9); M14 P3 S1: + the gems every claim pays
				reward = { coins = wishReward(profile, w), gems = Tuning.WISH_GEMS },
			})
		end
		wishes[fam] = { list = list, nextRefillAt = slot.nextRefillAt }
	end
	local odds = {}
	for eggType in Eggs.types do
		odds[eggType] = deepCopy(Eggs.odds(eggType))
	end
	local shelf = shelfView(profile)
	local collectionOrder = collectionThemes(profile)
	return {
		now = now,
		tutorial = deepCopy(profile.tutorial),
		items = deepCopy(profile.plot.items),
		decor = deepCopy(profile.plot.decor),
		storage = deepCopy(profile.storage),
		owned = deepCopy(profile.owned),
		cradles = { unlocked = profile.cradles.unlocked, slots = slots },
		shelf = shelf,
		stamps = deepCopy(profile.stamps), -- family books + theme books (wildwest / modern)
		wishes = wishes,
		goals = deepCopy(profile.goals),
		-- joy.total = the Neighbor Likes total (the same number it was before the themes pass); NOT the city score
		joy = { total = joy.total, stars = deepCopy(joy.stars) },
		-- DEPRECATED (themes pass): Maple Lane unlocks nothing any more; kept so an older client does not break
		mapleLane = { joy = joy.total, need = Config.MAPLE_LANE_JOY, families = Joy.familiesPlaced(profile.plot.items) },
		guestbook = deepCopy(profile.guestbook),
		settings = deepCopy(profile.settings),
		visits = profile.visits or 0,
		odds = odds,
		away = if extra and type(extra.away) == "table" then deepCopy(extra.away) else nil,
		-- economy pass
		coins = profile.coins or 0,
		lifetimeCoins = profile.lifetimeCoins or 0,
		income = {
			perMinute = Economy.rateOf(profile, SharedRef), -- M13 B40: layout + old-city top-up (perItem: layout only)
			perItem = deepCopy(Economy.perItem(profile.plot.items, Buildings, Joy, Tuning)),
		},
		shop = shopView(profile, now),
		-- themes pass
		city = {
			level = city.level, xp = city.xp, xpThis = city.xpThis, xpNext = city.xpNext, nextLevel = city.nextLevel,
			unlocks = CityLevel.unlockList(city.level), -- {{level, id, reached}}
		},
		land = Land.publicView(profile, Tuning), -- {level, bounds = {x0, x1, z0, z1}, max, next = {level, price, gain}?}
		inventory = inventoryView(profile, shelf), -- {eggs = shelf, buildings = {{id, count, theme, family, rarity}}, decor}
		books = booksView(profile, now), -- {{book, kind = "family" | "theme", theme, name, stamps, picks = {{id, rarity, cost}}, cheapestMissing}}
		-- Suburban pass: per-theme collection progress (shop "working toward", Inventory, reveal card)
		-- [theme] = {theme, name, have, total, tiers = {{rarity, have, total, done}}, retired, rank}
		collection = collectionView(profile, collectionOrder),
		-- free-build pass: the collection's themes in display order (active eight first, then retired ones held)
		collectionOrder = table.clone(collectionOrder),
		-- M13 B40 (D2, D6)
		rebirths = if isCoins(profile.rebirths) then profile.rebirths else 0,
		charter = Rules.charterPlan(profile), -- M13P3 B70: the Charter preview (the same table the action charges by)
		-- M14 P3 S1 (contract 4.1): earned gems. gems = balance; gemsEarned = lifetime; goalsClaimed = goals claimed since
		-- this part; gemSources = where more gems come from now (the "not enough gems" card; Rules.gemSources)
		gems = if isCoins(profile.gems) then profile.gems else 0,
		gemsEarned = if isCoins(profile.gemsEarned) then profile.gemsEarned else 0,
		goalsClaimed = if isCoins(profile.goalsClaimed) then profile.goalsClaimed else 0,
		gemSources = Rules.gemSources(profile, now),
		incomeLegacy = if isFinite(profile.incomeLegacy) and profile.incomeLegacy > 0 then profile.incomeLegacy else 0,
		decorShop = decorShopView(profile), -- M13P2 B51 (P5): the Garden Stall's tiles
		-- M13P2 B53: player roads, the canonical "1:<64 hex>" string; nil when the save has none (missing / malformed /
		-- empty: Rules.migrate adds no field, so an old save looks exactly as before)
		plot = { roads = Roads.encode(Roads.decode(profile.plot.roads)) },
	}
end

-- "While you were away": computed once on load from the saved lastSeen (the time of the last save before the
-- player left) and the events of the load-time catchUp. eggsReady = cradle eggs whose readyAt fell inside
-- (lastSeen, now]; eggsReadyNow = every cradle egg ready to hatch at `now` (also one that was ready before the player
-- left: the "Welcome back" line counts these, never "0 eggs ready" while one waits); newWishes = wishes added by that
-- catchUp. Pure; Profiles stores the result for the session.
function Rules.awaySummary(profile: Profile, lastSeen: number, now: number, catchUpEvents: { any }?): any
	local eggs, readyNow = 0, 0
	for i = 1, profile.cradles.unlocked do
		local s = profile.cradles.slots[i]
		if s and s.readyAt <= now then
			readyNow += 1
			if s.readyAt > lastSeen then
				eggs += 1
			end
		end
	end
	local wishes, coins = 0, 0
	for _, e in catchUpEvents or {} do
		if e.kind == "wish_added" then
			wishes += 1
		elseif e.kind == "income" and isFinite(e.earned) then
			coins += e.earned
		end
	end
	return { eggsReady = eggs, eggsReadyNow = readyNow, newWishes = wishes, coins = coins, seconds = math.max(0, now - lastSeen) }
end

-- A saved shop counter table: every row the save HAS that Tuning knows is repaired to a whole number >= 0; any other key
-- is kept exactly as it is (never drop saved data). A missing table becomes one 0 per Tuning row. Rows the save does not
-- have are NOT added (Shop reads them as 0; applyPurchase fills them), so a valid save round-trips unchanged.
local function zeroCounts(t: any): { [string]: number }
	if type(t) ~= "table" then
		return zeroRows()
	end
	local valid: { [string]: boolean } = {}
	for _, f in Shop.families(Tuning) do
		valid[f] = true
	end
	local out: { [string]: number } = {}
	for k, v in t do
		if valid[k] then
			out[k] = if isFinite(v) and v > 0 then math.floor(v) else 0
		else
			out[k] = v
		end
	end
	return out
end

-- Load-time defaults for fields added after v1 shipped, so old saves keep working. Additive: never renames a key
-- and never takes anything owned away (Profiles loads through Rules.onLoad, which runs this first; RulesSpec runs the
-- exact load path on fixture saves). Idempotent: running it again on its own output changes nothing.
-- ctx (optional) supplies rand / newUid for the wishes that replace old `visit` wishes.
function Rules.migrate(profile: Profile, now: number, ctx: Ctx?)
	profile.visits = profile.visits or 0
	profile.goals = profile.goals or { mapleLane = false }
	if profile.goals.brickPath == nil then
		profile.goals.brickPath = profile.goals.mapleLane == true
	end
	profile.hatchLog = profile.hatchLog or {}
	profile.lastSeen = profile.lastSeen or now

	-- economy pass (docs/SAVES_MIGRATION.md). A save without starterGranted is an old save that already had its
	-- starters: mark it so they are never issued again. No back-pay: income starts at the first load after the pass.
	if profile.starterGranted == nil then
		profile.starterGranted = true
	end
	if not isFinite(profile.coins) or profile.coins < 0 then
		profile.coins = 0
	end
	if not isFinite(profile.lifetimeCoins) or profile.lifetimeCoins < 0 then
		profile.lifetimeCoins = 0
	end
	if not isFinite(profile.incomeAt) then
		profile.incomeAt = now
	end
	if not isFinite(profile.incomeRemainder) or profile.incomeRemainder < 0 or profile.incomeRemainder >= 1 then
		profile.incomeRemainder = 0
	end
	local shop = profile.shop
	if type(shop) ~= "table" then
		profile.shop = { window = 0, bought = zeroCounts(nil), count = zeroCounts(nil) }
	else
		if not isFinite(shop.window) then
			shop.window = 0
		end
		-- Free-build pass (Shop.migrateKeys, worker 10): every RETIRED row key (Green / Home / Shop, Garden .. Seaside) in
		-- shop.count / shop.bought moves UNTOUCHED to profile.shopLegacy = {window, count, bought}; the new rows never get
		-- it (they start from what they already have, else 0). Idempotent (a second run finds no retired key).
		-- eggsBought() still counts shopLegacy.count (tutorial "buy_egg" stays met).
		Shop.migrateKeys(profile, Tuning)
		shop.bought = zeroCounts(shop.bought)
		shop.count = zeroCounts(shop.count)
	end

	-- tutorial: removed steps map onto the new list (no egg is touched; eggs stay where they are)
	local t = profile.tutorial
	if t.done == true then
		t.step = "done"
	elseif OLD_STEP_MAP[t.step] then
		t.step = OLD_STEP_MAP[t.step]
	elseif not table.find(TUTORIAL_STEPS, t.step) then
		t.step = "hatch_cottage" -- unknown id: restart the list; catchUp skips every step real state already meets
	end

	-- themes pass (docs/CITY_LEVEL.md "Migration"): land, decor ownership, theme books, out-of-bounds repair, City Level
	Land.ensure(profile) -- {level = 1} for old saves; a valid saved level is never lowered
	-- decorOwned: copies owned, placed ones included. Old saves: every placed decor becomes owned (it stays placed).
	-- An existing table is only ever raised to the placed count (a placed decor is always owned), never lowered.
	if type(profile.decorOwned) ~= "table" then
		profile.decorOwned = {}
	end
	for id, n in profile.decorOwned do
		if type(n) ~= "number" or n ~= n or n < 0 or n == math.huge then
			profile.decorOwned[id] = 0
		elseif n ~= math.floor(n) then
			profile.decorOwned[id] = math.floor(n)
		end
	end
	for _, d in profile.plot.decor do
		if type(d) == "table" and type(d.id) == "string" then
			local placed = decorPlacedCount(profile, d.id)
			if (profile.decorOwned[d.id] or 0) < placed then
				profile.decorOwned[d.id] = placed
			end
		end
	end
	-- one stamp book and one first-egg flag per theme, next to the family keys (missing keys only)
	if type(profile.stamps) ~= "table" then
		profile.stamps = { Home = 0, Green = 0, Shop = 0 }
	end
	if type(profile.firstRandomDone) ~= "table" then
		profile.firstRandomDone = { Home = false, Green = false, Shop = false }
	end
	for _, th in THEMES do
		if not isFinite(profile.stamps[th]) then
			profile.stamps[th] = 0
		end
		if type(profile.firstRandomDone[th]) ~= "boolean" then
			profile.firstRandomDone[th] = false
		end
	end
	-- Placed poses (themes pass bounds repair; free-build pass, worker 12 for worker 07: Footprint, the same rectangle
	-- Place uses). Never deletes anything:
	--  1. pose: a legacy turn r that is not 0..3 is folded into 0..3 (a non-number r becomes 0). A saved free pose
	--     {cx, cz, rot} that is incomplete (cx or cz missing), off the lattice (Footprint.valid) or inconsistent with the
	--     legacy fields (x = floor(cx), z = floor(cz), r = round(rot / 90) % 4) is DROPPED: the item keeps its legacy cell.
	--     A valid free pose whose legacy x / z are not whole numbers rebuilds them (Footprint.write); a valid SNAPPED free
	--     pose loses the redundant cx / cz / rot (same pose, contract form). rot missing next to cx / cz means r * 90.
	--  2. fit: Footprint.check against the save's land and every item kept before it (buildings in list order, then
	--     decor). A free pose that does not fit falls back to its legacy cell when that fits; otherwise a building goes back
	--     to storage (+1) and a decor back to the inventory (it stays in decorOwned). Items without a usable legacy cell
	--     (x / z not whole numbers, no valid free pose) go the same way, as before.
	-- Old grid saves never change here: cell centres never overlap (0.95 footprints) and sit inside their land.
	-- Idempotent: after one pass every kept item is valid, consistent, inside and overlap-free.
	do
		local function hasFree(it: any): boolean
			return it.cx ~= nil or it.cz ~= nil or it.rot ~= nil
		end
		local function legacyCell(it: any): boolean
			return isInt(it.x) and isInt(it.z)
		end
		local function repairPose(it: any)
			if it.r ~= nil and not (isInt(it.r) and it.r >= 0 and it.r <= 3) then
				it.r = if isFinite(it.r) then math.floor(it.r) % 4 else 0
			end
			if not hasFree(it) then
				return
			end
			local cx, cz = it.cx, it.cz
			local rot = if it.rot == nil then (it.r or 0) * 90 else it.rot
			if cx ~= nil and cz ~= nil and Footprint.valid(cx, cz, rot) then
				local lx, lz, lr = Footprint.legacy(cx, cz, rot)
				if not legacyCell(it) then
					Footprint.write(it, cx, cz, rot) -- legacy fields garbage: rebuilt from the valid free pose
					return
				end
				if it.x == lx and it.z == lz and (it.r or 0) == lr then
					if Footprint.isSnapped(cx, cz, rot) then
						it.cx, it.cz, it.rot = nil, nil, nil -- same pose, contract form
					elseif it.rot == nil then
						it.rot = rot
					end
					return
				end
			end
			it.cx, it.cz, it.rot = nil, nil, nil -- invalid / inconsistent free pose: keep the legacy cell
		end
		local kept = { items = {}, decor = {} }
		local function fits(kind: string, it: any): boolean
			if not hasFree(it) and not legacyCell(it) then
				return false
			end
			local cx, cz, rot = Footprint.pose(it)
			if not Footprint.valid(cx, cz, rot) then
				return false
			end
			local ok = footprintCheck(profile, kind, it.id, cx, cz, rot, it, kept)
			return ok
		end
		local function settle(kind: string, it: any): boolean
			if fits(kind, it) then
				return true
			end
			if hasFree(it) and legacyCell(it) then
				local fcx, fcz, frot = it.cx, it.cz, it.rot
				it.cx, it.cz, it.rot = nil, nil, nil
				if fits(kind, it) then
					return true -- the free pose stuck out / overlapped: back on its legacy cell
				end
				it.cx, it.cz, it.rot = fcx, fcz, frot
			end
			return false
		end
		for _, pair in { { profile.plot.items, "building" }, { profile.plot.decor, "decor" } } do
			local list: { any }, kind: string = pair[1], pair[2]
			local i = 1
			while i <= #list do
				local it = list[i]
				-- entries that are not tables or have no string id cannot go to storage / the inventory: left exactly as saved
				if type(it) ~= "table" or type(it.id) ~= "string" then
					i += 1
					continue
				end
				repairPose(it)
				if settle(kind, it) then
					table.insert(if kind == "building" then kept.items else kept.decor, it)
					i += 1
				else
					table.remove(list, i)
					if kind == "building" then
						local n = profile.storage[it.id]
						profile.storage[it.id] = (if isFinite(n) then n else 0) + 1
					end
				end
			end
		end
	end
	-- M13P2 B54: player roads. No field = no roads and nothing is added. A malformed value is dropped; a road cell off
	-- the bought land or under a building / decor kept above is dropped (the item wins: the fit pass ignores roads); the
	-- string is re-encoded canonical (nil when nothing is left). Idempotent: a second pass finds nothing to drop.
	-- M14 P1 (lead ruling on F1): a string Roads cannot read (a newer format, a damaged save) is left EXACTLY as saved,
	-- never re-encoded as "no roads"; "1:" saves load cell for cell and stay "1:" until a cell below z -8 is laid.
	if profile.plot.roads ~= nil and Roads.valid(profile.plot.roads) then
		local set = Roads.decode(profile.plot.roads)
		local bounds = Land.bounds(landLevel(profile), Tuning)
		for i in set do
			local x, z = Roads.cell(i)
			if x == nil or not Footprint.roadCheck(profile.plot, x, z, bounds, false) then
				set[i] = nil
			end
		end
		profile.plot.roads = Roads.encode(set)
	end
	-- City Level: back-filled once from what the save has (CityLevel.backfill); an existing city is only repaired
	if type(profile.city) ~= "table" then
		profile.city = CityLevel.backfill(profile, SharedRef)
	else
		CityLevel.sanitize(profile.city)
		if profile.goals.mapleLane == true and profile.city.xp < CityLevel.LEVELS[CityLevel.CRADLE3_LEVEL] then
			profile.city.xp = CityLevel.LEVELS[CityLevel.CRADLE3_LEVEL]
			CityLevel.sanitize(profile.city)
		end
	end
	Rules.applyCityUnlocks(profile) -- Maple Lane holders keep 3 cradles; level >= 3 has them

	-- Retired goal kinds: `visit` (no Mayor, no waves), `joy` (no City Charm) and `decor` goals that are not met by
	-- decor already placed (free decor is gone). A met old decor goal stays and can be claimed. When the tutorial is
	-- done each retired goal is replaced in place by a fresh city goal, or dropped when nothing is doable right now
	-- (the refill timer brings one later); during the tutorial they are dropped (the board is empty until `done`).
	local function retired(w: any): boolean
		if type(w) ~= "table" then
			return true
		end
		if w.kind == "visit" or w.kind == "joy" then
			return true
		end
		if w.kind == "decor" then
			return not Wishes.isSatisfied(w, view(profile), nil)
		end
		return table.find(Wishes.RECOGNISED, w.kind) == nil
	end
	local c: Ctx? = nil
	for _, fam in FAMILIES do
		local slot = profile.wishes[fam]
		local i = 1
		local changed = false
		while i <= #slot.list do
			if retired(slot.list[i]) then
				c = c or ctx or fallbackCtx(now)
				local w = if profile.tutorial.done then Wishes.generate(fam, view(profile), (c :: Ctx).rand) else nil
				if w then
					local nw = deepCopy(w)
					nw.uid = (c :: Ctx).newUid()
					slot.list[i] = nw
					i += 1
				else
					table.remove(slot.list, i)
				end
				changed = true
			else
				i += 1
			end
		end
		if changed and profile.tutorial.done and #slot.list < Config.WISH_SLOT_CAP and slot.nextRefillAt <= 0 then
			slot.nextRefillAt = now + Config.WISH_REFILL_SECONDS
		end
	end

	-- Free-build pass, lead ruling (QA 23 bug 3): a Suburban egg owned BEFORE this pass keeps the odds and hatch time it
	-- was bought with. Once per save (marker profile.migrations.freebuildEggs; new profiles are born with it): every
	-- `suburban` egg on the shelf and in the cradles becomes the retired `suburban_classic` (pre-pass table). Only the
	-- eggType changes: uid, startedAt / readyAt, cradle position and every other egg, building, stamp and flag stay.
	if type(profile.migrations) ~= "table" then
		profile.migrations = {}
	end
	if profile.migrations.freebuildEggs ~= true then
		for _, e in profile.shelf or {} do
			if type(e) == "table" and e.eggType == "suburban" then
				e.eggType = "suburban_classic"
			end
		end
		for _, s in (profile.cradles and profile.cradles.slots) or {} do
			if type(s) == "table" and s.eggType == "suburban" then
				s.eggType = "suburban_classic"
			end
		end
		profile.migrations.freebuildEggs = true
	end

	-- M13 B40 (D6): old-city top-up, once per save (marker profile.migrations.decorLikes; new profiles are born with it).
	-- incomeLegacy = max(0, income per minute under the OLD rule (rarity rate, stars with decoration Likes) minus income
	-- under the new rule (theme factor, decorations give / get no Likes)), computed from the layout as migrated above.
	-- Economy adds it to the rate from then on. 0 (field left nil) when the theme factor alone covers the loss.
	if profile.migrations.decorLikes ~= true then
		local items = profile.plot.items
		local gap = Economy.oldRatePerMinute(items, Buildings, Joy, Tuning) - Economy.ratePerMinute(items, Buildings, Joy, Tuning)
		if gap > 0 then
			profile.incomeLegacy = gap
		end
		profile.migrations.decorLikes = true
	end
	if profile.rebirths ~= nil and not isCoins(profile.rebirths) then
		profile.rebirths = 0 -- damaged value; missing stays missing (reads 0)
	end

	-- M14 P3 S1 (contract M14_PART3 4.1, 5, 5b): earned gems. Repairs never raise a balance by guesswork:
	--   gems: a whole number >= 0 stays; a fraction >= 0 rounds DOWN; missing, NaN, +-inf, negative or not a number -> 0.
	--   gemsEarned: a whole number >= 0 stays; a fraction >= 0 rounds down; missing or any other bad value -> the repaired
	--     gems (the least this save can have earned; 0 for every save from before this part).
	--   goalsClaimed: a whole number >= 0 stays; a fraction >= 0 rounds down; missing or any other bad value -> 0 (goals
	--     claimed before this part are not counted or paid back: owner 4.1.7).
	--   migrations.gemsRebirths and the Rebirth gems: Rules.payRebirthGems (the one payer) pays every Rebirth in
	--     (marker, rebirths] and sets the marker to max(marker, rebirths): missing marker = 0, so a save from before this
	--     part is paid its Rebirths once (0 / 60 / 210 / 610 gems at 0 / 1 / 2 / 3); see gemsMarker for bad markers.
	-- Idempotent: a second run finds valid fields and marker >= rebirths, and changes nothing.
	local function repaired(v: any): number?
		if isFinite(v) and v >= 0 then
			return math.floor(v)
		end
		return nil
	end
	-- M14 P3 S2 (F2 review F1): a gem field (any value) without the marker is a damaged save of this part, not a
	-- checkpoint-12 save (every load of this part writes the marker): its Rebirths count as paid, so nothing is paid twice.
	-- A save with no gem field and no marker (checkpoint 12) still gets the back-fill below.
	if profile.migrations.gemsRebirths == nil
		and (profile.gems ~= nil or profile.gemsEarned ~= nil or profile.goalsClaimed ~= nil) then
		profile.migrations.gemsRebirths = rebirthsDone(profile)
	end
	profile.gems = repaired(profile.gems) or 0
	profile.gemsEarned = repaired(profile.gemsEarned) or profile.gems
	profile.goalsClaimed = repaired(profile.goalsClaimed) or 0
	Rules.payRebirthGems(profile)
end

-- THE load entry point (Profiles.loadFor calls it once per load, on the table read from the store):
-- migrate -> catchUp with offline income semantics (Economy.accrue(online = false): reduced rate, capped; short
-- blips pay the online rate) -> wish refills -> "while you were away" summary. Returns (events, away).
-- Never issues an egg: a profile with starterGranted and empty cradles keeps empty cradles.
function Rules.onLoad(profile: Profile, now: number, ctx: Ctx?): ({ any }, any)
	local topUpBefore = type(profile.migrations) == "table" and profile.migrations.decorLikes == true
	Rules.migrate(profile, now, ctx)
	local lastSeen = profile.lastSeen
	local c: any = if ctx then table.clone(ctx) else fallbackCtx(now)
	c.online = false
	c.loading = true -- M13 B40 (D8): steps met on load pay no tutorial reward
	local events = Rules.catchUp(profile, now, c)
	if not topUpBefore and isFinite(profile.incomeLegacy) and profile.incomeLegacy > 0 then
		table.insert(events, { kind = "legacy_income", perMin = profile.incomeLegacy }) -- M13 B40 (D6): once, this load
	end
	local away = Rules.awaySummary(profile, lastSeen, now, events)
	if not topUpBefore and isFinite(profile.incomeLegacy) and profile.incomeLegacy > 0 then
		away.legacyIncome = profile.incomeLegacy -- M13 lead: carries legacy_income to the client (Hud reads state.away)
	end
	return events, away
end

-- Studio-only rarity preview support (used ONLY by Game.debug.forceNextRoll; no action reaches it).
-- Returns a rand01 for which Eggs.roll(eggType, r) == buildingId, or nil when eggType is unknown, a starter egg,
-- or cannot roll that building (wrong family). The value is the middle of the building's cumulative-weight band
-- and is re-checked against Eggs.roll, so it can never pick anything the real roll could not.
function Rules.forcedRand(eggType: string, buildingId: string): number?
	local def = Eggs.types[eggType]
	if not def or def.starter or type(buildingId) ~= "string" then
		return nil
	end
	local total = 0
	for _, e in def.weights do
		total += e.weight
	end
	local acc = 0
	for _, e in def.weights do
		if e.id == buildingId then
			if e.weight <= 0 then
				return nil
			end
			local r = (acc + e.weight / 2) / total
			return if Eggs.roll(eggType, r) == buildingId then r else nil
		end
		acc += e.weight
	end
	return nil
end

-- The random egg type that can roll buildingId (its family egg; a themed building: its theme egg), or nil.
function Rules.rollableEgg(buildingId: string): string?
	local b = type(buildingId) == "string" and Buildings.byId[buildingId]
	if not b then
		return nil
	end
	local eggType = Eggs.eggFor(buildingId)
	return if eggType and Rules.forcedRand(eggType, buildingId) ~= nil then eggType else nil
end

-- Per-key request pacing for Game (key = player). A request that arrives less than minInterval after the previous
-- admitted one is not refused: it gets the next free slot and the caller waits until then, as long as that slot
-- is at most maxWait ahead (otherwise refused, "too_fast"). Throughput per key is unchanged (one admitted request
-- per minInterval); refused requests do not move the window. maxWait = 0 is exactly the old reject-only limit.
function Rules.newRateGate(minInterval: number, maxWait: number): any
	local nextFree: { [any]: number } = {}
	local gate = {}
	-- returns (admitted, secondsToWait)
	function gate.admit(key: any, now: number): (boolean, number)
		local free = nextFree[key]
		local slot = if free ~= nil and free > now then free else now
		local wait = slot - now
		if wait > maxWait + 1e-9 then
			return false, 0
		end
		nextFree[key] = slot + minInterval
		return true, wait
	end
	function gate.forget(key: any)
		nextFree[key] = nil
	end
	return gate
end

-- Studio-only test grant (Game.debug.grant refuses outside Studio; Rules has no services).
-- spec = {stamps = {[book] = n}, storage = {[buildingId] = n}, shelf = {eggType...}, coins = n, decor = {[decorId] = n},
--         gems = n (M14 P3: adds earned gems, gemsEarned too, like coins / lifetimeCoins), setGems = n (sets the gem
--         balance to n; gemsEarned unchanged, like Game.debug.setCoins; the console's `gems <n>`)}
-- (book = a family or a theme; decor = owned copies added to the inventory, QA only: there is no decor source in game).
-- Validates everything
-- first; a bad spec changes nothing. Shelf eggs stop at SHELF_CAP; coins of any size (M13 B40: no cap; count toward lifetime).
-- This is the only egg source besides newProfile and BuyEgg, and it is unreachable outside Studio.
function Rules.devGrant(profile: Profile, spec: any, ctx: Ctx): ApplyResult
	if type(spec) ~= "table" then
		return fail("bad_grant")
	end
	if spec.coins ~= nil and not isCoins(spec.coins) then
		return fail("bad_grant")
	end
	if (spec.gems ~= nil and not isCoins(spec.gems)) or (spec.setGems ~= nil and not isCoins(spec.setGems)) then
		return fail("bad_grant") -- M14 P3 S1: whole numbers >= 0 only
	end
	for fam, n in spec.stamps or {} do
		if not (isFamily(fam) or isTheme(fam) or Blueprint.isBook(fam)) or not isInt(n) or n < 0 then
			return fail("bad_grant")
		end
	end
	for id, n in spec.decor or {} do
		if type(id) ~= "string" or not (Decor.byId and Decor.byId[id]) or not isInt(n) or n < 0 then
			return fail("bad_grant")
		end
	end
	for id, n in spec.storage or {} do
		if type(id) ~= "string" or not Buildings.byId[id] or not isInt(n) or n < 0 then
			return fail("bad_grant")
		end
	end
	for _, eggType in spec.shelf or {} do
		if type(eggType) ~= "string" or not Eggs.types[eggType] then
			return fail("bad_grant")
		end
	end
	for fam, n in spec.stamps or {} do
		local book = if type(Blueprint.canonicalBook) == "function" then (Blueprint.canonicalBook(fam) or fam) else fam
		profile.stamps[book] = (profile.stamps[book] or 0) + n
	end
	for id, n in spec.storage or {} do
		if n > 0 then
			profile.storage[id] = (profile.storage[id] or 0) + n
			profile.owned[id] = true
		end
	end
	local added = 0
	for _, eggType in spec.shelf or {} do
		if #profile.shelf >= Config.SHELF_CAP then
			break
		end
		table.insert(profile.shelf, { eggUid = ctx.newUid(), eggType = eggType })
		added += 1
	end
	for id, n in spec.decor or {} do
		profile.decorOwned[id] = (profile.decorOwned[id] or 0) + n
	end
	local coinsAdded = credit(profile, spec.coins or 0)
	if spec.setGems ~= nil then
		profile.gems = spec.setGems
	end
	local gemsAdded = creditGems(profile, spec.gems or 0)
	return { ok = true, result = { shelfAdded = added, coinsAdded = coinsAdded, gemsAdded = gemsAdded, gems = profile.gems }, grant = true }
end

-- BuyEgg / BuyLand replay memory for Game (pure, in memory only, never saved). Keeps the last `size` (nonce -> reply) pairs per
-- key (key = player). Game: before applying BuyEgg with a string payload.nonce, `local first = mem.get(player, nonce)`;
-- if present, answer it with `repeat = true` and charge nothing; otherwise apply and `mem.put(player, nonce, reply)`
-- (successful and refused replies alike). `mem.forget(player)` on leave. Nonces that are not short strings are ignored.
-- Fix pass B (QA-B bug 6, lead ruling): each entry also keeps its ACTION, and per key the memory remembers the highest
-- client sequence it has evicted (`floor`) and whether it evicted a nonce with no sequence (`legacyGone`). A client
-- nonce is "<seq>:<guid>" (seq = per-session increasing integer, Rules.nonceSeq); mem.stale(key, nonce) is true for a
-- nonce that is not stored and can no longer be told apart from an evicted one: seq <= floor, or (no sequence) once an
-- unsequenced nonce has been evicted. So a nonce can never be applied twice, however many newer requests came between.
function Rules.nonceSeq(nonce: any): number?
	local d = type(nonce) == "string" and string.match(nonce, "^(%d+):") or nil
	return if d and #d <= 15 then tonumber(d) else nil
end

function Rules.newNonceMemory(size: number): any
	local byKey: { [any]: { { nonce: string, reply: any, action: string?, seq: number? } } } = {}
	local floor: { [any]: number } = {}
	local legacyGone: { [any]: boolean } = {}
	local mem = {}
	local function valid(nonce: any): boolean
		return type(nonce) == "string" and #nonce > 0 and #nonce <= 64
	end
	-- the stored reply and the action it was stored for (nil, nil when not stored)
	function mem.get(key: any, nonce: any): (any?, string?)
		if not valid(nonce) then
			return nil, nil
		end
		for _, e in byKey[key] or {} do
			if e.nonce == nonce then
				return e.reply, e.action
			end
		end
		return nil, nil
	end
	function mem.put(key: any, nonce: any, reply: any, action: string?)
		if not valid(nonce) then
			return
		end
		local list = byKey[key]
		if not list then
			list = {}
			byKey[key] = list
		end
		table.insert(list, { nonce = nonce, reply = reply, action = action, seq = Rules.nonceSeq(nonce) })
		while #list > size do
			local gone = table.remove(list, 1)
			if gone.seq then
				floor[key] = math.max(floor[key] or 0, gone.seq)
			else
				legacyGone[key] = true
			end
		end
	end
	function mem.stale(key: any, nonce: any): boolean
		if not valid(nonce) or (mem.get(key, nonce)) ~= nil then
			return false
		end
		local s = Rules.nonceSeq(nonce)
		if s then
			return s <= (floor[key] or 0)
		end
		return legacyGone[key] == true
	end
	function mem.forget(key: any)
		byKey[key] = nil
		floor[key] = nil
		legacyGone[key] = nil
	end
	return mem
end

-- Comfort pass (M1, docs/COMFORT_BUILD.md R4): one nonce per player intent for every spend or grant action. The client
-- sends payload.nonce (a GUID made once per tap) and re-sends the SAME nonce on every retry; Game asks nonceReplay
-- before applying and nonceRemember after (refusals too), all inside the player's lock, so a repeated nonce gets the
-- stored reply (repeat = true at the top and in result) and is never applied or charged again. Pure; Game owns the
-- memory (Rules.newNonceMemory, last NONCE_KEEP replies per player, in memory only, forgotten on leave).
Rules.NONCE_ACTIONS = {
	BuyEgg = true, BuyLand = true, BlueprintPick = true, ClaimWish = true, LoadCradle = true, Hatch = true,
	BuyDecor = true, -- M13P2 B51 (P5)
	LayRoad = true, EraseRoad = true, -- M13P2 B54: a replayed / retried stroke applies once
	Charter = true, -- M13P3 B70: a replayed Charter is charged once
} :: { [string]: boolean }

-- the nonce this request is keyed by, or nil (not a nonce action, or no usable nonce: then it is applied as before)
function Rules.nonceFor(action: any, payload: any): string?
	if type(action) ~= "string" or not Rules.NONCE_ACTIONS[action] or type(payload) ~= "table" then
		return nil
	end
	local n = payload.nonce
	return if type(n) == "string" and #n > 0 and #n <= 64 then n else nil
end

-- a copy of the stored reply for this (key, nonce), marked repeat = true; nil when this nonce was not seen
-- Fix pass B: a nonce stored for a DIFFERENT action is refused `bad_payload` (nothing applied, nothing stored); the
-- stored reply only ever answers its own action.
function Rules.nonceReplay(mem: any, key: any, action: any, payload: any): any?
	local n = Rules.nonceFor(action, payload)
	local first, firstAction = nil, nil
	if n then
		first, firstAction = mem.get(key, n)
	end
	if first == nil then
		return nil
	end
	if firstAction ~= nil and firstAction ~= action then
		return { ok = false, err = "bad_payload", nonceRefused = true }
	end
	local r = deepCopy(first)
	r["repeat"] = true
	if type(r.result) == "table" then
		r.result["repeat"] = true
	end
	return r
end

-- store {ok, err, result} of an applied (or refused) nonce request; no-op without a usable nonce
function Rules.nonceRemember(mem: any, key: any, action: any, payload: any, res: any)
	local n = Rules.nonceFor(action, payload)
	if n and type(res) == "table" then
		mem.put(key, n, { ok = res.ok == true, err = res.err, result = deepCopy(res.result) }, action)
	end
end

-- Fix pass B (QA-B bug 6): asked when nonceReplay found nothing. A nonce the memory has already evicted (or can no
-- longer tell from an evicted one: mem.stale) is refused `stale_request` and never applied; nil = apply as new.
function Rules.nonceStale(mem: any, key: any, action: any, payload: any): any?
	local n = Rules.nonceFor(action, payload)
	if n and type(mem.stale) == "function" and mem.stale(key, n) then
		return { ok = false, err = "stale_request", nonceRefused = true }
	end
	return nil
end

-- Every code a Request reply can carry in `err` (M1: the client's word table must cover each one; tools/qa_static.py S8
-- checks the server sources and src/client/State.luau against this list, RulesSpec section 40 checks the shared lists).
-- Rules handlers, Shop.ERRORS, Land.ERRORS, Footprint reasons (+ their legacy names), Game's envelope / gate / Visit
-- codes and Profiles.withLock ("busy" = the player's lock is held, "error" = the handler threw). Studio-only debug
-- commands (HAC_Debug) answer other codes ("studio_only", "bad_grant", ...) that never reach a player.
Rules.REPLY_CODES = {
	-- Hatch / LoadCradle
	"bad_cradle", "bad_egg", "no_egg", "not_ready", "bad_roll", "cradle_busy", "all_busy",
	-- Place / Move / Store (legacy codes, then Footprint reasons)
	"not_your_plot", "bad_cell", "bad_id", "not_in_storage", "not_owned", "decor_full", "bad_kind", "nothing_there",
	"out_of_bounds", "occupied", "bad_pose", "outside_plot", "locked_land", "overlap", "wrong_item",
	-- ClaimWish
	"bad_wish", "no_wish", "not_satisfied",
	-- BuyEgg (Shop.ERRORS + Rules)
	"egg_retired", "price_changed", "bad_family", "not_in_stock", "limit_reached", "shelf_full", "not_enough_coins",
	-- BlueprintPick
	"bad_pick", "not_enough_stamps",
	-- BuyLand (Land.ERRORS)
	"max_level", "not_next_level",
	-- React / Visit / SetSetting / TutorialAck / envelope
	"bad_target", "bad_setting", "bad_step", "bad_action", "bad_payload",
	-- Game.luau + Profiles.withLock
	"too_fast", "not_loaded", "react_wait", "no_plot", "busy", "error",
	-- nonce memory (fix pass B): an evicted / unknowable old nonce
	"stale_request",
	"locked", -- M13 B41 (D1): a shop row that needs more rebirths (Shop.ERRORS)
	"road", "road_blocked", "out_of_land", "bad_cells", -- M13P2 B54 (P8): Footprint reason + LayRoad / EraseRoad
	"charter_stale", "charter_max", -- M13P3 B70: Charter (not_enough_coins is listed above)
	"not_enough_gems", -- M14 P3 S1: a gem shop row (Shop.ERRORS), result {need, have, price, currency = "gems", key}
} :: { string }

return Rules
