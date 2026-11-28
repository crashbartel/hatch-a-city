--!nocheck
-- QA_VendorClearance.luau (M15 Part B, worker SK1; docs/M15_PART_B_PLAN.md 2.5, docs/m15/SK1_stall_refit_clearance.md).
-- Studio-only QA recipe; the game never loads it. "No clipping" as a number per seller and clip: every clip of a
-- seller is stepped every STEP seconds with the game's own debug hold (HAC_ClientDebug "chars" "hold", which the
-- running CharacterMotion poses on its next Heartbeat), every piece's REAL CFrame and SpecialMesh Scale / Offset is
-- read back, and the REAL mesh v2 vertices and triangles (generated offline from art/export/<set>/rbxmesh by
-- tools/gen_vendor_clearance_meshes.py into the content file Q.MESH_FILE, loaded at run time: Studio cannot read mesh
-- files, and the table must not be part of a published place) are posed with world = CFrame * (v * Scale + Offset),
-- the formula SpecialMesh draws with.
--
-- Measured per clip (labels in the output: PLAY + HOOK for the poses, the geometry is this recipe's own):
--   * Egg Shop sellers (standard, premium): the deepest penetration into each stall part read live from
--     Workspace.HAC_World.Shop (Counter = counter body, CounterTop = slab, StoreBack = back wall, VendorSign_<id>,
--     ShutterRolled as its box): every posed triangle is clipped exactly against the part's box and the depth is
--     measured from the box face on the seller's side (the face the feet are in front of). Plus BI1's slice numbers
--     (docs/m15/BI1_part_b_inspection.md section 2: y 2.0 / 2.5 / 2.9 against the Counter's back face, y 3.05 / 3.2
--     against the slab's back edge, max x of the slice minus that face) so BI1's results can be compared one to one.
--   * The four clearance rules of plan 2.5, referenced to the LIVE parts (so the same code checks today's and the
--     refitted stall; with the refit the numbers are the plan's F + 2.25, 3.27, F + 0.12, 3.4):
--       R1 between y slabTop - 0.95 and slabTop + 0.02 (lead's ruling, phase 2) nothing is forward of slabBack - 0.05
--       R2 anything forward of slabBack is at y >= slabTop + 0.02
--       R3 nothing is behind wallFace + 0.02 (wallFace = StoreBack's +X face)
--       R4 (lead's ruling, phase 2) at the PEAK pose of each clip's key gesture (Q.GESTURES: the gesturing hand(s) and
--          any shown prop, times from the figure's generator) the lowest vertex of those pieces is >= slabTop + 0.15;
--          transit frames and the waistband under a lean are exempt. Printed as "R4peak". SK1's stricter reading stays
--          printed as information ("R4moved"): every vertex more than 0.1 from where it was in the clip's first frame.
--     Worst value: R1 studs forward of the limit, R2 the lowest y forward of slabBack, R3 studs behind the limit, R4 the
--     lowest y. Pass = R1 <= 0, R2 none or >= limit, R3 <= 0, R4 >= limit.
--   * The head turn (phase 2): startLive() plays every clip LIVE (not held) with the avatar parked inside the game's
--     head-turn range at one side, then the other, records every frame's real pose and the yaw the game applied
--     (CharacterMotion info appliedYaw), and measures the same parts on those frames.
--   * Gardener and Santa (no counter): their own stall parts are meshes, so each one near the figure (the booth;
--     Santa's corner objects within NEAR studs) becomes a depth map seen from the figure's side (cells CELL studs,
--     the near and far surface of the mesh along the world axis from the figure to the object). A posed figure vertex
--     whose cell lies between the near and far surface is "inside"; depth = how far past the near surface. Vertices
--     only (a triangle edge through a thin part between two vertices is not seen) and the span between the surfaces
--     counts as solid (conservative for hollow shapes).
--
-- HOW TO RUN (Studio Play, local place; the bridge times out near 12 s per call, so the job runs in the background):
--   Server: return require(game.ServerStorage.HAC_Recipes.QA_VendorClearance).prep()
--           (copies this module and its mesh table to ReplicatedStorage.HAC_QA so the client can require them)
--   Client: return require(game.ReplicatedStorage.HAC_QA.QA_VendorClearance).start()      -- THE command (all four)
--           ...start({ ids = { "standard" }, clips = { "idle" }, step = 0.05, park = true })  -- a subset
--   Client: return require(game.ReplicatedStorage.HAC_QA.QA_VendorClearance).status()     -- poll until running = false
--   Client: return require(game.ReplicatedStorage.HAC_QA.QA_VendorClearance).report()     -- the table (text)
--   Client: ...startLive({ id = "standard" })   -- the head turn at both extremes, live clips; then status() / report()
--   Client: ...startBlends({ id = "standard" }) -- idle / action cut by greet, thanks, shrug through the real trigger
--           path (R15-23 gate included), every frame measured, plus the self-intersection read and the egg's flight
--   (every run also prints SELF: hand / forearm / egg inside the head or torso core box, for kinds in Q.SELF)
-- park = true (default) anchors the avatar at PARK for the run (more than HEAD.RANGE 14 and the greet radius 12 from
-- every seller, so no head turn and no greet disturbs a held pose; the camera stays within the 150-stud pose range)
-- and releases it afterwards. Every hold is released at the end. A Studio window in the background runs about 10
-- frames a second: the run then takes minutes (two frames per sample), the numbers do not change.
assert(game.PlaceId == 0, "QA_VendorClearance: local place only")

local RS = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Players = game:GetService("Players")

local NAME = "QA_VendorClearance"
local Q = {}
Q.STEP = 0.05
Q.IDS = { "standard", "premium", "garden", "santa" }
-- where each seller's clips (and their lengths) live: ReplicatedStorage.HAC.Client.<module>[<key>].clips
Q.MODULES = {
	standard = { "ShopkeepersV2MotionData", "standard" },
	premium = { "ShopkeepersV2MotionData", "premium" },
	garden = { "GardenerMotionData", "garden" },
	santa = { "SantaV2MotionData", "santa" },
}
-- by the figure's kind (CharacterMotion info `kind` "v3:standard"): the v3 vendor kit's module
-- M15 PB SK2 (RC6 S4): the three new v3 sellers' own index modules (else the recipe would sample the v2 clip lengths)
Q.MODULES_BY_KIND = {
	["v3:standard"] = { "VendorsV3MotionData", "standard" },
	["v3:premium"] = { "VendorsV3MotionDataPremium", "premium" },
	["v3:garden"] = { "VendorsV3MotionDataGarden", "garden" },
	["v3:santa"] = { "VendorsV3MotionDataSanta", "santa" },
}
-- R4 (lead's ruling): the PEAK of each clip's key gesture, { t, pieces } per clip, per figure kind. v3 Standard: the
-- times and pieces of VN1's generator (docs/m15/VN1_vendor_kit_standard.md, fix rounds 1 and 2, `--check` rule 4 lines;
-- VN1_scratch\check_fix2.txt)
Q.GESTURES = {
	["v3:standard"] = {
		idle = { { 3.35, { "ForeR", "Egg" }, "looks at the egg" } }, -- fix round 2: 3.35 (round 1: 3.85)
		greet = { { 0.58, { "ForeR" }, "wave" } },
		thanks = { { 0.45, { "ForeR", "ForeL" }, "clap 1" }, { 0.78, { "ForeR", "ForeL" }, "clap 2" } },
		shrug = { { 0.70, { "ForeR", "ForeL" }, "shrug" } },
		action = { { 0.95, { "ForeR", "Egg" }, "shows the egg" }, { 1.92, { "Egg", "Pan" }, "egg on the scale" },
			{ 2.15, { "ForeL" }, "taps the dial" }, { 2.45, { "ForeL" }, "taps again" } },
	},
	-- M15 PB SK2: the three new sellers, times and pieces from their generators' PEAKS tables
	-- (art/blender/hac_vendors_v3_premium.py V.PEAKS, _garden.py PEAKS, _santa.py V.PEAKS; read only)
	["v3:premium"] = {
		idle = { { 3.0, { "ForeL" }, "polishes the dome" } },
		greet = { { 0.6, { "ForeR" }, "hand on his chest, bowing" } },
		thanks = { { 0.7, { "ForeR", "Hat" }, "hat tipped" } },
		shrug = { { 0.7, { "ForeR", "ForeL" }, "shrug" } },
		action = { { 0.7, { "ForeL", "Dome" }, "dome lifted" }, { 0.62, { "ForeR" }, "ta-da" }, { 1.3, { "Egg" }, "the star shows" } },
	},
	["v3:garden"] = { -- (RC6 S4) her rule 4 is the waist line: >= feet + 3.0 (VN3 section 1)
		idle = { { 3.65, { "ForeR", "Can" }, "peeks into the can" } },
		greet = { { 0.32, { "ForeL" }, "hat tip" }, { 0.70, { "ForeL" }, "waves" } },
		thanks = { { 0.30, { "ForeR", "Can" }, "cheers 1" }, { 0.62, { "ForeR", "Can" }, "cheers 2" } },
		shrug = { { 0.7, { "ForeL" }, "shrug" } },
		action = { { 1.15, { "ForeR", "Can" }, "pours" }, { 1.00, { "Drops" }, "the water leaves the rose" },
			{ 3.7, { "Flower" }, "the flower is open" }, { 3.1, { "ForeL" }, "happy fist" } },
	},
	["v3:santa"] = { -- (VN4: his S4 rule reads the hand CENTRES >= 3.0; this recipe prints the lowest vertex, information)
		idle = { { 2.82, { "ForeL" }, "pats the gift" } },
		greet = { { 0.62, { "ForeL" }, "wave" } },
		thanks = { { 1.4, { "ForeL", "ForeR", "Gift" }, "holds the gift out" }, { 1.70, { "Gift" }, "hand-over pop" } },
		shrug = { { 0.7, { "ForeR", "ForeL" }, "shrug" } },
		action = { { 1.2, { "ForeR", "ForeL", "Head" }, "ho ho ho" }, { 2.8, { "ForeR" }, "waves down the street" } },
	},
}
-- M15 PB SK2: the real-blend cases at each new seller's own windows (startBlends: opts.actionT / idleT override)
Q.BLEND_T = {
	["v3:premium"] = { action = { 0.03, 0.1, 0.4, 0.8, 1.2, 1.3, 1.8, 2.5 }, idle = { 0.5, 2.3, 2.45, 2.9, 3.3, 3.55, 3.65, 5.0 } },
	["v3:garden"] = { action = { 0.3, 0.7, 0.95, 1.2, 1.5, 1.8, 2.2, 3.0, 3.7, 4.3 }, idle = { 0.5, 2.3, 2.5, 3.0, 3.6, 4.4, 5.2, 6.0 } },
	["v3:santa"] = { action = { 0.3, 1.0, 1.6, 2.4, 3.0, 3.8 }, idle = { 0.5, 2.3, 2.4, 2.82, 3.1, 3.45, 3.6, 4.0, 5.5 } },
}
-- self-intersection read (lead, after RC4): hand / forearm / carried-prop vertices inside the core box of the head or
-- the torso, both boxes in the figure's MODEL space (v3: every part rests at the model origin, so the part's CFrame
-- maps model space to the world). The boxes are RC4's (`RC4_scratch\rc4_measure.py` TORSO_CORE / HEAD_CORE: the shirt
-- block and the head block of plan 2.3), not VN1's. Depth = distance to the nearest box face.
Q.SELF = {
	["v3:standard"] = {
		boxes = { Torso = { Vector3.new(-1.15, 3.05, -0.62), Vector3.new(1.15, 5.15, 0.62) },
			Head = { Vector3.new(-0.75, 5.15, -0.75), Vector3.new(0.75, 6.70, 0.75) } },
		hands = { "ForeR", "ForeL", "Egg" },
	},
}
do -- M15 PB SK2: the same core boxes (the kit's shirt and head blocks) for the three new sellers, with their held props
	local boxes = Q.SELF["v3:standard"].boxes
	Q.SELF["v3:premium"] = { boxes = boxes, hands = { "ForeR", "ForeL", "Dome", "Egg" } }
	Q.SELF["v3:garden"] = { boxes = boxes, hands = { "ForeR", "ForeL", "Can" } }
	Q.SELF["v3:santa"] = { boxes = { Torso = { Vector3.new(-1.17, 3.05, -0.64), Vector3.new(1.17, 5.15, 0.64) }, Head = boxes.Head },
		hands = { "ForeR", "ForeL", "Gift" } }
end
Q.EGG_SHOP = { standard = true, premium = true }
Q.SHOP_PARTS = { "Counter", "CounterTop", "StoreBack", "VendorSign_%s", "ShutterRolled" }
Q.PARK = Vector3.new(-258, 3.5, 0) -- on the shop plaza: 22 studs from the Egg Shop stands, 26+ from the others
Q.NEAR = 6 -- studs: Santa's corner objects whose box comes this close to his rest box are his "stall parts"
Q.CELL = 0.1
Q.MOVE = 0.1 -- R4: a vertex that moved more than this since the clip's first frame is "moving"
Q.SLICE = { { 2.0, "Counter" }, { 2.5, "Counter" }, { 2.9, "Counter" }, { 3.05, "CounterTop" }, { 3.2, "CounterTop" } }

-- Server: copy this module and its mesh table where the client can require them
function Q.prep(): string
	assert(RunService:IsServer(), "prep runs on the SERVER (execute_luau Server)")
	local rec = game:GetService("ServerStorage"):FindFirstChild("HAC_Recipes")
	local f = RS:FindFirstChild("HAC_QA")
	if not f then
		f = Instance.new("Folder")
		f.Name = "HAC_QA"
		f.Parent = RS
	end
	for _, n in { NAME, NAME .. "Meshes" } do
		local old = f:FindFirstChild(n)
		if old then
			old:Destroy()
		end
	end
	local src = rec and rec:FindFirstChild(NAME)
	assert(src, NAME .. " missing in ServerStorage.HAC_Recipes: sync the lane first")
	src:Clone().Parent = f
	local meshes = Q.meshFolder() -- from the content file (this module's parent has no copy on the server)
	meshes.Name = NAME .. "Meshes"
	meshes.Parent = f
	return string.format("QA_VendorClearance: module + %d mesh modules copied to ReplicatedStorage.HAC_QA (Play only)", #meshes:GetChildren())
end

------------------------------------------------------------------------------------------------------- mesh table
local B64 = {}
do
	local a = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
	for i = 1, 64 do
		B64[string.byte(a, i)] = i - 1
	end
end
local function b64(s: string): buffer
	local n = #s
	local pad = if string.sub(s, -2) == "==" then 2 elseif string.sub(s, -1) == "=" then 1 else 0
	local len = n // 4 * 3 - pad
	local out = buffer.create(len)
	local o = 0
	for i = 1, n, 4 do
		local a, b, c, d = string.byte(s, i, i + 3)
		local x = B64[a] * 262144 + B64[b] * 4096 + (B64[c] or 0) * 64 + (B64[d] or 0)
		buffer.writeu8(out, o, x // 65536)
		if o + 1 < len then
			buffer.writeu8(out, o + 1, (x // 256) % 256)
		end
		if o + 2 < len then
			buffer.writeu8(out, o + 2, x % 256)
		end
		o += 3
	end
	return out
end

-- the mesh table (phase 2): a Folder of ModuleScripts loaded from the content file Q.MESH_FILE (never part of the
-- place: generated by tools/gen_vendor_clearance_meshes.py into the running Studio's content\HAC), or the copy prep()
-- put beside this module in ReplicatedStorage.HAC_QA for the client
-- M15 PB SK2: a NEW content file with the three new seller sets as well, written by tools/gen_vendor_clearance_meshes.py
-- (fix round 1: moved there from SK2_scratch); SK1's meshes.rbxmx stays the fallback when the new file is missing
Q.MESH_FILE = "rbxasset://HAC/qa_vendor_clearance/meshes_sk2.rbxmx"
Q.MESH_FILE_OLD = "rbxasset://HAC/qa_vendor_clearance/meshes.rbxmx"
local function meshFolder(): Instance
	local f = script.Parent:FindFirstChild(NAME .. "Meshes")
	if f and f:IsA("Folder") then
		return f
	end
	local ok, objs = pcall(function()
		return game:GetObjects(Q.MESH_FILE)
	end)
	if ok and objs and objs[1] then
		return objs[1]
	end
	-- fix round 1 (RD1 finding 2): SK1's older table as the fallback (no vendors_v3_premium / _garden / _santa meshes in
	-- it: those sellers then report "MESHES NOT IN THE TABLE"), with a message saying how to make the new one
	warn("[QA_VendorClearance] " .. Q.MESH_FILE .. " did not load (" .. tostring(objs) .. "): run python tools/gen_vendor_clearance_meshes.py"
		.. " (a Studio update wipes content/HAC). Falling back to " .. Q.MESH_FILE_OLD .. " (the Standard and the v2 sets only).")
	local ok2, objs2 = pcall(function()
		return game:GetObjects(Q.MESH_FILE_OLD)
	end)
	assert(ok2 and objs2 and objs2[1], "QA_VendorClearance: neither " .. Q.MESH_FILE .. " nor " .. Q.MESH_FILE_OLD
		.. " loads: run python tools/gen_vendor_clearance_meshes.py")
	return objs2[1]
end
Q.meshFolder = meshFolder
local meshTable = nil
local meshCache = {}
local function meshFor(key: string): any
	local m = meshCache[key]
	if m ~= nil then
		return m or nil
	end
	if not meshTable then
		meshTable = {}
		for _, mod in meshFolder():GetChildren() do
			if mod:IsA("ModuleScript") then
				for k, v in require(mod) do
					meshTable[k] = v
				end
			end
		end
	end
	local e = meshTable[key]
	if not e then
		meshCache[key] = false
		return nil
	end
	local vb, tb = b64(e.v), b64(e.t)
	local V = table.create(e.nv)
	for i = 0, e.nv - 1 do
		V[i + 1] = Vector3.new(buffer.readf32(vb, i * 12), buffer.readf32(vb, i * 12 + 4), buffer.readf32(vb, i * 12 + 8))
	end
	local T = table.create(e.nt * 3)
	for i = 0, e.nt * 3 - 1 do
		T[i + 1] = (if e.wide then buffer.readu32(tb, i * 4) else buffer.readu16(tb, i * 2)) + 1
	end
	m = { V = V, T = T, nt = e.nt, key = key }
	meshCache[key] = m
	return m
end
local function keyOf(sm: SpecialMesh): string
	return (string.gsub(sm.MeshId, "^rbxasset://HAC/", ""))
end
Q.meshFor = meshFor

-------------------------------------------------------------------------------------------------------- geometry
local function comp(p: Vector3, a: number): number
	return if a == 1 then p.X elseif a == 2 then p.Y else p.Z
end
-- keep the part of polygon `poly` with sg * p[axis] <= lim
local function clipPlane(poly, axis, sg, lim)
	local out = {}
	local n = #poly
	for i = 1, n do
		local p, q = poly[i], poly[i % n + 1]
		local dp, dq = sg * comp(p, axis) - lim, sg * comp(q, axis) - lim
		if dp <= 0 then
			table.insert(out, p)
		end
		if (dp < 0 and dq > 0) or (dp > 0 and dq < 0) then
			table.insert(out, p + (q - p) * (dp / (dp - dq)))
		end
	end
	return out
end
-- the part of triangle a b c (box-local) inside the box of half size h, or nil
local function clipBox(a: Vector3, b: Vector3, c: Vector3, h: Vector3)
	local hx, hy, hz = h.X, h.Y, h.Z
	if (a.X > hx and b.X > hx and c.X > hx) or (a.X < -hx and b.X < -hx and c.X < -hx)
		or (a.Y > hy and b.Y > hy and c.Y > hy) or (a.Y < -hy and b.Y < -hy and c.Y < -hy)
		or (a.Z > hz and b.Z > hz and c.Z > hz) or (a.Z < -hz and b.Z < -hz and c.Z < -hz) then
		return nil
	end
	local poly = { a, b, c }
	for axis = 1, 3 do
		local lim = comp(h, axis)
		poly = clipPlane(poly, axis, 1, lim)
		if #poly == 0 then
			return nil
		end
		poly = clipPlane(poly, axis, -1, lim)
		if #poly == 0 then
			return nil
		end
	end
	return poly
end

-- a box {name, cf, h, inv, lo, hi (world AABB), axis, sign (the face on the seller's side)}
local function makeBox(name: string, cf: CFrame, size: Vector3, feet: Vector3?): any
	local h = size / 2
	local b = { name = name, cf = cf, h = h, inv = cf:Inverse() }
	local ext = Vector3.new(0, 0, 0)
	for _, v in { cf.XVector * h.X, cf.YVector * h.Y, cf.ZVector * h.Z } do
		ext += Vector3.new(math.abs(v.X), math.abs(v.Y), math.abs(v.Z))
	end
	b.lo, b.hi = cf.Position - ext, cf.Position + ext
	if feet then
		local f = b.inv * feet
		-- the seller stands BESIDE the part (behind the counter, in front of the wall): only the box's horizontal axes
		-- can be the entry side (from below, a slab 0.25 thick would cap every depth at 0.25)
		local best, axis = -1, 1
		local dirs = { cf.XVector, cf.YVector, cf.ZVector }
		for a = 1, 3 do
			local r = math.abs(comp(f, a)) / math.max(comp(h, a), 1e-6)
			if math.abs(dirs[a].Y) < 0.7 and r > best then
				best, axis = r, a
			end
		end
		b.axis, b.sign = axis, if comp(f, axis) >= 0 then 1 else -1
	end
	return b
end
local function worldBox(name: string, lo: Vector3, hi: Vector3): any
	return makeBox(name, CFrame.new((lo + hi) / 2), hi - lo, nil)
end
local function overlaps(lo1, hi1, lo2, hi2): boolean
	return lo1.X <= hi2.X and hi1.X >= lo2.X and lo1.Y <= hi2.Y and hi1.Y >= lo2.Y and lo1.Z <= hi2.Z and hi1.Z >= lo2.Z
end

-- every clipped polygon of the piece (world verts W, triangles T) inside box b: fn(polygon in box-local coords)
local function eachInside(W, T, nt, b, fn)
	local inv, h = b.inv, b.h
	local L = table.create(#W)
	for i, p in W do
		L[i] = inv * p
	end
	for k = 0, nt - 1 do
		local poly = clipBox(L[T[3 * k + 1]], L[T[3 * k + 2]], L[T[3 * k + 3]], h)
		if poly then
			fn(poly)
		end
	end
end

------------------------------------------------------------------------------------------------------ the figures
local function hook(): BindableFunction
	return Players.LocalPlayer:WaitForChild("HAC_ClientDebug", 10)
end
local function animOf(id: string): Instance?
	if id == "santa" then
		local f = workspace:FindFirstChild("HAC_Santa")
		local c = f and f:FindFirstChild("SantaCorner")
		local s = c and c:FindFirstChild("Santa")
		return s and s:FindFirstChild("Anim")
	end
	local f = workspace:FindFirstChild("HAC_Vendors")
	local m = f and f:FindFirstChild("Vendor_" .. id)
	return m and m:FindFirstChild("Anim")
end
-- the visible pieces now, as read (cheap: one frame of a live recording): { {name, key, cf, s, o} }
local function readRaw(anim: Instance): { any }
	local out = {}
	for _, p in anim:GetChildren() do
		local sm = p:IsA("BasePart") and p:FindFirstChildOfClass("SpecialMesh")
		if not sm then
			continue
		end
		if p.Transparency >= 0.99 or p.LocalTransparencyModifier >= 0.99 or sm.Scale.Magnitude < 1e-3 then
			continue
		end
		table.insert(out, { name = p.Name, key = keyOf(sm), cf = p.CFrame, s = sm.Scale, o = sm.Offset })
	end
	return out
end
-- posed: { {name, W (world verts), T, nt, lo, hi} }
local function poseRaw(raw: { any }, missing: { [string]: boolean }): { any }
	local out = {}
	for _, r in raw do
		local m = meshFor(r.key)
		if not m then
			missing[r.key] = true
			continue
		end
		local p = r
		local cf, s, o = r.cf, r.s, r.o
		local W = table.create(#m.V)
		local lo, hi = Vector3.new(math.huge, math.huge, math.huge), Vector3.new(-math.huge, -math.huge, -math.huge)
		for i, v in m.V do
			local w = cf * (v * s + o)
			W[i] = w
			lo, hi = lo:Min(w), hi:Max(w)
		end
		table.insert(out, { name = p.name, W = W, T = m.T, nt = m.nt, lo = lo, hi = hi, cf = cf })
	end
	return out
end
local function readPieces(anim: Instance, missing: { [string]: boolean }): { any }
	return poseRaw(readRaw(anim), missing)
end

-- a depth map of a stall mesh object seen from `feet` along the world axis toward it
local function depthMap(name: string, parts: { BasePart }, feet: Vector3, missing): any
	local tris = {}
	local lo, hi = Vector3.new(math.huge, math.huge, math.huge), Vector3.new(-math.huge, -math.huge, -math.huge)
	for _, p in parts do
		local sm = p:FindFirstChildOfClass("SpecialMesh")
		if not sm or p.Transparency >= 0.99 then
			continue
		end
		local m = meshFor(keyOf(sm))
		if not m then
			missing[keyOf(sm)] = true
			continue
		end
		local cf, s, o = p.CFrame, sm.Scale, sm.Offset
		local W = table.create(#m.V)
		for i, v in m.V do
			local w = cf * (v * s + o)
			W[i] = w
			lo, hi = lo:Min(w), hi:Max(w)
		end
		table.insert(tris, { W = W, T = m.T, nt = m.nt })
	end
	if #tris == 0 then
		return nil
	end
	local d = (lo + hi) / 2 - feet
	local axis = if math.abs(d.X) >= math.abs(d.Z) then 1 else 3
	local sg = if comp(d, axis) >= 0 then 1 else -1
	local ua = if axis == 1 then 3 else 1 -- the horizontal raster axis; the other is y
	local C = Q.CELL
	local near, far = {}, {}
	for _, t in tris do
		local W, T = t.W, t.T
		for k = 0, t.nt - 1 do
			local a, b, c = W[T[3 * k + 1]], W[T[3 * k + 2]], W[T[3 * k + 3]]
			local au, av, aw = comp(a, ua), a.Y, sg * comp(a, axis)
			local bu, bv, bw = comp(b, ua), b.Y, sg * comp(b, axis)
			local cu, cv, cw = comp(c, ua), c.Y, sg * comp(c, axis)
			local den = (bv - cv) * (au - cu) + (cu - bu) * (av - cv)
			if math.abs(den) < 1e-9 then
				continue
			end
			for iu = math.ceil(math.min(au, bu, cu) / C - 0.5), math.floor(math.max(au, bu, cu) / C - 0.5) do
				local u = (iu + 0.5) * C
				for iv = math.ceil(math.min(av, bv, cv) / C - 0.5), math.floor(math.max(av, bv, cv) / C - 0.5) do
					local v = (iv + 0.5) * C
					local l1 = ((bv - cv) * (u - cu) + (cu - bu) * (v - cv)) / den
					local l2 = ((cv - av) * (u - cu) + (au - cu) * (v - cv)) / den
					local l3 = 1 - l1 - l2
					if l1 >= 0 and l2 >= 0 and l3 >= 0 then
						local w = l1 * aw + l2 * bw + l3 * cw
						local key = iu * 65536 + iv
						if near[key] == nil or w < near[key] then
							near[key] = w
						end
						if far[key] == nil or w > far[key] then
							far[key] = w
						end
					end
				end
			end
		end
	end
	return { name = name, axis = axis, sg = sg, ua = ua, near = near, far = far, lo = lo, hi = hi }
end
-- (depth inside or nil, gap in front of the near surface or nil) of world point p
local function depthIn(dm, p: Vector3): (number?, number?)
	local C = Q.CELL
	local key = math.floor(comp(p, dm.ua) / C) * 65536 + math.floor(p.Y / C)
	local n = dm.near[key]
	if n == nil then
		return nil, nil
	end
	local w = dm.sg * comp(p, dm.axis)
	if w > n and w < dm.far[key] then
		return w - n, nil
	end
	return nil, if w <= n then n - w else nil
end
Q._depthMap, Q._depthIn = depthMap, depthIn -- for the recipe's own self-test (selfTest below)

------------------------------------------------------------------------------------------------------------ run
local function r3(x: number): string
	return string.format("%.3f", x)
end
local function ranges(list: { { number } }): string
	-- list of {t, value}: the t ranges where value > 0.005, "0.00-0.25, 2.75-4.00"
	local out, s, last = {}, nil, nil
	for _, e in list do
		if e[2] > 0.005 then
			s = s or e[1]
			last = e[1]
		elseif s then
			table.insert(out, string.format("%.2f-%.2f", s, last))
			s = nil
		end
	end
	if s then
		table.insert(out, string.format("%.2f-%.2f", s, last))
	end
	return if #out > 0 then table.concat(out, ", ") else "none"
end

local function waitFrames(n: number)
	for _ = 1, n do
		RunService.Heartbeat:Wait()
	end
end

local function durationsFor(id: string, kind: string?): { [string]: number }
	local spec = (kind and Q.MODULES_BY_KIND[kind]) or Q.MODULES[id]
	local client = RS:WaitForChild("HAC"):WaitForChild("Client")
	local mod = spec and client:FindFirstChild(spec[1])
	local data = mod and require(mod)
	data = data and data[spec[2]]
	local out = {}
	for name, c in (data and data.clips) or {} do
		out[name] = c.duration or 0
	end
	return out
end

-- the stall of one seller: boxes (Egg Shop) or depth maps (garden, santa)
local function stallFor(id: string, feet: Vector3, rest: { any }, st): any
	local s = { boxes = {}, maps = {}, egg = Q.EGG_SHOP[id] == true }
	if s.egg then
		local shop = workspace.HAC_World:FindFirstChild("Shop")
		for _, pat in Q.SHOP_PARTS do
			local n = string.format(pat, id)
			local p = shop and shop:FindFirstChild(n)
			if p and p:IsA("BasePart") then
				local b = makeBox(n, p.CFrame, p.Size, feet)
				table.insert(s.boxes, b)
				s[n] = p
			end
		end
		local ct, back = s.CounterTop, s.StoreBack
		assert(ct and back and s.Counter, "Shop.Counter / CounterTop / StoreBack missing")
		s.slabBack = ct.Position.X - ct.Size.X / 2
		s.slabTop = ct.Position.Y + ct.Size.Y / 2
		s.counterBack = s.Counter.Position.X - s.Counter.Size.X / 2
		s.wallFace = back.Position.X + back.Size.X / 2
		s.F = back.Position.X - back.Size.X / 2
		local z0, z1 = ct.Position.Z - ct.Size.Z / 2, ct.Position.Z + ct.Size.Z / 2
		-- lead's ruling (phase 2): the band ends 0.02 above the slab top (it was + 0.05 in phase 1)
		s.r1 = worldBox("R1", Vector3.new(s.F - 2, s.slabTop - 0.95, z0), Vector3.new(s.slabBack + 6, s.slabTop + 0.02, z1))
		s.r2 = worldBox("R2", Vector3.new(s.slabBack, -1, z0), Vector3.new(s.slabBack + 6, s.slabTop + 0.02, z1))
		s.limits = { r1 = s.slabBack - 0.05, r2 = s.slabTop + 0.02, r3 = s.wallFace + 0.02, r4 = s.slabTop + 0.15 }
	else
		-- the figure's rest box
		local lo, hi = Vector3.new(math.huge, math.huge, math.huge), Vector3.new(-math.huge, -math.huge, -math.huge)
		for _, pc in rest do
			lo, hi = lo:Min(pc.lo), hi:Max(pc.hi)
		end
		local objects = {}
		if id == "garden" then
			local g = workspace.HAC_World.Street:FindFirstChild("Garden")
			for _, m in (g and g:GetChildren()) or {} do
				if m:IsA("Model") then
					objects[m.Name] = m
				end
			end
		elseif id == "santa" then
			local c = workspace:FindFirstChild("HAC_Santa") and workspace.HAC_Santa:FindFirstChild("SantaCorner")
			for _, m in (c and c:GetChildren()) or {} do
				if m:IsA("Model") and m.Name ~= "Santa" then
					objects[m.Name] = m
				end
			end
		end
		local pad = Vector3.new(Q.NEAR, Q.NEAR, Q.NEAR)
		for name, m in objects do
			local cf, size = m:GetBoundingBox()
			local b = makeBox(name, cf, size, nil)
			if overlaps(b.lo, b.hi, lo - pad, hi + pad) then
				local parts = {}
				for _, d in m:GetDescendants() do
					if d:IsA("BasePart") then
						table.insert(parts, d)
					end
				end
				local dm = depthMap(name, parts, feet, st.missing)
				if dm then
					table.insert(s.maps, dm)
				end
			end
		end
		table.sort(s.maps, function(a, b)
			return a.name < b.name
		end)
		-- M15 PB SK2 (RC6 S4, VN3's R5): plain parts near her (the street tree Tree6: Ball canopy and top, Cylinder trunk,
		-- in HAC_World.Street.Props) measured as their real shapes: vertex depth inside, or the gap outside
		s.prims = {}
		if id == "garden" then
			local props = workspace.HAC_World.Street:FindFirstChild("Props")
			for _, p in (props and props:GetChildren()) or {} do
				if p:IsA("Part") and not p:FindFirstChildOfClass("SpecialMesh") and p.Transparency < 0.99 then
					local b = makeBox(p.Name, p.CFrame, p.Size, nil)
					if overlaps(b.lo, b.hi, lo - pad, hi + pad) then
						table.insert(s.prims, { name = p.Name, shape = p.Shape, inv = p.CFrame:Inverse(), h = p.Size / 2 })
					end
				end
			end
			table.sort(s.prims, function(a, b)
				return a.name < b.name
			end)
		end
	end
	return s
end

-- M15 PB SK2: (depth inside or nil, gap outside or nil) of world point w against a plain part's real shape
local function primDepth(pr, w: Vector3): (number?, number?)
	local q = pr.inv * w
	local h = pr.h
	if pr.shape == Enum.PartType.Ball then
		local d = math.min(h.X, h.Y, h.Z) - q.Magnitude
		return if d > 0 then d else nil, if d <= 0 then -d else nil
	elseif pr.shape == Enum.PartType.Cylinder then -- axis = the part's X
		local r = math.min(h.Y, h.Z)
		local rad = math.sqrt(q.Y * q.Y + q.Z * q.Z)
		local da, dr = h.X - math.abs(q.X), r - rad
		if da > 0 and dr > 0 then
			return math.min(da, dr), nil
		end
		return nil, math.sqrt(math.max(0, -da) ^ 2 + math.max(0, -dr) ^ 2)
	end
	local dx, dy, dz = h.X - math.abs(q.X), h.Y - math.abs(q.Y), h.Z - math.abs(q.Z)
	if dx > 0 and dy > 0 and dz > 0 then
		return math.min(dx, dy, dz), nil
	end
	return nil, math.sqrt(math.max(0, -dx) ^ 2 + math.max(0, -dy) ^ 2 + math.max(0, -dz) ^ 2)
end
-- the stall entries one seller is measured against (boxes, or depth maps + plain parts)
local function stallList(s): { any }
	if s.egg then
		return s.boxes
	end
	local out = table.clone(s.maps)
	for _, pr in s.prims or {} do
		table.insert(out, pr)
	end
	return out
end

-- self-intersection of one sample (Q.SELF): acc.self[pair] = {worst, t}
local function selfMeasure(cfg, pieces, t: number, acc)
	acc.self = acc.self or {}
	local by = {}
	for _, pc in pieces do
		by[pc.name] = pc
	end
	for body, box in cfg.boxes do
		local bp = by[body]
		if not bp then
			continue
		end
		local lo, hi = box[1], box[2]
		for _, hname in cfg.hands do
			local hp = by[hname]
			if not hp then
				continue
			end
			local worst = 0
			for _, w in hp.W do
				local p = bp.cf:PointToObjectSpace(w)
				if p.X > lo.X and p.X < hi.X and p.Y > lo.Y and p.Y < hi.Y and p.Z > lo.Z and p.Z < hi.Z then
					local d = math.min(p.X - lo.X, hi.X - p.X, p.Y - lo.Y, hi.Y - p.Y, p.Z - lo.Z, hi.Z - p.Z)
					if d > worst then
						worst = d
					end
				end
			end
			local key = hname .. "-" .. body
			local e = acc.self[key]
			if not e then
				e = { worst = 0, series = {} }
				acc.self[key] = e
			end
			if worst > e.worst then
				e.worst, e.t = worst, t
			end
			table.insert(e.series, { t, worst })
		end
	end
end

-- the egg's flight (lead, after RC4): the carried piece's centre and the right hand's centre per frame
local function centre(pc): Vector3
	local s = Vector3.zero
	for _, w in pc.W do
		s += w
	end
	return s / math.max(1, #pc.W)
end

-- one sample: fills acc (per clip accumulators)
local function measure(s, pieces, t: number, acc, restW)
	if s.selfCfg then
		selfMeasure(s.selfCfg, pieces, t, acc)
	end
	local sample = {}
	if s.egg then
		for _, b in s.boxes do
			local worst, who = 0, nil
			for _, pc in pieces do
				if not overlaps(pc.lo, pc.hi, b.lo, b.hi) then
					continue
				end
				eachInside(pc.W, pc.T, pc.nt, b, function(poly)
					for _, p in poly do
						local dpt = comp(b.h, b.axis) - b.sign * comp(p, b.axis)
						if dpt > worst then
							worst, who = dpt, pc.name
						end
					end
				end)
			end
			sample[b.name] = worst
			local a = acc.box[b.name]
			if worst > a.worst then
				a.worst, a.t, a.piece = worst, t, who
			end
			table.insert(a.series, { t, worst })
		end
		-- R1: the frontmost x in the counter band
		local r1max, r1who = -math.huge, nil
		local r2min, r2who = math.huge, nil
		for _, pc in pieces do
			if overlaps(pc.lo, pc.hi, s.r1.lo, s.r1.hi) then
				eachInside(pc.W, pc.T, pc.nt, s.r1, function(poly)
					for _, p in poly do
						local x = s.r1.cf.Position.X + p.X
						if x > r1max then
							r1max, r1who = x, pc.name
						end
					end
				end)
			end
			if overlaps(pc.lo, pc.hi, s.r2.lo, s.r2.hi) then
				eachInside(pc.W, pc.T, pc.nt, s.r2, function(poly)
					for _, p in poly do
						local y = s.r2.cf.Position.Y + p.Y
						if y < r2min then
							r2min, r2who = y, pc.name
						end
					end
				end)
			end
			-- R3: the rearmost vertex (a triangle's extreme is at a vertex)
			for _, w in pc.W do
				local v = s.limits.r3 - w.X
				if v > acc.r3.worst then
					acc.r3.worst, acc.r3.t, acc.r3.piece = v, t, pc.name
				end
			end
			-- R4: moving vertices
			-- (restW nil = a live recording: not measured)
			local W0 = restW and restW[pc.name] -- nil: a piece hidden in the clip's first frame (a prop that appears) moves as a whole
			for i, w in (if restW then pc.W else {}) do
				if w.Y < acc.r4.y and (W0 == nil or (w - W0[i]).Magnitude > Q.MOVE) then
					acc.r4.y, acc.r4.t, acc.r4.piece = w.Y, t, pc.name
				end
			end
			-- BI1's slices
			for _, lv in Q.SLICE do
				local y, back = lv[1], if lv[2] == "Counter" then s.counterBack else s.slabBack
				if pc.lo.Y > y or pc.hi.Y < y then
					continue
				end
				local mx = nil
				local W, T = pc.W, pc.T
				for k = 0, pc.nt - 1 do
					local a, b, c = W[T[3 * k + 1]], W[T[3 * k + 2]], W[T[3 * k + 3]]
					for _, e in { { a, b }, { b, c }, { c, a } } do
						local p, q = e[1], e[2]
						if (p.Y - y) * (q.Y - y) < 0 then
							local x = p.X + (y - p.Y) / (q.Y - p.Y) * (q.X - p.X)
							if mx == nil or x > mx then
								mx = x
							end
						end
					end
				end
				if mx then
					local key = pc.name .. "@" .. lv[1]
					local pen = mx - back
					local e = acc.slice[key]
					if not e or pen > e.pen then
						acc.slice[key] = { pen = pen, t = t, x = mx }
					end
				end
			end
		end
		local v1 = r1max - s.limits.r1
		if v1 > acc.r1.worst then
			acc.r1.worst, acc.r1.t, acc.r1.piece, acc.r1.x = v1, t, r1who, r1max
		end
		if r2min < acc.r2.y then
			acc.r2.y, acc.r2.t, acc.r2.piece = r2min, t, r2who
		end
	else
		for _, dm in s.maps do
			local worst, who = 0, nil
			local a = acc.box[dm.name]
			for _, pc in pieces do
				for _, w in pc.W do
					local dpt, gap = depthIn(dm, w)
					if dpt and dpt > worst then
						worst, who = dpt, pc.name
					elseif gap and gap < a.gap then
						a.gap, a.gapPiece, a.gapT = gap, pc.name, t
					end
				end
			end
			if worst > a.worst then
				a.worst, a.t, a.piece = worst, t, who
			end
			table.insert(a.series, { t, worst })
		end
		for _, pr in s.prims or {} do
			local worst, who = 0, nil
			local a = acc.box[pr.name]
			for _, pc in pieces do
				for _, w in pc.W do
					local dpt, gap = primDepth(pr, w)
					if dpt and dpt > worst then
						worst, who = dpt, pc.name
					elseif gap and gap < a.gap then
						a.gap, a.gapPiece, a.gapT = gap, pc.name, t
					end
				end
			end
			if worst > a.worst then
				a.worst, a.t, a.piece = worst, t, who
			end
			table.insert(a.series, { t, worst })
		end
	end
end

local function newAcc(s)
	local acc = { box = {}, slice = {}, r1 = { worst = -math.huge }, r2 = { y = math.huge }, r3 = { worst = -math.huge }, r4 = { y = math.huge } }
	for _, b in s.boxes do
		acc.box[b.name] = { worst = 0, series = {} }
	end
	for _, dm in s.maps do
		acc.box[dm.name] = { worst = 0, series = {}, gap = math.huge }
	end
	for _, pr in s.prims or {} do
		acc.box[pr.name] = { worst = 0, series = {}, gap = math.huge }
	end
	return acc
end

local function printClip(st, s, head: string, acc)
	local parts = {}
	for _, b in stallList(s) do
		local a = acc.box[b.name]
		local gap = if a.gap and a.gap < math.huge then string.format(" gap %s (%s @%.2f)", r3(a.gap), a.gapPiece, a.gapT) else ""
		table.insert(parts, string.format("%s %s%s [t %s]%s", b.name, r3(a.worst), if a.piece then string.format(" (%s @%.2f)", a.piece, a.t) else "", ranges(a.series), gap))
	end
	table.insert(st.lines, "   " .. head .. ": " .. table.concat(parts, " | "))
	if s.egg then
		local L = s.limits
		local r1 = acc.r1.worst
		local r2ok = acc.r2.y == math.huge or acc.r2.y >= L.r2
		local r3v = acc.r3.worst
		local r4ok = acc.r4.y == math.huge or acc.r4.y >= L.r4
		table.insert(st.lines, string.format("           R1 %s %s (front x F + %s, %s @%.2f) | R2 %s %s | R3 %s %s (%s @%.2f) | R4moved (info) %s %s",
			if r1 <= 0 then "PASS" else "FAIL", r3(r1), acc.r1.x and r3(acc.r1.x - s.F) or "-", acc.r1.piece or "-", acc.r1.t or 0,
			if r2ok then "PASS" else "FAIL", if acc.r2.y == math.huge then "nothing forward" else string.format("lowest y %s (%s @%.2f)", r3(acc.r2.y), acc.r2.piece, acc.r2.t),
			if r3v <= 0 then "PASS" else "FAIL", r3(r3v), acc.r3.piece or "-", acc.r3.t or 0,
			if r4ok then "pass" else "fail", if acc.r4.y == math.huge then "nothing moves / not measured" else string.format("lowest moving y %s (%s @%.2f)", r3(acc.r4.y), acc.r4.piece, acc.r4.t)))
		local sl = {}
		local keys = {}
		for k in acc.slice do
			table.insert(keys, k)
		end
		table.sort(keys)
		for _, k in keys do
			local e = acc.slice[k]
			if e.pen > 0 then
				table.insert(sl, string.format("%s %+.2f@%.2f", k, e.pen, e.t))
			end
		end
		table.insert(st.lines, "           BI1 slices (>0 = past the back face): " .. (if #sl > 0 then table.concat(sl, ", ") else "none"))
	end
	if acc.self then
		local keys = {}
		for k in acc.self do
			table.insert(keys, k)
		end
		table.sort(keys)
		local parts = {}
		for _, k in keys do
			local e = acc.self[k]
			table.insert(parts, string.format("%s %s%s", k, r3(e.worst), if e.t then string.format(" @%.2f [t %s]", e.t, ranges(e.series)) else ""))
		end
		table.insert(st.lines, "           SELF (hand / egg inside the head or torso core box, studs): " .. table.concat(parts, " | "))
	end
end

local function runOne(id: string, opts, st)
	local h = hook()
	local info = h:Invoke("chars", "info")
	local ch = info and info.chars and info.chars[id]
	if not ch then
		table.insert(st.lines, id .. ": not registered with CharacterMotion (skipped)")
		return
	end
	local anim = animOf(id)
	assert(anim, id .. ": its Anim folder was not found")
	local durs = durationsFor(id, ch.kind)
	local clips = opts.clips or ch.clips
	local step = opts.step or Q.STEP
	-- the rest pose (idle at 0) for the figure's feet and rest box
	h:Invoke("chars", "hold", id, "idle", 0)
	task.wait(0.5)
	waitFrames(2)
	local rest = readPieces(anim, st.missing)
	local body = anim:FindFirstChild("Body")
	local feet = body and body.Position or rest[1].W[1]
	local s = stallFor(id, feet, rest, st)
	s.selfCfg = Q.SELF[ch.kind]
	table.insert(st.lines, string.format("== %s (%s): feet %.2f, %.2f, %.2f", id, ch.kind, feet.X, feet.Y, feet.Z))
	if s.egg then
		table.insert(st.lines, string.format("   stall (live parts): wall face %.3f (F %.3f), counter back %.3f, slab back %.3f, slab top %.3f; feet - F = %.3f, slab back - feet = %.3f",
			s.wallFace, s.F, s.counterBack, s.slabBack, s.slabTop, feet.X - s.F, s.slabBack - feet.X))
		table.insert(st.lines, string.format("   rule limits: R1 x <= %.3f (F + %.3f) in y %.2f..%.2f; R2 y >= %.3f forward of x %.3f; R3 x >= %.3f (F + %.3f); R4 y >= %.3f",
			s.limits.r1, s.limits.r1 - s.F, s.slabTop - 0.95, s.slabTop + 0.02, s.limits.r2, s.slabBack, s.limits.r3, s.limits.r3 - s.F, s.limits.r4))
	else
		local names = {}
		for _, dm in s.maps do
			table.insert(names, string.format("%s (axis %s%s)", dm.name, if dm.sg > 0 then "+" else "-", if dm.axis == 1 then "X" else "Z"))
		end
		for _, pr in s.prims or {} do
			table.insert(names, string.format("%s (%s, real shape)", pr.name, pr.shape.Name))
		end
		table.insert(st.lines, "   stall parts (depth maps of their meshes): " .. (if #names > 0 then table.concat(names, ", ") else "none near"))
	end
	for _, clip in clips do
		local dur = durs[clip]
		if dur == nil then
			table.insert(st.lines, string.format("   %s: no duration in %s (skipped)", clip, Q.MODULES[id] and Q.MODULES[id][1] or "?"))
			continue
		end
		local acc = newAcc(s)
		local n = math.floor(dur / step + 1e-6)
		local restW = {}
		h:Invoke("chars", "hold", id, clip, 0)
		task.wait(0.5) -- the 0.15 s blend into a newly held clip runs on the real clock
		for i = 0, n do
			local t = math.min(i * step, dur)
			h:Invoke("chars", "hold", id, clip, t)
			waitFrames(2)
			local pieces = readPieces(anim, st.missing)
			if i == 0 then
				for _, pc in pieces do
					restW[pc.name] = table.clone(pc.W)
				end
			end
			measure(s, pieces, t, acc, restW)
			st.done += 1
		end
		printClip(st, s, string.format("%-7s %.2f s, %d samples", clip, dur, n + 1), acc)
		-- R4 (lead's ruling): the peak pose of each key gesture of this figure kind
		local peaks = Q.GESTURES[ch.kind] and Q.GESTURES[ch.kind][clip]
		if not s.egg and peaks then
			-- M15 PB SK2: no counter: the lowest vertex of the gesturing pieces above the FEET (the gardener's rule 4 is
			-- >= 3.0, her waist; Santa's own rule reads hand centres, so for him this line is information)
			local out = {}
			for _, g in peaks do
				h:Invoke("chars", "hold", id, clip, g[1])
				waitFrames(2)
				local low, who = math.huge, nil
				for _, pc in readPieces(anim, st.missing) do
					if table.find(g[2], pc.name) then
						for _, w in pc.W do
							if w.Y < low then
								low, who = w.Y, pc.name
							end
						end
					end
				end
				local rel = low - feet.Y
				table.insert(out, string.format("%s %s @%.2f lowest y above the feet %s (%s)", if id == "santa" then "info" elseif rel >= 3.0 then "PASS" else "FAIL",
					g[3], g[1], r3(rel), who or "-"))
			end
			table.insert(st.lines, "           R4peak (" .. (if id == "santa" then "information" else ">= feet + 3.00") .. "): " .. table.concat(out, " | "))
		end
		if s.egg and peaks then
			local out = {}
			for _, g in peaks do
				h:Invoke("chars", "hold", id, clip, g[1])
				waitFrames(2)
				local low, who = math.huge, nil
				for _, pc in readPieces(anim, st.missing) do
					if table.find(g[2], pc.name) then
						for _, w in pc.W do
							if w.Y < low then
								low, who = w.Y, pc.name
							end
						end
					end
				end
				table.insert(out, string.format("%s %s @%.2f lowest y %s (%s, fig %s)", if low >= s.limits.r4 then "PASS" else "FAIL",
					g[3], g[1], r3(low), who or "-", r3(low - feet.Y)))
			end
			table.insert(st.lines, "           R4peak (lead's ruling, >= " .. r3(s.limits.r4) .. "): " .. table.concat(out, " | "))
		end
	end
	h:Invoke("chars", "hold", id, nil)
end

local function run(opts, st)
	local char = Players.LocalPlayer.Character
	local hrp = char and char:FindFirstChild("HumanoidRootPart")
	local parked = false
	if opts.park ~= false and hrp then
		hrp.Anchored = true
		hrp.CFrame = CFrame.new(Q.PARK)
		parked = true
		task.wait(1)
	end
	local ok, err = pcall(function()
		for _, id in opts.ids or Q.IDS do
			runOne(id, opts, st)
		end
	end)
	for _, id in opts.ids or Q.IDS do
		pcall(function()
			hook():Invoke("chars", "hold", id, nil)
		end)
	end
	if parked and hrp then
		hrp.Anchored = false
	end
	local miss = {}
	for k in st.missing do
		table.insert(miss, k)
	end
	if #miss > 0 then
		table.insert(st.lines, "MESHES NOT IN THE TABLE (not measured): " .. table.concat(miss, ", "))
	end
	if not ok then
		error(err)
	end
end

-- the head turn (phase 2): every clip played LIVE with the avatar parked inside the head-turn range, 45 degrees to one
-- side (the game clamps the target to Plan.HEAD.MAX_DEG), then the other side; every frame's real pose and applied yaw
-- recorded, then measured as above. Q.LIVE_DIST: inside HEAD.RANGE 14, outside the greet radius 12.
Q.LIVE_DIST = 13
local function runLive(opts, st)
	local id = opts.id or "standard"
	local h = hook()
	local info = h:Invoke("chars", "info")
	local ch = info.chars[id]
	assert(ch, id .. " is not registered")
	local anim = animOf(id)
	local durs = durationsFor(id, ch.kind)
	local hrp = Players.LocalPlayer.Character.HumanoidRootPart
	hrp.Anchored = true
	hrp.CFrame = CFrame.new(Q.PARK)
	h:Invoke("chars", "hold", id, "idle", 0)
	task.wait(0.6)
	waitFrames(2)
	local rest = readPieces(anim, st.missing)
	local body = anim:FindFirstChild("Body")
	local feet = body.Position
	local s = stallFor(id, feet, rest, st)
	s.selfCfg = Q.SELF[ch.kind]
	local facing = body.CFrame.LookVector * Vector3.new(1, 0, 1) -- her front (-Z of her frame) in the world
	facing = if facing.Magnitude > 0.1 then facing.Unit else Vector3.new(1, 0, 0)
	local right = Vector3.new(-facing.Z, 0, facing.X)
	table.insert(st.lines, string.format("== LIVE head turn: %s (%s), avatar %.0f studs away at 45 deg each side; every frame recorded", id, ch.kind, Q.LIVE_DIST))
	local clips = opts.clips or { "idle", "greet", "thanks", "shrug", "action" }
	for _, side in opts.sides or { 1, -1 } do
		local at = feet + (facing + right * side).Unit * Q.LIVE_DIST
		hrp.CFrame = CFrame.lookAt(Vector3.new(at.X, feet.Y + 3.2, at.Z), Vector3.new(feet.X, feet.Y + 3.2, feet.Z))
		h:Invoke("chars", "hold", id, nil)
		task.wait(1.5) -- the eased head turn reaches its target
		for _, clip in clips do
			local dur = durs[clip]
			if not dur then
				continue
			end
			local frames = {}
			local yawMax, yawMin = -math.huge, math.huge
			local conn = RunService.Stepped:Connect(function()
				local inf = h:Invoke("chars", "info").chars[id]
				table.insert(frames, { clip = inf.clip, t = inf.t, yaw = inf.appliedYaw, raw = readRaw(anim) })
			end)
			local how = ""
			if clip == "idle" then
				task.wait(dur + 0.3)
			elseif clip == "action" then
				h:Invoke("chars", "play", id, clip)
				task.wait(dur + 0.5)
			else
				-- M15 PB SK2: greet / thanks / shrug through the game's own trigger path (`chars trigger`: the carry gate
				-- runs), not `chars play` (a debug force that cuts whatever runs, even inside a hand window: a cut the game
				-- never makes; SK1's one live finding, "greet started while the action was playing", was that)
				local c0 = h:Invoke("chars", "info").chars[id]
				local r = h:Invoke("chars", "trigger", id, clip, "coins")
				how = string.format(", triggered over %s %.2f -> %s", tostring(c0.clip), c0.t or 0, tostring(r and r.why))
				task.wait(dur + 0.5 + (if r and r.why == "deferred" then 1.3 else 0))
			end
			conn:Disconnect()
			local acc = newAcc(s)
			local n = 0
			for k, fr in frames do
				if fr.clip ~= clip and not (clip ~= "idle" and fr.clip == "idle") then
					continue -- an action slot or another clip interrupting the idle recording
				end
				yawMax, yawMin = math.max(yawMax, fr.yaw), math.min(yawMin, fr.yaw)
				measure(s, poseRaw(fr.raw, st.missing), if fr.clip == clip then fr.t else -fr.t, acc, nil)
				n += 1
				st.done += 1
				if k % 4 == 0 then
					task.wait()
				end
			end
			printClip(st, s, string.format("side %+d %-7s live, %d frames, applied head yaw %.1f..%.1f deg (t < 0 = the idle after it)%s", side, clip, n, yawMin, yawMax, how), acc)
		end
	end
	hrp.CFrame = CFrame.new(Q.PARK)
	task.wait(0.3)
	hrp.Anchored = false
end

function Q.startLive(opts: any?): string
	assert(RunService:IsClient(), "startLive runs on the CLIENT during Play")
	opts = opts or {}
	local st = { running = true, done = 0, lines = {}, missing = {}, t0 = os.clock(), opts = opts }
	table.insert(st.lines, string.format("QA_VendorClearance LIVE (PLAY: real frames, the game's own head turn), %s", os.date("!%Y-%m-%d %H:%M:%S UTC")))
	_G.HAC_VendorClearance = st
	task.spawn(function()
		local ok, err = pcall(runLive, opts, st)
		if not ok then
			st.err = tostring(err)
			table.insert(st.lines, "ERROR: " .. st.err)
		end
		st.secs = os.clock() - st.t0
		table.insert(st.lines, string.format("done in %.1f s, %d frames", st.secs, st.done))
		st.running = false
	end)
	return "started"
end

-- the game's REAL blends (lead, after RC4): the idle and the action interrupted at several times by each one-shot,
-- through the game's own trigger path (`chars trigger`, which runs the carry gate of R15-23; the action itself is
-- started with `chars play`), every frame of the following Q.BLEND_REC seconds recorded and measured as above, plus
-- the carried egg's flight: its largest move in any 0.15 s and its largest distance from the right hand's centre.
Q.BLEND_REC = 3.6 -- seconds after the trigger: a deferred start (<= 1.2) or a queued shrug (<= 1.5), the one-shot
-- (<= 1.5), its return, a margin (fix round 1: 3.3 -> 3.6 for the queue)
Q.BLEND_ONESHOT_T = { 0.2, 0.5, 0.9, 1.2 } -- fix round 1: a one-shot base (greet / thanks / shrug) cut at these times
Q.EGG_TOL = 0.15 -- studs: an egg farther than this from all of its legal places is flying
Q.EGG_BASKET = 0.35 -- studs: its basket place may move this much (the idle's tip-back gag)
-- (round 2: more cases at the carry windows' edges: action hand 0.55-1.65, pan 1.65-3.30, hand 3.30-4.10; idle carry
-- 2.75-3.95 inside the busy window 2.35-4.35)
Q.BLEND_ACTION_T = { 0.2, 0.6, 1.0, 1.4, 1.6, 1.7, 2.2, 2.6, 3.0, 3.25, 3.4, 3.8, 4.2 }
Q.BLEND_IDLE_T = { 0.5, 2.5, 2.8, 3.1, 3.4, 3.7, 3.9, 4.2, 5.0, 6.2 }
local function runBlends(opts, st)
	local id = opts.id or "standard"
	local h = hook()
	local ch = h:Invoke("chars", "info").chars[id]
	assert(ch, id .. " is not registered")
	local anim = animOf(id)
	local hrp = Players.LocalPlayer.Character.HumanoidRootPart
	hrp.Anchored = true
	hrp.CFrame = CFrame.new(Q.PARK)
	h:Invoke("chars", "hold", id, "idle", 0)
	task.wait(0.6)
	waitFrames(2)
	local rest = readPieces(anim, st.missing)
	local feet = anim:FindFirstChild("Body").Position
	local s = stallFor(id, feet, rest, st)
	s.selfCfg = Q.SELF[ch.kind]
	-- the egg's three legal places (round 2: "no flying egg"): its basket place (rest), in the hand (egg centre to the
	-- right forearm's centre while held, idle 3.35), on the pan (egg centre to the pan's centre, action 2.0); a frame
	-- whose egg is near none of them (+ Q.EGG_TOL) is a FLYING frame
	local function centreOf(pieces, name)
		for _, pc in pieces do
			if pc.name == name then
				return centre(pc)
			end
		end
		return nil
	end
	-- (M15 PB SK2: the flying-egg read is the Standard's basket / hand / pan only; Premium's egg stays under his dome)
	local eggRest = if ch.kind == "v3:standard" then centreOf(rest, "Egg") else nil
	local dHand, dPan = nil, nil
	if eggRest then
		h:Invoke("chars", "hold", id, "idle", 3.35)
		task.wait(0.5)
		waitFrames(2)
		local p = readPieces(anim, st.missing)
		dHand = (centreOf(p, "Egg") - centreOf(p, "ForeR")).Magnitude
		h:Invoke("chars", "hold", id, "action", 2.0)
		task.wait(0.5)
		waitFrames(2)
		p = readPieces(anim, st.missing)
		dPan = (centreOf(p, "Egg") - centreOf(p, "Pan")).Magnitude
	end
	h:Invoke("chars", "hold", id, nil)
	task.wait(0.5)
	table.insert(st.lines, string.format("== REAL BLENDS: %s (%s), each case: base clip at t, then `chars trigger` <shot>; %.1f s recorded; egg anchors: hand %.3f, pan %.3f, basket place, tolerance %.2f",
		id, ch.kind, Q.BLEND_REC, dHand or -1, dPan or -1, Q.EGG_TOL))
	local function clipNow()
		local c = h:Invoke("chars", "info").chars[id]
		return c.clip, c.t
	end
	local function record(secs)
		local frames = {}
		local t0 = os.clock()
		local conn = RunService.Stepped:Connect(function()
			local c, t = clipNow()
			table.insert(frames, { at = os.clock() - t0, clip = c, t = t, raw = readRaw(anim) })
		end)
		task.wait(secs)
		conn:Disconnect()
		return frames
	end
	local function measureCase(frames, acc, label)
		local eggs = {}
		local flight, apart = 0, 0
		for k, fr in frames do
			local pieces = poseRaw(fr.raw, st.missing)
			measure(s, pieces, fr.at, acc, nil)
			local egg, hand, pan
			for _, pc in pieces do
				if pc.name == "Egg" then
					egg = centre(pc)
				elseif pc.name == "ForeR" then
					hand = centre(pc)
				elseif pc.name == "Pan" then
					pan = centre(pc)
				end
			end
			if egg and eggRest and dHand and dPan and hand and pan then
				local off = math.min((egg - eggRest).Magnitude - Q.EGG_BASKET, (egg - hand).Magnitude - dHand, (egg - pan).Magnitude - dPan)
				if off > Q.EGG_TOL then
					acc.flyFrames = (acc.flyFrames or 0) + 1
					if off > (acc.flyWorst or 0) then
						acc.flyWorst, acc.flyCase = off, label .. string.format(" +%.2f s", fr.at)
					end
				end
			end
			if egg then
				table.insert(eggs, { fr.at, egg })
				for j = #eggs - 1, 1, -1 do
					if fr.at - eggs[j][1] > 0.15 then
						break
					end
					flight = math.max(flight, (egg - eggs[j][2]).Magnitude)
				end
				if hand then
					apart = math.max(apart, (egg - hand).Magnitude)
				end
			end
			st.done += 1
			if k % 4 == 0 then
				task.wait()
			end
		end
		acc.flight = math.max(acc.flight or 0, flight)
		if flight > (acc.flightWorst or -1) then
			acc.flightWorst, acc.flightCase = flight, label
		end
		acc.apart = math.max(acc.apart or 0, apart)
	end
	local shots = opts.shots or { "greet", "thanks", "shrug" }
	for _, base in opts.bases or { "action", "idle" } do
		for _, shot in shots do
			local acc = newAcc(s)
			local whys = {}
			local own = Q.BLEND_T[ch.kind] -- M15 PB SK2: the new sellers' own window edges
			local oneShot = base == "greet" or base == "thanks" or base == "shrug" -- fix round 1: one-shot cut by one-shot
			local times = if oneShot then (opts.oneShotT or Q.BLEND_ONESHOT_T)
				else ((if base == "action" then opts.actionT else opts.idleT)
					or (own and own[base]) or (if base == "action" then Q.BLEND_ACTION_T else Q.BLEND_IDLE_T))
			for _, p in times do
				if base == "action" or oneShot then
					-- (a one-shot base is forced with `chars play`, as the action: then the shot goes through the real
					-- trigger path and CharacterPlan.decide: take-over, queue or drop)
					h:Invoke("chars", "play", id, base)
					task.wait(p)
				else
					-- wait for the idle (server clock) to reach p, up to one loop
					local tEnd = os.clock() + 8
					repeat
						RunService.Stepped:Wait()
						local c, t = clipNow()
					until (c == "idle" and t >= p and t < p + 0.1) or os.clock() > tEnd
				end
				local c0, t0 = clipNow()
				local r = h:Invoke("chars", "trigger", id, shot, "coins")
				table.insert(whys, string.format("%s@%.2f:%s", c0, t0, tostring(r and r.why)))
				local frames = record(Q.BLEND_REC)
				measureCase(frames, acc, string.format("%s %.2f", c0, t0))
				-- back to the idle before the next case
				local tEnd = os.clock() + 6
				repeat
					task.wait(0.1)
				until clipNow() == "idle" or os.clock() > tEnd
				task.wait(0.3)
			end
			printClip(st, s, string.format("%s cut by %s (%d cases)", base, shot, #whys), acc)
			table.insert(st.lines, string.format("           EGG: FLYING frames %d (worst %s off every legal place, %s); largest move in 0.15 s %s (%s, a snap counts here too); largest egg - hand %s | cases: %s",
				acc.flyFrames or 0, r3(acc.flyWorst or 0), acc.flyCase or "-", r3(acc.flight or 0), acc.flightCase or "-", r3(acc.apart or 0), table.concat(whys, " ")))
		end
	end
	hrp.Anchored = false
end

function Q.startBlends(opts: any?): string
	assert(RunService:IsClient(), "startBlends runs on the CLIENT during Play")
	opts = opts or {}
	local st = { running = true, done = 0, lines = {}, missing = {}, t0 = os.clock(), opts = opts }
	table.insert(st.lines, string.format("QA_VendorClearance REAL BLENDS (PLAY: the game's own trigger path and blends), %s", os.date("!%Y-%m-%d %H:%M:%S UTC")))
	_G.HAC_VendorClearance = st
	task.spawn(function()
		local ok, err = pcall(runBlends, opts, st)
		if not ok then
			st.err = tostring(err)
			table.insert(st.lines, "ERROR: " .. st.err)
		end
		st.secs = os.clock() - st.t0
		table.insert(st.lines, string.format("done in %.1f s, %d frames", st.secs, st.done))
		st.running = false
	end)
	return "started"
end

function Q.start(opts: any?): string
	assert(RunService:IsClient(), "start runs on the CLIENT (execute_luau Client) during Play")
	opts = opts or {}
	local old = _G.HAC_VendorClearance
	if old and old.running then
		return "already running"
	end
	local st = { running = true, done = 0, lines = {}, missing = {}, t0 = os.clock(), opts = opts }
	table.insert(st.lines, string.format("QA_VendorClearance (PLAY + HOOK poses, real mesh v2 vertices), step %.2f s, %s", opts.step or Q.STEP, os.date("!%Y-%m-%d %H:%M:%S UTC")))
	_G.HAC_VendorClearance = st
	task.spawn(function()
		local ok, err = pcall(run, opts, st)
		if not ok then
			st.err = tostring(err)
			table.insert(st.lines, "ERROR: " .. st.err)
		end
		st.secs = os.clock() - st.t0
		table.insert(st.lines, string.format("done in %.1f s, %d samples", st.secs, st.done))
		st.running = false
	end)
	return "started"
end

-- Client or Edit: the geometry on known cases (a triangle 0.3 into the slab; the garden booth's front found by walking
-- from the gardener's feet into its depth map at y 1.5 and 4.0, compared with the booth's front read by BI1, z -26.8)
function Q.selfTest(): string
	local out = {}
	local ct = workspace.HAC_World.Shop.CounterTop
	local b = makeBox("CounterTop", ct.CFrame, ct.Size, Vector3.new(ct.Position.X - 2, 0.4, ct.Position.Z))
	local x0 = ct.Position.X - ct.Size.X / 2
	local W = { Vector3.new(x0 - 0.5, 3.1, 0), Vector3.new(x0 + 0.3, 3.1, 0.2), Vector3.new(x0 - 0.5, 3.15, -0.2) }
	local worst = 0
	eachInside(W, { 1, 2, 3 }, 1, b, function(poly)
		for _, p in poly do
			worst = math.max(worst, comp(b.h, b.axis) - b.sign * comp(p, b.axis))
		end
	end)
	table.insert(out, string.format("box clip: a triangle 0.300 past the slab's back edge -> %s (entry axis %d sign %d)", r3(worst), b.axis, b.sign))
	local g = workspace.HAC_World.Street.Garden:FindFirstChild("GardenStall")
	if g then
		local parts = {}
		for _, d in g:GetDescendants() do
			if d:IsA("BasePart") then
				table.insert(parts, d)
			end
		end
		local feet = Vector3.new(-265, 0, -25.9)
		local dm = depthMap("GardenStall", parts, feet, {})
		for _, y in { 1.5, 4.0 } do
			local front = nil
			for k = 0, 300 do
				local p = feet + Vector3.new(0, y, -k * 0.02)
				if depthIn(dm, p) then
					front = p.Z
					break
				end
			end
			local d2 = front and depthIn(dm, Vector3.new(feet.X, y, front - 0.2))
			table.insert(out, string.format("garden booth at x %.1f, y %.1f: near surface z %s; a point 0.2 past it -> depth %s",
				feet.X, y, front and string.format("%.2f", front) or "none", d2 and r3(d2) or "none"))
		end
	end
	return table.concat(out, "\n")
end

function Q.status(): any
	local st = _G.HAC_VendorClearance
	if not st then
		return "not started"
	end
	return { running = st.running, samples = st.done, seconds = os.clock() - st.t0, err = st.err or false, last = st.lines[#st.lines] }
end

function Q.report(): string
	local st = _G.HAC_VendorClearance
	return if st then table.concat(st.lines, "\n") else "not started"
end

return Q
