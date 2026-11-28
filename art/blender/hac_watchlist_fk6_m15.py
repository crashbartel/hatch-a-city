"""Hatch a City - M15 Part B, worker FK6: four of FK2's watch-list buildings that FLICKER in Play (coincident faces),
fixed with the lens recipe (the face that fought moves 0.02 proud, so no two faces of different colours are coplanar).
Report: docs/m15/FK6_telescope_and_sweep.md (sweep table, pairs). Contract: docs/M15_PART_B_CONTRACT.md.

  id                set           pair (PLAY)                                 fix (Roblox axes = OBJ axes, studs)
  jp_tea_stall      japanese_v1   back wall plaster / corner post wood_natural  both corner posts (x -2.7..-2.5 and
                                  share the -x / +x side faces and the back face 1.0..1.2) grow 0.02 outward at the side
                                  (hac_japanese_v1.b_tea_stall lines 485-487)   (x -2.72 / 1.22) and at the back (z 2.62)
  mv_cloth_stall    medieval_v2   back wall plaster / back-left corner post     the post (x -2.6..-2.4, z 2.3..2.5) grows
                                  timber share the -x side and back faces      0.02 outward: x -2.62 and z 2.52
                                  (hac_medieval_v2.b_cloth_stall 127 / 147-148)
  cy_synth_club     cyberpunk_v1  door canopy: indigo slab and cyan lip share   the cyan lip's front face moves 0.02
                                  the front face (hac_cyberpunk_v1 755-756)     forward (z -1.90 -> -1.92)
  ww_general_store  wildwest_v1   false front (sand) / its two timber_dk posts  each post's outer side face moves 0.02
                                  share the outer side faces (x = +-3.1)       out (x -3.12 / 3.12)
                                  (hac_wildwest_v1.build_store 720 / 723-724)

METHOD (differs from FK2 on purpose, said in the report): the shipped generators of these four sets are large and
each has its own pipeline; instead of re-running them, this file edits the SHIPPED OBJ of the one building (read
only; never rewritten) in plain Python: it selects the faces of one colour that lie completely inside a stated box,
asserts that their vertices are used by no other face, moves only the vertices that lie on the stated plane by the
stated amount, and writes the edited OBJ into a NEW folder. The kit's own converter (tools/obj_to_rbxmesh via
hac_suburban_kit._load_rbx_tool, the same call every set uses) turns it into the .mesh. A CONTROL run converts the
unedited shipped OBJ with the same code and must reproduce all four shipped .mesh files of each building byte for
byte. The exact generator line change is written in the report for the set owners. Blender (headless) then imports
the edited OBJs and saves the editable art/blender/hac_watchlist_fk6_m15.blend.

Outputs (new folders, new names; shipped sets untouched):
  art/export/<set>_fix_m15c/obj/<id>.obj            edited copy of the shipped OBJ (all four objects of the building)
  art/export/<set>_fix_m15c/rbxmesh/<id>_Base_m15c.mesh   the only changed mesh
  art/export/medieval_fix_m15c/rbxmesh/mv_cloth_stall_{stage1_lights,stage2_extras,stage3_resident}.mesh
      byte copies of the shipped medieval_v2 files (ImportBuildingsV2 takes ONE folder prefix and plain file names)
  art/export/<set>_fix_m15c/manifest.json + <Luau name>   the lane's shipped manifest entry of that one id, only the
      mesh names changed (folder-qualified under rbxasset://HAC/, except medieval: plain names under the new folder)

Plain Python 3:   python art/blender/hac_watchlist_fk6_m15.py control | export | check
Blender headless: "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
                      --python art/blender/hac_watchlist_fk6_m15.py -- blend
"""
import os, sys, json, shutil, hashlib, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
EXPORT = os.path.join(PROJ, "art", "export")
LANE_STUDIO = os.path.join(PROJ, "lanes", "pb_qa", "studio")
CONTROL = os.path.join(PROJ, "FK6_scratch", "control_watch")
BLEND = os.path.join(HERE, "hac_watchlist_fk6_m15.blend")
SUFFIX = "_m15c"
D = 0.02
EPS = 0.002

# id -> set, new folder, lane manifest file, new Luau name, mesh naming ("qualified" or "plain"), material, edits
#   edits: list of (box_lo, box_hi, [(axis, plane value, delta), ...]); axis 0 x, 1 y (up), 2 z (front is -z)
SPECS = {
    "jp_tea_stall": dict(
        set="japanese_v1", folder="japanese_fix_m15c", lane="JapaneseManifest.luau",
        luau="JapaneseManifestM15Fix.luau", naming="qualified", mat="wood_natural",
        edits=[((-2.7, 0.35, 0.1), (-2.5, 3.4, 2.6), [(0, -2.7, -D), (2, 2.6, +D)]),
               ((1.0, 0.35, 0.1), (1.2, 3.4, 2.6), [(0, 1.2, +D), (2, 2.6, +D)])],
        line="hac_japanese_v1.b_tea_stall: the two corner posts `base.bounds(X0, X0 + 0.2, Y0, Y1 - 0.7, ...)` and "
             "`base.bounds(X1 - 0.2, X1, Y0, Y1 - 0.7, ...)` -> `base.bounds(X0 - 0.02, X0 + 0.2, Y0 - 0.02, Y1 - 0.7, "
             "...)` and `base.bounds(X1 - 0.2, X1 + 0.02, Y0 - 0.02, Y1 - 0.7, ...)`"),
    "mv_cloth_stall": dict(
        set="medieval_v2", folder="medieval_fix_m15c", lane="MedievalManifestV2.luau",
        luau="MedievalManifestV2M15Fix.luau", naming="plain", mat="timber",
        edits=[((-2.6, 0.42, 2.3), (-2.4, 3.25, 2.5), [(0, -2.6, -D), (2, 2.5, +D)])],
        line="hac_medieval_v2.b_cloth_stall: the back-left corner post (X0 + 0.1, Y0 + 0.1) of the post loop -> its own "
             "line `base.bounds(X0 - 0.02, X0 + 0.2, Y0 - 0.02, Y0 + 0.2, ZD, ZW + 0.05, \"timber\")`"),
    "cy_synth_club": dict(
        set="cyberpunk_v1", folder="cyberpunk_fix_m15c", lane="CyberpunkManifest.luau",
        luau="CyberpunkManifestM15Fix.luau", naming="qualified", mat="cy_cyan",
        edits=[((-1.11, 2.1, -1.9), (1.11, 2.33, -1.82), [(2, -1.9, -D)])],
        line="hac_cyberpunk_v1.b_synth_club: `base.bounds(-1.11, 1.11, HY1 + 1.02, HY1 + 1.1, 2.1, 2.33, \"cy_cyan\")` -> "
             "`... HY1 + 1.02, HY1 + 1.12, ...`"),
    "ww_general_store": dict(
        set="wildwest_v1", folder="wildwest_fix_m15c", lane="WildWestManifest.luau",
        luau="WildWestManifestM15Fix.luau", naming="qualified", mat="timber_dk",
        edits=[((-3.1, 0.25, -1.96), (-2.8, 4.75, -1.76), [(0, -3.1, -D)]),
               ((2.8, 0.25, -1.96), (3.1, 4.75, -1.76), [(0, 3.1, +D)])],
        line="hac_wildwest_v1.build_store: `for x in (-2.95, 2.95): b.box((x, yf + 0.36, 2.5), (0.3, 0.2, 4.5), "
             "\"timber_dk\", 0)` -> `for x in (-2.96, 2.96): b.box((x, yf + 0.36, 2.5), (0.32, 0.2, 4.5), ...)`"),
}
GROUPS = ("Base", "stage1_lights", "stage2_extras", "stage3_resident")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def rbx_tool():
    sys.path.insert(0, os.path.join(PROJ, "tools"))
    import obj_to_rbxmesh as base   # the converter every set calls through hac_suburban_kit._load_rbx_tool
    return base


def lane_manifest(name):
    t = open(os.path.join(LANE_STUDIO, name), encoding="utf-8").read()
    return json.loads(t[t.index("[==[") + 4: t.rindex("]==]")])


def convert_obj(obj_path, oname, out_path):
    base = rbx_tool()
    objects, _, V_, T_, N_ = base.read_obj(obj_path)
    by_name = {n: f for n, f in objects if f}
    verts, tris = base.build_mesh(by_name[oname], {}, V_, T_, N_, color=False)
    base.write_mesh(out_path, verts, tris, color=False)
    return base.check_mesh(out_path)


def edit_obj(src, dst, bid, spec):
    """returns a report; raises on any surprise"""
    lines = open(src, encoding="utf-8").read().split("\n")
    vline = []                     # vertex index -> line number
    faces = []                     # (object, material, [vertex indices], line number)
    obj, mat = None, None
    for i, l in enumerate(lines):
        if l.startswith("v "):
            vline.append(i)
        elif l.startswith("o "):
            obj = l[2:].strip()
        elif l.startswith("usemtl "):
            mat = l[7:].strip()
        elif l.startswith("f "):
            idx = [int(t.split("/")[0]) for t in l.split()[1:]]
            idx = [k - 1 if k > 0 else len(vline) + k for k in idx]
            faces.append((obj, mat, idx, i))

    def pos(k):
        return [float(x) for x in lines[vline[k]].split()[1:4]]

    report = {"edits": []}
    moved_total = set()
    for lo, hi, moves in spec["edits"]:
        sel = [f for f in faces if f[0] == bid + "_Base" and f[1] == spec["mat"] and
               all(all(lo[a] - EPS <= pos(k)[a] <= hi[a] + EPS for a in range(3)) for k in f[2])]
        assert sel, (bid, "no face selected in", lo, hi)
        vs = {k for f in sel for k in f[2]}
        selids = {f[3] for f in sel}
        for f in faces:
            if f[3] not in selids:
                assert not (vs & set(f[2])), (bid, "a selected vertex is shared with another face", f[0], f[1])
        moved = {}
        for k in sorted(vs):
            p = pos(k)
            for axis, val, delta in moves:
                if abs(p[axis] - val) <= 1e-4:
                    p[axis] = round(val + delta, 6)
                    moved[k] = moved.get(k, 0) + 1
            if k in moved:
                lines[vline[k]] = "v %.6f %.6f %.6f" % tuple(p)
        assert moved, (bid, "nothing on the planes")
        moved_total |= set(moved)
        report["edits"].append({"box": [lo, hi], "moves": moves, "faces_selected": len(sel),
                                "verts_selected": len(vs), "verts_moved": len(moved)})
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))
    report["verts_moved_total"] = len(moved_total)
    return report


def control():
    """convert each building's UNEDITED shipped OBJ with the same code: all four .mesh must equal the shipped files"""
    os.makedirs(CONTROL, exist_ok=True)
    out = {}
    for bid, s in SPECS.items():
        src = os.path.join(EXPORT, s["set"], "obj", bid + ".obj")
        for g in GROUPS:
            on = bid + "_" + g
            p = os.path.join(CONTROL, on + ".mesh")
            convert_obj(src, on, p)
            same = open(p, "rb").read() == open(os.path.join(EXPORT, s["set"], "rbxmesh", on + ".mesh"), "rb").read()
            out[on] = same
            print("[fk6w] control %-40s byte-identical to shipped: %s" % (on, same))
    assert all(out.values()), "control failed"
    print("[fk6w] control OK")
    return out


def export():
    control()
    base = rbx_tool()
    summary = {}
    for bid, s in SPECS.items():
        root = os.path.join(EXPORT, s["folder"])
        for sub in ("obj", "rbxmesh"):
            d = os.path.join(root, sub)
            if os.path.isdir(d):
                for f in os.listdir(d):
                    os.remove(os.path.join(d, f))
            os.makedirs(d, exist_ok=True)
        src = os.path.join(EXPORT, s["set"], "obj", bid + ".obj")
        dst = os.path.join(root, "obj", bid + ".obj")
        rep = edit_obj(src, dst, bid, s)
        shutil.copy2(os.path.join(EXPORT, s["set"], "obj", bid + ".mtl"), os.path.join(root, "obj", bid + ".mtl"))
        newname = bid + "_Base" + SUFFIX + ".mesh"
        info = convert_obj(dst, bid + "_Base", os.path.join(root, "rbxmesh", newname))
        # the other three objects of the edited OBJ must still convert to the shipped bytes
        for g in GROUPS[1:]:
            on = bid + "_" + g
            tmp = os.path.join(CONTROL, "edited_" + on + ".mesh")
            convert_obj(dst, on, tmp)
            assert open(tmp, "rb").read() == open(os.path.join(EXPORT, s["set"], "rbxmesh", on + ".mesh"), "rb").read(), on
            if s["naming"] == "plain":
                shutil.copy2(os.path.join(EXPORT, s["set"], "rbxmesh", on + ".mesh"), os.path.join(root, "rbxmesh", on + ".mesh"))
        write_manifest(bid, s, info)
        rep["mesh"] = s["folder"] + "/" + newname
        summary[bid] = rep
    json.dump(summary, open(os.path.join(PROJ, "FK6_scratch", "watch_edit_report.json"), "w"), indent=1)
    print("[fk6w] export", json.dumps(summary))
    check()


def write_manifest(bid, s, info):
    old = lane_manifest(s["lane"])
    man = json.loads(json.dumps(old))
    man["buildings"] = {bid: json.loads(json.dumps(old["buildings"][bid]))}
    if isinstance(man.get("order"), list):
        man["order"] = [bid]
    b = man["buildings"][bid]
    if s["naming"] == "qualified":
        man["mesh_id_prefix"] = "rbxasset://HAC/"
        for on, o in b["objects"].items():
            o["mesh"] = (s["folder"] + "/" + bid + "_Base" + SUFFIX + ".mesh") if on == bid + "_Base" else (s["set"] + "/" + o["mesh"])
    else:
        man["mesh_id_prefix"] = "rbxasset://HAC/" + s["folder"] + "/"
        b["objects"][bid + "_Base"]["mesh"] = bid + "_Base" + SUFFIX + ".mesh"
    assert man["texture"] == old["texture"], "texture must stay the shipped palette"
    ob = b["objects"][bid + "_Base"]
    for k in ("verts",):
        if k in ob:
            ob[k] = info["verts"]
    man["fix"] = ("M15 Part B FK6 (_m15c): %s; only the Base mesh changed; generated by "
                  "art/blender/hac_watchlist_fk6_m15.py from the lane manifest %s" % (s["line"], s["lane"]))
    root = os.path.join(EXPORT, s["folder"])
    with open(os.path.join(root, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    with open(os.path.join(root, s["luau"]), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_watchlist_fk6_m15.py from art/export/%s/manifest.json. Do not hand-edit. "
                 "M15 Part B FK6: %s only (coincident faces fixed, Base mesh _m15c).\n" % (s["folder"], bid))
        fh.write("return [==[" + compact + "]==]\n")


def read_mesh(path):
    import struct
    data = open(path, "rb").read()
    assert data[:13] == b"version 2.00\n"
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    verts = [struct.unpack_from("<9f", data, 25 + 36 * i) for i in range(nv)]
    off = 25 + 36 * nv
    faces = [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]
    return verts, faces


def check():
    """per building: same triangle count and order as the shipped Base; every triangle bit-identical except the
    selected colour's triangles, whose corners are either unchanged or moved by exactly 0.02 along one axis (the
    stated planes); normals and UVs unchanged; Base bbox identical; manifest identical to the lane's except mesh names
    (and the medieval prefix), the stated verts count and the `fix` note"""
    rep = {}
    for bid, s in SPECS.items():
        root = os.path.join(EXPORT, s["folder"])
        ov, of = read_mesh(os.path.join(EXPORT, s["set"], "rbxmesh", bid + "_Base.mesh"))
        nv, nf = read_mesh(os.path.join(root, "rbxmesh", bid + "_Base" + SUFFIX + ".mesh"))
        assert len(of) == len(nf), (bid, "tris")
        key = lambda p: tuple(round(x, 4) for x in p)
        oldpos = {key(v[:3]) for v in ov}
        same, moved = 0, 0
        for ft, nt in zip(of, nf):
            A, B = [ov[j] for j in ft], [nv[j] for j in nt]
            if A == B:
                same += 1
                continue
            moved += 1
            for va, vb in zip(A, B):
                assert va[3:] == vb[3:], (bid, "normal / uv changed")
                d = [vb[k] - va[k] for k in range(3)]
                nz = [abs(x) for x in d if abs(x) > 1e-5]
                # a corner on two stated planes moves on both axes (the post grows at the side AND at the back)
                assert len(nz) <= 2 and all(abs(x - D) < 1e-4 for x in nz), (bid, "unexpected move", d)
        lo = lambda vs: [round(min(v[k] for v in vs), 3) for k in range(3)]
        hi = lambda vs: [round(max(v[k] for v in vs), 3) for k in range(3)]
        assert lo(ov) == lo(nv) and hi(ov) == hi(nv), (bid, "Base bbox changed", lo(ov), hi(ov), lo(nv), hi(nv))
        man = json.load(open(os.path.join(root, "manifest.json"), encoding="utf-8"))
        old = lane_manifest(s["lane"])
        ob, nb = old["buildings"][bid], man["buildings"][bid]
        for k in ob:
            if k != "objects":
                assert ob[k] == nb[k], (bid, k)
        for on, o in ob["objects"].items():
            for k, v in o.items():
                if k not in ("mesh", "verts"):
                    assert nb["objects"][on][k] == v, (bid, on, k)
        assert man["texture"] == old["texture"] and man["format"] == old["format"]
        luau = open(os.path.join(root, s["luau"]), encoding="utf-8").read()
        assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man
        rep[bid] = {"tris": len(nf), "tris_identical": same, "tris_moved": moved, "base_bbox": [lo(nv), hi(nv)],
                    "tris_manifest_total": nb["tris"], "collision_bbox_manifest": nb["bbox"]}
    print("[fk6w] check OK", json.dumps(rep))
    return rep


if __name__ == "__main__":
    try:
        import bpy
        IN_BLENDER = True
    except ImportError:
        IN_BLENDER = False
    if IN_BLENDER:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        assert argv[:1] == ["blend"], "Blender mode: -- blend"
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for bid, s in SPECS.items():
            col = bpy.data.collections.new(bid + SUFFIX)
            bpy.context.scene.collection.children.link(col)
            before = set(bpy.data.objects)
            bpy.ops.wm.obj_import(filepath=os.path.join(EXPORT, s["folder"], "obj", bid + ".obj"),
                                  forward_axis="NEGATIVE_Z", up_axis="Y")
            for ob in set(bpy.data.objects) - before:
                for c in list(ob.users_collection):
                    c.objects.unlink(ob)
                col.objects.link(ob)
                ob.location.x += 0.0
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        print("[fk6w] blend saved", BLEND)
    else:
        mode = sys.argv[1] if len(sys.argv) > 1 else ""
        {"control": control, "export": export, "check": check}.get(mode, lambda: print(__doc__))()
