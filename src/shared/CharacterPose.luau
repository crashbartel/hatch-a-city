--!strict
-- M14 Part 5 (CM1 round 2): the seller characters' POSE MATHS, pure (no services, no instances; CFrame / Vector3 only),
-- used by the game (src/client/CharacterMotion.luau, src/client/Santa.luau's corner props) AND the Edit preview
-- (studio/PreviewCharacters.luau), so the two cannot disagree. Also the import plan of a `hac-characters/1` manifest
-- (studio/ImportCharacters.luau). Tested by src/tests/CharacterPlanSpec.luau.
--   key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles about the pivot),
--           scale (per axis, about the pivot, after the rotation), ease (of the segment starting at this key) }
--   local = CFrame.new(pv*f + pos*f) * [Ry(headYaw) for Head] * Angles * CFrame.new(-pv*f)
--   world[piece] = (world[parent] or roots[piece] or base) * local; part.CFrame = world[piece] (scale 1) or
--   parentWorld * CFrame.new(pv*f + pos*f) * R * CFrame.new(-(s * pv*f)) (scale s, NOT passed to children);
--   SpecialMesh.Scale = rest scale * s. Every part rests at the model origin (vertices in model space).
local Pose = {}

Pose.HEIGHT = 6.7 -- R12-4: a seller is shown this tall unless its manifest says gameHeight
Pose.HIDE_BELOW = 0.01 -- a scale below this on any axis = hidden (LocalTransparencyModifier 1)
-- Santa's corner (Santa.luau T; M12 B33): his v1 model origin in the corner frame, the corner scale, the "stall" layout
Pose.SANTA = { AT = Vector3.new(-2.45, 0, 0.55), SCALE = 1.2, STALL_AT = Vector3.new(1.45, 0, -4.125), FRONT_Z = -4.4 }

-- the v2 gardener's feet in VendorStand_garden's frame (director's ruling after RC2: she stands in the open in front of
-- the booth's west part; world today (-265.0, 0.0, -25.9), facing the street). Vendors.luau and the preview use it.
Pose.GARDEN_OPEN = CFrame.new(1.0, -0.4, -5.3)
-- Santa's corner layout of the two reindeer (Santa.luau CORNER rows: x, z, yawDeg), for the preview
Pose.REINDEER = { reindeer_a = { "sc_reindeer_a", 5.6, 4.75, -90 }, reindeer_b = { "sc_reindeer_b", 5.2, 2.3, -90 } }

-- the corner frame -> world, scaled about Santa's standing point (Santa.luau place(): B33)
function Pose.place(standCF: CFrame, cf: CFrame): CFrame
	return standCF * CFrame.new(cf.Position * Pose.SANTA.SCALE) * cf.Rotation
end

-- Santa's standing frame from the street's SantaStand attribute (Santa.luau build: scaled about the front line)
function Pose.santaStand(stand: CFrame): CFrame
	return stand * CFrame.new(0, 0, Pose.SANTA.FRONT_Z * (1 - Pose.SANTA.SCALE))
end

-- easing of one segment, u in [0, 1]: a VERBATIM copy of HatchSequence.EASE (the sampler the characters used before)
local C1 = 1.70158
Pose.EASE = {
	linear = function(u)
		return u
	end,
	constant = function(_)
		return 0
	end,
	sine_in = function(u)
		return 1 - math.cos(u * math.pi / 2)
	end,
	sine_out = function(u)
		return math.sin(u * math.pi / 2)
	end,
	sine_inout = function(u)
		return -(math.cos(math.pi * u) - 1) / 2
	end,
	quad_in = function(u)
		return u * u
	end,
	quad_out = function(u)
		return 1 - (1 - u) * (1 - u)
	end,
	quad_inout = function(u)
		if u < 0.5 then
			return 2 * u * u
		end
		return 1 - (-2 * u + 2) ^ 2 / 2
	end,
	cubic_out = function(u)
		return 1 - (1 - u) ^ 3
	end,
	back_out = function(u)
		local v = u - 1
		return 1 + (C1 + 1) * v * v * v + C1 * v * v
	end,
}
local EASE = Pose.EASE

-- one track at time t -> px, py, pz, rx, ry, rz (deg), sx, sy, sz (HatchSequence.sample without `fade`)
function Pose.sample(keys: any, t: number): (number, number, number, number, number, number, number, number, number)
	local a = keys[1]
	local n = #keys
	if t > a.t then
		local last = keys[n]
		if t >= last.t then
			a = last
		else
			for i = 1, n - 1 do
				local b = keys[i + 1]
				if t < b.t then
					a = keys[i]
					local e = (EASE[a.ease] or EASE.linear)((t - a.t) / (b.t - a.t))
					local ap, bp, ar, br = a.pos, b.pos, a.rotDeg, b.rotDeg
					local as, bs = a.scale or { 1, 1, 1 }, b.scale or { 1, 1, 1 }
					return ap[1] + (bp[1] - ap[1]) * e, ap[2] + (bp[2] - ap[2]) * e, ap[3] + (bp[3] - ap[3]) * e,
						ar[1] + (br[1] - ar[1]) * e, ar[2] + (br[2] - ar[2]) * e, ar[3] + (br[3] - ar[3]) * e,
						as[1] + (bs[1] - as[1]) * e, as[2] + (bs[2] - as[2]) * e, as[3] + (bs[3] - as[3]) * e
				end
			end
		end
	end
	local p, r, s = a.pos, a.rotDeg, a.scale or { 1, 1, 1 }
	return p[1], p[2], p[3], r[1], r[2], r[3], s[1], s[2], s[3]
end

-- the figure scale: shown gameHeight (default 6.7) tall from its authored height
function Pose.scaleFor(height: number?, gameHeight: number?): number
	if not height or height <= 0 then
		return 1
	end
	return (gameHeight or Pose.HEIGHT) / height
end

-- out[piece] = { px, py, pz, rx, ry, rz, sx, sy, sz } of `clipName` at t (rest = 0 offsets, scale 1, for a piece the
-- clip does not key or a missing clip); tables in `out` are reused
function Pose.values(data: any, clipName: string?, t: number, out: { [string]: { number } }): { [string]: { number } }
	local clip = clipName and data.clips[clipName]
	local tracks = clip and clip.tracks
	for _, name in data.order do
		local v = out[name]
		if not v then
			v = { 0, 0, 0, 0, 0, 0, 1, 1, 1 }
			out[name] = v
		end
		local keys = tracks and tracks[name]
		if keys then
			v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9] = Pose.sample(keys, t)
		else
			v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9] = 0, 0, 0, 0, 0, 0, 1, 1, 1
		end
	end
	return out
end

-- blend `to` (in place) from `from` by weight u; a piece in `snap` keeps `to`'s scale (scale never blends: director's
-- rule, a scaled piece snaps to the new clip's scale)
function Pose.blend(from: { [string]: { number } }, to: { [string]: { number } }, u: number, snap: { [string]: any }?)
	for name, v in to do
		local a = from[name]
		if a then
			local last = if snap and snap[name] then 6 else 9
			for i = 1, last do
				v[i] = a[i] + (v[i] - a[i]) * u
			end
		end
	end
end

-- part CFrames and mesh scales for values `vals`. opts = { base: CFrame, f: number, roots: {[piece] = CFrame}?,
-- headYaw: number? (degrees, on the piece named Head, in its parent's frame) }. outCf[piece] = the part's CFrame,
-- outScale[piece] = the scale factor (Vector3) for its mesh, world[piece] = the piece's frame (children hang on it)
function Pose.solve(data: any, vals: { [string]: { number } }, opts: any, outCf: { [string]: CFrame }, outScale: { [string]: Vector3 },
	world: { [string]: CFrame }?)
	local w = world or {}
	local f = opts.f or 1
	local roots = opts.roots or {}
	local yaw = opts.headYaw or 0
	for _, name in data.order do
		local piece = data.pieces[name]
		local v = vals[name]
		if not (piece and v) then
			continue
		end
		local pv = Vector3.new(piece.pivot[1], piece.pivot[2], piece.pivot[3]) * f
		local rot = CFrame.Angles(math.rad(v[4]), math.rad(v[5]), math.rad(v[6]))
		if name == "Head" and yaw ~= 0 then
			rot = CFrame.Angles(0, math.rad(yaw), 0) * rot
		end
		local parentCf = (piece.parent and w[piece.parent]) or roots[name] or opts.base
		local loc = parentCf * CFrame.new(pv + Vector3.new(v[1], v[2], v[3]) * f) * rot
		w[name] = loc * CFrame.new(-pv)
		local s = Vector3.new(v[7], v[8], v[9])
		outScale[name] = s
		outCf[name] = if s == Vector3.one then w[name] else loc * CFrame.new(-(pv * s))
	end
end

function Pose.hidden(s: Vector3): boolean
	return s.X < Pose.HIDE_BELOW or s.Y < Pose.HIDE_BELOW or s.Z < Pose.HIDE_BELOW
end

-- Santa's motion with the v2 clips: v1 pieces + the new ones; v2's order, plus v1 pieces it leaves out (Stall, Eggs:
-- the "stall" layout keeps them, at rest on their own root)
function Pose.mergeSanta(v1: any, v2: any): any
	local pieces = table.clone(v1.pieces)
	for k, p in (type(v2.pieces) == "table" and v2.pieces) or {} do
		pieces[k] = p
	end
	local order = table.clone(v2.order or v1.order)
	local has = {}
	for _, n in order do
		has[n] = true
	end
	for _, n in v1.order do
		if not has[n] then
			table.insert(order, n)
			has[n] = true
		end
	end
	return { order = order, pieces = pieces, clips = v2.clips }
end

-- Santa's corner convention (SantaCornerMotionData header): keys give the ABSOLUTE pivot position; a child is keyed in
-- its parent's REST frame. Object-local part CFrames and mesh scale factors of `tracks` at t; a piece `tracks` does not
-- key takes `idle` at t = 0 (when given: the nod ends in the idle's first frame), else it is left out.
-- r3: the corner convention split in two so a blend can sit between: the VALUES (absolute pivot position, rotation,
-- scale) of `tracks` at t (a piece `tracks` does not key takes `idle` at 0 when given) ...
function Pose.cornerValues(pieces: any, tracks: any, t: number, idle: any?, out: { [string]: { number } }): { [string]: { number } }
	for name in pieces do
		local keys, tt = tracks[name], t
		if not keys and idle then
			keys, tt = idle[name], 0
		end
		if keys then
			local v = out[name] or {}
			v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9] = Pose.sample(keys, tt)
			out[name] = v
		end
	end
	return out
end

-- ... and the object-local part CFrames / mesh scale factors of such values (roots first, then children)
function Pose.cornerSolveValues(pieces: any, vals: { [string]: { number } }, outCf: { [string]: CFrame }, outScale: { [string]: Vector3 })
	local cfOf = {}
	local function one(name: string)
		local piece, v = pieces[name], vals[name]
		if not (piece and v) then
			return
		end
		local pieceCF = CFrame.new(v[1], v[2], v[3]) * CFrame.Angles(math.rad(v[4]), math.rad(v[5]), math.rad(v[6]))
		cfOf[name] = pieceCF
		local frame = CFrame.identity
		if piece.parent and cfOf[piece.parent] then
			local pp = pieces[piece.parent].pivot
			frame = cfOf[piece.parent] * CFrame.new(pp[1], pp[2], pp[3]):Inverse()
		end
		local s = Vector3.new(v[7], v[8], v[9])
		local pv = Vector3.new(piece.pivot[1], piece.pivot[2], piece.pivot[3])
		outCf[name] = frame * pieceCF * CFrame.new(-(s * pv))
		outScale[name] = s
	end
	local names = {}
	for name in pieces do
		table.insert(names, name)
	end
	table.sort(names)
	for _, name in names do
		if not pieces[name].parent then
			one(name)
		end
	end
	for _, name in names do
		if pieces[name].parent then
			one(name)
		end
	end
end

-- the reindeer nod's blend-in (r3, QA Q6 MAJOR 2): weight (smoothstep) at t into the nod. The window is at least
-- NOD_BLEND (0.2 s) and grows with the gap between the idle pose and the nod's first frame (NOD_SPEED degrees per
-- second, at most NOD_BLEND_MAX), so the head never swings faster than the authored nod itself (about 2.2 degrees per
-- 60 fps frame); a fixed 0.2 s window turned reindeer B's head 5.8 degrees in one frame for a 42-degree gap.
Pose.NOD_BLEND = 0.2
Pose.NOD_BLEND_MAX = 0.5
Pose.NOD_SPEED = 90
function Pose.nodBlendFor(gapDeg: number): number
	return math.clamp(gapDeg / Pose.NOD_SPEED, Pose.NOD_BLEND, Pose.NOD_BLEND_MAX)
end
function Pose.nodWeight(t: number, window: number?): number
	local u = math.clamp(t / (window or Pose.NOD_BLEND), 0, 1)
	return u * u * (3 - 2 * u)
end
-- the largest rotation (degrees) between two value sets, piece by piece (the rotation from one pose to the other)
function Pose.rotGap(a: { [string]: { number } }, b: { [string]: { number } }): number
	local gap = 0
	for name, v in b do
		local w = a[name]
		if w then
			local ra = CFrame.Angles(math.rad(w[4]), math.rad(w[5]), math.rad(w[6]))
			local rb = CFrame.Angles(math.rad(v[4]), math.rad(v[5]), math.rad(v[6]))
			local _, ang = (ra:Inverse() * rb):ToAxisAngle()
			gap = math.max(gap, math.deg(math.abs(ang)))
		end
	end
	return gap
end

function Pose.cornerSolve(pieces: any, tracks: any, t: number, idle: any?, outCf: { [string]: CFrame }, outScale: { [string]: Vector3 })
	local cfOf = {}
	local function one(name: string)
		local piece = pieces[name]
		local keys, tt = tracks[name], t
		if not keys and idle then
			keys, tt = idle[name], 0
		end
		if not (keys and piece) then
			return
		end
		local px, py, pz, rx, ry, rz, sx, sy, sz = Pose.sample(keys, tt)
		local pieceCF = CFrame.new(px, py, pz) * CFrame.Angles(math.rad(rx), math.rad(ry), math.rad(rz))
		cfOf[name] = pieceCF
		local frame = CFrame.identity
		if piece.parent and cfOf[piece.parent] then
			local pp = pieces[piece.parent].pivot
			frame = cfOf[piece.parent] * CFrame.new(pp[1], pp[2], pp[3]):Inverse()
		end
		local s = Vector3.new(sx, sy, sz)
		local pv = Vector3.new(piece.pivot[1], piece.pivot[2], piece.pivot[3])
		outCf[name] = frame * pieceCF * CFrame.new(-(s * pv))
		outScale[name] = s
	end
	local names = {}
	for name in pieces do
		table.insert(names, name)
	end
	table.sort(names)
	for _, name in names do
		if not pieces[name].parent then
			one(name)
		end
	end
	for _, name in names do
		if pieces[name].parent then
			one(name)
		end
	end
end

-- the import plan of a decoded `hac-characters/1` manifest: { set, prefix, texture, extends, chars = { {id, order,
-- pieces, label, height, gameHeight, size, tris} }, errors = { string } }. With `extends`, `order` may list the base
-- set's pieces too: only the names present in `pieces` are built (santa_v2 lists all 8, brings only GiftEgg).
function Pose.importPlan(manifest: any): any
	local plan = { chars = {}, errors = {} }
	local function bad(s: string)
		table.insert(plan.errors, s)
	end
	if type(manifest) ~= "table" or manifest.format ~= "hac-characters/1" then
		bad("not a hac-characters/1 manifest")
		return plan
	end
	if type(manifest.characters) ~= "table" then
		bad("no `characters` block")
		return plan
	end
	plan.set = tostring(manifest.set or "characters")
	plan.prefix = manifest.mesh_id_prefix or ("rbxasset://HAC/" .. plan.set .. "/")
	plan.texture = manifest.texture
	plan.extends = if type(manifest.extends) == "string" then manifest.extends else ""
	local ids = {}
	for id in manifest.characters do
		table.insert(ids, id)
	end
	table.sort(ids)
	for _, id in ids do
		local v = manifest.characters[id]
		if type(v) ~= "table" or type(v.pieces) ~= "table" then
			bad(`{id}: no pieces`)
			continue
		end
		local extends = if type(v.extends) == "string" and v.extends ~= "" then v.extends else plan.extends
		local order = {}
		if type(v.order) == "table" then
			for _, name in v.order do
				if v.pieces[name] then
					table.insert(order, name)
				elseif extends == "" then
					bad(`{id}.{name}: in order but not in pieces`)
				end
			end
		end
		local listed = {}
		for _, n in order do
			listed[n] = true
		end
		local extra = {}
		for name in v.pieces do
			if not listed[name] then
				table.insert(extra, name)
			end
		end
		table.sort(extra)
		for _, n in extra do
			table.insert(order, n)
		end
		if #order > 10 then
			bad(`{id}: {#order} pieces (at most 10)`)
		end
		local pieces = {}
		for _, name in order do
			local o = v.pieces[name]
			if type(o.mesh) ~= "string" or type(o.pivot) ~= "table" then
				bad(`{id}.{name}: mesh and pivot needed`)
				continue
			end
			if o.parent and o.parent ~= "" and not v.pieces[o.parent] and extends == "" then
				bad(`{id}.{name}: parent {o.parent} not in this set`)
			end
			pieces[name] = {
				mesh = o.mesh, parent = o.parent or "", pivot = o.pivot, tris = tonumber(o.tris) or 0,
				color = if type(o.color) == "table" then o.color else { 200, 200, 200 }, emissive = o.emissive == true,
				scaled = o.scaled == true, transparency = math.clamp(tonumber(o.transparency) or 0, 0, 1),
			}
		end
		table.insert(plan.chars, {
			id = id, order = order, pieces = pieces, label = v.label or "", height = tonumber(v.height),
			gameHeight = tonumber(v.gameHeight), size = if type(v.size) == "table" then v.size else { 2, 0, 2 },
			tris = tonumber(v.tris), extends = extends,
		})
	end
	return plan
end

return Pose
