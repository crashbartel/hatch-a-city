--!strict
-- Playtest console (owner, 2026-11-18): press F2, type a command, press Enter ("help" lists them). Commands run on the
-- server (src/server/Console.luau) through the remote HAC_Console; "time" and "clear" are handled here.
-- Where it exists: Studio, and the private playtest place for the admins the server marks (src/shared/Playtest.luau,
-- Main.server.luau). This is the game's only text box (tools/qa_static.py S2 exempts this file): what is typed goes to
-- the server and is shown back only to the same player.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")
local TextService = game:GetService("TextService")

local PlaytestConsole = {}

local TEXT_WIDTH, WINDOW_HEIGHT = 568, 264 -- the 600 x 320 frame less its margins, scroll bar and the input row
local KEEP_LINES = 60 -- a TextLabel holds 16,384 characters at most
local HOURS: { [string]: number } = { day = 12, night = 23 }

function PlaytestConsole.start(Sky: any)
	local remote = ReplicatedStorage:WaitForChild("HAC_Console", 10) :: RemoteFunction?
	if not remote then
		return
	end
	local player = Players.LocalPlayer
	if not player:GetAttribute("HAC_Console") then -- the server sets it only for players who may use the console
		player:GetAttributeChangedSignal("HAC_Console"):Wait()
	end
	local gui = Instance.new("ScreenGui")
	gui.Name = "HAC_PlaytestConsole"
	gui.ResetOnSpawn = false
	gui.DisplayOrder = 1000
	gui.Enabled = false

	local frame = Instance.new("Frame")
	frame.AnchorPoint = Vector2.new(0, 1)
	frame.Position = UDim2.new(0, 12, 1, -12)
	frame.Size = UDim2.fromOffset(600, 320)
	frame.BackgroundColor3 = Color3.fromRGB(18, 20, 28)
	frame.BackgroundTransparency = 0.1
	frame.BorderSizePixel = 0
	frame.Parent = gui

	local scroll = Instance.new("ScrollingFrame")
	scroll.Position = UDim2.fromOffset(8, 8)
	scroll.Size = UDim2.new(1, -16, 1, -56)
	scroll.BackgroundTransparency = 1
	scroll.BorderSizePixel = 0
	scroll.ScrollBarThickness = 6
	scroll.CanvasSize = UDim2.new()
	scroll.Parent = frame

	local log = Instance.new("TextLabel")
	log.Size = UDim2.fromOffset(TEXT_WIDTH, 0)
	log.BackgroundTransparency = 1
	log.Font = Enum.Font.Code
	log.TextSize = 15
	log.TextColor3 = Color3.fromRGB(230, 235, 245)
	log.TextXAlignment = Enum.TextXAlignment.Left
	log.TextYAlignment = Enum.TextYAlignment.Top
	log.TextWrapped = true
	log.Parent = scroll

	local box = Instance.new("TextBox")
	box.Position = UDim2.new(0, 8, 1, -40)
	box.Size = UDim2.new(1, -16, 0, 32)
	box.BackgroundColor3 = Color3.fromRGB(40, 44, 58)
	box.BorderSizePixel = 0
	box.Font = Enum.Font.Code
	box.TextSize = 16
	box.TextColor3 = Color3.new(1, 1, 1)
	box.PlaceholderText = "command, then Enter (help)   F2 closes"
	box.TextXAlignment = Enum.TextXAlignment.Left
	box.ClearTextOnFocus = false
	box.Text = ""
	box.Parent = frame

	local lines = { "Playtest console. Type help" }
	local function show(text: string)
		for _, l in string.split(text, "\n") do
			table.insert(lines, l)
		end
		while #lines > KEEP_LINES do
			table.remove(lines, 1)
		end
		log.Text = table.concat(lines, "\n")
		-- sized by hand: AutomaticSize measured the wrapped text short, so the newest lines fell out of view
		local h = TextService:GetTextSize(log.Text, log.TextSize, log.Font, Vector2.new(TEXT_WIDTH, 1e5)).Y
		log.Size = UDim2.fromOffset(TEXT_WIDTH, h)
		scroll.CanvasSize = UDim2.fromOffset(0, h)
		scroll.CanvasPosition = Vector2.new(0, math.max(0, h - WINDOW_HEIGHT)) -- newest line in view
	end
	show("")

	local function run(line: string)
		local words = string.split(string.lower((string.gsub(line, "^%s+", ""))), " ")
		if words[1] == "clear" then
			table.clear(lines)
			show("")
			return
		end
		show("> " .. line)
		if words[1] == "time" then
			local w = words[2] or ""
			if w ~= "auto" and not HOURS[w] then
				show("time day | night | auto")
				return
			end
			Sky.hold("console", HOURS[w]) -- nil (auto) releases the hold
			show(if w == "auto" then "Sky follows the real cycle again" else "Sky held at " .. w)
			return
		end
		local ok, out = pcall(function(): any
			return (remote :: RemoteFunction):InvokeServer(line)
		end)
		show(if ok then tostring(out) else "Error: " .. tostring(out))
	end

	box.FocusLost:Connect(function(enter: boolean)
		if not enter then
			return
		end
		local line = box.Text
		box.Text = ""
		if string.match(line, "%S") then
			run(line)
		end
		if gui.Enabled then
			box:CaptureFocus()
		end
	end)
	UserInputService.InputBegan:Connect(function(input: InputObject)
		if input.KeyCode == Enum.KeyCode.F2 then
			gui.Enabled = not gui.Enabled
			if gui.Enabled then
				box:CaptureFocus()
			else
				box:ReleaseFocus()
			end
		end
	end)
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
end

return PlaytestConsole
