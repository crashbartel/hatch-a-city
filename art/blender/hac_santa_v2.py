"""Hatch a City - Santa v2 (M14 Part 5 worker VA3): ONLY Santa's new piece (the ribboned gift egg), Santa's FULL clip
set re-authored for every piece the game shows (old v1 pieces + the new one), and a `nod` clip for both reindeer.
Contract: docs/M14_PART5_CONTRACT.md (sections 4, 5 "Art"). Brief: docs/m14/briefs/VA_character_art_brief.md (VA3).
Report: docs/m14/VA3_santa_v2.md. NOT imported into Studio by its author.

Santa's look is kept: his v1 meshes (art/export/santa_v1, generator hac_santa_v1.py) are NOT rebuilt or re-exported;
they are only READ (OBJ + manifest) to render and to verify the clips. The reindeer meshes (art/export/santa_corner_v1)
are read the same way.

New piece (one object = one .mesh, vertices in Santa's v1 MODEL space: origin = bottom centre of the 8 x 6 footprint,
front = Blender +Y = Roblox -Z, 1 unit = 1 stud):
  GiftEgg   cream egg, red ribbon (two crossing bands), red bow with a gold knot     parent: ArmL (his left arm)
            pivot = the egg's centre where it REST: INSIDE the sack (fully enclosed by the sack's body), so the rest
            pose (the mesh as exported, nothing posed) never shows it.  "scaled": true (scale keys hide it while the
            arm moves in greet / shrug and outside the gift moment of thanks).

Clips (authored in Roblox axes, written as Blender actions "<char>.<clip>.<Piece>", READ BACK from the fcurves):
  santa       idle 7.0 s loop (breathing sway, glances at his lantern which rocks on its post), greet 1.2 s (v1's wave
              and bounce), thanks 3.0 s (the gift: reaches into the sack, lifts the egg out, holds it out to the front,
              the egg is handed over (shrinks away), small hop), shrug 1.4 s (cheerful "oh well").
              Pieces keyed: Body Head ArmR ArmL GiftEgg Sack Lantern LanternLit (v1's Stall / Eggs are not keyed: the
              game drops them, src/client/Santa.luau).
  reindeer_a  nod 1.5 s  (looks up, one nod, ears flick, tail swish; ends in idle's first frame = rest)
  reindeer_b  nod 1.5 s  (lifts its head from the hay, one nod, back down; same)
  key = {t, pos (offset of the pivot from its rest, parent frame), rotDeg (CFrame.Angles about the pivot),
         scale (about the pivot), ease (of the segment starting at this key)}
  pose: local = CFrame.new(pivot + pos) * CFrame.Angles(rad x, rad y, rad z) * CFrame.new(-(scale * pivot)),
        SpecialMesh.Scale = scale; world[piece] = (world[parent] or modelCFrame) * local

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_santa_v2.py -- <mode>
Modes: all    build the egg, export OBJ / FBX, convert .mesh + manifest, author + read back + verify every clip,
              write motion json, Luau modules, Blender matrices, renders, save .blend
       look   build + clips + renders only (nothing exported)
Plain Python 3:
  python art/blender/hac_santa_v2.py --check   caps, meshes, palette columns, pivots, clips (rest / loop / lengths),
                                               the game pose formula == Blender's matrices on every frame, the egg
                                               hidden in the sack whenever it is visible outside the gift moment,
                                               both Luau modules byte-identical to the json
  python art/blender/hac_santa_v2.py --probe   print hand / egg positions of the thanks keys (authoring aid)
"""
import os, sys, json, math, struct

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only, re-pointed below (never edited)

SET = "santa_v2"
GEN = "art/blender/hac_santa_v2.py"
EXPORT = os.path.join(PROJ, "art", "export", SET)
LUAU_DIR = os.path.join(EXPORT, "luau")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "VA3")
BLEND = os.path.join(HERE, "hac_santa_v2.blend")
MATRICES = os.path.join(HERE, "hac_santa_v2_matrices.json")      # Blender's evaluated matrices, for --check
MANIFEST = os.path.join(EXPORT, "manifest.json")
MOTION_JSON = os.path.join(EXPORT, "santa_v2_motion.json")
MANIFEST_LUAU = os.path.join(LUAU_DIR, "SantaV2Manifest.luau")
MOTION_LUAU = os.path.join(LUAU_DIR, "SantaV2MotionData.luau")
OBJ = os.path.join(EXPORT, "obj", "santa_v2.obj")
FBX = os.path.join(EXPORT, "fbx", "santa_v2.fbx")
RBX = os.path.join(EXPORT, "rbxmesh")
PALETTE_FILE = "hac_santa_v2_palette.png"
MESH_PREFIX = "rbxasset://HAC/santa_v2/"
FORMAT = "hac-characters/1"
MOTION_FORMAT = "hac-characters-motion/1"
BUDGET = 250                      # contract: Santa's new pieces together
MAX_PIECES = 10
# read-only sources (never written)
V1_EXPORT = os.path.join(PROJ, "art", "export", "santa_v1")
V1_OBJ = os.path.join(V1_EXPORT, "obj", "santa_v1.obj")
V1_MANIFEST = os.path.join(V1_EXPORT, "manifest.json")
CO_EXPORT = os.path.join(PROJ, "art", "export", "santa_corner_v1")
CO_MOTION = os.path.join(CO_EXPORT, "corner_motion.json")
CO_MANIFEST = os.path.join(CO_EXPORT, "manifest.json")

# ------------------------------------------------------------------ palette: the new piece's own small palette
PALETTE = [
    ("s2_shell", "FFF1D6", False),        # egg shell, warm cream
    ("s2_shell_shade", "E9D3AE", False),  # shell underside
    ("s2_ribbon", "D7263D", False),       # ribbon + bow loops
    ("s2_gold", "F2C14E", False),         # bow knot
]
K.PALETTE = list(PALETTE)
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = set()
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9 and K.COLS == 64

# ------------------------------------------------------------------ Santa's pieces (Roblox model space of santa_v1)
# v1 pivots (asserted against art/export/santa_v1/manifest.json by --check)
V1_PIVOTS = {
    "Body": ([2.45, 0.0, -0.55], None), "Head": ([2.45, 3.3, -0.55], "Body"),
    "ArmR": ([3.37, 2.95, -0.55], "Body"), "ArmL": ([1.53, 2.95, -0.55], "Body"),
    "Sack": ([1.0, 0.0, -1.75], None), "Lantern": ([-3.45, 0.0, -1.75], None),
    "LanternLit": ([-2.93, 2.12, -1.75], "Lantern"),
}
EGG_C = [1.0, 0.58, -1.75]           # GiftEgg pivot = egg centre at rest, inside the sack (sack body centre y 0.6)
EGG_RX, EGG_RY = 0.29, 0.37          # shell half width / half height
SANTA_ORDER = ["Body", "Head", "ArmR", "ArmL", "GiftEgg", "Sack", "Lantern", "LanternLit"]
NEW_PIECES = {"GiftEgg": (EGG_C, "ArmL")}
SCALED = {"GiftEgg"}
# the sack's body (ico r 0.64, scale (1, 0.92, 0.95) Blender, centre z 0.6), shrunk to its faceted inradius
SACK_IN = {"c": [1.0, 0.6, -1.75], "r": [0.64 * 1.0 * 0.93, 0.64 * 0.95 * 0.93, 0.64 * 0.92 * 0.93]}
# left arm geometry (hac_santa_v1.limb): direction at rest (Roblox) and shoulder -> hand centre distance
ARM_OUT = 16.0
ARM_LEN = 0.98 + 0.37
HAND_R = 0.25


def arm_dir0(side):
    a = math.radians(ARM_OUT)
    return [side * math.sin(a), -math.cos(a), 0.0]


# ------------------------------------------------------------------ reindeer (object space of sc_reindeer_a / _b)
DEER_ORDER = ["Body", "Tail", "Head", "EarL", "EarR"]


def deer_pieces(obj):
    m = json.load(open(CO_MOTION, encoding="utf-8"))
    pcs = m["objects"][obj]["pieces"]
    return {p: ([round(v, 4) + 0.0 for v in pcs[p]["pivot"]], pcs[p].get("parent")) for p in DEER_ORDER}


CHARS = ["santa", "reindeer_a", "reindeer_b"]
DEER_OBJ = {"reindeer_a": "sc_reindeer_a", "reindeer_b": "sc_reindeer_b"}


def char_pieces(ch):
    if ch == "santa":
        d = dict(V1_PIVOTS)
        d["GiftEgg"] = (EGG_C, "ArmL")
        return {p: d[p] for p in SANTA_ORDER}
    return deer_pieces(DEER_OBJ[ch])


def char_order(ch):
    return SANTA_ORDER if ch == "santa" else DEER_ORDER


# ------------------------------------------------------------------ plain 4x4 maths (Roblox axes)
def m_id():
    return [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]


def m_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def m_t(v):
    m = m_id()
    m[0][3], m[1][3], m[2][3] = v
    return m


def m_s(s):
    m = m_id()
    m[0][0], m[1][1], m[2][2] = s
    return m


def m_rot(deg):
    """CFrame.Angles(rx, ry, rz) = Rx @ Ry @ Rz"""
    x, y, z = (math.radians(v) for v in deg)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    Rx = [[1, 0, 0, 0], [0, cx, -sx, 0], [0, sx, cx, 0], [0, 0, 0, 1]]
    Ry = [[cy, 0, sy, 0], [0, 1, 0, 0], [-sy, 0, cy, 0], [0, 0, 0, 1]]
    Rz = [[cz, -sz, 0, 0], [sz, cz, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    return m_mul(m_mul(Rx, Ry), Rz)


def m_inv_rigid(m):
    R = [[m[j][i] for j in range(3)] for i in range(3)]
    t = [-sum(R[i][k] * m[k][3] for k in range(3)) for i in range(3)]
    return [R[0] + [t[0]], R[1] + [t[1]], R[2] + [t[2]], [0, 0, 0, 1]]


def m_apply(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) + m[i][3] for i in range(3)]


def m_dir(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def euler_angles(m):
    """degrees (x, y, z) with Rx @ Ry @ Rz == m's rotation"""
    b = math.asin(max(-1.0, min(1.0, m[0][2])))
    c = math.atan2(-m[0][1], m[0][0])
    a = math.atan2(-m[1][2], m[2][2])
    return [math.degrees(a), math.degrees(b), math.degrees(c)]


def local_m(pivot, pos, rot, scale=(1, 1, 1)):
    """vertex map of one piece in its parent's frame: T(pivot + pos) R S T(-pivot) (the game formula)"""
    return m_mul(m_mul(m_mul(m_t([pivot[i] + pos[i] for i in range(3)]), m_rot(rot)), m_s(scale)),
                 m_t([-v for v in pivot]))


# ------------------------------------------------------------------ keys, easing, sampling
FPS = 100
EASES = ("linear", "constant", "sine_in", "sine_out", "sine_inout", "quad_in", "quad_out", "quad_inout",
         "cubic_out", "back_out")


def key(t, pos=(0, 0, 0), rot=(0, 0, 0), ease="sine_inout", scale=(1, 1, 1)):
    assert ease in EASES, ease
    return {"t": round(t, 2), "pos": [float(v) for v in pos], "rotDeg": [float(v) for v in rot],
            "scale": [float(v) for v in scale], "ease": ease}


def still(d):
    return [key(0.0, ease="linear"), key(d, ease="linear")]


def ease_fn(name, u):
    """the evaluator's easings (same maths as hac_santa_v1.ease_fn / Signature.luau EASE)"""
    if name == "linear":
        return u
    if name == "constant":
        return 0.0
    if name == "sine_in":
        return 1 - math.cos(u * math.pi / 2)
    if name == "sine_out":
        return math.sin(u * math.pi / 2)
    if name == "sine_inout":
        return -(math.cos(math.pi * u) - 1) / 2
    if name == "quad_in":
        return u * u
    if name == "quad_out":
        return 1 - (1 - u) * (1 - u)
    if name == "quad_inout":
        return 2 * u * u if u < 0.5 else 1 - (-2 * u + 2) ** 2 / 2
    if name == "cubic_out":
        return 1 - (1 - u) ** 3
    if name == "back_out":
        c1 = 1.70158
        return 1 + (c1 + 1) * (u - 1) ** 3 + c1 * (u - 1) ** 2
    raise ValueError(name)


def sample(keys, t):
    """(pos[3], rot[3], scale[3]) of one track at time t; values clamp outside the keys"""
    if t <= keys[0]["t"]:
        k = keys[0]
        return k["pos"], k["rotDeg"], k["scale"]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            e = ease_fn(a["ease"], (t - a["t"]) / (b["t"] - a["t"]))
            return tuple([a[f][i] + (b[f][i] - a[f][i]) * e for i in range(3)] for f in ("pos", "rotDeg", "scale"))
    k = keys[-1]
    return k["pos"], k["rotDeg"], k["scale"]


def pose(ch, tracks, t, pieces=None):
    """{piece: 4x4 vertex map in model space} at time t (the game's pose formula)"""
    pieces = pieces or char_pieces(ch)
    world = {}
    for p in char_order(ch):
        piv, par = pieces[p]
        keys = tracks.get(p)
        pos, rot, scl = sample(keys, t) if keys else ([0, 0, 0], [0, 0, 0], [1, 1, 1])
        lm = local_m(piv, pos, rot, scl)
        world[p] = m_mul(world[par], lm) if par else lm
    return world


# ------------------------------------------------------------------ authoring helpers (thanks)
def aim_arm(body_m, side, target):
    """ArmL / ArmR CFrame.Angles (rx, 0, rz) that points the (rigid) arm from its shoulder toward `target`
    (model space), given the Body's vertex map. Closed form for R = Rx(x) Rz(z) applied to the rest direction."""
    sh = V1_PIVOTS["ArmR" if side > 0 else "ArmL"][0]
    S = m_apply(body_m, sh)
    d = [target[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    Rb_inv = m_inv_rigid(body_m)
    u = m_dir(Rb_inv, [v / n for v in d])
    psi = math.asin(max(-1.0, min(1.0, u[0])))
    x = math.atan2(-u[2], -u[1])
    z = psi - math.radians(side * ARM_OUT)
    return [round(math.degrees(x), 1), 0.0, round(math.degrees(z), 1)]


def hand_at(world, side=-1):
    arm = world["ArmR" if side > 0 else "ArmL"]
    sh = V1_PIVOTS["ArmR" if side > 0 else "ArmL"][0]
    d0 = arm_dir0(side)
    return m_apply(arm, [sh[i] + d0[i] * ARM_LEN for i in range(3)])


def egg_key(world, t, centre, rot=(0, 0, 0), scale=(1, 1, 1), ease="linear"):
    """GiftEgg key (parent ArmL) that puts the egg centre at `centre` (model space), upright (+ `rot`)"""
    target = m_mul(m_mul(m_t(centre), m_rot(rot)), m_t([-v for v in EGG_C]))
    L = m_mul(m_inv_rigid(world["ArmL"]), target)
    p = m_apply(L, EGG_C)
    pos = [round(p[i] - EGG_C[i], 4) for i in range(3)]
    return key(t, pos, [round(v, 3) for v in euler_angles(L)], ease=ease, scale=scale)


# ------------------------------------------------------------------ Santa's clips
UP = -12   # raised arms lean a little forward (as v1)


def santa_idle():
    d = 7.0
    # the fidget (director's ruling, fix round 1): a silent jolly belly laugh: both hands to the belly, three body
    # bounces of 0.25 s, the head tips back, then he settles. The lantern post stays still.
    belly_l, belly_r = (60, 0, 30), (60, 0, -30)
    return d, True, {
        "Body": [key(0.0), key(1.2, rot=(1.0, 0, 1.4)), key(2.3),
                 key(2.55, pos=(0, 0.16, 0), rot=(4, 0, 1.5), ease="quad_in"), key(2.68, rot=(2, 0, 0), ease="quad_out"),
                 key(2.8, pos=(0, 0.16, 0), rot=(4, 0, -1.5), ease="quad_in"), key(2.93, rot=(2, 0, 0), ease="quad_out"),
                 key(3.05, pos=(0, 0.14, 0), rot=(4, 0, 1.5), ease="quad_in"), key(3.18, rot=(2, 0, 0)),
                 key(3.7), key(5.2, rot=(1.0, 0, -1.4)), key(d)],
        "Head": [key(0.0), key(0.9, pos=(0, 0.04, 0)), key(2.1),
                 key(2.5, rot=(14, 0, 5)), key(2.9, rot=(16, 0, -4)), key(3.25, rot=(12, 0, 3)),
                 key(3.8), key(5.6, pos=(0, 0.04, 0)), key(d)],
        "ArmL": [key(0.0), key(1.2, pos=(0, 0.03, 0), rot=(0, 0, -3)), key(2.0),
                 key(2.4, rot=belly_l, ease="quad_out"), key(2.85, rot=(56, 0, 27)), key(3.3, rot=belly_l),
                 key(3.55, rot=belly_l), key(4.2), key(5.4, pos=(0, 0.03, 0), rot=(0, 0, -3)), key(d)],
        "ArmR": [key(0.0), key(1.2, pos=(0, 0.03, 0), rot=(0, 0, 3)), key(2.0),
                 key(2.4, rot=belly_r, ease="quad_out"), key(2.85, rot=(56, 0, -27)), key(3.3, rot=belly_r),
                 key(3.55, rot=belly_r), key(4.2), key(5.4, pos=(0, 0.03, 0), rot=(0, 0, 3)), key(d)],
        "GiftEgg": hide_egg(d),
        "Sack": still(d),
        "Lantern": still(d),
        "LanternLit": still(d),
    }


def hide_egg(d):
    """GiftEgg visible (at rest, inside the sack) only on the first and last frame; scale 0 in between"""
    z = (0, 0, 0)
    return [key(0.0, ease="constant"), key(0.01, scale=z, ease="constant"), key(d - 0.01, scale=z, ease="constant"),
            key(d, ease="constant")]


def santa_greet():
    d = 1.2
    return d, False, {   # v1's greet (the wave with bells), unchanged
        "Body": [key(0.0), key(0.12, rot=(-4, 0, 0), ease="quad_out"), key(0.3, pos=(0, 0.2, 0), rot=(3, 0, 0),
                 ease="quad_in"), key(0.48, ease="quad_out"), key(0.6, pos=(0, 0.05, 0), ease="quad_in"),
                 key(0.7), key(d)],
        "Head": [key(0.0), key(0.3, rot=(6, 0, -8)), key(0.9, rot=(4, 0, -10)), key(d)],
        "ArmR": [key(0.0, ease="quad_out"), key(0.22, rot=(UP, 0, 160)), key(0.38, rot=(UP, 0, 126)),
                 key(0.54, rot=(UP, 0, 162)), key(0.7, rot=(UP, 0, 126)), key(0.86, rot=(UP, 0, 158)), key(d)],
        "ArmL": [key(0.0), key(0.3, rot=(0, 0, -14)), key(0.9, rot=(0, 0, -14)), key(d)],
        "GiftEgg": hide_egg(d), "Sack": still(d), "Lantern": still(d), "LanternLit": still(d),
    }


def santa_shrug():
    """fix round 1: arms out to the sides and a little up, shoulders lift, a clear head tilt; nothing forward"""
    d = 1.4
    return d, False, {
        "Body": [key(0.0, ease="quad_out"), key(0.22, pos=(0, 0.15, 0), rot=(3, 0, 0)),
                 key(0.55, pos=(0, 0.06, 0), rot=(2, 0, -2)), key(0.85, pos=(0, 0.14, 0), rot=(3, 0, 0)), key(d)],
        "Head": [key(0.0, ease="quad_out"), key(0.25, rot=(5, 0, 22)), key(0.55, rot=(4, 0, 15)),
                 key(0.85, rot=(5, 0, 22)), key(d)],
        "ArmR": [key(0.0, ease="quad_out"), key(0.25, rot=(-6, 0, 86)), key(0.55, rot=(-4, 0, 74)),
                 key(0.85, rot=(-6, 0, 86)), key(d)],
        "ArmL": [key(0.0, ease="quad_out"), key(0.25, rot=(-6, 0, -86)), key(0.55, rot=(-4, 0, -74)),
                 key(0.85, rot=(-6, 0, -86)), key(d)],
        "GiftEgg": hide_egg(d), "Sack": still(d), "Lantern": still(d), "LanternLit": still(d),
    }


# the gift: timing (s)
T_REACH, T_DIP, T_APPEAR, T_UP, T_HOLD, T_PUSH, T_GIVE, T_POP, T_GONE = 0.42, 0.56, 0.56, 0.72, 1.3, 1.75, 2.0, 2.06, 2.09
T_CROUCH, T_APEX, T_LAND, T_END = 2.3, 2.5, 2.68, 3.0
SACK_MOUTH = [1.12, 1.3, -1.62]      # where the hand goes in (behind the v1 egg that peeks out of the sack)
HOLD_L = [2.0, 2.2, -2.2]            # aim targets (body frame at rest) while presenting: left hand holds the egg,
HOLD_R = [2.4, 2.7, -2.2]            # the right hand comes close beside it (the belly limits how far in they go)
EGG_S = 1.6                          # the egg's shown size while presented (x its mesh size)


def egg_size(t):
    """the egg's scale while it is out: 1 in the sack, a quick pop to 1.75 as it clears the sack, settles at EGG_S"""
    if t < 0.98:
        return 1.0
    if t < 1.1:
        u = (t - 0.98) / 0.12
        return 1.0 + 0.75 * math.sin(u * math.pi / 2)
    if t < 1.22:
        u = (t - 1.1) / 0.12
        return 1.75 + (EGG_S - 1.75) * (0.5 - 0.5 * math.cos(math.pi * u))
    return EGG_S


def egg_off(s):
    """hand centre -> egg centre for an egg of scale s (the egg sits on the mitten)"""
    return 0.13 + 0.37 * s - 0.08 * (s - 1.0) / 0.6


def santa_thanks():
    d = T_END
    reach_body = dict(pos=(0, -0.2, 0), rot=(-14, 18, 9))
    dip_body = dict(pos=(0, -0.26, 0), rot=(-16, 18, 10))
    hold_body = dict(pos=(0, 0.0, 0), rot=(-9, 0, 0))       # leans toward the player
    push_body = dict(pos=(0, 0.0, 0), rot=(-11, 0, 0))
    piv = {p: v[0] for p, v in V1_PIVOTS.items()}
    rest = local_m(piv["Body"], (0, 0, 0), (0, 0, 0))

    def bm(b):
        return local_m(piv["Body"], b["pos"], b["rot"])
    reach_arm = aim_arm(bm(reach_body), -1, SACK_MOUTH)
    dip_arm = aim_arm(bm(dip_body), -1, [SACK_MOUTH[0], SACK_MOUTH[1] - 0.12, SACK_MOUTH[2]])
    hold_l = aim_arm(rest, -1, HOLD_L)          # in the body's frame: the lean carries both arms forward
    hold_r = aim_arm(rest, 1, HOLD_R)
    push_l = aim_arm(rest, -1, [HOLD_L[0], HOLD_L[1] + 0.25, HOLD_L[2]])
    push_r = aim_arm(rest, 1, [HOLD_R[0], HOLD_R[1] + 0.2, HOLD_R[2]])
    tracks = {
        "Body": [key(0.0, ease="sine_inout"), key(T_REACH, **reach_body), key(T_DIP, **dip_body),
                 key(T_UP, **reach_body), key(T_HOLD, **hold_body), key(T_PUSH, **hold_body),
                 key(T_GIVE, **push_body), key(T_GONE + 0.05, **hold_body, ease="quad_out"),
                 key(T_CROUCH, pos=(0, -0.1, 0), rot=(-4, 0, 0), ease="quad_out"),
                 key(T_APEX, pos=(0, 0.34, 0), rot=(4, 0, 0), ease="quad_in"), key(T_LAND, ease="quad_out"),
                 key(2.78, pos=(0, 0.04, 0), ease="quad_in"), key(2.86), key(d)],
        "Head": [key(0.0), key(T_REACH, rot=(-14, 10, 6)), key(T_UP, rot=(-12, 10, 6)),
                 key(T_HOLD, rot=(-3, 0, 9)), key(T_PUSH, rot=(-4, 0, 11)), key(T_GONE, rot=(6, 0, 6)),
                 key(T_APEX, rot=(12, 0, 4)), key(2.8, rot=(6, 0, 2)), key(d)],
        "ArmL": [key(0.0, ease="sine_inout"), key(T_REACH, rot=reach_arm), key(T_DIP, rot=dip_arm),
                 key(T_UP, rot=reach_arm), key(T_HOLD, rot=hold_l), key(T_PUSH, rot=hold_l),
                 key(T_GIVE, rot=push_l), key(T_GONE, rot=push_l, ease="quad_out"),
                 key(T_CROUCH, rot=(-8, 0, -40), ease="quad_out"), key(T_APEX, rot=(UP, 0, -150)),
                 key(T_LAND + 0.05, rot=(UP, 0, -140)), key(d)],
        "ArmR": [key(0.0), key(T_REACH, rot=(-6, 0, 14)), key(T_UP, rot=(-6, 0, 14)),
                 key(T_HOLD, rot=hold_r), key(T_PUSH, rot=hold_r), key(T_GIVE, rot=push_r),
                 key(T_GONE, rot=push_r, ease="quad_out"), key(T_CROUCH, rot=(-8, 0, 40), ease="quad_out"),
                 key(T_APEX, rot=(UP, 0, 150)), key(T_LAND + 0.05, rot=(UP, 0, 140)), key(d)],
        "Sack": [key(0.0), key(T_REACH), key(T_DIP + 0.04, rot=(0, 0, 3)), key(T_UP + 0.04, rot=(0, 0, -2.5)),
                 key(T_UP + 0.2, pos=(0, 0.06, 0), ease="quad_out"), key(T_HOLD), key(d)],
        "Lantern": still(d), "LanternLit": still(d),
    }
    # the egg: hidden (scale 0) until the hand is deep in the sack, then glued to the hand: below it, rolling round
    # the front of the mitten onto the palm as the arm lifts (a quick grow to EGG_S once it clears the sack),
    # presented, then handed over with a 3-frame pop toward the player; scale 0 until the very last frame, where it
    # is back at rest inside the sack
    z = (0, 0, 0)
    egg = [key(0.0, ease="constant"), key(0.01, scale=z, ease="constant")]
    w = pose("santa", tracks, T_APPEAR)
    h = hand_at(w)
    egg.append(egg_key(w, T_APPEAR - 0.01, [h[0], h[1] - egg_off(1.0), h[2]], scale=z, ease="constant"))
    t = T_APPEAR
    while t <= T_GIVE + 1e-6:
        w = pose("santa", tracks, t)
        h = hand_at(w)
        s = egg_size(t)
        u = 0.0 if t <= T_UP else min(1.0, (t - T_UP) / (T_HOLD - T_UP))
        th = math.pi * (0.5 - 0.5 * math.cos(math.pi * u))          # 0 -> 180 deg, eased
        r = egg_off(s)
        off = [0.0, -r * math.cos(th), -r * math.sin(th) - 0.04 * u]
        egg.append(egg_key(w, t, [h[i] + off[i] for i in range(3)], rot=(-8 * math.sin(th / 2), 0, 0),
                           scale=(s, s, s)))
        t = round(t + 0.04, 2)
    if egg[-1]["t"] < T_GIVE:
        w = pose("santa", tracks, T_GIVE)
        h = hand_at(w)
        egg.append(egg_key(w, T_GIVE, [h[0], h[1] + egg_off(EGG_S), h[2] - 0.04], rot=(-8, 0, 0),
                           scale=(EGG_S,) * 3))
    egg[-1]["ease"] = "quad_out"
    w = pose("santa", tracks, T_POP)
    h = hand_at(w)
    egg.append(egg_key(w, T_POP, [h[0], h[1] + egg_off(EGG_S) + 0.15, h[2] - 0.3], rot=(-10, 0, 0),
                       scale=(1.9, 1.9, 1.9), ease="quad_in"))
    w = pose("santa", tracks, T_GONE)
    h = hand_at(w)
    egg.append(egg_key(w, T_GONE, [h[0], h[1] + egg_off(EGG_S) + 0.25, h[2] - 0.45], scale=z, ease="linear"))
    egg.append(key(d - 0.01, scale=z, ease="constant"))
    egg.append(key(d, ease="constant"))
    tracks["GiftEgg"] = egg
    return d, False, tracks


# ------------------------------------------------------------------ reindeer nods (keys only, existing pieces)
def deer_nod_a():
    """fix round 1: head up 29 deg turned 18 deg toward the front (the player is on the reindeer's left, object -X),
    two nods of about +/-15 deg, chest lift, 40-deg ear flicks, tail lift"""
    d = 1.6
    return d, False, {
        "Body": [key(0.0), key(0.3, pos=(0, 0.1, 0), rot=(5, 0, 0)), key(1.05, pos=(0, 0.06, 0), rot=(4, 0, 0)),
                 key(d)],
        "Head": [key(0.0, ease="quad_out"), key(0.32, rot=(29, 18, 0)), key(0.54, rot=(13, 18, 0), ease="quad_inout"),
                 key(0.76, rot=(29, 18, 0), ease="quad_inout"), key(0.98, rot=(14, 16, 0)), key(d)],
        "EarL": [key(0.0), key(0.26, rot=(0, 0, -40)), key(0.42, rot=(0, 0, 6)), key(0.7, rot=(0, 0, -40)),
                 key(0.86, rot=(0, 0, 4)), key(1.05), key(d)],
        "EarR": [key(0.0), key(0.26, rot=(0, 0, 40)), key(0.42, rot=(0, 0, -6)), key(0.7, rot=(0, 0, 40)),
                 key(0.86, rot=(0, 0, -4)), key(1.05), key(d)],
        "Tail": [key(0.0), key(0.3, rot=(-30, 0, 0)), key(0.6, rot=(-30, 22, 0)), key(0.85, rot=(-28, -20, 0)),
                 key(1.1, rot=(-10, 0, 0)), key(d)],
    }


def deer_nod_b():
    d = 1.5
    return d, False, {
        "Body": [key(0.0), key(0.35, pos=(0, 0.06, 0), rot=(4, 0, 0)), key(0.95, pos=(0, 0.03, 0), rot=(3, 0, 0)),
                 key(d)],
        "Head": [key(0.0, ease="quad_out"), key(0.4, rot=(54, 0, 0)), key(0.68, rot=(32, 0, 0), ease="quad_inout"),
                 key(0.94, rot=(46, 0, 0)), key(d)],
        "EarL": [key(0.0), key(0.34, rot=(0, 0, -40)), key(0.6, rot=(0, 0, 4)), key(0.8), key(d)],
        "EarR": [key(0.0), key(0.34, rot=(0, 0, 40)), key(0.6, rot=(0, 0, -4)), key(0.8), key(d)],
        "Tail": [key(0.0), key(0.6), key(0.8, rot=(6, -22, 0)), key(1.0, rot=(6, 20, 0)), key(1.2), key(d)],
    }


CLIPS = {
    "santa": {"idle": santa_idle, "greet": santa_greet, "thanks": santa_thanks, "shrug": santa_shrug},
    "reindeer_a": {"nod": deer_nod_a},
    "reindeer_b": {"nod": deer_nod_b},
}
LIMITS = {"idle": (6.0, 8.0), "greet": (1.0, 1.4), "thanks": (2.0, 3.2), "shrug": (0.8, 1.6), "nod": (0.6, 1.6)}
CARRY = (T_APPEAR, T_GONE)           # thanks: the egg is out of the sack (judged by the strips, not by the sack test)


# ------------------------------------------------------------------ motion checks (plain Python)
def check_motion(m):
    assert m["format"] == MOTION_FORMAT and list(m["characters"]) == CHARS
    for ch, c in m["characters"].items():
        assert c["order"] == char_order(ch), ch
        pcs = char_pieces(ch)
        for p in c["order"]:
            assert c["pieces"][p]["pivot"] == [round(v, 4) + 0.0 for v in pcs[p][0]], (ch, p)
            assert c["pieces"][p]["parent"] == pcs[p][1], (ch, p)
        assert set(c["clips"]) == set(CLIPS[ch]), (ch, list(c["clips"]))
        for name, clip in c["clips"].items():
            lo, hi = LIMITS[name]
            assert lo <= clip["duration"] <= hi, (ch, name, clip["duration"])
            assert clip["loop"] == (name == "idle"), (ch, name)
            assert set(clip["tracks"]) == set(c["order"]), (ch, name)
            for piece, keys in clip["tracks"].items():
                ts = [k["t"] for k in keys]
                assert ts == sorted(ts) and len(set(ts)) == len(ts) and ts[0] == 0, (ch, name, piece, ts)
                assert abs(ts[-1] - clip["duration"]) < 1e-9, (ch, name, piece)
                for k in keys:
                    assert k["ease"] in EASES, (ch, name, piece, k)
                    if piece not in SCALED or ch != "santa":
                        assert k["scale"] == [1, 1, 1], (ch, name, piece, "scale key on an unscaled piece")
                first, last = keys[0], keys[-1]
                for f in ("pos", "rotDeg", "scale"):
                    assert first[f] == last[f], (ch, name, piece, f, "loop / rest does not close")
                # every clip (the idle loop too) starts in the rest pose = the first frame of idle
                assert first["pos"] == [0, 0, 0] and first["rotDeg"] == [0, 0, 0] and first["scale"] == [1, 1, 1], \
                    (ch, name, piece, "not from rest")


# ------------------------------------------------------------------ Luau writers (plain Python, also used by --check)
def num(v):
    v = round(float(v), 4)
    if v == 0:
        return "0"
    if v == int(v):
        return str(int(v))
    return ("%.4f" % v).rstrip("0").rstrip(".")


def vec(a):
    return "{ " + ", ".join(num(x) for x in a) + " }"


def motion_luau(m):
    L = []
    w = L.append
    w("--!strict")
    w("-- GENERATED by art/blender/hac_santa_v2.py from art/export/santa_v2/santa_v2_motion.json (authored as Blender")
    w("-- actions in art/blender/hac_santa_v2.blend, read back from the fcurves). Do not edit by hand: change the")
    w("-- generator and re-run it. M14 Part 5 VA3 (docs/m14/VA3_santa_v2.md). Shape of ShopkeepersMotionData:")
    w("-- one table per character id, each { order, pieces, clips }.")
    w("--   santa       model space of Santa's v1 model (Assets.Santa: origin = footprint bottom centre, front -Z) plus the")
    w("--               new piece GiftEgg (santa_v2 manifest). v1's Stall / Eggs are not keyed (the game drops them).")
    w("--   reindeer_a, reindeer_b   object space of sc_reindeer_a / sc_reindeer_b (santa_corner_v1), base centre.")
    w("-- pieces[name] = { pivot (rest joint), parent (nil = the model / object frame), scaled (true: scale keys) }.")
    w("-- key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles about the pivot),")
    w("--         scale (about the pivot), ease (of the segment that starts at this key) }; values clamp outside the keys.")
    w("-- Pose (each frame, `order` order): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz))")
    w("--   * CFrame.new(-(scale * pivot)); SpecialMesh.Scale = scale (only `scaled` pieces; scale 0 = hidden);")
    w("--   world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece] (parts rest at the origin).")
    w("-- Every clip starts and ends in the rest pose (= idle's first frame); idle loops.")
    w("")
    w("return {")
    w(f"\tversion = {m['version']},")
    w(f"\tfps = {m['fps']},")
    for ch in CHARS:
        c = m["characters"][ch]
        w(f"\t{ch} = {{")
        w("\t\torder = { " + ", ".join(f'"{p}"' for p in c["order"]) + " },")
        w("\t\tpieces = {")
        for p in c["order"]:
            pc = c["pieces"][p]
            par = f'"{pc["parent"]}"' if pc["parent"] else "nil"
            sc = ", scaled = true" if pc.get("scaled") else ""
            w(f"\t\t\t{p} = {{ pivot = {vec(pc['pivot'])}, parent = {par}{sc} }},")
        w("\t\t},")
        w("\t\tclips = {")
        for cn in CLIPS[ch]:
            clip = c["clips"][cn]
            w(f"\t\t\t{cn} = {{")
            w(f"\t\t\t\tduration = {num(clip['duration'])},")
            w(f"\t\t\t\tloop = {'true' if clip['loop'] else 'false'},")
            w("\t\t\t\ttracks = {")
            for p in c["order"]:
                w(f"\t\t\t\t\t{p} = {{")
                for k in clip["tracks"][p]:
                    w(f"\t\t\t\t\t\t{{ t = {num(k['t'])}, pos = {vec(k['pos'])}, rotDeg = {vec(k['rotDeg'])}, "
                      f"scale = {vec(k['scale'])}, ease = \"{k['ease']}\" }},")
                w("\t\t\t\t\t},")
            w("\t\t\t\t},")
            w("\t\t\t},")
        w("\t\t},")
        w("\t},")
    w("}")
    return "\n".join(L) + "\n"


def manifest_luau(man):
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    return ("-- GENERATED by art/blender/hac_santa_v2.py from art/export/santa_v2/manifest.json. Do not edit by hand.\n"
            "-- M14 Part 5 VA3: format hac-characters/1, extends santa_v1 (lists only Santa's new piece).\n"
            "return [==[" + compact + "]==]\n")


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


# ------------------------------------------------------------------ mesh reading (plain Python)
def mesh_positions(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    return [list(struct.unpack_from("<3f", data, 25 + vsize * i)) for i in range(nv)]


def egg_inside_sack(world, verts):
    """True when every GiftEgg vertex (posed) lies inside the sack's body (posed)"""
    sinv = m_inv_rigid(world["Sack"])
    c, r = SACK_IN["c"], SACK_IN["r"]
    worst = 0.0
    for v in verts:
        p = m_apply(sinv, m_apply(world["GiftEgg"], v))
        worst = max(worst, sum(((p[i] - c[i]) / r[i]) ** 2 for i in range(3)))
    return worst


# ------------------------------------------------------------------ converter + checks (plain Python OK)
def convert(build):
    base = K._load_rbx_tool()
    objects, _, V, T, N = base.read_obj(OBJ)
    by_name = {n: f for n, f in objects if f}
    want = {"santa_v2_" + p: p for p in NEW_PIECES}
    assert set(by_name) == set(want), set(by_name) ^ set(want)
    os.makedirs(RBX, exist_ok=True)
    for old in os.listdir(RBX):
        if old.endswith(".mesh"):
            os.remove(os.path.join(RBX, old))
    pal = {n: (i, h, e) for i, (n, h, e) in enumerate(K.PALETTE)}
    pieces, LO, HI, tot = {}, [1e9] * 3, [-1e9] * 3, 0
    for oname, piece in want.items():
        faces = by_name[oname]
        cols = sorted({m for _, m in faces})
        for corners, mat in faces:
            for _, ti, _ in corners:
                assert ti is not None and int(T[ti][0] * K.COLS) == pal[mat][0], (oname, mat)
        verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
        path = os.path.join(RBX, oname + ".mesh")
        base.write_mesh(path, verts, tris, color=False)
        info = base.check_mesh(path)
        assert info["vertex_size"] == 36 and info["faces"] == len(tris) == sum(len(c) - 2 for c, _ in faces), oname
        assert K.signed_volume(path) > 0, (oname, "inward winding")
        uvs, rf = K.read_mesh_uvs(path)
        assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {pal[c][0] for c in cols}, oname
        lo, hi = info["bbox_min"], info["bbox_max"]
        LO = [min(a, c) for a, c in zip(LO, lo)]
        HI = [max(a, c) for a, c in zip(HI, hi)]
        tot += info["faces"]
        hx = pal["s2_shell"][1]
        pieces[piece] = {
            "mesh": oname + ".mesh", "parent": NEW_PIECES[piece][1], "group": "Anim",
            "pivot": [round(v, 4) + 0.0 for v in NEW_PIECES[piece][0]], "tris": info["faces"], "verts": info["verts"],
            "bbox": [lo, hi], "emissive": False, "starStage": 0, "colours": cols,
            "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)], "scaled": piece in SCALED,
            "hiddenAtRest": True,
        }
    man = {
        "format": FORMAT, "set": SET, "extends": "santa_v1",
        "generator": "%s + art/blender/hac_suburban_kit.py (read-only, re-pointed) (Blender %s)" % (GEN, build["blender"]),
        "axes": "Roblox axes, studs: +Y up, front faces -Z (Blender +Y); model space of santa_v1 (origin = bottom centre "
                "of the 8 x 6 footprint, Santa between his boots at (2.45, 0, -0.55)); vertices are in MODEL space (not "
                "recentred): every Part rests at the model origin, PivotOffset = pivot",
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
        "budget": BUDGET, "motion": "santa_v2_motion.json",
        "palette": [{"name": n, "hex": "#" + h, "column": i, "emissive": e} for i, (n, h, e) in enumerate(K.PALETTE)],
        "characters": {"santa": {
            "label": "Santa", "extends": "santa_v1", "order": SANTA_ORDER, "pieces": pieces,
            "v1Pieces": [p for p in SANTA_ORDER if p not in NEW_PIECES], "v1Unkeyed": ["Stall", "Eggs"],
            "tris": tot, "budget": BUDGET,
            "bbox": [[round(v, 3) for v in LO], [round(v, 3) for v in HI]],
            "size": [round(h - l, 3) for l, h in zip(LO, HI)],
            "note": "GiftEgg rests INSIDE the Sack (hidden by position at rest, scale 0 while hidden in clips); it is "
                    "visible only in thanks between %.2f s and %.2f s" % CARRY,
        }},
        "motionOnly": {"reindeer_a": "santa_corner_v1/sc_reindeer_a", "reindeer_b": "santa_corner_v1/sc_reindeer_b"},
        "tris": tot,
    }
    check_manifest_dict(man)
    write_text(MANIFEST, json.dumps(man, indent=1) + "\n")
    write_text(MANIFEST_LUAU, manifest_luau(man))
    return man


def check_manifest_dict(man):
    s = man["characters"]["santa"]
    assert man["tris"] == s["tris"] <= BUDGET, ("tris", man["tris"])
    assert len(s["order"]) + len(s["v1Unkeyed"]) <= MAX_PIECES, "pieces"
    v1 = json.load(open(V1_MANIFEST, encoding="utf-8"))
    for p, (piv, par) in V1_PIVOTS.items():
        assert v1["pieces"][p]["pivot"] == piv and v1["pieces"][p]["parent"] == par, (p, "v1 pivot changed")
    for p, o in s["pieces"].items():
        assert o["parent"] in s["order"] and s["order"].index(o["parent"]) < s["order"].index(p), p
        assert o["scaled"] == (p in SCALED)


def check():
    base = K._load_rbx_tool()
    man = json.load(open(MANIFEST, encoding="utf-8"))
    assert man["format"] == FORMAT and man["extends"] == "santa_v1"
    check_manifest_dict(man)
    tot = 0
    s = man["characters"]["santa"]
    for p, o in s["pieces"].items():
        path = os.path.join(RBX, o["mesh"])
        info = base.check_mesh(path)
        assert info["faces"] == o["tris"] and info["vertex_size"] == 36 and K.signed_volume(path) > 0, p
        uvs, rf = K.read_mesh_uvs(path)
        assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {K.PIDX[c] for c in o["colours"]}, p
        assert [c["name"] for c in man["palette"]] == [n for n, _, _ in PALETTE]
        tot += o["tris"]
        print("  %-8s %4d tris  pivot %-22s parent %s  scaled %s" % (p, o["tris"], o["pivot"], o["parent"], o["scaled"]))
    assert tot == man["tris"]
    assert open(MANIFEST_LUAU, encoding="utf-8").read() == manifest_luau(man), "SantaV2Manifest.luau out of sync"
    m = json.load(open(MOTION_JSON, encoding="utf-8"))
    check_motion(m)
    assert open(MOTION_LUAU, encoding="utf-8").read() == motion_luau(m), "SantaV2MotionData.luau out of sync"
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    # the game's pose formula on the exported keys == Blender's evaluated matrices, every frame of every clip
    bm = json.load(open(MATRICES, encoding="utf-8"))
    worst, frames = 0.0, 0
    egg = mesh_positions(os.path.join(RBX, s["pieces"]["GiftEgg"]["mesh"]))
    egg_worst, egg_frames = 0.0, 0
    for ch in CHARS:
        c = m["characters"][ch]
        pcs = {p: (c["pieces"][p]["pivot"], c["pieces"][p]["parent"]) for p in c["order"]}
        for cn, clip in c["clips"].items():
            rec = bm[ch][cn]
            n = int(round(clip["duration"] * FPS))
            assert len(rec) == n + 1, (ch, cn)
            for f in range(n + 1):
                t = f / FPS
                world = pose(ch, clip["tracks"], t, pcs)
                for p in c["order"]:
                    b = rec[f][p]
                    g = world[p]
                    worst = max(worst, max(abs(g[i][j] - b[i * 4 + j]) for i in range(3) for j in range(4)))
                frames += 1
                if ch == "santa":
                    _, _, scl = sample(clip["tracks"]["GiftEgg"], t)
                    in_carry = cn == "thanks" and CARRY[0] <= t < CARRY[1]
                    if max(scl) > 1e-9 and not in_carry:
                        egg_worst = max(egg_worst, egg_inside_sack(world, egg))
                        egg_frames += 1
    assert worst < 2e-3, ("pose formula != Blender", worst)
    assert egg_worst <= 1.0, ("GiftEgg visible outside the sack", egg_worst)
    print("[santa_v2] check OK: GiftEgg %d / %d tris (%d pieces in Santa's order + 2 unkeyed v1 pieces), "
          "pose formula == Blender on %d frames (worst %.6f), egg inside the sack on all %d visible non-gift frames "
          "(worst %.3f of the sack's inner radius^2), clips %s"
          % (tot, BUDGET, len(s["order"]), frames, worst, egg_frames, egg_worst,
             {ch: {cn: v["duration"] for cn, v in m["characters"][ch]["clips"].items()} for ch in CHARS}))


def probe():
    d, _, tr = santa_thanks()
    for t in (0.0, T_REACH, T_DIP, T_UP, 0.9, 1.1, T_HOLD, T_PUSH, T_GIVE):
        w = pose("santa", tr, t)
        h = hand_at(w)
        _, _, sc = sample(tr["GiftEgg"], t)
        e = m_apply(w["GiftEgg"], EGG_C) if sc[0] > 0 else None
        print("t %.2f hand %s egg %s armL %s" % (t, [round(v, 2) for v in h], e and [round(v, 2) for v in e],
                                                  [round(v, 1) for v in sample(tr["ArmL"], t)[1]]))


try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

if IN_BLENDER:
    exec(compile(open(os.path.join(HERE, "hac_santa_v2_blender.py"), encoding="utf-8").read(),
                 os.path.join(HERE, "hac_santa_v2_blender.py"), "exec"))
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "look")
        print("[santa_v2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--probe" in sys.argv:
            probe()
        else:
            print(__doc__)
