--!nonstrict
-- M13P3 B71 / M14 M1 (contract M14_PART2 4.2; docs/m14/M1_rebirth_menu.md): the Rebirth menu (internal name: Charter;
-- the file, the Charter action, state.charter and the reply codes keep it). It shows exactly state.charter (the server's
-- plan, Rules.charterPlan) and state.rebirths through CharterText; the ladder reads the shared tables the plan reads
-- (Tuning.REBIRTH_FEES, Tuning.SHOP[row].rebirths, Walls.TIERS). The only client sum is "still needed" = fee - coins.
-- Confirm = hold the green button for HOLD_SECONDS (release early = nothing sent). The request carries the number shown
-- WHEN THE HOLD BEGAN, so a plan that moved on meanwhile is refused charter_stale by the server (nothing charged);
-- one nonce per hold (State.request, key "charter": a second confirm while one is out is not sent).
-- Opened from the HUD's Rebirth button (Hud), the Egg Shop's Rebirth strip and a locked row whose Rebirth is next
-- (ShopPanel). Also owns the once-per-session "Rebirth N is ready" toast. Host = the HUD host ShopPanel gets.
-- Layout: portrait one column; landscape three columns (progress | unlocks | ladder). The info sits in a scrolling
-- frame (it never has to scroll at 390 x 844 / 844 x 390: a safety net only); the button and its words sit fixed below.
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))
local CharterText = require(Client:WaitForChild("CharterText"))

local CharterPanel = {}
CharterPanel.HOLD_SECONDS = 1
local HOLD_WORDS = CharterText.HOLD
local FOOTER = CharterText.FOOTER
local WARN_COL = Color3.fromRGB(255, 220, 140)
local GOLD_COL = Color3.fromRGB(255, 236, 160)
local TEXT_MIN = 14 -- the smallest words on this menu (the HUD's other panels use 13-14 on a phone)
-- stand-in swatch colours for the wall tiers (body, trim) when a tier's wall pieces are not in Assets
-- M14P2 W2: from the M14 kit palettes (art/export/walls_m14_tN/hac_walls_m14_tNe_palette.png, read at each colour's
-- column): Cottage Stone t1_stone_a C9A57B + t1_cap 93775A; Town Brick t2_brick A9533C + t2_stone D6C9B0 (base and
-- coping); Royal Marble t3_marble EBCFA2 + t3_slate 2F3D5C (base course and cornice)
local WALL_SWATCH = {
	cottage_stone = { Color3.fromRGB(201, 165, 123), Color3.fromRGB(147, 119, 90) },
	town_brick = { Color3.fromRGB(169, 83, 60), Color3.fromRGB(214, 201, 176) },
	royal_marble = { Color3.fromRGB(235, 207, 162), Color3.fromRGB(47, 61, 92) },
}

local host: any = nil
local kit: any = nil
local hold: any = nil -- {t0, charter, conn} while the button is held
local pending = false
local footerMsg: any = nil
local toasted: { [number]: boolean } = {}
CharterPanel.lastReply = nil
CharterPanel.sent = 0
CharterPanel.cancels = 0
CharterPanel.changed = Instance.new("BindableEvent") -- fired on every state push (the HUD button's badge follows it)

function CharterPanel.setHost(h: any)
	host = h
end

local function plan(): any
	local s = State.state
	return type(s) == "table" and s.charter or nil
end

local function rebirths(): number
	local s = State.state
	return type(s) == "table" and tonumber(s.rebirths) or 0
end

local function fmt(n: number, up: boolean?): string
	return UI.shortNumber(n, up)
end

function CharterPanel.isOpen(): boolean
	return kit ~= nil and host ~= nil and host.isOpen(kit)
end

-- the HUD button: (visible, ready)
function CharterPanel.buttonState(): (boolean, boolean)
	return CharterText.button(plan(), rebirths())
end

-- pictures ------------------------------------------------------------------------------------------------------------
local previewMod: any = nil
local function preview(): any
	if previewMod == nil then
		local m = Client:FindFirstChild("Preview")
		local ok, mod = pcall(function()
			return require(m :: any)
		end)
		previewMod = if ok and type(mod) == "table" then mod else false
	end
	return previewMod or nil
end

-- the egg a row sells: the shop's own egg picture (Preview.egg), else the drawn egg
local function eggPicture(key: string, size: number): GuiObject
	local mod = preview()
	local et = CharterText.eggType(key)
	if mod and et and type(mod.egg) == "function" then
		local ok, g = pcall(mod.egg, et, size)
		if ok and typeof(g) == "Instance" and g:IsA("GuiObject") then
			g.Name = "Egg_" .. key
			g.Size = UDim2.fromOffset(size, size)
			return g
		end
	end
	local g = UI.shape("egg", size, Color3.fromRGB(255, 241, 214))
	g.Name = "Egg_" .. key
	return g
end

-- the wall tier: a picture of its tall bay (Assets.Walls.<set>.bay_high) over a two-colour swatch drawn in code (the
-- swatch alone when the pieces are missing): a small crenellated wall in the tier's body + trim colours
local function wallPicture(set: string?, size: number): GuiObject
	local cols = WALL_SWATCH[set or ""] or { Color3.fromRGB(170, 170, 178), Color3.fromRGB(90, 96, 110) }
	local holder = UI.new("Frame", { Name = "Wall_" .. tostring(set), BackgroundTransparency = 1, Size = UDim2.fromOffset(size, size) })
	local function block(x, y, w, h, c, z)
		local f = UI.new("Frame", { BackgroundColor3 = c, BorderSizePixel = 0, Position = UDim2.fromScale(x, y), Size = UDim2.fromScale(w, h), ZIndex = z or 1, Parent = holder })
		UI.new("UIStroke", { Thickness = 1.5, Color = UI.LINE, Parent = f })
		return f
	end
	block(0.06, 0.42, 0.88, 0.5, cols[1])
	block(0.06, 0.36, 0.88, 0.1, cols[2], 2)
	for _, x in { 0.06, 0.4, 0.74 } do
		block(x, 0.18, 0.2, 0.2, cols[1])
	end
	local assets = ReplicatedStorage:FindFirstChild("HAC")
	assets = assets and assets:FindFirstChild("Assets")
	local folder = assets and assets:FindFirstChild("Walls")
	folder = folder and set and folder:FindFirstChild(set)
	local piece = folder and (folder:FindFirstChild("bay_high") or folder:FindFirstChild("gate_post"))
	local mod = preview()
	if piece and mod and type(mod.model) == "function" then
		-- M14P2 W2: a wall piece has no CollisionBox and only FileMesh parts besides its invisible Root, so Preview.model
		-- finds no bounds and returns the tile unless it is told the piece's box (ImportWalls: ArtSize = the art's size,
		-- NominalSize = the layout box; the pivot is the bottom centre of the inner face). No sway: a still wall reads best.
		local box = piece:GetAttribute("ArtSize") or piece:GetAttribute("NominalSize")
		local ok, g = pcall(mod.model, piece, size, { glyph = "tower", turn = false,
			boundsSize = if typeof(box) == "Vector3" then box else Vector3.new(8, 5, 1) })
		if ok and typeof(g) == "Instance" and g:IsA("GuiObject") then
			if g:GetAttribute("PreviewKind") == "tile" then
				g:Destroy() -- the model could not be drawn: keep the swatch
			else
				g.Name = "Picture"
				g.Size = UDim2.fromScale(1, 1)
				UI.raiseZ(g, 3)
				g.Parent = holder
				for _, c in holder:GetChildren() do
					if c:IsA("Frame") and c ~= g then -- M14P2 W2: the picture is a Frame too; it hid itself before
						c.Visible = false -- the real piece replaces the swatch
					end
				end
			end
		end
	end
	return holder
end

-- small builders -------------------------------------------------------------------------------------------------------
local function label(parent: Instance, order: number, text: string, size: number, name: string, color: Color3?): TextLabel
	return UI.label(text, size, { Name = name, LayoutOrder = order, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y,
		TextWrapped = true, TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = color or Color3.new(1, 1, 1), Parent = parent })
end

local function column(parent: Instance, name: string, w: number, order: number?): Frame
	local f = UI.new("Frame", { Name = name, BackgroundTransparency = 1, Size = UDim2.fromOffset(w, 0), AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = order or 0, Parent = parent })
	UI.new("UIListLayout", { Padding = UDim.new(0, 6), SortOrder = Enum.SortOrder.LayoutOrder, Parent = f })
	return f
end

-- one caption + coin + number box (fee / you have)
local function stat(parent: Instance, order: number, w: number, caption: string): any
	local f = UI.new("Frame", { Name = "Stat" .. order, BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.35, Size = UDim2.fromOffset(w, 54), LayoutOrder = order, Parent = parent })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 10), Parent = f })
	UI.label(caption, 15, { Name = "Caption", Position = UDim2.fromOffset(0, 2), Size = UDim2.new(1, 0, 0, 20), Parent = f })
	local coin = UI.coin(22)
	coin.Position = UDim2.fromOffset(8, 25)
	coin.Parent = f
	local num = UI.label("", 18, { Name = "Value", Position = UDim2.fromOffset(34, 23), Size = UDim2.new(1, -38, 0, 26), TextXAlignment = Enum.TextXAlignment.Left,
		TextScaled = true, Parent = f })
	UI.new("UITextSizeConstraint", { MaxTextSize = 18, MinTextSize = TEXT_MIN, Parent = num })
	return { frame = f, num = num }
end

-- fee + wallet + progress bar ("Still needed: 410K coins" / "Ready! 136 coins left after")
local function progressBlock(parent: Instance, order: number, w: number)
	local stats = UI.new("Frame", { Name = "Stats", BackgroundTransparency = 1, Size = UDim2.fromOffset(w, 54), LayoutOrder = order, Parent = parent })
	UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, Padding = UDim.new(0, 8), Parent = stats })
	local sw = math.floor((w - 8) / 2)
	kit.fee, kit.have = stat(stats, 1, sw, "Fee"), stat(stats, 2, sw, "You have")
	local track = UI.new("Frame", { Name = "Progress", BackgroundColor3 = Color3.fromRGB(88, 104, 132), BorderSizePixel = 0, Size = UDim2.fromOffset(w, 28),
		LayoutOrder = order + 1, Parent = parent })
	UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = track })
	UI.new("UIStroke", { Thickness = 2, Color = UI.LINE, Parent = track })
	kit.bar = UI.new("Frame", { Name = "Fill", BackgroundColor3 = UI.familyColor("amber"), BorderSizePixel = 0, Size = UDim2.fromScale(0, 1), Parent = track })
	UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = kit.bar })
	kit.progress = UI.label("", 15, { Name = "ProgressWords", Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = track })
end

-- "You unlock": the egg pair (+ Void) by name with their egg pictures, and the wall tier by name with its picture
local function unlockBlock(parent: Instance, order: number, w: number, v: any, cols: number)
	label(parent, order, "You unlock", 17, "UnlockHead", GOLD_COL)
	local grid = UI.new("Frame", { Name = "Unlocks", BackgroundTransparency = 1, Size = UDim2.fromOffset(w, 0), AutomaticSize = Enum.AutomaticSize.Y,
		LayoutOrder = order + 1, Parent = parent })
	local cw = math.floor((w - 6 * (cols - 1)) / cols)
	UI.new("UIGridLayout", { CellSize = UDim2.fromOffset(cw, if cols == 1 then 36 else 44), CellPadding = UDim2.fromOffset(6, 4), SortOrder = Enum.SortOrder.LayoutOrder, Parent = grid })
	local function tile(i: number, pic: GuiObject, words: string, name: string)
		local t = UI.new("Frame", { Name = name, BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.45, LayoutOrder = i, Parent = grid })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 8), Parent = t })
		pic.Size = UDim2.fromOffset(if cols == 1 then 32 else 38, if cols == 1 then 32 else 38)
		pic.Position = UDim2.fromOffset(3, if cols == 1 then 2 else 3)
		pic.Parent = t
		UI.label(words, 15, { Name = "Words", Position = UDim2.fromOffset(44, 0), Size = UDim2.new(1, -46, 1, 0), TextWrapped = true,
			TextXAlignment = Enum.TextXAlignment.Left, Parent = t })
	end
	kit.unlockWords = {}
	for i, key in v.rows do
		local words = CharterText.eggName(key)
		tile(i, eggPicture(key, 38), words, "Egg_" .. key)
		table.insert(kit.unlockWords, words)
	end
	if v.wallName then
		local words = v.wallName .. " wall"
		tile(#v.rows + 1, wallPicture(v.wallSet, 38), words, "WallTile")
		table.insert(kit.unlockWords, words)
	end
end

-- M14 Part 3 C2 (contract 4.1.3): the gems this Rebirth pays, beside the level line ("You earn 60 gems" with the gem):
-- landscape in the header before "Rebirth level 0 of 3", portrait at the right end of the level line; nothing when the
-- plan pays none (rewardGems 0 or missing). (As a sixth unlock tile, then as a line under "Coins: ...", it fell below
-- the info area's fold in both shapes: seen in the stills / scrollNeeded 7 and 15 px.)
local function gemsBadge(parent: Instance, v: any, size: number, short: boolean?): Frame?
	kit.gemsLine = nil
	if not v.gemsText then
		return nil
	end
	local text = if short then "+" .. v.gems .. " gems" else v.gemsText -- portrait: the level line leaves ~120 px
	local tw = UI.textWidth(text, size)
	-- portrait: no taller than the level line itself (a taller badge was cut by the scrolling info area's top edge)
	local h, isz = if short then 24 else 34, if short then 20 else 24
	local f = UI.new("Frame", { Name = "GemsLine", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.45, Size = UDim2.fromOffset(tw + 26 + isz, h), Parent = parent })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 8), Parent = f })
	local ic = UI.icon("gem", isz)
	ic.Position = UDim2.fromOffset(8, math.floor((h - isz) / 2))
	ic.Parent = f
	kit.gemsLine = UI.label(text, size, { Name = "Gems", Position = UDim2.fromOffset(isz + 14, 0), Size = UDim2.new(1, -(isz + 16), 1, 0),
		TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = GOLD_COL, Parent = f })
	return f
end

-- the three-step ladder: each step's fee, egg pictures and wall; the current step marked "Next", finished ones ticked
local function ladderBlock(parent: Instance, order: number, w: number, done: number, nxt: any)
	label(parent, order, "Your path", 17, "LadderHead", GOLD_COL)
	kit.ladder = {}
	for i, step in CharterText.ladder(done, nxt, fmt) do
		local row = UI.new("Frame", { Name = "Step" .. i, BackgroundColor3 = UI.LINE, BackgroundTransparency = if step.status == "next" then 0.15 else 0.5,
			Size = UDim2.fromOffset(w, 50), LayoutOrder = order + i, Parent = parent })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 10), Parent = row })
		if step.status == "next" then
			UI.new("UIStroke", { Name = "Current", Thickness = 3, Color = UI.familyColor("amber"), ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = row })
		end
		local dim = step.status == "later"
		local col = if dim then Color3.fromRGB(205, 210, 222) else Color3.new(1, 1, 1)
		local title = UI.label(step.title, 16, { Name = "StepTitle", Position = UDim2.fromOffset(8, 2), Size = UDim2.fromOffset(84, 22),
			TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = col, Parent = row })
		local fee = UI.label(step.feeText, 15, { Name = "Fee", Position = UDim2.fromOffset(92, 2), Size = UDim2.new(1, -(92 + 72), 0, 22),
			TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = col, Parent = row })
		-- status: a word always (never colour alone); a tick beside "Done"
		local status = UI.label(CharterText.STATUS[step.status], 15, { Name = "Status", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -8, 0, 2),
			Size = UDim2.fromOffset(44, 22), TextXAlignment = Enum.TextXAlignment.Right,
			TextColor3 = if step.status == "next" then GOLD_COL elseif step.status == "done" then Color3.fromRGB(170, 240, 160) else col, Parent = row })
		if step.status == "done" then
			local tick = UI.shape("check", 18, Color3.fromRGB(120, 220, 110))
			tick.Name = "Tick"
			tick.AnchorPoint = Vector2.new(1, 0)
			tick.Position = UDim2.new(1, -8 - UI.textWidth("Done", 15) - 2, 0, 4)
			tick.Parent = row
		end
		-- line 2: the eggs it opens (pictures) + its wall (picture + name)
		local x = 8
		for _, key in step.rows do
			local g = eggPicture(key, 24)
			g.Position = UDim2.fromOffset(x, 25)
			g.Parent = row
			x += 26
		end
		local wp = wallPicture(step.wallSet, 24)
		wp.Position = UDim2.fromOffset(x + 6, 25)
		wp.Parent = row
		UI.label(step.wallName, 14, { Name = "Wall", Position = UDim2.fromOffset(x + 34, 26), Size = UDim2.new(1, -(x + 40), 0, 22),
			TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = col, TextTruncate = Enum.TextTruncate.None, Parent = row })
		kit.ladder[i] = { status = step.status, title = title.Text, fee = fee.Text, eggs = #step.rows, wall = step.wallName }
	end
end

-- hold handling ------------------------------------------------------------------------------------------------------
local function stopHold(cancelled: boolean)
	if hold and hold.conn then
		hold.conn:Disconnect()
	end
	if hold and cancelled then
		CharterPanel.cancels += 1
	end
	hold = nil
	if kit and kit.fill then
		kit.fill.Size = UDim2.fromScale(0, 1)
		if kit.signOn.Label.Text ~= HOLD_WORDS then
			kit.signOn.Label.Text = HOLD_WORDS
		end
	end
end

local function say(text: string, seconds: number)
	footerMsg = { text = text, untilAt = os.clock() + seconds }
end

local function confirm(n: number)
	pending = true
	CharterPanel.refresh()
	CharterPanel.sent += 1
	-- M14 Part 3 C2: the gems the menu showed for this Rebirth (the "done" words never depend on the reply's gemsAdded)
	local p0 = plan()
	local shownGems = if type(p0) == "table" and p0.next == n then tonumber(p0.rewardGems) else nil
	local reply = State.request("Charter", { charter = n }, "charter")
	CharterPanel.lastReply = reply
	pending = false
	if reply.ok then
		local words = CharterText.signed(reply.result, n, fmt, shownGems)
		say(words, 8)
		if host then
			host.toast(words, 4, "reward")
			if host.sfx then
				host.sfx("wish_claim")
			end
		end
		-- lead (B71): close at once (the toast carries the words; the wall builds behind the menu otherwise)
		CharterPanel.close()
		return
	end
	local words = State.message(reply)
	if words then
		say(words, 8)
	end
	CharterPanel.refresh()
end

-- the button's own handlers (pointer / touch / gamepad A / Enter on the selected button; Studio hook "charter")
function CharterPanel.holdBegin()
	local p = plan()
	if hold or pending or not CharterPanel.isOpen() or type(p) ~= "table" or p.next == nil or p.canAfford ~= true or not kit.fill then
		return false
	end
	hold = { t0 = os.clock(), charter = p.next }
	kit.signOn.Label.Text = "Keep holding"
	hold.conn = RunService.Heartbeat:Connect(function()
		local h = hold
		if not h then
			return
		end
		local k = math.clamp((os.clock() - h.t0) / CharterPanel.HOLD_SECONDS, 0, 1)
		if UI.Motion.reduced then
			k = math.floor(k * 4) / 4 -- "Less motion": a plain fill in four steps, still the full hold
		end
		if kit.fill then
			kit.fill.Size = UDim2.fromScale(k, 1)
		end
		if os.clock() - h.t0 >= CharterPanel.HOLD_SECONDS then
			stopHold(false)
			task.spawn(confirm, h.charter)
		end
	end)
	return true
end

function CharterPanel.holdEnd()
	if hold then
		stopHold(true)
		say(FOOTER, 3)
		CharterPanel.refresh()
	end
end

function CharterPanel.tapOff() -- the greyed button's tap: says why, sends nothing
	local p = plan()
	if pending then
		say(if State.isChecking("charter") then State.CHECKING_WORDS else "One moment...", 3)
	elseif type(p) == "table" and p.next ~= nil and p.canAfford ~= true then
		say(State.coinNeedWords(p.fee - (tonumber(p.coins) or 0)), 4)
	end
	CharterPanel.refresh()
end

-- build -------------------------------------------------------------------------------------------------------------
-- (re)build when the step or the layout changes; a hold in progress carries over (it keeps the number shown when it
-- began). Returns true when a new kit was made (the caller shows it).
local function build(key: string, v: any): boolean
	local portrait = UI.isPortrait()
	if kit and kit.key == key and kit.portrait == portrait then
		return false
	end
	if kit then
		local old = kit.Root
		task.delay(0.5, function()
			old:Destroy() -- after Window.open has closed it
		end)
	end
	local w, h = if portrait then 366 else 800, if v.done and portrait then 440 elseif portrait then 724 elseif v.done then 350 else 380
	kit = host.makeKit("Charter", w, h)
	kit.key, kit.portrait = key, portrait
	kit.setOffset(host.modalOffset(h))
	local panel = host.panel(kit, v.title, "amber", w, h)
	local bodyW = (panel.BodyWidth or (w - 40))
	kit.bodyW = bodyW
	-- fixed action area at the bottom (button + words), the info above it
	local actionH = if v.done then 30 elseif portrait then 108 else 66
	local scroll = UI.new("ScrollingFrame", { Name = "Info", BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.new(1, 0, 1, -(actionH + 6)),
		CanvasSize = UDim2.new(), AutomaticCanvasSize = Enum.AutomaticSize.Y, ScrollingDirection = Enum.ScrollingDirection.Y, ScrollBarThickness = 6,
		ScrollBarImageTransparency = 0.3, Parent = panel.Body })
	kit.scroll = scroll
	local list = UI.new("Frame", { Name = "Cols", BackgroundTransparency = 1, Size = UDim2.new(1, -8, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, Parent = scroll })
	UI.new("UIListLayout", { FillDirection = if portrait then Enum.FillDirection.Vertical else Enum.FillDirection.Horizontal, Padding = UDim.new(0, if portrait then 8 else 14),
		SortOrder = Enum.SortOrder.LayoutOrder, Parent = list })
	local innerW = bodyW - 8
	local a, b, c
	if portrait then
		a = column(list, "Main", innerW, 1)
		b, c = a, a
	else
		local cw = math.floor((innerW - 28) / 3)
		a, b, c = column(list, "Progress", cw, 1), column(list, "Unlock", cw, 2), column(list, "Path", cw, 3)
	end
	local colW = if portrait then innerW else math.floor((innerW - 28) / 3)
	-- the level: in the header beside the title (landscape: every column needs its height), else the first body line
	if portrait then
		kit.level = label(a, 1, v.level, 19, "Level", GOLD_COL)
		-- M14 Part 3 C2: the Rebirth's gems at the right end of the level line
		local g = gemsBadge(kit.level, v, 15, true)
		if g then
			g.AnchorPoint = Vector2.new(1, 0.5)
			g.Position = UDim2.new(1, 0, 0.5, 0)
		end
	else
		gemsBadge(panel.Tools, v, 17) -- M14 Part 3 C2: before the level words (LayoutOrder 0)
		kit.level = UI.label(v.level, 19, { Name = "Level", LayoutOrder = 1, TextColor3 = GOLD_COL, Size = UDim2.fromOffset(UI.textWidth(v.level, 19) + 12, 40),
			Parent = panel.Tools })
	end
	if v.done then
		kit.done = label(a, 2, v.line, 19, "AllDone")
		kit.doneSub = label(a, 3, "Your city wall is at its top tier, and every egg is open.", 15, "AllDoneSub")
	else
		progressBlock(a, 2, colW)
		kit.keep = label(a, 10, "You keep: " .. v.keep, 15, "Keep")
		kit.pay = label(a, 11, "Coins: " .. v.pay, 15, "Pay")
		unlockBlock(b, 20, colW, v, if portrait then 2 else 1)
	end
	ladderBlock(c, 40, colW, v.done_n or 0, v.n)
	-- action area
	local action = UI.new("Frame", { Name = "Action", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1),
		Size = UDim2.new(1, 0, 0, actionH), Parent = panel.Body })
	kit.footer = UI.label(if v.done then "" else FOOTER, 15, { Name = "Footer", TextWrapped = true, Parent = action })
	if v.done then
		kit.footer.Size = UDim2.fromScale(1, 1)
		return true
	end
	local box = UI.new("Frame", { Name = "SignBox", BackgroundTransparency = 1, Size = UDim2.fromOffset(250, 66), Parent = action })
	if portrait then
		box.AnchorPoint = Vector2.new(0.5, 0)
		box.Position = UDim2.fromScale(0.5, 0)
		kit.footer.Position = UDim2.fromOffset(0, 68)
		kit.footer.Size = UDim2.new(1, 0, 0, 40)
	else
		kit.footer.Position = UDim2.fromOffset(266, 0)
		kit.footer.Size = UDim2.new(1, -266, 0, 56)
		kit.footer.TextXAlignment = Enum.TextXAlignment.Left
	end
	kit.signOn = UI.button({ text = HOLD_WORDS, family = "green", width = 250, shine = false, parent = box, name = "SignOn", target = "charter_sign",
		debounce = false, onClick = function() end })
	kit.signOff = UI.button({ text = HOLD_WORDS, family = "slate", width = 250, disabled = true, shine = false, parent = box, name = "SignOff" })
	local track = UI.new("Frame", { Name = "HoldTrack", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.3, Position = UDim2.fromOffset(10, 58), Size = UDim2.fromOffset(230, 8), Parent = box })
	UI.new("UICorner", { CornerRadius = UDim.new(1, 0), Parent = track })
	kit.fill = UI.new("Frame", { Name = "HoldFill", BackgroundColor3 = UI.familyColor("green"), BorderSizePixel = 0, Size = UDim2.fromScale(0, 1), Parent = track })
	UI.new("UICorner", { CornerRadius = UDim.new(1, 0), Parent = kit.fill })
	kit.catcher = UI.new("TextButton", { Name = "SignOffTap", Text = "", BackgroundTransparency = 1, AutoButtonColor = false, Size = UDim2.fromOffset(250, 56),
		ZIndex = 20, Visible = false, Parent = box })
	kit.catcher.MouseButton1Click:Connect(CharterPanel.tapOff)
	kit.signOn.Root.InputBegan:Connect(function(input: InputObject)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			CharterPanel.holdBegin()
		end
	end)
	return true
end

local function show(animate: boolean)
	host.openModal(kit, { scrim = true, closeOnScrim = true, animate = animate and not UI.Motion.reduced })
end

local function viewNow(): any
	return CharterText.view(plan(), fmt, rebirths())
end

local function keyOf(v: any): string
	return if v.done then "done" else "r" .. v.n .. "_" .. tostring(v.done_n) .. "_g" .. tostring(v.gems) -- M14 P3 C2: + the gems tile
end

function CharterPanel.refresh()
	if not CharterPanel.isOpen() then
		return
	end
	local v = viewNow()
	if build(keyOf(v), v) then
		show(false) -- a new step (done, stale) or the phone turned: the new kit in place, no open animation
	end
	if hold and kit.fill then
		kit.signOn.Label.Text = "Keep holding"
	end
	if not v.done then
		kit.fee.num.Text, kit.have.num.Text = v.fee, v.have
		kit.have.num.TextColor3 = if v.canSign then Color3.new(1, 1, 1) else WARN_COL
		kit.bar.Size = UDim2.fromScale(v.frac, 1)
		kit.bar.BackgroundColor3 = UI.familyColor(if v.canSign then "green" else "amber")
		kit.progress.Text = v.progress
		local can = v.canSign and not pending
		kit.signOn.Root.Visible = can
		kit.signOff.Root.Visible = not can
		kit.catcher.Visible = not can
		kit.signOff.Label.Text = if pending then "One moment" else HOLD_WORDS
		if not can and hold then
			stopHold(true)
		end
	end
	local msg = footerMsg and os.clock() <= footerMsg.untilAt
	kit.footer.Text = if msg then footerMsg.text else (if v.done then "" else FOOTER)
	kit.footer.TextColor3 = if msg then WARN_COL else Color3.new(1, 1, 1)
end

function CharterPanel.open()
	if not host then
		return
	end
	local v = viewNow()
	build(keyOf(v), v)
	footerMsg = nil
	show(true)
	CharterPanel.refresh()
end

function CharterPanel.close()
	stopHold(false)
	if CharterPanel.isOpen() then
		host.closeModal()
	end
end

-- QA: every word on the menu (and whether any of it is cut off or outside the panel)
local function textAudit(): any
	local out = { small = {}, clipped = {}, outside = {} }
	if not kit then
		return out
	end
	local root = kit.Root
	local r0, r1 = root.AbsolutePosition, root.AbsolutePosition + root.AbsoluteSize
	for _, d in root:GetDescendants() do
		if d:IsA("TextLabel") and d.Text ~= "" and d.Visible then
			local vis = true
			local p = d.Parent
			while p and p ~= root do
				if p:IsA("GuiObject") and not p.Visible then
					vis = false
				end
				p = p.Parent
			end
			if vis then
				local sz = if d.TextScaled then d.TextBounds.Y else d.TextSize
				local sc = root.AbsoluteSize.X / math.max(1, (if kit.portrait then 366 else 800))
				if d.TextSize < TEXT_MIN and not d.TextScaled then
					table.insert(out.small, d.Name .. ":" .. d.TextSize)
				end
				if not d.TextFits then
					table.insert(out.clipped, d.Name .. ":" .. d.Text)
				end
				local a, b = d.AbsolutePosition, d.AbsolutePosition + d.AbsoluteSize
				if a.X < r0.X - 1 or a.Y < r0.Y - 1 or b.X > r1.X + 1 or b.Y > r1.Y + 1 then
					table.insert(out.outside, d.Name .. ":" .. d.Text)
				end
				local _ = sz, sc
			end
		end
	end
	if kit.scroll then
		out.scrollNeeded = kit.scroll.AbsoluteCanvasSize.Y - kit.scroll.AbsoluteWindowSize.Y
	end
	out.panel = { root.AbsoluteSize.X, root.AbsoluteSize.Y }
	return out
end

function CharterPanel.debugInfo(): any
	local p = plan()
	local function t(l: any): any
		return l and l.Text or false
	end
	local vis, ready = CharterPanel.buttonState()
	return {
		open = CharterPanel.isOpen(), key = kit and kit.key or false, holding = hold ~= nil, holdCharter = hold and hold.charter or false,
		fill = kit and kit.fill and kit.fill.Size.X.Scale or false, pending = pending, sent = CharterPanel.sent, cancels = CharterPanel.cancels,
		signOn = kit ~= nil and kit.signOn ~= nil and kit.signOn.Root.Visible, signLabel = kit and kit.signOn and kit.signOn.Label.Text or false,
		level = kit and t(kit.level), fee = kit and kit.fee and t(kit.fee.num), have = kit and kit.have and t(kit.have.num),
		progress = kit and t(kit.progress), bar = kit and kit.bar and kit.bar.Size.X.Scale or false,
		keep = kit and t(kit.keep), pay = kit and t(kit.pay), gems = kit and t(kit.gemsLine), -- M14 P3 C2 unlocks = kit and kit.unlockWords or false, ladder = kit and kit.ladder or false,
		done = kit and t(kit.done), footer = kit and t(kit.footer),
		hudButton = { visible = vis, ready = ready },
		plan = p or false, rebirths = rebirths(), toasted = toasted, lastReply = CharterPanel.lastReply and {
			ok = CharterPanel.lastReply.ok, err = CharterPanel.lastReply.err or false, result = CharterPanel.lastReply.result or false,
			settled = CharterPanel.lastReply.settled == true } or false,
		text = if CharterPanel.isOpen() then textAudit() else false,
	}
end

-- gamepad A / Enter on the selected button (GUI navigation), and any release ends a hold
UserInputService.InputBegan:Connect(function(input: InputObject)
	local k = input.KeyCode
	if (k == Enum.KeyCode.ButtonA or k == Enum.KeyCode.Return or k == Enum.KeyCode.KeypadEnter) and kit and kit.signOn
		and GuiService.SelectedObject ~= nil and GuiService.SelectedObject:IsDescendantOf(kit.signOn.Root.Parent) then
		CharterPanel.holdBegin()
	end
end)
UserInputService.InputEnded:Connect(function(input: InputObject)
	local k, ty = input.KeyCode, input.UserInputType
	if ty == Enum.UserInputType.MouseButton1 or ty == Enum.UserInputType.Touch or k == Enum.KeyCode.ButtonA or k == Enum.KeyCode.Return
		or k == Enum.KeyCode.KeypadEnter then
		CharterPanel.holdEnd()
	end
end)

-- live numbers while open, the HUD badge, and the once-per-session toast when the wallet first reaches a Rebirth's fee
State.changed:Connect(function(s: any)
	CharterPanel.refresh()
	CharterPanel.changed:Fire()
	local p = type(s) == "table" and s.charter or nil
	if host and type(p) == "table" and type(p.next) == "number" and p.canAfford == true and not toasted[p.next] then
		toasted[p.next] = true
		if not CharterPanel.isOpen() then
			host.toast(CharterText.ready(p.next), 5, "reward")
		end
	end
end)
UI.layoutChanged:Connect(function()
	CharterPanel.refresh()
end)
task.spawn(function()
	while true do
		task.wait(0.25)
		CharterPanel.refresh()
		if hold and not CharterPanel.isOpen() then
			stopHold(true)
		end
	end
end)

return CharterPanel
