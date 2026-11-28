--!nonstrict
-- M15 PB FX5 second pass (QB1 F1): BuildingProfile, the shape SeeThrough tests the camera against. Usage:
-- require(BuildingProfileSpec)(Shared) -> { passed, failed, lines }.
--   1. The rule on a made-up tower (8 x 16 x 8 box, a full lower half, a 1.6-stud core above): inside the solid, the
--      free air of the upper corners, the margin (ENTER 0.5 / LEAVE 1.5: the hysteresis band), the box gate, an empty
--      slice, slice edges, a scaled box, no profile = the box.
--   2. The generated data (tools/building_profile.py): shape of every row, every template in Assets.Buildings that has a
--      CollisionBox has a profile (a missing one would silently fall back to the box).
--   3. The real stargazer: QB1's pose beside the telescope is NOT inside; clip 7's pose and a pose in the upper tower
--      are; the whole-box rule said inside for all three.
-- The freshness of the data against the art is `python tools/building_profile.py --check` (Python, outside Studio).

type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local lines: { string } = {}
	local passed, failed = 0, 0
	local function check(name: string, ok: any, detail: any?)
		if ok then
			passed += 1
			table.insert(lines, "PASS " .. name)
		else
			failed += 1
			table.insert(lines, "FAIL " .. name .. (if detail ~= nil then " :: " .. tostring(detail) else ""))
		end
	end
	local BP = Shared.BuildingProfile
	if BP == nil or type(BP.insideProfile) ~= "function" then
		check("Shared.BuildingProfile is loaded", false, "src/shared/BuildingProfile.luau missing")
		return { passed = passed, failed = failed, lines = lines }
	end
	local ENTER, LEAVE = 0.5, 1.5 -- SeeThrough's margins

	-- 1. the rule -----------------------------------------------------------------------------------------------------
	local size = Vector3.new(8, 16, 8)
	local prof = {}
	for i = 1, 8 do
		if i <= 4 then
			table.insert(prof, -0.5); table.insert(prof, 0.5); table.insert(prof, -0.5); table.insert(prof, 0.5)
		elseif i < 8 then
			table.insert(prof, -0.1); table.insert(prof, 0.1); table.insert(prof, -0.1); table.insert(prof, 0.1) -- core 1.6
		else
			table.insert(prof, 1); table.insert(prof, -1); table.insert(prof, 1); table.insert(prof, -1) -- empty top slice
		end
	end
	local function ins(p: Vector3, m: number, pr: any?, sz: Vector3?): boolean
		return BP.insideProfile(if pr == false then nil else (pr or prof), p, sz or size, m)
	end
	check("inside the full lower half", ins(Vector3.new(3, -4, -3), ENTER))
	check("inside the core of the upper half", ins(Vector3.new(0.5, 4, 0.5), ENTER))
	check("the free air of an upper corner is NOT inside (the box test said it was)",
		not ins(Vector3.new(3.5, 5, 3.5), ENTER) and BP.inBox(Vector3.new(3.5, 5, 3.5), size, ENTER))
	check("0.4 studs off the core: inside at ENTER (the near plane and slabs)", ins(Vector3.new(1.2, 4, 0), ENTER))
	check("1.0 stud off the core: outside at ENTER, still inside at LEAVE (hysteresis band)",
		not ins(Vector3.new(1.8, 4, 0), ENTER) and ins(Vector3.new(1.8, 4, 0), LEAVE))
	check("2.0 studs off the core: outside at LEAVE too", not ins(Vector3.new(2.8, 4, 0), LEAVE))
	check("outside the box grown by the margin: never inside", not ins(Vector3.new(4.6, -4, 0), ENTER) and ins(Vector3.new(4.4, -4, 0), ENTER))
	check("above the core in the empty top slice: outside, unless within the margin of the slice below",
		not ins(Vector3.new(0, 7.6, 0), ENTER) and ins(Vector3.new(0, 6.2, 0), ENTER))
	check("just above the full half: the full slice counts within the margin, not beyond",
		ins(Vector3.new(3.5, 0.3, 3.5), ENTER) and not ins(Vector3.new(3.5, 0.7, 3.5), ENTER))
	check("a scaled box (x 1.5) scales the shape", ins(Vector3.new(0.5 * 1.5, 4 * 1.5, 0), ENTER, nil, size * 1.5)
		and not ins(Vector3.new(3.5 * 1.5, 5 * 1.5, 3.5 * 1.5), ENTER, nil, size * 1.5))
	check("no profile: the box (the fallback)", ins(Vector3.new(3.5, 5, 3.5), ENTER, false) and not ins(Vector3.new(5, 0, 0), ENTER, false))
	check("inside() by id: an unknown id falls back to the box", BP.inside("no_such_building_fx5", Vector3.new(3.5, 5, 3.5), size, ENTER))

	-- 2. the data -----------------------------------------------------------------------------------------------------
	local K = BP.K
	local n, badRows = 0, {}
	for id, row in BP.ids do
		n += 1
		local ok = type(row) == "table" and #row == K * 4
		if ok then
			for i = 0, K - 1 do
				local x0, x1, z0, z1 = row[i * 4 + 1], row[i * 4 + 2], row[i * 4 + 3], row[i * 4 + 4]
				local empty = x0 == 1 and x1 == -1 and z0 == 1 and z1 == -1
				if not empty and not (x0 <= x1 and z0 <= z1 and x0 >= -0.75 and x1 <= 0.75 and z0 >= -0.75 and z1 <= 0.75) then
					ok = false
				end
			end
		end
		if not ok and #badRows < 5 then
			table.insert(badRows, id)
		end
	end
	check("K = 8 slices; at least 160 building profiles", K == 8 and n >= 160, n)
	check("every row: K x (x0 <= x1, z0 <= z1) within the box (+0.25 slack) or the empty marker", #badRows == 0, table.concat(badRows, ","))
	local RS = game:GetService("ReplicatedStorage")
	local assets = RS:FindFirstChild("HAC") and RS.HAC:FindFirstChild("Assets") and RS.HAC.Assets:FindFirstChild("Buildings")
	if not assets then
		table.insert(lines, "NOTE ReplicatedStorage.HAC.Assets.Buildings not found: coverage check skipped")
	else
		local missing, withBox = {}, 0
		for _, m in assets:GetChildren() do
			if m:FindFirstChild("CollisionBox") then
				withBox += 1
				if BP.ids[m.Name] == nil then
					table.insert(missing, m.Name)
				end
			end
		end
		check("every Assets.Buildings template with a CollisionBox has a profile (else: run tools/building_profile.py)",
			#missing == 0 and withBox > 0, withBox .. " templates; missing " .. table.concat(missing, ","))
	end

	-- 3. the real stargazer (placed size 7.7 x 12.83 x 7.7, as on BI2's row; poses measured in Play) ----------------
	local sg = Vector3.new(7.7, 12.8333, 7.7)
	if BP.ids.void_stargazer_cottage == nil then
		check("void_stargazer_cottage has a profile", false)
	else
		local qb1 = Vector3.new(-3.52, 4.69, 2.50) -- QB1 F1: camera (-216.48, 12, -99.5) beside the telescope
		local clip7 = Vector3.new(-0.55, -0.72, 0) -- clip 7: camera (-219.45, 6.59, -97) inside the tower
		local upper = Vector3.new(-0.3, 3.5, 0) -- in the upper tower, under the roof
		check("stargazer: QB1's pose beside the telescope is NOT inside (ENTER), though inside the box",
			not BP.inside("void_stargazer_cottage", qb1, sg, ENTER) and BP.inBox(qb1, sg, ENTER))
		check("stargazer: clip 7's pose and the upper tower ARE inside",
			BP.inside("void_stargazer_cottage", clip7, sg, ENTER) and BP.inside("void_stargazer_cottage", upper, sg, ENTER))
	end
	return { passed = passed, failed = failed, lines = lines }
end
