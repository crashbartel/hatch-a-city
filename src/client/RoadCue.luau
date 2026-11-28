--!nonstrict
-- M12 B32, reworked M14 S1: the client side of the moving road lanes (owner change 3; M14 owner: "quicker, smoother").
-- CLIENT ONLY. The server (src/server/RoadLanes.luau) builds one invisible belt per lane in Workspace.HAC_RoadLanes with
-- a "Surface" Texture whose +U points along the lane's travel. This module does two things:
-- 1. Surface: every render frame it slides each belt's texture at the belt's speed from one clock (server time, held
--    steady with os.clock), so the pattern is the same on every client and stands still under a rider. "Less motion"
--    (UI.Motion.reduced): the pattern stands still and stays readable; the ride itself still carries.
-- 2. Jump carry, own character only: the engine carries a standing rider, but a Humanoid in the air drops the belt's
--    speed (measured: lands 8.8 studs behind its belt spot at 20 studs/s). While the own character is in Jumping /
--    Freefall after leaving a belt, it is moved along by the belt speed it left (minus what its body still keeps), for
--    at most AIR_MAX s; any obstacle in the way (a blockcast), a teleport, landing, death or a seat ends it. Other
--    players' characters are never touched (each client owns its own character), and Less motion does not change it.
-- Probe (tools only): with the attribute Profile = true on this ModuleScript, the script time of both parts is summed
-- into ProfSum, the worst single call into ProfMax (seconds), and ProfN counts Heartbeat frames.

local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UI = require(ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Client"):WaitForChild("UI"))

local RoadCue = {}

local RESCAN = 2 -- seconds between scans for (streamed-in / rebuilt) belts
local AIR_MAX = 1.5 -- seconds: longest jump / fall that keeps the belt speed
local AIRBORNE = { [Enum.HumanoidStateType.Jumping] = true, [Enum.HumanoidStateType.Freefall] = true }

local surfaces = {} -- { tex, speed (studs/s along +U), tile }
local lanesFolder = nil
local clockOff = 0 -- server time - os.clock(), re-taken only when it drifts

local function scan()
	surfaces = {}
	lanesFolder = Workspace:FindFirstChild("HAC_RoadLanes")
	for _, b in (if lanesFolder then lanesFolder:GetChildren() else {}) do
		local tex, v = b:FindFirstChild("Surface"), b:GetAttribute("Speed")
		if tex and tex:IsA("Texture") and type(v) == "number" then
			table.insert(surfaces, { tex = tex, speed = math.abs(v), tile = tex.StudsPerTileU })
		end
	end
	local o = Workspace:GetServerTimeNow() - os.clock()
	if math.abs(o - clockOff) > 0.05 then
		clockOff = o
	end
end

local function scroll()
	local still = UI.Motion.reduced == true
	local t = os.clock() + clockOff
	for _, s in surfaces do
		-- a larger OffsetStudsU moves the image toward -U, so this makes the pattern travel along +U at s.speed
		local o = if still then 0 else -((s.speed * t) % s.tile)
		if s.tex.Parent and s.tex.OffsetStudsU ~= o then
			s.tex.OffsetStudsU = o
		end
	end
end

-- jump carry state (own character)
local groundV, carryV, carryT, lastPos = nil, nil, 0, nil
local rayParams = RaycastParams.new()
rayParams.FilterType = Enum.RaycastFilterType.Include
local castParams = RaycastParams.new()
castParams.FilterType = Enum.RaycastFilterType.Exclude
castParams.RespectCanCollide = true

local function carry(dt: number)
	local ch = Players.LocalPlayer.Character
	local hum = ch and ch:FindFirstChildOfClass("Humanoid")
	local hrp = hum and hum.RootPart
	if not (hrp and lanesFolder and lanesFolder.Parent) or hum.Health <= 0 or hum.SeatPart or hrp.Anchored then
		groundV, carryV, lastPos = nil, nil, nil
		return
	end
	local pos = hrp.Position
	if lastPos and (pos - lastPos).Magnitude > 8 then -- a teleport (My Plot, Visit, respawn): never carry across it
		groundV, carryV = nil, nil
	end
	lastPos = pos
	if not AIRBORNE[hum:GetState()] then -- on the ground (or climbing / swimming): note the belt under the feet
		carryV = nil
		rayParams.FilterDescendantsInstances = { lanesFolder }
		local hit = Workspace:Raycast(pos, Vector3.new(0, -(hum.HipHeight + hrp.Size.Y / 2 + 0.6), 0), rayParams)
		local v = hit and hit.Instance:GetAttribute("Speed")
		groundV = if type(v) == "number" then v else nil
		return
	end
	if not carryV and groundV then -- just left a belt
		carryV, carryT, groundV = groundV, 0, nil
	end
	if not carryV then
		return
	end
	carryT += dt
	if carryT > AIR_MAX then
		carryV = nil
		return
	end
	-- the body keeps part of the belt speed for a few frames after take-off: add only what is missing
	local own = hrp.AssemblyLinearVelocity.X - hum.MoveDirection.X * hum.WalkSpeed
	local add = math.clamp(carryV - own, math.min(0, carryV), math.max(0, carryV))
	local dx = Vector3.new(add * dt, 0, 0)
	if dx.Magnitude < 1e-4 then
		return
	end
	castParams.FilterDescendantsInstances = { ch, lanesFolder }
	if Workspace:Blockcast(hrp.CFrame * CFrame.new(0, -0.5, 0), Vector3.new(2, 4.5, 2), dx, castParams) then
		carryV = nil -- something in the way: stop carrying, the engine's own collision takes over
		return
	end
	hrp.CFrame += dx
end

function RoadCue.start()
	local mod = script
	local nextScan = 0
	local function probe(t0: number, frame: boolean) -- tools only; ProfN counts Heartbeats, Sum / Max cover both parts
		if mod:GetAttribute("Profile") then
			local dt = os.clock() - t0
			mod:SetAttribute("ProfN", (mod:GetAttribute("ProfN") or 0) + (if frame then 1 else 0))
			mod:SetAttribute("ProfSum", (mod:GetAttribute("ProfSum") or 0) + dt)
			mod:SetAttribute("ProfMax", math.max(mod:GetAttribute("ProfMax") or 0, dt))
		end
	end
	RunService.RenderStepped:Connect(function()
		local t0 = os.clock()
		if t0 >= nextScan then
			nextScan = t0 + RESCAN
			scan()
		end
		scroll()
		probe(t0, false)
	end)
	RunService.Heartbeat:Connect(function(dt)
		local t0 = os.clock()
		carry(dt)
		probe(t0, true)
	end)
end

return RoadCue
