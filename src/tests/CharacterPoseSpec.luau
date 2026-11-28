--!nonstrict
-- M14 Part 5 (CM1 round 2): the seller characters' pose maths and import plan (src/shared/CharacterPose.luau) and the
-- round-2 rules in src/shared/CharacterPlan.luau. require(CharacterPoseSpec)(Shared) -> { passed, failed, lines }.
--   1. the import plan: `extends` (order lists base pieces, only present ones are built), gameHeight, transparency,
--      errors; and the three REAL manifests when they are synced (ServerStorage.HAC_Recipes)
--   2. the pose formula: the v1 formula of base Vendors.luau and base Santa.luau place() reproduced exactly; scale about
--      the pivot, not inherited; the head yaw's sign; the corner formula of base Santa.luau poseObject
--   3. blend: scaled pieces SNAP (scale never blends); hidden below 0.01
--   4. the head-turn weight during one-shots; a repeated shrug does not restart; the seller captured at send time;
--      the v1 figures' one-shots replace each other (base Santa)
--   5. the REAL clip data when the modules are synced (ReplicatedStorage.HAC.Client): every one-shot ends in idle's
--      first frame, every action fits the slot rule (<= ACTION_MAX), lengths inside the contract
type Result = { passed: number, failed: number, lines: { string } }

return function(Shared: { [string]: any }): Result
	local Pose, Plan = Shared.CharacterPose, Shared.CharacterPlan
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
	if Pose == nil or Plan == nil then
		check("Shared.CharacterPose and CharacterPlan are loaded", false, "not synced")
		return { passed = passed, failed = failed, lines = lines }
	end
	local function near(a: number, b: number, eps: number?): boolean
		return math.abs(a - b) <= (eps or 1e-6)
	end
	local function cfNear(a: CFrame, b: CFrame, eps: number?): boolean
		local e = eps or 1e-4
		local ax = { a:GetComponents() }
		local bx = { b:GetComponents() }
		for i = 1, 12 do
			if math.abs(ax[i] - bx[i]) > e then
				return false
			end
		end
		return true
	end
	local ok, err = pcall(function()
		-- 1. import plan -------------------------------------------------------------------------------------------------
		local santaLike = { format = "hac-characters/1", set = "santa_v2", extends = "santa_v1", characters = { santa = {
			order = { "Body", "Head", "ArmR", "ArmL", "GiftEgg", "Sack", "Lantern", "LanternLit" },
			pieces = { GiftEgg = { mesh = "g.mesh", parent = "ArmL", pivot = { 1, 0.58, -1.75 }, tris = 220, scaled = true } } } } }
		local p1 = Pose.importPlan(santaLike)
		check("extends: no error although order lists the v1 pieces", #p1.errors == 0, table.concat(p1.errors, "; "))
		check("extends: only the present piece is built", #p1.chars == 1 and #p1.chars[1].order == 1 and p1.chars[1].order[1] == "GiftEgg")
		check("extends: a parent naming a v1 piece is accepted", p1.chars[1].pieces.GiftEgg.parent == "ArmL" and p1.chars[1].extends == "santa_v1")
		local noExt = table.clone(santaLike)
		noExt.extends = nil
		check("without extends: a listed piece missing from pieces is an error", #Pose.importPlan(noExt).errors > 0)
		local garden = { format = "hac-characters/1", set = "g", characters = { garden = { order = { "Body", "Dome" }, height = 4.649, gameHeight = 6.03,
			pieces = { Body = { mesh = "b", pivot = { 0, 0, 0 } }, Dome = { mesh = "d", parent = "Body", pivot = { 0, 1, 0 }, transparency = 0.7 } } } } }
		local p2 = Pose.importPlan(garden)
		check("gameHeight carried", p2.chars[1].gameHeight == 6.03 and p2.chars[1].height == 4.649)
		check("transparency carried (0.7), default 0", p2.chars[1].pieces.Dome.transparency == 0.7 and p2.chars[1].pieces.Body.transparency == 0)
		check("gameHeight -> f = 6.03 / 4.649", near(Pose.scaleFor(4.649, 6.03), 6.03 / 4.649) and near(Pose.scaleFor(4.649, 6.03) * 4.649, 6.03))
		check("no gameHeight -> 6.7 tall (v1 rule)", near(Pose.scaleFor(5.12, nil), 6.7 / 5.12) and Pose.scaleFor(0, nil) == 1)
		check("not a manifest -> error", #Pose.importPlan({ format = "x" }).errors > 0)
		-- the real manifests (synced recipes)
		local R = game:GetService("ServerStorage"):FindFirstChild("HAC_Recipes")
		local HttpService = game:GetService("HttpService")
		local real = 0
		for _, name in { "ShopkeepersV2Manifest", "GardenerManifest", "SantaV2Manifest" } do
			local inst = R and R:FindFirstChild(name)
			if inst then
				real += 1
				local text = loadstring(inst.Source, name)()
				local plan = Pose.importPlan(HttpService:JSONDecode(text))
				check("real manifest plans without error: " .. name, #plan.errors == 0, table.concat(plan.errors, "; "))
				for _, c in plan.chars do
					check(name .. ": " .. c.id .. " at most 10 pieces, each with a pivot", #c.order <= 10 and #c.order > 0)
					if c.id == "santa" then
						check("real santa_v2: only GiftEgg, child of ArmL, scaled", #c.order == 1 and c.pieces.GiftEgg and c.pieces.GiftEgg.parent == "ArmL" and c.pieces.GiftEgg.scaled)
					elseif c.id == "garden" then
						check("real gardener: gameHeight 6.03, f 1.297", c.gameHeight == 6.03 and near(Pose.scaleFor(c.height, c.gameHeight), 1.2971, 1e-3))
						check("real gardener: Pot has no parent (stands in the model frame)", c.pieces.Pot and c.pieces.Pot.parent == "")
					elseif c.id == "premium" then
						check("real premium: the Dome is see-through", c.pieces.Dome and c.pieces.Dome.transparency > 0, c.pieces.Dome and c.pieces.Dome.transparency)
						check("real premium: no gameHeight (shown 6.7)", c.gameHeight == nil)
					end
				end
			end
		end
		table.insert(lines, "INFO real manifests checked: " .. real .. " / 3")

		-- 2. pose formula ------------------------------------------------------------------------------------------------
		local keysA = { { t = 0, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 1, 1, 1 }, ease = "sine_inout" },
			{ t = 1, pos = { 0.1, 0.2, -0.1 }, rotDeg = { 10, -20, 30 }, scale = { 1, 1, 1 }, ease = "back_out" },
			{ t = 2, pos = { 0, 0, 0 }, rotDeg = { 0, 0, 0 }, scale = { 1, 1, 1 }, ease = "linear" } }
		local data = { order = { "Body", "Head", "ArmR" }, pieces = { Body = { pivot = { 0, 0, 0 } }, Head = { pivot = { 0, 3.05, 0 }, parent = "Body" },
			ArmR = { pivot = { 0.78, 2.9, 0 }, parent = "Body" } }, clips = { c = { duration = 2, tracks = { Body = keysA, Head = keysA, ArmR = keysA } } } }
		local feet = CFrame.new(-279.8, 0.4, 8) * CFrame.Angles(0, math.rad(90), 0)
		local f = 6.7 / 5.12
		for _, t in { 0, 0.37, 1, 1.5 } do
			-- base Vendors.luau pose() (the v1 formula, copied from the base file)
			local world, base = {}, {}
			for _, name in data.order do
				local piece = data.pieces[name]
				local px, py, pz, rx, ry, rz = Pose.sample(keysA, t)
				local pv = Vector3.new(piece.pivot[1], piece.pivot[2], piece.pivot[3]) * f
				local localCf = CFrame.new(pv + Vector3.new(px, py, pz) * f) * CFrame.Angles(math.rad(rx), math.rad(ry), math.rad(rz)) * CFrame.new(-pv)
				world[name] = (if piece.parent then world[piece.parent] else feet) * localCf
				base[name] = world[name]
			end
			local vals, cfs, sc = {}, {}, {}
			Pose.values(data, "c", t, vals)
			Pose.solve(data, vals, { base = feet, f = f }, cfs, sc)
			local same = true
			for name, cf in base do
				if not cfNear(cf, cfs[name]) then
					same = false
				end
			end
			check("legacy formula == base Vendors pose() at t = " .. t, same)
			-- base Santa.luau: place(c, santaCF * local) with unscaled pivots, vs one base CFrame and f = 1.2
			local stand = CFrame.new(-264, 0.5, 19.5) * CFrame.Angles(0, math.rad(180), 0)
			local S = Pose.SANTA.SCALE
			local santaCF = CFrame.new(Pose.SANTA.AT)
			local w2, okS = {}, true
			Pose.solve(data, vals, { base = stand * CFrame.new(Pose.SANTA.AT * S), f = S }, cfs, sc)
			for _, name in data.order do
				local piece = data.pieces[name]
				local px, py, pz, rx, ry, rz = Pose.sample(keysA, t)
				local pv = Vector3.new(piece.pivot[1], piece.pivot[2], piece.pivot[3])
				local l = CFrame.new(pv + Vector3.new(px, py, pz)) * CFrame.Angles(math.rad(rx), math.rad(ry), math.rad(rz)) * CFrame.new(-pv)
				w2[name] = (if piece.parent then w2[piece.parent] else santaCF) * l
				if not cfNear(Pose.place(stand, w2[name]), cfs[name]) then
					okS = false
				end
			end
			check("Santa: one base CFrame + f 1.2 == base place(c, santaCF * local) at t = " .. t, okS)
		end
		-- scale about the pivot, not inherited
		local sd = { order = { "Pot", "Flower", "Leaf" }, pieces = { Pot = { pivot = { 0, 0, 0 } }, Flower = { pivot = { 0.4, 2.6, -1.7 }, parent = "Pot" },
			Leaf = { pivot = { 0.4, 2.8, -1.7 }, parent = "Flower" } } }
		local sv = { Pot = { 0, 0, 0, 0, 0, 0, 1, 1, 1 }, Flower = { 0, 0, 0, 0, 30, 0, 4.6, 4.6, 4.6 }, Leaf = { 0, 0, 0, 0, 0, 0, 1, 1, 1 } }
		local scf, ssc, sw = {}, {}, {}
		local base0 = CFrame.new(10, 0, 5)
		Pose.solve(sd, sv, { base = base0, f = 1.3 }, scf, ssc, sw)
		local pvF = Vector3.new(0.4, 2.6, -1.7) * 1.3
		-- a model-space vertex v of the scaled piece lands at partCF * (s * v): the pivot stays put
		check("scale about the pivot: the pivot does not move", (scf.Flower:PointToWorldSpace(pvF * 4.6) - base0:PointToWorldSpace(pvF)).Magnitude < 1e-4)
		check("scale is returned for the mesh", ssc.Flower == Vector3.new(4.6, 4.6, 4.6) and ssc.Pot == Vector3.one)
		check("scale is NOT inherited: the child hangs on the unscaled frame", cfNear(scf.Leaf, sw.Flower) and cfNear(sw.Leaf, sw.Flower))
		-- head yaw sign: +yaw turns the head's front (-Z) toward -X (the figure's left)
		local hd = { order = { "Body", "Head" }, pieces = { Body = { pivot = { 0, 0, 0 } }, Head = { pivot = { 0, 3, 0 }, parent = "Body" } } }
		local hv = { Body = { 0, 0, 0, 0, 0, 0, 1, 1, 1 }, Head = { 0, 0, 0, 0, 0, 0, 1, 1, 1 } }
		local hc, hs = {}, {}
		Pose.solve(hd, hv, { base = CFrame.identity, f = 1, headYaw = 30 }, hc, hs)
		check("head yaw +30: the face turns to -X, about the neck", hc.Head.LookVector.X < -0.49 and near(hc.Head:PointToWorldSpace(Vector3.new(0, 3, 0)).Y, 3, 1e-5)
			and hc.Body == CFrame.identity)
		check("Plan.headTarget gives +yaw for a point at -X (consistent sign)", Plan.headTarget(-3, -5, 5.8) > 0)
		-- the corner formula == base Santa.luau poseObject (inline copy)
		local cp = { Head = { pivot = { 0, 2.1, -0.95 } }, EarL = { pivot = { -0.29, 3.24, -1.5 }, parent = "Head" } }
		local ck = {
			Head = { { t = 0, pos = { 0, 2.1, -0.95 }, rotDeg = { 0, 0, 0 }, scale = { 1, 1, 1 }, ease = "sine_inout" }, { t = 1, pos = { 0, 2.2, -0.95 }, rotDeg = { 20, 10, 0 }, scale = { 1, 1.1, 1 }, ease = "linear" } },
			EarL = { { t = 0, pos = { -0.29, 3.24, -1.5 }, rotDeg = { 0, 0, 0 }, scale = { 1, 1, 1 }, ease = "linear" }, { t = 1, pos = { -0.29, 3.24, -1.5 }, rotDeg = { 0, 0, 40 }, scale = { 1, 1, 1 }, ease = "linear" } },
		}
		local ocf = CFrame.new(5.6, 0, 4.75) * CFrame.Angles(0, math.rad(-90), 0)
		local ccf, csc = {}, {}
		Pose.cornerSolve(cp, ck, 0.6, nil, ccf, csc)
		local cfOf, okC = {}, true
		for _, name in { "Head", "EarL" } do
			local piece = cp[name]
			local px, py, pz, rx, ry, rz, sx, sy, sz = Pose.sample(ck[name], 0.6)
			local pieceCF = CFrame.new(px, py, pz) * CFrame.Angles(math.rad(rx), math.rad(ry), math.rad(rz))
			cfOf[name] = pieceCF
			local frame = ocf
			if piece.parent then
				local pp = cp[piece.parent].pivot
				frame = ocf * cfOf[piece.parent] * CFrame.new(pp[1], pp[2], pp[3]):Inverse()
			end
			local s = Vector3.new(sx, sy, sz)
			local want = frame * pieceCF * CFrame.new(-(s * Vector3.new(piece.pivot[1], piece.pivot[2], piece.pivot[3])))
			if not cfNear(want, ocf * ccf[name]) then
				okC = false
			end
		end
		check("corner formula == base Santa poseObject", okC)
		local cf2, cs2 = {}, {}
		Pose.cornerSolve(cp, { Head = ck.Head }, 0.5, ck, cf2, cs2)
		check("nod: a piece the nod does not key holds the idle's first frame", cf2.EarL ~= nil)

		-- 3. blend / hide -----------------------------------------------------------------------------------------------
		local from = { Star = { 0, 0, 0, 0, 0, 0, 16, 16, 16 }, Arm = { 0, 0, 0, 0, 0, 0, 1, 1, 1 } }
		local to = { Star = { 1, 0, 0, 40, 0, 0, 1, 1, 1 }, Arm = { 1, 0, 0, 40, 0, 0, 1, 1, 1 } }
		Pose.blend(from, to, 0.5, { Star = true })
		check("blend: a scaled piece SNAPS to the new scale", to.Star[7] == 1 and to.Star[8] == 1 and to.Star[9] == 1)
		check("blend: its position / rotation still blend", near(to.Star[1], 0.5) and near(to.Star[4], 20))
		check("blend: other pieces blend everything", near(to.Arm[4], 20))
		check("hidden below 0.01 on any axis", Pose.hidden(Vector3.zero) and Pose.hidden(Vector3.new(1, 0.005, 1)) and not Pose.hidden(Vector3.new(0.02, 0.02, 0.02)))

		-- 4. round-2 rules -----------------------------------------------------------------------------------------------
		local w, dt = 1, 1 / 60
		for _ = 1, 60 do
			w = Plan.headWeight(w, true, dt)
		end
		check("head weight eases to 0 while a one-shot plays (about 0 after 1 s)", w < 0.01 and w >= 0, w)
		check("head weight: no jump in one frame", Plan.headWeight(1, true, dt) > 0.85)
		for _ = 1, 60 do
			w = Plan.headWeight(w, false, dt)
		end
		check("head weight eases back to 1 afterwards", w > 0.99 and w <= 1, w)
		check("shrug: a repeated tap while it plays is ignored", Plan.shrugAllowed(nil, 5, 1.5) and not Plan.shrugAllowed(5, 6.2, 1.5) and Plan.shrugAllowed(5, 6.6, 1.5))
		check("shrug without a clip: the icon's time", not Plan.shrugAllowed(5, 6.2, nil) and Plan.shrugAllowed(5, 6.6, nil))
		local got = {}
		local current = "standard"
		local tk = Plan.ticket(current, function(v, kind, cur)
			table.insert(got, { v, kind, cur })
		end)
		current = "premium" -- the panel moved on while the request was out
		tk.purchase()
		tk.refused("not_enough_gems")
		tk.refused("locked")
		check("seller captured at send time (purchase)", got[1] and got[1][1] == "standard" and got[1][2] == "purchase")
		check("seller captured at send time (refusal, currency)", got[2] and got[2][1] == "standard" and got[2][3] == "gems")
		check("other refusal codes make no shrug", #got == 2)
		local clipsL = { greet = { duration = 1.2 }, sold = { duration = 1.0 }, idle = { duration = 4 } }
		local stL = Plan.newState(0)
		Plan.request(stL, "thanks", 1, clipsL, { thanks = "sold" }, true)
		local okL = Plan.request(stL, "greet", 1.2, clipsL, nil, true)
		check("v1 figures: a new one-shot replaces the playing one (base Santa)", okL and stL.one.kind == "greet")
		local okR = Plan.request(stL, "greet", 1.3, clipsL, nil, true)
		check("v1 figures: a second greet restarts it (base Santa)", okR and stL.one.t0 == 1.3)

		-- 5. the real clip data -------------------------------------------------------------------------------------------
		local Client = game:GetService("ReplicatedStorage"):FindFirstChild("HAC") and game:GetService("ReplicatedStorage").HAC:FindFirstChild("Client")
		-- a module from its Source; its own require(script.Parent.X) (the split shopkeepers index) loads siblings the same way
		local function loadModule(inst: Instance): any
			local fn = assert(loadstring((inst :: any).Source, inst.Name))
			setfenv(fn, setmetatable({ script = inst, require = loadModule }, { __index = getfenv() }))
			return fn()
		end
		local MAXLEN = { greet = 1.3, thanks = 1.4, shrug = 1.6, action = 5 }
		local seen = 0
		for modName, ids in { ShopkeepersV2MotionData = { "standard", "premium" }, GardenerMotionData = { "garden" }, SantaV2MotionData = { "santa", "reindeer_a", "reindeer_b" } } do
			local inst = Client and Client:FindFirstChild(modName)
			if inst then
				seen += 1
				local mod = loadModule(inst)
				for _, id in ids do
					local d = mod[id]
					check(modName .. "." .. id .. " present with clips", type(d) == "table" and type(d.clips) == "table")
					if type(d) == "table" and type(d.clips) == "table" then
						local order = d.order
						if not order then
							order = {}
							for n in d.clips[next(d.clips)].tracks do
								table.insert(order, n)
							end
						end
						local dd = { order = order, pieces = d.pieces or {}, clips = d.clips }
						local rest = {}
						if d.clips.idle then
							Pose.values(dd, "idle", 0, rest)
						end
						for clipName, clip in d.clips do
							if clipName ~= "idle" then
								local lim = if id == "santa" and clipName == "thanks" then 3.2 elseif clipName == "nod" then 1.6 else MAXLEN[clipName]
								check(`{id}.{clipName} length {clip.duration} within the contract`, lim == nil or clip.duration <= lim + 1e-9, lim)
								if clipName == "action" then
									check(`{id}.action <= ACTION_MAX (slot rule)`, clip.duration <= Plan.ACTION_MAX)
								end
								local endV = Pose.values(dd, clipName, clip.duration, {})
								local startV = Pose.values(dd, clipName, 0, {})
								local worst = 0
								for name, v in endV do
									local r = rest[name] or { 0, 0, 0, 0, 0, 0, 1, 1, 1 }
									for i = 1, 9 do
										worst = math.max(worst, math.abs(v[i] - r[i]), math.abs(startV[name][i] - r[i]))
									end
								end
								check(`{id}.{clipName} starts and ends in the rest pose (worst {string.format("%.5f", worst)})`, worst < 1e-3)
							end
						end
					end
				end
			end
		end
		table.insert(lines, "INFO real motion modules checked: " .. seen .. " / 3")

		-- 6. round 3 ------------------------------------------------------------------------------------------------------
		-- the shrug icon sits just above the head: lower edge GAP above the head top
		local top = Vector3.new(0, 6.7, 0)
		local c = Plan.iconCentre(top)
		check("icon: lower edge 0.3 above the head top, 2.6 studs", near(c.Y - Plan.ICON.SIZE / 2 - top.Y, 0.3) and Plan.ICON.SIZE == 2.6)
		check("icon: washed-out grey (transparency about 0.3, neutral tint)", near(Plan.ICON.FADE, 0.3, 0.05)
			and math.abs(Plan.ICON.TINT.R - Plan.ICON.TINT.G) < 0.03 and math.abs(Plan.ICON.TINT.G - Plan.ICON.TINT.B) < 0.03)
		-- Santa's sale check: the first state is a baseline
		local s1, f1 = Plan.freshUids(nil, { a = true, b = true })
		check("first state = baseline: eggs owned at join are no sale", f1 == false and s1.a and s1.b)
		local s2, f2 = Plan.freshUids(s1, { a = true, b = true })
		check("the same eggs again: no sale", f2 == false)
		local _, f3 = Plan.freshUids(s2, { a = true, b = true, c = true })
		check("a new egg after the baseline: a sale", f3 == true)
		-- the corner split equals the one-step formula
		local cv = Pose.cornerValues(cp, ck, 0.6, nil, {})
		local c1, s1x, c2, s2x = {}, {}, {}, {}
		Pose.cornerSolveValues(cp, cv, c1, s1x)
		Pose.cornerSolve(cp, ck, 0.6, nil, c2, s2x)
		check("cornerValues + cornerSolveValues == cornerSolve", cfNear(c1.Head, c2.Head) and cfNear(c1.EarL, c2.EarL))
		check("nod blend weight: 0 at the start, 1 after its window", Pose.nodWeight(0) == 0 and Pose.nodWeight(0.2) == 1 and Pose.nodWeight(0.3, 0.45) < 1)
		check("nod blend window: 0.2 s minimum, grows with the gap, 0.5 s maximum", Pose.nodBlendFor(5) == 0.2 and near(Pose.nodBlendFor(42), 42 / 90) and Pose.nodBlendFor(200) == 0.5)
		-- the reindeer nod start on the REAL data: the largest head turn between two 60 fps frames across the nod's start,
		-- at 8 idle phases each, with the blend, against the largest ordinary idle frame
		local cornerInst = Client and Client:FindFirstChild("SantaCornerMotionData")
		local v2Inst = Client and Client:FindFirstChild("SantaV2MotionData")
		if cornerInst and v2Inst then
			local corner, v2 = loadModule(cornerInst), loadModule(v2Inst)
			for _, pair in { { "sc_reindeer_a", "reindeer_a" }, { "sc_reindeer_b", "reindeer_b" } } do
				local object, id = pair[1], pair[2]
				local pieces, idle, dur = corner.pieces[object], corner.clips[object].idle, corner.durations[object].idle
				local nod = v2[id].clips.nod
				local tracks = if Plan.isAbsoluteKeys(nod.tracks, pieces) then nod.tracks else Plan.toAbsolute(nod.tracks, pieces)
				local function headCF(vals)
					local cfs, sc = {}, {}
					Pose.cornerSolveValues(pieces, vals, cfs, sc)
					return cfs.Head
				end
				local function angle(a: CFrame, b: CFrame): number
					local _, ang = (a:Inverse() * b):ToAxisAngle()
					return math.deg(math.abs(ang))
				end
				local ordinary = 0
				for i = 0, math.floor(dur * 60) - 1 do
					ordinary = math.max(ordinary, angle(headCF(Pose.cornerValues(pieces, idle, i / 60, nil, {})), headCF(Pose.cornerValues(pieces, idle, (i + 1) / 60, nil, {}))))
				end
				local worstBlend, worstSnap = 0, 0
				for k = 0, 7 do
					local ti = dur * k / 8 + 0.37 -- 8 idle phases
					local from = Pose.cornerValues(pieces, idle, ti % dur, nil, {})
					local window = Pose.nodBlendFor(Pose.rotGap(from, Pose.cornerValues(pieces, tracks, 0, idle, {})))
					local prev = headCF(from)
					local snapPrev = prev
					for f = 0, 36 do -- the nod's first 0.6 s, frame by frame
						local t = f / 60
						local vals = Pose.cornerValues(pieces, tracks, t, idle, {})
						local snap = headCF(vals)
						Pose.blend(from, vals, Pose.nodWeight(t, window))
						local cur = headCF(vals)
						worstBlend = math.max(worstBlend, angle(prev, cur))
						worstSnap = math.max(worstSnap, angle(snapPrev, snap))
						prev, snapPrev = cur, snap
					end
				end
				-- the nod's own fastest frame (its authored motion, whole clip)
				local nodOwn = 0
				for f = 0, math.floor(nod.duration * 60) - 1 do
					nodOwn = math.max(nodOwn, angle(headCF(Pose.cornerValues(pieces, tracks, f / 60, idle, {})), headCF(Pose.cornerValues(pieces, tracks, (f + 1) / 60, idle, {}))))
				end
				table.insert(lines, string.format("INFO %s nod start, 8 idle phases: worst head turn per 60 fps frame %.2f deg with the blend (%.2f without); the nod's own fastest frame %.2f deg; an ordinary idle frame %.2f deg",
					id, worstBlend, worstSnap, nodOwn, ordinary))
				-- the blend adds its own catch-up to the nod's motion: allow half the nod's fastest frame on top, no more
				check(id .. ": the blended nod start stays within 1.5 x the nod's own fastest frame (no snap)", worstBlend <= nodOwn * 1.5, string.format("%.2f vs %.2f", worstBlend, nodOwn))
				check(id .. ": the blend removes the snap (at most a quarter of the unblended jump)", worstBlend <= worstSnap / 4)
			end
		end
	end)
	if not ok then
		check("CharacterPoseSpec ran without error", false, err)
	end
	return { passed = passed, failed = failed, lines = lines }
end
