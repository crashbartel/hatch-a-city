--!nonstrict
-- Hatch a City: the day-night driver (M11 B10). Client only, the ONLY runtime writer of Lighting.ClockTime (the server
-- never writes it). Each client computes the clock from workspace:GetServerTimeNow() with DayNight.clockAt, so every
-- player sees the same time with no replication traffic. A write happens only when the clock would move by STEP hours
-- or more (about 4.8 writes/s by day, 10.4/s by night), and the look (DayNight.look over the daytime values read from
-- Lighting once at start; studio/BuildLandscape.luau owns those): Brightness, OutdoorAmbient, Ambient, ColorShift_Top,
-- applied in the same write. Nothing else in Lighting is touched (no Atmosphere, Bloom, Technology or Light instances).
-- Sky.hold(token, hours) pins the clock while any hold exists (the latest one wins); Sky.hold(token, nil) releases it.
-- After the last release the driver resumes at the true time (no jump back). Studio command: HAC_ClientDebug "clock".
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("HAC"):WaitForChild("Shared")
local DayNight = require(Shared:WaitForChild("DayNight"))
local T = require(Shared:WaitForChild("Tuning")).DAYNIGHT

local Sky = { STEP = 0.005, POLL = 0.05, writes = 0 }
local holds: { { token: any, hours: number } } = {}
local dayLook: { [string]: any } = {}
local started = false

local function apply(h: number)
	local v = DayNight.look(h, T, dayLook)
	Lighting.ClockTime = h
	Lighting.Brightness = v.Brightness
	Lighting.OutdoorAmbient = v.OutdoorAmbient
	Lighting.Ambient = v.Ambient
	Lighting.ColorShift_Top = v.ColorShift_Top
	Sky.writes += 1
end

-- the clock this client should show now: the latest hold, else the cycle at server time
function Sky.target(): number
	local top = holds[#holds]
	return if top then top.hours else DayNight.clockAt(Workspace:GetServerTimeNow(), T)
end

function Sky.hold(token: any, hours: number?)
	for i = #holds, 1, -1 do
		if holds[i].token == token then
			table.remove(holds, i)
		end
	end
	if type(hours) == "number" then
		table.insert(holds, { token = token, hours = hours % 24 })
	end
	if started then
		apply(Sky.target())
	end
end

function Sky.info(): { [string]: any }
	local tokens = {}
	for _, x in holds do
		table.insert(tokens, tostring(x.token) .. "=" .. x.hours)
	end
	return { clock = Lighting.ClockTime, target = Sky.target(), holds = tokens, writes = Sky.writes,
		night = DayNight.isNight(Lighting.ClockTime, T) }
end

function Sky.start()
	if started then
		return
	end
	started = true
	dayLook = { Brightness = Lighting.Brightness, OutdoorAmbient = Lighting.OutdoorAmbient, Ambient = Lighting.Ambient,
		ColorShift_Top = Lighting.ColorShift_Top }
	apply(Sky.target())
	task.spawn(function()
		while true do
			task.wait(Sky.POLL)
			local h = Sky.target()
			local d = math.abs(h - Lighting.ClockTime)
			if math.min(d, 24 - d) >= Sky.STEP then
				apply(h)
			end
		end
	end)
end

return Sky
