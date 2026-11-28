--!nonstrict
-- Egg shop panel (docs/ECONOMY_PASS.md "Shop", docs/UI_ECONOMY.md section 4; Suburban pass: docs/SUBURBAN_PASS.md
-- section 1, docs/CATALOG_8EGGS.md "Shop panel"). Opens ONLY from a seller's prompt (M12 B34: the Egg Shop's two
-- vendor NPCs, src/client/Vendors.luau, and Santa) or the Studio debug hook; never by itself. Closes when the
-- player walks out of prompt range. Earned coins only: no Robux, no "deal" words, no pressure wording; stock numbers,
-- prices, odds and the refresh time are the server's values from state.shop (Shop.view).
--
-- Free-build pass (worker 10, docs/FREEBUILD_PASS.md sections 1 + 3): eight rows in LADDER order (the server's offer
-- order = Tuning.SHOP_LADDER: Classic Suburban, Modern, Cyberpunk, Victorian, Art Deco, Medieval Fantasy, Traditional
-- Japanese, Industrial), in a scrolling list. Every row is always listed so the ladder is visible; a row not stocked this
-- window is greyed with the words "Out for now" (comfort R5/R6; was "Not today") and still shows its price. Each row has ONE of each:
--   egg picture (Preview.egg(type, size) from src/client/Preview.luau when that module exists, else the egg glyph tinted
--   in the theme colour) + theme glyph, egg name, theme word, price now (UI.coin + number), "then <next price>", stock
--   ("n left" / "Sold out" / "Out for now", glyph + word), hatch time (first-egg aware), the top rarity cue (shape + word:
--   "Up to Mythic"), a Celestial mark on rows whose egg can hatch one (offer.hasCelestial: rows 4-8; sunburst badge on
--   the egg + a magenta row outline + the words "Up to Celestial"; rows 1-3 never), a labelled "Odds" button (per-rarity
--   and per-building odds with rarity shapes, straight from offer.odds = Eggs.displayOdds, the table the server rolls
--   with) and the "working toward" strip: the theme's top building as a silhouette until owned, "Work toward <name>",
--   "n/N collected", and the stamps line ("about n more eggs, then pick any <rarity>", from offer.stamps.pick.eggs).
-- Every worded piece is UI.button / UI.chip (one label inside; docs/UI_TRACE.md); coins are UI.coin.
-- Layouts: landscape (844 x 390 phone frame) rows 100 px: info column (name / rarity + hatch / theme or reason),
-- price column (price, "then", stock), Buy over Odds on the right, the strip under the info; portrait (390 x 844) rows
-- 212 px, stacked (info, price + stock, strip, Odds + Buy). Targets >= 48 px for Buy; Odds 40 px with a word.
--
-- API: ShopPanel.setHost(host) (Hud, once), ShopPanel.open(promptId?, vendor?), ShopPanel.close(), ShopPanel.isOpen(),
--      ShopPanel.vendor() (M11: "santa" while Santa's panel is open; M12: "standard" / "premium" for the Egg Shop's
--      two vendors), ShopPanel.title() (the open panel's title = Shop.VENDORS word; Hud's close target "close_<title>"),
--      ShopPanel.debugInfo(), ShopPanel.openOdds(key) / closeOdds(). Requires only UI / State / Prompts (World and
--      Boards may require it without a cycle) and the shared catalogue modules.
-- Tutorial targets: "shop_buy_<key>" on every Buy button; the CHEAPEST row's Buy box also carries the old name
-- "shop_buy_Green" (Hud's coach line looks for it) and "shop_buy_cheapest".
--
-- Comfort F1 (docs/COMFORT_BUILD.md R6): rows are NEVER rebuilt on an income tick. Each row is built once from its
-- STRUCTURE key (structKey: egg, stock state, Celestial mark, cheapest tag, top building owned, layout) and its live
-- values (price, "then", "Need N coins", stock left, hatch line, strip lines, Buy on / off / pending) are written in place
-- by updateRow on every refresh. A row is rebuilt only when its structure key changes; the egg / building previews
-- (ViewportFrames) are made once per row lifetime. debugInfo().cost carries the counters QA uses to prove it.
local HttpService = game:GetService("HttpService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Eggs = require(Shared:WaitForChild("Eggs"))
local Config = require(Shared:WaitForChild("Config"))
local Buildings = require(Shared:WaitForChild("Buildings"))
local ShopMod = require(Shared:WaitForChild("Shop")) -- M11 (B11): Shop.forVendor (which rows this panel lists)

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))
local Prompts = require(Client:WaitForChild("Prompts"))
local CharterPanel = require(Client:WaitForChild("CharterPanel")) -- M13P3 B71
local CharterText = require(Client:WaitForChild("CharterText"))
local SellerEvents = require(Client:WaitForChild("SellerEvents")) -- M14 P5 CM1: purchase / refusal, one way out (thanks / shrug)
local ALL_LOCKED = "These eggs open with a Rebirth. Tap Odds to see inside." -- M14 M1: player word Rebirth

local ShopPanel = {}
local Pack = UI.Pack

-- theme look: egg tint (the egg art's accent colour, docs/EGG_ART_V3.md "Theme accent disc") + a glyph drawn in code
-- (never an image, so it can not fail). Words always come with it (Buildings.themeName / offer.themeName).
local THEME_STYLE = {
	suburban = { color = Color3.fromHex("#5E80AE"), glyph = "cottage" },
	contemporary = { color = Color3.fromHex("#86D0F2"), glyph = "slab" },
	cyberpunk = { color = Color3.fromHex("#FF3FC9"), glyph = "neon" },
	victorian = { color = Color3.fromHex("#9A5BA8"), glyph = "turret" },
	artdeco = { color = Color3.fromHex("#1F8070"), glyph = "deco" },
	medieval = { color = Color3.fromHex("#3E62C2"), glyph = "castle" },
	japanese = { color = Color3.fromHex("#E2422F"), glyph = "pagoda" },
	industrial = { color = Color3.fromHex("#DB8440"), glyph = "factory" },
	christmas = { color = Color3.fromHex("#C8283A"), glyph = "cottage" }, -- M10: A23's shell red; the cottage glyph
	void = { color = Color3.fromHex("#7B4BC4"), glyph = "turret" }, -- M13P3 B72: void_v1 egg-top violet; the tower glyph
}
local GREY_TINT = Color3.fromRGB(170, 170, 178)
local CELESTIAL_COLOR = UI.familyColor((UI.RARITY.Celestial or { color = "magenta" }).color) -- the rarity ladder's colour

local host: any = nil
local kit: any = nil
local openedFrom: string? = nil
-- M11 (B11) / M12 (B34): whose rows the panel lists (Shop.forVendor) and its title (Shop.VENDORS): "standard" /
-- "premium" (the Egg Shop's two NPCs), "santa"
local vendor: string? = nil
local VENDOR_TITLE = ShopMod.VENDORS
local pending: any = nil -- {family, nonce} while a BuyEgg is out
local rowMsg: { [string]: any } = {} -- [key] = {text, untilAt}
local footerMsg: any = nil -- {text, untilAt}
local shownWindow: any = nil
local newStockUntil = 0
local rowObjs: { [string]: any } = {} -- [key] = {key = structure key, plate, refs...} (comfort F1: built once, updated in place)
-- comfort F1 QA counters (debugInfo().cost): lifetime / since-open builds, previews made, last refresh cost
local cost = { rowsBuilt = 0, rowsBuiltSinceOpen = 0, rowsRebuilt = 0, previewsCreated = 0, previewsLifetime = 0, lastRefreshMs = 0, maxRefreshMs = 0, refreshes = 0 }
local oddsFor: string? = nil -- the row whose odds are open
local oddsKey = ""
ShopPanel.lastReply = nil
ShopPanel.buys = 0

function ShopPanel.setHost(h: any)
	host = h
	CharterPanel.setHost(h) -- M13P3 B71: the Charter panel uses the same HUD host
end

local function now(): number
	return State.now()
end

-- offers in the server's order (ladder) and by key; only the open seller's rows (M11: Santa's row never shows in the
-- Egg Shop, and a Buy / Odds for a row of the other seller finds nothing here)
local function offerList(s): { any }
	local out = {}
	local shop = s and s.shop
	for _, o in ShopMod.forVendor(type(shop) == "table" and shop.offers or nil, vendor) do
		if type(o.key or o.family) == "string" then
			table.insert(out, o)
		end
	end
	return out
end

local function keyOf(o: any): string
	return o.key or o.family
end

local function offersByFamily(s): { [string]: any }
	local out = {}
	for _, o in offerList(s) do
		out[keyOf(o)] = o
	end
	return out
end

local function themeOf(offer: any): string?
	if type(offer.theme) == "string" then
		return offer.theme
	end
	local t = offer.egg and Eggs.types[offer.egg]
	return t and t.theme or nil
end

local function hatchSecondsOf(offer: any): number?
	if type(offer.hatchSeconds) == "number" then
		return offer.hatchSeconds
	end
	local t = offer.egg and Eggs.types[offer.egg]
	return t and t.hatchSeconds or nil
end

-- the egg's own name ("Classic Suburban egg"), the same words the storefront plates and Inventory use
local function eggName(offer: any?, fam: string): string
	if offer and type(offer.name) == "string" and offer.name ~= "" and offer.name ~= "Egg" then
		return offer.name
	end
	local egg = offer and offer.egg
	if type(egg) == "string" and egg ~= "" and type(Eggs.nameOf) == "function" then
		return Eggs.nameOf(egg)
	end
	return UI.eggName(egg, fam)
end

local function themeWord(theme: string?): string
	if theme == nil then
		return ""
	end
	return if type(Buildings.themeName) == "function" then Buildings.themeName(theme) else UI.themeWord(theme)
end

-- PURE-ish: why Buy would fail right now, as (code?, words?). Comfort M1: State.reasonFor("BuyEgg") (Shop.canBuy's
-- order; the same words a server refusal of that code shows, e.g. "Need 120 more coins, about 3 min"). The server decides.
function ShopPanel.reason(s: any, offer: any?): (string?, string?)
	return State.reasonFor("BuyEgg", { state = s, offer = offer })
end

-- stock state (structure: the row's look and stock glyph) and the stock words (live: "n left")
local function stockState(offer: any?): string
	if offer and offer.state == "locked" then
		return offer.state -- M13 B41 (D1): said by the padlock and the words in the Buy place
	end
	if not offer or offer.inStock == false then
		return "out"
	end
	if (offer.left or 0) <= 0 then
		return "sold"
	end
	return "in"
end

-- stock cue: a glyph that always draws (clock / cross / egg) + the words; never colour alone. Out for this 5-minute
-- window reads "Out for now" (comfort R5 / R6: never "Not today"); the row says it once, here.
local function stockCue(offer: any?): (string, string)
	local st = stockState(offer)
	if st == "locked" then
		return "lock", "Locked"
	elseif st == "out" then
		return "clock", "Out for now"
	elseif st == "sold" then
		return "cross", "Sold out"
	end
	return "egg", offer.left .. " left"
end

-- glyphs and pictures -------------------------------------------------------------------------------------------------
-- theme glyphs drawn from rectangles: pieces {w, h, x, y, rotation?} in fractions of size (centre-anchored); a dark copy
-- grown by the outline first, then the fill, so the pieces read as one outlined silhouette (same idea as UI.shape)
local GLYPH_PIECES: { [string]: { { number } } } = {
	slab = { { 0.8, 0.36, 0.5, 0.68 }, { 0.94, 0.1, 0.5, 0.46 }, { 0.36, 0.2, 0.64, 0.33 } }, -- flat modern box + roof slab
	neon = { { 0.32, 0.8, 0.42, 0.55 }, { 0.16, 0.36, 0.7, 0.42 }, { 0.05, 0.22, 0.42, 0.06 } }, -- tower, blade sign, antenna
	turret = { { 0.5, 0.42, 0.38, 0.72 }, { 0.36, 0.36, 0.38, 0.48, 45 }, { 0.22, 0.66, 0.76, 0.62 }, { 0.2, 0.2, 0.76, 0.26, 45 } },
	deco = { { 0.84, 0.28, 0.5, 0.82 }, { 0.58, 0.26, 0.5, 0.58 }, { 0.34, 0.24, 0.5, 0.36 }, { 0.08, 0.2, 0.5, 0.15 } }, -- setbacks
	castle = { { 0.76, 0.42, 0.5, 0.74 }, { 0.22, 0.66, 0.16, 0.6 }, { 0.22, 0.66, 0.84, 0.6 }, { 0.14, 0.12, 0.38, 0.48 }, { 0.14, 0.12, 0.62, 0.48 } },
	pagoda = { { 0.34, 0.8, 0.5, 0.52 }, { 0.62, 0.1, 0.5, 0.26 }, { 0.8, 0.1, 0.5, 0.52 }, { 0.96, 0.1, 0.5, 0.8 } },
	factory = { { 0.84, 0.44, 0.5, 0.72 }, { 0.16, 0.72, 0.8, 0.42 }, { 0.22, 0.22, 0.24, 0.48, 45 }, { 0.22, 0.22, 0.5, 0.48, 45 } }, -- sawtooth + stack
	lock = { { 0.72, 0.5, 0.5, 0.7 }, { 0.12, 0.36, 0.3, 0.34 }, { 0.12, 0.36, 0.7, 0.34 }, { 0.52, 0.12, 0.5, 0.16 } }, -- M13 B41: padlock (body + shackle)
}

local function drawnGlyph(kind: string, size: number, color: Color3): GuiObject
	local pieces = GLYPH_PIECES[kind]
	if not pieces then
		if kind == "cottage" then
			return UI.shape("cottage", size, color)
		end
		return UI.shape("egg", size, color)
	end
	local holder = UI.new("Frame", { Name = "Glyph_" .. kind, BackgroundTransparency = 1, Size = UDim2.fromOffset(size, size) })
	local o = math.max(1.5, size / 14)
	for pass = 1, 2 do
		for _, p in pieces do
			local grow = if pass == 1 then 2 * o else 0
			UI.new("Frame", {
				Name = if pass == 1 then "Outline" else "Fill",
				BackgroundColor3 = if pass == 1 then UI.LINE else color,
				BorderSizePixel = 0,
				AnchorPoint = Vector2.new(0.5, 0.5),
				Position = UDim2.fromScale(p[3], p[4]),
				Size = UDim2.fromOffset(p[1] * size + grow, p[2] * size + grow),
				Rotation = p[5] or 0,
				ZIndex = pass,
				Parent = holder,
			})
		end
	end
	return holder
end

local function themeColor(theme: string?): Color3
	local st = THEME_STYLE[theme or ""]
	return if st then st.color else Color3.fromRGB(255, 241, 214)
end

local function themeGlyph(theme: string?, size: number): GuiObject
	local st = THEME_STYLE[theme or ""]
	return drawnGlyph(if st then st.glyph else "egg", size, themeColor(theme))
end

-- Worker 04's src/client/Preview.luau (being written in parallel): used only if it exists at runtime and exposes
-- Preview.egg(eggType, size) -> GuiObject. Looked up again until found; a module that fails to load is not retried.
local previewMod: any = nil
local previewBroken = false
local function preview(): any
	if previewMod or previewBroken then
		return previewMod
	end
	local m = Client:FindFirstChild("Preview")
	if not (m and m:IsA("ModuleScript")) then
		return nil
	end
	local ok, mod = pcall(require, m)
	if ok and type(mod) == "table" and type(mod.egg) == "function" then
		previewMod = mod
	else
		previewBroken = true
		warn("[HAC] ShopPanel: Preview module unusable (" .. tostring(mod) .. "); using the egg glyph")
	end
	return previewMod
end

-- the row's egg: the real egg model (Preview.egg) when available, else the egg glyph tinted in the theme colour
-- (image AND its drawn fallback, docs/UI_TRACE.md "ShopPanel 483-490"); greyed rows fade either way
local function eggPicture(eggType: any, theme: string?, size: number, greyed: boolean): GuiObject
	local mod = preview()
	if mod and type(eggType) == "string" then
		local ok, g = pcall(mod.egg, eggType, size)
		if ok and typeof(g) == "Instance" and g:IsA("GuiObject") then
			cost.previewsCreated += 1 -- comfort F1: once per row lifetime, never on a tick
			cost.previewsLifetime += 1
			g.Name = "EggPicture"
			g.Size = UDim2.fromOffset(size, size)
			if greyed then
				if g:IsA("ViewportFrame") then
					g.ImageTransparency = 0.45
					g.ImageColor3 = Color3.fromRGB(190, 190, 196)
				elseif g:IsA("ImageLabel") then
					g.ImageTransparency = 0.45
				end
			end
			return g
		end
	end
	local tint = themeColor(theme)
	if greyed then
		tint = tint:Lerp(GREY_TINT, 0.5)
	end
	local egg = UI.icon("egg", size)
	egg.Name = "EggPicture"
	local img = egg:FindFirstChild("Image")
	if img and img:IsA("ImageLabel") then
		img.ImageColor3 = tint
	end
	local fb = egg:FindFirstChild("Fallback")
	if fb then
		for _, d in fb:GetDescendants() do
			if d.Name == "Egg" and d:IsA("Frame") then
				d.BackgroundColor3 = tint
			end
		end
	end
	return egg
end

-- the theme's top building in a ViewportFrame: a dark silhouette until owned, in colour once owned. Falls back to a
-- plain house glyph when the model is not in Assets (yet).
local function buildingPicture(id: string?, size: number, silhouette: boolean): GuiObject
	local assets = HAC:FindFirstChild("Assets")
	local folder = assets and assets:FindFirstChild("Buildings")
	local src = id and folder and folder:FindFirstChild(id)
	if not (src and src:IsA("Model")) then
		return UI.shape("cottage", size, if silhouette then Color3.fromRGB(40, 44, 60) else UI.familyColor("amber"))
	end
	local vp = UI.new("ViewportFrame", { Name = "Picture", BackgroundTransparency = 1, Size = UDim2.fromOffset(size, size) })
	cost.previewsCreated += 1 -- comfort F1: once per row lifetime, never on a tick
	cost.previewsLifetime += 1
	local ok = pcall(function()
		local m = src:Clone()
		for _, d in m:GetDescendants() do
			if d:IsA("BasePart") then
				d.Anchored = true
				if d.Name == "Root" or d.Name == "CollisionBox" then
					d.Transparency = 1
				end
				if silhouette then
					d.Color = Color3.fromRGB(36, 40, 56)
					d.Material = Enum.Material.SmoothPlastic
					if d:IsA("MeshPart") then
						pcall(function()
							(d :: any).TextureID = ""
						end)
					end
				end
			elseif d:IsA("Decal") or d:IsA("Texture") or d:IsA("SurfaceAppearance") then
				if silhouette then
					d:Destroy()
				end
			elseif d:IsA("Light") or d:IsA("ParticleEmitter") or d:IsA("Beam") or d:IsA("Script") or d:IsA("LocalScript") then
				d:Destroy()
			end
		end
		m.Parent = vp
		local cf, ext = m:GetBoundingBox()
		local cam = Instance.new("Camera")
		cam.FieldOfView = 30
		local dist = math.max(ext.X, ext.Y, ext.Z) / (2 * math.tan(math.rad(15))) * 1.05 + 2
		cam.CFrame = CFrame.lookAt(cf.Position + Vector3.new(0.75, 0.55, 1).Unit * dist, cf.Position)
		cam.Parent = vp
		vp.CurrentCamera = cam
		if silhouette then
			vp.Ambient = Color3.new(0, 0, 0)
			vp.LightColor = Color3.new(0, 0, 0)
			vp.ImageColor3 = Color3.fromRGB(70, 76, 96)
		else
			vp.Ambient = Color3.fromRGB(190, 190, 190)
			vp.LightColor = Color3.new(1, 1, 1)
		end
	end)
	if not ok then
		vp:Destroy()
		return UI.shape("cottage", size, Color3.fromRGB(40, 44, 60))
	end
	return vp
end

-- build ------------------------------------------------------------------------------------------------------------
local function build()
	local portrait = UI.isPortrait()
	-- M14 P3 C2: a seller whose rows are all priced in gems (Premium: Void; Santa: Christmas) shows the GEM balance in
	-- the header chip instead of coins
	local gemSeller = false
	for _, o in offerList(State.state) do
		gemSeller = State.isGemRow(o)
		if not gemSeller then
			break
		end
	end
	if kit and kit.portrait == portrait and kit.vendor == vendor and kit.walletGems == gemSeller then
		return
	end
	if kit then
		kit.Root:Destroy()
	end
	local w, h = if portrait then 366 else 640, if portrait then 640 else 340
	kit = host.makeKit("Shop", w, h)
	kit.portrait = portrait
	kit.vendor = vendor
	kit.setOffset(host.modalOffset(h))
	local panel = host.panel(kit, VENDOR_TITLE[vendor or ""] or "Egg Shop", "pink", w, h)
	kit.panel = panel
	-- The pack's fitTitle subtracts the Tools' ABSOLUTE width (UIScale'd) from a design-px size, so with the wallet and
	-- timer in the header the title got a negative width at HUD scale > 1 and "Egg Shop" vanished. Keep it >= 200 px
	-- (the header has ~220 design px free left of the tools in landscape; M12 B34: 200 so "Standard Eggs" / "Premium Eggs" fit, was 120).
	local title = panel.Title or (panel.Head and panel.Head:FindFirstChild("Title"))
	if title and title:IsA("GuiObject") then
		UI.new("UISizeConstraint", { MinSize = Vector2.new(200, 0), Parent = title })
	end
	local bodyW = panel.BodyWidth or (w - 40)
	kit.bodyW = bodyW - 10 -- room for the rows' scroll bar (the list scrolls once the rows outgrow it)
	local top
	if portrait then
		-- portrait: no room in the header; wallet + timer sit on the first body line
		top = UI.new("Frame", { Name = "TopLine", BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 52), Parent = panel.Body })
	end
	-- read-only chips, one label each: the wallet always shows a gold coin (pack image or the drawn coin)
	kit.walletGems = gemSeller
	kit.wallet = UI.chip({ text = "0", icon = if gemSeller then "gem" else "coin", family = "slate", width = 112, parent = top or panel.Tools, name = if gemSeller then "GemWallet" else "Wallet", layoutOrder = 1 })
	kit.timer = UI.chip({ text = "Restock in 0:00", icon = "clock", family = "slate", width = 170, parent = top or panel.Tools, name = "Timer", layoutOrder = 2 })
	if portrait then
		kit.timer.Root.AnchorPoint = Vector2.new(1, 0)
		kit.timer.Root.Position = UDim2.new(1, 0, 0, 0)
	end
	local rowsY = if portrait then 60 else 0
	local rowH = if portrait then 212 else 100
	local gap = if portrait then 8 else 6
	local listH = if portrait then 470 else 206
	kit.rows = UI.new("ScrollingFrame", { Name = "Rows", BackgroundTransparency = 1, BorderSizePixel = 0, Position = UDim2.fromOffset(0, rowsY),
		Size = UDim2.new(1, 0, 0, listH), CanvasSize = UDim2.new(), AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollingDirection = Enum.ScrollingDirection.Y, ScrollBarThickness = 8, ScrollBarImageTransparency = 0.3, Parent = panel.Body })
	UI.new("UIListLayout", { Padding = UDim.new(0, gap), SortOrder = Enum.SortOrder.LayoutOrder, Parent = kit.rows })
	-- M13P3 B71: the Charter strip above the rows while a next Charter exists ("Charter 1: 2.5K coins" + Open); its second
	-- line is M13 B41's all-locked line when every row of this seller is locked
	kit.strip = UI.new("Frame", { Name = "CharterStrip", BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.6, LayoutOrder = 0, Visible = false,
		Size = UDim2.fromOffset(kit.bodyW, 56), Parent = kit.rows })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 10), Parent = kit.strip })
	kit.stripText = UI.label("", 17, { Name = "StripText", Position = UDim2.fromOffset(10, 4), Size = UDim2.new(1, -140, 0, 24),
		TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = Color3.fromRGB(255, 236, 160), Parent = kit.strip })
	-- U1 (Q5a N2): portrait's line is 160 px wide, too narrow for "Opens new eggs and a city wall." at 13 px, and its second
	-- line was cut off: portrait gives it room for two 13 px lines (26 px) inside the 56 px strip. Landscape is unchanged.
	kit.allLocked = UI.label("", 13, { Name = "AllLocked", Position = UDim2.fromOffset(10, if portrait then 26 else 28), Size = UDim2.new(1, -140, 0, if portrait then 29 else 22),
		TextXAlignment = Enum.TextXAlignment.Left, TextWrapped = true, Parent = kit.strip })
	local sbox = UI.new("Frame", { Name = "CharterBox", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, -6, 0.5, 0),
		Size = UDim2.fromOffset(120, 52), Parent = kit.strip })
	UI.button({ text = "Open", family = "amber", width = 120, shine = false, parent = sbox, name = "CharterOpen", target = "shop_charter",
		debounce = 0.3, onClick = function()
			ShopPanel.openCharter()
		end })
	kit.rowH = rowH
	-- the Odds view: the same area as the rows, shown instead of them
	kit.odds = UI.new("Frame", { Name = "OddsView", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.2, Position = UDim2.fromOffset(0, rowsY),
		Size = UDim2.new(1, 0, 0, listH), Visible = false, Parent = panel.Body })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = kit.odds })
	kit.listH = listH
	local fy = rowsY + listH + 4
	kit.footer = UI.label("Eggs go to your Inventory. Warm them in a cradle.", 14, { Name = "Footer", Position = UDim2.fromOffset(0, fy), Size = UDim2.new(1, 0, 0, if portrait then 40 else 20), TextWrapped = true, Parent = panel.Body })
	rowObjs = {} -- the old kit's rows went with its Root
	oddsKey = ""
end

-- A fast double / triple tap must stay ONE purchase. The button is disabled only while the request is out, and on a
-- local server the reply comes back in a few ms, so a second tap 60 ms later bought again (seen in Studio with real
-- clicks). Taps within BUY_COOLDOWN of the last reply are ignored; a deliberate second buy works after it.
local BUY_COOLDOWN = 0.6
local lastReplyAt = -math.huge
ShopPanel.ignoredTaps = 0

-- the BuyEgg payload for a row (the panel's Buy and the Studio hook "shopBuy" send exactly this). `key` is the row
-- (Suburban pass); `family` the same value under its old name (older servers read only that). M14 P3 C2: a gem row
-- also carries its gem price in `gems` (the server compares that one for a gem row and ignores `price`).
function ShopPanel.buyPayload(offer: any, nonce: string): any
	local fam = keyOf(offer)
	local payload = { key = fam, family = fam, price = offer.price, nonce = nonce }
	if State.isGemRow(offer) then
		payload.gems = offer.price
	end
	return payload
end

local function buy(fam: string)
	local s = State.state
	local offer = offersByFamily(s)[fam]
	if pending or not offer then
		return
	end
	if os.clock() - lastReplyAt < BUY_COOLDOWN then
		ShopPanel.ignoredTaps += 1
		return
	end
	local code = ShopPanel.reason(s, offer)
	if code then
		return -- the button is disabled; nothing is sent (a tap on it shows the reason: tapOff)
	end
	-- ONE nonce for this tap (comfort M1): State.request re-sends this same nonce on every retry, and a lost reply
	-- settles from the state ("Checking...") before `pending` clears, so a second tap is a new purchase only after the
	-- first one has settled
	pending = { family = fam, nonce = State.newNonce(), checking = false } -- fix pass B: "<seq>:<guid>"
	ShopPanel.refresh()
	-- `key` is the row (Suburban pass); `family` is the same value under its old name (older servers read only that)
	local payload = ShopPanel.buyPayload(offer, pending.nonce)
	local seller = SellerEvents.ticket(vendor) -- M14 P5 CM1 r2: the seller as the request is SENT (the panel may move on)
	local reply = State.request("BuyEgg", payload, "buy")
	ShopPanel.lastReply = reply
	lastReplyAt = os.clock()
	pending = nil
	if reply.ok then
		ShopPanel.buys += 1
		seller.purchase() -- M14 P5 CM1: this seller's thank-you (Santa's is his own new-egg check)
		rowMsg[fam] = nil
		footerMsg = { text = eggName(offersByFamily(State.state)[fam], fam) .. " in your Inventory! Warm it in a cradle", untilAt = os.clock() + 8 }
		if host and host.toast then
			host.toast("Egg in your Inventory! Warm it in a cradle", 3)
		end
		ShopPanel.accent(fam)
	elseif reply.err == "price_changed" then
		local fresh = offersByFamily(State.state)[fam]
		local unit = if State.isGemRow(fresh) then " gems" else "" -- M14 P3 C2: a gem row's price says gems
		rowMsg[fam] = { text = if fresh then "Price is now " .. UI.priceNumber(fresh.price) .. unit .. ". " .. UI.verb() .. " Buy again" else "Price changed. Look again", untilAt = os.clock() + 8 }
	elseif reply.err == "not_enough_gems" then
		seller.refused(reply.err) -- M14 P5 CM1: this seller's shrug
		-- M14 P3 C2 (contract 4.1.5): where gems come from, in the panel (the server's need words on the row as well)
		rowMsg[fam] = { text = State.message(reply) or State.friendly("not_enough_gems"), untilAt = os.clock() + 6 }
		ShopPanel.openGemsCard(fam)
	else
		-- every refusal has words (server amounts: "Need 94 more coins"); only the player's own double tap is silent
		-- M13 B41: `locked` names the row's Charter from the offer ("Opens after Charter 2")
		seller.refused(reply.err) -- M14 P5 CM1: only not_enough_coins / _gems make a shrug
		local words = if reply.err == "locked" then State.lockedWords(offer.unlock) else State.message(reply)
		if words then
			rowMsg[fam] = { text = words, untilAt = os.clock() + 6 }
			if host and host.toast then
				host.toast(words, 3)
			end
		end
	end
	ShopPanel.refresh()
end

-- A tap on a greyed Buy says why (comfort M1, R4): the same words as the row / a server refusal. While this row's buy
-- is out it says "Buying..." / "Checking..." instead; nothing is ever sent from here.
ShopPanel.greyTaps = 0
local function tapOff(fam: string)
	ShopPanel.greyTaps += 1
	local words: string?
	if pending ~= nil and pending.family == fam then
		words = if pending.checking then State.CHECKING_WORDS else "Buying..."
	else
		local s = State.state
		local code, why = State.reasonFor("BuyEgg", { state = s, offer = offersByFamily(s)[fam], pending = pending ~= nil, key = "buy" })
		words = why
		SellerEvents.refused(vendor, code) -- M14 P5 CM1: a tap on a Buy greyed for coins / gems = this seller's shrug
		if code == "not_enough_gems" then
			-- M14 P3 C2 (contract 4.1.5): a greyed gem Buy opens the "where gems come from" card (no toast over it)
			ShopPanel.lastGreyWords = words
			rowMsg[fam] = { text = words, untilAt = os.clock() + 4 }
			ShopPanel.openGemsCard(fam)
			return
		end
	end
	if not words then
		return
	end
	ShopPanel.lastGreyWords = words
	rowMsg[fam] = { text = words, untilAt = os.clock() + 4 }
	if host and host.toast then
		host.toast(words, 3)
	end
	ShopPanel.refresh()
end

ShopPanel.tapOff = tapOff -- M14 P5 CM1: the greyed Buy's own handler (Studio QA hook "shopTapOff" calls exactly this)

-- a lost BuyEgg reply is being settled from the state: the pending row reads "Checking..."
State.checking:Connect(function(action: string, _key: string, on: boolean)
	if action == "BuyEgg" and pending ~= nil then
		pending.checking = on
		ShopPanel.refresh()
	end
end)

-- one small accent on a good buy: 6 stars out of the row's Buy button (reduced motion: one static star) + wish_claim
function ShopPanel.accent(fam: string)
	if host and host.sfx then
		host.sfx("wish_claim")
	end
	local row = kit and kit.rows:FindFirstChild("Row_" .. fam)
	local btn = row and row:FindFirstChild("BuyBox", true)
	if not (btn and btn:IsA("GuiObject") and btn.AbsoluteSize.X > 0) then
		return
	end
	local inner = kit.Inner
	local sc = math.max(0.01, UI.scale())
	local p = (btn.AbsolutePosition + btn.AbsoluteSize / 2 - inner.AbsolutePosition) / sc
	local amber = UI.familyColor("amber")
	if UI.Motion.reduced then
		local st = UI.shape("star", 28, amber)
		st.AnchorPoint = Vector2.new(0.5, 0.5)
		st.Position = UDim2.fromOffset(p.X, p.Y)
		st.ZIndex = 60
		st.Parent = inner
		task.delay(0.5, function()
			st:Destroy()
		end)
		return
	end
	local info = TweenInfo.new(0.45, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	for k = 1, 6 do
		local a = (k - 1) / 6 * math.pi * 2
		local st = UI.shape("star", 18, amber)
		st.AnchorPoint = Vector2.new(0.5, 0.5)
		st.Position = UDim2.fromOffset(p.X, p.Y)
		st.ZIndex = 60
		st.Parent = inner
		TweenService:Create(st, info, { Position = UDim2.fromOffset(p.X + math.cos(a) * 44, p.Y + math.sin(a) * 44), Size = UDim2.fromOffset(4, 4) }):Play()
		task.delay(0.5, function()
			st:Destroy()
		end)
	end
end

-- one row -------------------------------------------------------------------------------------------------------------
local GREY = Color3.fromRGB(170, 170, 178)

local function label(parent: Instance, name: string, text: string, size: number, x: number, y: number, w: number, h: number, props: any?): TextLabel
	local l = UI.label(text, size, { Name = name, Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(w, h), TextXAlignment = Enum.TextXAlignment.Left, Parent = parent })
	l.TextTruncate = Enum.TextTruncate.AtEnd
	if props then
		for k, v in props do
			(l :: any)[k] = v
		end
	end
	return l
end

-- write only when different (comfort F1: an unchanged tick touches no instance)
local function setText(l: any, text: string)
	if l and l.Text ~= text then
		l.Text = text
	end
end

local function setColor(l: any, c: Color3)
	if l and l.TextColor3 ~= c then
		l.TextColor3 = c
	end
end

-- the theme's top building and whether the player owns it (owned is STRUCTURE: the preview is a silhouette until then)
local function topOf(offer: any): (any, boolean, string?)
	local topId = offer.topBuilding
	local owned, topName = false, nil
	if type(offer.odds) == "table" and type(offer.odds.byBuilding) == "table" then
		for _, b in offer.odds.byBuilding do
			if b.id == topId then
				owned = b.owned == true
				topName = b.name
			end
		end
	end
	return topId, owned, topName
end

-- the strip's two lines (LIVE values: collection count, stamps). Each is a list of wordings, longest first: a line that
-- does not fit at its size is shortened, never drawn under the 12 px floor (comfort F1; was stepped down to 10 px)
local function towardLines(offer: any): ({ string }, { string })
	local _, _, topName = topOf(offer)
	local name = if type(topName) == "string" then topName else nil
	local col = offer.collection
	local count = if type(col) == "table" and type(col.have) == "number" and type(col.total) == "number" then col.have .. "/" .. col.total else nil
	local head = if name then "Work toward " .. name else "Work toward this set"
	local l1 = {}
	if count then
		table.insert(l1, head .. "  ·  " .. count .. " collected")
		if name then
			table.insert(l1, name .. "  ·  " .. count .. " collected")
			table.insert(l1, name .. "  ·  " .. count)
		end
		table.insert(l1, count .. " collected")
	else
		table.insert(l1, head)
		if name then
			table.insert(l1, name)
		end
	end
	local l2 = {}
	local st = offer.stamps
	if type(st) == "table" then
		if type(st.pick) == "table" and type(st.pick.cost) == "number" then
			-- the stamps guarantee counted in eggs (Fable ruling): "About 13 more eggs, then pick any Legendary"
			local eggs = st.pick.eggs
			local tier = if type(st.pick.rarity) == "string" then st.pick.rarity else "missing building"
			if type(eggs) == "number" and eggs > 0 then
				local word = if eggs == 1 then " more egg" else " more eggs"
				table.insert(l2, "About " .. eggs .. word .. ", then pick any " .. tier)
				table.insert(l2, "About " .. eggs .. word .. " to pick any " .. tier)
				table.insert(l2, tier .. " pick in " .. eggs .. (if eggs == 1 then " egg" else " eggs"))
			elseif eggs == 0 or (st.have or 0) >= st.pick.cost then
				table.insert(l2, "Stamps ready: pick any " .. tier)
				table.insert(l2, "Pick any " .. tier .. " now")
			else
				table.insert(l2, math.min(st.have or 0, st.pick.cost) .. "/" .. st.pick.cost .. " stamps to a pick")
			end
		elseif type(col) == "table" and col.have == col.total and (col.total or 0) > 0 then
			table.insert(l2, "Set complete!")
		end
	end
	if #l2 == 0 then
		table.insert(l2, "")
	end
	return l1, l2
end

-- QA 22: the lines get the row's free width. First wording that fits at `size`, else at 12 px; else the shortest one
-- at 12 px (cut at the end). Measured only when the wording changes, not on every tick.
local function fitLine(r: any, lbl: TextLabel, cands: { string }, size: number, w: number)
	local key = table.concat(cands, "\n")
	if r.fit[lbl] == key then
		return
	end
	r.fit[lbl] = key
	for _, text in cands do
		for _, sz in { size, 12 } do
			if UI.textWidth(text, sz) <= w then
				lbl.TextSize = sz
				lbl.Text = text
				return
			end
		end
	end
	lbl.TextSize = 12
	lbl.Text = cands[#cands]
end

-- "working toward": the top building (silhouette until owned) + "n/N collected" + the stamps line. Built once per row;
-- the two lines are written by updateRow (r.toward / r.stamps)
local function towardStrip(r: any, offer: any, w: number, greyed: boolean): Frame
	local f = UI.new("Frame", { Name = "Toward", BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.75, Size = UDim2.fromOffset(w, 34) })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 8), Parent = f })
	local topId, owned = topOf(offer)
	local pic = buildingPicture(topId, 30, not owned)
	pic.Position = UDim2.fromOffset(3, 2)
	pic.Parent = f
	local color = if greyed then GREY else Color3.fromRGB(255, 236, 170)
	r.toward = label(f, "TowardText", "", 13, 38, 1, w - 42, 16, { TextColor3 = color })
	r.stamps = label(f, "StampsText", "", 12, 38, 17, w - 42, 16, { TextColor3 = color })
	r.stripTextW = w - 46
	return f
end

-- the row's STRUCTURE (comfort F1): only what changes the instances. Prices, "Need N coins", stock left, the hatch line,
-- the strip lines and the Buy state are live values and are NOT in here.
local function structKey(offer: any): string
	local _, owned = topOf(offer)
	local celestial = offer.hasCelestial == true or (offer.hasCelestial == nil and offer.topRarity == "Celestial")
	return table.concat({ keyOf(offer), tostring(offer.egg), tostring(themeOf(offer)), stockState(offer), tostring(celestial),
		tostring(offer.topRarity), tostring(offer.topBuilding), tostring(owned), tostring(offer.cheapest == true),
		tostring(kit and kit.portrait), tostring(offer.unlock), tostring(offer.currency) }, "|") -- M14 P3 C2: the price unit
end

-- a padlock + words in the Buy place (M13 B41 locked rows)
local function lockBox(plate: Instance, text: string, by: number): Frame
	local lbox = UI.new("Frame", { Name = "LockedBox", BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.6, AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -6, 0, by), Size = UDim2.fromOffset(106, 52), Parent = plate })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 10), Parent = lbox })
	local pad = drawnGlyph("lock", 22, Color3.fromRGB(255, 236, 160))
	pad.Position = UDim2.fromOffset(4, 15)
	pad.Parent = lbox
	local words = UI.label(text, 13, { Name = "Words", Position = UDim2.fromOffset(28, 2), Size = UDim2.fromOffset(76, 48),
		TextWrapped = true, Parent = lbox })
	words.TextColor3 = Color3.fromRGB(255, 236, 160)
	return lbox
end

-- M13P3 B71 / M14 M1: the Rebirth menu (CharterPanel), from the shop (strip's Open, a locked row's padlock)
-- M14 Part 3 C2: the odds per rarity of a row as one band ("Odds:" then shape + "Legendary 66%" per rarity, the server's
-- own percent words); entries flow onto a second line when the row is narrow (portrait). nil when the row has no odds.
local ODDS_LINE_H = 20
local function oddsBand(offer: any, w: number, textCol: Color3): Frame?
	local list = type(offer.odds) == "table" and type(offer.odds.byRarity) == "table" and offer.odds.byRarity or nil
	if not list or #list == 0 then
		return nil
	end
	local band = UI.new("Frame", { Name = "OddsBand", BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.7, Size = UDim2.fromOffset(w, ODDS_LINE_H + 4) })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 8), Parent = band })
	local gold = if textCol == GREY then GREY else Color3.fromRGB(255, 236, 160)
	local head = "Odds:"
	local x, line = 6, 0
	local hw = UI.textWidth(head, 13) + 2
	local l = UI.label(head, 13, { Name = "OddsHead", Position = UDim2.fromOffset(x, 2), Size = UDim2.fromOffset(hw, ODDS_LINE_H), TextXAlignment = Enum.TextXAlignment.Left, Parent = band })
	l.TextColor3 = gold
	x += hw + 6
	local words = {}
	for i, e in list do
		if type(e) == "table" and type(e.rarity) == "string" then
			local pct = if type(e.text) == "string" then e.text else tostring(e.percent) .. "%"
			local text = e.rarity .. " " .. pct
			local tw = UI.textWidth(text, 13) + 2
			if x + 18 + tw > w - 4 and x > hw + 12 then
				line += 1
				x = hw + 12 -- continuation lines line up under the first entry
			end
			local y = 2 + line * ODDS_LINE_H
			local r = UI.RARITY[e.rarity] or UI.RARITY.Common
			local sh = UI.shape(r.shape, 15, UI.familyColor(r.color))
			sh.Name = "Shape" .. i
			sh.Position = UDim2.fromOffset(x, y + 2)
			sh.Parent = band
			UI.label(text, 13, { Name = "Rarity" .. i, Position = UDim2.fromOffset(x + 18, y), Size = UDim2.fromOffset(tw, ODDS_LINE_H),
				TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = textCol, Parent = band })
			x += 18 + tw + 10
			table.insert(words, text)
		end
	end
	band.Size = UDim2.fromOffset(w, (line + 1) * ODDS_LINE_H + 4)
	band:SetAttribute("Words", table.concat(words, " | "))
	return band
end

function ShopPanel.openCharter()
	ShopPanel.close()
	CharterPanel.open()
end

-- M13P3 B71: a press on a locked row's padlock box: its Charter is the next one -> the Charter panel; else its words
function ShopPanel.lockTap(fam: string)
	local s = State.state
	local offer = offersByFamily(s)[fam]
	local p = type(s) == "table" and s.charter or nil
	if offer and type(p) == "table" and p.next ~= nil and offer.unlock == p.next then
		ShopPanel.openCharter()
	elseif offer and host and host.toast then
		host.toast(State.lockedWords(offer.unlock), 3)
	end
end

-- build a row's instances ONCE (structure only); updateRow writes its live values. Returns the row object.
local function buildRow(order: number, offer: any): any
	local portrait = kit.portrait
	local fam = keyOf(offer)
	local theme = themeOf(offer)
	local rowW, rowH = kit.bodyW, kit.rowH
	local locked = offer.state == "locked" -- M13 B41 (D1): greyed like "Out for now", padlock + words instead of Buy
	local notToday = offer.inStock == false or locked
	local r: any = { fam = fam, fit = {}, locked = locked }
	local plate = UI.new("Frame", { Name = "Row_" .. fam, BackgroundColor3 = UI.LINE, BackgroundTransparency = if notToday then 0.6 else 0.35, Size = UDim2.fromOffset(rowW, rowH), LayoutOrder = order })
	r.plate = plate
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = plate })
	plate:SetAttribute("ShopKey", fam)
	plate:SetAttribute("State", offer.state or (if notToday then "not_this_time" else "in_stock"))
	local textCol = if notToday then GREY else Color3.new(1, 1, 1)
	r.textCol = textCol
	-- egg picture (Preview.egg or the tinted egg glyph: ruling R3, rows differ at a glance) + theme glyph
	local egg = eggPicture(offer.egg, theme, 40, notToday)
	egg.Position = UDim2.fromOffset(8, 6)
	egg.Parent = plate
	local glyph = themeGlyph(theme, 22)
	glyph.Position = UDim2.fromOffset(30, 26)
	UI.raiseZ(glyph, 3)
	glyph.Parent = plate
	-- Celestial mark (rows whose egg can hatch one; never rows 1-3): sunburst badge on the egg + a row outline in the
	-- Celestial colour; the words "Up to Celestial" on line 2 carry it without colour
	local celestial = offer.hasCelestial == true or (offer.hasCelestial == nil and offer.topRarity == "Celestial")
	plate:SetAttribute("HasCelestial", celestial)
	if celestial then
		-- QA 22 bug 7: the sunburst shows once, in the "Up to Celestial" cue on line 2 (no second badge on the egg)
		UI.new("UIStroke", { Name = "CelestialEdge", Thickness = 2, Color = CELESTIAL_COLOR, Transparency = if notToday then 0.5 else 0,
			ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = plate })
	end
	-- name + theme word
	local infoW = if portrait then rowW - 66 else 250
	label(plate, "Name", eggName(offer, fam), 17, 58, 2, infoW, 22, { TextColor3 = textCol })
	-- line 2: top rarity cue (shape + word) and the hatch time
	local rf, rw = UI.rarityInline(offer.topRarity or "Common", 16, 13, "Up to ")
	rf.Position = UDim2.fromOffset(58, 25)
	rf.Parent = plate
	r.hatchCol = if notToday then GREY else Color3.fromRGB(255, 236, 160)
	r.hatch = label(plate, "Hatch", "", 13, 58 + rw + 8, 24, math.max(40, infoW - rw - 8), 20, { TextColor3 = r.hatchCol })
	-- line 3: a message or the reason Buy is off (live; updateRow)
	r.sub = label(plate, "Sub", "", 13, 58, 44, infoW, 18, { TextColor3 = textCol })
	-- price (exact, before buying) + "then <next>", and the stock (icon + words, never colour alone)
	local px, py = if portrait then 8 else 316, if portrait then 66 else 2
	-- M14 Part 3 C2: a gem row's price unit is the gem (icon + number; the Buy button carries the gem too)
	local gemRow = State.isGemRow(offer)
	local coin = if gemRow then UI.icon("gem", 22) else UI.coin(22)
	coin.Name = if gemRow then "PriceGem" else "PriceCoin"
	coin.Position = UDim2.fromOffset(px, py + 6)
	coin.Parent = plate
	r.price = label(plate, "Price", "", 20, px + 26, py, 90, 32, { TextColor3 = textCol })
	r.next = label(plate, "Next", "", 13, px + 2, py + 30, 110, 18, { TextColor3 = textCol })
	local sx, sy = if portrait then 132 else 316, if portrait then 72 else 50
	local stockIcon = stockCue(offer) -- the glyph follows the stock state (structure); the words are live
	local si = if locked then drawnGlyph("lock", 18, Color3.fromRGB(255, 236, 160)) else UI.icon(stockIcon, 18)
	si.Position = UDim2.fromOffset(sx, sy + 2)
	si.Parent = plate
	r.stock = label(plate, "Stock", "", 14, sx + 22, sy, 110, 22, { TextColor3 = textCol })
	-- working toward strip
	local stripW = if portrait then rowW - 16 else rowW - 132 -- up to the Odds / Buy column
	local strip = towardStrip(r, offer, stripW, notToday)
	strip.Position = if portrait then UDim2.fromOffset(8, 118) else UDim2.fromOffset(8, 63)
	strip.Parent = plate
	-- M14 Part 4 (K1): the egg's classes ("Homes 7 · Shops 3 · Parks 4" as class icon + count), from the ids of the
	-- server's odds list (structure: same egg, same ids). Portrait: right-aligned in the free band above the strip;
	-- landscape: right end of the strip, whose two lines give up that width (fitLine shortens them).
	do
		local byB = type(offer.odds) == "table" and type(offer.odds.byBuilding) == "table" and offer.odds.byBuilding or {}
		local cls, clsW = UI.classSummary(UI.classCounts(byB), 13, { color = textCol })
		if clsW > 0 then
			if portrait then
				cls.Position = UDim2.fromOffset(rowW - 8 - clsW, 97)
				cls.Parent = plate
			else
				cls.Position = UDim2.fromOffset(stripW - 6 - clsW, 8)
				cls.Parent = strip
				r.stripTextW = math.max(80, r.stripTextW - clsW - 10)
				r.toward.Size = UDim2.fromOffset(r.stripTextW + 4, 16)
				r.stamps.Size = UDim2.fromOffset(r.stripTextW + 4, 16)
			end
			r.classes = cls
		else
			cls:Destroy()
		end
	end
	-- Odds (labelled) + Buy (>= 48 px): green with a coin when it would work; flat slate, no icon, when it would not.
	-- Comfort F1: both buttons are made once and shown / hidden by updateRow, so a tick never replaces the button under
	-- a finger (a Buy held across a tick still buys).
	local by = if portrait then 156 else 2
	if locked then
		-- M13 B41 (D1): no Buy; a padlock + "Opens after Charter N" in its place (Odds below still works); M13P3 B71: the
		-- box is a button (the Charter panel when this row's Charter is next)
		local lbox = lockBox(plate, State.lockedWords(offer.unlock), by)
		UI.new("TextButton", { Name = "LockTap", Text = "", BackgroundTransparency = 1, AutoButtonColor = false, Size = UDim2.fromScale(1, 1), ZIndex = 20,
			Parent = lbox }).MouseButton1Click:Connect(function()
			ShopPanel.lockTap(fam)
		end)
	end
	local box = UI.new("Frame", { Name = "BuyBox", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -6, 0, by), Size = UDim2.fromOffset(106, 52), Visible = not locked, Parent = plate })
	if offer.cheapest then
		UI.tagTarget(box, "shop_buy_Green") -- the old coach target name (Hud), kept for the cheapest row
	end
	-- one word inside + the coin; debounced 0.5 s here, plus `pending` and BUY_COOLDOWN in buy(): a triple tap buys once
	r.buyIconName = if gemRow then "gem" else "coin"
	r.buyOn = UI.button({ text = "Buy", icon = r.buyIconName, family = "green", width = 106, shine = false, parent = box, name = "BuyOn",
		target = if offer.cheapest then "shop_buy_cheapest" else "shop_buy_" .. fam, debounce = 0.5, onClick = function()
			task.spawn(buy, fam)
		end })
	-- "Out for now" is said once, by the stock line; the off button stays "Buy" ("Buying" / "Checking" while this row's
	-- buy is out), which also fits without scaling
	r.buyOff = UI.button({ text = "Buy", family = "slate", width = 106, disabled = true, shine = false, parent = box, name = "BuyOff" })
	r.buyOff.Root.Visible = false
	-- comfort M1: the greyed button still answers a tap with its reason (a clear catcher over it; sends nothing)
	local catcher = UI.new("TextButton", { Name = "BuyOffTap", Text = "", BackgroundTransparency = 1, AutoButtonColor = false,
		Size = UDim2.fromScale(1, 1), ZIndex = 20, Visible = false, Parent = box })
	catcher.MouseButton1Click:Connect(function()
		tapOff(fam)
	end)
	r.catcher = catcher
	local obox = UI.new("Frame", { Name = "OddsBox", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = if portrait then UDim2.new(1, -118, 0, by) else UDim2.new(1, -6, 0, 54), Size = UDim2.fromOffset(if portrait then 96 else 106, 40), Parent = plate })
	UI.button({ text = "Odds", family = "cyan", width = if portrait then 96 else 106, shine = false, parent = obox, name = "OddsButton",
		target = "shop_odds_" .. fam, debounce = 0.3, onClick = function()
			ShopPanel.openOdds(fam)
		end })
	-- M14 Part 3 C2 (contract 4.1.6): a gem row also shows its odds per rarity IN the row, without a tap: one band under
	-- the row, each rarity as the Odds view draws it (rarity shape + word + the server's percent, offer.odds.byRarity).
	-- The Odds button stays on every row (coin rows show their odds there, per rarity and per building).
	if gemRow then
		local band = oddsBand(offer, rowW - 16, textCol)
		if band then
			band.Position = UDim2.fromOffset(8, rowH - 2)
			band.Parent = plate
			plate.Size = UDim2.fromOffset(rowW, rowH + band.Size.Y.Offset + 2)
			r.oddsBand = band
		end
	end
	return r
end

-- write a row's LIVE values in place (comfort F1): Text / TextColor3 / Visible / Name only, and only when they differ
local WARN_COL = Color3.fromRGB(255, 220, 140)
local function updateRow(r: any, offer: any, s: any)
	local fam = r.fam
	local secs = hatchSecondsOf(offer)
	setText(r.hatch, if secs == nil then "" elseif secs <= 0 then "Hatches right away" elseif offer.firstEgg then "First egg " .. UI.hatchWord(secs) else "Hatches in " .. UI.hatchWord(secs))
	-- line 3: a message or the reason Buy is off
	local code, why = ShopPanel.reason(s, offer)
	local msg = rowMsg[fam]
	if msg and os.clock() > msg.untilAt then
		rowMsg[fam] = nil
		msg = nil
	end
	-- QA 22 bug 7: no theme word here (the egg's name already says it); the line only carries a message or a reason
	local short = code == "not_enough_coins" or code == "not_enough_gems" -- M14 P3 C2: a gem row's reason is gems
	local subText = if msg then msg.text elseif short or code == "shelf_full" or code == "limit_reached" then why else ""
	local isWarn = msg ~= nil or short or code == "shelf_full"
	setText(r.sub, subText or "")
	setColor(r.sub, if isWarn then WARN_COL else r.textCol)
	-- M13 B41 (D11): prices round UP (a shown price is never below the real one)
	setText(r.price, if type(offer.price) == "number" then UI.priceNumber(offer.price) else "-")
	setText(r.next, if type(offer.nextPrice) == "number" and offer.nextPrice ~= offer.price then "then " .. UI.priceNumber(offer.nextPrice) else "same next time")
	local _, stockWord = stockCue(offer)
	setText(r.stock, stockWord)
	local l1, l2 = towardLines(offer)
	fitLine(r, r.toward, l1, 13, r.stripTextW)
	fitLine(r, r.stamps, l2, 12, r.stripTextW)
	-- Buy: on (green + coin) / off (slate) / this row's buy out ("Buying" / "Checking")
	local isPending = pending ~= nil and pending.family == fam
	local can = code == nil and pending == nil
	r.buyOn.Root.Visible = can
	r.buyOff.Root.Visible = not can
	r.catcher.Visible = not can
	setText(r.buyOff.Label, if isPending then (if pending.checking then "Checking" else "Buying") else "Buy")
	local offName = if isPending then "BuyPending" else "BuyOff"
	if r.buyOff.Root.Name ~= offName then
		r.buyOff.Root.Name = offName
	end
end

-- the Odds view ---------------------------------------------------------------------------------------------------------
local function clearChildren(f: Instance)
	for _, c in f:GetChildren() do
		if c:IsA("GuiObject") or c:IsA("UIListLayout") then
			c:Destroy()
		end
	end
end

local function rarityShape(rarity: string, size: number): GuiObject
	local r = UI.RARITY[rarity] or UI.RARITY.Common
	return UI.shape(r.shape, size, UI.familyColor(r.color))
end

-- M14 Part 4 (contract 5b): the "By building" list in rarity order (lowest first), then the server's order within a
-- rarity. A fresh list: the server's byBuilding (= Eggs.displayOdds, roll-table order) is never reordered in place.
-- The helper lives in Buildings (shared, pinned by CatalogSpec) so the Book's Odds view sorts the same way (F4).
ShopPanel.sortedByRarity = Buildings.sortedByRarity

local function renderOdds(s: any)
	local offer = oddsFor and offersByFamily(s)[oddsFor]
	local key = tostring(oddsFor) .. "|" .. tostring(offer and offer.egg) .. "|" .. tostring(kit and kit.portrait)
	if offer and type(offer.odds) == "table" then
		for _, b in offer.odds.byBuilding or {} do
			key ..= "|" .. tostring(b.id) .. (if b.owned then "*" else "")
		end
	end
	kit.odds.Visible = oddsFor ~= nil and offer ~= nil
	kit.rows.Visible = not kit.odds.Visible
	if not kit.odds.Visible then
		oddsKey = ""
		return
	end
	if key == oddsKey then
		return
	end
	oddsKey = key
	clearChildren(kit.odds)
	local W = kit.bodyW
	label(kit.odds, "Title", "Odds: " .. eggName(offer, oddsFor :: string), 17, 12, 6, W - 120, 24)
	local back = UI.new("Frame", { Name = "BackBox", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -6, 0, 2), Size = UDim2.fromOffset(96, 44), Parent = kit.odds })
	UI.button({ text = "Back", family = "slate", width = 96, shine = false, parent = back, name = "OddsBack", debounce = 0.3, onClick = function()
		ShopPanel.closeOdds()
	end })
	local list = UI.new("ScrollingFrame", { Name = "OddsList", BackgroundTransparency = 1, BorderSizePixel = 0, Position = UDim2.fromOffset(8, 50),
		Size = UDim2.new(1, -12, 1, -54), CanvasSize = UDim2.new(), AutomaticCanvasSize = Enum.AutomaticSize.Y,
		ScrollingDirection = Enum.ScrollingDirection.Y, ScrollBarThickness = 6, Parent = kit.odds })
	UI.new("UIListLayout", { Padding = UDim.new(0, 2), SortOrder = Enum.SortOrder.LayoutOrder, Parent = list })
	local n = 0
	local function line(text: string, rarity: string?, right: string, bold: boolean, owned: boolean?)
		n += 1
		local f = UI.new("Frame", { Name = "Line" .. n, BackgroundTransparency = 1, Size = UDim2.new(1, -8, 0, if bold then 26 else 24), LayoutOrder = n, Parent = list })
		local x = 0
		if rarity then
			local sh = rarityShape(rarity, 18)
			sh.Position = UDim2.fromOffset(0, 3)
			sh.Parent = f
			x = 24
		end
		label(f, "Text", text, if bold then 15 else 14, x, 0, W - 150 - x, 24)
		if owned then
			local tick = UI.shape("check", 14, Color3.new(1, 1, 1))
			tick.Position = UDim2.fromOffset(W - 140, 5)
			tick.Parent = f
		end
		local r = UI.label(right, if bold then 15 else 14, { Name = "Percent", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -4, 0, 0), Size = UDim2.fromOffset(80, 24), TextXAlignment = Enum.TextXAlignment.Right, Parent = f })
		r.TextColor3 = Color3.fromRGB(255, 236, 160)
	end
	local odds = offer.odds or {}
	line("By rarity", nil, "", true)
	for _, r in odds.byRarity or {} do
		local n = r.count or 0 -- B25: a one-building rarity says "(1 building)" too (it showed no count, Q2 N5)
		line(r.rarity .. (if n > 0 then " (" .. n .. (if n == 1 then " building)" else " buildings)") else ""), r.rarity, r.text or (tostring(r.percent) .. "%"), false)
	end
	line("By building", nil, "", true)
	for _, b in ShopPanel.sortedByRarity(odds.byBuilding or {}) do
		line((b.name or b.id) .. (if b.owned then " (owned)" else ""), b.rarity, b.text or (tostring(b.percent) .. "%"), false, b.owned == true)
	end
	line("Every egg hatches one " .. themeWord(themeOf(offer)) .. " building.", nil, "", false) -- "one": never "a Industrial"
	if offer.hasCelestial == true then
		line("This egg can hatch a Celestial.", "Celestial", "", false)
	end
end

-- M14 Part 3 C2 (contract 4.1.5): the "not enough gems" card, in the rows' place (like the Odds view). It says where
-- gems come from, ONLY from the server's state.gemSources (goals ready now and their gems, the time to the next goal,
-- the next Rebirth and its gems) and the row's gem price vs state.gems. Gems are always earned; never a word about
-- getting them any other way. Built once per open; its words are written in place on every refresh (live countdown).
local gemsFor: string? = nil -- the gem row whose card is open
local GOAL_ICON, TIMER_ICON, REBIRTH_ICON = "check", "clock", "rotate"

-- "Next new goal in about 12 min" from nextGoalAt (server time) and State.now(); never a promise of an exact second
-- (the refill can land a tick later, or find nothing and try again: F2 hand-over 12)
function ShopPanel.nextGoalWords(nextGoalAt: any, nowT: number?): string?
	local at = tonumber(nextGoalAt)
	if not at then
		return nil
	end
	local left = math.max(0, at - (nowT or now()))
	if left <= 0 then
		return "A new goal is on its way"
	elseif left < 60 then
		return "Next new goal in under a minute"
	elseif left > 90 * 60 then
		return "Next new goal in about " .. math.ceil(left / 3600) .. " hours"
	end
	return "Next new goal in about " .. math.ceil(left / 60) .. " min"
end

-- every line of the card from a state and a gem row: { title, need, goals, timer?, rebirth? } (pure: QA reads it)
function ShopPanel.gemsCardWords(s: any, offer: any?): any
	local src = type(s) == "table" and type(s.gemSources) == "table" and s.gemSources or {}
	local have = math.max(0, math.floor(tonumber(type(s) == "table" and s.gems) or 0))
	local price = offer and tonumber(offer.price)
	local out = { title = "Earn more gems" }
	if price then
		out.need = "This egg needs " .. State.groupNumber(price) .. " gems. You have " .. State.groupNumber(have) .. "."
	else
		out.need = "You have " .. State.groupNumber(have) .. (if have == 1 then " gem." else " gems.")
	end
	local ready = math.max(0, math.floor(tonumber(src.goalsReady) or 0))
	local per = math.max(0, math.floor(tonumber(src.gemsPerGoal) or 0))
	local readyGems = math.max(0, math.floor(tonumber(src.gemsReady) or ready * per))
	if ready > 0 then
		out.goals = (if ready == 1 then "1 goal is" else ready .. " goals are") .. " ready to claim: +" .. State.groupNumber(readyGems) .. " gems"
	elseif per > 0 then
		out.goals = "Every goal you finish earns " .. per .. " gems"
	else
		out.goals = "Finish goals to earn gems"
	end
	out.timer = ShopPanel.nextGoalWords(src.nextGoalAt)
	local rn, rg = tonumber(src.nextRebirth), tonumber(src.nextRebirthGems)
	if rn and rg and rg > 0 then
		out.rebirth = "Rebirth " .. math.floor(rn) .. " earns " .. State.groupNumber(rg) .. " gems"
	end
	return out
end

local function buildGemsCard()
	local W, H = kit.bodyW, kit.listH
	local portrait = kit.portrait
	local f = UI.new("Frame", { Name = "GemsCard", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.2, Position = kit.odds.Position,
		Size = UDim2.new(1, 0, 0, H), Visible = false, Parent = kit.odds.Parent })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = f })
	local c = { frame = f, lines = {} }
	local gem = UI.icon("gem", 30)
	gem.Position = UDim2.fromOffset(10, 8)
	gem.Parent = f
	local rightW = if portrait then 96 else 96 + 8 + 106
	c.title = label(f, "Title", "Earn more gems", 19, 46, 8, W - 46 - rightW - 10, 30, { TextColor3 = Color3.fromRGB(255, 236, 160) })
	local back = UI.new("Frame", { Name = "BackBox", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -6, 0, 2), Size = UDim2.fromOffset(96, 44), Parent = f })
	UI.button({ text = "Back", family = "slate", width = 96, shine = false, parent = back, name = "GemsBack", debounce = 0.3, onClick = function()
		ShopPanel.closeGemsCard()
	end })
	-- Goals: the HUD's own Goals board (where gems are claimed); landscape beside Back, portrait at the bottom
	local gbox = UI.new("Frame", { Name = "GoalsBox", BackgroundTransparency = 1, AnchorPoint = if portrait then Vector2.new(0.5, 1) else Vector2.new(1, 0),
		Position = if portrait then UDim2.new(0.5, 0, 1, -8) else UDim2.new(1, -110, 0, 2), Size = UDim2.fromOffset(if portrait then 160 else 106, 52), Parent = f })
	UI.button({ text = "Goals", family = "amber", width = if portrait then 160 else 106, shine = false, parent = gbox, name = "GemsGoals", target = "gems_goals", debounce = 0.3,
		onClick = function()
			ShopPanel.close()
			if host and host.openWishes then
				host.openWishes()
			end
		end })
	local lineH = if portrait then 44 else 30
	c.need = label(f, "Need", "", 15, 12, if portrait then 50 else 48, W - 24, 20)
	local y = if portrait then 84 else 74
	for i, spec in { { "goals", GOAL_ICON }, { "timer", TIMER_ICON }, { "rebirth", REBIRTH_ICON } } do
		local row = UI.new("Frame", { Name = "Source_" .. spec[1], BackgroundColor3 = Color3.new(0, 0, 0), BackgroundTransparency = 0.6, LayoutOrder = i,
			Position = UDim2.fromOffset(8, y), Size = UDim2.fromOffset(W - 16, lineH), Parent = f })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 8), Parent = row })
		local ic = UI.icon(spec[2], 24)
		ic.Position = UDim2.fromOffset(6, math.floor((lineH - 24) / 2))
		ic.Parent = row
		local l = label(row, "Words", "", 15, 38, 0, W - 16 - 44, lineH)
		l.TextWrapped = portrait
		l.TextTruncate = if portrait then Enum.TextTruncate.None else Enum.TextTruncate.AtEnd
		c.lines[spec[1]] = { frame = row, label = l }
		y += lineH + 6
	end
	c.lineH = lineH
	c.top = if portrait then 84 else 74
	return c
end

local function renderGemsCard(s: any)
	if not kit then
		return
	end
	local offer = gemsFor and offersByFamily(s)[gemsFor]
	local show = offer ~= nil and State.isGemRow(offer)
	if not show then
		gemsFor = nil
	end
	if not kit.gems and show then
		kit.gems = buildGemsCard()
	end
	if not kit.gems then
		return
	end
	local c = kit.gems
	c.frame.Visible = show
	if not show then
		return
	end
	kit.rows.Visible = false
	kit.odds.Visible = false
	local w = ShopPanel.gemsCardWords(s, offer)
	setText(c.need, w.need)
	-- the lines that have something to say, top to bottom with no gap (a hidden one leaves no hole)
	local y = c.top
	for _, k in { "goals", "timer", "rebirth" } do
		local line = c.lines[k]
		local text = w[k]
		line.frame.Visible = text ~= nil
		if text then
			setText(line.label, text)
			local p = UDim2.fromOffset(8, y)
			if line.frame.Position ~= p then
				line.frame.Position = p
			end
			y += c.lineH + 6
		end
	end
	ShopPanel.gemsCardShown = w
end

function ShopPanel.openGemsCard(key: string)
	gemsFor = key
	oddsFor = nil
	oddsKey = ""
	ShopPanel.gemsCardOpens = (ShopPanel.gemsCardOpens or 0) + 1
	ShopPanel.refresh()
end

function ShopPanel.closeGemsCard()
	gemsFor = nil
	ShopPanel.refresh()
end

function ShopPanel.openOdds(key: string)
	oddsFor = key
	oddsKey = ""
	gemsFor = nil
	ShopPanel.refresh()
end

function ShopPanel.closeOdds()
	oddsFor = nil
	oddsKey = ""
	ShopPanel.refresh() -- the rows were only hidden: shown again as they are (no rebuild)
end

local function setChipText(c: any, text: string)
	if c and c.Label.Text ~= text then
		c.Label.Text = text
	end
end

function ShopPanel.refresh()
	if not kit or not ShopPanel.isOpen() then
		return
	end
	local t0 = os.clock()
	local s = State.state
	local shop = s and s.shop
	local list = offerList(s)
	-- the window rolled over while open: say so (rows whose structure changed are rebuilt below; the rest update)
	if type(shop) == "table" and shownWindow ~= nil and shop.window ~= shownWindow then
		newStockUntil = os.clock() + 4
	end
	shownWindow = type(shop) == "table" and shop.window or nil
	renderOdds(s)
	renderGemsCard(s) -- M14 P3 C2: over the rows while open (the rows below still update in place, hidden)
	if not kit.odds.Visible then
		-- comfort F1 (R6): per row, rebuild ONLY when its structure key changed; otherwise write the live values in place
		local canvasY = kit.rows.CanvasPosition.Y
		local changed = false
		local seen = {}
		for i, o in list do
			local fam = keyOf(o)
			seen[fam] = true
			local skey = structKey(o)
			local r = rowObjs[fam]
			if r == nil or r.key ~= skey then
				if r and r.plate then
					r.plate:Destroy()
					cost.rowsRebuilt += 1
				end
				local ok, res = pcall(buildRow, i, o)
				if ok then
					r = res
					r.plate.Parent = kit.rows
					cost.rowsBuilt += 1
					cost.rowsBuiltSinceOpen += 1
				else
					warn("[HAC] ShopPanel row " .. tostring(fam) .. ": " .. tostring(res))
					r = { failed = true } -- not retried until its structure changes (no warn every 0.25 s)
				end
				r.key = skey
				rowObjs[fam] = r
				changed = true
			end
			if r.plate then
				if r.plate.LayoutOrder ~= i then
					r.plate.LayoutOrder = i
				end
				local ok, err = pcall(updateRow, r, o, s)
				if not ok and not r.updateWarned then
					r.updateWarned = true
					warn("[HAC] ShopPanel row update " .. tostring(fam) .. ": " .. tostring(err))
				end
			end
		end
		local allLocked = #list > 0 -- M13 B41 (D1): the line above the rows
		for _, o in list do
			allLocked = allLocked and o.state == "locked"
		end
		-- M13P3 B71: the Charter strip (hidden when no Charter is left); line 2 = the all-locked words when every row is locked
		-- M14P2 W3 (Q3 finding 7, lead's ruling): no strip until the tutorial is done (locked rows keep their padlock words)
		local tutorialDone = type(s) == "table" and type(s.tutorial) == "table" and s.tutorial.done == true
		local stripText = if tutorialDone then CharterText.strip(s and s.charter, UI.shortNumber) else nil
		if kit.strip.Visible ~= (stripText ~= nil) then
			kit.strip.Visible = stripText ~= nil
		end
		setText(kit.stripText, stripText or "")
		setText(kit.allLocked, if allLocked then ALL_LOCKED else "Opens new eggs and a city wall.")
		for fam, r in rowObjs do
			if not seen[fam] then
				if r.plate then
					r.plate:Destroy()
				end
				rowObjs[fam] = nil
				changed = true
			end
		end
		if changed then
			kit.rows.CanvasPosition = Vector2.new(0, canvasY) -- a rebuild keeps the scroll position
			-- the automatic canvas is re-measured after this frame (it can clamp the line above to 0): set it again then
			local rows = kit.rows
			task.defer(function()
				if rows.Parent and rows.CanvasPosition.Y ~= canvasY then
					rows.CanvasPosition = Vector2.new(0, canvasY)
				end
			end)
		end
	end
	setChipText(kit.wallet, UI.shortNumber((s and (if kit.walletGems then s.gems else s.coins)) or 0))
	local left = type(shop) == "table" and type(shop.endsAt) == "number" and (shop.endsAt - now()) or nil
	-- the ONE countdown (header chip; rows carry none): "Restock in m:ss" (comfort R5 / R6 wording)
	local t = if os.clock() < newStockUntil then "New stock!" elseif left == nil then "Stock" elseif left > 0 then "Restock in " .. UI.mmss(left) else "New stock soon"
	setChipText(kit.timer, t)
	local f = if footerMsg and os.clock() <= footerMsg.untilAt then footerMsg.text else "Eggs go to your Inventory. Warm them in a cradle."
	if kit.footer.Text ~= f then
		kit.footer.Text = f
	end
	local ms = (os.clock() - t0) * 1000
	cost.lastRefreshMs = ms
	cost.maxRefreshMs = math.max(cost.maxRefreshMs, ms)
	cost.refreshes += 1
end

function ShopPanel.isOpen(): boolean
	return kit ~= nil and host ~= nil and host.isOpen(kit)
end

-- M11 (B11): the seller of the open panel ("standard" / "premium" / "santa"), nil when closed
function ShopPanel.vendor(): string?
	return if ShopPanel.isOpen() then vendor else nil
end

-- M12 (B34): the open panel's title (its close button's target is "close_" .. title), nil when closed
function ShopPanel.title(): string?
	return if ShopPanel.isOpen() then VENDOR_TITLE[vendor or ""] else nil
end

-- promptId: the shop prompt it was opened from (defaults to the last activated prompt of kind "shop" for an Egg Shop
-- vendor, or of kind `vendorId` ("santa")); the panel closes when the character is more than FADE_END studs from it.
-- Without a prompt (debug hook) it never auto-closes. vendorId (Shop.VENDORS): "standard" / "premium" / "santa"; nil
-- or unknown = "standard" (M12 B34: the Egg Shop's first vendor, who sells the first egg).
function ShopPanel.open(promptId: string?, vendorId: string?)
	if not host then
		warn("[HAC] ShopPanel.open before Hud.start")
		return
	end
	if vendorId == "garden" then
		-- M13P2 B51 (P5): the Garden Stall sells decor, not egg rows: its own small panel (src/client/DecorStall.luau)
		ShopPanel.close()
		require(Client:WaitForChild("DecorStall")).open(host, promptId)
		return
	end
	local want = if type(vendorId) == "string" and VENDOR_TITLE[vendorId] then vendorId else ShopMod.EGG_SHOP[1]
	if ShopPanel.isOpen() and vendor ~= want then
		host.closeModal() -- the other seller's panel: its kit is rebuilt below
	end
	vendor = want
	build()
	if promptId == nil then
		local id, kind = Prompts.lastActivated()
		if kind == (if ShopMod.atEggShop(vendor) then "shop" else vendor) then
			promptId = id
		end
	end
	openedFrom = promptId
	shownWindow = nil
	oddsKey = ""
	oddsFor = nil
	gemsFor = nil
	footerMsg = nil
	-- comfort F1: rows stay from the last visit and update in place; the since-open counters restart
	cost.rowsBuiltSinceOpen, cost.rowsRebuilt, cost.previewsCreated, cost.maxRefreshMs, cost.refreshes = 0, 0, 0, 0, 0
	host.openModal(kit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
	ShopPanel.refresh()
end

function ShopPanel.close()
	if ShopPanel.isOpen() then
		host.closeModal()
	end
	openedFrom = nil
	oddsFor = nil
	gemsFor = nil
end

function ShopPanel.debugInfo(): any
	local s = State.state
	local rows = {}
	local order = {}
	for _, o in offerList(s) do
		local fam = keyOf(o)
		table.insert(order, fam)
		local code, why = ShopPanel.reason(s, o)
		rows[fam] = {
			price = o.price or false, nextPrice = o.nextPrice or false, left = o.left or false, inStock = o.inStock or false,
			state = o.state or false, unlock = o.unlock or false, -- M13 B41
			priceText = if rowObjs[fam] and rowObjs[fam].price then rowObjs[fam].price.Text else false,
			reason = code or false, words = why or false, hatchSeconds = o.hatchSeconds or false, topRarity = o.topRarity or false,
			hasCelestial = o.hasCelestial == true, egg = o.egg or false, preview = previewMod ~= nil,
			collection = o.collection and (tostring(o.collection.have) .. "/" .. tostring(o.collection.total)) or false,
			-- M14 P3 C2: the price unit, the Buy icon, the in-row odds band (its words) and the reason line as drawn
			currency = o.currency or false,
			buyIcon = rowObjs[fam] and rowObjs[fam].buyIconName or false,
			priceIcon = rowObjs[fam] and rowObjs[fam].plate and ((rowObjs[fam].plate:FindFirstChild("PriceGem") and "gem") or (rowObjs[fam].plate:FindFirstChild("PriceCoin") and "coin")) or false,
			oddsBand = rowObjs[fam] and rowObjs[fam].oddsBand and rowObjs[fam].oddsBand:GetAttribute("Words") or false,
			sub = rowObjs[fam] and rowObjs[fam].sub and rowObjs[fam].sub.Text or false,
			buyOn = rowObjs[fam] and rowObjs[fam].buyOn and rowObjs[fam].buyOn.Root.Visible or false,
		}
	end
	return {
		allLocked = kit ~= nil and kit.allLocked.Text == ALL_LOCKED, strip = kit ~= nil and kit.strip.Visible and kit.stripText.Text, wallet = kit ~= nil and kit.wallet.Label.Text,
		open = ShopPanel.isOpen(), from = openedFrom or false, vendor = vendor or false, pending = pending and pending.family or false, rows = rows, order = order,
		walletGems = kit ~= nil and kit.walletGems == true,
		gemsCard = gemsFor ~= nil and kit ~= nil and kit.gems ~= nil and kit.gems.frame.Visible and { row = gemsFor, words = ShopPanel.gemsCardShown } or false,
		gemsCardOpens = ShopPanel.gemsCardOpens or 0,
		odds = oddsFor or false, buys = ShopPanel.buys, ignoredTaps = ShopPanel.ignoredTaps, lastErr = ShopPanel.lastReply and ShopPanel.lastReply.err or false,
		-- comfort M1: lost-reply settling and greyed-button taps
		checking = pending ~= nil and pending.checking == true, settled = ShopPanel.lastReply and ShopPanel.lastReply.settled == true or false,
		greyTaps = ShopPanel.greyTaps, lastGreyWords = ShopPanel.lastGreyWords or false,
		-- comfort F1: proof of no rebuild on ticks. rowsBuilt = lifetime; rowsBuiltSinceOpen / rowsRebuilt (a live row
		-- replaced because its structure key changed) / previewsCreated (egg + building previews) count since the last
		-- open; lastRefreshMs / maxRefreshMs / refreshes since open; instances = descendants of the panel right now
		cost = {
			rowsBuilt = cost.rowsBuilt, rowsBuiltSinceOpen = cost.rowsBuiltSinceOpen, rowsRebuilt = cost.rowsRebuilt,
			previewsCreated = cost.previewsCreated, previewsLifetime = cost.previewsLifetime,
			lastRefreshMs = cost.lastRefreshMs, maxRefreshMs = cost.maxRefreshMs, refreshes = cost.refreshes,
			instances = if kit and kit.Root then #kit.Root:GetDescendants() else 0,
		},
	}
end

-- live updates: state pushes (coins tick, stock) + 4 Hz timer / walk-away check
State.changed:Connect(function()
	ShopPanel.refresh()
end)
-- the phone turned while the panel is open: rebuild it in the other layout (same prompt, same messages)
UI.layoutChanged:Connect(function(portrait: boolean)
	if kit and kit.portrait ~= portrait and ShopPanel.isOpen() then
		local from = openedFrom
		host.closeModal()
		task.delay(0.3, function()
			if not (host and host.isOpen(kit)) then
				ShopPanel.open(from, vendor)
			end
		end)
	end
end)
task.spawn(function()
	while true do
		task.wait(0.25)
		if ShopPanel.isOpen() then
			ShopPanel.refresh()
			if openedFrom then
				local d = Prompts.distance(openedFrom)
				if d == nil or d > Prompts.CONFIG.FADE_END then
					ShopPanel.close()
				end
			end
		elseif kit and kit.portrait ~= nil and openedFrom and not ShopPanel.isOpen() then
			openedFrom = nil
		end
	end
end)

return ShopPanel
