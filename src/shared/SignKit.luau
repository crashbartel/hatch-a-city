--!strict
-- M15 Part B (SG1, docs/M15_PART_B_PLAN.md 4.2, docs/m15/SG1_sign_kit.md): ONE sign style for every word in the world.
-- A style fixes the board colour, the edge colour, the text colour, the font, the text height IN STUDS and the padding;
-- SignKit.boardSize says how big a board a word needs at that height, so a word never shrinks to fit its board (the
-- caller sizes the board from the word). SignKit.apply puts one face on a part: a SurfaceGui that draws the board
-- (edge + fill) AND the text, self-lit (LightInfluence 0), so at night the board stays with its words instead of the
-- part going dark under floating text. Plain parts only; the street_v1 hardware meshes are not needed by anything here.
-- Used by the Studio recipes (require ReplicatedStorage.HAC.Shared.SignKit, like Shared.Grid) and by client code.
-- Text height = TextBounds.Y / PixelsPerStud; FredokaOne's TextBounds.Y equals its TextSize (measured in Studio,
-- 2026-11-22), so TextSize = height * PPS. A TextSize is at most 100 px, so a height is at most 100 / PPS = 2.0 studs.

local TextService = game:GetService("TextService")

local SignKit = {}

SignKit.PPS = 50 -- pixels per stud on every sign face (as the signs of today)
SignKit.FONT = Enum.Font.FredokaOne
SignKit.MAX_DISTANCE = 400
SignKit.EDGE = 0.1 -- studs: the edge band drawn inside the board's outline (part of the padding)

export type Style = {
	board: string, -- fill colour (hex)
	edge: string?, -- edge band colour (hex); nil = no edge
	text: string, -- text colour (hex)
	height: number, -- text height in studs
	padX: number, -- studs between the text and the board's left / right edge
	padY: number, -- studs between the text and the board's top / bottom edge
	readAt: number, -- studs: the walking distance it must read from (plan 4.2; BI1's rule 1.2 -> 40, 2.0 -> 80)
	fit: string?, -- nil = fixed height (a word never shrinks); "shrink" = live text (display names) may get smaller
	fade: boolean?, -- M15 PB ST3: a sign of this style on a NON-colliding board is a sign unit the camera fades
}

-- plan 4.2: the styles; colours are the street's palette (studio/BuildStreet.luau PALETTE)
-- M15 PB ST3 fix round 2 part 2 (R15-55): `fade = true` on the styles of the signs that hang over walking lines (street
-- names, wayfinding arms, plot number blades and name plates); see SignKit.markUnit
SignKit.STYLES = {
	street = { board = "#2E7D5B", edge = "#1E5A40", text = "#FFF6E0", height = 2.0, padX = 0.6, padY = 0.3, readAt = 80, fade = true },
	shop = { board = "#FFFBF0", edge = "#C8414B", text = "#C8414B", height = 2.0, padX = 0.6, padY = 0.3, readAt = 80 },
	counter = { board = "#FFFBF0", edge = "#C8414B", text = "#C8414B", height = 1.3, padX = 0.4, padY = 0.2, readAt = 40 },
	wayfinding = { board = "#2E7D5B", edge = "#1E5A40", text = "#FFF6E0", height = 1.2, padX = 0.4, padY = 0.2, readAt = 40, fade = true },
	boardHeader = { board = "#2E7D5B", edge = "#1E5A40", text = "#FFF6E0", height = 2.0, padX = 0.6, padY = 0.3, readAt = 80 },
	boardTitle = { board = "#3FA7A0", edge = "#2B7C76", text = "#FFF6E0", height = 1.3, padX = 0.4, padY = 0.15, readAt = 40 },
	-- M15 PB SG2: the plot number is a two-sided blade now (BuildWorld entrancePost); it takes the street blade's edge band
	plotNumber = { board = "#2E7D5B", edge = "#1E5A40", text = "#FFF6E0", height = 2.0, padX = 0.3, padY = 0.3, readAt = 80, fade = true },
	plotOwner = { board = "#FFFAEB", edge = "#A8714A", text = "#463228", height = 0.9, padX = 0.3, padY = 0.2, readAt = 20, fit = "shrink", fade = true },
} :: { [string]: Style }

-- the rows of the leaderboards and the stock board (src/client/Boards.luau): their own layout, the kit's font and panel
SignKit.PANEL = { board = "#2E4A5C", text = "#FFF6E0" }

-- M15 PB SG2: the Egg Shop stock board (studio/BuildStreet.luau builds it, src/client/Boards.luau draws its rows). SG1
-- measured its rows at 0.16 to 0.28 studs on the old 3.6 x 4 board. Fix round 1 (lead R15-50 C): rows of `text` =
-- 0.66 studs, never under `minText` 0.60 (0.52 did not read on the emulated phone at 20). The longest row ("Traditional
-- Japanese egg: Opens after Rebirth 3") is 19.2 x the height wide: one line at 0.70 needs a 14.8-wide board, which at
-- the north end of the shop front hid the left half of "Garden Stall" from the street (SG2 capture F20), so the board
-- is 12 wide and a row too long for it wraps onto a second line (two rows today: `lines` = 12 lines of text). A tenth egg
-- row (two more lines) steps every line down to 0.60. A notice board on two legs at the north end of the shop front
-- (BuildStreet): `z` its plane, `xFromFacade` its west edge, `y0` the panel's foot. `edge` = the kit's band drawn by the
-- rows gui; `icon` = the egg icon column (px, as Boards draws it).
SignKit.STOCK_BOARD = { w = 12.0, h = 9.4, y0 = 1.0, z = -19.0, xFromFacade = 0.5, text = 0.66, minText = 0.60, lines = 12,
	padX = 10, padY = 8, gap = 2, icon = 38, edge = "#1E5A40" }

-- M15 PB SG2: one blade size for every plot number ("1".."6" at the plotNumber height), so the six blades match
function SignKit.plotBladeSize(): Vector2
	local w, h = 0, 0
	for n = 1, 6 do
		local b = SignKit.boardSize("plotNumber", tostring(n))
		w, h = math.max(w, b.X), math.max(h, b.Y)
	end
	return Vector2.new(w, h)
end

-- the fixed words of the world and their style (plan 4.2; "Park" is the one new word). Owner names are live text.
SignKit.WORDS = {
	{ "Maple Lane", "street" },
	{ "Egg Shop", "shop" }, { "Garden Stall", "shop" }, { "Santa", "shop" },
	{ "Standard Eggs", "counter" }, { "Premium Eggs", "counter" }, { "In stock now", "counter" },
	{ "Egg Shop", "wayfinding" }, { "Town Board", "wayfinding" }, { "Park", "wayfinding" },
	{ "Town Board", "boardHeader" },
	{ "City Level", "boardTitle" }, { "Coins Earned", "boardTitle" },
	{ "1", "plotNumber" }, { "2", "plotNumber" }, { "3", "plotNumber" }, { "4", "plotNumber" }, { "5", "plotNumber" }, { "6", "plotNumber" },
}

local function style(name: string): Style
	local s = SignKit.STYLES[name]
	assert(s, "SignKit: no style " .. tostring(name))
	return s
end
SignKit.style = style

function SignKit.textSize(name: string): number -- px on a PPS face
	return math.floor(style(name).height * SignKit.PPS + 0.5)
end

-- width of `text` in studs at the style's height (TextService at 100 px, scaled: FredokaOne scales linearly)
function SignKit.textWidth(name: string, text: string): number
	local h = style(name).height
	local ok, v = pcall(TextService.GetTextSize, TextService, text, 100, SignKit.FONT, Vector2.new(100000, 1000))
	local w100 = if ok then (v :: Vector2).X else #text * 60 -- fallback: a generous 0.6 per character
	return w100 / 100 * h
end

local function up(x: number): number -- board sizes round UP to 0.05 studs
	return math.ceil(x * 20 - 1e-6) / 20
end

-- the board a word needs at its style's height: Vector2(width, height) in studs
function SignKit.boardSize(name: string, text: string): Vector2
	local s = style(name)
	return Vector2.new(up(SignKit.textWidth(name, text) + 2 * s.padX), up(s.height + 2 * s.padY))
end

-- does `text` fit a face w x h (studs) at the style's height, padding included?
function SignKit.fits(name: string, text: string, w: number, h: number): boolean
	local need = SignKit.boardSize(name, text)
	return need.X <= w + 1e-3 and need.Y <= h + 1e-3
end

-- the face of a part as (width, height) in studs, the way a SurfaceGui on that face sees it
function SignKit.faceSize(part: BasePart, face: Enum.NormalId): Vector2
	local s = part.Size
	if face == Enum.NormalId.Front or face == Enum.NormalId.Back then
		return Vector2.new(s.X, s.Y)
	elseif face == Enum.NormalId.Left or face == Enum.NormalId.Right then
		return Vector2.new(s.Z, s.Y)
	end
	return Vector2.new(s.X, s.Z)
end

-- M15 PB ST3 fix round 2 part 2 (R15-55, RE1 SF3): sign units for the client's sign fade (src/client/SignFade.luau).
-- markUnit tags `inst` with SIGN_UNIT_TAG (CollectionService; tags are saved with the place and replicate); `group`
-- (optional, attribute SignUnit) joins separate siblings into ONE unit (a fingerpost's pole, arms and tips; a blade's
-- board, post and caps): SignFade fades every tagged instance with the same group under the same parent together, and a
-- tagged instance's descendants with it. apply() marks its own sign by itself when the style has `fade` and the board
-- does NOT collide (Roblox's camera stops in front of a colliding board, so only a non-colliding one can end up in front
-- of the lens): the board's Model when the board already sits in a Model (the plot's EntrancePost: blade, plate, collar,
-- brackets), else the board part (a recipe that builds the hardware as siblings passes the group, see BuildStreet). A
-- part that already carries a group keeps it. opts.unit = false: never mark; opts.unit = an Instance: mark that one.
SignKit.SIGN_UNIT_TAG = "HAC_SignUnit"
function SignKit.markUnit(inst: Instance, group: string?)
	game:GetService("CollectionService"):AddTag(inst, SignKit.SIGN_UNIT_TAG)
	if group then
		inst:SetAttribute("SignUnit", group)
	end
end
-- the instance apply() marks for `part`, or nil (pure apart from reading the part; SignKitSpec pins it)
function SignKit.unitRoot(part: BasePart, styleName: string): Instance?
	local s = SignKit.STYLES[styleName]
	if not (s and s.fade) or part.CanCollide then
		return nil
	end
	local p = part.Parent
	if p and p:IsA("Model") then
		return p
	end
	return part
end

-- One sign face: SurfaceGui "Label<Face>" on `part` with Frame "Board" (edge + fill) and TextLabel `opts.name` ("Text").
-- opts.board = false leaves the board out (the part's own surface shows). Returns the SurfaceGui and whether the word
-- fits the face at full height. A fixed-height word that does not fit is still drawn at full height (never shrunk) and
-- warns: the caller's board is too small, make it SignKit.boardSize.
function SignKit.apply(part: BasePart, face: Enum.NormalId, name: string, text: string, opts: { name: string?, board: boolean?, unit: any? }?): (SurfaceGui, boolean)
	local s = style(name)
	local o = opts or {}
	-- M15 PB ST3 (R15-55): the sign registers itself as a sign unit (see SignKit.markUnit / unitRoot). Fix round 3
	-- (R15-57): opts.unit = an Instance names the unit's root itself (the gate's SignFace: the board, not its whole arch)
	if typeof(o.unit) == "Instance" then
		SignKit.markUnit(o.unit)
	elseif o.unit ~= false then
		local root = SignKit.unitRoot(part, name)
		if root then
			SignKit.markUnit(root)
		end
	end
	local pps = SignKit.PPS
	local fs = SignKit.faceSize(part, face)
	local ok = text == "" or SignKit.fits(name, text, fs.X, fs.Y)
	if not ok and s.fit ~= "shrink" then
		warn(`[HAC] SignKit: "{text}" ({name}) needs {SignKit.boardSize(name, text)}, face is {fs} on {part:GetFullName()}`)
	end
	local g = Instance.new("SurfaceGui")
	g.Name = "Label" .. face.Name
	g.Face = face
	g.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	g.PixelsPerStud = pps
	g.LightInfluence = 0 -- self-lit: board and words read the same by day and at night
	g.MaxDistance = SignKit.MAX_DISTANCE
	g.ClipsDescendants = true
	g.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	if o.board ~= false then
		local b = Instance.new("Frame")
		b.Name = "Board"
		b.Size = UDim2.fromScale(1, 1)
		b.BorderSizePixel = 0
		b.BackgroundColor3 = Color3.fromHex(s.edge or s.board)
		b.ZIndex = 0
		b.Parent = g
		if s.edge then
			local e = math.floor(SignKit.EDGE * pps + 0.5)
			local fill = Instance.new("Frame")
			fill.Name = "Fill"
			fill.Position = UDim2.fromOffset(e, e)
			fill.Size = UDim2.new(1, -2 * e, 1, -2 * e)
			fill.BorderSizePixel = 0
			fill.BackgroundColor3 = Color3.fromHex(s.board)
			fill.ZIndex = 0
			fill.Parent = b
		end
	end
	local t = Instance.new("TextLabel")
	t.Name = o.name or "Text"
	t.BackgroundTransparency = 1
	t.Position = UDim2.fromOffset(math.floor(s.padX * pps), math.floor(s.padY * pps))
	t.Size = UDim2.new(1, -2 * math.floor(s.padX * pps), 1, -2 * math.floor(s.padY * pps))
	t.Font = SignKit.FONT
	t.TextColor3 = Color3.fromHex(s.text)
	t.TextSize = SignKit.textSize(name)
	t.Text = text
	t.ZIndex = 1
	if s.fit == "shrink" then
		-- live text: at most the style's height, smaller only when a long name needs it
		t.TextScaled = true
		local c = Instance.new("UITextSizeConstraint")
		c.MaxTextSize = SignKit.textSize(name)
		c.Parent = t
	end
	t.Parent = g
	g.Parent = part
	return g, ok
end

-- A per-player rows SurfaceGui (Boards.luau): the kit's light, font and panel; the rows keep their own layout and colours.
-- M15 PB SG2 fix round 1: `edge` (hex) draws the kit's edge band (SignKit.EDGE) round the panel, as SignKit.apply does
function SignKit.dress(g: SurfaceGui, edge: string?)
	g.LightInfluence = 0
	local b = Instance.new("Frame")
	b.Name = "Board"
	b.Size = UDim2.fromScale(1, 1)
	b.BorderSizePixel = 0
	b.BackgroundColor3 = Color3.fromHex(edge or SignKit.PANEL.board)
	b.ZIndex = 0
	b.Parent = g
	if edge then
		local e = math.floor(SignKit.EDGE * SignKit.PPS + 0.5)
		local fill = Instance.new("Frame")
		fill.Name = "Fill"
		fill.Position = UDim2.fromOffset(e, e)
		fill.Size = UDim2.new(1, -2 * e, 1, -2 * e)
		fill.BorderSizePixel = 0
		fill.BackgroundColor3 = Color3.fromHex(SignKit.PANEL.board)
		fill.ZIndex = 0
		fill.Parent = b
	end
	g.DescendantAdded:Connect(function(d)
		if d:IsA("TextLabel") and not SignKit.isIconGlyph(d, g) then
			d.Font = SignKit.FONT
		end
	end)
end

-- M15 PB SG2: a text glyph drawn as an icon (UI.icon's fallback shapes: the "You" chip's star is a GothamBold "★" in
-- Icon_star) keeps its own font; only words take the kit's font
function SignKit.isIconGlyph(label: Instance, root: Instance?): boolean
	local p = label.Parent
	while p and p ~= root do
		if string.sub(p.Name, 1, 5) == "Icon_" then
			return true
		end
		p = p.Parent
	end
	return false
end

return SignKit
