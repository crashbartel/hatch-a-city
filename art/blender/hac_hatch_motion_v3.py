"""Hatch a City - hatch motion v3 (M11, worker B03): the Mythic and Celestial clips with their camera tracks.

Run headless:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup --python art/blender/hac_hatch_motion_v3.py

Same technique as hac_hatch_motion_v2.py (axes, proxies at the contract pivots, one action per (variant, piece), Blender
easings, keyed "fade", pose markers, keys READ BACK from the fcurves and checked against fcurve.evaluate):
  1. the shared prefix (every piece up to and including crack3 = the hold point, 0.60 s) is IMPORTED from the v2 data
     through the converter's own derive() (tools/motion_to_luau.py, or the B03 work copy while it exists), so it is
     identical to `common` by construction; after the read-back those keys are replaced by the exact common values
     (asserted within 1e-4 first);
  2. authors `mythic` ("false start", card 5.40) and `celestial` ("descends from the sky", card 6.00) to
     docs/m11/HATCH_TIERS_SPEC.md, plus a camera per variant: an empty CamPos (location + keyed "fov") and an empty
     CamLook (location), both in the sequence frame (docs/m11/HATCH_DATA_SCHEMA.md);
  3. saves art/blender/hac_hatch_motion_v3.blend and exports art/export/hatch_motion_v3.json (tracks, markers, hold,
     capability fields, camera);
  4. checks that the 5-stud player box (7 studs in front of the cradle) never blocks the building from the camera, and
     renders evidence/2026-11-16/m11/B03_<variant>_sheet.png (16 frames from the camera, blended in / out from an assumed
     player view) and B03_<variant>_campath.png (top-down camera path).

Axes: Roblox sequence frame (x, y, z) <-> Blender (x, -z, y); rotations euler 'YZX' with blender (rx, -rz, ry).
"""
import bpy, os, sys, json, math, copy, importlib.util
from mathutils import Vector

ROOT = r"D:\Vault\Roblox\Hatch a City Dev"
BLEND_PATH = os.path.join(ROOT, "art", "blender", "hac_hatch_motion_v3.blend")
JSON_PATH = os.path.join(ROOT, "art", "export", "hatch_motion_v3.json")
V2_JSON = os.path.join(ROOT, "art", "export", "hatch_motion_v2.json")
EVID = os.path.join(ROOT, "evidence", "2026-11-16", "m11")
CONVERTER = next(p for p in (os.path.join(ROOT, "docs", "m11", "work_B03", "tools", "motion_to_luau.py"),
                             os.path.join(ROOT, "tools", "motion_to_luau.py")) if os.path.exists(p))
FPS = 100

spec = importlib.util.spec_from_file_location("motion_to_luau", CONVERTER)
mtl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mtl)

MARKERS = mtl.MARKERS
PIECES = mtl.PIECE_ORDER
EASE_TO_BL = {
    "linear": ("LINEAR", "AUTO"), "constant": ("CONSTANT", "AUTO"),
    "sine_in": ("SINE", "EASE_IN"), "sine_out": ("SINE", "EASE_OUT"), "sine_inout": ("SINE", "EASE_IN_OUT"),
    "quad_in": ("QUAD", "EASE_IN"), "quad_out": ("QUAD", "EASE_OUT"), "quad_inout": ("QUAD", "EASE_IN_OUT"),
    "cubic_out": ("CUBIC", "EASE_OUT"), "back_out": ("BACK", "EASE_OUT"),
}
BL_TO_EASE = {v: k for k, v in EASE_TO_BL.items()}

with open(V2_JSON, encoding="utf-8") as fh:
    V2 = json.load(fh)
RARE_OLD = copy.deepcopy(V2["variants"]["rare"])
DER = mtl.derive(copy.deepcopy(V2))          # no v3: just the derived common (the shared prefix) and friends
COMMON = DER["variants"]["common"]
C3 = COMMON["markers"]["crack3"]
PIVOT = {n: tuple(DER["pieces"][n]["pivot"]) for n in PIECES}
REST = PIVOT["Cradle"]
ONE = (1, 1, 1)
PLAYER_VIEW = {"pos": [0, 8, -19], "look": [0, 2, 0], "fov": 70}   # ASSUMED default camera (A31: 12.5 behind the head)
PLAYER_BOX = ((-1.0, -0.4, -7.6), (1.0, 4.6, -6.4))                  # 2 x 5 x 1.2 studs, 7 studs in front of the nest


def key(t, pos=(0, 0, 0), rot=(0, 0, 0), scale=ONE, fade=0, ease="sine_inout"):
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    return {"t": round(t, 4), "pos": [round(x, 4) for x in pos], "rotDeg": [round(x, 3) for x in rot],
            "scale": [round(x, 4) for x in scale], "fade": fade, "ease": ease}


def prefix(piece):
    keys = [copy.deepcopy(k) for k in COMMON["tracks"][piece] if k["t"] <= C3 + 1e-9]
    return keys


def ride(egg_key, local, rot=None, fade=0, ease=None):
    """a piece rigidly riding the egg: pivot offset `local` (egg space) through the egg's scale and rotation"""
    s, e = egg_key["scale"], egg_key["pos"]
    R = mtl.rot_m(egg_key["rotDeg"])
    w = mtl.apply(R, [local[i] * s[i] for i in range(3)])
    return key(egg_key["t"], [e[i] + w[i] for i in range(3)], rot if rot is not None else egg_key["rotDeg"], s, fade,
               ease or egg_key["ease"])


def egg_at(egg, t):
    p, r, s, f = mtl.sample(egg, t)
    return {"t": t, "pos": p, "rotDeg": r, "scale": s, "fade": f, "ease": "linear"}


def pchip(ts, ys, t):
    """monotone cubic (Fritsch-Carlson), zero end tangents: no overshoot, holds stay flat"""
    n = len(ts)
    if t <= ts[0]:
        return ys[0]
    if t >= ts[-1]:
        return ys[-1]
    h = [ts[i + 1] - ts[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    k = max(i for i in range(n - 1) if ts[i] <= t)
    u = (t - ts[k]) / h[k]
    h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
    return h00 * ys[k] + h10 * h[k] * m[k] + h01 * ys[k + 1] + h11 * h[k] * m[k + 1]


def camera_track(ctrl, t_end):
    """ctrl rows (t, azimuth deg from -Z toward +X, horizontal radius, height, look height, fov): an orbit about the
    nest's vertical axis, interpolated monotonically and keyed every 0.1 s (plus every control time), linear segments"""
    cols = list(zip(*ctrl))
    ts = list(cols[0])
    times = sorted(set([round(ts[0] + 0.1 * i, 4) for i in range(int((t_end - ts[0]) / 0.1 + 1e-6) + 1)] + ts))
    out = []
    for t in times:
        th, r, h, ly, fov = (pchip(ts, list(cols[i]), t) for i in range(1, 6))
        a = math.radians(th)
        out.append({"t": round(t, 4), "pos": [round(r * math.sin(a), 3), round(h, 3), round(-r * math.cos(a), 3)],
                    "look": [0, round(ly, 3), 0], "fov": round(fov, 2), "ease": "linear"})
    return out


# ---------------------------------------------------------------------------------------------------------------------
# MYTHIC "false start": markers, capability fields, tracks
MY = {"wake": 0, "squash": 0.12, "crack1": 0.25, "crack2": 0.42, "crack3": 0.6, "charge": 0.6,
      "pop": 2.45, "rise": 2.47, "land": 4.60, "card": 5.40, "end": 5.85}
MY_CAPS = {
    "charge": {"cue": "hatch_buildup_mythic", "shells": True, "shards": True},
    "falsePop": {"open": 1.60, "slam": 1.825},
    "silhouette": {"reveal": 3.45, "clear": 0.30},
    "present": {"maxHeight": 10},
    "takeover": {"t0": 0.60, "blendIn": 0.4, "t1": 4.60, "blendOut": 0.6},
    "windows": {"kind": "wave", "t0": 3.45, "t1": 4.30, "t2": 5.25},
    "traces": {"t0": 2.45, "t1": 3.45, "count": 2},
    "beats": {"knock1": 0.95, "knock2": 1.30, "step2": 2.95},
}
# the charge: t, egg roll (deg, about z), egg scale, egg y, lid opening (deg about the back hinge), ease
MY_CHARGE = [
    (0.72, -4, ONE, 0, 0, "sine_inout"),
    (0.84, 5, ONE, 0, 0, "sine_inout"),                    # takeover (a wobble extreme, as A31)
    (0.95, -6, ONE, 0, 6, "sine_inout"),                   # knock 1
    (1.05, 7, ONE, 0, 3, "sine_inout"),
    (1.14, -8, ONE, 0, 3, "sine_inout"),
    (1.22, 9, ONE, 0, 3, "sine_inout"),
    (1.30, -10, ONE, 0, 10, "sine_inout"),                 # knock 2
    (1.38, 10, ONE, 0, 8, "sine_inout"),
    (1.45, -11, ONE, 0, 8, "sine_inout"),
    (1.52, 11, ONE, 0, 8, "sine_inout"),
    (1.58, 0, (1.08, 0.88, 1.08), 0, 8, "quad_out"),       # anticipation squash
    (1.60, 0, (0.95, 1.1, 0.95), 0.12, 8, "quad_out"),     # FALSE POP: stretch, the lid bursts open
    (1.68, 0, (0.98, 1.04, 0.98), 0.05, 40, "sine_inout"),  # lid at ~40 deg, shards hang
    (1.78, 0, (1, 1.02, 1), 0.03, 38, "quad_in"),
    (1.825, 0, (1.12, 0.82, 1.12), 0, 0, "quad_out"),      # SLAM: lid shut, egg squashes
    (1.88, 0, ONE, 0, 0, "constant"),                      # dead still to the real pop
]


def mythic():
    m = MY
    P = m["pop"]
    egg = prefix("Egg")
    egg[-1]["ease"] = "sine_inout"
    charge = [key(t, (0, y, 0), (0, 0, roll), s, 0, e) for t, roll, s, y, lid, e in MY_CHARGE]
    egg += charge
    pop_egg = key(P, (0, 0.12, 0), (0, 0, 0), (0.953, 1.1, 0.953), 0, "quad_out")
    egg += [pop_egg, key(P + 0.2, (0, 0.6, 0), (0, 0, 0), 1.3, 1, "constant")]
    lid = {t: d for t, roll, s, y, d, e in MY_CHARGE}
    riding = [k for k in charge if k["t"] >= 0.84 - 1e-9]
    T = {}
    T["Egg"] = egg
    T["ShellTop"] = prefix("ShellTop") + [dict(mtl.lid_on_egg(k, lid[k["t"]]), t=k["t"]) for k in riding] + [
        dict(mtl.lid_on_egg(pop_egg, 0), ease="quad_out"),
        key(P + 0.18, (0, 2.75, 0.75), (-75, 0, 0), ONE, 0, "sine_inout"),
        key(P + 0.40, (0, 2.5, 1.5), (-125, 0, 6), ONE, 0.3, "quad_in"),
        key(P + 0.62, (0, 1.3, 2.3), (-160, 0, 10), ONE, 1, "constant"),
    ]
    dt = P - 1.15
    after = lambda p: [k for k in mtl.shift_keys(RARE_OLD["tracks"][p], dt) if k["t"] >= P - 1e-9]
    T["ShellBottom"] = prefix("ShellBottom") + [dict(copy.deepcopy(k), fade=0) for k in riding] + after("ShellBottom")
    # shards: hidden in the egg until the false pop; jump out and hang; drop back into their seats on the slam and stay
    # there (shown, riding the still egg: no off / on flicker) until the real pop throws them
    for i, name in enumerate(("Shard1", "Shard2", "Shard3")):
        px, py, pz = PIVOT[name]
        e160 = [k for k in charge if abs(k["t"] - 1.60) < 1e-9][0]
        e1825 = [k for k in charge if abs(k["t"] - 1.825) < 1e-9][0]
        spin = [(25, 0, -30), (-20, 0, 35), (30, 0, 20)][i]
        T[name] = prefix(name) + [
            ride(e160, (px, py, pz), (0, 0, 0), 0, "quad_out"),
            key(1.70, (px * 1.55, py + 1.0, pz * 1.55), spin, ONE, 0, "sine_inout"),
            key(1.78, (px * 1.6, py + 1.08, pz * 1.6), [a * 1.2 for a in spin], ONE, 0, "quad_in"),
            ride(e1825, (px, py, pz), (0, 0, 0), 0, "quad_out"),
            key(1.88, (px, py, pz), (0, 0, 0), ONE, 0, "constant"),
        ] + after(name)
    T["Cradle"] = prefix("Cradle") + [
        key(1.80, REST, ease="quad_out"),
        key(1.86, REST, scale=(1.04, 0.93, 1.04)),          # the slam
        key(1.98, REST),
        key(P, REST),
        key(P + 0.08, REST, scale=(1.04, 0.93, 1.04)),
        key(P + 0.18, REST),
        key(m["land"], REST, ease="quad_out"),
        key(m["land"] + 0.07, REST, scale=(1.08, 0.86, 1.08)),   # heavy land
        key(m["land"] + 0.20, REST, scale=(0.98, 1.03, 0.98)),
        key(m["land"] + 0.30, REST, ease="constant"),
    ]
    S = 0.55
    land, card, end = m["land"], m["card"], m["end"]
    T["Building"] = copy.deepcopy(mtl.BUILDING_HIDDEN) + [
        key(P, (0, 0.3, 0), scale=0.2, ease="quad_out"),                        # silhouette appears
        key(2.80, (0, 1.3, 0), scale=0.40, ease="sine_inout"),                  # step 1 (half height)
        key(2.88, (0, 1.32, 0), scale=(0.42, 0.37, 0.42), ease="sine_inout"),   # the beat
        key(2.95, (0, 1.3, 0), scale=(0.40, 0.41, 0.40), ease="quad_out"),
        key(3.45, (0, 2.6, 0), scale=S, ease="sine_inout"),                     # step 2: full presentation
        key(3.95, (0, 2.7, 0), (0, 25, 0), S, ease="sine_inout"),               # slow turn
        key(4.35, (0, 2.7, 0), (0, 0, 0), S, ease="quad_in"),                   # drops
        key(land, (0, 0, 0), scale=(0.68, 0.40, 0.68), ease="quad_out"),        # heavy land squash
        key(land + 0.12, scale=(0.5, 0.62, 0.5)),
        key(land + 0.24, scale=(0.57, 0.53, 0.57)),
        key(land + 0.34, scale=S, ease="linear"),
        key(card + 0.2, scale=S, ease="linear"),
        key(end, scale=S, fade=1, ease="constant"),
    ]
    cam = camera_track([
        # t     azim  radius height lookY fov
        (0.60, 0.0, 19.0, 8.0, 2.0, 70),     # = the assumed player view (the blend starts from the real one)
        (1.15, 22.0, 14.0, 6.0, 1.95, 67),   # swings off the player's line ...
        (1.55, 38.0, 10.0, 5.2, 1.9, 64),    # ... into a push-in on the cradle, the player out of frame
        (1.80, 39.0, 9.7, 5.0, 1.9, 63),     # still creeping
        (1.86, 39.0, 9.7, 4.7, 1.78, 63),    # small dip on the slam
        (2.05, 39.0, 9.65, 4.85, 1.85, 63),
        (2.45, 39.0, 9.6, 4.85, 1.85, 63),   # holds through the silent beat
        (3.45, 66.0, 17.0, 8.0, 5.0, 64),    # pull back and up, orbiting, while the building rises
        (4.60, 90.0, 17.5, 7.2, 4.2, 64),    # the orbit finishes in the hold, side-on, still on the porch side
        (5.20, 86.0, 16.0, 6.5, 3.0, 66),    # (z <= 0: never over the plot behind the cradle); hand back from 4.60
    ], MY_CAPS["takeover"]["t1"] + MY_CAPS["takeover"]["blendOut"])
    return T, cam


# ---------------------------------------------------------------------------------------------------------------------
# CELESTIAL "descends from the sky"
CE = {"wake": 0, "squash": 0.12, "crack1": 0.25, "crack2": 0.42, "crack3": 0.6, "charge": 0.6,
      "pop": 3.00, "rise": 3.02, "land": 4.21, "card": 6.00, "end": 6.45}
CE_CAPS = {
    "charge": {"cue": "hatch_buildup_celestial", "shells": True, "shards": True},
    "aloft": True,
    "silhouette": {"reveal": 3.20, "clear": 0.50},
    "present": {"maxHeight": 12},
    "takeover": {"t0": 0.60, "blendIn": 0.4, "t1": 5.00, "blendOut": 0.8},
    "screen": {"dusk": {"t0": 3.20, "t1": 3.70, "t2": 5.00, "t3": 5.80, "brightness": -0.12, "contrast": 0.05,
                        "saturation": -0.25, "tint": [0.82, 0.88, 1.0]}},
    "windows": {"kind": "flare", "t": 4.21, "ramp": 0.2, "hold": 0.59, "fade": 0.8},
    "constellation": {"stars": [1.80, 2.05, 2.30, 2.55, 2.80], "pose": 3.00, "scatter": 3.00},
    "star": {"t": 4.21, "linger": 10},
    "beats": {"sting": 2.60, "descend": 3.40},   # touchdown = the land marker (4.21)
}
HANG_Y = 2.5
ORBIT_R, ORBIT_TILT, ORBIT_W = 2.2, 20.0, 450.0   # studs, degrees about x (front up), degrees per second
DETACH, OUT, POPC = 1.00, 1.35, 3.00


def celestial():
    m = CE
    P = m["pop"]
    egg = prefix("Egg")
    egg[-1]["ease"] = "sine_inout"
    egg += [
        key(0.70, scale=(1.08, 0.88, 1.08), ease="quad_out"),                       # crouch
        key(0.80, (0, 0.6, 0), scale=(0.93, 1.12, 0.93), ease="quad_out"),         # lift-off stretch: takeover
        key(1.15, (0, HANG_Y + 0.25, 0), (0, 12, 0), ONE, ease="sine_inout"),       # overshoot
        key(1.40, (0, HANG_Y, 0), (0, 24, 0), ONE, ease="linear"),                  # hangs, turning slowly
        key(2.80, (0, HANG_Y, 0), (0, 80, 0), ONE, ease="quad_in"),
        key(P, (0, HANG_Y, 0), (0, 90, 0), (1.08, 1.08, 1.08), ease="quad_out"),  # swells: POP ALOFT
        key(P + 0.2, (0, HANG_Y + 0.3, 0), (0, 96, 0), 1.4, fade=1, ease="constant"),
    ]
    T = {"Egg": egg}
    riding = [k for k in egg if 0.80 - 1e-9 <= k["t"] <= P + 1e-9]
    T["ShellBottom"] = prefix("ShellBottom") + [dict(copy.deepcopy(k), fade=0) for k in riding] + [
        key(P + 0.25, (0, HANG_Y - 0.9, 0), (0, 96, 0), (1.35, 0.6, 1.35), 1, "constant")]
    T["ShellTop"] = prefix("ShellTop") + [ride(k, PIVOT["ShellTop"]) for k in riding] + [
        key(P + 0.25, (0, HANG_Y + 1.9 + 1.5, 0.4), (-40, 100, 0), 1.3, 1, "constant")]
    # shards: appear in their seats at the takeover, detach at 1.00, spiral out to a tilted orbit by 1.35 and circle the
    # egg (450 deg/s: > 2 full turns at full radius) until the pop scatters them outward
    tilt = mtl.mat_x(ORBIT_TILT)
    for i, name in enumerate(("Shard1", "Shard2", "Shard3")):
        piv = PIVOT[name]
        keys = prefix(name)
        keys.append(ride(egg_at(egg, 0.80), piv, None, 0, "linear"))
        seat0 = ride(egg_at(egg, DETACH), piv)["pos"]
        c0 = egg_at(egg, DETACH)["pos"]
        off = [seat0[0] - c0[0], seat0[1] - c0[1] - 1.6, seat0[2] - c0[2]]          # relative to the egg centre
        a_s, r_s, h_s = math.atan2(off[2], off[0]), math.hypot(off[0], off[2]), off[1]
        a = a_s
        t = DETACH
        last = None
        while t <= P + 1e-9:
            u = min(max((t - DETACH) / (OUT - DETACH), 0), 1)
            u = u * u * (3 - 2 * u)
            r = r_s + (ORBIT_R - r_s) * u
            ce = egg_at(egg, t)["pos"]
            local = [r * math.cos(a), h_s * (1 - u), r * math.sin(a)]
            tl = mtl.apply(mtl.mat_x(ORBIT_TILT * u), local)
            p = [ce[0] + tl[0], ce[1] + 1.6 + tl[1], ce[2] + tl[2]]
            dt_ = t - DETACH
            keys.append(key(t, p, (300 * dt_, 200 * dt_, 0), ONE, 0, "quad_out" if abs(t - P) < 1e-9 else "linear"))
            last = (p, ce)
            step = 0.05
            a += math.radians(ORBIT_W) * step * (0.35 + 0.65 * u)    # spins up while spiralling out
            t = round(t + step, 4)
        p, ce = last
        cc = [ce[0], ce[1] + 1.6, ce[2]]
        far = [cc[j] + (p[j] - cc[j]) * 2.6 for j in range(3)]
        keys.append(key(P + 0.30, far, (300 * 2.3, 200 * 2.3, 0), ONE, 1, "constant"))
        T[name] = keys
    T["Cradle"] = prefix("Cradle") + [
        key(0.66, REST, ease="quad_out"),
        key(0.74, REST, scale=(1.04, 0.93, 1.04)),      # the egg pushes off
        key(0.86, REST),
        key(4.12, REST, ease="quad_out"),
        key(m["land"] + 0.04, REST, scale=(1.03, 0.94, 1.03)),   # soft touchdown
        key(m["land"] + 0.18, REST, ease="constant"),
    ]
    S = 0.55
    land, card, end = m["land"], m["card"], m["end"]
    T["Building"] = copy.deepcopy(mtl.BUILDING_HIDDEN) + [
        key(P, (0, 9.0, 0), scale=0.22, ease="quad_out"),                     # appears inside the constellation
        key(P + 0.12, (0, 9.0, 0), scale=0.25, ease="sine_inout"),
        key(3.40, (0, 8.9, 0), (0, -45, 0), 0.25, ease="sine_inout"),        # descent: slow turn back to the front
        key(land, (0, 0, 0), (0, 0, 0), (0.60, 0.50, 0.60), ease="sine_inout"),  # soft touchdown
        key(land + 0.12, scale=(0.53, 0.57, 0.53)),
        key(land + 0.24, scale=S),
        key(4.80, (0, 0, 0), (0, 12, 0), S),                                  # presentation in the nest: slow turn
        key(5.40, scale=S, ease="linear"),
        key(card + 0.2, scale=S, ease="linear"),
        key(end, scale=S, fade=1, ease="constant"),
    ]
    cam = camera_track([
        (0.60, 0.0, 19.0, 8.0, 2.0, 70),     # = the assumed player view
        (1.20, 25.0, 18.0, 4.5, 4.5, 70),    # swings off the player's line, pulls back ...
        (1.80, 38.0, 17.5, 2.4, 7.5, 70),    # ... drops low and tilts up to the sky over the cradle
        (3.00, 40.0, 17.0, 1.9, 10.5, 72),   # looking up through the constellation (9 - 14 studs)
        (3.40, 41.0, 16.5, 2.0, 10.0, 72),
        (4.21, 52.0, 15.5, 1.8, 5.8, 68),    # follows the building down to a low hero angle
        (5.00, 56.0, 15.5, 2.0, 5.8, 67),    # settles; hand back from here
        (5.80, 58.0, 15.5, 2.4, 5.5, 67),
    ], CE_CAPS["takeover"]["t1"] + CE_CAPS["takeover"]["blendOut"])
    return T, cam


# ---------------------------------------------------------------------------------------------------------------------
# Blender side (as v2)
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


def bl_to_rbx_scale(b):
    return [b[0], b[2], b[1]]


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


def set_eases(act, keys):
    fcs = channelbag_fcurves(act)
    assert fcs, "no fcurves for " + act.name
    for fc in fcs:
        assert len(fc.keyframe_points) == len(keys), (act.name, fc.data_path, len(fc.keyframe_points), len(keys))
        for kp, k in zip(fc.keyframe_points, keys):
            kp.interpolation, kp.easing = EASE_TO_BL[k["ease"]]
            if kp.interpolation == "BACK":
                kp.back = 1.70158
        fc.update()


def new_action(ob, name):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    if ob.animation_data is None:
        ob.animation_data_create()
    ob.animation_data.action = act
    return act


def author_piece(ob, variant, keys, markers):
    act = new_action(ob, f"{variant}.{ob.name}")
    for k in keys:
        f = k["t"] * FPS
        ob.location = rbx_to_bl_pos(k["pos"])
        ob.rotation_euler = rbx_to_bl_rot(k["rotDeg"])
        ob.scale = rbx_to_bl_scale(k["scale"])
        ob["fade"] = float(k["fade"])
        for path in ("location", "rotation_euler", "scale", '["fade"]'):
            ob.keyframe_insert(data_path=path, frame=f)
    set_eases(act, keys)
    for mname in MARKERS:
        act.pose_markers.new(mname).frame = int(round(markers[mname] * FPS))
    return act


def author_camera(cpos, clook, variant, cam):
    a1 = new_action(cpos, f"{variant}.CamPos")
    a2 = new_action(clook, f"{variant}.CamLook")
    for k in cam:
        f = k["t"] * FPS
        cpos.location = rbx_to_bl_pos(k["pos"])
        cpos["fov"] = float(k["fov"])
        clook.location = rbx_to_bl_pos(k["look"])
        cpos.keyframe_insert(data_path="location", frame=f)
        cpos.keyframe_insert(data_path='["fov"]', frame=f)
        clook.keyframe_insert(data_path="location", frame=f)
    set_eases(a1, cam)
    set_eases(a2, cam)


def assign(objects, variant):
    for name, ob in objects.items():
        act = bpy.data.actions.get(f"{variant}.{name}")
        if act and ob.animation_data:
            ob.animation_data.action = act
            try:
                ob.animation_data.action_slot = act.slots[0]
            except Exception:
                pass


def read_keys(act, paths):
    fcs = {(fc.data_path, fc.array_index): fc for fc in channelbag_fcurves(act)}
    chans = [fcs[p] for p in paths]
    n = len(chans[0].keyframe_points)
    rows = []
    for j in range(n):
        frame = chans[0].keyframe_points[j].co[0]
        kp = chans[0].keyframe_points[j]
        ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
        for fc in chans:
            assert abs(fc.keyframe_points[j].co[0] - frame) < 1e-4, (act.name, fc.data_path)
            k2 = fc.keyframe_points[j]
            assert BL_TO_EASE[(k2.interpolation, k2.easing)] == ease, (act.name, fc.data_path, j)
        rows.append((frame, [fc.keyframe_points[j].co[1] for fc in chans], ease))
    return chans, rows


PIECE_PATHS = [("location", i) for i in range(3)] + [("rotation_euler", i) for i in range(3)] + \
              [("scale", i) for i in range(3)] + [('["fade"]', 0)]
LOC = [("location", i) for i in range(3)]


def export_variant(variant, markers, caps, authored, cam):
    tracks, worst = {}, 0.0
    for name in PIECES:
        chans, rows = read_keys(bpy.data.actions[f"{variant}.{name}"], PIECE_PATHS)
        keys = []
        for frame, v, ease in rows:
            keys.append({"t": round(frame / FPS, 4),
                         "pos": [round(x, 4) + 0.0 for x in bl_to_rbx_pos(v[0:3])],
                         "rotDeg": [round(x, 3) + 0.0 for x in bl_to_rbx_rot(v[3:6])],
                         "scale": [round(x, 4) + 0.0 for x in bl_to_rbx_scale(v[6:9])],
                         "fade": round(v[9], 4) + 0.0, "ease": ease})
        # read-back == authored
        assert len(keys) == len(authored[name]), (variant, name)
        for a, b in zip(keys, authored[name]):
            assert abs(a["t"] - b["t"]) < 1e-4 and a["ease"] == b["ease"], (variant, name, a["t"], b["t"])
            for f in ("pos", "rotDeg", "scale"):
                assert all(abs(x - y) < 2e-3 for x, y in zip(a[f], b[f])), (variant, name, a["t"], f, a[f], b[f])
            assert abs(a["fade"] - b["fade"]) < 1e-4
        # the exported keys against Blender's own evaluation (incl. easing)
        f = 0.0
        while f <= keys[-1]["t"] * FPS + 10:
            t = f / FPS
            bl = [fc.evaluate(f) for fc in chans]
            p, r, s, fd = mtl.sample(keys, t)
            rp, rr, rs = bl_to_rbx_pos(bl[0:3]), bl_to_rbx_rot(bl[3:6]), bl_to_rbx_scale(bl[6:9])
            for i in range(3):
                worst = max(worst, abs(p[i] - rp[i]), abs(r[i] - rr[i]) / 100.0, abs(s[i] - rs[i]))
            worst = max(worst, abs(fd - bl[9]))
            f += 0.5
        # the shared prefix: exactly common's keys (identical by construction)
        pre = [k for k in COMMON["tracks"][name] if k["t"] <= C3 + 1e-9]
        for i, k in enumerate(pre):
            got = keys[i]
            assert abs(got["t"] - k["t"]) < 1e-4 and all(abs(x - y) < 1e-3 for f2 in ("pos", "rotDeg", "scale")
                                                         for x, y in zip(got[f2], k[f2])), (variant, name, k["t"])
            keys[i] = copy.deepcopy(k) if i < len(pre) - 1 else dict(copy.deepcopy(k), ease=got["ease"])
        tracks[name] = keys
    # camera
    chans_p, rows_p = read_keys(bpy.data.actions[f"{variant}.CamPos"], LOC + [('["fov"]', 0)])
    chans_l, rows_l = read_keys(bpy.data.actions[f"{variant}.CamLook"], LOC)
    camera = []
    for (fr, vp, e), (fr2, vl, e2) in zip(rows_p, rows_l):
        assert abs(fr - fr2) < 1e-4 and e == e2
        camera.append({"t": round(fr / FPS, 4), "pos": [round(x, 3) + 0.0 for x in bl_to_rbx_pos(vp[0:3])],
                       "look": [round(x, 3) + 0.0 for x in bl_to_rbx_pos(vl)], "fov": round(vp[3], 2) + 0.0, "ease": e})
    for a, b in zip(camera, cam):
        assert abs(a["t"] - b["t"]) < 1e-4 and all(abs(x - y) < 2e-3 for x, y in zip(a["pos"] + a["look"] + [a["fov"]],
                                                                                    b["pos"] + b["look"] + [b["fov"]]))
    f = camera[0]["t"] * FPS
    while f <= camera[-1]["t"] * FPS:
        p, l, fov = mtl.ease_cam(camera, f / FPS)
        bp = bl_to_rbx_pos([fc.evaluate(f) for fc in chans_p[0:3]])
        bl_ = bl_to_rbx_pos([fc.evaluate(f) for fc in chans_l])
        worst = max(worst, max(abs(p[i] - bp[i]) for i in range(3)), max(abs(l[i] - bl_[i]) for i in range(3)),
                    abs(fov - chans_p[3].evaluate(f)) / 100.0)
        f += 0.5
    mk = {pm.name: round(pm.frame / FPS, 4) for pm in bpy.data.actions[f"{variant}.Egg"].pose_markers}
    assert mk == {k: round(v, 4) for k, v in markers.items()}, (mk, markers)
    out = {"duration": mk["end"], "markers": {k: mk[k] for k in MARKERS}, "hold": copy.deepcopy(COMMON["hold"])}
    out.update(copy.deepcopy(caps))
    out["tracks"] = tracks
    out["camera"] = camera
    return out, worst


# ---------------------------------------------------------------------------------------------------------------------
# proxy scene
def mesh_obj(name, verts, faces, color, sc, parent=None):
    me = bpy.data.meshes.new(name + "_mesh")
    me.from_pydata([rbx_to_bl_pos(v) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    ob.color = color
    if parent:
        ob.parent = parent
    return ob


def box(c, s):
    vs = [(c[0] + dx * s[0] / 2, c[1] + dy * s[1] / 2, c[2] + dz * s[2] / 2) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return vs, fs


def ellipsoid(c, r, y_lo=None, y_hi=None, seg=20, rings=12):
    """an ellipsoid in Roblox coords, optionally cut to y in [y_lo, y_hi] (capped with a flat face)"""
    vs, fs = [], []
    rows = []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        y = c[1] - r[1] * math.cos(phi)
        y = min(max(y, y_lo if y_lo is not None else -1e9), y_hi if y_hi is not None else 1e9)
        rr = math.sqrt(max(0.0, 1 - ((y - c[1]) / r[1]) ** 2))
        row = []
        for j in range(seg):
            a = 2 * math.pi * j / seg
            row.append(len(vs))
            vs.append((c[0] + r[0] * rr * math.cos(a), y, c[2] + r[2] * rr * math.sin(a)))
        rows.append(row)
    for i in range(rings):
        for j in range(seg):
            fs.append((rows[i][j], rows[i][(j + 1) % seg], rows[i + 1][(j + 1) % seg], rows[i + 1][j]))
    fs.append(tuple(rows[0][::-1]))
    fs.append(tuple(rows[-1]))
    return vs, fs


def house(H):
    """house-shaped building at display scale: at absolute scale 0.55 it is H * 0.55 tall (pivot = bottom centre)"""
    W = 0.6 * H
    hb = 0.62 * H
    vs, fs = box((0, hb / 2, 0), (W, hb, W))
    n = len(vs)
    vs += [(-W / 2 - 0.05 * W, hb, -W / 2 - 0.05 * W), (W / 2 + 0.05 * W, hb, -W / 2 - 0.05 * W),
           (W / 2 + 0.05 * W, hb, W / 2 + 0.05 * W), (-W / 2 - 0.05 * W, hb, W / 2 + 0.05 * W),
           (-W / 2 - 0.05 * W, H, 0), (W / 2 + 0.05 * W, H, 0)]
    fs += [(n, n + 1, n + 5, n + 4), (n + 2, n + 3, n + 4, n + 5), (n, n + 4, n + 3), (n + 1, n + 2, n + 5),
           (n, n + 3, n + 2, n + 1)]
    return vs, fs, W, hb


def build_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "hatch_motion_v3"
    sc.render.fps, sc.render.fps_base = FPS, 1.0
    sc.frame_start, sc.frame_end = 0, int(CE["end"] * FPS)
    sc.unit_settings.system, sc.unit_settings.scale_length = "METRIC", 1.0
    O = {}

    def piece(name, verts, faces, color):
        piv = PIVOT[name]
        ob = mesh_obj(name, [(v[0] - piv[0], v[1] - piv[1], v[2] - piv[2]) for v in verts], faces, color, sc)
        ob.rotation_mode = "YZX"
        ob.location = rbx_to_bl_pos(piv)
        ob["fade"] = 0.0
        O[name] = ob

    v, f = ellipsoid((0, -0.1, 0), (2.4, 0.5, 2.4), y_lo=-0.4)
    piece("Cradle", v, f, (0.62, 0.45, 0.25, 1))
    v, f = ellipsoid((0, 1.6, 0), (1.3, 1.6, 1.3))
    piece("Egg", v, f, (0.98, 0.93, 0.80, 1))
    v, f = ellipsoid((0, 1.6, 0), (1.31, 1.61, 1.31), y_hi=1.9)
    piece("ShellBottom", v, f, (0.95, 0.82, 0.55, 1))
    v, f = ellipsoid((0, 1.6, 0), (1.31, 1.61, 1.31), y_lo=1.9)
    piece("ShellTop", v, f, (0.95, 0.60, 0.42, 1))
    for n in ("Shard1", "Shard2", "Shard3"):
        v, f = box(PIVOT[n], (0.55, 0.45, 0.45))
        piece(n, v, f, (0.98, 0.45, 0.30, 1))
    O["Building"] = None   # built per variant (its size depends on present.maxHeight)
    g = mesh_obj("Ground", [(-40, -0.4, -40), (40, -0.4, -40), (40, -0.4, 40), (-40, -0.4, 40)], [(0, 1, 2, 3)],
                 (0.62, 0.72, 0.58, 1), sc)
    lo, hi = PLAYER_BOX
    v, f = box([(lo[i] + hi[i]) / 2 for i in range(3)], [hi[i] - lo[i] for i in range(3)])
    mesh_obj("PlayerBox", v, f, (0.25, 0.27, 0.32, 1), sc)
    cpos = bpy.data.objects.new("CamPos", None)
    clook = bpy.data.objects.new("CamLook", None)
    for e in (cpos, clook):
        sc.collection.objects.link(e)
        e.empty_display_size = 0.5
    cpos["fov"] = 70.0
    return sc, O, cpos, clook


def make_building(sc, variant, H):
    v, f, W, hb = house(H)
    ob = mesh_obj(f"Building_{variant}", v, f, (0.35, 0.55, 0.95, 1), sc)
    ob.rotation_mode = "YZX"
    ob["fade"] = 0.0
    ob.name = "Building"   # the action name uses the piece name
    return ob, W, hb


# ---------------------------------------------------------------------------------------------------------------------
def blend_w(caps, t):
    to = caps["takeover"]
    sm = lambda u: u * u * (3 - 2 * u)
    if t < to["t0"]:
        return 0.0
    if t < to["t0"] + to["blendIn"]:
        return sm((t - to["t0"]) / to["blendIn"])
    if t < to["t1"]:
        return 1.0
    return sm(max(0.0, 1 - (t - to["t1"]) / to["blendOut"]))


def view_at(caps, cam, t):
    """what the player would see: the authored camera blended in / out from the assumed player view"""
    p, l, fov = mtl.ease_cam(cam, min(max(t, cam[0]["t"]), cam[-1]["t"]))
    w = blend_w(caps, t)
    P0 = PLAYER_VIEW
    lerp = lambda a, b: a + (b - a) * w
    return [lerp(P0["pos"][i], p[i]) for i in range(3)], [lerp(P0["look"][i], l[i]) for i in range(3)], lerp(P0["fov"], fov)


def seg_hits_box(a, b, lo, hi):
    t0, t1 = 0.0, 1.0
    for i in range(3):
        d = b[i] - a[i]
        if abs(d) < 1e-9:
            if a[i] < lo[i] or a[i] > hi[i]:
                return False
            continue
        u0, u1 = (lo[i] - a[i]) / d, (hi[i] - a[i]) / d
        if u0 > u1:
            u0, u1 = u1, u0
        t0, t1 = max(t0, u0), min(t1, u1)
        if t0 > t1:
            return False
    return True


W_AUTHORED = 0.75   # the check covers the frames where the authored camera dominates (the blend ends at the player's own view)


def occlusion(sc, bld, data, caps, cam, variant):
    """sample points on the building (bounding box corners, face centres, roof) whenever it is shown; count rays from
    the blended camera that the player box blocks. Also the egg's seam ring before the pop (reported only)."""
    lo, hi = PLAYER_BOX
    blocked = total = egg_blocked = egg_total = 0
    worst = None
    m = data["markers"]
    t = caps["takeover"]["t0"]
    while t <= m["card"] + 1e-9:
        sc.frame_set(int(round(t * FPS)))
        pos, look, fov = view_at(caps, cam, t)
        if float(bld["fade"]) < 0.5 and t >= m["pop"] and blend_w(caps, t) >= W_AUTHORED:
            mw = bld.matrix_world
            for vtx in bld.data.vertices:
                q = bl_to_rbx_pos(list(mw @ vtx.co))
                total += 1
                if seg_hits_box(pos, q, lo, hi):
                    blocked += 1
                    if blocked % 5 == 1:
                        print("   blocked", round(t, 2), [round(x, 2) for x in pos], [round(x, 2) for x in q], round(blend_w(caps, t), 2))
                    worst = worst or (round(t, 2), [round(x, 2) for x in q])
        if t < m["pop"] and blend_w(caps, t) >= W_AUTHORED:
            e = mtl.sample(data["tracks"]["Egg"], t)[0]
            for a in range(0, 360, 45):
                q = [e[0] + 1.3 * math.cos(math.radians(a)), e[1] + 1.6, e[2] + 1.3 * math.sin(math.radians(a))]
                egg_total += 1
                hit = seg_hits_box(pos, q, lo, hi)
                egg_blocked += hit
                if hit and egg_blocked % 10 == 1:
                    print("   egg blocked", round(t, 2), round(blend_w(caps, t), 2))
        t = round(t + 0.02, 4)
    print(f"[v3] {variant}: player box blocks {blocked}/{total} building samples (first {worst}); "
          f"egg samples blocked {egg_blocked}/{egg_total}")
    return blocked, total, egg_blocked, egg_total


# ---------------------------------------------------------------------------------------------------------------------
def setup_render(sc):
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.view_settings.view_transform = "Standard"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "OBJECT"
    sh.show_shadows, sh.show_cavity, sh.show_object_outline = False, False, True
    sh.object_outline_color = (0.12, 0.12, 0.15)
    world = bpy.data.worlds.new("bg")
    world.color = (0.74, 0.84, 0.95)
    sc.world = world
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False
    sc.render.resolution_percentage = 100


def label(sc, cam_ob, size=0.06):
    cu = bpy.data.curves.new("Label", "FONT")
    cu.size = size
    ob = bpy.data.objects.new("Label", cu)
    sc.collection.objects.link(ob)
    ob.parent = cam_ob
    ob.color = (0.05, 0.05, 0.08, 1)
    return ob, cu


def stitch(tiles, cols, rows, w, h, path):
    import numpy as np
    sheet = np.ones((rows * h, cols * w, 4), dtype=np.float32)
    for idx, p in enumerate(tiles):
        img = bpy.data.images.load(p)
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)
        r, c = idx // cols, idx % cols
        y0 = (rows - 1 - r) * h
        sheet[y0:y0 + h, c * w:(c + 1) * w, :] = px
        sheet[y0:y0 + h, c * w:c * w + 2, :3] = 0.2
        sheet[y0:y0 + 2, c * w:(c + 1) * w, :3] = 0.2
        bpy.data.images.remove(img)
        os.remove(p)
    out = bpy.data.images.new("sheet", cols * w, rows * h, alpha=True)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)


def star_points(data, H):
    """the constellation (Fx's job in game; drawn here to frame it): front base corners, eaves, roof peak of the
    building at its pop pose"""
    p, r, s, f = mtl.sample(data["tracks"]["Building"], data["constellation"]["pose"] + 1e-4)
    W, hb = 0.6 * H, 0.62 * H
    pts = [(-W / 2, 0, -W / 2), (W / 2, 0, -W / 2), (-W / 2, hb, -W / 2), (W / 2, hb, -W / 2), (0, H, -W / 2)]
    R = mtl.rot_m(r)
    return [[p[i] + mtl.apply(R, [q[0] * s[0], q[1] * s[1], q[2] * s[2]])[i] for i in range(3)] for q in pts]


def render_sheet(sc, O, variant, data, caps, cam, H, shots):
    w, h = 480, 270
    sc.render.resolution_x, sc.render.resolution_y = w, h
    cd = bpy.data.cameras.new("SheetCam")
    cd.sensor_fit = "VERTICAL"
    cd.clip_start, cd.clip_end = 0.1, 400
    co = bpy.data.objects.new("SheetCam", cd)
    sc.collection.objects.link(co)
    sc.camera = co
    lab, cu = label(sc, co)
    lab.location = (-0.8, 0.40, -1.0)
    stars = []
    if data.get("constellation"):
        for i, q in enumerate(star_points(data, H)):
            v, f = ellipsoid(q, (0.35, 0.35, 0.35), seg=10, rings=6)
            stars.append(mesh_obj(f"Star{i}", v, f, (1.0, 0.95, 0.55, 1), sc))
    m = data["markers"]
    tmp = os.path.join(EVID, f"_B03_tiles_{variant}")
    os.makedirs(tmp, exist_ok=True)
    tiles = []
    for i, (t, txt) in enumerate(shots):
        sc.frame_set(int(round(t * FPS)))
        pos, look, fov = view_at(caps, cam, t)
        co.location = rbx_to_bl_pos(pos)
        d = Vector(rbx_to_bl_pos(look)) - Vector(co.location)
        co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cd.angle = math.radians(fov)
        th = math.tan(math.radians(fov) / 2)
        lab.location = (-0.96 * th * 16 / 9, 0.86 * th, -1.0)
        cu.size = 0.07 * math.tan(math.radians(fov) / 2)
        split = t < m["pop"] and float(O["ShellTop"]["fade"]) < 1
        for name, ob in O.items():
            hide = float(ob["fade"]) >= 0.5
            if name == "Egg" and (t >= m["pop"] or split):
                hide = True   # the client: shells take over at the pop; the stage mesh hides while a shell shows before it
            ob.hide_render = hide
        for j, s in enumerate(stars):
            s.hide_render = not (data["constellation"]["stars"][j] <= t < data["constellation"]["scatter"])
        wgt = blend_w(caps, t)
        cu.body = f"{variant} {t:.2f}s {txt}  cam w={wgt:.2f} fov {fov:.0f}"
        p = os.path.join(tmp, f"t{i:02d}.png")
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        tiles.append(p)
    stitch(tiles, 4, 4, w, h, os.path.join(EVID, f"B03_{variant}_sheet.png"))
    os.rmdir(tmp)
    for s in stars:
        bpy.data.objects.remove(s)
    bpy.data.objects.remove(lab)
    bpy.data.objects.remove(co)
    for ob in O.values():
        ob.hide_render = False


def poly(sc, name, pts, color, bevel=0.12, closed=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = bevel
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        b = rbx_to_bl_pos(p)
        sp.points[i].co = (b[0], b[1], b[2], 1)
    sp.use_cyclic_u = closed
    ob = bpy.data.objects.new(name, cu)
    ob.color = color
    sc.collection.objects.link(ob)
    return ob


def render_topdown(sc, O, variant, data, caps, cam):
    """top-down plot: the blended camera path (red: blending, orange: authored), look-at points (blue), radius 9 and 26
    circles, the nest, the player box, the building footprint; ticks every 0.5 s with time labels"""
    w = h = 900
    sc.render.resolution_x, sc.render.resolution_y = w, h
    extra = []
    for r, col in ((9, (0.3, 0.6, 0.3, 1)), (26, (0.3, 0.6, 0.3, 1))):
        extra.append(poly(sc, f"R{r}", [(r * math.cos(a / 32 * 2 * math.pi), 0, r * math.sin(a / 32 * 2 * math.pi))
                                         for a in range(32)], col, 0.06, True))
    to = caps["takeover"]
    ts = [round(to["t0"] + 0.02 * i, 4) for i in range(int((to["t1"] + to["blendOut"] - to["t0"]) / 0.02) + 1)]
    path = [view_at(caps, cam, t)[0] for t in ts]
    looks = [view_at(caps, cam, t)[1] for t in ts]
    extra.append(poly(sc, "Path", [(p[0], 5, p[2]) for p in path], (0.9, 0.35, 0.1, 1), 0.14))
    extra.append(poly(sc, "Looks", [(p[0], 5, p[2]) for p in looks], (0.2, 0.3, 0.9, 1), 0.10))
    cd = bpy.data.cameras.new("TopCam")
    cd.type, cd.ortho_scale = "ORTHO", 56
    co = bpy.data.objects.new("TopCam", cd)
    sc.collection.objects.link(co)
    co.location = (6, 7, 60)
    co.rotation_euler = (0, 0, 0)
    sc.camera = co
    for t in [x * 0.5 for x in range(int(to["t0"] * 2) + 1, int((to["t1"] + to["blendOut"]) * 2) + 1)] + [to["t0"]]:
        p = view_at(caps, cam, t)[0]
        v, f = ellipsoid((p[0], 5, p[2]), (0.35, 0.35, 0.35), seg=8, rings=4)
        extra.append(mesh_obj(f"Tick{t}", v, f, (0.1, 0.1, 0.1, 1), sc))
        cu = bpy.data.curves.new(f"T{t}", "FONT")
        cu.body = f"{t:.1f}"
        cu.size = 1.1
        tob = bpy.data.objects.new(f"T{t}", cu)
        tob.location = rbx_to_bl_pos((p[0] + 0.5, 6, p[2] - 0.5))
        tob.color = (0.05, 0.05, 0.05, 1)
        sc.collection.objects.link(tob)
        extra.append(tob)
    cu = bpy.data.curves.new("Title", "FONT")
    cu.body = f"{variant} camera, top down (+Z = away from the player; player box at z -7; circles r 9 / 26)"
    cu.size = 1.2
    tob = bpy.data.objects.new("Title", cu)
    tob.location = rbx_to_bl_pos((-21, 6, -20))
    tob.rotation_euler = (0, 0, 0)
    tob.color = (0.05, 0.05, 0.05, 1)
    sc.collection.objects.link(tob)
    extra.append(tob)
    sc.frame_set(int(round(data["markers"]["card"] * FPS)))
    for name, ob in O.items():
        ob.hide_render = name in ("Egg",) or float(ob["fade"]) >= 0.5
    sc.render.filepath = os.path.join(EVID, f"B03_{variant}_campath.png")
    bpy.ops.render.render(write_still=True)
    for ob in extra:
        bpy.data.objects.remove(ob)
    bpy.data.objects.remove(co)
    for ob in O.values():
        ob.hide_render = False


MY_SHOTS = [(0.60, "charge: blend in"), (0.84, "takeover"), (0.95, "knock 1"), (1.30, "knock 2"), (1.60, "FALSE POP"),
            (1.70, "lid ~40, shards hang"), (1.825, "SLAM"), (2.20, "silent beat"), (2.47, "REAL POP"),
            (2.85, "step 1"), (3.20, "step 2"), (3.45, "presented, traces meet"), (3.95, "turn, orbit"),
            (4.45, "drop"), (4.62, "LAND (hand back)"), (5.30, "card soon")]
CE_SHOTS = [(0.60, "charge: blend in"), (0.82, "lift-off, takeover"), (1.10, "shards detach"), (1.50, "orbit"),
            (1.85, "star 1"), (2.30, "star 3"), (2.80, "star 5"), (2.98, "swell"), (3.05, "POP ALOFT"),
            (3.40, "descent starts"), (3.80, "descending"), (4.21, "TOUCHDOWN"), (4.60, "hero hold"),
            (5.00, "hand back"), (5.40, "blending out"), (5.85, "card soon")]


def main():
    sc, O, cpos, clook = build_scene()
    setup_render(sc)
    data = {"version": 3,
            "source": "art/blender/hac_hatch_motion_v3.blend (generator art/blender/hac_hatch_motion_v3.py)",
            "fps": FPS, "units": "studs",
            "axes": "the sequence frame: origin = the cradle EggAnchor (the nest), +Y up, -Z toward the player's camera at the tap",
            "contract": "docs/m11/HATCH_DATA_SCHEMA.md", "markerNames": MARKERS, "variants": {}}
    report = {}
    prev = None
    for variant, (fn, markers, caps, shots) in {"mythic": (mythic, MY, MY_CAPS, MY_SHOTS),
                                                 "celestial": (celestial, CE, CE_CAPS, CE_SHOTS)}.items():
        tracks, cam = fn()
        H = caps["present"]["maxHeight"] / 0.55
        if O.get("Building"):   # the previous variant's building keeps its action, renamed and hidden
            O["Building"].name = "Building_prev"
            O["Building"].hide_render = True
            O["Building"].name = "Building_" + prev
        prev = variant
        bld, W, hb = make_building(sc, variant, H)
        O["Building"] = bld
        for name in PIECES:
            author_piece(O[name], variant, tracks[name], markers)
        author_camera(cpos, clook, variant, cam)
        out, worst = export_variant(variant, markers, caps, tracks, cam)
        assert worst < 2e-3, (variant, worst)
        print(f"[v3] {variant}: export matches fcurve.evaluate (worst {worst:.6f}), {len(cam)} camera keys")
        data["variants"][variant] = out
        assign(O, variant)
        report[variant] = occlusion(sc, bld, out, caps, out["camera"], variant)
        render_sheet(sc, O, variant, out, caps, out["camera"], H, shots)
        render_topdown(sc, O, variant, out, caps, out["camera"])
    for variant, (b, tot, eb, et) in report.items():
        assert b == 0, f"{variant}: the player box blocks the building in {b}/{tot} samples"
    # orbit check: at least two full turns of every Celestial shard at full radius
    for n in ("Shard1", "Shard2", "Shard3"):
        ks = [k for k in data["variants"]["celestial"]["tracks"][n] if OUT - 1e-9 <= k["t"] <= POPC + 1e-9]
        ang = 0.0
        for a, b in zip(ks, ks[1:]):
            pa = math.atan2(a["pos"][2], a["pos"][0])
            pb = math.atan2(b["pos"][2], b["pos"][0])
            ang += (pb - pa + math.pi) % (2 * math.pi) - math.pi
        print(f"[v3] celestial {n}: {abs(ang) / (2 * math.pi):.2f} turns at full radius")
        assert abs(ang) >= 4 * math.pi - 1e-6
    errs = []
    full = mtl.derive(copy.deepcopy(V2), data)
    errs = mtl.validate(full)
    assert not errs, errs
    os.makedirs(os.path.dirname(JSON_PATH), exist_ok=True)
    with open(JSON_PATH, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, indent=1)
    # timeline: celestial shown, markers on the scene
    assign(O, "celestial")
    for mname in MARKERS:
        sc.timeline_markers.new(mname, frame=int(round(CE[mname] * FPS)))
    sc["hac_variant_shown"] = "celestial"
    sc.frame_set(0)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, compress=True)
    print("[v3] saved", BLEND_PATH)
    print("[v3] json", JSON_PATH)
    print("[v3] converter validation ok (", CONVERTER, ")")


main()
