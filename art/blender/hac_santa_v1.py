"""Hatch a City - Santa vendor v1 (M11 worker B01): a world-scale Santa who sells the Christmas Egg while it snows,
with a small red sleigh stall (three Christmas eggs on display), a candy-cane lantern post and a sack.
Contract: docs/M11_CONTRACT.md. Report: docs/m11/B01_santa.md. NOT imported into Studio by its author.

Pieces (one object = one .mesh each, origin of the MODEL = bottom centre of the 8 x 6 footprint, front = Blender +Y
= Roblox -Z, 1 unit = 1 stud). Every piece's object origin sits on its JOINT (the pivot); its exported vertices stay in
model space (the house convention: a Part at the model origin, PivotOffset = pivot, see studio/ImportModern.luau).
  Body        boots, trousers, coat, belt                pivot: ground between the boots   parent: -
  Head        head, beard, face, hat                     pivot: neck                       parent: Body
  ArmR        Santa's right arm, the waving one          pivot: right shoulder             parent: Body
  ArmL        left arm, rests                            pivot: left shoulder              parent: Body
  Sack        sack on the ground with an egg peeking out pivot: ground under the sack      parent: -
  Stall       red sleigh, runners, nests, wreath, snow   pivot: ground under the sleigh    parent: -
  Eggs        three display Christmas eggs               pivot: sleigh bed centre          parent: Stall
  Lantern     candy-cane post, lantern frame, snow       pivot: ground under the post      parent: -
  LanternLit  the lantern glass (lit_warm, emissive)     pivot: lantern centre             parent: Lantern

Clips (authored as Blender actions "<clip>.<Piece>", read back from the fcurves, Roblox axes, per piece):
  idle   4.0 s loop  (weight shift, breathing, head tilt, one wave of ArmR); last pose == first pose (asserted)
  greet  1.2 s once  (bigger wave, small bounce); starts and ends at rest
  sold   1.0 s once  (both arms up, cheerful hop); starts and ends at rest
  key = {t, pos (offset of the pivot from its rest, parent space), rotDeg (CFrame.Angles about the pivot),
         scale (always 1), ease (of the segment starting at the key)}

Run HEADLESS only (one job at a time; the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_santa_v1.py -- <mode>
Modes: stats   build + stats only
       all     build, export OBJ / FBX, convert .mesh v2.00 + manifest, author clips, export santa_motion.json +
               drafts (docs/m11/drafts/SantaMotionData.luau, SantaManifest.luau), renders, save .blend
       look    build + clips + renders only (nothing exported)
Plain Python 3:
  python art/blender/hac_santa_v1.py --check   re-read every .mesh, the motion json and both drafts
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only, re-pointed below (never edited)
import hac_christmas_v1 as X          # noqa: E402  read-only library: christmas palette + helpers (star, wreath, ...)

SET = "santa_v1"
GEN = "art/blender/hac_santa_v1.py"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-16", "m11")
DRAFTS = os.path.join(PROJ, "docs", "m11", "drafts")
BLEND = os.path.join(HERE, "hac_santa_v1.blend")
MANIFEST = os.path.join(EXPORT, "manifest.json")
MOTION_JSON = os.path.join(EXPORT, "santa_motion.json")
MANIFEST_LUAU = os.path.join(DRAFTS, "SantaManifest.luau")
MOTION_LUAU = os.path.join(DRAFTS, "SantaMotionData.luau")
OBJ = os.path.join(EXPORT, "obj", "santa_v1.obj")
FBX = os.path.join(EXPORT, "fbx", "santa_v1.fbx")
RBX = os.path.join(EXPORT, "rbxmesh")
PALETTE_FILE = "hac_santa_palette.png"
MESH_PREFIX = "rbxasset://HAC/santa_v1/"
FORMAT = "hac-santa-v1/1"
MOTION_FORMAT = "hac-santa-motion/1"
BUDGET = 4500
FOOT = (8.0, 6.0)                      # footprint X x Y (Blender) = Roblox X x Z
SANTA_H = (5.4, 5.8)                   # Santa incl. hat, at rest

# ------------------------------------------------------------------ palette: christmas columns 0..61 + 2 santa columns
SANTA_COLOURS = [
    ("sa_cheek", "EE9A86", False),        # nose, cheeks
    ("sa_beard_shade", "D9E1EC", False),  # beard underside (separates the beard from the white fur trim)
]
assert len(K.PALETTE) == 62 and K.PALETTE[61][0] == "door_green", "christmas palette changed"
K.PALETTE = list(K.PALETTE) + SANTA_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS == 64
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9

# ------------------------------------------------------------------ layout (Blender design studs)
SX, SY = 2.45, 0.55          # Santa: between the boots
SAX, SAY = 1.0, 1.75         # sack (front-left of Santa)
STX, STY = -1.35, -1.0       # sleigh centre
BED = 1.28                   # sleigh bed top
LX, LY = -3.45, 1.75         # candy-cane lantern post
LH = 3.0                     # post height
LANT_Z = LH - 0.88           # lantern glass centre
ARM_OUT = 16.0               # rest angle of both arms away from the body (degrees)

ORDER = ["Body", "Head", "ArmR", "ArmL", "Sack", "Stall", "Eggs", "Lantern", "LanternLit"]   # parents first
PIECES = {   # name: (pivot (Blender), parent, group)
    "Body": ((SX, SY, 0.0), None, "Anim"),
    "Head": ((SX, SY, 3.3), "Body", "Anim"),
    "ArmR": ((SX + 0.92, SY, 2.95), "Body", "Anim"),
    "ArmL": ((SX - 0.92, SY, 2.95), "Body", "Anim"),
    "Sack": ((SAX, SAY, 0.0), None, "Anim"),
    "Stall": ((STX, STY, 0.0), None, "Anim"),
    "Eggs": ((STX, STY, BED), "Stall", "Anim"),
    "Lantern": ((LX, LY, 0.0), None, "Anim"),
    "LanternLit": ((LX + 0.52, LY, LANT_Z), "Lantern", "stage1_lights"),
}
assert list(PIECES) == ORDER and all(PIECES[n][1] is None or ORDER.index(PIECES[n][1]) < ORDER.index(n) for n in ORDER)


# ------------------------------------------------------------------ axes (as art/blender/hac_hatch_motion_v2.py)
def rbx_to_bl_pos(p):
    return (p[0], -p[2], p[1])


def bl_to_rbx_pos(b):
    return [b[0], b[2], -b[1]]


def rbx_to_bl_rot(r):  # degrees (CFrame.Angles order) -> radians, Blender euler mode YZX
    return (math.radians(r[0]), math.radians(-r[2]), math.radians(r[1]))


def bl_to_rbx_rot(b):
    return [math.degrees(b[0]), math.degrees(b[2]), -math.degrees(b[1])]


def pivot_rbx(name):
    return [round(v, 4) + 0.0 for v in bl_to_rbx_pos(PIECES[name][0])]


# ------------------------------------------------------------------ clips (authored in Roblox axes)
FPS = 100   # 0.01 s key resolution (as hac_hatch_motion_v2.py)
EASES = ("linear", "constant", "sine_in", "sine_out", "sine_inout", "quad_in", "quad_out", "quad_inout",
         "cubic_out", "back_out")


def key(t, pos=(0, 0, 0), rot=(0, 0, 0), ease="sine_inout"):
    assert ease in EASES, ease
    return {"t": t, "pos": list(pos), "rotDeg": list(rot), "scale": [1, 1, 1], "ease": ease}


def still(d):
    return [key(0.0, ease="linear"), key(d, ease="linear")]


UP_R, UP_L = -12, -12   # raised arms lean a little forward (rx < 0 swings a raised arm toward -Z = the front)


def clip_idle():
    d = 4.0
    return d, True, {
        "Body": [key(0.0), key(1.0, rot=(1.0, 0, 2.0)), key(2.0), key(3.0, rot=(1.0, 0, -2.0)), key(d)],
        "Head": [key(0.0), key(0.7, pos=(0, 0.04, 0)), key(1.4),
                 key(1.9, pos=(0, 0.03, 0), rot=(3, 0, -7)), key(2.6, pos=(0, 0.03, 0), rot=(3, 0, -7)),
                 key(3.2, pos=(0, 0.04, 0)), key(d)],
        "ArmR": [key(0.0), key(1.4, pos=(0, 0.03, 0), rot=(0, 0, 4), ease="quad_out"),
                 key(1.75, rot=(UP_R, 0, 145)), key(1.95, rot=(UP_R, 0, 122)), key(2.15, rot=(UP_R, 0, 150)),
                 key(2.35, rot=(UP_R, 0, 122)), key(2.55, rot=(UP_R, 0, 146), ease="sine_in"),
                 key(2.9, rot=(-5, 0, 60), ease="sine_out"), key(3.3), key(d)],
        "ArmL": [key(0.0), key(1.0, pos=(0, 0.03, 0), rot=(0, 0, -4)), key(2.0),
                 key(3.0, pos=(0, 0.03, 0), rot=(0, 0, -4)), key(d)],
        "Sack": still(d), "Stall": still(d), "Eggs": still(d), "Lantern": still(d), "LanternLit": still(d),
    }


def clip_greet():
    d = 1.2
    return d, False, {
        "Body": [key(0.0), key(0.12, rot=(-4, 0, 0), ease="quad_out"), key(0.3, pos=(0, 0.2, 0), rot=(3, 0, 0),
                 ease="quad_in"), key(0.48, ease="quad_out"), key(0.6, pos=(0, 0.05, 0), ease="quad_in"),
                 key(0.7), key(d)],
        "Head": [key(0.0), key(0.3, rot=(6, 0, -8)), key(0.9, rot=(4, 0, -10)), key(d)],
        "ArmR": [key(0.0, ease="quad_out"), key(0.22, rot=(UP_R, 0, 160)), key(0.38, rot=(UP_R, 0, 126)),
                 key(0.54, rot=(UP_R, 0, 162)), key(0.7, rot=(UP_R, 0, 126)), key(0.86, rot=(UP_R, 0, 158)),
                 key(d)],
        "ArmL": [key(0.0), key(0.3, rot=(0, 0, -14)), key(0.9, rot=(0, 0, -14)), key(d)],
        "Sack": still(d), "Stall": still(d), "Eggs": still(d), "Lantern": still(d), "LanternLit": still(d),
    }


def clip_sold():
    d = 1.0
    return d, False, {
        "Body": [key(0.0, ease="sine_out"), key(0.12, rot=(-5, 0, 0), ease="quad_out"),
                 key(0.36, pos=(0, 0.45, 0), rot=(5, 0, 0), ease="quad_in"), key(0.56, ease="quad_out"),
                 key(0.66, pos=(0, 0.06, 0), ease="quad_in"), key(0.76), key(d)],
        "Head": [key(0.0), key(0.3, rot=(12, 0, 0)), key(0.7, rot=(8, 0, 4)), key(d)],
        "ArmR": [key(0.0, ease="quad_out"), key(0.22, rot=(UP_R, 0, 165)), key(0.6, rot=(UP_R, 0, 158)), key(d)],
        "ArmL": [key(0.0, ease="quad_out"), key(0.22, rot=(UP_L, 0, -165)), key(0.6, rot=(UP_L, 0, -158)), key(d)],
        "Sack": [key(0.0), key(0.56, ease="quad_out"), key(0.64, pos=(0, 0.1, 0), ease="quad_in"), key(0.74), key(d)],
        "Stall": still(d),
        "Eggs": [key(0.0), key(0.56, ease="quad_out"), key(0.66, pos=(0, 0.12, 0), ease="quad_in"), key(0.78), key(d)],
        "Lantern": still(d), "LanternLit": still(d),
    }


CLIPS = {"idle": clip_idle, "greet": clip_greet, "sold": clip_sold}


def ease_fn(name, u):
    """the evaluator's easings (same maths as art/blender/hac_hatch_motion_v2.py ease_fn / Signature.luau EASE)"""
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
    """(pos[3], rot[3]) of one track at time t; values clamp outside the keys"""
    if t <= keys[0]["t"]:
        return keys[0]["pos"], keys[0]["rotDeg"]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            e = ease_fn(a["ease"], (t - a["t"]) / (b["t"] - a["t"]))
            return ([a["pos"][i] + (b["pos"][i] - a["pos"][i]) * e for i in range(3)],
                    [a["rotDeg"][i] + (b["rotDeg"][i] - a["rotDeg"][i]) * e for i in range(3)])
    return keys[-1]["pos"], keys[-1]["rotDeg"]


def check_motion(m):
    """schema + loop + rest checks on the exported motion (plain Python OK)"""
    assert m["format"] == MOTION_FORMAT and m["order"] == ORDER
    for name, clip in m["clips"].items():
        assert set(clip["tracks"]) == set(ORDER), name
        for piece, keys in clip["tracks"].items():
            ts = [k["t"] for k in keys]
            assert ts == sorted(ts) and ts[0] == 0 and abs(ts[-1] - clip["duration"]) < 1e-9, (name, piece, ts)
            for k in keys:
                assert k["ease"] in EASES and k["scale"] == [1, 1, 1], (name, piece, k)
            first, last = keys[0], keys[-1]
            assert first["pos"] == last["pos"] and first["rotDeg"] == last["rotDeg"], (name, piece, "not a closed loop")
            if not clip["loop"]:   # one-shots start and end at rest so they hand back to idle without a pop
                assert first["pos"] == [0, 0, 0] and first["rotDeg"] == [0, 0, 0], (name, piece, "not from rest")
    assert m["clips"]["idle"]["loop"] and abs(m["clips"]["idle"]["duration"] - 4.0) < 1e-9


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
    w("-- GENERATED by art/blender/hac_santa_v1.py from art/export/santa_motion.json (authored as Blender actions in")
    w("-- art/blender/hac_santa_v1.blend). Do not edit by hand: change the generator and re-run it. DRAFT (M11 B01):")
    w("-- docs/m11/drafts/SantaMotionData.luau, to be moved into src/ by the Santa client worker.")
    w("-- Roblox axes, studs, model space of ReplicatedStorage.HAC.Assets.Santa (origin = footprint bottom centre, front -Z).")
    w("-- pieces[name] = { pivot (rest joint, model space), parent (nil = root) }; order = parents first.")
    w("-- key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles about the pivot),")
    w("--         scale (always 1), ease (of the segment that starts at this key) }; values clamp outside the keys.")
    w("-- Pose (each frame, `order` order): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz))")
    w("--   * CFrame.new(-pivot); world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece]")
    w("--   (every part rests at the model origin; see docs/m11/B01_santa.md).")
    w("")
    w("return {")
    w(f"\tversion = {m['version']},")
    w(f"\tfps = {m['fps']},")
    w("\torder = { " + ", ".join(f'"{p}"' for p in m["order"]) + " },")
    w("\tpieces = {")
    for p in m["order"]:
        pc = m["pieces"][p]
        par = f'"{pc["parent"]}"' if pc["parent"] else "nil"
        w(f"\t\t{p} = {{ pivot = {vec(pc['pivot'])}, parent = {par} }},")
    w("\t},")
    w("\tclips = {")
    for c in ("idle", "greet", "sold"):
        clip = m["clips"][c]
        w(f"\t\t{c} = {{")
        w(f"\t\t\tduration = {num(clip['duration'])},")
        w(f"\t\t\tloop = {'true' if clip['loop'] else 'false'},")
        w("\t\t\ttracks = {")
        for p in m["order"]:
            w(f"\t\t\t\t{p} = {{")
            for k in clip["tracks"][p]:
                w(f"\t\t\t\t\t{{ t = {num(k['t'])}, pos = {vec(k['pos'])}, rotDeg = {vec(k['rotDeg'])}, "
                  f"scale = {vec(k['scale'])}, ease = \"{k['ease']}\" }},")
            w("\t\t\t\t},")
        w("\t\t\t},")
        w("\t\t},")
    w("\t},")
    w("}")
    return "\n".join(L) + "\n"


def manifest_luau(man):
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    return ("-- GENERATED by art/blender/hac_santa_v1.py from art/export/santa_v1/manifest.json. Do not edit by hand.\n"
            "-- DRAFT (M11 B01): docs/m11/drafts/SantaManifest.luau; the lead moves it to studio/SantaManifest.luau.\n"
            "return [==[" + compact + "]==]\n")


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


# ------------------------------------------------------------------ converter + checks (plain Python OK)
def convert(build):
    """OBJ -> one .mesh v2.00 per piece (36-byte vertices + UVs, kit checks: winding, UV columns, counts) + manifest"""
    base = K._load_rbx_tool()
    objects, _, V, T, N = base.read_obj(OBJ)
    by_name = {n: f for n, f in objects if f}
    want = {"santa_" + p: p for p in ORDER}
    assert set(by_name) == set(want), set(by_name) ^ set(want)
    os.makedirs(RBX, exist_ok=True)
    for old in os.listdir(RBX):
        if old.endswith(".mesh"):
            os.remove(os.path.join(RBX, old))
    pal = {n: (i, h, e) for i, (n, h, e) in enumerate(K.PALETTE)}
    man = {
        "format": FORMAT, "set": SET, "generator": "%s + art/blender/hac_suburban_kit.py (read-only, re-pointed) "
        "(Blender %s)" % (GEN, build["blender"]),
        "axes": "Roblox axes, studs: +Y up, front faces -Z (Blender +Y); origin = bottom centre of the 8 x 6 footprint; "
                "vertices are in MODEL space (not recentred): every Part rests at the model origin, PivotOffset = pivot",
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
        "budget": BUDGET, "order": ORDER, "motion": "santa_motion.json",
        "palette": [{"name": n, "hex": "#" + h, "column": i, "emissive": e} for i, (n, h, e) in enumerate(K.PALETTE)],
        "pieces": {},
    }
    LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
    for oname, piece in want.items():
        faces = by_name[oname]
        cols = sorted({m for _, m in faces})
        for corners, mat in faces:
            for _, ti, _ in corners:
                assert ti is not None and int(T[ti][0] * K.COLS) == pal[mat][0], (oname, mat)
        emissive = all(pal[c][2] for c in cols)
        assert emissive or not any(pal[c][2] for c in cols), (oname, "mixed emissive / textured")
        assert emissive == (piece == "LanternLit") and (not emissive or cols == ["lit_warm"]), (oname, cols)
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
        hx = pal[cols[0]][1]
        man["pieces"][piece] = {
            "mesh": oname + ".mesh", "parent": PIECES[piece][1], "group": PIECES[piece][2],
            "pivot": pivot_rbx(piece), "tris": info["faces"], "verts": info["verts"], "bbox": [lo, hi],
            "emissive": emissive, "starStage": 1 if emissive else 0, "colours": cols,
            "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)],
        }
    santa = [man["pieces"][p]["bbox"] for p in ("Body", "Head", "ArmR", "ArmL")]
    man["santaHeight"] = round(max(b[1][1] for b in santa), 3)
    man["tris"] = tot
    man["bbox"] = [[round(v, 3) for v in LO], [round(v, 3) for v in HI]]
    man["size"] = [round(h - l, 3) for l, h in zip(LO, HI)]
    check_manifest_dict(man)
    write_text(MANIFEST, json.dumps(man, indent=1) + "\n")
    write_text(MANIFEST_LUAU, manifest_luau(man))
    return man


def check_manifest_dict(man):
    lo, hi = man["bbox"]
    assert man["tris"] <= BUDGET, ("tris", man["tris"])
    assert hi[0] <= FOOT[0] / 2 + 0.05 and -lo[0] <= FOOT[0] / 2 + 0.05, ("footprint x", lo, hi)
    assert hi[2] <= FOOT[1] / 2 + 0.05 and -lo[2] <= FOOT[1] / 2 + 0.05, ("footprint z", lo, hi)
    assert lo[1] >= -0.02, ("below ground", lo)
    assert SANTA_H[0] <= man["santaHeight"] <= SANTA_H[1], ("santa height", man["santaHeight"])
    for p in ("Body", "Stall", "Lantern", "Sack"):   # standing on the ground, not floating, not sunk
        assert abs(man["pieces"][p]["bbox"][0][1]) < 0.03, (p, "ground contact", man["pieces"][p]["bbox"][0])


def check():
    base = K._load_rbx_tool()
    man = json.load(open(MANIFEST, encoding="utf-8"))
    assert man["format"] == FORMAT and man["order"] == ORDER
    tot = 0
    for p in ORDER:
        o = man["pieces"][p]
        path = os.path.join(RBX, o["mesh"])
        info = base.check_mesh(path)
        assert info["faces"] == o["tris"] and info["vertex_size"] == 36 and K.signed_volume(path) > 0, p
        uvs, rf = K.read_mesh_uvs(path)
        assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {K.PIDX[c] for c in o["colours"]}, p
        tot += o["tris"]
        print("  %-11s %5d tris  pivot %-24s parent %s" % (p, o["tris"], o["pivot"], o["parent"]))
    assert tot == man["tris"]
    check_manifest_dict(man)
    assert open(MANIFEST_LUAU, encoding="utf-8").read() == manifest_luau(man), "SantaManifest.luau out of sync"
    m = json.load(open(MOTION_JSON, encoding="utf-8"))
    check_motion(m)
    assert open(MOTION_LUAU, encoding="utf-8").read() == motion_luau(m), "SantaMotionData.luau out of sync"
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    print("[santa] check OK: %d pieces, %d / %d tris, santa %.2f studs, size %s, clips %s"
          % (len(ORDER), tot, BUDGET, man["santaHeight"], man["size"],
             {c: v["duration"] for c, v in m["clips"].items()}))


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

    def tri_caps(b, vs):
        """triangulate the n-gon caps of a just-built prism (concave outlines; as hac_christmas_v1._flat_shape)"""
        caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
        bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def limb(b, P, d, length, r0, r1, sleeve, cuff, hand):
        """arm hanging from shoulder P along unit vector d: shoulder ball, sleeve, fur cuff, mitten, thumb"""
        P, d = Vector(P), Vector(d).normalized()
        R = Vector((0, 0, 1)).rotation_difference(d).to_matrix()
        b.ico(P, 0.33, sleeve, sub=1)
        b.cyl(P, r0, length, sleeve, sides=8, r2=r1, R=R)
        b.cyl(P + d * (length - 0.05), r1 + 0.05, 0.2, cuff, sides=8, R=R)
        b.ico(P + d * (length + 0.37), 0.25, hand, sub=1, scale_=(1.0, 0.85, 1.15), R=R)
        b.ico(P + d * (length + 0.27) + Vector((0, 0.2, 0)), 0.1, hand, sub=1)

    def egg(b, x, y, z, s=1.0):
        """a Christmas Egg in the egg's colours (A23: red shell, green ribbon, snow cap, gold star, snowy foot),
        built from frustums; bottom at z, about 1.6 * s tall"""
        b.cyl((x, y, z), 0.22 * s, 0.12 * s, "xm_snow", sides=8, r2=0.36 * s)
        b.cyl((x, y, z + 0.12 * s), 0.36 * s, 0.36 * s, "xm_red", sides=8, r2=0.5 * s)
        b.cyl((x, y, z + 0.48 * s), 0.5 * s, 0.14 * s, "xm_red", sides=8, r2=0.5 * s)
        b.cyl((x, y, z + 0.6 * s), 0.53 * s, 0.2 * s, "xm_green", sides=8, r2=0.5 * s)
        b.cyl((x, y, z + 0.78 * s), 0.47 * s, 0.2 * s, "xm_red", sides=8, r2=0.4 * s)
        b.cyl((x, y, z + 0.95 * s), 0.43 * s, 0.17 * s, "xm_snow", sides=8, r2=0.26 * s)
        b.cone((x, y, z + 1.1 * s), 0.27 * s, 0.14 * s, "xm_snow", sides=8)
        X.star(b, (x, y, z + 1.42 * s), 0.21 * s, 0.09 * s, "xm_gold")
        b.ico((x, y + 0.53 * s, z + 0.7 * s), 0.09 * s, "xm_gold", sub=1)

    # -------------------------------------------------------------- pieces
    def build_body(b):
        for side in (-1, 1):
            x = SX + side * 0.42
            b.cbox(x, SY + 0.12, 0.52, 0.82, 0.0, 0.42, "eye", c=0.14)       # boot foot
            b.cyl((x, SY, 0.38), 0.28, 0.3, "eye", sides=8)                   # boot shaft
            b.cyl((x, SY, 0.62), 0.32, 0.14, "xm_snow", sides=8)              # fur cuff
            b.cyl((x, SY, 0.7), 0.27, 0.42, "xm_red", sides=8)                # trouser leg (under the coat hem)
        b.cyl((SX, SY, 0.92), 1.02, 0.24, "xm_snow", sides=10, r2=1.04)       # hem fur
        b.cyl((SX, SY, 1.12), 1.0, 0.78, "xm_red", sides=10, r2=1.15)         # lower coat
        b.cyl((SX, SY, 1.86), 1.17, 0.3, "eye", sides=10, r2=1.15)            # belt
        b.cyl((SX, SY, 2.12), 1.13, 1.05, "xm_red", sides=10, r2=0.78)        # upper coat
        b.cyl((SX, SY, 3.08), 0.84, 0.24, "xm_snow", sides=10, r2=0.7)        # collar fur
        f = math.cos(math.pi / 10)                                            # 10-gon: flat face toward +Y
        X.beam(b, (SX, SY + 1.0 * f, 1.12), (SX, SY + 1.15 * f, 1.86), 0.32, 0.14, "xm_snow")   # front fur strip
        X.beam(b, (SX, SY + 1.13 * f, 2.16), (SX, SY + 0.78 * f, 3.12), 0.3, 0.14, "xm_snow")
        b.box((SX, SY + 1.16 * f + 0.04, 2.01), (0.52, 0.1, 0.38), "xm_gold")   # buckle
        b.box((SX, SY + 1.16 * f + 0.07, 2.01), (0.26, 0.08, 0.16), "eye")

    def build_head(b):
        HC = Vector((SX, SY + 0.06, 3.86))
        b.sphere(HC, 0.6, "skin", u=8, vseg=6)
        b.ico((SX, SY - 0.25, 3.95), 0.55, "trim_white", sub=1, scale_=(1.12, 0.8, 0.75))     # hair at the back
        b.ico((SX, SY + 0.3, 3.3), 0.62, "trim_white", sub=2, scale_=(1.08, 0.75, 1.0), under="sa_beard_shade")
        b.cone((SX, SY + 0.5, 2.88), 0.38, 0.45, "trim_white", sides=6, R=rot_xyz(x=180))  # beard tip
        for s in (-1, 1):
            b.ico((SX + s * 0.21, SY + 0.66, 3.66), 0.2, "trim_white", sub=1, scale_=(1.4, 0.8, 0.65),
                  R=rot_xyz(y=s * 15))                                                    # moustache
            b.box((SX + s * 0.2, SY + 0.06 + 0.53, 4.02), (0.1, 0.14, 0.16), "eye")       # eyes
            b.box((SX + s * 0.21, SY + 0.06 + 0.47, 4.2), (0.26, 0.14, 0.08), "trim_white", rot_xyz(y=-s * 12))
            b.ico((SX + s * 0.33, SY + 0.06 + 0.47, 3.78), 0.12, "sa_cheek", sub=1, scale_=(1, 0.6, 0.8))
        b.ico((SX, SY + 0.06 + 0.62, 3.84), 0.14, "sa_cheek", sub=1)                       # nose
        # hat: fur band, upright crown, a bend to Santa's right, a drooping tip, a pom-pom
        b.cyl((SX, SY + 0.02, 4.1), 0.64, 0.28, "xm_snow", sides=10, r2=0.62)
        b.cyl((SX, SY - 0.02, 4.3), 0.56, 0.7, "xm_red", sides=8, r2=0.42)
        Rm = rot_xyz(y=38)
        p1 = Vector((SX, SY - 0.02, 4.94))
        b.cyl(p1, 0.42, 0.55, "xm_red", sides=8, r2=0.27, R=Rm)
        p2 = p1 + Rm @ Vector((0, 0, 0.5))
        b.cone(p2, 0.29, 0.5, "xm_red", sides=8, R=rot_xyz(y=100))
        tip = p2 + rot_xyz(y=100) @ Vector((0, 0, 0.5))
        b.ico(tip + Vector((0.05, 0, -0.06)), 0.24, "xm_snow", sub=1)

    def build_arm(b, side):
        a = math.radians(ARM_OUT)
        limb(b, PIECES["ArmR" if side > 0 else "ArmL"][0], (side * math.sin(a), 0, -math.cos(a)),
             0.98, 0.3, 0.26, "xm_red", "xm_snow", "xm_green")

    def build_sack(b):
        b.ico((SAX, SAY, 0.6), 0.64, "xm_kraft", sub=2, scale_=(1.0, 0.92, 0.95), under="xm_log")
        b.cyl((SAX, SAY, 1.08), 0.36, 0.24, "xm_kraft", sides=8, r2=0.3)
        b.cyl((SAX, SAY, 1.16), 0.34, 0.1, "xm_red", sides=8)                     # tie
        b.cyl((SAX, SAY, 1.28), 0.3, 0.16, "xm_kraft", sides=8, r2=0.42)          # ruffle
        egg(b, SAX, SAY, 1.16, s=0.55)

    PROF = [(-1.95, 0.42), (2.05, 0.42), (2.35, 0.62), (2.4, 1.65), (2.1, 1.72), (1.85, BED), (-1.75, BED),
            (-2.05, 1.5), (-2.2, 1.95), (-2.5, 2.05), (-2.62, 1.8), (-2.4, 1.1), (-2.2, 0.62)]
    HALF_W = 1.1

    def build_stall(b):
        mats = ["xm_red_dark", "xm_red", "xm_red", "xm_red", "xm_red", "xm_log"] + ["xm_red"] * (len(PROF) - 6)
        M = Matrix.Translation((STX, STY, 0))
        vs = b.prism_y(PROF, -HALF_W, HALF_W, "xm_red", M, edge_mats=mats)
        tri_caps(b, vs)
        for sy in (-1, 1):
            y = STY + sy * (HALF_W + 0.03)
            b.box((STX + 0.07, y, 0.62), (4.45, 0.08, 0.14), "xm_gold")                       # side stripe
            b.box((STX + 0.05, STY + sy * (HALF_W - 0.02), BED + 0.04), (3.66, 0.16, 0.14), "xm_gold")  # bed rim
            yr = STY + sy * 0.78
            b.box((STX + 0.1, yr, 0.07), (4.2, 0.14, 0.14), "xm_gold")                         # runner
            X.beam(b, (STX - 2.05, yr, 0.07), (STX - 2.45, yr, 0.36), 0.14, 0.14, "xm_gold")
            X.beam(b, (STX - 2.45, yr, 0.36), (STX - 2.5, yr, 0.62), 0.14, 0.14, "xm_gold")
            for dx in (-1.2, 0.3, 1.6):
                b.box((STX + dx, yr, 0.28), (0.12, 0.12, 0.34), "xm_gold")                      # struts
        b.ico((STX - 2.5, STY, 2.07), 0.12, "xm_gold", sub=1, scale_=(1.0, HALF_W / 0.12, 1.0))   # curl tip bar
        R, at = K.facade("front", HALF_W, C=(STX, STY))
        X.wreath(b, R, at, 0.0, 0.02, 0.86, rad=0.28, tube=0.08, n=10, m=4)                     # front wreath
        for dx in (-1.25, 0.05, 1.3):                                                            # straw nests
            b.cyl((STX + dx, STY + 0.05, BED - 0.06), 0.42, 0.2, "xm_kraft", sides=8, r2=0.5)
        X.snow_box(b, STX + 2.25, STY, 1.66, 0.34, 2.1, t=0.12)                                  # snow on the seat
        b.ico((STX - 2.38, STY, 1.98), 0.2, "xm_snow", sub=1, scale_=(1.0, HALF_W / 0.2, 0.55))   # snow on the curl
        for dx in (-1.85, 1.95):
            b.ico((STX + dx, STY + 0.4, BED), 0.26, "xm_snow", sub=1, scale_=(1.0, 1.4, 0.5))      # snow tufts in the bed

    def build_eggs(b):
        for dx, s in ((-1.25, 0.82), (0.05, 0.92), (1.3, 0.82)):
            egg(b, STX + dx, STY + 0.05, BED + 0.04, s)

    def build_lantern(b, lit):
        X.candy_cane(b, LX, LY, 0.0, h=LH, r=0.11, hook=1)
        b.ico((LX, LY, 0.16), 0.42, "xm_snow", sub=1, scale_=(1.0, 1.0, 0.4))                 # snow mound
        hx, top = LX + 0.52, LH - 0.2
        X.seg(b, (hx, LY, top + 0.02), (hx, LY, LANT_Z + 0.5), 0.035, "metal", sides=4)         # hanger
        b.cone((hx, LY, LANT_Z + 0.25), 0.33, 0.3, "metal", sides=4, rot=45)                  # roof
        b.cone((hx, LY, LANT_Z + 0.4), 0.2, 0.18, "xm_snow", sides=4, rot=45)                 # snow on the roof
        b.box((hx, LY, LANT_Z + 0.24), (0.46, 0.46, 0.06), "metal")                            # top plate
        b.box((hx, LY, LANT_Z - 0.24), (0.46, 0.46, 0.08), "metal")                            # bottom plate
        for cx in (-0.2, 0.2):
            for cy in (-0.2, 0.2):
                b.box((hx + cx, LY + cy, LANT_Z), (0.06, 0.06, 0.46), "metal")                  # corner posts
        b.cone((hx, LY, LANT_Z - 0.28), 0.1, 0.14, "metal", sides=4, R=rot_xyz(x=180), rot=45)  # finial
        lit.box((hx, LY, LANT_Z), (0.34, 0.34, 0.46), "lit_warm")                             # the glass (glows)

    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        m = bpy.data.materials.get("lit_warm")     # render-only (as hac_christmas_v1.build): amber, not yellow
        bs = m.node_tree.nodes.get("Principled BSDF") if m else None
        if bs and "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = 0.55
        sc = bpy.context.scene
        sc.name = "hac_santa"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        sc.render.fps = FPS
        coll = bpy.data.collections.new("santa_v1")
        sc.collection.children.link(coll)
        B = {p: K.Builder("santa_" + p, PIECES[p][0]) for p in ORDER}
        build_body(B["Body"])
        build_head(B["Head"])
        build_arm(B["ArmR"], 1)
        build_arm(B["ArmL"], -1)
        build_sack(B["Sack"])
        build_stall(B["Stall"])
        build_eggs(B["Eggs"])
        build_lantern(B["Lantern"], B["LanternLit"])
        obs = {}
        for p in ORDER:
            ob = B[p].finish(coll, mats)
            ob["hac_piece"] = p
            ob["hac_rest_loc"] = list(ob.location)
            obs[p] = ob
        return sc, coll, obs

    def stats(obs):
        bpy.context.view_layer.update()
        out, tot = {}, 0
        for p in ORDER:
            ob = obs[p]
            t = sum(len(f.vertices) - 2 for f in ob.data.polygons)
            pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
            lo = [round(min(q[i] for q in pts), 3) for i in range(3)]
            hi = [round(max(q[i] for q in pts), 3) for i in range(3)]
            out[p] = {"tris": t, "lo": lo, "hi": hi}
            tot += t
            print("[santa] %-11s %5d tris  bbox %s .. %s" % (p, t, lo, hi))
        print("[santa] total %d / %d tris" % (tot, BUDGET))
        return out, tot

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
    EASE_TO_BL = {
        "linear": ("LINEAR", "AUTO"), "constant": ("CONSTANT", "AUTO"),
        "sine_in": ("SINE", "EASE_IN"), "sine_out": ("SINE", "EASE_OUT"), "sine_inout": ("SINE", "EASE_IN_OUT"),
        "quad_in": ("QUAD", "EASE_IN"), "quad_out": ("QUAD", "EASE_OUT"), "quad_inout": ("QUAD", "EASE_IN_OUT"),
        "cubic_out": ("CUBIC", "EASE_OUT"), "back_out": ("BACK", "EASE_OUT"),
    }
    BL_TO_EASE = {v: k for k, v in EASE_TO_BL.items()}

    def channelbag_fcurves(action):
        """fcurves of the action's first slot (Blender 4.4+ slotted actions; as hac_hatch_motion_v2.py)"""
        try:
            from bpy_extras import anim_utils
            if len(action.slots) > 0:
                cb = anim_utils.action_get_channelbag_for_slot(action, action.slots[0])
                if cb is not None:
                    return list(cb.fcurves)
        except Exception:
            pass
        return list(getattr(action, "fcurves", []))

    def parent_pieces(obs):
        for p in ORDER:
            par = PIECES[p][1]
            if par:
                obs[p].parent = obs[par]
                obs[p].matrix_parent_inverse = Matrix.Translation(Vector(PIECES[par][0])).inverted()

    def author(obs):
        for clip, fn in CLIPS.items():
            d, loop, tracks = fn()
            for p in ORDER:
                ob = obs[p]
                keys = tracks[p]
                assert keys[0]["t"] == 0 and abs(keys[-1]["t"] - d) < 1e-9, (clip, p)
                act = bpy.data.actions.new("%s.%s" % (clip, p))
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
                    ob.scale = (1, 1, 1)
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

    def assign(obs, clip):
        for p, ob in obs.items():
            act = bpy.data.actions["%s.%s" % (clip, p)]
            ob.animation_data.action = act
            try:
                ob.animation_data.action_slot = act.slots[0]
            except Exception:
                pass

    def read_back():
        """santa_motion.json content, READ BACK from the fcurves (the .blend is the source of truth)"""
        out = {
            "version": 1, "format": MOTION_FORMAT,
            "source": "art/blender/hac_santa_v1.blend (generator %s)" % GEN, "fps": FPS, "units": "studs",
            "axes": "Roblox: +X right, +Y up, -Z front; model space of Assets.Santa (origin = footprint bottom centre)",
            "pose": "local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz)) * CFrame.new(-pivot); "
                    "world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece] "
                    "(parts rest at the model origin)",
            "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)), each channel interpolated separately",
            "scale": "always 1 (kept for the hatch-motion key shape)",
            "ease": "easing of the segment that starts at this key (Signature.luau / HatchSequence names)",
            "order": ORDER,
            "pieces": {p: {"pivot": pivot_rbx(p), "parent": PIECES[p][1]} for p in ORDER},
            "clips": {},
        }
        for clip in CLIPS:
            tracks, d, loop = {}, None, None
            for p in ORDER:
                act = bpy.data.actions["%s.%s" % (clip, p)]
                d, loop = float(act["hac_duration"]), bool(act["hac_loop"])
                fcs = {(fc.data_path, fc.array_index): fc for fc in channelbag_fcurves(act)}
                loc = [fcs[("location", i)] for i in range(3)]
                rot = [fcs[("rotation_euler", i)] for i in range(3)]
                scl = [fcs[("scale", i)] for i in range(3)]
                piv = pivot_rbx(p)
                keys = []
                for j in range(len(loc[0].keyframe_points)):
                    frame = loc[0].keyframe_points[j].co[0]
                    kp = loc[0].keyframe_points[j]
                    ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
                    for fc in loc + rot + scl:
                        k2 = fc.keyframe_points[j]
                        assert abs(k2.co[0] - frame) < 1e-4 and BL_TO_EASE[(k2.interpolation, k2.easing)] == ease
                    pos = bl_to_rbx_pos([fc.keyframe_points[j].co[1] for fc in loc])
                    keys.append({
                        "t": round(frame / FPS, 4),
                        "pos": [round(pos[i] - piv[i], 4) + 0.0 for i in range(3)],
                        "rotDeg": [round(v, 3) + 0.0 for v in bl_to_rbx_rot([fc.keyframe_points[j].co[1] for fc in rot])],
                        "scale": [round(fc.keyframe_points[j].co[1], 4) + 0.0 for fc in scl],
                        "ease": ease,
                    })
                for k in keys:   # -0.0 / float noise -> exact ints where they are whole
                    for f in ("pos", "rotDeg", "scale"):
                        k[f] = [int(v) if v == int(v) else v for v in k[f]]
                tracks[p] = keys
            out["clips"][clip] = {"duration": d, "loop": loop, "tracks": tracks}
        check_motion(out)
        return out

    def rbx_local(p, pos, rot):
        """model-space (Roblox) transform of one piece relative to its parent, from a sampled key"""
        piv = Vector(pivot_rbx(p))
        R = (Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y")
             @ Matrix.Rotation(math.radians(rot[2]), 4, "Z"))
        return Matrix.Translation(piv + Vector(pos)) @ R @ Matrix.Translation(-piv)

    def verify(sc, obs, motion):
        """the game's pose formula on the exported keys == Blender's evaluated object matrices, every frame of every
        clip (checks axes, easing, the hierarchy and the pivots at once); the idle loop closes exactly"""
        worst = 0.0
        Ci = C_BL2RBX.inverted()
        for clip, data in motion["clips"].items():
            assign(obs, clip)
            n = int(round(data["duration"] * FPS))
            for f in range(n + 1):
                sc.frame_set(f)
                t = f / FPS
                world = {}
                for p in ORDER:
                    pos, rot = sample(data["tracks"][p], t)
                    par = PIECES[p][1]
                    world[p] = (world[par] if par else Matrix.Identity(4)) @ rbx_local(p, pos, rot)
                    game_bl = Ci @ world[p] @ C_BL2RBX
                    blend = obs[p].matrix_world @ Matrix.Translation(-Vector(PIECES[p][0]))
                    worst = max(worst, max(abs(game_bl[i][j] - blend[i][j]) for i in range(4) for j in range(4)))
            if data["loop"]:
                sc.frame_set(0)
                a = [obs[p].matrix_world.copy() for p in ORDER]
                sc.frame_set(n)
                b = [obs[p].matrix_world.copy() for p in ORDER]
                gap = max(abs(x[i][j] - y[i][j]) for x, y in zip(a, b) for i in range(4) for j in range(4))
                assert gap < 1e-6, (clip, "loop does not close", gap)
        assert worst < 2e-3, ("export does not match Blender evaluation", worst)
        print("[santa] motion: game pose formula matches Blender on every frame (worst %.6f)" % worst)
        assign(obs, "idle")
        sc.frame_set(0)
        return worst

    # -------------------------------------------------------------- renders
    def render_scene(name, res, night=False, floor=(0.62, 0.64, 0.68)):
        sc = K.new_render_scene(name, res, night=night)
        fl = next(o for o in sc.collection.objects if o.name.startswith(name + "_floor"))   # may be ".001"
        fl.data.materials[0] = K.flat_material("b01_floor_%s" % name, floor)
        sc.collection.children.link(bpy.data.collections["santa_v1"])
        sc.render.fps = FPS
        return sc

    def import_ref(bid="xm_cocoa_stand", x=-9.6, y=0.0):
        """an exported Christmas building, read-only OBJ, back into Blender axes (as hac_christmas_v1.import_reference)"""
        path = os.path.join(PROJ, "art", "export", "christmas_v1", "obj", bid + ".obj")
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=path, forward_axis="Y", up_axis="Z")
        new = [o for o in bpy.data.objects if o not in before]
        fix = Matrix.Translation((x, y, 0)) @ Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
        coll = bpy.data.collections.new("ref_" + bid)
        for ob in new:
            ob.data.transform(fix @ ob.matrix_world)
            ob.matrix_world = Matrix.Identity(4)
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
            for slot in ob.material_slots:
                nm = slot.material.name.split(".")[0] if slot.material else None
                if nm in bpy.data.materials and nm in K.PIDX:
                    slot.material = bpy.data.materials[nm]
        return coll

    def player_box(sc, x, y):
        me = bpy.data.meshes.new("player_box")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((x, y, 2.5), None, (2.0, 1.0, 5.0)))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("b01_player", (0.42, 0.42, 0.45)))
        ob = bpy.data.objects.new("player_box", me)
        sc.collection.objects.link(ob)

    def fov_camera(co, deg):
        co.data.sensor_fit = "VERTICAL"
        co.data.angle_y = math.radians(deg)

    def cam_text(sc, co, text, half_w, half_h, size):
        """a caption in the bottom-left corner of an ORTHO camera's view"""
        cu = bpy.data.curves.new("cap", "FONT")
        cu.body = text
        cu.size = size
        cu.align_x, cu.align_y = "LEFT", "BOTTOM"
        ob = bpy.data.objects.new("cap", cu)
        ob.data.materials.append(K.flat_material("b01_caption", (0.08, 0.1, 0.16), emit=True))
        ob.visible_shadow = False
        ob.parent = co
        ob.location = (-half_w + 0.15, -half_h + 0.12, -3.0)
        sc.collection.objects.link(ob)
        return ob

    def set_emission(v):
        bs = bpy.data.materials["lit_warm"].node_tree.nodes.get("Principled BSDF")
        if bs and "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = v

    def still_render(path, obs, clip, t, res, target, dist, elev, az, lens=50, fov=None, night=False,
                     floor=(0.62, 0.64, 0.68), extra=None):
        assign(obs, clip)
        sc = render_scene("b01_still", res, night=night, floor=floor)
        sc.frame_set(int(round(t * FPS)))
        co = K.persp_camera(sc, target, dist, elev, az, lens=lens)
        if fov:
            fov_camera(co, fov)
        if extra:
            extra(sc)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def grid(rows, path):
        """stitch rows of equally sized tiles (top row first); short rows are padded with white"""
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
                os.remove(p)
            row = np.concatenate(tiles, axis=1)
            width = max(width, row.shape[1])
            arr_rows.append(row)
        padded = []
        for r in arr_rows:
            if r.shape[1] < width:
                r = np.concatenate([r, np.ones((r.shape[0], width - r.shape[1], 4), dtype=np.float32)], axis=1)
            padded.append(r)
        full = np.concatenate(list(reversed(padded)), axis=0)   # image rows run bottom-up
        out = bpy.data.images.new("b01_grid", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return path

    SHEET = {"idle": [0.0, 0.5, 1.0, 1.5, 1.8, 2.0, 2.3, 3.0],
             "greet": [0.0, 0.12, 0.3, 0.45, 0.62, 0.86],
             "sold": [0.0, 0.12, 0.22, 0.36, 0.56, 0.8]}

    def contact_sheet(obs, path, res=(320, 400)):
        rows = []
        for clip, times in SHEET.items():
            assign(obs, clip)
            paths = []
            for i, t in enumerate(times):
                sc = render_scene("b01_tile", res, floor=(0.86, 0.9, 0.94))
                try:
                    sc.eevee.taa_render_samples = 16
                except Exception:
                    pass
                sc.frame_set(int(round(t * FPS)))
                co = K.persp_camera(sc, (SX - 0.2, SY, 2.75), 40.0, 8.0, 18.0)
                co.data.type = "ORTHO"
                co.data.ortho_scale = 7.8
                cam_text(sc, co, "%s %.2fs" % (clip, t), 7.8 * res[0] / res[1] / 2, 7.8 / 2, 0.42)
                p = os.path.join(EVID, "_b01_tile_%s_%d.png" % (clip, i))
                K.do_render(sc, p)
                bpy.data.scenes.remove(sc)
                paths.append(p)
            rows.append(paths)
        assign(obs, "idle")
        return grid(rows, path)

    def renders(obs):
        os.makedirs(EVID, exist_ok=True)
        out = []
        out.append(still_render(os.path.join(EVID, "B01_front34_20studs.png"), obs, "idle", 2.15, (1400, 1050),
                                (0.2, 0.0, 2.3), 20.0, 14.0, 28.0))
        out.append(still_render(os.path.join(EVID, "B01_rest_front.png"), obs, "idle", 0.0, (1400, 1050),
                                (0.2, 0.0, 2.3), 20.0, 6.0, 0.0))
        out.append(still_render(os.path.join(EVID, "B01_far40_game_fov70.png"), obs, "idle", 0.0, (1280, 720),
                                (0.0, 0.0, 2.5), 40.0, 18.0, 20.0, fov=70, floor=(0.86, 0.9, 0.94)))

        def scale_extra(sc):
            sc.collection.children.link(import_ref())
            player_box(sc, 5.6, 1.2)
        out.append(still_render(os.path.join(EVID, "B01_scale_player_building.png"), obs, "idle", 0.0, (1800, 900),
                                (-3.6, 0.0, 3.2), 34.0, 12.0, 10.0, extra=scale_extra))
        set_emission(3.0)

        def night_extra(sc):
            pl = bpy.data.lights.new("b01_lantern_light", "POINT")
            pl.energy = 400.0
            pl.color = (1.0, 0.72, 0.42)
            pl.shadow_soft_size = 0.2
            po = bpy.data.objects.new("b01_lantern_light", pl)
            po.location = (LX + 0.52, LY, LANT_Z)
            sc.collection.objects.link(po)
        out.append(still_render(os.path.join(EVID, "B01_night_lantern.png"), obs, "idle", 2.15, (1400, 1050),
                                (0.2, 0.0, 2.3), 20.0, 14.0, 28.0, night=True, extra=night_extra))
        set_emission(0.55)
        out.append(contact_sheet(obs, os.path.join(EVID, "B01_clips_contact_sheet.png")))
        for c in list(bpy.data.collections):
            if c.name.startswith("ref_"):
                for ob in list(c.objects):
                    bpy.data.objects.remove(ob, do_unlink=True)
                bpy.data.collections.remove(c)
        return out

    def save_blend(sc):
        if bpy.context.window:
            bpy.context.window.scene = sc
        sc.frame_start, sc.frame_end = 0, int(4.0 * FPS)
        sc.frame_set(0)
        bpy.context.preferences.filepaths.save_version = 0      # no .blend1: only the .blend is written
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)

    def main(mode):
        sc, coll, obs = build()
        st, tot = stats(obs)
        result = {"tris": tot, "pieces": {p: st[p]["tris"] for p in ORDER}}
        if mode == "stats":
            return result
        if mode == "all":
            build_info = export(sc, obs)
            man = convert(build_info)
            result.update({"santaHeight": man["santaHeight"], "size": man["size"]})
        parent_pieces(obs)
        author(obs)
        motion = read_back()
        result["motionWorst"] = verify(sc, obs, motion)
        if mode == "all":
            write_text(MOTION_JSON, json.dumps(motion, indent=1) + "\n")
            write_text(MOTION_LUAU, motion_luau(motion))
            check()
        result["renders"] = renders(obs)
        if mode == "all":
            save_blend(sc)
        return result


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[santa] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
