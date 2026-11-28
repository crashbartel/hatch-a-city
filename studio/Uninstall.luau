-- Edit-mode recipe: removes everything Hatch a City added to the place and restores the stock spawn.
return function()
	assert(game.PlaceId == 0, "wrong place")
	local removed = {}
	local function kill(parent: Instance, name: string)
		local x = parent:FindFirstChild(name)
		if x then
			table.insert(removed, x:GetFullName())
			x:Destroy()
		end
	end
	kill(workspace, "HAC_World")
	kill(game:GetService("ReplicatedStorage"), "HAC")
	kill(game:GetService("ServerScriptService"), "HAC")
	kill(game:GetService("StarterPlayer").StarterPlayerScripts, "HACClient")
	for _, c in game:GetService("ServerStorage"):GetChildren() do
		if c.Name:sub(1, 4) == "HAC_" then
			kill(game:GetService("ServerStorage"), c.Name)
		end
	end
	for _, c in game:GetService("StarterGui"):GetChildren() do
		if c.Name:sub(1, 3) == "HAC" then
			kill(game:GetService("StarterGui"), c.Name)
		end
	end
	local stock = workspace:FindFirstChild("SpawnLocation")
	if stock and stock:GetAttribute("HAC_Moved") then
		stock.Transparency = 0
		stock.CanCollide = true
		stock.CFrame = CFrame.new(0, 0.5, 0)
		stock:SetAttribute("HAC_Moved", nil)
		for _, d in stock:GetChildren() do
			if d:IsA("Decal") then
				d.Transparency = 0
			end
		end
	end
	return removed
end
