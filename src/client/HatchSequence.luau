--!nonstrict
-- HatchSequence: the hatch showpiece (docs/EGG_PASS.md call contract, docs/HATCH_SEQUENCE.md).
-- Pure presentation, all local: drives the egg's pieces and a temporary miniature of the hatched building from the
-- authored keyframes in HatchMotionData (art/blender/hac_hatch_motion_v2.blend), on ONE shared RenderStepped loop with
-- per-segment easing (no Tweens). It never grants anything: the server already did on the Hatch reply.
--
--   HatchSequence.init({ Fx = Fx?, Sfx = Sfx?, Hud = Hud? })     optional modules, every call is guarded
--   HatchSequence.play(ctx) -> handle?                            nil = ignored (same cradle busy, no egg, out of range)
--     ctx = { cradle: Model, eggModel: Model, eggType: string?, family: string?,
--             result: {buildingId, family, rarity, wasOwned, stampsAdded, ["repeat"]}?,  -- known already, or later via:
--             resultPromise: (() -> (boolean, any))?,  -- yields; (true, result) or (false, err); or call handle:resolve
--             reducedMotion: boolean?, onCard: ((result, info) -> ())?, onDone: ((reason, success) -> ())?,
--             onSkip: (() -> ())?, observer: boolean?, anchorCF: CFrame?, eggOriginCF: CFrame?, cradleArt: Model? }
--   handle:skip()  handle:cancel()  handle:resolve(result)  handle:reject(err)  handle:isActive()  handle:variant()
--   HatchSequence.setHost({ claim = (ctx) -> boolean?, release = (ctx, reason, success) -> () })
--     World registers this: claim runs before the egg is captured (World stops the idle rock, marks the egg as owned by
--     the sequence and may fill ctx.anchorCF / ctx.cradleArt / ctx.eggOriginCF / ctx.onSkip); returning false refuses
--     the play (cradle busy). release runs once when the sequence ends, before ctx.onDone.
--
-- Rules kept here: the rolled building / rarity is invisible before `pop` (identical motion for every rarity until
-- then; the miniature is cloned unparented and only parented at the pop); without a reply the sequence holds a gentle
-- rock at `crack3`; failure restores the egg; interruption still shows the card; no camera moves, no shake.
--
-- M10 (A06, rulings R-H2..R-H5, R-H9): the shared prefix ends at the hold point (crack3 = `charge`, 0.60 s); the
-- `charge` marker never fires before the reply is in, so a rarity beat may start there. Legendary: a 1.2 s build-up
-- (wobble crescendo; the egg's own ShellTop / ShellBottom take over from its stage mesh and the lid knocks further open,
-- A31 / R-H12), pop on the sting, then the
-- miniature rises as a silhouette in the game's rarity colour (ONE Highlight, opaque fill) whose fill clears at `silhouette.reveal`,
-- a warm rim light (Fx `rim_light`), presentation cap `present.maxHeight`; the outline goes at `land`. (M11: each of
-- these is its own data field, docs/m11/HATCH_DATA_SCHEMA.md: charge, silhouette, present, sideStep, rim.) The CrackGlow
-- brightness is capped (no bloom ball). Each hatch plays its rarity sound exactly once (also when skipped or
-- interrupted); Hud no longer repeats it at the card for this path.
--
-- M11 (B20, docs/M11_CONTRACT.md section 2): ONE restore list per sequence. Every temporary change made outside the
-- sequence's own pieces (silhouette Highlight, build-up cue, pop / rim lights, camera, ColorCorrection, window pulse,
-- Fx showcase budget) registers its undo with addRestore when it is made; runRestore runs them last-in-first-out, each
-- in a pcall, and removes them (a second run does nothing). finish() runs it for every reason, a skip runs it at once.
-- Camera takeover (Mythic / Celestial own sequences only, never reduced motion, never before the reply): from `charge`
-- the camera is Scriptable, blends from the player's own view into a track (sequence-frame keys: pos, look, fov), is
-- spherecast-shortened, fov clamped 60..75, no roll, and blends back to the player's live view ending by `card`; the
-- restore sets the saved CameraType / CameraSubject / FieldOfView and puts the CFrame at the player's own view so the
-- default camera resumes with its own zoom. A watchdog (no step for 0.6 s, or longer than card + 2 s) runs the list.
-- Movement input is NOT sunk while the camera is taken (walking is harmless; the hand-back target follows the avatar).
-- "Less motion" switched on mid-sequence, or the avatar 60+ studs from the cradle (visit, plot move), drops the camera,
-- screen, window and budget entries at once. Studio-only test: seqDebug {dummyTakeover = true} (next own hatch).
--
-- M11 (B21) TIER MODULES (ruling R11-17): the player's own Mythic / Celestial content lives in HatchTierMythic.luau /
-- HatchTierCelestial.luau (siblings, required lazily at `charge`; absent or erroring = the generic behaviour, the
-- restore list still runs). A module returns { onMarker = function(api, name): boolean?, onBeat = function(api, name) }.
--   onMarker: every marker from `charge` on (charge, pop, rise, land, card). Returning true for pop / rise / land
--     REPLACES the generic Fx / sounds of that marker (the rarity sound bookkeeping and the build-up stop still run).
--   onBeat: the variant's timed beats, once, never before the reply, silent when a skip jumps over them:
--     every `beats` key (knock1, step2, sting, descend, ...), falsePop_open / falsePop_slam, traces / traces_meet
--     (traces.t0 / t1), star_1..star_n and scatter (constellation), star (star.t), reveal (silhouette.reveal), windows.
--   api (one per sequence; the ONLY surface a tier module uses):
--     api.frame (sequence frame CFrame, -Z toward the player's camera at the tap), api.rarity, api.family,
--     api.buildingId, api.data (the variant's data, read only), api.color (the game's rarity colour), api.cradle,
--     api.t() (sequence seconds), api.mini() (the miniature Model or nil), api.outline() (Fx.outline of the miniature
--     at native size, frame space), api.building(t?) -> (CFrame, k) (the miniature's posed transform: a native-size
--     frame-space point p is at cf * (p * k)), api.piece(name, t?) -> CFrame? (Egg, ShellTop, Shard1..3 as posed),
--     api.cameraAt(t) -> Vector3? (the authored camera position, frame space), api.seam(t?) -> CFrame (the egg's seam
--     as posed: the aloft pop point), api.reduced() (true once spectacle is off),
--     api.snowing() (the snowfall event is on),
--     api.fx(name, at, opts) -> rec (Fx.play; its Fx.stop is put on the restore list unless opts.linger),
--     api.sfx(name, opts?) (Sfx.play with family / rarity), api.raritySound(cue) (plays the hatch's ONE rarity sound
--     now; false if already played), api.restore(kind, fn) (adds an undo to the restore list), api.dusk(t0, t1, t2, t3,
--     look?) (B20's ColorCorrection ramp), api.Fx / api.Sfx (the modules, for has / stop).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Data = require(script.Parent:WaitForChild("HatchMotionData"))

local HatchSequence = {}
HatchSequence.MAX_ACTIVE = 5 -- one per cradle (five cradles since the free-build economy); observers are dropped first
HatchSequence.SKIP_GUARD = 0.6 -- seconds after the Hatch tap before a tap counts as "skip" (0.35 let a real triple click skip the show)
HatchSequence.HOLD_TIMEOUT = 20 -- holding at crack3 longer than this gives up visually (the reply still shows the card)
HatchSequence.OBSERVER_RANGE = 150 -- other players' hatches farther than this from the camera are not animated
HatchSequence.SOUND_RANGE = 60 -- observer sounds only within this distance
HatchSequence.MAX_DT = 1 / 15 -- a hitch slows the motion down instead of jumping over it

-- Studio-only capture aids (ignored outside Studio): timeScale slows every sequence; freezeAt (a marker name or a time
-- in seconds) stops the timeline there until it is cleared, so a frame per marker can be captured. Set through the
-- client debug hook (`seqDebug`).
local IS_STUDIO = RunService:IsStudio()
-- M11 (B20): dummyTakeover = the NEXT own hatch runs the 4 s test camera track + test colour ramp + showcase token;
-- stall = the step loop skips every sequence (watchdog test); errorAt = sequence time at which step throws once
HatchSequence.debug = { timeScale = 1, freezeAt = nil :: any, dummyTakeover = false, stall = false, errorAt = nil :: any,
	tierError = false, log = nil :: any } -- M11 (B21): tierError = every tier-module call throws (the module-error test);
-- log = a table: timestamped events {os.clock(), "tap" | "marker:<name>" | "beat:<name>" | "sfx:<cue>" | "fx:<name>"}
local fxScale = 1

local player = Players.LocalPlayer
local mods = { Fx = nil, Sfx = nil, Hud = nil }
local host = nil -- { claim, release } (World)

function HatchSequence.setHost(h: any?)
	host = h
end

local function hostRelease(ctx, reason: string, success: boolean)
	local f = host and host.release
	if type(f) == "function" then
		local ok, err = pcall(f, ctx, reason, success)
		if not ok then
			warn("[HAC] HatchSequence host.release:", err)
		end
	end
end

-- Themes pass (T7): six rarities, three authored motions (timings unchanged; superseded below by the Suburban pass). Legendary / Mythic / Celestial use the
-- rare motion (high hover, card at 2.9 s <= 3.2 s); their ring comes from Fx (Legendary: the Uncommon ring scaled up;
-- Mythic / Celestial: the Rare rings with a taller crown, Fx maps the rarity itself). `ring` = the rarity_ring scale.
-- Suburban pass (worker 10): Legendary has its own motion (straight rise, present, big squash; card 2.90) and Mythic /
-- Celestial share a third (two-step rise + a turn, the highest hover; card 3.30); Rare was tightened (card 2.70).
-- With the mesh VFX pack every rarity gets a rarity_ring (Common: a small soft ring); the old block Fx ignores Common.
-- `ring` is the old block-ring scale; the mesh rings size themselves by tier (Fx ignores the scale for rarity_ring).
-- M10 (A06): `sound` = the rarity sound at `rise`; `soundAtPop` = the rarity sound is `pop`, played AT the pop instead
-- of hatch_pop (Legendary's sting, A07: impact +15 ms, top note +480 ms). The build-up cue "hatch_buildup_legendary"
-- starts at `charge` in a variant with a `charge` field and is stopped on a skip / interruption.
-- M11 (B20): `buildup` = that rarity's build-up cue (used when the variant's `charge` names none); Celestial has its own
-- variant name, falling back to `mythic` while the motion data has none.
local RARITY_STYLE = {
	Common = { variant = "common", sound = "hatch_reveal_common", ring = 1 },
	Uncommon = { variant = "uncommon", sound = "hatch_reveal_common", ring = 1 },
	Rare = { variant = "rare", sound = "hatch_reveal_common", ring = 1.3 },
	Legendary = { variant = "legendary", pop = "hatch_sting_legendary", soundAtPop = true, ring = 1, buildup = "hatch_buildup_legendary" }, -- old Fx scales the Uncommon ring up itself
	Mythic = { variant = "mythic", sound = "flourish_rare", ring = 1.3, buildup = "hatch_buildup_mythic" },
	Celestial = { variant = "celestial", sound = "flourish_rare", ring = 1.3, buildup = "hatch_buildup_celestial" },
}
-- motion data without a variant falls back along this chain (an older HatchMotionData: the rare motion)
local VARIANT_FALLBACK = { legendary = "rare", mythic = "rare", celestial = "mythic" }
HatchSequence.RARITY_STYLE = RARITY_STYLE
local SHELL_KEYS = { ShellTop = true, ShellBottom = true, Shard1 = true, Shard2 = true, Shard3 = true }
local STAGE_KEYS = { Snug = true, Crack = true, Peek = true, Ready = true } -- v2/v3 whole-egg stage meshes: hidden while a shell shows before the pop
local STAGE_PARTS = { "stage1_lights", "stage2_flowers", "stage2_extras", "stage3_resident" } -- stage 2: classic / themed name
local GLOW_LEVEL = { crack1 = 0.4, crack2 = 0.7, crack3 = 1 }
-- the crack seam "lights up" 1-2-3: CrackGlow is a textured mesh (Neon cannot glow through the texture), so its
-- SpecialMesh.VertexColor brightens per step (bloom picks it up), ramped over GLOW_RAMP seconds (no brightness jumps)
-- M10 (R-H3): capped near 1.2 (it was 1.35 / 1.75 / 2.3: Neon x 2.3 under the place's bloom = the "glow ball")
local GLOW_VC = { crack1 = 1.1, crack2 = 1.15, crack3 = 1.2 }
local GLOW_RAMP = 0.15
local MINI_SINK = 0.2 -- studs the miniature's bottom sits below the egg anchor (into the nest)
local MINI_MAX_HEIGHT = 5 -- studs: settled miniature height cap
local MINI_MIN_SCALE = 0.18 -- themes pass: a 27-stud Celestial must still settle at <= 5 studs (was 0.4: ~6 studs)

-- easing of one segment, u in [0, 1] (same maths as tools/motion_to_luau.py and Blender's easings)
local C1 = 1.70158
local EASE = {
	linear = function(u)
		return u
	end,
	constant = function(_)
		return 0
	end,
	sine_in = function(u)
		return 1 - math.cos(u * math.pi / 2)
	end,
	sine_out = function(u)
		return math.sin(u * math.pi / 2)
	end,
	sine_inout = function(u)
		return -(math.cos(math.pi * u) - 1) / 2
	end,
	quad_in = function(u)
		return u * u
	end,
	quad_out = function(u)
		return 1 - (1 - u) * (1 - u)
	end,
	quad_inout = function(u)
		if u < 0.5 then
			return 2 * u * u
		end
		return 1 - (-2 * u + 2) ^ 2 / 2
	end,
	cubic_out = function(u)
		return 1 - (1 - u) ^ 3
	end,
	back_out = function(u)
		local v = u - 1
		return 1 + (C1 + 1) * v * v * v + C1 * v * v
	end,
}
HatchSequence.EASE = EASE

-- one track at time t -> px, py, pz, rx, ry, rz (deg), sx, sy, sz, fade
local function sample(keys, t: number)
	local a = keys[1]
	local n = #keys
	if t > a.t then
		local last = keys[n]
		if t >= last.t then
			a = last
		else
			for i = 1, n - 1 do
				local b = keys[i + 1]
				if t < b.t then
					a = keys[i]
					local e = (EASE[a.ease] or EASE.linear)((t - a.t) / (b.t - a.t))
					local ap, bp, ar, br, as, bs = a.pos, b.pos, a.rotDeg, b.rotDeg, a.scale, b.scale
					return ap[1] + (bp[1] - ap[1]) * e, ap[2] + (bp[2] - ap[2]) * e, ap[3] + (bp[3] - ap[3]) * e,
						ar[1] + (br[1] - ar[1]) * e, ar[2] + (br[2] - ar[2]) * e, ar[3] + (br[3] - ar[3]) * e,
						as[1] + (bs[1] - as[1]) * e, as[2] + (bs[2] - as[2]) * e, as[3] + (bs[3] - as[3]) * e,
						a.fade + (b.fade - a.fade) * e
				end
			end
		end
	end
	local p, r, s = a.pos, a.rotDeg, a.scale
	return p[1], p[2], p[3], r[1], r[2], r[3], s[1], s[2], s[3], a.fade
end
HatchSequence.sample = sample

-- Studio-only event log (seqDebug {log = true}): marker / beat / sound / effect times for the timing checks
local function dbgLog(what: string)
	local L = IS_STUDIO and HatchSequence.debug.log
	if type(L) == "table" and #L < 600 then
		table.insert(L, { os.clock(), what })
	end
end

-- guarded module calls -----------------------------------------------------------------------------------------
local function call(modName: string, fnName: string, ...)
	if IS_STUDIO and fnName == "play" and HatchSequence.debug.log then
		dbgLog(string.lower(modName) .. ":" .. tostring((...)))
	end
	local m = mods[modName]
	local f = m and m[fnName]
	if type(f) ~= "function" then
		return
	end
	local ok, res = pcall(f, ...)
	if not ok then
		warn("[HAC] HatchSequence:", modName .. "." .. fnName, res)
		return nil
	end
	return res
end

-- "sprout_ShellTop" / "ShellTop" -> "ShellTop"
local function pieceKey(name: string): string
	return string.match(name, "([^_]+)$") or name
end
HatchSequence.pieceKey = pieceKey

local function partsOf(inst: Instance): { BasePart }
	local list = {}
	if inst:IsA("BasePart") then
		table.insert(list, inst)
	end
	for _, d in inst:GetDescendants() do
		if d:IsA("BasePart") then
			table.insert(list, d)
		end
	end
	return list
end

-- pieces --------------------------------------------------------------------------------------------------------
-- A piece = parts posed together about an authored pivot. Each part keeps its rest offset from that pivot (in the
-- sequence frame), so Parts, Models of parts and meshes whose vertices carry their own offsets all work.
-- realPivot (sequence-frame space) = where this asset's piece really pivots (shards: their own centroid); the track's
-- motion is applied as an offset from the authored proxy pivot, so a differently placed chunk does not orbit.
local function newPiece(name: string, frame: CFrame, parts: { BasePart }, record: boolean, realPivot: Vector3?)
	local pv = Data.pieces[name] and Data.pieces[name].pivot or { 0, 0, 0 }
	local authored = Vector3.new(pv[1], pv[2], pv[3])
	local real = realPivot or authored
	local pivotCF = frame * CFrame.new(real)
	local piece = { name = name, parts = {}, sx = 1, sy = 1, sz = 1, fade = nil, offset = real - authored }
	for _, p in parts do
		local rel = pivotCF:ToObjectSpace(p.CFrame)
		local rot = rel - rel.Position
		local mesh = p:FindFirstChildOfClass("SpecialMesh")
		local e = {
			part = p,
			relPos = rel.Position,
			relRot = rot,
			ax = rot.XVector,
			ay = rot.YVector,
			az = rot.ZVector,
			mesh = mesh,
			meshBase = mesh and mesh.Scale,
			sizeBase = (not mesh) and p.Size or nil,
		}
		if record then
			e.cf0, e.ltm0, e.size0 = p.CFrame, p.LocalTransparencyModifier, p.Size
		end
		table.insert(piece.parts, e)
	end
	return piece
end

-- a shell piece's own pivot, when the asset says where it is: a Vector3 attribute "Pivot" (egg space), or its pivot
-- (Model WorldPivot / Part PivotOffset, as studio/ImportEggs.luau sets them to the manifest centroid) when that is away
-- from the egg origin. Otherwise nil (use the authored pivot).
local function realPivotFor(child: Instance, frame: CFrame, eggOrigin: CFrame): Vector3?
	local attr = child:GetAttribute("Pivot")
	if typeof(attr) == "Vector3" then
		return frame:PointToObjectSpace(eggOrigin:PointToWorldSpace(attr))
	end
	local pos: Vector3? = nil
	if child:IsA("PVInstance") then
		pos = (child :: any):GetPivot().Position
	end
	if pos then
		local local_ = frame:PointToObjectSpace(pos)
		if local_.Magnitude > 0.05 then -- a pivot on the egg origin is the importer's default, not a centroid
			return local_
		end
	end
	return nil
end

local function axisScale(a: Vector3, sx: number, sy: number, sz: number): number
	return Vector3.new(a.X * sx, a.Y * sy, a.Z * sz).Magnitude
end

local function posePiece(seq, piece, px, py, pz, rx, ry, rz, sx, sy, sz, fade)
	local o = piece.offset
	local pivot = seq.frame * CFrame.new(px + o.X, py + o.Y, pz + o.Z) * CFrame.Angles(math.rad(rx), math.rad(ry), math.rad(rz))
	local rescale = sx ~= piece.sx or sy ~= piece.sy or sz ~= piece.sz
	local refade = fade ~= piece.fade
	piece.sx, piece.sy, piece.sz, piece.fade = sx, sy, sz, fade
	local bp, bc = seq.bulkParts, seq.bulkCFs
	for _, e in piece.parts do
		local p = e.part
		local r = e.relPos
		table.insert(bp, p)
		table.insert(bc, pivot * CFrame.new(r.X * sx, r.Y * sy, r.Z * sz) * e.relRot)
		if rescale then
			local lx, ly, lz = axisScale(e.ax, sx, sy, sz), axisScale(e.ay, sx, sy, sz), axisScale(e.az, sx, sy, sz)
			if e.mesh then
				local b = e.meshBase
				e.mesh.Scale = Vector3.new(b.X * lx, b.Y * ly, b.Z * lz)
			elseif e.sizeBase then
				local b = e.sizeBase
				p.Size = Vector3.new(math.max(b.X * lx, 0.001), math.max(b.Y * ly, 0.001), math.max(b.Z * lz, 0.001))
			end
		end
		if refade then
			p.LocalTransparencyModifier = fade
		end
	end
end

local function restorePiece(piece)
	local bp, bc = {}, {}
	for _, e in piece.parts do
		local p = e.part
		if e.cf0 and p.Parent then
			table.insert(bp, p)
			table.insert(bc, e.cf0)
			p.LocalTransparencyModifier = e.ltm0
			if e.mesh then
				e.mesh.Scale = e.meshBase
			elseif e.sizeBase then
				p.Size = e.size0
			end
		end
	end
	if #bp > 0 then
		Workspace:BulkMoveTo(bp, bc, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

local function hidePiece(piece)
	for _, e in piece.parts do
		if e.part.Parent then
			e.part.LocalTransparencyModifier = 1
		end
	end
end

-- state -----------------------------------------------------------------------------------------------------------
local active = {} -- [cradle Model] = seq
local order = {} -- seqs in start order
local stepConn: RBXScriptConnection? = nil
local inputConn: RBXScriptConnection? = nil
local charConn: RBXScriptConnection? = nil

local finish -- forward
local step -- forward

local function countActive(): number
	return #order
end
HatchSequence.count = countActive

local function ensureLoop()
	if stepConn or #order == 0 then
		return
	end
	stepConn = RunService.RenderStepped:Connect(function(dt)
		if IS_STUDIO and HatchSequence.debug.stall then
			return -- Studio watchdog test: the loop runs but no sequence steps
		end
		for _, seq in table.clone(order) do
			if not seq.done then
				local ok, err = pcall(step, seq, math.min(dt, HatchSequence.MAX_DT))
				if not ok then
					warn("[HAC] HatchSequence step error:", err)
					pcall(finish, seq, "error")
				end
			end
		end
		if #order == 0 and stepConn then
			stepConn:Disconnect()
			stepConn = nil
		end
	end)
end

local function cameraDistance(pos: Vector3): number
	local cam = Workspace.CurrentCamera
	return if cam then (cam.CFrame.Position - pos).Magnitude else 0
end

local function sequenceFrame(anchorPos: Vector3): CFrame
	-- -Z faces the camera (horizontal), so "back" (+Z) is away from the viewer; fixed for the whole sequence
	local cam = Workspace.CurrentCamera
	if cam then
		local d = cam.CFrame.Position - anchorPos
		d = Vector3.new(d.X, 0, d.Z)
		if d.Magnitude > 0.01 then
			return CFrame.lookAt(anchorPos, anchorPos + d.Unit)
		end
	end
	return CFrame.new(anchorPos)
end

-- card ------------------------------------------------------------------------------------------------------------
local function showCard(seq, interrupted: boolean)
	if seq.cardShown or seq.ctx.observer or not seq.result then
		return
	end
	seq.cardShown = true
	local info = {
		variant = seq.variantName,
		skipped = seq.skipped == true,
		interrupted = interrupted,
		cardAt = seq.data.markers.card,
		elapsed = os.clock() - seq.started,
	}
	local cb = seq.ctx.onCard
	if cb then
		local ok, err = pcall(cb, seq.result, info)
		if not ok then
			warn("[HAC] HatchSequence onCard:", err)
		end
	else
		call("Hud", "showReveal", seq.result, info)
	end
end

-- variant + miniature ----------------------------------------------------------------------------------------------
local function setVariant(seq, name: string)
	while not Data.variants[name] and VARIANT_FALLBACK[name] do
		name = VARIANT_FALLBACK[name]
	end
	seq.variantName = name
	seq.data = Data.variants[name] or Data.variants.common
end

-- The building's plot render scale (worker 8 may scale the art at render time: Grid.renderScale(id) / Grid.artScale(id)
-- or a constant Grid.RENDER_SCALE / ART_SCALE, relative to Assets.Buildings). 1 when the grid has none. Never assumes
-- an 8-stud cell.
local gridMod: any = nil
local function loadGrid(): any
	if gridMod == nil then
		gridMod = false
		pcall(function()
			local hac = ReplicatedStorage:FindFirstChild("HAC")
			local shared = hac and hac:FindFirstChild("Shared")
			local g = shared and shared:FindFirstChild("Grid")
			if g then
				gridMod = require(g)
			end
		end)
	end
	return if type(gridMod) == "table" then gridMod else nil
end

-- the mode's uniform art scale (Grid.ART_SCALE: B 0.75, else 1): scales the miniature height cap
local function gridArtScale(): number
	local g = loadGrid()
	local n = g and tonumber(g.ART_SCALE)
	return if n then math.clamp(n, 0.3, 2) else 1
end

-- `model` (optional): an UNSCALED clone of the Assets.Buildings template; with it the factor is exactly what
-- PlotService.prepareModel gives the same building on the plot (Grid.artFactor, the mode-A per-model fit)
local function renderScale(id: string?, model: Model?): number
	local g = loadGrid()
	if g == nil then
		return 1
	end
	if model and type(g.artFactor) == "function" then
		local def: any = nil
		pcall(function()
			local hac = ReplicatedStorage:FindFirstChild("HAC")
			local shared = hac and hac:FindFirstChild("Shared")
			local b = shared and shared:FindFirstChild("Buildings")
			local B: any = if b and b:IsA("ModuleScript") then require(b) else nil
			def = B and B.byId and B.byId[id or ""]
		end)
		local ok, v = pcall(g.artFactor, model, "building", def and def.maxHeight)
		if ok and tonumber(v) then
			return math.clamp(tonumber(v) :: number, 0.3, 2)
		end
	end
	local f = g.renderScale or g.artScale
	if type(f) == "function" then
		local ok, v = pcall(f, id)
		if ok and tonumber(v) then
			return math.clamp(tonumber(v) :: number, 0.3, 2)
		end
	end
	local n = tonumber(g.RENDER_SCALE or g.ART_SCALE)
	return if n then math.clamp(n, 0.3, 2) else 1
end
HatchSequence.renderScale = renderScale
HatchSequence.gridArtScale = gridArtScale

-- M10 (A31, R-H12): the presentation silhouette wears the game's own rarity colour, from the source the reveal card
-- uses (UI.RARITY[rarity].color -> UI.familyColor); warm gold only if UI cannot be loaded
local uiMod: any = nil
local function loadUI(): any
	if uiMod == nil then
		uiMod = false
		pcall(function()
			uiMod = require(script.Parent:FindFirstChild("UI") :: any)
		end)
	end
	return if type(uiMod) == "table" then uiMod else nil
end

local function rarityColor(rarity: string?): Color3
	local ok, c = pcall(function()
		local UI = loadUI()
		return UI.familyColor((UI.RARITY[rarity or ""] or UI.RARITY.Common).color)
	end)
	return if ok and typeof(c) == "Color3" then c else Color3.fromRGB(255, 184, 56)
end

local function buildMiniature(seq)
	local r = seq.result
	local assets = ReplicatedStorage:FindFirstChild("HAC")
	assets = assets and assets:FindFirstChild("Assets")
	local folder = assets and assets:FindFirstChild("Buildings")
	local src = r and folder and folder:FindFirstChild(r.buildingId)
	if not (src and src:IsA("Model")) then
		return
	end
	local m = src:Clone()
	m.Name = "HatchMini_" .. tostring(r.buildingId)
	m:SetAttribute("HAC_Miniature", true) -- Signature never plays on it; its Anim parts simply stay at rest (= finished)
	for _, n in STAGE_PARTS do -- a fresh building has no star stages
		local node = m:FindFirstChild(n, true)
		if node then
			for _, p in partsOf(node) do
				p.Transparency = 1
			end
		end
	end
	for _, d in m:GetDescendants() do
		if d:IsA("BasePart") then
			if d:GetAttribute("StarStage") ~= nil then
				d.Transparency = 1 -- themed lit Anim parts are star-stage lights too
			end
			d.Anchored, d.CanCollide, d.CanQuery, d.CanTouch = true, false, false, false
			d.LocalTransparencyModifier = 1
		elseif d:IsA("Script") or d:IsA("LocalScript") then
			d:Destroy()
		end
	end
	-- art front (-Z) toward the camera; placeholder blocks are built front = +Z (PlotService turns only the art), so
	-- they turn half a circle to face the camera too
	local yaw = if m:GetAttribute("Placeholder") == true then CFrame.Angles(0, math.pi, 0) else CFrame.identity
	m:PivotTo(seq.frame * yaw)
	-- bounding-box bottom on the anchor, sunk a little into the nest (the asset pivots sit 0.1 - 0.6 above the bottom)
	local bb, size = m:GetBoundingBox()
	local bottom = bb.Position.Y - size.Y / 2
	m:PivotTo(CFrame.new(0, seq.frame.Position.Y - bottom - MINI_SINK, 0) * m:GetPivot())
	-- the authored track settles at 55% of the building AS RENDERED ON THE PLOT (its render scale, worker 8); tall
	-- buildings are scaled down further so the miniature stays about cradle-sized
	-- (the clone is unscaled here: Grid.artFactor on it = the factor PlotService.prepareModel gives the plot copy)
	local rs = renderScale(r.buildingId, m)
	local pres = seq.data.present -- M10: Legendary presents at up to present.maxHeight (8) studs, the others 5
	local maxH = (pres and tonumber(pres.maxHeight) or MINI_MAX_HEIGHT) * gridArtScale() -- Grid.ART_SCALE: 5 studs at 8-stud cells, 3.75 in B
	seq.miniK = math.max(math.min(rs, maxH / math.max(0.55 * size.Y, 0.01)), MINI_MIN_SCALE)
	seq.miniH = 0.55 * seq.miniK * size.Y
	seq.miniW = 0.55 * seq.miniK * math.max(size.X, size.Z)
	seq.mini = m
	seq.outline = call("Fx", "outline", m, seq.frame, r.buildingId) -- M11 (B21): native-size silhouette for the tier modules
	seq.miniPiece = newPiece("Building", seq.frame, partsOf(m), false)
	seq.pieces.Building = seq.miniPiece
end

local function lockResult(seq)
	if seq.locked or not seq.result then
		return
	end
	seq.locked = true
	if not seq.reduced then
		local style = RARITY_STYLE[seq.result.rarity or ""]
		setVariant(seq, style and style.variant or "common")
	end
	local ok, err = pcall(buildMiniature, seq)
	if not ok then
		warn("[HAC] HatchSequence miniature:", err)
	end
end

-- the hatch's rarity sound, exactly once (M10): at its marker, or when a skip / interruption jumped over that marker
local function raritySound(seq)
	if seq.raritySfx or seq.ctx.observer or not seq.result then
		return
	end
	seq.raritySfx = true
	local rarity = seq.result.rarity
	local style = RARITY_STYLE[rarity or ""]
	local snd = style and (if style.soundAtPop then style.pop else style.sound)
	if snd then
		call("Sfx", "play", snd, { family = seq.ctx.family, rarity = rarity })
	end
end

-- M10 (A31, R-H12): the presented building steps sideways out from behind the player's own avatar, as seen from the
-- camera now (the camera is never moved). -> sequence-frame x shift at the presentation height; 0 when the avatar is
-- not between the camera and the nest or does not reach up into the building; at most PRESENT_SHIFT_MAX studs.
local PRESENT_SHIFT_MAX = 3
local function presentShift(seq, presentY: number, width: number?): number -- M13P3 B61: width (else seq.miniW)
	local ch = player and player.Character
	local cam = Workspace.CurrentCamera
	local miniW = width or seq.miniW
	if not (ch and cam and miniW) then
		return 0
	end
	local f = seq.frame
	local c = f:PointToObjectSpace(cam.CFrame.Position) -- frame -Z faces the camera: the camera has z < 0
	local acf, asize = ch:GetBoundingBox()
	local a = f:PointToObjectSpace(acf.Position)
	if not (c.Z < a.Z and a.Z < -0.5) then
		return 0
	end
	local k = -c.Z / (a.Z - c.Z) -- avatar plane -> nest plane, from the camera
	local r = math.max(asize.X, asize.Z) / 2
	local p1, p2 = c.X + (a.X - r - c.X) * k, c.X + (a.X + r - c.X) * k
	local top = c.Y + (a.Y + asize.Y / 2 - c.Y) * k
	local bw, m = miniW / 2, 0.3
	if top <= presentY - MINI_SINK or p2 + m <= -bw or p1 - m >= bw then
		return 0
	end
	local left, right = p1 - bw - m, p2 + bw + m
	local s = if math.abs(left) < math.abs(right) then left else right
	return math.clamp(s, -PRESENT_SHIFT_MAX, PRESENT_SHIFT_MAX)
end

-- seq.buildup = the name of the build-up cue this sequence started (false once it has run out or was stopped)
local function stopBuildup(seq)
	if seq.buildup then
		local cue = seq.buildup
		seq.buildup = false
		call("Sfx", "stop", cue)
	end
end

-- M11 (B20) restore list ---------------------------------------------------------------------------------------------
-- kind: "highlight" | "sound" | "fx" | "camera" | "screen" | "windows" | "budget" (runRestore(seq, kind) runs one kind)
local function addRestore(seq, kind: string, fn: () -> ())
	table.insert(seq.restore, { kind = kind, fn = fn })
end

local function runRestore(seq, kind: string?)
	local list = seq.restore
	for i = #list, 1, -1 do
		local e = list[i]
		if e and (kind == nil or e.kind == kind) then
			table.remove(list, i)
			local ok, err = pcall(e.fn)
			if not ok then
				warn("[HAC] HatchSequence restore (" .. e.kind .. "):", err)
			end
		end
	end
end
HatchSequence.runRestore = runRestore

-- M13P3 B65 shared stage (ruling R11-39) -------------------------------------------------------------------------------
-- ONE stage for the player's own big hatches: the avatar and the plot's sign and entrance post hidden or ghosted (this
-- player's view only: LocalTransparencyModifier, SurfaceGui.Enabled). One owner at a time; each value is saved ONCE, the
-- first time the owner touches it, and written back when the owner releases (its "camera" restore entry: the hand-back
-- and every exit). A sequence that finds the stage held plays without staging (two big hatches at once used to save
-- each other's faded values: R11-39, S-2).
local stage = { owner = nil :: any, saved = {} :: { [any]: any } }
local function stageRelease(seq): boolean
	if stage.owner ~= seq or seq == nil then
		return false
	end
	stage.owner = nil
	for x, v0 in stage.saved do
		if x.Parent then
			if type(v0) == "boolean" then
				x.Enabled = v0
			else
				x.LocalTransparencyModifier = v0
			end
		end
	end
	table.clear(stage.saved)
	return true
end
local function stageClaim(seq): boolean
	if stage.owner ~= nil then
		return stage.owner == seq
	end
	stage.owner = seq
	addRestore(seq, "camera", function()
		stageRelease(seq)
	end)
	return true
end
-- v: a number = LocalTransparencyModifier, a boolean = Enabled (SurfaceGui); ignored unless seq owns the stage
local function stageSet(seq, x, v)
	if stage.owner ~= seq or seq == nil then
		return
	end
	local flag = type(v) == "boolean"
	if stage.saved[x] == nil then
		stage.saved[x] = if flag then x.Enabled else x.LocalTransparencyModifier
	end
	if flag then
		x.Enabled = v
	else
		x.LocalTransparencyModifier = v
	end
end
HatchSequence._stage = { claim = stageClaim, release = stageRelease, set = stageSet, state = stage } -- SharedSpec

local SPECTACLE_KINDS = { "windows", "screen", "camera", "budget" }
local function dropSpectacle(seq)
	seq.spectacleOff = true
	for _, k in SPECTACLE_KINDS do
		runRestore(seq, k)
	end
end

-- "Less motion" switched on, the avatar gone away (visit, plot change), dying or being removed while a sequence has
-- spectacle: the camera / screen / windows / budget go back now, and the sequence skips to its card (the skip runs the
-- rest of the list on its next step)
local function abandonSpectacle(seq)
	if not seq.spectacle then
		return -- an ordinary sequence (Common .. Legendary) keeps its M10 behaviour
	end
	dropSpectacle(seq)
	if seq.handle and not seq.done then
		seq.handle:skip()
	end
end

-- camera takeover -------------------------------------------------------------------------------------------------------
local TAKEOVER_TIERS = { Mythic = true, Celestial = true }
local FOV_MIN, FOV_MAX = 60, 75 -- docs/M11_CONTRACT.md section 2 (tightened from 50)
local BLEND_MIN = 0.4 -- seconds: shortest blend in / out
local WATCH_STALL, WATCH_OVER = 0.6, 2 -- watchdog: no step for 0.6 s, or the takeover outlives card + 2 s
local AWAY_DIST = 60 -- studs: the avatar this far from the cradle (visit, plot change) hands the camera back
local CAM_RADIUS = 0.5 -- spherecast radius for the obstruction check
local camOwner = nil -- the one sequence holding the camera

local function subjectPos(subject: Instance?): Vector3?
	if subject and subject.Parent then
		if subject:IsA("Humanoid") then
			local r = subject.RootPart
			return r and r.Position
		elseif subject:IsA("BasePart") then
			return subject.Position
		elseif subject:IsA("Model") then
			return subject:GetPivot().Position
		end
	end
	return nil
end

-- the saved subject, or the new character's Humanoid after a respawn
local function liveSubject(c): Instance?
	local s = c.subject
	if s and s.Parent then
		return s
	end
	local ch = player and player.Character
	return ch and ch:FindFirstChildOfClass("Humanoid")
end

-- the player's own view now: the saved rotation and distance around the (live) subject, so it follows a walking avatar
local function playerView(c): (CFrame, Vector3)
	local sp = subjectPos(liveSubject(c))
	local focus = if sp then sp + c.focusOff else c.focus0
	return CFrame.new(focus) * c.rot * CFrame.new(0, 0, c.dist), focus
end

local function restoreCamera(seq)
	local c = seq.cam
	if not c or c.restored then
		return
	end
	c.restored = true
	if c.watch then
		c.watch:Disconnect()
		c.watch = nil
	end
	if c.died then
		c.died:Disconnect()
		c.died = nil
	end
	if camOwner == seq then
		camOwner = nil
	end
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local cf, focus = playerView(c)
	cam.CFrame = cf
	cam.Focus = CFrame.new(focus)
	cam.FieldOfView = c.fov
	local subj = liveSubject(c)
	if subj then
		cam.CameraSubject = subj
	end
	cam.CameraType = c.type
end

-- keys: { t, pos: Vector3, look: Vector3, fov, ease } in sequence time / the sequence frame
local function sampleCam(keys, t: number): (Vector3, Vector3, number)
	local n = #keys
	if t > keys[1].t then
		for i = 1, n - 1 do
			local a, b = keys[i], keys[i + 1]
			if t < b.t then
				local e = (EASE[a.ease] or EASE.linear)((t - a.t) / math.max(b.t - a.t, 1e-6))
				return a.pos:Lerp(b.pos, e), a.look:Lerp(b.look, e), a.fov + (b.fov - a.fov) * e
			end
		end
		local z = keys[n]
		return z.pos, z.look, z.fov
	end
	local a = keys[1]
	return a.pos, a.look, a.fov
end
HatchSequence.sampleCam = sampleCam

-- the Studio test track (seqDebug dummyTakeover): push in, quarter orbit to the left, pull back up; 4 s from `charge`,
-- squeezed into charge..card when a variant is shorter. Heights stay above the avatar's head.
local function dummyTrack(seq)
	local m = seq.data.markers
	local from = m.charge
	local w = math.min(4, m.card - from)
	local function k(u, x, y, z, fov)
		return { t = from + u * w, pos = Vector3.new(x, y, z), look = Vector3.new(0, 2.5, 0), fov = fov, ease = "sine_inout" }
	end
	return {
		from = from, to = from + w, blendIn = math.max(BLEND_MIN, 0.15 * w), blendOut = math.max(BLEND_MIN, 0.15 * w),
		keys = { k(0, 0, 6.5, -13, 70), k(0.3, 0, 6, -8, 64), k(0.475, -5.7, 6, -5.7, 64), k(0.65, -8, 6.5, 0, 64), k(1, -12, 10, -9, 72) },
	}
end

local function takeCamera(seq, tk)
	local cam = Workspace.CurrentCamera
	if not cam or camOwner or seq.cam then
		return
	end
	local c = {
		type = cam.CameraType, subject = cam.CameraSubject, fov = cam.FieldOfView, focus0 = cam.Focus.Position,
		rot = cam.CFrame.Rotation, dist = (cam.CFrame.Position - cam.Focus.Position).Magnitude, tk = tk,
		t0 = os.clock(), lastStep = os.clock(), allow = math.huge, shortened = 0,
	}
	local sp = subjectPos(c.subject)
	c.focusOff = if sp then cam.Focus.Position - sp else Vector3.zero
	-- obstruction ignores every avatar, this cradle and egg, and the Fx folder (the miniature has CanQuery off)
	local excl = { seq.ctx.cradle, seq.ctx.eggModel }
	for _, pl in Players:GetPlayers() do
		if pl.Character then
			table.insert(excl, pl.Character)
		end
	end
	local fxRoot = Workspace:FindFirstChild("HAC_Fx")
	if fxRoot then
		table.insert(excl, fxRoot)
	end
	c.excl = excl
	c.params = RaycastParams.new()
	c.params.FilterType = Enum.RaycastFilterType.Exclude
	c.params.FilterDescendantsInstances = excl
	seq.cam = c
	camOwner = seq
	addRestore(seq, "camera", function()
		restoreCamera(seq)
	end)
	cam.CameraType = Enum.CameraType.Scriptable
	-- the avatar dying (reset) hands the camera back at once; its removal (respawn) is handled in ensureInput
	if c.subject and c.subject:IsA("Humanoid") then
		c.died = (c.subject :: Humanoid).Died:Connect(function()
			abandonSpectacle(seq)
		end)
	end
	c.watch = RunService.Heartbeat:Connect(function()
		if c.restored then
			if c.watch then
				c.watch:Disconnect()
				c.watch = nil
			end
			return
		end
		local now = os.clock()
		local dbg = HatchSequence.debug
		local slowed = IS_STUDIO and (dbg.freezeAt ~= nil or (tonumber(dbg.timeScale) or 1) ~= 1)
		if slowed then
			c.t0 += now - (c.lastWatch or now) -- Studio capture aids: frozen / slowed time does not count
		end
		c.lastWatch = now
		local stalled = now - c.lastStep > WATCH_STALL
		local over = not slowed and now - c.t0 > seq.data.markers.card + WATCH_OVER
		if stalled or over then
			warn("[HAC] HatchSequence watchdog: " .. (if stalled then "no step" else "too long") .. ", restoring")
			seq.spectacleOff = true
			seq.watchdog = if stalled then "stall" else "over"
			runRestore(seq)
		end
	end)
end

-- spherecast from the look target out to the wanted camera spot; transparent parts are skipped. Snaps in at once, eases
-- back out (12 studs/s), never closer than 1 stud.
local function unblocked(c, from: Vector3, to: Vector3, dt: number): Vector3
	local dir = to - from
	local len = dir.Magnitude
	if len < 0.05 then
		return to
	end
	local unit = dir / len
	local hitLen = len
	for _ = 1, 4 do
		local r = Workspace:Spherecast(from, CAM_RADIUS, unit * len, c.params)
		if not r then
			break
		end
		local inst = r.Instance
		-- M11 (B23): also parts faded for this player only (LocalTransparencyModifier: the Celestial stage fades the
		-- plot's own sign and entrance post, Q5 N1), which otherwise shortened the camera at the middle cradles
		-- Q4 B-1: a part ghosted for this player counts from 0.5 (Mythic ghosts the post to 0.85, which still pulled the camera in)
		if inst:IsA("BasePart") and (inst.Transparency >= 0.95 or inst.LocalTransparencyModifier >= 0.5) and not inst:IsA("Terrain") then
			table.insert(c.excl, inst)
			c.params.FilterDescendantsInstances = c.excl
		else
			hitLen = r.Distance
			c.lastHit = inst:GetFullName() -- debugInfo
			break
		end
	end
	local want = if hitLen < len then math.max(hitLen - CAM_RADIUS, 1) else len
	-- snap in at once; ease back out over about 0.3 s, then no limit at all (allow = huge: the track is followed exactly)
	if hitLen < len and want < c.allow then
		c.allow = want
	elseif c.allow < math.huge then
		c.allow += math.max(want - c.allow, 1) * math.min(dt / 0.3, 1)
		if hitLen >= len and c.allow >= len then
			c.allow = math.huge
		end
	end
	local use = math.min(len, c.allow)
	if use < len - 0.05 then
		c.shortened += 1
	end
	return from + unit * use
end

-- never inside the player's own avatar: a spot inside its box (+1 stud) is lifted over its head; the lift fades out over
-- a further half box around it, so a path passing the avatar rises and falls smoothly instead of jumping
local function aboveAvatar(pos: Vector3): Vector3
	local ch = player and player.Character
	if not ch then
		return pos
	end
	local acf, size = ch:GetBoundingBox()
	local l = acf:PointToObjectSpace(pos)
	local hx, hy, hz = size.X / 2 + 1, size.Y / 2 + 1, size.Z / 2 + 1
	if l.Y >= hy or l.Y <= -hy then
		return pos
	end
	local u = math.clamp((1.5 - math.max(math.abs(l.X) / hx, math.abs(l.Z) / hz)) / 0.5, 0, 1)
	if u <= 0 then
		return pos
	end
	u = u * u * (3 - 2 * u)
	return acf:PointToWorldSpace(Vector3.new(l.X, l.Y + (hy - l.Y) * u, l.Z))
end

local function updateCamera(seq, dt: number)
	local c = seq.cam
	if not c or c.restored then
		return
	end
	c.lastStep = os.clock()
	local cam = Workspace.CurrentCamera
	local tk = c.tk
	local t = seq.t
	if not cam or t >= tk.to then
		runRestore(seq, "camera") -- the blend-out has ended: hand back exactly
		return
	end
	local w = 1
	if t < tk.from + tk.blendIn then
		w = math.clamp((t - tk.from) / tk.blendIn, 0, 1)
	elseif t > tk.to - tk.blendOut then
		w = math.clamp((tk.to - t) / tk.blendOut, 0, 1)
	end
	w = w * w * (3 - 2 * w) -- smoothstep (schema 3.8)
	local pcf, pfocus = playerView(c)
	local kp, kl, kf = sampleCam(tk.keys, t)
	local f = seq.frame
	local look = pfocus:Lerp(f:PointToWorldSpace(kl), w)
	local pos = pcf.Position:Lerp(f:PointToWorldSpace(kp), w)
	pos = aboveAvatar(unblocked(c, look, aboveAvatar(pos), dt)) -- again after the pull-in: a shortened camera could land inside the avatar (Q4 B-1)
	local fov = c.fov + (math.clamp(kf, FOV_MIN, FOV_MAX) - c.fov) * w
	cam.CFrame = CFrame.lookAt(pos, look) -- world up: never any roll
	cam.Focus = CFrame.new(look)
	cam.FieldOfView = fov
	c.w = w
end

-- screen: a ColorCorrectionEffect under the camera (only this player sees it), created by the sequence and destroyed on
-- restore; never Lighting.ClockTime, never Bloom, never an existing effect. spec = { at, up, downAt, down, brightness,
-- contrast, saturation, tint } in sequence time; ramps are at least 0.15 s.
local function screenRamp(seq, spec)
	if seq.reduced or seq.ctx.observer or seq.spectacleOff then
		return
	end
	spec.up = math.max(tonumber(spec.up) or 0.5, 0.15)
	spec.down = math.max(tonumber(spec.down) or 0.5, 0.15)
	seq.dusk = spec
end

local WHITE = Color3.new(1, 1, 1)
local function duskFrame(seq)
	local s = seq.dusk
	if not s then
		return
	end
	local t = seq.t
	if t >= s.downAt + s.down then
		runRestore(seq, "screen")
		seq.dusk = nil
		return
	end
	local w = math.clamp((t - s.at) / s.up, 0, 1)
	if t > s.downAt then
		w = math.min(w, 1 - math.clamp((t - s.downAt) / s.down, 0, 1))
	end
	local cc = seq.cc
	if not cc then
		local cam = Workspace.CurrentCamera
		if w <= 0 or not cam then
			return
		end
		cc = Instance.new("ColorCorrectionEffect")
		cc.Name = "HatchDusk"
		seq.cc = cc
		addRestore(seq, "screen", function()
			seq.dusk = nil
			local x = seq.cc
			seq.cc = nil
			if x then
				x:Destroy()
			end
		end)
		cc.Parent = cam
	end
	local e = w -- linear ramps (schema 3.9)
	cc.Brightness = (tonumber(s.brightness) or 0) * e
	cc.Contrast = (tonumber(s.contrast) or 0) * e
	cc.Saturation = (tonumber(s.saturation) or 0) * e
	cc.TintColor = WHITE:Lerp(if typeof(s.tint) == "Color3" then s.tint else WHITE, e)
end

-- windows: World.windowPulse(opts) belongs to the world lane; a no-op until it exists. A returned function is its undo.
local function windowPulse(seq, opts)
	if seq.reduced or seq.ctx.observer or seq.spectacleOff then
		return
	end
	local ok, stop = pcall(function()
		local W = require(script.Parent:FindFirstChild("World") :: any)
		if type(W) == "table" and type(W.windowPulse) == "function" then
			return W.windowPulse(opts)
		end
		return nil
	end)
	if not ok then
		warn("[HAC] HatchSequence windowPulse:", stop)
	elseif type(stop) == "function" then
		addRestore(seq, "windows", stop)
	end
end

-- at `charge` (the reply is in): the player's own Mythic / Celestial (or the Studio dummy) gets the Fx showcase budget
-- and, when it has a camera track, the takeover
local function startSpectacle(seq, rarity: string?)
	if seq.reduced or seq.ctx.observer or seq.spectacleOff then
		return
	end
	if not (TAKEOVER_TIERS[rarity or ""] or seq.dummy) then
		return
	end
	local ui = loadUI()
	if ui and ui.Motion and ui.Motion.reduced then
		return -- "Less motion" was switched on after the tap
	end
	seq.spectacle = true
	if call("Fx", "showcase", seq, true) ~= nil then
		addRestore(seq, "budget", function()
			call("Fx", "showcase", seq, false)
		end)
	end
	-- per-variant data (docs/m11/HATCH_DATA_SCHEMA.md 3.8 - 3.10); the Studio dummy replaces all three
	local d = seq.data
	if seq.dummy then
		local tk = dummyTrack(seq)
		takeCamera(seq, tk)
		local from, w = tk.from, tk.to - tk.from
		screenRamp(seq, {
			at = from + 0.1 * w, up = 0.2 * w, downAt = tk.to - 0.3 * w, down = 0.25 * w,
			brightness = -0.08, contrast = 0.05, saturation = -0.25, tint = Color3.fromRGB(205, 215, 255),
		})
		seq.windows = { kind = "flare", t = from + 0.3 * w, ramp = 0.2, hold = 0.3 * w, fade = 0.3 } -- a no-op until World has windowPulse
		return
	end
	local to = d.takeover
	if type(to) == "table" and type(d.camera) == "table" and #d.camera > 0 then
		local keys = {}
		for _, k in d.camera do
			table.insert(keys, {
				t = k.t, pos = Vector3.new(k.pos[1], k.pos[2], k.pos[3]), look = Vector3.new(k.look[1], k.look[2], k.look[3]),
				fov = k.fov, ease = k.ease,
			})
		end
		takeCamera(seq, {
			from = to.t0, to = math.min(to.t1 + to.blendOut, d.markers.card), keys = keys,
			blendIn = math.max(to.blendIn, BLEND_MIN), blendOut = math.max(to.blendOut, 0.01),
		})
	end
	local dk = type(d.screen) == "table" and d.screen.dusk
	if type(dk) == "table" then
		local tint = dk.tint
		screenRamp(seq, {
			at = dk.t0, up = dk.t1 - dk.t0, downAt = dk.t2, down = dk.t3 - dk.t2,
			brightness = dk.brightness, contrast = dk.contrast, saturation = dk.saturation,
			tint = if type(tint) == "table" then Color3.new(tint[1], tint[2], tint[3]) else nil,
		})
	end
	if type(d.windows) == "table" then
		seq.windows = table.clone(d.windows)
	end
end

-- every frame while the sequence has spectacle: "Less motion" or the avatar gone away drops it; else camera + screen
local function spectacleFrame(seq, dt: number)
	if not (seq.cam or seq.dusk or seq.windows) or seq.spectacleOff then
		return
	end
	local ui = loadUI()
	local c = seq.cam
	local sp = subjectPos(if c then liveSubject(c) else (player and player.Character and player.Character:FindFirstChildOfClass("Humanoid")))
	if (ui and ui.Motion and ui.Motion.reduced) or (sp and (sp - seq.frame.Position).Magnitude > AWAY_DIST) then
		abandonSpectacle(seq)
		return
	end
	updateCamera(seq, dt)
	duskFrame(seq)
	local wv = seq.windows
	if wv and seq.t >= (tonumber(wv.t0) or tonumber(wv.t) or 0) then
		seq.windows = nil
		-- opts = the variant's `windows` table (sequence times) + origin (the nest) + now (its sequence time) + token
		wv.origin, wv.now, wv.token = seq.frame.Position, seq.t, seq
		windowPulse(seq, wv)
	end
end

-- M11 (B21) tier modules (contract in the header) ------------------------------------------------------------------------
local TIER_MODULES = { Mythic = "HatchTierMythic", Celestial = "HatchTierCelestial",
	["void:Legendary"] = "HatchTierVoid" } -- M13P3 B61: "<eggType>:<rarity>" keys (an egg's own reveal; no spectacle)
local tierCache = {}
local function tierModule(rarity: string?): any
	local name = TIER_MODULES[rarity or ""]
	if not name then
		return nil
	end
	if tierCache[name] == nil then
		tierCache[name] = false
		local ok, m = pcall(function()
			return require(script.Parent:FindFirstChild(name) :: any)
		end)
		if ok and type(m) == "table" then
			tierCache[name] = m
		else
			warn("[HAC] HatchSequence tier module " .. name .. ":", m)
		end
	end
	return tierCache[name] or nil
end

-- the variant's timed beats (schema 3.2, 3.11 - 3.14), sorted
local function beatList(d, extra: any?): { any }
	local list = {}
	local function add(n: string, t: any)
		if tonumber(t) then
			table.insert(list, { name = n, t = tonumber(t) })
		end
	end
	for n, t in (if type(extra) == "table" then extra else {}) do -- M13P3 B61: a tier module's own beats (module.beats)
		add(n, t)
	end
	for n, t in (if type(d.beats) == "table" then d.beats else {}) do
		add(n, t)
	end
	if type(d.falsePop) == "table" then
		add("falsePop_open", d.falsePop.open)
		add("falsePop_slam", d.falsePop.slam)
	end
	if type(d.traces) == "table" then
		add("traces", d.traces.t0)
		add("traces_meet", d.traces.t1)
	end
	if type(d.constellation) == "table" then
		for i, t in d.constellation.stars or {} do
			add("star_" .. i, t)
		end
		add("scatter", d.constellation.scatter)
	end
	if type(d.star) == "table" then
		add("star", d.star.t)
	end
	if type(d.silhouette) == "table" then
		add("reveal", d.silhouette.reveal)
	end
	if type(d.windows) == "table" then
		add("windows", d.windows.t0 or d.windows.t)
	end
	table.sort(list, function(a, b)
		return a.t < b.t
	end)
	return list
end

-- the egg's seam as posed at time t (schema 3.3: the aloft pop point)
local function eggSeam(seq, t: number): CFrame
	local keys = seq.data.tracks.Egg
	if not keys then
		return seq.frame * CFrame.new(0, 1.9, 0)
	end
	local px, py, pz, _, _, _, _, sy = sample(keys, t)
	return seq.frame * CFrame.new(px, py + 1.9 * sy, pz)
end

local function makeApi(seq)
	local ctx, r = seq.ctx, seq.result
	local api = {
		frame = seq.frame, rarity = r.rarity, family = ctx.family, buildingId = r.buildingId, data = seq.data,
		color = rarityColor(r.rarity), cradle = ctx.cradle, Fx = mods.Fx, Sfx = mods.Sfx,
	}
	function api.t(): number
		return seq.t
	end
	function api.mini(): Model?
		return seq.mini
	end
	function api.outline(): any
		return seq.outline
	end
	function api.building(t: number?): (CFrame, number)
		local px, py, pz, rx, ry, rz, _, sy = sample(seq.data.tracks.Building, t or seq.t)
		return seq.frame * CFrame.new(px + (seq.shiftX or 0), py, pz) * CFrame.Angles(math.rad(rx), math.rad(ry), math.rad(rz)),
			sy * (seq.miniK or 1)
	end
	function api.piece(name: string, t: number?): CFrame?
		local keys, piece = seq.data.tracks[name], seq.pieces[name]
		if not (keys and piece) then
			return nil
		end
		local px, py, pz, rx, ry, rz = sample(keys, t or seq.t)
		local o = piece.offset
		return seq.frame * CFrame.new(px + o.X, py + o.Y, pz + o.Z) * CFrame.Angles(math.rad(rx), math.rad(ry), math.rad(rz))
	end
	function api.cameraAt(t: number): Vector3? -- the authored camera position (frame space) at t, or nil without a track
		local keys = seq.data.camera
		if type(keys) ~= "table" or #keys == 0 then
			return nil
		end
		local a, b = keys[1], keys[#keys]
		for i = 1, #keys - 1 do
			if keys[i + 1].t >= t then
				a, b = keys[i], keys[i + 1]
				break
			end
		end
		local u = if b.t > a.t then math.clamp((t - a.t) / (b.t - a.t), 0, 1) else 0
		return Vector3.new(a.pos[1], a.pos[2], a.pos[3]):Lerp(Vector3.new(b.pos[1], b.pos[2], b.pos[3]), u)
	end
	function api.seam(t: number?): CFrame
		return eggSeam(seq, t or seq.t)
	end
	-- M13P3 B61: the egg model (a tier module may tint its own egg; it restores what it changes), the Legendary
	-- presentation height (present.maxHeight x Grid.ART_SCALE) and the side-step (studs along frame X that move a
	-- `width`-wide building standing at `y` out from behind the player's avatar, as seen from the camera now; <= 3)
	api.egg = ctx.eggModel
	function api.presentHeight(): number
		local pres = seq.data.present
		return (pres and tonumber(pres.maxHeight) or MINI_MAX_HEIGHT) * gridArtScale()
	end
	function api.sideStep(width: number, y: number): number
		return presentShift(seq, y, width)
	end
	function api.snowing(): boolean
		local h = ReplicatedStorage:FindFirstChild("HAC")
		return h ~= nil and h:GetAttribute("Event_snowfall") == true
	end
	function api.reduced(): boolean
		return seq.reduced or seq.spectacleOff == true
	end
	function api.fx(name: string, at: any, opts: any?): any
		if seq.spectacleOff or seq.done then
			return nil
		end
		local rec = call("Fx", "play", name, at, opts)
		if rec and not (type(opts) == "table" and opts.linger) then
			addRestore(seq, "fx", function()
				call("Fx", "stop", rec)
			end)
		end
		return rec
	end
	function api.sfx(name: string, opts: any?)
		local o = if type(opts) == "table" then table.clone(opts) else {}
		o.family, o.rarity = o.family or ctx.family, o.rarity or r.rarity
		call("Sfx", "play", name, o)
	end
	function api.raritySound(cue: string): boolean
		if seq.raritySfx then
			return false
		end
		seq.raritySfx = true
		call("Sfx", "play", cue, { family = ctx.family, rarity = r.rarity })
		return true
	end
	function api.restore(kind: string?, fn: () -> ())
		addRestore(seq, kind or "fx", fn)
	end
	function api.dusk(t0: number, t1: number, t2: number, t3: number, look: any?)
		local l = if type(look) == "table" then look else {}
		screenRamp(seq, { at = t0, up = t1 - t0, downAt = t2, down = t3 - t2, brightness = l.brightness or -0.12,
			contrast = l.contrast or 0.05, saturation = l.saturation or -0.25, tint = l.tint or Color3.new(0.82, 0.88, 1) })
	end
	-- M13P3 B65: api.stage() -> true when this sequence owns the shared stage (only the sequence holding the camera may
	-- take it; false = play without staging); api.stageSet(x, v) hides / ghosts x through it (a no-op for a non-owner)
	function api.stage(): boolean
		return camOwner == seq and stageClaim(seq)
	end
	function api.stageSet(x: Instance, v: any)
		stageSet(seq, x, v)
	end
	return api
end

-- one guarded call into the tier module; an error marks it broken for the rest of the sequence (generic from then on)
local function tierCall(seq, fn: string, name: string): boolean
	local mod = seq.tier
	if not mod or seq.tierBroken or seq.spectacleOff then
		return false
	end
	local f = mod[fn]
	if type(f) ~= "function" then
		return false
	end
	local ok, res = pcall(function()
		if IS_STUDIO and HatchSequence.debug.tierError then
			error("seqDebug tierError (Studio test)")
		end
		return f(seq.api, name)
	end)
	if not ok then
		seq.tierBroken = true
		warn("[HAC] HatchSequence tier module error (" .. fn .. " " .. name .. "):", res)
		return false
	end
	return res == true
end

local function fireBeats(seq, silentBefore: number?)
	local list = seq.beats
	if not list or seq.state ~= "ok" then
		return
	end
	for _, b in list do
		if not b.fired and b.t <= seq.t + 1e-6 then
			b.fired = true
			if silentBefore == nil or b.t >= silentBefore - 1e-6 then
				dbgLog("beat:" .. b.name)
				tierCall(seq, "onBeat", b.name)
			end
		end
	end
end

-- markers -----------------------------------------------------------------------------------------------------------
local REPLACEABLE = { pop = true, rise = true, land = true } -- a tier module may take these markers' Fx / sounds over
local function onMarker(seq, name: string)
	local ctx = seq.ctx
	local fam = ctx.family
	local seam = seq.frame * CFrame.new(0, 1.9, 0) -- Fx focal points per docs/FX_SFX.md: shell seam, cradle base, ...
	if ctx.observer then
		if name == "pop" then
			call("Fx", "play", "hatch_pop", seam, { family = fam, scale = 0.8 })
			if cameraDistance(seam.Position) <= HatchSequence.SOUND_RANGE then
				call("Sfx", "play", "hatch_pop", { family = fam, at = seam.Position }) -- positioned: silent past 60 studs
			end
		end
		return
	end
	local rarity = seq.result and seq.result.rarity
	local handled = name ~= "charge" and tierCall(seq, "onMarker", name) and REPLACEABLE[name] == true
	if name == "wake" and not seq.reduced then
		call("Fx", "play", "cradle_wake", seq.frame * CFrame.new(0, 0.3, 0), { family = fam, scale = 1.25 }) -- nest rim: dust at the base was hidden in the bowl
		call("Sfx", "play", "cradle_wake", { family = fam })
	elseif GLOW_LEVEL[name] then
		for _, g in seq.glow do
			if g.part.Parent and g.t0 < 1 then
				g.part.Transparency = g.t0 * (1 - GLOW_LEVEL[name])
			end
		end
		if not seq.reduced then
			seq.glowFrom, seq.glowTo, seq.glowAt = seq.glowCur or 1, GLOW_VC[name], seq.t
			local i = tonumber(string.sub(name, -1)) or 1
			call("Fx", "play", "crack_light", seam, { family = fam, step = i, scale = 0.8 + 0.2 * i })
			call("Sfx", "play", "hatch_tap_" .. i, { family = fam, step = i }) -- falls back to crack_light {step}
		end
	elseif name == "charge" then
		-- only ever fires with the reply in (fireMarkers); Legendary's build-up cue ends on the pop (A07: 1.2 s)
		-- M11 (B03 schema 3.1): the variant's `charge` names its cue (RARITY_STYLE.buildup when it does not)
		local style = RARITY_STYLE[rarity or ""]
		-- M13P3 B61 Void hook: an "<eggType>:<rarity>" registry entry loads its module here, without spectacle (no camera,
		-- no screen effect, no budget: Legendary rules); it may name its own build-up cue (module.chargeCue)
		local eggKey = tostring(ctx.eggType) .. ":" .. tostring(rarity)
		local own = if TIER_MODULES[eggKey] and not (seq.reduced or seq.dummy) then tierModule(eggKey) else nil
		-- M13P3 B72: a module with `template` plays only for a building that has its build pieces (HatchTierVoid: Assets.Void.<id>);
		-- one without them (art not installed yet) plays the existing Legendary reveal
		if own and own.template and not own.template(seq.result and seq.result.buildingId or "") then
			own = nil
		end
		local cue = seq.data.charge and ((own and own.chargeCue) or seq.data.charge.cue or (style and style.buildup))
		if cue and not seq.reduced then
			seq.buildup = cue
			call("Sfx", "play", cue, { family = fam, rarity = rarity })
			addRestore(seq, "sound", function()
				stopBuildup(seq)
			end)
		end
		startSpectacle(seq, rarity)
		if own then -- M13P3 B61
			seq.tier = own
			seq.api = makeApi(seq)
			seq.beats = beatList(seq.data, own.beats)
			tierCall(seq, "onMarker", "charge")
		elseif seq.spectacle and not seq.spectacleOff and not seq.dummy then
			seq.tier = tierModule(rarity) -- M11 (B21): the tier's own content, from here on
			if seq.tier then
				seq.api = makeApi(seq)
				seq.beats = beatList(seq.data)
				tierCall(seq, "onMarker", "charge")
			end
		end
	elseif name == "pop" and handled then
		seq.buildup = false
	elseif name == "pop" then
		local style = RARITY_STYLE[rarity or ""]
		seq.buildup = false -- the build-up cue has run out on its own here
		if seq.data.aloft then
			seam = eggSeam(seq, seq.t) -- schema 3.3: the pop bursts where the risen egg is
		end
		local rec = call("Fx", "play", "hatch_pop", seam, { family = fam, rarity = rarity })
		if rec and not seq.reduced and rarity ~= "Common" and rarity ~= "Uncommon" then
			addRestore(seq, "fx", function() -- Rare and above: the pop light goes out on a skip / exit
				call("Fx", "stop", rec)
			end)
		end
		if style and style.soundAtPop then
			raritySound(seq)
		else
			call("Sfx", "play", "hatch_pop", { family = fam, rarity = rarity })
		end
	elseif name == "rise" and handled then
		if not seq.tier.lateSting then -- M13P3 B61: a module that plays it on a later beat (skip / exits still play it)
			raritySound(seq) -- the rarity sound still plays once (a no-op when the tier module played it)
		end
	elseif name == "rise" then
		local style = RARITY_STYLE[rarity or ""]
		if style and style.ring then
			call("Fx", "play", "rarity_ring", seam, { family = fam, rarity = rarity, scale = style.ring })
		end
		if style and not style.soundAtPop then
			raritySound(seq)
		end
		-- M11 (B03 schema 3.6 / 3.7): the side-step and the rim light are separate capabilities
		local d = seq.data
		if d.sideStep and seq.miniH and not seq.reduced then
			local presentY = 0
			for _, k in d.tracks.Building do
				presentY = math.max(presentY, k.pos[2])
			end
			seq.presentY = presentY
			seq.shiftX = presentShift(seq, presentY)
		end
		local sil = d.silhouette
		if d.rim and sil and seq.miniH and not seq.reduced then
			-- one warm rim light behind (+Z = away from the camera) and above the presented building, until it lands
			local h = seq.miniH
			local mk = d.markers
			local rec = call("Fx", "play", "rim_light", seq.frame * CFrame.new(seq.shiftX or 0, 2 + h * 0.9, 2.5 + h * 0.3), {
				range = h + 8, up = math.max(sil.reveal - mk.rise, 0.15), hold = math.max(mk.land - sil.reveal - 0.5, 0.2), down = 0.5,
			})
			if rec then
				addRestore(seq, "fx", function()
					call("Fx", "stop", rec)
				end)
			end
		end
	elseif name == "land" and not seq.reduced and not handled then
		call("Fx", "play", "building_land", seq.frame, { family = fam, rarity = rarity, scale = 0.55 })
		call("Sfx", "play", "building_land", { family = fam, rarity = rarity })
	elseif name == "card" then
		showCard(seq, false)
	end
end

-- pose ---------------------------------------------------------------------------------------------------------------
local function pose(seq)
	local t = seq.t
	local d = seq.data
	local pop = d.markers.pop
	table.clear(seq.bulkParts)
	table.clear(seq.bulkCFs)
	if seq.mini and not seq.miniParented and t >= pop then
		seq.miniParented = true
		seq.mini.Parent = seq.fxParent
	end
	for name, piece in seq.pieces do
		local keys = d.tracks[name]
		if keys and (name ~= "Building" or seq.miniParented) then
			local px, py, pz, rx, ry, rz, sx, sy, sz, fade = sample(keys, t)
			if name == "Building" and seq.miniK then
				local k = seq.miniK
				sx, sy, sz = sx * k, sy * k, sz * k
				if seq.shiftX then -- out from behind the avatar, in step with the rise (back in the nest when it lands)
					px += seq.shiftX * math.clamp(py / math.max(seq.presentY, 0.01), 0, 1)
				end
			end
			if name == "Egg" then
				if seq.holdF ~= 0 then
					local h = d.hold.rotDeg
					rx, ry, rz = rx + h[1] * seq.holdF, ry + h[2] * seq.holdF, rz + h[3] * seq.holdF
				end
				if seq.hasShell and seq.variantName ~= "reduced" and t >= pop then
					fade = 1 -- v2 eggs: the shell pieces take over at the pop
				end
			end
			posePiece(seq, piece, px, py, pz, rx, ry, rz, sx, sy, sz, fade)
		end
	end
	if #seq.bulkParts > 0 then
		Workspace:BulkMoveTo(seq.bulkParts, seq.bulkCFs, Enum.BulkMoveMode.FireCFrameChanged)
	end
	-- M10 (A31, R-H12) Legendary charge: while the shell halves show before the pop (the lid knocking open), the egg's
	-- whole-egg stage mesh is hidden; CrackGlow and the rest of the Egg piece stay (the glow shows in the gap)
	-- M11 (B03 schema 3.1): any shell piece (ShellTop, ShellBottom, Shard1..3) showing before the pop
	local split = false
	if t < pop then
		for key in SHELL_KEYS do
			local sp = seq.pieces[key]
			if sp and sp.fade ~= nil and sp.fade < 1 then
				split = true
				break
			end
		end
	end
	if split ~= (seq.split == true) then
		seq.split = split
		for _, e in seq.stageMeshes do
			if e.part.Parent then
				e.part.Transparency = if split then 1 else e.t0
			end
		end
	end
	-- M10 Legendary presentation: ONE Highlight on the miniature, an opaque rarity-coloured silhouette until present.reveal, the
	-- fill clears over present.clear, the outline stays until `land` (then destroyed; never recreated)
	local pres = d.silhouette -- M11 (B03 schema 3.4): { reveal, clear }
	if pres and seq.miniParented and seq.mini and not seq.hlDone then
		if t < d.markers.land then
			local hl = seq.hl
			if not hl then
				hl = Instance.new("Highlight")
				hl.Name = "HatchSilhouette"
				local col = rarityColor(seq.result and seq.result.rarity)
				hl.FillColor, hl.OutlineColor = col, col
				hl.OutlineTransparency = 0
				hl.DepthMode = Enum.HighlightDepthMode.Occluded
				hl.Adornee = seq.mini
				hl.Parent = seq.mini
				seq.hl = hl
				addRestore(seq, "highlight", function()
					local x = seq.hl
					seq.hl = nil
					if x then
						x:Destroy()
					end
				end)
			end
			hl.FillTransparency = math.clamp((t - pres.reveal) / math.max(pres.clear, 0.01), 0, 1)
		else
			seq.hlDone = true
			runRestore(seq, "highlight")
		end
	end
	if seq.glowTo and t < pop then
		local u = math.clamp((t - seq.glowAt) / GLOW_RAMP, 0, 1)
		local v = seq.glowFrom + (seq.glowTo - seq.glowFrom) * u
		if v ~= seq.glowCur then
			seq.glowCur = v
			for _, g in seq.glow do
				if g.mesh and g.vc0 and g.part.Parent then
					g.mesh.VertexColor = g.vc0 * v
				end
			end
		end
	end
end

local function fireMarkers(seq, silentBefore: number?)
	local m = seq.data.markers
	for _, name in Data.markerNames do
		if name == "charge" and seq.state == "pending" then
			return -- M10 (R-H2): nothing rarity-specific before the reply; the hold keeps t at crack3 = charge meanwhile
		end
		if not seq.fired[name] and m[name] <= seq.t + 1e-6 then
			seq.fired[name] = true
			if silentBefore == nil or m[name] >= silentBefore - 1e-6 then
				if not seq.ctx.observer then
					dbgLog("marker:" .. name)
				end
				onMarker(seq, name)
			end
		end
	end
end

function step(seq, dt: number)
	local ctx = seq.ctx
	if not (ctx.eggModel.Parent and ctx.cradle.Parent) then
		finish(seq, "destroyed")
		return
	end
	local d = seq.data
	local m = d.markers
	local hold = d.hold
	local holdAt = m[hold.marker]
	local waiting = seq.state ~= "ok" and not ctx.observer
	local freezeT = nil
	if IS_STUDIO then
		local dbg = HatchSequence.debug
		dt *= math.clamp(tonumber(dbg.timeScale) or 1, 0.01, 4)
		freezeT = if type(dbg.freezeAt) == "number" then dbg.freezeAt elseif type(dbg.freezeAt) == "string" then m[dbg.freezeAt] else nil
	end
	local nextT = seq.t + dt
	if freezeT and nextT > freezeT and not seq.skipPending then
		nextT = math.max(seq.t, freezeT)
	end
	if waiting and nextT >= holdAt then
		-- the reply is not in yet: freeze the timeline at crack3 and rock gently
		nextT = holdAt
		if seq.t >= holdAt - 1e-6 then
			seq.holdTime += dt
		end
		if seq.holdTime > HatchSequence.HOLD_TIMEOUT then
			finish(seq, "timeout")
			return
		end
		local ramp = math.min(seq.holdTime / math.max(hold.rampIn, 0.01), 1)
		seq.holdF = ramp * math.sin(2 * math.pi * seq.holdTime / math.max(hold.period, 0.1))
		seq.lastHoldF = seq.holdF
		seq.releaseT = 0
	elseif seq.lastHoldF ~= 0 then
		-- released: ease the extra rock out while the timeline moves on
		seq.releaseT += dt
		local k = math.max(0, 1 - seq.releaseT / math.max(hold.rampOut, 0.01))
		seq.holdF = seq.lastHoldF * k
		if k <= 0 then
			seq.lastHoldF, seq.holdF = 0, 0
		end
	end
	local silent = nil
	if seq.skipPending and seq.state == "ok" then
		seq.skipPending = false
		seq.skipped = true
		if nextT < m.card then
			nextT = m.card
			silent = m.card -- jumped-over markers stay quiet; the card still fires
			seq.holdF, seq.lastHoldF = 0, 0
			seq.spectacleOff = true
			runRestore(seq) -- camera, screen, budget, build-up cue, lights, Highlight: all back at once (M11)
			raritySound(seq) -- the one rarity sound still plays (Hud no longer repeats it at the card)
		end
	end
	seq.t = nextT
	fireMarkers(seq, silent)
	fireBeats(seq, silent)
	if seq.done then
		return
	end
	pose(seq)
	spectacleFrame(seq, dt)
	if IS_STUDIO and tonumber(HatchSequence.debug.errorAt) and seq.t >= HatchSequence.debug.errorAt and not ctx.observer then
		HatchSequence.debug.errorAt = nil
		error("seqDebug errorAt (Studio test)")
	end
	if IS_STUDIO then
		-- capture aid: effects freeze with the timeline (and follow the debug time scale otherwise)
		local frozen = freezeT ~= nil and seq.t >= freezeT - 1e-6
		local want = if frozen then 0 else math.clamp(tonumber(HatchSequence.debug.timeScale) or 1, 0, 1)
		if want ~= fxScale then
			fxScale = want
			call("Fx", "debugTimeScale", want)
		end
	end
	if seq.t >= m["end"] - 1e-6 and not (freezeT and seq.t >= freezeT - 1e-6) then
		finish(seq, "done")
	end
end

-- finish / cleanup -----------------------------------------------------------------------------------------------------
function finish(seq, reason: string)
	if seq.done then
		return
	end
	seq.done = true
	local success = seq.state == "ok" or (seq.ctx.observer == true and reason == "done")
	if reason ~= "cancel" and seq.state == "ok" then
		pcall(showCard, seq, reason ~= "done") -- interrupted (respawn, destroyed, error): the card still appears
		pcall(raritySound, seq)
	end
	seq.spectacleOff = true
	pcall(runRestore, seq) -- M11: every temporary change, last-in-first-out (camera, screen, budget, cue, lights, Highlight)
	pcall(function()
		for name, piece in seq.pieces do
			if name == "Cradle" then
				restorePiece(piece)
			elseif name ~= "Building" then
				if success then
					hidePiece(piece) -- the egg is gone; World destroys the model next
				else
					restorePiece(piece)
				end
			end
		end
		for _, g in seq.glow do
			if g.part.Parent then
				g.part.Transparency = g.t0
			end
			if g.mesh and g.vc0 and g.mesh.Parent then
				g.mesh.VertexColor = g.vc0
			end
		end
		for _, e in seq.stageMeshes do
			if e.part.Parent then
				e.part.Transparency = e.t0
			end
		end
	end)
	if seq.mini then
		pcall(function()
			seq.mini:Destroy()
		end)
		seq.mini = nil
	end
	for _, c in seq.conns do
		c:Disconnect()
	end
	if active[seq.ctx.cradle] == seq then
		active[seq.ctx.cradle] = nil
	end
	local i = table.find(order, seq)
	if i then
		table.remove(order, i)
	end
	seq.reason = reason
	hostRelease(seq.ctx, reason, success)
	local cb = seq.ctx.onDone
	if cb then
		local ok, err = pcall(cb, reason, success)
		if not ok then
			warn("[HAC] HatchSequence onDone:", err)
		end
	end
end

-- input: tap anywhere (not on a GUI button) skips own sequences to the card --------------------------------------
local function ensureInput()
	if not inputConn then
		inputConn = UserInputService.InputBegan:Connect(function(input, processed)
			if processed then
				return
			end
			local t = input.UserInputType
			if t ~= Enum.UserInputType.MouseButton1 and t ~= Enum.UserInputType.Touch then
				return
			end
			for _, seq in table.clone(order) do
				if not seq.ctx.observer and not seq.cardShown and os.clock() - seq.started >= HatchSequence.SKIP_GUARD then
					seq.handle:skip()
				end
			end
		end)
	end
	if not charConn and player then
		charConn = player.CharacterAdded:Connect(function()
			for _, seq in table.clone(order) do
				pcall(finish, seq, "respawn")
			end
		end)
		-- M11: the old avatar going away (respawn) hands a taken camera back at once, before the new one arrives
		player.CharacterRemoving:Connect(function()
			for _, seq in table.clone(order) do
				pcall(abandonSpectacle, seq)
			end
		end)
	end
end

function HatchSequence.init(m: any?)
	if type(m) == "table" then
		for _, k in { "Fx", "Sfx", "Hud" } do
			if m[k] ~= nil then
				mods[k] = m[k]
			end
		end
	end
	ensureInput()
end

-- play ------------------------------------------------------------------------------------------------------------------
local Handle = {}
Handle.__index = Handle

function Handle:isActive(): boolean
	return not self._seq.done
end

function Handle:variant(): string
	return self._seq.variantName
end

function Handle:resolve(result: any)
	local seq = self._seq
	if seq.done or seq.state ~= "pending" or type(result) ~= "table" then
		return
	end
	seq.result = result
	seq.state = "ok"
	lockResult(seq)
end

function Handle:reject(_err: any)
	local seq = self._seq
	if seq.done or seq.state ~= "pending" then
		return
	end
	seq.state = "failed"
	finish(seq, "cancel")
end

function Handle:skip()
	local seq = self._seq
	if seq.done or seq.cardShown or seq.ctx.observer then
		return
	end
	seq.skipPending = true
	local cb = seq.ctx.onSkip
	if cb then
		pcall(cb)
	end
end

function Handle:cancel()
	local seq = self._seq
	if seq.done then
		return
	end
	if seq.state == "pending" then
		seq.state = "failed"
	end
	finish(seq, "cancel")
end

function HatchSequence.isBusy(cradle: Instance): boolean
	return active[cradle] ~= nil
end

function HatchSequence.play(ctx: any): any
	if type(ctx) ~= "table" or not ctx.cradle or not ctx.eggModel or not ctx.eggModel.Parent then
		return nil
	end
	if active[ctx.cradle] then
		return nil -- one sequence per cradle: a second request is ignored
	end
	if ctx.observer and cameraDistance(ctx.eggModel:GetPivot().Position) > HatchSequence.OBSERVER_RANGE then
		return nil
	end
	if #order >= HatchSequence.MAX_ACTIVE then
		if ctx.observer then
			return nil
		end
		for _, s in table.clone(order) do -- make room: drop an observer first
			if s.ctx.observer then
				pcall(finish, s, "shed")
				break
			end
		end
		if #order >= HatchSequence.MAX_ACTIVE then
			return nil
		end
	end
	ensureInput()
	local claim = host and host.claim
	if type(claim) == "function" then
		local ok, res = pcall(claim, ctx)
		if not ok then
			warn("[HAC] HatchSequence host.claim:", res)
		elseif res == false then
			return nil -- the host says this cradle is busy (e.g. the built-in motion is playing)
		end
	end
	-- anchor: the egg's resting spot (cradle art EggAnchor / cradle EggAnchor / egg pivot)
	local anchorCF = ctx.anchorCF
	if not anchorCF then
		local a = ctx.cradle:FindFirstChild("EggAnchor", true)
		anchorCF = if a and a:IsA("BasePart") then CFrame.new(a.Position) else CFrame.new(ctx.eggModel:GetPivot().Position)
	end
	local anchorPos = anchorCF.Position
	local frame = sequenceFrame(anchorPos)
	if not ctx.observer then
		dbgLog("tap")
	end
	local seq = {
		ctx = ctx,
		frame = frame,
		fxParent = ctx.eggModel.Parent,
		reduced = ctx.reducedMotion == true,
		t = 0,
		started = os.clock(),
		state = "pending",
		pieces = {},
		glow = {},
		stageMeshes = {},
		fired = {},
		conns = {},
		bulkParts = {},
		bulkCFs = {},
		holdTime = 0,
		holdF = 0,
		lastHoldF = 0,
		releaseT = 0,
		restore = {}, -- M11: undo closures, see addRestore / runRestore
	}
	if IS_STUDIO and HatchSequence.debug.dummyTakeover and not ctx.observer then
		HatchSequence.debug.dummyTakeover = false -- consumed by this one hatch
		seq.dummy = true
	end
	setVariant(seq, if seq.reduced then "reduced" else "common") -- pre-pop motion is the same for every rarity
	-- egg pieces: shell parts by name, everything else (stage meshes, glow, ring, root) moves as "Egg"
	local eggOrigin = ctx.eggOriginCF or anchorCF
	local eggParts = {}
	for _, child in ctx.eggModel:GetChildren() do
		local key = pieceKey(child.Name)
		if SHELL_KEYS[key] and not seq.pieces[key] then
			local real = if string.sub(key, 1, 5) == "Shard" then realPivotFor(child, frame, eggOrigin) else nil
			seq.pieces[key] = newPiece(key, frame, partsOf(child), true, real)
			seq.hasShell = true
		else
			for _, p in partsOf(child) do
				table.insert(eggParts, p)
				if STAGE_KEYS[key] then
					table.insert(seq.stageMeshes, { part = p, t0 = p.Transparency })
				end
				if pieceKey(p.Name) == "CrackGlow" or key == "CrackGlow" then
					local mesh = p:FindFirstChildOfClass("SpecialMesh")
					table.insert(seq.glow, { part = p, t0 = p.Transparency, mesh = mesh, vc0 = mesh and mesh.VertexColor })
				end
			end
		end
	end
	if #eggParts == 0 and not seq.hasShell then
		hostRelease(ctx, "ignored", false)
		return nil
	end
	seq.pieces.Egg = newPiece("Egg", frame, eggParts, true)
	local art = ctx.cradleArt
	if art and art.Parent and not seq.reduced then
		seq.pieces.Cradle = newPiece("Cradle", frame, partsOf(art), true)
	end
	local handle = setmetatable({ _seq = seq }, Handle)
	seq.handle = handle
	active[ctx.cradle] = seq
	table.insert(order, seq)
	if ctx.observer then
		-- cheap: start just before the pop, no hold, no card; building only when the result is known
		seq.state = if type(ctx.result) == "table" then "ok" else "observer"
		seq.result = if seq.state == "ok" then ctx.result else nil
		lockResult(seq)
		seq.t = math.max(0, seq.data.markers.pop - 0.12)
		for _, name in Data.markerNames do
			if seq.data.markers[name] < seq.t then
				seq.fired[name] = true
			end
		end
	elseif type(ctx.result) == "table" then
		handle:resolve(ctx.result)
	elseif type(ctx.resultPromise) == "function" then
		task.spawn(function()
			local ok, a, b = pcall(ctx.resultPromise)
			if seq.done then
				return
			end
			if ok and a == true and type(b) == "table" then
				handle:resolve(b)
			elseif ok and type(a) == "table" and a.buildingId then
				handle:resolve(a)
			else
				handle:reject(if ok then b else a)
			end
		end)
	end
	table.insert(seq.conns, ctx.eggModel.Destroying:Connect(function()
		task.defer(function()
			pcall(finish, seq, "destroyed")
		end)
	end))
	table.insert(seq.conns, ctx.cradle.Destroying:Connect(function()
		task.defer(function()
			pcall(finish, seq, "destroyed")
		end)
	end))
	ensureLoop()
	return handle
end

-- Studio debug: what is running (cradle, time, variant, state, frame origin)
function HatchSequence.debugInfo(): any
	local out = {}
	for _, seq in order do
		table.insert(out, {
			cradle = seq.ctx.cradle.Name, t = seq.t, variant = seq.variantName, state = seq.state,
			observer = seq.ctx.observer == true, cardShown = seq.cardShown == true, holdTime = seq.holdTime,
			anchor = seq.frame.Position, look = seq.frame.LookVector,
			-- M11: restore entries pending, dummy, camera {held, w, shortened frames, watchdog}, colour ramp alive
			restore = #seq.restore, dummy = seq.dummy == true, spectacleOff = seq.spectacleOff == true,
			camera = if seq.cam then { held = not seq.cam.restored, w = seq.cam.w or 0, shortened = seq.cam.shortened, lastHit = seq.cam.lastHit or false } else false,
			watchdog = seq.watchdog or false, dusk = seq.cc ~= nil,
			tier = seq.tier ~= nil and not seq.tierBroken, tierBroken = seq.tierBroken == true, -- M11 (B21)
		})
	end
	return out
end

-- Studio-only (seqDebug {skip = true}): skip every own running sequence, exactly as the skip tap does (M11, B21)
function HatchSequence.debugSkip(): number
	if not IS_STUDIO then
		return 0
	end
	local n = 0
	for _, seq in table.clone(order) do
		if not seq.ctx.observer and not seq.cardShown and not seq.done then
			seq.handle:skip()
			n += 1
		end
	end
	return n
end

-- abort everything (e.g. leaving): cards still show for replies already in
function HatchSequence.stopAll(reason: string?)
	for _, seq in table.clone(order) do
		pcall(finish, seq, reason or "abort")
	end
end

return HatchSequence
