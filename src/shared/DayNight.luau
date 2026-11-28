--!strict
-- Hatch a City: the day-night cycle (M11 B10; owner: 12 minutes, night half as long as day). Pure module: no services,
-- no requires; Tuning.DAYNIGHT is passed in as T = { cycle, day, nightFrom, nightTo }. Lives at
-- ReplicatedStorage.HAC.Shared.DayNight. Users: src/client/Sky.luau (each client turns workspace:GetServerTimeNow()
-- into Lighting.ClockTime + the look, so every player agrees with no replication), src/client/World.luau (window lights,
-- isNight), src/tests/DayNightSpec.luau.
--   phase p = serverTime % cycle. Day p in [0, day): the clock runs linearly nightTo -> nightFrom (06:30 -> 18:00 in
--   480 s). Night p in [day, cycle): nightFrom -> 24 -> nightTo (12.5 clock hours in 240 s), wrapped to 0..24.
local DayNight = {}

function DayNight.clockAt(serverTime: number, T: any): number
	local p = serverTime % T.cycle
	if p < T.day then
		return T.nightTo + (T.nightFrom - T.nightTo) * p / T.day
	end
	return (T.nightFrom + (24 - T.nightFrom + T.nightTo) * (p - T.day) / (T.cycle - T.day)) % 24
end

function DayNight.isNight(hours: number, T: any): boolean
	return hours >= T.nightFrom or hours < T.nightTo
end

-- M11 B13: the timing of World.windowPulse (docs/m11/HATCH_DATA_SCHEMA.md 3.10), pure; lives here so a spec can run it.
-- o = { kind = "wave", t0, t1, t2 } | { kind = "flare", t, ramp, hold, fade } (sequence seconds); d = this building's
-- distance from the origin, dmax = the farthest; s = sequence time -> (level 0..1, this window's pulse is over).
-- wave: the front leaves the origin at t0, reaches dmax at t1 and is back at t2; a window rises over PULSE_UP when the
-- outgoing front passes it and falls over PULSE_DOWN, ending when the returning front passes it (never before it is
-- fully up). One rise and one fall per window; every leg >= 0.15 s (contract section 2).
DayNight.PULSE_UP, DayNight.PULSE_DOWN, DayNight.PULSE_MIN = 0.25, 0.35, 0.15
function DayNight.pulseLevel(o: any, d: number, dmax: number, s: number): (number, boolean)
	local a, up, b, down
	if o.kind == "flare" then
		a, up = tonumber(o.t) or 0, math.max(tonumber(o.ramp) or 0.2, DayNight.PULSE_MIN)
		b, down = a + up + math.max(tonumber(o.hold) or 0, 0), math.max(tonumber(o.fade) or 0.8, DayNight.PULSE_MIN)
	else
		local t0, t1, t2 = tonumber(o.t0) or 0, tonumber(o.t1) or 0, tonumber(o.t2) or 0
		local f = if dmax > 0 then math.clamp(d / dmax, 0, 1) else 0
		a, up, down = t0 + (t1 - t0) * f, DayNight.PULSE_UP, DayNight.PULSE_DOWN
		b = math.max(t1 + (t2 - t1) * (1 - f) - down, a + up)
	end
	local function sm(x: number): number
		x = math.clamp(x, 0, 1)
		return x * x * (3 - 2 * x)
	end
	return sm((s - a) / up) * (1 - sm((s - b) / down)), s >= b + down
end

-- signed real seconds from the nearest dusk / dawn boundary for a clock time (> 0 inside the night)
local function edgeSeconds(h: number, T: any): number
	if not DayNight.isNight(h, T) then
		local p = (h - T.nightTo) / (T.nightFrom - T.nightTo) * T.day
		return math.max(p - T.day, -p)
	end
	local n = T.cycle - T.day
	local s = ((h - T.nightFrom) % 24) / (24 - T.nightFrom + T.nightTo) * n
	return math.min(s, n - s)
end

-- The look. Day = dayLook untouched (Sky reads it from Lighting once at client start; studio/BuildLandscape.luau owns
-- it). Night = NIGHT: a blue-tinted floor so the plot, ghost, grid, chips and shop stay readable. The two blend over
-- SHOULDER real seconds either side of dusk / dawn, with WARM mixed in around the boundary itself. Keys absent from
-- NIGHT / WARM pass through unchanged. Values tuned from captures (docs/m11/B10_daynight.md): the engine's sun and moon
-- are both low from about 17:50 to 19:30 and 04:30 to 06:30 (a dark trough) while the moon is bright near midnight,
-- so the night lowers Brightness (moonlight) and lifts a blue ambient floor: both ends of the night then read alike.
-- The Atmosphere is left alone (its colour made no visible difference at night).
DayNight.SHOULDER = 15
DayNight.NIGHT = {
	Brightness = 0.6,
	OutdoorAmbient = Color3.fromRGB(110, 124, 170),
	Ambient = Color3.fromRGB(72, 80, 116),
	ColorShift_Top = Color3.fromRGB(70, 100, 170),
}
DayNight.WARM = { OutdoorAmbient = Color3.fromRGB(170, 120, 105), ColorShift_Top = Color3.fromRGB(255, 150, 80) }
DayNight.WARM_MIX = 0.45

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

local function lerp(a: any, b: any, t: number): any
	if t >= 1 then
		return b
	elseif typeof(a) == "Color3" then
		return a:Lerp(b, t)
	end
	return a + (b - a) * t
end

-- -> (Lighting values for that clock time, night weight 0..1, warm weight 0..1)
function DayNight.look(hours: number, T: any, dayLook: { [string]: any }): ({ [string]: any }, number, number)
	local s = edgeSeconds(hours, T)
	local w = smooth((s + DayNight.SHOULDER) / (2 * DayNight.SHOULDER))
	local warm = smooth(1 - math.abs(s) / (2 * DayNight.SHOULDER)) * DayNight.WARM_MIX
	local out = table.clone(dayLook)
	if w > 0 then
		for k, v in DayNight.NIGHT do
			if out[k] ~= nil then
				out[k] = lerp(out[k], v, w)
			end
		end
	end
	if warm > 0 then
		for k, v in DayNight.WARM do
			if out[k] ~= nil then
				out[k] = lerp(out[k], v, warm)
			end
		end
	end
	return out, w, warm
end

return DayNight
