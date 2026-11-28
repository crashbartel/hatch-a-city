-- Paste into execute_luau (Edit mode) after tools/sync.py, with URL set to the line it printed.
-- Replaces changed scripts with fresh instances and returns "<name> <length> <checksum>" lines to compare
-- with the sync.py output. Refuses to run in any other place.
local URL = "rbxasset://HAC/sync_000000.rbxmx" -- replaced per call
assert(game.PlaceId == 0, "wrong place")
local root = game:GetObjects(URL)[1]
local out = {}
for _, group in root:GetChildren() do
	local dest: Instance = game
	for _, seg in string.split(group.Name, "/") do
		local nxt = dest:FindFirstChild(seg)
		if not nxt and dest == game then
			nxt = game:GetService(seg)
		end
		if not nxt then
			nxt = Instance.new("Folder")
			nxt.Name = seg
			nxt.Parent = dest
		end
		dest = nxt
	end
	for _, s in group:GetChildren() do
		local old = dest:FindFirstChild(s.Name)
		local same = old ~= nil and old.ClassName == s.ClassName and (old :: any).Source == (s :: any).Source
		local t = string.gsub((s :: any).Source, "\r", "")
		local sum = 0
		for i = 1, #t do
			sum = (sum + string.byte(t, i) * (i % 251 + 1)) % 1000000007
		end
		if not same then
			if old then
				old:Destroy()
			end
			s.Parent = dest
		end
		table.insert(out, string.format("%s %d %d%s", s.Name, #t, sum, same and "" or "  UPDATED"))
	end
end
root:Destroy()
return table.concat(out, "\n")
