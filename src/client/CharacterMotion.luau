--!nonstrict
-- M14 Part 5 (CM1, docs/M14_PART5_CONTRACT.md section 5 "Code", report docs/m14/CM1_character_motion.md): the ONE poser
-- for every seller character (Standard Eggs, Premium Eggs, Garden Stall, Santa). Vendors.luau and Santa.luau build the
-- figures and own the prompts; they register each figure here. Rules in src/shared/CharacterPlan.luau (pure).
--   * One Workspace:BulkMoveTo per frame for all characters in range. No per-frame work while no character is within
--     Plan.RANGE of the camera: a range / greet check runs Plan.CHECK_EVERY (0.25 s) and connects Heartbeat only when
--     something must be posed.
--   * Pose: key = {t, pos, rotDeg, scale, ease}; local = CFrame.new(pv + pos) * Angles * CFrame.new(-pv) with pivot
--     and offset times the figure scale f (the v1 formula, docs/m12/B35, B01); scale keys about the piece's pivot
--     (SpecialMesh.Scale = rest scale * s, part = parentWorld * CFrame.new(pv + pos) * R * CFrame.new(-s * pv)); a scale
--     does NOT pass to child pieces. The head turn adds a yaw about the Head pivot in its parent's frame.
--   * idle and action on the server clock (Workspace:GetServerTimeNow, offset re-taken in the check, as BuildingMotion);
--     greet, the head turn, thanks and shrug are local. A 0.15 s blend between clips.
--   * FALLBACK (binding): a figure registered with legacy = true (the v1 art and motion, used whenever the v2 art or
--     motion module is missing) moves EXACTLY as before Part 5: its own clips only (idle, greet; Santa sold), idle on the
--     local clock restarted at rest after a one-shot, no blend, no head turn, no action, no shrug icon, no new sounds.
--   * "Less motion": the rest pose, no head turn, no action; the thanks / shrug sounds and the (still) shrug icon stay.
--   * Sounds through Sfx cues (silent while a file is missing): CharacterPlan.soundsFor.
--   * M15 PB SK1 (ruling R15-23): carry windows (CharacterPlan.carryGate): a one-shot or an action slot that arrives
--     while the running clip carries a piece waits (at most CharacterPlan.CARRY_WAIT) or starts with the carried
--     pieces left out of the 0.15 s blend (st.snapNext). Clips without carry data: exactly as before. A figure
--     registered with `busy` (the idle's busy windows) holds rest after a one-shot that ends inside one (Plan.current).
--   * M15 PB SK2 fix round 1 (R15-54): `trigger` asks CharacterPlan.decide first (non-legacy only): thanks takes over a
--     shrug or a greet, a shrug during a thanks plays after it (<= 1.5 s) or is dropped, a carry-deferred clip is
--     replaced only by an equal or higher one, a dropped gesture plays no sound. Legacy figures: exactly as before.
-- CLIENT ONLY, cosmetic, nothing saved. Studio debug: CharacterMotion.debug (HAC_ClientDebug "chars").
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Plan = require(HAC:WaitForChild("Shared"):WaitForChild("CharacterPlan"))
local Pose = require(HAC:WaitForChild("Shared"):WaitForChild("CharacterPose")) -- round 2: the shared pose maths
local Client = script.Parent

local CharacterMotion = {}
CharacterMotion.Plan = Plan
CharacterMotion.Pose = Pose

local UI: any = nil
local Sfx: any = nil
local SellerEvents: any = nil
local player = Players.LocalPlayer
local recs: { [string]: any } = {}
local frameConn: RBXScriptConnection? = nil
local clockOff = 0
local started = false
local fixtureOn = false
local injected: { [string]: any } = {} -- Studio debug: motion tables standing in for a module of that name
local rebuilders: { [string]: () -> () } = {}
local lastFrame = os.clock()
local samples: { number } = {}
local sampleAt = 0
local iconSecondsDebug: number? = nil -- Studio debug "iconSeconds" (stills of the shrug icon); nil = Plan.ICON_SECONDS
local iconOnTopDebug: boolean? = nil -- Studio debug "iconOnTop" false: the next icons without AlwaysOnTop (stills only)
local SAMPLE_WINDOW = 600
local stats = { frames = 0, triggers = 0, icons = 0, sounds = 0 }
local prepared = setmetatable({}, { __mode = "k" })
local partsBuf, cfsBuf = {}, {}

local function optional(name: string): any
	local m = Client:FindFirstChild(name)
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, v = pcall(require, m)
	return if ok and type(v) == "table" then v else nil
end

-- a motion module by name (nil when it does not exist: the fallback); Studio debug injections first
function CharacterMotion.motionModule(name: string): any
	if injected[name] ~= nil then
		return injected[name]
	end
	return optional(name)
end

-- the v2 art template ReplicatedStorage.HAC.Assets.Characters.<id> (nil when missing: the fallback)
function CharacterMotion.asset(id: string): Instance?
	local assets = HAC:FindFirstChild("Assets")
	local set = assets and assets:FindFirstChild("Characters")
	local m = set and set:FindFirstChild(id)
	return if m and m:IsA("Model") then m else nil
end

-- the keys carry no `fade`; the shared sampler reads one (as Vendors / Santa did), in memory only
function CharacterMotion.prepare(data: any)
	if type(data) ~= "table" or type(data.clips) ~= "table" or prepared[data] then
		return
	end
	prepared[data] = true
	for _, clip in data.clips do
		for _, keys in (type(clip) == "table" and clip.tracks) or {} do
			for _, k in keys do
				if k.fade == nil then
					k.fade = 0
				end
			end
		end
	end
end

local function serverTime(): number
	return os.clock() + clockOff
end

local function reduced(): boolean
	return UI ~= nil and UI.Motion.reduced == true
end

local function sound(rec, kind: string, volume: number?)
	local cue = rec.sounds and rec.sounds[kind]
	if cue and Sfx and type(Sfx.has) == "function" and Sfx.has(cue) then
		stats.sounds += 1
		Sfx.play(cue, { at = rec.center + Vector3.new(0, 3, 0), volume = volume })
	end
end

-- the shrug's icon: the game's own coin / gem image, greyed, above the head for Plan.ICON_SECONDS (one image, no text)
local function showIcon(rec, currency: string?)
	if rec.legacy or not rec.iconPart or not rec.iconPart.Parent then
		return
	end
	if rec.icon then
		rec.icon:Destroy()
	end
	local bb = Instance.new("BillboardGui")
	bb.Name = "HAC_ShrugIcon"
	-- lead (contract 5f 6): 1.6 studs of pale grey was lost against the sky and the stall; 2.6 studs on a soft disc.
	-- r3 (QA Q6 MAJOR 1): just above the head (rec.top = the posed rest head / hat top, from the model's real height;
	-- the disc's lower edge Plan.ICON.GAP above it) and AlwaysOnTop: local, 1.5 s, one image, so no awning, board or
	-- tree hides it. Light grey disc, half lit by the scene so it does not glare at night.
	local size = Plan.ICON.SIZE
	bb.Size = UDim2.fromScale(size, size) -- studs
	bb.AlwaysOnTop = iconOnTopDebug ~= false -- Studio stills only can turn it off: screen_capture does not draw AOT billboards
	bb.LightInfluence = Plan.ICON.LIGHT
	bb.MaxDistance = 80
	bb.ResetOnSpawn = false
	bb.StudsOffsetWorldSpace = Plan.iconCentre(rec.top) - rec.iconPart.Position
	local disc = Instance.new("Frame")
	disc.Name = "Disc"
	disc.Size = UDim2.fromScale(1, 1)
	disc.BackgroundColor3 = Plan.ICON.DISC
	disc.BackgroundTransparency = 0.1
	disc.BorderSizePixel = 0
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0.5, 0)
	corner.Parent = disc
	disc.Parent = bb
	local img = Instance.new("ImageLabel")
	img.Name = "Icon"
	img.BackgroundTransparency = 1
	img.AnchorPoint = Vector2.new(0.5, 0.5)
	img.Position = UDim2.fromScale(0.5, 0.5)
	img.Size = UDim2.fromScale(0.72, 0.72)
	img.Image = UI.imageFor(if currency == "gems" then "gem" else "coin")
	img.ImageColor3 = Plan.ICON.TINT -- neutral grey, washed out on the disc: "not enough", not a bronze coin
	img.ImageTransparency = Plan.ICON.FADE
	img.ScaleType = Enum.ScaleType.Fit
	img.Parent = disc
	bb.Parent = rec.iconPart
	rec.icon = bb
	rec.iconCurrency = currency or "coins"
	stats.icons += 1
	task.delay(iconSecondsDebug or Plan.ICON_SECONDS, function()
		if rec.icon == bb then
			rec.icon = nil
		end
		bb:Destroy()
	end)
end

local function refreshFrame()
	local need = false
	for _, rec in recs do
		if rec.near and rec.model.Parent and rec.data and (rec.st.hold or not rec.still or not rec.restPosed) then
			need = true
			break
		end
	end
	if need and not frameConn then
		lastFrame = os.clock()
		frameConn = RunService.Heartbeat:Connect(CharacterMotion.step)
	elseif not need and frameConn then
		frameConn:Disconnect()
		frameConn = nil
	end
end

-- kind = "greet" | "thanks" | "shrug": the sound (also under "Less motion"), the clip (not under it), the icon (shrug)
function CharacterMotion.trigger(id: string, kind: string, currency: string?, queued: boolean?): any
	local rec = recs[id]
	if not rec then
		return false
	end
	stats.triggers += 1
	local now = os.clock()
	if kind == "shrug" and not queued then
		-- a repeated tap does not restart the shrug, its sound or its icon while it plays (also under "Less motion")
		local clip = rec.data and Plan.clipFor(rec.data.clips, "shrug", rec.alias)
		local dur = clip and rec.data.clips[clip].duration or nil
		if not Plan.shrugAllowed(rec.lastShrug, now, dur) then
			return "playing"
		end
	end
	local ok, why = false, "still"
	-- M15 PB SK2 fix round 1 (R15-54, CharacterPlan.decide): before the carry gate, the one-shot rule of non-legacy
	-- figures: thanks takes over a shrug or a greet; a shrug during a thanks waits for its end (<= 1.5 s) or is dropped;
	-- a deferred (carry-waiting) clip is replaced only by an equal or higher one; a dropped gesture plays no sound
	if not rec.still and rec.data and not rec.legacy then
		local pend = rec.pending
		if pend and pend.n ~= rec.deferN then
			pend = nil -- (stale: that deferral already fired or was replaced)
		end
		if kind == "thanks" then
			-- fix round 2 (RD1 R1): any purchase cancels a refusal shrug queued behind a thanks (no shrug after paying)
			rec.queueN = (rec.queueN or 0) + 1
		end
		local d, left = Plan.decide(rec.st, kind, now, pend and pend.kind)
		if d == "drop" or d == "playing" then
			stats.dropped = (stats.dropped or 0) + (if d == "drop" then 1 else 0)
			if d == "playing" and rec.onTrigger then
				pcall(rec.onTrigger, kind) -- fix round 2 (RD1 R2): a 2nd sale during Santa's gift nods again, as before (nod() skips a running nod)
			end
			return if d == "drop" then "busy" else "playing"
		elseif d == "queue" then
			rec.queueN = (rec.queueN or 0) + 1
			local qn = rec.queueN
			stats.queued = (stats.queued or 0) + 1
			task.delay((left :: number) + 0.03, function()
				if recs[id] == rec and rec.queueN == qn then
					CharacterMotion.trigger(id, kind, currency, true)
				end
			end)
			return "queued"
		end
	end
	if kind == "shrug" then
		rec.lastShrug = now
	end
	if not rec.still and rec.data then
		-- M15 PB SK1 (R15-23): while the running clip carries a piece her GESTURE waits (at most Plan.CARRY_WAIT) or
		-- starts with the piece snapping; the sound and the shrug icon below are never delayed. No carry data = "go".
		local g, x = "go", nil
		if not rec.legacy and rec.lastClip then
			g, x = Plan.carryGate(rec.data.clips[rec.lastClip], rec.lastT, Plan.CARRY_WAIT)
		end
		if g == "wait" then
			rec.deferN = (rec.deferN or 0) + 1
			local n = rec.deferN
			rec.pending = { kind = kind, n = n } -- SK2 fix round 1: replaced only by an equal or higher one (decide)
			stats.deferred = (stats.deferred or 0) + 1
			task.delay(x + 0.05, function() -- + 0.05: past the window's end by a frame or two (lastT is last frame's)
				if rec.pending and rec.pending.n == n then
					rec.pending = nil
				end
				if recs[id] == rec and rec.deferN == n and not rec.still and rec.data then
					-- the hand window is over; a window that follows it (the egg now on the pan) snaps, never waits again
					local g2, x2 = Plan.carryGate(rec.lastClip and rec.data.clips[rec.lastClip], rec.lastT, Plan.CARRY_WAIT)
					rec.st.snapNext = if g2 == "go" then nil elseif g2 == "snap" then x2 else (function()
						local p = {}
						for _, w in Plan.carryWindows(rec.data.clips[rec.lastClip]) do
							if rec.lastT >= w.t0 and rec.lastT < w.t1 then
								p[w.piece] = true
							end
						end
						return p
					end)()
					if Plan.request(rec.st, kind, os.clock(), rec.data.clips, rec.alias, rec.legacy) then
						rec.restPosed = false
						refreshFrame()
					else
						rec.st.snapNext = nil
					end
				end
			end)
			why = "deferred"
		else
			if rec.pending then
				-- SK2 fix round 1: this one starts now and won over the deferred one (decide): the deferred one is dropped
				rec.deferN = (rec.deferN or 0) + 1
				rec.pending = nil
			end
			if g == "snap" then
				rec.st.snapNext = x
				stats.snapped = (stats.snapped or 0) + 1
			end
			ok, why = Plan.request(rec.st, kind, now, rec.data.clips, rec.alias, rec.legacy)
			if not ok and g == "snap" then
				rec.st.snapNext = nil
			end
		end
	end
	-- the same one-shot already playing: no second sound (RV4 m5); SK2 fix round 1: nor for a dropped one ("busy")
	if why ~= "playing" and not (why == "busy" and not rec.legacy) then
		sound(rec, kind)
		if kind == "shrug" then
			showIcon(rec, currency)
		end
	end
	if rec.onTrigger then
		pcall(rec.onTrigger, kind)
	end
	if ok then
		rec.restPosed = false
		refreshFrame()
	end
	return why
end

-- the pose maths are CharacterPose's (shared with the Edit preview); here: blend, head turn, hiding, the buffers
local function poseRec(rec, clipName: string?, t: number, now: number)
	local data = rec.data
	Pose.values(data, clipName, t, rec.vals)
	if rec.blendFrom then
		local u = Plan.blendWeight(now - rec.blendT0)
		if u >= 1 then
			rec.blendFrom = nil
		else
			Pose.blend(rec.blendFrom, rec.vals, u, rec.meshes) -- scaled pieces SNAP to the new clip's scale
		end
	end
	rec.opts.headYaw = rec.yaw * rec.headW
	Pose.solve(data, rec.vals, rec.opts, rec.cfs, rec.scales, rec.world)
	for _, name in data.order do
		local part = rec.parts[name]
		local cf = rec.cfs[name]
		if part and cf then
			local mesh = rec.meshes[name]
			if mesh then
				local s = rec.scales[name]
				local want = rec.meshBase[name] * s
				if (mesh.Scale - want).Magnitude > 1e-4 then
					mesh.Scale = want
				end
				local hide = if Pose.hidden(s) then 1 else 0 -- a scale near 0 = really invisible
				if part.LocalTransparencyModifier ~= hide then
					part.LocalTransparencyModifier = hide
				end
			end
			table.insert(partsBuf, part)
			table.insert(cfsBuf, cf)
		end
	end
end

-- r3 (QA Q6 MINOR): a character whose data throws is dropped from posing: its parts go back to rest (every part rests
-- at the model frame, its mesh at its rest scale), ONE warning, never an error per frame
local function dropRec(id: string, rec, err: any)
	rec.data = nil
	rec.broken = tostring(err)
	stats.dropped = (stats.dropped or 0) + 1
	warn("[HAC] CharacterMotion: " .. id .. " left at rest (its motion data failed): " .. tostring(err))
	pcall(function()
		for name, part in rec.parts do
			part.CFrame = rec.base
			local mesh = rec.meshes[name]
			if mesh then
				mesh.Scale = rec.meshBase[name]
				part.LocalTransparencyModifier = 0
			end
		end
	end)
end

-- one character's frame: true when it was posed (its parts and CFrames are appended to the shared buffers)
local function frameRec(id: string, rec, t0: number, T: number, dt: number, hrp: BasePart?): boolean
	do
		local po = rec.planOpts
		po.still, po.legacy, po.phase = rec.still, rec.legacy, rec.phase
		-- M15 PB SK1 (R15-23): the running clip and its time, for the action slot's carry gate (not an action itself)
		po.carryClip = if rec.lastKind ~= "action" and rec.lastClip then rec.data.clips[rec.lastClip] else nil
		po.carryT = rec.lastT
		po.busy = rec.busy -- round 2: the idle's busy windows (register spec.busy; nil = as before)
		local clipName, t, kind, slot = Plan.current(rec.st, t0, T, rec.data.clips, po)
		if clipName ~= rec.lastClip or kind ~= rec.lastKind then
			if not rec.legacy and not rec.still and rec.lastClip ~= nil then
				-- blend from where the pieces are now (0.15 s); the v1 figures switch as they always did
				local snap = {}
				for name, v in rec.vals do
					snap[name] = table.clone(v)
				end
				-- R15-23: a carried piece (Plan.carryGate "snap") skips the blend: it jumps to its place in the new clip
				-- instead of flying there on its own path
				for name in rec.st.snapNext or {} do
					snap[name] = nil
				end
				rec.st.snapNext = nil
				rec.blendFrom, rec.blendT0 = snap, t0
			else
				rec.blendFrom = nil
			end
			rec.lastClip, rec.lastKind = clipName, kind
		end
		if kind == "action" and slot and slot ~= rec.actionSoundSlot then
			rec.actionSoundSlot = slot
			if t < 0.5 and hrp and ((hrp.Position - rec.center) * Vector3.new(1, 0, 1)).Magnitude <= Plan.ACTION_SOUND_RANGE then
				sound(rec, "action", Plan.ACTION_VOLUME)
			end
		end
		-- the head turn (not for the v1 figures, not under "Less motion")
		local target = 0
		if not rec.legacy and not rec.still and hrp then
			local rel = rec.base:VectorToObjectSpace(hrp.Position - rec.center)
			target = Plan.headTarget(rel.X, rel.Z, Vector2.new(rel.X, rel.Z).Magnitude)
		end
		rec.yaw = if rec.legacy or rec.still then 0 else Plan.easeToward(rec.yaw, target, dt)
		-- while any one-shot plays the turn's weight eases to 0 (held props keyed for an unturned head), then back
		rec.headW = if rec.legacy or rec.still then 1 else Plan.headWeight(rec.headW, kind ~= "idle", dt)
		rec.lastT = t
		poseRec(rec, clipName, t, t0)
		rec.restPosed = rec.still
	end
	return true
end

-- one frame for every character in range
function CharacterMotion.step()
	local t0 = os.clock()
	local dt = t0 - lastFrame
	lastFrame = t0
	local T = serverTime()
	table.clear(partsBuf)
	table.clear(cfsBuf)
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	local posed = false
	for id, rec in recs do
		if not (rec.near and rec.data and rec.model.Parent) then
			continue
		end
		if rec.still and rec.restPosed and not rec.st.hold then
			continue
		end
		local n0 = #partsBuf
		local ok, err = pcall(frameRec, id, rec, t0, T, dt, hrp)
		if ok then
			posed = true
		else
			for i = #partsBuf, n0 + 1, -1 do -- what the failing character had appended
				partsBuf[i], cfsBuf[i] = nil, nil
			end
			dropRec(id, rec, err)
		end
	end
	if #partsBuf > 0 then
		Workspace:BulkMoveTo(partsBuf, cfsBuf, Enum.BulkMoveMode.FireCFrameChanged)
	end
	if posed then
		stats.frames += 1
		sampleAt = sampleAt % SAMPLE_WINDOW + 1 -- a ring of the last SAMPLE_WINDOW posed frames
		samples[sampleAt] = os.clock() - t0
	end
	if not posed then
		refreshFrame()
	end
end

-- every Plan.CHECK_EVERY: server clock offset, range (camera), greet (the local character)
local function check()
	local o = Workspace:GetServerTimeNow() - os.clock()
	if math.abs(o - clockOff) > 0.05 then
		clockOff = o
	end
	local cam = Workspace.CurrentCamera
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	for id, rec in recs do
		if not rec.model.Parent then
			rec.near = false
			continue
		end
		local wasNear = rec.near
		rec.near = cam ~= nil and (cam.CFrame.Position - rec.center).Magnitude <= Plan.RANGE
		if rec.near and not wasNear then
			rec.restPosed = false
		end
		if hrp then
			local dist = ((hrp.Position - rec.center) * Vector3.new(1, 0, 1)).Magnitude
			if Plan.greetCheck(rec.st, dist, rec.greetIn, rec.greetRearm) then
				CharacterMotion.trigger(id, "greet")
			end
		end
	end
	refreshFrame()
end

local function applyFixture(id: string, rec)
	if fixtureOn and rec.legacy and rec.data and not rec.saved then
		rec.saved = { data = rec.data, legacy = true }
		rec.data = Plan.fixtureClips(rec.data, id == "santa")
		CharacterMotion.prepare(rec.data)
		rec.legacy = false
		rec.kind = rec.kind .. "+fixture"
	elseif not fixtureOn and rec.saved then
		rec.data, rec.legacy = rec.saved.data, rec.saved.legacy
		rec.kind = string.gsub(rec.kind, "%+fixture$", "")
		rec.saved = nil
	end
	rec.sounds = rec.soundsOverride or Plan.soundsFor(id, rec.legacy)
	rec.st.one, rec.blendFrom, rec.yaw, rec.restPosed = nil, nil, 0, false
end

local function start()
	if started then
		return
	end
	started = true
	UI = require(Client:WaitForChild("UI"))
	Sfx = optional("Sfx")
	SellerEvents = optional("SellerEvents")
	if SellerEvents then
		SellerEvents.connect(function(vendor: string, kind: string, currency: string?)
			if kind == "purchase" then
				if vendor ~= "santa" then -- Santa's thank-you comes from his own new-Christmas-egg check (Santa.luau), as before
					CharacterMotion.trigger(vendor, "thanks")
				end
			elseif kind == "refused" then
				CharacterMotion.trigger(vendor, "shrug", currency)
			end
		end)
	end
	UI.Motion.changed:Connect(function(isReduced)
		for _, rec in recs do
			rec.still = isReduced == true
			rec.st.one, rec.blendFrom, rec.yaw, rec.headW, rec.restPosed = nil, nil, 0, 1, false
			if rec.id == "santa" then
				rec.st.idleT0 = os.clock() -- base Santa: idle from its start; base vendors kept their idle clock (RV4 m6)
			end
		end
		refreshFrame()
	end)
	pcall(check)
	task.spawn(function()
		while true do
			task.wait(Plan.CHECK_EVERY)
			local ok, err = pcall(check)
			if not ok then
				warn("[HAC] CharacterMotion: " .. tostring(err))
			end
		end
	end)
end

-- register (or replace) a figure. spec = { model, parts = {[piece] = BasePart}, data = {order, pieces, clips} | nil,
-- base = CFrame (the figure's model frame), f = scale, roots = {[piece] = CFrame}?, legacy = bool, kind = string,
-- phase = seconds, greetIn, greetRearm, center = Vector3 (distances, sounds), top = Vector3 (the shrug icon),
-- iconPart = BasePart?, alias = {[clip] = clip}?, sounds = {...}? (default CharacterPlan.soundsFor), onTrigger = fn(kind)? }
function CharacterMotion.register(id: string, spec: any)
	start()
	CharacterMotion.prepare(spec.data)
	local now = os.clock()
	local rec = {
		id = id, model = spec.model, parts = spec.parts or {}, data = spec.data, base = spec.base, f = spec.f or 1,
		roots = spec.roots or {}, legacy = spec.legacy == true, kind = spec.kind or "?", phase = spec.phase or 0,
		greetIn = spec.greetIn or 12, greetRearm = spec.greetRearm or 24, center = spec.center or spec.base.Position,
		top = spec.top or (spec.base.Position + Vector3.new(0, 8, 0)), iconPart = spec.iconPart, alias = spec.alias,
		soundsOverride = spec.sounds, onTrigger = spec.onTrigger, busy = spec.busy,
		st = Plan.newState(now, if spec.legacy then spec.phase else 0), still = reduced(), near = false, restPosed = false,
		yaw = 0, headW = 1, vals = {}, world = {}, cfs = {}, scales = {}, meshes = {}, meshBase = {},
		planOpts = { id = id },
	}
	rec.opts = { base = rec.base, f = rec.f, roots = rec.roots, headYaw = 0 }
	local old = recs[id]
	if old and old.icon then
		old.icon:Destroy()
	end
	-- scale keys write SpecialMesh.Scale: remember each piece's rest scale (pieces flagged `scaled` and any piece a clip
	-- scales); these pieces also snap their scale between clips and hide below CharacterPose.HIDE_BELOW
	local scaled = {}
	for name, piece in (rec.data and rec.data.pieces) or {} do
		if type(piece) == "table" and piece.scaled == true then
			scaled[name] = true
		end
	end
	for _, clip in (rec.data and rec.data.clips) or {} do
		for name, keys in (type(clip) == "table" and clip.tracks) or {} do
			for _, k in keys do
				local s = k.scale
				if s and (s[1] ~= 1 or s[2] ~= 1 or s[3] ~= 1) then
					scaled[name] = true
					break
				end
			end
		end
	end
	for name in scaled do
		local part = rec.parts[name]
		local mesh = part and part:FindFirstChildOfClass("SpecialMesh")
		if mesh then
			rec.meshes[name], rec.meshBase[name] = mesh, mesh.Scale
		end
	end
	recs[id] = rec
	applyFixture(id, rec)
	if rec.data then
		-- the first pose at once (as the builders did: idle at 0 = rest)
		table.clear(partsBuf)
		table.clear(cfsBuf)
		local ok, err = pcall(poseRec, rec, if rec.data.clips.idle then "idle" else nil, 0, now)
		if not ok then
			table.clear(partsBuf)
			table.clear(cfsBuf)
			dropRec(id, rec, err)
		end
		if #partsBuf > 0 then
			Workspace:BulkMoveTo(partsBuf, cfsBuf, Enum.BulkMoveMode.FireCFrameChanged)
		end
	end
	pcall(check)
end

function CharacterMotion.unregister(id: string, model: Instance?)
	local rec = recs[id]
	if rec and (model == nil or rec.model == model) then
		if rec.icon then
			rec.icon:Destroy()
		end
		recs[id] = nil
		refreshFrame()
	end
end

-- builders that can rebuild their figures (Studio debug "rebuild" after an injection): Vendors, Santa
function CharacterMotion.onRebuild(name: string, fn: () -> ())
	rebuilders[name] = fn
end

-- the clip a character shows now: "idle" | "greet" | ... | false
function CharacterMotion.clipOf(id: string): any
	local rec = recs[id]
	if not (rec and rec.data) then
		return false
	end
	if rec.st.hold then
		return rec.st.hold.clip
	end
	local one = rec.st.one
	if one and os.clock() - one.t0 < one.dur then
		return one.clip
	end
	return rec.lastClip or "idle"
end

-- Studio debug hold: freeze a character at clip / t (nil clip releases)
function CharacterMotion.hold(id: string, clip: string?, t: number?)
	local rec = recs[id]
	if not rec then
		return false
	end
	rec.st.hold = if clip then { clip = clip, t = t or 0 } else nil
	rec.restPosed = false
	if not clip then
		rec.st.idleT0 = os.clock()
	end
	refreshFrame()
	return true
end

function CharacterMotion.cost(): any
	local s = Plan.costStats(samples)
	return { medianMs = s.median, worstMs = s.worst, frames = s.n, window = SAMPLE_WINDOW, connected = frameConn ~= nil }
end

function CharacterMotion.info(): any
	local out = {}
	for id, rec in recs do
		out[id] = {
			kind = rec.kind, legacy = rec.legacy, clip = CharacterMotion.clipOf(id), playing = rec.lastKind or false,
			t = rec.lastT or 0, near = rec.near, still = rec.still, yaw = rec.yaw, headW = rec.headW,
			appliedYaw = rec.yaw * rec.headW, parts = #rec.model:GetChildren(),
			clips = (function()
				local list = {}
				for name in (rec.data and rec.data.clips) or {} do
					table.insert(list, name)
				end
				table.sort(list)
				return list
			end)(),
			icon = rec.icon ~= nil and rec.iconCurrency or false, sounds = rec.sounds, armed = rec.st.armed,
			held = rec.st.hold ~= nil,
		}
	end
	return { chars = out, fixture = fixtureOn, connected = frameConn ~= nil, cost = CharacterMotion.cost(), stats = stats,
		serverTime = serverTime(), injected = (function()
			local l = {}
			for k in injected do
				table.insert(l, k)
			end
			return l
		end)() }
end

-- Studio-only (HAC_ClientDebug "chars"): a = nil | "info" | "play" (b = id, c = clip: forced now, any clip) |
-- "trigger" (b = id, c = "greet" | "thanks" | "shrug", d = "coins" | "gems") | "hold" (b = id, c = clip or nil, d = t) |
-- "cost" | "reset" (cost window) | "fixture" (b = true / false: the FIXTURE clips on the v1 figures, see header) |
-- "inject" (b = module name, c = table or nil) | "rebuild" | "slot" (b = id: the action slot now)
function CharacterMotion.debug(a: any, b: any, c: any, d: any): any
	if not RunService:IsStudio() then
		return nil
	end
	if a == "play" then
		local rec = recs[b]
		if not (rec and rec.data and rec.data.clips[c]) then
			return { ok = false, err = "no_clip" }
		end
		if rec.still then
			return { ok = false, err = "still" }
		end
		rec.st.hold = nil
		rec.st.one = { kind = if Plan.PRIORITY[c] then c else "greet", clip = c, t0 = os.clock(), dur = rec.data.clips[c].duration or 0 }
		rec.restPosed = false
		refreshFrame()
		return { ok = true, clip = c, dur = rec.st.one.dur }
	elseif a == "trigger" then
		return { ok = true, why = CharacterMotion.trigger(b, c, d) }
	elseif a == "hold" then
		return CharacterMotion.hold(b, c, tonumber(d))
	elseif a == "cost" then
		return CharacterMotion.cost()
	elseif a == "reset" then
		table.clear(samples)
		sampleAt = 0
		return true
	elseif a == "fixture" then
		fixtureOn = b == true
		for id, rec in recs do
			applyFixture(id, rec)
		end
		refreshFrame()
		return CharacterMotion.info()
	elseif a == "inject" then
		injected[b] = if type(c) == "table" then c else nil
		return true
	elseif a == "rebuild" then
		for name, fn in rebuilders do
			local ok, err = pcall(fn)
			if not ok then
				warn("[HAC] CharacterMotion rebuild " .. name .. ": " .. tostring(err))
			end
		end
		task.wait(0.3)
		return CharacterMotion.info()
	elseif a == "iconSeconds" then
		-- Studio stills only: how long the next shrug icons stay (nil = the game's Plan.ICON_SECONDS)
		iconSecondsDebug = tonumber(b)
		return iconSecondsDebug or Plan.ICON_SECONDS
	elseif a == "iconOnTop" then
		-- Studio stills only: Studio's screen_capture does not draw AlwaysOnTop billboards (nor the land sign's), so a still
		-- of the icon's PLACE needs it off; nil / true = the game's rule (on)
		iconOnTopDebug = if b == false then false else nil
		return iconOnTopDebug ~= false
	elseif a == "slot" then
		local k, tIn = Plan.actionSlot(b, serverTime())
		return { slot = k or false, t = tIn or false, serverTime = serverTime() }
	end
	return CharacterMotion.info()
end

-- QA: true while the fixture is on (normal play: always false)
function CharacterMotion.fixture(): boolean
	return fixtureOn
end

return CharacterMotion
