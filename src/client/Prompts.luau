--!nonstrict
-- Compact world prompts (docs/ECONOMY_PASS.md "Compact world prompts", docs/UI_ECONOMY.md section 2).
-- One system for every world-anchored interaction: cradles, the shop counter, the leaderboard boards.
--
-- API
--   Prompts.register(id, {
--     anchor = BasePart | () -> (CFrame | Vector3 | nil),  -- BasePart: the prompt sits 0.5 studs above its top face;
--                                                         -- function: the world point the prompt's bottom-centre sits on
--                                                         -- (put it ABOVE the object, e.g. above the egg top)
--     kind = "cradle" | "shop" | "board" | ...,
--     range = number?,                                    -- interaction range, default PROMPT_RANGE (16)
--     owner = number | () -> number?,                     -- optional UserId: anyone else gets no action (status only)
--     getState = () -> {status, action, icon, enabled, timer, target}?,   -- nil = hidden
--     onActivate = () -> (),
--   })                                                    -- registering an existing id replaces it
--   Prompts.unregister(id)
--   Prompts.setSuppressed(reason, on)                     -- "build", "dialog", "hatch", "visiting", ...: any = all hidden
--   Prompts.setAvoidProvider(() -> {GuiObject})           -- HUD pieces prompts must not cover (Hud sets it)
--   Prompts.distance(id) -> number?                       -- character distance to that anchor (last evaluation)
--   Prompts.lastActivated() -> (id?, kind?)
--   Prompts.debugInfo() -> table
--   Pure (no services, QA can assert): Prompts.decide(dist, focused, hudScale) -> decision,
--   Prompts.pickFocus(candidates, currentId) -> id?, Prompts.place(rect, avoid, safe, maxShift) -> (x, y)?
--
-- getState fields: status (short word: "Ready", "Snug", "Maple Lane"), action (button word: "Hatch", "Add egg",
-- "Shop"), icon (UI.ICON key for the button or the chip), enabled (false = show the status chip, no button), timer
-- (seconds left, shown as m:ss on the chip), target (tutorial pointer tag for the button; defaults to the kind for
-- shop/board prompts), priority (optional number, default 0: within range only the highest priority can take the
-- focus; cradles: Hatch 1, Add egg 0).
--
-- Behaviour: distances and states are evaluated 10 times a second; positions follow the camera every frame for the
-- (at most a few) shown prompts. Within `range` only the NEAREST interactable shows its button (hysteresis HYST
-- studs so two cradles 9 studs apart never flicker); the others show at most a small status chip; between range and
-- FADE_END the chips fade; beyond FADE_END nothing shows. Sizes scale with distance, clamped (button 119 x 52 near,
-- 110 x 48 at the range edge, at HUD scale 1 = 844 x 390), times the HUD's phone scale on larger screens.
-- Off-screen / behind-camera anchors hide. A prompt is never pushed down onto its object; it moves left, right or up
-- to clear HUD rectangles, and hides when no clear spot exists (a chip also hides when it would touch the button).
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TextService = game:GetService("TextService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))

local Prompts = {}

-- tuning (screen numbers are drawn px at HUD scale 1) ----------------------------------------------------------
local CONFIG = {
	PROMPT_RANGE = 16, -- studs: buttons only inside this
	FADE_END = 20, -- studs: chips fully hidden here
	NEAR = 6, -- studs: full size at or under this
	HYST = 1.5, -- studs: a new nearest must beat the current one by this much
	BUTTON_W = 126, -- design size of the button (Pack Button sm is 55 tall)
	BUTTON_H = 55,
	K_NEAR = 52 / 55, -- 119 x 52 drawn
	K_FAR = 48 / 55, -- 110 x 48 drawn: never under the 48 px tap target
	CHIP_K_NEAR = 1, -- chip: 30 px tall, text 15
	CHIP_K_FAR = 0.85, -- 25.5 px tall, text 12.75
	CHIP_H = 30,
	GAP = 4, -- px between the anchor point and the prompt's bottom edge
	MAX_SHIFT = 140, -- px: a prompt never moves further than this from its anchor to clear the HUD
	FADE_SECONDS = 0.15,
	EVAL_SECONDS = 0.1,
}
Prompts.CONFIG = CONFIG
Prompts.PROMPT_RANGE = CONFIG.PROMPT_RANGE
-- Comfort H1: own cradles register with this range (World). Five cradles 7 studs apart (9 on the wide porch) make a
-- 28 (36) stud row: from the middle of the porch the end cradles sit about 15 (19) studs away. M12 B30: the row is
-- centred and the arrival is between cradles 1 and 2 (x -10.5), so from there cradle 4 sits 18.3 and cradle 5 25.1
-- (out of reach until the player walks right). Chips fade out at 24.
Prompts.CRADLE_RANGE = 20
Prompts.extraInfo = nil :: (() -> any)?

local function lerp(a: number, b: number, t: number): number
	return a + (b - a) * t
end

-- PURE: the size / visibility decision for one prompt.
-- dist: studs from the character; focused: this prompt is the chosen nearest interactable (its action is allowed);
-- hudScale: UI.scale() (clamped 1..1.6). Returns {visible, interactive, alpha, k, w, h} where w/h are drawn px of the
-- button (interactive) or the chip height (w = nil: the chip width follows its text).
function Prompts.decide(dist: number?, focused: boolean, hudScale: number?, cfg: any?): any
	cfg = cfg or CONFIG
	local hs = math.clamp(hudScale or 1, 1, 1.6)
	if type(dist) ~= "number" or dist ~= dist or dist >= cfg.FADE_END then
		return { visible = false, interactive = false, alpha = 0, k = 0 }
	end
	dist = math.max(dist, 0)
	if focused and dist <= cfg.PROMPT_RANGE then
		local t = math.clamp((dist - cfg.NEAR) / (cfg.PROMPT_RANGE - cfg.NEAR), 0, 1)
		local k = lerp(cfg.K_NEAR, cfg.K_FAR, t) * hs
		return { visible = true, interactive = true, alpha = 1, k = k, w = cfg.BUTTON_W * k, h = cfg.BUTTON_H * k }
	end
	local alpha = if dist <= cfg.PROMPT_RANGE then 1 else math.clamp((cfg.FADE_END - dist) / (cfg.FADE_END - cfg.PROMPT_RANGE), 0, 1)
	local t = math.clamp((dist - cfg.NEAR) / (cfg.FADE_END - cfg.NEAR), 0, 1)
	local k = lerp(cfg.CHIP_K_NEAR, cfg.CHIP_K_FAR, t) * hs
	return { visible = alpha > 0.01, interactive = false, alpha = alpha, k = k, h = cfg.CHIP_H * k }
end

-- PURE: candidates = {{id, dist, priority?}} (interactables in range). Only the highest `priority` (default 0) competes
-- (Comfort H1: a Ready cradle's Hatch beats an empty cradle's "Add egg", wherever the focus sat before). Among those,
-- keeps `currentId` unless another is nearer by more than HYST studs or the current one left the list. Ties break by
-- id so the choice is stable.
function Prompts.pickFocus(candidates: { any }, currentId: string?, cfg: any?): string?
	cfg = cfg or CONFIG
	local top = -math.huge
	for _, c in candidates do
		top = math.max(top, tonumber(c.priority) or 0)
	end
	local best, cur = nil, nil
	for _, c in candidates do
		if (tonumber(c.priority) or 0) >= top then
			if best == nil or c.dist < best.dist or (c.dist == best.dist and tostring(c.id) < tostring(best.id)) then
				best = c
			end
			if c.id == currentId then
				cur = c
			end
		end
	end
	if cur and best and cur.dist <= best.dist + cfg.HYST then
		return cur.id
	end
	return best and best.id or nil
end

local function overlaps(a: any, b: any): boolean
	return a.x < b.x + b.w and a.x + a.w > b.x and a.y < b.y + b.h and a.y + a.h > b.y
end
Prompts.overlaps = overlaps

-- PURE: rect = {x, y, w, h} (top-left, px) wanted for the prompt; avoid = list of rects; safe = {x, y, w, h}.
-- Returns the nearest clear (x, y): clamped sideways into the safe area, moved up off the safe bottom, and moved left,
-- right or up (never down: it sits above its object) to clear every avoid rect, at most maxShift px. nil = no spot
-- (or the anchor is so high that the prompt would have to move down onto its object).
function Prompts.place(rect: any, avoid: { any }, safe: any, maxShift: number?): (number?, number?)
	local w, h = rect.w, rect.h
	local maxD = maxShift or CONFIG.MAX_SHIFT
	if rect.y < safe.y then
		return nil -- would have to come down over the object
	end
	local function fix(x: number, y: number): (number, number)
		x = math.clamp(x, safe.x, math.max(safe.x, safe.x + safe.w - w))
		y = math.min(y, safe.y + safe.h - h)
		return x, y
	end
	local cands = {}
	local x0, y0 = fix(rect.x, rect.y)
	table.insert(cands, { x0, y0 })
	for _, r in avoid do
		table.insert(cands, { r.x - w - 1, y0 })
		table.insert(cands, { r.x + r.w + 1, y0 })
		table.insert(cands, { x0, r.y - h - 1 })
		table.insert(cands, { r.x - w - 1, r.y - h - 1 })
		table.insert(cands, { r.x + r.w + 1, r.y - h - 1 })
	end
	local bestX, bestY, bestD = nil, nil, math.huge
	for _, c in cands do
		local x, y = fix(c[1], c[2])
		local d = math.abs(x - rect.x) + math.abs(y - rect.y)
		if d < bestD and d <= maxD and y >= safe.y and y <= rect.y + 0.5 then
			local probe = { x = x, y = y, w = w, h = h }
			local clear = true
			for _, r in avoid do
				if overlaps(probe, r) then
					clear = false
					break
				end
			end
			if clear then
				bestX, bestY, bestD = x, y, d
			end
		end
	end
	return bestX, bestY
end

-- runtime ----------------------------------------------------------------------------------------------------------
local player = Players.LocalPlayer
local entries: { [string]: any } = {}
local order: { string } = {}
local suppressed: { [string]: boolean } = {}
local focusId: string? = nil
local lastActivatedId: string? = nil
local avoidProvider: (() -> { GuiObject })? = nil
-- "yield" targets (the coach line): the action button may sit on them and they hide while it does (callback), so the
-- button stays above its object instead of being pushed up into the top HUD strip; chips still keep clear of them.
local yieldProvider: (() -> { GuiObject })? = nil
local yieldCallback: ((boolean) -> ())? = nil
local yielding = false
local gui: ScreenGui? = nil
local root: Frame? = nil
local conn: RBXScriptConnection? = nil
local evalAcc = math.huge
local lastSafe = nil

local function anyBuilt(): boolean
	return next(entries) ~= nil
end

local function layer(): Frame
	if root and root.Parent and gui and gui.Parent then
		return root :: Frame
	end
	local pg = player:WaitForChild("PlayerGui")
	local old = pg:FindFirstChild("HAC_Prompts")
	if old then
		old:Destroy()
	end
	-- full screen (ScreenInsets None + IgnoreGuiInset): local coordinates == Camera viewport coordinates
	local g = UI.new("ScreenGui", { Name = "HAC_Prompts", ResetOnSpawn = false, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, DisplayOrder = 6, IgnoreGuiInset = true })
	pcall(function()
		(g :: any).SafeAreaCompatibility = Enum.SafeAreaCompatibility.None
	end)
	pcall(function()
		g.ScreenInsets = Enum.ScreenInsets.None
	end)
	local r = UI.new("Frame", { Name = "Root", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = g })
	g.Parent = pg
	gui, root = g, r
	return r
end

local function textWidth(text: string, size: number): number
	local ok, b = pcall(TextService.GetTextSize, TextService, text, size, UI.FONT, Vector2.new(10000, 1000))
	return if ok then b.X + 6 else #text * size * 0.6 + 6
end

-- visuals --------------------------------------------------------------------------------------------------------
local function buildChip(e)
	local chip = UI.new("Frame", { Name = "Chip", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.2, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.fromScale(0.5, 1), Size = UDim2.fromOffset(80, CONFIG.CHIP_H), Visible = false, Parent = e.holder })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 10), Parent = chip })
	local label = UI.label("", 15, { Name = "Text", Position = UDim2.fromOffset(8, 0), Size = UDim2.new(1, -12, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = chip })
	e.chip, e.chipLabel, e.chipIconName, e.chipIcon = chip, label, nil, nil
end

local function setChip(e, text: string, iconName: string?)
	if e.chipIconName ~= iconName then
		if e.chipIcon then
			e.chipIcon:Destroy()
			e.chipIcon = nil
		end
		e.chipIconName = iconName
		if iconName then
			local ic = UI.icon(iconName, 20)
			ic.Position = UDim2.fromOffset(6, 5)
			ic.Parent = e.chip
			e.chipIcon = ic
		end
		e.chipText = nil
		e.alphaShown = nil
	end
	if e.chipText ~= text then
		e.chipText = text
		e.chipLabel.Text = text
		local pad = if iconName then 32 else 10
		e.chipLabel.Position = UDim2.fromOffset(pad, 0)
		e.chipW = pad + textWidth(text, 15) + 6
		e.chip.Size = UDim2.fromOffset(e.chipW, CONFIG.CHIP_H)
	end
end

local function setAlpha(e, a: number)
	if e.alphaShown and math.abs(e.alphaShown - a) < 0.02 then
		return
	end
	e.alphaShown = a
	local t = 1 - a
	e.chip.BackgroundTransparency = 0.2 + 0.8 * t
	-- each piece fades from its own authored transparency (remembered the first time it is seen)
	local base = e.fadeBase
	if not base then
		base = setmetatable({}, { __mode = "k" })
		e.fadeBase = base
	end
	local function fade(d: Instance, prop: string)
		local b0 = base[d]
		if b0 == nil then
			b0 = (d :: any)[prop]
			base[d] = b0
		end
		(d :: any)[prop] = b0 + (1 - b0) * t
	end
	for _, d in e.chip:GetDescendants() do
		if d:IsA("TextLabel") then
			fade(d, "TextTransparency")
		elseif d:IsA("ImageLabel") then
			fade(d, "ImageTransparency")
		elseif d:IsA("UIStroke") then
			fade(d, "Transparency")
		elseif d:IsA("Frame") then
			fade(d, "BackgroundTransparency")
		end
	end
end

local function keyHint(): string?
	if UI.isTouch() then
		return nil
	end
	local last = UserInputService:GetLastInputType()
	if last.Name:match("^Gamepad") then
		return "X"
	end
	return if UserInputService.KeyboardEnabled then "E" else nil
end

local function activate(e)
	if not e or not e.onActivate then
		return
	end
	local now = os.clock()
	if e.lastTap and now - e.lastTap < 0.4 then
		return
	end
	e.lastTap = now
	lastActivatedId = e.id
	task.spawn(function()
		local ok, err = pcall(e.onActivate)
		if not ok then
			warn("[HAC] prompt " .. e.id .. " onActivate: " .. tostring(err))
		end
	end)
end

local function getButton(e, action: string, iconName: string?): any
	local key = action .. "|" .. (iconName or "")
	local b = e.buttons[key]
	if b then
		return b
	end
	local Pack = UI.Pack
	local holder = UI.new("Frame", { Name = "Btn_" .. action, BackgroundTransparency = 1, Size = UDim2.fromOffset(CONFIG.BUTTON_W, CONFIG.BUTTON_H), Visible = false, Parent = e.holder })
	local rootBtn
	if Pack.Button then
		local gem = Pack.Button.new({
			text = action, variant = "sm", family = if action == "Hatch" then "green" elseif e.kind == "shop" then "pink" else "amber",
			width = CONFIG.BUTTON_W, shine = false, icon = iconName and UI.ICON[iconName] or nil, parent = holder,
			onClick = function()
				activate(e)
			end,
		})
		if iconName then
			UI.guardImage(gem.Face and gem.Face:FindFirstChild("Icon"), iconName)
		end
		rootBtn = gem.Root
	else
		rootBtn = UI.new("TextButton", { Text = action, Font = UI.FONT, TextSize = 18, TextColor3 = Color3.new(1, 1, 1), BackgroundColor3 = UI.familyColor("green"), Size = UDim2.fromOffset(CONFIG.BUTTON_W, CONFIG.BUTTON_H), Parent = holder })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 14), Parent = rootBtn })
		rootBtn.MouseButton1Click:Connect(function()
			activate(e)
		end)
	end
	rootBtn.Name = "Action"
	local hint = UI.label("", 13, { Name = "KeyHint", AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(4, 4), Size = UDim2.fromOffset(22, 22), BackgroundTransparency = 0.1, BackgroundColor3 = UI.LINE, ZIndex = 20, Visible = false, Parent = holder })
	UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = hint })
	b = { holder = holder, root = rootBtn, hint = hint }
	e.buttons[key] = b
	return b
end

local function hideEntry(e)
	if e.holder.Visible then
		e.holder.Visible = false
	end
	e.shown = false
	e.alpha = 0
end

-- evaluation (10 Hz) -------------------------------------------------------------------------------------------------
local function anchorPoint(e): Vector3?
	local a = e.anchor
	if typeof(a) == "Instance" then
		if a.Parent and a:IsA("BasePart") then
			return a.Position + Vector3.new(0, a.Size.Y / 2 + 0.5, 0)
		end
		return nil
	elseif type(a) == "function" then
		local ok, v = pcall(a)
		if not ok then
			return nil
		end
		if typeof(v) == "CFrame" then
			return v.Position
		elseif typeof(v) == "Vector3" then
			return v
		end
	end
	return nil
end

local function ownerOk(e): boolean
	local o = e.owner
	if type(o) == "function" then
		local ok, v = pcall(o)
		o = if ok then v else nil
	end
	if o == nil then
		return true
	end
	return o == player.UserId
end

local function evaluate()
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	local blocked = next(suppressed) ~= nil
	local cands = {}
	for _, id in order do
		local e = entries[id]
		e.dist, e.state, e.pos = nil, nil, nil
		if not blocked and hrp then
			local pos = anchorPoint(e)
			if pos then
				local ok, st = pcall(e.getState)
				if ok and type(st) == "table" then
					local range = e.range or CONFIG.PROMPT_RANGE
					local d = (pos - (hrp :: BasePart).Position).Magnitude
					-- a custom range shifts both edges (fade keeps its 4 studs)
					e.dist = d + (CONFIG.PROMPT_RANGE - range)
					e.rawDist = d
					e.pos = pos
					e.state = st
					e.canAct = st.action ~= nil and st.enabled ~= false and ownerOk(e)
					if e.canAct and e.dist <= CONFIG.PROMPT_RANGE then
						table.insert(cands, { id = id, dist = e.dist, priority = st.priority })
					end
				elseif not ok and not e.warned then
					e.warned = true -- once per prompt (this runs 10 times a second)
					warn("[HAC] prompt " .. id .. " getState: " .. tostring(st))
				end
			end
		end
	end
	focusId = Prompts.pickFocus(cands, focusId)
	local hs = UI.scale()
	for _, id in order do
		local e = entries[id]
		local st = e.state
		local dec = if st then Prompts.decide(e.dist, id == focusId, hs) else { visible = false, interactive = false, alpha = 0 }
		-- a non-focused prompt shows its status (or nothing): never a second button
		if dec.visible and not dec.interactive then
			local text = st.status
			if st.timer then
				-- M12 B36 (owner change 5): a warming nest reads "Opens in: 0:27", never its stage name ("Snug", "Peek");
				-- at ready World hands over to the Hatch action (no timer), so "Opens in: 0:00" is never shown
				if e.kind == "cradle" then
					text = "Opens in:"
				end
				text = (if text and text ~= "" then text .. " " else "") .. UI.mmss(st.timer)
			end
			if not text or text == "" then
				dec = { visible = false, interactive = false, alpha = 0 }
			else
				setChip(e, text, st.icon or (if st.timer then "clock" else nil))
			end
		end
		e.decision = dec
	end
end

-- layout (every frame, shown prompts only) ---------------------------------------------------------------------------
local function guiVisible(o: GuiObject): boolean
	if not (o.Parent and o.Visible and o.AbsoluteSize.X > 0) then
		return false
	end
	local p = o.Parent
	while p and not p:IsA("LayerCollector") do
		if p:IsA("GuiObject") and not p.Visible then
			return false
		end
		p = p.Parent
	end
	return p ~= nil and (not p:IsA("ScreenGui") or (p :: ScreenGui).Enabled)
end

local function rectsNow(rootAbs: Vector2, size: Vector2): ({ any }, any)
	-- safe area: the HUD root (Core-UI safe insets); else the whole screen
	local safe = { x = 0, y = 0, w = size.X, h = size.Y }
	local hud = UI.guis.Hud
	if hud and hud.Root.AbsoluteSize.X > 0 then
		local p = hud.Root.AbsolutePosition - rootAbs
		safe = { x = p.X, y = p.Y, w = hud.Root.AbsoluteSize.X, h = hud.Root.AbsoluteSize.Y }
	end
	local avoid = {}
	if avoidProvider then
		local ok, list = pcall(avoidProvider)
		if ok and type(list) == "table" then
			for _, o in list do
				if typeof(o) == "Instance" and o:IsA("GuiObject") and guiVisible(o) then
					local p = o.AbsolutePosition - rootAbs
					table.insert(avoid, { x = p.X - 6, y = p.Y - 6, w = o.AbsoluteSize.X + 12, h = o.AbsoluteSize.Y + 12 })
				end
			end
		end
	end
	if UI.isTouch() then
		-- default touch controls: thumbstick bottom-left, jump bottom-right (UI_PLAN thumb zones)
		local sc = UI.scale()
		if size.X > size.Y then
			table.insert(avoid, { x = safe.x, y = safe.y + safe.h - 150 * sc, w = 190 * sc, h = 150 * sc })
			table.insert(avoid, { x = safe.x + safe.w - 170 * sc, y = safe.y + safe.h - 150 * sc, w = 170 * sc, h = 150 * sc })
		else
			table.insert(avoid, { x = safe.x, y = safe.y + safe.h - 150 * sc, w = safe.w, h = 150 * sc })
		end
	end
	lastSafe = safe
	return avoid, safe
end

-- rects of the yield targets (in this layer's coordinates); measured even while hidden (AbsoluteSize stays valid)
local function yieldRects(rootAbs: Vector2): { any }
	local out = {}
	if yieldProvider then
		local ok, list = pcall(yieldProvider)
		if ok and type(list) == "table" then
			for _, o in list do
				if typeof(o) == "Instance" and o:IsA("GuiObject") and o.Parent and o.AbsoluteSize.X > 0 then
					local p = o.AbsolutePosition - rootAbs
					table.insert(out, { x = p.X - 4, y = p.Y - 4, w = o.AbsoluteSize.X + 8, h = o.AbsoluteSize.Y + 8 })
				end
			end
		end
	end
	return out
end

local function layoutStep(dt: number)
	local cam = Workspace.CurrentCamera
	local r = root
	if not (cam and r) then
		return
	end
	local rootAbs, size = r.AbsolutePosition, r.AbsoluteSize
	local avoid, safe = nil, nil
	local placed = {}
	local list = {}
	for _, id in order do
		local e = entries[id]
		local dec = e.decision
		if dec and dec.visible and e.pos then
			table.insert(list, e)
		else
			hideEntry(e)
		end
	end
	-- the button first, then chips nearest first
	table.sort(list, function(a, b)
		if a.decision.interactive ~= b.decision.interactive then
			return a.decision.interactive
		end
		return (a.dist or 0) < (b.dist or 0)
	end)
	local reduced = UI.Motion.reduced
	local soft = yieldRects(rootAbs)
	local covering = false
	for _, e in list do
		local dec = e.decision
		local v = cam:WorldToViewportPoint(e.pos)
		-- fix pass B (QA-B bug 9): a focused action button with a side anchor sits beside its own object (left edge just
		-- right of it, centred on it), not above it over the next cradle
		local side = nil
		if dec.interactive and type(e.sideAnchor) == "function" then
			local okS, sp = pcall(e.sideAnchor)
			if okS and typeof(sp) == "Vector3" then
				local sv = cam:WorldToViewportPoint(sp)
				if sv.Z > 0 then
					side = sv
				end
			end
		end
		local ok = v.Z > 0 and v.X >= 0 and v.X <= size.X and v.Y >= 0 and v.Y <= size.Y
		if side then
			ok = side.X >= 0 and side.X <= size.X and side.Y >= 0 and side.Y <= size.Y
		end
		local px, py = nil, nil
		local w, h
		if ok then
			if not avoid then
				avoid, safe = rectsNow(rootAbs, size)
			end
			if dec.interactive then
				w, h = dec.w, dec.h
			else
				w, h = (e.chipW or 80) * dec.k, dec.h
			end
			local want = if side then { x = side.X + CONFIG.GAP, y = side.Y - h / 2, w = w, h = h } else { x = v.X - w / 2, y = v.Y - CONFIG.GAP - h, w = w, h = h }
			local all = table.clone(avoid)
			if not dec.interactive then
				for _, p in placed do
					table.insert(all, p)
				end
				for _, r in soft do
					table.insert(all, r) -- chips keep clear of the coach line
				end
			end
			px, py = Prompts.place(want, all, safe, CONFIG.MAX_SHIFT * UI.scale())
		end
		if not px then
			hideEntry(e)
		else
			table.insert(placed, { x = px - 6, y = py - 6, w = w + 12, h = h + 12 })
			local holder = e.holder
			e.scale.Scale = dec.k
			local designW = if dec.interactive then CONFIG.BUTTON_W else (e.chipW or 80)
			local designH = if dec.interactive then CONFIG.BUTTON_H else CONFIG.CHIP_H
			holder.Size = UDim2.fromOffset(designW, designH)
			holder.Position = UDim2.fromOffset(math.floor(px + 0.5), math.floor(py + 0.5))
			-- what shows inside: the focused button, or the chip
			local st = e.state
			local btnKey = nil
			if dec.interactive then
				local b = getButton(e, st.action, st.icon)
				btnKey = b
				local tag = st.target or (if e.kind ~= "cradle" then e.kind else nil)
				if tag and b.root:GetAttribute("TutorialTarget") ~= tag then
					UI.tagTarget(b.root, tag)
				end
				local hint = keyHint()
				b.hint.Visible = hint ~= nil
				if hint and b.hint.Text ~= hint then
					b.hint.Text = hint
				end
			end
			for _, b in e.buttons do
				local on = b == btnKey
				if b.holder.Visible ~= on then
					b.holder.Visible = on
				end
			end
			if e.chip.Visible == dec.interactive then
				e.chip.Visible = not dec.interactive
			end
			-- fade (chips only; the button shows at full strength inside the range)
			local target = if dec.interactive then 1 else dec.alpha
			if reduced or dec.interactive then
				e.alpha = target
			else
				if not e.shown then
					e.alpha = 0 -- a chip fades in (0.15 s) instead of popping
				end
				local step = dt / CONFIG.FADE_SECONDS
				e.alpha = if e.alpha < target then math.min(target, e.alpha + step) else math.max(target, e.alpha - step)
			end
			if not dec.interactive then
				setAlpha(e, e.alpha)
			end
			e.drawn = { x = px, y = py, w = w, h = h }
			if dec.interactive then
				for _, r in soft do
					if overlaps(e.drawn, r) then
						covering = true
					end
				end
			end
			if not holder.Visible then
				holder.Visible = true
			end
			e.shown = true
		end
	end
	if covering ~= yielding then
		yielding = covering
		if yieldCallback then
			task.spawn(yieldCallback, covering)
		end
	end
end

local function step(dt: number)
	evalAcc += dt
	if evalAcc >= CONFIG.EVAL_SECONDS then
		evalAcc = 0
		evaluate()
	end
	layoutStep(dt)
	if not anyBuilt() and conn then
		conn:Disconnect()
		conn = nil
	end
end

local inputBound = false
local function bindInput()
	if inputBound then
		return
	end
	inputBound = true
	UserInputService.InputBegan:Connect(function(input, processed)
		if processed or next(suppressed) ~= nil then
			return
		end
		if input.KeyCode == Enum.KeyCode.E or input.KeyCode == Enum.KeyCode.ButtonX then
			local e = focusId and entries[focusId]
			-- fix pass B (QA-B bug 9): the focused prompt (nearest in reach, Ready first) acts on E even when its button is
			-- off camera or found no clear spot (it is in reach; the key hint just could not be drawn)
			if e and e.decision and e.decision.interactive and e.canAct then
				activate(e)
			end
		end
	end)
end

-- public ---------------------------------------------------------------------------------------------------------------
function Prompts.register(id: string, opts: any)
	assert(type(id) == "string" and id ~= "", "Prompts.register: id must be a non-empty string")
	assert(type(opts) == "table" and type(opts.getState) == "function", "Prompts.register: opts.getState required")
	Prompts.unregister(id)
	local r = layer()
	local holder = UI.new("Frame", { Name = "Prompt_" .. id, BackgroundTransparency = 1, Size = UDim2.fromOffset(CONFIG.BUTTON_W, CONFIG.BUTTON_H), Visible = false, Parent = r })
	local sc = UI.new("UIScale", { Name = "PromptScale", Scale = 1, Parent = holder })
	local e = {
		id = id, kind = opts.kind or "other", anchor = opts.anchor, range = opts.range, owner = opts.owner,
		sideAnchor = opts.sideAnchor, -- fix pass B: () -> Vector3?: the action button sits to the right of this point
		getState = opts.getState, onActivate = opts.onActivate, holder = holder, scale = sc, buttons = {}, alpha = 0, shown = false,
	}
	buildChip(e)
	entries[id] = e
	table.insert(order, id)
	evalAcc = math.huge
	bindInput()
	if not conn then
		conn = RunService.RenderStepped:Connect(step)
	end
end

function Prompts.unregister(id: string)
	local e = entries[id]
	if not e then
		return
	end
	entries[id] = nil
	local i = table.find(order, id)
	if i then
		table.remove(order, i)
	end
	if focusId == id then
		focusId = nil
	end
	e.holder:Destroy()
end

-- the full-screen prompts layer (viewport coordinates), for other world-anchored HUD hints (the tutorial shop arrow)
function Prompts.screenRoot(): Frame
	return layer()
end

function Prompts.isRegistered(id: string): boolean
	return entries[id] ~= nil
end

function Prompts.setSuppressed(reason: string, on: boolean)
	local was = suppressed[reason] == true
	suppressed[reason] = if on then true else nil
	if was ~= (on == true) then
		evalAcc = math.huge -- re-evaluate on the next frame (hide at once)
		if on then
			for _, e in entries do
				hideEntry(e)
				e.decision = nil
			end
		end
	end
end

function Prompts.isSuppressed(reason: string?): boolean
	if reason then
		return suppressed[reason] == true
	end
	return next(suppressed) ~= nil
end

function Prompts.setAvoidProvider(fn: (() -> { GuiObject })?)
	avoidProvider = fn
end

-- live distance from the character to that prompt's anchor (works while prompts are suppressed, e.g. a dialog is open)
-- targets the action button may cover (they are told to hide through cb(true) and to come back through cb(false))
function Prompts.setYieldTargets(provider: (() -> { GuiObject })?, cb: ((boolean) -> ())?)
	yieldProvider, yieldCallback = provider, cb
	if not provider and yielding then
		yielding = false
		if cb then
			task.spawn(cb, false)
		end
	end
end

function Prompts.isYielding(): boolean
	return yielding
end

function Prompts.distance(id: string): number?
	local e = entries[id]
	local char = player.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	local pos = e and anchorPoint(e)
	if not (pos and hrp and hrp:IsA("BasePart")) then
		return nil
	end
	return (pos - hrp.Position).Magnitude
end

-- world point of the first registered prompt of a kind (e.g. "shop" for the tutorial arrow)
function Prompts.anchorOf(kind: string): Vector3?
	for _, id in order do
		local e = entries[id]
		if e.kind == kind then
			return anchorPoint(e)
		end
	end
	return nil
end

-- M14 P5 CM1 r3 (QA Q6 MAJOR 3): the world point of the prompt with this ID (nil while it is not registered). The
-- guide arrow needs the Standard seller's prompt "shop" itself: by kind, the first "shop" prompt is whichever stand
-- streamed in first (the Garden Stall's "shop_garden" in practice).
function Prompts.anchorById(id: string): Vector3?
	local e = entries[id]
	return if e then anchorPoint(e) else nil
end

function Prompts.lastActivated(): (string?, string?)
	local e = lastActivatedId and entries[lastActivatedId]
	return lastActivatedId, e and e.kind or nil
end

function Prompts.focused(): string?
	return focusId
end

function Prompts.debugInfo(): any
	local out = { focus = focusId or false, suppressed = {}, entries = {}, scale = UI.scale(), safe = lastSafe or false, config = table.clone(CONFIG), coachYield = yielding }
	for r in suppressed do
		table.insert(out.suppressed, r)
	end
	for _, id in order do
		local e = entries[id]
		local d = e.decision
		local st = e.state
		local btn = nil
		for _, b in e.buttons do
			if b.holder.Visible and e.holder.Visible then
				btn = { w = b.root.AbsoluteSize.X, h = b.root.AbsoluteSize.Y }
			end
		end
		table.insert(out.entries, {
			id = id, kind = e.kind, dist = e.rawDist or false, shown = e.shown, interactive = d and d.interactive or false,
			alpha = e.alpha, k = d and d.k or false, status = st and st.status or false, action = st and st.action or false,
			chip = e.chipText or false, -- M12 B36: the words the status chip shows ("Opens in: 0:27")
			canAct = e.canAct == true, drawn = e.drawn or false, button = btn or false, range = e.range or CONFIG.PROMPT_RANGE,
		})
	end
	-- Comfort H1: the hatch-flow readout (World.promptInfo + the HUD's Plot badge / coach line), set by Hud
	if type(Prompts.extraInfo) == "function" then
		local ok, v = pcall(Prompts.extraInfo)
		out.hatchFlow = if ok then v else tostring(v)
	end
	return out
end

return Prompts
