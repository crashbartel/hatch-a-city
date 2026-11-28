"""Hatch a City - vendor figures v3 (M15 Part B, worker VN1): the blocky avatar-proportioned figure KIT and the first
character on it, the Standard Eggs seller (`standard`) with her counter props.

Contract: docs/M15_PART_B_CONTRACT.md. Plan: docs/M15_PART_B_PLAN.md section 2 (2.3 figure, 2.4 outfit, 2.5 stall and
the four clearance rules, 2.6 clips). Report: docs/m15/VN1_vendor_kit_standard.md. NOT imported into Studio by its
author. Shares the pipeline of art/blender/hac_shopkeepers_v2.py (copied here, v2 is not imported or run): the
hac-characters/1 manifest, the motion JSON / Luau key format, rigid mesh pieces with a pivot each (no Humanoid).

THE FIGURE (shown size: authored at the game's 6.70 studs, the game's scale factor is 1.0), Blender design axes:
x = her right, y = FORWARD (toward the customer, Roblox -Z), z = up; origin = ground between the feet.
  Body    pelvis + both legs, never moves                     pivot (0, 0, 0)            parent -
  Torso   chest, the waist joint: every lean / bow turns here  pivot (0, 0, 3.05)         parent Body
  Head    head, hair, headscarf, face, pencil                 pivot (0, 0, 5.15) neck    parent Torso
  ArmR/L  upper arm (shoulder)                                 pivot (+-1.65, 0, 4.85)    parent Torso
  ForeR/L forearm + hand (elbow)                               pivot = rest elbow         parent ArmR / ArmL
  + the character's MOVING props (standard: Egg, Pan, Needle); props that never move (her basket, the scale's base
  and dial housing) are part of Body. At most 12 pieces (the game takes 10 today): standard has 10.
Rest pose = the meshes as built = the first key of `idle`: hands resting on the counter (the Egg Shop).

ADDING A CHARACTER (VN2 premium, VN3 garden, VN4 santa): add one block, nothing else changes:
  CHARS += [id]; LABELS[id]; CAPS[id]; PIECES[id] (pivots / parents, the 7 figure pieces first); ARMS[id]
  (rest arm angles); STALL_OF[id] (its stall boxes and rules, or None); CLIPS[id] (five functions); GESTURE[id];
  on the Blender side BUILD[id] (one function per piece, built from the kit helpers below). New palette colours are
  APPENDED to PALETTE (never reorder). Mesh names: vn3_<id>_<Piece>.mesh. The Luau is split per clip by the writer.

Run HEADLESS only (the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_vendors_v3.py -- <mode>
Modes: stats   build + triangle stats
       all     build, export OBJ / FBX, .mesh v2.00 + manifest, author clips (Blender actions), read back, verify,
               motion JSON + generated Luau, pose dump, renders, save .blend
       look    build + clips + renders (nothing exported)      strips   build + clips + clip strips only
Plain Python 3:
  python art/blender/hac_vendors_v3.py --check     everything shopkeepers_v2 --check asserts, plus the four
                                                   clearance rules of plan 2.5 on the posed vertices
  python art/blender/hac_vendors_v3.py --clear     the clearance scan on the authored clips (before a Blender run)
"""
import os, sys, json, math, gzip

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only, re-pointed below (never edited)

SET = "vendors_v3"
GEN = "art/blender/hac_vendors_v3.py"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-22", "m15", "VN1")
SCRATCH = os.path.join(PROJ, "VN1_scratch")
BLEND = os.path.join(HERE, "hac_vendors_v3.blend")
POSES = os.path.join(HERE, "hac_vendors_v3_poses.json.gz")
MANIFEST = os.path.join(EXPORT, "manifest.json")
MOTION_JSON = os.path.join(EXPORT, "vendors_v3_motion.json")
LUAU_DIR = os.path.join(EXPORT, "luau")
OBJ = os.path.join(EXPORT, "obj", "vendors_v3.obj")
FBX = os.path.join(EXPORT, "fbx", "vendors_v3.fbx")
RBX = os.path.join(EXPORT, "rbxmesh")
V2_EXPORT = os.path.join(PROJ, "art", "export", "shopkeepers_v2")       # read only (line-up)
PALETTE_FILE = "hac_vendors_v3_palette.png"
MESH_PREFIX = "rbxasset://HAC/vendors_v3/"
FORMAT = "hac-characters/1"
MOTION_FORMAT = "hac-characters-motion/1"
MAX_PIECES = 12
GAME_HEIGHT = 6.70                    # shown height; the meshes are authored at this size (scale factor 1.0)
CHARS = ["standard"]                  # VN2..VN4 append their ids
LABELS = {"standard": "Standard Eggs"}
CAPS = {"standard": 2100}
CLIP_NAMES = ("idle", "greet", "thanks", "shrug", "action")
LIMITS = {"idle": (6.0, 8.0), "greet": (1.0, 1.4), "thanks": (0.5, 1.4), "shrug": (0.5, 1.6), "action": (3.0, 5.0)}
FPS = 100
STEP = 0.05
HOLD_STEP = 0.02
ANG_MAX = 3.0
LUAU_MAX_CHARS = 150000

# ------------------------------------------------------------------ palette (NEW for v3, append-only, 64 columns)
PALETTE = [
    # name             hex       emissive   use
    ("skin",           "FFC9A0", False),   # skin (standard)
    ("hair",           "6E4428", False),   # brown hair, bun
    ("eye",            "2A2230", False),   # eyes, needle
    ("white",          "FBF8F0", False),   # eye highlights, collar, dial face
    ("mouth",          "B04A5A", False),   # smile
    ("cheek",          "F29A8E", False),   # cheeks
    ("gh_pale",        "FBDDE8", False),   # pink gingham: no stripe
    ("gh_mid",         "F3A3BF", False),   # pink gingham: one stripe
    ("gh_deep",        "E26E96", False),   # pink gingham: stripes cross
    ("pink_deep",      "D9667F", False),   # apron trims, waistband, pocket rim
    ("cream",          "FFF2DC", False),   # apron
    ("coral",          "E8505B", False),   # headscarf (the Egg Shop awning colour)
    ("navy",           "3A5684", False),   # trousers
    ("shoe",           "7A5238", False),   # shoes
    ("wicker",         "D2A877", False),   # basket
    ("wicker_dark",    "B07A4C", False),   # basket weave, rim
    ("egg_pink",       "F7B3CB", False),   # pastel eggs
    ("egg_yellow",     "FFD65F", False),
    ("egg_lilac",      "C3AEEE", False),
    ("egg_blue",       "A9D3E7", False),
    ("egg_mint",       "B5E3C4", False),
    ("brass",          "D4A73E", False),   # kitchen scale
    ("brass_dark",     "A0782A", False),
    ("pencil",         "FFC21F", False),   # pencil body
    ("pencil_wood",    "E9C9A0", False),   # sharpened wood
    ("eraser",         "F48FB1", False),
]
assert len(PALETTE) <= 64
K.PALETTE = list(PALETTE)
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9 and K.COLS == 64


# ------------------------------------------------------------------ small vector helpers (plain Python)
def vadd(a, b):
    return [a[i] + b[i] for i in range(3)]


def vsub(a, b):
    return [a[i] - b[i] for i in range(3)]


def vmul(a, s):
    return [a[i] * s for i in range(3)]


def vlen(a):
    return math.sqrt(sum(x * x for x in a))


def vnorm(a):
    n = vlen(a)
    return [x / n for x in a]


def vcross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def vdot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def bl2rbx(b):
    return [b[0], b[2], -b[1]]


def rbx2bl(r):
    return [r[0], -r[2], r[1]]


def RF(x, y, f):
    """a Roblox model-space point from (x right, y up, f forward toward the customer)"""
    return [x, y, -f]


# ------------------------------------------------------------------ THE KIT: figure numbers (shown studs, Blender)
WAIST = 3.05                           # Torso pivot (plan 2.3)
NECK = 5.15                            # Head pivot, torso top
HEAD_TOP = 6.70                        # top of the HEAD (skin + hair cap) = the game's shown height (scale factor 1)
TOP_RANGE = (7.15, 7.25)               # fix round 1 (lead): the bun rises above the head, as hair on a player's avatar
TORSO_W, TORSO_D = 2.30, 1.24
SH_X, SH_Z = 1.65, 4.85                # shoulder pivot (arm centre line), plan 2.3
ARM_W = 1.00                           # upper arm square
FORE_W = 0.86                          # forearm + hand (skin, the sleeve is rolled)
L1 = 1.20                              # shoulder -> elbow
L2 = 1.00                              # elbow -> hand centre (the grip point)
FORE_LEN = 1.25                        # elbow -> forearm end
ARM_TOP = 0.30                         # upper arm box above the shoulder pivot
HAND_REST_Z = 2.91                     # lowest point of a resting hand: slab top 2.85 + 0.06 (rule 1 strict)
PROP_Z = 2.872                         # bottom of a prop standing on the slab (plan: 2.87 = world 3.27)


def solve_beta(alpha_deg, low_z):
    """forearm pitch below horizontal (deg) so that the lowest forearm point is low_z (upper arm alpha forward)"""
    a = math.radians(alpha_deg)
    ez = SH_Z - L1 * math.cos(a)
    lo, hi = 0.0, 80.0
    for _ in range(80):
        b = (lo + hi) / 2
        br = math.radians(b)
        low = min(ez - FORE_W / 2, ez - FORE_LEN * math.sin(br) - FORE_W / 2 * math.cos(br))
        if low > low_z:
            lo = b
        else:
            hi = b
    return (lo + hi) / 2


# rest arm angles per character: alpha = upper arm forward from straight down, beta = forearm below horizontal
ARMS = {"standard": {"alpha": 22.0, "beta": solve_beta(22.0, HAND_REST_Z)}}


def arm_rest(c, side):
    """rest geometry of one arm (Blender design coords): shoulder S, elbow E, hand centre H, end, dirs u, v"""
    a, b = math.radians(ARMS[c]["alpha"]), math.radians(ARMS[c]["beta"])
    S = [side * SH_X, 0.0, SH_Z]
    u = [0.0, math.sin(a), -math.cos(a)]
    v = [0.0, math.cos(b), -math.sin(b)]
    E = vadd(S, vmul(u, L1))
    return {"S": S, "E": E, "H": vadd(E, vmul(v, L2)), "End": vadd(E, vmul(v, FORE_LEN)), "u": u, "v": v,
            "alpha": ARMS[c]["alpha"], "beta": ARMS[c]["beta"]}


def P(v):
    return tuple(round(x, 4) + 0.0 for x in v)


# ------------------------------------------------------------------ standard: her counter props (Blender coords)
STD = {   # fix round 1: basket and scale x1.45, eggs with them (the slab: f 1.15..2.75, 0.1 kept from its front)
    "basket": (2.86, 1.91),            # basket centre (x, y); bottom at PROP_Z; rim radius 0.735 (f 1.175..2.645)
    "basket_rim_top": PROP_Z + 0.58,
    "egg": (2.53, 1.69, 3.76),         # the hero egg's centre (the yellow one she weighs; sits a little crooked)
    "egg_tilt": -16.0,                 # its rest tilt, degrees about Blender +Y (leans toward her centre)
    "egg_r": 0.275, "egg_sz": 1.3,     # radius, vertical stretch (half height 0.358)
    "eggs": ((0.28, 0.25, "egg_pink"), (-0.12, 0.33, "egg_lilac"), (0.30, -0.27, "egg_blue"),
             (0.14, 0.0, "egg_mint")), # the other eggs: offsets from the basket centre
    "egg_small_r": 0.225, "egg_small_z": 3.50,
    "scale": (-0.255, 1.90),           # scale base centre; bottom at PROP_Z
    "scale_size": (1.83, 0.80, 0.36),
    "pan": (0.15, 1.90, 3.38),         # pan pivot: the bottom of its dish (on the stem)
    "pan_top": 3.50,
    "dial": (-0.86, 2.34, 3.58),       # dial centre on the housing's front face (the needle's pivot)
    "housing": ((-1.16, -0.56), (1.55, 2.27)),   # x, y extents of the dial housing
    "housing_top": 3.90,
}
_std_R, _std_L = arm_rest("standard", 1), arm_rest("standard", -1)

# name: (pivot (Blender), parent, scaled, transparency)
PIECES = {
    "standard": {
        "Body": (P((0, 0, 0)), None, False, 0.0),
        "Torso": (P((0, 0, WAIST)), "Body", False, 0.0),
        "Head": (P((0, 0, NECK)), "Torso", False, 0.0),
        "ArmR": (P(_std_R["S"]), "Torso", False, 0.0),
        "ArmL": (P(_std_L["S"]), "Torso", False, 0.0),
        "ForeR": (P(_std_R["E"]), "ArmR", False, 0.0),
        "ForeL": (P(_std_L["E"]), "ArmL", False, 0.0),
        "Egg": (P(STD["egg"]), "Body", False, 0.0),
        "Pan": (P(STD["pan"]), "Body", False, 0.0),
        "Needle": (P(STD["dial"]), "Body", False, 0.0),
    },
}
FIGURE_PIECES = ["Body", "Torso", "Head", "ArmR", "ArmL", "ForeR", "ForeL"]
STRICT_PIECES = FIGURE_PIECES[1:]     # rule 1 with the band top at 2.90 (Body never moves and carries the counter props)
HEAD_TURN = 30.0                      # the game's head turn toward a player (degrees each side), on top of the clips
HEAD_WALL_MARGIN = 0.2                # lead: the head keeps 0.2 inside rule 3 without the turn
ORDER = {c: list(PIECES[c]) for c in CHARS}
for _c in CHARS:
    _o = ORDER[_c]
    assert len(_o) <= MAX_PIECES and _o[:7] == FIGURE_PIECES, _c
    assert all(PIECES[_c][n][1] is None or _o.index(PIECES[_c][n][1]) < _o.index(n) for n in _o)
    for _n in _o:
        assert not PIECES[_c][_n][2] or not any(PIECES[_c][m][1] == _n for m in _o), (_c, _n)


def oname(c, p):
    return "vn3_%s_%s" % (c, p)


def pivot_rbx(c, p):
    return [round(v, 4) + 0.0 for v in bl2rbx(PIECES[c][p][0])]


def piece_table(c):
    return {p: {"pivot": pivot_rbx(c, p), "parent": PIECES[c][p][1]} for p in ORDER[c]}


# ------------------------------------------------------------------ THE STALL in the figure's frame (plan 2.5)
# World (studs): facade F (world x -281.0), +x toward the customer; the plaza / sidewalk top (the stand's bottom face,
# where her feet are) is world y 0.4 (BuildStreet L.sidewalk.topY). Proposed refit: keeperDepth 2.6, counterDepth 1.0,
# slabOver 0.3, slabTop 3.25, counterTopY 3.0, standBack 1.15 -> feet at F + 1.15.
FEET_WORLD = {"dx": 1.15, "y": 0.4}    # feet = (F + 1.15, 0.4)
STALLS = {
    "egg_shop": {
        "label": "Egg Shop counter (refit)",
        # boxes in the figure frame, Roblox axes (x her right, y up from her feet, z back; forward f = -z)
        "boxes": {
            "counter": ((-50.0, 0.0, -2.45), (50.0, 2.6, -1.45)),     # world F+2.6..F+3.6, y 0.4..3.0
            "slab": ((-50.0, 2.6, -2.75), (50.0, 2.85, -1.15)),       # world F+2.3..F+3.9, y 3.0..3.25
            "wall": ((-50.0, 0.0, 1.05), (50.0, 8.6, 30.0)),          # StoreBack face F+0.1, y 0.4..9
        },
        "world": {"counter": ("F+2.6", "F+3.6", 0.4, 3.0), "slab": ("F+2.3", "F+3.9", 3.0, 3.25),
                  "wall": ("<= F+0.1", "", 0.4, 9.0)},
        # the four rules (plan 2.5), figure frame: f = -z
        "r1_f": 1.10, "r1_y": (1.9, 2.87), "r1_y_strict": (1.9, 2.9),
        "r2_f": 1.15, "r2_y": 2.87,
        "r3_f": -1.03,
        "r4_y": 3.0,
    },
}
STALL_OF = {"standard": "egg_shop"}


# ------------------------------------------------------------------ 4x4 maths, Roblox axes (plain Python)
def mid():
    return [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]


def mmul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def mT(v):
    M = mid()
    M[0][3], M[1][3], M[2][3] = v[0], v[1], v[2]
    return M


def mS(s):
    M = mid()
    M[0][0], M[1][1], M[2][2] = s[0], s[1], s[2]
    return M


def mR(r):
    """CFrame.Angles(rad(x), rad(y), rad(z)) = Rx * Ry * Rz"""
    a, b, c = (math.radians(x) for x in r)
    Rx = [[1, 0, 0, 0], [0, math.cos(a), -math.sin(a), 0], [0, math.sin(a), math.cos(a), 0], [0, 0, 0, 1]]
    Ry = [[math.cos(b), 0, math.sin(b), 0], [0, 1, 0, 0], [-math.sin(b), 0, math.cos(b), 0], [0, 0, 0, 1]]
    Rz = [[math.cos(c), -math.sin(c), 0, 0], [math.sin(c), math.cos(c), 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    return mmul(mmul(Rx, Ry), Rz)


def minv(M):
    R = [[M[j][i] for j in range(3)] for i in range(3)]
    t = [-sum(R[i][k] * M[k][3] for k in range(3)) for i in range(3)]
    return [R[0] + [t[0]], R[1] + [t[1]], R[2] + [t[2]], [0.0, 0.0, 0.0, 1.0]]


def mapply(M, p):
    return [sum(M[i][k] * p[k] for k in range(3)) + M[i][3] for i in range(3)]


def mrot(M):
    return [M[0][:3] + [0.0], M[1][:3] + [0.0], M[2][:3] + [0.0], [0.0, 0.0, 0.0, 1.0]]


def euler_of(M, prev=None):
    sb = max(-1.0, min(1.0, M[0][2]))
    b = math.asin(sb)
    a = math.atan2(-M[1][2], M[2][2])
    c = math.atan2(-M[0][1], M[0][0])
    e = [math.degrees(a), math.degrees(b), math.degrees(c)]
    if prev is not None:
        e = [x + 360.0 * round((p - x) / 360.0) for x, p in zip(e, prev)]
    return e


def axis_angle(k, ang):
    x, y, z = k
    c, s, C = math.cos(ang), math.sin(ang), 1 - math.cos(ang)
    return [[c + x * x * C, x * y * C - z * s, x * z * C + y * s, 0.0],
            [y * x * C + z * s, c + y * y * C, y * z * C - x * s, 0.0],
            [z * x * C - y * s, z * y * C + x * s, c + z * z * C, 0.0],
            [0.0, 0.0, 0.0, 1.0]]


def frame(a, n):
    """4x4 rotation whose columns are a, n, a x n"""
    c = vcross(a, n)
    return [[a[0], n[0], c[0], 0.0], [a[1], n[1], c[1], 0.0], [a[2], n[2], c[2], 0.0], [0.0, 0.0, 0.0, 1.0]]


def mtrans(M):
    return [[M[j][i] for j in range(3)] + [0.0] for i in range(3)] + [[0.0, 0.0, 0.0, 1.0]]


def local_of(piv, pos, rot, scale=None):
    if scale is not None and any(abs(s - 1) > 1e-12 for s in scale):
        return mmul(mmul(mmul(mT(vadd(piv, pos)), mR(rot)), mS(scale)), mT(vmul(piv, -1)))
    return mmul(mmul(mT(vadd(piv, pos)), mR(rot)), mT(vmul(piv, -1)))


def bl_rot_to_rbx(axis_bl, deg):
    """a rotation about a Blender axis ("X" / "Y" / "Z") as a Roblox-space 4x4"""
    k = {"X": [1, 0, 0], "Y": [0, 1, 0], "Z": [0, 0, 1]}[axis_bl]
    return axis_angle(bl2rbx(k), math.radians(deg))


# ------------------------------------------------------------------ keys, easing, sampling (the game's maths)
EASES = ("linear", "constant", "sine_in", "sine_out", "sine_inout", "quad_in", "quad_out", "quad_inout",
         "cubic_out", "back_out")


def ease_fn(name, u):
    """Signature.luau / CharacterPose.luau EASE"""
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


def clean(v, nd):
    out = []
    for x in v:
        x = round(float(x), nd) + 0.0
        out.append(int(x) if x == int(x) else x)
    return out


def key(t, pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), ease="sine_inout"):
    assert ease in EASES, ease
    return {"t": round(t, 4), "pos": clean(pos, 4), "rotDeg": clean(rot, 3), "scale": clean(scale, 4), "ease": ease}


def sample(keys, t):
    if t <= keys[0]["t"]:
        k = keys[0]
        return k["pos"], k["rotDeg"], k["scale"]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            e = ease_fn(a["ease"], (t - a["t"]) / (b["t"] - a["t"]))
            return tuple([a[f][i] + (b[f][i] - a[f][i]) * e for i in range(3)] for f in ("pos", "rotDeg", "scale"))
    k = keys[-1]
    return k["pos"], k["rotDeg"], k["scale"]


def pose(c, pieces, tracks, t):
    """(rigid world per piece, visual world per piece incl. scale) at time t, Roblox model space"""
    world, vis = {}, {}
    for p in ORDER[c]:
        pos, rot, scl = sample(tracks[p], t)
        piv = pieces[p]["pivot"]
        par = pieces[p]["parent"]
        base = world[par] if par else mid()
        world[p] = mmul(base, local_of(piv, pos, rot))
        vis[p] = mmul(base, local_of(piv, pos, rot, scl))
    return world, vis


# ------------------------------------------------------------------ baking helpers (as shopkeepers_v2)
def grid(t0, t1, step=None):
    step = step or STEP
    assert abs(t0 * FPS - round(t0 * FPS)) < 1e-6 and abs(t1 * FPS - round(t1 * FPS)) < 1e-6 and t1 > t0, (t0, t1)
    n = max(1, int(math.ceil((t1 - t0) / step - 1e-9)))
    ts = [round(round((t0 + (t1 - t0) * i / n) * FPS) / FPS, 4) for i in range(n + 1)]
    assert len(set(ts)) == len(ts), ts
    return ts


def splice(tracks, p, t0, t1, new):
    old = tracks[p]
    tracks[p] = [k for k in old if k["t"] < t0 - 1e-9] + new + [k for k in old if k["t"] > t1 + 1e-9]
    ts = [k["t"] for k in tracks[p]]
    assert ts == sorted(ts) and len(set(ts)) == len(ts), (p, ts)


def prev_rot(tracks, p, t0):
    ks = [k for k in tracks[p] if k["t"] < t0 - 1e-9]
    return ks[-1]["rotDeg"] if ks else [0, 0, 0]


def refine(vals, fn):
    """vals [(t, payload, [eulers...])]; insert whole-frame samples where any Euler channel jumps > ANG_MAX"""
    i = 0
    while i < len(vals) - 1:
        (ta, _, ea), (tb, _, eb) = vals[i], vals[i + 1]
        fa, fb = int(round(ta * FPS)), int(round(tb * FPS))
        jump = max(max(abs(x - y) for x, y in zip(a, b)) for a, b in zip(ea, eb))
        if fb - fa >= 2 and jump > ANG_MAX:
            tm = round(((fa + fb) // 2) / FPS, 4)
            vals.insert(i + 1, fn(tm, ea))
            continue
        i += 1
    return vals


def bake_world(c, tracks, p, t0, t1, fn, ease_last="sine_inout", step=None):
    """keys of piece p on [t0, t1] so that its rigid world transform = fn(t, world)"""
    pcs = piece_table(c)
    piv = pcs[p]["pivot"]
    par = pcs[p]["parent"]

    def one(t, prev):
        W, _ = pose(c, pcs, tracks, t)
        L = mmul(minv(W[par]) if par else mid(), fn(t, W))
        e = euler_of(L, prev[0] if prev else None)
        tr = [L[0][3], L[1][3], L[2][3]]
        return (t, vsub(vadd(tr, mapply(mR(e), piv)), piv), [e])
    vals, prev = [], [prev_rot(tracks, p, t0)]
    for t in grid(t0, t1, step):
        v = one(t, prev)
        prev = v[2]
        vals.append(v)
    vals = refine(vals, one)
    new = [key(t, pos, e[0], ease="linear") for t, pos, e in vals]
    new[-1]["ease"] = ease_last
    splice(tracks, p, t0, t1, new)


def path_eval(wps, t, rest):
    """waypoints [(t, spec, ease)]; spec = "rest" | [x, y, z] | callable(t) -> [x, y, z]"""
    def ev(s):
        if isinstance(s, str):
            return list(rest)
        if callable(s):
            return s(t)
        return list(s)
    if t <= wps[0][0]:
        return ev(wps[0][1])
    for a, b in zip(wps, wps[1:]):
        if a[0] <= t <= b[0]:
            u = ease_fn(a[2], (t - a[0]) / (b[0] - a[0]))
            A, B = ev(a[1]), ev(b[1])
            return [A[i] + (B[i] - A[i]) * u for i in range(3)]
    return ev(wps[-1][1])


def scalar(points):
    def f(t):
        if t <= points[0][0]:
            return points[0][1]
        for a, b in zip(points, points[1:]):
            if a[0] <= t <= b[0]:
                return a[1] + (b[1] - a[1]) * ease_fn(a[2], (t - a[0]) / (b[0] - a[0]))
        return points[-1][1]
    return f


def mirror(v):
    return [-v[0], v[1], v[2]]


def new_tracks(c, d):
    return {p: [key(0), key(d)] for p in ORDER[c]}


def world_point(c, tracks, piece, t, p_model):
    W, _ = pose(c, piece_table(c), tracks, t)
    return mapply(W[piece], p_model)


# ------------------------------------------------------------------ two-bone arms (the kit's IK, Roblox model space)
REACH = []   # diagnostics (char, clip, arm, t, |target - shoulder|, max reach)
ARM_OF = {1: ("ArmR", "ForeR"), -1: ("ArmL", "ForeL")}


def fore_corners(c, side):
    """the 8 corners of the forearm + hand box at rest (Roblox model space)"""
    a = arm_rest(c, side)
    b = math.radians(a["beta"])
    w = [0.0, math.sin(b), math.cos(b)]
    out = []
    for s_ in (0.05, FORE_LEN):
        for x in (-FORE_W / 2, FORE_W / 2):
            for h in (-FORE_W / 2, FORE_W / 2):
                out.append(bl2rbx(vadd(vadd(a["E"], vmul(a["v"], s_)), vadd([x, 0, 0], vmul(w, h)))))
    return out


HAND_FLOOR = HAND_REST_Z - 0.004       # the IK lifts a hand whose lowest corner would go below this (rule 1 strict)


def arm_rbx(c, side):
    """rest arm in Roblox space: shoulder S0, elbow E0, hand centre H0, dirs u0 v0, plane normal n0, pole q0"""
    a = arm_rest(c, side)
    S0, E0, H0 = bl2rbx(a["S"]), bl2rbx(a["E"]), bl2rbx(a["H"])
    u0, v0 = vnorm(vsub(E0, S0)), vnorm(vsub(H0, E0))
    w0 = vnorm(vsub(H0, S0))
    q0 = vnorm(vsub(u0, vmul(w0, vdot(u0, w0))))
    n0 = vnorm(vcross(q0, w0))
    assert vlen(vsub(vnorm(vcross(u0, v0)), n0)) < 1e-9
    return {"S0": S0, "E0": E0, "H0": H0, "u0": u0, "v0": v0, "n0": n0, "q0": q0,
            "piv_arm": pivot_rbx(c, ARM_OF[side][0]), "piv_fore": pivot_rbx(c, ARM_OF[side][1])}


def ik_solve(S, T, pole, l2=L2):
    d_vec = vsub(T, S)
    d = vlen(d_vec)
    w = vmul(d_vec, 1.0 / d)
    dc = min(max(d, abs(L1 - l2) + 1e-4), L1 + l2 - 1e-4)
    q = vsub(pole, vmul(w, vdot(pole, w)))
    q = vnorm(q)
    ca = max(-1.0, min(1.0, (L1 * L1 + dc * dc - l2 * l2) / (2 * L1 * dc)))
    a = math.acos(ca)
    u = vadd(vmul(w, math.cos(a)), vmul(q, math.sin(a)))
    E = vadd(S, vmul(u, L1))
    v = vnorm(vsub(vadd(S, vmul(w, dc)), E))
    n = vnorm(vcross(q, w))
    return u, v, n, d


def grip_rest(c, side, grip=0.0):
    """the rest position of the grip point: on the forearm axis, `grip` beyond the hand centre (Roblox model)"""
    A = arm_rbx(c, side)
    return vadd(A["H0"], vmul(A["v0"], grip))


def ik_arm(c, tracks, side, wps, poles=None, clip="", lift=None, step=None, grip=0.0):
    """bake ArmX + ForeX on [t0, t1] so the hand centre follows wps (model frame; "rest" = the rest hand) with the
    elbow toward `poles` ([(t, spec, ease)], "rest" = the rest elbow direction); lift(t) raises the shoulder (studs,
    the arm piece's pos y in the torso frame). Body never moves, so model frame = world.
    grip > 0 (fix round 2): the controlled point is on the forearm axis `grip` beyond the hand centre (where a carried
    egg sits, fully outside the hand), and "rest" means that point at rest."""
    arm, fore = ARM_OF[side]
    A = arm_rbx(c, side)
    pcs = piece_table(c)
    t0, t1 = wps[0][0], wps[-1][0]
    poles = poles or [(t0, "rest", "linear"), (t1, "rest", "linear")]
    Fr_u = frame(A["u0"], A["n0"])
    Fr_v = frame(A["v0"], A["n0"])
    corners = fore_corners(c, side)
    G0 = grip_rest(c, side, grip)

    def one(t, prev):
        W, _ = pose(c, pcs, tracks, t)
        Wt = W[pcs[arm]["parent"]]
        sv = [0.0, lift(t) if lift else 0.0, 0.0]
        S = mapply(Wt, vadd(A["piv_arm"], sv))
        T = path_eval(wps, t, G0)
        pole = path_eval(poles, t, A["q0"])
        for _ in range(4):        # a hand never dips below HAND_FLOOR (a turning torso would tip a held hand)
            u, v, n, _ = ik_solve(S, T, pole, L2 + grip)
            RA = mmul(frame(u, n), mtrans(Fr_u))
            RF = mmul(frame(v, n), mtrans(Fr_v))
            WF = mmul(mmul(mT(vadd(S, vmul(u, L1))), RF), mT(vmul(A["E0"], -1)))
            low = min(mapply(WF, q)[1] for q in corners)
            if low >= HAND_FLOOR - 1e-6:
                break
            T = vadd(T, [0.0, HAND_FLOOR - low + 0.002, 0.0])
        LA = mmul(mtrans(mrot(Wt)), RA)
        LF = mmul(mtrans(RA), RF)
        eA = euler_of(LA, prev[0] if prev else None)
        eF = euler_of(LF, prev[1] if prev else None)
        return (t, sv, [eA, eF])
    vals, prev = [], [prev_rot(tracks, arm, t0), prev_rot(tracks, fore, t0)]
    for t in grid(t0, t1, step):
        v = one(t, prev)
        prev = v[2]
        vals.append(v)
    vals = refine(vals, one)
    na = [key(t, sv, e[0], ease="linear") for t, sv, e in vals]
    nf = [key(t, (0, 0, 0), e[1], ease="linear") for t, sv, e in vals]
    na[-1]["ease"] = nf[-1]["ease"] = "sine_inout"
    splice(tracks, arm, t0, t1, na)
    splice(tracks, fore, t0, t1, nf)
    for w in wps:
        if not isinstance(w[1], str):
            W, _ = pose(c, pcs, tracks, w[0])
            S = mapply(W[pcs[arm]["parent"]], A["piv_arm"])
            REACH.append((c, clip, arm, w[0], round(vlen(vsub(path_eval(wps, w[0], G0), S)), 3), L1 + L2 + grip))


def hand_point(c, tracks, side, t):
    """the hand centre (grip point) at t, model frame"""
    W, _ = pose(c, piece_table(c), tracks, t)
    return mapply(W[ARM_OF[side][1]], arm_rbx(c, side)["H0"])


def hold(c, tr, p, by, t0, t1, step=HOLD_STEP):
    """p follows `by` rigidly on [t0, t1] (offset taken at t0)"""
    pcs = piece_table(c)
    W0, _ = pose(c, pcs, tr, t0)
    off = mmul(minv(W0[by]), W0[p])
    bake_world(c, tr, p, t0, t1, lambda t, W: mmul(W[by], off), step=step)
    return {"piece": p, "by": by, "t0": t0, "t1": t1, "kind": "rigid"}


def carry(c, tr, p, side, t0, t1, off, rot_fn, step=HOLD_STEP, grip=0.0):
    """p's pivot rides at the grip point (the hand centre, or `grip` beyond it on the forearm axis) + off (model
    frame); its rotation (model frame, against its rest mesh) = rot_fn(t): an upright carry"""
    pcs = piece_table(c)
    piv = pcs[p]["pivot"]
    fore = ARM_OF[side][1]
    H0 = grip_rest(c, side, grip)

    def fn(t, W):
        at = vadd(mapply(W[fore], H0), off)
        return mmul(mmul(mT(at), rot_fn(t)), mT(vmul(piv, -1)))
    bake_world(c, tr, p, t0, t1, fn, step=step)
    return {"piece": p, "by": fore, "t0": t0, "t1": t1, "kind": "carry", "off": [round(x, 4) for x in off],
            "grip": grip}


# ------------------------------------------------------------------ clips: standard (bouncy, friendly)
# Roblox axes. Signs (CFrame.Angles about the joint): Torso / Head rx < 0 lean the top forward (-Z), rx > 0 back;
# ry < 0 turns toward her right (+X); rz > 0 tilts the top toward her left (-X).
PAN_DIP = 0.12                         # the pan's settled dip under the egg (fix round 1: 0.065 -> 0.12)


def rest_up(c, side, h=0.6, grip=0.0):
    """the rest hand (or its grip point) lifted straight up: hands leave and reach the counter vertically"""
    return vadd(grip_rest(c, side, grip), [0.0, h, 0.0])


def std_egg_rest_rot():
    """the hero egg's built-in tilt (model frame)"""
    return bl_rot_to_rbx("Y", STD["egg_tilt"])


def std_egg_points():
    E = bl2rbx(STD["egg"])
    pan_seat = bl2rbx([STD["pan"][0], STD["pan"][1], STD["pan_top"] + STD["egg_r"] * STD["egg_sz"]])
    return E, pan_seat


def std_upright(w):
    """egg rotation (model frame, against its rest mesh) at uprightness w (0 = its crooked rest, 1 = upright)"""
    return bl_rot_to_rbx("Y", -STD["egg_tilt"] * w)


GRIP = 0.45                            # fix round 2: a carried egg sits on the forearm axis 0.45 beyond the hand
#                                        centre, i.e. at the fingertips and wholly outside the hand and sleeve (S1)
POLE_GRAB = [0.5, 0.8, 0.3]            # elbow up and out over the basket: the forearm comes DOWN onto the egg
POLE_PAN = [1.0, 0.6, 0.1]             # elbow out and up at the pan: the forearm stays off her chest, and a cut blends clear of the slab
BUSY = {"standard": {"idle": [{"piece": "ForeR", "t0": 2.35, "t1": 4.35}]}}   # fix round 2: the fidget's
#                                        hand is off the counter: a one-shot that ENDS here does not blend into the
#                                        middle of it; the game holds rest until the window's end (code, SK1)
CARRY_MAX = 1.2                        # fix round 2 (lead, M3): an egg is off the basket at most 1.2 s in the idle


def std_idle():
    """hands on the counter; ONE fidget (fix round 2): she picks the crooked egg up, holds it up BESIDE and in front of
    her face (clear air to the head, the head rolls away from the hand), looks at it, sets it back STRAIGHT; the egg
    is off the basket 1.2 s. At 6.0 s, while she rests, it tips back crooked by itself, so the loop closes"""
    c, d = "standard", 7.0
    tr = new_tracks(c, d)
    t_grab, t_back = 2.75, 3.95
    E, _ = std_egg_points()
    look1, look2 = RF(2.05, 5.5, 1.55), RF(2.1, 5.58, 1.5)
    tr["Torso"] = [key(0), key(1.2, rot=(-1.2, 0, 0.7)), key(2.3, rot=(-0.3, 0, 0)), key(2.7, rot=(-10, -11, 0)),
                   key(3.1, rot=(-3, -6, 0)), key(3.55, rot=(-3, -6, 0)), key(3.9, rot=(-10, -11, 0)),
                   key(4.5, rot=(0, 0, 0)), key(6.2, rot=(-1.1, 0, -0.7)), key(d)]
    tr["Head"] = [key(0), key(1.0, rot=(2, 0, -2)), key(2.3), key(2.65, rot=(-16, -22, 0)),
                  key(3.1, rot=(-6, -22, 7)), key(3.35, rot=(-4, -20, 10)), key(3.55, rot=(-6, -22, 7)),
                  key(3.85, rot=(-16, -22, 0)), key(4.5), key(5.95, rot=(-10, -16, 0)), key(6.5, rot=(-8, -14, 5)),
                  key(d)]
    pole = [1.0, -0.55, 0.25]                             # elbow out to her side: the forearm stays clear of the face
    ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (2.35, "rest", "sine_inout"), (2.47, rest_up(c, 1, 0.6, GRIP), "linear"),
                      (2.6, RF(2.3, 4.55, 1.6), "sine_out"), (t_grab, E, "sine_inout"), (3.1, look1, "sine_inout"),
                      (3.35, look2, "sine_inout"), (3.55, look1, "sine_inout"), (3.8, vadd(E, [0.0, 0.35, 0.0]),
                      "sine_inout"), (t_back, E, "sine_inout"), (4.05, vadd(E, [0.0, 0.45, 0.0]), "sine_inout"),
                      (4.2, rest_up(c, 1, 0.6, GRIP), "sine_out"), (4.35, "rest", "linear"), (d, "rest", "linear")],
           [(0.0, "rest", "linear"), (2.47, "rest", "sine_inout"), (2.6, POLE_GRAB, "linear"),
            (t_grab, POLE_GRAB, "sine_inout"), (3.05, pole, "linear"), (3.6, pole, "sine_inout"), (3.8, POLE_GRAB, "linear"),
            (4.05, POLE_GRAB, "sine_inout"), (4.2, "rest", "linear"), (d, "rest", "linear")],
           clip="idle", step=HOLD_STEP, grip=GRIP)
    ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (d, "rest", "linear")], clip="idle")
    straight = euler_of(mtrans(std_egg_rest_rot()))
    tr["Egg"] = [key(0), key(6.0, rot=straight, ease="back_out"), key(6.45), key(d)]
    w = scalar([(t_grab, 0.0, "sine_inout"), (3.05, 1.0, "linear"), (t_back, 1.0, "linear")])
    holds = [carry(c, tr, "Egg", 1, t_grab, t_back, [0, 0, 0], lambda t: std_upright(w(t)), grip=GRIP)]
    return d, True, tr, holds


def std_greet():
    c, d = "standard", 1.2
    tr = new_tracks(c, d)
    up = RF(2.55, 6.15, 0.45)
    a, b = RF(2.12, 6.32, 0.5), RF(2.9, 6.08, 0.45)
    pole = [(0.0, "rest", "sine_inout"), (0.28, [1.0, -0.75, 0.15], "linear"), (0.95, [1.0, -0.75, 0.15], "sine_inout"),
            (d, "rest", "linear")]
    ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (0.1, rest_up(c, 1), "sine_inout"), (0.28, up, "sine_inout"),
                      (0.42, a, "sine_inout"), (0.58, b, "sine_inout"), (0.74, a, "sine_inout"), (0.9, b, "sine_inout"),
                      (1.08, rest_up(c, 1), "sine_out"), (1.2, "rest", "linear")], pole, clip="greet")
    tr["Torso"] = [key(0), key(0.3, rot=(-1, -4, -3)), key(0.9, rot=(-1, -4, -3)), key(d)]
    tr["Head"] = [key(0), key(0.3, rot=(-3, -4, 9)), key(0.9, rot=(-3, -2, 7)), key(d)]
    ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (d, "rest", "linear")], clip="greet")
    return d, False, tr, []


def std_thanks():
    c, d = "standard", 1.4
    tr = new_tracks(c, d)
    op, cl = RF(1.35, 4.75, 1.4), RF(0.45, 4.9, 1.5)     # fix round 2: claps out in front, clear of the shirt
    wps = [(0.0, "rest", "linear"), (0.1, rest_up(c, 1), "sine_inout"), (0.28, op, "quad_in"), (0.45, cl, "quad_out"),
           (0.6, op, "quad_in"), (0.78, cl, "sine_inout"), (0.95, cl, "sine_inout"), (1.12, op, "sine_inout"),
           (1.26, rest_up(c, 1, 0.9), "sine_out"),
           (1.4, "rest", "linear")]
    pr = [1.0, 0.0, 0.5]                                  # fix round 2: elbows out, forearms off the shirt
    poles = [(0.0, "rest", "sine_inout"), (0.28, pr, "linear"), (0.95, pr, "sine_inout"), (1.4, "rest", "linear")]
    tr["Torso"] = [key(0), key(0.3, rot=(-3, 0, 0)), key(0.45, rot=(-0.5, 0, 0), ease="quad_out"),
                   key(0.6, rot=(-3, 0, 0)), key(0.78, rot=(-0.5, 0, 0), ease="quad_out"), key(1.0, rot=(-1, 0, 0)),
                   key(1.35), key(d)]
    tr["Head"] = [key(0), key(0.45, rot=(-2, 0, -10)), key(0.78, rot=(-2, 0, 10)), key(1.0, rot=(-2, 0, 3)),
                  key(1.35), key(d)]
    ik_arm(c, tr, 1, wps, poles, clip="thanks")
    ik_arm(c, tr, -1, [(t, x if isinstance(x, str) else mirror(x), e) for t, x, e in wps],
           [(t, x if isinstance(x, str) else mirror(x), e) for t, x, e in poles], clip="thanks")
    return d, False, tr, []


def std_shrug():
    c, d = "standard", 1.5
    tr = new_tracks(c, d)
    o1, o2 = RF(2.85, 4.62, 0.75), RF(2.8, 4.55, 0.75)
    wps = [(0.0, "rest", "linear"), (0.12, rest_up(c, 1), "sine_inout"), (0.38, o1, "linear"), (1.0, o2, "sine_inout"),
           (1.28, rest_up(c, 1), "sine_out"), (1.4, "rest", "linear"), (1.5, "rest", "linear")]
    pr = [0.15, -1.0, 0.4]
    poles = [(0.0, "rest", "sine_inout"), (0.38, pr, "linear"), (1.0, pr, "sine_inout"), (1.4, "rest", "linear"),
             (1.5, "rest", "linear")]
    lift = scalar([(0.0, 0.0, "sine_inout"), (0.38, 0.1, "linear"), (1.0, 0.1, "sine_inout"), (1.4, 0.0, "linear")])
    tr["Torso"] = [key(0), key(0.38, rot=(-0.5, 0, -2)), key(1.0, rot=(-0.5, 0, -2)), key(1.4), key(d)]
    tr["Head"] = [key(0), key(0.38, rot=(-3, 0, 14)), key(1.0, rot=(-3, 0, 12)), key(1.4), key(d)]
    ik_arm(c, tr, 1, wps, poles, clip="shrug", lift=lift)
    ik_arm(c, tr, -1, [(t, x if isinstance(x, str) else mirror(x), e) for t, x, e in wps],
           [(t, x if isinstance(x, str) else mirror(x), e) for t, x, e in poles], clip="shrug", lift=lift)
    return d, False, tr, []


def std_action():
    """WEIGHS AN EGG (fix round 2): lifts the yellow egg from the basket, shows it beside her shoulder, sets it on the
    scale (the pan dips, the needle swings) and puts her right hand back on the counter; her LEFT hand taps the dial
    twice (the needle jumps), she reads it and nods; the right hand picks the egg up and puts it back"""
    c, d = "standard", 4.6
    tr = new_tracks(c, d)
    E, seat = std_egg_points()
    seat_d = vadd(seat, [0.0, -PAN_DIP, 0.0])
    show = RF(2.4, 4.95, 1.45)
    hx = (STD["housing"][0][0] + STD["housing"][0][1]) / 2
    hf = (STD["housing"][1][0] + STD["housing"][1][1]) / 2
    tap = RF(-1.45, STD["housing_top"] + 0.50, hf)       # fix round 2: her LEFT hand taps the housing's outer top edge, low
    tap_up = vadd(tap, [0.0, 0.22, 0.0])
    t_grab, t_set, t_pick, t_back = 0.55, 1.65, 3.3, 4.1
    tr["Torso"] = [key(0), key(0.45, rot=(-11, -12, 0)), key(0.95, rot=(-6, -8, 0)), key(1.4, rot=(-4, 9, 0)),
                   key(1.65, rot=(-4, 9, 0)), key(1.95, rot=(-8, -4, 0)), key(2.55, rot=(-8, -3, 0)),
                   key(2.75, rot=(-5, 2, 1)), key(2.9, rot=(-6, 7, -1)), key(3.05, rot=(-4, 10, 1)),
                   key(3.3, rot=(-3, 12, 0)), key(3.75, rot=(-11, -12, 0)), key(4.1, rot=(-11, -12, 0)), key(4.5),
                   key(d)]
    tr["Head"] = [key(0), key(0.45, rot=(-14, -16, 0)), key(0.95, rot=(-4, -22, 4)), key(1.45, rot=(-14, 0, 0)),
                  key(2.0, rot=(-14, 12, 0)), key(2.55, rot=(-14, 4, 0)), key(2.7, rot=(-4, 0, 4)),
                  key(2.85, rot=(-16, 0, 4)), key(3.0, rot=(-4, 0, 4)), key(3.15, rot=(-16, 0, 0)),
                  key(3.75, rot=(-14, -16, 0)), key(4.1, rot=(-14, -14, 0)), key(4.5), key(d)]
    pole = [1.0, -0.6, 0.3]
    ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (0.1, rest_up(c, 1, 0.6, GRIP), "sine_inout"),
                      (0.28, RF(2.3, 4.55, 1.6), "sine_out"), (t_grab, E, "sine_inout"), (0.95, show, "sine_inout"),
                      (1.35, vadd(seat, [0.0, 0.35, 0.0]), "sine_inout"), (t_set, seat, "sine_out"),
                      (1.8, vadd(seat, [0.3, 0.35, 0.0]), "sine_inout"), (1.95, rest_up(c, 1, 0.6, GRIP), "sine_inout"),
                      (2.15, "rest", "linear"), (2.55, "rest", "sine_inout"), (2.75, rest_up(c, 1, 0.6, GRIP), "sine_inout"),
                      (2.95, vadd(seat_d, [0.0, 0.35, 0.0]), "sine_inout"), (t_pick, seat_d, "sine_inout"),
                      (3.45, vadd(seat, [0.0, 0.4, 0.0]), "sine_inout"), (3.62, vadd(seat, [0.5, 0.6, 0.0]), "sine_inout"),
                      (3.85, vadd(E, [0.0, 0.35, 0.0]), "sine_inout"), (t_back, E, "sine_inout"),
                      (4.22, vadd(E, [-0.1, 0.7, 0.0]), "sine_inout"), (4.38, rest_up(c, 1, 0.8, GRIP), "sine_out"),
                      (4.5, "rest", "linear"), (d, "rest", "linear")],
           [(0.0, "rest", "linear"), (0.1, "rest", "sine_inout"), (0.3, POLE_GRAB, "linear"),
            (t_grab, POLE_GRAB, "sine_inout"), (0.95, pole, "sine_inout"), (1.35, POLE_PAN, "linear"),
            (1.8, POLE_PAN, "sine_inout"), (1.95, "rest", "linear"), (2.75, "rest", "sine_inout"), (2.95, POLE_PAN, "linear"),
            (t_pick, POLE_PAN, "sine_inout"), (3.45, POLE_PAN, "sine_inout"), (3.62, pole, "sine_inout"),
            (3.85, POLE_GRAB, "linear"), (4.22, POLE_GRAB, "sine_inout"), (4.34, "rest", "linear"), (d, "rest", "linear")],
           clip="action", step=HOLD_STEP, grip=GRIP)
    pl = [-0.5, -0.8, 0.4]                                # fix round 2: elbow down and back, the forearm low (not across her face)
    l_out = vadd(arm_rbx(c, -1)["H0"], [-0.25, 0.06, 0.0])   # left hand rests a little outward while she turns to the pan
    ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (1.72, "rest", "linear"), (1.84, rest_up(c, -1, 1.2), "sine_inout"),
                       (2.0, tap_up, "sine_in"), (2.15, tap, "sine_out"), (2.3, tap_up, "sine_in"), (2.45, tap, "sine_out"),
                       (2.65, tap_up, "sine_inout"), (2.86, rest_up(c, -1, 1.2), "sine_out"), (3.0, l_out, "sine_inout"),
                       (3.5, l_out, "sine_inout"), (3.8, "rest", "linear"), (d, "rest", "linear")],
           [(0.0, "rest", "linear"), (1.84, "rest", "sine_inout"), (2.0, pl, "linear"), (2.65, pl, "sine_inout"),
            (2.86, "rest", "linear"), (d, "rest", "linear")], clip="action", step=HOLD_STEP)
    # the pan dips under the egg (and bounces), comes back when the egg is lifted; the needle swings, jumps on each tap
    tr["Pan"] = [key(0), key(t_set, ease="quad_out"), key(1.8, pos=(0, -0.14, 0)), key(1.92, pos=(0, -0.10, 0)),
                 key(2.04, pos=(0, -PAN_DIP, 0)), key(t_pick, pos=(0, -PAN_DIP, 0)), key(3.6), key(d)]
    tr["Needle"] = [key(0), key(t_set, ease="quad_out"), key(1.82, rot=(0, 0, -112)), key(1.95, rot=(0, 0, -84)),
                    key(2.05, rot=(0, 0, -95)), key(2.17, rot=(0, 0, -106), ease="quad_out"), key(2.3, rot=(0, 0, -95)),
                    key(2.47, rot=(0, 0, -106), ease="quad_out"), key(2.6, rot=(0, 0, -95)),
                    key(t_pick, rot=(0, 0, -95), ease="quad_out"), key(3.48, rot=(0, 0, 14)), key(3.6), key(d)]
    w_in = scalar([(t_grab, 0.0, "sine_inout"), (0.8, 1.0, "linear"), (t_set, 1.0, "linear")])
    w_out = scalar([(t_pick, 1.0, "linear"), (3.85, 1.0, "sine_inout"), (t_back, 0.0, "linear")])
    holds = [carry(c, tr, "Egg", 1, t_grab, t_set, [0, 0, 0], lambda t: std_upright(w_in(t)), grip=GRIP)]
    holds.append(hold(c, tr, "Egg", "Pan", t_set, t_pick))
    holds.append(carry(c, tr, "Egg", 1, t_pick, t_back, [0, 0, 0], lambda t: std_upright(w_out(t)), grip=GRIP))
    return d, False, tr, holds


CLIPS = {"standard": {"idle": std_idle, "greet": std_greet, "thanks": std_thanks, "shrug": std_shrug,
                      "action": std_action}}
# gesture windows (informational: the lowest gesture-hand centre inside the window)
GESTURE = {"standard": {"idle": (3.1, 3.55, ["ForeR"]), "greet": (0.28, 0.9, ["ForeR"]),
                        "thanks": (0.28, 0.95, ["ForeR", "ForeL"]), "shrug": (0.38, 1.0, ["ForeR", "ForeL"]),
                        "action": (0.95, 2.65, ["ForeR"])}}
# rule 4 as ruled by the lead (fix round 1): at the PEAK pose of each key gesture every vertex of the gesturing
# forearm + hand and of any shown prop is above y 3.0 (hands lifting off the slab and a lean's waistband are exempt)
PEAKS = {"standard": {"idle": [(3.35, ["ForeR", "Egg"], "looks at the egg")],
                      "greet": [(0.58, ["ForeR"], "wave")],
                      "thanks": [(0.45, ["ForeR", "ForeL"], "clap 1"), (0.78, ["ForeR", "ForeL"], "clap 2")],
                      "shrug": [(0.7, ["ForeR", "ForeL"], "shrug")],
                      "action": [(0.95, ["ForeR", "Egg"], "shows the egg"), (1.92, ["Egg", "Pan"], "egg on the scale"),
                                 (2.15, ["ForeL"], "taps the dial"), (2.45, ["ForeL"], "taps again")]}}


def prop_boxes(c, shrink=0.01):
    """what stands still on her counter, as boxes (Roblox model space, shrunk a little: touching is allowed); the
    hands must never enter them"""
    if c != "standard":
        return []

    def bb(name, x0, x1, y0, y1, z0, z1):
        return (name, (x0 + shrink, z0 + shrink, -y1 + shrink), (x1 - shrink, z1 - shrink, -y0 - shrink))
    bx, by = STD["basket"]
    rs, sz = STD["egg_small_r"], STD["egg_small_z"]
    out = [bb("basket", bx - 0.70, bx + 0.70, by - 0.70, by + 0.70, PROP_Z, STD["basket_rim_top"])]
    for i, (ox, oy, _) in enumerate(STD["eggs"]):
        out.append(bb("egg%d" % i, bx + ox - rs, bx + ox + rs, by + oy - rs, by + oy + rs, sz - rs * 1.3, sz + rs * 1.3))
    sx, sy = STD["scale"]
    w, dp, h = STD["scale_size"]
    out.append(bb("scale base", sx - w / 2, sx + w / 2, sy - dp / 2, sy + dp / 2, PROP_Z, PROP_Z + h))
    (hx0, hx1), (hy0, hy1) = STD["housing"]
    out.append(bb("dial housing", hx0, hx1, hy0, hy1, PROP_Z + h, STD["housing_top"]))
    px, py, pz = STD["pan"]
    out.append(bb("pan", px - 0.49, px + 0.49, py - 0.49, py + 0.49, pz - 0.14, STD["pan_top"]))
    return out

_AUTHORED = None


def authored():
    global _AUTHORED
    if _AUTHORED is None:
        _AUTHORED = {c: {n: CLIPS[c][n]() for n in CLIP_NAMES} for c in CHARS}
    return _AUTHORED


# ------------------------------------------------------------------ motion checks (plain Python)
REST = {"pos": [0, 0, 0], "rotDeg": [0, 0, 0], "scale": [1, 1, 1]}


def check_motion(m):
    assert m["format"] == MOTION_FORMAT and list(m["characters"]) == CHARS
    for c, cm in m["characters"].items():
        assert cm["order"] == ORDER[c] and list(cm["clips"]) == list(CLIP_NAMES), c
        assert cm["pieces"] == piece_table(c), c
        idle = cm["clips"]["idle"]
        for name, clip in cm["clips"].items():
            lo, hi = LIMITS[name]
            assert lo <= clip["duration"] <= hi, (c, name, clip["duration"])
            assert clip["loop"] == (name == "idle"), (c, name)
            assert set(clip["tracks"]) == set(ORDER[c]), (c, name)
            for piece, keys in clip["tracks"].items():
                ts = [k["t"] for k in keys]
                assert ts == sorted(ts) and len(set(ts)) == len(ts), (c, name, piece)
                assert ts[0] == 0 and abs(ts[-1] - clip["duration"]) < 1e-9, (c, name, piece)
                for k in keys:
                    assert k["ease"] in EASES, (c, name, piece, k)
                    assert abs(k["t"] * FPS - round(k["t"] * FPS)) < 1e-6, (c, name, piece, k["t"])
                    if k["scale"] != [1, 1, 1]:
                        assert PIECES[c][piece][2], (c, name, piece, "scale key on an unscaled piece")
                rest = idle["tracks"][piece][0]
                for f in ("pos", "rotDeg", "scale"):
                    assert rest[f] == REST[f], (c, piece, "idle does not start at rest")
                    assert keys[0][f] == rest[f], (c, name, piece, "does not start at rest")
                    assert keys[-1][f] == rest[f], (c, name, piece, "does not end at rest / loop does not close")
            for h in clip.get("holds", []):
                assert h["piece"] in ORDER[c] and h["by"] in ORDER[c] and 0 < h["t0"] < h["t1"] < clip["duration"]
            # Body never moves (plan 2.3: legs and pelvis stand still; every lean turns at the waist)
            assert all(k["pos"] == [0, 0, 0] and k["rotDeg"] == [0, 0, 0] for k in clip["tracks"]["Body"]), (c, name)
        for p in ORDER[c]:
            sc = any(k["scale"] != [1, 1, 1] for cl in cm["clips"].values() for k in cl["tracks"][p])
            assert sc == PIECES[c][p][2], (c, p, "scaled flag")


def check_holds(cm, c, tol=0.015):   # fix round 2: 0.01 -> 0.015 (the grip point sits 0.45 farther out on the forearm)
    """inside every hold window: a rigid hold keeps the piece's transform against its holder constant; a carry keeps
    the piece's pivot at the hand centre + its offset"""
    worst = 0.0
    for name, clip in cm["clips"].items():
        for h in clip.get("holds", []):
            n = int(round((h["t1"] - h["t0"]) * FPS))
            ref = None
            piv = cm["pieces"][h["piece"]]["pivot"]
            side = 1 if h["by"] == "ForeR" else -1
            for f in range(n + 1):
                t = h["t0"] + f / FPS
                W, _ = pose(c, cm["pieces"], clip["tracks"], t)
                if h["kind"] == "rigid":
                    rel = mmul(minv(W[h["by"]]), W[h["piece"]])
                    val = [rel[i][j] for i in range(3) for j in range(4)]
                    if ref is None:
                        ref = val
                    worst = max(worst, max(abs(a - b) for a, b in zip(val, ref)))
                else:
                    want = vadd(mapply(W[h["by"]], grip_rest(c, side, h.get("grip", 0.0))), h["off"])
                    worst = max(worst, vlen(vsub(mapply(W[h["piece"]], piv), want)))
    assert worst < tol, (c, "held prop drifts from the hand", worst)
    return worst


# ------------------------------------------------------------------ clearance: the four rules of plan 2.5
def read_mesh_geo(path):
    import struct
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    Pts = [struct.unpack_from("<3f", data, 25 + vsize * i) for i in range(nv)]
    off = 25 + vsize * nv
    return Pts, [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]


def _tri_box(a, b, c, lo, hi):
    """triangle / AABB overlap (separating axes; touching counts as overlap)"""
    ctr = [(lo[i] + hi[i]) / 2 for i in range(3)]
    h = [(hi[i] - lo[i]) / 2 for i in range(3)]
    v = [vsub(p, ctr) for p in (a, b, c)]
    for i in range(3):
        if min(p[i] for p in v) > h[i] or max(p[i] for p in v) < -h[i]:
            return False
    e = [vsub(v[1], v[0]), vsub(v[2], v[1]), vsub(v[0], v[2])]
    n = vcross(e[0], e[1])
    r = sum(h[i] * abs(n[i]) for i in range(3))
    if abs(vdot(n, v[0])) > r:
        return False
    for ei in e:
        for ax in ([1, 0, 0], [0, 1, 0], [0, 0, 1]):
            L = vcross(ax, ei)
            if vlen(L) < 1e-12:
                continue
            ps = [vdot(L, p) for p in v]
            r = sum(h[i] * abs(L[i]) for i in range(3))
            if min(ps) > r or max(ps) < -r:
                return False
    return True


def _depth_in(p, lo, hi):
    if all(lo[i] < p[i] < hi[i] for i in range(3)):
        return min(min(p[i] - lo[i], hi[i] - p[i]) for i in range(3))
    return 0.0


def rule_zones(st, strict=False):
    """the rules as forbidden boxes (Roblox figure frame); a part of any piece inside one breaks the rule"""
    big = 1e3
    y1 = st["r1_y_strict"] if strict else st["r1_y"]
    return {
        "R1": ((-big, y1[0], -big), (big, y1[1] - 1e-4, -st["r1_f"])),
        "R2": ((-big, -big, -big), (big, st["r2_y"] - 1e-4, -st["r2_f"])),
        "R3": ((-big, -big, -st["r3_f"]), (big, big, big)),
    }


def clearance(c, cm, mesh_dir=None, every=1):
    """every `every` frames (1 = 0.01 s, includes every 0.05 s) of every clip: posed vertices against the stall
    boxes and the four rules; plus an exact triangle test against the boxes and rule zones every 0.05 s.
    Returns {clip: {...}}"""
    st = STALLS[STALL_OF[c]]
    mesh_dir = mesh_dir or RBX
    geo = {}
    for p in ORDER[c]:
        Pts, F = read_mesh_geo(os.path.join(mesh_dir, oname(c, p) + ".mesh"))
        uniq = sorted({tuple(round(x, 5) for x in v) for v in Pts})
        geo[p] = (uniq, [tuple(Pts[i] for i in f) for f in F])
    zones = rule_zones(st)
    zstrict = rule_zones(st, strict=True)["R1"]
    out = {}
    A = {s: arm_rbx(c, s) for s in (1, -1)}
    for name, clip in cm["clips"].items():
        n = int(round(clip["duration"] * FPS))
        r = {"counter": (0.0, 0), "slab": (0.0, 0), "wall": (0.0, 0), "R1": (0.0, 0), "R1strict": (0.0, 0),
             "R2": (0.0, 0), "R3": (0.0, 0), "tri": 0, "tri_where": "",
             "m_r1": 9.0, "m_r2": 9.0, "m_r3": 9.0, "slab_air": 9.0, "fig_air": 9.0, "prop_hits": 0, "prop_where": ""}
        g = GESTURE[c].get(name)
        gest_low = 9.0
        r["head_r3"], r["head_r3_turn"], r["moved_low"] = 9.0, 9.0, (9.0, 0, "")
        first = {}
        hp = cm["pieces"]["Head"]
        for f in range(0, n + 1, every):
            t = f / FPS
            W, vis = pose(c, cm["pieces"], clip["tracks"], t)
            hpos, hrot, _ = sample(clip["tracks"]["Head"], t)
            for yaw in (-HEAD_TURN, 0.0, HEAD_TURN):
                Mh = mmul(mmul(mmul(W[hp["parent"]], mT(vadd(hp["pivot"], hpos))), mmul(mR((0, yaw, 0)), mR(hrot))),
                          mT(vmul(hp["pivot"], -1)))
                lo = min(-mapply(Mh, v)[2] for v in geo["Head"][0]) - st["r3_f"]
                if yaw == 0.0:
                    r["head_r3"] = min(r["head_r3"], lo)
                r["head_r3_turn"] = min(r["head_r3_turn"], lo)
            for p in ORDER[c]:        # SK1's reading of rule 4: a vertex that moved > 0.10 from frame 0 is above 3.0
                M = vis[p]
                for i, v in enumerate(geo[p][0]):
                    q = mapply(M, v)
                    if f == 0:
                        first[(p, i)] = q
                    elif q[1] < r["moved_low"][0] and vlen(vsub(q, first[(p, i)])) > 0.10:
                        r["moved_low"] = (q[1], t, p)
            for p in ORDER[c]:
                M = vis[p]
                for v in geo[p][0]:
                    q = mapply(M, v)
                    fwd, y = -q[2], q[1]
                    for bn in ("counter", "slab", "wall"):
                        dp = _depth_in(q, *st["boxes"][bn])
                        if dp > r[bn][0]:
                            r[bn] = (dp, t, p)
                    if st["r1_y"][0] <= y < st["r1_y"][1]:
                        r["m_r1"] = min(r["m_r1"], st["r1_f"] - fwd)
                        if fwd > st["r1_f"] and fwd - st["r1_f"] > r["R1"][0]:
                            r["R1"] = (fwd - st["r1_f"], t, p)
                    if p in STRICT_PIECES and st["r1_y_strict"][0] <= y <= st["r1_y_strict"][1]:
                        if fwd > st["r1_f"] and fwd - st["r1_f"] > r["R1strict"][0]:
                            r["R1strict"] = (fwd - st["r1_f"], t, p)
                    if fwd > st["r2_f"]:
                        r["m_r2"] = min(r["m_r2"], y - st["r2_y"])
                        if fwd < -st["boxes"]["slab"][0][2]:
                            r["slab_air"] = min(r["slab_air"], y - st["boxes"]["slab"][1][1])
                            if p in STRICT_PIECES:
                                r["fig_air"] = min(r["fig_air"], y - st["boxes"]["slab"][1][1])
                        if y < st["r2_y"] and st["r2_y"] - y > r["R2"][0]:
                            r["R2"] = (st["r2_y"] - y, t, p)
                    r["m_r3"] = min(r["m_r3"], fwd - st["r3_f"])
                    if fwd < st["r3_f"] and st["r3_f"] - fwd > r["R3"][0]:
                        r["R3"] = (st["r3_f"] - fwd, t, p)
            if g and g[0] <= t <= g[1]:
                for fp in g[2]:
                    side = 1 if fp == "ForeR" else -1
                    gest_low = min(gest_low, mapply(vis[fp], A[side]["H0"])[1])
            if f % 5 == 0:     # exact triangles against the boxes and the rule zones, every 0.05 s
                for p in ORDER[c]:
                    M = vis[p]
                    boxes = [("counter",) + st["boxes"]["counter"], ("slab",) + st["boxes"]["slab"],
                             ("wall",) + st["boxes"]["wall"]] + [(k,) + zones[k] for k in zones]
                    if p in STRICT_PIECES:
                        boxes.append(("R1strict",) + zstrict)
                    tris = None
                    for bn, lo, hi in boxes:
                        if tris is None:
                            tris = [[mapply(M, x) for x in tri] for tri in geo[p][1]]
                            bb_lo = [min(q[i] for tri in tris for q in tri) for i in range(3)]
                            bb_hi = [max(q[i] for tri in tris for q in tri) for i in range(3)]
                        if any(bb_lo[i] > hi[i] or bb_hi[i] < lo[i] for i in range(3)):
                            continue
                        for tri in tris:
                            if _tri_box(tri[0], tri[1], tri[2], lo, hi):
                                r["tri"] += 1
                                r["tri_where"] = "%s %s %.2f s" % (p, bn, t)
                                break
                    if p in ("ForeR", "ForeL"):    # her hands never enter the other eggs, the basket or the scale
                        for bn, lo, hi in prop_boxes(c):
                            if bn == "pan":       # the pan's box moves with the pan (it dips under the egg)
                                dy = vis["Pan"][1][3]
                                lo, hi = [lo[0], lo[1] + dy, lo[2]], [hi[0], hi[1] + dy, hi[2]]
                            if any(bb_lo[i] > hi[i] or bb_hi[i] < lo[i] for i in range(3)):
                                continue
                            if any(_tri_box(tri[0], tri[1], tri[2], lo, hi) for tri in tris):
                                r["prop_hits"] += 1
                                r["prop_where"] = "%s %s %.2f s" % (p, bn, t)
                                r.setdefault("prop_list", []).append((p, bn, t))
        r["peaks"] = []
        for tp, pcs_, label in PEAKS[c].get(name, []):
            _, vis = pose(c, cm["pieces"], clip["tracks"], tp)
            low = min(mapply(vis[p], v)[1] for p in pcs_ for v in geo[p][0])
            r["peaks"].append((label, tp, "+".join(pcs_), low))
        r["gesture_low"] = gest_low if g else None
        if r["moved_low"][0] > 8:
            r["moved_low"] = (None, 0, "")
        out[name] = r
    return out


def print_clearance(c, res):
    st = STALLS[STALL_OF[c]]
    print("  %s clearance against %s (figure frame; worst value per clip, studs; 0.00 = never inside):" %
          (c, st["label"]))
    print("    clip     counter  slab   wall   R1     R1s    R2     R3   | margins: R1     R2     R3   prop-air "
          "hand-air | tri-hits | gesture hand low (R4 >= %.2f)" % st["r4_y"])
    for name, r in res.items():
        print("    %-7s  %5.2f   %5.2f  %5.2f  %5.2f  %5.2f  %5.2f  %5.2f |       %5.2f  %5.3f  %5.2f  %5.3f    %5.3f "
              "| %4d     | %s" % (name, r["counter"][0], r["slab"][0], r["wall"][0], r["R1"][0], r["R1strict"][0],
                                  r["R2"][0], r["R3"][0], r["m_r1"], r["m_r2"], r["m_r3"], r["slab_air"], r["fig_air"],
                                  r["tri"],
                                  "-" if r["gesture_low"] is None else "%.2f" % r["gesture_low"]))
        if r["tri"]:
            print("             last triangle hit: %s" % r["tri_where"])
    print("    head against rule 3 (wall): clip, margin at rest pose / clips (lead: >= %.2f), with the game's +-%d deg "
          "head turn (>= 0 in idle; the turn is off in one-shots); lowest vertex that moved > 0.10 (SK1's R4 reading, informational):" % (
              HEAD_WALL_MARGIN, HEAD_TURN))
    for name, r in res.items():
        ml = r["moved_low"]
        print("    %-7s  head %.2f   turned %.2f   moved-low %s" % (name, r["head_r3"], r["head_r3_turn"],
              "none" if ml[0] is None else "%.2f (%s %.2f s)" % (ml[0], ml[2], ml[1])))
    print("    rule 4 (lead's ruling): lowest vertex of the gesturing hand / shown prop at each PEAK pose (>= %.2f); "
          "hands against the other eggs, basket and scale (triangle hits every 0.05 s, must be 0):" % st["r4_y"])
    for name, r in res.items():
        print("    %-7s  %s | hand-prop hits %d%s" % (name, ", ".join("%s %.2f s (%s) %.2f" % pk for pk in r["peaks"]),
              r["prop_hits"], (" last: " + r["prop_where"]) if r["prop_hits"] else ""))


def assert_clearance(c, res):
    st = STALLS[STALL_OF[c]]
    for name, r in res.items():
        for k in ("counter", "slab", "wall", "R1", "R1strict", "R2", "R3"):
            assert r[k][0] == 0.0, (c, name, k, r[k])
        assert r["tri"] == 0, (c, name, "a triangle crosses a stall box or rule zone", r["tri_where"])
        for label, tp, pcs_, low in r["peaks"]:
            assert low >= st["r4_y"], (c, name, "gesture peak below the counter line", label, tp, pcs_, low)
        assert r["peaks"], (c, name, "no peak pose listed")
        assert r["prop_hits"] == 0, (c, name, "a hand enters an egg, the basket or the scale", r["prop_where"])
        assert r["head_r3"] >= HEAD_WALL_MARGIN, (c, name, "head nearer the wall than the lead's margin", r["head_r3"])
        if name == "idle":    # the game eases the head turn to 0 while any one-shot plays (M14 ruling 5f.5)
            assert r["head_r3_turn"] >= 0.0, (c, name, "a turned head reaches the wall limit", r["head_r3_turn"])


# ------------------------------------------------------------------ fix round 2 (after RC4): the figure against itself
# Oriented boxes fitted to each part at rest (as RC4's measure: the shirt block, the head block, the arm blocks, the
# egg), separating-axis test between pairs. sep > 0: the boxes are at least that far apart; sep < 0: they overlap by
# -sep. "Beyond rest" = overlap minus what the pair already has at rest (the arms touch the shirt by design).
SELF_CORE = {"Torso": ((-1.15, WAIST, -0.62), (1.15, NECK, 0.62)), "Head": ((-0.75, NECK, -0.75), (0.75, HEAD_TOP, 0.75))}
SELF_PAIRS = [("ForeR", "ForeL"), ("ForeR", "Torso"), ("ForeL", "Torso"), ("ForeR", "Head"), ("ForeL", "Head"),
              ("ArmR", "Head"), ("ArmL", "Head"), ("ArmR", "ArmL"), ("ForeR", "ArmL"), ("ForeL", "ArmR"),
              ("ArmR", "Torso"), ("ArmL", "Torso"), ("Egg", "Torso"), ("Egg", "Head"), ("Egg", "ForeL"),
              ("Egg", "ArmR"), ("Egg", "ArmL")]
SELF_TOL = 0.05                        # studs beyond rest, any pair, any clip
SHOULDER_TOL = 0.30                    # upper arm against the shirt: the shoulder joint of a block arm whose top reaches
#                                        0.3 above its pivot (classic avatar); not in the lead's list, kept under 0.30
SELF_ALLOW = {("thanks", "ForeR-ForeL"): 0.25}   # named: the held clap, "hands pressed together" (RC4 accepts 0.23)
# lead: while the egg is held up in the idle fidget, at least 0.15 of air between hand / egg and the head
SELF_GAP = {"standard": {"idle": (2.75, 3.95, ["ForeR-Head", "Egg-Head"], 0.15)}}
ACTION_SRC_STEP = 0.02                 # blend sources in the action: every 0.02 s (the dial taps are short)
BLEND_TIME = 0.15                      # the game's blend between clips (CharacterPlan: smoothstep over 0.15 s)
ONE_SHOTS = ("greet", "thanks", "shrug")


def _obb_rest(Pts, pitch=True, core=None):
    best = None
    for a in ([x * 0.5 for x in range(-180, 181)] if pitch else [0.0]):
        R = mR((a, 0, 0))
        Q = [[sum(R[k][i] * v[k] for k in range(3)) for i in range(3)] for v in Pts]   # R^T v
        lo = [min(q[i] for q in Q) for i in range(3)]
        hi = [max(q[i] for q in Q) for i in range(3)]
        vol = (hi[0] - lo[0]) * (hi[1] - lo[1]) * (hi[2] - lo[2])
        if best is None or vol < best[0] - 1e-9:
            best = (vol, R, lo, hi)
    _, R, lo, hi = best
    if core:
        lo = [max(lo[i], core[0][i]) for i in range(3)]
        hi = [min(hi[i], core[1][i]) for i in range(3)]
    return R, lo, hi


def self_obbs(c, mesh_dir=None):
    mesh_dir = mesh_dir or RBX
    out = {}
    for p in {x for pr in SELF_PAIRS for x in pr}:
        Pts, _ = read_mesh_geo(os.path.join(mesh_dir, oname(c, p) + ".mesh"))
        out[p] = _obb_rest(Pts, pitch=p.startswith(("Arm", "Fore")), core=SELF_CORE.get(p))
    return out


def _obb_world(ob, M):
    R, lo, hi = ob
    cl = [(lo[i] + hi[i]) / 2 for i in range(3)]
    cm = [sum(R[i][k] * cl[k] for k in range(3)) for i in range(3)]
    axes = [[sum(M[i][k] * R[k][j] for k in range(3)) for i in range(3)] for j in range(3)]
    return mapply(M, cm), axes, [(hi[i] - lo[i]) / 2 for i in range(3)]


def obb_sep(A, B):
    ca, aa, ha = A
    cb, ab, hb = B
    d = vsub(cb, ca)
    axes = list(aa) + list(ab)
    for x in aa:
        for y in ab:
            cr = vcross(x, y)
            n = vlen(cr)
            if n > 1e-6:
                axes.append(vmul(cr, 1.0 / n))
    best = -1e9
    for L in axes:
        ra = sum(ha[i] * abs(vdot(aa[i], L)) for i in range(3))
        rb = sum(hb[i] * abs(vdot(ab[i], L)) for i in range(3))
        best = max(best, abs(vdot(d, L)) - ra - rb)
    return best


def self_seps(obbs, vis):
    W = {p: _obb_world(obbs[p], vis[p]) for p in obbs}
    return {"%s-%s" % pr: obb_sep(W[pr[0]], W[pr[1]]) for pr in SELF_PAIRS}


def self_check(c, cm, obbs=None):
    """every 0.05 s of every clip: overlap beyond rest per pair; the fidget's air to the head"""
    obbs = obbs or self_obbs(c)
    _, vis0 = pose(c, cm["pieces"], {p: [key(0)] for p in ORDER[c]}, 0.0)
    base = {k: max(0.0, -v) for k, v in self_seps(obbs, vis0).items()}
    out = {}
    for name, clip in cm["clips"].items():
        n = int(round(clip["duration"] * FPS))
        worst, gap = {}, None
        g = SELF_GAP.get(c, {}).get(name)
        for f in range(0, n + 1, 5):
            t = f / FPS
            _, vis = pose(c, cm["pieces"], clip["tracks"], t)
            for k, sep in self_seps(obbs, vis).items():
                ex = max(0.0, -sep) - base[k]
                if ex > worst.get(k, (0.0, 0))[0]:
                    worst[k] = (ex, t)
                if g and g[0] <= t <= g[1] and k in g[2] and (gap is None or sep < gap[0]):
                    gap = (sep, t, k)
        out[name] = {"worst": worst, "gap": gap, "need_gap": g[3] if g else None}
    return out, base


def print_self(c, res, base):
    print("  %s against herself (oriented boxes per part, every 0.05 s; overlap beyond rest, studs; tolerance %.2f, "
          "upper arm-shirt %.2f, named: %s):" % (c, SELF_TOL, SHOULDER_TOL, ", ".join("%s %s %.2f" % (k[0], k[1], v) for k, v in SELF_ALLOW.items())))
    print("    at rest (subtracted): " + ", ".join("%s %.3f" % kv for kv in base.items() if kv[1] > 0))
    for name, r in res.items():
        w = sorted(r["worst"].items(), key=lambda kv: -kv[1][0])
        top = ", ".join("%s %.3f (%.2f s)" % (k, v[0], v[1]) for k, v in w[:4] if v[0] > 0.0005) or "none"
        print("    %-7s worst %.3f | %s" % (name, w[0][1][0] if w else 0.0, top))
        if r["gap"]:
            print("             air between hand / egg and head while the egg is up: %.3f (%s at %.2f s; need >= %.2f)"
                  % (r["gap"][0], r["gap"][2], r["gap"][1], r["need_gap"]))


def assert_self(c, res):
    for name, r in res.items():
        for k, (ex, t) in r["worst"].items():
            lim = SELF_ALLOW.get((name, k), SHOULDER_TOL if k in ("ArmR-Torso", "ArmL-Torso") else SELF_TOL)
            assert ex <= lim, (c, name, k, "the figure goes through itself", round(ex, 3), t)
        if r["need_gap"] is not None:
            assert r["gap"][0] >= r["need_gap"], (c, name, "hand / egg too close to the head", r["gap"])


# ------------------------------------------------------------------ fix round 2: the game's 0.15 s blends
def vals_at(c, tracks, t):
    return {p: list(sample(tracks[p], t)[0]) + list(sample(tracks[p], t)[1]) for p in ORDER[c]}


def pose_vals(c, pieces, vals):
    world = {}
    for p in ORDER[c]:
        v = vals[p]
        piv = pieces[p]["pivot"]
        par = pieces[p]["parent"]
        world[p] = mmul(world[par] if par else mid(), local_of(piv, v[:3], v[3:6]))
    return world


def carry_windows(c, clip):
    """the windows in which a prop is away from its rest (carried by a hand or standing on the pan)"""
    _, _, _, holds = authored()[c][clip]
    return [{"piece": h["piece"], "by": h["by"], "t0": h["t0"], "t1": h["t1"]} for h in holds]


def in_windows(t, wins):
    return any(w["t0"] <= t <= w["t1"] for w in wins)


def blend_check(c, cm, obbs=None, src_step=0.05):
    """from ANY time of idle and action (outside the carry windows, which the game waits out or snaps), into the
    start of each one-shot (and the action slot start from idle), and from a one-shot's end (rest) back into idle at
    any time: the game's blend (smoothstep over 0.15 s, linear per channel) sampled every 0.01 s, against the stall
    rules and the figure against herself"""
    st = STALLS[STALL_OF[c]]
    obbs = obbs or self_obbs(c)
    pcs = cm["pieces"]
    _, vis0 = pose(c, pcs, {p: [key(0)] for p in ORDER[c]}, 0.0)
    base = {k: max(0.0, -v) for k, v in self_seps(obbs, vis0).items()}
    moving = ["Torso", "Head", "ArmR", "ArmL", "ForeR", "ForeL"]     # the Egg snaps in a blend; Pan / Needle stay put
    geo = {p: sorted({tuple(round(x, 5) for x in v) for v in read_mesh_geo(os.path.join(RBX, oname(c, p) + ".mesh"))[0]})
           for p in moving}
    rest = {p: [0.0] * 6 for p in ORDER[c]}
    cases = []
    for src in ("idle", "action"):       # fix round 2 (lead, after SK1's game numbers): EVERY source time, also
        clip = cm["clips"][src]          # inside the carry windows (the game may cut there after its wait); a piece
        wins = carry_windows(c, src)     # in a carry window SNAPS (left out of the blend), as SK1's code does
        step = src_step if src == "idle" else ACTION_SRC_STEP
        for i in range(int(round(clip["duration"] / step)) + 1):
            ts = round(i * step, 4)
            for dst in ONE_SHOTS + (("action",) if src == "idle" else ()):
                cases.append((src, ts, dst, -1.0 if in_windows(ts, wins) else 0.0))
    skip = carry_windows(c, "idle") + BUSY.get(c, {}).get("idle", [])
    res_skipped = 0
    for i in range(int(round(cm["clips"]["idle"]["duration"] / src_step))):
        t0 = round(i * src_step, 4)
        if in_windows(t0, skip):
            res_skipped += 1
            continue
        cases.append((None, 0.0, "idle", t0))     # a one-shot ended at rest -> idle at t0
    res = {"cases": len(cases), "skipped": res_skipped,
           "stall": {k: (0.0, None) for k in ("counter", "slab", "wall", "R1", "R2", "R3", "slabBack")},
           "self": {}}
    for src, ts, dst, t0 in cases:
        snap = t0 < 0
        t0 = max(t0, 0.0)
        frm = vals_at(c, cm["clips"][src]["tracks"], ts) if src else rest
        if snap:
            frm["Egg"] = [0.0] * 6
        for j in range(int(round(BLEND_TIME * 100)) + 1):
            s = j / 100.0
            u = min(1.0, s / BLEND_TIME)
            u = u * u * (3 - 2 * u)
            to = vals_at(c, cm["clips"][dst]["tracks"], t0 + s)
            vals = {p: [frm[p][k] + (to[p][k] - frm[p][k]) * u for k in range(6)] for p in ORDER[c]}
            W = pose_vals(c, pcs, vals)
            tag = "%s %.2f -> %s%s s %.2f" % (src or "rest", ts, dst, (" %.2f" % t0) if not src else "", s)
            for p in moving:
                for v in geo[p]:
                    q = mapply(W[p], v)
                    fwd, y = -q[2], q[1]
                    for bn in ("counter", "slab", "wall"):
                        dp = _depth_in(q, *st["boxes"][bn])
                        if dp > res["stall"][bn][0]:
                            res["stall"][bn] = (dp, tag + " " + p)
                    if st["r1_y"][0] <= y < st["r1_y"][1] and fwd - st["r1_f"] > res["stall"]["R1"][0]:
                        res["stall"]["R1"] = (fwd - st["r1_f"], tag + " " + p)
                    if fwd > st["r2_f"] and st["r2_y"] - y > res["stall"]["R2"][0]:
                        res["stall"]["R2"] = (st["r2_y"] - y, tag + " " + p)
                    if st["r3_f"] - fwd > res["stall"]["R3"][0]:
                        res["stall"]["R3"] = (st["r3_f"] - fwd, tag + " " + p)
                    slo, shi = st["boxes"]["slab"]     # SK1 / BI1's slab number: how far past the slab's back face
                    if slo[1] < y < shi[1] and fwd - st["r2_f"] > res["stall"]["slabBack"][0]:
                        res["stall"]["slabBack"] = (fwd - st["r2_f"], tag + " " + p)
            for k, sep in self_seps(obbs, W).items():
                ex = max(0.0, -sep) - base[k]
                if ex > res["self"].get(k, (0.0, None))[0]:
                    res["self"][k] = (ex, tag + (" (egg snapped)" if snap else ""))
    return res


def print_blends(c, res):
    print("  %s, the game's 0.15 s blends (%d blend cases, each every 0.01 s: idle every 0.05 s and action every %.2f s "
          "into each one-shot (and idle into the action), the egg snapping inside its carry windows; rest into idle at "
          "every 0.05 s except %d times inside carry / busy windows, where the game holds rest):"
          % (c, res["cases"], ACTION_SRC_STEP, res["skipped"]))
    print("    stall worst: " + ", ".join("%s %.3f%s" % (k, v[0], (" (%s)" % v[1]) if v[0] > 0 else "")
                                         for k, v in res["stall"].items()))
    w = sorted(res["self"].items(), key=lambda kv: -kv[1][0])
    print("    against herself, worst beyond rest: " +
          (", ".join("%s %.3f (%s)" % (k, v[0], v[1]) for k, v in w[:4] if v[0] > 0.0005) or "none"))


def assert_blends(c, res):
    for k, v in res["stall"].items():
        assert v[0] == 0.0, (c, "blend", k, v)
    for k, v in res["self"].items():
        lim = SHOULDER_TOL if k in ("ArmR-Torso", "ArmL-Torso") else SELF_TOL
        assert v[0] <= lim, (c, "blend: the figure goes through itself", k, v)


# ------------------------------------------------------------------ Luau writers (plain Python, also used by --check)
def num(v):
    v = round(float(v), 4)
    if v == 0:
        return "0"
    if v == int(v):
        return str(int(v))
    return ("%.4f" % v).rstrip("0").rstrip(".")


def cvec(a):
    return "{" + ",".join(num(x) for x in a) + "}"


def cap(s):
    return s[0].upper() + s[1:]


def mod_index():
    return "VendorsV3MotionData"


def mod_char(c):
    return "VendorsV3Motion" + cap(c)


def mod_clip(c, cn):
    return "VendorsV3Motion" + cap(c) + cap(cn)


LUAU_HEADER = [
    "--!strict",
    "-- GENERATED by art/blender/hac_vendors_v3.py from art/export/vendors_v3/vendors_v3_motion.json (authored as",
    "-- Blender actions in art/blender/hac_vendors_v3.blend). Do not edit by hand: change the generator and re-run.",
    "-- M15 Part B (VN1): the v3 vendor figures (ReplicatedStorage.HAC.Assets.Characters.<id>), each",
    "-- { order, pieces, clips } as ShopkeepersV2MotionData; clips idle (loop), greet, thanks, shrug, action.",
    "-- Roblox axes, studs, model space of the character (origin = ground between the feet, front -Z).",
    "-- key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles about the pivot),",
    "--         scale (always 1 in this set), ease (of the segment that starts at this key) }; values clamp outside.",
    "-- Pose (each frame, `order` order): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz))",
    "--   * CFrame.new(-pivot); world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece].",
    "-- Split (a ModuleScript holds at most 200,000 characters): VendorsV3MotionData (index) requires",
    "-- VendorsV3Motion<Id> per character, which requires VendorsV3Motion<Id><Clip> per clip; all SIBLINGS.",
]


def luau_index(m):
    L = list(LUAU_HEADER) + ["", "return {", f"\tversion = {m['version']},", f"\tfps = {m['fps']},"]
    for c in CHARS:
        L.append(f"\t{c} = require(script.Parent.{mod_char(c)}),")
    L.append("}")
    return "\n".join(L) + "\n"


def luau_char(m, c):
    cm = m["characters"][c]
    L = list(LUAU_HEADER) + [f"-- This module: `{c}` (order, pieces; each clip is its own module).", "", "return {"]
    w = L.append
    w("order={" + ",".join(f'"{p}"' for p in cm["order"]) + "},")
    w("pieces={")
    for p in cm["order"]:
        pc = cm["pieces"][p]
        par = f'"{pc["parent"]}"' if pc["parent"] else "nil"
        w(f"{p}={{pivot={cvec(pc['pivot'])},parent={par}}},")
    w("},")
    w("clips={")
    for cn in CLIP_NAMES:
        w(f"{cn}=require(script.Parent.{mod_clip(c, cn)}),")
    w("},")
    w("}")
    return "\n".join(L) + "\n"


def luau_clip(m, c, cn):
    cm = m["characters"][c]
    clip = cm["clips"][cn]
    L = list(LUAU_HEADER) + [f"-- This module: `{c}` clip `{cn}`.", "", "return {"]
    w = L.append
    cw = ",".join('{piece="%s",by="%s",t0=%s,t1=%s}' % (h["piece"], h["by"], num(h["t0"]), num(h["t1"]))
                  for h in clip.get("holds", []))
    w(f"duration={num(clip['duration'])},loop={'true' if clip['loop'] else 'false'},carry={{{cw}}},tracks={{")
    for p in cm["order"]:
        w(f"{p}={{")
        for k in clip["tracks"][p]:
            w(f"{{t={num(k['t'])},pos={cvec(k['pos'])},rotDeg={cvec(k['rotDeg'])},scale={cvec(k['scale'])},"
              f"ease=\"{k['ease']}\"}},")
        w("},")
    w("},")
    w("}")
    return "\n".join(L) + "\n"


def luau_files(m):
    """{file name: text}"""
    out = {mod_index() + ".luau": luau_index(m)}
    for c in CHARS:
        out[mod_char(c) + ".luau"] = luau_char(m, c)
        for cn in CLIP_NAMES:
            out[mod_clip(c, cn) + ".luau"] = luau_clip(m, c, cn)
    return out


def read_luau_keys(text):
    import re
    num_ = r"(-?[0-9.]+)"
    v3 = r"\{" + num_ + "," + num_ + "," + num_ + r"\}"
    pat = re.compile(r"\{t=" + num_ + ",pos=" + v3 + ",rotDeg=" + v3 + ",scale=" + v3 + r',ease="(\w+)"\}')
    out = []
    for g in pat.findall(text):
        f = [float(x) for x in g[:10]]
        out.append((f[0], f[1:4], f[4:7], f[7:10], g[10]))
    return out


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def write_motion_luau(m):
    for old in os.listdir(LUAU_DIR) if os.path.isdir(LUAU_DIR) else []:
        if old.startswith("VendorsV3Motion"):
            os.remove(os.path.join(LUAU_DIR, old))
    for fn, text in luau_files(m).items():
        write_text(os.path.join(LUAU_DIR, fn), text)


def check_motion_luau(m):
    sizes, worst = {}, 0.0
    files = luau_files(m)
    on_disk = sorted(f for f in os.listdir(LUAU_DIR) if f.startswith("VendorsV3Motion"))
    assert on_disk == sorted(files), ("Luau files differ", on_disk)
    for fn, text in files.items():
        got = open(os.path.join(LUAU_DIR, fn), encoding="utf-8").read()
        assert got == text, (fn, "out of sync")
        assert len(got) < LUAU_MAX_CHARS, (fn, "too long", len(got))
        sizes[fn] = len(got)
    for c in CHARS:
        for cn in CLIP_NAMES:
            got = read_luau_keys(files[mod_clip(c, cn) + ".luau"])
            want = [k for p in ORDER[c] for k in m["characters"][c]["clips"][cn]["tracks"][p]]
            assert len(got) == len(want), (c, cn, "key count", len(got), len(want))
            for g, k in zip(got, want):
                assert g[4] == k["ease"], (c, cn, k)
                vals = [g[0]] + g[1] + g[2] + g[3]
                ref = [k["t"]] + k["pos"] + k["rotDeg"] + k["scale"]
                worst = max(worst, max(abs(a - b) for a, b in zip(vals, ref)))
    assert worst == 0.0, ("Luau numbers differ from the motion JSON", worst)
    return sizes


def manifest_luau(man):
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    return ("-- GENERATED by art/blender/hac_vendors_v3.py from art/export/vendors_v3/manifest.json. Do not edit by "
            "hand.\n-- M15 Part B (VN1): the hac-characters/1 manifest of the v3 vendors (for "
            "studio/ImportCharacters.luau).\nreturn [==[" + compact + "]==]\n")


MANIFEST_LUAU = os.path.join(LUAU_DIR, "VendorsV3Manifest.luau")


# ------------------------------------------------------------------ converter + checks (plain Python OK)
def convert(build):
    base = K._load_rbx_tool()
    objects, _, V, T, N = base.read_obj(OBJ)
    by_name = {n: f for n, f in objects if f}
    want = {oname(c, p): (c, p) for c in CHARS for p in ORDER[c]}
    assert set(by_name) == set(want), set(by_name) ^ set(want)
    os.makedirs(RBX, exist_ok=True)
    previous = {}
    for old in os.listdir(RBX):
        if old.endswith(".mesh"):
            previous[old] = open(os.path.join(RBX, old), "rb").read()
            os.remove(os.path.join(RBX, old))
    pal = {n: (i, h, e) for i, (n, h, e) in enumerate(K.PALETTE)}
    man = {
        "format": FORMAT, "set": SET, "generator": "%s + art/blender/hac_suburban_kit.py (read-only) (Blender %s)" % (
            GEN, build["blender"]),
        "axes": "Roblox axes, studs: +Y up, front faces -Z (Blender +Y); origin of each character model = ground "
                "between the feet; vertices are in MODEL space (not recentred): every Part rests at the model origin, "
                "PivotOffset = pivot",
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
        "budget": CAPS, "motion": "vendors_v3_motion.json", "maxPieces": MAX_PIECES,
        "scale_rule": "no piece of this set is scaled",
        "transparency_rule": "\"transparency\" > 0: suggested Part.Transparency (none in this set)",
        "palette": [{"name": n, "hex": "#" + h, "column": i, "emissive": e} for i, (n, h, e) in enumerate(K.PALETTE)],
        "characters": {},
    }
    total = 0
    for c in CHARS:
        cm = {"label": LABELS[c], "order": ORDER[c], "pieces": {}, "gameHeight": GAME_HEIGHT,
              "stall": STALL_OF.get(c)}
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        for p in ORDER[c]:
            on = oname(c, p)
            faces = by_name[on]
            cols = sorted({m for _, m in faces})
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None and int(T[ti][0] * K.COLS) == pal[mat][0], (on, mat)
            verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
            path = os.path.join(RBX, on + ".mesh")
            base.write_mesh(path, verts, tris, color=False)
            # fix round 2: a mesh whose triangles are unchanged keeps its previous bytes (the exporter may order the
            # vertices differently from run to run; Studio caches meshes by name, so the file must stay identical)
            if on + ".mesh" in previous and mesh_signature(open(path, "rb").read()) == mesh_signature(previous[on + ".mesh"]):
                with open(path, "wb") as fh:
                    fh.write(previous[on + ".mesh"])
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == len(tris) == sum(len(x) - 2 for x, _ in faces), on
            assert K.signed_volume(path) > 0, (on, "inward winding")
            uvs, rf = K.read_mesh_uvs(path)
            assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {pal[x][0] for x in cols}, on
            lo, hi = info["bbox_min"], info["bbox_max"]
            LO = [min(a, b) for a, b in zip(LO, lo)]
            HI = [max(a, b) for a, b in zip(HI, hi)]
            tot += info["faces"]
            hx = pal[cols[0]][1]
            cm["pieces"][p] = {
                "mesh": on + ".mesh", "parent": PIECES[c][p][1], "group": "Anim",
                "pivot": pivot_rbx(c, p), "tris": info["faces"], "verts": info["verts"], "bbox": [lo, hi],
                "emissive": False, "starStage": 0, "colours": cols,
                "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)],
                "scaled": PIECES[c][p][2], "transparency": PIECES[c][p][3],
            }
        # fix round 1 (lead): `height` = the HEAD top 6.70 = what the game scales to `gameHeight` (f = 1);
        # `top` = the real top of the model (the bun), for anything placed above her (icon, prompt chip)
        cm["height"] = HEAD_TOP
        cm["headTop"] = HEAD_TOP
        cm["top"] = round(HI[1], 3)
        cm["tris"] = tot
        # fix round 2 (lead, M3): per clip, the windows in which a prop is away from its rest (data for the game's
        # "wait for the window, at most 1.2 s, else snap" rule); an extra field, the readers ignore it
        cm["clips"] = {n: {"carry": carry_windows(c, n), "busy": BUSY.get(c, {}).get(n, [])} for n in CLIP_NAMES}
        cm["bbox"] = [[round(x, 3) for x in LO], [round(x, 3) for x in HI]]
        cm["size"] = [round(h - l, 3) for l, h in zip(LO, HI)]
        man["characters"][c] = cm
        total += tot
    man["tris"] = total
    check_manifest_dict(man)
    write_text(MANIFEST, json.dumps(man, indent=1) + "\n")
    write_text(MANIFEST_LUAU, manifest_luau(man))
    return man


def mesh_signature(data):
    """the triangles of a .mesh (positions, normals, UVs, winding), independent of vertex order"""
    import struct
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    V_ = [tuple(round(x, 5) for x in struct.unpack_from("<8f", data, 25 + vsize * i)) for i in range(nv)]
    off = 25 + vsize * nv
    tris = []
    for i in range(nf):
        a, b, c = (V_[k] for k in struct.unpack_from("<3I", data, off + 12 * i))
        m = min((a, b, c), (b, c, a), (c, a, b))
        tris.append(m)
    return sorted(tris)


def check_manifest_dict(man):
    assert man["format"] == FORMAT and list(man["characters"]) == CHARS
    assert [p["name"] for p in man["palette"]] == [n for n, _, _ in K.PALETTE]
    for c, cm in man["characters"].items():
        lo, hi = cm["bbox"]
        assert cm["tris"] <= CAPS[c], (c, "tris", cm["tris"])
        assert len(cm["pieces"]) <= MAX_PIECES and list(cm["pieces"]) == ORDER[c], c
        assert lo[1] >= -0.02 and abs(cm["pieces"]["Body"]["bbox"][0][1]) < 0.03, (c, "ground contact", lo)
        assert cm["height"] == HEAD_TOP == cm["gameHeight"] == GAME_HEIGHT, (c, "height", cm["height"])
        assert TOP_RANGE[0] <= cm["top"] <= TOP_RANGE[1] and abs(cm["top"] - hi[1]) < 1e-3, (c, "top", cm["top"])
        for p, pc in cm["pieces"].items():
            assert pc["pivot"] == pivot_rbx(c, p) and pc["parent"] == PIECES[c][p][1], (c, p)
            assert pc["scaled"] == PIECES[c][p][2], (c, p)
        assert all(n.startswith("vn3_") for n in (pc["mesh"] for pc in cm["pieces"].values()))


def check():
    base = K._load_rbx_tool()
    man = json.load(open(MANIFEST, encoding="utf-8"))
    total = 0
    print("[vendors_v3] --check (plain Python)")
    for c in CHARS:
        cm = man["characters"][c]
        tot = 0
        for p in ORDER[c]:
            o = cm["pieces"][p]
            path = os.path.join(RBX, o["mesh"])
            info = base.check_mesh(path)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36 and K.signed_volume(path) > 0, (c, p)
            uvs, rf = K.read_mesh_uvs(path)
            assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {K.PIDX[x] for x in o["colours"]}, (c, p)
            if p == "Head":    # the head (hair cap) really ends at HEAD_TOP; only the bun rises above it
                Pts, _ = read_mesh_geo(path)
                assert any(abs(q[1] - HEAD_TOP) < 1e-3 and abs(q[0]) > 0.5 for q in Pts), (c, "head top")
            tot += o["tris"]
            print("  %-8s %-7s %4d tris  pivot %-26s parent %-7s size %s" % (
                c, p, o["tris"], o["pivot"], o["parent"],
                [round(o["bbox"][1][i] - o["bbox"][0][i], 2) for i in range(3)]))
        assert tot == cm["tris"]
        total += tot
        print("  %-8s total %d / %d tris, %d pieces (max %d), height (head top) %.3f, gameHeight %.2f: scale factor "
              "%.4f; top (bun) %.3f; size %s" % (c, tot, CAPS[c], len(ORDER[c]), MAX_PIECES, cm["height"],
                                                  cm["gameHeight"], cm["gameHeight"] / cm["height"], cm["top"], cm["size"]))
    assert total == man["tris"]
    check_manifest_dict(man)
    assert open(MANIFEST_LUAU, encoding="utf-8").read() == manifest_luau(man), "VendorsV3Manifest.luau out of sync"
    m = json.load(open(MOTION_JSON, encoding="utf-8"))
    check_motion(m)
    sizes = check_motion_luau(m)
    print("  Luau (%d files): largest %s %d chars, all < %d; every key as written == the motion JSON" % (
        len(sizes), max(sizes, key=sizes.get), max(sizes.values()), LUAU_MAX_CHARS))
    for fn in sorted(sizes):
        print("    %-36s %7d chars" % (fn, sizes[fn]))
    for c in CHARS:
        for n in CLIP_NAMES:
            cl = m["characters"][c]["clips"][n]
            print("  %-8s %-6s %.2f s %s, %d keys, holds: %s" % (
                c, n, cl["duration"], "loop closes" if cl["loop"] else "starts + ends at rest",
                sum(len(k) for k in cl["tracks"].values()),
                ", ".join("%s %s %s %.2f-%.2f" % (h["piece"], h["kind"], h["by"], h["t0"], h["t1"])
                          for h in cl["holds"]) or "-"))
    dump = json.load(gzip.open(POSES, "rt", encoding="utf-8"))
    assert dump["fps"] == FPS
    worst, frames = 0.0, 0
    for c in CHARS:
        cm = m["characters"][c]
        for n in CLIP_NAMES:
            clip = cm["clips"][n]
            fr = dump["characters"][c][n]
            assert len(fr) == int(round(clip["duration"] * FPS)) + 1, (c, n, "pose dump frame count")
            for f, mats in enumerate(fr):
                _, vis = pose(c, cm["pieces"], clip["tracks"], f / FPS)
                for p in ORDER[c]:
                    g = [vis[p][i][j] for i in range(3) for j in range(4)]
                    worst = max(worst, max(abs(a - b) for a, b in zip(g, mats[p])))
                frames += 1
    assert worst < 2e-3, ("game pose formula differs from Blender", worst)
    print("  pose formula == Blender matrices on %d frames x pieces (worst %.6f)" % (frames, worst))
    hw = max(check_holds(m["characters"][c], c) for c in CHARS)
    print("  held props stay on the hand / pan (worst drift %.6f studs)" % hw)
    for c in CHARS:
        if STALL_OF.get(c):
            res = clearance(c, m["characters"][c])
            print_clearance(c, res)
            assert_clearance(c, res)
            obbs = self_obbs(c)
            sres, base = self_check(c, m["characters"][c], obbs)
            print_self(c, sres, base)
            assert_self(c, sres)
            bres = blend_check(c, m["characters"][c], obbs)
            print_blends(c, bres)
            assert_blends(c, bres)
            for n in CLIP_NAMES:
                cw = man["characters"][c]["clips"][n]["carry"]
                assert cw == carry_windows(c, n), (c, n, "manifest carry windows")
                assert n != "idle" or all(w["t1"] - w["t0"] <= CARRY_MAX + 1e-9 for w in cw), (c, "idle carry too long")
            print("  carry windows (manifest `clips.<clip>.carry`, also `carry` in each clip module): " + "; ".join(
                "%s %s" % (n, ", ".join("%s by %s %.2f-%.2f" % (w["piece"], w["by"], w["t0"], w["t1"])
                                         for w in man["characters"][c]["clips"][n]["carry"]) or "-")
                for n in CLIP_NAMES))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    print("[vendors_v3] check OK: " + ", ".join("%s %d / %d tris (%d pieces)" % (
        c, man["characters"][c]["tris"], CAPS[c], len(ORDER[c])) for c in CHARS))


try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz = K.rot_xyz
    C_BL2RBX = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # rbx = (x, z, -y)

    # -------------------------------------------------------------- kit helpers (geometry)
    def gbox(b, M, lo, hi, cells, colour):
        """closed box lo..hi (local coords, transformed by 4x4 M), each face cut into a grid of cells
        (nx, ny, nz); colour(axis_pair, i, j) -> palette name per cell. Shared lattice points are welded."""
        nx, ny, nz = cells
        cache = {}
        bm = b.bm

        def V(ix, iy, iz):
            k = (ix, iy, iz)
            if k not in cache:
                p = Vector((lo[0] + (hi[0] - lo[0]) * ix / nx, lo[1] + (hi[1] - lo[1]) * iy / ny,
                            lo[2] + (hi[2] - lo[2]) * iz / nz))
                cache[k] = bm.verts.new(M @ p)
            return cache[k]
        faces = []
        for iy in (0, ny):            # front / back faces (x, z grid)
            for i in range(nx):
                for k in range(nz):
                    vs = [V(i, iy, k), V(i + 1, iy, k), V(i + 1, iy, k + 1), V(i, iy, k + 1)]
                    faces.append((vs if iy else vs[::-1], colour("xz", i, k)))
        for ix in (0, nx):            # sides (y, z grid)
            for j in range(ny):
                for k in range(nz):
                    vs = [V(ix, j, k), V(ix, j + 1, k), V(ix, j + 1, k + 1), V(ix, j, k + 1)]
                    faces.append((vs[::-1] if ix else vs, colour("yz", j, k)))
        for iz in (0, nz):            # bottom / top (x, y grid)
            for i in range(nx):
                for j in range(ny):
                    vs = [V(i, j, iz), V(i + 1, j, iz), V(i + 1, j + 1, iz), V(i, j + 1, iz)]
                    faces.append((vs if iz else vs[::-1], colour("xy", i, j)))
        for vs, col in faces:
            b._face(vs, col)

    def gingham(axes, i, j):
        return ("gh_pale", "gh_mid", "gh_deep")[(i % 2) + (j % 2)]

    def loft(b, rings, mat, side_mats=None):
        """closed solid through rings [(z, w, d, c, cx, cy)] (octagons, bottom to top)"""
        bm = b.bm
        vs = []
        for z, w, d, c, cx, cy in rings:
            vs.append([bm.verts.new((x, y, z)) for x, y in K.oct_pts(cx, cy, w, d, c)])
        n = len(vs[0])
        b._face(list(reversed(vs[0])), mat)
        b._face(vs[-1], mat)
        for r in range(len(vs) - 1):
            for i in range(n):
                j = (i + 1) % n
                b._face((vs[r][i], vs[r][j], vs[r + 1][j], vs[r + 1][i]), side_mats[r] if side_mats else mat)

    def tbox(b, M, c, size, mat):
        """a box in a local frame M (4x4)"""
        v = bmesh.ops.create_cube(b.bm, size=1.0, matrix=M @ K.trs(c, None, size))["verts"]
        return b._paint(v, mat)

    def seg(b, p0, p1, r, mat, sides=6):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        b.cyl(p0, r, d.length, mat, sides=sides, R=Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix())

    def arm_frames(c, side):
        a = arm_rest(c, side)
        Mu = Matrix.Translation(Vector(a["S"])) @ Matrix.Rotation(math.radians(a["alpha"]), 4, "X")
        Mv = Matrix.Translation(Vector(a["E"])) @ Matrix.Rotation(math.radians(-a["beta"]), 4, "X")
        return a, Mu, Mv

    def kit_upper_arm(b, c, side, colour=gingham, cuff="gh_mid"):
        """upper arm: a 1.0-square block hanging along local -z from the shoulder (pivot), gingham; a rolled cuff"""
        a, Mu, _ = arm_frames(c, side)
        h = ARM_W / 2
        gbox(b, Mu, (-h, -h, -L1 - 0.05), (h, h, ARM_TOP), (3, 3, 4), colour)
        tbox(b, Mu, (0, 0, -L1 + 0.1), (ARM_W + 0.08, ARM_W + 0.08, 0.24), cuff)

    def kit_forearm(b, c, side, skin="skin"):
        """forearm + hand along local +y from the elbow (pivot); a round elbow (cylinder on the bend axis)"""
        a, _, Mv = arm_frames(c, side)
        h = FORE_W / 2
        tbox(b, Mv, (0, (FORE_LEN - 0.05) / 2 + 0.05, 0), (FORE_W, FORE_LEN - 0.05, FORE_W), skin)
        b.cyl(Mv @ Vector((-h, 0, 0)), h, FORE_W, skin, sides=8,
              R=(Mv.to_3x3() @ Matrix.Rotation(math.radians(90), 3, "Y")))

    def kit_head_block(b, skin="skin"):
        loft(b, [(NECK, 1.40, 1.26, 0.30, 0, 0), (NECK + 0.10, 1.50, 1.36, 0.32, 0, 0),
                 (HEAD_TOP - 0.18, 1.50, 1.36, 0.32, 0, 0), (HEAD_TOP - 0.08, 1.34, 1.20, 0.30, 0, 0)], skin)

    def kit_face(b, eye="eye", hi="white", mouth="mouth", cheek="cheek", dz=0.08):
        """two eyes with a highlight each, a small smile, cheeks: our own face, geometry in palette colours"""
        yf = 0.68
        for s in (-1, 1):
            b.box((s * 0.25, yf + 0.02, 5.77 + dz), (0.15, 0.06, 0.25), eye)
            b.box((s * 0.25 - 0.03, yf + 0.05, 5.83 + dz), (0.055, 0.02, 0.07), hi)
            b.box((s * 0.43, yf + 0.015, 5.56 + dz), (0.18, 0.04, 0.09), cheek)
        prof = []
        for k in range(7):                                     # a crescent: lower arc, then upper arc back
            a = math.radians(-60 + 120 * k / 6)
            prof.append((0.2 * math.sin(a), 5.52 + dz - 0.11 * math.cos(a) + 0.11))
        for k in range(7):
            a = math.radians(60 - 120 * k / 6)
            prof.append((0.17 * math.sin(a), 5.55 + dz - 0.07 * math.cos(a) + 0.07))
        b.prism_y(prof, yf - 0.01, yf + 0.04, mouth)

    def kit_body(b, trousers, shoes):
        """pelvis + both legs (classic blocky), shoes"""
        for s in (-1, 1):
            b.bounds(min(s * 0.03, s * 1.13), max(s * 0.03, s * 1.13), -0.55, 0.55, 0.30, 2.55, trousers)
            b.bounds(min(s * 0.02, s * 1.15), max(s * 0.02, s * 1.15), -0.58, 0.70, 0.0, 0.34, shoes)
        b.bounds(-1.15, 1.15, -0.60, 0.60, 2.45, 3.05, trousers)

    # -------------------------------------------------------------- standard: the Standard Eggs seller
    def std_body(b):
        kit_body(b, "navy", "shoe")
        b.bounds(-0.85, 0.85, 0.60, 0.665, 1.62, 3.05, "cream")           # apron skirt
        b.bounds(-0.86, 0.86, 0.60, 0.675, 1.55, 1.66, "pink_deep")       # hem

    def std_torso(b):
        gbox(b, Matrix.Identity(4), (-TORSO_W / 2, -TORSO_D / 2, WAIST), (TORSO_W / 2, TORSO_D / 2, NECK), (6, 3, 6),
             gingham)
        yF = TORSO_D / 2
        b.bounds(-1.17, 1.17, -yF - 0.02, yF + 0.02, WAIST, WAIST + 0.16, "pink_deep")      # waistband
        b.bounds(-0.62, 0.62, yF, yF + 0.06, WAIST + 0.16, 4.78, "cream")                  # bib
        b.bounds(-0.63, 0.63, yF, yF + 0.07, 4.78, 4.86, "pink_deep")                      # bib top trim
        for s in (-1, 1):                                                                 # straps
            x0, x1 = min(s * 0.40, s * 0.58), max(s * 0.40, s * 0.58)
            b.bounds(x0, x1, yF, yF + 0.05, 4.86, NECK + 0.04, "cream")
            b.bounds(x0, x1, -yF - 0.05, yF + 0.05, NECK, NECK + 0.04, "cream")
            b.bounds(x0, x1, -yF - 0.05, -yF, WAIST + 0.16, NECK + 0.04, "cream")
            b.box((s * 0.24, yF + 0.04, NECK - 0.1), (0.40, 0.05, 0.2), "white", rot_xyz(y=s * 22))   # collar
        prof = []                                                                         # the egg-shaped pocket
        for k in range(12):
            a = 2 * math.pi * k / 12
            prof.append((0.31 * math.sin(a) * (1 - 0.16 * math.cos(a)), 3.84 + 0.40 * math.cos(a)))
        b.prism_y(prof, yF + 0.05, yF + 0.10, "gh_mid")
        b.bounds(-0.22, 0.22, yF + 0.09, yF + 0.115, 4.02, 4.07, "pink_deep")             # pocket opening
        for s in (-1, 1):                                                                 # apron bow at the back
            b.box((s * 0.16, -yF - 0.05, WAIST + 0.09), (0.26, 0.06, 0.18), "pink_deep", rot_xyz(y=s * 18))

    def std_head(b):
        kit_head_block(b, "skin")
        kit_face(b)
        H = HEAD_TOP
        b.prism(K.oct_pts(0.0, -0.355, 1.56, 0.75, 0.3), 5.42, H - 0.38, "hair")  # hair at the back and sides
        #                                                                     (back corners cut: a turned head stays clear)
        for s in (-1, 1):
            b.bounds(min(s * 0.74, s * 0.79), max(s * 0.74, s * 0.79), 0.0, 0.36, 5.78, H - 0.38, "hair")
        b.bounds(-0.60, 0.60, 0.66, 0.715, H - 0.56, H - 0.44, "hair")            # fringe under the band
        loft(b, [(H - 0.44, 1.56, 1.42, 0.34, 0, 0), (H - 0.10, 1.56, 1.42, 0.34, 0, 0), (H, 1.34, 1.20, 0.32, 0, -0.02)],
             "hair")                                                                # hair over the top (top = 6.70)
        loft(b, [(H - 0.46, 1.64, 1.50, 0.36, 0, 0), (H - 0.24, 1.64, 1.50, 0.36, 0, 0)], "coral")   # the headscarf
        # fix round 1: a real round bun on the top-centre, a ball above the hair line (top 7.19)
        b.ico((0.0, -0.02, H + 0.20), 0.29, "hair", sub=2)
        b.cyl((0.0, -0.02, H - 0.02), 0.25, 0.08, "coral", sides=8)                 # a coral tie at the bun's root
        kx, ky, kz = 0.55, 0.52, H - 0.30                                           # the scarf's knot: a bow, x1.5
        b.ico((kx, ky, kz), 0.18, "coral", sub=1)
        for s in (-1, 1):
            b.ico((kx + s * 0.22, ky - 0.04, kz + 0.22), 0.24, "coral", sub=1, scale_=(0.55, 0.7, 1.35),
                  R=rot_xyz(y=s * 40))
        p0, p1 = Vector((0.865, 0.20, 5.78)), Vector((0.89, -0.32, 6.30))           # the pencil behind her ear
        d = (p1 - p0).normalized()
        seg(b, p0 + d * 0.09, p1 - d * 0.08, 0.055, "pencil", sides=6)
        b.cone(p0 + d * 0.09, 0.055, 0.12, "pencil_wood", sides=6,
               R=Vector((0, 0, 1)).rotation_difference(-d).to_matrix())
        seg(b, p1 - d * 0.085, p1, 0.056, "eraser", sides=6)

    def std_arm(side):
        return lambda b: kit_upper_arm(b, "standard", side)

    def std_fore(side):
        return lambda b: kit_forearm(b, "standard", side)

    def egg(b, c, r, mat, sz=1.3, u=6, v=4):
        b.sphere(c, r, mat, u=u, vseg=v, scale_=(1, 1, sz))

    def std_basket(b):
        """the wicker basket, x1.45 (fix round 1): rim radius 0.735, rim top 0.58 above the slab"""
        bx, by = STD["basket"]
        z0 = PROP_Z
        bm = b.bm
        rings = [(z0, 0.55), (z0 + 0.245, 0.625), (z0 + 0.49, 0.70)]
        vs = [[bm.verts.new((bx + r * math.cos(2 * math.pi * (i + 0.5) / 8), by + r * math.sin(2 * math.pi * (i + 0.5) / 8),
                             z)) for i in range(8)] for z, r in rings]
        b._face(list(reversed(vs[0])), "wicker_dark")
        b._face(vs[-1], "wicker_dark")
        for k in range(2):                                     # a woven checker: alternate colours per band
            for i in range(8):
                j = (i + 1) % 8
                b._face((vs[k][i], vs[k][j], vs[k + 1][j], vs[k + 1][i]), ("wicker", "wicker_dark")[(i + k) % 2])
        b.cyl((bx, by, z0 + 0.47), 0.735, STD["basket_rim_top"] - z0 - 0.47, "wicker_dark", sides=8, rot=22.5)   # rim
        for s in (-1, 1):                                       # handles front and back (her hand rests at the side)
            b.box((bx, by + s * 0.75, z0 + 0.50), (0.32, 0.10, 0.18), "wicker_dark")
        for (ex, ey, col) in STD["eggs"]:
            egg(b, (bx + ex, by + ey, STD["egg_small_z"]), STD["egg_small_r"], col)

    def std_egg(b):
        ex, ey, ez = STD["egg"]
        v = bmesh.ops.create_icosphere(b.bm, subdivisions=2, radius=STD["egg_r"],
                                       matrix=K.trs((0, 0, 0), None, (1, 1, STD["egg_sz"])))["verts"]
        b._paint(v, "egg_yellow")
        R = Matrix.Rotation(math.radians(STD["egg_tilt"]), 4, "Y")
        for vv in v:
            vv.co = Vector((ex, ey, ez)) + (R @ vv.co.to_4d()).to_3d()

    def std_scale(b):
        """the brass kitchen scale, x1.45 (fix round 1): base, stem, the dial housing with its dial facing the customer"""
        sx, sy = STD["scale"]
        w, dp, h = STD["scale_size"]
        z0 = PROP_Z
        b.cbox(sx, sy, w, dp, z0, z0 + h, "brass", c=0.12)                                     # base
        b.cyl((STD["pan"][0], STD["pan"][1], z0 + h), 0.07, STD["pan"][2] - z0 - h, "brass_dark", sides=6)   # stem
        (hx0, hx1), (hy0, hy1) = STD["housing"]
        b.cbox((hx0 + hx1) / 2, (hy0 + hy1) / 2, hx1 - hx0, hy1 - hy0, z0 + h, STD["housing_top"], "brass", c=0.09)
        dx, dy, dz = STD["dial"]
        Rf = rot_xyz(x=-90)
        b.cyl((dx, hy1, dz), 0.29, 0.04, "brass_dark", sides=10, R=Rf)                          # dial rim
        b.cyl((dx, hy1 + 0.03, dz), 0.24, 0.03, "white", sides=10, R=Rf)                        # dial face
        for a in (-90, -45, 0, 45, 90):                                                           # tick marks
            r = math.radians(a)
            b.box((dx + 0.19 * math.sin(r), hy1 + 0.065, dz + 0.19 * math.cos(r)), (0.03, 0.01, 0.07), "eye",
                  rot_xyz(y=a))

    def std_pan(b):
        px, py, pz = STD["pan"]
        b.cyl((px, py, pz), 0.30, STD["pan_top"] - pz, "brass", sides=10, r2=0.49)

    def std_needle(b):
        dx, dy, dz = STD["dial"]
        b.box((dx, dy + 0.012, dz + 0.10), (0.05, 0.016, 0.21), "eye")
        b.box((dx, dy + 0.012, dz), (0.08, 0.02, 0.08), "pink_deep")

    def std_body_props(b):
        """the Body piece also carries what never moves: the basket (without the yellow egg) and the scale's base and
        dial housing (lead's ruling 2026-11-22: only as many pieces as the clips need)"""
        std_body(b)
        std_basket(b)
        std_scale(b)

    BUILD = {
        "standard": {"Body": std_body_props, "Torso": std_torso, "Head": std_head, "ArmR": std_arm(1),
                     "ArmL": std_arm(-1), "ForeR": std_fore(1), "ForeL": std_fore(-1), "Egg": std_egg,
                     "Pan": std_pan, "Needle": std_needle},
    }

    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_vendors_v3"
        sc.render.fps = FPS
        obs = {}
        for c in CHARS:
            coll = bpy.data.collections.new("vn3_" + c)
            sc.collection.children.link(coll)
            obs[c] = {}
            for p in ORDER[c]:
                b = K.Builder(oname(c, p), PIECES[c][p][0])
                BUILD[c][p](b)
                ob = b.finish(coll, mats)
                ob["hac_piece"] = p
                ob["hac_char"] = c
                obs[c][p] = ob
        return sc, obs, mats

    def stats(obs):
        bpy.context.view_layer.update()
        out = {}
        for c in CHARS:
            tot = 0
            for p in ORDER[c]:
                ob = obs[c][p]
                t = sum(len(f.vertices) - 2 for f in ob.data.polygons)
                pts = [ob.matrix_world @ vv.co for vv in ob.data.vertices]
                lo = [round(min(q[i] for q in pts), 3) for i in range(3)]
                hi = [round(max(q[i] for q in pts), 3) for i in range(3)]
                tot += t
                print("[vn3] %-8s %-7s %5d tris  bbox %s .. %s" % (c, p, t, lo, hi))
            print("[vn3] %-8s total %d / %d tris" % (c, tot, CAPS[c]))
            out[c] = tot
        return out

    def export(sc, obs):
        os.makedirs(os.path.dirname(OBJ), exist_ok=True)
        os.makedirs(os.path.dirname(FBX), exist_ok=True)
        vl = sc.view_layers[0]
        for ob in sc.objects:
            ob.select_set(False, view_layer=vl)
        for c in CHARS:
            for ob in obs[c].values():
                ob.select_set(True, view_layer=vl)
        vl.objects.active = obs[CHARS[0]]["Body"]
        bpy.ops.wm.obj_export(filepath=OBJ, export_selected_objects=True, export_animation=False, apply_modifiers=True,
                              export_uv=True, export_normals=True, export_colors=False, export_materials=True,
                              export_triangulated_mesh=True, export_object_groups=False, export_material_groups=False,
                              export_vertex_groups=False, export_smooth_groups=False, forward_axis="NEGATIVE_Z",
                              up_axis="Y", global_scale=1.0, path_mode="STRIP")
        bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"MESH"}, axis_forward="-Z",
                                 axis_up="Y", global_scale=1.0, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_NONE", mesh_smooth_type="FACE", bake_anim=False,
                                 path_mode="STRIP", add_leaf_bones=False)
        for c in CHARS:
            for ob in obs[c].values():
                ob.select_set(False, view_layer=vl)
        return {"blender": bpy.app.version_string}

    # -------------------------------------------------------------- clips: author, read back, verify
    EASE_TO_BL = {
        "linear": ("LINEAR", "AUTO"), "constant": ("CONSTANT", "AUTO"),
        "sine_in": ("SINE", "EASE_IN"), "sine_out": ("SINE", "EASE_OUT"), "sine_inout": ("SINE", "EASE_IN_OUT"),
        "quad_in": ("QUAD", "EASE_IN"), "quad_out": ("QUAD", "EASE_OUT"), "quad_inout": ("QUAD", "EASE_IN_OUT"),
        "cubic_out": ("CUBIC", "EASE_OUT"), "back_out": ("BACK", "EASE_OUT"),
    }
    BL_TO_EASE = {v: k for k, v in EASE_TO_BL.items()}

    def channelbag_fcurves(action):
        try:
            from bpy_extras import anim_utils
            if len(action.slots) > 0:
                cb = anim_utils.action_get_channelbag_for_slot(action, action.slots[0])
                if cb is not None:
                    return list(cb.fcurves)
        except Exception:
            pass
        return list(getattr(action, "fcurves", []))

    def rbx_to_bl_rot(r):
        return (math.radians(r[0]), math.radians(-r[2]), math.radians(r[1]))

    def parent_pieces(obs):
        for c in CHARS:
            for p in ORDER[c]:
                par = PIECES[c][p][1]
                if par:
                    obs[c][p].parent = obs[c][par]
                    obs[c][p].matrix_parent_inverse = Matrix.Translation(Vector(PIECES[c][par][0])).inverted()

    def author(obs):
        A = authored()
        for c in CHARS:
            for clip in CLIP_NAMES:
                d, loop, tracks, holds = A[c][clip]
                for p in ORDER[c]:
                    ob = obs[c][p]
                    keys = tracks[p]
                    act = bpy.data.actions.new("%s.%s.%s" % (c, clip, p))
                    act.use_fake_user = True
                    act["hac_duration"] = d
                    act["hac_loop"] = loop
                    if ob.animation_data is None:
                        ob.animation_data_create()
                    ob.animation_data.action = act
                    piv = Vector(PIECES[c][p][0])
                    for k in keys:
                        f = k["t"] * FPS
                        assert abs(f - round(f)) < 1e-6, (c, clip, p, k["t"])
                        pos = k["pos"]
                        ob.location = piv + Vector((pos[0], -pos[2], pos[1]))
                        ob.rotation_euler = rbx_to_bl_rot(k["rotDeg"])
                        s = k["scale"]
                        ob.scale = (s[0], s[2], s[1])
                        for path in ("location", "rotation_euler", "scale"):
                            ob.keyframe_insert(data_path=path, frame=round(f))
                    for fc in channelbag_fcurves(act):
                        assert len(fc.keyframe_points) == len(keys), (act.name, fc.data_path)
                        for kp, k in zip(fc.keyframe_points, keys):
                            kp.interpolation, kp.easing = EASE_TO_BL[k["ease"]]
                            if kp.interpolation == "BACK":
                                kp.back = 1.70158
                        fc.update()
        assign(obs, "idle")

    def assign(obs, clip, only=None):
        for c in CHARS:
            cl = clip if (only is None or only == c) else "idle"
            for p, ob in obs[c].items():
                act = bpy.data.actions["%s.%s.%s" % (c, cl, p)]
                ob.animation_data.action = act
                try:
                    ob.animation_data.action_slot = act.slots[0]
                except Exception:
                    pass

    def read_back():
        A = authored()
        out = {
            "version": 1, "format": MOTION_FORMAT,
            "source": "art/blender/hac_vendors_v3.blend (generator %s)" % GEN, "fps": FPS, "units": "studs",
            "axes": "Roblox: +X right, +Y up, -Z front; model space of Assets.Characters.<id> (origin = ground "
                    "between the feet)",
            "pose": "local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz)) * CFrame.new(-pivot); "
                    "world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece] "
                    "(parts rest at the model origin)",
            "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)), each channel interpolated separately",
            "scale": "always 1 in this set",
            "ease": "easing of the segment that starts at this key (Signature.luau / HatchSequence names)",
            "holds": "per clip: [t0, t1] windows in which `piece` is carried by `by` (rigid, or a level carry at the "
                     "hand centre + off); for information, the keys already contain it",
            "characters": {},
        }
        for c in CHARS:
            cm = {"order": ORDER[c], "pieces": piece_table(c), "clips": {}}
            for clip in CLIP_NAMES:
                tracks, d, loop = {}, None, None
                for p in ORDER[c]:
                    act = bpy.data.actions["%s.%s.%s" % (c, clip, p)]
                    d, loop = float(act["hac_duration"]), bool(act["hac_loop"])
                    fcs = {(fc.data_path, fc.array_index): fc for fc in channelbag_fcurves(act)}
                    loc = [fcs[("location", i)] for i in range(3)]
                    rot = [fcs[("rotation_euler", i)] for i in range(3)]
                    scl = [fcs[("scale", i)] for i in range(3)]
                    piv = pivot_rbx(c, p)
                    keys = []
                    for j in range(len(loc[0].keyframe_points)):
                        frame_ = loc[0].keyframe_points[j].co[0]
                        kp = loc[0].keyframe_points[j]
                        ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
                        for fc in loc + rot + scl:
                            k2 = fc.keyframe_points[j]
                            assert abs(k2.co[0] - frame_) < 1e-4 and BL_TO_EASE[(k2.interpolation, k2.easing)] == ease
                        lb = [fc.keyframe_points[j].co[1] for fc in loc]
                        rb = [fc.keyframe_points[j].co[1] for fc in rot]
                        sb = [fc.keyframe_points[j].co[1] for fc in scl]
                        keys.append(key(frame_ / FPS, [lb[0] - piv[0], lb[2] - piv[1], -lb[1] - piv[2]],
                                        [math.degrees(rb[0]), math.degrees(rb[2]), -math.degrees(rb[1])],
                                        [sb[0], sb[2], sb[1]], ease))
                    a_keys = A[c][clip][2][p]
                    assert len(a_keys) == len(keys), (c, clip, p)
                    for ka, kb in zip(a_keys, keys):
                        for f in ("pos", "rotDeg", "scale"):
                            assert max(abs(x - y) for x, y in zip(ka[f], kb[f])) < 2e-3, (c, clip, p, f, ka, kb)
                    tracks[p] = a_keys
                holds = A[c][clip][3]
                cm["clips"][clip] = {"duration": d, "loop": loop, "tracks": tracks, "holds": holds}
            out["characters"][c] = cm
        check_motion(out)
        return out

    def rbx_local(c, p, pos, rot, scl):
        piv = Vector(pivot_rbx(c, p))
        R = (Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y")
             @ Matrix.Rotation(math.radians(rot[2]), 4, "Z"))
        return Matrix.Translation(piv + Vector(pos)) @ R @ Matrix.Diagonal((*scl, 1.0)) @ Matrix.Translation(-piv)

    def verify(sc, obs, motion):
        worst = 0.0
        Ci = C_BL2RBX.inverted()
        dump = {"fps": FPS, "note": "Blender matrix_world of every piece, every frame, Roblox model space, 3x4 rows "
                                    "(written by `all`; read by --check)", "characters": {c: {} for c in CHARS}}
        for clip in CLIP_NAMES:
            assign(obs, clip)
            durs = {c: int(round(motion["characters"][c]["clips"][clip]["duration"] * FPS)) for c in CHARS}
            for c in CHARS:
                dump["characters"][c][clip] = []
            for f in range(max(durs.values()) + 1):
                sc.frame_set(f)
                t = f / FPS
                for c in CHARS:
                    if f > durs[c]:
                        continue
                    data = motion["characters"][c]["clips"][clip]
                    world, row = {}, {}
                    for p in ORDER[c]:
                        pos, rot, scl = sample(data["tracks"][p], t)
                        par = PIECES[c][p][1]
                        vis = (world[par] if par else Matrix.Identity(4)) @ rbx_local(c, p, pos, rot, scl)
                        world[p] = (world[par] if par else Matrix.Identity(4)) @ rbx_local(c, p, pos, rot, (1, 1, 1))
                        blend = obs[c][p].matrix_world @ Matrix.Translation(-Vector(PIECES[c][p][0]))
                        brbx = C_BL2RBX @ blend @ Ci
                        worst = max(worst, max(abs(vis[i][j] - brbx[i][j]) for i in range(4) for j in range(4)))
                        row[p] = [round(brbx[i][j], 6) + 0.0 for i in range(3) for j in range(4)]
                    dump["characters"][c][clip].append(row)
            if clip == "idle":
                for c in CHARS:
                    sc.frame_set(0)
                    a = [obs[c][p].matrix_world.copy() for p in ORDER[c]]
                    sc.frame_set(durs[c])
                    b = [obs[c][p].matrix_world.copy() for p in ORDER[c]]
                    gap = max(abs(x[i][j] - y[i][j]) for x, y in zip(a, b) for i in range(4) for j in range(4))
                    assert gap < 1e-6, (c, "idle loop does not close", gap)
        assert worst < 2e-3, ("export does not match Blender evaluation", worst)
        print("[vn3] motion: game pose formula matches Blender on every frame (worst %.6f)" % worst)
        with gzip.open(POSES, "wt", encoding="utf-8") as fh:
            json.dump(dump, fh, separators=(",", ":"))
        assign(obs, "idle")
        sc.frame_set(0)
        return worst

    # -------------------------------------------------------------- renders
    TMP = os.path.join(SCRATCH, "tiles")

    def render_scene(name, res, floor=(0.86, 0.84, 0.78), samples=24):
        sc = K.new_render_scene(name, res)
        fl = next(o for o in sc.collection.objects if o.name.startswith(name + "_floor"))
        fl.data.materials[0] = K.flat_material("vn1_floor_%s" % name, floor)
        sc.render.fps = FPS
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        return sc

    def place(sc, coll_name, x=0.0, y=0.0, rz=0.0, s=1.0):
        e = bpy.data.objects.new("inst_" + coll_name, None)
        e.instance_type = "COLLECTION"
        e.instance_collection = bpy.data.collections[coll_name]
        e.location = (x, y, 0)
        e.rotation_euler = (0, 0, math.radians(rz))
        e.scale = (s, s, s)
        sc.collection.objects.link(e)
        return e

    def cam_text(sc, co, text, half_w, half_h, size, dist=3.0):
        cu = bpy.data.curves.new("cap", "FONT")
        cu.body = text
        cu.size = size
        cu.align_x, cu.align_y = "LEFT", "BOTTOM"
        ob = bpy.data.objects.new("cap", cu)
        ob.data.materials.append(K.flat_material("vn1_caption", (0.08, 0.1, 0.16), emit=True))
        ob.visible_shadow = False
        ob.parent = co
        ob.location = (-half_w + 0.12 * dist / 3.0, -half_h + 0.08 * dist / 3.0, -dist)
        sc.collection.objects.link(ob)

    def hex_lin(h):
        return tuple(((int(h[i:i + 2], 16) / 255.0 + 0.055) / 1.055) ** 2.4 if int(h[i:i + 2], 16) / 255.0 > 0.04045
                     else int(h[i:i + 2], 16) / 255.0 / 12.92 for i in (1, 3, 5))

    def add_box(sc, name, lo, hi, rgb):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        c = [(lo[i] + hi[i]) / 2 for i in range(3)]
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(c, None, tuple(hi[i] - lo[i] for i in range(3))))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("vn1_" + name, rgb))
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    def stall(sc, half=6.0, sign=True, cut=False):
        """the refit Egg Shop counter in the figure frame (Blender: y forward): counter body, slab, back wall,
        a plain nameplate (stand-in: the sign kit is SG1's). cut=True: only the part at x <= 0.4 (side views)"""
        x1 = 0.4 if cut else half
        st = STALLS["egg_shop"]["boxes"]
        for name, col in (("counter", "#C98B5A"), ("slab", "#FFF6E8")):
            lo, hi = st[name]
            add_box(sc, "st_" + name, (-half, -hi[2], lo[1]), (x1, -lo[2], hi[1]), hex_lin(col))
        add_box(sc, "st_wall", (-half - 4, -1.35, 0.0), (x1 if cut else half + 4, -1.05, 8.6), hex_lin("#FBE7C6"))
        if sign and not cut:
            add_box(sc, "st_plate", (-3.6, 2.45, 0.5), (3.6, 2.57, 2.3), hex_lin("#FFFBF0"))
            cu = bpy.data.curves.new("plate", "FONT")
            cu.body = "Standard Eggs"
            cu.size = 0.95
            cu.align_x, cu.align_y = "CENTER", "CENTER"
            ob = bpy.data.objects.new("plate_text", cu)
            ob.data.materials.append(K.flat_material("vn1_plate_text", hex_lin("#C8414B")))
            ob.location = (0, 2.58, 1.4)
            ob.rotation_euler = (math.radians(90), 0, math.radians(180))
            sc.collection.objects.link(ob)

    def v2_standard(sc, x, s):
        """today's v2 Standard figure, from its exported .mesh files and palette (read only)"""
        img = bpy.data.images.load(os.path.join(V2_EXPORT, "hac_shopkeepers_v2_palette.png"), check_existing=True)
        m = bpy.data.materials.get("vn1_v2pal") or bpy.data.materials.new("vn1_v2pal")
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
        emp = bpy.data.objects.new("v2_standard", None)
        emp.location = (x, 0, 0)
        emp.scale = (s, s, s)
        sc.collection.objects.link(emp)
        for p in ("Body", "Head", "ArmR", "ArmL", "Basket", "Egg"):
            path = os.path.join(V2_EXPORT, "rbxmesh", "sk2_standard_%s.mesh" % p)
            uvs, faces = K.read_mesh_uvs(path)
            Pts, _ = read_mesh_geo(path)
            me = bpy.data.meshes.new("v2_" + p)
            me.from_pydata([rbx2bl(q) for q in Pts], [], [tuple(f) for f in faces])
            uvl = me.uv_layers.new(name="UVMap")
            for poly in me.polygons:
                poly.use_smooth = False
                for li in poly.loop_indices:
                    vi = me.loops[li].vertex_index
                    uvl.data[li].uv = (uvs[vi][0], 0.5)
            me.materials.append(m)
            ob = bpy.data.objects.new("v2_" + p, me)
            ob.parent = emp
            sc.collection.objects.link(ob)

    def blocky_ref(sc, x, h=GAME_HEIGHT):
        """a plain ruler with Roblox's classic blocky proportions (legs 2, torso 2 x 2 x 1, arms 1 x 2 x 1, head 1.2
        tall: 5.2 in all), scaled to h; grey, never shipped"""
        s = h / 5.2
        grey, dark = (0.45, 0.47, 0.5), (0.32, 0.33, 0.36)
        parts = [((-1, -0.5, 0), (-0.02, 0.5, 2), grey), ((0.02, -0.5, 0), (1, 0.5, 2), grey),
                 ((-1, -0.5, 2), (1, 0.5, 4), dark), ((-2, -0.5, 2), (-1.02, 0.5, 4), grey),
                 ((1.02, -0.5, 2), (2, 0.5, 4), grey), ((-0.6, -0.6, 4.0), (0.6, 0.6, 5.2), dark)]
        for i, (lo, hi, col) in enumerate(parts):
            add_box(sc, "ref%d" % i, (x + lo[0] * s, lo[1] * s, lo[2] * s), (x + hi[0] * s, hi[1] * s, hi[2] * s), col)

    def stitch(rows, path, delete=True):
        import numpy as np
        arr_rows, width = [], 0
        for paths in rows:
            tiles = []
            for p in paths:
                img = bpy.data.images.load(p, check_existing=False)
                a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
                img.pixels.foreach_get(a)
                tiles.append(a.reshape(img.size[1], img.size[0], 4))
                bpy.data.images.remove(img)
                if delete:
                    os.remove(p)
            row = np.concatenate(tiles, axis=1)
            width = max(width, row.shape[1])
            arr_rows.append(row)
        padded = []
        for r in arr_rows:
            if r.shape[1] < width:
                r = np.concatenate([r, np.ones((r.shape[0], width - r.shape[1], 4), dtype=np.float32)], axis=1)
            padded.append(r)
        full = np.concatenate(list(reversed(padded)), axis=0)
        out = bpy.data.images.new("vn1_grid", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return path

    def look_camera(sc, eye, target, fov_v=70.0, ortho=None):
        cam = bpy.data.cameras.new("lcam")
        cam.clip_end = 1000
        cam.clip_start = 0.05
        if ortho:
            cam.type = "ORTHO"
            cam.ortho_scale = ortho
        else:
            cam.sensor_fit = "VERTICAL"
            cam.angle_y = math.radians(fov_v)
        co = bpy.data.objects.new("lcam", cam)
        co.location = Vector(eye)
        co.rotation_euler = (Vector(target) - Vector(eye)).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def clean_light(sc):
        """fix round 2: the soft sun shadow of the scale / basket left noisy blotches on the apron in the turnaround
        and the line-up (a render artefact, RC4): a near-point sun and more samples"""
        for ob in sc.collection.objects:
            if ob.type == "LIGHT" and ob.data.type == "SUN":
                ob.data.angle = math.radians(0.3)
                ob.data.use_shadow = False     # the props' shadow on the apron rendered as dark blotches

    def turnaround(obs, c, path):
        assign(obs, "idle")
        tiles = []
        for i, (az, lab) in enumerate(((0, "front"), (35, "three-quarter"), (90, "side (her right)"), (180, "back"))):
            sc = render_scene("vn1_turn", (380, 520), samples=64)
            clean_light(sc)
            place(sc, "vn3_" + c)
            sc.frame_set(0)
            co = K.persp_camera(sc, (0, 0.5, 3.35), 30.0, 6.0, az)
            co.data.type = "ORTHO"
            co.data.ortho_scale = 8.4
            cam_text(sc, co, "%s v3 rest: %s" % (c, lab), 8.4 * 380 / 520 / 2, 4.2, 0.24)
            p = os.path.join(TMP, "turn_%s_%d.png" % (c, i))
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        return stitch([tiles], path)

    def lineup(obs, path):
        assign(obs, "idle")
        sc = render_scene("vn1_lineup", (1520, 820), samples=64)
        clean_light(sc)
        place(sc, "vn3_standard", 5.2)
        v2_standard(sc, 0.0, GAME_HEIGHT / 5.12)
        blocky_ref(sc, -5.4)
        sc.frame_set(0)
        me = bpy.data.meshes.new("bar")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((0, -1.5, GAME_HEIGHT), None, (17.0, 0.02, 0.03)))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("vn1_bar", (0.85, 0.15, 0.2), emit=True))
        ob = bpy.data.objects.new("bar", me)
        ob.visible_shadow = False
        sc.collection.objects.link(ob)
        co = K.persp_camera(sc, (0.0, 0.0, 3.6), 60.0, 0.0, 0.0)
        co.data.type = "ORTHO"
        co.data.ortho_scale = 16.6
        cam_text(sc, co, "same scale, as shown in the game (6.70 studs, red line): v3 Standard (new, left; bun above the head) | v2 "
                 "Standard of today (x1.309) | blocky ruler: classic Roblox proportions (reference only, not shipped)",
                 16.6 / 2, 16.6 * 820 / 1520 / 2, 0.24)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    # play-distance cameras (figure frame, Blender: y forward; world heights minus 0.4 = the plaza)
    CAMS = {
        "adult_eye5.6_10studs": ((1.2, 10.0, 5.6 - 0.4), (0.0, 0.0, 4.3)),
        "child_eye3.6_10studs": ((1.2, 10.0, 3.6 - 0.4), (0.0, 0.0, 4.4)),
        "high_phone_view": ((4.0, 11.0, 12.0 - 0.4), (0.0, 0.5, 3.6)),
        "far_40studs": ((6.0, 39.5, 13.0), (0.0, 0.0, 3.8)),
    }
    CAMS_EXTRA = {"adult_eye5.6_20studs": ((2.0, 20.0, 5.6 - 0.4), (0.0, 0.0, 4.3))}

    def play_distance(obs, c, which, clip="idle", t=0.0, res=(1280, 720), tag="rest"):
        assign(obs, clip, only=c)
        sc = render_scene("vn1_play", res, floor=hex_lin("#E9D9BC"), samples=48)
        place(sc, "vn3_" + c)
        stall(sc, half=14.0)
        sc.frame_set(int(round(t * FPS)))
        eye, tgt = CAMS[which] if which in CAMS else CAMS_EXTRA[which]
        look_camera(sc, eye, tgt)
        p = os.path.join(EVID, "VN1_3_play_%s_%s.png" % (which, tag))
        K.do_render(sc, p)
        bpy.data.scenes.remove(sc)
        assign(obs, "idle")
        return p

    KEYF = {"standard": {"idle": [0.0, 2.5, 2.75, 3.1, 3.35, 3.55, 3.95, 4.3],
                         "greet": [0.0, 0.15, 0.28, 0.42, 0.58, 0.74, 0.95, 1.2],
                         "thanks": [0.0, 0.15, 0.28, 0.45, 0.6, 0.78, 1.1, 1.4],
                         "shrug": [0.0, 0.2, 0.38, 0.7, 1.0, 1.2, 1.35, 1.5],
                         "action": [0.55, 0.95, 1.38, 1.82, 2.15, 2.3, 3.0, 3.6]}}

    def strip(obs, c, clip, path):
        times = KEYF[c][clip]
        assign(obs, clip, only=c)
        rows = []
        obl = {"idle": "oblR", "action": "oblL"}.get(clip)      # fix round 2: RC4's oblique cameras
        for view in ("customer", "side") + ((obl,) if obl else ()):
            row = []
            for i, t in enumerate(times):
                sc = render_scene("vn1_strip", (190, 270), floor=hex_lin("#E9D9BC"), samples=16)
                place(sc, "vn3_" + c)
                stall(sc, half=8.0, sign=False, cut=(view == "side"))
                sc.frame_set(int(round(t * FPS)))
                if view == "customer":
                    co = look_camera(sc, (2.6, 13.5, 5.6 - 0.4), (1.0, 0.8, 4.1), fov_v=40.0)
                    cam_text(sc, co, "%s %.2fs" % (clip, t), 0.36, 0.52, 0.06, dist=1.0)
                elif view in ("oblL", "oblR"):    # RC4's oblique views, eye 5.6 (world), 9.6 studs out
                    co = look_camera(sc, ((-6.5 if view == "oblL" else 6.5), 7.0, 5.2), (0.0, 0.0, 4.4), fov_v=40.0)
                    cam_text(sc, co, "%s %.2fs" % (view, t), 0.36, 0.52, 0.06, dist=1.0)
                else:
                    co = look_camera(sc, (30.0, 0.5, 4.0), (0.0, 0.5, 4.0), ortho=7.2)
                    cam_text(sc, co, "side cut %.2fs" % t, 7.2 * 190 / 270 / 2, 3.6, 0.3)
                p = os.path.join(TMP, "strip_%s_%s_%s_%d.png" % (c, clip, view, i))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                row.append(p)
            rows.append(row)
        assign(obs, "idle")
        return stitch(rows, path)

    def renders(obs, mats, which="all"):
        os.makedirs(EVID, exist_ok=True)
        os.makedirs(TMP, exist_ok=True)
        out = []
        c = "standard"
        if which in ("all", "look"):
            out.append(turnaround(obs, c, os.path.join(EVID, "VN1_1_turnaround_standard_rest.png")))
            out.append(lineup(obs, os.path.join(EVID, "VN1_2_lineup_v3_v2_blockyref.png")))
            for w in CAMS:
                out.append(play_distance(obs, c, w))
            out.append(play_distance(obs, c, "child_eye3.6_10studs", "greet", 0.58, tag="greet0.58"))
            for w in ("adult_eye5.6_10studs", "adult_eye5.6_20studs"):       # fix round 1: the weighing moment
                out.append(play_distance(obs, c, w, "action", 1.92, tag="action1.92_weighing"))
                out.append(play_distance(obs, c, w, "idle", 3.35, tag="idle3.35_fidget"))
            out.append(play_distance(obs, c, "far_40studs", "action", 1.92, tag="action1.92_weighing"))
        if which in ("all", "look", "strips"):
            for clip in CLIP_NAMES:
                out.append(strip(obs, c, clip, os.path.join(EVID, "VN1_4_strip_%s_%s.png" % (c, clip))))
        return out

    def save_blend(sc):
        if bpy.context.window:
            bpy.context.window.scene = sc
        sc.frame_start, sc.frame_end = 0, int(7.0 * FPS)
        sc.frame_set(0)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)

    def main(mode):
        sc, obs, mats = build()
        st = stats(obs)
        result = {"tris": st}
        for r in REACH:
            print("[vn3] reach %-8s %-6s %s t=%.2f |target - shoulder| = %.3f (max %.2f)" % r)
        if mode == "stats":
            return result
        if mode == "all":
            man = convert(export(sc, obs))
            result.update({c: {"height": man["characters"][c]["height"], "size": man["characters"][c]["size"]}
                           for c in CHARS})
        parent_pieces(obs)
        author(obs)
        motion = read_back()
        result["motionWorst"] = verify(sc, obs, motion)
        if mode == "all":
            write_text(MOTION_JSON, json.dumps(motion, indent=1) + "\n")
            write_motion_luau(motion)
            save_blend(sc)
            try:
                check()
            except AssertionError as e:      # reported; the renders still run so the failure can be looked at
                import traceback
                traceback.print_exc()
                result["checkFailed"] = repr(e)[:400]
        result["renders"] = renders(obs, mats, "all" if mode in ("all", "look") else mode)
        if mode == "all":
            save_blend(sc)
        return result


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        authored()
        RESULT = main(_argv[0] if _argv else "stats")
        print("[vn3] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--clips" in sys.argv:
            A = authored()
            for r in REACH:
                print("reach %-8s %-6s %s t=%.2f |target - shoulder| = %.3f (max %.2f)" % r)
            for c in CHARS:
                print(c, "rest arms", {k: round(v, 3) for k, v in ARMS[c].items()},
                      "hand R", [round(x, 3) for x in arm_rbx(c, 1)["H0"]])
                for n in CLIP_NAMES:
                    d, loop, tr, holds = A[c][n]
                    print(c, n, d, loop, {p: len(k) for p, k in tr.items()}, [(h["piece"], h["kind"]) for h in holds])
        elif "--clear" in sys.argv:
            A = authored()
            for c in CHARS:
                cm = {"pieces": piece_table(c), "clips": {n: {"duration": A[c][n][0], "tracks": A[c][n][2]}
                                                          for n in CLIP_NAMES}}
                res = clearance(c, cm, every=int(sys.argv[sys.argv.index("--clear") + 1])
                                if len(sys.argv) > sys.argv.index("--clear") + 1 else 1)
                print_clearance(c, res)
        else:
            print(__doc__)
