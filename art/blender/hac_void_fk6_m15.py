"""Hatch a City - M15 Part B, worker FK6: the Stargazer Cottage, third pass (_m15c). Report: docs/m15/FK6_telescope_and_sweep.md.
Contract: docs/M15_PART_B_CONTRACT.md. Starts from FK2's FIXED geometry (art/blender/hac_void_fk2_m15.py, imported
read-only: its c_trim_m15 = the round-window fix is re-used unchanged) and adds two fixes:

  1. TELESCOPE BACK END (QB1 F2). In hac_void_v1.c_signature the first vd_brass_dark ring (t 0.0, r 0.31, h 0.14) and
     the main vd_brass tube (r 0.27 -> 0.31) both START at `back` = P - 1.25 d: the tube's back cap (vd_brass, r 0.27)
     and the ring's back cap (vd_brass_dark, r 0.31) are one plane, same facing (-d) -> z-fight (PLAY, QB1 C10).
     Fix (the lens recipe): the ring moves 0.02 along +d (t 0.02 .. 0.16), so the tube's brass cap is 0.02 proud of the
     dark ring cap. The ring keeps radius, length, sides; the tube, eyepiece and everything else are unchanged.
  2. EAVE SLIT (new, FK6 PLAY): the gold wall belt (c_walls: WALL_TOP-0.24 .. WALL_TOP-0.08, r 2.65) and the gold eave
     ring (c_roof: WALL_TOP-0.06 .. ROOF_Z0, r 3.12) leave a 0.02 slit; from the street the indigo wall shows through
     it as a 1-px line that comes and goes (dark in one still, light in the next). Fix: the eave ring starts at
     WALL_TOP-0.08 (the belt top): no slit. Only the ring's lower corners move (-0.02 in height).

Every changed mesh is a NEW file with the suffix _m15c in art/export/void_fix_m15c/rbxmesh/. A mesh that comes out
byte-identical to FK2's _m15b file is NOT re-exported: the manifest points at void_fix_m15/<name>_m15b.mesh; a mesh
byte-identical to the shipped void_v1 file points at void_v1/. Expected: full + signature + roof -> _m15c; trim +
stage1_lights -> FK2's _m15b; foundation, walls, chimney -> void_v1.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_void_fk6_m15.py -- <control|export>
  control  NO override: the same pipeline into FK6_scratch/control_void/ (must reproduce void_v1 byte for byte)
  export   the fix into art/export/void_fix_m15c/ + art/blender/hac_void_fk6_m15.blend
Plain Python 3:  python art/blender/hac_void_fk6_m15.py --check
"""
import os, sys, json, math, struct, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_void_v1 as V1                 # noqa: E402  read-only
import hac_void_fk2_m15 as F2            # noqa: E402  read-only (its c_trim_m15 is re-used)
K = V1.K

SET = "void_fix_m15c"
EXPORT = os.path.join(PROJ, "art", "export", SET)
CONTROL = os.path.join(PROJ, "FK6_scratch", "control_void")
BLEND = os.path.join(HERE, "hac_void_fk6_m15.blend")
OLD = os.path.join(PROJ, "art", "export", "void_v1")
FK2DIR = os.path.join(PROJ, "art", "export", "void_fix_m15")
PREFIX = "rbxasset://HAC/"
TEXTURE = "rbxasset://HAC/void_v1/hac_void_palette.png"
LUAU_NAME = "VoidManifestM15Fix2.luau"
GENERATOR = "art/blender/hac_void_fk6_m15.py"
BID = V1.BID
FULL = BID + "_full"
SUFFIX = "_m15c"
PIECES = ["%s_%s" % (BID, r) for r in V1.BUILD_ORDER]
LIGHTS = BID + "_stage1_lights"
OBJECTS = [(o, BID) for o in PIECES] + [(LIGHTS, BID), (FULL, FULL)]
EXPECT_NEW = {FULL, BID + "_signature", BID + "_roof"}
EXPECT_FK2 = {BID + "_trim", LIGHTS}
RING_SHIFT = 0.02
EAVE_DROP = 0.02


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def tel_dir():
    az, alt = math.radians(V1.TEL_AZ if hasattr(V1, "TEL_AZ") else 42.0), math.radians(34.0)
    az = math.radians(42.0)
    bx, by, bz = math.cos(az) * math.cos(alt), math.sin(az) * math.cos(alt), math.sin(alt)
    return (bx, bz, -by)                                   # Blender -> Roblox axes (x, z, -y)


# ================================================================== Blender side
if V1.IN_BLENDER:
    import bpy
    V, Matrix, RAD, star = V1.V, V1.Matrix, V1.RAD, V1.star
    frustum = V1.frustum

    def c_signature_m15c(b, rng):
        """FK2's c_signature_m15 (lens 0.02 proud) with the first dark ring moved 0.02 along +d (t 0.02 .. 0.16), so
        the tube's back cap stands 0.02 proud of the ring's back cap; every other line unchanged, same order"""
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
        for t, r, h in ((0.0 + RING_SHIFT, 0.31, 0.14), (1.25, 0.34, 0.12), (2.12, 0.39, 0.12), (3.12, 0.42, 0.1)):
            b.cyl(back + d * t, r, h, "vd_brass_dark", sides=12, R=Rt)
        b.cyl(front - d * 0.04, 0.33, 0.06 + F2.LENS_GROW, "glass_light", sides=12, R=Rt)     # FK2's lens fix
        b.cyl(back - d * 0.32, 0.1, 0.34, "vd_iron", sides=6, R=Rt)
        b.cyl(back - d * 0.42, 0.14, 0.1, "vd_brass_dark", sides=6, R=Rt)
        up = d.cross(side).normalized()
        fb = P - d * 0.35 + up * 0.45
        b.cyl(fb, 0.08, 0.9, "vd_brass_dark", sides=6, R=Rt)
        for t in (0.15, 0.7):
            b.box(P - d * 0.35 + d * t + up * 0.36, (0.05, 0.05, 0.16), "vd_brass_dark", Rt)
        star(b, front - d * 0.5 + up * 0.385, up, 0.17, "vd_gold", points=4)

    def c_roof_m15c(b, rng):
        """hac_void_v1.c_roof with the eave ring starting at the gold belt's top (WALL_TOP - 0.08, was - 0.06): no slit;
        every other line copied unchanged, same order (the star scatter draws the same rng sequence)"""
        WALL_TOP, ROOF_Z0, ROOF_EAVE_R = V1.WALL_TOP, V1.ROOF_Z0, V1.ROOF_EAVE_R
        FLARE_Z, FLARE_R, DECK_Z, DECK_R, CHIM_AZ = V1.FLARE_Z, V1.FLARE_R, V1.DECK_Z, V1.DECK_R, V1.CHIM_AZ
        roof_r = V1.roof_r
        frustum(b, WALL_TOP - 0.06 - EAVE_DROP, ROOF_Z0, ROOF_EAVE_R - 0.08, ROOF_EAVE_R - 0.08, "vd_gold")  # eave ring
        frustum(b, ROOF_Z0, FLARE_Z, ROOF_EAVE_R, FLARE_R, "vd_roof", bottom="vd_roof_dark")
        zb0, zb1 = 7.25, 7.5
        frustum(b, FLARE_Z, zb0, FLARE_R, roof_r(zb0), "vd_roof")
        frustum(b, zb0, zb1, roof_r(zb0) + 0.03, roof_r(zb1) + 0.03, "vd_roof_light")
        frustum(b, zb1, DECK_Z, roof_r(zb1), DECK_R, "vd_roof")
        frustum(b, DECK_Z - 0.05, DECK_Z + 0.14, DECK_R + 0.16, DECK_R + 0.16, "vd_gold", top="vd_attic")
        k = (FLARE_R - DECK_R) / (DECK_Z - FLARE_Z)
        placed = []
        for i in range(30):
            if len(placed) >= 11:
                break
            z = rng.uniform(FLARE_Z + 0.35, DECK_Z - 0.45)
            a = rng.uniform(0, 360)
            if abs(((a - CHIM_AZ + 180) % 360) - 180) < 22 and z > 6.6:
                continue
            if any(abs(((a - pa + 180) % 360) - 180) * roof_r(z) * math.pi / 180 < 0.8 and abs(z - pz) < 0.8
                   for pa, pz in placed):
                continue
            placed.append((a, z))
            r = roof_r(z)
            n = V((math.cos(RAD(a)), math.sin(RAD(a)), k))
            c = V((r * math.cos(RAD(a)), r * math.sin(RAD(a)), z)) + n.normalized() * 0.005
            big = rng.random() < 0.3
            star(b, c, n, 0.3 if big else 0.2, "vd_gold", points=5 if big else 4, spin=rng.uniform(0, 72))
        kf = (ROOF_EAVE_R - FLARE_R) / (FLARE_Z - ROOF_Z0)
        for a in (20.0, 92.0, 200.0, 290.0):
            z = (ROOF_Z0 + FLARE_Z) / 2
            r = ROOF_EAVE_R + (FLARE_R - ROOF_EAVE_R) * 0.5
            n = V((math.cos(RAD(a)), math.sin(RAD(a)), kf))
            star(b, V((r * math.cos(RAD(a)), r * math.sin(RAD(a)), z)) + n.normalized() * 0.005, n, 0.17,
                 "vd_gold", points=4, spin=a)

    def run(mode):
        fix = mode == "export"
        out_dir = EXPORT if fix else CONTROL
        src = open(V1.__file__, encoding="utf-8").read()
        for needle in ('frustum(b, WALL_TOP - 0.06, ROOF_Z0, ROOF_EAVE_R - 0.08, ROOF_EAVE_R - 0.08, "vd_gold")',
                       'frustum(b, WALL_TOP - 0.24, WALL_TOP - 0.08, WALL_R + 0.05, WALL_R + 0.05, "vd_gold")',
                       "for t, r, h in ((0.0, 0.31, 0.14), (1.25, 0.34, 0.12), (2.12, 0.39, 0.12), (3.12, 0.42, 0.1)):",
                       'b.cyl(back, 0.27, 1.25 + 0.95, "vd_brass", sides=12, r2=0.31, R=Rt)',
                       "zb0, zb1 = 7.25, 7.5", "for i in range(30):", "for a in (20.0, 92.0, 200.0, 290.0):"):
            assert needle in src, ("hac_void_v1.py changed", needle)
        os.makedirs(out_dir, exist_ok=True)
        K.PALETTE_PATH = os.path.join(out_dir, V1.PALETTE_FILE)
        K.EXPORT_ROOT = out_dir
        K.MESH_PREFIX = PREFIX + SET + "/"
        V1.ASSETS = [a for a in V1.ASSETS if a[0] in (BID, FULL)]
        if fix:
            V1.c_trim = F2.c_trim_m15
            V1.c_signature = c_signature_m15c
            V1.c_roof = c_roof_m15c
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
        print("[fk6] RESULT", mode, "ok")


# ================================================================== converter, manifest, checks (plain Python too)
read_mesh = F2.read_mesh


def convert(out_dir, fix):
    base = K._load_rbx_tool()
    rbx = os.path.join(out_dir, "rbxmesh")
    if os.path.isdir(rbx):
        for f in os.listdir(rbx):
            os.remove(os.path.join(rbx, f))
    os.makedirs(rbx, exist_ok=True)
    where = {}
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
        data = open(path, "rb").read()
        same_v1 = data == open(os.path.join(OLD, "rbxmesh", oname + ".mesh"), "rb").read()
        fk2 = os.path.join(FK2DIR, "rbxmesh", oname + "_m15b.mesh")
        same_fk2 = os.path.exists(fk2) and data == open(fk2, "rb").read()
        print("[fk6] %-45s %5d tris  =void_v1 %s  =FK2 _m15b %s" % (oname, info["faces"], same_v1, same_fk2))
        if not fix:
            assert same_v1, oname
            continue
        if same_v1:
            os.remove(path)
            where[oname] = "void_v1/" + oname + ".mesh"
        elif same_fk2:
            os.remove(path)
            where[oname] = "void_fix_m15/" + oname + "_m15b.mesh"
        else:
            os.replace(path, os.path.join(rbx, oname + SUFFIX + ".mesh"))
            where[oname] = SET + "/" + oname + SUFFIX + ".mesh"
    if not fix:
        return
    new = {o for o, w in where.items() if w.startswith(SET)}
    fk2 = {o for o, w in where.items() if w.startswith("void_fix_m15/")}
    assert new == EXPECT_NEW and fk2 == EXPECT_FK2, ("unexpected", sorted(new), sorted(fk2))
    write_manifest(out_dir, where)
    check()


def write_manifest(out_dir, where):
    old = json.load(open(os.path.join(OLD, "manifest.json"), encoding="utf-8"))
    base = K._load_rbx_tool()
    assets = {}
    for aid in (BID, FULL):
        a = json.loads(json.dumps(old["assets"][aid]))
        for oname, o in a["objects"].items():
            o["mesh"] = where[oname]
            if not where[oname].startswith("void_v1/"):
                root = PROJ + "/art/export/" + where[oname].split("/")[0]
                info = base.check_mesh(os.path.join(root, "rbxmesh", where[oname].split("/")[1]))
                o["tris"], o["verts"] = info["faces"], info["verts"]
                o["bbox"] = [[round(x, 3) for x in info["bbox_min"]], [round(x, 3) for x in info["bbox_max"]]]
                o["size"] = [round(x, 3) for x in info["size"]]
        LO = [min(o["bbox"][0][i] for o in a["objects"].values()) for i in range(3)]
        HI = [max(o["bbox"][1][i] for o in a["objects"].values()) for i in range(3)]
        a["bbox"] = [LO, HI]
        a["size"] = [round(h - l, 3) for l, h in zip(LO, HI)]
        a["tris"] = sum(o["tris"] for o in a["objects"].values())
        a["fix"] = ("M15 Part B FK6 (_m15c): FK2's windows + lens, plus the telescope back end (first dark ring 0.02 "
                    "along the tube: the brass tube cap is 0.02 proud of it) and the eave slit closed (eave ring from "
                    "the gold belt's top); unchanged meshes are the shipped void_v1 or FK2 void_fix_m15 files")
        assets[aid] = a
    man = {"format": old["format"], "set": SET,
           "generator": GENERATOR + " (imports hac_void_v1.py and hac_void_fk2_m15.py read-only; re-binds c_trim, "
                                    "c_signature and c_roof)",
           "axes": old["axes"], "mesh_id_prefix": PREFIX, "texture": TEXTURE,
           "mesh_note": "mesh names carry their folder under rbxasset://HAC/: void_fix_m15c/ = new (FK6), "
                        "void_fix_m15/ = FK2, void_v1/ = shipped",
           "vertex_size": 36, "palette": old["palette"], "buildOrder": old["buildOrder"], "order": [BID, FULL],
           "replaces": {**{"void_fix_m15/" + o + "_m15b.mesh": where[o] for o in sorted(EXPECT_NEW - {BID + "_roof"})},
                        "void_v1/" + BID + "_roof.mesh": where[BID + "_roof"]},
           "assets": assets}
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    with open(os.path.join(out_dir, LUAU_NAME), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_void_fk6_m15.py from art/export/void_fix_m15c/manifest.json. Do not "
                 "hand-edit. M15 Part B FK6: void_stargazer_cottage (reveal model + placed template), FK2's windows + "
                 "lens + telescope back end + eave slit. Supersedes VoidManifestM15Fix.luau.\n")
        fh.write("return [==[" + compact + "]==]\n")


def check():
    """new meshes against their reference (FK2's _m15b for full / signature, void_v1 for roof): same triangle count and
    order; every triangle bit-identical except vd_brass_dark ring triangles (every corner + RING_SHIFT along the tube
    axis) and vd_gold eave-ring triangles (lower corners - EAVE_DROP in height, upper corners unchanged); bbox of the
    placed Base identical; the manifest values the game reads identical to void_v1's"""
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
    assert man["palette"] == old["palette"] and man["format"] == old["format"]
    assert sha(os.path.join(EXPORT, V1.PALETTE_FILE)) == sha(os.path.join(OLD, V1.PALETTE_FILE)), "palette differs"
    d = tel_dir()
    ring = tuple(RING_SHIFT * x for x in d)
    report = {}
    refs = {FULL: os.path.join(FK2DIR, "rbxmesh", FULL + "_m15b.mesh"),
            BID + "_signature": os.path.join(FK2DIR, "rbxmesh", BID + "_signature_m15b.mesh"),
            BID + "_roof": os.path.join(OLD, "rbxmesh", BID + "_roof.mesh")}
    eave_low = None
    for oname in sorted(EXPECT_NEW):
        ov, of = read_mesh(refs[oname])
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
            assert c in ("vd_brass_dark", "vd_gold"), (oname, i, "an unexpected triangle changed", c)
            for v in B:
                if c == "vd_brass_dark":
                    ok = key([v[k] - ring[k] for k in range(3)]) in old_pos
                else:
                    ok = key(v[:3]) in old_pos or key([v[0], v[1] + EAVE_DROP, v[2]]) in old_pos
                    if key(v[:3]) not in old_pos:
                        eave_low = round(v[1], 4)
                assert ok, (oname, i, c, v[:3])
            na_ = [round(x, 3) for x in A[0][3:6]]
            assert all([round(x, 3) for x in v[3:6]] == na_ for v in A + B), (oname, i, "normal changed")
            by_col[c] = by_col.get(c, 0) + 1
        ob = [[round(min(v[k] for v in ov), 3) for k in range(3)], [round(max(v[k] for v in ov), 3) for k in range(3)]]
        nb = [[round(min(v[k] for v in nv), 3) for k in range(3)], [round(max(v[k] for v in nv), 3) for k in range(3)]]
        report[oname] = {"ref": os.path.relpath(refs[oname], PROJ), "verts_ref": len(ov), "verts_new": len(nv),
                         "tris": len(nf), "tris_identical": same, "tris_moved": len(nf) - same,
                         "moved_by_colour": by_col, "bbox_ref": ob, "bbox_new": nb}
        if oname == FULL:
            assert ob == nb, ("full mesh bbox changed", ob, nb)
    luau = open(os.path.join(EXPORT, LUAU_NAME), encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "Luau manifest out of sync"
    report["eave_ring_new_bottom_roblox_y"] = eave_low
    print("[fk6] check OK", json.dumps(report))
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
