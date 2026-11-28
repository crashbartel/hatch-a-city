--!nonstrict
-- World boards (economy pass, owner E5; docs/WORLD_SOCIAL.md). All local, preset words only, no free text:
--  * Storefront (HAC_World.Shop): the stock board (one line per Egg Shop row, built from the server's offers, plus the
--    refresh countdown; before the first state push it lists Shop.rows(Tuning) with the words "<egg>: opening soon").
--    M12 (B34, owner change 4): no pedestals, eggs or price plates any more; the counter's two vendor NPCs and their
--    prompts are src/client/Vendors.luau (started from here). Nothing on the storefront is built per egg.
--  * Leaderboard plaza (HAC_World.Plaza): Board_Charm (part name kept; titled "City Level", attribute CityLevel, ties by
--    CityXP) and Board_Coins ("Coins Earned") drawn from
--    ReplicatedStorage.HAC.Leaderboard (server: src/server/Leaderboard.luau). Up to 6 rows: rank, display name
--    (cut by characters with an ellipsis), value (abbreviated). Your row: a star icon + "You" chip and a lighter row
--    (never colour alone). "Just you so far" when nobody else is here. Information only: no prompt.
-- Started by World.start (guarded). Requires World (shortName); World never requires this at load time.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))
local World = require(Client:WaitForChild("World"))

local player = Players.LocalPlayer
local Boards = {}

local function optional(folder: Instance, name: string): any
	local m = folder:FindFirstChild(name)
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, mod = pcall(require, m)
	if not ok then
		warn("[HAC] Boards: " .. name .. " failed to load: " .. tostring(mod))
	end
	return if ok and type(mod) == "table" then mod else nil
end

local Tuning = optional(Shared, "Tuning") or {}
local ShopMod = optional(Shared, "Shop") -- pure: Shop.lineup(window, Tuning) for the window rollover between pushes

local EggsMod = optional(Shared, "Eggs")
local MAX_ROWS = 6
local NAME_CHARS = 14
-- M14 (C1): how far a board's SurfaceGui still draws (studs, camera to board). Worst case measured at column pitch 192:
-- a plaza board to the far corner of Plot1 / Plot4's level-5 land is 602 (street ends 592; stock board to Plot3 580),
-- plus the camera's 128 max zoom = 730. 1024 = the place's StreamingTargetRadius: beyond it the board is not streamed
-- anyway, and it still covers pitch 224. It was 300, which left the far plots looking at blank boards.
local BOARD_MAX_DISTANCE = 1024

-- formatting -------------------------------------------------------------------------------------------------------
-- M13 B41 (D11): the one formatter (UI.shortNumber, rounded down, no upper limit): 999, 1.23K, 15.3K, 2.5M, 1Qa, 1e36
function Boards.abbreviate(n: number): string
	return UI.shortNumber(n)
end

-- the egg's player name: the offer's own (server) name, else Eggs.nameOf, else "<Egg> egg"
local function eggWord(egg: string?, offer: any?): string
	if type(offer) == "table" and type(offer.name) == "string" and offer.name ~= "" and offer.name ~= "Egg" then
		return offer.name
	end
	if type(egg) ~= "string" or egg == "" then
		return "Egg"
	end
	if EggsMod and type(EggsMod.nameOf) == "function" then
		return EggsMod.nameOf(egg)
	end
	return string.upper(string.sub(egg, 1, 1)) .. string.sub(egg, 2) .. " egg"
end

local function mmss(seconds: number): string
	seconds = math.max(0, math.floor(seconds))
	return string.format("%d:%02d", seconds // 60, seconds % 60)
end

local function worldRoot(): Instance?
	return Workspace:FindFirstChild("HAC_World")
end

-- a SurfaceGui in PlayerGui adorned to a world part (per-player content; never parented into HAC_World)
local function surface(name: string, part: BasePart, face: Enum.NormalId, pps: number, edge: string?): SurfaceGui
	local pg = player:WaitForChild("PlayerGui")
	local old = pg:FindFirstChild(name)
	if old then
		old:Destroy()
	end
	local g = Instance.new("SurfaceGui")
	g.Name = name
	g.ResetOnSpawn = false
	g.Face = face
	g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	g.PixelsPerStud = pps
	g.LightInfluence = 0
	g.MaxDistance = BOARD_MAX_DISTANCE
	g.ClipsDescendants = true
	g.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	g.Adornee = part
	-- M15 PB SG1: the kit's panel and font (src/shared/SignKit.luau); the rows keep their layout and colours
	local kit = Shared:FindFirstChild("SignKit")
	if kit then
		require(kit).dress(g, edge)
	end
	g.Parent = pg
	return g
end

-- shop: offers for the CURRENT window ------------------------------------------------------------------------------
-- state.shop = Shop.view(profile, now) from the last push. If the window rolled over since (no push yet), rebuild the
-- view the way Shop.view does: same lifetime prices, allowance back to 0, stock from the pure lineup of the new window.
local function currentOffers(): ({ [string]: any }?, number?)
	local s = State.state
	local shop = s and s.shop
	if type(shop) ~= "table" or type(shop.offers) ~= "table" then
		return nil, nil
	end
	local byFam = {}
	for _, o in shop.offers do
		if type(o) == "table" and (o.key or o.family) then
			byFam[o.key or o.family] = o
		end
	end
	local W = Tuning.SHOP_WINDOW_SECONDS
	if not (ShopMod and type(W) == "number" and W > 0 and type(shop.window) == "number") then
		return byFam, shop.endsAt
	end
	local idx = math.floor(State.now() / W)
	if idx == shop.window then
		return byFam, shop.endsAt
	end
	local ok, lineup = pcall(ShopMod.lineup, idx, Tuning)
	if not (ok and type(lineup) == "table") then
		return byFam, shop.endsAt
	end
	local out = {}
	for fam, o in byFam do
		local c = table.clone(o)
		local l = lineup[fam]
		c.stock = if l then l.qty else 0
		c.bought = 0
		c.left = c.stock
		c.inStock = c.stock > 0
		c.state = if o.state == "locked" then o.state elseif c.stock == 0 then "not_this_time" elseif c.left == 0 then "sold_out" else "in_stock"
		out[fam] = c
	end
	return out, (idx + 1) * W
end

local function offerState(o: any): string?
	if type(o) ~= "table" then
		return nil
	end
	if type(o.state) == "string" then
		return o.state
	end
	if not o.inStock or (o.stock or 0) <= 0 then
		return "not_this_time"
	end
	return if (o.left or 0) <= 0 then "sold_out" else "in_stock"
end

-- the stock board -------------------------------------------------------------------------------------------------------
local stock: any = nil

-- "250 coins" / "60 gems" (M14 P3 C2: a gem row, Shop.view currency = "gems", says gems)
local function priceWords(o: any): string
	return UI.priceNumber(o.price) .. (if o.currency == "gems" then " gems" else " coins")
end

local function statusText(o: any, st: string?): string
	if st == "in_stock" then
		return `{priceWords(o)} \u{00B7} {tostring(o.left)} left`
	elseif st == "locked" then
		return State.lockedWords(o.unlock) -- M13 B41 (D1): never "Out for now"
	elseif st == "sold_out" then
		return "Sold out"
	elseif st == "not_this_time" then
		return "Out for now" -- not stocked in this 5-minute window (Comfort R5: never "Not today")
	end
	return ""
end

local function renderStock(offers: { [string]: any }?, endsAt: number?)
	local root = worldRoot()
	local shop = root and root:FindFirstChild("Shop")
	local part = shop and shop:FindFirstChild("StockBoard")
	if not (part and part:IsA("BasePart")) then
		return
	end
	-- the rows in the server's (ladder) order; eight lines once the lead's Tuning has the eight rows
	local order: { string } = {}
	local shopState = State.state and State.state.shop
	for _, o in (type(shopState) == "table" and type(shopState.offers) == "table" and shopState.offers) or {} do
		-- M11 (B11) / M12 (B34): only the Egg Shop's vendors' rows (Shop.atEggShop); never Santa's Christmas egg
		if type(o) == "table" and (o.key or o.family) and ShopMod and ShopMod.atEggShop(o.vendor) then
			table.insert(order, o.key or o.family)
		end
	end
	if #order == 0 and ShopMod and type(ShopMod.rows) == "function" then
		-- before the first state push: the ladder rows from the shared Tuning, words only
		local ok, rows = pcall(ShopMod.rows, Tuning)
		if ok and type(rows) == "table" then
			for _, k in rows do
				-- M10: a seasonal row (Tuning.SHOP[k].event) waits for the server's offers; never "opening soon" off-season
				local def = type(Tuning.SHOP) == "table" and Tuning.SHOP[k] or nil
				if type(def) == "table" and def.event == nil and ShopMod.atEggShop(def.vendor) then
					table.insert(order, k)
				end
			end
		end
	end
	local orderKey = table.concat(order, ",")
	if not (stock and stock.part == part and stock.gui.Parent and stock.orderKey == orderKey) then
		if stock then
			for _, fc in stock.faces or {} do
				fc.gui:Destroy()
			end
		end
		-- M15 PB SG2 (fix round 1, lead R15-50 C): one text height on every line, SignKit.STOCK_BOARD.text (0.66 studs on
		-- the 12 x 9.4 notice board), a row too long for one line wraps onto a second line under its own words (today
		-- "Medieval Fantasy egg: ..." and "Traditional Japanese egg: ..."); when the lines no longer fit the board (an
		-- extra egg row) every line steps down together, never under SignKit.STOCK_BOARD.minText (0.60). Same words, order
		-- and refresh line as before; the kit's edge band round the panel.
		-- Fix round 2 (R15-54 3): the free-standing board shows the same rows on its back (Left face) too: one more gui
		-- on the same data, written in the same pass as the front (nothing per frame).
		local kitMod = Shared:FindFirstChild("SignKit")
		local SB = (kitMod and require(kitMod).STOCK_BOARD) or { text = 0.4, minText = 0.3, padX = 8, padY = 6, gap = 2, icon = 32 }
		local maxPx = math.floor(SB.text * 50 + 0.5)
		local function stockFace(guiName: string, faceId: Enum.NormalId)
			local g = surface(guiName, part, faceId, 50, SB.edge)
			local frame = UI.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = g })
			UI.new("UIPadding", { PaddingLeft = UDim.new(0, SB.padX), PaddingRight = UDim.new(0, SB.padX), PaddingTop = UDim.new(0, SB.padY), PaddingBottom = UDim.new(0, SB.padY), Parent = frame })
			local list = UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Vertical, Padding = UDim.new(0, SB.gap), SortOrder = Enum.SortOrder.LayoutOrder, Parent = frame })
			local rows = {}
			local labels = {}
			local function line(name: string, parent: Instance, x: number)
				local l = UI.label("", maxPx, { Name = name, Position = UDim2.fromOffset(x, 0), Size = UDim2.new(1, -x, 0, 0), AutomaticSize = Enum.AutomaticSize.Y,
					TextScaled = false, TextWrapped = true, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top, Parent = parent })
				table.insert(labels, l)
				return l
			end
			for i, fam in order do
				local row = UI.new("Frame", { Name = fam, BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = i, Parent = frame })
				local ic = UI.icon("egg", maxPx)
				ic.Size = UDim2.fromOffset(maxPx, maxPx)
				ic.Parent = row
				rows[fam] = line("Line", row, SB.icon)
			end
			local footRow = UI.new("Frame", { Name = "RefreshRow", BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 0), AutomaticSize = Enum.AutomaticSize.Y, LayoutOrder = 99, Parent = frame })
			local foot = line("Refresh", footRow, 0)
			foot.TextXAlignment = Enum.TextXAlignment.Center
			return { gui = g, rows = rows, foot = foot, labels = labels, list = list, frame = frame, px = maxPx }
		end
		local front = stockFace("HAC_ShopStock", Enum.NormalId.Right)
		local back = stockFace("HAC_ShopStockBack", Enum.NormalId.Left)
		stock = { part = part, gui = front.gui, foot = front.foot, faces = { front, back }, orderKey = orderKey,
			minPx = math.floor((SB.minText or SB.text) * 50 + 0.5), maxPx = maxPx }
	end
	local lines: { [string]: string } = {}
	for _, fam in order do
		local o = offers and offers[fam]
		local st = offerState(o)
		local def = type(Tuning.SHOP) == "table" and Tuning.SHOP[fam] or nil
		lines[fam] = if o then `{eggWord(o.egg, o)}: {if st == "in_stock" then priceWords(o) else statusText(o, st)}`
			elseif type(def) == "table" and type(def.egg) == "string" then eggWord(def.egg, nil) .. ": opening soon"
			else ""
	end
	local foot = ""
	if type(endsAt) == "number" then
		local left = endsAt - State.now()
		foot = if left > 0 then "Restock in " .. mmss(left) else "Restocking now"
	end
	for _, fc in stock.faces do
		for fam, t in lines do
			if fc.rows[fam] and fc.rows[fam].Text ~= t then
				fc.rows[fam].Text = t
			end
		end
		if fc.foot.Text ~= foot then
			fc.foot.Text = foot
		end
		-- M15 PB SG2 fix round 1: all lines at one size; step down together while they overflow the board (min minPx), and
		-- back up when they fit again (the board's frame is laid out by the engine: AbsoluteContentSize vs the inner height)
		local inner = fc.frame.AbsoluteSize.Y - 2 * ((fc.frame:FindFirstChildOfClass("UIPadding") :: UIPadding).PaddingTop.Offset)
		if inner > 0 then
			local want = fc.px
			if fc.list.AbsoluteContentSize.Y > inner and want > stock.minPx then
				want -= 1
			elseif fc.list.AbsoluteContentSize.Y < inner - 2 * (fc.px + 4) and want < stock.maxPx then
				want += 1
			end
			if want ~= fc.px then
				fc.px = want
				for _, l in fc.labels do
					l.TextSize = want
				end
			end
		end
	end
	-- the board's header is authored in the place ("Today's eggs", studio/BuildStreet.luau): it reads "In stock now"
	-- (Comfort R5; the window is 5 minutes, not a day). Only an exact old title is replaced.
	local header = shop:FindFirstChild("StockBoardHeader")
	if header then
		for _, d in header:GetDescendants() do
			if d:IsA("TextLabel") and d.Text == "Today's eggs" then
				d.Text = "In stock now"
			end
		end
	end
end

-- leaderboards ----------------------------------------------------------------------------------------------------------
local BOARDS = {
	-- the world part keeps its name (studio/BuildStreet.luau); title and attribute are City Level since the themes pass
	{ part = "Board_Charm", attr = "CityLevel", tie = "CityXP", title = "City Level" },
	{ part = "Board_Coins", attr = "LifetimeCoins", title = "Coins Earned" },
}
local boardUi: { [string]: any } = {}
local ROW_BG = Color3.fromRGB(58, 86, 104)
local ROW_BG_ME = Color3.fromRGB(255, 236, 170)
local TEXT = Color3.fromRGB(255, 246, 224)
local TEXT_ME = Color3.fromRGB(46, 40, 30)

-- the part a board's rows are drawn on: Plaza.<Board_*> (a stand Model) .Panel
local function boardPanel(def: any): BasePart?
	local root = worldRoot()
	local plaza = root and root:FindFirstChild("Plaza")
	local stand = plaza and plaza:FindFirstChild(def.part)
	local part = stand and (if stand:IsA("BasePart") then stand else stand:FindFirstChild("Panel"))
	return if part and part:IsA("BasePart") then part else nil
end

local function boardGui(def: any): any
	local part = boardPanel(def)
	if not part then
		return nil
	end
	local stand = part.Parent
	local b = boardUi[def.part]
	if b and b.part == part and b.gui.Parent then
		return b
	end
	local g = surface("HAC_" .. def.part, part, Enum.NormalId.Front, 50)
	local frame = UI.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = g })
	UI.new("UIPadding", { PaddingLeft = UDim.new(0, 14), PaddingRight = UDim.new(0, 14), PaddingTop = UDim.new(0, 8), PaddingBottom = UDim.new(0, 8), Parent = frame })
	UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Vertical, Padding = UDim.new(0, 5), SortOrder = Enum.SortOrder.LayoutOrder, Parent = frame })
	-- title inside the panel only when the preset title plate above it is missing
	local titlePart = stand and stand:FindFirstChild("TitlePlate")
	if not (titlePart and titlePart:FindFirstChildWhichIsA("SurfaceGui")) then
		UI.label(def.title, 36, { Name = "Title", Size = UDim2.new(1, 0, 0, 48), LayoutOrder = 0, Parent = frame })
	else
		-- themes pass: a plaza built before the rename still says "City Charm" on its preset plate; show the current
		-- title locally (the lead also updates studio/BuildStreet.luau so a rebuilt plaza says it by itself)
		for _, d in titlePart:GetDescendants() do
			if d:IsA("TextLabel") and d.Text ~= def.title and string.find(string.lower(d.Text), "charm", 1, true) then
				d.Text = def.title
			end
		end
	end
	local rows = {}
	for i = 1, MAX_ROWS do
		local row = UI.new("Frame", { Name = "Row" .. i, BackgroundColor3 = ROW_BG, BackgroundTransparency = 0.15, Size = UDim2.new(1, 0, 0, 50), LayoutOrder = i, Visible = false, Parent = frame })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 10), Parent = row })
		local stroke = UI.new("UIStroke", { Thickness = 0, Color = Color3.fromRGB(255, 196, 0), Parent = row })
		local rank = UI.label("", 32, { Name = "Rank", Position = UDim2.fromOffset(6, 0), Size = UDim2.new(0, 56, 1, 0), Parent = row })
		local name = UI.label("", 30, { Name = "PlayerName", Position = UDim2.fromOffset(66, 0), Size = UDim2.new(1, -66 - 150, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, TextTruncate = Enum.TextTruncate.AtEnd, Parent = row })
		-- "You": star icon + word, so the own row never relies on colour alone
		local you = UI.new("Frame", { Name = "You", BackgroundColor3 = Color3.fromRGB(46, 125, 91), Size = UDim2.fromOffset(92, 38), AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -112, 0.5, 0), Visible = false, Parent = row })
		UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = you })
		local star = UI.icon("star", 28)
		star.Position = UDim2.fromOffset(6, 5)
		star.Parent = you
		UI.label("You", 24, { Position = UDim2.fromOffset(36, 0), Size = UDim2.new(1, -40, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = you })
		local value = UI.label("", 32, { Name = "Value", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -8, 0, 0), Size = UDim2.new(0, 100, 1, 0), TextXAlignment = Enum.TextXAlignment.Right, Parent = row })
		rows[i] = { frame = row, stroke = stroke, rank = rank, name = name, you = you, value = value }
	end
	local empty = UI.label("Just you so far", 30, { Name = "Empty", Size = UDim2.new(1, 0, 0, 50), LayoutOrder = MAX_ROWS + 1, Visible = false, Parent = frame })
	b = { part = part, gui = g, rows = rows, empty = empty, shown = {} }
	boardUi[def.part] = b
	return b
end

local function readEntries(): { any }
	local f = HAC:FindFirstChild("Leaderboard")
	local list = {}
	for _, c in (f and f:GetChildren()) or {} do
		local uid = c:GetAttribute("UserId")
		if type(uid) == "number" then
			table.insert(list, {
				userId = uid,
				name = tostring(c:GetAttribute("DisplayName") or ""),
				CityLevel = tonumber(c:GetAttribute("CityLevel")) or 0,
				CityXP = tonumber(c:GetAttribute("CityXP")) or 0,
				LifetimeCoins = tonumber(c:GetAttribute("LifetimeCoins")) or 0,
				plot = tonumber(c:GetAttribute("PlotNumber")) or 0,
			})
		end
	end
	return list
end

-- rows to show for one board: top MAX_ROWS by value (ties: the board's tie attribute when it has one (City Level: XP),
-- then lower plot number, then name); when the local player is below the cut, the last row is theirs with their real rank
function Boards.rowsFor(list: { any }, attr: string, me: number, tie: string?): { any }
	local sorted = table.clone(list)
	table.sort(sorted, function(a, b)
		if a[attr] ~= b[attr] then
			return a[attr] > b[attr]
		end
		if tie and (a[tie] or 0) ~= (b[tie] or 0) then
			return (a[tie] or 0) > (b[tie] or 0)
		end
		if a.plot ~= b.plot then
			return (if a.plot > 0 then a.plot else math.huge) < (if b.plot > 0 then b.plot else math.huge)
		end
		return a.name < b.name
	end)
	local out = {}
	local myRank = nil
	for i, e in sorted do
		if e.userId == me then
			myRank = i
		end
	end
	for i, e in sorted do
		if #out >= MAX_ROWS then
			break
		end
		if i == MAX_ROWS and myRank and myRank > MAX_ROWS then
			local mine = sorted[myRank]
			table.insert(out, { rank = myRank, entry = mine, me = true })
			break
		end
		table.insert(out, { rank = i, entry = e, me = e.userId == me })
	end
	return out
end

local function renderBoards()
	local list = readEntries()
	local me = player.UserId
	for _, def in BOARDS do
		local b = boardGui(def)
		if b then
			local rows = Boards.rowsFor(list, def.attr, me, def.tie)
			b.shown = rows
			for i = 1, MAX_ROWS do
				local r = b.rows[i]
				local d = rows[i]
				r.frame.Visible = d ~= nil
				if d then
					local nameText = World.shortName(d.entry.name, NAME_CHARS)
					r.rank.Text = tostring(d.rank)
					r.name.Text = nameText
					r.value.Text = Boards.abbreviate(d.entry[def.attr])
					r.you.Visible = d.me
					r.frame:SetAttribute("Local", d.me)
					r.frame.BackgroundColor3 = if d.me then ROW_BG_ME else ROW_BG
					r.stroke.Thickness = if d.me then 3 else 0
					local col = if d.me then TEXT_ME else TEXT
					for _, l in { r.rank, r.name, r.value } do
						l.TextColor3 = col
						local s = l:FindFirstChildOfClass("UIStroke")
						if s then
							s.Enabled = not d.me
						end
					end
				end
			end
			-- empty state: nobody else in this server (your own row, if loaded, stays above it)
			b.empty.Visible = #list <= 1
		end
	end
end

-- start -----------------------------------------------------------------------------------------------------------------
local started = false
local dirtyBoards = true
local shopPromptOk = false -- M12 B34: Vendors started (its prompts registered)

local function renderShop()
	local offers, endsAt = currentOffers()
	renderStock(offers, endsAt)
end

function Boards.start()
	if started then
		return
	end
	started = true
	local root = Workspace:WaitForChild("HAC_World")
	-- shop: re-render on every state push and once a second (countdown, window rollover)
	State.changed:Connect(function()
		local ok, err = pcall(renderShop)
		if not ok then
			warn("[HAC] Boards shop: " .. tostring(err))
		end
	end)
	-- M12 (B34): the Egg Shop's vendor NPCs and their prompts (they replace the one counter prompt)
	task.spawn(function()
		local Vendors = optional(Client, "Vendors")
		if Vendors and type(Vendors.start) == "function" then
			local ok, err = pcall(Vendors.start)
			shopPromptOk = ok
			if not ok then
				warn("[HAC] Boards: Vendors.start: " .. tostring(err))
			end
		else
			warn("[HAC] Boards: Vendors missing; no vendor NPCs or shop prompts")
		end
	end)
	-- leaderboard feed: mark dirty on any change, draw at most twice a second
	task.spawn(function()
		local f = HAC:WaitForChild("Leaderboard")
		local function hook(c: Instance)
			c.AttributeChanged:Connect(function()
				dirtyBoards = true
			end)
			dirtyBoards = true
		end
		for _, c in f:GetChildren() do
			hook(c)
		end
		f.ChildAdded:Connect(hook)
		f.ChildRemoved:Connect(function()
			dirtyBoards = true
		end)
	end)
	task.spawn(function()
		local acc = 0
		while true do
			if dirtyBoards then
				dirtyBoards = false
				local ok, err = pcall(renderBoards)
				if not ok then
					warn("[HAC] Boards leaderboard: " .. tostring(err))
				end
			end
			acc += 0.5
			if acc >= 1 then
				acc = 0
				local ok, err = pcall(renderShop)
				if not ok then
					warn("[HAC] Boards shop: " .. tostring(err))
				end
				-- a streamed-out board part may come back as a new instance: redraw against it
				for _, def in BOARDS do
					local b = boardUi[def.part]
					local part = boardPanel(def)
					if (b == nil and part) or (b and b.part ~= part) then
						dirtyBoards = true
					end
				end
			end
			task.wait(0.5)
		end
	end)
end

-- QA read (client): what the boards and the storefront show right now
function Boards.debugInfo(): any
	local out = { shopPrompt = shopPromptOk, boards = {} }
	for name, b in boardUi do
		local rows = {}
		for i, r in b.rows do
			if r.frame.Visible then
				rows[i] = { rank = r.rank.Text, name = r.name.Text, value = r.value.Text, you = r.you.Visible }
			end
		end
		out.boards[name] = { rows = rows, empty = b.empty.Visible }
	end
	if stock then
		out.stock = { foot = stock.foot.Text }
	end
	return out
end

return Boards
