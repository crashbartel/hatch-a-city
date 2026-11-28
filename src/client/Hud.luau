--!nonstrict
-- HUD: City Level meter + wallet chip (coins) + coin pops, top-right buttons, the Inventory button (opens
-- Inventory.luau, which replaced the bottom tray and the Eggs shelf), City goals (Wish Board), hatch reveal (queued
-- cards, six rarity tiers), tutorial coach + pointer + shop guide arrow, welcome-back card, settings (Less motion),
-- Blueprint Book (family and themed books), Visit list, City Level-up banner, land confirm dialog (Hud.confirmLand),
-- world-prompt handlers and keep-clear rectangles (Prompts.luau) and the shop panel host (ShopPanel.luau). Built at
-- runtime from the ShardUI subset (docs/UI_PLAN.md, docs/UI_ECONOMY.md, docs/INVENTORY_UI.md); sizes are drawn px at
-- phone scale 1.
-- City Level replaced City Charm as the progress number (docs/THEMES_PASS.md section 6): no player-facing "Charm".
-- Neighbor Likes stay as local feedback (stars, lit windows, the "+n/min" hint). Internal `joy` names may remain.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local TextService = game:GetService("TextService")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Buildings = require(Shared:WaitForChild("Buildings"))
local Config = require(Shared:WaitForChild("Config"))
local Eggs = require(Shared:WaitForChild("Eggs"))
local Tuning = require(Shared:WaitForChild("Tuning"))
local Blueprint = require(Shared:WaitForChild("Blueprint"))
local Shop = require(Shared:WaitForChild("Shop"))

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))
local World = require(Client:WaitForChild("World"))
local Placement = require(Client:WaitForChild("Placement"))
local Prompts = require(Client:WaitForChild("Prompts"))
local ShopPanel = require(Client:WaitForChild("ShopPanel"))
local CharterPanel = require(Client:WaitForChild("CharterPanel")) -- M14 M1: the Rebirth menu (HUD button)

local Pack = UI.Pack
local Window = Pack.Window
local Hud = {}

-- optional sibling modules (W3 Fx / Sfx, W2 HatchSequence): looked up lazily and guarded, so the HUD works without
-- them (docs/EGG_PASS.md). A missing module is looked up again next time (it may be synced in later).
local optional: { [string]: any } = {}
local function optionalModule(name: string): any
	local m = optional[name]
	if m ~= nil then
		return m or nil
	end
	local inst = Client:FindFirstChild(name)
	if not inst or not inst:IsA("ModuleScript") then
		return nil
	end
	local ok, mod = pcall(require, inst)
	if not ok then
		warn("[HAC] optional module " .. name .. " failed: " .. tostring(mod))
	end
	optional[name] = if ok and type(mod) == "table" then mod else false
	return optional[name] or nil
end

-- Fx.play(name, at: CFrame | BasePart, opts?): skipped when Fx is absent or there is no world point
local function fx(name: string, at: any, opts: any?)
	local Fx = optionalModule("Fx")
	if Fx and type(Fx.play) == "function" and at ~= nil then
		local ok, err = pcall(Fx.play, name, at, opts)
		if not ok then
			warn("[HAC] Fx.play " .. name .. ": " .. tostring(err))
		end
	end
end

local function sfx(name: string, opts: any?)
	local Sfx = optionalModule("Sfx")
	if Sfx and type(Sfx.play) == "function" then
		local ok, err = pcall(Sfx.play, name, opts)
		if not ok then
			warn("[HAC] Sfx.play " .. name .. ": " .. tostring(err))
		end
	end
end

-- drawn width of a one-line text (the 2.5 px text stroke adds about 3 px each side)
local function textWidth(text: string, size: number, font: Enum.Font?): number
	local ok, b = pcall(TextService.GetTextSize, TextService, text, size, font or UI.FONT, Vector2.new(10000, 1000))
	return if ok then b.X + 6 else #text * size * 0.6 + 6
end

-- shrink a label's text until it fits maxW on one line (never below minSize); wrap as a last resort
local function fitOneLine(label: TextLabel, maxW: number, minSize: number)
	local size = label.TextSize
	while size > minSize and textWidth(label.Text, size, label.Font) > maxW do
		size -= 1
	end
	label.TextSize = size
	label.TextWrapped = textWidth(label.Text, size, label.Font) > maxW
end

local SHORT = {
	cozy_cottage = "Cottage", brick_rowhouse = "Rowhouse", blue_townhouse = "Townhouse", treehouse_flat = "Treehouse",
	clocktower_manor = "Manor", oak_tree = "Oak", flower_garden = "Garden", lily_pond = "Pond", topiary_arch = "Arch",
	rainbow_fountain = "Fountain", corner_bakery = "Bakery", fruit_stand = "Fruit", book_nook = "Books",
	ice_cream_parlor = "Ice Cream", grand_market_hall = "Market",
}
Hud.SHORT = SHORT

-- the Inventory menu (own module; guarded like the optional ones so a load error never takes the HUD down)
local function Inv(): any
	return optionalModule("Inventory")
end

local hud, modal, coach -- gui entries
local el = {} -- built elements

local function verb(s: string): string
	return (string.gsub(s, "^Tap", UI.verb()))
end

local function eggFamily(eggType: string): string
	local t = Eggs.types[eggType]
	if t and t.family then
		return t.family
	end
	local w = t and t.weights and t.weights[1]
	local b = w and Buildings.byId[w.id]
	return b and b.family or "Home"
end

-- toast + coach line ----------------------------------------------------------------------------------
local coachText, toastText, toastUntil = "", nil, 0
local coachYield = false -- a world prompt's action button sits where the coach line is: the line steps aside

local function setChipText(text: string)
	local holder = el.coachHolder
	if el.coachChip and el.coachChip.Label.Text == text then
		holder.Visible = text ~= "" and not coachYield
		return
	end
	if el.coachChip then
		el.coachChip:Destroy()
		el.coachChip = nil
	end
	holder.Visible = text ~= "" and not coachYield
	if text == "" then
		return
	end
	-- one line of words, no icon (a failed "info" icon used to read "! Walk to..."). M10 (A02): COACH_TEXT px (pack sm
	-- chip: 16), at most COACH_W wide and never wider than the frame less 12 px each side; a longer line (a long toast,
	-- the longest coach line in portrait) shrinks to fit, never below 12 px (the chip face clips what overflows). The
	-- chip is aligned to the holder's own anchor (placeCoach), so a chip wider than the 340 holder never runs off an edge
	local H = Hud.HUD_SIZE
	local maxW = math.min(H.COACH_W, math.floor(UI.rootSize().X / Hud.hudScale()) - 24)
	local chip = UI.chip({ text = text, family = "slate", width = math.min(UI.textWidth(text, H.COACH_TEXT) + 34, maxW), parent = holder })
	chip.Label.TextSize = H.COACH_TEXT
	fitOneLine(chip.Label, maxW - 28, 12) -- 28 = the sm chip's side padding (2 x 14)
	chip.Root.AnchorPoint = Vector2.new(holder.AnchorPoint.X, 0)
	chip.Root.Position = UDim2.new(holder.AnchorPoint.X, 0, 0, 0)
	el.coachChip = chip
end

-- landscape build view: the centre of the top strip between the wallet chip and the top-right buttons (x in the
-- coach gui), or nil before the HUD has a size
local function buildStripX(): number?
	local w, tr = el.wallet and el.wallet.chip.Root, el.topRight
	if not (w and tr and coach) or w.AbsoluteSize.X <= 0 or tr.AbsoluteSize.X <= 0 then
		return nil
	end
	-- M14 Part 3 C2: in landscape the gems chip sits right of the wallet in the same strip
	local g = el.gems and el.gems.chip.Root
	if g and g.Visible and not UI.isPortrait() and g.AbsoluteSize.X > 0 then
		w = g
	end
	local a = w.AbsolutePosition.X + w.AbsoluteSize.X
	local b = tr.AbsolutePosition.X
	return (a + b) / 2 - coach.Root.AbsolutePosition.X
end

-- Toasts sit at the top centre; while a dialog is open they move to the bottom edge (dialogs are lifted to
-- leave that strip free on a landscape phone) so they never cover a dialog header.
-- While placing in landscape the line moves up into the top strip (it sat on the ghost's Free/Taken chip at y 92).
local function placeCoach(toastShowing: boolean)
	local holder = el.coachHolder
	if toastShowing and Window.isOpen() then
		holder.AnchorPoint = Vector2.new(0.5, 1)
		holder.Position = UDim2.new(0.5, 0, 1, -2)
		-- fix pass B (QA-B bug 9): never over the bottom Inventory button: beside it on the right when the line fits
		-- there, else just above it
		local inv = el.inv and el.inv.frame
		if inv and inv.Visible and inv.AbsoluteSize.X > 0 and coach and coach.Root.AbsoluteSize.X > 0 then
			local rp, rs = coach.Root.AbsolutePosition, coach.Root.AbsoluteSize
			local ip, is = inv.AbsolutePosition, inv.AbsoluteSize
			local cw = math.max(holder.AbsoluteSize.X, if el.coachChip then el.coachChip.Root.AbsoluteSize.X else 340 * Hud.hudScale())
			local right = ip.X + is.X + 10 - rp.X
			if right + cw <= rs.X - 8 then
				holder.AnchorPoint = Vector2.new(0, 1)
				holder.Position = UDim2.new(0, right, 1, -2)
			else
				holder.Position = UDim2.new(0.5, 0, 0, ip.Y - rp.Y - 6)
			end
		end
	elseif Placement.active ~= nil or ((Placement.plotView == true or Placement.session == true) and Hud.visiting == nil) then
		-- M15 W3: the same dock for the whole building session (Placement.session), in the normal camera too (there
		-- Placement.rectClearOfLand is always true: no land is framed, the first slot wins)
		-- M14 R1 round 2 (lead's ruling): the resting Build view docks the line the same way (clear of the land)
		-- placing (free-build pass, worker 05): only toasts show (the coach text hides, refreshCoachLine). The toast
		-- docks in the first top slot whose rectangle covers no unlocked land (Placement.rectClearOfLand): top centre,
		-- top right, top left (left skipped while the level-up banner is docked there); else the top centre, where a
		-- 3 s toast (not a control) may briefly sit over the far row.
		holder.AnchorPoint = Vector2.new(0.5, 0)
		holder.Position = UDim2.new(0.5, 0, 0, 8)
		local clear = Placement.rectClearOfLand
		if clear and coach and coach.Root.AbsoluteSize.X > 0 then
			local inset = Vector2.zero
			pcall(function()
				inset = game:GetService("GuiService"):GetGuiInset()
			end)
			local rp, rs = coach.Root.AbsolutePosition + inset, coach.Root.AbsoluteSize
			local hs = Hud.hudScale()
			local hw, hh = 340 * hs, 55 * hs
			local cw = math.max(hw, if el.coachChip then el.coachChip.Root.AbsoluteSize.X else 0)
			local banner = Hud.bannerFrame
			-- M15 W3: never over the Top view / Walk view button (a control, top-right while building): that slot is
			-- skipped while the button shows
			local vb = Placement.viewBar and Placement.viewBar.frame
			local vp, vs = nil, nil
			if vb and vb.Visible and vb.AbsoluteSize.X > 0 then
				vp, vs = vb.AbsolutePosition + inset, vb.AbsoluteSize
			end
			-- M15 FX1: nor under the ghost's own card (GhostMark) when another slot is free. Seen on the emulated phone in
			-- landscape: the card above the ghost took the centre slot and the tutorial's placing line stepped aside
			-- (ghostCovers) although the left slot, under the coin readout, was empty. (A slot at the left edge is drawn
			-- one row lower, below that readout: the test uses the row it will really sit in.)
			local mark = if Placement.active ~= nil then UI.pinLayer():FindFirstChild("GhostMark") else nil
			local mp, ms = nil, nil
			if mark and mark:IsA("GuiObject") and mark.Visible and mark.AbsoluteSize.X > 0 then
				mp, ms = mark.AbsolutePosition + inset, mark.AbsoluteSize
			end
			local coinUp = el.placingCoin ~= nil and el.placingCoin.Root.Visible
			for _, slot in { { 0.5, 0 }, { 1, -12 }, { 0, 12 } } do
				local ax, off = slot[1], slot[2]
				if not (ax == 0 and banner and banner.Parent) then
					local mid = rp.X + rs.X * ax + off - hw * ax + hw / 2
					local onView = vp ~= nil and mid - cw / 2 < vp.X + vs.X + 6 and mid + cw / 2 > vp.X - 6 and rp.Y + 8 < vp.Y + vs.Y + 6 and rp.Y + 8 + hh > vp.Y - 6
					local top = rp.Y + 8 + (if coinUp and mid - cw / 2 < rp.X + 12 + (112 + 8) * hs then math.ceil((51 + 6) * hs) else 0)
					local onMark = mp ~= nil and mid - cw / 2 < mp.X + ms.X + 6 and mid + cw / 2 > mp.X - 6 and top < mp.Y + ms.Y + 6 and top + hh > mp.Y - 6
					if not onView and not onMark and clear(mid - cw / 2, rp.Y + 8, mid + cw / 2, rp.Y + 8 + hh) then
						holder.AnchorPoint = Vector2.new(ax, 0)
						holder.Position = UDim2.new(ax, off, 0, 8)
						break
					end
				end
			end
			-- M10 (A02): a toast that reaches the placing coin readout (top-left, 112 x 51 x hs; e.g. any long toast in
			-- portrait) drops just below it
			local pc = el.placingCoin and el.placingCoin.Root
			if pc and pc.Visible and coach and coach.Root.AbsoluteSize.X > 0 then
				local hs = Hud.hudScale()
				local ax = holder.AnchorPoint.X
				local cw = math.max(340 * hs, if el.coachChip then el.coachChip.Root.AbsoluteSize.X else 0)
				local left = coach.Root.AbsoluteSize.X * ax + holder.Position.X.Offset - cw * ax -- the chip is aligned to ax
				if left < 12 + (112 + 8) * hs then
					holder.Position = UDim2.new(ax, holder.Position.X.Offset, 0, 8 + math.ceil((51 + 6) * hs))
				end
			end
		end
	else
		holder.AnchorPoint = Vector2.new(0.5, 0)
		holder.Position = el.coachPos or UDim2.new(0.5, 0, 0, 8)
		-- fix 2 (A04-1): a HUD control above the slot with the pointer hand hanging from it (Visit at the bottom of the
		-- portrait grid): the line drops below the hand (56 px + 6 px bob at the target's lower right, setPointer)
		local t = Hud.pointerTarget
		if t and t.Parent and coach and coach.Root.AbsoluteSize.X > 0 then
			local g = t:FindFirstAncestorWhichIsA("ScreenGui")
			local dy = 0
			if g and g.IgnoreGuiInset then
				pcall(function()
					dy = -game:GetService("GuiService"):GetGuiInset().Y
				end)
			end
			local rp, rs = coach.Root.AbsolutePosition, coach.Root.AbsoluteSize
			local tp, ts = t.AbsolutePosition + Vector2.new(0, dy), t.AbsoluteSize
			local hx, hy = tp.X + ts.X * 0.78, tp.Y + ts.Y * 0.72 -- the hand's top-left (setPointer)
			local hs = Hud.hudScale()
			local cw = if el.coachChip then el.coachChip.Root.AbsoluteSize.X else 340 * hs
			local mid = rp.X + rs.X / 2 + holder.Position.X.Offset
			local top = rp.Y + holder.Position.Y.Offset
			if tp.Y < top and hy + 62 > top and tp.X < mid + cw / 2 and mid - cw / 2 < hx + 56 then
				holder.Position = UDim2.new(0.5, holder.Position.X.Offset, 0, math.ceil(hy + 62 + 6 - rp.Y))
			end
		end
		-- M14 R1: a line wider than its slot (the roads tip, 844 x 390) is kept on screen: its centre moves in so the
		-- chip ends 8 px inside either edge (a line that already fits never moves)
		local chip = el.coachChip
		if chip and coach and coach.Root.AbsoluteSize.X > 0 and chip.Root.AbsoluteSize.X > 0 then
			local W, cw = coach.Root.AbsoluteSize.X, chip.Root.AbsoluteSize.X
			local off = holder.Position.X.Offset
			local mid = W / 2 + off
			local lo, hi = 8 + cw / 2, W - 8 - cw / 2
			if hi >= lo and (mid < lo or mid > hi) then
				holder.Position = UDim2.new(0.5, off + math.clamp(mid, lo, hi) - mid, holder.Position.Y.Scale, holder.Position.Y.Offset)
			end
		end
	end
	if el.coachChip then
		el.coachChip.Root.AnchorPoint = Vector2.new(holder.AnchorPoint.X, 0)
		el.coachChip.Root.Position = UDim2.new(holder.AnchorPoint.X, 0, 0, 0)
	end
end

-- the ghost's Free/Taken chip (Placement's pin "GhostMark") under the coach line: the line steps aside (the pointer
-- on Place keeps guiding).
local function ghostCovers(): boolean
	local chip = el.coachChip
	if Placement.active == nil or not chip then
		return false
	end
	local mark = UI.pinLayer():FindFirstChild("GhostMark")
	if not (mark and mark:IsA("GuiObject") and mark.Visible) then
		return false
	end
	local ap, as = chip.Root.AbsolutePosition, chip.Root.AbsoluteSize
	local bp, bs = mark.AbsolutePosition, mark.AbsoluteSize
	-- M15 W3: one reading. AbsolutePosition is in the same space (input.Position, below the top-bar inset) in the pin
	-- layer (IgnoreGuiInset) and in the coach gui: measured on the emulated phone (taps aimed at AbsolutePosition +
	-- half the size hit a prompt button in an IgnoreGuiInset gui and the Inventory button in a plain one). The old
	-- test also tried the mark one inset up and down "in case": in the third-person camera, where the card sits above
	-- the ghost in the upper half of the screen, that hid the tutorial's placing line although nothing covered it.
	return ap.X < bp.X + bs.X and bp.X < ap.X + as.X and ap.Y < bp.Y + bs.Y and bp.Y < ap.Y + as.Y
end

local function refreshCoachLine()
	local toastShowing = toastText ~= nil and os.clock() < toastUntil
	placeCoach(toastShowing)
	if toastShowing then
		setChipText(toastText)
	else
		toastText = nil
		-- while a dialog is open the pointer does the guiding; the line would sit on the dialog header on a phone
		-- placing (free-build pass, worker 05): the coach text hides with the rest of the HUD (the pointer on Place keeps
		-- guiding the tutorial); toasts still show (placeCoach docks them off the land)
		-- the select tray (Move / Rotate / Store / Close under a building) sat over the coach chip: the line hides while
		-- the tray is open (the tray is the guide then)
		-- M15 W3: in the normal third-person camera the tutorial's placing line shows again (nothing is framed from above
		-- that it could cover); it still hides in the Top view
		setChipText(if Window.isOpen() or (Placement.active ~= nil and Placement.plotView == true) or Placement.selectBar ~= nil then "" else coachText)
		Hud.coachGhostYield = ghostCovers()
		if Hud.coachGhostYield then
			el.coachHolder.Visible = false
		end
	end
end

-- Toast queue (comfort M2, docs/COMFORT_BUILD.md R4). One toast shows at a time (toastText / toastUntil above).
-- Priorities error > reward > info > social. A newcomer of HIGHER priority replaces the shown toast at once (a shown
-- one cut short before 2 s waits again at the front); any other waits until the shown one has been up MIN_UP (2 s) or
-- ends. Up to 3 wait; past that the oldest social goes first, else the oldest of the lowest priority. The same words
-- already up or waiting are not repeated. Visitor reactions within 3 s merge into one line ("3 neighbors reacted"; the
-- single name while it is one person). Time up scales with the words: 1.5 s + 1 s per 14 characters, 2.5..6 s (a
-- caller's seconds is a floor). Callers without a priority are classified from the words (Hud.toastKind). QA:
-- Hud.toastInfo(). Returns the toast record (callers may ignore it).
Hud.toasts = {
	rank = { error = 4, reward = 3, info = 2, social = 1 },
	MIN_UP = 2,
	-- fix pass B (QA-B bugs 1 + 4): every toast stays up at least FLOOR_UP before an equal / lower one takes over (MIN_UP is
	-- only the wait before a HIGHER one may pre-empt). Progress words are withdrawn when their request settles
	-- (Hud.toastWithdraw), never re-queued when cut short, and dropped after waiting PROGRESS_STALE s; a cut-short toast
	-- is shown again only while younger than its own time.
	FLOOR_UP = 2.5,
	PROGRESS_STALE = 3,
	progress = { ["Checking..."] = true, ["Buying..."] = true, ["One moment"] = true } :: { [string]: boolean },
	MAX_QUEUE = 3,
	MERGE_WINDOW = 3,
	cur = nil :: any,
	queue = {} :: { any },
	shown = 0,
	merged = 0,
	dropped = 0,
	react = nil :: any,
	errorWords = nil :: any,
	gen = 0,
}

function Hud.toastSeconds(text: string, seconds: number?): number
	return math.clamp(math.max(tonumber(seconds) or 0, 1.5 + #text / 14), 2.5, 6)
end

-- priority of words from a caller that gave none: State's refusal words (and "Need 94 more coins") are errors; "+20
-- coins!", "New Cottage! In your Inventory", a bought egg, a grown plot are rewards; the rest is info
function Hud.toastKind(text: string): string
	local T = Hud.toasts
	if not T.errorWords then
		T.errorWords = {}
		local ok, words = pcall(State.wordTable)
		if ok and type(words) == "table" then
			for _, w in words do
				T.errorWords[w] = true
			end
		end
	end
	if T.errorWords[text] or text == "Try again" or string.find(text, "^Need %d") or string.find(text, "^Can't") or string.find(text, "^Price ") then
		return "error"
	end
	if string.find(text, "^%+%d") or string.find(text, "^New ") or string.find(text, "in your Inventory") or string.find(text, "plot grew") then
		return "reward"
	end
	return "info"
end

-- over MAX_QUEUE waiting: drop the lowest priority, oldest first (so the oldest social goes first)
function Hud.trimToasts()
	local T = Hud.toasts
	while #T.queue > T.MAX_QUEUE do
		local drop = 1
		for i, q in T.queue do
			if T.rank[q.priority] < T.rank[T.queue[drop].priority] then
				drop = i
			end
		end
		table.remove(T.queue, drop)
		T.dropped += 1
	end
end

-- shows the right toast now and schedules the next look (idempotent; stale delayed calls are harmless)
function Hud.pumpToast()
	local T = Hud.toasts
	local now = os.clock()
	local cur = T.cur
	if cur and now >= cur.untilAt then
		cur, T.cur = nil, nil
	end
	-- stale waiting toasts go (fix pass B): a cut-short one older than its own time, a progress one waiting too long
	for i = #T.queue, 1, -1 do
		local q = T.queue[i]
		if (q.firstAt and now - q.firstAt > q.full) or (T.progress[q.text] and now - (q.queuedAt or now) > T.PROGRESS_STALE) then
			table.remove(T.queue, i)
			T.dropped += 1
		end
	end
	local bi = nil
	for i, q in T.queue do
		if not bi or T.rank[q.priority] > T.rank[T.queue[bi].priority] then
			bi = i -- highest priority, oldest first
		end
	end
	local nextAt = nil
	if bi then
		local q = T.queue[bi]
		local higher = cur ~= nil and T.rank[q.priority] > T.rank[cur.priority]
		local need = if higher then T.MIN_UP else T.FLOOR_UP -- how long the shown one stays before q may take over
		if not cur or now - cur.at >= need then
			table.remove(T.queue, bi)
			if cur and higher and now < cur.untilAt - 0.5 and not T.progress[cur.text] then
				-- cut short by a higher priority: it waits again at the front (shown again only while younger than its
				-- own time; progress words never come back)
				cur.firstAt = cur.firstAt or cur.at
				cur.full = cur.full or cur.seconds
				cur.seconds = math.max(T.MIN_UP, cur.untilAt - now)
				table.insert(T.queue, 1, cur)
				Hud.trimToasts()
			end
			q.at, q.untilAt = now, now + q.seconds
			T.cur, cur = q, q
			T.shown += 1
			if #T.queue > 0 then
				nextAt = now + T.MIN_UP
			end
		else
			nextAt = cur.at + need
		end
	end
	if cur then
		toastText, toastUntil = cur.text, cur.untilAt
		nextAt = math.min(nextAt or cur.untilAt, cur.untilAt)
	else
		toastUntil = 0
	end
	refreshCoachLine()
	T.gen += 1 -- only the newest scheduled look runs
	if nextAt then
		local gen = T.gen
		task.delay(math.max(0, nextAt - now) + 0.05, function()
			if T.gen == gen then
				Hud.pumpToast()
			end
		end)
	end
end

function Hud.toast(text: string, seconds: number?, priority: string?): any
	if type(text) ~= "string" or text == "" then
		return nil
	end
	local T = Hud.toasts
	local p = if type(priority) == "string" and T.rank[priority] then priority else Hud.toastKind(text)
	local secs = Hud.toastSeconds(text, seconds)
	local now = os.clock()
	local cur = T.cur
	if cur and cur.text == text and now < cur.untilAt then
		cur.untilAt = math.max(cur.untilAt, now + secs) -- the same words again: keep them up
		T.merged += 1
		Hud.pumpToast()
		return cur
	end
	for _, q in T.queue do
		if q.text == text then
			T.merged += 1
			return q
		end
	end
	local item = { text = text, priority = p, seconds = secs, queuedAt = now }
	table.insert(T.queue, item)
	Hud.trimToasts()
	Hud.pumpToast()
	return item
end

-- fix pass B (QA-B bug 1): a progress toast ("Checking...", "Buying...") goes the moment its request settles: out of
-- the queue, and off the screen if it is up
function Hud.toastWithdraw(text: string)
	local T = Hud.toasts
	for i = #T.queue, 1, -1 do
		if T.queue[i].text == text then
			table.remove(T.queue, i)
		end
	end
	if T.cur and T.cur.text == text then
		T.cur.untilAt = os.clock()
	end
	Hud.pumpToast()
end

-- a request's reply: the refusal words (State.message: amounts named, server busy = "One moment, saving...", the
-- player's own second tap silent) as an error toast. Returns the words or nil.
function Hud.toastReply(reply: any, seconds: number?): string?
	local words = State.message(reply)
	if words then
		local kind = if words == State.CHECKING_WORDS then "info" elseif reply.err == "hatched_unseen" then "reward" else "error"
		Hud.toast(words, seconds, kind)
	end
	return words
end

-- a visitor reaction for the owner ("Ann waved"); several within MERGE_WINDOW s merge into one line
function Hud.toastReaction(name: string, words: string): string
	local T = Hud.toasts
	local now = os.clock()
	local r = T.react
	local line = name .. " " .. words
	if r and now - r.at <= T.MERGE_WINDOW and ((T.cur == r.item and now < r.item.untilAt) or table.find(T.queue, r.item) ~= nil) then
		r.at = now
		r.names[name] = true
		local n = 0
		for _ in r.names do
			n += 1
		end
		local item = r.item
		item.text = if n == 1 then line else n .. " neighbors reacted"
		item.seconds = Hud.toastSeconds(item.text, nil)
		if T.cur == item then
			item.untilAt = math.max(item.untilAt, now + item.seconds)
		end
		T.merged += 1
		Hud.pumpToast()
		return item.text
	end
	local item = Hud.toast(line, nil, "social")
	T.react = if item then { at = now, names = { [name] = true }, item = item } else nil
	return line
end

-- QA (HAC_ClientDebug "toastInfo"): the toast up now {text, priority, shownFor}, what waits, and the counters
function Hud.toastInfo(): any
	local T = Hud.toasts
	local cur = T.cur
	local up = cur ~= nil and os.clock() < cur.untilAt
	local waiting = {}
	for _, q in T.queue do
		table.insert(waiting, { text = q.text, priority = q.priority })
	end
	return {
		current = if up then { text = cur.text, priority = cur.priority, shownFor = os.clock() - cur.at, seconds = cur.seconds } else false,
		queued = #T.queue,
		queue = waiting,
		shown = T.shown,
		merged = T.merged,
		dropped = T.dropped,
	}
end

-- modal manager (wraps Kits.Window; hides the shared scrim when nothing is open so it never eats taps) --------
local function hideScrimSoon()
	task.delay(0.2, function()
		local scrim = modal.Root:FindFirstChild("Scrim")
		if not Window.isOpen() then
			if scrim then
				scrim.Visible = false
			end
			UI.pinLayer().Enabled = true -- world pins come back once nothing is open
			Prompts.setSuppressed("dialog", false)
		end
	end)
end

local modalChanged = Instance.new("BindableEvent")
function Hud.openModal(kit: any, opts: any)
	local panelLog = (Hud :: any).panelLog -- A19 Studio-only playtest log: set only by HACClient's Studio block
	if panelLog and #panelLog < 5000 then
		local _, promptKind = Prompts.lastActivated() -- B07: last prompt used ("shop" / "santa"); read it for the Shop kit only
		table.insert(panelLog, { wall = workspace:GetServerTimeNow(), panel = kit.Root and kit.Root.Name or "?", prompt = promptKind })
	end
	Window.open(kit, opts)
	UI.pinLayer().Enabled = false -- bubbles would sit on top of the dialog's world
	Prompts.setSuppressed("dialog", true) -- and so would the world prompts
	local scrim = modal.Root:FindFirstChild("Scrim")
	if scrim then
		scrim.Visible = true
		if opts and opts.animate == false and Window.isOpen() then
			-- a rebuild in place (phone turned): Window.open closed the old kit, whose close tween would fade the SHARED
			-- scrim to clear after the new kit set it; a tween on the same property cancels that one
			TweenService:Create(scrim, TweenInfo.new(0.05), { BackgroundTransparency = scrim.BackgroundTransparency }):Play()
		end
		if not scrim:GetAttribute("HAC_Hooked") then
			scrim:SetAttribute("HAC_Hooked", true)
			scrim.MouseButton1Click:Connect(function()
				hideScrimSoon()
				task.delay(0.25, function()
					modalChanged:Fire()
				end)
			end)
		end
	end
	modalChanged:Fire()
end

function Hud.closeModal()
	Window.close()
	hideScrimSoon()
	task.delay(0.2, function()
		modalChanged:Fire()
	end)
end

function Hud.isOpen(kit: any?): boolean
	return Window.isOpen(kit)
end

-- a centred modal container (PhoneScale lives on the container; Window's "Open" UIScale on the same root)
local function modalKit(name: string, w: number, h: number): any
	local holder = UI.new("Frame", { Name = name, BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(w, h), Visible = false, ZIndex = 2, Parent = modal.Root })
	-- Inner keeps the design size; its PhoneScale grows it from the top-left, so the holder is sized to the
	-- scaled box to stay centred (on a phone the scale is 1 and nothing changes)
	local inner = UI.new("Frame", { Name = "Inner", BackgroundTransparency = 1, Size = UDim2.fromOffset(w, h), Parent = holder })
	local sc = UI.addScale(inner)
	local kit = { Root = holder, Inner = inner, yOff = 0 }
	local function fit()
		local k = sc.Scale
		holder.Size = UDim2.fromOffset(w * k, h * k)
		holder.Position = UDim2.new(0.5, 0, 0.5, kit.yOff * k)
	end
	sc:GetPropertyChangedSignal("Scale"):Connect(fit)
	function kit.setOffset(y: number)
		kit.yOff = y
		fit()
	end
	fit()
	return kit
end

local function panelWithClose(kit: any, title: string, family: string, w: number, h: number): any
	local panel = Pack.Panel.new({ title = title, family = family, width = w, height = h, parent = kit.Inner })
	local closeGem = Pack.IconButton.new({ icon = UI.ICON.cross, variant = "sm", family = "red", parent = panel.Tools, onClick = UI.debounce(Hud.closeModal) })
	closeGem.Root.LayoutOrder = 10
	-- QA 22 bug 10: the local cross.png is a red X (invisible on the red button, and a tint cannot turn red white): the X
	-- is always the code-drawn white glyph, the same with or without icons
	local img = closeGem.Face:FindFirstChild("Icon")
	local size = if img and img:IsA("GuiObject") and img.Size.X.Offset > 0 then img.Size.X.Offset else 26
	local x = UI.shape("cross", size, Color3.new(1, 1, 1))
	x.Name = "CloseX"
	x.AnchorPoint = if img and img:IsA("GuiObject") then img.AnchorPoint else Vector2.new(0.5, 0.5)
	x.Position = if img and img:IsA("GuiObject") then img.Position else UDim2.fromScale(0.5, 0.5)
	UI.raiseZ(x, 12)
	x.Parent = closeGem.Face
	if img and img:IsA("ImageLabel") then
		img.ImageTransparency = 1
	end
	UI.tagTarget(closeGem.Root, "close_" .. title)
	return panel
end

-- City Level meter (docs/THEMES_PASS.md section 6; state.city via State.cityLevel, every field guarded) ----------------
-- Top-left card, design px (x HUD scale). Row 1: level chip "City Level 3" (star, 176 wide) + wallet chip (coin + number,
-- 112 wide) at x 184. Row 2 (y 55, 18 tall): a slim slate XP track under the level chip with "12/30 to Level 4" inside
-- it (13 px; "Top level!" and a full bar at the top); "+n/min" (13 px) under the wallet. Row 3 (y 77): the shortcut
-- buttons Book / Plot / Visit / Guests / Rebirth (one word inside each; M14 M1 added Rebirth). The words carry the numbers (never the bar alone).
local LEVEL_CHIP_W, GOAL_W = 176, 230

-- HUD size rule (FREEBUILD_PASS section 3), the ONE place it lives. Applies to the level card (+ wallet + shortcut
-- row), Goals / Settings, the Inventory button and the coach line (each gets a "PhoneScale" UIScale from
-- Hud.addHudScale, updated by layout()). Phone / portrait / narrow: the shared phone scale UI.scale() (1..1.6, pack sm
-- pieces 51-55 px tall, so >= 44 px touch targets). Desktop (HUD root >= DESKTOP_MIN_W wide, landscape): 60 % of it,
-- never below DESKTOP_MIN (0.9 x 51 = 46 px, still a touch target on a big tablet). 1920 x 1080: 1.6 -> 0.96.
Hud.HUD_SIZE = {
	DESKTOP_MIN_W = 1000,
	DESKTOP_FACTOR = 0.6,
	DESKTOP_MIN = 0.9,
	WALLET_X = LEVEL_CHIP_W + 8, -- wallet chip left edge in the card
	WALLET_W = 112, -- "12.3K" / "9999" + coin
	-- M14 Part 3 C2: the gems chip (gem + balance, "1.23K" past 999). Landscape / desktop: in row 1 right of the wallet
	-- (GEM_GAP after it); portrait (no room in row 1 at 390 wide): the third cell of the Goals / Settings column
	GEM_W = 108,
	GEM_GAP = 8,
	BAR_Y = 55, -- XP track + "+n/min" row
	BAR_H = 18,
	ROW_Y = 77, -- shortcut row top in the card
	SHORTCUT_MIN_W = 76, -- shortcut buttons: natural pack width for the word, at least this
	GAP = 6, -- between shortcut buttons (landscape row, portrait 2 x 2)
	PAIR_GAP = 8, -- between Goals and Settings
	COACH_W = 400, -- widest coach / toast chip (the longest coach line at COACH_TEXT fits)
	COACH_TEXT = 18, -- coach / toast words (M10: "a little bigger" than the pack sm chip's 16)
}

function Hud.hudScale(): number
	local H = Hud.HUD_SIZE
	local base = UI.scale()
	local size = UI.rootSize()
	if size.X >= H.DESKTOP_MIN_W and size.X >= size.Y then
		return math.max(H.DESKTOP_MIN, base * H.DESKTOP_FACTOR)
	end
	return base
end

-- a UIScale that follows Hud.hudScale() (not UI.addScale: the shared phone scale would reset it on every relayout)
function Hud.addHudScale(obj: GuiObject): UIScale
	el.hudScales = el.hudScales or {}
	local sc = UI.new("UIScale", { Name = "PhoneScale", Scale = Hud.hudScale(), Parent = obj })
	table.insert(el.hudScales, sc)
	return sc
end

-- QA fix: the pack Bar's track texture is near-black, so an empty (or nearly empty) bar read as a solid black slab.
-- Replace it with a visible slate track (rounded) under the fill; the fill and the dark outline shell stay the pack's.
local function softTrack(bar: any)
	local track = bar and bar.Root and bar.Root:FindFirstChild("Track")
	if track and track:IsA("ImageLabel") then
		track.ImageTransparency = 1
		track.BackgroundTransparency = 0
		track.BackgroundColor3 = Color3.fromRGB(88, 104, 132)
		if not track:FindFirstChildOfClass("UICorner") then
			UI.new("UICorner", { CornerRadius = UDim.new(0, 6), Parent = track })
		end
	end
end

local function levelGoalText(c: any): string
	if c.maxed then
		return "Top level!"
	elseif c.need > 0 then
		return c.into .. "/" .. c.need .. " to Level " .. (c.level + 1)
	end
	return "Place buildings to grow" -- no progress numbers from the server yet
end

local function buildLevelCard()
	local H = Hud.HUD_SIZE
	local f = UI.new("Frame", { Name = "LevelCard", BackgroundTransparency = 1, Position = UDim2.fromOffset(12, 8), Size = UDim2.fromOffset(H.WALLET_X + H.WALLET_W, H.ROW_Y + 55), Parent = hud.Root })
	Hud.addHudScale(f)
	local chip = UI.chip({ text = "City Level 1", icon = "star", family = "amber", width = LEVEL_CHIP_W, parent = f, name = "LevelChip", target = "city_level" })
	-- slim XP track (the slate track of the softTrack QA fix, drawn in code: no near-black pack texture), the progress
	-- words centred inside it. bar:Set(frac, animate) as the pack Bar had.
	local track = UI.new("Frame", { Name = "XpBar", BackgroundColor3 = Color3.fromRGB(88, 104, 132), BorderSizePixel = 0, Position = UDim2.fromOffset(0, H.BAR_Y), Size = UDim2.fromOffset(LEVEL_CHIP_W, H.BAR_H), Parent = f })
	UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = track })
	UI.new("UIStroke", { Thickness = 2, Color = UI.LINE, Parent = track })
	local fill = UI.new("Frame", { Name = "Fill", BackgroundColor3 = UI.familyColor("green"), BorderSizePixel = 0, Size = UDim2.fromScale(0, 1), Parent = track })
	UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = fill })
	local goal = UI.label("Place buildings to grow", 13, { Name = "Goal", Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = track })
	local bar: any = { Root = track, Fill = fill }
	function bar.Set(_, frac: number, animate: boolean?)
		local to = UDim2.fromScale(math.clamp(tonumber(frac) or 0, 0, 1), 1)
		if animate then
			TweenService:Create(fill, TweenInfo.new(0.4, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Size = to }):Play()
		else
			fill.Size = to
		end
	end
	el.level = { frame = f, chip = chip, goal = goal, bar = bar, last = -1, lastFrac = -1 }
	-- wallet chip beside the meter (docs/UI_ECONOMY.md 3.1): gold coin (UI.COIN_IMAGE over the drawn coin) + number
	-- (12.3K past 9999), "+n/min" under it. Right of the level chip, clear of the top-right buttons in both
	-- orientations. Read-only (static chip), tutorial target "wallet" (earn_coins step).
	local wallet = UI.chip({ text = "0", icon = "coin", family = "amber", width = H.WALLET_W, parent = f, name = "WalletChip", position = UDim2.fromOffset(H.WALLET_X, 0), target = "wallet" })
	local rate = UI.label("+0/min", 13, { Name = "Rate", Position = UDim2.fromOffset(H.WALLET_X, H.BAR_Y), Size = UDim2.fromOffset(H.WALLET_W, H.BAR_H), Parent = f })
	local wshown = Instance.new("NumberValue")
	wshown.Value = 0
	wshown.Changed:Connect(function(v)
		local t = UI.shortNumber(v)
		if wallet.Label.Text ~= t then
			wallet.Label.Text = t
		end
	end)
	el.wallet = { chip = wallet, rate = rate, shown = wshown, last = -1 }
end

-- M14 Part 3 C2 (contract 4.1.1): the gems chip, beside the coins. Its own frame (a direct child of the HUD root, so the
-- placing / Plot view collapse hides it with the rest) with the HUD scale; placed by layout(). The number is ALWAYS
-- state.gems (a replayed / settled reply carries no fresh numbers: never a locally added count). Shown once the
-- tutorial is done (like the Rebirth button): gems can only be earned after it (goals refill from then on), and the
-- tutorial's HUD layout stays exactly as it was. Read-only (static chip), tutorial / QA target "gems".
local function buildGemChip()
	local H = Hud.HUD_SIZE
	local f = UI.new("Frame", { Name = "GemCard", BackgroundTransparency = 1, Position = UDim2.fromOffset(12 + H.WALLET_X + H.WALLET_W + H.GEM_GAP, 8),
		Size = UDim2.fromOffset(H.GEM_W, 51), Parent = hud.Root })
	Hud.addHudScale(f)
	local chip = UI.chip({ text = "0", icon = "gem", family = "violet", width = H.GEM_W, parent = f, name = "GemChip", target = "gems" })
	chip.Root.Visible = false
	el.gems = { frame = f, chip = chip, last = -1 }
end

-- true while the gems chip is shown
local function gemChipShown(): boolean
	return el.gems ~= nil and el.gems.chip.Root.Visible
end

local function refreshGems(s)
	local g = el.gems
	if not g then
		return
	end
	local n = math.max(0, math.floor(tonumber(s.gems) or 0))
	if g.last ~= n then
		g.last = n
		g.chip.Label.Text = UI.shortNumber(n)
	end
	local vis = type(s.tutorial) == "table" and s.tutorial.done == true
	if g.chip.Root.Visible ~= vis then
		g.chip.Root.Visible = vis
		if Hud.relayout then
			Hud.relayout() -- landscape: the coach slot starts after it; portrait: the right column grows a cell
		end
	end
end

-- one soft amber ring grows off the level chip and fades (0.5 s). Never under reduced motion.
local function levelPulse(j)
	local root = j.chip.Root
	local w, h = root.Size.X.Offset, root.Size.Y.Offset
	local ring = UI.new("Frame", { Name = "LevelPulse", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(root.Position.X.Offset + w / 2, root.Position.Y.Offset + h / 2), Size = UDim2.fromOffset(w, h), ZIndex = 0, Parent = j.frame })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 18), Parent = ring })
	local stroke = UI.new("UIStroke", { Thickness = 3, Color = UI.familyColor("amber"), Parent = ring })
	local info = TweenInfo.new(0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	TweenService:Create(ring, info, { Size = UDim2.fromOffset(w + 20, h + 14) }):Play()
	TweenService:Create(stroke, info, { Transparency = 1 }):Play()
	task.delay(0.55, function()
		ring:Destroy()
	end)
end

local function refreshLevel(s)
	local j = el.level
	if not j then
		return
	end
	local c = State.cityLevel(s)
	local t = "City Level " .. c.level
	if j.chip.Label.Text ~= t then
		j.chip.Label.Text = t
	end
	if j.last >= 0 and c.level > j.last and not UI.Motion.reduced then
		levelPulse(j)
	end
	local g = levelGoalText(c)
	if j.goal.Text ~= g then
		j.goal.Text = g
	end
	if j.lastFrac ~= c.frac or j.last ~= c.level then
		-- a new level starts the bar from empty at once; progress inside a level slides
		j.bar:Set(c.frac, not UI.Motion.reduced and j.last == c.level)
		j.lastFrac = c.frac
	end
	j.last = c.level
end

-- wallet + coin pops ------------------------------------------------------------------------------------------
-- Count-up when coins rise (0.3-0.8 s; reduced motion: at once); a purchase sets the number at once.
-- Coin pops (comfort M2, docs/COMFORT_BUILD.md R4): at most ONE pop per income tick (a small rise of state.coins while
-- state.income.perMinute > 0, no other cause), beside the wallet chip, showing the tick's real total ("+26",
-- UI.shortNumber). None over buildings; none while a dialog or a reveal card is open; none under reduced motion (the
-- wallet number just updates). Wish claims and purchases never pop. QA: Hud.coinPopInfo().
Hud.suppressPopsUntil = 0
Hud.popsShown = 0
Hud.pops = { times = {} :: { number }, last = 0, lastAt = -math.huge }

-- delta: coins gained this tick. Returns pops shown (0 or 1).
function Hud.coinPops(s, delta: number): number
	local P = Hud.pops
	local w = el.wallet
	local lv = el.level
	if UI.Motion.reduced or not s or not w or not lv or (tonumber(delta) or 0) <= 0 then
		return 0
	end
	if Window.isOpen() or Hud.revealQueued() > 0 then
		return 0
	end
	-- one per tick, even if two pushes land inside the same tick
	if os.clock() - P.lastAt < math.min(1, (Tuning.INCOME_TICK_SECONDS or 2) / 2) then
		return 0
	end
	local H = Hud.HUD_SIZE
	local amount = math.floor(delta + 0.5)
	-- M14 Part 3 C3 (Q4 MINOR 1): the pop belongs to the COINS chip and carries the coin icon (never read as gems).
	-- Gems chip beside the wallet (landscape / desktop, tutorial done): the old spot right of the wallet is the gems
	-- chip, so the pop rises in the "+N/min" row, right of those words, under the wallet chip's bottom edge (clear of
	-- the number, the rate words and the gems chip). Otherwise (portrait, tutorial): right of the wallet chip as before.
	local text = "+" .. UI.shortNumber(amount)
	local popX, y0, y1
	if gemChipShown() and not UI.isPortrait() then
		popX = H.WALLET_X + math.ceil((H.WALLET_W + UI.textWidth(w.rate.Text, 13)) / 2) + 4
		y0, y1 = H.BAR_Y + 13, H.BAR_Y + 6
	else
		popX, y0, y1 = H.WALLET_X + H.WALLET_W + 4, 26, 14
	end
	local f = UI.new("Frame", { Name = "CoinPop", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.fromOffset(popX, y0), Size = UDim2.fromOffset(22 + UI.textWidth(text, 18) + 4, 22), ZIndex = 5, Parent = lv.frame })
	UI.coin(18, { Name = "Coin", Position = UDim2.fromOffset(0, 2), ZIndex = 5, Parent = f })
	local l = UI.label(text, 18, { Name = "Amount", Position = UDim2.fromOffset(22, 0), Size = UDim2.new(1, -22, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, ZIndex = 5, Parent = f })
	l.TextColor3 = Color3.fromRGB(255, 226, 120)
	P.last, P.lastAt = amount, os.clock()
	table.insert(P.times, os.clock())
	while #P.times > 0 and os.clock() - P.times[1] > 60 do
		table.remove(P.times, 1)
	end
	Hud.popsShown += 1
	TweenService:Create(f, TweenInfo.new(0.9, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Position = UDim2.fromOffset(popX, y1) }):Play()
	task.delay(0.55, function()
		if f.Parent then
			-- the words, their outline and the coin (image or drawn fallback) fade together
			local fade = TweenInfo.new(0.35, Enum.EasingStyle.Linear)
			for _, d in f:GetDescendants() do
				if d:IsA("TextLabel") then
					TweenService:Create(d, fade, { TextTransparency = 1 }):Play()
				elseif d:IsA("UIStroke") then
					TweenService:Create(d, fade, { Transparency = 1 }):Play()
				elseif d:IsA("ImageLabel") then
					TweenService:Create(d, fade, { ImageTransparency = 1, BackgroundTransparency = 1 }):Play()
				elseif d:IsA("GuiObject") and d.BackgroundTransparency < 1 then
					TweenService:Create(d, fade, { BackgroundTransparency = 1 }):Play()
				end
			end
		end
	end)
	task.delay(0.95, function()
		f:Destroy()
	end)
	return 1
end

-- QA (HAC_ClientDebug "coinPopInfo"): pops shown in the last 60 s, the last amount, all pops this session
function Hud.coinPopInfo(): any
	local P = Hud.pops
	local n = 0
	for _, t in P.times do
		if os.clock() - t <= 60 then
			n += 1
		end
	end
	return { last60s = n, lastAmount = P.last, total = Hud.popsShown, lastAgo = if P.lastAt > -math.huge then os.clock() - P.lastAt else false }
end

local function refreshWallet(s, prev)
	local w = el.wallet
	if not w then
		return
	end
	local coins = tonumber(s.coins) or 0
	local perMin = (type(s.income) == "table" and tonumber(s.income.perMinute)) or 0
	local rateText = "+" .. UI.shortNumber(perMin) .. "/min"
	if w.rate.Text ~= rateText then
		w.rate.Text = rateText
	end
	if w.last == coins then
		return
	end
	local before = w.last
	w.last = coins
	if w.tween then
		w.tween:Cancel()
		w.tween = nil
	end
	if before >= 0 and coins > before and not UI.Motion.reduced then
		local tw = TweenService:Create(w.shown, TweenInfo.new(math.clamp(0.1 * (coins - before), 0.3, 0.8), Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Value = coins })
		w.tween = tw
		tw:Play()
	else
		w.shown.Value = coins
		w.chip.Label.Text = UI.shortNumber(coins)
	end
	-- an income tick (not a join, a purchase, a wish reward or an offline payout): one pop at the wallet
	local prevCoins = prev and tonumber(prev.coins)
	if prevCoins and before >= 0 and coins > prevCoins and perMin > 0 and os.clock() > Hud.suppressPopsUntil then
		local delta = coins - prevCoins
		if delta <= math.max(2, perMin * (Tuning.INCOME_TICK_SECONDS * 2) / 60) then
			Hud.coinPops(s, delta)
		end
	end
end

-- top-right buttons + Book ------------------------------------------------------------------------------
-- QA 22 bug 2 / 14: the badge's centre sits on the button's top-right corner (half outside, above the word's line and
-- inside the label's side padding), so it never covers a letter; created hidden ("0" / unknown never shows)
local function countBadge(target: Instance, family: string, text: string?, width: number?, onTap: (() -> ())?): any
	local b = Pack.Badge.new({ text = text or "0", variant = "sm", family = family, static = true, shine = false, width = width or 36 })
	Pack.Badge.attachTo(b, target, "tr")
	b.Root.AnchorPoint = Vector2.new(0.5, 0.5)
	b.Root.Position = UDim2.new(1, -4, 0, 2)
	b.Root.Visible = false
	-- comfort M2 (R4, X4 finding 5): the pack badge is an ImageButton that swallowed taps on the button's corner. Every
	-- part of it lets taps through (Active / Interactable off); onTap: where Interactable cannot be set, a tap on the
	-- badge acts as the button's tap.
	for _, d in { b.Root, table.unpack(b.Root:GetDescendants()) } do
		local through = false
		if d:IsA("GuiObject") then
			d.Active = false
			through = pcall(function()
				(d :: any).Interactable = false
			end)
		end
		if onTap and not through and d:IsA("GuiButton") then
			(d :: GuiButton).Activated:Connect(onTap)
		end
	end
	return b
end

local REBIRTH_BADGE_W, REBIRTH_BADGE_IN = 64, 14 -- M14 M1: the "Ready" badge width and how far it sits inside the button
local function buildTopRight()
	-- Goals + Settings (the Eggs button is gone: eggs live in the Inventory menu). One word inside each button, no
	-- caption, no icon (UI.button: a pack Button with its single Label). Landscape: a row top-right; portrait: a
	-- column under it (layout()).
	local H = Hud.HUD_SIZE
	local gw, sw = UI.pieceWidth("Goals"), UI.pieceWidth("Settings")
	local f = UI.new("Frame", { Name = "TopRight", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -12, 0, 8), Size = UDim2.fromOffset(gw + H.PAIR_GAP + sw, 55), Parent = hud.Root })
	Hud.addHudScale(f)
	el.topRightList = UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, HorizontalAlignment = Enum.HorizontalAlignment.Right, Padding = UDim.new(0, H.PAIR_GAP), SortOrder = Enum.SortOrder.LayoutOrder, Parent = f })
	local wishes = UI.button({ name = "Wishes", text = "Goals", family = "amber", width = gw, parent = f, layoutOrder = 1, target = "wishes", onClick = function() Hud.openWishes() end })
	local settings = UI.button({ name = "Settings", text = "Settings", family = "slate", width = sw, parent = f, layoutOrder = 3, onClick = function() Hud.openSettings() end })
	el.wishBadge = countBadge(wishes.Root, "red", nil, nil, function() Hud.openWishes() end)
	el.topRight = f
	el.topRightBtns = { wishes.Root, settings.Root }

	-- inside the level card so it scales with it (UIScale does not move siblings). One word inside each button; the
	-- row is placed by layout() (landscape: one row, portrait: 2 x 2; hidden ones leave no gap).
	local left = UI.new("Frame", { Name = "LeftCol", BackgroundTransparency = 1, Position = UDim2.fromOffset(0, H.ROW_Y), Size = UDim2.fromOffset(4 * (H.SHORTCUT_MIN_W + H.GAP), 55), Parent = el.level.frame })
	local function shortcut(name: string, word: string, family: string, onClick: () -> ()): any
		return UI.button({ name = name, text = word, family = family, width = math.max(H.SHORTCUT_MIN_W, UI.pieceWidth(word)), parent = left, onClick = onClick })
	end
	local book = shortcut("Book", "Book", "violet", function() Hud.openBlueprint() end)
	-- M14 T1 "My Plot": away from the own plot it takes the avatar home; on it, the Plot view (Hud.myPlot)
	local plotBtn = shortcut("PlotView", "My Plot", "cyan", function()
		Hud.myPlot()
	end)
	UI.tagTarget(plotBtn.Root, "my_plot")
	-- Visit: the Shop, the Plaza and other players' plots in this server; Guestbook: the four reaction counts
	local visit = shortcut("Visit", "Visit", "green", function() Hud.openVisit() end)
	UI.tagTarget(visit.Root, "visit")
	local guest = shortcut("Guestbook", "Guests", "pink", function() Hud.openGuestbook() end)
	el.guestBadge = countBadge(guest.Root, "red")
	el.guestBadge.Root.Visible = false
	el.plotBtn = plotBtn
	-- Comfort H1: how many eggs are Ready (World.readyCount; refreshed by refreshCoach, 1 Hz); hidden at 0 and while placing
	el.plotBadge = countBadge(plotBtn.Root, "green")
	el.plotCol = plotBtn.Root -- M14 T1: stays visible while visiting (it brings the player home)
	-- M14 M1: Rebirth (the prestige menu, CharterPanel); amber (no other shortcut uses it). Badge "Ready" (a word, never
	-- colour alone) when the next fee is affordable; hidden while no Rebirth is offered and some are left; after the last
	-- one it stays (no badge) and opens the finished menu. Landscape: the fifth in the row; portrait: row 3 of the grid.
	local rebirth = shortcut("Rebirth", "Rebirth", "amber", function()
		Hud.openRebirth()
	end)
	UI.tagTarget(rebirth.Root, "rebirth")
	el.rebirthBtn = rebirth
	el.rebirthBadge = countBadge(rebirth.Root, "green", "Ready", REBIRTH_BADGE_W, function()
		Hud.openRebirth()
	end)
	-- on the button's RIGHT edge, not its top-right corner: the cells above it (Visit / Guests in the portrait grid) sit
	-- 6 px away and a corner badge covered them; right of it is free in both shapes (layout() counts the overhang)
	el.rebirthBadge.Root.AnchorPoint = Vector2.new(0, 0.5)
	el.rebirthBadge.Root.Position = UDim2.new(1, -REBIRTH_BADGE_IN, 0.5, 0)
	el.left = left
	el.leftCols = { book.Root, plotBtn.Root, visit.Root, guest.Root, rebirth.Root }
end

-- M14 M1: the Rebirth button's visibility and "Ready" badge follow state.charter / state.rebirths (CharterText.button)
local function refreshRebirthButton()
	local b = el.rebirthBtn
	if not b then
		return
	end
	local vis, ready = CharterPanel.buttonState()
	-- M14P2 W3 (Q3 finding 7, lead's ruling): hidden until the tutorial is done
	local s = State.state
	vis = vis and type(s) == "table" and type(s.tutorial) == "table" and s.tutorial.done == true
	local changed = b.Root.Visible ~= vis
	b.Root.Visible = vis
	el.rebirthBadge.Root.Visible = vis and ready
	if changed and Hud.relayout then
		Hud.relayout() -- a hidden shortcut leaves no gap
	end
end
Hud.refreshRebirthButton = refreshRebirthButton
-- the Rebirth button's whole action (HAC_ClientDebug "charter", "hud" calls this same function)
function Hud.openRebirth()
	CharterPanel.open()
end
-- QA: the button as drawn (visible, badge, its rect and the badge's, the row's rect)
function Hud.rebirthButtonInfo(): any
	local b, bd = el.rebirthBtn, el.rebirthBadge
	if not b then
		return false
	end
	local function rect(o: GuiObject): any
		return { o.AbsolutePosition.X, o.AbsolutePosition.Y, o.AbsoluteSize.X, o.AbsoluteSize.Y }
	end
	local cols = {}
	for _, c in el.leftCols do
		cols[c.Name] = if c.Visible then rect(c) else false
	end
	return { visible = b.Root.Visible, badge = bd.Root.Visible, badgeText = bd.Label and bd.Label.Text or false, rect = rect(b.Root),
		badgeRect = rect(bd.Root), cols = cols, topRight = el.topRight and rect(el.topRight) or false,
		coach = el.coachHolder and rect(el.coachHolder) or false, wallet = el.wallet and rect(el.wallet.rate) or false,
		-- M14 Part 3 C2: the coins and gems chips as drawn (rects, words, shown) and the coach chip's own rect
		walletChip = el.wallet and rect(el.wallet.chip.Root) or false, walletText = el.wallet and el.wallet.chip.Label.Text or false,
		gems = el.gems and el.gems.chip.Root.Visible and rect(el.gems.chip.Root) or false, gemsText = el.gems and el.gems.chip.Label.Text or false,
		gemsIcon = el.gems and (function()
			local fb = el.gems.chip.Root:FindFirstChild("IconFallback", true)
			return if fb and fb:IsA("GuiObject") and fb.Visible then "fallback" else "image"
		end)() or false,
		levelChip = el.level and rect(el.level.chip.Root) or false, levelBar = el.level and rect(el.level.bar.Root) or false,
		coachChip = el.coachChip and el.coachChip.Root and el.coachChip.Root.Parent and rect(el.coachChip.Root) or false,
		inventory = el.inv and el.inv.frame.Visible and rect(el.inv.frame) or false }
end

-- Inventory button (replaces the bottom tray): ONE compact pack button, the single word "Inventory" inside (no icon,
-- so nothing can turn into a second word), 132 x 55 design px (x HUD scale; >= 48 px tap target on a phone). Bottom
-- centre: landscape bottom 8 px above the safe-area edge (x 356..488, y 327..382 at 844 x 390), between the
-- thumbstick (left 190) and jump (right 170) zones; portrait 160 px above the bottom (x 129..261, y 629..684 at
-- 390 x 844), above both touch zones (bottom 150 px). Hidden while placing, in Plot view selection, and on someone
-- else's plot. Badge: "New" (green word) when something arrived since the menu was last opened, else the number of
-- eggs waiting while a cradle is free (slate number).
local INV_W = 132
local function buildInventoryButton()
	local w = math.max(INV_W, UI.pieceWidth("Inventory"))
	local f = UI.new("Frame", { Name = "InventoryBtn", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -8), Size = UDim2.fromOffset(w, 59), Parent = hud.Root })
	Hud.addHudScale(f)
	local b = UI.button({ text = "Inventory", family = "cyan", width = w, parent = f, name = "OpenInventory", target = "inventory", onClick = function()
		Hud.openInventory()
	end })
	local newBadge = countBadge(b.Root, "green", "New", 52, function() Hud.openInventory() end)
	local eggBadge = countBadge(b.Root, "slate", nil, nil, function() Hud.openInventory() end)
	el.inv = { frame = f, button = b, newBadge = newBadge, eggBadge = eggBadge }
end

-- M14 R1 (contract M14_PART2 4.3): "Roads" in the Build view starts the same paint mode as the Inventory's Decor row
-- (RoadPaint.begin; that row stays). It sits in the bar block's column right above the docked Inventory button
-- (Hud.placingLayout) and shows only while resting in the own Build view: no ghost, no selection, not painting (the
-- paint bar takes its place), not visiting. The one-time tip (lead's ruling, no saved field): once per session, the
-- first time the Build view opens while the own plot has no road tile and the tutorial is done. Kept in `el` fields
-- (no new top-level local).
Hud.ROADS_TIP = "Tip: lay your streets first, then build along them."
function Hud.openRoads()
	local mod = Client:FindFirstChild("RoadPaint")
	local ok, RP = false, nil
	if mod then
		ok, RP = pcall(require, mod)
	end
	if ok and type(RP) == "table" and type(RP.begin) == "function" then
		RP.begin()
	end
end

function Hud.roadPaintActive(): boolean
	local mod = Client:FindFirstChild("RoadPaint")
	local ok, RP = false, nil
	if mod then
		ok, RP = pcall(require, mod)
	end
	return ok and type(RP) == "table" and RP.active == true
end

-- M14P2 W3 (Q3 finding 5): Roads' bottom sits ROADS_GAP px above the top of the docked Inventory button's corner badge
-- ("New" / egg count: a "sm" pack badge 36 design px tall, centred 2 px below the button's top, so it reaches
-- INV_BADGE_OVER design px above it, times the HUD scale like the button). Root offsets are screen px, so the gap is
-- 8 px at every UI scale; Roads clears the badge (shown or not, so the button never jumps) and the button by more.
local ROADS_GAP, INV_BADGE_OVER = 8, 16
function Hud.roadsPosition(): UDim2
	local hs = Hud.hudScale()
	return UDim2.new(1, -8, 1, -(16 + 59 * UI.scale() + 59 * hs + INV_BADGE_OVER * hs + ROADS_GAP))
end

function Hud.buildRoadsButton()
	local w = math.max(INV_W, UI.pieceWidth("Roads"))
	local f = UI.new("Frame", { Name = "RoadsBtn", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 1), Position = UDim2.new(1, -8, 1, -100), Size = UDim2.fromOffset(w, 59), Visible = false, Parent = hud.Root })
	Hud.addHudScale(f)
	local b = UI.button({ text = "Roads", family = "violet", width = w, parent = f, name = "OpenRoads", target = "roads_button", onClick = function()
		Hud.openRoads()
	end })
	el.roads = { frame = f, button = b, tipShown = false, wasView = false }
	-- visibility + the tip follow the Build view each frame (Placement and RoadPaint have no change signal; cheap)
	RunService.Heartbeat:Connect(function()
		local r = el.roads
		local view = Placement.plotView == true and Hud.visiting == nil and not Placement.blocked
		local painting = Hud.roadPaintActive()
		-- (M15 FX1, RV5 N2: not in the 0.15 s between two continuous ghosts either: it sat on the placing block)
		local show = view and Placement.active == nil and Placement.pendingNext ~= true and Placement.selected == nil and not painting
			and not (UI.isPortrait() and Window.isOpen())
		if r.frame.Visible ~= show then
			r.frame.Visible = show
		end
		if show then
			local pos = Hud.roadsPosition()
			if r.frame.Position ~= pos then
				r.frame.Position = pos
			end
		end
		local s = State.state
		local eligible = type(s) == "table" and type(s.tutorial) == "table" and s.tutorial.done == true
			and not (type(s.plot) == "table" and s.plot.roads ~= nil)
		-- M14 R1 round 2 (lead's rulings): the first Build view open that qualifies arms the tip; opened straight into
		-- paint mode (e.g. the Inventory row) spends it unseen. An armed tip waits, in the resting Build view, until the
		-- coach slot is free (no toast, banner, dialog or other hint), then shows for 10 s. Still once per session.
		if view and not r.wasView and not r.tipShown and not r.armed and eligible then
			if painting then
				r.tipShown = true
			else
				r.armed = true
			end
		end
		if r.armed and not r.tipShown and show and eligible and Hud.coachSlotFree() then
			r.tipShown, r.armed = true, false
			Hud.hint(Hud.ROADS_TIP, "roads_button", 10)
		end
		r.wasView = view
	end)
end

-- M14 R1 round 2: true when nothing else holds the coach line (toast shown or queued, level-up banner, a dialog, the
-- tutorial's "City Level" line, another hint)
function Hud.coachSlotFree(): boolean
	local now = os.clock()
	if (toastText ~= nil and now < toastUntil) or Hud.toasts.cur ~= nil or #Hud.toasts.queue > 0 then
		return false
	end
	local b = Hud.bannerFrame
	if (b and b.Parent) or Window.isOpen() then
		return false
	end
	return now - (Hud.doneLineAt or -math.huge) > 5 and now >= (Hud.hintUntil or 0)
end

-- QA (HOOK): the Roads button's rect (GUI px) and state
function Hud.roadsButtonInfo(): any
	local r = el.roads
	if not r then
		return false
	end
	local f = r.frame
	return { visible = f.Visible, x = f.AbsolutePosition.X, y = f.AbsolutePosition.Y, w = f.AbsoluteSize.X, h = f.AbsoluteSize.Y,
		tipShown = r.tipShown, armed = r.armed == true, slotFree = Hud.coachSlotFree() }
end

local function firstEmptyCradle(s): number?
	for i = 1, s.cradles.unlocked do
		if not s.cradles.slots[i] then
			return i
		end
	end
	return nil
end

local function refreshTopRight(s)
	local claimable = 0
	for _, fam in UI.FAMILY_ORDER do
		local slot = s.wishes and s.wishes[fam]
		for _, w in (slot and slot.list) or {} do
			if w.satisfied then
				claimable += 1
			end
		end
	end
	el.wishBadge.Root.Visible = claimable > 0
	el.wishBadge.Label.Text = tostring(claimable)
	local inv = el.inv
	local I = Inv()
	if inv then
		local isNew = I ~= nil and I.hasNew()
		local eggs = if I then I.eggsWaiting(s) else #(s.shelf or {})
		inv.newBadge.Root.Visible = isNew
		inv.eggBadge.Root.Visible = not isNew and eggs > 0 and firstEmptyCradle(s) ~= nil
		inv.eggBadge.Label.Text = tostring(eggs)
	end
end

-- Hatch holds: from the Hatch tap until its card opens, the hatched building must not show anywhere else (the server
-- commits and pushes the new storage before the sequence reaches the pop). [cradle index] = {resultId = id?, at}.
-- While a reply is still out the Inventory keeps its view; once the reply is in, that building is subtracted.
local hatchHolds: { [number]: any } = {}
local function holdPending(): boolean
	for _, h in hatchHolds do
		if not h.resultId then
			return true
		end
	end
	return false
end
Hud.hatchHolds = hatchHolds

local function refreshInventory(s)
	local I = Inv()
	if I and s then
		local ok, err = pcall(I.refresh, s)
		if not ok then
			warn("[HAC] Inventory.refresh: " .. tostring(err))
		end
		refreshTopRight(s)
	end
end

function Hud.openInventory(tab: string?, opts: any?)
	local I = Inv()
	if not I then
		Hud.toast(State.message({ ok = false, err = "error" }) or State.FALLBACK_WORDS, 2, "error") -- fix pass B: no bare "Try again"
		return
	end
	local ok, err = pcall(I.open, tab, opts)
	if not ok then
		warn("[HAC] Inventory.open: " .. tostring(err))
	end
	if State.state then
		refreshTopRight(State.state)
	end
end
-- the old Eggs shelf entry point (ShopPanel host, older callers): the Inventory's Eggs tab
function Hud.openShelf()
	Hud.openInventory("eggs")
end

-- City goals (the Wish Board; internal name wishes) ----------------------------------------------------------
-- Optional goals, never needed to progress. Three family slots (tabs, one word each), up to 2 goals each. Row = kind
-- icon + word, title, reward (coin + "+20 coins"), ONE button: Claim (green) when satisfied, else "Not yet". An open
-- slot shows a "New goal in m:ss" row in the content area; the other tabs show their countdown beside the tab.
-- Rewards are coins (state wish.reward = {coins = n}); goals never pay eggs.
local wishKit, wishFamily = nil, "Home"
local KIND_ICON = { decor = "green", joy = "heart", level = "star", city = "star", city_level = "star", land = "home", place_more = "home" }
-- 1-word captions under the kind icon (12 px in 58 px). `joy` (old saves) counts Neighbor Likes, so it reads "Likes";
-- City Level goals (if T3 adds them) read "Level". No "Charm" anywhere (docs/THEMES_PASS.md section 6).
local KIND_WORD = { decor = "Decor", joy = "Likes", level = "Level", city = "Level", city_level = "Level", land = "Land", place_more = "Build" }

local function modalOffset(h: number): number
	-- landscape phones: lift tall dialogs so a toast fits under them (see Hud.toast)
	if UI.isPortrait() then
		return 0
	end
	return math.clamp(135 - h / 2, h / 2 - 191, 0)
end

local function buildWishBoard()
	if wishKit then
		wishKit.Root:Destroy()
	end
	local portrait = UI.isPortrait()
	local w, h = if portrait then 366 else 640, if portrait then 600 else 310
	wishKit = modalKit("WishBoard", w, h)
	local panel = panelWithClose(wishKit, "City goals", "amber", w, h)
	-- no header timer: the open tab's refill status is the "New goal in m:ss" row in the content area (one place)
	-- landscape: tab column 172 wide = tab (124 max) + the other tabs' refill countdowns to the right
	local tabs = UI.new("Frame", { Name = "Tabs", BackgroundTransparency = 1, Size = if portrait then UDim2.new(1, 0, 0, 80) else UDim2.new(0, 172, 1, 0), Parent = panel.Body })
	UI.new("UIListLayout", { FillDirection = if portrait then Enum.FillDirection.Horizontal else Enum.FillDirection.Vertical, Padding = UDim.new(0, if portrait then 8 else 12), SortOrder = Enum.SortOrder.LayoutOrder, Parent = tabs })
	local rows = UI.new("Frame", { Name = "Rows", BackgroundTransparency = 1, Position = if portrait then UDim2.fromOffset(0, 92) else UDim2.fromOffset(182, 0), Size = if portrait then UDim2.new(1, 0, 1, -92) else UDim2.new(1, -182, 1, 0), Parent = panel.Body })
	UI.new("UIListLayout", { Padding = UDim.new(0, if portrait then 12 else 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = rows })
	wishKit.panel, wishKit.tabs, wishKit.rows, wishKit.portrait = panel, tabs, rows, portrait
	wishKit.setOffset(modalOffset(h))
	wishKit.key = ""
	wishKit.tabTimers = {}
end

-- Wish claim accent, ONE focal point plus the `wish_claim` sound:
-- - board stays open (normal play): the claimed row's reward egg chip; 6 small stars burst out of it (0.45 s, in the
--   Modal gui so they draw over the board). Reduced motion: one static star for 0.5 s.
-- - tutorial (the claim closes the board): Fx `wish_claim` at the character root, as Fx is tuned for (FX_SFX.md).
local function claimFocus(uid: string): Vector2?
	local row = wishKit and wishKit.rows:FindFirstChild("Wish_" .. uid)
	local reward = row and row:FindFirstChild("Reward", true)
	if reward and reward:IsA("GuiObject") and reward.AbsoluteSize.X > 0 then
		return reward.AbsolutePosition + reward.AbsoluteSize / 2
	end
	return nil
end

local function claimAccent(at: Vector2?, fam: string, boardCloses: boolean)
	sfx("wish_claim")
	if boardCloses then
		-- above the head: at the root the burst sat inside the avatar, which the default camera looks through
		local char = Players.LocalPlayer.Character
		local root = char and char:FindFirstChild("HumanoidRootPart")
		if root and root:IsA("BasePart") then
			fx("wish_claim", root.CFrame + Vector3.new(0, 3.2, 0), { family = fam })
		end
		return
	end
	if not at then
		return
	end
	local p = at - modal.Root.AbsolutePosition
	local amber = UI.familyColor("amber")
	if UI.Motion.reduced then
		local st = UI.shape("star", 28, amber)
		st.Name = "ClaimStar"
		st.AnchorPoint = Vector2.new(0.5, 0.5)
		st.Position = UDim2.fromOffset(p.X, p.Y)
		st.ZIndex = 60
		st.Parent = modal.Root
		task.delay(0.5, function()
			st:Destroy()
		end)
		return
	end
	local info = TweenInfo.new(0.45, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
	for k = 1, 6 do
		local a = (k - 1) / 6 * math.pi * 2
		local st = UI.shape("star", 18, amber)
		st.Name = "ClaimStar"
		st.AnchorPoint = Vector2.new(0.5, 0.5)
		st.Position = UDim2.fromOffset(p.X, p.Y)
		st.ZIndex = 60
		st.Parent = modal.Root
		TweenService:Create(st, info, { Position = UDim2.fromOffset(p.X + math.cos(a) * 44, p.Y + math.sin(a) * 44), Size = UDim2.fromOffset(4, 4) }):Play()
		task.delay(0.5, function()
			st:Destroy()
		end)
	end
end

local function rewardCoins(reward: any): number?
	return if type(reward) == "table" then tonumber(reward.coins) else nil
end

-- M14 Part 3 C2: the gems a goal pays (state wish.reward.gems = Tuning.WISH_GEMS); nil when none (an older server)
local function rewardGems(reward: any): number?
	local g = if type(reward) == "table" then tonumber(reward.gems) else nil
	return if g and g > 0 then g else nil
end

local function claim(fam: string, uid: string)
	local focus = claimFocus(uid) -- the row is rebuilt when the state changes, so read its place first
	local coins, gems = nil, nil
	local before = State.state
	if before then
		for _, w in before.wishes[fam].list do
			if w.uid == uid then
				coins = rewardCoins(w.reward)
				gems = rewardGems(w.reward) -- M14 Part 3 C2: the card's own number (shown before the claim), never the reply's
			end
		end
	end
	Hud.suppressPopsUntil = os.clock() + 2 -- the reward is not income: no coin pops for it
	local reply = State.request("ClaimWish", { family = fam, uid = uid }, "claim")
	Hud.lastClaimReply = reply
	if reply.ok then
		claimAccent(focus, fam, false)
		local words = if coins then "+" .. UI.shortNumber(coins) .. " coins" else "Goal done"
		if gems then
			words ..= (if coins then " and +" else "! +") .. UI.shortNumber(gems) .. " gems"
		end
		Hud.toast(words .. "!", 3, "reward") -- M13 B41 (D11)
	else
		Hud.toastReply(reply, 3)
	end
end

-- M13 B41 (contract section 3): the two server events. tutorial_reward {step, coins} -> the coin toast ("+50 coins!");
-- legacy_income {perMin} -> one calm toast that the gardens changed and the town keeps its income. Whatever carries
-- them from the server (B40) calls this once per event; anything else is ignored. Returns the words shown (or nil).
function Hud.serverEvent(ev: any): string?
	if type(ev) ~= "table" then
		return nil
	end
	if ev.kind == "tutorial_reward" and (tonumber(ev.coins) or 0) > 0 then
		Hud.suppressPopsUntil = os.clock() + 2 -- a reward, not income: no coin pop for it
		local words = "+" .. UI.shortNumber(tonumber(ev.coins) :: number) .. " coins!"
		Hud.toast(words, 3, "reward")
		return words
	elseif ev.kind == "legacy_income" and (tonumber(ev.perMin) or 0) > 0 then
		local words = "Gardens give no Likes now. Your income stays." -- short: the long line shrank in the toast
		Hud.toast(words, 6, "info")
		return words
	end
	return nil
end

-- small icon + 1-word caption (kind of goal)
local function kindIcon(wish: any): (string, string)
	if wish.kind == "neighbor" or wish.kind == "pair" then
		local f = UI.FAMILY[wish.family or ""]
		if f then
			return f.icon, f.word
		end
		return "home", "Nearby" -- comfort M2: fits the 58 px column at 12 px ("Neighbors" needed 9 px)
	end
	return KIND_ICON[wish.kind] or "scroll", KIND_WORD[wish.kind] or "Goal"
end

-- reward: coin icon + "+20" (number + word "coins" read together with the icon; never an egg)
local function rewardChip(parent: Instance, reward: any, pos: UDim2, portrait: boolean?)
	local n = rewardCoins(reward)
	local gems = rewardGems(reward)
	if gems then
		-- M14 Part 3 C2 (contract 4.1.2): the gems the claim pays, shown before the claim, beside the coins: two lines,
		-- each an icon + "+n" (landscape: 62 px wide, the icons carry the unit; portrait: the words "coins" / "gems" too)
		local w = if portrait then 150 else 62
		-- portrait: from y 58 (the row's content box ends at 117: two 24 px lines + 2 px gap end at 108)
		local f = UI.new("Frame", { Name = "Reward", BackgroundTransparency = 1, Position = if portrait then UDim2.fromOffset(pos.X.Offset, 58) else pos, Size = UDim2.fromOffset(w, 50), Parent = parent })
		for i, line in { { "coin", n, "coins", "Coins" }, { "gem", gems, "gems", "Gems" } } do
			local y = (i - 1) * 26
			local ic = UI.icon(line[1], 22)
			ic.Name = line[4] .. "Icon"
			ic.Position = UDim2.fromOffset(1, y + 1)
			ic.Parent = f
			local words = if line[2] then "+" .. UI.shortNumber(line[2]) .. (if portrait then " " .. line[3] else "") else line[4]
			local l = UI.label(words, 15, { Name = line[4], Position = UDim2.fromOffset(27, y), Size = UDim2.fromOffset(w - 27, 24), TextXAlignment = Enum.TextXAlignment.Left, Parent = f })
			l.TextScaled = true
			UI.new("UITextSizeConstraint", { MaxTextSize = 15, MinTextSize = 12, Parent = l })
		end
		return f
	end
	local f = UI.new("Frame", { Name = "Reward", BackgroundTransparency = 1, Position = pos, Size = UDim2.fromOffset(62, 56), Parent = parent })
	local coin = UI.coin(32)
	coin.Position = UDim2.fromOffset(15, 0)
	coin.Parent = f
	UI.label(if n then "+" .. UI.shortNumber(n) .. " coins" else "Coins", 13, { Name = "Coins", Position = UDim2.fromOffset(-8, 36), Size = UDim2.fromOffset(78, 18), Parent = f })
	return f
end

-- M10 A22: goals on the board in a state (all slots), for the "New goals!" pointer; a Hud field, not a main-chunk local
function Hud.goalCount(s: any): number
	local n = 0
	for _, f in UI.FAMILY_ORDER do
		n += #((s and s.wishes and s.wishes[f] and s.wishes[f].list) or {})
	end
	return n
end

-- fix pass B (QA-B bug 2): what a greyed goal still needs, in a few words (a tap on "Not yet" says it)
function Hud.wishNeed(wish: any): string
	local s = State.state
	if wish.kind == "place_more" and type(wish.target) == "number" and s and type(s.items) == "table" then
		local need = wish.target - #s.items
		if need > 0 then
			return "Place " .. need .. " more building" .. (if need == 1 then "" else "s")
		end
	elseif wish.kind == "city_level" and type(wish.level) == "number" then
		return "Reach City Level " .. wish.level .. " first"
	end
	return if type(wish.text) == "string" and wish.text ~= "" then "Still to do: " .. wish.text else "Not done yet. Finish the goal first"
end

local function wishRow(order: number, fam: string, wish: any, portrait: boolean): Instance
	local rowW = if portrait then 320 else 408
	local rowH = if portrait then 130 else 88
	local inset = Pack.Inset.new({ variant = "br", family = "amber", size = UDim2.fromOffset(rowW, rowH), scroll = false })
	inset.Root.LayoutOrder = order
	inset.Root.Name = "Wish_" .. wish.uid
	local body = inset.Body
	local iconName, word = kindIcon(wish)
	-- Inset content box is rowW - 44 wide (pack padding): kind 0..46, text 50..192, reward 196..258, Claim 264..364
	local kind = UI.new("Frame", { Name = "Kind", BackgroundTransparency = 1, Position = UDim2.fromOffset(0, if portrait then 2 else 0), Size = UDim2.fromOffset(46, 56), Parent = body })
	local cap = UI.label(word, 12, { Name = "KindWord", Position = UDim2.fromOffset(-6, 37), Size = UDim2.fromOffset(58, 16), TextScaled = true, Parent = kind })
	UI.new("UITextSizeConstraint", { MaxTextSize = 12, MinTextSize = 12, Parent = cap }) -- comfort M2: floor 12 px (was 9); every kind word fits 58 px
	-- an icon with no glyph (scroll / heart / green) is blank when its image fails: drop it and centre the word
	local ic = UI.icon(iconName, 36, nil, function(ok)
		if not ok and not UI.hasGlyph(iconName) and cap.Parent then
			cap.Position = UDim2.fromOffset(-6, 20)
		end
	end)
	ic.Position = UDim2.fromOffset(5, 0)
	ic.Parent = kind
	UI.label(wish.text, 15, { Name = "Text", Position = UDim2.fromOffset(50, 0), Size = UDim2.fromOffset(if portrait then rowW - 100 else 142, if portrait then 50 else 58), TextWrapped = true, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Center, Parent = body })
	rewardChip(body, wish.reward, if portrait then UDim2.fromOffset(4, 62) else UDim2.fromOffset(196, 0), portrait)
	local claimBox = UI.new("Frame", { Name = "Claim", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0), Position = if portrait then UDim2.new(1, -4, 0, 58) else UDim2.new(1, 0, 0, 0), Size = UDim2.fromOffset(100, 59), Parent = body })
	if wish.satisfied then
		UI.button({ text = "Claim", icon = "check", family = "green", width = 100, parent = claimBox, name = "ClaimOn", target = "claim", onClick = function()
			task.spawn(claim, fam, wish.uid)
		end })
	else
		-- not ready: flat slate, no icon, word "Not yet" (never colour alone)
		UI.button({ text = "Not yet", family = "slate", width = 100, disabled = true, parent = claimBox, name = "ClaimOff" })
		-- fix pass B (QA-B bug 2, R4): a tap on the greyed button says what is still needed instead of nothing
		local tap = UI.new("TextButton", { Name = "ClaimOffTap", Text = "", BackgroundTransparency = 1, AutoButtonColor = false, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = claimBox })
		tap.Activated:Connect(function()
			Hud.toast(Hud.wishNeed(wish), 3, "info")
		end)
	end
	return inset.Root
end

local function refreshWishBoard(s)
	if not wishKit or not s then
		return
	end
	local portrait = wishKit.portrait
	local parts = { wishFamily }
	for _, fam in UI.FAMILY_ORDER do
		local slot = s.wishes[fam]
		table.insert(parts, fam .. ":" .. slot.nextRefillAt)
		for _, w in slot.list do
			table.insert(parts, w.uid .. (if w.satisfied then "+" else "-"))
		end
	end
	local key = table.concat(parts, "|")
	if key ~= wishKit.key then
		wishKit.key = key
		for _, c in wishKit.tabs:GetChildren() do
			if c:IsA("GuiObject") then
				c:Destroy()
			end
		end
		for _, c in wishKit.rows:GetChildren() do
			if c:IsA("GuiObject") then
				c:Destroy()
			end
		end
		wishKit.tabTimers = {}
		for i, fam in UI.FAMILY_ORDER do
			local meta = UI.FAMILY[fam]
			local sel = fam == wishFamily
			local holder = UI.new("Frame", { BackgroundTransparency = 1, Size = UDim2.fromOffset(if portrait then 100 else 172, if portrait then 78 else 59), LayoutOrder = i, Parent = wishKit.tabs })
			-- one word per tab (docs/UI_TRACE.md Worker 03 item 1); the family colour stays when selected, and the chosen
			-- tab is ALSO wider, stepped in and marked by a white bar (never colour alone)
			local tab = UI.tab({ text = meta.word, family = meta.color, selectedFamily = meta.color, width = if sel then (if portrait then 108 else 124) else (if portrait then 92 else 108), selected = sel, parent = holder, name = "Tab_" .. fam, debounce = 0.15,
				position = if sel and not portrait then UDim2.fromOffset(10, 0) else nil, onClick = function()
					wishFamily = fam
					refreshWishBoard(State.state)
				end })
			if sel then
				local bar = UI.new("Frame", { Name = "Chosen", BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, AnchorPoint = if portrait then Vector2.new(0.5, 0) else Vector2.new(0, 0.5), Position = if portrait then UDim2.new(0.5, 0, 0, 62) else UDim2.new(0, 0, 0.5, -2), Size = if portrait then UDim2.fromOffset(60, 5) else UDim2.fromOffset(5, 40), Parent = holder })
				UI.new("UICorner", { CornerRadius = UDim.new(0, 3), Parent = bar })
				UI.new("UIStroke", { Thickness = 2, Color = UI.LINE, Parent = bar })
			end
			local slot = s.wishes[fam]
			local n = 0
			for _, w in slot.list do
				if w.satisfied then
					n += 1
				end
			end
			if n > 0 then
				local b = Pack.Badge.new({ text = tostring(n), variant = "sm", family = "red", static = true, shine = false, width = 32 })
				Pack.Badge.attachTo(b, tab.Root, "tr")
				-- nudge out past the corner so the count never covers the family word
				b.Root.Position += UDim2.fromOffset(14, -6)
			end
			if not sel and #slot.list < Config.WISH_SLOT_CAP and slot.nextRefillAt > 0 then
				-- another slot's refill countdown: clock glyph + m:ss beside its tab (landscape) or under it (portrait),
				-- never on it. The open tab's countdown is the "New goal in" row in the content area instead.
				local rf = UI.new("Frame", { Name = "Refill_" .. fam, BackgroundTransparency = 1, Position = if portrait then UDim2.fromOffset(16, 59) else UDim2.fromOffset(112, 0), Size = if portrait then UDim2.fromOffset(70, 18) else UDim2.fromOffset(60, 55), Parent = holder })
				local ck = UI.icon("clock", 16)
				ck.AnchorPoint = Vector2.new(0, 0.5)
				ck.Position = UDim2.new(0, 0, 0.5, 0)
				ck.Parent = rf
				wishKit.tabTimers[fam] = UI.label("0:00", 14, { Name = "Time", Position = UDim2.fromOffset(19, 0), Size = UDim2.new(1, -19, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = rf })
			end
		end
		local slot = s.wishes[wishFamily]
		for i, w in slot.list do
			wishRow(i, wishFamily, w, portrait).Parent = wishKit.rows
		end
		wishKit.emptyLabel = nil
		wishKit.boardEmpty = false
		if #slot.list < Config.WISH_SLOT_CAP then
			-- a fresh player's board is empty for one refill interval after the tutorial (known gap, server-side refill
			-- timing); the empty line then says what to do meanwhile instead of only a countdown
			local total = 0
			for _, f in UI.FAMILY_ORDER do
				total += #((s.wishes[f] and s.wishes[f].list) or {})
			end
			wishKit.boardEmpty = total == 0
			-- a proper empty row on the goal rows' grid: same card, width, left edge and columns (clock in the kind
			-- column 0..46, the status where a goal's title sits, x 50), so it never reads as floating text
			local inset = Pack.Inset.new({ variant = "br", family = "amber", size = UDim2.fromOffset(if portrait then 320 else 408, 88), scroll = false })
			inset.Root.Name = "Empty"
			inset.Root.LayoutOrder = 10
			inset.Root.Parent = wishKit.rows
			local ic = UI.icon("clock", 36)
			ic.Position = UDim2.fromOffset(5, 11)
			ic.Parent = inset.Body
			wishKit.emptyLabel = UI.label("New goal soon", 15, { Name = "Status", Position = UDim2.fromOffset(50, 0), Size = UDim2.new(1, -50, 0, 58), TextWrapped = true, TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Center, Parent = inset.Body })
		end
	end
	-- 1 Hz text-only parts
	local now = State.now()
	for fam, label in wishKit.tabTimers do
		-- M10 A22: within the retry window the server may try again (and again), so no exact countdown there
		local left = s.wishes[fam].nextRefillAt - now
		local t = if left <= Config.WISH_RETRY_SECONDS then "soon" else UI.mmss(left)
		if label.Text ~= t then
			label.Text = t
		end
	end
	local slot = s.wishes[wishFamily]
	local left = slot.nextRefillAt > 0 and (slot.nextRefillAt - now) or nil
	if left then
		if wishKit.emptyLabel then
			local t = if left <= Config.WISH_RETRY_SECONDS then "New goal soon" else "New goal in " .. UI.mmss(left)
			if wishKit.boardEmpty then
				t ..= ". Meanwhile: hatch, place and grow your City Level!"
			end
			wishKit.emptyLabel.Text = t
		end
	end
end

function Hud.openWishes(fam: string?)
	if not wishKit then
		buildWishBoard()
	end
	local s = State.state
	if fam then
		wishFamily = fam
	elseif s then
		for _, f in UI.FAMILY_ORDER do
			for _, w in s.wishes[f].list do
				if w.satisfied then
					wishFamily = f
				end
			end
		end
	end
	wishKit.key = ""
	refreshWishBoard(s)
	Hud.openModal(wishKit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
end

-- warming an egg ------------------------------------------------------------------------------------------------
-- The separate Eggs shelf dialog is gone: eggs are chosen in the Inventory menu (Eggs tab), which calls this through
-- its host. Nothing here (or anywhere) speeds an egg up. Returns the reply.
-- M12 B36 (owner change 6): no `cradle` = the Inventory's one click: ONE egg of `eggType` goes to the nest the SERVER
-- picks (lowest free index = first from the left; "All nests are busy" when none). Each click is its own request (own
-- nonce, own in-flight key); State's retries re-send that nonce, so a lost reply never loads a second egg.
function Hud.warm(cradle: number?, eggUid: string?, eggType: string?): any
	local s = State.state
	if not s then
		return { ok = false, err = "not_loaded" }
	end
	local I = Inv()
	local eggs = if I then I.sources(s) else (s.shelf or {})
	local reply
	if cradle == nil then
		-- M12 B36 block
		eggType = eggType or (eggs[1] and eggs[1].eggType)
		if not eggType then
			Hud.toast(State.friendly("no_eggs"), 3, "error")
			return { ok = false, err = "no_egg" }
		end
		local nonce = State.newNonce()
		reply = State.request("LoadCradle", { eggType = eggType, nonce = nonce }, "warm#" .. nonce)
		cradle = reply.ok and type(reply.result) == "table" and tonumber(reply.result.cradle) or nil
	else
		local uid = eggUid
		local found = false
		for _, e in eggs do
			if e.eggUid == uid then
				found = true
			end
		end
		if not found then
			uid = eggs[1] and eggs[1].eggUid
		end
		if not uid then
			Hud.toast(State.friendly("no_eggs"), 3, "error")
			return { ok = false, err = "no_egg" }
		end
		reply = State.request("LoadCradle", { cradle = cradle, eggUid = uid }, "warm")
	end
	if reply.ok then
		if I and I.isOpen() then
			Hud.closeModal() -- show the cradle the egg went to
		end
		local slot = cradle and State.state and State.state.cradles.slots[cradle]
		local secs = if slot then slot.readyAt - slot.startedAt else nil
		Hud.toast(if secs then "Warming in nest " .. cradle .. ": " .. UI.hatchWord(secs) else "Egg is warming", 2.5, "info")
	else
		Hud.toastReply(reply, 3)
	end
	return reply
end

-- hatch reveal -----------------------------------------------------------------------------------------------
-- Entry point: Hud.showReveal(result, opts?) (docs/EGG_PASS.md: W2's HatchSequence calls it at its `card` marker;
-- the built-in hatch path and the Studio hook call it too). opts.source: "sequence" | "fallback" | "legacy" |
-- "observer" (another player's hatch: shows nothing) | nil; opts.cradle: cradle index (world point for Fx).
-- Cards QUEUE: one card at a time; each closes with Place / Store (or a scrim tap once the tutorial is done). The next
-- card opens 0.25 s after one closes, and waits while the player is placing a building. A card is never dropped: if a
-- card closes some other way (close key, another dialog) a watchdog moves the queue on; a card that fails to build
-- becomes a toast. The same result table is never shown twice.
-- Card: rarity shape + word (Common circle; Uncommon diamond + accent frame; Rare star, larger tag and name, amber
-- frame, slow shimmer and soft rays), the 3D building in the art area (Preview.luau; 2D tile if the art is missing),
-- name, Place; beside / under it: category chip, "+n coins/min" (coin), small "New!" / "Again" + collection line, the
-- stamp line flying into a mini Blueprint meter, Store. Drawn at its design size on every screen (desktop ~60 % of the
-- old card); the HUD behind it hides while it is open. Reduced motion: no rays, no pop, no shimmer, no flight, no turn
-- (meter set at once); the card fades in over 0.15 s and shows everything.
local revealKit = nil
local revealQueue: { any } = {}
local revealCurrent: any = nil
local revealSeen = setmetatable({}, { __mode = "k" })
local pumpReveal: () -> ()
Hud.lastReveal = nil
Hud.revealsShown = 0
-- Legendary and up reuse the Rare flourish (the contract's Sfx list has no higher-tier sound yet)
local RARITY_SOUND = { Common = "chime_common", Uncommon = "chime_uncommon", Rare = "flourish_rare", Legendary = "flourish_rare", Mythic = "flourish_rare", Celestial = "flourish_rare" }

-- Reveal styling per rarity rank. Every step up adds something that reads WITHOUT colour: a bigger tag shape and badge,
-- a bigger name, more frame rings (thickness / count), corner studs in the tier's own shape (Mythic gems, Celestial
-- sunbursts). Rays and shimmer are motion extras (off under reduced motion); everything else is static.
-- frames = {{thickness, pad}} drawn from inside out; corners = shape drawn on the outer ring's four corners.
local REVEAL_STYLE = {
	[1] = { tag = 28, badge = "sm", name = 0, frames = {} },
	[2] = { tag = 28, badge = "sm", name = 0, frames = { { 4, 6 } } },
	[3] = { tag = 40, badge = "md", name = 2, frames = { { 5, 6 } }, rays = 6, shimmer = 4 },
	[4] = { tag = 44, badge = "md", name = 3, frames = { { 5, 6 }, { 3, 12 } }, rays = 8, shimmer = 3.4 },
	[5] = { tag = 48, badge = "lg", name = 4, frames = { { 6, 6 }, { 3, 12 } }, corners = "gem", rays = 10, shimmer = 3, scrimFade = 0.6 },
	[6] = { tag = 52, badge = "lg", name = 5, frames = { { 6, 6 }, { 3, 12 }, { 2, 17 } }, corners = "sunburst", rays = 12, shimmer = 2.6, scrimFade = 0.6 },
}
-- M11 (B21): `scrimFade` = seconds the card's dark backdrop takes to fade in (absent: the Window kit's own 0.16 s Quad);
-- the two cinematic tiers ease it in so the card does not drop the screen abruptly after the sequence
Hud.REVEAL_STYLE = REVEAL_STYLE

-- Book key + pick cost for a building: classic buildings fill their family's book (Config.BLUEPRINT_COST); themed
-- buildings fill their theme's book, whose pick cost depends on the rarity (read from state when the server sends it,
-- else Tuning.THEME_PICK_COST; docs/THEMES_PASS.md section 4)
-- (Suburban pass: Blueprint.bookOf owns the rule; the original 15 now have themes garden / cottage / marketstreet and
-- still fill their family books Green / Home / Shop.)
local function bookKeyOf(b: any): string
	local key = b and type(b.id) == "string" and Blueprint.bookOf(b.id) or nil
	if key then
		return key
	end
	local theme = b and b.theme
	local canon = Blueprint.canonicalBook(theme)
	if canon then
		return canon
	end
	return (b and b.family) or "Home"
end

local function pickCost(s: any, key: string, rarity: string?, id: string?): number
	-- the server's own price list first: state.books = {{book, kind, stamps, picks = {{id, rarity, cost}}}} (T3)
	for _, bk in (type(s) == "table" and type(s.books) == "table" and s.books) or {} do
		if type(bk) == "table" and bk.book == key and type(bk.picks) == "table" then
			for _, pk in bk.picks do
				if type(pk) == "table" and ((id and pk.id == id) or (not id and rarity and pk.rarity == rarity)) and tonumber(pk.cost) then
					return tonumber(pk.cost) :: number
				end
			end
		end
	end
	if UI.FAMILY[key] then
		return tonumber(s and s.blueprintCost) or Config.BLUEPRINT_COST
	end
	local function from(t: any): number?
		if type(t) ~= "table" then
			return nil
		end
		local v = t[key]
		if type(v) == "table" then
			v = v[rarity or ""]
		elseif v == nil then
			v = t[rarity or ""]
		end
		return tonumber(v)
	end
	return from(s and s.pickCosts) or from(s and s.blueprintCosts) or from(s and s.themePickCost)
		or from(s and type(s.blueprint) == "table" and s.blueprint.costs) or from(Tuning.THEME_PICK_COST) or Config.BLUEPRINT_COST
end
Hud.pickCost = pickCost

-- stamps meter text: "n/cost", or "Pick ready" once the stamps cover a pick (never "134/25"; the bar is clamped too)
local function stampText(n: number, cost: number): string
	if n >= cost then
		return "Pick ready"
	end
	return math.max(0, n) .. "/" .. cost
end
Hud.stampText = stampText

local function stampFlight(kit: any, from: GuiObject, bar: any, label: TextLabel, after: number, amount: number, cost: number?)
	cost = cost or Config.BLUEPRINT_COST
	local function finish()
		if bar.Root.Parent then
			bar:Set(math.clamp(after / cost, 0, 1), not UI.Motion.reduced)
			label.Text = stampText(after, cost)
		end
	end
	if UI.Motion.reduced then
		finish()
		return
	end
	local token = UI.new("Frame", { Name = "StampToken", BackgroundColor3 = UI.familyColor("violet"), Size = UDim2.fromOffset(40, 40), AnchorPoint = Vector2.new(0.5, 0.5), ZIndex = 40, Parent = kit.Inner })
	UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = token })
	UI.new("UIStroke", { Thickness = 3, Color = UI.LINE, Parent = token })
	UI.label("+" .. amount, 18, { Size = UDim2.fromScale(1, 1), ZIndex = 41, Parent = token })
	local base = kit.Inner.AbsolutePosition
	-- drawn px per design px of the card body (phone scale x the card's compact scale)
	local sc = math.max(0.01, if kit.Inner.Size.X.Offset > 0 and kit.Inner.AbsoluteSize.X > 0 then kit.Inner.AbsoluteSize.X / kit.Inner.Size.X.Offset else UI.scale())
	local a = (from.AbsolutePosition + from.AbsoluteSize / 2 - base) / sc
	local b = (bar.Root.AbsolutePosition + Vector2.new(bar.Root.AbsoluteSize.X * math.clamp(after / cost, 0.1, 1), bar.Root.AbsoluteSize.Y / 2) - base) / sc
	token.Position = UDim2.fromOffset(a.X, a.Y)
	local tw = TweenService:Create(token, TweenInfo.new(0.6, Enum.EasingStyle.Quad, Enum.EasingDirection.InOut), { Position = UDim2.fromOffset(b.X, b.Y), Size = UDim2.fromOffset(26, 26) })
	tw.Completed:Connect(function()
		token:Destroy()
		finish()
	end)
	tw:Play()
end

local function noInput(obj: GuiObject)
	obj.Active = false
	pcall(function()
		(obj :: any).Interactable = false
	end)
end

-- Fx focal point for a cradle's ring: the egg's shell seam (EggAnchor + 1.9 studs, as docs/FX_SFX.md asks), or nil
local function cradleFocus(index: number?): CFrame?
	local rec = index and World.cradleRecord(index)
	local m = rec and rec.model
	if not m then
		return nil
	end
	local a = m:FindFirstChild("EggAnchor", true)
	local p = if a and a:IsA("BasePart") then a else (if m:IsA("Model") then m.PrimaryPart else nil) or m:FindFirstChildWhichIsA("BasePart", true)
	return if p then CFrame.new(p.Position + Vector3.new(0, 1.9, 0)) else nil
end

-- accent frame around the card: a dark line outside a coloured line (never the only rarity cue: the tag has
-- shape + word)
local function rarityFrame(kit: any, pos: UDim2, cs: Vector2, color: string, thick: number, pad: number?)
	pad = pad or 6
	local outer = UI.new("Frame", { Name = "RarityFrame", BackgroundTransparency = 1, Position = pos - UDim2.fromOffset(pad, pad), Size = UDim2.fromOffset(cs.X + 2 * pad, cs.Y + 2 * pad), ZIndex = 0, Parent = kit.Inner })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 22), Parent = outer })
	UI.new("UIStroke", { Thickness = thick + 3, Color = UI.LINE, Parent = outer })
	local inner = UI.new("Frame", { Name = "Accent", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 0, Parent = outer })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 22), Parent = inner })
	UI.new("UIStroke", { Thickness = thick, Color = UI.familyColor(color), Parent = inner })
	noInput(outer)
	noInput(inner)
end

-- Rare: a soft light band sweeps across the card art every 4 s (1.8 s sweep). It stops above the Place button and
-- never takes input. Off under reduced motion (also when Less motion is switched on while the card is open).
local function rareShimmer(kit: any, pos: UDim2, cs: Vector2, buttonH: number, period: number?)
	local h = cs.Y - buttonH - 24
	local clip = UI.new("Frame", { Name = "Shimmer", BackgroundTransparency = 1, ClipsDescendants = true, Position = pos, Size = UDim2.fromOffset(cs.X, h), ZIndex = 25, Parent = kit.Inner })
	local band = UI.new("Frame", { Name = "Band", BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, Position = UDim2.fromOffset(-80, 0), Size = UDim2.fromOffset(80, h), ZIndex = 25, Parent = clip })
	UI.new("UIGradient", { Rotation = 20, Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.5, 0.7), NumberSequenceKeypoint.new(1, 1) }), Parent = band })
	noInput(clip)
	noInput(band)
	-- one sweep 1.8 s, then a pause: every `period` s (Rare 4 s, higher tiers a little more often)
	local tw = TweenService:Create(band, TweenInfo.new(1.8, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, false, math.max(0.6, (period or 4) - 1.8)), { Position = UDim2.fromOffset(cs.X, 0) })
	tw:Play()
	local conn
	conn = UI.Motion.changed:Connect(function(reduced)
		if reduced then
			tw:Cancel()
			clip.Visible = false
		end
	end)
	clip.Destroying:Connect(function()
		tw:Cancel()
		conn:Disconnect()
	end)
end

local function updateMoreBadge()
	local e = revealCurrent
	local b = e and e.moreBadge
	if b and b.Root.Parent then
		local n = #revealQueue
		b.Root.Visible = n > 0
		b.Label.Text = "+" .. n .. " more"
	end
end

local function finishReveal(entry: any, why: string)
	if entry.finished then
		return
	end
	entry.finished = true
	Hud.lastRevealClose = why
	if revealCurrent == entry then
		revealCurrent = nil
	end
	task.delay(0.25, pumpReveal)
end

-- "Classic Suburban 3/12": the theme collection after this hatch. Worker 4's state.collection first (guarded shapes:
-- {[theme] = {have|owned|n, total|of|count}} or a list of {theme, have, total}), else Buildings.byTheme + state.owned
local function collectionLine(s: any, b: any, result: any): string?
	result = if type(result) == "table" then result else {}
	local theme = (type(result.theme) == "string" and result.theme) or (b and b.theme)
	if type(theme) ~= "string" then
		return nil
	end
	local have, total
	-- 1. the hatch result itself (Rules.hatchResult: collection = {theme, name, have, total} after this hatch)
	local rc = result.collection
	if type(rc) == "table" and tonumber(rc.have) and tonumber(rc.total) and tonumber(rc.total) > 0 then
		local nm = (type(rc.name) == "string" and rc.name ~= "" and rc.name) or (type(result.themeName) == "string" and result.themeName)
			or Buildings.themeName(theme)
		return nm .. " " .. math.min(tonumber(rc.have), tonumber(rc.total)) .. "/" .. tonumber(rc.total)
	end
	-- 2. publicState.collection[theme] = {theme, name, have, total, tiers}
	local col = type(s) == "table" and s.collection or nil
	if type(col) == "table" then
		local e = col[theme]
		if e == nil then
			for _, row in col do
				if type(row) == "table" and row.theme == theme then
					e = row
					break
				end
			end
		end
		if type(e) == "table" then
			have = tonumber(e.have or e.owned or e.n or e[1])
			total = tonumber(e.total or e.of or e.count or e[2])
		end
	end
	if not (have and total) then
		local ids = type(Buildings.byTheme) == "table" and Buildings.byTheme[theme]
		if type(ids) ~= "table" or #ids == 0 then
			return nil
		end
		local owned = type(s) == "table" and type(s.owned) == "table" and s.owned or {}
		have, total = 0, #ids
		for _, bid in ids do
			if owned[bid] or (b and bid == b.id and result.wasOwned == false) then
				have += 1
			end
		end
	end
	local name = if type(Buildings.themeName) == "function" then Buildings.themeName(theme) else UI.themeWord(theme)
	return name .. " " .. math.min(have, total) .. "/" .. total
end
Hud.collectionLine = collectionLine

local function buildReveal(entry: any)
	local result, opts = entry.result, entry.opts
	local id = result.buildingId
	local b = Buildings.byId[id]
	-- relayout: the phone turned while the card is open; the same card is rebuilt for the new shape (no sound, no
	-- ring, no stamp flight, no open animation); the old kit is closed by Window.open and destroyed a moment later
	local relayout = entry.relayout == true
	entry.relayout = nil
	if revealKit then
		local old = revealKit
		if relayout then
			task.delay(0.4, function()
				old.Root:Destroy()
			end)
		else
			if Hud.isOpen(old) then
				Window.close()
			end
			old.Root:Destroy()
		end
	end
	local portrait = UI.isPortrait()
	entry.portrait = portrait
	local stamps = result.stampsAdded or 0
	local colText = collectionLine(State.state, b, result)
	local w, h = if portrait then 250 else 362, if portrait then 644 else 326
	-- drawn at its design size on every screen (the phone scale would grow it to 1.6x on a desktop, ~580 x 520 px): a
	-- "Body" frame inside the modal holder carries the inverse scale and takes the place of kit.Inner for the card
	local k0 = math.max(1, UI.scale())
	local kit = modalKit("Reveal", w / k0, h / k0)
	local body = UI.new("Frame", { Name = "Body", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(w, h), Parent = kit.Inner })
	local compact = UI.new("UIScale", { Name = "Compact", Scale = 1 / k0, Parent = body })
	local phoneScale = kit.Inner:FindFirstChildOfClass("UIScale")
	if phoneScale then
		phoneScale:GetPropertyChangedSignal("Scale"):Connect(function()
			compact.Scale = 1 / math.max(1, phoneScale.Scale)
		end)
	end
	kit.Inner = body
	-- landscape: lift a little (toast strip below) but keep the rarity tag inside a notched phone's safe top
	kit.setOffset(if portrait then 0 else math.max(modalOffset(h), -16))
	revealKit = kit
	entry.kit = kit
	local reduced = UI.Motion.reduced
	local rarity = if UI.RARITY[b.rarity] then b.rarity else "Common"
	local rank = UI.rarityRank(rarity)
	local style = REVEAL_STYLE[rank] or REVEAL_STYLE[1]
	local rcolor = (UI.RARITY[rarity] or UI.RARITY.Common).color
	local rare = rank >= 3
	local fam = UI.FAMILY[b.family] or UI.FAMILY.Home
	local s = State.state
	local tutorialDone = s ~= nil and s.tutorial.done == true
	local placeNow = UI.debounce(function()
		finishReveal(entry, "place")
		Hud.closeModal()
		Placement.begin({ kind = "building", id = id })
	end, 0.5)
	local cardVariant = if portrait then "lg" else "md"
	local cs = Pack.Card.size(cardVariant)
	-- Mythic / Celestial rings reach 17 px out: portrait drops the card 6 px so they clear the family chip above it
	local cardTop = if portrait then (if rank >= 5 then 69 else 63) else 20
	local cardPos = UDim2.fromOffset(0, cardTop)
	if rare and not reduced and style.rays then
		-- soft rays behind the card in the tier's colour: more bars per tier, one slow turn
		local rays = UI.new("Frame", { Name = "Rays", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = cardPos + UDim2.fromOffset(cs.X / 2, cs.Y / 2), Size = UDim2.fromOffset(10, 10), ZIndex = 0, Parent = kit.Inner })
		local n = style.rays
		for i = 0, n - 1 do
			UI.new("Frame", { BackgroundColor3 = UI.familyColor(rcolor), BackgroundTransparency = 0.55, BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(420, 26), Rotation = i * 180 / n, ZIndex = 0, Parent = rays })
		end
		TweenService:Create(rays, TweenInfo.new(8, Enum.EasingStyle.Linear), { Rotation = 360 }):Play()
	end
	-- frame rings (static): Uncommon 1, Rare 1 thicker, Legendary 2, Mythic 2 + gem corners, Celestial 3 + sunburst corners
	for _, fr in style.frames do
		rarityFrame(kit, cardPos, cs, rcolor, fr[1], fr[2])
	end
	if style.corners then
		local pad = style.frames[#style.frames][2]
		for _, c in { { -pad, -pad }, { cs.X + pad, -pad }, { -pad, cs.Y + pad }, { cs.X + pad, cs.Y + pad } } do
			local stud = UI.shape(style.corners, 22, UI.familyColor(rcolor))
			stud.Name = "CornerStud"
			stud.AnchorPoint = Vector2.new(0.5, 0.5)
			stud.Position = cardPos + UDim2.fromOffset(c[1], c[2])
			UI.raiseZ(stud, 26)
			stud.Parent = kit.Inner
			noInput(stud)
		end
	end
	-- no icon in the art area (a 3D preview goes there) and no icon on Place: one word, nothing to fail
	local card = Pack.Card.new({ variant = cardVariant, name = b.name, family = fam.color, price = "Place", activated = placeNow, parent = kit.Inner })
	card.Root.Position = cardPos
	-- the real building, turning slowly (Preview.luau: ViewportFrame; theme tile when the art is missing)
	local PreviewMod = optionalModule("Preview")
	local thumb = card.Thumb
	local pv = nil
	if PreviewMod and thumb then
		local ok, f = pcall(PreviewMod.building, id, Vector2.new(thumb.Size.X.Offset - 8, thumb.Size.Y.Offset - 8), { zIndex = 5, turn = not reduced })
		if ok and f then
			pv = f
			pv.Position = UDim2.fromOffset(4, 4)
			pv.Parent = thumb
		else
			warn("[HAC] reveal preview: " .. tostring(f))
		end
	end
	if card.NameLabel then
		-- long names ("Sunstone Observatory") must fit: higher tiers start larger, then shrink to one line (min 15 px)
		local nl = card.NameLabel
		nl.TextTruncate = Enum.TextTruncate.None
		nl.TextSize += style.name
		fitOneLine(nl, if nl.Size.X.Offset > 0 then nl.Size.X.Offset else cs.X - 32, 15)
	end
	card.Button.Root.MouseButton1Click:Connect(placeNow)
	card.Button.Root.Name = "PlaceBtn"
	UI.tagTarget(card.Button.Root, "reveal_place")
	if rare and not reduced and style.shimmer then
		rareShimmer(kit, cardPos, cs, if cardVariant == "lg" then 72 else 55, style.shimmer)
	end
	-- rarity tag (shape + word) overhangs the card's top-left; it grows with the tier
	local tag = UI.rarityTag(rarity, style.tag, style.badge)
	-- integration pass: the card shows the badge word only (the lone shape read as a stray grey circle); badge moves
	-- into the shape's slot
	for _, c in tag:GetChildren() do
		if string.sub(c.Name, 1, 6) == "Shape_" then
			c:Destroy()
		elseif c:IsA("GuiObject") then
			c.Position = UDim2.new(0, 0, 0.5, 0)
		end
	end
	-- U1 (Q5a N1): the badge word's side padding (11 + 11) left less room than the word ("Common" 44 px in 36): TextFits
	-- false. The word is centred and the padding even, so 6 + 6 draws the word in the same place, now inside its label.
	for _, p in tag:GetDescendants() do
		if p:IsA("UIPadding") and p.Parent and p.Parent:IsA("TextLabel") then
			p.PaddingLeft, p.PaddingRight = UDim.new(0, 6), UDim.new(0, 6)
		end
	end
	-- U1 (Q5a N1): on a design-size landscape phone (844 x 390, no up-scale) the overhanging tag crossed the HUD's top
	-- inset line; there it overhangs 8 px less and the card sits 12 px lower (lift -4 instead of -16)
	local tightTop = not portrait and k0 <= 1
	if tightTop then
		kit.setOffset(math.max(modalOffset(h), -4))
	end
	tag.Position = if portrait then UDim2.fromOffset(-8, cardTop - (if style.tag <= 28 then 14 else 10)) else UDim2.fromOffset(-8, if tightTop then 8 else 0)
	tag.ZIndex = 30
	tag.Parent = kit.Inner
	-- more cards waiting: "+2 more" beside the card's top-right corner
	local more = Pack.Badge.new({ text = "+0 more", variant = "sm", family = "slate", static = true, shine = false })
	Pack.Badge.attachTo(more, card.Root, "tr")
	more.Root.Name = "MoreBadge"
	more.Root.ZIndex = 30
	entry.moreBadge = more
	-- right column (landscape) / rows above and under the card (portrait); Mythic+ rings need 6 px more room on the right
	-- Landscape (design px = drawn px): card 200 x 305 at y 20; column x 216, 146 wide: category chip y 20 (51 tall),
	-- income line y 79 (26), "New!" badge y 115, collection line, stamp line + meter, Store at y 270 (bottom = Place).
	-- Portrait: category chip + income line on top (y 0), card 250 x 384 at y 63, then "New!" + collection on one row,
	-- the stamp line + meter, Store centred.
	local wide = rank >= 5 and not portrait
	local colX = if portrait then 0 else cs.X + (if wide then 22 else 16)
	local colW = if portrait then w else (if wide then 140 else 146)
	local y = if portrait then 0 else 20
	-- ONE category chip ("Home" / "Green" / "Shop", word only)
	local famChip = UI.chip({ text = fam.word, family = fam.color, parent = kit.Inner, name = "FamilyChip", position = UDim2.fromOffset(colX, y) })
	local chipW = if famChip.Root.Size.X.Offset > 0 then famChip.Root.Size.X.Offset else UI.pieceWidth(fam.word, false, "sm", "chip")
	-- ONE income line: coin + "+10 coins/min" (M13 B40: Economy.baseRate = rarity rate x theme factor, D4)
	local perMin = require(Shared:WaitForChild("Economy") :: any).baseRate(b, Tuning)
	if perMin then
		local incX = if portrait then chipW + 10 else colX
		local incW = if portrait then w - incX else colW
		local inc = UI.new("Frame", { Name = "Income", BackgroundTransparency = 1, Position = UDim2.fromOffset(incX, if portrait then 12 else y + 59), Size = UDim2.fromOffset(incW, 26), Parent = kit.Inner })
		UI.coin(24, { Position = UDim2.fromOffset(0, 1), Parent = inc })
		local il = UI.label("+" .. UI.shortNumber(perMin) .. " coins/min", 17, { Name = "Line", Position = UDim2.fromOffset(28, 0), Size = UDim2.new(1, -28, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = inc })
		fitOneLine(il, incW - 28, 12)
	end
	y = if portrait then cardTop + cs.Y + 12 else y + 95
	-- compact "New!" / "Again" + collection progress in small text
	local isNew = result.wasOwned == false
	local newBadge = Pack.Badge.new({ text = if isNew then "New!" else "Again", variant = "sm", family = if isNew then "green" else "slate", static = true, shine = false, parent = kit.Inner })
	newBadge.Root.Name = if isNew then "NewBadge" else "AgainBadge"
	newBadge.Root.Position = UDim2.fromOffset(colX, y)
	local bw = if newBadge.Root.Size.X.Offset > 0 then newBadge.Root.Size.X.Offset else 56
	local bh = if newBadge.Root.Size.Y.Offset > 0 then newBadge.Root.Size.Y.Offset else 28
	Hud.lastReveal = { perMin = perMin }
	if colText then
		-- theme collection progress (shape-free words + numbers): "Classic Suburban 3/12"; portrait: beside the badge
		local cx = if portrait then bw + 8 else colX
		local cw = if portrait then w - cx else colW
		local cl = UI.label(colText, 14, { Name = "Collection", Position = UDim2.fromOffset(cx, if portrait then y + math.floor((bh - 20) / 2) else y + bh + 6), Size = UDim2.fromOffset(cw, 20), TextXAlignment = Enum.TextXAlignment.Left, Parent = kit.Inner })
		fitOneLine(cl, cw, 12) -- comfort M2: floor 12 px (was 10); too long: the theme's last word ("Suburban 3/12")
		if cl.TextWrapped then
			cl.Text = string.match(colText, "(%S+ %d+/%d+)$") or colText
			cl.TextSize = 14
			fitOneLine(cl, cw, 12)
		end
		Hud.lastReveal.collection = colText
	end
	y += if portrait then math.max(bh, 22) + 8 else bh + 6 + 26
	if stamps > 0 then
		-- stamp line (small text) + mini Blueprint meter for this building's book (family, or theme for themed
		-- buildings); the hatch result's book ({book, stamps, pick}, Rules.hatchResult) first: the stamps at hatch time
		local rbook = if type(result.book) == "table" then result.book else nil
		local key = (rbook and type(rbook.book) == "string" and rbook.book) or bookKeyOf(b)
		local cost = math.max(1, pickCost(s, key, rarity, id))
		local bookWord = UI.themeWord(Blueprint.themeOfBook(key) or key)
		local after = (rbook and rbook.book == key and tonumber(rbook.stamps)) or (s and s.stamps and tonumber(s.stamps[key])) or stamps
		local before = if relayout then after else math.max(0, after - stamps) -- rebuilt after a turn: already landed
		local meter = UI.new("Frame", { Name = "Meter", BackgroundTransparency = 1, Position = UDim2.fromOffset(colX, y), Size = UDim2.fromOffset(colW, 54), Parent = kit.Inner })
		local st = UI.label("+" .. stamps .. (if stamps == 1 then " stamp: " else " stamps: ") .. bookWord .. " Book", 13, { Name = "StampLine", Size = UDim2.new(1, 0, 0, 20), TextXAlignment = Enum.TextXAlignment.Left, Parent = meter })
		fitOneLine(st, colW, 12) -- comfort M2: floor 12 px (was 10); too long: drop " Book", then the book's name
		for _, shorter in { "+" .. stamps .. (if stamps == 1 then " stamp: " else " stamps: ") .. bookWord, "+" .. stamps .. (if stamps == 1 then " stamp" else " stamps") } do
			if not st.TextWrapped then
				break
			end
			st.Text = shorter
			st.TextSize = 13
			fitOneLine(st, colW, 12)
		end
		local bar = Pack.Bar.new({ family = "violet", value = math.clamp(before / cost, 0, 1), width = if portrait then 180 else colW - 50, parent = meter })
		bar.Root.Position = UDim2.fromOffset(0, 22)
		softTrack(bar)
		local count = UI.label(stampText(before, cost), 14, { Name = "Count", Position = UDim2.fromOffset(if portrait then 184 else colW - 48, 22), Size = UDim2.fromOffset(50, 32), TextXAlignment = Enum.TextXAlignment.Left, TextWrapped = true, Parent = meter })
		if not relayout then
			task.delay(if reduced then 0 else 0.35, function()
				if kit.Root.Parent then
					stampFlight(kit, st, bar, count, after, stamps, cost)
				end
			end)
		end
		Hud.lastReveal.meterCount = count
		y += 58
	end
	if result["repeat"] then
		-- landscape: under the meter, above Store (y 236..256); portrait: its own row before Store
		UI.label("Already hatched", 14, { Name = "Repeat", Position = UDim2.fromOffset(colX, if portrait then y else 236), Size = UDim2.fromOffset(150, 20), TextXAlignment = Enum.TextXAlignment.Left, Parent = kit.Inner })
		y += if portrait then 24 else 0
	end
	if tutorialDone then
		-- secondary action: slate, beside Place (landscape, same row) / centred under the meter (portrait), 130 wide
		local storeW = if portrait then 130 else colW
		local store = Pack.Button.new({ text = "Store", variant = "sm", family = "slate", width = storeW, parent = kit.Inner, onClick = UI.debounce(function()
			finishReveal(entry, "store")
			Hud.closeModal()
			-- where did it go? the Inventory button says so for a moment (pointer + coach line)
			Hud.hint("It's in your Inventory", "inventory", 4)
		end) })
		store.Root.Name = "StoreBtn"
		store.Root.Position = if portrait then UDim2.fromOffset(math.floor((w - storeW) / 2), y) else UDim2.fromOffset(colX, 20 + cs.Y - 55)
	end
	if reduced and not relayout then
		-- short fade instead of the pop: a dark veil over the card clears in 0.15 s (taps go through at once)
		local veil = UI.new("Frame", { Name = "FadeVeil", BackgroundColor3 = UI.LINE, BorderSizePixel = 0, Position = UDim2.fromOffset(-24, -24), Size = UDim2.fromOffset(w + 48, h + 48), ZIndex = 80, Parent = kit.Inner })
		noInput(veil)
		TweenService:Create(veil, TweenInfo.new(0.15, Enum.EasingStyle.Linear), { BackgroundTransparency = 1 }):Play()
		task.delay(0.2, function()
			veil:Destroy()
		end)
	end
	local lr = Hud.lastReveal
	lr.id, lr.rarity, lr.family, lr.kit, lr.card, lr.isNew, lr.stamps = id, rarity, b.family, kit, card, isNew, stamps
	lr.source, lr.rank, lr.frames, lr.tag = opts.source, rank, #style.frames, style.tag
	-- previewOk: the 3D building shows (false = 2D tile or no Preview module); follows the mesh check
	lr.previewOk = pv ~= nil and pv:GetAttribute("PreviewOk") == true
	if pv then
		pv:GetAttributeChangedSignal("PreviewOk"):Connect(function()
			lr.previewOk = pv:GetAttribute("PreviewOk") == true
		end)
	end
	-- the HUD behind the card hides while it is open (the scrim alone let the level / wallet cards, shortcut buttons and
	-- the rarity tag over them show through) and comes back exactly as it was when this card closes or goes away (Place,
	-- Store, scrim tap, watchdog); a relayout's new kit takes the hold over, so the old kit closing does not restore it
	local hold = Hud.revealHudHold
	if not hold then
		hold = { was = hud.Root.Visible }
		Hud.revealHudHold = hold
	end
	hold.kit = kit
	local function releaseHud()
		if Hud.revealHudHold == hold and hold.kit == kit then
			Hud.revealHudHold = nil
			hud.Root.Visible = hold.was
		end
	end
	kit.Root.Destroying:Connect(releaseHud)
	-- the card closed some other way (scrim, close key, another dialog): move the queue on
	-- (only the CURRENT kit of this entry: a kit replaced by a relayout closing does not end the card)
	kit.Root:GetPropertyChangedSignal("Visible"):Connect(function()
		if not kit.Root.Visible then
			releaseHud()
		end
		if entry.opened and not kit.Root.Visible and entry.kit == kit then
			finishReveal(entry, "closed")
		end
	end)
	Hud.openModal(kit, { scrim = true, closeOnScrim = tutorialDone, animate = not reduced and not relayout })
	if style.scrimFade and not reduced and not relayout and modal.Root:FindFirstChild("Scrim") then
		-- M11 (B21): replaces the kit's 0.16 s scrim tween (a newer tween on the same property cancels it); 0.45 = the
		-- Window kit's SCRIM opacity
		local sc = modal.Root.Scrim
		sc.BackgroundTransparency = 1
		TweenService:Create(sc, TweenInfo.new(style.scrimFade, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), { BackgroundTransparency = 0.45 }):Play()
	end
	if hold.kit == kit then
		hud.Root.Visible = false
	end
	if not relayout then
		-- M10 (A31, R-H12): scrim taps in the card's first 0.8 s are ignored (mashing Hatch skips to the card and the next
		-- tap must not close it unseen): a clear button between the scrim (Z 0) and the card (Z 2) takes them; the card's
		-- own buttons work at once; gone after 0.8 s or as soon as the card closes
		local grace = UI.new("TextButton", { Name = "RevealGrace", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 1, Parent = kit.Root.Parent })
		task.delay(0.8, function()
			grace:Destroy()
		end)
		kit.Root:GetPropertyChangedSignal("Visible"):Connect(function()
			grace:Destroy()
		end)
	end
	entry.opened, entry.openedAt = true, os.clock()
	updateMoreBadge()
	if relayout then
		Hud.revealRelayouts = (Hud.revealRelayouts or 0) + 1
		return
	end
	Hud.revealsShown += 1
	-- M10 (A06, R-H5): the hatch sequence plays the rarity sound itself, exactly once (also on skip / interruption);
	-- the card repeats it only for the other paths (fallback, legacy, Studio hook)
	if opts.source ~= "sequence" then
		sfx(RARITY_SOUND[rarity] or "chime_common", { rarity = rarity, family = b.family })
	end
	if opts.source ~= "sequence" and rank >= 2 then
		-- the sequencer rings the world itself; the other paths ring the cradle here
		fx("rarity_ring", opts.at or cradleFocus(opts.cradle), { rarity = rarity, family = b.family })
	end
end

pumpReveal = function()
	if revealCurrent or #revealQueue == 0 or Placement.active ~= nil then
		return
	end
	local entry = table.remove(revealQueue, 1)
	revealCurrent = entry
	if entry.opts and type(entry.opts.onOpen) == "function" then
		pcall(entry.opts.onOpen) -- e.g. the hatch hold: the tray may show this building from now on
	end
	local ok, err = pcall(buildReveal, entry)
	if not ok then
		-- never lose it: the building is already in storage, say so
		warn("[HAC] reveal card failed: " .. tostring(err))
		entry.finished = true
		revealCurrent = nil
		local id = entry.result.buildingId
		local b = Buildings.byId[id]
		Hud.toast("New " .. (SHORT[id] or (b and b.name) or "building") .. "! In storage", 3, "reward")
		task.defer(pumpReveal)
	end
end

-- 1 Hz safety net: a card that is no longer open (closed by something we did not hear) frees the queue
local function revealWatchdog()
	local e = revealCurrent
	if e and e.opened and not e.finished and not Hud.isOpen(e.kit) and os.clock() - e.openedAt > 1 then
		finishReveal(e, "watchdog")
	elseif not e and #revealQueue > 0 then
		pumpReveal()
	end
end

function Hud.showReveal(result: any, opts: any?)
	opts = opts or {}
	if opts.source == "observer" or type(result) ~= "table" then
		return
	end
	if not Buildings.byId[result.buildingId] or revealSeen[result] then
		return
	end
	revealSeen[result] = true
	table.insert(revealQueue, { result = result, opts = opts, queuedAt = os.clock() })
	updateMoreBadge()
	pumpReveal()
end

function Hud.revealQueued(): number
	return #revealQueue + (if revealCurrent then 1 else 0)
end

-- hatch / warm wiring ------------------------------------------------------------------------------------
-- With W2's HatchSequence (optional module): HatchSequence.play(ctx) starts at the tap while the Hatch request is out;
-- ctx.resultPromise resolves with the reply, and the sequence calls ctx.onCard(result) at its `card` marker, which
-- opens the card. If no card came SEQUENCE_CARD_TIMEOUT s after a good reply (sequence error, skip without a card),
-- the HUD opens it itself: the building is already in storage and the card is never lost. A refused request cancels
-- the sequence (handle:cancel()) and toasts. Without the module (or if play errors): the built-in World motion.
local SEQUENCE_CARD_TIMEOUT = 7 -- M11 (B20): Celestial's card is at 6.00 s, Mythic's at 5.40 (was 5)

-- tiny promise behind ctx.resultPromise: p:await() -> (ok, result | err) yields until the reply; p:onDone(fn(ok, v));
-- fields p.done, p.ok, p.value. HatchSequence receives `function() return p:await() end`.
local function newResultPromise(): any
	local p = { done = false, ok = false, value = nil }
	local waiting, callbacks = {}, {}
	function p.resolve(_self, ok: boolean, value: any)
		if p.done then
			return
		end
		p.done, p.ok, p.value = true, ok, value
		for _, th in waiting do
			task.spawn(th, ok, value)
		end
		for _, fn in callbacks do
			task.spawn(fn, ok, value)
		end
		table.clear(waiting)
		table.clear(callbacks)
	end
	function p.await(_self): (boolean, any)
		if p.done then
			return p.ok, p.value
		end
		table.insert(waiting, coroutine.running())
		return coroutine.yield()
	end
	function p.onDone(_self, fn: (boolean, any) -> ())
		if p.done then
			task.spawn(fn, p.ok, p.value)
		else
			table.insert(callbacks, fn)
		end
	end
	return p
end

-- Hatch request with one resend on a lost reply: if the server committed but the reply never arrived ("network"),
-- the same eggUid is sent again once; the server answers `repeat = true` with the logged result (nothing is granted
-- twice), so the card still shows. Server refusals (no_egg, not_ready, ...) are never resent.
local function setHold(index: number, resultId: string?, clear: boolean?)
	if clear then
		hatchHolds[index] = nil
	else
		-- a tap (no result yet) starts a fresh hold; the reply fills in the building of the current one
		local h = if resultId == nil then { at = os.clock() } else (hatchHolds[index] or { at = os.clock() })
		h.resultId = resultId
		hatchHolds[index] = h
		local stamp = h.at
		local function safety() -- safety net: a hold never outlives its hatch (a live sequence keeps it)
			local cur = hatchHolds[index]
			if not (cur and cur.at == stamp) then
				return
			end
			if cur.handle and cur.handle:isActive() then
				task.delay(5, safety)
				return
			end
			hatchHolds[index] = nil
			if State.state then
				refreshInventory(State.state)
			end
		end
		if not h.timed then
			h.timed = true
			task.delay(30, safety)
		end
	end
	-- world prompts stay hidden while a hatch plays (until its card opens; then the dialog keeps them hidden)
	Prompts.setSuppressed("hatch", next(hatchHolds) ~= nil)
	if State.state then
		refreshInventory(State.state)
		if Hud.refreshCoach then
			Hud.refreshCoach()
		end
	end
end

local RESEND_ON = { network = true, error = true }
local function hatchRequest(index: number, eggUid: string): any
	local reply = State.request("Hatch", { cradle = index, eggUid = eggUid }, "hatch" .. index)
	if not reply.ok and RESEND_ON[reply.err or ""] and eggUid and eggUid ~= "" then
		task.wait(0.3)
		local again = State.request("Hatch", { cradle = index, eggUid = eggUid }, "hatch" .. index)
		Hud.lastHatchResend = { first = reply.err, second = again.ok and "ok" or again.err, ["repeat"] = again.ok and again.result and again.result["repeat"] }
		if again.ok and again.result then
			-- the server says "repeat" because OUR first send committed (its reply was lost): for this tap it is the
			-- player's fresh hatch, so the card must not say "Already hatched". Display-only; nothing is granted here.
			if again.result["repeat"] then
				again.result = table.clone(again.result)
				again.result["repeat"] = false
				again.result.resent = true
			end
			return again
		end
	end
	return reply
end

local function hatchWithSequence(Seq: any, index: number, eggUid: string, rec: any): boolean
	local s = State.state
	local slot = s and s.cradles.slots[index]
	local eggType = slot and slot.eggType
	local promise = newResultPromise()
	local shown = false
	local tTap = os.clock()
	local function showOnce(result: any, source: string)
		if shown or type(result) ~= "table" then
			return
		end
		shown = true
		if Hud.lastHatchPeak and Hud.lastHatchPeak.sequence then
			Hud.lastHatchPeak.at = os.clock() - tTap -- tap -> card (QA: card time per variant)
			Hud.lastHatchPeak.source = source
		end
		World.hatching[index] = nil
		-- the hold ends when THIS card opens (cards queue when several cradles hatch together); if the card cannot be
		-- queued at all (unknown building), end it now
		local holdAt = hatchHolds[index] and hatchHolds[index].at
		local function release()
			if hatchHolds[index] and hatchHolds[index].at == holdAt then
				setHold(index, nil, true)
			end
		end
		Hud.showReveal(result, { source = source, cradle = index, onOpen = release })
		if not Buildings.byId[result.buildingId] then
			release()
		end
	end
	local ctx = {
		cradle = rec.model,
		eggModel = rec.egg,
		eggType = eggType,
		family = if eggType then eggFamily(eggType) else nil,
		result = nil,
		-- HatchSequence's form: a function that yields until the reply, returning (true, result) or (false, err)
		resultPromise = function()
			return promise:await()
		end,
		reducedMotion = UI.Motion.reduced,
		onCard = function(result: any, info: any)
			local panelLog = (Hud :: any).panelLog -- B07 playtest log (Studio only): own hatch card, tier and skip
			if panelLog and #panelLog < 5000 and type(info) == "table" then
				table.insert(panelLog, { wall = workspace:GetServerTimeNow(), panel = "hatch", variant = info.variant,
					skipped = info.skipped == true, reduced = UI.Motion.reduced == true })
			end
			showOnce(result or (promise.ok and promise.value), "sequence")
		end,
	}
	local ok, handle = pcall(Seq.play, ctx)
	if not ok or handle == nil then
		-- play threw, or ignored the request (no egg model in the world, cradle busy): use the built-in motion
		if not ok then
			warn("[HAC] HatchSequence.play failed: " .. tostring(handle))
		end
		return false
	end
	if hatchHolds[index] then
		hatchHolds[index].handle = handle
	end
	local t0 = os.clock()
	local reply = hatchRequest(index, eggUid)
	Hud.lastHatchPeak = { planned = 0, reply = os.clock() - t0, sequence = true }
	if reply.ok and reply.result then
		ctx.result = reply.result
		if not shown then
			setHold(index, reply.result.buildingId)
		end
		promise:resolve(true, reply.result)
		task.delay(SEQUENCE_CARD_TIMEOUT, function()
			-- Studio capture aid: a sequence frozen on purpose (HatchSequence.debug.freezeAt) keeps its own card
			while not shown and Seq.debug and Seq.debug.freezeAt and handle:isActive() do
				task.wait(0.5)
			end
			showOnce(reply.result, "fallback")
		end)
	else
		promise:resolve(false, reply.err)
		setHold(index, nil, true)
		shown = true
		if type(handle) == "table" and type(handle.cancel) == "function" then
			pcall(handle.cancel, handle)
		end
		World.cancelHatch(index)
		World.hatching[index] = nil
		Hud.toastReply(reply, 3)
	end
	return true
end

local function onHatch(index: number, eggUid: string)
	if World.hatching[index] then
		return -- this cradle's hatch is already under way (double tap)
	end
	World.hatching[index] = true
	Placement.suppressTapUntil = os.clock() + 1
	setHold(index, nil)
	local Seq = optionalModule("HatchSequence")
	if Seq and type(Seq.play) == "function" then
		local rec = World.cradleRecord(index)
		if rec and rec.model and rec.egg and hatchWithSequence(Seq, index, eggUid, rec) then
			return
		end
	end
	local rare = false
	-- built-in path: the authored hatch motion runs locally while the request is out; the building (reveal)
	-- appears at its pop peak, t = 2.3 s (reduced motion: 0.3 s)
	local t0 = os.clock()
	local peak = World.playHatch(index)
	local reply = hatchRequest(index, eggUid)
	if not (reply.ok and reply.result) then
		World.cancelHatch(index)
		setHold(index, nil, true)
	else
		setHold(index, reply.result.buildingId)
		local left = peak - (os.clock() - t0)
		if left > 0 then
			task.wait(left)
		end
	end
	World.hatching[index] = nil
	Hud.lastHatchPeak = { planned = peak, at = os.clock() - t0 }
	if reply.ok and reply.result then
		local b = Buildings.byId[reply.result.buildingId]
		rare = b ~= nil and UI.rarityRank(b.rarity) >= 3
		if rare and not UI.Motion.reduced then
			task.wait(0.8) -- Rare: a longer build-up
		end
		setHold(index, nil, true)
		Hud.showReveal(reply.result, { source = "legacy", cradle = index })
	else
		Hud.toastReply(reply, 3)
	end
end

-- settings ------------------------------------------------------------------------------------------------------
local settingsKit = nil
function Hud.openSettings()
	if not settingsKit then
		settingsKit = modalKit("Settings", 360, 300) -- M13P3 B61: 230 -> 300 for the Sounds row
		local panel = panelWithClose(settingsKit, "Settings", "slate", 360, 300)
		-- one row = one label + one control (no settings icon: it has no glyph and showed "Set" / a blank 40 px gap)
		local row = UI.new("Frame", { Name = "Row_ReducedMotion", BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 64), Parent = panel.Body })
		UI.label("Less motion", 18, { Name = "Label", Position = UDim2.fromOffset(0, 0), Size = UDim2.new(1, -102, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = row })
		-- comfort M2 (R4): the toggle always shows the EFFECTIVE state (saved value OR the device's own reduced-motion
		-- setting); a device that forces it shows On, the toggle stops taking taps and a line says "Set by your device".
		-- Taps while a save is out only record the latest wish (Hud.motion.want); one request at a time sends it, and
		-- when the last reply is in the toggle is set from the server's state, so it can never stay out of step.
		local toggle
		local function apply(v: boolean)
			if Hud.motionDevice() then
				Hud.syncMotionToggle()
				Hud.toast("Set by your device", 2.5, "info")
				return
			end
			local M = Hud.motion
			M.want = v
			UI.Motion.setProfile(v)
			if M.sending then
				return -- the request out now sends this wish when it returns
			end
			M.sending = true
			task.spawn(function()
				while true do
					local sent = M.want
					local reply = State.request("SetSetting", { key = "reducedMotion", value = sent }, "setting")
					M.requests += 1
					if not reply.ok then
						Hud.toastReply(reply, 3)
					end
					if M.want == sent then
						break
					end
				end
				M.sending, M.want = false, nil
				local s = State.state
				UI.Motion.setProfile(s ~= nil and s.settings ~= nil and s.settings.reducedMotion == true)
				Hud.syncMotionToggle()
			end)
		end
		local pad = UI.new("TextButton", { Name = "TapPad", Text = "", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, 4, 0.5, 0), Size = UDim2.fromOffset(100, 56), Parent = row })
		toggle = Pack.Toggle.new({ family = "cyan", on = Hud.motionEffective(), parent = pad, changed = function(v)
			if not Hud.motion.syncing then
				apply(v)
			end
		end })
		toggle.Root.AnchorPoint = Vector2.new(0.5, 0.5)
		toggle.Root.Position = UDim2.fromScale(0.5, 0.5)
		pad.MouseButton1Click:Connect(UI.debounce(function()
			if Hud.motionDevice() then
				apply(true)
				return
			end
			local v = not toggle:Get()
			toggle:Set(v, not UI.Motion.reduced)
			apply(v)
		end))
		settingsKit.toggle = toggle
		settingsKit.deviceNote = UI.label("Set by your device", 14, { Name = "DeviceNote", Position = UDim2.fromOffset(0, 64), Size = UDim2.new(1, 0, 0, 20), TextXAlignment = Enum.TextXAlignment.Left, Visible = false, Parent = panel.Body })
		-- M13P3 B61: the second (and last) row, "Sounds": applied at once (Sfx.setEnabled), saved as SetSetting "sounds";
		-- taps while a save is out only record the latest wish (as Less motion), the reply's state decides in the end
		do
			local srow = UI.new("Frame", { Name = "Row_Sounds", BackgroundTransparency = 1, Position = UDim2.fromOffset(0, 86), Size = UDim2.new(1, 0, 0, 64), Parent = panel.Body })
			UI.label("Sounds", 18, { Name = "Label", Size = UDim2.new(1, -102, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = srow })
			local spad = UI.new("TextButton", { Name = "TapPad", Text = "", BackgroundTransparency = 1, AnchorPoint = Vector2.new(1, 0.5), Position = UDim2.new(1, 4, 0.5, 0), Size = UDim2.fromOffset(100, 56), Parent = srow })
			local stoggle = Pack.Toggle.new({ family = "cyan", on = Hud.soundsOn(), parent = spad, changed = function(v)
				if not Hud.sounds.syncing then
					Hud.setSounds(v)
				end
			end })
			stoggle.Root.AnchorPoint = Vector2.new(0.5, 0.5)
			stoggle.Root.Position = UDim2.fromScale(0.5, 0.5)
			settingsKit.soundToggle = stoggle
			spad.MouseButton1Click:Connect(UI.debounce(function()
				local v = not stoggle:Get()
				Hud.sounds.syncing = true
				pcall(stoggle.Set, stoggle, v, not UI.Motion.reduced)
				Hud.sounds.syncing = false
				Hud.setSounds(v)
			end))
		end
		UI.Motion.changed:Connect(function()
			Hud.syncMotionToggle()
		end)
	end
	Hud.syncMotionToggle()
	Hud.openModal(settingsKit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
end

-- "Less motion" state (comfort M2): want = the latest tapped value while a save is out (nil otherwise)
Hud.motion = { want = nil :: boolean?, sending = false, syncing = false, requests = 0 }

-- M13P3 B61 "Sounds" (docs/M13_PART3_CONTRACT.md A8): profile.settings.sounds, missing reads true; the latest tap wins
-- while a save is out (Hud.sounds.want). Hud.applySounds() is the one caller of Sfx.setEnabled.
Hud.sounds = { want = nil :: boolean?, sending = false, syncing = false, requests = 0 }
function Hud.soundsOn(): boolean
	if Hud.sounds.want ~= nil then
		return Hud.sounds.want == true
	end
	local s = State.state
	return not (s ~= nil and type(s.settings) == "table" and s.settings.sounds == false)
end

function Hud.applySounds()
	local on = Hud.soundsOn()
	local Sfx = optionalModule("Sfx")
	if Sfx and type(Sfx.setEnabled) == "function" then
		pcall(Sfx.setEnabled, on)
	end
	local t = settingsKit and settingsKit.soundToggle
	if t and t:Get() ~= on then
		Hud.sounds.syncing = true
		pcall(t.Set, t, on, false)
		Hud.sounds.syncing = false
	end
end

function Hud.setSounds(v: boolean)
	local S = Hud.sounds
	S.want = v == true
	Hud.applySounds()
	if S.sending then
		return
	end
	S.sending = true
	task.spawn(function()
		while true do
			local sent = S.want
			local reply = State.request("SetSetting", { key = "sounds", value = sent }, "setting_sounds")
			S.requests += 1
			if not reply.ok then
				Hud.toastReply(reply, 3)
			end
			if S.want == sent then
				break
			end
		end
		S.sending, S.want = false, nil
		Hud.applySounds()
	end)
end

-- the device's own reduced-motion setting (GuiService.ReducedMotionEnabled, the flag UI.Motion also reads)
function Hud.motionDevice(): boolean
	local ok, v = pcall(function()
		return (game:GetService("GuiService") :: any).ReducedMotionEnabled == true
	end)
	return ok and v == true
end

-- what the toggle shows: the device forcing it, else the latest wish while saving, else the saved value
function Hud.motionEffective(): boolean
	if Hud.motionDevice() then
		return true
	end
	if Hud.motion.want ~= nil then
		return Hud.motion.want == true
	end
	local s = State.state
	return s ~= nil and type(s.settings) == "table" and s.settings.reducedMotion == true
end

function Hud.syncMotionToggle()
	local kit = settingsKit
	if not (kit and kit.toggle) then
		return
	end
	local device = Hud.motionDevice()
	local want = Hud.motionEffective()
	if kit.toggle:Get() ~= want then
		Hud.motion.syncing = true
		pcall(kit.toggle.Set, kit.toggle, want, false)
		Hud.motion.syncing = false
	end
	local root = kit.toggle.Root
	pcall(function()
		(root :: any).Interactable = not device -- forced by the device: taps go to the pad, which says why
	end)
	if root:IsA("ImageButton") then
		kit.toggleBaseT = kit.toggleBaseT or root.ImageTransparency
		root.ImageTransparency = if device then math.max(kit.toggleBaseT, 0.45) else kit.toggleBaseT
	end
	if kit.deviceNote then
		kit.deviceNote.Visible = device
	end
end

-- Blueprint Book -----------------------------------------------------------------------------------------------
-- One book per family (Home / Green / Shop: the classic buildings, pick cost Config.BLUEPRINT_COST) and one per theme
-- that has buildings in the catalog (Wild West, Modern: stamps keyed by the theme id, pick cost by rarity, read from
-- state when sent, else Tuning.THEME_PICK_COST; docs/THEMES_PASS.md section 4). Tabs scroll when they do not fit.
-- Per book: stamps meter, the buildings (owned shown; unowned family buildings as silhouettes with the Rare one named
-- as the goal; themed buildings always named, with their rarity and pick cost), a labelled "Odds" view straight from
-- state.odds, and a Pick -> choose -> Confirm flow (Confirm says how many stamps are missing for a costly choice).
local bookKit = nil
-- `family` holds the book key ("" = the first book of the ladder, Classic Suburban); `sig` = what the open page shows
local book = { family = "", odds = false, picking = false, choice = nil, sig = nil }
-- (Suburban pass) books come from Blueprint: family books Home / Green / Shop for the original 15 (now themes cottage /
-- garden / marketstreet), theme books Blueprint.THEME_BOOKS (suburban, storybook, wildwest, modern, seaside)
local THEMED_BOOKS = table.clone(Blueprint.THEME_BOOKS or { "suburban", "storybook", "wildwest", "modern", "seaside" })

local function percentText(p: number): string
	if math.abs(p - math.floor(p + 0.5)) < 0.05 then
		return string.format("%d%%", math.floor(p + 0.5))
	end
	return string.format("%.1f%%", p)
end

local function tint(holder: Instance, transparency: number, color: Color3?)
	for _, d in holder:GetDescendants() do
		if d:IsA("ImageLabel") then
			d.ImageTransparency = transparency
			if color then
				d.ImageColor3 = color
			end
		elseif d:IsA("TextLabel") and d.Name ~= "Name" then
			d.TextTransparency = transparency
		end
	end
end

-- building ids of a book, catalog order (family books: classic buildings only; themed: rarity low -> high)
local function bookIds(key: string): { string }
	local out = Blueprint.idsInBook(key) -- fresh table, catalogue order; aliases (garden -> Green) handled
	if UI.FAMILY[Blueprint.canonicalBook(key) or key] then
		return out
	end
	local pos = {}
	for i, id in out do
		pos[id] = i
	end
	table.sort(out, function(a, b)
		local ra, rb = UI.rarityRank(Buildings.byId[a].rarity), UI.rarityRank(Buildings.byId[b].rarity)
		if ra ~= rb then
			return ra < rb
		end
		return pos[a] < pos[b]
	end)
	return out
end

-- book keys in shop ladder order (Buildings.THEMES -> its book), then any book Blueprint knows that was not listed
local function bookKeys(): { string }
	local keys = {}
	for _, th in Buildings.THEMES or {} do
		local k = Blueprint.canonicalBook(th)
		if k and not table.find(keys, k) and #bookIds(k) > 0 then
			table.insert(keys, k)
		end
	end
	for _, k in UI.FAMILY_ORDER do
		if not table.find(keys, k) then
			table.insert(keys, k)
		end
	end
	local s = State.state
	for _, t in THEMED_BOOKS do
		-- M10 (A25): a seasonal book (christmas) gets a tab only while its event is on (server attribute Event_<theme>)
		-- or when the server lists the book (the player holds a building, stamp or egg of it)
		local show = not table.find(Buildings.EVENT_THEMES or {}, t) or HAC:GetAttribute("Event_" .. t) == true
		for _, bk in (if show then {} else (type(s) == "table" and type(s.books) == "table" and s.books) or {}) do
			show = show or bk.theme == t -- the server lists a seasonal book when the player holds anything of it (eggs too)
		end
		if show and not table.find(keys, t) and #bookIds(t) > 0 then
			table.insert(keys, t)
		end
	end
	return keys
end

-- the book's player name: the server's (state.books[i].name, "Garden Park"), else the theme's name
local function bookWord(key: string): string
	local s = State.state
	for _, bk in (type(s) == "table" and type(s.books) == "table" and s.books) or {} do
		if type(bk) == "table" and bk.book == key and type(bk.name) == "string" and bk.name ~= "" then
			return bk.name
		end
	end
	return UI.themeWord(Blueprint.themeOfBook(key) or key)
end

-- the cheapest pick in a book (the stamps meter's target): an unowned building if any is left, else any
local function bookTarget(s: any, key: string): number
	local best, bestAny = math.huge, math.huge
	for _, id in bookIds(key) do
		local b = Buildings.byId[id]
		local c = pickCost(s, key, b.rarity, id)
		bestAny = math.min(bestAny, c)
		if not (s.owned and s.owned[id]) then
			best = math.min(best, c)
		end
	end
	local v = if best < math.huge then best else bestAny
	return if v < math.huge then v else Config.BLUEPRINT_COST
end

local function bookCell(parent: Instance, order: number, id: string, s: any, cw: number, ch: number)
	local b = Buildings.byId[id]
	local fam = UI.FAMILY[b.family] or UI.FAMILY.Home
	local themed = not UI.FAMILY[book.family]
	local owned = s.owned and s.owned[id] == true
	local isGoal = not themed and not owned and UI.rarityRank(b.rarity) >= 3
	local chosen = book.picking and book.choice == id
	local cell = UI.new(if book.picking then "TextButton" else "Frame", { Name = "Cell_" .. id, BackgroundColor3 = if chosen then UI.familyColor("green") elseif owned then UI.familyColor(fam.color) else UI.LINE, BackgroundTransparency = if owned or chosen then 0.1 else 0.35, Size = UDim2.fromOffset(cw, ch), LayoutOrder = order, Parent = parent })
	if cell:IsA("TextButton") then
		cell.Text = ""
		cell.AutoButtonColor = false
		cell.MouseButton1Click:Connect(UI.debounce(function()
			book.choice = id
			Hud.refreshBook()
		end, 0.15))
	end
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = cell })
	UI.new("UIStroke", { Thickness = if chosen then 4 else 2.5, Color = if chosen then Color3.new(1, 1, 1) else UI.LINE, Parent = cell })
	-- M14 Part 4 (K1): the class icon (30 px) + its word under it (Home / Shop / Park), shown owned or not
	local ic = UI.icon(fam.icon, 30)
	ic.AnchorPoint = Vector2.new(0.5, 0)
	ic.Position = UDim2.new(0.5, 0, 0, 3)
	ic.Parent = cell
	if not owned then
		-- silhouette: the family icon drawn dark; family books hide the name unless it is the rare goal
		tint(ic, 0.35, Color3.fromRGB(20, 24, 40))
	end
	local cl = UI.label(fam.word, 12, { Name = "Class", Position = UDim2.fromOffset(2, 32), Size = UDim2.new(1, -4, 0, 14), Parent = cell })
	cl.TextColor3 = Color3.fromRGB(255, 236, 160)
	local name = if owned or isGoal or themed or book.picking then (SHORT[id] or b.name) else "???"
	-- QA 22: full names on up to two lines, shrunk to fit (no "Porchlight..." / "Twin Gable...")
	-- comfort M2 (R4): never under 12 px; a name that needs more than two lines at 12 px keeps its last words
	-- ("Traditional Japanese Pagoda" -> "Japanese Pagoda")
	do
		local words = string.split(name, " ")
		while #words > 1 do
			local ok, b2 = pcall(TextService.GetTextSize, TextService, table.concat(words, " "), 12, UI.FONT, Vector2.new(cw - 10, 1000))
			if not ok or b2.Y <= 30 then
				break
			end
			table.remove(words, 1)
		end
		name = table.concat(words, " ")
	end
	local nl = UI.label(name, 13, { Name = "Name", Position = UDim2.fromOffset(2, 48), Size = UDim2.new(1, -4, 0, 30), TextWrapped = true, TextScaled = true, Parent = cell })
	UI.new("UITextSizeConstraint", { MaxTextSize = 13, MinTextSize = 12, Parent = nl })
	local rf = UI.rarityInline(b.rarity, 16, 12)
	rf.Position = UDim2.fromOffset(4, 80)
	rf.Parent = cell
	if themed then
		UI.label(pickCost(s, book.family, b.rarity, id) .. " stamps", 12, { Name = "Cost", Position = UDim2.fromOffset(0, 98), Size = UDim2.new(1, 0, 0, 16), Parent = cell })
	end
	if owned then
		local chk = UI.shape("check", 18, UI.familyColor("green"))
		chk.Position = UDim2.new(1, -22, 0, 4)
		chk.Parent = cell
	elseif isGoal then
		local g = Pack.Badge.new({ text = "Goal", variant = "sm", family = "amber", static = true, shine = false, width = 52, parent = cell })
		g.Root.AnchorPoint = Vector2.new(1, 0)
		g.Root.Position = UDim2.new(1, 6, 0, -10)
		g.Root.ZIndex = 5
	end
	if chosen then
		local chk = UI.shape("check", 22, UI.familyColor("green"))
		chk.Position = UDim2.fromOffset(4, 4)
		chk.Parent = cell
	end
	return cell
end

local function refreshBook(s)
	if not bookKit or not s then
		return
	end
	local portrait = bookKit.portrait
	local keys = bookKeys()
	book.family = Blueprint.canonicalBook(book.family) or book.family
	if not table.find(keys, book.family) then
		book.family = keys[1] or "Home" -- QA 22 bug 3: the first book of the ladder (its tab is the top one)
	end
	local key = book.family
	local themed = not UI.FAMILY[key]
	local body = bookKit.panel.Body
	-- QA 22 bug 4: a state push that changes nothing this page shows (the income tick) leaves the page alone, so the
	-- tab list and the card row keep their scroll; a real change rebuilds and restores both scroll positions
	do
		local parts = { key, tostring(book.odds), tostring(book.picking), tostring(book.choice), tostring(portrait) }
		for _, k in keys do
			table.insert(parts, k .. "=" .. tostring(s.stamps and s.stamps[k]) .. ":" .. bookWord(k))
		end
		for _, id in bookIds(key) do
			table.insert(parts, if s.owned and s.owned[id] then "1" else "0")
		end
		local sig = table.concat(parts, "|")
		if sig == book.sig and body:FindFirstChild("Tabs") then
			return
		end
		book.sig = sig
		local oldTabs, oldCells = body:FindFirstChild("Tabs"), body:FindFirstChild("Cells", true)
		book.tabScroll = if oldTabs and oldTabs:IsA("ScrollingFrame") then oldTabs.CanvasPosition else nil
		book.cellScroll = if oldCells and oldCells:IsA("ScrollingFrame") and book.cellKey == key then oldCells.CanvasPosition else nil
		book.cellKey = key
	end
	for _, c in body:GetChildren() do
		if c:IsA("GuiObject") or c:IsA("UIListLayout") then
			c:Destroy()
		end
	end
	local stamps = s.stamps or {}
	local n = tonumber(stamps[key]) or 0
	local target = bookTarget(s, key)
	local canPick = n >= target
	if not canPick then
		book.picking, book.choice = false, nil
	end
	-- book tabs (scroll when the themed books do not fit: touch drag)
	local bodyH = bookKit.bodyH
	local tabs = UI.new("ScrollingFrame", {
		Name = "Tabs", BackgroundTransparency = 1, BorderSizePixel = 0, ScrollBarThickness = 4,
		Size = if portrait then UDim2.new(1, 0, 0, 66) else UDim2.fromOffset(128, bodyH),
		ScrollingDirection = if portrait then Enum.ScrollingDirection.X else Enum.ScrollingDirection.Y,
		-- explicit canvas (not automatic) so the scroll position can be restored / the chosen tab scrolled into view now
		CanvasSize = if portrait then UDim2.fromOffset(#keys * 108, 0) else UDim2.fromOffset(0, #keys * 67),
		ElasticBehavior = Enum.ElasticBehavior.WhenScrollable, Parent = body,
	})
	UI.new("UIListLayout", { FillDirection = if portrait then Enum.FillDirection.Horizontal else Enum.FillDirection.Vertical, Padding = UDim.new(0, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = tabs })
	for i, k in keys do
		local isFam = UI.FAMILY[k] ~= nil
		local m = UI.FAMILY[k]
		local word = bookWord(k)
		-- the chosen tab is wider AND carries the white "Chosen" bar (same cue as the Goals tabs), never colour alone
		local tabW = if k == key then (if portrait then 100 else 110) else (if portrait then 88 else 100)
		local holder = UI.new("Frame", { Name = "Hold_" .. k, BackgroundTransparency = 1, Size = UDim2.fromOffset(if portrait then 100 else 120, 59), LayoutOrder = i, Parent = tabs })
		if k == key then
			local cb = UI.new("Frame", { Name = "Chosen", BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, AnchorPoint = if portrait then Vector2.new(0.5, 0) else Vector2.new(0, 0.5), Position = if portrait then UDim2.new(0.5, 0, 0, 57) else UDim2.new(0, 0, 0.5, -2), Size = if portrait then UDim2.fromOffset(60, 5) else UDim2.fromOffset(5, 40), ZIndex = 30, Parent = holder })
			UI.new("UICorner", { CornerRadius = UDim.new(0, 3), Parent = cb })
			UI.new("UIStroke", { Thickness = 2, Color = UI.LINE, Parent = cb })
		end
		local tab = Pack.Button.new({ text = word, variant = "sm", family = if isFam then m.color else ((UI.THEME[k] and UI.THEME[k].color) or "slate"), width = tabW, parent = holder, onClick = UI.debounce(function()
			book.family, book.odds, book.picking, book.choice = k, false, false, nil
			refreshBook(State.state)
		end, 0.15) })
		tab.Root.Name = "Tab_" .. k
		-- one word-group inside, no icon (family tabs lost "Cottage Lane" to the icon's room); long names ("Classic
		-- Suburban", "Traditional Japanese") step down a size, then wrap to two lines
		local lbl = tab.Root:FindFirstChild("Label", true)
		if lbl and lbl:IsA("TextLabel") then
			local pad = lbl:FindFirstChildOfClass("UIPadding")
			if pad then
				pad.PaddingLeft, pad.PaddingRight = UDim.new(0, 8), UDim.new(0, 8)
			end
			fitOneLine(lbl, tabW - 18, 12) -- comfort M2: floor 12 px (was 11), then two lines
		end
		if not portrait then
			tab.Root.Position = UDim2.fromOffset(8, 0) -- right of the Chosen bar
		end
		if k == key then
			tab:SetSelected(true)
		end
		if (tonumber(stamps[k]) or 0) >= bookTarget(s, k) then
			-- ready to pick: a star on the tab corner (the word "Pick" is on the button inside the Book)
			local star = UI.shape("star", 24, UI.familyColor("amber"))
			star.Name = "PickReady"
			star.AnchorPoint = Vector2.new(0.5, 0.5)
			star.Position = UDim2.new(1, -2, 0, 4)
			star.ZIndex = 20
			star.Parent = tab.Root
		end
	end
	-- keep the list where the player left it; the chosen tab is always scrolled into view (bug 3)
	-- (CanvasPosition is in drawn px, the modal's scale included: measured from the laid-out tabs, not design px)
	tabs.CanvasPosition = book.tabScroll or Vector2.zero
	task.defer(function()
		local h = tabs:FindFirstChild("Hold_" .. key)
		if not (h and tabs.Parent) then
			return
		end
		local top = if portrait then h.AbsolutePosition.X - tabs.AbsolutePosition.X else h.AbsolutePosition.Y - tabs.AbsolutePosition.Y
		local size = if portrait then h.AbsoluteSize.X else h.AbsoluteSize.Y
		local view = if portrait then tabs.AbsoluteSize.X else tabs.AbsoluteSize.Y
		local delta = if top < 0 then top elseif top + size > view then top + size - view else 0
		if delta ~= 0 then
			tabs.CanvasPosition += if portrait then Vector2.new(delta, 0) else Vector2.new(0, delta)
		end
	end)
	local area = UI.new("Frame", { Name = "Area", BackgroundTransparency = 1, Position = if portrait then UDim2.fromOffset(0, 74) else UDim2.fromOffset(136, 0), Size = if portrait then UDim2.new(1, 0, 1, -74) else UDim2.new(1, -136, 1, 0), Parent = body })
	local areaW = if portrait then bookKit.bodyW else bookKit.bodyW - 136
	local areaH = if portrait then bodyH - 74 else bodyH
	-- top row: stamps meter + Odds (+ Pick)  /  confirm row while picking
	local top = UI.new("Frame", { Name = "Top", BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 59), Parent = area })
	if book.picking then
		local chosen = book.choice and Buildings.byId[book.choice]
		local cost = if chosen then pickCost(s, key, chosen.rarity, book.choice) else target
		local affordable = chosen ~= nil and n >= cost
		local words = if not chosen then "Tap one to pick"
			elseif affordable then "Pick " .. (SHORT[book.choice] or chosen.name) .. "?"
			else State.stampNeedWords(cost - n)
		UI.label(words, 16, { Position = UDim2.fromOffset(0, 0), Size = UDim2.new(1, -236, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, TextWrapped = true, Parent = top })
		local cancel = Pack.Button.new({ text = "Back", variant = "sm", family = "slate", width = 100, parent = top, onClick = UI.debounce(function()
			book.picking, book.choice = false, nil
			refreshBook(State.state)
		end) })
		cancel.Root.Name = "PickBack"
		cancel.Root.AnchorPoint = Vector2.new(1, 0)
		cancel.Root.Position = UDim2.new(1, -124, 0, 0)
		if affordable then
			local confirm = Pack.Button.new({ text = "Confirm", variant = "sm", family = "green", width = 116, icon = UI.ICON.check, parent = top, onClick = UI.debounce(function()
				task.spawn(function()
					local id = book.choice
					local payload = { book = key, family = key, id = id }
					if themed then
						payload.theme = key
					end
					local reply = State.request("BlueprintPick", payload, "pick")
					Hud.lastPickReply = reply
					if reply.ok then
						book.picking, book.choice = false, nil
						local pb = Buildings.byId[id]
						Hud.toast("New " .. (SHORT[id] or (pb and pb.name) or "building") .. "! In your Inventory", 3, "reward")
						pcall(function() Inv().focus(id) end) -- I1 (R3): the next Inventory open lands on this row
						refreshBook(State.state)
					else
						Hud.toastReply(reply, 3)
					end
				end)
			end, 0.6) })
			confirm.Root.Name = "PickConfirm"
			UI.guardImage(confirm.Face:FindFirstChild("Icon"), "check")
			confirm.Root.AnchorPoint = Vector2.new(1, 0)
			confirm.Root.Position = UDim2.new(1, 0, 0, 0)
		else
			local off = Pack.Button.new({ text = "Confirm", variant = "sm", family = "slate", width = 116, disabled = true, parent = top })
			off.Root.AnchorPoint = Vector2.new(1, 0)
			off.Root.Position = UDim2.new(1, 0, 0, 0)
			-- comfort M2 (R4): a tap on the greyed Confirm says why (the same words as a server refusal)
			local why = UI.new("TextButton", { Name = "WhyTap", Text = "", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 40, Parent = off.Root })
			why.MouseButton1Click:Connect(UI.debounce(function()
				local _, words = State.reasonFor("BlueprintPick", { cost = if chosen then cost else nil, have = n, key = "pick" })
				Hud.lastGreyWords = words or verb("Tap one to pick")
				Hud.toast(Hud.lastGreyWords, 3, if words then "error" else "info")
			end, 0.3))
		end
	else
		-- QA 22 bug 11: the word "Stamps" sits in the row beside the meter (no icon + caption pair that floats when the
		-- icon fails); same look with or without icons
		UI.label("Stamps", 14, { Name = "StampsWord", Position = UDim2.fromOffset(0, 10), Size = UDim2.fromOffset(52, 32), TextXAlignment = Enum.TextXAlignment.Left, Parent = top })
		local barW = 110
		local bar = Pack.Bar.new({ family = "violet", value = math.clamp(n / math.max(1, target), 0, 1), width = barW, parent = top })
		bar.Root.Position = UDim2.fromOffset(54, 10)
		softTrack(bar)
		UI.label(stampText(n, math.max(1, target)), 16, { Name = "StampCount", Position = UDim2.fromOffset(58 + barW, 10), Size = UDim2.fromOffset(60, 32), TextXAlignment = Enum.TextXAlignment.Left, TextWrapped = true, Parent = top })
		local oddsBtn = Pack.Button.new({ text = "Odds", variant = "sm", family = if book.odds then "cyan" else "slate", width = 90, parent = top, onClick = UI.debounce(function()
			book.odds = not book.odds
			refreshBook(State.state)
		end, 0.2) })
		oddsBtn.Root.Name = "OddsBtn"
		if book.odds then
			oddsBtn:SetSelected(true)
		end
		oddsBtn.Root.AnchorPoint = Vector2.new(1, 0)
		oddsBtn.Root.Position = if canPick and not portrait then UDim2.new(1, -104, 0, 0) else UDim2.new(1, 0, 0, 0)
		if canPick then
			local pick = Pack.Button.new({ text = "Pick", variant = "sm", family = "green", width = 96, icon = UI.ICON.check, parent = if portrait then area else top, onClick = UI.debounce(function()
				book.picking, book.odds, book.choice = true, false, nil
				refreshBook(State.state)
			end) })
			pick.Root.Name = "PickBtn"
			UI.guardImage(pick.Face:FindFirstChild("Icon"), "check")
			UI.tagTarget(pick.Root, "book_pick")
			if portrait then
				pick.Root.Position = UDim2.fromOffset(0, 66)
			else
				pick.Root.AnchorPoint = Vector2.new(1, 0)
				pick.Root.Position = UDim2.new(1, 0, 0, 0)
			end
		end
	end
	local y0 = if portrait and canPick and not book.picking then 132 else 68
	local listH = math.max(60, areaH - y0 - 4)
	local ids = bookIds(key)
	if book.odds and not book.picking then
		-- odds for this book's egg, from state.odds (the table the server rolls with); scrolls when long. Shown in rarity
		-- order, lowest first, like the Shop's "By building" list (M14 Part 4 F4; a sorted copy, the server order stays)
		local eggType = Eggs.themeEgg(Blueprint.themeOfBook(key) or key)
			or (if themed then key else (Eggs.FAMILY_EGG and Eggs.FAMILY_EGG[key]) or key)
		local list = Buildings.sortedByRarity((s.odds and s.odds[eggType]) or {})
		local contentH = 20 * (#list + 1) + 14
		local box = UI.new("ScrollingFrame", { Name = "Odds", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.35, BorderSizePixel = 0, Position = UDim2.fromOffset(0, y0), Size = UDim2.fromOffset(areaW, math.min(contentH, listH)), CanvasSize = UDim2.fromOffset(0, contentH), ScrollBarThickness = 4, ScrollingDirection = Enum.ScrollingDirection.Y, Parent = area })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = box })
		UI.new("UIListLayout", { Padding = UDim.new(0, 0), SortOrder = Enum.SortOrder.LayoutOrder, Parent = box })
		UI.new("UIPadding", { PaddingLeft = UDim.new(0, 10), PaddingRight = UDim.new(0, 14), PaddingTop = UDim.new(0, 6), Parent = box })
		local total = 0
		for i, o in list do
			local b = Buildings.byId[o.id]
			total += o.percent
			local line = UI.new("Frame", { Name = "Odds_" .. o.id, BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 20), LayoutOrder = i, Parent = box })
			local r = UI.RARITY[b and b.rarity or "Common"] or UI.RARITY.Common
			local sh = UI.shape(r.shape, 18, UI.familyColor(r.color))
			sh.Parent = line
			UI.label((b and b.name or o.id) .. " (" .. (b and b.rarity or "") .. ")", 14, { Position = UDim2.fromOffset(24, -3), Size = UDim2.new(1, -90, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = line })
			UI.label(percentText(o.percent), 15, { Name = "Pct", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, 0, 0, -3), Size = UDim2.fromOffset(64, 20), TextXAlignment = Enum.TextXAlignment.Right, Parent = line })
		end
		local tl = UI.new("Frame", { BackgroundTransparency = 1, Size = UDim2.new(1, 0, 0, 20), LayoutOrder = 99, Parent = box })
		UI.label(UI.eggName(eggType, if themed then nil else key) .. ", total", 14, { Size = UDim2.new(1, -70, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = tl })
		UI.label(percentText(total), 15, { Name = "Total", AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, 0, 0, 0), Size = UDim2.fromOffset(64, 20), TextXAlignment = Enum.TextXAlignment.Right, Parent = tl })
		bookKit.oddsTotal = total
	else
		local cw, ch = 80, if themed then 116 else 104
		-- landscape: one row that scrolls sideways (8 themed buildings); portrait: 3 columns that scroll down
		local cells = UI.new("ScrollingFrame", {
			Name = "Cells", BackgroundTransparency = 1, BorderSizePixel = 0, ScrollBarThickness = 4, Position = UDim2.fromOffset(0, y0 + 6),
			Size = UDim2.fromOffset(areaW, if portrait then listH - 6 else ch + 14),
			ScrollingDirection = if portrait then Enum.ScrollingDirection.Y else Enum.ScrollingDirection.X,
			-- explicit canvas: the scroll position survives a rebuild (bug 4)
			CanvasSize = if portrait then UDim2.fromOffset(0, math.ceil(#ids / math.max(1, math.floor((areaW + 12) / 112))) * (ch + 10) + 8) else UDim2.fromOffset(#ids * (cw + 6), 0),
			ElasticBehavior = Enum.ElasticBehavior.WhenScrollable, Parent = area,
		})
		if portrait then
			UI.new("UIGridLayout", { CellSize = UDim2.fromOffset(100, ch), CellPadding = UDim2.fromOffset(12, 10), SortOrder = Enum.SortOrder.LayoutOrder, Parent = cells })
			cw = 100
		else
			UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, Padding = UDim.new(0, 6), SortOrder = Enum.SortOrder.LayoutOrder, Parent = cells })
		end
		UI.new("UIPadding", { PaddingTop = UDim.new(0, 8), Parent = cells }) -- room for the "Goal" badge overhang
		for i, id in ids do
			bookCell(cells, i, id, s, cw, ch)
		end
		if book.cellScroll then
			cells.CanvasPosition = book.cellScroll
		end
	end
end
Hud.refreshBook = function()
	refreshBook(State.state)
end

function Hud.openBlueprint(fam: string?)
	local portrait = UI.isPortrait()
	if not bookKit or bookKit.portrait ~= portrait then
		if bookKit then
			bookKit.Root:Destroy()
		end
		local w, h = if portrait then 366 else 600, if portrait then 540 else 320
		bookKit = modalKit("Book", w, h)
		bookKit.portrait = portrait
		bookKit.panel = panelWithClose(bookKit, "Book", "violet", w, h)
		bookKit.setOffset(modalOffset(h))
		local body = bookKit.panel.Body
		bookKit.bodyW = bookKit.panel.BodyWidth or (w - 40)
		bookKit.bodyH = if body.Size.Y.Scale == 0 and body.Size.Y.Offset > 0 then body.Size.Y.Offset else h - 104
	end
	book.odds, book.picking, book.choice, book.sig = false, false, nil, nil
	local s = State.state
	if fam then
		book.family = Blueprint.canonicalBook(fam) or fam
	elseif s then
		for _, k in bookKeys() do
			if (tonumber(s.stamps and s.stamps[k]) or 0) >= bookTarget(s, k) then
				book.family = k
				break
			end
		end
	end
	refreshBook(s)
	Hud.openModal(bookKit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
end
Hud.book = book

-- welcome back -----------------------------------------------------------------------------------------------
-- From state.away (computed by the server on load): eggs that became ready while away + wishes that arrived.
-- One automatic pop-up per join (away.id), never during the tutorial, never on top of another dialog (it waits).
local shownAwayId = nil
local welcomeKit = nil

local function plural(n: number, one: string, many: string): string
	return n .. " " .. (if n == 1 then one else many)
end

local function maybeWelcomeBack(s, force: boolean?)
	local away = s and s.away
	if not away then
		return
	end
	if not force then
		if away.id == shownAwayId then
			return
		end
		if not s.tutorial.done then
			shownAwayId = away.id -- no automatic pop-up during the tutorial (and not later for this join)
			return
		end
		if Window.isOpen() then
			return -- try again when the open dialog closes
		end
		shownAwayId = away.id
	end
	-- away.coins: coins earned while away (offline income, server-computed); older servers send none
	-- eggs ready NOW (also one already ready before leaving); older servers send only the newly-ready count
	local eggs, wishes = tonumber(away.eggsReadyNow) or away.eggsReady or 0, away.newWishes or 0
	local coins = math.floor(tonumber(away.coins or away.coinsEarned) or 0)
	if eggs == 0 and wishes == 0 and coins == 0 and not force then
		return
	end
	local portrait = UI.isPortrait()
	local w, h = if portrait then 340 else 380, if portrait then 320 else 300
	if welcomeKit then
		welcomeKit.Root:Destroy()
	end
	local kit = modalKit("WelcomeBack", w, h)
	welcomeKit = kit
	local panel = Pack.Panel.new({ title = "Welcome back", family = "cyan", width = w, height = h, parent = kit.Inner })
	UI.new("UIListLayout", { Padding = UDim.new(0, 10), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = panel.Body })
	local icons = UI.new("Frame", { Name = "Icons", BackgroundTransparency = 1, Size = UDim2.fromOffset(200, 40), LayoutOrder = 1, Parent = panel.Body })
	UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, HorizontalAlignment = Enum.HorizontalAlignment.Center, Padding = UDim.new(0, 24), Parent = icons })
	UI.icon("coin", 40).Parent = icons
	UI.icon("egg", 40).Parent = icons
	UI.icon("scroll", 40).Parent = icons
	local coinLine = if coins > 0 then "+" .. UI.shortNumber(coins) .. " coins while you were away" else "Your town kept growing"
	UI.label(coinLine, 18, { Name = "Coins", Size = UDim2.new(1, 0, 0, 26), LayoutOrder = 2, TextWrapped = true, Parent = panel.Body })
	local line = plural(eggs, "egg ready", "eggs ready") .. " · " .. plural(wishes, "new goal", "new goals")
	UI.label(line, 18, { Name = "Summary", Size = UDim2.new(1, 0, 0, 26), LayoutOrder = 3, TextWrapped = true, Parent = panel.Body })
	local go = Pack.Button.new({ text = "Let's go", variant = "sm", family = "green", width = 200, parent = panel.Body, onClick = UI.debounce(Hud.closeModal) })
	go.Root.Name = "LetsGo"
	go.Root.LayoutOrder = 4
	Hud.welcomeShown = (Hud.welcomeShown or 0) + 1
	Hud.welcomeText = coinLine .. " | " .. line
	Hud.openModal(kit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
end

-- City Level-up moment -----------------------------------------------------------------------------------------
-- On the state change that raises state.city.level (never from a load: the first state of a session only sets the
-- baseline), or that unlocks a cradle. Banner (tap anywhere on it to dismiss; it holds no other control and blocks
-- nothing else): sunburst + "City Level 4!", then one line ("New cradle!" when a cradle opened with it, a server-sent
-- unlock text when there is one, else "Your town is growing").
-- Free-build pass (worker 05) ruling vs the tutorial / coach hint: DOCKED + QUEUED. The banner is small (232 x 60 drawn
-- at phone scale 1) and docks top-left over the level card (x 12..244, y 8..68): a slot the coach chip never uses (the
-- chip's slot starts right of this one in landscape (layout(), M10), under the shortcut grid in portrait, and the chip
-- is hidden while placing). It is
-- queued while a dialog (modal) is open and shown when it closes. It never covers a just-placed building for more than a
-- moment: top-docked, auto-dismiss 5 s (comfort M2), and while placing it is a plain Frame (taps pass through to the cells).
-- Motion: a short slide down from the top edge (0.2 s); reduced motion: no slide, no Fx. Toasts draw over it.
-- One accent per level-up: Fx at the own plot's Sign (the existing "maple_lane" celebration effect; the Fx name stays
-- because docs/EGG_PASS.md's contract list has no city-level name yet, see docs/INVENTORY_UI.md) + its sound.
local celebrateFrame = nil
Hud.celebrations = 0

local function ownSignPart(): BasePart?
	local plot = World.ownPlot()
	local sign = plot and plot:FindFirstChild("Sign", true)
	if not sign then
		return nil
	end
	if sign:IsA("BasePart") then
		return sign
	end
	return (if sign:IsA("Model") then sign.PrimaryPart else nil) or sign:FindFirstChildWhichIsA("BasePart", true)
end

-- level: the new City Level (nil = no level change, e.g. a cradle unlock alone); unlock: the line under the title
function Hud.celebrateLevel(level: number?, unlock: string?, cradleIndex: number?)
	-- queued while a dialog is open (one pending banner; the newest wins, its level is the highest)
	if Window.isOpen() then
		local first = Hud.pendingBanner == nil
		Hud.pendingBanner = { level = level, unlock = unlock, cradleIndex = cradleIndex }
		if first then
			task.spawn(function()
				while Hud.pendingBanner do
					task.wait(0.25)
					if not Window.isOpen() then
						local p = Hud.pendingBanner
						Hud.pendingBanner = nil
						if p then
							Hud.celebrateLevel(p.level, p.unlock, p.cradleIndex)
						end
					end
				end
			end)
		end
		return
	end
	Hud.celebrations += 1
	local reduced = UI.Motion.reduced
	if celebrateFrame then
		celebrateFrame:Destroy()
	end
	local placing = Placement.active ~= nil
	local bw, bh = 232, 60
	local props: any = { Name = "LevelBanner", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0, 0), Position = UDim2.fromOffset(12, 8), Size = UDim2.fromOffset(bw, bh), ZIndex = 50, Parent = coach.Root }
	if not placing then
		props.Text, props.AutoButtonColor = "", false
	end
	local f = UI.new(if placing then "Frame" else "TextButton", props)
	celebrateFrame = f
	Hud.bannerFrame = f
	Hud.addHudScale(f) -- M10: was the phone scale, which on desktop covered the shortcut row for 5 s (B3)
	local plate = UI.new("Frame", { BackgroundColor3 = Color3.fromRGB(226, 120, 46), Size = UDim2.fromScale(1, 1), ZIndex = 50, Parent = f })
	plate.Active = false
	UI.new("UICorner", { CornerRadius = UDim.new(0, 14), Parent = plate })
	UI.new("UIStroke", { Thickness = 3, Color = UI.LINE, Parent = plate })
	local star = UI.shape("sunburst", 36, UI.familyColor("amber"))
	star.Position = UDim2.fromOffset(8, 12)
	star.Parent = plate
	local titleText = if level then "City Level " .. level .. "!" else "New cradle!"
	local title = UI.label(titleText, 22, { Name = "Title", Position = UDim2.fromOffset(50, 3), Size = UDim2.new(1, -56, 0, 28), TextXAlignment = Enum.TextXAlignment.Left, ZIndex = 51, Parent = plate })
	fitOneLine(title, bw - 56, 16)
	local line = UI.label(unlock or "Your town is growing", 14, { Name = "Unlock", Position = UDim2.fromOffset(50, 31), Size = UDim2.new(1, -56, 0, 22), TextXAlignment = Enum.TextXAlignment.Left, ZIndex = 51, Parent = plate })
	fitOneLine(line, bw - 56, 12) -- comfort M2: floor 12 px (was 11)
	for _, d in plate:GetDescendants() do
		if d:IsA("GuiObject") then
			d.ZIndex = math.max(d.ZIndex, 51)
		end
	end
	if f:IsA("TextButton") then
		local btn: any = f
		btn.MouseButton1Click:Connect(function()
			if celebrateFrame == f then
				f:Destroy()
				celebrateFrame = nil
			end
		end)
	end
	Hud.lastCelebration = { level = level, unlock = unlock, title = titleText, docked = "top-left", placing = placing }
	if not reduced then
		-- a short slide down from the top edge (no slide under reduced motion)
		f.Position = UDim2.fromOffset(12, -bh - 12)
		TweenService:Create(f, TweenInfo.new(0.2, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { Position = UDim2.fromOffset(12, 8) }):Play()
		fx("maple_lane", ownSignPart()) -- the contract's celebration effect (qa_static S1 wants a literal name)
	end
	sfx("maple_lane")
	if cradleIndex then
		local rec = World.cradleRecord(cradleIndex)
		if rec and World.celebrateCradle then
			pcall(World.celebrateCradle, rec)
		end
	end
	task.delay(5, function() -- comfort M2 (R4): up 5 s (was 2.5)
		if celebrateFrame == f then
			f:Destroy()
			celebrateFrame = nil
		end
	end)
end

-- the level-up banner's drawn rect while it is up (AbsolutePosition, AbsoluteSize in the Coach gui), else nil. For
-- the coach (H1): never point at something under it; the banner sits top-left, 232 x 60 design px x scale.
function Hud.bannerRect(): (Vector2?, Vector2?)
	local f = celebrateFrame
	if f and f.Parent then
		return f.AbsolutePosition, f.AbsoluteSize
	end
	return nil, nil
end

-- what a state change unlocked, as one line (nil = nothing to name): a cradle, or the server's own unlock words
local function unlockLine(s, prev): (string?, number?)
	local was = prev and prev.cradles and tonumber(prev.cradles.unlocked) or 0
	local now = s.cradles and tonumber(s.cradles.unlocked) or 0
	if prev and now > was then
		return "New cradle! " .. now .. " cradles", now
	end
	local c = type(s.city) == "table" and s.city or nil
	local t = c and (c.unlockText or c.newUnlock)
	if type(t) == "string" and t ~= "" and #t <= 40 then
		return t, nil
	end
	return nil, nil
end

-- tutorial coach + pointer ---------------------------------------------------------------------------------------
local pointer = nil
local pointerTarget: GuiObject? = nil
local pointerConn = nil
local doneShownAt = nil

local function setPointer(target: GuiObject?)
	pointerTarget = target
	Hud.pointerTarget = target -- fix 2 (A04-1): placeCoach keeps the line off the hand
	if not target then
		if pointer then
			pointer.Visible = false
		end
		if pointerConn then
			pointerConn:Disconnect()
			pointerConn = nil
		end
		return
	end
	local gui = target:FindFirstAncestorWhichIsA("ScreenGui")
	if not gui then
		return
	end
	if not pointer then
		pointer = UI.icon("hand", 56)
		pointer.Name = "HAC_Pointer"
		pointer.Active = false
		pcall(function()
			(pointer :: any).Interactable = false
		end)
	end
	pointer.ZIndex = 200
	for _, d in pointer:GetDescendants() do
		if d:IsA("GuiObject") then
			d.ZIndex = 200
		end
	end
	pointer.Parent = gui
	pointer.Visible = true
	if not pointerConn then
		pointerConn = RunService.RenderStepped:Connect(function()
			local t = pointerTarget
			if not t or not t.Parent or not pointer.Parent then
				return
			end
			local g = t:FindFirstAncestorWhichIsA("ScreenGui")
			if g and pointer.Parent ~= g then
				pointer.Parent = g
			end
			local base = t.AbsolutePosition - (g and g.AbsolutePosition or Vector2.zero)
			local bob = if UI.Motion.reduced then 0 else math.sin(os.clock() * math.pi / 0.6) * 3 + 3
			-- fingertip (top-left of the hand image) rests on the target's lower-right edge, never its centre
			pointer.Position = UDim2.fromOffset(base.X + t.AbsoluteSize.X * 0.78, base.Y + t.AbsoluteSize.Y * 0.72 + bob)
		end)
	end
end

local function readyCradle(s, eggType: string?): number?
	for i = 1, s.cradles.unlocked do
		local slot = s.cradles.slots[i]
		if slot and (eggType == nil or slot.eggType == eggType) then
			local rec = World.cradleRecord(i)
			if rec and rec.ready then
				return i
			end
		end
	end
	return nil
end

-- the cheapest egg's price from the live shop view (the offer flagged `cheapest`, Shop.view): the earn_coins goal
-- ("n / 30"). Before the shop view exists: the lowest-base Tuning row (Shop.families()[1]), never a fixed row key.
local function sproutPrice(s): number
	local shop = s and s.shop
	if type(shop) == "table" and type(shop.offers) == "table" then
		for _, o in shop.offers do
			if type(o) == "table" and o.cheapest == true and type(o.price) == "number" then
				return o.price
			end
		end
	end
	local rows = type(Tuning.SHOP) == "table" and Tuning.SHOP or {}
	local ok, fams = pcall(Shop.families, Tuning)
	local first = ok and type(fams) == "table" and fams[1] or nil
	local d = first and rows[first]
	if type(d) == "table" and type(d.base) == "number" then
		return d.base
	end
	local best: number? = nil
	for _, row in rows do
		if type(row) == "table" and type(row.base) == "number" and (best == nil or row.base < best) then
			best = row.base
		end
	end
	return best or 30
end

-- shop guide (tutorial buy_egg): a "Shop" tag with an arrow over the storefront, or on the safe-area edge pointing
-- toward it when it is off screen (west end of the street). Lives in the prompts layer (viewport coordinates).
-- Hidden within 20 studs of the shop (its prompt takes over), while a dialog is open and while placing.
local guide = { on = false, frame = nil :: Frame?, arrow = nil :: Frame?, conn = nil :: RBXScriptConnection? }
Hud.guide = guide

local function shopPoint(): Vector3?
	-- M14 P5 CM1 r3 (QA Q6 MAJOR 3): the Standard seller's prompt BY ID "shop" (the contract's target: the first egg's
	-- seller), never the first prompt of kind "shop" (that was the Garden Stall's whenever its stand streamed in first)
	local p = Prompts.anchorById("shop")
	if p then
		return p
	end
	local root = workspace:FindFirstChild("HAC_World")
	local shop = root and root:FindFirstChild("Shop")
	if shop and shop:IsA("Model") then
		local ok, cf, size = pcall(shop.GetBoundingBox, shop)
		if ok then
			return cf.Position + Vector3.new(0, size.Y / 2 + 1, 0)
		end
	elseif shop and shop:IsA("BasePart") then
		return shop.Position + Vector3.new(0, shop.Size.Y / 2 + 1, 0)
	end
	return nil
end
Hud.shopPoint = shopPoint -- QA read (HAC_ClientDebug "shopPoint"): the guide arrow's world target

local function stepGuide()
	local f, arrow = guide.frame, guide.arrow
	local cam = workspace.CurrentCamera
	local target = shopPoint()
	local char = Players.LocalPlayer.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	local show = guide.on and target ~= nil and cam ~= nil and not Window.isOpen() and Placement.active == nil
	if show and hrp and (target - hrp.Position).Magnitude < Prompts.CONFIG.FADE_END then
		show = false
	end
	if not (f and arrow) then
		return
	end
	if not show then
		f.Visible = false
		return
	end
	local root = f.Parent :: GuiObject
	local size = root.AbsoluteSize
	local safe = { x = 0, y = 0, w = size.X, h = size.Y }
	if hud and hud.Root.AbsoluteSize.X > 0 then
		local p = hud.Root.AbsolutePosition - root.AbsolutePosition
		safe = { x = p.X, y = p.Y, w = hud.Root.AbsoluteSize.X, h = hud.Root.AbsoluteSize.Y }
	end
	local v = cam:WorldToViewportPoint(target)
	local sc = UI.scale()
	local m = 48 * sc
	local cx, cy = safe.x + safe.w / 2, safe.y + safe.h / 2
	local px, py, ang
	if v.Z > 0 and v.X >= safe.x + m and v.X <= safe.x + safe.w - m and v.Y >= safe.y + m and v.Y <= safe.y + safe.h - m then
		px, py, ang = v.X, v.Y - 28 * sc, 90 -- over the shop, arrow pointing down at it
	else
		local dx, dy = v.X - cx, v.Y - cy
		if v.Z <= 0 then
			dx, dy = -dx, -dy -- behind the camera: the projection is mirrored
		end
		if math.abs(dx) < 1e-3 and math.abs(dy) < 1e-3 then
			dx = -1
		end
		local hw, hh = safe.w / 2 - m, safe.h / 2 - m
		local t = math.min(if dx ~= 0 then hw / math.abs(dx) else math.huge, if dy ~= 0 then hh / math.abs(dy) else math.huge)
		px, py = cx + dx * t, cy + dy * t
		ang = math.deg(math.atan2(dy, dx))
	end
	f.Position = UDim2.fromOffset(math.floor(px + 0.5), math.floor(py + 0.5))
	arrow.Rotation = ang
	f.Visible = true
end

local function setGuide(on: boolean)
	guide.on = on
	if on and not guide.frame then
		local f = UI.new("Frame", { Name = "ShopGuide", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Size = UDim2.fromOffset(96, 56), Visible = false, Parent = Prompts.screenRoot() })
		UI.addScale(f)
		local plate = UI.new("Frame", { Name = "Plate", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.2, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 0), Size = UDim2.fromOffset(84, 26), Parent = f })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 10), Parent = plate })
		local ic = UI.icon("shop", 20)
		ic.Position = UDim2.fromOffset(6, 3)
		ic.Parent = plate
		UI.label("Shop", 15, { Position = UDim2.fromOffset(28, 0), Size = UDim2.fromOffset(52, 26), TextXAlignment = Enum.TextXAlignment.Left, Parent = plate })
		-- the arrow sits under the word: over the shop it points down at it; at the screen edge it turns toward it
		local arrow = UI.new("Frame", { Name = "Arrow", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, 0, 0, 42), Size = UDim2.fromOffset(28, 28), Parent = f })
		local a = UI.icon("arrow_right", 28)
		a.Parent = arrow
		guide.frame, guide.arrow = f, arrow
	end
	if on and not guide.conn then
		guide.conn = RunService.RenderStepped:Connect(stepGuide)
	elseif not on and guide.conn then
		guide.conn:Disconnect()
		guide.conn = nil
		if guide.frame then
			guide.frame.Visible = false
		end
	end
end

-- Tutorial (server steps, docs/ECONOMY_PASS.md): hatch_cottage, place_cottage, hatch_tree, place_tree, earn_coins,
-- buy_egg, warm_egg, done. One coach line per step (verb() turns "Tap" into "Click" with a mouse) and a pointer.
-- No decor step and no decor string. The tray is gone: a stored starter is pointed at through the Inventory button
-- ("Open Inventory") and then its row ("Tap your Cottage"); the waiting egg the same way ("Tap your egg", then the
-- cradle choice). The reveal card's Place still starts placement directly.
-- (Comfort H1 fields: step / stepAt = the tutorial step seen and since when; follow = {uid, goneAt} the first bought egg
-- after `done`; lastText / lastTarget = the last coach line and the target id the hand really points at, for QA)
local hint = { text = nil :: string?, target = nil :: string?, untilAt = 0, step = nil :: string?, stepAt = 0, follow = nil :: any, lastText = "", lastTarget = false :: any }
-- M15 W3: true when the player aims by touch right now (PlaceAim.source: the last pointing device), else mouse or
-- gamepad; picks the placing line's words. (UI.isTouch is false on an emulated phone and on a touch laptop.)
function Hud.touchAim(): boolean
	local PA = optionalModule("PlaceAim")
	if PA and type(PA.source) == "function" then
		local ok, src = pcall(PA.source)
		if ok then
			return src == "touch"
		end
	end
	return UI.isTouch()
end
local function refreshCoach()
	local s = State.state
	if not s then
		return
	end
	local text, target = "", nil
	local wantGuide = false
	local step = s.tutorial.step
	local revealOpen = revealKit and Hud.isOpen(revealKit)
	local a = Placement.active
	local I = Inv()
	local invOpen = I ~= nil and I.isOpen()
	if hint.step ~= step then
		hint.step, hint.stepAt = step, os.clock()
	end
	-- Comfort H1: the HUD "Plot" button counts the Ready eggs (same rule as the world prompt); hidden at 0 / placing
	local pb = el.plotBadge
	if pb then
		local n = if a == nil then World.readyCount() else 0
		World.plotBadge = n
		pb.Root.Visible = n > 0
		if n > 0 and pb.Label.Text ~= tostring(n) then
			pb.Label.Text = tostring(n)
		end
	end
	local follow = hint.follow -- Comfort H1: the first bought egg, followed after `done` until hatched and placed
	if next(hatchHolds) and not revealOpen then
		text = "" -- a hatch is playing: nothing may name the building before its card
	elseif s.tutorial.done then
		if doneShownAt and os.clock() - doneShownAt < 5 then
			text = "City Level " .. State.cityLevel(s).level .. "! Lovely town"
		elseif hint.text and os.clock() < hint.untilAt and not a and not Window.isOpen() then
			text, target = hint.text, hint.target -- a short after-tutorial pointer (e.g. "It's in your Inventory")
		elseif follow then
			-- the server tutorial ends when the bought egg is warmed; the coach keeps going: home, hatch, place
			local fi = nil
			for i = 1, tonumber(s.cradles.unlocked) or 0 do
				local slot = s.cradles.slots[i]
				if follow.uid and type(slot) == "table" and slot.eggUid == follow.uid then
					fi = i
					break
				end
			end
			if revealOpen then
				follow.goneAt = nil
				text, target = "Tap Place", "reveal_place"
			elseif fi then
				follow.goneAt = nil
				local rec = World.cradleRecord(fi)
				local d = Prompts.distance("cradle" .. fi)
				local home = World.plotAtCharacter() == World.ownPlot() or (d ~= nil and d <= 24)
				local ready = rec ~= nil and rec.ready == true
				if home and ready and UI.findTarget("hatch" .. fi) then
					text, target = "Tap Hatch!", "hatch" .. fi
				elseif home and (ready or rec == nil) then
					text = "Egg ready! Walk to your cradles"
				elseif home then
					text = "Your egg hatches in " .. UI.mmss(rec.remaining or 0)
				elseif Hud.visitOpen() then
					text, target = "Tap Home", "visit_home"
				else
					text = if ready then "Egg ready! Tap My Plot" else "Hatch it at home: tap My Plot"
					target = "my_plot"
				end
			elseif a then
				follow.goneAt = nil
				target = "place"
			elseif not Window.isOpen() then
				-- hatched and placed (or stored): after a short settle, ONE pointer at Goals (N14), then the coach rests
				follow.goneAt = follow.goneAt or os.clock()
				if os.clock() - follow.goneAt > 1.5 then
					hint.follow = nil
					-- M10 A22: only when the board holds a goal; otherwise onState says it when the first one arrives
					if Hud.goalCount(s) > 0 then
						Hud.hint("New goals! Tap Goals to see them", "wishes", 6)
					end
				end
			end
		end
	elseif revealOpen then
		text, target = "Tap Place", "reveal_place"
	elseif a then
		-- M15 W3: third-person placing. Mouse: the ghost follows the pointer, a click (or Place) puts it down. Touch: the
		-- ghost sits ahead of the avatar, a tap on the ground moves it, the Place button puts it down. In the Top view
		-- the old words still fit (one finger drags it there).
		if Placement.plotView == true then
			text = if step == "place_cottage" then "Drag, then tap Place" else "Put it by the house"
		elseif Hud.touchAim() then
			text = if step == "place_cottage" then "Tap a spot on your land, then tap Place" else "Put it by the house, then tap Place"
		else
			text = if step == "place_cottage" then "Point at your land, then click to place" else "Put it by the house, then click"
		end
		target = "place"
	elseif step == "hatch_cottage" or step == "hatch_tree" then
		local eggType = if step == "hatch_cottage" then "starter_cozy" else "starter_sprout"
		local i = readyCradle(s, eggType) or (if step == "hatch_tree" then readyCradle(s, "starter_market") else nil) -- M13 B40 (D7)
		if i and UI.findTarget("hatch" .. i) then
			text, target = "Tap Hatch!", "hatch" .. i
		elseif i then
			text = "Walk to your cradles" -- the Hatch prompt shows within 16 studs
		else
			-- (hatch_cottage: the egg is ready at once; this only shows for the first second after joining)
			text = if step == "hatch_tree" then "Your egg is warming" else "" -- M13 B40 (D7): the oak or the bakery egg
		end
	elseif step == "place_cottage" or step == "place_tree" then
		-- the card's Place starts placement directly; this only shows when that placement was cancelled
		local id = if step == "place_cottage" then "cozy_cottage" elseif (s.storage or {}).corner_bakery then "corner_bakery" else "oak_tree" -- M13 B40 (D7)
		if invOpen then
			text, target = "Tap your " .. (SHORT[id] or id), "inv_" .. id
			pcall(I.ensureVisible, id) -- the pointed-at row must be on screen
		else
			text, target = "Open Inventory", "inventory"
		end
	elseif step == "earn_coins" then
		local need = sproutPrice(s)
		-- Comfort H1: the coin wait can be spent walking to the Shop. Every other 4 s the line says where it is (hand on
		-- Visit, shop arrow on). While the level-up banner is docked top-left over the wallet, the coach's attention moves
		-- to Visit (below the banner) instead of pointing under it. At the Shop only the count shows.
		local banner = Hud.bannerFrame
		local bannerUp = banner ~= nil and banner.Parent ~= nil
		local atShop = UI.findTarget("shop") ~= nil or ShopPanel.isOpen()
		if Hud.visitOpen() then
			text, target = "Tap Shop", "visit_shop"
		elseif not atShop and (bannerUp or math.floor((os.clock() - (hint.stepAt or 0)) / 4) % 2 == 1) then
			text, target = "Shop is west: walk there or tap Visit", "visit"
			wantGuide = true
		else
			text, target = "Your town earns coins: " .. UI.shortNumber(math.min(tonumber(s.coins) or 0, need)) .. " / " .. UI.priceNumber(need), "wallet" -- M13 B41 (D11)
			wantGuide = not atShop
		end
	elseif step == "buy_egg" then
		-- M12 B34: the first egg's seller = the cheapest row's vendor (Standard Eggs); any other seller's panel (Premium
		-- Eggs, M11 Santa) is closed first: never point at a row that is not the first egg
		local firstSeller = nil
		for _, o in (type(s.shop) == "table" and type(s.shop.offers) == "table" and s.shop.offers) or {} do
			if type(o) == "table" and o.cheapest then
				firstSeller = o.vendor
			end
		end
		if ShopPanel.isOpen() and ShopPanel.vendor() ~= firstSeller then
			text, target = if ShopPanel.vendor() == "santa" then "Close Santa's shop" else "Close the shop", "close_" .. tostring(ShopPanel.title())
		elseif ShopPanel.isOpen() then
			-- ShopPanel tags the cheapest row's Buy box "shop_buy_Green" (old name) and its button "shop_buy_cheapest"
			text, target = "Tap Buy", if UI.findTarget("shop_buy_Green") then "shop_buy_Green" else "shop_buy_cheapest"
		elseif UI.findTarget("shop") then
			text, target = "Tap Shop", "shop"
		elseif Hud.visitOpen() then
			text, target = "Tap Shop", "visit_shop"
		else
			text, target = "Walk west to the Shop, or tap Visit", "visit"
			wantGuide = true
		end
	elseif step == "warm_egg" then
		local eggs = if I then I.eggsWaiting(s) else #(s.shelf or {})
		if ShopPanel.isOpen() then
			-- the shop's scrim covers the Inventory button: point at the shop's own Close (then "Open Inventory")
			text, target = "Close the Shop", "close_" .. tostring(ShopPanel.title()) -- M12 B34: the open seller's title
		elseif invOpen then -- M12 B36: one tap on the egg warms it (the nest chooser is gone)
			text, target = "Tap your egg", "inv_egg"
		elseif eggs > 0 then
			text, target = "Open Inventory", "inventory"
		end
	end
	-- fix pass B (QA-B bug 9): while the level-up banner sits on the Visit button the line does not name it (the hand
	-- already waits for the banner, below): walking is the step that is not covered
	if target == "visit" and Hud.bannerFrame and Hud.bannerFrame.Parent then
		local vt = UI.findTarget("visit")
		local bf = Hud.bannerFrame :: GuiObject
		if vt and vt.AbsolutePosition.X < bf.AbsolutePosition.X + bf.AbsoluteSize.X and bf.AbsolutePosition.X < vt.AbsolutePosition.X + vt.AbsoluteSize.X
			and vt.AbsolutePosition.Y < bf.AbsolutePosition.Y + bf.AbsoluteSize.Y and bf.AbsolutePosition.Y < vt.AbsolutePosition.Y + vt.AbsoluteSize.Y then
			text = if step == "earn_coins" then "Shop is west: walk there" else "Walk west to the Shop"
		end
	end
	-- "Tap" / "tap" anywhere in the line follow the device ("Click" / "click" with a mouse), not only a leading "Tap"
	local v = UI.verb()
	coachText = (string.gsub((string.gsub(verb(text), "Tap ", v .. " ")), "tap ", string.lower(v) .. " "))
	refreshCoachLine()
	local t = if target then UI.findTarget(target) else nil
	-- Comfort H1: the hand never points at a control an open window covers (only at one inside the modal layer)
	if t and Window.isOpen() and not (modal and t:IsDescendantOf(modal.Root)) then
		t = nil
	end
	-- nor at a row its scrolling list has clipped away (the hand used to float over the shop's Close X)
	local sf = t and t:FindFirstAncestorWhichIsA("ScrollingFrame")
	if t and sf then
		local c = t.AbsolutePosition + t.AbsoluteSize / 2
		local p, z = sf.AbsolutePosition, sf.AbsoluteSize
		if c.X < p.X or c.Y < p.Y or c.X > p.X + z.X or c.Y > p.Y + z.Y then
			t = nil
		end
	end
	-- nor at something the level-up banner (top-left, M2) sits on: the hand waits for the banner to go (1 Hz re-check)
	local banner = Hud.bannerFrame
	if t and banner and banner.Parent then
		local ap, as = t.AbsolutePosition, t.AbsoluteSize
		local bp, bs = banner.AbsolutePosition, banner.AbsoluteSize
		if ap.X < bp.X + bs.X and bp.X < ap.X + as.X and ap.Y < bp.Y + bs.Y and bp.Y < ap.Y + as.Y then
			t = nil
		end
	end
	hint.lastText, hint.lastTarget = coachText, if t then target else false
	setPointer(t)
	setGuide(wantGuide)
	refreshCoachLine() -- fix 2 (A04-1): re-place the line now that the hand's target is known
end
Hud.refreshCoach = refreshCoach

-- Comfort H1 QA (Studio debug "promptInfo" -> .hatchFlow): World.promptInfo + the last coach line and its target id
Prompts.extraInfo = function()
	local info = World.promptInfo()
	info.coach = { text = hint.lastText or "", target = hint.lastTarget or false }
	return info
end

-- a short pointer + coach line after the tutorial (e.g. Store on a reveal card: "It's in your Inventory")
function Hud.hint(text: string, target: string?, seconds: number?)
	hint.text, hint.target, hint.untilAt = text, target, os.clock() + (seconds or 4)
	Hud.hintUntil = hint.untilAt -- M14 R1 round 2: read by Hud.coachSlotFree
	task.defer(refreshCoach)
	task.delay((seconds or 4) + 0.05, refreshCoach)
end

-- visits + reactions + guestbook ----------------------------------------------------------------------------
-- Same-server visits only. No chat, no free text: the only words are preset (button words, display names that
-- Roblox already shows over avatars). The server moves the character (Visit action) and refuses any build action
-- that names another plot; here the build controls are hidden while the character stands on another plot.
-- Visit targets: "home", "shop", "plaza" (places; E5 moves the character there) or another player's UserId (any id
-- sign: Studio Local Server ids are negative). A refused place target (server not updated yet) only toasts.
Hud.visiting = nil :: any -- {plot, ownerId, name} while on someone else's plot
local visitKit, guestKit = nil, nil
local guestSeen = nil

local function ownerName(ownerId: any): string?
	if type(ownerId) ~= "number" or ownerId == 0 then
		return nil
	end
	local p = Players:GetPlayerByUserId(ownerId)
	return p and p.DisplayName or nil
end

-- the plot a player owns (any id sign), or nil
local function plotOfUser(userId: number): Model?
	local root = workspace:FindFirstChild("HAC_World")
	local plots = root and root:FindFirstChild("Plots")
	if plots then
		for _, p in plots:GetChildren() do
			if p:GetAttribute("OwnerUserId") == userId then
				return p :: Model
			end
		end
	end
	return nil
end

-- Rows: Home (when not on the own plot), the places Shop and Plaza, then other players' plots in this server
-- ("Plot n · DisplayName", sorted by plot number). opts.preview = n adds n FAKE player rows for layout checks; they
-- are labelled "(preview)" and only toast when tapped.
function Hud.visitTargets(opts: any?): { any }
	local list = {}
	local me = Players.LocalPlayer
	local own = World.ownPlot()
	if own and World.plotAtCharacter() ~= own then
		table.insert(list, { target = "home", name = "Home", icon = "home", family = "cyan", tag = "visit_home" })
	end
	table.insert(list, { target = "shop", name = "Shop", icon = "shop", family = "pink", tag = "visit_shop", place = true })
	table.insert(list, { target = "plaza", name = "Plaza", icon = "trophy", family = "amber", tag = "visit_plaza", place = true })
	if HAC:GetAttribute("Event_snowfall") == true then
		-- M11 (B11): Santa stands by the Egg Shop only while it snows
		table.insert(list, { target = "santa", name = "Santa", icon = "egg", family = "pink", tag = "visit_santa", place = true })
	end
	local rows = {}
	for _, p in Players:GetPlayers() do
		local plot = if p ~= me then plotOfUser(p.UserId) else nil
		if plot then
			local n = plot:GetAttribute("PlotNumber") or tonumber(string.match(plot.Name, "%d+")) or 0
			table.insert(rows, { target = p.UserId, n = n, name = `Plot {n} \u{00B7} {World.shortName(p.DisplayName)}`, icon = "friend", family = "green" })
		end
	end
	local fakes = opts and tonumber(opts.preview) or 0
	for i = 1, math.clamp(fakes, 0, 6) do
		table.insert(rows, { target = "preview", n = 6 + i, name = `Plot {i} \u{00B7} Preview {i} (preview)`, icon = "friend", family = "slate", fake = true })
	end
	table.sort(rows, function(a, b)
		return a.n < b.n
	end)
	for _, r in rows do
		table.insert(list, r)
	end
	return list
end

function Hud.goVisit(target: any)
	if target == "preview" then
		Hud.toast("Preview row: not a real player", 2)
		return { ok = false, err = "preview" }
	end
	Placement.select(nil)
	Placement.cancel(true)
	Placement.togglePlotView(false)
	local reply = State.request("Visit", { target = target }, "visit")
	Hud.lastVisitReply = reply
	if reply.ok then
		-- the server has moved the character: let the move replicate, then aim the camera the way the character faces
		-- (needed on the rotated bottom row)
		if World.cameraBehindCharacter then
			task.delay(0.15, World.cameraBehindCharacter)
		end
		-- M14 T1: any open panel closes on a successful trip (Visit, Shop, Garden Stall, Inventory, Rebirth, Book, Goals,
		-- Settings, Guests, land: all are the one Window modal opened through Hud.openModal; a refusal leaves it open).
		-- Not a hatch reveal card: it holds the HUD and has its own close path (the tutorial one has no scrim close).
		if Window.isOpen() and not Hud.revealHudHold then
			Hud.closeModal()
		end
	elseif (target == "shop" or target == "plaza") and reply.err == "bad_target" then
		Hud.toast("Can't go there yet. Walk there", 3, "error")
	else
		Hud.toastReply(reply, 3)
	end
	return reply
end

-- M14 T1: the "My Plot" button's whole action (HAC_ClientDebug "myPlot" calls this same function). On the own plot it
-- opens / closes the Plot view as before; anywhere else (street, Shop, Plaza, another plot) it goes home through Visit
-- (the server moves the avatar to the porch landing point). Every refusal ends with walking on (goVisit turns the
-- Plot view off first) and the reply's words as a toast (no plot yet / no character: "Can't go there now";
-- profile not loaded: "Loading..."; too_fast is resent once by State; a second tap while one is on its way is silent).
-- Returns {ok, err, view} for QA.
function Hud.myPlot(): any
	local own = World.ownPlot()
	local char = Players.LocalPlayer.Character
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if own and hum and hum.Health > 0 and World.plotAtCharacter() == own then
		Placement.togglePlotView()
		return { ok = true, view = Placement.plotView == true }
	end
	local reply = Hud.goVisit("home")
	return { ok = reply.ok, err = reply.err, view = Placement.plotView == true }
end

function Hud.visitOpen(): boolean
	return visitKit ~= nil and Hud.isOpen(visitKit)
end

function Hud.openVisit(opts: any?)
	local portrait = UI.isPortrait()
	local list = Hud.visitTargets(opts)
	local reopen = Hud.visitOpen() -- a rebuild in place: the new kit replaces the open one (Window.open closes it)
	if visitKit then
		local old = visitKit.Root
		if reopen then
			task.delay(0.4, function()
				old:Destroy() -- after its close tween, as the land dialog does
			end)
		else
			old:Destroy()
		end
	end
	local players = 0
	for _, e in list do
		if not (e.place or e.target == "home") then
			players += 1
		end
	end
	local cells = #list + (if players == 0 then 1 else 0)
	local cols = if portrait then 1 else 2
	local rows = math.ceil(cells / cols)
	local w = if portrait then 330 else 620
	local h = 120 + rows * 71
	visitKit = modalKit("Visit", w, h)
	visitKit.setOffset(modalOffset(h))
	local panel = panelWithClose(visitKit, "Visit", "green", w, h)
	local grid = UI.new("Frame", { Name = "Places", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = panel.Body })
	UI.new("UIGridLayout", { CellSize = UDim2.fromOffset(270, 59), CellPadding = UDim2.fromOffset(12, 12), SortOrder = Enum.SortOrder.LayoutOrder, Parent = grid })
	for i, e in list do
		local holder = UI.new("Frame", { Name = "Go_" .. tostring(e.target) .. (if e.fake then "_" .. i else ""), BackgroundTransparency = 1, LayoutOrder = i, Parent = grid })
		-- names are already cut by characters (World.shortName, ellipsis only past 20); never cut by bytes here
		local b = Pack.Button.new({ text = e.name, variant = "sm", family = e.family or "green", width = 270, icon = UI.ICON[e.icon], parent = holder,
			onClick = UI.debounce(function()
				task.spawn(Hud.goVisit, e.target)
			end, 0.6) })
		b.Root.Name = "GoBtn"
		UI.guardImage(b.Face:FindFirstChild("Icon"), e.icon)
		if e.tag then
			UI.tagTarget(b.Root, e.tag)
		end
	end
	if players == 0 then
		local l = UI.label("No neighbours yet. They appear here when they join.", 14, { Name = "Empty", LayoutOrder = 99, TextWrapped = true, Parent = grid })
		l.TextXAlignment = Enum.TextXAlignment.Left
	end
	Hud.openModal(visitKit, { scrim = true, closeOnScrim = true, animate = not (UI.Motion.reduced or reopen) })
end

local function refreshGuestbook(s)
	if not guestKit or not s then
		return
	end
	for kind, label in guestKit.counts do
		label.Text = tostring(s.guestbook[kind] or 0)
	end
end

function Hud.openGuestbook()
	if not guestKit then
		local w, h = 380, 270
		guestKit = modalKit("Guestbook", w, h)
		guestKit.setOffset(modalOffset(h))
		local panel = panelWithClose(guestKit, "Guests", "pink", w, h)
		local grid = UI.new("Frame", { Name = "Counts", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = panel.Body })
		UI.new("UIGridLayout", { CellSize = UDim2.fromOffset(140, 66), CellPadding = UDim2.fromOffset(10, 10), SortOrder = Enum.SortOrder.LayoutOrder, Parent = grid })
		guestKit.counts = {}
		for i, kind in World.REACT_ORDER do
			local meta = World.REACT[kind]
			local cell = UI.new("Frame", { Name = "Count_" .. kind, BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.35, LayoutOrder = i, Parent = grid })
			UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = cell })
			local ic = UI.icon(meta.icon, 44)
			ic.Position = UDim2.fromOffset(8, 13)
			ic.Parent = cell
			UI.label(meta.word, 15, { Position = UDim2.fromOffset(58, 8), Size = UDim2.fromOffset(78, 22), TextXAlignment = Enum.TextXAlignment.Left, Parent = cell })
			guestKit.counts[kind] = UI.label("0", 24, { Name = "N", Position = UDim2.fromOffset(58, 32), Size = UDim2.fromOffset(78, 30), TextXAlignment = Enum.TextXAlignment.Left, Parent = cell })
		end
	end
	local s = State.state
	refreshGuestbook(s)
	if s then
		local total = 0
		for _, n in s.guestbook do
			total += n
		end
		guestSeen = total
		el.guestBadge.Root.Visible = false
	end
	Hud.openModal(guestKit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
end

local function refreshGuestBadge(s)
	local total = 0
	for _, n in s.guestbook or {} do
		total += n
	end
	if guestSeen == nil then
		guestSeen = total
	end
	local fresh = total - guestSeen
	el.guestBadge.Root.Visible = fresh > 0
	el.guestBadge.Label.Text = tostring(fresh)
	if guestKit and Hud.isOpen(guestKit) then
		refreshGuestbook(s)
		guestSeen = total
		el.guestBadge.Root.Visible = false
	end
end

-- one tap = React (guestbook + emote for the plot's owner, a real player in this server)
Hud.reactLog = {}
local function react(kind: string)
	local v = Hud.visiting
	if not v or not v.canReact then
		return
	end
	local reply = State.request("React", { targetUserId = v.ownerId, kind = kind }, "react")
	table.insert(Hud.reactLog, { kind = kind, ok = reply.ok, err = reply.err })
	if not reply.ok then
		Hud.toastReply(reply, 2)
		return
	end
end

local function buildReactBar()
	local f = UI.new("Frame", { Name = "ReactBar", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -8), Size = UDim2.fromOffset(640, 59), Visible = false, Parent = hud.Root })
	UI.addScale(f)
	UI.new("UIGridLayout", { CellSize = UDim2.fromOffset(116, 59), CellPadding = UDim2.fromOffset(8, 8), HorizontalAlignment = Enum.HorizontalAlignment.Center, VerticalAlignment = Enum.VerticalAlignment.Bottom, SortOrder = Enum.SortOrder.LayoutOrder, Parent = f })
	local title = UI.label("Visiting", 16, { Name = "Where", AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -6), Size = UDim2.fromOffset(360, 22), Parent = nil })
	local buttons = {}
	for i, kind in World.REACT_ORDER do
		local meta = World.REACT[kind]
		local holder = UI.new("Frame", { Name = "React_" .. kind, BackgroundTransparency = 1, LayoutOrder = i, Parent = f })
		local b = Pack.Button.new({ text = meta.word, variant = "sm", family = ({ wave = "cyan", cozy = "amber", wow = "violet", love = "pink" })[kind], width = 116, icon = UI.ICON[meta.icon], parent = holder,
			onClick = UI.debounce(function()
				task.spawn(react, kind)
			end, 0.5) })
		b.Root.Name = "ReactBtn"
		UI.guardImage(b.Face:FindFirstChild("Icon"), meta.icon)
		buttons[kind] = holder
	end
	local homeHolder = UI.new("Frame", { Name = "Home", BackgroundTransparency = 1, LayoutOrder = 10, Parent = f })
	local home = Pack.Button.new({ text = "Home", variant = "sm", family = "green", width = 116, icon = UI.ICON.home, parent = homeHolder,
		onClick = UI.debounce(function()
			task.spawn(Hud.goVisit, "home")
		end, 0.6) })
	home.Root.Name = "HomeBtn"
	UI.guardImage(home.Face:FindFirstChild("Icon"), "home")
	-- "Visiting <name>" sits above the bar (outside the grid)
	local where = UI.new("Frame", { Name = "WhereHolder", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 0, -4), Size = UDim2.fromOffset(360, 26), Visible = false, Parent = hud.Root })
	title.Parent = where
	title.Position = UDim2.fromScale(0.5, 1)
	UI.addScale(where)
	el.reactBar, el.reactButtons, el.reactWhere, el.reactWhereLabel = f, buttons, where, title
end

local function placeWhere()
	local f, w = el.reactBar, el.reactWhere
	-- keep the caption just above the bar (its top edge moves with orientation)
	local sc = UI.scale()
	w.Position = UDim2.new(0.5, 0, f.Position.Y.Scale, f.Position.Y.Offset - f.Size.Y.Offset * sc - 4)
end

local function setVisiting(v: any)
	local was = Hud.visiting
	Hud.visiting = v
	Placement.blocked = v ~= nil
	if v and not was then
		Placement.select(nil)
		Placement.cancel(true)
		Placement.togglePlotView(false)
	end
	el.reactBar.Visible = v ~= nil
	el.reactWhere.Visible = v ~= nil
	Prompts.setSuppressed("visiting", v ~= nil) -- nothing interactive on someone else's plot
	if v then
		el.reactWhereLabel.Text = if v.name then "Visiting " .. v.name else "Visiting"
		for _, holder in el.reactButtons do
			holder.Visible = v.canReact
		end
		placeWhere()
	end
	Hud.relayout()
	Hud.refreshVisibilityExternal()
end

local function checkVisiting()
	local plot = World.plotAtCharacter()
	local own = World.ownPlot()
	if not plot or plot == own then
		if Hud.visiting then
			setVisiting(nil)
		end
		return
	end
	local ownerId = plot:GetAttribute("OwnerUserId") or 0
	local name = ownerName(ownerId)
	local v = Hud.visiting
	if v and v.plot == plot and v.ownerId == ownerId and v.name == name then
		return
	end
	setVisiting({ plot = plot, ownerId = ownerId, name = name, canReact = name ~= nil })
end
Hud.checkVisiting = checkVisiting

-- land confirm dialog (docs/THEMES_PASS.md section 5) ------------------------------------------------------------
-- Hud.confirmLand(offer?) is opened ONLY by T2's "Expand" prompt (LandView) or the Studio hook; never by itself.
-- offer (all optional, guarded): {level = next land level, price, nonce, cells | cellsGained | gain | area,
-- bounds = {x0, x1, z0, z1} after, fromBounds = before, maxed}. A nil offer asks LandView.offer(). The dialog shows
-- the area gained ("+16 cells") and the new size, the price, the wallet, Buy (green, coin icon) or a flat "Buy" with
-- the reason ("Need 120 more coins, about 3 min"), and Cancel. Buy sends LandView.buy(nonce) ONCE (the button turns
-- into "Buying" until the reply), then shows the result in the dialog (and a toast). Closing never buys.
local landKit = nil
local land = { pending = false, offer = nil :: any, result = nil :: string?, opened = 0, sent = 0 }
Hud.land = land

local function boundsOf(level: number?): { number }?
	local L = level and Tuning.LAND and Tuning.LAND[level]
	return if type(L) == "table" and type(L.bounds) == "table" then L.bounds else nil
end

local function cellsIn(b: any): number?
	if type(b) ~= "table" or #b < 4 then
		return nil
	end
	return (b[2] - b[1] + 1) * (b[4] - b[3] + 1)
end

-- normalised offer: {level, price, nonce, cells, w, d, maxed}
local function landOffer(offer: any?): any?
	if offer == nil then
		local LV = optionalModule("LandView")
		if LV and type(LV.offer) == "function" then
			local ok, o = pcall(LV.offer)
			offer = if ok then o else nil
		end
	end
	if type(offer) ~= "table" then
		return nil
	end
	local s = State.state
	local cur = s and type(s.land) == "table" and tonumber(s.land.level) or 1
	local o = {
		level = tonumber(offer.level or offer.nextLevel) or (cur + 1),
		price = tonumber(offer.price),
		nonce = offer.nonce,
		-- T2's LandView.offer(): {level?, price?, gain, coins, canBuy, reason?, ...}; no level = fully expanded
		maxed = offer.maxed == true or offer.done == true or offer.reason == "max_level"
			or (offer.level == nil and offer.nextLevel == nil and offer.gain ~= nil),
		raw = offer,
	}
	local after = offer.bounds or boundsOf(o.level)
	local before = offer.fromBounds or boundsOf(o.level - 1)
	o.cells = tonumber(offer.cells or offer.cellsGained or offer.gain or offer.area or offer.addedCells)
	if not o.cells and cellsIn(after) and cellsIn(before) then
		o.cells = (cellsIn(after) :: number) - (cellsIn(before) :: number)
	end
	if type(after) == "table" and #after >= 4 then
		o.w, o.d = after[2] - after[1] + 1, after[4] - after[3] + 1
	end
	if not o.price then
		local L = Tuning.LAND and Tuning.LAND[o.level]
		o.price = L and tonumber(L.price) or nil
	end
	return o
end

-- why Buy is greyed (nil = it can be sent): State.reasonFor's words, the same a server refusal shows ("Need 94 more
-- coins, about 3 min"; hours / days past 90 min). comfort M2: replaces the dialog's own copy of those words.
function Hud.landReason(o: any): string?
	if land.pending then
		return "Buying..."
	end
	if not (o and o.price) then
		return "Not for sale right now"
	end
	local _, words = State.reasonFor("BuyLand", { state = State.state, offer = { level = o.level, price = o.price, maxed = o.maxed }, key = "land" })
	return words
end

-- (re)fills the dialog in place; a new kit only when there is none yet or the phone turned (never while it is open,
-- so Window never holds a destroyed kit)
local function buildLand()
	local o = land.offer
	local s = State.state
	local portrait = UI.isPortrait()
	-- QA 22 bug 8: tall enough for its rows (gain 40 + chips 74 + status 40 + buttons 59 + 3 x 6 gaps = 231 px, plus
	-- the panel body's 20 px top padding; the body is h - 74), and no taller, so it still fits a 390 px landscape phone
	local w, h = if portrait then 340 else 440, if portrait then 380 else 330
	if not landKit or (landKit.portrait ~= portrait and not Hud.isOpen(landKit)) then
		if landKit then
			landKit.Root:Destroy()
		end
		local kit = modalKit("LandConfirm", w, h)
		kit.portrait = portrait
		kit.setOffset(modalOffset(h))
		kit.panel = panelWithClose(kit, "More land", "green", w, h)
		landKit = kit
	end
	local kit = landKit
	local panel = kit.panel
	local body = panel.Body
	for _, c in body:GetChildren() do
		if c:IsA("GuiObject") or c:IsA("UIListLayout") then
			c:Destroy()
		end
	end
	w = if kit.portrait then 340 else 440
	UI.new("UIListLayout", { Padding = UDim.new(0, 6), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder, Parent = body })
	local bodyW = panel.BodyWidth or (w - 40)
	-- area gained, in words and numbers
	local gain = UI.new("Frame", { Name = "Gain", BackgroundTransparency = 1, Size = UDim2.fromOffset(bodyW, 40), LayoutOrder = 1, Parent = body })
	local gi = UI.icon("home", 34)
	gi.Position = UDim2.fromOffset(0, 3)
	gi.Parent = gain
	local gainText = if o.cells then "+" .. o.cells .. " cells" else "More room to build"
	if o.w and o.d then
		gainText ..= "  (" .. o.w .. " x " .. o.d .. ")"
	end
	local gl = UI.label(gainText, 24, { Name = "Cells", Position = UDim2.fromOffset(42, 0), Size = UDim2.fromOffset(bodyW - 42, 40), TextXAlignment = Enum.TextXAlignment.Left, Parent = gain })
	fitOneLine(gl, bodyW - 42, 16)
	-- price and wallet chips
	local chips = UI.new("Frame", { Name = "Money", BackgroundTransparency = 1, Size = UDim2.fromOffset(bodyW, 74), LayoutOrder = 2, Parent = body })
	local cw = math.floor((bodyW - 12) / 2)
	for i, pair in { { "Price", o.price or 0, "PriceChip" }, { "You have", tonumber(s and s.coins) or 0, "WalletChip" } } do
		local col = UI.new("Frame", { Name = pair[3], BackgroundTransparency = 1, Position = UDim2.fromOffset((i - 1) * (cw + 12), 0), Size = UDim2.fromOffset(cw, 74), Parent = chips })
		UI.label(pair[1], 14, { Size = UDim2.fromOffset(cw, 18), Parent = col })
		local c = Pack.Chip.new({ text = UI.shortNumber(pair[2], i == 1), icon = UI.ICON.coin, variant = "sm", family = "amber", static = true, shine = false, color = Color3.new(1, 1, 1), width = math.min(cw, 150), parent = col })
		c.Root.AnchorPoint = Vector2.new(0.5, 0)
		c.Root.Position = UDim2.new(0.5, 0, 0, 20)
		UI.guardImage(c.Face:FindFirstChild("Icon"), "coin")
	end
	-- reason / result line
	local short = if land.pending then nil else Hud.landReason(o)
	local status = land.result or short or ("Buy " .. (if o.cells then o.cells .. " more cells" else "more land") .. "?")
	local st = UI.label(status, 15, { Name = "Status", Size = UDim2.fromOffset(bodyW, 40), TextWrapped = true, LayoutOrder = 3, Parent = body })
	if land.result then
		st.TextColor3 = Color3.fromRGB(255, 236, 160)
	end
	-- buttons
	local row = UI.new("Frame", { Name = "Buttons", BackgroundTransparency = 1, Size = UDim2.fromOffset(bodyW, 59), LayoutOrder = 4, Parent = body })
	local cancel = Pack.Button.new({ text = if land.done then "Close" else "Cancel", variant = "sm", family = "slate", width = 120, parent = row, onClick = UI.debounce(function()
		Hud.closeModal()
	end) })
	cancel.Root.Name = "CancelBtn"
	if not land.done then
		local can = o.price ~= nil and short == nil and not land.pending
		local buy = Pack.Button.new({ text = if land.pending then "Buying" else "Buy", variant = "sm", family = if can then "green" else "slate", width = 140, disabled = not can, icon = if can then UI.ICON.coin else nil, parent = row,
			onClick = if can then UI.debounce(function()
				task.spawn(Hud.buyLand)
			end, 0.8) else nil })
		buy.Root.Name = if can then "BuyOn" else "BuyOff"
		buy.Root.AnchorPoint = Vector2.new(1, 0)
		buy.Root.Position = UDim2.new(1, 0, 0, 0)
		if can then
			UI.guardImage(buy.Face:FindFirstChild("Icon"), "coin")
			UI.tagTarget(buy.Root, "land_buy")
		else
			-- comfort M2 (R4): a tap on the greyed Buy says why instead of doing nothing
			local why = UI.new("TextButton", { Name = "WhyTap", Text = "", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 40, Parent = buy.Root })
			why.MouseButton1Click:Connect(UI.debounce(function()
				local words = Hud.landReason(land.offer) or "One moment"
				Hud.lastGreyWords = words
				Hud.toast(words, 3, if land.pending then "info" else "error")
			end, 0.3))
		end
	end
	land.status = status
	land.layoutKey = Hud.landKey(o, short)
	return kit
end

-- fix pass B (QA-B bug 3): what the land dialog's layout depends on (not the coins)
function Hud.landKey(o: any, short: string?): string
	local s = State.state
	local can = o.price ~= nil and short == nil and not land.pending
	return table.concat({ tostring(can), tostring(s and type(s.land) == "table" and s.land.level), tostring(land.done), tostring(land.result),
		tostring(UI.isPortrait()), tostring(o.level), tostring(o.price), tostring(land.pending) }, "|")
end

-- a state push while the dialog is open: the wallet chip and the status line change in place; a rebuild only when the
-- layout changes (Buy turns on / off, a result, the land level, the phone turning). Was a full rebuild per push
-- (98 GUI instances per 5 s, 27-29 ms frames).
function Hud.landRefresh()
	local o, kit = land.offer, landKit
	if not (o and kit and kit.panel) then
		return
	end
	local short = if land.pending then nil else Hud.landReason(o)
	local body = kit.panel.Body
	local st = body:FindFirstChild("Status")
	local wallet = body:FindFirstChild("WalletChip", true)
	local lbl = wallet and wallet:FindFirstChild("Label", true)
	if Hud.landKey(o, short) ~= land.layoutKey or not (st and st:IsA("TextLabel") and lbl and lbl:IsA("TextLabel")) then
		buildLand()
		return
	end
	local s = State.state
	local status = land.result or short or ("Buy " .. (if o.cells then o.cells .. " more cells" else "more land") .. "?")
	if st.Text ~= status then
		st.Text = status
	end
	local coins = UI.shortNumber(tonumber(s and s.coins) or 0)
	if lbl.Text ~= coins then
		lbl.Text = coins
	end
	land.status = status
end

-- sends the purchase once through T2's LandView.buy(nonce); the reply (table {ok, err} or boolean) or the land level
-- rising in state decides the result
function Hud.buyLand()
	local o = land.offer
	if land.pending or not o or land.done then
		return
	end
	local LV = optionalModule("LandView")
	if not (LV and type(LV.buy) == "function") then
		land.result = State.message({ ok = false, err = "error" }) -- fix pass B: no bare "Try again"
		buildLand()
		return
	end
	land.pending = true
	land.sent += 1
	if landKit and Hud.isOpen(landKit) then
		buildLand()
	end
	local before = State.state and type(State.state.land) == "table" and tonumber(State.state.land.level) or nil
	local ok, r = pcall(LV.buy, o.nonce)
	land.pending = false
	local s = State.state
	local after = s and type(s.land) == "table" and tonumber(s.land.level) or nil
	local good = (ok and (r == true or (type(r) == "table" and r.ok == true))) or (before ~= nil and after ~= nil and after > before)
	land.lastReply = if ok then r else { ok = false, err = tostring(r) }
	if good then
		land.done = true
		land.result = "Your plot grew! " .. (if o.cells then "+" .. o.cells .. " cells" else "")
		sfx("wish_claim")
		Hud.toast(if o.cells then "+" .. o.cells .. " cells! Your plot grew" else "Your plot grew!", 3, "reward")
	else
		local err = if ok and type(r) == "table" then r.err else nil
		-- price_changed carries the server price in result = {price, level} (docs/CITY_LEVEL.md section 5)
		local newPrice = type(r) == "table" and (tonumber(r.price) or (type(r.result) == "table" and tonumber(r.result.price))) or nil
		if err == "price_changed" and newPrice then
			land.result = "Price is now " .. UI.priceNumber(newPrice) .. ". Tap Buy again" -- M13 B41 (D11)
		elseif err == "price_changed" then
			land.result = "Price changed. Check it and tap Buy again"
		else
			land.result = (type(r) == "table" and type(r.friendly) == "string" and r.friendly) or (type(r) == "table" and State.message(r)) or State.friendly(err or "network")
		end
		-- a fresh offer (new price / nonce) for a second try
		local fresh = landOffer(nil)
		if fresh and not fresh.maxed then
			fresh.nonce = State.newNonce() -- fix pass B: "<seq>:<guid>"
			land.offer = fresh
		end
	end
	if landKit and Hud.isOpen(landKit) then
		buildLand()
	end
end

function Hud.confirmLand(offer: any?): boolean
	if land.pending then
		return false
	end
	local o = landOffer(offer)
	if not o then
		Hud.toast(State.message({ ok = false, err = "error" }) or State.FALLBACK_WORDS, 2, "error") -- fix pass B: no bare "Try again"
		return false
	end
	if o.maxed then
		Hud.toast("Your plot is as big as it gets", 3, "info")
		return false
	end
	-- one nonce per confirm: a lost reply re-sent by LandView (or a second tap) can never buy twice
	o.nonce = o.nonce or State.newNonce() -- fix pass B: "<seq>:<guid>"
	land.offer, land.result, land.done = o, nil, false
	land.opened += 1
	local wasOpen = landKit ~= nil and Hud.isOpen(landKit)
	buildLand()
	if not wasOpen then
		Hud.openModal(landKit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
	end
	return true
end

function Hud.landOpen(): boolean
	return landKit ~= nil and Hud.isOpen(landKit)
end

-- Studio check of the six rarity tags (hook rarityPreview): each tier at the list size (16) and the reveal size
function Hud.rarityPreview()
	local portrait = UI.isPortrait()
	local w, h = if portrait then 340 else 600, if portrait then 560 else 330
	local kit = modalKit("RarityPreview", w, h)
	kit.setOffset(modalOffset(h))
	local panel = panelWithClose(kit, "Rarity", "slate", w, h)
	local grid = UI.new("Frame", { Name = "Tiers", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = panel.Body })
	UI.new("UIGridLayout", { CellSize = UDim2.fromOffset(if portrait then 300 else 270, if portrait then 66 else 64), CellPadding = UDim2.fromOffset(12, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = grid })
	for i, r in UI.RARITY_ORDER do
		local cell = UI.new("Frame", { Name = "Tier_" .. r, BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.35, LayoutOrder = i, Parent = grid })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 10), Parent = cell })
		local style = REVEAL_STYLE[i] or REVEAL_STYLE[1]
		local tag = UI.rarityTag(r, math.min(style.tag, 44), if style.badge == "lg" then "md" else style.badge)
		tag.Position = UDim2.fromOffset(6, 6)
		tag.Parent = cell
		local small = UI.rarityInline(r, 16, 13)
		small.AnchorPoint = Vector2.new(1, 1)
		small.Position = UDim2.new(1, -6, 1, -4)
		small.Parent = cell
	end
	Hud.openModal(kit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
	return true
end

-- layout (landscape / portrait) -----------------------------------------------------------------------------
local lastLayoutPortrait: boolean? = nil
local function layout(portrait: boolean)
	-- HUD size rule (Hud.HUD_SIZE): compact on desktop, the phone scale on phones
	local hs = Hud.hudScale()
	for _, sc in el.hudScales or {} do
		sc.Scale = hs
	end
	if el.inv and el.inv.frame.AnchorPoint.X ~= 1 then -- (docked above Done in the Plot view: Hud.placingLayout)
		-- the Inventory button takes the tray's old spot: bottom centre (landscape), above the touch zones (portrait)
		el.inv.frame.Position = if portrait then UDim2.new(0.5, 0, 1, -160) else UDim2.new(0.5, 0, 1, -8)
	end
	if el.reactBar then
		el.reactBar.Position = if portrait then UDim2.new(0.5, 0, 1, -160) else UDim2.new(0.5, 0, 1, -8)
		el.reactBar.Size = if portrait then UDim2.fromOffset(366, 128) else UDim2.fromOffset(4 * 124 + 3 * 8 + 12 + 124, 59)
	end
	if el.left then
		-- landscape: one row of four under the level card (each its own word width); portrait: 2 x 2 in equal columns
		-- (the Goals / Settings column sits beside it). Hidden ones leave no gap.
		local H = Hud.HUD_SIZE
		local colW, rowH = H.SHORTCUT_MIN_W, 55
		for _, col in el.leftCols do
			colW = math.max(colW, col.Size.X.Offset)
			rowH = math.max(rowH, col.Size.Y.Offset)
		end
		local i, x = 0, 0
		for _, col in el.leftCols do
			if col.Visible then
				i += 1
				if portrait then
					col.Position = UDim2.fromOffset(((i - 1) % 2) * (colW + H.GAP), ((i - 1) // 2) * (rowH + H.GAP))
				else
					col.Position = UDim2.fromOffset(x, 0)
					x += math.max(H.SHORTCUT_MIN_W, col.Size.X.Offset) + H.GAP
				end
			end
		end
		-- M14 M1: the portrait grid grows a third row for the fifth shortcut (Rebirth)
		local rows = math.max(1, math.ceil(i / 2))
		-- landscape: the Rebirth "Ready" badge hangs past the last button; the row's width counts it (the coach line and
		-- the prompts keep clear of it)
		local overhang = if el.rebirthBtn and el.rebirthBtn.Root.Visible then REBIRTH_BADGE_W - REBIRTH_BADGE_IN else 0
		el.left.Size = if portrait then UDim2.fromOffset(2 * colW + H.GAP, rows * rowH + (rows - 1) * H.GAP) else UDim2.fromOffset(math.max(0, x - H.GAP + overhang), rowH)
	end
	if el.reactWhere then
		placeWhere()
	end
	if Placement.bar then
		-- the confirm bar (free-build pass, worker 05): one block bottom-right in every shape, laid out by
		-- Placement.layoutBar (Land.placingBar); the old bottom-centre row only without it. The selection bar is a pin.
		if not (Placement.layoutBar and Placement.layoutBar()) then
			Placement.bar.frame.Position = if portrait then UDim2.new(0.5, 0, 1, -24) else UDim2.new(0.5, 0, 1, -8)
		end
	end
	if el.topRight then
		-- portrait (390 wide) has no room beside the level card + wallet: Goals / Settings stack in a column at the right
		-- edge, level with the 2 x 2 shortcut grid (x 270..378, y 85..201 at 390 x 844)
		local H = Hud.HUD_SIZE
		local b1, b2 = el.topRightBtns[1], el.topRightBtns[2]
		local h = math.max(55, b1.Size.Y.Offset, b2.Size.Y.Offset)
		el.topRightList.FillDirection = if portrait then Enum.FillDirection.Vertical else Enum.FillDirection.Horizontal
		el.topRight.Size = if portrait then UDim2.fromOffset(math.max(b1.Size.X.Offset, b2.Size.X.Offset), 2 * h + H.PAIR_GAP) else UDim2.fromOffset(b1.Size.X.Offset + H.PAIR_GAP + b2.Size.X.Offset, h)
		el.topRight.Position = if portrait then UDim2.new(1, -12, 0, 8 + math.floor(H.ROW_Y * hs)) else UDim2.new(1, -12, 0, 8)
	end
	if el.gems then
		-- M14 Part 3 C2: landscape / desktop: row 1, right of the wallet chip (the level card's own design px x HUD scale);
		-- portrait: the third cell of the right column, under Goals / Settings (row 1 has no room at 390 wide)
		local H = Hud.HUD_SIZE
		local f = el.gems.frame
		if portrait then
			local trH = if el.topRight then el.topRight.Size.Y.Offset else 2 * 55 + H.PAIR_GAP
			f.AnchorPoint = Vector2.new(1, 0)
			f.Position = UDim2.new(1, -12, 0, 8 + math.floor(H.ROW_Y * hs) + math.floor((trH + H.PAIR_GAP) * hs))
		else
			f.AnchorPoint = Vector2.new(0, 0)
			f.Position = UDim2.fromOffset(12 + math.floor((H.WALLET_X + H.WALLET_W + H.GEM_GAP) * hs), 8)
		end
	end
	if el.coachHolder then
		-- M10 (A02): as high as the top HUD allows, one slot per frame size (sized for the widest chip, so the line
		-- never jumps between steps). Landscape: in the top strip (y 8) when the widest chip fits between the wallet chip
		-- / the level-up banner's slot (top-left, 232 x 60 x HUD scale, celebrateLevel) and Goals / Settings; else just
		-- under Goals / Settings, right of the shortcut row and the banner slot. Portrait: under the shortcut grid and
		-- the Goals / Settings column. Centred on the screen when that is clear, else nudged right.
		local H = Hud.HUD_SIZE
		local W, half = UI.rootSize().X, H.COACH_W * hs / 2
		local bannerRight = 12 + 232 * hs
		-- M14 Part 3 C2: the gems chip (landscape: right of the wallet) ends the top-left strip when shown
		local rowEnd = H.WALLET_X + H.WALLET_W + (if gemChipShown() and not portrait then H.GEM_GAP + H.GEM_W else 0)
		local a = 8 + math.max(12 + rowEnd * hs, bannerRight)
		local b = W - 20 - (if el.topRight then el.topRight.Size.X.Offset * hs else 0)
		local trH = if el.topRight then el.topRight.Size.Y.Offset else 55
		if portrait and gemChipShown() then
			trH += H.PAIR_GAP + 51 -- portrait: the column's third cell (the gems chip) pushes the coach line below it
		end
		local y = 8
		if b - a < 2 * half then
			a = 8 + math.max(12 + (if el.left then el.left.Size.X.Offset * hs else 0), bannerRight)
			b = W - 12
			y = 8 + math.ceil((trH + 6) * hs)
		end
		el.coachPos = if portrait
			then UDim2.new(0.5, 0, 0, 8 + math.ceil((H.ROW_Y + math.max(trH, if el.left then el.left.Size.Y.Offset else 0) + 8) * hs))
			else UDim2.new(0.5, math.clamp(0, a + half - W / 2, math.max(a + half, b - half) - W / 2), 0, y)
		if el.coachChip then -- fix 2 (A04-3): a new frame size re-fits the line (setChipText keeps an unchanged text)
			el.coachChip:Destroy()
			el.coachChip = nil
		end
		refreshCoachLine()
	end
	if wishKit and wishKit.portrait ~= portrait then
		local open = Hud.isOpen(wishKit)
		if open then
			Window.close()
		end
		buildWishBoard()
		if open then
			Hud.openWishes(wishFamily)
		end
	end
	-- the phone turned with the land dialog open (known gap of the themes pass): rebuild it for the new shape and open
	-- the new kit in place of the old one (Window.open closes the old; it is destroyed after its close tween). The offer,
	-- the "Buying" state and any result line carry over (they live in `land`, not in the kit).
	if landKit and landKit.portrait ~= portrait and Hud.isOpen(landKit) then
		local old = landKit
		landKit = nil
		buildLand()
		Hud.openModal(landKit, { scrim = true, closeOnScrim = true, animate = false })
		land.relayouts = (land.relayouts or 0) + 1
		task.delay(0.4, function()
			old.Root:Destroy()
		end)
	end
	-- ... and with the reveal card open: the same card, rebuilt (no sound / ring / stamp flight again)
	local rc = revealCurrent
	if rc and rc.opened and not rc.finished and rc.kit and rc.portrait ~= portrait and Hud.isOpen(rc.kit) then
		rc.relayout = true
		local ok, err = pcall(buildReveal, rc)
		if not ok then
			warn("[HAC] reveal relayout: " .. tostring(err))
		end
	end
	local I = Inv()
	if lastLayoutPortrait ~= nil and lastLayoutPortrait ~= portrait and I and I.isOpen() and I.view then
		-- the phone turned with the menu open: reopen it in the other layout (same tab)
		local tab = I.view.tab
		Window.close()
		task.delay(0.2, function()
			Hud.openInventory(tab)
		end)
	end
	lastLayoutPortrait = portrait
end

Hud.relayout = function()
	layout(UI.isPortrait())
end

-- world prompts (Prompts.luau) ----------------------------------------------------------------------------------------
-- The own cradles' prompts are registered by World.luau (E5, ids "cradle1".."cradle5", tutorial targets hatch<i> /
-- warm<i>), the shop counter and the boards by Boards.luau (E5). The HUD supplies the activation handlers
-- (World.onHatch / World.onWarm), the rectangles prompts must keep clear of, and the suppression reasons
-- ("dialog", "hatch", "visiting"; Placement adds "build").
local function warmAt(i: number)
	-- one waiting egg: warm it here; several: open the Inventory's Eggs tab for THIS cradle (one tap on an egg warms it)
	local s = State.state
	local I = Inv()
	local n = if I then I.eggsWaiting(s) else #((s and s.shelf) or {})
	if s and n > 1 then
		Hud.openInventory("eggs", { cradle = i })
	else
		task.spawn(Hud.warm, i, nil)
	end
end

-- HUD pieces the world prompts must never cover (Prompts nudges left/right/up or hides)
local function promptAvoidList(): { GuiObject }
	local list = {}
	local function add(o: any)
		if typeof(o) == "Instance" and o:IsA("GuiObject") then
			table.insert(list, o)
		end
	end
	add(el.level and el.level.chip.Root)
	add(el.level and el.level.goal)
	add(el.level and el.level.bar.Root)
	add(el.wallet and el.wallet.chip.Root)
	add(el.wallet and el.wallet.rate)
	add(el.gems and el.gems.chip.Root) -- M14 Part 3 C2
	add(el.left)
	-- each shortcut on its own (QA 22 bug 15: the row's buttons are laid out past the LeftCol frame's own rect, so a
	-- prompt could touch Guests at 844 x 390)
	for _, b in el.leftCols or {} do
		add(b)
	end
	add(el.topRight)
	add(el.inv and el.inv.frame)
	-- fix pass B (QA-B bug 9): the "New" / egg-count badges stick out above the Inventory frame
	add(el.inv and el.inv.newBadge and el.inv.newBadge.Root)
	add(el.inv and el.inv.eggBadge and el.inv.eggBadge.Root)
	add(el.reactBar)
	add(el.reactWhere)
	-- the coach line is NOT avoided by the action button (it yields instead, see Prompts.setYieldTargets): in landscape
	-- it sat at y 92 and in portrait at y 290 (M10 moved it up, layout()), right where the cradles / the counter are, and
	-- avoiding it pushed the Hatch / Shop button up into the top HUD strip (landscape) or hid it (portrait)
	add(celebrateFrame)
	add(guide.frame)
	for _, b in { Placement.bar, Placement.selectBar } do
		add(b and b.frame)
	end
	return list
end

-- refresh ---------------------------------------------------------------------------------------------------------
-- Placing layout (free-build pass, worker 05; docs/FREEBUILD_PASS.md section 3): while a ghost is out the HUD layer
-- collapses to the placing bar. EVERY other direct child of the Hud root (level card, coin card, shortcut row, Goals /
-- Settings, Inventory button, and any card added later) is hidden and its own Visible is restored exactly on exit
-- (the Inventory button is then re-decided by refreshVisibility as before). The coach text hides (refreshCoachLine).
-- A tiny coin readout ("PlacingCoin", static, top-left) shows only while Placement.rectClearOfLand says it covers no
-- unlocked land. Kept as a Hud field (no new top-level local).
function Hud.placingLayout()
	if not hud then
		return
	end
	-- QA 22 bug 5: the Plot view collapses the same way (its buildings sit under the shortcut row / Inventory button
	-- otherwise); the Inventory button stays, docked in the bar block's reserved corner above Done (never over land)
	-- M15 W3: and so does the whole building session (Placement.session: between two ghosts, and while it rests with
	-- Done up), so the HUD never flashes back between ghosts; pendingNext = the 0.15 s before a continuous ghost
	local placing = Placement.active ~= nil or Placement.pendingNext == true
	-- M15 FX3 (Q7b S3): on a phone held upright the HUD's top rows hid the selected building: they fold away while an
	-- item is selected too (the action bar, the income card and the Undo bar are what the player uses then)
	-- M15 FX4 (Q7b N-R2): on a phone in landscape too: with the full HUD no spot was left for the income card clear of
	-- the HUD, the touch controls and the building, so it fell back to the old spot over the building
	local collapse = placing or ((Placement.plotView == true or Placement.session == true) and Hud.visiting == nil)
		or (Placement.selected ~= nil and Placement.touchNow() and Hud.visiting == nil)
	if collapse and not el.placingSaved then
		el.placingSaved = {}
		for _, c in hud.Root:GetChildren() do
			if c:IsA("GuiObject") and c.Name ~= "ConfirmBar" and c.Name ~= "DoneBar" and c.Name ~= "UndoBar" and c.Name ~= "PlacingCoin" and c.Name ~= "InventoryBtn" and c.Name ~= "RoadsBtn" and c.Name ~= "ViewBar" then
				el.placingSaved[c] = c.Visible
				c.Visible = false
			end
		end
	elseif not collapse and el.placingSaved then
		for c, v in el.placingSaved do
			if c.Parent then
				c.Visible = v
			end
		end
		el.placingSaved = nil
	end
	if el.inv then
		local f = el.inv.frame
		if collapse then
			f.AnchorPoint = Vector2.new(1, 1)
			f.Position = UDim2.new(1, -8, 1, -(16 + 59 * UI.scale()))
		elseif f.AnchorPoint.X == 1 then
			f.AnchorPoint = Vector2.new(0.5, 1)
			f.Position = if UI.isPortrait() then UDim2.new(0.5, 0, 1, -160) else UDim2.new(0.5, 0, 1, -8)
		end
		-- M15 FX1 (RV5 N2): docked 8 px from the screen edge the corner badge ("New": 52 wide, its centre 4 px inside
		-- the button's corner) was cut by that edge: while docked its centre sits 22 px inside (4 px over the corner)
		local bp = if collapse then UDim2.new(1, -22, 0, 2) else UDim2.new(1, -4, 0, 2)
		for _, b in { el.inv.newBadge, el.inv.eggBadge } do
			if b and b.Root.Position ~= bp then
				b.Root.Position = bp
			end
		end
	end
	-- M14 R1: Roads sits right above the docked Inventory button (same column, 8 px gap); its own Heartbeat decides
	-- when it shows
	if el.roads then
		el.roads.frame.Position = Hud.roadsPosition() -- M14P2 W3: clear of Inventory's badge
	end
	local coin = el.placingCoin
	if collapse then
		if not coin then
			coin = UI.chip({ text = "0", icon = "coin", family = "amber", width = 112, parent = hud.Root, name = "PlacingCoin" })
			coin.Root.Name = "PlacingCoin"
			coin.Root.Position = UDim2.fromOffset(12, 8)
			coin.Root.Visible = false
			Hud.addHudScale(coin.Root)
			el.placingCoin = coin
		end
		local s = State.state
		local t = UI.shortNumber(tonumber(s and s.coins) or 0)
		if coin.Label.Text ~= t then
			coin.Label.Text = t
		end
		local root = coin.Root
		local inset = Vector2.zero
		pcall(function()
			inset = game:GetService("GuiService"):GetGuiInset()
		end)
		local p, sz = root.AbsolutePosition + inset, root.AbsoluteSize
		local clear = Placement.rectClearOfLand
		root.Visible = sz.X > 0 and clear ~= nil and clear(p.X, p.Y, p.X + sz.X, p.Y + sz.Y)
		if sz.X <= 0 and not el.placingCoinRetry then
			el.placingCoinRetry = true
			task.defer(function()
				if Placement.active ~= nil or Placement.plotView == true or Placement.session == true then
					Hud.placingLayout() -- first frame: no size yet
				end
			end)
		end
	elseif coin then
		coin.Root.Visible = false
	end
end

local function refreshVisibility()
	Hud.placingLayout()
	local busy = Placement.active ~= nil or Placement.selected ~= nil or Placement.pendingNext == true -- M15 W3: no flash between two ghosts
	-- no build controls on someone else's plot (the reaction bar takes the button's place); while placing the
	-- placement bars sit where the button is
	-- portrait: a dialog (580 tall reveal card) reaches down over the button; it cannot be tapped under the scrim anyway
	local dialogOver = UI.isPortrait() and Window.isOpen()
	if el.inv then
		el.inv.frame.Visible = not busy and Hud.visiting == nil and not dialogOver
	end
	if el.plotBtn and el.plotBtn.SetSelected then
		el.plotBtn:SetSelected(Placement.plotView == true)
	end
end
Hud.refreshVisibilityExternal = refreshVisibility

-- City Level-up / cradle unlock: only on a change between two states of this session (the first state of a session
-- sets the baseline, so a rejoin never celebrates)
local levelSeen: number? = nil
local function checkLevelUp(s, prev)
	local c = State.cityLevel(s)
	local was = levelSeen
	levelSeen = c.level
	if not prev or was == nil then
		return
	end
	local unlock, cradleIndex = unlockLine(s, prev)
	if c.known and c.level > was then
		Hud.celebrateLevel(c.level, unlock, cradleIndex)
	elseif cradleIndex then
		Hud.celebrateLevel(nil, unlock, cradleIndex)
	end
end

local function onState(s, prev)
	-- a "Less motion" save still out keeps the player's latest tap (comfort M2); the toggle follows the effective state
	UI.Motion.setProfile(if Hud.motion.want ~= nil then Hud.motion.want == true else (s.settings and s.settings.reducedMotion == true))
	Hud.syncMotionToggle()
	Hud.applySounds() -- M13P3 B61
	refreshLevel(s)
	refreshWallet(s, prev)
	refreshGems(s) -- M14 Part 3 C2: the chip shows state.gems, nothing else
	refreshInventory(s)
	refreshTopRight(s)
	refreshVisibility()
	refreshGuestBadge(s)
	refreshRebirthButton()
	if wishKit and Hud.isOpen(wishKit) then
		refreshWishBoard(s)
	end
	if bookKit and Hud.isOpen(bookKit) then
		refreshBook(s)
	end
	if landKit and Hud.isOpen(landKit) and not land.pending then
		Hud.landRefresh() -- the wallet / reason follow the coins, in place (fix pass B)
	end
	if prev and not prev.tutorial.done and s.tutorial.done then
		doneShownAt = os.clock()
		Hud.doneLineAt = doneShownAt -- M14 R1 round 2: read by Hud.coachSlotFree
		task.delay(5.1, refreshCoach)
		-- Comfort H1: the coach follows the first bought egg (warmed by the last step) home, through its hatch and its
		-- placement, then points at Goals once (refreshCoach). No such egg: just the Goals pointer.
		local uid = false
		for i = 1, tonumber(s.cradles and s.cradles.unlocked) or 0 do
			local slot = s.cradles.slots and s.cradles.slots[i]
			if type(slot) == "table" and slot.eggUid and string.sub(tostring(slot.eggType), 1, 8) ~= "starter_" then
				uid = slot.eggUid
			end
		end
		hint.follow = { uid = uid, goneAt = nil }
	end
	-- M10 A22: the board going from no goals to some gets the Goals pointer (same words). While the coach still follows
	-- the first bought egg, the end of that follow says it instead (refreshCoach), so the two never talk over each other.
	if prev and s.tutorial.done and hint.follow == nil and Hud.goalCount(prev) == 0 and Hud.goalCount(s) > 0 then
		Hud.hint("New goals! Tap Goals to see them", "wishes", 6)
	end
	checkLevelUp(s, prev)
	State.first = false
	-- M13 lead: the two server events arrive through state (no new remote). A tutorial step that just completed pays its
	-- Tuning reward; the load that set an old-city top-up says so once (state.away.legacyIncome).
	if prev and prev.tutorial.step ~= s.tutorial.step then
		Hud.serverEvent({ kind = "tutorial_reward", step = prev.tutorial.step, coins = (Tuning :: any).TUTORIAL_REWARD[prev.tutorial.step] })
	end
	if s.away and s.away.legacyIncome and Hud.legacyToldId ~= s.away.id then
		Hud.legacyToldId = s.away.id
		Hud.serverEvent({ kind = "legacy_income", perMin = s.away.legacyIncome })
	end
	if s.away and s.away.id ~= shownAwayId then
		task.delay(1, function()
			maybeWelcomeBack(State.state)
		end)
	end
	task.defer(refreshCoach)
end

function Hud.start()
	hud = UI.makeGui("Hud", 10, Enum.ScreenInsets.CoreUISafeInsets)
	modal = UI.makeGui("Modal", 20, Enum.ScreenInsets.DeviceSafeInsets)
	coach = UI.makeGui("Coach", 30, Enum.ScreenInsets.CoreUISafeInsets)
	buildLevelCard()
	buildGemChip() -- M14 Part 3 C2
	buildTopRight()
	buildInventoryButton()
	Hud.buildRoadsButton() -- M14 R1
	buildReactBar()
	-- ZIndex 60: toasts draw over the level-up banner (ZIndex 50) when both show
	el.coachHolder = UI.new("Frame", { Name = "CoachLine", BackgroundTransparency = 1, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 8), Size = UDim2.fromOffset(340, 55), Visible = false, ZIndex = 60, Parent = coach.Root })
	Hud.addHudScale(el.coachHolder)
	Placement.start()
	Placement.toast = function(t)
		Hud.toast(t, 3)
	end
	-- M15 FX1 (RV5 N2; the older "Likes bubble under the HUD's top row on a phone"): the HUD pieces the world pins
	-- (Likes bubbles) and the ghost's card keep clear of (UI.keepOut, viewport px): every visible block of the HUD root
	-- except Placement's own bars (it lists those itself), and the coach / toast line's chip. The chip counts also
	-- while the line has stepped aside for the ghost's card, so the card can make room for it again.
	el.keepOut = { at = 0, list = {} :: { { number } } } -- (rebuilt at most every 0.25 s: it is asked for every frame)
	table.insert(UI.keepOut, function(): { { number } }
		if os.clock() - el.keepOut.at < 0.25 then
			return el.keepOut.list
		end
		local out = {}
		local inset = Vector2.zero
		pcall(function()
			inset = game:GetService("GuiService"):GetGuiInset()
		end)
		local vs = hud.Root.AbsoluteSize
		local function add(o: Instance?, anyway: boolean?)
			if o and o:IsA("GuiObject") and (o.Visible or anyway) and o.AbsoluteSize.X > 0 then
				local p, s = o.AbsolutePosition + inset, o.AbsoluteSize
				if s.X * s.Y < 0.4 * vs.X * vs.Y then -- (never a full-screen layer)
					table.insert(out, { p.X, p.Y, p.X + s.X, p.Y + s.Y })
				end
			end
		end
		-- every visible block, and every visible button inside it: a block's own rectangle is not its buttons' (seen on
		-- the emulated phone in portrait: the shortcut rows hang below the level card's frame)
		local function walk(o: Instance)
			for _, d in o:GetChildren() do
				if d:IsA("GuiObject") and d.Visible then
					if d:IsA("GuiButton") then
						add(d)
					else
						walk(d)
					end
				end
			end
		end
		for _, c in hud.Root:GetChildren() do
			if c.Name ~= "ConfirmBar" and c.Name ~= "DoneBar" and c.Name ~= "UndoBar" and c.Name ~= "ViewBar" and c:IsA("GuiObject") and c.Visible then
				add(c)
				walk(c)
			end
		end
		local chip = el.coachChip
		if chip and el.coachHolder and (el.coachHolder.Visible or Hud.coachGhostYield == true) then
			add(chip.Root, true)
		end
		el.keepOut.at, el.keepOut.list = os.clock(), out
		return out
	end)
	Placement.changed:Connect(function()
		if Placement.active ~= nil then
			local I = Inv()
			if I and I.isOpen() then
				I.close() -- placement started from somewhere else: the menu never sits over the plot
			end
		end
		refreshVisibility()
		task.defer(refreshCoach)
		task.defer(pumpReveal) -- a queued reveal card waits while the player places a building
	end)
	modalChanged.Event:Connect(function()
		task.defer(refreshCoach)
		task.defer(refreshVisibility)
		task.delay(0.4, function()
			if not Window.isOpen() and State.state then
				maybeWelcomeBack(State.state) -- a welcome-back that waited for another dialog
			end
		end)
	end)
	World.onHatch = function(i, uid)
		task.spawn(onHatch, i, uid)
	end
	World.onWarm = warmAt
	HAC:GetAttributeChangedSignal("Event_snowfall"):Connect(function()
		if Hud.visitOpen() then
			Hud.openVisit() -- M11 B13: Santa's row comes and goes with the snow while the list is open
		end
	end)
	-- world prompts: cradles (World), shop counter and boards (Boards) register themselves; the HUD keeps them clear
	Prompts.setAvoidProvider(promptAvoidList)
	Prompts.setYieldTargets(function()
		return { el.coachChip and el.coachChip.Root or nil }
	end, function(covered: boolean)
		coachYield = covered
		refreshCoachLine()
	end)
	-- the shop panel and the Inventory menu are built through the HUD's modal helpers (one dialog at a time, same look)
	ShopPanel.setHost({
		makeKit = modalKit,
		panel = panelWithClose,
		modalOffset = modalOffset,
		openModal = Hud.openModal,
		closeModal = Hud.closeModal,
		isOpen = Hud.isOpen,
		toast = Hud.toast,
		sfx = sfx,
		fx = fx,
		openShelf = Hud.openShelf,
		openWishes = function(fam) -- M14 Part 3 C2: the "not enough gems" card's Goals button (the HUD's Goals board)
			Hud.openWishes(fam)
		end,
	})
	local I = Inv()
	if I and type(I.setHost) == "function" then
		I.setHost({
			makeKit = modalKit,
			panel = panelWithClose,
			modalOffset = modalOffset,
			openModal = Hud.openModal,
			closeModal = Hud.closeModal,
			isOpen = Hud.isOpen,
			toast = Hud.toast,
			warm = Hud.warm,
			holds = function()
				return hatchHolds
			end,
			holdPending = holdPending,
		})
	end
	Hud.openShop = ShopPanel.open
	-- T2's "Expand" prompt opens the land confirm dialog through this handler (docs/LAND_NOTES.md section 6)
	local LV = optionalModule("LandView")
	if LV and type(LV.setConfirmHandler) == "function" then
		local ok, err = pcall(LV.setConfirmHandler, function(offer)
			Hud.confirmLand(offer)
		end)
		if not ok then
			warn("[HAC] LandView.setConfirmHandler: " .. tostring(err))
		end
	end
	UI.layoutChanged:Connect(layout)
	layout(UI.isPortrait())
	-- reactions from anyone in this server: emote pop over the sender (nearby clients), toast for the owner
	local reacted = HAC:WaitForChild("Remotes"):WaitForChild("Reacted", 10)
	if reacted then
		reacted.OnClientEvent:Connect(function(msg)
			if type(msg) ~= "table" then
				return
			end
			local meta = World.REACT[msg.kind]
			if not meta then
				return
			end
			World.emote(msg.from, msg.kind)
			local me = Players.LocalPlayer.UserId
			if msg.target == me and msg.from ~= me then
				Hud.lastReactToast = tostring(msg.fromName) .. " " .. meta.toast
				Hud.lastReactLine = Hud.toastReaction(tostring(msg.fromName), meta.toast) -- social; merges within 3 s
			end
		end)
	end
	-- comfort M2 (R4): a spend whose reply was lost says "Checking..." while State settles it from the state pushes
	State.checking:Connect(function(_action, _key, on)
		if on then
			Hud.toast(State.CHECKING_WORDS, 3, "info")
		else
			-- fix pass B (QA-B bug 1): State fires `false` when ANY spend request settles, before its result toast:
			-- the progress words go now and never come back after the success / refusal words
			Hud.toastWithdraw(State.CHECKING_WORDS)
			Hud.toastWithdraw("Buying...")
		end
	end)
	-- where am I standing: own plot = build controls; someone else's plot = reactions + Home
	task.spawn(function()
		while true do
			checkVisiting()
			task.wait(0.5)
		end
	end)
	State.changed:Connect(onState)
	if State.state then
		onState(State.state, nil)
	end
	-- 1 Hz: timers + coach (eggs turning ready)
	task.spawn(function()
		while true do
			task.wait(1)
			local s = State.state
			if s then
				if wishKit and Hud.isOpen(wishKit) then
					refreshWishBoard(s)
				end
				revealWatchdog() -- (M12 B36: Inventory.tick is gone with its nest chooser's countdowns)
				refreshCoach()
				-- safety nets: a dialog closed by its close key, or a hold cleared elsewhere, must not keep prompts hidden
				if Prompts.isSuppressed("dialog") and not Window.isOpen() then
					Prompts.setSuppressed("dialog", false)
					UI.pinLayer().Enabled = true
				end
				if Prompts.isSuppressed("hatch") and next(hatchHolds) == nil then
					Prompts.setSuppressed("hatch", false)
				end
			end
		end
	end)
	Hud.el = el
end

Hud.maybeWelcomeBack = maybeWelcomeBack
Hud.wishKit = function()
	return wishKit
end
Hud.revealKit = function()
	return revealKit
end

return Hud
