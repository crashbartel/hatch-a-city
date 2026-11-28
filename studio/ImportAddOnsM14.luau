-- Edit-mode recipe (M14 Part 4 wave 3, worker MC2; contract docs/M14_PART4_CONTRACT.md 5d, plan
-- docs/m14/D5_detail_and_motion_two_list.md 1.2 / 1.5): adds the wave-3 ADD-ON pieces (rarity marks, detail, layer-two
-- moving parts) to the EXISTING building templates ReplicatedStorage.HAC.Assets.Buildings/<id>, from one or more
-- `hac-addon-m14/1` manifests (art/export/<theme>_m14d/manifest.json, also generated as studio/<Theme>ManifestM14D.luau:
-- a ModuleScript returning the JSON text). It never re-exports, replaces or edits a shipped part: every piece is a NEW
-- Part appended after the template's own parts, and `undo` removes exactly those.
--
-- LOCAL ONLY (rbxasset://HAC/<set>/...). RUN ORDER in any place: the v1 Import* recipes (they rebuild a template, so its
-- add-ons vanish), then ImportBuildingsV2, then THIS recipe last; BuildWorld({ assets = true }) needs all three again.
-- First, from the project root: python tools/install_content.py (copies art/export/<set>/**/rbxmesh/*.mesh into
-- <Studio content>/HAC/<set>/). Luau cannot see the files: the "MESHES" lines list every path to compare.
--
-- Run (command bar, Edit mode):
--   local R = game.ServerStorage.HAC_Recipes
--   loadstring(R.ImportAddOnsM14.Source)()({ require(R.SuburbanManifestM14D), require(R.ArtdecoManifestM14D), ... })
--   options (second argument): { only = { "<id>", ... }, undo = false }
--   loadstring(R.ImportAddOnsM14.Source)()(nil, { undo = true })   -- every add-on off every template (or `only` ids)
--
-- What it does (D5 1.2):
--   * VALIDATES every manifest and every entry first; if anything is wrong it changes NOTHING and returns the
--     "INVALID ..." lines plus one "REFUSED" line. Checks: format "hac-addon-m14/1", a plain `set` name, a catalogue
--     `theme`, an rbxasset:// `mesh_id_prefix`; per id: a catalogue building of that theme, its template exists, is not a
--     placeholder and is not a wave-2 new building (ArtSource "<theme>_v2/..." for the eight shop themes; Void's shipped
--     set is itself called void_v2 and is allowed, D5 1.1), has a CollisionBox; per object: `mesh` a plain file name not
--     ending in _Base.mesh, `group` Base / stage1_lights / stage2_extras / Motion (never stage3_resident), `piece` a
--     plain name (letters / digits, not "Mesh", not roof*, no stage<digit>), unique per building, `tris`, `color`,
--     `bbox` inside the template's CollisionBox (0.05 tolerance); Motion objects also `pivot`, `swept_bbox` inside the
--     CollisionBox, `clearance_min` >= 0.08, optional `axis` (3 numbers); ANY piece may carry `sigTrack` (the
--     placement-moment track it rides: the estate's vane and mark, "Level3"; director's ruling 2026-11-20), refused when
--     the template has no Anim part on that track (Void generic moments stay intact); an id twice in one run is refused.
--   * Removes its own earlier pieces first (every descendant with attribute AddOn == this set), so re-running is
--     idempotent; a group Model it created and left empty goes too.
--   * Static pieces: Part "M14_<piece>" in the template's existing `Base` / `stage1_lights` / `stage2_extras` Model
--     (created, with attribute AddOnGroup, when the template has none). Moving pieces: Part "<piece>" in ONE child Model
--     `Motion` (never `Anim`, so the Void generic signature keeps its whole-model rise, D5 1.3), PivotOffset = the pivot.
--     Every piece: the Base mesh's own CFrame and SpecialMesh Scale / Offset (the art shares the building's space), 1 x 1 x 1,
--     anchored, no collision / query / touch, no shadow; textured with the template's OWN Base TextureId (so the snowfall
--     swap and PublishSwap treat it like the Base), or Neon with no texture when `emissive`. Attributes: AddOn = set,
--     Mesh, Tris, Emissive; Motion parts also MotionPart = piece. A piece with `sigTrack`: AnimPart = sigTrack and
--     PivotOffset = that track part's pivot (Signature poses and SCALES a track about PivotOffset, so the piece moves
--     exactly with the level); a mover then keeps its own motion pivot in attribute MotionPivot (art space).
--   * Template attributes AddOnSet (sets on it, comma-separated) and AddOnTris (their triangles); the v1 Tris stays.
--   * undo = true: removes EVERY add-on (any set) from every template (or the `only` ids), the groups it created, both
--     attributes: the template is exactly as the v1 / v2 recipe left it (MC2 checked this by hashing every property).
-- Scaling (MC2, PLAY-tested, docs/m14/MC2_motion_two_code.md): a placed building is scaled by Grid.fitModel / ScaleTo
-- about its pivot; the factor comes from the CollisionBox only, so add-ons never change a building's size. ScaleTo scales
-- each add-on's SpecialMesh and its PivotOffset with the model, so BuildingMotion reads the scaled pivot as it is.
-- Result lines: "<id>: ..." (built), "UNDO <id>: ...", "INVALID ...", "REFUSED ...", "MESHES <set>: ...", and
-- "MOTION ..." (a warning only, MC3 after RV3 F11): a Motion piece whose name has no row in MotionPlan.LAYER2 for its
-- building (it would import and never move), or a LAYER2 row of an imported building with no such piece.

local GROUPS = { Base = true, stage1_lights = true, stage2_extras = true, Motion = true }
local FORMAT = "hac-addon-m14/1"
local TOL = 0.05
local MIN_CLEARANCE = 0.08
local SHOP_THEMES_V2 = { suburban = true, contemporary = true, cyberpunk = true, artdeco = true, victorian = true,
	industrial = true, medieval = true, japanese = true }

local function numList(t: any, n: number, what: string): string?
	if type(t) ~= "table" or #t ~= n then
		return `{what} is not a list of {n} numbers`
	end
	for i = 1, n do
		if type(t[i]) ~= "number" or t[i] ~= t[i] then
			return `{what}[{i}] is not a number`
		end
	end
	return nil
end

local function boxProblem(bb: any, what: string, lo: Vector3, hi: Vector3): string?
	if type(bb) ~= "table" then
		return `{what} is missing`
	end
	local e = numList(bb[1], 3, what .. "[1]") or numList(bb[2], 3, what .. "[2]")
	if e then
		return e
	end
	local a, b = Vector3.new(bb[1][1], bb[1][2], bb[1][3]), Vector3.new(bb[2][1], bb[2][2], bb[2][3])
	if a.X > b.X or a.Y > b.Y or a.Z > b.Z then
		return `{what} is inverted`
	end
	if a.X < lo.X - TOL or a.Y < lo.Y - TOL or a.Z < lo.Z - TOL or b.X > hi.X + TOL or b.Y > hi.Y + TOL or b.Z > hi.Z + TOL then
		return `{what} {tostring(a)} .. {tostring(b)} leaves the CollisionBox {tostring(lo)} .. {tostring(hi)}`
	end
	return nil
end

local function plainName(s: any): boolean
	return type(s) == "string" and string.find(s, "^%a[%w]*$") ~= nil and s ~= "Mesh"
		and string.lower(string.sub(s, 1, 4)) ~= "roof" and string.find(s, "stage%d") == nil
end

-- every add-on part of a template removed (set = nil: every set); empty groups this recipe made removed; attributes redone
local function strip(m: Model, set: string?): number
	local n = 0
	for _, d in m:GetDescendants() do
		local a = d:GetAttribute("AddOn")
		if d:IsA("BasePart") and a ~= nil and (set == nil or a == set) then
			d:Destroy()
			n += 1
		end
	end
	for _, g in m:GetChildren() do
		if g:IsA("Model") and g:GetAttribute("AddOnGroup") ~= nil and #g:GetChildren() == 0 then
			g:Destroy()
		end
	end
	return n
end

-- the template's Anim part on a placement-moment track (attribute AnimPart = track, or named track / <id>_anim_<track>)
local function trackPart(m: Instance, track: string): BasePart?
	local anim = m:FindFirstChild("Anim")
	if not anim then
		return nil
	end
	for _, d in anim:GetDescendants() do
		if d:IsA("BasePart") and (d:GetAttribute("AnimPart") == track or d.Name == track
			or string.sub(d.Name, -(#track + 6)) == "_anim_" .. track) then
			return d
		end
	end
	return nil
end

local function retag(m: Model)
	local sets, have, tris = {}, {}, 0
	for _, d in m:GetDescendants() do
		local a = d:GetAttribute("AddOn")
		if d:IsA("BasePart") and type(a) == "string" then
			if not have[a] then
				have[a] = true
				table.insert(sets, a)
			end
			tris += tonumber(d:GetAttribute("Tris")) or 0
		end
	end
	table.sort(sets)
	m:SetAttribute("AddOnSet", if #sets > 0 then table.concat(sets, ",") else nil)
	m:SetAttribute("AddOnTris", if #sets > 0 then tris else nil)
end

return function(manifests: any, opts: { [string]: any }?): { string }
	assert(game.PlaceId == 0, "ImportAddOnsM14: LOCAL place only (PlaceId 0)")
	opts = opts or {}
	local HttpService = game:GetService("HttpService")
	local RS = game:GetService("ReplicatedStorage")
	local hac = RS:FindFirstChild("HAC")
	local assets = hac and hac:FindFirstChild("Assets")
	local bFolder = assets and assets:FindFirstChild("Buildings")
	assert(bFolder, "ReplicatedStorage.HAC.Assets.Buildings is missing: refusing (run BuildWorld / restore the place first)")
	local Buildings = require(hac:WaitForChild("Shared"):WaitForChild("Buildings") :: ModuleScript) :: any
	local Plan = require(hac:WaitForChild("Shared"):WaitForChild("MotionPlan") :: ModuleScript) :: any
	local only: { [string]: boolean }? = nil
	if opts.only then
		local s = {}
		for _, id in opts.only do
			s[id] = true
		end
		only = s
	end
	local lines: { string } = {}
	local function out(s: string)
		table.insert(lines, s)
	end
	local function finish(): { string }
		for _, l in lines do
			print("[ImportAddOnsM14] " .. l)
		end
		return lines
	end

	-- undo: every add-on off every template (or the `only` ids)
	if opts.undo then
		local ids = {}
		for _, m in bFolder:GetChildren() do
			if m:IsA("Model") and (not only or only[m.Name]) then
				table.insert(ids, m.Name)
			end
		end
		table.sort(ids)
		local total = 0
		for _, id in ids do
			local m = bFolder:FindFirstChild(id) :: Model
			local had = m:GetAttribute("AddOnSet") ~= nil
			local n = strip(m, nil)
			retag(m)
			if n > 0 or had then
				total += n
				out(`UNDO {id}: removed {n} add-on part(s)`)
			end
		end
		out(`UNDO: {total} add-on part(s) removed from {#ids} template(s)`)
		return finish()
	end

	if type(manifests) == "string" then
		manifests = { manifests }
	end
	assert(type(manifests) == "table" and #manifests > 0, "pass a list of hac-addon-m14/1 manifest texts (or { undo = true })")

	-- 1. validate EVERYTHING (nothing is touched until every manifest and entry is clean)
	local jobs = {}
	local bad, seenId = 0, {}
	local function invalid(s: string)
		bad += 1
		out("INVALID " .. s)
	end
	for mi, text in manifests do
		local ok, man = pcall(function()
			return HttpService:JSONDecode(text)
		end)
		local tag = `manifest {mi}`
		if not ok or type(man) ~= "table" then
			invalid(`{tag}: not JSON text`)
			continue
		end
		if man.format ~= FORMAT then
			invalid(`{tag}: format {tostring(man.format)} is not {FORMAT}`)
			continue
		end
		local set, theme, prefix = man.set, man.theme, man.mesh_id_prefix
		if type(set) ~= "string" or string.find(set, "^[%w_]+$") == nil then
			invalid(`{tag}: set {tostring(set)} is not a plain name`)
			continue
		end
		tag = set
		if type(theme) ~= "string" or Buildings.byTheme[theme] == nil then
			invalid(`{tag}: unknown theme {tostring(theme)}`)
			continue
		end
		if type(prefix) ~= "string" or string.find(prefix, "^rbxasset://") == nil then
			invalid(`{tag}: mesh_id_prefix is not an rbxasset:// path`)
			continue
		end
		if type(man.buildings) ~= "table" then
			invalid(`{tag}: buildings is missing`)
			continue
		end
		local ids = {}
		for id in man.buildings do
			table.insert(ids, tostring(id))
		end
		table.sort(ids)
		for _, id in ids do
			if only and not only[id] then
				continue
			end
			local b = man.buildings[id]
			local where = `{set} {id}`
			local def = Buildings.byId[id]
			if not def or def.theme ~= theme then
				invalid(`{where}: not a {theme} building in Buildings.luau`)
				continue
			end
			if seenId[id] then
				invalid(`{where}: {id} is listed twice in this run ({seenId[id]})`)
				continue
			end
			seenId[id] = set
			local m = bFolder:FindFirstChild(id)
			if not (m and m:IsA("Model")) then
				invalid(`{where}: Buildings/{id} has no template (import its v1 / v2 art first)`)
				continue
			end
			if m:GetAttribute("Placeholder") == true then
				invalid(`{where}: Buildings/{id} is a placeholder`)
				continue
			end
			local src = m:GetAttribute("ArtSource")
			if type(src) == "string" and SHOP_THEMES_V2[theme] and string.sub(src, 1, #theme + 4) == theme .. "_v2/" then
				invalid(`{where}: Buildings/{id} is a wave-2 building ({src}); add-ons are for shipped models only`)
				continue
			end
			local box = m:FindFirstChild("CollisionBox")
			local base = m:FindFirstChild("Base")
			local baseMesh = base and (base:FindFirstChild("Mesh") or base:FindFirstChildWhichIsA("BasePart", true))
			local baseSm = baseMesh and baseMesh:FindFirstChildOfClass("SpecialMesh")
			if not (box and box:IsA("BasePart") and baseMesh and baseSm) then
				invalid(`{where}: the template has no CollisionBox or no Base mesh`)
				continue
			end
			local rootCF = (m.PrimaryPart or m:FindFirstChild("Root") or box).CFrame * CFrame.new(0, -0.1, 0)
			local rel = rootCF:ToObjectSpace(box.CFrame)
			local lo, hi = rel.Position - box.Size / 2, rel.Position + box.Size / 2
			if type(b) ~= "table" or type(b.objects) ~= "table" or next(b.objects) == nil then
				invalid(`{where}: objects is missing or empty`)
				continue
			end
			local onames = {}
			for oname in b.objects do
				table.insert(onames, tostring(oname))
			end
			table.sort(onames)
			local pieces, objs, okAll = {}, {}, true
			for _, oname in onames do
				local o = b.objects[oname]
				local w = `{where} {oname}`
				local e: string? = nil
				if type(o) ~= "table" then
					e = "not a table"
				elseif type(o.mesh) ~= "string" or #o.mesh == 0 or string.find(o.mesh, "..", 1, true) or string.find(o.mesh, "[/\\]")
					or string.sub(o.mesh, -10) == "_Base.mesh" then
					e = "mesh is missing, not a plain file name, or ends in _Base.mesh"
				elseif not GROUPS[o.group] then
					e = `group {tostring(o.group)} is not Base / stage1_lights / stage2_extras / Motion`
				elseif not plainName(o.piece) then
					e = `piece {tostring(o.piece)} is not a plain name (letters / digits; not Mesh, roof*, stage<n>)`
				elseif pieces[(if o.group == "Motion" then "M:" else "S:") .. o.piece] then
					e = `piece {o.piece} twice on this building`
				elseif type(o.tris) ~= "number" then
					e = "tris is not a number"
				elseif o.emissive ~= nil and type(o.emissive) ~= "boolean" then
					e = "emissive is not true / false"
				else
					e = numList(o.color, 3, "color")
					if not e then
						for k = 1, 3 do
							if o.color[k] < 0 or o.color[k] > 255 then
								e = "color is outside 0..255"
							end
						end
					end
					e = e or boxProblem(o.bbox, "bbox", lo, hi)
					if not e and o.group == "Motion" then
						e = numList(o.pivot, 3, "pivot") or boxProblem(o.swept_bbox, "swept_bbox", lo, hi)
						if not e and (type(o.clearance_min) ~= "number" or o.clearance_min < MIN_CLEARANCE) then
							e = `clearance_min {tostring(o.clearance_min)} is missing or under {MIN_CLEARANCE}`
						end
						if not e and o.axis ~= nil then
							e = numList(o.axis, 3, "axis")
						end
					end
					-- sigTrack (any piece; director's ruling 2026-11-20): the template's Anim track part it rides
					if not e and o.sigTrack ~= nil then
						if type(o.sigTrack) ~= "string" or #o.sigTrack == 0 then
							e = "sigTrack is not a track name"
						elseif not trackPart(m, o.sigTrack) then
							e = `sigTrack {o.sigTrack}: the template has no Anim part on that track (an AnimPart here would `
								.. "turn a generic placement moment into an empty one, D5 1.3)"
						end
					end
				end
				if e then
					invalid(`{w}: {e}`)
					okAll = false
				else
					pieces[(if o.group == "Motion" then "M:" else "S:") .. o.piece] = true
					table.insert(objs, o)
				end
			end
			-- MOTION warnings (RV3 F11; a warning, never a refusal): a mover BuildingMotion would never move, or a LAYER2
			-- row of this building with no part to move
			local rows = {}
			for _, row in Plan.LAYER2[id] or {} do
				rows[row.part] = true
			end
			for _, o in objs do
				if o.group == "Motion" and not rows[o.piece] then
					out(`MOTION {where}: mover {o.piece} has no row in MotionPlan.LAYER2.{id}; it will import and stay still`)
				end
			end
			for part in rows do
				if not pieces["M:" .. part] then
					out(`MOTION {where}: MotionPlan.LAYER2.{id} row {part} has no Motion piece in this manifest; it will not move`)
				end
			end
			if okAll then
				table.insert(jobs,{ set = set, prefix = prefix, id = id, model = m, objs = objs, baseMesh = baseMesh, baseSm = baseSm })
			end
		end
	end
	if bad > 0 then
		out(`REFUSED: {bad} problem(s) found; nothing was changed`)
		return finish()
	end

	-- 2. build
	local meshes: { [string]: { string } } = {}
	local setOrder = {}
	for _, job in jobs do
		local m: Model = job.model
		local removed = strip(m, job.set)
		local baseMesh: BasePart, baseSm: SpecialMesh = job.baseMesh, job.baseSm
		local nS, nM, tris = 0, 0, 0
		for _, o in job.objs do
			local holder = m:FindFirstChild(o.group)
			if not (holder and holder:IsA("Model")) then
				holder = Instance.new("Model")
				holder.Name = o.group
				holder:SetAttribute("AddOnGroup", job.set)
				holder.Parent = m
			end
			local p = Instance.new("Part")
			p.Name = if o.group == "Motion" then o.piece else "M14_" .. o.piece
			p.Anchored = true
			p.Size = Vector3.one
			p.CFrame = baseMesh.CFrame
			p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
			p.CanCollide = false -- before CanQuery: CanQuery can only be false on non-colliding parts
			p.CanQuery = false
			p.CanTouch = false
			p.CastShadow = false
			p.Color = Color3.fromRGB(o.color[1], o.color[2], o.color[3])
			local sm = Instance.new("SpecialMesh")
			sm.MeshType = Enum.MeshType.FileMesh
			sm.MeshId = job.prefix .. o.mesh
			sm.Scale = baseSm.Scale
			sm.Offset = baseSm.Offset
			if o.emissive then
				p.Material = Enum.Material.Neon
			else
				p.Material = Enum.Material.SmoothPlastic
				sm.TextureId = baseSm.TextureId -- the template's OWN Base texture (snow swap, PublishSwap)
			end
			sm.Parent = p
			if o.group == "Motion" then
				local pv = Vector3.new(o.pivot[1], o.pivot[2], o.pivot[3]) * baseSm.Scale + baseSm.Offset
				p.PivotOffset = CFrame.new(pv)
				p:SetAttribute("MotionPart", o.piece)
				nM += 1
			else
				nS += 1
			end
			if o.sigTrack then
				-- rides the track in the placement moment. Signature poses a track about the part's PivotOffset and the
				-- track's keys also SCALE (the estate's levels squash 0.62 -> 1.05), so the piece takes the track part's own
				-- pivot to move exactly with it (MC2 PLAY finding). A mover keeps its motion pivot in MotionPivot (art space;
				-- BuildingMotion maps it through the SpecialMesh like a stage node's pivot, so it follows Grid.fitModel too).
				local tp = trackPart(m, o.sigTrack) :: BasePart
				p.PivotOffset = p.CFrame:ToObjectSpace(tp:GetPivot())
				p:SetAttribute("AnimPart", o.sigTrack)
				if o.group == "Motion" then
					p:SetAttribute("MotionPivot", Vector3.new(o.pivot[1], o.pivot[2], o.pivot[3]))
				end
			end
			p:SetAttribute("AddOn", job.set)
			p:SetAttribute("Mesh", o.mesh)
			p:SetAttribute("Tris", o.tris)
			p:SetAttribute("Emissive", o.emissive == true)
			p.Parent = holder
			tris += o.tris
			if not meshes[job.set] then
				meshes[job.set] = {}
				table.insert(setOrder, job.set)
			end
			table.insert(meshes[job.set], job.prefix .. o.mesh)
		end
		retag(m)
		out(`{job.id}: {nS} static + {nM} moving piece(s), {tris} tris from {job.set}` .. (if removed > 0 then ` (replaced {removed})` else ""))
	end
	for _, set in setOrder do
		out(`MESHES {set}: {table.concat(meshes[set], ", ")}`)
	end
	if #setOrder > 0 then
		out("MESHES: Luau cannot see the files; each path must exist under <Studio content>/HAC/ (python tools/install_content.py)")
	end
	return finish()
end
