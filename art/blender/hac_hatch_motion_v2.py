"""Hatch a City - hatch motion v2 (workstream W2).

Run headless:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --python art/blender/hac_hatch_motion_v2.py

What it does (contract: docs/EGG_PASS.md "Motion interface"; details: docs/HATCH_SEQUENCE.md):
  1. builds proxy boxes Cradle, Egg, ShellTop, ShellBottom, Shard1..3, Building at the contract pivots
     (egg 2.6 x 3.2 studs, seam y = 1.9; 1 Blender unit = 1 stud),
  2. authors one action per (variant, piece) for variants common / uncommon / rare / reduced, with Blender-native
     easings (SINE/QUAD/CUBIC/BACK/CONSTANT/LINEAR), a keyed custom property "fade" (0 = shown, 1 = hidden) and
     pose markers wake, squash, crack1, crack2, crack3, pop, rise, land, card, end on every action
     (scene timeline markers show the rare variant, which is also assigned for playback),
  3. saves art/blender/hac_hatch_motion_v2.blend,
  4. exports art/export/hatch_motion_v2.json by READING BACK the fcurves (the .blend is the source of truth),
     converted to Roblox axes relative to the cradle's EggAnchor, and checks every exported curve against
     fcurve.evaluate() at many sample frames,
  5. renders a contact sheet of the rare variant at each marker to
     evidence/2026-11-12/hatch/motion_contact_sheet.png.

Axes: Roblox (x right, y up, z back; -Z = front = toward the viewer) <-> Blender (x, -z_rbx, y_rbx).
  position  rbx (x, y, z)  = blender (x, z, -y)
  rotation  rbx CFrame.Angles(rx, ry, rz) = Rx*Ry*Rz  = blender Rx(rx) * Rz(ry) * Ry(-rz)  -> euler mode 'YZX'
            with blender euler (rx, -rz, ry)
  scale     rbx (sx, sy, sz) = blender (sx, sz, sy)
"""
import bpy, os, json, math

ROOT = r"D:\Vault\Roblox\Hatch a City Dev"
BLEND_PATH = os.path.join(ROOT, "art", "blender", "hac_hatch_motion_v2.blend")
JSON_PATH = os.path.join(ROOT, "art", "export", "hatch_motion_v2.json")
SHEET_DIR = os.path.join(ROOT, "evidence", "2026-11-12", "hatch")
SHEET_PATH = os.path.join(SHEET_DIR, "motion_contact_sheet.png")
FPS = 100  # 0.01 s marker resolution (markers are whole frames)

MARKER_NAMES = ["wake", "squash", "crack1", "crack2", "crack3", "pop", "rise", "land", "card", "end"]
CARD_LIMIT = {"common": 2.2, "uncommon": 2.5, "rare": 3.2, "reduced": 0.5}
PIECES = ["Cradle", "Egg", "ShellTop", "ShellBottom", "Shard1", "Shard2", "Shard3", "Building"]

# rest pivots (Roblox axes, relative to the cradle EggAnchor = egg bottom centre)
PIVOT = {
    "Cradle": (0.0, -0.4, 0.0),      # cradle pivot: the anchor sits 0.40 above it (CradleArt)
    "Egg": (0.0, 0.0, 0.0),
    "ShellTop": (0.0, 1.9, 0.0),     # seam
    "ShellBottom": (0.0, 0.0, 0.0),
    "Shard1": (0.95, 1.95, -0.55),   # proxies of "own centroid" chunks on the seam
    "Shard2": (-1.0, 2.0, -0.35),
    "Shard3": (0.15, 2.05, 1.0),
    "Building": (0.0, 0.0, 0.0),     # building bottom centre; scale keys are absolute (1 = full size)
}
# proxy box: (size xyz, centre offset from pivot), Roblox axes
PROXY = {
    "Cradle": ((4.4, 0.6, 4.4), (0, 0.3, 0)),
    "Egg": ((2.6, 3.2, 2.6), (0, 1.6, 0)),
    "ShellTop": ((2.2, 1.3, 2.2), (0, 0.65, 0)),
    "ShellBottom": ((2.6, 1.9, 2.6), (0, 0.95, 0)),
    "Shard1": ((0.5, 0.4, 0.4), (0, 0, 0)),
    "Shard2": ((0.45, 0.45, 0.4), (0, 0, 0)),
    "Shard3": ((0.4, 0.4, 0.5), (0, 0, 0)),
    "Building": ((4.0, 4.0, 4.0), (0, 2.0, 0)),
}
COLOR = {
    "Cradle": (0.78, 0.62, 0.32, 1), "Egg": (0.98, 0.93, 0.80, 1), "ShellTop": (0.95, 0.55, 0.40, 1),
    "ShellBottom": (0.95, 0.80, 0.45, 1), "Shard1": (0.95, 0.45, 0.35, 1), "Shard2": (0.95, 0.45, 0.35, 1),
    "Shard3": (0.95, 0.45, 0.35, 1), "Building": (0.35, 0.62, 0.95, 1),
}

# easing names <-> Blender (interpolation, easing)
EASE_TO_BL = {
    "linear": ("LINEAR", "AUTO"), "constant": ("CONSTANT", "AUTO"),
    "sine_in": ("SINE", "EASE_IN"), "sine_out": ("SINE", "EASE_OUT"), "sine_inout": ("SINE", "EASE_IN_OUT"),
    "quad_in": ("QUAD", "EASE_IN"), "quad_out": ("QUAD", "EASE_OUT"), "quad_inout": ("QUAD", "EASE_IN_OUT"),
    "cubic_out": ("CUBIC", "EASE_OUT"), "back_out": ("BACK", "EASE_OUT"),
}
BL_TO_EASE = {v: k for k, v in EASE_TO_BL.items()}


# ---------------------------------------------------------------------------------------------------------------
# authored keys (Roblox axes). key(t, pos, rot, scale, ease, fade): ease = easing of the segment that STARTS here.
def key(t, pos=None, rot=(0, 0, 0), scale=(1, 1, 1), ease="sine_inout", fade=0.0, piece=None):
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    return {"t": t, "pos": list(pos), "rotDeg": list(rot), "scale": list(scale), "ease": ease, "fade": fade}


def sq(h):
    """volume-preserving squash/stretch: height h, horizontal 1/sqrt(h)"""
    w = 1 / math.sqrt(h)
    return (round(w, 3), h, round(w, 3))


P = PIVOT
POP = 1.15  # identical for common / uncommon / rare: nothing before the pop may depend on the roll


def pre_pop_egg():
    e = P["Egg"]
    return [
        key(0.00, e),
        key(0.12, (0, 0.10, 0), scale=(0.97, 1.06, 0.97)),               # wake hop (cradle bounces under it)
        key(0.24, e, scale=sq(0.9), ease="quad_out"),                      # squash: first anticipation
        key(0.36, e),
        key(0.46, e, rot=(0, 0, -4)),                                      # crack1 (rock ramps up)
        key(0.58, e, rot=(0, 0, 5)),
        key(0.70, e, rot=(0, 0, -7)),                                      # crack2
        key(0.80, e, rot=(0, 0, 8)),
        key(0.89, e, rot=(0, 0, -10)),
        key(0.96, e, scale=(1.01, 0.98, 1.01), ease="quad_in"),            # crack3: rest pose = the hold point
        key(1.06, e, scale=sq(0.8), ease="quad_out"),                      # big squash (sharp: quad_in into it)
        key(POP, (0, 0.12, 0), scale=sq(1.1), ease="quad_out"),            # pop: stretch; v2 shells take over here
        key(1.35, (0, 0.6, 0), scale=1.3, ease="constant", fade=1.0),     # fallback (old eggs): grow + fade out
    ]


def cradle_keys(land):
    c = P["Cradle"]
    return [
        key(0.00, c),
        key(0.06, c, scale=(1.05, 0.9, 1.05), ease="quad_out"),            # wake: straw bounce
        key(0.16, (0, -0.36, 0), scale=(0.98, 1.04, 0.98)),
        key(0.26, c),
        key(POP, c),
        key(POP + 0.08, c, scale=(1.04, 0.93, 1.04)),                       # shell bottom drops in
        key(POP + 0.18, c),
        key(land, c, ease="quad_out"),
        key(land + 0.07, c, scale=(1.05, 0.9, 1.05)),                       # building lands
        key(land + 0.18, c, ease="constant"),
    ]


def shell_top():
    s = P["ShellTop"]
    sx, sy, sz = sq(1.1)
    return [
        key(0.00, s, ease="constant", fade=1.0),
        key(POP, (0, 0.12 + 1.9 * sy, 0), scale=(sx, sy, sz), ease="quad_out"),
        key(1.32, (-0.5, 3.9, 0.9), rot=(-35, 0, 14), ease="sine_inout"),           # up, back (+Z = away), aside
        key(1.52, (-1.2, 4.2, 2.0), rot=(-90, 0, 24), ease="quad_in", fade=0.3),
        key(1.72, (-1.7, 2.9, 2.9), rot=(-150, 0, 32), ease="constant", fade=1.0),
    ]


def shell_bottom():
    b = P["ShellBottom"]
    return [
        key(0.00, b, ease="constant", fade=1.0),
        key(POP, (0, 0.12, 0), scale=sq(1.1), ease="quad_in"),
        key(1.24, (0, -0.2, 0), scale=(1.1, 0.82, 1.1), ease="quad_out"),           # drops into the cradle
        key(1.36, (0, -0.15, 0), scale=(0.98, 1.03, 0.98)),
        key(1.46, (0, -0.18, 0), ease="quad_in"),
        key(1.70, (0, -1.0, 0), scale=(1.05, 0.8, 1.05), ease="constant", fade=1.0),  # sinks into the straw
    ]                                                                                  # before any landing


def shard(name, spin):
    x, y, z = P[name]
    sx, sy, sz = sq(1.1)
    start = (x * sx, 0.12 + y * sy, z * sz)
    return [
        key(0.00, P[name], ease="constant", fade=1.0),
        key(POP, start, scale=(sx, sy, sz), ease="quad_out"),
        key(1.38, (x * 2.3, y + 1.3, z * 2.3), rot=(spin[0] * 0.4, 0, spin[2] * 0.4), ease="quad_in", fade=0.2),
        key(1.62, (x * 3.2, -0.2, z * 3.2), rot=spin, ease="constant", fade=1.0),
    ]


def building(v):
    """v: dict of times for one variant; scale keys absolute (0.55 = the 55% miniature)."""
    rise, land, card, end = v["rise"], v["land"], v["card"], v["end"]
    hidden = key(0.00, (0, 0.4, 0), scale=0.15, ease="constant", fade=1.0)
    if v["name"] == "common":
        mid = [
            key(rise, (0, 0.5, 0), scale=0.15, ease="quad_out"),
            key(1.44, (0, 2.7, 0), scale=(0.48, 0.66, 0.48), ease="quad_out"),       # stretched while rising
            key(1.58, (0, 3.1, 0), scale=(0.58, 0.56, 0.58), ease="quad_in"),        # apex, slightly over size
        ]
        yaw = 0
    elif v["name"] == "uncommon":
        mid = [
            key(rise, (0, 0.5, 0), scale=0.15, ease="quad_out"),
            key(1.46, (0, 3.0, 0), rot=(0, 200, 0), scale=(0.47, 0.66, 0.47), ease="quad_out"),
            key(1.70, (0, 3.5, 0), rot=(0, 360, 0), scale=(0.6, 0.57, 0.6), ease="quad_in"),  # one turn
        ]
        yaw = 360
    else:  # rare: higher, a slow hover with a full turn, then the drop
        mid = [
            key(rise, (0, 0.5, 0), scale=0.15, ease="quad_out"),
            key(1.50, (0, 3.0, 0), rot=(0, 90, 0), scale=(0.45, 0.66, 0.45), ease="quad_out"),
            key(1.80, (0, 3.7, 0), rot=(0, 240, 0), scale=0.6, ease="sine_inout"),
            key(2.20, (0, 3.9, 0), rot=(0, 360, 0), scale=0.62, ease="quad_in"),       # hover peak
        ]
        yaw = 360
    r = (0, yaw, 0)
    tail = [
        key(land, (0, 0, 0), rot=r, scale=(0.62, 0.46, 0.62), ease="quad_out"),       # impact squash (instant)
        key(land + 0.12, (0, 0, 0), rot=r, scale=(0.52, 0.6, 0.52)),                    # spring back over
        key(land + 0.22, (0, 0, 0), rot=r, scale=0.55, ease="linear"),                  # settle at 55%
        key(end - 0.25, (0, 0, 0), rot=r, scale=0.55, ease="linear"),
        key(end, (0, 0, 0), rot=r, scale=0.55, ease="constant", fade=1.0),            # handed off (temporary visual)
    ]
    return [hidden] + mid + tail


VARIANT_TIMES = {
    #           wake  squash crack1 crack2 crack3 pop   rise  land  card  end
    "common":   (0.0, 0.24, 0.46, 0.70, 0.96, POP, 1.20, 1.80, 2.10, 2.45),
    "uncommon": (0.0, 0.24, 0.46, 0.70, 0.96, POP, 1.20, 2.00, 2.32, 2.70),
    "rare":     (0.0, 0.24, 0.46, 0.70, 0.96, POP, 1.22, 2.48, 2.90, 3.35),
    "reduced":  (0.0, 0.0, 0.0, 0.0, 0.0, 0.05, 0.05, 0.30, 0.35, 0.50),
}
# gentle "holding" rock at crack3 while the server reply is out (additive on the Egg track)
HOLD = {"common": {"marker": "crack3", "piece": "Egg", "rotDeg": [0, 0, 3], "period": 1.0, "rampIn": 0.3, "rampOut": 0.15},
        "reduced": {"marker": "crack3", "piece": "Egg", "rotDeg": [0, 0, 0], "period": 1.0, "rampIn": 0.3, "rampOut": 0.15}}
HOLD["uncommon"] = HOLD["common"]
HOLD["rare"] = HOLD["common"]


def variant_tracks(name):
    times = dict(zip(MARKER_NAMES, VARIANT_TIMES[name]))
    times["name"] = name
    if name == "reduced":
        z3 = (0, 0, 0)
        hidden = lambda p: [key(0.0, P[p], ease="constant", fade=1.0)]
        return times, {
            "Cradle": [key(0.0, P["Cradle"], ease="constant")],
            "Egg": [key(0.0, z3, ease="constant"), key(0.05, z3, ease="linear"),
                    key(0.30, z3, ease="constant", fade=1.0)],                      # cross-fade out
            "ShellTop": hidden("ShellTop"), "ShellBottom": hidden("ShellBottom"),
            "Shard1": hidden("Shard1"), "Shard2": hidden("Shard2"), "Shard3": hidden("Shard3"),
            "Building": [key(0.0, z3, scale=0.55, ease="constant", fade=1.0),
                         key(0.05, z3, scale=0.55, ease="linear", fade=1.0),        # cross-fade in
                         key(0.30, z3, scale=0.55, ease="constant"),
                         key(0.35, z3, scale=0.55, ease="linear"),
                         key(0.50, z3, scale=0.55, ease="constant", fade=1.0)],
        }
    land = times["land"]
    return times, {
        "Cradle": cradle_keys(land),
        "Egg": pre_pop_egg(),
        "ShellTop": shell_top(),
        "ShellBottom": shell_bottom(),
        "Shard1": shard("Shard1", (200, 0, -260)),
        "Shard2": shard("Shard2", (-160, 0, 300)),
        "Shard3": shard("Shard3", (240, 0, 180)),
        "Building": building(times),
    }


# ---------------------------------------------------------------------------------------------------------------
# axis helpers
def rbx_to_bl_pos(p):
    return (p[0], -p[2], p[1])


def bl_to_rbx_pos(b):
    return [b[0], b[2], -b[1]]


def rbx_to_bl_rot(r):  # degrees -> radians blender euler (YZX)
    return (math.radians(r[0]), math.radians(-r[2]), math.radians(r[1]))


def bl_to_rbx_rot(b):
    return [math.degrees(b[0]), math.degrees(b[2]), -math.degrees(b[1])]


def rbx_to_bl_scale(s):
    return (s[0], s[2], s[1])


def bl_to_rbx_scale(b):
    return [b[0], b[2], b[1]]


# ---------------------------------------------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "hatch_motion_v2"
    sc.render.fps = FPS
    sc.render.fps_base = 1.0
    sc.frame_start = 0
    sc.frame_end = int(round(max(t[-1] for t in VARIANT_TIMES.values()) * FPS))
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def make_box(name, sc):
    size, off = PROXY[name]
    sx, sy, sz = size
    ox, oy, oz = off
    # Roblox-space box corners -> blender verts (relative to the pivot = object origin)
    verts = []
    for dx in (-0.5, 0.5):
        for dy in (-0.5, 0.5):
            for dz in (-0.5, 0.5):
                verts.append(rbx_to_bl_pos((ox + dx * sx, oy + dy * sy, oz + dz * sz)))
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name + "_proxy")
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    ob.rotation_mode = "YZX"
    ob.location = rbx_to_bl_pos(PIVOT[name])
    ob.color = COLOR[name]
    ob["fade"] = 0.0
    ob["hac_pivot_rbx"] = list(PIVOT[name])
    return ob


def channelbag_fcurves(action):
    """fcurves of the action's first slot (Blender 4.4+ slotted actions; legacy fallback)."""
    try:
        from bpy_extras import anim_utils
        if len(action.slots) > 0:
            cb = anim_utils.action_get_channelbag_for_slot(action, action.slots[0])
            if cb is not None:
                return list(cb.fcurves)
    except Exception:
        pass
    return list(getattr(action, "fcurves", []))


def author_action(ob, variant, keys, times):
    act = bpy.data.actions.new(f"{variant}.{ob.name}")
    act.use_fake_user = True
    if ob.animation_data is None:
        ob.animation_data_create()
    ob.animation_data.action = act
    for k in keys:
        f = k["t"] * FPS
        ob.location = rbx_to_bl_pos(k["pos"])
        ob.rotation_euler = rbx_to_bl_rot(k["rotDeg"])
        ob.scale = rbx_to_bl_scale(k["scale"])
        ob["fade"] = float(k["fade"])
        for path in ("location", "rotation_euler", "scale", '["fade"]'):
            ob.keyframe_insert(data_path=path, frame=f)
    interp, easing = None, None
    fcs = channelbag_fcurves(act)
    assert fcs, "no fcurves created for " + act.name
    for fc in fcs:
        assert len(fc.keyframe_points) == len(keys), (act.name, fc.data_path, len(fc.keyframe_points), len(keys))
        for kp, k in zip(fc.keyframe_points, keys):
            interp, easing = EASE_TO_BL[k["ease"]]
            kp.interpolation = interp
            kp.easing = easing
            if interp == "BACK":
                kp.back = 1.70158
        fc.update()
    for m in MARKER_NAMES:
        pm = act.pose_markers.new(m)
        pm.frame = int(round(times[m] * FPS))
    return act


# ---------------------------------------------------------------------------------------------------------------
def ease_fn(name, u):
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


def eval_track(keys, t, field, i):
    if t <= keys[0]["t"]:
        k = keys[0]
        return k[field] if field == "fade" else k[field][i]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            u = (t - a["t"]) / (b["t"] - a["t"])
            e = ease_fn(a["ease"], u)
            va = a[field] if field == "fade" else a[field][i]
            vb = b[field] if field == "fade" else b[field][i]
            return va + (vb - va) * e
    k = keys[-1]
    return k[field] if field == "fade" else k[field][i]


def export(objects, authored):
    out = {
        "version": 2,
        "source": "art/blender/hac_hatch_motion_v2.blend (generator art/blender/hac_hatch_motion_v2.py)",
        "fps": FPS,
        "units": "studs",
        "axes": "Roblox: +X right, +Y up, -Z front (the sequence frame's -Z faces the camera at start)",
        "space": "relative to the cradle EggAnchor (egg bottom centre); pos = the piece pivot",
        "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)), each channel interpolated separately",
        "scale": "multiplier about the piece pivot (Building: absolute, 1 = full size building)",
        "fade": "0 = shown as authored, 1 = hidden (LocalTransparencyModifier)",
        "ease": "easing of the segment that starts at this key",
        "markerNames": MARKER_NAMES,
        "pieces": {n: {"pivot": [round(v, 4) for v in PIVOT[n]], "proxySize": list(PROXY[n][0])} for n in PIECES},
        "variants": {},
    }
    worst = 0.0
    for variant in ["common", "uncommon", "rare", "reduced"]:
        times = authored[variant]["times"]
        tracks = {}
        for name in PIECES:
            act = bpy.data.actions[f"{variant}.{name}"]
            fcs = {(fc.data_path, fc.array_index): fc for fc in channelbag_fcurves(act)}
            loc = [fcs[("location", i)] for i in range(3)]
            rot = [fcs[("rotation_euler", i)] for i in range(3)]
            scl = [fcs[("scale", i)] for i in range(3)]
            fad = fcs[('["fade"]', 0)]
            n = len(loc[0].keyframe_points)
            keys = []
            for j in range(n):
                frame = loc[0].keyframe_points[j].co[0]
                for fc in loc + rot + scl + [fad]:
                    assert abs(fc.keyframe_points[j].co[0] - frame) < 1e-4, (act.name, fc.data_path)
                kp = loc[0].keyframe_points[j]
                ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
                for fc in loc + rot + scl + [fad]:
                    k2 = fc.keyframe_points[j]
                    assert BL_TO_EASE[(k2.interpolation, k2.easing)] == ease, (act.name, fc.data_path, j)
                b_loc = [fc.keyframe_points[j].co[1] for fc in loc]
                b_rot = [fc.keyframe_points[j].co[1] for fc in rot]
                b_scl = [fc.keyframe_points[j].co[1] for fc in scl]
                keys.append({
                    "t": round(frame / FPS, 4),
                    "pos": [round(v, 4) + 0.0 for v in bl_to_rbx_pos(b_loc)],
                    "rotDeg": [round(v, 3) + 0.0 for v in bl_to_rbx_rot(b_rot)],
                    "scale": [round(v, 4) + 0.0 for v in bl_to_rbx_scale(b_scl)],
                    "fade": round(fad.keyframe_points[j].co[1], 4) + 0.0,
                    "ease": ease,
                })
            # verify the exported keys against Blender's own evaluation (incl. easing) at many frames
            end_frame = keys[-1]["t"] * FPS + 10
            f = 0.0
            while f <= end_frame:
                t = f / FPS
                bl_vals = [fc.evaluate(f) for fc in loc] + [fc.evaluate(f) for fc in rot] + [fc.evaluate(f) for fc in scl]
                rb_pos = bl_to_rbx_pos(bl_vals[0:3])
                rb_rot = bl_to_rbx_rot(bl_vals[3:6])
                rb_scl = bl_to_rbx_scale(bl_vals[6:9])
                for i in range(3):
                    worst = max(worst, abs(eval_track(keys, t, "pos", i) - rb_pos[i]))
                    worst = max(worst, abs(eval_track(keys, t, "rotDeg", i) - rb_rot[i]) / 100.0)
                    worst = max(worst, abs(eval_track(keys, t, "scale", i) - rb_scl[i]))
                worst = max(worst, abs(eval_track(keys, t, "fade", 0) - fad.evaluate(f)))
                f += 0.5
            tracks[name] = keys
        markers = {pm.name: round(pm.frame / FPS, 4) for pm in bpy.data.actions[f"{variant}.Egg"].pose_markers}
        assert markers["card"] <= CARD_LIMIT[variant] + 1e-9, (variant, markers["card"])
        order = [markers[m] for m in MARKER_NAMES]
        assert order == sorted(order), (variant, order)
        out["variants"][variant] = {
            "duration": markers["end"],
            "markers": {m: markers[m] for m in MARKER_NAMES},
            "hold": HOLD[variant],
            "tracks": tracks,
        }
    assert worst < 2e-3, f"export does not match Blender evaluation (worst {worst})"
    print(f"[hatch_motion_v2] export matches fcurve.evaluate (worst abs diff {worst:.6f})")
    os.makedirs(os.path.dirname(JSON_PATH), exist_ok=True)
    with open(JSON_PATH, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1)
    return out


# ---------------------------------------------------------------------------------------------------------------
def assign_variant(objects, variant):
    for name, ob in objects.items():
        ob.animation_data.action = bpy.data.actions[f"{variant}.{name}"]
        try:
            ob.animation_data.action_slot = ob.animation_data.action.slots[0]
        except Exception:
            pass


def render_contact_sheet(sc, objects, data):
    import numpy as np
    variant = "rare"
    assign_variant(objects, variant)
    markers = data["variants"][variant]["markers"]
    pop = markers["pop"]

    sc.render.engine = "BLENDER_WORKBENCH"
    sc.view_settings.view_transform = "Standard"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "OBJECT"
    sh.show_shadows = False
    sh.show_cavity = False
    sh.show_object_outline = True
    sh.object_outline_color = (0.12, 0.12, 0.15)
    world = bpy.data.worlds.new("bg")
    world.color = (0.86, 0.90, 0.95)
    sc.world = world
    sc.render.resolution_x = 360
    sc.render.resolution_y = 360
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False

    cam_data = bpy.data.cameras.new("SheetCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 10.5
    cam = bpy.data.objects.new("SheetCam", cam_data)
    sc.collection.objects.link(cam)
    # viewer in front (Roblox -Z = blender +Y), slightly right and above
    target = (0.0, 0.0, 2.7)
    cam.location = (5.5, 13.0, 6.5)
    d = [target[i] - cam.location[i] for i in range(3)]
    from mathutils import Vector
    cam.rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam

    txt_curve = bpy.data.curves.new("Label", "FONT")
    txt_curve.size = 0.55
    txt = bpy.data.objects.new("Label", txt_curve)
    sc.collection.objects.link(txt)
    txt.parent = cam
    txt.location = (-4.95, 4.45, -10.0)
    txt.color = (0.1, 0.1, 0.12, 1)
    # ground line for reference
    me = bpy.data.meshes.new("Ground")
    me.from_pydata([(-6, -6, -0.41), (6, -6, -0.41), (6, 6, -0.41), (-6, 6, -0.41)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("Ground", me)
    g.color = (0.70, 0.78, 0.66, 1)
    sc.collection.objects.link(g)

    tmp = os.path.join(SHEET_DIR, "_tiles")
    os.makedirs(tmp, exist_ok=True)
    tiles = []
    # every marker, plus four in-between frames so the staging between markers is visible too
    shots = [(m, markers[m]) for m in MARKER_NAMES]
    shots += [("(big squash)", 1.06), ("(rising)", 1.50), ("(hover)", 2.20), ("(spring back)", markers["land"] + 0.12)]
    shots.sort(key=lambda s: s[1])
    for i, (m, t) in enumerate(shots):
        frame = int(round(t * FPS))
        sc.frame_set(frame)
        for name, ob in objects.items():
            hide = float(ob["fade"]) >= 0.75
            if name == "Egg" and t >= pop:
                hide = True  # v2 eggs: shell pieces take over at the pop (the sequencer does the same)
            ob.hide_render = hide
        txt_curve.body = f"{m}  {t:.2f}s"
        path = os.path.join(tmp, f"tile{i:02d}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        tiles.append(path)

    cols, rows, w, h = 5, 3, 360, 360
    sheet = np.ones((rows * h, cols * w, 4), dtype=np.float32)
    for idx, path in enumerate(tiles):
        img = bpy.data.images.load(path)
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)  # bottom-up rows
        r, c = idx // cols, idx % cols
        y0 = (rows - 1 - r) * h  # image origin is bottom-left: first row of tiles goes on top
        sheet[y0:y0 + h, c * w:(c + 1) * w, :] = px
        # 2 px separators
        sheet[y0:y0 + h, c * w:c * w + 2, :3] = 0.3
        sheet[y0:y0 + 2, c * w:(c + 1) * w, :3] = 0.3
        bpy.data.images.remove(img)
    out = bpy.data.images.new("contact_sheet", cols * w, rows * h, alpha=True)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = SHEET_PATH
    out.file_format = "PNG"
    out.save()
    for p in tiles:
        os.remove(p)
    os.rmdir(tmp)
    # back to the authoring state: everything renderable, rare assigned, frame 0
    for ob in objects.values():
        ob.hide_render = False
    bpy.data.objects.remove(txt)
    bpy.data.objects.remove(g)
    bpy.data.objects.remove(cam)
    sc.frame_set(0)
    print("[hatch_motion_v2] contact sheet:", SHEET_PATH)


def main():
    sc = reset_scene()
    objects = {name: make_box(name, sc) for name in PIECES}
    authored = {}
    for variant in ["common", "uncommon", "rare", "reduced"]:
        times, tracks = variant_tracks(variant)
        authored[variant] = {"times": times, "tracks": tracks}
        for name in PIECES:
            author_action(objects[name], variant, tracks[name], times)
    # timeline markers + playback: rare
    assign_variant(objects, "rare")
    for m in MARKER_NAMES:
        sc.timeline_markers.new(m, frame=int(round(authored["rare"]["times"][m] * FPS)))
    sc["hac_variant_shown"] = "rare"
    sc["hac_markers"] = json.dumps({v: {m: authored[v]["times"][m] for m in MARKER_NAMES} for v in authored})
    sc.frame_set(0)
    data = export(objects, authored)
    os.makedirs(SHEET_DIR, exist_ok=True)
    render_contact_sheet(sc, objects, data)
    # restore rest pose at frame 0 and save
    sc.frame_set(0)
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups: only the .blend is written
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, compress=True)
    print("[hatch_motion_v2] saved", BLEND_PATH)
    print("[hatch_motion_v2] json", JSON_PATH)


main()
