"""Hatch a City - Suburban M14 wave-3 ADD-ONS (worker AD1; contract docs/M14_PART4_CONTRACT.md 5d, plan
docs/m14/D5_detail_and_motion_two_list.md sections 1.2, 1.5, 2.3, 3.1, 3.2, 4.1).

Adds pieces to SHIPPED v1 buildings without touching them: the v1 meshes are loaded READ-ONLY from their exported OBJs
(art/export/suburban_v1/high/obj) as the modelling reference, the add-ons are modelled in the same building space and
ONLY the add-ons are exported to art/export/suburban_m14d/ (format hac-addon-m14/1, no palette copy, no file ending
_Base.mesh). Every add-on uses the v1 palette columns (UV-mapped like a v1 part).

  sb_wraparound       Legendary  M14_Mark  orb on a spindle, main ridge near the right gable end
  sb_turret_house     Legendary  M14_Mark  orb on a spindle, main ridge right end (the turret cone carries a finial)
  sb_stonegate_lodge  Legendary  M14_Mark  orb on a spindle, main ridge centre between the chimneys
  sb_lantern_estate   Mythic     M14_Mark  ringed orb on the attic gable's front ridge end (rides Level3, see report)
                                 Motion/Vane  arrow weathervane on the cupola pole under the gold ball: turn A 25,
                                              axis Y, 9 s, sigTrack Level3 (round 2: a sleeve round the pole)

Round 2 (AD1b, contract 5e): movers carry `reach` and, where a sleeve turns round a pole, `joint` (the pole is left out
of the clearance measure, 5e ruling 10, and listed in the manifest's top-level `exceptions`); evidence gets `_r2`.

This file ALSO holds the shared AD1 add-on engine (marks, Theme, export + converter, clearance over 16 phases, the
plain-Python --check, renders); art/blender/hac_contemporary_m14d.py imports it. Importing has no side effect.

Run HEADLESS only (Blender 5.2):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_suburban_m14d.py -- <mode>
Modes: look    build + stats + clearance + renders into AD1_scratch/look (no export)
       all     build, assert v1 untouched, export OBJ/FBX, .mesh, manifest.json, studio/SuburbanManifestM14D.luau,
               evidence renders into evidence/2026-11-20/m14/AD1/
Plain Python 3:
  python art/blender/hac_suburban_m14d.py --check
     asserts: every shipped suburban file byte-identical to the baseline taken before wave 3 (v1_sha256.json), every
     .mesh re-read (tris, 36-byte vertices, winding, UV columns == colours), triangle ceilings, every add-on (movers:
     swept over 16 phases) inside the v1 CollisionBox and at or below the building top, mover clearance >= 0.08
     recomputed from the .mesh files, no *_Base.mesh, part names legal, Luau in sync.
"""
import os, sys, json, math, struct, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only, never re-pointed at a v1 folder for writing

FORMAT = "hac-addon-m14/1"
AXES = ("as v1 (Roblox axes, studs: +Y up, front -Z = Blender +Y, origin bottom centre of the footprint); vertices are "
        "stored in building space, every part sits at the template's identity CFrame; pivot = PivotOffset position")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "AD1")
SCRATCH = os.path.join(PROJ, "AD1b_scratch")      # round 2 (AD1b); round 1 used AD1_scratch
R2 = "_r2"                                         # round-2 evidence suffix (round-1 sheets are kept)
PHASES = 16
CLEAR_MIN = 0.08
MARK_MAX = {"Legendary": 48, "Mythic": 80, "Celestial": 120}       # D5 2.3 (ceilings; see report for exact counts)
MARK_H = {"Legendary": 0.6, "Mythic": 0.8}                          # D5 size; built x MARK_SCALE
MARK_SCALE = 2.0                       # director's ruling 2026-11-20: marks at twice D5's size
GROUPS = ("Base", "stage1_lights", "stage2_extras", "Motion")


# ====================================================================== motion maths (D5 3.1), degrees
def motion_angle(m, phase):
    w = 2 * math.pi * phase
    t = m["type"]
    if t == "turn":
        return m["A"] * math.sin(w + math.pi / 3)
    if t == "flutter":
        return m["A"] * (math.sin(w) + 0.3 * math.sin(3 * w + 1.1)) / 1.3
    if t == "swing":
        return m["A"] * math.sin(w)
    if t == "spin":
        return 360.0 * m["k"] * phase
    raise ValueError(t)


def rbx_bbox_from_bl(lo, hi):
    """Blender (x, y, z) box -> Roblox (x, z, -y) box"""
    return [[lo[0], lo[2], -hi[1]], [hi[0], hi[2], -lo[1]]]


def sha_table(baseline):
    out = {}
    for f in baseline:
        p = os.path.join(PROJ, f)
        out[f] = hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None
    return out


def assert_v1_untouched(T, label=""):
    """every shipped file of the theme (v1, v2, generators, kit, manifests) equals the baseline taken before wave 3"""
    base = json.load(open(os.path.join(T.export, "v1_sha256.json"), encoding="utf-8"))["files"]
    now = sha_table(base)
    bad = [f for f in base if now[f] != base[f]]
    assert not bad, ("shipped files changed!", bad[:10])
    print("[%s] v1/v2 hash check %s: %d shipped files byte-identical to the pre-wave-3 baseline" % (
        T.set, label, len(base)))
    return len(base)


class Theme:
    """everything one theme's add-on set needs; filled by the theme script"""

    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.export = os.path.join(PROJ, "art", "export", self.set)
        self.prefix = "rbxasset://HAC/%s/" % self.set
        self.build_json = os.path.join(self.export, "addon_build.json")

    def v1_entry(self, bid):
        m = json.load(open(self.v1_manifest, encoding="utf-8"))
        return m["buildings"][bid]


# ====================================================================== plain-Python mesh helpers
def read_mesh(path):
    """positions (Roblox axes), uv u per vertex, triangles of a v2.00 .mesh (36-byte vertices)"""
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P, U = [], []
    for i in range(nv):
        P.append(struct.unpack_from("<3f", data, 25 + vsize * i))
        U.append(struct.unpack_from("<2f", data, 25 + vsize * i + 24))
    off = 25 + vsize * nv
    F = [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]
    return P, U, F


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def pt_tri_dist(p, a, b, c):
    """distance from point p to triangle abc (Ericson, closest point on triangle)"""
    ab, ac, ap = _sub(b, a), _sub(c, a), _sub(p, a)
    d1, d2 = _dot(ab, ap), _dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        q = a
    else:
        bp = _sub(p, b)
        d3, d4 = _dot(ab, bp), _dot(ac, bp)
        if d3 >= 0 and d4 <= d3:
            q = b
        else:
            vc = d1 * d4 - d3 * d2
            if vc <= 0 and d1 >= 0 and d3 <= 0:
                v = d1 / (d1 - d3)
                q = (a[0] + ab[0] * v, a[1] + ab[1] * v, a[2] + ab[2] * v)
            else:
                cp = _sub(p, c)
                d5, d6 = _dot(ab, cp), _dot(ac, cp)
                if d6 >= 0 and d5 <= d6:
                    q = c
                else:
                    vb = d5 * d2 - d1 * d6
                    if vb <= 0 and d2 >= 0 and d6 <= 0:
                        w = d2 / (d2 - d6)
                        q = (a[0] + ac[0] * w, a[1] + ac[1] * w, a[2] + ac[2] * w)
                    else:
                        va = d3 * d6 - d5 * d4
                        if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
                            w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
                            q = (b[0] + (c[0] - b[0]) * w, b[1] + (c[1] - b[1]) * w, b[2] + (c[2] - b[2]) * w)
                        else:
                            den = 1.0 / (va + vb + vc)
                            v, w = vb * den, vc * den
                            q = (a[0] + ab[0] * v + ac[0] * w, a[1] + ab[1] * v + ac[1] * w, a[2] + ab[2] * v + ac[2] * w)
    d = _sub(p, q)
    return math.sqrt(_dot(d, d))


def tri_samples(a, b, c, step=0.02):
    """points on a triangle (vertices, edges and a barycentric grid about `step` apart)"""
    L = max(math.dist(a, b), math.dist(b, c), math.dist(c, a))
    n = max(1, int(math.ceil(L / step)))
    out = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            u, v = i / n, j / n
            w = 1 - u - v
            out.append((a[0] * w + b[0] * u + c[0] * v, a[1] * w + b[1] * u + c[1] * v, a[2] * w + b[2] * u + c[2] * v))
    return out


def rot_y_about(p, piv, deg):
    """rotation about the Roblox Y axis through piv (same angle convention as Blender Z: see report)"""
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    x, z = p[0] - piv[0], p[2] - piv[2]
    # Blender Rz(t): bx' = bx c - by s, by' = bx s + by c with by = -z  ->  x' = x c + z s, z' = -x s + z c
    return (piv[0] + x * c + z * s, p[1], piv[2] - x * s + z * c)


def joint_filter(tris, joint):
    """round 2 (5e ruling 10): the mover's joint with its support is exempt from the clearance measure. `joint` (Roblox
    axes) = {"axis": [x, z], "radius": r, "y": [y0, y1]}: building triangles whose three corners all lie within r of
    that vertical axis and inside y0..y1 (the support pole) are dropped; clearance is measured against the rest"""
    if not joint:
        return tris
    ax, az = joint["axis"]
    r, (y0, y1) = joint["radius"], joint["y"]

    def on_pole(p):
        return math.hypot(p[0] - ax, p[2] - az) <= r and y0 <= p[1] <= y1
    return [t for t in tris if not all(on_pole(p) for p in t)]


def reach_plain(points, pivot):
    """5e ruling 7: the largest distance of any vertex from the motion axis (Roblox Y) through the pivot"""
    return max(math.hypot(p[0] - pivot[0], p[2] - pivot[2]) for p in points)


def clearance_plain(mover_tris, building_tris, pivot, motion, step=0.02):
    """min distance between the mover (at 16 phases) and the building, both as lists of (a, b, c) in Roblox axes"""
    best, swept = 1e9, [[1e9] * 3, [-1e9] * 3]
    for k in range(PHASES):
        ang = motion_angle(motion, k / PHASES)
        mt = [tuple(rot_y_about(p, pivot, ang) for p in t) for t in mover_tris]
        pts = [p for t in mt for p in t]
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        swept = [[min(a, b) for a, b in zip(swept[0], lo)], [max(a, b) for a, b in zip(swept[1], hi)]]
        R = 0.4
        near = [t for t in building_tris if all(min(p[i] for p in t) <= hi[i] + R and max(p[i] for p in t) >= lo[i] - R
                                                for i in range(3))]
        if not near:
            continue
        samples = [s for t in mt for s in tri_samples(*t, step=step)]
        for s in samples:
            for t in near:
                d = pt_tri_dist(s, *t)
                if d < best:
                    best = d
        for t in near:
            for p in t:
                if all(lo[i] - R <= p[i] <= hi[i] + R for i in range(3)):
                    for u in mt:
                        d = pt_tri_dist(p, *u)
                        if d < best:
                            best = d
    return best, swept


# ====================================================================== converter (Blender AND plain Python)
def _rbx_tool():
    return K._load_rbx_tool()


def convert(T):
    """addon_build.json + the add-on OBJs -> rbxmesh/<id>_m14_<Piece>.mesh (v2.00, 36-byte vertices + UVs, every file
    self-checked) + manifest.json (hac-addon-m14/1) + the studio Luau module"""
    base = _rbx_tool()
    build = json.load(open(T.build_json, encoding="utf-8"))
    rbx = os.path.join(T.export, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh"):
            os.remove(os.path.join(rbx, old))
    ncols = K.COLS
    man = {"format": FORMAT, "set": T.set, "theme": T.theme, "mesh_id_prefix": T.prefix,
           "generator": build["generator"], "axes": AXES, "texture": "the template's own Base SpecialMesh TextureId "
           "(v1 palette, snow swap keeps working); no palette file in this set",
           "copy": "art/export/%s/rbxmesh/*.mesh into <Studio content>/HAC/%s/ (one flat folder)" % (T.set, T.set),
           "phases": PHASES, "clearanceMin": CLEAR_MIN, "markShapes": build["markShapes"],
           "exceptions": build.get("exceptions", {}), "buildings": {}}
    for bid, e in build["buildings"].items():
        objects, _, V, Tx, N = base.read_obj(os.path.join(T.export, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
        out = {k: e[k] for k in ("name", "rarity", "budget", "tris_v1", "ceiling_detail", "v1_bbox")}
        out["objects"] = {}
        sums = {"detail": 0, "mark": 0, "motion": 0}
        for oname in sorted(by_name, key=lambda n: (GROUPS.index(e["objects"][n]["group"]), n)):
            faces, meta = by_name[oname], e["objects"][oname]
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None and int(Tx[ti][0] * ncols) == K.PIDX[mat], (oname, mat)
            verts, tris = base.build_mesh(faces, {}, V, Tx, N, color=False)
            fname = oname + ".mesh"
            assert not fname.endswith("_Base.mesh")
            path = os.path.join(rbx, fname)
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == len(tris) == sum(len(c) - 2 for c, _ in faces)
            assert K.signed_volume(path) > 0, (fname, "winding")
            hx = dict((n, h) for n, h, _ in K.PALETTE)[meta["colours"][0]]
            o = {"mesh": fname, "group": meta["group"], "piece": meta["piece"], "kind": meta["kind"],
                 "tris": info["faces"], "verts": info["verts"], "bbox": [info["bbox_min"], info["bbox_max"]],
                 "pivot": meta["pivot"], "emissive": meta["emissive"],
                 "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)], "colours": meta["colours"]}
            for k in ("axis", "motion", "swept_bbox", "clearance_min", "reach", "joint", "sigTrack", "place", "bracket"):
                if k in meta:
                    o[k] = meta[k]
            out["objects"][oname] = o
            sums[meta["kind"]] += info["faces"]
        out.update({"tris_detail": sums["detail"], "tris_mark": sums["mark"], "tris_motion": sums["motion"],
                    "tris_total": e["tris_v1"] + sums["detail"] + sums["mark"] + sums["motion"]})
        man["buildings"][bid] = out
    with open(os.path.join(T.export, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    with open(T.luau, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by %s (mode all) from art/export/%s/manifest.json. Do not hand-edit.\n" % (T.gen, T.set))
        fh.write("return [==[" + compact + "]==]\n")
    return man


def check(T):
    """plain-Python acceptance check of a theme's add-on set (see the module docstring)"""
    base = _rbx_tool()
    n_hash = assert_v1_untouched(T, "(--check)")
    man = json.load(open(os.path.join(T.export, "manifest.json"), encoding="utf-8"))
    assert man["format"] == FORMAT and man["set"] == T.set and man["mesh_id_prefix"] == T.prefix
    assert set(man["buildings"]) == set(T.ids), (set(man["buildings"]), T.ids)
    assert isinstance(man.get("markShapes"), dict) and isinstance(man.get("exceptions"), dict), "5e ruling 4"
    rbx = os.path.join(T.export, "rbxmesh")
    files = sorted(f for f in os.listdir(rbx) if f.endswith(".mesh"))
    assert not any(f.endswith("_Base.mesh") for f in files), "a file ends in _Base.mesh"
    listed = sorted(o["mesh"] for b in man["buildings"].values() for o in b["objects"].values())
    assert files == listed, (files, listed)
    v1m = json.load(open(T.v1_manifest, encoding="utf-8"))
    rows = []
    for bid in T.ids:
        b, v1 = man["buildings"][bid], v1m["buildings"][bid]
        lo, hi = v1["bbox"]
        assert b["v1_bbox"] == v1["bbox"] and b["tris_v1"] == v1["tris"], bid
        sums = {"detail": 0, "mark": 0, "motion": 0}
        statics = []
        for oname, o in b["objects"].items():
            piece = o["piece"]
            assert not piece.lower().startswith("roof") and piece != "Mesh" and not any(
                "stage%d" % d in piece for d in range(10)), (oname, "illegal part name")
            assert o["group"] in GROUPS and oname == "%s_m14_%s" % (bid, piece), oname
            p = os.path.join(rbx, o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (oname, info)
            assert K.signed_volume(p) > 0, (oname, "winding")
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
            assert o["emissive"] == all(c in K.EMISSIVE for c in o["colours"]), oname
            if o["emissive"]:
                assert len(o["colours"]) == 1 and o["group"] == "stage1_lights", oname
            box = o["swept_bbox"] if o["group"] == "Motion" else [info["bbox_min"], info["bbox_max"]]
            for i in range(3):
                assert box[0][i] >= lo[i] - 1e-3 and box[1][i] <= hi[i] + 1e-3, (oname, "outside the CollisionBox",
                                                                                   box, (lo, hi))
            sums[o["kind"]] += o["tris"]
            if o["kind"] == "mark" and o.get("bracket"):
                # round 2c: a static seat the mark stands on (counted with the mark, outside the detail ceiling)
                assert o["group"] == "Base" and o["tris"] <= 24, (oname, "mark bracket")
            elif o["kind"] == "mark":
                assert o["tris"] <= MARK_MAX[b["rarity"]] and o["group"] == "Base", oname
                sc_ = o["place"].get("scale", MARK_SCALE)
                assert abs((info["bbox_max"][1] - o["place"]["roofY"]) - MARK_H[b["rarity"]] * sc_) < 0.02, (oname, "height")
                assert info["bbox_max"][1] <= hi[1] + 1e-3, (oname, "mark above the building top")
            if o["group"] != "Motion":
                P, U, F = read_mesh(p)
                statics += [tuple(P[i] for i in f) for f in F]
        assert sums["detail"] <= b["ceiling_detail"], (bid, "detail over the ceiling", sums["detail"])
        assert b["tris_v1"] + sums["detail"] + sums["motion"] <= b["budget"], (bid, "over the rarity budget")
        # movers: recompute the clearance from the .mesh files (v1 meshes of the building + the static add-ons)
        btris = list(statics)
        for oname, o in v1["objects"].items():
            P, U, F = read_mesh(os.path.join(T.v1_rbx, o["mesh"]))
            btris += [tuple(P[i] for i in f) for f in F]
        for oname, o in b["objects"].items():
            if o["group"] != "Motion":
                continue
            assert o["tris"] <= T.motion_max[o["piece"]], (oname, "mover tris")
            P, U, F = read_mesh(os.path.join(rbx, o["mesh"]))
            if "joint" in o:      # 5e ruling 10: the joint is exempt and listed in the manifest's exceptions
                assert o["piece"] in man["exceptions"].get(bid, {}), (oname, "joint not listed under exceptions")
            rch = reach_plain(P, o["pivot"])
            assert abs(rch - o["reach"]) < 0.002, (oname, "reach", rch, o["reach"])
            d, swept = clearance_plain([tuple(P[i] for i in f) for f in F], joint_filter(btris, o.get("joint")),
                                       o["pivot"], o["motion"], step=0.03)
            assert d >= CLEAR_MIN - 1e-4, (oname, "clearance", d)
            assert abs(d - o["clearance_min"]) < 0.02, (oname, "clearance differs from Blender's", d, o["clearance_min"])
            for i in range(3):
                assert abs(swept[0][i] - o["swept_bbox"][0][i]) < 0.01 and abs(swept[1][i] - o["swept_bbox"][1][i]) < 0.01
            rows.append("  %-30s clearance %.3f (Blender %.3f) over %d phases%s, reach %.3f" % (
                oname, d, o["clearance_min"], PHASES, " (joint exempt)" if "joint" in o else "", rch))
        print("  %-22s %-9s v1 %4d + detail %3d / %3d + mark %3d + motion %3d = %4d (budget %d; mark outside)" % (
            bid, b["rarity"], b["tris_v1"], sums["detail"], b["ceiling_detail"], sums["mark"], sums["motion"],
            b["tris_v1"] + sums["detail"] + sums["mark"] + sums["motion"], b["budget"]))
    for r in rows:
        print(r)
    luau = open(T.luau, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "Luau out of sync"
    print("[%s] check OK: %d .mesh files, %d shipped files unchanged, manifest + Luau in sync" % (T.set, len(files), n_hash))


# ====================================================================== Blender side: engine
if K.IN_BLENDER:
    import bpy, bmesh
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
    import hac_suburban_v2 as SB          # BA render helpers + OBJ loader (no side effect at import)
    rot_xyz = K.rot_xyz

    class AddOns:
        """the add-on objects of one building"""

        def __init__(self, bid):
            self.bid, self.items = bid, []

        def add(self, piece, group, kind, pivot=(0, 0, 0), **meta):
            b = K.Builder("%s_m14_%s" % (self.bid, piece), pivot)
            self.items.append((b, dict(piece=piece, group=group, kind=kind, **meta)))
            return b

    # -------------------------------------------------------------- the rarity mark (D5 2.3), Blender design studs
    MARK_SHAPES = {
        "ruling": "director 2026-11-20: marks are built at TWICE D5's size (Legendary 1.2 tall, Mythic 1.6, Celestial "
                  "2.0), same shapes, proportions and triangle counts; all numbers below are the x2 values",
        "Legendary": "Orb: UV sphere 6 x 4 (36 tris), radius 0.36 (0.72 wide), centre 0.84 above the roof point, gold; "
                     "spindle = open octagonal cone (8 tris), radius 0.12 at the roof (base buried 0.30) to a point in "
                     "the orb centre, dark metal; 1.20 tall above the roof point; 44 tris (D5 ceiling 48)",
        "Mythic": "Ringed orb: the Legendary orb + spindle with the orb centre 1.24 above the roof point, plus a ring of 6 "
                  "segments with a triangular section (36 tris; radius 0.42 to 0.60, so 1.20 wide; 0.088 thick) round "
                  "the orb centre tilted 20 degrees about X toward the front, dark metal; 1.60 tall; 80 tris",
    }

    def mark(b, rarity, x, y, z, gold, metal, scale=MARK_SCALE):
        """the rarity mark; `scale` 2 = the director's x2 ruling (1 = D5's original size)"""
        s = scale
        H, r, embed = MARK_H[rarity] * s, 0.18 * s, 0.15 * s
        zc = z + H - r
        bm = b.bm
        ring = [bm.verts.new((x + 0.06 * s * math.cos(2 * math.pi * i / 8), y + 0.06 * s * math.sin(2 * math.pi * i / 8),
                              z - embed)) for i in range(8)]
        apex = bm.verts.new((x, y, zc))
        for i in range(8):
            f = b._face((ring[i], ring[(i + 1) % 8], apex), metal)
            f[b.keep] = 1                              # open cone: keep the outward creation winding
        b.sphere((x, y, zc), r, gold, u=6, vseg=4)
        if rarity == "Mythic":
            R = rot_xyz(x=20)
            C = Vector((x, y, zc))
            secs = []
            for i in range(6):
                a = 2 * math.pi * i / 6
                rad = Vector((math.cos(a), math.sin(a), 0))
                pts = [rad * 0.30 * s, rad * 0.21 * s + Vector((0, 0, 0.022 * s)), rad * 0.21 * s - Vector((0, 0, 0.022 * s))]
                secs.append([bm.verts.new(C + R @ p) for p in pts])
            for i in range(6):
                A, B = secs[i], secs[(i + 1) % 6]
                for k in range(3):
                    b._face((A[k], B[k], B[(k + 1) % 3], A[(k + 1) % 3]), metal)
        return zc + r

    # -------------------------------------------------------------- scene, references, build
    def setup_scene(T):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        img = bpy.data.images.load(T.palette, check_existing=False)    # the v1 palette, read only (never saved)
        img.name = os.path.basename(T.palette)
        mats = K.make_materials(img)
        sc = bpy.context.scene
        sc.name = "hac_%s" % T.set
        for bid in T.ids:
            SB.load_obj_building(bid, T.obj[bid])
            for ob in bpy.data.collections[bid].objects:
                if ob.name not in sc.collection.all_objects:
                    pass
        return sc, mats

    def build_addons(T, mats):
        info = {}
        for bid in T.ids:
            A = AddOns(bid)
            T.build_fn[bid](A)
            coll = bpy.data.collections.new(bid + "__m14")
            bpy.context.scene.collection.children.link(coll)
            objs = []
            for bld, meta in A.items:
                piv = Vector(bld.pivot)
                ob = bld.finish(coll, mats)
                ob["hac_group"] = meta["group"]
                ob["hac_rest_loc"] = list(ob.location)
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                if emissive:
                    assert len(cols) == 1 and meta["group"] == "stage1_lights", ob.name
                meta.update(colours=cols, emissive=emissive, pivot=[round(v, 4) + 0.0 for v in K.bl_to_rbx_pos(piv)])
                objs.append((ob, meta))
            info[bid] = objs
        bpy.context.view_layer.update()
        return info

    def world_tris(obs):
        V, F = [], []
        for ob in obs:
            M = ob.matrix_basis      # matrix_world is stale for the OBJ references (not in a view layer)
            k = len(V)
            V += [M @ v.co for v in ob.data.vertices]
            for p in ob.data.polygons:
                vs = list(p.vertices)
                for i in range(1, len(vs) - 1):
                    F.append((k + vs[0], k + vs[i], k + vs[i + 1]))
        return V, F

    def clearance(ob, meta, building_obs, step=0.02):
        """min distance (studs) between a mover and the building (v1 parts + static add-ons) over 16 phases of its
        motion about its pivot (Roblox Y = Blender Z), and the swept bbox (Roblox axes). Round 2: the triangles of the
        mover's support pole (meta["joint"], 5e ruling 10) are left out, as in the plain-Python check"""
        BV, BF = world_tris(building_obs)
        if meta.get("joint"):
            BF = [f for f in BF if joint_filter([tuple((BV[i].x, BV[i].z, -BV[i].y) for i in f)], meta["joint"])]
            used = sorted({i for f in BF for i in f})          # the pole's own vertices leave the vertex pass too
            remap = {i: k for k, i in enumerate(used)}
            BV, BF = [BV[i] for i in used], [tuple(remap[i] for i in f) for f in BF]
        btree = BVHTree.FromPolygons(BV, BF)
        MV, MF = world_tris([ob])
        P = Vector(ob.matrix_basis.translation)
        best, lo, hi = 1e9, [1e9] * 3, [-1e9] * 3
        for k in range(PHASES):
            ang = math.radians(motion_angle(meta["motion"], k / PHASES))
            R = Matrix.Translation(P) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation(-P)
            mv = [R @ v for v in MV]
            for v in mv:
                lo = [min(a, c) for a, c in zip(lo, v)]
                hi = [max(a, c) for a, c in zip(hi, v)]
            mtree = BVHTree.FromPolygons(mv, MF)
            if mtree.overlap(btree):
                best = 0.0
                continue
            for f in MF:
                for s in tri_samples(*(tuple(mv[i]) for i in f), step=step):
                    hit = btree.find_nearest(Vector(s), 2.0)
                    if hit[0] is not None and hit[3] < best:
                        best = hit[3]
            for v in BV:
                if all(lo[i] - 0.5 <= v[i] <= hi[i] + 0.5 for i in range(3)):
                    hit = mtree.find_nearest(v, 2.0)
                    if hit[0] is not None and hit[3] < best:
                        best = hit[3]
        sb = rbx_bbox_from_bl(lo, hi)
        return round(best, 4), [[round(v, 3) + 0.0 for v in sb[0]], [round(v, 3) + 0.0 for v in sb[1]]]

    def stats(T, info):
        """tris per kind vs ceilings, every add-on inside the v1 box (movers swept), mover clearance"""
        ok, rows = True, {}
        for bid in T.ids:
            v1 = T.v1_entry(bid)
            lo, hi = v1["bbox"]
            refs = list(bpy.data.collections[bid].objects)
            statics = [ob for ob, m in info[bid] if m["group"] != "Motion"]
            sums = {"detail": 0, "mark": 0, "motion": 0}
            for ob, meta in info[bid]:
                t = sum(len(p.vertices) - 2 for p in ob.data.polygons)
                meta["tris_bl"] = t
                sums[meta["kind"]] += t
                if meta["group"] == "Motion":
                    d, sw = clearance(ob, meta, refs + statics)
                    meta["clearance_min"], meta["swept_bbox"] = d, sw
                    P0 = ob.matrix_basis.translation
                    meta["reach"] = round(max(math.hypot((ob.matrix_basis @ v.co).x - P0.x,
                                                         (ob.matrix_basis @ v.co).y - P0.y)
                                              for v in ob.data.vertices), 3)
                    box = sw
                    good = d >= CLEAR_MIN and t <= T.motion_max[meta["piece"]]
                    print("[%s] %s mover %s: %d tris (max %d), clearance %.3f over %d phases, reach %.3f, swept %s %s" % (
                        T.set, bid, meta["piece"], t, T.motion_max[meta["piece"]], d, PHASES, meta["reach"], sw,
                        "OK" if good else "FAIL"))
                    ok = ok and good
                else:
                    pts = [ob.matrix_basis @ v.co for v in ob.data.vertices]
                    box = rbx_bbox_from_bl([min(p[i] for p in pts) for i in range(3)],
                                           [max(p[i] for p in pts) for i in range(3)])
                inside = all(box[0][i] >= lo[i] - 1e-3 and box[1][i] <= hi[i] + 1e-3 for i in range(3))
                if not inside:
                    print("[%s] %s %s OUTSIDE the CollisionBox: %s vs %s" % (T.set, bid, meta["piece"], box, (lo, hi)))
                ok = ok and inside
                if meta["kind"] == "mark":
                    ok = ok and t <= (24 if meta.get("bracket") else MARK_MAX[v1["rarity"]])
            good = sums["detail"] <= T.ceiling.get(bid, 0) and v1["tris"] + sums["detail"] + sums["motion"] <= v1["budget"]
            ok = ok and good
            rows[bid] = dict(sums, v1=v1["tris"], ceiling=T.ceiling.get(bid, 0), budget=v1["budget"])
            print("[%s] %-22s %-9s v1 %4d + detail %3d / ceiling %3d + mark %3d + motion %3d  %s" % (
                T.set, bid, v1["rarity"], v1["tris"], sums["detail"], T.ceiling.get(bid, 0), sums["mark"],
                sums["motion"], "OK" if good else "OVER"))
        return ok, rows

    # -------------------------------------------------------------- export
    def export(T, sc, info):
        objdir, fbxdir = os.path.join(T.export, "obj"), os.path.join(T.export, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build = {"format": "hac-addon-m14-build/1", "generator": "%s + art/blender/hac_suburban_kit.py (read-only) "
                 "(Blender %s)" % (T.gen, bpy.app.version_string), "markShapes": dict(MARK_SHAPES, exceptions=getattr(T, "mark_exceptions", {})),
                 "exceptions": getattr(T, "exceptions", {}), "buildings": {}}
        for bid in T.ids:
            v1 = T.v1_entry(bid)
            objs = [ob for ob, m in info[bid]]
            for ob in sc.objects:
                ob.select_set(False, view_layer=vl)
            for ob in objs:
                ob.select_set(True, view_layer=vl)
            vl.objects.active = objs[0]
            stem = bid + "_m14"
            bpy.ops.wm.obj_export(filepath=os.path.join(objdir, stem + ".obj"), export_selected_objects=True,
                                  export_animation=False, apply_modifiers=True, export_uv=True, export_normals=True,
                                  export_colors=False, export_materials=True, export_triangulated_mesh=True,
                                  export_object_groups=False, export_material_groups=False, export_vertex_groups=False,
                                  export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0,
                                  path_mode="STRIP")
            bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, stem + ".fbx"), use_selection=True,
                                     object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                     apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                     mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP", add_leaf_bones=False)
            e = {"name": v1["name"], "rarity": v1["rarity"], "budget": v1["budget"], "tris_v1": v1["tris"],
                 "ceiling_detail": T.ceiling.get(bid, 0), "v1_bbox": v1["bbox"], "obj": "obj/%s.obj" % stem,
                 "fbx": "fbx/%s.fbx" % stem, "objects": {}}
            for ob, meta in info[bid]:
                e["objects"][ob.name] = {k: v for k, v in meta.items() if k != "tris_bl"}
                ob.select_set(False, view_layer=vl)
            build["buildings"][bid] = e
        with open(T.build_json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(build, fh, indent=1)
            fh.write("\n")

    # -------------------------------------------------------------- renders
    def place(sc, bid, x, y, rz, after, include=None, phase=None):
        emp = K.place_copy(sc, bid, x, y, rz, include)
        if after:
            emp2 = K.place_copy(sc, bid + "__m14", x, y, rz, include)
            if phase is not None:
                for c in emp2.children:
                    m = c.get("hac_motion")
                    if m:
                        c.rotation_euler = (0, 0, math.radians(motion_angle(json.loads(m), phase)))
        return emp

    def tag_motion(info):
        for bid, objs in info.items():
            for ob, meta in objs:
                if "motion" in meta:
                    ob["hac_motion"] = json.dumps(meta["motion"])

    def lineup(T, path, after, night=False, labels=True):
        L = T.lineup
        n = len(T.ids)
        sc = K.new_render_scene("ad1_lineup", L["res"], night=night)
        xs = L.get("xs") or [i * L["spacing"] for i in range(n)]
        for i, bid in enumerate(T.ids):
            x = xs[n - 1 - i]
            K.tile(sc, x, 0, L["rz"])
            place(sc, bid, x, 0, L["rz"], after)
            if labels:
                K.label(sc, "%s\n%s%s" % (T.v1_entry(bid)["name"], T.v1_entry(bid)["rarity"],
                                          " (after)" if after else " (v1)"), x, 8.4, L["elev"], 0.7, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, L["zc"], L["elev"], L["ortho"])
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def persp_still(bid, path, target, dist, elev, az, after=True, night=False, res=(900, 900), lens=50,
                    phase=None):
        sc = K.new_render_scene("ad1_still", res, night=night)
        K.tile(sc, 0, 0, 0)
        place(sc, bid, 0, 0, 0, after, phase=phase)
        K.persp_camera(sc, target, dist, elev, az, lens=lens)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def renders(T, info, out_dir, prefix="AD1"):
        os.makedirs(out_dir, exist_ok=True)
        tag_motion(info)
        res = {}
        # 1. line-ups before / after, day and night (v1 line-up camera)
        for night in (False, True):
            nm = "night" if night else "day"
            a = lineup(T, os.path.join(out_dir, "_b.png"), False, night)
            b = lineup(T, os.path.join(out_dir, "_a.png"), True, night)
            res["lineup_" + nm] = SB.stitch([a, b], os.path.join(out_dir, "%s_%s_lineup_%s_before_after%s.png" % (
                prefix, T.theme, nm, R2)), axis=0, remove=True)
        # 2. each mark on its roof (close)
        tiles = []
        for bid in T.ids:
            for ob, meta in info[bid]:
                if meta["kind"] == "mark" and "place" in meta:
                    p = meta["place"]
                    tgt = (p["bl"][0], p["bl"][1], p["bl"][2] + 0.6)
                    tiles.append(persp_still(bid, os.path.join(out_dir, "_m_%s.png" % bid), tgt, 12.0, 24.0,
                                             T.mark_az.get(bid, -32.0), res=(800, 800), lens=50))
        res["marks"] = SB.stitch(tiles, os.path.join(out_dir, "%s_%s_marks_close%s.png" % (prefix, T.theme, R2)),
                                 remove=True)
        # 3. each mover at phases 0, 0.25, 0.5, 0.75 (round 2: camera per mover, T.mover_cam = (dist, elev, az, dz),
        # larger tiles; the tiles are labelled afterwards by AD1b_scratch/label_sheets.py)
        for bid in T.ids:
            for ob, meta in info[bid]:
                if meta["group"] != "Motion":
                    continue
                pv = ob.matrix_basis.translation
                dist, elev, az, dz = T.mover_cam.get(bid, (7.0, 18.0, T.mover_az.get(bid, -32.0), -0.3))
                tiles = [persp_still(bid, os.path.join(out_dir, "_p%d.png" % k), (pv.x, pv.y, pv.z + dz), dist,
                                     elev, az, res=(900, 900), phase=k / 4)
                         for k in range(4)]
                res["mover_" + bid] = SB.stitch(tiles, os.path.join(out_dir, "%s_%s_%s_phases_0_25_50_75%s.png" % (
                    prefix, bid, meta["piece"], R2)), remove=True)
        # 4. detail buildings before / after, front and back (back-left), day (round 2: only the changed ones)
        for bid in getattr(T, "r2_detail_ids", T.detail_ids):
            h = T.v1_entry(bid)["bbox"][1][1]
            rows = []
            for az in (-32.0, 212.0):
                pair = [persp_still(bid, os.path.join(out_dir, "_d%d.png" % int(after)), (0, 0, h * 0.45),
                                    13.0 + h * 1.3, 24.0, az, after=after, res=(760, 1000))
                        for after in (False, True)]
                rows.append(SB.stitch(pair, os.path.join(out_dir, "_row%d.png" % len(rows)), remove=True))
            res["detail_" + bid] = SB.stitch(rows, os.path.join(out_dir, "%s_%s_detail_front_back_before_after%s.png" % (
                prefix, bid, R2)), axis=0, remove=True)
        return res

    def main(T, mode):
        n_hash = assert_v1_untouched(T, "(before)")
        sc, mats = setup_scene(T)
        info = build_addons(T, mats)
        ok, rows = stats(T, info)
        result = {"ok": ok, "rows": rows, "v1_files": n_hash}
        if mode == "look":
            result["renders"] = renders(T, info, os.path.join(SCRATCH, "look_" + T.theme), prefix="look")
            assert_v1_untouched(T, "(after look)")
            return result
        assert ok, "a ceiling / box / clearance rule failed"
        export(T, sc, info)
        convert(T)
        result["renders"] = renders(T, info, EVID)
        assert_v1_untouched(T, "(after all)")
        check(T)
        return result


# ====================================================================== the Suburban theme
SUB_V1 = os.path.join(PROJ, "art", "export", "suburban_v1")
SUB_IDS = ["sb_wraparound", "sb_turret_house", "sb_stonegate_lodge", "sb_lantern_estate"]
EST_CUP = (-0.325, -1.75)          # cupola centre (Blender x, y), hac_suburban_high_v1.EST["CUP"]
VANE_Z = 15.4                      # vane height: on the cupola pole (14.85..15.75), under the gold ball (15.68..16.08)

THEME = Theme(
    theme="suburban", set="suburban_m14d", gen="art/blender/hac_suburban_m14d.py",
    v1_manifest=os.path.join(SUB_V1, "manifest.json"), v1_rbx=os.path.join(SUB_V1, "high", "rbxmesh"),
    palette=os.path.join(SUB_V1, "hac_suburban_palette.png"),
    luau=os.path.join(PROJ, "studio", "SuburbanManifestM14D.luau"),
    ids=SUB_IDS, detail_ids=[],
    obj={b: os.path.join(SUB_V1, "high", "obj", b + ".obj") for b in SUB_IDS},
    ceiling={}, motion_max={"Vane": 40},
    # the v1 line-up camera of hac_suburban_high_v1.render_lineup (xs, rz 32, elevation 30, ortho 46, zc 7.5)
    lineup={"xs": [0.0, 10.5, 21.0, 33.0], "rz": 32.0, "elev": 30.0, "ortho": 46.0, "zc": 7.5, "res": (2600, 1300)},
    mark_az={}, mover_az={"sb_lantern_estate": -20.0},
    # round 2: the vane phases seen from above (elevation 50) so the turn reads; (dist, elev, az, dz)
    mover_cam={"sb_lantern_estate": (5.5, 50.0, -20.0, -0.2)}, r2_detail_ids=[],
)
# round 2 (AD1b), 5e rulings 4 and 10: the one line per exempt joint (no mark exception in this set)
THEME.exceptions = {"sb_lantern_estate": {
    "Vane": "joint (5e ruling 10): the vane's sleeve turns round the v1 cupola pole (axis Roblox x -0.325, z 1.75, "
            "radius 0.06, y 14.85..15.75); the pole is left out of the clearance measure, clearance_min is measured "
            "against everything else"}}

if K.IN_BLENDER:
    GOLD, METAL = "flower_yellow", "metal"

    def mark_on(A, rarity, x, y, z, note, sig=None, scale=MARK_SCALE):
        b = A.add("Mark", "Base", "mark", place={"bl": [x, y, z], "roofY": z, "rule": note, "scale": scale})
        if sig:
            A.items[-1][1]["sigTrack"] = sig
        mark(b, rarity, x, y, z, GOLD, METAL, scale=scale)

    def b_wraparound(A):
        # main ridge (ridge along X at y -1.725, top 8.70), near the right gable end; the attic gable (10.65) carries
        # the finial, so the mark goes to the highest secondary peak
        mark_on(A, "Legendary", 1.25, -1.725, 8.70, "main ridge near the right gable end (attic gable has the finial)")

    def b_turret_house(A):
        # main ridge (y -1.40, top 9.10) between the turret and the cross gable; the turret cone (the top) carries a finial
        mark_on(A, "Legendary", 0.75, -1.40, 9.10, "main ridge between the turret and the front cross gable (turret cone has the finial; the right end crowded the chimney)")

    def b_stonegate_lodge(A):
        # main ridge (y -1.375, top 8.65), centre over the porte-cochere; the chimneys are the top
        mark_on(A, "Legendary", 0.0, -1.375, 8.65, "main ridge centre (highest bare roof point; chimneys are higher)")

    def b_lantern_estate(A):
        # attic gable (Level3) ridge top 11.70 at x -0.45, front end; the cupola (top) carries the gold ball + vane
        mark_on(A, "Mythic", -0.45, 0.88, 11.70, "attic gable ridge, front end (cupola carries the gold ball and the "
                "vane)", sig="Level3")
        cx, cy = EST_CUP
        v = A.add("Vane", "Motion", "motion", pivot=(cx, cy, VANE_Z), axis=[0, 1, 0], sigTrack="Level3",
                  motion={"type": "turn", "A": 25.0, "period": 9.0},
                  joint={"axis": [cx, -cy], "radius": 0.065, "y": [14.84, 15.76]})
        # arrow along +X at rest. Round 2 (5e ruling 10, RA1 NOTE): a square sleeve (open tube, 8 tris; corner radius
        # 0.12, so 0.085 to a flat; the v1 pole is a 4-sided cyl of radius 0.06) turns round the pole and joins the
        # shaft and the tail fin, which now start inside the sleeve wall, so nothing floats beside the pole
        z, t = VANE_Z, 0.035
        sr, zs0, zs1 = 0.12, z - 0.11, z + 0.11
        bm = v.bm
        lo_ = [bm.verts.new((cx + sr * math.cos(math.radians(45 + 90 * i)), cy + sr * math.sin(math.radians(45 + 90 * i)),
                             zs0)) for i in range(4)]
        hi_ = [bm.verts.new((p.co.x, p.co.y, zs1)) for p in lo_]
        for i in range(4):
            j = (i + 1) % 4
            f = v._face((lo_[i], lo_[j], hi_[j], hi_[i]), METAL)          # CCW seen from outside: outward normals
            f[v.keep] = 1                                                 # open tube: keep the creation winding
        v.bounds(cx + 0.07, cx + 0.56, cy - t, cy + t, z - 0.035, z + 0.035, METAL)                  # shaft
        v.prism_y([(cx + 0.5, z - 0.15), (cx + 0.84, z), (cx + 0.5, z + 0.15)], cy - t, cy + t, GOLD)  # head
        v.prism_y([(cx - 0.07, z - 0.035), (cx - 0.07, z + 0.035), (cx - 0.64, z + 0.21), (cx - 0.64, z - 0.15)],
                  cy - t, cy + t, METAL)                                                              # tail fin

    THEME.build_fn = {"sb_wraparound": b_wraparound, "sb_turret_house": b_turret_house,
                      "sb_stonegate_lodge": b_stonegate_lodge, "sb_lantern_estate": b_lantern_estate}


if __name__ == "__main__":
    if K.IN_BLENDER:
        _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        RESULT = main(THEME, _argv[0] if _argv else "look")
        print("[suburban_m14d] RESULT", json.dumps(RESULT, default=str))
    elif "--check" in sys.argv:
        check(THEME)
    else:
        print(__doc__)
