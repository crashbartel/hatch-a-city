"""Hatch a City - city wall kit `walls_v1`, tier "Cottage Stone" (worker B62, M13 Part 3, contract row A10).
Report: docs/m13/B62_wall_art.md. NOT wired into the game: the import recipe and its manifest are DRAFTS in
B62_scratch/ (ImportWalls.luau, WallsManifest.luau); nothing under src/, studio/ or lanes/ is touched.

A fieldstone wall with a slate coping and small hanging lanterns, as a modular kit (contract section 3 sizes, studs):

  wl_bay_low     bay_low     8 x 3   x 1   fieldstone panel, coping 2.5..3.0
  wl_bay_high    bay_high    8 x 5   x 1   fieldstone panel, coping 4.5..5.0
  wl_post_low    post_low    2 x 3.6 x 2   pier, slab + pyramid cap
  wl_post_high   post_high   2 x 5.6 x 2   pier, coping-coloured belt at 2.5..3.0 (= the low run's coping line, so a
                                           low run meeting a high run at this post reads as one continuous band)
  wl_gate_post   gate_post   2 x 6.5 x 2   taller pier, the same belt, flat cap at 5.8..6.5 (the arch sits on it)
  wl_arch        arch        12 x (6.5..9.5) x 2   9 voussoirs + keystone + slate band, legs on both gate posts;
                                           clear opening 8 (x -4..4), clear height >= 7.5 everywhere under it
  wl_lantern     lantern     wall plate + bracket + hanging lantern; glass = wl_lantern_stage1_lights (lit_warm)

PIECE FRAME (every piece): origin = bottom centre of the INNER face line (y = 0 is the ground). Blender: X along the
run, +Z up, the wall's thickness runs from y = 0 (inner face, exactly) to y = +T (outer face): Blender +Y = OUTWARD.
After export (forward -Z): Roblox X along the run, +Y up, inner face at local Z = 0, thickness on local -Z, i.e. the
piece's LookVector (-Z) points OUTWARD, away from the plot. The arch's origin is at GROUND level under the middle of
the opening (its geometry starts at y 6.5); a lantern's origin is its wall-plate point on a post's OUTER face, and
each post kind lists that point (lanternMount) in the manifest.

Flat-shaded house style (one palette colour per face) like the winter / decor sets. Stones are single-sided plates
(2 tris each, written with fixed outward normals) in front of a recessed dark mortar core: that is what keeps a
fieldstone bay at ~100 tris. Nothing pokes inward past the inner face (y 0) or past the nominal box.

Pipeline = hac_decor_v1.py: the shared kit art/blender/hac_suburban_kit.py is imported READ-ONLY and re-pointed; its
39 suburban columns are kept (col 38 = lit_warm), wall colours appended, palette written as
art/export/walls_v1/hac_walls_palette.png; mesh prefix rbxasset://HAC/walls_v1/.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_walls_v1.py -- <mode>
Modes: stats | renders | all (build, export OBJ/FBX, .mesh + manifest + DRAFT Luau manifest, .blend, renders)
Plain Python 3:  python art/blender/hac_walls_v1.py --check
"""
import os, sys, json, math, random, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "walls_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-18", "m13p3")
BLEND = os.path.join(HERE, "hac_walls_v1.blend")
SCRATCH = os.path.join(PROJ, "B62_scratch")
LUAU = os.path.join(SCRATCH, "WallsManifest.luau")      # DRAFT (studio/ when approved by the lead)
COTTAGE_OBJ = os.path.join(PROJ, "art", "export", "cozy_cottage.obj")   # reference only, never exported
BUILD_JSON = "walls_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_walls_palette.png"
MESH_PREFIX = "rbxasset://HAC/walls_v1/"
FORMAT = "hac-walls-v1/1"
GENERATOR = "art/blender/hac_walls_v1.py"
TIER = "cottage_stone"

WALL_COLOURS = [
    ("wl_stone_a",     "9A8470", False),   # warm grey-brown fieldstone (main)
    ("wl_stone_b",     "877160", False),   # darker brown
    ("wl_stone_c",     "AB9781", False),   # lighter warm (still far from the snow)
    ("wl_stone_d",     "7F7167", False),   # cooler grey
    ("wl_mortar",      "4E4239", False),   # recessed mortar core
    ("wl_coping",      "5A6C83", False),   # slate coping sides, belts, caps
    ("wl_coping_top",  "6E8299", False),   # slate coping tops, pyramid caps
    ("wl_iron",        "34363E", False),   # lantern bracket + frame
    ("wl_iron_dark",   "25272D", False),   # lantern roof
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + WALL_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9

# id, kind (template name), nominal size (Roblox X, Y top, Z thickness) or None, tri budget, castShadow
PIECES = [
    ("wl_bay_low", "bay_low", (8.0, 3.0, 1.0), 150, True),
    ("wl_bay_high", "bay_high", (8.0, 5.0, 1.0), 150, True),
    ("wl_post_low", "post_low", (2.0, 3.6, 2.0), 150, True),
    ("wl_post_high", "post_high", (2.0, 5.6, 2.0), 150, True),
    ("wl_gate_post", "gate_post", (2.0, 6.5, 2.0), 200, True),
    ("wl_arch", "arch", (12.0, 9.5, 2.0), 450, True),
    ("wl_lantern", "lantern", None, 80, False),
]
PIECE = {p[0]: p for p in PIECES}
SET_BUDGET = sum(p[3] for p in PIECES)
POSTS = ("wl_post_low", "wl_post_high", "wl_gate_post")
MOUNT_Z = {"wl_post_low": 2.75, "wl_post_high": 4.75, "wl_gate_post": 5.45}   # lantern wall-plate height
POST_T = 2.0
LIGHT_BL = (0.0, 0.95, -1.1)          # glass centre relative to the lantern origin (Blender)
ARCH = {"opening": 8.0, "post_x": 5.0, "springing": 7.5, "crown_under": 8.5, "top": 9.5, "base": 6.5}
BAY_STRETCH = (0.85, 1.15)            # X scale a layout may give a bay to close a run (flat colours: no texture smear)

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


def b2r(p):
    """Blender (x, y, z) -> Roblox (x, z, -y)"""
    return [round(p[0], 4) + 0.0, round(p[2], 4) + 0.0, round(-p[1], 4) + 0.0]


def extras():
    """per-piece manifest extras (Roblox axes, relative to the piece origin)"""
    ex = {}
    for bid, kind, nom, budget, shadow in PIECES:
        e = {"kind": kind}
        if nom:
            e["nominal"] = list(nom)
        if bid in POSTS:
            m = (0.0, POST_T, MOUNT_Z[bid])
            e["lanternMount"] = {"position": b2r(m), "facing": "-Z",
                                 "note": "lantern origin on the post's OUTER face; same rotation as the post"}
            e["lanternLight"] = b2r((m[0] + LIGHT_BL[0], m[1] + LIGHT_BL[1], m[2] + LIGHT_BL[2]))
        if kind in ("bay_low", "bay_high"):
            e["stretchX"] = list(BAY_STRETCH)
        if kind == "arch":
            e["arch"] = {"clearWidth": ARCH["opening"], "clearHeightMin": ARCH["springing"],
                         "gatePostOrigins": [[-ARCH["post_x"], 0, 0], [ARCH["post_x"], 0, 0]],
                         "footprint": [12.0, 2.0], "bottom": ARCH["base"], "top": ARCH["top"],
                         "note": "origin at ground under the middle of the opening on the inner face line; legs sit "
                                 "on both gate post caps (y 6.5); underside 7.5 at the posts, 8.3 at the keystone"}
        if kind == "lantern":
            e["lightPoint"] = b2r(LIGHT_BL)
        ex[bid] = e
    return ex


# ================================================================== Blender side
if IN_BLENDER:
    V = Vector
    RAD = math.radians
    STONES = ("wl_stone_a", "wl_stone_b", "wl_stone_c", "wl_stone_d")
    STONE_W = (5, 3, 3, 2)

    def rng_for(bid):
        return random.Random(zlib.crc32(bid.encode()))

    def slab(b, x0, x1, y0, y1, z0, z1, mat, top=None):
        return b.prism(K.oct_pts((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, 0), z0, z1, mat, top=top)

    def split_run(rng, u0, u1, lmin, lmax, first=True):
        """stone lengths filling u0..u1 (staggered first stone)"""
        out, u = [], u0
        while u < u1 - 1e-6:
            L = rng.uniform(lmin * 0.55 if first else lmin, lmax)
            first = False
            if u1 - (u + L) < lmin * 0.7:
                L = u1 - u
            out.append((u, min(u + L, u1)))
            u += L
        return out

    def pick(rng, prev):
        while True:
            c = rng.choices(STONES, STONE_W)[0]
            if c != prev:
                return c

    def plates(b, rng, O, U, N, u0, u1, courses, lmin, lmax, gap=0.14, bulge=0.05, jit=0.05):
        """single-sided stone plates on a face. O = face origin, U = along-face unit, N = outward normal; a point is
        O + U*u + Z*v - N*d with d in [0, bulge] (stones only sink INTO the wall, never past the face plane)."""
        O, U, N, Z = V(O), V(U), V(N), V((0, 0, 1))
        g = gap / 2
        n = 0
        for v0, v1 in courses:
            prev = None
            for a, c in split_run(rng, u0, u1, lmin, lmax):
                if c - a < 2 * g + 0.2:
                    continue
                col = pick(rng, prev)
                prev = col
                uv = [(a + g + rng.uniform(0, jit), v0 + g + rng.uniform(0, jit)),
                      (c - g - rng.uniform(0, jit), v0 + g + rng.uniform(0, jit)),
                      (c - g - rng.uniform(0, jit), v1 - g - rng.uniform(0, jit)),
                      (a + g + rng.uniform(0, jit), v1 - g - rng.uniform(0, jit))]
                vs = [b.bm.verts.new(O + U * u + Z * v - N * rng.uniform(0, bulge)) for u, v in uv]
                f = b._face(vs, col)
                f.normal_update()
                if f.normal.dot(N) < 0:
                    f.normal_flip()
                f[b.keep] = 1                     # Builder.finish must not "fix" an open plate's normal
                n += 1
        return n

    def open_quad(b, xy, h, N, col):
        """one vertical single-sided quad between two (x, y) points, z 0..h, facing N"""
        vs = [b.bm.verts.new((x, y, z)) for (x, y), z in zip((xy[0], xy[1], xy[1], xy[0]), (0, 0, h, h))]
        f = b._face(vs, col)
        f.normal_update()
        if f.normal.dot(V(N)) < 0:
            f.normal_flip()
        f[b.keep] = 1

    def courses(z0, z1, n, rng, wob=0.12):
        """n course bands from z0 to z1 with slightly uneven heights"""
        cuts = [z0 + (z1 - z0) * i / n + (rng.uniform(-wob, wob) if 0 < i < n else 0) for i in range(n + 1)]
        return list(zip(cuts[:-1], cuts[1:]))

    REC = 0.12   # mortar core recess behind the stone faces

    def coping(b, zc, x0=-4.0, x1=4.0, t=1.0, h=0.5):
        prof = [(0.0, zc), (t, zc), (t, zc + h * 0.5), (t - 0.22, zc + h), (0.22, zc + h), (0.0, zc + h * 0.5)]
        edge = ["wl_coping", "wl_coping", "wl_coping_top", "wl_coping_top", "wl_coping_top", "wl_coping"]
        b.prism_x(prof, x0, x1, "wl_coping", edge_mats=edge, cap="wl_coping")

    def bay(S, rng, H, n_courses):
        b = S.add("Base")
        zc = H - 0.5
        slab(b, -4.0, 4.0, REC, 1.0 - REC, 0.0, zc, "wl_mortar")
        coping(b, zc)
        crs_in = courses(0.0, zc, n_courses, rng)
        crs_out = courses(0.0, zc, n_courses, rng)
        plates(b, rng, (0, 0, 0), (1, 0, 0), (0, -1, 0), -4.0, 4.0, crs_in, 1.5, 2.8)
        plates(b, rng, (0, 1.0, 0), (1, 0, 0), (0, 1, 0), -4.0, 4.0, crs_out, 1.5, 2.8)

    def b_bay_low(S, rng):
        bay(S, rng, 3.0, 3)

    def b_bay_high(S, rng):
        bay(S, rng, 5.0, 5)

    def post(S, rng, body, bands, cap):
        """2 x 2 pier: recessed core, stone plates on all four faces between the bands, coping-coloured belt(s),
        cap = ("pyramid", top) or ("flat", top)"""
        b = S.add("Base")
        T = POST_T
        slab(b, -1 + REC, 1 - REC, REC, T - REC, 0.0, body, "wl_mortar")
        zones, z = [], 0.0
        for z0, z1, n in bands:
            zones.append((z, z0, n))
            slab(b, -1, 1, 0, T, z0, z1, "wl_coping", top="wl_coping_top")
            z = z1
        zones.append((z, body, None))
        faces = [((-1, 0, 0), (1, 0, 0), (0, -1, 0), 2.0),      # inner face (y 0)
                 ((1, T, 0), (-1, 0, 0), (0, 1, 0), 2.0),       # outer face (y T)
                 ((-1, T, 0), (0, -1, 0), (-1, 0, 0), T),       # left side (x -1)
                 ((1, 0, 0), (0, 1, 0), (1, 0, 0), T)]          # right side (x +1)
        for sx in (-1, 1):            # close the core's corner notches (else a see-through slit in every mortar joint)
            for y0, ny in ((0.0, -1), (T, 1)):
                yi, xi = y0 - ny * 0.06, sx * 0.94
                open_quad(b, [(sx * (1 - 0.2), yi), (xi, yi)], body, (0, ny, 0), "wl_mortar")
                open_quad(b, [(xi, y0 - ny * 0.2), (xi, yi)], body, (sx, 0, 0), "wl_mortar")
        for z0, z1, n in zones:
            n = n if n is not None else max(1, round((z1 - z0) / 0.95))
            for O, U, N, L in faces:
                plates(b, rng, O, U, N, 0.0, L, courses(z0, z1, n, rng, 0.08), 0.8, 1.3)
        kind, top = cap
        if kind == "flat":
            slab(b, -1, 1, 0, T, body, top, "wl_coping", top="wl_coping_top")
        else:
            slab(b, -1, 1, 0, T, body, body + 0.25, "wl_coping", top="wl_coping_top")
            b.cone((0, T / 2, body + 0.25), math.sqrt(2) * 0.94, top - body - 0.25, "wl_coping_top", sides=4, rot=45,
                   under="wl_coping")

    def b_post_low(S, rng):
        post(S, rng, 3.0, [], ("pyramid", 3.6))

    def b_post_high(S, rng):
        post(S, rng, 5.0, [(2.5, 3.0, 3)], ("pyramid", 5.6))

    def b_gate_post(S, rng):
        post(S, rng, 5.8, [(2.5, 3.0, 3)], ("flat", 6.5))

    def b_arch(S, rng):
        """legs on both gate posts, 9 voussoirs (keystone in slate, dropped 0.2), slate band on top (crown 9.5)"""
        b = S.add("Base")
        T = POST_T
        A = ARCH
        o, px = A["opening"] / 2, A["post_x"]
        span = px + 1.0                                         # 6: outer faces of the gate posts

        def under(t):
            return (-o + 2 * o * t, A["springing"] + (A["crown_under"] - A["springing"]) * math.sin(math.pi * t))

        n = 9
        peak = math.sin(math.pi * (n // 2) / n)                 # the keystone's corners carry the crown (9.5)

        def ext(t, top=False):
            z = 8.65 + 0.55 * math.sin(math.pi * t) / peak + (0.3 if top else 0.0)
            return (-span + 2 * span * t, z)
        for s in (-1, 1):                                       # legs (+ spandrel triangle) over each gate post
            prof = [(-span, A["base"]), (-o, A["base"]), (-o, A["springing"]), (-span, ext(0)[1])]
            if s > 0:
                prof = [(-x, z) for x, z in reversed(prof)]
            b.prism_y(prof, 0.0, T, "wl_stone_b")
        prev = None
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            u0, u1, e0, e1 = under(t0), under(t1), ext(t0), ext(t1)
            if i == n // 2:
                col = "wl_coping"
                u0, u1 = (u0[0], u0[1] - 0.2), (u1[0], u1[1] - 0.2)
            else:
                col = pick(rng, prev)
                prev = col
            b.prism_y([u0, u1, e1, e0], 0.0, T, col)
            b.prism_y([e0, e1, ext(t1, True), ext(t0, True)], 0.25, T - 0.25, "wl_coping",   # inset: stone shows
                      edge_mats=["wl_coping", "wl_coping", "wl_coping_top", "wl_coping"])

    def b_lantern(S, rng):
        """wall plate + bracket arm + brace (iron); hanging lantern under the arm tip; glass = stage1_lights"""
        b, lit = S.add("Base"), S.add("stage1_lights")
        cy = LIGHT_BL[1]
        slab(b, -0.16, 0.16, 0.0, 0.08, -0.45, 0.2, "wl_iron")                     # wall plate
        slab(b, -0.06, 0.06, 0.08, cy + 0.06, -0.06, 0.06, "wl_iron")             # arm
        d = V((0, cy - 0.35, 0.3))                                                 # brace, plate -> arm
        b.box(V((0, 0.08, -0.38)) + d / 2, (0.08, d.length, 0.08), "wl_iron",
              d.normalized().to_track_quat("Y", "Z").to_matrix())
        b.cone((0, cy, -0.67), 0.58, 0.62, "wl_iron_dark", sides=4, rot=45)        # roof (apex meets the arm)
        slab(b, -0.4, 0.4, cy - 0.4, cy + 0.4, -0.75, -0.67, "wl_iron")            # roof plate
        slab(b, -0.4, 0.4, cy - 0.4, cy + 0.4, -1.53, -1.45, "wl_iron")            # base plate
        slab(lit, -0.32, 0.32, cy - 0.32, cy + 0.32, -1.45, -0.75, "lit_warm")     # glass

    BUILD_FN = {"wl_bay_low": b_bay_low, "wl_bay_high": b_bay_high, "wl_post_low": b_post_low,
                "wl_post_high": b_post_high, "wl_gate_post": b_gate_post, "wl_arch": b_arch, "wl_lantern": b_lantern}
    assert set(BUILD_FN) == set(PIECE)

    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_walls"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for bid, kind, nom, budget, shadow in PIECES:
            coll = bpy.data.collections.new(bid)
            sc.collection.children.link(coll)
            S = K.Parts(bid)
            BUILD_FN[bid](S, rng_for(bid))
            objs = []
            for bld, meta in S.parts:
                ob = bld.finish(coll, mats)
                ob["hac_role"] = meta["role"]
                ob["hac_group"] = meta["group"]
                ob["hac_rest_loc"] = list(ob.location)
                objs.append((ob, meta))
            info[bid] = objs
        return sc, info

    def stats(info):
        bpy.context.view_layer.update()
        out, ok, total = {}, True, 0
        for bid, kind, nom, budget, shadow in PIECES:
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            for ob, meta in info[bid]:
                t, lo, hi = K._ob_stats(ob)
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            size = [round(HI[0] - LO[0], 3), round(HI[2], 3), round(HI[1] - LO[1], 3)]   # Roblox X, Y(top), Z
            good = T <= budget and (LO[2] >= -1e-6 or not nom)      # the lantern hangs below its wall plate
            if nom:         # exact nominal box: x centred, inner face y 0, thickness outward only
                good = good and abs(LO[0] + nom[0] / 2) < 1e-4 and abs(HI[0] - nom[0] / 2) < 1e-4
                good = good and abs(HI[2] - nom[1]) < 1e-4 and abs(LO[1]) < 1e-4 and abs(HI[1] - nom[2]) < 1e-4
            ok = ok and good
            total += T
            out[bid] = {"tris": T, "budget": budget, "sizeXYZ": size, "bottom": round(LO[2], 3),
                        "innerY": round(LO[1], 4), "ok": good}
            print("[walls] %-13s tris %4d/%4d size X %6.3f  Ytop %6.3f  Z %6.3f  bottom %5.2f inner %6.3f %s" % (
                bid, T, budget, size[0], size[1], size[2], LO[2], LO[1], "OK" if good else "BAD"))
        print("[walls] set total tris %d / %d" % (total, SET_BUDGET))
        return out, ok and total <= SET_BUDGET, total

    def export(sc, info):
        objdir, fbxdir = os.path.join(EXPORT, "obj"), os.path.join(EXPORT, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build_info = {"format": "hac-walls-v1-build/1", "generator": GENERATOR, "kit": "art/blender/hac_suburban_kit.py",
                      "kitVersion": K.KIT_VERSION, "blender": bpy.app.version_string,
                      "palette": {"file": PALETTE_FILE, "size": [K.TEX, K.TEX], "columns": K.COLS,
                                  "column_px": K.COLW, "colours": K.palette_rows()},
                      "pieces": {}}
        for bid, kind, nom, budget, shadow in PIECES:
            objs = [ob for ob, meta in info[bid]]
            for ob in sc.objects:
                ob.select_set(False, view_layer=vl)
            for ob in objs:
                ob.select_set(True, view_layer=vl)
            vl.objects.active = objs[0]
            bpy.ops.wm.obj_export(filepath=os.path.join(objdir, bid + ".obj"), export_selected_objects=True,
                                  export_animation=False, apply_modifiers=True, export_uv=True, export_normals=True,
                                  export_colors=False, export_materials=True, export_triangulated_mesh=True,
                                  export_object_groups=False, export_material_groups=False, export_vertex_groups=False,
                                  export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0,
                                  path_mode="STRIP")
            bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, bid + ".fbx"), use_selection=True,
                                     object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                     apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                     mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP", add_leaf_bones=False)
            e = {"kind": kind, "tier": TIER, "budget": budget, "castShadow": shadow,
                 "obj": "obj/%s.obj" % bid, "fbx": "fbx/%s.fbx" % bid, "objects": {}}
            for ob, meta in info[bid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                if emissive:
                    assert len(cols) == 1, (ob.name, cols)
                e["objects"][ob.name] = {"role": meta["role"], "group": meta["group"], "emissive": emissive,
                                         "colours": cols}
            build_info["pieces"][bid] = e
            for ob in objs:
                ob.select_set(False, view_layer=vl)
        with open(os.path.join(EXPORT, BUILD_JSON), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(build_info, fh, indent=1)
            fh.write("\n")
        return build_info

    # ============================================================== renders
    def lin(hexcol):
        return tuple(K._srgb_to_lin(v) for v in K.hex_rgb(hexcol))

    def flat(name, hexcol, emit=False):
        return K.flat_material(name, lin(hexcol), emit)

    SNOW = ("E6ECF3", "D3E6D8", "C8DFCD")

    def scene_for(name, res, night=False, samples=32):
        sc = K.new_render_scene(name, res, night=night)
        floor = [o for o in sc.collection.objects if o.name.startswith(name + "_floor")][0]
        floor.data.materials[0] = flat("g_snow_out", SNOW[0])
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        return sc

    def plot_floor(sc, n=8, cell=8.0):
        me = bpy.data.meshes.new("plot")
        verts, faces, mi = [], [], []
        h = n * cell / 2
        for i in range(n):
            for j in range(n):
                x0, y0 = -h + i * cell, -h + j * cell
                k = len(verts)
                g = 0.12
                verts += [(x0 + g, y0 + g, 0.0), (x0 + cell - g, y0 + g, 0.0), (x0 + cell - g, y0 + cell - g, 0.0),
                          (x0 + g, y0 + cell - g, 0.0)]
                faces.append((k, k + 1, k + 2, k + 3))
                mi.append((i + j) % 2)
        k = len(verts)
        verts += [(-h, -h, -0.01), (h, -h, -0.01), (h, h, -0.01), (-h, h, -0.01)]
        faces.append((k, k + 1, k + 2, k + 3))
        mi.append(2)
        me.from_pydata(verts, [], faces)
        for m in (flat("g_snow_a", SNOW[1]), flat("g_snow_b", SNOW[2]), flat("g_snow_line", "AFC7B6")):
            me.materials.append(m)
        for p, m in zip(me.polygons, mi):
            p.material_index = m
        ob = bpy.data.objects.new("plot", me)
        sc.collection.objects.link(ob)
        return ob

    def quad(sc, name, x0, x1, y0, y1, z, hexcol):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        me.materials.append(flat("q_" + hexcol, hexcol))
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    def avatar(sc, x, y, z=0.0, rz=0.0, col="4F7FD8"):
        """a 5-stud blocky avatar stand-in, not exported"""
        emp = bpy.data.objects.new("avatar", None)
        emp.location = (x, y, z)
        emp.rotation_euler = (0, 0, RAD(rz))
        sc.collection.objects.link(emp)
        parts = [((-0.5, 0, 1.0), (0.9, 0.9, 2.0), "5A6578"), ((0.5, 0, 1.0), (0.9, 0.9, 2.0), "5A6578"),
                 ((0, 0, 3.0), (2.0, 1.0, 2.0), col), ((-1.5, 0, 3.0), (0.9, 0.9, 2.0), col),
                 ((1.5, 0, 3.0), (0.9, 0.9, 2.0), col), ((0, 0, 4.55), (1.1, 1.1, 1.1), "E9C29C")]
        for c, s, h in parts:
            me = bpy.data.meshes.new("av")
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(c, None, s))
            bm.to_mesh(me)
            bm.free()
            me.materials.append(flat("av_" + h, h))
            ob = bpy.data.objects.new("av", me)
            ob.parent = emp
            sc.collection.objects.link(ob)
        return emp

    def look_cam(sc, loc, target, vfov=None, lens=None, name="cam"):
        cam = bpy.data.cameras.new(name)
        if vfov is not None:
            cam.sensor_fit = "VERTICAL"
            cam.angle_y = RAD(vfov)
        if lens is not None:
            cam.lens = lens
        cam.clip_end = 2000
        co = bpy.data.objects.new(name, cam)
        co.location = V(loc)
        co.rotation_euler = (V(target) - V(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def import_cottage():
        """reference cottage (art/export/cozy_cottage.obj base object), fit-scaled as Grid.fitModel; never exported"""
        if "ref_cottage" in bpy.data.collections:
            return bpy.data.collections["ref_cottage"]
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=COTTAGE_OBJ, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new("ref_cottage")
        keep = [o for o in new if o.name == "cozy_cottage"]
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            if o not in keep:
                bpy.data.objects.remove(o, do_unlink=True)
        ob = keep[0]
        coll.objects.link(ob)
        ob.data.transform(ob.matrix_world)
        ob.matrix_world = Matrix.Identity(4)
        pts = [v.co for v in ob.data.vertices]
        reach = max(max(abs(p.x) for p in pts), max(abs(p.y) for p in pts))
        ob.data.transform(Matrix.Scale(min(3.85 / reach, 1.4), 4))
        ob["hac_group"] = "Base"
        ob["hac_rest_loc"] = [0.0, 0.0, 0.0]
        return coll

    def rot2(rz, x, y):
        a = RAD(rz)
        return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))

    def put(sc, bid, x, y, rz, sx=1.0, z=0.0, s=1.0):
        emp = K.place_copy(sc, bid, x, y, rz)
        emp.location.z = z
        emp.scale = (sx * s, s, s)
        return emp

    def put_post(sc, bid, x, y, rz, lights):
        put(sc, bid, x, y, rz)
        mx, my = rot2(rz, 0.0, POST_T)
        put(sc, "wl_lantern", x + mx, y + my, rz, z=MOUNT_Z[bid])
        lx, ly = rot2(rz, LIGHT_BL[0], POST_T + LIGHT_BL[1])
        lights.append((x + lx, y + ly, MOUNT_Z[bid] + LIGHT_BL[2]))

    def run_items(length, bay_kind, post_kind, n_bays, every):
        """bays (stretched to close the run) with a post after every `every` bays; returns [(bid, centre, sx)]"""
        n_posts = (n_bays - 1) // every
        bl = (length - n_posts * POST_T) / n_bays
        out, u = [], 0.0
        for i in range(n_bays):
            out.append((bay_kind, u + bl / 2, bl / 8.0))
            u += bl
            if (i + 1) % every == 0 and i + 1 < n_bays:
                out.append((post_kind, u + POST_T / 2, 1.0))
                u += POST_T
        assert abs(u - length) < 1e-6
        return out

    def perimeter(sc, half=32.0):
        """an ILLUSTRATIVE layout (B60's Walls.luau decides the real one) of the 8 x 8 plot: inner faces on the plot
        edge, front (+Y, street) low with a centred 8-stud gate, sides + back high, corner posts in the outer 2 x 2
        squares, a post every two bays on the sides / back (bays stretched to 7.25), arch on the gate posts"""
        lights, H = [], half
        # front, inner line y = +H, outward +Y (rz 0): gate posts 4..6, bay 6..14, post_low 14..16, bays 16..32
        for s in (-1, 1):
            put_post(sc, "wl_gate_post", s * 5.0, H, 0, lights)
            for c in (10.0, 20.0, 28.0):
                put(sc, "wl_bay_low", s * c, H, 0)
            put_post(sc, "wl_post_low", s * 15.0, H, 0, lights)
            put_post(sc, "wl_post_high", s * (H + 1), H, 0, lights)        # front corners (the low / high junction)
            put_post(sc, "wl_post_high", s * (H + 1), -H, 180, lights)     # back corners
        put(sc, "wl_arch", 0.0, H, 0)
        items = run_items(2 * H, "wl_bay_high", "wl_post_high", 8, 2)
        for bid, u, sx in items:
            for s in (-1, 1):                                              # sides: outward +-X
                rz = -90 if s > 0 else 90
                if bid in POSTS:
                    put_post(sc, bid, s * H, H - u, rz, lights)
                else:
                    put(sc, bid, s * H, H - u, rz, sx)
            if bid in POSTS:                                               # back: outward -Y
                put_post(sc, bid, -H + u, -H, 180, lights)
            else:
                put(sc, bid, -H + u, -H, 180, sx)
        return lights

    def add_lights(sc, pts, energy=60.0):
        for i, p in enumerate(pts):
            L = bpy.data.lights.new("lan%d" % i, "POINT")
            L.energy = energy
            L.color = (1.0, 0.72, 0.38)
            L.shadow_soft_size = 0.3
            L.use_shadow = False      # the light sits inside the closed glass box (Roblox: glass + frame CastShadow off)
            ob = bpy.data.objects.new("lan%d" % i, L)
            ob.location = p
            sc.collection.objects.link(ob)

    PITCH, VFOV, RES_BUILD = 51.95, 70.0, (1688, 780)

    def build_cam(half=34.0, top=9.5, fill=0.86):
        """the Build view (Config pitch 51.95, vertical FOV 70, no yaw): closest camera holding the plot + wall"""
        p = RAD(PITCH)
        f = V((0, -math.cos(p), -math.sin(p)))
        u = V((0, -math.sin(p), math.cos(p)))
        r = f.cross(u)
        ty = math.tan(RAD(VFOV) / 2)
        tx = ty * RES_BUILD[0] / RES_BUILD[1]
        pts = [V((sx * half, sy * half, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0.0, top)]

        def ndc(C):
            ys, xs = [], []
            for P in pts:
                v = P - C
                zc = v.dot(f)
                if zc <= 0:
                    return None
                ys.append(v.dot(u) / (zc * ty))
                xs.append(v.dot(r) / (zc * tx))
            return ys, xs
        d = 10.0
        while d < 400:
            lo, hi = -40.0, 40.0
            for _ in range(40):
                mid = (lo + hi) / 2
                res = ndc(V((0, mid, 0)) - f * d)
                if res is None:
                    break
                if (max(res[0]) + min(res[0])) / 2 > 0:
                    hi = mid
                else:
                    lo = mid
            res = ndc(V((0, (lo + hi) / 2, 0)) - f * d)
            if res and max(res[0]) - min(res[0]) <= 2 * fill and max(abs(x) for x in res[1]) <= fill:
                T = V((0, (lo + hi) / 2, 0))
                return T - f * d, T
            d += 0.25
        raise RuntimeError("no camera distance")

    def plot_scene(name, res, night=False):
        sc = scene_for(name, res, night=night)
        plot_floor(sc)
        quad(sc, "path", -3.0, 3.0, 34.0, 60.0, 0.004, "B9AE9C")          # front path from the gate to the street
        quad(sc, "walk", -60.0, 60.0, 44.0, 50.0, 0.003, "C3BCB2")         # sidewalk
        import_cottage()
        for x, y in ((-20.0, 4.0), (12.0, -12.0), (-4.0, -20.0), (20.0, 12.0)):
            K.place_copy(sc, "ref_cottage", x, y, 0)
        lights = perimeter(sc)
        return sc, lights

    def renders():
        os.makedirs(EVID, exist_ok=True)
        out = [kit_sheet(os.path.join(EVID, "B62_kit_sheet.png"))]
        C, T = build_cam()
        street = ((7.0, 60.0, 4.6), (0.0, 33.0, 4.4))
        for night in (False, True):
            tag = "night" if night else "day"
            sc, lights = plot_scene("r_plot_" + tag, RES_BUILD, night)
            if night:
                add_lights(sc, lights)
            avatar(sc, 0.0, 33.0, 0.0, 0)
            co = look_cam(sc, C, T, vfov=VFOV)
            p = os.path.join(EVID, "B62_perimeter_buildcam_%s.png" % tag)
            K.do_render(sc, p)
            out.append(p)
            if not night:
                co.data.angle_y = RAD(VFOV / 2.4)                          # same camera, 2.4x zoom on the gate side
                co.rotation_euler = (V((14.0, 26.0, 2.0)) - C).normalized().to_track_quat("-Z", "Y").to_euler()
                p = os.path.join(EVID, "B62_perimeter_buildcam_day_zoom.png")
                K.do_render(sc, p)
                out.append(p)
            sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
            look_cam(sc, street[0], street[1], lens=24, name="street")
            p = os.path.join(EVID, "B62_perimeter_street_%s.png" % tag)
            K.do_render(sc, p)
            out.append(p)
            if not night:
                sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
                look_cam(sc, (44.0, 46.0, 7.5), (32.0, 32.5, 2.6), lens=32, name="junc_out")
                p = os.path.join(EVID, "B62_junction_outside.png")
                K.do_render(sc, p)
                out.append(p)
                look_cam(sc, (19.0, 19.0, 6.5), (32.0, 32.0, 2.8), lens=30, name="junc_in")
                p = os.path.join(EVID, "B62_junction_inside.png")
                K.do_render(sc, p)
                out.append(p)
            bpy.data.scenes.remove(sc)
        return out

    def kit_sheet(path):
        sc = scene_for("r_kit", (2600, 1100))
        quad(sc, "kitfloor", -40, 40, -6, 18, 0.003, SNOW[1])
        entries = [("wl_bay_low", 8.0), ("wl_bay_high", 8.0), ("wl_post_low", 2.0), ("wl_post_high", 2.0),
                   ("wl_gate_post", 2.0), ("gate", 12.0), ("wl_lantern", 3.0)]
        gap = 3.6
        W = sum(w for _, w in entries) + gap * (len(entries) - 1)
        x = W / 2
        lights = []
        for bid, w in entries:
            cx = x - w / 2                                     # camera on +Y: image left = world +X
            if bid == "gate":
                put_post(sc, "wl_gate_post", cx - 5.0, 0.0, 0, lights)
                put_post(sc, "wl_gate_post", cx + 5.0, 0.0, 0, lights)
                put(sc, "wl_arch", cx, 0.0, 0)
                text = "arch on 2 gate_posts\nfootprint 12 x 2, top 9.5\nopening 8, clear >= 7.5\n%d tris" % (
                    LAST_STATS["wl_arch"]["tris"])
            elif bid == "wl_lantern":
                put(sc, bid, cx, -1.0, 0, z=5.6, s=3.0)
                text = "lantern (shown x3)\nglass = stage1_lights\n%d tris" % LAST_STATS[bid]["tris"]
            else:
                if bid in POSTS:
                    put_post(sc, bid, cx, 0.0, 0, lights)
                else:
                    put(sc, bid, cx, 0.0, 0)
                st = LAST_STATS[bid]
                nm = PIECE[bid][2]
                text = "%s\n%g x %g x %g\n%d tris" % (PIECE[bid][1], nm[0], nm[1], nm[2], st["tris"])
            K.label(sc, text, cx, 14.0, 20, 0.7, z=3.6)
            x -= w + gap
        K.ortho_camera(sc, 0.0, 2.0, 20, W + 6.0)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def save_blend():
        for sc in list(bpy.data.scenes):
            if sc.name.startswith("r_"):
                bpy.data.scenes.remove(sc)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    LAST_STATS = {}

    def main(mode):
        sc, info = build()
        st, ok, total = stats(info)
        LAST_STATS.update(st)
        result = {"ok": ok, "total": total, "stats": st}
        if mode == "stats":
            return result
        assert ok, "a piece is over budget / off its nominal box"
        if mode == "all":
            export(sc, info)
            convert()
        save_blend()
        result["renders"] = renders()
        save_blend()
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def convert():
    base = K._load_rbx_tool()
    build = json.load(open(os.path.join(EXPORT, BUILD_JSON), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    rbx = os.path.join(EXPORT, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh") and old.startswith("wl_"):
            os.remove(os.path.join(rbx, old))
    ex = extras()
    man = {"format": FORMAT, "theme": "walls", "tier": TIER, "tierName": "Cottage Stone",
           "generator": "%s + %s (read-only, re-pointed) (Blender %s)" % (build["generator"], build["kit"],
                                                                         build["blender"]),
           "axes": ("Roblox axes, studs: X along the run, +Y up; origin = bottom centre of the INNER face line "
                    "(ground, local Z 0); thickness on local -Z, so the piece's LookVector (-Z) points OUTWARD from the "
                    "plot; geometry is stored relative to the origin (1 x 1 x 1 holder parts at the origin). The arch's "
                    "origin is at ground under the middle of the opening; a lantern's origin is its wall plate."),
           "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
           "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                       for c in build["palette"]["colours"]],
           "order": [p[0] for p in PIECES], "pieces": {}}
    total = 0
    for bid, e in build["pieces"].items():
        objects, _, V_, T_, N_ = base.read_obj(os.path.join(EXPORT, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
        out = {"kind": e["kind"], "tier": e["tier"], "budget": e["budget"], "castShadow": e["castShadow"],
               "objects": {}}
        out.update(ex[bid])
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        for oname in sorted(by_name, key=lambda n: (K.GROUP_ORDER.index(e["objects"][n]["group"]), n)):
            faces = by_name[oname]
            meta = e["objects"][oname]
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None and int(T_[ti][0] * ncols) == pal[mat]["column"], (oname, mat)
            verts, tris = base.build_mesh(faces, {}, V_, T_, N_, color=False)
            path = os.path.join(rbx, oname + ".mesh")
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == len(tris), (oname, info)
            assert K.signed_volume(path) > 0, (oname, "inward winding / negative volume")
            uvs, rfaces = K.read_mesh_uvs(path)
            assert {int(uvs[i][0] * ncols) for f in rfaces for i in f} == {pal[m]["column"] for _, m in faces}, oname
            lo, hi = info["bbox_min"], info["bbox_max"]
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
            tot += info["faces"]
            hx = pal[meta["colours"][0]]["hex"].lstrip("#")
            out["objects"][oname] = {"mesh": oname + ".mesh", "group": meta["group"], "tris": info["faces"],
                                     "verts": info["verts"], "bbox": [lo, hi], "size": info["size"],
                                     "pivot": [0, 0, 0], "emissive": meta["emissive"], "colours": meta["colours"],
                                     "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
        assert tot <= e["budget"], (bid, tot)
        assert LO[1] >= -1e-3 or "nominal" not in out, (bid, "below ground")
        if "nominal" in out:     # Roblox: inner face at z 0, thickness on -z
            nom = out["nominal"]
            assert abs(HI[2]) < 2e-3 and abs(LO[2] + nom[2]) < 2e-3 and abs(HI[1] - nom[1]) < 2e-3, (bid, LO, HI)
            assert abs(HI[0] - nom[0] / 2) < 2e-3 and abs(LO[0] + nom[0] / 2) < 2e-3, (bid, LO, HI)
        out.update({"tris": tot, "parts": len(out["objects"]),
                    "bbox": [[round(v, 3) for v in LO], [round(v, 3) for v in HI]],
                    "size": [round(h - l, 3) for l, h in zip(LO, HI)]})
        man["pieces"][bid] = out
        total += tot
        print("  %-13s tris %4d/%4d size %s bbox %s" % (bid, tot, e["budget"], out["size"], out["bbox"]))
    assert total <= SET_BUDGET
    man["totalTris"] = total
    with open(os.path.join(EXPORT, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(SCRATCH, exist_ok=True)
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_walls_v1.py from art/export/walls_v1/manifest.json. Do not "
                 "hand-edit. DRAFT (M13P3 B62): move to studio/WallsManifest.luau when approved.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return man


def check():
    base = K._load_rbx_tool()
    man = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert man["format"] == FORMAT and list(man["pieces"]) == [p[0] for p in PIECES]
    n, total = 0, 0
    for bid, b in man["pieces"].items():
        tot = 0
        for oname, o in b["objects"].items():
            p = os.path.join(EXPORT, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (bid, oname)
            assert K.signed_volume(p) > 0, (bid, oname)
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
            tot += info["faces"]
            n += 1
        assert tot == b["tris"] <= b["budget"], (bid, tot)
        total += tot
    assert total == man["totalTris"] <= SET_BUDGET
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "WallsManifest.luau out of sync"
    print("[walls] check OK: %d meshes, %d tris, manifest + draft Luau in sync" % (n, total))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[walls] RESULT", json.dumps({k: v for k, v in RESULT.items() if k != "stats"}, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
