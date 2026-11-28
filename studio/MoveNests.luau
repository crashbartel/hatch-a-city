-- STALE SINCE M15 PART B (R15-52, 2026-11-22): do NOT run this on a world built after the sign roll-out. The plot's
-- EntrancePost is no longer a pole one slot right of Cradle 5 (plot-local x 21): its number blade and name plate hang
-- on the street lamp at plot-local (24, 52.5) (studio/BuildWorld.luau; QA_Neighborhood G7 pins them). This one-time
-- migration would move them off the lamp. Kept for the record only.
-- M12 B30 (owner change 1, contract 1.1): moves every plot's Cradle1..5, Spawn and EntrancePost in an EXISTING world to
-- the spots BuildWorld now builds (cradle i at plot-local x Grid.CRADLE_X[i], Spawn at Grid.ARRIVAL - (4.5, 0, 5), the
-- post one slot right of Cradle 5), without
-- rebuilding HAC_World. Edit mode, after a sync. Idempotent (sets absolute spots). Names, attributes and children
-- are untouched, so saved cradle indices keep their meaning.
-- Run with: return loadstring(game.ServerStorage.HAC_Recipes.MoveNests.Source)()()
return function(): string
	assert(game.PlaceId == 0, "wrong place")
	local Grid = require(game:GetService("ReplicatedStorage").HAC.Shared.Grid) :: any
	local half = Grid.SIZE * Grid.CELL_STUDS / 2
	local plots = workspace:WaitForChild("HAC_World"):WaitForChild("Plots")
	local moved, out = 0, {}
	for _, plot in plots:GetChildren() do
		local floor = plot:FindFirstChild("Floor")
		local cradles = plot:FindFirstChild("Cradles")
		if not (plot:IsA("Model") and floor and cradles) then
			continue
		end
		local xs = {}
		for i = 1, 5 do
			local c = cradles:FindFirstChild("Cradle" .. i) :: Model?
			local base = c and c.PrimaryPart
			assert(c and base, plot.Name .. ".Cradle" .. i .. " or its Base missing")
			-- same CFrame as BuildWorld's Base
			local want = floor.CFrame * CFrame.new(Grid.CRADLE_X[i], 1.1, half + Grid.CRADLE_Z) * CFrame.Angles(0, 0, math.pi / 2)
			c:PivotTo(want * base.CFrame:Inverse() * c:GetPivot())
			moved += 1
			table.insert(xs, string.format("%g", floor.CFrame:PointToObjectSpace(base.Position).X))
		end
		local sp = plot:FindFirstChild("Spawn")
		if sp and sp:IsA("BasePart") then
			sp.CFrame = floor.CFrame * CFrame.new(Grid.ARRIVAL.X - 4.5, 1.1, Grid.ARRIVAL.Z - 5)
		end
		-- the entrance post, as BuildWorld's entrancePost: Pole at `at` * (0, 2.8, 0)
		local post = plot:FindFirstChild("EntrancePost") :: Model?
		local pole = post and post.PrimaryPart
		if post and pole then
			local at = floor.CFrame * CFrame.new(Grid.CRADLE_X[5] + Grid.CRADLE_GAP, -0.5, half + Grid.PORCH_DEPTH + 3)
			post:PivotTo(at * CFrame.new(0, 2.8, 0) * pole.CFrame:Inverse() * post:GetPivot())
			table.insert(xs, string.format("post %g", floor.CFrame:PointToObjectSpace(pole.Position).X))
		end
		table.insert(out, plot.Name .. " x " .. table.concat(xs, " "))
	end
	table.sort(out)
	return `MoveNests: {moved} cradles\n` .. table.concat(out, "\n")
end
