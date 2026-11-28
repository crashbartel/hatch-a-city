--!nonstrict
-- Santa (M11 B12; report docs/m11/B12_santa.md). While it snows (ReplicatedStorage.HAC attribute Event_snowfall) Santa
-- and his corner stand behind the south sidewalk near the Egg Shop; he sells the Christmas egg through his own prompt
-- (ShopPanel.open(id, "santa"), B11). CLIENT ONLY and cosmetic plus that one prompt: no server state, nothing saved.
--   * Art: templates ReplicatedStorage.HAC.Assets.Santa (B01, studio/ImportSanta.luau) and Assets.SantaCorner/<id>
--     (B16, studio/ImportSantaCorner.luau), cloned into Workspace.HAC_Santa (beside HAC_Residents: never under
--     HAC_World, so never in a Placement raycast include list). Every mesh part anchored, no collide / query / touch;
--     only the two invisible CollisionBoxes (sleigh, barrier) collide (B16 layout note; they stay CanQuery true).
--   * Placed from the SantaStand attribute on HAC_World.Street.Santa.SantaSpawn (B11) with B16's layout table below,
--     scaled T.SCALE about the corner's front line (M12 B33: Santa at avatar height).
--   * Motion: script-keyed from SantaMotionData / SantaCornerMotionData, sampled with HatchSequence.sample (the hatch
--     sequence's own sampler); no Animator, no uploads. Posing runs only within POSE_RANGE of the camera; "Less motion"
--     holds the rest pose (the greet / sold sounds still play).
--   * Lifetime: build() when the attribute turns true, clear() when it turns false; clear() is the one cleanup path
--     (instances, prompt, every per-build connection).
-- M14 P5 (CM1, docs/M14_PART5_CONTRACT.md section 5): Santa's FIGURE is posed by src/client/CharacterMotion.luau (one
-- poser for every seller; greet, thanks, shrug, the head turn there); his corner props stay posed here and gain the
-- reindeer `nod` on a sale. Santa's Part 5 art: Assets.Characters.santa (ONLY the new pieces, `extends` santa_v1) +
-- SantaV2MotionData (ids santa, reindeer_a, reindeer_b: Santa's clips over all his pieces, the reindeer nod). Both
-- present = the new pieces cloned in and the v2 clips; either missing = EXACTLY today's Santa (v1 clips, `sold` as his
-- thank-you, no nod), registered `legacy`.
-- Lead ruling R11-12: one sleigh by default (B16's reindeer sleigh; B01's Stall / Eggs left out). LAYOUT = "stall" is
-- the alternative shown to the lead (B01's stall in front as the counter, the big sleigh further back).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Client = script.Parent
local HAC = ReplicatedStorage:WaitForChild("HAC")
local MotionData = require(Client:WaitForChild("SantaMotionData"))
local CornerData = require(Client:WaitForChild("SantaCornerMotionData"))

local Santa = {}

local LAYOUT = "one_sleigh" -- R11-12 default; "stall" = B01's stall as the counter in front (lead's alternative)
local T = {
	POSE_RANGE = 150, -- studs, camera -> Santa: the per-frame posing only runs inside this
	GREET_IN = 14, -- studs, character -> Santa (flat): greet once...
	GREET_REARM = 30, -- ...and again only after the character has been farther than this
	SANTA_AT = Vector3.new(-2.45, 0, 0.55), -- B01 model origin in the corner frame: Santa stands on the corner origin
	STALL_AT = Vector3.new(1.45, 0, -4.125), -- "stall" layout: the stall's model frame, centre at corner (0, -3.17)
	SLEIGH_BACK = Vector3.new(0.55, 0, 1.0), -- "stall" layout: the big sleigh moved this far (behind the reindeer line)
	REINDEER_B_OFFSET = 2.9, -- seconds: B's clock is offset from A's so they never move in sync (B16 note)
	BOARD_WORD = "Santa", -- arch board: a word the game already shows (Santa's panel title, Visit row)
	-- M12 B33 (owner change 2, docs/m12/B33_santa.md): the whole corner, Santa included, is built SCALE times the authored
	-- size about one anchor, the corner's front line (FRONT_Z, corner-local; the lamp / arch line on the sidewalk side), so
	-- the front edge stays at z 23.1 and the corner grows back and sideways. 1.2 = the Studio test avatar (6.72 studs feet
	-- to head top, PLAY) / Santa (5.62 incl. hat). Every layout number below stays in authored units.
	SCALE = 1.2,
	FRONT_Z = -4.4,
}
Santa.T = T

-- B16 layout (docs/m11/drafts/B16_corner_layout.md = manifest `layout.instances`): name, object, x, z, yawDeg
local CORNER = {
	{ "Sleigh", "sc_sleigh", 0.45, 4.4, -90 },
	{ "ReindeerA", "sc_reindeer_a", 5.6, 4.75, -90 },
	{ "ReindeerB", "sc_reindeer_b", 5.2, 2.3, -90 },
	{ "Hay", "sc_hay_pile", 7.299, 2.3, 0 },
	{ "Tree", "sc_tree", -5.6, 5, 15 },
	{ "GiftsA", "sc_gifts_a", -7.35, 2.55, 70 },
	{ "GiftsB", "sc_gifts_b", 2.45, 2, -15 },
	{ "GiftsC", "sc_gifts_c", 3.3, -0.35, 30 },
	{ "Brazier", "sc_brazier", -5, -3.35, 0 },
	{ "LampEast", "sc_lamp", 4.65, -3.75, 0 },
	{ "Barrier", "sc_barrier", 6, -0.95, 0 },
	{ "Arch", "sc_arch", 0, -3.35, 0 },
	{ "DriftBack", "sc_mound_long", -1.4, 5.8, 6 },
	{ "DriftBackEast", "sc_mound_long", 3.3, 5.75, -8 },
	{ "MoundTree", "sc_mound_med", -7.55, 0.7, 0 },
	{ "MoundEast", "sc_mound_med", 7.5, 3.3, 40 },
	{ "MoundWest", "sc_mound_small", -7.4, -1.6, 30 },
	{ "MoundArch", "sc_mound_small", 3.9, -2.3, 0 },
}
local CLOCK_OFFSET = { ReindeerB = T.REINDEER_B_OFFSET }

local player = Players.LocalPlayer
local sample: any = nil -- HatchSequence.sample (nil: no motion, rest pose only)
local UI, Prompts, World, State, ShopPanel, Sfx -- required in start()
local folder: Folder? = nil
local cur: any = nil -- the built corner (nil while the snow is off)
local gen = 0 -- build generation: a build that yields past a clear() gives up
local layoutNow = LAYOUT
local stats = { builds = 0, clears = 0, conns = 0, greets = 0, solds = 0, nods = 0, poseSec = 0, poseFrames = 0 }
local PROMPT_ID = "santa"
local CharacterMotion: any = nil -- required in start()
local CharPlan: any = nil
local V2_MODULE = "SantaV2MotionData"
local NOD_OF = { ReindeerA = "reindeer_a", ReindeerB = "reindeer_b" } -- corner object -> SantaV2MotionData id
-- M15 PB SK2 (VN4 section 8, RC7 C1 to C5, S2, S3): Santa on the v3 figure kit. Art Assets.CharactersV3.santa (9 pieces
-- in model space, origin = his feet, front -Z, shown at 6.70 = f 1: NOT scaled by T.SCALE) + motion
-- VendorsV3MotionDataSanta (`santa`: idle, greet, thanks = the gift, shrug, action = HO HO HO). BOTH present = v3; either
-- missing = exactly the v2 / v1 Santa below. His corner stays as it is (x T.SCALE); his lantern post is in his own Body.
local V3_MODULE = "VendorsV3MotionDataSanta"
local V3_FOLDER = "CharactersV3"
local V3 = { CHIP_GAP = 0.4, SIDE_X = 3.0 } -- S2: the chip Top + 0.4 (as Vendors.luau); S3: the Shop button 3.0 x SCALE out

-- the motion keys carry no `fade`; the shared sampler reads one, so give every key fade 0 once (in memory only)
local function fillFade(tracks)
	for _, keys in tracks do
		for _, k in keys do
			if k.fade == nil then
				k.fade = 0
			end
		end
	end
end
for _, clips in CornerData.clips do
	for _, clip in clips do
		fillFade(clip)
	end
end

local function v3(t): Vector3
	return Vector3.new(t[1], t[2], t[3])
end

-- M12 B33: a corner-local CFrame (authored units) -> world, scaled T.SCALE about c.standCF (rotations unchanged)
local function place(c, cf: CFrame): CFrame
	return c.standCF * CFrame.new(cf.Position * T.SCALE) * cf.Rotation
end
do -- self-check: with build()'s standCF the anchor (front line) stays put and Santa's head lands SCALE times higher
	local c0 = { standCF = CFrame.new(0, 0, T.FRONT_Z * (1 - T.SCALE)) }
	assert((place(c0, CFrame.new(1, 5.62, T.FRONT_Z)).Position - Vector3.new(T.SCALE, 5.62 * T.SCALE, T.FRONT_Z)).Magnitude < 1e-5, "Santa: scale anchor")
end

local function quiet(p: BasePart)
	p.Anchored = true
	if p.Name ~= "CollisionBox" then
		p.CanCollide = false
		p.CanQuery = false
	end
	p.CanTouch = false
end

-- M14 P5: Santa's figure is posed by CharacterMotion (the same formula: the scaled chain from the corner frame, B33's
-- place() written as one base CFrame and the scale T.SCALE on pivots and offsets)

-- one corner object's Anim pieces at `t` (SantaCornerMotionData header): scaled pieces set SpecialMesh.Scale.
-- M14 P5: `override` = the reindeer `nod` keys (absolute convention, played once from t = 0); `fromStart` = the idle
-- loop from its first frame (after a nod, which ends exactly there) without the object's clock offset
local function poseObject(c, o, t: number, override: any?, fromStart: boolean?)
	local clip = override or (CornerData.clips[o.object] and CornerData.clips[o.object].idle)
	local pieces = CornerData.pieces[o.object]
	if not (clip and pieces and CharacterMotion) then
		return
	end
	if not override then
		local dur = CornerData.durations[o.object].idle
		t = (t + (if fromStart then 0 else (CLOCK_OFFSET[o.name] or 0))) % dur
	end
	-- round 2: the corner formula lives in CharacterPose.cornerSolve (shared with the Edit preview); a piece the nod
	-- does not key holds the idle's first frame (where the nod ends)
	local idle = override and CornerData.clips[o.object] and CornerData.clips[o.object].idle
	local Pose = CharacterMotion.Pose
	local cfs, scales = {}, {}
	local vals = Pose.cornerValues(pieces, clip, t, idle, {})
	if override and o.nod and o.nod.from then
		-- r3 (QA Q6 MAJOR 2): the nod blends in (0.2 s, longer for a large gap: Pose.nodBlendFor) from the pose the
		-- idle loop was showing
		local u = Pose.nodWeight(t, o.nod.window)
		if u < 1 then
			Pose.blend(o.nod.from, vals, u)
		end
	end
	Pose.cornerSolveValues(pieces, vals, cfs, scales)
	for name, cf in cfs do
		local part = o.anim[name]
		if part then
			local s = scales[name]
			local mesh = part:FindFirstChildOfClass("SpecialMesh")
			if mesh and (mesh.Scale - s * T.SCALE).Magnitude > 1e-4 then
				mesh.Scale = s * T.SCALE
			end
			part.CFrame = place(c, o.cf * cf)
		end
	end
end

-- the corner props (Santa himself: CharacterMotion)
local function poseAll(c, now: number)
	local hold = c.hold
	local ct = if hold then (hold.corner or hold.t) elseif c.still then 0 else now - c.cornerT0
	for _, o in c.objects do
		if o.anim then
			local nod = o.nod
			if hold or c.still then
				o.nod, o.restart = nil, nil
				poseObject(c, o, if hold and hold.only and hold.only ~= o.name then 0 else ct)
			elseif nod and now - nod.t0 < nod.dur then
				poseObject(c, o, now - nod.t0, nod.tracks)
			elseif nod then
				o.nod, o.restart = nil, nod.t0 + nod.dur -- the nod ends in the idle's first frame: the loop goes on from there
				poseObject(c, o, now - o.restart, nil, true)
			elseif o.restart then
				poseObject(c, o, now - o.restart, nil, true)
			else
				poseObject(c, o, ct)
			end
		end
	end
end

-- M14 P5: both reindeer look up and nod (SantaV2MotionData.reindeer_a / reindeer_b `nod`; Santa's v2 art only)
-- FIXTURE (CharacterMotion's debug "fixture" only): a look-up-and-nod on the Head, absolute convention, ending at rest
local function fixtureNods(): any
	local out = {}
	for obj, id in NOD_OF do
		local object = if id == "reindeer_a" then "sc_reindeer_a" else "sc_reindeer_b"
		local head = CornerData.pieces[object] and CornerData.pieces[object].Head
		if head then
			local p = head.pivot
			local function k(t, rx)
				return { t = t, pos = { p[1], p[2], p[3] }, rotDeg = { rx, 0, 0 }, scale = { 1, 1, 1 }, ease = "sine_inout", fade = 0 }
			end
			out[obj] = { dur = 1.4, tracks = { Head = { k(0, 0), k(0.4, -22), k(0.75, 14), k(1.05, -6), k(1.4, 0) } } }
		end
	end
	return out
end

local function nod(c)
	local nods = c.nods or (CharacterMotion and CharacterMotion.fixture() and fixtureNods()) or nil
	if c.still or not nods then
		return
	end
	for _, o in c.objects do
		local n = nods[o.name]
		if n and o.anim and not (o.nod and os.clock() - o.nod.t0 < o.nod.dur) then
			-- r3 (QA Q6 MAJOR 2): the pose the idle loop shows right now (the same clock poseAll uses), blended out of
			local now = os.clock()
			local idle = CornerData.clips[o.object] and CornerData.clips[o.object].idle
			local pieces = CornerData.pieces[o.object]
			local Pose = CharacterMotion.Pose
			local from, window
			if idle and pieces then
				local dur = CornerData.durations[o.object].idle
				local t = if o.restart then (now - o.restart) % dur else (now - c.cornerT0 + (CLOCK_OFFSET[o.name] or 0)) % dur
				from = Pose.cornerValues(pieces, idle, t, nil, {})
				window = Pose.nodBlendFor(Pose.rotGap(from, Pose.cornerValues(pieces, n.tracks, 0, idle, {})))
			end
			o.nod = { tracks = n.tracks, dur = n.dur, t0 = now, from = from, window = window }
			stats.nods += 1
		end
	end
end

-- greet / sold (= thanks): through CharacterMotion (its sound also under "Less motion", as before)
local function playClip(name: string)
	if not cur or not CharacterMotion then
		return false
	end
	CharacterMotion.trigger("santa", if name == "sold" then "thanks" else name)
	return true
end
Santa.play = playClip

-- christmas egg uids the client has seen (shelf + cradles): a NEW one on the shelf is a purchase from Santa
local function christmasUids(s: any, into: { [string]: boolean }): { [string]: boolean }
	if type(s) ~= "table" then
		return into
	end
	for _, e in (type(s.shelf) == "table" and s.shelf or {}) do
		if type(e) == "table" and e.eggType == "christmas" and type(e.eggUid) == "string" then
			into[e.eggUid] = true
		end
	end
	local slots = type(s.cradles) == "table" and s.cradles.slots
	for _, e in (type(slots) == "table" and slots or {}) do
		if type(e) == "table" and e.eggType == "christmas" and type(e.eggUid) == "string" then
			into[e.eggUid] = true
		end
	end
	return into
end

local function track(c, conn)
	table.insert(c.conns, conn)
	stats.conns += 1
end

local function clear(why: string?)
	gen += 1
	local c = cur
	cur = nil
	if Prompts and Prompts.isRegistered(PROMPT_ID) then
		Prompts.unregister(PROMPT_ID)
	end
	if not c then
		return
	end
	if ShopPanel and ShopPanel.vendor() == "santa" then
		ShopPanel.close()
	end
	for _, conn in c.conns do
		conn:Disconnect()
		stats.conns -= 1
	end
	table.clear(c.conns)
	if CharacterMotion then
		CharacterMotion.unregister("santa")
	end
	c.root:Destroy()
	stats.clears += 1
	stats.lastClear = why or "?"
end

-- M14P2 W1: nothing here waits or gives up. What Santa needs (the street's SantaSpawn, which streams like any part, and
-- the two templates) is looked up at once; when something is missing, build() arms one listener and sync() runs again
-- the moment a missing piece arrives (no polling, no time limit). The listener is dropped once Santa stands.
local function standCFrame(): CFrame?
	local world = Workspace:FindFirstChild("HAC_World")
	local street = world and world:FindFirstChild("Street")
	local spot = street and street:FindFirstChild("Santa")
	local spawn = spot and spot:FindFirstChild("SantaSpawn")
	local cf = spawn and spawn:GetAttribute("SantaStand")
	return if typeof(cf) == "CFrame" then cf else nil
end

local NEEDS = { HAC_World = true, Street = true, Santa = true, SantaSpawn = true, Assets = true, SantaCorner = true, CharactersV3 = true }
local waitConns: { RBXScriptConnection } = {}
local waitQueued = false
local sync: () -> ()
local function stopWaiting()
	for _, c in waitConns do
		c:Disconnect()
	end
	waitConns = {}
end
local function waitForParts()
	if #waitConns > 0 then
		return
	end
	stats.waits = (stats.waits or 0) + 1
	local function poke(d: Instance)
		if NEEDS[d.Name] and not waitQueued and not cur then
			waitQueued = true
			task.defer(function()
				waitQueued = false
				sync()
			end)
		end
	end
	table.insert(waitConns, Workspace.DescendantAdded:Connect(poke))
	table.insert(waitConns, HAC.DescendantAdded:Connect(poke))
end

local joinTest = false -- Studio debug "joinTest": build as if no state had been pushed yet (a join)
local onState: (any, any) -> ()
local function build()
	if cur then
		return
	end
	gen += 1
	local assets = HAC:FindFirstChild("Assets")
	local santaT = assets and assets:FindFirstChild("Santa")
	local cornerT = assets and assets:FindFirstChild("SantaCorner")
	local stand = standCFrame()
	-- M15 PB SK2: the v3 figure when BOTH its art and its motion exist (else today's Santa exactly)
	local v3Set = assets and assets:FindFirstChild(V3_FOLDER)
	local v3Tpl = v3Set and v3Set:FindFirstChild("santa")
	local v3Mod = CharacterMotion.motionModule(V3_MODULE)
	local v3Data = type(v3Mod) == "table" and type(v3Mod.santa) == "table" and type(v3Mod.santa.clips) == "table" and v3Mod.santa or nil
	local useV3 = v3Data ~= nil and v3Tpl ~= nil and v3Tpl:IsA("Model")
	if not (cornerT and stand and (santaT or useV3)) then
		waitForParts() -- built when they arrive (streaming / late replication); not an error
		return
	end
	stopWaiting()
	local alt = layoutNow == "stall"
	local root = Instance.new("Model")
	root.Name = "SantaCorner"
	-- M12 B33: standCF = Santa's standing point once scaled about the front line; santaCF / stallCF / o.cf are corner-local
	local c = {
		root = root, standCF = stand * CFrame.new(0, 0, T.FRONT_Z * (1 - T.SCALE)), conns = {}, objects = {}, santaParts = {}, layout = layoutNow,
		santaCF = CFrame.new(T.SANTA_AT), stallCF = CFrame.new(if alt then T.STALL_AT else T.SANTA_AT),
		idleT0 = os.clock(), cornerT0 = os.clock(), oneShot = nil, hold = nil, still = UI.Motion.reduced,
		-- r3 (QA Q6 MINOR): before the first state push `seen` stays nil: that push is only a baseline (no gift at join)
		armed = true, seen = if State.state ~= nil and not joinTest then christmasUids(State.state, {}) else nil, lit = 0,
	}
	-- M12 B33: a fresh clone (template parts in model space, pivot at the origin) placed at corner-local `at`, scaled
	local function scaleTo(m: Instance, at: CFrame)
		for _, p in m:GetDescendants() do
			if p:IsA("BasePart") then
				p.CFrame = place(c, at * p.CFrame)
				p.Size *= T.SCALE
			elseif p:IsA("SpecialMesh") then
				p.Scale *= T.SCALE
				p.Offset *= T.SCALE
			end
		end
	end
	-- Santa: B01's pieces; the default layout drops the display stall (Stall, Eggs)
	-- M15 PB SK2 (RC7 C1): v3 = a clone of Assets.CharactersV3.santa ONLY (never Assets.Santa: no second lantern)
	local santa = if useV3 then v3Tpl:Clone() else santaT:Clone()
	santa.Name = "Santa"
	-- M14 P5: Santa's Part 5 art = his v1 model + the NEW pieces of Assets.Characters.santa (same model space), with the
	-- SantaV2MotionData clips; either missing = today's Santa exactly
	local v2Mod = CharacterMotion.motionModule(V2_MODULE)
	local v2 = type(v2Mod) == "table" and type(v2Mod.santa) == "table" and type(v2Mod.santa.clips) == "table" and v2Mod.santa or nil
	local v2Art = (not useV3) and v2 and CharacterMotion.asset("santa")
	if not v2Art then
		v2 = nil
	end
	if v2Art then
		local into = santa:FindFirstChild("Anim")
		local from = v2Art:FindFirstChild("Anim")
		for _, p in (into and from and from:GetChildren()) or {} do
			if p:IsA("BasePart") and not into:FindFirstChild(p.Name) then
				p:Clone().Parent = into
			end
		end
	end
	-- the reindeer nods (SantaV2MotionData ids reindeer_a / reindeer_b): with the v2 art as before; M15 PB SK2 (RC7 C4):
	-- with the v3 figure too, read from the motion module alone (the nod needs no v2 art)
	if (v2Art or useV3) and type(v2Mod) == "table" then
		c.nods = {}
		for obj, id in NOD_OF do
			local clip = type(v2Mod[id]) == "table" and v2Mod[id].clips and v2Mod[id].clips.nod
			local object = if id == "reindeer_a" then "sc_reindeer_a" else "sc_reindeer_b"
			local pieces = CornerData.pieces[object]
			if type(clip) == "table" and type(clip.tracks) == "table" and pieces then
				-- the corner poser reads absolute pivot positions; a nod keyed as offsets (the shopkeepers convention) is converted
				local tracks = if CharPlan.isAbsoluteKeys(clip.tracks, pieces) then clip.tracks else CharPlan.toAbsolute(clip.tracks, pieces)
				fillFade(tracks)
				c.nods[obj] = { tracks = tracks, dur = clip.duration or 1.6 }
			end
		end
	end
	for _, p in santa:GetDescendants() do
		if p:IsA("BasePart") then
			quiet(p)
			if not useV3 and not alt and (p.Name == "Stall" or p.Name == "Eggs") and p.Parent and p.Parent.Name == "Anim" then
				p:Destroy()
			elseif p.Parent and p.Parent.Name == "Anim" then
				c.santaParts[p.Name] = p
			end
		end
	end
	if useV3 then
		-- RC7 C1: no scaleTo (it would scale Size and SpecialMesh.Scale by 1.2 and break the gift's rest scale); the model
		-- origin is his feet: the Root (iconPart) goes to the standing point
		c.v3 = true
		local top = tonumber(santa:GetAttribute("Top")) or tonumber(santa:GetAttribute("Height")) or 6.7
		c.top = top -- RC7 C3: the hat top as the manifest names it (7.514), never Height x SCALE
		santa:PivotTo(c.standCF)
	else
		scaleTo(santa, c.santaCF)
	end
	santa.Parent = root
	-- M15 PB SK2 fix round 2 (R15-56): nobody may stand inside him (his figure never collides). An invisible, anchored
	-- box around his body at his standing point, arms left out (x +-1.25; his upper arms start at +-1.15 and swing
	-- outside it): static, so a gesture never pushes anyone. 20 tall, not shoulder height: in Play a jumping 9.2-tall
	-- avatar landed on a 5.0 top (its head inside his) and climbed onto a 13 top; at 20 and 30 it never got on. Collide true, query true (Roblox
	-- allows query false only on non-colliding parts; nothing raycasts his corner), touch false, transparent (the
	-- follow camera ignores it). The same for every figure he wears (v1, v2, v3: all stand on c.standCF).
	do
		local g = Instance.new("Part")
		g.Name = "StandGuard"
		g.Anchored, g.CanCollide, g.CanQuery, g.CanTouch, g.CastShadow = true, true, true, false, false
		g.Transparency = 1
		g.Size = Vector3.new(2.5, 20, 1.9) -- x his width (arms outside), y from his feet up out of reach, z belly (front, -Z) to back
		g.CFrame = c.standCF * CFrame.new(0, 10, -0.15)
		g:SetAttribute("Guard", true)
		g.Parent = root
	end
	-- the corner: B16's objects at their layout spots (one CFrame: the standing point, Santa facing -Z)
	for _, row in CORNER do
		local name, id, x, z, yaw = row[1], row[2], row[3], row[4], row[5]
		local tpl = cornerT:FindFirstChild(id)
		if tpl then
			if alt and name == "Sleigh" then
				x, z = x + T.SLEIGH_BACK.X, z + T.SLEIGH_BACK.Z
			end
			local m = tpl:Clone()
			m.Name = name
			local cf = CFrame.new(x, 0, z) * CFrame.Angles(0, math.rad(yaw), 0)
			scaleTo(m, cf)
			local anim = m:FindFirstChild("Anim")
			local o = { name = name, object = id, model = m, cf = cf, anim = nil }
			for _, p in m:GetDescendants() do
				if p:IsA("BasePart") then
					quiet(p)
				end
			end
			if anim and CornerData.pieces[id] then
				o.anim = {}
				for _, p in anim:GetChildren() do
					o.anim[p.Name] = p
				end
			end
			if name == "Arch" then
				local face = m:FindFirstChild("SignFace")
				if face and face:IsA("BasePart") then
					-- M15 PB SG1: the shop style of the one sign kit (src/shared/SignKit.luau). The arch's SignFace (5.5 x 1.3
					-- after SCALE) is too small for 2.0-stud text, so the word gets its own kit board, sized from the word,
					-- hung just in front of the face and centred on it; self-lit like every sign
					local SignKit = require(HAC:WaitForChild("Shared"):WaitForChild("SignKit"))
					local need = SignKit.boardSize("shop", T.BOARD_WORD)
					local board = Instance.new("Part")
					board.Name = "WordBoard"
					board.Size = Vector3.new(need.X, need.Y, 0.2)
					-- M15 PB SG2: MOUNTED ON the beam: lower edge on the cross beam's top (the art's blank face starts
					-- 0.1 x scale above it; art board 4.6 wide), so the beam and its garland stay in view; in front
					-- of the art frame's snow cap (0.24 in front of the arch's plane at 1.2) so nothing pokes through
					local s = face.Size.X / 4.6
					board.CFrame = face.CFrame * CFrame.new(0, -face.Size.Y / 2 - 0.1 * s + need.Y / 2, -(face.Size.Z / 2 + 0.2))
					board.Color = Color3.fromHex(SignKit.STYLES.shop.board)
					board.Material = Enum.Material.SmoothPlastic
					board.Anchored = true
					quiet(board)
					board.Parent = m
					SignKit.apply(board, Enum.NormalId.Front, "shop", T.BOARD_WORD).Name = "Word"
				end
			end
			table.insert(c.objects, o)
			m.Parent = root
		end
	end
	-- lit parts (lanterns, bulbs, star, flame): soft by day / warm at night through World once it offers the hook
	if World and type(World.registerLights) == "function" then
		for _, m in root:GetChildren() do
			local ok = pcall(World.registerLights, m)
			c.lit += if ok then 1 else 0
		end
	end
	cur = c
	poseAll(c, os.clock())
	root.Parent = folder
	stats.builds += 1
	-- M14 P5: Santa's figure -> CharacterMotion. base = place(c, santaCF) written as one CFrame with the scale on pivots
	-- and offsets (place(c, A * B) = base * scaled(B), docs/m12/B33); the Stall root (alt layout) has its own frame
	-- v2: CharacterPose.mergeSanta (the v2 order + v1's Stall / Eggs at rest for the "stall" layout; RV4 m3)
	local data = if useV3 then v3Data elseif v2 then CharacterMotion.Pose.mergeSanta(MotionData, v2) else MotionData
	c.data = data
	-- M15 PB SK2 (RC7 C2): the idle's busy window from the model (attribute IdleBusy, ImportCharacters), as Vendors.luau
	local busy = useV3 and santa:GetAttribute("IdleBusy") or nil
	CharacterMotion.register("santa", {
		model = santa, parts = c.santaParts, data = data, f = if useV3 then 1 else T.SCALE,
		-- RC7 C1: the v3 model's origin is his feet = the standing point (T.SANTA_AT is the v1 model's); no Stall root
		base = if useV3 then c.standCF else c.standCF * CFrame.new(T.SANTA_AT * T.SCALE),
		roots = if useV3 then nil else { Stall = c.standCF * CFrame.new((if alt then T.STALL_AT else T.SANTA_AT) * T.SCALE) },
		legacy = (not useV3) and v2 == nil, kind = if useV3 then "v3:santa" elseif v2 then "v2:santa" else "v1:santa", phase = 0,
		greetIn = T.GREET_IN, greetRearm = T.GREET_REARM, center = c.standCF.Position,
		-- r3 (QA Q6 MAJOR 1): his hat top at rest = the v1 model's Height (5.62, hat included) x SCALE
		-- M15 PB SK2 (RC7 C3): v3: the model's Top attribute (7.514) at f 1
		top = c.standCF.Position + Vector3.new(0, if useV3 then c.top else (tonumber(santaT:GetAttribute("Height")) or 5.62) * T.SCALE, 0),
		iconPart = santa.PrimaryPart or c.santaParts.Body,
		alias = if useV3 then nil else { thanks = "sold" }, -- v1: his `sold` hop is the thank-you
		busy = if typeof(busy) == "NumberRange" then { { t0 = busy.Min, t1 = busy.Max } } else nil,
		onTrigger = function(kind: string)
			if cur ~= c then
				return
			end
			if kind == "greet" then
				stats.greets += 1
			elseif kind == "thanks" then
				stats.solds += 1
				nod(c)
			end
		end,
	})
	-- the prompt, on Santa himself (status chip above his hat, the button beside his body)
	local function onSanta(): Vector3?
		-- M15 PB SK2 (RC7 S2): v3: above his hat (Top + 0.4, as Vendors.luau), not on it
		if cur and cur.v3 then
			return cur.standCF.Position + Vector3.new(0, cur.top + V3.CHIP_GAP, 0)
		end
		return if cur then cur.standCF.Position + Vector3.new(0, 6.1 * T.SCALE, 0) else nil
	end
	Prompts.register(PROMPT_ID, {
		kind = "santa", -- ShopPanel's vendor kind: open(nil, "santa") finds the last "santa" prompt
		anchor = onSanta,
		sideAnchor = function(): Vector3?
			local cam = Workspace.CurrentCamera
			if not (cur and cam) then
				return nil
			end
			-- screen-right of Santa at chest height, past his waving arm and the button's key hint (B25: 1.3 covered his arm)
			-- M15 PB SK2 (RC7 S3): v3's sack and gift sit further out (x -3.05): the button 3.0 x SCALE out clears them
			return cur.standCF.Position + Vector3.new(0, 2.6 * T.SCALE, 0) + cam.CFrame.RightVector * (if cur.v3 then V3.SIDE_X else 2.4) * T.SCALE
		end,
		getState = function(): any
			return { status = "Santa", action = "Shop", icon = "shop", enabled = true, target = "santa" }
		end,
		onActivate = UI.debounce(function()
			local ok, e = pcall(ShopPanel.open, PROMPT_ID, "santa")
			if not ok then
				warn("[HAC] Santa: ShopPanel.open: " .. tostring(e))
			end
		end, 0.5),
	})
	-- per frame: the corner props, only near the camera (and not with "Less motion"); Santa's greet distance and his
	-- figure: CharacterMotion (M14 P5)
	track(c, RunService.Heartbeat:Connect(function()
		local now = os.clock()
		local cam = Workspace.CurrentCamera
		local near = cam and (cam.CFrame.Position - c.standCF.Position).Magnitude <= T.POSE_RANGE
		c.posing = near and (not c.still or c.hold ~= nil)
		if c.posing then
			poseAll(c, now)
			stats.poseSec += os.clock() - now -- the posing work only (debug "info": average per posed frame)
			stats.poseFrames += 1
		end
	end))
	-- sold: a NEW Christmas egg on the shelf (a replayed nonce changes nothing, so plays nothing)
	track(c, State.changed:Connect(function(s)
		onState(c, s)
	end))
end

-- a state push: a Christmas egg uid not seen before = a sale (CharacterPlan.freshUids: the first state = baseline)
function onState(c, s)
	if cur ~= c then
		return
	end
	local fresh
	c.seen, fresh = CharPlan.freshUids(c.seen, christmasUids(s, {}))
	if fresh then
		playClip("sold") -- = CharacterMotion "thanks" (v1: the `sold` hop); counted and the reindeer nod in onTrigger
	end
end

function sync()
	if HAC:GetAttribute("Event_snowfall") == true then
		local ok, err = pcall(build)
		if not ok then
			warn("[HAC] Santa: " .. tostring(err))
		end
	else
		stopWaiting()
		clear("snow_off")
	end
end

function Santa.start()
	if folder then
		return
	end
	UI = require(Client:WaitForChild("UI"))
	Prompts = require(Client:WaitForChild("Prompts"))
	World = require(Client:WaitForChild("World"))
	State = require(Client:WaitForChild("State"))
	ShopPanel = require(Client:WaitForChild("ShopPanel"))
	local function optional(name: string): any
		local m = Client:FindFirstChild(name)
		local ok, mod = pcall(function()
			return m and require(m)
		end)
		return if ok and type(mod) == "table" then mod else nil
	end
	Sfx = optional("Sfx")
	local seq = optional("HatchSequence")
	sample = seq and type(seq.sample) == "function" and seq.sample or nil
	CharacterMotion = require(Client:WaitForChild("CharacterMotion")) -- M14 P5: Santa's figure, greet, thanks, shrug
	CharPlan = CharacterMotion.Plan
	folder = Instance.new("Folder")
	folder.Name = "HAC_Santa"
	folder.Parent = Workspace
	HAC:GetAttributeChangedSignal("Event_snowfall"):Connect(sync)
	UI.Motion.changed:Connect(function(reduced)
		local c = cur
		if c then
			c.still = reduced
			c.cornerT0 = os.clock()
			poseAll(c, os.clock()) -- reduced: the rest pose at once; back on: the corner loops from their start
		end
	end)
	CharacterMotion.onRebuild("Santa", function() -- Studio debug "chars" "rebuild"
		clear("debug_rebuild")
		sync()
	end)
	sync()
end

-- Studio-only (HAC_ClientDebug "santa"): a = nil | "info" | "greet" | "sold" | "alt" (switch layouts, rebuild) |
-- "hold" (b = clip, c = seconds: freeze Santa there and every corner loop at c, or at d when given) | "go" | "rest"
function Santa.debug(a: any, b: any, c: any, d: any): any
	if not RunService:IsStudio() then
		return nil
	end
	local result: any = false
	if a == "greet" or a == "sold" then
		result = playClip(a)
	elseif a == "alt" then
		layoutNow = if layoutNow == LAYOUT then (if LAYOUT == "stall" then "one_sleigh" else "stall") else LAYOUT
		clear("debug_alt")
		sync()
		task.wait(0.2)
		result = layoutNow
	elseif a == "hold" and cur then
		-- M15 PB SK2: the clips of the figure he wears (v3 has `action`); v1 / v2 as before
		local clips = (cur.data and cur.data.clips) or MotionData.clips
		local clip = if clips[b] then b else "idle" -- (fix round 1, RD1 note 5: a clip his figure lacks = idle)
		cur.hold = { clip = clip, t = tonumber(c) or 0, corner = tonumber(d) }
		CharacterMotion.hold("santa", clip, tonumber(c) or 0) -- M14 P5: Santa's figure is CharacterMotion's
		poseAll(cur, os.clock())
		result = true
	elseif a == "joinTest" then
		-- r3 (QA Q6 MINOR): the join order with eggs already owned. Santa is rebuilt as if no state had arrived yet, then
		-- the current state (Christmas eggs on the shelf / in cradles) is delivered as the FIRST push through the real
		-- handler. Result: sales counted before / after (equal = no gift at join), then a second push of the same state
		local before = stats.solds
		joinTest = true
		clear("debug_join")
		sync()
		joinTest = false
		local c0 = cur
		local baseline = c0 ~= nil and c0.seen == nil
		if c0 then
			onState(c0, State.state)
			onState(c0, State.state)
		end
		local n = 0
		for _ in christmasUids(State.state, {}) do
			n += 1
		end
		result = { christmasEggs = n, baselineBeforeFirstPush = baseline, soldsBefore = before, soldsAfter = stats.solds }
	elseif a == "go" and cur then
		cur.hold = nil
		CharacterMotion.hold("santa", nil)
		cur.cornerT0 = os.clock()
		result = true
	end
	local cc = cur
	local cm = CharacterMotion and CharacterMotion.info().chars.santa
	local cost = CharacterMotion and CharacterMotion.cost()
	return {
		result = result, built = cc ~= nil, layout = cc and cc.layout or layoutNow,
		folderInstances = if folder then #folder:GetDescendants() else -1,
		connections = stats.conns, promptRegistered = Prompts ~= nil and Prompts.isRegistered(PROMPT_ID),
		clip = cc and (if cc.hold then "hold:" .. cc.hold.clip elseif cm then cm.clip else "idle") or false,
		figure = cm and cm.kind or false, nods = stats.nods,
		posing = cc and cc.posing or false, still = cc and cc.still or false, armed = cm and cm.armed or false,
		sampler = sample ~= nil, lightsHook = World ~= nil and type(World.registerLights) == "function", lit = cc and cc.lit or 0,
		sfxBells = Sfx ~= nil and type(Sfx.has) == "function" and Sfx.has("santa_bells"),
		sfxSold = Sfx ~= nil and type(Sfx.has) == "function" and Sfx.has("santa_sold"),
		builds = stats.builds, clears = stats.clears, greets = stats.greets, solds = stats.solds, lastClear = stats.lastClear or false,
		-- the corner props' posing here; every character's figure (Santa included): charsMs = CharacterMotion's median
		poseMsAvg = if stats.poseFrames > 0 then stats.poseSec / stats.poseFrames * 1000 else 0, poseFrames = stats.poseFrames,
		charsMs = cost and cost.medianMs or false,
		stand = cc and { cc.standCF.X, cc.standCF.Y, cc.standCF.Z } or false,
		waiting = #waitConns > 0, waits = stats.waits or 0, -- M14P2 W1: listening for late parts / templates
	}
end

return Santa
