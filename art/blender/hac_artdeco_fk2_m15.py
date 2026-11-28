"""Hatch a City - M15 Part B, worker FK2 round 2: two Art Deco buildings without the coincident faces that flicker in
Play. Report: docs/m15/FK2_stargazer_windows.md (section "Round 2").

The shipped generator art/blender/hac_artdeco_v1.py is IMPORTED READ-ONLY (never edited, never re-run in its export
mode; art/export/artdeco_v1/ and studio/ArtdecoManifest.luau stay byte-identical). This file builds only the two ids
below with the kit's own build / export / convert path into art/export/artdeco_fix_m15/, after re-binding their two
build functions (copies of the shipped ones; only the lines named here differ):

  ad_brass_flats   b_brass_flats_m15: the top brass speed-line band `bands(..., (G + 2.6, Z1 - 0.12), ...)` ran from
                   Z1 - 0.12 to Z1, so its top cap (a full rounded slab over the whole roof) lay in the plane of the cream
                   roof top (Z1 = 5.3): from above the deck flickered brass / cream. Now that band is Z1 - 0.10 .. Z1 + 0.02,
                   0.02 proud of the roof (same thickness 0.12; the brass deck Play mostly showed stays brass). The lower
                   band (G + 2.6) is unchanged.
  ad_sunburst_bank b_sunburst_bank_m15: the three plinth steps (`bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, ...)`, stone /
                   sand / stone, heights G + 0.2 / G + 0.4 / ZB) share their back face and both side faces: sand and stone
                   flickered along the back and sides. Now step 2 (sand) is inset 0.02 and step 1 (stone) 0.04 at the back
                   and both sides, so the top step's faces hide them there; the fronts of the steps are unchanged.

Only the Base mesh of each building changes. A mesh that comes out byte-identical to the shipped one is not written:
the manifest points at the shipped artdeco_v1 file. New files (final names):
  art/export/artdeco_fix_m15/rbxmesh/ad_brass_flats_Base_m15b.mesh
  art/export/artdeco_fix_m15/rbxmesh/ad_sunburst_bank_Base_m15b.mesh
Manifest: format hac-artdeco-v1/1 (studio/ImportArtdeco.luau), mesh_id_prefix "rbxasset://HAC/" with folder-qualified
mesh names, texture = the shipped artdeco_v1 palette (byte-identical copy asserted); Luau copy ArtdecoManifestM15Fix.luau.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_artdeco_fk2_m15.py -- <control | export>
  control: no override, into FK2_scratch/control_artdeco/ (must reproduce all 8 shipped meshes of the two ids byte for byte)
  export:  the fix into art/export/artdeco_fix_m15/ + art/blender/hac_artdeco_fk2_m15.blend
Plain Python 3:  python art/blender/hac_artdeco_fk2_m15.py --check
"""
import os, sys, json, math, struct, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_artdeco_v1 as AD            # noqa: E402  read-only: only its functions are called; two are re-bound
K = AD.K

SET = "artdeco_fix_m15"
EXPORT = os.path.join(PROJ, "art", "export", SET)
CONTROL = os.path.join(PROJ, "FK2_scratch", "control_artdeco")
BLEND = os.path.join(HERE, "hac_artdeco_fk2_m15.blend")
OLD = os.path.join(PROJ, "art", "export", "artdeco_v1")
PREFIX = "rbxasset://HAC/"
TEXTURE = "rbxasset://HAC/artdeco_v1/hac_artdeco_palette.png"
LUAU_NAME = "ArtdecoManifestM15Fix.luau"
GENERATOR = "art/blender/hac_artdeco_fk2_m15.py"
IDS = ["ad_brass_flats", "ad_sunburst_bank"]
SUFFIX = "_m15b"
BUILD_JSON = "artdeco_fix_build.json"
EXPECT_CHANGED = {"ad_brass_flats_Base", "ad_sunburst_bank_Base"}


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


# ================================================================== Blender side
if AD.IN_BLENDER:
    import bpy
    G, LIT = AD.G, AD.LIT
    facade = AD.facade
    rblock, bands, ribbon, porthole, chevrons = AD.rblock, AD.bands, AD.ribbon, AD.porthole, AD.chevrons
    planter, deco_lamp, figure, cornice, field, sunburst = AD.planter, AD.deco_lamp, AD.figure, AD.cornice, AD.field, AD.sunburst

    def b_brass_flats_m15(S):
        """hac_artdeco_v1.b_brass_flats; only the top band's height differs (see the module note)"""
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        base.cbox(0, 2.65, 7.0, 1.6, G - 0.02, G + 0.03, "lawn", 0.3)
        X0, X1, Y0, Y1, Z1 = -2.9, 2.9, -2.4, 1.15, 5.3
        C = (0, (Y0 + Y1) / 2)
        D = (Y1 - Y0) / 2
        rblock(base, X0, X1, Y0, Y1, G, G + 0.45, "deco_black", r=1.0, corners=("fr",))
        rblock(base, X0, X1, Y0, Y1, G + 0.45, Z1, "deco_cream", r=1.0, corners=("fr",))
        bands(base, X0, X1, Y0, Y1, (G + 2.6, Z1 - 0.10), "deco_brass", r=1.0, corners=("fr",), t=0.12, out=0.06)  # FK2
        for v, runs in ((G + 1.55, ((0, 2), (1, 2))), (G + 3.75, ((1, 2), (0, 1)))):
            ribbon(base, lit, "front", D, C, 1.9, v, 1.0, 3, u=-1.7, lit_run=runs[0], mull="deco_brass")
            ribbon(base, lit, "front", D, C, 1.4, v, 1.0, 2, u=1.25, lit_run=runs[1], mull="deco_brass")
        for v in (G + 1.55, G + 3.75):
            ribbon(base, lit, "right", X1, (0, C[1]), 1.6, v, 1.0, 2, u=0.45, lit_run=(0, 1), mull="deco_brass")
            porthole(base, lit, "left", -X0, 0.0, v, r=0.3, C=(0, C[1]), frame="deco_brass", on=v < 2)
        SX0, SX1 = -0.55, 0.55
        base.bounds(SX0 - 0.15, SX1 + 0.15, Y1 - 0.2, Y1 + 0.3, G + 0.45, Z1 + 1.1, "deco_sand")
        R, at = facade("front", Y1 + 0.3, (0, 0))
        base.fbox(at(0, 0.03, G + 3.35), (0.8, 0.08, 3.1), "deco_glass", R)
        lit.fbox(at(0, 0.075, G + 3.6), (0.72, 0.03, 2.3), LIT, R)
        for v in (G + 2.6, G + 3.6, G + 4.6):
            base.fbox(at(0, 0.11, v), (0.8, 0.08, 0.1), "deco_brass", R)
        base.bounds(SX0 - 0.05, SX1 + 0.05, Y1 - 0.15, Y1 + 0.25, Z1 + 1.1, Z1 + 1.45, "deco_sand")
        base.bounds(SX0 + 0.15, SX1 - 0.15, Y1 - 0.1, Y1 + 0.2, Z1 + 1.45, Z1 + 1.75, "deco_gold")
        chevrons(base, "front", Y1 + 0.3, (0, 0), 1.3, Z1 + 0.75, 3, h=0.3, band="deco_black")
        base.fbox(at(0, 0.04, G + 0.95), (1.0, 0.1, 1.55), "deco_black", R)
        base.fbox(at(0, 0.09, G + 0.9), (0.72, 0.08, 1.4), "deco_teal", R)
        base.fbox(at(0, 0.45, G + 1.85), (1.5, 0.8, 0.1), "deco_brass", R)
        for sx in (-1,):
            base.bounds(X0, X0 + 0.9, Y0, Y1, Z1, Z1 + 0.45, "deco_sand")
        base.bounds(X0 + 0.2, X0 + 0.7, Y0 + 0.4, Y1 - 0.4, Z1 + 0.45, Z1 + 0.8, "deco_sand")
        bands(base, 1.0, X1, Y0 + 1.6, Y1, (Z1 + 0.45,), "deco_teal", r=1.0, corners=("fr",), t=0.08, out=0.0)
        for x, y in ((2.6, 0.85), (1.3, 1.1), (2.85, -0.4)):
            base.bounds(x - 0.04, x + 0.04, y - 0.04, y + 0.04, Z1, Z1 + 0.45, "deco_brass")
        K.hedge(ex, -3.2, -1.0, 2.0, 2.45, z=G, h=0.5)
        K.hedge(ex, 1.0, 3.2, 2.0, 2.45, z=G, h=0.5)
        planter(ex, -0.85, 1.75, w=0.45, d=0.45, ph=0.7)
        planter(ex, 0.85, 1.75, w=0.45, d=0.45, ph=0.7)
        deco_lamp(ex, lit, 2.6, 3.05, G, h=1.4, s=0.9)
        figure(res, (0.45, 2.75, G), shirt="deco_mint", hat=None)

    def b_sunburst_bank_m15(S):
        """hac_artdeco_v1.b_sunburst_bank; only the plinth steps' back and side faces differ (see the module note)"""
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        X0, X1, Y0, Y1, ZB, Z1 = -3.05, 3.05, -2.7, 0.8, G + 0.6, 5.7
        C = (0, (Y0 + Y1) / 2)
        D = (Y1 - Y0) / 2
        for i, (out, z) in enumerate(((0.55, G + 0.2), (0.35, G + 0.4), (0.15, ZB))):
            ins = 0.02 * (2 - i)                                                             # FK2: 0.04 / 0.02 / 0
            base.bounds(X0 - 0.1 + ins, X1 + 0.1 - ins, Y0 - 0.1 + ins, Y1 + out + 0.25 * (2 - i) * 0.0 + out, G, z,
                        ("deco_stone", "deco_sand", "deco_stone")[i])
        base.bounds(X0, X1, Y0, Y1, ZB, Z1, "deco_cream")
        cornice(base, X0, X1, Y0, Y1, Z1, h=0.2, mat="deco_sand", line="deco_gold")
        base.bounds(X0 + 0.1, X1 - 0.1, Y0 + 0.1, Y1 - 0.1, Z1 + 0.2, Z1 + 0.5, "deco_cream")
        R, at = facade("front", D, C)
        for su in (-2.75, -1.6, 1.6, 2.75):
            base.fbox(at(su, 0.12, (ZB + Z1) / 2), (0.42, 0.24, Z1 - ZB), "deco_sand", R)
            base.fbox(at(su, 0.25, Z1 - 0.35), (0.5, 0.1, 0.3), "deco_gold", R)
        for su, on in ((-2.18, True), (2.18, False)):
            base.fbox(at(su, 0.03, ZB + 2.2), (0.7, 0.08, 3.0), "deco_glass", R)
            if on:
                lit.fbox(at(su, 0.075, ZB + 1.55), (0.62, 0.03, 1.6), LIT, R)
            else:
                lit.fbox(at(su, 0.075, ZB + 3.0), (0.62, 0.03, 1.2), LIT, R)
            for v in (ZB + 1.2, ZB + 2.2, ZB + 3.2):
                base.fbox(at(su, 0.11, v), (0.7, 0.06, 0.08), "deco_bronze", R)
            base.fbox(at(su, 0.11, ZB + 2.2), (0.07, 0.06, 3.0), "deco_bronze", R)
        FX = 1.15
        FY1 = Y1 + 0.45
        base.bounds(-FX, FX, Y1 - 0.1, FY1, ZB, 7.4, "deco_cream")
        for sx in (-1, 1):
            base.bounds(sx * FX - 0.22, sx * FX + 0.22, FY1 - 0.15, FY1 + 0.12, ZB, 7.7, "deco_sand")
        Rf, atf = facade("front", FY1, (0, 0))
        base.fbox(atf(0, 0.03, ZB + 1.15), (1.15, 0.08, 2.3), "deco_black", Rf)
        base.fbox(atf(0, 0.08, ZB + 1.0), (0.85, 0.06, 2.0), "deco_bronze", Rf)
        base.fbox(atf(0, 0.11, ZB + 1.0), (0.05, 0.04, 2.0), "deco_gold", Rf)
        lit.fbox(atf(0, 0.1, ZB + 2.1), (0.8, 0.03, 0.18), LIT, Rf)
        base.fbox(atf(0, 0.03, ZB + 3.65), (1.9, 0.06, 2.4), "deco_black", Rf)
        sunburst(base, "front", FY1, (0, 0), 0.0, ZB + 2.55, 1.0, n=9, w0=0.06, w1=0.16)
        lit.fbox(atf(0, 0.075, ZB + 3.4), (0.3, 0.03, 0.5), LIT, Rf)
        base.bounds(-0.8, 0.8, Y1 - 0.05, FY1 - 0.05, 7.4, 7.85, "deco_sand")
        base.bounds(-0.45, 0.45, Y1, FY1 - 0.1, 7.85, 8.25, "deco_gold")
        base.cone((0, (Y1 + FY1) / 2, 8.25), 0.3, 0.6, "deco_gold", sides=4, rot=45)
        chevrons(base, "front", FY1, (0, 0), 1.9, 6.75, 4, h=0.3)
        for sx in (-1, 1):
            base.bounds(sx * 2.9 - 0.25, sx * 2.9 + 0.25, Y1 - 0.4, Y1 + 0.1, Z1 + 0.2, Z1 + 0.9, "deco_sand")
            base.cone((sx * 2.9, Y1 - 0.15, Z1 + 0.9), 0.25, 0.45, "deco_gold", sides=4, rot=45)
        for side, dist in (("left", -X0), ("right", X1)):
            field(base, lit, side, dist, (0, C[1]), 2.4, ZB + 1.0, Z1 - 0.6, 3, 2, seed=5, lit_frac=0.4)
        field(base, None, "back", D, C, 4.6, ZB + 1.0, Z1 - 0.6, 4, 2)
        for sx in (-1, 1):
            deco_lamp(ex, lit, sx * 1.7, 2.65, G, h=1.6)
            planter(ex, sx * 2.9, 2.75, w=0.65, d=0.65, ph=0.9)
        figure(res, (0.8, 2.6, G), shirt="deco_teal_dark", hat="deco_black")

    def run(mode):
        fix = mode == "export"
        out_dir = EXPORT if fix else CONTROL
        src = open(AD.__file__, encoding="utf-8").read()
        for needle in ('bands(base, X0, X1, Y0, Y1, (G + 2.6, Z1 - 0.12), "deco_brass", r=1.0, corners=("fr",), t=0.12, out=0.06)',
                       "base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + out + 0.25 * (2 - i) * 0.0 + out, G, z,",
                       "X0, X1, Y0, Y1, Z1 = -2.9, 2.9, -2.4, 1.15, 5.3",
                       "X0, X1, Y0, Y1, ZB, Z1 = -3.05, 3.05, -2.7, 0.8, G + 0.6, 5.7"):
            assert needle in src, ("hac_artdeco_v1.py changed", needle)
        os.makedirs(out_dir, exist_ok=True)
        K.PALETTE_PATH = os.path.join(out_dir, AD.PALETTE_FILE)       # away from artdeco_v1 BEFORE the build writes it
        K.EXPORT_ROOT = out_dir
        K.MESH_PREFIX = PREFIX + SET + "/"
        specs = [b for b in AD.ALL_BUILDINGS if b[0] in IDS]
        fns = dict(AD.BUILD_FN)
        if fix:
            fns["ad_brass_flats"] = b_brass_flats_m15
            fns["ad_sunburst_bank"] = b_sunburst_bank_m15
        sc, info = K.build_buildings("hac_artdeco_fk2", specs, fns, palette_path=K.PALETTE_PATH)
        K.export_set(sc, specs, info, out_dir, BUILD_JSON, GENERATOR)
        K.convert_set(out_dir, BUILD_JSON, "kit_manifest.json", theme_note="artdeco")
        post(out_dir, fix)
        if fix:
            bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        print("[fk2ad] RESULT", mode, "ok")


# ================================================================== post-processing and checks (plain Python too)
def read_mesh(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    assert data[:13] == b"version 2.00\n" and vsize == 36
    verts = [struct.unpack_from("<9f", data, 25 + 36 * i) for i in range(nv)]
    off = 25 + 36 * nv
    return verts, [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]


def post(out_dir, fix):
    rbx = os.path.join(out_dir, "rbxmesh")
    old = json.load(open(os.path.join(OLD, "manifest.json"), encoding="utf-8"))
    changed = []
    for bid in IDS:
        for oname, o in old["buildings"][bid]["objects"].items():
            p = os.path.join(rbx, o["mesh"])
            same = open(p, "rb").read() == open(os.path.join(OLD, "rbxmesh", o["mesh"]), "rb").read()
            print("[fk2ad] %-36s byte-identical to artdeco_v1: %s" % (oname, same))
            if not fix:
                assert same, oname
                continue
            if same:
                os.remove(p)
            else:
                os.replace(p, os.path.join(rbx, oname + SUFFIX + ".mesh"))
                changed.append(oname)
    if not fix:
        return
    assert set(changed) == EXPECT_CHANGED, changed
    os.remove(os.path.join(out_dir, "kit_manifest.json"))
    base = K._load_rbx_tool()
    blds = {}
    for bid in IDS:
        b = json.loads(json.dumps(old["buildings"][bid]))
        for oname, o in b["objects"].items():
            if oname in changed:
                info = base.check_mesh(os.path.join(rbx, oname + SUFFIX + ".mesh"))
                o["mesh"] = SET + "/" + oname + SUFFIX + ".mesh"
                o["tris"], o["verts"] = info["faces"], info["verts"]
                o["bbox"] = [[round(x, 3) for x in info["bbox_min"]], [round(x, 3) for x in info["bbox_max"]]]
                o["size"] = [round(x, 3) for x in info["size"]]
            else:
                o["mesh"] = "artdeco_v1/" + o["mesh"]
        b["fix"] = "M15 Part B FK2 (_m15b): see art/blender/hac_artdeco_fk2_m15.py"
        blds[bid] = b
    man = {"format": old["format"], "theme": old["theme"], "part": old["part"], "set": SET,
           "generator": GENERATOR + " (imports art/blender/hac_artdeco_v1.py read-only; re-binds two build functions)",
           "axes": old["axes"], "mesh_id_prefix": PREFIX, "texture": TEXTURE,
           "mesh_note": "mesh names carry their folder under rbxasset://HAC/: artdeco_fix_m15/ = new, artdeco_v1/ = shipped",
           "vertex_size": 36, "foot": old["foot"], "palette": old["palette"], "order": IDS,
           "replaces": {"artdeco_v1/" + o + ".mesh": SET + "/" + o + SUFFIX + ".mesh" for o in sorted(changed)},
           "buildings": blds}
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    with open(os.path.join(out_dir, LUAU_NAME), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_artdeco_fk2_m15.py from art/export/artdeco_fix_m15/manifest.json. Do "
                 "not hand-edit. M15 Part B FK2: ad_brass_flats roof band, ad_sunburst_bank plinth steps.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()


def check():
    """the two new Base meshes against artdeco_v1: same triangle count and order; outside the changed boxes every
    triangle bit-identical; the changed ones only of the expected colours, moved only along the expected axes by the
    expected amounts; building bbox / CollisionBox / tris / palette identical"""
    man = json.load(open(os.path.join(EXPORT, "manifest.json"), encoding="utf-8"))
    old = json.load(open(os.path.join(OLD, "manifest.json"), encoding="utf-8"))
    assert man["palette"] == old["palette"] and man["format"] == old["format"]
    assert sha(os.path.join(EXPORT, AD.PALETTE_FILE)) == sha(os.path.join(OLD, AD.PALETTE_FILE)), "palette differs"
    for bid in IDS:
        nb_, ob_ = man["buildings"][bid], old["buildings"][bid]
        for k in ("bbox", "size", "tris", "parts", "rarity", "family", "signature", "maxHeight", "budget"):
            assert nb_[k] == ob_[k], (bid, k)
        for on, o in nb_["objects"].items():
            p = ob_["objects"][on]
            for k in ("role", "group", "tris", "pivot", "emissive", "colours", "color"):
                assert o[k] == p[k], (bid, on, k)
            if o["mesh"].startswith("artdeco_v1/"):
                assert o["mesh"] == "artdeco_v1/" + p["mesh"] and o["bbox"] == p["bbox"]
    # allowed moves per building: (colour set, list of displacement vectors in Roblox axes)
    allowed = {"ad_brass_flats_Base": ({"deco_brass"}, [(0.0, 0.02, 0.0)]),
               # Blender inset +x (left side x0), -x (right x1), +y at the back (Roblox -z)
               "ad_sunburst_bank_Base": ({"deco_stone", "deco_sand"},
                                         [(sx * a, 0.0, 0.0) for sx in (1, -1) for a in (0.02, 0.04)] +
                                         [(0.0, 0.0, -a) for a in (0.02, 0.04)])}
    report = {}
    for oname in sorted(EXPECT_CHANGED):
        ov, of = read_mesh(os.path.join(OLD, "rbxmesh", oname + ".mesh"))
        nv, nf = read_mesh(os.path.join(EXPORT, "rbxmesh", oname + SUFFIX + ".mesh"))
        assert len(of) == len(nf), (oname, "triangle count")
        cols_ok, moves = allowed[oname]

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
            assert ca == cb and len(ca) == 1 and ca <= cols_ok, (oname, i, ca, cb)
            for v in B:
                p = v[:3]
                ok = key(p) in old_pos
                # a corner may move along one or two axes (a box corner inset at the back AND a side)
                for m1 in moves:
                    for m2 in [(0, 0, 0)] + moves:
                        if key([p[k] - m1[k] - m2[k] for k in range(3)]) in old_pos:
                            ok = True
                assert ok, (oname, i, p)
            c = next(iter(ca))
            by_col[c] = by_col.get(c, 0) + 1
        ob = [[round(min(v[k] for v in ov), 3) for k in range(3)], [round(max(v[k] for v in ov), 3) for k in range(3)]]
        nb = [[round(min(v[k] for v in nv), 3) for k in range(3)], [round(max(v[k] for v in nv), 3) for k in range(3)]]
        assert ob == nb, (oname, "bbox", ob, nb)
        report[oname] = {"verts_old": len(ov), "verts_new": len(nv), "tris": len(nf), "tris_identical": same,
                         "tris_moved": len(nf) - same, "moved_by_colour": by_col, "bbox": nb}
    luau = open(os.path.join(EXPORT, LUAU_NAME), encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "Luau manifest out of sync"
    print("[fk2ad] check OK", json.dumps(report))
    return report


if AD.IN_BLENDER:
    _argv2 = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        run(_argv2[0] if _argv2 else "control")
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
