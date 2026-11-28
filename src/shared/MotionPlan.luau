--!strict
-- Hatch a City: placed animation, layer one (M14 Part 4, worker M2; contract docs/M14_PART4_CONTRACT.md 4.6 and the
-- "Motion" ruling in 5). PURE rules, no Instances, no services: which building gets which motion, the maths of each
-- motion as a function of server time, and the caps. The client driver is src/client/BuildingMotion.luau; the spec is
-- src/tests/MotionSpec.luau. Lives at ReplicatedStorage.HAC.Shared.MotionPlan.
--
-- Who: every Legendary / Mythic / Celestial building on sale (the eight shop themes, Void, Christmas): 45 ids today
-- (23 L, 15 M, 7 C; the contract's "44" counts one Mythic fewer; Buildings.luau has sb_lantern_estate as a 15th Mythic).
-- What (no new art; the building's own pieces, see docs/m14/M2_motion_layer_one.md):
--   lights   every stage-1 light part breathes: its Transparency rises a little above World's value and back on a slow
--            cosine (never a flicker), plus the night PointLight (HAC_WindowLight) dims with it. Day depth is small.
--            Void buildings: their two or three light pieces breathe in turn (a slow two-tone sweep).
--   resident stage3_resident (the little figure, shown at 3 stars) moves about its feet: Legendary "sway" (a slow lean),
--            Mythic sway + "bob" (a small lift, up only, never into the floor), Celestial sway + bob + "turn" (a slow
--            look around) at a slightly larger amplitude.
--   extras   stage2_extras stays STILL on every building: in this art it is one mesh holding several ground or facade
--            props (trees, lamps, planters, lanterns hung on eaves) spread across the cell; moved as one rigid body
--            they would slide or lift off the ground together (see the report). Open point for the lead.
-- Phase: (serverTime / period + seed) % 1, seed from the building id and its replicated pose (plot, PoseCx, PoseCz),
-- so two clients at the same server time compute the same pose, and neighbours are not in lockstep.
local MotionPlan = {}

MotionPlan.RANGE = 150 -- studs from the camera (contract 5); a building already moving keeps going to RANGE + HYSTERESIS
MotionPlan.HYSTERESIS = 10
-- THE cap: parts moved per frame (one BulkMoveTo). P4C section 4: 300 moved parts = 0.55 ms desktop (1.8-3.0 us each),
-- phones assumed 5-10x slower: 64 parts = about 0.12-0.19 ms desktop, about 1-2 ms on a phone (ESTIMATE).
MotionPlan.MAX_MOVING_PARTS = 64
-- breathing light parts (Transparency writes, ~1.4 us each in P4C) ride on the same nearest-first pass with their own cap
MotionPlan.MAX_LIGHT_PARTS = 160
MotionPlan.REFRESH = 0.5 -- seconds between range / cap decisions (never per frame)
-- each animated building is posed every UPDATE_EVERY-th rendered frame (half the active list per frame): the motion is
-- slow (a resident's head moves under 0.004 studs per 60 fps frame) so 30 Hz poses look the same and cost half
MotionPlan.UPDATE_EVERY = 2

-- per rarity: period (s), light depth by day / at night (fraction of the way to fully transparent at the breath's
-- peak), the PointLight dip at the peak, resident motions (degrees / studs)
MotionPlan.RARITY = {
	Legendary = { period = 6.0, lightDay = 0.08, lightNight = 0.22, lampDip = 0.35, resident = { sway = 3 } },
	Mythic = { period = 5.4, lightDay = 0.10, lightNight = 0.26, lampDip = 0.4, resident = { sway = 3, bob = 0.05 } },
	Celestial = { period = 4.8, lightDay = 0.12, lightNight = 0.30, lampDip = 0.45, resident = { sway = 4, bob = 0.07, turn = 10 } },
}

-- the ids on sale with their rarity (MotionSpec checks this equals Buildings: every sold L / M / C, nothing else)
MotionPlan.RARITY_OF = {
	sb_wraparound = "Legendary", sb_turret_house = "Legendary", sb_stonegate_lodge = "Legendary", sb_lantern_estate = "Mythic",
	ct_terrace_tower = "Legendary", ct_infinity_residence = "Legendary", ct_atrium_lofts = "Legendary", ct_skygarden_tower = "Mythic",
	cy_data_spire = "Legendary", cy_skybridge_block = "Legendary", cy_synth_club = "Legendary", cy_arcology_core = "Mythic",
	vc_turret_mansion = "Legendary", vc_clock_conservatory = "Legendary", vc_raven_tower_house = "Mythic",
	vc_moonlit_manor = "Mythic", vc_star_observatory = "Celestial",
	ad_stepped_tower = "Legendary", ad_grand_hotel = "Legendary", ad_sunray_spire = "Mythic", ad_golden_terminal = "Mythic",
	ad_crown_tower = "Celestial",
	mv_guild_tower = "Legendary", mv_stone_keep = "Legendary", mv_wizard_spire = "Mythic", mv_gatehouse_castle = "Mythic",
	mv_skyhold_castle = "Celestial",
	jp_garden_villa = "Legendary", jp_three_tier_pagoda = "Legendary", jp_blossom_castle = "Mythic", jp_lake_pavilion = "Mythic",
	jp_sky_pagoda = "Celestial",
	in_gasworks_studio = "Legendary", in_concrete_library = "Legendary", in_smokestack_foundry = "Mythic", in_crane_yard = "Mythic",
	in_monolith_powerhouse = "Celestial",
	void_stargazer_cottage = "Legendary", void_comet_bakery = "Legendary", void_moonwell_garden = "Legendary",
	void_orrery_tower = "Mythic", void_nebula_conservatory = "Mythic",
	void_eclipse_observatory = "Celestial", void_constellation_palace = "Celestial",
	xm_grand_lodge = "Legendary",
}

-- the resident's feet (pivot) in the building's art space: { x, y (feet), z, height } from the art manifests
-- (art/export/*/manifest*.json, stage3_resident bbox: x / z centre, y bottom). The Void Legendaries have no resident.
MotionPlan.RESIDENT = {
	ad_crown_tower = { 1.027, 0.2, -2.45, 1.153 }, ad_golden_terminal = { -0.623, 0.2, -2.25, 1.153 },
	ad_grand_hotel = { 0.978, 0.2, -2.55, 1.153 }, ad_stepped_tower = { 1.027, 0.2, -2.55, 1.153 },
	ad_sunray_spire = { 0.677, 0.2, -2.4, 1.153 }, ct_atrium_lofts = { 1.0, 0.2, -1.9, 1.14 },
	ct_infinity_residence = { -2.0, 5.4, -0.85, 1.14 }, ct_skygarden_tower = { -0.5, 8.4, -0.55, 1.14 },
	ct_terrace_tower = { 1.7, 3.8, -1.6, 1.14 }, cy_arcology_core = { 1.0, 0.2, -2.95, 1.14 },
	cy_data_spire = { 1.0, 0.2, -2.45, 1.14 }, cy_skybridge_block = { 1.0, 0.2, -2.3, 1.14 },
	cy_synth_club = { -0.3, 0.2, -2.15, 1.14 }, in_concrete_library = { 0.677, 0.2, -2.745, 1.097 },
	in_crane_yard = { -0.122, 0.2, -2.35, 1.153 }, in_gasworks_studio = { 0.828, 0.2, -3.145, 1.097 },
	in_monolith_powerhouse = { 0.677, 0.4, -2.645, 1.097 }, in_smokestack_foundry = { 0.527, 0.2, -2.445, 1.097 },
	jp_blossom_castle = { 0.978, 0.2, -2.745, 1.097 }, jp_garden_villa = { 0.677, 0.74, -0.345, 1.097 },
	jp_lake_pavilion = { -0.823, 0.9, -0.745, 1.097 }, jp_sky_pagoda = { 0.828, 0.2, -3.145, 1.097 },
	jp_three_tier_pagoda = { 0.927, 0.2, -2.945, 1.097 }, mv_gatehouse_castle = { 0.378, 0.2, -2.3, 1.153 },
	mv_guild_tower = { 0.527, 0.2, -2.145, 1.097 }, mv_skyhold_castle = { 1.877, 1.288, -2.95, 1.153 },
	mv_stone_keep = { 1.127, 0.2, -2.295, 1.097 }, mv_wizard_spire = { 0.227, 0.2, -1.85, 1.153 },
	sb_lantern_estate = { 0.05, 0.9, -1.55, 1.14 }, sb_stonegate_lodge = { 0.85, 0.2, -1.45, 1.14 },
	sb_turret_house = { 0.422, 0.7, -1.45, 1.103 }, sb_wraparound = { 2.55, 0.75, -0.75, 1.14 },
	vc_clock_conservatory = { -0.075, 0.2, -2.6, 1.116 }, vc_moonlit_manor = { 0.625, 0.6, -1.8, 1.116 },
	vc_raven_tower_house = { -1.975, 0.6, -1.446, 1.062 }, vc_star_observatory = { 0.775, 0.6, -1.75, 1.116 },
	vc_turret_mansion = { 0.828, 0.75, -2.2, 1.153 }, void_constellation_palace = { 1.625, 0.2, -2.5, 1.116 },
	void_eclipse_observatory = { -0.875, 0.2, -2.7, 1.116 }, void_nebula_conservatory = { -2.125, 0.2, -3.3, 1.116 },
	void_orrery_tower = { 0.075, 0.2, -1.25, 1.116 }, xm_grand_lodge = { 0.275, 3.3, -2.65, 1.116 },
}

-- per-building overrides of the default vocabulary (each with its reason; the report lists them)
MotionPlan.OVERRIDES = {
	-- residents seen in an upper window / on a balcony: a lift reads as floating above the floor behind the glass, so no
	-- bob; a Mythic keeps two motions with a small turn instead
	ct_terrace_tower = { noBob = true },
	ct_infinity_residence = { noBob = true },
	ct_skygarden_tower = { noBob = true },
	xm_grand_lodge = { noBob = true },
	-- no stage2_extras on this building; its porch lantern is a separate Anim part hung from a hook (its PivotOffset is the
	-- hook), so it swings as the second gentle piece. Its other lights are Anim parts too (windows, cupola): they breathe.
	sb_lantern_estate = { swing = { part = "PorchLantern", stage = 0, degrees = 4 } }, -- always shown (AlwaysLit)
}

-- Layer two (M14 Part 4 wave 3, worker MC2; contract 5d, docs/m14/D5_detail_and_motion_two_list.md 3.2): NEW moving
-- pieces the art workers add as Parts inside the building's `Motion` model (studio/ImportAddOnsM14.luau), one Part per
-- piece, its pivot in the Part's PivotOffset (read at run time, never here). Every piece shows and moves from 0 stars.
-- Per piece: part name, motions (the vocabulary of pieceOffset), period (s), phase shift (0..1, added to the
-- building's seed; a Celestial's second piece is 0.37 out of step), axis (nil = the motion's default: swing Z, spin /
-- flutter Y, slide X), radius = the art's REAL reach (art units at scale 1: the largest distance of any vertex from the
-- motion axis through the pivot; the manifest's `reach`, written here by tools/m14_layer2_reach.py, which with --check
-- fails when a radius is below the art). MotionSpec holds every tip, at its fastest moment, under the ceiling 0.51 for
-- this radius (contract 5e rulings 7-11, 15, 16; MC3). A piece the place has not imported yet is skipped.
local C2 = 0.37
local X_AXIS = Vector3.new(1, 0, 0)
MotionPlan.LAYER2 = {
	-- Mythic: one piece each
	sb_lantern_estate = { { part = "Vane", motions = { turn = 25 }, period = 9, radius = 0.85 } }, -- AnimPart = "Level3" (the recipe)
	ct_skygarden_tower = { { part = "Pennant", motions = { flutter = 25 }, period = 7.0, radius = 0.9 } },
	cy_arcology_core = { { part = "DroneRing", motions = { spin = 1 }, period = 23, radius = 1.43 } },
	vc_raven_tower_house = { { part = "Pennant", motions = { flutter = 25 }, period = 7.3, radius = 0.9 } },
	vc_moonlit_manor = { { part = "StarOrbit", motions = { spin = 1 }, period = 16, radius = 0.97 } },
	ad_sunray_spire = { { part = "RayCollar", motions = { spin = 1 }, period = 30, radius = 0.58 } },
	ad_golden_terminal = { { part = "Searchlight", motions = { spin = 1 }, period = 12, radius = 0.38 } },
	mv_wizard_spire = { { part = "StarMobile", motions = { spin = 1 }, period = 18, radius = 1.02 } },
	mv_gatehouse_castle = { { part = "Pennant", motions = { flutter = 25 }, period = 7.1, radius = 0.9 } },
	jp_blossom_castle = { { part = "Koinobori", motions = { flutter = 22 }, period = 7.6, radius = 0.99 } },
	jp_lake_pavilion = { { part = "Boat", motions = { swing = 5, bob = 0.06 }, period = 5.0, radius = 0.33 } },
	in_smokestack_foundry = { { part = "VentTurbine", motions = { spin = 2 }, period = 12, radius = 0.43 } },
	in_crane_yard = { { part = "Anemometer", motions = { spin = 1 }, period = 10, radius = 0.68 } },
	void_orrery_tower = { { part = "Planet", motions = { spin = 1 }, period = 33, radius = 2.21 } },
	void_nebula_conservatory = { { part = "CometVane", motions = { turn = 30 }, period = 11, radius = 1.1 } },
	-- Celestial: two pieces each, the second shifted 0.37 in phase
	vc_star_observatory = { { part = "MoonOrbit", motions = { spin = 1 }, period = 20, radius = 0.98 },
		{ part = "Pennant", motions = { flutter = 25 }, period = 7.5, radius = 0.9, phase = C2 } },
	ad_crown_tower = { { part = "StarRing", motions = { spin = 1 }, period = 24, radius = 0.68 },
		{ part = "Searchlight", motions = { turn = 35 }, period = 10, radius = 0.32, phase = C2 } },
	mv_skyhold_castle = { { part = "PennantKeep", motions = { flutter = 25 }, period = 7.0, radius = 0.9 },
		{ part = "PennantTower", motions = { flutter = 25 }, period = 7.6, radius = 0.9, phase = C2 } },
	jp_sky_pagoda = { { part = "Bell", motions = { swing = 6 }, period = 3.2, radius = 0.69, axis = X_AXIS },
		{ part = "Cloud", motions = { slide = 0.6, bob = 0.05 }, period = 14, radius = 0.39, phase = C2 } },
	in_monolith_powerhouse = { { part = "Beacon", motions = { spin = 1 }, period = 10, radius = 0.68 },
		{ part = "VentTurbine", motions = { spin = 2 }, period = 12, radius = 0.43, phase = C2 } },
	void_eclipse_observatory = { { part = "Moon", motions = { spin = 1 }, period = 36, radius = 2.44 },
		{ part = "CometVane", motions = { turn = 30 }, period = 11, radius = 0.69, phase = C2 } },
	void_constellation_palace = { { part = "Comet", motions = { spin = 1 }, period = 24, radius = 1.21 },
		{ part = "Crescent", motions = { bob = 0.30 }, period = 6, radius = 0.36, phase = C2 } },
}
-- the ease-in when a building starts moving: its pieces go from rest to their phase over EASE_IN seconds (a spin piece
-- entering range or the cap never jumps); restore stays instant
MotionPlan.EASE_IN = 0.6
function MotionPlan.easeIn(sinceStart: number): number
	local x = math.clamp(sinceStart / MotionPlan.EASE_IN, 0, 1)
	return x * x * (3 - 2 * x) -- smoothstep: 0 -> 1 with no step at either end
end
-- a SPIN's catch-up eases over EASE_IN_SPIN seconds instead (director's ruling, MC3 phase 2: a half-turn catch-up in
-- 0.6 s is too quick for a planet that takes 33 s a turn); the oscillating motions keep EASE_IN
MotionPlan.EASE_IN_SPIN = 2.0
function MotionPlan.easeInSpin(sinceStart: number): number
	local x = math.clamp(sinceStart / MotionPlan.EASE_IN_SPIN, 0, 1)
	return x * x * (3 - 2 * x)
end

-- the spin angle (radians, about the piece's axis) of a piece at this phase; 0 when it has no spin
function MotionPlan.spinAngle(motions: { [string]: number }, phase: number): number
	return if motions.spin then 2 * math.pi * motions.spin * phase else 0
end

-- The eased pose of a piece (MC3 after RV3 F2): `ease` = easeIn(time since the building started moving), `phase0` = the
-- piece's phase at that start. ease >= 1 returns pieceOffset exactly. The oscillating part (sway / swing / turn / bob /
-- flutter / slide: never past 35 degrees) eases by Lerp from rest. A SPIN eases by ANGLE, never by Lerp (Lerp takes the
-- shortest arc, so a spin target passing 180 degrees would flick a whole half turn in one frame): it draws
-- spinAngle(phase) - (1 - ease) * a0, a0 = spinAngle(phase0) wrapped to (-pi, pi] (any a0 equal to it modulo a turn
-- gives the rest pose at the start; the wrapped one turns the least: at most half a turn of catch-up over the ease).
-- That is 0 at the start, unchanged by a phase wrap (k whole), and equals the plain spin at ease 1. Every rotation in a
-- layer-two piece is about its one axis, so they commute and the spin can be applied after the rest (exactly the plain
-- pose at ease 1, up to rounding). `easeSpin` (= easeInSpin(time since the start); default `ease`) drives the spin's
-- catch-up only; the plain pose is returned once both eases are 1.
function MotionPlan.easedOffset(motions: { [string]: number }, phase: number, ease: number, axis: Vector3?, phase0: number?,
	easeSpin: number?): CFrame
	local es = easeSpin or ease
	if ease >= 1 and (es >= 1 or not motions.spin) then
		return MotionPlan.pieceOffset(motions, phase, nil, axis)
	end
	if not motions.spin then
		return CFrame.identity:Lerp(MotionPlan.pieceOffset(motions, phase, nil, axis), ease)
	end
	local rest: { [string]: number } = {}
	for k, v in motions do
		if k ~= "spin" then
			rest[k] = v
		end
	end
	local a0 = MotionPlan.spinAngle(motions, phase0 or phase) % (2 * math.pi)
	if a0 > math.pi then
		a0 -= 2 * math.pi
	end
	local spin = CFrame.fromAxisAngle(axis or Vector3.yAxis, MotionPlan.spinAngle(motions, phase) - (1 - es) * a0)
	local osc = if not next(rest) then CFrame.identity
		elseif ease >= 1 then MotionPlan.pieceOffset(rest, phase, nil, axis)
		else CFrame.identity:Lerp(MotionPlan.pieceOffset(rest, phase, nil, axis), ease)
	return osc * spin
end

-- The fastest a point `radius` from the motion axis moves (units per second; MC3 after RV3 F1, contract 5e ruling 7):
-- the maximum over the phase of radius x |angular velocity| + |linear velocity|, from the exact derivatives of
-- pieceOffset's maths (flutter: A (cos w + 0.9 cos(3w + 1.1)) / 1.3 x 2 pi / T, its peak about 1.42 A 2 pi / T; spin
-- 2 pi k / T; swing A cos w; turn A cos(w + pi / 3); slide D / 2 sin w; bob B sin 2w; each x 2 pi / T), sampled at n
-- phases. The same maths as tools/m14_layer2_reach.py. Pure; for MotionSpec and the debug hook, never per frame.
function MotionPlan.fastestTip(motions: { [string]: number }, period: number, radius: number, axis: Vector3?, n: number?): number
	local N = n or 7200
	local dw = 2 * math.pi / period
	local best = 0
	for s = 0, N - 1 do
		local w = 2 * math.pi * s / N
		local om, v = Vector3.zero, Vector3.zero
		if motions.sway then
			om += Vector3.zAxis * (math.rad(motions.sway) * math.cos(w) * dw)
				+ Vector3.xAxis * (math.rad(motions.sway) * 0.4 * math.cos(w + math.pi / 2) * dw)
		end
		if motions.swing then
			om += (axis or Vector3.zAxis) * (math.rad(motions.swing) * math.cos(w) * dw)
		end
		if motions.spin then
			om += (axis or Vector3.yAxis) * (2 * math.pi * motions.spin / period)
		end
		if motions.flutter then
			om += (axis or Vector3.yAxis) * (math.rad(motions.flutter) * (math.cos(w) + 0.9 * math.cos(3 * w + 1.1)) / 1.3 * dw)
		end
		if motions.turn then
			om += Vector3.yAxis * (math.rad(motions.turn) * math.cos(w + math.pi / 3) * dw)
		end
		if motions.slide then
			v += (axis or Vector3.xAxis) * (motions.slide * 0.5 * math.sin(w) * dw)
		end
		if motions.bob then
			v += Vector3.yAxis * (motions.bob * math.sin(2 * w) * dw)
		end
		best = math.max(best, radius * om.Magnitude + v.Magnitude)
	end
	return best
end

-- The night lamp (World.applyStars; D5 2.4, contract 5d): per rarity the per-plot pool, its cap and the PointLight.
-- Mythic / Celestial keep today's shared pool of two at today's light; Legendaries get their own pool of two, dimmer.
-- World.LAMP is this table.
MotionPlan.LAMP = {
	Mythic = { pool = "high", cap = 2, brightness = 0.7, range = 14 },
	Celestial = { pool = "high", cap = 2, brightness = 0.7, range = 14 },
	Legendary = { pool = "legend", cap = 2, brightness = 0.5, range = 10 },
}
-- the lamp a building of this rarity gets, given the LampPool attribute of every OTHER lamp already on its plot (false /
-- nil = a lamp made before wave 3, counted as "high"); nil when the rarity has no lamp or its pool is full
function MotionPlan.lampFor(rarity: string, otherPools: { any }): any
	local spec = MotionPlan.LAMP[rarity]
	if not spec then
		return nil
	end
	local n = 0
	for _, p in otherPools do
		if (if type(p) == "string" then p else "high") == spec.pool then
			n += 1
		end
	end
	return if n < spec.cap then spec else nil
end

-- the plan for one building id, or nil when it has no motion
function MotionPlan.planFor(id: string): any
	local rarity = MotionPlan.RARITY_OF[id]
	if rarity == nil then
		return nil
	end
	local R = MotionPlan.RARITY[rarity]
	local ov = MotionPlan.OVERRIDES[id] or {}
	local pieces = {}
	local res = MotionPlan.RESIDENT[id]
	if res then
		local m: { [string]: number } = {}
		for k, v in R.resident do
			m[k] = v
		end
		if ov.noBob and m.bob then
			m.bob = nil
			if not m.turn then
				m.turn = 8 -- keeps a Mythic at two motions
			end
		end
		table.insert(pieces, { node = "stage3_resident", stage = 3, pivot = Vector3.new(res[1], res[2], res[3]), motions = m })
	end
	if ov.swing then
		table.insert(pieces, { anim = ov.swing.part, stage = ov.swing.stage, motions = { swing = ov.swing.degrees } })
	end
	for _, l2 in MotionPlan.LAYER2[id] or {} do -- layer two follows layer one: one record, one seed
		table.insert(pieces, { motion = l2.part, stage = 0, period = l2.period, axis = l2.axis, motions = l2.motions,
			phase = l2.phase or 0, radius = l2.radius })
	end
	return { id = id, rarity = rarity, period = R.period, lightDay = R.lightDay, lightNight = R.lightNight,
		lampDip = R.lampDip, sweep = string.sub(id, 1, 5) == "void_", pieces = pieces }
end

-- a stable number in [0, 1) from a string (FNV-1a, 24 bits; integer arithmetic only, identical on every machine)
function MotionPlan.hash(s: string): number
	local h = 2166136261
	for i = 1, #s do
		h = bit32.bxor(h, string.byte(s, i))
		h = (h * 16777619) % 4294967296
	end
	return (h % 16777216) / 16777216
end

-- the building's phase offset from replicated facts only (id, plot name, exact pose)
function MotionPlan.seed(id: string, plotName: string, cx: number?, cz: number?): number
	return MotionPlan.hash(string.format("%s|%s|%.3f|%.3f", id, plotName, cx or 0, cz or 0))
end

-- phase in [0, 1) at server time t
function MotionPlan.phase(t: number, period: number, seed: number): number
	return (t / period + seed) % 1
end

-- the breath, 0 (rest) .. 1 (peak), smooth at both ends (no step, no flicker)
function MotionPlan.breath(phase: number): number
	return 0.5 - 0.5 * math.cos(2 * math.pi * phase)
end

-- how far toward transparent a light is at this phase; nightBlend 0 = day depth, 1 = night depth; reduced -> 0
function MotionPlan.lightAmount(plan: any, phase: number, nightBlend: number, reduced: boolean?): number
	if reduced then
		return 0
	end
	local depth = plan.lightDay + (plan.lightNight - plan.lightDay) * math.clamp(nightBlend, 0, 1)
	return depth * MotionPlan.breath(phase)
end

-- the light part's Transparency for its rest value t0 (World's value) and an amount k
function MotionPlan.lightTransparency(t0: number, k: number): number
	return t0 + (1 - t0) * k
end

-- the PointLight's Brightness for its rest value b0 and an amount k (dips with the breath, never below half)
function MotionPlan.lampBrightness(plan: any, b0: number, k: number, nightBlend: number): number
	local depth = plan.lightDay + (plan.lightNight - plan.lightDay) * math.clamp(nightBlend, 0, 1)
	local rel = if depth > 0 then k / depth else 0
	return b0 * (1 - plan.lampDip * rel)
end

-- phase offset of the i-th of n light parts (Void: a slow sweep through its two or three light pieces)
function MotionPlan.lightPhase(plan: any, phase: number, i: number, n: number): number
	if plan.sweep and n > 1 then
		return (phase + (i - 1) / n) % 1
	end
	return phase
end

-- a piece's offset about its pivot at this phase (pivot-local CFrame; identity when reduced). Layer two (D5 3.1):
--   spin    angle = 2 pi k phase about axis (default Y); k whole, so phase 1 = phase 0
--   flutter angle = A (sin w + 0.3 sin(3w + 1.1)) / 1.3 about axis (default Y): a pennant in the wind, never a flip
--   slide   offset = axis * D (0.5 - 0.5 cos w) (default X)
--   swing   with an axis: angle = A sin w about it (no axis: about Z exactly as layer one)
-- With no spin / flutter / slide and no axis the result is exactly layer one's.
function MotionPlan.pieceOffset(motions: { [string]: number }, phase: number, reduced: boolean?, axis: Vector3?): CFrame
	if reduced then
		return CFrame.identity
	end
	local w = 2 * math.pi * phase
	local roll, pitch, yaw, lift = 0, 0, 0, 0
	if motions.sway then
		roll += math.rad(motions.sway) * math.sin(w)
		pitch += math.rad(motions.sway) * 0.4 * math.sin(w + math.pi / 2) -- a small ellipse, not a flat metronome
	end
	local rot: CFrame? = nil
	if motions.swing then
		if axis then
			rot = CFrame.fromAxisAngle(axis, math.rad(motions.swing) * math.sin(w))
		else
			roll += math.rad(motions.swing) * math.sin(w)
		end
	end
	if motions.spin then
		local r = CFrame.fromAxisAngle(axis or Vector3.yAxis, 2 * math.pi * motions.spin * phase)
		rot = if rot then rot * r else r
	end
	if motions.flutter then
		local r = CFrame.fromAxisAngle(axis or Vector3.yAxis,
			math.rad(motions.flutter) * (math.sin(w) + 0.3 * math.sin(3 * w + 1.1)) / 1.3)
		rot = if rot then rot * r else r
	end
	local slide = Vector3.zero
	if motions.slide then
		slide = (axis or Vector3.xAxis) * (motions.slide * (0.5 - 0.5 * math.cos(w)))
	end
	if motions.turn then
		yaw = math.rad(motions.turn) * math.sin(w + math.pi / 3)
	end
	if motions.bob then
		lift = motions.bob * (0.5 - 0.5 * math.cos(2 * w)) -- two small lifts per cycle, up only
	end
	if rot == nil and not motions.slide then
		return CFrame.new(0, lift, 0) * CFrame.Angles(pitch, yaw, roll) -- layer one, unchanged
	end
	local out = CFrame.new(slide + Vector3.new(0, lift, 0)) * CFrame.Angles(pitch, yaw, roll)
	return if rot then out * rot else out
end

-- the whole transform for a piece: rest (in the building's root frame), pivot in the part's own space
function MotionPlan.pieceCFrame(rootCF: CFrame, restLocal: CFrame, pivot: Vector3, offset: CFrame): CFrame
	local p = CFrame.new(pivot)
	return rootCF * restLocal * p * offset * p:Inverse()
end

-- nearest first under both caps: cands = { { d = distance, moving = parts, lights = parts, range? = own range (a
-- building already moving passes RANGE + HYSTERESIS) } } sorted in place; returns
-- the admitted indices (a building that does not fit whole is skipped; a later, smaller one may still fit)
function MotionPlan.admit(cands: { any }, range: number, maxMoving: number, maxLights: number): { number }
	table.sort(cands, function(a, b)
		return a.d < b.d
	end)
	local out, mv, li = {}, 0, 0
	for i, c in cands do
		if c.d <= (c.range or range) and mv + c.moving <= maxMoving and li + c.lights <= maxLights then
			mv += c.moving
			li += c.lights
			table.insert(out, i)
		end
	end
	return out
end

return MotionPlan
