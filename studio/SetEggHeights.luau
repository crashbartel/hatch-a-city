--!nonstrict
-- M10 (lead): writes each egg model's art height (studs above its bottom-centre origin) as the attribute `Height` on
-- ReplicatedStorage.HAC.Assets.Eggs.<type>, from the egg manifests. The egg parts are 1-stud proxies with file meshes,
-- so Model:GetBoundingBox() says nothing about the art; World.luau uses `Height` to put the cradle chip above the egg.
-- Idempotent; touches nothing else. Run (command bar, Edit mode, LOCAL place only):
--   local R = game.ServerStorage.HAC_Recipes
--   return loadstring(R.SetEggHeights.Source)()({ require(R.EggManifest), require(R.Eggs3Manifest), require(R.EggChristmasManifest) })
return function(manifests: { string }): string
	assert(game.PlaceId == 0, "wrong place")
	local HttpService = game:GetService("HttpService")
	local eggs = game.ReplicatedStorage.HAC.Assets:FindFirstChild("Eggs")
	assert(eggs, "no Assets.Eggs")
	local out = {}
	for _, text in manifests do
		local manifest = HttpService:JSONDecode(text)
		assert(type(manifest) == "table" and type(manifest.eggs) == "table", "not a HAC egg manifest")
		for name, egg in manifest.eggs do
			local top = 0
			for _, o in egg.objects do
				top = math.max(top, o.bbox[2][2]) -- bbox = { min xyz, max xyz }, origin at the egg's bottom centre
			end
			local model = eggs:FindFirstChild(name)
			assert(top > 1, name .. ": no height in the manifest")
			if model then
				model:SetAttribute("Height", math.round(top * 100) / 100)
				table.insert(out, name .. "=" .. model:GetAttribute("Height"))
			else
				table.insert(out, name .. "=NO MODEL")
			end
		end
	end
	table.sort(out)
	return #out .. " eggs: " .. table.concat(out, " ")
end
