--!nonstrict
-- M15 A2 (W2): the draw-time decoration scale (Grid.decorFactor / Grid.fitModel's decor branch / Grid.refitDecor).
-- Proves: decorations below 1 (Config art.decorScale x the Decor row's optional `scale`), the path exempt, buildings
-- unchanged (every building template's factor equals the pre-M15 fitFactor, copied below), Root / Collider / FileMesh
-- scaled, the art's base ON the pivot plane (M15 FX1; W2 kept the template's 0.1 below it), rotation kept, RenderScale
-- true. Usage: require(DecorScaleSpec)(Shared) -> { passed, failed, lines }. Edit mode; changes nothing in the place
-- (clones only; the DecorScale attribute it sets for the refit check is restored).

type Result = { passed: number, failed: number, lines: { string } }

-- the pre-M15 Grid.fitFactor, verbatim (buildings must be bit-identical)
local function oldFitFactor(reach: number, top: number, kind: string, maxHeight: number?, A: any): number
	if A.mode == "scale" then
		return A.scale
	end
	if A.mode ~= "fit" then
		return 1
	end
	local fit = if kind == "decor" then A.decorFit else A.fit
	local up = if kind == "decor" then A.decorMaxUp else A.maxUp
	local f = if reach > 0.05 then math.min(fit / 2 / reach, up) else 1
	f = math.max(f, 1)
	if maxHeight and top > 0 and top * f > maxHeight then
		f = math.max(1, maxHeight / top)
	end
	return f
end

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
	local function near(a: number, b: number, eps: number?): boolean
		return math.abs(a - b) <= (eps or 1e-4)
	end
	local Grid, Config, Decor, Buildings = Shared.Grid, Shared.Config, Shared.Decor, Shared.Buildings
	check("Grid, Config, Decor load", Grid and Config and Decor)
	if not (Grid and Config and Decor) then
		return { passed = passed, failed = failed, lines = lines }
	end
	check("Grid.decorFactor / decorIdOf / refitDecor exist", type(Grid.decorFactor) == "function" and type(Grid.decorIdOf) == "function"
		and type(Grid.refitDecor) == "function")

	-- 1. the number: ONE value in the active mode's art table
	local art = Config.GRID.art
	local DS = art.decorScale
	check(`active mode ({Config.GRID_MODE}) has art.decorScale = 0.5`, DS == 0.5, DS)
	check("decorScale below 1", type(DS) == "number" and DS > 0 and DS < 1)

	-- 2. the pure factor
	check("bench -> decorScale", Grid.decorFactor("bench", art, {}) == DS)
	check("row scale multiplies (1.3 -> 0.65 at 0.5)", near(Grid.decorFactor("bench", art, { scale = 1.3 }), DS * 1.3, 1e-12))
	check("bad row scale ignored (0, -1, 'x')", Grid.decorFactor("bench", art, { scale = 0 }) == DS and Grid.decorFactor("bench", art, { scale = -1 }) == DS
		and Grid.decorFactor("bench", art, { scale = "x" }) == DS)
	check("explicit base wins (0.45)", Grid.decorFactor("bench", art, {}, 0.45) == 0.45)
	check("path is exempt (nil: older fit path)", Grid.decorFactor("path", art) == nil)
	check("mode without decorScale (B) -> nil", Grid.decorFactor("bench", Config.GRID_MODES.B.art) == nil)
	check("LEGACY -> nil", Grid.decorFactor("bench", Config.GRID_MODES.LEGACY.art) == nil)
	local rowsOk, bad = true, ""
	for _, d in Decor.list do
		local f = Grid.decorFactor(d.id, art)
		local want = if d.id == "path" then nil else DS * (if type(d.scale) == "number" and d.scale > 0 then d.scale else 1)
		if f ~= want then
			rowsOk, bad = false, d.id
		end
	end
	check(`every Decor id: decorScale x its row scale, path nil ({#Decor.list} ids)`, rowsOk, bad)
	-- the old fitFactor itself is untouched (LandSpec pins its decor numbers too)
	check("fitFactor('decor') unchanged (lamp 0.65 reach -> decorMaxUp)", Grid.fitFactor(0.65, 6.05, "decor", nil, art) == oldFitFactor(0.65, 6.05, "decor", nil, art))

	-- 3. buildings unchanged: every building template, the factor before (old fitFactor on its bounds) = after
	local assets = game:GetService("ReplicatedStorage").HAC:FindFirstChild("Assets")
	local bFolder = assets and assets:FindFirstChild("Buildings")
	local nB, sameB, diffB = 0, 0, ""
	for _, m in (if bFolder then bFolder:GetChildren() else {}) do
		if not m:IsA("Model") then
			continue
		end
		local c = m:Clone()
		if c:GetAttribute("Placeholder") == false and c.PrimaryPart then
			c.PrimaryPart.PivotOffset = CFrame.Angles(0, math.pi, 0)
		end
		local def = Buildings and Buildings.byId and Buildings.byId[m.Name]
		local mh = def and def.maxHeight
		local lo, hi = Grid.artBounds(c)
		local before = 1
		if art.mode == "fit" and lo and hi then
			before = oldFitFactor(math.max(-lo.X, hi.X, -lo.Z, hi.Z), hi.Y, "building", mh, art)
		elseif art.mode ~= "fit" then
			before = oldFitFactor(0, 0, "building", mh, art)
		end
		local after = Grid.fitModel(c, "building", mh)
		nB += 1
		if after == before and c:GetAttribute("RenderScale") == before then
			sameB += 1
		elseif #diffB < 200 then
			diffB ..= ` {m.Name} {before}->{after}`
		end
		c:Destroy()
	end
	check(`building templates: factor identical to the pre-M15 fitFactor ({sameB} / {nB})`, nB > 0 and sameB == nB, diffB)
	-- synthetic building reaches / tops, with and without bands
	local synth = true
	for _, r in { 0, 0.04, 1, 2.7, 3.0, 3.4, 3.6, 3.85, 3.95, 5 } do
		for _, top in { 0, 4, 6.09, 25.82 } do
			for _, mh in { false, 11, 27 } do
				local m = if mh then mh else nil
				if Grid.fitFactor(r, top, "building", m, art) ~= oldFitFactor(r, top, "building", m, art) then
					synth = false
				end
			end
		end
	end
	check("synthetic building reaches: fitFactor identical (120 cases)", synth)

	-- 4. every decoration template through the hook, like PlotService.prepareModel (facePorch turn, then fitModel)
	local dFolder = assets and assets:FindFirstChild("Decor")
	check("Assets.Decor exists", dFolder ~= nil)
	local function prep(m: Model): Model
		local c = m:Clone()
		if c:GetAttribute("Placeholder") == false and c.PrimaryPart then
			c.PrimaryPart.PivotOffset = CFrame.Angles(0, math.pi, 0)
		end
		return c
	end
	local function snapshot(c: Model)
		local pv = c:GetPivot()
		local root = c:FindFirstChild("Root") :: BasePart?
		local col = c:FindFirstChild("Collider") :: BasePart?
		local meshes = {}
		for _, d in c:GetDescendants() do
			if d:IsA("SpecialMesh") and d.MeshType == Enum.MeshType.FileMesh then
				table.insert(meshes, { scale = d.Scale, rel = pv:PointToObjectSpace((d.Parent :: BasePart).Position) })
			end
		end
		return {
			pivot = pv,
			rootSize = root and root.Size,
			rootBase = root and pv:PointToObjectSpace(root.CFrame * Vector3.new(0, -root.Size.Y / 2, 0)),
			colSize = col and col.Size,
			colRel = col and pv:PointToObjectSpace(col.Position),
			meshes = meshes,
		}
	end
	local nD, okRS, okRoot, okCol, okMesh, okBase, okRot, okName = 0, 0, 0, 0, 0, 0, 0, 0
	local miss: { string } = {}
	local function fail(id: string, what: string)
		if #miss < 12 then
			table.insert(miss, id .. ":" .. what)
		end
	end
	for _, m in (if dFolder then dFolder:GetChildren() else {}) do
		if not m:IsA("Model") then
			continue
		end
		local id = m.Name
		local c = prep(m)
		local before = snapshot(c)
		local f = Grid.fitModel(c, "decor", nil, id)
		local after = snapshot(c)
		local want = Grid.decorFactor(id)
		if id == "path" then
			local blo, bhi = Grid.artBounds(prep(m))
			local old = if blo and bhi then oldFitFactor(math.max(-blo.X, bhi.X, -blo.Z, bhi.Z), bhi.Y, "decor", nil, art) else 1
			check(`path keeps the older fit factor ({f} = {old}), not below 1`, want == nil and f == old and f >= 1)
			c:Destroy()
			continue
		end
		nD += 1
		-- M15 FX1: the scaled art's base lands ON the pivot plane (was: it kept the template's 0.1 below the pivot, so
		-- every decoration stood 0.1 inside the floor). Everything scales about the base and rises by that offset.
		local lift = Vector3.new(0, -before.rootBase.Y, 0)
		if f == want and c:GetAttribute("RenderScale") == f and f < 1 then okRS += 1 else fail(id, "RenderScale " .. tostring(f)) end
		if before.rootSize and near((after.rootSize - before.rootSize * f).Magnitude, 0) then okRoot += 1 else fail(id, "Root") end
		if before.colSize == nil or (near((after.colSize - before.colSize * f).Magnitude, 0)
			and near((after.colRel - (before.colRel - before.rootBase) * f - before.rootBase - lift).Magnitude, 0)) then
			okCol += 1
		else
			fail(id, "Collider")
		end
		local mOk = #before.meshes > 0 or m:GetAttribute("StandIn") == true
		for i, b in before.meshes do
			local a = after.meshes[i]
			if not (a and near((a.scale - b.scale * f).Magnitude, 0) and near((a.rel - ((b.rel - before.rootBase) * f + before.rootBase + lift)).Magnitude, 0)) then
				mOk = false
			end
		end
		if mOk then okMesh += 1 else fail(id, "FileMesh") end
		-- ground (FX1): the base is ON the pivot plane (height 0), across where it was; the pivot did not move or turn
		if near((after.rootBase - (before.rootBase + lift)).Magnitude, 0) and near(after.rootBase.Y, 0) then okBase += 1 else fail(id, "base " .. tostring(after.rootBase)) end
		if near((after.pivot.Position - before.pivot.Position).Magnitude, 0) and near((after.pivot.LookVector - before.pivot.LookVector).Magnitude, 0) then
			okRot += 1
		else
			fail(id, "pivot")
		end
		-- the ghost path (no id argument: found from the clone's name / DecorArt) gives the same factor
		local g = prep(m)
		if Grid.fitModel(g, "decor", nil) == f and Grid.decorIdOf(g) == id then okName += 1 else fail(id, "id from model") end
		g:Destroy()
		c:Destroy()
	end
	check(`decor templates measured ({nD})`, nD >= 20, nD)
	check(`RenderScale = decorScale x row scale < 1 ({okRS} / {nD})`, okRS == nD, table.concat(miss, " "))
	check(`Root (tap target) scaled by the factor ({okRoot} / {nD})`, okRoot == nD, table.concat(miss, " "))
	check(`Collider (walk collision) scaled about the base ({okCol} / {nD})`, okCol == nD, table.concat(miss, " "))
	check(`FileMesh Scale and part offsets scaled about the base ({okMesh} / {nD})`, okMesh == nD, table.concat(miss, " "))
	check(`art base ON the pivot plane, the floor top (FX1; was 0.1 below) ({okBase} / {nD})`, okBase == nD, table.concat(miss, " "))
	check(`pivot position and rotation kept ({okRot} / {nD})`, okRot == nD, table.concat(miss, " "))
	check(`ghost call without id = same factor ({okName} / {nD})`, okName == nD, table.concat(miss, " "))

	-- 5. placed at a rotated pose: base on the plot surface exactly as the unscaled model, turn kept
	if dFolder and dFolder:FindFirstChild("bench") then
		local pose = CFrame.new(10, 3, -20) * CFrame.Angles(0, math.rad(75), 0)
		local a, b = prep(dFolder.bench), prep(dFolder.bench)
		Grid.fitModel(a, "decor", nil, "bench")
		a:PivotTo(pose)
		b:PivotTo(pose)
		local baseOf = function(m: Model): Vector3
			local r = m:FindFirstChild("Root") :: BasePart
			return r.CFrame * Vector3.new(0, -r.Size.Y / 2, 0)
		end
		-- (FX1: the scaled bench's base is on the pose plane, y 3; the unscaled template still carries its 0.1 below)
		check("bench at a 75 degree pose: base on the pose plane (the unscaled template 0.1 below it)", near(baseOf(a).Y, 3) and near(baseOf(b).Y, 3 - 0.1))
		check("bench at a 75 degree pose: same facing", near((a:GetPivot().LookVector - b:GetPivot().LookVector).Magnitude, 0)
			and near(((a.Root :: BasePart).CFrame.LookVector - (b.Root :: BasePart).CFrame.LookVector).Magnitude, 0))
		check("bench at a 75 degree pose: collider half as wide", near((a.Collider :: BasePart).Size.X, (b.Collider :: BasePart).Size.X * DS))
		a:Destroy()
		b:Destroy()
	end

	-- 6. Studio override + refit in place (what the lead's comparison uses)
	local hac = game:GetService("ReplicatedStorage").HAC
	local old = hac:GetAttribute("DecorScale")
	local okR, errR = pcall(function()
		hac:SetAttribute("DecorScale", nil)
		check("no override -> Config value", Grid.decorScaleOverride() == nil and Grid.decorFactor("bench") == DS * (if Decor.byId.bench and type(Decor.byId.bench.scale) == "number" then Decor.byId.bench.scale else 1))
		if dFolder and dFolder:FindFirstChild("lamp_post") then
			local c = prep(dFolder.lamp_post)
			local s0 = snapshot(c)
			Grid.fitModel(c, "decor", nil, "lamp_post")
			hac:SetAttribute("DecorScale", 0.65)
			check("override 0.65 read in Studio", Grid.decorScaleOverride() == 0.65)
			local nf = Grid.refitDecor(c)
			local s1 = snapshot(c)
			check(`refitDecor -> 0.65 x row ({nf})`, nf ~= nil and near(nf, 0.65 * ((Decor.byId.lamp_post or {}).scale or 1)) and c:GetAttribute("RenderScale") == nf)
			check("refit: Collider = authored x new factor", near((s1.colSize - s0.colSize * nf).Magnitude, 0))
			check("refit: base still on the ground (the pivot plane)", near((s1.rootBase - Vector3.new(s0.rootBase.X, 0, s0.rootBase.Z)).Magnitude, 0))
			hac:SetAttribute("DecorScale", 5)
			check("silly override (5) ignored", Grid.decorScaleOverride() == nil)
			c:Destroy()
		end
	end)
	hac:SetAttribute("DecorScale", old)
	check("override checks ran (attribute restored)", okR and hac:GetAttribute("DecorScale") == old, errR)

	return { passed = passed, failed = failed, lines = lines }
end
