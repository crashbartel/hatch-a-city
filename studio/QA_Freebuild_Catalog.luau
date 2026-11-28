--!nocheck
-- QA_Freebuild_Catalog.luau (assignment 23, independent QA; claude-opus-5-5, 2026-11-12)
-- The check recipe behind docs/QA_FREEBUILD_CATALOG.md. Paste ONE block at a time into execute_luau (each block is a
-- separate call; long calls time out). LOCAL place only (asserts game.PlaceId == 0). Changes nothing in the place:
-- Play-mode blocks act on the in-memory store through ServerStorage.HAC_Debug; Edit blocks only read.
-- Notes learned while running it:
--  * BindableFunction returns are COPIES: HAC_Debug:Invoke("getProfile") is a snapshot, never the live profile.
--  * The real request path (Game.request) is rate-gated at 0.08 s per request, so bulk rolls go through a fresh copy of
--    the live Rules module (same source, Rules.apply(profile, "Hatch", ...)); a smaller sample goes through Game.request.

-- ============ BLOCK E1 (Edit): lineup, pool shapes, owners, Lantern Hill Estate ============
--[[
assert(game.PlaceId == 0)
local S = game.ReplicatedStorage.HAC.Shared
local Tuning, Eggs, B, Shop = require(S.Tuning), require(S.Eggs), require(S.Buildings), require(S.Shop)
local out = {}
local function p(...) local t = {...} for i = 1, select("#", ...) do t[i] = tostring(t[i]) end table.insert(out, table.concat(t, " ")) end
local keys = {} for k in Tuning.SHOP do table.insert(keys, k) end
-- M14 P3 S2: gem rows (Void, Christmas) have no .base; they sort after every coin row, by name (coin rows as before)
table.sort(keys, function(a, b) local x, y = Tuning.SHOP[a].base or math.huge, Tuning.SHOP[b].base or math.huge if x ~= y then return x < y end return a < b end)
p("rows", #keys, table.concat(keys, ","), "| ladder", table.concat(Tuning.SHOP_LADDER, ","))
local prev = -1
for _, k in Tuning.SHOP_LADDER do local r = Tuning.SHOP[k] p(k, r.egg, r.base, r.base > prev, Eggs.nameOf(r.egg), Eggs.isStarter(r.egg)) prev = r.base end
local RAR = {"Common","Uncommon","Rare","Legendary","Mythic","Celestial"}
local owners = {}
for e, t in Eggs.types do
  local c, th = {}, {}
  for _, w in t.weights do local b = B.byId[w.id] c[b.rarity] = (c[b.rarity] or 0) + 1 th[b.theme] = true
    if not t.starter then owners[w.id] = owners[w.id] or {} table.insert(owners[w.id], e) end end
  local sh = {} for _, r in RAR do if c[r] then table.insert(sh, r:sub(1,3)..c[r]) end end
  local ths = {} for k in th do table.insert(ths, k) end
  p(e, t.theme, "retired="..tostring(t.retired), table.concat(sh, "/"), "themes="..table.concat(ths, ","))
end
for id, l in owners do if #l > 1 then p("DUP_OWNER", id, table.concat(l, ",")) end end
return table.concat(out, "\n")
]]

-- ============ BLOCK E2 (Edit): displayOdds sums and equality with the roll table ============
--[[
local Eggs = require(game.ReplicatedStorage.HAC.Shared.Eggs)
local out = {}
for k, t in Eggs.types do
  local tot = 0 for _, w in t.weights do tot += w.weight end
  local d, sumB, sumR, bad = Eggs.displayOdds(k), 0, 0, 0
  for i, row in d.byBuilding do sumB += row.tenths if row.id ~= t.weights[i].id or math.abs(row.tenths - t.weights[i].weight * 1000 / tot) > 1e-9 then bad += 1 end end
  for _, r in d.byRarity do sumR += r.tenths end
  table.insert(out, ("%s sumB=%d sumR=%d inexact=%d"):format(k, sumB, sumR, bad))
end
return table.concat(out, "\n")
]]

-- ============ BLOCK E3 (Edit): catalog hygiene (names, families, signatures, art) ============
--[[
local B = require(game.ReplicatedStorage.HAC.Shared.Buildings)
local A = game.ReplicatedStorage.HAC.Assets.Buildings
local names, issues, n = {}, {}, 0
for _, id in B.order do
  local b = B.byId[id] n += 1
  if names[b.name] then table.insert(issues, "DUPNAME "..b.name) end names[b.name] = id
  if #b.name > 24 then table.insert(issues, "LONG "..id) end
  if not b.family then table.insert(issues, "NOFAM "..id) end
  if (b.rarity == "Mythic" or b.rarity == "Celestial") and (b.signature or "") == "" then table.insert(issues, "NOSIG "..id) end
  local m = A:FindFirstChild(id)
  if not m then table.insert(issues, "NOART "..id) else
    local meshes = 0 for _, d in m:GetDescendants() do if d:IsA("SpecialMesh") and d.MeshId ~= "" then meshes += 1 end end
    if id:match("^%a%a_") and (meshes == 0 or m:GetAttribute("Placeholder") ~= false) then table.insert(issues, "NOMESH/PH "..id) end
  end
end
return n.." buildings; issues: "..table.concat(issues, "; ")
]]
-- (then on disk: every rbxasset://HAC/<theme>_v1/<id>_Base.mesh exists in the running Studio's content/HAC folder)

-- ============ BLOCK S0 (Server, Play): fresh copy of the live Rules + bulk hatch through Rules.apply("Hatch") ============
--[[
assert(game.PlaceId == 0)
local SF = game.ReplicatedStorage.HAC.Shared
local Shared = {}
for _, n in { "Config", "Buildings", "Eggs", "Joy", "Blueprint", "Grid", "Decor", "Wishes", "Tuning", "Economy", "Shop", "CityLevel", "Land", "Footprint" } do Shared[n] = require(SF[n]) end
local Rules = require(game.ServerScriptService.HAC.Rules) Rules.init(Shared)
_G.QA23 = { Rules = Rules, Shared = Shared }
_G.QA23.run = function(eggType, N, seed)
  local rng, uid = Random.new(seed), 0
  local ctx = { now = 1e9, rand = function() return rng:NextNumber() end, newUid = function() uid += 1 return "u"..uid end, online = true, extra = { visitTargets = {}, selfUserId = 1, online = true } }
  local prof = Rules.newProfile(1e9 - 100) prof.cradles.unlocked = 1
  local counts, fails = {}, {}
  for i = 1, N do
    prof.cradles.slots[1] = { eggUid = "e"..i, eggType = eggType, startedAt = 0, readyAt = 0 }
    local r = Rules.apply(prof, "Hatch", { cradle = 1, eggUid = "e"..i }, ctx)
    if r.ok then counts[r.result.buildingId] = (counts[r.result.buildingId] or 0) + 1 else fails[r.err] = (fails[r.err] or 0) + 1 end
    if i % 2000 == 0 then prof.hatchLog = {} prof.storage = {} end
  end
  return counts, fails
end
return "ok"
]]
-- S1: for each egg of Eggs.RANDOM_ORDER: 4 seeds x 50,000 (eggs 1-3) or 4 x 25,000 (eggs 4-8); chi-square against
--     Eggs.displayOdds byBuilding tenths (df = buildings - 1; critical p = 0.01: df 9 = 21.67, df 11 = 24.73); count
--     Celestials, wrong-theme results and failures. S2: same at 50,000 for the 7 retired eggs + 3 starters + the 8 shop eggs
--     (seeds 777 + index), plus md_ / ct_ prefix counts. Victorian re-run with seeds 9001..9006 when one seed is high.

-- ============ BLOCK S3 (Server, Play): real Game.request path (grant -> LoadCradle x5 -> advanceClock -> Hatch x5) ============
--[[
local D = game.ServerStorage.HAC_Debug
local pl = game.Players:GetPlayers()[1]
local Q, Eggs = _G.QA23, _G.QA23.Shared.Eggs
Q.fresh = function()
  D:Invoke("resetProfile", pl) D:Invoke("cityXp", pl, 100000) D:Invoke("advanceClock", pl, 3600)
  for c = 1, 2 do D:Invoke("request", pl, "Hatch", { cradle = c }) end
end
Q.live2 = function(egg, batches)
  Q.fresh()
  local adv = math.max(Eggs.hatchSeconds(egg, false), Eggs.hatchSeconds(egg, true)) + 5
  local counts, errs, timers, n = {}, {}, {}, 0
  for _ = 1, batches do
    D:Invoke("grant", pl, { shelf = { egg, egg, egg, egg, egg } })
    local uids = {} for _, e in D:Invoke("getProfile", pl).shelf do if e.eggType == egg then table.insert(uids, e.eggUid) end end
    for c = 1, 5 do local u = uids[c] if u then
      local r = D:Invoke("request", pl, "LoadCradle", { cradle = c, eggUid = u })
      if r.ok then local s = D:Invoke("getProfile", pl).cradles.slots[c] timers[s.readyAt - s.startedAt] = (timers[s.readyAt - s.startedAt] or 0) + 1
      else errs["load:"..tostring(r.err)] = (errs["load:"..tostring(r.err)] or 0) + 1 end end end
    D:Invoke("advanceClock", pl, adv)
    for c = 1, 5 do local r = D:Invoke("request", pl, "Hatch", { cradle = c })
      if r.ok then counts[r.result.buildingId] = (counts[r.result.buildingId] or 0) + 1 n += 1
      else errs["hatch:"..tostring(r.err)] = (errs["hatch:"..tostring(r.err)] or 0) + 1 end end
  end
  return counts, errs, timers, n
end
return "ok" -- then: Q.live2("victorian", 12) etc. (3-4 eggs per call)
]]

-- ============ BLOCK S4 (Server, Play): fixture diff (raw save vs load vs second onLoad vs reconnect) ============
-- Q.dc = deep copy; Q.diff(a, b) lists: eggs by uid (type, cradle, startedAt, readyAt), placed items with pose, storage,
-- owned, stamps (existing keys equal; new keys must be 0), firstRandomDone (existing equal; new false), decorOwned,
-- land level, City xp/level (equal, or "backfilled" when the save had none), cradles.unlocked (never lower), retired
-- shop keys moved to shopLegacy byte-equal and gone from shop, new rows unchanged / 0, tutorial step, coins.
-- Q.fixture(name): now = advanceClock(0); raw = Fixtures.saves[name](now - SAVED_AGO, window) (built twice to prove it is
-- deterministic); offline Rules.onLoad on a copy (events), a second onLoad on the result (must change nothing);
-- loadFixture(name) -> snapshot; reconnect -> snapshot; return the three diffs. Run for all 23 Fixtures.saves names.

-- ============ BLOCK S5 (Server, Play): retired keys through the real BuyEgg request ============
-- After loadFixture("legacy_rich_collector") + setCoins(900000): for every key in {Green, Home, Shop, Garden, Cottage,
-- Market, Storybook, WildWest, Modern, Seaside, modern, sprout, Sprout, contemporary, suburban, Lantern, "", 5} and both
-- payload fields (key / family): request BuyEgg with a fresh nonce; record err, coins charged (negative = income tick),
-- shelf delta and whether shop / shopLegacy changed.

-- ============ BLOCK S6 (Server, Play): shop windows, ladder, limits, stale price, nonce, shelf full ============
-- 20,000 consecutive Shop.lineup windows: presence per row vs chance (z-score), qty histogram vs Tuning qty, Suburban
-- missing count. Shop.price(k, n) for n = 0..60 vs base * (1 + step * min(n, stepsMax)) rounded to 5, max <= WALLET_CAP.
-- Live: shopWindow(a window with Victorian qty 3 and Suburban qty 2) + setCoins: Victorian x4, Suburban x3 (limit),
-- Contemporary at price 999 (price_changed), same nonce x3 (one egg), shelf at SHELF_CAP (shelf_full), absent row
-- (not_in_stock), 1,000 coins vs Cyberpunk 1,500 (not_enough_coins).

-- ============ BLOCK S7 (Server, Play): fresh player, game clock, earned coins only ============
-- resetProfile; t0 = advanceClock(0); Hatch 1 + Place (3, 6); wait for slot 2 readyAt; Hatch 2 + Place (4, 6); poll every
-- 1 s (no debug coins) until coins >= Shop.priceFor(Suburban); BuyEgg; record game-clock seconds since t0.
-- Income: resetProfile; grant one C / R / L / M / Cel building; place far apart; setCoins 0; advanceClock 600 after each.
-- Stamp picks: resetProfile; grant stamps; BlueprintPick {book, id} at 49 / 50 (Celestial) and 40 (Mythic).

-- ============ BLOCK C1 (Client, Play): panel, odds view, Celestial marks, triple click ============
-- H = LocalPlayer.HAC_ClientDebug: openShop; shopInfo; state.shop.offers[i].odds vs Eggs.displayOdds(egg) (ids, tenths,
-- text); PlayerGui plates' HasCelestial attribute; Rows ScrollingFrame CanvasPosition 0 / 254 / 509 / 764 for captures;
-- user_mouse_input 3 left clicks 60 ms apart on Row_Medieval.BuyBox.BuyOn (instance_path); OddsButton of Row_Industrial;
-- read OddsView Line*.Text / Percent. Pedestals: screen_capture from (-128, 10, 0) at (-155.85, 4.5, 0); then
-- workspace.CurrentCamera.CameraType = Custom.

return nil
