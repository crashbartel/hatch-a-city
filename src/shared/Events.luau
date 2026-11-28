--!strict
-- Hatch a City: timed events (M10; owner A25, shape agreed with A26: docs/m10/A26_snowfall_plan.md "Event interface",
-- rulings R-X1 / R-X2). Pure module: no services, no requires; Tuning is passed in (like Shop.windowIndex), so the specs
-- hand it a stub. Lives at ReplicatedStorage.HAC.Shared.Events.
--   Tuning.EVENTS = { <name> = { { startUnix, stopUnix }, ... } }: an event is on when start <= now < stop for any window
--   (half-open, UTC seconds, `now` = the server Clock, Studio offset included). M11 (B11): <name> = "<other>" is an
--   alias: on exactly when <other> is (its windows and its override), unless <name> has its own override.
--   Events.override[name] = true / false forces it (Studio only: written by Game.debug.event, never by a request);
--   nil = follow the windows. The table lives in this module instance: the server's copy is the one that counts.
-- Users: Shop (the Christmas egg row asks at each shop window's start), Rules (the seasonal Book), Game (publishes each
-- event as the attribute ReplicatedStorage.HAC.Event_<name>, written only when it changes; clients read that attribute
-- and never this module's maths), and the snowfall (A26, through the attribute).
local Events = {}

Events.override = {} :: { [string]: boolean }

function Events.active(name: string, now: number, tuning: any): boolean
	local o = Events.override[name]
	if o ~= nil then
		return o == true
	end
	local list = type(tuning) == "table" and type(tuning.EVENTS) == "table" and tuning.EVENTS[name]
	if type(list) == "string" then
		-- M11 (B11): an alias (christmas = "snowfall") follows its target, the target's override included; one level only
		o = Events.override[list]
		if o ~= nil then
			return o == true
		end
		list = tuning.EVENTS[list]
	end
	if type(list) ~= "table" or type(now) ~= "number" then
		return false
	end
	for _, w in list do
		if type(w) == "table" and type(w[1]) == "number" and type(w[2]) == "number" and now >= w[1] and now < w[2] then
			return true
		end
	end
	return false
end

-- The events whose state differs from `current` (name -> boolean as last published; a missing name reads false):
-- { name = newState }. Empty when nothing changed, so "start an active event" / "end an ended event" is a no-op.
function Events.changes(current: { [string]: boolean }, now: number, tuning: any): { [string]: boolean }
	local out = {}
	local names = if type(tuning) == "table" and type(tuning.EVENTS) == "table" then tuning.EVENTS else {}
	for name in names do
		local on = Events.active(name, now, tuning)
		if (current[name] == true) ~= on then
			out[name] = on
		end
	end
	return out
end

return Events
