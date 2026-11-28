-- Edit-mode recipe: installs ONLY the reviewed ShardUI subset (docs/UI_PACK_REVIEW.md section 4) from the
-- locally staged pack at rbxasset://HAC/UIPackPlus.rbxm into ReplicatedStorage.HAC.ShardUI.
-- Keeps the inner layout (<Name>/<Name>, Kits/*, Shared/*) because the modules use relative requires.
-- Never requires a pack module (Shared/Sfx would write Sounds into SoundService in Edit).
-- Usage (execute_luau, Edit): return require(game.ServerStorage.HAC_Recipes.InstallShardUI)()
return function(url: string?)
	assert(game.PlaceId == 0, "wrong place")
	local SUBSET: { [string]: { string } } = {
		Button = { "Button" },
		IconButton = { "IconButton" },
		Panel = { "Panel" },
		Inset = { "Inset" },
		Toggle = { "Toggle" },
		Bar = { "Bar" },
		Badge = { "Badge" },
		Card = { "Card" },
		Chip = { "Chip" },
		Slot = { "Slot" },
		Kits = { "Confirm", "Window" },
		Shared = { "Assets", "AutoScale", "Edit", "Gem", "Geometry", "Icons", "Kind", "License", "Palette", "Sfx" },
	}
	local pack = game:GetObjects(url or "rbxasset://HAC/UIPackPlus.rbxm")[1]
	local src = pack and pack:FindFirstChild("ShardUI")
	assert(src, "ShardUI folder not found in the pack file")
	local hac = game:GetService("ReplicatedStorage"):WaitForChild("HAC")
	local old = hac:FindFirstChild("ShardUI")
	if old then
		old:Destroy()
	end
	local dest = Instance.new("Folder")
	dest.Name = "ShardUI"
	local report = {}
	for folderName, names in SUBSET do
		local from = src:FindFirstChild(folderName)
		assert(from, "missing pack folder " .. folderName)
		local box = Instance.new(from.ClassName)
		box.Name = folderName
		for _, n in names do
			local m = from:FindFirstChild(n)
			assert(m and m:IsA("ModuleScript"), "missing module " .. folderName .. "/" .. n)
			local c = m:Clone()
			-- a module could carry child scripts; never let one run
			for _, d in c:GetDescendants() do
				if d:IsA("BaseScript") then
					(d :: any).Enabled = false
				end
			end
			c.Parent = box
			table.insert(report, folderName .. "/" .. n)
		end
		box.Parent = dest
	end
	dest:SetAttribute("Source", "UIPack Plus (c) 2026 sebattfg - see Shared/License. Do not redistribute.")
	dest.Parent = hac
	pack:Destroy()
	table.sort(report)
	return table.concat(report, "\n")
end
