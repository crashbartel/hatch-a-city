--!nonstrict
-- LandView (T2, themes pass section 5, docs/LAND_NOTES.md): the plot-expansion view on the OWNER's plot.
--   * the next locked strip (plot.Land.Level<n>, built by BuildWorld, dimmed by PlotService) gets a soft local glow and a
--     price sign ("+16 cells" / "400 coins", preset words only);
--   * one compact "Expand" prompt (E4's Prompts.register, id "land") that follows the player along that strip;
--   * the confirm dialog is T1's (Hud): activating the prompt calls the handler T1 sets with LandView.setConfirmHandler,
--     passing LandView.offer(). The dialog shows price AND area before confirming and calls LandView.buy() on "yes";
--   * after a purchase the new strip brightens with a short accent (guarded Fx + a local fade); nothing under reduced
--     motion (PlotService turns the ground to normal colours for everyone either way).
-- Started by Placement.start (guarded). Everything is local; the server is the only authority (BuyLand).
--
-- API (for T1)
--   LandView.offer() -> {level?, price?, gain, coins, canBuy, reason?, current, max?, text, short, priceText}
--       level = the next level (nil when everything is unlocked); reason: "max_level" | "not_enough_coins" | "busy" | nil
--       text = "Unlock +16 cells for 400 coins?"; short = "+16 cells"; priceText = "400 coins"
--   LandView.buy(nonce?) -> reply {ok, err?, state?, result?, friendly?}   YIELDS. Sends BuyLand{level, price, nonce};
--       a second call while one is in flight returns {ok = false, err = "busy", inFlight = true}; a lost reply is
--       retried by State.request with the same nonce (Game replays the first reply, nothing is charged twice)
--   LandView.pending -> boolean; LandView.changed (event, fires when pending or the offer changes): keep the dialog's
--       confirm button disabled while pending
--   LandView.setConfirmHandler(fn(offer)) / LandView.requested (event(offer), fires on every prompt activation)
--   LandView.friendly(err) -> short preset words for BuyLand errors
--   LandView.debugInfo() -> {plot, level, next, strip, prompt, sign}
--   LandView.setGridLines(on) (for worker 9's Placement): thin cell lines over the OWNED land of the own plot while
--       placing (Grid mode A/B "quieter overlay": the checker is soft, the lines only show while a ghost is out).
--       Local parts in HAC_ClientFX, re-drawn when the land level changes; LandView.setGridLines(false) removes them.
-- Grid mode (docs/GRID_NOTES.md): every stud distance here that belongs to the grid scales with Grid.CELL_STUDS.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local HttpService = game:GetService("HttpService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Tuning = require(Shared:WaitForChild("Tuning"))
local Land = require(Shared:WaitForChild("Land"))
local Grid = require(Shared:WaitForChild("Grid"))

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))
local World = require(Client:WaitForChild("World"))

local player = Players.LocalPlayer

local LandView = {}
LandView.pending = false
local changedEvent = Instance.new("BindableEvent")
LandView.changed = changedEvent.Event
local requestedEvent = Instance.new("BindableEvent")
LandView.requested = requestedEvent.Event
local confirmHandler: ((any) -> ())? = nil

local SIGN_COLOR = Color3.fromRGB(255, 250, 235)
local SIGN_TEXT = Color3.fromRGB(70, 50, 40)
local GLOW_COLOR = Color3.fromRGB(255, 221, 120)
local ACCENT_COLOR = Color3.fromRGB(255, 236, 150)
-- price sign (M10 A03): offset-sized, so its drawn size is the same at every camera distance and zoom (the cap); the
-- details show only where the Expand prompt does (nearest point of the next strips + PROMPT_LIFT, its anchor), with
-- hysteresis so walking along the edge never flickers. Out of range the strip's own glow is the only marker. In range
-- it rides on the Expand prompt's anchor point, drawn ABOVE the prompt button (an empty band of SIGN_STACK px under the
-- plate; the button is 52 px x HUD scale plus a 4 px gap), so the button never covers it (it used to hide the sign
-- whenever the player walked straight at it).
local SIGN_W, SIGN_H = 150, 52 -- px (was 170 x 64)
local SIGN_SHOW = 16 -- studs: Prompts.PROMPT_RANGE, where the Expand button appears
local SIGN_HIDE = 20 -- studs: Prompts FADE_END, where the prompt chip is gone
local function signStack(): number
	return math.floor(10 + 56 * UI.scale()) -- px under the plate: Prompts button (52 x scale) + GAP 4 + the key badge
end
-- grid-relative distances (LEGACY / A 8-stud cells: 6 / 2 / 0.2; B 6-stud cells: 4.5 / 1.5 / 0.15)
local CELL = Grid.CELL_STUDS
local SIGN_LIFT = CELL * 0.75 -- price sign above the strip's top centre
local STRIP_INSET = CELL / 4 -- the prompt anchor stays this far inside the strip's edges
local OVERLAY_INSET = CELL / 40 -- glow / accent overlays are this much smaller than the strip on each axis
-- avatar-relative (not grid): the prompt floats at chest height above the strip
local PROMPT_LIFT = 3
-- placing grid lines
local LINE_W = 0.14
local LINE_Y = 0.07 -- above the Floor top (tiles reach 0.05)
local LINE_T = 0.45
local LINE_T_FAINT = 0.8 -- Free mode (setGridLines(true, {faint = true})): the cells are a hint, not a rule

local function optional(name: string): any
	local m = Client:FindFirstChild(name)
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, mod = pcall(require, m)
	return if ok and type(mod) == "table" then mod else nil
end

local function signNearNext(wasNear: boolean, d: number): boolean
	return d <= (if wasNear then SIGN_HIDE else SIGN_SHOW)
end
assert(
	signNearNext(false, 16) and not signNearNext(false, 18) and signNearNext(true, 18) and not signNearNext(true, 21),
	"LandView: sign hysteresis"
)

local function reduced(): boolean
	return UI.Motion and UI.Motion.reduced == true
end

-- comfort M2 (R4): BuyLand refusals read from State's one word table; with the reply the amount is named
-- ("Need 94 more coins, about 3 min"), and a server `busy` says "One moment, saving..."
function LandView.friendly(err: string?, reply: any?): string
	if type(reply) == "table" then
		return State.message(reply) or State.friendly(err, reply)
	end
	return State.friendly(err)
end

-- state ---------------------------------------------------------------------------------------------------------------
local function currentLevel(s: any): number
	local lv = s and type(s.land) == "table" and s.land.level
	if type(lv) ~= "number" then
		local plot = World.ownPlot()
		lv = plot and plot:GetAttribute("LandLevel")
	end
	return if type(lv) == "number" and lv >= 1 then math.floor(lv) else 1
end

-- M13 B41 (D11): a land price on the sign and in the dialog, the one formatter rounded up ("1.5K", never below the price)
local function commas(n: number): string
	return UI.priceNumber(n)
end

-- The next purchase as the server described it (state.land.next) or, when the state has no land block yet, as the
-- shared Land table computes it. canBuy is the client's guess; the server re-checks everything.
function LandView.offer(): any
	local s = State.state
	local coins = (s and tonumber(s.coins)) or 0
	local current = currentLevel(s)
	local nx
	if s and type(s.land) == "table" then
		nx = s.land.next -- nil = fully expanded (server's word)
	else
		nx = Land.next({ land = { level = current }, coins = coins }, Tuning)
	end
	local o: any = { current = current, coins = coins, max = Land.count(Tuning), gain = 0, canBuy = false }
	if type(nx) ~= "table" or type(nx.level) ~= "number" or type(nx.price) ~= "number" then
		o.reason = "max_level"
		o.text, o.short, o.priceText = "All land unlocked", "All land unlocked", ""
		return o
	end
	o.level, o.price = nx.level, nx.price
	o.gain = if type(nx.gain) == "number" then nx.gain else Land.gain(nx.level, Tuning)
	o.short = `+{o.gain} cells`
	o.priceText = `{commas(o.price)} coins`
	o.text = `Unlock +{o.gain} cells for {commas(o.price)} coins?`
	if LandView.pending then
		o.reason = "busy"
	elseif coins < o.price then
		o.reason = "not_enough_coins"
	else
		o.canBuy = true
	end
	return o
end

function LandView.setConfirmHandler(fn: ((any) -> ())?)
	confirmHandler = fn
end

-- strip geometry --------------------------------------------------------------------------------------------------------
local function levelFolder(plot: Model?, level: number?): Instance?
	local land = plot and plot:FindFirstChild("Land")
	return if land and level then land:FindFirstChild("Level" .. level) else nil
end

local function stripParts(folder: Instance?): { BasePart }
	local out = {}
	if folder then
		for _, p in folder:GetChildren() do
			if p:IsA("BasePart") and string.sub(p.Name, 1, 5) == "Strip" then
				table.insert(out, p)
			end
		end
	end
	return out
end

-- the point on the strips nearest to `pos`, on their top surface (world)
local function nearestOnStrips(parts: { BasePart }, pos: Vector3): Vector3?
	local best, bestD = nil, math.huge
	for _, p in parts do
		local lp = p.CFrame:PointToObjectSpace(pos)
		local h = p.Size / 2
		local ix, iz = math.min(STRIP_INSET, h.X), math.min(STRIP_INSET, h.Z)
		local c = Vector3.new(math.clamp(lp.X, -h.X + ix, h.X - ix), h.Y, math.clamp(lp.Z, -h.Z + iz, h.Z - iz))
		local w = p.CFrame:PointToWorldSpace(c)
		local d = (w - pos).Magnitude
		if d < bestD then
			best, bestD = w, d
		end
	end
	return best
end

-- the largest strip's top centre (sign position)
local function signPoint(parts: { BasePart }): Vector3?
	local big, area = nil, -1
	for _, p in parts do
		-- integration pass: equal strips (level 4 has two) tie-break by name, so the sign sits on the same side of the
		-- plot in every slot (GetChildren order differed between Plot1 and the turned Plot4)
		local a = p.Size.X * p.Size.Z
		if a > area or (a == area and big and p.Name < big.Name) then
			big, area = p, p.Size.X * p.Size.Z
		end
	end
	return big and (big.Position + Vector3.new(0, big.Size.Y / 2, 0))
end

-- local visuals: glow over the next strip + price sign ----------------------------------------------------------------
local view = { plot = nil, level = nil, glow = {}, sign = nil, signAnchor = nil, signNear = false }

local function fxFolder(): Instance
	return Workspace:FindFirstChild("HAC_ClientFX") or Workspace
end

local function clearVisuals()
	for _, g in view.glow do
		g:Destroy()
	end
	view.glow = {}
	if view.sign then
		view.sign:Destroy()
		view.sign = nil
	end
	if view.signAnchor then
		view.signAnchor:Destroy()
		view.signAnchor = nil
	end
	view.signNear = false
	view.level = nil
	view.stripKey = nil
end

local function overlay(p: BasePart, color: Color3, transparency: number, name: string): BasePart
	local g = Instance.new("Part")
	g.Name = name
	g.Anchored = true
	g.CanCollide = false
	g.CanQuery = false
	g.CanTouch = false
	g.CastShadow = false
	g.Material = Enum.Material.SmoothPlastic
	g.Color = color
	g.Transparency = transparency
	g.Size = Vector3.new(p.Size.X - OVERLAY_INSET, 0.1, p.Size.Z - OVERLAY_INSET)
	g.CFrame = p.CFrame * CFrame.new(0, p.Size.Y / 2 + 0.12, 0) -- just above the checker tiles (top + 0.05)
	g.Parent = fxFolder()
	return g
end

local function buildSign(at: Vector3)
	local anchor = Instance.new("Part")
	anchor.Name = "LandSignAnchor"
	anchor.Anchored = true
	anchor.CanCollide = false
	anchor.CanQuery = false
	anchor.CanTouch = false
	anchor.Transparency = 1
	anchor.Size = Vector3.new(0.2, 0.2, 0.2)
	anchor.CFrame = CFrame.new(at + Vector3.new(0, SIGN_LIFT, 0))
	anchor.Parent = fxFolder()
	local gui = Instance.new("BillboardGui")
	gui.Name = "HAC_LandSign"
	gui.Adornee = anchor
	view.signStack = signStack()
	gui.Size = UDim2.fromOffset(SIGN_W, SIGN_H + view.signStack)
	gui.SizeOffset = Vector2.new(0, 0.5) -- bottom edge on the anchor; the plate is the top SIGN_H px
	-- no MaxDistance: the range check in updateSign decides (a camera-distance cut hid it at full zoom-out in range)
	gui.AlwaysOnTop = true -- only shown in range, where the own avatar stands between camera and sign (it cut the price)
	gui.Enabled = false -- updateSign turns it on once the player is in range
	gui.LightInfluence = 0
	gui.ResetOnSpawn = false
	local plate = Instance.new("Frame")
	plate.Name = "Plate"
	plate.Size = UDim2.new(1, 0, 0, SIGN_H)
	plate.BackgroundColor3 = SIGN_COLOR
	plate.BorderSizePixel = 0
	plate.Parent = gui
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 12)
	corner.Parent = plate
	local stroke = Instance.new("UIStroke")
	stroke.Thickness = 2
	stroke.Color = SIGN_TEXT
	stroke.Parent = plate
	local area = UI.label("", 18, { Name = "Area", TextColor3 = SIGN_TEXT, Size = UDim2.new(1, -12, 0.5, 0), Position = UDim2.fromOffset(6, 2), Parent = plate })
	local price = UI.label("", 16, { Name = "Price", TextColor3 = SIGN_TEXT, Size = UDim2.new(1, -12, 0.5, -2), Position = UDim2.new(0, 6, 0.5, 0), Parent = plate })
	-- dark text on the light plank: drop UI.label's dark outline (it made the words muddy at a distance)
	for _, l in { area, price } do
		local st = l:FindFirstChildOfClass("UIStroke")
		if st then
			st:Destroy()
		end
	end
	gui.Parent = player:WaitForChild("PlayerGui")
	view.sign, view.signAnchor = gui, anchor
	view.signArea, view.signPrice = area, price
end

-- sign visibility (QA 22 bugs 9 / 15) ---------------------------------------------------------------------------------
-- The sign is the lowest-priority thing on screen: it hides while LandView.signHider(rect) says so (Placement: a ghost is
-- out, or the Build / Plot view would show it over owned land) and while it would sit under a world prompt or the coach
-- line (those are what the player acts on). rect = the sign's drawn rectangle {x0, y0, x1, y1} in viewport px (nil when
-- off screen). Checked a few times a second and on demand (LandView.updateSign).
LandView.signHider = nil :: ((any) -> boolean)?
local function guiShown(o: Instance?): boolean
	while o and not o:IsA("LayerCollector") do
		if o:IsA("GuiObject") and not o.Visible then
			return false
		end
		o = o.Parent
	end
	return o ~= nil and (not o:IsA("ScreenGui") or (o :: ScreenGui).Enabled)
end
local function signCovered(r: { number }): boolean
	local inset = Vector2.zero
	pcall(function()
		inset = game:GetService("GuiService"):GetGuiInset()
	end)
	local objs = {}
	local Prompts = optional("Prompts")
	-- prompts suppressed = a dialog / hatch card / Build view owns the screen: the sign steps aside too (it showed
	-- through beside the hatch card's side chips)
	if Prompts and type(Prompts.isSuppressed) == "function" then
		local okS, sup = pcall(Prompts.isSuppressed)
		if okS and sup == true then
			return true
		end
	end
	if Prompts and type(Prompts.screenRoot) == "function" then
		local ok, root = pcall(Prompts.screenRoot)
		if ok and root then
			for _, c in root:GetChildren() do
				if c:IsA("GuiObject") then
					-- IgnoreGuiInset layer: its LOCAL coordinates are viewport px, but AbsolutePosition still counts from below
					-- the top bar (Root reads (0, -58) in Studio), so shift by -Root (M10 A03: with zero the prompt looked 58 px
					-- higher than drawn and hid the sign while the player walked straight at it)
					table.insert(objs, { c, -root.AbsolutePosition })
				end
			end
		end
	end
	local coach = UI.guis and UI.guis.Coach
	local line = coach and coach.Root and coach.Root:FindFirstChild("CoachLine")
	if line then
		for _, c in line:GetChildren() do
			if c:IsA("GuiObject") then
				table.insert(objs, { c, inset })
			end
		end
	end
	for _, pair in objs do
		local o, off = pair[1], pair[2]
		if guiShown(o) and o.AbsoluteSize.X > 0 then
			local p = o.AbsolutePosition + off
			if p.X < r[3] and p.X + o.AbsoluteSize.X > r[1] and p.Y < r[4] and p.Y + o.AbsoluteSize.Y > r[2] then
				return true
			end
		end
	end
	return false
end
function LandView.updateSign()
	local g = view.sign
	if not g then
		return
	end
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	-- M10 A03 fix 2: every strip of the offer, exactly the Expand prompt's anchor (one sign, it moves to that point)
	local near = hrp and nearestOnStrips(stripParts(levelFolder(view.plot, view.level)), hrp.Position)
	local d = if near then (near + Vector3.new(0, PROMPT_LIFT, 0) - hrp.Position).Magnitude else math.huge
	view.signNear = signNearNext(view.signNear, d)
	if near and view.signNear and view.signAnchor then
		view.signAnchor.CFrame = CFrame.new(near + Vector3.new(0, PROMPT_LIFT, 0)) -- the Expand prompt's point
	end
	local rect = nil
	local cam = Workspace.CurrentCamera
	if cam and view.signAnchor then
		local v, on = cam:WorldToViewportPoint(view.signAnchor.Position)
		if on then
			local top = v.Y - (view.signStack or 0) - SIGN_H -- the plate only (the band under it is empty)
			rect = { v.X - SIGN_W / 2, top, v.X + SIGN_W / 2, top + SIGN_H }
		end
	end
	local hide = not view.signNear
	if not hide and LandView.signHider then
		local ok, res = pcall(LandView.signHider, rect)
		hide = ok and res == true
	end
	if not hide and rect then
		hide = signCovered(rect)
	end
	if g.Enabled == hide then
		g.Enabled = not hide
	end
end

-- placing grid lines (setGridLines) ------------------------------------------------------------------------------------
local lines = { on = false, faint = false, parts = {} :: { BasePart }, sig = "" }

local function clearLines()
	for _, p in lines.parts do
		p:Destroy()
	end
	lines.parts = {}
	lines.sig = ""
end

-- the owner's bounds: state.land.bounds when the server sent them, else Land.bounds(level)
local function ownedBounds(): any
	local s = State.state
	local b = s and type(s.land) == "table" and s.land.bounds
	if b and Grid.unpackBounds(b) ~= nil then
		return b
	end
	return Land.bounds(currentLevel(s), Tuning)
end

local function drawLines()
	local plot = World.ownPlot()
	if not (lines.on and plot and plot:FindFirstChild("Floor")) then
		if #lines.parts > 0 then
			clearLines()
		end
		return
	end
	local x0, x1, z0, z1 = Grid.studRect(ownedBounds())
	local sig = `{plot:GetFullName()}|{x0},{x1},{z0},{z1}`
	local t = if lines.faint then LINE_T_FAINT else LINE_T
	if sig == lines.sig and #lines.parts > 0 then
		for _, p in lines.parts do -- only the faintness changed (Snap <-> Free): no rebuild
			if p.Transparency ~= t then
				p.Transparency = t
			end
		end
		return
	end
	clearLines()
	lines.sig = sig
	local origin = World.plotOrigin(plot)
	local c = Grid.COLORS.line
	local color = Color3.fromRGB(c[1], c[2], c[3])
	local function bar(cx: number, cz: number, sx: number, sz: number)
		local p = Instance.new("Part")
		p.Name = "LandGridLine"
		p.Anchored = true
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.CastShadow = false
		p.Material = Enum.Material.SmoothPlastic
		p.Color = color
		p.Transparency = t
		p.Size = Vector3.new(sx, 0.04, sz)
		p.CFrame = origin * CFrame.new(cx, LINE_Y, cz)
		p.Parent = fxFolder()
		table.insert(lines.parts, p)
	end
	local nx = math.floor((x1 - x0) / CELL + 0.5)
	local nz = math.floor((z1 - z0) / CELL + 0.5)
	for i = 0, nx do
		bar(x0 + i * CELL, (z0 + z1) / 2, LINE_W, z1 - z0 + LINE_W)
	end
	for j = 0, nz do
		bar((x0 + x1) / 2, z0 + j * CELL, x1 - x0 + LINE_W, LINE_W)
	end
end

-- Placement (worker 9): LandView.setGridLines(true) when a ghost appears, (false) when placing ends.
-- Free-build pass (worker 08): opts = {faint = true} draws the same lines fainter (Free mode); omitted = normal.
function LandView.setGridLines(on: boolean, opts: any?)
	lines.on = on == true
	lines.faint = type(opts) == "table" and opts.faint == true
	local ok, err = pcall(drawLines)
	if not ok then
		warn("[HAC] LandView.setGridLines: " .. tostring(err))
	end
end

local lastSig = ""
local function notify(o: any)
	local sig = `{tostring(o.level)}|{tostring(o.price)}|{o.gain}|{o.coins}|{tostring(o.canBuy)}|{tostring(o.reason)}|{tostring(LandView.pending)}`
	if sig ~= lastSig then
		lastSig = sig
		changedEvent:Fire()
	end
end

local function refresh()
	if lines.on then
		pcall(drawLines)
	end
	local plot = World.ownPlot()
	local o = LandView.offer()
	local nextLevel = o.level
	local folder = levelFolder(plot, nextLevel)
	local parts = stripParts(folder)
	if not plot or not nextLevel or #parts == 0 then
		if view.level ~= nil or view.sign then
			clearVisuals()
		end
		view.plot = plot
		notify(o)
		return
	end
	-- M14P2 W1: the glow and sign are built from the strips that exist NOW; strips that stream in (or out) later change
	-- this key and rebuild them on the next refresh (State.changed or the 1 s re-check below)
	local names = {}
	for _, p in parts do
		table.insert(names, p.Name)
	end
	table.sort(names)
	local stripKey = table.concat(names, ",")
	if view.plot ~= plot or view.level ~= nextLevel or view.stripKey ~= stripKey then
		clearVisuals()
		view.plot, view.level, view.stripKey = plot, nextLevel, stripKey
		view.rebuilds = (view.rebuilds or 0) + 1
		for _, p in parts do
			table.insert(view.glow, overlay(p, GLOW_COLOR, 0.72, "LandNextGlow"))
		end
		local at = signPoint(parts)
		if at then
			buildSign(at)
		end
	end
	if view.sign then
		view.signArea.Text = o.short
		view.signPrice.Text = o.priceText
	end
	notify(o)
end

-- purchase ------------------------------------------------------------------------------------------------------------
local function celebrate(level: number)
	if reduced() then
		return -- reduced motion: the ground simply turns to normal colours (PlotService)
	end
	local parts = stripParts(levelFolder(World.ownPlot(), level))
	local Fx = optional("Fx")
	for _, p in parts do
		local g = overlay(p, ACCENT_COLOR, 0.35, "LandUnlockAccent")
		local tw = TweenService:Create(g, TweenInfo.new(0.9, Enum.EasingStyle.Sine, Enum.EasingDirection.Out), { Transparency = 1 })
		tw.Completed:Connect(function()
			g:Destroy()
		end)
		tw:Play()
	end
	local at = signPoint(parts)
	if Fx and type(Fx.play) == "function" and at then
		-- "land_unlock" if T7 adds it (Fx.has), else the small existing building-landing puff
		local name = if type(Fx.has) == "function" and Fx.has("land_unlock") then "land_unlock" else "building_land"
		pcall(Fx.play, name, at, {})
	end
end

function LandView.buy(nonce: string?): any
	if LandView.pending then
		return { ok = false, err = "busy", inFlight = true, friendly = "Buying..." } -- own second tap: not the server's busy
	end
	local o = LandView.offer()
	if not o.level then
		return { ok = false, err = "max_level", friendly = LandView.friendly("max_level") }
	end
	local n = if type(nonce) == "string" and #nonce > 0 and #nonce <= 64 then nonce else State.newNonce() -- fix pass B: "<seq>:<guid>"
	local payload = { level = o.level, price = o.price, nonce = n }
	LandView.pending = true
	changedEvent:Fire()
	-- lost replies: State.request re-sends the SAME nonce and settles from the state (never "network" for BuyLand)
	local reply = State.request("BuyLand", payload, "land")
	LandView.pending = false
	if reply.ok then
		celebrate(o.level)
	end
	reply.friendly = if reply.ok then nil else LandView.friendly(reply.err, reply)
	refresh()
	return reply
end

-- prompt ----------------------------------------------------------------------------------------------------------------
local promptOk = false
local function activate()
	local o = LandView.offer()
	requestedEvent:Fire(o)
	if confirmHandler then
		local ok, err = pcall(confirmHandler, o)
		if not ok then
			warn("[HAC] LandView: confirm handler: " .. tostring(err))
		end
	elseif not LandView._warnedNoHandler then
		LandView._warnedNoHandler = true
		warn("[HAC] LandView: no confirm dialog registered (T1: LandView.setConfirmHandler)")
	end
end

local function registerPrompt()
	local Prompts = optional("Prompts")
	if not (Prompts and type(Prompts.register) == "function") then
		warn("[HAC] LandView: Prompts missing; no Expand prompt (the price sign still shows)")
		return
	end
	local ok, err = pcall(Prompts.register, "land", {
		kind = "land",
		owner = function(): number?
			return player.UserId
		end,
		-- the prompt sits on the next strip at the point nearest the player, so it is reachable anywhere along it
		anchor = function(): Vector3?
			local parts = stripParts(levelFolder(view.plot, view.level))
			local char = player.Character
			local hrp = char and char:FindFirstChild("HumanoidRootPart")
			if #parts == 0 or not hrp then
				return nil
			end
			local p = nearestOnStrips(parts, hrp.Position)
			return p and (p + Vector3.new(0, PROMPT_LIFT, 0))
		end,
		getState = function(): any
			if not view.level or not view.plot or view.plot ~= World.ownPlot() then
				return nil
			end
			local o = LandView.offer()
			if not o.level then
				return nil
			end
			if LandView.pending then
				return { status = "One moment", action = "Expand", icon = "lock", enabled = false, target = "land" }
			end
			return { status = o.short, action = "Expand", icon = "lock", enabled = true, target = "land" }
		end,
		onActivate = UI.debounce(activate, 0.5),
	})
	if not ok then
		warn("[HAC] LandView: prompt register failed: " .. tostring(err))
		return
	end
	promptOk = true
end

function LandView.debugInfo(): any
	return {
		plot = view.plot and view.plot.Name,
		level = currentLevel(State.state),
		next = view.level,
		strips = #stripParts(levelFolder(view.plot, view.level)),
		glow = #view.glow, stripKey = view.stripKey, rebuilds = view.rebuilds or 0, -- M14P2 W1
		sign = view.sign ~= nil,
		signShown = view.sign ~= nil and view.sign.Enabled,
		prompt = promptOk,
		pending = LandView.pending,
		offer = LandView.offer(),
	}
end

local started = false
function LandView.start()
	if started then
		return
	end
	started = true
	registerPrompt()
	State.changed:Connect(function()
		refresh()
	end)
	-- the sign steps aside for a ghost / prompts / the coach line (cheap: one projection + a few rects); every 0.1 s like
	-- the prompts' own evaluation, so the sign keeps step with the Expand button it rides on
	task.spawn(function()
		while true do
			task.wait(0.1)
			pcall(LandView.updateSign)
		end
	end)
	-- the own plot and its Land folder can replicate after the first state push; re-check gently
	task.spawn(function()
		while true do
			local ok, err = pcall(refresh)
			if not ok then
				warn("[HAC] LandView: " .. tostring(err))
			end
			task.wait(1)
		end
	end)
end

return LandView
