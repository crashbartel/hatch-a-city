-- QA busy plot / busy server (W5, egg pass). Studio Play, SERVER context, one player. Studio-only.
--   local QA = require(game.ServerStorage.HAC_Recipes.QA_BusyPlot)
--   print(QA({ layout = "busy_64" }))      -- own plot: 64 buildings (every cell)
--   print(QA({ layout = "busy_decor" }))   -- own plot: 40 decor (the cap) + 24 buildings (every remaining cell)
--   print(QA.cleanup())                    -- frees the SIMULATED plots
--   print(QA.CLIENT_SNIPPET)               -- paste into a CLIENT execute_luau: frame time + Fx caps + memory
--
-- Why two layouts: the brief asked for "64 buildings + 40 decor" on one plot, but the locked rules allow ONE thing
-- per cell on an 8x8 plot (64 cells). So the heaviest legal plots are 64 buildings, or 40 decor + 24 buildings.
--
-- Own plot: loadFixture post_tutorial (Studio-only fixture), Store its street, grant the layout's buildings
-- (Studio-only grant), then place every piece with a real server Request (Game.request), timing each one.
-- Other free plots: fillPlot (SIMULATED busy plot: the layout rendered on a plot no player owns; no profile, no
-- remote, SIMULATED owner id <= -1000), alternating busy_64 / busy_decor, to look like a full 4-player server.
-- Reports instance / part counts per plot and for the world, server request cost and server frame time.
local Lib = require(script.Parent.QA_Lib)
local RunService = game:GetService("RunService")

local QA = {}

local function layoutOf(name: string): any
	local Fixtures = require(game:GetService("ServerScriptService"):WaitForChild("HAC"):WaitForChild("Fixtures"))
	local fn = Fixtures.layouts[name]
	assert(fn, "unknown layout " .. tostring(name))
	return fn()
end

local function censusLine(L: any, label: string, root: Instance?)
	local c = Lib.census(root)
	L:line(`{label}: descendants={c.descendants} baseParts={c.baseParts} meshParts={c.meshParts} parts={c.parts} models={c.models} emitters={c.emitters} lights={c.lights} guis={c.guis} sounds={c.sounds}`)
	return c
end

local function heartbeat(seconds: number): any
	local dts = {}
	local conn = RunService.Heartbeat:Connect(function(dt)
		table.insert(dts, dt)
	end)
	task.wait(seconds)
	conn:Disconnect()
	table.sort(dts)
	local sum = 0
	for _, d in dts do
		sum += d
	end
	local n = #dts
	return {
		frames = n,
		avgMs = if n > 0 then sum / n * 1000 else 0,
		p95Ms = if n > 0 then dts[math.max(1, math.ceil(n * 0.95))] * 1000 else 0,
		maxMs = if n > 0 then dts[n] * 1000 else 0,
	}
end

local function run(_self: any, opts: any?): string
	local o = opts or {}
	local layoutName = o.layout or "busy_64"
	local L = Lib.new("QA_BusyPlot " .. layoutName)
	local world = workspace:FindFirstChild("HAC_World")

	L:section("B0 baseline (before any fill)")
	local hb0 = heartbeat(2)
	L:line(`server Heartbeat 2 s: frames={hb0.frames} avg={string.format("%.2f", hb0.avgMs)} ms p95={string.format("%.2f", hb0.p95Ms)} ms max={string.format("%.2f", hb0.maxMs)} ms`)
	local base = censusLine(L, "HAC_World", world)
	local ok, statsLine = pcall(function()
		local Stats = game:GetService("Stats")
		return `server Stats: InstanceCount={Stats.InstanceCount} memoryMb={string.format("%.0f", Stats:GetTotalMemoryUsageMb())}`
	end)
	L:line(if ok then statsLine else "server Stats unavailable: " .. tostring(statsLine))

	-- own plot through real requests ---------------------------------------------------------------------------
	L:section(`B1 own plot: {layoutName} through server Requests`)
	local layout = layoutOf(layoutName)
	L:dbg("loadFixture", "post_tutorial")
	for _, it in L:profile().plot.items do
		L:req("Store", { x = it.x, z = it.z }, true)
	end
	for _, d in L:profile().plot.decor do
		L:req("Store", { x = d.x, z = d.z }, true)
	end
	local have = L:profile().storage
	local grantSpec = {}
	for id, n in layout.storage do
		local missing = n - (have[id] or 0)
		if missing > 0 then
			grantSpec[id] = missing
		end
	end
	L:dbg("grant", { storage = grantSpec })
	local times, fails = {}, 0
	local function place(kind: string, e: any)
		local t0 = os.clock()
		local r = L.hook:Invoke("request", L.player, "Place", { kind = kind, id = e.id, x = e.x, z = e.z, r = e.r or 0 })
		table.insert(times, (os.clock() - t0) * 1000)
		if not (r and r.ok) then
			fails += 1
			L:line(`  Place {kind} {e.id} {e.x},{e.z} -> {r and r.err}`)
		end
		task.wait(Lib.PACE)
	end
	for _, e in layout.decor do
		place("decor", e)
	end
	for _, e in layout.items do
		place("building", e)
	end
	table.sort(times)
	local sum = 0
	for _, t in times do
		sum += t
	end
	L:line(`{#times} Place requests: avg={string.format("%.2f", sum / math.max(1, #times))} ms max={string.format("%.2f", times[#times] or 0)} ms (server handling incl. render + StateChanged)`)
	local prof = L:profile()
	L:check(`B1 all {#layout.items} buildings and {#layout.decor} decor placed`, fails == 0 and #prof.plot.items == #layout.items and #prof.plot.decor == #layout.decor, fails)
	local plot = L:plot()
	local items = plot and plot:FindFirstChild("Items")
	local decor = plot and plot:FindFirstChild("Decor")
	L:check("B1 server rendered one model per piece", items and decor and #items:GetChildren() == #layout.items and #decor:GetChildren() == #layout.decor,
		items and `{#items:GetChildren()} items / {decor and #decor:GetChildren()} decor`)
	censusLine(L, "own plot " .. (plot and plot.Name or "?"), plot)

	-- other plots: SIMULATED busy server -----------------------------------------------------------------------
	L:section("B2 SIMULATED busy server: fill every free plot (fillPlot, no profiles)")
	local plots = world and world:FindFirstChild("Plots")
	local n = 0
	for _, p in (plots and plots:GetChildren()) or {} do
		if p ~= plot then
			n += 1
			L:dbg("fillPlot", p.Name, if n % 2 == 1 then "busy_64" else "busy_decor")
		end
	end
	task.wait(1)
	for _, p in (plots and plots:GetChildren()) or {} do
		censusLine(L, `plot {p.Name} owner={p:GetAttribute("OwnerUserId")}`, p)
	end
	censusLine(L, "MayorPlot", world and world:FindFirstChild("MayorPlot"))
	local full = censusLine(L, "HAC_World total", world)
	L:line(`HAC_World growth over baseline: +{full.descendants - base.descendants} descendants, +{full.baseParts - base.baseParts} BaseParts`)
	censusLine(L, "ReplicatedStorage.HAC.Assets (templates)", game:GetService("ReplicatedStorage"):FindFirstChild("HAC") and game.ReplicatedStorage.HAC:FindFirstChild("Assets"))
	local hb1 = heartbeat(3)
	L:line(`server Heartbeat 3 s (busy): frames={hb1.frames} avg={string.format("%.2f", hb1.avgMs)} ms p95={string.format("%.2f", hb1.p95Ms)} ms max={string.format("%.2f", hb1.maxMs)} ms`)
	L:check("B2 server heartbeat avg <= 20 ms with every plot full (Studio, this PC)", hb1.avgMs <= 20, string.format("%.2f", hb1.avgMs))
	ok, statsLine = pcall(function()
		local Stats = game:GetService("Stats")
		return `server Stats: InstanceCount={Stats.InstanceCount} memoryMb={string.format("%.0f", Stats:GetTotalMemoryUsageMb())}`
	end)
	L:line(if ok then statsLine else "server Stats unavailable: " .. tostring(statsLine))
	L:line("")
	L:line("NEXT (client): print(QA.CLIENT_SNIPPET), paste it into a CLIENT execute_luau standing on the own plot,")
	L:line("  once idle and once while hatching (QA_Overlap) -> frame time, Fx caps, client instance count. Then QA.cleanup().")
	return L:text()
end

function QA.cleanup(): string
	local L = Lib.new("QA_BusyPlot cleanup")
	local plots = workspace:FindFirstChild("HAC_World") and workspace.HAC_World:FindFirstChild("Plots")
	for _, p in (plots and plots:GetChildren()) or {} do
		local owner = p:GetAttribute("OwnerUserId") or 0
		if owner <= -1000 then
			L:dbg("clearPlot", p.Name)
		end
	end
	L:dbg("wipe")
	return L:text()
end

-- Paste into a CLIENT execute_luau (Play). Reads the RUNNING client's Fx stats through the client debug hook when
-- it offers "fxStats"; otherwise counts the scene (enabled emitters, Rate x Lifetime estimate, lights).
QA.CLIENT_SNIPPET = [==[
local SECONDS = 5 -- sampling window; start it, then tap Hatch (or run QA_Overlap) inside the window
local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local dts, peak = {}, { emitters = 0, particles = 0, lights = 0, fxEmitters = 0, fxParticles = 0, fxLights = 0 }
local hook = Players.LocalPlayer:FindFirstChild("HAC_ClientDebug")
local function fxStats()
	if hook then
		local ok, r = pcall(function() return hook:Invoke("fxStats") end)
		if ok and type(r) == "table" then return r, "client hook fxStats" end
	end
	local m = RS:FindFirstChild("HAC") and RS.HAC:FindFirstChild("Client") and RS.HAC.Client:FindFirstChild("Fx")
	if m then
		local ok, Fx = pcall(require, m)
		if ok and type(Fx) == "table" and Fx._stats then return Fx._stats(), "require(Fx)._stats (separate require cache: may read 0)" end
	end
	return nil, "no Fx stats available"
end
local function scene()
	local e, p, l = 0, 0, 0
	for _, d in workspace:GetDescendants() do
		if d:IsA("ParticleEmitter") and d.Enabled then e += 1; p += d.Rate * d.Lifetime.Max
		elseif d:IsA("PointLight") and d.Enabled then l += 1 end
	end
	return e, p, l
end
local conn = RunService.RenderStepped:Connect(function(dt) table.insert(dts, dt) end)
local t0, src = os.clock(), "?"
while os.clock() - t0 < SECONDS do
	local e, p, l = scene()
	peak.emitters, peak.particles, peak.lights = math.max(peak.emitters, e), math.max(peak.particles, p), math.max(peak.lights, l)
	local s; s, src = fxStats()
	if s then
		peak.fxEmitters = math.max(peak.fxEmitters, s.emitters or 0)
		peak.fxParticles = math.max(peak.fxParticles, s.particles or 0)
		peak.fxLights = math.max(peak.fxLights, s.lights or 0)
	end
	task.wait(0.1)
end
conn:Disconnect()
table.sort(dts)
local n, sum = #dts, 0
for _, d in dts do sum += d end
local over33, over50 = 0, 0
for _, d in dts do if d > 1/30 then over33 += 1 end if d > 0.05 then over50 += 1 end end
local Stats = game:GetService("Stats")
local mem = select(2, pcall(function() return Stats:GetTotalMemoryUsageMb() end))
local inst = select(2, pcall(function() return Stats.InstanceCount end))
local fx = workspace:FindFirstChild("HAC_ClientFX")
return string.format(
	"CLIENT %ds: frames=%d avg=%.2f ms p95=%.2f ms max=%.2f ms >33ms=%d >50ms=%d | Fx peak (%s): emitters=%d particles=%d lights=%d | scene peak: enabled emitters=%d est particles=%.0f pointlights=%d | client InstanceCount=%s memMb=%s HAC_ClientFX descendants=%d",
	SECONDS, n, n > 0 and sum / n * 1000 or 0, n > 0 and dts[math.max(1, math.ceil(n * 0.95))] * 1000 or 0, n > 0 and dts[n] * 1000 or 0,
	over33, over50, src, peak.fxEmitters, peak.fxParticles, peak.fxLights, peak.emitters, peak.particles, peak.lights,
	tostring(inst), tostring(tonumber(mem) and math.floor(tonumber(mem) :: number) or mem), fx and #fx:GetDescendants() or -1)
]==]

return setmetatable(QA, { __call = run })
