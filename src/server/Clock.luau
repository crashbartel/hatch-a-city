--!strict
-- Server time source. Clock.now() = os.time() + offset; the offset is a Studio-only test hook.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Playtest = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("Playtest")) :: any

local Clock = {}

local offset = 0

local function mirror()
	local hac = ReplicatedStorage:FindFirstChild("HAC")
	if hac then
		hac:SetAttribute("ClockOffset", offset)
	end
end

function Clock.now(): number
	return os.time() + offset
end

function Clock.getOffset(): number
	return offset
end

function Clock.setOffset(seconds: number): boolean
	if not Playtest.devPlace() then
		warn("[HAC] Clock.setOffset refused outside Studio and the playtest place")
		return false
	end
	if type(seconds) ~= "number" or seconds ~= seconds or math.abs(seconds) > 1e9 then
		return false
	end
	offset = math.floor(seconds)
	mirror()
	return true
end

mirror()

return Clock
