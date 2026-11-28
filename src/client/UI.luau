--!nonstrict
-- Shared UI helpers for the Hatch a City client: pack access, icons with fallbacks, rarity/family cues,
-- reduced-motion signal, ScreenGuis with a phone-design scale, tutorial targets, toasts.
-- Labelled pieces (docs/UI_TRACE.md): UI.button / UI.tab / UI.chip carry exactly ONE label inside; the icon is optional
-- decoration and a missing icon never adds a word. UI.coin is a gold coin that stays a coin when its image fails.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ContentProvider = game:GetService("ContentProvider")
local CollectionService = game:GetService("CollectionService")
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local PACK = HAC:WaitForChild("ShardUI", 10)

local UI = {}

-- pack ------------------------------------------------------------------------------------------
local function req(path: { string }): any
	if not PACK then
		return nil
	end
	local node = PACK
	for _, seg in path do
		node = node and node:FindFirstChild(seg)
	end
	if not node then
		warn("[HAC] ShardUI module missing: " .. table.concat(path, "/"))
		return nil
	end
	local ok, m = pcall(require, node)
	if not ok then
		warn("[HAC] ShardUI require failed: " .. tostring(m))
		return nil
	end
	return m
end

UI.Pack = {
	Button = req({ "Button", "Button" }),
	IconButton = req({ "IconButton", "IconButton" }),
	Panel = req({ "Panel", "Panel" }),
	Inset = req({ "Inset", "Inset" }),
	Toggle = req({ "Toggle", "Toggle" }),
	Bar = req({ "Bar", "Bar" }),
	Badge = req({ "Badge", "Badge" }),
	Card = req({ "Card", "Card" }),
	Chip = req({ "Chip", "Chip" }),
	Slot = req({ "Slot", "Slot" }),
	Window = req({ "Kits", "Window" }),
	Palette = req({ "Shared", "Palette" }),
	Icons = req({ "Shared", "Icons" }), -- pack 3D icons (rbxassetid strings): Coin, Star, Home, Settings, ...
}
local Palette = UI.Pack.Palette
UI.LINE = Palette and Palette.Line or Color3.fromRGB(13, 21, 36)
UI.FONT = Enum.Font.FredokaOne

function UI.familyColor(key: string): Color3
	local f = Palette and Palette.Families[key]
	return f and f.m or Color3.fromRGB(120, 130, 150)
end

-- icons ----------------------------------------------------------------------------------------
-- Local-only images (rbxasset://HAC/icons, copied by tools/sync.py --icons). They never load for real players and
-- vanish when Studio updates, so every use goes through UI.icon / UI.guardImage: a primitive glyph for the few icons
-- that have one, otherwise NOTHING (never a fallback word; the caller's own label is the only text).
local AssetMap = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("AssetMap")) -- published copy: uploaded assets
local ICON_DIR = "rbxasset://HAC/icons/"
UI.ICON = {}
for _, n in {
	"home", "shop", "green", "egg", "egg_cracked", "settings", "check", "cross", "box", "info", "friend", "scroll",
	"rotate", "clock", "star", "hand", "diamond", "heart", "book", "lock",
	"react_wave", "react_cozy", "react_wow", "arrow_left", "arrow_right", "pin", "coin", "trophy",
	"backpack", "theme_classic", "theme_wildwest", "theme_modern",
	"gem", -- M14 Part 3 C2: A2's earned-gem icon (art/export/ui_gem_v1/gem.png); drawn fallback UI.shape("brilliant")
} do
	UI.ICON[n] = AssetMap.resolve(ICON_DIR .. n .. ".png")
end
-- Coin image: the pack's Golden Coin when the pack is installed (a real uploaded asset), else the local PNG. Either
-- way UI.coin / UI.icon("coin") draws a gold coin in code underneath until the image has loaded (and if it never does).
UI.COIN_IMAGE = (UI.Pack.Icons and type(UI.Pack.Icons.Coin) == "string" and UI.Pack.Icons.Coin) or UI.ICON.coin

-- image for an icon key ("" when there is none). Only "coin" is redirected (UI.COIN_IMAGE).
function UI.imageFor(name: string?): string
	if name == "coin" then
		return UI.COIN_IMAGE
	end
	return (name and UI.ICON[name]) or ""
end

UI.FAMILY = {
	Home = { word = "Home", icon = "home", color = "cyan", shape = "house" },
	-- M14 Part 4 (contract section 5): the class players see is "Park"; "Green" stays the internal family name
	Green = { word = "Park", icon = "green", color = "green", shape = "leaf" },
	Shop = { word = "Shop", icon = "shop", color = "pink", shape = "bag" },
}
-- M14 Part 4 (review F7): ONE class order on every screen (Goals tabs, Book tabs, egg-row summary): Home, Shop, Park.
-- Internal and saved data keep their own family order (Config.FAMILIES); this is display order only.
UI.FAMILY_ORDER = { "Home", "Shop", "Green" }
-- M14 Part 4 (K1): the building class shown to players (Home / Shop / Park) for a family; the summary order of an egg
UI.CLASS_ORDER = UI.FAMILY_ORDER
UI.CLASS_PLURAL = { Home = "Homes", Shop = "Shops", Green = "Parks" }
function UI.classWord(family: string?): string
	local f = UI.FAMILY[family or ""]
	return if f then f.word else "Building"
end
-- One rarity ladder (docs/THEMES_PASS.md section 1). The cue is ALWAYS shape + word; colour is a third channel only.
-- Common circle, Uncommon diamond, Rare star, Legendary crown, Mythic gem (hexagon), Celestial sunburst (8 points + ring).
UI.RARITY = {
	Common = { shape = "circle", color = "slate", rank = 1 },
	Uncommon = { shape = "diamond", color = "cyan", rank = 2 },
	Rare = { shape = "star", color = "amber", rank = 3 },
	Legendary = { shape = "crown", color = "violet", rank = 4 },
	Mythic = { shape = "gem", color = "green", rank = 5 },
	Celestial = { shape = "sunburst", color = "magenta", rank = 6 },
}
UI.RARITY_ORDER = { "Common", "Uncommon", "Rare", "Legendary", "Mythic", "Celestial" }
function UI.rarityRank(rarity: string?): number
	local r = UI.RARITY[rarity or ""]
	return if r then r.rank else 1
end

-- Themes: word + small icon (image with a primitive glyph fallback). Eight shop themes in ladder order
-- (Buildings.THEMES / Buildings.THEME_NAME, docs/SUBURBAN_PASS.md section 1); "classic" stays as the union view of the
-- original 15 (old saves / old callers).
local SharedFolder = HAC:WaitForChild("Shared")
local okB, BuildingsMod = pcall(require, SharedFolder:WaitForChild("Buildings"))
local okE, EggsMod = pcall(require, SharedFolder:WaitForChild("Eggs"))
local Buildings: any = if okB then BuildingsMod else nil
local Eggs: any = if okE then EggsMod else nil
local THEME_LOOK = {
	suburban = { icon = "theme_classic", color = "cyan" },
	garden = { icon = "green", color = "green" },
	cottage = { icon = "home", color = "cyan" },
	marketstreet = { icon = "shop", color = "pink" },
	storybook = { icon = "book", color = "violet" },
	wildwest = { icon = "theme_wildwest", color = "amber" },
	modern = { icon = "theme_modern", color = "cyan" },
	seaside = { icon = "pin", color = "cyan" },
	classic = { icon = "theme_classic", color = "green" },
}
local THEME_WORD_FALLBACK = {
	suburban = "Classic Suburban", garden = "Garden Park", cottage = "Cottage Lane", marketstreet = "Market Street",
	storybook = "Storybook Village", wildwest = "Wild West", modern = "Modern", seaside = "Seaside Boardwalk",
	classic = "Classic",
}
UI.THEME = {}
for key, look in THEME_LOOK do
	local word = (Buildings and Buildings.THEME_NAME and Buildings.THEME_NAME[key]) or THEME_WORD_FALLBACK[key] or key
	UI.THEME[key] = { word = word, icon = look.icon, color = look.color }
end
UI.THEME_ORDER = if Buildings and type(Buildings.THEMES) == "table"
	then table.clone(Buildings.THEMES)
	else { "suburban", "garden", "cottage", "marketstreet", "storybook", "wildwest", "modern", "seaside" }
function UI.themeKey(theme: any): string
	if type(theme) == "string" and theme ~= "" then
		return theme
	end
	return "classic"
end
function UI.themeWord(theme: any): string
	local key = UI.themeKey(theme)
	local t = UI.THEME[key]
	if t then
		return t.word
	end
	-- integration pass: the seven free-build themes have no THEME_LOOK row ("+1 stamp: artdeco Book" on the card)
	local named = Buildings and Buildings.THEME_NAME and Buildings.THEME_NAME[key]
	return if type(named) == "string" then named else tostring(theme)
end

-- Egg names come from ONE place: Eggs.nameOf ("Garden Park egg", "Classic Suburban egg"; docs/SUBURBAN_PASS.md
-- "Ruling on old purchase history"). The family argument only helps when the egg type is unknown.
local FAMILY_THEME = { Green = "garden", Home = "cottage", Shop = "marketstreet" }
function UI.eggName(eggType: string?, family: string?): string
	if Eggs and type(Eggs.nameOf) == "function" and type(eggType) == "string" and type(Eggs.get) == "function" and Eggs.get(eggType) ~= nil then
		local ok, n = pcall(Eggs.nameOf, eggType)
		if ok and type(n) == "string" and n ~= "" then
			return n
		end
	end
	if family and FAMILY_THEME[family] then
		local ft = UI.THEME[FAMILY_THEME[family]]
		if ft then
			return ft.word .. " egg"
		end
	end
	local t = UI.THEME[eggType or ""]
	if t then
		return t.word .. " egg"
	end
	if type(eggType) == "string" and eggType ~= "" then
		return string.upper(string.sub(eggType, 1, 1)) .. string.sub(eggType, 2) .. " egg"
	end
	return "Egg"
end

local loadState: { [string]: boolean? } = {} -- image -> true loaded / false failed / nil pending
local waiters: { [string]: { (boolean) -> () } } = {}

-- Calls cb(loaded) once the image settled (PreloadAsync + IsLoaded, 3 s timeout).
function UI.whenLoaded(image: string, probe: ImageLabel?, cb: (boolean) -> ())
	if image == "" then
		cb(false)
		return
	end
	local s = loadState[image]
	if s ~= nil then
		cb(s)
		return
	end
	if waiters[image] then
		table.insert(waiters[image], cb)
		return
	end
	waiters[image] = { cb }
	task.spawn(function()
		local status = nil
		pcall(function()
			ContentProvider:PreloadAsync({ image }, function(_, st)
				status = st
			end)
		end)
		local t0 = os.clock()
		while os.clock() - t0 < 3 and not (probe and probe.IsLoaded) and status ~= Enum.AssetFetchStatus.Success do
			if status == Enum.AssetFetchStatus.Failure then
				break
			end
			task.wait(0.1)
		end
		local ok = status == Enum.AssetFetchStatus.Success or (probe ~= nil and probe.IsLoaded)
		loadState[image] = ok
		local list = waiters[image]
		waiters[image] = nil
		for _, f in list do
			task.spawn(f, ok)
		end
	end)
end

function UI.iconLoadReport(): { [string]: boolean? }
	return table.clone(loadState)
end

local function new(class: string, props: { [string]: any }, children: { Instance }?): any
	local i = Instance.new(class)
	for k, v in props do
		if k ~= "Parent" then
			(i :: any)[k] = v
		end
	end
	if children then
		for _, c in children do
			c.Parent = i
		end
	end
	if props.Parent then
		i.Parent = props.Parent
	end
	return i
end
UI.new = new

function UI.label(text: string, size: number, props: { [string]: any }?): TextLabel
	local l = new("TextLabel", {
		BackgroundTransparency = 1,
		Font = UI.FONT,
		Text = text,
		TextSize = size,
		TextColor3 = Color3.new(1, 1, 1),
		Size = UDim2.new(1, 0, 0, size + 6),
	})
	new("UIStroke", { Thickness = size >= 20 and 3 or 2.5, Color = UI.LINE, LineJoinMode = Enum.LineJoinMode.Round, Parent = l })
	if props then
		for k, v in props do
			(l :: any)[k] = v
		end
	end
	return l
end

-- Primitive shapes (never depend on an image). size in px.
function UI.shape(kind: string, size: number, color: Color3?): Frame
	local c = color or Color3.new(1, 1, 1)
	local holder = new("Frame", { Name = "Shape_" .. kind, BackgroundTransparency = 1, Size = UDim2.fromOffset(size, size) })
	local function block(w, h, rot, pos, col)
		local f = new("Frame", {
			BackgroundColor3 = col or c,
			BorderSizePixel = 0,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = pos or UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromOffset(w, h),
			Rotation = rot,
			Parent = holder,
		})
		new("UIStroke", { Thickness = math.max(1.5, size / 14), Color = UI.LINE, Parent = f })
		return f
	end
	-- Compound silhouettes (crown, gem, sunburst, theme glyphs): pieces are drawn twice, first a dark copy grown by the
	-- outline width (ZIndex 1), then the fill (ZIndex 2), so overlapping pieces read as ONE outlined shape with no
	-- inner seams. piece = {w, h, rotation, x scale, y scale, corner scale?, fill colour?} in fractions of `size`
	-- (comfort F1: the optional corner rounds a piece, e.g. the tree's canopy; the optional colour, e.g. its trunk).
	local function layered(pieces: { { any } }, fill: Color3?)
		local o = math.max(1.5, size / 14)
		for _, p in pieces do
			local f = new("Frame", { Name = "Outline", BackgroundColor3 = UI.LINE, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(p[4], p[5]), Size = UDim2.fromOffset(p[1] * size + 2 * o, p[2] * size + 2 * o), Rotation = p[3], ZIndex = 1, Parent = holder })
			if p[6] then
				new("UICorner", { CornerRadius = UDim.new(p[6], 0), Parent = f })
			end
		end
		for _, p in pieces do
			local f = new("Frame", { Name = "Fill", BackgroundColor3 = p[7] or fill or c, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(p[4], p[5]), Size = UDim2.fromOffset(p[1] * size, p[2] * size), Rotation = p[3], ZIndex = 2, Parent = holder })
			if p[6] then
				new("UICorner", { CornerRadius = UDim.new(p[6], 0), Parent = f })
			end
		end
	end
	if kind == "crown" then
		-- Legendary: a band with three raised points (diamonds on posts), the middle one tallest
		layered({
			{ 0.82, 0.26, 0, 0.5, 0.76 },
			{ 0.14, 0.34, 0, 0.2, 0.58 }, { 0.14, 0.42, 0, 0.5, 0.52 }, { 0.14, 0.34, 0, 0.8, 0.58 },
			{ 0.24, 0.24, 45, 0.2, 0.4 }, { 0.26, 0.26, 45, 0.5, 0.3 }, { 0.24, 0.24, 45, 0.8, 0.4 },
		})
		return holder
	elseif kind == "gem" or kind == "hexagon" then
		-- Mythic: a hexagon (three rectangles at 0 / 60 / -60 degrees) with a small light facet
		local side, flat = 0.44, 0.44 * math.sqrt(3)
		layered({ { side, flat, 0, 0.5, 0.5 }, { side, flat, 60, 0.5, 0.5 }, { side, flat, -60, 0.5, 0.5 } })
		new("Frame", { Name = "Facet", BackgroundColor3 = Color3.new(1, 1, 1), BackgroundTransparency = 0.45, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.4, 0.38), Size = UDim2.fromOffset(size * 0.2, size * 0.12), Rotation = -30, ZIndex = 3, Parent = holder })
		return holder
	elseif kind == "brilliant" then
		-- M14 Part 3 C2: the earned-gem currency glyph (A2's fallback, docs/m14/A2_gem_icon.md): a violet cut gem, a flat
		-- crown bar over a rotated-square pavilion (its upper half hidden under the crown), so it reads as a flat top with
		-- a point at the bottom (never the Uncommon diamond, never the Mythic hexagon). Pack violet family; the colour
		-- argument is ignored (a gem is violet, as a coin is gold).
		local fam = Palette and Palette.Families and Palette.Families.violet
		local lightC = (fam and fam.l) or Color3.fromHex("#c3aeff")
		local midC = (fam and fam.m) or Color3.fromHex("#8a6bf0")
		local o = math.max(1.5, size / 14)
		-- the pavilion: a rotated square whose upper half is clipped away inside the crown (a clip frame from the crown's
		-- middle down), so only the point below the crown shows
		local clip = new("Frame", { Name = "PavilionClip", BackgroundTransparency = 1, ClipsDescendants = true, Position = UDim2.fromOffset(0, size * 0.34),
			Size = UDim2.fromOffset(size, size * 0.66), ZIndex = 1, Parent = holder })
		local pav = new("Frame", { Name = "Pavilion", BackgroundColor3 = midC, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromOffset(size * 0.5, size * 0.12), Size = UDim2.fromOffset(size * 0.51, size * 0.51), Rotation = 45, ZIndex = 1, Parent = clip })
		new("UIStroke", { Thickness = o, Color = UI.LINE, Parent = pav })
		local crown = new("Frame", { Name = "Crown", BackgroundColor3 = lightC, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.34), Size = UDim2.fromOffset(size * 0.74, size * 0.22), ZIndex = 2, Parent = holder })
		new("UICorner", { CornerRadius = UDim.new(0.15, 0), Parent = crown })
		new("UIStroke", { Thickness = o, Color = UI.LINE, Parent = crown })
		local shine = new("Frame", { Name = "Shine", BackgroundColor3 = Color3.new(1, 1, 1), BackgroundTransparency = 0.35, BorderSizePixel = 0,
			AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.34, 0.32), Size = UDim2.fromOffset(size * 0.1, size * 0.16), Rotation = -35, ZIndex = 3, Parent = holder })
		new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = shine })
		return holder
	elseif kind == "sunburst" then
		-- Celestial: 8 points (two squares, 0 and 45 degrees) and a ring in the middle
		layered({ { 0.6, 0.6, 0, 0.5, 0.5 }, { 0.6, 0.6, 45, 0.5, 0.5 } })
		local ring = new("Frame", { Name = "Ring", BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(size * 0.42, size * 0.42), ZIndex = 3, Parent = holder })
		new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = ring })
		new("UIStroke", { Thickness = math.max(1.5, size / 12), Color = UI.LINE, Parent = ring })
		local dot = new("Frame", { Name = "Core", BackgroundColor3 = c, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(size * 0.2, size * 0.2), ZIndex = 4, Parent = holder })
		new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = dot })
		return holder
	elseif kind == "cottage" then
		-- theme glyph Classic: a little house (square + roof)
		layered({ { 0.56, 0.42, 0, 0.5, 0.66 }, { 0.5, 0.5, 45, 0.5, 0.42 } })
		return holder
	elseif kind == "leaf" or kind == "tree" then
		-- family glyph Green (comfort F1): a round tree, canopy over a short brown trunk; reads at 16-24 px
		layered({ { 0.2, 0.42, 0, 0.5, 0.76, nil, Color3.fromRGB(139, 94, 60) }, { 0.78, 0.66, 0, 0.5, 0.4, 0.5 } })
		return holder
	elseif kind == "bag" then
		-- family glyph Shop (comfort F1): a shopping bag, a looped handle (in the fill colour, so it shows on the dark
		-- bubble plate) behind an outlined body with a fold line
		local handle = new("Frame", { Name = "Handle", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.36), Size = UDim2.fromOffset(size * 0.4, size * 0.44), ZIndex = 1, Parent = holder })
		new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = handle })
		new("UIStroke", { Thickness = math.max(2, size / 9), Color = c, Parent = handle })
		layered({ { 0.78, 0.54, 0, 0.5, 0.68 } })
		new("Frame", { Name = "Fold", BackgroundColor3 = UI.LINE, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.54), Size = UDim2.fromOffset(size * 0.78, math.max(1, size / 16)), ZIndex = 3, Parent = holder })
		return holder
	elseif kind == "mesa" then
		-- theme glyph Wild West: stacked adobe blocks (wide base, narrower top)
		layered({ { 0.86, 0.3, 0, 0.5, 0.74 }, { 0.58, 0.28, 0, 0.44, 0.48 }, { 0.3, 0.24, 0, 0.36, 0.26 } })
		return holder
	elseif kind == "tower" then
		-- theme glyph Modern: a tall slim tower beside a short block
		layered({ { 0.32, 0.86, 0, 0.36, 0.5 }, { 0.3, 0.46, 0, 0.7, 0.7 } })
		for _, y in { 0.28, 0.48, 0.68 } do
			new("Frame", { Name = "Window", BackgroundColor3 = UI.LINE, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.36, y), Size = UDim2.fromOffset(size * 0.12, size * 0.08), ZIndex = 3, Parent = holder })
		end
		return holder
	end
	local function disc(name: string, k: number, col: Color3, z: number, hollow: boolean?, pos: UDim2?, kx: number?): Frame
		local d = new("Frame", {
			Name = name,
			BackgroundColor3 = col,
			BackgroundTransparency = if hollow then 1 else 0,
			BorderSizePixel = 0,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = pos or UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromOffset(size * (kx or k), size * k),
			ZIndex = z,
			Parent = holder,
		})
		new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = d })
		return d
	end
	if kind == "coin" then
		-- gold coin (docs/FREEBUILD_PASS.md section 3): dark outline, darker gold rim, gold face, inner ring, stamped
		-- diamond, a small highlight. Pack amber family colours; the colour argument is ignored (a coin is gold).
		local fam = Palette and Palette.Families and Palette.Families.amber
		local rimC = (fam and fam.d) or Color3.fromRGB(221, 127, 11)
		local faceC = (fam and fam.m) or Color3.fromRGB(255, 183, 36)
		local lightC = (fam and fam.l) or Color3.fromRGB(255, 231, 155)
		local rim = disc("Rim", 0.9, rimC, 1)
		new("UIStroke", { Thickness = math.max(1.5, size / 14), Color = UI.LINE, Parent = rim })
		disc("Face", 0.68, faceC, 2)
		local ring = disc("Ring", 0.48, faceC, 3, true)
		new("UIStroke", { Thickness = math.max(1, size / 20), Color = rimC, Parent = ring })
		local stamp = new("Frame", { Name = "Stamp", BackgroundColor3 = lightC, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(size * 0.18, size * 0.18), Rotation = 45, ZIndex = 4, Parent = holder })
		new("UIStroke", { Thickness = math.max(1, size / 24), Color = rimC, Parent = stamp })
		local shine = disc("Shine", 0.1, Color3.new(1, 1, 1), 5, false, UDim2.fromScale(0.33, 0.3), 0.17)
		shine.BackgroundTransparency = 0.35
		shine.Rotation = -35
		return holder
	elseif kind == "egg" then
		-- an upright oval with a light spot
		local egg = disc("Egg", 0.82, c, 1, false, UDim2.fromScale(0.5, 0.52), 0.62)
		new("UIStroke", { Thickness = math.max(1.5, size / 14), Color = UI.LINE, Parent = egg })
		local spot = disc("Spot", 0.14, Color3.new(1, 1, 1), 2, false, UDim2.fromScale(0.4, 0.34), 0.1)
		spot.BackgroundTransparency = 0.3
		return holder
	elseif kind == "clock" then
		-- a round face with two hands (12 and 3 o'clock)
		local face = disc("Face", 0.82, c, 1)
		new("UIStroke", { Thickness = math.max(1.5, size / 14), Color = UI.LINE, Parent = face })
		new("Frame", { Name = "Hour", BackgroundColor3 = UI.LINE, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.38), Size = UDim2.fromOffset(math.max(2, size * 0.1), size * 0.26), ZIndex = 2, Parent = holder })
		new("Frame", { Name = "Minute", BackgroundColor3 = UI.LINE, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.62, 0.5), Size = UDim2.fromOffset(size * 0.28, math.max(2, size * 0.1)), ZIndex = 2, Parent = holder })
		return holder
	end
	if kind == "circle" then
		local f = block(size * 0.8, size * 0.8, 0)
		new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = f })
	elseif kind == "diamond" then
		block(size * 0.62, size * 0.62, 45)
	elseif kind == "star" then
		-- a 5-point star glyph (text, not an image): reads as a star, never as the Uncommon diamond
		local t = new("TextLabel", {
			BackgroundTransparency = 1,
			Size = UDim2.fromScale(1, 1),
			Text = utf8.char(0x2605),
			TextColor3 = c,
			TextScaled = true,
			Font = Enum.Font.GothamBold,
			Parent = holder,
		})
		new("UIStroke", { Thickness = math.max(1.5, size / 12), Color = UI.LINE, LineJoinMode = Enum.LineJoinMode.Round, Parent = t })
	elseif kind == "check" then
		block(size * 0.22, size * 0.45, -45, UDim2.fromScale(0.32, 0.6))
		block(size * 0.22, size * 0.8, 40, UDim2.fromScale(0.62, 0.45))
	elseif kind == "cross" then
		block(size * 0.22, size * 0.85, 45)
		block(size * 0.22, size * 0.85, -45)
	elseif kind == "arrow" then -- pointer fallback: a rotated square tip plus a ring
		block(size * 0.36, size * 0.36, 45, UDim2.fromScale(0.5, 0.3))
		local ring = new("Frame", {
			BackgroundTransparency = 1,
			AnchorPoint = Vector2.new(0.5, 0.5),
			Position = UDim2.fromScale(0.5, 0.62),
			Size = UDim2.fromOffset(size * 0.5, size * 0.5),
			Parent = holder,
		})
		new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = ring })
		new("UIStroke", { Thickness = 3, Color = c, Parent = ring })
	else
		block(size * 0.7, size * 0.7, 0)
	end
	return holder
end

-- Fallback when an image is missing or failed: a primitive glyph for the icons listed here, otherwise NOTHING.
-- There is deliberately no word table any more (it produced "Wish / Set / Bag / Pal / Love / Home Home",
-- docs/UI_TRACE.md): a word next to the caller's own label duplicates it, and a word alone is not an icon.
local FALLBACK_SHAPE = {
	check = "check", cross = "cross", star = "star", diamond = "diamond", hand = "arrow", coin = "coin",
	egg = "egg", egg_cracked = "egg", clock = "clock", home = "cottage",
	theme_classic = "cottage", theme_wildwest = "mesa", theme_modern = "tower",
	green = "leaf", shop = "bag", -- comfort F1: the likes bubble's Green / Shop family icons (UI.FAMILY) never go blank
	gem = "brilliant", -- M14 Part 3 C2: the earned-gem icon keeps a drawn gem (A2's fallback) when its image is missing
}
local FALLBACK_COLOR = { star = "amber", home = "cyan", theme_classic = "green", theme_wildwest = "amber", theme_modern = "cyan", green = "green", shop = "pink" }
local FALLBACK_RGB = { egg = Color3.fromRGB(255, 241, 214), egg_cracked = Color3.fromRGB(255, 241, 214) }
-- glyphs that still carry meaning beside a label inside a pack Button / Chip (the coin before a number, the level
-- star, the tick on Place / Done / Claim: comfort F1, so a green "Place" and a slate "Place" differ by more than
-- colour when the icon fails); every other failed icon in a labelled piece is simply hidden and the label re-centred
local KEEP_BESIDE_LABEL = { coin = true, star = true, check = true, gem = true } -- gem: the price unit beside a number, like coin

local function fallbackFor(name: string, size: number): GuiObject?
	local shape = FALLBACK_SHAPE[name]
	if not shape then
		return nil
	end
	local col = (FALLBACK_COLOR[name] and UI.familyColor(FALLBACK_COLOR[name])) or FALLBACK_RGB[name]
	return UI.shape(shape, size, col)
end

-- true when UI.icon(name) still draws something if its image fails (a glyph); false = it leaves a blank space
function UI.hasGlyph(name: string): boolean
	return FALLBACK_SHAPE[name] ~= nil
end

-- Icon with fallback. Returns a Frame (size x size) holding Image (+ a glyph "Fallback" when one exists; never a word).
-- onLoaded(ok) is called once the image settled, so a caller can close up the space of a blank icon. The holder also
-- gets the attribute IconLoaded (true / false) then.
function UI.icon(name: string, size: number, props: { [string]: any }?, onLoaded: ((boolean) -> ())?): Frame
	local holder = new("Frame", { Name = "Icon_" .. name, BackgroundTransparency = 1, Size = UDim2.fromOffset(size, size) })
	local fb = fallbackFor(name, size)
	if fb then
		fb.Name = "Fallback"
		fb.Size = UDim2.fromScale(1, 1)
		fb.Parent = holder
	end
	local img = new("ImageLabel", {
		Name = "Image",
		BackgroundTransparency = 1,
		Size = UDim2.fromScale(1, 1),
		Image = UI.imageFor(name),
		ScaleType = Enum.ScaleType.Fit,
		Visible = false,
		ZIndex = 2,
		Parent = holder,
	})
	if props then
		for k, v in props do
			(holder :: any)[k] = v
		end
	end
	UI.whenLoaded(img.Image, img, function(ok)
		if img.Parent then
			img.Visible = ok
			if fb then
				fb.Visible = not ok
			end
			holder:SetAttribute("IconLoaded", ok)
		end
		if onLoaded then
			onLoaded(ok)
		end
	end)
	return holder
end

-- A gold coin icon (UI.COIN_IMAGE over a code-drawn coin; the drawn coin stays if the image never loads).
function UI.coin(size: number, props: { [string]: any }?): Frame
	return UI.icon("coin", size, props)
end

-- M14 Part 4 (K1): { Home = n, Shop = n, Green = n } for a list of building ids (or { id = ... } entries); unknown ids
-- are skipped
function UI.classCounts(list: { any }): { [string]: number }
	local out = { Home = 0, Shop = 0, Green = 0 }
	for _, e in list do
		local id = if type(e) == "table" then e.id else e
		local b = Buildings and type(id) == "string" and Buildings.byId[id]
		if b and out[b.family] ~= nil then
			out[b.family] += 1
		end
	end
	return out
end

-- M14 Part 4 (K1): an egg's classes in one line, "Homes 5 · Shops 6 · Parks 3" drawn as the class icon (home / shop /
-- green images, glyph fallbacks) + count per class, a class with 0 left out. opts.words = true adds the plural word after
-- each count. Returns the Frame (attribute Words = the plain-text line, for QA) and its width in design px.
function UI.classSummary(counts: { [string]: number }, size: number?, opts: { [string]: any }?): (Frame, number)
	local sz = size or 13
	local o = opts or {}
	local isz = sz + 3
	local f = new("Frame", { Name = "Classes", BackgroundTransparency = 1, Size = UDim2.fromOffset(0, isz + 2) })
	local x = 0
	local words = {}
	for _, fam in UI.CLASS_ORDER do
		local n = counts[fam] or 0
		if n > 0 then
			if x > 0 then
				x += 8
			end
			local ic = UI.icon(UI.FAMILY[fam].icon, isz)
			ic.Name = "Icon" .. fam
			ic.Position = UDim2.fromOffset(x, 1)
			ic.Parent = f
			x += isz + 3
			local text = tostring(n) .. (if o.words then " " .. (if n == 1 then UI.FAMILY[fam].word else UI.CLASS_PLURAL[fam]) else "")
			local tw = UI.textWidth(text, sz) + 2
			UI.label(text, sz, { Name = "Count" .. fam, Position = UDim2.fromOffset(x, 0), Size = UDim2.fromOffset(tw, isz + 2),
				TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = o.color or Color3.new(1, 1, 1), Parent = f })
			x += tw
			table.insert(words, UI.CLASS_PLURAL[fam] .. " " .. tostring(n))
		end
	end
	f.Size = UDim2.fromOffset(x, isz + 2)
	f:SetAttribute("Words", table.concat(words, " · "))
	return f, x
end

-- A pack Button / Chip label: drop the room the pack reserved for its icon so the word sits centred again.
local function recentre(label: Instance)
	local pad = label:FindFirstChildOfClass("UIPadding")
	if pad then
		pad.PaddingLeft = pad.PaddingRight
	end
end

-- For pack pieces that own their ImageLabel (Button / Chip / IconButton icon, Card art). When the image fails:
--   * Button / Chip (a "Label" sibling): the icon (and its Vignette) hides and the label re-centres; coin / star are
--     replaced by their glyph instead (KEEP_BESIDE_LABEL). Never a second word.
--   * Card art (parent "Thumb"): the image hides; the art area stays clean (a 3D preview belongs there).
--   * IconButton (no label): the glyph if one exists, else the face stays empty (use UI.button for worded buttons).
function UI.guardImage(img: ImageLabel?, name: string)
	if not img then
		return
	end
	UI.whenLoaded(img.Image, img, function(ok)
		if ok or not img.Parent then
			return
		end
		local parent = img.Parent :: Instance
		local label = parent:FindFirstChild("Label")
		local hasLabel = label ~= nil and label:IsA("TextLabel")
		local fb = nil
		if parent.Name ~= "Thumb" and (not hasLabel or KEEP_BESIDE_LABEL[name]) then
			-- drawn at the image's design size (AbsoluteSize includes HUD / phone scale: a glyph drawn at that size in a
			-- design-size frame spilled over the text, QA 22 bug 6)
			fb = fallbackFor(name, if img.Size.X.Offset > 0 then img.Size.X.Offset else math.max(img.AbsoluteSize.X, 20))
		end
		img.Visible = false
		if not fb then
			local vig = parent:FindFirstChild("Vignette")
			if vig and vig:IsA("GuiObject") then
				vig.Visible = false
			end
			if hasLabel then
				recentre(label :: Instance)
			end
			return
		end
		fb.Name = "IconFallback"
		fb.AnchorPoint = img.AnchorPoint
		fb.Position = img.Position
		fb.Size = img.Size
		fb.ZIndex = img.ZIndex
		fb.Parent = parent
	end)
end

-- Rarity cue: shape + word (+ colour). Never colour alone. Six tiers (UI.RARITY).
-- variant: badge size "sm" (default), "md" (Rare / Legendary reveal) or "lg" (Mythic / Celestial reveal)
function UI.rarityTag(rarity: string, size: number?, variant: string?): Frame
	local r = UI.RARITY[rarity] or UI.RARITY.Common
	local word = if UI.RARITY[rarity] then rarity else "Common"
	local s = size or 28
	local f = new("Frame", { Name = "Rarity", BackgroundTransparency = 1, Size = UDim2.fromOffset(s + 124, s) })
	local shape = UI.shape(r.shape, s, UI.familyColor(r.color))
	shape.Parent = f
	local Badge = UI.Pack.Badge
	if Badge then
		local b = Badge.new({ text = word, variant = variant or "sm", family = r.color, static = true, shine = false, parent = f })
		b.Root.AnchorPoint = Vector2.new(0, 0.5)
		b.Root.Position = UDim2.new(0, s + 4, 0.5, 0)
	else
		UI.label(word, 15, { Position = UDim2.fromOffset(s + 4, 0), Size = UDim2.new(0, 100, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = f })
	end
	return f
end

-- Small inline cue for lists: shape + word on one line (no pack badge). Returns (frame, drawn width).
function UI.rarityInline(rarity: string, size: number, textSize: number, prefix: string?): (Frame, number)
	local r = UI.RARITY[rarity] or UI.RARITY.Common
	local word = (prefix or "") .. (if UI.RARITY[rarity] then rarity else "Common")
	local tw = math.ceil(#word * textSize * 0.56) + 6
	pcall(function()
		local b = game:GetService("TextService"):GetTextSize(word, textSize, UI.FONT, Vector2.new(1000, 100))
		tw = math.ceil(b.X) + 6
	end)
	local f = new("Frame", { Name = "RarityInline", BackgroundTransparency = 1, Size = UDim2.fromOffset(size + 4 + tw, math.max(size, textSize + 4)) })
	local shape = UI.shape(r.shape, size, UI.familyColor(r.color))
	shape.AnchorPoint = Vector2.new(0, 0.5)
	shape.Position = UDim2.new(0, 0, 0.5, 0)
	shape.Parent = f
	UI.label(word, textSize, { Name = "Word", Position = UDim2.fromOffset(size + 4, 0), Size = UDim2.new(0, tw, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = f })
	return f, size + 4 + tw
end

-- Theme cue: small icon (glyph fallback) + word on one line. Returns (frame, drawn width).
function UI.themeInline(theme: any, size: number, textSize: number): (Frame, number)
	local key = UI.themeKey(theme)
	local t = UI.THEME[key] or { word = tostring(key), icon = "theme_classic" }
	local tw = math.ceil(#t.word * textSize * 0.56) + 6
	pcall(function()
		local b = game:GetService("TextService"):GetTextSize(t.word, textSize, UI.FONT, Vector2.new(1000, 100))
		tw = math.ceil(b.X) + 6
	end)
	local f = new("Frame", { Name = "ThemeInline", BackgroundTransparency = 1, Size = UDim2.fromOffset(size + 4 + tw, math.max(size, textSize + 4)) })
	local ic = UI.icon(t.icon, size)
	ic.AnchorPoint = Vector2.new(0, 0.5)
	ic.Position = UDim2.new(0, 0, 0.5, 0)
	ic.Parent = f
	UI.label(t.word, textSize, { Name = "Word", Position = UDim2.fromOffset(size + 4, 0), Size = UDim2.new(0, tw, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = f })
	return f, size + 4 + tw
end

-- Lift a piece above its neighbours while keeping the relative order of its descendants (outline under fill).
function UI.raiseZ(obj: GuiObject, base: number)
	obj.ZIndex = base
	for _, d in obj:GetDescendants() do
		if d:IsA("GuiObject") then
			d.ZIndex = base + d.ZIndex
		end
	end
end

-- motion ---------------------------------------------------------------------------------------
UI.Motion = { reduced = false, profileReduced = false }
local motionChanged = Instance.new("BindableEvent")
UI.Motion.changed = motionChanged.Event
local function recomputeMotion()
	local osReduced = false
	pcall(function()
		osReduced = (GuiService :: any).ReducedMotionEnabled == true
	end)
	local v = UI.Motion.profileReduced or osReduced
	if v ~= UI.Motion.reduced then
		UI.Motion.reduced = v
		motionChanged:Fire(v)
	end
end
function UI.Motion.setProfile(on: boolean)
	UI.Motion.profileReduced = on == true
	recomputeMotion()
end
pcall(function()
	GuiService:GetPropertyChangedSignal("ReducedMotionEnabled"):Connect(recomputeMotion)
end)
recomputeMotion()

-- device words ---------------------------------------------------------------------------------
function UI.isTouch(): boolean
	return UserInputService.TouchEnabled and not UserInputService.MouseEnabled
end
function UI.verb(): string
	return if UI.isTouch() then "Tap" else "Click"
end

-- guis + scale ---------------------------------------------------------------------------------
-- Every Gui has a Root frame. Normally Root fills the safe area. UI.setPreview(Vector2) pins every Root to a
-- fixed-size frame (a SIMULATED phone frame for checks in Studio, not a device emulator).
UI.DESIGN = Vector2.new(844, 390)
UI.guis = {}
local previewSize: Vector2? = nil
local layoutChanged = Instance.new("BindableEvent")
UI.layoutChanged = layoutChanged.Event
local scales: { UIScale } = {}

function UI.rootSize(): Vector2
	if previewSize then
		return previewSize
	end
	local hud = UI.guis.Hud
	if hud and hud.Root.AbsoluteSize.X > 0 then
		return hud.Root.AbsoluteSize
	end
	return Workspace.CurrentCamera and Workspace.CurrentCamera.ViewportSize or UI.DESIGN
end

function UI.isPortrait(): boolean
	local s = UI.rootSize()
	return s.Y > s.X
end

-- Same formula as ShardUI AutoScale with design 844x390, min 1, max 1.6 (UI_PLAN), but measured on our Root so
-- the simulated preview frame scales like a phone.
function UI.scale(): number
	local s = UI.rootSize()
	local d = if s.Y > s.X then Vector2.new(390, 844) else UI.DESIGN
	return math.clamp(math.min(s.X / d.X, s.Y / d.Y), 1, 1.6)
end

function UI.addScale(obj: GuiObject): UIScale
	local sc = new("UIScale", { Name = "PhoneScale", Scale = UI.scale(), Parent = obj })
	table.insert(scales, sc)
	return sc
end

local function relayout()
	local sc = UI.scale()
	for i = #scales, 1, -1 do
		local s = scales[i]
		if s.Parent then
			s.Scale = sc
		else
			table.remove(scales, i)
		end
	end
	layoutChanged:Fire(UI.isPortrait(), sc)
end

function UI.makeGui(key: string, order: number, insets: Enum.ScreenInsets): any
	local pg = Players.LocalPlayer:WaitForChild("PlayerGui")
	local old = pg:FindFirstChild("HAC_" .. key)
	if old then
		old:Destroy()
	end
	local gui = new("ScreenGui", {
		Name = "HAC_" .. key,
		ResetOnSpawn = false,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		DisplayOrder = order,
		IgnoreGuiInset = false,
	})
	pcall(function()
		(gui :: any).SafeAreaCompatibility = Enum.SafeAreaCompatibility.None
	end)
	pcall(function()
		gui.ScreenInsets = insets
	end)
	local root = new("Frame", { Name = "Root", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = gui })
	gui.Parent = pg
	local entry = { Gui = gui, Root = root }
	UI.guis[key] = entry
	root:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		if key == "Hud" then
			relayout()
		end
	end)
	return entry
end

function UI.setPreview(size: Vector2?)
	previewSize = size
	for _, e in UI.guis do
		local root = e.Root
		local frame = root:FindFirstChild("PreviewFrame")
		if size then
			root.AnchorPoint = Vector2.new(0.5, 0.5)
			root.Position = UDim2.fromScale(0.5, 0.5)
			root.Size = UDim2.fromOffset(size.X, size.Y)
			root.ClipsDescendants = true
			if not frame then
				frame = new("UIStroke", { Name = "PreviewFrame", Thickness = 3, Color = Color3.fromRGB(255, 80, 80), Parent = root })
			end
		else
			root.AnchorPoint = Vector2.zero
			root.Position = UDim2.new()
			root.Size = UDim2.fromScale(1, 1)
			root.ClipsDescendants = false
			if frame then
				frame:Destroy()
			end
		end
	end
	relayout()
end

-- world pins ------------------------------------------------------------------------------------
-- Screen-space frames that follow a world point (Likes bubbles, ghost mark, emotes, coin pops, the "Your plot" tag).
-- Interaction prompts (cradles, shop, boards) are NOT pins: they live in Prompts.luau (distance-gated, size-clamped).
-- Used instead of
-- BillboardGuis: Studio's capture tool does not draw BillboardGuis, and pins keep input + pointer logic in one
-- ScreenGui. One RenderStepped loop, only while pins exist; each pin is a few vector ops.
local pinGui: ScreenGui? = nil
local pins: { any } = {}
local pinConn: RBXScriptConnection? = nil

local function pinLayer(): ScreenGui
	if pinGui and pinGui.Parent then
		return pinGui
	end
	local pg = Players.LocalPlayer:WaitForChild("PlayerGui")
	local old = pg:FindFirstChild("HAC_Pins")
	if old then
		old:Destroy()
	end
	pinGui = new("ScreenGui", { Name = "HAC_Pins", ResetOnSpawn = false, ZIndexBehavior = Enum.ZIndexBehavior.Sibling, DisplayOrder = 5, IgnoreGuiInset = true, Parent = pg })
	return pinGui :: ScreenGui
end
UI.pinLayer = pinLayer

-- drawn size of a pin frame (its PhoneScale applies)
local function pinSize(p): Vector2
	local sc = p.scale and p.scale.Scale or 1
	return Vector2.new(p.frame.Size.X.Offset, p.frame.Size.Y.Offset) * sc
end

-- M15 FX1 (RV5 N2; the older "bubble under the HUD's top row on a phone"): screen rectangles that world pins of a
-- group (the Likes bubbles) keep clear of: controls and HUD pieces they would otherwise sit UNDER (the pin layer is
-- drawn below the HUD). Each owner adds one function to UI.keepOut that returns its rects as { {x0, y0, x1, y1} } in
-- viewport px (AbsolutePosition + the top-bar inset): Placement its control blocks, Hud its visible pieces and the
-- coach / toast line. UI.keepOutRects() collects them (a failing provider is skipped).
UI.keepOut = {} :: { () -> { { number } } }
UI.ghostRect = nil :: (() -> { number }?)? -- M15 FX4: Placement's ghost box while a ghost is out (stepPins)
UI.qaGhostHides = 0 -- M15 FX4 (QA): frames x bubbles hidden because they would lie on the ghost
function UI.keepOutRects(): { { number } }
	local out = {}
	for _, fn in UI.keepOut do
		local ok, rects = pcall(fn)
		if ok and type(rects) == "table" then
			for _, r in rects do
				if type(r) == "table" and type(r[1]) == "number" and type(r[4]) == "number" then
					table.insert(out, r)
				end
			end
		end
	end
	return out
end

local function stepPins()
	local cam = Workspace.CurrentCamera
	local view = if pinGui then pinGui.AbsoluteSize else cam.ViewportSize
	local grouped: { [string]: { any } } = {}
	for i = #pins, 1, -1 do
		local p = pins[i]
		local f = p.frame
		if not f.Parent or p.dead then
			table.remove(pins, i)
		else
			local wp = if p.place then nil else p.getPos()
			local visible = false
			if p.place then
				-- opts.place(size, view) -> top-left (pin-layer px) or nil: the caller owns the whole rect, every frame,
				-- also while its world point is off screen (Comfort build R1: the ghost's reason card)
				if p.show then
					local okP, px, py = pcall(p.place, pinSize(p), view)
					if okP and type(px) == "number" and type(py) == "number" then
						visible = true
						p.sx, p.sy = math.floor(px + 0.5), math.floor(py + 0.5)
						if p.group then
							grouped[p.group] = grouped[p.group] or {}
							table.insert(grouped[p.group], p)
						else
							f.Position = UDim2.fromOffset(p.sx, p.sy)
						end
					end
				end
			elseif wp and p.show then
				local v, onScreen = cam:WorldToViewportPoint(wp)
				-- a clamped pin stays while its point is in front of the camera, even off screen (R1: the clamp used to
				-- switch off exactly when it was needed)
				if (onScreen or p.clamp) and v.Z > 0 and v.Z < (p.maxDistance or 150) then
					visible = true
					local x, y = v.X, v.Y
					if p.clamp then
						-- keep the whole panel inside the real viewport (its buttons must stay tappable)
						local sz = pinSize(p)
						local ap = f.AnchorPoint
						-- (M15 FX1: a panel wider or taller than the view (the select tray for a frame while Studio's
						-- device emulator turns to portrait) made max < min and math.clamp threw once: the upper bound
						-- never goes under the lower one)
						local lx, ly = sz.X * ap.X + 4, sz.Y * ap.Y + 4
						x = math.clamp(x, lx, math.max(lx, view.X - sz.X * (1 - ap.X) - 4))
						y = math.clamp(y, ly, math.max(ly, view.Y - sz.Y * (1 - ap.Y) - 4))
						-- opts.avoid() -> { {x0, y0, x1, y1} } (viewport px): controls the panel must never sit on (QA 22
						-- bug 12: the select tray's Close over Done). Step left of the rect, else above it.
						if p.avoid then
							local okA, rects = pcall(p.avoid)
							for _, r in (okA and type(rects) == "table" and rects) or {} do
								local px0, py0 = x - sz.X * ap.X, y - sz.Y * ap.Y
								if px0 < r[3] + 6 and px0 + sz.X > r[1] - 6 and py0 < r[4] + 6 and py0 + sz.Y > r[2] - 6 then
									local lx = r[1] - 6 - sz.X * (1 - ap.X)
									if lx - sz.X * ap.X >= 4 then
										x = lx
									else
										y = math.max(sz.Y * ap.Y + 4, r[2] - 6 - sz.Y * (1 - ap.Y))
									end
								end
							end
						end
					end
					p.sx, p.sy = math.floor(x + 0.5), math.floor(y + 0.5)
					if p.group then
						grouped[p.group] = grouped[p.group] or {}
						table.insert(grouped[p.group], p)
					else
						f.Position = UDim2.fromOffset(p.sx, p.sy)
					end
				end
			end
			if f.Visible ~= visible then
				f.Visible = visible
			end
		end
	end
	-- pins in one group (Likes bubbles) never touch: higher `priority` first (the ghost mark, then the ghost's own
	-- bubble), then lower ones keep their spot and higher ones step up. A `noStack` pin (a neighbour's compact star
	-- bubble while placing) never climbs over another: it hides instead, so nothing stacks over the ghost.
	-- M15 FX1: and none of them sits under a control or a HUD piece (UI.keepOut): a bubble that would is moved just
	-- below that piece, else beside it (left, then right), and hides when neither spot is free and on screen. A pin
	-- with its own `place` (the ghost's card) is not touched: its owner already keeps it clear.
	local keep: { { number } }? = nil
	-- M15 FX4 (Q7b N-R4): a `noStack` pin (a neighbour's compact bubble while placing) never lies on the ghost: it hides
	-- (UI.ghostRect: Placement's ghost box, viewport px = pin-layer px, nil without a ghost)
	local okG, gr = false, nil
	if UI.ghostRect then
		okG, gr = pcall(UI.ghostRect)
	end
	local ghostR: { number }? = if okG and type(gr) == "table" then gr else nil
	for _, list in grouped do
		table.sort(list, function(a, b)
			if (a.priority or 0) ~= (b.priority or 0) then
				return (a.priority or 0) > (b.priority or 0)
			end
			return a.sy > b.sy
		end)
		keep = keep or UI.keepOutRects()
		local placed = {}
		for _, p in list do
			local sz = pinSize(p)
			local ap = p.frame.AnchorPoint
			local x0 = p.sx - sz.X * ap.X
			local y = p.sy
			for _ = 1, 6 do
				local hit = nil
				for _, r in placed do
					local top = y - sz.Y * ap.Y
					if x0 < r.x1 + 6 and x0 + sz.X > r.x0 - 6 and top < r.y1 + 6 and top + sz.Y > r.y0 - 6 then
						hit = r
						break
					end
				end
				if not hit then
					break
				end
				if p.noStack then
					y = nil
					break
				end
				y = hit.y0 - 6 - sz.Y * (1 - ap.Y)
			end
			if y == nil then
				p.frame.Visible = false
				continue
			end
			local top = y - sz.Y * ap.Y
			if p.noStack and ghostR and x0 < ghostR[3] and x0 + sz.X > ghostR[1] and top < ghostR[4] and top + sz.Y > ghostR[2] then
				UI.qaGhostHides += 1
				p.frame.Visible = false
				continue
			end
			if not p.place then
				-- (FX1: and whole on screen: a bubble over a building at the screen's edge was cut by that edge)
				local cx0 = math.clamp(x0, 4, math.max(4, view.X - sz.X - 4))
				local ct = math.clamp(top, 4, math.max(4, view.Y - sz.Y - 4))
				if cx0 ~= x0 or ct ~= top then
					x0, top = cx0, ct
					p.sx = math.floor(x0 + sz.X * ap.X + 0.5)
					y = top + sz.Y * ap.Y
					-- (pushed back in onto another pin of the group, e.g. the ghost's card right under the screen's top:
					-- it hides, like a bubble with no room)
					local onPin = false
					for _, r in placed do
						if x0 < r.x1 + 6 and x0 + sz.X > r.x0 - 6 and top < r.y1 + 6 and top + sz.Y > r.y0 - 6 then
							onPin = true
							break
						end
					end
					if onPin then
						p.frame.Visible = false
						continue
					end
				end
			end
			if not p.place and keep and #keep > 0 then
				local function over(r: { number }, xx: number, tt: number): boolean
					return xx < r[3] + 4 and xx + sz.X > r[1] - 4 and tt < r[4] + 4 and tt + sz.Y > r[2] - 4
				end
				local hitK = nil
				for _, r in keep do
					if over(r, x0, top) then
						hitK = r
						break
					end
				end
				if hitK then
					local function free(xx: number, tt: number): boolean
						if xx < 2 or tt < 2 or xx + sz.X > view.X - 2 or tt + sz.Y > view.Y - 2 then
							return false
						end
						for _, r in keep :: { { number } } do
							if over(r, xx, tt) then
								return false
							end
						end
						for _, r in placed do
							if xx < r.x1 + 6 and xx + sz.X > r.x0 - 6 and tt < r.y1 + 6 and tt + sz.Y > r.y0 - 6 then
								return false
							end
						end
						return true
					end
					local moved = false
					for _, c in { { x0, hitK[4] + 6 }, { hitK[1] - 6 - sz.X, top }, { hitK[3] + 6, top } } do
						if free(c[1], c[2]) then
							x0, top, moved = c[1], c[2], true
							break
						end
					end
					if not moved then
						p.frame.Visible = false
						continue
					end
					p.sx = math.floor(x0 + sz.X * ap.X + 0.5)
					y = top + sz.Y * ap.Y
				end
			end
			table.insert(placed, { x0 = x0, x1 = x0 + sz.X, y0 = top, y1 = top + sz.Y })
			p.frame.Position = UDim2.fromOffset(p.sx, math.floor(y + 0.5))
		end
	end
	if #pins == 0 and pinConn then
		pinConn:Disconnect()
		pinConn = nil
	end
end

-- frame: AnchorPoint is honoured (use (0.5, 1) to sit above the point). getPos returns a world Vector3 or nil.
-- opts: {clamp = true} keeps the frame inside the viewport; {group = "likes"} separates overlapping pins
-- ({priority = n}: placed first; {noStack = true}: hides instead of stepping up over another pin of the group);
-- {place = function(size: Vector2, view: Vector2) -> (x, y)?}: the caller computes the frame's position itself every
-- frame (x, y = where its AnchorPoint goes, pin-layer px = viewport px; nil hides it); getPos / clamp are then unused.
function UI.pin(frame: GuiObject, getPos: () -> Vector3?, maxDistance: number?, opts: any?): any
	local p = { frame = frame, getPos = getPos, maxDistance = maxDistance, show = true, clamp = opts and opts.clamp, group = opts and opts.group,
		priority = opts and opts.priority, noStack = opts and opts.noStack, avoid = opts and opts.avoid, place = opts and opts.place }
	frame.Parent = pinLayer()
	frame.Visible = false
	p.scale = UI.addScale(frame)
	table.insert(pins, p)
	if not pinConn then
		pinConn = game:GetService("RunService").RenderStepped:Connect(stepPins)
	end
	function p:Destroy()
		p.dead = true
		frame:Destroy()
	end
	return p
end

function UI.partPos(part: Instance?, offset: Vector3): () -> Vector3?
	return function()
		if part and part.Parent and part:IsA("BasePart") then
			return part.Position + offset
		end
		return nil
	end
end

-- tutorial targets -------------------------------------------------------------------------------
UI.TARGET_TAG = "HAC_TutorialTarget"
function UI.tagTarget(obj: GuiObject, name: string)
	obj:SetAttribute("TutorialTarget", name)
	CollectionService:AddTag(obj, UI.TARGET_TAG)
end
function UI.findTarget(name: string): GuiObject?
	for _, o in CollectionService:GetTagged(UI.TARGET_TAG) do
		if o:GetAttribute("TutorialTarget") == name and o:IsA("GuiObject") and o.Visible and o.AbsoluteSize.X > 0 then
			local p = o.Parent
			local visible = true
			while p and not p:IsA("LayerCollector") do
				if p:IsA("GuiObject") and not p.Visible then
					visible = false
					break
				end
				p = p.Parent
			end
			if visible and p and (not p:IsA("ScreenGui") or (p :: ScreenGui).Enabled) then
				return o
			end
		end
	end
	return nil
end

-- small helpers ------------------------------------------------------------------------------------
function UI.debounce(fn: (...any) -> (), seconds: number?): (...any) -> ()
	local last = 0
	return function(...)
		local t = os.clock()
		if t - last < (seconds or 0.3) then
			return
		end
		last = t
		fn(...)
	end
end

-- hatch time word from server seconds: "1 min", "5 min", "15 min", "30 min", "25 s"
function UI.hatchWord(seconds: number): string
	seconds = math.max(0, math.floor(seconds + 0.5))
	if seconds < 60 then
		return seconds .. " s"
	elseif seconds > 90 * 60 then
		-- never "135 min": hours (one decimal under 10 h), then days
		local h = seconds / 3600
		if h >= 48 then
			return math.ceil(seconds / 86400) .. " days"
		end
		return (if h < 10 then string.format("%g", math.ceil(h * 2) / 2) else tostring(math.ceil(h))) .. " h"
	end
	if seconds < 300 and seconds % 60 ~= 0 then
		-- short timers exactly (QA 23: 90 s is "1 min 30 s", not "2 min")
		return (seconds // 60) .. " min " .. (seconds % 60) .. " s"
	end
	return math.ceil(seconds / 60) .. " min"
end

-- a wait in words ("under a minute", "about 12 min", "about 3 hours", "about 4 days"): never more than 90 minutes in
-- minutes (same rule as ShopPanel.minutesWord)
function UI.waitWord(seconds: number): string
	seconds = math.max(0, tonumber(seconds) or 0)
	if seconds < 60 then
		return "under a minute"
	elseif seconds >= 2 * 86400 then
		return "about " .. math.ceil(seconds / 86400) .. " days"
	elseif seconds > 90 * 60 then
		return "about " .. math.ceil(seconds / 3600) .. " hours"
	end
	return "about " .. math.ceil(seconds / 60) .. " min"
end

-- M13 B41 (D11): every coin number on screen. Below 1,000 whole; then K .. Dc with three significant digits; from 1e36
-- scientific ("1.23e40"); no upper limit. A balance rounds DOWN (default); a price passes up = true and rounds UP, so a
-- shown price is never below the real one (1,001 -> "1.01K", and a balance of 1,999 -> "1.99K").
local SUFFIX = { "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc" }
local function sig3(v: number, up: boolean?): (number, number)
	-- v >= 1: v rounded to three significant digits in the given direction, and its decimals (2, 1 or 0)
	local d = if v < 10 then 2 elseif v < 100 then 1 else 0
	local f = 10 ^ d
	local x = v * f
	x = if up then math.ceil(x - 1e-9) else math.floor(x + 1e-9)
	return x / f, d
end
local function trimmed(v: number, d: number): string
	local s = string.format("%." .. d .. "f", v)
	return if d > 0 then (s:gsub("0+$", ""):gsub("%.$", "")) else s
end
function UI.shortNumber(n: number, up: boolean?): string
	n = tonumber(n) or 0
	if n ~= n or n < 0 then
		n = 0
	elseif n == math.huge then
		return "\u{221E}"
	end
	if n < 1000 then
		local w = if up then math.ceil(n - 1e-9) else math.floor(n)
		if w < 1000 then
			return tostring(math.max(0, w))
		end
		n = w
	end
	local k = 0
	while k < #SUFFIX and n >= 10 ^ (3 * (k + 1)) do
		k += 1
	end
	if n < 10 ^ (3 * (k + 1)) then
		local v, d = sig3(n / 10 ^ (3 * k), up)
		if v < 1000 then
			return trimmed(v, d) .. SUFFIX[k]
		elseif k < #SUFFIX then
			return "1" .. SUFFIX[k + 1] -- a price just under the next step rounds up to it
		end
	end
	local e = math.floor(math.log10(n))
	if 10 ^ e > n then
		e -= 1
	elseif 10 ^ (e + 1) <= n then
		e += 1
	end
	local m, d = sig3(n / 10 ^ e, up)
	if m >= 10 then
		m, d, e = 1, 2, e + 1
	end
	return trimmed(m, d) .. "e" .. e
end

-- the same, rounded up: a price (D11)
function UI.priceNumber(n: number): string
	return UI.shortNumber(n, true)
end

-- self-check at load (pure; a broken rule stops the client module here, where it is easy to see)
do
	for _, c in {
		{ 999, false, "999" }, { 1000, false, "1K" }, { 1500, false, "1.5K" }, { 999999, false, "999K" }, { 999999, true, "1M" },
		{ 1e6, false, "1M" }, { 1.2345e9, false, "1.23B" }, { 1.2345e9, true, "1.24B" }, { 1e15, false, "1Qa" },
		{ 1e36, false, "1e36" }, { 1e40, false, "1e40" }, { 1001, true, "1.01K" }, { 1999, false, "1.99K" },
		{ 999.5, true, "1K" }, { 25, true, "25" }, { 0, false, "0" }, { 2.5e6, true, "2.5M" }, { 3.2e9, false, "3.2B" },
		{ 123456, true, "124K" }, { 9.999e35, true, "1e36" }, { 1.2345e40, false, "1.23e40" },
	} do
		local got = UI.shortNumber(c[1], c[2])
		assert(got == c[3], `UI.shortNumber({c[1]}, {c[2]}) = {got}, want {c[3]}`)
	end
end

function UI.mmss(seconds: number): string
	seconds = math.max(0, math.ceil(seconds))
	return string.format("%d:%02d", seconds // 60, seconds % 60)
end

-- labelled pieces (docs/UI_TRACE.md "Shared API") ----------------------------------------------------------------
-- ONE label, inside the piece. `icon` is an icon KEY ("check", "coin", ...), never an image id; it is optional
-- decoration in front of the word, and when it fails it disappears (label re-centred) - coin / star / check keep a glyph.
local TextService = game:GetService("TextService")
-- pack metrics (ShardUI Button/Button and Chip/Chip SIZES): text px, side padding, icon px, icon gap, outline height
local BUTTON_METRICS = {
	sm = { text = 17, padX = 18, icon = 28, gap = 6, h = 55 },
	md = { text = 22, padX = 30, icon = 38, gap = 8, h = 72 },
	big = { text = 32, padX = 46, icon = 54, gap = 10, h = 99 },
}
local CHIP_METRICS = {
	sm = { text = 16, padX = 14, icon = 24, gap = 8, h = 51 },
	md = { text = 20, padX = 20, icon = 32, gap = 10, h = 64 },
	lg = { text = 26, padX = 26, icon = 42, gap = 12, h = 80 },
}

function UI.textWidth(text: string, size: number): number
	local ok, b = pcall(TextService.GetTextSize, TextService, text, size, UI.FONT, Vector2.new(10000, 1000))
	return if ok then math.ceil(b.X) else math.ceil(#text * size * 0.56)
end

-- drawn width the pack gives a Button (kind "button", default) or Chip (kind "chip") for this text when no width is set
function UI.pieceWidth(text: string, withIcon: boolean?, variant: string?, kind: string?): number
	local t = if kind == "chip" then CHIP_METRICS else BUTTON_METRICS
	local m = t[variant or "sm"] or t.sm
	return UI.textWidth(text, m.text) + m.padX * 2 + (if withIcon then m.icon + m.gap else 0)
end

local function iconImage(key: string?): string?
	if not key then
		return nil
	end
	local image = UI.imageFor(key)
	return if image ~= "" then image else nil
end

local function clickFn(opts: { [string]: any }): (() -> ())?
	local f = opts.onClick
	if not f or opts.disabled then
		return nil
	end
	if opts.debounce == false then
		return f
	end
	return UI.debounce(f, if type(opts.debounce) == "number" then opts.debounce else nil)
end

-- Pack-less stand-in (pack missing): same fields the callers use (Root, Face, Label, SetSelected, Disable, Destroy).
local function plainPiece(opts: { [string]: any }, m: { [string]: number }, click: (() -> ())?, defaultFamily: string): any
	local family = if opts.disabled then "slate" else (opts.family or defaultFamily)
	local text = opts.text or ""
	local w = opts.width or (UI.textWidth(text, m.text) + m.padX * 2)
	local root = new("TextButton", { Name = "Piece", Text = "", AutoButtonColor = click ~= nil, Active = click ~= nil, BackgroundColor3 = UI.familyColor(family), Size = UDim2.fromOffset(w, m.h), Parent = opts.parent })
	new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = root })
	new("UIStroke", { Thickness = 3, Color = UI.LINE, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = root })
	local label = UI.label(text, m.text, { Name = "Label", Size = UDim2.fromScale(1, 1), TextColor3 = opts.color or Color3.new(1, 1, 1), Parent = root })
	if click then
		root.MouseButton1Click:Connect(click)
	end
	local piece = { Root = root, Face = root, Label = label }
	function piece:SetSelected(on: boolean, fam: string?)
		root.BackgroundColor3 = UI.familyColor(if on then (fam or "cyan") else family)
		return piece
	end
	function piece:Disable()
		root.Active = false
		root.AutoButtonColor = false
		root.BackgroundColor3 = UI.familyColor("slate")
	end
	function piece:Destroy()
		root:Destroy()
	end
	if opts.selected then
		piece:SetSelected(true, opts.selectedFamily)
	end
	return piece
end

-- QA 22 bug 6: the pack places a piece's icon from the width of its FIRST text ("0"); a wider text later ("250K") then
-- slid under the coin. Re-place the icon (image, glyph fallback, vignette) against the current text on every change.
local function keepIconBesideText(gem: any, m: { [string]: number })
	local face, lbl = gem and gem.Face, gem and gem.Label
	if not (face and lbl and lbl:IsA("TextLabel")) then
		return
	end
	local function place()
		local xoff = (m.icon + m.gap) / 2 - UI.textWidth(lbl.Text, lbl.TextSize) / 2 - m.gap
		for _, nm in { "Icon", "IconFallback" } do
			local o = face:FindFirstChild(nm)
			if o and o:IsA("GuiObject") then
				o.AnchorPoint = Vector2.new(1, 0.5)
				o.Position = UDim2.new(0.5, xoff, 0.5, 0)
			end
		end
		local vig = face:FindFirstChild("Vignette")
		if vig and vig:IsA("GuiObject") then
			vig.Position = UDim2.new(0.5, xoff - m.icon / 2, 0.5, 0)
		end
	end
	lbl:GetPropertyChangedSignal("Text"):Connect(place)
	face.ChildAdded:Connect(function(c)
		if c.Name == "IconFallback" then
			task.defer(place)
		end
	end)
	place()
end

local function finishPiece(gem: any, opts: { [string]: any }): any
	if opts.name then
		gem.Root.Name = opts.name
	end
	if opts.layoutOrder then
		gem.Root.LayoutOrder = opts.layoutOrder
	end
	if opts.position then
		gem.Root.Position = opts.position
	end
	if opts.target then
		UI.tagTarget(gem.Root, opts.target)
	end
	return gem
end

-- UI.button{ text, icon?, variant = "sm", family = "cyan", width?, disabled?, selected?, selectedFamily?, shine?,
--            parent?, onClick?, debounce? (seconds, or false), name?, layoutOrder?, position?, target? } -> gem
-- gem = the pack Gem: .Root (the button), .Face, .Label (the ONE word), :SetSelected(on, family?), :Disable().
function UI.button(opts: { [string]: any }): any
	local variant = opts.variant or "sm"
	local image = iconImage(opts.icon)
	local click = clickFn(opts)
	local Button = UI.Pack.Button
	local gem
	if Button then
		gem = Button.new({
			text = opts.text or "",
			variant = variant,
			family = opts.family or "cyan",
			width = opts.width,
			icon = image,
			shine = if opts.shine == nil then not UI.Motion.reduced else opts.shine,
			disabled = opts.disabled,
			selected = opts.selected,
			selectedFamily = opts.selectedFamily,
			parent = opts.parent,
			onClick = click,
		})
		if image then
			UI.guardImage(gem.Face and gem.Face:FindFirstChild("Icon"), opts.icon)
			keepIconBesideText(gem, BUTTON_METRICS[variant] or BUTTON_METRICS.sm)
		end
	else
		gem = plainPiece(opts, BUTTON_METRICS[variant] or BUTTON_METRICS.sm, click, "cyan")
	end
	return finishPiece(gem, opts)
end

-- A tab is a button with one word; `selected = true` marks the current one (pack: cyan unless selectedFamily).
UI.tab = UI.button

-- UI.chip{ text, icon?, variant = "sm", family = "slate", color? (text, default white), width?, onClick? (else static),
--          parent?, name?, layoutOrder?, position?, target? } -> gem (.Root, .Face, .Label)
function UI.chip(opts: { [string]: any }): any
	local variant = opts.variant or "sm"
	local image = iconImage(opts.icon)
	local click = clickFn(opts)
	local Chip = UI.Pack.Chip
	local gem
	if Chip then
		gem = Chip.new({
			text = opts.text or "",
			icon = image,
			variant = variant,
			family = opts.family or "slate",
			color = opts.color or Color3.new(1, 1, 1),
			static = click == nil,
			shine = false,
			width = opts.width,
			parent = opts.parent,
			onClick = click,
		})
		if image then
			UI.guardImage(gem.Face and gem.Face:FindFirstChild("Icon"), opts.icon)
			keepIconBesideText(gem, CHIP_METRICS[variant] or CHIP_METRICS.sm)
		end
	else
		gem = plainPiece(opts, CHIP_METRICS[variant] or CHIP_METRICS.sm, click, "slate")
	end
	return finishPiece(gem, opts)
end

-- Worded control for the placing bar, select tray and similar rows (lead ruling after QA 22 bug 13): ONE word inside
-- the button, no caption under it, no icon (so it looks the same whether icons load or fail), 88 x 55 design px (>= 44
-- px drawn at phone scale). opts: word, family, onClick, name, width?. The word is the gem's Label (TextScaled down to 12
-- for "Free move"). Returns (gem, column frame sized to the button) so old call sites keep working.
function UI.iconButtonWithWord(opts: { [string]: any }): (any, Frame)
	local w = opts.width or 88
	local h = BUTTON_METRICS.sm.h
	local col = new("Frame", { Name = opts.name or "IconCol", BackgroundTransparency = 1, Size = UDim2.fromOffset(w, h) })
	local gem = UI.button({ text = opts.word, variant = "sm", family = opts.family or "slate", width = w, shine = false, parent = col, onClick = opts.onClick })
	gem.Root.Position = UDim2.fromOffset(0, 0)
	local lbl = gem.Label
	if lbl and lbl:IsA("TextLabel") then
		local pad = lbl:FindFirstChildOfClass("UIPadding")
		if pad then
			pad.PaddingLeft, pad.PaddingRight = UDim.new(0, 6), UDim.new(0, 6)
		end
		lbl.TextScaled = true
		new("UITextSizeConstraint", { MaxTextSize = BUTTON_METRICS.sm.text, MinTextSize = 12, Parent = lbl })
	end
	return gem, col
end

return UI
