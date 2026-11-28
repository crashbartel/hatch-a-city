"""Hatch a City - M15 Part B, worker FK2: the Stargazer Cottage without coincident faces (round windows + telescope
lens), for the placed building AND its hatch reveal model. Report: docs/m15/FK2_stargazer_windows.md (rounds 1 and 2).
Contract: docs/M15_PART_B_CONTRACT.md (row FK2), plan 5 row 3.

The shipped generator art/blender/hac_void_v1.py is IMPORTED READ-ONLY (never edited, never re-run in its export mode;
its export art/export/void_v1/ stays byte-identical). This file re-binds TWO of its functions:
  c_trim      -> c_trim_m15       only the round-window lines differ (door, hood, star, lantern copied unchanged)
  c_signature -> c_signature_m15  only the objective lens differs
builds both cottage assets (the reveal model `void_stargazer_cottage` = six Anim pieces + stage1_lights, and the
placed template `void_stargazer_cottage_full` = Base + the same stage1_lights) and converts every object. A mesh that
comes out byte-identical to the shipped one is NOT written again: the manifest points at the shipped void_v1 file.
The changed ones are NEW files with the final suffix _m15b in art/export/void_fix_m15/rbxmesh/:
  void_stargazer_cottage_full_m15b.mesh            placed template Base   (windows + lens)
  void_stargazer_cottage_stage1_lights_m15b.mesh   lights of both models  (lit cards)
  void_stargazer_cottage_trim_m15b.mesh            reveal piece 4 "trim"  (windows)
  void_stargazer_cottage_signature_m15b.mesh       reveal piece 6         (lens)
(foundation, walls, roof, chimney: unchanged, asserted byte-identical, referenced as void_v1/...)
Manifest: format hac-void-v1/1 (studio/ImportVoid.luau), mesh_id_prefix "rbxasset://HAC/" with folder-qualified mesh
names, texture = the shipped void_v1 palette (byte-identical copy asserted). Luau copy: VoidManifestM15Fix.luau.

The fix (studs). Round windows (facet-local outward distance w; v1 in brackets): ring vd_cream -0.03..0.13 unchanged;
  glass_dark 0.07..0.15 [0.05..0.13]  front 0.02 proud of the ring front (v1: the same plane -> the dark arc)
  lit card   0.14..0.17 [0.12..0.15]  front 0.02 proud of the glass front
  muntins    0.145..0.195 [0.125..0.175] moved with the card (else the card front would sit 0.005 under the muntins)
Telescope lens (along the tube axis d from the pivot P): glass_light P+1.91d .. P+1.99d [.. P+1.97d]: its front was
in the plane of the last vd_brass_dark ring's front (P+1.97d, radius 0.42 > lens 0.33); now 0.02 proud of it.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_void_fk2_m15.py -- <mode>
Modes: control  NO override: the same pipeline into FK2_scratch/control_void/ (must reproduce every void_v1 cottage
                .mesh byte for byte; nothing under art/ is written)
       export   the fix into art/export/void_fix_m15/ + art/blender/hac_void_fk2_m15.blend
Plain Python 3:
  python art/blender/hac_void_fk2_m15.py --check    re-assert the new meshes against void_v1
"""
import os, sys, json, math, struct, hashlib, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_void_v1 as V1               # noqa: E402  read-only: only its functions are called; two are re-bound
K = V1.K

SET = "void_fix_m15"
EXPORT = os.path.join(PROJ, "art", "export", SET)
CONTROL = os.path.join(PROJ, "FK2_scratch", "control_void")
BLEND = os.path.join(HERE, "hac_void_fk2_m15.blend")
OLD = os.path.join(PROJ, "art", "export", "void_v1")
PREFIX = "rbxasset://HAC/"
TEXTURE = "rbxasset://HAC/void_v1/hac_void_palette.png"     # the shipped palette, unchanged (asserted identical)
LUAU_NAME = "VoidManifestM15Fix.luau"
GENERATOR = "art/blender/hac_void_fk2_m15.py"
BID = V1.BID
FULL = BID + "_full"
SUFFIX = "_m15b"
PIECES = ["%s_%s" % (BID, r) for r in V1.BUILD_ORDER]
LIGHTS = BID + "_stage1_lights"
# every object of the two cottage assets: (object name, asset that builds it)
OBJECTS = [(o, BID) for o in PIECES] + [(LIGHTS, BID), (FULL, FULL)]
EXPECT_CHANGED = {FULL, LIGHTS, BID + "_trim", BID + "_signature"}
SHIFT = 0.02
WINS = [(30.0, 2.55, 0.46), (150.0, 2.55, 0.46), (210.0, 2.55, 0.38), (330.0, 2.55, 0.38),
        (120.0, 4.0, 0.3), (0.0, 3.95, 0.34)]        # = hac_void_v1.c_trim's list (asserted against its source)
LENS_GROW = 0.02


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def lens_dir():
    """the telescope axis d in Roblox axes (hac_void_v1.c_signature: TEL_AZ, TEL_ALT; Blender -> Roblox (x, z, -y))"""
    az, alt = math.radians(42.0), math.radians(34.0)
    bx, by, bz = math.cos(az) * math.cos(alt), math.sin(az) * math.cos(alt), math.sin(alt)
    return (bx, bz, -by)


# ================================================================== Blender side
if V1.IN_BLENDER:
    import bpy
    V = V1.V
    Matrix = V1.Matrix
    RAD = V1.RAD
    rot_xyz = V1.rot_xyz
    facet, star = V1.facet, V1.star
    PLINTH_TOP, WALL_D = V1.PLINTH_TOP, V1.WALL_D

    def c_trim_m15(b, lit, rng):
        """hac_void_v1.c_trim with the round-window stack moved SHIFT outward (glass, lit card, muntins); the door,
        hood, star and lantern lines are copied unchanged, in the same order (so the triangle order is the same)"""
        R, at, M = facet(90.0, WALL_D)
        hw, v0, vs = 0.5, PLINTH_TOP, PLINTH_TOP + 1.55
        arch = [(-hw, v0), (hw, v0)] + [(hw * math.cos(math.pi * i / 6), vs + hw * math.sin(math.pi * i / 6))
                                        for i in range(7)]
        frame = [(x * 1.24, v0 + (z - v0) * 1.07) for x, z in arch]
        b.prism_y(frame, -0.03, 0.09, "vd_cream", M=M)
        b.prism_y(arch, 0.05, 0.15, "vd_door", M=M)
        b.box(at(0.0, 0.15, v0 + 1.55), (0.07, 0.05, 1.5), "vd_iron", R)
        b.box(at(0.3, 0.19, v0 + 0.95), (0.1, 0.08, 0.1), "vd_gold", R)
        lit.cyl(at(0.0, 0.11, v0 + 1.72), 0.17, 0.06, "lit", sides=6, R=R @ rot_xyz(x=-90))
        b.cyl(at(0.0, 0.08, v0 + 1.72), 0.24, 0.08, "vd_cream", sides=6, R=R @ rot_xyz(x=-90))
        hz = vs + hw * 1.07 + 0.12
        hood = [(-0.78, hz), (0.78, hz), (0.0, hz + 0.42)]
        b.prism_y(hood, -0.02, 0.58, "vd_roof", M=M)
        b.prism_y([(-0.84, hz - 0.08), (0.84, hz - 0.08), (0.84, hz), (-0.84, hz)], -0.02, 0.62, "vd_gold", M=M)
        star(b, at(0.0, 0.05, hz + 0.95), R @ V((0, 1, 0)), 0.34, "vd_gold", points=5, up=0.08, down=0.05)
        R2, at2, _ = facet(60.0, WALL_D)
        lv = PLINTH_TOP + 1.85
        b.box(at2(0.0, 0.07, lv + 0.12), (0.08, 0.14, 0.4), "vd_iron", R2)
        b.box(at2(0.0, 0.26, lv + 0.3), (0.06, 0.4, 0.06), "vd_iron", R2)
        b.box(at2(0.0, 0.4, lv - 0.17), (0.3, 0.3, 0.05), "vd_iron", R2)
        b.cone(at2(0.0, 0.4, lv + 0.17), 0.26, 0.2, "vd_iron", sides=4, R=R2, rot=45)
        lit.box(at2(0.0, 0.4, lv), (0.22, 0.22, 0.32), "lit", R2)
        s = SHIFT
        for a, v, r in WINS:
            Rw, atw, _ = facet(a, WALL_D)
            Rr = Rw @ rot_xyz(x=-90)
            b.cyl(atw(0, -0.03, v), r + 0.12, 0.16, "vd_cream", sides=8, R=Rr, rot=22.5)        # ring: unchanged
            b.cyl(atw(0, 0.05 + s, v), r, 0.08, "glass_dark", sides=8, R=Rr, rot=22.5)         # glass: front 0.15
            lit.cyl(atw(0, 0.12 + s, v), r - 0.05, 0.03, "lit", sides=8, R=Rr, rot=22.5)       # lit card: front 0.17
            if r > 0.4:
                b.box(atw(0, 0.15 + s, v), (r * 2, 0.05, 0.07), "vd_cream", Rw)                # muntins: with the card
                b.box(atw(0, 0.15 + s, v), (0.07, 0.05, r * 2), "vd_cream", Rw)
                b.box(atw(0, 0.1, v - r - 0.16), (r * 2 + 0.3, 0.22, 0.09), "vd_cream", Rw)    # sill: unchanged

    def c_signature_m15(b, rng):
        """hac_void_v1.c_signature with the objective lens 0.02 longer (front 0.02 proud of the end ring); every other
        line copied unchanged, in the same order"""
        DECK_Z, PIVOT_Z = V1.DECK_Z, V1.PIVOT_Z
        b.cyl((0, 0, DECK_Z + 0.1), 0.34, 0.16, "vd_brass_dark", sides=8)
        b.cyl((0, 0, DECK_Z + 0.24), 0.2, PIVOT_Z - DECK_Z - 0.62, "vd_iron", sides=8, r2=0.15)
        az, alt = RAD(V1.TEL_AZ), RAD(V1.TEL_ALT)
        d = V((math.cos(az) * math.cos(alt), math.sin(az) * math.cos(alt), math.sin(alt)))
        side = V((-math.sin(az), math.cos(az), 0.0))
        Ryaw = Matrix.Rotation(az - math.pi / 2, 3, "Z")
        yoke_z = PIVOT_Z - 0.5
        b.cyl((0, 0, yoke_z - 0.14), 0.24, 0.16, "vd_brass", sides=8)
        b.box((0, 0, yoke_z + 0.05), (0.92, 0.18, 0.12), "vd_brass", Ryaw)
        for s in (-1, 1):
            arm = V((0, 0, yoke_z + 0.05)) + side * (0.42 * s)
            b.box(arm + V((0, 0, 0.27)), (0.1, 0.12, 0.56), "vd_brass_dark", Ryaw)
        P = V((0, 0, PIVOT_Z))
        Rt = d.to_track_quat("Z", "Y").to_matrix()
        back, front = P - d * 1.25, P + d * 1.95
        b.cyl(back, 0.27, 1.25 + 0.95, "vd_brass", sides=12, r2=0.31, R=Rt)
        b.cyl(back + d * 2.2, 0.36, 1.0, "vd_brass", sides=12, r2=0.38, R=Rt)
        for t, r, h in ((0.0, 0.31, 0.14), (1.25, 0.34, 0.12), (2.12, 0.39, 0.12), (3.12, 0.42, 0.1)):
            b.cyl(back + d * t, r, h, "vd_brass_dark", sides=12, R=Rt)
        b.cyl(front - d * 0.04, 0.33, 0.06 + LENS_GROW, "glass_light", sides=12, R=Rt)    # lens: front P + 1.99 d
        b.cyl(back - d * 0.32, 0.1, 0.34, "vd_iron", sides=6, R=Rt)
        b.cyl(back - d * 0.42, 0.14, 0.1, "vd_brass_dark", sides=6, R=Rt)
        up = d.cross(side).normalized()
        fb = P - d * 0.35 + up * 0.45
        b.cyl(fb, 0.08, 0.9, "vd_brass_dark", sides=6, R=Rt)
        for t in (0.15, 0.7):
            b.box(P - d * 0.35 + d * t + up * 0.36, (0.05, 0.05, 0.16), "vd_brass_dark", Rt)
        star(b, front - d * 0.5 + up * 0.385, up, 0.17, "vd_gold", points=4)

    def run(mode):
        fix = mode == "export"
        out_dir = EXPORT if fix else CONTROL
        src = open(V1.__file__, encoding="utf-8").read()
        for needle in ("wins = [(30.0, 2.55, 0.46), (150.0, 2.55, 0.46), (210.0, 2.55, 0.38), (330.0, 2.55, 0.38),",
                       "(120.0, 4.0, 0.3), (0.0, 3.95, 0.34)]",
                       'b.cyl(atw(0, -0.03, v), r + 0.12, 0.16, "vd_cream", sides=8, R=Rr, rot=22.5)',
                       'b.cyl(atw(0, 0.05, v), r, 0.08, "glass_dark", sides=8, R=Rr, rot=22.5)',
                       'lit.cyl(atw(0, 0.12, v), r - 0.05, 0.03, "lit", sides=8, R=Rr, rot=22.5)',
                       'b.box(atw(0, 0.15, v), (r * 2, 0.05, 0.07), "vd_cream", Rw)',
                       'b.cyl(front - d * 0.04, 0.33, 0.06, "glass_light", sides=12, R=Rt)',
                       '(3.12, 0.42, 0.1)', "TEL_AZ, TEL_ALT = 42.0, 34.0"):
            assert needle in src, ("hac_void_v1.py changed", needle)
        os.makedirs(out_dir, exist_ok=True)
        K.PALETTE_PATH = os.path.join(out_dir, V1.PALETTE_FILE)       # away from void_v1 BEFORE build() writes it
        K.EXPORT_ROOT = out_dir
        K.MESH_PREFIX = PREFIX + SET + "/"
        V1.ASSETS = [a for a in V1.ASSETS if a[0] in (BID, FULL)]
        if fix:
            V1.c_trim = c_trim_m15                                     # build_cottage looks them up at call time
            V1.c_signature = c_signature_m15
        sc, info = V1.build()
        st, ok = V1.stats(info)
        assert ok, "over budget / envelope"
        objs = {ob.name: ob for lst in info.values() for ob, meta in lst}
        objdir, fbxdir = os.path.join(out_dir, "obj"), os.path.join(out_dir, "fbx")
        for d_ in (objdir, fbxdir):
            if os.path.isdir(d_):
                for f in os.listdir(d_):
                    os.remove(os.path.join(d_, f))
            os.makedirs(d_, exist_ok=True)
        vl = sc.view_layers[0]
        for oname, aid in OBJECTS:
            ob = objs[oname]
            for o in sc.objects:
                o.select_set(False, view_layer=vl)
            ob.select_set(True, view_layer=vl)
            vl.objects.active = ob
            bpy.ops.wm.obj_export(filepath=os.path.join(objdir, oname + ".obj"), export_selected_objects=True,
                                  export_animation=False, apply_modifiers=True, export_uv=True, export_normals=True,
                                  export_colors=False, export_materials=True, export_triangulated_mesh=True,
                                  export_object_groups=False, export_material_groups=False, export_vertex_groups=False,
                                  export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0,
                                  path_mode="STRIP")
            if fix:
                bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, oname + ".fbx"), use_selection=True,
                                         object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                         mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP",
                                         add_leaf_bones=False)
        convert(out_dir, fix)
        if fix:
            bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        print("[fk2] RESULT", mode, "ok")


# ================================================================== converter, manifest, checks (plain Python too)
def read_mesh(path):
    data = open(path, "rb").read()
    assert data[:13] == b"version 2.00\n"
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    assert vsize == 36
    verts = [struct.unpack_from("<9f", data, 25 + 36 * i) for i in range(nv)]
    off = 25 + 36 * nv
    faces = [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]
    return verts, faces


def convert(out_dir, fix):
    base = K._load_rbx_tool()
    rbx = os.path.join(out_dir, "rbxmesh")
    if os.path.isdir(rbx):
        for f in os.listdir(rbx):
            os.remove(os.path.join(rbx, f))
    os.makedirs(rbx, exist_ok=True)
    changed = []
    for oname, aid in OBJECTS:
        objects, _, V_, T_, N_ = base.read_obj(os.path.join(out_dir, "obj", oname + ".obj"))
        by_name = {n: f for n, f in objects if f}
        assert list(by_name) == [oname], (oname, list(by_name))
        faces = by_name[oname]
        for corners, mat in faces:
            for _, ti, _ in corners:
                assert ti is not None and int(T_[ti][0] * K.COLS) == K.PIDX[mat], (oname, mat)
        verts, tris = base.build_mesh(faces, {}, V_, T_, N_, color=False)
        path = os.path.join(rbx, oname + ".mesh")
        base.write_mesh(path, verts, tris, color=False)
        info = base.check_mesh(path)
        assert info["vertex_size"] == 36 and info["faces"] == len(tris)
        assert K.signed_volume(path) > 0, (oname, "winding")
        same = open(path, "rb").read() == open(os.path.join(OLD, "rbxmesh", oname + ".mesh"), "rb").read()
        print("[fk2] %-45s %5d tris  byte-identical to void_v1: %s" % (oname, info["faces"], same))
        if not fix:
            assert same, oname
            continue
        if same:
            os.remove(path)                       # unchanged: the manifest points at the shipped void_v1 file
        else:
            os.replace(path, os.path.join(rbx, oname + SUFFIX + ".mesh"))
            changed.append(oname)
    if not fix:
        return
    assert set(changed) == EXPECT_CHANGED, ("changed objects", sorted(changed))
    write_manifest(out_dir, changed)
    check()


def write_manifest(out_dir, changed):
    old = json.load(open(os.path.join(OLD, "manifest.json"), encoding="utf-8"))
    base = K._load_rbx_tool()
    assets = {}
    for aid in (BID, FULL):
        a = json.loads(json.dumps(old["assets"][aid]))
        for oname, o in a["objects"].items():
            if oname in changed:
                info = base.check_mesh(os.path.join(out_dir, "rbxmesh", oname + SUFFIX + ".mesh"))
                o["mesh"] = SET + "/" + oname + SUFFIX + ".mesh"
                o["tris"], o["verts"] = info["faces"], info["verts"]
                o["bbox"] = [[round(x, 3) for x in info["bbox_min"]], [round(x, 3) for x in info["bbox_max"]]]
                o["size"] = [round(x, 3) for x in info["size"]]
            else:
                o["mesh"] = "void_v1/" + o["mesh"]
        LO = [min(o["bbox"][0][i] for o in a["objects"].values()) for i in range(3)]
        HI = [max(o["bbox"][1][i] for o in a["objects"].values()) for i in range(3)]
        a["bbox"] = [LO, HI]
        a["size"] = [round(h - l, 3) for l, h in zip(LO, HI)]
        a["tris"] = sum(o["tris"] for o in a["objects"].values())
        a["fix"] = ("M15 Part B FK2 (_m15b): round windows (glass 0.02 proud of the ring, lit card 0.02 proud of the "
                    "glass, muntins with the card) and the telescope lens (0.02 proud of its end ring); everything "
                    "else as void_v1 (unchanged meshes are the shipped void_v1 files)")
        assets[aid] = a
    man = {"format": old["format"], "set": SET,
           "generator": GENERATOR + " (imports art/blender/hac_void_v1.py read-only; re-binds c_trim and c_signature)",
           "axes": old["axes"], "mesh_id_prefix": PREFIX, "texture": TEXTURE,
           "mesh_note": "mesh names carry their folder under rbxasset://HAC/: void_fix_m15/ = new, void_v1/ = shipped",
           "vertex_size": 36, "palette": old["palette"], "buildOrder": old["buildOrder"], "order": [BID, FULL],
           "replaces": {"void_v1/" + o + ".mesh": SET + "/" + o + SUFFIX + ".mesh" for o in sorted(changed)},
           "assets": assets}
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    with open(os.path.join(out_dir, LUAU_NAME), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_void_fk2_m15.py from art/export/void_fix_m15/manifest.json. Do not "
                 "hand-edit. M15 Part B FK2: void_stargazer_cottage (reveal model + placed template), windows + lens.\n")
        fh.write("return [==[" + compact + "]==]\n")


def check():
    """the new meshes against void_v1: same triangle count and order; every triangle bit-identical except window
    glass / lit card / muntins (each corner moved exactly SHIFT along its facet normal) and the lens (front corners
    moved LENS_GROW along the tube axis); the manifest values the game reads identical"""
    man = json.load(open(os.path.join(EXPORT, "manifest.json"), encoding="utf-8"))
    old = json.load(open(os.path.join(OLD, "manifest.json"), encoding="utf-8"))
    for aid in (BID, FULL):
        na, oa = man["assets"][aid], old["assets"][aid]
        for k in ("bbox", "size", "tris", "parts", "origin", "castShadow", "folder", "template", "budget"):
            assert na[k] == oa[k], ("manifest", aid, k, na[k], oa[k])
        for k in ("rarity", "family", "buildingId", "pieces", "lightsShowWith"):
            assert na.get(k) == oa.get(k), (aid, k)
        assert list(na["objects"]) == list(oa["objects"])
        for on, o in na["objects"].items():
            p = oa["objects"][on]
            for k in ("group", "piece", "buildIndex", "tris", "pivot", "emissive", "colours", "color"):
                assert o[k] == p[k], (aid, on, k)
            if o["mesh"].startswith("void_v1/"):
                assert o["mesh"] == "void_v1/" + p["mesh"] and o["bbox"] == p["bbox"], (aid, on)
                assert os.path.exists(os.path.join(OLD, "rbxmesh", p["mesh"]))
    assert man["palette"] == old["palette"] and man["format"] == old["format"]
    assert sha(os.path.join(EXPORT, V1.PALETTE_FILE)) == sha(os.path.join(OLD, V1.PALETTE_FILE)), "palette differs"
    normals = [(math.cos(math.radians(a)), 0.0, -math.sin(math.radians(a))) for a, _, _ in WINS]
    d = lens_dir()
    moves = [tuple(SHIFT * x for x in n) for n in normals] + [tuple(LENS_GROW * x for x in d)]
    report = {}
    for oname in sorted(EXPECT_CHANGED):
        ov, of = read_mesh(os.path.join(OLD, "rbxmesh", oname + ".mesh"))
        nv, nf = read_mesh(os.path.join(EXPORT, "rbxmesh", oname + SUFFIX + ".mesh"))
        assert len(of) == len(nf), (oname, "triangle count")

        def colour(v):
            return K.PALETTE[int(v[6] * K.COLS)][0]

        def key(p):
            return tuple(round(x, 4) for x in p)
        old_pos = {key(v[:3]) for v in ov}
        same, by_col = 0, {}
        for i, (ft, nt) in enumerate(zip(of, nf)):
            A, B = [ov[j] for j in ft], [nv[j] for j in nt]
            if A == B:
                same += 1
                continue
            ca, cb = {colour(v) for v in A}, {colour(v) for v in B}
            assert ca == cb and len(ca) == 1, (oname, i, ca, cb)
            c = next(iter(ca))
            assert c in ("glass_dark", "vd_cream", "lit", "glass_light"), (oname, i, "a non-window/lens triangle changed", c)
            for v in B:
                if c == "glass_light":   # lens: back corners stay, front corners move along the axis
                    ok = key(v[:3]) in old_pos or key([v[k] - moves[-1][k] for k in range(3)]) in old_pos
                else:
                    ok = any(key([v[k] - m[k] for k in range(3)]) in old_pos for m in moves[:-1])
                assert ok, (oname, i, c, v[:3])
            na_ = [round(x, 3) for x in A[0][3:6]]
            if c != "glass_light":
                assert all([round(x, 3) for x in v[3:6]] == na_ for v in A + B), (oname, i, "normal changed")
            by_col[c] = by_col.get(c, 0) + 1
        ob = [[round(min(v[k] for v in ov), 3) for k in range(3)], [round(max(v[k] for v in ov), 3) for k in range(3)]]
        nb = [[round(min(v[k] for v in nv), 3) for k in range(3)], [round(max(v[k] for v in nv), 3) for k in range(3)]]
        report[oname] = {"verts_old": len(ov), "verts_new": len(nv), "tris": len(nf), "tris_identical": same,
                         "tris_moved": len(nf) - same, "moved_by_colour": by_col, "bbox_old": ob, "bbox_new": nb}
        if oname == FULL:
            assert ob == nb, ("full mesh bbox changed", ob, nb)
    luau = open(os.path.join(EXPORT, LUAU_NAME), encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "Luau manifest out of sync"
    print("[fk2] check OK", json.dumps(report))
    return report


if V1.IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        run(_argv[0] if _argv else "control")
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
