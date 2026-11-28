"""motion_to_luau.py - art/export/hatch_motion_v2.json + hatch_motion_v3.json -> src/client/HatchMotionData.luau.

Usage:  python tools/motion_to_luau.py              (validate + write)
        python tools/motion_to_luau.py --check      (validate only)
        python tools/motion_to_luau.py --selftest   (mutate a copy of the data once per rule; every rule must reject)

Data contract (fields, units, defaults, client behaviour): docs/m11/HATCH_DATA_SCHEMA.md.
Sources: v2 (art/blender/hac_hatch_motion_v2.blend) holds common / uncommon / rare / reduced, retimed and tightened here;
legendary is derived here (legendary_from); mythic and celestial are authored in Blender (hac_hatch_motion_v3.blend,
with their capability fields and camera track) and only read here.

Validation (fails loudly, writes nothing); every rule has a tag [Rnn] and a --selftest mutation:
  R01 every variant present        R02 the eleven markers present and in time order   R03 card <= CARD_LIMIT
  R04 duration = end               R05 hold at crack3 on a real piece                  R06 keys increasing, known eases, 3-vectors
  R07 Building hidden before the pop
  R08 ShellTop / ShellBottom hidden before the hold point; between it and the pop only with charge.shells
  R09 Shard1..3 hidden before the hold point; between it and the pop only with charge.shards
  R10 every full variant identical to common up to and including the hold point (crack3 = charge; M10 R-H2)
  R11 charge = crack3
  R12 the lid (ShellTop relative to the Egg) never closes by more than a 3-degree rattle before the pop, except inside
      a declared falsePop window [open, slam]
  R13 silhouette.reveal between pop and land, Building visible there
  R14 at land the Building is on the nest; at card settled (scale 0.55) and visible; hidden at end; Egg at rest at
      crack3; with `aloft` the Building appears >= ALOFT_MIN studs up at the pop, without it <= 1 stud
  R15 camera: only with takeover; keys only between charge and card, covering [takeover.t0, t1 + blendOut]; fov 60..75;
      distance from the nest 9..26 studs; z <= CAM_MAX_Z (porch side); height >= CAM_MIN_Y; pitch within +-60 deg; continuous (sampled speed bounds);
      blendIn >= 0.4; hand-back finished by card
  R16 capability fields: known names and shapes, times inside [charge, end], ramps >= 0.15 s (no strobing),
      beats inside [charge, card], falsePop only with charge.shells, constellation stars in order, rim only with
      silhouette, sideStep never with aloft or takeover
"""
import copy, json, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # where src/ is written (a work copy writes its own)
PROJ = ROOT
while not os.path.isdir(os.path.join(PROJ, "art", "export")) and os.path.dirname(PROJ) != PROJ:
    PROJ = os.path.dirname(PROJ)                                       # the project root that holds the art exports
SRC = os.path.join(PROJ, "art", "export", "hatch_motion_v2.json")
SRC3 = os.path.join(PROJ, "art", "export", "hatch_motion_v3.json")
DST = os.path.join(ROOT, "src", "client", "HatchMotionData.luau")

# M10 (A06): `charge` = the end of the shared prefix (= crack3, the hold point) for every variant. HatchSequence never
# fires it before the server reply is in, so a rarity-specific beat may start there (Legendary's build-up).
MARKERS = ["wake", "squash", "crack1", "crack2", "crack3", "charge", "pop", "rise", "land", "card", "end"]
SHARED = MARKERS[:6]   # wake .. charge: identical in every full variant
CARD_LIMIT = {"common": 2.2, "uncommon": 2.5, "rare": 3.2, "legendary": 4.2, "mythic": 5.6, "celestial": 6.2, "reduced": 0.5}
FULL = ["common", "uncommon", "rare", "legendary", "mythic", "celestial"]   # identical to the hold point
VARIANTS = FULL + ["reduced"]
V3 = ["mythic", "celestial"]   # authored in hac_hatch_motion_v3.blend


# ---------------------------------------------------------------------------------------------------------------------
# Suburban pass (worker 10): DERIVED variants. The Blender export (W2's hac_hatch_motion_v2.blend, not this worker's
# file) holds common / uncommon / rare / reduced. Here, on top of it:
#   rare       TIGHTENED: the slow hover at the top (1.8 -> 2.2 s) is halved and everything after it moves 0.2 s
#              earlier: land 2.48 -> 2.28, card 2.90 -> 2.70 (the research ladder: the reveal must not drag).
#   legendary  (superseded in M10 by legendary_from(common, rare) below: its own charge build-up and presentation.)
#   mythic     (M11: authored in Blender, hac_hatch_motion_v3; the Python derivation is retired.)
# Building `scale` stays absolute (HatchSequence multiplies its cap).
def K(t, pos=(0, 0, 0), rot=(0, 0, 0), scale=(0.55, 0.55, 0.55), fade=0, ease="linear"):
    return {"t": round(t, 4), "pos": list(pos), "rotDeg": list(rot), "scale": list(scale), "fade": fade, "ease": ease}



def tighten_rare(v):
    def f(t):
        if t <= 1.8 + 1e-9:
            return t
        if t <= 2.2 + 1e-9:
            return 1.8 + (t - 1.8) * 0.5
        return t - 0.2
    v = copy.deepcopy(v)
    for piece in ("Building", "Cradle"):
        for k in v["tracks"][piece]:
            k["t"] = round(f(k["t"]), 4)
    for m in ("land", "card", "end"):
        v["markers"][m] = round(f(v["markers"][m]), 4)
    v["duration"] = v["markers"]["end"]
    return v


BUILDING_HIDDEN = [K(0, pos=(0, 0.4, 0), scale=(0.15, 0.15, 0.15), fade=1, ease="constant")]


# M10 (A06, rulings R-H2 / R-H4 / R-H5): a quicker shared prefix and Legendary's own clip.
# Shared prefix (every full variant): squash 0.12, crack1 0.25, crack2 0.42, crack3 = charge 0.60 (the hold point).
# Ordinary pops at 0.75; their post-pop motion keeps its shape, scaled in time so the card lands at CARD_AT.
PREFIX_MAP = [(0.0, 0.0), (0.24, 0.12), (0.46, 0.25), (0.70, 0.42), (0.96, 0.60), (1.15, 0.75)]
OLD_POP, NEW_POP = 1.15, 0.75
CARD_AT = {"common": 1.45, "uncommon": 1.70, "rare": 2.10}   # mythic: shifted only (card 3.30 -> 2.90)


def warp(t, s):
    if t >= OLD_POP:
        return NEW_POP + (t - OLD_POP) * s
    for (a0, b0), (a1, b1) in zip(PREFIX_MAP, PREFIX_MAP[1:]):
        if t <= a1:
            return b0 + (t - a0) * (b1 - b0) / (a1 - a0)
    return t


def retime(v, s):
    v = copy.deepcopy(v)
    for keys in v["tracks"].values():
        for k in keys:
            k["t"] = round(warp(k["t"], s), 4)
    v["markers"] = {m: round(warp(t, s), 4) for m, t in v["markers"].items()}
    v["markers"]["charge"] = v["markers"]["crack3"]
    v["duration"] = v["markers"]["end"]
    return v


def post_pop_scale(v, name):
    return (CARD_AT[name] - NEW_POP) / (v["markers"]["card"] - OLD_POP)


# Legendary (A06 build, lead spec 2026-11-16; A31 / R-H12: the shell only ever opens further). Times from the tap:
#   0.60 charge: 1.2 s build-up (wobble crescendo). At 0.84 (a wobble extreme) the egg's own ShellTop / ShellBottom take
#        over from the resting Ready mesh (HatchSequence hides the stage mesh while a shell shows before the pop); on
#        three knocks the lid rattles up about its back hinge and settles a little more open each time (3, 7, 12 deg),
#        the capped CrackGlow showing in the gap; 1.52-1.80 a held breath (still, slight squash);
#   1.80 pop on the cut of the build-up cue (the sting starts here); ShellTop hinges open backwards;
#   1.82 rise: the building climbs as a rarity-gold silhouette and reaches its presentation pose at 2.28 (the sting's
#        top note, +480 ms); 2.28-2.60 the fill clears (HatchSequence, from `present`); a slow +/-20 degree turn, held
#        about 1.0 s at presentation scale = settled scale 0.55 (cap `present.maxHeight` 8 studs);
#   3.60 land, 4.00 card, 4.45 end.
LEG = {"charge": 0.60, "pop": 1.80, "rise": 1.82, "present": 2.28, "land": 3.60, "card": 4.00, "end": 4.45}


def shift_keys(keys, dt):
    out = []
    for k in keys:
        k = copy.deepcopy(k)
        if k["t"] > 0:
            k["t"] = round(k["t"] + dt, 4)
        out.append(k)
    return out


# The lid during the charge (A31, R-H12): opening angle (deg, front edge up) about a hinge at the back of the seam, on
# the egg's wobble key times; 0.84 = the takeover (closed, on a wobble extreme); knocks at 0.95 / 1.22 / 1.36 rattle
# up and settle 3 / 7 / 12 deg open; held at 12 through the breath to the pop.
LID_HINGE = (0.0, 1.9, 1.1)   # +Z = away from the camera
LID_DEG = [(0.84, 0), (0.95, 5), (1.05, 3), (1.14, 3), (1.22, 9), (1.29, 7), (1.36, 15), (1.42, 12)]


def lid_deg(t):
    return [d for kt, d in LID_DEG if kt <= t + 1e-9][-1]


def mat_x(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return [[1, 0, 0], [0, c, -s], [0, s, c]]


def mat_z(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def apply(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def euler_xyz(m):
    """m = Rx(a) Ry(b) Rz(c) (CFrame.Angles order) -> (a, b, c) degrees"""
    b = math.asin(max(-1.0, min(1.0, m[0][2])))
    return [round(math.degrees(x), 4) for x in (math.atan2(-m[1][2], m[2][2]), b, math.atan2(-m[0][1], m[0][0]))]


def lid_on_egg(egg_key, deg):
    """ShellTop riding the egg (rigid: same pos / roll / squash about the egg origin) with the lid opened `deg` about
    LID_HINGE. The egg keys only roll about Z."""
    q, h = [0.0, 1.9, 0.0], LID_HINGE
    lid = apply(mat_x(deg), [q[i] - h[i] for i in range(3)])
    local = [h[i] + lid[i] for i in range(3)]
    s, e = egg_key["scale"], egg_key["pos"]
    rz = mat_z(egg_key["rotDeg"][2])
    world = apply(rz, [local[i] * s[i] for i in range(3)])
    pos = [round(e[i] + world[i], 4) for i in range(3)]
    return K(egg_key["t"], pos=pos, rot=euler_xyz(mul(rz, mat_x(deg))), scale=s, ease=egg_key["ease"])


def legendary_from(common, rare_old):
    v = copy.deepcopy(common)
    L = LEG
    v["markers"] = {m: common["markers"][m] for m in SHARED}
    v["markers"].update({m: L[m] for m in ("charge", "pop", "rise", "land", "card", "end")})
    v["duration"] = L["end"]
    c3 = common["markers"]["crack3"]
    prefix = lambda keys: [copy.deepcopy(k) for k in keys if k["t"] <= c3 + 1e-9]
    REST = (0, -0.4, 0)
    v["tracks"]["Cradle"] = prefix(common["tracks"]["Cradle"]) + [
        K(L["pop"], pos=REST, scale=(1, 1, 1), ease="sine_inout"),
        K(L["pop"] + 0.08, pos=REST, scale=(1.04, 0.93, 1.04), ease="sine_inout"),
        K(L["pop"] + 0.18, pos=REST, scale=(1, 1, 1), ease="sine_inout"),
        K(L["land"], pos=REST, scale=(1, 1, 1), ease="quad_out"),
        K(L["land"] + 0.07, pos=REST, scale=(1.05, 0.9, 1.05), ease="sine_inout"),
        K(L["land"] + 0.18, pos=REST, scale=(1, 1, 1), ease="constant"),
    ]
    egg = prefix(common["tracks"]["Egg"])
    egg[-1]["ease"] = "sine_inout"
    one = (1, 1, 1)
    # wobble crescendo: amplitude grows 4 -> 10 degrees, the swings get quicker (0.12 s -> 0.05 s)
    for t, z in ((0.72, -4), (0.84, 5), (0.95, -6), (1.05, 7), (1.14, -8), (1.22, 9), (1.29, -10), (1.36, 10),
                 (1.42, -9), (1.47, 6)):
        egg.append(K(t, rot=(0, 0, z), scale=one, ease="sine_inout"))
    egg += [
        K(1.52, scale=one, ease="sine_inout"),                                        # the held breath: still
        K(1.71, scale=(1.06, 0.9, 1.06), ease="quad_out"),                            # slight squash
        K(L["pop"], pos=(0, 0.12, 0), scale=(0.953, 1.1, 0.953), ease="quad_out"),    # pop stretch (shells take over)
        K(L["pop"] + 0.2, pos=(0, 0.6, 0), scale=(1.3, 1.3, 1.3), fade=1, ease="constant"),
    ]
    v["tracks"]["Egg"] = egg
    dt = L["pop"] - OLD_POP
    for p in ("ShellBottom", "Shard1", "Shard2", "Shard3"):
        v["tracks"][p] = shift_keys(rare_old["tracks"][p], dt)
    P = L["pop"]
    # the charge: from the takeover the shell halves ride the egg's wobble; ShellBottom = the egg's own keys (same
    # pivot), ShellTop = the egg's keys plus the lid opening (it never closes again before the pop)
    T0 = LID_DEG[0][0]
    riding = [k for k in egg if T0 - 1e-9 <= k["t"] < P - 1e-9]
    sb = v["tracks"]["ShellBottom"]
    v["tracks"]["ShellBottom"] = [sb[0]] + [dict(copy.deepcopy(k), fade=0) for k in riding] + [k for k in sb[1:] if k["t"] >= P - 1e-9]
    pop_egg = [k for k in egg if abs(k["t"] - P) < 1e-9][0]
    v["tracks"]["ShellTop"] = [   # a lid on a hinge at the back of the seam: tips backwards (+Z, away from the camera)
        K(0, pos=(0, 1.9, 0), scale=one, fade=1, ease="constant"),
    ] + [lid_on_egg(k, lid_deg(k["t"])) for k in riding] + [
        dict(lid_on_egg(pop_egg, lid_deg(P)), ease="quad_out"),
        K(P + 0.18, pos=(0, 2.75, 0.75), rot=(-75, 0, 0), scale=one, ease="sine_inout"),
        K(P + 0.40, pos=(0, 2.5, 1.5), rot=(-125, 0, 6), scale=one, fade=0.3, ease="quad_in"),
        K(P + 0.62, pos=(0, 1.3, 2.3), rot=(-160, 0, 10), scale=one, fade=1, ease="constant"),
    ]
    land, card, end, pr = L["land"], L["card"], L["end"], L["present"]
    S = (0.55, 0.55, 0.55)
    v["tracks"]["Building"] = BUILDING_HIDDEN + [
        K(L["rise"], pos=(0, 0.3, 0), scale=(0.2, 0.2, 0.2), ease="quad_out"),     # silhouette starts its climb
        K(pr, pos=(0, 2.0, 0), scale=S, ease="sine_inout"),                          # presentation pose on the top note
        K(pr + 0.34, pos=(0, 2.05, 0), rot=(0, 20, 0), scale=S, ease="sine_inout"),  # slow turn +20 ...
        K(pr + 0.78, pos=(0, 2.1, 0), rot=(0, -20, 0), scale=S, ease="sine_inout"),  # ... -20
        K(3.30, pos=(0, 2.1, 0), scale=S, ease="quad_in"),                           # faces the camera again, drops
        K(land, scale=(0.62, 0.46, 0.62), ease="quad_out"),                          # land squash
        K(land + 0.12, scale=(0.5, 0.6, 0.5), ease="sine_inout"),
        K(land + 0.24, scale=(0.57, 0.54, 0.57), ease="sine_inout"),
        K(land + 0.34, ease="linear"),
        K(card + 0.2, ease="linear"),
        K(end, fade=1, ease="constant"),
    ]
    # read by HatchSequence: the silhouette / presentation numbers (and a variant with `present` has the charge)
    v["present"] = {"maxHeight": 8, "reveal": pr, "clear": 0.32}
    return v


def derive(data, v3=None):
    """v2 data (+ the v3 export, optional: the v3 Blender script calls this without it to read the shared prefix)"""
    V = data["variants"]
    common_old, rare_old = V["common"], V["rare"]
    rare = tighten_rare(rare_old)
    V["common"] = retime(common_old, post_pop_scale(common_old, "common"))
    V["uncommon"] = retime(V["uncommon"], post_pop_scale(V["uncommon"], "uncommon"))
    V["rare"] = retime(rare, post_pop_scale(rare, "rare"))
    leg = legendary_from(V["common"], rare_old)
    # M11 (B03): the single `present` switch split into capability fields; Legendary keeps exactly today's behaviour
    p = leg.pop("present")
    leg["charge"] = {"cue": "hatch_buildup_legendary", "shells": True, "shards": False}
    leg["silhouette"] = {"reveal": p["reveal"], "clear": p["clear"]}
    leg["present"] = {"maxHeight": p["maxHeight"]}
    leg["sideStep"] = True
    leg["rim"] = True
    V["legendary"] = leg
    V["reduced"]["markers"]["charge"] = V["reduced"]["markers"]["crack3"]
    V.pop("mythic", None)
    if v3:
        for name in V3:
            if name in v3["variants"]:
                V[name] = copy.deepcopy(v3["variants"][name])
    return data


EASES = {"linear", "constant", "sine_in", "sine_out", "sine_inout", "quad_in", "quad_out", "quad_inout", "cubic_out", "back_out"}
SHELL = ["ShellTop", "ShellBottom", "Shard1", "Shard2", "Shard3"]
PIECE_ORDER = ["Cradle", "Egg", "ShellTop", "ShellBottom", "Shard1", "Shard2", "Shard3", "Building"]


# evaluator: identical maths to HatchSequence.luau (ease of the segment that starts at key a)
def ease(name, u):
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
    """-> (pos[3], rot[3], scale[3], fade)"""
    def pack(k):
        return list(k["pos"]), list(k["rotDeg"]), list(k["scale"]), k["fade"]
    if t <= keys[0]["t"]:
        return pack(keys[0])
    if t >= keys[-1]["t"]:
        return pack(keys[-1])
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            e = ease(a["ease"], (t - a["t"]) / (b["t"] - a["t"]))
            lerp = lambda x, y: x + (y - x) * e
            return ([lerp(a["pos"][i], b["pos"][i]) for i in range(3)],
                    [lerp(a["rotDeg"][i], b["rotDeg"][i]) for i in range(3)],
                    [lerp(a["scale"][i], b["scale"][i]) for i in range(3)],
                    lerp(a["fade"], b["fade"]))
    return pack(keys[-1])


def close(a, b, eps=1e-6):
    fa = a[0] + a[1] + a[2] + [a[3]]
    fb = b[0] + b[1] + b[2] + [b[3]]
    return all(abs(x - y) <= eps for x, y in zip(fa, fb))



def mat_y(a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return [[c, 0, s], [0, 1, 0], [-s, 0, c]]


def rot_m(r):
    """rotDeg (CFrame.Angles order: Rx * Ry * Rz) -> matrix"""
    return mul(mul(mat_x(r[0]), mat_y(r[1])), mat_z(r[2]))


def lid_opening(v, t):
    """degrees the ShellTop is tipped back about x relative to the Egg (0 = closed on the egg)"""
    re, rt = rot_m(sample(v["tracks"]["Egg"], t)[1]), rot_m(sample(v["tracks"]["ShellTop"], t)[1])
    rel = mul([list(r) for r in zip(*re)], rt)
    return math.degrees(math.atan2(rel[2][1], rel[1][1]))


# M11 (B03) capability fields, in emission order. Shapes: t = a time in [charge, end]; s = seconds >= 0; n = number;
# b = boolean; str = string; v3 = 3-vector; tl = a list of times. docs/m11/HATCH_DATA_SCHEMA.md is the contract.
CAPS = {
    "charge": {"cue": "str", "shells": "b", "shards": "b"},
    "falsePop": {"open": "t", "slam": "t"},
    "aloft": "b",
    "silhouette": {"reveal": "t", "clear": "s"},
    "present": {"maxHeight": "n"},
    "sideStep": "b",
    "rim": "b",
    "takeover": {"t0": "t", "blendIn": "s", "t1": "t", "blendOut": "s"},
    "screen": {"dusk": {"t0": "t", "t1": "t", "t2": "t", "t3": "t", "brightness": "n", "contrast": "n",
                        "saturation": "n", "tint": "v3"}},
    "windows": {"wave": {"kind": "str", "t0": "t", "t1": "t", "t2": "t"},
                "flare": {"kind": "str", "t": "t", "ramp": "s", "hold": "s", "fade": "s"}},
    "traces": {"t0": "t", "t1": "t", "count": "n"},
    "constellation": {"stars": "tl", "pose": "t", "scatter": "t"},
    "star": {"t": "t", "linger": "s"},
    "beats": "map",
}
BASE_KEYS = {"duration", "markers", "hold", "tracks", "camera"}
RAMP_MIN = 0.15            # M11 contract 2: brightness ramps of 0.15 s or longer
BLEND_IN_MIN = 0.4         # M11 contract 2: the camera is blended in over at least 0.4 s
FOV_RANGE = (60, 75)       # M11 contract 2 (tightened 2026-11-16: comfort, 60 or above)
CAM_DIST = (9, 26)         # studs from the nest (the sequence-frame origin)
CAM_MIN_Y = 1.1            # 1.5 studs above the porch, assumed at the cradle pivot (y = -0.4)
CAM_MAX_Z = 1.0            # studs: the camera stays on the porch side (the plot lies behind the cradle, +Z)
CAM_PITCH_MAX = 60         # degrees: a look-at never near vertical (no roll, no flip)
CAM_SPEED = {"pos": 20, "look": 25, "fov": 15}   # sampled bounds: studs/s, studs/s, degrees/s (smooth and slow)
ALOFT_MIN = 6              # studs: an `aloft` building appears at least this high at the pop


def ease_cam(keys, t):
    """camera track -> (pos[3], look[3], fov)"""
    if t <= keys[0]["t"]:
        k = keys[0]
        return k["pos"], k["look"], k["fov"]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            e = ease(a["ease"], (t - a["t"]) / (b["t"] - a["t"]))
            lerp = lambda x, y: x + (y - x) * e
            return ([lerp(a["pos"][i], b["pos"][i]) for i in range(3)], [lerp(a["look"][i], b["look"][i]) for i in range(3)],
                    lerp(a["fov"], b["fov"]))
    k = keys[-1]
    return k["pos"], k["look"], k["fov"]


def check_shape(name, path, spec, val, lo, hi, errs):
    if isinstance(spec, dict):
        if not isinstance(val, dict) or set(val) != set(spec):
            errs.append(f"[R16] {name}.{path}: keys {sorted(val) if isinstance(val, dict) else val} != {sorted(spec)}")
            return
        for k, s in spec.items():
            check_shape(name, f"{path}.{k}", s, val[k], lo, hi, errs)
        return
    ok = {"str": lambda x: isinstance(x, str) and x != "",
          "b": lambda x: isinstance(x, bool),
          "n": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
          "s": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0,
          "t": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and lo - 1e-9 <= x <= hi + 1e-9,
          "v3": lambda x: isinstance(x, list) and len(x) == 3,
          "tl": lambda x: isinstance(x, list) and x and all(lo - 1e-9 <= y <= hi + 1e-9 for y in x) and x == sorted(x)}[spec]
    if not ok(val):
        errs.append(f"[R16] {name}.{path}: {val!r} is not a valid {spec} (times in [{lo}, {hi}])")


def validate_caps(name, v, errs):
    m = v["markers"]
    lo, hi = m["charge"], m["end"]
    for k in v:
        if k not in CAPS and k not in BASE_KEYS:
            errs.append(f"[R16] {name}: unknown field {k}")
    for k, spec in CAPS.items():
        if k not in v:
            continue
        val = v[k]
        if spec == "b":
            if val is not True:
                errs.append(f"[R16] {name}.{k}: must be true when present (absent = off)")
        elif spec == "map":
            if not isinstance(val, dict) or not val or any(not (m["charge"] - 1e-9 <= t <= m["card"] + 1e-9) for t in val.values()):
                errs.append(f"[R16] {name}.beats: every beat must fall in [charge, card]")
        elif k == "windows":
            kind = val.get("kind") if isinstance(val, dict) else None
            if kind not in spec:
                errs.append(f"[R16] {name}.windows: kind {kind!r}")
            else:
                check_shape(name, k, spec[kind], val, lo, hi, errs)
        else:
            check_shape(name, k, spec, val, lo, hi, errs)
    if any(e.startswith(f"[R16] {name}") for e in errs):
        return
    if v.get("falsePop"):
        fp = v["falsePop"]
        if not (v.get("charge") or {}).get("shells") or not (m["charge"] < fp["open"] < fp["slam"] < m["pop"]):
            errs.append(f"[R16] {name}.falsePop: needs charge.shells and charge < open < slam < pop")
    if v.get("rim") and not v.get("silhouette"):
        errs.append(f"[R16] {name}.rim: needs silhouette (the rim light's timing comes from silhouette.reveal)")
    if v.get("sideStep") and (v.get("aloft") or v.get("takeover")):
        errs.append(f"[R16] {name}.sideStep: not with aloft or takeover (it reads the player's own camera and a rise from the nest)")
    to = v.get("takeover")
    if to and not (abs(to["t0"] - m["charge"]) < 1e-9 and to["t0"] + to["blendIn"] <= to["t1"]):
        errs.append(f"[R16] {name}.takeover: t0 must equal charge and t0 + blendIn <= t1")
    d = (v.get("screen") or {}).get("dusk")
    if d and not (d["t1"] - d["t0"] >= RAMP_MIN - 1e-9 and d["t3"] - d["t2"] >= RAMP_MIN - 1e-9 and d["t1"] <= d["t2"]):
        errs.append(f"[R16] {name}.screen.dusk: ramps must be >= {RAMP_MIN} s and in order")
    w = v.get("windows")
    if w and w["kind"] == "wave" and not (w["t1"] - w["t0"] >= RAMP_MIN and w["t2"] - w["t1"] >= RAMP_MIN):
        errs.append(f"[R16] {name}.windows: wave legs must be >= {RAMP_MIN} s")
    if w and w["kind"] == "flare" and not (w["ramp"] >= RAMP_MIN - 1e-9 and w["fade"] >= RAMP_MIN - 1e-9):
        errs.append(f"[R16] {name}.windows: flare ramp / fade must be >= {RAMP_MIN} s")
    tr = v.get("traces")
    if tr and not (tr["t0"] < tr["t1"] and tr["count"] >= 1):
        errs.append(f"[R16] {name}.traces: t0 < t1, count >= 1")
    c = v.get("constellation")
    if c and not (c["stars"][-1] <= c["scatter"] and abs(c["pose"] - m["pop"]) < 1e-9):
        errs.append(f"[R16] {name}.constellation: stars before scatter, pose = pop")


def validate_camera(name, v, errs):
    cam, to, m = v.get("camera"), v.get("takeover"), v["markers"]
    if not cam and not to:
        return
    if not (cam and to):
        errs.append(f"[R15] {name}: camera and takeover go together")
        return
    if to["blendIn"] < BLEND_IN_MIN - 1e-9:
        errs.append(f"[R15] {name}: takeover.blendIn {to['blendIn']} < {BLEND_IN_MIN}")
    if to["t1"] + to["blendOut"] > m["card"] + 1e-9:
        errs.append(f"[R15] {name}: the hand-back ends after the card")
    if cam[0]["t"] > to["t0"] + 1e-9 or cam[-1]["t"] < to["t1"] + to["blendOut"] - 1e-9:
        errs.append(f"[R15] {name}: camera keys must cover [takeover.t0, t1 + blendOut]")
    for a, b in zip(cam, cam[1:]):
        if not b["t"] > a["t"]:
            errs.append(f"[R15] {name}: camera keys not increasing at {b['t']}")
            return
    for k in cam:
        if not (m["charge"] - 1e-9 <= k["t"] <= m["card"] + 1e-9):
            errs.append(f"[R15] {name}: camera key at {k['t']} outside [charge, card]")
        if k["ease"] not in EASES or len(k["pos"]) != 3 or len(k["look"]) != 3:
            errs.append(f"[R15] {name}: bad camera key at {k['t']}")
            return
        if not (FOV_RANGE[0] <= k["fov"] <= FOV_RANGE[1]):
            errs.append(f"[R15] {name}: fov {k['fov']} at {k['t']} outside {FOV_RANGE}")
    prev = None
    t, dt = cam[0]["t"], 0.01
    while t <= cam[-1]["t"] + 1e-9:
        p, l, f = ease_cam(cam, t)
        dist = math.sqrt(sum(x * x for x in p))
        if not (CAM_DIST[0] - 1e-6 <= dist <= CAM_DIST[1] + 1e-6):
            errs.append(f"[R15] {name}: camera {dist:.2f} studs from the nest at {t:.2f} (allowed {CAM_DIST})")
            return
        if p[2] > CAM_MAX_Z + 1e-6:
            errs.append(f"[R15] {name}: camera at z {p[2]:.2f} > {CAM_MAX_Z} at {t:.2f} (behind the cradle, over the plot)")
            return
        if p[1] < CAM_MIN_Y - 1e-6:
            errs.append(f"[R15] {name}: camera at y {p[1]:.2f} < {CAM_MIN_Y} at {t:.2f}")
            return
        d = [l[i] - p[i] for i in range(3)]
        h = math.hypot(d[0], d[2])
        if abs(math.degrees(math.atan2(d[1], h))) > CAM_PITCH_MAX:
            errs.append(f"[R15] {name}: camera pitch beyond {CAM_PITCH_MAX} deg at {t:.2f}")
            return
        if prev:
            for what, a, b in (("pos", p, prev[0]), ("look", l, prev[1])):
                sp = math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3))) / dt
                if sp > CAM_SPEED[what] + 1e-6:
                    errs.append(f"[R15] {name}: camera {what} jumps {sp:.1f} studs/s at {t:.2f} (bound {CAM_SPEED[what]})")
                    return
            if abs(f - prev[2]) / dt > CAM_SPEED["fov"] + 1e-6:
                errs.append(f"[R15] {name}: camera fov changes {abs(f - prev[2]) / dt:.1f} deg/s at {t:.2f}")
                return
        prev = (p, l, f)
        t += dt


def validate(data):
    errs = []
    V = data["variants"]
    for name in VARIANTS:
        if name not in V:
            errs.append(f"[R01] missing variant {name}")
            continue
        v = V[name]
        m = v["markers"]
        if [k for k in MARKERS if k not in m]:
            errs.append(f"[R02] {name}: missing markers")
            continue
        times = [m[k] for k in MARKERS]
        if times != sorted(times):
            errs.append(f"[R02] {name}: markers out of order {times}")
        if m["card"] > CARD_LIMIT[name] + 1e-9:
            errs.append(f"[R03] {name}: card {m['card']} > {CARD_LIMIT[name]}")
        if abs(v["duration"] - m["end"]) > 1e-9:
            errs.append(f"[R04] {name}: duration != end")
        h = v.get("hold")
        if not h or h.get("marker") != "crack3" or h.get("piece") not in v["tracks"]:
            errs.append(f"[R05] {name}: bad hold {h}")
        for piece, keys in v["tracks"].items():
            if not keys:
                errs.append(f"[R06] {name}.{piece}: no keys")
                continue
            for a, b in zip(keys, keys[1:]):
                if not b["t"] > a["t"]:
                    errs.append(f"[R06] {name}.{piece}: keys not increasing at {b['t']}")
            for k in keys:
                if k["ease"] not in EASES:
                    errs.append(f"[R06] {name}.{piece}: unknown ease {k['ease']}")
                for f in ("pos", "rotDeg", "scale"):
                    if len(k[f]) != 3:
                        errs.append(f"[R06] {name}.{piece}: {f} not a 3-vector")
        if abs(m["charge"] - m["crack3"]) > 1e-9:
            errs.append(f"[R11] {name}: charge must equal crack3 (the hold point)")
        validate_caps(name, v, errs)
        # nothing about the roll before the pop; shells only from the hold point and only with the charge's flags
        ch = v.get("charge") or {}
        pop = m["pop"]
        t = 0.0
        seen = set()
        while t < pop - 1e-9:
            if "Building" in v["tracks"] and "B" not in seen and sample(v["tracks"]["Building"], t)[3] < 0.999:
                errs.append(f"[R07] {name}: Building visible at {t:.3f} < pop {pop}")
                seen.add("B")
            for p in SHELL:
                allowed = t >= m["crack3"] - 1e-9 and ch.get("shards" if p.startswith("Shard") else "shells")
                if p in v["tracks"] and p not in seen and not allowed and sample(v["tracks"][p], t)[3] < 0.999:
                    rule = "R09" if p.startswith("Shard") else "R08"
                    errs.append(f"[{rule}] {name}: {p} visible at {t:.3f} before the pop without charge."
                                f"{'shards' if rule == 'R09' else 'shells'} (or before the hold point)")
                    seen.add(p)
            t += 0.005
        # the lid only ever opens further during the charge (R-H12), except inside a declared false pop
        if ch.get("shells") and "ShellTop" in v["tracks"]:
            fp = v.get("falsePop")
            t, top = m["charge"], None
            while t < pop - 1e-9:
                if sample(v["tracks"]["ShellTop"], t)[3] < 0.999:
                    inside = fp and fp["open"] - 1e-9 <= t <= fp["slam"] + 1e-9
                    d = lid_opening(v, t)
                    if inside:
                        top = None
                    elif top is not None and d < top - 3 - 0.1:   # 0.1 deg: per-channel Euler sampling
                        errs.append(f"[R12] {name}: the lid closes from {top:.1f} to {d:.1f} deg at {t:.3f} (outside a falsePop)")
                        break
                    else:
                        top = d if top is None else max(top, d)
                t += 0.005
        sil = v.get("silhouette")
        if sil and not (m["pop"] < sil["reveal"] < m["land"] and sample(v["tracks"]["Building"], sil["reveal"])[3] < 1e-6):
            errs.append(f"[R13] {name}: silhouette.reveal must fall between pop and land, Building visible there")
        validate_camera(name, v, errs)
    # honest suspense (R-H2): identical up to and including the hold point (crack3 = charge) across rarities. This is
    # the self-check of the M10 rework: any rarity-specific motion before the server reply is in fails here.
    base = V.get("common")
    if base:
        for name in FULL[1:]:
            v = V.get(name)
            if not v:
                continue
            for k in SHARED:
                if abs(v["markers"][k] - base["markers"][k]) > 1e-9:
                    errs.append(f"[R10] {name}: shared marker {k} differs from common")
            if v["hold"] != base["hold"]:
                errs.append(f"[R10] {name}: hold differs from common")
            c3 = base["markers"]["crack3"]
            for piece in PIECE_ORDER:
                t = 0.0
                while t <= c3 + 1e-9:
                    if not close(sample(v["tracks"][piece], t), sample(base["tracks"][piece], t)):
                        errs.append(f"[R10] {name}.{piece}: differs from common at {t:.3f} (before/at the hold point)")
                        break
                    t += 0.005
                if not close(sample(v["tracks"][piece], c3), sample(base["tracks"][piece], c3)):
                    errs.append(f"[R10] {name}.{piece}: differs from common at the hold point {c3}")
    # spot checks of the evaluator against the authored keys (every full variant)
    for vname in FULL:
        v = V.get(vname)
        if not v:
            continue
        m, b = v["markers"], v["tracks"]["Building"]
        if any(abs(x) > 1e-6 for x in sample(v["tracks"]["Egg"], m["crack3"])[1]):
            errs.append(f"[R14] {vname}: Egg is not at rest rotation at crack3 (the hold point)")
        k = sample(b, m["card"])
        if abs(k[2][1] - 0.55) > 1e-6 or k[3] > 1e-6:
            errs.append(f"[R14] {vname}: Building not settled at 55% and visible at card: {k}")
        if any(abs(x) > 1e-6 for x in sample(b, m["land"])[0]):
            errs.append(f"[R14] {vname}: Building not on the nest at land")
        if sample(b, m["end"])[3] < 1 - 1e-6:
            errs.append(f"[R14] {vname}: miniature not hidden at end")
        y = sample(b, m["pop"] + 1e-4)[0][1]
        if (y < ALOFT_MIN) if v.get("aloft") else (y > 1):
            errs.append(f"[R14] {vname}: Building at y {y:.2f} at the pop ({'aloft' if v.get('aloft') else 'from the nest'})")
    return errs


def num(v):
    v = round(float(v), 4)
    if v == 0:
        return "0"
    if v == int(v):
        return str(int(v))
    return ("%.4f" % v).rstrip("0").rstrip(".")


def vec(a):
    return "{ " + ", ".join(num(x) for x in a) + " }"



def lua(x, order=None):
    """a plain value as Luau (dict keys in `order`, else insertion order)"""
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, (int, float)):
        return num(x)
    if isinstance(x, str):
        return f'"{x}"'
    if isinstance(x, list):
        return "{ " + ", ".join(lua(y) for y in x) + " }"
    keys = [k for k in (order or []) if k in x] + [k for k in x if k not in (order or [])]
    return "{ " + ", ".join(f"{k} = {lua(x[k], list(order[k]) if isinstance(order, dict) and isinstance(order.get(k), dict) else None)}"
                            for k in keys) + " }"


def cap_line(k, val):
    spec = CAPS[k]
    if k == "windows":
        spec = spec[val["kind"]]
    if k == "beats":
        val = dict(sorted(val.items(), key=lambda kv: kv[1]))
    return f"\t\t\t{k} = {lua(val, spec if isinstance(spec, dict) else None)},"


def to_luau(data):
    L = []
    w = L.append
    w("--!strict")
    w("-- GENERATED by tools/motion_to_luau.py from art/export/hatch_motion_v2.json and hatch_motion_v3.json")
    w("-- (authored in art/blender/hac_hatch_motion_v2.blend / _v3.blend). Do not edit by hand: change the generator, re-run")
    w("-- Blender, then this tool. Plain data for HatchSequence.luau; contract: docs/m11/HATCH_DATA_SCHEMA.md.")
    w("-- Roblox axes, relative to the cradle EggAnchor (egg bottom centre); the sequence frame's -Z faces the camera.")
    w("-- key = { t, pos (piece pivot), rotDeg (CFrame.Angles order), scale (about the pivot; Building absolute),")
    w("--         fade (0 shown .. 1 hidden), ease (of the segment starting at this key) }")
    w("-- camera key = { t, pos, look (sequence frame, studs), fov (vertical degrees), ease }, only with `takeover`.")
    w("-- M10 (A06): one shared prefix to the hold point (crack3 = charge 0.60); ordinary pops at 0.75 (cards: common")
    w("-- 1.45, uncommon 1.70, rare 2.10); legendary (derived here) charge 0.60-1.80, pop 1.80, card 4.00. M11 (B03):")
    w("-- capability fields per variant (charge, silhouette, present, sideStep, rim, ...); mythic (card 5.40) and")
    w("-- celestial (card 6.00) authored in Blender with a camera track.")
    w("")
    w("return {")
    w(f"\tversion = {data['version']},")
    w("\tmarkerNames = { " + ", ".join(f'"{m}"' for m in MARKERS) + " },")
    w("\tpieces = {")
    for p in PIECE_ORDER:
        w(f"\t\t{p} = {{ pivot = {vec(data['pieces'][p]['pivot'])} }},")
    w("\t},")
    w("\tvariants = {")
    for name in VARIANTS:
        v = data["variants"][name]
        w(f"\t\t{name} = {{")
        w(f"\t\t\tduration = {num(v['duration'])},")
        w("\t\t\tmarkers = { " + ", ".join(f'["{m}"] = {num(v["markers"][m])}' for m in MARKERS) + " },")
        h = v["hold"]
        w(f"\t\t\thold = {{ marker = \"{h['marker']}\", piece = \"{h['piece']}\", rotDeg = {vec(h['rotDeg'])}, "
          f"period = {num(h['period'])}, rampIn = {num(h['rampIn'])}, rampOut = {num(h['rampOut'])} }},")
        for k in CAPS:
            if k in v:
                w(cap_line(k, v[k]))
        w("\t\t\ttracks = {")
        for p in PIECE_ORDER:
            w(f"\t\t\t\t{p} = {{")
            for k in v["tracks"][p]:
                w(f"\t\t\t\t\t{{ t = {num(k['t'])}, pos = {vec(k['pos'])}, rotDeg = {vec(k['rotDeg'])}, "
                  f"scale = {vec(k['scale'])}, fade = {num(k['fade'])}, ease = \"{k['ease']}\" }},")
            w("\t\t\t\t},")
        w("\t\t\t},")
        if v.get("camera"):
            w("\t\t\tcamera = {")
            for k in v["camera"]:
                w(f"\t\t\t\t{{ t = {num(k['t'])}, pos = {vec(k['pos'])}, look = {vec(k['look'])}, fov = {num(k['fov'])}, "
                  f"ease = \"{k['ease']}\" }},")
            w("\t\t\t},")
        w("\t\t},")
    w("\t},")
    w("}")
    return "\n".join(L) + "\n"


# --selftest: one mutation per rule on a copy of the real data; the validator must report that rule's tag
def _key_at(keys, t):
    return [k for k in keys if abs(k["t"] - t) < 1e-9][0]


def mutations(V):
    M = []
    add = lambda rule, why, f, needle="": M.append((rule, why, f, needle))
    allcam = lambda name, g: (lambda V: [g(k) for k in V[name]["camera"]])
    add("R01", "celestial removed", lambda V: V.pop("celestial"))
    add("R02", "mythic slam: land before rise", lambda V: V["mythic"]["markers"].update(land=2.40))
    add("R03", "celestial card 6.30 > 6.20", lambda V: (V["celestial"]["markers"].update(card=6.30, end=6.75),
                                                        V["celestial"].update(duration=6.75)))
    add("R04", "mythic duration != end", lambda V: V["mythic"].update(duration=9))
    add("R05", "mythic hold on crack2", lambda V: V["mythic"]["hold"].update(marker="crack2"))
    add("R06", "celestial Shard1 unknown ease", lambda V: V["celestial"]["tracks"]["Shard1"][3].update(ease="bounce"))
    add("R07", "mythic Building shown at 2.0 (before the pop)",
        lambda V: V["mythic"]["tracks"]["Building"].insert(1, K(2.0, fade=0, ease="constant")))
    add("R08", "common ShellTop shown at 0.70 (no charge.shells)",
        lambda V: V["common"]["tracks"]["ShellTop"].insert(1, K(0.70, pos=(0, 1.9, 0), fade=0, ease="constant")))
    add("R08", "celestial ShellBottom shown at 0.50 (before the hold point)",
        lambda V: V["celestial"]["tracks"]["ShellBottom"].insert(1, K(0.50, fade=0, ease="constant")))
    add("R09", "legendary Shard2 shown at 1.0 (charge.shards = false)",
        lambda V: V["legendary"]["tracks"]["Shard2"].insert(1, K(1.0, fade=0, ease="constant")))
    add("R09", "mythic charge.shards switched off", lambda V: V["mythic"]["charge"].update(shards=False))
    add("R10", "celestial Egg 2 deg off at 0.30", lambda V: [k["rotDeg"].__setitem__(2, k["rotDeg"][2] + 2)
                                                            for k in V["celestial"]["tracks"]["Egg"] if 0.2 < k["t"] < 0.4])
    add("R10", "uncommon hold differs", lambda V: V["uncommon"].update(hold=dict(V["uncommon"]["hold"], period=2)))
    add("R11", "rare charge 0.65", lambda V: V["rare"]["markers"].update(charge=0.65))
    add("R12", "mythic falsePop window removed (the slam closes the lid)", lambda V: V["mythic"].pop("falsePop"))
    add("R12", "legendary lid shut at 1.30", lambda V: _key_at(V["legendary"]["tracks"]["ShellTop"], 1.29)["rotDeg"].__setitem__(0, 0))
    add("R13", "mythic silhouette.reveal after land", lambda V: V["mythic"]["silhouette"].update(reveal=4.7))
    add("R14", "celestial Building 1 stud up at land",
        lambda V: _key_at(V["celestial"]["tracks"]["Building"], V["celestial"]["markers"]["land"])["pos"].__setitem__(1, 1))
    add("R14", "celestial aloft removed (building appears high)", lambda V: V["celestial"].pop("aloft"))
    add("R14", "mythic aloft added (building rises from the nest)", lambda V: V["mythic"].update(aloft=True))
    add("R15", "mythic fov 80", lambda V: V["mythic"]["camera"][3].update(fov=80), "fov 80")
    add("R15", "celestial fov 55 (below the 60 floor)", lambda V: V["celestial"]["camera"][2].update(fov=55), "fov 55")
    add("R15", "mythic camera key before charge", lambda V: V["mythic"]["camera"][0].update(t=0.5))
    add("R15", "celestial camera key after card", lambda V: V["celestial"]["camera"][-1].update(t=6.1))
    add("R15", "celestial camera pulled in to 40 % (closer than 9 studs)",
        allcam("celestial", lambda k: k.update(pos=[x * 0.4 for x in k["pos"]])), "studs from the nest")
    add("R15", "mythic camera pushed out to 160 % (farther than 26 studs)",
        allcam("mythic", lambda k: k.update(pos=[x * 1.6 for x in k["pos"]])), "studs from the nest")
    add("R15", "mythic orbit to 125 deg (behind the cradle)",
        allcam("mythic", lambda k: k["pos"].__setitem__(2, -k["pos"][2]) if k["t"] > 4.4 else None), "behind the cradle")
    add("R15", "celestial camera at porch height (y 0.8)", allcam("celestial", lambda k: k["pos"].__setitem__(1, 0.8)), "camera at y")
    add("R15", "mythic camera jumps 8 studs in one key",
        lambda V: V["mythic"]["camera"][5]["pos"].__setitem__(0, V["mythic"]["camera"][5]["pos"][0] + 8), "camera pos jumps")
    add("R15", "celestial fov snaps 8 deg in one key", lambda V: V["celestial"]["camera"][9].update(fov=V["celestial"]["camera"][9]["fov"] - 8), "fov changes")
    add("R15", "mythic blendIn 0.2", lambda V: V["mythic"]["takeover"].update(blendIn=0.2))
    add("R15", "camera without takeover", lambda V: V["celestial"].pop("takeover"))
    add("R15", "mythic camera looks straight down",
        allcam("mythic", lambda k: k.update(look=[k["pos"][0], k["pos"][1] - 40, k["pos"][2] + 1])), "pitch")
    add("R16", "unknown field", lambda V: V["mythic"].update(present2={"maxHeight": 1}))
    add("R16", "charge.cue missing", lambda V: V["mythic"]["charge"].pop("cue"))
    add("R16", "celestial dusk ramp 0.1 s", lambda V: V["celestial"]["screen"]["dusk"].update(t1=V["celestial"]["screen"]["dusk"]["t0"] + 0.1))
    add("R16", "windows flare ramp 0.05 s", lambda V: V["celestial"]["windows"].update(ramp=0.05))
    add("R16", "beat before charge", lambda V: V["mythic"]["beats"].update(knock1=0.4))
    add("R16", "falsePop slam after pop", lambda V: V["mythic"]["falsePop"].update(slam=2.6))
    add("R16", "constellation star after scatter", lambda V: V["celestial"]["constellation"]["stars"].append(3.5))
    add("R16", "legendary rim without silhouette", lambda V: V["legendary"].pop("silhouette"), "rim")
    add("R16", "mythic sideStep with a camera takeover", lambda V: V["mythic"].update(sideStep=True), "sideStep")
    add("R16", "sideStep = false (absent is the off state)", lambda V: V["legendary"].update(sideStep=False))
    return M


def selftest(data):
    assert not validate(data), "selftest needs valid data"
    ok = True
    for rule, why, f, needle in mutations(data["variants"]):
        d = copy.deepcopy(data)
        f(d["variants"])
        try:
            errs = validate(d)
        except Exception as e:   # a crash is not a rejection
            errs = [f"CRASH {type(e).__name__}: {e}"]
        hit = [e for e in errs if e.startswith(f"[{rule}]") and needle in e]
        ok = ok and bool(hit)
        print(f"{'PASS' if hit else 'FAIL'} {rule} {why}: " + (hit[0] if hit else f"not rejected ({errs[:2]})"))
    print("selftest", "ok: every rule rejects its mutation" if ok else "FAILED")
    return ok


def load():
    with open(SRC, encoding="utf-8") as fh:
        data = json.load(fh)
    v3 = None
    if os.path.exists(SRC3):
        with open(SRC3, encoding="utf-8") as fh:
            v3 = json.load(fh)
    return derive(data, v3)


def main():
    data = load()
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest(data) else 1)
    errs = validate(data)
    if errs:
        for e in errs:
            print("ERROR", e)
        sys.exit(1)
    for name in VARIANTS:
        m = data["variants"][name]["markers"]
        print(f"{name:9s} " + "  ".join(f"{k}={m[k]:.3f}" for k in MARKERS))
    print("validation ok: rules R01..R16 (docs/m11/HATCH_DATA_SCHEMA.md); every full variant identical up to the hold point")
    if "--check" in sys.argv:
        return
    out = to_luau(data)
    with open(DST, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(out)
    print("wrote", DST, f"({len(out.splitlines())} lines)")


if __name__ == "__main__":
    main()
