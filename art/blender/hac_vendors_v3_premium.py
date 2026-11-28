"""Hatch a City - vendor figures v3, the PREMIUM EGGS seller (`premium`), M15 Part B, worker VN2.

Built on VN1's approved figure kit (gate G1, owner's yes 2026-11-22): this file IMPORTS art/blender/hac_vendors_v3.py
(read-only, never edited, never re-run with its own export) and reuses its figure numbers, pose maths, two-bone IK,
clip tools, exporters and its whole `--check` (the four stall clearance rules, the figure against itself, the game's
0.15 s blends, carry windows). At import time it registers `premium` in the kit's tables and points every output path
at its own folders, so the Standard set (art/export/vendors_v3/) is never touched.

Contract: docs/M15_PART_B_CONTRACT.md. Plan: docs/M15_PART_B_PLAN.md section 2. Report: docs/m15/VN2_vendor_premium.md.

THE FIGURE (shown size 6.70 to the head top, scale factor 1.0; Blender design axes x = his right, y = forward toward
the customer, z = up; origin = ground between the feet). 10 pieces (the game's cap today):
  Body    legs, pelvis, AND the display stand on the counter (gold plinth, velvet cushion, tassels, egg cup)
  Torso   plum waistcoat, cream shirt front, gold bow tie, buttons, watch chain        pivot waist (0, 0, 3.05)
  Head    tan block head, our face, curled moustache, dark hair under the hat         pivot neck  (0, 0, 5.15)
  ArmR/L  cream sleeve with a plum sleeve garter                                      shoulder
  ForeR/L cream sleeve, gold cuff band, white glove                                   elbow
  Hat     the tall plum top hat with its gold band (a piece: he tips it in `thanks`)   parent Head
  Dome    the glass dome over the gold egg (Part.Transparency 0.7 in the game)       parent Body
  Egg     the gold egg on the cushion, a white star on its back (it turns in `action`) parent Body
Hat top 7.58 (the rolled shutter is 7.8 above his feet).

Run HEADLESS only (the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_vendors_v3_premium.py -- <mode>
Modes: stats | build (export + clips + .blend, no renders) | all (build + renders) | renders | worst
Plain Python 3:
  python art/blender/hac_vendors_v3_premium.py --check    the kit's whole --check for premium + the hat / shutter check
  python art/blender/hac_vendors_v3_premium.py --clips    reach and hat-return diagnostics (no files)
"""
import os, sys, json, math

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_vendors_v3 as V            # noqa: E402  the approved kit, read-only (its __main__ never runs on import)

K = V.K
C = "premium"

# ------------------------------------------------------------------ outputs: our own folders (the kit's stay untouched)
V.SET = "vendors_v3_premium"
V.GEN = "art/blender/hac_vendors_v3_premium.py"
V.EXPORT = os.path.join(PROJ, "art", "export", V.SET)
V.EVID = os.path.join(PROJ, "evidence", "2026-11-22", "m15", "VN2")
V.SCRATCH = os.path.join(PROJ, "VN2_scratch")
V.BLEND = os.path.join(HERE, "hac_vendors_v3_premium.blend")
V.POSES = os.path.join(HERE, "hac_vendors_v3_premium_poses.json.gz")
V.MANIFEST = os.path.join(V.EXPORT, "manifest.json")
V.MOTION_JSON = os.path.join(V.EXPORT, "vendors_v3_premium_motion.json")
V.LUAU_DIR = os.path.join(V.EXPORT, "luau")
V.OBJ = os.path.join(V.EXPORT, "obj", "vendors_v3_premium.obj")
V.FBX = os.path.join(V.EXPORT, "fbx", "vendors_v3_premium.fbx")
V.RBX = os.path.join(V.EXPORT, "rbxmesh")
V.PALETTE_FILE = "hac_vendors_v3_premium_palette.png"
V.MESH_PREFIX = "rbxasset://HAC/vendors_v3_premium/"
V.MANIFEST_LUAU = os.path.join(V.LUAU_DIR, "VendorsV3ManifestPremium.luau")
if V.IN_BLENDER:
    V.TMP = os.path.join(V.SCRATCH, "tiles")

# ------------------------------------------------------------------ palette: the kit's 26 columns + premium (append only)
NEW_COLOURS = [
    ("pm_skin",        "C98B63", False),   # his tan skin (today's premium skin)
    ("pm_hair",        "3A2A25", False),   # hair, moustache, brows (today's)
    ("pm_purple",      "5A2D82", False),   # waistcoat (today's vest)
    ("pm_purple_dark", "3B1E57", False),   # top hat, trousers, lapels (today's)
    ("pm_velvet",      "7B3FA6", False),   # display cushion, garters (today's cushion)
    ("pm_gold",        "F0C04A", False),   # band, bow tie, buttons, egg, plinth (today's)
    ("pm_gold_dark",   "C08A2E", False),   # watch chain, egg underside
    ("pm_glass",       "CFE9F4", False),   # the dome's glass (drawn at Part.Transparency 0.6)
    ("pm_cheek",       "D9785E", False),   # cheeks on tan skin
    ("pm_egg",         "E2A21A", False),   # fix round 1 (RC5 S1): the egg's deeper gold (lands as gold behind the glass)
    ("pm_sleeve",      "E4DAF0", False),   # fix round 1 (RC5 S4): pale lavender shirt (sleeves, shirt front)
]
assert [n for n, _, _ in V.PALETTE[:26]] == [n for n, _, _ in K.PALETTE[:26]] and len(V.PALETTE) == 26
V.PALETTE = list(V.PALETTE) + NEW_COLOURS
K.PALETTE = list(V.PALETTE)
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
K.PALETTE_FILE = V.PALETTE_FILE
K.PALETTE_PATH = os.path.join(V.EXPORT, V.PALETTE_FILE)
K.EXPORT_ROOT = V.EXPORT
K.MESH_PREFIX = V.MESH_PREFIX
assert len(K.PALETTE) <= K.COLS == 64 and abs(K.scale() - 1.0) < 1e-9

# ------------------------------------------------------------------ his numbers (Blender design coords)
PROP_Z = V.PROP_Z                      # 2.872: bottom of anything standing on the slab
DS, ES = 1.25, 1.15                    # fix round 1 (RC5 S1): the plinth / cushion footprint x1.25, the egg and the dome
#                                        x1.15 (a x1.25 dome cannot be lifted clear of the egg within his arm's reach, 2.2)
SX, SY = -2.82, 1.80                   # the display stand's centre: at his LEFT hand, on the slab (f 1.15..2.75), 0.2 out
ZC = PROP_Z + 0.26                     # cushion top 3.132 (plinth 0.10 + cushion 0.12 + puff 0.04; heights not scaled)
EGG_R, EGG_SZ = 0.29 * ES, 1.3         # gold egg radius 0.3335, vertical stretch (half height 0.434)
CUP_H = 0.045 * ES
EGG_Z = ZC + CUP_H + EGG_R * EGG_SZ    # egg centre 3.617
DOME_R = 0.39 * ES                     # dome foot radius 0.4485 (glass 0.4255)
KNOB_TOP = ZC + 1.12 * ES              # 4.420
HAT_PIV = (0.0, 0.05, 6.42)            # brim centre, bottom (the hat sits 0.05 forward of the head centre)
BRIM = (1.05, 0.86)                    # brim radii x, y
CROWN = (0.80, 0.74, 0.84, 0.78)       # crown radii bottom x, y, top x, y
HAT_TOP = 7.58                         # top of the crown (shutter 7.8 above his feet; brief: <= 7.7)
GRIP_H = 0.56                          # hand centre above the knob top when he holds the dome
POLE_SIDE = [-1.0, 0.15, 0.0]          # his left elbow out to his side over the dome (an elbow-up pole put the
#                                        forearm in front of his face from the left oblique)
SHUTTER = {"z0": 0.05, "y_max": 7.70, "awning_y_max": 9.30}   # rolled shutter over f -1.05..-0.05 (z 0.05..1.05) at
#                                        y 7.8; awning further forward at 9.4 or more (SK1 P2.6); 0.1 kept under each
HAT_WALL_MARGIN = 0.20                 # the hat keeps the head's 0.2 to rule 3 without the head turn

_R, _L = None, None


def _arms():
    global _R, _L
    _R, _L = V.arm_rest(C, 1), V.arm_rest(C, -1)


V.ARMS[C] = {"alpha": 22.0, "beta": V.solve_beta(22.0, V.HAND_REST_Z)}     # the kit's counter rest (as Standard)
_arms()
P = V.P
V.CHARS = [C]                          # this generator builds and exports ONLY premium
V.LABELS[C] = "Premium Eggs"
V.CAPS = {C: 2100}
V.PIECES[C] = {
    "Body": (P((0, 0, 0)), None, False, 0.0),
    "Torso": (P((0, 0, V.WAIST)), "Body", False, 0.0),
    "Head": (P((0, 0, V.NECK)), "Torso", False, 0.0),
    "ArmR": (P(_R["S"]), "Torso", False, 0.0),
    "ArmL": (P(_L["S"]), "Torso", False, 0.0),
    "ForeR": (P(_R["E"]), "ArmR", False, 0.0),
    "ForeL": (P(_L["E"]), "ArmL", False, 0.0),
    "Hat": (P(HAT_PIV), "Head", False, 0.0),
    "Dome": (P((SX, SY, ZC)), "Body", False, 0.7),
    "Egg": (P((SX, SY, EGG_Z)), "Body", False, 0.0),
}
V.ORDER[C] = list(V.PIECES[C])
_o = V.ORDER[C]
assert len(_o) <= 10 and _o[:7] == V.FIGURE_PIECES
assert all(V.PIECES[C][n][1] is None or _o.index(V.PIECES[C][n][1]) < _o.index(n) for n in _o)
V.STALL_OF[C] = "egg_shop"
V.TOP_RANGE = (7.40, 7.70)             # kit: (7.15, 7.25) for the bun; premium's top is the hat (<= 7.7)

# the figure against itself: the kit's pairs without the Standard's egg, plus his hat, dome and egg
V.SELF_PAIRS = [("ForeR", "ForeL"), ("ForeR", "Torso"), ("ForeL", "Torso"), ("ForeR", "Head"), ("ForeL", "Head"),
                ("ArmR", "Head"), ("ArmL", "Head"), ("ArmR", "ArmL"), ("ForeR", "ArmL"), ("ForeL", "ArmR"),
                ("ArmR", "Torso"), ("ArmL", "Torso"),
                ("ForeR", "Hat"), ("ForeL", "Hat"), ("ArmR", "Hat"), ("Hat", "Head"), ("Hat", "Torso"),
                # fix round 1 (RC5): arms against the round glass are tested at VERTEX level (dome_tests, blend_check);
                # the oriented-box pairs over-reported there (0.17 to 0.58 of empty box corner)
                ("Dome", "Head"),
                ("Dome", "Torso"), ("Dome", "Hat")]   # the egg is inside the glass: arms are kept out of the glass (dense test)
# Roblox model space core boxes: the dome's glass body without its knob (the hand holds the knob); the egg as built
_dx, _dz = SX, -SY
V.SELF_CORE["Dome"] = ((_dx - 0.37 * ES, ZC, _dz - 0.37 * ES), (_dx + 0.37 * ES, ZC + 0.95 * ES, _dz + 0.37 * ES))
V.SELF_ALLOW = {("thanks", "ForeR-Hat"): 0.30}    # the hand holds the brim (the hat box is brim-wide)
V.SELF_GAP = {}

# ------------------------------------------------------------------ kit places that hard-code `standard`, overridden
_KIT_PROP_BOXES = V.prop_boxes


def prop_boxes(c, shrink=0.01):
    """what stands still on his counter (the plinth + cushion, the egg cup), Roblox model space; hands never enter"""
    if c != C:
        return _KIT_PROP_BOXES(c, shrink)

    def bb(name, x0, x1, y0, y1, z0, z1):
        return (name, (x0 + shrink, z0 + shrink, -y1 + shrink), (x1 - shrink, z1 - shrink, -y0 - shrink))
    return [bb("display stand", SX - 0.48 * DS, SX + 0.48 * DS, SY - 0.48 * DS, SY + 0.48 * DS, PROP_Z, ZC),
            bb("egg cup", SX - 0.15 * ES, SX + 0.15 * ES, SY - 0.15 * ES, SY + 0.15 * ES, ZC, ZC + CUP_H)]


V.prop_boxes = prop_boxes


def mod_index():
    return "VendorsV3MotionDataPremium"


V.mod_index = mod_index
V.LUAU_HEADER = [
    "--!strict",
    "-- GENERATED by art/blender/hac_vendors_v3_premium.py (on VN1's kit art/blender/hac_vendors_v3.py) from",
    "-- art/export/vendors_v3_premium/vendors_v3_premium_motion.json (authored as Blender actions in",
    "-- art/blender/hac_vendors_v3_premium.blend). Do not edit by hand: change the generator and re-run.",
    "-- M15 Part B (VN2): the v3 PREMIUM EGGS seller (Assets.CharactersV3.premium) as { order, pieces, clips } exactly",
    "-- in the shape of VendorsV3MotionStandard; clips idle (loop), greet, thanks, shrug, action; `carry` per clip.",
    "-- Roblox axes, studs, model space of the character (origin = ground between the feet, front -Z).",
    "-- key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles about the pivot),",
    "--         scale (always 1 in this set), ease (of the segment that starts at this key) }; values clamp outside.",
    "-- Pose (each frame, `order` order): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz))",
    "--   * CFrame.new(-pivot); world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece].",
    "-- Split (a ModuleScript holds at most 200,000 characters): VendorsV3MotionDataPremium (index) requires",
    "-- VendorsV3MotionPremium, which requires VendorsV3MotionPremium<Clip> per clip; all SIBLINGS. To serve both",
    "-- sellers from one index, add `premium = require(script.Parent.VendorsV3MotionPremium)` to VendorsV3MotionData.",
]


def manifest_luau(man):
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    return ("-- GENERATED by art/blender/hac_vendors_v3_premium.py from art/export/vendors_v3_premium/manifest.json. Do "
            "not edit by hand.\n-- M15 Part B (VN2): the hac-characters/1 manifest of the v3 PREMIUM seller (for "
            "studio/ImportCharacters.luau, beside VendorsV3Manifest).\nreturn [==[" + compact + "]==]\n")


V.manifest_luau = manifest_luau


def patch_manifest(man):
    """the kit's convert() writes two set-specific strings; ours are set here and both files rewritten"""
    man["motion"] = os.path.basename(V.MOTION_JSON)
    man["transparency_rule"] = "\"transparency\" > 0: suggested Part.Transparency (premium Dome 0.7: the glass)"
    V.check_manifest_dict(man)
    V.write_text(V.MANIFEST, json.dumps(man, indent=1) + "\n")
    V.write_text(V.MANIFEST_LUAU, manifest_luau(man))
    return man


# ------------------------------------------------------------------ clips (Roblox axes; see the kit's sign notes)
key, RF, vadd = V.key, V.RF, V.vadd


def knob(h=GRIP_H):
    """a point h above the dome's knob top (Roblox model space)"""
    return V.bl2rbx([SX, SY, KNOB_TOP + h])


# HAND WINDOWS (data for the game's gate, CharacterPlan.carryGate): every stretch in which his left hand is off the
# counter working at the dome is ONE window of at most 1.2 s with `by` = the hand, so a greet / thanks / shrug or the
# action slot that arrives then WAITS until the hand is back up over its rest place (the game never blends from a hand
# over the dome: the upper arm is rolled up to 146 deg there, and a 0.15 s blend from it sweeps the hand through the
# slab and the glass). The idle window does not carry the dome (it is polished, it never moves); the action window
# contains the carry 0.38-1.10. The thanks window is the kit's (the hat in the hand). Written to the manifest AND the
# motion modules as `carry` (the field the game reads), replacing the hold list there.
WINDOWS = {"idle": [{"piece": "Dome", "by": "ForeL", "t0": 2.4, "t1": 3.58}],      # fix round 1: 1.18 s, 0.02 under
           "action": [{"piece": "Dome", "by": "ForeL", "t0": 0.06, "t1": 1.24}]}   # the gate's 1.2 (RC5: no float tie)
WINDOW_MARGIN = 0.02


def derive_busy(tr, side=-1):
    """fix round 1 (RC5): the idle's busy window = from its hand window's start to the first moment after the window
    when that hand is back at rest (both arm pieces at their rest keys); so a window edit cannot leave the hold short"""
    w = WINDOWS["idle"][0]
    fore = V.ARM_OF[side][1]
    H0 = V.arm_rbx(C, side)["H0"]
    t = w["t1"]
    while t < 7.0:
        if V.vlen(V.vsub(V.hand_point(C, tr, side, t), H0)) < 0.005:      # the hand is back on its rest place
            return [{"piece": fore, "t0": w["t0"], "t1": round(t, 2)}]
        t = round(t + 0.01, 2)
    raise AssertionError("the idle hand never comes back to rest")


_KIT_CARRY_WINDOWS = V.carry_windows


def carry_windows(c, clip):
    if c == C and clip in WINDOWS:
        return [dict(w) for w in WINDOWS[clip]]
    return _KIT_CARRY_WINDOWS(c, clip)


V.carry_windows = carry_windows
_KIT_LUAU_CLIP = V.luau_clip


def luau_clip(m, c, cn):
    """the kit's clip module, with `carry` = carry_windows (the kit writes the hold list there)"""
    text = _KIT_LUAU_CLIP(m, c, cn)
    cw = ",".join('{piece="%s",by="%s",t0=%s,t1=%s}' % (w["piece"], w["by"], V.num(w["t0"]), V.num(w["t1"]))
                  for w in carry_windows(c, cn))
    head, rest = text.split(",carry={", 1)
    return head + ",carry={" + cw + "},tracks={" + rest.split("},tracks={", 1)[1]


V.luau_clip = luau_clip


GLASS = [(0.0, 0.39), (0.06, 0.39), (0.06, 0.37), (0.62, 0.37), (0.82, 0.30), (0.93, 0.17), (0.98, 0.0)]
GLASS = [(h * ES, r * ES) for h, r in GLASS]        # the dome's revolved profile (height above its foot, ring radius)
KNOB_C, KNOB_R = KNOB_TOP - 0.08 * ES, 0.08 * ES
COS12 = math.cos(math.pi / 12)
EDGE_N = [((2 * i + 1) * math.pi / 12) for i in range(12)]   # the 12-gon's edge normals (rings at 2 pi i / 12)


def glass_r(h):
    for (h0, r0), (h1, r1) in zip(GLASS, GLASS[1:]):
        if h0 <= h <= h1 and h1 > h0:
            return r0 + (r1 - r0) * (h - h0) / (h1 - h0)
    return 0.0


def dome_gap(p, knob=True):
    """signed gap (studs) of a point p given in the DOME'S REST frame (Roblox model coords): < 0 = inside the 12-sided
    glass solid or the knob; > 0 = outside (radial distance to the apothem inside the glass's height, vertical above)"""
    dx, h, dz = p[0] - SX, p[1] - ZC, p[2] + SY
    rp = max(dx * math.cos(a) + dz * math.sin(a) for a in EDGE_N)       # the 12-gon's "radius" of the point
    radial = rp - glass_r(h) * COS12 if 0.0 <= h <= GLASS[-1][0] else 9.0
    vertical = h - top_h(rp)                                             # over the dome's tapering top
    g = max(radial if radial < 9.0 else -9.0, vertical) if h >= 0.0 else max(-h, rp - GLASS[0][1] * COS12)
    k = math.sqrt(dx * dx + (p[1] - KNOB_C) ** 2 + dz * dz) - KNOB_R if knob else 9.0
    return min(g, k)


def top_h(rp):
    """the height of the glass's upper surface above a point at 12-gon radius rp (the tapering top, then the wall's top)"""
    up = [(h, r * COS12) for h, r in GLASS if h >= GLASS[3][0]]           # from the wall's top (0.62) to the apex
    if rp >= up[0][1]:
        return up[0][0] if rp <= up[0][1] + 1e-9 else -9.0
    for (h0, r0), (h1, r1) in zip(up, up[1:]):
        if r1 <= rp <= r0:
            return h0 + (h1 - h0) * (r0 - rp) / (r0 - r1)
    return GLASS[-1][0]


def glove_points(c, side):
    """the forearm + glove block (and the gold cuff) as a 9 x 5 x 5 grid of points, rest model space"""
    a = V.arm_rest(c, side)
    b = math.radians(a["beta"])
    w = [0.0, math.sin(b), math.cos(b)]
    pts = []
    for i in range(9):
        s_ = 0.05 + 1.2 * i / 8
        hw = 0.46 if 0.69 <= s_ <= 0.81 else V.FORE_W / 2
        for j in range(5):
            for k in range(5):
                x, h = -hw + 2 * hw * j / 4, -hw + 2 * hw * k / 4
                pts.append(V.bl2rbx(vadd(vadd(a["E"], V.vmul(a["v"], s_)), vadd([x, 0.0, 0.0], V.vmul(w, h)))))
    return pts


def fore_world(c, tr, side, t, T, pole):
    """the forearm's world matrix the kit's IK gives for hand target T and pole vector at time t (torso keys set)"""
    arm, _ = V.ARM_OF[side]
    A = V.arm_rbx(c, side)
    pcs = V.piece_table(c)
    W, _ = V.pose(c, pcs, tr, t)
    S = V.mapply(W[pcs[arm]["parent"]], A["piv_arm"])
    u, v, n, _ = V.ik_solve(S, T, pole)
    RFm = V.mmul(V.frame(v, n), V.mtrans(V.frame(A["v0"], A["n0"])))
    return V.mmul(V.mmul(V.mT(vadd(S, V.vmul(u, V.L1))), RFm), V.mT(V.vmul(A["E0"], -1)))


def touch_height(c, tr, side, t, x, z, pole, gap=0.02):
    """the lowest hand height at (x, z) for which no point of the glove is nearer the glass / knob than `gap`"""
    pts = glove_points(c, side)
    lo, hi = ZC + 0.3, ZC + 2.2
    for _ in range(26):
        mid = (lo + hi) / 2
        M = fore_world(c, tr, side, t, [x, mid, z], pole)
        g = min(dome_gap(V.mapply(M, q), knob=False) for q in pts)   # the knob may sit in the cupped glove
        if g >= gap:
            hi = mid
        else:
            lo = mid
    return hi


POLISH_C = (0.10, 0.22)                # circle centre: from the dome axis, toward him (x) and toward the customer (f)
POLISH_R = 0.175                       # 0.35 across (RC5 S3)


def prm_idle():
    """hands on the counter; ONE fidget of his own (fix round 1): he leans to the display, lays his gloved left hand ON
    the dome's front shoulder and polishes it in two circles 0.35 across (the glove kept 0.02 off the glass by a vertex
    test), lifts the hand, admires it with a tilt of the head and a satisfied nod"""
    c, d = C, 7.0
    w0, w1 = WINDOWS["idle"][0]["t0"], WINDOWS["idle"][0]["t1"]      # 2.40 .. 3.58: the hand is off the counter
    tr = V.new_tracks(c, d)
    tr["Torso"] = [key(0), key(1.2, rot=(-1.2, 0, -0.7)), key(2.3, rot=(-0.3, 0, 0)), key(2.6, rot=(-12, 3, 3)),
                   key(3.38, rot=(-12, 4, 3)), key(3.6, rot=(-3, 2, 1)), key(4.0, rot=(-1, 1, 0)), key(4.4),
                   key(6.2, rot=(-1.1, 0, 0.7)), key(d)]
    tr["Head"] = [key(0), key(1.0, rot=(-1, 0, 2)), key(2.3), key(2.6, rot=(-15, 14, 0)), key(3.38, rot=(-13, 16, 3)),
                  key(3.7, rot=(-6, 12, 6)), key(4.2, rot=(-3, 5, 9)), key(4.6, rot=(-4, 2, 6)),
                  key(4.85, rot=(-10, 0, 2)), key(5.05, rot=(-2, 0, 1)), key(5.25, rot=(-8, 0, 0)), key(5.6), key(d)]
    pole = POLE_SIDE
    cx, cz = SX + POLISH_C[0], -(SY + POLISH_C[1])
    t0p, n = 2.66, 16                                     # two circles, 0.045 s per step: 2.66 .. 3.38
    circ = []
    for i in range(n + 1):
        tt = round(t0p + 0.045 * i, 4)
        a = math.pi / 2 * i / 2
        x, z = cx + POLISH_R * math.cos(a), cz + POLISH_R * math.sin(a)
        circ.append((tt, [x, touch_height(c, tr, -1, tt, x, z, pole), z], "linear"))
    first, last = circ[0][1], circ[-1][1]
    wps = [(0.0, "rest", "linear"), (w0, "rest", "sine_inout"), (2.5, vadd(V.rest_up(c, -1, 1.45), [-0.15, 0.0, 0.0]), "sine_inout"),
           (2.6, vadd(first, [0.0, 0.3, 0.0]), "sine_out")] + circ + \
          [(3.45, vadd(last, [0.0, 0.35, 0.0]), "sine_inout"), (w1, vadd(V.rest_up(c, -1, 1.45), [-0.15, 0.0, 0.0]), "sine_out"),
           (3.7, "rest", "linear"), (d, "rest", "linear")]
    V.ik_arm(c, tr, -1, wps, [(0.0, "rest", "linear"), (2.5, "rest", "sine_inout"), (2.6, pole, "linear"),
                              (3.45, pole, "sine_inout"), (w1, "rest", "linear"), (d, "rest", "linear")], clip="idle")
    V.ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (d, "rest", "linear")], clip="idle")
    V.BUSY[C] = {"idle": derive_busy(tr)}
    return d, True, tr, []


CHEST = RF(0.95, 4.45, 1.30)           # his hand on his (right) chest, torso rest frame: the elbow stays out at his
#                                        side, so neither arm block folds into the waistcoat (a hand over the heart did)


def prm_greet():
    """a small bow from the waist, right hand to his chest; the left hand stays on the counter"""
    c, d = C, 1.2
    tr = V.new_tracks(c, d)
    tr["Torso"] = [key(0), key(0.28, rot=(-2, 0, 0)), key(0.55, rot=(-24, 0, 0)), key(0.8, rot=(-22, 0, 0)),
                   key(1.05, rot=(-1, 0, 0)), key(d)]
    tr["Head"] = [key(0), key(0.28, rot=(-2, 0, -4)), key(0.55, rot=(-14, 0, -3)), key(0.8, rot=(-13, 0, -3)),
                  key(1.05), key(d)]

    def chest(t):
        return V.world_point(c, tr, "Torso", t, CHEST)
    pr = [1.0, -0.3, -0.1]
    V.ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (0.1, V.rest_up(c, 1, 0.5), "sine_inout"), (0.3, chest, "sine_inout"),
                        (0.85, chest, "sine_inout"), (1.05, V.rest_up(c, 1, 0.5), "sine_out"), (1.2, "rest", "linear")],
             [(0.0, "rest", "sine_inout"), (0.3, pr, "linear"), (0.85, pr, "sine_inout"), (1.2, "rest", "linear")],
             clip="greet")
    V.ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (d, "rest", "linear")], clip="greet")
    return d, False, tr, []


HAT_GRIP = RF(1.37, 6.56, 0.10)       # his right hand beside the brim's right edge (head rest frame)
T_HAT0, T_HAT1 = 0.38, 1.0             # the hat is in his hand 0.62 s
HAT_LIFT = RF(0.0, 0.34, 0.10)          # the hat off his head: along his (nodding) head's own up, a little forward


def prm_thanks():
    """tips his top hat: he nods (his head comes forward, out from under the rolled shutter), his right hand takes the
    brim, lifts the hat off along his head's up axis and tips it toward the customer, sets it back exactly, lets go,
    and he straightens up. (Lifting first and nodding later would raise the crown into the shutter: there is 1.0 stud
    above his head top under it, and the crown is 1.16 tall.)"""
    c, d = C, 1.4
    tr = V.new_tracks(c, d)
    HG, TG = (-12, 0, -4), (-6, -3, -1)
    tr["Torso"] = [key(0), key(0.3, rot=TG), key(T_HAT0, rot=TG), key(0.62, rot=(-8, -3, -1)), key(0.8, rot=(-8, -3, -1)),
                   key(T_HAT1, rot=TG), key(1.3), key(d)]
    tr["Head"] = [key(0), key(0.3, rot=HG), key(T_HAT0, rot=HG), key(0.62, rot=(-15, 0, -4)), key(0.8, rot=(-15, 0, -4)),
                  key(T_HAT1, rot=HG), key(1.3), key(d)]

    def g(off=(0.0, 0.0, 0.0)):
        """a point of his head frame (the grip + off, in the head's rest axes), where it is at t"""
        return lambda t: V.world_point(c, tr, "Head", t, vadd(HAT_GRIP, list(off)))
    tip = vadd(HAT_LIFT, RF(0.0, -0.06, 0.18))
    pr = [1.0, -0.25, 0.35]
    V.ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (0.1, V.rest_up(c, 1, 0.6), "sine_inout"),
                        (0.3, g(RF(0.3, 0.0, 0.0)), "sine_inout"), (T_HAT0, g(), "sine_out"),
                        (0.52, g(HAT_LIFT), "sine_inout"), (0.62, g(tip), "sine_inout"), (0.8, g(tip), "sine_inout"),
                        (0.88, g(HAT_LIFT), "sine_inout"), (T_HAT1, g(), "sine_out"), (1.1, g(RF(0.3, 0.0, 0.05)), "sine_inout"),
                        (1.25, V.rest_up(c, 1, 0.6), "sine_out"), (1.4, "rest", "linear")],
             [(0.0, "rest", "sine_inout"), (0.3, pr, "linear"), (1.1, pr, "sine_inout"), (1.4, "rest", "linear")],
             clip="thanks", step=V.HOLD_STEP)
    V.ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (d, "rest", "linear")], clip="thanks")
    holds = [V.hold(c, tr, "Hat", "ForeR", T_HAT0, T_HAT1)]
    return d, False, tr, holds


def prm_shrug():
    """forearms out, shoulders up, head tilt (the kit's shrug, as Standard's)"""
    c, d = C, 1.5
    tr = V.new_tracks(c, d)
    o1, o2 = RF(2.85, 4.62, 0.75), RF(2.8, 4.55, 0.75)
    wps = [(0.0, "rest", "linear"), (0.12, V.rest_up(c, 1), "sine_inout"), (0.38, o1, "linear"), (1.0, o2, "sine_inout"),
           (1.28, V.rest_up(c, 1), "sine_out"), (1.4, "rest", "linear"), (1.5, "rest", "linear")]
    pr = [0.15, -1.0, 0.4]
    poles = [(0.0, "rest", "sine_inout"), (0.38, pr, "linear"), (1.0, pr, "sine_inout"), (1.4, "rest", "linear"),
             (1.5, "rest", "linear")]
    lift = V.scalar([(0.0, 0.0, "sine_inout"), (0.38, 0.1, "linear"), (1.0, 0.1, "sine_inout"), (1.4, 0.0, "linear")])
    tr["Torso"] = [key(0), key(0.38, rot=(-0.5, 0, 2)), key(1.0, rot=(-0.5, 0, 2)), key(1.4), key(d)]
    tr["Head"] = [key(0), key(0.38, rot=(-3, 0, -12)), key(1.0, rot=(-3, 0, -10)), key(1.4), key(d)]
    V.ik_arm(c, tr, 1, wps, poles, clip="shrug", lift=lift)
    # his left hand works beside the dome: out to the side and less forward, and back in BEFORE it comes down
    wl = [(0.0, "rest", "linear"), (0.12, V.rest_up(c, -1, 0.9), "sine_inout"), (0.24, RF(-2.0, 4.7, 0.8), "sine_inout"),
          (0.38, RF(-2.75, 4.66, 0.5), "linear"), (1.0, RF(-2.7, 4.58, 0.5), "sine_inout"),
          (1.18, RF(-1.85, 4.6, 0.85), "sine_inout"), (1.3, V.rest_up(c, -1, 0.9), "sine_inout"),
          (1.42, "rest", "linear"), (1.5, "rest", "linear")]
    V.ik_arm(c, tr, -1, wl, [(t, x if isinstance(x, str) else V.mirror(x), e) for t, x, e in poles], clip="shrug",
             lift=lift)
    return d, False, tr, []


T_DOME0, T_DOME1 = 0.26, 1.12          # fix round 1 (RC5 S2): the dome is off its seat 0.86 s (was 0.72)
LIFT = 0.80 * ES + 0.10                # the dome's foot clears the egg's top (+ its 0.06 rise) by 0.04


def prm_action():
    """THE REVEAL: his left hand lifts the glass dome off the gold egg and raises it out to his left with a flourish,
    his right arm opens ("ta-da"), the egg rises a little and turns to show the white star on its back, he sets the
    dome back over it (the star still showing through the glass), the egg turns back; a proud nod"""
    c, d = C, 3.2
    w0, w1 = WINDOWS["action"][0]["t0"], WINDOWS["action"][0]["t1"]      # 0.06 .. 1.24: the left hand is off the counter
    tr = V.new_tracks(c, d)
    tr["Torso"] = [key(0), key(0.2, rot=(-9, 4, 4)), key(0.4, rot=(-12, 2, 6)), key(0.7, rot=(-11, 0, 6)),
                   key(0.95, rot=(-12, 2, 6)), key(1.12, rot=(-9, 4, 4)), key(1.4, rot=(-2, 1, 0)), key(1.9, rot=(-1, 0, 0)),
                   key(2.9), key(d)]
    tr["Head"] = [key(0), key(0.2, rot=(-14, 14, 0)), key(0.45, rot=(-8, 12, 0)), key(0.7, rot=(-12, 10, 4)),
                  key(1.0, rot=(-14, 14, 0)), key(1.4, rot=(-6, 4, 5)), key(1.9, rot=(-4, 0, 8)), key(2.15, rot=(-9, 0, 4)),
                  key(2.35, rot=(-2, 0, 6)), key(2.55, rot=(-8, 0, 3)), key(2.9), key(d)]
    k0 = knob()
    up = vadd(k0, [0.10, LIFT, 0.10])                    # up, a little toward him (reach); the foot over the egg's top
    high, high2 = vadd(up, [-0.10, 0.04, 0.09]), vadd(up, [-0.06, 0.06, 0.04])   # held up; the flourish is in the tilt
    pu = [-0.4, 1.0, 0.2]
    V.ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (w0, "rest", "sine_inout"), (0.13, V.rest_up(c, -1, 1.3), "sine_inout"),
                         (0.21, vadd(k0, [0.0, 0.2, 0.0]), "sine_out"), (T_DOME0, k0, "sine_in"),
                         (0.32, vadd(k0, [0.0, 0.5, 0.0]), "linear"), (0.40, up, "sine_inout"),
                         (0.58, high, "sine_inout"), (0.80, high2, "sine_inout"), (0.98, up, "sine_inout"),
                         (1.04, vadd(k0, [0.0, 0.5, 0.0]), "linear"), (T_DOME1, k0, "sine_out"),
                         (1.17, vadd(k0, [0.0, 0.25, 0.0]), "sine_inout"),
                         (w1, V.rest_up(c, -1, 1.3), "sine_out"), (1.36, "rest", "linear"), (d, "rest", "linear")],
             [(0.0, "rest", "linear"), (0.13, "rest", "sine_inout"), (0.21, POLE_SIDE, "linear"),
              (0.40, pu, "sine_inout"), (0.98, pu, "sine_inout"), (1.17, POLE_SIDE, "sine_inout"),
              (w1, "rest", "linear"), (d, "rest", "linear")],
             clip="action", step=0.01)
    pr = [0.4, -1.0, 0.3]
    V.ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (0.1, "rest", "sine_inout"), (0.22, V.rest_up(c, 1, 0.6), "sine_inout"),
                        (0.42, RF(2.75, 5.0, 1.25), "sine_out"), (0.62, RF(2.95, 5.25, 1.15), "sine_inout"),
                        (0.85, RF(2.8, 5.1, 1.25), "sine_inout"), (1.12, RF(2.75, 5.0, 1.25), "sine_inout"),
                        (1.32, V.rest_up(c, 1, 0.6), "sine_out"), (1.45, "rest", "linear"), (d, "rest", "linear")],
             [(0.0, "rest", "linear"), (0.22, "rest", "sine_inout"), (0.42, pr, "linear"), (1.12, pr, "sine_inout"),
              (1.45, "rest", "linear"), (d, "rest", "linear")], clip="action")
    # the egg: rises 0.06 once the dome is up, turns half a turn, comes down before the dome returns, turns back
    h = (0, 0.06, 0)
    tr["Egg"] = [key(0), key(0.42), key(0.52, pos=h, rot=(0, 60, 0)), key(0.72, pos=h, rot=(0, 180, 0)),
                 key(0.88, pos=h, rot=(0, 180, 0)), key(0.96, rot=(0, 180, 0)), key(1.9, rot=(0, 180, 0)),
                 key(2.4, rot=(0, 0, 0)), key(d)]
    tilt = V.scalar([(T_DOME0, 0.0, "sine_inout"), (0.40, 0.0, "sine_inout"), (0.58, 7.0, "sine_inout"),
                     (0.80, -5.0, "sine_inout"), (0.98, 0.0, "linear"), (T_DOME1, 0.0, "linear")])
    off = [0.0, -(KNOB_TOP + GRIP_H - ZC), 0.0]
    holds = [V.carry(c, tr, "Dome", -1, T_DOME0, T_DOME1, off,
                     lambda t: V.axis_angle([0.0, 0.0, 1.0], math.radians(tilt(t))), step=0.01)]
    return d, False, tr, holds


V.CLIPS[C] = {"idle": prm_idle, "greet": prm_greet, "thanks": prm_thanks, "shrug": prm_shrug, "action": prm_action}
V.GESTURE[C] = {"idle": (2.66, 3.38, ["ForeL"]), "greet": (0.3, 0.85, ["ForeR"]), "thanks": (T_HAT0, T_HAT1, ["ForeR"]),
                "shrug": (0.38, 1.0, ["ForeR", "ForeL"]), "action": (0.40, 0.98, ["ForeL", "ForeR"])}
V.PEAKS[C] = {"idle": [(3.0, ["ForeL"], "polishes the dome")],
              "greet": [(0.6, ["ForeR"], "hand on his chest, bowing")],
              "thanks": [(0.7, ["ForeR", "Hat"], "hat tipped")],
              "shrug": [(0.7, ["ForeR", "ForeL"], "shrug")],
              "action": [(0.7, ["ForeL", "Dome"], "dome lifted"), (0.62, ["ForeR"], "ta-da"),
                         (1.3, ["Egg"], "the star shows")]}


# ------------------------------------------------------------------ the game's blends, generalised (kit: Egg only)
def blend_check(c, cm, obbs=None, src_step=0.05):
    """as the kit's blend_check, with two changes for pieces other than the Standard's egg: every piece but Body is
    tested (hat, dome and egg too), and a case inside a carry window follows the GAME's gate (CharacterPlan.carryGate):
    a piece in a hand with at most CARRY_WAIT left WAITS (the cut happens at the window's end, which is its own case),
    a piece on a prop SNAPS (takes the new clip's value, no blend). `strict` also runs the kit's reading (every case,
    carried pieces snapped) for information"""
    st = V.STALLS[V.STALL_OF[c]]
    obbs = obbs or V.self_obbs(c)
    pcs = cm["pieces"]
    _, vis0 = V.pose(c, pcs, {p: [key(0)] for p in V.ORDER[c]}, 0.0)
    base = {k: max(0.0, -v) for k, v in V.self_seps(obbs, vis0).items()}
    moving = [p for p in V.ORDER[c] if p != "Body"]
    geo = {p: sorted({tuple(round(x, 5) for x in v) for v in V.read_mesh_geo(os.path.join(V.RBX, V.oname(c, p) + ".mesh"))[0]})
           for p in moving}
    rest = {p: [0.0] * 6 for p in V.ORDER[c]}
    cases, deferred = [], 0
    for src in ("idle", "action"):
        clip = cm["clips"][src]
        wins = V.carry_windows(c, src)
        step = src_step if src == "idle" else V.ACTION_SRC_STEP
        for i in range(int(round(clip["duration"] / step)) + 1):
            ts = round(i * step, 4)
            act = [w for w in wins if w["t0"] <= ts < w["t1"]]
            hand = [w for w in act if w["by"] in ("ForeR", "ForeL")]
            game_waits = hand and max(w["t1"] - ts for w in act) <= V.CARRY_MAX + 1e-9 and len(hand) == len(act)
            snap = sorted({w["piece"] for w in act})
            for dst in V.ONE_SHOTS + (("action",) if src == "idle" else ()):
                if game_waits:
                    deferred += 1
                    cases.append((src, ts, dst, 0.0, snap, True))
                else:
                    cases.append((src, ts, dst, 0.0, snap, False))
    skip = V.carry_windows(c, "idle") + V.BUSY.get(c, {}).get("idle", [])
    skipped = 0
    for i in range(int(round(cm["clips"]["idle"]["duration"] / src_step))):
        t0 = round(i * src_step, 4)
        if V.in_windows(t0, skip):
            skipped += 1
            continue
        cases.append((None, 0.0, "idle", t0, [], False))
    res = {"cases": len(cases) - deferred, "deferred": deferred, "skipped": skipped,
           "stall": {k: (0.0, None) for k in ("counter", "slab", "wall", "R1", "R2", "R3", "slabBack")},
           "self": {}, "strict_stall": 0.0, "strict_self": {}, "travel": (0.0, None), "glass": (0.0, None)}
    armv = {p: geo[p] for p in ("ForeL", "ForeR", "ArmL", "ArmR")}
    for src, ts, dst, t0, snap, waits in cases:
        frm = V.vals_at(c, cm["clips"][src]["tracks"], ts) if src else rest
        piv0 = None
        for j in range(int(round(V.BLEND_TIME * 100)) + 1):
            s = j / 100.0
            u = min(1.0, s / V.BLEND_TIME)
            u = u * u * (3 - 2 * u)
            to = V.vals_at(c, cm["clips"][dst]["tracks"], t0 + s)
            vals = {p: (list(to[p]) if p in snap else [frm[p][k] + (to[p][k] - frm[p][k]) * u for k in range(6)])
                    for p in V.ORDER[c]}
            W = V.pose_vals(c, pcs, vals)
            tag = "%s %.2f -> %s%s s %.2f" % (src or "rest", ts, dst, (" %.2f" % t0) if not src else "", s)
            if not waits:      # how far a prop moves against its PARENT (hat on the head, dome and egg on the counter)
                #                in one blend: a carried piece flying loose would show here
                pv = {p: V.mapply(V.minv(W[pcs[p]["parent"]]), V.mapply(W[p], pcs[p]["pivot"]))
                      for p in ("Hat", "Dome", "Egg")}
                if piv0 is None:
                    piv0 = pv
                for p in pv:
                    dd = V.vlen(V.vsub(pv[p], piv0[p]))
                    if dd > res["travel"][0]:
                        res["travel"] = (dd, tag + " " + p)
            worst_here = 0.0
            for p in moving:
                for v in geo[p]:
                    q = V.mapply(W[p], v)
                    fwd, y = -q[2], q[1]
                    for bn in ("counter", "slab", "wall"):
                        dp = V._depth_in(q, *st["boxes"][bn])
                        worst_here = max(worst_here, dp)
                        if not waits and dp > res["stall"][bn][0]:
                            res["stall"][bn] = (dp, tag + " " + p)
                    r1 = fwd - st["r1_f"] if st["r1_y"][0] <= y < st["r1_y"][1] else 0.0
                    r2 = st["r2_y"] - y if fwd > st["r2_f"] else 0.0
                    r3 = st["r3_f"] - fwd
                    slo, shi = st["boxes"]["slab"]
                    sb = fwd - st["r2_f"] if slo[1] < y < shi[1] else 0.0
                    worst_here = max(worst_here, r1, r2, r3, sb)
                    if waits:
                        continue
                    for k_, val in (("R1", r1), ("R2", r2), ("R3", r3), ("slabBack", sb)):
                        if val > res["stall"][k_][0]:
                            res["stall"][k_] = (val, tag + " " + p)
            res["strict_stall"] = max(res["strict_stall"], worst_here)
            if not waits:      # fix round 1: arm vertices against the 12-sided glass (in the dome's frame)
                Mi = V.minv(W["Dome"])
                for p, pts in armv.items():
                    M = V.mmul(Mi, W[p])
                    for v in pts:
                        q = V.mapply(M, v)
                        dx, hh, dz = q[0] - SX, q[1] - ZC, q[2] + SY
                        if 0.0 <= hh <= GLASS[-1][0]:
                            g = max(dx * math.cos(a) + dz * math.sin(a) for a in EDGE_N) - glass_r(hh) * COS12
                            if -g > res["glass"][0]:
                                res["glass"] = (-g, tag + " " + p)
            for k, sep in V.self_seps(obbs, W).items():
                ex = max(0.0, -sep) - base[k]
                bucket = res["strict_self"] if waits else res["self"]
                if ex > bucket.get(k, (0.0, None, None))[0]:
                    bucket[k] = (ex, tag + (" (%s snapped)" % "+".join(snap) if snap else ""), src)
    return res


def print_blends(c, res):
    print("  %s, the game's 0.15 s blends (%d cases, each every 0.01 s: idle every 0.05 s and action every %.2f s into "
          "each one-shot (and idle into the action); rest into idle every 0.05 s except %d times inside busy windows, "
          "where the game holds rest; %d cases inside a hand carry window are WAITED OUT by the game (CharacterPlan."
          "carryGate, <= %.1f s) and counted at the window's end instead):"
          % (c, res["cases"], V.ACTION_SRC_STEP, res["skipped"], res["deferred"], V.CARRY_MAX))
    print("    stall worst: " + ", ".join("%s %.3f%s" % (k, v[0], (" (%s)" % v[1]) if v[0] > 0 else "")
                                         for k, v in res["stall"].items()))
    w = sorted(res["self"].items(), key=lambda kv: -kv[1][0])
    print("    against himself, worst beyond rest: " +
          (", ".join("%s %.3f (%s)" % (k, v[0], v[1]) for k, v in w[:5] if v[0] > 0.0005) or "none"))
    print("    largest move of a hat / dome / egg pivot within one blend: %.3f (%s)" % res["travel"])
    print("    arm vertices inside the dome's glass during a blend (vertex level, need 0): %.3f%s" % (
        res["glass"][0], (" (%s)" % res["glass"][1]) if res["glass"][1] else ""))
    ws = sorted(res["strict_self"].items(), key=lambda kv: -kv[1][0])
    print("    information, the kit's strict reading of the %d waited cases (cut at once, the dome snapped home): stall "
          "worst %.3f; self worst: %s" % (res["deferred"], res["strict_stall"],
                                          ", ".join("%s %.3f (%s)" % (k, v[0], v[1]) for k, v in ws[:3] if v[0] > 0.0005)
                                          or "none"))


def assert_blends(c, res):
    for k, v in res["stall"].items():
        assert v[0] == 0.0, (c, "blend", k, v)
    for k, v in res["self"].items():
        lim = V.SELF_ALLOW.get((v[2], k), V.SHOULDER_TOL if k in ("ArmR-Torso", "ArmL-Torso") else V.SELF_TOL)
        assert v[0] <= lim, (c, "blend: the figure goes through itself", k, v)
    assert res["travel"][0] <= 0.35, (c, "a prop moves too far in one blend (flies)", res["travel"])
    assert res["glass"][0] <= 0.0, (c, "blend: an arm goes into the glass", res["glass"])


V.blend_check = blend_check
V.print_blends = print_blends
V.assert_blends = assert_blends


# ------------------------------------------------------------------ NEW for premium: the hat, the shutter, the turn
def pose_turned(c, pieces, tracks, t, yaw):
    """the game's pose with the head turn: yaw (degrees) on Head in its parent's frame; the hat follows (its child)"""
    world = {}
    for p in V.ORDER[c]:
        pos, rot, _ = V.sample(tracks[p], t)
        piv = pieces[p]["pivot"]
        par = pieces[p]["parent"]
        base = world[par] if par else V.mid()
        if p == "Head" and yaw:
            L = V.mmul(V.mmul(V.mT(vadd(piv, pos)), V.mmul(V.mR((0, yaw, 0)), V.mR(rot))), V.mT(V.vmul(piv, -1)))
        else:
            L = V.local_of(piv, pos, rot)
        world[p] = V.mmul(base, L)
    return world


def hat_check(c, cm):
    """every 0.01 s of every clip (and with the game's +-30 deg head turn in idle and action every 0.02 s): the highest
    point over the rolled shutter's strip (z > 0.05) <= 7.70, anywhere <= 9.30 (awning), the hat's margin to rule 3"""
    st = V.STALLS[V.STALL_OF[c]]
    geo = {p: sorted({tuple(round(x, 5) for x in v) for v in V.read_mesh_geo(os.path.join(V.RBX, V.oname(c, p) + ".mesh"))[0]})
           for p in V.ORDER[c]}
    out = {}
    for name, clip in cm["clips"].items():
        n = int(round(clip["duration"] * V.FPS))
        r = {"back_top": (0.0, None), "top": (0.0, None), "hat_r3": (9.0, None), "hat_r3_turn": (9.0, None)}
        yaws = (0.0, -V.HEAD_TURN, V.HEAD_TURN) if name in ("idle", "action") else (0.0,)
        for f in range(n + 1):
            t = f / V.FPS
            for yaw in yaws:
                if yaw and f % 2:
                    continue
                W = pose_turned(c, cm["pieces"], clip["tracks"], t, yaw)
                for p in V.ORDER[c]:
                    if p not in ("Head", "Hat", "ArmR", "ArmL", "ForeR", "ForeL", "Dome", "Torso"):
                        continue
                    for v in geo[p]:
                        q = V.mapply(W[p], v)
                        if q[2] > SHUTTER["z0"] and q[1] > r["back_top"][0]:
                            r["back_top"] = (q[1], "%s %.2f s yaw %d" % (p, t, yaw))
                        if q[1] > r["top"][0]:
                            r["top"] = (q[1], "%s %.2f s yaw %d" % (p, t, yaw))
                        if p == "Hat":
                            m = -q[2] - st["r3_f"]
                            k_ = "hat_r3_turn" if yaw else "hat_r3"
                            if m < r[k_][0]:
                                r[k_] = (m, "%.2f s yaw %d" % (t, yaw))
        out[name] = r
    return out


def print_hat(c, res):
    print("  %s hat and shutter (every 0.01 s; with the +-%d deg head turn in idle and action every 0.02 s): highest point "
          "over the rolled shutter's strip (need <= %.2f), highest anywhere (awning, <= %.2f), the hat's margin to rule 3 "
          "(need >= %.2f without the turn, >= 0 with it):" % (c, V.HEAD_TURN, SHUTTER["y_max"], SHUTTER["awning_y_max"],
                                                              HAT_WALL_MARGIN))
    for name, r in res.items():
        print("    %-7s under shutter %.3f (%s) | top %.3f (%s) | hat R3 %.3f (%s)%s" % (
            name, r["back_top"][0], r["back_top"][1], r["top"][0], r["top"][1], r["hat_r3"][0], r["hat_r3"][1],
            "" if r["hat_r3_turn"][1] is None else " turned %.3f (%s)" % r["hat_r3_turn"]))


def assert_hat(c, res, man):
    assert man["characters"][c]["top"] <= SHUTTER["y_max"], (c, "hat top above 7.7", man["characters"][c]["top"])
    for name, r in res.items():
        assert r["back_top"][0] <= SHUTTER["y_max"], (c, name, "under the rolled shutter", r["back_top"])
        assert r["top"][0] <= SHUTTER["awning_y_max"], (c, name, "under the awning", r["top"])
        assert r["hat_r3"][0] >= HAT_WALL_MARGIN, (c, name, "hat too near the wall", r["hat_r3"])
        if r["hat_r3_turn"][1] is not None:
            assert r["hat_r3_turn"][0] >= 0.0, (c, name, "turned head: hat reaches the wall limit", r["hat_r3_turn"])


def dome_tests(c, cm):
    """fix round 1 (RC5), vertex level, every 0.01 s of every clip, in the DOME's own frame (it may be carried):
    (a) every forearm and upper-arm VERTEX against the 12-sided glass solid (depth inside; must be 0) and the knob
        (information: the glove holds it while carrying);
    (b) every egg vertex against the INSIDE of the glass, as the 12-gon's apothem per height (smallest margin, > 0)"""
    pcs = cm["pieces"]

    def geo(p):
        return sorted({tuple(round(x, 5) for x in v) for v in V.read_mesh_geo(os.path.join(V.RBX, V.oname(c, p) + ".mesh"))[0]})
    arms = {p: geo(p) for p in ("ForeL", "ForeR", "ArmL", "ArmR")}
    egg = geo("Egg")
    dense = {s: glove_points(c, s) for s in (1, -1)}       # fix round 1: the forearm + glove VOLUME (9 x 5 x 5 points)
    out = {}
    for name, clip in cm["clips"].items():
        r = {"glass": (0.0, None), "knob": (0.0, None), "egg": (9.0, None), "near": (9.0, None), "dense": (9.0, None),
             "polish": [9.0, -9.0]}
        for f in range(int(round(clip["duration"] * V.FPS)) + 1):
            t = f / V.FPS
            W, _ = V.pose(c, pcs, clip["tracks"], t)
            Mi = V.minv(V.mmul(W["Dome"], V.mid()))
            for p, pts in arms.items():
                M = V.mmul(Mi, W[p])
                for v in pts:
                    q = V.mapply(M, v)
                    dx, h, dz = q[0] - SX, q[1] - ZC, q[2] + SY
                    kg = math.sqrt(dx * dx + (q[1] - KNOB_C) ** 2 + dz * dz) - KNOB_R
                    if 0.0 <= h <= GLASS[-1][0]:
                        g = max(dx * math.cos(a) + dz * math.sin(a) for a in EDGE_N) - glass_r(h) * COS12
                        if -g > r["glass"][0]:
                            r["glass"] = (-g, "%s %.2f s" % (p, t))
                        if p.startswith("Fore") and g < r["near"][0]:
                            r["near"] = (g, "%s %.2f s" % (p, t))
                    if -kg > r["knob"][0]:
                        r["knob"] = (-kg, "%s %.2f s" % (p, t))
            for s, pts in dense.items():
                Mf = V.mmul(Mi, W[V.ARM_OF[s][1]])
                for v in pts:
                    g = dome_gap(V.mapply(Mf, v), knob=False)
                    if g < r["dense"][0]:
                        r["dense"] = (g, "%s %.2f s" % (V.ARM_OF[s][1], t))
                if name == "idle" and s == -1 and V.GESTURE[C]["idle"][0] <= t <= V.GESTURE[C]["idle"][1]:
                    gmin = min(dome_gap(V.mapply(Mf, v), knob=False) for v in pts)
                    r["polish"] = [min(r["polish"][0], gmin), max(r["polish"][1], gmin)]
            M = V.mmul(Mi, W["Egg"])
            for v in egg:
                q = V.mapply(M, v)
                dx, h, dz = q[0] - SX, q[1] - ZC, q[2] + SY
                if 0.0 <= h <= GLASS[-1][0]:
                    m = glass_r(h) * COS12 - max(dx * math.cos(a) + dz * math.sin(a) for a in EDGE_N)
                    if m < r["egg"][0]:
                        r["egg"] = (m, "%.2f s" % t)
        out[name] = r
    return out


def check():
    V.authored()
    print("[vendors_v3_premium] the kit's --check (art/blender/hac_vendors_v3.py, imported) on `premium`:")
    V.check()
    man = json.load(open(V.MANIFEST, encoding="utf-8"))
    m = json.load(open(V.MOTION_JSON, encoding="utf-8"))
    busy = derive_busy(m["characters"][C]["clips"]["idle"]["tracks"])
    assert man["characters"][C]["clips"]["idle"]["busy"] == busy, ("busy window not derived", busy)
    print("  %s windows: idle %s, action %s (each <= %.2f s); busy derived from the idle window: %s" % (
        C, WINDOWS["idle"], WINDOWS["action"], V.CARRY_MAX - WINDOW_MARGIN, busy))
    res = hat_check(C, m["characters"][C])
    print_hat(C, res)
    assert_hat(C, res, man)
    de = dome_tests(C, m["characters"][C])
    print("  %s the round, transparent dome, vertex level (every 0.01 s, the 12-sided glass in its own frame): arm "
          "vertices inside the glass (need 0) | nearest glove to the glass outside the knob | the knob inside a glove "
          "(holding it, information) | the egg's smallest margin inside the glass (need > 0):" % C)
    for n, r in de.items():
        print("    %-7s glass %.3f%s | forearm volume to the glass %.4f (%s) | near %s | knob %.3f%s | egg %.4f (%s)" % (
            n, r["glass"][0], (" (%s)" % r["glass"][1]) if r["glass"][1] else "", r["dense"][0], r["dense"][1],
            "%.3f (%s)" % r["near"] if r["near"][1] else "-", r["knob"][0], (" (%s)" % r["knob"][1]) if r["knob"][1] else "",
            r["egg"][0], r["egg"][1]))
        assert r["glass"][0] <= 0.0, (C, n, "an arm goes into the glass", r["glass"])
        assert r["dense"][0] >= 0.0, (C, n, "the forearm volume goes into the glass", r["dense"])
        if n == "idle":
            print("    idle    while he polishes (%.2f-%.2f s) the glove is %.3f to %.3f off the glass (on it, not in it)" % (
                V.GESTURE[C]["idle"][0], V.GESTURE[C]["idle"][1], r["polish"][0], r["polish"][1]))
            assert 0.0 <= r["polish"][0] and r["polish"][1] <= 0.06, (C, "the polish leaves the glass", r["polish"])
        assert r["egg"][0] > 0.0, (C, n, "the dome's glass cuts through the egg", r["egg"])
    for n in V.CLIP_NAMES:
        for w in man["characters"][C]["clips"][n]["carry"]:
            if w["by"] in ("ForeR", "ForeL"):
                assert w["t1"] - w["t0"] <= V.CARRY_MAX - WINDOW_MARGIN + 1e-9, (C, n, "hand window not 0.02 under 1.2", w)
    assert man["characters"][C]["pieces"]["Dome"]["transparency"] == 0.7
    assert os.path.exists(os.path.join(V.EXPORT, V.PALETTE_FILE))
    print("[vendors_v3_premium] check OK: premium %d / %d tris (%d pieces), hat top %.3f, every hand carry <= %.1f s" % (
        man["characters"][C]["tris"], V.CAPS[C], len(V.ORDER[C]), man["characters"][C]["top"], V.CARRY_MAX))


# ================================================================== Blender side
if V.IN_BLENDER:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    rot_xyz = K.rot_xyz
    H = V.HEAD_TOP

    def prm_body(b):
        V.kit_body(b, "pm_purple_dark", "eye")
        # the display stand (never moves): gold plinth, velvet cushion with a puff, gold tassels, the egg's gold cup
        b.cbox(SX, SY, 0.94 * DS, 0.94 * DS, PROP_Z, PROP_Z + 0.10, "pm_gold", c=0.11 * DS)
        b.cbox(SX, SY, 0.92 * DS, 0.92 * DS, PROP_Z + 0.10, PROP_Z + 0.22, "pm_velvet", c=0.17 * DS)
        b.cbox(SX, SY, 0.82 * DS, 0.82 * DS, PROP_Z + 0.22, ZC, "pm_velvet", c=0.15 * DS)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.ico((SX + sx * 0.415 * DS, SY + sy * 0.415 * DS, PROP_Z + 0.16), 0.055 * DS, "pm_gold", sub=1)
        b.cyl((SX, SY, ZC), 0.15 * ES, CUP_H, "pm_gold", sides=8)

    def prm_torso(b):
        W0, N0 = V.WAIST, V.NECK
        yF = V.TORSO_D / 2
        b.bounds(-1.15, 1.15, -yF, yF, W0, N0, "pm_purple")                          # the waistcoat block
        b.prism_y([(-0.46, N0), (0.46, N0), (0.0, 3.92)], yF, yF + 0.025, "pm_sleeve")   # shirt front in the V
        ang = math.degrees(math.atan2(0.46, N0 - 3.92))
        L = math.hypot(0.46, N0 - 3.92)
        for s in (-1, 1):                                                           # lapel edges
            b.box((s * 0.23, yF + 0.03, (N0 + 3.92) / 2), (0.08, 0.03, L), "pm_purple_dark", rot_xyz(y=-s * ang))
            b.box((s * 0.24, yF + 0.04, N0 - 0.1), (0.40, 0.05, 0.2), "white", rot_xyz(y=s * 22))   # collar points
            # waistcoat points below the waist
            b.prism_y([(s * 0.04, W0 + 0.02), (s * 0.50, W0 + 0.02), (s * 0.27, W0 - 0.14)], yF - 0.02, yF + 0.025,
                      "pm_purple")
        for z in (3.72, 3.47, 3.22):                                                # gold buttons
            b.ico((0.0, yF + 0.045, z), 0.055, "pm_gold", sub=1)
        b.box((0.55, yF + 0.02, 3.60), (0.40, 0.03, 0.05), "pm_purple_dark")          # watch pocket
        b.cyl((0.55, yF + 0.005, 3.70), 0.10, 0.04, "pm_gold", sides=8, R=rot_xyz(x=-90))   # the watch peeking out
        for a, c_ in (((0.03, yF + 0.05, 3.47), (0.28, yF + 0.06, 3.39)), ((0.28, yF + 0.06, 3.39), (0.50, yF + 0.04, 3.66))):
            V.seg(b, a, c_, 0.022, "pm_gold_dark", sides=4)                          # its chain
        yb = yF + 0.08                                                              # gold bow tie
        for s in (-1, 1):
            b.cone((s * 0.27, yb, 5.0), 0.12, 0.22, "pm_gold", sides=4, R=rot_xyz(y=-s * 90), rot=45)
        b.box((0, yb + 0.02, 5.0), (0.11, 0.09, 0.11), "pm_gold_dark")
        b.bounds(-0.55, 0.55, -yF - 0.025, -yF, 3.30, 3.42, "pm_purple_dark")         # back strap and its buckle
        b.bounds(-0.08, 0.08, -yF - 0.04, -yF, 3.28, 3.44, "pm_gold")

    def prm_face(b):
        yf = 0.68
        for s in (-1, 1):
            b.box((s * 0.26, yf + 0.02, 5.98), (0.15, 0.06, 0.24), "eye")              # eyes
            b.box((s * 0.26 - 0.03, yf + 0.05, 6.04), (0.055, 0.02, 0.07), "white")    # highlights
            b.box((s * 0.27, yf + 0.02, 6.20), (0.26, 0.05, 0.06), "pm_hair", rot_xyz(y=s * 8))   # brows
            b.box((s * 0.47, yf + 0.015, 5.60), (0.15, 0.04, 0.08), "pm_cheek")       # cheeks
            half = [(0.0, 5.70), (0.16, 5.68), (0.30, 5.70), (0.40, 5.76), (0.45, 5.85), (0.40, 5.90), (0.36, 5.84),
                    (0.29, 5.79), (0.16, 5.80), (0.0, 5.81)]                         # the curled moustache, one half
            pts = [(s * x, z) for x, z in half]
            if s < 0:
                pts = pts[::-1]
            b.prism_y(pts, yf - 0.01, yf + 0.07, "pm_hair")
        prof = []                                                                   # the smile under it
        for k in range(7):
            a = math.radians(-60 + 120 * k / 6)
            prof.append((0.17 * math.sin(a), 5.46 - 0.09 * math.cos(a) + 0.09))
        for k in range(7):
            a = math.radians(60 - 120 * k / 6)
            prof.append((0.14 * math.sin(a), 5.49 - 0.06 * math.cos(a) + 0.06))
        b.prism_y(prof, yf - 0.01, yf + 0.04, "mouth")

    def prm_head(b):
        V.kit_head_block(b, "pm_skin")
        prm_face(b)
        b.prism(K.oct_pts(0.0, -0.355, 1.56, 0.75, 0.3), 5.42, 6.48, "pm_hair")      # hair at the back and sides
        for s in (-1, 1):                                                          # sideburns
            b.bounds(min(s * 0.74, s * 0.79), max(s * 0.74, s * 0.79), 0.0, 0.36, 5.72, 6.48, "pm_hair")
        V.loft(b, [(6.40, 1.40, 1.28, 0.30, 0, 0), (H, 1.30, 1.18, 0.30, 0, 0)], "pm_hair")   # hair cap, inside the hat

    def prm_hat(b):
        x0, y0, z0 = HAT_PIV
        sy = BRIM[1] / BRIM[0]
        b.cyl((x0, y0, z0), BRIM[0], 0.07, "pm_purple_dark", sides=16, scale_=(1, sy, 1))            # brim
        b.cyl((x0, y0, z0 + 0.04), CROWN[0], HAT_TOP - z0 - 0.04, "pm_purple_dark", sides=14, r2=CROWN[2],
              scale_=(1, CROWN[1] / CROWN[0], 1))                                                    # crown
        b.cyl((x0, y0, z0 + 0.07), CROWN[0] + 0.02, 0.20, "pm_gold", sides=14, r2=CROWN[0] + 0.025,
              scale_=(1, CROWN[1] / CROWN[0], 1))                                                    # gold band
        b.ico((0.32, y0 + 0.74, z0 + 0.17), 0.075, "pm_velvet", sub=1, scale_=(1, 0.6, 1.3))         # an egg badge

    def prm_arm(side):
        def f(b):
            a, Mu, _ = V.arm_frames(C, side)
            h = V.ARM_W / 2
            V.gbox(b, Mu, (-h, -h, -V.L1 - 0.05), (h, h, V.ARM_TOP), (1, 1, 2), lambda *_: "pm_sleeve")
            V.tbox(b, Mu, (0, 0, -0.5), (V.ARM_W + 0.06, V.ARM_W + 0.06, 0.12), "pm_velvet")    # sleeve garter
        return f

    def prm_fore(side):
        def f(b):
            a, _, Mv = V.arm_frames(C, side)
            w = V.FORE_W
            V.tbox(b, Mv, (0, 0.375, 0), (w, 0.65, w), "pm_sleeve")                      # sleeve 0.05..0.70
            V.tbox(b, Mv, (0, 0.75, 0), (w + 0.06, 0.10, w + 0.06), "pm_gold")       # gold cuff band
            V.tbox(b, Mv, (0, 1.025, 0), (w, 0.45, w), "white")                      # white glove 0.80..1.25
            b.cyl(Mv @ Vector((-w / 2, 0, 0)), w / 2, w, "pm_sleeve", sides=8,
                  R=(Mv.to_3x3() @ Matrix.Rotation(math.radians(90), 3, "Y")))       # round elbow
        return f

    def prm_dome(b):
        cols = ["pm_gold", "pm_glass", "pm_glass", "pm_glass", "pm_glass", "pm_glass"]
        prof = [(r, h, cols[i] if i < len(cols) else None) for i, (h, r) in enumerate(GLASS[:-1])]
        n = 12
        rings = [[b.bm.verts.new((SX + r * math.cos(2 * math.pi * i / n), SY + r * math.sin(2 * math.pi * i / n), ZC + z))
                  for i in range(n)] for r, z, _ in prof]
        b._face(list(reversed(rings[0])), "pm_gold")
        for k in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                b._face((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]), prof[k][2])
        apex = b.bm.verts.new((SX, SY, ZC + GLASS[-1][0]))
        for i in range(n):
            b._face((rings[-1][i], rings[-1][(i + 1) % n], apex), "pm_glass")
        b.ico((SX, SY, KNOB_C), KNOB_R, "pm_gold", sub=1)

    def prm_egg(b):
        b.ico((SX, SY, EGG_Z), EGG_R, "pm_egg", sub=2, scale_=(1, 1, EGG_SZ), under="pm_gold_dark", cut=-0.75)
        b.cyl((SX, SY, EGG_Z - 0.18 * ES), 0.262 * ES, 0.08 * ES, "pm_purple", sides=12)          # purple band
        st = [(0, 0.18), (0.045, 0.045), (0.18, 0), (0.045, -0.045), (0, -0.18), (-0.045, -0.045), (-0.18, 0),
              (-0.045, 0.045)]
        st = [(x * ES, z * ES) for x, z in st]
        zz = EGG_Z + 0.07 * ES
        b.prism_y([(SX + x, zz + z) for x, z in st], SY - 0.30 * ES, SY - 0.235 * ES, "white")   # the star, on his side
        b.prism_y([(SX + x, zz + z) for x, z in st], SY + 0.235 * ES, SY + 0.30 * ES, "white")   # fix round 1: and the customer's

    V.BUILD[C] = {"Body": prm_body, "Torso": prm_torso, "Head": prm_head, "ArmR": prm_arm(1), "ArmL": prm_arm(-1),
                  "ForeR": prm_fore(1), "ForeL": prm_fore(-1), "Hat": prm_hat, "Dome": prm_dome, "Egg": prm_egg}

    # -------------------------------------------------------------- render helpers (renders only; nothing exported)
    def glass(obs):
        ob = obs[C]["Dome"]
        for i, m in enumerate(list(ob.data.materials)):
            g = m.copy()
            g.name = m.name + "_glass_render"
            bs = next(nn for nn in g.node_tree.nodes if nn.type == "BSDF_PRINCIPLED")
            bs.inputs["Alpha"].default_value = 1.0 - V.PIECES[C]["Dome"][3]
            for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND"),
                              ("use_transparency_overlap", False), ("use_backface_culling", True)):
                try:
                    setattr(g, attr, val)
                except Exception:
                    pass
            ob.data.materials[i] = g

    def build_standard(mats):
        """the approved Standard seller at rest, for the line-up and the shop view only (her own generator's builder
        functions, run in memory; nothing of hers is written)"""
        coll = bpy.data.collections.new("vn3_standard")
        coll.use_fake_user = True
        for p in V.ORDER["standard"]:
            b = K.Builder(V.oname("standard", p), V.PIECES["standard"][p][0])
            V.BUILD["standard"][p](b)
            b.finish(coll, mats)
        return coll

    def v2_figure(sc, x, cid="premium"):
        """today's v2 seller from its exported .mesh files and palette (read only), at the game's 6.70"""
        man = json.load(open(os.path.join(V.V2_EXPORT, "manifest.json"), encoding="utf-8"))["characters"][cid]
        s = V.GAME_HEIGHT / man["height"]
        img = bpy.data.images.load(os.path.join(V.V2_EXPORT, "hac_shopkeepers_v2_palette.png"), check_existing=True)
        m = bpy.data.materials.get("vn2_v2pal") or bpy.data.materials.new("vn2_v2pal")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = img
        tx.interpolation = "Closest"
        nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = 0.75
        nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
        emp = bpy.data.objects.new("v2_" + cid, None)
        emp.location = (x, 0, 0)
        emp.scale = (s, s, s)
        sc.collection.objects.link(emp)
        for p in man["order"]:
            if man["pieces"][p].get("transparency", 0) > 0.5:
                continue
            path = os.path.join(V.V2_EXPORT, "rbxmesh", man["pieces"][p]["mesh"])
            uvs, faces = K.read_mesh_uvs(path)
            Pts, _ = V.read_mesh_geo(path)
            me = bpy.data.meshes.new("v2_" + p)
            me.from_pydata([V.rbx2bl(q) for q in Pts], [], [tuple(f) for f in faces])
            uvl = me.uv_layers.new(name="UVMap")
            for poly in me.polygons:
                poly.use_smooth = False
                for li in poly.loop_indices:
                    uvl.data[li].uv = (uvs[me.loops[li].vertex_index][0], 0.5)
            me.materials.append(m)
            ob = bpy.data.objects.new("v2_" + p, me)
            ob.parent = emp
            sc.collection.objects.link(ob)

    def avatar(sc, x, y, h=V.GAME_HEIGHT, name="av"):
        """a plain grey stand-in for a player's avatar (classic blocky proportions, 6.7 tall), never shipped"""
        s, sw = h / 5.2, 0.8 * h / 5.2          # a real avatar is slimmer than the classic 4-wide stance
        grey, dark = (0.30, 0.31, 0.34), (0.20, 0.21, 0.24)
        parts = [((-1, -0.5, 0), (-0.02, 0.5, 2), grey), ((0.02, -0.5, 0), (1, 0.5, 2), grey),
                 ((-1, -0.5, 2), (1, 0.5, 4), dark), ((-2, -0.5, 2), (-1.02, 0.5, 4), grey),
                 ((1.02, -0.5, 2), (2, 0.5, 4), grey), ((-0.6, -0.6, 4.0), (0.6, 0.6, 5.2), dark)]
        for i, (lo, hi, col) in enumerate(parts):
            V.add_box(sc, "%s%d" % (name, i), (x + lo[0] * sw, y + lo[1] * sw, lo[2] * s), (x + hi[0] * sw, y + hi[1] * sw, hi[2] * s), col)

    def plate(sc, x, text):
        V.add_box(sc, "st_plate_%s" % text[:4], (x - 4.2, 2.45, 0.5), (x + 4.2, 2.57, 2.3), V.hex_lin("#FFFBF0"))
        cu = bpy.data.curves.new("plate", "FONT")
        cu.body = text
        cu.size = 0.95
        cu.align_x, cu.align_y = "CENTER", "CENTER"
        ob = bpy.data.objects.new("plate_text", cu)
        ob.data.materials.append(K.flat_material("vn2_plate_text", V.hex_lin("#C8414B")))
        ob.location = (x, 2.58, 1.4)
        ob.rotation_euler = (math.radians(90), 0, math.radians(180))
        sc.collection.objects.link(ob)

    def stall(sc, x0=-8.3, x1=24.3, sign=True, cut=False, shutter=True, standard_plate=True):
        """the refit Egg Shop counter in HIS figure frame (Blender: y forward): he stands at world z -8, so the counter
        (world z -16..16, slab 0.3 longer) runs from x -8.3 (his left) to +24.3, the Standard seller at x +16; the
        back wall; the rolled shutter over the strip behind him (y 7.8..8.8, f -1.05..-0.05); plain plates (stand-ins
        for SG1's sign kit)"""
        if cut:
            x1 = 0.4
        st = V.STALLS["egg_shop"]["boxes"]
        for name, col in (("counter", "#C98B5A"), ("slab", "#FFF6E8")):
            lo, hi = st[name]
            V.add_box(sc, "st_" + name, (x0 + (0.3 if name == "counter" else 0), -hi[2], lo[1]),
                      (x1 - (0.3 if name == "counter" and not cut else 0), -lo[2], hi[1]), V.hex_lin(col))
        V.add_box(sc, "st_wall", (x0 - 4, -1.35, 0.0), (x1 if cut else x1 + 4, -1.05, 8.6), V.hex_lin("#FBE7C6"))
        if shutter:
            V.add_box(sc, "st_shutter", (x0 - 1, -1.05, 7.8), (x1 if cut else x1 + 1, -0.05, 8.8), V.hex_lin("#B9C3CC"))
        if sign and not cut:
            plate(sc, 0.0, "Premium Eggs")
            if standard_plate:
                plate(sc, 16.0, "Standard Eggs")

    def turnaround(obs, path):
        V.assign(obs, "idle")
        tiles = []
        for i, (az, lab) in enumerate(((0, "front"), (35, "three-quarter"), (90, "side (his right)"), (180, "back"))):
            sc = V.render_scene("vn2_turn", (400, 560), samples=64)
            V.clean_light(sc)
            V.place(sc, "vn3_" + C)
            sc.frame_set(0)
            co = K.persp_camera(sc, (0, 0.6, 3.85), 30.0, 6.0, az)
            co.data.type = "ORTHO"
            co.data.ortho_scale = 8.6
            V.cam_text(sc, co, "premium v3 rest: %s" % lab, 8.6 * 400 / 560 / 2, 4.3, 0.24)
            p = os.path.join(V.TMP, "turn_%d.png" % i)
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        return V.stitch([tiles], path)

    def lineup(obs, path):
        V.assign(obs, "idle")
        sc = V.render_scene("vn2_lineup", (1600, 820), samples=64)
        V.clean_light(sc)
        V.place(sc, "vn3_" + C, 9.6)
        V.place(sc, "vn3_standard", 2.0)
        v2_figure(sc, -4.0)
        avatar(sc, -9.0, 0.0)
        sc.frame_set(0)
        for zz, col, nm in ((V.GAME_HEIGHT, (0.85, 0.15, 0.2), "bar67"), (SHUTTER["y_max"] + 0.1, (0.2, 0.35, 0.8), "bar78")):
            me = bpy.data.meshes.new(nm)
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((0, -1.5, zz), None, (21.0, 0.02, 0.03)))
            bm.to_mesh(me)
            bm.free()
            me.materials.append(K.flat_material("vn2_" + nm, col, emit=True))
            ob = bpy.data.objects.new(nm, me)
            ob.visible_shadow = False
            sc.collection.objects.link(ob)
        co = K.persp_camera(sc, (0.0, 0.0, 4.0), 60.0, 0.0, 0.0)
        co.data.type = "ORTHO"
        co.data.ortho_scale = 25.0
        V.cam_text(sc, co, "same scale (red line 6.70 = head top of both sellers and the player; blue line 7.80 = the rolled "
                   "shutter): v3 Premium (new) | v3 Standard (approved) | v2 Premium of today | a 6.7-stud player stand-in",
                   12.5, 25.0 * 820 / 1600 / 2, 0.28)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    # the G1 pairs' cameras (SK1 P2 / section 5), MIRRORED for his stand (world z -8, outer end on his left); figure
    # frame, Blender: y forward; world heights minus 0.4. The player stand-in stands where SK1's avatar stood, mirrored.
    CAMS = {
        "adult_eye5.6_10studs": ((1.0, 10.05, 5.2), (0.0, 0.05, 3.6)),
        "child_eye3.6_10studs": ((0.4, 10.05, 3.2), (0.0, 0.05, 3.2)),
        "high_phone_view": ((0.5, 8.85, 11.6), (-0.2, 0.05, 2.6)),
        "adult_eye5.6_20studs": ((2.0, 20.0, 5.2), (0.0, 0.0, 4.0)),
        "adult_eye5.6_40studs": ((4.0, 40.0, 5.2), (0.0, 0.0, 4.0)),
        "shop_both_sellers_18studs": ((8.0, 18.0, 5.2), (8.0, 0.0, 3.6)),
    }
    AVATAR_AT = (-5.2, 3.85)            # SK1 avatar beside her at 4.2 out, mirrored; 1 stud further out so it does not hide his display from the mirrored camera

    def play(obs, which, clip="idle", t=0.0, tag="rest", res=(1280, 720), std=False):
        V.assign(obs, clip, only=C)
        sc = V.render_scene("vn2_play", res, floor=V.hex_lin("#E9D9BC"), samples=48)
        V.place(sc, "vn3_" + C)
        if std:
            V.place(sc, "vn3_standard", 16.0)
        stall(sc)
        if which != "shop_both_sellers_18studs":
            avatar(sc, AVATAR_AT[0], AVATAR_AT[1])
        sc.frame_set(int(round(t * V.FPS)))
        eye, tgt = CAMS[which]
        V.look_camera(sc, eye, tgt)
        p = os.path.join(V.EVID, "VN2_3_play_%s_%s.png" % (which, tag))
        K.do_render(sc, p)
        bpy.data.scenes.remove(sc)
        V.assign(obs, "idle")
        return p

    KEYF = {"idle": [0.0, 2.5, 2.6, 2.75, 2.93, 3.11, 3.38, 3.6],
            "greet": [0.0, 0.1, 0.3, 0.45, 0.6, 0.85, 1.05, 1.2],
            "thanks": [0.0, 0.2, 0.38, 0.52, 0.7, 0.88, 1.0, 1.25],
            "shrug": [0.0, 0.2, 0.38, 0.7, 1.0, 1.2, 1.35, 1.5],
            "action": [0.2, 0.26, 0.4, 0.62, 0.8, 1.0, 1.12, 1.6]}
    OBL = {"idle": "oblL", "action": "oblL", "thanks": "oblR", "greet": "oblR"}

    def cam_view(sc, view, label):
        if view == "customer":
            co = V.look_camera(sc, (-0.6, 13.5, 5.2), (-0.6, 0.8, 4.4), fov_v=42.0)
            V.cam_text(sc, co, label, 0.38, 0.52, 0.06, dist=1.0)
        elif view in ("oblL", "oblR"):
            co = V.look_camera(sc, ((-6.5 if view == "oblL" else 6.5), 7.0, 5.2), (0.0, 0.0, 4.6), fov_v=42.0)
            V.cam_text(sc, co, "%s %s" % (view, label), 0.38, 0.52, 0.06, dist=1.0)
        elif view == "sideL":
            co = V.look_camera(sc, (-30.0, 0.5, 4.2), (0.0, 0.5, 4.2), ortho=7.8)
            V.cam_text(sc, co, "from his left " + label, 7.8 * 200 / 280 / 2, 3.9, 0.3)
        else:
            co = V.look_camera(sc, (30.0, 0.5, 4.2), (0.0, 0.5, 4.2), ortho=7.8)
            V.cam_text(sc, co, "side cut " + label, 7.8 * 200 / 280 / 2, 3.9, 0.3)
        return co

    def strip(obs, clip, path):
        times = KEYF[clip]
        V.assign(obs, clip, only=C)
        rows = []
        for view in ("customer", "side") + ((OBL[clip],) if clip in OBL else ()):
            row = []
            for i, t in enumerate(times):
                sc = V.render_scene("vn2_strip", (200, 280), floor=V.hex_lin("#E9D9BC"), samples=16)
                V.place(sc, "vn3_" + C)
                stall(sc, x0=-8.3, x1=8.0, sign=False, cut=(view == "side"))
                sc.frame_set(int(round(t * V.FPS)))
                cam_view(sc, view, "%s %.2fs" % (clip, t))
                p = os.path.join(V.TMP, "strip_%s_%s_%d.png" % (clip, view, i))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                row.append(p)
            rows.append(row)
        V.assign(obs, "idle")
        return V.stitch(rows, path)

    WORST = []                             # filled from --check's worst self pairs: (clip, t, views, note)

    def worst(obs, path):
        rows = []
        for clip, t, views, note in WORST:
            V.assign(obs, clip, only=C)
            row = []
            for view in views:
                sc = V.render_scene("vn2_worst", (300, 400), floor=V.hex_lin("#E9D9BC"), samples=32)
                V.place(sc, "vn3_" + C)
                stall(sc, x0=-8.3, x1=8.0, sign=False, cut=(view == "side"), shutter=False)
                sc.frame_set(int(round(t * V.FPS)))
                co = cam_view(sc, view, "%s %.2fs %s" % (clip, t, note))
                p = os.path.join(V.TMP, "worst_%s_%d_%s.png" % (clip, int(t * 100), view))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                row.append(p)
            rows.append(row)
        V.assign(obs, "idle")
        return V.stitch(rows, path)

    def renders(obs, mats, which="all"):
        os.makedirs(V.EVID, exist_ok=True)
        os.makedirs(V.TMP, exist_ok=True)
        glass(obs)
        if "vn3_standard" not in bpy.data.collections:
            build_standard(mats)
        out = []
        E = V.EVID
        if which == "quick":                 # fix round 1 iteration: the few views the review named
            out.append(turnaround(obs, os.path.join(E, "VN2_1_turnaround_premium_rest.png")))
            out.append(play(obs, "adult_eye5.6_20studs"))
            out.append(play(obs, "adult_eye5.6_10studs"))
            out.append(play(obs, "adult_eye5.6_10studs", "greet", 0.6, tag="greet0.60_bow_front"))
            out.append(play(obs, "adult_eye5.6_10studs", "idle", 3.0, tag="idle3.00_polish"))
            out.append(play(obs, "adult_eye5.6_10studs", "action", 0.75, tag="action0.75_reveal_peak"))
            out.append(play(obs, "adult_eye5.6_20studs", "action", 0.75, tag="action0.75_reveal_peak"))
        if which in ("all", "look"):
            out.append(turnaround(obs, os.path.join(E, "VN2_1_turnaround_premium_rest.png")))
            out.append(lineup(obs, os.path.join(E, "VN2_2_lineup_premium_standard_v2_player.png")))
            for w in ("adult_eye5.6_10studs", "child_eye3.6_10studs", "high_phone_view", "adult_eye5.6_20studs",
                      "adult_eye5.6_40studs"):
                out.append(play(obs, w))
            out.append(play(obs, "shop_both_sellers_18studs", std=True))
            for w in ("adult_eye5.6_10studs", "adult_eye5.6_20studs", "child_eye3.6_10studs", "high_phone_view"):
                out.append(play(obs, w, "action", 1.3, tag="action1.30_reveal_star"))
            out.append(play(obs, "adult_eye5.6_40studs", "action", 1.1, tag="action1.10_reveal"))
            out.append(play(obs, "adult_eye5.6_10studs", "idle", 3.35, tag="idle3.35_polish"))
            out.append(play(obs, "adult_eye5.6_20studs", "idle", 3.35, tag="idle3.35_polish"))
            out.append(play(obs, "adult_eye5.6_10studs", "thanks", 0.65, tag="thanks0.65_hat_tip"))
            out.append(play(obs, "child_eye3.6_10studs", "greet", 0.6, tag="greet0.60_bow"))
            out.append(play(obs, "adult_eye5.6_10studs", "shrug", 0.7, tag="shrug0.70"))
        if which in ("all", "look", "strips"):
            for clip in V.CLIP_NAMES:
                out.append(strip(obs, clip, os.path.join(E, "VN2_4_strip_premium_%s.png" % clip)))
        if which in ("all", "worst") and WORST:
            out.append(worst(obs, os.path.join(E, "VN2_5_worst_self_intersection_candidates.png")))
        return out

    def main(mode):
        sc, obs, mats = V.build()
        result = {"tris": V.stats(obs)}
        for r in V.REACH:
            if r[4] > r[5] - 0.15:
                print("[vn2] reach near the limit %-8s %-6s %s t=%.2f |target - shoulder| = %.3f (max %.2f)" % r)
        if mode == "stats":
            return result
        if mode in ("all", "build"):
            man = patch_manifest(V.convert(V.export(sc, obs)))
            result["top"] = man["characters"][C]["top"]
        V.parent_pieces(obs)
        V.author(obs)
        motion = V.read_back()
        motion["source"] = "art/blender/hac_vendors_v3_premium.blend (generator %s, on the kit art/blender/hac_vendors_v3.py)" % V.GEN
        result["motionWorst"] = V.verify(sc, obs, motion)
        if mode in ("all", "build"):
            V.write_text(V.MOTION_JSON, json.dumps(motion, indent=1) + "\n")
            V.write_motion_luau(motion)
            V.save_blend(sc)
        if mode in ("all", "renders", "strips", "worst", "look", "quick"):
            result["renders"] = renders(obs, mats, "all" if mode in ("all", "renders") else mode)
        return result

    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    _wf = os.path.join(PROJ, "VN2_scratch", "worst_views.json")
    if os.path.exists(_wf):
        WORST[:] = [tuple(x) for x in json.load(open(_wf, encoding="utf-8"))]
    if __name__ == "__main__":
        V.authored()
        RESULT = main(_argv[0] if _argv else "stats")
        print("[vn2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--clips" in sys.argv:
            A = V.authored()
            for r in V.REACH:
                if r[4] > r[5] - 0.2:
                    print("reach near limit %-8s %-6s %s t=%.2f |target - shoulder| = %.3f (max %.2f)" % r)
            d, loop, tr, holds = A[C]["thanks"]
            print("hat keys at the end of its hold:", [k for k in tr["Hat"] if abs(k["t"] - T_HAT1) < 1e-6])
            for n in V.CLIP_NAMES:
                d, loop, tr, holds = A[C][n]
                print(n, d, loop, {p: len(k) for p, k in tr.items()}, [(h["piece"], h["by"], h["t0"], h["t1"]) for h in holds])
        else:
            print(__doc__)
