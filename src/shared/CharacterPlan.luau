--!strict
-- M14 Part 5 (CM1, docs/M14_PART5_CONTRACT.md section 5 "Code", report docs/m14/CM1_character_motion.md): the PURE rules
-- of the seller characters (Standard Eggs, Premium Eggs, Garden Stall, Santa). No services, no instances: every
-- function takes its facts as arguments, so src/tests/CharacterPlanSpec.luau proves them in Edit.
--   * which clip plays: thanks > shrug > greet > action > idle (M15 PB SK2 fix round 1; was thanks = shrug); a one-shot never restarts while it plays and is only
--     cut by a strictly higher one; a missing clip is skipped silently (an alias may stand in: Santa v1's `sold` for
--     `thanks`).
--   * the shared timeline: idle and action on the SERVER clock; action in fixed slots (one per character every 24 to
--     30 s, the two Egg Shop sellers half a cycle apart so they never act at once); a slot cut by a local one-shot is
--     not resumed.
--   * the head turn: yaw toward a point, clamped to MAX_DEG each side, eased; 0 beyond RANGE.
--   * "Less motion": the rest pose (idle at 0), no head turn, no action.
--   * which figure a character wears (v2 art + motion, else the v1 figure exactly as today, else the stand-in).
--   * FIXTURE clips made from the v1 pieces (tests and the Studio debug hook only, never in normal play).
local Plan = {}

-- M15 PB SK2 fix round 1 (lead's ruling R15-54, QC1 S3): thanks > shrug (was equal) so a purchase during the refusal
-- shrug gets its thank-you; see Plan.decide for the whole rule
Plan.PRIORITY = { thanks = 5, shrug = 4, greet = 3, action = 2, idle = 1 }
Plan.QUEUE_MAX = 1.5 -- a shrug arriving during a thanks plays after it when the thanks ends within this many seconds
Plan.BLEND = 0.15 -- seconds between two clips (not for the v1 "legacy" figures: they move exactly as before)
Plan.RANGE = 150 -- studs camera -> character: posed only inside
Plan.CHECK_EVERY = 0.25 -- the range / greet check (at most 4 times a second)
Plan.HEAD = { RANGE = 14, MAX_DEG = 30, RATE = 6 }
Plan.ICON_SECONDS = 1.5
-- the shrug icon (r3, QA Q6 MAJOR 1): 2.6 studs, its lower edge GAP above the head / hat top as posed at rest
Plan.ICON = { SIZE = 2.6, GAP = 0.3, TINT = Color3.fromRGB(200, 200, 204), FADE = 0.3, DISC = Color3.fromRGB(228, 228, 224), LIGHT = 0.5 }
function Plan.iconCentre(headTop: Vector3): Vector3
	return headTop + Vector3.new(0, Plan.ICON.GAP + Plan.ICON.SIZE / 2, 0)
end
Plan.ACTION_SOUND_RANGE = 20
Plan.ACTION_VOLUME = 0.45 -- "quietly with action"
-- action slots (server seconds). The Egg Shop pair shares one 27 s cycle, half a cycle apart (13.5 s apart; an action
-- lasts at most 5 s), so they can never overlap; the Garden Stall runs its own 25 s cycle.
-- M15 PB SK2 (RC7 C5 / S5, lead's call R15-40 b): Santa's HO HO HO (v3, 4.2 s) on the Egg Shop's 27 s cycle at 6.75,
-- between the Standard (0) and the Premium (13.5), so it never plays at once with either. Figures without an `action`
-- clip (v1 / v2 Santa) never use the slot.
Plan.ACTION = {
	standard = { period = 27, offset = 0 },
	premium = { period = 27, offset = 13.5 },
	garden = { period = 25, offset = 7 },
	santa = { period = 27, offset = 6.75 },
}
Plan.ACTION_MAX = 5
Plan.EGG_SHOP = { "standard", "premium" }
-- the v1 figure a character wears when its own art is missing (M13P2 B51: the Garden Stall wears the Standard figure)
Plan.V1_FIGURE = { garden = "standard" }
Plan.SOUND = { standard = "char_pip", premium = "char_ting", garden = "char_plip" }
Plan.SHRUG_SOUND = "char_shrug"

-- the sound cues a character uses (nil = none). legacy = the v1 figure exactly as today (Santa's bells and sold chime
-- only; the vendors had none)
function Plan.soundsFor(id: string, legacy: boolean): { [string]: string }
	if id == "santa" then
		-- M15 PB SK2 (R15-40 b): the HO HO HO action rings `santa_bells` (no voice file exists or is made)
		return if legacy then { greet = "santa_bells", thanks = "santa_sold" }
			else { greet = "santa_bells", thanks = "santa_sold", shrug = Plan.SHRUG_SOUND, action = "santa_bells" }
	end
	if legacy then
		return {}
	end
	local s = Plan.SOUND[id]
	return { thanks = s, action = s, shrug = Plan.SHRUG_SOUND } :: any
end

-- which figure: has(what, figureId) answers "v2motion" / "v2asset" / "v1motion" / "v1asset". Returns
-- { kind = "v2" | "v1" | "standin", figure = id, motion = bool }. v2 needs BOTH its art and its motion module; else the
-- v1 figure as today (the Garden Stall: the Standard figure), else the stand-in.
-- M15 PB SK1: a first tier "v3" (has "v3motion" / "v3asset": the v3 vendor kit, Assets.CharactersV3); without BOTH
-- the choice is exactly today's (v2, v1, stand-in).
function Plan.choose(id: string, has: (string, string) -> boolean): { kind: string, figure: string, motion: boolean }
	if has("v3motion", id) and has("v3asset", id) then
		return { kind = "v3", figure = id, motion = true }
	end
	if has("v2motion", id) and has("v2asset", id) then
		return { kind = "v2", figure = id, motion = true }
	end
	local fig = Plan.V1_FIGURE[id] or id
	if has("v1asset", fig) then
		return { kind = "v1", figure = fig, motion = has("v1motion", fig) }
	end
	return { kind = "standin", figure = fig, motion = false }
end

-- the clip that answers `name` in `clips` (or its alias), nil when neither exists
function Plan.clipFor(clips: any, name: string, alias: { [string]: string }?): string?
	if type(clips) ~= "table" then
		return nil
	end
	if clips[name] then
		return name
	end
	local a = alias and alias[name]
	if a and clips[a] then
		return a
	end
	return nil
end

-- a new st (per character, per client)
function Plan.newState(now: number, phase: number?): any
	return { one = nil, armed = true, idleT0 = now - (phase or 0), skipSlot = nil, hold = nil }
end

-- ask for one-shot `name` at `now`: (started, why) with why = "started" | "missing" | "playing" | "busy".
-- legacy (the v1 figures, exactly as before Part 5): a new one-shot always replaced the playing one (base Santa.playClip)
function Plan.request(st: any, name: string, now: number, clips: any, alias: { [string]: string }?, legacy: boolean?): (boolean, string)
	local clip = Plan.clipFor(clips, name, alias)
	if not clip then
		return false, "missing"
	end
	local one = st.one
	if one and now - one.t0 < one.dur and not legacy then
		if one.kind == name then
			return false, "playing"
		end
		if (Plan.PRIORITY[name] or 0) <= (Plan.PRIORITY[one.kind] or 0) then
			return false, "busy"
		end
	end
	st.one = { kind = name, clip = clip, t0 = now, dur = clips[clip].duration or 0 }
	return true, "started"
end

-- M15 PB SK2 fix round 1 (R15-54): what a NEW one-shot `name` does at `now` (non-legacy figures; CharacterMotion.trigger
-- asks this before the carry gate). `pendingKind` = a one-shot already deferred by a carry window (or nil).
--   "start"            it may start (then the carry gate decides: wait or snap, exactly as before)
--   "playing"          the same one-shot plays already (no restart, no second sound)
--   "drop"             it loses: a running one-shot of equal or higher priority, or a deferred one of higher priority
--                      (its sound does not play)
--   "queue", seconds   a shrug arriving during a thanks that ends within QUEUE_MAX: it plays (sound and icon with it)
--                      when the thanks ends
-- So: thanks takes over a shrug or a greet; a refusal during the thanks shrugs after it (or not at all when the thanks
-- has more than 1.5 s left: Santa's 3 s gift); a deferred clip is replaced only by an equal or higher one.
function Plan.decide(st: any, name: string, now: number, pendingKind: string?): (string, number?)
	local pn = Plan.PRIORITY[name] or 0
	if pendingKind and pn < (Plan.PRIORITY[pendingKind] or 0) then
		return "drop", nil
	end
	local one = st.one
	if one and now - one.t0 < one.dur then
		if one.kind == name then
			return "playing", nil
		end
		if pn > (Plan.PRIORITY[one.kind] or 0) then
			return "start", nil
		end
		if name == "shrug" and one.kind == "thanks" then
			local left = one.dur - (now - one.t0)
			if left <= Plan.QUEUE_MAX then
				return "queue", left
			end
		end
		return "drop", nil
	end
	return "start", nil
end

-- the action slot at server time T: (slot index, seconds into the slot) or nil for a character without one
function Plan.actionSlot(id: string, T: number): (number?, number?)
	local a = Plan.ACTION[id]
	if not a then
		return nil, nil
	end
	local k = math.floor((T - a.offset) / a.period)
	return k, T - a.offset - k * a.period
end

-- M15 PB SK1, ruling R15-23 (carry windows): a clip may say when a piece is CARRIED (in a hand / on the pan):
-- clip.carry = { { piece = "Egg", t0 = 0.55, t1 = 1.65 }, ... } (also accepted: { "Egg", t0, t1 }). A blend between two
-- clips moves every piece on its own path, so a carried piece would fly away from the hand. Rule: a new clip that
-- arrives while a window of the running clip is active (t0 <= t < t1) WAITS until the window ends when that is at most
-- CARRY_WAIT seconds away; otherwise it starts at once and the carried pieces SNAP to their new place (no blend).
-- A clip without carry data: always "go" (exactly as before).
-- Round 2 (VN1's data adds `by`, the holder): only a piece IN A HAND (by = a Plan.HANDS piece, or no `by`) is waited
-- for; a piece resting on a prop (the egg on the scale's pan, by = "Pan") snaps at once: waiting for the pan window
-- would only end with the egg back in her hand, and a snap from the pan reads better than one from her hand (SK1's
-- choice, docs/m15/SK1_stall_refit_clearance.md "Phase 2").
Plan.CARRY_WAIT = 1.2
Plan.HANDS = { ForeR = true, ForeL = true }

function Plan.carryWindows(clip: any): { { piece: string, t0: number, t1: number, by: string? } }
	local out = {}
	local list = type(clip) == "table" and clip.carry
	for _, w in (type(list) == "table" and list) or {} do
		if type(w) == "table" then
			local piece = w.piece or w[1]
			local t0, t1 = tonumber(w.t0 or w[2]), tonumber(w.t1 or w[3])
			if type(piece) == "string" and t0 and t1 and t1 > t0 then
				table.insert(out, { piece = piece, t0 = t0, t1 = t1, by = if type(w.by) == "string" then w.by else nil })
			end
		end
	end
	return out
end

-- the gate for a new clip while `clip` runs at time t: "go" | ("wait", seconds) | ("snap", {[piece] = true})
-- M15 PB SK2 (the integration's first check): a HAND window decides even when a prop window is active at the same time.
-- The gardener's pour holds `Can by ForeR 0.66-1.84` AND `Drops by Body 0.90-1.76`: before this, the Drops window
-- (a prop) made every cut inside 0.90-1.76 snap at once, so her hand window never reached the game there and a cut
-- swept her hand through the bud (RC6 S3). Now: any active hand window with at most maxWait left = wait until the
-- LAST active hand window ends (the prop windows that are over by then need nothing); else snap every active piece.
-- Windows that never overlap (the Standard's egg: hand, pan, hand) behave exactly as before.
function Plan.carryGate(clip: any, t: number?, maxWait: number?): (string, any)
	if type(t) ~= "number" then
		return "go", nil
	end
	local handRem, pieces, any, hand = 0, {}, false, false
	for _, w in Plan.carryWindows(clip) do
		if t >= w.t0 and t < w.t1 then
			pieces[w.piece] = true
			any = true
			if w.by == nil or Plan.HANDS[w.by] then
				hand = true
				handRem = math.max(handRem, w.t1 - t)
			end
		end
	end
	if not any then
		return "go", nil
	end
	-- (+ 1e-9, RD1 note 3: in doubles 3.95 - 2.75 = 1.2000000000000002, so the Standard's 1.2 s window would snap at
	-- exactly its first instant instead of waiting)
	if hand and handRem <= (maxWait or Plan.CARRY_WAIT) + 1e-9 then
		return "wait", handRem
	end
	return "snap", pieces
end

-- M15 PB SK1 (lead's ruling on VN1's request, round 2): `busy` windows of the idle ({ { t0, t1 } } or
-- { { piece, t0, t1 } }): a one-shot or an action that ENDS while the server-clock idle is inside one holds the REST pose
-- (kind "rest") until the window ends, instead of blending into the middle of the fidget. No busy data = as before.
function Plan.busyWindows(list: any): { { t0: number, t1: number } }
	local out = {}
	for _, w in (type(list) == "table" and list) or {} do
		if type(w) == "table" then
			local t0, t1 = tonumber(w.t0 or w[2] or w[1]), tonumber(w.t1 or w[3] or w[2])
			if type(w[1]) == "number" then
				t0, t1 = tonumber(w[1]), tonumber(w[2])
			end
			if t0 and t1 and t1 > t0 then
				table.insert(out, { t0 = t0, t1 = t1 })
			end
		end
	end
	return out
end

-- what to pose now: (clip name or nil = rest, t, kind, slot). opts = { id, still, legacy, phase, carryClip, carryT }.
-- legacy (v1, exactly as today): idle on the local clock restarted at rest after a one-shot, no action.
-- carryClip / carryT (R15-23): the clip running now (not an action) and its time: an action slot that opens while it
-- carries a piece starts up to CARRY_WAIT later (st.gateSlot / gateDelay), or at once with st.snapNext = the pieces
-- to snap; without carry data nothing changes. opts.busy (round 2): the idle's busy windows (Plan.busyWindows).
local current0
function Plan.current(st: any, now: number, T: number, clips: any, opts: any): (string?, number, string, number?)
	local c, t, kind, slot = current0(st, now, T, clips, opts)
	if kind == "idle" and not opts.legacy and opts.busy then
		local busy = Plan.busyWindows(opts.busy)
		if #busy > 0 then
			local inBusy = false
			for _, w in busy do
				if t >= w.t0 and t < w.t1 then
					inBusy = true
				end
			end
			if st.busyHold then
				if not inBusy then
					st.busyHold = nil
				end
			elseif inBusy and st.prevKind ~= nil and st.prevKind ~= "idle" and st.prevKind ~= "hold" and st.prevKind ~= "rest" then
				st.busyHold = true -- a one-shot / the action just ended inside the fidget: rest until the window ends
			end
			if st.busyHold then
				st.prevKind = "busyRest"
				return c, 0, "rest", nil
			end
		end
	end
	st.prevKind = kind
	return c, t, kind, slot
end
current0 = function(st: any, now: number, T: number, clips: any, opts: any): (string?, number, string, number?)
	if st.hold then
		return st.hold.clip, st.hold.t, "hold", nil
	end
	if opts.still or type(clips) ~= "table" then
		return if type(clips) == "table" and clips.idle then "idle" else nil, 0, "rest", nil
	end
	local k, tIn
	local act = not opts.legacy and clips.action
	if act then
		k, tIn = Plan.actionSlot(opts.id, T)
	end
	local delay = if k ~= nil and st.gateSlot == k then st.gateDelay or 0 else 0
	local inSlot = k ~= nil and tIn ~= nil and tIn < (act.duration or 0) + delay
	local one = st.one
	if one then
		if now - one.t0 < one.dur then
			if inSlot then
				st.skipSlot = k -- a local one-shot cut this slot: it is not resumed
			end
			return one.clip, now - one.t0, one.kind, nil
		end
		st.one = nil
		if opts.legacy then
			st.idleT0 = now -- v1: a one-shot ends at rest, idle restarts from its rest pose
		end
	end
	if inSlot and st.skipSlot ~= k then
		if st.gateSlot ~= k then
			-- R15-23: decided once per slot, on its first frame
			st.gateSlot = k
			local g, x = Plan.carryGate(opts.carryClip, opts.carryT, Plan.CARRY_WAIT)
			st.gateDelay = if g == "wait" then x else 0
			if g == "snap" then
				st.snapNext = x
			end
			delay = st.gateDelay
		end
		if (tIn :: number) >= delay then
			return "action", (tIn :: number) - delay, "action", k
		end
	end
	local idle = clips.idle
	if not idle then
		return nil, 0, "rest", nil
	end
	local dur = idle.duration or 1
	local t = if opts.legacy then (now - st.idleT0) % dur else (T + (opts.phase or 0)) % dur
	return "idle", t, "idle", nil
end

-- greet once inside `inR`, again only after the character was farther than `rearm` (as today)
function Plan.greetCheck(st: any, dist: number, inR: number, rearm: number): boolean
	if st.armed ~= false and dist <= inR then
		st.armed = false
		return true
	elseif dist > rearm then
		st.armed = true
	end
	return false
end

-- the blend weight 0..1 (smoothstep) `since` seconds after a clip switch
function Plan.blendWeight(since: number): number
	local u = math.clamp(since / Plan.BLEND, 0, 1)
	return u * u * (3 - 2 * u)
end

-- the head's target yaw (degrees) for a point at (x, z) in the figure's own frame (front = -Z), flat distance `dist`
function Plan.headTarget(x: number, z: number, dist: number): number
	if dist > Plan.HEAD.RANGE or (x == 0 and z == 0) then
		return 0
	end
	local deg = math.deg(math.atan2(-x, -z))
	return math.clamp(deg, -Plan.HEAD.MAX_DEG, Plan.HEAD.MAX_DEG)
end

-- eased step from cur toward target over dt seconds (never overshoots)
function Plan.easeToward(cur: number, target: number, dt: number): number
	local k = 1 - math.exp(-Plan.HEAD.RATE * math.max(0, dt))
	return cur + (target - cur) * k
end

-- the head-turn WEIGHT (director's rule, round 2): while any one-shot plays (greet, thanks, shrug, action, a debug
-- hold) it eases to 0, afterwards back to 1; the applied yaw = eased target yaw * weight. Held props keyed for an
-- unturned head (the premium top hat in `thanks`) stay in the hand.
function Plan.headWeight(w: number, oneShot: boolean, dt: number): number
	return Plan.easeToward(w, if oneShot then 0 else 1, dt)
end

-- a repeated tap must not restart the shrug (nor its sound / icon) while it plays: true when a new shrug may react
-- (`last` = when the last one reacted, `dur` = the shrug clip's length, or the icon's time without a clip)
function Plan.shrugAllowed(last: number?, now: number, dur: number?): boolean
	return last == nil or now - last >= (dur or Plan.ICON_SECONDS)
end

-- the seller of a purchase / refusal is captured when the request is SENT: ticket(vendor, fire) returns
-- { purchase = fn(), refused = fn(code) } that always report that vendor (the panel may show another seller by the
-- time the reply comes back)
function Plan.ticket(vendor: string?, fire: (string?, string, string?) -> ()): any
	local who = vendor
	return {
		vendor = who,
		purchase = function()
			fire(who, "purchase", nil)
		end,
		refused = function(code: any)
			if code == "not_enough_coins" then
				fire(who, "refused", "coins")
			elseif code == "not_enough_gems" then
				fire(who, "refused", "gems")
			end
		end,
	}
end

-- Santa's sale check (r3, QA Q6 MINOR): `seen` = the Christmas egg uids already known, nil = no state seen yet. The
-- FIRST state is only a baseline (a player who joins with Christmas eggs gets no gift); afterwards an uid not seen
-- before is a purchase. Returns (seen, fresh).
function Plan.freshUids(seen: { [string]: boolean }?, uids: { [string]: boolean }): ({ [string]: boolean }, boolean)
	if seen == nil then
		return table.clone(uids), false
	end
	local fresh = false
	for u in uids do
		if not seen[u] then
			seen[u] = true
			fresh = true
		end
	end
	return seen, fresh
end

-- median and worst of a list of seconds, in ms
function Plan.costStats(samples: { number }): { median: number, worst: number, n: number }
	local s = table.clone(samples)
	table.sort(s)
	local n = #s
	if n == 0 then
		return { median = 0, worst = 0, n = 0 }
	end
	local med = if n % 2 == 1 then s[(n + 1) // 2] else (s[n // 2] + s[n // 2 + 1]) / 2
	return { median = med * 1000, worst = s[n] * 1000, n = n }
end

-- true when a clip's keys give each piece's ABSOLUTE pivot position (the Santa corner convention) rather than the offset
-- from rest (the shopkeepers convention): every first key's pos equals the piece's pivot and some pivot is not 0
function Plan.isAbsoluteKeys(tracks: any, pieces: any): boolean
	local any = false
	for name, keys in tracks do
		local piece = pieces[name]
		local k = keys[1]
		if not (piece and k) then
			return false
		end
		local p = piece.pivot
		for i = 1, 3 do
			if math.abs(k.pos[i] - p[i]) > 1e-4 then
				return false
			end
			if math.abs(p[i]) > 1e-4 then
				any = true
			end
		end
	end
	return any
end

-- the same tracks in the absolute convention (pos = pivot + offset); keys are copied
function Plan.toAbsolute(tracks: any, pieces: any): any
	local out = {}
	for name, keys in tracks do
		local p = (pieces[name] and pieces[name].pivot) or { 0, 0, 0 }
		local list = {}
		for i, k in keys do
			local c = table.clone(k)
			c.pos = { p[1] + k.pos[1], p[2] + k.pos[2], p[3] + k.pos[3] }
			list[i] = c
		end
		out[name] = list
	end
	return out
end

-- FIXTURE (tests and the Studio debug hook only): a copy of a v1 motion table {order, pieces, clips} with the clips
-- `thanks`, `shrug` and (unless noAction) `action` made from simple whole-arm and head keys on Body / Head / ArmR /
-- ArmL. Each starts and ends at rest (all offsets 0). Clips the data already has are kept.
local function key(t: number, rot: { number }, pos: { number }?): any
	return { t = t, pos = pos or { 0, 0, 0 }, rotDeg = rot, scale = { 1, 1, 1 }, ease = "sine_inout", fade = 0 }
end
local function track(list: { any }): { any }
	local out = {}
	for i, r in list do
		out[i] = key(r[1], { r[2], r[3], r[4] }, r[5])
	end
	return out
end
function Plan.fixtureClips(data: any, noAction: boolean?): any
	local out = { order = data.order, pieces = data.pieces, clips = table.clone(data.clips), fixture = true }
	local has = {}
	for _, n in data.order do
		has[n] = true
	end
	local function clip(dur: number, tracks: { [string]: any }): any
		local t = {}
		for name, list in tracks do
			if has[name] then
				t[name] = track(list)
			end
		end
		return { duration = dur, loop = false, tracks = t }
	end
	-- thanks (1.2 s): a little two-arm lift and a nod
	out.clips.thanks = out.clips.thanks or clip(1.2, {
		ArmR = { { 0, 0, 0, 0 }, { 0.35, -35, 0, 25 }, { 0.6, -20, 0, 15 }, { 0.85, -35, 0, 25 }, { 1.2, 0, 0, 0 } },
		ArmL = { { 0, 0, 0, 0 }, { 0.35, -35, 0, -25 }, { 0.6, -20, 0, -15 }, { 0.85, -35, 0, -25 }, { 1.2, 0, 0, 0 } },
		Head = { { 0, 0, 0, 0 }, { 0.4, 12, 0, 0 }, { 0.8, 0, 0, 0 }, { 1.2, 0, 0, 0 } },
		Body = { { 0, 0, 0, 0, { 0, 0, 0 } }, { 0.3, 0, 0, 0, { 0, 0.12, 0 } }, { 0.6, 0, 0, 0, { 0, 0, 0 } }, { 1.2, 0, 0, 0, { 0, 0, 0 } } },
	})
	-- shrug (1.4 s): both arms out, head tilt, back
	out.clips.shrug = out.clips.shrug or clip(1.4, {
		ArmR = { { 0, 0, 0, 0 }, { 0.4, -15, 0, 55 }, { 0.95, -15, 0, 55 }, { 1.4, 0, 0, 0 } },
		ArmL = { { 0, 0, 0, 0 }, { 0.4, -15, 0, -55 }, { 0.95, -15, 0, -55 }, { 1.4, 0, 0, 0 } },
		Head = { { 0, 0, 0, 0 }, { 0.4, 0, 0, 14 }, { 0.95, 0, 0, 14 }, { 1.4, 0, 0, 0 } },
	})
	if not noAction then
		-- action (4 s): the right arm lifts forward and holds, the head looks at it, back
		out.clips.action = out.clips.action or clip(4, {
			ArmR = { { 0, 0, 0, 0 }, { 0.8, -80, 0, 10 }, { 1.6, -95, 0, 10 }, { 2.4, -80, 0, 10 }, { 3.2, -80, 0, 10 }, { 4, 0, 0, 0 } },
			Head = { { 0, 0, 0, 0 }, { 0.8, 8, -18, 0 }, { 2.0, 12, -18, 0 }, { 2.4, 4, -18, 0 }, { 3.2, 8, -18, 0 }, { 4, 0, 0, 0 } },
		})
	end
	return out
end

return Plan
