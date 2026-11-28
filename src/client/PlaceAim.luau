--!nonstrict
-- PlaceAim (milestone 15, Part A; packages W3 + W4; contract docs/M15_PART_A_CONTRACT.md, report docs/m15/W3_third_person_aim.md).
--
-- Where the ghost goes while the player builds in the NORMAL third-person camera. Placement.luau keeps the ghost, the
-- stand-ins, the requests and the overhead "Top view"; this module answers the questions that view never asked:
--   * what the player aims with right now (PlaceAim.source): "mouse" (the pointer ray), "locked" (mouse locked by shift
--     lock / first person: the screen centre), "touch" and "gamepad" (the screen centre: the aim point ahead of the avatar)
--   * the reach limit (PlaceAim.reach): the aim point never lies farther from the avatar than the distance at which one
--     cell is still REACH_CELL_PX px deep on this screen, at most REACH_MAX studs; a ray beyond it (or one that never
--     meets the ground) gives the nearest reachable point in its direction, so a grazing ray cannot fling the ghost away
--   * the per-frame re-aim (PlaceAim.step, RenderStepped): the ghost follows the aim point while the player walks or
--     turns the camera; a mouse pointer on (or heading for) a control never moves it (Placement's own rules, kept)
--   * pins: a pose the player set on purpose is not overwritten by the next frame's aim.
--       "hard" (a touch tap on the ground, the end of a ghost drag, the Studio hooks): stays until the next tap / drag,
--              a mouse move, or until the ghost would leave the screen or the reach (then it returns to the aim point)
--       "soft" (the start suggestion, a picked-up item's own spot, an arrow / D-pad nudge, a refused placement that came
--              back): also ends when the aim point has moved PIN_AIM_CELLS cells since it was set
--   * touch: which touch is whose (PlaceAim.touchAction, a ContextActionService binding Placement binds while a ghost is
--     out): a touch that begins on the ghost's screen box is sunk, so the default camera never sees it and the drag
--     carries the ghost; every other touch passes on (camera turn, pinch, thumbstick). Thumbstick touches are told apart
--     by where they begin (PlaceAim.inThumbstick: the TouchGui frames), because the engine reports their Begin as
--     NOT processed (spike, W3 report).
--   * the start rule (PlaceAim.startPose / canBuild), the camera-relative nudge (PlaceAim.nudgeAxes), the home rules
--     (a ghost or a building session ends when the avatar is farther than LEAVE studs from its land), and the selection
--     that closes itself when its item is behind the camera or out of reach (PlaceAim.canSelect).
-- Nothing here talks to the server except the Studio-only QA hooks at the bottom (PlaceAim.debug).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local GuiService = game:GetService("GuiService")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Grid = require(Shared:WaitForChild("Grid"))
local Config = require(Shared:WaitForChild("Config"))
local Buildings = require(Shared:WaitForChild("Buildings"))

local Client = script.Parent
local World = require(Client:WaitForChild("World"))
local State = require(Client:WaitForChild("State"))

local player = Players.LocalPlayer
local PlaceAim = {}

PlaceAim.TUNING = {
	-- reach (studs from the avatar along the ground). 60 = about one starting plot (64 studs): from the middle of the
	-- land every cell is in reach, and at 60 studs a cell is still about 16 px deep on a 1080p screen with the default
	-- camera (8 studs above the ground); at 100 studs it is 6 px and one pixel of pointer travel is more than a stud.
	-- On a smaller screen the same rule gives less (REACH_CELL_PX), never under REACH_MIN (3 cells).
	REACH_MAX = 60,
	REACH_MIN = 24,
	REACH_CELL_PX = 14,
	-- studs between the avatar and its land (+ porch) beyond which a ghost / building session ends. 24 = three cells:
	-- the pavement and the near lane in front of the plot still count as "at the plot" (aiming in from the street), the
	-- Shop (about 50 studs from the nearest plot) and the neighbours' plots do not
	LEAVE = 24,
	-- M15 FX1 (RV5 F1; lead's ruling R15-10 c): a FRESH placement or a tray Move may start this far from the land +
	-- porch. Measured on Plot1 in Play (World.plotDistance): the pavement in front of the plot lies 5 to 12 studs out,
	-- the cradle's Hatch prompt acts up to 14 (20 from the cradle), the coach's "home" test for a bought egg reaches
	-- 18. 4 studs under LEAVE, so one step back does not end what was just started
	START = 20,
	-- touch / gamepad: the aim ray leaves the screen this far down (0.5 = the exact centre). M15 FX1 (RV5 F7, lead's
	-- L1): with the camera raised by LIFT while a ghost is out (below) the exact centre lies about 3.5 cells ahead of
	-- the avatar, above its head on screen. (W3 used 0.45 without the lift: the footprint sat behind the avatar's head
	-- in landscape and behind its back in portrait, stills W4_04 / W4_08.)
	CENTRE_Y = 0.5,
	CENTRE_Y_PORTRAIT = 0.43, -- M15 FX3 (N7): portrait only (see PlaceAim.aimScreen)
	-- ... and this far to the RIGHT of the middle, as a share of the screen's height (so the angle is the same in
	-- landscape and portrait), never so far that a ghost there would leave the screen (portrait: about a quarter of
	-- that). Seen on the emulated phone with the lift alone: in landscape the "City Lv" badge over the avatar's head
	-- (a fixed 75 px, a fifth of that screen's height) lay exactly on the ghost. Beside the avatar's column nothing does.
	CENTRE_SIDE = 0.24,
	-- M15 FX1: touch / gamepad only, walk view only, while a ghost is out (or the next one is on its way): the camera's
	-- subject point rises this many studs (Humanoid.CameraOffset.Y, eased over about LIFT_TIME s, back to what it was
	-- when the ghost goes). The avatar sits lower on the screen, the land ahead of it is in view over its head, and
	-- the screen-centre aim point is clear of the avatar in landscape and in portrait. Still the normal follow camera.
	LIFT = 3.5,
	LIFT_TIME = 0.3,
	-- the fallback suggestion is scored toward the spot AHEAD cells in front of the avatar (along the camera's flat
	-- look) and SIDE cells to the camera's right (negative: left). M15 FX1 (RV5 F7): straight ahead is BEHIND the avatar
	-- on screen; left, because the placing block and the key lines fill the lower right
	AHEAD = 2,
	SIDE = -1.25,
	COVER = 0.15, -- M15 FX1: a start pose is "hidden" when the avatar covers more than this share of the ghost's screen box
	CLEAR = 0.9, -- cells: the suggestion never lands closer to the avatar than this (the avatar would stand in the ghost)
	PIN_MOUSE_PX = 4, -- a real mouse move this long ends a pin (the mouse leads again)
	PIN_AIM_CELLS = 1, -- a soft pin ends when the aim point moved this many cells since it was set
	PIN_REACH = 1.25, -- a pinned ghost farther than reach x this returns to the aim point
	SCREEN_EDGE = 12, -- px: a pinned ghost whose centre is closer than this to the viewport edge (or behind the camera) left the screen
	GHOST_GROW = 14, -- px added round the ghost's screen box for a finger
	GHOST_MIN = 56, -- px: the ghost's touch box is at least this wide and tall
	SELECT_REACH = 68, -- studs (REACH_MAX + one cell): a selected item farther from the avatar closes its tray
}

local P: any = nil -- Placement
local api: any = nil -- Placement's internals (PlaceAim.attach)
local pointer = "mouse" -- the last pointing device: "mouse" | "touch" | "gamepad"
local override: string? = nil -- Studio QA: a forced source
local claimed: InputObject? = nil -- the touch that carries the ghost
local stat = { src = "mouse", screen = Vector2.zero, lp = nil :: Vector3?, clamped = false, reach = 60, released = false :: any, leftAt = false :: any,
	onItem = false, ahead = 0 } -- onItem (FX1): the aim ray met a placed item before the ground
-- M15 FX1: the placed items the aim ray stops at (rebuilt at most every 0.15 s), and the camera lift's state
local pool = { at = 0, plot = nil :: Instance?, held = nil :: Instance?, list = {} :: { Instance } }
local lift = { hum = nil :: Humanoid?, base = Vector3.zero, y = 0 }

local function inset(): Vector2
	local i = Vector2.zero
	pcall(function()
		i = GuiService:GetGuiInset()
	end)
	return i
end

local function cellStuds(): number
	return Grid.CELL_STUDS or Config.CELL_STUDS
end

local function rootPart(): BasePart?
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then root else nil
end

local function humanoid(): Humanoid?
	local char = player.Character
	return char and char:FindFirstChildOfClass("Humanoid")
end

local function topView(): boolean
	return api ~= nil and api.top() == true
end

-- source ---------------------------------------------------------------------------------------------------------------
local function pointerOf(t: Enum.UserInputType): string?
	if t == Enum.UserInputType.Touch then
		return "touch"
	elseif t == Enum.UserInputType.MouseMovement or t == Enum.UserInputType.MouseButton1 or t == Enum.UserInputType.MouseButton2
		or t == Enum.UserInputType.MouseButton3 or t == Enum.UserInputType.MouseWheel then
		return "mouse"
	elseif string.sub(t.Name, 1, 7) == "Gamepad" then
		return "gamepad"
	end
	return nil -- keys, focus, sensors: the pointing device stays what it was
end

-- "mouse" | "locked" | "touch" | "gamepad"
function PlaceAim.source(): string
	if override then
		return override
	end
	if pointer == "mouse" and UserInputService.MouseBehavior == Enum.MouseBehavior.LockCenter then
		return "locked"
	end
	return pointer
end

-- the aim point of the centre-aimed sources, in input.Position space (below the top-bar inset): the middle of the
-- screen across, `fy` of its height down. A locked mouse aims at the exact centre (the crosshair). Touch and gamepad
-- use CENTRE_Y and CENTRE_SIDE; what keeps their aim point clear of the avatar is the camera lift (TUNING.LIFT,
-- stepLift below: without it the default follow camera puts the avatar's head on the centre column right up to the
-- horizon) together with the step to the side (clear of the badge over the avatar's head).
local function centre(fy: number?, side: number?): Vector2
	local cam = Workspace.CurrentCamera
	local vp = if cam then cam.ViewportSize else Vector2.new(800, 600)
	local i = inset()
	-- `side` (a share of the height) to the right, kept so far inside that a ghost about 0.2 heights wide stays on screen
	local dx = if side then math.min(side * vp.Y, math.max(0, vp.X / 2 - 0.12 * vp.Y - 12)) else 0
	return Vector2.new(vp.X / 2 + dx - i.X, vp.Y * (fy or 0.5) - i.Y)
end

-- the real (or Studio-replayed) mouse pointer in input.Position space
local function mousePos(): Vector2
	local sim = api and api.simPointer()
	if sim then
		return sim
	end
	return UserInputService:GetMouseLocation() - inset()
end

-- where the aim ray starts on screen for a source (input.Position space)
function PlaceAim.aimScreen(src: string?): Vector2
	local s = src or PlaceAim.source()
	if s == "mouse" then
		return mousePos()
	end
	if s == "locked" then
		return centre(0.5)
	end
	-- (M15 FX3, Q7b N7: on a phone held upright the step to the side is only about a quarter of the badge's width, so
	-- the "City Lv" badge over the avatar's head lay on the ghost's plate at the middle height: there the aim point
	-- sits a little higher, a cell or so further ahead, above the badge)
	local cam = Workspace.CurrentCamera
	local upright = cam ~= nil and cam.ViewportSize.Y > cam.ViewportSize.X
	return centre(if upright then PlaceAim.TUNING.CENTRE_Y_PORTRAIT else PlaceAim.TUNING.CENTRE_Y, PlaceAim.TUNING.CENTRE_SIDE)
end

-- reach ----------------------------------------------------------------------------------------------------------------
function PlaceAim.reach(): number
	local Tn = PlaceAim.TUNING
	local cam = Workspace.CurrentCamera
	local plot = World.ownPlot()
	if not (cam and plot) then
		return Tn.REACH_MAX
	end
	-- (stat.ahead, FX1: studs the camera is still going to rise, set only while startPose looks ahead of the lift)
	local h = World.plotOrigin(plot):PointToObjectSpace(cam.CFrame.Position).Y + stat.ahead
	local f = cam.ViewportSize.Y / (2 * math.tan(math.rad(cam.FieldOfView) / 2))
	-- a ground length c at distance d from a camera h above the ground is about f c h / d^2 px deep
	local r = math.sqrt(math.max(0, cellStuds() * h * f / Tn.REACH_CELL_PX))
	return math.clamp(r, Tn.REACH_MIN, Tn.REACH_MAX)
end

-- M15 FX1: the placed items of the own plot that stop the aim ray and hide a start spot (the item in the hand, a
-- Move, left out); the list is rebuilt at most every 0.15 s
local function blockers(plot: Instance): { Instance }
	local held = if P and type(P.heldModel) == "function" then P.heldModel() else nil
	local now = os.clock()
	if now - pool.at > 0.15 or pool.plot ~= plot or pool.held ~= held then
		pool.at, pool.plot, pool.held = now, plot, held
		local list: { Instance } = {}
		for _, name in { "Items", "Decor" } do
			local f = plot:FindFirstChild(name)
			for _, m in (f and f:GetChildren()) or {} do
				if m ~= held then
					table.insert(list, m)
				end
			end
		end
		pool.list = list
	end
	return pool.list
end

-- a plot-local aim point kept within reach of the avatar. lp = nil (the ray never meets the ground): the reachable
-- point in the ray's flat direction. Returns nil only when nothing can be said (no avatar and no point).
function PlaceAim.reachLocal(lp: Vector3?, screenPos: Vector3 | Vector2): Vector3?
	local plot = World.ownPlot()
	local root = rootPart()
	if not (plot and root) then
		return lp
	end
	local origin = World.plotOrigin(plot)
	-- M15 FX1 (RV5 F4, lead's ruling R15-10 d): the placed items stop the aim ray. Their CollisionBox / Root / Collider
	-- answer queries (a building's visible meshes do not). When the ray meets one before the ground point, the aim
	-- point is the spot under that hit: pointing at a house aims AT the house (red, "Too close to the ..."), never at
	-- unseen ground behind it. A ray that starts inside a box does not hit that box, so a camera inside a house still
	-- aims out. The item in the hand (a Move) is left out. Every third-person aim path comes through here (per-frame
	-- aim, click, touch tap, ghost drag, start pose); the Top view does not.
	stat.onItem = false
	local camA = Workspace.CurrentCamera
	if camA then
		local list = blockers(plot)
		if #list > 0 then
			local ray = camA:ScreenPointToRay(screenPos.X, screenPos.Y)
			local params = RaycastParams.new()
			params.FilterType = Enum.RaycastFilterType.Include
			params.FilterDescendantsInstances = list
			local hit = Workspace:Raycast(ray.Origin, ray.Direction * 1000, params)
			local hl = if hit then origin:PointToObjectSpace(hit.Position) else nil
			-- (a hit less than 0.35 studs above the ground is a flat piece: a path tile, a decoration's ground slab. The
			-- ground point under the pointer is already the right aim point there)
			if hit and hl and (lp == nil or (hl.Y > lp.Y + 0.35 and hit.Distance < (origin:PointToWorldSpace(lp) - ray.Origin).Magnitude)) then
				-- the aim point is the hit ITEM's own spot (its pivot): wherever on the house the pointer rests, the ghost
				-- goes to the house (seen in Play: the point under a hit on the front wall lay on the cell border, and
				-- the snap hysteresis then kept the ghost on whichever side it came from). Fallback: the point under the
				-- hit, a quarter stud further along the ray's flat direction
				local m: Instance? = hit.Instance
				while m and m.Parent and m.Parent.Parent ~= plot do
					m = m.Parent
				end
				if m and m.Parent and m:IsA("PVInstance") then
					hl = origin:PointToObjectSpace(m:GetPivot().Position)
				else
					local fd = origin:VectorToObjectSpace(ray.Direction)
					fd = Vector3.new(fd.X, 0, fd.Z)
					if fd.Magnitude > 1e-3 then
						hl += fd.Unit * 0.25
					end
				end
				lp = Vector3.new(hl.X, 0, hl.Z)
				stat.onItem = true
			end
		end
	end
	local c = origin:PointToObjectSpace(root.Position)
	local reach = PlaceAim.reach()
	stat.reach = reach
	local dir: Vector3
	if lp then
		local d = Vector3.new(lp.X - c.X, 0, lp.Z - c.Z)
		if d.Magnitude <= reach then
			stat.clamped = false
			return lp
		end
		dir = d.Unit
	else
		local cam = Workspace.CurrentCamera
		if not cam then
			return nil
		end
		local ray = cam:ScreenPointToRay(screenPos.X, screenPos.Y)
		local d = origin:VectorToObjectSpace(ray.Direction)
		d = Vector3.new(d.X, 0, d.Z)
		if d.Magnitude < 1e-3 then
			return nil
		end
		dir = d.Unit
	end
	stat.clamped = true
	return Vector3.new(c.X + dir.X * reach, 0, c.Z + dir.Z * reach)
end

-- the aim point now (plot-local, within reach) and the screen position it was cast from
local function aimNow(src: string): (Vector3?, Vector2)
	local pos = PlaceAim.aimScreen(src)
	local lp = api.pointerLocal(pos)
	lp = PlaceAim.reachLocal(lp, pos)
	stat.src, stat.screen, stat.lp = src, pos, lp
	return lp, pos
end

-- home -----------------------------------------------------------------------------------------------------------------
-- studs between the avatar and its own land + porch (0 on it); nil without an avatar or a plot
function PlaceAim.homeDistance(): number?
	local plot = World.ownPlot()
	local root = rootPart()
	if not (plot and root) then
		return nil
	end
	return World.plotDistance(plot, root.Position)
end

function PlaceAim.atHome(): boolean
	local own = World.ownPlot()
	return own ~= nil and World.plotAtCharacter() == own
end

-- may a ghost come out now? A fresh placement (or a tray Move) starts on the own plot or within START studs of it
-- (M15 FX1: wherever the cradle's Hatch prompt works: the front path, the pavement in front of the plot); while the
-- player is already building (a ghost out, or the next continuous one on its way) the next ghost only needs the land
-- within LEAVE, so placing along the front edge from the pavement does not stop after every piece. The Top view
-- frames the whole land whatever the avatar does.
function PlaceAim.canBuild(): boolean
	if not (P and api) then
		return true
	end
	if P.blocked or not World.ownPlot() then
		return false
	end
	if topView() or PlaceAim.atHome() then
		return true
	end
	local d = PlaceAim.homeDistance()
	if d == nil then
		return false
	end
	local building = P.active ~= nil or P.session == true
	return d <= (if building then PlaceAim.TUNING.LEAVE else PlaceAim.TUNING.START)
end

-- start rule -----------------------------------------------------------------------------------------------------------
-- M15 FX1 (RV5 F7). The avatar's box on screen {x0, y0, x1, y1} (viewport px); nil without a character or when part
-- of it is behind the camera (first person, a camera inside the avatar). `tag` adds the room over its head where the
-- "City Lv" badge is drawn (Nameplates: a billboard STUDS_UP over the head, about 75 px tall, 120 px wide).
function PlaceAim.avatarBox(tag: boolean?): { number }?
	local cam = Workspace.CurrentCamera
	local char = player.Character
	if not (api and cam and char) then
		return nil
	end
	local ok, cf, size = pcall(char.GetBoundingBox, char)
	local box = if ok then api.screenBox(cam, cf, size) else nil
	local root = rootPart()
	if box and root then
		-- across: the body's own column, 1.8 studs each side of the root (arms and what they hold). The model's whole
		-- box also holds everything the avatar wears (crossed swords, wings, a tail: seen in Play, twice as wide as
		-- the body), and its empty corners hide no ghost and no card. (Tried in Play: 2.5 called a cottage two cells
		-- to the side "hidden" although all of it showed; 2 with COVER 0.2 let one start under a sword.)
		local v = cam:WorldToViewportPoint(root.Position)
		if v.Z > 0 then
			local w = 1.8 * cam.ViewportSize.Y / (2 * math.tan(math.rad(cam.FieldOfView) / 2)) / v.Z
			box = { math.max(box[1], v.X - w), box[2], math.min(box[3], v.X + w), box[4] }
		end
	end
	if box and tag then
		local head = char:FindFirstChild("Head")
		if head and head:IsA("BasePart") then
			local v = cam:WorldToViewportPoint(head.Position + Vector3.new(0, 1.6, 0))
			if v.Z > 0 then
				box = { math.min(box[1], v.X - 60), math.min(box[2], v.Y - 75), math.max(box[3], v.X + 60), box[4] }
			end
		end
	end
	return box
end

-- the screen box of a ghost of `a` standing on (cx, cz): its footprint (the longer side, any turn) under a nominal
-- height (a cell for a building, 3 studs for a decoration); nil when part of it is behind the camera
local function spotBox(cx: number, cz: number, a: any?): { number }?
	local plot = World.ownPlot()
	local cam = Workspace.CurrentCamera
	if not (api and plot and cam) then
		return nil
	end
	local c = cellStuds()
	local w, d = 0.95, 0.95
	if a and api.sizeOf then
		w, d = api.sizeOf(a.kind, a.id)
	end
	local side = math.max(w, d) * c
	local h = if a and a.kind == "decor" then 3 else c
	return api.screenBox(cam, World.plotOrigin(plot) * CFrame.new(cx * c - Grid.HALF, h / 2, cz * c - Grid.HALF), Vector3.new(side, h, side))
end

-- would a ghost of `a` on (cx, cz) be hidden by the avatar (or hide it)? The avatar covers more than COVER of its box
function PlaceAim.behindAvatar(cx: number, cz: number, a: any?): boolean
	local sb, ab = spotBox(cx, cz, a), PlaceAim.avatarBox()
	if not (sb and ab) then
		return false
	end
	local ix = math.min(sb[3], ab[3]) - math.max(sb[1], ab[1])
	local iy = math.min(sb[4], ab[4]) - math.max(sb[2], ab[2])
	return ix > 0 and iy > 0 and ix * iy > PlaceAim.TUNING.COVER * (sb[3] - sb[1]) * (sb[4] - sb[2])
end

-- M15 FX4 (Q7b N-R1): what a start spot's screen box keeps clear of, viewport px: the control blocks (api.obstacles:
-- the placing block, the key lines, the view button, also before they show), the HUD's pieces and the coach chip
-- (UI.keepOutRects: the coin readout among them) and Roblox's touch controls (the thumbstick's resting ring or pad,
-- the Jump button: their drawn rects, not the whole invisible thumbstick zone)
local function startKeepOut(): { { number } }
	local out = table.clone((if api.obstacles then api.obstacles() else {}) :: { { number } })
	local okU, UI = pcall(require, Client:WaitForChild("UI"))
	if okU and type(UI) == "table" and type(UI.keepOutRects) == "function" then
		local okK, keep = pcall(UI.keepOutRects)
		for _, r in (if okK and type(keep) == "table" then keep else {}) :: { { number } } do
			table.insert(out, r)
		end
	end
	local pg = player:FindFirstChildOfClass("PlayerGui")
	local tg = pg and pg:FindFirstChild("TouchGui")
	local frame = tg and tg:IsA("ScreenGui") and tg.Enabled and tg:FindFirstChild("TouchControlFrame")
	if frame and frame:IsA("GuiObject") and frame.Visible then
		local i = inset()
		local dyn = frame:FindFirstChild("DynamicThumbstickFrame")
		for _, o in { frame:FindFirstChild("JumpButton"), frame:FindFirstChild("ThumbstickFrame"), dyn and dyn:FindFirstChild("ThumbstickStart") } :: { any } do
			if o and o:IsA("GuiObject") and o.Visible and o.AbsoluteSize.X > 0 and (o.Parent ~= dyn or dyn.Visible) then
				local p, s = o.AbsolutePosition + i, o.AbsoluteSize
				table.insert(out, { p.X - 8, p.Y - 8, p.X + s.X + 8, p.Y + s.Y + 8 })
			end
		end
	end
	return out
end

-- M15 FX4 (Q7b N-R1): a start spot the player can SEE at all (the middle tier of the start suggestion, used when no
-- spot is fully clear): the ghost's whole box on screen and clear of every control, HUD piece and touch control
-- (startKeepOut), and not hidden by the avatar. Unlike spotClear: any distance, and a house in front may hide part.
function PlaceAim.spotSeen(cx: number, cz: number, a: any?): boolean
	if topView() then
		return true
	end
	local sb = spotBox(cx, cz, a)
	local cam = Workspace.CurrentCamera
	if not (sb and cam and api) then
		return false
	end
	local vp, e = cam.ViewportSize, PlaceAim.TUNING.SCREEN_EDGE
	if sb[1] < e or sb[2] < e or sb[3] > vp.X - e or sb[4] > vp.Y - e then
		return false
	end
	for _, r in startKeepOut() do
		if sb[1] < r[3] and sb[3] > r[1] and sb[2] < r[4] and sb[4] > r[2] then
			return false
		end
	end
	return not PlaceAim.behindAvatar(cx, cz, a)
end

-- a start spot the player can SEE: the ghost's whole box on screen, under no control block (the placing block, the
-- key lines, the view button: also before they show) and not hidden by the avatar. M15 FX4: and clear of the HUD's
-- pieces and the touch controls too (PlaceAim.spotSeen)
function PlaceAim.spotClear(cx: number, cz: number, a: any?): boolean
	if not PlaceAim.spotSeen(cx, cz, a) then
		return false
	end
	local cam = Workspace.CurrentCamera :: Camera
	-- and no placed item stands between the camera and the spot (seen in Play: the best-Likes spot was the cell
	-- behind two houses, only its ring showed): the sight lines to the spot's middle, 2 studs and (a building) 6
	-- studs up, must both be free
	local plot = World.ownPlot()
	local list = if plot then blockers(plot) else {}
	if plot and #list > 0 then
		local c = cellStuds()
		local wp = World.plotOrigin(plot):PointToWorldSpace(Vector3.new(cx * c - Grid.HALF, 0, cz * c - Grid.HALF))
		local params = RaycastParams.new()
		params.FilterType = Enum.RaycastFilterType.Include
		params.FilterDescendantsInstances = list
		local from = cam.CFrame.Position
		for _, up in { 2, if a and a.kind == "decor" then 2 else 6 } do
			local to = wp + Vector3.new(0, up, 0)
			if Workspace:Raycast(from, to - from, params) then
				return false
			end
		end
	end
	return true
end

-- the aim point as a pose when it lies on the player's own land (within reach, not under a control); else nil.
-- M15 FX1: the pose is the one under what the pointer is ON (reachLocal: a house under the pointer gives the house's
-- spot; Placement.begin then starts beside it). Third value true = a ghost should not start exactly there: the avatar
-- would hide it (a mouse pointer resting on or behind the avatar), or the pointer rests in the margin round a control
-- block. Placement.begin then starts on the nearest free spot the player can see.
-- (The centre-aimed sources are kept clear of the avatar by the camera lift.)
function PlaceAim.startPose(a: any): (number?, number?, boolean?)
	if not (P and api) or topView() then
		return nil, nil
	end
	local src = PlaceAim.source()
	local pos = PlaceAim.aimScreen(src)
	if src == "mouse" and api.overControl(pos) then
		return nil, nil
	end
	local lp = api.pointerLocal(pos)
	if lp and (src == "touch" or src == "gamepad") and lift.y < PlaceAim.TUNING.LIFT then
		-- the camera is about to rise by the rest of the lift (stepLift): the start pose is where the aim point will
		-- REST, not where it is in this frame. Raising the camera by d studs moves the ground point under a ray of
		-- direction v (v.Y < 0) by d / -v.Y along v's flat part. (Seen on the emulated phone: the second tutorial ghost
		-- started on free ground and the rising camera then carried it onto the cottage just placed.)
		local plot, cam = World.ownPlot(), Workspace.CurrentCamera
		if plot and cam then
			local v = World.plotOrigin(plot):VectorToObjectSpace(cam:ScreenPointToRay(pos.X, pos.Y).Direction)
			if v.Y < -1e-3 then
				lp += Vector3.new(v.X, 0, v.Z) * ((PlaceAim.TUNING.LIFT - lift.y) / -v.Y)
				stat.ahead = PlaceAim.TUNING.LIFT - lift.y -- the reach is the raised camera's too
			end
		end
	end
	local rp = if lp then PlaceAim.reachLocal(lp, pos) else nil
	stat.ahead = 0
	if not rp or stat.clamped then
		return nil, nil
	end
	local cx, cz = api.poseFromLocal(rp, a, false)
	if not Grid.inBoundsFor(math.floor(cx), math.floor(cz), P.ownBounds()) then
		return nil, nil
	end
	-- (a pointer resting in the margin round a control block leads no ghost, PlaceAim.step: the ghost starts beside
	-- that ground, e.g. next to the piece a click in the margin just placed, and holds until the mouse moves)
	return cx, cz, src == "mouse" and (api.nearControl(pos, api.margin) or PlaceAim.behindAvatar(cx, cz, a))
end

-- the spot the fallback suggestion is scored toward, in cells (plot-local): AHEAD cells in front of the avatar along
-- the camera's flat look and SIDE cells to its right ("nearest the player", but where they can see it: straight ahead
-- is behind the avatar on screen); nil in the Top view (the old porch-side middle)
function PlaceAim.playerCell(): (number?, number?)
	local plot = World.ownPlot()
	local root = rootPart()
	if not (plot and root) or topView() then
		return nil, nil
	end
	local origin = World.plotOrigin(plot)
	local lp = origin:PointToObjectSpace(root.Position)
	local c = cellStuds()
	local cam = Workspace.CurrentCamera
	if cam then
		local f = origin:VectorToObjectSpace(cam.CFrame.LookVector)
		f = Vector3.new(f.X, 0, f.Z)
		if f.Magnitude > 0.05 then
			local fwd = f.Unit
			-- right of the look direction seen from above (+Y up): (-fz, fx)
			lp += fwd * (PlaceAim.TUNING.AHEAD * c) + Vector3.new(-fwd.Z, 0, fwd.X) * (PlaceAim.TUNING.SIDE * c)
		end
	end
	return (lp.X + Grid.HALF) / c, (lp.Z + Grid.HALF) / c
end

local function poseWorld(cx: number, cz: number): Vector3?
	local plot = World.ownPlot()
	if not plot then
		return nil
	end
	local c = cellStuds()
	return World.plotOrigin(plot):PointToWorldSpace(Vector3.new(cx * c - Grid.HALF, 0, cz * c - Grid.HALF))
end

-- viewport point of a world point when it is in front of the camera and inside the viewport shrunk by `edge` px
local function onScreen(wp: Vector3, edge: number): Vector3?
	local cam = Workspace.CurrentCamera
	if not cam then
		return nil
	end
	local v = cam:WorldToViewportPoint(wp)
	local vp = cam.ViewportSize
	if v.Z <= 0 or v.X < edge or v.Y < edge or v.X > vp.X - edge or v.Y > vp.Y - edge then
		return nil
	end
	return v
end

-- a cell centre the player can see and reach now (the fallback suggestion never asks for a camera move); always true
-- in the Top view. M15 FX1: with the ghost `a` given, "see" means the whole ghost: on screen, under no control block
-- and not hidden by the avatar (PlaceAim.spotClear).
function PlaceAim.cellUsable(cx: number, cz: number, a: any?): boolean
	if topView() then
		return true
	end
	local wp = poseWorld(cx, cz)
	local root = rootPart()
	if not (wp and root) then
		return true
	end
	local d = wp - root.Position
	local dist = Vector3.new(d.X, 0, d.Z).Magnitude
	if dist > PlaceAim.reach() or dist < PlaceAim.TUNING.CLEAR * cellStuds() then
		return false
	end
	if onScreen(wp, PlaceAim.TUNING.SCREEN_EDGE) == nil then
		return false
	end
	return a == nil or PlaceAim.spotClear(cx, cz, a)
end

-- M15 FX3 (Q7b S2): is this pose's ground centre on screen now (in front of the camera, SCREEN_EDGE px inside)? The
-- middle tier of the start suggestion: a free spot the player can see at all, when none is fully clear
function PlaceAim.cellOnScreen(cx: number, cz: number): boolean
	if topView() then
		return true
	end
	local wp = poseWorld(cx, cz)
	return wp ~= nil and onScreen(wp, PlaceAim.TUNING.SCREEN_EDGE) ~= nil
end

-- M15 FX3: does any part of the player's bought land lie on screen (a cell centre or corner)? false = the camera faces
-- away from the plot (the cradles, the street): the ghost starts on the nearest free spot and a coach line says to turn
function PlaceAim.landOnScreen(): boolean
	if topView() or not P then
		return true
	end
	local x0, x1, z0, z1 = Grid.unpackBounds(P.ownBounds())
	if not x0 then
		return true
	end
	for x = x0, x1 + 1, 0.5 do
		for z = z0, z1 + 1, 0.5 do
			local wp = poseWorld(x, z)
			if wp and onScreen(wp, 0) then
				return true
			end
		end
	end
	return false
end

-- pins -----------------------------------------------------------------------------------------------------------------
function PlaceAim.pin(a: any, kind: string?)
	if a then
		a.pin = if kind then { kind = kind } else nil
	end
end

-- selection ------------------------------------------------------------------------------------------------------------
-- may the item at this pose be selected (and stay selected)? Not behind the camera, not farther than SELECT_REACH
function PlaceAim.canSelect(cx: number?, cz: number?): boolean
	if not (cx and cz) or topView() then
		return true
	end
	local wp = poseWorld(cx, cz)
	local cam = Workspace.CurrentCamera
	local root = rootPart()
	if not (wp and cam and root) then
		return true
	end
	if cam:WorldToViewportPoint(wp + Vector3.new(0, 2, 0)).Z <= 0 then
		return false
	end
	local d = wp - root.Position
	return Vector3.new(d.X, 0, d.Z).Magnitude <= PlaceAim.TUNING.SELECT_REACH
end

-- nudge ----------------------------------------------------------------------------------------------------------------
-- screen step (sx: right +1, sy: up +1) -> plot-axis step (dx, dz). "Up" = away from the camera along the grid axis
-- nearest the camera's flat look direction; "right" = the other axis, on the camera's right. Top view: the old fixed
-- mapping (it looks from the porch side inward).
function PlaceAim.nudgeAxes(sx: number, sy: number): (number, number)
	local plot = World.ownPlot()
	local cam = Workspace.CurrentCamera
	if not (plot and cam) or topView() then
		return sx, -sy
	end
	local origin = World.plotOrigin(plot)
	local f = origin:VectorToObjectSpace(cam.CFrame.LookVector)
	f = Vector3.new(f.X, 0, f.Z)
	if f.Magnitude < 0.05 then
		-- looking straight down: the top of the screen is "away"
		f = origin:VectorToObjectSpace(cam.CFrame.UpVector)
		f = Vector3.new(f.X, 0, f.Z)
	end
	if f.Magnitude < 1e-3 then
		return sx, -sy
	end
	local fx, fz = 0, 0
	if math.abs(f.X) >= math.abs(f.Z) then
		fx = if f.X >= 0 then 1 else -1
	else
		fz = if f.Z >= 0 then 1 else -1
	end
	-- right of (fx, fz) seen from above with +Y up: (-fz, fx)
	local rx, rz = -fz, fx
	return fx * sy + rx * sx, fz * sy + rz * sx
end

-- touch ----------------------------------------------------------------------------------------------------------------
-- true when an input position lies in one of Roblox's own touch controls (thumbstick zone, jump button)
function PlaceAim.inThumbstick(pos: Vector3 | Vector2): boolean
	local pg = player:FindFirstChildOfClass("PlayerGui")
	local tg = pg and pg:FindFirstChild("TouchGui")
	local frame = tg and tg:FindFirstChild("TouchControlFrame")
	if not (tg and tg:IsA("ScreenGui") and tg.Enabled and frame and frame:IsA("GuiObject") and frame.Visible) then
		return false
	end
	local x, y = pos.X, pos.Y
	if tg.IgnoreGuiInset then
		local i = inset()
		x, y = x + i.X, y + i.Y
	end
	for _, f in frame:GetChildren() do
		if f:IsA("GuiObject") and f.Visible and f.AbsoluteSize.X > 0 then
			local p, s = f.AbsolutePosition, f.AbsoluteSize
			if x >= p.X and x <= p.X + s.X and y >= p.Y and y <= p.Y + s.Y then
				return true
			end
		end
	end
	return false
end

-- the ghost's box on screen {x0, y0, x1, y1} (viewport px): its plate and its model, grown for a finger; nil when
-- part of it is behind the camera
function PlaceAim.ghostBox(): { number }?
	local cam = Workspace.CurrentCamera
	if not (api and cam) then
		return nil
	end
	local box: { number }? = nil
	local function add(r: { number }?)
		if r then
			box = if box then { math.min(box[1], r[1]), math.min(box[2], r[2]), math.max(box[3], r[3]), math.max(box[4], r[4]) } else r
		end
	end
	local plate, ghost = api.plate(), api.ghost()
	if plate and plate.Parent then
		add(api.screenBox(cam, plate.CFrame, plate.Size))
	end
	if ghost and ghost.Parent then
		local ok, cf, size = pcall(ghost.GetBoundingBox, ghost)
		if ok then
			add(api.screenBox(cam, cf, size))
		end
	end
	if not box then
		return nil
	end
	local Tn = PlaceAim.TUNING
	local gx = math.max(Tn.GHOST_GROW, (Tn.GHOST_MIN - (box[3] - box[1])) / 2)
	local gy = math.max(Tn.GHOST_GROW, (Tn.GHOST_MIN - (box[4] - box[2])) / 2)
	return { box[1] - gx, box[2] - gy, box[3] + gx, box[4] + gy }
end

function PlaceAim.onGhost(pos: Vector3 | Vector2): boolean
	local box = PlaceAim.ghostBox()
	if not box then
		return false
	end
	local i = inset()
	local x, y = pos.X + i.X, pos.Y + i.Y
	return x >= box[1] and x <= box[3] and y >= box[2] and y <= box[4]
end

-- the ContextActionService callback for Enum.UserInputType.Touch (bound by Placement while a ghost is out, above the
-- default controls). Sink = this touch carries the ghost and the camera never sees it; Pass = everything else.
function PlaceAim.touchAction(state: Enum.UserInputState, input: InputObject): Enum.ContextActionResult
	local Pass, Sink = Enum.ContextActionResult.Pass, Enum.ContextActionResult.Sink
	if not (P and api) then
		return Pass
	end
	if state == Enum.UserInputState.Begin then
		local a = P.active
		-- (M15 FX3, Q7b S1: also inside Roblox's thumbstick zone. This binding sits above the thumbstick's, so a touch that
		-- begins ON the ghost there is sunk before the thumbstick sees it: it carries the ghost and walks nothing. A touch
		-- on empty ground there passes on and walks; a short still one is a tap, Placement's InputEnded.)
		if a and not topView() and claimed == nil and api.otherTouches(input) == 0
			and not api.overControl(input.Position) and PlaceAim.onGhost(input.Position) then
			claimed = input
			P.dragging = { input = input, start = input.Position, t = os.clock(), moved = false, offset = Vector2.zero, onGhost = true }
			return Sink
		end
		return Pass
	end
	if claimed == input then
		if state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
			claimed = nil
		end
		return Sink
	end
	return Pass
end

function PlaceAim.touchReset()
	claimed = nil
end

-- per frame --------------------------------------------------------------------------------------------------------------
local function flat(a: Vector3, b: Vector3): number
	return Vector3.new(a.X - b.X, 0, a.Z - b.Z).Magnitude
end

-- has the pinned ghost left the screen or the reach?
local function pinLost(): boolean
	local plate = api.plate()
	local root = rootPart()
	if not (plate and plate.Parent) then
		return false
	end
	if onScreen(plate.Position, PlaceAim.TUNING.SCREEN_EDGE) == nil then
		return true
	end
	if root then
		local d = plate.Position - root.Position
		if Vector3.new(d.X, 0, d.Z).Magnitude > PlaceAim.reach() * PlaceAim.TUNING.PIN_REACH then
			return true
		end
	end
	return false
end

-- M15 FX1 (RV5 F7, lead's L1): the camera lift for the centre-aimed sources. `want` studs are added to the
-- humanoid's CameraOffset.Y (eased; at once under reduced motion); 0 gives back exactly what was there before.
-- A new character starts from its own offset.
local function stepLift(dt: number, want: number)
	local hum = humanoid()
	if lift.hum ~= hum then
		lift.hum, lift.y = hum, 0
	end
	if not hum or lift.y == want then
		return
	end
	if lift.y == 0 then
		lift.base = hum.CameraOffset -- what the offset was before the lift (0, 0, 0 unless something else set it)
	end
	local t = PlaceAim.TUNING.LIFT_TIME
	local k = if t <= 0 or (api.reduced and api.reduced()) then 1 else 1 - math.exp(-4 * dt / t)
	lift.y += (want - lift.y) * k
	if math.abs(want - lift.y) < 0.02 then
		lift.y = want
	end
	hum.CameraOffset = lift.base + Vector3.new(0, lift.y, 0)
end

-- one re-aim. `now` (a click about to place): the same rules, run at once.
function PlaceAim.step(dt: number?)
	if not (P and api) then
		return
	end
	local Tn = PlaceAim.TUNING
	local a = P.active
	local top = topView()
	-- M15 FX1 (RV5 N6): the avatar died with a ghost out, a selection open or the Top view on: everything goes back
	-- now (the keys unbind, a moved item shows again), not 3 s later when the new avatar arrives
	if a ~= nil or P.selected ~= nil or P.plotView == true or P.pendingNext == true then
		local hum = humanoid()
		if hum and hum.Health <= 0 then
			stepLift(1, 0)
			P.done()
			return
		end
	end
	local liftWant = 0
	do
		local s = PlaceAim.source()
		local up = (a ~= nil or P.pendingNext == true) and not top and not P.blocked and (s == "touch" or s == "gamepad")
		liftWant = if up then Tn.LIFT else 0
		stepLift(dt or 0, liftWant)
	end
	if not top then
		-- home: a ghost or a resting session ends when the avatar is out of reach of its land
		if a ~= nil or P.session == true then
			local d = PlaceAim.homeDistance()
			if d ~= nil and d > Tn.LEAVE and not P.blocked then
				stat.leftAt = os.clock()
				local had = a ~= nil
				P.done()
				if had and P.toast then
					P.toast("Go home to build")
				end
				return
			end
		end
		-- a selection whose item is behind the camera or out of reach closes itself
		local sel = P.selected
		if sel and a == nil and not PlaceAim.canSelect(sel.cx, sel.cz) then
			P.select(nil)
		end
	end
	if not a then
		return
	end
	if top then
		return -- Top view: the camera is still; pointer moves lead the ghost through Placement's own handlers
	end
	local d = P.dragging
	if d and d.onGhost then
		return -- a finger carries it
	end
	local src = PlaceAim.source()
	local lp, pos = aimNow(src)
	local pin = a.pin
	if pin then
		local mp = mousePos()
		-- (FX1: while the camera lift is still easing the aim point slides away from the avatar by more than a cell.
		-- That is the camera's move, not the player's: a soft pin measures from where the aim point comes to rest.
		-- Seen on the emulated phone: the second tutorial ghost, started beside the cottage just placed, went back
		-- onto it as the camera rose.)
		if pin.lp == nil or lift.y ~= liftWant then
			pin.lp, pin.mouse = lp or false, mp
		end
		local why: string? = nil
		local flying = pin.back == true and api.leaving ~= nil and api.leaving() == true
		if pin.kind == "start" and pin.back and not flying and not pin.told then
			-- M15 FX4 (Q7b N-R3): back from the Top view, the camera has come to rest: when the ghost kept its land
			-- spot off screen, the coach says which way to look (once), as for a fresh start
			pin.told = true
			local plate = api.plate()
			if plate and plate.Parent and onScreen(plate.Position, 0) == nil and P.toast then
				P.toast("Turn toward your plot to see it")
			end
		end
		if pin.kind == "start" then
			-- M15 FX3 (Q7b S2): the start spot chosen because the aim point was OFF the land (the camera faced the street
			-- or the cradles). It stays, also off screen, until the player aims on purpose: a tap or a ghost drag (they
			-- set a hard pin), a real mouse move, or the aim point coming onto the bought land (turning toward the plot)
			-- M15 FX4 (Q7b N-R3): the same pin back from the Top view (`back`): the aim point's sweep during the camera's
			-- flight back releases nothing, and a resting mouse pointer never does (only a real mouse move, as before)
			if src == "mouse" and (mp - pin.mouse).Magnitude >= Tn.PIN_MOUSE_PX then
				why = "mouse"
			elseif lp and not stat.clamped and not flying and not (pin.back and src == "mouse") and (src == "mouse" or lift.y == liftWant) then
				local cx, cz = api.poseFromLocal(lp, a, false)
				if Grid.inBoundsFor(math.floor(cx), math.floor(cz), P.ownBounds()) then
					why = "land"
				end
			end
		elseif pinLost() then
			why = "lost"
		elseif src == "mouse" and (mp - pin.mouse).Magnitude >= Tn.PIN_MOUSE_PX then
			why = "mouse"
		elseif pin.kind == "soft" and lp and pin.lp and flat(lp, pin.lp) > cellStuds() * Tn.PIN_AIM_CELLS then
			why = "aim"
		end
		if not why then
			return
		end
		a.pin = nil
		stat.released = why
	end
	if src ~= "mouse" and lift.hum ~= nil and lift.y ~= liftWant then
		return -- FX1: the camera lift is still easing and the aim point slides with it: the ghost waits where the aim will rest (startPose)
	end
	if src == "mouse" then
		if api.touchCount() > 0 or a.predicted then
			return -- a finger is down, or the pointer is on its way to a control (Placement's flick rule)
		end
		if api.nearControl(pos, api.margin) or api.overControl(pos) then
			api.holdAtControl(a)
			return
		end
		a.onControl = false
	end
	api.follow(pos, true)
end

-- attach ---------------------------------------------------------------------------------------------------------------
function PlaceAim.attach(placement: any, internals: any)
	P, api = placement, internals
	if UserInputService.TouchEnabled and (not UserInputService.MouseEnabled or UserInputService:GetLastInputType() == Enum.UserInputType.Touch) then
		pointer = "touch"
	elseif string.sub(UserInputService:GetLastInputType().Name, 1, 7) == "Gamepad" then
		pointer = "gamepad"
	end
	UserInputService.LastInputTypeChanged:Connect(function(t: Enum.UserInputType)
		pointer = pointerOf(t) or pointer
	end)
	-- M15 FX1: and every press says what it was made with. Seen in Play: switching Studio's device emulator to a phone
	-- mid-session set the last input type to Touch without firing LastInputTypeChanged, so every later tap was still
	-- aimed as a mouse. A press is a second, cheap signal for the same fact (keys change nothing: pointerOf gives nil).
	UserInputService.InputBegan:Connect(function(input: InputObject)
		pointer = pointerOf(input.UserInputType) or pointer
	end)
end

-- QA ---------------------------------------------------------------------------------------------------------------------
function PlaceAim.info(): any
	local a = P and P.active
	local cam = Workspace.CurrentCamera
	local root = rootPart()
	local hum = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
	local function v2(v: any): any
		return if v then { x = v.X, y = v.Y } else false
	end
	local box = PlaceAim.ghostBox()
	return {
		session = P ~= nil and P.session == true, plotView = P ~= nil and P.plotView == true,
		camera = if topView() then "top" else "normal", -- the camera mode while building
		cameraType = if cam then cam.CameraType.Name else false,
		source = PlaceAim.source(), pointer = pointer, forced = override or false,
		aimScreen = v2(stat.screen), aimLocal = if stat.lp then { x = stat.lp.X, z = stat.lp.Z } else false,
		reach = PlaceAim.reach(), clamped = stat.clamped, pinReleased = stat.released, leftAt = stat.leftAt,
		pin = if a and a.pin then a.pin.kind else false,
		ghost = if a then { mode = a.mode, kind = a.kind, id = a.id, cx = a.cx, cz = a.cz, rot = a.rot, valid = a.valid == true,
			reason = a.reason or false, reasonCode = a.reasonCode or false,
			-- (W6's request) what is in the way: its kind and id; (FX1) is the ghost hidden by the avatar on screen now?
			blocker = if a.blocker then { kind = a.blocker.kind, id = a.blocker.item and a.blocker.item.id or false } else false,
			behindAvatar = PlaceAim.behindAvatar(a.cx, a.cz, a) } else false,
		ghostBox = box or false, -- viewport px
		avatarBox = PlaceAim.avatarBox() or false, -- viewport px (FX1)
		onItem = stat.onItem, -- FX1: the aim ray met a placed item before the ground (the aim point is under that hit)
		lift = lift.y, cameraOffset = if hum then { x = hum.CameraOffset.X, y = hum.CameraOffset.Y, z = hum.CameraOffset.Z } else false, -- FX1: the touch / gamepad camera lift
		dragging = if P and P.dragging then { onGhost = P.dragging.onGhost == true, tap = P.dragging.tap == true, moved = P.dragging.moved == true } else false,
		home = { atHome = PlaceAim.atHome(), distance = PlaceAim.homeDistance() or false, canBuild = PlaceAim.canBuild() },
		avatar = if root then { x = root.Position.X, y = root.Position.Y, z = root.Position.Z } else false,
		controls = if hum then { walkSpeed = hum.WalkSpeed, jumpHeight = hum.JumpHeight, jumpPower = hum.JumpPower,
			jumping = hum:GetStateEnabled(Enum.HumanoidStateType.Jumping), touchControls = GuiService.TouchControlsEnabled } else false,
		quiet = World.quiet == true,
		tuning = PlaceAim.TUNING,
	}
end

-- Studio-only (HAC_ClientDebug "aim", sub, ...). Subcommands:
--   "info" (or nil)          PlaceAim.info()
--   "source", s              force the aim source ("mouse" | "locked" | "touch" | "gamepad"; nil = the real one)
--   "screenOf", cx, cz       input.Position px of a pose's ground centre {x, y, on}
--   "nudge", sx, sy          the arrow / D-pad step (screen right, screen up) through Placement.nudgeScreen
--   "top", on                Placement.togglePlotView(on)
--   "roundTrip", id, restore place (from the Inventory) -> move -> store -> undo through the real paths; a log of every
--                            step with the ghost's verdict, the server's answer and the camera mode
--   "agree", n, seed, id     n server round trips at seeded random poses (Snap and Free): the ghost's verdict against
--                            the server's answer to the same Place request {n, okAgree, reasonAgree, mismatches}
function PlaceAim.debug(sub: any, a1: any, a2: any, a3: any): any
	if not (RunService:IsStudio() and P and api) then
		return nil
	end
	local function waitJob(after: number, timeout: number?): any
		local t0 = os.clock()
		while os.clock() - t0 < (timeout or 8) do
			local jobs = P.debugInfo().jobs
			local j = jobs[#jobs]
			if j and j.seq > after and (j.state == "settled" or j.state == "refused") then
				return j
			end
			task.wait(0.05)
		end
		return nil
	end
	local function lastSeq(): number
		local jobs = P.debugInfo().jobs
		return if #jobs > 0 then jobs[#jobs].seq else 0
	end
	local function waitState(pred: () -> boolean, timeout: number?): boolean
		local t0 = os.clock()
		while os.clock() - t0 < (timeout or 3) do
			if pred() then
				return true
			end
			task.wait(0.05)
		end
		return pred()
	end
	local function ghostNow(): any
		local g = P.active
		return if g then { cx = g.cx, cz = g.cz, rot = g.rot, valid = g.valid == true, reason = g.reason or false, reasonCode = g.reasonCode or false } else false
	end
	local function view(): any
		local cam = Workspace.CurrentCamera
		return { camera = if topView() then "top" else "normal", cameraType = if cam then cam.CameraType.Name else false }
	end
	-- a free cell centre for the ghost in the hand (cell centres over the owned land, nearest the avatar first)
	local function freeCell(skipCx: number?, skipCz: number?): (number?, number?)
		local g = P.active
		local x0, x1, z0, z1 = Grid.unpackBounds(P.ownBounds())
		if not (g and x0) then
			return nil, nil
		end
		local px, pz = PlaceAim.playerCell()
		local cells = {}
		for x = x0, x1 do
			for z = z0, z1 do
				table.insert(cells, { x + 0.5, z + 0.5, ((px or 4) - x - 0.5) ^ 2 + ((pz or 5) - z - 0.5) ^ 2 })
			end
		end
		table.sort(cells, function(p, q)
			return p[3] < q[3]
		end)
		for _, c in cells do
			if not (skipCx and math.abs(c[1] - skipCx) < 1e-4 and math.abs(c[2] - (skipCz :: number)) < 1e-4) then
				P.moveToPose(c[1], c[2])
				-- (FX1: the pose the ghost really took. Since W6 a small piece lands on ITS slot inside the cell, not on
				-- the cell centre: the round trip then looked for the item at the wrong pose, or "moved" a bench onto
				-- its own spot)
				local q = P.active
				if q and q.valid and not (skipCx and math.abs(q.cx - skipCx) < 1e-4 and math.abs(q.cz - (skipCz :: number)) < 1e-4) then
					return q.cx, q.cz
				end
			end
		end
		return nil, nil
	end

	if sub == nil or sub == "info" then
		return PlaceAim.info()
	elseif sub == "source" then
		override = if a1 == "mouse" or a1 == "locked" or a1 == "touch" or a1 == "gamepad" then a1 else nil
		return PlaceAim.info()
	elseif sub == "screenOf" then
		local wp = poseWorld(tonumber(a1) or 0, tonumber(a2) or 0)
		local cam = Workspace.CurrentCamera
		if not (wp and cam) then
			return false
		end
		local s, on = cam:WorldToScreenPoint(wp)
		return { x = s.X, y = s.Y, on = on, depth = s.Z }
	elseif sub == "nudge" then
		P.nudgeScreen(tonumber(a1) or 0, tonumber(a2) or 0)
		return PlaceAim.info()
	elseif sub == "top" then
		P.togglePlotView(if a1 == nil then nil else a1 == true)
		return PlaceAim.info()
	elseif sub == "roundTrip" then
		local log = {}
		local function note(step: string, ok: boolean, extra: any?)
			local e = { step = step, ok = ok, view = view() }
			for k, v in (extra or {}) :: any do
				e[k] = v
			end
			table.insert(log, e)
			return ok
		end
		local s = State.state
		local id = a1
		if type(id) ~= "string" and s then
			for k, n in s.storage or {} do
				if (tonumber(n) or 0) > 0 then
					id = k
					break
				end
			end
		end
		if type(id) ~= "string" then
			note("pick", false, { err = "nothing in the Inventory" })
			return { ok = false, log = log }
		end
		local kind = if Buildings.byId[id] then "building" else "decor"
		-- place
		P.cancel(true)
		P.begin({ kind = kind, id = id })
		if not P.active then
			note("begin", false, { err = "no ghost (not at home, or none left)" })
			return { ok = false, log = log }
		end
		local start = ghostNow()
		local ax, az = start.cx, start.cz
		if not start.valid then
			ax, az = freeCell()
		end
		if not ax then
			note("place", false, { err = "no free cell", ghost = start })
			P.cancel(true)
			return { ok = false, log = log }
		end
		local g1 = ghostNow()
		local seq = lastSeq()
		P.confirm()
		local j1 = waitJob(seq)
		if not note("place", j1 ~= nil and j1.state == "settled", { id = id, start = start, ghost = g1, server = j1 and { state = j1.state, err = j1.err, replyMs = j1.replyMs } or false }) then
			P.cancel(true)
			return { ok = false, log = log }
		end
		P.cancel(true) -- a continuous ghost may have followed
		waitState(function()
			return State.itemAt(ax, az) ~= nil
		end)
		-- move
		if not P.pickUpPose(ax, az) then
			note("pickUp", false, { err = "no ghost" })
			return { ok = false, log = log }
		end
		local bx, bz = freeCell(ax, az)
		if not bx then
			note("move", false, { err = "no second free cell" })
			P.cancel(true)
			return { ok = false, log = log }
		end
		local g2 = ghostNow()
		seq = lastSeq()
		P.confirm()
		local j2 = waitJob(seq)
		if not note("move", j2 ~= nil and j2.state == "settled", { from = { cx = ax, cz = az }, ghost = g2, server = j2 and { state = j2.state, err = j2.err, replyMs = j2.replyMs } or false }) then
			return { ok = false, log = log }
		end
		waitState(function()
			return State.itemAt(bx, bz) ~= nil and State.itemAt(ax, az) == nil
		end)
		-- store
		P.selectPose(bx, bz)
		local selected = P.selected ~= nil
		P.storeActive() -- yields until the server answered
		local gone = waitState(function()
			return State.itemAt(bx, bz) == nil
		end)
		if not note("store", selected and gone, { at = { cx = bx, cz = bz }, undo = P.undoInfo() }) then
			return { ok = false, log = log }
		end
		-- undo
		waitState(function()
			return P.undoInfo().enabled == true
		end)
		seq = lastSeq()
		local sent = P.undo()
		local j3 = if sent then waitJob(seq) else nil
		local back = waitState(function()
			return State.itemAt(bx, bz) ~= nil
		end)
		note("undo", sent == true and back, { server = j3 and { state = j3.state, err = j3.err } or false })
		if a2 == true then
			-- put it back in the Inventory, as before the trip
			P.selectPose(bx, bz)
			P.storeActive()
			note("restore", waitState(function()
				return State.itemAt(bx, bz) == nil
			end))
		end
		local all = true
		for _, e in log do
			all = all and e.ok
		end
		return { ok = all, id = id, kind = kind, log = log, session = P.session == true }
	elseif sub == "agree" then
		local n = math.clamp(math.floor(tonumber(a1) or 20), 1, 400)
		local rng = Random.new(math.floor(tonumber(a2) or 15))
		local s = State.state
		local id = a3
		if type(id) ~= "string" and s then
			for k, c in s.storage or {} do
				if (tonumber(c) or 0) > 0 then
					id = k
					break
				end
			end
		end
		if type(id) ~= "string" then
			return { ok = false, err = "nothing in the Inventory" }
		end
		local kind = if Buildings.byId[id] then "building" else "decor"
		local x0, x1, z0, z1 = Grid.unpackBounds(P.ownBounds())
		if not x0 then
			return { ok = false, err = "no bounds" }
		end
		local wasMode = P.poseMode
		local out = { n = 0, okAgree = 0, reasonAgree = 0, placed = 0, refused = 0, mismatches = {}, id = id, kind = kind, views = {} }
		for i = 1, n do
			local mode = if i % 2 == 0 then "free" else "snap"
			P.cancel(true)
			P.setMode(mode)
			-- one cell beyond the owned land on every side, so off-plot and locked-land answers are tried too
			local cx = x0 - 1 + rng:NextNumber() * (x1 - x0 + 3)
			local cz = z0 - 1 + rng:NextNumber() * (z1 - z0 + 3)
			local rot = rng:NextInteger(0, 23) * 15
			P.begin({ kind = kind, id = id, cx = cx, cz = cz, rot = rot })
			local g = P.active
			if not g then
				table.insert(out.mismatches, { i = i, err = "no ghost" })
				break
			end
			local pose = { cx = g.cx, cz = g.cz, rot = g.rot }
			local valid, code = g.valid == true, g.reasonCode or false
			out.views[view().camera] = (out.views[view().camera] or 0) + 1
			P.cancel(true)
			local reply = State.request("Place", { kind = kind, id = id, cx = pose.cx, cz = pose.cz, rot = pose.rot }, "agree#" .. i)
			local serverOk = reply.ok == true
			local serverCode = if serverOk then false else (type(reply.result) == "table" and reply.result.reason or reply.err or "?")
			out.n += 1
			if serverOk == valid then
				out.okAgree += 1
			end
			if serverOk == valid and (serverOk or serverCode == code) then
				out.reasonAgree += 1
			else
				table.insert(out.mismatches, { i = i, mode = mode, pose = pose, ghost = { valid = valid, code = code }, server = { ok = serverOk, code = serverCode, err = reply.err or false } })
			end
			if serverOk then
				out.placed += 1
				waitState(function()
					return State.itemAt(pose.cx, pose.cz) ~= nil
				end)
				task.wait(0.12)
				local x, z = math.floor(pose.cx), math.floor(pose.cz)
				local back = State.request("Store", { x = x, z = z, id = id, kind = kind, cx = pose.cx, cz = pose.cz }, "agreeStore#" .. i)
				if not back.ok then
					table.insert(out.mismatches, { i = i, err = "store back failed: " .. tostring(back.err) })
					break
				end
				waitState(function()
					return State.itemAt(pose.cx, pose.cz) == nil
				end)
			else
				out.refused += 1
			end
			task.wait(0.12)
		end
		P.cancel(true)
		P.setMode(wasMode)
		out.ok = out.n == n and out.reasonAgree == out.n
		return out
	end
	return nil
end

return PlaceAim
