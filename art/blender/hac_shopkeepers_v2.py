"""Hatch a City - Egg Shop shopkeepers v2 (M14 Part 5, worker VA1): today's two Egg Shop figures, EXTENDED.

Contract: docs/M14_PART5_CONTRACT.md (sections 4 and 5 "Art"). Brief: docs/m14/briefs/VA_character_art_brief.md (VA1).
Report: docs/m14/VA1_shopkeepers_v2.md. NOT imported into Studio by its author.

Same people as v1 (art/blender/hac_shopkeepers_v1.py, imported READ-ONLY for its palette and geometry helpers; its
exports are never touched): same colours, proportions, faces and height, re-cut so the action's props are pieces.

  standard  Body  Head  ArmR  ArmL  Basket (ArmL)  Egg (Basket)                                        6 pieces
  premium   Body  Head  ArmR  ArmL  Cushion (ArmL)  GoldEgg (Cushion)  Dome (Cushion)  Star (Cushion)
            TopHat (Head)  Watch (Body: the pocket watch on its chain, pivot = the chain's button)  10 pieces

Every piece: one .mesh, vertices in MODEL space (origin = ground between the feet, front = Roblox -Z = Blender +Y,
1 unit = 1 stud), a pivot and a parent; arms are single rigid segments. Star is the only scaled piece: its mesh is
built at 1/16 size, hidden inside the gold egg at rest; the glint keys scale it up to 16.

Clips per character (Roblox axes, the v1 key format {t, pos, rotDeg, scale, ease}):
  idle 7.0 s loop (contains the fidget once), greet 1.2, thanks 1.4, shrug 1.5, action (standard 4.4, premium 4.6).
  Arm reaches, carried props and level-held basket / cushion are BAKED (keys every 0.05 s, linear) from hand targets
  and "held by" constraints, so props stay in the hand; the clip's "holds" list names every held window.

Pose (game): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz)) * CFrame.new(-pivot);
world[piece] = (world[parent] or modelCFrame) * local. Scale (Star only) is applied to that piece alone, about its
pivot, after the rotation, and is NOT inherited (scaled pieces have no children).

Run HEADLESS only (the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_shopkeepers_v2.py -- <mode>
Modes: stats  build + triangle stats
       all    build, export OBJ / FBX, .mesh v2.00 + manifest, author clips (Blender actions), read back, verify,
              motion JSON + generated Luau modules, Blender pose dump, renders, save .blend
       look   build + clips + renders only (nothing exported)
       clips  build + clips + strips only (nothing exported)
Plain Python 3:
  python art/blender/hac_shopkeepers_v2.py --check   caps, pieces, meshes, rest / loop, the game pose formula against
                                                       Blender's matrices on every frame, holds, Luau in sync
"""
import os, sys, json, math, gzip

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only, re-pointed below (never edited)
import hac_shopkeepers_v1 as V1       # noqa: E402  read-only: extends K's palette to 53 columns, geometry helpers

SET = "shopkeepers_v2"
GEN = "art/blender/hac_shopkeepers_v2.py"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "VA1")
SCRATCH = os.path.join(PROJ, "VA1_scratch")
BLEND = os.path.join(HERE, "hac_shopkeepers_v2.blend")
POSES = os.path.join(HERE, "hac_shopkeepers_v2_poses.json.gz")
MANIFEST = os.path.join(EXPORT, "manifest.json")
MOTION_JSON = os.path.join(EXPORT, "shopkeepers_v2_motion.json")
LUAU_DIR = os.path.join(EXPORT, "luau")
MOTION_LUAU = os.path.join(LUAU_DIR, "ShopkeepersV2MotionData.luau")
MANIFEST_LUAU = os.path.join(LUAU_DIR, "ShopkeepersV2Manifest.luau")
OBJ = os.path.join(EXPORT, "obj", "shopkeepers_v2.obj")
FBX = os.path.join(EXPORT, "fbx", "shopkeepers_v2.fbx")
RBX = os.path.join(EXPORT, "rbxmesh")
V1_MANIFEST = os.path.join(PROJ, "art", "export", "shopkeepers_v1", "manifest.json")   # read only
PALETTE_FILE = "hac_shopkeepers_v2_palette.png"
MESH_PREFIX = "rbxasset://HAC/shopkeepers_v2/"
FORMAT = "hac-characters/1"
MOTION_FORMAT = "hac-characters-motion/1"
CAPS = {"standard": 1900, "premium": 1900}
MAX_PIECES = 10
CHARS = ["standard", "premium"]
LABELS = {"standard": "Standard Eggs", "premium": "Premium Eggs"}
CLIP_NAMES = ("idle", "greet", "thanks", "shrug", "action")
LIMITS = {"idle": (6.0, 8.0), "greet": (1.0, 1.4), "thanks": (0.5, 1.4), "shrug": (0.5, 1.6), "action": (3.0, 5.0)}
FPS = 100
STEP = 0.05                            # bake step (s): keys of reaches / holds / level-held props
HOLD_STEP = 0.02                       # bake step inside held-prop windows (holder, its parent chain, the prop)
STAR_REST = 1.0 / 16
STAR_PEAK = 1.7                        # the glint's peak size against the built full size (scale key 27.2)                   # the Star mesh is built at this size; glint keys scale it up to 16

# ------------------------------------------------------------------ palette: v1's 53 columns + new ones (append only)
NEW_COLOURS = [
    ("pm_glint", "FFF6C2", False),     # premium: the glint star (pale gold, not emissive)
]
assert len(K.PALETTE) == 53 and K.PALETTE[52][0] == "pm_hair", "v1 palette changed"
K.PALETTE = list(K.PALETTE) + NEW_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS == 64
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9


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


def r4(v):
    return [round(x, 4) + 0.0 for x in v]


# ------------------------------------------------------------------ layout (Blender design studs, v1 numbers)
SHX, SHZ, NECK, HC, ARM_OUT, CUSHION_D = V1.SHX, V1.SHZ, V1.NECK, V1.HC, V1.ARM_OUT, V1.CUSHION_D
HEAD_DROP = 0.1                        # v1 drop_head
ARM_LEN = 1.16                         # shoulder -> hand centre (v1 arm())
F10 = math.cos(math.pi / 10)


def front_y(z):
    """y of the torso's front face at height z (v1)"""
    r = 0.6 + (z - 1.1) / 0.76 * 0.04 if z < 1.85 else 0.64 - (z - 1.85) / 1.22 * 0.14
    return r * F10


def hang_bl(side):
    a = math.radians(ARM_OUT)
    return [side * math.sin(a), 0.0, -math.cos(a)]


S_R_BL = [SHX, 0.0, SHZ]
S_L_BL = [-SHX, 0.0, SHZ]
H_R_BL = vadd(S_R_BL, vmul(hang_bl(1), ARM_LEN))
H_L_STD_BL = vadd(S_L_BL, vmul(hang_bl(-1), ARM_LEN))
CUSH_DIR_BL = vnorm(CUSHION_D)
H_L_PRM_BL = vadd(S_L_BL, vmul(CUSH_DIR_BL, ARM_LEN))
# standard: basket under the left hand (v1 std_arm_l numbers); the movable egg is v1's yellow one (nearest the body)
BASKET_X, BASKET_Y, BASKET_TOP = H_L_STD_BL[0] - 0.12, H_L_STD_BL[1], H_L_STD_BL[2] - 0.5
EGG_BL = [BASKET_X + 0.15, BASKET_Y + 0.12, BASKET_TOP + 0.08]
# premium: cushion in the left hand (v1 prem_arm_l numbers)
CUSH_C_BL = [H_L_PRM_BL[0] + 0.08, H_L_PRM_BL[1] + 0.1, H_L_PRM_BL[2] + 0.16]
EGG_BASE_BL = [CUSH_C_BL[0], CUSH_C_BL[1], CUSH_C_BL[2] + 0.2]
GOLD_C_BL = [EGG_BASE_BL[0], EGG_BASE_BL[1], EGG_BASE_BL[2] + 0.27]
HAT_BASE_BL = [0.03, HC[1] - 0.04, 4.68 - HEAD_DROP]
ANCHOR_BL = [0.0, front_y(1.95) + 0.08, 1.95]          # the watch chain's button (the top vest button)
WATCH_C_BL = [0.4, front_y(2.0) + 0.09, 2.0]            # the watch at the right chest (v2: chain moved up / right)


def P(v):
    return tuple(round(x, 4) + 0.0 for x in v)


# name: (pivot (Blender), parent, scaled, transparency)
PIECES = {
    "standard": {
        "Body": (P((0, 0, 0)), None, False, 0.0),
        "Head": (P((0, 0, NECK)), "Body", False, 0.0),
        "ArmR": (P(S_R_BL), "Body", False, 0.0),
        "ArmL": (P(S_L_BL), "Body", False, 0.0),
        "Basket": (P(H_L_STD_BL), "ArmL", False, 0.0),
        "Egg": (P(EGG_BL), "Basket", False, 0.0),
    },
    "premium": {
        "Body": (P((0, 0, 0)), None, False, 0.0),
        "Head": (P((0, 0, NECK)), "Body", False, 0.0),
        "ArmR": (P(S_R_BL), "Body", False, 0.0),
        "ArmL": (P(S_L_BL), "Body", False, 0.0),
        "Cushion": (P(H_L_PRM_BL), "ArmL", False, 0.0),
        "GoldEgg": (P(EGG_BASE_BL), "Cushion", False, 0.0),
        "Dome": (P(EGG_BASE_BL), "Cushion", False, 0.8),
        "Star": (P(GOLD_C_BL), "Cushion", True, 0.0),
        "TopHat": (P(HAT_BASE_BL), "Head", False, 0.0),
        "Watch": (P(ANCHOR_BL), "Body", False, 0.0),
    },
}
ORDER = {c: list(PIECES[c]) for c in CHARS}
for _c in CHARS:
    _o = ORDER[_c]
    assert len(_o) <= MAX_PIECES and _o[:4] == ["Body", "Head", "ArmR", "ArmL"]
    assert all(PIECES[_c][n][1] is None or _o.index(PIECES[_c][n][1]) < _o.index(n) for n in _o)
    for _n in _o:    # scale is not inherited in the game: only leaf pieces may be scaled
        assert not PIECES[_c][_n][2] or not any(PIECES[_c][m][1] == _n for m in _o), (_c, _n)


def oname(c, p):
    return "sk2_%s_%s" % (c, p)


def pivot_rbx(c, p):
    return [round(v, 4) + 0.0 for v in bl2rbx(PIECES[c][p][0])]


def hand_rest(c, arm):
    if arm == "ArmR":
        return bl2rbx(H_R_BL)
    return bl2rbx(H_L_STD_BL if c == "standard" else H_L_PRM_BL)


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
    """inverse of a rigid transform"""
    R = [[M[j][i] for j in range(3)] for i in range(3)]
    t = [-sum(R[i][k] * M[k][3] for k in range(3)) for i in range(3)]
    return [R[0] + [t[0]], R[1] + [t[1]], R[2] + [t[2]], [0.0, 0.0, 0.0, 1.0]]


def mapply(M, p):
    return [sum(M[i][k] * p[k] for k in range(3)) + M[i][3] for i in range(3)]


def mrot_only(M):
    return [M[0][:3] + [0.0], M[1][:3] + [0.0], M[2][:3] + [0.0], [0.0, 0.0, 0.0, 1.0]]


def euler_of(M, prev=None):
    """degrees (x, y, z) with R = Rx Ry Rz (CFrame.Angles), unwrapped toward prev"""
    sb = max(-1.0, min(1.0, M[0][2]))
    b = math.asin(sb)
    a = math.atan2(-M[1][2], M[2][2])
    c = math.atan2(-M[0][1], M[0][0])
    e = [math.degrees(a), math.degrees(b), math.degrees(c)]
    if prev is not None:
        e = [x + 360.0 * round((p - x) / 360.0) for x, p in zip(e, prev)]
    return e


def rot_between(a, b):
    """4x4 minimal rotation taking direction a to direction b"""
    a, b = vnorm(a), vnorm(b)
    ax = vcross(a, b)
    s, c = vlen(ax), max(-1.0, min(1.0, vdot(a, b)))
    if s < 1e-12:
        return mid()
    k = vmul(ax, 1.0 / s)
    ang = math.atan2(s, c)
    return axis_angle(k, ang)


def axis_angle(k, ang):
    x, y, z = k
    c, s, C = math.cos(ang), math.sin(ang), 1 - math.cos(ang)
    return [[c + x * x * C, x * y * C - z * s, x * z * C + y * s, 0.0],
            [y * x * C + z * s, c + y * y * C, y * z * C - x * s, 0.0],
            [z * x * C - y * s, z * y * C + x * s, c + z * z * C, 0.0],
            [0.0, 0.0, 0.0, 1.0]]


def local_of(piv, pos, rot, scale=None):
    M = mmul(mmul(mT(vadd(piv, pos)), mR(rot)), mT(vmul(piv, -1)))
    if scale is not None and any(abs(s - 1) > 1e-12 for s in scale):
        M = mmul(mmul(mmul(mT(vadd(piv, pos)), mR(rot)), mS(scale)), mT(vmul(piv, -1)))
    return M


# ------------------------------------------------------------------ keys, easing, sampling (the game's maths)
EASES = ("linear", "constant", "sine_in", "sine_out", "sine_inout", "quad_in", "quad_out", "quad_inout",
         "cubic_out", "back_out")


def clean(v, nd):
    out = []
    for x in v:
        x = round(float(x), nd) + 0.0
        out.append(int(x) if x == int(x) else x)
    return out


def key(t, pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), ease="sine_inout"):
    assert ease in EASES, ease
    return {"t": round(t, 4), "pos": clean(pos, 4), "rotDeg": clean(rot, 3), "scale": clean(scale, 4), "ease": ease}


ease_fn = V1.ease_fn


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


def piece_table(c):
    return {p: {"pivot": pivot_rbx(c, p), "parent": PIECES[c][p][1]} for p in ORDER[c]}


# ------------------------------------------------------------------ baking (reaches, holds, level-held props)
def grid(t0, t1, step=None):
    """about `step` apart, on whole frames (1 / FPS), both ends included"""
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


ANG_MAX = 3.0                          # degrees: a baked Euler channel moving more between keys gets a key between


def bake_keys(ts, fn, prev):
    """fn(t, prev_euler) -> (pos, euler); keys at ts plus whole-frame keys wherever an Euler channel moves more than
    ANG_MAX between neighbours (fast or near-gimbal turns stay rigid under per-channel interpolation)"""
    vals = []
    for t in ts:
        pos, e = fn(t, prev)
        prev = e
        vals.append((t, pos, e))
    i = 0
    while i < len(vals) - 1:
        (ta, _, ea), (tb, _, eb) = vals[i], vals[i + 1]
        fa, fb = int(round(ta * FPS)), int(round(tb * FPS))
        if fb - fa >= 2 and max(abs(x - y) for x, y in zip(ea, eb)) > ANG_MAX:
            tm = round(((fa + fb) // 2) / FPS, 4)
            pm, em = fn(tm, ea)
            vals.insert(i + 1, (tm, pm, em))
            continue
        i += 1
    return [key(t, pos, e, ease="linear") for t, pos, e in vals]


def bake_world(c, tracks, p, t0, t1, fn, ease_last="sine_inout", step=None):
    """keys of piece p on [t0, t1] (step STEP, refined) so that its rigid world transform = fn(t, world)"""
    pcs = piece_table(c)
    piv = pcs[p]["pivot"]
    par = pcs[p]["parent"]

    def one(t, prev):
        W, _ = pose(c, pcs, tracks, t)
        L = mmul(minv(W[par]) if par else mid(), fn(t, W))
        e = euler_of(L, prev)
        tr = [L[0][3], L[1][3], L[2][3]]
        return vsub(vadd(tr, mapply(mR(e), piv)), piv), e
    new = bake_keys(grid(t0, t1, step), one, prev_rot(tracks, p, t0))
    new[-1]["ease"] = ease_last
    splice(tracks, p, t0, t1, new)


def path_eval(wps, t, rest):
    """waypoints [(t, spec, ease)]; spec = "rest" | [x, y, z] | callable(t) -> [x, y, z] (Body frame)"""
    def ev(s):
        if isinstance(s, str):
            return rest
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


REACH = []   # diagnostics: (char, clip, arm, t, |target - shoulder|)


def aim(c, tracks, arm, wps, clip="", lift=None, step=None, shift=None):
    """bake an arm (parent Body) so its hand centre points at the path's target (Body frame); rest = identity.
    lift(t): the shoulder raised by that many studs (pos y), 0 at both ends"""
    S0 = pivot_rbx(c, arm)
    h0 = vsub(hand_rest(c, arm), S0)
    rest = hand_rest(c, arm)
    t0, t1 = wps[0][0], wps[-1][0]
    def one(t, prev):
        sv = vadd([0, lift(t) if lift else 0.0, 0], shift(t) if shift else [0, 0, 0])   # shoulder offset
        S = vadd(S0, sv)
        tgt = path_eval(wps, t, vadd(rest, sv))
        return sv, euler_of(rot_between(h0, vsub(tgt, S)), prev)
    new = bake_keys(grid(t0, t1, step), one, prev_rot(tracks, arm, t0))
    new[-1]["ease"] = "sine_inout"
    splice(tracks, arm, t0, t1, new)
    for w in wps:
        if not isinstance(w[1], str):
            sv = vadd([0, lift(w[0]) if lift else 0.0, 0], shift(w[0]) if shift else [0, 0, 0])
            tgt = path_eval(wps, w[0], rest)
            REACH.append((c, clip, arm, w[0], round(vlen(vsub(tgt, vadd(S0, sv))), 3)))


def hold(c, tracks, p, by, t0, t1, extra=None, step=HOLD_STEP):
    """p follows `by` rigidly on [t0, t1] (offset taken at t0); extra(t) = an added local rotation (Roblox degrees)
    about p's own pivot"""
    pcs = piece_table(c)
    W0, _ = pose(c, pcs, tracks, t0)
    off = mmul(minv(W0[by]), W0[p])
    piv = pcs[p]["pivot"]

    def fn(t, W):
        D = mmul(W[by], off)
        if extra:
            D = mmul(D, local_of(piv, (0, 0, 0), extra(t)))
        return D
    bake_world(c, tracks, p, t0, t1, fn, step=step)
    return {"piece": p, "by": by, "t0": t0, "t1": t1, "extra": bool(extra)}


def level(c, tracks, p, t0, t1, step=None):
    """p (pivot at its arm's hand) keeps the Body's orientation: the basket / cushion stay level"""
    pcs = piece_table(c)
    piv = pcs[p]["pivot"]
    par = pcs[p]["parent"]

    def fn(t, W):
        at = mapply(W[par], piv)
        return mmul(mmul(mT(at), mrot_only(W["Body"])), mT(vmul(piv, -1)))
    bake_world(c, tracks, p, t0, t1, fn, step=step)


def scalar(points):
    """[(t, value, ease)] -> f(t)"""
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


def world_point(c, tracks, piece, t, p_model):
    W, _ = pose(c, piece_table(c), tracks, t)
    return mapply(W[piece], p_model)


def new_tracks(c, d):
    return {p: [key(0), key(d)] for p in ORDER[c]}


def from_v1(c, fn):
    d, loop, tr = fn()
    out = new_tracks(c, d)
    for p, keys in tr.items():
        out[p] = [key(k["t"], k["pos"], k["rotDeg"], k["scale"], k["ease"]) for k in keys]
    return d, loop, out


# ------------------------------------------------------------------ clips: standard (bouncy)
# Signs (CFrame.Angles about the joint, Roblox axes): Body / Head rx < 0 lean the top forward (-Z), rx > 0 back
# (look up); Head rz < 0 tilts the top to the figure's right (+X); ry < 0 turns the face to the figure's right; a
# hanging arm swings forward with rx > 0; ArmR rz > 0 raises it out to the side, ArmL rz < 0 does the same.
def std_idle():
    c, d = "standard", 7.0
    tr = new_tracks(c, d)
    tr["Body"] = [key(0), key(1.4, rot=(0.8, 0, 1.5)), key(2.6), key(3.0, rot=(-7, 0, 0)), key(4.0, rot=(-7, 0, 0)),
                  key(4.3), key(4.5, pos=(0, 0.08, 0), ease="quad_in"), key(4.7), key(5.8, rot=(0.8, 0, -1.5)), key(d)]
    tr["Head"] = [key(0), key(1.2, pos=(0, 0.03, 0)), key(2.4), key(3.0, rot=(-19, 0, 6)), key(3.95, rot=(-17, 0, 6)),
                  key(4.3, rot=(8, 0, -8)), key(4.8, rot=(8, 0, -8)), key(5.3), key(6.1, pos=(0, 0.03, 0)), key(d)]
    tr["ArmL"] = [key(0), key(1.5, pos=(0, 0.02, 0), rot=(2, 0, -2)), key(3.0), key(5.6, pos=(0, 0.02, 0),
                  rot=(-2, 0, -2)), key(d)]
    A1, A2 = [0.3, 2.5, -0.9], [0.45, 1.95, -0.9]        # smooths the apron from the bib to the skirt, twice
    F = [1.75, 2.35, -0.3]                               # then a little brush-off flick out to her side
    aim(c, tr, "ArmR", [(2.6, "rest", "sine_inout"), (3.0, A1, "sine_inout"), (3.35, A2, "sine_inout"),
                        (3.65, A1, "sine_inout"), (4.0, A2, "quad_out"), (4.3, F, "linear"), (4.45, F, "sine_inout"),
                        (4.9, "rest", "linear")], "idle")
    return d, True, tr, []


def std_greet():
    d, loop, tr = from_v1("standard", V1.clip_standard_greet)    # the wave, as today
    return d, loop, tr, []


def std_thanks():
    c, d = "standard", 1.4
    tr = new_tracks(c, d)
    # two big claps: arms swing out to shoulder height and back together in front of her chest
    op, sh, via = [1.44, 3.03, -0.57], [0.19, 3.15, -0.95], [0.95, 2.35, -0.95]
    wps = [(0.0, "rest", "sine_inout"), (0.25, op, "quad_in"), (0.4, sh, "quad_out"), (0.62, op, "quad_in"),
           (0.8, sh, "sine_inout"), (0.95, sh, "sine_in"), (1.15, via, "sine_out"), (1.4, "rest", "linear")]
    aim(c, tr, "ArmR", wps, "thanks")
    aim(c, tr, "ArmL", [(t, x if isinstance(x, str) else mirror(x), e) for t, x, e in wps], "thanks")
    tr["Body"] = [key(0), key(0.25, ease="quad_out"), key(0.4, pos=(0, 0.2, 0), ease="quad_in"), key(0.55),
                  key(0.65, ease="quad_out"), key(0.8, pos=(0, 0.2, 0), ease="quad_in"), key(0.95), key(d)]
    tr["Head"] = [key(0), key(0.4, rot=(10, 0, -10)), key(0.8, rot=(10, 0, 10)), key(1.0, rot=(8, 0, 4)),
                  key(1.35), key(d)]
    level(c, tr, "Basket", 0.0, d)
    return d, False, tr, []


def std_shrug():
    c, d = "standard", 1.5
    tr = new_tracks(c, d)
    tr["ArmR"] = [key(0), key(0.35, pos=(0, 0.06, 0), rot=(12, 0, 64)), key(0.95, pos=(0, 0.06, 0), rot=(12, 0, 58)),
                  key(1.35), key(d)]
    tr["ArmL"] = [key(0), key(0.35, pos=(0, 0.06, 0), rot=(12, 0, -64)), key(0.95, pos=(0, 0.06, 0), rot=(12, 0, -58)),
                  key(1.35), key(d)]
    tr["Head"] = [key(0), key(0.35, rot=(5, 0, 13)), key(0.95, rot=(5, 0, 11)), key(1.35), key(d)]
    tr["Body"] = [key(0), key(0.35, pos=(0, 0.05, 0), rot=(0, 0, -1.5)), key(0.95, pos=(0, 0.03, 0), rot=(0, 0, -1.5)),
                  key(1.35), key(d)]
    level(c, tr, "Basket", 0.0, d)
    return d, False, tr, []


def std_action():
    """lifts one egg to her ear, it wobbles twice, she nods happily, tucks it back in the basket"""
    c, d = "standard", 4.4
    tr = new_tracks(c, d)
    # the basket up in front of her, a hand's width clear of her bib: both shoulders roll forward a little
    # (pos offsets of the arm pivots) so the right hand reaches the egg
    AL = [-0.1, 2.85, -1.15]
    VL = [-1.0, 2.2, -0.9]                               # out and forward first: the basket clears her skirt
    shL = scalar([(0.0, 0, "sine_inout"), (0.6, 1, "linear"), (3.7, 1, "sine_inout"), (4.3, 0, "linear")])
    shR = scalar([(0.0, 0, "sine_inout"), (0.9, 1, "linear"), (3.4, 1, "sine_inout"), (3.95, 0, "linear")])
    aim(c, tr, "ArmL", [(0.0, "rest", "sine_in"), (0.3, VL, "sine_out"), (0.6, AL, "linear"), (3.7, AL, "sine_in"),
                        (4.0, VL, "sine_out"), (4.3, "rest", "linear"), (4.4, "rest", "linear")], "action",
        shift=lambda t: [0, 0.05 * shL(t), -0.2 * shL(t)])
    level(c, tr, "Basket", 0.0, d)
    egg = world_point(c, tr, "Egg", 1.0, pivot_rbx(c, "Egg"))
    G = vadd(egg, [0.22, 0.1, 0.0])                     # the hand beside the egg
    E = [0.98, 3.95, -0.3]                               # beside her right ear
    via1, via2 = [0.85, 2.35, -0.75], [0.8, 3.35, -0.75]
    aim(c, tr, "ArmR", [(0.0, "rest", "sine_inout"), (0.45, via1, "sine_inout"), (0.9, G, "linear"),
                        (1.0, G, "sine_in"), (1.3, via2, "sine_out"), (1.6, E, "linear"), (2.6, E, "sine_in"),
                        (2.95, via2, "sine_out"), (3.3, G, "linear"), (3.4, G, "sine_inout"),
                        (3.95, "rest", "linear"), (4.4, "rest", "linear")], "action", step=HOLD_STEP,
        shift=lambda t: [0, 0, -0.3 * shR(t)])
    wob = scalar([(1.0, 0, "linear"), (1.7, 0, "sine_inout"), (1.85, 22, "sine_inout"), (2.0, -20, "sine_inout"),
                  (2.15, 20, "sine_inout"), (2.3, -16, "sine_inout"), (2.45, 0, "linear"), (3.3, 0, "linear")])
    holds = [hold(c, tr, "Egg", "ArmR", 1.0, 3.3, extra=lambda t: (0, 0, wob(t)))]
    tr["Head"] = [key(0), key(0.6, rot=(-8, 0, 0)), key(1.0, rot=(-10, 0, 0)), key(1.6, rot=(2, 0, -15)),
                  key(2.45, rot=(2, 0, -15)), key(2.6, rot=(-12, 0, -8)), key(2.75, rot=(3, 0, -8)),
                  key(2.9, rot=(-12, 0, -8)), key(3.05, rot=(0, 0, -4)), key(3.3, rot=(-9, 0, 0)), key(3.9), key(d)]
    tr["Body"] = [key(0), key(0.6, rot=(-2, 0, 0)), key(2.45, rot=(-2, 0, 0)),
                  key(2.6, pos=(0, 0.12, 0), rot=(-2, 0, 0), ease="quad_in"), key(2.75, rot=(-2, 0, 0)),
                  key(2.9, pos=(0, 0.12, 0), rot=(-2, 0, 0), ease="quad_in"), key(3.05, rot=(-2, 0, 0)),
                  key(3.6, rot=(-2, 0, 0)), key(4.2), key(d)]
    return d, False, tr, holds


# ------------------------------------------------------------------ clips: premium (formal)
def prm_idle():
    c, d = "premium", 7.0
    tr = new_tracks(c, d)
    # upright and slow: the watch rises on its chain to just under the bow tie, he looks down at it, then out along
    # the street, one small satisfied nod, the watch goes back
    tr["Body"] = [key(0), key(1.5, rot=(0.6, 0, 1.0)), key(2.4), key(2.9, rot=(2, 0, 0)), key(5.6, rot=(2, 0, 0)),
                  key(6.2), key(d)]
    tr["ArmL"] = [key(0), key(1.5, pos=(0, 0.02, 0)), key(3.0), key(6.3, pos=(0, 0.02, 0)), key(d)]
    A = pivot_rbx(c, "Watch")
    wc = bl2rbx(WATCH_C_BL)
    v0 = vsub(wc, A)
    up = vadd(A, vmul(vnorm(vsub([0.2, 2.35, -0.95], A)), vlen(v0)))
    Rl = mmul(axis_angle(vnorm(vsub(up, A)), math.radians(-25)), rot_between(v0, vsub(up, A)))  # face turned to him
    E1 = euler_of(Rl)
    tr["Watch"] = [key(0), key(2.75), key(3.25, rot=E1), key(5.1, rot=E1), key(5.6), key(d)]

    S = pivot_rbx(c, "ArmR")

    def watch_at(t):     # the hand centre on the line shoulder -> watch, the watch inside the fingers
        W, _ = pose(c, piece_table(c), tr, t)
        w = vadd(mapply(mmul(minv(W["Body"]), W["Watch"]), wc), [0.0, -0.05, -0.05])
        return vadd(S, vmul(vnorm(vsub(w, S)), min(ARM_LEN, vlen(vsub(w, S)))))
    aim(c, tr, "ArmR", [(2.2, "rest", "sine_inout"), (2.75, watch_at, "linear"), (5.6, watch_at, "sine_inout"),
                        (6.1, "rest", "linear")], "idle")
    tr["Head"] = [key(0), key(1.2, pos=(0, 0.03, 0)), key(2.4), key(3.1, rot=(-12, -4, 0)), key(3.7, rot=(-12, -4, 0)),
                  key(4.1, rot=(2, 25, 0)), key(4.6, rot=(2, 25, 0)), key(4.95), key(5.1, rot=(-9, 0, 0)),
                  key(5.3), key(6.3, pos=(0, 0.03, 0)), key(d)]
    return d, True, tr, []


def prm_greet():
    d, loop, tr = from_v1("premium", V1.clip_premium_greet)      # the small bow, as today
    return d, loop, tr, []


def prm_thanks():
    """tips his hat: the right hand takes the brim, lifts and tips the hat, puts it back"""
    c, d = "premium", 1.4
    tr = new_tracks(c, d)
    # head rolls toward the raised hand, the hand takes the brim's right edge; then the head bows away under the
    # held hat (so the hat comes off the head and tips), comes back up into it, the hand lets go
    HT = (-2, 0, -22)
    tr["Head"] = [key(0), key(0.35, rot=HT), key(0.4, rot=HT), key(0.6, rot=(-15, 0, -10)),
                  key(0.75, rot=(-15, 0, -10)), key(0.9, rot=HT), key(0.95, rot=HT), key(1.3), key(d)]
    tr["Body"] = [key(0), key(0.35, rot=(-2, 0, -2)), key(0.95, rot=(-2, 0, -2)), key(1.3), key(d)]
    brim = bl2rbx([HAT_BASE_BL[0] + 0.6, HAT_BASE_BL[1] + 0.05, HAT_BASE_BL[2] - 0.08])
    Wb = world_point(c, tr, "Head", 0.4, brim)
    W, _ = pose(c, piece_table(c), tr, 0.4)
    G = vadd(mapply(minv(W["Body"]), Wb), [0.06, -0.12, -0.02])
    up = vadd(G, [-0.04, 0.1, -0.06])
    sh = scalar([(0.0, 0.0, "sine_inout"), (0.35, 0.15, "linear"), (1.0, 0.15, "sine_inout"), (1.35, 0.0, "linear")])
    aim(c, tr, "ArmR", [(0.0, "rest", "sine_inout"), (0.4, G, "sine_inout"), (0.6, up, "linear"),
                        (0.75, up, "sine_inout"), (0.95, G, "linear"), (1.0, G, "sine_inout"),
                        (1.4, "rest", "linear")], "thanks", lift=sh, step=HOLD_STEP)
    tip = scalar([(0.4, 0, "sine_inout"), (0.6, -16, "linear"), (0.75, -16, "sine_inout"), (0.95, 0, "linear")])
    holds = [hold(c, tr, "TopHat", "ArmR", 0.4, 0.95, extra=lambda t: (tip(t), 0, 0))]
    return d, False, tr, holds


def prm_shrug():
    c, d = "premium", 1.5
    tr = new_tracks(c, d)
    tr["ArmR"] = [key(0), key(0.4, pos=(0, 0.05, 0), rot=(12, 0, 60)), key(0.95, pos=(0, 0.05, 0), rot=(12, 0, 55)),
                  key(1.35), key(d)]
    OL = [-1.42, 2.55, -0.62]                           # cushion hand out to his left
    aim(c, tr, "ArmL", [(0.0, "rest", "sine_inout"), (0.4, OL, "linear"), (0.95, [-1.38, 2.5, -0.64], "sine_inout"),
                        (1.35, "rest", "linear"), (1.5, "rest", "linear")], "shrug")
    tr["Head"] = [key(0), key(0.4, rot=(5, 0, 11)), key(0.95, rot=(5, 0, 9)), key(1.35), key(d)]
    tr["Body"] = [key(0), key(0.4, pos=(0, 0.04, 0)), key(0.95, pos=(0, 0.03, 0)), key(1.35), key(d)]
    level(c, tr, "Cushion", 0.0, d)
    return d, False, tr, []


def prm_action():
    """lifts the glass dome off the gold egg with a flourish, the egg turns half a turn, a star glints, dome back"""
    c, d = "premium", 4.6
    tr = new_tracks(c, d)
    AL = [-0.1, 2.4, -0.82]                              # cushion presented in front of his chest
    aim(c, tr, "ArmL", [(0.0, "rest", "sine_inout"), (0.6, AL, "linear"), (3.8, AL, "sine_inout"),
                        (4.4, "rest", "linear"), (4.6, "rest", "linear")], "action")
    level(c, tr, "Cushion", 0.0, d)
    side = bl2rbx([EGG_BASE_BL[0] + 0.5, EGG_BASE_BL[1] + 0.05, EGG_BASE_BL[2] + 0.42])    # beside the dome
    G = world_point(c, tr, "Cushion", 0.9, side)
    W, _ = pose(c, piece_table(c), tr, 0.9)
    G = mapply(minv(W["Body"]), G)
    up = vadd(G, [0.45, 0.3, 0.05])                    # out to his right first (clear of his face), then up
    F1, F2 = [1.25, 4.05, -0.35], [1.12, 4.12, -0.5]
    aim(c, tr, "ArmR", [(0.0, "rest", "sine_inout"), (0.5, [0.8, 2.55, -0.9], "sine_inout"), (0.9, G, "linear"),
                        (1.0, G, "sine_in"), (1.3, up, "sine_out"), (1.6, F1, "sine_inout"), (2.2, F2, "sine_inout"),
                        (2.9, F1, "sine_in"), (3.2, up, "sine_out"), (3.5, G, "linear"), (3.6, G, "sine_inout"),
                        (4.1, "rest", "linear"), (4.6, "rest", "linear")], "action", step=HOLD_STEP)
    tilt = scalar([(1.0, 0, "sine_inout"), (1.6, -22, "linear"), (2.9, -22, "sine_inout"), (3.4, 0, "linear"),
                   (3.5, 0, "linear")])
    holds = [hold(c, tr, "Dome", "ArmR", 1.0, 3.5, extra=lambda t: (0, 0, tilt(t)))]
    # the egg rises 0.3 off the cushion, turns half a turn (clear start and stop), hovers while the star glints, turns
    # on round, settles before the dome comes back; the hidden star travels inside it
    h = (0, 0.3, 0)
    tr["GoldEgg"] = [key(0), key(1.5, ease="quad_out"), key(1.75, pos=h), key(2.35, pos=h, rot=(0, 180, 0),
                     ease="constant"), key(2.85, pos=h, rot=(0, -180, 0)), key(3.15, pos=h), key(3.3), key(d)]
    # fix 1c: the star peaks ABOVE the hovering egg (to its right, in front of his collar / cheek), wholly above the
    # cushion and the shop counter; its dark rim keeps it readable on any backdrop
    sp, sh = (0.4, 0.95, -0.2), STAR_PEAK / STAR_REST
    tr["Star"] = [key(0), key(1.5, ease="quad_out"), key(1.75, pos=h), key(2.35, pos=h, ease="quad_out"),
                  key(2.5, pos=sp, rot=(0, 0, 45), scale=(sh, sh, sh)),
                  key(2.65, pos=sp, rot=(0, 0, 90), scale=(0.7 * sh,) * 3),
                  key(2.8, pos=sp, rot=(0, 0, 135), scale=(sh, sh, sh), ease="quad_in"), key(2.95, pos=h),
                  key(3.15, pos=h), key(3.3), key(d)]
    tr["Head"] = [key(0), key(0.6, rot=(-9, 0, 0)), key(1.0, rot=(-6, -6, 0)), key(1.6, rot=(5, -14, -4)),
                  key(2.1, rot=(-10, 0, 0)), key(2.9, rot=(-10, 0, 0)), key(3.4, rot=(-8, 0, 0)), key(4.2), key(d)]
    tr["Body"] = [key(0), key(1.0), key(1.6, rot=(2, 0, -2)), key(2.2), key(d)]
    return d, False, tr, holds


CLIPS = {
    "standard": {"idle": std_idle, "greet": std_greet, "thanks": std_thanks, "shrug": std_shrug, "action": std_action},
    "premium": {"idle": prm_idle, "greet": prm_greet, "thanks": prm_thanks, "shrug": prm_shrug, "action": prm_action},
}

_AUTHORED = None


def authored():
    """{char: {clip: (duration, loop, tracks, holds)}} (plain Python, deterministic)"""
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
        for p in ORDER[c]:
            sc = any(k["scale"] != [1, 1, 1] for cl in cm["clips"].values() for k in cl["tracks"][p])
            assert sc == PIECES[c][p][2], (c, p, "scaled flag")


def game_matrices(cm, clip, t, c):
    _, vis = pose(c, cm["pieces"], clip["tracks"], t)
    return vis


def check_holds(cm, c, worst_tol=0.01):
    """inside every hold window the held piece's transform relative to its holder is constant (the extra local
    rotation about the piece's own pivot excepted: its pivot point is checked instead)"""
    worst = 0.0
    for name, clip in cm["clips"].items():
        for h in clip.get("holds", []):
            n = int(round((h["t1"] - h["t0"]) * FPS))
            ref = None
            piv = cm["pieces"][h["piece"]]["pivot"]
            for f in range(n + 1):
                t = h["t0"] + f / FPS
                W, _ = pose(c, cm["pieces"], clip["tracks"], t)
                rel = mmul(minv(W[h["by"]]), W[h["piece"]])
                val = mapply(rel, piv) if h["extra"] else [rel[i][j] for i in range(3) for j in range(4)]
                if ref is None:
                    ref = val
                worst = max(worst, max(abs(a - b) for a, b in zip(val, ref)))
    assert worst < worst_tol, (c, "held prop drifts from the hand", worst)
    return worst


# ------------------------------------------------------------------ props never enter the Body (plain Python)
PROPS = {"standard": ["Basket", "Egg"], "premium": ["Cushion", "GoldEgg", "Dome", "TopHat", "Watch"]}
INTRUDE_TOL = 0.05                     # studs (model space): deepest prop vertex inside the Body mesh


def read_mesh_geo(path):
    import struct
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P = [struct.unpack_from("<3f", data, 25 + vsize * i) for i in range(nv)]
    off = 25 + vsize * nv
    return P, [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]


def _closest_dist(p, a, b, c):
    """distance from p to triangle abc (Ericson, Real-Time Collision Detection 5.1.5)"""
    ab, ac, ap = vsub(b, a), vsub(c, a), vsub(p, a)
    d1, d2 = vdot(ab, ap), vdot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return vlen(ap)
    bp = vsub(p, b)
    d3, d4 = vdot(ab, bp), vdot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return vlen(bp)
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        return vlen(vsub(p, vadd(a, vmul(ab, d1 / (d1 - d3)))))
    cp = vsub(p, c)
    d5, d6 = vdot(ab, cp), vdot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return vlen(cp)
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        return vlen(vsub(p, vadd(a, vmul(ac, d2 / (d2 - d6)))))
    va = d3 * d6 - d5 * d4
    if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return vlen(vsub(p, vadd(b, vmul(vsub(c, b), w))))
    den = 1.0 / (va + vb + vc)
    return vlen(vsub(p, vadd(a, vadd(vmul(ab, vb * den), vmul(ac, vc * den)))))


class BodyVolume:
    """the Body mesh as closed shells; inside test = vertical ray parity per shell (XZ grid of triangles)"""
    CELL = 0.1

    def __init__(self, path):
        P, F = read_mesh_geo(path)
        key_ = [tuple(round(x, 5) for x in v) for v in P]
        parent = {}

        def find(k):
            while parent.setdefault(k, k) != k:
                parent[k] = parent[parent[k]]
                k = parent[k]
            return k
        for f in F:
            for i in (1, 2):
                ra, rb = find(key_[f[0]]), find(key_[f[i]])
                if ra != rb:
                    parent[ra] = rb
        shells = {}
        for f in F:
            shells.setdefault(find(key_[f[0]]), []).append(tuple(tuple(P[i]) for i in f))
        self.shells = list(shells.values())
        self.grid = {}
        for si, tris in enumerate(self.shells):
            for ti, (a, b, c) in enumerate(tris):
                x0, x1 = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
                z0, z1 = min(a[2], b[2], c[2]), max(a[2], b[2], c[2])
                for gx in range(int(math.floor(x0 / self.CELL)), int(math.floor(x1 / self.CELL)) + 1):
                    for gz in range(int(math.floor(z0 / self.CELL)), int(math.floor(z1 / self.CELL)) + 1):
                        self.grid.setdefault((gx, gz), []).append((si, ti))

    def depth(self, p):
        """0 when outside every shell, else the distance to the surface of the deepest containing shell"""
        px, py, pz = p[0] + 1.37e-7, p[1], p[2] + 2.71e-7
        par = {}
        for si, ti in self.grid.get((int(math.floor(px / self.CELL)), int(math.floor(pz / self.CELL))), ()):
            a, b, c = self.shells[si][ti]
            d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
            if abs(d) < 1e-12:
                continue
            l1 = ((b[2] - c[2]) * (px - c[0]) + (c[0] - b[0]) * (pz - c[2])) / d
            l2 = ((c[2] - a[2]) * (px - c[0]) + (a[0] - c[0]) * (pz - c[2])) / d
            l3 = 1 - l1 - l2
            if l1 < 0 or l2 < 0 or l3 < 0:
                continue
            if l1 * a[1] + l2 * b[1] + l3 * c[1] > py:
                par[si] = par.get(si, 0) ^ 1
        inside = [si for si, v in par.items() if v]
        if not inside:
            return 0.0
        return max(min(_closest_dist(p, *t) for t in self.shells[si]) for si in inside)


def check_intrusion(c, cm, tol=INTRUDE_TOL, mesh_dir=None):
    """every frame of every clip: the deepest vertex of each prop piece inside the Body mesh (both in the Body's
    frame); returns {(clip, prop): (depth, t)} and asserts depth <= tol"""
    mesh_dir = mesh_dir or RBX
    body = BodyVolume(os.path.join(mesh_dir, oname(c, "Body") + ".mesh"))
    verts = {}
    for p in PROPS[c]:
        P, _ = read_mesh_geo(os.path.join(mesh_dir, oname(c, p) + ".mesh"))
        verts[p] = sorted({tuple(round(x, 5) for x in v) for v in P})
    cache, worst = {}, {}
    for name, clip in cm["clips"].items():
        n = int(round(clip["duration"] * FPS))
        for f in range(n + 1):
            t = f / FPS
            _, vis = pose(c, cm["pieces"], clip["tracks"], t)
            ib = minv(vis["Body"])
            for p in PROPS[c]:
                M = mmul(ib, vis[p])
                k = (p, tuple(round(M[i][j], 5) for i in range(3) for j in range(4)))
                if k not in cache:
                    cache[k] = max(body.depth(mapply(M, v)) for v in verts[p])
                dep = cache[k]
                if dep > worst.get((name, p), (-1, 0))[0]:
                    worst[(name, p)] = (dep, t)
    bad = {k: v for k, v in worst.items() if v[0] > tol}
    assert not bad, (c, "a prop enters the Body", bad)
    return worst


# ------------------------------------------------------------------ Luau writers (plain Python, also used by --check)
num, vec = V1.num, V1.vec


LUAU_HEADER = [
    "--!strict",
    "-- GENERATED by art/blender/hac_shopkeepers_v2.py from art/export/shopkeepers_v2/shopkeepers_v2_motion.json",
    "-- (authored as Blender actions in art/blender/hac_shopkeepers_v2.blend). Do not edit by hand: change the generator",
    "-- and re-run. M14 Part 5 (VA1): ids `standard` and `premium` (ReplicatedStorage.HAC.Assets.Characters.<id>),",
    "-- each { order, pieces, clips } as ShopkeepersMotionData; clips idle (loop), greet, thanks, shrug, action.",
    "-- Roblox axes, studs, model space of the character (origin = ground between the feet, front -Z).",
    "-- key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles about the pivot),",
    "--         scale (about the pivot; only pieces flagged scaled in the manifest: Star), ease (of the segment that",
    "--         starts at this key) }; values clamp outside the keys.",
    "-- Pose (each frame, `order` order): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz))",
    "--   * CFrame.new(-pivot); world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece].",
    "--   Scale is applied to that piece only, about its pivot (not inherited: scaled pieces have no children).",
    "-- Split in three sibling ModuleScripts (a ModuleScript holds at most 200,000 characters): ShopkeepersV2MotionData",
    "-- (this index), ShopkeepersV2MotionStandard and ShopkeepersV2MotionPremium (one character's table each).",
]
MOTION_LUAU_CHAR = {"standard": os.path.join(LUAU_DIR, "ShopkeepersV2MotionStandard.luau"),
                    "premium": os.path.join(LUAU_DIR, "ShopkeepersV2MotionPremium.luau")}
LUAU_MAX_CHARS = 180000


def cvec(a):
    return "{" + ",".join(num(x) for x in a) + "}"


def motion_luau(m):
    """the index module"""
    L = list(LUAU_HEADER) + ["", "return {", f"\tversion = {m['version']},", f"\tfps = {m['fps']},"]
    for c in CHARS:
        mod = os.path.splitext(os.path.basename(MOTION_LUAU_CHAR[c]))[0]
        L.append(f"\t{c} = require(script.Parent.{mod}),")
    L.append("}")
    return "\n".join(L) + "\n"


def motion_luau_char(m, c):
    """one character's { order, pieces, clips }; numbers as V1.num (at most 4 decimals, no trailing zeros)"""
    cm = m["characters"][c]
    L = list(LUAU_HEADER) + [f"-- This module: `{c}`.", "", "return {"]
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
        clip = cm["clips"][cn]
        w(f"{cn}={{duration={num(clip['duration'])},loop={'true' if clip['loop'] else 'false'},tracks={{")
        for p in cm["order"]:
            w(f"{p}={{")
            for k in clip["tracks"][p]:
                w(f"{{t={num(k['t'])},pos={cvec(k['pos'])},rotDeg={cvec(k['rotDeg'])},scale={cvec(k['scale'])},"
                  f"ease=\"{k['ease']}\"}},")
            w("},")
        w("}},")
    w("},")
    w("}")
    return "\n".join(L) + "\n"


def read_luau_keys(text):
    """re-read the written key lines: [(t, pos, rotDeg, scale, ease)] in file order"""
    import re
    num_ = r"(-?[0-9.]+)"
    v3 = r"\{" + num_ + "," + num_ + "," + num_ + r"\}"
    pat = re.compile(r"\{t=" + num_ + ",pos=" + v3 + ",rotDeg=" + v3 + ",scale=" + v3 + r',ease="(\w+)"\}')
    out = []
    for g in pat.findall(text):
        f = [float(x) for x in g[:10]]
        out.append((f[0], f[1:4], f[4:7], f[7:10], g[10]))
    return out


def write_motion_luau(m):
    write_text(MOTION_LUAU, motion_luau(m))
    for c in CHARS:
        write_text(MOTION_LUAU_CHAR[c], motion_luau_char(m, c))


def check_motion_luau(m):
    """the three files exist and equal the generator's text, each data file is under LUAU_MAX_CHARS, and the numbers
    AS WRITTEN equal the motion JSON's keys (so the pose check on the JSON holds for the Luau)"""
    sizes = {}
    assert open(MOTION_LUAU, encoding="utf-8").read() == motion_luau(m), "ShopkeepersV2MotionData.luau out of sync"
    sizes["ShopkeepersV2MotionData.luau"] = len(open(MOTION_LUAU, encoding="utf-8").read())
    worst = 0.0
    for c in CHARS:
        text = open(MOTION_LUAU_CHAR[c], encoding="utf-8").read()
        assert text == motion_luau_char(m, c), (MOTION_LUAU_CHAR[c], "out of sync")
        sizes[os.path.basename(MOTION_LUAU_CHAR[c])] = len(text)
        assert len(text) < LUAU_MAX_CHARS, (c, "Luau data file too long", len(text))
        got = read_luau_keys(text)
        want = [k for cn in CLIP_NAMES for p in ORDER[c] for k in m["characters"][c]["clips"][cn]["tracks"][p]]
        assert len(got) == len(want), (c, "key count", len(got), len(want))
        for g, k in zip(got, want):
            assert g[4] == k["ease"], (c, k)
            vals = [g[0]] + g[1] + g[2] + g[3]
            ref = [k["t"]] + k["pos"] + k["rotDeg"] + k["scale"]
            worst = max(worst, max(abs(a - b) for a, b in zip(vals, ref)))
    assert worst == 0.0, ("Luau numbers differ from the motion JSON", worst)
    return sizes


def manifest_luau(man):
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    return ("-- GENERATED by art/blender/hac_shopkeepers_v2.py from art/export/shopkeepers_v2/manifest.json. "
            "Do not edit by hand.\n"
            "-- M14 Part 5 (VA1): the hac-characters/1 manifest of ids `standard` and `premium` (for "
            "studio/ImportCharacters.luau).\n"
            "return [==[" + compact + "]==]\n")


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


# ------------------------------------------------------------------ converter + checks (plain Python OK)
def convert(build):
    base = K._load_rbx_tool()
    objects, _, V, T, N = base.read_obj(OBJ)
    by_name = {n: f for n, f in objects if f}
    want = {oname(c, p): (c, p) for c in CHARS for p in ORDER[c]}
    assert set(by_name) == set(want), set(by_name) ^ set(want)
    os.makedirs(RBX, exist_ok=True)
    for old in os.listdir(RBX):
        if old.endswith(".mesh"):
            os.remove(os.path.join(RBX, old))
    pal = {n: (i, h, e) for i, (n, h, e) in enumerate(K.PALETTE)}
    man = {
        "format": FORMAT, "set": SET, "generator": "%s + art/blender/hac_shopkeepers_v1.py + "
        "art/blender/hac_suburban_kit.py (both read-only) (Blender %s)" % (GEN, build["blender"]),
        "axes": "Roblox axes, studs: +Y up, front faces -Z (Blender +Y); origin of each character model = ground "
                "between the feet; vertices are in MODEL space (not recentred): every Part rests at the model origin, "
                "PivotOffset = pivot",
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
        "budget": CAPS, "motion": "shopkeepers_v2_motion.json",
        "scale_rule": "a piece with \"scaled\": true has scale keys: applied to that piece only, about its pivot, "
                      "after its rotation (Size and offset scaled together); never inherited. Star rests at scale 1 "
                      "(its mesh is built 1/16 size, hidden inside the gold egg) and grows to 16 in the glint.",
        "transparency_rule": "\"transparency\" > 0: suggested Part.Transparency (the Dome is glass; at 0 it hides "
                             "the gold egg at rest)",
        "palette": [{"name": n, "hex": "#" + h, "column": i, "emissive": e} for i, (n, h, e) in enumerate(K.PALETTE)],
        "characters": {},
    }
    total = 0
    for c in CHARS:
        cm = {"label": LABELS[c], "order": ORDER[c], "pieces": {}}
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        for p in ORDER[c]:
            on = oname(c, p)
            faces = by_name[on]
            cols = sorted({m for _, m in faces})
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None and int(T[ti][0] * K.COLS) == pal[mat][0], (on, mat)
            assert not any(pal[x][2] for x in cols), (on, "no emissive pieces in this set")
            verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
            path = os.path.join(RBX, on + ".mesh")
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == len(tris) == sum(len(x) - 2 for x, _ in faces), on
            assert K.signed_volume(path) > 0, (on, "inward winding")
            uvs, rf = K.read_mesh_uvs(path)
            assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {pal[x][0] for x in cols}, on
            lo, hi = info["bbox_min"], info["bbox_max"]
            if p != "Star":     # the hidden star is inside the egg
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
        cm["height"] = round(HI[1], 3)
        cm["tris"] = tot
        cm["bbox"] = [[round(x, 3) for x in LO], [round(x, 3) for x in HI]]
        cm["size"] = [round(h - l, 3) for l, h in zip(LO, HI)]
        man["characters"][c] = cm
        total += tot
    man["tris"] = total
    check_manifest_dict(man)
    write_text(MANIFEST, json.dumps(man, indent=1) + "\n")
    write_text(MANIFEST_LUAU, manifest_luau(man))
    return man


def check_manifest_dict(man):
    v1 = json.load(open(V1_MANIFEST, encoding="utf-8"))
    assert man["format"] == FORMAT and list(man["characters"]) == CHARS
    assert [p["name"] for p in man["palette"]] == [n for n, _, _ in K.PALETTE]
    for c, cm in man["characters"].items():
        lo, hi = cm["bbox"]
        assert cm["tris"] <= CAPS[c], (c, "tris", cm["tris"])
        assert len(cm["pieces"]) <= MAX_PIECES and list(cm["pieces"]) == ORDER[c], c
        assert lo[1] >= -0.02 and abs(cm["pieces"]["Body"]["bbox"][0][1]) < 0.03, (c, "ground contact", lo)
        assert abs(cm["height"] - v1["vendors"][c]["height"]) < 0.01, (c, "height differs from v1", cm["height"])
        assert max(abs(lo[0]), hi[0]) <= 1.8 and max(abs(lo[2]), hi[2]) <= 1.8, (c, "footprint", lo, hi)
        for p in ("Body", "Head", "ArmR", "ArmL"):
            assert cm["pieces"][p]["pivot"] == v1["vendors"][c]["pieces"][p]["pivot"], (c, p, "pivot differs from v1")
        for p, pc in cm["pieces"].items():
            assert pc["pivot"] == pivot_rbx(c, p) and pc["parent"] == PIECES[c][p][1], (c, p)
            assert pc["scaled"] == PIECES[c][p][2], (c, p)


def check():
    base = K._load_rbx_tool()
    man = json.load(open(MANIFEST, encoding="utf-8"))
    total = 0
    print("[shopkeepers_v2] --check (plain Python)")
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
            tot += o["tris"]
            print("  %-8s %-8s %4d tris  pivot %-26s parent %-8s%s" % (c, p, o["tris"], o["pivot"], o["parent"],
                  "  scaled" if o["scaled"] else ""))
        assert tot == cm["tris"]
        total += tot
        print("  %-8s total %d / %d tris, %d pieces, height %.3f (v1 %.3f), size %s" % (
            c, tot, CAPS[c], len(ORDER[c]), cm["height"],
            json.load(open(V1_MANIFEST, encoding="utf-8"))["vendors"][c]["height"], cm["size"]))
    assert total == man["tris"]
    check_manifest_dict(man)
    assert open(MANIFEST_LUAU, encoding="utf-8").read() == manifest_luau(man), "ShopkeepersV2Manifest.luau out of sync"
    m = json.load(open(MOTION_JSON, encoding="utf-8"))
    check_motion(m)
    sizes = check_motion_luau(m)
    print("  Luau: " + ", ".join("%s %d chars" % kv for kv in sizes.items()) +
          " (data files < %d); every key as written == the motion JSON" % LUAU_MAX_CHARS)
    for c in CHARS:
        for n in CLIP_NAMES:
            cl = m["characters"][c]["clips"][n]
            print("  %-8s %-6s %.2f s %s, %s" % (c, n, cl["duration"], "loop closes" if cl["loop"] else
                                                  "starts + ends at rest", "holds: " + ", ".join(
                "%s by %s %.2f-%.2f" % (h["piece"], h["by"], h["t0"], h["t1"]) for h in cl["holds"]) or "-"))
    # the game's pose formula (plain Python) == Blender's evaluated matrices, every frame of every clip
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
                vis = game_matrices(cm, clip, f / FPS, c)
                for p in ORDER[c]:
                    g = [vis[p][i][j] for i in range(3) for j in range(4)]
                    worst = max(worst, max(abs(a - b) for a, b in zip(g, mats[p])))
                frames += 1
    assert worst < 2e-3, ("game pose formula differs from Blender", worst)
    print("  pose formula == Blender matrices on %d frames x pieces (worst %.6f)" % (frames, worst))
    hw = max(check_holds(m["characters"][c], c) for c in CHARS)
    print("  held props stay on the hand (worst drift %.6f studs)" % hw)
    for c in CHARS:
        w = check_intrusion(c, m["characters"][c])
        top = max(w.items(), key=lambda kv: kv[1][0])
        print("  %-8s no prop enters the Body by more than %.2f studs in any frame (deepest %.3f: %s in %s at %.2f s)"
              % (c, INTRUDE_TOL, top[1][0], top[0][1], top[0][0], top[1][1]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    print("[shopkeepers_v2] check OK: standard %d / %d tris (%d pieces), premium %d / %d tris (%d pieces)" % (
        man["characters"]["standard"]["tris"], CAPS["standard"], len(ORDER["standard"]),
        man["characters"]["premium"]["tris"], CAPS["premium"], len(ORDER["premium"])))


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

    # -------------------------------------------------------------- standard: v1 body / head / right arm unchanged
    def std_arm_l(b):
        V1.arm(b, PIECES["standard"]["ArmL"][0], V1.hang(-1), "sk_pink", "sk_pink_deep", "skin", 0.5, 0.42,
               skin_fore="skin")

    def std_basket(b):
        """v1's basket (handle through the fist) with two of its three eggs; pivot = the left hand"""
        H = Vector(H_L_STD_BL)
        bx, by, top = BASKET_X, BASKET_Y, BASKET_TOP
        b.cyl((bx, by, top - 0.42), 0.34, 0.42, "shingle_honey", sides=8, r2=0.46)
        b.cyl((bx, by, top - 0.06), 0.48, 0.1, "porch_wood", sides=8)
        b.cyl((bx, by, top - 0.3), 0.42, 0.08, "porch_wood", sides=8, r2=0.43)
        for (ex, ey, col) in ((-0.17, 0.08, "flower_pink"), (0.0, -0.15, "glass_light")):
            V1.small_egg(b, (bx + ex, by + ey, top + 0.08), 0.17, col)
        pts = [Vector((bx, by - 0.44, top - 0.02)), Vector((bx, by - 0.36, top + 0.32)),
               Vector((bx + 0.06, by, H.z - 0.04)), Vector((bx, by + 0.36, top + 0.32)),
               Vector((bx, by + 0.44, top - 0.02))]
        for a, c in zip(pts, pts[1:]):
            V1.seg(b, a, c, 0.045, "porch_wood")

    def std_egg(b):
        V1.small_egg(b, tuple(EGG_BL), 0.17, "flower_yellow")

    # -------------------------------------------------------------- premium
    def prm_body(b):
        """v1 prem_body without the watch chain (the chain and watch are the Watch piece now)"""
        V1.legs_and_shoes(b, "pm_purple_dark", "eye")
        V1.torso(b, "pm_purple", "pm_purple")
        b.cyl((0, 0, 2.96), 0.46, 0.34, "trim_white", sides=10, r2=0.33)
        b.cyl((0, 0, 3.0), 0.22, 0.55, "pm_skin", sides=8)
        y_top, y_bot = front_y(3.0) + 0.02, front_y(2.15) + 0.02
        prof = [(-0.3, 3.0), (0.3, 3.0), (0.0, 2.15)]
        vs = b.prism_y(prof, y_bot - 0.03, y_bot + 0.05, "trim_white", Matrix.Translation((0, 0, 0)))
        for v in vs:
            v.co.y -= (v.co.z - 2.15) / 0.85 * (y_bot - y_top)
        for z in (1.35, 1.65, 1.95):
            b.ico((0, front_y(z) + 0.04, z), 0.07, "pm_gold", sub=1)
        for s in (-1, 1):
            b.cone((s * 0.18, front_y(1.1) + 0.02, 1.12), 0.14, 0.22, "pm_purple", sides=4, R=rot_xyz(x=180), rot=45)
            b.box((s * 0.36, front_y(1.55) + 0.03, 1.55), (0.26, 0.05, 0.05), "pm_gold_dark")
        yb = front_y(3.0) + 0.1
        for s in (-1, 1):
            b.cone((s * 0.28, yb, 3.08), 0.11, 0.2, "pm_gold", sides=4, R=rot_xyz(y=-s * 90), rot=45)
        b.box((0, yb + 0.02, 3.08), (0.09, 0.09, 0.09), "pm_gold_dark")

    def prm_head(b):
        """v1 prem_head without the top hat"""
        cx, cy, cz = HC
        b.sphere(HC, V1.HR, "pm_skin", u=8, vseg=6)
        b.ico((0, cy - 0.14, 4.32), 0.62, "pm_hair", sub=2, scale_=(1.1, 0.95, 0.85))
        for s in (-1, 1):
            b.box((s * 0.62, cy + 0.1, 4.12), (0.1, 0.22, 0.3), "pm_hair")
            b.ico((s * 0.17, cy + 0.6, 3.97), 0.12, "pm_hair", sub=1, scale_=(1.6, 0.7, 0.6), R=rot_xyz(y=s * 12))
            b.ico((s * 0.36, cy + 0.53, 4.04), 0.06, "pm_hair", sub=1)
            b.box((s * 0.22, cy + 0.6, 4.46), (0.2, 0.08, 0.05), "pm_hair", rot_xyz(y=s * 8))
        # v2: hair on the crown of the head, inside the top hat at rest (seen only when he tips the hat)
        b.ico((0.03, cy - 0.04, 4.66), 0.37, "pm_hair", sub=2, scale_=(1.0, 1.0, 0.75))
        V1.face(b, "pm_skin", "pm_skin", cheeks=False)
        V1.drop_head(b)

    def prm_top_hat(b):
        """v1's small top hat, tipped a little to his right; pivot = the middle of its base"""
        cy = HC[1]
        Rh = rot_xyz(y=8)
        base = Vector((0.03, cy - 0.04, 4.68))
        b.cyl(base, 0.6, 0.06, "pm_purple_dark", sides=10, R=Rh)
        b.cyl(base + Rh @ Vector((0, 0, 0.05)), 0.4, 0.5, "pm_purple_dark", sides=10, r2=0.43, R=Rh)
        b.cyl(base + Rh @ Vector((0, 0, 0.06)), 0.42, 0.11, "pm_gold", sides=10, R=Rh)
        V1.drop_head(b)

    def prm_arm_l(b):
        V1.arm(b, PIECES["premium"]["ArmL"][0], Vector(CUSHION_D).normalized(), "trim_white", "pm_purple", "pm_skin",
               0.95, 0.8)

    def prm_cushion(b):
        cx, cy, cz = CUSH_C_BL
        b.cbox(cx, cy, 0.68, 0.68, cz, cz + 0.12, "pm_velvet", c=0.14)
        b.cbox(cx, cy, 0.56, 0.56, cz + 0.12, cz + 0.2, "pm_velvet", c=0.12)
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.ico((cx + sx * 0.33, cy + sy * 0.33, cz + 0.02), 0.06, "pm_gold", sub=1)
                b.cone((cx + sx * 0.35, cy + sy * 0.35, cz - 0.16), 0.05, 0.16, "pm_gold", sides=4)

    def prm_gold_egg(b):
        cx, cy, ez = EGG_BASE_BL
        V1.small_egg(b, (cx, cy, ez + 0.27), 0.22, "pm_gold", under="pm_gold_dark")
        b.cyl((cx, cy, ez + 0.22), 0.235, 0.08, "pm_purple", sides=10)
        b.ico((cx, cy + 0.23, ez + 0.26), 0.05, "glass_light", sub=1)

    def prm_dome(b):
        """a small glass bell over the egg: gold foot ring, glass walls and shoulder, gold knob"""
        cx, cy, ez = EGG_BASE_BL
        prof = [(0.27, 0.0, "pm_gold"), (0.27, 0.05, "glass_light"), (0.255, 0.5, "glass_light"),
                (0.16, 0.6, "glass_light"), (0.07, 0.65, None)]           # (radius, height, colour of the band above)
        n = 10
        rings = [[b.bm.verts.new((cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n),
                                  ez + z)) for i in range(n)] for r, z, _ in prof]
        b._face(list(reversed(rings[0])), "pm_gold")                                   # foot (on the cushion)
        for k in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                b._face((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]), prof[k][2])
        apex = b.bm.verts.new((cx, cy, ez + 0.67))
        for i in range(n):
            b._face((rings[-1][i], rings[-1][(i + 1) % n], apex), "glass_light")
        b.ico((cx, cy, ez + 0.7), 0.075, "pm_gold", sub=1)

    def prm_star(b):
        """four-point glint star in the egg's front plane; built full size, then shrunk to STAR_REST about its
        pivot (hidden inside the gold egg at rest)"""
        c = Vector(GOLD_C_BL)
        for ang, ln, r in ((0, 0.3, 0.075), (90, 0.3, 0.075), (180, 0.3, 0.075), (270, 0.3, 0.075),
                           (45, 0.15, 0.045), (135, 0.15, 0.045), (225, 0.15, 0.045), (315, 0.15, 0.045)):
            R = Matrix.Rotation(math.radians(ang), 3, "Y") @ Matrix.Rotation(math.radians(90), 3, "Y")
            b.cone(c, r, ln, "pm_gold", sides=4, R=R)
            # fix 1c: a thin darker-gold rim, a flat slightly larger copy just behind the ray (reads on pale walls)
            for v in b.cone(c, r * 1.45, ln * 1.18, "pm_gold_dark", sides=4, R=R):
                v.co.y = c.y - 0.1 + (v.co.y - c.y) * 0.25
        b.ico(c, 0.09, "pm_glint", sub=1, scale_=(1, 0.6, 1))
        for v in b.bm.verts:
            v.co = c + (v.co - c) * STAR_REST

    def prm_watch(b):
        """the pocket watch on its gold chain; pivot = the chain's button (top vest button)"""
        A, W = Vector(ANCHOR_BL), Vector(WATCH_C_BL)
        top = W + Vector((0.0, 0.0, 0.11))
        mid_ = (A + top) / 2 + Vector((0.0, 0.03, -0.06))
        for a, c in ((A, mid_), (mid_, top)):
            V1.seg(b, a, c, 0.022, "pm_gold_dark", sides=4)
        b.ico(top, 0.035, "pm_gold", sub=1)                                                     # crown
        Rf = rot_xyz(x=-90)                                                                       # disc faces +Y
        b.cyl(W - Vector((0, 0.03, 0)), 0.1, 0.05, "pm_gold", sides=8, R=Rf)                      # case
        b.cyl(W + Vector((0, 0.02, 0)), 0.078, 0.012, "trim_white", sides=8, R=Rf)                # face
        b.box(W + Vector((0.02, 0.035, 0.02)), (0.012, 0.01, 0.05), "eye", rot_xyz(y=-40))      # hand

    BUILD = {
        "standard": {"Body": V1.std_body, "Head": V1.std_head, "ArmR": V1.std_arm_r, "ArmL": std_arm_l,
                     "Basket": std_basket, "Egg": std_egg},
        "premium": {"Body": prm_body, "Head": prm_head, "ArmR": V1.prem_arm_r, "ArmL": prm_arm_l,
                    "Cushion": prm_cushion, "GoldEgg": prm_gold_egg, "Dome": prm_dome, "Star": prm_star,
                    "TopHat": prm_top_hat, "Watch": prm_watch},
    }

    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_shopkeepers_v2"
        sc.render.fps = FPS
        obs = {}
        for c in CHARS:
            coll = bpy.data.collections.new("sk2_" + c)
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

    def build_v1_refs(mats):
        """the v1 figures (geometry only, for the line-up; nothing exported)"""
        for v in CHARS:
            coll = bpy.data.collections.new("v1ref_" + v)
            bpy.context.scene.collection.children.link(coll)
            for p in V1.ORDER:
                b = K.Builder("v1ref_%s_%s" % (v, p), V1.PIECES[p][0])
                V1.BUILD[v][p](b)
                b.finish(coll, mats)

    def stats(obs):
        bpy.context.view_layer.update()
        out = {}
        for c in CHARS:
            tot = 0
            for p in ORDER[c]:
                t = sum(len(f.vertices) - 2 for f in obs[c][p].data.polygons)
                tot += t
                print("[sk2] %-8s %-8s %5d tris" % (c, p, t))
            print("[sk2] %-8s total %d / %d tris" % (c, tot, CAPS[c]))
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
        vl.objects.active = obs["standard"]["Body"]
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
    EASE_TO_BL = V1.EASE_TO_BL
    BL_TO_EASE = V1.BL_TO_EASE
    channelbag_fcurves = V1.channelbag_fcurves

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
        """motion JSON content, READ BACK from the fcurves (the .blend is the source of truth)"""
        A = authored()
        out = {
            "version": 1, "format": MOTION_FORMAT,
            "source": "art/blender/hac_shopkeepers_v2.blend (generator %s)" % GEN, "fps": FPS, "units": "studs",
            "axes": "Roblox: +X right, +Y up, -Z front; model space of Assets.Characters.<id> (origin = ground "
                    "between the feet)",
            "pose": "local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz)) * CFrame.new(-pivot); "
                    "world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece] "
                    "(parts rest at the model origin)",
            "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)), each channel interpolated separately",
            "scale": "about the pivot, after the rotation, this piece only (not inherited); only pieces with "
                     "\"scaled\": true in the manifest (Star) have keys other than 1",
            "ease": "easing of the segment that starts at this key (Signature.luau / HatchSequence names)",
            "holds": "per clip: [t0, t1] windows in which `piece` is carried rigidly by `by` (baked keys every "
                     "0.05 s); for information, the keys already contain it",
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
                        frame = loc[0].keyframe_points[j].co[0]
                        kp = loc[0].keyframe_points[j]
                        ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
                        for fc in loc + rot + scl:
                            k2 = fc.keyframe_points[j]
                            assert abs(k2.co[0] - frame) < 1e-4 and BL_TO_EASE[(k2.interpolation, k2.easing)] == ease
                        lb = [fc.keyframe_points[j].co[1] for fc in loc]
                        rb = [fc.keyframe_points[j].co[1] for fc in rot]
                        sb = [fc.keyframe_points[j].co[1] for fc in scl]
                        keys.append(key(frame / FPS, [lb[0] - piv[0], lb[2] - piv[1], -lb[1] - piv[2]],
                                        [math.degrees(rb[0]), math.degrees(rb[2]), -math.degrees(rb[1])],
                                        [sb[0], sb[2], sb[1]], ease))
                    a_keys = A[c][clip][2][p]
                    assert len(a_keys) == len(keys), (c, clip, p)
                    for ka, kb in zip(a_keys, keys):
                        for f in ("pos", "rotDeg", "scale"):
                            assert max(abs(x - y) for x, y in zip(ka[f], kb[f])) < 2e-3, (c, clip, p, f, ka, kb)
                    tracks[p] = a_keys     # identical within float32 storage; the authored (rounded) values
                holds = A[c][clip][3]
                cm["clips"][clip] = {"duration": d, "loop": loop, "tracks": tracks,
                                     "holds": [{k: h[k] for k in ("piece", "by", "t0", "t1", "extra")} for h in holds]}
            out["characters"][c] = cm
        check_motion(out)
        return out

    def rbx_local(c, p, pos, rot, scl):
        piv = Vector(pivot_rbx(c, p))
        R = (Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y")
             @ Matrix.Rotation(math.radians(rot[2]), 4, "Z"))
        return Matrix.Translation(piv + Vector(pos)) @ R @ Matrix.Diagonal((*scl, 1.0)) @ Matrix.Translation(-piv)

    def verify(sc, obs, motion):
        """the game's pose formula on the exported keys == Blender's evaluated object matrices, every frame of every
        clip of both characters; writes the Blender matrices (Roblox space) for the plain-Python --check"""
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
                        rig = (world[par] if par else Matrix.Identity(4)) @ rbx_local(c, p, pos, rot, (1, 1, 1))
                        vis = (world[par] if par else Matrix.Identity(4)) @ rbx_local(c, p, pos, rot, scl)
                        world[p] = rig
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
        print("[sk2] motion: game pose formula matches Blender on every frame (worst %.6f)" % worst)
        with gzip.open(POSES, "wt", encoding="utf-8") as fh:
            json.dump(dump, fh, separators=(",", ":"))
        assign(obs, "idle")
        sc.frame_set(0)
        return worst

    # -------------------------------------------------------------- renders
    def glass_override(obs):
        """renders only: the Dome drawn as glass (the game sets Part.Transparency from the manifest)"""
        ob = obs["premium"]["Dome"]
        for i, m in enumerate(list(ob.data.materials)):
            g = m.copy()
            g.name = m.name + "_glass_render"
            bs = next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            bs.inputs["Alpha"].default_value = 1.0 - PIECES["premium"]["Dome"][3]
            for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
                try:
                    setattr(g, attr, val)
                except Exception:
                    pass
            for attr, val in (("use_transparency_overlap", False), ("use_backface_culling", True)):
                try:
                    setattr(g, attr, val)
                except Exception:
                    pass
            ob.data.materials[i] = g

    def render_scene(name, res, floor=(0.62, 0.64, 0.68), samples=24):
        sc = K.new_render_scene(name, res)
        fl = next(o for o in sc.collection.objects if o.name.startswith(name + "_floor"))
        fl.data.materials[0] = K.flat_material("va1_floor_%s" % name, floor)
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

    def cam_text(sc, co, text, half_w, half_h, size):
        cu = bpy.data.curves.new("cap", "FONT")
        cu.body = text
        cu.size = size
        cu.align_x, cu.align_y = "LEFT", "BOTTOM"
        ob = bpy.data.objects.new("cap", cu)
        ob.data.materials.append(K.flat_material("va1_caption", (0.08, 0.1, 0.16), emit=True))
        ob.visible_shadow = False
        ob.parent = co
        ob.location = (-half_w + 0.12, -half_h + 0.08, -3.0)
        sc.collection.objects.link(ob)

    def bar(sc, x0, x1, z, y=-1.8):
        me = bpy.data.meshes.new("bar")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(((x0 + x1) / 2, y, z), None, (x1 - x0, 0.02, 0.025)))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("va1_bar", (0.85, 0.15, 0.2), emit=True))
        ob = bpy.data.objects.new("bar", me)
        ob.visible_shadow = False
        sc.collection.objects.link(ob)

    def stitch(rows, path, delete=True):
        """rows of tiles (top row first) -> one PNG"""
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
        out = bpy.data.images.new("va1_grid", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return path

    TMP = os.path.join(SCRATCH, "tiles")

    def turnaround(obs, c, path):
        assign(obs, "idle")
        tiles = []
        for i, (az, lab) in enumerate(((0, "front"), (35, "three-quarter"), (90, "side (his/her right)"),
                                       (180, "back"))):
            sc = render_scene("va1_turn", (380, 560))
            place(sc, "sk2_" + c)
            sc.frame_set(0)
            co = K.persp_camera(sc, (0, 0, 2.6), 15.0, 6.0, az)
            co.data.type = "ORTHO"
            co.data.ortho_scale = 6.4
            cam_text(sc, co, "%s v2 rest: %s" % (c, lab), 6.4 * 380 / 560 / 2, 3.2, 0.2)
            p = os.path.join(TMP, "turn_%s_%d.png" % (c, i))
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        return stitch([tiles], path)

    def lineup(obs, path):
        assign(obs, "idle")
        sc = render_scene("va1_lineup", (1520, 900))
        # camera looks along -Y: world +X is on the image's LEFT
        xs = [("v1ref_standard", 4.8), ("sk2_standard", 1.6), ("v1ref_premium", -1.6), ("sk2_premium", -4.8)]
        for coll, x in xs:
            place(sc, coll, x)
        sc.frame_set(0)
        v1 = json.load(open(V1_MANIFEST, encoding="utf-8"))
        bar(sc, 0.2, 6.4, v1["vendors"]["standard"]["height"])
        bar(sc, -6.4, -0.2, v1["vendors"]["premium"]["height"])
        co = K.persp_camera(sc, (0.0, 0.0, 2.9), 60.0, 0.0, 0.0)
        co.data.type = "ORTHO"
        co.data.ortho_scale = 13.0
        cam_text(sc, co, "left to right: standard v1 | standard v2 | premium v1 | premium v2     red lines: v1 heights "
                 "(5.12 / 5.18)", 13.0 / 2, 13.0 * 900 / 1520 / 2, 0.26)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    # the key frame of every clip (the silhouette that must read at play distance)
    KEYF = {"standard": {"idle": 4.4, "greet": 0.54, "thanks": 0.62, "shrug": 0.6, "action": 2.0},
            "premium": {"idle": 4.4, "greet": 0.5, "thanks": 0.7, "shrug": 0.6, "action": 2.5}}

    def play_distance(obs, path_full, path_keys):
        """camera 40 studs from the figure, vertical FOV 70 (Roblox default), 1920 x 1080 frame (a desktop window);
        figures scaled to the game's 6.7 studs"""
        v1 = json.load(open(V1_MANIFEST, encoding="utf-8"))
        res = (1920, 1080)
        elev = 20.0
        out = []
        # full frame: both at rest, 4 studs apart
        assign(obs, "idle")
        sc = render_scene("va1_far", res, floor=(0.86, 0.9, 0.94), samples=32)
        for c, x in (("standard", 2.2), ("premium", -2.2)):
            place(sc, "sk2_" + c, x, s=6.7 / v1["vendors"][c]["height"])
        sc.frame_set(0)
        co = K.persp_camera(sc, (0, 0, 3.35), 40.0, elev, 0.0)
        co.data.sensor_fit = "VERTICAL"
        co.data.angle_y = math.radians(70)
        r = sc.render                     # the centre 1520 x 856 of the 1920 x 1080 frame (contract: <= 1520 wide)
        r.use_border = True
        r.use_crop_to_border = True
        r.border_min_x, r.border_max_x = 0.5 - 760 / 1920, 0.5 + 760 / 1920
        r.border_min_y, r.border_max_y = 0.5 - 428 / 1080, 0.5 + 428 / 1080
        K.do_render(sc, path_full)
        bpy.data.scenes.remove(sc)
        out.append(path_full)
        # key frames, cropped 1:1 from the same camera (no enlargement)
        rows = []
        tw, th = 200, 170
        for c in CHARS:
            row = []
            for clip, t in [("rest", 0.0)] + list(KEYF[c].items()):
                assign(obs, "idle" if clip == "rest" else clip, only=c)
                sc = render_scene("va1_fartile", res, floor=(0.86, 0.9, 0.94), samples=32)
                place(sc, "sk2_" + c, 0.0, s=6.7 / v1["vendors"][c]["height"])
                sc.frame_set(int(round(t * FPS)))
                co = K.persp_camera(sc, (0, 0, 3.35), 40.0, elev, 0.0)
                co.data.sensor_fit = "VERTICAL"
                co.data.angle_y = math.radians(70)
                r = sc.render
                r.use_border = True
                r.use_crop_to_border = True
                r.border_min_x, r.border_max_x = 0.5 - tw / 2 / res[0], 0.5 + tw / 2 / res[0]
                r.border_min_y, r.border_max_y = 0.5 - th / 2 / res[1], 0.5 + th / 2 / res[1]
                p = os.path.join(TMP, "far_%s_%s.png" % (c, clip))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                row.append(p)
            rows.append(row)
        assign(obs, "idle")
        stitch(rows, path_keys)
        out.append(path_keys)
        return out

    def strip(obs, c, clip, path, n=8):
        d = authored()[c][clip][0]
        times = [round(d * i / (n - 1), 2) for i in range(n)]
        if c in KEYF and clip in KEYF[c]:
            times[min(range(1, n - 1), key=lambda i: abs(times[i] - KEYF[c][clip]))] = KEYF[c][clip]
        assign(obs, clip, only=c)
        rows = []
        for az, lab in ((22, "3/4"), (90, "side")):
            row = []
            for i, t in enumerate(times):
                sc = render_scene("va1_strip", (190, 280), floor=(0.86, 0.9, 0.94), samples=16)
                place(sc, "sk2_" + c)
                sc.frame_set(int(round(t * FPS)))
                co = K.persp_camera(sc, (0.0, 0.0, 2.75), 40.0, 8.0, az)
                co.data.type = "ORTHO"
                co.data.ortho_scale = 6.6
                cam_text(sc, co, "%s %s %.2fs %s" % (c, clip, t, lab), 6.6 * 190 / 280 / 2, 3.3, 0.21)
                p = os.path.join(TMP, "strip_%s_%s_%d_%d.png" % (c, clip, az, i))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                row.append(p)
            rows.append(row)
        assign(obs, "idle")
        return stitch(rows, path)

    CLOSE = [   # (char, clip, t, target (Blender), ortho, az, what)
        ("standard", "action", 0.3, (-0.8, 0.5, 2.0), 3.2, 90, "basket out, clear of the skirt (side)"),
        ("standard", "action", 0.6, (-0.2, 0.8, 2.4), 3.2, 80, "basket up, clear of the bib (side)"),
        ("standard", "action", 1.0, (0.0, 1.1, 2.6), 2.6, 22, "takes the egg"),
        ("standard", "action", 2.0, (0.8, 0.3, 3.8), 2.6, 22, "egg at her ear"),
        ("standard", "action", 3.3, (0.0, 1.1, 2.6), 2.6, 22, "egg back in the basket"),
        ("standard", "thanks", 0.4, (0.0, 0.9, 2.9), 2.6, 60, "clap 1"),
        ("standard", "thanks", 0.62, (0.0, 0.0, 2.8), 4.2, 0, "arms open between the claps"),
        ("premium", "idle", 3.4, (0.15, 0.8, 2.6), 2.4, 30, "watch raised, he looks at it"),
        ("premium", "idle", 4.4, (0.1, 0.4, 3.2), 3.0, 15, "looks out along the street"),
        ("premium", "thanks", 0.4, (0.7, 0.0, 4.2), 2.6, 20, "takes the brim"),
        ("premium", "thanks", 0.7, (0.6, 0.0, 4.3), 2.6, 20, "hat tipped"),
        ("premium", "action", 0.9, (0.1, 0.8, 2.9), 2.6, 25, "takes the dome"),
        ("premium", "action", 2.0, (0.4, 0.6, 3.3), 3.2, 25, "dome lifted, egg up and turning"),
        ("premium", "action", 2.5, (0.25, 0.8, 2.8), 2.6, 10, "star glints against the vest"),
        ("premium", "action", 3.5, (0.0, 0.9, 2.9), 2.4, 25, "dome back on, egg settled"),
    ]

    def closeups(obs, path):
        tiles = []
        for c, clip, t, tgt, orth, az, what in CLOSE:
            assign(obs, clip, only=c)
            sc = render_scene("va1_close", (300, 300), floor=(0.86, 0.9, 0.94), samples=24)
            place(sc, "sk2_" + c)
            sc.frame_set(int(round(t * FPS)))
            co = K.persp_camera(sc, tgt, 30.0, 10.0, az)
            co.data.type = "ORTHO"
            co.data.ortho_scale = orth
            cam_text(sc, co, "%s %s %.2fs: %s" % (c, clip, t, what), orth / 2, orth / 2, orth * 0.035)
            p = os.path.join(TMP, "close_%d.png" % len(tiles))
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        assign(obs, "idle")
        return stitch([tiles[i:i + 5] for i in range(0, len(tiles), 5)], path)

    def counter_box(sc, top, y0, y1, w=8.0):
        me = bpy.data.meshes.new("counter")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((0, (y0 + y1) / 2, top / 2), None, (w, y1 - y0, top)))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("va1_counter", (0.62, 0.38, 0.18)))
        sc.collection.objects.link(bpy.data.objects.new("counter", me))
        me2 = bpy.data.meshes.new("wall")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((0, -1.6, 4.0), None, (10.0, 0.2, 8.0)))
        bm.to_mesh(me2)
        bm.free()
        me2.materials.append(K.flat_material("va1_wall", (0.93, 0.86, 0.72)))
        sc.collection.objects.link(bpy.data.objects.new("wall", me2))

    def counter_sheet(obs, path):
        """premium action behind a plain counter (top at 0.45 of his 6.7-stud game height, in front of him) and a
        cream wall behind him, camera 40 studs away, vertical FOV 70, looking down 20 (top row) and 27 (bottom row)
        degrees; 1:1 crops of a 1920 x 1080 frame; columns: rest, dome up 1.6 s, egg up and turning 2.0 s, star 2.5 s,
        egg turning on 2.9 s"""
        f = 6.7 / json.load(open(V1_MANIFEST, encoding="utf-8"))["vendors"]["premium"]["height"]
        res, tw, th = (1920, 1080), 220, 190
        rows = []
        assign(obs, "action", only="premium")
        for elev in (20.0, 27.0):
            row = []
            for t in (0.0, 1.6, 2.0, 2.5, 2.9):
                sc = render_scene("va1_counter", res, floor=(0.86, 0.9, 0.94), samples=32)
                place(sc, "sk2_premium", 0.0, s=f)
                counter_box(sc, 0.45 * 6.7, 1.6, 2.8)
                sc.frame_set(int(round(t * FPS)))
                co = K.persp_camera(sc, (0, 0, 3.35), 40.0, elev, 0.0)
                co.data.sensor_fit = "VERTICAL"
                co.data.angle_y = math.radians(70)
                r = sc.render
                r.use_border = True
                r.use_crop_to_border = True
                r.border_min_x, r.border_max_x = 0.5 - tw / 2 / res[0], 0.5 + tw / 2 / res[0]
                r.border_min_y, r.border_max_y = 0.5 - th / 2 / res[1], 0.5 + th / 2 / res[1]
                p = os.path.join(TMP, "counter_%d_%d.png" % (elev, len(row)))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                row.append(p)
            rows.append(row)
        assign(obs, "idle")
        stitch(rows, path)
        # the 2.0 s and 2.5 s columns enlarged 3x (nearest neighbour) for reading the details
        import numpy as np
        img = bpy.data.images.load(path, check_existing=False)
        a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        a = a.reshape(img.size[1], img.size[0], 4).repeat(3, axis=0).repeat(3, axis=1)
        a = a[:, 2 * tw * 3:4 * tw * 3]                # columns 2.0 s and 2.5 s only (fits 1520 px)
        out = bpy.data.images.new("va1_x3", a.shape[1], a.shape[0], alpha=False)
        out.pixels.foreach_set(a.ravel())
        out.filepath_raw = path.replace(".png", "_hover_star_x3.png")
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        bpy.data.images.remove(img)
        return path

    def renders(obs, mats, which="all"):
        os.makedirs(EVID, exist_ok=True)
        os.makedirs(TMP, exist_ok=True)
        glass_override(obs)
        out = []
        if which in ("all",):
            build_v1_refs(mats)
            for c in CHARS:
                out.append(turnaround(obs, c, os.path.join(EVID, "VA1_turnaround_%s_rest.png" % c)))
            out.append(lineup(obs, os.path.join(EVID, "VA1_lineup_v1_beside_v2_front.png")))
            out += play_distance(obs, os.path.join(EVID, "VA1_play_distance_40studs_fov70_rest.png"),
                                 os.path.join(EVID, "VA1_play_distance_40studs_fov70_keyframes.png"))
        if which in ("all", "counter"):
            out.append(counter_sheet(obs, os.path.join(EVID, "VA1_counter_40studs_premium_action.png")))
        if which == "counter":
            out.append(strip(obs, "premium", "action", os.path.join(EVID, "VA1_strip_premium_action.png")))
            return out
        out.append(closeups(obs, os.path.join(EVID, "VA1_closeups_props_in_hand.png")))
        if which == "close":
            return out
        for c in CHARS:
            for clip in CLIP_NAMES:
                out.append(strip(obs, c, clip, os.path.join(EVID, "VA1_strip_%s_%s.png" % (c, clip))))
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
            print("[sk2] reach %-8s %-6s %s t=%.2f |target - shoulder| = %.3f (hand at 1.16)" % r)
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
            check()
        result["renders"] = renders(obs, mats, "all" if mode in ("all", "look") else mode)
        if mode == "all":
            save_blend(sc)
        return result


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        authored()
        RESULT = main(_argv[0] if _argv else "stats")
        print("[sk2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--intrude" in sys.argv:      # the intrusion scan on the authored clips (before a Blender run)
            A = authored()
            for c in CHARS:
                cm = {"pieces": piece_table(c), "clips": {n: {"duration": A[c][n][0], "tracks": A[c][n][2]}
                                                          for n in CLIP_NAMES}}
                w = check_intrusion(c, cm, tol=99)
                for k, v in sorted(w.items()):
                    if v[0] > 0.0:
                        print("%-8s %-6s %-8s deepest %.3f at %.2f s" % (c, k[0], k[1], v[0], v[1]))
        elif "--clips" in sys.argv:
            A = authored()
            for r in REACH:
                print("reach %-8s %-6s %s t=%.2f |target - shoulder| = %.3f" % r)
            for c in CHARS:
                for n in CLIP_NAMES:
                    d, loop, tr, holds = A[c][n]
                    print(c, n, d, loop, {p: len(k) for p, k in tr.items()}, holds)
        else:
            print(__doc__)
