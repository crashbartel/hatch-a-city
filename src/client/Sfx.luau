--!nonstrict
-- Sfx (W3): client-only sound cues for the egg pass. Contract: docs/EGG_PASS.md; design: docs/FX_SFX.md.
--
--   Sfx.init({ reducedMotion = function(): boolean, volume = number | function(): number })
--   Sfx.play(name, opts: { at = CFrame | BasePart | Model | Vector3, step = 1..3, rarity = string, volume = number }?)
--   Sfx.setVolume(v)   Sfx.stopAll()   Sfx._stats()
--
-- Names: egg_ready_pulse, cradle_wake, crack_light (opts.step 1..3 = one tick, rising; no step = three rising ticks),
-- hatch_pop, building_land, chime_common, chime_uncommon, flourish_rare, star_pop, wish_claim, maple_lane, ui_tap,
-- plus the alias rarity_ring (opts.rarity picks chime_common / chime_uncommon / flourish_rare).
-- Themes pass (T7, docs/SIGNATURES.md): signature_mythic (5-note rise, top note at 0.6 s + a soft thump) and
-- signature_celestial (8-note rise, top note at 2.0 s + thump + a high glint, whole cue < 3 s), built from the same
-- four verified sources; Signature starts them so the top note lands on the crown. Legendary / Mythic / Celestial
-- rarity chimes use flourish_rare. A cue may list `also` = other cues started with it (their own voices).
-- Suburban pass (worker 10): place_settle (soft tap, every place / move), place_first (opts.rarity -> a 1 / 2 / 4-note
-- rise; also callable as place_first_<rarity>). No new sources.
-- Free-build pass (worker 21): signature_<theme>_<mythic|celestial> for the 12 theme signatures (same four sources,
-- top note at 0.6 / 2.0 s, theme layers: glint, thump, boot ticks, drum, steam hiss, low brass). Sfx.has(name).
--
-- No uploads: built-in client sounds (rbxasset://sounds/..., verified present) and the UI pack's click / hover
-- ids, re-pitched with PlaybackSpeed into a major-pentatonic arpeggio for the chimes. Every source is probed once
-- (IsLoaded + TimeLength > 0); a failed source falls through to the next candidate and finally to silence.
-- One voice per name (a new call restarts it), every cue's volume <= 0.5 x master. 2D voices live in one runtime
-- SoundGroup in SoundService; positioned voices (opts.at, other players' hatches) sit on Attachments in Terrain with
-- InverseTapered roll-off to 60 studs, use the same SoundGroup, and are skipped beyond 60 studs from the camera.
-- Client only, never in Edit mode. Non-yielding, never errors outward. Nothing in the game depends on sound alone.

local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local Workspace = game:GetService("Workspace")
local ContentProvider = game:GetService("ContentProvider")

local Sfx = {}

local MAX_CUE_VOLUME = 0.5
local HEAR_DISTANCE = 60
local PROBE_TIMEOUT = 3

local PACK_CLICK = "rbxassetid://105046954738586" -- UI pack Shared/Sfx "Click" (0.50 s; IsLoaded verified in Play 2026-11-12)
local PACK_HOVER = "rbxassetid://107511012621133" -- UI pack Shared/Sfx "Hover" (0.23 s; IsLoaded verified in Play 2026-11-12)
local JUMP_LAND = "rbxasset://sounds/action_jump_land.mp3" -- built-in character sound (0.26 s; verified)
local FOOTSTEPS = "rbxasset://sounds/action_footsteps_plastic.mp3" -- built-in character sound (2.48 s, cut short; verified)

-- Candidate sources per timbre, first that loads wins. Integration (2026-11-12): this Studio build ships only 11 files
-- in content/sounds; electronicpingshort.wav, button.wav, clickfast.wav, snap.wav and swoosh.wav do NOT exist (probing
-- them only printed "Asset is not approved" warnings), so every candidate below is a file or id verified in Play.
local SOURCES = {
	ping = { PACK_CLICK, PACK_HOVER },
	tick = { PACK_HOVER, PACK_CLICK },
	pop = { JUMP_LAND, PACK_CLICK },
	thud = { JUMP_LAND, PACK_CLICK },
	rustle = { FOOTSTEPS, PACK_HOVER },
	tap = { PACK_CLICK, PACK_HOVER },
}

local function semi(s: number): number
	return 2 ^ (s / 12)
end

-- note = { t = start offset (s), speed = PlaybackSpeed, vol = volume before master }; len = cut after this many seconds
-- Pitches are major pentatonic steps above the source pitch: 0, 2, 4, 7, 9, 12 semitones.
local CUES = {
	egg_ready_pulse = { src = "ping", notes = { { t = 0, speed = semi(7), vol = 0.18 }, { t = 0.12, speed = semi(12), vol = 0.14 } } },
	cradle_wake = { src = "rustle", motion = true, len = 0.35, notes = { { t = 0, speed = 1.2, vol = 0.2 } } },
	crack_light = { src = "tick", motion = true, notes = {} }, -- built per call from opts.step
	hatch_pop = { src = "pop", notes = { { t = 0, speed = 1.0, vol = 0.4 } } },
	building_land = { src = "thud", notes = { { t = 0, speed = 1.1, vol = 0.35 } } },
	chime_common = { src = "ping", notes = { { t = 0, speed = semi(4), vol = 0.35 } } },
	chime_uncommon = { src = "ping", notes = { { t = 0, speed = 1.0, vol = 0.35 }, { t = 0.16, speed = semi(7), vol = 0.38 } } },
	flourish_rare = { src = "ping", notes = { -- 5-note rising flourish, last note at 0.6 s, whole cue < 1.2 s
		{ t = 0, speed = 1.0, vol = 0.32 },
		{ t = 0.13, speed = semi(2), vol = 0.34 },
		{ t = 0.26, speed = semi(4), vol = 0.36 },
		{ t = 0.39, speed = semi(7), vol = 0.4 },
		{ t = 0.6, speed = semi(12), vol = 0.45 },
	} },
	star_pop = { src = "ping", notes = { { t = 0, speed = semi(9), vol = 0.25 } } },
	wish_claim = { src = "ping", notes = { { t = 0, speed = semi(4), vol = 0.3 }, { t = 0.1, speed = semi(9), vol = 0.3 } } },
	maple_lane = { src = "ping", notes = {
		{ t = 0, speed = 1.0, vol = 0.32 },
		{ t = 0.15, speed = semi(4), vol = 0.34 },
		{ t = 0.3, speed = semi(7), vol = 0.36 },
		{ t = 0.5, speed = semi(12), vol = 0.4 },
	} },
	ui_tap = { src = "tap", notes = { { t = 0, speed = 1.0, vol = 0.25 } } },
	-- signature placement moments (T7): a pentatonic rise on the ping whose top note lands on the crown burst
	signature_mythic = { src = "ping", notes = {
		{ t = 0, speed = 1.0, vol = 0.3 },
		{ t = 0.12, speed = semi(4), vol = 0.32 },
		{ t = 0.24, speed = semi(7), vol = 0.34 },
		{ t = 0.36, speed = semi(12), vol = 0.37 },
		{ t = 0.6, speed = semi(16), vol = 0.42 },
	}, also = { { t = 0.6, cue = "signature_thump" } } },
	signature_celestial = { src = "ping", notes = { -- 8 notes over 2.0 s, top at 2.0 s; with the tail < 3 s
		{ t = 0, speed = 1.0, vol = 0.26 },
		{ t = 0.3, speed = semi(2), vol = 0.28 },
		{ t = 0.6, speed = semi(4), vol = 0.3 },
		{ t = 0.9, speed = semi(7), vol = 0.32 },
		{ t = 1.2, speed = semi(9), vol = 0.34 },
		{ t = 1.5, speed = semi(12), vol = 0.37 },
		{ t = 1.75, speed = semi(14), vol = 0.4 },
		{ t = 2.0, speed = semi(19), vol = 0.45 },
	}, also = { { t = 2.0, cue = "signature_thump" }, { t = 2.15, cue = "signature_glint" } } },
	-- Suburban pass (worker 10): placement feedback from the same verified sources
	place_settle = { src = "thud", notes = { { t = 0, speed = 1.25, vol = 0.16 } } }, -- every place / move: a soft tap
	place_first_common = { src = "ping", notes = { { t = 0, speed = semi(7), vol = 0.28 } } },
	place_first_rare = { src = "ping", notes = { { t = 0, speed = semi(4), vol = 0.3 }, { t = 0.12, speed = semi(9), vol = 0.32 } } },
	place_first_legendary = { src = "ping", notes = {
		{ t = 0, speed = 1.0, vol = 0.3 },
		{ t = 0.12, speed = semi(4), vol = 0.32 },
		{ t = 0.24, speed = semi(7), vol = 0.35 },
		{ t = 0.42, speed = semi(12), vol = 0.4 },
	}, also = { { t = 0.42, cue = "signature_thump" } } },
	signature_thump = { src = "thud", notes = { { t = 0, speed = 0.85, vol = 0.3 } } }, -- soft low landing under the crown
	signature_glint = { src = "tick", notes = { { t = 0, speed = semi(12), vol = 0.18 }, { t = 0.12, speed = semi(19), vol = 0.16 } } },
}
-- Free-build pass (worker 21): the 12 theme signature cues "signature_<theme>_<mythic|celestial>", built from the SAME
-- four verified sources (pack Click = ping, pack Hover = tick, action_jump_land = thud, footsteps = rustle). The top note
-- lands where the generic cues put it (Mythic 0.6 s, Celestial 2.0 s; Signature.SOUND_LEAD), so the crown sync is
-- unchanged. Per theme: melody source, pentatonic-ish steps (top <= +19 semitones = PlaybackSpeed 3.0, the old maximum),
-- base pitch, and layers on their own voices (thump, glint, boot ticks, drum, steam, low brass).
do
	local THEME_SOUND = {
		contemporary = { src = "ping", steps = { 0, 4, 7, 11, 14, 16, 19 }, base = 0, layers = { "glint" } }, -- clean maj9
		cyberpunk = { src = "tick", steps = { 0, 3, 7, 10, 12, 15, 19 }, base = 0, layers = { "boot", "thump" } }, -- boot-up
		victorian = { src = "ping", steps = { 0, 4, 7, 9, 12, 14, 17 }, base = 2, layers = { "glint" } }, -- music box
		artdeco = { src = "ping", steps = { 0, 5, 7, 12, 17, 19 }, base = 0, layers = { "brass", "thump" } }, -- fanfare
		medieval = { src = "ping", steps = { 0, 2, 5, 7, 12, 14, 17 }, base = -3, layers = { "drum" } }, -- bell + drum
		japanese = { src = "ping", steps = { 0, 2, 5, 7, 9, 12, 14 }, base = 0, layers = { "glint" }, slow = true }, -- yo scale
		industrial = { src = "ping", steps = { 0, 3, 5, 7, 10, 12 }, base = -5, layers = { "steam", "thump" } }, -- low + hiss
	}
	-- layer cues (own voices, started with the melody; `top` = at the top note, `t0` = at the cue start)
	CUES.sig_layer_boot = { src = "tick", notes = { -- three soft low ticks, 0.16 s apart (a boot-up, not a strobe)
		{ t = 0, speed = semi(-7), vol = 0.16 }, { t = 0.16, speed = semi(-5), vol = 0.18 }, { t = 0.32, speed = semi(-2), vol = 0.2 },
	} }
	CUES.sig_layer_drum = { src = "thud", notes = { { t = 0, speed = 0.8, vol = 0.24 }, { t = 0.3, speed = 0.8, vol = 0.22 } } }
	CUES.sig_layer_steam = { src = "rustle", len = 0.4, notes = { { t = 0, speed = 1.7, vol = 0.18 } } } -- a short soft hiss
	CUES.sig_layer_brass = { src = "ping", notes = { { t = 0, speed = semi(-12), vol = 0.28 } } } -- the low octave under the top
	local LAYER_AT = { -- layer -> { cue, offset from the top note (negative = before) or "start" }
		glint = { "signature_glint", 0.15 },
		thump = { "signature_thump", 0 },
		boot = { "sig_layer_boot", "start" },
		drum = { "sig_layer_drum", -0.3 },
		steam = { "sig_layer_steam", 0.05 },
		brass = { "sig_layer_brass", 0 },
	}
	for theme, s in THEME_SOUND do
		for _, tier in { "mythic", "celestial" } do
			local top = if tier == "celestial" then 2.0 else 0.6
			local n = if tier == "celestial" then (if s.slow then 6 else 8) else (if s.slow then 4 else 5)
			local notes = {}
			for i = 1, n do
				-- even steps up to the top note; the last note is the scale's top, the others walk up the rest of the scale
				local idx = if i == n then #s.steps else 1 + math.floor((i - 1) * (#s.steps - 2) / math.max(n - 2, 1) + 0.5)
				local step = s.steps[math.clamp(idx, 1, #s.steps)]
				local t = if n > 1 then top * (i - 1) / (n - 1) else top
				table.insert(notes, { t = t, speed = semi(s.base + step), vol = 0.26 + 0.18 * (i - 1) / math.max(n - 1, 1) })
			end
			local also = {}
			for _, l in s.layers do
				local spec = LAYER_AT[l]
				if spec then
					local at = if spec[2] == "start" then 0 else math.max(0, top + spec[2])
					table.insert(also, { t = at, cue = spec[1] })
				end
			end
			CUES["signature_" .. theme .. "_" .. tier] = { src = s.src, notes = notes, also = also }
		end
	end
end

-- M10 hatch audio (A07): ORIGINAL synthesised files (tools/synth_sfx.py -> art/audio/hatch_v1, installed by
-- tools/install_content.py to content/HAC/audio/hatch_v1). Each file is its own source, played once at speed 1.
-- `fallback` = the older cue played instead while the file does not load (probe failed), so nothing goes silent.
-- The file cue `hatch_pop` replaces the old cue of that name; the old one stays as `hatch_pop_old` (its fallback).
-- DRAFT motifs: hatch_sting_mythic, hatch_sting_celestial (not called yet). Sfx.stop(name) cuts one cue (A06: the
-- Legendary build-up on a skip / interruption).
local HATCH_V1_NAMES = {} -- M10 (A31): their voices are made at init (Sfx.init), not at the session's first hatch
do
	local HATCH_EXT = ".wav" -- the lead tested that rbxasset:// loads the .wav set in Studio (ruling R-H8)
	CUES.hatch_pop_old = CUES.hatch_pop
	local HATCH_V1 = { -- name = { volume, fallback cue, motion-only (skipped in reduced motion) }
		hatch_tap_1 = { 0.22, "crack_light", true },
		hatch_tap_2 = { 0.22, "crack_light", true },
		hatch_tap_3 = { 0.22, "crack_light", true },
		hatch_crack_1 = { 0.3, "crack_light", true },
		hatch_crack_2 = { 0.32, "crack_light", true },
		hatch_crack_3 = { 0.34, "crack_light", true },
		hatch_pop = { 0.4, "hatch_pop_old", false },
		hatch_hush = { 0.25, nil, false },
		hatch_reveal_common = { 0.35, "chime_common", false },
		hatch_buildup_legendary = { 0.35, nil, false },
		hatch_sting_legendary = { 0.45, "flourish_rare", false },
		hatch_sting_mythic = { 0.45, "flourish_rare", false },
		hatch_sting_celestial = { 0.45, "flourish_rare", false },
	}
	for name, spec in HATCH_V1 do
		SOURCES[name] = { "rbxasset://HAC/audio/hatch_v1/" .. name .. HATCH_EXT }
		CUES[name] = { src = name, motion = spec[3], fallback = spec[2], notes = { { t = 0, speed = 1, vol = spec[1] } } }
		table.insert(HATCH_V1_NAMES, name)
	end
end

-- M11 hatch audio v2 (B04): ORIGINAL synthesised files (tools/synth_sfx_v2.py -> art/audio/hatch_v2, installed by
-- tools/install_content.py to content/HAC/audio/hatch_v2). Same rules as HATCH_V1: one file per cue, speed 1, the
-- `fallback` cue plays while the file does not load, `motion` cues are dropped under "Less motion" (the stings and
-- pops still play once). Hit points (ms from the cue's start): hatch_sting_mythic 625 (start it at the slam, 1.825),
-- hatch_sting_celestial 1610 (start at 2.60 -> touchdown 4.21); build-ups end on a clean cut at their file end.
-- star_linger is a seamless 2.5 s loop (`loop = true`): Sfx.stop("star_linger") ends it.
do
	local HATCH_V2 = { -- name = { volume, fallback cue, motion-only, loop }
		hatch_buildup_mythic = { 0.35, "hatch_buildup_legendary", true },
		hatch_false_pop = { 0.35, "hatch_pop", true },
		hatch_slam = { 0.4, "building_land", true },
		window_wave = { 0.3, "maple_lane", true },
		hatch_land_heavy = { 0.4, "building_land", false },
		hatch_buildup_celestial = { 0.35, "hatch_buildup_legendary", true },
		star_tick_1 = { 0.25, "star_pop", true },
		star_tick_2 = { 0.25, "star_pop", true },
		star_tick_3 = { 0.25, "star_pop", true },
		star_tick_4 = { 0.25, "star_pop", true },
		star_tick_5 = { 0.25, "star_pop", true },
		hatch_pop_celestial = { 0.35, "hatch_pop", false },
		star_linger = { 0.12, "star_pop", false, true },
		santa_bells = { 0.3, "wish_claim", false },
		santa_sold = { 0.35, "chime_uncommon", false },
	}
	for name, spec in HATCH_V2 do
		SOURCES[name] = { "rbxasset://HAC/audio/hatch_v2/" .. name .. ".wav" }
		CUES[name] = { src = name, motion = spec[3], fallback = spec[2], loop = spec[4], notes = { { t = 0, speed = 1, vol = spec[1] } } }
		table.insert(HATCH_V1_NAMES, name) -- preloaded at init like the v1 set
	end
	-- the finished stings take over the v1 DRAFT stings' cue names (already in HATCH_V1_NAMES, so the init preload
	-- resolves the v2 file); the v1 drafts stay as `<name>_v1`, their fallback, and those fall back to flourish_rare
	for _, name in { "hatch_sting_mythic", "hatch_sting_celestial" } do
		SOURCES[name .. "_v1"] = SOURCES[name]
		CUES[name .. "_v1"] = { src = name .. "_v1", motion = false, fallback = "flourish_rare", notes = CUES[name].notes }
		SOURCES[name] = { "rbxasset://HAC/audio/hatch_v2/" .. name .. ".wav" }
		CUES[name].fallback = name .. "_v1"
	end
end

-- M13P3 B61 Void block begin: the Void reveal's cues (docs/M13_PART3_CONTRACT.md section 3), B64's audio\void_v1 files
-- (docs/m13/B64_audio.md rows): one file per cue, speed 1, `fallback` = the existing cue played while the file does not
-- load; all motion-only (under "Less motion" the reveal is the short version; the sting keeps its own row). The ticks
-- climb D5 E5 F5 G5 A5 Bb5; the Legendary sting (enters on C5) is started by HatchTierVoid right after tick 6.
do
	local VOID_V1 = { -- name = { volume, fallback cue }
		void_charge = { 0.35, "hatch_buildup_legendary" },
		void_lid = { 0.35, "hatch_pop" },
		void_tick_1 = { 0.24, "star_tick_1" },
		void_tick_2 = { 0.25, "star_tick_2" },
		void_tick_3 = { 0.26, "star_tick_3" },
		void_tick_4 = { 0.27, "star_tick_4" },
		void_tick_5 = { 0.28, "star_tick_5" },
		void_tick_6 = { 0.3, "star_tick_5" },
		void_sparkle = { 0.3, "signature_glint" },
	}
	for name, spec in VOID_V1 do
		SOURCES[name] = { "rbxasset://HAC/audio/void_v1/" .. name .. ".wav" }
		CUES[name] = { src = name, motion = true, fallback = spec[2], notes = { { t = 0, speed = 1, vol = spec[1] } } }
		table.insert(HATCH_V1_NAMES, name) -- voices made at init, like the hatch sets
	end
end
-- M13P3 B61 Void block end

-- M13P3 B60 wall cues (contract M13_PART3 section 3): the city wall build (WallView). B64's ORIGINAL synthesised files
-- (tools/synth_sfx_v3.py -> art/audio/void_v1, installed to content/HAC/audio/void_v1; rows from docs/m13/B64_audio.md).
-- Same rules as HATCH_V2: one file per cue, `fallback` = an existing cue while the file does not load, `motion` cues are
-- dropped under "Less motion" (wall_ring still plays once as the fade's quiet confirmation). Only through Sfx.play, so
-- the game's sound switch silences them.
do
	local WALL_V1 = { -- name = { volume, fallback cue, motion-only }
		wall_post = { 0.35, "building_land", true },
		wall_bay_1 = { 0.2, "place_settle", true },
		wall_bay_2 = { 0.2, "place_settle", true },
		wall_bay_3 = { 0.2, "place_settle", true },
		wall_bay_4 = { 0.2, "place_settle", true },
		wall_arch = { 0.4, "building_land", true },
		wall_ring = { 0.3, "chime_common", false },
	}
	for name, spec in WALL_V1 do
		SOURCES[name] = { "rbxasset://HAC/audio/void_v1/" .. name .. ".wav" }
		CUES[name] = { src = name, motion = spec[3], fallback = spec[2], notes = { { t = 0, speed = 1, vol = spec[1] } } }
		table.insert(HATCH_V1_NAMES, name) -- preloaded at init like the hatch sets
	end
end

-- M14 P5 CM1 (contract M14_PART5 section 5): the seller characters' cues, SX1's files art/audio/chars_v1 (installed by
-- tools/install_content.py to content/HAC/audio/chars_v1). NO fallback: silent while a file is missing. Not motion
-- cues: the thanks and shrug sounds still play under "Less motion" (CharacterMotion decides when; the action's quiet
-- one never plays then because the action does not).
do
	-- name = volume; char_shrug at 60 % of the others (director, round 2: it is the loudest file)
	local CHARS_V1 = { char_pip = 0.3, char_ting = 0.3, char_plip = 0.3, char_shrug = 0.18 }
	for name, vol in CHARS_V1 do
		SOURCES[name] = { "rbxasset://HAC/audio/chars_v1/" .. name .. ".wav" }
		CUES[name] = { src = name, motion = false, notes = { { t = 0, speed = 1, vol = vol } } }
	end
end

local AssetMap = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("AssetMap")) -- published copy: uploaded assets
for _, list in SOURCES do -- every candidate id (aliases share a list: resolving twice changes nothing)
	for i, id in list do
		list[i] = AssetMap.resolve(id)
	end
end

local CRACK_SPEEDS = { 1.0, semi(4), semi(7) } -- three rising ticks
local FIRST_CUE = { -- place_first (opts.rarity): Mythic / Celestial normally get the signature cue instead
	common = "place_first_common", uncommon = "place_first_common", rare = "place_first_rare",
	legendary = "place_first_legendary", mythic = "place_first_legendary", celestial = "place_first_legendary",
}
local RARITY_CUE = {
	common = "chime_common", uncommon = "chime_uncommon", rare = "flourish_rare",
	legendary = "flourish_rare", mythic = "flourish_rare", celestial = "flourish_rare",
}

-- state ---------------------------------------------------------------------------------------------------------------
local reducedFn = nil
local master: number | (() -> number) = 1
local group: SoundGroup? = nil
local status = {} -- source id -> true (loaded) / false (failed) / nil (probing or not probed)
local probing = {}
local voices = {} -- name -> Sound (2D)
local voices3D = {} -- name -> { att: Attachment, sound: Sound }
local gens = {} -- name -> generation, cancels pending notes of a restarted voice
local played, silent = 0, 0
local soundsOn = true -- M13P3 B61: the Settings "Sounds" switch (Sfx.setEnabled)

local function isRunningClient(): boolean
	local ok, v = pcall(function()
		return RunService:IsRunning() and RunService:IsClient()
	end)
	return ok and v == true
end

local function isReduced(): boolean
	if reducedFn then
		local ok, v = pcall(reducedFn)
		return ok and v == true
	end
	return false
end

local function masterVolume(): number
	local v = master
	if type(v) == "function" then
		local ok, r = pcall(v)
		v = if ok then r else 1
	end
	return math.clamp(tonumber(v) or 1, 0, 1)
end

local function ensureGroup(): boolean
	if group and group.Parent == SoundService then
		return true
	end
	if not isRunningClient() then
		return false
	end
	local g = Instance.new("SoundGroup")
	g.Name = "HAC_Sfx"
	g.Volume = if soundsOn then 1 else 0
	g.Parent = SoundService
	group = g
	voices = {}
	return true
end

local function probe(id: string)
	if status[id] ~= nil or probing[id] or not group then
		return
	end
	probing[id] = true
	local s = Instance.new("Sound")
	s.Name = "Probe"
	s.Volume = 0
	s.SoundId = id
	s.Parent = group
	task.spawn(function()
		pcall(function()
			ContentProvider:PreloadAsync({ s })
		end)
		local t0 = os.clock()
		while not s.IsLoaded and os.clock() - t0 < PROBE_TIMEOUT do
			task.wait(0.1)
		end
		local ok = s.IsLoaded and s.TimeLength > 0
		status[id] = ok
		probing[id] = nil
		s:Destroy()
	end)
end

local function probeAll()
	for _, list in SOURCES do
		for _, id in list do
			probe(id)
		end
	end
end

-- first candidate that has not failed (a still-probing one is tried optimistically)
local function resolve(src: string): string?
	local list = SOURCES[src]
	if not list then
		return nil
	end
	for _, id in list do
		if status[id] == true then
			return id
		end
	end
	for _, id in list do
		if status[id] == nil then
			return id
		end
	end
	return nil
end

local function resolvePos(at): Vector3?
	local t = typeof(at)
	if t == "CFrame" then
		return at.Position
	elseif t == "Vector3" then
		return at
	elseif t == "Instance" and at.Parent ~= nil then
		if at:IsA("BasePart") then
			return at.Position
		elseif at:IsA("Model") then
			return at:GetPivot().Position
		elseif at:IsA("Attachment") then
			return at.WorldPosition
		end
	end
	return nil
end

local function voice2D(name: string): Sound
	local s = voices[name]
	if not (s and s.Parent == group) then
		s = Instance.new("Sound")
		s.Name = name
		s.Parent = group
		voices[name] = s
	end
	s.SoundGroup = group
	return s
end

local function voice3D(name: string, pos: Vector3): Sound?
	local terrain = Workspace.Terrain
	if not terrain then
		return nil
	end
	local v = voices3D[name]
	if not (v and v.att.Parent == terrain and v.sound.Parent == v.att) then
		local att = Instance.new("Attachment")
		att.Name = "HAC_Sfx_" .. name
		local s = Instance.new("Sound")
		s.Name = name
		s.RollOffMode = Enum.RollOffMode.InverseTapered
		s.RollOffMinDistance = 8
		s.RollOffMaxDistance = HEAR_DISTANCE
		s.Parent = att
		att.Parent = terrain
		v = { att = att, sound = s }
		voices3D[name] = v
	end
	v.att.WorldPosition = pos
	v.sound.SoundGroup = group
	return v.sound
end

local function play(name: string, opts)
	opts = if type(opts) == "table" then opts else {}
	if name == "rarity_ring" then
		local r = if type(opts.rarity) == "string" then string.lower(opts.rarity) else "common"
		name = RARITY_CUE[r] or "chime_common"
	elseif name == "place_first" or name == "place_first_uncommon" or name == "place_first_mythic" or name == "place_first_celestial" then
		local r = if type(opts.rarity) == "string" then string.lower(opts.rarity) else string.match(name, "_(%a+)$") or "common"
		name = FIRST_CUE[r] or "place_first_common"
	end
	local cue = CUES[name]
	if not cue or not soundsOn or not ensureGroup() then
		return -- M13P3 B61: Sounds off = nothing starts
	end
	probeAll()
	if cue.motion and isReduced() then
		return -- this sound belongs to motion that reduced mode does not show (wobble, crack ticks)
	end
	local id = resolve(cue.src)
	if not id then
		if cue.fallback and cue.fallback ~= name then
			return play(cue.fallback, opts) -- hatch_v1 file did not load: the older cue instead
		end
		silent += 1
		return -- every candidate failed to load: stay silent
	end
	local sound
	if opts.at ~= nil then
		local pos = resolvePos(opts.at)
		if not pos then
			return
		end
		local cam = Workspace.CurrentCamera
		if cam and (cam.CFrame.Position - pos).Magnitude > HEAR_DISTANCE then
			return -- other players' hatches are silent beyond 60 studs
		end
		sound = voice3D(name, pos)
	else
		sound = voice2D(name)
	end
	if not sound then
		return
	end
	if sound.SoundId ~= id then
		sound.SoundId = id
	end

	local notes = cue.notes
	if name == "crack_light" then
		local stepN = tonumber(opts.step)
		if stepN then
			stepN = math.clamp(math.floor(stepN), 1, 3)
			notes = { { t = 0, speed = CRACK_SPEEDS[stepN], vol = 0.22 + 0.04 * stepN } }
		else
			notes = {
				{ t = 0, speed = CRACK_SPEEDS[1], vol = 0.26 },
				{ t = 0.1, speed = CRACK_SPEEDS[2], vol = 0.3 },
				{ t = 0.2, speed = CRACK_SPEEDS[3], vol = 0.34 },
			}
		end
	end

	local extra = math.clamp(tonumber(opts.volume) or 1, 0, 1)
	local gen = (gens[name] or 0) + 1
	gens[name] = gen
	local function note(n)
		if gens[name] ~= gen or sound.Parent == nil then
			return
		end
		sound.Volume = math.min(MAX_CUE_VOLUME, n.vol) * masterVolume() * extra
		sound.PlaybackSpeed = n.speed
		sound.Looped = cue.loop == true -- M11 (B04): star_linger; every other cue plays once
		sound.TimePosition = 0
		sound:Play()
		if cue.len then
			task.delay(cue.len, function()
				if gens[name] == gen and sound.Parent ~= nil then
					sound:Stop()
				end
			end)
		end
	end
	sound:Stop()
	for _, n in notes do
		if n.t <= 0 then
			note(n)
		else
			task.delay(n.t, function()
				pcall(note, n)
			end)
		end
	end
	if cue.also then
		-- layered cues on their own voices (e.g. the signature thump under the top note); cancelled with this cue
		for _, a in cue.also do
			task.delay(a.t, function()
				if gens[name] == gen then
					pcall(play, a.cue, { at = opts.at, volume = opts.volume })
				end
			end)
		end
	end
	played += 1
end

-- API -------------------------------------------------------------------------------------------------------------------
function Sfx.init(cfg)
	if type(cfg) ~= "table" then
		return
	end
	if type(cfg.reducedMotion) == "function" then
		reducedFn = cfg.reducedMotion
	end
	if type(cfg.volume) == "number" or type(cfg.volume) == "function" then
		master = cfg.volume
	end
	pcall(function()
		if ensureGroup() then
			probeAll()
			-- M10 (A31): each hatch_v1 voice exists with its file set from the start, so the session's first hatch plays
			-- loaded Sounds instead of new ones (QA saw IsLoaded = false on the first hatch's taps)
			for _, name in HATCH_V1_NAMES do
				local id = resolve(name)
				if id then
					voice2D(name).SoundId = id
				end
			end
		end
	end)
end

function Sfx.setVolume(v)
	if type(v) == "number" or type(v) == "function" then
		master = v
	end
end

function Sfx.play(name: string, opts)
	pcall(play, name, opts)
end

-- true when `name` is a cue this module plays (Signature falls back to the rarity cue otherwise)
function Sfx.has(name: string): boolean
	return type(name) == "string" and CUES[name] ~= nil
end

-- M10: stop one cue (its 2D and positioned voices) and cancel its pending notes
function Sfx.stop(name: string)
	pcall(function()
		gens[name] = (gens[name] or 0) + 1
		local s = voices[name]
		if s then
			s:Stop()
		end
		local v = voices3D[name]
		if v then
			v.sound:Stop()
		end
	end)
end

function Sfx.stopAll()
	pcall(function()
		for name in gens do
			gens[name] += 1
		end
		for _, s in voices do
			s:Stop()
		end
		for _, v in voices3D do
			v.sound:Stop()
		end
	end)
end

-- M13P3 B61: the Settings "Sounds" switch, the ONE place sound is gated: off = the game's SoundGroup at volume 0,
-- every voice stopped (loops included) and no new cue starts; on = volume 1 (nothing replays). Engine sounds that do
-- not go through Sfx (avatar footsteps, jump) are not covered.
function Sfx.setEnabled(on: boolean)
	soundsOn = on ~= false
	if group then
		group.Volume = if soundsOn then 1 else 0
	end
	if not soundsOn then
		Sfx.stopAll()
	end
end

function Sfx._stats()
	local loaded, failed = {}, {}
	for id, ok in status do
		table.insert(if ok then loaded else failed, id)
	end
	local playing = 0
	for _, s in voices do
		if s.IsPlaying then
			playing += 1
		end
	end
	for _, v in voices3D do
		if v.sound.IsPlaying then
			playing += 1
		end
	end
	return { played = played, silent = silent, loaded = loaded, failed = failed, enabled = soundsOn, playing = playing,
		groupVolume = if group then group.Volume else false }
end

return Sfx
