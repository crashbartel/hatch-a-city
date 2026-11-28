-- Edit-mode recipe for a LOCAL place: rebuilds a place from a checkpoint .rbxm made by the log-dump export
-- (root Folder "HAC_PlaceBaseline" with one Folder per service). Insert the .rbxm into Workspace first (drag the file
-- into the viewport or use Insert from File), then run: loadstring(<this source>)()()
-- It moves each folder's children into the matching service. It refuses to run in the Team Create dev place.
return function()
	assert(game.PlaceId ~= 78764142489156, "run this only in a separate local copy, not the Team Create place")
	local root = workspace:FindFirstChild("HAC_PlaceSuburbanPass") or workspace:FindFirstChild("HAC_PlaceBaseline")
	assert(root, "insert the checkpoint .rbxm into Workspace first")
	local moved = {}
	for _, f in root:GetChildren() do
		if f.Name == "StarterPlayer" then
			for _, sub in f:GetChildren() do
				local dest = game:GetService("StarterPlayer"):FindFirstChild(sub.Name)
				for _, c in sub:GetChildren() do
					c.Parent = dest
					table.insert(moved, "StarterPlayer." .. sub.Name .. "." .. c.Name)
				end
			end
		else
			local svc = game:GetService(f.Name)
			for _, c in f:GetChildren() do
				local old = svc:FindFirstChild(c.Name)
				if old and old ~= root and not old:IsA("Terrain") and not old:IsA("Camera") then
					old:Destroy()
				end
				c.Parent = svc
				table.insert(moved, f.Name .. "." .. c.Name)
			end
		end
	end
	workspace.StreamingEnabled = root:GetAttribute("StreamingEnabled") ~= false
	root:Destroy()
	return moved
end
