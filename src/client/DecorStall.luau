--!nonstrict
-- M13P2 B51 (contract P5, docs/m13/B51_decor_shop.md): the Garden Stall's panel. Decor for earned coins, one tile per
-- state.decorShop row (Rules.publicState: {id, name, price, owned} in Tuning.DECOR_SHOP order): a 3D preview of the
-- real template (Preview.model(Assets.Decor[id])), the name, the price (UI.priceNumber: the one formatter, rounds up),
-- "Owned: n" (decorOwned: placed copies included) and Buy. Buy is off with the usual words when coins are short
-- (State.reasonFor "BuyDecor"); a buy is ONE BuyDecor request (one nonce per tap, State.request retries / settles), and
-- the count only changes when the server's state says so. No typed text, earned coins only.
-- Opened only through ShopPanel.open(promptId, "garden") (the stall vendor's prompt, Vendors.luau, and the client debug
-- ("openShop", nil, "garden")), which passes the HUD host. Closes when the player walks out of prompt range.
-- M14 P4 DC1 (contract 5a, docs/m14/D3_new_decorations_list.md section 4): 26 kinds, so the stall has four group tabs
-- (Decor.GROUPS: Garden, Street, Lights, Winter; the Inventory's tab buttons, one word each, cyan + a white bar when
-- chosen) over row tiles like the Inventory cells: a still 72 px preview (Preview.decor, turn = false), the name, the
-- coin price, "Owned: n" (or the warm "need more coins" words) and Buy. ONLY the chosen tab's tiles exist (built on a
-- tab tap, destroyed on the next); no "All" tab. The last tab is remembered in module memory for the session (a new
-- session starts on Garden). Landscape: 2 columns; portrait: 1 column. The row's group is the server view's `group`
-- (Rules.decorShopView), else Decor.groupOf(id).
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))
local Prompts = require(Client:WaitForChild("Prompts"))
local Decor = require(HAC:WaitForChild("Shared"):WaitForChild("Decor"))
local SellerEvents = require(Client:WaitForChild("SellerEvents")) -- M14 P5 CM1: the Garden Stall's thanks / shrug, one way out
local SELLER = "garden" -- this panel belongs to the Garden Stall's seller

local DecorStall = {}
local TITLE = "Garden Stall"
local FOOTER = "Decorations go to your Inventory. Place them on your plot."
local WARN_COL = Color3.fromRGB(255, 220, 140)
local BUY_COOLDOWN = 0.6 -- as ShopPanel: a fast double tap stays one purchase
local TILE_H, GAP, PIC = 80, 6, 72
local BUY_W = 88

local host: any = nil
local kit: any = nil
local openedFrom: string? = nil
local pending: any = nil -- {id, nonce, checking} while a BuyDecor is out
local tiles: { [string]: any } = {}
local footerMsg: any = nil
local lastReplyAt = -math.huge
local tab: string = Decor.GROUPS[1] -- session memory (module only, never saved)
DecorStall.lastReply = nil
DecorStall.buys = 0

local function rows(s: any): { any }
	return (type(s) == "table" and type(s.decorShop) == "table" and s.decorShop) or {}
end

local function groupOfRow(r: any): string
	return (type(r.group) == "string" and r.group) or Decor.groupOf(r.id) or Decor.GROUPS[1]
end

local function rowOf(s: any, id: string): any
	for _, r in rows(s) do
		if r.id == id then
			return r
		end
	end
	return nil
end

local function previewOf(id: string, size: number): GuiObject
	local ok, frame = pcall(function()
		return require(Client:WaitForChild("Preview")).decor(id, size, { turn = false })
	end)
	if ok and typeof(frame) == "Instance" then
		return frame
	end
	return UI.icon("green", size)
end

local setTab: (g: string) -> ()

-- the four tab buttons (rebuilt on a tab tap: 4 small frames)
local function buildTabs()
	for _, c in kit.tabs:GetChildren() do
		c:Destroy()
	end
	UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, Padding = UDim.new(0, kit.tabGap), SortOrder = Enum.SortOrder.LayoutOrder, Parent = kit.tabs })
	for i, g in Decor.GROUPS do
		local sel = g == tab
		local holder = UI.new("Frame", { Name = "TabHolder_" .. g, BackgroundTransparency = 1, Size = UDim2.fromOffset(kit.tabW, 59), LayoutOrder = i, Parent = kit.tabs })
		local b = UI.tab({ text = Decor.GROUP_WORD[g] or g, family = if sel then "cyan" else "slate", width = kit.tabW, selected = sel, parent = holder,
			name = "Tab_" .. g, debounce = 0.15, onClick = function()
				setTab(g)
			end })
		if sel then
			-- the chosen tab also carries a white bar under it (never colour alone), as the Inventory's tabs
			UI.new("Frame", { Name = "Chosen", BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0),
				Position = UDim2.new(0.5, 0, 0, 56), Size = UDim2.new(0.6, 0, 0, 3), Parent = holder })
		end
		UI.tagTarget(b.Root, "decor_tab_" .. g)
	end
end

local function build()
	local portrait = UI.isPortrait()
	if kit and kit.portrait == portrait then
		return
	end
	if kit then
		kit.Root:Destroy()
	end
	local w, h = if portrait then 366 else 640, if portrait then 640 else 360
	kit = host.makeKit("DecorStall", w, h)
	kit.portrait = portrait
	kit.setOffset(host.modalOffset(h))
	local panel = host.panel(kit, TITLE, "green", w, h)
	kit.panel = panel
	local title = panel.Title or (panel.Head and panel.Head:FindFirstChild("Title"))
	if title and title:IsA("GuiObject") then
		UI.new("UISizeConstraint", { MinSize = Vector2.new(200, 0), Parent = title })
	end
	local body = panel.Body
	local bodyW = panel.BodyWidth or (w - 40)
	local bodyH = if body.Size.Y.Scale == 0 and body.Size.Y.Offset > 0 then body.Size.Y.Offset else h - 104
	local top
	if portrait then
		top = UI.new("Frame", { Name = "TopLine", BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 52), Parent = body })
	end
	kit.wallet = UI.chip({ text = "0", icon = "coin", family = "slate", width = 112, parent = top or panel.Tools, name = "Wallet", layoutOrder = 1 })
	-- tabs: landscape at the top of the Body, portrait on a second line under the wallet
	local ty = if portrait then 56 else 0
	kit.tabGap = if portrait then 6 else 8
	kit.tabW = math.min(140, math.floor((bodyW - 3 * kit.tabGap) / 4))
	kit.tabs = UI.new("Frame", { Name = "Tabs", BackgroundTransparency = 1, Position = UDim2.fromOffset(0, ty), Size = UDim2.fromOffset(bodyW, 59), Parent = body })
	local footH = if portrait then 40 else 20
	local gy = ty + 65
	local listH = math.max(TILE_H, bodyH - gy - footH - 4)
	kit.cols = if portrait then 1 else 2
	kit.tileW = math.floor((bodyW - 10 - (kit.cols - 1) * GAP) / kit.cols) -- 10: the scroll bar inset
	kit.grid = UI.new("ScrollingFrame", { Name = "Tiles", BackgroundTransparency = 1, BorderSizePixel = 0, Position = UDim2.fromOffset(0, gy),
		Size = UDim2.new(1, 0, 0, listH), CanvasSize = UDim2.new(), AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollingDirection = Enum.ScrollingDirection.Y, ScrollBarThickness = 8, ScrollBarImageTransparency = 0.3, Parent = body })
	UI.new("UIGridLayout", { CellSize = UDim2.fromOffset(kit.tileW, TILE_H), CellPadding = UDim2.fromOffset(GAP, GAP),
		SortOrder = Enum.SortOrder.LayoutOrder, Parent = kit.grid })
	kit.footer = UI.label(FOOTER, 14, { Name = "Footer", Position = UDim2.fromOffset(0, gy + listH + 4), Size = UDim2.new(1, 0, 0, footH),
		TextWrapped = true, Parent = body })
	tiles = {}
	buildTabs()
end

local function buy(id: string)
	local s = State.state
	local r = rowOf(s, id)
	if pending or not r or os.clock() - lastReplyAt < BUY_COOLDOWN then
		return
	end
	if State.reasonFor("BuyDecor", { state = s, offer = r }) then
		return -- the button is off; a tap on it says why (tapOff)
	end
	pending = { id = id, nonce = State.newNonce(), checking = false }
	DecorStall.refresh()
	local reply = State.request("BuyDecor", { id = id, price = r.price, nonce = pending.nonce }, "decor")
	DecorStall.lastReply = reply
	lastReplyAt = os.clock()
	pending = nil
	if reply.ok then
		DecorStall.buys += 1
		SellerEvents.purchase(SELLER)
		footerMsg = { text = r.name .. " is in your Inventory! Place it on your plot", untilAt = os.clock() + 8 }
		if host and host.toast then
			host.toast(r.name .. " is in your Inventory!", 3)
		end
		if host and host.sfx then
			host.sfx("wish_claim")
		end
	else
		SellerEvents.refused(SELLER, reply.err) -- only not_enough_coins / _gems make a shrug
		local words = State.message(reply)
		if words then
			footerMsg = { text = words, untilAt = os.clock() + 6 }
			if host and host.toast then
				host.toast(words, 3)
			end
		end
	end
	DecorStall.refresh()
end

DecorStall.press = buy -- the Buy button's own handler (Studio QA hook "decorBuy"; sends exactly what a tap sends)

local function tapOff(id: string)
	local words
	if pending ~= nil and pending.id == id then
		words = if pending.checking then State.CHECKING_WORDS else "Buying..."
	else
		local s = State.state
		local code, why = State.reasonFor("BuyDecor", { state = s, offer = rowOf(s, id), pending = pending ~= nil, key = "decor" })
		words = why
		SellerEvents.refused(SELLER, code) -- a tap on a Buy greyed for coins = the gardener's shrug
	end
	if words then
		footerMsg = { text = words, untilAt = os.clock() + 4 }
		if host and host.toast then
			host.toast(words, 3)
		end
		DecorStall.refresh()
	end
end
DecorStall.tapOff = tapOff -- M14 P5 CM1: the greyed Buy's own handler (Studio QA hook "decorTapOff" calls exactly this)

State.checking:Connect(function(action: string, _key: string, on: boolean)
	if action == "BuyDecor" and pending ~= nil then
		pending.checking = on
		DecorStall.refresh()
	end
end)

-- one row tile: [72 px still preview] name / coin + price / "Owned: n" (or the coin warning)   [Buy]
local function buildTile(order: number, r: any): any
	local w = kit.tileW
	local t: any = { id = r.id }
	local plate = UI.new("Frame", { Name = "Tile_" .. r.id, BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.35, LayoutOrder = order })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = plate })
	plate:SetAttribute("DecorId", r.id)
	t.plate = plate
	local pic = previewOf(r.id, PIC)
	pic.Name = "Picture"
	pic.Position = UDim2.fromOffset(4, math.floor((TILE_H - PIC) / 2))
	pic.Parent = plate
	local x0 = PIC + 10
	local textW = w - x0 - BUY_W - 10
	local name = UI.label(r.name, 16, { Name = "Name", Position = UDim2.fromOffset(x0, 4), Size = UDim2.fromOffset(textW, 22), TextXAlignment = Enum.TextXAlignment.Left,
		TextScaled = true, Parent = plate })
	UI.new("UITextSizeConstraint", { MaxTextSize = 16, MinTextSize = 12, Parent = name })
	local coin = UI.coin(18)
	coin.Position = UDim2.fromOffset(x0, 29)
	coin.Parent = plate
	t.price = UI.label("", 18, { Name = "Price", Position = UDim2.fromOffset(x0 + 22, 27), Size = UDim2.fromOffset(math.max(40, textW - 22), 22),
		TextXAlignment = Enum.TextXAlignment.Left, Parent = plate })
	t.owned = UI.label("", 13, { Name = "Owned", Position = UDim2.fromOffset(x0, 54), Size = UDim2.fromOffset(w - x0 - 6, 20), TextXAlignment = Enum.TextXAlignment.Left,
		TextScaled = true, Parent = plate }) -- RV1 F1: the coin warning shrinks to fit (it was cut off on a phone)
	UI.new("UITextSizeConstraint", { MaxTextSize = 13, MinTextSize = 9, Parent = t.owned })
	local box = UI.new("Frame", { Name = "BuyBox", BackgroundTransparency = 1, Position = UDim2.fromOffset(w - BUY_W - 6, 5), Size = UDim2.fromOffset(BUY_W, 44), Parent = plate })
	t.buyOn = UI.button({ text = "Buy", icon = "coin", family = "green", width = BUY_W, shine = false, parent = box, name = "BuyOn",
		target = "decor_buy_" .. r.id, debounce = 0.5, onClick = function()
			task.spawn(buy, r.id)
		end })
	t.buyOff = UI.button({ text = "Buy", family = "slate", width = BUY_W, disabled = true, shine = false, parent = box, name = "BuyOff" })
	t.buyOff.Root.Visible = false
	t.catcher = UI.new("TextButton", { Name = "BuyOffTap", Text = "", BackgroundTransparency = 1, AutoButtonColor = false,
		Size = UDim2.fromScale(1, 1), ZIndex = 20, Visible = false, Parent = box })
	t.catcher.MouseButton1Click:Connect(function()
		tapOff(r.id)
	end)
	plate.Parent = kit.grid
	return t
end

local function setText(l: any, text: string)
	if l and l.Text ~= text then
		l.Text = text
	end
end

function DecorStall.refresh()
	if not DecorStall.isOpen() then
		return
	end
	local s = State.state
	local seen = {}
	for i, r in rows(s) do
		if groupOfRow(r) ~= tab then
			continue -- only the chosen tab's tiles exist
		end
		seen[r.id] = true
		local t = tiles[r.id]
		if not t then
			t = buildTile(i, r)
			tiles[r.id] = t
		end
		setText(t.price, UI.priceNumber(r.price))
		local code, why = State.reasonFor("BuyDecor", { state = s, offer = r })
		local warn = if code == "not_enough_coins" and type(why) == "string" then why else nil
		setText(t.owned, if warn then warn else "Owned: " .. tostring(r.owned or 0))
		t.owned.TextColor3 = if warn then WARN_COL else Color3.new(1, 1, 1)
		local isPending = pending ~= nil and pending.id == r.id
		local can = code == nil and pending == nil
		t.buyOn.Root.Visible = can
		t.buyOff.Root.Visible = not can
		t.catcher.Visible = not can
		setText(t.buyOff.Label, if isPending then (if pending.checking then "Checking" else "Buying") else "Buy")
	end
	for id, t in tiles do
		if not seen[id] then
			t.plate:Destroy()
			tiles[id] = nil
		end
	end
	setText(kit.wallet.Label, UI.shortNumber((s and s.coins) or 0))
	setText(kit.footer, if footerMsg and os.clock() <= footerMsg.untilAt then footerMsg.text else FOOTER)
end

-- a tab tap (and the Studio QA hook "decorTab"): remember it, rebuild the tab buttons, build only that tab's tiles
setTab = function(g: string)
	if not Decor.GROUP_WORD[g] then
		return
	end
	tab = g
	if kit then
		buildTabs()
		kit.grid.CanvasPosition = Vector2.zero
	end
	DecorStall.refresh()
end
DecorStall.setTab = function(g: string)
	setTab(g)
end

function DecorStall.isOpen(): boolean
	return kit ~= nil and host ~= nil and host.isOpen(kit)
end

-- h = the HUD host (ShopPanel passes its own); promptId = the stall's prompt (nil: the last one used, if it was it)
function DecorStall.open(h: any, promptId: string?)
	host = h
	build()
	if promptId == nil then
		local id = Prompts.lastActivated()
		if id == "shop_garden" then
			promptId = id
		end
	end
	openedFrom = promptId
	footerMsg = nil
	host.openModal(kit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
	DecorStall.refresh()
end

function DecorStall.close()
	if DecorStall.isOpen() then
		host.closeModal()
	end
	openedFrom = nil
end

function DecorStall.debugInfo(): any
	local out = {}
	for _, r in rows(State.state) do
		local t = tiles[r.id]
		local code, why = State.reasonFor("BuyDecor", { state = State.state, offer = r })
		table.insert(out, { id = r.id, price = r.price, owned = r.owned, group = groupOfRow(r), viewGroup = r.group or false, built = t ~= nil,
			priceText = t and t.price.Text or false, ownedText = t and t.owned.Text or false, reason = code or false, words = why or false,
			preview = t ~= nil and t.plate:FindFirstChild("Picture") ~= nil and t.plate.Picture:GetAttribute("PreviewOk") == true })
	end
	local built, views, gridInst = 0, 0, 0
	for _ in tiles do
		built += 1
	end
	if kit then
		for _, d in kit.grid:GetDescendants() do
			gridInst += 1
			if d:IsA("ViewportFrame") then
				views += 1
			end
		end
	end
	return { open = DecorStall.isOpen(), from = openedFrom or false, pending = pending and pending.id or false, tiles = out,
		tab = tab, built = built, viewports = views, gridInstances = gridInst, panelInstances = if kit then #kit.Root:GetDescendants() else 0,
		cols = if kit then kit.cols else false, tileW = if kit then kit.tileW else false,
		buys = DecorStall.buys, lastErr = DecorStall.lastReply and DecorStall.lastReply.err or false,
		footer = kit and kit.footer.Text or false, wallet = kit and kit.wallet.Label.Text or false }
end

State.changed:Connect(function()
	DecorStall.refresh()
end)
UI.layoutChanged:Connect(function(portrait: boolean)
	if kit and kit.portrait ~= portrait and DecorStall.isOpen() then
		local from = openedFrom
		host.closeModal()
		task.delay(0.3, function()
			if not DecorStall.isOpen() then
				DecorStall.open(host, from)
			end
		end)
	end
end)
task.spawn(function()
	while true do
		task.wait(0.25)
		if DecorStall.isOpen() then
			DecorStall.refresh()
			if openedFrom then
				local d = Prompts.distance(openedFrom)
				if d == nil or d > Prompts.CONFIG.FADE_END then
					DecorStall.close()
				end
			end
		end
	end
end)

return DecorStall
