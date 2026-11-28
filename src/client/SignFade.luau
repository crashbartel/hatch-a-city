--!nonstrict
-- M15 Part B, ST3 (QB2 F2, ruling R15-47; fix round 2 after RE1, ruling R15-53): a street sign that the camera is right
-- behind, or that hides the avatar from the camera, fades for this player only and comes back, in the see-through
-- family (SeeThrough.luau).
--   * Why: the sign boards (fingerpost arms, Maple Lane blades, plot entrance signs) are CanCollide false, so Roblox's
--     camera never stops in front of them: with the avatar at a crossing ramp the follow camera parked 0.8 to 2 studs
--     behind a fingerpost's "Town Board" arm and the board filled 45 to 70 % of the screen (QB2, ST3 BEFORE stills).
--   * The rule (pure, `SignFade.rule`, pinned by src/tests/SignFadeSpec.luau), every CHECK s: a sign unit is WANTED
--     faded when the camera lies within NEAR_ENTER studs of one of its boards' boxes, or the segment camera -> avatar
--     head crosses a board's box grown by SEG_ENTER. A faded unit stays wanted until the camera is NEAR_LEAVE away and
--     the segment misses the box grown by SEG_LEAVE (hysteresis), and then HOLD s more. Only units within REACH studs
--     of the camera are tested. Units with a board within NEAR_FAST studs of the camera are also tested every FRAME
--     (render step, after the camera) for a NEW fade, so a fast orbit does not show a board for a whole CHECK.
--   * The look: the same as a faded building (SeeThrough: FADE_TO 0.95, FADE_TIME 0.25 s, quad-out, in and out; "Less
--     motion" fades too, opacity is not motion). Parts: LocalTransparencyModifier k -> k + (1 - k) * FADE_TO * a. The
--     words are SurfaceGuis, which a part's modifier does not touch, so every GuiObject under the unit's SurfaceGuis
--     fades its own BackgroundTransparency / TextTransparency / TextStrokeTransparency / ImageTransparency the same way.
--   * Units (fix round 2, RE1 SF3): every instance tagged `HAC_SignUnit` (CollectionService, set by the builders) is
--     one unit: the root (a part or a Model) and ALL its descendant parts and labels fade together; the boards (the
--     tested boxes) are its parts carrying a SurfaceGui. FALLBACK for untagged signs (today's names): in
--     HAC_World.Street.Props a part carrying a SurfaceGui belongs to the group `R.group(name)`: the sibling Model named
--     by its name up to the last "_" when that exists (an arm "Fingerpost_LeftN_TownBoard" -> the post
--     "Fingerpost_LeftN": the pole, all three arms and their tips are ONE unit, RE1 SF2), else its stem (a blade
--     "StreetSign_Board" -> "StreetSign": board, post, caps); the group is every sibling named <group> or <group>_*
--     (not the `_Collider`s). HAC_World.Plots.<plot>: every Model (not Items / Decor) holding a part with a
--     SurfaceGui, whole; HAC_ClientFX.MapleSign_*, whole. No part is ever in two units. A faded unit re-collects its
--     members on every check, so a part or label rebuilt while faded fades at once.
--   * Never fight, never leave a value behind (RE1 SF1; `SignFade.own`, pure, pinned by the spec): k is read before
--     the first write and the value written is read back (w). A value that no longer reads w was written by another
--     writer (HatchSequence's shared stage saves a plot post's value once, writes 1 and later writes the saved value
--     back): it is skipped, never fought, and its record is KEPT. When the unit ends (faded back to 0), every value
--     still reading w gets k; a value another writer still holds goes on the module's `pending` list. Every check walks
--     that list: a value that reads w again (the other writer gave it back) gets k; an instance that left is dropped. A
--     new fade that meets a pending value takes it over with its real k. So no other writer of the same property can
--     leave a sign faded (or keep our value) for good. Other writers checked (fix round 2): HatchSequence's stage
--     (LocalTransparencyModifier and SurfaceGui.Enabled on the plot's Sign / EntrancePost: handled; Enabled is never
--     written here), World.applySign (creates / destroys the MapleSign Model, writes no transparency), the day / night
--     and snow switches (Color, Material, TextureId, Light.Enabled only), the stock board's live labels (Boards.luau:
--     Text and new rows, no transparency; the board is not a unit today), SeeThrough and FarPlots (plot Items / Decor
--     only, never a sign part).
-- API: SignFade.start(); SignFade.debug(cmd, a) (Studio only, also the BindableFunction LocalPlayer.HAC_SignFadeDebug):
-- "info" | "off" | "on" | "check" | "fast" (a = false: no per-frame near test, for before / after comparisons).
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local Players = game:GetService("Players")
local CollectionService = game:GetService("CollectionService")

local SignFade = {}
SignFade.TAG = "HAC_SignUnit"

------------------------------------------------------------------------------------------------------- the pure rule
local R = {}
SignFade.rule = R
R.CONST = {
	CHECK = 0.15, -- s between checks (SeeThrough's)
	FADE_TO = 0.95, -- SeeThrough's FADE_TO
	FADE_TIME = 0.25, -- s, in and out (SeeThrough's)
	NEAR_ENTER = 2.5, -- studs from the board's box: the camera is "right behind" it
	NEAR_LEAVE = 4.0,
	SEG_ENTER = 0.25, -- studs the box grows for the camera -> head segment test
	SEG_LEAVE = 1.0,
	HOLD = 0.3, -- s a unit stays faded after it is no longer wanted
	REACH = 40, -- studs: farther units are not tested
	NEAR_FAST = 10, -- studs: units with a board this close are tested every frame for a new fade
}

-- distance from point p to the box (cf, size); 0 inside
function R.boxDistance(cf: CFrame, size: Vector3, p: Vector3): number
	local lp = cf:PointToObjectSpace(p)
	local dx = math.max(math.abs(lp.X) - size.X / 2, 0)
	local dy = math.max(math.abs(lp.Y) - size.Y / 2, 0)
	local dz = math.max(math.abs(lp.Z) - size.Z / 2, 0)
	return math.sqrt(dx * dx + dy * dy + dz * dz)
end

-- one slab of the segment test: narrows [t0, t1] (nil = the segment misses). No table per call (RE1 N-c)
local function slab(h: number, o: number, v: number, t0: number, t1: number): (number?, number?)
	if math.abs(v) < 1e-9 then
		if math.abs(o) > h then
			return nil, nil
		end
		return t0, t1
	end
	local u0, u1 = (-h - o) / v, (h - o) / v
	if u0 > u1 then
		u0, u1 = u1, u0
	end
	t0, t1 = math.max(t0, u0), math.min(t1, u1)
	if t0 > t1 then
		return nil, nil
	end
	return t0, t1
end

-- does the segment a -> b pass through the box (cf, size) grown by g on every side? (slab test in the box's frame)
function R.segmentHits(cf: CFrame, size: Vector3, a: Vector3, b: Vector3, g: number): boolean
	local la, lb = cf:PointToObjectSpace(a), cf:PointToObjectSpace(b)
	local d = lb - la
	local t0, t1 = slab(size.X / 2 + g, la.X, d.X, 0, 1)
	if not t0 then
		return false
	end
	t0, t1 = slab(size.Y / 2 + g, la.Y, d.Y, t0, t1 :: number)
	if not t0 then
		return false
	end
	t0 = slab(size.Z / 2 + g, la.Z, d.Z, t0, t1 :: number)
	return t0 ~= nil
end

-- wanted faded? `faded` = the unit is faded now (the leave margins apply). Returns (wanted, why)
function R.wants(cf: CFrame, size: Vector3, cam: Vector3, head: Vector3?, faded: boolean): (boolean, string?)
	local C = R.CONST
	if R.boxDistance(cf, size, cam) <= (if faded then C.NEAR_LEAVE else C.NEAR_ENTER) then
		return true, "near"
	end
	if head and R.segmentHits(cf, size, cam, head, if faded then C.SEG_LEAVE else C.SEG_ENTER) then
		return true, "between"
	end
	return false, nil
end

-- the target after the hold: wanted now -> 1; else a faded unit keeps 1 until HOLD s after it was last wanted
function R.target(wanted: boolean, now: number, lastWanted: number?): number
	if wanted then
		return 1
	end
	if lastWanted and now - lastWanted < R.CONST.HOLD then
		return 1
	end
	return 0
end

-- the fade curve (quad-out on the way in, the same curve back) and the value written over own value k
function R.ease(a: number): number
	a = math.clamp(a, 0, 1)
	return 1 - (1 - a) * (1 - a)
end
function R.value(k: number, a: number, fadeTo: number?): number
	return k + (1 - k) * (fadeTo or R.CONST.FADE_TO) * R.ease(a)
end
-- the hardware stem of a board's name ("StreetSign_Board" -> "StreetSign"; an arm keeps its own name)
function R.stem(name: string): string
	local s = string.match(name, "^(.+)_Board$")
	return s or name
end
-- the fallback group of an untagged street board: the sibling named by its name up to the last "_" when
-- `hasSibling(that)` (a fingerpost arm -> its post), else its stem (a blade's board -> "StreetSign")
function R.group(name: string, hasSibling: (string) -> boolean): string
	local parent = string.match(name, "^(.+)_[^_]+$")
	if parent and hasSibling(parent) then
		return parent
	end
	return R.stem(name)
end
-- is `name` a member of `group` (the group itself or <group>_*, never a _Collider)?
function R.member(name: string, group: string): boolean
	if string.sub(name, -9) == "_Collider" then
		return false
	end
	return name == group or string.sub(name, 1, #group + 1) == group .. "_"
end

------------------------------------------------------------------------------------------- ownership (pure, RE1 SF1)
-- Works on anything indexable: `inst[pr]` reads / writes the value, `inst.Parent ~= nil` = still there (an Instance in
-- the game, a plain table in the spec). st = { pending = { [inst] = { [pr] = { k, w } } } }; vals (one record) =
-- { [inst] = { [pr] = { k, w } | false } } (false = hidden by someone when first met: never touched).
local O = {}
SignFade.own = O
function O.new()
	return { pending = {} }
end
local function alive(inst: any): boolean
	return inst.Parent ~= nil
end
-- write fade level a to one value of a record: "write" | "foreign" (another writer holds it: skipped, kept) |
-- "hidden" | "skip"
function O.write(st, vals, inst: any, pr: string, a: number, fadeTo: number?): string
	local byInst = vals[inst]
	if not byInst then
		byInst = {}
		vals[inst] = byInst
	end
	local cur = inst[pr]
	local v = byInst[pr]
	if v == false then
		return "skip"
	end
	if v == nil then
		local pend = st.pending[inst]
		local p = pend and pend[pr]
		if p then
			pend[pr] = nil
			if next(pend) == nil then
				st.pending[inst] = nil
			end
		end
		-- fix round 3 (RE1 RR-1): an earlier record's pending value is taken over only while it still reads our last
		-- value w (given back) or is held at 1 (the other writer still holds it, it will give back w). Anything else means
		-- the other writer has written its own value since (e.g. the hatch stage first ghosted the sign at 0.3, so that
		-- record's k was the stage's temporary 0.3, and the stage gave back its saved 0): the entry is stale, dropped, and
		-- a fresh record starts from the value the part reads now
		if p and (cur == p.w or cur >= 1) then
			v = { k = p.k, w = p.w }
		else
			if cur >= 1 then
				byInst[pr] = false
				return "hidden"
			end
			v = { k = cur, w = cur }
		end
		byInst[pr] = v
	end
	if cur ~= v.w then
		return "foreign" -- someone else wrote it after us: never fought, the record is kept (it may give w back)
	end
	local want = R.value(v.k, a, fadeTo)
	if cur ~= want then
		inst[pr] = want
	end
	v.w = inst[pr] -- read back: the engine stores a float
	return "write"
end
-- the record ends (the unit faded back to 0): a value still reading w gets k; a value another writer holds goes on the
-- pending list. Returns (restored, pended)
function O.release(st, vals): (number, number)
	local restored, pended = 0, 0
	for inst, byInst in vals do
		if alive(inst) then
			for pr, v in byInst do
				if v then
					if inst[pr] == v.w then
						if inst[pr] ~= v.k then
							inst[pr] = v.k
						end
						restored += 1
					else
						local pend = st.pending[inst]
						if not pend then
							pend = {}
							st.pending[inst] = pend
						end
						pend[pr] = { k = v.k, w = v.w }
						pended += 1
					end
				end
			end
		end
	end
	table.clear(vals)
	return restored, pended
end
-- every check: a pending value that reads w again (its other writer gave it back) gets k; an instance that left is
-- dropped. A pending value that reads anything else waits (its writer still holds it). Returns (restored, left)
function O.walk(st): (number, number)
	local restored, left = 0, 0
	for inst, pend in st.pending do
		if not alive(inst) then
			st.pending[inst] = nil
		else
			for pr, p in pend do
				if inst[pr] == p.w then
					inst[pr] = p.k
					pend[pr] = nil
					restored += 1
				else
					left += 1
				end
			end
			if next(pend) == nil then
				st.pending[inst] = nil
			end
		end
	end
	return restored, left
end

------------------------------------------------------------------------------------------------------- the client
local GUI_PROPS = {
	Frame = { "BackgroundTransparency" },
	TextLabel = { "BackgroundTransparency", "TextTransparency", "TextStrokeTransparency" },
	TextButton = { "BackgroundTransparency", "TextTransparency", "TextStrokeTransparency" },
	ImageLabel = { "BackgroundTransparency", "ImageTransparency" },
	ImageButton = { "BackgroundTransparency", "ImageTransparency" },
}

-- unit = { key, collect = () -> (parts, boards), boards, parts, a, target, lastWanted, why, vals }
local units: { [string]: any } = {}
local own = O.new()
local enabled = true
local fast = true
local started = false
local stepBound = false
local nearUnits: { any } = {}
local stats = { checks = 0, scans = 0, fades = 0, foreign = 0, writes = 0, tested = 0, frameTests = 0, frameFades = 0,
	pendingMade = 0, pendingRestored = 0, refreshed = 0 }
local lastScan = -math.huge
local SCAN_EVERY = 2 -- s: the unit list is rebuilt this often, and at once when a tagged sign or a street prop appears
local dirty = false
local propsWatched: Instance? = nil

local function world(): Instance?
	return Workspace:FindFirstChild("HAC_World")
end

local function hasGui(p: Instance): boolean
	return p:FindFirstChildWhichIsA("SurfaceGui") ~= nil
end

-- parts and boards of a set of roots, skipping parts another unit claimed (claimed: part -> unit key; nil = no claims)
local function gather(roots: { Instance }, claimed: { [Instance]: string }?, key: string?): ({ BasePart }, { BasePart })
	local parts, boards = {}, {}
	local function take(p: Instance)
		local owner = claimed and claimed[p]
		if p:IsA("BasePart") and not (owner and owner ~= key) then
			table.insert(parts, p)
			if hasGui(p) then
				table.insert(boards, p)
			end
		end
	end
	for _, r in roots do
		take(r)
		for _, d in r:GetDescendants() do
			take(d)
		end
	end
	return parts, boards
end

local function streetGroupRoots(props: Instance, group: string): { Instance }
	local roots = {}
	for _, s in props:GetChildren() do
		if R.member(s.Name, group) then
			table.insert(roots, s)
		end
	end
	return roots
end

local function scan()
	stats.scans += 1
	dirty = false
	local found: { [string]: any } = {}
	local claimed: { [Instance]: string } = {} -- part -> the unit key that owns it (no part in two units)
	local function add(key: string, collect)
		local parts, boards = collect()
		if #boards == 0 then
			return
		end
		for _, p in parts do
			claimed[p] = key
		end
		found[key] = { collect = collect, parts = parts, boards = boards }
	end
	-- 1. tagged units (HAC_SignUnit, set by SignKit.apply / SignKit.markUnit in the recipes): a tagged instance inside
	-- another tagged one belongs to the outer one (gathered with its descendants); tagged siblings with the same
	-- attribute SignUnit form ONE unit (a fingerpost's pole, arms and tips; a blade's board, post and caps)
	local groups: { [string]: { Instance } } = {}
	for _, root in CollectionService:GetTagged(SignFade.TAG) do
		if root:IsDescendantOf(Workspace) then
			local up, nested = root.Parent, false
			while up and up ~= Workspace do
				if CollectionService:HasTag(up, SignFade.TAG) then
					nested = true
					break
				end
				up = up.Parent
			end
			if not nested then
				local g = root:GetAttribute("SignUnit")
				local key = if type(g) == "string" and root.Parent then "tag:" .. root.Parent:GetFullName() .. "/" .. g
					else "tag:" .. root:GetFullName()
				groups[key] = groups[key] or {}
				table.insert(groups[key], root)
			end
		end
	end
	for key, roots in groups do
		add(key, function()
			return gather(roots, claimed, key)
		end)
	end
	-- 2. fallback: untagged street boards, grouped (a fingerpost: pole + arms + tips; a blade: board + post + caps)
	local w = world()
	local street = w and w:FindFirstChild("Street")
	local props = street and street:FindFirstChild("Props")
	if props and props ~= propsWatched then
		propsWatched = props
		props.ChildAdded:Connect(function()
			dirty = true
		end)
	end
	if props then
		local pr = props
		local function hasSibling(n: string): boolean
			return pr:FindFirstChild(n) ~= nil
		end
		for _, b in pr:GetChildren() do
			if b:IsA("BasePart") and hasGui(b) and not claimed[b] then
				local group = R.group(b.Name, hasSibling)
				local key = "Street." .. group
				if not found[key] then
					add(key, function()
						return gather(streetGroupRoots(pr, group), claimed, key)
					end)
				end
			end
		end
	end
	-- 3. fallback: untagged plot signs (a Model on a plot holding a part with a SurfaceGui), whole
	local plots = w and w:FindFirstChild("Plots")
	for _, plot in (plots and plots:GetChildren()) or {} do
		for _, m in plot:GetChildren() do
			if m:IsA("Model") and m.Name ~= "Items" and m.Name ~= "Decor" then
				local mm = m
				local key = plot.Name .. "." .. m.Name
				add(key, function()
					return gather({ mm }, claimed, key)
				end)
			end
		end
	end
	-- 4. fallback: the client's Maple Lane planks
	local fx = Workspace:FindFirstChild("HAC_ClientFX")
	for _, m in (fx and fx:GetChildren()) or {} do
		if m:IsA("Model") and string.sub(m.Name, 1, 10) == "MapleSign_" then
			local mm = m
			local key = "FX." .. m.Name
			add(key, function()
				return gather({ mm }, claimed, key)
			end)
		end
	end
	-- keep running records; a unit gone from the scan fades back what is still there, then is forgotten
	for key, u in units do
		local f = found[key]
		if f then
			u.collect, u.parts, u.boards = f.collect, f.parts, f.boards
			found[key] = nil
		elseif u.a <= 0 then
			units[key] = nil
		else
			u.collect = nil
			u.boards = {}
			u.target = 0
		end
	end
	for key, f in found do
		units[key] = { key = key, collect = f.collect, boards = f.boards, parts = f.parts, a = 0, target = 0,
			lastWanted = nil, why = nil, vals = nil }
	end
end

-- every value the unit fades: parts' LocalTransparencyModifier and its gui objects' transparencies
local function eachTarget(u, fn: (Instance, string) -> ())
	for _, p in u.parts do
		-- fix round 3 (RE1 RR-2): a part drawn only by its SurfaceGui (Transparency 1: the gate's SignFace) fades its
		-- labels; only its own modifier is skipped (nothing to see). Parts outside every unit are never visited here.
		if p.Parent then
			if p.Transparency < 1 then
				fn(p, "LocalTransparencyModifier")
			end
			for _, g in p:GetChildren() do
				if g:IsA("SurfaceGui") then
					for _, d in g:GetDescendants() do
						local props = GUI_PROPS[d.ClassName]
						if props then
							for _, pr in props do
								fn(d, pr)
							end
						end
					end
				end
			end
		end
	end
end

-- write the unit at its level a (adopting new values, skipping and keeping foreign ones); at 0 the record ends
local function apply(u)
	u.vals = u.vals or {}
	local fadeTo = R.CONST.FADE_TO
	eachTarget(u, function(inst, pr)
		local r = O.write(own, u.vals, inst, pr, u.a, fadeTo)
		if r == "write" then
			stats.writes += 1
		elseif r == "foreign" then
			stats.foreign += 1
		end
	end)
	if u.a <= 0 then
		local _, pended = O.release(own, u.vals)
		stats.pendingMade += pended
		u.vals = nil
	end
end

local function letGoAll()
	for _, u in units do
		if u.vals then
			u.a = 0
			u.target = 0
			apply(u)
		end
	end
end

local function focusPoint(): Vector3?
	local ch = Players.LocalPlayer and Players.LocalPlayer.Character
	local head = ch and ch:FindFirstChild("Head")
	if head and head:IsA("BasePart") then
		return head.Position
	end
	return nil
end

local function unitWants(u, cp: Vector3, head: Vector3?): (boolean, string?)
	local C = R.CONST
	for _, b in u.boards do
		if b.Parent and (b.Position - cp).Magnitude <= C.REACH + b.Size.Magnitude then
			stats.tested += 1
			local wv, wy = R.wants(b.CFrame, b.Size, cp, head, u.a > 0)
			if wv then
				return true, wy
			end
		end
	end
	return false, nil
end

local frame -- forward: the render step

local function ensureStep()
	if not stepBound then
		stepBound = true
		RunService:BindToRenderStep("HAC_SignFade", Enum.RenderPriority.Camera.Value + 3, frame)
	end
end

-- every frame while bound: (1) the near units are tested for a NEW fade (RE1 N-a: a fast orbit no longer waits for
-- the next CHECK); (2) the fades step
frame = function(dt: number)
	local busy = false
	if fast and enabled and #nearUnits > 0 then
		local cam = Workspace.CurrentCamera
		if cam then
			local cp, head, now = cam.CFrame.Position, focusPoint(), os.clock()
			for _, u in nearUnits do
				if u.target == 0 then
					stats.frameTests += 1
					local wv, wy = unitWants(u, cp, head)
					if wv then
						u.target, u.lastWanted, u.why = 1, now, wy
						stats.fades += 1
						stats.frameFades += 1
					end
				end
			end
		end
		busy = true -- stay bound while near units exist
	end
	local rate = dt / R.CONST.FADE_TIME
	for key, u in units do
		if u.a ~= u.target then
			u.a = if u.target > u.a then math.min(u.target, u.a + rate) else math.max(u.target, u.a - rate)
			apply(u)
		end
		if u.a ~= u.target then
			busy = true
		end
		if not u.collect and u.a <= 0 then
			units[key] = nil
		end
	end
	if not busy and stepBound then
		RunService:UnbindFromRenderStep("HAC_SignFade")
		stepBound = false
	end
end

local function check()
	stats.checks += 1
	local now = os.clock()
	if dirty or now - lastScan >= SCAN_EVERY then
		lastScan = now
		scan()
	end
	-- the pending list (usually empty): values another writer gave back get their real value
	local restored = O.walk(own)
	stats.pendingRestored += restored
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local cp = cam.CFrame.Position
	local head = focusPoint()
	local C = R.CONST
	table.clear(nearUnits)
	for _, u in units do
		-- a faded unit re-collects its members: a part or label rebuilt while faded fades at once (RE1 N-b)
		if u.a > 0 and u.collect then
			u.parts, u.boards = u.collect()
			stats.refreshed += 1
			apply(u)
		end
		local wanted, why = false, nil
		local nearest = math.huge
		if enabled then
			wanted, why = unitWants(u, cp, head)
			for _, b in u.boards do
				if b.Parent then
					nearest = math.min(nearest, R.boxDistance(b.CFrame, b.Size, cp))
				end
			end
		end
		if wanted then
			u.lastWanted = now
			u.why = why
		end
		local t = if enabled then R.target(wanted, now, u.lastWanted) else 0
		if t ~= u.target then
			u.target = t
			if t == 1 then
				stats.fades += 1
			end
		end
		if nearest <= C.NEAR_FAST then
			table.insert(nearUnits, u)
		end
		if u.a ~= u.target then
			ensureStep()
		end
	end
	if fast and enabled and #nearUnits > 0 then
		ensureStep()
	end
end

function SignFade.start()
	if started then
		return
	end
	started = true
	CollectionService:GetInstanceAddedSignal(SignFade.TAG):Connect(function()
		dirty = true
	end)
	CollectionService:GetInstanceRemovedSignal(SignFade.TAG):Connect(function()
		dirty = true
	end)
	task.spawn(function()
		while true do
			local ok, err = pcall(check)
			if not ok then
				warn("[HAC] SignFade.check: " .. tostring(err))
			end
			task.wait(R.CONST.CHECK)
		end
	end)
	if RunService:IsStudio() then
		local lp = Players.LocalPlayer
		if lp and not lp:FindFirstChild("HAC_SignFadeDebug") then
			local bf = Instance.new("BindableFunction")
			bf.Name = "HAC_SignFadeDebug"
			bf.OnInvoke = function(cmd, a)
				return SignFade.debug(cmd, a)
			end
			bf.Parent = lp
		end
	end
end

-- Studio only: "info" (nil too) | "off" (lets every sign go now, fades nothing) | "on" | "check" | "fast" (a: bool)
function SignFade.debug(cmd: string?, a: any?): any
	if not RunService:IsStudio() then
		return nil
	end
	cmd = cmd or "info"
	if cmd == "off" then
		enabled = false
		letGoAll()
	elseif cmd == "on" then
		enabled = true
	elseif cmd == "check" then
		check()
	elseif cmd == "fast" then
		fast = a ~= false
	end
	local faded, n, list = {}, 0, {}
	for key, u in units do
		n += 1
		list[key] = #u.parts
		if u.a > 0 or u.target > 0 then
			faded[key] = { a = math.floor(u.a * 1000 + 0.5) / 1000, target = u.target, why = u.why, parts = #u.parts }
		end
	end
	local pending = 0
	for _, pend in own.pending do
		for _ in pend do
			pending += 1
		end
	end
	return { enabled = enabled, fast = fast, units = n, unitParts = list, faded = faded, pending = pending,
		near = #nearUnits, stats = table.clone(stats), const = R.CONST }
end

return SignFade
