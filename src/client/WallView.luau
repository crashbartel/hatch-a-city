--!nonstrict
-- M13P3 B60: the city wall prototype (contract M13_PART3 A2-A5, section 3). Client only, every plot, every client.
--   * draws the wall of EVERY plot from its attributes WallTier (number; nil / 0 = no wall) and LandLevel, through the
--     pure layout src/shared/Walls.luau (plot-local pieces; origin = World.plotOrigin, so rotated plots just work)
--   * three tiers (Walls.TIERS; M13P3 B70): tier N clones ReplicatedStorage.HAC.Assets.Walls.<Walls.TIERS[N].set>.<kind>
--     (studio/ImportWalls.luau), falling back to the highest lower set that is installed, then to plain stone Parts at
--     the section 3 nominal sizes; a template is pivoted at the piece origin; nothing else changes
--   * non-colliding, CanQuery / CanTouch false (the Build view pointer, prompts and the camera never see it)
--   * a RISE of WallTier on a plot this client is watching (camera within WATCH studs) plays the build sequence
--     (Walls.TIMING: gate posts, front outward, sides race back with a sparkle on each leading edge, back closes, arch
--     drops, one ground ring); otherwise, and for every other change, the wall is redrawn at once
--   * comfort (A5): "Less motion" = the whole wall fades in over FADE s, no ring, no sparkles; WallView.finish() snaps
--     every running build to its end; a tier or land change, the plot or this view going away all end with the right
--     wall and no orphan parts (one folder per plot, rebuilt or destroyed whole); respawn touches nothing here
--   * sound: Sfx.play cues (wall_post, wall_bay_1..4, wall_arch, wall_ring; Sfx's marked M13P3 B60 block), so the
--     game's sound switch silences them; nothing depends on audio alone
-- Studio debug (HAC_ClientDebug "wall"): WallView.debug(cmd, a) with cmd "build" | "finish" | "info" | "clock" | "motion"
-- | "kit".
-- Not here: the land-purchase animation of only the new run (an instant correct redraw), any save field.
-- M14P2 W1 (contract M14_PART2 4.1 items 1, 2):
--   * a wall counts as drawn only when its pieces exist (drawnTier stays 0 until then). A plot whose Floor has not
--     streamed in yet is "pending" and drawn the moment its Floor arrives (plot.ChildAdded; no polling, no build
--     animation: a late wall is not a rise). Once drawn, the plot's origin is kept, so a Floor that streams out leaves the
--     wall standing; a plot model that leaves the Workspace drops its view and is watched again when it comes back.
--   * kit templates (ReplicatedStorage.HAC.Assets.Walls) that arrive or change after a wall was drawn: every drawn wall
--     whose template key changed is redrawn once (HAC.DescendantAdded, debounced).
--   * every plot is watched under its own pcall: one plot's error never stops the others.
--   * the front fade: on the LOCAL player's own plot only, the front run, gate posts and arch fade to FADE_TO when the
--     camera's sight line to any nest passes through them (a check every FADE_CHECK s, never per frame; a TweenService
--     fade; "Less motion" snaps). Other plots' walls never fade.
-- M14P2 W2: a drawn kit piece carries no invisible Root part (dropRoot; the lantern's light moves to a visible part).
-- M14P2 W3 (Q3 findings 1, 2, 3, 10; lead's rulings): the front fades only when the camera is within FADE_REACH of the
--   front run, looks toward a nest (FACE_COS) and that nest's sight line crosses the run, measured with the art's real
--   heights (ArtSize); never during the build or the REST_AFTER_BUILD s after it (then by the normal tween). A draw
--   that throws keeps the old wall and is retried (kit change, attribute change, timed retries RETRY_GAPS); the
--   half-built Model is destroyed. The lantern Attachment + its PointLight (never lit) are dropped with the Root.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Walls = require(Shared:WaitForChild("Walls"))
local Land = require(Shared:WaitForChild("Land"))
local Tuning = require(Shared:WaitForChild("Tuning"))
local Grid = require(Shared:WaitForChild("Grid"))

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local World = require(Client:WaitForChild("World"))

local WallView = {}

local WATCH = 260 -- studs from the camera to a plot's origin: closer = "watching" (the build plays)
local FADE = 0.6 -- "Less motion": the whole wall fades in
local OVERSHOOT = 1.35 -- back-out easing constant (about 6 % overshoot)
local ARCH_LIFT = 4 -- the arch drops from this high
local RING_SEGMENTS = 36
local RING_COLOR = Color3.fromRGB(240, 205, 140)
local SPARKLE_COLOR = Color3.fromRGB(255, 236, 170)
-- M14P2 W1 front fade
local FADE_TO = 0.8 -- the faded front run: this much of the way to invisible
local FADE_TIME = 0.25 -- s, the tween (Less motion: snap)
local FADE_CHECK = 0.15 -- s between camera checks (the only recurring work while nothing changes)
local FADE_REACH = 30 -- studs from the front run's box: farther cameras never fade it (M14P2 W3: was 70, in front only)
local FACE_COS = 0.5 -- the camera looks toward a nest when the nest is within 60 degrees of its look direction
local REST_AFTER_BUILD = 8 -- s after a wall build ends during which the front never fades (lead's ruling after Q3)
local RETRY_GAPS = { 1, 2, 4, 8, 16, 32 } -- s: timed retries of a draw that threw (then only a kit / attribute change)
local FADE_GROUPS = { gate_posts = true, front = true, arch = true }
local NEST_LIFT = 1.2 -- studs above a nest's pivot: the egg the player looks at
local DEFAULT_NESTS = { -- plot-local (x, z) of the five nests (Q2: Cradle1 at (-14, 36)) when Cradles are not streamed
	Vector3.new(-14, 0, 36), Vector3.new(-7, 0, 36), Vector3.new(0, 0, 36), Vector3.new(7, 0, 36), Vector3.new(14, 0, 36),
}

-- Cottage Stone (tier 1) palette: warm fieldstone, never white (snow)
local STONE = { Color3.fromRGB(171, 157, 137), Color3.fromRGB(160, 147, 129) }
local POST = Color3.fromRGB(138, 126, 112)
local CAP = Color3.fromRGB(196, 184, 163)
local LANTERN = Color3.fromRGB(255, 196, 112)

local function reduced(): boolean
	return UI.Motion and UI.Motion.reduced == true
end

local function optional(name: string): any
	local m = Client:FindFirstChild(name)
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, mod = pcall(require, m)
	return if ok and type(mod) == "table" then mod else nil
end

local function root(): Folder
	local f = Workspace:FindFirstChild("HAC_Walls")
	if not f then
		f = Instance.new("Folder")
		f.Name = "HAC_Walls"
		f.Parent = Workspace
	end
	return f :: Folder
end

local function part(name: string, size: Vector3, cf: CFrame, color: Color3, material: Enum.Material): BasePart
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.Size = size
	p.CFrame = cf
	p.Color = color
	p.Material = material
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	return p
end

-- the kit template for a kind, if walls_v1 is installed (studio/ImportWalls.luau ->
-- ReplicatedStorage.HAC.Assets.Walls.<tier folder>.<kind>). WallView.useKit = false draws the Part version (Studio
-- comparison captures only).
-- M13P3 B70: tier N uses Walls.TIERS[N].set; until that set's templates are installed, the highest lower set that has
-- them (tiers 2 and 3 draw Cottage Stone until walls_v2 / walls_v3 are imported); no set at all = the Part version.
WallView.useKit = true
local function kitSet(tier: number): Instance?
	local assets = HAC:FindFirstChild("Assets")
	local walls = assets and assets:FindFirstChild("Walls")
	if not (walls and WallView.useKit) then
		return nil
	end
	for i = math.min(tier, #Walls.TIERS), 1, -1 do
		local set = walls:FindFirstChild(Walls.TIERS[i].set)
		if set and #set:GetChildren() > 0 then
			return set
		end
	end
	return nil
end
local function template(kind: string, tier: number): Instance?
	local set = kitSet(tier)
	return set and set:FindFirstChild(kind)
end
-- M14P2 W1: which templates a tier would draw right now ("parts" = none); a drawn wall whose key changed is redrawn
local KINDS = { "bay_low", "bay_high", "post_low", "post_high", "gate_post", "arch" }
local function kitKey(tier: number): string
	local set = kitSet(tier)
	if not set then
		return "parts"
	end
	local key = set.Name .. ":"
	for _, k in KINDS do
		key ..= if set:FindFirstChild(k) then "1" else "0"
	end
	return key
end
-- kit frame from the layout's piece frame (Walls.luau: ZVector outward, the arch's origin on the gate post tops):
-- the kit's LookVector (-Z) points outward (a half turn about Y) and its arch pivot is at ground level
local HALF_TURN = CFrame.Angles(0, math.pi, 0)
local function kitFrame(piece: any, at: CFrame): CFrame
	if piece.kind == "arch" then
		return at * CFrame.new(0, -piece.cframe.Position.Y, 0) * HALF_TURN
	end
	return at * HALF_TURN
end

-- M14P2 W2: a kit clone's PrimaryPart `Root` (studio/ImportWalls.luau: the invisible nominal box) draws nothing but is
-- one BasePart per piece (660 of 1,764 on six walled level-5 plots). Once the clone is pivoted it is dropped; what it
-- carries (posts: the Attachment `LanternLight` + its PointLight) moves first to a visible part of the same clone (the
-- lantern's own part when there is one) at the same world CFrame. Anything else under Root (none today) keeps Root.
-- Nothing reads the piece's PrimaryPart or pivot after this (the piece's own pivot is the outer Model's WorldPivot).
local function dropRoot(c: Instance)
	local r = if c:IsA("Model") then c.PrimaryPart else nil
	if not (r and r.Name == "Root" and r.Transparency >= 1) then
		return
	end
	local host: BasePart? = nil
	for _, d in c:GetDescendants() do
		if d:IsA("BasePart") and d ~= r and d.Transparency < 1 then
			if not host or (d:FindFirstAncestor("Lantern") and not (host :: BasePart):FindFirstAncestor("Lantern")) then
				host = d
			end
		end
	end
	for _, ch in r:GetChildren() do
		if ch:IsA("Attachment") and ch.Name == "LanternLight" then
			ch:Destroy() -- M14P2 W3 (Q3 finding 10): no code lights it; the Neon glass carries the night look
		elseif ch:IsA("Attachment") and host then
			local w = ch.WorldCFrame
			ch.Parent = host
			ch.WorldCFrame = w
		end
	end
	if #r:GetChildren() == 0 then
		r:Destroy()
	end
end

-- one piece as a Model pivoted at its origin (world `at`); Parts at the nominal size until the kit exists
local function buildPiece(piece: any, at: CFrame, index: number, tier: number): Model
	local m = Instance.new("Model")
	m.Name = piece.kind
	local tpl = template(piece.kind, tier)
	if tpl then
		local c = tpl:Clone()
		for _, d in c:GetDescendants() do
			if d:IsA("BasePart") then
				d.Anchored, d.CanCollide, d.CanQuery, d.CanTouch = true, false, false, false
			end
		end
		c.Parent = m
		if c:IsA("PVInstance") then
			c:PivotTo(kitFrame(piece, at))
		end
		dropRoot(c) -- M14P2 W2
	else
		local s = piece.size
		local body = at * CFrame.new(0, s.Y / 2, s.Z / 2)
		if piece.kind == "bay_low" or piece.kind == "bay_high" then
			part("Stone", s, body, STONE[(index % 2) + 1], Enum.Material.Cobblestone).Parent = m
		elseif piece.kind == "arch" then
			-- beam over the opening (underside at ARCH_CLEAR), corbels on the gate posts, a keystone
			local spring = Walls.ARCH_CLEAR - Walls.SIZES.gate_post.Y
			part("Beam", Vector3.new(s.X, s.Y - spring, s.Z), at * CFrame.new(0, spring + (s.Y - spring) / 2, s.Z / 2), STONE[1], Enum.Material.Cobblestone).Parent = m
			for _, sx in { -1, 1 } do
				part("Corbel", Vector3.new(2, spring, s.Z), at * CFrame.new(sx * (s.X / 2 - 1), spring / 2, s.Z / 2), POST, Enum.Material.Slate).Parent = m
			end
			part("Keystone", Vector3.new(1.6, s.Y - spring + 0.4, s.Z + 0.2), at * CFrame.new(0, spring + (s.Y - spring) / 2 + 0.2, s.Z / 2), CAP, Enum.Material.Slate).Parent = m
		else
			-- posts: a shaft 0.05 proud of the inner line on every side (no z-fight with the bays it meets) + a cap
			part("Shaft", s + Vector3.new(0.1, -0.3, 0.1), at * CFrame.new(0, (s.Y - 0.3) / 2, s.Z / 2), POST, Enum.Material.Slate).Parent = m
			part("Cap", Vector3.new(s.X + 0.4, 0.3, s.Z + 0.4), at * CFrame.new(0, s.Y - 0.15, s.Z / 2), CAP, Enum.Material.Slate).Parent = m
			if piece.kind == "gate_post" then
				local lamp = part("Lantern", Vector3.new(0.8, 0.9, 0.8), at * CFrame.new(0, s.Y - 1.1, s.Z + 0.45), LANTERN, Enum.Material.Neon)
				lamp:SetAttribute("Emissive", true) -- World.registerLights: soft by day, full at night
				lamp.CastShadow = false
				lamp.Parent = m
			end
		end
	end
	m.WorldPivot = at
	return m
end

-- views ---------------------------------------------------------------------------------------------------------------
-- plot -> { plot, tier, level, folder, pieces = { {piece, model, parts = { {p, cf, size, t0} }, shown} }, anim, conns }
local views: { [Instance]: any } = {}
local stepConn: RBXScriptConnection? = nil
local debugClock = { hold = nil :: number?, scale = 1 }

local function tierOf(plot: Instance): number
	local t = plot:GetAttribute("WallTier")
	return if type(t) == "number" and t >= 1 then math.floor(t) else 0
end

local function levelOf(plot: Instance): number
	local l = plot:GetAttribute("LandLevel")
	return if type(l) == "number" and l >= 1 then math.floor(l) else 1
end

local function clearAnim(v: any)
	local a = v.anim
	v.anim = nil
	if a then
		for _, p in a.extras do
			p:Destroy()
		end
	end
end

local function stopFadeTweens(v: any)
	for _, tw in v.fadeTweens or {} do
		tw:Cancel()
	end
	v.fadeTweens = {}
end

local function clearWall(v: any)
	clearAnim(v)
	stopFadeTweens(v)
	if v.folder then
		v.folder:Destroy()
		v.folder = nil
	end
	v.pieces = {}
	v.drawnTier, v.drawnLevel, v.kitKey = 0, nil, nil
end

-- every BasePart's rest pose relative to the piece pivot (for scale / drop / fade)
local function capture(rec: any)
	rec.parts = {}
	local pivot = rec.model.WorldPivot
	for _, d in rec.model:GetDescendants() do
		if d:IsA("BasePart") then
			-- kit parts draw a SpecialMesh whose size ignores Part.Size: scale the mesh too
			local sm = d:FindFirstChildOfClass("SpecialMesh")
			table.insert(rec.parts, { p = d, rel = pivot:ToObjectSpace(d.CFrame), size = d.Size, t0 = d.Transparency,
				mesh = sm, meshScale = sm and sm.Scale })
		end
	end
end

-- s = uniform scale about the pivot, dy = lift, fade = 0 (as built) .. 1 (invisible)
local function poseRec(rec: any, s: number, dy: number, fade: number)
	local pivot = rec.model.WorldPivot * CFrame.new(0, dy, 0)
	for _, q in rec.parts do
		local rel = q.rel
		q.p.Size = q.size * s
		q.p.CFrame = pivot * CFrame.new(rel.Position * s) * rel.Rotation
		if q.mesh then
			q.mesh.Scale = q.meshScale * s
		end
		q.p.Transparency = q.t0 + (1 - q.t0) * fade
	end
end

-- M14P2 W1 front fade: show / hide the front run of a drawn wall (snap = no tween)
local function applyFade(v: any, on: boolean, snap: boolean?)
	v.faded = on
	stopFadeTweens(v)
	if v.anim then
		return -- a running build poses every part itself; finishView re-applies the fade
	end
	local k = if on then FADE_TO else 0
	local info = TweenInfo.new(FADE_TIME, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	for _, rec in v.pieces do
		if FADE_GROUPS[rec.piece.group] then
			for _, q in rec.parts do
				local want = q.t0 + (1 - q.t0) * k
				if snap or reduced() then
					q.p.Transparency = want
				elseif q.p.Transparency ~= want then
					local tw = TweenService:Create(q.p, info, { Transparency = want })
					table.insert(v.fadeTweens, tw)
					tw:Play()
				end
			end
		end
	end
	v.fadeChanges = (v.fadeChanges or 0) + 1
end

-- plot-local nest points (egg height) from the plot's Cradles when streamed in, else the default row
local function nestPoints(v: any): { Vector3 }
	local cf = v.plot:FindFirstChild("Cradles")
	local out = {}
	if cf and v.origin then
		for _, c in cf:GetChildren() do
			if c:IsA("PVInstance") then
				local lp = v.origin:PointToObjectSpace(c:GetPivot().Position)
				table.insert(out, Vector3.new(lp.X, 0, lp.Z))
			end
		end
	end
	if #out == 0 then
		out = DEFAULT_NESTS
	end
	return out
end

-- M14P2 W1: client time spent in this module (build steps + fade checks), read by debug "info" / "cost"
-- (M14P2 W3: declared before draw; retries / drawFails / giveUps / warnings count the draw retry)
local stats = { stepSec = 0, steps = 0, checkSec = 0, checks = 0, redraws = 0, lateDraws = 0, kitRedraws = 0, errors = 0, builds = 0,
	retries = 0, drawFails = 0, giveUps = 0, warnings = 0 }

-- M14P2 W3 (Q3 finding 3): the front run as plot-local blocking boxes {x0, x1, y0, y1, z0, z1} (footprint depth), with
-- the ART's height where the template carries it (ImportWalls: ArtSize; the arch's art box starts on the gate post
-- tops), else the nominal one (the plain-Part fallback). The arch blocks over the opening from ARCH_CLEAR, over the
-- gate posts from the post tops.
local function artY(kind: string, tier: number, nominal: number): number
	local tpl = template(kind, tier)
	local a = tpl and tpl:GetAttribute("ArtSize")
	return if typeof(a) == "Vector3" and a.Y > 0 then a.Y else nominal
end
local function frontSpans(pieces: { any }, tier: number): { any }
	local out = {}
	local gw, postY = Walls.GATE_W / 2, Walls.SIZES.gate_post.Y
	for _, p in pieces do
		if FADE_GROUPS[p.group] then
			local x0, x1, z0, z1 = Walls.footprint(p)
			local h = artY(p.kind, tier, p.size.Y)
			if p.kind == "arch" then
				local top = postY + h
				table.insert(out, { x0 = -gw, x1 = gw, y0 = Walls.ARCH_CLEAR, y1 = top, z0 = z0, z1 = z1 })
				table.insert(out, { x0 = x0, x1 = -gw, y0 = postY, y1 = top, z0 = z0, z1 = z1 })
				table.insert(out, { x0 = gw, x1 = x1, y0 = postY, y1 = top, z0 = z0, z1 = z1 })
			else
				table.insert(out, { x0 = x0, x1 = x1, y0 = 0, y1 = h, z0 = z0, z1 = z1 })
			end
		end
	end
	return out
end

local scheduleRetry: (v: any) -> () -- defined after guard (M14P2 W3)

-- M14P2 W3 (Q3 finding 2): a draw that throws keeps the old wall (nothing is cleared before the new one exists),
-- destroys its half-built Model and schedules a retry. Returns true when the plot shows the wall its attributes ask for.
local function noteFailure(v: any, tier: number, level: number, err: any)
	stats.errors += 1
	stats.drawFails += 1
	local f = v.failed
	if f and f.tier == tier and f.level == level then
		f.tries += 1
	else
		f = { tier = tier, level = level, tries = 1 }
		v.failed = f
		stats.warnings += 1
		warn(`[HAC] WallView: {v.plot.Name} tier {tier} draw failed, old wall kept, will retry: {err}`)
	end
	f.gen = (f.gen or 0) + 1
	f.err = tostring(err)
	scheduleRetry(v)
end

local function draw(v: any): boolean
	local plot = v.plot
	local tier = tierOf(plot)
	local level = levelOf(plot)
	if tier == 0 then
		clearWall(v)
		v.pending, v.failed = nil, nil
		v.drawnLevel = level -- "no wall at this level": a later tier rise at the same level may build
		return true
	end
	-- M14P2 W1: the wall is drawn only when its pieces exist; without a Floor (not streamed in yet) the plot is pending
	-- and drawn by its Floor's arrival. A known origin is kept (the Floor may stream out; the plot never moves).
	if plot:FindFirstChild("Floor") then
		v.origin = World.plotOrigin(plot)
	end
	if not v.origin then
		clearWall(v)
		v.pending = "floor"
		return false
	end
	v.pending = nil
	local origin = v.origin
	local folder = Instance.new("Model")
	folder.Name = plot.Name
	local newPieces = {}
	local ok, err = pcall(function()
		folder:SetAttribute("WallTier", tier)
		folder:SetAttribute("LandLevel", level)
		local set = kitSet(tier)
		folder:SetAttribute("WallSet", if set then set.Name else "parts") -- M13P3 B70: which art set drew this tier
		local pieces = Walls.layout(Land.bounds(level, Tuning))
		for i, piece in pieces do
			local m = buildPiece(piece, origin * piece.cframe, i, tier)
			m.Parent = folder
			local rec = { piece = piece, model = m, shown = true }
			capture(rec)
			table.insert(newPieces, rec)
		end
		v.newSpans = frontSpans(pieces, tier)
	end)
	if not ok then
		folder:Destroy() -- no half-built Model is left behind
		noteFailure(v, tier, level, err)
		return false
	end
	clearWall(v) -- only now: the new wall exists
	v.pieces = newPieces
	v.spans, v.newSpans = v.newSpans, nil
	v.failed = nil
	folder.Parent = root()
	v.folder = folder
	v.drawnTier, v.drawnLevel, v.kitKey = tier, level, kitKey(tier)
	v.nests = nestPoints(v)
	pcall(World.registerLights, folder)
	if v.faded then
		applyFade(v, true, true) -- a redraw while faded stays faded (no tween)
	end
	return true
end

-- the build sequence: a pure pose of time t (so a held clock gives exact stills) -------------------------------------
local function easeBack(u: number): number
	local c1, x = OVERSHOOT, u - 1
	return 1 + (c1 + 1) * x * x * x + c1 * x * x
end

local function ringParts(v: any): { BasePart }
	local out = {}
	for i = 1, RING_SEGMENTS do
		local p = part("WallRing", Vector3.new(1, 0.08, 0.5), CFrame.new(), RING_COLOR, Enum.Material.Neon)
		p.CastShadow = false
		p.Transparency = 1
		p.Parent = v.folder
		out[i] = p
	end
	return out
end

local function sparklePart(v: any): BasePart
	local p = part("WallSparkle", Vector3.new(0.9, 0.9, 0.9), CFrame.new(), SPARKLE_COLOR, Enum.Material.Neon)
	p.CastShadow = false
	p.Transparency = 1
	p.Parent = v.folder
	return p
end

local SFX_BAY = { "wall_bay_1", "wall_bay_2", "wall_bay_3", "wall_bay_4" }

-- the own plot's wall sounds flat (2D: a land-5 back wall is beyond Sfx's 60-stud hearing range); another plot's is
-- positioned (silent beyond 60 studs, like other players' hatches)
local function sound(name: string, at: Vector3, v: any)
	local Sfx = optional("Sfx")
	if Sfx and type(Sfx.play) == "function" then
		Sfx.play(name, if v and v.plot == World.ownPlot() then {} else { at = at })
	end
end

local function poseAt(v: any, t: number, prevT: number?)
	local a = v.anim
	if a.reduced then
		local fade = 1 - math.clamp(t / FADE, 0, 1)
		for _, rec in v.pieces do
			poseRec(rec, 1, 0, fade)
		end
		return t >= FADE
	end
	local leading = { L = nil, R = nil }
	local bayN = 0
	for _, rec in v.pieces do
		local p = rec.piece
		local dur = if p.kind == "arch" then Walls.ARCH_DROP else Walls.POP
		local u = (t - p.t) / dur
		if u <= 0 then
			if rec.shown then
				rec.model.Parent = nil
				rec.shown = false
			end
		else
			if not rec.shown then
				rec.model.Parent = v.folder
				rec.shown = true
			end
			local k = math.clamp(u, 0, 1)
			if p.kind == "arch" then
				local e = 1 - (1 - k) ^ 3
				poseRec(rec, 1, ARCH_LIFT * (1 - e), 1 - math.clamp(k * 3, 0, 1))
			else
				poseRec(rec, math.max(easeBack(k), 0.02), 0, 0)
			end
			if p.group == "sides" and u < 2.2 and (p.side == "L" or p.side == "R") then
				local cur = leading[p.side]
				if not cur or p.t > cur.piece.t then
					leading[p.side] = rec
				end
			end
		end
		-- sound when the clock crosses a piece's start (never while held or jumping backwards)
		-- (one wall_post for the pair of gate posts, wall_arch when the arch lands, bays rotate wall_bay_1..4 per step)
		local cueT = if p.kind == "arch" then p.t + Walls.ARCH_DROP else p.t
		if prevT and prevT < cueT and t >= cueT and p.side ~= "R" then
			local at = rec.model.WorldPivot.Position
			if p.kind == "gate_post" then
				sound("wall_post", at, v)
			elseif p.kind == "arch" then
				sound("wall_arch", at, v)
			elseif string.sub(p.kind, 1, 4) == "bay_" then
				bayN += 1
				sound(SFX_BAY[((a.bays + bayN - 1) % 4) + 1], at, v)
			end
		end
	end
	a.bays += bayN
	-- sparkles on the two leading edges of the sides
	for i, side in { "L", "R" } do
		local sp = a.sparkles[i]
		local rec = leading[side]
		if rec then
			local u = (t - rec.piece.t) / Walls.POP
			local top = rec.model.WorldPivot * CFrame.new(0, rec.piece.size.Y + 0.6, rec.piece.size.Z / 2)
			local pulse = 1.6 + 1.0 * math.abs(math.sin(u * math.pi))
			sp.Size = Vector3.new(pulse, pulse, pulse)
			sp.CFrame = top * CFrame.Angles(math.rad(45), t * 6, math.rad(45))
			sp.Transparency = math.clamp(0.15 + (u / 2.2) * 0.85, 0, 1)
		else
			sp.Transparency = 1
		end
	end
	-- the ground ring
	local r0, rd = Walls.TIMING.ring[1], Walls.TIMING.ring[2]
	local ur = (t - r0) / rd
	if prevT and prevT < r0 and t >= r0 then
		sound("wall_ring", v.origin.Position, v)
	end
	for i, seg in a.ring do
		if ur <= 0 or ur >= 1 then
			seg.Transparency = 1
		else
			local e = 1 - (1 - ur) ^ 2
			local radius = a.ringR0 + (a.ringR1 - a.ringR0) * e
			local ang = (i - 1) / RING_SEGMENTS * 2 * math.pi
			local len = 2 * math.pi * radius / RING_SEGMENTS * 1.08 -- overlapping: one continuous band
			seg.Size = Vector3.new(len, 0.08, 0.5 + 1.5 * (1 - ur))
			seg.CFrame = a.ringCentre * CFrame.Angles(0, ang, 0) * CFrame.new(0, 0, -radius)
			seg.Transparency = 0.25 + 0.75 * ur
		end
	end
	return t >= Walls.total()
end

local function stopStepIfIdle()
	for _, v in views do
		if v.anim then
			return
		end
	end
	if stepConn then
		stepConn:Disconnect()
		stepConn = nil
	end
end

-- snap a running build to its end (the finished wall, no ring, no sparkle)
local function finishView(v: any)
	if not v.anim then
		return
	end
	clearAnim(v)
	for _, rec in v.pieces do
		if not rec.shown then
			rec.model.Parent = v.folder
			rec.shown = true
		end
		poseRec(rec, 1, 0, 0)
	end
	-- M14P2 W3: the wall stands solid (as built) for REST_AFTER_BUILD s; checkFade then fades it by the tween if wanted
	v.faded = false
	v.restUntil = os.clock() + REST_AFTER_BUILD
end

local function step()
	local now = os.clock()
	stats.steps += 1
	for _, v in views do
		local a = v.anim
		if a then
			local t
			if debugClock.hold then
				t = debugClock.hold
			else
				a.clock += (now - a.last) * debugClock.scale
				t = a.clock
			end
			a.last = now
			local ok, done = pcall(poseAt, v, t, if debugClock.hold then nil else a.prevT)
			a.prevT = t
			if not ok then
				warn("[HAC] WallView: " .. tostring(done))
				finishView(v)
			elseif done and not debugClock.hold then
				finishView(v)
			end
		end
	end
	stopStepIfIdle()
	stats.stepSec += os.clock() - now
end

local function startBuild(v: any, forceReduced: boolean?)
	local wasFaded = v.faded
	v.faded = false -- M14P2 W3: a build shows its wall whole (no fade until REST_AFTER_BUILD after it ends)
	if not draw(v) or not v.folder then
		v.faded = wasFaded -- the old wall (kept by a failed draw) keeps its look
		return false
	end
	stopFadeTweens(v)
	stats.builds += 1
	local red = forceReduced == true or reduced()
	local a = { clock = 0, last = os.clock(), prevT = -1, reduced = red, extras = {}, ring = {}, sparkles = {}, bays = 0 }
	v.anim = a
	if not red then
		a.ring = ringParts(v)
		a.sparkles = { sparklePart(v), sparklePart(v) }
		for _, p in a.ring do
			table.insert(a.extras, p)
		end
		for _, p in a.sparkles do
			table.insert(a.extras, p)
		end
		local lx0, lx1, lz0 = Walls.landRect(Land.bounds(v.drawnLevel, Tuning))
		local cz = (lz0 + Walls.FRONT_Z) / 2
		a.ringCentre = v.origin * CFrame.new(0, 0.06, cz)
		local reach = math.max(lx1 - lx0, Walls.FRONT_Z - lz0) / 2
		a.ringR0, a.ringR1 = reach * 0.9, reach + 22
	else
		sound("wall_ring", v.origin.Position, v) -- the fade's one quiet confirmation (not a motion cue)
	end
	poseAt(v, 0, nil)
	if not stepConn then
		stepConn = RunService.RenderStepped:Connect(step)
	end
	return true
end

local function watching(v: any): boolean
	local cam = Workspace.CurrentCamera
	local origin = v.origin
	if not origin then
		local ok, o = pcall(World.plotOrigin, v.plot)
		origin = if ok then o else nil
	end
	return cam ~= nil and origin ~= nil and (cam.CFrame.Position - origin.Position).Magnitude <= WATCH
end

-- one guarded call: an error in one plot's view is reported and never stops another plot (M14P2 W1)
local function guard(fn: (...any) -> ...any, ...: any)
	local ok, err = pcall(fn, ...)
	if not ok then
		stats.errors += 1
		stats.warnings += 1
		warn("[HAC] WallView: " .. tostring(err))
	end
end

-- M14P2 W3 (Q3 finding 2): a failed draw is retried after RETRY_GAPS[tries] s (one timer per failure, the newest wins;
-- never a tight loop). After the last gap only a kit change (recheckKit) or an attribute change (refresh) retries.
local function retryDraw(v: any)
	if v.failed and views[v.plot] == v and not v.anim then
		stats.retries += 1
		if draw(v) then
			v.lastChange = "retry"
		end
	end
end
scheduleRetry = function(v: any)
	local f = v.failed
	local gap = RETRY_GAPS[f.tries]
	if not gap then
		stats.giveUps += 1
		stats.warnings += 1
		warn(`[HAC] WallView: {v.plot.Name} draw still failing after {f.tries} tries; waiting for a kit or plot change`)
		return
	end
	local gen = f.gen
	task.delay(gap, function()
		if v.failed == f and f.gen == gen then
			guard(retryDraw, v)
		end
	end)
end

-- attribute change on a plot: a tier rise while watched builds; anything else redraws at once (a running build ends)
local function refresh(v: any)
	local tier, level = tierOf(v.plot), levelOf(v.plot)
	if tier == v.drawnTier and level == v.drawnLevel then
		local f = v.failed
		if f and (f.tier ~= tier or f.level ~= level) then
			v.failed = nil -- back to the wall that stands (a pending retry of another tier / level stops)
		end
		return
	end
	-- WallBuild (server, Game.setWallTier): only a tier earned live builds; a claim / load / reconnect draws at once
	if tier > (v.drawnTier or 0) and tier > 0 and level == (v.drawnLevel or level) and v.plot:GetAttribute("WallBuild") == tier and watching(v) then
		v.lastChange = if startBuild(v) then "build" else "failed"
	else
		v.lastChange = if draw(v) then "redraw" else (if v.pending then "pending" else "failed")
	end
	stats.redraws += 1
	stopStepIfIdle()
end

-- a pending plot's Floor arrived (or anything that makes it drawable): draw at once, never the build sequence
local function lateDraw(v: any)
	if v.pending and tierOf(v.plot) > 0 then
		if draw(v) and v.folder then
			v.lastChange = "late"
			stats.lateDraws += 1
		end
	end
end

local function watch(plot: Instance)
	if views[plot] or not plot:IsA("Model") then
		return
	end
	local v = { plot = plot, pieces = {}, drawnTier = 0, drawnLevel = levelOf(plot), conns = {}, fadeTweens = {} }
	views[plot] = v
	for _, name in { "WallTier", "LandLevel" } do
		table.insert(v.conns, plot:GetAttributeChangedSignal(name):Connect(function()
			guard(refresh, v)
		end))
	end
	-- M14P2 W1: the Floor streaming in draws a pending wall (the plot model replicates before its parts)
	table.insert(v.conns, plot.ChildAdded:Connect(function(c)
		if v.pending and c.Name == "Floor" then
			guard(lateDraw, v)
		end
	end))
	table.insert(v.conns, plot.AncestryChanged:Connect(function()
		if not plot:IsDescendantOf(Workspace) then
			clearWall(v)
			for _, c in v.conns do
				c:Disconnect()
			end
			views[plot] = nil
			stopStepIfIdle()
		end
	end))
	if tierOf(plot) > 0 then
		draw(v) -- a wall that already stands when this client arrives: drawn at once (or pending until its Floor)
		v.lastChange = if v.folder then "join" elseif v.failed then "failed" else "pending"
	end
end

-- M14P2 W1: wall templates that arrive (or change) after walls were drawn: redraw every drawn wall whose key changed
local kitDirty = false
local function recheckKit()
	kitDirty = false
	for _, v in views do
		-- M14P2 W3: a plot whose last draw failed is retried on any kit change too
		if not v.anim and (v.failed or (v.folder and v.drawnTier > 0 and kitKey(v.drawnTier) ~= v.kitKey)) then
			guard(function()
				if draw(v) then
					v.lastChange = "kit"
					stats.kitRedraws += 1
				end
			end)
		end
	end
end
local function onAssetChanged(d: Instance)
	if kitDirty then
		return
	end
	if d.Name == "Walls" or d.Name == "Assets" or d:FindFirstAncestor("Walls") then
		kitDirty = true
		task.delay(0.25, recheckKit) -- a set arrives as many instances: one recheck after the burst
	end
end

-- M14P2 W1 front fade --------------------------------------------------------------------------------------------------
-- M14P2 W3 (lead's rulings after Q3): the front fades only when ALL hold: (a) the camera is outside the wall and within
-- FADE_REACH of the front run's box; (b) a nest lies within the camera's view cone (FACE_COS); (c) that nest's sight
-- line passes through one of the run's boxes (v.spans: plot-local, art heights, full depth): frontBlocks below.
--
-- the segment a..b (plot-local) passes through the axis-aligned box s grown by `m` (slab test; the front run's pieces
-- are axis-aligned in plot space, posts with their full depth)
local function segmentHitsBox(a: Vector3, b: Vector3, s: any, m: number): boolean
	local t0, t1 = 0, 1
	for _, ax in { { a.X, b.X, s.x0, s.x1 }, { a.Y, b.Y, s.y0, s.y1 }, { a.Z, b.Z, s.z0, s.z1 } } do
		local p, d, lo, hi = ax[1], ax[2] - ax[1], ax[3] - m, ax[4] + m
		if math.abs(d) < 1e-9 then
			if p < lo or p > hi then
				return false
			end
		else
			local u0, u1 = (lo - p) / d, (hi - p) / d
			if u0 > u1 then
				u0, u1 = u1, u0
			end
			t0, t1 = math.max(t0, u0), math.min(t1, u1)
			if t0 > t1 then
				return false
			end
		end
	end
	return true
end

-- plot-local camera `cam` and look direction `look`; returns the answer and why ("blocked", "clear", "away", "far", ...)
local function frontBlocks(v: any, cam: Vector3, look: Vector3, faded: boolean): (boolean, string)
	local fz = Walls.FRONT_Z
	local spans = v.spans
	if not spans or #spans == 0 then
		return false, "nospans"
	end
	local margin = if faded then 1.0 else 0.3 -- hysteresis: no flicker at the edge
	if cam.Z <= fz + 1 then
		return false, "inside"
	end
	local bx0, bx1, by1 = math.huge, -math.huge, 0
	for _, s in spans do
		bx0, bx1, by1 = math.min(bx0, s.x0), math.max(bx1, s.x1), math.max(by1, s.y1)
	end
	local near = Vector3.new(math.clamp(cam.X, bx0, bx1), math.clamp(cam.Y, 0, by1), math.clamp(cam.Z, fz, fz + 2))
	if (cam - near).Magnitude > FADE_REACH + (if faded then 2 else 0) then
		return false, "far"
	end
	local faceCos = if faded then FACE_COS - 0.1 else FACE_COS
	local facing = false
	for _, n in v.nests or DEFAULT_NESTS do
		local np = Vector3.new(n.X, n.Y + NEST_LIFT, n.Z)
		local d = np - cam
		if d.Magnitude > 1e-3 and look:Dot(d.Unit) >= faceCos then
			facing = true
			for _, s in spans do
				if segmentHitsBox(cam, np, s, margin) then
					return true, "blocked"
				end
			end
		end
	end
	return false, if facing then "clear" else "away"
end

-- the fade decision for camera CFrame `camCF` (world) on view v (the own plot); also used by the debug "fadeEval"
local function fadeWanted(v: any, camCF: CFrame, faded: boolean): (boolean, string)
	if v.anim then
		return false, "building"
	end
	if os.clock() < (v.restUntil or 0) then
		return false, "rest"
	end
	local lp = v.origin:PointToObjectSpace(camCF.Position)
	local look = v.origin:VectorToObjectSpace(camCF.LookVector)
	return frontBlocks(v, lp, look, faded)
end

local fadeForce: boolean? = nil -- Studio debug "fade": force on / off (nil = the camera decides)
local function checkFade()
	local t0 = os.clock()
	stats.checks += 1
	local own = World.ownPlot()
	local cam = Workspace.CurrentCamera
	for plot, v in views do
		local want = false
		if plot == own and v.folder and v.origin and cam then
			if fadeForce ~= nil then
				want = fadeForce
			else
				want, v.fadeWhy = fadeWanted(v, cam.CFrame, v.faded == true)
			end
		end
		if want ~= (v.faded == true) then
			guard(applyFade, v, want)
		end
	end
	stats.checkSec += os.clock() - t0
end

-- API -----------------------------------------------------------------------------------------------------------------
function WallView.finish()
	for _, v in views do
		finishView(v)
	end
	stopStepIfIdle()
end

local function plotByArg(a: any): Instance?
	local plots = Workspace:FindFirstChild("HAC_World") and Workspace.HAC_World:FindFirstChild("Plots")
	if type(a) == "number" and plots then
		return plots:FindFirstChild("Plot" .. a)
	end
	return World.ownPlot()
end

local function info(): any
	local out = {}
	for plot, v in views do
		local parts = 0
		if v.folder then
			for _, d in v.folder:GetDescendants() do
				parts += if d:IsA("BasePart") then 1 else 0
			end
		end
		out[plot.Name] = { tier = v.drawnTier, level = v.drawnLevel, pieces = #v.pieces, parts = parts,
			animating = v.anim ~= nil, t = v.anim and v.anim.prevT or nil, reduced = v.anim and v.anim.reduced or nil,
			lastChange = v.lastChange, set = v.folder and v.folder:GetAttribute("WallSet"), pending = v.pending or false,
			faded = v.faded == true, own = plot == World.ownPlot(),
			fadeWhy = v.fadeWhy, rest = math.max(0, (v.restUntil or 0) - os.clock()), -- M14P2 W3
			failed = v.failed and { tier = v.failed.tier, tries = v.failed.tries, err = v.failed.err } or false }
	end
	local owned = {}
	for _, v in views do
		if v.folder then
			owned[v.folder] = true
		end
	end
	local loose = 0
	for _, d in root():GetChildren() do
		loose += if owned[d] then 0 else 1
	end
	return { plots = out, folders = #root():GetChildren(), orphanFolders = loose, kit = template("bay_low", 1) ~= nil,
		clock = { hold = debugClock.hold, scale = debugClock.scale },
		stats = { stepMs = stats.stepSec * 1000, steps = stats.steps, checkMs = stats.checkSec * 1000, checks = stats.checks,
			redraws = stats.redraws, builds = stats.builds, lateDraws = stats.lateDraws, kitRedraws = stats.kitRedraws, errors = stats.errors,
			retries = stats.retries, drawFails = stats.drawFails, giveUps = stats.giveUps, warnings = stats.warnings } }
end

-- Studio debug: build (opts {plot = n, reduced = bool, hold = t, scale = k}) replays the sequence on a plot's current
-- wall; finish snaps; info lists every view; clock ({hold = t | false, scale = k}) holds / scales the build clock
-- (stills); motion (bool) sets the client's Less motion like the Settings switch; fade (true | false | "auto") forces
-- the own front fade on / off or gives it back to the camera (M14P2 W1).
function WallView.debug(cmd: string, a: any): any
	if not RunService:IsStudio() then
		return nil
	end
	local opts = if type(a) == "table" then a else {}
	if cmd == "build" then
		local plot = plotByArg(opts.plot)
		local v = plot and views[plot]
		if not v or tierOf(plot) == 0 then
			return { ok = false, err = "no_wall" }
		end
		if opts.hold ~= nil or opts.scale ~= nil then
			debugClock.hold = if type(opts.hold) == "number" then opts.hold else nil
			debugClock.scale = tonumber(opts.scale) or 1
		end
		return { ok = startBuild(v, opts.reduced == true), plot = plot.Name }
	elseif cmd == "finish" then
		WallView.finish()
		return info()
	elseif cmd == "clock" then
		debugClock.hold = if type(opts.hold) == "number" then opts.hold else nil
		debugClock.scale = tonumber(opts.scale) or debugClock.scale
		if debugClock.hold then
			step()
		end
		return { hold = debugClock.hold, scale = debugClock.scale }
	elseif cmd == "kit" then
		-- true: walls_v1 meshes where installed (default); false: the plain Part version (comparison captures)
		WallView.useKit = a ~= false
		for _, v in views do
			if tierOf(v.plot) > 0 then
				guard(draw, v)
			end
		end
		return WallView.useKit
	elseif cmd == "fade" then
		fadeForce = if a == true then true elseif a == false then false else nil
		checkFade()
		return info()
	elseif cmd == "fadeEval" then
		-- M14P2 W3: the fade decision for each given camera CFrame (world) on the own plot, as if not faded yet
		-- (a = { CFrame, ... }); the camera is not moved. Returns { {want, why}, ... } and the run's boxes.
		local v = views[World.ownPlot() :: any]
		if not (v and v.folder and v.origin) then
			return { ok = false, err = "no_own_wall" }
		end
		local out = {}
		for i, cf in (if type(a) == "table" then a else {}) do
			local want, why = frontBlocks(v, v.origin:PointToObjectSpace(cf.Position), v.origin:VectorToObjectSpace(cf.LookVector), false)
			out[i] = { want, why }
		end
		return { ok = true, results = out, spans = v.spans }
	elseif cmd == "motion" then
		UI.Motion.setProfile(a == true)
		return UI.Motion.reduced
	elseif cmd == "info" then
		return info()
	end
	return nil
end

local started = false
function WallView.start()
	if started then
		return
	end
	started = true
	-- M14P2 W1: templates arriving after the first draw (ReplicatedStorage is not streamed, but it can finish replicating
	-- after this client starts)
	HAC.DescendantAdded:Connect(onAssetChanged)
	HAC.DescendantRemoving:Connect(onAssetChanged)
	task.spawn(function()
		local worldRoot = Workspace:WaitForChild("HAC_World", 60)
		local plots = worldRoot and worldRoot:WaitForChild("Plots", 60)
		if not plots then
			warn("[HAC] WallView: no Plots folder")
			return
		end
		plots.ChildAdded:Connect(function(p)
			guard(watch, p)
		end)
		for _, p in plots:GetChildren() do
			guard(watch, p) -- each plot under its own guard: one plot's error never stops the others
		end
		-- the front fade: a camera check every FADE_CHECK s (cheap: one transform + five line tests on the own plot)
		while true do
			task.wait(FADE_CHECK)
			local ok, err = pcall(checkFade)
			if not ok then
				stats.errors += 1
				warn("[HAC] WallView fade: " .. tostring(err))
				task.wait(5)
			end
		end
	end)
end

return WallView
