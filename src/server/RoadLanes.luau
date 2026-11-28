--!strict
-- M12 B32 (owner change 3, contract 1.3): the two road lanes carry players. Each lane gets invisible anchored "belt"
-- parts 0.01 above the asphalt whose AssemblyLinearVelocity is the lane speed: the engine carries a standing avatar
-- at that speed and adds it to walking (measured in Play, docs/m12/B32_road.md). Upper lane (z < median) moves -X,
-- Lower lane (z > median) moves +X, the direction of the arrows (studio/BuildStreet.luau makeLayout `lanes`).
-- Geometry comes from the place's own Street at server start, never from fixed x values: the road from
-- Street.Road.Asphalt, the lanes' inner edges from Street.Median.MedianKerb_*, the still crossings from every part in
-- Street.Crossings (their x extent), and Tuning.ROAD.runOut still studs at each street end. Sidewalks, median, kerb
-- ramps and front paths are not road, so they never move. Belts live in Workspace.HAC_RoadLanes (attributes Lane,
-- Speed) so the client cue (src/client/RoadCue.luau) can read them; nothing is saved, no remote.
-- M14 S1 (owner: "quicker, smoother"): Tuning.ROAD.speed 20; one belt per lane that runs on through the inner
-- crossings (only a crossing at a street end stays still, as a landing); each belt carries a "Surface" Texture that the
-- client scrolls, and the built arrows / dashes lying on a belt are hidden at start.

local RoadLanes = {}

local AssetMap = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("AssetMap")) -- published copy: uploaded assets
-- M14 S1: the scrolling lane surface (art/export/roadlane_v1/make_roadlane_v1.py): a soft chevron pointing +U, one per
-- `tile` studs along the lane, stretched across the lane's width; white art, so `transparency` sets how strongly it shows
local SURFACE = { image = "rbxasset://HAC/roadlane_v1/rl_lane_chevron_v1.png", tile = 8, transparency = 0.65 }

export type Seg = { lane: string, x0: number, x1: number, z0: number, z1: number, vx: number }

-- Pure: belt segments for road { x0, x1, z0, z1 }, median { z0, z1 }, crossing x bands cuts { {x0, x1} }.
function RoadLanes.plan(road: { [string]: number }, median: { [string]: number }, cuts: { { number } }, runOut: number, speed: number): { Seg }
	local x0, x1 = road.x0 + runOut, road.x1 - runOut
	table.sort(cuts, function(a, b)
		return a[1] < b[1]
	end)
	local ranges, cur = {}, x0
	for _, c in cuts do
		if c[1] > cur then
			table.insert(ranges, { cur, math.min(c[1], x1) })
		end
		cur = math.max(cur, c[2])
	end
	if cur < x1 then
		table.insert(ranges, { cur, x1 })
	end
	-- M14 S1: one belt per lane, continuous through the inner crossings: from the start of the first open range to the
	-- end of the last, so only a crossing at a street end (the West one, beside the run-out) stays still as a landing
	local out: { Seg } = {}
	if #ranges == 0 or ranges[#ranges][2] - ranges[1][1] <= 1 then
		return out
	end
	for _, lane in { { "Upper", road.z0, median.z0, -1 }, { "Lower", median.z1, road.z1, 1 } } do
		table.insert(out, { lane = lane[1], x0 = ranges[1][1], x1 = ranges[#ranges][2], z0 = lane[2], z1 = lane[3], vx = lane[4] * speed })
	end
	return out
end

-- self-check (contract: new logic gets a check): inner crossings joined, the end crossing and run-outs still, both directions
do
	local s = RoadLanes.plan({ x0 = -150, x1 = 150, z0 = -15, z1 = 15 }, { z0 = -3, z1 = 3 }, { { 42, 50 }, { -142, -134 }, { -50, -42 } }, 8, 20)
	assert(#s == 2 and s[1].lane == "Upper" and s[1].x0 == -134 and s[1].x1 == 142 and s[1].z1 == -3 and s[1].vx == -20, "RoadLanes.plan self-check 1")
	assert(s[2].lane == "Lower" and s[2].x0 == -134 and s[2].x1 == 142 and s[2].z0 == 3 and s[2].z1 == 15 and s[2].vx == 20, "RoadLanes.plan self-check 2")
	assert(#RoadLanes.plan({ x0 = -150, x1 = 150, z0 = -15, z1 = 15 }, { z0 = -3, z1 = 3 }, {}, 8, 20) == 2, "RoadLanes.plan self-check 3")
end

local function xz(p: BasePart): (number, number, number, number)
	local h = p.Size / 2
	return p.Position.X - h.X, p.Position.X + h.X, p.Position.Z - h.Z, p.Position.Z + h.Z
end

function RoadLanes.start(Tuning: any)
	local cfg = Tuning and Tuning.ROAD
	local world = workspace:FindFirstChild("HAC_World")
	local street = world and world:FindFirstChild("Street")
	local asphalt = street and street:FindFirstChild("Road") and street.Road:FindFirstChild("Asphalt")
	local medianF = street and street:FindFirstChild("Median")
	local kerb = medianF and medianF:FindFirstChild("MedianKerb_1")
	if not (cfg and asphalt and asphalt:IsA("BasePart") and kerb and kerb:IsA("BasePart")) then
		warn("[HAC] RoadLanes: Tuning.ROAD or Street road / median missing; lanes stay still")
		return
	end
	local rx0, rx1, rz0, rz1 = xz(asphalt)
	local _, _, mz0, mz1 = xz(kerb)
	local cuts = {}
	local cf = street:FindFirstChild("Crossings")
	for _, p in (if cf then cf:GetChildren() else {}) do
		if p:IsA("BasePart") then
			local a, b = xz(p)
			table.insert(cuts, { a, b })
		end
	end
	local top = asphalt.Position.Y + asphalt.Size.Y / 2 + 0.01
	local old = workspace:FindFirstChild("HAC_RoadLanes")
	if old then
		old:Destroy()
	end
	local folder = Instance.new("Folder")
	folder.Name = "HAC_RoadLanes"
	local segs = RoadLanes.plan({ x0 = rx0, x1 = rx1, z0 = rz0, z1 = rz1 }, { z0 = mz0, z1 = mz1 }, cuts, cfg.runOut, cfg.speed)
	-- a published place sees the surface only once its image is uploaded (AssetMap): until then no surface, and the built
	-- arrows stay as the (still) direction cue
	local image = AssetMap.resolve(SURFACE.image)
	local hasSurface = game.PlaceId == 0 or string.sub(image, 1, 15) ~= "rbxasset://HAC/"
	for i, s in segs do
		local p = Instance.new("Part")
		p.Name = string.format("Belt_%s_%d", s.lane, i)
		p.Anchored = true
		p.Size = Vector3.new(s.x1 - s.x0, 1, s.z1 - s.z0)
		-- M14 S1: on a Top face the texture's +U runs along -X (seen in Play), so a +X belt is turned half round to
		-- make +U its direction of travel (the box and its velocity are the same either way)
		p.CFrame = CFrame.new((s.x0 + s.x1) / 2, top - 0.5, (s.z0 + s.z1) / 2) * CFrame.Angles(0, if s.vx > 0 then math.pi else 0, 0)
		p.Transparency = 1
		p.CastShadow = false
		p.CanTouch = false
		p.AssemblyLinearVelocity = Vector3.new(s.vx, 0, 0)
		p:SetAttribute("Lane", s.lane)
		p:SetAttribute("Speed", s.vx)
		-- M14 S1: the lane's moving surface (src/client/RoadCue.luau slides it); renders on the invisible belt
		if hasSurface then
			local tex = Instance.new("Texture")
			tex.Name = "Surface"
			tex.Texture = image
			tex.Face = Enum.NormalId.Top
			tex.StudsPerTileU, tex.StudsPerTileV = SURFACE.tile, s.z1 - s.z0
			tex.Transparency = SURFACE.transparency
			tex.Parent = p
		end
		p.Parent = folder
	end
	-- M14 S1: the built arrows and lane dashes that lie on a belt would stand still on the moving surface: hide them
	-- (runtime only; the ones on still road stay)
	for _, fname in (if hasSurface then { "Arrows", "Lanes" } else {}) do
		local f = street:FindFirstChild(fname)
		for _, m in (if f then f:GetChildren() else {}) do
			if m:IsA("BasePart") then
				for _, s in segs do
					local c = m.Position
					if c.X > s.x0 and c.X < s.x1 and c.Z > s.z0 and c.Z < s.z1 then
						m.Transparency = 1
						break
					end
				end
			end
		end
	end
	folder.Parent = workspace
end

return RoadLanes
