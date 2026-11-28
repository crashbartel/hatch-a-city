--!strict
-- M14 P3 N1 (contract docs/M14_PART3_CONTRACT.md 4.3): the City Level badge above every avatar's name, "City Lv N".
-- Drawn on this client from the replicated attribute CityLevel of ReplicatedStorage.HAC.Leaderboard.u<UserId> (written by
-- src/server/Leaderboard.luau); no remote, no per-frame work. Event-driven only: entry added / removed, the CityLevel
-- attribute, players added / removed, character added / removing, the head's transparency, the humanoid dying.
-- Look: the HUD's City Level chip (Hud.luau buildLevelCard: UI.chip family "amber", white text, Line stroke), drawn
-- smaller (SCALE) on a BillboardGui adorned to the head, a fixed pixel size so it reads the same up to MaxDistance =
-- the name display distance (StarterPlayer.NameDisplayDistance, 100). It sits PIXEL_GAP px above a point STUDS_UP
-- studs over the head so it stays clear of Roblox's own name label at near and far distances. No other number, no
-- typed text. Your own badge is drawn for you exactly as others see it.
-- Hidden when: no entry / no valid level (never "City Lv 0"), no character or head, the head hidden (Transparency or
-- LocalTransparencyModifier >= HIDE_AT, e.g. first person), the humanoid dead. Removed with the character / player.
-- One BillboardGui per shown avatar (+ the chip's own instances), parented to PlayerGui (ResetOnSpawn = false).
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Nameplates = {}

Nameplates.SCALE = 0.8 -- of the HUD's "sm" chip (51 design px tall -> about 41 px; text 16 -> about 13 px)
Nameplates.STUDS_UP = 1.6 -- above the head's centre (head about 1.2 studs tall; clears most hair / hats up close)
Nameplates.PIXEL_GAP = 30 -- px between the anchor point and the badge's bottom: room for Roblox's name label
Nameplates.HIDE_AT = 0.95
Nameplates.DEFAULT_DISTANCE = 100

-- Pure: the badge words for a CityLevel attribute value, or nil (no badge) for nil / garbage / below 1.
function Nameplates.badgeText(level: any): string?
	if type(level) ~= "number" or level ~= level or level < 1 or level >= math.huge then
		return nil
	end
	return "City Lv " .. tostring(math.floor(level))
end

-- Pure: the entry name of a user id ("u<UserId>", the server's key) or nil.
function Nameplates.keyOf(userId: any): string?
	if type(userId) ~= "number" or userId ~= userId then
		return nil
	end
	return "u" .. tostring(userId)
end

type Rec = {
	key: string,
	model: Model?,
	entry: Instance?,
	gui: BillboardGui?,
	chip: any,
	text: string?,
	charConns: { RBXScriptConnection },
	entryConns: { RBXScriptConnection },
}

local recs: { [string]: Rec } = {}
local UI: any = nil
local playerGui: Instance? = nil
local started = false

local function rec(key: string): Rec
	local r = recs[key]
	if not r then
		r = { key = key, model = nil, entry = nil, gui = nil, chip = nil, text = nil, charConns = {}, entryConns = {} }
		recs[key] = r
	end
	return r :: Rec
end

local function disconnect(list: { RBXScriptConnection })
	for _, c in list do
		c:Disconnect()
	end
	table.clear(list)
end

local function dropGui(r: Rec)
	if r.gui then
		r.gui:Destroy()
	end
	r.gui, r.chip, r.text = nil, nil, nil
end

local function maxDistance(): number
	local lp = Players.LocalPlayer
	local d = lp and lp.NameDisplayDistance
	return if type(d) == "number" and d > 0 then d else Nameplates.DEFAULT_DISTANCE
end

local function headOf(r: Rec): BasePart?
	local m = r.model
	if not (m and m.Parent) then
		return nil
	end
	local h = m:FindFirstChild("Head")
	return if h and h:IsA("BasePart") then h else nil
end

local function visible(r: Rec): boolean
	local head = headOf(r)
	if not head then
		return false
	end
	if head.Transparency >= Nameplates.HIDE_AT or head.LocalTransparencyModifier >= Nameplates.HIDE_AT then
		return false
	end
	local hum = (r.model :: Model):FindFirstChildOfClass("Humanoid")
	return not (hum and hum.Health <= 0)
end

local function build(r: Rec, text: string, head: BasePart)
	dropGui(r)
	local gui = Instance.new("BillboardGui")
	gui.Name = "HAC_CityLv_" .. r.key
	gui.ResetOnSpawn = false
	gui.Active = false
	gui.AlwaysOnTop = false
	gui.LightInfluence = 0
	gui.MaxDistance = maxDistance()
	gui.StudsOffsetWorldSpace = Vector3.new(0, Nameplates.STUDS_UP, 0)
	gui.SizeOffset = Vector2.new(0, 0.5) -- the gui's bottom edge at the anchor point
	local chip = UI.chip({ text = text, icon = nil, family = "amber", name = "Chip" })
	local root = chip.Root :: GuiObject
	local w, h = root.Size.X.Offset, root.Size.Y.Offset
	local s = Nameplates.SCALE
	gui.Size = UDim2.fromOffset(math.ceil(w * s), math.ceil(h * s) + Nameplates.PIXEL_GAP)
	local holder = Instance.new("Frame")
	holder.Name = "Holder"
	holder.BackgroundTransparency = 1
	holder.Size = UDim2.fromOffset(w, h)
	local sc = Instance.new("UIScale")
	sc.Scale = s
	sc.Parent = holder
	root.Position = UDim2.fromOffset(0, 0)
	root.Active = false
	pcall(function()
		(root :: any).Interactable = false
	end)
	root.Parent = holder
	holder.Parent = gui
	gui.Adornee = head
	gui.Enabled = visible(r)
	gui.Parent = playerGui
	r.gui, r.chip, r.text = gui, chip, text
end

-- the one place that decides what is drawn for a key
local function update(r: Rec)
	local text = Nameplates.badgeText(if r.entry then r.entry:GetAttribute("CityLevel") else nil)
	local head = headOf(r)
	if not (text and head and UI and playerGui) then
		dropGui(r)
		return
	end
	if r.gui and r.gui.Parent and r.text == text and r.gui.Adornee == head then
		local on = visible(r)
		if r.gui.Enabled ~= on then
			r.gui.Enabled = on
		end
		return
	end
	local ok, err = pcall(build, r, text, head)
	if not ok then
		dropGui(r)
		warn("[HAC] Nameplates: " .. tostring(err))
	end
end

local function forget(r: Rec)
	if r.model == nil and r.entry == nil then
		dropGui(r)
		recs[r.key] = nil
	end
end

-- an avatar model for a key (a player's character), or nil when it is gone
local function setModel(key: string, model: Model?)
	local r = rec(key)
	disconnect(r.charConns)
	r.model = model
	if model then
		local function watchHead(head: Instance)
			if head:IsA("BasePart") then
				table.insert(r.charConns, head:GetPropertyChangedSignal("Transparency"):Connect(function()
					update(r)
				end))
				table.insert(r.charConns, head:GetPropertyChangedSignal("LocalTransparencyModifier"):Connect(function()
					update(r)
				end))
			end
		end
		local head = model:FindFirstChild("Head")
		if head then
			watchHead(head)
		end
		table.insert(r.charConns, model.ChildAdded:Connect(function(c)
			if c.Name == "Head" then
				watchHead(c)
				update(r)
			elseif c:IsA("Humanoid") then
				table.insert(r.charConns, (c :: Humanoid).Died:Connect(function()
					update(r)
				end))
			end
		end))
		table.insert(r.charConns, model.ChildRemoved:Connect(function(c)
			if c.Name == "Head" then
				update(r)
			end
		end))
		table.insert(r.charConns, model.AncestryChanged:Connect(function()
			update(r)
		end))
		local hum = model:FindFirstChildOfClass("Humanoid")
		if hum then
			table.insert(r.charConns, hum.Died:Connect(function()
				update(r)
			end))
		end
	end
	update(r)
	forget(r)
end

local function setEntry(key: string, entry: Instance?)
	local r = rec(key)
	disconnect(r.entryConns)
	r.entry = entry
	if entry then
		table.insert(r.entryConns, entry:GetAttributeChangedSignal("CityLevel"):Connect(function()
			update(r)
		end))
	end
	update(r)
	forget(r)
end

local function watchPlayer(player: Player)
	local key = Nameplates.keyOf(player.UserId)
	if not key then
		return
	end
	player.CharacterAdded:Connect(function(ch)
		setModel(key, ch)
	end)
	player.CharacterRemoving:Connect(function(ch)
		local r = recs[key]
		if r and r.model == ch then
			setModel(key, nil)
		end
	end)
	if player.Character then
		setModel(key, player.Character)
	end
end

function Nameplates.start()
	if started then
		return
	end
	started = true
	local lp = Players.LocalPlayer
	playerGui = lp:WaitForChild("PlayerGui")
	UI = require(script.Parent:WaitForChild("UI") :: any)
	Players.PlayerAdded:Connect(watchPlayer)
	Players.PlayerRemoving:Connect(function(player)
		local key = Nameplates.keyOf(player.UserId)
		if key and recs[key] then
			setModel(key, nil)
		end
	end)
	for _, p in Players:GetPlayers() do
		watchPlayer(p)
	end
	task.spawn(function()
		local board = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Leaderboard")
		board.ChildAdded:Connect(function(e)
			setEntry(e.Name, e)
		end)
		board.ChildRemoved:Connect(function(e)
			local r = recs[e.Name]
			if r and r.entry == e then
				setEntry(e.Name, nil)
			end
		end)
		for _, e in board:GetChildren() do
			setEntry(e.Name, e)
		end
	end)
	-- Studio only: a test seam (LocalPlayer.HAC_NameplatesDebug). "info" -> what is drawn; "bind" (key, model) adopts
	-- a model as the avatar of a key (test rigs; Play only); "unbind" (key). Not created in live servers.
	if RunService:IsStudio() then
		local hook = Instance.new("BindableFunction")
		hook.Name = "HAC_NameplatesDebug"
		hook.OnInvoke = function(cmd: string, a: any, b: any): any
			if cmd == "bind" and type(a) == "string" then
				setModel(a, if typeof(b) == "Instance" and b:IsA("Model") then b else nil)
				return true
			elseif cmd == "unbind" and type(a) == "string" then
				setModel(a, nil)
				return true
			elseif cmd == "info" then
				local out = {}
				for key, r in recs do
					local n = 0
					if r.gui then
						n = 1 + #r.gui:GetDescendants()
					end
					out[key] = {
						text = r.text or false,
						shown = (r.gui ~= nil and r.gui.Enabled) or false,
						instances = n,
						hasModel = r.model ~= nil,
						hasEntry = r.entry ~= nil,
						maxDistance = if r.gui then r.gui.MaxDistance else false,
					}
				end
				return out
			end
			return nil
		end
		hook.Parent = lp
	end
end

return Nameplates
