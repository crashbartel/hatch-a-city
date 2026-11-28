-- QA helpers for the egg pass (W5). Used by studio/QA_Regression, QA_BusyPlot, QA_Overlap.
-- Runs on the SERVER of a Studio Play session (execute_luau, server context). Reaches the running game only through
-- ServerStorage.HAC_Debug (execute_luau has its own require cache, so requiring Game would give a second copy).
-- Every line written says how it was produced:
--   server Request  = HAC_Debug "request" = Game.request, the same handler as the Request remote
--   SIMULATED       = Studio-only clock offset jump (advanceClock / reconnect awaySeconds), not wall time
--   grant           = Studio-only Rules.devGrant
--   Studio-only fixture = loadFixture (a pre-pass save loaded through the real join path) / forceNextRoll
--   SIMULATED busy plot = fillPlot (a layout rendered on a plot no player owns)
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")
local HttpService = game:GetService("HttpService")

local Lib = {}
Lib.__index = Lib

Lib.PACE = 0.1 -- seconds between scripted requests (one per 0.08 s per player is the server rule)

function Lib.json(v: any): string
	local ok, s = pcall(function()
		return HttpService:JSONEncode(v)
	end)
	return if ok then s else tostring(v)
end

-- new(title): asserts Studio Play on the server, finds the hook and the (first) player.
function Lib.new(title: string): any
	assert(RunService:IsStudio(), "QA scripts are Studio-only")
	assert(RunService:IsServer() and RunService:IsRunning(), "run on the SERVER during Play (execute_luau server context)")
	local hook = ServerStorage:WaitForChild("HAC_Debug", 10)
	assert(hook, "ServerStorage.HAC_Debug missing (Main.server.luau not running?)")
	local player = Players:GetPlayers()[1]
	local t0 = os.clock()
	while not player and os.clock() - t0 < 10 do
		task.wait(0.2)
		player = Players:GetPlayers()[1]
	end
	assert(player, "no player in the server")
	local self = setmetatable({ title = title, lines = {}, passed = 0, failed = 0, hook = hook, player = player }, Lib)
	self:line(`{title}  {os.date("!%Y-%m-%d %H:%M:%S")} UTC  place {game.PlaceId}  player {player.UserId}  players {#Players:GetPlayers()}`)
	return self
end

function Lib:line(s: string)
	table.insert(self.lines, s)
end

function Lib:section(s: string)
	self:line("")
	self:line("== " .. s .. " " .. string.rep("=", math.max(3, 100 - #s)))
end

function Lib:check(name: string, cond: any, detail: any?)
	if cond then
		self.passed += 1
		self:line("PASS " .. name)
	else
		self.failed += 1
		self:line("FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
	end
	return cond
end

-- Replies refused by the per-player rate gate / profile lock carry NO state and mean the request was NOT applied. With
-- QA_Lib's pacing alone they cannot happen, so one means a second request source (another execute_luau still running,
-- client taps during a run): everything after it in this log is suspect (docs/QA_PLACEMENT.md section 1, H1).
Lib.GATE_ERRORS = { too_fast = true, busy = true }

-- server Request (Game.request); paced so scripted steps never trip the per-player rate rule
function Lib:req(action: string, payload: any, quiet: boolean?): any
	local reply = self.hook:Invoke("request", self.player, action, payload)
	local err = type(reply) == "table" and reply.err or nil
	if err and Lib.GATE_ERRORS[err] then
		-- logged even when quiet: never let a gate refusal pass silently
		self.gateRefusals = (self.gateRefusals or 0) + 1
		self:line(`!!! GATE {string.upper(err)}: server Request {action} {Lib.json(payload)} was REFUSED by the rate gate / lock and NOT applied `
			.. `(refusal #{self.gateRefusals}; a second request source is running? run one recipe at a time)`)
	end
	if not quiet then
		local r = type(reply) == "table" and reply.result
		local extra = ""
		if type(r) == "table" then
			if r.buildingId then
				extra ..= ` building={r.buildingId} rarity={r.rarity} repeat={r["repeat"]}`
			end
			if r.studioFixture then
				extra ..= ` [Studio-only fixture: {r.studioFixture}]`
			end
		end
		self:line(`server Request {action} {Lib.json(payload)} -> ok={reply and reply.ok} err={reply and reply.err}{extra}`)
	end
	task.wait(Lib.PACE)
	return reply
end

local LABELS = {
	advanceClock = "SIMULATED clock",
	reconnect = "reconnect (SIMULATED away time if given)",
	grant = "grant (Studio-only)",
	loadFixture = "Studio-only fixture",
	forceNextRoll = "Studio-only fixture",
	fillPlot = "SIMULATED busy plot",
	clearPlot = "Studio-only cleanup",
	wipe = "Studio-only wipe",
	getProfile = "read",
	fakeReact = "SIMULATED second sender",
}

function Lib:dbg(cmd: string, a: any?, b: any?, quiet: boolean?): any
	local res = self.hook:Invoke(cmd, self.player, a, b)
	if not quiet and cmd ~= "getProfile" then
		local summary = res
		if type(res) == "table" then
			summary = { ok = res.ok, err = res.err, name = res.name, buildingId = res.buildingId, items = res.items, decor = res.decor }
		end
		self:line(`{cmd}({Lib.json(a)}{if b ~= nil then ", " .. Lib.json(b) else ""}) [{LABELS[cmd] or "debug"}] -> {Lib.json(summary)}`)
	end
	return res
end

function Lib:profile(): any
	return self.hook:Invoke("getProfile", self.player)
end

-- server time as Clock.now() sees it (os.time() + the Studio-only offset mirrored on ReplicatedStorage.HAC)
function Lib.now(): number
	local hac = game:GetService("ReplicatedStorage"):FindFirstChild("HAC")
	return os.time() + ((hac and hac:GetAttribute("ClockOffset")) or 0)
end

function Lib.storageTotal(p: any): number
	local n = 0
	for _, c in (p and p.storage) or {} do
		n += c
	end
	return n
end

function Lib.count(t: any): number
	local n = 0
	for _ in t or {} do
		n += 1
	end
	return n
end

-- the player's plot Model (OwnerUserId attribute), or nil
function Lib:plot(): Model?
	local plots = workspace:FindFirstChild("HAC_World") and workspace.HAC_World:FindFirstChild("Plots")
	for _, p in (plots and plots:GetChildren()) or {} do
		if p:GetAttribute("OwnerUserId") == self.player.UserId then
			return p :: Model
		end
	end
	return nil
end

function Lib:text(): string
	local gate = if (self.gateRefusals or 0) > 0 then `  GATE_REFUSALS={self.gateRefusals} (too_fast / busy: see the !!! GATE lines)` else ""
	table.insert(self.lines, 1, `{self.title}: passed={self.passed} failed={self.failed}{gate}`)
	return table.concat(self.lines, "\n")
end

-- instance census of one container
function Lib.census(root: Instance?): any
	local c = { descendants = 0, baseParts = 0, meshParts = 0, parts = 0, models = 0, emitters = 0, lights = 0, guis = 0, sounds = 0 }
	if not root then
		return c
	end
	for _, d in root:GetDescendants() do
		c.descendants += 1
		if d:IsA("BasePart") then
			c.baseParts += 1
			if d:IsA("MeshPart") then
				c.meshParts += 1
			elseif d:IsA("Part") then
				c.parts += 1
			end
		elseif d:IsA("Model") then
			c.models += 1
		elseif d:IsA("ParticleEmitter") then
			c.emitters += 1
		elseif d:IsA("Light") then
			c.lights += 1
		elseif d:IsA("LayerCollector") then
			c.guis += 1
		elseif d:IsA("Sound") then
			c.sounds += 1
		end
	end
	return c
end

return Lib
