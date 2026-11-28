--!nonstrict
-- Inventory menu (docs/THEMES_PASS.md section 7; layout, sizes and QA in docs/INVENTORY_UI.md). Replaces the bottom
-- tray and the separate Eggs shelf: ONE menu with tabs Eggs / Buildings / Decor (Decor only when the player owns decor
-- that is not placed). Every entry shows art (icon on a tile), name, count, theme (word) and rarity (shape + word; eggs:
-- "Up to <best rarity>") and, for eggs, the hatch time. Sorted "Rarest" (rarity high -> low, theme ladder, name) or
-- "Newest" (sort chip). Theme filter chips appear when a tab holds more than one theme. A "New" pill marks what arrived since the menu was last opened (this session).
--
-- Large inventories: a virtualised grid (fixed 68 px rows, pooled cells, only visible rows + 2 buffer rows exist, a
-- scroll binds only the rows that just came into view), scrolled by touch drag. 60+ entries stay smooth and nothing
-- leaves the panel.
--
-- Actions: a building or decor row closes the menu and starts placement at once (the plot is visible). An egg row
-- (M12 B36, owner change 6) sends ONE egg of its type to the nest the server picks (first free from the left; "All
-- nests are busy" when none): no nest chooser. The row keeps its count and says "Finding a nest..." until the server
-- answers; a row whose every copy is already on its way ignores more taps. When the menu was opened from a cradle's
-- "Add egg" prompt, tapping an egg warms it in THAT cradle directly.
--
-- API (Hud wires it; this module never requires Hud):
--   Inventory.setHost(host)   host = {makeKit, panel, modalOffset, openModal, closeModal, isOpen, toast,
--                                     warm(cradle?, eggUid?, eggType?) -> reply?, holds() -> {[i] = {resultId?}}, holdPending() -> bool}
--   Inventory.open(tab?, opts?)   tab "eggs" | "buildings" | "decor"; opts = {cradle = i?, preview = n?}
--   Inventory.close(), Inventory.isOpen(), Inventory.refresh(s, prev), Inventory.hasNew(),
--   Inventory.eggsWaiting(s), Inventory.entries(s, tab), Inventory.ensureVisible(id),
--   Inventory.debugInfo(), Inventory.focus(id)
-- Comfort build R3 (docs/COMFORT_BUILD.md): the menu remembers its tab, theme chip, sort and scroll for the session
-- (module memory only: nothing is saved, it is gone when the player leaves); one sort chip ("Rarest" / "Newest") leads
-- the chip row; Inventory.focus(id) (Blueprint Book pick) makes the next open land on that building's row.
-- Reads (all guarded): state.inventory = {eggs, buildings, decor} when the server sends it; otherwise the same view is
-- built from state.shelf, state.storage and state.decorStorage / state.decorOwned (minus placed state.decor).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TextService = game:GetService("TextService")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local Shared = HAC:WaitForChild("Shared")
local Buildings = require(Shared:WaitForChild("Buildings"))
local Eggs = require(Shared:WaitForChild("Eggs"))
local Decor = require(Shared:WaitForChild("Decor"))
local Config = require(Shared:WaitForChild("Config"))

local Client = script.Parent
local UI = require(Client:WaitForChild("UI"))
local State = require(Client:WaitForChild("State"))
local Placement = require(Client:WaitForChild("Placement"))
local RoadPaint = require(Client:WaitForChild("RoadPaint")) -- M13P2 B54: the "Roads" row's paint mode

local Inventory = {}
local Pack = UI.Pack

-- Suburban pass (worker 4, docs/CATALOG_8EGGS.md "Inventory"): eight themes. Theme words come from the catalogue
-- (Buildings.themeName: "Classic Suburban", "Garden Park", ...), egg names from Eggs.nameOf ("Garden Park egg"); the
-- theme filter chips follow the shop ladder (Buildings.THEMES). The original 15 buildings show their own theme
-- (Garden Park / Cottage Lane / Market Street); an old "classic" value still reads "Classic".
-- Free-build pass (docs/FREEBUILD_PASS.md sections 1, 3): the active ladder is Buildings.THEMES; retired themes
-- (Buildings.RETIRED_THEMES) only show up as filters when this tab holds something of theirs. Names always come from
-- Buildings.THEME_NAME; an unknown theme id reads as itself and never errors. Themes are WORDS only (no theme icon:
-- most theme images have no glyph and a failed one left a gap or a stray word, docs/UI_TRACE.md).
local THEME_ORDER: { string } = table.clone(Buildings.THEMES or UI.THEME_ORDER)
-- theme ladder rank for the "Rarest" sort: the active ladder, then retired themes, then anything else
local THEME_RANK: { [string]: number } = {}
for i, t in THEME_ORDER do
	if type(t) == "string" and THEME_RANK[t] == nil then
		THEME_RANK[t] = i
	end
end
for i, t in (type(Buildings.RETIRED_THEMES) == "table" and Buildings.RETIRED_THEMES) or {} do
	if type(t) == "string" and THEME_RANK[t] == nil then
		THEME_RANK[t] = 100 + i
	end
end
local function themeWord(theme: any): string
	if type(theme) == "string" and type(Buildings.THEME_NAME) == "table" and Buildings.THEME_NAME[theme] then
		return Buildings.THEME_NAME[theme]
	end
	local ok, w = pcall(UI.themeWord, theme)
	return if ok and type(w) == "string" and w ~= "" then w else tostring(theme)
end
local function eggNameOf(eggType: any, family: any): string
	if type(eggType) == "string" and type(Eggs.nameOf) == "function" and Eggs.types[eggType] then
		return Eggs.nameOf(eggType)
	end
	return UI.eggName(eggType, family)
end

local host: any = nil
local kit: any = nil
-- M12 B36: Inventory one-click warms still waiting for the server, per egg type (the row shows "Finding a nest...")
local warming: { [string]: number } = {}
local view = { tab = "eggs", theme = nil :: string?, cradle = nil :: number?, preview = 0, sort = "rarest" }
Inventory.view = view
-- session memory (R3): written while the menu is open in its normal mode (never for a cradle's "Add egg" open or a
-- preview); read by the next open. Client memory only, never saved.
local memo = { tab = nil :: string?, theme = nil :: string?, sort = "rarest", scroll = 0 }
local memoGuardUntil = 0 -- scroll changes right after an open (open tween, clamping) are not the player's
local restoring = false
local pendingFocus: any = nil -- {id, at}: Blueprint Book pick, consumed by the next open that finds the row
-- "Newest" (R3): the server state has no acquisition order for buildings / decor (storage is an id -> count map; the
-- hatch log is not replicated), so the client numbers each rise of a count it sees this session (gotSeq[base key] =
-- push number; stored-back copies do not count). Eggs use their shelf order (the server appends on buy).
local gotSeq: { [string]: number } = {}
local gotCounter = 0

local CELL_H, GAP, BUFFER, MIN_CELL_W = 68, 8, 2, 236
local SORT_WORD = { rarest = "Rarest", newest = "Newest" }
local TAB_WORD = { eggs = "Eggs", buildings = "Buildings", decor = "Decor" }
local EMPTY = {
	eggs = "No eggs waiting. Buy one at the Shop!",
	buildings = "No buildings in storage. Hatch an egg!",
	decor = "No decor in storage.",
}

function Inventory.setHost(h: any)
	host = h
end

local function textWidth(text: string, size: number): number
	local ok, b = pcall(TextService.GetTextSize, TextService, text, size, UI.FONT, Vector2.new(10000, 1000))
	return if ok then b.X + 6 else #text * size * 0.6 + 6
end

-- data -----------------------------------------------------------------------------------------------------------
local function num(v: any): number
	local x = tonumber(v)
	return if x and x == x then x else 0
end

local function addCount(out: { [string]: number }, id: any, n: number)
	if type(id) == "string" and id ~= "" and n > 0 then
		out[id] = (out[id] or 0) + n
	end
end

-- {id = n} map or a list of {id, count} / ids -> {id = n}
local function countMap(src: any): { [string]: number }
	local out = {}
	if type(src) ~= "table" then
		return out
	end
	for k, v in src do
		if type(k) == "string" and type(v) == "number" then
			addCount(out, k, math.floor(v))
		elseif type(v) == "table" then
			addCount(out, v.id or v.buildingId or v.decorId, math.floor(num(v.count or v.n or v.qty or 1)))
		elseif type(v) == "string" then
			addCount(out, v, 1)
		end
	end
	return out
end

-- shelf-like list -> {{eggUid, eggType, hatchSeconds, family, theme}}; stacks with eggUids are expanded
local function eggList(src: any): { any }
	local out = {}
	if type(src) ~= "table" then
		return out
	end
	for _, e in src do
		if type(e) == "table" then
			local t = e.eggType or e.type or e.id
			if type(e.eggUids) == "table" then
				for _, uid in e.eggUids do
					table.insert(out, { eggUid = uid, eggType = t, hatchSeconds = e.hatchSeconds, family = e.family, theme = e.theme, order = #out + 1 })
				end
			elseif e.eggUid ~= nil then
				table.insert(out, { eggUid = e.eggUid, eggType = t, hatchSeconds = e.hatchSeconds, family = e.family, theme = e.theme, order = #out + 1 })
			end
		end
	end
	return out
end

local function placedCounts(s: any): { [string]: number }
	local out = {}
	for _, it in (type(s) == "table" and type(s.items) == "table" and s.items) or {} do
		if type(it) == "table" then
			addCount(out, "b:" .. tostring(it.id), 1)
		end
	end
	for _, d in (type(s) == "table" and type(s.decor) == "table" and s.decor) or {} do
		if type(d) == "table" then
			addCount(out, "d:" .. tostring(d.id), 1)
		end
	end
	return out
end

-- what the player holds right now (eggs, building counts, decor counts), with the hatch holds applied: a building
-- whose card has not opened yet is never shown (docs/HATCH_SEQUENCE.md)
function Inventory.sources(s: any): ({ any }, { [string]: number }, { [string]: number })
	if type(s) ~= "table" then
		return {}, {}, {}
	end
	local inv = if type(s.inventory) == "table" then s.inventory else nil
	local eggs = eggList(if inv and inv.eggs ~= nil then inv.eggs else s.shelf)
	local buildings = countMap(if inv and inv.buildings ~= nil then inv.buildings else s.storage)
	local decor
	if inv and inv.decor ~= nil then
		decor = countMap(inv.decor)
	elseif type(s.decorStorage) == "table" then
		decor = countMap(s.decorStorage)
	elseif type(s.decorOwned) == "table" then
		-- decorOwned = every copy owned; the inventory holds the ones not placed
		decor = countMap(s.decorOwned)
		for _, d in (type(s.decor) == "table" and s.decor) or {} do
			if type(d) == "table" and decor[d.id] then
				decor[d.id] -= 1
			end
		end
		for id, c in decor do
			if c <= 0 then
				decor[id] = nil
			end
		end
	else
		decor = {} -- no free decor any more: nothing to show without an ownership field
	end
	local holds = host and host.holds and host.holds()
	if type(holds) == "table" then
		for _, h in holds do
			local id = type(h) == "table" and h.resultId
			if id and (buildings[id] or 0) > 0 then
				buildings[id] -= 1
				if buildings[id] <= 0 then
					buildings[id] = nil
				end
			end
		end
	end
	return eggs, buildings, decor
end

local function eggMeta(eggType: string?): (string, string, string?)
	local t = eggType and Eggs.types[eggType]
	local theme = UI.themeKey((t and t.theme) or (if eggType and UI.THEME[eggType] then eggType else nil))
	local best = "Common"
	if t and type(t.weights) == "table" then
		for _, w in t.weights do
			local b = Buildings.byId[w.id]
			if b and UI.rarityRank(b.rarity) > UI.rarityRank(best) then
				best = b.rarity
			end
		end
	end
	return theme, best, t and t.family
end

local function buildingEntry(id: string, count: number): any
	local b = Buildings.byId[id]
	local rarity = if b and UI.RARITY[b.rarity] then b.rarity else "Common"
	return {
		key = "b:" .. id, base = "b:" .. id, kind = "building", id = id, name = if b then b.name else id, count = count,
		theme = UI.themeKey(b and b.theme), rarity = rarity, rank = UI.rarityRank(rarity), family = b and b.family,
	}
end

local function decorEntry(id: string, count: number): any
	local d = Decor.byId[id]
	local rarity = if d and UI.RARITY[d.rarity] then d.rarity else "Common"
	return {
		key = "d:" .. id, base = "d:" .. id, kind = "decor", id = id, name = if d and d.name then d.name else id, count = count,
		theme = UI.themeKey(d and d.theme), rarity = rarity, rank = UI.rarityRank(rarity),
		group = d and d.group, -- M14 P4 DC1: the decor tab's chips filter on this (never on theme: "garden" is a retired theme)
	}
end

-- "rarest": rarity high -> low, theme ladder, name, key. "newest": newKey high -> low (obtained later first; 0 = not
-- seen arriving this session), then the rarest order. Keys are unique, so the order is total and stable.
local function themeRank(theme: any): number
	return (type(theme) == "string" and THEME_RANK[theme]) or 10000
end
local function sortEntries(list: { any }, mode: string?)
	local newest = mode == "newest"
	table.sort(list, function(a, b)
		if newest then
			local na, nb = a.newKey or 0, b.newKey or 0
			if na ~= nb then
				return na > nb
			end
		end
		if a.rank ~= b.rank then
			return a.rank > b.rank
		end
		local ta, tb = themeRank(a.theme), themeRank(b.theme)
		if ta ~= tb then
			return ta < tb
		end
		if a.name ~= b.name then
			return a.name < b.name
		end
		return a.key < b.key
	end)
end

-- fake rows for layout checks (Studio hook inventoryPreview); never sent anywhere, tapping one only toasts
local function previewEntries(n: number): { any }
	local out = {}
	for i = 1, math.clamp(n, 0, 200) do
		local rarity = UI.RARITY_ORDER[(i - 1) % 6 + 1]
		local theme = THEME_ORDER[(i - 1) % #THEME_ORDER + 1]
		table.insert(out, {
			key = "p:" .. i, base = "p:" .. i, kind = "preview", id = "preview_" .. i, name = "Preview " .. i .. " (preview)",
			count = (i % 4) + 1, theme = theme, rarity = rarity, rank = UI.rarityRank(rarity), family = UI.FAMILY_ORDER[(i - 1) % 3 + 1],
			isNew = i % 7 == 0,
		})
	end
	return out
end

-- every entry per tab (unfiltered), sorted
function Inventory.entries(s: any, tab: string?): { any }
	local eggs, buildings, decor = Inventory.sources(s)
	local out = {}
	tab = tab or view.tab
	if tab == "eggs" then
		local stacks = {}
		for _, e in eggs do
			local secs = math.max(0, math.floor(num(e.hatchSeconds)))
			local key = "e:" .. tostring(e.eggType) .. ":" .. secs
			local st = stacks[key]
			if not st then
				local theme, best, fam = eggMeta(e.eggType)
				st = {
					key = key, base = "e:" .. tostring(e.eggType), kind = "egg", id = e.eggType, eggType = e.eggType,
					name = eggNameOf(e.eggType, e.family or fam), count = 0, eggUids = {}, hatchSeconds = secs,
					theme = UI.themeKey(e.theme or theme), rarity = best, rank = UI.rarityRank(best), family = e.family or fam,
				}
				stacks[key] = st
				table.insert(out, st)
			end
			st.count += 1
			st.warming = warming[e.eggType] -- M12 B36: taps of this row still waiting for the server
			st.newKey = math.max(st.newKey or 0, e.order or 0) -- shelf order: the latest egg of the stack
			table.insert(st.eggUids, e.eggUid)
		end
	elseif tab == "buildings" then
		for id, c in buildings do
			if c > 0 then
				table.insert(out, buildingEntry(id, c))
			end
		end
	elseif tab == "decor" then
		for id, c in decor do
			if c > 0 then
				table.insert(out, decorEntry(id, c))
			end
		end
	end
	local roadsRow = nil
	if tab == "decor" then
		-- M13P2 B54: the "Roads" row (paint roads, free) leads the Decor tab, so the tab is always there
		roadsRow = { key = "r:roads", base = "r:roads", kind = "roads", id = "roads", name = "Roads", count = 0, rarity = "Common", rank = 1 }
	end
	if view.preview > 0 and tab == "buildings" then
		for _, p in previewEntries(view.preview) do
			table.insert(out, p)
		end
	end
	for _, e in out do
		if e.kind == "building" or e.kind == "decor" then
			e.newKey = gotSeq[e.base] or 0
		end
	end
	sortEntries(out, view.sort)
	if roadsRow then
		table.insert(out, 1, roadsRow)
	end
	return out
end

-- "New" (local only): seen[base key] = how many the player had when the menu was last opened. A count that rises
-- above it is new; storing a placed building back is not "obtained" (the same id's placed count fell by as much).
local seen: { [string]: number } = {}
local seenInit = false
local openNew: { [string]: boolean } = {}

local function allCounts(s: any): { [string]: number }
	local out = {}
	local eggs, buildings, decor = Inventory.sources(s)
	for _, e in eggs do
		addCount(out, "e:" .. tostring(e.eggType), 1)
	end
	for id, c in buildings do
		addCount(out, "b:" .. id, c)
	end
	for id, c in decor do
		addCount(out, "d:" .. id, c)
	end
	return out
end

local lastCounts: { [string]: number } = {}
local lastPlaced: { [string]: number } = {}
function Inventory.noteState(s: any)
	if type(s) ~= "table" or (host and host.holdPending and host.holdPending()) then
		return -- a hatch reply is still out: keep the view (and the badge) as they were at the tap
	end
	local now = allCounts(s)
	local placed = placedCounts(s)
	if not seenInit then
		seenInit = true
		seen = table.clone(now)
	else
		local stamp: number? = nil
		for key, c in now do
			local delta = c - (lastCounts[key] or 0)
			local placedDrop = (lastPlaced[key] or 0) - (placed[key] or 0)
			local back = if delta > 0 and placedDrop > 0 then math.min(delta, placedDrop) else 0
			if back > 0 then
				seen[key] = (seen[key] or 0) + back -- stored back, not obtained
			end
			if delta - back > 0 then
				-- obtained in this push: one number per push (same push = same number; the rarest order breaks the tie)
				if not stamp then
					gotCounter += 1
					stamp = gotCounter
				end
				gotSeq[key] = stamp
			end
		end
		for key, c in seen do
			seen[key] = math.min(c, now[key] or 0)
		end
		if kit and host and host.isOpen(kit) then
			for key, c in now do
				if c > (seen[key] or 0) then
					openNew[key] = true
					seen[key] = c
				end
			end
		end
	end
	lastCounts, lastPlaced = now, placed
end

function Inventory.hasNew(): boolean
	for key, c in lastCounts do
		if c > (seen[key] or 0) then
			return true
		end
	end
	return false
end

function Inventory.eggsWaiting(s: any): number
	local eggs = Inventory.sources(s)
	return #eggs
end

-- UI ---------------------------------------------------------------------------------------------------------------
local grid = { cols = 1, cellW = 300, active = {} :: { [number]: any }, free = {} :: { any }, list = {} :: { any }, key = "" }
local lastScroll = 0
local gridHold = false -- true while open() renders and restores the scroll: rows bind once, at the restored spot
local render: (s: any) -> ()
local updateGrid: (rebindAll: boolean) -> ()

-- the session memory is written only in the menu's normal mode (not a cradle's "Add egg" open, not a preview)
local function memoWritable(): boolean
	return view.cradle == nil and view.preview == 0
end

-- tab / chip / sort taps start the list at the top (and the memory with it)
local function resetScroll()
	if kit then
		kit.scroller.CanvasPosition = Vector2.zero
	end
	if memoWritable() then
		memo.scroll = 0
	end
end

local function activate(e: any)
	if not e then
		return
	end
	if e.kind == "preview" then
		if host then
			host.toast("Preview row: not a real item", 2)
		end
		return
	end
	if e.kind == "building" or e.kind == "decor" then
		if Placement.blocked then
			if host then
				host.toast("Go home to build", 2)
			end
			return
		end
		Inventory.lastAction = { kind = e.kind, id = e.id, at = os.clock() }
		if host then
			host.closeModal()
		end
		-- the menu is closing (Window tweens it out); placement starts now so the plot is in view at once
		Placement.begin({ kind = e.kind, id = e.id })
		return
	end
	if e.kind == "roads" then
		-- M13P2 B54: paint mode in the Build view (RoadPaint)
		if Placement.blocked then
			if host then
				host.toast("Go home to build", 2)
			end
			return
		end
		Inventory.lastAction = { kind = "roads", id = "roads", at = os.clock() }
		if host then
			host.closeModal()
		end
		RoadPaint.begin()
		return
	end
	if e.kind == "egg" then
		local uid = e.eggUids and e.eggUids[1]
		if not uid then
			return
		end
		if view.cradle then
			-- opened from a cradle's "Add egg": warm it in that cradle
			local i = view.cradle
			Inventory.lastAction = { kind = "warm", id = e.eggType, cradle = i, at = os.clock() }
			task.spawn(function()
				if host and host.warm then
					host.warm(i, uid)
				end
			end)
			return
		end
		-- M12 B36: one tap = one request for one egg of this type; the server picks the nest. Nothing leaves the row
		-- until the server answers (its state push moves the egg); taps beyond the row's count are ignored.
		local t = e.eggType
		if type(t) ~= "string" or (warming[t] or 0) >= e.count or not (host and host.warm) then
			return
		end
		warming[t] = (warming[t] or 0) + 1
		Inventory.lastAction = { kind = "warm", id = t, at = os.clock() }
		render(State.state)
		task.spawn(function()
			pcall(host.warm, nil, nil, t)
			warming[t] = if (warming[t] or 0) > 1 then warming[t] - 1 else nil
			if Inventory.isOpen() then
				render(State.state)
			end
		end)
	end
end

local function clearChildren(parent: Instance)
	for _, c in parent:GetChildren() do
		if c:IsA("GuiObject") or c:IsA("UIListLayout") then
			c:Destroy()
		end
	end
end

-- Thumbnails (integration pass item h): building and egg cells show a static Preview (ViewportFrame of the art, no
-- sway) instead of the family / plain egg icon. Created only when a cell is bound (the grid binds the visible rows +
-- BUFFER, recycling cells), and at most MAX_LIVE_PREVIEWS exist at once: past that a cell keeps the icon tile, so a
-- 130-item inventory never makes 130 viewports.
local MAX_LIVE_PREVIEWS = 24
local livePreviews = 0
local PreviewMod: any = nil
local function previewModule(): any
	if PreviewMod == nil then
		local m = Client:FindFirstChild("Preview")
		local ok, mod = false, nil
		if m and m:IsA("ModuleScript") then
			ok, mod = pcall(require, m)
		end
		PreviewMod = if ok and type(mod) == "table" then mod else false
	end
	return PreviewMod or nil
end
Inventory.livePreviews = function(): number
	return livePreviews
end
local function addThumb(tile: Frame, ic: GuiObject, e: any): boolean
	if not (e.kind == "building" or e.kind == "egg" or e.kind == "decor") or livePreviews >= MAX_LIVE_PREVIEWS then
		return false
	end
	local Preview = previewModule()
	if not Preview then
		return false
	end
	local ok, frame = pcall(function()
		if e.kind == "egg" then
			return Preview.egg(e.eggType or e.id, 46, { turn = false, family = e.family })
		elseif e.kind == "decor" then
			return Preview.decor(e.id, 46, { turn = false }) -- M14 P4 DC1: each decoration its own look (leaf = fallback)
		end
		return Preview.building(e.id, 46, { turn = false })
	end)
	if not ok or typeof(frame) ~= "Instance" then
		return false
	end
	livePreviews += 1
	frame.Name = "Thumb"
	frame.Position = UDim2.fromOffset(0, 0)
	frame.Parent = tile
	frame.Destroying:Connect(function()
		livePreviews = math.max(0, livePreviews - 1)
	end)
	ic.Visible = false
	return true
end

local function newCell(): any
	local frame = UI.new("Frame", { Name = "Cell", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.35, Size = UDim2.fromOffset(grid.cellW, CELL_H), Visible = false, Parent = kit.scroller })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 12), Parent = frame })
	local stroke = UI.new("UIStroke", { Thickness = 2, Color = UI.LINE, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = frame })
	local content = UI.new("Frame", { Name = "Content", BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), Parent = frame })
	-- the whole row is the tap target (>= 68 px tall); taps that were really a scroll drag are ignored
	local btn = UI.new("TextButton", { Name = "Tap", Text = "", AutoButtonColor = false, BackgroundTransparency = 1, Size = UDim2.fromScale(1, 1), ZIndex = 20, Parent = frame })
	local c = { frame = frame, content = content, btn = btn, stroke = stroke, index = 0 }
	btn.MouseButton1Click:Connect(function()
		if os.clock() - lastScroll < 0.2 then
			return
		end
		activate(grid.list[c.index])
	end)
	return c
end

local function bind(c: any, i: number)
	local e = grid.list[i]
	c.index = i
	local frame = c.frame
	frame.Size = UDim2.fromOffset(grid.cellW, CELL_H)
	frame.Position = UDim2.fromOffset(((i - 1) % grid.cols) * (grid.cellW + GAP), ((i - 1) // grid.cols) * (CELL_H + GAP))
	frame.Name = "Cell_" .. (if e then e.key else tostring(i))
	clearChildren(c.content)
	if not e then
		return
	end
	local w = grid.cellW
	local r = UI.RARITY[e.rarity] or UI.RARITY.Common
	-- Legendary and up: a thicker stroke in the rarity colour (the tag's shape + word stay the cue)
	c.stroke.Thickness = if e.rank >= 4 then 3.5 else 2
	c.stroke.Color = if e.rank >= 4 then UI.familyColor(r.color) else UI.LINE
	-- art: a tile in the family colour with the icon on it; an icon that fails without a glyph leaves the plain tile
	-- (never a word: the name is the cell's only label)
	local fam = e.family and UI.FAMILY[e.family]
	local iconName = if e.kind == "egg" then "egg" elseif e.kind == "decor" then "green" else ((fam and fam.icon) or "box")
	local tile = UI.new("Frame", { Name = "Art", BackgroundColor3 = UI.familyColor(if e.kind == "egg" then "amber" elseif e.kind == "decor" then "green" else ((fam and fam.color) or "slate")), BackgroundTransparency = 0.25, Position = UDim2.fromOffset(8, 10), Size = UDim2.fromOffset(46, 46), Parent = c.content })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 10), Parent = tile })
	UI.new("UIStroke", { Thickness = 2, Color = UI.LINE, Parent = tile })
	local ic = UI.icon(iconName, 38)
	ic.Position = UDim2.fromOffset(4, 4)
	ic.Parent = tile
	addThumb(tile, ic, e) -- the real art when a preview slot is free (static, lazy, capped)
	-- count (always shown, also "x1")
	local countText = if e.kind == "roads" then "Free" else "x" .. tostring(e.count) -- M13P2 B54
	local cw = math.max(34, textWidth(countText, 14) + 8)
	local pill = UI.new("Frame", { Name = "Count", BackgroundColor3 = UI.LINE, BackgroundTransparency = 0.1, AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -6, 0, 5), Size = UDim2.fromOffset(cw, 20), Parent = c.content })
	UI.new("UICorner", { CornerRadius = UDim.new(0, 8), Parent = pill })
	UI.label(countText, 14, { Name = "N", Size = UDim2.fromScale(1, 1), Parent = pill })
	-- name: one line, shrinks to 13 px, then cut with an ellipsis
	local nameW = w - 60 - cw - 12
	local name = UI.label(e.name, 16, { Name = "Name", Position = UDim2.fromOffset(60, 3), Size = UDim2.fromOffset(nameW, 21), TextXAlignment = Enum.TextXAlignment.Left, Parent = c.content })
	local size = 16
	while size > 13 and textWidth(e.name, size) > nameW do
		size -= 1
	end
	name.TextSize = size
	name.TextTruncate = Enum.TextTruncate.AtEnd
	-- line 2: rarity (shape + word, the one rarity badge) and the theme word
	if e.kind == "roads" then
		-- M13P2 B54: no rarity, no theme: what a road costs, in plain words
		UI.label("Uses building space", 13, { Name = "Theme", Position = UDim2.fromOffset(60, 25), Size = UDim2.fromOffset(math.max(0, w - 68), 20), TextXAlignment = Enum.TextXAlignment.Left, TextTruncate = Enum.TextTruncate.AtEnd, Parent = c.content })
	else
		local rf, rw = UI.rarityInline(e.rarity, 16, 13, if e.kind == "egg" then "Up to " else nil)
		rf.Position = UDim2.fromOffset(60, 25)
		rf.Parent = c.content
		local themeX = 60 + rw + 8
		-- M14 P4 DC1: a decoration shows its group word (Garden / Street / Lights / Winter), not a theme word
		local word = if e.kind == "decor" then ((e.group and Decor.GROUP_WORD and Decor.GROUP_WORD[e.group]) or "Decor") else themeWord(e.theme)
		UI.label(word, 13, { Name = "Theme", Position = UDim2.fromOffset(themeX, 25), Size = UDim2.fromOffset(math.max(0, w - themeX - 8), 20), TextXAlignment = Enum.TextXAlignment.Left, TextTruncate = Enum.TextTruncate.AtEnd, Parent = c.content })
	end
	-- line 3: eggs: hatch time; buildings: family (Neighbor Likes); decor: "Decor"
	local third
	if e.kind == "egg" then
		third = if (e.hatchSeconds or 0) <= 0 then "Hatches right away" else "Hatches in " .. UI.hatchWord(e.hatchSeconds)
		if e.warming then
			third = "Finding a nest..." -- M12 B36: sent, the server has not answered yet
		end
	elseif e.kind == "decor" then
		third = "Decor"
	elseif e.kind == "roads" then
		third = "Tap, then drag on your land" -- M13P2 B54
	else
		third = (fam and fam.word or "Building") .. " building"
	end
	-- eggs: clock (always drawn: it has a glyph) + hatch time; other kinds: the text alone at the name's left edge
	local line3X = 60
	if e.kind == "egg" then
		local clock = UI.icon("clock", 16)
		clock.Position = UDim2.fromOffset(60, 47)
		clock.Parent = c.content
		line3X = 80
	elseif e.kind == "building" and fam then
		-- M14 Part 4 (K1): the building's class (Home / Shop / Park) as its icon + word, like the egg's clock line
		local ci = UI.icon(fam.icon, 16)
		ci.Name = "ClassIcon"
		ci.Position = UDim2.fromOffset(60, 47)
		ci.Parent = c.content
		line3X = 80
	end
	UI.label(third, 13, { Name = "Line3", Position = UDim2.fromOffset(line3X, 45), Size = UDim2.fromOffset(w - line3X - 8, 19), TextXAlignment = Enum.TextXAlignment.Left, TextColor3 = if e.kind == "egg" then Color3.fromRGB(255, 236, 160) else Color3.new(1, 1, 1), Parent = c.content })
	-- New (word, never a bare dot): over the art's top-left corner
	if openNew[e.base] or e.isNew then
		local nb = UI.new("Frame", { Name = "New", BackgroundColor3 = UI.familyColor("green"), Position = UDim2.fromOffset(2, 2), Size = UDim2.fromOffset(38, 18), ZIndex = 5, Parent = c.content })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 8), Parent = nb })
		UI.new("UIStroke", { Thickness = 2, Color = UI.LINE, Parent = nb })
		UI.label("New", 12, { Size = UDim2.fromScale(1, 1), ZIndex = 6, Parent = nb })
	end
	-- tutorial targets: "inv_<id>" per row; the first egg row is also reachable as "inv_egg"
	local first = false
	if e.kind == "egg" then
		first = true
		for j = 1, i - 1 do
			if grid.list[j] and grid.list[j].kind == "egg" then
				first = false
				break
			end
		end
	end
	UI.tagTarget(c.btn, if first then "inv_egg" else "inv_" .. tostring(e.id))
end

updateGrid = function(rebindAll: boolean)
	if not kit or gridHold then
		return
	end
	local sc = kit.scroller
	local viewH = sc.Size.Y.Offset
	local stride = CELL_H + GAP
	local n = #grid.list
	local first, last = math.huge, 0
	local y = sc.CanvasPosition.Y
	-- CanvasPosition is read both as design px and as drawn px (PhoneScale / Window's open tween scale the frame);
	-- the union of both windows is bound, which costs at most a few extra rows and never leaves a visible gap
	local absH = sc.AbsoluteWindowSize.Y
	local k = if absH > 0 and viewH > 0 then absH / viewH else 1
	for _, top in { y, y / math.max(k, 0.01) } do
		local r0 = math.max(0, math.floor(top / stride) - BUFFER)
		local r1 = math.floor((top + viewH) / stride) + BUFFER
		first = math.min(first, r0 * grid.cols + 1)
		last = math.max(last, math.min(n, (r1 + 1) * grid.cols))
	end
	if n == 0 then
		first, last = 1, 0
	end
	local leaving = {}
	for i in grid.active do
		if i < first or i > last then
			table.insert(leaving, i)
		end
	end
	for _, i in leaving do
		local c = grid.active[i]
		grid.active[i] = nil
		c.frame.Visible = false
		c.index = 0
		c.btn:SetAttribute("TutorialTarget", "")
		-- a pooled (hidden) cell never keeps a live 3D thumbnail: it frees its preview slot at once
		for _, d in c.content:GetDescendants() do
			if d.Name == "Thumb" then
				d:Destroy()
			end
		end
		table.insert(grid.free, c)
	end
	for i = first, last do
		local c = grid.active[i]
		if not c then
			c = table.remove(grid.free) or newCell()
			grid.active[i] = c
			bind(c, i)
			c.frame.Visible = true
		elseif rebindAll then
			bind(c, i)
		end
	end
end

local function setGridList(list: { any })
	local parts = { tostring(view.tab), tostring(view.theme), tostring(#list) }
	for _, e in list do
		table.insert(parts, e.key .. "=" .. tostring(e.count) .. (if openNew[e.base] then "*" else "") .. (if e.warming then "~" .. e.warming else ""))
	end
	local key = table.concat(parts, "|")
	grid.list = list
	local W = kit.areaW - 8 -- the scroll bar inset is always reserved
	grid.cols = math.max(1, math.floor((W + GAP) / (MIN_CELL_W + GAP)))
	grid.cellW = math.floor((W - (grid.cols - 1) * GAP) / grid.cols)
	local rows = math.ceil(#list / grid.cols)
	kit.scroller.CanvasSize = UDim2.fromOffset(0, math.max(0, rows * (CELL_H + GAP) - GAP))
	if key ~= grid.key then
		grid.key = key
		updateGrid(true)
	else
		updateGrid(false)
	end
end

local function buildTabs(s: any, tabs: { string })
	local key = view.tab .. "|" .. table.concat(tabs, ",")
	for _, t in tabs do
		for _, e in Inventory.entries(s, t) do
			if openNew[e.base] then
				key ..= "|" .. t .. "*"
				break
			end
		end
	end
	if kit.tabsKey == key then
		return
	end
	kit.tabsKey = key
	clearChildren(kit.tabs)
	local portrait = kit.portrait
	UI.new("UIListLayout", { FillDirection = if portrait then Enum.FillDirection.Horizontal else Enum.FillDirection.Vertical, Padding = UDim.new(0, 8), SortOrder = Enum.SortOrder.LayoutOrder, Parent = kit.tabs })
	for i, t in tabs do
		local sel = t == view.tab
		local width = if portrait then (if t == "buildings" then 124 else 92) else 116
		local holder = UI.new("Frame", { Name = "TabHolder_" .. t, BackgroundTransparency = 1, Size = UDim2.fromOffset(width, 59), LayoutOrder = i, Parent = kit.tabs })
		-- one word per tab, no icon (docs/UI_TRACE.md Worker 03 item 9)
		local b = UI.tab({ text = TAB_WORD[t], family = if sel then "cyan" else "slate", width = width, selected = sel, parent = holder, name = "Tab_" .. t, debounce = 0.15, onClick = function()
			view.tab, view.theme = t, nil
			resetScroll()
			render(State.state)
		end })
		if sel then
			-- the chosen tab also carries a white bar under it (never colour alone)
			UI.new("Frame", { Name = "Chosen", BackgroundColor3 = Color3.new(1, 1, 1), BorderSizePixel = 0, AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 56), Size = UDim2.new(0.6, 0, 0, 3), Parent = holder })
		end
		UI.tagTarget(b.Root, "inv_tab_" .. t)
		local hasNew = string.find(key, "|" .. t .. "*", 1, true) ~= nil
		if hasNew then
			local nb = UI.new("Frame", { Name = "New", BackgroundColor3 = UI.familyColor("green"), AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, 4, 0, -6), Size = UDim2.fromOffset(38, 18), ZIndex = 30, Parent = holder })
			UI.new("UICorner", { CornerRadius = UDim.new(0, 8), Parent = nb })
			UI.new("UIStroke", { Thickness = 2, Color = UI.LINE, Parent = nb })
			UI.label("New", 12, { Size = UDim2.fromScale(1, 1), ZIndex = 31, Parent = nb })
		end
	end
end

-- chip row: the sort chip first ("Rarest" / "Newest", one tap flips it; slate, never ticked, so it does not read as a
-- filter), then theme chips: "All" + one per theme present in the tab; the chosen one is filled, outlined white and
-- ticked. After a rebuild the chosen theme chip is scrolled into view.
-- M14 P4 DC1: the decor tab's chips are decoration groups (Decor.GROUPS / GROUP_WORD, filter on e.group); every other
-- tab keeps theme chips (filter on e.theme). The chosen chip's key lives in view.theme either way (a tab tap clears it).
local function filterKeyOf(e: any): string?
	if view.tab == "decor" then
		return e.group
	end
	return e.theme
end
local function filterWord(k: string): string
	if view.tab == "decor" then
		return (Decor.GROUP_WORD and Decor.GROUP_WORD[k]) or tostring(k)
	end
	return themeWord(k)
end

local function buildChips(present: { string }, showThemes: boolean, showSort: boolean)
	local key = tostring(view.theme) .. "|" .. tostring(view.sort) .. "|" .. tostring(showThemes) .. tostring(showSort) .. "|" .. table.concat(present, ",")
	if kit.chipsKey == key then
		return
	end
	kit.chipsKey = key
	clearChildren(kit.chips)
	local x = 0
	local selX: number?, selW = nil, 0
	if showSort then
		local word = SORT_WORD[view.sort] or "Rarest"
		local cw = math.max(72, math.ceil(math.max(textWidth("Rarest", 14), textWidth("Newest", 14))) + 20)
		local b = UI.new("TextButton", { Name = "Chip_sort", Text = "", AutoButtonColor = true, BackgroundColor3 = UI.familyColor("slate"), BackgroundTransparency = 0.05, Position = UDim2.fromOffset(x, 0), Size = UDim2.fromOffset(cw, 48), Parent = kit.chips })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 14), Parent = b })
		UI.new("UIStroke", { Thickness = 2, Color = UI.LINE, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = b })
		UI.label(word, 14, { Name = "Sort", Size = UDim2.fromScale(1, 1), Parent = b })
		b.MouseButton1Click:Connect(UI.debounce(function()
			view.sort = if view.sort == "newest" then "rarest" else "newest"
			memo.sort = view.sort
			resetScroll()
			render(State.state)
		end, 0.15))
		UI.tagTarget(b, "inv_sort")
		x += cw + 6
		if showThemes then
			UI.new("Frame", { Name = "Divider", BackgroundColor3 = UI.LINE, BorderSizePixel = 0, Position = UDim2.fromOffset(x, 10), Size = UDim2.fromOffset(2, 28), Parent = kit.chips })
			x += 8
		end
	end
	local function chip(word: string, theme: string?)
		local sel = view.theme == theme
		local cw = math.max(56, math.ceil(textWidth(word, 14)) + 18 + (if sel then 18 else 0))
		local b = UI.new("TextButton", { Name = "Chip_" .. (theme or "all"), Text = "", AutoButtonColor = true, BackgroundColor3 = if sel then UI.familyColor("cyan") else UI.LINE, BackgroundTransparency = if sel then 0.05 else 0.35, Position = UDim2.fromOffset(x, 0), Size = UDim2.fromOffset(cw, 48), Parent = kit.chips })
		UI.new("UICorner", { CornerRadius = UDim.new(0, 14), Parent = b })
		UI.new("UIStroke", { Thickness = if sel then 3 else 2, Color = if sel then Color3.new(1, 1, 1) else UI.LINE, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = b })
		local cx = 9
		if sel then
			local chk = UI.shape("check", 16, Color3.new(1, 1, 1))
			chk.Position = UDim2.fromOffset(cx, 16)
			chk.Parent = b
			cx += 18
		end
		-- the theme word is the chip's one label (no theme icon)
		UI.label(word, 14, { Position = UDim2.fromOffset(cx, 0), Size = UDim2.new(1, -cx - 6, 1, 0), TextXAlignment = Enum.TextXAlignment.Left, Parent = b })
		b.MouseButton1Click:Connect(UI.debounce(function()
			view.theme = if view.theme == theme then nil else theme
			resetScroll()
			render(State.state)
		end, 0.15))
		UI.tagTarget(b, "inv_chip_" .. (theme or "all"))
		if sel then
			selX, selW = x, cw
		end
		x += cw + 6
	end
	if showThemes then
		chip("All", nil)
		for _, t in present do
			chip(filterWord(t), t)
		end
	end
	-- the row scrolls sideways when the chips are wider than the area (portrait with all three themes + a tick)
	local rowW = math.max(0, x - 6)
	kit.chips.CanvasSize = UDim2.fromOffset(rowW, 0)
	if selX then
		local vw = kit.areaW
		local cx = kit.chips.CanvasPosition.X
		if selX + selW <= vw then
			cx = 0 -- fits on the first screen (with the sort chip): show the row from its start
		elseif selX < cx or selX + selW > cx + vw then
			cx = selX - 8
		end
		kit.chips.CanvasPosition = Vector2.new(math.clamp(cx, 0, math.max(0, rowW - vw)), 0)
	end
end

render = function(s: any)
	if not kit or type(s) ~= "table" then
		return
	end
	-- tabs: Eggs and Buildings always; Decor only when the player has decor in storage
	local tabs = { "eggs", "buildings" }
	local decorList = Inventory.entries(s, "decor")
	if #decorList > 0 then
		table.insert(tabs, "decor")
	elseif view.tab == "decor" then
		view.tab = "buildings"
	end
	buildTabs(s, tabs)
	-- egg count chip in the header: "2/6" (shelf cap)
	if kit.countChip then
		local t = Inventory.eggsWaiting(s) .. "/" .. tostring(Config.SHELF_CAP)
		if kit.countChip.Label.Text ~= t then
			kit.countChip.Label.Text = t
		end
	end
	local all = Inventory.entries(s, view.tab)
	local present, seenTheme = {}, {}
	for _, e in all do
		local k = filterKeyOf(e)
		if k ~= nil and not seenTheme[k] then -- M13P2 B54: the Roads row has no theme (and no group)
			seenTheme[k] = true
		end
	end
	-- filters: the active shop ladder (Buildings.THEMES), then retired themes (Buildings.RETIRED_THEMES), then anything
	-- else (an old "classic" value, an id this client does not know) by name; a theme only gets a chip when this tab
	-- holds something of it, so a retired theme appears exactly when the player still owns something from it
	local known: { [string]: boolean } = {}
	local orders = if view.tab == "decor" then { Decor.GROUPS or {} } else { THEME_ORDER, (type(Buildings.RETIRED_THEMES) == "table" and Buildings.RETIRED_THEMES) or {} }
	for _, order in orders do
		for _, t in order do
			if type(t) == "string" and not known[t] then
				known[t] = true
				if seenTheme[t] then
					table.insert(present, t)
				end
			end
		end
	end
	local rest = {}
	for t in seenTheme do
		if not known[t] then
			table.insert(rest, t)
		end
	end
	table.sort(rest, function(a, b)
		local wa, wb = filterWord(a), filterWord(b)
		if wa ~= wb then
			return wa < wb
		end
		return tostring(a) < tostring(b)
	end)
	for _, t in rest do
		table.insert(present, t)
	end
	if view.theme and not seenTheme[view.theme] then
		view.theme = nil
	end
	-- theme chips when the tab holds 2+ themes; the sort chip when it holds 2+ rows
	local showThemes, showSort = #present >= 2, #all >= 2
	local showChips = showThemes or showSort
	kit.chips.Visible = showChips
	if showChips then
		buildChips(present, showThemes, showSort)
	else
		kit.chipsKey = nil
	end
	local top = if showChips then 56 else 0
	kit.scroller.Position = UDim2.fromOffset(0, top)
	kit.scroller.Size = UDim2.fromOffset(kit.areaW, kit.areaH - top)
	local list = {}
	for _, e in all do
		if view.theme == nil or filterKeyOf(e) == view.theme or e.kind == "roads" then
			table.insert(list, e)
		end
	end
	kit.scroller.Visible = #list > 0
	kit.empty.Visible = #list == 0
	kit.empty.Position = UDim2.fromOffset(0, top)
	if #list == 0 then
		kit.empty.Text = if #all > 0 and view.theme then "Nothing from " .. filterWord(view.theme) .. " here yet." else EMPTY[view.tab]
	end
	setGridList(list)
	if memoWritable() then
		memo.tab, memo.theme, memo.sort = view.tab, view.theme, view.sort
	end
end

local function build()
	local portrait = UI.isPortrait()
	local w, h = if portrait then 366 else 660, if portrait then 640 else 340
	kit = host.makeKit("Inventory", w, h)
	kit.portrait = portrait
	kit.setOffset(host.modalOffset(h))
	local panel = host.panel(kit, "Inventory", "cyan", w, h)
	kit.panel = panel
	local title = panel.Title or (panel.Head and panel.Head:FindFirstChild("Title"))
	if title and title:IsA("GuiObject") then
		UI.new("UISizeConstraint", { MinSize = Vector2.new(120, 0), Parent = title }) -- same pack fitTitle guard as the shop
	end
	-- egg count: one label; the egg icon is decoration (it hides cleanly and the number re-centres if it fails)
	kit.countChip = UI.chip({ text = "0/" .. tostring(Config.SHELF_CAP), icon = "egg", family = "slate", width = 96, parent = panel.Tools, name = "EggCount", layoutOrder = 1 })
	local body = panel.Body
	local bodyW = panel.BodyWidth or (w - 40)
	local bodyH = if body.Size.Y.Scale == 0 and body.Size.Y.Offset > 0 then body.Size.Y.Offset else h - 104
	kit.bodyW, kit.bodyH = bodyW, bodyH
	if portrait then
		kit.tabs = UI.new("Frame", { Name = "Tabs", BackgroundTransparency = 1, Size = UDim2.fromOffset(bodyW, 59), Parent = body })
		kit.areaW, kit.areaH = bodyW, bodyH - 67
		kit.area = UI.new("Frame", { Name = "Area", BackgroundTransparency = 1, Position = UDim2.fromOffset(0, 67), Size = UDim2.fromOffset(kit.areaW, kit.areaH), Parent = body })
	else
		kit.tabs = UI.new("Frame", { Name = "Tabs", BackgroundTransparency = 1, Size = UDim2.fromOffset(116, bodyH), Parent = body })
		kit.areaW, kit.areaH = bodyW - 128, bodyH
		kit.area = UI.new("Frame", { Name = "Area", BackgroundTransparency = 1, Position = UDim2.fromOffset(128, 0), Size = UDim2.fromOffset(kit.areaW, kit.areaH), Parent = body })
	end
	kit.chips = UI.new("ScrollingFrame", {
		Name = "Chips", BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromOffset(kit.areaW, 52), Visible = false,
		ScrollingDirection = Enum.ScrollingDirection.X, CanvasSize = UDim2.new(), ScrollBarThickness = 3,
		ElasticBehavior = Enum.ElasticBehavior.WhenScrollable, Parent = kit.area,
	})
	local sc = UI.new("ScrollingFrame", {
		Name = "Grid", BackgroundTransparency = 1, BorderSizePixel = 0, Size = UDim2.fromOffset(kit.areaW, kit.areaH),
		ScrollingDirection = Enum.ScrollingDirection.Y, AutomaticCanvasSize = Enum.AutomaticSize.None, CanvasSize = UDim2.new(),
		ScrollBarThickness = 6, ScrollBarImageColor3 = Color3.new(1, 1, 1), VerticalScrollBarInset = Enum.ScrollBarInset.Always,
		ElasticBehavior = Enum.ElasticBehavior.WhenScrollable, ScrollingEnabled = true, ClipsDescendants = true, Parent = kit.area,
	})
	kit.scroller = sc
	sc:GetPropertyChangedSignal("CanvasPosition"):Connect(function()
		lastScroll = os.clock()
		if not restoring and memoWritable() and os.clock() >= memoGuardUntil and Inventory.isOpen() then
			memo.scroll = sc.CanvasPosition.Y -- the session memory follows the player's scroll
		end
		updateGrid(false)
	end)
	sc:GetPropertyChangedSignal("AbsoluteWindowSize"):Connect(function()
		updateGrid(false)
	end)
	kit.empty = UI.label("", 17, { Name = "Empty", Size = UDim2.fromOffset(kit.areaW, 60), TextWrapped = true, Visible = false, Parent = kit.area })
	grid.active, grid.free, grid.key = {}, {}, ""
	kit.tabsKey, kit.chipsKey = nil, nil
end

-- first open of a session (R3): Buildings when anything is in storage, else Eggs
local function firstTab(s: any): string
	local _, buildings = Inventory.sources(s)
	return if next(buildings) ~= nil then "buildings" else "eggs"
end

-- index of the row for `id` in the current (filtered, sorted) list
local function indexOf(id: string): number?
	for i, e in grid.list do
		if e.id == id then
			return i
		end
	end
	return nil
end

function Inventory.isOpen(): boolean
	return kit ~= nil and host ~= nil and host.isOpen(kit)
end

function Inventory.open(tab: string?, opts: any?)
	if not host then
		warn("[HAC] Inventory.open before Hud.start")
		return
	end
	opts = opts or {}
	local s = State.state
	local portrait = UI.isPortrait()
	if not kit or kit.portrait ~= portrait then
		if kit then
			kit.Root:Destroy()
		end
		build()
	end
	view.cradle = tonumber(opts.cradle)
	view.preview = tonumber(opts.preview) or 0
	view.sort = memo.sort
	-- R3: a plain open restores the session memory (tab, chip, scroll); an open for a named tab restores the chip and
	-- scroll only when it is the remembered tab (the phone-turn reopen); a cradle's "Add egg" open and a preview start
	-- fresh and leave the memory alone; a pending Blueprint Book pick lands on that building's row
	if pendingFocus and os.clock() - pendingFocus.at > 300 then
		pendingFocus = nil
	end
	local focus = if pendingFocus and view.cradle == nil and view.preview == 0 and (tab == nil or tab == "buildings") then pendingFocus.id else nil
	if focus then
		-- fix pass B (QA-B bug 5): a focus request is used ONCE, by this open, and only while that building is still
		-- stored; otherwise this open is a plain one (remembered tab) and the request is gone either way
		pendingFocus = nil
		local stored = s and type(s.storage) == "table" and tonumber(s.storage[focus]) or 0
		if (stored or 0) <= 0 then
			focus = nil
		end
	end
	local restore = false
	if view.preview > 0 then
		view.tab = if tab and TAB_WORD[tab] then tab else "buildings"
	elseif view.cradle then
		view.tab = if tab and TAB_WORD[tab] then tab else "eggs"
	elseif focus then
		view.tab = "buildings"
		restore = memo.tab == "buildings"
	elseif tab and TAB_WORD[tab] then
		view.tab = tab
		restore = tab == memo.tab
	elseif memo.tab then
		view.tab, restore = memo.tab, true
	else
		view.tab = firstTab(s)
	end
	view.theme = if restore then memo.theme else nil
	if focus and view.theme then
		-- keep the remembered chip only when the picked building is in it
		local b = Buildings.byId[focus]
		if not (b and UI.themeKey(b.theme) == view.theme) then
			view.theme = nil
		end
	end
	-- New pills: everything above the last-open snapshot; then the snapshot moves to now
	openNew = {}
	for key, c in lastCounts do
		if c > (seen[key] or 0) then
			openNew[key] = true
		end
	end
	seen = table.clone(lastCounts)
	kit.tabsKey, kit.chipsKey = nil, nil
	grid.key = ""
	-- render with the grid held, then put the scroll where it belongs (clamped to the rebuilt list), then bind the rows
	-- once at that spot (rows placed or hatched since the last open are simply gone; the clamp covers a shorter list)
	restoring, gridHold = true, true
	kit.scroller.CanvasPosition = Vector2.zero
	local wantTab, wantTheme = view.tab, view.theme
	local ok, err = pcall(render, s)
	-- the remembered chip emptied out (render fell back to All) or the tab went away: that scroll belongs to another list
	local y = if restore and view.tab == wantTab and view.theme == wantTheme then memo.scroll else 0
	if ok and focus then
		local i = indexOf(focus)
		if i then
			y = math.max(0, ((i - 1) // grid.cols) * (CELL_H + GAP) - 8)
			pendingFocus = nil
		end
	end
	local maxY = math.max(0, kit.scroller.CanvasSize.Y.Offset - kit.scroller.Size.Y.Offset)
	y = math.clamp(y, 0, maxY)
	kit.scroller.CanvasPosition = Vector2.new(0, y)
	restoring, gridHold = false, false
	if memoWritable() then
		memo.scroll = y
	end
	memoGuardUntil = os.clock() + 0.5
	updateGrid(true)
	if not ok then
		warn("[HAC] Inventory render: " .. tostring(err))
	end
	host.openModal(kit, { scrim = true, closeOnScrim = true, animate = not UI.Motion.reduced })
	if view.cradle then
		host.toast("Pick an egg for cradle " .. view.cradle, 3)
	end
	Inventory.opened = (Inventory.opened or 0) + 1
end

function Inventory.close()
	if Inventory.isOpen() and host then
		host.closeModal()
	end
end

-- state push: New bookkeeping always; the open menu re-renders (rows rebind only when their data changed)
function Inventory.refresh(s: any)
	Inventory.noteState(s)
	if Inventory.isOpen() and not (host.holdPending and host.holdPending()) then
		render(s)
	end
end

-- scroll so the row for `id` (building / decor id or egg type) is on screen (tutorial pointer targets)
-- (a remembered theme chip that hides the row is dropped to All first, so the pointed-at row can be shown)
function Inventory.ensureVisible(id: string)
	if not kit then
		return
	end
	local i = indexOf(id)
	if not i and view.theme and Inventory.isOpen() then
		for _, e in Inventory.entries(State.state, view.tab) do
			if e.id == id then
				view.theme = nil
				resetScroll()
				render(State.state)
				i = indexOf(id)
				break
			end
		end
	end
	if i then
		local row = (i - 1) // grid.cols
		local stride = CELL_H + GAP
		local y = row * stride
		local top = kit.scroller.CanvasPosition.Y
		local viewH = kit.scroller.Size.Y.Offset
		if y < top or y + CELL_H > top + viewH then
			kit.scroller.CanvasPosition = Vector2.new(0, math.max(0, y - 8))
		end
		updateGrid(false)
	end
end

-- Blueprint Book pick (Hud): the next open lands on this building's row (Buildings tab; the chip falls back to All
-- when it would hide the row). If the menu is open right now, it moves there at once.
function Inventory.focus(id: string)
	if type(id) ~= "string" or id == "" then
		return
	end
	pendingFocus = { id = id, at = os.clock() }
	if Inventory.isOpen() and memoWritable() then
		if view.tab ~= "buildings" then
			view.tab, view.theme = "buildings", nil
			resetScroll()
			render(State.state)
		end
		Inventory.ensureVisible(id)
		if indexOf(id) then
			pendingFocus = nil
		end
	end
end

function Inventory.debugInfo(): any
	local active, rows = 0, {}
	for i, c in grid.active do
		active += 1
		local e = grid.list[i]
		if e and #rows < 12 then
			table.insert(rows, { i = i, key = e.key, name = e.name, count = e.count, theme = e.theme, rarity = e.rarity, new = openNew[e.base] == true, warming = e.warming or 0, drawn = { x = c.frame.AbsolutePosition.X, y = c.frame.AbsolutePosition.Y, w = c.frame.AbsoluteSize.X, h = c.frame.AbsoluteSize.Y } })
		end
	end
	local tabs = {}
	if kit then
		for _, c in kit.tabs:GetChildren() do
			if c:IsA("GuiObject") then
				table.insert(tabs, c.Name)
			end
		end
	end
	-- R3 QA fields: scroll (design px), the first row whose cell shows in the window
	local scrollY = if kit then kit.scroller.CanvasPosition.Y else 0
	local stride = CELL_H + GAP
	local firstRow = math.floor(scrollY / stride)
	if scrollY - firstRow * stride >= CELL_H then
		firstRow += 1 -- the window starts in the gap below that row
	end
	local firstEntry = grid.list[firstRow * grid.cols + 1]
	return {
		chip = view.theme or "all", sort = view.sort, scrollY = scrollY, firstVisibleId = firstEntry and firstEntry.id or false,
		livePreviews = livePreviews, focusPending = pendingFocus and pendingFocus.id or false,
		memo = { tab = memo.tab or false, theme = memo.theme or false, sort = memo.sort, scroll = memo.scroll },
		open = Inventory.isOpen(), tab = view.tab, theme = view.theme or false, warming = table.clone(warming),
		cradle = view.cradle or false, preview = view.preview, entries = #grid.list, cols = grid.cols, cellW = grid.cellW,
		cellH = CELL_H, activeCells = active, pooled = #grid.free, canvasH = kit and kit.scroller.CanvasSize.Y.Offset or 0,
		viewH = kit and kit.scroller.Size.Y.Offset or 0, area = kit and { w = kit.areaW, h = kit.areaH } or false,
		portrait = kit and kit.portrait or false, tabs = tabs, hasNew = Inventory.hasNew(), rows = rows,
		empty = kit and kit.empty.Visible and kit.empty.Text or false, lastAction = Inventory.lastAction or false,
		opened = Inventory.opened or 0,
	}
end

-- M12 B36 Studio-only QA hook (HOOK label, no injected input): LocalPlayer.HAC_InventoryTap:Invoke(id, tab?) runs the
-- row's own tap handler (what a click on the row does) for that egg type / building id in tab "eggs" (default) or
-- "buildings"; returns false when no such row
if game:GetService("RunService"):IsStudio() then
	local tap = Instance.new("BindableFunction")
	tap.Name = "HAC_InventoryTap"
	tap.OnInvoke = function(id: any, tab: any): boolean
		for _, e in Inventory.entries(State.state, if tab == "buildings" or tab == "decor" then tab else "eggs") do -- M13P2 B54: "decor" (Roads row)
			if e.id == id then
				activate(e)
				return true
			end
		end
		return false
	end
	tap.Parent = game:GetService("Players").LocalPlayer
end

return Inventory
