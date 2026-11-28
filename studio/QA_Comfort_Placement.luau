-- QA-A Comfort build: placement readability + undo (docs/QA_COMFORT_PLACEMENT.md). Studio-only QA recipe.
-- NOT a module the game loads. Paste the blocks into execute_luau in a LOCAL Play session (HatchACity_local.rbxlx).
-- Keep each execute_luau call short; the blocks keep state in _G.qaA (client) and _G.qaAS (server) between calls.
-- Tool notes: execute_luau restores the CameraType it found at call start, so open the Plot / Build view with a REAL
-- (injected) click and measure inside one call. If a call starts while the view is open and the view closes inside
-- the call, the camera is put back to Scriptable afterwards: fix with task.delay(1.5, set Custom) before the next test.

--------------------------------------------------------------------------------------------------------------------
-- SERVER block (datamodel Server): helpers, busy fixture, profile snapshot / diff
--------------------------------------------------------------------------------------------------------------------
local SERVER = [==[
local S={} _G.qaAS=S
S.p=game.Players:GetPlayers()[1] S.hook=game.ServerStorage.HAC_Debug
function S.inv(cmd,a,b) return S.hook:Invoke(cmd,S.p,a,b) end
-- freebuild_mixed (land 3) + 11 Mythic / Celestial towers in rows z 4.5..7.5 (X3-like busy plot; X3's exact poses were
-- not recorded, this is a reconstruction that leaves (0.5, 4.5) free behind the windmill / spire)
function S.busy()
  local r=S.inv("loadFixture","freebuild_mixed")
  local ids={"md_aurora_tower","md_garden_spire","st_starlight_library","ww_goldwind_mill","ss_ferris_wheel","ss_coral_lighthouse","ad_crown_tower","st_beanstalk_house","ww_starfall_lodge","md_lantern_lofts","mv_skyhold_castle"}
  local spots={{0.5,7.5},{1.5,4.5},{2.5,4.5},{0.5,5.5},{1.5,5.5},{2.5,5.5},{3.5,5.5},{1.5,6.5},{2.5,6.5},{3.5,6.5},{4.5,6.5}}
  local st={} for _,id in ids do st[id]=(st[id] or 0)+1 end st.oak_tree=2
  S.inv("grant",{storage=st})
  local bad=0 for i,id in ids do local s=spots[i] local q=S.inv("request","Place",{kind="building",id=id,cx=s[1],cz=s[2],rot=0}) if not q.ok then bad+=1 end end
  return r.ok, bad
end
function S.snap()
  local P=S.inv("getProfile") local H=game:GetService("HttpService")
  local function poses(list) local t={} for _,it in list do table.insert(t,string.format("%s@%s,%s,%s",it.id,tostring(it.cx or (it.x+0.5)),tostring(it.cz or (it.z+0.5)),tostring(it.rot or (it.r or 0)*90))) end table.sort(t) return table.concat(t,"|") end
  return {items=poses(P.plot.items),decor=poses(P.plot.decor),storage=H:JSONEncode(P.storage),owned=H:JSONEncode(P.owned),xp=P.city.xp,level=P.city.level,
    distinct=H:JSONEncode(P.city.distinct),signatures=H:JSONEncode(P.city.signatures),peak=P.city.placedPeak,stamps=H:JSONEncode(P.stamps),
    coins=P.coins,lifetime=P.lifetimeCoins,land=P.land.level,decorOwned=H:JSONEncode(P.decorOwned)}
end
function S.diff(a,b) local out={} for k,v in a do if b[k]~=v then table.insert(out,k..": "..tostring(v).." -> "..tostring(b[k])) end end return table.concat(out,"\n") end
-- own geometric check (SAT on oriented footprints from Footprint.size; not Footprint.check)
function S.geom()
  local P=S.inv("getProfile") local FP=require(game.ReplicatedStorage.HAC.Shared.Footprint) local Land=require(game.ReplicatedStorage.HAC.Shared.Land) local T=require(game.ReplicatedStorage.HAC.Shared.Tuning)
  local b=Land.bounds(P.land.level,T) local R={}
  local function add(list,kind) for _,it in list do local cx=it.cx or it.x+0.5 local cz=it.cz or it.z+0.5 local a=math.rad(it.rot or (it.r or 0)*90) local w,d=FP.size(it.id,kind)
    local u={math.cos(a),math.sin(a)} local v={-math.sin(a),math.cos(a)} local pts={}
    for _,s in {{1,1},{1,-1},{-1,-1},{-1,1}} do table.insert(pts,{cx+u[1]*w/2*s[1]+v[1]*d/2*s[2],cz+u[2]*w/2*s[1]+v[2]*d/2*s[2]}) end
    table.insert(R,{id=it.id,pts=pts,axes={u,v}}) end end
  add(P.plot.items,"building") add(P.plot.decor,"decor")
  local function pr(r,ax) local mn,mx=1e9,-1e9 for _,p in r.pts do local x=p[1]*ax[1]+p[2]*ax[2] mn=math.min(mn,x) mx=math.max(mx,x) end return mn,mx end
  local function ov(a,c) for _,ax in {a.axes[1],a.axes[2],c.axes[1],c.axes[2]} do local a0,a1=pr(a,ax) local c0,c1=pr(c,ax) if a1<=c0+1e-6 or c1<=a0+1e-6 then return false end end return true end
  local pairs_,outside=0,0
  for i=1,#R do for j=i+1,#R do if ov(R[i],R[j]) then pairs_+=1 end end
    for _,p in R[i].pts do if p[1]<b.x0-1e-6 or p[1]>b.x1+1+1e-6 or p[2]<b.z0-1e-6 or p[2]>b.z1+1+1e-6 then outside+=1 break end end end
  return pairs_, outside, #R
end
return "server helpers ready"
]==]

--------------------------------------------------------------------------------------------------------------------
-- CLIENT block (datamodel Client): card sweep (bug A), occlusion + highlight sweep (bug B), pose / pointer log (bug C)
--------------------------------------------------------------------------------------------------------------------
local CLIENT = [==[
local Q={} _G.qaA=Q
local RS=game:GetService("RunService") local GS=game:GetService("GuiService") local UIS=game:GetService("UserInputService")
local lp=game.Players.LocalPlayer
Q.h=lp:WaitForChild("HAC_ClientDebug")
function Q.inv(...) return Q.h:Invoke(...) end
function Q.frames(n) for _=1,n do RS.RenderStepped:Wait() end end
function Q.inset() return GS:GetGuiInset() end
function Q.ov(a,b) return a[1]<b[3] and a[3]>b[1] and a[2]<b[4] and a[4]>b[2] end
function Q.find(name) for _,d in workspace:GetDescendants() do if d.Name==name then return d end end end
-- control blocks in viewport px (AbsolutePosition + GUI inset; the IgnoreGuiInset pin layer needs + inset as well)
function Q.ctlRects()
  local pg=lp.PlayerGui local root=pg.HAC_Hud.Root local ins=Q.inset() local out={}
  local function add(o) if o and o.Visible and o.AbsoluteSize.X>0 then local p=o.AbsolutePosition+ins table.insert(out,{p.X,p.Y,p.X+o.AbsoluteSize.X,p.Y+o.AbsoluteSize.Y,o.Name}) end end
  add(root:FindFirstChild("ConfirmBar")) add(root:FindFirstChild("DoneBar")) add(root:FindFirstChild("UndoBar")) add(pg.HAC_Pins:FindFirstChild("SelectBar"))
  return out
end
-- independent card check: GhostMark rect from AbsolutePosition/AbsoluteSize, safe area = HAC_Hud.Root, plate projected here
function Q.own()
  local pg=lp.PlayerGui local m=pg.HAC_Pins:FindFirstChild("GhostMark") if not m then return {exists=false} end
  local ins=Q.inset() local cam=workspace.CurrentCamera local vp=cam.ViewportSize
  local p,s=m.AbsolutePosition+ins,m.AbsoluteSize local r={p.X,p.Y,p.X+s.X,p.Y+s.Y}
  local root=pg.HAC_Hud.Root local rp=root.AbsolutePosition+ins local rs=root.AbsoluteSize local safe={rp.X,rp.Y,rp.X+rs.X,rp.Y+rs.Y}
  local plate=Q.find("HAC_GhostPlate") local pr=nil
  if plate then local h=plate.Size/2 for _,sx in {1,-1} do for _,sz in {1,-1} do for _,sy in {1,-1} do local v=cam:WorldToViewportPoint(plate.CFrame:PointToWorldSpace(Vector3.new(h.X*sx,h.Y*sy,h.Z*sz))) if v.Z>0 then pr= pr and {math.min(pr[1],v.X),math.min(pr[2],v.Y),math.max(pr[3],v.X),math.max(pr[4],v.Y)} or {v.X,v.Y,v.X,v.Y} end end end end end
  local ctl=false for _,c in Q.ctlRects() do if Q.ov(r,c) then ctl=true end end
  return {exists=true,visible=m.Visible and pg.HAC_Pins.Enabled,rect=r,overPlate=pr~=nil and Q.ov(r,pr),overCtl=ctl,
    onScreen=r[1]>=0 and r[2]>=0 and r[3]<=vp.X and r[4]<=vp.Y,inSafe=r[1]>=safe[1]-0.5 and r[2]>=safe[2]-0.5 and r[3]<=safe[3]+0.5 and r[4]<=safe[4]+0.5}
end
function Q.bounds() local b=Q.inv("state").land.bounds return b.x0,b.x1,b.z0,b.z1 end
-- edge bands in 1/4-cell steps: porch = last two rows + 1/2 cell beyond; left / right / top = outermost cell + 1/2 beyond
function Q.poses(edge)
  local x0,x1,z0,z1=Q.bounds() local out={}
  local function rng(a,b) local t={} local v=a while v<=b+1e-9 do table.insert(t,v) v+=0.25 end return t end
  local X=rng(x0-0.5,x1+1.5) local Z=rng(z0-0.5,z1+1.5)
  if edge=="porch" then for _,cz in rng(z1-1,z1+1.5) do for _,cx in X do table.insert(out,{cx,cz}) end end
  elseif edge=="left" then for _,cx in rng(x0-0.5,x0+1) do for _,cz in Z do table.insert(out,{cx,cz}) end end
  elseif edge=="right" then for _,cx in rng(x1,x1+1.5) do for _,cz in Z do table.insert(out,{cx,cz}) end end
  elseif edge=="top" then for _,cz in rng(z0-0.5,z0+1) do for _,cx in X do table.insert(out,{cx,cz}) end end end
  return out
end
-- bug A sweep: ghost must be out in FREE mode (Snap quantizes the 1/4 steps away), e.g.
--   Q.inv("beginPlace","oak_tree",{mode="free",cx=3.5,cz=1.5,rot=105}); Q.inv("setViewport",844,390) for SIMULATED frames
Q.agg={}
function Q.sweep(label,poses,step)
  -- M15 (W8, RV5 F8): the card rule this sweep checks is the Top view's; in the walk view hook poses off the screen are
  -- replaced by the aim point. Open the Top view first (inside this call: the bridge resets the camera afterwards).
  if not Q.inv("placeInfo").plotView then Q.inv("aim","top",true) Q.frames(30) end
  local A=Q.agg[label] or {n=0,valid=0,hookFail=0,ownFail=0,mismatch=0,side={}} Q.agg[label]=A
  for i=1,#poses,(step or 1) do local p=poses[i]
    Q.inv("moveToPose",p[1],p[2]) Q.frames(2)
    local pi=Q.inv("placeInfo") local c=pi.card local o=Q.own()
    if pi.ghost and c then A.n+=1 if pi.ghost.valid then A.valid+=1 end A.side[c.side]=(A.side[c.side] or 0)+1
      if not (pi.cardVisible and c.onScreen and c.inSafeArea and not c.overPlate and not c.overControl) then A.hookFail+=1 end
      if not (o.visible and o.onScreen and o.inSafe and not o.overPlate and not o.overCtl) then A.ownFail+=1 end
      local d=0 for k=1,4 do d=math.max(d,math.abs(o.rect[k]-c.rect[k])) end if d>1.5 then A.mismatch+=1 end end
  end
  return A
end
-- bug B: rays camera -> plate centre / 4 corners / 8 ring points (Include = own Items; note: they hit the invisible,
-- queryable CollisionBox of each building, the visual parts are CanQuery = false) + the draw-through Highlight state
function Q.occl()
  local cam=workspace.CurrentCamera local plot=nil
  for _,p in workspace.HAC_World.Plots:GetChildren() do if p:GetAttribute("OwnerUserId")==lp.UserId then plot=p end end
  local plate=Q.find("HAC_GhostPlate") local ring=Q.find("HAC_LikesReach")
  local params=RaycastParams.new() params.FilterType=Enum.RaycastFilterType.Include params.FilterDescendantsInstances={plot.Items}
  local function hid(p) local o=cam.CFrame.Position return workspace:Raycast(o,(p-o)*0.999,params)~=nil end
  local res={centre=hid(plate.Position),corners=0,ring=0} local h=plate.Size/2
  for _,s in {{1,1},{1,-1},{-1,1},{-1,-1}} do if hid(plate.CFrame:PointToWorldSpace(Vector3.new(h.X*s[1],h.Y,h.Z*s[2]))) then res.corners+=1 end end
  if ring then local rad=ring.Size.Y/2 for k=0,7 do local a=k*math.pi/4 if hid(ring.Position+Vector3.new(math.cos(a)*rad,0,math.sin(a)*rad)) then res.ring+=1 end end end
  local function hl(part) local x=part and part:FindFirstChild("HAC_SeeThrough") return x and x.Enabled and x.DepthMode==Enum.HighlightDepthMode.AlwaysOnTop and x.Adornee==part end
  res.plateHL=hl(plate) res.ringHL=hl(ring)
  return res
end
-- bug C: per-frame pointer log (viewport px, in 48 px margin?) next to Placement's own pose log (HAC_PoseLog attribute)
Q.mlog={} Q.mlogOn=false
Q.mconn=RS.RenderStepped:Connect(function()
  if Q.mlogOn and #Q.mlog<6000 then local m=UIS:GetMouseLocation() local inM=false
    for _,c in Q.ctlRects() do if m.X>=c[1]-48 and m.X<=c[3]+48 and m.Y>=c[2]-48 and m.Y<=c[4]+48 then inM=true end end
    table.insert(Q.mlog,{t=os.clock(),x=m.X,y=m.Y,inM=inM}) end
end)
function Q.runStart() lp:SetAttribute("HAC_PoseLog",false) Q.frames(1) lp:SetAttribute("HAC_PoseLog",true) Q.mlog={} Q.mlogOn=true end
-- after an injected run (aim: hold >= 0.25 s outside the margin, then move onto a control): pose changes whose frame has
-- the pointer in the margin are split into pointer-driven (onControl = false: must be 0) and snap-backs (onControl = true).
-- One run per log, started with the pointer OUTSIDE the margin (the session used a multi-run splitter on still periods).
function Q.runEnd()
  Q.mlogOn=false local pi=Q.inv("placeInfo") lp:SetAttribute("HAC_PoseLog",false)
  local poses={} for _,e in pi.poseLog do if e.kind=="pose" then table.insert(poses,e) end end
  local function frameOf(t) for _,f in Q.mlog do if f.t>=t then return f end end end
  local drive,snap,land=0,0,0
  local entered=nil for _,f in Q.mlog do if f.inM then entered=f.t break end end
  for _,e in poses do local f=frameOf(e.t) if f and f.inM then if e.onControl then snap+=1 else drive+=1 end elseif entered and e.t<entered then land+=1 end end
  return drive,snap,land
end
return "client helpers ready"
]==]

return { SERVER = SERVER, CLIENT = CLIENT }
