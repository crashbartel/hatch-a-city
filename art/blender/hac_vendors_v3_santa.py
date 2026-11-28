"""Hatch a City - vendor figures v3: SANTA (`santa`) on the v3 figure kit (M15 Part B, worker VN4, after gate G1).

Contract: docs/M15_PART_B_CONTRACT.md. Plan: docs/M15_PART_B_PLAN.md section 2. Kit and its report:
art/blender/hac_vendors_v3.py (READ-ONLY, imported, never edited or re-run), docs/m15/VN1_vendor_kit_standard.md.
Report: docs/m15/VN4_vendor_santa.md. NOT imported into Studio by its author.

This file IMPORTS the kit module and reuses its figure numbers, maths, IK, clip tools, exporters, Luau writers and the
parts of `--check` that are not tied to the Egg Shop. At import it re-points the kit's output paths to this set
(art/export/vendors_v3_santa/, its own palette file, its own .blend / pose dump, evidence VN4), registers `santa` in the
kit's tables (CHARS, PIECES, ARMS, STALLS, CLIPS, ...) and replaces the few kit functions that are hard-coded to the
Standard seller or the Egg Shop (listed in the report under "Kit changes the lead should fold in later").

THE FIGURE: the kit's blocky avatar, 6.70 studs to the top of the head block (scale factor 1.0); the hat rises above it.
Pieces (9): Body (legs, boots, coat skirt, AND what never moves: the sack, the candy-cane lantern post), Torso (coat,
belly, belt, chest beard), Head (face, jaw beard, moustache, hat), ArmR / ArmL, ForeR / ForeL (sleeve, fur cuff, green
mitten), Gift (the ribboned gift egg in the sack's mouth; the only SCALED piece), Lamp (the lantern glass, emissive).
Rest pose = the meshes = idle's first key: arms hanging relaxed, a little forward (no counter).

HIS STAND (no counter): the corner the client builds at run time (src/client/Santa.luau, CORNER table, x1.2 about the
corner's front line), measured from the santa_corner_v1 meshes into Santa's FIGURE frame (origin = his feet, x = his
right, y up, z back, forward = -z, world studs): STALLS["santa_corner"] below, with its rules in words.

Run HEADLESS only (the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_vendors_v3_santa.py -- <mode>
Modes: stats   build + triangle stats
       all     build, export OBJ / FBX, .mesh v2.00 + manifest, author clips (Blender actions), read back, verify,
               motion JSON + generated Luau, pose dump, save .blend, --check, renders
       renders build + clips (no export) + every render
Plain Python 3 (use -B):
  python -B art/blender/hac_vendors_v3_santa.py --check   the kit's checks + the stand, the figure against itself,
                                                          the game's blends, carry windows, the stand boxes against
                                                          the real corner meshes
  python -B art/blender/hac_vendors_v3_santa.py --clips   reach diagnostics of the authored clips
"""
import os, sys, json, math, gzip

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_vendors_v3 as V            # noqa: E402  the approved kit, READ-ONLY (imported, never edited)
K = V.K
RF, vadd, vsub, vmul, vlen, vnorm, key = V.RF, V.vadd, V.vsub, V.vmul, V.vlen, V.vnorm, V.key

ID = "santa"
SET = "vendors_v3_santa"
GEN = "art/blender/hac_vendors_v3_santa.py"
EXPORT = os.path.join(PROJ, "art", "export", SET)

# ------------------------------------------------------------------ re-point every output of the kit to this set
V.SET = SET
V.GEN = GEN + " (kit art/blender/hac_vendors_v3.py, read-only)"
V.EXPORT = EXPORT
V.EVID = os.path.join(PROJ, "evidence", "2026-11-22", "m15", "VN4")
V.SCRATCH = os.path.join(PROJ, "VN4_scratch")
V.BLEND = os.path.join(HERE, "hac_vendors_v3_santa.blend")
V.POSES = os.path.join(HERE, "hac_vendors_v3_santa_poses.json.gz")
V.MANIFEST = os.path.join(EXPORT, "manifest.json")
V.MOTION_JSON = os.path.join(EXPORT, "vendors_v3_santa_motion.json")
V.LUAU_DIR = os.path.join(EXPORT, "luau")
V.OBJ = os.path.join(EXPORT, "obj", "vendors_v3_santa.obj")
V.FBX = os.path.join(EXPORT, "fbx", "vendors_v3_santa.fbx")
V.RBX = os.path.join(EXPORT, "rbxmesh")
V.PALETTE_FILE = "hac_vendors_v3_santa_palette.png"
V.MESH_PREFIX = "rbxasset://HAC/%s/" % SET
V.MANIFEST_LUAU = os.path.join(V.LUAU_DIR, "VendorsV3ManifestSanta.luau")
KIT_EXPORT = os.path.join(PROJ, "art", "export", "vendors_v3")          # read only (line-up: the Standard seller)
CORNER = os.path.join(PROJ, "art", "export", "santa_corner_v1")          # read only (the stand)
S1 = os.path.join(PROJ, "art", "export", "santa_v1")                     # read only (today's Santa)
S2 = os.path.join(PROJ, "art", "export", "santa_v2")

# ------------------------------------------------------------------ palette: the kit's 26 columns + Santa's (appended)
SANTA_COLOURS = [
    ("santa_red",      "C8433F", False),   # coat, trousers, hat, ribbons (today's xm_red)
    ("santa_red_dark", "A3332F", False),   # hat lining fold, sack tie
    ("fur",            "F5F8FF", False),   # fur trims, bobble (today's xm_snow)
    ("beard",          "FBF8F0", False),   # beard, moustache, eyebrows, hair (today's trim_white)
    ("beard_shade",    "D9E1EC", False),   # underside of the beard (today's sa_beard_shade)
    ("boot",           "2A2230", False),   # boots, belt
    ("gold",           "EDBB3F", False),   # buckle, bow knot, jingle bells (today's xm_gold)
    ("mitten",         "2F7D4E", False),   # mittens (today's xm_green)
    ("kraft",          "D2A064", False),   # sack (today's xm_kraft)
    ("kraft_dark",     "9A6B45", False),   # sack bottom / opening (today's xm_log)
    ("nose",           "EE9A86", False),   # nose, cheeks (today's sa_cheek)
    ("metal",          "4C505B", False),   # lantern frame
    ("lit_warm",       "FFAA4A", True),    # lantern glass (glows)
]
PALETTE = list(V.PALETTE) + SANTA_COLOURS
assert len(PALETTE) <= 64 and len({n for n, _, _ in PALETTE}) == len(PALETTE)
V.PALETTE = PALETTE
K.PALETTE = list(PALETTE)
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
K.PALETTE_FILE = V.PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, V.PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = V.MESH_PREFIX

# ------------------------------------------------------------------ the character's tables (registered in the kit)
V.CHARS = [ID]
V.LABELS = {ID: "Santa"}
V.CAPS = {ID: 2200}
# plan 2.6: Santa's thanks is THE GIFT, "up to 3.2 s" (the kit's generic 1.4 s limit stays for the other sellers)
V.LIMITS = dict(V.LIMITS, thanks=(0.5, 3.2))
V.TOP_RANGE = (7.25, 7.55)              # the hat (the kit's 7.15-7.25 was the Standard's bun)
V.HAND_FLOOR = -1.0e9                    # no counter: the kit's IK hand floor (a counter number) is switched off
WAIST, NECK, HEAD_TOP = V.WAIST, V.NECK, V.HEAD_TOP
V.ARMS[ID] = {"alpha": 10.0, "beta": 55.0}   # hanging rest: upper arm 10 deg forward, forearm 55 deg below horizontal

SAN = {   # Blender design coords (x his right, y forward, z up), studs
    "sack": (-3.05, 1.00),               # sack centre on the ground (v1: (-1.74, 1.44) x1.2; moved out for the wider body)
    "sack_neck": 1.85, "ruffle_top": 2.40,
    "gift": (-3.05, 1.00, 2.62),         # the gift egg's centre at rest: peeking out of the sack's mouth
    "gift_r": 0.30, "gift_sz": 1.30,
    "post": (-7.08, 1.44),               # the candy-cane lantern post: v1 corner (-5.90, 1.20) x1.2, unchanged spot
    "post_h": 3.60, "lamp": (-6.46, 1.44, 2.54),   # the lantern glass centre (v1 x1.2)
}
_R, _L = V.arm_rest(ID, 1), V.arm_rest(ID, -1)
V.PIECES[ID] = {
    "Body": (V.P((0, 0, 0)), None, False, 0.0),
    "Torso": (V.P((0, 0, WAIST)), "Body", False, 0.0),
    "Head": (V.P((0, 0, NECK)), "Torso", False, 0.0),
    "ArmR": (V.P(_R["S"]), "Torso", False, 0.0),
    "ArmL": (V.P(_L["S"]), "Torso", False, 0.0),
    "ForeR": (V.P(_R["E"]), "ArmR", False, 0.0),
    "ForeL": (V.P(_L["E"]), "ArmL", False, 0.0),
    "Gift": (V.P(SAN["gift"]), "Body", True, 0.0),     # scaled: the hand-over pop (scale 0) and the refill in the sack
    "Lamp": (V.P(SAN["lamp"]), "Body", False, 0.0),
}
V.ORDER[ID] = list(V.PIECES[ID])
_o = V.ORDER[ID]
assert len(_o) <= V.MAX_PIECES and len(_o) <= 10 and _o[:7] == V.FIGURE_PIECES
assert all(V.PIECES[ID][n][1] is None or _o.index(V.PIECES[ID][n][1]) < _o.index(n) for n in _o)
EMISSIVE_PIECES = {"Lamp"}
STATIC = ("Body", "Lamp")                # never move (asserted)

# ------------------------------------------------------------------ HIS STAND in the figure frame (VN4 measurement)
# How: src/client/Santa.luau builds the corner at run time (CORNER table, T.SCALE 1.2 about FRONT_Z; Santa's feet =
# the corner origin x 1.2 = stand * (0, 0, 0.88), world (-270, 0, 28.38) in the lane place, facing -Z). Every object
# within ~6 studs: its santa_corner_v1 .mesh files posed by the layout row (yaw, position) and scaled 1.2 into this
# frame (VN4_scratch/stand_measure.py; --check re-derives them and asserts each box holds its object's parts). Edit-mode
# Studio read (HatchACity_pb_vendors.rbxlx): nothing static stands within 6 studs of his feet (ground = Baseplate y 0;
# the sidewalk's back edge 5.4 studs in front, top y 0.4). Boxes: (lo, hi), Roblox axes (x right, y up, z back).
STAND_BOXES = {
    "arch_post_l":  ((-4.48, 0.00, -4.68), (-3.44, 8.34, -3.36)),   # log post + garland wraps + snow pad
    "arch_post_r":  ((3.44, 0.00, -4.68), (4.48, 8.34, -3.36)),
    "arch_brace_l": ((-3.82, 6.53, -4.14), (-2.72, 7.99, -3.90)),   # corner braces
    "arch_brace_r": ((2.72, 6.53, -4.14), (3.82, 7.99, -3.90)),
    "arch_lights":  ((-3.46, 7.13, -4.63), (3.46, 7.54, -4.42)),    # the light string: lowest thing under the beam
    "arch_beam":    ((-4.92, 7.44, -4.56), (4.92, 10.14, -3.69)),   # beam, garland, board ("Santa"), snow caps
    "gifts_c":      ((3.10, 0.00, -1.17), (4.81, 1.34, 0.30)),      # gift pile at his right
    "gifts_b":      ((2.31, 0.00, 1.84), (4.35, 1.74, 2.96)),       # gift pile behind his right
    "sleigh":       ((-3.60, 0.04, 3.48), (4.76, 4.37, 7.08)),      # the sleigh behind him
    "mound_arch":   ((4.10, 0.00, -3.41), (5.26, 0.34, -2.04)),
    "reindeer_b":   ((4.47, 0.00, 1.05), (11.01, 3.11, 4.47)),
    "drift_back":   ((-2.57, 0.00, 4.87), (-0.79, 0.46, 9.05)),
    "drift_back_e": ((3.06, 0.00, 4.82), (4.86, 0.46, 8.98)),
    "barrier":      ((5.17, 0.00, -1.64), (9.23, 1.73, -0.64)),
    "tree":         ((-9.14, 0.00, 3.62), (-4.34, 9.66, 8.38)),
    "brazier":      ((-6.89, 0.00, -4.96), (-5.11, 2.42, -3.08)),
    "lamp_east":    ((4.88, 0.00, -5.24), (6.97, 5.22, -3.76)),
    "mound_west":   ((-9.47, 0.00, -2.61), (-8.25, 0.34, -1.30)),   # near his lantern post (Body), not near him
    "mound_tree":   ((-10.06, 0.00, -0.35), (-8.00, 0.55, 2.01)),
}
BOX_OF = {   # corner layout row -> the boxes that stand for it (asserted against the meshes by --check)
    "Arch": ["arch_post_l", "arch_post_r", "arch_brace_l", "arch_brace_r", "arch_lights", "arch_beam"],
    "GiftsC": ["gifts_c"], "GiftsB": ["gifts_b"], "Sleigh": ["sleigh"], "MoundArch": ["mound_arch"],
    "ReindeerB": ["reindeer_b"], "DriftBack": ["drift_back"], "DriftBackEast": ["drift_back_e"],
    "Barrier": ["barrier"], "Tree": ["tree"], "Brazier": ["brazier"], "LampEast": ["lamp_east"],
    "MoundWest": ["mound_west"], "MoundTree": ["mound_tree"],
}
V.STALLS["santa_corner"] = {
    "label": "Santa's corner (built by the client, x1.2), no counter",
    "boxes": STAND_BOXES,
    "feet_world": "(-270.00, 0.00, 28.38) facing -Z: SantaStand * CFrame.new(0, 0, FRONT_Z * (1 - SCALE)), lane place",
    "rules": {
        "S1 parts": "no vertex of any piece (Body included) inside any stand box, every 0.01 s of every clip, and no "
                    "triangle crossing one (exact test every 0.05 s); the same against the real corner meshes",
        "S2 arch line": "nothing forward of f 3.30 (0.06 behind the arch's snow pads, 0.41 behind its posts): the "
                        "customer's side of the arch stays free and every hand-over happens behind the arch",
        "S3 ground": "no moving piece below y 0.02 (Body and the sack rest ON the ground at 0)",
        "S4 readable": "at every key gesture's peak, every vertex of the gesturing hands / shown prop, seen from a "
                       "customer 10 studs in front (eye 5.6 and 3.6, x 0), passes through the arch opening: at the "
                       "arch plane (f 4.0) |x| <= 3.40 (posts' inner faces 3.44) and y <= 7.08 (the light string "
                       "7.13); and the gesturing hand centres / the shown gift stay above y 3.00 (over the sack "
                       "and the gift piles)",
        "S5 head turn": "the game's +-30 deg head turn in idle: head, hat and beard keep S1 to S3",
        "S6 props": "the hands never enter the sack, the coat skirt, the lantern post or the gift at rest (the "
                    "left hand that takes the gift excepted while it takes it)",
        "headroom": "free height under the arch: 7.13 above the ground under the light string (|x| <= 3.46), 6.53 "
                    "at the braces; the hat top is 7.37, but Santa never stands under the arch (it is 3.36 studs in "
                    "front of his feet); nothing hangs above Santa himself",
    },
    "arch_f": 3.30, "ground_y": 0.02, "read_x": 3.40, "read_y": (3.00, 7.08), "read_eye": (10.0, (5.6, 3.6)), "read_plane": 4.0,
}
V.STALL_OF[ID] = "santa_corner"


# ------------------------------------------------------------------ clips (Roblox axes; signs as the kit: Torso / Head
# rx < 0 leans the top forward, ry < 0 turns toward his right (+X), rz > 0 tilts the top toward his left)
THANKS_CALM = 0.10                     # fix round 1: the left hand rests this long at the start (the game's blend is calm)
GRIP_G = 0.75                          # the gift sits on the forearm axis 0.75 beyond the hand centre: held by its bow
GIFT_SHOW, GIFT_POP = 1.45, 1.70
IDLE_OFF = (2.35, 3.50)
BEARD_LINE = 5.60                      # fix round 1: the head block is beard white below this                # the idle pat: the left hand is off its rest 1.15 s (busy window, < 1.18)
WINDOW_MAX = 1.18                      # lead (after RC5): every carry / busy window at least 0.02 under the game's 1.2 s
PAT_Y, PAT_X = 0.94, 0.05                # the pat's hand centre above / beside the gift's centre
POLE_OUT_L = [-1.0, -0.2, 0.35]        # left elbow out to his side
POLE_PAT = [-0.6, 0.8, 0.2]            # left elbow up and out: the mitten comes DOWN onto the gift
OUT_R = RF(2.0, 3.0, 0.72)             # the right hand a little outward (while the torso turns to his left)
OUT_L = RF(-2.0, 4.05, 0.60)           # the left hand's way up and down: out and up first (clear of the belly and the gift)
OUT_R2 = RF(2.25, 3.15, 0.70)          # further out while he leans to the sack in the gift
DOWN_L = RF(-2.15, 3.95, 0.60)           # ... and its way down (out, clear of the coat)
UP_L = RF(-1.8, 4.1, 0.65)             # fix round 1: the greet's way up, straight up and inside (clear of the gift in blends)
BELLY, POLE_BELLY = (1.55, 3.45, 1.25), [1.0, 0.0, 0.0]   # the action's right mitten on the belly
BELLY_L, POLE_BELLY_L = (-1.7, 3.4, 1.2), [-1.0, -0.6, 0.2]   # ... and the left (its own: the sack is on this side)
SIDE_L, SIDE_R = RF(-2.5, 3.9, 0.7), RF(2.25, 3.55, 0.8)   # on the way to and from the belly's sides


def gift_rest():
    return V.bl2rbx(SAN["gift"])


def torso_pt(c, tr, p):
    """a model-space point that rides on the Torso (the belly) as the clip moves it"""
    return lambda t: V.world_point(c, tr, "Torso", t, p)


def s_idle():
    """hanging arms, breathing; ONE fidget (2.3-3.7 s): he turns to his sack and pats the gift twice, then a small
    silent chuckle (3.9-4.7 s); the loop closes"""
    c, d = ID, 7.0
    tr = V.new_tracks(c, d)
    G = gift_rest()
    above = vadd(G, [PAT_X, PAT_Y + 0.22, 0.0])
    pat = vadd(G, [PAT_X, PAT_Y, 0.0])          # the mitten's underside meets the gift's bow (asserted: touches)
    tr["Torso"] = [key(0), key(1.3, rot=(0.8, 0, 0.6)), key(2.35, rot=(0.2, 0, 0)), key(2.65, rot=(-5, 10, 7)),
                   key(3.25, rot=(-5, 10, 7)), key(3.5, rot=(0, 0, 0)), key(3.75, pos=(0, 0.05, 0), rot=(2, 0, 0)),
                   key(3.95), key(4.15, pos=(0, 0.05, 0), rot=(2, 0, 0)), key(4.4), key(5.6, rot=(0.8, 0, -0.6)),
                   key(d)]
    tr["Head"] = [key(0), key(1.2, rot=(1.5, 0, -1.5)), key(2.35), key(2.65, rot=(-2, 24, 0)), key(3.25, rot=(-2, 24, 0)),
                  key(3.5), key(3.75, rot=(7, 0, 2)), key(3.95, rot=(2, 0, 0)), key(4.15, rot=(7, 0, -2)), key(4.5),
                  key(6.0, rot=(-2, -6, 0)), key(d)]
    V.ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (IDLE_OFF[0], "rest", "sine_inout"), (2.52, RF(-2.0, 3.9, 0.95), "sine_inout"),
                         (2.68, above, "quad_in"), (2.82, pat, "quad_out"), (2.96, above, "quad_in"),
                         (3.1, pat, "quad_out"), (3.25, above, "sine_inout"), (3.4, RF(-1.95, 4.0, 0.9), "sine_inout"),
                         (IDLE_OFF[1], "rest", "linear"), (d, "rest", "linear")],
             [(0.0, "rest", "linear"), (IDLE_OFF[0], "rest", "sine_inout"), (2.5, POLE_OUT_L, "linear"),
              (2.58, POLE_PAT, "linear"), (3.25, POLE_PAT, "sine_inout"), (IDLE_OFF[1], "rest", "linear"),
              (d, "rest", "linear")], clip="idle", step=V.HOLD_STEP)
    V.ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (IDLE_OFF[0], "rest", "sine_inout"), (2.6, OUT_R, "sine_inout"),
                        (3.25, OUT_R, "sine_inout"), (IDLE_OFF[1], "rest", "linear"), (d, "rest", "linear")], clip="idle",
             step=V.HOLD_STEP)        # while he turns to the sack, the right hand eases outward, clear of the skirt
    # fix round 1 (RC7 S1): the pat as a carry window in the idle's data (the game waits instead of blending the mitten
    # through the gift); a data window only: the gift does not move ("kind": "window")
    return d, True, tr, [{"piece": "Gift", "by": "ForeL", "t0": IDLE_OFF[0], "t1": IDLE_OFF[1], "kind": "window"}]


def s_greet():
    """a big wave with his left mitten above his head, the belt bells jingle (torso wiggle), head tilt"""
    c, d = ID, 1.2
    tr = V.new_tracks(c, d)
    up = RF(-2.55, 6.15, 0.45)
    a, b = RF(-2.12, 6.32, 0.5), RF(-2.9, 6.08, 0.45)
    pole = [(0.0, "rest", "linear"), (0.16, "rest", "sine_inout"), (0.36, [-1.0, -0.75, 0.15], "linear"),
            (0.95, [-1.0, -0.75, 0.15], "sine_inout"), (1.08, POLE_OUT_L, "linear"), (d, "rest", "linear")]
    V.ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (0.2, UP_L, "sine_inout"), (0.36, up, "sine_inout"),
                         (0.48, a, "sine_inout"), (0.62, b, "sine_inout"), (0.76, a, "sine_inout"), (0.9, b, "sine_inout"),
                         (1.07, DOWN_L, "sine_out"), (1.2, "rest", "linear")], pole, clip="greet")
    tr["Torso"] = [key(0), key(0.3, pos=(0, 0.04, 0), rot=(-1, 4, 3)), key(0.45, rot=(-1, 4, -1)),
                   key(0.6, pos=(0, 0.04, 0), rot=(-1, 4, 3)), key(0.75, rot=(-1, 4, -1)),
                   key(0.9, pos=(0, 0.03, 0), rot=(-1, 3, 2)), key(d)]
    tr["Head"] = [key(0), key(0.3, rot=(-2, 6, -8)), key(0.9, rot=(-2, 4, -6)), key(d)]
    V.ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (d, "rest", "linear")], clip="greet")
    return d, False, tr, []


def s_thanks():
    """THE GIFT (plan 2.6, today's v2 thanks): he turns to the sack, takes the ribboned gift egg out by its bow (0.5),
    holds it out to the customer with both mittens (1.05-1.7), the hand-over pop (it swells and vanishes toward the
    customer, 1.7-1.86), a happy "ho" bounce, and a new gift pops up in the sack's mouth (2.35-2.65). The gift is in a
    hand 0.50-1.70 = 1.2 s"""
    c, d = ID, 3.0
    tr = V.new_tracks(c, d)
    G = gift_rest()
    t_grab, t_out = 0.45, 1.62                            # in a hand 1.17 s (lead: at least 0.02 under 1.2)
    lift = vadd(G, [0.35, 0.95, -0.2])
    show = RF(-0.10, 4.45, 2.15)                          # the gift's centre, held out in front of his chest
    tr["Torso"] = [key(0), key(0.35, rot=(-8, 13, 9)), key(t_grab, rot=(-8, 13, 9)), key(0.65, rot=(-4, 5, 3)),
                   key(0.85, rot=(-6, -2, 0)), key(t_out, rot=(-6, -2, 0)), key(1.85, rot=(-2, 0, 0)),
                   key(2.05, pos=(0, 0.06, 0), rot=(3, 0, 0)), key(2.25), key(2.45, pos=(0, 0.05, 0), rot=(3, 0, 0)),
                   key(2.7), key(d)]
    tr["Head"] = [key(0), key(0.35, rot=(-4, 22, 0)), key(t_grab, rot=(-4, 22, 0)), key(0.7, rot=(-4, 10, 0)),
                  key(0.9, rot=(-5, 0, 3)), key(t_out, rot=(-5, 0, 3)), key(2.05, rot=(8, 0, -3)), key(2.25, rot=(2, 0, 0)),
                  key(2.45, rot=(8, 0, 3)), key(2.75), key(d)]
    V.ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (THANKS_CALM, "rest", "sine_inout"),
                         (THANKS_CALM + 0.1, vadd(V.rest_up(c, -1, 0.45, GRIP_G), [-0.2, 0.0, 0.0]), "sine_inout"),
                         (0.32, vadd(G, [0.0, 0.5, 0.0]), "sine_out"), (t_grab, G, "sine_inout"),
                         (0.6, lift, "sine_inout"), (0.7, RF(-0.95, 4.65, 1.95), "sine_inout"), (0.8, show, "sine_inout"),
                         (t_out, show, "sine_inout"), (1.85, RF(-1.9, 4.6, 1.4), "sine_inout"),
                         (2.1, V.rest_up(c, -1, 0.5, GRIP_G), "sine_inout"), (2.25, "rest", "linear"), (d, "rest", "linear")],
             [(0.0, "rest", "linear"), (THANKS_CALM, "rest", "sine_inout"), (THANKS_CALM + 0.1, POLE_OUT_L, "linear"),
              (0.6, POLE_OUT_L, "sine_inout"),
              (0.8, [-1.0, 0.0, 0.3], "linear"), (t_out, [-1.0, 0.0, 0.3], "sine_inout"), (2.1, POLE_OUT_L, "linear"),
              (2.25, "rest", "linear"), (d, "rest", "linear")], clip="thanks", step=0.01, grip=GRIP_G)
    beside = RF(1.05, 4.55, 1.95)                         # the right mitten close beside the (grown) gift
    V.ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (0.2, OUT_R2, "sine_inout"), (0.45, OUT_R2, "sine_inout"),
                        (0.68, RF(1.45, 4.25, 1.55), "sine_inout"), (0.85, beside, "sine_inout"), (t_out, beside, "sine_inout"),
                        (1.88, RF(1.9, 4.3, 1.4), "sine_inout"), (2.08, OUT_R, "sine_inout"),
                        (2.25, "rest", "linear"), (d, "rest", "linear")],
             [(0.0, "rest", "linear"), (0.45, "rest", "sine_inout"), (0.68, [1.0, 0.5, 0.3], "linear"),
              (t_out, [1.0, 0.5, 0.3], "sine_inout"), (2.25, "rest", "linear"), (d, "rest", "linear")], clip="thanks",
             step=V.HOLD_STEP)
    holds = [V.carry(c, tr, "Gift", -1, t_grab, t_out, [0, 0, 0], lambda t: V.mid(), grip=GRIP_G, step=0.01)]
    grow = V.scalar([(0.52, 1.0, "sine_inout"), (0.78, GIFT_SHOW, "linear"), (t_out, GIFT_SHOW, "linear")])
    for k in tr["Gift"]:                                  # it grows as it clears the sack (as today's v2 gift egg),
        if t_grab - 1e-9 <= k["t"] <= t_out + 1e-9:       # about its pivot = the grip point, so the hold is unchanged
            s = grow(k["t"])
            k["scale"] = V.clean((s, s, s), 4)
    last = tr["Gift"][-2]                                 # the carry's last key (t_out); then the rest key at d
    assert abs(last["t"] - t_out) < 1e-9, last
    p0 = last["pos"]
    tr["Gift"] = tr["Gift"][:-1] + [
        key(1.70, pos=vadd(p0, [0, 0.08, -0.25]), scale=(GIFT_POP,) * 3, ease="quad_in"),
        key(1.78, pos=vadd(p0, [0, 0.10, -0.45]), scale=(0, 0, 0), ease="constant"),
        key(1.82, pos=(0, 0, 0), scale=(0, 0, 0), ease="constant"),
        key(2.35, pos=(0, 0, 0), scale=(0, 0, 0), ease="back_out"),
        key(2.65, ease="sine_inout"), key(d)]
    tr["Gift"][len(tr["Gift"]) - 7]["ease"] = "quad_out"  # t_out -> 1.78: the swell
    return d, False, tr, holds


def s_shrug():
    c, d = ID, 1.5
    tr = V.new_tracks(c, d)
    o1, o2 = RF(2.6, 4.62, 0.75), RF(2.55, 4.55, 0.75)
    wps = [(0.0, "rest", "linear"), (0.15, RF(2.0, 3.95, 0.8), "sine_inout"), (0.38, o1, "sine_inout"), (1.0, o2, "sine_inout"), (1.2, RF(1.95, 3.85, 0.9), "sine_inout"),
           (1.4, "rest", "linear"), (1.5, "rest", "linear")]     # back in toward the body first: clear of the gift
    pr = [0.15, -1.0, 0.4]
    poles = [(0.0, "rest", "sine_inout"), (0.38, pr, "linear"), (1.0, pr, "sine_inout"), (1.4, "rest", "linear"),
             (1.5, "rest", "linear")]
    lift = V.scalar([(0.0, 0.0, "sine_inout"), (0.38, 0.1, "linear"), (1.0, 0.1, "sine_inout"), (1.4, 0.0, "linear")])
    tr["Torso"] = [key(0), key(0.38, rot=(1, 0, -2)), key(1.0, rot=(1, 0, -2)), key(1.4), key(d)]
    tr["Head"] = [key(0), key(0.38, rot=(-2, 0, 10)), key(0.7, rot=(-2, 0, 7)), key(1.0, rot=(-2, 0, 9)), key(1.4),
                  key(d)]
    V.ik_arm(c, tr, 1, wps, poles, clip="shrug", lift=lift)
    V.ik_arm(c, tr, -1, [(t, x if isinstance(x, str) else V.mirror(x), e) for t, x, e in wps],
             [(t, x if isinstance(x, str) else V.mirror(x), e) for t, x, e in poles], clip="shrug", lift=lift)
    return d, False, tr, []


def s_action():
    """HO HO HO (his role-specific motion, carried forward from M14's direction): both mittens on his belly, three big
    belly laughs (he rocks back, head thrown back, the belly bounces), then he leans toward the customer with a cheery
    nod and a right-hand wave down the street, back to rest. Nothing carried"""
    c, d = ID, 4.2
    tr = V.new_tracks(c, d)
    tr["Torso"] = [key(0), key(0.45, rot=(-2, 0, 0)), key(0.75, pos=(0, 0.07, 0), rot=(7, 4, 0), ease="quad_out"),
                   key(0.95, rot=(3, 0, 0), ease="quad_in"), key(1.2, pos=(0, 0.08, 0), rot=(8, -4, 0), ease="quad_out"),
                   key(1.4, rot=(3, 0, 0), ease="quad_in"), key(1.65, pos=(0, 0.08, 0), rot=(8, 4, 0), ease="quad_out"),
                   key(1.9, rot=(2, 0, 0)), key(2.5, rot=(-7, -6, 0)), key(3.2, rot=(-7, -6, 0)), key(3.8), key(d)]
    tr["Head"] = [key(0), key(0.45, rot=(-3, 0, 0)), key(0.75, rot=(14, 6, 3), ease="quad_out"),
                  key(0.95, rot=(6, 0, 0), ease="quad_in"), key(1.2, rot=(15, -6, -3), ease="quad_out"),
                  key(1.4, rot=(6, 0, 0), ease="quad_in"), key(1.65, rot=(15, 6, 3), ease="quad_out"),
                  key(1.9, rot=(3, 0, 0)), key(2.5, rot=(-6, -8, 4)), key(2.75, rot=(-1, -8, 4)), key(2.95, rot=(-6, -8, 4)),
                  key(3.2, rot=(-3, -6, 2)), key(3.8), key(d)]
    bl, br = torso_pt(c, tr, RF(*BELLY_L)), torso_pt(c, tr, RF(*BELLY))   # mittens at his belly
    V.ik_arm(c, tr, -1, [(0.0, "rest", "linear"), (0.28, SIDE_L, "sine_inout"), (0.45, bl, "sine_inout"), (2.0, bl, "linear"), (2.5, bl, "sine_inout"),
                         (3.3, bl, "sine_inout"), (3.55, RF(-1.75, 3.45, 1.2), "sine_inout"), (3.8, "rest", "linear"),
                         (d, "rest", "linear")],
             [(0.0, "rest", "linear"), (0.2, POLE_BELLY_L, "linear"), (3.3, POLE_BELLY_L, "sine_inout"),
              (3.8, "rest", "linear"), (d, "rest", "linear")], clip="action", step=V.HOLD_STEP)
    wave_a, wave_b = RF(2.5, 5.35, 1.05), RF(2.75, 5.0, 1.15)
    V.ik_arm(c, tr, 1, [(0.0, "rest", "linear"), (0.2, SIDE_R, "sine_inout"), (0.4, br, "sine_inout"), (2.0, br, "linear"),
                        (2.4, RF(2.2, 4.8, 1.1), "sine_inout"), (2.6, wave_a, "sine_inout"), (2.8, wave_b, "sine_inout"),
                        (3.0, wave_a, "sine_inout"), (3.2, wave_b, "sine_inout"), (3.8, "rest", "linear"),
                        (d, "rest", "linear")],
             [(0.0, "rest", "linear"), (0.2, POLE_BELLY, "linear"), (2.0, POLE_BELLY, "sine_inout"),
              (2.4, [1.0, -0.4, 0.3], "linear"), (3.2, [1.0, -0.4, 0.3], "sine_inout"), (3.8, "rest", "linear"),
              (d, "rest", "linear")], clip="action", step=V.HOLD_STEP)
    return d, False, tr, []


V.CLIPS[ID] = {"idle": s_idle, "greet": s_greet, "thanks": s_thanks, "shrug": s_shrug, "action": s_action}
V.GESTURE[ID] = {"idle": (2.68, 3.1, ["ForeL"]), "greet": (0.36, 0.9, ["ForeL"]), "thanks": (0.8, 1.62, ["ForeL", "ForeR"]),
                 "shrug": (0.38, 1.0, ["ForeR", "ForeL"]), "action": (0.75, 1.65, ["ForeR", "ForeL"])}
V.PEAKS[ID] = {"idle": [(2.82, ["ForeL"], "pats the gift")],
               "greet": [(0.62, ["ForeL"], "wave")],
               "thanks": [(1.4, ["ForeL", "ForeR", "Gift"], "holds the gift out"), (1.70, ["Gift"], "hand-over pop")],
               "shrug": [(0.7, ["ForeR", "ForeL"], "shrug")],
               "action": [(1.2, ["ForeR", "ForeL", "Head"], "ho ho ho"), (2.8, ["ForeR"], "waves down the street")]}
V.BUSY[ID] = {"idle": [{"piece": "ForeL", "t0": IDLE_OFF[0], "t1": IDLE_OFF[1]}]}   # the pat: the hand off rest   # the pat: a one-shot ending here holds rest

# ------------------------------------------------------------------ the figure against itself (kit method + Santa's)
V.SELF_CORE = {"Torso": ((-1.17, WAIST, -0.64), (1.17, NECK, 0.64)),       # the coat block (belly, chest beard: below)
               "Head": ((-0.75, NECK, -0.75), (0.75, HEAD_TOP, 0.75))}     # head block only (beard / hat: own boxes)
V.SELF_PAIRS = [("ForeR", "ForeL"), ("ForeR", "Torso"), ("ForeL", "Torso"), ("ForeR", "Head"), ("ForeL", "Head"),
                ("ArmR", "Head"), ("ArmL", "Head"), ("ArmR", "ArmL"), ("ForeR", "ArmL"), ("ForeL", "ArmR"),
                ("ArmR", "Torso"), ("ArmL", "Torso"), ("Gift", "Torso"), ("Gift", "Head"), ("Gift", "ForeR"),
                ("Gift", "ArmL"), ("Gift", "ArmR")]
# the torso's two bulges as boxes riding on Torso (Roblox model space at rest): the belly and the chest beard
TORSO_EXTRA = {"Belly": ((-1.06, 3.15, -0.90), (1.06, 4.72, -0.55)), "Chest": ((-0.62, 4.40, -0.90), (0.62, 5.03, -0.58))}
EXTRA_PAIRS = [("ForeR", "Belly"), ("ForeL", "Belly"), ("ForeR", "Chest"), ("ForeL", "Chest"), ("ArmR", "Belly"),
               ("ArmL", "Belly"), ("Gift", "Belly"), ("Gift", "Chest"),
               ("Beard", "ForeR"), ("Beard", "ForeL"), ("Gift", "Beard"),
               ("Hat", "ArmR"), ("Hat", "ArmL"), ("Hat", "ForeR"), ("Hat", "ForeL")]
BEARD_KEY = "Beard-Torso"               # the jaw beard's VERTICES against the coat block and the chest beard (exact)
V.SELF_ALLOW = {("thanks", "ForeR-ForeL"): 0.25}
TOUCH = {"idle": [2.82, 3.1]}           # the pat's two touches (asserted: the mitten meets the gift)
V.SELF_GAP = {}
SELF_TOL, SHOULDER_TOL = V.SELF_TOL, V.SHOULDER_TOL


# ------------------------------------------------------------------ kit functions replaced for this set (see report)
_kit_check_holds = V.check_holds


def check_holds(cm, c, tol=0.015):
    """the kit's hold check, skipping data-only windows ("kind": "window": nothing is carried, fix round 1 S1)"""
    cm2 = dict(cm, clips={n: dict(cl, holds=[h for h in cl.get("holds", []) if h.get("kind") != "window"])
                          for n, cl in cm["clips"].items()})
    return _kit_check_holds(cm2, c, tol)


V.check_holds = check_holds


# fix round 1 (RC7 M2): same-facing faces of different colours that share a plane (closer than 0.02) and overlap
def coplanar_scan(mesh_dir=None, tol=0.02, min_area=1e-4):
    import struct
    mesh_dir = mesh_dir or V.RBX
    tris = []
    for p in V.ORDER[ID]:
        path = os.path.join(mesh_dir, V.oname(ID, p) + ".mesh")
        Pts, F = V.read_mesh_geo(path)
        uvs, _ = K.read_mesh_uvs(path)
        for f in F:
            a, b, c = (Pts[i] for i in f)
            n = V.vcross(vsub(b, a), vsub(c, a))
            ln = vlen(n)
            if ln < 1e-9:
                continue
            n = vmul(n, 1.0 / ln)
            col = int(uvs[f[0]][0] * K.COLS)
            tris.append((p, col, n, V.vdot(n, a), (a, b, c), ln / 2))
    out = []

    def basis(n):
        t = vnorm(V.vcross(n, [1, 0, 0] if abs(n[0]) < 0.9 else [0, 1, 0]))
        return t, V.vcross(n, t)

    def clip(poly, a, b):
        res = []
        for i in range(len(poly)):
            P, Q = poly[i], poly[(i + 1) % len(poly)]
            sp = (b[0] - a[0]) * (P[1] - a[1]) - (b[1] - a[1]) * (P[0] - a[0])
            sq = (b[0] - a[0]) * (Q[1] - a[1]) - (b[1] - a[1]) * (Q[0] - a[0])
            if sp >= 0:
                res.append(P)
            if (sp >= 0) != (sq >= 0):
                u = sp / (sp - sq)
                res.append((P[0] + (Q[0] - P[0]) * u, P[1] + (Q[1] - P[1]) * u))
        return res

    def area(poly):
        return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                         for i in range(len(poly))) if len(poly) > 2 else 0.0
    groups = {}
    for t in tris:
        groups.setdefault(tuple(round(x, 2) for x in t[2]), []).append(t)
    for key_, g in groups.items():
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                A, B = g[i], g[j]
                if A[1] == B[1] or V.vdot(A[2], B[2]) < 0.999 or abs(A[3] - B[3]) >= tol - 1e-4:
                    continue
                u, w = basis(A[2])
                pa = [(V.vdot(q, u), V.vdot(q, w)) for q in A[4]]
                pb = [(V.vdot(q, u), V.vdot(q, w)) for q in B[4]]
                if area(pa) < 0:
                    pa = pa[::-1]
                if area(pb) < 0:
                    pb = pb[::-1]
                poly = pa
                for k in range(3):
                    poly = clip(poly, pb[k], pb[(k + 1) % 3])
                    if not poly:
                        break
                ar = abs(area(poly)) if poly else 0.0
                if ar > min_area:
                    cx = sum(q[0] for q in poly) / len(poly)
                    cy = sum(q[1] for q in poly) / len(poly)
                    at = [round(A[3] * A[2][k] + cx * u[k] + cy * w[k], 2) for k in range(3)]
                    out.append((ar, A[0], K.PALETTE[A[1]][0], B[0], K.PALETTE[B[1]][0], [round(x, 2) for x in A[2]],
                                round(A[3], 3), round(abs(A[3] - B[3]), 4), at))
    agg = {}
    for ar, pa, ca, pb, cb, n, d, gap, at in out:
        k = (pa, ca, pb, cb, tuple(n), round(d, 2))
        agg[k] = (agg.get(k, (0.0, at))[0] + ar, at)
    return sorted(((v[0],) + k + (v[1],) for k, v in agg.items()), reverse=True)
def mod_index():
    return "VendorsV3MotionDataSanta"


V.mod_index = mod_index
V.LUAU_HEADER = [
    "--!strict",
    "-- GENERATED by art/blender/hac_vendors_v3_santa.py (on the kit art/blender/hac_vendors_v3.py) from",
    "-- art/export/vendors_v3_santa/vendors_v3_santa_motion.json (authored as Blender actions in",
    "-- art/blender/hac_vendors_v3_santa.blend). Do not edit by hand: change the generator and re-run.",
    "-- M15 Part B (VN4): the v3 Santa (Assets.CharactersV3.santa), { order, pieces, clips } as VendorsV3MotionData;",
    "-- clips idle (loop), greet, thanks (the gift), shrug, action (ho ho ho).",
    "-- Roblox axes, studs, model space of the character (origin = ground between the feet, front -Z).",
    "-- key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles about the pivot),",
    "--         scale (1 except the piece Gift: about its pivot, 0 = hidden), ease (of the segment from this key) }.",
    "-- Pose (each frame, `order` order): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz))",
    "--   * CFrame.new(-(scale * pivot)), SpecialMesh.Scale = scale; world[piece] = (world[parent] or modelCFrame) * local.",
    "-- Split: VendorsV3MotionDataSanta (index) requires VendorsV3MotionSanta, which requires",
    "-- VendorsV3MotionSanta<Clip> per clip; all SIBLINGS (beside the Standard set's modules, no name in common).",
]


def manifest_luau(man):
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    return ("-- GENERATED by art/blender/hac_vendors_v3_santa.py from art/export/vendors_v3_santa/manifest.json. Do not "
            "edit by hand.\n-- M15 Part B (VN4): the hac-characters/1 manifest of the v3 Santa (for "
            "studio/ImportCharacters.luau).\nreturn [==[" + compact + "]==]\n")


V.manifest_luau = manifest_luau


def patch_manifest(man):
    """the kit's converter writes emissive false for every piece: the lantern glass glows (as v1's LanternLit)"""
    for p in EMISSIVE_PIECES:
        man["characters"][ID]["pieces"][p]["emissive"] = True
    man["emissive_rule"] = "\"emissive\": true = the piece glows (Lamp: the lantern glass, as santa_v1's LanternLit)"
    man["motion"] = os.path.basename(V.MOTION_JSON)                     # fix round 1 (RC7): the kit wrote its own names
    man["scale_rule"] = "only Gift is scaled (scale keys in thanks, about its pivot; 0 = hidden); no other piece"
    V.write_text(V.MANIFEST, json.dumps(man, indent=1) + "\n")
    V.write_text(V.MANIFEST_LUAU, manifest_luau(man))
    return man


# ------------------------------------------------------------------ posing helpers (plain Python)
def geo_of(c, pieces=None, mesh_dir=None):
    mesh_dir = mesh_dir or V.RBX
    out = {}
    for p in pieces or V.ORDER[c]:
        Pts, F = V.read_mesh_geo(os.path.join(mesh_dir, V.oname(c, p) + ".mesh"))
        out[p] = (sorted({tuple(round(x, 5) for x in v) for v in Pts}), [tuple(Pts[i] for i in f) for f in F])
    return out


def pose_yaw(c, pieces, tracks, t, yaw=0.0):
    """the kit's pose with the game's head turn added on Head (in its parent's frame, as CharacterPose)"""
    W, vis = V.pose(c, pieces, tracks, t)
    if yaw:
        hp = pieces["Head"]
        pos, rot, _ = V.sample(tracks["Head"], t)
        Mh = V.mmul(V.mmul(V.mmul(W[hp["parent"]], V.mT(vadd(hp["pivot"], pos))), V.mmul(V.mR((0, yaw, 0)), V.mR(rot))),
                    V.mT(vmul(hp["pivot"], -1)))
        W = dict(W, Head=Mh)
        vis = dict(vis, Head=Mh)
    return W, vis


def scale_of(tracks, p, t):
    return V.sample(tracks[p], t)[2]


def visible(tracks, p, t):
    return min(abs(x) for x in scale_of(tracks, p, t)) > 0.02


def prop_boxes_santa(shrink=0.01):
    """what stands still beside him (figure frame, Roblox axes): the hands never enter these"""
    def bb(name, x0, x1, y0, y1, z0, z1):       # Blender design extents -> Roblox box
        return (name, (x0 + shrink, z0 + shrink, -y1 + shrink), (x1 - shrink, z1 - shrink, -y0 - shrink))
    sx, sy = SAN["sack"]
    gx, gy, gz = SAN["gift"]
    px, py = SAN["post"]
    return [bb("sack", sx - 0.68, sx + 0.68, sy - 0.66, sy + 0.66, 0.0, SAN["ruffle_top"]),
            bb("coat skirt", -1.15, 1.15, -0.70, 0.70, 1.92, 3.05),
            bb("lantern post", px - 0.5, px + 0.95, py - 0.5, py + 0.5, 0.0, SAN["post_h"] + 0.4)]


def gift_solids():
    """the gift as round solids in its rest frame (lead, after RC5: a VERTEX-level test for round props): the egg
    (an ellipsoid r 0.30, x1.3 tall) and the two bow lobes (spheres r 0.16)"""
    gx, gy, gz = SAN["gift"]
    r, sz = SAN["gift_r"], SAN["gift_sz"]
    top = gz + r * sz
    out = [(V.bl2rbx((gx, gy, gz)), (r + 0.012, (r + 0.012) * sz, r + 0.012))]      # the egg and its ribbon bands
    for sgn in (-1, 1):   # the bow lobes as built (ico r 0.13 scaled 1.25 / 0.55 / 0.85, tilted 25 deg: a little grown)
        out.append((V.bl2rbx((gx + sgn * 0.14, gy, top + 0.08)), (0.175, 0.125, 0.08)))
    out.append((V.bl2rbx((gx, gy, top + 0.06)), (0.075, 0.075, 0.075)))           # the gold knot
    return out


def gift_depth(points, Mg):
    """(deepest point inside the gift's solids, nearest gap of a point outside); points in world; Mg = the Gift's
    visual matrix (rigid x uniform scale)"""
    s_ = vlen([Mg[0][0], Mg[1][0], Mg[2][0]])
    if s_ < 0.02:
        return 0.0, 9.0
    R = [[Mg[i][j] / s_ for j in range(3)] for i in range(3)]
    t_ = [Mg[0][3], Mg[1][3], Mg[2][3]]
    deep, near = 0.0, 9.0
    for q in points:
        d = vsub(q, t_)
        loc = [sum(R[k][i] * d[k] for k in range(3)) / s_ for i in range(3)]     # back into the gift's rest frame
        for c_, rr in gift_solids():
            n = vlen([(loc[i] - c_[i]) / rr[i] for i in range(3)])
            gap = (n - 1.0) * min(rr) * s_
            if gap < 0:
                deep = max(deep, -gap)
            else:
                near = min(near, gap)
    return deep, near


def surface_points(tris, n=5):
    """points on every triangle (corners, edges, inside), so a flat mitten face meeting a round prop is seen"""
    out = []
    for a, b, c in tris:
        for i in range(n + 1):
            for j in range(n + 1 - i):
                k = n - i - j
                out.append([(a[m] * i + b[m] * j + c[m] * k) / n for m in range(3)])
    return out


def gift_at_rest(tracks, t):
    pos, rot, scl = V.sample(tracks["Gift"], t)
    return max(abs(x) for x in pos + rot) < 1e-6 and min(scl) > 0.99


# ------------------------------------------------------------------ the stand clearance (rules S1-S6)
def stand_clearance(c, cm, geo=None, every=1):
    st = V.STALLS[V.STALL_OF[c]]
    geo = geo or geo_of(c)
    pcs = cm["pieces"]
    boxes = list(st["boxes"].items())
    moving = [p for p in V.ORDER[c] if p not in STATIC]
    A = {s: V.arm_rbx(c, s) for s in (1, -1)}
    out = {}
    for name, clip in cm["clips"].items():
        tr = clip["tracks"]
        n = int(round(clip["duration"] * V.FPS))
        r = {"box": (0.0, ""), "arch": (0.0, ""), "ground": (0.0, ""), "tri": 0, "tri_where": "",
             "m_box": (9.0, ""), "m_arch": 9.0, "m_ground": 9.0, "prop_hits": 0, "prop_where": "",
             "turn": (0.0, ""), "turn_m_arch": 9.0, "gift_in": (0.0, ""), "gift_near": {}, "hat_top": 0.0,
             "touch": []}
        for f in range(0, n + 1, every):
            t = f / V.FPS
            for yaw in (0.0, -V.HEAD_TURN, V.HEAD_TURN):     # the hat rides on Head: the turn in EVERY clip
                W, vis = pose_yaw(c, pcs, tr, t, yaw)
                r["hat_top"] = max(r["hat_top"], max(V.mapply(vis["Head"], v)[1] for v in geo["Head"][0]))
                for p in (V.ORDER[c] if yaw == 0.0 else ["Head"]):
                    if p in pcs and not visible(tr, p, t):
                        continue
                    M = vis[p]
                    for v in geo[p][0]:
                        q = V.mapply(M, v)
                        for bn, (lo, hi) in boxes:
                            dp = V._depth_in(q, lo, hi)
                            key_ = "turn" if yaw else "box"
                            if dp > r[key_][0]:
                                r[key_] = (dp, "%s in %s %.2f s yaw %d" % (p, bn, t, yaw))
                            if not yaw and f % 5 == 0:
                                gap = max(lo[0] - q[0], q[0] - hi[0], lo[1] - q[1], q[1] - hi[1], lo[2] - q[2], q[2] - hi[2])
                                if gap < r["m_box"][0]:
                                    r["m_box"] = (gap, "%s / %s %.2f s" % (p, bn, t))
                        fwd = -q[2]
                        if yaw:
                            r["turn_m_arch"] = min(r["turn_m_arch"], st["arch_f"] - fwd)
                            continue
                        r["m_arch"] = min(r["m_arch"], st["arch_f"] - fwd)
                        if fwd - st["arch_f"] > r["arch"][0]:
                            r["arch"] = (fwd - st["arch_f"], "%s %.2f s" % (p, t))
                        if p in moving:
                            r["m_ground"] = min(r["m_ground"], q[1] - st["ground_y"])
                            if st["ground_y"] - q[1] > r["ground"][0]:
                                r["ground"] = (st["ground_y"] - q[1], "%s %.2f s" % (p, t))
            if visible(tr, "Gift", t):         # fix round 1: the round gift against the hands EVERY 0.01 s
                _, visg = pose_yaw(c, pcs, tr, t)
                gc = V.mapply(visg["Gift"], pcs["Gift"]["pivot"])
                for p in ("ForeR", "ForeL"):
                    if name == "thanks" and p == "ForeL" and 0.32 <= t <= 1.9:
                        continue                       # the hand that takes the gift
                    tris = [[V.mapply(visg[p], x) for x in tri] for tri in geo[p][1]]
                    if min(vlen(vsub(q, gc)) for tri in tris for q in tri) > 2.0:
                        continue
                    gdeep, gnear = gift_depth(surface_points(tris, 4), visg["Gift"])   # exact: the round gift
                    if gdeep > r["gift_in"][0]:
                        r["gift_in"] = (gdeep, "%s %.2f s" % (p, t))
                    r["gift_near"][p] = min(r["gift_near"].get(p, 9.0), gnear)
            if f % 5 == 0:     # exact triangles against every stand box, the hands against the props
                W, vis = pose_yaw(c, pcs, tr, t)
                for p in V.ORDER[c]:
                    if not visible(tr, p, t) or (p in STATIC and f > 0):
                        continue
                    tris = [[V.mapply(vis[p], x) for x in tri] for tri in geo[p][1]]
                    blo = [min(q[i] for tri in tris for q in tri) for i in range(3)]
                    bhi = [max(q[i] for tri in tris for q in tri) for i in range(3)]
                    for bn, (lo, hi) in boxes:
                        if any(blo[i] > hi[i] or bhi[i] < lo[i] for i in range(3)):
                            continue
                        if any(V._tri_box(a, b, cc, lo, hi) for a, b, cc in tris):
                            r["tri"] += 1
                            r["tri_where"] = "%s %s %.2f s" % (p, bn, t)
                    if p in ("ForeR", "ForeL"):
                        for bn, lo, hi in prop_boxes_santa():
                            if any(blo[i] > hi[i] or bhi[i] < lo[i] for i in range(3)):
                                continue
                            if any(V._tri_box(a, b, cc, lo, hi) for a, b, cc in tris):
                                r["prop_hits"] += 1
                                r["prop_where"] = "%s %s %.2f s" % (p, bn, t)
        for tp in TOUCH.get(name, []):                  # a hand that works on a prop touches it (lead, after RC5)
            _, vis = V.pose(c, pcs, tr, tp)
            hand = surface_points([[V.mapply(vis["ForeL"], x) for x in tri] for tri in geo["ForeL"][1]])
            r["touch"].append((tp,) + gift_depth(hand, vis["Gift"]))
        r["peaks"] = []
        for tp, pl, label in V.PEAKS[c].get(name, []):
            _, vis = V.pose(c, pcs, tr, tp)
            pts = [V.mapply(vis[p], v) for p in pl if visible(tr, p, tp) for v in geo[p][0]]
            ys = [q[1] for q in pts]
            hand_pts = [q for p in pl if p.startswith("Fore") for q in [V.mapply(vis[p], A[1 if p == "ForeR" else -1]["H0"])]]
            ef, plane = st["read_eye"][0], st["read_plane"]
            ax, ay = 0.0, -9.0                     # the gesture projected from the customer's eye onto the arch plane
            for ey in st["read_eye"][1]:
                for q in pts:
                    s_ = (ef - plane) / (ef - (-q[2]))
                    ax, ay = max(ax, abs(q[0] * s_)), max(ay, ey + (q[1] - ey) * s_)
            r["peaks"].append((label, tp, "+".join(pl), ax, min(ys), ay,
                               min(q[1] for q in hand_pts) if hand_pts else None))
        out[name] = r
    return out


def print_stand(c, res):
    st = V.STALLS[V.STALL_OF[c]]
    print("  %s against %s (figure frame; worst per clip, studs; 0.000 = never inside / never past):" % (c, st["label"]))
    print("    clip     S1 parts S2 arch S3 ground S5 turn | margins: parts  arch   ground turn-arch | tri-hits | prop-hits")
    for name, r in res.items():
        print("    %-7s  %6.3f   %6.3f  %6.3f   %6.3f |          %5.2f  %5.2f  %5.2f  %5.2f     | %4d     | %d%s" % (
            name, r["box"][0], r["arch"][0], r["ground"][0], r["turn"][0], r["m_box"][0], r["m_arch"], r["m_ground"],
            r["turn_m_arch"], r["tri"], r["prop_hits"], (" last: " + r["prop_where"]) if r["prop_hits"] else ""))
        if r["tri"]:
            print("             last triangle hit: %s" % r["tri_where"])
    print("    the round gift, exact (surface points of the hands in its egg / bow solids; the pat's touches: "
          "deepest inside / nearest gap); hat top with the +-30 deg head turn (every clip); stand boxes above his "
          "footprint: %s" % (", ".join(b for b, (lo, hi) in st["boxes"].items() if lo[0] < 2.2 and hi[0] > -2.2
                                         and lo[2] < 1.0 and hi[2] > -2.2 and lo[1] > 5.0) or "none"))
    for name, r in res.items():
        print("    %-7s gift: other hands inside %.3f %s, nearest %s | touches: %s | hat top %.3f" % (
            name, r["gift_in"][0], r["gift_in"][1], ", ".join("%s %.3f" % kv for kv in r["gift_near"].items()) or "-",
            ", ".join("%.2f s inside %.3f gap %.3f" % x for x in r["touch"]) or "-", r["hat_top"]))
    print("    nearest stand box per clip: " + "; ".join("%s %.2f (%s)" % (n, r["m_box"][0], r["m_box"][1]) for n, r in res.items()))
    print("    S4 readable (peaks seen from a customer 10 studs out, eye 5.6 / 3.6: at the arch plane |x| <= %.2f and "
          "y <= %.2f; hand centres and the shown gift >= %.2f):" % (st["read_x"], st["read_y"][1], st["read_y"][0]))
    for name, r in res.items():
        print("    %-7s  %s" % (name, ", ".join("%s %.2f s (%s): at the arch |x| %.2f, lowest %.2f, at the arch y %.2f, hand %s" % (
            a, b, cc, d, e, f, "-" if g is None else "%.2f" % g) for a, b, cc, d, e, f, g in r["peaks"])))


def assert_stand(c, res):
    st = V.STALLS[V.STALL_OF[c]]
    for name, r in res.items():
        for k in ("box", "arch", "ground", "turn"):
            assert r[k][0] == 0.0, (c, name, k, r[k])
        assert r["turn_m_arch"] >= 0.0, (c, name, "turned head past the arch line")
        assert r["tri"] == 0, (c, name, "a triangle crosses a stand box", r["tri_where"])
        assert r["prop_hits"] == 0, (c, name, "a hand enters a prop", r["prop_where"])
        assert r["peaks"], (c, name, "no peak listed")
        assert r["gift_in"][0] <= 0.02, (c, name, "a hand inside the round gift", r["gift_in"])   # 0.02: a touch
        for tp, deep, near in r["touch"]:
            assert deep <= 0.02 and (deep > 0 or near <= 0.03), (c, name, "the pat does not touch the gift", tp, deep, near)
        for label, tp, pl, ax, ylo, yhi, hy in r["peaks"]:
            assert ax <= st["read_x"] and yhi <= st["read_y"][1], (c, name, "S4: outside the arch opening", label, ax, yhi)
            assert hy is None or hy >= st["read_y"][0], (c, name, "S4: the gesture is too low", label, hy)
            assert "Gift" not in pl or ylo >= st["read_y"][0], (c, name, "S4: the shown gift is too low", label, ylo)


# ------------------------------------------------------------------ the stand boxes against the real corner meshes
def corner_objects():
    import struct  # noqa: F401
    man = json.load(open(os.path.join(CORNER, "manifest.json"), encoding="utf-8"))
    out = {}
    for inst in man["layout"]["instances"]:
        if inst["name"] not in BOX_OF:
            continue
        a = math.radians(inst["yawDeg"])
        ca, sa = math.cos(a), math.sin(a)
        b = man["buildings"][inst["object"]]
        tris, comps = [], []
        for on, o in b["objects"].items():
            Pts, F = V.read_mesh_geo(os.path.join(CORNER, "rbxmesh", o["mesh"]))
            Wp = [((x * ca + z * sa + inst["pos"][0]) * 1.2, (y + inst["pos"][1]) * 1.2, (-x * sa + z * ca + inst["pos"][2]) * 1.2)
                  for x, y, z in Pts]
            tris += [tuple(Wp[i] for i in f) for f in F]
            groups, parent = {}, {}

            def find(k):
                while parent.setdefault(k, k) != k:
                    parent[k] = parent[parent[k]]
                    k = parent[k]
                return k
            kk = [tuple(round(x, 4) for x in p) for p in Pts]
            for f in F:
                r0 = find(kk[f[0]])
                for i in f[1:]:
                    parent[find(kk[i])] = r0
            for f in F:
                groups.setdefault(find(kk[f[0]]), []).append(f)
            for g in groups.values():
                pts = [Wp[i] for f in g for i in f]
                comps.append(([min(q[k] for q in pts) for k in range(3)], [max(q[k] for q in pts) for k in range(3)]))
        out[inst["name"]] = {"tris": tris, "comps": comps}
    return out


def check_boxes_vs_meshes(objs):
    worst = 0.0
    for name, o in objs.items():
        for lo, hi in o["comps"]:
            best = min(max(max(STAND_BOXES[b][0][i] - lo[i], hi[i] - STAND_BOXES[b][1][i]) for i in range(3))
                       for b in BOX_OF[name])
            worst = max(worst, best)
            assert best <= 0.011, (name, "a corner part is outside its stand boxes", lo, hi, best)
    return worst


def exact_corner(c, cm, objs, geo, step=10):
    """every `step` frames: figure vertices inside any corner part (its component box), and the nearest distance from
    a figure vertex to a corner triangle"""
    pcs = cm["pieces"]
    R = 1.5                                   # the nearest distance is searched within 1.5 studs
    flat = []
    for name, o in objs.items():
        for tri in o["tris"]:
            flat.append((name, tri, [min(q[i] for q in tri) for i in range(3)], [max(q[i] for q in tri) for i in range(3)]))
    comps = [(name, lo, hi) for name, o in objs.items() for lo, hi in o["comps"]]
    res = {}
    for clip_name, clip in cm["clips"].items():
        tr = clip["tracks"]
        inside, gap = (0.0, ""), (9e9, "")
        n = int(round(clip["duration"] * V.FPS))
        for f in range(0, n + 1, step):
            t = f / V.FPS
            _, vis = V.pose(c, pcs, tr, t)
            for p in V.ORDER[c]:
                if not visible(tr, p, t) or (p in STATIC and f > 0):
                    continue
                pts = [V.mapply(vis[p], v) for v in geo[p][0]]
                plo = [min(q[i] for q in pts) - R for i in range(3)]
                phi = [max(q[i] for q in pts) + R for i in range(3)]
                cc = [(nm, lo, hi) for nm, lo, hi in comps if all(lo[i] < phi[i] - R and hi[i] > plo[i] + R for i in range(3))]
                ft = [(nm, tri) for nm, tri, lo, hi in flat if all(lo[i] < phi[i] and hi[i] > plo[i] for i in range(3))]
                for q in pts:
                    for name, lo, hi in cc:
                        dp = V._depth_in(q, lo, hi)
                        if dp > inside[0]:
                            inside = (dp, "%s in %s %.2f s" % (p, name, t))
                    for name, tri in ft:
                        a = tri[0]
                        if abs(a[0] - q[0]) > R + 1.0 or abs(a[2] - q[2]) > R + 1.0 or abs(a[1] - q[1]) > R + 1.0:
                            continue
                        dd = point_tri(q, *tri)
                        if dd < gap[0]:
                            gap = (dd, "%s - %s %.2f s" % (p, name, t))
        res[clip_name] = {"inside": inside, "gap": gap}
    return res


def point_tri(p, a, b, c):
    ab, ac, ap = vsub(b, a), vsub(c, a), vsub(p, a)
    d1, d2 = V.vdot(ab, ap), V.vdot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return vlen(ap)
    bp = vsub(p, b)
    d3, d4 = V.vdot(ab, bp), V.vdot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return vlen(bp)
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        return vlen(vsub(p, vadd(a, vmul(ab, d1 / (d1 - d3)))))
    cp = vsub(p, c)
    d5, d6 = V.vdot(ab, cp), V.vdot(ac, cp)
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


# ------------------------------------------------------------------ the figure against itself (kit boxes + beard, hat)
def self_obbs_santa(c):
    obbs = V.self_obbs(c)
    Pts, _ = V.read_mesh_geo(os.path.join(V.RBX, V.oname(c, "Head") + ".mesh"))
    beard = [q for q in Pts if 5.17 < q[1] < 5.62 and q[2] < -0.59]   # jaw beard + moustache (not the head block's neck ring)
    hat = [q for q in Pts if q[1] > HEAD_TOP + 0.15 and q[0] > 0.45]  # the hat's floppy tip and its bobble
    for name, pts in (("Beard", beard), ("Hat", hat)):
        lo = [min(q[i] for q in pts) for i in range(3)]
        hi = [max(q[i] for q in pts) for i in range(3)]
        obbs[name] = (V.mid(), lo, hi)
    for name, (lo, hi) in TORSO_EXTRA.items():
        obbs[name] = (V.mid(), list(lo), list(hi))
    obbs["_beard_pts"] = sorted({tuple(round(x, 5) for x in q) for q in beard})
    for p in ("ForeR", "ForeL", "ArmR", "ArmL", "Gift"):     # exact vertices against the belly and the chest beard
        P_, _ = V.read_mesh_geo(os.path.join(V.RBX, V.oname(c, p) + ".mesh"))
        obbs["_pts_" + p] = sorted({tuple(round(x, 5) for x in q) for q in P_})
    return obbs


def seps(obbs, vis, pairs, beard=True):
    vis = dict(vis, Beard=vis["Head"], Hat=vis["Head"], Belly=vis["Torso"], Chest=vis["Torso"])
    box_pairs = [pr for pr in pairs if pr[1] not in TORSO_EXTRA]
    Wb = {p: V._obb_world(obbs[p], vis[p]) for p in {x for pr in box_pairs for x in pr}}
    out = {"%s-%s" % pr: V.obb_sep(Wb[pr[0]], Wb[pr[1]]) for pr in box_pairs}
    inv = V.minv(vis["Torso"])
    for a, b in pairs:     # the belly and the chest beard: how deep a VERTEX of the other piece lies inside (exact)
        if b in TORSO_EXTRA:
            lo, hi = TORSO_EXTRA[b]
            M = V.mmul(inv, vis[a])
            out["%s-%s" % (a, b)] = -max([0.0] + [V._depth_in(V.mapply(M, v), lo, hi) for v in obbs["_pts_" + a]])
    if beard:          # how deep a beard vertex lies inside the coat block or the chest beard (negative = inside)
        boxes = [V.SELF_CORE["Torso"], TORSO_EXTRA["Chest"]]
        deep = 0.0
        for v in obbs["_beard_pts"]:
            q = V.mapply(inv, V.mapply(vis["Head"], v))
            for lo, hi in boxes:
                deep = max(deep, V._depth_in(q, lo, hi))
        out[BEARD_KEY] = -deep
    return out


ALL_PAIRS = V.SELF_PAIRS + EXTRA_PAIRS


def pair_ok(tr, t, pair):
    return "Gift" not in pair or visible(tr, "Gift", t)


def self_check_santa(c, cm, obbs):
    pcs = cm["pieces"]
    _, vis0 = V.pose(c, pcs, {p: [key(0)] for p in V.ORDER[c]}, 0.0)
    base = {k: max(0.0, -v) for k, v in seps(obbs, vis0, ALL_PAIRS).items()}
    out = {}
    for name, clip in cm["clips"].items():
        tr = clip["tracks"]
        worst = {}
        n = int(round(clip["duration"] * V.FPS))
        for f in range(0, n + 1, 5):
            t = f / V.FPS
            for yaw in ((0.0, -V.HEAD_TURN, V.HEAD_TURN) if name == "idle" else (0.0,)):
                _, vis = pose_yaw(c, pcs, tr, t, yaw)
                pairs = [pr for pr in ALL_PAIRS if pair_ok(tr, t, pr) and (not yaw or "Head" in pr or "Beard" in pr or "Hat" in pr)]
                for k, sep in seps(obbs, vis, pairs).items():
                    ex = max(0.0, -sep) - base[k]
                    if ex > worst.get(k, (0.0, 0, 0))[0]:
                        worst[k] = (ex, t, yaw)
        out[name] = worst
    return out, base


def limit_of(name, k):
    return V.SELF_ALLOW.get((name, k), SHOULDER_TOL if k in ("ArmR-Torso", "ArmL-Torso") else SELF_TOL)


def print_self_santa(c, res, base):
    print("  %s against himself (oriented boxes per part as the kit + the jaw beard and the hat's tip / bobble, every "
          "0.05 s, idle also with the +-30 deg head turn; overlap beyond rest, studs; limit %.2f, upper arm-coat %.2f, "
          "named: %s):" % (c, SELF_TOL, SHOULDER_TOL, ", ".join("%s %s %.2f" % (k[0], k[1], v) for k, v in V.SELF_ALLOW.items())))
    print("    at rest (subtracted): " + (", ".join("%s %.3f" % kv for kv in base.items() if kv[1] > 0) or "none"))
    for name, w in res.items():
        top = sorted(w.items(), key=lambda kv: -kv[1][0])
        print("    %-7s worst %.3f | %s" % (name, top[0][1][0] if top else 0.0, ", ".join(
            "%s %.3f (%.2f s%s)" % (k, v[0], v[1], (" yaw %d" % v[2]) if v[2] else "") for k, v in top[:5] if v[0] > 0.0005) or "none"))


def assert_self_santa(c, res):
    for name, w in res.items():
        for k, (ex, t, yaw) in w.items():
            assert ex <= limit_of(name, k), (c, name, k, "the figure goes through itself", round(ex, 3), t, yaw)


# ------------------------------------------------------------------ the game's 0.15 s blends (kit method, generalised)
def vals9(c, tracks, t):
    out = {}
    for p in V.ORDER[c]:
        pos, rot, scl = V.sample(tracks[p], t)
        out[p] = list(pos) + list(rot) + list(scl)
    return out


def pose9(c, pieces, vals):
    world, vis = {}, {}
    for p in V.ORDER[c]:
        v = vals[p]
        piv, par = pieces[p]["pivot"], pieces[p]["parent"]
        base = world[par] if par else V.mid()
        world[p] = V.mmul(base, V.local_of(piv, v[:3], v[3:6]))
        vis[p] = V.mmul(base, V.local_of(piv, v[:3], v[3:6], v[6:9]))
    return world, vis


WAIT = True                            # False: blend as if the game did not wait (to reproduce RC7's S1 numbers)
SOURCES = {"idle": ("greet", "thanks", "shrug", "action"), "action": ("greet", "thanks", "shrug"),
           "greet": ("thanks", "shrug")}      # Plan.PRIORITY: thanks = shrug (4) are never cut; greet (3) is


def blend_check_santa(c, cm, obbs, geo=None):
    st = V.STALLS[V.STALL_OF[c]]
    geo = geo or geo_of(c)
    pcs = cm["pieces"]
    _, vis0 = V.pose(c, pcs, {p: [key(0)] for p in V.ORDER[c]}, 0.0)
    base = {k: max(0.0, -v) for k, v in seps(obbs, vis0, ALL_PAIRS).items()}
    moving = [p for p in V.ORDER[c] if p not in STATIC]
    rest = {p: [0.0] * 6 + [1.0] * 3 for p in V.ORDER[c]}
    cases = []
    for src, dsts in SOURCES.items():
        clip = cm["clips"][src]
        wins = V.carry_windows(c, src)
        step = V.ACTION_SRC_STEP if src == "action" else 0.05
        for i in range(int(round(clip["duration"] / step)) + 1):
            ts = round(i * step, 4)
            for dst in dsts:
                w = [w_ for w_ in wins if w_["t0"] <= ts <= w_["t1"]]
                if w and WAIT and w[0]["by"] in ("ForeL", "ForeR"):     # CharacterPlan's carry gate: wait to the end
                    cases.append((src, w[0]["t1"], dst, 0.0))
                else:
                    cases.append((src, ts, dst, -1.0 if w else 0.0))
    skip = V.carry_windows(c, "idle") + V.BUSY.get(c, {}).get("idle", [])
    skipped = 0
    for i in range(int(round(cm["clips"]["idle"]["duration"] / 0.05))):
        t0 = round(i * 0.05, 4)
        if V.in_windows(t0, skip):
            skipped += 1
            continue
        cases.append((None, 0.0, "idle", t0))
    res = {"cases": len(cases), "skipped": skipped, "stall": {k: (0.0, "") for k in ("parts", "arch", "ground")},
           "self": {}, "gift": (0.0, "")}
    hand_pts = {p: [vmul(vadd(vadd(a_, b_), c_), 1.0 / 3.0) for a_, b_, c_ in geo[p][1]] + list(geo[p][0])
                for p in ("ForeL", "ForeR")}
    boxes = list(st["boxes"].items())
    for src, ts, dst, t0 in cases:
        snap = t0 < 0
        t0 = max(t0, 0.0)
        frm = vals9(c, cm["clips"][src]["tracks"], ts) if src else {p: list(v) for p, v in rest.items()}
        if snap:
            for w in V.carry_windows(c, src):
                frm[w["piece"]] = [0.0] * 6 + [1.0] * 3
        for j in range(int(round(V.BLEND_TIME * 100)) + 1):
            s = j / 100.0
            u = min(1.0, s / V.BLEND_TIME)
            u = u * u * (3 - 2 * u)
            to = vals9(c, cm["clips"][dst]["tracks"], t0 + s)
            vals = {p: [frm[p][k] + (to[p][k] - frm[p][k]) * u for k in range(9)] for p in V.ORDER[c]}
            W, vis = pose9(c, pcs, vals)
            tag = "%s %.2f -> %s%s s %.2f" % (src or "rest", ts, dst, (" %.2f" % t0) if not src else "", s)
            for p in moving:
                if min(abs(x) for x in vals[p][6:9]) < 0.02:
                    continue
                for v in geo[p][0]:
                    q = V.mapply(vis[p], v)
                    for bn, (lo, hi) in boxes:
                        dp = V._depth_in(q, lo, hi)
                        if dp > res["stall"]["parts"][0]:
                            res["stall"]["parts"] = (dp, tag + " " + p + " " + bn)
                    if -q[2] - st["arch_f"] > res["stall"]["arch"][0]:
                        res["stall"]["arch"] = (-q[2] - st["arch_f"], tag + " " + p)
                    if st["ground_y"] - q[1] > res["stall"]["ground"][0]:
                        res["stall"]["ground"] = (st["ground_y"] - q[1], tag + " " + p)
            pairs = [pr for pr in ALL_PAIRS if "Gift" not in pr or min(abs(x) for x in vals["Gift"][6:9]) > 0.02]
            for k, sep in seps(obbs, vis, pairs).items():
                ex = max(0.0, -sep) - base[k]
                if ex > res["self"].get(k, (0.0, ""))[0]:
                    res["self"][k] = (ex, tag + (" (gift snapped)" if snap else ""))
            if min(abs(x) for x in vals["Gift"][6:9]) > 0.02 and not (dst == "thanks" and src is None):
                gc = V.mapply(vis["Gift"], pcs["Gift"]["pivot"])
                for hp in ("ForeL", "ForeR"):           # the round gift against the hands' vertices + face centres
                    if dst == "thanks" and hp == "ForeL" and t0 + s >= 0.32:
                        continue                         # the hand that takes the gift
                    if vlen(vsub(V.mapply(vis[hp], hand_pts[hp][0]), gc)) > 3.0:
                        continue
                    deep, _ = gift_depth([V.mapply(vis[hp], v) for v in hand_pts[hp]], vis["Gift"])
                    if deep > res["gift"][0]:
                        res["gift"] = (deep, tag + " " + hp)
    return res


def print_blends_santa(c, res):
    print("  %s, the game's 0.15 s blends (%d cases, each every 0.01 s: idle every 0.05 s into greet / thanks / shrug / "
          "action, action every 0.02 s and greet every 0.05 s into the clips that may cut them; rest into idle every "
          "0.05 s except %d times inside the busy window, where the game holds rest):" % (c, res["cases"], res["skipped"]))
    print("    stand worst: " + ", ".join("%s %.3f%s" % (k, v[0], (" (%s)" % v[1]) if v[0] > 0 else "") for k, v in res["stall"].items()))
    print("    the round gift against the hands in every blend (vertices + face centres): %.3f%s" % (
        res["gift"][0], (" (%s)" % res["gift"][1]) if res["gift"][0] > 0 else ""))
    w = sorted(res["self"].items(), key=lambda kv: -kv[1][0])
    print("    against himself, worst beyond rest: " +
          (", ".join("%s %.3f (%s)" % (k, v[0], v[1]) for k, v in w[:5] if v[0] > 0.0005) or "none"))


def assert_blends_santa(c, res):
    assert res["gift"][0] <= 0.02, (c, "blend: a hand passes through the gift", res["gift"])
    for k, v in res["stall"].items():
        assert v[0] == 0.0, (c, "blend", k, v)
    for k, v in res["self"].items():
        lim = SHOULDER_TOL if k in ("ArmR-Torso", "ArmL-Torso") else SELF_TOL
        assert v[0] <= lim, (c, "blend: the figure goes through itself", k, v)


# ------------------------------------------------------------------ --check
def check():
    hold = V.STALL_OF[ID]
    V.STALL_OF[ID] = None              # the kit's Egg Shop clearance is not Santa's; everything else of its check runs
    try:
        V.check()
    finally:
        V.STALL_OF[ID] = hold
    man = json.load(open(V.MANIFEST, encoding="utf-8"))
    m = json.load(open(V.MOTION_JSON, encoding="utf-8"))
    cm = m["characters"][ID]
    print("[vendors_v3_santa] Santa's own checks")
    for p in EMISSIVE_PIECES:
        assert man["characters"][ID]["pieces"][p]["emissive"] is True, p
    assert man["motion"] == os.path.basename(V.MOTION_JSON) and man["scale_rule"].startswith("only Gift"), "manifest strings"
    cop = coplanar_scan()
    print("  coplanar scan (fix round 1, RC7 M2): same-facing faces of different colours closer than 0.02 that overlap, "
          "all 9 pieces together at rest: %d pairs%s" % (len(cop), "".join(
              "\n    %.4f sq studs: %s %s / %s %s, normal %s, plane %.3f, near %s" % (a_, pa, ca, pb, cb, n, d, at)
              for a_, pa, ca, pb, cb, n, d, at in cop)))
    assert not cop, "coplanar faces of different colours (z-fight)"
    for name, clip in cm["clips"].items():       # Body and the lantern glass never move; only Gift is scaled
        for p in STATIC:
            assert all(k["pos"] == [0, 0, 0] and k["rotDeg"] == [0, 0, 0] and k["scale"] == [1, 1, 1]
                       for k in clip["tracks"][p]), (name, p, "a static piece moves")
        if name != "thanks":
            assert all(k == clip["tracks"]["Gift"][0] or (k["pos"] == [0, 0, 0] and k["rotDeg"] == [0, 0, 0]
                                                             and k["scale"] == [1, 1, 1]) for k in clip["tracks"]["Gift"]), name
    geo = geo_of(ID)
    objs = corner_objects()
    wb = check_boxes_vs_meshes(objs)
    print("  stand boxes hold every part of their %d corner objects (santa_corner_v1 meshes x1.2 in the figure frame; "
          "worst overhang %.3f, tolerance 0.011)" % (len(objs), wb))
    # self-test of the measure: a point 0.30 inside the left arch post's customer-side face measures 0.30
    lo, hi = STAND_BOXES["arch_post_l"]
    probe = [(lo[0] + hi[0]) / 2, 3.0, hi[2] - 0.30]
    assert abs(V._depth_in(probe, lo, hi) - 0.30) < 1e-9
    res = stand_clearance(ID, cm, geo)
    print_stand(ID, res)
    assert_stand(ID, res)
    ex = exact_corner(ID, cm, objs, geo)
    print("  against the REAL corner meshes (every 0.1 s, vertices in any corner part's box / nearest triangle):")
    for n, r in ex.items():
        print("    %-7s inside %.3f %s | nearest %.2f (%s)" % (n, r["inside"][0], r["inside"][1], r["gap"][0], r["gap"][1]))
        assert r["inside"][0] == 0.0 and r["gap"][0] > 0.05, (n, r)
    obbs = self_obbs_santa(ID)
    sres, base = self_check_santa(ID, cm, obbs)
    print_self_santa(ID, sres, base)
    assert_self_santa(ID, sres)
    bres = blend_check_santa(ID, cm, obbs, geo)
    print_blends_santa(ID, bres)
    assert_blends_santa(ID, bres)
    for n in V.CLIP_NAMES:
        cw = man["characters"][ID]["clips"][n]["carry"]
        assert cw == V.carry_windows(ID, n), (n, "manifest carry windows")
        assert all(w["t1"] - w["t0"] <= WINDOW_MAX + 1e-9 for w in cw), (n, "a carry window is longer than 1.18 s")
        bw = man["characters"][ID]["clips"][n]["busy"]
        assert all(w["t1"] - w["t0"] <= WINDOW_MAX + 1e-9 for w in bw), (n, "a busy window is longer than 1.18 s")
    print("  carry windows (manifest `clips.<clip>.carry`, also `carry` in each clip module; every one <= %.2f s): %s" % (
        WINDOW_MAX, "; ".join("%s %s" % (n, ", ".join("%s by %s %.2f-%.2f" % (w["piece"], w["by"], w["t0"], w["t1"])
                                                         for w in man["characters"][ID]["clips"][n]["carry"]) or "-")
                               for n in V.CLIP_NAMES)))
    print("  busy windows: idle %s" % man["characters"][ID]["clips"]["idle"]["busy"])
    print("[vendors_v3_santa] check OK: santa %d / %d tris (%d pieces), top %.3f" % (
        man["characters"][ID]["tris"], V.CAPS[ID], len(V.ORDER[ID]), man["characters"][ID]["top"]))


try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz = K.rot_xyz
    V.TMP = os.path.join(V.SCRATCH, "tiles")
    L1, ARM_W, ARM_TOP, FORE_W, FORE_LEN = V.L1, V.ARM_W, V.ARM_TOP, V.FORE_W, V.FORE_LEN

    # -------------------------------------------------------------- Santa's pieces
    def s_body(b):
        # fix round 1: his own legs (the kit's pelvis 1.15 and legs 1.13 shared planes with the skirt, hem and boots)
        for s_ in (-1, 1):
            b.bounds(min(s_ * 0.05, s_ * 1.08), max(s_ * 0.05, s_ * 1.08), -0.52, 0.52, 0.30, 2.60, "santa_red")
            b.bounds(min(s_ * 0.02, s_ * 1.115), max(s_ * 0.02, s_ * 1.115), -0.58, 0.70, 0.0, 0.34, "boot")
        b.bounds(-1.08, 1.08, -0.56, 0.56, 2.45, 3.05, "santa_red")             # pelvis (inside the skirt)
        for s in (-1, 1):                                                     # boots and their fur tops
            x0, x1 = min(s * 0.03, s * 1.13), max(s * 0.03, s * 1.13)
            b.bounds(x0 - 0.04, x1 + 0.04, -0.60, 0.62, 0.28, 0.95, "boot")
            b.bounds(x0 - 0.07, x1 + 0.07, -0.63, 0.65, 0.93, 1.13, "fur")
        b.bounds(-1.12, 1.12, -0.66, 0.66, 2.12, 3.05, "santa_red")             # coat skirt
        b.bounds(-1.15, 1.15, -0.69, 0.69, 1.94, 2.15, "fur")                   # hem fur
        b.bounds(-0.14, 0.14, 0.64, 0.71, 2.15, 3.03, "fur")                    # front fur strip
        # the sack (today's look: kraft, red tie, a gift peeking out), standing ON the ground
        sx, sy = SAN["sack"]
        V.loft(b, [(0.0, 0.96, 0.92, 0.28, sx, sy), (0.22, 1.30, 1.26, 0.38, sx, sy), (0.80, 1.36, 1.32, 0.40, sx, sy),
                   (1.35, 1.22, 1.18, 0.36, sx, sy), (SAN["sack_neck"], 0.66, 0.64, 0.20, sx, sy)], "kraft",
               side_mats=["kraft_dark", "kraft", "kraft", "kraft"])
        b.cyl((sx, sy, 1.78), 0.37, 0.16, "santa_red_dark", sides=8)            # the tie
        b.cyl((sx, sy, 1.94), 0.32, SAN["ruffle_top"] - 1.94, "kraft", sides=8, r2=0.48, top="kraft_dark")   # ruffle
        b.box((sx + 0.44, sy + 0.42, 1.0), (0.34, 0.06, 0.30), "mitten", rot_xyz(z=-40))   # a green patch
        # the candy-cane lantern post (v1's, at its spot, x1.2)
        px, py = SAN["post"]
        h, r = SAN["post_h"], 0.13
        for i in range(5):
            b.cyl((px, py, i * h / 5), r, h / 5, "santa_red" if i % 2 == 0 else "fur", sides=4, rot=45)
        cc = Vector((px + 0.31, py, h))
        pts = [cc + Vector((0.31 * math.cos(math.radians(a)), 0, 0.31 * math.sin(math.radians(a)))) for a in (180, 90, 0)]
        pts[0] = Vector((px, py, h - 0.02))
        pts.append(pts[-1] + Vector((0, 0, -0.24)))
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            d = (q - p).normalized()
            V.seg(b, p - d * 0.05, q + d * 0.05, r, "fur" if i % 2 == 0 else "santa_red", sides=4)
        b.ico((px, py, 0.19), 0.50, "fur", sub=1, scale_=(1.0, 1.0, 0.4))     # snow at its foot
        hx, _, lz = SAN["lamp"]
        V.seg(b, (hx, py, h - 0.22), (hx, py, lz + 0.58), 0.04, "metal", sides=4)
        b.cone((hx, py, lz + 0.30), 0.40, 0.36, "metal", sides=4, rot=45)
        b.cone((hx, py, lz + 0.48), 0.24, 0.22, "fur", sides=4, rot=45)
        b.box((hx, py, lz + 0.29), (0.55, 0.55, 0.07), "metal")
        b.box((hx, py, lz - 0.29), (0.55, 0.55, 0.10), "metal")
        for ox in (-0.24, 0.24):
            for oy in (-0.24, 0.24):
                b.box((hx + ox, py + oy, lz), (0.07, 0.07, 0.55), "metal")
        b.cone((hx, py, lz - 0.34), 0.12, 0.17, "metal", sides=4, R=rot_xyz(x=180), rot=45)

    def s_lamp(b):
        hx, py, lz = SAN["lamp"][0], SAN["post"][1], SAN["lamp"][2]
        b.box((hx, py, lz), (0.40, 0.40, 0.54), "lit_warm")

    def s_torso(b):
        yF = V.TORSO_D / 2
        b.bounds(-V.TORSO_W / 2, V.TORSO_W / 2, -yF, yF, WAIST + 0.05, NECK - 0.03, "santa_red")          # coat (fix round 1,
        #                                                RC7 M2: its top 0.02 under the collar's top, no shared plane)
        b.prism_x([(0.50, 3.15), (0.80, 3.35), (0.90, 3.75), (0.88, 4.15), (0.75, 4.50), (0.50, 4.72)], -1.06, 1.06,
                  "santa_red")                                                                      # the belly
        b.bounds(-1.18, 1.18, -yF - 0.035, yF + 0.035, WAIST, WAIST + 0.28, "boot")                   # belt
        b.prism_x([(0.57, WAIST), (0.83, WAIST), (0.86, WAIST + 0.28), (0.57, WAIST + 0.28)], -1.08, 1.08, "boot")
        b.box((0, 0.90, WAIST + 0.14), (0.52, 0.06, 0.36), "gold")                                 # buckle
        b.box((0, 0.945, WAIST + 0.14), (0.26, 0.04, 0.16), "boot")
        for s in (-1, 1):                                                                           # jingle bells
            b.ico((s * 0.72, 0.86, WAIST + 0.07), 0.09, "gold", sub=1)
        prof = [(0.86, 3.33), (0.935, 3.75), (0.915, 4.15), (0.79, 4.50), (0.66, 4.72), (0.66, NECK),
                (0.60, NECK), (0.60, 4.70), (0.73, 4.48), (0.855, 4.15), (0.875, 3.75), (0.80, 3.33)]
        b.prism_x(prof, -0.14, 0.14, "fur")                                                         # front fur strip
        b.bounds(-1.185, 1.185, -yF - 0.04, yF + 0.04, NECK - 0.14, NECK, "fur")                      # collar fur
        b.prism_y([(-0.62, 5.03), (0.62, 5.03), (0.56, 4.74), (0.32, 4.50), (0.0, 4.40), (-0.32, 4.50),
                   (-0.56, 4.74)], 0.57, 0.90, "beard")       # the chest beard (its top under the jaw beard, on the fur)
        b.bounds(-0.30, 0.30, -yF - 0.03, -yF, WAIST + 0.3, NECK - 0.2, "santa_red_dark")           # back seam

    def s_head(b):
        # fix round 1 (RC7 M1): the kit's head block with its lower part (below y 5.60) and its bottom face in beard
        # white, so no skin shows between the jaw beard and the collar from a child's eye or when the head goes back
        V.loft(b, [(NECK, 1.40, 1.26, 0.30, 0, 0), (NECK + 0.10, 1.50, 1.36, 0.32, 0, 0), (BEARD_LINE, 1.50, 1.36, 0.32, 0, 0),
                   (HEAD_TOP - 0.18, 1.50, 1.36, 0.32, 0, 0), (HEAD_TOP - 0.08, 1.34, 1.20, 0.30, 0, 0)], "beard",
               side_mats=["beard", "beard", "skin", "skin"])
        H = HEAD_TOP
        yf = 0.68
        for s in (-1, 1):                                                       # eyes (the kit's style), brows, cheeks
            b.box((s * 0.25, yf + 0.02, 5.89), (0.15, 0.06, 0.25), "eye")
            b.box((s * 0.25 - 0.03, yf + 0.065, 5.95), (0.055, 0.02, 0.07), "white")
            b.box((s * 0.27, yf + 0.03, 6.13), (0.30, 0.06, 0.08), "beard", rot_xyz(y=s * 10))
            b.box((s * 0.47, yf + 0.015, 5.68), (0.18, 0.04, 0.11), "nose")
        b.ico((0, 0.78, 5.66), 0.12, "nose", sub=1, scale_=(1.1, 0.9, 0.9))   # nose
        # the jaw beard: the lower face of the block, white, bulging forward; it ends at the neck (never in the coat)
        # front view: a rounded "U" whose lowest point (5.17) is in the middle, so a rolled or turned head lifts its
        # corners away from the coat; side view: thick (0.40 in front of the face), its front edge chamfered
        jaw = [(-0.80, 5.58), (0.80, 5.58), (0.80, 5.45), (0.62, 5.34), (0.34, 5.26), (0.0, 5.22), (-0.34, 5.26),
               (-0.62, 5.34), (-0.80, 5.45)]
        b.prism_y(jaw, 0.60, 0.96, "beard", edge_mats=["beard", "beard", "beard_shade", "beard_shade", "beard_shade",
                                                        "beard_shade", "beard_shade", "beard_shade", "beard"])
        b.prism_y([(x * 0.9, z + 0.03) for x, z in jaw], 0.96, 1.04, "beard")
        for s in (-1, 1):                                                       # sideburns up to the hat band
            b.bounds(min(s * 0.73, s * 0.80), max(s * 0.73, s * 0.80), -0.30, 0.62, 5.15, H - 0.30, "beard")
        b.bounds(-0.785, 0.785, -0.73, -0.25, 5.25, H - 0.30, "beard")           # white hair at the back
        for s in (-1, 1):                                                       # the moustache
            b.box((s * 0.21, 1.04, 5.53), (0.42, 0.13, 0.17), "beard", rot_xyz(y=-s * 14))
        prof = []                                                               # a small smile on the beard
        for k in range(7):
            a = math.radians(-60 + 120 * k / 6)
            prof.append((0.17 * math.sin(a), 5.31 - 0.09 * math.cos(a) + 0.09))
        for k in range(7):
            a = math.radians(60 - 120 * k / 6)
            prof.append((0.14 * math.sin(a), 5.335 - 0.055 * math.cos(a) + 0.055))
        b.prism_y(prof, 1.025, 1.065, "mouth")
        # the hat: fur band (its top = the head top 6.70), red cone leaning back, the tip flopping to his right
        V.loft(b, [(H - 0.34, 1.66, 1.52, 0.36, 0, 0), (H, 1.66, 1.52, 0.36, 0, 0)], "fur")
        V.loft(b, [(H - 0.02, 1.44, 1.30, 0.32, 0, 0), (H + 0.26, 1.28, 1.14, 0.30, 0.05, -0.06),
                   (H + 0.50, 0.98, 0.88, 0.24, 0.16, -0.14), (H + 0.67, 0.62, 0.56, 0.16, 0.30, -0.22)], "santa_red")
        base = Vector((0.36, -0.23, H + 0.58))
        dirn = Vector((0.78, -0.30, -0.55)).normalized()
        b.cone(base, 0.30, 0.66, "santa_red", sides=8, R=Vector((0, 0, 1)).rotation_difference(dirn).to_matrix())
        tip = base + dirn * 0.66
        b.ico(tip + Vector((0.04, -0.02, -0.04)), 0.21, "fur", sub=1)          # the bobble

    def s_upper(side):
        def f(b):
            _, Mu, _ = V.arm_frames(ID, side)
            h = ARM_W / 2
            V.tbox(b, Mu, (0, 0, (-L1 - 0.05 + ARM_TOP) / 2), (ARM_W, ARM_W, L1 + 0.05 + ARM_TOP), "santa_red_dark")
        return f

    def s_fore(side):
        def f(b):
            _, _, Mv = V.arm_frames(ID, side)
            h = FORE_W / 2
            V.tbox(b, Mv, (0, 0.30, 0), (FORE_W, 0.50, FORE_W), "santa_red_dark")  # sleeve (a darker red than the coat)
            V.tbox(b, Mv, (0, 0.62, 0), (FORE_W + 0.10, 0.22, FORE_W + 0.10), "fur")   # fur cuff
            V.tbox(b, Mv, (0, 0.985, 0), (FORE_W + 0.02, 0.53, FORE_W + 0.02), "mitten")   # mitten
            V.tbox(b, Mv, (-side * 0.30, 0.86, h + 0.07), (0.24, 0.30, 0.14), "mitten")    # thumb
            b.cyl(Mv @ Vector((-h, 0, 0)), h, FORE_W, "santa_red_dark", sides=8,
                  R=(Mv.to_3x3() @ Matrix.Rotation(math.radians(90), 3, "Y")))
        return f

    def s_gift(b):
        G = SAN["gift"]
        r, sz = SAN["gift_r"], SAN["gift_sz"]
        b.sphere(G, r, "cream", u=8, vseg=6, scale_=(1, 1, sz))
        b.sphere(G, r + 0.012, "santa_red", u=8, vseg=6, scale_=(0.26, 1, sz))      # ribbon bands
        b.sphere(G, r + 0.012, "santa_red", u=8, vseg=6, scale_=(1, 0.26, sz))
        top = G[2] + r * sz
        for s in (-1, 1):                                                         # the bow
            b.ico((G[0] + s * 0.14, G[1], top + 0.08), 0.13, "santa_red", sub=1, scale_=(1.25, 0.55, 0.85),
                  R=rot_xyz(y=-s * 25))
        b.ico((G[0], G[1], top + 0.06), 0.07, "gold", sub=1)

    V.BUILD[ID] = {"Body": s_body, "Torso": s_torso, "Head": s_head, "ArmR": s_upper(1), "ArmL": s_upper(-1),
                   "ForeR": s_fore(1), "ForeL": s_fore(-1), "Gift": s_gift, "Lamp": s_lamp}

    # -------------------------------------------------------------- posing objects from the game's maths (renders)
    C = V.C_BL2RBX
    Ci = C.inverted()

    def apply_vis(obs, vis):
        for p, ob in obs.items():
            M = Matrix([list(r) for r in vis[p]])
            if abs(M.to_3x3().determinant()) < 1e-6:
                ob.hide_render = True
                ob.matrix_world = Matrix.Translation((0, 0, -100))
                continue
            ob.hide_render = False
            ob.matrix_world = Ci @ M @ C @ Matrix.Translation(Vector(V.PIECES[ID][p][0]))

    def pose_at(obs, motion, clip, t, yaw=0.0):
        cm = motion["characters"][ID]
        _, vis = pose_yaw(ID, cm["pieces"], cm["clips"][clip]["tracks"], t, yaw)
        apply_vis(obs, vis)
        bpy.context.view_layer.update()

    def free_objects(obs):
        for ob in obs.values():
            if ob.animation_data:
                ob.animation_data_clear()
            mw = ob.matrix_world.copy()
            ob.parent = None
            ob.matrix_world = mw

    # -------------------------------------------------------------- reference sets (read only): corner, today's Santa,
    # the Standard seller
    def pal_material(name, png):
        m = bpy.data.materials.get(name)
        if m:
            return m
        img = bpy.data.images.load(png, check_existing=True)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = img
        tx.interpolation = "Closest"
        nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = 0.8
        nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
        return m

    def mesh_object(coll, name, path, mat, M=None):
        uvs, faces = K.read_mesh_uvs(path)
        Pts, _ = V.read_mesh_geo(path)
        me = bpy.data.meshes.new(name)
        me.from_pydata([V.rbx2bl(q) for q in Pts], [], [tuple(f) for f in faces])
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            poly.use_smooth = False
            for li in poly.loop_indices:
                uvl.data[li].uv = (uvs[me.loops[li].vertex_index][0], 0.5)
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        if M is not None:
            ob.matrix_world = M
        coll.objects.link(ob)
        return ob

    def ref_collections():
        """collections (not linked to any scene; instanced): corner x1.2, today's v2 Santa x1.2, the v3 Standard"""
        out = {}
        corner = bpy.data.collections.new("ref_corner")
        man = json.load(open(os.path.join(CORNER, "manifest.json"), encoding="utf-8"))
        mat = pal_material("pal_corner", os.path.join(CORNER, "hac_santa_corner_palette.png"))
        for inst in man["layout"]["instances"]:
            b = man["buildings"][inst["object"]]
            x, _, z = inst["pos"]
            M = (Matrix.Diagonal((1.2, 1.2, 1.2, 1.0)) @ Matrix.Translation((x, -z, 0)) @
                 Matrix.Rotation(math.radians(inst["yawDeg"]), 4, "Z"))
            for on, o in b["objects"].items():
                mesh_object(corner, inst["name"] + "_" + on, os.path.join(CORNER, "rbxmesh", o["mesh"]), mat, M)
        out["corner"] = corner
        today = bpy.data.collections.new("ref_santa_v2")
        m1 = pal_material("pal_santa_v1", os.path.join(S1, "hac_santa_palette.png"))
        M = Matrix.Diagonal((1.2, 1.2, 1.2, 1.0)) @ Matrix.Translation((-2.45, -0.55, 0))
        for p in ("Body", "Head", "ArmR", "ArmL", "Sack", "Lantern", "LanternLit"):
            mesh_object(today, "v2_" + p, os.path.join(S1, "rbxmesh", "santa_%s.mesh" % p), m1, M)
        out["today"] = today
        std = bpy.data.collections.new("ref_standard_v3")
        m3 = pal_material("pal_vendors_v3", os.path.join(KIT_EXPORT, "hac_vendors_v3_palette.png"))
        for p in ("Body", "Torso", "Head", "ArmR", "ArmL", "ForeR", "ForeL", "Egg", "Pan", "Needle"):
            mesh_object(std, "std_" + p, os.path.join(KIT_EXPORT, "rbxmesh", "vn3_standard_%s.mesh" % p), m3)
        out["standard"] = std
        return out

    def inst(sc, coll, x=0.0, y=0.0, rz=0.0):
        e = bpy.data.objects.new("inst_" + coll.name, None)
        e.instance_type = "COLLECTION"
        e.instance_collection = coll
        e.location = (x, y, 0)
        e.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(e)
        return e

    def snow_scene(name, res, samples=32):
        return V.render_scene(name, res, floor=V.hex_lin("#E8EEF4"), samples=samples)

    def boxes_overlay(sc):
        for bn, (lo, hi) in STAND_BOXES.items():
            ob = V.add_box(sc, "sb_" + bn, (lo[0], -hi[2], lo[1]), (hi[0], -lo[2], hi[1]), V.hex_lin("#1E7FD0"))
            wf = ob.modifiers.new("wire", "WIREFRAME")
            wf.thickness = 0.06
            ob.visible_shadow = False

    # -------------------------------------------------------------- renders
    CAMS = {   # Blender figure frame: y forward (toward the customer), z up; the customer stands on the ground
        "adult_eye5.6_10studs": ((1.2, 10.0, 5.6), (0.0, 0.0, 4.0)),
        "child_eye3.6_10studs": ((1.2, 10.0, 3.6), (0.0, 0.0, 3.9)),
        "high_phone_view": ((4.0, 11.0, 12.0), (0.0, 0.5, 3.4)),
        "adult_eye5.6_20studs": ((2.0, 20.0, 5.6), (0.0, 0.0, 4.0)),
        "far_40studs": ((6.0, 39.5, 13.0), (0.0, 0.0, 3.8)),
    }

    def play(obs, refs, motion, which, clip, t, tag, boxes=False, res=(1280, 720)):
        pose_at(obs, motion, clip, t)
        sc = snow_scene("vn4_play", res, samples=48)
        inst(sc, bpy.data.collections["vn3_" + ID])
        inst(sc, refs["corner"])
        if boxes:
            boxes_overlay(sc)
        eye, tgt = CAMS[which]
        co = V.look_camera(sc, eye, tgt)
        V.cam_text(sc, co, "Santa v3 %s %.2f s, %s%s" % (clip, t, which, " + stand boxes (blue)" if boxes else ""),
                   0.9, 0.5, 0.035, dist=0.75)
        p = os.path.join(V.EVID, "VN4_3_play_%s_%s%s.png" % (which, tag, "_boxes" if boxes else ""))
        K.do_render(sc, p)
        bpy.data.scenes.remove(sc)
        return p

    def turnaround(obs, motion, path):
        pose_at(obs, motion, "idle", 0.0)
        tiles = []
        for i, (az, lab) in enumerate(((0, "front"), (35, "three-quarter"), (90, "side (his right)"), (180, "back"),
                                       (-60, "his left, the sack"))):
            sc = snow_scene("vn4_turn", (400, 560), samples=64)
            V.clean_light(sc)
            inst(sc, bpy.data.collections["vn3_" + ID])
            co = K.persp_camera(sc, (-0.6 if az < 0 else 0, 0.5, 3.75), 30.0, 6.0, az)
            co.data.type = "ORTHO"
            co.data.ortho_scale = 9.0
            V.cam_text(sc, co, "santa v3 rest: %s" % lab, 9.0 * 400 / 560 / 2, 4.5, 0.26)
            p = os.path.join(V.TMP, "turn_%d.png" % i)
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        return V.stitch([tiles], path)

    def lineup(obs, refs, motion, path):
        pose_at(obs, motion, "idle", 0.0)
        sc = snow_scene("vn4_lineup", (1700, 820), samples=64)
        V.clean_light(sc)
        V.blocky_ref(sc, 16.0)
        inst(sc, refs["standard"], 10.0)
        inst(sc, bpy.data.collections["vn3_" + ID], -2.0)
        inst(sc, refs["today"], -14.0)
        me = bpy.data.meshes.new("bar")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((0.5, -2.0, V.GAME_HEIGHT), None, (38.0, 0.02, 0.03)))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("vn4_bar", (0.85, 0.15, 0.2), emit=True))
        ob = bpy.data.objects.new("bar", me)
        ob.visible_shadow = False
        sc.collection.objects.link(ob)
        co = K.persp_camera(sc, (0.5, 0.0, 3.8), 60.0, 0.0, 0.0)
        co.data.type = "ORTHO"
        co.data.ortho_scale = 38.0
        V.cam_text(sc, co, "same scale (red line = 6.70 studs), left to right: 6.7-stud blocky player ruler | Standard Eggs v3 (approved at "
                   "G1) | Santa v3 (new; sack and his lantern post at his left) | Santa of today (v2, x1.2 as in the game)",
                   38.0 / 2, 38.0 * 820 / 1700 / 2, 0.42)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    KEYF = {"idle": [0.0, 2.52, 2.68, 2.82, 2.96, 3.1, 3.75, 4.15],
            "greet": [0.0, 0.12, 0.3, 0.42, 0.58, 0.74, 0.9, 1.2],
            "thanks": [0.12, 0.45, 0.7, 0.9, 1.4, 1.7, 2.05, 2.5],
            "shrug": [0.0, 0.2, 0.38, 0.7, 1.0, 1.2, 1.35, 1.5],
            "action": [0.4, 0.75, 1.2, 1.65, 2.5, 2.8, 3.2, 3.8]}

    def strip(obs, refs, motion, clip, path):
        rows = []
        for view in ("customer", "side", "obl"):
            row = []
            for i, t in enumerate(KEYF[clip]):
                pose_at(obs, motion, clip, t)
                sc = snow_scene("vn4_strip", (200, 290), samples=16)
                inst(sc, bpy.data.collections["vn3_" + ID])
                if view == "customer":
                    inst(sc, refs["corner"])
                    co = V.look_camera(sc, (1.5, 12.5, 5.6), (-0.6, 0.6, 4.3), fov_v=46.0)
                    V.cam_text(sc, co, "%s %.2fs" % (clip, t), 0.36, 0.52, 0.06, dist=1.0)
                elif view == "side":
                    co = V.look_camera(sc, (30.0, 0.6, 4.0), (0.0, 0.6, 4.0), ortho=7.8)
                    V.cam_text(sc, co, "side %.2fs" % t, 7.8 * 200 / 290 / 2, 3.9, 0.3)
                else:
                    co = V.look_camera(sc, (-6.5, 7.0, 5.6), (-0.6, 0.3, 4.3), fov_v=46.0)
                    V.cam_text(sc, co, "oblL %.2fs" % t, 0.36, 0.52, 0.06, dist=1.0)
                p = os.path.join(V.TMP, "strip_%s_%s_%d.png" % (clip, view, i))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                row.append(p)
            rows.append(row)
        return V.stitch(rows, path)

    WORST = [("thanks", 1.4, 0.0, "thanks1.40_gift_held"), ("action", 1.2, 0.0, "action1.20_ho"),
             ("idle", 2.82, 0.0, "idle2.82_pat"), ("idle", 0.0, 30.0, "idle0_head_turn+30"),
             ("idle", 0.0, -30.0, "idle0_head_turn-30"), ("greet", 0.58, 0.0, "greet0.58_wave"),
             ("shrug", 0.7, 0.0, "shrug0.70")]

    def worst_views(obs, motion, path):
        rows = []
        for view, eye, tgt in (("side R", (8.5, 0.6, 5.2), (0.0, 0.6, 4.6)), ("q34 L", (-5.5, 6.0, 6.2), (0.0, 0.3, 4.6)),
                               ("above", (0.8, 3.5, 11.0), (0.0, 0.4, 4.6))):
            row = []
            for i, (clip, t, yaw, lab) in enumerate(WORST):
                cm = motion["characters"][ID]
                _, vis = pose_yaw(ID, cm["pieces"], cm["clips"][clip]["tracks"], t, yaw)
                apply_vis(obs, vis)
                sc = snow_scene("vn4_worst", (240, 320), samples=24)
                inst(sc, bpy.data.collections["vn3_" + ID])
                co = V.look_camera(sc, eye, tgt, fov_v=52.0)
                V.cam_text(sc, co, "%s %s" % (lab, view), 0.32, 0.42, 0.045, dist=0.9)
                p = os.path.join(V.TMP, "worst_%d_%s.png" % (i, view[:4].strip()))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                row.append(p)
            rows.append(row)
        return V.stitch(rows, path)

    def renders(obs, motion):
        os.makedirs(V.EVID, exist_ok=True)
        os.makedirs(V.TMP, exist_ok=True)
        free_objects(obs)
        refs = ref_collections()
        out = [turnaround(obs, motion, os.path.join(V.EVID, "VN4_1_turnaround_santa_rest.png")),
               lineup(obs, refs, motion, os.path.join(V.EVID, "VN4_2_lineup_player_standard_santa_v3_santa_today.png"))]
        for w in ("adult_eye5.6_10studs", "child_eye3.6_10studs", "high_phone_view", "far_40studs"):
            out.append(play(obs, refs, motion, w, "idle", 0.0, "rest"))
        out.append(play(obs, refs, motion, "adult_eye5.6_10studs", "idle", 0.0, "rest", boxes=True))
        out.append(play(obs, refs, motion, "high_phone_view", "thanks", 1.4, "thanks1.40_gift", boxes=True))
        for w in ("adult_eye5.6_10studs", "adult_eye5.6_20studs", "child_eye3.6_10studs"):
            out.append(play(obs, refs, motion, w, "thanks", 1.4, "thanks1.40_gift"))
        out.append(play(obs, refs, motion, "adult_eye5.6_20studs", "action", 1.2, "action1.20_ho"))
        out.append(play(obs, refs, motion, "far_40studs", "action", 1.2, "action1.20_ho"))
        out.append(play(obs, refs, motion, "child_eye3.6_10studs", "greet", 0.58, "greet0.58"))
        out.append(play(obs, refs, motion, "adult_eye5.6_10studs", "idle", 2.82, "idle2.82_pat"))
        for clip, t, tag in (("idle", 2.82, "idle2.82_pat"), ("greet", 0.58, "greet0.58"), ("shrug", 0.7, "shrug0.70")):
            out.append(play(obs, refs, motion, "adult_eye5.6_20studs", clip, t, tag))   # lead after RC5: 18-20 studs
        for clip in V.CLIP_NAMES:
            out.append(strip(obs, refs, motion, clip, os.path.join(V.EVID, "VN4_4_strip_santa_%s.png" % clip)))
        out.append(worst_views(obs, motion, os.path.join(V.EVID, "VN4_5_self_intersection_candidates.png")))
        return out

    def fix1_renders(obs, motion, tag):
        """fix round 1 (RC7 M1 / M2): the child's-eye face at rest and at the laugh's peak, the shoulder zoom, and (after)
        the 10 / 20 stud customer views at rest"""
        os.makedirs(V.EVID, exist_ok=True)
        free_objects(obs)
        out = []
        for clip, t, lab in (("idle", 0.0, "rest"), ("action", 1.2, "action1.20_ho")):
            pose_at(obs, motion, clip, t)
            sc = snow_scene("vn4_face", (960, 720), samples=48)
            inst(sc, bpy.data.collections["vn3_" + ID])
            co = V.look_camera(sc, (0.5, 3.6, 3.6), (0.0, 0.0, 5.25), fov_v=40.0)
            V.cam_text(sc, co, "%s: child's eye 3.6, 3.6 studs out, %s" % (tag, lab), 0.5, 0.36, 0.03, dist=1.0)
            p = os.path.join(V.EVID, "VN4_F1_face_child_%s_%s.png" % (lab, tag))
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            out.append(p)
        pose_at(obs, motion, "idle", 0.0)
        sc = snow_scene("vn4_shoulder", (960, 720), samples=48)
        inst(sc, bpy.data.collections["vn3_" + ID])
        co = V.look_camera(sc, (2.6, 2.2, 7.6), (1.15, 0.0, 5.1), fov_v=28.0)
        V.cam_text(sc, co, "%s: his right shoulder from above, rest" % tag, 0.36, 0.27, 0.025, dist=1.0)
        p = os.path.join(V.EVID, "VN4_F1_shoulder_zoom_rest_%s.png" % tag)
        K.do_render(sc, p)
        bpy.data.scenes.remove(sc)
        out.append(p)
        if tag == "after":
            refs = ref_collections()
            for w in ("adult_eye5.6_10studs", "adult_eye5.6_20studs"):
                out.append(play(obs, refs, motion, w, "idle", 0.0, "rest"))
        return out

    def main(mode):
        sc, obs, mats = V.build()
        if mode == "fix1":
            A = V.authored()
            motion = {"characters": {ID: {"pieces": V.piece_table(ID),
                                          "clips": {n: {"tracks": A[ID][n][2]} for n in V.CLIP_NAMES}}}}
            return {"renders": fix1_renders(obs[ID], motion, _argv[1] if len(_argv) > 1 else "after")}
        st = V.stats(obs)
        result = {"tris": st}
        for r in V.REACH:
            print("[vn4] reach %-8s %-6s %s t=%.2f |target - shoulder| = %.3f (max %.2f)" % r)
        if mode == "stats":
            return result
        if mode == "meshes":                 # authoring aid: export the meshes + manifest only (then the coplanar scan)
            patch_manifest(V.convert(V.export(sc, obs)))
            return result
        if mode == "all":
            man = patch_manifest(V.convert(V.export(sc, obs)))
            result["height"] = man["characters"][ID]["height"]
            result["top"] = man["characters"][ID]["top"]
        V.parent_pieces(obs)
        V.author(obs)
        motion = V.read_back()
        motion["source"] = "art/blender/hac_vendors_v3_santa.blend (generator %s)" % GEN
        result["motionWorst"] = V.verify(sc, obs, motion)
        if mode == "all":
            V.write_text(V.MOTION_JSON, json.dumps(motion, indent=1) + "\n")
            V.write_motion_luau(motion)
            V.save_blend(sc)
            try:
                check()
            except AssertionError:
                import traceback
                traceback.print_exc()
                result["checkFailed"] = True
        if mode in ("all", "renders"):
            result["renders"] = renders(obs[ID], motion)
        return result

    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        V.authored()
        RESULT = main(_argv[0] if _argv else "stats")
        print("[vn4] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--precheck" in sys.argv:      # authoring aid: Santa's own checks on the authored clips + exported meshes
            A = V.authored()
            cm = {"pieces": V.piece_table(ID), "clips": {n: {"duration": A[ID][n][0], "tracks": A[ID][n][2]}
                                                         for n in V.CLIP_NAMES}}
            g = geo_of(ID)
            rs = stand_clearance(ID, cm, g)
            print_stand(ID, rs)
            ob = self_obbs_santa(ID)
            sr, bs = self_check_santa(ID, cm, ob)
            print_self_santa(ID, sr, bs)
            if "--blends" in sys.argv:
                print_blends_santa(ID, blend_check_santa(ID, cm, ob, g))
        elif "--clips" in sys.argv:
            A = V.authored()
            for r in V.REACH:
                print("reach %-8s %-6s %s t=%.2f |target - shoulder| = %.3f (max %.2f)" % r)
            print("rest hand R", [round(x, 3) for x in V.arm_rbx(ID, 1)["H0"]], "L", [round(x, 3) for x in V.arm_rbx(ID, -1)["H0"]])
            for n in V.CLIP_NAMES:
                d, loop, tr, holds = A[ID][n]
                print(n, d, loop, {p: len(k) for p, k in tr.items()}, [(h["piece"], h["kind"], h["t0"], h["t1"]) for h in holds])
        else:
            print(__doc__)
