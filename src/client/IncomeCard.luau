--!strict
-- M15 Part A3 (W7): the income card of the SELECTED own building (docs/M15_PLAN.md A3, docs/m15/W7_income_card.md).
-- One card at a time, never an always-on label: World.showLikes("selected", ...) opens it (drawn beside the select bar,
-- see placeCard) and World.hideLikes() (every deselect, Close, Move, a new selection) closes it; a Store, or any
-- state change that removes the building, closes it through the State.changed refresh. Pure decorations (plot.decor) get
-- no card: Placement never opens a Likes bubble for them, and a "0" card would add a label without anything to compare.
--
-- The number is the SERVER's own: state.income.perItem[index] (Rules.publicState fills it from Economy.perItem, the
-- function whose sum the income tick pays). The card only explains it: base = Economy.baseRate (rarity x theme) and
-- the Like stars state.joy.stars[index]; in Studio a warn fires when base x (1 + INCOME_STAR_BONUS x stars) does not
-- round to the server's number, so a future modifier the card does not explain is noticed.
-- The tick interval is Tuning.INCOME_TICK_SECONDS. The plot is paid once per tick with one floor and a carried
-- remainder, so a building's share of one tick is an average: the small line says "about".
--
-- Number rule (IncomeCard.money): below 1,000,000 written in full with thousands commas (one decimal only for a
-- value that is not whole, and always one decimal below 10 for the per-tick line, so 10 / min reads "about 0.8");
-- from 1,000,000 four significant digits rounded DOWN (like the HUD) with the HUD's letters M, B, T, Qa .. Dc
-- ("18M", "21.6M", "1.234B"); from 1e36 UI.shortNumber's scientific form.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared")
local Buildings = require(Shared:WaitForChild("Buildings")) :: any
local Economy = require(Shared:WaitForChild("Economy")) :: any
local Tuning = require(Shared:WaitForChild("Tuning")) :: any
local UI = require(script.Parent:WaitForChild("UI")) :: any
local State = require(script.Parent:WaitForChild("State")) :: any

local IncomeCard = {}

local SUFFIX = { "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc" } -- 1e6, 1e9, ... 1e33 (UI.shortNumber's letters)

local function commas(whole: number): string
	local s = string.format("%d", whole)
	local out = s:reverse():gsub("(%d%d%d)", "%1,"):reverse()
	return (out:gsub("^,", ""))
end

-- n >= 0. smallDecimal: one decimal below 10 (the per-tick line). Rounds to nearest below 1e6, down from 1e6.
function IncomeCard.money(n: number, smallDecimal: boolean?): string
	n = tonumber(n) or 0
	if n ~= n or n < 0 then
		n = 0
	end
	if n >= 1e36 then
		return UI.shortNumber(n)
	end
	if n >= 1e6 then
		local k = 1
		while k < #SUFFIX and n >= 10 ^ (3 * (k + 2)) do
			k += 1
		end
		local v = n / 10 ^ (3 * (k + 1)) -- 1 .. 999.99
		local d = if v < 10 then 3 elseif v < 100 then 2 else 1 -- four significant digits: 1.234, 12.34, 123.4
		local f = 10 ^ d
		local x = math.floor(v * f + 1e-9) / f
		local s = string.format("%." .. d .. "f", x)
		if d > 0 then
			s = s:gsub("0+$", ""):gsub("%.$", "")
		end
		return s .. SUFFIX[k]
	end
	if smallDecimal then
		-- the per-tick line: one decimal below 10, whole from 10
		local s = string.format("%.1f", math.round(n * 10) / 10)
		if n < 10 and s ~= "10.0" then
			return s
		end
		return commas(math.round(n))
	end
	local r = math.round(n * 10) / 10
	if r == math.floor(r) then
		return commas(r)
	end
	return commas(math.floor(r)) .. string.format("%.1f", r - math.floor(r)):sub(2)
end

-- self-check at load (pure; like UI.shortNumber's)
do
	for _, c in {
		{ 10, false, "10" }, { 0.8333, true, "0.8" }, { 104.17, true, "104" }, { 1250, false, "1,250" }, { 999999, false, "999,999" },
		{ 1e6, false, "1M" }, { 1234567, false, "1.234M" }, { 18e6, false, "18M" }, { 21.6e6, false, "21.6M" }, { 123.45e6, false, "123.4M" },
		{ 810e6, false, "810M" }, { 1.2999e9, false, "1.299B" }, { 9.96, true, "10" }, { 12.5, false, "12.5" }, { 0, true, "0.0" },
		{ 1.5e12, false, "1.5T" }, { 1500000, true, "1.5M" },
	} do
		local got = IncomeCard.money(c[1], c[2])
		assert(got == c[3], `IncomeCard.money({c[1]}, {c[2]}) = {got}, want {c[3]}`)
	end
end

-- the four lines for building index `index` of state `s` (nil when the state has no income for it)
-- -> { perMin, perTick, base, stars, likes (bool), lines = { big, tick, base, likes } }
function IncomeCard.linesFor(s: any, index: number): any
	local item = s and s.items and s.items[index]
	local b = item and Buildings.byId[item.id]
	local per = s and s.income and type(s.income.perItem) == "table" and s.income.perItem[index]
	if not (b and type(per) == "number") then
		return nil
	end
	local tick = if type(Tuning.INCOME_TICK_SECONDS) == "number" and Tuning.INCOME_TICK_SECONDS > 0 then Tuning.INCOME_TICK_SECONDS else 5
	local bonus = if type(Tuning.INCOME_STAR_BONUS) == "number" then Tuning.INCOME_STAR_BONUS else 0
	local stars = (s.joy and type(s.joy.stars) == "table" and tonumber(s.joy.stars[index])) or 0
	local base = Economy.baseRate(b, Tuning)
	local likes = b.decor ~= true -- M13 B40 (D5): a "decoration building" keeps rarity x theme income, gets no Likes
	local perTick = per * tick / 60
	local likesLine
	if not likes then
		likesLine = "Decorations get no Likes bonus"
	elseif stars <= 0 then
		likesLine = "Likes: no stars yet"
	else
		likesLine = `Likes: {stars} star{if stars == 1 then "" else "s"}, +{math.round(bonus * stars * 100)} %`
	end
	local want = math.round(base * 1000 * (1 + bonus * stars)) / 1000
	-- M15 FX2: an old save's top-up (state.incomeLegacy, the same profile value Economy.rateOf adds to the HUD chip's
	-- state.income.perMinute) belongs to no building, so the cards alone never add up to the chip: line 5 says so
	local legacy = if s and type(s.incomeLegacy) == "number" and s.incomeLegacy > 0 then s.incomeLegacy else 0
	return {
		perMin = per, perTick = perTick, base = base, stars = stars, likes = likes, tick = tick, legacy = legacy,
		explained = math.abs(want - per) <= 1e-9 * math.max(1, per), want = want,
		lines = {
			"+" .. IncomeCard.money(per) .. " / min",
			"about " .. IncomeCard.money(perTick, true) .. " every " .. UI.hatchWord(tick),
			"Base " .. IncomeCard.money(base) .. " / min",
			likesLine,
			if legacy > 0 then "Old city bonus: +" .. IncomeCard.money(legacy) .. " / min\nfor the whole plot" else nil,
		},
	}
end

local current: any = nil

local SIZES = { 26, 17, 16, 16, 14 }
local BONUS_H = 34 -- M15 FX2: line 5 (old city bonus, two short lines); shown only on a plot with the top-up
local function layout(card: any, info: any)
	local w = 0
	for i, l in card.labels do
		local text = info.lines[i]
		l.Visible = text ~= nil
		l.Text = text or ""
		for _, part in string.split(text or "", "\n") do
			w = math.max(w, UI.textWidth(part, SIZES[i]) + (if i == 1 then 34 else 0))
		end
	end
	card.frame.Size = UDim2.fromOffset(math.max(170, w + 28), 112 + (if info.lines[5] then BONUS_H + 1 else 0))
end

local function find(): (number?, any)
	if not current then
		return nil
	end
	local kind, item, index = State.itemAt(current.cx, current.cz)
	if kind ~= "building" or not item or item.id ~= current.id then
		return nil
	end
	return index, item
end

local function refresh()
	if not current then
		return
	end
	local index = find()
	local info = index and IncomeCard.linesFor(State.state, index)
	if not info then
		IncomeCard.hide()
		return
	end
	current.index, current.info = index, info
	layout(current, info)
	if RunService:IsStudio() and not info.explained then
		warn(`[HAC] IncomeCard: {current.id} pays {info.perMin}/min but base {info.base} x (1 + bonus x {info.stars}) = {info.want}: a modifier the card does not explain`)
	end
end

-- Where the card goes, every frame (UI.pin's `place`): docked BESIDE the select bar (Move / Rotate / Store / Close), its
-- bottom on the bar's bottom, right side first, else left. The bar is already kept inside the screen, under the
-- building, clear of the Done / Undo bars (Placement.openSelectBar), so the card never covers the building's Likes
-- bubble (above the building) or the HUD's top row, and stays where a thumb just tapped. On a screen too narrow for
-- that (phone portrait) it goes centred above the bar, or below it when that would cover the Likes bubble. Hidden
-- while the bar is hidden. Read in Play: docs/m15/W7_income_card.md (desktop, Plot view, emulated phone).
local GAP = 8
local function rectOf(o: Instance?): (number?, number, number, number)
	-- the pin's drawn rect from its Position / AnchorPoint / Size x its UIScale (fresh this frame, unlike Absolute*)
	if not (o and o:IsA("GuiObject") and o.Visible) then
		return nil, 0, 0, 0
	end
	local g = o :: GuiObject
	local sc = g:FindFirstChildOfClass("UIScale")
	local k = if sc then sc.Scale else 1
	local w, h = g.Size.X.Offset * k, g.Size.Y.Offset * k
	local x0, y0 = g.Position.X.Offset - w * g.AnchorPoint.X, g.Position.Y.Offset - h * g.AnchorPoint.Y
	return x0, y0, x0 + w, y0 + h
end
-- M15 FX2: the phone's touch controls the card must not cover (Q7a F2: docked right of the bar on a phone in landscape
-- it lay over the Jump button). Rects in the pin layer's px (Roblox's TouchGui keeps the top-bar inset, the pin layer
-- ignores it, so the two origins differ by the inset). The Jump button, the classic thumbstick
-- pad and the dynamic thumbstick's resting ring (ThumbstickStart; its whole touch zone is most of the left half and is
-- not drawn). None on desktop / gamepad (no visible TouchGui), so the desktop placement is unchanged.
local function touchRects(layer: Instance): { { number } }
	local out = {}
	local pg = layer:FindFirstAncestorOfClass("PlayerGui")
	local tg = pg and pg:FindFirstChild("TouchGui")
	local tcf = tg and tg:IsA("ScreenGui") and tg.Enabled and tg:FindFirstChild("TouchControlFrame")
	if not (tcf and tcf:IsA("GuiObject") and tcf.Visible) then
		return out
	end
	-- AbsolutePosition is one space for every ScreenGui (measured: TouchGui at 0, 0, the pin layer at 0, -58 on the
	-- emulated phone), so a control's rect in layer px is its AbsolutePosition minus the layer's
	local d: Vector2 = -((layer :: any).AbsolutePosition)
	local function add(o: Instance?)
		if o and o:IsA("GuiObject") and o.Visible and o.AbsoluteSize.X > 0 then
			local p, s = o.AbsolutePosition + d, o.AbsoluteSize
			table.insert(out, { p.X, p.Y, p.X + s.X, p.Y + s.Y })
		end
	end
	add(tcf:FindFirstChild("JumpButton"))
	add(tcf:FindFirstChild("ThumbstickFrame"))
	local dyn = tcf:FindFirstChild("DynamicThumbstickFrame")
	if dyn and dyn:IsA("GuiObject") and dyn.Visible then
		add(dyn:FindFirstChild("ThumbstickStart"))
	end
	return out
end
-- the first touch-control rect the card (centre x, bottom y, size) would cover, with GAP to spare, or nil
local function hitRect(x: number, bottom: number, size: Vector2, rects: { { number } }): { number }?
	for _, r in rects do
		if x - size.X / 2 < r[3] + GAP and x + size.X / 2 > r[1] - GAP and bottom - size.Y < r[4] + GAP and bottom > r[2] - GAP then
			return r
		end
	end
	return nil
end
-- M15 FX3 (Q7b S3, S4): the selected building's own screen box (its model's bounding box), nil when part of it is
-- behind the camera
local function buildingBox(): { number }?
	local ad = current and current.adornee
	local cam = workspace.CurrentCamera
	if not (ad and cam) then
		return nil
	end
	local m: Instance? = if ad:IsA("Model") then ad else ad.Parent
	if not (m and m:IsA("Model")) then
		return nil
	end
	local ok, cf, sz = pcall((m :: Model).GetBoundingBox, m :: Model)
	if not ok then
		return nil
	end
	local box: { number }? = nil
	for _, s in { { 1, 1, 1 }, { 1, 1, -1 }, { 1, -1, 1 }, { 1, -1, -1 }, { -1, 1, 1 }, { -1, 1, -1 }, { -1, -1, 1 }, { -1, -1, -1 } } do
		local v = cam:WorldToViewportPoint((cf :: CFrame):PointToWorldSpace(Vector3.new(s[1], s[2], s[3]) * (sz :: Vector3) / 2))
		if v.Z <= 0 then
			return nil
		end
		box = if box then { math.min(box[1], v.X), math.min(box[2], v.Y), math.max(box[3], v.X), math.max(box[4], v.Y) } else { v.X, v.Y, v.X, v.Y }
	end
	return box
end

-- M15 FX3 (Q7b S3, S4). Where the card goes: the first spot of a fixed order that is whole on screen and covers none
-- of: the phone's touch controls, the HUD's pieces and the control blocks (UI.keepOutRects: the placing block, the
-- action bar itself, Done and the UNDO BAR, the coach chip), the selected building, its Likes bubble. Order: beside the
-- action bar (right, left; risen over a touch control as before), above / below the bar (slid sideways past whatever it
-- would cover), then beside or above the building. A spot that must cover something gives up the Likes bubble first,
-- then the building; the HUD, the touch controls and the Undo bar are never covered while any spot is free. Desktop
-- with room right of the bar: unchanged (right of the bar).
local function placeCardClear(size: Vector2, view: Vector2): (number?, number?)
	if not current then
		return nil, nil
	end
	local layer = UI.pinLayer()
	local bx0, by0, bx1, by1 = rectOf(layer:FindFirstChild("SelectBar"))
	if bx0 == nil then
		return nil, nil
	end
	local hard: { { number } } = touchRects(layer)
	local okK, keep = pcall(UI.keepOutRects)
	for _, r in (if okK and type(keep) == "table" then keep else {}) :: { { number } } do
		table.insert(hard, r)
	end
	local bb = buildingBox()
	local lx0, ly0, lx1, ly1 = rectOf(layer:FindFirstChild("Likes_selected"))
	local likes = if lx0 then { lx0 :: number, ly0, lx1, ly1 } else nil
	local w, h = size.X, size.Y
	local function inside(x: number, bottom: number): boolean
		return x - w / 2 >= 4 and x + w / 2 <= view.X - 4 and bottom - h >= 4 and bottom <= view.Y - 4
	end
	local function hits(x: number, bottom: number, r: { number }): boolean
		return x - w / 2 < r[3] + GAP and x + w / 2 > r[1] - GAP and bottom - h < r[4] + GAP and bottom > r[2] - GAP
	end
	local cands: { { number } } = {}
	local function add(x: number, bottom: number)
		table.insert(cands, { x, bottom })
	end
	local cx = (bx0 + bx1) / 2
	local all = table.clone(hard)
	if bb then
		table.insert(all, bb)
	end
	-- beside the bar, bottoms aligned, then risen above whatever it would cover there
	for _, x in { bx1 + GAP + w / 2, bx0 - GAP - w / 2 } do
		add(x, by1)
		for _, r in all do
			if hits(x, by1, r) then
				add(x, r[2] - GAP)
			end
		end
	end
	-- above / below the bar, centred, else slid sideways past what it would cover
	for _, bottom in { by0 - GAP, by1 + GAP + h } do
		add(cx, bottom)
		for _, r in all do
			add(r[3] + GAP + w / 2 + 1, bottom)
			add(r[1] - GAP - w / 2 - 1, bottom)
		end
	end
	if bb then
		local my = math.clamp((bb[2] + bb[4]) / 2 + h / 2, h + 4, view.Y - 4)
		add(bb[3] + GAP + w / 2, my)
		add(bb[1] - GAP - w / 2, my)
		add((bb[1] + bb[3]) / 2, bb[2] - GAP)
	end
	local passes: { { { number } } } = {}
	local p1 = table.clone(all)
	if likes then
		table.insert(p1, likes)
	end
	table.insert(passes, p1)
	table.insert(passes, all)
	table.insert(passes, hard)
	for pi, list in passes do
		local best: { number }? = nil
		for _, c in cands do
			if inside(c[1], c[2]) then
				local ok = true
				for _, r in list do
					if hits(c[1], c[2], r) then
						ok = false
						break
					end
				end
				if ok then
					best = c
					break
				end
			end
		end
		if best then
			current.pass = pi
			return best[1], best[2]
		end
	end
	current.pass = 0
	return nil, nil
end

local function placeCard(size: Vector2, view: Vector2): (number?, number?)
	if not current then
		return nil, nil
	end
	local okC, px, py = pcall(placeCardClear, size, view)
	if okC and px then
		return px, py
	end
	local layer = UI.pinLayer()
	local bx0, by0, bx1, by1 = rectOf(layer:FindFirstChild("SelectBar"))
	if bx0 == nil then
		return nil, nil
	end
	local touch = touchRects(layer)
	-- beside the bar (bottoms aligned); over a touch control it rises until it clears them, if it still fits on screen
	local function beside(x: number): number?
		local bottom = math.clamp(by1, size.Y + 4, math.max(size.Y + 4, view.Y - 4))
		for _ = 0, #touch do
			local r = hitRect(x, bottom, size, touch)
			if not r then
				return if bottom - size.Y >= 4 then bottom else nil
			end
			bottom = r[2] - GAP
		end
		return nil
	end
	if bx1 + GAP + size.X <= view.X - 4 then
		local b = beside(bx1 + GAP + size.X / 2)
		if b then
			return bx1 + GAP + size.X / 2, b
		end
	end
	if bx0 - GAP - size.X >= 4 then
		local b = beside(bx0 - GAP - size.X / 2)
		if b then
			return bx0 - GAP - size.X / 2, b
		end
	end
	local x = math.clamp((bx0 + bx1) / 2, size.X / 2 + 4, math.max(size.X / 2 + 4, view.X - size.X / 2 - 4))
	local above = by0 - GAP
	local below = math.min(view.Y - 4, by1 + GAP + size.Y)
	local lx0, ly0, lx1, ly1 = rectOf(layer:FindFirstChild("Likes_selected"))
	local hitsLikes = lx0 ~= nil and x - size.X / 2 < lx1 and x + size.X / 2 > lx0 and above - size.Y < ly1 and above > ly0
	-- FX2: the bar sits at the building's front, so while the building shows above the bar the card above it would cover
	-- the building it describes: below the bar first when it fits whole on screen clear of the touch controls (phone
	-- portrait). The building's centre is the Likes bubble's adornee (viewport px = the pin layer's, inset ignored).
	local ad = current.adornee
	local cam = workspace.CurrentCamera
	local buildingAbove = true
	if cam and ad and ad:IsA("BasePart") then
		local v = cam:WorldToViewportPoint((ad :: BasePart).Position)
		buildingAbove = v.Z <= 0 or v.Y < by1
	end
	if #touch > 0 and buildingAbove and by1 + GAP + size.Y <= view.Y - 4 then
		-- slid sideways (nearest first) to the gap between the thumbstick and the Jump button when it touches one
		local best: number? = nil
		local tries = { x }
		for _, r in touch do
			table.insert(tries, r[3] + GAP + size.X / 2 + 1)
			table.insert(tries, r[1] - GAP - size.X / 2 - 1)
		end
		for _, tx in tries do
			if tx - size.X / 2 >= 4 and tx + size.X / 2 <= view.X - 4 and not hitRect(tx, below, size, touch)
				and (best == nil or math.abs(tx - x) < math.abs((best :: number) - x)) then
				best = tx
			end
		end
		if best then
			return best, below
		end
	end
	if above - size.Y >= 4 and not hitsLikes and not hitRect(x, above, size, touch) then
		return x, above
	end
	if #touch > 0 and hitRect(x, below, size, touch) and above - size.Y >= 4 then
		return x, above -- over the Likes bubble rather than over a touch control
	end
	return x, below
end

-- adornee: the building's part (the Likes bubble's); id + exact pose (cx, cz) of the selected building
function IncomeCard.show(adornee: Instance, id: string, cx: number?, cz: number?)
	IncomeCard.hide()
	if cx == nil or cz == nil or not Buildings.byId[id] then
		return
	end
	local frame = UI.new("Frame", { Name = "IncomeCard", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Size = UDim2.fromOffset(200, 112) })
	local plate = UI.new("Frame", { Name = "Plate", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.2, Size = UDim2.fromScale(1, 1), Parent = frame })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = plate })
	UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Vertical, HorizontalAlignment = Enum.HorizontalAlignment.Center, VerticalAlignment = Enum.VerticalAlignment.Center, Padding = UDim.new(0, 1), SortOrder = Enum.SortOrder.LayoutOrder, Parent = plate })
	UI.new("UIPadding", { PaddingLeft = UDim.new(0, 12), PaddingRight = UDim.new(0, 12), PaddingTop = UDim.new(0, 6), PaddingBottom = UDim.new(0, 6), Parent = plate })
	-- line 1: coin + "+1,250 / min" (large)
	local top = UI.new("Frame", { Name = "PerMin", BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 32), LayoutOrder = 1, Parent = plate })
	UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, HorizontalAlignment = Enum.HorizontalAlignment.Center, VerticalAlignment = Enum.VerticalAlignment.Center, Padding = UDim.new(0, 6), SortOrder = Enum.SortOrder.LayoutOrder, Parent = top })
	UI.coin(26, { LayoutOrder = 1, Parent = top })
	local big = UI.label("", SIZES[1], { Name = "Line", LayoutOrder = 2, AutomaticSize = Enum.AutomaticSize.X, Size = UDim2.fromOffset(0, 32), TextColor3 = Color3.fromRGB(255, 214, 92), Parent = top })
	local tickL = UI.label("", SIZES[2], { Name = "PerTick", LayoutOrder = 2, Size = UDim2.new(1, 0, 0, 22), Parent = plate })
	local baseL = UI.label("", SIZES[3], { Name = "Base", LayoutOrder = 3, Size = UDim2.new(1, 0, 0, 20), TextColor3 = Color3.fromRGB(205, 215, 235), Parent = plate })
	local likesL = UI.label("", SIZES[4], { Name = "Likes", LayoutOrder = 4, Size = UDim2.new(1, 0, 0, 20), TextColor3 = Color3.fromRGB(205, 215, 235), Parent = plate })
	-- M15 FX2: line 5, the old-city top-up (only on a plot that has it; layout() shows / hides it)
	local bonusL = UI.label("", SIZES[5], { Name = "OldCityBonus", LayoutOrder = 5, Visible = false, Size = UDim2.new(1, 0, 0, BONUS_H), TextColor3 = Color3.fromRGB(255, 214, 92), Parent = plate })
	current = { frame = frame, labels = { big, tickL, baseL, likesL, bonusL }, id = id, cx = cx, cz = cz, adornee = adornee }
	current.pin = UI.pin(frame, function()
		return nil
	end, 110, { place = placeCard })
	current.conn = State.changed:Connect(refresh)
	refresh()
end

function IncomeCard.hide()
	local c = current
	current = nil
	if c then
		if c.conn then
			c.conn:Disconnect()
		end
		c.pin:Destroy()
	end
end

-- Studio QA hook (HACClient "incomeCard"): what the card shows now, or nil
function IncomeCard.debugInfo(): any
	if not current or not current.info then
		return nil
	end
	local f = current.frame
	local info = current.info
	return {
		id = current.id, cx = current.cx, cz = current.cz, index = current.index, lines = table.clone(info.lines),
		perMin = info.perMin, perTick = info.perTick, base = info.base, stars = info.stars, explained = info.explained,
		visible = f.Visible, pos = { f.AbsolutePosition.X, f.AbsolutePosition.Y }, size = { f.AbsoluteSize.X, f.AbsoluteSize.Y },
		pass = current.pass or false, -- FX3: 1 = clear of everything, 2 = over the Likes bubble, 3 = over the building, 0 = old fallback
		buildingBox = buildingBox() or false,
	}
end

return IncomeCard
