--!strict
-- Per-player profile lifecycle: load on join (+ Rules.onLoad), save on leave, after grants (Game saves when an
-- action returns grant = true: every hatch, BuyEgg / BuyLand purchase, wish claim, Blueprint pick, City Level up,
-- first signature placement), every 60 s and on shutdown. Rules.onLoad also back-fills the themes-pass fields (City
-- Level, land, decorOwned, theme books; docs/CITY_LEVEL.md) on the first load of an older save. A profile that failed to load is never saved (no blank profile can overwrite data).
-- Starter eggs: only Rules.newProfile issues them, and only when the store holds NO save for this user (or on the
-- Studio-only wipe). Reloads, reconnects and plot moves never call it.
-- Suburban pass (docs/CATALOG_8EGGS.md "Migration"): nothing changes here. Rules.onLoad -> Rules.migrate moves the old
-- shop row keys (Green / Home / Shop -> Garden / Cottage / Market) once Tuning has them and adds the new theme books and
-- first-egg flags (suburban / storybook / seaside); eggs already on shelves and in cradles keep their egg type.
-- Free-build pass (worker 12, docs/FREEBUILD_PASS.md section 1 "Retired"): still nothing to do here. Every load goes
-- through Rules.onLoad, which keeps every retired egg / building / stamp / placed model, moves old shop row history to
-- profile.shopLegacy, adds the seven new theme books / first-egg flags at 0 / false and repairs placed poses with
-- Footprint (a bad free pose falls back to its legacy cell; nothing is deleted). The data passed to Store:save is the
-- same table (shopLegacy and the free-pose fields cx / cz / rot are plain numbers / tables, DataStore-safe).
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Playtest = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("Playtest")) :: any

local Profiles = {}

type Deps = {
	Rules: any,
	Store: any, -- a Store.new() instance
	Clock: any,
	makeCtx: (Player) -> any,
}
type Hooks = {
	onReady: (Player, any) -> (),
	onRemoving: (Player) -> (),
}

local AUTOSAVE_SECONDS = 60
local SHUTDOWN_BUDGET = 25

local deps: Deps
local hooks: Hooks
local loaded: { [Player]: any } = {}
local busy: { [Player]: boolean } = {}
local inFlight = 0
local awayOf: { [Player]: any } = {}
local joinN = 0

local function loadFor(player: Player): any?
	local ok, data = deps.Store:load(player.UserId)
	if not ok then
		warn(`[HAC] profile load failed for {player.UserId}; session will not save`)
		return nil
	end
	local now = deps.Clock.now()
	local profile = data
	if type(profile) ~= "table" then
		profile = deps.Rules.newProfile(now)
	end
	-- the whole load path, exactly once per load (pure, in Rules so RulesSpec covers it): migrate (fills fields added
	-- after v1, never issues an egg) -> offline income -> tutorial / wish refills -> "while you were away" summary
	-- (eggsReady, newWishes, coins earned while away, seconds)
	-- free-build pass: a save the migration cannot handle is NEVER loaded half-migrated and never saved over (same path
	-- as a store failure: the player is told to rejoin, the stored data stays exactly as it was)
	local okLoad, _events, away = pcall(deps.Rules.onLoad, profile, now, deps.makeCtx(player))
	if not okLoad then
		warn(`[HAC] profile migration failed for {player.UserId}: {_events}; session will not save`)
		return nil
	end
	-- one summary per join (not saved); joinN lets the client show it once per join
	joinN += 1
	away.id = joinN
	awayOf[player] = away
	return profile
end

function Profiles.save(player: Player): boolean
	local profile = loaded[player]
	if not profile then
		return false
	end
	profile.lastSeen = deps.Clock.now()
	inFlight += 1
	local ok = deps.Store:save(player.UserId, profile)
	inFlight -= 1
	if not ok then
		warn(`[HAC] save failed for {player.UserId}`)
	end
	return ok
end

function Profiles.get(player: Player): any?
	return loaded[player]
end

-- Runs fn while holding the player's busy flag so two requests can never interleave.
-- Returns false, "busy" when another request for this player is still running.
function Profiles.withLock(player: Player, fn: () -> any): (boolean, any)
	if busy[player] then
		return false, "busy"
	end
	busy[player] = true
	local ok, res = pcall(fn)
	busy[player] = nil
	if not ok then
		warn(`[HAC] request error for {player.UserId}: {res}`)
		return false, "error"
	end
	return true, res
end

-- true while a request for this player holds the lock (only possible across a yield, e.g. a DataStore save)
function Profiles.isBusy(player: Player): boolean
	return busy[player] == true
end

function Profiles.away(player: Player): any?
	return awayOf[player]
end

-- Test hook: save, drop from memory, load again exactly as a reconnect would.
-- whileAway (optional) runs between the save and the load (Studio: a simulated clock jump while "offline").
function Profiles.reload(player: Player, whileAway: (() -> ())?): any?
	Profiles.save(player)
	loaded[player] = nil
	if whileAway then
		whileAway()
	end
	local profile = loadFor(player)
	loaded[player] = profile
	return profile
end

-- Studio-only existing-save test (Game.debug.loadFixture): write `data` as this player's SAVED profile, then load
-- it through the real join path (Rules.onLoad: migrate + offline income + catchUp + away summary), exactly as if the
-- player had just rejoined.
-- Refused outside Studio and refused unless the in-memory store is in use (never touches a DataStore).
function Profiles.loadSaved(player: Player, data: any): any?
	if not Playtest.devPlace() then
		warn("[HAC] Profiles.loadSaved refused outside Studio and the playtest place")
		return nil
	end
	if deps.Store.kind ~= "memory" then
		warn("[HAC] Profiles.loadSaved refused: not the in-memory store")
		return nil
	end
	if not loaded[player] or type(data) ~= "table" then
		return nil
	end
	loaded[player] = nil
	deps.Store:save(player.UserId, data)
	local profile = loadFor(player)
	loaded[player] = profile
	return profile
end

function Profiles.wipe(player: Player): any?
	if not Playtest.devPlace() then
		warn("[HAC] Profiles.wipe refused outside Studio and the playtest place")
		return nil
	end
	if not loaded[player] then
		return nil
	end
	local profile = deps.Rules.newProfile(deps.Clock.now())
	loaded[player] = profile
	Profiles.save(player)
	return profile
end

function Profiles.forEach(fn: (Player, any) -> ())
	for player, profile in loaded do
		fn(player, profile)
	end
end

local function onPlayerAdded(player: Player)
	local profile = loadFor(player)
	if not player.Parent then
		return
	end
	if not profile then
		player:Kick("Your town couldn't load. Nothing was changed; please rejoin.")
		return
	end
	loaded[player] = profile
	hooks.onReady(player, profile)
end

local function onPlayerRemoving(player: Player)
	if loaded[player] then
		Profiles.save(player)
	end
	loaded[player] = nil
	busy[player] = nil
	awayOf[player] = nil
	hooks.onRemoving(player)
end

function Profiles.start(d: Deps, h: Hooks)
	deps, hooks = d, h
	Players.PlayerAdded:Connect(onPlayerAdded)
	Players.PlayerRemoving:Connect(onPlayerRemoving)
	for _, p in Players:GetPlayers() do
		task.spawn(onPlayerAdded, p)
	end

	task.spawn(function()
		while true do
			task.wait(AUTOSAVE_SECONDS)
			for player in loaded do
				task.spawn(Profiles.save, player)
			end
		end
	end)

	game:BindToClose(function()
		for player in loaded do
			task.spawn(Profiles.save, player)
		end
		if RunService:IsStudio() then
			task.wait(1)
			return
		end
		local started = os.clock()
		task.wait(0.5)
		while inFlight > 0 and os.clock() - started < SHUTDOWN_BUDGET do
			task.wait(0.1)
		end
	end)
end

return Profiles
