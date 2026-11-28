--!nonstrict
-- Fx (W3): client-only world effects for the egg pass. Contract: docs/EGG_PASS.md; design + budgets: docs/FX_SFX.md.
--
--   Fx.init({ reducedMotion = function(): boolean })
--   Fx.play(name, at: CFrame | BasePart | Model | Attachment | Vector3, opts: { family, rarity, scale, step }?)
--   Fx.stopAll()
--   Fx._stats() -> { emitters, particles, lights, ringBlocks, active, played, dropped, culled, preempted, errors, caps }
--
-- `at` is the focal point itself (no offsets are added): egg top for egg_ready_pulse, crack seam for crack_light,
-- shell seam for hatch_pop / rarity_ring, cradle base for cradle_wake, building base for building_land, building top
-- for star_pop, character root for wish_claim, sign or plot centre for maple_lane.
--
-- No uploaded assets: two built-in particle textures (assumed present, verify in Studio), neon block rings (plain
-- Parts), at most 2 PointLights. Everything is pooled and reused; bursts use ParticleEmitter:Emit(n), never Enabled.
-- Hard caps (enforced here): 6 emitters, 250 particles (estimated from emit counts x lifetime), 2 lights, 80 ring blocks.
-- Over budget: lower-priority effects are stopped first, then optional layers are dropped, then the new effect is
-- dropped. Effects more than 150 studs from the camera are skipped. No camera shake, no screen flash, every brightness
-- change ramps over >= 0.15 s. Reduced motion: an effect is either nothing or one static soft-fading ring glyph.
-- Nothing essential lives only here: the reveal card / HUD carries every piece of information.
-- Dependency-free (requires nothing), non-yielding, never errors outward.
--
-- Themes pass (T7, docs/SIGNATURES.md): signature placement effects `signature_<name>` for the eight Mythic /
-- Celestial buildings plus the fallbacks `signature_mythic` / `signature_celestial`, all at priority 1.5 (just below
-- hatch_pop), focal point = the building's crown. opts: { stage = "accent" | "crown" (Celestial builds up in two
-- stages), height = building height (studs), reduced = true (force the reduced form), observer = true (cheap: essential
-- layers only, half the particles, no light) }. Reduced form = one static soft glyph at the crown (Mythic: gem hexagon of
-- 6 tiles; Celestial: 8-ray sunburst), no particles. Rings gained options `arc`, `face` (plane faces the camera),
-- `drop` + `rise` (climb), `colors`; new block layer `confetti` (SmoothPlastic squares, ballistic, from the ring pool).
-- hatch_pop / rarity_ring accept Legendary (the Uncommon ring scaled up), Mythic and Celestial (the Rare rings with a
-- taller crown). Fx.has(name) tells callers whether an effect exists.
--
-- Suburban pass (worker 10, docs/VFX_NOTES.md): a MESH VFX layer. Seven Blender-built meshes with painted alpha
-- textures (art/blender/hac_vfx_v1.py; templates ReplicatedStorage.HAC.Assets.Vfx/<name>, built by
-- studio/ImportVfx.luau: Part + SpecialMesh FileMesh rbxasset://HAC/vfx_v1/...) are cloned into a pool and driven by the
-- same single RenderStepped stepper: SpecialMesh.Scale, Part.Transparency and SpecialMesh.VertexColor (the tint and the
-- brightness: Neon does not glow on a textured SpecialMesh), one BulkMoveTo per frame. <= 12 mesh parts alive, inside
-- the old caps and the priority / preempt / degrade system (`meshes` is a plan layer like bursts and rings; optional
-- layers carry essential = false). New effects: place_settle, place_first_<rarity>, shop_egg_idle (Fx.idle),
-- signature_estate_lights; mesh versions of crack_light, hatch_pop, rarity_ring, building_land, egg_ready_pulse.
-- Fx.MESH_MODE = "alpha" (textured templates) | "geometry" (TextureId stripped: the same shapes faded only through
-- Transparency, tinted through Part.Color: the fallback if texture alpha misbehaves on SpecialMesh) | "off". When the
-- pack is missing (any of the 7 templates) or the mode is "off", every effect plays its old particle / block version.
-- Fx.idle(key, name, at, opts) / Fx.stopIdle(key): long-lived idles (the shop pedestal shimmer), nearest 3 within 60
-- studs. Fx.preview(name, rarity) (Studio), Fx.setMeshMode(mode), Fx.debugTimeScale(0 = freeze).
--
-- Free-build pass (worker 21, docs/FREEBUILD_PASS.md): `signature_<theme>_<mythic|celestial>` for the 12 theme
-- signatures, ONE parametric plan (Fx.THEME_FX = palette + motif per theme; search "Free-build pass (worker 21)").
-- Stage "accent" = the sweep rings (mesh layer field `bands`: the rise climbs band by band), stage "crown" = the themed
-- crown. Fx._stats() adds sigPlays / sigDegraded / sigDropped / sigPeakMeshes.
--
-- M10 (A06, ruling R-H3): no `light_beam` over the hatched building at any tier (Mythic / Celestial keep their ground
-- halo and rings); the crack arc's brightness is capped at 1.3. New `rim_light` (priority 1): ONE pooled PointLight
-- only (no geometry), opts { range, peak, up, hold, down }, for the Legendary presentation; nothing in reduced motion;
-- over the 2-light cap it is simply dropped.
--
-- M11 (B20): Fx.play returns the effect record, Fx.stop(rec) ends one effect now, Fx.showcase(token, on?) raises the caps
-- while a token is held (see the function).

local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Lighting = game:GetService("Lighting")

local Fx = {}

-- M11 (B22 round 2, ruling: the white-out limit wins): on bright ground (daylight and snow) a pop light pushes the snow
-- around it past near-white (Q3: Legendary 7.4 %, Mythic 28 % of the frame). Every Fx light's peak is scaled by
-- brightGround() and its range by BRIGHT_RANGE_K there (lights only; timings untouched). Daylight = Lighting.Brightness
-- >= 1.5 (the day-night cycle: 3 by day, 0.6 at night).
local BRIGHT_GROUND_K, BRIGHT_RANGE_K = 0.25, 0.6
function Fx.brightGround(): number
	local h = ReplicatedStorage:FindFirstChild("HAC")
	return if Lighting.Brightness >= 1.5 and h and h:GetAttribute("Event_snowfall") == true then BRIGHT_GROUND_K else 1
end

-- caps ----------------------------------------------------------------------------------------------------------------
local MAX_EMITTERS = 6
local MAX_PARTICLES = 250
local MAX_LIGHTS = 2
local MAX_RING_BLOCKS = 80
local CULL_DISTANCE = 150
local MIN_RAMP = 0.15 -- seconds: the shortest brightness change anywhere in Fx
local MAX_RING_WIDTH = 9 -- studs, outer edge to outer edge
local MAX_MESH = 12 -- Suburban pass: VFX mesh parts alive (busy) at once
local MESH_POOL_MAX = 20 -- mesh instances kept (busy + free); beyond this a free one of another kind is destroyed
Fx.MESH_MODE = "alpha" -- "alpha" | "geometry" | "off" (see the header)

-- Studio-only capture aid: a time scale for every running effect (particles via ParticleEmitter.TimeScale, rings and
-- lights via a scaled clock). 0 freezes effects so one frame per hatch marker can be captured. Ignored outside Studio.
local IS_STUDIO = RunService:IsStudio()
local timeScale = 1
local lastReal = os.clock()
local vNow = lastReal
local function clock(): number
	local r = os.clock()
	vNow += (r - lastReal) * timeScale
	lastReal = r
	return vNow
end

-- Built-in client textures (ship with every Roblox client; assumed present, verify in Studio).
local TEX = {
	sparkle = "rbxasset://textures/particles/sparkles_main.dds", -- the ParticleEmitter default texture
	smoke = "rbxasset://textures/particles/smoke_main.dds",
}

-- priority: lower number = more important
local PRIORITY = {
	hatch_pop = 1,
	rarity_ring = 1,
	rim_light = 1, -- M10: the Legendary presentation light
	maple_lane = 2,
	building_land = 3,
	egg_ready_pulse = 4,
	star_pop = 5,
	wish_claim = 6,
	crack_light = 7,
	cradle_wake = 8,
	-- Suburban pass
	place_first_common = 2.5,
	place_first_uncommon = 2.5,
	place_first_rare = 2.5,
	place_first_legendary = 2.5,
	place_first_mythic = 2.5,
	place_first_celestial = 2.5,
	place_settle = 3.5,
	shop_egg_idle = 9,
}
-- signature placement moments (T7): just below hatch_pop, above everything else
local SIGNATURE_PRIORITY = 1.5

-- colours -------------------------------------------------------------------------------------------------------------
local FAMILY_ALIAS = {
	home = "Home", cozy = "Home", starter_cozy = "Home",
	green = "Green", sprout = "Green", starter_sprout = "Green",
	shop = "Shop", market = "Shop", starter_market = "Shop",
}
local FAMILY_COLORS = {
	Home = { main = Color3.fromRGB(205, 96, 72), accent = Color3.fromRGB(255, 236, 200) }, -- warm brick + cream
	Green = { main = Color3.fromRGB(104, 200, 84), accent = Color3.fromRGB(206, 246, 160) }, -- fresh green
	Shop = { main = Color3.fromRGB(255, 206, 64), accent = Color3.fromRGB(255, 124, 104) }, -- sunny yellow + coral
}
local NEUTRAL = { main = Color3.fromRGB(255, 204, 92), accent = Color3.fromRGB(255, 246, 220) }
local AMBER = Color3.fromRGB(255, 196, 64)
local GOLD_WHITE = Color3.fromRGB(255, 238, 176)
local RARE_GOLD = Color3.fromRGB(255, 190, 40)
local UNCOMMON_CYAN = Color3.fromRGB(92, 206, 236)
local STRAW = Color3.fromRGB(232, 205, 140)
local DUST = Color3.fromRGB(236, 226, 206)
local WARM_LIGHT = Color3.fromRGB(255, 214, 150)
local MAPLE_ORANGE = Color3.fromRGB(235, 120, 50)
local MAPLE_RED = Color3.fromRGB(205, 74, 52)
local MAPLE_GOLD = Color3.fromRGB(250, 190, 70)
-- themes pass palettes (signature moments). Saturated, never white-hot (bloom turns pale neon into blobs).
local WW_GOLD = Color3.fromRGB(255, 190, 60)
local WW_SUN = Color3.fromRGB(255, 146, 52)
local WW_DUST = Color3.fromRGB(226, 184, 116) -- opaque dust: the darker contrast layer
local WW_LANTERN = Color3.fromRGB(255, 168, 64)
local WW_TERRACOTTA = Color3.fromRGB(214, 108, 66)
local WW_STEAM = Color3.fromRGB(244, 234, 218)
local WW_SKY = Color3.fromRGB(96, 192, 206)
local MD_TEAL = Color3.fromRGB(44, 190, 180)
local MD_CORAL = Color3.fromRGB(255, 118, 98)
local MD_SUNNY = Color3.fromRGB(255, 200, 56)
local MD_PINK = Color3.fromRGB(255, 132, 184)
local MD_LEAF = Color3.fromRGB(110, 206, 100)
local AURORA_GREEN = Color3.fromRGB(96, 230, 160)
local AURORA_TEAL = Color3.fromRGB(70, 214, 228)
local AURORA_VIOLET = Color3.fromRGB(150, 120, 255)
local COOL_LIGHT = Color3.fromRGB(190, 236, 255)
-- Suburban pass (mesh layer). Rarity tints are secondary: every tier differs by SHAPE, count and size first.
local DUST_TINT = Color3.fromRGB(236, 222, 196)
local CRACK_AMBER = Color3.fromRGB(255, 170, 60)
local WINDOW_AMBER = Color3.fromRGB(255, 186, 86)
local LANTERN = Color3.fromRGB(255, 206, 120)
local LEGEND_ORANGE = Color3.fromRGB(255, 150, 56)
local MYTHIC_ROSE = Color3.fromRGB(255, 132, 172)
local CELESTIAL_SKY = Color3.fromRGB(150, 176, 255)
local TIER = { common = 1, uncommon = 2, rare = 3, legendary = 4, mythic = 5, celestial = 6 }
local TIER_COLOR = { [2] = UNCOMMON_CYAN, [3] = RARE_GOLD, [4] = LEGEND_ORANGE, [5] = MYTHIC_ROSE, [6] = CELESTIAL_SKY }

local function familyColors(f)
	if type(f) == "string" then
		local key = FAMILY_ALIAS[string.lower(f)]
		if key then
			return FAMILY_COLORS[key]
		end
	end
	return NEUTRAL
end

-- themes pass: the three new rarities borrow a ring style (contract: Legendary = the Uncommon ring scaled up; Mythic and
-- Celestial = the Rare rings with a larger crown). key = style, ring = extra scale, crown = crown point height factor.
local RARITY_STYLE = {
	legendary = { key = "uncommon", ring = 1.35, crown = 1 },
	mythic = { key = "rare", ring = 1, crown = 1.45 },
	celestial = { key = "rare", ring = 1, crown = 1.9 },
}
local crownBoost = 1 -- set by play() for the plan being built (rarityRings reads it)

local function rarityKey(r)
	if type(r) ~= "string" then
		return "common"
	end
	r = string.lower(r)
	if r == "uncommon" or r == "rare" then
		return r
	end
	local style = RARITY_STYLE[r]
	if style then
		return style.key
	end
	return "common"
end

-- sequences -----------------------------------------------------------------------------------------------------------
-- Transparency over life: fade in over >= MIN_RAMP seconds (relative to the shortest lifetime), hold, fade out.
local function fadeSeq(lifeMin: number, base: number)
	local fi = math.clamp(MIN_RAMP / math.max(lifeMin, 0.05), 0.05, 0.45)
	return NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(fi, base),
		NumberSequenceKeypoint.new(0.65, base),
		NumberSequenceKeypoint.new(1, 1),
	})
end

-- Size over life in hard steps (grow, hold, snap down twice): reads as chunky / voxel rather than a smooth shrink.
local function steppedSize(s: number)
	return NumberSequence.new({
		NumberSequenceKeypoint.new(0, s * 0.6),
		NumberSequenceKeypoint.new(0.12, s),
		NumberSequenceKeypoint.new(0.5, s),
		NumberSequenceKeypoint.new(0.51, s * 0.7),
		NumberSequenceKeypoint.new(0.78, s * 0.7),
		NumberSequenceKeypoint.new(0.79, s * 0.4),
		NumberSequenceKeypoint.new(1, s * 0.3),
	})
end

local ZERO_SEQ = NumberSequence.new(0)

-- One burst layer = one pooled emitter + one Emit(n). Missing fields take these defaults.
local function burst(b)
	b.texture = b.texture or TEX.sparkle
	b.n = math.max(1, math.floor(b.n))
	b.life = b.life or NumberRange.new(0.6, 0.9)
	b.speed = b.speed or NumberRange.new(2, 4)
	b.spread = b.spread or Vector2.new(60, 60)
	b.size = b.size or steppedSize(0.6)
	b.color = b.color or ColorSequence.new(NEUTRAL.main)
	b.transparency = b.transparency or fadeSeq(b.life.Min, b.baseT or 0)
	b.accel = b.accel or Vector3.new(0, -4, 0)
	b.drag = b.drag or 2
	b.rot = b.rot or NumberRange.new(0, 0)
	b.rotSpeed = b.rotSpeed or NumberRange.new(0, 0)
	b.lightEmission = b.lightEmission or 0.6
	b.brightness = b.brightness or 1.5
	b.squash = b.squash or ZERO_SEQ
	b.box = b.box or Vector3.new(1, 1, 1)
	b.zOffset = b.zOffset or 0
	if b.essential == nil then
		b.essential = true
	end
	if b.shots then
		-- M11 (B21): timed / placed emissions from ONE emitter: { {delay, off (Vector3 in the `at` frame), n} ... };
		-- b.n becomes the total (budget), b.emitN the default per shot
		b.emitN = b.n
		local total = 0
		for _, sh in b.shots do
			total += math.max(1, math.floor(sh.n or b.emitN))
		end
		b.n = math.max(1, total)
	end
	return b
end

-- state ---------------------------------------------------------------------------------------------------------------
local reducedFn = nil
local root: Folder? = nil
local slots = {} -- { part, em, owner, busyUntil }
local lightSlots = {} -- { part, light, owner }
local freeBlocks = {} -- hidden neon block Parts
local blocksUsed = 0
local blocksMade = 0
local active = {} -- running effect records
local conn: RBXScriptConnection? = nil
local lastRing = nil -- { pos, t, rarity } for hatch_pop / rarity_ring de-duplication
local stats = { played = 0, dropped = 0, culled = 0, preempted = 0, errors = 0, meshPlays = 0, fallbackPlays = 0,
	sigPlays = 0, sigDegraded = 0, sigDropped = 0, sigPeakMeshes = 0 } -- sig* = signature_* effects (free-build pass)
local meshFree = {} -- name -> { Part } (hidden, parented to the root)
local meshMade = 0
local meshBusy = 0
local meshPeak = 0
local HIDDEN_CF = CFrame.new(0, -500, 0)

local function isRunningClient(): boolean
	local ok, v = pcall(function()
		return RunService:IsRunning() and RunService:IsClient()
	end)
	return ok and v == true
end

local function isReduced(): boolean
	if reducedFn then
		local ok, v = pcall(reducedFn)
		if ok then
			return v == true
		end
	end
	local ok, v = pcall(function()
		return (GuiService :: any).ReducedMotionEnabled == true
	end)
	return ok and v == true
end

local function newCarrier(name: string): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Transparency = 1
	p.Size = Vector3.new(1, 1, 1)
	p.CFrame = CFrame.new(0, -500, 0)
	return p
end

-- The pool lives in Workspace.HAC_Fx. If anything destroys that folder the pools are rebuilt on the next play.
local function ensureRoot(): boolean
	if root and root.Parent == Workspace then
		return true
	end
	if not isRunningClient() then
		return false -- never build instances in Edit mode or on the server
	end
	root = Instance.new("Folder")
	root.Name = "HAC_Fx"
	slots, lightSlots, freeBlocks = {}, {}, {}
	blocksUsed, blocksMade = 0, 0
	meshFree, meshMade, meshBusy = {}, 0, 0
	active = {}
	if conn then
		conn:Disconnect()
		conn = nil
	end
	root.Parent = Workspace
	return true
end

local function takeSlot(now: number)
	for _, s in slots do
		if not s.owner or now >= s.busyUntil then
			s.owner = nil
			return s
		end
	end
	if #slots < MAX_EMITTERS then
		local part = newCarrier("FxEmitter")
		local em = Instance.new("ParticleEmitter")
		em.Enabled = false
		em.Rate = 0
		em.LightInfluence = 0
		em.Parent = part
		part.Parent = root
		local s = { part = part, em = em, owner = nil, busyUntil = 0 }
		table.insert(slots, s)
		return s
	end
	return nil
end

local function takeLight()
	for _, l in lightSlots do
		if not l.owner then
			return l
		end
	end
	if #lightSlots < MAX_LIGHTS then
		local part = newCarrier("FxLight")
		local light = Instance.new("PointLight")
		light.Enabled = false
		light.Brightness = 0
		light.Shadows = false
		light.Parent = part
		part.Parent = root
		local l = { part = part, light = light, owner = nil }
		table.insert(lightSlots, l)
		return l
	end
	return nil
end

local function takeBlock(): Part?
	local b = table.remove(freeBlocks)
	if not b and blocksMade < MAX_RING_BLOCKS then
		b = newCarrier("FxRingBlock")
		b.Material = Enum.Material.Neon
		b.Parent = root
		blocksMade += 1
	end
	if b then
		blocksUsed += 1
	end
	return b
end

local function giveBlock(b: Part)
	blocksUsed = math.max(0, blocksUsed - 1)
	if b.Parent == root then
		b.Transparency = 1
		b.CFrame = CFrame.new(0, -500, 0)
		b.Material = Enum.Material.Neon -- confetti borrows blocks as SmoothPlastic
		table.insert(freeBlocks, b)
	else
		blocksMade = math.max(0, blocksMade - 1)
	end
end

-- mesh VFX pool (Suburban pass) ------------------------------------------------------------------------------------------
local MESH_NAMES = { "ring_soft", "ring_stepped", "dust_puff", "sparkle_star", "light_beam", "confetti_sheet", "crack_glow_arc" }
local meshCheckAt, meshCheckOk = -10, false

local function vfxFolder(): Instance?
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	return assets and assets:FindFirstChild("Vfx")
end

local function meshTemplate(name: string): BasePart?
	local f = vfxFolder()
	local t = f and f:FindFirstChild(name)
	if t and t:IsA("BasePart") and t:FindFirstChildOfClass("SpecialMesh") then
		return t
	end
	return nil
end

-- the whole pack present and the mode allows meshes (template lookups re-checked at most once a second)
local function meshPackReady(): boolean
	if Fx.MESH_MODE ~= "alpha" and Fx.MESH_MODE ~= "geometry" then
		return false
	end
	local t = os.clock()
	if t - meshCheckAt < 1 then
		return meshCheckOk
	end
	meshCheckAt = t
	local ok = true
	for _, n in MESH_NAMES do
		if not meshTemplate(n) then
			ok = false
			break
		end
	end
	meshCheckOk = ok
	return ok
end

local function takeMesh(name: string): (BasePart?, SpecialMesh?)
	if meshBusy >= MAX_MESH then
		return nil, nil
	end
	local list = meshFree[name]
	local p = list and table.remove(list)
	if not p then
		if meshMade >= MESH_POOL_MAX then
			for _, l in meshFree do -- make room: drop one idle instance of another kind
				local x = table.remove(l)
				if x then
					x:Destroy()
					meshMade -= 1
					break
				end
			end
			if meshMade >= MESH_POOL_MAX then
				return nil, nil
			end
		end
		local t = meshTemplate(name)
		if not t then
			return nil, nil
		end
		p = t:Clone()
		p.Name = "FxMesh_" .. name
		p.Anchored = true
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = false
		p.Transparency = 1
		p.CFrame = HIDDEN_CF
		p:SetAttribute("FxMesh", name)
		p.Parent = root
		meshMade += 1
	end
	local sm = p:FindFirstChildOfClass("SpecialMesh")
	if not sm then
		p:Destroy()
		meshMade -= 1
		return nil, nil
	end
	-- the texture comes back from the template attribute (ImportVfx stores it), so a mode switch is reversible
	local tex = p:GetAttribute("VfxTexture")
	local want = if Fx.MESH_MODE == "geometry" then "" elseif type(tex) == "string" then tex else sm.TextureId
	if sm.TextureId ~= want then
		sm.TextureId = want
	end
	meshBusy += 1
	meshPeak = math.max(meshPeak, meshBusy)
	return p, sm
end

local function giveMesh(p: BasePart)
	meshBusy = math.max(0, meshBusy - 1)
	if p.Parent == root then
		p.Transparency = 1
		p.CFrame = HIDDEN_CF
		local n = p:GetAttribute("FxMesh")
		if type(n) == "string" then
			meshFree[n] = meshFree[n] or {}
			table.insert(meshFree[n], p)
		end
	else
		meshMade = math.max(0, meshMade - 1)
	end
end

-- accounting ------------------------------------------------------------------------------------------------------------
local function usage(now: number)
	local e, l, p = 0, 0, 0
	for _, s in slots do
		if s.owner and now < s.busyUntil then
			e += 1
		end
	end
	for _, ls in lightSlots do
		if ls.owner then
			l += 1
		end
	end
	for _, rec in active do
		for _, r in rec.particles do
			if now < r.untilT then
				p += r.n
			end
		end
	end
	return e, p, l, blocksUsed
end

local function finish(rec, clear: boolean)
	for _, s in slots do
		if s.owner == rec then
			if clear then
				pcall(function()
					s.em:Clear()
				end)
			end
			s.owner = nil
			s.busyUntil = 0
		end
	end
	for _, ls in lightSlots do
		if ls.owner == rec then
			ls.light.Enabled = false
			ls.light.Brightness = 0
			ls.owner = nil
		end
	end
	for _, ring in rec.rings do
		for _, b in ring.blocks do
			giveBlock(b)
		end
		ring.blocks = {}
	end
	for _, c in rec.confetti do
		for _, pc in c.pieces do
			giveBlock(pc.block)
		end
		c.pieces = {}
	end
	for _, m in rec.meshes do
		if m.part then
			giveMesh(m.part)
			m.part = nil
		end
	end
	rec.particles = {}
	rec.light = nil
	rec.pending = {}
	local onEnd = rec.onEnd
	if onEnd then
		rec.onEnd = nil
		pcall(onEnd) -- M11 (B21): the caller's cleanup (e.g. the star finial's looped sound) on every way an effect ends
	end
end

-- per-frame animation (rings + light ramps), one shared connection, disconnected when idle ---------------------------------
local function ringFrame(ring, now: number)
	local t = now - ring.t0
	local u = math.clamp(t / ring.dur, 0, 1)
	local r = ring.r1
	if not ring.static then
		local e = 1 - (1 - u) ^ 3 -- ease out
		r = ring.r0 + (ring.r1 - ring.r0) * e
		r = math.floor(r / 0.2 + 0.5) * 0.2 -- snap to the 0.2-stud voxel grid: the ring grows in visible steps
	end
	local a
	if t < ring.fadeIn then
		a = t / ring.fadeIn
	elseif t > ring.dur - ring.fadeOut then
		a = math.max(0, (ring.dur - t) / ring.fadeOut)
	else
		a = 1
	end
	local tr = 1 - (1 - ring.minT) * math.clamp(a, 0, 1)
	local n = #ring.blocks
	local spin = ring.spin * t
	-- themes pass: an open arc spreads its blocks end to end; `rise` lifts the centre (ease out) over the ring's life
	local stepA = if ring.arc then ring.arc / math.max(n - 1, 1) else 2 * math.pi / n
	local center = ring.center
	if ring.rise and ring.rise ~= 0 then
		center = center + Vector3.new(0, ring.rise * (1 - (1 - u) ^ 2), 0)
	end
	for i, b in ring.blocks do
		local ang = ring.phase + (i - 1) * stepA + spin
		local cf = center * CFrame.Angles(0, ang, 0) * CFrame.new(r, 0, 0)
		if ring.diamond then
			cf *= CFrame.Angles(0, math.pi / 4, 0)
		end
		b.CFrame = cf
		b.Transparency = tr
	end
end

-- confetti: square blocks thrown out of the focal point, drag-slowed, falling, tumbling; fade in >= MIN_RAMP, fade out
local function confettiFrame(c, now: number)
	local t = now - c.t0
	local a
	if t < c.fadeIn then
		a = t / c.fadeIn
	elseif t > c.dur - c.fadeOut then
		a = math.max(0, (c.dur - t) / c.fadeOut)
	else
		a = 1
	end
	local tr = 1 - (1 - c.minT) * math.clamp(a, 0, 1)
	local k = c.drag
	local travel = if k > 0 then (1 - math.exp(-k * t)) / k else t
	local fall = 0.5 * c.gravity * t * t
	for _, pc in c.pieces do
		local pos = c.origin + pc.v * travel - Vector3.new(0, fall, 0)
		pc.block.CFrame = CFrame.new(pos) * CFrame.Angles(pc.rx + pc.wx * t, pc.ry + pc.wy * t, 0)
		pc.block.Transparency = tr
	end
end

local function lightFrame(rec, now: number)
	local L = rec.light
	if not L then
		return
	end
	local t = now - L.t0
	local k
	if t < L.up then
		k = t / L.up
	elseif t < L.up + L.hold then
		k = 1
	else
		k = math.max(0, 1 - (t - L.up - L.hold) / L.down)
	end
	L.slot.light.Brightness = L.peak * k
	if k <= 0 and t > L.up then
		L.slot.light.Enabled = false
		L.slot.owner = nil
		rec.light = nil
	end
end

-- mesh layers: scale curve, transparency envelope, VertexColor brightness, rise / drift / gravity, spin --------------------
local function backOut(u: number): number
	local v = u - 1
	return 1 + 2.70158 * v * v * v + 1.70158 * v * v
end
local MESH_EASE = {
	linear = function(u)
		return u
	end,
	out = function(u) -- cubic out
		return 1 - (1 - u) ^ 3
	end,
	stepped = function(u) -- cubic out snapped to quarter steps: grows in visible toy steps
		return math.floor((1 - (1 - u) ^ 3) * 4 + 0.5) / 4
	end,
	pop = function(u) -- overshoot to full by 35 %, then shrink in three hard steps to 30 %
		if u < 0.35 then
			return backOut(u / 0.35)
		end
		return 1 - 0.7 * math.floor((u - 0.35) / 0.65 * 4) / 4
	end,
	back = backOut,
}
Fx.MESH_EASE = MESH_EASE

-- 0..1 visibility: linear fade in over fadeIn (>= MIN_RAMP), hold, linear fade out over fadeOut, 0 at dur
local function envelope(t: number, dur: number, fi: number, fo: number): number
	if t < fi then
		return t / fi
	end
	if t > dur - fo then
		return math.max(0, (dur - t) / fo)
	end
	return 1
end
Fx._envelope = envelope

local bulkP, bulkC = {}, {}

local function meshFrame(m, now: number, camPos: Vector3)
	local t = now - m.t0
	if t < 0 then
		return -- delayed layer: still hidden (Transparency 1 since it was taken)
	end
	local k = 1
	if m.follow then
		-- M11 (B21): the layer's base frame (and a uniform scale k for positions) comes from the caller every frame;
		-- nil = the thing it follows is gone: the WHOLE effect ends (step)
		local ok, cf, kk = pcall(m.follow, t)
		if not (ok and typeof(cf) == "CFrame") then
			m.part.Transparency = 1
			m.gone = true
			return
		end
		m.base = cf
		k = tonumber(kk) or 1
	end
	local u = math.clamp(t / m.dur, 0, 1)
	local us = if m.grow then math.clamp(t / m.grow, 0, 1) else u -- M11: the scale curve may end before the layer does
	local e = if m.static then 1 else (MESH_EASE[m.ease] or MESH_EASE.out)(us)
	local a = envelope(t, m.dur, m.fadeIn, m.fadeOut)
	if m.pulse and not m.static then
		-- a gentle flicker: a smooth dip and recovery, each recovery lasting half a period (>= 0.15 s)
		a *= 1 - m.pulse.depth * (0.5 - 0.5 * math.cos(2 * math.pi * t / m.pulse.period))
	end
	a = math.clamp(a, 0, 1)
	local scl = m.s0:Lerp(m.s1, e)
	if k ~= 1 then
		scl = if m.stretch then Vector3.new(scl.X, scl.Y * k, scl.Z) else scl * k -- stretch: only the length follows k
	end
	m.mesh.Scale = scl
	m.part.Transparency = 1 - (1 - m.minT) * a
	m.mesh.VertexColor = m.vc * (1 + (m.glow - 1) * a) -- brightness ramps with the same envelope
	local q = 1 - (1 - u) * (1 - u)
	local qr = q
	if m.bands then
		-- free-build pass: climb band by band (sine in-out inside each band), in step with Signature's lights sweep
		local x = u * m.bands
		local bi = math.min(math.floor(x), m.bands - 1)
		qr = (bi + 0.5 - 0.5 * math.cos(math.pi * math.min(x - bi, 1))) / m.bands
	end
	local up = if m.static then 0 else m.rise * qr - 0.5 * m.gravity * t * t
	local lp = (m.offPos + (if m.static then Vector3.zero else m.drift * q) + Vector3.new(0, up, 0)) * k
	local ang = m.yaw + (if m.static then 0 else m.spin * t)
	local spin = if m.spinZ then CFrame.Angles(0, 0, ang) else CFrame.Angles(0, ang, 0)
	local cf
	if m.billboard then
		local wp = m.base * lp
		cf = if (camPos - wp).Magnitude > 0.05 then CFrame.lookAt(wp, camPos) * m.offRot * spin else CFrame.new(wp)
	else
		cf = m.base * CFrame.new(lp) * m.offRot * spin
	end
	table.insert(bulkP, m.part)
	table.insert(bulkC, cf)
end

local function step()
	local now = clock()
	local cam = Workspace.CurrentCamera
	local camPos = if cam then cam.CFrame.Position else Vector3.zero
	table.clear(bulkP)
	table.clear(bulkC)
	for i = #active, 1, -1 do
		local rec = active[i]
		local ok = pcall(function()
			for _, ring in rec.rings do
				if #ring.blocks > 0 then
					ringFrame(ring, now)
				end
			end
			for _, c in rec.confetti do
				if #c.pieces > 0 then
					confettiFrame(c, now)
				end
			end
			for i2 = #rec.pending, 1, -1 do
				local sh = rec.pending[i2]
				if now >= sh.t then
					table.remove(rec.pending, i2)
					if sh.slot.owner == rec then
						sh.slot.part.CFrame = sh.cf
						sh.slot.em:Emit(sh.n)
					end
				end
			end
			for _, m in rec.meshes do
				if m.gone then
					rec.endT = now -- a followed thing went away: end the effect (and its onEnd) now
				end
				if m.part then
					if now - m.t0 >= m.dur or m.gone then
						giveMesh(m.part) -- done: back to the pool at once (frees the budget for the next effect)
						m.part = nil
					elseif m.part.Parent then
						meshFrame(m, now, camPos)
					end
				end
			end
			lightFrame(rec, now)
		end)
		if not ok or now >= rec.endT then
			table.remove(active, i)
			finish(rec, not ok)
		end
	end
	if #bulkP > 0 then
		pcall(function()
			Workspace:BulkMoveTo(bulkP, bulkC, Enum.BulkMoveMode.FireCFrameChanged)
		end)
	end
	if #active == 0 and conn then
		conn:Disconnect()
		conn = nil
	end
end

local function ensureStepper()
	if not conn then
		conn = RunService.RenderStepped:Connect(step)
	end
end

-- plans ---------------------------------------------------------------------------------------------------------------
-- A plan = { bursts = {burst}, rings = {ringSpec}, light = lightSpec? }. Rings and bursts carry `essential`.

local function ringSpec(s)
	-- keep the outer edge inside MAX_RING_WIDTH whatever the scale
	local half = math.max(s.block.X, s.block.Z) * 0.75
	s.r1 = math.min(s.r1, MAX_RING_WIDTH / 2 - half)
	s.r0 = math.min(s.r0, s.r1)
	s.fadeIn = math.max(s.fadeIn or 0.2, MIN_RAMP)
	s.fadeOut = math.max(s.fadeOut or 0.45, MIN_RAMP)
	s.minT = s.minT or 0.2
	s.spin = s.spin or 0
	s.phase = s.phase or 0
	if s.essential == nil then
		s.essential = true
	end
	return s
end

local function rarityRings(rarity: string, sc: number, static: boolean)
	if rarity == "uncommon" then
		-- ONE ring of flat diamond tiles (matches the Uncommon diamond glyph)
		return {
			ringSpec({
				count = 10, r0 = 0.8 * sc, r1 = 3.2 * sc, block = Vector3.new(0.6, 0.3, 0.6) * sc, diamond = true,
				color = UNCOMMON_CYAN, dur = if static then 1.2 else 1.0, spin = if static then 0 else 0.6,
				static = static, fadeIn = if static then 0.25 else 0.18, fadeOut = 0.45,
			}),
		}
	elseif rarity == "rare" then
		-- TWO rings: inner diamonds + outer "crown" of alternating tall / short blocks, counter-spinning, ~9 studs wide
		-- (reduced motion: only the crown, static - "at most one static glyph")
		local rings = {
			ringSpec({
				-- integration: GOLD_WHITE neon blew out to white blobs under bloom at gameplay distance; a saturated
				-- gold at 35% transparency keeps the crown readable as gold
				count = 16, r0 = 1.0 * sc, r1 = 4.0 * sc, block = Vector3.new(0.5, 0.3, 0.5) * sc, crown = true, crownK = crownBoost,
				color = RARE_GOLD, dur = 1.4, spin = if static then 0 else 0.5, minT = 0.35,
				static = static, fadeIn = if static then 0.25 else 0.2, fadeOut = 0.5, essential = true,
			}),
			ringSpec({
				count = 10, r0 = 0.6 * sc, r1 = 2.6 * sc, block = Vector3.new(0.55, 0.3, 0.55) * sc, diamond = true,
				color = AMBER, dur = if static then 1.4 else 1.3, spin = if static then 0 else -0.8, phase = 0.3, minT = 0.35,
				static = static, fadeIn = if static then 0.25 else 0.2, fadeOut = 0.5, essential = false,
			}),
		}
		if static then
			table.remove(rings, 2)
		end
		return rings
	end
	return {}
end

local function hatchBursts(rarity: string, fc, sc: number)
	if rarity == "rare" then
		return {
			burst({ -- the focal burst: big warm sparkles out and up
				n = 36, size = steppedSize(0.8 * sc), life = NumberRange.new(0.7, 1.1), speed = NumberRange.new(7 * sc, 11 * sc),
				spread = Vector2.new(75, 75), drag = 3.5, accel = Vector3.new(0, -6, 0),
				color = ColorSequence.new(GOLD_WHITE, fc.main), lightEmission = 0.6, brightness = 1.6,
				rot = NumberRange.new(0, 0), rotSpeed = NumberRange.new(-60, 60), box = Vector3.new(1.4, 0.6, 1.4) * sc,
			}),
			burst({ -- slow floating twinkles that linger after the pop
				n = 20, size = steppedSize(0.45 * sc), life = NumberRange.new(1.0, 1.4), speed = NumberRange.new(2, 4),
				spread = Vector2.new(180, 180), drag = 2, accel = Vector3.new(0, 1.5, 0),
				color = ColorSequence.new(fc.accent, AMBER), lightEmission = 0.7, brightness = 2,
				rotSpeed = NumberRange.new(-90, 90), box = Vector3.new(2.5, 1.5, 2.5) * sc, essential = false,
			}),
		}
	elseif rarity == "uncommon" then
		return {
			burst({
				n = 16, size = steppedSize(0.7 * sc), life = NumberRange.new(0.6, 0.9), speed = NumberRange.new(6 * sc, 9 * sc),
				spread = Vector2.new(70, 70), drag = 4, accel = Vector3.new(0, -6, 0),
				color = ColorSequence.new(fc.accent, fc.main), box = Vector3.new(1.2, 0.6, 1.2) * sc,
			}),
			burst({ -- soft opaque puff: the darker contrast layer under the sparkles
				texture = TEX.smoke, n = 6, size = steppedSize(1.2 * sc), life = NumberRange.new(0.5, 0.7),
				speed = NumberRange.new(3, 4), spread = Vector2.new(90, 90), drag = 4, accel = Vector3.new(0, 1, 0),
				color = ColorSequence.new(fc.main), baseT = 0.3, lightEmission = 0, brightness = 1,
				rot = NumberRange.new(0, 360), box = Vector3.new(1.2, 0.6, 1.2) * sc, essential = false,
			}),
		}
	end
	return {
		burst({ -- Common: a small star puff
			n = 10, size = steppedSize(0.6 * sc), life = NumberRange.new(0.6, 0.9), speed = NumberRange.new(5 * sc, 8 * sc),
			spread = Vector2.new(70, 70), drag = 4, accel = Vector3.new(0, -6, 0),
			color = ColorSequence.new(fc.accent, fc.main), box = Vector3.new(1.2, 0.6, 1.2) * sc,
		}),
	}
end

local PLANS = {}

PLANS.egg_ready_pulse = function(fc, rarity, sc, opts, reduced)
	if reduced then
		return nil
	end
	return { bursts = { burst({
		n = 5, size = steppedSize(0.5 * sc), life = NumberRange.new(0.9, 1.3), speed = NumberRange.new(0.6, 1.2),
		spread = Vector2.new(180, 180), drag = 1, accel = Vector3.new(0, 1.2, 0),
		color = ColorSequence.new(fc.accent, fc.main), lightEmission = 0.5, box = Vector3.new(2.2, 1.2, 2.2) * sc,
	}) }, rings = {} }
end

PLANS.cradle_wake = function(fc, rarity, sc, opts, reduced)
	if reduced then
		return nil
	end
	return { bursts = { burst({ -- straw dust, opaque (no glow)
		texture = TEX.smoke, n = 6, size = steppedSize(0.7 * sc), life = NumberRange.new(0.5, 0.8),
		speed = NumberRange.new(1.5, 2.5), spread = Vector2.new(70, 70), drag = 3, accel = Vector3.new(0, -2, 0),
		color = ColorSequence.new(STRAW, Color3.fromRGB(210, 180, 120)), baseT = 0.35, lightEmission = 0, brightness = 1,
		rot = NumberRange.new(0, 360), box = Vector3.new(2.4, 0.3, 2.4) * sc,
	}) }, rings = {} }
end

PLANS.crack_light = function(fc, rarity, sc, opts, reduced)
	if reduced then
		return nil
	end
	local stepN = math.clamp(math.floor(tonumber(opts.step) or 1), 1, 3)
	return { bursts = { burst({ -- short glints that shoot out a fixed distance and stop (high drag)
		n = 2 + stepN, size = steppedSize((0.3 + 0.05 * stepN) * sc), life = NumberRange.new(0.35, 0.55),
		speed = NumberRange.new(3, 5), spread = Vector2.new(25, 25), drag = 6, accel = Vector3.new(0, 0, 0),
		color = ColorSequence.new(GOLD_WHITE, fc.accent), lightEmission = 0.8, brightness = 2,
		box = Vector3.new(0.6, 0.6, 0.6) * sc,
	}) }, rings = {} }
end

PLANS.hatch_pop = function(fc, rarity, sc, opts, reduced)
	if reduced then
		if rarity == "common" then
			return nil
		end
		return { bursts = {}, rings = rarityRings(rarity, sc, true), ring = rarity }
	end
	local plan = { bursts = hatchBursts(rarity, fc, sc), rings = rarityRings(rarity, sc, false), ring = rarity }
	if rarity == "rare" then
		plan.light = { color = WARM_LIGHT, peak = 1.6, range = 10, up = 0.2, hold = 0.15, down = 0.5 }
	end
	return plan
end

PLANS.rarity_ring = function(fc, rarity, sc, opts, reduced)
	if rarity == "common" then
		return nil
	end
	return { bursts = {}, rings = rarityRings(rarity, sc, reduced), ring = rarity }
end

-- M10: one warm light only (the Legendary presentation rim light, placed by HatchSequence behind / above the building)
PLANS.rim_light = function(fc, rarity, sc, opts, reduced)
	if reduced then
		return nil
	end
	return { bursts = {}, rings = {}, light = {
		color = WARM_LIGHT, peak = math.clamp(tonumber(opts.peak) or 1.4, 0, 2), range = math.clamp(tonumber(opts.range) or 12, 4, 20),
		up = tonumber(opts.up) or 0.45, hold = tonumber(opts.hold) or 1, down = tonumber(opts.down) or 0.5,
	} }
end

PLANS.building_land = function(fc, rarity, sc, opts, reduced)
	if reduced then
		return nil
	end
	return { bursts = { burst({ -- a low dust skirt around the base
		texture = TEX.smoke, n = 10, size = steppedSize(0.9 * sc), life = NumberRange.new(0.5, 0.8),
		speed = NumberRange.new(4, 6), spread = Vector2.new(85, 85), drag = 5, accel = Vector3.new(0, 0.5, 0),
		color = ColorSequence.new(DUST, fc.accent), baseT = 0.3, lightEmission = 0, brightness = 1,
		rot = NumberRange.new(0, 360), box = Vector3.new(2.5, 0.2, 2.5) * sc,
	}) }, rings = {} }
end

PLANS.star_pop = function(fc, rarity, sc, opts, reduced)
	if reduced then
		return nil
	end
	return { bursts = { burst({
		n = 6, size = steppedSize(0.55 * sc), life = NumberRange.new(0.7, 1.0), speed = NumberRange.new(3, 5),
		spread = Vector2.new(35, 35), drag = 3, accel = Vector3.new(0, 1, 0),
		color = ColorSequence.new(GOLD_WHITE, AMBER), box = Vector3.new(0.8, 0.4, 0.8) * sc,
	}) }, rings = {} }
end

PLANS.wish_claim = function(fc, rarity, sc, opts, reduced)
	if reduced then
		return nil
	end
	return { bursts = { burst({
		n = 8, size = steppedSize(0.5 * sc), life = NumberRange.new(0.6, 0.9), speed = NumberRange.new(4, 6),
		spread = Vector2.new(50, 50), drag = 3, accel = Vector3.new(0, -3, 0),
		color = ColorSequence.new(AMBER, fc.accent), box = Vector3.new(1, 1, 1) * sc,
	}) }, rings = {} }
end

PLANS.maple_lane = function(fc, rarity, sc, opts, reduced)
	local ring = ringSpec({
		count = 14, r0 = 1.5 * sc, r1 = 4.2 * sc, block = Vector3.new(0.6, 0.35, 0.6) * sc, color = AMBER,
		dur = 1.6, spin = if reduced then 0 else 0.3, static = reduced, fadeIn = if reduced then 0.3 else 0.2, fadeOut = 0.6,
	})
	if reduced then
		return { bursts = {}, rings = { ring } }
	end
	return {
		bursts = {
			burst({ -- tumbling maple "leaves" drifting down
				n = 12, size = steppedSize(0.7 * sc), life = NumberRange.new(1.6, 2.2), speed = NumberRange.new(1, 2),
				spread = Vector2.new(180, 180), drag = 1, accel = Vector3.new(0, -1.5, 0),
				color = ColorSequence.new(MAPLE_ORANGE, MAPLE_RED), lightEmission = 0.3, brightness = 1.2,
				rot = NumberRange.new(0, 360), rotSpeed = NumberRange.new(-90, 90), box = Vector3.new(6, 0.5, 6) * sc,
			}),
			burst({
				n = 10, size = steppedSize(0.55 * sc), life = NumberRange.new(1.6, 2.2), speed = NumberRange.new(1, 2),
				spread = Vector2.new(180, 180), drag = 1, accel = Vector3.new(0, -1.5, 0),
				color = ColorSequence.new(MAPLE_GOLD), lightEmission = 0.4, brightness = 1.4,
				rot = NumberRange.new(0, 360), rotSpeed = NumberRange.new(-120, 120), box = Vector3.new(6, 0.5, 6) * sc,
				essential = false,
			}),
		},
		rings = { ring },
	}
end

-- signature placement moments (T7, docs/SIGNATURES.md) -----------------------------------------------------------------
-- One focal point: the crown (`at`). Mythic = one stage (crown); Celestial = a build-up accent (stage "accent") and a
-- crown burst (stage "crown"). Mythic carries the gem glyph (hexagon of 6 tiles), Celestial the sunburst (8 rays + a
-- ring, facing the camera): rarity reads by shape, not colour. Mythic never uses a light; Celestial uses one.

-- the Mythic gem: 6 flat diamond tiles, horizontal, around the crown
local function gemGlyph(color: Color3, sc: number, static: boolean)
	return ringSpec({
		count = 6, r0 = if static then 1.6 * sc else 0.6 * sc, r1 = 1.6 * sc, block = Vector3.new(0.6, 0.3, 0.6) * sc,
		diamond = true, color = color, dur = if static then 1.5 else 1.3, spin = if static then 0 else 0.7,
		static = static, fadeIn = if static then 0.3 else 0.2, fadeOut = 0.5, minT = 0.3,
	})
end

-- the Celestial sunburst: 8 rays + a ring of 16 small tiles, in a plane facing the camera
local function sunburst(rayColor: Color3, ringColor: Color3, sc: number, static: boolean)
	local rings = {
		ringSpec({
			count = 8, r0 = if static then 2.4 * sc else 0.8 * sc, r1 = 2.4 * sc, block = Vector3.new(1.3, 0.2, 0.34) * sc,
			face = true, color = rayColor, dur = if static then 1.6 else 1.7, spin = if static then 0 else 0.35,
			static = static, fadeIn = if static then 0.3 else 0.25, fadeOut = 0.6, minT = 0.3,
		}),
		ringSpec({
			count = 16, r0 = 0.4 * sc, r1 = 1.25 * sc, block = Vector3.new(0.32, 0.2, 0.32) * sc, diamond = true,
			face = true, color = ringColor, dur = 1.6, spin = -0.5, fadeIn = 0.2, fadeOut = 0.55, minT = 0.35,
			essential = false,
		}),
	}
	if static then
		table.remove(rings, 2) -- reduced: ONE static glyph (the 8 rays)
	end
	return rings
end

-- a half fan of sun rays behind the focal point (Wild West), facing the camera
local function sunFan(color: Color3, sc: number, n: number, r1: number, dur: number?)
	return ringSpec({
		count = n, r0 = 0.7 * sc, r1 = r1 * sc, block = Vector3.new(1.1, 0.2, 0.28) * sc, face = true,
		arc = math.pi, phase = -math.pi, color = color, dur = dur or 1.3, spin = 0, fadeIn = 0.22, fadeOut = 0.5, minT = 0.3,
	})
end

-- an aurora ribbon: an open arc of tiles spiralling up the building to the crown (Modern)
local function ribbon(colors: { Color3 }, sc: number, climb: number)
	return ringSpec({
		count = 12, r0 = 1.9 * sc, r1 = 2.1 * sc, block = Vector3.new(0.5, 0.26, 0.5) * sc, arc = 4.4, colors = colors,
		color = colors[1], dur = 1.25, spin = 2.4, drop = climb, rise = climb, fadeIn = 0.2, fadeOut = 0.45, minT = 0.25,
	})
end

local function confetti(colors: { Color3 }, sc: number, n: number, essential: boolean?)
	return {
		count = n, colors = colors, size = Vector3.new(0.38, 0.38, 0.08) * sc, speed = { 7 * sc, 11 * sc }, cone = 55,
		drag = 2.2, gravity = 7, dur = 1.5, fadeIn = MIN_RAMP, fadeOut = 0.45, minT = 0.08,
		essential = if essential == nil then true else essential,
	}
end

local function sparkles(n: number, c0: Color3, c1: Color3, sc: number, extra: any?)
	local b = {
		n = n, size = steppedSize(0.7 * sc), life = NumberRange.new(0.7, 1.1), speed = NumberRange.new(6 * sc, 10 * sc),
		spread = Vector2.new(75, 75), drag = 3.5, accel = Vector3.new(0, -5, 0), color = ColorSequence.new(c0, c1),
		lightEmission = 0.6, brightness = 1.6, rotSpeed = NumberRange.new(-60, 60), box = Vector3.new(1.4, 0.6, 1.4) * sc,
	}
	for k, v in (extra or {}) do
		b[k] = v
	end
	return burst(b)
end

local function twinkles(n: number, c0: Color3, c1: Color3, sc: number)
	return burst({
		n = n, size = steppedSize(0.45 * sc), life = NumberRange.new(1.0, 1.5), speed = NumberRange.new(1.5, 3.5),
		spread = Vector2.new(180, 180), drag = 2, accel = Vector3.new(0, 1.2, 0), color = ColorSequence.new(c0, c1),
		lightEmission = 0.7, brightness = 1.8, rotSpeed = NumberRange.new(-90, 90), box = Vector3.new(3, 2, 3) * sc,
		essential = false,
	})
end

local function dustPuff(n: number, c: Color3, sc: number, essential: boolean?)
	return burst({ -- soft opaque golden dust: the darker contrast layer under the sparkles
		texture = TEX.smoke, n = n, size = steppedSize(1.3 * sc), life = NumberRange.new(0.7, 1.0),
		speed = NumberRange.new(3, 5), spread = Vector2.new(80, 80), drag = 4, accel = Vector3.new(0, 0.8, 0),
		color = ColorSequence.new(c, WW_DUST), baseT = 0.3, lightEmission = 0, brightness = 1,
		rot = NumberRange.new(0, 360), box = Vector3.new(2.2, 0.8, 2.2) * sc,
		essential = if essential == nil then true else essential,
	})
end

local function riseColumn(n: number, c0: Color3, c1: Color3, sc: number)
	return burst({ -- the Celestial build-up: a slow column of motes drifting up into the crown
		n = n, size = steppedSize(0.5 * sc), life = NumberRange.new(0.8, 1.1), speed = NumberRange.new(1.5, 2.5),
		spread = Vector2.new(15, 15), drag = 1, accel = Vector3.new(0, 2, 0), color = ColorSequence.new(c0, c1),
		lightEmission = 0.6, brightness = 1.5, box = Vector3.new(1.6, 1.6, 1.6) * sc,
	})
end

local function warmLight(peak: number)
	return { color = WARM_LIGHT, peak = peak, range = 12, up = 0.25, hold = 0.2, down = 0.6 }
end

-- def = { tier = "mythic" | "celestial", glyph = Color3 (reduced form colour), accent = fn(sc, opts)?, crown = fn(sc, opts) }
local SIGNATURES = {}

local function sigPlan(def)
	return function(fc, rarity, sc, opts, reduced)
		reduced = reduced or opts.reduced == true
		local stage = if opts.stage == "accent" then "accent" else "crown"
		if reduced then
			if stage == "accent" then
				return nil
			end
			-- ONE static soft accent at the crown, no particles, no light
			if def.tier == "celestial" then
				return { bursts = {}, rings = sunburst(def.glyph, def.glyph, sc, true) }
			end
			return { bursts = {}, rings = { gemGlyph(def.glyph, sc, true) } }
		end
		local fn = def[stage]
		if not fn then
			return nil
		end
		local plan = fn(sc, opts)
		plan.bursts = plan.bursts or {}
		plan.rings = plan.rings or {}
		if opts.observer then
			-- onlookers: essential layers only, half the particles, no light
			local strip = { bursts = {}, rings = {}, confetti = nil, light = nil }
			for _, b in plan.bursts do
				if b.essential then
					b.n = math.max(1, math.floor(b.n / 2))
					table.insert(strip.bursts, b)
				end
			end
			for _, r in plan.rings do
				if r.essential then
					table.insert(strip.rings, r)
				end
			end
			if plan.confetti and plan.confetti.essential then
				plan.confetti.count = math.max(1, math.floor(plan.confetti.count / 2))
				strip.confetti = plan.confetti
			end
			plan = strip
		end
		return plan
	end
end

local function height(opts): number
	return math.clamp(tonumber(opts.height) or 12, 4, 30)
end

-- Wild West: golden dust puffs, warm lantern sparks, a sun-ray fan ------------------------------------------------------
SIGNATURES.signature_mill_unfold = { tier = "mythic", glyph = WW_GOLD,
	crown = function(sc) -- the sail hub: a puff of golden dust, gold sparkles, a fan of sun rays, the gem
		return {
			bursts = { sparkles(18, WW_GOLD, WW_SUN, sc), dustPuff(10, WW_GOLD, sc) },
			rings = { sunFan(WW_GOLD, sc, 9, 2.6), gemGlyph(WW_SUN, sc, false) },
		}
	end,
}
SIGNATURES.signature_depot_lanterns = { tier = "mythic", glyph = WW_LANTERN,
	crown = function(sc) -- warm lantern sparks drifting up + one cream steam puff, the gem in lantern amber
		return {
			bursts = {
				sparkles(16, WW_LANTERN, WW_TERRACOTTA, sc, { speed = NumberRange.new(3, 5), spread = Vector2.new(40, 40),
					accel = Vector3.new(0, 1.5, 0), drag = 2, life = NumberRange.new(0.9, 1.3) }),
				burst({ texture = TEX.smoke, n = 8, size = steppedSize(1.4 * sc), life = NumberRange.new(0.8, 1.1),
					speed = NumberRange.new(2, 3), spread = Vector2.new(25, 25), drag = 2, accel = Vector3.new(0, 2, 0),
					color = ColorSequence.new(WW_STEAM), baseT = 0.35, lightEmission = 0, brightness = 1,
					rot = NumberRange.new(0, 360), box = Vector3.new(1, 0.5, 1) * sc, essential = false }),
			},
			rings = { gemGlyph(WW_LANTERN, sc, false) },
		}
	end,
}
SIGNATURES.signature_lodge_stack = { tier = "celestial", glyph = WW_GOLD,
	accent = function(sc) -- build-up: motes rise into the top tier, a small gold ring gathers
		return {
			bursts = { riseColumn(12, WW_GOLD, WW_SUN, sc) },
			rings = { ringSpec({ count = 10, r0 = 0.6 * sc, r1 = 2.0 * sc, block = Vector3.new(0.4, 0.25, 0.4) * sc,
				diamond = true, color = WW_GOLD, dur = 0.9, spin = 1.2, fadeIn = 0.2, fadeOut = 0.35, minT = 0.35 }) },
		}
	end,
	crown = function(sc) -- the star lantern ignites: sunburst, star sparks, lingering twinkles, golden dust, warm light
		return {
			bursts = { sparkles(40, WW_GOLD, WW_SUN, sc), twinkles(18, WW_STEAM, WW_GOLD, sc), dustPuff(10, WW_GOLD, sc, false) },
			rings = sunburst(WW_GOLD, WW_SUN, sc, false),
			light = warmLight(1.8),
		}
	end,
}
SIGNATURES.signature_observatory_open = { tier = "celestial", glyph = WW_SUN,
	accent = function(sc) -- the dome opens: a fan of sun rays slowly spreads behind the sunstone
		return {
			bursts = { riseColumn(8, WW_SUN, WW_GOLD, sc) },
			rings = { sunFan(WW_SUN, sc, 9, 2.3, 1.0) },
		}
	end,
	crown = function(sc) -- the sunstone glows: sunburst, sun sparks with a sky-blue edge, golden dust, warm light
		return {
			bursts = { sparkles(36, WW_SUN, WW_GOLD, sc), twinkles(16, WW_SKY, WW_GOLD, sc), dustPuff(10, WW_GOLD, sc, false) },
			rings = sunburst(WW_SUN, WW_GOLD, sc, false),
			light = warmLight(1.8),
		}
	end,
}

-- Modern: confetti squares in teal / coral / sunny, an aurora ribbon climbing the tower ----------------------------------
SIGNATURES.signature_lofts_lightup = { tier = "mythic", glyph = MD_TEAL,
	crown = function(sc) -- the top floor lights: confetti squares + teal sparkles + the gem
		return {
			bursts = { sparkles(14, MD_TEAL, MD_SUNNY, sc) },
			rings = { gemGlyph(MD_TEAL, sc, false) },
			confetti = confetti({ MD_TEAL, MD_CORAL, MD_SUNNY }, sc, 14),
		}
	end,
}
SIGNATURES.signature_market_unfold = { tier = "mythic", glyph = MD_CORAL,
	crown = function(sc) -- the roof opens: confetti + sunny sparkles + the gem in coral
		return {
			bursts = { sparkles(12, MD_SUNNY, MD_CORAL, sc) },
			rings = { gemGlyph(MD_CORAL, sc, false) },
			confetti = confetti({ MD_CORAL, MD_SUNNY, MD_TEAL }, sc, 12),
		}
	end,
}
SIGNATURES.signature_tower_rise = { tier = "celestial", glyph = AURORA_TEAL,
	accent = function(sc, opts) -- the aurora ribbon climbs the tower to its crown
		return {
			bursts = { riseColumn(10, AURORA_TEAL, AURORA_GREEN, sc) },
			rings = { ribbon({ AURORA_GREEN, AURORA_TEAL, AURORA_VIOLET }, sc, math.min(height(opts) * 0.6, 12)) },
		}
	end,
	crown = function(sc) -- aurora crown: sunburst, confetti, teal-violet sparkles, a cool light
		return {
			bursts = { sparkles(30, AURORA_TEAL, AURORA_VIOLET, sc), twinkles(14, AURORA_GREEN, AURORA_TEAL, sc) },
			rings = sunburst(AURORA_TEAL, AURORA_VIOLET, sc, false),
			confetti = confetti({ MD_TEAL, MD_CORAL, MD_SUNNY }, sc, 12, false),
			light = { color = COOL_LIGHT, peak = 1.6, range = 12, up = 0.25, hold = 0.2, down = 0.6 },
		}
	end,
}
SIGNATURES.signature_spire_bloom = { tier = "celestial", glyph = MD_PINK,
	accent = function(sc, opts) -- a light ribbon climbs the spire
		return {
			bursts = { riseColumn(8, MD_LEAF, MD_PINK, sc) },
			rings = { ribbon({ MD_LEAF, MD_PINK, MD_SUNNY }, sc, math.min(height(opts) * 0.6, 12)) },
		}
	end,
	crown = function(sc) -- the crown blooms: petals open (pink / leaf), sunburst rays, petal-coloured sparkles
		local rings = sunburst(MD_SUNNY, MD_PINK, sc, false)
		table.insert(rings, 1, ringSpec({ count = 10, r0 = 0.5 * sc, r1 = 2.8 * sc, block = Vector3.new(0.9, 0.25, 0.5) * sc,
			diamond = true, colors = { MD_PINK, MD_LEAF }, color = MD_PINK, dur = 1.5, spin = 0.4, fadeIn = 0.2,
			fadeOut = 0.5, minT = 0.3 }))
		return {
			bursts = { sparkles(34, MD_PINK, MD_LEAF, sc), twinkles(14, MD_SUNNY, MD_PINK, sc) },
			rings = rings,
			light = { color = Color3.fromRGB(255, 214, 230), peak = 1.5, range = 12, up = 0.25, hold = 0.2, down = 0.6 },
		}
	end,
}

-- fallbacks (a signature building whose own effect is missing) -----------------------------------------------------------
SIGNATURES.signature_mythic = { tier = "mythic", glyph = AMBER,
	crown = function(sc)
		return { bursts = { sparkles(18, GOLD_WHITE, AMBER, sc) }, rings = { gemGlyph(AMBER, sc, false) } }
	end,
}
SIGNATURES.signature_celestial = { tier = "celestial", glyph = RARE_GOLD,
	accent = function(sc)
		return { bursts = { riseColumn(10, GOLD_WHITE, AMBER, sc) }, rings = {} }
	end,
	crown = function(sc)
		return {
			bursts = { sparkles(40, GOLD_WHITE, RARE_GOLD, sc), twinkles(16, GOLD_WHITE, AMBER, sc) },
			rings = sunburst(RARE_GOLD, AMBER, sc, false),
			light = warmLight(1.7),
		}
	end,
}

-- Suburban pass: Lantern Hill Estate (estate_lights). Fallback (no mesh pack): warm motes, amber sparks, the gem.
SIGNATURES.signature_estate_lights = { tier = "mythic", glyph = WINDOW_AMBER,
	accent = function(sc) -- windows warm up level by level: a slow column of amber motes
		return { bursts = { riseColumn(10, WINDOW_AMBER, LANTERN, sc) }, rings = {} }
	end,
	crown = function(sc) -- the cupola lantern: a few warm sparks drifting up + the Mythic gem (no light, no flash)
		return {
			bursts = { sparkles(12, LANTERN, WINDOW_AMBER, sc, { speed = NumberRange.new(2, 4), spread = Vector2.new(35, 35),
				accel = Vector3.new(0, 1.2, 0), drag = 2, life = NumberRange.new(0.9, 1.3) }) },
			rings = { gemGlyph(WINDOW_AMBER, sc, false) },
		}
	end,
}

for name, def in SIGNATURES do
	PRIORITY[name] = SIGNATURE_PRIORITY
	PLANS[name] = sigPlan(def)
end

-- Suburban pass: particle / block fallbacks of the new effects (used when the mesh pack is missing or MESH_MODE = off)
local function footprintOf(opts): number
	local f = tonumber(opts.footprint) or tonumber(opts.size)
	if f then
		return math.clamp(f, 1, 40)
	end
	return Fx.defaultFootprint()
end

PLANS.place_settle = function(fc, rarity, sc, opts, reduced)
	if reduced then
		return nil
	end
	local f = footprintOf(opts)
	return { bursts = { burst({ -- a tiny dust skirt hugging the footprint, gone by 0.35 s
		texture = TEX.smoke, n = 6, size = steppedSize(0.8), life = NumberRange.new(0.25, 0.33),
		speed = NumberRange.new(3, 5), spread = Vector2.new(88, 88), drag = 6, accel = Vector3.new(0, 0.5, 0),
		color = ColorSequence.new(DUST_TINT), baseT = 0.35, lightEmission = 0, brightness = 1,
		rot = NumberRange.new(0, 360), box = Vector3.new(f * 0.9, 0.2, f * 0.9),
	}) }, rings = {} }
end

local function placeFirstFallback(fc, rarity, sc, opts, reduced)
	local tier = tonumber(opts._tier) or 1 -- set by play() from opts.rarity or the name's suffix
	if tier >= 4 then
		local rings = rarityRings("uncommon", math.clamp(sc * 1.35, 0.5, 1.5), reduced)
		for _, r in rings do
			r.color = TIER_COLOR[tier] or LEGEND_ORANGE
		end
		if reduced then
			return { bursts = {}, rings = rings }
		end
		return { bursts = { sparkles(14, GOLD_WHITE, AMBER, sc) }, rings = rings }
	end
	if reduced then
		return nil
	end
	return { bursts = { burst({ -- a small star puff
		n = if tier == 3 then 10 else 6, size = steppedSize((if tier == 3 then 0.65 else 0.55) * sc),
		life = NumberRange.new(0.6, 0.85), speed = NumberRange.new(3, 5), spread = Vector2.new(40, 40), drag = 3,
		accel = Vector3.new(0, 1, 0), color = ColorSequence.new(GOLD_WHITE, AMBER), box = Vector3.new(1, 0.4, 1) * sc,
	}) }, rings = {} }
end
for r in TIER do
	PLANS["place_first_" .. r] = placeFirstFallback
end

PLANS.shop_egg_idle = function(fc, rarity, sc, opts, reduced)
	if reduced then
		return nil
	end
	return { bursts = { burst({ -- three slow twinkles over the pedestal
		n = 3, size = steppedSize(0.35 * sc), life = NumberRange.new(1.6, 2.0), speed = NumberRange.new(0.4, 0.8),
		spread = Vector2.new(180, 180), drag = 1, accel = Vector3.new(0, 0.6, 0),
		color = ColorSequence.new(fc.accent, AMBER), lightEmission = 0.5, box = Vector3.new(2, 1, 2) * sc,
	}) }, rings = {} }
end

-- mesh plans (Suburban pass) ---------------------------------------------------------------------------------------------
-- A mesh layer: meshL(template, fields). Sizes are SpecialMesh.Scale (the meshes are authored at 1 unit = 1 stud,
-- rings radius 1, beam radius 1 x height 1). Fields: delay, dur, s0 -> s1 (scale, eased by `ease`: out | stepped |
-- pop | back | linear), static (no growth / motion: the reduced-motion accent), rise (studs up, ease out), drift
-- (Vector3, ease out), gravity, spin (rad/s; spinZ = about the facing axis), yaw, offPos / offRot (in the effect frame),
-- billboard (faces the camera), useAt (orient by the `at` CFrame instead of the camera-facing yaw frame), tint, glow
-- (peak VertexColor multiplier, ramps with the envelope), minT (lowest Transparency), fadeIn (>= 0.15 s), fadeOut, pulse
-- {period, depth} (gentle flicker), essential.
local function meshL(name: string, o)
	o.name = name
	o.delay = o.delay or 0
	o.dur = math.max(o.dur or 0.5, 0.2)
	o.s1 = o.s1 or Vector3.one
	o.s0 = if o.static then o.s1 else (o.s0 or o.s1 * 0.5)
	o.ease = o.ease or "out"
	o.rise = o.rise or 0
	o.gravity = o.gravity or 0
	o.drift = o.drift or Vector3.zero
	o.spin = o.spin or 0
	o.yaw = o.yaw or 0
	o.tint = o.tint or WARM_LIGHT
	o.glow = math.clamp(o.glow or 1, 0.5, 2.5)
	o.minT = math.clamp(o.minT or 0.2, 0.05, 0.95)
	o.fadeIn = math.clamp(o.fadeIn or MIN_RAMP, MIN_RAMP, o.dur - 0.05)
	o.fadeOut = math.max(o.fadeOut or 0.25, 0.05)
	if o.fadeIn + o.fadeOut > o.dur then
		o.fadeOut = math.max(0.05, o.dur - o.fadeIn)
	end
	if o.pulse then
		o.pulse.period = math.max(o.pulse.period or 0.3, 2 * MIN_RAMP) -- every recovery >= 0.15 s
		o.pulse.depth = math.clamp(o.pulse.depth or 0.4, 0, 0.6)
	end
	o.offPos = o.offPos or Vector3.zero
	o.offRot = o.offRot or CFrame.identity
	if o.essential == nil then
		o.essential = true
	end
	return o
end

local function rs(r: number, h: number?): Vector3
	return Vector3.new(r, h or 1, r)
end
local HALO_ROT = CFrame.Angles(math.pi / 2, 0, 0) -- a flat ring turned to face the camera (with billboard)

local function tierOf(r, name: string): number
	if type(r) == "string" then
		local t = TIER[string.lower(r)]
		if t then
			return t
		end
	end
	local suffix = string.match(name, "_(%a+)$")
	return (suffix and TIER[suffix]) or 1
end

local MESH_PLANS = {}

-- place_settle: EVERY placement and move. Tiny: one dust ring hugging the footprint, <= 0.32 s.
MESH_PLANS.place_settle = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil
	end
	local R = footprintOf(opts) * 0.55
	return { meshes = {
		meshL("ring_soft", { s0 = rs(R * 0.72), s1 = rs(R * 1.06), dur = 0.32, tint = DUST_TINT, glow = 1, minT = 0.45,
			fadeIn = MIN_RAMP, fadeOut = 0.17, offPos = Vector3.new(0, 0.06, 0) }),
	} }
end

-- place_first_<rarity>: the first time a building id is placed. `at` = the building's top, opts.height / footprint.
local function firstStars(n: number, size: number, spread: number, rise: number)
	local out = {}
	for i = 1, n do
		local x = (i - (n + 1) / 2) * spread
		table.insert(out, meshL("sparkle_star", {
			billboard = true, spinZ = true, delay = (i - 1) * 0.06, s0 = Vector3.one * 0.05, s1 = Vector3.one * size,
			ease = "pop", dur = 0.7, offPos = Vector3.new(x * 0.5, 0.3, 0), drift = Vector3.new(x * 0.6, 0, 0),
			rise = rise + 0.3 * (i % 2), spin = if i % 2 == 0 then 1.4 else -1.4, glow = 1.6, minT = 0.1,
			fadeOut = 0.25, tint = GOLD_WHITE, essential = i <= 2,
		}))
	end
	return out
end

local function placeFirstMesh(fc, tier, sc, opts, reduced)
	local h = math.clamp(tonumber(opts.height) or 8, 2, 30)
	local R = footprintOf(opts) * 0.55
	local tint = TIER_COLOR[tier] or fc.accent
	if tier <= 3 then
		if reduced then
			return nil
		end
		-- Common / Uncommon: 3 small stars; Rare: 4 bigger stars that fly higher + a few sparks
		local plan = { bursts = {}, meshes = if tier == 3 then firstStars(4, 0.8 * sc, 1.3 * sc, 1.9) else firstStars(3, 0.6 * sc, 1.1 * sc, 1.4) }
		if tier == 3 then
			table.insert(plan.bursts, burst({ n = 8, size = steppedSize(0.45 * sc), life = NumberRange.new(0.6, 0.85),
				speed = NumberRange.new(3, 5), spread = Vector2.new(45, 45), drag = 3, accel = Vector3.new(0, 1, 0),
				color = ColorSequence.new(GOLD_WHITE, AMBER), box = Vector3.new(1, 0.4, 1) * sc, essential = false }))
		end
		return plan
	end
	-- Legendary (and a Mythic / Celestial without a signature): a stepped ring rising off the base + 5 stars spiralling
	-- up to the roof. Reduced: one static soft ring at the base.
	if reduced then
		return { meshes = { meshL("ring_soft", { static = true, s1 = rs(R * 1.05), dur = 1.2, fadeIn = 0.3, fadeOut = 0.5,
			minT = 0.45, glow = 1.2, tint = tint, offPos = Vector3.new(0, -h + 0.08, 0) }) } }
	end
	local meshes = { meshL("ring_stepped", { s0 = rs(R * 0.8, 0.6), s1 = rs(R * 1.15, 1.3), offPos = Vector3.new(0, -h + 0.05, 0),
		rise = 0.8, spin = 0.5, ease = "stepped", dur = 0.85, glow = 1.5, minT = 0.2, fadeOut = 0.35, tint = tint }) }
	for i = 1, 5 do
		local a = i * 2 * math.pi / 5
		table.insert(meshes, meshL("sparkle_star", {
			billboard = true, spinZ = true, delay = 0.06 * i, s0 = Vector3.one * 0.05, s1 = Vector3.one * 0.6 * sc,
			ease = "pop", dur = 0.7, offPos = Vector3.new(math.cos(a) * R * 0.8, -h + h * i / 5, math.sin(a) * R * 0.8),
			rise = h / 5, spin = 1.2, glow = 1.6, minT = 0.1, fadeOut = 0.25, tint = GOLD_WHITE, essential = i <= 3,
		}))
	end
	return { meshes = meshes }
end
for r in TIER do
	MESH_PLANS["place_first_" .. r] = placeFirstMesh
end

-- crack_light: the glow arc around the seam (oriented by the hatch frame: -Z toward the camera), brighter per step
MESH_PLANS.crack_light = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil
	end
	local k = math.clamp(math.floor(tonumber(opts.step) or 1), 1, 3)
	return {
		bursts = { burst({ n = 1 + k, size = steppedSize(0.3 * sc), life = NumberRange.new(0.35, 0.5),
			speed = NumberRange.new(3, 5), spread = Vector2.new(25, 25), drag = 6, accel = Vector3.zero,
			color = ColorSequence.new(GOLD_WHITE, fc.accent), lightEmission = 0.8, brightness = 2,
			box = Vector3.new(0.6, 0.6, 0.6), essential = false }) },
		meshes = { meshL("crack_glow_arc", { useAt = true, s0 = Vector3.new(1.3, 0.8, 1.3), s1 = Vector3.new(1.34, 1.1 + 0.15 * k, 1.34),
			yaw = (k - 2) * 0.45, dur = 0.55, glow = 1.0 + 0.1 * k, minT = 0.12, fadeIn = MIN_RAMP, fadeOut = 0.3, tint = CRACK_AMBER }) }, -- M10: glow <= 1.3 (was up to 2.2)
	}
end

-- hatch_pop: the burst at the shell seam. Tier ladder by SHAPE: a stepped crown ring that grows in steps (bigger and
-- taller per tier), confetti sheets (1 / 1 / 2 / 2 / 3 / 3), Legendary+ adds four stars. Rare+ the warm light (old rule).
local POP_R = { 1.6, 2.0, 2.4, 2.6, 2.8, 2.8 }
local POP_H = { 0.8, 1.0, 1.2, 1.3, 1.4, 1.5 }
local POP_N = { 8, 10, 16, 18, 20, 24 }
MESH_PLANS.hatch_pop = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil -- the reduced accent is rarity_ring's
	end
	local col = TIER_COLOR[tier] or fc.main
	local meshes = { meshL("ring_stepped", { s0 = rs(0.6 * sc, 0.3 * sc), s1 = rs(POP_R[tier] * sc, POP_H[tier] * sc),
		offPos = Vector3.new(0, -0.5 * sc, 0), ease = "stepped", spin = 0.6, dur = 0.55, glow = 1.4, minT = 0.2, fadeOut = 0.25,
		tint = col }) }
	local nConf = if tier >= 5 then 3 elseif tier >= 3 then 2 else 1
	local tints = { fc.accent, fc.main, AMBER }
	for k = 1, nConf do
		table.insert(meshes, meshL("confetti_sheet", { s0 = Vector3.one * 0.4 * sc, s1 = Vector3.one * (2.0 + 0.3 * k) * sc,
			rise = 1.3 * sc, gravity = 4, yaw = k * 1.3, spin = if k % 2 == 0 then -1.1 else 1.1, dur = 0.9, glow = 1.05,
			minT = 0.05, fadeOut = 0.3, tint = tints[k], essential = k == 1 }))
	end
	if tier >= 4 then
		for i = 1, 4 do
			local a = i * math.pi / 2 + 0.4
			table.insert(meshes, meshL("sparkle_star", { billboard = true, spinZ = true, delay = 0.05 * i,
				s0 = Vector3.one * 0.05, s1 = Vector3.one * 0.7 * sc, ease = "pop", dur = 0.75,
				offPos = Vector3.new(math.cos(a) * 1.4, 0.2, math.sin(a) * 0.6) * sc, rise = 1.6 * sc, spin = 1.3,
				glow = 1.7, minT = 0.1, fadeOut = 0.25, tint = GOLD_WHITE, essential = false }))
		end
	end
	local plan = {
		bursts = { burst({ n = POP_N[tier], size = steppedSize(0.55 * sc), life = NumberRange.new(0.6, 0.9),
			speed = NumberRange.new(5 * sc, 8 * sc), spread = Vector2.new(70, 70), drag = 4, accel = Vector3.new(0, -6, 0),
			color = ColorSequence.new(fc.accent, fc.main), box = Vector3.new(1.2, 0.6, 1.2) * sc, essential = false }) },
		meshes = meshes,
	}
	if tier >= 3 then
		plan.light = { color = WARM_LIGHT, peak = 1.6, range = 10, up = 0.2, hold = 0.15, down = 0.5 }
	end
	return plan
end

-- rarity_ring: the rarity layer at the rise. Common: a small soft ring; Uncommon: a wider soft ring; Rare: ONE stepped
-- crown ring rising round the miniature; Legendary: the crown ring; Mythic / Celestial: the biggest crown ring + a
-- ground halo (Celestial: a second counter-spinning ring). M10 (R-H3): no light_beam at any tier (it hid the building).
-- Reduced: Rare+ ONE static soft ring whose size grows by tier; Common / Uncommon nothing.
local RR_R = { 0, 0, 3.0, 3.4, 3.8, 3.8 }
local RR_H = { 0, 0, 1.1, 1.2, 1.4, 1.4 }
local RR_STATIC = { 0, 0, 2.4, 2.9, 3.4, 3.8 }
MESH_PLANS.rarity_ring = function(fc, tier, sc, opts, reduced)
	-- opts.scale is the OLD block-ring scale (HatchSequence passes 1.3 for Rare+); the mesh rings size by tier instead
	sc = math.clamp(tonumber(opts.meshScale) or 1, 0.5, 1.5)
	local col = TIER_COLOR[tier] or fc.accent
	if reduced then
		if tier < 3 then
			return nil
		end
		return { meshes = { meshL("ring_soft", { static = true, s1 = rs(RR_STATIC[tier] * sc), dur = 1.3, fadeIn = 0.3,
			fadeOut = 0.5, minT = 0.4, glow = 1.2, tint = col }) } }
	end
	if tier <= 2 then
		local r = if tier == 2 then 2.6 else 2.0
		return { meshes = { meshL("ring_soft", { s0 = rs(0.8 * sc), s1 = rs(r * sc), dur = if tier == 2 then 0.7 else 0.6,
			glow = if tier == 2 then 1.3 else 1.2, minT = 0.35, fadeOut = 0.3, tint = col }) } }
	end
	local meshes = { meshL("ring_stepped", { s0 = rs(1.2 * sc, 0.5 * sc), s1 = rs(RR_R[tier] * sc, RR_H[tier] * sc),
		offPos = Vector3.new(0, -0.6 * sc, 0), rise = 1.5 * sc, spin = 0.4, ease = "stepped", dur = 1.0, glow = 1.5,
		minT = 0.25, fadeOut = 0.4, tint = col }) }
	if tier >= 5 then
		table.insert(meshes, meshL("ring_soft", { s0 = rs(2.0 * sc), s1 = rs(4.2 * sc), offPos = Vector3.new(0, -1.85 * sc, 0),
			dur = 1.1, glow = 1.3, minT = 0.35, fadeOut = 0.4, tint = col, essential = false }))
		if tier == 6 then
			table.insert(meshes, meshL("ring_stepped", { s0 = rs(0.8 * sc, 0.4 * sc), s1 = rs(2.4 * sc, 1.6 * sc),
				offPos = Vector3.new(0, -0.3 * sc, 0), rise = 2.2 * sc, spin = -0.7, ease = "stepped", dur = 1.1, glow = 1.6,
				minT = 0.25, fadeOut = 0.4, tint = GOLD_WHITE, essential = false }))
		end
	end
	return { meshes = meshes }
end

-- building_land: three dust puffs pop out round the base in steps + a low dust ring (never bright)
MESH_PLANS.building_land = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil
	end
	local k = math.clamp(sc / 0.55, 0.6, 2.4) -- HatchSequence passes 0.55 (the settled miniature) = the cradle size
	local meshes = { meshL("ring_soft", { s0 = rs(0.6 * k), s1 = rs(2.4 * k), offPos = Vector3.new(0, 0.05, 0), dur = 0.45,
		minT = 0.5, glow = 1, fadeOut = 0.25, tint = DUST_TINT }) }
	for i = 1, 3 do
		local a = i * 2 * math.pi / 3 + 0.5
		local dir = Vector3.new(math.cos(a), 0, math.sin(a))
		table.insert(meshes, meshL("dust_puff", { s0 = Vector3.new(0.5, 0.3, 0.5) * k, s1 = Vector3.new(1.3, 0.9, 1.3) * k,
			offPos = dir * 1.1 * k, drift = dir * 0.9 * k, rise = 0.3 * k, ease = "stepped", yaw = a, spin = 0.4, dur = 0.6,
			glow = 0.95, minT = 0.3, fadeOut = 0.3, tint = DUST_TINT, essential = i == 1 }))
	end
	return { meshes = meshes }
end

-- egg_ready_pulse: one soft ring rising round the egg's shoulders (`at` = the egg top)
MESH_PLANS.egg_ready_pulse = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil
	end
	return {
		bursts = { burst({ n = 3, size = steppedSize(0.45 * sc), life = NumberRange.new(0.9, 1.2), speed = NumberRange.new(0.6, 1.2),
			spread = Vector2.new(180, 180), drag = 1, accel = Vector3.new(0, 1.2, 0), color = ColorSequence.new(fc.accent, fc.main),
			lightEmission = 0.5, box = Vector3.new(2.2, 1.2, 2.2) * sc, essential = false }) },
		meshes = { meshL("ring_soft", { s0 = rs(1.1 * sc), s1 = rs(2.1 * sc), offPos = Vector3.new(0, -1.2 * sc, 0), rise = 0.6 * sc,
			dur = 1.0, glow = 1.3, minT = 0.35, fadeIn = 0.3, fadeOut = 0.45, tint = fc.accent }) },
	}
end

-- shop_egg_idle: the pedestal shimmer by top rarity (`at` = pedestal top / egg bottom). One slow soft ring climbing the
-- egg; Legendary+ also a faint still beam. Reduced: one static soft ring that stays (re-armed every 20 s by Fx.idle).
Fx.IDLE_STATIC_DUR = 20
MESH_PLANS.shop_egg_idle = function(fc, tier, sc, opts, reduced)
	local col = TIER_COLOR[tier] or fc.accent
	if reduced then
		return { meshes = { meshL("ring_soft", { static = true, s1 = rs(1.7 * sc), offPos = Vector3.new(0, 0.15, 0),
			dur = Fx.IDLE_STATIC_DUR, fadeIn = 0.6, fadeOut = 0.6, minT = 0.6, glow = 1.1, tint = col }) } }
	end
	local meshes = { meshL("ring_soft", { s0 = rs(1.5 * sc), s1 = rs(1.8 * sc), offPos = Vector3.new(0, 0.1, 0), rise = 2.0 * sc,
		ease = "linear", dur = 2.4, glow = 1.15, minT = 0.55, fadeIn = 0.6, fadeOut = 0.8, tint = col }) }
	if tier >= 4 then
		table.insert(meshes, meshL("light_beam", { static = true, s1 = Vector3.new(1.2, 4.5, 1.2) * sc, dur = 2.4, fadeIn = 0.8,
			fadeOut = 0.8, minT = 0.78, glow = 1.1, tint = col, essential = false }))
	end
	return { meshes = meshes }
end

-- signature_estate_lights (Lantern Hill Estate, Mythic): `accent` = amber window motes drifting up level by level
-- (porch -> attic, one level per 0.7 s); `crown` = a soft lantern halo at the cupola + a few warm sparks. No light, no flash.
MESH_PLANS.signature_estate_lights = function(fc, tier, sc, opts, reduced)
	reduced = reduced or opts.reduced == true
	local stage = if opts.stage == "accent" then "accent" else "crown"
	if reduced then
		if stage == "accent" then
			return nil
		end
		return { meshes = { meshL("ring_soft", { billboard = true, offRot = HALO_ROT, static = true, s1 = rs(1.4 * sc), dur = 1.5,
			fadeIn = 0.3, fadeOut = 0.5, minT = 0.45, glow = 1.2, tint = LANTERN }) } }
	end
	if stage == "accent" then
		if opts.observer then
			return nil
		end
		local h = math.clamp(tonumber(opts.aboveBase) or height(opts), 2, 30) -- focal point above the model's bottom
		-- worker 7's export lights Level1 / Level2 / Level3 at 0.1 / 0.8 / 1.5 s (accent = level1): 0.7 s per level
		local gap = math.clamp(tonumber(opts.levelGap) or 0.7, 0.3, 1)
		local meshes = {}
		for lvl = 1, 3 do
			for side = -1, 1, 2 do
				table.insert(meshes, meshL("sparkle_star", {
					billboard = true, spinZ = true, delay = (lvl - 1) * gap + (side + 1) * 0.06,
					s0 = Vector3.one * 0.05, s1 = Vector3.one * 0.38 * sc, ease = "pop", dur = 0.9,
					offPos = Vector3.new(side * (0.9 + 0.25 * lvl) * sc, -h + h * (0.12 + 0.24 * lvl), 0), rise = 1.1 * sc,
					spin = side * 0.8, glow = 1.4, minT = 0.2, fadeIn = 0.2, fadeOut = 0.35, tint = WINDOW_AMBER,
					essential = side < 0,
				}))
			end
		end
		return { meshes = meshes }
	end
	return {
		bursts = { burst({ n = if opts.observer then 3 else 6, size = steppedSize(0.4 * sc), life = NumberRange.new(1.0, 1.4),
			speed = NumberRange.new(1, 2), spread = Vector2.new(30, 30), drag = 1.5, accel = Vector3.new(0, 1, 0),
			color = ColorSequence.new(LANTERN, WINDOW_AMBER), lightEmission = 0.5, box = Vector3.new(1, 0.6, 1) * sc,
			essential = false }) },
		meshes = { meshL("ring_soft", { billboard = true, offRot = HALO_ROT, s0 = rs(0.5 * sc), s1 = rs(1.7 * sc), dur = 1.4,
			glow = 1.5, minT = 0.3, fadeIn = 0.3, fadeOut = 0.6, tint = LANTERN }) },
	}
end

-- Free-build pass (worker 21): ONE parametric theme signature for the 12 "<theme>_mythic" / "<theme>_celestial" ids
-- (docs/FREEBUILD_PASS.md section 1; Buildings.THEME_SIGNATURES), effect name "signature_<sig>". The art has no Anim parts,
-- so Signature plays the whole-model rise, drives the stage1_lights band sweep itself, and fires two stages here:
--   stage "accent" = the SWEEP: ring(s) travelling up the building band by band (`bands` rise, in step with the lights),
--   stage "crown"  = the themed crown accent at the top (`at` = top of the CollisionBox + 0.3).
-- Geometry arrives in WORLD studs from Signature (opts.aboveBase = crown above the model bottom, opts.footprint =
-- CollisionBox width, both include RenderScale), plus opts.span / opts.bands (the sweep). One focal point at a time: the
-- sweep ring has ended before the crown starts (the generator checks the markers). No camera move, no flash: every layer
-- fades in >= 0.15 s, pulses recover over >= 0.18 s, steam / confetti are never bright. Celestial: a second sweep ring, a
-- taller and longer crown, one warm light, a few twinkles. Observer: crown only, essential layers, no light / particles.
-- Reduced: ONE static soft ring at the crown. Fallback (no mesh pack): the gem / sunburst glyph in the theme colours.
do
	local function rgb(r: number, g: number, b: number): Color3
		return Color3.fromRGB(r, g, b)
	end
	-- pal = 2-3 colours; win = index of the window / lantern glow colour (the sweep); sweep / crown = motif
	local THEME_FX = {
		contemporary = { pal = { rgb(235, 245, 255), rgb(90, 220, 230) }, win = 1, sweep = "bars", crown = "shimmer" },
		cyberpunk = { pal = { rgb(0, 230, 255), rgb(255, 60, 200), rgb(150, 90, 255) }, win = 1, sweep = "scan", crown = "scan" },
		victorian = { pal = { rgb(255, 186, 86), rgb(150, 80, 150) }, win = 1, sweep = "glow", crown = "stars" },
		artdeco = { pal = { rgb(230, 180, 70), rgb(40, 170, 160) }, win = 1, sweep = "setback", crown = "sunburst" },
		medieval = { pal = { rgb(255, 150, 50), rgb(200, 40, 50) }, win = 1, sweep = "glow", crown = "pennants" },
		japanese = { pal = { rgb(255, 160, 200), rgb(230, 70, 50), rgb(240, 190, 80) }, win = 2, sweep = "glow", crown = "petals" },
		industrial = { pal = { rgb(240, 240, 235), rgb(255, 170, 60), rgb(140, 160, 180) }, win = 2, sweep = "glow", crown = "steam" },
	}
	Fx.THEME_FX = THEME_FX
	local WHITE = Color3.new(1, 1, 1)

	-- H = crown above the bottom, R = ring radius (hugs the facade), span / bands = the sweep
	local function themeGeo(opts)
		local H = math.clamp(tonumber(opts.aboveBase) or height(opts), 3, 40)
		local F = math.clamp(tonumber(opts.footprint) or Fx.defaultFootprint(), 2, 20)
		local span = math.clamp(tonumber(opts.span) or 1, 0.3, 2)
		local bands = math.clamp(math.floor(tonumber(opts.bands) or 3), 1, 6)
		return H, F * 0.55, span, bands
	end

	-- the sweep: Mythic 1 ring (contemporary / cyberpunk + an optional trail), Celestial 2 (the second ring is a tier cue)
	local function sweepLayers(d, cel: boolean, H: number, R: number, span: number, bands: number)
		local win = d.pal[d.win]
		local alt = d.pal[if d.win == 1 then 2 else 1]
		local function ring(name: string, o)
			o.offPos = Vector3.new(0, -H + 0.15, 0)
			o.rise = math.max(H - 0.75, 1)
			o.bands = bands
			o.dur = span
			o.fadeIn = MIN_RAMP
			o.fadeOut = math.min(0.3, span * 0.3)
			o.minT = o.minT or 0.25
			return meshL(name, o)
		end
		local main
		if d.sweep == "setback" then -- stepped rings shrinking in steps as they climb past the setbacks
			main = ring("ring_stepped", { s0 = rs(R * 1.1, 0.5), s1 = rs(R * 0.62, 0.5), ease = "stepped", spin = 0.3, glow = 1.5,
				tint = win })
		elseif d.sweep == "scan" then -- a thin scanline ring with a soft boot-up pulse (period 0.36 s: never a strobe)
			main = ring("ring_stepped", { s0 = rs(R * 1.06, 0.22), s1 = rs(R * 1.06, 0.22), ease = "linear", spin = 0.2,
				glow = 1.55, pulse = { period = 0.36, depth = 0.35 }, tint = win })
		else -- bars / glow: a soft flat band hugging the facade, the window light climbing floor by floor
			main = ring("ring_soft", { s0 = rs(R * 1.02), s1 = rs(R * 1.1), ease = "linear", glow = 1.5, minT = 0.2, tint = win })
		end
		local list = { main }
		if cel or d.sweep == "bars" or d.sweep == "scan" then
			-- Celestial: a wider second ring in the second colour (essential); Mythic bars / scan: an optional trail
			table.insert(list, ring("ring_soft", { delay = math.min(0.08, span / bands * 0.4),
				s0 = rs(R * (if cel then 1.2 else 0.95)), s1 = rs(R * (if cel then 1.3 else 1.0)), ease = "linear",
				glow = if cel then 1.4 else 1.3, minT = 0.3, tint = alt, essential = cel }))
		end
		return list
	end

	local ONE = Vector3.one
	local function star(o)
		o.billboard, o.spinZ = true, true
		o.s0 = ONE * 0.05
		o.ease = o.ease or "pop"
		o.minT = o.minT or 0.12
		return meshL("sparkle_star", o)
	end
	-- a tall soft beam above the crown (Celestial grandeur; never in front of the building)
	local function softBeam(col: Color3, k: number, tall: number)
		return meshL("light_beam", { s0 = Vector3.new(0.8, 2, 0.8) * k, s1 = Vector3.new(1.1, tall, 1.1) * k,
			offPos = Vector3.new(0, -0.2, 0), dur = 1.8, glow = 1.3, minT = 0.55, fadeIn = 0.35, fadeOut = 0.6,
			tint = col:Lerp(GOLD_WHITE, 0.4) })
	end

	-- crown motifs: (d, cel, R, k) -> mesh layers; k = size factor (R / 4, x observer scale)
	local CROWN = {}
	CROWN.shimmer = function(d, cel, R, k) -- contemporary: a soft aqua glass halo + three glints along the upper facade
		local m = { meshL("ring_soft", { s0 = rs(R * 0.45), s1 = rs(R * (if cel then 1.5 else 1.25)), offPos = Vector3.new(0, -0.25, 0),
			dur = if cel then 1.3 else 0.95, glow = 1.4, minT = 0.3, fadeIn = 0.2, fadeOut = 0.45, tint = d.pal[2] }) }
		for i = 1, 3 do
			table.insert(m, star({ delay = 0.12 * (i - 1), s1 = ONE * 0.42 * k, dur = 0.75, rise = 0.3 * k, spin = 1.0,
				offPos = Vector3.new((i - 2) * R * 0.45, -0.6 - 0.9 * i * k, -R * 0.55), glow = 1.6, fadeOut = 0.25,
				tint = d.pal[1], essential = i == 1 }))
		end
		if cel then
			table.insert(m, softBeam(d.pal[2], k, 12))
		end
		return m
	end
	CROWN.scan = function(d, cel, R, k) -- cyberpunk: a stepped scan crown (soft pulse) + a magenta halo + violet glints
		local m = {
			meshL("ring_stepped", { s0 = rs(R * 0.45, 0.3), s1 = rs(R * (if cel then 1.05 else 0.9), if cel then 1.2 else 0.9),
				ease = "stepped", spin = 0.8, offPos = Vector3.new(0, -0.3, 0), dur = if cel then 1.4 else 1.0, glow = 1.5,
				minT = 0.25, fadeIn = 0.2, fadeOut = 0.35, pulse = { period = 0.4, depth = 0.3 }, tint = d.pal[1] }),
			meshL("ring_soft", { billboard = true, offRot = HALO_ROT, s0 = rs(0.5 * k), s1 = rs(1.6 * k), dur = 1.0, glow = 1.35,
				minT = 0.35, fadeIn = 0.25, fadeOut = 0.45, tint = d.pal[2] }),
		}
		for side = -1, 1, 2 do
			table.insert(m, star({ delay = 0.1, s1 = ONE * 0.4 * k, dur = 0.8, rise = 1.2 * k, spin = side * 1.2,
				offPos = Vector3.new(side * R * 0.5, 0, 0), glow = 1.6, fadeOut = 0.3, tint = d.pal[3] or d.pal[2], essential = false }))
		end
		if cel then
			table.insert(m, softBeam(d.pal[1], k, 12))
		end
		return m
	end
	CROWN.stars = function(d, cel, R, k) -- victorian: a ring of five small stars round the turret + a plum halo ring
		local dur = if cel then 1.3 else 1.0
		local m = { meshL("ring_soft", { s0 = rs(R * 0.35), s1 = rs(R * 0.85), offPos = Vector3.new(0, -0.5, 0), dur = dur,
			glow = 1.3, minT = 0.35, fadeIn = 0.2, fadeOut = 0.4, tint = d.pal[2] }) }
		for i = 1, 5 do
			local a = i * 2 * math.pi / 5
			table.insert(m, star({ delay = 0.07 * (i - 1), s1 = ONE * 0.4 * k, dur = dur, rise = 0.25 * k, spin = 1.0,
				offPos = Vector3.new(math.cos(a) * R * 0.7, -0.5, math.sin(a) * R * 0.7), glow = 1.6, fadeIn = 0.2, fadeOut = 0.35,
				tint = if i % 2 == 0 then d.pal[2]:Lerp(WHITE, 0.35) else d.pal[1], essential = i <= 3 }))
		end
		if cel then -- the slow star crown: a stepped gold crown rising slowly above the turret
			table.insert(m, meshL("ring_stepped", { s0 = rs(R * 0.35, 0.4), s1 = rs(R * 0.6, 1.1), offPos = Vector3.new(0, 0.1, 0),
				rise = 1.4 * k, spin = 0.35, ease = "out", dur = 1.7, glow = 1.55, minT = 0.2, fadeIn = 0.3, fadeOut = 0.55,
				tint = d.pal[1]:Lerp(GOLD_WHITE, 0.3) }))
		end
		return m
	end
	CROWN.sunburst = function(d, cel, R, k) -- art deco: a radiant fan of light_beam rays in the plane facing the camera
		local n = if cel then 6 else 5
		local spread = math.rad(if cel then 150 else 130)
		local len = (if cel then 3.8 else 2.8) * k
		local dur = if cel then 1.4 else 1.0
		local m = {}
		for i = 1, n do
			local f = (i - 1) / (n - 1) - 0.5 -- -0.5 .. 0.5, centre rays longest and first
			table.insert(m, meshL("light_beam", { offRot = CFrame.Angles(0, 0, f * spread), offPos = Vector3.new(0, -0.1, 0),
				s0 = Vector3.new(0.12 * k, 0.3 * k, 0.12 * k), s1 = Vector3.new(0.24 * k, len * (1 - 0.6 * math.abs(f)), 0.24 * k),
				ease = "stepped", delay = 0.1 * math.abs(f), dur = dur, glow = 1.5, minT = 0.3, fadeIn = 0.2, fadeOut = 0.4,
				tint = if i % 2 == 0 then d.pal[2] else d.pal[1], essential = math.abs(f) <= 0.3 }))
		end
		if cel then
			table.insert(m, meshL("ring_stepped", { s0 = rs(R * 0.4, 0.4), s1 = rs(R * 0.65, 0.9), ease = "stepped", spin = 0.4,
				offPos = Vector3.new(0, -0.6, 0), dur = 1.5, glow = 1.5, minT = 0.25, fadeIn = 0.2, fadeOut = 0.45, tint = d.pal[1] }))
		end
		return m
	end
	CROWN.pennants = function(d, cel, R, k) -- medieval: pennant-coloured confetti sheets + a lantern halo (+ a tall soft beam)
		local m = { meshL("ring_soft", { billboard = true, offRot = HALO_ROT, s0 = rs(0.5 * k), s1 = rs(1.6 * k),
			dur = if cel then 1.5 else 1.1, glow = 1.45, minT = 0.3, fadeIn = 0.25, fadeOut = 0.5, tint = d.pal[1] }) }
		local tints = { d.pal[2], d.pal[1], GOLD_WHITE }
		for i = 1, (if cel then 3 else 2) do
			table.insert(m, meshL("confetti_sheet", { s0 = ONE * 0.4 * k, s1 = ONE * (2.0 + 0.3 * i) * k, rise = 1.4 * k, gravity = 3.2,
				yaw = i * 1.3, spin = if i % 2 == 0 then -1.0 else 1.0, dur = if cel then 1.4 else 1.1, glow = 1.05, minT = 0.05,
				fadeOut = 0.35, tint = tints[i], essential = i == 1 }))
		end
		if cel then
			table.insert(m, softBeam(d.pal[1], k, 13))
		end
		return m
	end
	CROWN.petals = function(d, cel, R, k) -- japanese: slow drifting petal sheets + a gold lantern ring (+ a pagoda crown)
		local dur = if cel then 1.9 else 1.6
		local m = { meshL("ring_soft", { s0 = rs(R * 0.4), s1 = rs(R * 0.95), offPos = Vector3.new(0, -0.4, 0),
			dur = if cel then 1.5 else 1.2, glow = 1.35, minT = 0.35, fadeIn = 0.25, fadeOut = 0.45, tint = d.pal[3] }) }
		local tints = { d.pal[1], d.pal[1]:Lerp(WHITE, 0.35), d.pal[2] }
		for i = 1, (if cel then 3 else 2) do
			local side = if i % 2 == 0 then -1 else 1
			table.insert(m, meshL("confetti_sheet", { s0 = ONE * 0.9 * k, s1 = ONE * (2.2 + 0.3 * i) * k, rise = 0.5 * k,
				gravity = 0.9, drift = Vector3.new(side * 1.1 * k, 0, 0.4 * k), yaw = i * 1.7, spin = side * 0.45, dur = dur,
				glow = 1.0, minT = 0.08, fadeIn = 0.3, fadeOut = 0.6, tint = tints[i], essential = i == 1 }))
		end
		if cel then
			table.insert(m, meshL("ring_stepped", { s0 = rs(R * 0.45, 0.4), s1 = rs(R * 0.7, 1.0), rise = 1.0 * k, spin = 0.3,
				ease = "out", dur = 1.7, glow = 1.45, minT = 0.2, fadeIn = 0.3, fadeOut = 0.5, tint = d.pal[2] }))
		end
		return m
	end
	CROWN.steam = function(d, cel, R, k) -- industrial: soft white steam puffs from the top + a steel ring (+ a crown band)
		local m = { meshL("ring_soft", { s0 = rs(R * 0.45), s1 = rs(R * 0.9), offPos = Vector3.new(0, -0.4, 0), dur = 1.0,
			glow = 1.15, minT = 0.4, fadeIn = 0.2, fadeOut = 0.4, tint = d.pal[3] }) }
		for i = 1, 3 do
			local side = i - 2
			table.insert(m, meshL("dust_puff", { delay = 0.15 * (i - 1), s0 = Vector3.new(0.5, 0.4, 0.5) * k,
				s1 = Vector3.new(1.6, 1.2, 1.6) * k * (if cel then 1.2 else 1), offPos = Vector3.new(side * 0.5 * k, 0, side * 0.2 * k),
				drift = Vector3.new(side * 0.6 * k, 0, 0), rise = (1.6 + 0.4 * i) * k, ease = "out", yaw = i, spin = 0.25,
				dur = if cel then 1.6 else 1.3, glow = 0.95, minT = 0.3, fadeIn = 0.25, fadeOut = 0.6, tint = d.pal[1],
				essential = i == 1 }))
		end
		if cel then -- the glowing crown band
			table.insert(m, meshL("ring_stepped", { s0 = rs(R * 0.72, 0.45), s1 = rs(R * 0.78, 0.55), offPos = Vector3.new(0, -1.0, 0),
				ease = "out", spin = 0.15, dur = 1.8, glow = 1.6, minT = 0.2, fadeIn = 0.35, fadeOut = 0.6, tint = d.pal[2] }))
		end
		return m
	end

	local function themePlan(d, cel: boolean)
		return function(fc, tier, sc, opts, reduced)
			reduced = reduced or opts.reduced == true
			local stage = if opts.stage == "accent" then "accent" else "crown"
			local H, R, span, bands = themeGeo(opts)
			if reduced then
				if stage == "accent" then
					return nil
				end
				-- ONE static soft ring at the crown (Celestial a little wider), no particles, no light, no movement
				return { meshes = { meshL("ring_soft", { static = true, s1 = rs(R * (if cel then 1.15 else 0.95)),
					offPos = Vector3.new(0, -0.3, 0), dur = 0.9, fadeIn = 0.2, fadeOut = 0.4, minT = 0.4, glow = 1.2, tint = d.pal[1] }) } }
			end
			if stage == "accent" then
				if opts.observer then
					return nil -- onlookers: the crown only
				end
				return { meshes = sweepLayers(d, cel, H, R, span, bands) }
			end
			local k = math.clamp(R / 4, 0.6, 1.6) * sc
			local fn = CROWN[d.crown] or CROWN.shimmer
			local meshes = fn(d, cel, R, k)
			if opts.observer then
				local keep = {}
				for _, m in meshes do
					if m.essential then
						table.insert(keep, m)
					end
				end
				return { meshes = keep }
			end
			local plan = { meshes = meshes, bursts = {} }
			if cel then
				table.insert(plan.bursts, twinkles(12, d.pal[1], GOLD_WHITE, k))
				plan.light = { color = d.pal[1]:Lerp(WARM_LIGHT, 0.5), peak = 1.4, range = 12, up = 0.3, hold = 0.4, down = 0.7 }
			end
			return plan
		end
	end

	for theme, d in THEME_FX do
		for _, tierName in { "mythic", "celestial" } do
			local cel = tierName == "celestial"
			local name = "signature_" .. theme .. "_" .. tierName
			PRIORITY[name] = SIGNATURE_PRIORITY
			MESH_PLANS[name] = themePlan(d, cel)
			-- no mesh pack: the rarity glyph (gem / sunburst) in the theme colours + a few sparkles
			PLANS[name] = sigPlan({
				tier = tierName, glyph = d.pal[1],
				accent = function(sc)
					return { bursts = { riseColumn(if cel then 10 else 6, d.pal[d.win], d.pal[1], sc) }, rings = {} }
				end,
				crown = function(sc)
					if cel then
						return {
							bursts = { sparkles(28, d.pal[1], d.pal[2], sc), twinkles(12, d.pal[1], GOLD_WHITE, sc) },
							rings = sunburst(d.pal[1], d.pal[2], sc, false),
							light = { color = d.pal[1]:Lerp(WARM_LIGHT, 0.5), peak = 1.4, range = 12, up = 0.3, hold = 0.3, down = 0.6 },
						}
					end
					return { bursts = { sparkles(16, d.pal[1], d.pal[2], sc) }, rings = { gemGlyph(d.pal[2], sc, false) } }
				end,
			})
		end
	end
end

-- M11 (B21) Fx v2 vocabulary: the Mythic / Celestial effect plans (docs/m11/B21_hatch_fx.md) ------------------------------
-- Meshes: vfx_v2 (studio/ImportVfx2.luau; Part + SpecialMesh with the white whiteCircle texture, so VertexColor tints
-- and, above 1, glows: ruling R-W5). Sprites: vfx_flip_v1 sheets (B15). Every plan takes its frame from `at` (a CFrame:
-- -Z toward the camera, like the hatch frame) or, when opts.follow is given, from follow(t) -> (CFrame, k) every frame
-- (k = uniform scale applied to the layer's positions; nil = the thing is gone and the effect ends). Points are in that
-- frame. Common opts: color (Color3, default the tier colour), scale. Reduced motion: nothing or one static accent.
-- A missing v2 template simply drops that layer (takeMesh). Glow multipliers <= 1.8, every brightening >= 0.15 s.
local AssetMap = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("AssetMap")) -- published copy: uploaded assets
local VFX_FLIP = "rbxasset://HAC/vfx_flip_v1/"
local FLIP4 = Enum.ParticleFlipbookLayout.Grid4x4
local ONESHOT = Enum.ParticleFlipbookMode.OneShot
local STAR_GOLD = Color3.fromRGB(255, 226, 140)
local SKY_WHITE = Color3.fromRGB(214, 236, 255)
for n, p in { trace_outline = 1.2, constellation = 1.2, starburst = 1.1, shock_rings = 1.3, touchdown_ring = 1.3,
	land_heavy = 1.3, star_finial = 1.4, slam_dust = 2, orbit_trails = 2, mote_field = 3, halo_glow = 3 } do
	PRIORITY[n] = p
end

-- one sprite-sheet burst (1024 px, 4x4 unless `flip` says otherwise): no motion of its own, additive by default
local function flipBurst(file: string, o)
	o.texture = AssetMap.resolve(VFX_FLIP .. file)
	o.flip = o.flip or { layout = FLIP4, mode = ONESHOT }
	o.speed = o.speed or NumberRange.new(0)
	o.spread = o.spread or Vector2.zero
	o.accel = o.accel or Vector3.zero
	o.drag = o.drag or 0
	o.box = o.box or Vector3.new(0.1, 0.1, 0.1)
	o.lightEmission = o.lightEmission or 1
	o.brightness = math.min(o.brightness or 1, 1.5) -- B15: never above 1.5 (no bloom blow-out)
	o.rot = o.rot or NumberRange.new(0, 360)
	return burst(o)
end
local function seqT(pairs_: { { number } })
	local kp = {}
	for _, v in pairs_ do
		table.insert(kp, NumberSequenceKeypoint.new(v[1], v[2]))
	end
	return NumberSequence.new(kp)
end

-- opts.face (Vector3, in the points' space: the camera position at the moment that matters) redraws the points in the
-- vertical plane through the space's Y axis that faces the camera, widened to the silhouette a square footprint shows
-- from there (|cos a| + |sin a| of the front width), then (opts.pull = studs in that space) slides each point toward the
-- camera along its own sight line: it projects to the same spot on screen but now sits in front of the building, so the
-- outline is neither edge-on from an orbiting camera nor hidden inside the model
local function faced(pts: { Vector3 }, face: any, pull: number?): { Vector3 }
	if typeof(face) ~= "Vector3" or Vector3.new(face.X, 0, face.Z).Magnitude < 1e-3 then
		return pts
	end
	local dir = Vector3.new(face.X, 0, face.Z).Unit
	local R = CFrame.lookAt(Vector3.zero, dir)
	local wide = (math.abs(dir.Z) + math.abs(dir.X)) * 1.03
	local out = {}
	for i, p in pts do
		local q = R * Vector3.new(p.X * wide, p.Y, 0)
		local ray = face - q
		if pull and pull > 0 and ray.Magnitude > pull * 1.5 then
			q += ray.Unit * pull
		end
		out[i] = q
	end
	return out
end
Fx.faced = faced -- public: a tier module places a point on the same plane (e.g. the roof peak)

-- +Y of a mesh along `dir` (trace_line / trail_ribbon length axis)
local function segRot(dir: Vector3): CFrame
	if dir.Magnitude < 1e-4 then
		return CFrame.identity
	end
	local up = if math.abs(dir.Unit.Y) > 0.99 then Vector3.xAxis else Vector3.yAxis
	return CFrame.lookAt(Vector3.zero, dir, up) * CFrame.Angles(-math.pi / 2, 0, 0)
end
Fx._segRot = segRot

local function colorOf(opts, tier: number, fc): Color3
	return if typeof(opts.color) == "Color3" then opts.color else (TIER_COLOR[tier] or fc.main)
end
-- the frame function every layer follows: opts.follow, else the static `at`
local function frameFn(opts)
	if type(opts.follow) == "function" then
		return opts.follow
	end
	local at = opts._at
	return function()
		return at, 1
	end
end
local function staticAccent(name: string, o)
	o.static = true
	o.dur = o.dur or 1.2
	o.fadeIn = 0.3
	o.fadeOut = 0.5
	return { meshes = { meshL(name, o) } }
end

-- Fx.outline(model, frame, id?) -> the building's front silhouette in `frame` space (studs, the model as it stands now):
-- { left = {Vector3}, right = {Vector3} (front base corner up the side profile to the roof peak), baseL, baseR, eaveL,
-- eaveR, peak, keys = {baseL, baseR, eaveR, peak, eaveL} (perimeter order), w, h, front (z of the front face), exact }.
-- The profile comes from HatchOutlineData (tools/outline_data.py: the building's meshes clipped into 16 height bands),
-- mapped through the model's mesh part (CFrame, Scale, Offset); exact = false when the building has no entry: then a
-- house shape from the model's box (walls to 62 % of the height, a roof to the peak). id defaults to the model's name
-- without "HatchMini_".
local outlineData: any = nil
function Fx.outline(model: Instance, frame: CFrame, id: string?)
	if not (typeof(model) == "Instance" and model:IsA("Model")) then
		return nil
	end
	id = id or string.gsub(model.Name, "^HatchMini_", "")
	if outlineData == nil then
		outlineData = false
		pcall(function()
			outlineData = require(script.Parent:FindFirstChild("HatchOutlineData") :: any)
		end)
	end
	local data = type(outlineData) == "table" and outlineData[id] or nil
	local bb, size = (model :: Model):GetBoundingBox()
	local x0, x1, y0, y1, z = math.huge, -math.huge, math.huge, -math.huge, math.huge
	for _, sx in { -1, 1 } do
		for _, sy in { -1, 1 } do
			for _, sz in { -1, 1 } do
				local p = frame:PointToObjectSpace(bb * (Vector3.new(sx * size.X, sy * size.Y, sz * size.Z) / 2))
				x0, x1, y0, y1, z = math.min(x0, p.X), math.max(x1, p.X), math.min(y0, p.Y), math.max(y1, p.Y), math.min(z, p.Z)
			end
		end
	end
	z -= 0.05 -- just in front of the front face
	local mp, sm = nil, nil
	if data then
		for _, d in model:GetDescendants() do
			local m = d:IsA("BasePart") and d:FindFirstChildOfClass("SpecialMesh")
			-- the part's Mesh attribute (the file name) too: on a published copy MeshId is an uploaded id (PB1)
			if m and (string.find(m.MeshId, id, 1, true) or string.find(tostring(d:GetAttribute("Mesh") or ""), id, 1, true))
				and d:GetAttribute("AddOn") == nil then -- never an M14 add-on (RV3 F12)
				mp, sm = d, m
				break
			end
		end
	end
	local left, right, eaveY
	if data and mp and sm then
		local function map(list)
			local out = {}
			for i = 1, #list - 1, 2 do
				local f = frame:PointToObjectSpace(mp.CFrame * (Vector3.new(list[i], list[i + 1], 0) * sm.Scale + sm.Offset))
				table.insert(out, Vector3.new(f.X, f.Y, z))
			end
			return out
		end
		left, right = map(data.l), map(data.r)
		eaveY = frame:PointToObjectSpace(mp.CFrame * (Vector3.new(0, data.eave, 0) * sm.Scale + sm.Offset)).Y
	else
		local h, cx = y1 - y0, (x0 + x1) / 2
		eaveY = y0 + h * 0.62
		local peak = Vector3.new(cx, y1, z)
		left = { Vector3.new(x0, y0, z), Vector3.new(x0, eaveY, z), peak }
		right = { Vector3.new(x1, y0, z), Vector3.new(x1, eaveY, z), peak }
	end
	if #left < 2 or #right < 2 then
		return nil
	end
	if left[1].X > right[1].X then
		left, right = right, left -- the art may be turned: `left` is the frame's -X side
	end
	local function atY(line, y)
		for i = 2, #line do
			local a, b = line[i - 1], line[i]
			if b.Y >= y - 1e-3 then
				local u = if math.abs(b.Y - a.Y) > 1e-4 then math.clamp((y - a.Y) / (b.Y - a.Y), 0, 1) else 1
				return a:Lerp(b, u)
			end
		end
		return line[#line]
	end
	local peak = left[#left]
	local baseL, baseR = left[1], right[1]
	local eaveL, eaveR = atY(left, eaveY), atY(right, eaveY)
	return {
		left = left, right = right, baseL = baseL, baseR = baseR, eaveL = eaveL, eaveR = eaveR, peak = peak,
		keys = { baseL, baseR, eaveR, peak, eaveL }, w = x1 - x0, h = y1 - y0, front = z, exact = data ~= nil and mp ~= nil,
	}
end

-- trace_outline: opts.lines = { {Vector3...}, ... } polylines (Fx.outline left / right); opts.t = seconds to draw (all
-- lines in step, each at constant speed), hold = seconds shown after, width (studs, 0.4), glint (default true), face /
-- pull (draw in the plane facing that camera position, pulled toward it: see faced; both in the points' space).
-- Glowing trace_line segments grow along each line; a star_dot glint rides each tip.
MESH_PLANS.trace_outline = function(fc, tier, sc, opts, reduced)
	local lines = opts.lines
	if reduced or type(lines) ~= "table" or #lines == 0 then
		return nil -- reduced: the silhouette Highlight already carries the shape
	end
	local col = colorOf(opts, tier, fc)
	local T = math.max(tonumber(opts.t) or 1, 0.2)
	local hold = math.max(tonumber(opts.hold) or 0.6, 0.2)
	local w = (tonumber(opts.width) or 0.4) / 0.15
	local ff = frameFn(opts)
	local meshes = {}
	for li, pts0 in lines do
		local pts = faced(pts0, opts.face, tonumber(opts.pull))
		local total = 0
		for i = 2, #pts do
			total += (pts[i] - pts[i - 1]).Magnitude
		end
		if total > 0.05 then
			local acc = 0
			for i = 2, #pts do
				local a, b = pts[i - 1], pts[i]
				local L = (b - a).Magnitude
				if L > 0.02 then
					local d0 = T * acc / total
					table.insert(meshes, meshL("trace_line", {
						follow = ff, stretch = true, delay = d0, grow = math.max(T * L / total, 0.03), ease = "linear",
						s0 = Vector3.new(w, 0.001, w), s1 = Vector3.new(w, L, w), offPos = a, offRot = segRot(b - a),
						dur = T - d0 + hold, fadeIn = MIN_RAMP, fadeOut = 0.45, glow = 1.8, minT = 0.05, tint = col,
					}))
					acc += L
				end
			end
			if opts.glint ~= false then
				local function tip(t)
					local base, k = ff(t)
					if not base then
						return nil
					end
					local dist, p = math.clamp(t / T, 0, 1) * total, pts[#pts]
					for i = 2, #pts do
						local L = (pts[i] - pts[i - 1]).Magnitude
						if dist <= L then
							p = pts[i - 1] + (pts[i] - pts[i - 1]) * (dist / math.max(L, 1e-4))
							break
						end
						dist -= L
					end
					return base * CFrame.new(p * (k or 1)), 1
				end
				table.insert(meshes, meshL("star_dot", { follow = tip, billboard = true, spinZ = true, spin = if li % 2 == 0 then -2 else 2,
					s0 = Vector3.one * 1.2 * sc, s1 = Vector3.one * 2.4 * sc, ease = "out", dur = T + 0.25, fadeIn = MIN_RAMP,
					fadeOut = 0.25, glow = 1.8, minT = 0.05, tint = GOLD_WHITE, essential = false }))
			end
		end
	end
	return if #meshes > 0 then { meshes = meshes } else nil
end

-- constellation: opts.points = {Vector3} (frame space; Fx.outline keys posed where the building will appear), times =
-- {seconds from now} per star (default 0.25 s apart), lines = {{i, j}} (default: each star to the previous one + the
-- closing line + eave line when 5 points), face (as trace_outline), scatterAt (seconds from now; default last star + 0.4), scatter (seconds, 0.6),
-- size (star scale, 3), lineColor. Stars pop in one by one with a star_twinkle sprite; thin lines draw to each new star;
-- at scatterAt the stars fly outward from the centroid and everything fades.
MESH_PLANS.constellation = function(fc, tier, sc, opts, reduced)
	local pts = opts.points
	if type(pts) == "table" then
		pts = faced(pts, opts.face)
	end
	if type(pts) ~= "table" or #pts == 0 then
		return nil
	end
	local ff = frameFn(opts)
	local col = if typeof(opts.color) == "Color3" then opts.color else STAR_GOLD
	local size = (tonumber(opts.size) or 3) * sc
	if reduced then
		local p = pts[#pts]
		return staticAccent("star_dot", { billboard = true, offPos = p, s1 = Vector3.one * size, glow = 1.3, minT = 0.1,
			tint = col, follow = ff })
	end
	local times = opts.times or {}
	local tOf = function(i)
		return tonumber(times[i]) or (i - 1) * 0.25
	end
	local S = tonumber(opts.scatterAt) or (tOf(#pts) + 0.4)
	local scat = math.max(tonumber(opts.scatter) or 0.6, 0.3)
	local centroid = Vector3.zero
	for _, p in pts do
		centroid += p
	end
	centroid /= #pts
	local meshes, shots = {}, {}
	for i, p in pts do
		local t0 = tOf(i)
		local out = p - centroid
		out = if out.Magnitude > 0.01 then out.Unit else Vector3.yAxis
		local function f(t)
			local base, k = ff(t)
			if not base then
				return nil
			end
			local q = p
			local ts = t + t0 - S
			if ts > 0 then
				q = p + out * (6 * ts - 2 * ts * ts) -- flies out, slowing
			end
			return base * CFrame.new(q * (k or 1)), 1
		end
		table.insert(meshes, meshL("star_dot", { follow = f, billboard = true, spinZ = true, spin = 0.5, delay = t0,
			s0 = Vector3.one * 0.2 * size, s1 = Vector3.one * size, ease = "back", grow = 0.3, dur = S + scat - t0,
			fadeIn = MIN_RAMP, fadeOut = scat, glow = 1.6, minT = 0.05, tint = col }))
		table.insert(shots, { delay = t0, off = p })
	end
	local links = opts.lines
	if type(links) ~= "table" then
		links = {}
		for i = 2, #pts do
			table.insert(links, { i - 1, i })
		end
		if #pts >= 4 then
			table.insert(links, { #pts, 1 })
		end
		if #pts == 5 then
			table.insert(links, { 3, 5 }) -- the eave line (keys order baseL, baseR, eaveR, peak, eaveL)
		end
	end
	local lc = if typeof(opts.lineColor) == "Color3" then opts.lineColor else SKY_WHITE
	for _, l in links do
		local a, b = pts[l[1]], pts[l[2]]
		if a and b and (b - a).Magnitude > 0.05 then
			local d0 = math.max(tOf(l[1]), tOf(l[2]))
			table.insert(meshes, meshL("trace_line", { follow = ff, stretch = true, delay = d0 + 0.05, grow = 0.3, ease = "out",
				s0 = Vector3.new(2.2, 0.001, 2.2), s1 = Vector3.new(2.2, (b - a).Magnitude, 2.2), offPos = a, offRot = segRot(b - a),
				dur = S + 0.3 - d0, fadeIn = MIN_RAMP, fadeOut = 0.3, glow = 1.6, minT = 0.15, tint = lc, essential = false }))
		end
	end
	return {
		meshes = meshes,
		bursts = { flipBurst("star_twinkle_4x4.png", { n = 1, shots = shots, life = NumberRange.new(1.4),
			size = NumberSequence.new(1.6 * size / 2.2), color = ColorSequence.new(col),
			transparency = seqT({ { 0, 0 }, { 0.85, 0 }, { 1, 1 } }), brightness = 1.3, rot = NumberRange.new(-8, 8), zOffset = 0.5 }) },
	}
end

-- shock_rings: opts.n (3) ring_thin rings expanding across the ground, `stagger` s apart (0.12), radius (9), y (-0.3,
-- frame space: the porch), dur (0.8). Plus one shock_puff sprite at the centre (optional layer).
MESH_PLANS.shock_rings = function(fc, tier, sc, opts, reduced)
	local col = colorOf(opts, tier, fc)
	local R = math.clamp(tonumber(opts.radius) or 9, 1, 20)
	local y = tonumber(opts.y) or -0.3
	if reduced then
		return staticAccent("ring_thin", { s1 = rs(R * 0.5), offPos = Vector3.new(0, y, 0), glow = 1.2, minT = 0.3,
			tint = col, follow = frameFn(opts) })
	end
	local n = math.clamp(math.floor(tonumber(opts.n) or 3), 1, 6)
	local stg = math.max(tonumber(opts.stagger) or 0.12, 0)
	local dur = math.max(tonumber(opts.dur) or 0.8, 0.3)
	local meshes = {}
	for i = 1, n do
		table.insert(meshes, meshL("ring_thin", { follow = frameFn(opts), delay = (i - 1) * stg, s0 = rs(0.8),
			s1 = rs(R * (1 - 0.12 * (i - 1))), offPos = Vector3.new(0, y + 0.02 * i, 0), ease = "out", dur = dur,
			fadeIn = MIN_RAMP, fadeOut = dur * 0.6, glow = 1.7 - 0.15 * (i - 1), minT = 0.05, tint = col, essential = i == 1 }))
	end
	return {
		meshes = meshes,
		bursts = { flipBurst("shock_puff_4x4.png", { n = 1, shots = { { delay = 0, off = Vector3.new(0, y + 0.5, 0) } },
			life = NumberRange.new(0.7), size = seqT({ { 0, R * 0.45 }, { 1, R * 0.65 } }), color = ColorSequence.new(col),
			transparency = seqT({ { 0, 0.2 }, { 1, 1 } }), lightEmission = 0.8, zOffset = -0.5, essential = false }) },
	}
end

-- touchdown_ring: one ring_wide spreading across the ground + a thin outer ring, a halo_pulse glow behind the building,
-- and (opts.snow) snow_puff powder at opts.corners ({Vector3}, frame space). opts.radius (6), y (-0.3).
MESH_PLANS.touchdown_ring = function(fc, tier, sc, opts, reduced)
	local col = if typeof(opts.color) == "Color3" then opts.color else Color3.fromRGB(150, 230, 255)
	local R = math.clamp(tonumber(opts.radius) or 6, 1, 16)
	local y = tonumber(opts.y) or -0.3
	if reduced then
		return staticAccent("ring_wide", { s1 = rs(R * 0.7), offPos = Vector3.new(0, y, 0), glow = 1.2, minT = 0.35,
			tint = col, follow = frameFn(opts) })
	end
	local ff = frameFn(opts)
	local meshes = {
		meshL("ring_wide", { follow = ff, s0 = rs(R * 0.3), s1 = rs(R), offPos = Vector3.new(0, y, 0), ease = "out", dur = 1.1,
			fadeIn = MIN_RAMP, fadeOut = 0.6, glow = 1.5, minT = 0.15, tint = col }),
		meshL("ring_thin", { follow = ff, delay = 0.08, s0 = rs(R * 0.6), s1 = rs(R * 1.6), offPos = Vector3.new(0, y + 0.03, 0),
			ease = "out", dur = 0.9, fadeIn = MIN_RAMP, fadeOut = 0.5, glow = 1.5, minT = 0.05, tint = SKY_WHITE, essential = false }),
	}
	local bursts = { flipBurst("halo_pulse_4x4.png", { n = 1, shots = { { delay = 0, off = Vector3.new(0, tonumber(opts.haloY) or 2.5, 0.5) } },
		life = NumberRange.new(1.2), size = NumberSequence.new(tonumber(opts.halo) or 12), color = ColorSequence.new(col),
		transparency = seqT({ { 0, 0.1 }, { 0.6, 0.5 }, { 1, 1 } }), zOffset = -1, essential = false }) } -- ends fully clear: at 0.6 the glow died in one frame (Q3 round 3)
	if opts.snow and type(opts.corners) == "table" then
		local shots = {}
		for _, c in opts.corners do
			table.insert(shots, { delay = 0, off = c })
		end
		table.insert(bursts, flipBurst("snow_puff_4x4.png", { n = 1, shots = shots, life = NumberRange.new(0.9),
			size = seqT({ { 0, 2.5 }, { 1, 3.2 } }), color = ColorSequence.new(Color3.fromRGB(240, 246, 255)),
			transparency = seqT({ { 0, 0.05 }, { 0.6, 0.2 }, { 1, 1 } }), lightEmission = 0, brightness = 1.2, essential = false }))
	end
	return { meshes = meshes, bursts = bursts }
end

-- starburst: burst_spikes billboards popping out + one spark_burst sprite (the pops). opts.size (3), airy (the softer
-- Celestial pop aloft: cooler, slower, bigger and dimmer, plus star twinkles), small (the Mythic false pop), swirl (+ a
-- magic_swirl sprite).
MESH_PLANS.starburst = function(fc, tier, sc, opts, reduced)
	local airy = opts.airy == true
	local col = colorOf(opts, tier, fc)
	local size = (tonumber(opts.size) or 3) * sc * (if opts.small then 0.55 else 1)
	local ff = frameFn(opts)
	if reduced then
		return staticAccent("burst_spikes", { billboard = true, s1 = Vector3.one * size * 0.6, glow = 1.2, minT = 0.35,
			tint = col, follow = ff })
	end
	local dur = if airy then 0.95 else 0.6
	local meshes = {
		meshL("burst_spikes", { follow = ff, billboard = true, spinZ = true, spin = 0.6, s0 = Vector3.one * 0.2 * size,
			s1 = Vector3.one * size, ease = if airy then "out" else "back", dur = dur, fadeIn = MIN_RAMP, fadeOut = dur * 0.55,
			glow = if airy then 1.35 else 1.7, minT = if airy then 0.2 else 0.05, tint = if airy then SKY_WHITE else col }),
		meshL("burst_spikes", { follow = ff, billboard = true, spinZ = true, yaw = 0.26, spin = -0.4, delay = 0.05,
			s0 = Vector3.one * 0.15 * size, s1 = Vector3.one * 0.7 * size, ease = "out", dur = dur, fadeIn = MIN_RAMP,
			fadeOut = dur * 0.5, glow = 1.5, minT = 0.1, tint = if airy then col else GOLD_WHITE, essential = false }),
	}
	local k = size / 3
	local bursts = { flipBurst("spark_burst_4x4.png", { n = if opts.small then 1 else 2, life = NumberRange.new(if airy then 0.8 else 0.6),
		size = seqT({ { 0, 4 * k }, { 1, 5 * k } }), color = ColorSequence.new(GOLD_WHITE, if airy then SKY_WHITE else col),
		transparency = seqT({ { 0, 0 }, { 0.7, 0.15 }, { 1, 1 } }), brightness = if airy then 1 else 1.2, zOffset = 1,
		shots = { { delay = 0, off = Vector3.zero } } }) }
	if opts.swirl then -- the magic_swirl sprite (8x8 loop): the Mythic traces meeting at the roof peak
		table.insert(bursts, flipBurst("magic_swirl_8x8.png", { n = 1, life = NumberRange.new(1.0, 1.2),
			flip = { layout = Enum.ParticleFlipbookLayout.Grid8x8, mode = Enum.ParticleFlipbookMode.Loop, fps = 24, random = true },
			size = seqT({ { 0, 3 * k }, { 1, 4.5 * k } }), color = ColorSequence.new(col),
			transparency = seqT({ { 0, 1 }, { 0.25, 0.1 }, { 0.75, 0.2 }, { 1, 1 } }), rotSpeed = NumberRange.new(-40, 40),
			shots = { { delay = 0, off = Vector3.zero } }, essential = false }))
	end
	if airy then
		local shots = {}
		for i = 1, 6 do
			local a = i * math.pi / 3
			table.insert(shots, { delay = 0.04 * i, off = Vector3.new(math.cos(a), math.sin(a), 0) * size * 0.7 })
		end
		table.insert(bursts, flipBurst("star_twinkle_4x4.png", { n = 1, shots = shots, life = NumberRange.new(1.4),
			size = NumberSequence.new(1.2 * k), color = ColorSequence.new(SKY_WHITE), transparency = seqT({ { 0, 0 }, { 0.85, 0 }, { 1, 1 } }),
			brightness = 1.2, essential = false }))
	end
	return { meshes = meshes, bursts = bursts }
end

-- orbit_trails: a trail_ribbon behind each moving thing. opts.targets = function() -> {CFrame} (frame-free, world), up
-- to 4; dur (1.2), length (1.6 studs), width (0.5), delay (0). The ribbon's point (+Y) trails opposite the motion.
MESH_PLANS.orbit_trails = function(fc, tier, sc, opts, reduced)
	if reduced or type(opts.targets) ~= "function" then
		return nil
	end
	local col = if typeof(opts.color) == "Color3" then opts.color else SKY_WHITE
	local dur = math.max(tonumber(opts.dur) or 1.2, 0.3)
	local L = tonumber(opts.length) or 1.6
	local w = (tonumber(opts.width) or 0.5) / 0.32
	local meshes = {}
	for i = 1, 4 do
		local last, rot = nil, CFrame.identity
		local function f()
			local ok, list = pcall(opts.targets)
			local cf = ok and type(list) == "table" and list[i]
			if typeof(cf) ~= "CFrame" then
				return nil
			end
			local p = cf.Position
			if last and (p - last).Magnitude > 0.01 then
				rot = segRot(last - p) -- +Y back along the motion
			end
			last = p
			return CFrame.new(p) * rot, 1
		end
		local ok, list = pcall(opts.targets)
		if ok and type(list) == "table" and typeof(list[i]) == "CFrame" then
			table.insert(meshes, meshL("trail_ribbon", { follow = f, static = true, s1 = Vector3.new(w, L / 1.08, w), dur = dur,
				delay = tonumber(opts.delay) or 0,
				fadeIn = 0.2, fadeOut = 0.35, glow = 1.5, minT = 0.15, tint = col, essential = i == 1 }))
		end
	end
	return if #meshes > 0 then { meshes = meshes } else nil
end

-- mote_field: a drifting shimmer volume (two counter-turning `motes` meshes). opts.radius (2.5), dur (1.5), rise (0.6).
MESH_PLANS.mote_field = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil
	end
	local col = if typeof(opts.color) == "Color3" then opts.color else GOLD_WHITE
	local R = math.clamp(tonumber(opts.radius) or 2.5, 0.5, 10)
	local dur = math.max(tonumber(opts.dur) or 1.5, 0.4)
	local ff = frameFn(opts)
	local off = if typeof(opts.offset) == "Vector3" then opts.offset else Vector3.zero
	return { meshes = {
		meshL("motes", { follow = ff, s0 = rs(R * 0.8, R * 0.8), s1 = rs(R, R), offPos = off, rise = tonumber(opts.rise) or 0.6,
			spin = 0.5, dur = dur, fadeIn = 0.3, fadeOut = 0.5, glow = 1.6, minT = 0.1, tint = col }),
		meshL("motes", { follow = ff, s0 = rs(R * 0.6, R * 0.7), s1 = rs(R * 0.75, R * 0.9), offPos = off + Vector3.new(0, R * 0.2, 0),
			rise = 0.3, yaw = 1.3, spin = -0.35, dur = dur, fadeIn = 0.3, fadeOut = 0.5, glow = 1.4, minT = 0.15,
			tint = SKY_WHITE, essential = false }),
	} }
end

-- halo_glow: a soft halo_pulse sprite re-emitted every `every` s (1.0) for `dur` s (1.2): the glow under the rising egg.
MESH_PLANS.halo_glow = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil
	end
	local col = if typeof(opts.color) == "Color3" then opts.color else Color3.fromRGB(196, 214, 255)
	local shots = {}
	local every = math.max(tonumber(opts.every) or 1, 1) -- B15: re-emits of one sheet >= 1 s apart
	for t = 0, math.max(tonumber(opts.dur) or 1.2, 0) - 0.01, every do
		table.insert(shots, { delay = t, off = if typeof(opts.offset) == "Vector3" then opts.offset else Vector3.zero })
	end
	return { meshes = {}, bursts = { flipBurst("halo_pulse_4x4.png", { n = 1, shots = shots, life = NumberRange.new(1.2),
		size = NumberSequence.new(tonumber(opts.size) or 3), color = ColorSequence.new(col),
		transparency = seqT({ { 0, 0.25 }, { 1, 0.75 } }), zOffset = -1 }) } }
end

-- star_finial(model, linger): the star above a building's roof. opts.model (followed: its box top + lift), anchor
-- (Instance: when the model goes, the star stays where it was while the anchor exists), dur (10 s), lift (1.6), size
-- (1.6). Slow turn, a star_twinkle every 2.5 s. Ends early (fading at once) if both go, or the local avatar is 60+ studs
-- away. Caller's sound: pass opts.onEnd to stop it (Fx calls it on every end). Reduced: the star, static.
MESH_PLANS.star_finial = function(fc, tier, sc, opts, reduced)
	local model, anchor = opts.model, opts.anchor
	if typeof(model) ~= "Instance" and typeof(anchor) ~= "Instance" then
		return nil
	end
	local lift = tonumber(opts.lift) or 1.6
	local dur = math.clamp(tonumber(opts.dur) or 10, 1, 30)
	local lp = game:GetService("Players").LocalPlayer
	local last: CFrame? = opts._at
	local function f()
		if typeof(model) == "Instance" and model.Parent then
			local bb, size = (model :: any):GetBoundingBox()
			last = CFrame.new(bb.Position + Vector3.new(0, size.Y / 2 + lift, 0))
		elseif not (typeof(anchor) == "Instance" and anchor.Parent) then
			return nil
		end
		local ch = lp and lp.Character
		if last and ch and ch.Parent and (ch:GetPivot().Position - last.Position).Magnitude > 60 then
			return nil
		end
		return last, 1
	end
	local size = (tonumber(opts.size) or 1.6) * sc
	local o = { follow = f, s0 = Vector3.one * 0.2 * size, s1 = Vector3.one * size, ease = "back", grow = 0.5, spin = 0.8,
		dur = dur, fadeIn = 0.4, fadeOut = 1.0, glow = 1.8, minT = 0.05, tint = STAR_GOLD }
	if reduced then
		o.static = true
		return { meshes = { meshL("star_finial", o) } }
	end
	local shots = {}
	for t = 0.3, dur - 1.5, 2.5 do
		table.insert(shots, { delay = t, off = Vector3.zero })
	end
	return {
		meshes = { meshL("star_finial", o),
			meshL("star_dot", { follow = f, billboard = true, spinZ = true, spin = -0.3, s0 = Vector3.one * 0.3 * size,
				s1 = Vector3.one * 1.6 * size, ease = "out", grow = 0.6, dur = dur, fadeIn = 0.5, fadeOut = 1.0, glow = 1.2,
				minT = 0.55, tint = STAR_GOLD, essential = false }) },
		bursts = { flipBurst("star_twinkle_4x4.png", { n = 1, shots = shots, life = NumberRange.new(1.4),
			size = NumberSequence.new(2.2 * size / 1.6), color = ColorSequence.new(STAR_GOLD),
			transparency = seqT({ { 0, 0 }, { 0.85, 0 }, { 1, 1 } }), brightness = 1.2, essential = false }) },
	}
end

-- slam_dust: a low dust ring + one shock_puff dust sprite at the nest (the Mythic slam, the lid knocks with small).
-- opts.radius (2.6), y (0), small.
MESH_PLANS.slam_dust = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil
	end
	local R = (tonumber(opts.radius) or 2.6) * (if opts.small then 0.6 else 1)
	local y = tonumber(opts.y) or 0
	return {
		meshes = { meshL("ring_thin", { follow = frameFn(opts), s0 = rs(R * 0.4), s1 = rs(R), offPos = Vector3.new(0, y + 0.05, 0),
			ease = "out", dur = 0.5, fadeIn = MIN_RAMP, fadeOut = 0.3, glow = 1, minT = 0.35, tint = DUST_TINT, essential = false }) },
		bursts = { flipBurst("shock_puff_4x4.png", { n = 1, shots = { { delay = 0, off = Vector3.new(0, y + R * 0.25, 0) } },
			life = NumberRange.new(0.7), size = seqT({ { 0, R * 1.6 }, { 1, R * 2.3 } }), color = ColorSequence.new(Color3.fromRGB(214, 202, 182)),
			transparency = seqT({ { 0, 0.15 }, { 1, 1 } }), lightEmission = 0, zOffset = -0.5 }) },
	}
end

-- land_heavy: the Mythic landing: a dust ring_wide, a rarity-coloured thin ring, a shock_puff and (opts.snow) snow_puff at
-- opts.corners. opts.radius (4), y (-0.3).
MESH_PLANS.land_heavy = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil
	end
	local col = colorOf(opts, tier, fc)
	local R = math.clamp(tonumber(opts.radius) or 4, 1, 12)
	local y = tonumber(opts.y) or -0.3
	local ff = frameFn(opts)
	local bursts = { flipBurst("shock_puff_4x4.png", { n = 1, shots = { { delay = 0, off = Vector3.new(0, y + 0.8, 0) } },
		life = NumberRange.new(0.7), size = seqT({ { 0, R * 1.3 }, { 1, R * 1.8 } }), color = ColorSequence.new(DUST_TINT, col),
		transparency = seqT({ { 0, 0.15 }, { 1, 1 } }), lightEmission = 0.3, zOffset = -0.5 }) }
	if opts.snow and type(opts.corners) == "table" then
		local shots = {}
		for _, c in opts.corners do
			table.insert(shots, { delay = 0, off = c })
		end
		table.insert(bursts, flipBurst("snow_puff_4x4.png", { n = 1, shots = shots, life = NumberRange.new(0.9),
			size = seqT({ { 0, 2.5 }, { 1, 3.2 } }), color = ColorSequence.new(Color3.fromRGB(240, 246, 255)),
			transparency = seqT({ { 0, 0.05 }, { 0.6, 0.2 }, { 1, 1 } }), lightEmission = 0, brightness = 1.2, essential = false }))
	end
	return {
		meshes = {
			meshL("ring_wide", { follow = ff, s0 = rs(R * 0.4), s1 = rs(R), offPos = Vector3.new(0, y, 0), ease = "out", dur = 0.7,
				fadeIn = MIN_RAMP, fadeOut = 0.4, glow = 1, minT = 0.4, tint = DUST_TINT }),
			meshL("ring_thin", { follow = ff, s0 = rs(R * 0.6), s1 = rs(R * 1.9), offPos = Vector3.new(0, y + 0.03, 0), ease = "out",
				dur = 0.8, fadeIn = MIN_RAMP, fadeOut = 0.45, glow = 1.6, minT = 0.05, tint = col, essential = false }),
		},
		bursts = bursts,
	}
end

-- B22 Mythic block begin ---------------------------------------------------------------------------------------------------
-- Plans only the Mythic "false start" uses (HatchTierMythic.luau). Same rules as the vocabulary above; always pass
-- opts.color (the game's rarity colour: TIER_COLOR is Fx's own pink). Reduced: nothing.
do
	local EARTH = Color3.fromRGB(150, 118, 84) -- dust that still reads on white snow
	local SNOW_SHADE = Color3.fromRGB(170, 188, 218) -- powder in shade: white on white disappears
	local EMBER = Color3.fromRGB(255, 196, 110) -- the window wave's warm gold (R11-22)
	for n, p in { hang_sparks = 1.2, mythic_flash = 1.1, mythic_dust = 2, mythic_swirl = 3, window_embers = 3 } do
		PRIORITY[n] = p
	end

	-- hang_sparks: the false pop's sparks: opts.n (6) star_dot glints shoot out from `at` (0.12 s) to about opts.radius
	-- (2.4) in an upward cone and hang there, drifting up; at opts.drop (seconds from now: the slam) they fall and fade
	-- over 0.3 s. Plus a dense ring of particle sparks that stop dead (high drag) and are gone by the drop. opts.dim: no
	-- white-hot sparks (bright ground).
	MESH_PLANS.hang_sparks = function(fc, tier, sc, opts, reduced)
		if reduced then
			return nil
		end
		local col = colorOf(opts, tier, fc)
		local n = math.clamp(math.floor(tonumber(opts.n) or 6), 1, 8)
		local R = tonumber(opts.radius) or 2.4
		local drop = math.max(tonumber(opts.drop) or 0.225, MIN_RAMP)
		local ff = frameFn(opts)
		local meshes = {}
		for i = 1, n do
			local a = (i - 0.5) / n * 2 * math.pi
			local dir = Vector3.new(math.cos(a), 0.7 + 0.25 * (i % 3), math.sin(a)).Unit
			local r = R * (0.75 + 0.25 * ((i * 5) % 4) / 3)
			local function f(t)
				local base = ff(t)
				if not base then
					return nil
				end
				local u = math.clamp(t / 0.12, 0, 1)
				local p = dir * r * (1 - (1 - u) ^ 3) + Vector3.new(0, 0.3 * math.min(t, drop), 0)
				if t > drop then
					p -= Vector3.new(0, 16 * (t - drop) ^ 2, 0)
				end
				return base * CFrame.new(p), 1
			end
			table.insert(meshes, meshL("star_dot", { follow = f, billboard = true, spinZ = true, spin = if i % 2 == 0 then -3 else 3,
				s0 = Vector3.one * 0.5 * sc, s1 = Vector3.one * 1.6 * sc, ease = "out", grow = 0.12, dur = drop + 0.3,
				fadeIn = MIN_RAMP, fadeOut = 0.3, glow = if opts.dim then 1.3 else 1.8, minT = 0.05,
				tint = if i % 2 == 0 and not opts.dim then GOLD_WHITE else col, essential = i <= 3 }))
		end
		return { meshes = meshes, bursts = { burst({ n = 24, size = steppedSize(0.35 * sc), life = NumberRange.new(drop * 0.8, drop),
			speed = NumberRange.new(10, 16), spread = Vector2.new(75, 75), drag = 12, accel = Vector3.new(0, 0.5, 0),
			color = ColorSequence.new(if opts.dim then col else GOLD_WHITE, col), lightEmission = if opts.dim then 0.3 else 0.7,
			brightness = if opts.dim then 1 else 1.5, box = Vector3.new(0.8, 0.4, 0.8), essential = false }) } }
	end

	-- mythic_flash: the real pop's light (one PointLight, opts.up 0.35 s: at night it is most of the pop's brightening, which
	-- must not reach +10 % of mean luminance within 0.15 s) and a wide spray of sparks that arc out over the plot.
	-- opts.n (40), range (18), peak (2), dim (sparks in the rarity colour, not white-hot: bright ground).
	MESH_PLANS.mythic_flash = function(fc, tier, sc, opts, reduced)
		if reduced then
			return nil
		end
		local col = colorOf(opts, tier, fc)
		return {
			bursts = { burst({ n = math.clamp(tonumber(opts.n) or 40, 1, 80), size = steppedSize(0.5 * sc), life = NumberRange.new(0.9, 1.4),
				speed = NumberRange.new(14, 24), spread = Vector2.new(70, 70), drag = 3, accel = Vector3.new(0, -7, 0),
				color = ColorSequence.new(if opts.dim then col else GOLD_WHITE, col), lightEmission = if opts.dim then 0.3 else 0.7,
				brightness = if opts.dim then 1 else 1.5, box = Vector3.new(1, 1, 1) }) },
			light = { color = col:Lerp(GOLD_WHITE, 0.5), peak = math.clamp(tonumber(opts.peak) or 2, 0, 2.5),
				range = math.clamp(tonumber(opts.range) or 18, 4, 24), up = math.max(tonumber(opts.up) or 0.35, MIN_RAMP), hold = 0.1, down = 0.7 },
		}
	end

	-- mythic_dust: dust kicked up round the nest rim that reads on snow: an earth-brown shock_puff in the middle and puffs
	-- at opts.n (6) points of a circle of opts.radius (2.2) (shaded snow powder when opts.snow), and opts.chips (0) dark
	-- clods thrown out low. opts.life (0.45), y (0).
	MESH_PLANS.mythic_dust = function(fc, tier, sc, opts, reduced)
		if reduced then
			return nil
		end
		local R = tonumber(opts.radius) or 2.2
		local y = tonumber(opts.y) or 0
		local life = math.max(tonumber(opts.life) or 0.45, 0.3)
		local n = math.clamp(math.floor(tonumber(opts.n) or 6), 1, 12)
		local shots = {}
		for i = 1, n do
			local a = (i - 0.5) / n * 2 * math.pi
			table.insert(shots, { delay = 0, off = Vector3.new(math.cos(a) * R, y + 0.35, math.sin(a) * R) })
		end
		local bursts = {
			flipBurst("shock_puff_4x4.png", { n = 1, shots = { { delay = 0, off = Vector3.new(0, y + R * 0.3, 0) } }, life = NumberRange.new(life),
				size = seqT({ { 0, R * 1.4 }, { 1, R * 2.3 } }), color = ColorSequence.new(EARTH), transparency = seqT({ { 0, 0.15 }, { 1, 1 } }),
				lightEmission = 0, zOffset = -0.5 }),
			flipBurst(if opts.snow then "snow_puff_4x4.png" else "shock_puff_4x4.png", { n = 1, shots = shots, life = NumberRange.new(life),
				size = seqT({ { 0, R * 0.6 }, { 1, R * 1.1 } }), color = ColorSequence.new(if opts.snow then SNOW_SHADE else EARTH),
				transparency = seqT({ { 0, 0.05 }, { 0.6, 0.2 }, { 1, 1 } }), lightEmission = 0, essential = false }),
		}
		local chips = math.floor(tonumber(opts.chips) or 0)
		if chips > 0 then
			table.insert(bursts, burst({ n = chips, size = steppedSize(0.35 * sc), life = NumberRange.new(life, life * 1.4),
				speed = NumberRange.new(6, 10), spread = Vector2.new(80, 80), drag = 2, accel = Vector3.new(0, -24, 0),
				color = ColorSequence.new(EARTH), lightEmission = 0, brightness = 1, box = Vector3.new(R, 0.3, R), essential = false }))
		end
		return { bursts = bursts }
	end

	-- mythic_swirl: the magic_swirl sheet round the egg during the build-up, emitted at opts.times (seconds from now, {0}),
	-- opts.life (0.8: gone before the silent beat), size (3).
	MESH_PLANS.mythic_swirl = function(fc, tier, sc, opts, reduced)
		if reduced then
			return nil
		end
		local shots = {}
		for _, d in (if type(opts.times) == "table" then opts.times else { 0 }) do
			table.insert(shots, { delay = tonumber(d) or 0, off = Vector3.zero })
		end
		local s, life = (tonumber(opts.size) or 3) * sc, math.max(tonumber(opts.life) or 0.8, 0.4)
		return { bursts = { flipBurst("magic_swirl_8x8.png", { n = 1, shots = shots, life = NumberRange.new(life * 0.9, life),
			flip = { layout = Enum.ParticleFlipbookLayout.Grid8x8, mode = Enum.ParticleFlipbookMode.Loop, fps = 24, random = true },
			size = seqT({ { 0, s }, { 1, s * 1.5 } }), color = ColorSequence.new(colorOf(opts, tier, fc)),
			transparency = seqT({ { 0, 1 }, { 0.25, 0.1 }, { 0.75, 0.2 }, { 1, 1 } }), rotSpeed = NumberRange.new(-40, 40) }) } }
	end

	-- window_embers: an ember_rise glint rising from each of opts.points ({Vector3}, frame space) at opts.times ({seconds
	-- from now}), two each: the window wave, made visible by day too (near-normal blend: additive washes out on snow). opts.size (4).
	MESH_PLANS.window_embers = function(fc, tier, sc, opts, reduced)
		local pts = opts.points
		if reduced or type(pts) ~= "table" or #pts == 0 then
			return nil
		end
		local shots = {}
		for i, p in pts do
			table.insert(shots, { delay = tonumber(opts.times and opts.times[i]) or 0, off = p, n = 2 })
		end
		local s = (tonumber(opts.size) or 4) * sc
		return { bursts = { flipBurst("ember_rise_4x4.png", { n = 1, shots = shots, life = NumberRange.new(1.4, 1.8),
			speed = NumberRange.new(1.5, 2.5), accel = Vector3.new(0, 0.6, 0), drag = 1, size = NumberSequence.new(s),
			color = ColorSequence.new(if typeof(opts.color) == "Color3" then opts.color else EMBER),
			transparency = seqT({ { 0, 1 }, { 0.15, 0.1 }, { 0.8, 0.25 }, { 1, 1 } }), lightEmission = 0.1, brightness = 1.3 }) } }
	end
end
-- B22 Mythic block end -----------------------------------------------------------------------------------------------------

-- M13P3 B61 Void block begin --------------------------------------------------------------------------------------------
-- Plans only the Void Legendary "Star-stitch" reveal uses (HatchTierVoid.luau). Same rules as the vocabulary above (no
-- beam, every brightening >= 0.15 s, lights scaled by brightGround in start()). Reduced: nothing (the reveal itself is
-- the short version then). Colours: opts.color = the Void accent, opts.gold = the edge / star colour; opts.dim = bright
-- ground (day on snow): deeper, saturated colours and no additive glow (additive light washes out on pale snow, the
-- Fx.brightGround reasoning used the other way: darker, not brighter).
do
	local VOID_LILAC = Color3.fromRGB(176, 150, 255)
	local VOID_GOLD = Color3.fromRGB(255, 196, 64)
	for n, p in { void_charge = 1.2, void_pop = 1, void_stitch = 1.2, void_ring = 1.1, void_rise = 1.1, void_rim = 1,
		void_window = 1.3 } do
		PRIORITY[n] = p
	end
	local function cols(opts)
		local c = if typeof(opts.color) == "Color3" then opts.color else VOID_LILAC
		local g = if typeof(opts.gold) == "Color3" then opts.gold else VOID_GOLD
		return c, g, opts.dim == true
	end

	-- void_charge: the build-up from `at` (the egg seam; frame -Z to the camera) over opts.dur (1.2 s): opts.n (6) star
	-- motes drawn inward on a tightening spiral (indigo / violet / gold, staggered), ONE ground ring that contracts onto
	-- the nest (the mirror of the final ring; opts.radius 7, y opts.y below the seam), violet sparks leaking from the
	-- seam in growing shots, and one violet light rising over the whole build-up (slow: no brightening faster than 0.9 s).
	MESH_PLANS.void_charge = function(fc, tier, sc, opts, reduced)
		if reduced then
			return nil
		end
		local col, gold, dim = cols(opts)
		local D = math.max(tonumber(opts.dur) or 1.2, 0.5)
		local R = math.clamp(tonumber(opts.radius) or 7, 2, 12)
		local y = tonumber(opts.y) or -1.9
		local ff = frameFn(opts)
		local motes = {}
		local n = math.clamp(math.floor(tonumber(opts.n) or 6), 1, 8)
		local tint = { col, gold, col:Lerp(Color3.fromRGB(110, 60, 220), 0.5) }
		for i = 1, n do
			local delay = (i - 1) * D * 0.08
			local dur = D - delay
			local a0 = i * 2 * math.pi / n
			local r0 = R * (0.55 + 0.1 * (i % 3))
			local function f(t)
				local base = ff(t)
				if not base then
					return nil
				end
				local u = math.clamp(t / dur, 0, 1)
				local r = r0 * (1 - u) ^ 1.3 + 0.25
				local a = a0 + 2.6 * math.pi * u ^ 1.4 -- tightening and speeding up
				return base * CFrame.new(math.cos(a) * r, y + 0.4 + (-y - 0.4) * u ^ 1.5 + 0.6 * math.sin(math.pi * u), math.sin(a) * r), 1
			end
			table.insert(motes, meshL("star_dot", { follow = f, billboard = true, spinZ = true, spin = 3, delay = delay,
				s0 = Vector3.one * 0.7 * sc, s1 = Vector3.one * 1.5 * sc, ease = "linear", dur = dur, fadeIn = math.min(0.3, dur * 0.4),
				fadeOut = 0.12, glow = if dim then 1.1 else 1.6, minT = 0.05, tint = tint[(i - 1) % #tint + 1], essential = i <= 3 }))
		end
		table.insert(motes, meshL("ring_wide", { follow = ff, s0 = rs(R), s1 = rs(1.6), offPos = Vector3.new(0, y + 0.05, 0),
			ease = "linear", dur = D, fadeIn = D * 0.7, fadeOut = 0.12, glow = if dim then 1 else 1.5,
			minT = if dim then 0.15 else 0.3, tint = col }))
		local shots = {}
		for k, v in { { 0.25, 2 }, { 0.5, 3 }, { 0.7, 4 }, { 0.85, 5 }, { 0.95, 6 } } do
			shots[k] = { delay = D * v[1], off = Vector3.zero, n = v[2] }
		end
		return {
			meshes = motes,
			bursts = { burst({ n = 1, shots = shots, size = steppedSize(0.35 * sc), life = NumberRange.new(0.3, 0.45),
				speed = NumberRange.new(3, 5), spread = Vector2.new(20, 180), drag = 4, accel = Vector3.new(0, 1.5, 0),
				color = ColorSequence.new(col, Color3.fromRGB(150, 70, 255)), lightEmission = if dim then 0 else 0.6,
				brightness = if dim then 1 else 1.4, box = Vector3.new(1.6, 0.2, 1.6), essential = false }) },
			light = { color = Color3.fromRGB(150, 90, 255), peak = math.clamp(tonumber(opts.peak) or 1.2, 0, 2), range = 10,
				up = D * 0.9, hold = 0.05, down = 0.2 },
		}
	end

	-- void_pop: a short indigo-and-gold star burst at `at` (the aloft seam): two spike stars (0.15 s in, the Fx minimum
	-- ramp, then out in 0.07 s) and gold sparks thrown out that are gone within about 0.3 s. opts.size (3).
	MESH_PLANS.void_pop = function(fc, tier, sc, opts, reduced)
		if reduced then
			return nil
		end
		local col, gold, dim = cols(opts)
		local s = (tonumber(opts.size) or 3) * sc
		local ff = frameFn(opts)
		return {
			meshes = {
				meshL("burst_spikes", { follow = ff, billboard = true, spinZ = true, spin = 1.2, s0 = Vector3.one * 0.3 * s,
					s1 = Vector3.one * s, ease = "back", dur = 0.22, fadeIn = MIN_RAMP, fadeOut = 0.07, glow = if dim then 1.2 else 1.6,
					minT = 0.05, tint = col }),
				meshL("burst_spikes", { follow = ff, billboard = true, spinZ = true, yaw = 0.3, spin = -1, s0 = Vector3.one * 0.2 * s,
					s1 = Vector3.one * 0.6 * s, ease = "out", dur = 0.22, fadeIn = MIN_RAMP, fadeOut = 0.07, glow = 1.4, minT = 0.1,
					tint = gold, essential = false }),
			},
			bursts = { burst({ n = 18, size = steppedSize(0.4 * sc), life = NumberRange.new(0.2, 0.3), speed = NumberRange.new(10, 14),
				spread = Vector2.new(80, 80), drag = 6, accel = Vector3.zero, color = ColorSequence.new(gold, col),
				lightEmission = if dim then 0 else 0.5, brightness = if dim then 1 else 1.4, box = Vector3.new(0.6, 0.6, 0.6) }) },
		}
	end

	-- void_stitch: a piece joining the building at `at` (the seam where it joins, horizontal): a ring of small gold diamond
	-- stars runs once round the seam (opts.radius, 0.3 s, with an overshoot out and back) and one star_dot pops in the
	-- Void colour on its top (opts.top: offset above `at`). opts.big (the signature): a larger gold twinkle, 12 stars.
	MESH_PLANS.void_stitch = function(fc, tier, sc, opts, reduced)
		if reduced then
			return nil
		end
		local col, gold, dim = cols(opts)
		local big = opts.big == true
		local R = math.clamp(tonumber(opts.radius) or 2.5, 0.8, 3.8)
		local ff = frameFn(opts)
		local top = if typeof(opts.top) == "Vector3" then opts.top else Vector3.new(0, 1, 0)
		local plan = {
			rings = { ringSpec({ count = if big then 12 else 8, r0 = R * 0.75, r1 = R * 1.08, block = Vector3.new(0.42, 0.24, 0.42) * sc,
				diamond = true, color = gold, dur = 0.32, spin = if big then 5 else 4, fadeIn = MIN_RAMP, fadeOut = 0.15,
				minT = if dim then 0.05 else 0.25 }) },
			meshes = { meshL("star_dot", { follow = ff, billboard = true, spinZ = true, spin = 2, offPos = top,
				s0 = Vector3.one * 0.3, s1 = Vector3.one * (if big then 3.4 else 1.8) * sc, ease = "back", grow = 0.22,
				dur = if big then 0.7 else 0.45, fadeIn = MIN_RAMP, fadeOut = 0.25, glow = if dim then 1.15 else 1.7, minT = 0.05,
				tint = if big then gold else col }) },
			bursts = {},
		}
		if big then
			table.insert(plan.bursts, flipBurst("star_twinkle_4x4.png", { n = 1, shots = { { delay = 0, off = top } },
				life = NumberRange.new(0.8), size = NumberSequence.new(4 * sc), color = ColorSequence.new(gold),
				transparency = seqT({ { 0, 0 }, { 0.8, 0 }, { 1, 1 } }), brightness = if dim then 1 else 1.3,
				lightEmission = if dim then 0.2 else 1, essential = false }))
		end
		return plan
	end

	-- void_ring: ONE ground ring spreading from `at` (y opts.y, -0.3), opts.radius (10): ring_wide in the Void colour
	-- with a thin gold edge just outside it.
	MESH_PLANS.void_ring = function(fc, tier, sc, opts, reduced)
		if reduced then
			return nil
		end
		local col, gold, dim = cols(opts)
		local R = math.clamp(tonumber(opts.radius) or 10, 1, 16)
		local y = tonumber(opts.y) or -0.3
		local ff = frameFn(opts)
		return { meshes = {
			meshL("ring_wide", { follow = ff, s0 = rs(R * 0.25), s1 = rs(R), offPos = Vector3.new(0, y, 0), ease = "out", dur = 1.0,
				fadeIn = MIN_RAMP, fadeOut = 0.55, glow = if dim then 1 else 1.5, minT = if dim then 0.05 else 0.12, tint = col }),
			meshL("ring_thin", { follow = ff, s0 = rs(R * 0.27), s1 = rs(R * 1.08), offPos = Vector3.new(0, y + 0.03, 0), ease = "out",
				dur = 1.0, fadeIn = MIN_RAMP, fadeOut = 0.55, glow = if dim then 1.1 else 1.5, minT = 0.05, tint = gold, essential = false }),
		} }
	end

	-- void_rise: the sparkle rising off the last piece: a turning gold star_dot that climbs opts.rise (4) studs over
	-- opts.dur (1.2 s) and a thin trail of Void-coloured twinkles behind it (no beam: R-H3)
	MESH_PLANS.void_rise = function(fc, tier, sc, opts, reduced)
		if reduced then
			return nil
		end
		local col, gold, dim = cols(opts)
		local dur = math.max(tonumber(opts.dur) or 1.2, 0.4)
		local rise = tonumber(opts.rise) or 4
		local shots = {}
		for i = 0, 5 do
			table.insert(shots, { delay = i * dur / 7, off = Vector3.new(0, rise * (1 - (1 - i / 7) ^ 2), 0), n = 2 })
		end
		return {
			meshes = { meshL("star_dot", { follow = frameFn(opts), billboard = true, spinZ = true, spin = 3, s0 = Vector3.one * 0.6 * sc,
				s1 = Vector3.one * 2 * sc, ease = "back", grow = 0.3, rise = rise, dur = dur, fadeIn = MIN_RAMP, fadeOut = 0.35,
				glow = if dim then 1.2 else 1.7, minT = 0.05, tint = gold }) },
			bursts = { burst({ n = 2, shots = shots, size = steppedSize(0.4 * sc), life = NumberRange.new(0.5, 0.7),
				speed = NumberRange.new(0.5, 1.5), spread = Vector2.new(180, 180), drag = 2, accel = Vector3.new(0, -1, 0),
				color = ColorSequence.new(col, gold), lightEmission = if dim then 0 else 0.6, brightness = if dim then 1 else 1.5,
				box = Vector3.new(0.4, 0.4, 0.4), essential = false }) },
		}
	end

	-- void_rim: ONE lilac PointLight behind / above the assembling building (Legendary's rim light in the Void colour).
	-- void_window: ONE soft warm PointLight inside the building when its windows light. opts { range, peak, up, hold, down }
	local function oneLight(color: Color3, opts, peak0: number, range0: number)
		return { bursts = {}, rings = {}, light = {
			color = if typeof(opts.color) == "Color3" then opts.color else color, peak = math.clamp(tonumber(opts.peak) or peak0, 0, 2),
			range = math.clamp(tonumber(opts.range) or range0, 4, 20), up = tonumber(opts.up) or 0.45, hold = tonumber(opts.hold) or 1,
			down = tonumber(opts.down) or 0.5,
		} }
	end
	PLANS.void_rim = function(fc, rarity, sc, opts, reduced)
		return if reduced then nil else oneLight(VOID_LILAC, opts, 1.4, 12)
	end
	PLANS.void_window = function(fc, rarity, sc, opts, reduced)
		return if reduced then nil else oneLight(WARM_LIGHT, opts, 0.9, 9)
	end
end
-- M13P3 B61 Void block end ----------------------------------------------------------------------------------------------

-- budget ----------------------------------------------------------------------------------------------------------------
local function measure(plan)
	local e, p, b = #plan.bursts, 0, 0
	local l = if plan.light then 1 else 0
	for _, bu in plan.bursts do
		p += bu.n
	end
	for _, r in plan.rings do
		b += r.count
	end
	if plan.confetti then
		b += plan.confetti.count
	end
	return e, p, l, b, #(plan.meshes or {})
end

local function fits(plan, now: number): boolean
	local e, p, l, b, m = measure(plan)
	local ue, up, ul, ub = usage(now)
	return ue + e <= MAX_EMITTERS and up + p <= MAX_PARTICLES and ul + l <= MAX_LIGHTS and ub + b <= MAX_RING_BLOCKS
		and meshBusy + m <= MAX_MESH
end

local function stripOptional(plan)
	local bursts, rings, meshes = {}, {}, {}
	for _, b in plan.bursts do
		if b.essential then
			table.insert(bursts, b)
		end
	end
	for _, r in plan.rings do
		if r.essential then
			table.insert(rings, r)
		end
	end
	for _, m in plan.meshes or {} do
		if m.essential then
			table.insert(meshes, m)
		end
	end
	local conf = if plan.confetti and plan.confetti.essential then plan.confetti else nil
	return { bursts = bursts, rings = rings, meshes = meshes, light = nil, ring = plan.ring, confetti = conf, onEnd = plan.onEnd }
end

-- Stop the least important (then oldest) running effect whose priority is strictly lower than `prio`.
local function preemptOne(prio: number): boolean
	local victim, vi = nil, nil
	for i, rec in active do
		if rec.prio > prio and (not victim or rec.prio > victim.prio) then
			victim, vi = rec, i
		end
	end
	if not victim then
		return false
	end
	table.remove(active, vi)
	finish(victim, true)
	stats.preempted += 1
	return true
end

-- run -------------------------------------------------------------------------------------------------------------------
local function resolvePos(at): Vector3?
	local t = typeof(at)
	if t == "CFrame" then
		return at.Position
	elseif t == "Vector3" then
		return at
	elseif t == "Instance" then
		if at.Parent == nil then
			return nil -- destroyed or not in the world
		end
		if at:IsA("BasePart") then
			return at.Position
		elseif at:IsA("Model") then
			return at:GetPivot().Position
		elseif at:IsA("Attachment") then
			return at.WorldPosition
		end
	end
	return nil
end

-- a frame at `pos` whose -Z faces the camera horizontally (mesh layers that are not `useAt`)
local function yawFrame(pos: Vector3): CFrame
	local cam = Workspace.CurrentCamera
	if cam then
		local c = cam.CFrame.Position
		local flat = Vector3.new(c.X, pos.Y, c.Z)
		if (flat - pos).Magnitude > 0.01 then
			return CFrame.lookAt(pos, flat)
		end
	end
	return CFrame.new(pos)
end

local function start(name: string, prio: number, plan, pos: Vector3, now: number, atCF: CFrame?)
	local rec = { name = name, prio = prio, t0 = now, endT = now, particles = {}, rings = {}, confetti = {}, meshes = {}, light = nil,
		pending = {}, onEnd = plan.onEnd }
	local center = CFrame.new(pos)
	for _, b in plan.bursts do
		local s = takeSlot(now)
		if s then
			local em = s.em
			s.part.Size = b.box
			s.part.CFrame = center
			em.Enabled = false
			em.Rate = 0
			em.Texture = b.texture
			em.Color = b.color
			em.Size = b.size
			em.Transparency = b.transparency
			em.Lifetime = b.life
			em.Speed = b.speed
			em.SpreadAngle = b.spread
			em.Acceleration = b.accel
			em.Drag = b.drag
			em.Rotation = b.rot
			em.RotSpeed = b.rotSpeed
			em.LightEmission = b.lightEmission
			em.LightInfluence = 0
			em.Brightness = b.brightness
			em.Squash = b.squash
			em.ZOffset = b.zOffset
			em.Orientation = b.orientation or Enum.ParticleOrientation.FacingCamera
			-- M11 (B21): flipbook sheets (vfx_flip_v1); every other burst resets the pooled emitter to a plain texture
			local fl = b.flip
			em.FlipbookLayout = if fl then fl.layout else Enum.ParticleFlipbookLayout.None
			if fl then
				em.FlipbookMode = fl.mode or Enum.ParticleFlipbookMode.OneShot
				em.FlipbookFramerate = NumberRange.new(fl.fps or 24)
				em.FlipbookStartRandom = fl.random == true
			end
			em.EmissionDirection = Enum.NormalId.Top
			em.Shape = Enum.ParticleEmitterShape.Box
			em.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
			em.ShapeInOut = Enum.ParticleEmitterShapeInOut.Outward
			em.LockedToPart = false
			em.VelocityInheritance = 0
			em.TimeScale = timeScale
			local untilT = now + b.life.Max + 0.1
			if b.shots then
				local fcf = atCF or center
				local last = 0
				for _, sh in b.shots do
					local d = math.max(tonumber(sh.delay) or 0, 0)
					last = math.max(last, d)
					table.insert(rec.pending, { slot = s, t = now + d, cf = fcf * CFrame.new(sh.off or Vector3.zero),
						n = math.max(1, math.floor(sh.n or b.emitN)) })
				end
				untilT += last
			else
				em:Emit(b.n)
			end
			s.owner = rec
			s.busyUntil = untilT
			table.insert(rec.particles, { n = b.n, untilT = untilT })
			rec.endT = math.max(rec.endT, untilT)
		end
	end
	for _, spec in plan.rings do
		local rc = center
		if spec.face then
			-- the ring's plane faces the camera (horizontal look, so a fan stays upright); local Y = toward the camera
			local cam = Workspace.CurrentCamera
			local cp = if cam then cam.CFrame.Position else pos + Vector3.new(0, 0, 10)
			local flat = Vector3.new(cp.X, pos.Y, cp.Z)
			local look = if (flat - pos).Magnitude > 0.01 then CFrame.lookAt(pos, flat) else CFrame.new(pos)
			rc = look * CFrame.Angles(-math.pi / 2, 0, 0)
		end
		if spec.drop and spec.drop ~= 0 then
			rc = rc - Vector3.new(0, spec.drop, 0)
		end
		local ring = {
			blocks = {}, center = rc, t0 = now, dur = spec.dur, r0 = spec.r0, r1 = spec.r1, static = spec.static,
			fadeIn = spec.fadeIn, fadeOut = spec.fadeOut, minT = spec.minT, spin = spec.spin, phase = spec.phase,
			diamond = spec.diamond, arc = spec.arc, rise = spec.rise,
		}
		for i = 1, spec.count do
			local blk = takeBlock()
			if not blk then
				break
			end
			local size = spec.block
			if spec.crown and i % 2 == 1 then
				size = Vector3.new(size.X, size.Y * 3 * (spec.crownK or 1), size.Z) -- tall "points" alternate with short blocks
			end
			blk.Size = size
			blk.Color = if spec.colors then spec.colors[(i - 1) % #spec.colors + 1] else spec.color
			blk.Transparency = 1
			table.insert(ring.blocks, blk)
		end
		table.insert(rec.rings, ring)
		ringFrame(ring, now)
		rec.endT = math.max(rec.endT, now + spec.dur + 0.05)
	end
	if plan.confetti then
		local c = plan.confetti
		local cc = {
			pieces = {}, origin = pos, t0 = now, dur = c.dur, drag = c.drag, gravity = c.gravity,
			fadeIn = math.max(c.fadeIn or MIN_RAMP, MIN_RAMP), fadeOut = math.max(c.fadeOut or 0.4, MIN_RAMP), minT = c.minT or 0.1,
		}
		local cone = math.rad(c.cone or 50)
		for i = 1, c.count do
			local blk = takeBlock()
			if not blk then
				break
			end
			blk.Size = c.size
			blk.Material = Enum.Material.SmoothPlastic -- saturated toy squares; neon would bloom to white
			blk.Color = c.colors[(i - 1) % #c.colors + 1]
			blk.Transparency = 1
			-- a direction inside an upward cone, evenly spread around (golden angle) so the burst reads round
			local yaw = i * 2.39996
			local tilt = cone * math.sqrt((i - 0.5) / c.count)
			local dir = Vector3.new(math.sin(tilt) * math.cos(yaw), math.cos(tilt), math.sin(tilt) * math.sin(yaw))
			local spd = c.speed[1] + (c.speed[2] - c.speed[1]) * ((i * 7) % c.count) / math.max(c.count - 1, 1)
			table.insert(cc.pieces, {
				block = blk, v = dir * spd, rx = yaw, ry = tilt * 3, wx = 6 + (i % 5), wy = 4 - (i % 3) * 3,
			})
		end
		table.insert(rec.confetti, cc)
		confettiFrame(cc, now)
		rec.endT = math.max(rec.endT, now + c.dur + 0.05)
	end
	-- mesh layers (Suburban pass): taken now (counted against the 12 at once, delayed ones included), posed by step()
	if plan.meshes and #plan.meshes > 0 then
		local yf = yawFrame(pos)
		for _, spec in plan.meshes do
			local p, sm = takeMesh(spec.name)
			if p and sm then
				local m = table.clone(spec)
				m.part, m.mesh = p, sm
				m.t0 = now + spec.delay
				m.base = if spec.useAt and atCF then atCF else yf
				m.vc = Vector3.new(spec.tint.R, spec.tint.G, spec.tint.B)
				p.Color = spec.tint -- the tint in geometry mode (no texture); ignored under a texture
				p.Transparency = 1
				sm.Scale = spec.s0
				table.insert(rec.meshes, m)
				rec.endT = math.max(rec.endT, m.t0 + spec.dur + 0.05)
			end
		end
	end
	if plan.light then
		local ls = takeLight()
		if ls then
			ls.owner = rec
			ls.part.CFrame = center
			ls.light.Color = plan.light.color
			ls.light.Range = plan.light.range * (if Fx.brightGround() < 1 then BRIGHT_RANGE_K else 1)
			ls.light.Brightness = 0
			ls.light.Shadows = false
			ls.light.Enabled = true
			local L = plan.light
			rec.light = { slot = ls, t0 = now, peak = L.peak * Fx.brightGround(), up = math.max(L.up, MIN_RAMP), hold = L.hold,
				down = math.max(L.down, MIN_RAMP) }
			rec.endT = math.max(rec.endT, now + rec.light.up + L.hold + rec.light.down + 0.05)
		end
	end
	table.insert(active, rec)
	ensureStepper()
	stats.played += 1
	return rec
end

local function play(name: string, at, opts)
	opts = if type(opts) == "table" then opts else {}
	local prio = PRIORITY[name]
	local planFn = PLANS[name]
	local meshFn = MESH_PLANS[name]
	if not prio or not (planFn or meshFn) then
		return nil
	end
	if not ensureRoot() then
		return nil
	end
	local pos = resolvePos(at)
	if not pos then
		return nil
	end
	local cam = Workspace.CurrentCamera
	if cam and (cam.CFrame.Position - pos).Magnitude > CULL_DISTANCE then
		stats.culled += 1
		return nil
	end
	local now = clock()
	local tier = tierOf(opts.rarity, name)
	local plan
	if meshFn and meshPackReady() then
		-- the mesh version (no ring folding needed: hatch_pop = the burst, rarity_ring = the rarity layer)
		local sc = math.clamp(tonumber(opts.scale) or 1, 0.5, 1.5)
		opts._at = if typeof(at) == "CFrame" then at else CFrame.new(pos) -- M11 (B21): the vocabulary plans' frame
		plan = meshFn(familyColors(opts.family or opts.eggType), tier, sc, opts, isReduced() or opts.reduced == true)
		if not plan then
			return nil
		end
		plan.bursts = plan.bursts or {}
		plan.rings = plan.rings or {}
		plan.meshes = plan.meshes or {}
		stats.meshPlays += 1
	else
		if not planFn then
			return nil
		end
		opts._tier = tier
		local rarity = rarityKey(opts.rarity)
		-- hatch_pop already draws the rarity ring; a rarity_ring call for the same moment is folded into it
		if name == "rarity_ring" and lastRing and lastRing.rarity == rarity and now - lastRing.t < 0.6
			and (lastRing.pos - pos).Magnitude < 3 then
			return nil
		end
		local sc = math.clamp(tonumber(opts.scale) or 1, 0.5, 1.5)
		-- themes pass: Legendary scales the Uncommon ring up; Mythic / Celestial raise the Rare crown
		local style = if type(opts.rarity) == "string" then RARITY_STYLE[string.lower(opts.rarity)] else nil
		if style and (name == "hatch_pop" or name == "rarity_ring") then
			sc = math.clamp(sc * style.ring, 0.5, 1.5)
		end
		crownBoost = if style then style.crown else 1
		local okPlan, p = pcall(planFn, familyColors(opts.family or opts.eggType), rarity, sc, opts, isReduced())
		crownBoost = 1
		if not okPlan then
			error(p)
		end
		plan = p
		if not plan then
			return nil -- this effect is "nothing" in the current mode (or Common has no ring)
		end
		plan.meshes = {}
		-- and the other order: rarity_ring already drew it, so hatch_pop keeps only its particles + light
		if name == "hatch_pop" and #plan.rings > 0 and lastRing and lastRing.rarity == rarity and now - lastRing.t < 0.6
			and (lastRing.pos - pos).Magnitude < 3 then
			plan.rings = {}
			plan.ring = nil
			if #plan.bursts == 0 then
				return nil
			end
		end
		stats.fallbackPlays += 1
	end
	-- place_first: World and Placement may both route the same first placement: play it once per spot and second
	if string.sub(name, 1, 12) == "place_first_" then
		if Fx._lastFirst and now - Fx._lastFirst.t < 1 and (Fx._lastFirst.pos - pos).Magnitude < 2 then
			return nil
		end
		Fx._lastFirst = { t = now, pos = pos }
	end
	local isSig = string.sub(name, 1, 10) == "signature_"
	if type(opts.onEnd) == "function" then
		plan.onEnd = opts.onEnd
	end
	if not fits(plan, now) then
		while not fits(plan, now) and preemptOne(prio) do
		end
		if not fits(plan, now) and plan.light then
			plan.light = nil -- degrade step 1: no light
		end
		if not fits(plan, now) then
			plan = stripOptional(plan) -- degrade step 2: essential layers only
			if (#plan.bursts == 0 and #plan.rings == 0 and #plan.meshes == 0) or not fits(plan, now) then
				stats.dropped += 1
				if isSig then
					stats.sigDropped += 1
				end
				return nil
			end
			if isSig then
				stats.sigDegraded += 1
			end
		end
	end
	if plan.ring and plan.ring ~= "common" and #plan.rings > 0 then
		lastRing = { pos = pos, t = now, rarity = plan.ring }
	end
	local rec = start(name, prio, plan, pos, now, if typeof(at) == "CFrame" then at else nil)
	if isSig then
		stats.sigPlays += 1
		stats.sigPeakMeshes = math.max(stats.sigPeakMeshes, #rec.meshes)
	end
	return rec
end

-- idles (Suburban pass): long-lived effects re-armed by Fx itself, nearest IDLE_MAX within IDLE_RANGE studs -----------------
Fx.IDLE_RANGE = 60
Fx.IDLE_MAX = 3
local idles = {} -- key -> { name, at, opts, rec, nextAt, reduced }
local idleLoop = false

local function recAlive(rec): boolean
	return rec ~= nil and table.find(active, rec) ~= nil
end

local function stopRec(rec)
	local i = rec and table.find(active, rec)
	if i then
		table.remove(active, i)
		finish(rec, false)
	end
end

local function idleTick()
	local cam = Workspace.CurrentCamera
	local cp = if cam then cam.CFrame.Position else nil
	local list = {}
	for key, it in idles do
		local pos = resolvePos(it.at)
		if not pos then
			stopRec(it.rec)
			idles[key] = nil
		else
			local d = if cp then (cp - pos).Magnitude else 0
			table.insert(list, { it = it, d = d })
		end
	end
	table.sort(list, function(a, b)
		return a.d < b.d
	end)
	local now = clock()
	local reduced = isReduced()
	for i, e in list do
		local it = e.it
		local allowed = i <= Fx.IDLE_MAX and e.d <= Fx.IDLE_RANGE
		if it.reduced ~= nil and it.reduced ~= reduced then
			stopRec(it.rec) -- the motion setting changed: re-arm in the other form at once
			it.rec, it.nextAt = nil, 0
		end
		if not allowed then
			if it.reduced == true then
				stopRec(it.rec) -- a static idle that is out of range or crowded out goes away now
				it.rec = nil
			end
		elseif not recAlive(it.rec) and now >= it.nextAt then
			local ok, rec = pcall(play, it.name, it.at, it.opts)
			it.rec = if ok then rec else nil
			it.reduced = reduced
			-- re-arm just as the cycle ends (static: when the long accent expires)
			it.nextAt = if it.rec then it.rec.endT - 0.05 else now + 2
		end
	end
end

function Fx.idle(key: string, name: string?, at, opts)
	if type(key) ~= "string" or not isRunningClient() then
		return
	end
	if name == nil then
		Fx.stopIdle(key)
		return
	end
	local cur = idles[key]
	if cur and cur.name == name and cur.at == at then
		cur.opts = if type(opts) == "table" then opts else {}
		return
	end
	if cur then
		Fx.stopIdle(key)
	end
	idles[key] = { name = name, at = at, opts = if type(opts) == "table" then opts else {}, nextAt = 0 }
	if not idleLoop then
		idleLoop = true
		task.spawn(function()
			while next(idles) ~= nil do
				pcall(idleTick)
				task.wait(0.5)
			end
			idleLoop = false
		end)
	end
end

function Fx.stopIdle(key: string)
	local it = idles[key]
	if it then
		idles[key] = nil
		pcall(stopRec, it.rec)
	end
end

-- API -------------------------------------------------------------------------------------------------------------------
function Fx.init(cfg)
	if type(cfg) == "table" and type(cfg.reducedMotion) == "function" then
		reducedFn = cfg.reducedMotion
	end
	if type(cfg) == "table" and (cfg.meshMode == "alpha" or cfg.meshMode == "geometry" or cfg.meshMode == "off") then
		Fx.setMeshMode(cfg.meshMode)
	end
end

-- returns the effect's record (opaque; for Fx.stop) or nil
function Fx.play(name: string, at, opts)
	local ok, rec = pcall(play, name, at, opts)
	if not ok then
		stats.errors += 1
		return nil
	end
	return rec
end

-- M11 (B20): stop one effect from Fx.play now (its light goes out, its rings / meshes return to the pools; particles
-- already emitted fade on their own). A finished or unknown record is ignored.
function Fx.stop(rec)
	pcall(stopRec, rec)
end

-- M11 (B20): Fx.showcase(token, on?) raises the caps while ANY token is held (the player's own Mythic / Celestial
-- sequence): 10 emitters, 450 particles, 3 lights, 24 live meshes (mesh pool 32). Fx.showcase(token, false) releases it;
-- with no token left the old caps are back at once, even if raised-budget effects are still alive (they finish, new
-- effects are budgeted against the old caps). Returns true while raised.
do
	local base = { e = MAX_EMITTERS, p = MAX_PARTICLES, l = MAX_LIGHTS, m = MAX_MESH, pool = MESH_POOL_MAX }
	local raisedCaps = { e = 10, p = 450, l = 3, m = 24, pool = 32 }
	local tokens = {}
	function Fx.showcase(token: any, on: boolean?): boolean
		if token ~= nil then
			tokens[token] = if on == false then nil else true
		end
		local raised = next(tokens) ~= nil
		local c = if raised then raisedCaps else base
		MAX_EMITTERS, MAX_PARTICLES, MAX_LIGHTS, MAX_MESH, MESH_POOL_MAX = c.e, c.p, c.l, c.m, c.pool
		return raised
	end
end

function Fx.stopAll()
	pcall(function()
		for i = #active, 1, -1 do
			local rec = active[i]
			table.remove(active, i)
			finish(rec, true)
		end
		for _, s in slots do
			pcall(function()
				s.em:Clear()
			end)
			s.owner = nil
			s.busyUntil = 0
		end
		if conn then
			conn:Disconnect()
			conn = nil
		end
	end)
end

-- true when `name` is an effect this module plays (Signature picks its rarity fallback otherwise)
function Fx.has(name: string): boolean
	return PRIORITY[name] ~= nil and (PLANS[name] ~= nil or MESH_PLANS[name] ~= nil)
end

-- "alpha" (textured mesh templates), "geometry" (same meshes, TextureId stripped, fade by Transparency only) or "off"
-- (old particle / block versions). Running effects finish in their current form; pooled meshes are re-textured on take.
function Fx.setMeshMode(mode: string)
	if mode == "alpha" or mode == "geometry" or mode == "off" then
		Fx.MESH_MODE = mode
		meshCheckAt = -10
	end
end

-- true when the next play of a mesh-capable effect will use the mesh pack
function Fx.meshReady(): boolean
	return meshPackReady()
end

-- studs: the default footprint of a building (place_settle / place_first without opts.footprint). Reads the grid lazily
-- (ReplicatedStorage.HAC.Shared.Grid: CELL_STUDS and, when worker 8 adds one, a render scale) and never hard-codes 8.
local gridCache = nil
function Fx.defaultFootprint(): number
	if gridCache == nil then
		gridCache = false
		pcall(function()
			local hac = ReplicatedStorage:FindFirstChild("HAC")
			local shared = hac and hac:FindFirstChild("Shared")
			local g = shared and shared:FindFirstChild("Grid")
			if g then
				gridCache = require(g)
			end
		end)
	end
	local cell, k = 8, 1
	if type(gridCache) == "table" then
		cell = tonumber(gridCache.CELL_STUDS) or cell
		local f = gridCache.renderScale or gridCache.artScale
		if type(f) == "function" then
			local ok, v = pcall(f)
			k = if ok and tonumber(v) then tonumber(v) :: number else k
		elseif tonumber(gridCache.RENDER_SCALE or gridCache.ART_SCALE) then
			k = tonumber(gridCache.RENDER_SCALE or gridCache.ART_SCALE) :: number
		end
	end
	return cell * math.clamp(k, 0.3, 2) * 0.92
end

function Fx.debugTimeScale(scale: number?)
	if not IS_STUDIO then
		return
	end
	clock()
	timeScale = math.clamp(tonumber(scale) or 1, 0, 1)
	for _, sl in slots do
		sl.em.TimeScale = timeScale
	end
end

-- Studio-only QA: play `name` 24 studs in front of the camera at ground height, with sensible options for its kind.
-- Returns true when something started. (World exposes it as HAC_FxDebug:Invoke("preview", name, rarity).)
function Fx.preview(name: string, rarity: string?, extra: any?): boolean
	if not IS_STUDIO then
		return false
	end
	local cam = Workspace.CurrentCamera
	if not cam then
		return false
	end
	local look = Vector3.new(cam.CFrame.LookVector.X, 0, cam.CFrame.LookVector.Z)
	look = if look.Magnitude > 0.01 then look.Unit else Vector3.new(0, 0, -1)
	local ground = cam.CFrame.Position + look * 24 - Vector3.new(0, 8, 0)
	local frame = CFrame.lookAt(ground, ground - look) -- -Z toward the camera, like the hatch frame
	local opts = { rarity = rarity, family = "Home", height = 10, footprint = Fx.defaultFootprint(), step = 3 }
	-- free-build theme signatures: a Mythic / Celestial sized stand-in (18 / 24 studs tall, 7.4 wide, the data's sweep);
	-- {stage = "accent"} previews the sweep, {observer = true} / {reduced = true} the other forms
	local theme, tierName = string.match(name, "^signature_(%a+)_(%a+)$")
	if theme and Fx.THEME_FX and Fx.THEME_FX[theme] and (tierName == "mythic" or tierName == "celestial") then
		local cel = tierName == "celestial"
		opts.rarity = rarity or (if cel then "Celestial" else "Mythic")
		opts.height = if cel then 24 else 18
		opts.aboveBase = opts.height
		opts.footprint = 7.4
		opts.span = if cel then 1.15 else 0.9
		opts.bands = if cel then 4 else 3
	end
	for k, v in (if type(extra) == "table" then extra else {}) do
		opts[k] = v
	end
	local at: any = frame
	if name == "hatch_pop" or name == "rarity_ring" or name == "crack_light" then
		at = frame * CFrame.new(0, 1.9, 0) -- the shell seam
	elseif string.sub(name, 1, 12) == "place_first_" or string.sub(name, 1, 10) == "signature_" or name == "egg_ready_pulse" then
		at = frame * CFrame.new(0, opts.height, 0) -- the top
	end
	local ok, rec = pcall(play, name, at, opts)
	return ok and rec ~= nil
end

-- Studio-only: Fx.demo(name, model?, extra?) plays one vocabulary plan on a real building (a string = the tallest Model
-- in Workspace with that name), framed like the hatch: -Z toward the camera at the model's base. Returns { ok, rec,
-- meshes, emitters, outline } or false. Fx.demo("_showcase", true / false) holds / releases the showcase caps.
function Fx.demo(name: string, model: any?, extra: any?)
	if not IS_STUDIO then
		return false
	end
	if name == "_showcase" then -- Studio demo budget: fxPlan("_showcase", true | false) holds / releases the showcase caps
		return Fx.showcase("B21demo", model == true)
	end
	local cam = Workspace.CurrentCamera
	if typeof(model) == "string" then
		local want, best = model, 0
		model = nil
		for _, d in Workspace:GetDescendants() do -- the tallest Model with exactly that name
			if d:IsA("Model") and d.Name == want then
				local _, size = d:GetBoundingBox()
				if size.Y > best then
					model, best = d, size.Y
				end
			end
		end
	end
	local base: Vector3
	if typeof(model) == "Instance" and model:IsA("Model") then
		local bb, size = model:GetBoundingBox()
		base = bb.Position - Vector3.new(0, size.Y / 2, 0)
	else
		local look = Vector3.new(cam.CFrame.LookVector.X, 0, cam.CFrame.LookVector.Z).Unit
		base = cam.CFrame.Position + look * 24 - Vector3.new(0, 8, 0)
	end
	local d = cam.CFrame.Position - base
	d = Vector3.new(d.X, 0, d.Z)
	local frame = if d.Magnitude > 0.01 then CFrame.lookAt(base, base + d.Unit) else CFrame.new(base)
	local o = { rarity = "Mythic" }
	local ol = typeof(model) == "Instance" and Fx.outline(model, frame) or nil
	if name == "trace_outline" and ol then
		o.lines = { ol.left, ol.right }
	elseif name == "constellation" and ol then
		o.rarity = "Celestial"
		o.points = ol.keys
	elseif name == "star_finial" then
		o.model, o.anchor, o.dur = model, model, 10
	elseif name == "orbit_trails" then
		local t0 = os.clock()
		o.targets = function()
			local out = {}
			for i = 1, 3 do
				local a = (os.clock() - t0) * 4 + i * 2 * math.pi / 3
				table.insert(out, frame * CFrame.new(math.cos(a) * 2.2, 3, math.sin(a) * 2.2))
			end
			return out
		end
	elseif ol then
		o.radius = math.max(ol.w * 0.8, 3)
		o.corners = { ol.baseL, ol.baseR, ol.baseL + Vector3.new(0, 0, 2), ol.baseR + Vector3.new(0, 0, 2) }
	end
	for k, v in (if type(extra) == "table" then extra else {}) do
		o[k] = v
	end
	local at = frame
	if typeof(o.atY) == "number" then
		at = frame * CFrame.new(0, o.atY, 0)
	end
	local ok, rec = pcall(play, name, at, o)
	return { ok = ok, rec = if ok and rec then true else tostring(rec), meshes = ok and rec and #rec.meshes or 0,
		emitters = ok and rec and #rec.particles or 0, outline = if ol then { w = ol.w, h = ol.h, left = #ol.left, right = #ol.right } else false }
end

function Fx._stats()
	local e, p, l, b = 0, 0, 0, 0
	pcall(function()
		e, p, l, b = usage(clock())
	end)
	local idleCount = 0
	for _ in idles do
		idleCount += 1
	end
	return {
		emitters = e, particles = p, lights = l, ringBlocks = b, active = #active,
		meshes = meshBusy, meshPool = meshMade, meshPeak = meshPeak, meshMode = Fx.MESH_MODE, meshReady = meshPackReady(),
		idles = idleCount, meshPlays = stats.meshPlays, fallbackPlays = stats.fallbackPlays,
		played = stats.played, dropped = stats.dropped, culled = stats.culled, preempted = stats.preempted,
		errors = stats.errors,
		-- free-build pass: signature_* plays, plays cut to their essential layers, plays dropped at the caps, and the
		-- most mesh parts one signature stage has taken (budget check for the theme signatures)
		sigPlays = stats.sigPlays, sigDegraded = stats.sigDegraded, sigDropped = stats.sigDropped,
		sigPeakMeshes = stats.sigPeakMeshes,
		caps = { emitters = MAX_EMITTERS, particles = MAX_PARTICLES, lights = MAX_LIGHTS, ringBlocks = MAX_RING_BLOCKS,
			meshes = MAX_MESH, meshPool = MESH_POOL_MAX },
	}
end

-- B23 Celestial block begin -------------------------------------------------------------------------------------------
-- M11 (B23, docs/m11/B23_celestial.md): plans for the Celestial "descends from the sky" sequence (HatchTierCelestial).
-- Same rules as the B21 vocabulary: frame from `at` / opts.follow, glow <= 1.8, every brightening >= 0.15 s, no red,
-- reduced = nothing or one static accent.
PRIORITY.celestial_constellation = 1.2
PRIORITY.celestial_star = 1.4
PRIORITY.celestial_twinkles = 3

-- celestial_constellation: B21's `constellation` (same opts) with lines opts.width studs thick (0.45; B21 0.33) that
-- are essential, so the outline survives a degrade and reads from the takeover camera, and draw in 0.15 s (B21 0.3), so
-- the last line is joined before the pop.
MESH_PLANS.celestial_constellation = function(fc, tier, sc, opts, reduced)
	local plan = MESH_PLANS.constellation(fc, tier, sc, opts, reduced)
	if plan and not reduced then
		local w = (tonumber(opts.width) or 0.45) / 0.15
		for _, m in plan.meshes do
			if m.name == "trace_line" then
				m.s0, m.s1, m.essential, m.grow = Vector3.new(w, m.s0.Y, w), Vector3.new(w, m.s1.Y, w), true, 0.15
			end
		end
	end
	return plan
end

-- celestial_twinkles: a faint night-sky twinkle field: opts.n (16) star_twinkle sprites at seeded random spots of an
-- opts.w x opts.h stud (24 x 14) rectangle centred on opts.centre (frame space), in the plane facing opts.face, 3 studs
-- behind it; their births spread over opts.dur (2 s). Optional layer; reduced: nothing.
MESH_PLANS.celestial_twinkles = function(fc, tier, sc, opts, reduced)
	if reduced then
		return nil
	end
	local n = math.clamp(math.floor(tonumber(opts.n) or 16), 1, 30)
	local W, H = tonumber(opts.w) or 24, tonumber(opts.h) or 14
	local dur = math.max(tonumber(opts.dur) or 2, 0.5)
	local c = if typeof(opts.centre) == "Vector3" then opts.centre else Vector3.zero
	local back = if typeof(opts.face) == "Vector3" and opts.face.Magnitude > 1e-3 then -opts.face.Unit * 3 else Vector3.zero
	local rng = Random.new(n)
	local pts = {}
	for i = 1, n do
		pts[i] = Vector3.new(rng:NextNumber(-W / 2, W / 2), rng:NextNumber(-H / 2, H / 2), 0)
	end
	pts = faced(pts, opts.face)
	local shots = {}
	for i, p in pts do
		table.insert(shots, { delay = (i - 1) / n * dur, off = c + back + p })
	end
	return { meshes = {}, bursts = { flipBurst("star_twinkle_4x4.png", { n = 1, shots = shots, life = NumberRange.new(1.4),
		size = NumberSequence.new(1.3 * sc), color = ColorSequence.new(SKY_WHITE), transparency = seqT({ { 0, 0.1 }, { 0.85, 0.1 }, { 1, 1 } }),
		brightness = 1.2, essential = false }) } }
end

-- celestial_star: the star finial of a Celestial touchdown (ruling R11-23: it never lingers over an empty nest).
-- opts.top = function() -> CFrame? (above the roof, world; nil = gone: the effect ends), dur (2.2 s), riseAt (s from
-- the start; default dur - 0.9) after which it rises opts.riseBy studs (3) while it fades out (fadeOut 0.6 s), size (2).
-- Warm gold (stays gold under the cool dusk), a star_dot glow and one halo_pulse sprite behind it. Reduced: the star, static.
MESH_PLANS.celestial_star = function(fc, tier, sc, opts, reduced)
	local top = opts.top
	if type(top) ~= "function" then
		return nil
	end
	local dur = math.clamp(tonumber(opts.dur) or 2.2, 1, 6)
	local riseAt = tonumber(opts.riseAt) or (dur - 0.9)
	local riseBy = tonumber(opts.riseBy) or 3
	local function f(t)
		local ok, cf = pcall(top)
		if not ok or typeof(cf) ~= "CFrame" then
			return nil
		end
		local u = math.clamp((t - riseAt) / math.max(dur - riseAt, 0.1), 0, 1)
		return cf + Vector3.new(0, riseBy * u * u, 0), 1
	end
	local size = (tonumber(opts.size) or 2) * sc
	local gold = Color3.fromRGB(255, 158, 36) -- saturated: the cool, desaturating dusk turns a pale gold to cream
	local o = { follow = f, s0 = Vector3.one * 0.2 * size, s1 = Vector3.one * size, ease = "back", grow = 0.45, spin = 1.2,
		dur = dur, fadeIn = 0.2, fadeOut = 0.6, glow = 1.8, minT = 0.05, tint = gold }
	if reduced then
		o.static = true
		return { meshes = { meshL("star_finial", o) } }
	end
	local ok, at = pcall(top)
	return {
		meshes = { meshL("star_finial", o),
			meshL("star_dot", { follow = f, billboard = true, spinZ = true, spin = -0.4, s0 = Vector3.one * 0.3 * size,
				s1 = Vector3.one * 2 * size, ease = "out", grow = 0.5, dur = dur, fadeIn = 0.25, fadeOut = 0.6, glow = 1.8,
				minT = 0.15, tint = gold, essential = false }) },
		bursts = { flipBurst("halo_pulse_4x4.png", { n = 1, shots = { { delay = 0, off = if ok and typeof(at) == "CFrame"
			then (opts._at :: CFrame):PointToObjectSpace(at.Position) else Vector3.zero } }, life = NumberRange.new(1.4),
			size = NumberSequence.new(4 * size), color = ColorSequence.new(gold), transparency = seqT({ { 0, 0.35 }, { 0.6, 0.8 }, { 1, 1 } }),
			zOffset = -1, essential = false }) },
	}
end
-- Fx.clearNow(rec): end one effect AND clear the particles its emitters already emitted (Fx.stop lets them fade over
-- their life: a skip at touchdown left the big halo glow on screen for up to 1.2 s, round 4). Only emitters this record
-- still owns are cleared. Used by HatchTierCelestial for its glows on every exit.
function Fx.clearNow(rec)
	pcall(function()
		local i = rec and table.find(active, rec)
		if i then
			table.remove(active, i)
			finish(rec, true)
		end
	end)
end
-- B23 Celestial block end ---------------------------------------------------------------------------------------------

return Fx
