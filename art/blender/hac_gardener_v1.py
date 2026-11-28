"""Hatch a City - Garden Stall gardener v1 (M14 Part 5, worker VA2): the NEW character "garden" for the Garden Stall.
Short and sturdy, a wide straw sun hat, leaf-green overalls over a cream shirt with rolled sleeves, a blue watering
can in her right hand, a clay pot with a sprout standing on the stall counter in front of her.
Contract: docs/M14_PART5_CONTRACT.md (section 4 row `garden`, section 5 "Art"). Brief: docs/m14/briefs/VA_character_art_brief.md.
Report: docs/m14/VA2_gardener.md. NOT imported into Studio by its author.

House style and pipeline from art/blender/hac_shopkeepers_v1.py (M12 B35), imported READ-ONLY: its palette columns
(suburban 0..38 + shopkeeper 39..52) are reused unchanged and the gardener's 10 colours are appended (53..62); its
Standard figure is rebuilt in memory for the line-up render only (nothing of shopkeepers_v1 is written).

Pieces (one object = one .mesh, vertices in MODEL space; origin = ground between the feet, front = Blender +Y =
Roblox -Z, 1 unit = 1 stud; every piece's object origin sits on its pivot):
  Body    boots, overalls, shirt, bib, straps, neckerchief      pivot ground          parent -
  Head    head, hair, pigtails, face                            pivot neck            parent Body   (the game turns it)
  Hat     wide straw sun hat with a leaf band and a bloom       pivot hat base        parent Head
  ArmR    right arm (rolled sleeve), thumb on top of the fist  pivot right shoulder  parent Body   (held forward)
  Can     watering can (rear handle in the right fist)          pivot right hand      parent ArmR
  ArmL    left arm (rolled sleeve), hangs                       pivot left shoulder   parent Body
  Pot     clay pot with soil, stands on the stall counter       pivot pot base        parent -      (never keyed)
  Sprout  stem, two leaves, a bud            SCALED             pivot soil centre     parent Pot
  Flower  a tiny bloom hidden inside the bud at rest, SCALED    pivot bud centre      parent Pot
  Drops   three water drops hidden inside the pot at rest       pivot drop rest       parent Pot
Scaled pieces (Sprout, Flower) have no children; scale is about the pivot, after the rotation.

Clips (Roblox axes; key = {t, pos, rotDeg, scale, ease}; every one-shot starts and ends in the rest pose):
  idle 7.0 s loop (breathing, the fidget once: wipes her brow under the hat brim), greet 1.2 s (lifts her hat),
  thanks 1.3 s (thumbs-up with the can arm), shrug 1.5 s (both arms out, head tilt, cheerful), action 4.6 s
  (waters the sprout: the can tips, two passes of drops fall, the sprout perks up, a small flower opens, it settles back).

Run HEADLESS only (one job at a time; the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_gardener_v1.py -- <mode>
Modes: stats  build + triangle stats only
       all    build, export OBJ / FBX, .mesh v2.00 + manifest, author + verify clips, motion json, Luau modules,
              plain-Python check, renders, save the .blend
       look   build + clips + renders only (nothing exported)
Plain Python 3:
  python art/blender/hac_gardener_v1.py --check
"""
import os, sys, json, math, struct, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only, re-pointed below (never edited)
import hac_shopkeepers_v1 as V1       # noqa: E402  read-only: palette columns 39..52 and the v1 Standard for the line-up

SET = "gardener_v1"
GEN = "art/blender/hac_gardener_v1.py"
CHAR = "garden"
CHARS = [CHAR]
LABEL = "Garden Stall"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "VA2")
SCRATCH = os.path.join(PROJ, "VA2_scratch")
BLEND = os.path.join(HERE, "hac_gardener_v1.blend")
MANIFEST = os.path.join(EXPORT, "manifest.json")
MOTION_JSON = os.path.join(EXPORT, "gardener_motion.json")
LUAU = os.path.join(EXPORT, "luau")
MOTION_LUAU = os.path.join(LUAU, "GardenerMotionData.luau")
MANIFEST_LUAU = os.path.join(LUAU, "GardenerManifest.luau")
OBJ = os.path.join(EXPORT, "obj", "gardener_v1.obj")
FBX = os.path.join(EXPORT, "fbx", "gardener_v1.fbx")
RBX = os.path.join(EXPORT, "rbxmesh")
PALETTE_FILE = "hac_gardener_palette.png"
MESH_PREFIX = "rbxasset://HAC/gardener_v1/"
FORMAT = "hac-characters/1"
MOTION_FORMAT = "hac-characters-motion/1"
BUDGET = 2100
MAX_PIECES = 10
V1_HEIGHT = 5.12                       # the v1 Standard's model height (shopkeepers_v1 manifest)
HEIGHT = (V1_HEIGHT * 0.9, V1_HEIGHT)  # contract: as tall as v1, or up to 10 % shorter
GAME_HEIGHT = 6.7                      # Vendors.luau T.HEIGHT: the egg vendors and Santa are shown this tall
# Fix round 1 (director's ruling R after review RC2): she stands IN THE OPEN in front of her stall, facing the street;
# "short and sturdy": the game shows her 10 % shorter than the others (a character choice; contract: up to 10 %).
GARDEN_GAME_HEIGHT = round(0.9 * GAME_HEIGHT, 3)
# The clay pot keeps its place relative to her feet (her clips stay valid) and stands on its own small wooden plant
# stand (part of the Pot mesh) whose three feet stand on her ground plane (model y 0). Blender coordinates.
POT_BASE = (0.3855, 1.7194, 1.9584)    # = Roblox model (0.3855, 1.9584, -1.7194)
POT_H = 0.32
STAND_TOP = 0.1                        # the stand's top board under the pot

# ------------------------------------------------------------------ palette: v1 columns 0..52 + gardener columns
GARDEN_COLOURS = [
    ("gd_leaf", "5FAE4B", False),        # overalls, hat band, hair ties, leaves
    ("gd_leaf_dark", "3C7E37", False),   # neckerchief, seams, pocket, rolled hems
    ("gd_straw", "EBCB7E", False),       # straw sun hat
    ("gd_skin", "A86B47", False),        # skin (a third skin tone in the family)
    ("gd_nose", "8E5537", False),        # nose
    ("gd_cheek", "D07A64", False),       # cheeks
    ("gd_clay", "CC6E43", False),        # clay pot
    ("gd_clay_dark", "A3522F", False),   # pot rim band
    ("gd_can", "4E9FD8", False),         # watering can
    ("gd_can_dark", "2F73A8", False),    # can top, spout rose
    ("gd_water", "3FA9F5", False),       # water drops (fix round 1: bright blue, they must read at 40 studs)
]
assert len(K.PALETTE) == 53 and K.PALETTE[52][0] == "pm_hair", "shopkeepers_v1 palette changed"
K.PALETTE = list(K.PALETTE) + GARDEN_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS == 64
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9

# ------------------------------------------------------------------ layout (Blender design studs)
SHX, SHZ = 0.86, 2.78        # shoulders
NECK = 2.98
HC = (0.0, 0.04, 3.86)       # head centre
HR = 0.68
ARM_OUT = 14.0
ARM_LEN = 1.16               # shoulder -> hand centre (as v1)
D_R = (0.2, 0.85, -0.42)     # right arm at rest: held forward-down, the can in front of her above the counter
HAT_TILT = 12.0              # the hat sits tipped back (front up) so the face shows from a street camera
HAT_BASE = (0.0, -0.02, 4.12)

ORDER = ["Body", "Head", "Hat", "ArmR", "Can", "ArmL", "Pot", "Sprout", "Flower", "Drops"]
PARENT = {"Body": None, "Head": "Body", "Hat": "Head", "ArmR": "Body", "Can": "ArmR", "ArmL": "Body",
          "Pot": None, "Sprout": "Pot", "Flower": "Pot", "Drops": "Pot"}
SCALED = {"Sprout", "Flower", "Drops"}
HIDDEN_AT_REST = {"Flower": "inside the bud on top of the sprout (opens by its scale keys)",
                  "Drops": "inside the closed pot, below the soil (fall, scaled up, only during action)"}
assert len(ORDER) <= MAX_PIECES and all(PARENT[n] is None or ORDER.index(PARENT[n]) < ORDER.index(n) for n in ORDER)
assert not any(PARENT[n] in SCALED for n in ORDER), "a scaled piece must not have children"
PIECES = {}                  # name -> (pivot Blender, parent); filled by layout()
LAY = {}                     # measured height, fit scale, counter, points (filled by layout())


def oname(p):
    return "gd_%s_%s" % (CHAR, p)


# ------------------------------------------------------------------ axes (as hac_shopkeepers_v1)
def rbx_to_bl_pos(p):
    return (p[0], -p[2], p[1])


def bl_to_rbx_pos(b):
    return [b[0], b[2], -b[1]]


def rbx_to_bl_rot(r):
    return (math.radians(r[0]), math.radians(-r[2]), math.radians(r[1]))


def bl_to_rbx_rot(b):
    return [math.degrees(b[0]), math.degrees(b[2]), -math.degrees(b[1])]


def rbx_to_bl_scale(s):
    return (s[0], s[2], s[1])


def bl_to_rbx_scale(s):
    return [s[0], s[2], s[1]]


def norm3(v):
    l = math.sqrt(sum(x * x for x in v))
    return [x / l for x in v]


def add3(a, b, k=1.0):
    return [a[i] + b[i] * k for i in range(3)]


def layout(H):
    """everything that depends on the measured model height H (the game shows her GARDEN_GAME_HEIGHT tall:
    f = GARDEN_GAME_HEIGHT / H)"""
    f = GARDEN_GAME_HEIGHT / H
    pb = POT_BASE                                                   # pot base centre (Blender), on the stand top
    ct = pb[2]
    dr = norm3(D_R)
    hand_r = add3((SHX, 0.0, SHZ), dr, ARM_LEN)
    a = math.radians(ARM_OUT)
    hand_l = add3((-SHX, 0.0, SHZ), (-math.sin(a), 0.0, -math.cos(a)), ARM_LEN)
    can_c = add3(hand_r, (0.0, 0.31, 0.0))
    sp_dir = (0.0, math.cos(math.radians(35)), math.sin(math.radians(35)))
    sp0 = add3(can_c, (0.0, 0.17, -0.08))
    tip = add3(sp0, sp_dir, 0.46 + 0.06)
    tilt = math.radians(HAT_TILT)
    def hat_pt(x, y, z):   # a point in the hat's tilted frame -> Blender
        return (HAT_BASE[0] + x, HAT_BASE[1] + y * math.cos(tilt) - z * math.sin(tilt),
                HAT_BASE[2] + y * math.sin(tilt) + z * math.cos(tilt))
    LAY.clear()
    LAY.update({
        "H": H, "f": f, "ct": ct, "pot_base": pb, "hand_r": hand_r, "hand_l": hand_l, "can_c": can_c,
        "sp0": sp0, "sp_dir": sp_dir, "tip": tip, "hat_pt": hat_pt,
        "soil": (pb[0], pb[1], pb[2] + 0.32), "bud": (pb[0], pb[1] + 0.01, pb[2] + 0.32 + 0.32),
        "drops": (pb[0], pb[1], pb[2] + 0.07),
    })
    PIECES.clear()
    PIECES.update({
        "Body": ((0.0, 0.0, 0.0), None), "Head": ((0.0, 0.0, NECK), "Body"), "Hat": (HAT_BASE, "Head"),
        "ArmR": ((SHX, 0.0, SHZ), "Body"), "Can": (tuple(hand_r), "ArmR"), "ArmL": ((-SHX, 0.0, SHZ), "Body"),
        "Pot": (pb, None), "Sprout": (LAY["soil"], "Pot"), "Flower": (LAY["bud"], "Pot"), "Drops": (LAY["drops"], "Pot"),
    })
    assert list(PIECES) == ORDER and all(PIECES[p][1] == PARENT[p] for p in ORDER)
    return LAY


def pivot_rbx(name):
    return [round(v, 4) + 0.0 for v in bl_to_rbx_pos(PIECES[name][0])]


def rpt(p):
    """a Blender rest point -> Roblox model space"""
    return bl_to_rbx_pos(p)


# ------------------------------------------------------------------ 4x4 maths (Roblox axes, plain Python)
def mmul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def mT(v):
    return [[1, 0, 0, v[0]], [0, 1, 0, v[1]], [0, 0, 1, v[2]], [0, 0, 0, 1]]


def mS(s):
    return [[s[0], 0, 0, 0], [0, s[1], 0, 0], [0, 0, s[2], 0], [0, 0, 0, 1]]


def mR(rot):
    """CFrame.Angles(rad(x), rad(y), rad(z)) = Rx * Ry * Rz"""
    a, b, c = (math.radians(x) for x in rot)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    Rx = [[1, 0, 0, 0], [0, ca, -sa, 0], [0, sa, ca, 0], [0, 0, 0, 1]]
    Ry = [[cb, 0, sb, 0], [0, 1, 0, 0], [-sb, 0, cb, 0], [0, 0, 0, 1]]
    Rz = [[cc, -sc, 0, 0], [sc, cc, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    return mmul(mmul(Rx, Ry), Rz)


def minv_rigid(M):
    R = [[M[j][i] for j in range(3)] for i in range(3)]
    t = [-sum(R[i][k] * M[k][3] for k in range(3)) for i in range(3)]
    return [R[0] + [t[0]], R[1] + [t[1]], R[2] + [t[2]], [0, 0, 0, 1]]


def mapply(M, p):
    return [sum(M[i][k] * p[k] for k in range(3)) + M[i][3] for i in range(3)]


def euler_of(M):
    """rotation part -> (rx, ry, rz) degrees with M = Rx * Ry * Rz"""
    b = math.asin(max(-1.0, min(1.0, M[0][2])))
    a = math.atan2(-M[1][2], M[2][2])
    c = math.atan2(-M[0][1], M[0][0])
    return [math.degrees(a), math.degrees(b), math.degrees(c)]


def local_m(piv, pos, rot, scl=(1, 1, 1)):
    return mmul(mmul(mmul(mT(add3(piv, pos)), mR(rot)), mS(scl)), mT([-x for x in piv]))


def pose_world(pieces, poses):
    """pieces: {name: (pivot rbx, parent)} in ORDER; poses: {name: (pos, rot, scale)} (missing = rest)"""
    world = {}
    for p in ORDER:
        piv, par = pieces[p]
        pos, rot, scl = poses.get(p, ((0, 0, 0), (0, 0, 0), (1, 1, 1)))
        L = local_m(piv, pos, rot, scl)
        world[p] = mmul(world[par], L) if par else L
    return world


def nelder_mead(fn, x0, step=8.0, iters=600, tol=1e-10):
    n = len(x0)
    pts = [list(x0)] + [[x0[j] + (step if j == i else 0) for j in range(n)] for i in range(n)]
    vals = [fn(p) for p in pts]
    for _ in range(iters):
        order = sorted(range(n + 1), key=lambda i: vals[i])
        pts, vals = [pts[i] for i in order], [vals[i] for i in order]
        if vals[-1] - vals[0] < tol:
            break
        c = [sum(pts[i][j] for i in range(n)) / n for j in range(n)]
        xr = [c[j] + (c[j] - pts[-1][j]) for j in range(n)]
        fr = fn(xr)
        if fr < vals[0]:
            xe = [c[j] + 2 * (c[j] - pts[-1][j]) for j in range(n)]
            fe = fn(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = [c[j] + 0.5 * (pts[-1][j] - c[j]) for j in range(n)]
            fc = fn(xc)
            if fc < vals[-1]:
                pts[-1], vals[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    pts[i] = [pts[0][j] + 0.5 * (pts[i][j] - pts[0][j]) for j in range(n)]
                    vals[i] = fn(pts[i])
    i = min(range(n + 1), key=lambda i: vals[i])
    return pts[i], vals[i]


# ------------------------------------------------------------------ clips (authored in Roblox axes)
# Signs (CFrame.Angles about the joint): Body / Head rx < 0 lean the top forward (-Z); Head rz > 0 tilts the top to
# her left (-X); a hanging arm swings forward with rx > 0; ArmL rz < 0 raises it out to her left side.
FPS = 100
EASES = ("linear", "constant", "sine_in", "sine_out", "sine_inout", "quad_in", "quad_out", "quad_inout",
         "cubic_out", "back_out")
LIMITS = {"idle": (6.0, 8.0), "greet": (1.0, 1.4), "thanks": (0.5, 1.4), "shrug": (0.5, 1.6), "action": (3.0, 5.0)}
CLIP_NAMES = ("idle", "greet", "thanks", "shrug", "action")
DROP_OFFS = ((0.0, 0.0, 0.0), (0.085, 0.03, 0.03), (-0.075, -0.05, 0.06))   # Blender, from the drops' pivot
DROP_SCALE = 2.6
LOOPS = {"idle"}


def key(t, pos=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), ease="sine_inout"):
    assert ease in EASES, ease
    t = round(t, 2)
    r = lambda v, n: [round(float(x), n) + 0.0 for x in v]
    return {"t": t, "pos": r(pos, 4), "rotDeg": r(rot, 3), "scale": r(scale, 4), "ease": ease}


def sample(keys, t):
    """pos, rot, scale at t (each channel eased by the segment's start key; clamps outside the keys)"""
    if t <= keys[0]["t"]:
        k = keys[0]
        return k["pos"], k["rotDeg"], k["scale"]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            e = V1.ease_fn(a["ease"], (t - a["t"]) / (b["t"] - a["t"]))
            return tuple([a[f][i] + (b[f][i] - a[f][i]) * e for i in range(3)] for f in ("pos", "rotDeg", "scale"))
    k = keys[-1]
    return k["pos"], k["rotDeg"], k["scale"]


def rbx_pieces():
    return {p: (pivot_rbx(p), PIECES[p][1]) for p in ORDER}


def poses_at(tracks, t):
    return {p: sample(k, t) for p, k in tracks.items()}


def hand_l_world(world):
    return mapply(world["ArmL"], rpt(LAY["hand_l"]))


def solve_hand(piece, target, body=(0, 0, 0), head=(0, 0, 0), x0=(0.0, 0.0, 0.0), free=(0, 2)):
    """rotation of an arm (only the `free` channels move, the others keep x0) whose hand centre comes closest to
    `target` (Roblox model space)"""
    P = rbx_pieces()
    hand = rpt(LAY["hand_l"] if piece == "ArmL" else LAY["hand_r"])
    def rot_of(x):
        r = list(x0)
        for i, j in enumerate(free):
            r[j] = x[i]
        return r
    def miss(x):
        w = pose_world(P, {"Body": ((0, 0, 0), body, (1, 1, 1)), "Head": ((0, 0, 0), head, (1, 1, 1)),
                           piece: ((0, 0, 0), rot_of(x), (1, 1, 1))})
        h = mapply(w[piece], hand)
        return sum((h[i] - target[i]) ** 2 for i in range(3))
    x, v = nelder_mead(lambda x: miss(x) + 1e-7 * sum(v * v for v in x), [x0[j] for j in free])
    return [round(a, 2) for a in rot_of(x)], math.sqrt(miss(x))


def solve_dir(piece, d, body=(0, 0, 0), x0=(0.0, 0.0, 0.0), free=(0, 2)):
    """an arm pointing along the (model space) direction d"""
    piv = pivot_rbx(piece)
    return solve_hand(piece, add3(piv, norm3(d), ARM_LEN), body=body, x0=x0, free=free)


def can_comp(arm_rot, body_rot=(0, 0, 0), tilt=0.0, yaw=0.0):
    """Can local rotation that keeps the can level in the model frame, turned by `yaw` about the vertical (> 0 turns
    the spout to her left) and tipped by `tilt` about its own side axis (< 0 pours)"""
    R = mmul(mR(body_rot), mR(arm_rot))
    return [round(a, 3) for a in euler_of(mmul(minv_rigid(R), mmul(mR((0, yaw, 0)), mR((tilt, 0, 0)))))]


def tip_world(body_rot, arm_rot, tilt, yaw):
    P = rbx_pieces()
    w = pose_world(P, {"Body": ((0, 0, 0), body_rot, (1, 1, 1)), "ArmR": ((0, 0, 0), arm_rot, (1, 1, 1)),
                       "Can": ((0, 0, 0), can_comp(arm_rot, body_rot, tilt, yaw), (1, 1, 1))})
    return mapply(w["Can"], rpt(LAY["tip"]))


def solve_pour(target, body_rot, tilt, x0=(4.0, 0.0, 0.0, 50.0)):
    """ArmR (rx, ry, rz) kept near rest + the can's yaw, so the spout's rose sits at `target`"""
    def fn(x):
        t = tip_world(body_rot, x[:3], tilt, x[3])
        return sum((t[i] - target[i]) ** 2 for i in range(3)) + 3e-6 * sum(v * v for v in x[:3])
    x, v = nelder_mead(fn, list(x0))
    t = tip_world(body_rot, x[:3], tilt, x[3])
    return [round(a, 2) for a in x], math.sqrt(sum((t[i] - target[i]) ** 2 for i in range(3)))


def rest_track(d):
    return [key(0.0), key(d)]


def complete(d, tracks):
    for p in ORDER:
        tracks.setdefault(p, rest_track(d))
    return {p: tracks[p] for p in ORDER}


def can_track(arm_keys, body_keys=None, tilts=None):
    """Can keys at the ArmR key times: level-keeping counter-rotation (+ optional pour tilt per time)"""
    out = []
    for k in arm_keys:
        b = sample(body_keys, k["t"])[1] if body_keys else (0, 0, 0)
        tl, yw = (tilts or {}).get(k["t"], (0.0, 0.0))
        out.append(key(k["t"], rot=can_comp(k["rotDeg"], b, tl, yw), ease=k["ease"]))
    return out


SOLVED = {}


def clip_idle():
    d = 7.0
    # the fidget: left hand up to the brow under the hat brim, two small wipes, back down
    head_w = (-4, 0, 10)
    tgt = add3(mapply(pose_world(rbx_pieces(), {"Head": ((0, 0, 0), head_w, (1, 1, 1))})["Head"],
                      rpt((-0.5, 0.42, 3.96))), (-0.2, -0.04, -0.16))
    wipe, miss = solve_hand("ArmL", tgt, head=head_w, x0=(120.0, 0.0, -20.0))
    SOLVED["idle_wipe"] = {"armL": wipe, "miss": round(miss, 3)}
    w1 = [wipe[0] + 7, wipe[1], wipe[2] + 3]
    w2 = [wipe[0] - 5, wipe[1], wipe[2] - 2]
    tracks = {
        "Body": [key(0.0), key(1.75, rot=(0.6, 0, 1.0)), key(3.5), key(5.25, rot=(0.6, 0, -1.0)), key(d)],
        "Head": [key(0.0), key(1.2, pos=(0, 0.03, 0)), key(2.9), key(3.55, rot=head_w), key(4.45, rot=head_w),
                 key(5.1, pos=(0, 0.02, 0)), key(6.2, rot=(2, 0, 0)), key(d)],
        "ArmR": [key(0.0), key(1.75, rot=(3, 0, 0)), key(3.5), key(5.25, rot=(2, 0, -1)), key(d)],
        "ArmL": [key(0.0), key(2.95), key(3.55, rot=wipe, ease="sine_inout"), key(3.8, rot=w1), key(4.05, rot=w2),
                 key(4.3, rot=w1), key(4.5, rot=wipe), key(5.15), key(d)],
    }
    tracks["Can"] = can_track(tracks["ArmR"], tracks["Body"])
    return d, True, complete(d, tracks)


def hat_follow(tracks, t0, t1, step=0.04):
    """Hat keys between t0 and t1 (inclusive) so that the hat stays rigidly in the left hand that holds it
    (from its rest place on the head at t0); rest before t0 and after t1"""
    P = rbx_pieces()
    w0 = pose_world(P, poses_at(tracks, t0))
    grip = mmul(minv_rigid(w0["ArmL"]), w0["Hat"])          # hat relative to the arm at the grab
    piv = pivot_rbx("Hat")
    out = []
    n = int(round((t1 - t0) / step))
    for i in range(n + 1):
        t = round(t0 + (t1 - t0) * i / n, 2)
        w = pose_world(P, poses_at(tracks, t))
        L = mmul(minv_rigid(w["Head"]), mmul(w["ArmL"], grip))   # = T(piv + pos) R T(-piv)
        rot = euler_of(L)
        Rp = mapply([row[:3] + [0] for row in L[:3]] + [[0, 0, 0, 1]], piv)
        pos = [L[j][3] + Rp[j] - piv[j] for j in range(3)]
        out.append(key(t, pos=pos, rot=rot, ease="linear"))
    return out


def clip_greet():
    d = 1.2
    body_g = (0, 0, 2)
    P = rbx_pieces()
    brim = rpt(LAY["hat_pt"](-0.98, 0.0, -0.05))       # under the brim's left edge
    hand = rpt(LAY["hand_l"])
    def grab_of(roll):
        w = pose_world(P, {"Body": ((0, 0, 0), body_g, (1, 1, 1)), "Head": ((0, 0, 0), (0, 0, roll), (1, 1, 1))})
        return add3(mapply(w["Hat"], brim), (0.0, -0.2, 0.0))
    def miss(x):   # x = ArmL rx, ArmL rz, head roll: the fist just under the brim edge (a rigid arm cannot bend)
        w = pose_world(P, {"Body": ((0, 0, 0), body_g, (1, 1, 1)), "ArmL": ((0, 0, 0), (x[0], 0, x[1]), (1, 1, 1))})
        h, g = mapply(w["ArmL"], hand), grab_of(x[2])
        return sum((h[i] - g[i]) ** 2 for i in range(3))
    x, _ = nelder_mead(lambda x: miss(x) + 2e-5 * (x[2] - 10) ** 2, [0.0, -150.0, 10.0])
    arm, head_g = [round(x[0], 2), 0.0, round(x[1], 2)], (0, 0, round(x[2], 2))
    SOLVED["greet_grab"] = {"armL": arm, "headRoll": head_g[2], "miss": round(math.sqrt(miss(x)), 3)}
    lift = [arm[0] + 14, arm[1], arm[2] + 34]      # swings up and out to her left: the hat off the head, doffed
    lift2 = [arm[0] + 10, arm[1], arm[2] + 44]     # a little wave with it
    tracks = {
        "Body": [key(0.0), key(0.3, rot=body_g), key(0.6, pos=(0, 0.09, 0), rot=(0, 0, -2)),
                 key(0.8, pos=(0, 0.09, 0), rot=(0, 0, -2)), key(0.98, rot=body_g), key(d)],
        "Head": [key(0.0), key(0.3, rot=head_g), key(0.6, rot=(8, 0, -9)), key(0.8, rot=(-4, 0, -8)),
                 key(0.98, rot=head_g), key(d)],
        "ArmL": [key(0.0, ease="sine_out"), key(0.3, rot=arm), key(0.6, rot=lift), key(0.8, rot=lift2),
                 key(0.98, rot=arm, ease="sine_in"), key(d)],
        "ArmR": [key(0.0), key(0.4, rot=(4, 0, 0)), key(0.9, rot=(4, 0, 0)), key(d)],
    }
    tracks["Can"] = can_track(tracks["ArmR"])
    tracks["Hat"] = [key(0.0)] + hat_follow(tracks, 0.3, 0.98) + [key(d)]
    tracks["Hat"][1]["ease"] = "linear"
    return d, False, complete(d, tracks)


def clip_thanks():
    d = 1.3
    # the can arm swings forward and up: the fist in front of her, above shoulder height, toward the player (-Z)
    up, m = solve_hand("ArmR", (1.1, 3.3, -1.0), x0=(70.0, 0.0, 10.0), free=(0, 1, 2))
    dip = [up[0] - 8, up[1], up[2]]
    # the free hand opens outward at chest height, forward (not out to the side: that is the shrug)
    opn, m2 = solve_dir("ArmL", (-0.5, -0.12, -0.86), x0=(60.0, 0.0, -20.0), free=(0, 1, 2))
    SOLVED["thanks_cheers"] = {"armR": up, "armL": opn, "miss": [round(m, 3), round(m2, 3)]}
    tracks = {
        "Body": [key(0.0, ease="quad_out"), key(0.26, pos=(0, 0.09, 0), ease="quad_in"), key(0.4, ease="quad_out"),
                 key(0.54, pos=(0, 0.09, 0), ease="quad_in"), key(0.68), key(d)],
        "Head": [key(0.0), key(0.26, rot=(4, 0, -4)), key(0.45, rot=(-9, 0, -4)), key(0.6, rot=(3, 0, -4)),
                 key(0.75, rot=(-8, 0, -4)), key(0.95, rot=(2, 0, -3)), key(d)],
        "ArmR": [key(0.0, ease="back_out"), key(0.26, rot=up), key(0.4, rot=dip, ease="quad_out"),
                 key(0.54, rot=up), key(0.68, rot=dip, ease="quad_out"), key(0.82, rot=up), key(0.95, rot=up), key(d)],
        "ArmL": [key(0.0, ease="quad_out"), key(0.3, rot=opn), key(0.95, rot=opn), key(d)],
    }
    tracks["Can"] = can_track(tracks["ArmR"])
    return d, False, complete(d, tracks)


def clip_shrug():
    d = 1.5
    ar, m1 = solve_dir("ArmR", (0.86, -0.22, -0.46), x0=(0.0, 0.0, 40.0), free=(0, 1, 2))
    al, m2 = solve_dir("ArmL", (-0.88, -0.18, -0.44), x0=(10.0, 0.0, -60.0), free=(0, 1, 2))
    SOLVED["shrug"] = {"armR": ar, "armL": al, "miss": [round(m1, 3), round(m2, 3)]}
    tracks = {
        "Body": [key(0.0), key(0.32, pos=(0, 0.05, 0)), key(0.95, pos=(0, 0.05, 0)), key(1.3), key(d)],
        "Head": [key(0.0), key(0.32, rot=(3, 0, 13)), key(0.6, rot=(3, 0, 10)), key(0.95, rot=(3, 0, 13)),
                 key(1.32), key(d)],
        "ArmR": [key(0.0, ease="quad_out"), key(0.32, rot=ar), key(0.95, rot=ar), key(1.32), key(d)],
        "ArmL": [key(0.0, ease="quad_out"), key(0.32, rot=al), key(0.95, rot=al), key(1.32), key(d)],
    }
    tracks["Can"] = can_track(tracks["ArmR"])
    return d, False, complete(d, tracks)


SP = (1.38, 1.38, 1.38)       # the sprout perks up
FLOWER_OPEN = 7.6             # the bloom opens to about 0.85 model = 1.1 studs across in the game


def clip_action():
    d = 4.6
    body_a = (-4, 0, 0)
    top = rpt(add3(LAY["soil"], (0, 0, 0)))
    ready_t = add3(top, (0, 0.72, 0))
    pour_t = add3(top, (0, 0.62, 0))
    ready, m1 = solve_pour(ready_t, body_a, 0.0)
    pour, m2 = solve_pour(pour_t, body_a, -42.0, x0=ready)
    SOLVED["action"] = {"ready": ready, "pour": pour, "miss": [round(m1, 3), round(m2, 3)]}
    tip = tip_world(body_a, pour[:3], -42.0, pour[3])
    tada, m3 = solve_dir("ArmL", (-0.72, 0.2, -0.66), x0=(30.0, 0.0, -40.0), free=(0, 1, 2))   # "look!" toward the bloom
    SOLVED["action"]["tada"] = tada
    piv = pivot_rbx("Drops")
    stream = (max(o[2] for o in DROP_OFFS) + 0.04 * 1.3) * DROP_SCALE      # the shower's height above its pivot
    start = [tip[0] - piv[0], tip[1] - stream - 0.03 - piv[1], tip[2] - piv[2]]
    land = [tip[0] - piv[0], top[1] + 0.02 - piv[1], tip[2] - piv[2]]      # the lowest drop touches the soil
    S2 = (DROP_SCALE,) * 3
    SOLVED["action"]["tip"] = [round(v, 3) for v in tip]
    tracks = {
        "Body": [key(0.0), key(0.7, rot=body_a), key(2.3, rot=body_a), key(2.9), key(d)],
        "Head": [key(0.0), key(0.7, rot=(-14, 0, 3)), key(2.2, rot=(-14, 0, 3)), key(2.55, rot=(-6, 0, 2)),
                 key(2.85, rot=(-12, 0, 0)), key(3.1, rot=(4, 0, -4)), key(3.5, rot=(2, 0, -3)), key(4.0), key(d)],
        "ArmR": [key(0.0), key(0.7, rot=ready[:3]), key(1.0, rot=pour[:3]), key(1.95, rot=pour[:3]),
                 key(2.25, rot=ready[:3]),
                 key(3.05), key(d)],
        "ArmL": [key(0.0), key(0.7, rot=(4, 0, -3)), key(2.4, rot=(4, 0, -3)), key(2.8, rot=tada, ease="sine_inout"),
                 key(3.4, rot=tada), key(3.95), key(d)],
        "Drops": [key(0.0), key(1.04, ease="constant"), key(1.05, pos=start, scale=S2, ease="quad_in"),
                  key(1.36, pos=land, scale=S2), key(1.42, ease="constant"),
                  key(1.5, pos=start, scale=S2, ease="quad_in"), key(1.81, pos=land, scale=S2), key(1.87), key(d)],
        "Sprout": [key(0.0), key(1.6), key(2.3, scale=SP), key(3.6, scale=SP), key(4.2), key(d)],
    }
    tilts = {0.7: (0.0, ready[3]), 1.0: (-42.0, pour[3]), 1.95: (-42.0, pour[3]), 2.25: (0.0, ready[3])}
    tracks["Can"] = can_track(tracks["ArmR"], tracks["Body"], tilts)
    bud = [a - b for a, b in zip(pivot_rbx("Flower"), pivot_rbx("Sprout"))]
    lift = [(SP[0] - 1) * x for x in bud]              # where the bud is when the sprout is scaled SP
    up = add3(lift, (0, 0.1, 0))                       # the open bloom rises a little out of the bud
    s_open = (FLOWER_OPEN,) * 3
    tracks["Flower"] = [key(0.0), key(1.6), key(2.3, pos=lift, ease="back_out"), key(2.8, pos=up, scale=s_open),
                        key(3.6, pos=up, scale=s_open), key(4.2), key(d)]
    return d, False, complete(d, tracks)


CLIPS = {"idle": clip_idle, "greet": clip_greet, "thanks": clip_thanks, "shrug": clip_shrug, "action": clip_action}


def check_motion(m):
    """schema, rest, loop, lengths (plain Python OK)"""
    assert m["format"] == MOTION_FORMAT and list(m["characters"]) == CHARS
    cm = m["characters"][CHAR]
    assert cm["order"] == ORDER and set(cm["clips"]) == set(CLIP_NAMES)
    assert {p for p in ORDER if cm["pieces"][p].get("scaled")} == SCALED
    for name, clip in cm["clips"].items():
        lo, hi = LIMITS[name]
        assert lo <= clip["duration"] <= hi, (name, "length", clip["duration"])
        assert clip["loop"] == (name in LOOPS), name
        assert set(clip["tracks"]) == set(ORDER), name
        for piece, keys in clip["tracks"].items():
            ts = [k["t"] for k in keys]
            assert ts == sorted(ts) and len(set(ts)) == len(ts), (name, piece, "times")
            assert ts[0] == 0 and abs(ts[-1] - clip["duration"]) < 1e-9, (name, piece)
            for k in keys:
                assert k["ease"] in EASES, (name, piece, k)
                assert abs(k["t"] * FPS - round(k["t"] * FPS)) < 1e-6, (name, piece, k["t"])
                if piece not in SCALED:
                    assert k["scale"] == [1, 1, 1], (name, piece, "scale key on an unscaled piece")
            first, last = keys[0], keys[-1]
            for f in ("pos", "rotDeg", "scale"):
                assert first[f] == last[f], (name, piece, f, "does not end where it starts")
            assert first["pos"] == [0, 0, 0] and first["rotDeg"] == [0, 0, 0] and first["scale"] == [1, 1, 1], \
                (name, piece, "not from rest")
    for piece in ORDER:   # rest = first frame of idle for every clip: all start at the identity, checked above
        assert cm["pieces"][piece]["parent"] == PARENT[piece]


# ------------------------------------------------------------------ Luau writers (plain Python, also used by --check)
num, vec = V1.num, V1.vec


def motion_luau(m):
    L = []
    w = L.append
    w("--!strict")
    w("-- GENERATED by art/blender/hac_gardener_v1.py from art/export/gardener_v1/gardener_motion.json (authored as")
    w("-- Blender actions in art/blender/hac_gardener_v1.blend). Do not edit by hand: change the generator and re-run.")
    w("-- M14 Part 5 (VA2): the Garden Stall gardener, character id `garden`. Shape { [id] = { order, pieces, clips } }")
    w("-- as ShopkeepersMotionData. Roblox axes, studs, MODEL space of Assets.Characters.garden (origin = ground between")
    w("-- the feet, front -Z). key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles")
    w("-- about the pivot), scale (per axis, about the pivot, after the rotation; only on pieces with scaled = true),")
    w("-- ease (of the segment that starts at this key) }; values clamp outside the keys.")
    w("-- Pose (each frame, `order` order): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz))")
    w("--   * CFrame.new(-pivot); world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece]")
    w("--   (every part rests at the model origin). A scaled piece (Sprout, Flower) has no children: also scale its")
    w("--   mesh about its pivot. Pot and its children have parent nil / Pot: the pot never moves with the body.")
    w("-- Flower rests hidden inside the bud and Drops inside the pot; both only show during `action`.")
    w("")
    w("return {")
    w(f"\tversion = {m['version']},")
    w(f"\tfps = {m['fps']},")
    for c in CHARS:
        cm = m["characters"][c]
        w(f"\t{c} = {{")
        w("\t\torder = { " + ", ".join(f'"{p}"' for p in cm["order"]) + " },")
        w("\t\tpieces = {")
        for p in cm["order"]:
            pc = cm["pieces"][p]
            par = f'"{pc["parent"]}"' if pc["parent"] else "nil"
            sc = ", scaled = true" if pc.get("scaled") else ""
            w(f"\t\t\t{p} = {{ pivot = {vec(pc['pivot'])}, parent = {par}{sc} }},")
        w("\t\t},")
        w("\t\tclips = {")
        for cn in CLIP_NAMES:
            clip = cm["clips"][cn]
            w(f"\t\t\t{cn} = {{")
            w(f"\t\t\t\tduration = {num(clip['duration'])},")
            w(f"\t\t\t\tloop = {'true' if clip['loop'] else 'false'},")
            w("\t\t\t\ttracks = {")
            for p in cm["order"]:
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
    return ("-- GENERATED by art/blender/hac_gardener_v1.py from art/export/gardener_v1/manifest.json. Do not edit by hand.\n"
            "-- M14 Part 5 (VA2): hac-characters/1 manifest of the set gardener_v1 (character `garden`).\n"
            "return [==[" + compact + "]==]\n")


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


# ------------------------------------------------------------------ converter + checks (plain Python OK)
def read_mesh_pos(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    return [list(struct.unpack_from("<3f", data, 25 + vsize * i)) for i in range(nv)]


def read_png_row0(path):
    """first pixel row of an 8-bit RGB PNG written by the kit (filter 0)"""
    data = open(path, "rb").read()
    off, idat, w = 8, b"", None
    while off < len(data):
        n, t = struct.unpack_from(">I4s", data, off)
        body = data[off + 8: off + 8 + n]
        if t == b"IHDR":
            w, h, bd, ct = struct.unpack_from(">IIBB", body, 0)
            assert bd == 8 and ct == 2
        elif t == b"IDAT":
            idat += body
        off += 12 + n
    raw = zlib.decompress(idat)
    assert raw[0] == 0
    return w, [tuple(raw[1 + 3 * x: 4 + 3 * x]) for x in range(w)]


def convert(build):
    base = K._load_rbx_tool()
    objects, _, V, T, N = base.read_obj(OBJ)
    by_name = {n: f for n, f in objects if f}
    want = {oname(p): p for p in ORDER}
    assert set(by_name) == set(want), set(by_name) ^ set(want)
    os.makedirs(RBX, exist_ok=True)
    for old in os.listdir(RBX):
        if old.endswith(".mesh"):
            os.remove(os.path.join(RBX, old))
    pal = {n: (i, h, e) for i, (n, h, e) in enumerate(K.PALETTE)}
    man = {
        "format": FORMAT, "set": SET, "generator": "%s + art/blender/hac_suburban_kit.py + art/blender/hac_shopkeepers_v1.py "
        "(both read-only) (Blender %s)" % (GEN, build["blender"]),
        "axes": "Roblox axes, studs: +Y up, front faces -Z (Blender +Y); origin of the character model = ground between "
                "the feet; vertices are in MODEL space (not recentred): every Part rests at the model origin, "
                "PivotOffset = pivot",
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
        "budget": BUDGET, "motion": "gardener_motion.json",
        "palette": [{"name": n, "hex": "#" + h, "column": i, "emissive": e} for i, (n, h, e) in enumerate(K.PALETTE)],
        "characters": {},
    }
    cm = {"label": LABEL, "order": ORDER, "pieces": {}}
    LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
    for p in ORDER:
        on = oname(p)
        faces = by_name[on]
        cols = sorted({m for _, m in faces})
        for corners, mat in faces:
            for _, ti, _ in corners:
                assert ti is not None and int(T[ti][0] * K.COLS) == pal[mat][0], (on, mat)
        assert not any(pal[c][2] for c in cols), (on, "no emissive pieces in this set")
        verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
        path = os.path.join(RBX, on + ".mesh")
        base.write_mesh(path, verts, tris, color=False)
        info = base.check_mesh(path)
        assert info["vertex_size"] == 36 and info["faces"] == len(tris) == sum(len(c) - 2 for c, _ in faces), on
        assert K.signed_volume(path) > 0, (on, "inward winding")
        uvs, rf = K.read_mesh_uvs(path)
        assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {pal[c][0] for c in cols}, on
        lo, hi = info["bbox_min"], info["bbox_max"]
        if p not in ("Pot", "Sprout", "Flower", "Drops"):
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
        tot += info["faces"]
        hx = pal[cols[0]][1]
        cm["pieces"][p] = {
            "mesh": on + ".mesh", "parent": PARENT[p], "group": "Anim",
            "pivot": pivot_rbx(p), "tris": info["faces"], "verts": info["verts"], "bbox": [lo, hi],
            "emissive": False, "starStage": 0, "colours": cols,
            "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)],
            "scaled": p in SCALED,
        }
        if p in HIDDEN_AT_REST:
            cm["pieces"][p]["hiddenAtRest"] = HIDDEN_AT_REST[p]
    cm["height"] = round(HI[1], 3)
    cm["tris"] = tot
    cm["bbox"] = [[round(x, 3) for x in LO], [round(x, 3) for x in HI]]
    cm["size"] = [round(h - l, 3) for l, h in zip(LO, HI)]
    cm["gameHeight"] = GARDEN_GAME_HEIGHT
    f = cm["gameHeight"] / cm["height"]
    pot = cm["pieces"]["Pot"]
    plo = [min(a, b) for a, b in zip(LO, pot["bbox"][0])]
    phi = [max(a, b) for a, b in zip(HI, pot["bbox"][1])]
    cm["stand"] = {
        "note": "She stands in the open in front of her stall, facing the street. height/bbox/size are the figure "
                "without the pot set (Pot with its plant stand, Sprout, Flower, Drops). The game shows her gameHeight "
                "tall: f = gameHeight / height (NOT 6.7 / height); pivots and pos keys times f. Her feet and the "
                "plant stand's three feet share the ground plane (model y 0).",
        "fitScale": round(f, 4), "potBaseModel": pivot_rbx("Pot"), "standFeetModelY": round(pot["bbox"][0][1], 4),
        "restFootprintModel": {"x": [round(plo[0], 3), round(phi[0], 3)], "z": [round(plo[2], 3), round(phi[2], 3)]},
        "restFootprintGame": {"x": [round(plo[0] * f, 2), round(phi[0] * f, 2)],
                              "z": [round(plo[2] * f, 2), round(phi[2] * f, 2)]},
    }
    man["characters"][CHAR] = cm
    man["tris"] = tot
    check_manifest_dict(man)
    write_text(MANIFEST, json.dumps(man, indent=1) + "\n")
    write_text(MANIFEST_LUAU, manifest_luau(man))
    return man


def check_manifest_dict(man):
    assert man["format"] == FORMAT and list(man["characters"]) == CHARS
    cm = man["characters"][CHAR]
    assert cm["order"] == ORDER and len(ORDER) <= MAX_PIECES
    assert sum(cm["pieces"][p]["tris"] for p in ORDER) == cm["tris"] <= BUDGET, ("tris", cm["tris"])
    lo, hi = cm["bbox"]
    assert lo[1] >= -0.02 and abs(cm["pieces"]["Body"]["bbox"][0][1]) < 0.03, ("ground contact", lo)
    assert HEIGHT[0] <= cm["height"] <= HEIGHT[1], ("height", cm["height"])
    assert 0.9 * GAME_HEIGHT - 1e-6 <= cm["gameHeight"] <= GAME_HEIGHT, ("game height", cm["gameHeight"])
    # footprint: v1 kept 1.8; the can she holds out in front reaches about 2.0 to the front (-Z)
    assert max(abs(lo[0]), hi[0]) <= 1.8 and hi[2] <= 1.8 and lo[2] >= -2.1, ("footprint", lo, hi)
    pot = cm["pieces"]["Pot"]
    assert abs(pot["bbox"][0][1]) < 1e-3, ("the plant stand's feet are not on the ground plane", pot["bbox"])
    assert abs(pot["pivot"][1] - POT_BASE[2]) < 1e-3, ("pot base moved", pot["pivot"])
    assert {p for p in ORDER if cm["pieces"][p]["scaled"]} == SCALED
    for p in ORDER:
        assert cm["pieces"][p]["parent"] == PARENT[p]


def check_pivots(man, m):
    cm = man["characters"][CHAR]
    mm = m["characters"][CHAR]
    for p in ORDER:
        assert cm["pieces"][p]["pivot"] == mm["pieces"][p]["pivot"], (p, "pivot differs between manifest and motion")
        lo, hi = cm["pieces"][p]["bbox"]
        pv = cm["pieces"][p]["pivot"]
        # the pivot sits on or near its own piece (the neck pivot is 0.44 under the head, v1: 0.39)
        assert all(lo[i] - 0.5 <= pv[i] <= hi[i] + 0.5 for i in range(3)), (p, "pivot far from its mesh", pv, lo, hi)


def pot_zone(pv):
    """(y0, y1, radius) bands around the pot axis that hold the pot and its plant stand (Roblox model space)"""
    b = pv[1]
    return ((b, b + POT_H + 0.005, 0.31), (b - STAND_TOP, b, 0.38), (0.0, b - STAND_TOP, 0.5))


def clearance(man, m, step=2):
    """plain-Python pose of the exported meshes on every `step`-th frame of every clip (every key frame included):
    no vertex of the arms, the can, the hat, the head or the body enters the pot or its plant stand; the envelope
    of everything she does (her free-space footprint); the drops and the flower hidden at rest"""
    cm = man["characters"][CHAR]
    P = {p: (m["characters"][CHAR]["pieces"][p]["pivot"], PARENT[p]) for p in ORDER}
    pv = cm["pieces"]["Pot"]["pivot"]
    zone = pot_zone(pv)
    figure = ("ArmR", "Can", "ArmL", "Hat", "Head", "Body")
    verts = {p: read_mesh_pos(os.path.join(RBX, cm["pieces"][p]["mesh"])) for p in ORDER}
    worst = {"pot": 1e9}
    env = [[1e9, -1e9], [1e9, -1e9]]
    for cn, clip in m["characters"][CHAR]["clips"].items():
        n = int(round(clip["duration"] * FPS))
        frames = sorted(set(range(0, n + 1, step)) | {int(round(k["t"] * FPS)) for ks in clip["tracks"].values()
                                                       for k in ks})
        for fr in frames:
            w = pose_world(P, poses_at(clip["tracks"], fr / FPS))
            for p in ORDER:
                M = w[p]
                if p in ("Flower", "Drops"):
                    sc = sample(clip["tracks"][p], fr / FPS)[2]
                    if sc == [1, 1, 1] or sc == (1, 1, 1):
                        continue          # hidden inside the bud / the pot
                for v in verts[p][::2]:
                    q = mapply(M, v)
                    env[0] = [min(env[0][0], q[0]), max(env[0][1], q[0])]
                    env[1] = [min(env[1][0], q[2]), max(env[1][1], q[2])]
                    if p in figure:
                        r = math.hypot(q[0] - pv[0], q[2] - pv[2])
                        for y0, y1, rad in zone:
                            if y0 <= q[1] <= y1:
                                worst["pot"] = min(worst["pot"], r - rad)
    assert worst["pot"] > 0.0, ("an arm, the can or the hat enters the pot or its stand", worst)
    worst["envelope"] = [[round(a, 3) for a in e] for e in env]
    # hidden at rest: the drops inside the pot (below the soil, inside the wall), the flower inside the bud
    pot = cm["pieces"]["Pot"]
    for q in read_mesh_pos(os.path.join(RBX, cm["pieces"]["Drops"]["mesh"])):
        r = math.hypot(q[0] - pot["pivot"][0], q[2] - pot["pivot"][2])
        assert pot["pivot"][1] <= q[1] < pot["pivot"][1] + POT_H - 0.003 and r < 0.205, ("drop shows at rest", q)
    bud = m["characters"][CHAR]["pieces"]["Flower"]["pivot"]
    for q in read_mesh_pos(os.path.join(RBX, cm["pieces"]["Flower"]["mesh"])):
        assert math.dist(q, bud) < 0.068, ("flower shows at rest", q)
    worst["pot"] = round(worst["pot"], 3)
    return worst


def check():
    base = K._load_rbx_tool()
    man = json.load(open(MANIFEST, encoding="utf-8"))
    check_manifest_dict(man)
    cm = man["characters"][CHAR]
    tot = 0
    for p in ORDER:
        o = cm["pieces"][p]
        path = os.path.join(RBX, o["mesh"])
        info = base.check_mesh(path)
        assert info["faces"] == o["tris"] and info["vertex_size"] == 36 and K.signed_volume(path) > 0, p
        uvs, rf = K.read_mesh_uvs(path)
        assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {K.PIDX[c] for c in o["colours"]}, p
        tot += o["tris"]
        print("  %-6s %4d tris  pivot %-26s parent %-6s %s" % (p, o["tris"], o["pivot"], o["parent"],
                                                              "SCALED" if o["scaled"] else ""))
    assert tot == cm["tris"] == man["tris"]
    print("  total %d / %d tris, %d pieces, height %.3f (v1 Standard %.2f), size %s" %
          (tot, BUDGET, len(ORDER), cm["height"], V1_HEIGHT, cm["size"]))
    # palette: the png's columns are exactly the manifest's colours
    w, row = read_png_row0(os.path.join(EXPORT, PALETTE_FILE))
    assert w == K.TEX
    for e in man["palette"]:
        assert row[e["column"] * K.COLW + K.COLW // 2] == K.hex_rgb(e["hex"]), e
    assert [e["name"] for e in man["palette"]] == [n for n, _, _ in K.PALETTE]
    for e in man["palette"][:53]:   # the v1 columns are unchanged
        assert e["name"] == V1.SHOP_COLOURS[e["column"] - 39][0] if e["column"] >= 39 else K.PIDX[e["name"]] == e["column"]
    m = json.load(open(MOTION_JSON, encoding="utf-8"))
    check_motion(m)
    check_pivots(man, m)
    pc = m["poseCheck"]
    assert pc["worst"] < 1e-3 and pc["frames"] > 0, pc
    print("  motion: %s; game pose formula == Blender matrices on %d frames, worst %.6f (recorded by the build)" %
          (", ".join("%s %.2f s%s" % (c, m["characters"][CHAR]["clips"][c]["duration"],
                                      " loop" if m["characters"][CHAR]["clips"][c]["loop"] else "")
                     for c in CLIP_NAMES), pc["frames"], pc["worst"]))
    cl = clearance(man, m)
    f = cm["stand"]["fitScale"]
    (x0, x1), (z0, z1) = cl["envelope"]
    print("  clearance: no arm / can / hat / head / body vertex inside the pot or its stand, any clip (closest %.3f "
          "model studs); stand feet at y %.3f" % (cl["pot"], cm["stand"]["standFeetModelY"]))
    print("  free space (game studs, f %.4f): at rest x %s, z %s; everything any clip does x [%.2f, %.2f], "
          "z [%.2f, %.2f] (front = -z)" % (f, cm["stand"]["restFootprintGame"]["x"], cm["stand"]["restFootprintGame"]["z"],
                                           x0 * f, x1 * f, z0 * f, z1 * f))
    assert open(MANIFEST_LUAU, encoding="utf-8").read() == manifest_luau(man), "GardenerManifest.luau out of sync"
    assert open(MOTION_LUAU, encoding="utf-8").read() == motion_luau(m), "GardenerMotionData.luau out of sync"
    print("  pot base at model %s on its plant stand (feet on y 0)" % (cm["stand"]["potBaseModel"],))
    print("[gardener] check OK: 1 character x %d pieces, %d tris" % (len(ORDER), tot))
    return cl


try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz = K.rot_xyz
    C_BL2RBX = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    F10 = math.cos(math.pi / 10)

    def align(d):
        return Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix()

    def seg(b, p0, p1, r, mat, sides=6):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        b.cyl(p0, r, d.length, mat, sides=sides, R=align(d))

    def beam(b, p0, p1, w, h, mat):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, d.normalized().to_track_quat("X", up).to_matrix())

    def arm(b, P, d, thumb_dir):
        """rolled-sleeve arm from shoulder P along d (v1 proportions): shoulder ball, short cream sleeve, a white
        rolled cuff, bare forearm, fist, thumb along thumb_dir. Returns the hand centre."""
        P, d = Vector(P), Vector(d).normalized()
        R = align(d)
        b.ico(P, 0.27, "sk_cream", sub=1)
        b.cyl(P, 0.24, 0.5, "sk_cream", sides=8, r2=0.21, R=R)
        b.cyl(P + d * 0.38, 0.265, 0.15, "trim_white", sides=8, R=R)                       # the rolled sleeve
        b.cyl(P + d * 0.48, 0.16, 0.52, "gd_skin", sides=8, r2=0.15, R=R)
        H = P + d * ARM_LEN
        b.ico(H, 0.19, "gd_skin", sub=1, scale_=(1.0, 0.85, 1.12), R=R)
        u = Vector(thumb_dir).normalized()
        b.cone(H + u * 0.1, 0.065, 0.17, "gd_skin", sides=5, R=align(u))                 # thumb
        return H

    def front_y(z):
        if z < 1.84:
            r = 0.66 + (z - 1.1) / 0.74 * 0.04
        else:
            r = 0.70 - (z - 1.84) / 1.08 * 0.16
        return r * F10

    def build_body(b):
        for s in (-1, 1):
            x = s * 0.32
            b.cbox(x, 0.1, 0.46, 0.74, 0.0, 0.3, "wood_dark", c=0.13)                      # boots
            b.cyl((x, 0.0, 0.26), 0.25, 0.98, "gd_leaf", sides=8)                          # overall legs
            b.cyl((x, 0.0, 0.27), 0.285, 0.12, "gd_leaf_dark", sides=8)                    # rolled hems
        b.cyl((0, 0, 1.1), 0.66, 0.74, "gd_leaf", sides=10, r2=0.70)                       # overalls
        b.cyl((0, 0, 1.84), 0.70, 1.08, "sk_cream", sides=10, r2=0.54)                     # cream shirt
        b.cyl((0, 0, 1.76), 0.715, 0.12, "gd_leaf_dark", sides=10)                         # waist seam
        y0, y1 = front_y(1.82) + 0.04, front_y(2.56) + 0.04
        tiltx = math.degrees(math.atan2(y0 - y1, 0.74))
        ym = (y0 + y1) / 2
        b.box((0, ym, 2.19), (0.8, 0.08, 0.76), "gd_leaf", rot_xyz(x=tiltx))               # bib
        b.box((0, ym + 0.05, 2.21), (0.36, 0.05, 0.26), "gd_leaf_dark", rot_xyz(x=tiltx))  # bib pocket
        for s in (-1, 1):
            b.ico((s * 0.29, y1 + 0.03, 2.5), 0.06, "pm_gold", sub=1)                      # strap buttons
            beam(b, (s * 0.29, y1 - 0.02, 2.53), (s * 0.42, 0.02, 2.92), 0.15, 0.06, "gd_leaf")
            beam(b, (s * 0.42, 0.02, 2.92), (s * 0.33, -front_y(2.26) - 0.04, 2.24), 0.15, 0.06, "gd_leaf")
        b.cyl((0, 0, 2.8), 0.48, 0.16, "gd_leaf_dark", sides=10, r2=0.37)                  # neckerchief
        b.cone((0, front_y(2.86) + 0.02, 2.84), 0.12, 0.24, "gd_leaf_dark", sides=4, R=rot_xyz(x=170))  # its knot tail
        b.cyl((0, 0, 2.86), 0.22, 0.5, "gd_skin", sides=8)                                 # neck (into the head)

    def build_head(b):
        cx, cy, cz = HC
        b.sphere(HC, HR, "gd_skin", u=8, vseg=6)
        b.ico((0, cy - 0.12, cz + 0.12), 0.66, "pm_hair", sub=2, scale_=(1.08, 1.0, 0.88))  # hair (under the hat)
        for s in (-1, 1):
            b.ico((s * 0.46, cy + 0.42, cz + 0.22), 0.17, "pm_hair", sub=1, scale_=(1.0, 0.8, 0.9))   # side fringe
            b.ico((s * 0.62, cy - 0.34, cz - 0.24), 0.2, "pm_hair", sub=1, scale_=(1.0, 1.0, 1.2))     # pigtail puffs
            b.ico((s * 0.55, cy - 0.27, cz - 0.06), 0.085, "gd_leaf", sub=1)                           # hair ties
        for s in (-1, 1):
            b.box((s * 0.22, cy + 0.64, cz + 0.07), (0.11, 0.12, 0.17), "eye")                        # eyes
            b.ico((s * 0.38, cy + 0.56, cz - 0.18), 0.11, "gd_cheek", sub=1, scale_=(1, 0.6, 0.8))     # cheeks
        b.ico((0, cy + 0.7, cz - 0.08), 0.1, "gd_nose", sub=1)                                         # nose
        b.box((0, cy + 0.62, cz - 0.3), (0.2, 0.08, 0.05), "sk_mouth")                                 # smile
        for s in (-1, 1):
            b.box((s * 0.14, cy + 0.61, cz - 0.27), (0.12, 0.08, 0.05), "sk_mouth", rot_xyz(y=-s * 30))

    def build_hat(b):
        Rh = rot_xyz(x=HAT_TILT)
        base = Vector(HAT_BASE)
        b.cyl(base, 1.18, 0.07, "gd_straw", sides=12, R=Rh)                                # wide brim
        b.cyl(base + Rh @ Vector((0, 0, 0.06)), 0.6, 0.38, "gd_straw", sides=10, r2=0.5, R=Rh)   # crown
        b.cone(base + Rh @ Vector((0, 0, 0.44)), 0.5, 0.1, "gd_straw", sides=10, R=Rh)     # crown top
        b.cyl(base + Rh @ Vector((0, 0, 0.07)), 0.625, 0.13, "gd_leaf", sides=10, r2=0.6, R=Rh)  # leaf-green band
        fl = base + Rh @ Vector((-0.36, 0.48, 0.14))
        b.ico(fl, 0.12, "flower_pink", sub=1, scale_=(1.0, 0.6, 1.0))                     # a bloom on the band
        b.ico(fl + Rh @ Vector((0, 0.07, 0)), 0.055, "flower_yellow", sub=1)

    def build_arm_r(b):
        d = Vector(D_R).normalized()
        u = (Vector((0, 0, 1)) - d * d.z).normalized()
        arm(b, PIECES["ArmR"][0], d, u)

    def build_arm_l(b):
        a = math.radians(ARM_OUT)
        arm(b, PIECES["ArmL"][0], (-math.sin(a), 0.0, -math.cos(a)), (0.15, 1.0, 0.25))

    def build_can(b):
        C = Vector(LAY["can_c"])
        H = Vector(LAY["hand_r"])
        b.cyl(C - Vector((0, 0, 0.18)), 0.2, 0.36, "gd_can", sides=10)                     # body
        b.cone(C + Vector((0, 0, 0.18)), 0.2, 0.08, "gd_can_dark", sides=10)               # top
        sd = Vector(LAY["sp_dir"])
        S0 = Vector(LAY["sp0"])
        b.cyl(S0, 0.05, 0.46, "gd_can", sides=6, r2=0.035, R=align(sd))                    # spout
        b.cyl(S0 + sd * 0.44, 0.08, 0.08, "gd_can_dark", sides=8, R=align(sd))             # rose
        pts = [C + Vector((0, -0.18, 0.13)), Vector((C.x, H.y - 0.03, C.z + 0.11)),
               Vector((C.x, H.y - 0.03, C.z - 0.08)), C + Vector((0, -0.19, -0.12))]
        for a, c in zip(pts, pts[1:]):
            seg(b, a, c, 0.035, "gd_can_dark", sides=4)                                    # rear handle (in the fist)
        pts = [C + Vector((0, -0.13, 0.2)), C + Vector((0, -0.05, 0.33)), C + Vector((0, 0.08, 0.33)),
               C + Vector((0, 0.14, 0.2))]
        for a, c in zip(pts, pts[1:]):
            seg(b, a, c, 0.03, "gd_can_dark", sides=4)                                     # top handle

    def build_pot(b):
        pb = Vector(LAY["pot_base"])
        b.cyl(pb, 0.21, POT_H, "gd_clay", sides=8, r2=0.27, top="wood_dark")              # pot, soil on top
        b.cyl(pb + Vector((0, 0, 0.21)), 0.3, 0.09, "gd_clay_dark", sides=8)               # rim band
        # the plant stand: a chunky three-legged wooden stool, top board under the pot, a shelf ring, feet on y 0
        b.cyl(pb - Vector((0, 0, STAND_TOP)), 0.37, STAND_TOP, "porch_wood", sides=6, rot=30.0)
        b.cyl(Vector((pb.x, pb.y, 0.62)), 0.34, 0.07, "porch_wood", sides=6, rot=30.0)    # lower shelf
        for i in range(3):
            a = math.radians(90 + 120 * i)
            u = Vector((math.cos(a), math.sin(a), 0))
            top = pb + u * 0.22 - Vector((0, 0, STAND_TOP))
            foot = Vector((pb.x, pb.y, 0.0)) + u * 0.42
            lean = (top.xy - foot.xy).length / (top - foot).length
            foot.z = 0.07 * lean                      # the slanted leg's lowest corner touches y 0 exactly
            seg(b, foot, top, 0.07, "wood_dark", sides=4)

    def build_sprout(b):
        sp = Vector(LAY["soil"])
        b.cyl(sp - Vector((0, 0, 0.02)), 0.03, 0.3, "hedge", sides=5)                      # stem
        for s in (-1, 1):
            b.ico(sp + Vector((s * 0.11, 0.01, 0.15)), 0.09, "gd_leaf", sub=1, scale_=(1.5, 0.6, 0.35),
                  R=rot_xyz(y=-s * 25))                                                    # two leaves
        b.ico(Vector(LAY["bud"]), 0.075, "hedge", sub=2)                                   # bud

    def build_flower(b):
        c = Vector(LAY["bud"])
        Rt = rot_xyz(x=-35)                                                                # faces up and to the front
        for i in range(5):
            a = 2 * math.pi * i / 5 + math.pi / 2
            b.ico(c + Rt @ Vector((math.cos(a) * 0.026, math.sin(a) * 0.026, 0)), 0.021, "flower_pink", sub=1,
                  scale_=(1.4, 0.9, 0.5), R=Rt @ rot_xyz(z=math.degrees(a)))
        b.ico(c + Rt @ Vector((0, 0, 0.004)), 0.02, "flower_yellow", sub=1)

    def build_drops(b):
        """three drops, spread like a shower from the rose; tiny inside the pot at rest, scaled 2.6 when they fall"""
        c = Vector(LAY["drops"])
        for off in DROP_OFFS:
            b.ico(c + Vector(off), 0.04, "gd_water", sub=1, scale_=(1.0, 1.0, 1.3))

    BUILD = {"Body": build_body, "Head": build_head, "Hat": build_hat, "ArmR": build_arm_r, "Can": build_can,
             "ArmL": build_arm_l, "Pot": build_pot, "Sprout": build_sprout, "Flower": build_flower, "Drops": build_drops}
    FIGURE = ["Body", "Head", "Hat", "ArmR", "Can", "ArmL"]

    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_gardener"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        sc.render.fps = FPS
        coll = bpy.data.collections.new("gardener")
        sc.collection.children.link(coll)
        # the figure's height is measured from its geometry (the hat top); the pot set is placed from it
        layout(4.7)
        builders = {}
        for p in FIGURE:
            b = K.Builder(oname(p), PIECES[p][0])
            BUILD[p](b)
            builders[p] = b
        H = max(v.co.z for b in builders.values() for v in b.bm.verts)
        layout(H)
        for p in ("Pot", "Sprout", "Flower", "Drops"):
            b = K.Builder(oname(p), PIECES[p][0])
            BUILD[p](b)
            builders[p] = b
        obs = {}
        for p in ORDER:
            b = builders[p]
            b.pivot = Vector(PIECES[p][0])
            ob = b.finish(coll, mats)
            ob["hac_piece"] = p
            ob["hac_rest_loc"] = list(ob.location)
            obs[p] = ob
        return sc, coll, obs, mats

    def stats(obs):
        bpy.context.view_layer.update()
        tot = 0
        for p in ORDER:
            ob = obs[p]
            t = sum(len(f.vertices) - 2 for f in ob.data.polygons)
            pts = [ob.matrix_world @ vv.co for vv in ob.data.vertices]
            lo = [round(min(q[i] for q in pts), 3) for i in range(3)]
            hi = [round(max(q[i] for q in pts), 3) for i in range(3)]
            tot += t
            print("[gardener] %-6s %5d tris  bbox %s .. %s" % (p, t, lo, hi))
        print("[gardener] total %d / %d tris; height %.3f; fit f %.4f; counter top (model) %.3f" %
              (tot, BUDGET, LAY["H"], LAY["f"], LAY["ct"]))
        return tot

    def export(sc, obs):
        os.makedirs(os.path.dirname(OBJ), exist_ok=True)
        os.makedirs(os.path.dirname(FBX), exist_ok=True)
        vl = sc.view_layers[0]
        for ob in sc.objects:
            ob.select_set(False, view_layer=vl)
        for ob in obs.values():
            ob.select_set(True, view_layer=vl)
        vl.objects.active = obs["Body"]
        bpy.ops.wm.obj_export(filepath=OBJ, export_selected_objects=True, export_animation=False, apply_modifiers=True,
                              export_uv=True, export_normals=True, export_colors=False, export_materials=True,
                              export_triangulated_mesh=True, export_object_groups=False, export_material_groups=False,
                              export_vertex_groups=False, export_smooth_groups=False, forward_axis="NEGATIVE_Z",
                              up_axis="Y", global_scale=1.0, path_mode="STRIP")
        bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, object_types={"MESH"}, axis_forward="-Z",
                                 axis_up="Y", global_scale=1.0, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_NONE", mesh_smooth_type="FACE", bake_anim=False,
                                 path_mode="STRIP", add_leaf_bones=False)
        for ob in obs.values():
            ob.select_set(False, view_layer=vl)
        return {"blender": bpy.app.version_string}

    # -------------------------------------------------------------- clips: author, read back, verify
    EASE_TO_BL = V1.EASE_TO_BL
    BL_TO_EASE = V1.BL_TO_EASE
    channelbag_fcurves = V1.channelbag_fcurves

    def parent_pieces(obs):
        for p in ORDER:
            par = PIECES[p][1]
            if par:
                obs[p].parent = obs[par]
                obs[p].matrix_parent_inverse = Matrix.Translation(Vector(PIECES[par][0])).inverted()

    def author(obs):
        made = {}
        for clip in CLIP_NAMES:
            d, loop, tracks = CLIPS[clip]()
            made[clip] = (d, loop, tracks)
            for p in ORDER:
                ob = obs[p]
                keys = tracks[p]
                assert keys[0]["t"] == 0 and abs(keys[-1]["t"] - d) < 1e-9, (clip, p)
                act = bpy.data.actions.new("%s.%s.%s" % (CHAR, clip, p))
                act.use_fake_user = True
                act["hac_duration"] = d
                act["hac_loop"] = loop
                if ob.animation_data is None:
                    ob.animation_data_create()
                ob.animation_data.action = act
                piv = Vector(PIECES[p][0])
                for k in keys:
                    f = k["t"] * FPS
                    assert abs(f - round(f)) < 1e-6, (clip, p, k["t"])
                    ob.location = piv + Vector(rbx_to_bl_pos(k["pos"]))
                    ob.rotation_euler = rbx_to_bl_rot(k["rotDeg"])
                    ob.scale = rbx_to_bl_scale(k["scale"])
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
        return made

    def assign(obs, clip):
        for p, ob in obs.items():
            act = bpy.data.actions["%s.%s.%s" % (CHAR, clip, p)]
            ob.animation_data.action = act
            try:
                ob.animation_data.action_slot = act.slots[0]
            except Exception:
                pass

    def read_back():
        out = {
            "version": 1, "format": MOTION_FORMAT,
            "source": "art/blender/hac_gardener_v1.blend (generator %s)" % GEN, "fps": FPS, "units": "studs",
            "axes": "Roblox: +X right, +Y up, -Z front; model space of Assets.Characters.<id> (origin = ground between "
                    "the feet)",
            "pose": "local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz)) * CFrame.new(-pivot); "
                    "world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece] "
                    "(parts rest at the model origin)",
            "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)), each channel interpolated separately",
            "scale": "per-axis factor about the pivot, applied after the rotation (mesh scaled about its pivot); only "
                     "pieces with scaled = true carry keys other than 1; scaled pieces have no children",
            "ease": "easing of the segment that starts at this key (Signature.luau / HatchSequence names)",
            "characters": {},
        }
        cm = {"order": ORDER, "pieces": {}, "clips": {}}
        for p in ORDER:
            cm["pieces"][p] = {"pivot": pivot_rbx(p), "parent": PIECES[p][1]}
            if p in SCALED:
                cm["pieces"][p]["scaled"] = True
        for clip in CLIP_NAMES:
            tracks, d, loop = {}, None, None
            for p in ORDER:
                act = bpy.data.actions["%s.%s.%s" % (CHAR, clip, p)]
                d, loop = float(act["hac_duration"]), bool(act["hac_loop"])
                fcs = {(fc.data_path, fc.array_index): fc for fc in channelbag_fcurves(act)}
                loc = [fcs[("location", i)] for i in range(3)]
                rot = [fcs[("rotation_euler", i)] for i in range(3)]
                scl = [fcs[("scale", i)] for i in range(3)]
                piv = pivot_rbx(p)
                keys = []
                for j in range(len(loc[0].keyframe_points)):
                    kp = loc[0].keyframe_points[j]
                    frame = kp.co[0]
                    ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
                    for fc in loc + rot + scl:
                        k2 = fc.keyframe_points[j]
                        assert abs(k2.co[0] - frame) < 1e-4 and BL_TO_EASE[(k2.interpolation, k2.easing)] == ease
                    pos = bl_to_rbx_pos([fc.keyframe_points[j].co[1] for fc in loc])
                    keys.append({
                        "t": round(frame / FPS, 4),
                        "pos": [round(pos[i] - piv[i], 4) + 0.0 for i in range(3)],
                        "rotDeg": [round(x, 3) + 0.0 for x in bl_to_rbx_rot([fc.keyframe_points[j].co[1] for fc in rot])],
                        "scale": [round(x, 4) + 0.0 for x in bl_to_rbx_scale([fc.keyframe_points[j].co[1] for fc in scl])],
                        "ease": ease,
                    })
                for k in keys:
                    for f in ("pos", "rotDeg", "scale"):
                        k[f] = [int(x) if x == int(x) else x for x in k[f]]
                tracks[p] = keys
            cm["clips"][clip] = {"duration": d, "loop": loop, "tracks": tracks}
        out["characters"][CHAR] = cm
        check_motion(out)
        return out

    def rbx_local(p, pos, rot, scl):
        piv = Vector(pivot_rbx(p))
        R = (Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y")
             @ Matrix.Rotation(math.radians(rot[2]), 4, "Z"))
        S = Matrix.Diagonal((scl[0], scl[1], scl[2], 1.0))
        return Matrix.Translation(piv + Vector(pos)) @ R @ S @ Matrix.Translation(-piv)

    def verify(sc, obs, motion):
        """the game's pose formula on the exported keys == Blender's evaluated object matrices on every frame of
        every clip; the idle loop closes; every one-shot ends where idle starts"""
        worst, frames, where = 0.0, 0, None
        Ci = C_BL2RBX.inverted()
        cm = motion["characters"][CHAR]
        rest = None
        for clip in CLIP_NAMES:
            assign(obs, clip)
            data = cm["clips"][clip]
            n = int(round(data["duration"] * FPS))
            for f in range(n + 1):
                sc.frame_set(f)
                t = f / FPS
                world = {}
                for p in ORDER:
                    pos, rot, scl = sample(data["tracks"][p], t)
                    par = PIECES[p][1]
                    world[p] = (world[par] if par else Matrix.Identity(4)) @ rbx_local(p, pos, rot, scl)
                    game_bl = Ci @ world[p] @ C_BL2RBX
                    blend = obs[p].matrix_world @ Matrix.Translation(-Vector(PIECES[p][0]))
                    e = max(abs(game_bl[i][j] - blend[i][j]) for i in range(4) for j in range(4))
                    if e > worst:
                        worst, where = e, (clip, f, p)
                frames += 1
            sc.frame_set(0)
            a = [obs[p].matrix_world.copy() for p in ORDER]
            if rest is None:
                rest = a
            sc.frame_set(n)
            b = [obs[p].matrix_world.copy() for p in ORDER]
            gap = max(abs(x[i][j] - y[i][j]) for x, y in zip(a, b) for i in range(4) for j in range(4))
            gap0 = max(abs(x[i][j] - y[i][j]) for x, y in zip(rest, b) for i in range(4) for j in range(4))
            assert gap < 1e-6 and gap0 < 1e-6, (clip, "does not close / end at rest", gap, gap0)
        print("[gardener] worst pose difference at", where)
        assert worst < 1e-3, ("export does not match Blender evaluation", worst, where)
        print("[gardener] motion: game pose formula matches Blender on %d frames (worst %.7f)" % (frames, worst))
        assign(obs, "idle")
        sc.frame_set(0)
        return {"worst": round(worst, 7), "frames": frames, "where": list(where)}

    # -------------------------------------------------------------- renders
    def render_scene(name, res, floor=(0.62, 0.64, 0.68), samples=24):
        sc = K.new_render_scene(name, res)
        fl = next(o for o in sc.collection.objects if o.name.startswith(name + "_floor"))
        fl.data.materials[0] = K.flat_material("va2_floor_%s" % name, floor)
        sc.render.fps = FPS
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        return sc

    def box_ob(sc, name, lo, hi, rgb, parent=None, emit=False):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        c = [(a + b) / 2 for a, b in zip(lo, hi)]
        s = [b - a for a, b in zip(lo, hi)]
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(c, None, s))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("va2_" + name, rgb, emit=emit))
        ob = bpy.data.objects.new(name, me)
        ob.parent = parent
        sc.collection.objects.link(ob)
        return ob

    def place(sc, coll, loc=(0, 0, 0), s=1.0, counter=False, rz=0.0):
        e = bpy.data.objects.new("inst_" + coll, None)
        e.instance_type = "COLLECTION"
        e.instance_collection = bpy.data.collections[coll]
        e.location = loc
        e.scale = (s, s, s)
        e.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(e)
        return e

    def build_v1_standard(mats):
        """the shipped v1 figures, rebuilt in memory from hac_shopkeepers_v1 (read-only) for the line-up"""
        for v in ("standard", "premium"):
            coll = bpy.data.collections.new("v1_" + v)
            for p in V1.ORDER:
                b = K.Builder("v1_" + V1.oname(v, p), V1.PIECES[p][0])
                V1.BUILD[v][p](b)
                b.finish(coll, mats)

    def import_booth():
        """the Garden Stall (art/export/decor_v1/obj/dc_garden_stall.obj, read only) as a collection"""
        path = os.path.join(PROJ, "art", "export", "decor_v1", "obj", "dc_garden_stall.obj")
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new("booth")
        img = bpy.data.images.load(os.path.join(PROJ, "art", "export", "decor_v1", "hac_decor_palette.png"),
                                   check_existing=True)
        m = bpy.data.materials.new("va2_booth")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bs.inputs["Roughness"].default_value = 0.95
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = img
        tx.interpolation = "Closest"
        nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
        nt.links.new(bs.outputs[0], out.inputs["Surface"])
        for o in new:
            for uc in list(o.users_collection):
                uc.objects.unlink(o)
            coll.objects.link(o)
            if o.type == "MESH":
                for i in range(len(o.data.materials)):
                    o.data.materials[i] = m
        return coll

    def cam_text(sc, co, text, half_w, half_h, size):
        cu = bpy.data.curves.new("cap", "FONT")
        cu.body = text
        cu.size = size
        cu.align_x, cu.align_y = "LEFT", "BOTTOM"
        ob = bpy.data.objects.new("cap", cu)
        ob.data.materials.append(K.flat_material("va2_caption", (0.08, 0.1, 0.16), emit=True))
        ob.visible_shadow = False
        ob.parent = co
        ob.location = (-half_w + 0.12, -half_h + 0.1, -3.0)
        sc.collection.objects.link(ob)
        return ob

    def ortho(co, scale_, res, caption=None, size=0.26):
        co.data.type = "ORTHO"
        co.data.ortho_scale = scale_
        if caption:
            big = max(res)
            cam_text(sc_of(co), co, caption, scale_ * res[0] / big / 2, scale_ * res[1] / big / 2, size)

    def sc_of(ob):
        return ob.users_scene[0]

    def fov_camera(co, deg):
        co.data.sensor_fit = "VERTICAL"
        co.data.angle_y = math.radians(deg)

    def load_px(p):
        import numpy as np
        img = bpy.data.images.load(p, check_existing=False)
        a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        a = a.reshape(img.size[1], img.size[0], 4)
        bpy.data.images.remove(img)
        return a

    def save_px(arr, path):
        out = bpy.data.images.new("va2_out", arr.shape[1], arr.shape[0], alpha=False)
        out.pixels.foreach_set(arr.ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return path

    def grid(rows, path, remove=True):
        """stitch rows of tiles (top row first); tiles are arrays or png paths"""
        import numpy as np
        arr_rows, width = [], 0
        for items in rows:
            tiles = []
            for it in items:
                if isinstance(it, str):
                    a = load_px(it)
                    if remove:
                        os.remove(it)
                    it = a
                tiles.append(it)
            row = np.concatenate(tiles, axis=1)
            width = max(width, row.shape[1])
            arr_rows.append(row)
        padded = [r if r.shape[1] == width else
                  np.concatenate([r, np.ones((r.shape[0], width - r.shape[1], 4), dtype=np.float32)], axis=1)
                  for r in arr_rows]
        return save_px(np.concatenate(list(reversed(padded)), axis=0), path)

    def still(obs, path, clip, t, res, target, dist, elev, az, ortho_scale=None, caption=None, fov=None,
              floor=(0.86, 0.9, 0.94), booth=False, extra=None, samples=24, counter=True, cap_size=0.26):
        assign(obs, clip)
        sc = render_scene("va2_still", res, floor=floor, samples=samples)
        if booth:
            place(sc, "booth")
            place(sc, "gardener", (0.0, -0.7, 0.3), LAY["f"])
        else:
            place(sc, "gardener", counter=counter)
        if extra:
            extra(sc)
        sc.frame_set(int(round(t * FPS)))
        co = K.persp_camera(sc, target, dist, elev, az)
        if fov:
            fov_camera(co, fov)
        if ortho_scale:
            ortho(co, ortho_scale, res, caption, cap_size)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path, co

    TUR = [("front", 0.0), ("three-quarter", 35.0), ("side", 90.0), ("back", 180.0)]
    STRIP = {
        "idle": [0.0, 1.75, 2.95, 3.55, 3.8, 4.05, 4.5, 5.25],
        "greet": [0.0, 0.15, 0.3, 0.46, 0.6, 0.8, 0.98, 1.2],
        "thanks": [0.0, 0.14, 0.26, 0.4, 0.54, 0.68, 0.95, 1.3],
        "shrug": [0.0, 0.15, 0.32, 0.6, 0.95, 1.1, 1.32, 1.5],
        "action": [0.0, 0.7, 1.0, 1.2, 1.6, 2.3, 3.0, 4.6],
    }
    PITCHES = (6, 20, 30)   # camera pitch down (degrees); the game camera looks down 15 to 35
    KEYFRAME = [("rest", "idle", 0.0), ("greet", "greet", 0.7), ("thanks", "thanks", 0.54), ("shrug", "shrug", 0.6),
                ("action", "action", 3.0)]

    def renders(obs, mats):
        os.makedirs(EVID, exist_ok=True)
        os.makedirs(SCRATCH, exist_ok=True)
        out = []
        tgt = (0.0, 0.5, 2.45)
        # turnaround of the rest pose (counter top drawn under the pot)
        tiles = []
        for name, az in TUR:
            p, _ = still(obs, os.path.join(SCRATCH, "_tur_%s.png" % name), "idle", 0.0, (380, 520), tgt, 30.0, 6.0,
                         az, ortho_scale=6.0, caption="garden rest, %s" % name, cap_size=0.24)
            tiles.append(p)
        out.append(grid([tiles], os.path.join(EVID, "VA2_turnaround_rest_front_34_side_back.png")))
        # line-ups beside the v1 Standard (front ortho; the camera looks along -Y, so +X is on the image's LEFT)
        build_v1_standard(mats)
        for tag, sv, sg, line, cap in (
                ("game_scale", GAME_HEIGHT / V1_HEIGHT, LAY["f"], GAME_HEIGHT,
                 "as the game shows them: v1 Standard and Premium 6.7 (red line), garden %.2f   |   Standard   |   "
                 "Premium   |   garden" % GARDEN_GAME_HEIGHT),
                ("model_scale", 1.0, 1.0, V1_HEIGHT,
                 "model units   red line: v1 height 5.12   |   Standard   |   Premium   |   garden (%.2f)" % LAY["H"])):
            def extra(sc, sv=sv, sg=sg, line=line):
                place(sc, "v1_standard", (3.4 * sv, 0, 0), sv)
                place(sc, "v1_premium", (0.0, 0, 0), sv)
                box_ob(sc, "line", (-6.6 * sv, -2.4, line - 0.015), (6.0 * sv, -2.38, line + 0.015),
                       (0.85, 0.15, 0.2), emit=True)
                place(sc, "gardener", (-3.6 * sv, 0.9 * sv, 0), sg)
            assign(obs, "idle")
            sc = render_scene("va2_line", (1500, 900), floor=(0.86, 0.9, 0.94))
            extra(sc)
            sc.frame_set(0)
            co = K.persp_camera(sc, (-0.4 * sv, 0.0, line * 0.56), 60.0, 0.0, 0.0)
            ortho(co, line * 2.3, (1500, 900), cap, 0.2 * line / 5.12)
            p = os.path.join(EVID, "VA2_lineup_beside_v1_standard_%s.png" % tag)
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            out.append(p)
        # play distance: she stands in the open; a plain box where the booth front would be (0.7 studs behind her
        # heels, counter height); camera 40 studs from her chest, vertical field of view 70 (Roblox default), at
        # three pitches. Each tile is a crop around her at TRUE pixels (and a x2 nearest copy per pitch).
        import numpy as np
        res = (1280, 720)
        f = LAY["f"]
        chest = (0.0, 0.0, 2.6 * f)
        heel = 0.75 * f + 0.7
        all_rows = []
        for pitch in PITCHES:
            crops = []
            for lab, clip, t in KEYFRAME:
                p = os.path.join(SCRATCH, "_play_%d_%s.png" % (pitch, clip))
                assign(obs, clip)
                sc = render_scene("va2_play", res, floor=(0.62, 0.66, 0.62), samples=32)
                place(sc, "gardener", (0.0, 0.0, 0.0), f)
                box_ob(sc, "booth_front", (-6.0, -heel - 1.6, 0.0), (6.0, -heel, 2.54), (0.43, 0.6, 0.42))
                sc.frame_set(int(round(t * FPS)))
                co = K.persp_camera(sc, chest, 40.0, float(pitch), 15.0)
                fov_camera(co, 70)
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                a = load_px(p)
                os.remove(p)
                cx, cy, w2, h2 = res[0] // 2, res[1] // 2, 75, 70
                crops.append(a[cy - h2:cy + h2, cx - w2:cx + w2].copy())
            all_rows.append(crops)
            big = [[np.repeat(np.repeat(c, 2, axis=0), 2, axis=1) for c in crops]]
            out.append(grid(big, os.path.join(EVID, "VA2_fix1_play40_fov70_pitch%02ddown_rest_greet_thanks_shrug_action_x2.png"
                                                % pitch), remove=False))
        out.append(grid(all_rows, os.path.join(EVID, "VA2_fix1_play40_fov70_pitch06_20_30_rows_true_pixels.png"),
                        remove=False))
        # one strip per clip (three-quarter ortho, the counter top drawn)
        for clip, times in STRIP.items():
            paths = []
            for i, t in enumerate(times):
                p, _ = still(obs, os.path.join(SCRATCH, "_strip_%s_%d.png" % (clip, i)), clip, t, (190, 280),
                             (0.0, 0.5, 2.55), 30.0, 8.0, 28.0, ortho_scale=6.2, caption="%s %.2fs" % (clip, t),
                             samples=16, cap_size=0.32)
                paths.append(p)
            out.append(grid([paths], os.path.join(EVID, "VA2_strip_%s.png" % clip)))
        # close-ups of the action's prop beats (front three-quarter)
        paths = []
        for i, t in enumerate([0.0, 1.2, 1.6, 2.3, 2.6, 3.0, 4.0]):
            p, _ = still(obs, os.path.join(SCRATCH, "_close_%d.png" % i), "action", t, (216, 260),
                         (0.3, 1.3, 2.5), 30.0, 10.0, 20.0, ortho_scale=2.6, caption="action %.2fs" % t,
                         samples=16, cap_size=0.11)
            paths.append(p)
        out.append(grid([paths], os.path.join(EVID, "VA2_action_closeup_pot_can_flower.png")))
        return out

    def save_blend(sc):
        if bpy.context.window:
            bpy.context.window.scene = sc
        sc.frame_start, sc.frame_end = 0, int(7.0 * FPS)
        sc.frame_set(0)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)

    def main(mode):
        sc, coll, obs, mats = build()
        result = {"tris": stats(obs), "height": round(LAY["H"], 4), "f": round(LAY["f"], 4)}
        if mode == "stats":
            return result
        if mode == "all":
            man = convert(export(sc, obs))
            result.update({"manifestHeight": man["characters"][CHAR]["height"],
                           "size": man["characters"][CHAR]["size"]})
        parent_pieces(obs)
        author(obs)
        result["solved"] = SOLVED
        motion = read_back()
        motion["poseCheck"] = verify(sc, obs, motion)
        result["poseCheck"] = motion["poseCheck"]
        if mode == "all":
            write_text(MOTION_JSON, json.dumps(motion, indent=1) + "\n")
            write_text(MOTION_LUAU, motion_luau(motion))
            result["clearance"] = check()
        if mode in ("all", "look"):
            result["renders"] = renders(obs, mats)
        if mode == "all":
            save_blend(sc)
        return result


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[gardener] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
