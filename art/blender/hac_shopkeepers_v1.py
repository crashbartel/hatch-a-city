"""Hatch a City - Egg Shop shopkeepers v1 (M12 worker B35): two avatar-height vendor NPCs for the Egg Shop,
"standard" (Standard Eggs: pink shirt, cream apron, coral headband, an egg basket on the left arm) and "premium"
(Premium Eggs: deep purple vest, gold bow tie and buttons, a small top hat, a velvet cushion with a golden egg).
Contract: docs/M12_CONTRACT.md (change 4). Report: docs/m12/B35_shopkeepers.md. NOT imported into Studio by its author.
Pipeline copied from art/blender/hac_santa_v1.py (M11 B01): same kit, palette texture, .mesh v2.00, manifest and
motion formats; one model per vendor instead of one Santa.

Pieces per vendor (one object = one .mesh; origin of the MODEL = ground between the feet, front = Blender +Y =
Roblox -Z, 1 unit = 1 stud). Every piece's object origin sits on its JOINT (pivot); exported vertices stay in model
space (a Part at the model origin, PivotOffset = pivot, as studio/ImportSanta.luau).
  Body   shoes, legs, torso, apron / vest, bow tie   pivot: ground between the feet   parent: -
  Head   head, hair, face, headband / top hat        pivot: neck                      parent: Body
  ArmR   right arm (waves / presents)                pivot: right shoulder            parent: Body
  ArmL   left arm + its prop (basket / cushion)      pivot: left shoulder             parent: Body

Clips per vendor (authored as Blender actions "<vendor>.<clip>.<Piece>", read back from the fcurves, Roblox axes):
  idle   6.0 s loop  (breathing, weight shift; standard: one small wave; premium: a presenting gesture + nod)
  greet  1.2 s once  (standard: bounce + bigger wave; premium: a small bow, hand to chest); starts and ends at rest
  key = {t, pos, rotDeg, scale (always 1), ease}: the SantaMotionData key format.

Run HEADLESS only (one job at a time; the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_shopkeepers_v1.py -- <mode>
Modes: stats   build + stats only
       all     build, export OBJ / FBX, convert .mesh v2.00 + manifest, author clips, export shopkeepers_motion.json
               + drafts (docs/m12/drafts/ShopkeepersMotionData.luau, ShopkeepersManifest.luau), renders, save .blend
       look    build + clips + renders only (nothing exported)
Plain Python 3:
  python art/blender/hac_shopkeepers_v1.py --check   re-read every .mesh, the motion json and both drafts
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only, re-pointed below (never edited)

SET = "shopkeepers_v1"
GEN = "art/blender/hac_shopkeepers_v1.py"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-17", "m12")
DRAFTS = os.path.join(PROJ, "docs", "m12", "drafts")
BLEND = os.path.join(HERE, "hac_shopkeepers_v1.blend")
MANIFEST = os.path.join(EXPORT, "manifest.json")
MOTION_JSON = os.path.join(EXPORT, "shopkeepers_motion.json")
MANIFEST_LUAU = os.path.join(DRAFTS, "ShopkeepersManifest.luau")
MOTION_LUAU = os.path.join(DRAFTS, "ShopkeepersMotionData.luau")
OBJ = os.path.join(EXPORT, "obj", "shopkeepers_v1.obj")
FBX = os.path.join(EXPORT, "fbx", "shopkeepers_v1.fbx")
RBX = os.path.join(EXPORT, "rbxmesh")
PALETTE_FILE = "hac_shopkeepers_palette.png"
MESH_PREFIX = "rbxasset://HAC/shopkeepers_v1/"
FORMAT = "hac-shopkeepers-v1/1"
MOTION_FORMAT = "hac-shopkeepers-motion/1"
BUDGET = 2000                          # per vendor (Santa himself, without his stall, is about 1,150)
HEIGHT = (5.05, 5.35)                  # overall height incl. bun / top hat (a default avatar is about 5.2)
VENDORS = ["standard", "premium"]
LABELS = {"standard": "Standard Eggs", "premium": "Premium Eggs"}

# ------------------------------------------------------------------ palette: suburban columns 0..38 + shopkeeper columns
SHOP_COLOURS = [
    ("sk_pink", "F48FB1", False),         # standard: shirt
    ("sk_pink_deep", "D9667F", False),    # standard: apron trim, pocket, rolled cuffs
    ("sk_cream", "FFF2DC", False),        # standard: apron
    ("sk_coral", "E8505B", False),        # standard: headband (the Egg Shop awning colour, BuildStreet awningA)
    ("sk_cheek", "F29A8E", False),        # cheeks
    ("sk_nose", "F0A97E", False),         # nose (standard)
    ("sk_mouth", "B04A5A", False),        # smile
    ("pm_purple", "5A2D82", False),       # premium: vest
    ("pm_purple_dark", "3B1E57", False),  # premium: trousers, top hat
    ("pm_velvet", "7B3FA6", False),       # premium: cushion
    ("pm_gold", "F0C04A", False),         # premium: bow tie, buttons, hat band, egg, tassels
    ("pm_gold_dark", "C08A2E", False),    # premium: gold undersides, watch chain
    ("pm_skin", "C98B63", False),         # premium: skin
    ("pm_hair", "3A2A25", False),         # premium: hair, moustache
]
assert len(K.PALETTE) == 39 and K.PALETTE[38][0] == "lit_warm", "suburban palette changed"
K.PALETTE = list(K.PALETTE) + SHOP_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS == 64
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9

# ------------------------------------------------------------------ layout (Blender design studs, per vendor model)
SHX = 0.78                   # shoulder x
SHZ = 2.9                    # shoulder height
NECK = 3.05
HC = (0.0, 0.04, 4.2)        # head centre
HR = 0.66                    # head radius
ARM_OUT = 14.0               # rest angle of hanging arms away from the body (degrees)
CUSHION_D = (0.1, 0.72, -0.69)   # premium ArmL points forward-down: holds the cushion out in front

ORDER = ["Body", "Head", "ArmR", "ArmL"]   # parents first
PIECES = {   # name: (pivot (Blender), parent, group)
    "Body": ((0.0, 0.0, 0.0), None, "Anim"),
    "Head": ((0.0, 0.0, NECK), "Body", "Anim"),
    "ArmR": ((SHX, 0.0, SHZ), "Body", "Anim"),
    "ArmL": ((-SHX, 0.0, SHZ), "Body", "Anim"),
}
assert list(PIECES) == ORDER and all(PIECES[n][1] is None or ORDER.index(PIECES[n][1]) < ORDER.index(n) for n in ORDER)


def oname(v, p):
    return "sk_%s_%s" % (v, p)


# ------------------------------------------------------------------ axes (as art/blender/hac_santa_v1.py)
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
# Signs (CFrame.Angles about the joint): Body / Head rx < 0 lean the top forward (-Z); a HANGING arm swings forward
# with rx > 0; ArmR rz > 0 raises it out to the side, ArmL rz < 0 does the same on the left.
FPS = 100
EASES = ("linear", "constant", "sine_in", "sine_out", "sine_inout", "quad_in", "quad_out", "quad_inout",
         "cubic_out", "back_out")


def key(t, pos=(0, 0, 0), rot=(0, 0, 0), ease="sine_inout"):
    assert ease in EASES, ease
    return {"t": t, "pos": list(pos), "rotDeg": list(rot), "scale": [1, 1, 1], "ease": ease}


UP_R = -10   # a raised arm leans a little forward


def clip_standard_idle():
    d = 6.0
    return d, True, {
        "Body": [key(0.0), key(1.5, rot=(0.8, 0, 1.5)), key(3.0), key(4.5, rot=(0.8, 0, -1.5)), key(d)],
        "Head": [key(0.0), key(1.0, pos=(0, 0.03, 0)), key(2.0),
                 key(2.6, pos=(0, 0.02, 0), rot=(2, 0, -6)), key(3.6, pos=(0, 0.02, 0), rot=(2, 0, -6)),
                 key(4.4, pos=(0, 0.03, 0)), key(d)],
        "ArmR": [key(0.0), key(2.2, pos=(0, 0.02, 0), rot=(0, 0, 4), ease="quad_out"),
                 key(2.55, rot=(UP_R, 0, 128)), key(2.8, rot=(UP_R, 0, 108)), key(3.05, rot=(UP_R, 0, 130)),
                 key(3.3, rot=(UP_R, 0, 108)), key(3.55, rot=(UP_R, 0, 126), ease="sine_in"),
                 key(3.9, rot=(-4, 0, 50), ease="sine_out"), key(4.3), key(d)],
        "ArmL": [key(0.0), key(1.5, pos=(0, 0.02, 0), rot=(2, 0, -2)), key(3.0),
                 key(4.5, pos=(0, 0.02, 0), rot=(-2, 0, -2)), key(d)],
    }


def clip_standard_greet():
    d = 1.2
    return d, False, {
        "Body": [key(0.0), key(0.12, rot=(-3, 0, 0), ease="quad_out"), key(0.3, pos=(0, 0.15, 0), rot=(2, 0, 0),
                 ease="quad_in"), key(0.48, ease="quad_out"), key(0.6, pos=(0, 0.04, 0), ease="quad_in"),
                 key(0.7), key(d)],
        "Head": [key(0.0), key(0.3, rot=(5, 0, -8)), key(0.9, rot=(3, 0, -9)), key(d)],
        "ArmR": [key(0.0, ease="quad_out"), key(0.22, rot=(UP_R, 0, 150)), key(0.38, rot=(UP_R, 0, 122)),
                 key(0.54, rot=(UP_R, 0, 152)), key(0.7, rot=(UP_R, 0, 122)), key(0.86, rot=(UP_R, 0, 148)),
                 key(d)],
        "ArmL": [key(0.0), key(0.3, rot=(4, 0, -3)), key(0.9, rot=(4, 0, -3)), key(d)],
    }


def clip_premium_idle():
    d = 6.0
    return d, True, {
        "Body": [key(0.0), key(1.5, rot=(0.6, 0, 1.0)), key(3.0), key(4.5, rot=(0.6, 0, -1.0)), key(d)],
        "Head": [key(0.0), key(1.2, pos=(0, 0.03, 0)), key(2.3),
                 key(2.8, rot=(-6, 0, 3)), key(3.6, rot=(-6, 0, 3)), key(4.2, pos=(0, 0.03, 0)), key(d)],
        "ArmR": [key(0.0), key(2.0), key(2.6, rot=(38, 0, 16), ease="sine_inout"), key(3.0, rot=(40, 0, 20)),
                 key(3.5, rot=(38, 0, 16)), key(4.2), key(d)],
        "ArmL": [key(0.0), key(1.5, pos=(0, 0.02, 0)), key(3.0), key(4.5, pos=(0, 0.02, 0)), key(d)],
    }


def clip_premium_greet():
    d = 1.2
    return d, False, {
        "Body": [key(0.0), key(0.35, rot=(-8, 0, 0)), key(0.7, rot=(-8, 0, 0)), key(1.05), key(d)],
        "Head": [key(0.0), key(0.35, rot=(-8, 0, 0)), key(0.75, rot=(-8, 0, 0)), key(1.1), key(d)],
        "ArmR": [key(0.0), key(0.35, rot=(52, 0, -22)), key(0.7, rot=(52, 0, -22)), key(1.05), key(d)],
        "ArmL": [key(0.0), key(0.35, rot=(8, 0, 0)), key(0.7, rot=(8, 0, 0)), key(1.05), key(d)],   # cushion stays level
    }


CLIPS = {
    "standard": {"idle": clip_standard_idle, "greet": clip_standard_greet},
    "premium": {"idle": clip_premium_idle, "greet": clip_premium_greet},
}
CLIP_NAMES = ("idle", "greet")


def ease_fn(name, u):
    """the evaluator's easings (same maths as art/blender/hac_santa_v1.py / Signature.luau EASE)"""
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
    assert m["format"] == MOTION_FORMAT and list(m["vendors"]) == VENDORS
    for v, vm in m["vendors"].items():
        assert vm["order"] == ORDER and set(vm["clips"]) == set(CLIP_NAMES), v
        for name, clip in vm["clips"].items():
            assert set(clip["tracks"]) == set(ORDER), (v, name)
            for piece, keys in clip["tracks"].items():
                ts = [k["t"] for k in keys]
                assert ts == sorted(ts) and ts[0] == 0 and abs(ts[-1] - clip["duration"]) < 1e-9, (v, name, piece)
                for k in keys:
                    assert k["ease"] in EASES and k["scale"] == [1, 1, 1], (v, name, piece, k)
                first, last = keys[0], keys[-1]
                assert first["pos"] == last["pos"] and first["rotDeg"] == last["rotDeg"], (v, name, piece, "not closed")
                assert first["pos"] == [0, 0, 0] and first["rotDeg"] == [0, 0, 0], (v, name, piece, "not from rest")
        assert vm["clips"]["idle"]["loop"] and not vm["clips"]["greet"]["loop"], v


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
    w("-- GENERATED by art/blender/hac_shopkeepers_v1.py from art/export/shopkeepers_v1/shopkeepers_motion.json (authored")
    w("-- as Blender actions in art/blender/hac_shopkeepers_v1.blend). Do not edit by hand: change the generator and re-run.")
    w("-- DRAFT (M12 B35): docs/m12/drafts/ShopkeepersMotionData.luau, to be moved into src/client by the shop worker.")
    w("-- One table per vendor key (Tuning.SHOP[key].vendor), each in the SantaMotionData shape (order, pieces, clips),")
    w("-- so Santa.luau's poseSanta / poseAll logic works on it unchanged. Roblox axes, studs, model space of")
    w("-- ReplicatedStorage.HAC.Assets.Shopkeepers.<vendor> (origin = ground between the feet, front -Z).")
    w("-- key = { t, pos (offset of the pivot from rest, in the parent's frame), rotDeg (CFrame.Angles about the pivot),")
    w("--         scale (always 1), ease (of the segment that starts at this key) }; values clamp outside the keys.")
    w("-- Pose (each frame, `order` order): local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz))")
    w("--   * CFrame.new(-pivot); world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece]")
    w("--   (every part rests at the model origin; see docs/m12/B35_shopkeepers.md).")
    w("")
    w("return {")
    w(f"\tversion = {m['version']},")
    w(f"\tfps = {m['fps']},")
    for v in VENDORS:
        vm = m["vendors"][v]
        w(f"\t{v} = {{")
        w("\t\torder = { " + ", ".join(f'"{p}"' for p in vm["order"]) + " },")
        w("\t\tpieces = {")
        for p in vm["order"]:
            pc = vm["pieces"][p]
            par = f'"{pc["parent"]}"' if pc["parent"] else "nil"
            w(f"\t\t\t{p} = {{ pivot = {vec(pc['pivot'])}, parent = {par} }},")
        w("\t\t},")
        w("\t\tclips = {")
        for c in CLIP_NAMES:
            clip = vm["clips"][c]
            w(f"\t\t\t{c} = {{")
            w(f"\t\t\t\tduration = {num(clip['duration'])},")
            w(f"\t\t\t\tloop = {'true' if clip['loop'] else 'false'},")
            w("\t\t\t\ttracks = {")
            for p in vm["order"]:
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
    return ("-- GENERATED by art/blender/hac_shopkeepers_v1.py from art/export/shopkeepers_v1/manifest.json. Do not edit by hand.\n"
            "-- DRAFT (M12 B35): docs/m12/drafts/ShopkeepersManifest.luau; the shop worker copies it to studio/ShopkeepersManifest.luau.\n"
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
    want = {oname(v, p): (v, p) for v in VENDORS for p in ORDER}
    assert set(by_name) == set(want), set(by_name) ^ set(want)
    os.makedirs(RBX, exist_ok=True)
    for old in os.listdir(RBX):
        if old.endswith(".mesh"):
            os.remove(os.path.join(RBX, old))
    pal = {n: (i, h, e) for i, (n, h, e) in enumerate(K.PALETTE)}
    man = {
        "format": FORMAT, "set": SET, "generator": "%s + art/blender/hac_suburban_kit.py (read-only, re-pointed) "
        "(Blender %s)" % (GEN, build["blender"]),
        "axes": "Roblox axes, studs: +Y up, front faces -Z (Blender +Y); origin of each vendor model = ground between "
                "the feet; vertices are in MODEL space (not recentred): every Part rests at the model origin, "
                "PivotOffset = pivot",
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
        "budget": BUDGET, "motion": "shopkeepers_motion.json",
        "palette": [{"name": n, "hex": "#" + h, "column": i, "emissive": e} for i, (n, h, e) in enumerate(K.PALETTE)],
        "vendors": {},
    }
    total = 0
    for v in VENDORS:
        vm = {"label": LABELS[v], "order": ORDER, "pieces": {}}
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        for p in ORDER:
            on = oname(v, p)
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
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
            tot += info["faces"]
            hx = pal[cols[0]][1]
            vm["pieces"][p] = {
                "mesh": on + ".mesh", "parent": PIECES[p][1], "group": PIECES[p][2],
                "pivot": pivot_rbx(p), "tris": info["faces"], "verts": info["verts"], "bbox": [lo, hi],
                "emissive": False, "starStage": 0, "colours": cols,
                "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)],
            }
        vm["height"] = round(HI[1], 3)
        vm["tris"] = tot
        vm["bbox"] = [[round(x, 3) for x in LO], [round(x, 3) for x in HI]]
        vm["size"] = [round(h - l, 3) for l, h in zip(LO, HI)]
        man["vendors"][v] = vm
        total += tot
    man["tris"] = total
    check_manifest_dict(man)
    write_text(MANIFEST, json.dumps(man, indent=1) + "\n")
    write_text(MANIFEST_LUAU, manifest_luau(man))
    return man


def check_manifest_dict(man):
    assert list(man["vendors"]) == VENDORS
    for v, vm in man["vendors"].items():
        lo, hi = vm["bbox"]
        assert vm["tris"] <= BUDGET, (v, "tris", vm["tris"])
        assert lo[1] >= -0.02 and abs(vm["pieces"]["Body"]["bbox"][0][1]) < 0.03, (v, "ground contact", lo)
        assert HEIGHT[0] <= vm["height"] <= HEIGHT[1], (v, "height", vm["height"])
        assert max(abs(lo[0]), hi[0]) <= 1.8 and max(abs(lo[2]), hi[2]) <= 1.8, (v, "footprint", lo, hi)


def check():
    base = K._load_rbx_tool()
    man = json.load(open(MANIFEST, encoding="utf-8"))
    assert man["format"] == FORMAT
    total = 0
    for v in VENDORS:
        vm = man["vendors"][v]
        assert vm["order"] == ORDER
        tot = 0
        for p in ORDER:
            o = vm["pieces"][p]
            path = os.path.join(RBX, o["mesh"])
            info = base.check_mesh(path)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36 and K.signed_volume(path) > 0, (v, p)
            uvs, rf = K.read_mesh_uvs(path)
            assert {int(uvs[i][0] * K.COLS) for f in rf for i in f} == {K.PIDX[c] for c in o["colours"]}, (v, p)
            tot += o["tris"]
            print("  %-8s %-5s %5d tris  pivot %-22s parent %s" % (v, p, o["tris"], o["pivot"], o["parent"]))
        assert tot == vm["tris"]
        total += tot
        print("  %-8s total %d tris, height %.2f, size %s" % (v, tot, vm["height"], vm["size"]))
    assert total == man["tris"]
    check_manifest_dict(man)
    assert open(MANIFEST_LUAU, encoding="utf-8").read() == manifest_luau(man), "ShopkeepersManifest.luau out of sync"
    m = json.load(open(MOTION_JSON, encoding="utf-8"))
    check_motion(m)
    assert open(MOTION_LUAU, encoding="utf-8").read() == motion_luau(m), "ShopkeepersMotionData.luau out of sync"
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    print("[shopkeepers] check OK: %d vendors x %d pieces, %d tris" % (len(VENDORS), len(ORDER), total))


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

    def seg(b, p0, p1, r, mat, sides=6):
        """cylinder from p0 to p1 (as hac_christmas_v1.seg)"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        b.cyl(p0, r, d.length, mat, sides=sides, R=Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix())

    def arm(b, P, d, sleeve, cuff, hand, sleeve_len, cuff_at, skin_fore=None):
        """arm from shoulder P along unit vector d: shoulder ball, sleeve, cuff band, (bare forearm), hand + thumb.
        Returns the hand centre."""
        P, d = Vector(P), Vector(d).normalized()
        R = Vector((0, 0, 1)).rotation_difference(d).to_matrix()
        b.ico(P, 0.27, sleeve, sub=1)
        b.cyl(P, 0.24, sleeve_len, sleeve, sides=8, r2=0.2, R=R)
        b.cyl(P + d * cuff_at, 0.25, 0.13, cuff, sides=8, R=R)
        if skin_fore:
            b.cyl(P + d * (sleeve_len - 0.02), 0.16, 1.0 - sleeve_len, skin_fore, sides=8, r2=0.15, R=R)
        H = P + d * 1.16
        b.ico(H, 0.19, hand, sub=1, scale_=(1.0, 0.85, 1.12), R=R)
        b.ico(P + d * 1.06 + Vector((0, 0.15, 0)), 0.08, hand, sub=1)
        return H

    def hang(side):
        a = math.radians(ARM_OUT)
        return (side * math.sin(a), 0.0, -math.cos(a))

    def small_egg(b, c, r, mat, under=None):
        b.ico(c, r, mat, sub=2, scale_=(1.0, 1.0, 1.3), under=under)

    def legs_and_shoes(b, leg, shoe):
        for side in (-1, 1):
            x = side * 0.3
            b.cbox(x, 0.08, 0.42, 0.68, 0.0, 0.28, shoe, c=0.12)
            b.cyl((x, 0.0, 0.22), 0.23, 1.0, leg, sides=8)

    F10 = math.cos(math.pi / 10)    # 10-gon apothem factor (a flat face points along +Y)

    def torso(b, lower, upper):
        b.cyl((0, 0, 1.1), 0.6, 0.76, lower, sides=10, r2=0.64)
        b.cyl((0, 0, 1.85), 0.64, 1.22, upper, sides=10, r2=0.5)

    def front_y(z):
        """y of the torso's front face at height z (Body frustums above)"""
        r = 0.6 + (z - 1.1) / 0.76 * 0.04 if z < 1.85 else 0.64 - (z - 1.85) / 1.22 * 0.14
        return r * F10

    HEAD_DROP = 0.1

    def drop_head(b):
        """the head is authored around HC; it sits HEAD_DROP lower on the neck (closes the neck gap)"""
        bmesh.ops.translate(b.bm, vec=(0, 0, -HEAD_DROP), verts=b.bm.verts)

    def face(b, skin, nose, cheeks=True):
        cx, cy, cz = HC
        for s in (-1, 1):
            b.box((s * 0.22, cy + 0.62, 4.27), (0.11, 0.12, 0.17), "eye")                       # eyes
            if cheeks:
                b.ico((s * 0.37, cy + 0.55, 4.02), 0.11, "sk_cheek", sub=1, scale_=(1, 0.6, 0.8))
        b.ico((0, cy + 0.68, 4.12), 0.1, nose, sub=1)                                            # nose
        b.box((0, cy + 0.6, 3.9), (0.2, 0.08, 0.05), "sk_mouth")                                 # smile
        for s in (-1, 1):
            b.box((s * 0.14, cy + 0.59, 3.93), (0.12, 0.08, 0.05), "sk_mouth", rot_xyz(y=-s * 30))

    # -------------------------------------------------------------- standard: pink shirt, cream apron, basket
    def std_body(b):
        legs_and_shoes(b, "door_navy", "wood_dark")
        torso(b, "sk_pink", "sk_pink")
        b.cyl((0, 0, 2.98), 0.44, 0.3, "trim_white", sides=10, r2=0.32)                          # collar
        b.cyl((0, 0, 3.0), 0.22, 0.55, "skin", sides=8)                                          # neck (into the head)
        # apron: skirt (hangs in front of the legs), waist band, bib, pocket, trims
        y0, y1 = front_y(1.1) + 0.06, front_y(1.85) + 0.05
        X0 = (0, y0 + 0.02, 0.72)
        b.box(((0, (y0 + y1) / 2 + 0.01, (0.72 + 1.92) / 2)), (1.12, 0.08, 1.2), "sk_cream",
              rot_xyz(x=-math.degrees(math.atan2(y1 - y0, 1.2))))
        b.box((0, X0[1] - 0.005, 0.76), (1.16, 0.1, 0.1), "sk_pink_deep")                         # hem trim
        b.box((0, y0 + 0.07, 1.32), (0.5, 0.05, 0.32), "sk_pink_deep")                            # pocket
        b.ico((0, y0 + 0.11, 1.32), 0.07, "sk_cream", sub=1)                                      # egg in the pocket
        b.cyl((0, 0, 1.86), 0.67, 0.13, "sk_pink_deep", sides=10)                                 # apron tie band
        yb0, yb1 = front_y(1.95) + 0.05, front_y(2.8) + 0.05
        b.box((0, (yb0 + yb1) / 2, 2.38), (0.72, 0.08, 0.9), "sk_cream",
              rot_xyz(x=math.degrees(math.atan2(yb0 - yb1, 0.9))))
        b.box((0, yb1 + 0.01, 2.8), (0.74, 0.1, 0.07), "sk_pink_deep")                            # bib top trim
        for s in (-1, 1):                                                                          # straps over the shoulders
            K_ = (s * 0.3, yb1 - 0.02, 2.82)
            beam(b, K_, (s * 0.42, 0.0, 3.07), 0.12, 0.06, "sk_cream")
        b.cyl((0, -0.62 * F10 - 0.02, 1.88), 0.12, 0.13, "sk_pink_deep", sides=6,
              R=rot_xyz(x=90))                                                                     # bow knot at the back

    def std_head(b):
        cx, cy, cz = HC
        b.sphere(HC, HR, "skin", u=8, vseg=6)
        b.ico((0, cy - 0.04, 4.38), 0.64, "hair", sub=2, scale_=(1.1, 1.0, 0.85))                # hair cap
        for s in (-1, 1):
            b.ico((s * 0.5, cy + 0.08, 4.4), 0.24, "hair", sub=1, scale_=(0.8, 1.2, 1.0))        # side fringe
        b.ico((0, cy - 0.28, 4.96), 0.26, "hair", sub=2)                                          # bun
        b.cyl((0, cy, 4.4), 0.75, 0.16, "sk_coral", sides=10, r2=0.73)                             # headband
        b.cone((0.0, cy - 0.68, 4.48), 0.14, 0.3, "sk_coral", sides=5, R=rot_xyz(x=120))          # headband knot tails
        face(b, "skin", "sk_nose")
        drop_head(b)

    def std_arm_r(b):
        arm(b, PIECES["ArmR"][0], hang(1), "sk_pink", "sk_pink_deep", "skin", 0.5, 0.42, skin_fore="skin")

    def std_arm_l(b):
        H = arm(b, PIECES["ArmL"][0], hang(-1), "sk_pink", "sk_pink_deep", "skin", 0.5, 0.42, skin_fore="skin")
        # egg basket hanging from the hand (handle through the fist, along Y)
        bx, by, top = H.x - 0.12, H.y, H.z - 0.5
        b.cyl((bx, by, top - 0.42), 0.34, 0.42, "shingle_honey", sides=8, r2=0.46)                # basket
        b.cyl((bx, by, top - 0.06), 0.48, 0.1, "porch_wood", sides=8)                              # rim
        b.cyl((bx, by, top - 0.3), 0.42, 0.08, "porch_wood", sides=8, r2=0.43)                     # weave band
        for (ex, ey, c) in ((-0.17, 0.08, "flower_pink"), (0.15, 0.12, "flower_yellow"), (0.0, -0.15, "glass_light")):
            small_egg(b, (bx + ex, by + ey, top + 0.08), 0.17, c)
        pts = [Vector((bx, by - 0.44, top - 0.02)), Vector((bx, by - 0.36, top + 0.32)),
               Vector((bx + 0.06, by, H.z - 0.04)), Vector((bx, by + 0.36, top + 0.32)),
               Vector((bx, by + 0.44, top - 0.02))]
        for a, c in zip(pts, pts[1:]):
            seg(b, a, c, 0.045, "porch_wood")

    # -------------------------------------------------------------- premium: purple vest, gold, top hat, cushion
    def prem_body(b):
        legs_and_shoes(b, "pm_purple_dark", "eye")
        torso(b, "pm_purple", "pm_purple")
        b.cyl((0, 0, 2.96), 0.46, 0.34, "trim_white", sides=10, r2=0.33)                        # high shirt collar
        b.cyl((0, 0, 3.0), 0.22, 0.55, "pm_skin", sides=8)                                       # neck (into the head)
        # white shirt front (a V down the vest) + gold buttons + vest points at the hem
        y_top, y_bot = front_y(3.0) + 0.02, front_y(2.15) + 0.02
        prof = [(-0.3, 3.0), (0.3, 3.0), (0.0, 2.15)]
        M = Matrix.Translation((0, 0, 0))
        vs = b.prism_y(prof, y_bot - 0.03, y_bot + 0.05, "trim_white", M)
        # tilt the V onto the tapering chest: shear its top back
        for v in vs:
            v.co.y -= (v.co.z - 2.15) / 0.85 * (y_bot - y_top)
        for z in (1.35, 1.65, 1.95):
            b.ico((0, front_y(z) + 0.04, z), 0.07, "pm_gold", sub=1)                              # buttons
        for s in (-1, 1):
            b.cone((s * 0.18, front_y(1.1) + 0.02, 1.12), 0.14, 0.22, "pm_purple", sides=4,
                   R=rot_xyz(x=180), rot=45)                                                      # vest points
            b.box((s * 0.36, front_y(1.55) + 0.03, 1.55), (0.26, 0.05, 0.05), "pm_gold_dark")     # pocket welts
        # watch chain from the middle button to the left pocket
        pts = [Vector((0, front_y(1.65) + 0.05, 1.65)), Vector((-0.17, front_y(1.5) + 0.07, 1.5)),
               Vector((-0.34, front_y(1.56) + 0.06, 1.57))]
        for a, c in zip(pts, pts[1:]):
            seg(b, a, c, 0.025, "pm_gold_dark", sides=4)
        # bow tie
        yb = front_y(3.0) + 0.1
        for s in (-1, 1):
            b.cone((s * 0.28, yb, 3.08), 0.11, 0.2, "pm_gold", sides=4, R=rot_xyz(y=-s * 90), rot=45)
        b.box((0, yb + 0.02, 3.08), (0.09, 0.09, 0.09), "pm_gold_dark")

    def prem_head(b):
        cx, cy, cz = HC
        b.sphere(HC, HR, "pm_skin", u=8, vseg=6)
        b.ico((0, cy - 0.14, 4.32), 0.62, "pm_hair", sub=2, scale_=(1.1, 0.95, 0.85))            # short hair
        for s in (-1, 1):
            b.box((s * 0.62, cy + 0.1, 4.12), (0.1, 0.22, 0.3), "pm_hair")                        # sideburns
            b.ico((s * 0.17, cy + 0.6, 3.97), 0.12, "pm_hair", sub=1, scale_=(1.6, 0.7, 0.6),
                  R=rot_xyz(y=s * 12))                                                             # moustache
            b.ico((s * 0.36, cy + 0.53, 4.04), 0.06, "pm_hair", sub=1)                             # curled tips
            b.box((s * 0.22, cy + 0.6, 4.46), (0.2, 0.08, 0.05), "pm_hair", rot_xyz(y=s * 8))      # brows (kind tilt)
        face(b, "pm_skin", "pm_skin", cheeks=False)
        # small top hat, tipped a little to his right
        Rh = rot_xyz(y=8)
        base = Vector((0.03, cy - 0.04, 4.68))
        b.cyl(base, 0.6, 0.06, "pm_purple_dark", sides=10, R=Rh)                                  # brim
        b.cyl(base + Rh @ Vector((0, 0, 0.05)), 0.4, 0.5, "pm_purple_dark", sides=10, r2=0.43, R=Rh)   # crown
        b.cyl(base + Rh @ Vector((0, 0, 0.06)), 0.42, 0.11, "pm_gold", sides=10, R=Rh)            # gold band
        drop_head(b)

    def prem_arm_r(b):
        H = arm(b, PIECES["ArmR"][0], hang(1), "trim_white", "pm_purple", "pm_skin", 0.95, 0.8)
        b.ico(Vector(PIECES["ArmR"][0]) + Vector(hang(1)) * 0.86 + Vector((0, 0.22, 0)), 0.05, "pm_gold", sub=1)

    def prem_arm_l(b):
        d = Vector(CUSHION_D).normalized()
        H = arm(b, PIECES["ArmL"][0], d, "trim_white", "pm_purple", "pm_skin", 0.95, 0.8)
        cx, cy, cz = H.x + 0.08, H.y + 0.1, H.z + 0.16
        b.cbox(cx, cy, 0.68, 0.68, cz, cz + 0.12, "pm_velvet", c=0.14)                            # cushion
        b.cbox(cx, cy, 0.56, 0.56, cz + 0.12, cz + 0.2, "pm_velvet", c=0.12)                      # puffy top
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.ico((cx + sx * 0.33, cy + sy * 0.33, cz + 0.02), 0.06, "pm_gold", sub=1)        # tassel knots
                b.cone((cx + sx * 0.35, cy + sy * 0.35, cz - 0.16), 0.05, 0.16, "pm_gold", sides=4)   # tassels
        ez = cz + 0.2
        small_egg(b, (cx, cy, ez + 0.27), 0.22, "pm_gold", under="pm_gold_dark")                 # the golden egg
        b.cyl((cx, cy, ez + 0.22), 0.235, 0.08, "pm_purple", sides=10)                             # sash
        b.ico((cx, cy + 0.23, ez + 0.26), 0.05, "glass_light", sub=1)                              # gem

    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1, cross-section w x h (as hac_christmas_v1.beam)"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    BUILD = {
        "standard": {"Body": std_body, "Head": std_head, "ArmR": std_arm_r, "ArmL": std_arm_l},
        "premium": {"Body": prem_body, "Head": prem_head, "ArmR": prem_arm_r, "ArmL": prem_arm_l},
    }

    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_shopkeepers"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        sc.render.fps = FPS
        colls, obs = {}, {}
        for v in VENDORS:
            coll = bpy.data.collections.new("shopkeeper_" + v)
            sc.collection.children.link(coll)
            colls[v] = coll
            obs[v] = {}
            for p in ORDER:
                b = K.Builder(oname(v, p), PIECES[p][0])
                BUILD[v][p](b)
                ob = b.finish(coll, mats)
                ob["hac_piece"] = p
                ob["hac_vendor"] = v
                ob["hac_rest_loc"] = list(ob.location)
                obs[v][p] = ob
        return sc, colls, obs

    def stats(obs):
        bpy.context.view_layer.update()
        out = {}
        for v in VENDORS:
            tot, top = 0, {}
            for p in ORDER:
                ob = obs[v][p]
                t = sum(len(f.vertices) - 2 for f in ob.data.polygons)
                pts = [ob.matrix_world @ vv.co for vv in ob.data.vertices]
                lo = [round(min(q[i] for q in pts), 3) for i in range(3)]
                hi = [round(max(q[i] for q in pts), 3) for i in range(3)]
                out[(v, p)] = {"tris": t, "lo": lo, "hi": hi}
                tot += t
                print("[shopkeepers] %-8s %-5s %5d tris  bbox %s .. %s" % (v, p, t, lo, hi))
            print("[shopkeepers] %-8s total %d / %d tris" % (v, tot, BUDGET))
            out[v] = tot
        return out

    def export(sc, obs):
        os.makedirs(os.path.dirname(OBJ), exist_ok=True)
        os.makedirs(os.path.dirname(FBX), exist_ok=True)
        vl = sc.view_layers[0]
        for ob in sc.objects:
            ob.select_set(False, view_layer=vl)
        for v in VENDORS:
            for ob in obs[v].values():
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
        for v in VENDORS:
            for ob in obs[v].values():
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

    def parent_pieces(obs):
        for v in VENDORS:
            for p in ORDER:
                par = PIECES[p][1]
                if par:
                    obs[v][p].parent = obs[v][par]
                    obs[v][p].matrix_parent_inverse = Matrix.Translation(Vector(PIECES[par][0])).inverted()

    def author(obs):
        for v in VENDORS:
            for clip, fn in CLIPS[v].items():
                d, loop, tracks = fn()
                for p in ORDER:
                    ob = obs[v][p]
                    keys = tracks[p]
                    assert keys[0]["t"] == 0 and abs(keys[-1]["t"] - d) < 1e-9, (v, clip, p)
                    act = bpy.data.actions.new("%s.%s.%s" % (v, clip, p))
                    act.use_fake_user = True
                    act["hac_duration"] = d
                    act["hac_loop"] = loop
                    if ob.animation_data is None:
                        ob.animation_data_create()
                    ob.animation_data.action = act
                    piv = Vector(PIECES[p][0])
                    for k in keys:
                        f = k["t"] * FPS
                        assert abs(f - round(f)) < 1e-6, (v, clip, p, k["t"])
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

    def assign(obs, clip, only=None):
        for v in VENDORS:
            c = clip if (only is None or only == v) else "idle"
            for p, ob in obs[v].items():
                act = bpy.data.actions["%s.%s.%s" % (v, c, p)]
                ob.animation_data.action = act
                try:
                    ob.animation_data.action_slot = act.slots[0]
                except Exception:
                    pass

    def read_back():
        """shopkeepers_motion.json content, READ BACK from the fcurves (the .blend is the source of truth)"""
        out = {
            "version": 1, "format": MOTION_FORMAT,
            "source": "art/blender/hac_shopkeepers_v1.blend (generator %s)" % GEN, "fps": FPS, "units": "studs",
            "axes": "Roblox: +X right, +Y up, -Z front; model space of Assets.Shopkeepers.<vendor> (origin = ground "
                    "between the feet)",
            "pose": "local = CFrame.new(pivot + pos) * CFrame.Angles(rad(rx), rad(ry), rad(rz)) * CFrame.new(-pivot); "
                    "world[piece] = (world[parent] or modelCFrame) * local; part.CFrame = world[piece] "
                    "(parts rest at the model origin)",
            "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)), each channel interpolated separately",
            "scale": "always 1 (kept for the hatch-motion key shape)",
            "ease": "easing of the segment that starts at this key (Signature.luau / HatchSequence names)",
            "vendors": {},
        }
        for v in VENDORS:
            vm = {"order": ORDER, "pieces": {p: {"pivot": pivot_rbx(p), "parent": PIECES[p][1]} for p in ORDER},
                  "clips": {}}
            for clip in CLIP_NAMES:
                tracks, d, loop = {}, None, None
                for p in ORDER:
                    act = bpy.data.actions["%s.%s.%s" % (v, clip, p)]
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
                            "scale": [round(fc.keyframe_points[j].co[1], 4) + 0.0 for fc in scl],
                            "ease": ease,
                        })
                    for k in keys:
                        for f in ("pos", "rotDeg", "scale"):
                            k[f] = [int(x) if x == int(x) else x for x in k[f]]
                    tracks[p] = keys
                vm["clips"][clip] = {"duration": d, "loop": loop, "tracks": tracks}
            out["vendors"][v] = vm
        check_motion(out)
        return out

    def rbx_local(p, pos, rot):
        piv = Vector(pivot_rbx(p))
        R = (Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y")
             @ Matrix.Rotation(math.radians(rot[2]), 4, "Z"))
        return Matrix.Translation(piv + Vector(pos)) @ R @ Matrix.Translation(-piv)

    def verify(sc, obs, motion):
        """the game's pose formula on the exported keys == Blender's evaluated object matrices, every frame of every
        clip of both vendors; the idle loops close exactly"""
        worst = 0.0
        Ci = C_BL2RBX.inverted()
        for clip in CLIP_NAMES:
            assign(obs, clip)
            n = max(int(round(motion["vendors"][v]["clips"][clip]["duration"] * FPS)) for v in VENDORS)
            for f in range(n + 1):
                sc.frame_set(f)
                t = f / FPS
                for v in VENDORS:
                    data = motion["vendors"][v]["clips"][clip]
                    world = {}
                    for p in ORDER:
                        pos, rot = sample(data["tracks"][p], t)
                        par = PIECES[p][1]
                        world[p] = (world[par] if par else Matrix.Identity(4)) @ rbx_local(p, pos, rot)
                        game_bl = Ci @ world[p] @ C_BL2RBX
                        blend = obs[v][p].matrix_world @ Matrix.Translation(-Vector(PIECES[p][0]))
                        worst = max(worst, max(abs(game_bl[i][j] - blend[i][j]) for i in range(4) for j in range(4)))
            if clip == "idle":
                sc.frame_set(0)
                a = [obs[v][p].matrix_world.copy() for v in VENDORS for p in ORDER]
                sc.frame_set(n)
                b = [obs[v][p].matrix_world.copy() for v in VENDORS for p in ORDER]
                gap = max(abs(x[i][j] - y[i][j]) for x, y in zip(a, b) for i in range(4) for j in range(4))
                assert gap < 1e-6, (clip, "loop does not close", gap)
        assert worst < 2e-3, ("export does not match Blender evaluation", worst)
        print("[shopkeepers] motion: game pose formula matches Blender on every frame (worst %.6f)" % worst)
        assign(obs, "idle")
        sc.frame_set(0)
        return worst

    # -------------------------------------------------------------- renders
    def render_scene(name, res, floor=(0.62, 0.64, 0.68)):
        sc = K.new_render_scene(name, res)
        fl = next(o for o in sc.collection.objects if o.name.startswith(name + "_floor"))
        fl.data.materials[0] = K.flat_material("b35_floor_%s" % name, floor)
        sc.render.fps = FPS
        return sc

    def place(sc, v, x=0.0, y=0.0, rz=0.0):
        """a collection instance of one vendor model (animation evaluates at the render scene's frame)"""
        e = bpy.data.objects.new("inst_" + v, None)
        e.instance_type = "COLLECTION"
        e.instance_collection = bpy.data.collections["shopkeeper_" + v]
        e.location = (x, y, 0)
        e.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(e)
        return e

    def ref_figure(sc, x, y=0.0):
        """a plain 5.2-stud blocky avatar stand-in: legs 2, torso 2, head 1.2"""
        m = K.flat_material("b35_ref", (0.5, 0.52, 0.56))
        for (cx, cz, sx, sy, sz) in ((x - 0.5, 1.0, 0.96, 1.0, 2.0), (x + 0.5, 1.0, 0.96, 1.0, 2.0),
                                     (x, 3.0, 2.0, 1.0, 2.0), (x - 1.5, 3.0, 0.96, 1.0, 2.0),
                                     (x + 1.5, 3.0, 0.96, 1.0, 2.0), (x, 4.6, 1.2, 1.2, 1.2)):
            me = bpy.data.meshes.new("ref")
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((cx, y, cz), None, (sx, sy, sz)))
            bm.to_mesh(me)
            bm.free()
            me.materials.append(m)
            sc.collection.objects.link(bpy.data.objects.new("ref", me))

    def bar(sc, x0, x1, z, y=-1.6):
        me = bpy.data.meshes.new("bar")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(((x0 + x1) / 2, y, z), None, (x1 - x0, 0.02, 0.03)))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("b35_bar", (0.85, 0.15, 0.2), emit=True))
        ob = bpy.data.objects.new("bar", me)
        ob.visible_shadow = False
        sc.collection.objects.link(ob)

    def fov_camera(co, deg):
        co.data.sensor_fit = "VERTICAL"
        co.data.angle_y = math.radians(deg)

    def cam_text(sc, co, text, half_w, half_h, size):
        cu = bpy.data.curves.new("cap", "FONT")
        cu.body = text
        cu.size = size
        cu.align_x, cu.align_y = "LEFT", "BOTTOM"
        ob = bpy.data.objects.new("cap", cu)
        ob.data.materials.append(K.flat_material("b35_caption", (0.08, 0.1, 0.16), emit=True))
        ob.visible_shadow = False
        ob.parent = co
        ob.location = (-half_w + 0.15, -half_h + 0.12, -3.0)
        sc.collection.objects.link(ob)
        return ob

    def still(path, obs, layout, t, res, target, dist, elev, az, fov=None, clip="idle", extra=None,
              floor=(0.62, 0.64, 0.68), ortho=None, caption=None):
        assign(obs, clip)
        sc = render_scene("b35_still", res, floor=floor)
        for v, x in layout:
            place(sc, v, x)
        sc.frame_set(int(round(t * FPS)))
        co = K.persp_camera(sc, target, dist, elev, az)
        if fov:
            fov_camera(co, fov)
        if ortho:
            co.data.type = "ORTHO"
            co.data.ortho_scale = ortho
            if caption:
                big = max(res)   # ORTHO scale spans the larger image side
                cam_text(sc, co, caption, ortho * res[0] / big / 2, ortho * res[1] / big / 2, 0.3)
        if extra:
            extra(sc)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def grid(rows, path):
        """stitch rows of equally sized tiles (top row first) (as hac_santa_v1.grid)"""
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
        full = np.concatenate(list(reversed(padded)), axis=0)
        out = bpy.data.images.new("b35_grid", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return path

    SHEET = {"idle": [0.0, 1.5, 2.6, 2.9, 3.3, 3.9], "greet": [0.0, 0.22, 0.38, 0.55, 0.86, 1.1]}

    def contact_sheet(obs, path, res=(300, 400)):
        rows = []
        for v in VENDORS:
            for clip, times in SHEET.items():
                assign(obs, clip, only=v)
                paths = []
                for i, t in enumerate(times):
                    sc = render_scene("b35_tile", res, floor=(0.86, 0.9, 0.94))
                    try:
                        sc.eevee.taa_render_samples = 16
                    except Exception:
                        pass
                    place(sc, v)
                    sc.frame_set(int(round(t * FPS)))
                    co = K.persp_camera(sc, (0.0, 0.0, 2.7), 40.0, 8.0, 22.0)
                    co.data.type = "ORTHO"
                    co.data.ortho_scale = 6.4
                    cam_text(sc, co, "%s %s %.2fs" % (v, clip, t), 6.4 * res[0] / res[1] / 2, 6.4 / 2, 0.32)
                    p = os.path.join(EVID, "_b35_tile_%s_%s_%d.png" % (v, clip, i))
                    K.do_render(sc, p)
                    bpy.data.scenes.remove(sc)
                    paths.append(p)
                rows.append(paths)
        assign(obs, "idle")
        return grid(rows, path)

    def renders(obs):
        os.makedirs(EVID, exist_ok=True)
        out = []
        tgt = (0.0, 0.0, 2.65)
        for v in VENDORS:
            out.append(still(os.path.join(EVID, "B35_%s_front.png" % v), obs, [(v, 0.0)], 0.0, (1000, 1200),
                             tgt, 13.0, 6.0, 0.0))
            out.append(still(os.path.join(EVID, "B35_%s_34.png" % v), obs, [(v, 0.0)], 0.0, (1000, 1200),
                             tgt, 13.0, 14.0, 35.0))

        def scale_extra(sc):
            ref_figure(sc, 3.6)
            bar(sc, -4.4, 5.0, 5.2)
        # front ortho; camera looks along -Y, so world +X is on the image's LEFT: ref, standard, premium left to right
        out.append(still(os.path.join(EVID, "B35_pair_scale_ref52.png"), obs, [("standard", 0.0), ("premium", -3.2)],
                         0.0, (1600, 1000), (0.3, 0.0, 2.9), 60.0, 0.0, 0.0, extra=scale_extra, ortho=12.0,
                         caption="grey: 5.2-stud reference avatar   red line: 5.2 studs   |   Standard   |   Premium"))
        out.append(still(os.path.join(EVID, "B35_pair_far25_fov70.png"), obs, [("standard", 3.0), ("premium", -3.0)],
                         0.0, (1280, 720), (0.0, 0.0, 2.6), 25.0, 15.0, 15.0, fov=70, floor=(0.86, 0.9, 0.94)))
        out.append(contact_sheet(obs, os.path.join(EVID, "B35_clips_contact_sheet.png")))
        return out

    def save_blend(sc):
        if bpy.context.window:
            bpy.context.window.scene = sc
        sc.frame_start, sc.frame_end = 0, int(6.0 * FPS)
        sc.frame_set(0)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)

    def main(mode):
        sc, colls, obs = build()
        st = stats(obs)
        result = {"tris": {v: st[v] for v in VENDORS}}
        if mode == "stats":
            return result
        if mode == "all":
            build_info = export(sc, obs)
            man = convert(build_info)
            result.update({v: {"height": man["vendors"][v]["height"], "size": man["vendors"][v]["size"]}
                           for v in VENDORS})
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
        print("[shopkeepers] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
