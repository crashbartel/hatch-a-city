--!strict
-- M15 PB FX5 second pass (QB1 F1): is a point inside a building's SHAPE (pure; SeeThrough asks, BuildingProfileSpec
-- pins it). SeeThrough tested the camera against the whole CollisionBox (the art's bounding box), so a camera in the
-- free air beside a tapered roof (the stargazer's telescope, a pagoda's spire) faded the whole building. The shape is
-- BuildingProfileData (generated offline by tools/building_profile.py from the place's templates and the mesh files):
-- K horizontal slices of the box, each with the horizontal bounds of the art inside that slice, as fractions of the box
-- size in the box's own frame. The box stays the fallback for an id without a profile.
--   inside(id, lp, size, margin): lp = the point in the CollisionBox's own frame (studs; CFrame:PointToObjectSpace),
--   size = the box size (studs; the placed size, so a scaled model works), margin = how far outside the art still
--   counts (SeeThrough: ENTER 0.5 to fade, LEAVE 1.5 to stay faded). True when the point lies within margin of the box
--   AND, if the id has a profile, within margin of the bounds of some slice that reaches within margin of its height.
local Data = require(script.Parent:WaitForChild("BuildingProfileData"))

local BuildingProfile = {}

BuildingProfile.K = Data.K
BuildingProfile.ids = Data.ids

function BuildingProfile.has(id: string): boolean
	return Data.ids[id] ~= nil
end

-- the box test alone (the fallback, and the first gate of the shape test)
function BuildingProfile.inBox(lp: Vector3, size: Vector3, margin: number): boolean
	local h = size / 2
	return math.abs(lp.X) <= h.X + margin and math.abs(lp.Y) <= h.Y + margin and math.abs(lp.Z) <= h.Z + margin
end

-- prof: a K * 4 array (x0, x1, z0, z1 per slice, bottom first, fractions of the box size); nil = the box
function BuildingProfile.insideProfile(prof: { number }?, lp: Vector3, size: Vector3, margin: number): boolean
	if not BuildingProfile.inBox(lp, size, margin) then
		return false
	end
	if prof == nil then
		return true
	end
	local k = #prof // 4
	if k < 1 or size.Y <= 0 then
		return true
	end
	local step = size.Y / k
	local y0 = -size.Y / 2
	-- the slices whose height range comes within margin of the point
	local i0 = math.clamp(math.floor((lp.Y - margin - y0) / step), 0, k - 1)
	local i1 = math.clamp(math.floor((lp.Y + margin - y0) / step), 0, k - 1)
	for i = i0, i1 do
		local b = i * 4
		local x0, x1, z0, z1 = prof[b + 1] * size.X, prof[b + 2] * size.X, prof[b + 3] * size.Z, prof[b + 4] * size.Z
		if x0 <= x1 and z0 <= z1 and lp.X >= x0 - margin and lp.X <= x1 + margin and lp.Z >= z0 - margin and lp.Z <= z1 + margin then
			return true
		end
	end
	return false
end

function BuildingProfile.inside(id: string, lp: Vector3, size: Vector3, margin: number): boolean
	return BuildingProfile.insideProfile(Data.ids[id], lp, size, margin)
end

return BuildingProfile
