"""Hatch a City - vendor figures v3, the GARDENER (`garden`, the Garden Stall's seller), M15 Part B worker VN3.

Built ON the approved v3 figure kit (art/blender/hac_vendors_v3.py, VN1, gate G1 approved 2026-11-22), which is
IMPORTED READ-ONLY: its figure numbers, maths, two-bone IK, carry / hold, key baking, mesh exporter + converter,
manifest writer, motion read-back and Blender verify, self-intersection boxes test (obb_sep) and render helpers are
reused. This file registers `garden` in the kit's tables at import time, points every output path at its own folders
and overrides the few kit functions that hard-code the Standard seller or the Egg Shop counter (listed in
docs/m15/VN3_vendor_gardener.md, "Kit changes the lead should fold in later"). The kit's files and its export stay
byte-identical; nothing of `standard` is rebuilt here.

Contract: docs/M15_PART_B_CONTRACT.md. Plan: docs/M15_PART_B_PLAN.md section 2. Report: docs/m15/VN3_vendor_gardener.md.

THE GARDENER (shown size, scale factor 1.0, head top 6.70, straw hat crown above it); Blender design axes: x = her
right, y = forward (toward the customer, Roblox -Z), z = up; origin = ground between the feet.
  Body    legs, rubber boots, pelvis + her plant stand with the clay pot and the sprout (never moves)
  Torso   cream shirt, leaf-green overall bib with the trowel in its pocket, neckerchief
  Head    head, face, dark hair with two puffs, the wide straw sun hat (head top 6.70, crown top 7.12)
  ArmR/L  upper arms (rolled cream sleeves)
  ForeR/L forearm + hand
  Can     her blue watering can: a CHILD of ForeR, pivot = the hand centre (her fist holds its top handle); its keys
          keep it upright (or tip it in the pour). Being a child of the hand, it can never fly off on an interrupt
  Flower  the bloom, hidden inside the bud at rest (scaled piece: opens in `action`)
  Drops   three water drops, hidden inside the pot at rest (scaled piece: fall in `action`)
10 pieces (the game's CharacterPose cap today is 10).

THE STALL: she stands IN THE OPEN in front of the Garden Stall booth (decor_v1/dc_garden_stall), at the v2 spot
(VendorStand_garden * CharacterPose.GARDEN_OPEN = world (-265, 0, -25.9), facing +Z, the street). Every stall part
within about 7 studs was read in the lane Studio HatchACity_pb_vendors.rbxlx (EDIT, read-only) and from the shipped
booth mesh; GARDEN_STALL below holds them as boxes in her frame, with the four rules adapted to this stall.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_vendors_v3_garden.py -- <mode>       (stats | all | export | look | strips)
Plain Python 3 (no numpy needed):
  python art/blender/hac_vendors_v3_garden.py --check     the kit's checks on this export + the garden stall's
                                                          clearance, the figure against itself, the game's blends
  python art/blender/hac_vendors_v3_garden.py --v2        TODAY's v2 gardener (gardener_v1, read only) through its
                                                          clips against the same stall table (proves the table)
  python art/blender/hac_vendors_v3_garden.py --clips     author the clips and print reach / can tilt / solver results
"""
import os, sys, json, math, gzip

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_vendors_v3 as V            # noqa: E402  THE KIT (VN1), read-only; registered into below
K = V.K

from hac_vendors_v3 import (vadd, vsub, vmul, vlen, vnorm, vcross, vdot, bl2rbx, rbx2bl, RF, mid, mmul, mT, mR,  # noqa
                            minv, mapply, mtrans, frame, euler_of, key, sample, pose, scalar, path_eval, ik_solve,
                            arm_rbx, grip_rest, read_mesh_geo, _tri_box, _depth_in, obb_sep, carry, hold, ik_arm,
                            new_tracks, world_point, L1, L2, WAIST, NECK, HEAD_TOP, SH_X, SH_Z, FORE_W, FORE_LEN,
                            ARM_W, ARM_TOP, TORSO_W, TORSO_D, CLIP_NAMES, FPS, P)

C = "garden"
# ------------------------------------------------------------------ own output paths (the kit's stay untouched)
SET = "vendors_v3_garden"
GEN = "art/blender/hac_vendors_v3_garden.py"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-22", "m15", "VN3")
SCRATCH = os.path.join(PROJ, "VN3_scratch")
LUAU_DIR = os.path.join(EXPORT, "luau")
PALETTE_FILE = "hac_vendors_v3_garden_palette.png"
MESH_PREFIX = "rbxasset://HAC/vendors_v3_garden/"
V.SET, V.GEN, V.EXPORT, V.EVID, V.SCRATCH = SET, GEN, EXPORT, EVID, SCRATCH
V.BLEND = os.path.join(HERE, "hac_vendors_v3_garden.blend")
V.POSES = os.path.join(HERE, "hac_vendors_v3_garden_poses.json.gz")
V.MANIFEST = os.path.join(EXPORT, "manifest.json")
V.MOTION_JSON = os.path.join(EXPORT, "vendors_v3_garden_motion.json")
V.LUAU_DIR = LUAU_DIR
V.OBJ = os.path.join(EXPORT, "obj", "vendors_v3_garden.obj")
V.FBX = os.path.join(EXPORT, "fbx", "vendors_v3_garden.fbx")
V.RBX = os.path.join(EXPORT, "rbxmesh")
V.PALETTE_FILE, V.MESH_PREFIX = PALETTE_FILE, MESH_PREFIX
V.MANIFEST_LUAU = os.path.join(LUAU_DIR, "VendorsV3ManifestGarden.luau")
STD_EXPORT = os.path.join(PROJ, "art", "export", "vendors_v3")          # read only (line-up)
V2_GARDEN = os.path.join(PROJ, "art", "export", "gardener_v1")          # read only (today's gardener)
DECOR = os.path.join(PROJ, "art", "export", "decor_v1")                 # read only (the booth)

# ------------------------------------------------------------------ palette: the kit's 26 columns, then the garden's
PALETTE = list(V.PALETTE) + [
    ("gd_skin",          "A86B47", False),   # warm brown skin (today's gardener, kept)
    ("gd_cheek",         "D9735F", False),   # cheeks on brown skin
    ("gd_hair",          "2E211C", False),   # dark hair, puffs
    ("gd_straw",         "F0CF7A", False),   # straw hat
    ("gd_straw_dark",    "D3A94E", False),   # straw weave rings, brim edge
    ("gd_overall",       "5EA858", False),   # leaf-green dungarees (today's gardener, kept)
    ("gd_overall_dark",  "3F8040", False),   # pocket, seams, hat band
    ("gd_overall_light", "86C47A", False),   # rolled hems
    ("gd_scarf",         "2F6B45", False),   # neckerchief
    ("gd_boot",          "3E6B4A", False),   # rubber boots
    ("gd_boot_dark",     "2C4D36", False),   # boot soles, cuffs
    ("gd_can",           "4E8FD6", False),   # watering can (today's blue)
    ("gd_can_dark",      "33689F", False),   # rim, rose, handle
    ("gd_water",         "3FA9F5", False),   # drops
    ("gd_clay",          "C8693F", False),   # clay pot
    ("gd_clay_dark",     "A04F2E", False),   # pot rim
    ("gd_soil",          "5A3A26", False),   # soil
    ("gd_wood",          "B98352", False),   # plant stand, trowel handle
    ("gd_wood_dark",     "8A5A33", False),
    ("gd_leaf",          "4E9A3C", False),   # sprout leaves, stem
    ("gd_leaf_light",    "7CC35C", False),   # bud
    ("gd_bloom",         "F47AA8", False),   # the flower, the hat bloom
    ("gd_metal",         "B8C2CC", False),   # trowel blade
    ("gd_water_pale",    "C8F0FF", False),   # fix round 1 (RC6 M1): the falling water, pale streaks
]
assert len(PALETTE) <= 64 and len({n for n, _, _ in PALETTE}) == len(PALETTE)
V.PALETTE = PALETTE
K.PALETTE = list(PALETTE)
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX

# ------------------------------------------------------------------ the figure: rest arms per SIDE (kit: one pair per
# character, written for hands resting on a counter). She stands in the open: her right forearm is held forward-down
# (the can hangs under the hand), her left arm hangs relaxed.
ARMS_SIDE = {C: {1: {"alpha": 6.0, "beta": 45.0}, -1: {"alpha": 4.0, "beta": 72.0}}}
_kit_arm_rest = V.arm_rest


def arm_rest(c, side):
    if c not in ARMS_SIDE:
        return _kit_arm_rest(c, side)
    a_, b_ = ARMS_SIDE[c][side]["alpha"], ARMS_SIDE[c][side]["beta"]
    a, b = math.radians(a_), math.radians(b_)
    S = [side * SH_X, 0.0, SH_Z]
    u = [0.0, math.sin(a), -math.cos(a)]
    v = [0.0, math.cos(b), -math.sin(b)]
    E = vadd(S, vmul(u, L1))
    return {"S": S, "E": E, "H": vadd(E, vmul(v, L2)), "End": vadd(E, vmul(v, FORE_LEN)), "u": u, "v": v,
            "alpha": a_, "beta": b_}


V.arm_rest = arm_rest
V.ARMS[C] = {"alpha": ARMS_SIDE[C][1]["alpha"], "beta": ARMS_SIDE[C][1]["beta"]}    # (informational; arm_rest wins)
V.HAND_FLOOR = -1e9          # the kit's counter number (hands never below the slab top) does not apply in the open
_R, _L = arm_rest(C, 1), arm_rest(C, -1)

# the watering can: its own piece, a CHILD of the right forearm (pivot = the hand centre, where her fist holds the top
# handle); its keys keep it upright whatever the arm does (Blender design coords, rest pose: it hangs under the hand)
CAN = {"c": (SH_X, 0.80), "z0": 1.52, "z1": 2.32, "r": 0.34, "r2": 0.31,
       "spout0": (SH_X, 1.06, 1.72), "spout1": (SH_X, 1.56, 2.28), "rose_len": 0.14}
_sd = vnorm(vsub(CAN["spout1"], CAN["spout0"]))
ROSE_BL = vadd(CAN["spout1"], vmul(_sd, CAN["rose_len"] + 0.02))      # the rose's face centre (where water leaves)
ROSE = bl2rbx(ROSE_BL)
# her plant stand with the clay pot and the sprout (part of Body: never moves; stands on the ground, y 0)
POT = {"c": (3.05, 0.95), "top0": 1.78, "top1": 1.90, "top_r": 0.48, "pot0": 1.90, "pot1": 2.40, "rim1": 2.50,
       "soil": 2.53, "bud": (3.05, 0.95, 3.12), "bud_r": 0.13}
HAT = {"brim0": 6.30, "brim1": 6.40, "brim_r": 1.34, "brim_fwd": 0.25, "crown_r": 0.92, "crown_r2": 0.86,
       "top": 7.10, "tip": (-1.30, 0.05, 6.35)}
# the brim is a wide disc set 0.25 forward of the head axis: 1.59 to the front, 1.32 to the sides, 1.11 to the back
# (the booth line behind her, rule R3, leaves no more); where her fingertips touch it in `greet` (left side)       # where her fingertips touch the brim in `greet` (left side)
DROPS_REST = (2.94, 0.87, 2.22)       # the drops' pivot at rest: inside the closed pot (hidden)

PIECES = {C: {
    "Body": (P((0, 0, 0)), None, False, 0.0),
    "Torso": (P((0, 0, WAIST)), "Body", False, 0.0),
    "Head": (P((0, 0, NECK)), "Torso", False, 0.0),
    "ArmR": (P(_R["S"]), "Torso", False, 0.0),
    "ArmL": (P(_L["S"]), "Torso", False, 0.0),
    "ForeR": (P(_R["E"]), "ArmR", False, 0.0),
    "ForeL": (P(_L["E"]), "ArmL", False, 0.0),
    "Can": (P(_R["H"]), "ForeR", False, 0.0),
    "Flower": (P(POT["bud"]), "Body", True, 0.0),
    "Drops": (P(DROPS_REST), "Body", True, 0.0),
}}
V.PIECES = PIECES
V.CHARS = [C]
V.LABELS = {C: "Garden Stall"}
V.CAPS = {C: 2100}
V.ORDER = {C: list(PIECES[C])}
V.TOP_RANGE = (7.05, 7.20)            # the hat's crown top (the kit's range was the Standard's bun)
_o = V.ORDER[C]
assert len(_o) <= 10 and _o[:7] == V.FIGURE_PIECES
assert all(PIECES[C][n][1] is None or _o.index(PIECES[C][n][1]) < _o.index(n) for n in _o)
assert not any(PIECES[C][m][1] in ("Flower", "Drops") for m in _o)

# ------------------------------------------------------------------ THE GARDEN STALL in her frame
# Frames: world -> hers: x = -(wx + 265) (her right = world -X), y = wy (her feet on the ground, world y 0),
# z = -(wz + 25.9) (back; forward f = -z = world +Z, the street). Booth mesh vertex v (booth model) -> hers:
# (vx - 1, vy, vz + 4.6) (booth pivot world (-264, 0, -30.5), turned 180 deg about Y). Boxes: (lo, hi) Roblox axes.
# How each was obtained: B = the booth mesh's connected components (art/export/decor_v1/rbxmesh/dc_garden_stall_Base
# .mesh, VN3_scratch/booth_components.py), equal to its generator (art/blender/hac_decor_v1.py b_garden_stall);
# S = a part read in the lane Studio (EDIT, read-only, its world AABB).
GARDEN_STALL = {
    "label": "Garden Stall (open spot in front of the booth)",
    "feet_world": (-265.0, 0.0, -25.9),
    "boxes": {   # name: (lo, hi, source, visible)
        "valance": ((-7.0, 6.50, 1.38), (5.0, 7.05, 1.46), "B: 8 pointed flaps along the awning's front edge", True),
        "awning": ((-7.0, 6.93, 1.40), (5.0, 8.15, 8.00), "B: striped awning slab, sloping 8.15 (back) to 7.05 (front)", True),
        "basket_R": ((2.84, 5.95, 1.523), (3.767, 7.05, 2.477), "B: hanging basket on her right (pot, plants, chain)", True),
        "basket_L": ((-5.76, 5.95, 1.523), (-4.84, 7.05, 2.477), "B: hanging basket on her left", True),
        "crate_ground": ((-4.104, 0.0, 0.906), (-2.696, 1.31, 2.394), "B: flower crate on the ground, her left", True),
        "counter": ((-5.0, 0.30, 2.30), (3.0, 2.84, 3.88), "B: counter body + top + kick board + battens", True),
        "counter_pots": ((-4.65, 2.84, 2.577), (2.435, 4.09, 3.571), "B: three potted plants on the counter", True),
        "deck": ((-6.6, 0.0, 2.40), (4.6, 0.30, 7.60), "B: timber deck", True),
        "post_R": ((3.97, 0.30, 2.57), (4.43, 9.44, 3.03), "B: front post + finial, her right", True),
        "post_L": ((-6.43, 0.30, 2.57), (-5.97, 9.44, 3.03), "B: front post + finial, her left", True),
        "front_beam": ((-6.2, 6.843, 2.65), (4.2, 7.143, 2.95), "B: front beam under the awning", True),
        "sign": ((-6.0, 7.36, 2.65), (4.0, 9.08, 2.92), "B: crossbar, chains, sign board (SignFace S: x -3..1, y 7.41..8.61)", True),
        "collision_box": ((-6.6, 0.0, 2.40), (4.6, 2.90, 7.60), "S: GardenStall.CollisionBox (invisible, collides)", False),
        "tree6_canopy": ((2.259, 3.70, -6.90), (7.259, 8.70, -1.90), "S: Street.Props.Tree6_Canopy, her front-right", True),
        "tree6_top": ((2.659, 6.80, -5.60), (5.659, 9.80, -2.60), "S: Street.Props.Tree6_Top", True),
        "tree6_trunk": ((4.259, 0.40, -4.90), (5.259, 4.40, -3.90), "S: Street.Props.Tree6_Trunk", True),
        "sidewalk": ((-165.0, -0.60, -10.30), (9.0, 0.40, -2.90), "S: Sidewalk_North_1, CrossingWest_LandingNorth, Sidewalk_North_2 (top 0.4)", True),
        "ground": ((-50.0, -16.0, -50.0), (50.0, -0.001, 50.0), "S: Baseplate top y 0 (terrain: no voxel within 8 studs)", True),
    },
    # the four rules of plan 2.5, adapted to an open stall (each a forbidden box in her frame; 0.05 = the kit's margin)
    "rules": {
        "R1": (((-1e3, -1e3, 2.25), (1e3, 1e3, 1e3)),
               "the booth line, low: nothing behind z 2.25 at any height (the counter top's front 2.30, posts 2.57, "
               "counter pots 2.58, deck and collider 2.40, minus 0.05) - the counter band of the Egg Shop's rule 1"),
        "R1c": (((-4.154, -1e3, 0.856), (-2.646, 1.36, 1e3)),
                "the flower crate on the ground at her left, grown by 0.05 (a second low band, rule 1 kind)"),
        "R2": (((-1e3, -1e3, -1e3), (1e3, -1e-4, 1e3)),
               "props stand ON the ground: nothing below y 0 (her plant stand's feet are at y 0.00..0.02)"),
        "R2s": (((-1e3, -1e3, -1e3), (1e3, 0.45, -2.85)),
                "the sidewalk kerb in front: nothing forward of z -2.85 below y 0.45 (kerb top 0.40)"),
        "R3": (((-1e3, 5.90, 1.33), (1e3, 1e3, 1e3)),
               "the booth line, high (the Egg Shop's wall rule): above y 5.90 nothing behind z 1.33 (the valance face "
               "1.38 with its flaps down to 6.50, the hanging baskets from 5.95 at 1.52, minus 0.05)"),
        "R5": (((2.209, 3.65, -1e3), (1e3, 1e3, -1.85)),
               "the street tree at her front-right (Tree6 canopy x >= 2.26, y >= 3.70, forward of z -1.90), grown by 0.05"),
    },
    "r4_y": 3.0,        # rule 4: every gesture meant to be read happens above y 3.0 (her waist), at its peak pose
    "head_margin": 0.20,
}
V.STALLS["garden_stall"] = GARDEN_STALL
V.STALL_OF = {C: "garden_stall"}

# ------------------------------------------------------------------ geometry helpers for the can (rest, Roblox model)
_AR = arm_rbx(C, 1)


def can_tilt(WF):
    """how far the can's up axis leans from world up (degrees), with the forearm world matrix WF; positive = toward
    its spout (pouring), negative = away from it (spout up, nothing spills)"""
    g = [WF[1][0], WF[1][1], WF[1][2]]          # world up seen in the can's own (rest) frame: R^T (0, 1, 0)
    return math.degrees(math.atan2(g[2], g[1]))  # + = toward the spout (world up leans to the can's back), - = away


def can_roll(WF):
    """the can's sideways lean (degrees, about its spout axis)"""
    g = [WF[1][0], WF[1][1], WF[1][2]]
    return math.degrees(math.atan2(g[0], g[1]))


SOLVED = []                            # diagnostics: (clip, label, hand target, pole, rose miss, can tilt)


# ------------------------------------------------------------------ clips (Roblox axes; signs as the kit:
# Torso / Head rx < 0 lean the top forward, ry < 0 turns toward her right (+X), rz > 0 tilts the top toward her left)
GRIP_TIP = 0.30          # her left fingertips (0.05 beyond the hand block's end) touch the brim in `greet`
POT_R = bl2rbx([POT["c"][0], POT["c"][1], 0.0])
HAT_TIP = bl2rbx(HAT["tip"])
CAN_PIV = bl2rbx(_R["H"])


def hand_rest(side, grip=0.0):
    return grip_rest(C, side, grip)


def rest_in_torso(tr, side, t, off=(0.0, 0.0, 0.0)):
    """the rest hand (+ off, torso frame) carried by the torso as keyed at t: an arm that "rests" while she turns"""
    W, _ = pose(C, V.piece_table(C), tr, t)
    return mapply(W["Torso"], vadd(hand_rest(side), list(off))), mapply(V.mrot(W["Torso"]), arm_rbx(C, side)["q0"])


def can_rot(yaw, tilt, roll=0.0):
    """the can's rotation in the model frame: heading `yaw` (deg, as the torso's ry: < 0 = toward her right), leaning
    `tilt` deg toward its spout (+) or away from it (-)"""
    return mmul(mR((0, yaw, 0)), mR((-tilt, 0, -roll)))    # roll > 0: its bottom swings out to her right


def bake_can(tr, d, tilt_fn=None, yaw_fn=None, roll_fn=None):
    """the Can's keys over the whole clip: it hangs from her fist (pivot at the hand centre) and keeps the heading of
    her torso, upright unless tilt_fn says otherwise; dense keys (every 0.02 s, more where it turns fast)"""
    tilt_fn = tilt_fn or (lambda t: 0.0)
    roll_fn = roll_fn or (lambda t: 0.0)
    yaw_fn = yaw_fn or (lambda t: sample(tr["Torso"], t)[1][1])

    def fn(t, W):
        at = mapply(W["ForeR"], CAN_PIV)
        return mmul(mmul(mT(at), can_rot(yaw_fn(t), tilt_fn(t), roll_fn(t))), mT(vmul(CAN_PIV, -1)))
    V.bake_world(C, tr, "Can", 0.0, d, fn, step=V.HOLD_STEP)
    # the first and the last key are rest exactly (the arm and the torso are at rest there)
    for k in (tr["Can"][0], tr["Can"][-1]):
        assert max(abs(x) for x in k["pos"] + k["rotDeg"]) < 1e-3, k
        k["pos"], k["rotDeg"] = [0, 0, 0], [0, 0, 0]


def hand_for_rose(rose_target, yaw, tilt, roll=0.0):
    """the hand centre that puts the can's rose at rose_target with the can at (yaw, tilt)"""
    return vsub(rose_target, mapply(V.mrot(can_rot(yaw, tilt, roll)), vsub(ROSE, CAN_PIV)))


IDLE_UP = RF(1.45, 4.45, 1.40)         # her fist in the fidget (the can hangs below it); found by VN3_scratch/search_idle.py
IDLE_POLE = [0.8, -0.6, 0.3]


def g_idle():
    """breathing sway; ONE fidget (2.4-5.3 s): she lifts her can up in front of her chest, tips its top toward her and
    peeks into it, gives it two small swirls (is there water left?), lowers it. Nothing is carried: the can hangs from
    her fist (a child piece of her forearm)"""
    d = 7.0
    tr = new_tracks(C, d)
    tr["Torso"] = [key(0), key(1.2, rot=(-1.0, 0, 0.8)), key(2.4, rot=(-0.3, 0, 0)), key(3.0, rot=(-3, -2, 0)),
                   key(4.4, rot=(-3, -2, 0)), key(5.2, rot=(0, 0, 0)), key(6.2, rot=(-1.0, 0, -0.8)), key(d)]
    tr["Head"] = [key(0), key(1.0, rot=(2, 0, -2)), key(2.4), key(3.0, rot=(-14, -12, -4)), key(3.5, rot=(-16, -14, -6)),
                  key(4.0, rot=(-14, -12, -2)), key(4.5, rot=(-10, -8, 0)), key(5.2), key(6.2, rot=(1, 4, 2)), key(d)]
    up = list(IDLE_UP)                     # her fist in front of her chest; the can hangs below it
    swirl = [(3.25, 0.03, 0.0), (3.45, -0.08, -0.10), (3.65, -0.16, -0.03), (3.85, -0.08, 0.03), (4.05, 0.03, 0.0),
             (4.25, -0.08, -0.10)]         # two swirls about 0.19 x 0.13 studs (bigger ones reach the tree's rule zone or her shirt)
    pole = list(IDLE_POLE)
    mid_ = vadd(hand_rest(1), [0.20, 0.60, -0.45])            # out and forward first, clear of her shirt
    wps = [(0.0, "rest", "linear"), (2.4, "rest", "sine_inout"), (2.72, mid_, "sine_inout"), (3.0, up, "sine_inout")]
    wps += [(t, vadd(up, [x, 0.0, z]), "sine_inout") for t, x, z in swirl]
    wps += [(4.5, up, "sine_inout"), (4.9, mid_, "sine_inout"), (5.3, "rest", "linear"), (d, "rest", "linear")]
    ik_arm(C, tr, 1, wps, [(0.0, "rest", "linear"), (2.4, "rest", "sine_inout"), (2.72, "rest", "sine_inout"), (3.0, pole, "linear"),
                           (4.5, pole, "sine_inout"), (4.9, "rest", "sine_inout"), (5.3, "rest", "linear"), (d, "rest", "linear")],
           clip="idle", step=V.HOLD_STEP)
    ik_arm(C, tr, -1, [(0.0, "rest", "linear"), (d, "rest", "linear")], clip="idle")
    bake_can(tr, d, scalar([(0.0, 0.0, "linear"), (2.6, 0.0, "sine_inout"), (3.1, -28.0, "linear"), (4.4, -28.0, "sine_inout"),
                            (5.0, 0.0, "linear"), (d, 0.0, "linear")]))
    return d, True, tr, []


def g_greet():
    """a hat tip and a wave: her left fingertips touch the brim while she dips her head, then her hand goes up and out
    beside her head and waves twice; the can hand stays down"""
    d = 1.2
    tr = new_tracks(C, d)
    tr["Torso"] = [key(0), key(0.35, rot=(-2, 0, 0)), key(0.7, rot=(-1, 0, 3)), key(1.0, rot=(0, 0, 1)), key(d)]
    tr["Head"] = [key(0), key(0.22), key(0.36, rot=(-12, 0, 0)), key(0.50, rot=(-2, 0, -4)), key(0.75, rot=(0, 4, -9)),
                  key(0.95, rot=(0, 2, -6)), key(d)]
    tip = lambda t: world_point(C, tr, "Head", t, HAT_TIP)           # the brim point as her head dips
    pole = [-1.0, -0.4, 0.2]
    a, b = RF(-2.35, 6.25, 0.55), RF(-2.75, 6.05, 0.45)
    wps = [(0.0, "rest", "sine_inout"), (0.14, vadd(hand_rest(-1, GRIP_TIP), [-0.45, 1.6, -0.2]), "sine_inout"),
           (0.22, vadd(tip(0.22), [-0.10, -0.06, 0.0]), "sine_inout"), (0.28, tip(0.28), "linear"), (0.32, tip(0.32), "linear"),
           (0.36, tip(0.36), "linear"), (0.42, tip(0.42), "sine_inout"), (0.56, a, "sine_inout"), (0.70, b, "sine_inout"),
           (0.84, a, "sine_inout"), (0.98, b, "sine_inout"), (d, "rest", "linear")]
    ik_arm(C, tr, -1, wps, [(0.0, "rest", "sine_inout"), (0.14, pole, "linear"), (0.98, pole, "sine_inout"),
                            (d, "rest", "linear")], clip="greet", step=V.HOLD_STEP, grip=GRIP_TIP)
    ik_arm(C, tr, 1, [(0.0, "rest", "linear"), (d, "rest", "linear")], clip="greet")
    bake_can(tr, d)
    return d, False, tr, []


THANKS_HI = RF(1.85, 5.00, 1.10)       # her fist raised ("cheers"); the can hangs below it
THANKS_POLE = [0.85, -0.45, 0.25]
THANKS_ROLL = 20.0                     # fix round 1 (RC6 S2): the raised can swings out from her sleeve (deg)
POUR_ROLL = 18.0                       # fix round 1 (RC6 S2): the tipped can leans 18 deg out, its back off her sleeve


def g_thanks():
    """"cheers!": she raises her can toward the customer (it stays upright on her fist) and dips it twice with a
    bounce and a nod"""
    d = 1.4
    tr = new_tracks(C, d)
    tr["Torso"] = [key(0), key(0.3, rot=(-2, -4, 0)), key(0.48, rot=(-4, -4, 0), ease="quad_out"),
                   key(0.62, rot=(-1.5, -4, 0)), key(0.82, rot=(-4, -4, 0), ease="quad_out"), key(1.0, rot=(-1, -2, 0)),
                   key(1.35), key(d)]
    tr["Head"] = [key(0), key(0.3, rot=(-2, -4, -4)), key(0.48, rot=(-10, -4, -4)), key(0.62, rot=(-2, -4, 4)),
                  key(0.82, rot=(-10, -4, 4)), key(1.0, rot=(-2, 0, 0)), key(1.35), key(d)]
    hi1 = list(THANKS_HI)
    lo1 = vadd(hi1, [0.0, -0.26, 0.05])
    pole = list(THANKS_POLE)
    mid_ = vadd(hand_rest(1), [0.10, 0.70, -0.25])
    ik_arm(C, tr, 1, [(0.0, "rest", "sine_inout"), (0.15, mid_, "sine_out"), (0.30, hi1, "back_out"), (0.48, lo1, "quad_in"),
                      (0.62, hi1, "back_out"), (0.82, lo1, "quad_in"), (0.98, hi1, "sine_inout"), (1.20, mid_, "sine_inout"),
                      (1.40, "rest", "linear")],
           [(0.0, "rest", "sine_inout"), (0.30, pole, "linear"), (0.98, pole, "sine_inout"), (1.40, "rest", "linear")],
           clip="thanks", step=V.HOLD_STEP)
    lh = RF(-1.98, 3.78, 1.05)
    ik_arm(C, tr, -1, [(0.0, "rest", "linear"), (0.32, lh, "sine_inout"), (0.98, lh, "sine_inout"),
                       (1.40, "rest", "linear")],
           [(0.0, "rest", "sine_inout"), (0.32, [-0.8, -0.8, 0.3], "linear"), (0.98, [-0.8, -0.8, 0.3], "sine_inout"),
            (1.4, "rest", "linear")], clip="thanks")
    bake_can(tr, d, scalar([(0.0, 0.0, "sine_inout"), (0.30, -8.0, "linear"), (0.98, -8.0, "sine_inout"), (1.4, 0.0, "linear")]),
             roll_fn=scalar([(0.0, 0.0, "sine_inout"), (0.30, THANKS_ROLL, "linear"), (0.98, THANKS_ROLL, "sine_inout"),
                             (1.4, 0.0, "linear")]))
    return d, False, tr, []


def g_shrug():
    """shoulders up, her free (left) forearm out, head tilt; the can hand lifts a little, the can stays upright"""
    d = 1.5
    tr = new_tracks(C, d)
    lift = scalar([(0.0, 0.0, "sine_inout"), (0.38, 0.1, "linear"), (1.0, 0.1, "sine_inout"), (1.4, 0.0, "linear")])
    tr["Torso"] = [key(0), key(0.38, rot=(-0.5, 0, 2)), key(1.0, rot=(-0.5, 0, 2)), key(1.4), key(d)]
    tr["Head"] = [key(0), key(0.38, rot=(-3, 0, 14)), key(1.0, rot=(-3, 0, 12)), key(1.4), key(d)]
    o1, o2 = RF(-2.85, 4.62, 0.75), RF(-2.8, 4.55, 0.75)
    pr = [-0.15, -1.0, 0.4]
    ik_arm(C, tr, -1, [(0.0, "rest", "linear"), (0.12, vadd(hand_rest(-1), [-0.1, 0.4, 0.0]), "sine_inout"),
                       (0.38, o1, "linear"), (1.0, o2, "sine_inout"), (1.28, vadd(hand_rest(-1), [-0.1, 0.4, 0.0]), "sine_out"),
                       (1.4, "rest", "linear"), (1.5, "rest", "linear")],
           [(0.0, "rest", "sine_inout"), (0.38, pr, "linear"), (1.0, pr, "sine_inout"), (1.4, "rest", "linear"),
            (1.5, "rest", "linear")], clip="shrug", lift=lift)
    rr = vadd(hand_rest(1), [0.05, 0.25, -0.15])          # up and a little forward: clear of her plant stand
    ik_arm(C, tr, 1, [(0.0, "rest", "linear"), (0.38, rr, "sine_inout"), (1.0, rr, "sine_inout"), (1.4, "rest", "linear"),
                      (1.5, "rest", "linear")], clip="shrug", lift=lift)
    bake_can(tr, d)
    return d, False, tr, []


ACTION_T = {"turn": 0.55, "pre": 0.70, "tip": 0.85, "pass1": (0.90, 1.25), "pass2": (1.33, 1.68), "held": 1.70,
            "untip": 1.84,     # fix round 1: the can is tipped 0.70-1.84 only (its hand window, 1.14 s)
            "open": (2.95, 3.3), "close": (4.15, 4.55)}     # the flower stays fully open 0.85 s (RC5: key moments >= 0.85 s)
BLOOM = (7.0, 3.0, 7.0)        # fix round 1 (RC6 S1): 1.33 studs across (was 5.8), tilted 45 deg toward the street,
BLOOM_ROT = (-45.0, 0.0, 0.0)  # 0.22 higher (its tilted lower edge stays above the waist line, rule 4)
BLOOM_POS = (0.0, 0.32, 0.0)
ROSE_AT = [POT_R[0] - 0.18, 3.70, POT_R[2] - 0.24]   # fix round 1 (RC6 M1, S3, S2): the rose 0.15 higher (was 3.55),
#                         0.30 from the bud's axis (was 0.17) on its STREET side: the streaks miss the bud and leaves, fall in
#                         view of the customer, and the can keeps off her torso and sleeve
POUR_POLE = [0.9, -0.15, 0.3]   # fix round 1 (RC6 S2): her right elbow a little higher in the pour (was -0.4)
DROP_SC = (1.4, 3.4, 1.4)      # fix round 1 (RC6 M1): thin pale falling streaks (each about 0.11 x 0.41 studs)
POUR_TILT = 45.0


def g_action():
    """WATERS HER PLANT: turns to the pot beside her, lifts the can over it, tips it 45 deg, two showers of drops fall
    on the soil, she sets the can level and takes it back, the flower opens, she turns to the customer with a happy
    fist and a nod, the flower closes again (it settles for the next customer), back to rest"""
    d = 4.6
    tr = new_tracks(C, d)
    A = ACTION_T
    soil = POT["soil"]
    th = -26.0
    tr["Torso"] = [key(0), key(A["turn"], rot=(-5, th, 0)), key(A["untip"], rot=(-5, th, 0)), key(2.45, rot=(-3, th * 0.6, 0)),
                   key(2.85, rot=(0, 1, 0)), key(3.4, rot=(0, 1, 0)), key(3.95, rot=(0, 0, 0)), key(d)]   # fix round 1: square to the customer (was -6): her right hand clear of the bloom
    tr["Head"] = [key(0), key(A["turn"], rot=(-14, -14, 0)), key(A["untip"], rot=(-15, -14, 0)),
                  key(2.45, rot=(-10, -10, 0)), key(2.85, rot=(-2, 12, 0)), key(3.0, rot=(-10, 12, 0)),
                  key(3.15, rot=(0, 12, 0)), key(3.3, rot=(-9, 10, 0)), key(3.5, rot=(0, 6, 0)), key(3.95), key(d)]
    # the can's heading during the pour points its spout at the pot (from her right shoulder), not along her torso
    sh = bl2rbx(arm_rest(C, 1)["S"])
    yaw_pot = -math.degrees(math.atan2(POT_R[0] - sh[0], -(POT_R[2] - sh[2])))
    rose_at = list(ROSE_AT)
    Tt = hand_for_rose(rose_at, yaw_pot, POUR_TILT, POUR_ROLL)
    Ts = hand_for_rose(vadd(rose_at, [0.0, 0.06, 0.0]), yaw_pot, POUR_TILT - 8.0, POUR_ROLL)
    Tl = vadd(hand_for_rose(rose_at, yaw_pot, 0.0), [0.0, 0.35, 0.0])  # the can level, 0.35 above the pouring place
    via = vadd(hand_rest(1), [0.10, 1.10, -0.20])                   # up first, then over the pot (never through it)
    pole = list(POUR_POLE)
    back, qb = rest_in_torso(tr, 1, 2.85, (0.0, 0.10, 0.0))
    q240 = pole
    ik_arm(C, tr, 1, [(0.0, "rest", "sine_inout"), (0.30, via, "sine_inout"), (A["turn"], Tl, "sine_inout"),
                      (A["pre"], Tl, "sine_inout"), (A["tip"], Tt, "sine_inout"), (1.05, Ts, "sine_inout"),
                      (1.25, Tt, "sine_inout"), (1.45, Ts, "sine_inout"), (A["held"], Tt, "sine_inout"),
                      (A["untip"], Tl, "sine_inout"), (2.40, via, "sine_inout"),
                      (2.85, back, "sine_inout"), (3.95, "rest", "linear"), (d, "rest", "linear")],
           [(0.0, "rest", "sine_inout"), (0.30, pole, "linear"), (A["turn"], pole, "linear"), (A["untip"], pole, "sine_inout"),
            (2.40, q240, "sine_inout"), (2.85, qb, "linear"), (d, "rest", "linear")], clip="action", step=V.HOLD_STEP)
    tilt = scalar([(0.0, 0.0, "linear"), (A["pre"], 0.0, "sine_inout"), (A["tip"], POUR_TILT, "sine_inout"),
                   (1.05, POUR_TILT - 8.0, "sine_inout"), (1.25, POUR_TILT, "sine_inout"), (1.45, POUR_TILT - 8.0, "sine_inout"),
                   (A["held"], POUR_TILT, "sine_inout"), (A["untip"], 0.0, "linear"), (d, 0.0, "linear")])
    yaw = scalar([(0.0, 0.0, "sine_inout"), (A["turn"], yaw_pot * 0.5, "sine_inout"), (A["pre"], yaw_pot, "linear"), (A["held"], yaw_pot, "sine_inout"), (A["untip"], yaw_pot * 0.5, "sine_inout"),
                  (2.85, 1.0, "sine_inout"), (3.95, 0.0, "linear"), (d, 0.0, "linear")])
    fist = RF(-1.72, 4.72, 1.0)
    # her left arm a little out from her side while she turns, then the happy fist, back to rest at 3.95
    l1, ql = rest_in_torso(tr, -1, A["turn"], (-0.30, 0.05, 0.0))
    l2, _ = rest_in_torso(tr, -1, A["untip"], (-0.30, 0.05, 0.0))
    l0, _ = rest_in_torso(tr, -1, 2.65, (-0.15, 0.0, 0.0))
    l4, _ = rest_in_torso(tr, -1, 2.80, (-0.35, 0.40, -0.20))
    l3, _ = rest_in_torso(tr, -1, 3.65, (-0.35, 0.45, -0.20))     # fix round 1: down past her side, not across her shirt
    ik_arm(C, tr, -1, [(0.0, "rest", "sine_inout"), (A["turn"], l1, "linear"), (A["untip"], l2, "sine_inout"),
                       (2.65, l0, "sine_inout"), (2.80, l4, "sine_inout"), (2.95, fist, "back_out"), (3.35, vadd(fist, [0.0, 0.08, 0.0]), "sine_inout"),
                       (3.65, l3, "sine_inout"), (3.95, "rest", "linear"), (d, "rest", "linear")],
           [(0.0, "rest", "sine_inout"), (A["turn"], ql, "linear"), (2.65, ql, "sine_inout"), (2.95, [-0.9, -0.7, 0.3], "linear"),
            (3.35, [-0.9, -0.7, 0.3], "sine_inout"), (3.95, "rest", "linear"), (d, "rest", "linear")], clip="action")
    roll = scalar([(0.0, 0.0, "linear"), (A["pre"], 0.0, "sine_inout"), (A["tip"], POUR_ROLL, "linear"),
                   (A["untip"], POUR_ROLL, "sine_inout"), (2.05, 0.0, "linear"), (d, 0.0, "linear")])
    bake_can(tr, d, tilt, yaw, roll)
    # the drops: hidden in the pot, at the rose for each pass, falling to the soil, back into the soil
    piv = bl2rbx(DROPS_REST)
    keys = [key(0, ease="constant")]
    for (t0, t1) in (A["pass1"], A["pass2"]):
        r0 = world_point(C, tr, "Can", t0, ROSE)
        top = vsub(vadd(r0, [0.0, -0.30, 0.0]), piv)                # fix round 1 (RC6 M1): 0.2 lower: the streaks
        bot = vsub([r0[0], soil - 0.22, r0[2]], piv)                 # hang under the rose and end in the soil
        hide = vsub([r0[0], soil - 0.16, r0[2]], piv)
        keys += [key(t0, pos=top, scale=(0.4, 0.4, 0.4), ease="linear"),
                 key(round(t0 + 0.05, 2), pos=vadd(top, [0.0, -0.04, 0.0]), scale=DROP_SC, ease="quad_in"),
                 key(t1, pos=bot, scale=DROP_SC, ease="linear"),
                 key(round(t1 + 0.04, 2), pos=hide, scale=(0.6, 0.6, 0.6), ease="constant")]
    keys += [key(round(A["pass2"][1] + 0.08, 2), ease="linear"), key(d)]
    tr["Drops"] = keys
    o0, o1 = A["open"]
    c0, c1 = A["close"]
    tr["Flower"] = [key(0), key(o0, ease="back_out"), key(o1, pos=BLOOM_POS, rot=BLOOM_ROT, scale=BLOOM),
                    key(c0, pos=BLOOM_POS, rot=BLOOM_ROT, scale=BLOOM), key(c1), key(d)]
    SOLVED.append(("action", "pour: can heading %.1f deg (spout at the pot), tipped %.0f deg; hand" % (yaw_pot, POUR_TILT),
                   [round(x, 3) for x in Tt], "-", 0.0, POUR_TILT))
    return d, False, tr, []


V.CLIPS = {C: {"idle": g_idle, "greet": g_greet, "thanks": g_thanks, "shrug": g_shrug, "action": g_action}}
V.GESTURE = {C: {"idle": (3.0, 4.5, ["ForeR"]), "greet": (0.56, 0.98, ["ForeL"]), "thanks": (0.30, 0.98, ["ForeR"]),
                 "shrug": (0.38, 1.0, ["ForeL"]), "action": (0.85, 1.70, ["ForeR"])}}
# rule 4 at the PEAK pose of each key gesture: the gesturing hand and any shown prop are above y 3.0
PEAKS = {C: {"idle": [(3.65, ["ForeR", "Can"], "peeks into the can")],
             "greet": [(0.32, ["ForeL"], "hat tip"), (0.70, ["ForeL"], "waves")],
             "thanks": [(0.30, ["ForeR", "Can"], "cheers 1"), (0.62, ["ForeR", "Can"], "cheers 2")],
             "shrug": [(0.7, ["ForeL"], "shrug")],
             "action": [(1.15, ["ForeR", "Can"], "pours"), (1.00, ["Drops"], "the water leaves the rose"),
                        (3.7, ["Flower"], "the flower is open"), (3.1, ["ForeL"], "happy fist")]}}
V.PEAKS = PEAKS
V.BUSY = {C: {"idle": [{"piece": "ForeR", "t0": 2.40, "t1": 5.30}]}}   # fix round 1 (RC6 S6): the peek (her
#                                        can is up 2.4-5.3 s): a one-shot that ENDS here, the game holds rest until 5.30
V._AUTHORED = None
CARRY_MAX = 1.2


def carry_windows(c, clip):
    """the windows in which a prop is away from its rest place: only the drops in the air (action), held by `Body`:
    the game snaps them back into the pot, it does not wait. The can is a child of her forearm and needs none"""
    _, _, _, holds = V.authored()[c][clip]
    out = [{"piece": h["piece"], "by": h["by"], "t0": h["t0"], "t1": h["t1"]} for h in holds]
    if clip == "action":
        # fix round 1 (RC6 S2 / S3): while the can is TIPPED it counts as held by her hand: the game waits (at most
        # 1.2 s) for a greeting or a purchase until it is level again, instead of blending the tipped can through her
        # sleeve and her hand through the bud
        out.append({"piece": "Can", "by": "ForeR", "t0": CAN_TIPPED[0], "t1": CAN_TIPPED[1]})
        out.append({"piece": "Drops", "by": "Body", "t0": ACTION_T["pass1"][0], "t1": round(ACTION_T["pass2"][1] + 0.08, 2)})
    return out


CAN_TIPPED = (0.66, ACTION_T["untip"])   # 1.18 s (<= 1.2 - 0.02, RC5 point 5): turned to the pot, tipping, tipped, untipping


V.carry_windows = carry_windows


# ------------------------------------------------------------------ Luau: module names with the id, no index module
V.LUAU_HEADER = [
    "--!strict",
    "-- GENERATED by art/blender/hac_vendors_v3_garden.py (VN3, on the v3 kit art/blender/hac_vendors_v3.py) from",
    "-- art/export/vendors_v3_garden/vendors_v3_garden_motion.json (authored as Blender actions in",
    "-- art/blender/hac_vendors_v3_garden.blend). Do not edit by hand: change the generator and re-run.",
    "-- M15 Part B (VN3): the v3 gardener `garden` (Assets.CharactersV3.garden); { order, pieces, clips } as the v3",
    "-- Standard; clips idle (loop), greet, thanks, shrug, action. Roblox axes, studs, model space of the character",
    "-- (origin = ground between the feet, front -Z).",
    "-- key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles about the pivot),",
    "--         scale (per axis about the pivot after the rotation: Flower and Drops only), ease }; values clamp outside.",
    "-- Pose (each frame, `order` order): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz))",
    "--   * CFrame.new(-pivot); world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece].",
    "-- carry = windows in which a prop is away from its rest place ({piece, by, t0, t1}; by = a hand: the game waits",
    "--   for the window's end, at most 1.2 s; by = Body: the game snaps the piece back at once).",
    "-- Split: VendorsV3MotionDataGarden (this set's index) requires VendorsV3MotionGarden (the character), which requires",
    "-- VendorsV3MotionGarden<Clip> per clip; all SIBLINGS (in src/client beside the Standard's and Premium's modules).",
]


def luau_clip(m, c, cn):
    cm = m["characters"][c]
    clip = cm["clips"][cn]
    L = list(V.LUAU_HEADER) + [f"-- This module: `{c}` clip `{cn}`.", "", "return {"]
    w = L.append
    cw = ",".join('{piece="%s",by="%s",t0=%s,t1=%s}' % (h["piece"], h["by"], V.num(h["t0"]), V.num(h["t1"]))
                  for h in carry_windows(c, cn))
    w(f"duration={V.num(clip['duration'])},loop={'true' if clip['loop'] else 'false'},carry={{{cw}}},tracks={{")
    for p in cm["order"]:
        w(f"{p}={{")
        for k in clip["tracks"][p]:
            w(f"{{t={V.num(k['t'])},pos={V.cvec(k['pos'])},rotDeg={V.cvec(k['rotDeg'])},scale={V.cvec(k['scale'])},"
              f"ease=\"{k['ease']}\"}},")
        w("},")
    w("},")
    w("}")
    return "\n".join(L) + "\n"


def luau_char(m, c):
    cm = m["characters"][c]
    L = list(V.LUAU_HEADER) + [f"-- This module: `{c}` (order, pieces; each clip is its own module).", "", "return {"]
    w = L.append
    w("order={" + ",".join(f'"{p}"' for p in cm["order"]) + "},")
    w("pieces={")
    for p in cm["order"]:
        pc = cm["pieces"][p]
        par = f'"{pc["parent"]}"' if pc["parent"] else "nil"
        sc = ",scaled=true" if PIECES[c][p][2] else ""
        w(f"{p}={{pivot={V.cvec(pc['pivot'])},parent={par}{sc}}},")
    w("},")
    w("clips={")
    for cn in CLIP_NAMES:
        w(f"{cn}=require(script.Parent.{V.mod_clip(c, cn)}),")
    w("},")
    w("}")
    return "\n".join(L) + "\n"


def luau_index(m):
    L = list(V.LUAU_HEADER) + ["-- This module: the index of THIS set (only `garden`), named with the id so it cannot collide with the",
                               "-- Standard's VendorsV3MotionData or Premium's VendorsV3MotionDataPremium in src/client.", "",
                               "return {", f"\tversion = {m['version']},", f"\tfps = {m['fps']},"]
    for c in V.CHARS:
        L.append(f"\t{c} = require(script.Parent.{V.mod_char(c)}),")
    L.append("}")
    return "\n".join(L) + "\n"


def luau_files(m):
    out = {"VendorsV3MotionDataGarden.luau": luau_index(m)}
    for c in V.CHARS:
        out[V.mod_char(c) + ".luau"] = luau_char(m, c)
        for cn in CLIP_NAMES:
            out[V.mod_clip(c, cn) + ".luau"] = luau_clip(m, c, cn)
    return out


def manifest_luau(man):
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    return ("-- GENERATED by art/blender/hac_vendors_v3_garden.py from art/export/vendors_v3_garden/manifest.json. Do "
            "not edit by hand.\n-- M15 Part B (VN3): the hac-characters/1 manifest of the v3 gardener `garden` (for "
            "studio/ImportCharacters.luau,\n-- beside VendorsV3Manifest.luau of the Standard seller).\nreturn [==["
            + compact + "]==]\n")


V.luau_clip, V.luau_char, V.luau_files, V.manifest_luau = luau_clip, luau_char, luau_files, manifest_luau


# ------------------------------------------------------------------ posing with the game's head turn
def pose_turn(c, pieces, tracks, t, yaw=0.0, order=None):
    """visual world per piece incl. scale; the game's head turn: yaw added on `Head` in its parent's frame
    (CFrame.Angles(0, yaw, 0) before the clip's rotation), children of Head follow"""
    order = order or V.ORDER[c]
    world, vis = {}, {}
    for p in order:
        pos, rot, scl = sample(tracks[p], t)
        piv = pieces[p]["pivot"]
        par = pieces[p]["parent"]
        base = world[par] if par else mid()
        R = mR(rot)
        if p == "Head" and yaw:
            R = mmul(mR((0, yaw, 0)), R)
        L_ = mmul(mmul(mT(vadd(piv, pos)), R), mT(vmul(piv, -1)))
        world[p] = mmul(base, L_)
        if any(abs(s - 1) > 1e-12 for s in scl):
            vis[p] = mmul(base, mmul(mmul(mmul(mT(vadd(piv, pos)), R), V.mS(scl)), mT(vmul(piv, -1))))
        else:
            vis[p] = world[p]
    return world, vis


# ------------------------------------------------------------------ geometry tables for the checks
def load_geo(mesh_dir, names, scale=1.0):
    """{piece: (unique vertices, triangles, local AABB corners)} (Roblox model space, times `scale`)"""
    geo = {}
    for p, fn in names.items():
        Pts, F = read_mesh_geo(os.path.join(mesh_dir, fn))
        Pts = [tuple(x * scale for x in q) for q in Pts]
        uniq = sorted({tuple(round(x, 5) for x in v) for v in Pts})
        lo = [min(q[i] for q in uniq) for i in range(3)]
        hi = [max(q[i] for q in uniq) for i in range(3)]
        corners = [[(lo, hi)[a][0], (lo, hi)[b][1], (lo, hi)[cc][2]] for a in (0, 1) for b in (0, 1) for cc in (0, 1)]
        geo[p] = (uniq, [tuple(Pts[i] for i in f) for f in F], corners)
    return geo


def stall_targets(st, tri=False):
    """[(name, kind, lo, hi)] of the stall's boxes and rule zones"""
    out = [(n, "box", b[0], b[1]) for n, b in st["boxes"].items()]
    out += [(n, "rule", r[0][0], r[0][1]) for n, r in st["rules"].items()]
    return out


def box_dist(p, lo, hi):
    return math.sqrt(sum(max(lo[i] - p[i], 0.0, p[i] - hi[i]) ** 2 for i in range(3)))


def aabb_of(pts):
    return [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]


def aabb_gap(a_lo, a_hi, lo, hi):
    return math.sqrt(sum(max(lo[i] - a_hi[i], 0.0, a_lo[i] - hi[i]) ** 2 for i in range(3)))


HEAD_TURN = 30.0   # the game turns Head toward a player within 14 studs; in one-shots its weight decays as exp(-6 t)
NEAR = 1.0      # margins are reported up to this distance ("1.00" = 1 stud or more)


class Worst:
    def __init__(self, targets):
        self.depth = {n: (0.0, "") for n, _, _, _ in targets}
        self.margin = {n: (NEAR, "") for n, _, _, _ in targets}
        self.tri = {n: (0, "") for n, _, _, _ in targets}

    def merge(self, o):
        for n in self.depth:
            if o.depth[n][0] > self.depth[n][0]:
                self.depth[n] = o.depth[n]
            if o.margin[n][0] < self.margin[n][0]:
                self.margin[n] = o.margin[n]
            self.tri[n] = (self.tri[n][0] + o.tri[n][0], o.tri[n][1] or self.tri[n][1])


def scan_pose(vis, geo, targets, W, tag, pieces=None, tri=False, skip_tri=()):
    """one pose against every stall box and rule zone: deepest vertex inside, closest vertex outside, triangle hits"""
    for p in (pieces or geo):
        M = vis[p]
        clo, chi = aabb_of([mapply(M, q) for q in geo[p][2]])
        pts = None
        for n, kind, lo, hi in targets:
            g = aabb_gap(clo, chi, lo, hi)
            if g >= W.margin[n][0]:
                continue
            if pts is None:
                pts = [mapply(M, v) for v in geo[p][0]]
            for q in pts:
                dp = _depth_in(q, lo, hi)
                if dp > W.depth[n][0]:
                    W.depth[n] = (dp, "%s %s" % (p, tag))
                if dp == 0.0:
                    dd = box_dist(q, lo, hi)
                    if dd < W.margin[n][0]:
                        W.margin[n] = (dd, "%s %s" % (p, tag))
                else:
                    W.margin[n] = (0.0, "%s %s" % (p, tag))
            if tri and g == 0.0 and (p, n) not in skip_tri:
                tris = [[mapply(M, x) for x in t_] for t_ in geo[p][1]]
                for t_ in tris:
                    if _tri_box(t_[0], t_[1], t_[2], lo, hi):
                        W.tri[n] = (W.tri[n][0] + 1, "%s %s" % (p, tag))
                        break
    return W


# ------------------------------------------------------------------ TODAY's v2 gardener against the stall table
def v2_measure():
    """gardener_v1 (M14, read only) as the game shows it today: f = gameHeight / height = 6.03 / 4.649, feet at
    GARDEN_OPEN; every clip every 0.01 s (+-30 deg head turn in idle), vertices against the boxes and rules; exact
    triangles every 0.05 s"""
    man = json.load(open(os.path.join(V2_GARDEN, "manifest.json"), encoding="utf-8"))["characters"]["garden"]
    mo = json.load(open(os.path.join(V2_GARDEN, "gardener_motion.json"), encoding="utf-8"))["characters"]["garden"]
    f = man["gameHeight"] / man["height"]
    order = mo["order"]
    pieces = {p: {"pivot": vmul(mo["pieces"][p]["pivot"], f), "parent": mo["pieces"][p]["parent"]} for p in order}
    geo = load_geo(os.path.join(V2_GARDEN, "rbxmesh"), {p: man["pieces"][p]["mesh"] for p in order}, scale=f)
    st = GARDEN_STALL
    targets = stall_targets(st)
    print("[VN3] TODAY's v2 gardener (art/export/gardener_v1, read only) against the garden stall table; f = %.5f "
          "(gameHeight %.2f / height %.3f); figure frame studs; depth = deepest vertex inside, margin = closest "
          "vertex outside (capped at %.2f); tri = exact triangle hits every 0.05 s" % (f, man["gameHeight"], man["height"], NEAR))
    rows = {}
    allw = Worst(targets)
    for cn in CLIP_NAMES:
        clip = mo["clips"][cn]
        tracks = {p: [dict(k, pos=vmul(k["pos"], f)) for k in clip["tracks"][p]] for p in order}
        W = Worst(targets)
        n = int(round(clip["duration"] * FPS))
        for fr in range(n + 1):
            t = fr / FPS
            for yaw in ((-30.0, 0.0, 30.0) if cn == "idle" else (0.0,)):
                _, vis = pose_turn(None, pieces, tracks, t, yaw, order=order)
                scan_pose(vis, geo, targets, W, "%s %.2f s%s" % (cn, t, (" yaw %+d" % yaw) if yaw else ""),
                          tri=(fr % 5 == 0 and yaw == 0.0))
        rows[cn] = W
        allw.merge(W)
    print("  %-14s %s" % ("part / rule", "  ".join("%-14s" % cn for cn in CLIP_NAMES)))
    for n, kind, _, _ in targets:
        cells = []
        for cn in CLIP_NAMES:
            W = rows[cn]
            cells.append(("IN %.3f" % W.depth[n][0]) if W.depth[n][0] > 0 else ("m %.2f" % W.margin[n][0]))
        print("  %-14s %s" % (n, "  ".join("%-14s" % x for x in cells)))
    print("  deepest per part / rule over all clips (where):")
    for n, kind, _, _ in targets:
        if allw.depth[n][0] > 0 or allw.tri[n][0]:
            print("    %-14s %s inside %.3f (%s), triangle hits %d (%s)" % (n, kind, allw.depth[n][0], allw.depth[n][1],
                                                                          allw.tri[n][0], allw.tri[n][1]))
        else:
            print("    %-14s %s clear, closest %.3f (%s)" % (n, kind, allw.margin[n][0], allw.margin[n][1]))
    return rows, allw


# ------------------------------------------------------------------ the v3 gardener: clearance against the stall
def my_geo(mesh_dir=None):
    mesh_dir = mesh_dir or V.RBX
    geo = load_geo(mesh_dir, {p: V.oname(C, p) + ".mesh" for p in V.ORDER[C]})
    return geo


def g_clearance(cm, geo=None):
    """every 0.01 s of every clip (all pieces; head turn +-30 deg at every 0.05 s): stall boxes and rule zones, the
    head + hat margin to the booth line, exact triangles every 0.05 s, rule 4 at the peaks, hands / can against the
    pot set"""
    geo = geo or my_geo()
    st = GARDEN_STALL
    targets = stall_targets(st)
    pcs = cm["pieces"]
    real = V.ORDER[C]
    res = {}
    pbox = prop_boxes()
    for name, clip in cm["clips"].items():
        W = Worst(targets)
        WT = Worst(targets)            # with the head turned
        n = int(round(clip["duration"] * FPS))
        prop_hits, prop_where, head_m, head_mt = 0, "", 9.0, 9.0
        round_worst = (0.0, "")
        drop_worst = (0.0, "")
        for fr in range(n + 1):
            t = fr / FPS
            _, vis = pose_turn(C, pcs, clip["tracks"], t)
            scan_pose(vis, geo, targets, W, "%.2f s" % t, pieces=real, tri=(fr % 5 == 0))

            hp = [mapply(vis[p], q) for p in ("Head",) for q in geo[p][0]]
            head_m = min(head_m, min(head_dist(q, st) for q in hp))
            if fr % 5 == 0:
                yw = HEAD_TURN if name == "idle" else HEAD_TURN * math.exp(-6.0 * t)   # the game eases it off in one-shots
                for yaw in (-yw, yw):
                    _, vt = pose_turn(C, pcs, clip["tracks"], t, yaw)
                    scan_pose(vt, geo, targets, WT, "%.2f s yaw %+d" % (t, yaw), pieces=["Head"])
                    hp = [mapply(vt[p], q) for p in ("Head",) for q in geo[p][0]]
                    head_mt = min(head_mt, min(head_dist(q, st) for q in hp))
                for p in ("ForeR", "ForeL", "Can"):   # hands and the can never enter her pot, plant or stand
                    M = vis[p]
                    tris = [[mapply(M, x) for x in t_] for t_ in geo[p][1]]
                    blo, bhi = aabb_of([q for t_ in tris for q in t_])
                    for bn, lo, hi in pbox:
                        if aabb_gap(blo, bhi, lo, hi) > 0:
                            continue
                        if any(_tri_box(t_[0], t_[1], t_[2], lo, hi) for t_ in tris):
                            prop_hits += 1
                            prop_where = (prop_where + ", " if prop_where else "") + "%s %s %.2f" % (p, bn, t)
                    # the bloom: exact triangles against its box IN ITS OWN (tilted) frame (fix round 1)
                    flo, fhi = flower_box(vis)
                    if aabb_gap(blo, bhi, flo, fhi) == 0:
                        sc = flower_scale(vis)
                        lo, hi = (-0.095 * sc[0], -0.04 * sc[1], -0.095 * sc[2]), (0.095 * sc[0], 0.05 * sc[1], 0.095 * sc[2])
                        tl = [[[a * b for a, b in zip(flower_local(q, vis), sc)] for q in t_] for t_ in tris]
                        c45 = math.sqrt(0.5)      # round bloom = the intersection of two squares (45 deg apart)
                        tl45 = [[[(q[0] + q[2]) * c45, q[1], (q[2] - q[0]) * c45] for q in t_] for t_ in tl]
                        if any(_tri_box(a[0], a[1], a[2], lo, hi) and _tri_box(b[0], b[1], b[2], lo, hi)
                               for a, b in zip(tl, tl45)):
                            prop_hits += 1
                            prop_where = (prop_where + ", " if prop_where else "") + "%s bloom %.2f" % (p, t)
                    # RC5 (6): the ROUND props at vertex level, as their real shapes (cylinders, the bud, the bloom disc)
                    for q in (mapply(M, v) for v in geo[p][0]):
                        for rn, dp in round_depths(q, vis).items():
                            if dp > round_worst[0]:
                                round_worst = (dp, "%s in the %s at %.2f s" % (p, rn, t))
            if name == "action":                  # fix round 1 (RC6 M1): the falling water against the bud and leaves
                for q in (mapply(vis["Drops"], v) for v in geo["Drops"][0]):
                    for rn, dp in plant_depths(q).items():
                        if dp > drop_worst[0]:
                            drop_worst = (dp, "Drops in the %s at %.2f s" % (rn, t))
        peaks = []
        for tp, pl, label in PEAKS[C].get(name, []):
            _, vis = pose_turn(C, pcs, clip["tracks"], tp)
            low = min(mapply(vis[p.split(":")[0]], v)[1] for p in pl for v in geo[p][0])
            peaks.append((label, tp, "+".join(pl), low))
        res[name] = {"W": W, "WT": WT, "prop_hits": prop_hits, "prop_where": prop_where, "peaks": peaks, "round": round_worst, "drops": drop_worst,
                     "head": head_m, "head_turn": head_mt}
    return res


def round_depths(q, vis):
    """how deep a point is inside each ROUND prop of hers (0 = outside): the pot (+ rim and soil) and the stand's top
    board as vertical cylinders, the bud as an ellipsoid, the posed bloom as a flat disc"""
    cx, cz = POT_R[0], POT_R[2]
    rr = math.hypot(q[0] - cx, q[2] - cz)
    out = {}

    def cyl(name, r, y0, y1):
        if rr < r and y0 < q[1] < y1:
            out[name] = min(r - rr, q[1] - y0, y1 - q[1])
    # fix round 1: the pot as built (a frustum r 0.30 -> 0.38, the rim r 0.42, the soil r 0.35), not one 0.42 cylinder
    if POT["pot0"] < q[1] < POT["pot1"]:
        rp = 0.30 + 0.08 * (q[1] - POT["pot0"]) / (POT["pot1"] - POT["pot0"])
        if rr < rp:
            out["pot"] = min(rp - rr, q[1] - POT["pot0"], POT["pot1"] - q[1] + 0.13)
    cyl("pot rim", 0.42, POT["pot1"], POT["rim1"])
    cyl("soil", 0.35, POT["rim1"], POT["soil"])
    cyl("stand top", POT["top_r"], POT["top0"], POT["top1"])
    b = bl2rbx(POT["bud"])
    e = ((q[0] - b[0]) / 0.13) ** 2 + ((q[1] - b[1]) / 0.17) ** 2 + ((q[2] - b[2]) / 0.13) ** 2
    if e < 1.0:
        out["bud"] = (1.0 - math.sqrt(e)) * 0.13
    # fix round 1: the bloom is tilted and scaled per axis: the point in the bloom's own (unscaled) frame
    ql = flower_local(q, vis)
    s = flower_scale(vis)
    rb, hb = 0.095 * s[0], 0.03 * s[1]
    dr = math.hypot(ql[0] * s[0], ql[2] * s[2])
    dy = abs(ql[1] * s[1])
    if dr < rb and dy < hb:
        out["bloom"] = min(rb - dr, hb - dy)
    return out


def flower_scale(vis):
    M = vis["Flower"]
    return [vlen([M[0][i], M[1][i], M[2][i]]) for i in range(3)]


def flower_local(q, vis):
    """q in the bloom's rest frame about the bud centre, scale removed (so x, z = across the petals, y = their normal)"""
    M = vis["Flower"]
    s = flower_scale(vis)
    c = mapply(M, bl2rbx(POT["bud"]))
    d = vsub(q, c)
    return [sum(M[k][i] * d[k] for k in range(3)) / (s[i] * s[i]) for i in range(3)]


LEAVES = [((0.17, 2.86, 0.0), (0.18, 0.10, 0.072)), ((-0.16, 2.76, 0.0), (0.165, 0.10, 0.066))]


def plant_depths(q):
    """a falling drop against the bud and the two sprout leaves (ellipsoids; the leaves' 22 deg tilt is folded into a
    taller semi-axis), relative to the pot axis"""
    out = {}
    b = bl2rbx(POT["bud"])
    e = ((q[0] - b[0]) / 0.13) ** 2 + ((q[1] - b[1]) / 0.17) ** 2 + ((q[2] - b[2]) / 0.13) ** 2
    if e < 1.0:
        out["bud"] = (1.0 - math.sqrt(e)) * 0.13
    for i, ((ox, oy, oz), (ax, ay, az)) in enumerate(LEAVES):
        e = ((q[0] - POT_R[0] - ox) / ax) ** 2 + ((q[1] - oy) / ay) ** 2 + ((q[2] - POT_R[2] - oz) / az) ** 2
        if e < 1.0:
            out["leaf%d" % i] = (1.0 - math.sqrt(e)) * min(ax, ay, az)
    return out


def head_dist(q, st):
    """distance of a head / hat point to the nearest booth-line rule (R1, R3)"""
    return min(box_dist(q, *st["rules"][r][0]) for r in ("R1", "R3"))


def prop_boxes(shrink=0.01):
    """her plant stand, pot and sprout (part of Body, never move) as boxes, Roblox model space"""
    cx, cy = POT["c"]

    def bb(name, x0, x1, y0, y1, z0, z1):
        return (name, (x0 + shrink, z0 + shrink, -y1 + shrink), (x1 - shrink, z1 - shrink, -y0 - shrink))
    r = POT["top_r"]
    return [bb("stand", cx - r, cx + r, cy - r, cy + r, 0.0, POT["top1"]),
            bb("pot", cx - 0.42, cx + 0.42, cy - 0.42, cy + 0.42, POT["pot0"], POT["soil"]),
            bb("sprout", cx - 0.30, cx + 0.30, cy - 0.16, cy + 0.16, POT["soil"], POT["bud"][2] + 0.17)]


def flower_box(vis):
    """the bloom's box as posed (it scales up in the action)"""
    M = vis["Flower"]                       # fix round 1: the posed corners of its rest box (it tilts now)
    b = bl2rbx(POT["bud"])
    pts = [mapply(M, [b[0] + x, b[1] + y, b[2] + z]) for x in (-0.095, 0.095) for y in (-0.04, 0.05) for z in (-0.095, 0.095)]
    return aabb_of(pts)


def print_g_clearance(res):
    st = GARDEN_STALL
    targets = stall_targets(st)
    print("  garden clearance against %s (her frame; per clip: IN depth = deepest vertex inside, else m = closest "
          "vertex outside, capped at %.2f; t = exact triangle hits every 0.05 s):" % (st["label"], NEAR))
    print("    %-14s %s" % ("part / rule", "".join("%-16s" % cn for cn in res)))
    for n, kind, _, _ in targets:
        cells = []
        for cn, r in res.items():
            W = r["W"]
            s = ("IN %.3f" % W.depth[n][0]) if W.depth[n][0] > 0 else ("m %.2f" % W.margin[n][0])
            if W.tri[n][0]:
                s += " t%d" % W.tri[n][0]
            cells.append(s)
        print("    %-14s %s" % (n, "".join("%-16s" % x for x in cells)))
    print("    closest per part / rule (where):")
    for n, kind, _, _ in targets:
        best = min(((r["W"].margin[n][0], cn + " " + r["W"].margin[n][1]) for cn, r in res.items()), key=lambda x: x[0])
        if best[0] < NEAR:
            print("      %-14s %.3f (%s)" % (n, best[0], best[1]))
    print("    head + hat to the booth line (R1, R3): margin without the turn (>= %.2f) | with the game's +-30 deg turn "
          "(>= 0.00; idle at the full turn, one-shots with the game's weight exp(-6 t)):" % st["head_margin"])
    for cn, r in res.items():
        WT = r["WT"]
        inside = max(WT.depth[n][0] for n in WT.depth)
        print("      %-7s %.3f | %.3f%s" % (cn, r["head"], r["head_turn"], ("   TURNED HEAD INSIDE %.3f" % inside) if inside else ""))
    print("    rule 4: lowest vertex of the gesturing hand / shown prop at each PEAK pose (>= %.2f); hands + can "
          "against her stand, pot, sprout and the bloom (triangle hits every 0.05 s, must be 0):" % st["r4_y"])
    for cn, r in res.items():
        print("      %-7s %s | hand-prop hits %d%s | round props (pot, stand top, bud, bloom), deepest vertex %.3f%s" % (
            cn, ", ".join("%s %.2f s (%s) %.2f" % pk for pk in r["peaks"]), r["prop_hits"],
            (" last: " + r["prop_where"]) if r["prop_hits"] else "", r["round"][0],
            (" (" + r["round"][1] + ")") if r["round"][0] else ""))
    r = res["action"]
    print("      action  the falling water against the bud and both sprout leaves (vertex depth, every 0.01 s): %.3f%s" % (
        r["drops"][0], (" (" + r["drops"][1] + ")") if r["drops"][0] else ""))


def assert_g_clearance(res):
    st = GARDEN_STALL
    for cn, r in res.items():
        for n in r["W"].depth:
            assert r["W"].depth[n][0] == 0.0, (cn, n, "inside", r["W"].depth[n])
            assert r["W"].tri[n][0] == 0, (cn, n, "a triangle crosses", r["W"].tri[n])
            assert r["WT"].depth[n][0] == 0.0, (cn, n, "turned head inside", r["WT"].depth[n])
        assert r["head"] >= st["head_margin"], (cn, "head / hat nearer the booth line than the margin", r["head"])
        assert r["head_turn"] >= 0.0, (cn, "turned head / hat", r["head_turn"])
        assert r["peaks"], (cn, "no peak")
        for label, tp, pl, low in r["peaks"]:
            assert low >= st["r4_y"], (cn, label, tp, pl, low)
        assert r["prop_hits"] == 0, (cn, r["prop_where"])
        assert r["round"][0] == 0.0, (cn, "a hand / the can inside a round prop", r["round"])
        assert r["drops"][0] == 0.0, (cn, "the water passes through the bud / a leaf", r["drops"])


# ------------------------------------------------------------------ the figure against itself (explicit boxes)
def _obb(c, axes, h):
    return (c, axes, h)


def _rest_box_bl(lo, hi, M=None):
    """an oriented box from Blender design bounds (optionally in a local frame M = (origin, x, y, z) Blender), as
    (centre, axes, half sizes) in Roblox model space"""
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    h = [(hi[i] - lo[i]) / 2 for i in range(3)]
    if M is None:
        o, ax = [0, 0, 0], ([1, 0, 0], [0, 1, 0], [0, 0, 1])
    else:
        o, ax = M[0], M[1:]
    cw = vadd(o, vadd(vadd(vmul(ax[0], c[0]), vmul(ax[1], c[1])), vmul(ax[2], c[2])))
    return (bl2rbx(cw), [bl2rbx(a) for a in ax], h)


def _rotz_bl(deg):
    a = math.radians(deg)
    return ([0, 0, 0], [math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1])


def self_parts():
    """{name: (piece, [boxes])}: a part made of several boxes is their INTERSECTION (a 12-gon brim = two squares
    turned 45 deg), so the separation of a part is the largest separation over its boxes"""
    def arm_frame(side, which):
        a = arm_rest(C, side)
        if which == "u":
            al = math.radians(a["alpha"])
            return (a["S"], [1, 0, 0], [0, math.cos(al), math.sin(al)], [0, -math.sin(al), math.cos(al)])
        b = math.radians(-a["beta"])
        return (a["E"], [1, 0, 0], [0, math.cos(b), math.sin(b)], [0, -math.sin(b), math.cos(b)])
    parts = {
        "Legs": ("Body", [_rest_box_bl((-1.18, -0.62, 0.0), (1.18, 0.72, WAIST))]),
        "Torso": ("Torso", [_rest_box_bl((-1.16, -0.65, WAIST), (1.16, 0.74, NECK))]),
        "Head": ("Head", [_rest_box_bl((-0.79, -0.75, NECK), (0.79, 0.75, HEAD_TOP))]),
        "Puffs": ("Head", [_rest_box_bl((-1.0, -0.62, 5.40), (1.0, -0.18, 5.84))]),
        "HatBrim": ("Head", [_rest_box_bl((-1.36, -1.36 + HAT["brim_fwd"], HAT["brim0"] - 0.01), (1.36, 1.36 + HAT["brim_fwd"], HAT["brim1"])),
                            _rest_box_bl((-1.36, -1.36, HAT["brim0"] - 0.01), (1.36, 1.36, HAT["brim1"]),
                                         ([0, HAT["brim_fwd"], 0], [0.7071, 0.7071, 0], [-0.7071, 0.7071, 0], [0, 0, 1]))]),
        "HatCrown": ("Head", [_rest_box_bl((-0.93, -0.93, HAT["brim1"]), (0.93, 0.93, HAT["top"])),
                             _rest_box_bl((-0.93, -0.93, HAT["brim1"]), (0.93, 0.93, HAT["top"]), _rotz_bl(45))]),
    }
    for side, s in ((1, "R"), (-1, "L")):
        parts["Arm" + s] = ("Arm" + s, [_rest_box_bl((-0.54, -0.54, -L1 - 0.14), (0.54, 0.54, ARM_TOP), arm_frame(side, "u"))])
        parts["Fore" + s] = ("Fore" + s, [_rest_box_bl((-0.43, -0.43, -0.43), (0.43, FORE_LEN, 0.43), arm_frame(side, "v"))])
    cx, cy = CAN["c"]
    parts["Can"] = ("Can", [_rest_box_bl((cx - CAN["r"], cy - CAN["r"], CAN["z0"]), (cx + CAN["r"], cy + CAN["r"], CAN["z1"] + 0.04))])
    s0, s1 = CAN["spout0"], ROSE_BL
    ax = vnorm(vsub(s1, s0))
    side_ = vnorm(vcross(ax, [1, 0, 0]))
    L_ = vlen(vsub(s1, s0))
    parts["Spout"] = ("Can", [_rest_box_bl((-0.15, -0.15, 0.0), (0.15, 0.15, L_), (list(s0), [1, 0, 0], side_, ax))])
    return parts


SELF_PAIRS_G = [("ForeR", "ForeL"), ("ForeR", "Torso"), ("ForeL", "Torso"), ("ForeR", "Head"), ("ForeL", "Head"),
                ("ArmR", "Head"), ("ArmL", "Head"), ("ArmR", "ArmL"), ("ForeR", "ArmL"), ("ForeL", "ArmR"),
                ("ArmR", "Torso"), ("ArmL", "Torso"), ("ForeR", "Legs"), ("ForeL", "Legs"),
                ("Can", "Legs"), ("Can", "Torso"), ("Can", "Head"), ("Can", "ForeL"), ("Can", "ArmL"),
                ("Spout", "Legs"), ("Spout", "Torso"), ("Spout", "Head"), ("Spout", "ForeL"),
                ("ForeL", "HatBrim"), ("ForeL", "HatCrown"), ("ArmL", "HatBrim"), ("ArmL", "HatCrown"),
                ("ForeR", "HatBrim"), ("Can", "HatBrim"), ("Spout", "HatBrim"), ("HatBrim", "Torso"),
                ("Can", "ArmR"), ("Spout", "ArmR"), ("Can", "HatCrown"),       # fix round 1 (RC6 S2)
                ("ArmL", "Puffs"), ("ArmR", "Puffs"), ("ForeL", "Puffs"), ("ForeR", "Puffs"), ("Can", "Puffs"),
                ("Head", "Torso")]
SELF_TOL_G = 0.05
SHOULDER_TOL_G = 0.30
SELF_ALLOW_G = {("greet", "ForeL-HatBrim"): 0.25}     # her fingertips on the brim edge (the hat tip)
INFO_PAIRS = {"Head-Torso"}                           # the neck joint: printed, not asserted (as the kit)


def _obb_posed(b, M):
    c, axes, h = b
    return (mapply(M, c), [mapply(V.mrot(M), a) for a in axes], h)


def self_seps_g(parts, vis):
    posed = {n: [_obb_posed(b, vis[pc]) for b in bs] for n, (pc, bs) in parts.items()}
    out = {}
    for a, b in SELF_PAIRS_G:
        out["%s-%s" % (a, b)] = max(obb_sep(x, y) for x in posed[a] for y in posed[b])
    return out


def g_self(cm, parts=None, every=5):
    parts = parts or self_parts()
    _, vis0 = pose_turn(C, cm["pieces"], {p: [key(0)] for p in V.ORDER[C]}, 0.0)
    base = {k: max(0.0, -v) for k, v in self_seps_g(parts, vis0).items()}
    out = {}
    for name, clip in cm["clips"].items():
        n = int(round(clip["duration"] * FPS))
        worst = {}
        for fr in range(0, n + 1, every):
            t = fr / FPS
            _, vis = pose_turn(C, cm["pieces"], clip["tracks"], t)
            for k, sep in self_seps_g(parts, vis).items():
                ex = max(0.0, -sep) - base[k]
                if ex > worst.get(k, (0.0, 0))[0]:
                    worst[k] = (ex, t)
        out[name] = worst
    return out, base


def self_limit(clip, k):
    if (clip, k) in SELF_ALLOW_G:
        return SELF_ALLOW_G[(clip, k)]
    return SHOULDER_TOL_G if k in ("ArmR-Torso", "ArmL-Torso") else SELF_TOL_G


def print_g_self(res, base):
    print("  garden against herself (oriented boxes per part, every 0.05 s; overlap beyond rest, studs; tolerance %.2f, "
          "upper arm-shirt %.2f, named: %s; the can and its spout are boxes of the Can piece, the brim (16-gon) and crown (12-gon) of Head two squares each; "
          "Head-Torso = the neck joint, informational):" % (SELF_TOL_G, SHOULDER_TOL_G,
                                                             ", ".join("%s %s %.2f" % (k[0], k[1], v) for k, v in SELF_ALLOW_G.items())))
    print("    at rest (subtracted): " + ", ".join("%s %.3f" % kv for kv in base.items() if kv[1] > 0))
    for name, w in res.items():
        ws = sorted(w.items(), key=lambda kv: -kv[1][0])
        top = ", ".join("%s %.3f (%.2f s)" % (k, v[0], v[1]) for k, v in ws[:5] if v[0] > 0.0005) or "none"
        print("    %-7s %s" % (name, top))


def assert_g_self(res):
    for name, w in res.items():
        for k, (ex, t) in w.items():
            if k in INFO_PAIRS:
                continue
            assert ex <= self_limit(name, k), (name, k, "the figure goes through itself", round(ex, 3), t)


# ------------------------------------------------------------------ the game's 0.15 s blends
def vals_at(tracks, t):
    out = {}
    for p in V.ORDER[C]:
        pos, rot, scl = sample(tracks[p], t)
        out[p] = list(pos) + list(rot) + list(scl)
    return out


def tracks_of(vals):
    return {p: [{"t": 0.0, "pos": v[:3], "rotDeg": v[3:6], "scale": v[6:9], "ease": "linear"}] for p, v in vals.items()}


PROP_FAILS = set()
PRIORITY = {"thanks": 4, "shrug": 4, "greet": 3, "action": 2, "idle": 1}    # src/shared/CharacterPlan.luau:17


def in_windows(t, wins):
    return any(w["t0"] <= t <= w["t1"] for w in wins)


def g_blends(cm, geo=None, parts=None, src_step=0.05, frame_step=0.01):
    """every source time of every clip (idle / action / greet / thanks / shrug, every 0.05 s) into the start of each
    one-shot (and idle into the action), and rest into idle at every 0.05 s; the game's blend (smoothstep over 0.15 s,
    linear per channel incl. scale), sampled every 0.01 s; a piece inside a carry window SNAPS to the new clip (left
    out of the blend), as the lane's CharacterMotion does (it waits for a hand window when it can; snapping is the
    harder case). Against the stall and against herself"""
    geo = geo or my_geo()
    parts = parts or self_parts()
    pcs = cm["pieces"]
    st = GARDEN_STALL
    targets = stall_targets(st)
    _, vis0 = pose_turn(C, pcs, {p: [key(0)] for p in V.ORDER[C]}, 0.0)
    base = {k: max(0.0, -v) for k, v in self_seps_g(parts, vis0).items()}
    rest = {p: [0.0] * 6 + [1.0] * 3 for p in V.ORDER[C]}
    cases = []
    for src in CLIP_NAMES:
        clip = cm["clips"][src]
        wins = carry_windows(C, src)
        for i in range(int(round(clip["duration"] / src_step)) + 1):
            ts = round(i * src_step, 4)
            # fix round 1: a HAND window defers the cut to its end, as the game's gate does (it waits, at most 1.2 s);
            # a prop window (by = Body) snaps that piece
            for w in wins:
                if w["by"] in ("ForeR", "ForeL") and w["t0"] <= ts < w["t1"]:
                    ts = w["t1"]
            for dst in ("greet", "thanks", "shrug") + (("action",) if src == "idle" else ()):
                # fix round 1: only the cuts the game makes (CharacterPlan.PRIORITY thanks = shrug 4 > greet 3 >
                # action 2 > idle 1; a one-shot starts only over a LOWER one): thanks and shrug are never cut
                if src != "idle" and PRIORITY[dst] <= PRIORITY[src]:
                    continue
                cases.append((src, ts, dst, 0.0, [w["piece"] for w in wins
                                                  if w["by"] not in ("ForeR", "ForeL") and w["t0"] <= ts <= w["t1"]]))
    busy = V.BUSY.get(C, {}).get("idle", [])    # fix round 1 (RC6 S6): the game holds rest while a one-shot ends in busy
    held = 0
    for i in range(int(round(cm["clips"]["idle"]["duration"] / src_step))):
        t0 = round(i * src_step, 4)
        if any(w["t0"] + 1e-9 < t0 < w["t1"] - 1e-9 for w in busy):
            held += 1
            continue
        cases.append((None, 0.0, "idle", t0, []))
    W = Worst(targets)
    selfw = {}
    propw = (0.0, "")
    nb = int(round(0.15 / frame_step))
    for src, ts, dst, t0, snap in cases:
        frm = vals_at(cm["clips"][src]["tracks"], ts) if src else dict(rest)
        for j in range(nb + 1):
            s = j * frame_step
            u = min(1.0, s / 0.15)
            u = u * u * (3 - 2 * u)
            to = vals_at(cm["clips"][dst]["tracks"], t0 + s)
            vals = {}
            for p in V.ORDER[C]:
                if p in snap:
                    vals[p] = to[p]
                else:
                    vals[p] = [frm[p][k] + (to[p][k] - frm[p][k]) * u for k in range(9)]
            _, vis = pose_turn(C, pcs, tracks_of(vals), 0.0)
            tag = "%s %.2f -> %s%s s %.2f%s" % (src or "rest", ts, dst, (" %.2f" % t0) if not src else "", s,
                                                (" (snapped %s)" % "+".join(snap)) if snap else "")
            scan_pose(vis, geo, targets, W, tag, pieces=V.ORDER[C], tri=False)
            for p in ("ForeR", "ForeL", "Can"):  # fix round 1 (RC6 S3): hands and can against her pot, stand, bud, bloom
                for q in (mapply(vis[p], v) for v in geo[p][0]):
                    for rn, dp in round_depths(q, vis).items():
                        if dp > 0.0:
                            PROP_FAILS.add((src, ts, dst, p, rn))
                        if dp > propw[0]:
                            propw = (dp, "%s in the %s, %s" % (p, rn, tag))
            for k, sep in self_seps_g(parts, vis).items():
                ex = max(0.0, -sep) - base[k]
                if ex > selfw.get(k, (0.0, ""))[0]:
                    selfw[k] = (ex, tag)
    return {"cases": len(cases), "W": W, "self": selfw, "held": held, "props": propw}


def print_g_blends(res):
    W = res["W"]
    print("  garden, the game's 0.15 s blends (%d cases, each every 0.01 s: every clip every 0.05 s into each other "
          "one-shot of higher priority (and idle into the action), rest into idle every 0.05 s except %d phases inside the idle's busy window "
          "(2.40-5.30), where the game holds rest; a cut inside a hand window waits for its end, a piece in a prop "
          "window (the drops) snaps):" % (res["cases"], res["held"]))
    ins = [(n, W.depth[n]) for n in W.depth if W.depth[n][0] > 0]
    print("    stall: " + ("; ".join("%s INSIDE %.3f (%s)" % (n, v[0], v[1]) for n, v in ins) if ins else
                           "0.000 inside every part and rule") + "; closest: " +
          ", ".join("%s %.3f" % (n, W.margin[n][0]) for n in W.margin if W.margin[n][0] < NEAR))
    print("    hands and can against her pot, stand top, bud and bloom (vertex depth): %.3f%s" % (
        res["props"][0], (" (" + res["props"][1] + ")") if res["props"][0] else ""))
    w = sorted(res["self"].items(), key=lambda kv: -kv[1][0])
    print("    against herself, worst beyond rest: " +
          (", ".join("%s %.3f (%s)" % (k, v[0], v[1]) for k, v in w[:5] if v[0] > 0.0005) or "none"))


def assert_g_blends(res):
    assert res["props"][0] == 0.0, ("blend: a hand / the can through her plant", res["props"])
    for n, v in res["W"].depth.items():
        assert v[0] == 0.0, ("blend", n, v)
    for k, v in res["self"].items():
        if k in INFO_PAIRS:
            continue
        lim = max(self_limit(cl, k) for cl in CLIP_NAMES)
        assert v[0] <= lim, ("blend: the figure goes through itself", k, v)


# ------------------------------------------------------------------ the whole check
def check():
    base = K._load_rbx_tool()
    man = json.load(open(V.MANIFEST, encoding="utf-8"))
    print("[vendors_v3_garden] --check (plain Python; kit art/blender/hac_vendors_v3.py imported read-only)")
    cm = man["characters"][C]
    tot = 0
    for p in V.ORDER[C]:
        o = cm["pieces"][p]
        path = os.path.join(V.RBX, o["mesh"])
        info = base.check_mesh(path)
        assert info["faces"] == o["tris"] and info["vertex_size"] == 36 and K.signed_volume(path) > 0, p
        uvs, rf = K.read_mesh_uvs(path)
        assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {K.PIDX[x] for x in o["colours"]}, p
        assert o["mesh"] == "vn3_garden_%s.mesh" % p
        if p == "Head":        # the head (hair cap) really ends at HEAD_TOP; only the straw hat rises above it
            Pts, _ = read_mesh_geo(path)
            assert any(abs(q[1] - HEAD_TOP) < 1e-3 and abs(q[0]) > 0.5 for q in Pts), "head top"
        tot += o["tris"]
        print("  %-7s %-7s %4d tris  pivot %-26s parent %-6s %s size %s" % (
            C, p, o["tris"], o["pivot"], o["parent"], "SCALED" if o["scaled"] else "      ",
            [round(o["bbox"][1][i] - o["bbox"][0][i], 2) for i in range(3)]))
    assert tot == cm["tris"] == man["tris"]
    print("  %-7s total %d / %d tris, %d pieces (max 10 = the game's cap today; kit max %d), height (head top) %.3f, "
          "gameHeight %.2f: scale factor %.4f; top (hat crown) %.3f; size %s" % (
              C, tot, V.CAPS[C], len(V.ORDER[C]), V.MAX_PIECES, cm["height"], cm["gameHeight"],
              cm["gameHeight"] / cm["height"], cm["top"], cm["size"]))
    assert len(V.ORDER[C]) <= 10
    V.check_manifest_dict(man)
    assert open(V.MANIFEST_LUAU, encoding="utf-8").read() == manifest_luau(man), "manifest Luau out of sync"
    assert man["motion"] == MOTION_NAME and man["scale_rule"] == SCALE_RULE, "manifest texts"
    hexes = {n: h for n, h, _ in K.PALETTE}
    for p, pc in cm["pieces"].items():
        assert pc["color"] == [int(hexes[FALLBACK[p]][i:i + 2], 16) for i in (0, 2, 4)], (p, "fallback colour")
    busy = cm["clips"]["idle"]["busy"]
    assert busy == V.BUSY[C]["idle"], ("idle busy window", busy)
    print("  manifest: motion %s; scale_rule names Flower and Drops; fallback colours %s; clips.idle.busy %s" % (
        man["motion"], ", ".join("%s %s" % (p, FALLBACK[p]) for p in V.ORDER[C]),
        ", ".join("%s %.2f-%.2f" % (w["piece"], w["t0"], w["t1"]) for w in busy)))
    # the plant stand's feet stand on the ground (rule 2)
    Pts, _ = read_mesh_geo(os.path.join(V.RBX, "vn3_garden_Body.mesh"))
    stand_low = min(q[1] for q in Pts if q[0] > 2.0)
    assert 0.0 <= stand_low <= 0.02, ("plant stand feet", stand_low)
    print("  plant stand: lowest point y %.3f (on the ground, rule 2: 0.00..0.02); hidden at rest: Flower inside the bud, "
          "Drops inside the pot (scale 1)" % stand_low)
    m = json.load(open(V.MOTION_JSON, encoding="utf-8"))
    V.check_motion(m)
    sizes = V.check_motion_luau(m)
    print("  Luau (%d files): largest %s %d chars, all < %d; every key as written == the motion JSON" % (
        len(sizes), max(sizes, key=sizes.get), max(sizes.values()), V.LUAU_MAX_CHARS))
    for fn in sorted(sizes):
        print("    %-36s %7d chars" % (fn, sizes[fn]))
    mc = m["characters"][C]
    for n in CLIP_NAMES:
        cl = mc["clips"][n]
        print("  %-7s %-6s %.2f s %s, %d keys, holds: %s" % (
            C, n, cl["duration"], "loop closes" if cl["loop"] else "starts + ends at rest",
            sum(len(k) for k in cl["tracks"].values()),
            ", ".join("%s %s %s %.2f-%.2f" % (h["piece"], h["kind"], h["by"], h["t0"], h["t1"]) for h in cl["holds"]) or "-"))
    dump = json.load(gzip.open(V.POSES, "rt", encoding="utf-8"))
    worst, frames = 0.0, 0
    for n in CLIP_NAMES:
        clip = mc["clips"][n]
        fr = dump["characters"][C][n]
        assert len(fr) == int(round(clip["duration"] * FPS)) + 1
        for f, mats in enumerate(fr):
            _, vis = pose(C, mc["pieces"], clip["tracks"], f / FPS)
            for p in V.ORDER[C]:
                g = [vis[p][i][j] for i in range(3) for j in range(4)]
                worst = max(worst, max(abs(a - b) for a, b in zip(g, mats[p])))
            frames += 1
    assert worst < 2e-3, ("game pose formula differs from Blender", worst)
    print("  pose formula == Blender matrices on %d frames x pieces (worst %.6f)" % (frames, worst))
    hw = V.check_holds(mc, C)
    print("  held props stay on the hand (kit check_holds; this set has no hold: the can is a child of her forearm) "
          "(worst drift %.6f)" % hw)
    for n in CLIP_NAMES:
        cw = man["characters"][C]["clips"][n]["carry"]
        assert cw == carry_windows(C, n), (n, "manifest carry windows")
        assert all(w["t1"] - w["t0"] <= CARRY_MAX - 0.02 + 1e-9 for w in cw), (n, "carry window longer than 1.18 s")
    print("  carry windows (manifest `clips.<clip>.carry` and `carry` in each clip module, all <= %.1f s): " % CARRY_MAX +
          "; ".join("%s %s" % (n, ", ".join("%s by %s %.2f-%.2f" % (w["piece"], w["by"], w["t0"], w["t1"])
                                           for w in man["characters"][C]["clips"][n]["carry"]) or "-") for n in CLIP_NAMES))
    geo = my_geo()
    res = g_clearance(mc, geo)
    print_g_clearance(res)
    assert_g_clearance(res)
    parts = self_parts()
    sres, sbase = g_self(mc, parts)
    print_g_self(sres, sbase)
    assert_g_self(sres)
    bres = g_blends(mc, geo, parts)
    print_g_blends(bres)
    assert_g_blends(bres)
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    print("[vendors_v3_garden] check OK: garden %d / %d tris (%d pieces)" % (cm["tris"], V.CAPS[C], len(V.ORDER[C])))


V.check = check     # the kit's main() calls check() after `all`


# fix round 1 (RC6 N2, N3): the kit's convert() writes two free texts of the Standard's set and takes a piece's
# fallback `color` from its alphabetically first colour (her Body would fall back to the bloom's pink)
FALLBACK = {"Body": "gd_overall", "Torso": "cream", "Head": "gd_skin", "ArmR": "cream", "ArmL": "cream",
            "ForeR": "gd_skin", "ForeL": "gd_skin", "Can": "gd_can", "Flower": "gd_bloom", "Drops": "gd_water_pale"}
MOTION_NAME = "vendors_v3_garden_motion.json"
SCALE_RULE = ("Flower and Drops are scaled pieces (per-axis scale keys about their pivot, after the rotation; no "
              "children); every other piece keeps scale 1")


def fix_manifest(man):
    man["motion"] = MOTION_NAME
    man["scale_rule"] = SCALE_RULE
    hexes = {n: h for n, h, _ in K.PALETTE}
    for p, pc in man["characters"][C]["pieces"].items():
        h = hexes[FALLBACK[p]]
        pc["color"] = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    V.check_manifest_dict(man)
    V.write_text(V.MANIFEST, json.dumps(man, indent=1) + "\n")
    V.write_text(V.MANIFEST_LUAU, manifest_luau(man))
    return man

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

if IN_BLENDER:
    import bmesh
    from mathutils import Vector, Matrix
    rot_xyz = K.rot_xyz
    V.TMP = os.path.join(SCRATCH, "tiles")
    H_ = HEAD_TOP

    # -------------------------------------------------------------- the gardener's pieces (Blender design coords)
    def gd_stand_pot(b):
        """her plant stand (three square legs, a shelf, a hexagonal top board) with the clay pot, soil and sprout;
        feet on the ground (y 0)"""
        cx, cy = POT["c"]
        for k in range(3):
            a = math.radians(90 + 120 * k)
            x, y = cx + 0.34 * math.cos(a), cy + 0.34 * math.sin(a)
            b.bounds(x - 0.065, x + 0.065, y - 0.065, y + 0.065, 0.0, POT["top0"], "gd_wood_dark")
        b.cyl((cx, cy, 0.62), 0.40, 0.07, "gd_wood", sides=6, rot=30)
        b.cyl((cx, cy, POT["top0"]), POT["top_r"], POT["top1"] - POT["top0"], "gd_wood", sides=6, rot=30)
        b.cyl((cx, cy, POT["pot0"]), 0.30, POT["pot1"] - POT["pot0"], "gd_clay", sides=8, r2=0.38)
        b.cyl((cx, cy, POT["pot1"]), 0.42, POT["rim1"] - POT["pot1"], "gd_clay_dark", sides=8)
        b.cyl((cx, cy, POT["rim1"]), 0.35, POT["soil"] - POT["rim1"], "gd_soil", sides=8)
        bx, by, bz = POT["bud"]
        b.bounds(bx - 0.035, bx + 0.035, by - 0.035, by + 0.035, POT["soil"] - 0.01, bz - 0.06, "gd_leaf")
        b.ico((bx + 0.17, by, 2.86), 0.12, "gd_leaf", sub=1, scale_=(1.5, 0.6, 0.35), R=rot_xyz(y=-22))
        b.ico((bx - 0.16, by, 2.76), 0.11, "gd_leaf", sub=1, scale_=(1.5, 0.6, 0.35), R=rot_xyz(y=22))
        b.ico((bx, by, bz), POT["bud_r"], "gd_leaf_light", sub=2, scale_=(1.0, 1.0, 1.25))
        b.ico((bx, by, bz + 0.15), 0.055, "gd_bloom", sub=1)

    def gd_body(b):
        V.kit_body(b, "gd_overall", "gd_boot_dark")
        for s in (-1, 1):
            x0, x1 = min(s * 0.01, s * 1.16), max(s * 0.01, s * 1.16)
            b.bounds(x0, x1, -0.57, 0.57, 0.30, 1.02, "gd_boot")                        # rubber boot shaft
            b.bounds(min(s * 0.0, s * 1.18), max(s * 0.0, s * 1.18), -0.59, 0.59, 0.94, 1.08, "gd_boot_dark")  # cuff
            b.bounds(min(s * 0.02, s * 1.145), max(s * 0.02, s * 1.145), -0.565, 0.565, 1.08, 1.24,
                     "gd_overall_light")                                                 # rolled hem
        b.bounds(0.36, 0.86, 0.55, 0.585, 1.95, 2.35, "gd_overall_dark")                 # thigh pocket
        gd_stand_pot(b)

    def gd_torso(b):
        yF = TORSO_D / 2
        b.bounds(-TORSO_W / 2, TORSO_W / 2, -yF, yF, WAIST, NECK, "cream")               # the shirt block
        b.bounds(-1.17, 1.17, -yF - 0.02, yF + 0.02, WAIST, WAIST + 0.42, "gd_overall")  # overall waist
        b.bounds(-0.66, 0.66, yF, yF + 0.06, WAIST + 0.40, 4.72, "gd_overall")          # bib
        b.bounds(-0.67, 0.67, yF, yF + 0.07, 4.66, 4.74, "gd_overall_dark")              # bib top seam
        b.bounds(-0.36, 0.36, yF + 0.05, yF + 0.09, 3.80, 4.26, "gd_overall_dark")       # bib pocket
        b.box((0.20, yF + 0.085, 4.38), (0.12, 0.08, 0.40), "gd_wood", rot_xyz(y=-10))  # the trowel's handle
        b.box((0.17, yF + 0.085, 4.17), (0.16, 0.06, 0.06), "gd_metal")                 # its ferrule at the pocket
        for s in (-1, 1):                                                                 # straps, buttons
            x0, x1 = min(s * 0.40, s * 0.60), max(s * 0.40, s * 0.60)
            b.bounds(x0, x1, yF, yF + 0.05, 4.72, NECK + 0.04, "gd_overall")
            b.bounds(x0, x1, -yF - 0.05, yF + 0.05, NECK, NECK + 0.04, "gd_overall")
            b.bounds(x0, x1, -yF - 0.05, -yF, WAIST + 0.40, NECK + 0.04, "gd_overall")
            b.box((s * 0.50, yF + 0.07, 4.62), (0.12, 0.05, 0.12), "brass")
        b.bounds(-0.52, 0.52, -yF - 0.06, -yF, WAIST + 0.40, 4.05, "gd_overall")        # back bib
        b.prism_y([(-0.44, NECK - 0.02), (0.44, NECK - 0.02), (0.0, 4.70)], yF + 0.01, yF + 0.09, "gd_scarf")  # neckerchief
        b.box((0.0, yF + 0.09, NECK - 0.10), (0.18, 0.08, 0.16), "gd_scarf")

    def gd_head(b):
        V.kit_head_block(b, "gd_skin")
        V.kit_face(b, eye="eye", hi="white", mouth="mouth", cheek="gd_cheek", dz=0.05)
        b.prism(K.oct_pts(0.0, -0.355, 1.56, 0.75, 0.3), 5.42, H_ - 0.36, "gd_hair")     # hair at the back and sides
        for s in (-1, 1):
            b.bounds(min(s * 0.74, s * 0.79), max(s * 0.74, s * 0.79), 0.0, 0.36, 5.74, H_ - 0.36, "gd_hair")
            b.ico((s * 0.78, -0.40, 5.62), 0.21, "gd_hair", sub=1)                     # two puffs (today's pigtails)
            b.ico((s * 0.64, -0.40, 5.66), 0.09, "gd_overall_dark", sub=1)             # their green ties
        b.bounds(-0.60, 0.60, 0.66, 0.715, 6.16, H_ - 0.32, "gd_hair")                   # fringe under the brim
        V.loft(b, [(H_ - 0.44, 1.56, 1.42, 0.34, 0, 0), (H_ - 0.10, 1.56, 1.42, 0.34, 0, 0),
                   (H_, 1.34, 1.20, 0.32, 0, -0.02)], "gd_hair")                          # hair over the top (6.70)
        gd_hat(b)                                                                         # the straw hat (part of Head)

    def gd_hat(b):
        """the wide straw sun hat (today's), crown over the head top, brim radius 1.12"""
        bf = HAT["brim_fwd"]
        b.cyl((0, bf, HAT["brim0"] - 0.01), HAT["brim_r"] + 0.02, 0.05, "gd_straw_dark", sides=16)
        b.cyl((0, bf, HAT["brim0"]), HAT["brim_r"], HAT["brim1"] - HAT["brim0"], "gd_straw", sides=16)
        b.cyl((0, 0, HAT["brim1"]), HAT["crown_r"], HAT["top"] - HAT["brim1"], "gd_straw", sides=12, r2=HAT["crown_r2"])
        b.cyl((0, 0, HAT["top"] - 0.06), 0.80, 0.08, "gd_straw_dark", sides=12, r2=0.64)
        b.cyl((0, 0, HAT["brim1"]), 0.945, 0.17, "gd_overall_dark", sides=12, r2=0.935)
        b.ico((-0.60, 0.70, 6.50), 0.14, "gd_bloom", sub=1)
        b.ico((-0.63, 0.81, 6.52), 0.06, "egg_yellow", sub=1)

    def gd_arm(side):
        return lambda b: V.kit_upper_arm(b, C, side, colour=lambda *a: "cream", cuff="white")

    def gd_can(b):
        cx, cy = CAN["c"]
        b.cyl((cx, cy, CAN["z0"]), CAN["r"], CAN["z1"] - CAN["z0"], "gd_can", sides=10, r2=CAN["r2"])
        b.cyl((cx, cy, CAN["z0"] + 0.22), CAN["r"] + 0.012, 0.08, "gd_can_dark", sides=10, r2=CAN["r"] - 0.005)
        b.cyl((cx, cy, CAN["z1"]), CAN["r2"] + 0.02, 0.05, "gd_can_dark", sides=10)
        b.box((cx, cy, CAN["z1"] + 0.20), (0.10, 0.34, 0.40), "gd_can_dark")             # the top handle (in her fist)
        V.seg(b, CAN["spout0"], CAN["spout1"], 0.065, "gd_can", sides=6)
        d = Vector(_sd)
        R = Vector((0, 0, 1)).rotation_difference(d).to_matrix()
        b.cyl(CAN["spout1"], 0.07, CAN["rose_len"], "gd_can_dark", sides=8, r2=0.15, R=R)
        b.cyl(Vector(CAN["spout1"]) + d * CAN["rose_len"], 0.13, 0.02, "gd_water", sides=8, R=R)

    def gd_fore(side):
        return lambda b: V.kit_forearm(b, C, side, skin="gd_skin")

    def gd_flower(b):
        bx, by, bz = POT["bud"]
        for k in range(6):
            a = math.radians(60 * k)
            b.sphere((bx + 0.055 * math.cos(a), by + 0.055 * math.sin(a), bz), 0.04, "gd_bloom", u=4, vseg=2,
                     scale_=(1.0, 1.0, 0.45), R=rot_xyz(z=60 * k))
        b.ico((bx, by, bz + 0.008), 0.034, "egg_yellow", sub=1, scale_=(1.0, 1.0, 0.6))

    def gd_drops(b):
        x, y, z = DROPS_REST
        for ox, oy, oz in ((0.0, 0.0, 0.0), (0.06, 0.03, 0.07), (-0.05, -0.03, 0.13)):
            b.ico((x + ox, y + oy, z + oz), 0.04, "gd_water_pale", sub=1, scale_=(1.0, 1.0, 1.5))

    V.BUILD = {C: {"Body": gd_body, "Torso": gd_torso, "Head": gd_head, "ArmR": gd_arm(1), "ArmL": gd_arm(-1),
                   "ForeR": gd_fore(1), "ForeL": gd_fore(-1), "Can": gd_can, "Flower": gd_flower, "Drops": gd_drops}}

    # -------------------------------------------------------------- render helpers (read-only meshes of other sets)
    def palette_material(name, png):
        img = bpy.data.images.load(png, check_existing=True)
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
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
        return m

    def load_mesh(sc, path, mat, name, fn=None, parent=None):
        """a .mesh v2 file into the scene; fn maps a Roblox point to a Roblox point (placement), then Blender axes"""
        uvs, faces = K.read_mesh_uvs(path)
        Pts, _ = read_mesh_geo(path)
        me = bpy.data.meshes.new(name)
        me.from_pydata([rbx2bl(fn(q) if fn else q) for q in Pts], [], [tuple(f) for f in faces])
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            poly.use_smooth = False
            for li in poly.loop_indices:
                uvl.data[li].uv = (uvs[me.loops[li].vertex_index][0], 0.5)
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        if parent:
            ob.parent = parent
        sc.collection.objects.link(ob)
        return ob

    def booth_fig(q):
        """booth model (Roblox) -> her figure frame (Roblox axes)"""
        return (q[0] - 1.0, q[1], q[2] + 4.6)

    def stall_scene(sc, tree=True, sidewalk=True):
        """the Garden Stall around her: the shipped booth mesh (decor_v1, read only), Tree6 (canopy, top, trunk as the
        game's parts: balls and a cylinder), the sidewalk kerb"""
        mat = palette_material("vn3_decor_pal", os.path.join(DECOR, "hac_decor_palette.png"))
        load_mesh(sc, os.path.join(DECOR, "rbxmesh", "dc_garden_stall_Base.mesh"), mat, "booth", booth_fig)
        if tree:
            for nm, (lo, hi), col in (("canopy", GARDEN_STALL["boxes"]["tree6_canopy"][:2], (0.72, 0.86, 0.70)),
                                      ("top", GARDEN_STALL["boxes"]["tree6_top"][:2], (0.80, 0.90, 0.78))):
                c = [(lo[i] + hi[i]) / 2 for i in range(3)]
                me = bpy.data.meshes.new("tree_" + nm)
                bm = bmesh.new()
                bmesh.ops.create_icosphere(bm, subdivisions=3, radius=(hi[0] - lo[0]) / 2, matrix=Matrix.Translation(Vector(rbx2bl(c))))
                bm.to_mesh(me)
                bm.free()
                me.materials.append(K.flat_material("vn3_tree_" + nm, col))
                sc.collection.objects.link(bpy.data.objects.new("tree_" + nm, me))
            lo, hi = GARDEN_STALL["boxes"]["tree6_trunk"][:2]
            V.add_box(sc, "tree_trunk", rbx2bl([lo[0], lo[1], hi[2]]), rbx2bl([hi[0], hi[1], lo[2]]), (0.40, 0.22, 0.10))
        if sidewalk:
            V.add_box(sc, "sidewalk", (-14.0, 2.9, -0.6), (9.0, 14.0, 0.4), (0.80, 0.80, 0.78))

    def v3_standard(sc, x):
        """the approved v3 Standard seller at rest, from her exported meshes (read only)"""
        mat = palette_material("vn3_std_pal", os.path.join(STD_EXPORT, "hac_vendors_v3_palette.png"))
        emp = bpy.data.objects.new("v3_standard", None)
        emp.location = (x, 0, 0)
        sc.collection.objects.link(emp)
        man = json.load(open(os.path.join(STD_EXPORT, "manifest.json"), encoding="utf-8"))["characters"]["standard"]
        for p, pc in man["pieces"].items():
            load_mesh(sc, os.path.join(STD_EXPORT, "rbxmesh", pc["mesh"]), mat, "std_" + p, parent=emp)

    def v2_garden(sc, x):
        """today's v2 gardener at rest, as the game shows her (x 6.03 / 4.649), from her exported meshes (read only)"""
        mat = palette_material("vn3_v2gd_pal", os.path.join(V2_GARDEN, "hac_gardener_palette.png"))
        man = json.load(open(os.path.join(V2_GARDEN, "manifest.json"), encoding="utf-8"))["characters"]["garden"]
        f = man["gameHeight"] / man["height"]
        emp = bpy.data.objects.new("v2_garden", None)
        emp.location = (x, 0, 0)
        emp.scale = (f, f, f)
        sc.collection.objects.link(emp)
        for p, pc in man["pieces"].items():
            load_mesh(sc, os.path.join(V2_GARDEN, "rbxmesh", pc["mesh"]), mat, "v2gd_" + p, parent=emp)

    def lineup(obs, path):
        V.assign(obs, "idle")
        sc = V.render_scene("vn3_lineup", (1700, 820), samples=64)
        V.clean_light(sc)
        V.place(sc, "vn3_" + C, 0.0)
        v3_standard(sc, -6.4)
        v2_garden(sc, 6.2)
        V.blocky_ref(sc, 12.0)
        sc.frame_set(0)
        me = bpy.data.meshes.new("bar")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((3.0, -1.6, GAME_H), None, (24.0, 0.02, 0.03)))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("vn3_bar", (0.85, 0.15, 0.2), emit=True))
        ob = bpy.data.objects.new("bar", me)
        ob.visible_shadow = False
        sc.collection.objects.link(ob)
        co = K.persp_camera(sc, (3.0, 0.0, 3.7), 60.0, 0.0, 0.0)
        co.data.type = "ORTHO"
        co.data.ortho_scale = 25.0
        V.cam_text(sc, co, "same scale as shown in the game (red line 6.70 = head top), left to right: blocky ruler = a 6.70 player "
                   "figure (classic proportions, reference only) | the gardener of today (v2, shown 6.03 tall) | v3 GARDENER "
                   "(new, VN3) | v3 Standard Eggs seller (approved)", 25.0 / 2, 25.0 * 820 / 1700 / 2, 0.30)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    GAME_H = 6.70
    # customer-side cameras (Blender: y forward = toward the street; the customer stands on the sidewalk, top 0.4)
    CAMS = {
        "adult_eye6.0_10studs": ((-0.8, 10.0, 6.0), (0.3, 0.0, 4.1)),
        "child_eye4.0_10studs": ((-0.8, 10.0, 4.0), (0.3, 0.0, 4.2)),
        "high_phone_view": ((-2.5, 11.0, 12.4), (0.3, 0.5, 3.6)),
        "adult_eye6.0_20studs": ((-1.5, 20.0, 6.0), (0.3, 0.0, 4.1)),
        "far_40studs": ((-4.0, 39.5, 13.0), (0.3, 0.0, 3.8)),
    }

    def play_view(obs, which, clip="idle", t=0.0, res=(1280, 720), tag="rest"):
        V.assign(obs, clip, only=C)
        sc = V.render_scene("vn3_play", res, floor=V.hex_lin("#E4ECEC"), samples=48)
        V.place(sc, "vn3_" + C)
        stall_scene(sc)
        sc.frame_set(int(round(t * FPS)))
        eye, tgt = CAMS[which]
        co = V.look_camera(sc, eye, tgt, fov_v=(70.0 if "40" not in which else 40.0))
        p = os.path.join(EVID, "VN3_3_play_%s_%s.png" % (which, tag))
        K.do_render(sc, p)
        bpy.data.scenes.remove(sc)
        V.assign(obs, "idle")
        return p

    def turnaround(obs, path):
        V.assign(obs, "idle")
        tiles = []
        for i, (az, lab) in enumerate(((0, "front"), (35, "three-quarter"), (90, "side (her right)"), (180, "back"))):
            sc = V.render_scene("vn3_turn", (400, 560), floor=V.hex_lin("#E4ECEC"), samples=64)
            V.clean_light(sc)
            V.place(sc, "vn3_" + C)
            sc.frame_set(0)
            co = K.persp_camera(sc, (0.6, 0.5, 3.6), 30.0, 6.0, az)
            co.data.type = "ORTHO"
            co.data.ortho_scale = 8.6
            V.cam_text(sc, co, "garden v3 rest: %s" % lab, 8.6 * 400 / 560 / 2, 4.3, 0.24)
            p = os.path.join(V.TMP, "turn_%d.png" % i)
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        return V.stitch([tiles], path)

    KEYF = {"idle": [0.0, 2.4, 2.8, 3.0, 3.45, 3.85, 4.5, 5.0],
            "greet": [0.0, 0.15, 0.30, 0.44, 0.58, 0.70, 0.90, 1.06],
            "thanks": [0.0, 0.15, 0.30, 0.48, 0.62, 0.82, 1.1, 1.4],
            "shrug": [0.0, 0.2, 0.38, 0.7, 1.0, 1.2, 1.35, 1.5],
            "action": [0.55, 0.85, 1.15, 1.6, 2.05, 2.65, 3.1, 3.6]}

    def strip(obs, clip, path):
        """one row from the customer (adult eye, 10 studs, the booth behind her), one side cut (orthographic from her
        right; the camera's near plane cuts the scene at x = 0.4, so the booth, the tree and her right side are cut
        away and the profile of head, hat and arms against the booth line shows), one oblique from her front-left"""
        times = KEYF[clip]
        V.assign(obs, clip, only=C)
        rows = []
        for view in ("customer", "side", "oblL"):
            row = []
            for i, t in enumerate(times):
                sc = V.render_scene("vn3_strip", (210, 300), floor=V.hex_lin("#E4ECEC"), samples=16)
                V.place(sc, "vn3_" + C)
                stall_scene(sc, tree=(view != "side"))
                sc.frame_set(int(round(t * FPS)))
                if view == "customer":
                    co = V.look_camera(sc, (-0.6, 13.5, 6.0), (0.4, 0.4, 4.2), fov_v=42.0)
                    V.cam_text(sc, co, "%s %.2fs" % (clip, t), 0.38, 0.54, 0.06, dist=1.0)
                elif view == "oblL":
                    co = V.look_camera(sc, (-7.0, 7.5, 6.0), (0.3, 0.2, 4.3), fov_v=42.0)
                    V.cam_text(sc, co, "oblique L %.2fs" % t, 0.38, 0.54, 0.06, dist=1.0)
                else:
                    co = V.look_camera(sc, (30.0, 0.0, 4.2), (0.0, 0.0, 4.2), ortho=8.4)
                    co.data.clip_start = 29.6
                    V.cam_text(sc, co, "side cut x<0.4 %.2fs" % t, 8.4 * 210 / 300 / 2, 4.2, 0.32, dist=29.7)
                p = os.path.join(V.TMP, "strip_%s_%s_%d.png" % (clip, view, i))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                row.append(p)
            rows.append(row)
        V.assign(obs, "idle")
        return V.stitch(rows, path)

    # the worst self-intersection candidates, each from the side that shows it best
    SELF_VIEWS = [("greet", 0.32, (-6.0, 1.5, 6.6), (-0.9, 0.0, 6.0), "fingertips at the brim (left side, close)"),
                  ("greet", 0.70, (-2.0, 9.0, 6.6), (-1.6, 0.0, 6.0), "wave beside her head"),
                  ("idle", 3.45, (6.0, 4.5, 5.0), (1.2, 1.0, 4.4), "can held up, top toward her (right oblique)"),
                  ("thanks", 0.30, (6.5, 3.0, 5.5), (1.2, 0.8, 4.6), "cheers: can raised (right side)"),
                  ("shrug", 0.70, (-6.5, 4.0, 5.5), (-1.4, 0.4, 4.6), "shrug: left forearm out (left oblique)"),
                  ("action", 1.15, (6.5, 6.0, 5.2), (2.0, 0.6, 3.6), "pouring over the pot (right front)"),
                  ("action", 1.15, (0.6, -7.0, 5.5), (1.8, 0.4, 3.8), "pouring, from behind (booth side)"),
                  ("action", 3.10, (-6.0, 6.0, 5.5), (-1.2, 0.6, 4.6), "happy fist (left front)")]

    def self_views(obs, path):
        tiles = []
        for i, (clip, t, eye, tgt, lab) in enumerate(SELF_VIEWS):
            V.assign(obs, clip, only=C)
            sc = V.render_scene("vn3_self", (330, 330), floor=V.hex_lin("#E4ECEC"), samples=32)
            V.place(sc, "vn3_" + C)
            sc.frame_set(int(round(t * FPS)))
            co = V.look_camera(sc, eye, tgt, fov_v=36.0)
            V.cam_text(sc, co, "%s %.2fs: %s" % (clip, t, lab), 0.33, 0.33, 0.032, dist=1.0)
            p = os.path.join(V.TMP, "self_%d.png" % i)
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        V.assign(obs, "idle")
        return V.stitch([tiles[:4], tiles[4:]], path)

    # fix round 1: the review's close views (RC6), my own cameras near theirs
    CLOSE = [("action", 1.15, (1.3, 4.6, 3.6), (2.95, 1.0, 3.2), 40.0, "VN3_7_fix1_action1.15_pour_close_pot.png"),
             ("action", 1.40, (1.3, 4.6, 3.6), (2.95, 1.0, 3.2), 40.0, "VN3_7_fix1_action1.40_pour_close_pot.png"),
             ("thanks", 0.48, (3.6, 3.2, 2.4), (1.8, 1.0, 4.6), 50.0, "VN3_7_fix1_thanks0.48_cheers_cLow.png"),
             ("action", 1.15, (5.2, -2.2, 4.6), (2.0, 0.3, 4.0), 45.0, "VN3_7_fix1_action1.15_pour_from_booth_side.png")]

    def close_views(obs):
        out = []
        for clip, t, eye, tgt, fov, name in CLOSE:
            V.assign(obs, clip, only=C)
            sc = V.render_scene("vn3_close", (1280, 720), floor=V.hex_lin("#E4ECEC"), samples=48)
            V.place(sc, "vn3_" + C)
            stall_scene(sc, tree=False)
            sc.frame_set(int(round(t * FPS)))
            V.look_camera(sc, eye, tgt, fov_v=fov)
            p = os.path.join(EVID, name)
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            out.append(p)
        V.assign(obs, "idle")
        return out

    def renders(obs, which="all"):
        os.makedirs(EVID, exist_ok=True)
        os.makedirs(V.TMP, exist_ok=True)
        out = []
        if which in ("all", "look"):
            out.append(turnaround(obs, os.path.join(EVID, "VN3_1_turnaround_garden_rest.png")))
            out.append(lineup(obs, os.path.join(EVID, "VN3_2_lineup_standard_garden_v2_player.png")))
            for w in CAMS:
                out.append(play_view(obs, w))
            for w in ("adult_eye6.0_10studs", "child_eye4.0_10studs", "high_phone_view", "adult_eye6.0_20studs"):
                out.append(play_view(obs, w, "action", 1.15, tag="action1.15_pouring"))
            out.append(play_view(obs, "adult_eye6.0_10studs", "action", 3.6, tag="action3.60_flower_open"))
            out.append(play_view(obs, "adult_eye6.0_20studs", "action", 3.6, tag="action3.60_flower_open"))
            out.append(play_view(obs, "adult_eye6.0_10studs", "greet", 0.32, tag="greet0.32_hat_tip"))
            out.append(play_view(obs, "adult_eye6.0_10studs", "greet", 0.70, tag="greet0.70_wave"))
            out.append(play_view(obs, "child_eye4.0_10studs", "thanks", 0.30, tag="thanks0.30_cheers"))
            out.append(play_view(obs, "adult_eye6.0_10studs", "idle", 3.45, tag="idle3.45_peek"))
            out.append(play_view(obs, "far_40studs", "action", 3.6, tag="action3.60_flower_open"))
            out.append(self_views(obs, os.path.join(EVID, "VN3_5_self_intersection_candidates.png")))
            out += close_views(obs)
        if which in ("all", "look", "strips"):
            for clip in CLIP_NAMES:
                out.append(strip(obs, clip, os.path.join(EVID, "VN3_4_strip_garden_%s.png" % clip)))
        return out

    def main(mode):
        sc, obs, mats = V.build()
        st = V.stats(obs)
        result = {"tris": st}
        for r in V.REACH:
            print("[vn3g] reach %-8s %-6s %s t=%.2f |target - shoulder| = %.3f (max %.2f)" % r)
        for s_ in SOLVED:
            print("[vn3g] solved %s %s: hand %s pole %s miss %.4f can tilt %.1f" % s_)
        if mode == "stats":
            return result
        export_only = mode == "export"
        mode = "all" if export_only else mode
        if mode == "all":
            man = fix_manifest(V.convert(V.export(sc, obs)))
            result.update({"height": man["characters"][C]["height"], "top": man["characters"][C]["top"],
                           "size": man["characters"][C]["size"]})
        V.parent_pieces(obs)
        V.author(obs)
        motion = V.read_back()
        result["motionWorst"] = V.verify(sc, obs, motion)
        if mode == "all":
            V.write_text(V.MOTION_JSON, json.dumps(motion, indent=1) + "\n")
            V.write_motion_luau(motion)
            V.save_blend(sc)
        if not export_only:
            result["renders"] = renders(obs, "all" if mode in ("all", "look") else mode)
        if mode == "all":
            V.save_blend(sc)
        return result

    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        V.authored()
        RESULT = main(_argv[0] if _argv else "stats")
        print("[vn3g] RESULT", json.dumps(RESULT, default=str))


if __name__ == "__main__" and not IN_BLENDER:
    if "--check" in sys.argv:
        check()
    elif "--v2" in sys.argv:
        v2_measure()
    elif "--clips" in sys.argv:
        A = V.authored()
        for r in V.REACH:
            print("reach %-8s %-6s %s t=%.2f |target - shoulder| = %.3f (max %.2f)" % r)
        for s in SOLVED:
            print("solved %s %s: hand %s pole %s rose miss %.4f can tilt %.1f deg" % s)
        for n in CLIP_NAMES:
            d, loop, tr, holds = A[C][n]
            tilts, rolls = [], []
            for f in range(0, int(round(d * FPS)) + 1, 5):
                W_, _ = pose(C, V.piece_table(C), tr, f / FPS)
                tilts.append(can_tilt(W_["Can"]))
                rolls.append(can_roll(W_["Can"]))
            print(n, d, loop, {p: len(k) for p, k in tr.items()}, [(h["piece"], h["kind"]) for h in holds],
                  "can tilt %.1f .. %.1f deg (+ = toward the spout), sideways %.1f .. %.1f" % (min(tilts), max(tilts), min(rolls), max(rolls)))
    else:
        print(__doc__)
