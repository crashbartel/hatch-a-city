--!nonstrict
-- M15 Part B (SG1): the one sign kit (src/shared/SignKit.luau). Usage: require(SignKitSpec)(sharedModulesByName)
-- -> { passed, failed, lines }; run by studio/RunTests.luau / HAC_RunSpec like every *Spec.
--   1. Every style: its text height in studs (plan 4.2), TextSize = height x PPS within the 100 px limit, a height that
--      reads at its distance (BI1's rule: 1.2 studs at 40, 2.0 at 80).
--   2. The fixed word list (plan 4.2, the one new word "Park"): every word, its style, nothing else.
--   3. The board-size rule: for every word the board SignKit.boardSize gives holds the word at full height, padding
--      included; drawn on a real part (a temporary part far below the map, removed again) the TextLabel is not scaled,
--      TextBounds.Y / PPS is the style height, the text fits its label (TextFits, TextBounds.X within the label).
--   4. The boards the callers use (the gate face, the Egg Shop fascia, the plot cube and plate, the board titles, the
--      Town Board header, the counter plates at their PROPOSED size) hold their words.
--   5. A face that is too small is reported (apply returns false) and the word stays at full height; the owner name
--      (live text) may get smaller on a long name and never larger than 0.9.
--   6. M15 PB SG2: the plot number blade, the stock board's row height and fit, the icon glyph's font under dress.

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local K = Shared.SignKit
	local lines: { string } = {}
	local passed, failed = 0, 0
	local function check(name: string, ok: any, detail: any?)
		if ok then
			passed += 1
			table.insert(lines, "PASS " .. name)
		else
			failed += 1
			table.insert(lines, "FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		end
	end
	if K == nil then
		check("Shared.SignKit is loaded", false, "src/shared/SignKit.luau not synced")
		return { passed = passed, failed = failed, lines = lines }
	end
	local temp: Instance? = nil
	local ok, err = pcall(function()
		-- 1. styles ------------------------------------------------------------------------------------------------------
		local HEIGHTS = { street = 2.0, shop = 2.0, counter = 1.3, wayfinding = 1.2, boardHeader = 2.0, boardTitle = 1.3, plotNumber = 2.0, plotOwner = 0.9 }
		local n = 0
		for _ in K.STYLES do
			n += 1
		end
		check("eight styles", n == 8, n)
		for name, h in HEIGHTS do
			local s = K.STYLES[name]
			check("style " .. name .. " exists", s ~= nil)
			if s then
				check(`{name}: text height {h} studs`, s.height == h, s.height)
				check(`{name}: TextSize {K.textSize(name)} px = height x PPS, at most 100`, K.textSize(name) == math.floor(h * K.PPS + 0.5) and K.textSize(name) <= 100)
				check(`{name}: colours are hex`, pcall(Color3.fromHex, s.board) and pcall(Color3.fromHex, s.text))
				local need = if s.readAt >= 80 then 2.0 elseif s.readAt >= 40 then 1.2 else 0.86
				check(`{name}: {h} studs reads at {s.readAt} (BI1: needs {need})`, h >= need - 1e-9)
				check(`{name}: padding positive`, s.padX > 0 and s.padY > 0)
			end
		end
		check("only the owner name is live text (may shrink)", (function()
			for name, s in K.STYLES do
				if (s.fit == "shrink") ~= (name == "plotOwner") then
					return false
				end
			end
			return true
		end)())

		-- 2. the fixed word list -------------------------------------------------------------------------------------------
		local LIST = {
			"Maple Lane|street", "Egg Shop|shop", "Garden Stall|shop", "Santa|shop", "Standard Eggs|counter", "Premium Eggs|counter",
			"In stock now|counter", "Egg Shop|wayfinding", "Town Board|wayfinding", "Park|wayfinding", "Town Board|boardHeader",
			"City Level|boardTitle", "Coins Earned|boardTitle", "1|plotNumber", "2|plotNumber", "3|plotNumber", "4|plotNumber",
			"5|plotNumber", "6|plotNumber",
		}
		local have = {}
		for _, w in K.WORDS do
			have[w[1] .. "|" .. w[2]] = true
			check(`"{w[1]}" has a style`, K.STYLES[w[2]] ~= nil, w[2])
		end
		check("the word list is plan 4.2's, nothing more", #K.WORDS == #LIST, #K.WORDS)
		for _, k in LIST do
			check(`word list holds {k}`, have[k] == true)
		end
		check('"Park" is in the list (the one new word)', have["Park|wayfinding"] == true)

		-- 3. the board-size rule, drawn on real parts ---------------------------------------------------------------------
		local folder = Instance.new("Folder")
		folder.Name = "HAC_SignKitSpec_temp"
		folder.Parent = workspace
		temp = folder
		local function draw(styleName: string, text: string, w: number, h: number, opts: any?)
			local p = Instance.new("Part")
			p.Anchored = true
			p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
			p.Transparency = 1
			p.Size = Vector3.new(w, h, 0.2)
			p.CFrame = CFrame.new(0, -2000, 0)
			p.Parent = folder
			local g, fit = K.apply(p, Enum.NormalId.Front, styleName, text, opts)
			return g, fit, g:FindFirstChildWhichIsA("TextLabel")
		end
		local function fullHeight(tag: string, styleName: string, text: string, w: number, h: number)
			local s = K.STYLES[styleName]
			local g, fit, t = draw(styleName, text, w, h)
			check(`{tag}: apply says it fits`, fit == true, `{w} x {h}`)
			check(`{tag}: not scaled down`, t and t.TextScaled == false and t.TextSize == K.textSize(styleName), t and t.TextSize)
			local hb = t and t.TextBounds.Y / g.PixelsPerStud
			check(`{tag}: measured text height {s.height}`, hb and math.abs(hb - s.height) < 0.02, hb)
			check(`{tag}: not clipped`, t and t.TextFits and t.TextBounds.X <= t.AbsoluteSize.X + 1, t and `{t.TextBounds.X} in {t.AbsoluteSize.X}`)
			check(`{tag}: board drawn by the same SurfaceGui`, g:FindFirstChild("Board") ~= nil and g.LightInfluence == 0)
		end
		for _, w in K.WORDS do
			local b = K.boardSize(w[2], w[1])
			check(`boardSize("{w[2]}", "{w[1]}") = text width + padding`, b.X + 1e-6 >= K.textWidth(w[2], w[1]) + 2 * K.STYLES[w[2]].padX
				and b.Y + 1e-6 >= K.STYLES[w[2]].height + 2 * K.STYLES[w[2]].padY, b)
			fullHeight(`"{w[1]}" ({w[2]}) on its own board {b.X} x {b.Y}`, w[2], w[1], b.X, b.Y)
		end

		-- 4. the boards the callers build (studio\BuildLandscape, BuildWorld; BuildStreet's PROPOSED sizes, SG1 report) ----
		local BOARDS = {
			{ "gate SignFace (wn_gate)", "street", "Maple Lane", 13.6, 2.6 },
			{ "Egg Shop fascia (SignBoard)", "shop", "Egg Shop", 22, 3.4 },
			{ "counter plate (PROPOSED halfZ 4.2)", "counter", "Standard Eggs", 8.4, 1.8 },
			{ "counter plate (PROPOSED halfZ 4.2)", "counter", "Premium Eggs", 8.4, 1.8 },
			{ "Town Board header (PROPOSED 12.8..15.4)", "boardHeader", "Town Board", 27.2, 2.6 },
			{ "title plate", "boardTitle", "City Level", 11, 1.6 },
			{ "title plate", "boardTitle", "Coins Earned", 11, 1.6 },
		}
		-- M15 PB SG2: the plot number blade (one size for all six numbers)
		local blade = K.plotBladeSize()
		for d = 1, 6 do
			table.insert(BOARDS, { "plot number blade", "plotNumber", tostring(d), blade.X, blade.Y })
		end
		for _, b in BOARDS do
			fullHeight(`"{b[3]}" on the {b[1]} {b[4]} x {b[5]}`, b[2], b[3], b[4], b[5])
		end

		-- 5. too small, and live text --------------------------------------------------------------------------------------
		local _, fit, t = draw("shop", "Garden Stall", 4, 1.2) -- the garden_stall mesh's own SignFace
		check('"Garden Stall" on the 4 x 1.2 mesh face is reported as too small', fit == false)
		check("... and is still drawn at full height", t and t.TextScaled == false and t.TextSize == K.textSize("shop"))
		local g2, fit2, t2 = draw("plotOwner", "Ann", 5.2, 1.3, { name = "OwnerName" })
		check("owner name: label keeps the name World.luau writes into", t2 and t2.Name == "OwnerName")
		check("owner name: a short name at 0.9 studs", fit2 and t2 and math.abs(t2.TextBounds.Y / g2.PixelsPerStud - 0.9) < 0.02, t2 and t2.TextBounds.Y)
		local g3, _, t3 = draw("plotOwner", "WWWWWWWWWWWWWWWWWWW\u{2026}", 5.2, 1.3, { name = "OwnerName" })
		local h3 = t3 and t3.TextBounds.Y / g3.PixelsPerStud
		check("owner name: a 20-character name fits the plate (smaller, never larger)", t3 and t3.TextFits and h3 <= 0.9 + 1e-3 and t3.TextBounds.X <= t3.AbsoluteSize.X + 1, h3)
		local cmax = t3 and t3:FindFirstChildWhichIsA("UITextSizeConstraint")
		check("owner name: capped at the style's TextSize", cmax and cmax.MaxTextSize == K.textSize("plotOwner"))
		local g4 = draw("street", "", 10, 2.6)
		check("an empty word still draws the board (the blank plate)", g4:FindFirstChild("Board") ~= nil)

		-- 6. M15 PB SG2 ---------------------------------------------------------------------------------------------------
		-- the plot blade: one size, as tall as the cube was (Y 5.6 .. 8.2), every number fits it at full height
		check("plot blade: 2.6 tall (the number at 2.0 + padding)", math.abs(blade.Y - 2.6) < 1e-6, blade)
		for d = 1, 6 do
			check(`plot blade holds "{d}"`, K.fits("plotNumber", tostring(d), blade.X, blade.Y), blade)
		end
		check("plot blade: narrow (a blade, not a plate): at most 2 studs wide", blade.X <= 2.0 + 1e-6, blade.X)
		check("plot number style draws the street blade's edge band", K.STYLES.plotNumber.edge == K.STYLES.street.edge)
		-- the stock board: ten lines at its text height fit, and the longest row the shop can show fits one line
		local SB = K.STOCK_BOARD
		check("stock board: rows between 0.60 and 0.70 studs (lead R15-50 C: aim 0.70, never under 0.60)", SB.text >= 0.6 - 1e-9
			and SB.text <= 0.7 + 1e-9 and SB.minText >= 0.6 - 1e-9, SB.text)
		local px = math.floor(SB.text * K.PPS + 0.5)
		local minPx = math.floor(SB.minText * K.PPS + 0.5)
		local inner = SB.h * K.PPS - 2 * SB.padY
		-- ten rows (nine egg rows + restock), the rows that wrap at this width counted as two lines (gaps between rows)
		local usable = SB.w * K.PPS - 2 * SB.padX - SB.icon
		local TS0 = game:GetService("TextService")
		local ROWS = { "Classic Suburban egg: 20 coins", "Modern egg: 250 coins", "Cyberpunk egg: Opens after Rebirth 1",
			"Victorian egg: Opens after Rebirth 1", "Art Deco egg: Opens after Rebirth 2", "Medieval Fantasy egg: Opens after Rebirth 2",
			"Traditional Japanese egg: Opens after Rebirth 3", "Industrial egg: Opens after Rebirth 3", "Void egg: Opens after Rebirth 1", "Restock in 4:59" }
		local function linesAt(p: number, rows: { string }): number
			local n = 0
			for _, r in rows do
				n += math.ceil(TS0:GetTextSize(r, p, K.FONT, Vector2.new(1e5, 1e3)).X / usable - 1e-6)
			end
			return n
		end
		local n10 = linesAt(px, ROWS)
		check(`stock board: today's ten rows fit at {px} px ({n10} lines, at most two per row)`, n10 * px + (#ROWS - 1) * SB.gap <= inner and n10 <= 2 * #ROWS, n10)
		local ROWS11 = table.clone(ROWS)
		table.insert(ROWS11, "Traditional Japanese egg: Opens after Rebirth 3")
		local n11 = linesAt(minPx, ROWS11)
		check("stock board: a tenth egg row (a long one) still fits at 0.60", n11 * minPx + (#ROWS11 - 1) * SB.gap <= inner, n11)
		check("stock board: the kit's edge band (street edge colour), wider padding than the band",
			SB.edge == K.STYLES.street.edge and math.min(SB.padX, SB.padY) > K.EDGE * K.PPS, SB.edge)
		local wPx = TS0:GetTextSize("Traditional Japanese egg: Opens after Rebirth 3", px, K.FONT, Vector2.new(1e5, 1e3)).X
		check("stock board: the longest row needs at most two lines at full height", wPx <= 2 * usable, wPx)
		check('stock board: "In stock now" plate is narrower than the board', K.boardSize("counter", "In stock now").X <= SB.w)
		-- the star glyph keeps its font inside a dressed rows gui
		local sg = Instance.new("SurfaceGui")
		K.dress(sg, SB.edge)
		local band = sg:FindFirstChild("Board")
		check("dress with an edge: band + panel fill", band and band:FindFirstChild("Fill") ~= nil
			and band.BackgroundColor3 == Color3.fromHex(SB.edge))
		local holder = Instance.new("Frame")
		holder.Name = "Icon_star"
		local glyph = Instance.new("TextLabel")
		glyph.Font = Enum.Font.GothamBold
		glyph.Parent = holder
		local word = Instance.new("TextLabel")
		word.Font = Enum.Font.GothamBold
		word.Parent = sg
		holder.Parent = sg
		task.wait() -- a deferred DescendantAdded runs at the next resumption point
		check("dress: an icon glyph keeps its font (the You chip's star)", glyph.Font == Enum.Font.GothamBold, glyph.Font)
		check("dress: a word takes the kit font", word.Font == K.FONT, word.Font)
		sg:Destroy()

		-- 7. M15 PB ST3 (R15-55): sign units for the sign fade ---------------------------------------------------------------
		local CS = game:GetService("CollectionService")
		local TAG = K.SIGN_UNIT_TAG
		check("the sign-unit tag is HAC_SignUnit (src/client/SignFade.luau reads it)", TAG == "HAC_SignUnit")
		for _, sn in { "street", "wayfinding", "plotNumber", "plotOwner" } do
			check(`style {sn} fades (it hangs over walking lines)`, K.STYLES[sn].fade == true)
		end
		for _, sn in { "shop", "counter", "boardHeader", "boardTitle" } do
			check(`style {sn} does not fade (fascias, counters, board titles: no camera gets behind them)`, not K.STYLES[sn].fade)
		end
		local function mk(collide: boolean, parent: Instance)
			local p = Instance.new("Part")
			p.Anchored = true
			p.CanCollide = collide
			p.Size = Vector3.new(4, 2, 0.3)
			p.CFrame = CFrame.new(0, -2000, 0)
			p.Parent = parent
			return p
		end
		local loose = mk(false, folder)
		K.apply(loose, Enum.NormalId.Front, "wayfinding", "Park")
		check("a non-colliding wayfinding board on its own marks itself", CS:HasTag(loose, TAG))
		local model = Instance.new("Model")
		model.Parent = folder
		local inM = mk(false, model)
		K.apply(inM, Enum.NormalId.Left, "plotNumber", "3")
		check("a plot blade inside its Model marks the Model (blade, plate, collar, brackets fade together)", CS:HasTag(model, TAG) and not CS:HasTag(inM, TAG))
		local solid = mk(true, folder)
		K.apply(solid, Enum.NormalId.Front, "street", "Maple Lane")
		check("a COLLIDING board is never marked (the camera stops in front of it)", not CS:HasTag(solid, TAG))
		local shopB = mk(false, folder)
		K.apply(shopB, Enum.NormalId.Front, "shop", "Egg Shop")
		check("a shop-style board is never marked", not CS:HasTag(shopB, TAG))
		local optOut = mk(false, folder)
		K.apply(optOut, Enum.NormalId.Front, "street", "Maple Lane", { unit = false })
		check("opts.unit = false never marks", not CS:HasTag(optOut, TAG))
		local grouped = mk(false, folder)
		grouped:SetAttribute("SignUnit", "Fingerpost_LeftN")
		K.apply(grouped, Enum.NormalId.Front, "wayfinding", "Egg Shop")
		check("a board that already carries a group keeps it", CS:HasTag(grouped, TAG) and grouped:GetAttribute("SignUnit") == "Fingerpost_LeftN")
		local archM = Instance.new("Model")
		archM.Parent = folder
		local face = mk(false, archM)
		K.apply(face, Enum.NormalId.Front, "street", "Maple Lane", { unit = face })
		check("opts.unit = an Instance marks exactly that one (the gate's SignFace, not its arch Model)", CS:HasTag(face, TAG) and not CS:HasTag(archM, TAG))
		local hw = mk(false, folder)
		K.markUnit(hw, "StreetSign")
		check("markUnit(inst, group) tags and sets the group", CS:HasTag(hw, TAG) and hw:GetAttribute("SignUnit") == "StreetSign")
	end)
	if temp then
		(temp :: Instance):Destroy()
	end
	check("SignKitSpec ran without error", ok, err)
	return { passed = passed, failed = failed, lines = lines }
end
