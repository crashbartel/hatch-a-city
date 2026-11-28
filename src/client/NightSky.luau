--!nonstrict
-- Hatch a City: the night sky (M11 B18, B09's kit nightsky_v1, docs/m11/B18_nightsky.md). Client only, nothing replicated,
-- nothing saved. Templates: ReplicatedStorage.HAC.Assets.NightSky (studio/ImportNightSky.luau). Clones live in a local
-- Workspace folder that exists only while some piece is visible (by day it is unparented: the sky is fully gone).
--   * aurora a / b / c: textured SpecialMesh curtains at B09's world spots behind the mountains (560..900 studs). The Beam
--     rigs were rejected (captures B18_carrier_*: ribbon lies flat with FaceCamera off, and a Beam vanishes with its
--     1-stud anchor part at distance). Motion: sway +-2 deg (period 20 / 26 / 23 s) and transparency breathing
--     0.15..0.30 (period 12 / 14 / 16 s): seconds-long, so never a flash.
--   * moon + halo and the star dome follow the camera position (never parallax); Sky.MoonAngularSize = 0 on this
--     client only (the kit moon replaces the engine's); the engine's own stars stay as the far layer. Stars (B25): 450
--     depth-tested billboards with B09's atlas cells at a fixed 7..20 px, because the starfield mesh's 2.6..11-stud quads
--     at 700 studs drew 2..3 px and read as small squares (B18 section 8).
--   * one shooting star at a time, every 25..45 s between 2 h after dusk and 2 h before dawn; 1.0..1.4 s flight with a
--     0.2 s fade in / 0.3 s fade out (a thin streak, far from 10 % of screen luminance).
-- Distance: the engine drops small far parts (measured in this Studio: B09's moon at 600 and 900 studs was not drawn, at
-- 400 it was; the 600-stud aurora curtains and the 700-stud star dome are drawn), so the moon, halo and shooting star
-- sit at 400 studs scaled by 400 / 900 (same apparent size as B09's 900), elevation 24 deg (B09: 27, just out of the
-- default third-person view; the halo still clears the mountain tops).
-- Fades: hours after DayNight's dusk (Tuning.DAYNIGHT.nightFrom) and before its dawn (nightTo), the one source; the
-- clock is Sky.target() (Sky.luau stays the only writer of Lighting.ClockTime). Bloom is never touched.
-- "Less motion" (UI.Motion.reduced): no sway, no breathing, no shooting stars; the slow clock fades stay.
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local HAC = ReplicatedStorage:WaitForChild("HAC")
local T = require(HAC:WaitForChild("Shared"):WaitForChild("Tuning")).DAYNIGHT
local ClientFolder = script.Parent
local Sky = require(ClientFolder:WaitForChild("Sky"))
local UI = require(ClientFolder:WaitForChild("UI"))

local NightSky = { HZ = 15 }
-- { in from, in to, out from, out to }: clock hours after dusk for the fade in, hours before dawn for the fade out
NightSky.FADES = { stars = { 0, 1, 1, 0 }, moon = { 0, 0.75, 0.75, 0 }, aurora = { 1, 2.5, 2.5, 1.25 } }
NightSky.SHOOT = { from = 2, before = 2, gap = { 25, 45 }, flight = { 1.0, 1.4 }, fadeIn = 0.2, fadeOut = 0.3 }

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end
local function nightLen(): number
	return 24 - T.nightFrom + T.nightTo
end
-- hours since dusk, or nil by day
local function sinceDusk(h: number): number?
	local s = (h - T.nightFrom) % 24
	return if s < nightLen() then s else nil
end
-- 0..1 visibility of a piece with fade f at clock h
function NightSky.weight(h: number, f: { number }): number
	local s = sinceDusk(h)
	if not s then
		return 0
	end
	local left = nightLen() - s
	return math.min(smooth((s - f[1]) / (f[2] - f[1])), smooth((left - f[4]) / (f[3] - f[4])))
end
do -- self-check: day is 0 for every piece, midnight is 1, the aurora waits for full dark, dawn is 0 again
	for _, f in NightSky.FADES do
		assert(NightSky.weight(12, f) == 0 and NightSky.weight(0, f) == 1 and NightSky.weight(T.nightTo, f) == 0
			and NightSky.weight(T.nightFrom, f) == 0, "NightSky.weight self-check")
	end
	assert(NightSky.weight(T.nightFrom + 0.9, NightSky.FADES.aurora) == 0, "NightSky aurora waits for dark")
end

-- B09 placements (docs/m11/drafts/B09_nightsky_usage.md section 1); tint x brightness as there
local AURORA = {
	{ name = "aurora_a", pos = Vector3.new(-40, 95, -820), yaw = 0, scale = 1.35, sway = 20, breath = 12 },
	{ name = "aurora_b", pos = Vector3.new(470, 125, -560), yaw = -45, scale = 1.1, sway = 26, breath = 14 },
	{ name = "aurora_c", pos = Vector3.new(-420, 105, -660), yaw = 32, scale = 1.0, sway = 23, breath = 16 },
}
local MOON_DIR = (function()
	local az, el = math.rad(42), math.rad(24)
	return Vector3.new(math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el))
end)()
local NEAR = 400 -- moon / halo / shooting star distance; mesh scale NEAR / 900

local folder: Folder? = nil
local parts = {} -- name -> { p = Part, base = transparency at full, kind = fade key }
local follow: RBXScriptConnection? = nil
local shoot = { p = nil :: Part?, t0 = 0, dur = 0, next = 0, from = Vector3.zero, vel = Vector3.zero, cf = CFrame.identity }

local function clone(name: string, vc: number, base: number, kind: string, key: string?): Part?
	local NS = HAC:FindFirstChild("Assets") and HAC.Assets:FindFirstChild("NightSky")
	local t = NS and NS:FindFirstChild(name)
	if not t then
		return nil
	end
	local p = t:Clone()
	p.Transparency = 1
	local tint = p:GetAttribute("Tint") or Color3.new(1, 1, 1)
	local m = p:FindFirstChildOfClass("SpecialMesh")
	if m then
		m.VertexColor = Vector3.new(tint.R, tint.G, tint.B) * vc
	end
	p.Parent = folder
	parts[key or name] = { p = p, base = base, kind = kind }
	return p
end

-- the star dome: one invisible anchor part at the camera, 450 billboards on a 1200-stud dome (elevation 7..60 deg, full
-- ring, B09's density; at 700 they drew over the far mountains, which stand 700..830 out; billboards at 1200 draw).
-- Fixed pixel sizes keep each star a soft round point at any resolution; AlwaysOnTop off so the mountains hide the
-- low ones. Cells of ns_star_atlas_t1: (0,0) soft star, (128,0) glint, (128,128) soft mote.
local AssetMap = require(game:GetService("ReplicatedStorage"):WaitForChild("HAC"):WaitForChild("Shared"):WaitForChild("AssetMap")) -- published copy: uploaded assets
local STAR_ATLAS = AssetMap.resolve("rbxasset://HAC/nightsky_v1/ns_star_atlas_t1.png")
local function makeStars()
	local hold = Instance.new("Part")
	hold.Name = "stars"
	hold.Anchored, hold.CanCollide, hold.CanQuery, hold.CanTouch, hold.CastShadow = true, false, false, false, false
	hold.Transparency, hold.Size = 1, Vector3.one
	local rng = Random.new(941) -- the same sky every night
	local imgs = {}
	for _ = 1, 450 do
		local az = math.rad(rng:NextNumber(-180, 180))
		local el = math.asin(rng:NextNumber(math.sin(math.rad(7)), math.sin(math.rad(60))))
		local a = Instance.new("Attachment")
		a.Position = Vector3.new(math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el)) * 1200
		local roll = rng:NextNumber()
		local px, cell = 20, Vector2.new(128, 0) -- 8 %: a glint star
		if roll >= 0.4 then
			px, cell = rng:NextNumber(7, 9), Vector2.new(128, 128)
		elseif roll >= 0.08 then
			px, cell = rng:NextNumber(11, 14), Vector2.zero
		end
		local bb = Instance.new("BillboardGui")
		bb.Size, bb.LightInfluence, bb.AlwaysOnTop = UDim2.fromOffset(px, px), 0, false
		local img = Instance.new("ImageLabel")
		img.BackgroundTransparency, img.Size, img.Image = 1, UDim2.fromScale(1, 1), STAR_ATLAS
		img.ImageRectOffset, img.ImageRectSize, img.ImageColor3 = cell, Vector2.new(128, 128), Color3.fromRGB(235, 240, 255)
		img.ImageTransparency = 1
		img.Parent = bb
		bb.Parent = a
		a.Parent = hold
		table.insert(imgs, img)
	end
	hold.Parent = folder
	parts.stars = { p = hold, base = 0, kind = "stars", imgs = imgs }
end

local function build()
	folder = Instance.new("Folder")
	folder.Name = "HAC_NightSky"
	for _, a in AURORA do
		local p = clone(a.name, 2.4, 0.15, "aurora") -- B09: 1.8; 2.4 from the porch captures
		if p then
			(p:FindFirstChildOfClass("SpecialMesh") :: SpecialMesh).Scale = Vector3.one * a.scale
		end
	end
	for _, n in { "moon", "moon_halo" } do
		-- moon x 2.0 (B09: 1.4 read as a dark disc while fading in at 18:15), halo x 1.6 (B09: 1.0 was not visible)
		local p = clone(n, if n == "moon" then 2.0 else 1.6, if n == "moon" then 0 else 0.2, "moon")
		if p then
			(p:FindFirstChildOfClass("SpecialMesh") :: SpecialMesh).Scale = Vector3.one * NEAR / 900
		end
	end
	makeStars()
	shoot.p = clone("shooting_star", 2.5, 0, "shoot")
end

-- camera-following pieces, every frame while the sky is up
local function followCamera()
	local cam = Workspace.CurrentCamera
	if not cam then
		return
	end
	local c = cam.CFrame.Position
	local moon = parts.moon
	if moon then
		local cf = CFrame.lookAt(c + MOON_DIR * NEAR, c)
		moon.p.CFrame = cf
		parts.moon_halo.p.CFrame = cf * CFrame.new(0, 0, 1)
	end
	parts.stars.p.CFrame = CFrame.new(c.X, 0, c.Z)
	local sp = shoot.p
	if sp and shoot.dur > 0 then
		local t = os.clock() - shoot.t0
		sp.CFrame = CFrame.new(c) * (shoot.cf + shoot.vel * t)
	end
end

local function launch(now: number, rng: Random)
	local S = NightSky.SHOOT
	local az, el = math.rad(rng:NextNumber(-70, 70)), math.rad(rng:NextNumber(20, 45))
	local dir = Vector3.new(math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el))
	local pos = dir * NEAR
	-- face the viewer, local +X (the tail) 15..35 deg above the horizontal, to the left or the right: the head always
	-- runs downward (a rising streak read wrong in the first capture strip)
	local up = rng:NextNumber(15, 35)
	local tilt = math.rad(if rng:NextNumber() < 0.5 then up else 180 - up)
	local cf = CFrame.lookAt(pos, Vector3.zero) * CFrame.Angles(0, 0, tilt)
	local scale = rng:NextNumber(60, 130) * NEAR / 650 -- B09: 60..130 at 600..700 studs
	;(shoot.p :: Part):FindFirstChildOfClass("SpecialMesh").Scale = Vector3.one * scale
	shoot.cf = cf
	shoot.dur = rng:NextNumber(S.flight[1], S.flight[2])
	shoot.vel = -cf.XVector * (scale * 1.6 / shoot.dur) -- travels 1.6 streak lengths
	shoot.t0 = now
end

local function tick(rng: Random)
	local h = Sky.target()
	local w = {}
	local any = false
	for k, f in NightSky.FADES do
		w[k] = NightSky.weight(h, f)
		any = any or w[k] > 0
	end
	if not any then
		if folder and folder.Parent then
			folder.Parent = nil
			if follow then
				follow:Disconnect()
				follow = nil
			end
			shoot.dur = 0
			shoot.next = 0
			if shoot.p then
				shoot.p.Transparency = 1
			end
		end
		return
	end
	if not folder then
		build()
	end
	if folder and not folder.Parent then
		folder.Parent = Workspace
		follow = RunService.RenderStepped:Connect(followCamera)
	end
	local still = UI.Motion.reduced
	local now = os.clock()
	for i, a in AURORA do
		local e = parts[a.name]
		if e then
			local base = e.base
			local yaw = a.yaw
			if not still then
				base += 0.075 * (1 - math.cos(2 * math.pi * now / a.breath + i)) -- 0.15 .. 0.30
				yaw += 2 * math.sin(2 * math.pi * now / a.sway + i)
			end
			e.p.Transparency = 1 - w.aurora * (1 - base)
			e.p.CFrame = CFrame.new(a.pos) * CFrame.Angles(0, math.rad(yaw), 0)
		end
	end
	for _, e in parts do
		if e.imgs then
			local t = 1 - w.stars
			if t ~= e.t then
				e.t = t
				for _, img in e.imgs do
					img.ImageTransparency = t
				end
			end
		elseif e.kind == "moon" then
			e.p.Transparency = 1 - w[e.kind] * (1 - e.base)
		end
	end
	-- shooting star
	local S, sp = NightSky.SHOOT, shoot.p
	if sp then
		local s = sinceDusk(h)
		local allowed = not still and s ~= nil and s >= S.from and nightLen() - s >= S.before
		if shoot.dur > 0 then
			local t = now - shoot.t0
			if t >= shoot.dur or not allowed then
				shoot.dur = 0
				sp.Transparency = 1
			else
				sp.Transparency = 1 - math.min(t / S.fadeIn, (shoot.dur - t) / S.fadeOut, 1)
			end
		elseif allowed then
			if shoot.next == 0 then
				shoot.next = now + rng:NextNumber(S.gap[1], S.gap[2])
			elseif now >= shoot.next then
				launch(now, rng)
				shoot.next = now + shoot.dur + rng:NextNumber(S.gap[1], S.gap[2])
			end
		end
	end
end

-- Studio QA: launch a shooting star now (HAC_ClientDebug "nightSky", "shoot", slow); slow > 1 stretches the flight
-- (same path) so bridge captures can sample it
function NightSky.shootNow(slow: number?)
	if shoot.p and folder and folder.Parent then
		launch(os.clock(), Random.new())
		local k = math.max(tonumber(slow) or 1, 1)
		shoot.dur *= k
		shoot.vel /= k
	end
end
function NightSky.info(): { [string]: any }
	local h = Sky.target()
	local w = {}
	for k, f in NightSky.FADES do
		w[k] = NightSky.weight(h, f)
	end
	local n = 0
	for _ in parts do
		n += 1
	end
	return { clock = h, weights = w, up = folder ~= nil and folder.Parent ~= nil, parts = n,
		shooting = shoot.dur > 0, nextShot = shoot.next - os.clock() }
end

local started = false
function NightSky.start()
	if started then
		return
	end
	started = true
	local sky = Lighting:FindFirstChildOfClass("Sky")
	if sky then
		sky.MoonAngularSize = 0 -- this client only (not replicated, never saved): the kit moon replaces the engine's
	end
	local rng = Random.new()
	task.spawn(function()
		while true do
			tick(rng)
			task.wait(1 / NightSky.HZ)
		end
	end)
end

-- M11 (B23): the Celestial hatch's local dusk brings the stars and the aurora in, even by day. w() -> 0..1 is read every
-- frame (before the render; the 15 Hz tick may unparent the folder after it, so it is put back here each frame). A piece
-- is written only while w() is above its own clock weight, so at night (own weight 1) nothing is touched and the sky never
-- dips below normal; by day the caller fades w() to 0 and the sky goes with it. Returns the undo: the clock's own state
-- again at once (the next tick rewrites every piece; the stars' cached value is cleared so they are rewritten too).
-- Never writes the clock.
function NightSky.hatchSky(w: () -> number): () -> ()
	local conn = RunService.RenderStepped:Connect(function()
		local ok, f = pcall(w)
		f = if ok then math.clamp(tonumber(f) or 0, 0, 1) else 0
		if f <= 0 then
			return
		end
		if not folder then
			build()
		end
		local h = Sky.target()
		local over = false
		if f > NightSky.weight(h, NightSky.FADES.aurora) then
			over = true
			for i, a in AURORA do
				local e = parts[a.name]
				if e then
					e.p.CFrame = CFrame.new(a.pos) * CFrame.Angles(0, math.rad(a.yaw + 2 * math.sin(2 * math.pi * os.clock() / a.sway + i)), 0)
					e.p.Transparency = 1 - f * (1 - e.base)
				end
			end
		end
		local st = parts.stars
		if st and st.imgs and f > NightSky.weight(h, NightSky.FADES.stars) then
			over = true
			st.t = nil
			for _, img in st.imgs do
				img.ImageTransparency = 1 - f
			end
		end
		if over then
			for _, e in parts do
				if e.kind == "moon" then -- the clock's own moon (the day tick leaves its last night value behind)
					e.p.Transparency = 1 - NightSky.weight(h, NightSky.FADES.moon) * (1 - e.base)
				end
			end
			(folder :: Folder).Parent = Workspace
			followCamera()
		end
	end)
	return function()
		if conn.Connected then
			conn:Disconnect()
			if parts.stars then
				parts.stars.t = nil
			end
			tick(Random.new())
		end
	end
end

return NightSky
