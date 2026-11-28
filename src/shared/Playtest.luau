--!strict
-- Where the developer tools may run (owner, 2026-11-18: "Yes, for me only"). The tools are the playtest console (F2) and
-- the debug commands behind it (Game.debug, Clock.setOffset, Profiles.loadSaved / wipe).
--   * Studio: always, as before.
--   * A live server of the private playtest place (Tuning.PLAYTEST_PLACE_ID): yes, but only the admins listed in
--     src/server/Console.luau can reach them; the server checks every console line.
--   * Any other live server: never.
-- Set Tuning.PLAYTEST_PLACE_ID to 0 before a public release: then this is Studio only again. tools/qa_static.py S7
-- checks that every debug entry point goes through this function.
local RunService = game:GetService("RunService")
local Tuning = require(script.Parent.Tuning) :: any

local Playtest = {}

function Playtest.devPlace(): boolean
	return RunService:IsStudio() or (Tuning.PLAYTEST_PLACE_ID ~= 0 and game.PlaceId == Tuning.PLAYTEST_PLACE_ID)
end

return Playtest
