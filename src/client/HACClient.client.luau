-- Hatch a City client entry point. Modules live in ReplicatedStorage.HAC.Client (synced from src/client).
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ClientFolder = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Client")
local State = require(ClientFolder:WaitForChild("State"))
local World = require(ClientFolder:WaitForChild("World"))
local Hud = require(ClientFolder:WaitForChild("Hud"))
local optionalMods: any = {}

-- Optional egg-pass modules (W3 Fx / Sfx, W2 HatchSequence): init them before anything plays. All guarded: the game
-- runs without any of them (Hud and World call them only through guarded lookups). docs/CITY_CHARM.md section 4.
do
	local UI = require(ClientFolder:WaitForChild("UI"))
	local function reduced()
		return UI.Motion.reduced
	end
	local function optional(name: string): any
		local m = ClientFolder:FindFirstChild(name)
		if not (m and m:IsA("ModuleScript")) then
			return nil
		end
		local ok, mod = pcall(require, m)
		if not ok then
			warn("[HAC] " .. name .. " failed to load: " .. tostring(mod))
		end
		return if ok and type(mod) == "table" then mod else nil
	end
	local function init(mod: any, name: string, cfg: any)
		if mod and type(mod.init) == "function" then
			local ok, err = pcall(mod.init, cfg)
			if not ok then
				warn("[HAC] " .. name .. ".init failed: " .. tostring(err))
			end
		end
	end
	local Fx, Sfx = optional("Fx"), optional("Sfx")
	init(Fx, "Fx", { reducedMotion = reduced })
	init(Sfx, "Sfx", { reducedMotion = reduced, volume = 1 })
	local Seq = optional("HatchSequence")
	init(Seq, "HatchSequence", { Fx = Fx, Sfx = Sfx, Hud = Hud })
	optionalMods = { Fx = Fx, Sfx = Sfx, HatchSequence = Seq }
end

State.start()
require(ClientFolder:WaitForChild("Sky")).start() -- M11 B10 day-night driver: before World, whose window lights read the clock
World.start()
Hud.start()
-- M10 A17: cosmetic residents walking out of placed Cozy Cottages (client only; optional, guarded)
do
	local mod = ClientFolder:FindFirstChild("Residents")
	local ok, err = pcall(function()
		if mod then
			require(mod).start()
		end
	end)
	if not ok then
		warn("[HAC] Residents.start: " .. tostring(err))
	end
end
-- M11 B12: Santa and his corner while it snows (client only; cosmetic plus his shop prompt; optional, guarded)
do
	local mod = ClientFolder:FindFirstChild("Santa")
	local ok, err = pcall(function()
		if mod then
			require(mod).start()
		end
	end)
	if not ok then
		warn("[HAC] Santa.start: " .. tostring(err))
	end
end

-- M11 B18: the night sky (client only; aurora, moon, stars, shooting stars; optional, guarded)
do
	local mod = ClientFolder:FindFirstChild("NightSky")
	local ok, err = pcall(function()
		if mod then
			require(mod).start()
		end
	end)
	if not ok then
		warn("[HAC] NightSky.start: " .. tostring(err))
	end
end

-- M12 B32: the road markings glide with the moving lanes (client only; cosmetic; optional, guarded)
do
	local mod = ClientFolder:FindFirstChild("RoadCue")
	local ok, err = pcall(function()
		if mod then
			require(mod).start()
		end
	end)
	if not ok then
		warn("[HAC] RoadCue.start: " .. tostring(err))
	end
end

-- M13P3 B60: the city wall prototype (client only; every plot from its WallTier attribute; optional, guarded)
do
	local mod = ClientFolder:FindFirstChild("WallView")
	local ok, err = pcall(function()
		if mod then
			require(mod).start()
		end
	end)
	if not ok then
		warn("[HAC] WallView.start: " .. tostring(err))
	end
end
do local ok, err = pcall(function() require(ClientFolder:WaitForChild("Nameplates")).start() end) if not ok then warn("[HAC] Nameplates.start: " .. tostring(err)) end end -- M14 P3 N1: the City Level badge above avatars
do local ok, err = pcall(function() require(ClientFolder:WaitForChild("FarPlots")).start() end) if not ok then warn("[HAC] FarPlots.start: " .. tostring(err)) end end -- M14 P4 L3: far plots drawn as blocks
do local ok, err = pcall(function() require(ClientFolder:WaitForChild("BuildingMotion")).start() end) if not ok then warn("[HAC] BuildingMotion.start: " .. tostring(err)) end end -- M14 P4 M2: placed animation layer one (lights breathe, residents move)
do local ok, err = pcall(function() require(ClientFolder:WaitForChild("SeeThrough")).start() end) if not ok then warn("[HAC] SeeThrough.start: " .. tostring(err)) end end -- M15 PB FK5: the building the camera is inside fades
-- M15 PB ST3 begin
do local ok, err = pcall(function() require(ClientFolder:WaitForChild("SignFade")).start() end) if not ok then warn("[HAC] SignFade.start: " .. tostring(err)) end end -- M15 PB ST3: a sign board the camera is behind, or that hides the avatar, fades
-- M15 PB ST3 end

-- Studio-only automation hook for verification (same functions the buttons call). Not created in live servers.
if require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("Playtest")).devPlace() then
	task.spawn(function() -- Playtest console (owner, 2026-11-18): F2, in Studio and for admins on the playtest place
		local ok, err = pcall(function()
			require(ClientFolder:WaitForChild("PlaytestConsole")).start(require(ClientFolder:WaitForChild("Sky")))
		end)
		if not ok then
			warn("[HAC] PlaytestConsole: " .. tostring(err))
		end
	end)
end
if game:GetService("RunService"):IsStudio() then
	local Placement = require(ClientFolder:WaitForChild("Placement"))
	local pulseDbg: any = {} -- M11 B13 "windowPulse": the debug pulse's undo and held clock
	local UI = require(ClientFolder:WaitForChild("UI"))
	local hook = Instance.new("BindableFunction")
	hook.Name = "HAC_ClientDebug"
	;(Hud :: any).panelLog = {} -- A19 playtest log: Hud.openModal appends {wall, panel} for every panel opened
	task.spawn(function() -- B07 playtest log: a "view:build" / "view:plot" / "view:walk" row when the view changes
		local last = "walk"
		while true do
			task.wait(0.5)
			local view = if Placement.active ~= nil then "build" elseif Placement.plotView then "plot" else "walk"
			local log = (Hud :: any).panelLog
			if view ~= last and log and #log < 5000 then
				table.insert(log, { wall = workspace:GetServerTimeNow(), panel = "view:" .. view })
			end
			last = view
		end
	end)
	hook.OnInvoke = function(cmd: string, a: any, b: any, c: any, d: any, e: any): any
		if cmd == "state" then
			return State.state
		-- ===== M15 A3 (W7) income card hooks BEGIN =====
		elseif cmd == "incomeCard" then
			-- the selected building's income card: {id, index, lines, perMin, perTick, base, stars, explained, visible, pos,
			-- size} or nil. a = index: IncomeCard.linesFor(State.state, a) without a selection (pure).
			local IncomeCard = require(ClientFolder:WaitForChild("IncomeCard")) :: any
			if type(a) == "number" then
				return IncomeCard.linesFor(State.state, a)
			end
			return IncomeCard.debugInfo()
		elseif cmd == "incomeCards" then
			-- every own building's card lines (pure) + the HUD chip's text and state.income.perMinute
			local IncomeCard = require(ClientFolder:WaitForChild("IncomeCard")) :: any
			local out = {}
			for i in (State.state and State.state.items) or {} do
				out[i] = IncomeCard.linesFor(State.state, i)
			end
			local chip = nil
			for _, d in game:GetService("Players").LocalPlayer.PlayerGui:GetDescendants() do
				if d:IsA("TextLabel") and string.match(d.Text, "^%+[%w%.]+/min$") then
					chip = d.Text
					break
				end
			end
			return { cards = out, perMinute = State.state and State.state.income and State.state.income.perMinute, chip = chip }
		-- ===== M15 A3 (W7) income card hooks END =====
		elseif cmd == "panelLog" then
			-- A19: panels opened this session (a = true also empties the list)
			local out = (Hud :: any).panelLog
			if a == true then
				(Hud :: any).panelLog = {}
			end
			return out
		elseif cmd == "preview" then
			UI.setPreview(a)
			-- M14 M1: b = a display scale for stills of a frame taller than the Studio viewport (a UIScale "PreviewFit" on
			-- each GUI root; layout still reads the preview size). No b, or no frame: removed.
			for _, e in UI.guis do
				local sc = e.Root:FindFirstChild("PreviewFit")
				if a and tonumber(b) then
					sc = sc or Instance.new("UIScale")
					sc.Name = "PreviewFit"
					sc.Scale = tonumber(b)
					sc.Parent = e.Root
				elseif sc then
					sc:Destroy()
				end
			end
			return true
		elseif cmd == "moveTo" then
			Placement.moveTo(a, b)
			return Placement.active
		-- placement (docs/PLACEMENT_NOTES.md section 9) -------------------------------------------------------------
		elseif cmd == "placeInfo" then
			-- phase, ghost {x, z, r, valid, reason, hint, visual}, stand-in jobs {state, replyMs, swapMs}, requests in
			-- flight, camera mode, plot view, selection, Done / Undo visible, timings
			return Placement.debugInfo()
		elseif cmd == "placeAt" then
			-- a = id, b = x, c = z, d = r (0..3): the real path (ghost -> Place -> stand-in -> request); returns placeInfo.
			-- Free-build pass: e = "snap" | "free" switches to the pose form: b = cx, c = cz (cells), d = rot (degrees)
			Placement.placeAt(a, tonumber(b) or 0, tonumber(c) or 0, tonumber(d) or 0, if e == "snap" or e == "free" then e else nil)
			return Placement.debugInfo()
		elseif cmd == "undo" then
			-- Comfort build: press the Undo bar's button (the real path); returns placeInfo (see .undo)
			Placement.undo()
			return Placement.debugInfo()
		elseif cmd == "setMode" then
			-- a = "snap" | "free" (anything else: toggle); returns placeInfo (poseMode, ghost pose)
			if a == "snap" or a == "free" then
				Placement.setMode(a)
			else
				Placement.toggleMode()
			end
			return Placement.debugInfo()
		elseif cmd == "moveToPose" then
			-- a = cx, b = cz (cells): the ghost centre, quantized to the current mode
			Placement.moveToPose(tonumber(a) or 0, tonumber(b) or 0)
			return Placement.debugInfo()
		elseif cmd == "mouseMove" then
			-- fix pass B (A2): one mouse move event at GUI px (a, b) through Placement's own move handler (SIMULATED: the
			-- MCP mouse tool sends one move per ~0.3 s, too coarse for the flick's velocity test)
			if Placement.debugMouseMove then
				Placement.debugMouseMove(tonumber(a) or 0, tonumber(b) or 0)
			end
			return true
		elseif cmd == "pickUpPose" then
			-- a = cx, b = cz: pick up the item whose centre is exactly there (free poses)
			Placement.pickUpPose(tonumber(a) or 0, tonumber(b) or 0)
			return Placement.debugInfo()
		elseif cmd == "selectPose" then
			Placement.selectPose(tonumber(a), tonumber(b))
			return Placement.debugInfo()
		elseif cmd == "beginPlace" then
			-- a = id, b = {x, z, r, kind, cx, cz, rot, mode} (all optional): a ghost without confirming (then moveTo /
			-- rotate / confirm). cx / cz / rot = free pose (cells, degrees); mode = "snap" | "free" sets the mode first
			local o = type(b) == "table" and b or {}
			if o.mode == "snap" or o.mode == "free" then
				Placement.setMode(o.mode)
			end
			Placement.begin({ kind = o.kind or (if require(ReplicatedStorage.HAC.Shared.Buildings).byId[a] then "building" else "decor"), id = a, x = o.x, z = o.z, r = o.r, cx = o.cx, cz = o.cz, rot = o.rot })
			return Placement.debugInfo()
		elseif cmd == "rotate" then
			Placement.rotate(if a == -1 then -1 else 1)
			return Placement.debugInfo()
		elseif cmd == "confirm" then
			Placement.confirm()
			return Placement.debugInfo()
		elseif cmd == "pickUp" then
			Placement.pickUp(tonumber(a) or 0, tonumber(b) or 0)
			return Placement.debugInfo()
		elseif cmd == "select" then
			Placement.select(tonumber(a), tonumber(b))
			return Placement.debugInfo()
		elseif cmd == "cancelPlace" then
			Placement.cancel()
			return Placement.debugInfo()
		elseif cmd == "donePlace" then
			Placement.done()
			return Placement.debugInfo()
		elseif cmd == "setViewport" then
			-- SIMULATED phone frame of a x b px (nil clears): fires the same relayout path as turning a real phone, so the
			-- land dialog, reveal card, Inventory, Plot / Build view, confirm bar and action bar re-lay out while open
			local w, h = tonumber(a), tonumber(b)
			UI.setPreview(if w and h then Vector2.new(w, h) else nil)
			return { portrait = UI.isPortrait(), scale = UI.scale(), land = Hud.landOpen(), place = Placement.debugInfo() }
		elseif cmd == "icons" then
			return UI.iconLoadReport()
		elseif cmd == "welcome" then
			Hud.maybeWelcomeBack(State.state, true)
			return true
		elseif cmd == "reveal" then
			Hud.showReveal(a, b) -- b: optional opts, e.g. {source = "observer"}; cards queue (see info.revealQueued)
			return true
		elseif cmd == "close" then
			Hud.closeModal()
			return true
		elseif cmd == "visit" then
			local r = Hud.goVisit(a)
			return { ok = r.ok, err = r.err }
		elseif cmd == "myPlot" then
			return Hud.myPlot() -- M14 T1: the same function as the "My Plot" button's onClick (a real press is not this)
		elseif cmd == "promptInfo" then
			-- world prompts: per prompt {id, kind, dist, shown, interactive, alpha, k, drawn {x,y,w,h}, button {w,h}}
			return require(ClientFolder:WaitForChild("Prompts")).debugInfo()
		elseif cmd == "promptDecide" then
			-- the pure size/visibility rule: a = distance (studs), b = {focused = bool, scale = hud scale}
			local opts = type(b) == "table" and b or {}
			return require(ClientFolder:WaitForChild("Prompts")).decide(tonumber(a), opts.focused == true, tonumber(opts.scale) or 1)
		elseif cmd == "openShop" then
			-- opens the shop panel without a prompt (never auto-closes); the real path is the shop prompt.
			-- b = a vendor (Shop.VENDORS: "standard" = the eight ladder rows, "premium" = the Void row (M13P3 B72: for sale), "santa" =
			-- Santa's panel, his rows only, "garden" = the Garden Stall's decor panel (M13P2 B51)), nil = "standard"; c = a row key whose
			-- Odds view to open at once (the same openOdds the row's Odds button calls)
			local sp = require(ClientFolder:WaitForChild("ShopPanel"))
			sp.open(a, b)
			if type(c) == "string" then
				sp.openOdds(c)
			end
			return true
		elseif cmd == "closeShop" then
			require(ClientFolder:WaitForChild("ShopPanel")).close()
			return true
		elseif cmd == "shopInfo" then
			return require(ClientFolder:WaitForChild("ShopPanel")).debugInfo()
		elseif cmd == "decorInfo" then
			-- M13P2 B51: the Garden Stall panel (opened with "openShop", nil, "garden"): tiles, words, previews
			return require(ClientFolder:WaitForChild("DecorStall")).debugInfo()
		elseif cmd == "decorBuy" then
			-- M13P2 B51: a = decor id: the open stall tile's Buy handler (one BuyDecor through the Request remote); yields
			local ds = require(ClientFolder:WaitForChild("DecorStall"))
			ds.press(a)
			return ds.debugInfo()
		elseif cmd == "decorTab" then
			-- M14 P4 DC1: a = group ("garden" | "street" | "lights" | "winter"): the same handler as a tab tap
			local ds = require(ClientFolder:WaitForChild("DecorStall"))
			ds.setTab(a)
			return ds.debugInfo()
		elseif cmd == "visitPreview" then
			-- Visit list with `a` (default 3) FAKE player rows, labelled "(preview)", for layout checks only
			Hud.openVisit({ preview = tonumber(a) or 3 })
			return true
		elseif cmd == "coinPops" then
			-- show this tick's coin pops for `a` coins now (real buildings, real perItem; display only)
			return Hud.coinPops(State.state, tonumber(a) or 10)
		elseif cmd == "coinPopInfo" then
			-- comfort M2: {last60s, lastAmount, total, lastAgo}: one pop per income tick, at the wallet
			return Hud.coinPopInfo()
		elseif cmd == "toastInfo" then
			-- comfort M2: {current = {text, priority, shownFor, seconds} | false, queued, queue, shown, merged, dropped}
			return Hud.toastInfo()
		elseif cmd == "toast" then
			-- comfort M2: a = words, b = seconds?, c = priority? ("error" | "reward" | "info" | "social"); returns toastInfo
			Hud.toast(tostring(a), tonumber(b), if type(c) == "string" then c else nil)
			return Hud.toastInfo()
		elseif cmd == "reactToast" then
			-- comfort M2: a = name, b = words ("waved"): the owner's reaction toast path (merges within 3 s)
			Hud.toastReaction(tostring(a), if type(b) == "string" then b else "waved")
			return Hud.toastInfo()
		elseif cmd == "wallet" then
			local w = Hud.el.wallet
			return { text = w and w.chip.Label.Text or false, rate = w and w.rate.Text or false, coins = State.state and State.state.coins or false, pops = Hud.popsShown }
		elseif cmd == "hatch" then
			-- same path as the cradle's Hatch button (World.onHatch -> Hud.onHatch -> HatchSequence)
			local rec = World.cradleRecord(a)
			local uid = rec and rec.model:GetAttribute("EggUid")
			if not (World.onHatch and uid and uid ~= "") then
				return { ok = false, err = "no_egg" }
			end
			World.onHatch(a, uid)
			return { ok = true, eggUid = uid }
		elseif cmd == "fxStats" then
			local Fx, Sfx, Seq = optionalMods.Fx, optionalMods.Sfx, optionalMods.HatchSequence
			return {
				fx = Fx and Fx._stats() or false,
				sfx = Sfx and Sfx._stats() or false,
				sequences = Seq and Seq.debugInfo and Seq.debugInfo() or false,
			}
		elseif cmd == "clock" then
			-- M10 A14 / M11 B10: a Sky hold for captures (a = hours 0..24 pins this client's clock; "auto" releases it and
			-- the cycle resumes at the true time; nil = read only; b = hold token, default "debug"). Returns Sky.info().
			if not game:GetService("RunService"):IsStudio() then
				return nil
			end
			local Sky = require(ClientFolder:WaitForChild("Sky"))
			if type(a) == "number" or a == "auto" then
				Sky.hold(b or "debug", if a == "auto" then nil else a)
			end
			return Sky.info()
		elseif cmd == "nightSky" then
			-- M11 B18: a = "shoot" launches a shooting star now (if the sky is up; b = slow-down factor for captures);
			-- returns NightSky.info()
			local NightSky = require(ClientFolder:WaitForChild("NightSky"))
			if a == "shoot" then
				NightSky.shootNow(b)
			end
			return NightSky.info()
		elseif cmd == "snow" then
			-- M10 A26: the snowfall as this client shows it (World.snowInfo): festive, attribute, emitting, rate, eligible
			-- models, snowy Base meshes, white classic roof parts, stage-1 lights and how many are fully warm
			return World.snowInfo()
		elseif cmd == "windowPulse" then
			-- M11 B13: a = "wave" (Mythic times) | "flare" (Celestial times) starts World.windowPulse from cradle 1 (b = a
			-- sequence time to hold it at, else it runs live) | "at" (b = the held time) | "stop" (its undo, at once)
			if not game:GetService("RunService"):IsStudio() then
				return nil
			end
			if a == "wave" or a == "flare" then
				local rec = World.cradleRecord(1)
				local opts: any = if a == "wave" then { kind = "wave", t0 = 3.45, t1 = 4.30, t2 = 5.25 }
					else { kind = "flare", t = 4.21, ramp = 0.2, hold = 0.59, fade = 0.8 }
				opts.origin = rec and rec.model:GetPivot().Position
				pulseDbg.token = if type(b) == "number" then { t = b } else nil
				opts.now, opts.token = opts.t0 or opts.t, pulseDbg.token
				pulseDbg.stop = World.windowPulse(opts)
			elseif a == "at" and pulseDbg.token then
				pulseDbg.token.t = tonumber(b) or pulseDbg.token.t
			elseif a == "stop" and pulseDbg.stop then
				pulseDbg.stop()
				pulseDbg.stop, pulseDbg.token = nil, nil
			end
			return { started = pulseDbg.stop ~= nil, held = pulseDbg.token and pulseDbg.token.t or false }
		elseif cmd == "fxPlan" then
			-- M11 (B21): one Fx v2 vocabulary plan on a real building: a = plan name, b = model name prefix (or nil: in
			-- front of the camera), c = extra opts
			local Fx = optionalMods.Fx
			return if Fx and Fx.demo then Fx.demo(a, b, c) else false
		elseif cmd == "fxWatch" then
			-- sample Fx._stats() every frame for `a` seconds (yields); returns the peaks
			local Fx = optionalMods.Fx
			if not Fx then
				return false
			end
			local peak = { emitters = 0, particles = 0, lights = 0, ringBlocks = 0, active = 0, meshes = 0, frames = 0 }
			local t0 = os.clock()
			while os.clock() - t0 < (tonumber(a) or 5) do
				local st = Fx._stats()
				for k in peak do
					if type(st[k]) == "number" and st[k] > peak[k] then
						peak[k] = st[k]
					end
				end
				peak.frames += 1
				game:GetService("RunService").RenderStepped:Wait()
			end
			peak.after = Fx._stats()
			return peak
		elseif cmd == "seqDebug" then
			-- Studio-only capture aids: {timeScale = n, freezeAt = "pop" | seconds | false}
			local Seq = optionalMods.HatchSequence
			if not (Seq and Seq.debug) then
				return false
			end
			if type(a) == "table" then
				if a.timeScale ~= nil then
					Seq.debug.timeScale = tonumber(a.timeScale) or 1
				end
				if a.freezeAt ~= nil then
					Seq.debug.freezeAt = if a.freezeAt == false then nil else a.freezeAt
				end
				-- M11 (B20): dummyTakeover = true -> the NEXT own hatch runs the test camera track, colour ramp and
				-- showcase token; stall = true stops every sequence's step (watchdog test); errorAt = n -> step throws once
				if a.dummyTakeover ~= nil then
					Seq.debug.dummyTakeover = a.dummyTakeover == true
				end
				if a.stall ~= nil then
					Seq.debug.stall = a.stall == true
				end
				if a.errorAt ~= nil then
					Seq.debug.errorAt = if a.errorAt == false then nil else tonumber(a.errorAt)
				end
				if a.tierError ~= nil then -- M11 (B21): every tier-module call throws (module-error test)
					Seq.debug.tierError = a.tierError == true
				end
				if a.log ~= nil then -- M11 (B21): timestamped marker / beat / sound / effect log (true = start a new one)
					Seq.debug.log = if a.log == true then {} else nil
				end
				if a.skip == true and Seq.debugSkip then -- M11 (B21): skip every own sequence (as the tap does)
					Seq.debugSkip()
				end
			end
			if not Seq.debug.freezeAt and optionalMods.Fx and optionalMods.Fx.debugTimeScale then
				optionalMods.Fx.debugTimeScale(math.clamp(Seq.debug.timeScale, 0, 1))
			end
			return { timeScale = Seq.debug.timeScale, freezeAt = Seq.debug.freezeAt or false, running = Seq.debugInfo(),
				dummyTakeover = Seq.debug.dummyTakeover == true, stall = Seq.debug.stall == true, errorAt = Seq.debug.errorAt or false,
				tierError = Seq.debug.tierError == true, log = Seq.debug.log or false }
		-- M13P3 B61 sounds begin (M13P3 B72: the `voidReveal` stub is gone; a real Void hatch: server grant + forceNextRoll)
		elseif cmd == "sounds" then
			-- a = true / false: the Settings "Sounds" row's own handler (Hud.setSounds: applies at once, saves SetSetting);
			-- b = true also opens the Settings panel. Returns the effective switch and Sfx's group volume / playing voices
			if b == true then
				Hud.openSettings()
			end
			if type(a) == "boolean" then
				Hud.setSounds(a)
			end
			local st = optionalMods.Sfx and optionalMods.Sfx._stats() or {}
			local s = State.state
			return { on = Hud.soundsOn(), saved = s and s.settings and s.settings.sounds, groupVolume = st.groupVolume,
				playing = st.playing, enabled = st.enabled }
		-- M13P3 B61 sounds end
		-- M13P3 B72: ("openBook", book?) = the HUD Book button's handler (Hud.openBlueprint), e.g. "void"
		elseif cmd == "openBook" then
			Hud.openBlueprint(if type(a) == "string" then a else nil)
			return true
		-- M13P3 B72: ("motion", on) = the Less motion row's save (SetSetting reducedMotion, the real request); the HUD
		-- follows the server's state push as it does after a tap. Returns the saved value.
		elseif cmd == "motion" then
			local r = State.request("SetSetting", { key = "reducedMotion", value = a == true }, "setting")
			return { ok = r.ok == true, err = r.err }
		elseif cmd == "openInventory" then
			-- a = tab ("eggs" | "buildings" | "decor", default: the tab with something new), b = {cradle = i}
			Hud.openInventory(a, type(b) == "table" and b or nil)
			return true
		elseif cmd == "inventoryInfo" then
			-- open/tab/theme/chooser, entries, cols, cellW, active (bound) cells, pool, canvas, drawn rects of up to 12 rows
			local Inv = ClientFolder:FindFirstChild("Inventory")
			local ok, mod = pcall(require, Inv)
			return if ok and mod and mod.debugInfo then mod.debugInfo() else false
		elseif cmd == "inventoryPreview" then
			-- Buildings tab with `a` (default 60) FAKE rows labelled "(preview)" across six rarities and three themes;
			-- tapping one only toasts. Layout / virtualisation check only.
			Hud.openInventory("buildings", { preview = tonumber(a) or 60 })
			return true
		elseif cmd == "rarityPreview" then
			-- the six rarity tags (shape + word) at reveal and list sizes in one dialog
			return Hud.rarityPreview()
		elseif cmd == "landConfirm" then
			-- the land confirm dialog with offer `a` (nil asks LandView.offer()); never buys by itself
			return Hud.confirmLand(type(a) == "table" and a or nil)
		elseif cmd == "levelUp" then
			-- the City Level-up banner for level `a` with unlock line `b` (display only; nothing is granted)
			Hud.celebrateLevel(tonumber(a) or 2, if type(b) == "string" then b else nil, nil)
			return Hud.lastCelebration
		elseif cmd == "info" then
			local v = Hud.visiting
			local invOk, Inv = pcall(require, ClientFolder:FindFirstChild("Inventory"))
			local inv = if invOk and Inv and Inv.debugInfo then Inv.debugInfo() else false
			return {
				guide = Hud.guide and Hud.guide.on or false,
				visiting = v and { ownerId = v.ownerId, name = v.name, canReact = v.canReact } or false,
				reactLog = Hud.reactLog, lastHatchPeak = Hud.lastHatchPeak, pops = World.pops, emotes = World.emotes,
				lastReactToast = Hud.lastReactToast, inventory = inv,
				blocked = Placement.blocked, revealQueued = Hud.revealQueued(), revealsShown = Hud.revealsShown,
				lastRevealClose = Hud.lastRevealClose, lastReveal = Hud.lastReveal and {
					id = Hud.lastReveal.id, rarity = Hud.lastReveal.rarity, rank = Hud.lastReveal.rank,
					frames = Hud.lastReveal.frames, tag = Hud.lastReveal.tag,
				} or false,
				level = Hud.el and Hud.el.level and { chip = Hud.el.level.chip.Label.Text, goal = Hud.el.level.goal.Text } or false,
				city = State.cityLevel(State.state), coachGhostYield = Hud.coachGhostYield or false,
				land = Hud.land and { open = Hud.landOpen(), pending = Hud.land.pending, sent = Hud.land.sent, result = Hud.land.result or false, status = Hud.land.status or false, relayouts = Hud.land.relayouts or 0 } or false,
				lastCelebration = Hud.lastCelebration or false,
				revealRelayouts = Hud.revealRelayouts or 0, lastRevealCollection = Hud.lastReveal and Hud.lastReveal.collection or false,
				portrait = UI.isPortrait(),
			}
		-- comfort M1 (docs/COMFORT_BUILD.md R4): requests, lost replies, words ------------------------------------------
		elseif cmd == "netStats" then
			-- per action: {sent, retried, replayed, lost, settledDone, settledNot} since the last reset (a = true resets
			-- after reading). Pair with the server's HAC_Debug "netCounters" (received / applied / replayed / dropped) and
			-- "netSim" {failNext = "after", action = "BuyEgg", times = n} to prove one charge per tap.
			local out = {}
			for action, t in State.netStats do
				out[action] = table.clone(t)
			end
			if a == true then
				table.clear(State.netStats)
			end
			return out
		elseif cmd == "words" then
			-- a = a code (b = optional reply, e.g. {result = {need = 94}}): its words; nil a: the whole code -> words table
			if type(a) == "string" then
				return State.friendly(a, if type(b) == "table" then b else nil)
			end
			return State.wordTable()
		elseif cmd == "reasonFor" then
			-- a = action, b = ctx (see State.reasonFor): {code, words} of a greyed button
			local code, words = State.reasonFor(a, b)
			return { code = code or false, words = words or false }
		elseif cmd == "residents" then
			-- M10 A17: a = "spawn" (nearest eligible Cozy Cottage, now) | "clear" | "check" | seconds (hold) | "go" | nil:
			-- {active, folderInstances, heartbeat, blocked, spawned, despawned, why, lastSkip, residents}
			local mod = ClientFolder:FindFirstChild("Residents")
			return if mod then require(mod).debug(a) else false
		elseif cmd == "santa" then
			-- M11 B12: a = nil | "info" | "greet" | "sold" | "alt" | "hold" (b = clip, c = seconds, d = corner seconds) | "go":
			-- {built, layout, folderInstances, connections, promptRegistered, clip, posing, still, sfx*, lightsHook, ...}
			if not game:GetService("RunService"):IsStudio() then
				return nil
			end
			local mod = ClientFolder:FindFirstChild("Santa")
			return if mod then require(mod).debug(a, b, c, d) else false
		elseif cmd == "chars" then
			-- M14 P5 CM1: the seller characters (CharacterMotion.debug): a = nil | "info" | "play" (b = id, c = clip) |
			-- "trigger" (b = id, c = greet / thanks / shrug, d = coins / gems) | "hold" (b = id, c = clip or nil, d = t) |
			-- "cost" | "reset" | "fixture" (b = true / false) | "inject" (b = module name, c = table) | "rebuild" | "slot" (b = id)
			return require(ClientFolder:WaitForChild("CharacterMotion")).debug(a, b, c, d)
		elseif cmd == "shopPoint" then
			-- M14 P5 CM1 r3: the guide arrow's target (Hud.shopPoint) and every seller prompt's anchor, to compare
			local P = require(ClientFolder:WaitForChild("Prompts"))
			local out = { guide = Hud.shopPoint and Hud.shopPoint() or false, guideOn = Hud.guide and Hud.guide.on or false }
			for _, id in { "shop", "shop_premium", "shop_garden", "santa" } do
				out[id] = P.anchorById(id) or false
			end
			out.firstOfKindShop = P.anchorOf("shop") or false
			return out
		elseif cmd == "sellerEvents" then
			-- M14 P5 CM1: the panels' signal log (the last 20 {vendor, kind, currency, at})
			return require(ClientFolder:WaitForChild("SellerEvents")).log
		elseif cmd == "shopTapOff" then
			-- M14 P5 CM1: a tap on the open egg panel's greyed Buy of row `a` (ShopPanel's own handler; sends nothing)
			local sp = require(ClientFolder:WaitForChild("ShopPanel"))
			sp.tapOff(a)
			return sp.debugInfo()
		elseif cmd == "decorTapOff" then
			-- M14 P5 CM1: a tap on the Garden Stall's greyed Buy of decor `a` (DecorStall's own handler; sends nothing)
			local ds = require(ClientFolder:WaitForChild("DecorStall"))
			ds.tapOff(a)
			return ds.debugInfo()
		-- M13 B42 QA: the hour autopilot (studio/QA_M13_Autopilot.luau). Each command runs a button's function; buy and
		-- claim are local functions in ShopPanel / Hud, so their two commands repeat that function's request exactly.
		elseif cmd == "qaPeek" then
			-- one light read per autopilot tick: reveal card, ghost, Build view, open dialogs
			local lr, ga = Hud.lastReveal, Placement.active
			local sp = require(ClientFolder:WaitForChild("ShopPanel"))
			return {
				revealOpen = lr ~= nil and lr.kit ~= nil and Hud.isOpen(lr.kit), revealId = lr and lr.id or false,
				revealsShown = Hud.revealsShown or 0, revealQueued = Hud.revealQueued(),
				placing = ga ~= nil, ghost = ga and { id = ga.id, cx = ga.cx, cz = ga.cz, valid = ga.valid == true, reason = ga.reason or false, hint = ga.hint or false } or false,
				plotView = Placement.plotView, blocked = Placement.blocked, modal = Hud.isOpen(),
				shopVendor = sp.vendor() or false, landOpen = Hud.landOpen(), visitOpen = Hud.visitOpen(),
			}
		elseif cmd == "warmEgg" then
			-- the Inventory Eggs tab row's one click (Inventory.luau activate -> host.warm(nil, nil, eggType))
			local r = Hud.warm(nil, nil, a)
			return { ok = r.ok == true, err = r.err, cradle = type(r.result) == "table" and r.result.cradle or nil }
		elseif cmd == "shopBuy" then
			-- the open panel row's Buy (ShopPanel.luau buy(fam)): same gate (ShopPanel.reason), one new nonce, same payload
			-- and in-flight key; buy() is local, so its cooldown, pending row and accent are not run
			local sp = require(ClientFolder:WaitForChild("ShopPanel"))
			local s = State.state
			local offer = nil
			for _, o in (s and s.shop and s.shop.offers) or {} do
				if (o.key or o.family) == a and o.vendor == sp.vendor() then
					offer = o
				end
			end
			if not offer then
				return { ok = false, err = "no_row" }
			end
			local code = sp.reason(s, offer)
			if code then
				if code == "not_enough_gems" then
					sp.openGemsCard(a) -- M14 P3 C2: the greyed gem Buy's card
				end
				return { ok = false, err = code, localOnly = true }
			end
			-- M14 P3 C2: the panel's own payload (a gem row also sends gems = its price)
			-- M14 P5 CM1: the same seller signal the panel's buy() sends (thanks / shrug of this seller, taken at send)
			local seller = require(ClientFolder:WaitForChild("SellerEvents")).ticket(sp.vendor())
			local r = State.request("BuyEgg", sp.buyPayload(offer, State.newNonce()), "buy")
			if r.ok then
				seller.purchase()
			else
				seller.refused(r.err)
			end
			if r.ok then
				Hud.toast("Egg in your Inventory! Warm it in a cradle", 3)
			elseif r.err == "not_enough_gems" then
				sp.openGemsCard(a)
			else
				Hud.toastReply(r, 3)
			end
			return { ok = r.ok == true, err = r.err, price = offer.price, currency = offer.currency, result = r.result }
		elseif cmd == "openGoals" then
			Hud.openWishes(a) -- the HUD's Goals button
			return true
		elseif cmd == "claimGoal" then
			-- a goal row's Claim (Hud.luau claim(fam, uid)): same request and toast; claim() is local, so no star accent
			local r = State.request("ClaimWish", { family = a, uid = b }, "claim")
			if r.ok then
				Hud.toast("Goal done!", 3, "reward")
			else
				Hud.toastReply(r, 3)
			end
			return { ok = r.ok == true, err = r.err, coins = type(r.result) == "table" and r.result.coinsAdded or nil }
		elseif cmd == "landBuy" then
			-- the land dialog's Buy (Hud.buyLand, after landConfirm opened the dialog)
			Hud.buyLand()
			local i = Hud.land
			return { ok = i ~= nil and i.done == true, err = i and i.lastReply and i.lastReply.err or nil, result = i and i.result or nil }
		-- M13P3 B71: the Charter panel through its own handlers. a = "strip" (b = vendor: opens that Egg Shop panel, then
		-- the strip's Open) | "row" (b = row key: the locked row's padlock press) | "hold" (the sign button's press) |
		-- "release" (its release) | "off" (the greyed button's tap) | "close" | "holdSeconds" (b) | "info" (nil too). Returns CharterPanel.debugInfo().
		-- M14 M1 (the Rebirth menu): "hud" = the HUD Rebirth button's action; "button" = Hud.rebirthButtonInfo() (rects, badge).
		elseif cmd == "charter" then
			local sp = require(ClientFolder:WaitForChild("ShopPanel"))
			local cp = require(ClientFolder:WaitForChild("CharterPanel"))
			if a == "hud" then
				Hud.openRebirth() -- M14 M1: the HUD Rebirth button's own action
			elseif a == "button" then
				return Hud.rebirthButtonInfo()
			elseif a == "strip" then
				sp.open(nil, b)
				sp.refresh()
				sp.openCharter()
			elseif a == "row" then
				sp.open(nil, "standard")
				sp.lockTap(b)
			elseif a == "hold" then
				cp.holdBegin()
			elseif a == "release" then
				cp.holdEnd()
			elseif a == "close" then
				cp.close()
			elseif a == "off" then
				cp.tapOff()
			elseif a == "holdSeconds" then
				cp.HOLD_SECONDS = tonumber(b) or 1 -- captures of the mid-hold fill only; the game uses 1
			end
			return cp.debugInfo()
		-- ===== M15 Part A, W3 / W4 (third-person aim) BEGIN: one command, everything else lives in PlaceAim.debug =====
		-- "aim", sub, ...: sub = "info" (nil too: session, camera "normal" | "top", the aim source, reach, pin, the ghost's
		-- pose and verdict, the avatar's controls) | "source" (force "mouse" | "locked" | "touch" | "gamepad"; nil = real)
		-- | "screenOf" (cx, cz -> GUI px of a pose's ground centre) | "nudge" (sx, sy: one arrow / D-pad step, screen
		-- terms) | "top" (on: the Top view) | "roundTrip" (id?, restore?: place -> move -> store -> undo through the
		-- real paths, a log per step) | "agree" (n, seed, id?: the ghost's verdict against the server's answer at n
		-- seeded poses). "placeInfo" also carries `session`, `pendingNext` and `aim`.
		elseif cmd == "aim" then
			return require(ClientFolder:WaitForChild("PlaceAim")).debug(a, b, c, d)
		-- ===== M15 Part A, W3 / W4 END =====
		-- ===== M15 Part A, W6 (client snap slots, PlaceCheck) BEGIN: one command, everything else lives in SnapCheck =====
		-- "snap", sub, ...: sub = "invariants" (n, seed, ids?: Snap start / arrow step / turns / mode switch land on the
		-- item's slots, client only) | "near" (n, seed, id?, moves?: Snap slot poses near what stands, ghost verdict
		-- against the server's Place and, with moves, Move answer) | "fill" (id, upTo: place copies until upTo decorations
		-- stand) | "clear" (id: store every placed copy of id). Studio only.
		elseif cmd == "snap" then
			return require(ClientFolder:WaitForChild("SnapCheck")).debug(a, b, c, d, e)
		-- ===== M15 Part A, W6 END =====
		-- ===== M15 Part A, W5 (placement feedback) BEGIN =====
		-- "feedback": PlaceFeedback.info() (rim, blocker, tinted model, the card's words, counters)
		elseif cmd == "feedback" then
			return require(ClientFolder:WaitForChild("PlaceFeedback")).info()
		-- ===== M15 Part A, W5 END =====
		-- ===== M15 Part A, FX1 (fix round) BEGIN =====
		-- "fx1": what the Likes bubbles and the ghost's card keep clear of, and whether they do now:
		-- {keepOut = UI.keepOutRects() (viewport px), pins = every visible Likes bubble and the GhostMark card
		-- {name, rect {x0, y0, x1, y1}}, overlaps = {pin, keepOut index} for each pin that lies on a keep-out rect}
		elseif cmd == "fx1" then
			local keep = UI.keepOutRects()
			local inset = game:GetService("GuiService"):GetGuiInset()
			local pins, overlaps = {}, {}
			for _, f in UI.pinLayer():GetChildren() do
				if f:IsA("GuiObject") and f.Visible and (f.Name == "GhostMark" or string.sub(f.Name, 1, 6) == "Likes_") then
					local p, s = f.AbsolutePosition + inset, f.AbsoluteSize
					local r = { p.X, p.Y, p.X + s.X, p.Y + s.Y }
					table.insert(pins, { name = f.Name, rect = r })
					for i, k in keep do
						if r[1] < k[3] and r[3] > k[1] and r[2] < k[4] and r[4] > k[2] then
							table.insert(overlaps, { pin = f.Name, keepOut = i })
						end
					end
				end
			end
			return { keepOut = keep, pins = pins, overlaps = overlaps }
		-- ===== M15 Part A, FX1 END =====
		-- ===== M15 Part A, FX3 (fix round 2) BEGIN =====
		-- "fx3": the selection outline (PlaceFeedback.selectInfo), the income card (IncomeCard.debugInfo: pos, size,
		-- pass, buildingBox), the Undo bar's rect, the view button's spot, zone taps, pose mode and the pin kind
		elseif cmd == "fx3" then
			local P = require(ClientFolder:WaitForChild("Placement"))
			local okI, card = pcall(function()
				return require(ClientFolder:WaitForChild("IncomeCard")).debugInfo()
			end)
			local inset = game:GetService("GuiService"):GetGuiInset()
			local function rectOf(o: any): any
				if o and o.Parent and o.Visible and o.AbsoluteSize.X > 0 then
					local p, s = o.AbsolutePosition + inset, o.AbsoluteSize
					return { p.X, p.Y, p.X + s.X, p.Y + s.Y }
				end
				return false
			end
			local pg = game:GetService("Players").LocalPlayer:FindFirstChildOfClass("PlayerGui")
			local undo = pg and pg:FindFirstChild("UndoBar", true)
			local vb = P.viewBar
			local info = P.debugInfo()
			return {
				select = require(ClientFolder:WaitForChild("PlaceFeedback")).selectInfo(),
				card = if okI then card or false else false,
				undoRect = rectOf(undo), viewRect = rectOf(vb and vb.frame), viewSpot = vb and vb.topSpot or false,
				selectBar = rectOf(P.selectBar and P.selectBar.frame),
				poseMode = P.poseMode, pin = P.active and P.active.pin and P.active.pin.kind or false,
				lastNoPlace = info.lastNoPlace, zoneTaps = info.zoneTaps or false,
			}
		-- ===== M15 Part A, FX3 END =====
		-- M13P3 B60: wall prototype ("build" | "finish" | "info" | "clock" | "motion"; WallView.debug)
		elseif cmd == "wall" then
			return require(ClientFolder:WaitForChild("WallView")).debug(a, b)
		-- M15 PB FK5 begin: "seethrough", sub = "info" (nil too: which building is faded and why, refused candidates,
		-- debts, cost) | "off" (lets every building go now, fades nothing: before / after comparisons) | "on" | "check"
		-- (one check now) | "resetStats"
		elseif cmd == "seethrough" then
			return require(ClientFolder:WaitForChild("SeeThrough")).debug(a or "info", b)
		-- M15 PB FK5 end
		-- M15 PB SK2 begin: "sellerWindows" (Studio only): per registered seller the carry / hand windows of every clip as
		-- the running game holds them (the SAME module tables CharacterMotion posed from: CharacterMotion.motionModule
		-- returns the game's require cache) and the busy window from the live model's IdleBusy attribute (what Vendors /
		-- Santa pass to CharacterMotion.register). { [id] = { kind, module, clips = { [clip] = "piece by t0-t1; ..." }, busy } }
		elseif cmd == "sellerWindows" then
			if not game:GetService("RunService"):IsStudio() then
				return nil
			end
			local CM = require(ClientFolder:WaitForChild("CharacterMotion"))
			local Vend = require(ClientFolder:WaitForChild("Vendors"))
			local info = CM.info().chars
			local out = {}
			for id, ch in info do
				local modName = if id == "santa" then (if string.sub(ch.kind, 1, 3) == "v3:" then "VendorsV3MotionDataSanta" else "SantaV2MotionData")
					else (if string.sub(ch.kind, 1, 3) == "v3:" then Vend.T.V3_MODULE[id] else Vend.T.V2_MODULE[id])
				local mod = modName and CM.motionModule(modName)
				local data = type(mod) == "table" and mod[id]
				local clips = {}
				for cn, clip in (type(data) == "table" and data.clips) or {} do
					local ws = {}
					for _, w in CM.Plan.carryWindows(clip) do
						table.insert(ws, string.format("%s by %s %.2f-%.2f", w.piece, tostring(w.by), w.t0, w.t1))
					end
					clips[cn] = if #ws > 0 then table.concat(ws, "; ") else "-"
				end
				local model = if id == "santa" then workspace:FindFirstChild("HAC_Santa") and workspace.HAC_Santa:FindFirstChild("SantaCorner")
						and workspace.HAC_Santa.SantaCorner:FindFirstChild("Santa")
					else workspace:FindFirstChild("HAC_Vendors") and workspace.HAC_Vendors:FindFirstChild("Vendor_" .. id)
				local busy = model and model:GetAttribute("IdleBusy")
				out[id] = { kind = ch.kind, module = modName or false, clips = clips,
					busy = if typeof(busy) == "NumberRange" then string.format("%.2f-%.2f", busy.Min, busy.Max) else false }
			end
			return out
		-- M15 PB SK2 end
		end
		return nil
	end
	hook.Parent = game:GetService("Players").LocalPlayer
end
