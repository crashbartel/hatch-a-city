"""Hatch a City - Santa's corner v1 (worker B16, M11): the little winter scene around the Santa vendor.
Contract: docs/M11_CONTRACT.md (+ docs/M10_CONTRACT.md sections 1-2). Report: docs/m11/B16_santa_corner.md.
Layout for the code worker: docs/m11/drafts/B16_corner_layout.md. NOT wired into the game (drafts only).

  sc_reindeer_a     reindeer, head up; pieces Body, Head (antlers + neck + ruff), EarL, EarR (children of Head), Tail
  sc_reindeer_b     reindeer, head lowered to the hay (same build, head rest pose pitched down)
  sc_hay_pile       the hay under reindeer B's muzzle
  sc_sleigh         curved runners, carved side panels, bench, open sack of gifts with two Christmas eggs
  sc_tree           layered snowy pine; bulbs = stage1_lights (lit_warm); Star = anim piece (emissive `lit`)
  sc_gifts_a/b/c    gift piles (4 / 3 / 2 parcels)
  sc_lamp           candy-cane lamp post; lantern glass = stage1_lights (lit_warm); used twice
  sc_barrier        3-stud rope-and-post barrier
  sc_arch           wooden arch over the standing space; Board = blank sign board (anim piece, never animated)
  sc_brazier        fire bowl; Flame = anim piece (emissive lit_warm)
  sc_mound_long/med/small   snow mounds that bed the set into the ground

Same pipeline as the Christmas set (art/blender/hac_christmas_v1.py): the SHARED kit art/blender/hac_suburban_kit.py is
imported READ-ONLY and re-pointed at runtime (never edited). This set has its OWN palette file (kit columns 0..38 kept,
then a subset of the xm_* colours, then corner colours); mesh prefix rbxasset://HAC/santa_corner_v1/. Front = Blender +Y
(Roblox -Z), origin = base centre of each object, 1 unit = 1 stud. Objects are the kit's "buildings" (one collection
each); groups Base / stage1_lights / Anim (pivot at the joint).

Authored idles (keys in Blender actions, read back from the fcurves like art/blender/hac_hatch_motion_v2.py):
  sc_reindeer_a.idle 6 s, sc_reindeer_b.idle 8 s, sc_tree.idle 4 s (Star), sc_brazier.idle 1.5 s (Flame).
  -> art/export/santa_corner_v1/corner_motion.json + docs/m11/drafts/SantaCornerMotionData.luau

Run HEADLESS only (one job at a time; the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_santa_corner_v1.py -- <mode>
Modes: stats   build + stats only
       lineup  build + lineup + composed-corner renders (evidence/2026-11-16/m11/B16_*.png), .blend; no export
       all     build, export OBJ/FBX, .mesh v2.00 + manifest + draft Luau, motion json + Luau, .blend, every render
Plain Python 3:
  python art/blender/hac_santa_corner_v1.py --check    re-read every .mesh, the manifest, the motion json and Luau
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

SET = "santa_corner_v1"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-16", "m11")
BLEND = os.path.join(HERE, "hac_santa_corner_v1.blend")
DRAFTS = os.path.join(PROJ, "docs", "m11", "drafts")
LUAU_MANIFEST = os.path.join(DRAFTS, "SantaCornerManifest.luau")
LUAU_MOTION = os.path.join(DRAFTS, "SantaCornerMotionData.luau")
MOTION_JSON = os.path.join(EXPORT, "corner_motion.json")
BUILD_JSON = "corner_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_santa_corner_palette.png"
MESH_PREFIX = "rbxasset://HAC/%s/" % SET
FORMAT = "hac-santa-corner-v1/1"
SET_BUDGET = 6000

# ------------------------------------------------------------------ palette: kit 0..38 + xm_* subset + corner colours
XM_KEEP = [   # same names and hexes as hac_christmas_v1.CHRISTMAS_COLOURS (so the corner matches the xm_* buildings)
    ("xm_red", "C8433F"), ("xm_red_dark", "962F2E"), ("xm_green", "2F7D4E"), ("xm_log", "9A6B45"),
    ("xm_log_dark", "6E4A30"), ("xm_stone", "A8A196"), ("xm_snow", "F5F8FF"), ("xm_snow_ground", "E3ECF6"),
    ("xm_gold", "EDBB3F"), ("xm_string", "26352B"), ("xm_kraft", "D2A064"), ("xm_pine", "3B8A55"), ("xm_blue", "5D86C2"),
]
CORNER_COLOURS = [
    ("rd_fur",      "8B5E3C"),   # reindeer A coat
    ("rd_fur_b",    "A0724E"),   # reindeer B coat (a shade lighter, so the pair reads as two animals)
    ("rd_fur_dark", "5C3A26"),   # lower legs, muzzle
    ("rd_cream",    "EFE0C4"),   # neck ruff, belly, socks, rump, tail: the reindeer read
    ("rd_antler",   "D9BE8C"),   # antlers
    ("rd_hoof",     "3A2B24"),
    ("rd_nose",     "2E2226"),
    ("egg_red",     "C8283A"),   # = hac_egg_christmas_v1 xm_red (the Christmas egg shell)
    ("egg_green",   "2E9A52"),   # = hac_egg_christmas_v1 xm_green (its ribbon)
    ("hay",         "E2BE5C"),
    ("hay_dark",    "B98F3A"),
]
BASE_COLS = 39
assert K.PALETTE[38][0] == "lit_warm" and K.PALETTE[37][0] == "lit"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + [(n, h, False) for n, h in XM_KEEP + CORNER_COLOURS]
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE) and K.EMISSIVE == {"lit", "lit_warm"}
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.FOOT_REF = K.FOOT = 9.0      # footprint check only (scale() stays 1): the widest piece (arch) is 8.3
K.BUDGET = dict(K.BUDGET, Corner=1500)
K.HEIGHT_LIMIT = dict(K.HEIGHT_LIMIT, Corner=9.0)
K.MAX_PARTS = 10

# id, name, family, "rarity" (kit budget key), signature, max height, own tri budget
OBJECTS = [
    ("sc_reindeer_a", "Reindeer A (head up)", "Corner", "Corner", None, 6.0, 880),
    ("sc_reindeer_b", "Reindeer B (grazing)", "Corner", "Corner", None, 6.0, 880),
    ("sc_hay_pile", "Hay pile", "Corner", "Corner", None, 1.2, 120),
    ("sc_sleigh", "Sleigh", "Corner", "Corner", None, 3.9, 1400),
    ("sc_tree", "Decorated tree", "Corner", "Corner", None, 8.6, 900),
    ("sc_gifts_a", "Gift pile A", "Corner", "Corner", None, 2.0, 300),
    ("sc_gifts_b", "Gift pile B", "Corner", "Corner", None, 2.0, 240),
    ("sc_gifts_c", "Gift pile C", "Corner", "Corner", None, 2.0, 180),
    ("sc_lamp", "Candy-cane lamp", "Corner", "Corner", None, 4.8, 340),
    ("sc_barrier", "Rope barrier 3", "Corner", "Corner", None, 1.6, 240),
    ("sc_arch", "Arch sign frame", "Corner", "Corner", None, 8.8, 660),
    ("sc_brazier", "Fire bowl", "Corner", "Corner", None, 2.2, 260),
    ("sc_mound_long", "Snow drift", "Corner", "Corner", None, 0.6, 80),
    ("sc_mound_med", "Snow mound", "Corner", "Corner", None, 0.6, 80),
    ("sc_mound_small", "Snow mound small", "Corner", "Corner", None, 0.6, 80),
]
SPECS = [o[:6] for o in OBJECTS]
OWN_BUDGET = {o[0]: o[6] for o in OBJECTS}

# ------------------------------------------------------------------ the corner layout (Blender axes, studs)
# Santa's standing point = (0, 0, 0), Santa faces Blender +Y (= Roblox -Z of the corner frame, toward the street).
# (object id, instance name, x, y, rz degrees about +Z). Roblox: CFrame.new(x, 0, -y) * CFrame.Angles(0, rad(rz), 0)
# B01's Santa model (art/export/santa_v1, 8 x 6 footprint): Santa stands at its (2.45, -0.55) Roblox, so its model
# origin goes to Blender (-2.45, -0.55) and its footprint (Santa, sack, small sleigh stall, lantern post) covers:
SANTA_ZONE = (-6.42, 1.53, -2.72, 1.79)    # x0, x1, y0, y1: kept free for B01's Santa model
B01_ORIGIN = (-2.45, -0.55)                # where B01's model origin sits in the corner frame (Blender)
STAND_ZONE = (-3.0, 3.0, 1.9, 7.9)         # the clear 6 x 6 standing space in front of Santa
LAYOUT = [
    ("sc_sleigh", "Sleigh", 0.45, -4.4, -90.0),
    ("sc_reindeer_a", "ReindeerA", 5.6, -4.75, -90.0),
    ("sc_reindeer_b", "ReindeerB", 5.2, -2.3, -90.0),
    ("sc_hay_pile", "Hay", None, None, 0.0),             # filled in from reindeer B's muzzle (see place_hay)
    ("sc_tree", "Tree", -5.6, -5.0, 15.0),
    ("sc_gifts_a", "GiftsA", -7.35, -2.55, 70.0),
    ("sc_gifts_b", "GiftsB", 2.45, -2.0, -15.0),
    ("sc_gifts_c", "GiftsC", 3.3, 0.35, 30.0),
    ("sc_brazier", "Brazier", -5.0, 3.35, 0.0),
    ("sc_lamp", "LampEast", 4.65, 3.75, 0.0),
    ("sc_barrier", "Barrier", 6.0, 0.95, 0.0),
    ("sc_arch", "Arch", 0.0, 3.35, 0.0),
    ("sc_mound_long", "DriftBack", -1.4, -5.8, 6.0),
    ("sc_mound_long", "DriftBackEast", 3.3, -5.75, -8.0),
    ("sc_mound_med", "MoundTree", -7.55, -0.7, 0.0),
    ("sc_mound_med", "MoundEast", 7.5, -3.3, 40.0),
    ("sc_mound_small", "MoundWest", -7.4, 1.6, 30.0),
    ("sc_mound_small", "MoundArch", 3.9, 2.3, 0.0),
]
ANIMATED = {"sc_reindeer_a": ["Body", "Head", "EarL", "EarR", "Tail"], "sc_reindeer_b": ["Body", "Head", "EarL", "EarR", "Tail"],
            "sc_tree": ["Star"], "sc_brazier": ["Flame"]}
BOARD = {"size": (4.6, 1.1), "centre": (0.0, 0.085, 7.6)}   # arch board front face (Blender, arch object space)
GRAZE_DEG = 80.0                                              # reindeer B rest pose: head pitched down
FPS = 60

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz = K.rot_xyz
    RAD = math.radians
    CAPS = ("xm_red", "xm_green", "xm_gold", "xm_blue")

    # -------------------------------------------------------------- generic shape helpers (new in this set)
    def loft(b, pts, rads, mat, sides=6, mats=None, up=None, rot=0.0, cap_mats=(None, None)):
        """closed tube through `pts` (world Vectors); rads[i] = r or (rx, ry) (0 at an end = apex point);
        mats[i] colours the segment between station i and i+1; `up` fixes the ring frame (paths in one plane)"""
        bm = b.bm
        P = [Vector(p) for p in pts]
        n = len(P)
        rings = []
        for i in range(n):
            if i == 0:
                t = P[1] - P[0]
            elif i == n - 1:
                t = P[-1] - P[-2]
            else:
                t = (P[i + 1] - P[i]).normalized() + (P[i] - P[i - 1]).normalized()
            t.normalize()
            u0 = Vector(up) if up is not None else (Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0)))
            u = u0.cross(t)
            if u.length < 1e-6:
                u = Vector((0, 1, 0)).cross(t)
            u.normalize()
            v = t.cross(u)
            r = rads[i]
            rx, ry = (r, r) if isinstance(r, (int, float)) else r
            if rx <= 0 and ry <= 0:
                rings.append([bm.verts.new(P[i])])
                continue
            rings.append([bm.verts.new(P[i] + u * (rx * math.cos(RAD(rot) + 2 * math.pi * k / sides))
                                       + v * (ry * math.sin(RAD(rot) + 2 * math.pi * k / sides))) for k in range(sides)])
        for i in range(n - 1):
            A, B = rings[i], rings[i + 1]
            m = mats[i] if mats else mat
            if len(A) == 1:
                for k in range(sides):
                    b._face((A[0], B[(k + 1) % sides], B[k]), m)
            elif len(B) == 1:
                for k in range(sides):
                    b._face((A[k], A[(k + 1) % sides], B[0]), m)
            else:
                for k in range(sides):
                    j = (k + 1) % sides
                    b._face((A[k], A[j], B[j], B[k]), m)
        if len(rings[0]) > 1:
            b._face(list(reversed(rings[0])), cap_mats[0] or (mats[0] if mats else mat))
        if len(rings[-1]) > 1:
            b._face(rings[-1], cap_mats[1] or (mats[-1] if mats else mat))
        return [v for r in rings for v in r]

    def lathe(b, base, prof, mat, sides=8, mats=None, R=None, rot=0.0, cap_mats=(None, None)):
        """solid of revolution: prof = [(z, r or (rx, ry))] bottom to top, then rotated by R about `base`"""
        vs = loft(b, [(0, 0, z) for z, _ in prof], [r for _, r in prof], mat, sides=sides, mats=mats,
                  up=(1, 0, 0), rot=rot, cap_mats=cap_mats)
        M = Matrix.Translation(Vector(base)) @ (R if R is not None else Matrix.Identity(3)).to_4x4()
        bmesh.ops.transform(b.bm, matrix=M, verts=vs)
        return vs

    def dome(b, c, rx, ry, h, mat, sides=8, rot=0.0, under=None):
        """snow mound / hay pile: flat bottom at c.z, faceted dome"""
        prof = [(0.0, (rx, ry)), (0.42 * h, (0.86 * rx, 0.86 * ry)), (0.78 * h, (0.52 * rx, 0.52 * ry)), (h, 0.0)]
        return lathe(b, c, prof, mat, sides=sides, rot=rot, cap_mats=(under, None))

    def torus(b, c, axis, R, r, mat, n=10, m=4, rot=0.0):
        """ring of tube radius r around `axis` through c; R = major radius or (Ru, Rv)"""
        bm = b.bm
        a = Vector(axis).normalized()
        u = (Vector((0, 0, 1)) if abs(a.z) < 0.9 else Vector((1, 0, 0))).cross(a).normalized()
        v = a.cross(u)
        Ru, Rv = (R, R) if isinstance(R, (int, float)) else R
        C = Vector(c)
        rings = []
        for i in range(n):
            th = RAD(rot) + 2 * math.pi * i / n
            p = C + u * (Ru * math.cos(th)) + v * (Rv * math.sin(th))
            radial = (p - C).normalized()
            rings.append([bm.verts.new(p + radial * (r * math.cos(2 * math.pi * j / m + math.pi / 4))
                                       + a * (r * math.sin(2 * math.pi * j / m + math.pi / 4))) for j in range(m)])
        for i in range(n):
            A, B = rings[i], rings[(i + 1) % n]
            for j in range(m):
                k = (j + 1) % m
                b._face((A[j], A[k], B[k], B[j]), mat)

    def recolor(b, verts, mat, test):
        """faces touching `verts` whose outward direction d (from the shell centroid) passes test(d) -> mat"""
        vs = [v for v in verts if v.is_valid]
        cen = sum((v.co for v in vs), Vector()) / len(vs)
        idx = K.PIDX[mat]
        for f in {f for v in vs for f in v.link_faces}:
            d = (f.calc_center_median() - cen)
            if d.length > 1e-9 and test(d.normalized()):
                f.material_index = idx

    def seg(b, p0, p1, r, mat, sides=4):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        b.cyl(p0, r, d.length, mat, sides=sides, R=Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix())

    def octa(b, c, rx, rz, mat):
        bm = b.bm
        C = Vector(c)
        ring = [bm.verts.new(C + Vector(d)) for d in ((rx, 0, 0), (0, rx, 0), (-rx, 0, 0), (0, -rx, 0))]
        top, bot = bm.verts.new(C + Vector((0, 0, rz))), bm.verts.new(C + Vector((0, 0, -rz)))
        for i in range(4):
            j = (i + 1) % 4
            b._face((ring[i], ring[j], top), mat)
            b._face((ring[j], ring[i], bot), mat)

    def star3d(b, c, r, t, mat, inner=0.45, both=True):
        """two crossed 5-point slabs (reads from every side); as hac_christmas_v1.star, plus the side-facing copy"""
        poly = [((r if i % 2 == 0 else r * inner) * math.cos(RAD(90 + 36 * i)),
                 (r if i % 2 == 0 else r * inner) * math.sin(RAD(90 + 36 * i))) for i in range(10)]
        for R in ((rot_xyz(x=90), rot_xyz(x=90, z=90)) if both else (rot_xyz(x=90),)):
            M = Matrix.Translation(Vector(c)) @ R.to_4x4()
            vs = b.prism(poly, -t / 2, t / 2, mat, M)
            caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
            bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def flat_ngons(b, vs):
        caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
        bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def bell(b, c, s=1.0):
        """small gold bell hanging with its mouth at c (6-sided cup + knob)"""
        b.cyl(c, 0.13 * s, 0.17 * s, "xm_gold", sides=5, r2=0.06 * s)

    def parcel(b, x, y, z, w, d, h, mat, ribbon, rz=0.0, bow=True):
        R = rot_xyz(z=rz)
        b.box((x, y, z + h / 2), (w, d, h), mat, R)
        b.box((x, y, z + (h + 0.015) / 2), (w + 0.03, 0.12, h + 0.015), ribbon, R)
        b.box((x, y, z + (h + 0.015) / 2), (0.12, d + 0.03, h + 0.015), ribbon, R)
        if bow:
            for s in (-1, 1):
                b.box(Vector((x, y, z + h + 0.08)) + R @ Vector((s * 0.12, 0, 0)), (0.22, 0.08, 0.14), ribbon,
                      R @ rot_xyz(y=s * 35))

    def string_lights(b, lit, pts, per=3, sag=0.2, wire=0.035, bulb=0.085):
        """as hac_christmas_v1.string_lights: wire (xm_string, Base), coloured sockets (Base), diamond bulbs (lit)"""
        chain = []
        for a, c in zip(pts, pts[1:]):
            a, c = Vector(a), Vector(c)
            for k in range(per + 1):
                t = k / (per + 1)
                chain.append((a.lerp(c, t) - Vector((0, 0, sag * 4 * t * (1 - t))), k > 0))
        chain.append((Vector(pts[-1]), False))
        for (p, _), (q, _) in zip(chain, chain[1:]):
            seg(b, p, q, wire, "xm_string", sides=3)
        n = 0
        for p, is_bulb in chain:
            if not is_bulb:
                continue
            b.cone(p + Vector((0, 0, 0.02)), 0.06, 0.12, CAPS[n % len(CAPS)], sides=3, R=rot_xyz(x=180))
            octa(lit, p - Vector((0, 0, 0.1 + bulb * 1.2)), bulb, bulb * 1.4, "lit_warm")
            n += 1

    def xmas_egg(b, base, tilt_x=0.0, tilt_y=0.0, s=1.0):
        """the Christmas egg in miniature: deep red shell, green ribbon band, white snow cap, gold star"""
        R = rot_xyz(x=tilt_x, y=tilt_y)
        prof = [(0.0, 0.16), (0.2, 0.35), (0.44, 0.375), (0.445, 0.41), (0.555, 0.405), (0.56, 0.355), (0.68, 0.31),
                (0.69, 0.345), (0.84, 0.23), (0.95, 0.0)]
        prof = [(z * s, r * s) for z, r in prof]
        mats = ["egg_red"] * 2 + ["egg_green"] * 3 + ["egg_red", "xm_snow", "xm_snow", "xm_snow"]
        lathe(b, base, prof, "egg_red", sides=6, mats=mats, R=R)
        top = Vector(base) + R @ Vector((0, 0, 0.95 * s + 0.12 * s))
        star3d(b, top, 0.17 * s, 0.07 * s, "xm_gold", both=False)

    # -------------------------------------------------------------- reindeer
    NECK = Vector((0, 0.95, 2.1))          # Head pivot (neck base)
    TAILP = Vector((0, -1.25, 2.05))

    def head_geometry(h, eL, eR):
        """neck + head + ruff + antlers into builder h, ears into eL / eR; returns the ear pivots"""
        loft(h, [NECK, (0, 1.22, 2.55), (0, 1.48, 2.98)], [0.36, 0.31, 0.27], "rd_fur", sides=7)
        hv = loft(h, [(0, 1.32, 3.06), (0, 1.66, 3.14), (0, 2.02, 3.02), (0, 2.32, 2.88)],
                  [(0.31, 0.31), (0.30, 0.31), (0.235, 0.245), (0.17, 0.18)], "rd_fur", sides=7,
                  mats=["rd_fur", "rd_fur", "rd_fur_dark"])
        recolor(h, hv, "rd_cream", lambda d: d.z < -0.62)
        octa(h, (0, 2.38, 2.9), 0.15, 0.13, "rd_nose")
        for s in (-1, 1):
            h.box((s * 0.27, 1.86, 3.2), (0.07, 0.15, 0.17), "eye")
        h.ico((0, 1.3, 2.38), 1.0, "rd_cream", sub=1, scale_=(0.38, 0.42, 0.52))      # neck ruff (the reindeer read)
        h.ico((0, 1.15, 2.08), 1.0, "rd_cream", sub=1, scale_=(0.4, 0.36, 0.42))
        pivots = {}
        for s, eb in ((-1, eL), (1, eR)):
            main = [(s * 0.15, 1.42, 3.3), (s * 0.42, 1.27, 3.76), (s * 0.66, 1.08, 4.26), (s * 0.73, 1.18, 4.76),
                    (s * 0.6, 1.42, 5.06)]
            loft(h, main, [0.11, 0.1, 0.09, 0.075, 0.05], "rd_antler", sides=4)
            for p0, p1 in (((s * 0.3, 1.36, 3.58), (s * 0.33, 1.78, 3.84)),
                           ((s * 0.56, 1.17, 4.02), (s * 0.82, 1.56, 4.36)),
                           ((s * 0.7, 1.12, 4.52), (s * 1.0, 1.42, 4.86))):
                loft(h, [p0, p1], [0.075, 0.045], "rd_antler", sides=4)
            ep = Vector((s * 0.29, 1.5, 3.24))
            d = Vector((s * 0.9, -0.15, 0.32)).normalized()
            eb.cone(ep - d * 0.05, 0.12, 0.48, "rd_fur", sides=4, R=Vector((0, 0, 1)).rotation_difference(d).to_matrix(),
                    rot=45)
            pivots["EarL" if s < 0 else "EarR"] = ep
        return pivots

    def b_reindeer(S, coat, graze=0.0):
        base = S.add("Base")
        dome(base, (0, 0.05, 0), 0.95, 1.45, 0.13, "xm_snow", sides=9)              # snow pad the hooves stand in
        body = S.add("Body", pivot=(0, 0, 1.85), anim="Body")
        tv = loft(body, [(0, -1.32, 1.86), (0, -1.1, 1.86), (0, -0.4, 1.88), (0, 0.4, 1.9), (0, 0.98, 1.95),
                         (0, 1.28, 2.0)],
                  [(0.3, 0.33), (0.5, 0.52), (0.56, 0.58), (0.56, 0.6), (0.5, 0.56), (0.33, 0.4)], coat, sides=8)
        recolor(body, tv, "rd_cream", lambda d: d.z < -0.55 or d.y < -0.8)
        body.ico(NECK, 0.4, coat, sub=1)                                             # shoulder ball under the neck seam
        for sx in (-1, 1):
            for ly, top_r in ((0.78, 0.22), (-0.78, 0.27)):
                x = sx * 0.34
                loft(body, [(x, ly, 0.0), (x, ly, 0.2), (x, ly, 0.46), (x, ly + 0.03, 0.95), (x, ly, 1.62)],
                     [0.19, 0.17, 0.14, 0.15, top_r], coat, sides=5, mats=["rd_hoof", "rd_cream", "rd_fur_dark", coat])
        # harness: red collar with three bells, belly strap with a saddle pad, bells on the flanks
        torus(body, (0, 1.02, 2.2), (0, 0.55, 0.84), (0.44, 0.44), 0.09, "xm_red", n=9, m=3)
        for k, dx in enumerate((-0.24, 0.0, 0.24)):
            bell(body, (dx, 1.3 - abs(dx) * 0.3, 1.72 + abs(dx) * 0.25), s=1.0 if k == 1 else 0.85)
        torus(body, (0, 0.5, 1.9), (0, 1, 0), (0.6, 0.64), 0.075, "xm_red", n=8, m=3)
        body.box((0, 0.5, 2.5), (0.82, 0.62, 0.09), "xm_red", rot_xyz(x=0))
        tail = S.add("Tail", pivot=tuple(TAILP), anim="Tail")
        d = Vector((0, -0.55, 0.83)).normalized()
        tail.cone(TAILP - d * 0.05, 0.17, 0.45, "rd_cream", sides=5, R=Vector((0, 0, 1)).rotation_difference(d).to_matrix())
        head = S.add("Head", pivot=tuple(NECK), anim="Head")
        eL = S.add("EarL", pivot=(0, 0, 0), anim="EarL")
        eR = S.add("EarR", pivot=(0, 0, 0), anim="EarR")
        piv = head_geometry(head, eL, eR)
        Rg = Matrix.Rotation(RAD(-graze), 3, "X")
        if graze:
            for bb in (head, eL, eR):
                bmesh.ops.rotate(bb.bm, cent=NECK, matrix=Rg, verts=bb.bm.verts)
        for name, bb in (("EarL", eL), ("EarR", eR)):
            p = NECK + Rg @ (piv[name] - NECK)
            bb.pivot = Vector(p)
            S.parts[[x[0] for x in S.parts].index(bb)][1]["pivot_bl"] = list(p)

    def muzzle_tip(graze):
        return NECK + Matrix.Rotation(RAD(-graze), 3, "X") @ (Vector((0, 2.45, 2.88)) - NECK)

    def b_reindeer_a(S):
        b_reindeer(S, "rd_fur", 0.0)

    def b_reindeer_b(S):
        b_reindeer(S, "rd_fur_b", GRAZE_DEG)

    def b_hay_pile(S):
        base = S.add("Base")
        hv = dome(base, (0, 0, 0), 0.8, 0.68, 0.68, "hay", sides=8, rot=10)
        recolor(base, hv, "hay_dark", lambda d: d.z < 0.05)
        for k in range(6):
            a = RAD(25 + 60 * k)
            p = Vector((0.5 * math.cos(a), 0.42 * math.sin(a), 0.28))
            q = p + Vector((math.cos(a) * 0.35, math.sin(a) * 0.3, 0.22 if k % 2 else -0.05))
            seg(base, p, q, 0.035, "hay_dark" if k % 2 else "hay", sides=3)

    # -------------------------------------------------------------- sleigh (front +Y, long axis Y)
    def b_sleigh(S):
        b = S.add("Base")
        W, RX = 1.36, 1.24
        for sx in (-1, 1):
            path = [(-3.2, 0.62), (-3.38, 0.4), (-3.22, 0.17), (-2.8, 0.1), (2.2, 0.1), (2.8, 0.2), (3.25, 0.56),
                    (3.45, 1.1), (3.4, 1.62), (3.15, 1.92), (2.86, 1.86), (2.82, 1.62)]
            loft(b, [(sx * RX, y, z) for y, z in path], [0.1] * len(path), "xm_gold", sides=4, up=(1, 0, 0), rot=45)
            for y in (-2.25, 1.75):
                b.box((sx * RX, y, 0.43), (0.11, 0.16, 0.66), "xm_log_dark")
        b.bounds(-W + 0.08, W - 0.08, -2.72, 2.3, 0.7, 0.88, "xm_red_dark")                    # floor
        prof = [(-2.75, 0.7), (2.25, 0.7), (2.6, 1.0), (2.78, 1.55), (2.7, 2.05), (2.45, 2.3), (2.15, 2.25),
                (1.95, 2.0), (1.5, 1.65), (0.8, 1.45), (0.0, 1.5), (-0.9, 1.7), (-1.7, 2.2), (-2.3, 2.75),
                (-2.6, 2.95), (-2.85, 2.85), (-2.95, 2.4)]
        top = prof[3:]
        for sx in (-1, 1):
            x0, x1 = sorted((sx * (W - 0.15), sx * W))
            vs = b.prism_x(prof, x0, x1, "xm_red")
            flat_ngons(b, vs)
            loft(b, [(sx * (W - 0.07), y, z + 0.02) for y, z in top], [0.1] * len(top), "xm_gold", sides=3,
                 up=(1, 0, 0), rot=90)
            b.box((sx * (W - 0.07), -0.25, 0.8), (0.2, 4.95, 0.12), "xm_gold")
            # carved scroll on the side: gold ring + red boss + green holly
            b.cyl((sx * (W - 0.04), -1.85, 2.02), 0.32, 0.1, "xm_gold", sides=8, R=rot_xyz(y=sx * 90))
            for k, a in enumerate((20, 160)):
                b.box((sx * (W + 0.02), 1.25 + 0.2 * math.cos(RAD(a)), 1.62 + 0.12 * math.sin(RAD(a))),
                      (0.05, 0.36, 0.16), "xm_green", rot_xyz(x=a - 90 if k else a))
            octa(b, (sx * (W + 0.04), 1.25, 1.7), 0.1, 0.1, "xm_red")
        b.bounds(-W + 0.1, W - 0.1, -2.92, -2.72, 0.7, 2.55, "xm_red")                          # back panel
        b.bounds(-W + 0.1, W - 0.1, 2.25, 2.42, 0.7, 1.75, "xm_red")                            # front dash
        # bench
        b.bounds(-W + 0.12, W - 0.12, 0.25, 1.25, 0.88, 1.2, "xm_red_dark")
        b.bounds(-W + 0.12, W - 0.12, 0.22, 1.28, 1.2, 1.42, "xm_green")
        b.bounds(-W + 0.12, W - 0.12, 0.02, 0.24, 1.2, 2.18, "xm_green")
        parcel(b, 0.45, 0.8, 1.42, 0.55, 0.5, 0.42, "xm_blue", "trim_white", rz=18, bow=False)
        # the open sack (burlap kraft) with gifts and two Christmas eggs peeking out of its mouth
        sack = [(0.86, (0.78, 0.86)), (1.12, (1.0, 1.04)), (1.72, (1.1, 1.1)), (2.3, (0.98, 1.0)), (2.6, (0.84, 0.86))]
        lathe(b, (0, -1.38, 0), sack, "xm_kraft", sides=8, cap_mats=(None, "xm_log_dark"))
        torus(b, (0, -1.38, 2.62), (0, 0, 1), (0.86, 0.88), 0.1, "xm_log", n=9, m=3)
        parcel(b, 0.38, -1.95, 2.25, 0.62, 0.55, 0.6, "xm_red", "xm_gold", rz=24)
        parcel(b, -0.5, -1.82, 2.3, 0.5, 0.5, 0.5, "xm_green", "xm_red", rz=-30, bow=False)
        parcel(b, 0.42, -0.85, 2.35, 0.45, 0.42, 0.4, "flower_lilac", "xm_gold", rz=-12, bow=False)
        xmas_egg(b, (-0.3, -0.92, 2.3), tilt_x=10, tilt_y=-14, s=1.12)
        xmas_egg(b, (0.18, -1.6, 2.42), tilt_x=-12, tilt_y=12, s=1.02)

    # -------------------------------------------------------------- decorated tree
    TREE_TIERS = 5

    def tree_tier(k):
        rk = 2.05 * (1 - 0.17 * k)
        zk = 0.75 + k * 1.12
        Hk = 2.3 - 0.12 * k
        return rk, zk, Hk

    def b_tree(S):
        base, lit = S.add("Base"), S.add("stage1_lights")
        dome(base, (0, 0, 0), 1.25, 1.2, 0.32, "xm_snow", sides=9)
        base.cyl((0, 0, 0.1), 0.28, 0.9, "xm_log_dark", sides=6)
        for k in range(TREE_TIERS):
            rk, zk, Hk = tree_tier(k)
            rr = 11.25 * k
            base.cone((0, 0, zk), rk, Hk, "xm_pine", sides=8, under="leaf_dark", rot=rr)
            if k < TREE_TIERS - 1:                                     # snow band on the visible upper skirt
                za, zb = zk + 0.3 * Hk, tree_tier(k + 1)[1] + 0.02
                ra, rb = rk * (1 - 0.3) + 0.07, rk * (1 - (zb - zk) / Hk) + 0.07
                base.cyl((0, 0, za), ra, zb - za, "xm_snow", sides=8, r2=rb, rot=rr)
            else:
                rs = rk * 0.45 + 0.06
                zs = zk + Hk * (1 - rs / rk) - 0.03
                base.cone((0, 0, zs), rs, zk + Hk + 0.08 - zs, "xm_snow", sides=8, rot=rr)
        top = tree_tier(TREE_TIERS - 1)[1] + tree_tier(TREE_TIERS - 1)[2]

        def env(z):                                                    # outer radius of the skirts at height z
            best = 0.0
            for k in range(TREE_TIERS):
                rk, zk, Hk = tree_tier(k)
                if zk <= z <= zk + Hk:
                    best = max(best, rk * (1 - (z - zk) / Hk))
            return best
        # baubles on the skirt edges
        n = 0
        for k in range(TREE_TIERS - 1):
            rk, zk, Hk = tree_tier(k)
            z = zk + 0.12 * Hk
            for j in range(3 if k < 3 else 2):
                a = RAD(35 + 120 * j + 47 * k)
                r = rk * (1 - 0.12) + 0.08
                octa(base, (r * math.cos(a), r * math.sin(a), z - 0.12), 0.17, 0.22,
                     ("xm_red", "xm_gold", "xm_blue", "flower_lilac")[n % 4])
                n += 1
        # one string of lights spiralling down: wire + sockets in Base, bulbs in stage1_lights (lit_warm)
        pts = []
        steps = 13
        for i in range(steps):
            u = i / (steps - 1)
            z = 6.25 - u * 5.0
            a = RAD(90 + u * 2.25 * 360)
            r = env(z) + 0.14
            pts.append((r * math.cos(a), r * math.sin(a), z))
        string_lights(base, lit, pts, per=1, sag=0.08, wire=0.035, bulb=0.09)
        star = S.add("Star", pivot=(0, 0, top), anim="Star")
        star.cyl((0, 0, top - 0.06), 0.07, 0.2, "lit", sides=4)
        star3d(star, (0, 0, top + 0.48), 0.52, 0.17, "lit")

    # -------------------------------------------------------------- gift piles
    def b_gifts_a(S):
        b = S.add("Base")
        parcel(b, 0.0, 0.0, 0.0, 1.0, 0.9, 0.8, "xm_red", "xm_gold", rz=8)
        parcel(b, 0.05, 0.02, 0.8, 0.6, 0.6, 0.5, "xm_blue", "trim_white", rz=-20)
        parcel(b, 0.86, 0.32, 0.0, 0.7, 0.7, 0.6, "xm_green", "xm_red", rz=24)
        parcel(b, -0.78, 0.36, 0.0, 0.5, 0.48, 0.45, "flower_lilac", "xm_gold", rz=38)

    def b_gifts_b(S):
        b = S.add("Base")
        parcel(b, 0.0, 0.0, 0.0, 0.9, 0.72, 0.7, "xm_kraft", "xm_red", rz=0)
        parcel(b, -0.08, 0.04, 0.7, 0.58, 0.55, 0.55, "xm_red", "xm_green", rz=28)
        parcel(b, 0.78, 0.25, 0.0, 0.52, 0.5, 0.42, "xm_gold", "xm_red", rz=-18)

    def b_gifts_c(S):
        b = S.add("Base")
        parcel(b, -0.32, 0.0, 0.0, 0.62, 0.62, 0.92, "xm_green", "xm_gold", rz=10)
        parcel(b, 0.42, 0.08, 0.0, 0.7, 0.6, 0.45, "trim_white", "xm_red", rz=-22)

    # -------------------------------------------------------------- candy-cane lamp post (hook toward +X)
    def b_lamp(S):
        b, lit = S.add("Base"), S.add("stage1_lights")
        dome(b, (0, 0, 0), 0.62, 0.58, 0.24, "xm_snow", sides=8)
        b.cyl((0, 0, 0.0), 0.3, 0.2, "metal", sides=6)
        H, HR, n = 3.75, 0.48, 8
        pts = [(0, 0, 0.15 + i * (H - 0.15) / n) for i in range(n + 1)]
        for a in (150, 120, 90, 60, 30, 0):
            pts.append((HR + HR * math.cos(RAD(a)), 0, H + HR * math.sin(RAD(a))))
        pts.append((2 * HR, 0, H - 0.18))
        mats = [("xm_red", "trim_white")[i % 2] for i in range(len(pts) - 1)]
        loft(b, pts, [0.15] * len(pts), "xm_red", sides=5, mats=mats, up=(0, 1, 0))
        hx = 2 * HR
        seg(b, (hx, 0, H - 0.2), (hx, 0, H - 0.38), 0.03, "metal", sides=3)
        zt = H - 0.38                                                    # lantern top
        b.cone((hx, 0, zt - 0.16), 0.27, 0.2, "metal", sides=4, rot=45)
        b.cone((hx, 0, zt - 0.04), 0.15, 0.13, "xm_snow", sides=4, rot=45)
        b.box((hx, 0, zt - 0.66), (0.4, 0.4, 0.07), "metal")
        for cx in (-1, 1):
            for cy in (-1, 1):
                b.box((hx + cx * 0.17, cy * 0.17, zt - 0.4), (0.05, 0.05, 0.5), "metal")
        lit.box((hx, 0, zt - 0.4), (0.3, 0.3, 0.46), "lit_warm")

    # -------------------------------------------------------------- rope barrier (3 studs along X)
    def b_barrier(S):
        b = S.add("Base")
        X = 1.36
        for sx in (-1, 1):
            dome(b, (sx * X, 0, 0), 0.42, 0.38, 0.16, "xm_snow", sides=6)
            b.cyl((sx * X, 0, 0), 0.14, 1.15, "xm_log", sides=6)
            octa(b, (sx * X, 0, 1.27), 0.17, 0.17, "xm_gold")
        n = 8
        pts = []
        for i in range(n + 1):
            t = i / n
            pts.append((-X + 2 * X * t, 0, 1.0 - 0.32 * 4 * t * (1 - t)))
        loft(b, pts, [0.06] * len(pts), "xm_red", sides=4, mats=[("xm_red", "trim_white")[i % 2] for i in range(n)],
             up=(0, 1, 0), rot=45)
        bell(b, (0, 0, 0.5), s=1.1)

    # -------------------------------------------------------------- arch sign frame (front +Y)
    def b_arch(S):
        b, lit = S.add("Base"), S.add("stage1_lights")
        PX, TOP = 3.3, 6.95
        for sx in (-1, 1):
            x = sx * PX
            dome(b, (x, 0, 0), 0.55, 0.5, 0.22, "xm_snow", sides=6)
            b.cbox(x, 0, 0.42, 0.42, 0.0, TOP, "xm_log", c=0.08)
            b.box((x, 0, 6.0), (0.48, 0.48, 0.22), "xm_red")
            for zc in (2.4, 3.6, 4.8):                                      # holly garland wraps (green)
                b.box((x, 0, zc), (0.47, 0.47, 0.12), "xm_green", rot_xyz(z=45))
            p0, p1 = Vector((x - sx * 0.2, 0, 5.5)), Vector((x - sx * 0.95, 0, 6.6))
            d = p1 - p0
            R = d.normalized().to_track_quat("X", "Z").to_matrix()
            b.box((p0 + p1) / 2, (d.length, 0.2, 0.2), "xm_log_dark", R)
        b.bounds(-4.05, 4.05, -0.26, 0.26, 6.55, TOP, "xm_log_dark")                     # cross beam
        for sx in (-1, 1):
            b.box((sx * 3.85, 0, TOP + 0.06), (0.5, 0.55, 0.12), "xm_snow")
        # the blank board sits on the beam: frame (Base) + flat face (piece Board, the game adds the wording)
        bw, bh = BOARD["size"]
        cx, fy, cz = BOARD["centre"]
        fr = 0.16
        b.bounds(-bw / 2 - fr, bw / 2 + fr, -0.12, 0.12, TOP, TOP + 0.08, "xm_log_dark")
        b.bounds(-bw / 2 - fr, bw / 2 + fr, -0.12, 0.12, cz + bh / 2, cz + bh / 2 + fr, "xm_log_dark")
        b.bounds(-bw / 2 - fr, -bw / 2, -0.12, 0.12, TOP, cz + bh / 2, "xm_log_dark")
        b.bounds(bw / 2, bw / 2 + fr, -0.12, 0.12, TOP, cz + bh / 2, "xm_log_dark")
        b.bounds(-bw / 2 - fr - 0.05, bw / 2 + fr + 0.05, -0.2, 0.2, cz + bh / 2 + fr, cz + bh / 2 + fr + 0.14,
                 "xm_snow")
        for sx in (-1, 1):                                                  # red baubles on the board ends
            b.ico((sx * (bw / 2 + fr + 0.18), 0.05, cz + 0.1), 0.17, "xm_red", sub=1)    # red baubles on the board ends
        board = S.add("Board", pivot=(cx, fy, cz), anim="Board")
        board.bounds(-bw / 2, bw / 2, -0.06, fy, cz - bh / 2, cz + bh / 2, "trim_white")
        assert abs(cz - bh / 2 - (TOP + 0.08)) < 0.06, "board must sit on the frame"
        # garland + light string along the beam front
        gp = [(-3.9 + 7.8 * i / 10, 0.3, 6.55 - 0.22 * 4 * (i / 10) * (1 - i / 10)) for i in range(11)]
        loft(b, gp, [0.13] * len(gp), "xm_green", sides=4, up=(0, 1, 0))
        string_lights(b, lit, [(-3.6, 0.42, 6.42), (-1.2, 0.42, 6.42), (1.2, 0.42, 6.42), (3.6, 0.42, 6.42)], per=2,
                      sag=0.18)

    # -------------------------------------------------------------- fire bowl + flame
    def b_brazier(S):
        b = S.add("Base")
        dome(b, (0, 0, 0), 0.78, 0.74, 0.12, "xm_snow", sides=8)
        for k in range(3):
            a = RAD(90 + 120 * k)
            p0 = Vector((0.5 * math.cos(a), 0.5 * math.sin(a), 0.07))
            p1 = Vector((0.3 * math.cos(a), 0.3 * math.sin(a), 0.8))
            seg(b, p0, p1, 0.06, "metal", sides=4)
        b.cyl((0, 0, 0.72), 0.34, 0.42, "metal", sides=8, r2=0.64, top="xm_log_dark")
        b.cyl((0, 0, 1.1), 0.66, 0.07, "xm_gold", sides=8)
        for k, rz in enumerate((15, 75, 135)):
            b.cyl(Vector((0, 0, 1.2)) + rot_xyz(z=rz) @ Vector((-0.38, 0, 0)), 0.08, 0.76, "xm_log", sides=5,
                  R=rot_xyz(z=rz) @ rot_xyz(y=90))
        fl = S.add("Flame", pivot=(0, 0, 1.15), anim="Flame")
        fl.cone((0, 0, 1.12), 0.3, 0.9, "lit_warm", sides=5)
        for sx, ang in ((-1, 16), (1, -18)):
            fl.cone((sx * 0.16, 0.04 * sx, 1.12), 0.2, 0.58, "lit_warm", sides=5, R=rot_xyz(y=ang), rot=36)
        fl.cone((0.02, -0.18, 1.12), 0.18, 0.48, "lit_warm", sides=5, R=rot_xyz(x=-14), rot=18)

    # -------------------------------------------------------------- snow mounds
    def b_mound_long(S):
        dome(S.add("Base"), (0, 0, 0), 1.75, 0.72, 0.38, "xm_snow", sides=10)

    def b_mound_med(S):
        dome(S.add("Base"), (0, 0, 0), 1.0, 0.88, 0.46, "xm_snow", sides=9, rot=12)

    def b_mound_small(S):
        dome(S.add("Base"), (0, 0, 0), 0.6, 0.5, 0.28, "xm_snow", sides=7)

    BUILD_FN = {"sc_reindeer_a": b_reindeer_a, "sc_reindeer_b": b_reindeer_b, "sc_hay_pile": b_hay_pile,
                "sc_sleigh": b_sleigh, "sc_tree": b_tree, "sc_gifts_a": b_gifts_a, "sc_gifts_b": b_gifts_b,
                "sc_gifts_c": b_gifts_c, "sc_lamp": b_lamp, "sc_barrier": b_barrier, "sc_arch": b_arch,
                "sc_brazier": b_brazier, "sc_mound_long": b_mound_long, "sc_mound_med": b_mound_med,
                "sc_mound_small": b_mound_small}
    assert set(BUILD_FN) == {o[0] for o in OBJECTS}

    # -------------------------------------------------------------- build / stats
    def set_emission(strength):
        for name in ("lit", "lit_warm"):
            m = bpy.data.materials.get(name)
            bs = m.node_tree.nodes.get("Principled BSDF") if m else None
            if bs and "Emission Strength" in bs.inputs:
                bs.inputs["Emission Strength"].default_value = strength

    def build():
        sc, info = K.build_buildings("hac_santa_corner", SPECS, BUILD_FN, palette_path=K.PALETTE_PATH)
        sc.render.fps = FPS
        set_emission(0.6)
        return sc, info

    def stats(info):
        st, ok = K.building_stats(info, SPECS, tag="corner")
        total = 0
        for oid, *_ in OBJECTS:
            s = st[oid]
            total += s["tris"]
            s["ownBudget"] = OWN_BUDGET[oid]
            good = s["tris"] <= OWN_BUDGET[oid]
            s["ok"] = s["ok"] and good
            ok = ok and good
            pieces = {meta["animPart"] for ob, meta in info[oid] if meta["animPart"]}
            assert pieces == set(ANIMATED.get(oid, [])) | ({"Board"} if oid == "sc_arch" else set()), (oid, pieces)
        print("[corner] whole set: %d tris (budget %d)" % (total, SET_BUDGET))
        ok = ok and total <= SET_BUDGET
        return st, ok, total

    # -------------------------------------------------------------- motion (authored idles)
    def rbx_to_bl_pos(p):
        return (p[0], -p[2], p[1])

    def bl_to_rbx_pos(b):
        return [b[0], b[2], -b[1]]

    def rbx_to_bl_rot(r):
        return (RAD(r[0]), RAD(-r[2]), RAD(r[1]))

    def bl_to_rbx_rot(b):
        return [math.degrees(b[0]), math.degrees(b[2]), -math.degrees(b[1])]

    def rbx_to_bl_scale(s):
        return (s[0], s[2], s[1])

    def bl_to_rbx_scale(b):
        return [b[0], b[2], b[1]]

    def piece_objects(oid):
        return {ob["hac_anim"]: ob for ob in bpy.data.collections[oid].objects if ob["hac_anim"]}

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

    def author(ob, clip, keys):
        act = bpy.data.actions.new("%s.%s.%s" % (ob.users_collection[0].name, clip, ob["hac_anim"]))
        act.use_fake_user = True
        if ob.animation_data is None:
            ob.animation_data_create()
        ob.animation_data.action = act
        for k in keys:
            f = k["t"] * FPS
            ob.location = rbx_to_bl_pos(k["pos"])
            ob.rotation_euler = rbx_to_bl_rot(k["rotDeg"])
            ob.scale = rbx_to_bl_scale(k["scale"])
            for path in ("location", "rotation_euler", "scale"):
                ob.keyframe_insert(data_path=path, frame=f)
        for fc in channelbag_fcurves(act):
            assert len(fc.keyframe_points) == len(keys), (act.name, fc.data_path)
            for kp, k in zip(fc.keyframe_points, keys):
                kp.interpolation, kp.easing = EASE_TO_BL[k["ease"]]
            fc.update()
        return act

    def animate():
        """parent the ears to the heads (parent inverse = head rest, so ear keys stay in object space), author every
        clip from CLIPS, read the keys back from the fcurves, verify against fcurve.evaluate, write json + Luau"""
        bpy.context.view_layer.update()
        out = {"version": 1, "source": "art/blender/hac_santa_corner_v1.blend (generator art/blender/hac_santa_corner_v1.py)",
               "fps": FPS, "units": "studs", "axes": MOTION_AXES, "space": MOTION_SPACE, "rotation": MOTION_ROT,
               "scale": MOTION_SCALE, "ease": "easing of the segment that starts at this key", "loop": MOTION_LOOP,
               "objects": {}}
        worst = 0.0
        for oid, clips in CLIPS.items():
            obs = piece_objects(oid)
            for name, par in PARENTS.get(oid, {}).items():
                c, p = obs[name], obs[par]
                c.parent = p
                c.matrix_parent_inverse = Matrix.Translation(p.location).inverted()
            entry = {"pieces": {}, "clips": {}}
            for pname, ob in obs.items():
                pv = [round(v, 4) + 0.0 for v in bl_to_rbx_pos(ob["hac_rest_loc"])]
                entry["pieces"][pname] = {"pivot": pv}
                if pname in PARENTS.get(oid, {}):
                    entry["pieces"][pname]["parent"] = PARENTS[oid][pname]
            for clip, (dur, tracks) in clips.items():
                ctr = {}
                for pname, keys in tracks.items():
                    ob = obs[pname]
                    act = author(ob, clip, keys)
                    fcs = {(fc.data_path, fc.array_index): fc for fc in channelbag_fcurves(act)}
                    loc = [fcs[("location", i)] for i in range(3)]
                    rot = [fcs[("rotation_euler", i)] for i in range(3)]
                    scl = [fcs[("scale", i)] for i in range(3)]
                    rk = []
                    for j in range(len(loc[0].keyframe_points)):
                        frame = loc[0].keyframe_points[j].co[0]
                        kp = loc[0].keyframe_points[j]
                        ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
                        for fc in loc + rot + scl:
                            assert abs(fc.keyframe_points[j].co[0] - frame) < 1e-4
                            assert BL_TO_EASE[(fc.keyframe_points[j].interpolation, fc.keyframe_points[j].easing)] == ease
                        rk.append({"t": round(frame / FPS, 4),
                                   "pos": [round(v, 4) + 0.0 for v in bl_to_rbx_pos([fc.keyframe_points[j].co[1] for fc in loc])],
                                   "rotDeg": [round(v, 3) + 0.0 for v in bl_to_rbx_rot([fc.keyframe_points[j].co[1] for fc in rot])],
                                   "scale": [round(v, 4) + 0.0 for v in bl_to_rbx_scale([fc.keyframe_points[j].co[1] for fc in scl])],
                                   "ease": ease})
                    f = 0.0
                    while f <= dur * FPS + 1e-6:
                        t = f / FPS
                        bv = [fc.evaluate(f) for fc in loc + rot + scl]
                        rp, rr, rs = bl_to_rbx_pos(bv[0:3]), bl_to_rbx_rot(bv[3:6]), bl_to_rbx_scale(bv[6:9])
                        for i in range(3):
                            worst = max(worst, abs(eval_track(rk, t, "pos", i) - rp[i]),
                                        abs(eval_track(rk, t, "rotDeg", i) - rr[i]) / 100.0,
                                        abs(eval_track(rk, t, "scale", i) - rs[i]))
                        f += 0.5
                    ctr[pname] = rk
                entry["clips"][clip] = {"duration": dur, "loop": True, "tracks": ctr}
            out["objects"][oid] = entry
        assert worst < 2e-3, "motion export does not match fcurve.evaluate (%f)" % worst
        print("[corner] motion export matches fcurve.evaluate (worst %.6f)" % worst)
        check_motion(out)
        with open(MOTION_JSON, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(out, fh, indent=1)
            fh.write("\n")
        write_motion_luau(out)
        return out

    def assign_clip(oid, clip):
        for pname, ob in piece_objects(oid).items():
            act = bpy.data.actions.get("%s.%s.%s" % (oid, clip, pname))
            if act is None:
                continue
            ob.animation_data.action = act
            try:
                ob.animation_data.action_slot = act.slots[0]
            except Exception:
                pass

    # -------------------------------------------------------------- renders
    def numpy_stitch(paths, out_path, cols):
        import numpy as np
        arrs = []
        for p in paths:
            img = bpy.data.images.load(p, check_existing=False)
            a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(a)
            arrs.append(a.reshape(img.size[1], img.size[0], 4))
            bpy.data.images.remove(img)
            os.remove(p)
        rows = [np.concatenate(arrs[i:i + cols], axis=1) for i in range(0, len(arrs), cols)]
        full = np.concatenate(list(reversed(rows)), axis=0)         # image rows are bottom-up
        out = bpy.data.images.new("stitch", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = out_path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return out_path

    def place(sc, oid, x, y, rz, name=None):
        """rest-pose copies (as K.place_copy, but parent inverse reset: ears are parented to heads after animate)"""
        emp = bpy.data.objects.new("inst_" + (name or oid), None)
        emp.location = (x, y, 0)
        emp.rotation_euler = (0, 0, RAD(rz))
        sc.collection.objects.link(emp)
        for ob in bpy.data.collections[oid].objects:
            c = ob.copy()
            if c.animation_data:
                c.animation_data_clear()
            c.parent = None
            c.matrix_parent_inverse = Matrix.Identity(4)
            c.location = Vector(ob["hac_rest_loc"])
            c.rotation_euler = (0, 0, 0)
            c.scale = (1, 1, 1)
            c.parent = emp
            sc.collection.objects.link(c)
            if ob.get("hac_emissive"):
                c.visible_shadow = False
        return emp

    def proxy_box(sc, name, c, size, rgb):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(c, None, size))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("hac_" + name, rgb))
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    def plane(sc, name, x0, x1, y0, y1, z, rgb):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        me.materials.append(K.flat_material("hac_" + name, rgb))
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    def layout_resolved():
        rows = []
        bx, by, brz = next((x, y, rz) for oid, n, x, y, rz in LAYOUT if n == "ReindeerB")
        for oid, n, x, y, rz in LAYOUT:
            if n == "Hay":
                m = muzzle_tip(GRAZE_DEG)
                p = Vector((bx, by, 0)) + rot_xyz(z=brz) @ Vector((m.x, m.y + 0.12, 0))
                x, y = round(p.x, 3), round(p.y, 3)
            rows.append((oid, n, x, y, rz))
        return rows

    B01_OBJ = os.path.join(PROJ, "art", "export", "santa_v1", "obj", "santa_v1.obj")
    B01_MAN = os.path.join(PROJ, "art", "export", "santa_v1", "manifest.json")

    def import_b01():
        """B01's exported Santa OBJ (Roblox axes) back into Blender axes, read-only, flat palette materials; returns
        the objects (kept out of every saved scene: removed again by drop_b01)"""
        if not os.path.exists(B01_OBJ):
            return []
        if "b01_santa" in bpy.data.collections:
            return list(bpy.data.collections["b01_santa"].objects)
        pal = {c["name"]: (c["hex"], c.get("emissive", False)) for c in json.load(open(B01_MAN, encoding="utf-8"))["palette"]}
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=B01_OBJ, forward_axis="Y", up_axis="Z")
        new = [o for o in bpy.data.objects if o not in before]
        fix = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
        coll = bpy.data.collections.new("b01_santa")
        for ob in new:
            ob.data.transform(fix @ ob.matrix_world)
            ob.matrix_world = Matrix.Identity(4)
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
            for slot in ob.material_slots:
                nm = slot.material.name.split(".")[0] if slot.material else None
                if nm in pal:
                    hx, em = pal[nm]
                    rgb = tuple(K._srgb_to_lin(v) for v in K.hex_rgb(hx))
                    slot.material = bpy.data.materials.get(nm) if nm in ("lit", "lit_warm") else                         K.flat_material("b01_" + nm, rgb, emit=em)
        return new

    def drop_b01():
        if "b01_santa" in bpy.data.collections:
            for ob in list(bpy.data.collections["b01_santa"].objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.collections.remove(bpy.data.collections["b01_santa"])

    def place_b01(sc):
        objs = import_b01()
        if not objs:
            proxy_box(sc, "santa_standin", (0, -0.2, 2.8), (1.9, 1.5, 5.6), (0.5, 0.5, 0.53))
            return False
        emp = bpy.data.objects.new("inst_b01_santa", None)
        emp.location = (B01_ORIGIN[0], B01_ORIGIN[1], 0)
        sc.collection.objects.link(emp)
        for ob in objs:
            c = ob.copy()
            c.parent = emp
            sc.collection.objects.link(c)
        return True

    def corner_scene(name, res, night=False, outline=False):
        sc = K.new_render_scene(name, res, night=night)
        fl = sc.collection.objects.get(name + "_floor")
        if fl:
            bpy.data.objects.remove(fl, do_unlink=True)
        snow = (0.86, 0.9, 0.95) if not night else (0.5, 0.56, 0.72)
        plane(sc, "snow_ground", -200, 200, -200, -1.0, 0.0, snow)                      # beside the sidewalk
        plane(sc, "sidewalk", -200, 200, -1.0, 6.6, 0.0, (0.74, 0.73, 0.72))
        plane(sc, "kerb", -200, 200, 6.6, 7.0, 0.0, (0.82, 0.82, 0.83))
        proxy_box(sc, "kerb_face", (0, 7.0, -0.15), (400, 0.02, 0.3), (0.6, 0.6, 0.62))
        plane(sc, "road", -200, 200, 7.0, 200, -0.3, (0.36, 0.37, 0.4))
        for k in range(-12, 13):                                                        # lane dashes
            plane(sc, "dash", k * 8 - 2, k * 8 + 2, 13.8, 14.2, -0.29, (0.9, 0.9, 0.85))
        for oid, n, x, y, rz in layout_resolved():
            place(sc, oid, x, y, rz, n)
        place_b01(sc)
        proxy_box(sc, "player_box", (0.6, 4.6, 2.5), (2.0, 1.0, 5.0), (0.3, 0.42, 0.62))
        if outline:
            x0, x1, y0, y1 = STAND_ZONE
            for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                p = proxy_box(sc, "zone", ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2, 0.02),
                              (abs(c[0] - a[0]) + 0.12, abs(c[1] - a[1]) + 0.12, 0.03), (0.15, 0.55, 0.25))
                p.visible_shadow = False
            x0, x1, y0, y1 = SANTA_ZONE
            for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                p = proxy_box(sc, "szone", ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2, 0.02),
                              (abs(c[0] - a[0]) + 0.1, abs(c[1] - a[1]) + 0.1, 0.03), (0.75, 0.2, 0.2))
                p.visible_shadow = False
        return sc

    def corner_views(tag, night_only=False):
        out = []
        views = [("approach_25", 25.0, 15.0, -42.0, (0.0, -1.2, 2.6), 40, False),
                 ("approach_25_east", 25.0, 15.0, 48.0, (0.0, -1.2, 2.6), 40, False),
                 ("street_45", 45.0, 9.0, 0.0, (0.0, -1.0, 3.0), 50, False),
                 ("above", 32.0, 64.0, 12.0, (0.0, -1.0, 0.5), 40, True)]
        for vname, dist, elev, az, tgt, lens, outline in views:
            if night_only:
                continue
            sc = corner_scene("corner_" + vname, (1600, 900), outline=outline)
            K.persp_camera(sc, tgt, dist, elev, az, lens=lens)
            set_emission(0.6)
            p = os.path.join(EVID, "B16_corner_%s%s.png" % (vname, tag))
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            out.append(p)
        sc = corner_scene("corner_night", (1600, 900), night=True)
        K.persp_camera(sc, (0.0, -1.2, 2.6), 25.0, 15.0, -42.0, lens=40)
        set_emission(3.0)
        p = os.path.join(EVID, "B16_corner_approach_25_night%s.png" % tag)
        K.do_render(sc, p)
        set_emission(0.6)
        bpy.data.scenes.remove(sc)
        out.append(p)
        return out

    LINEUP = [("sc_reindeer_a", "Reindeer A"), ("sc_reindeer_b", "Reindeer B"), ("sc_hay_pile", "Hay"),
              ("sc_sleigh", "Sleigh"), ("sc_tree", "Tree"), ("sc_gifts_a", "Gifts A"), ("sc_gifts_b", "Gifts B"),
              ("sc_gifts_c", "Gifts C"), ("sc_lamp", "Lamp"), ("sc_barrier", "Barrier"), ("sc_arch", "Arch sign"),
              ("sc_brazier", "Fire bowl"), ("sc_mound_long", "Drift"), ("sc_mound_med", "Mound"),
              ("sc_mound_small", "Mound S"), ("PLAYER", "Player 5")]
    LINEUP_W = {"sc_reindeer_a": 5.2, "sc_reindeer_b": 5.2, "sc_hay_pile": 1.8, "sc_sleigh": 7.4, "sc_tree": 4.4,
                "sc_gifts_a": 2.6, "sc_gifts_b": 2.2, "sc_gifts_c": 2.0, "sc_lamp": 2.6, "sc_barrier": 3.4,
                "sc_arch": 8.6, "sc_brazier": 2.0, "sc_mound_long": 3.6, "sc_mound_med": 2.2, "sc_mound_small": 1.6,
                "PLAYER": 2.4}

    def lineup(path, night=False):
        sc = K.new_render_scene("render_lineup", (3800, 900), night=night)
        fl = sc.collection.objects.get("render_lineup_floor")
        if fl:
            fl.data.materials[0] = K.flat_material("hac_snowfloor", (0.84, 0.88, 0.93) if not night else (0.45, 0.5, 0.65))
        xs, cur = [], 0.0
        for oid, _ in LINEUP:
            w = LINEUP_W[oid]
            xs.append(cur + w / 2)
            cur += w + 1.0
        span = cur - 1.0
        for (oid, text), x in zip(LINEUP, xs):
            X = span - x                                   # camera looks from +Y: image right = world -X
            if oid == "PLAYER":
                proxy_box(sc, "player_box", (X, 0, 2.5), (2.0, 1.0, 5.0), (0.3, 0.42, 0.62))
            else:
                place(sc, oid, X, 0, -90.0 if oid in ("sc_reindeer_a", "sc_reindeer_b", "sc_sleigh") else 0.0)
            K.label(sc, text, X, 0.0, 12.0, 0.8, z=10.6)
        K.ortho_camera(sc, span / 2, 5.0, 12.0, span + 2.0)
        set_emission(0.6 if not night else 3.0)
        K.do_render(sc, path)
        set_emission(0.6)
        bpy.data.scenes.remove(sc)
        return path

    CONTACT = {   # (object, clip): camera target, distance, elevation, azimuth, lens
        ("sc_reindeer_a", "idle"): ((0, 0.4, 2.4), 10.5, 10.0, 62.0, 50),
        ("sc_reindeer_b", "idle"): ((0, 0.4, 2.0), 10.5, 10.0, 62.0, 50),
        ("sc_tree", "idle"): ((0, 0, 7.4), 5.0, 6.0, 25.0, 50),
        ("sc_brazier", "idle"): ((0, 0, 1.3), 4.6, 14.0, 20.0, 50),
    }

    def contact_sheet(oid, clip, path):
        tgt, dist, elev, az, lens = CONTACT[(oid, clip)]
        dur = CLIPS[oid][clip][0]
        assign_clip(oid, clip)
        tiles = []
        for k in range(8):
            t = dur * k / 8
            sc = K.new_render_scene("render_contact", (420, 420))
            for fl in [o for o in sc.collection.objects if o.name.startswith("render_contact_floor")]:
                fl.data.materials[0] = K.flat_material("hac_snowfloor", (0.84, 0.88, 0.93))
            try:
                sc.eevee.taa_render_samples = 16
            except Exception:
                pass
            sc.render.fps = FPS
            sc.collection.children.link(bpy.data.collections[oid])
            cam = K.persp_camera(sc, tgt, dist, elev, az, lens=lens)
            cu = bpy.data.curves.new("tl", "FONT")
            cu.body = "%s %.2f s" % (clip, t)
            cu.size = 0.42 * dist / 10.5
            lab = bpy.data.objects.new("tl", cu)
            lab.data.materials.append(K.flat_material("hac_label", K.LABEL_COLOUR, emit=True))
            lab.parent = cam
            lab.location = (-1.9 * dist / 10.5, -1.85 * dist / 10.5, -dist * 0.5)
            sc.collection.objects.link(lab)
            sc.frame_set(int(round(t * FPS)))
            p = os.path.splitext(path)[0] + "_tmp%d.png" % k
            K.do_render(sc, p)
            sc.collection.children.unlink(bpy.data.collections[oid])
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        numpy_stitch(tiles, path, 4)
        return path

    def renders(tag):
        out = [lineup(os.path.join(EVID, "B16_lineup%s.png" % tag))]
        out += corner_views(tag)
        drop_b01()
        return out

    def save_blend():
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    def main(mode, tag=""):
        sc, info = build()
        st, ok, total = stats(info)
        result = {"ok": ok, "total": total, "stats": {o: {k: st[o][k] for k in ("tris", "height", "footprint", "parts", "ok")}
                                                       for o in st}}
        if mode == "stats":
            return result
        tag = ("_" + tag) if tag else ""
        if mode == "lineup":
            result["renders"] = renders(tag)
            save_blend()
            return result
        if mode == "contact":
            animate()
            result["renders"] = [contact_sheet(oid, "idle", os.path.join(EVID, "B16_anim_%s_idle%s.png" % (oid, tag)))
                                 for oid in CLIPS]
            return result
        assert ok, "an object is over budget / envelope"
        K.export_set(sc, SPECS, info, EXPORT, BUILD_JSON, "art/blender/hac_santa_corner_v1.py")
        convert()
        animate()
        save_blend()
        if mode == "all":
            result["renders"] = renders(tag)
            result["renders"] += [contact_sheet(oid, "idle", os.path.join(EVID, "B16_anim_%s_idle%s.png" % (oid, tag)))
                                  for oid in CLIPS]
            save_blend()
        return result


# ================================================================== motion data (plain data, shared with --check)
EASE_TO_BL = {
    "linear": ("LINEAR", "AUTO"), "constant": ("CONSTANT", "AUTO"),
    "sine_in": ("SINE", "EASE_IN"), "sine_out": ("SINE", "EASE_OUT"), "sine_inout": ("SINE", "EASE_IN_OUT"),
    "quad_in": ("QUAD", "EASE_IN"), "quad_out": ("QUAD", "EASE_OUT"), "quad_inout": ("QUAD", "EASE_IN_OUT"),
}
BL_TO_EASE = {v: k for k, v in EASE_TO_BL.items()}
MOTION_AXES = "Roblox: +X right, +Y up, -Z = the object's front (Blender +Y)"
MOTION_SPACE = ("relative to the object's origin (base centre); pos = the piece pivot. A piece with `parent` is keyed in "
                "its parent's REST frame: world = object * parentKey(t) * CFrame.new(parentPivot):Inverse() * key(t)")
MOTION_ROT = "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)) about the pivot, each channel interpolated separately"
MOTION_SCALE = ("multiplier about the piece pivot in the piece's rotated frame (SpecialMesh.Scale = s, "
                "Part.CFrame = object * keyCFrame * CFrame.new(-(s * pivot)))")
MOTION_LOOP = "every clip loops: its last key equals its first key (asserted) and the first key is the rest pose"
PARENTS = {"sc_reindeer_a": {"EarL": "Head", "EarR": "Head"}, "sc_reindeer_b": {"EarL": "Head", "EarR": "Head"}}

# rest pivots (Roblox axes) are taken from the built objects; keys below are written relative to them with rk()
_PIV = {   # Blender pivots, duplicated here so the plain-Python check and the key builders agree
    "Body": (0, 0, 1.85), "Head": (0, 0.95, 2.1), "Tail": (0, -1.25, 2.05),
}


def _k(t, pos, rot=(0, 0, 0), scale=(1, 1, 1), ease="sine_inout"):
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    return {"t": round(t, 4), "pos": [round(v, 4) + 0.0 for v in pos], "rotDeg": list(rot), "scale": list(scale),
            "ease": ease}


def _rbx(p):
    return (p[0], p[2], -p[1])


def _ear_pivot(side, graze):
    """ear pivot (Blender) after the head's rest pitch (same maths as b_reindeer)"""
    nx, ny, nz = _PIV["Head"]
    ex, ey, ez = side * 0.29, 1.5, 3.24
    a = math.radians(-graze)
    dy, dz = ey - ny, ez - nz
    return (ex, ny + dy * math.cos(a) - dz * math.sin(a), nz + dy * math.sin(a) + dz * math.cos(a))


def _track(pivot_bl, poses, dur):
    """poses = [(t, rotDeg, scale)]; adds the closing key = the first pose at t = dur"""
    p = _rbx(pivot_bl)
    keys = [_k(t, p, r, s) for t, r, s in poses]
    keys.append(_k(dur, p, poses[0][1], poses[0][2]))
    return keys


def _reindeer_a():
    D = 6.0
    head = [(0.0, (0, 0, 0), 1), (1.1, (9, 0, 0), 1), (2.2, (9, 26, -4), 1), (3.0, (7, 22, -3), 1),
            (4.0, (6, -14, 3), 1), (4.8, (4, -10, 2), 1)]
    earl = [(0.0, (0, 0, 0), 1), (1.9, (0, 0, 0), 1), (2.05, (0, 0, -28), 1), (2.3, (0, 0, 4), 1), (2.45, (0, 0, 0), 1),
            (4.3, (0, 0, 0), 1), (4.45, (0, 0, -20), 1), (4.65, (0, 0, 0), 1)]
    earr = [(0.0, (0, 0, 0), 1), (3.4, (0, 0, 0), 1), (3.55, (0, 0, 26), 1), (3.8, (0, 0, -3), 1), (3.95, (0, 0, 0), 1)]
    tail = [(0.0, (0, 0, 0), 1), (0.9, (0, 0, 0), 1), (1.2, (8, 24, 0), 1), (1.5, (8, -22, 0), 1), (1.8, (4, 14, 0), 1),
            (2.1, (0, 0, 0), 1), (4.6, (0, 0, 0), 1), (4.9, (6, -20, 0), 1), (5.2, (6, 18, 0), 1), (5.5, (0, 0, 0), 1)]
    body = [(0.0, (0, 0, 0), 1), (1.5, (0, 0, 0), (1.0, 1.014, 1.012)), (3.0, (0, 0, 0), 1),
            (4.5, (0, 0, 0), (1.0, 1.014, 1.012))]
    return D, {"Body": _track(_PIV["Body"], body, D), "Head": _track(_PIV["Head"], head, D),
               "EarL": _track(_ear_pivot(-1, 0.0), earl, D), "EarR": _track(_ear_pivot(1, 0.0), earr, D),
               "Tail": _track(_PIV["Tail"], tail, D)}


def _reindeer_b():
    D, g = 8.0, GRAZE_DEG
    head = [(0.0, (0, 0, 0), 1), (0.55, (-3, 0, 2), 1), (1.1, (0, 0, 0), 1), (1.65, (-3, 0, -2), 1), (2.2, (0, 0, 0), 1),
            (3.3, (40, 0, 0), 1), (4.3, (40, 14, -3), 1), (5.3, (38, -6, 2), 1), (6.5, (0, 0, 0), 1),
            (7.25, (-3, 0, 2), 1)]
    earl = [(0.0, (0, 0, 0), 1), (4.1, (0, 0, 0), 1), (4.25, (0, 0, -26), 1), (4.5, (0, 0, 3), 1), (4.65, (0, 0, 0), 1)]
    earr = [(0.0, (0, 0, 0), 1), (1.4, (0, 0, 0), 1), (1.55, (0, 0, 22), 1), (1.8, (0, 0, 0), 1), (5.6, (0, 0, 0), 1),
            (5.75, (0, 0, 24), 1), (6.0, (0, 0, -3), 1), (6.15, (0, 0, 0), 1)]
    tail = [(0.0, (0, 0, 0), 1), (2.6, (0, 0, 0), 1), (2.9, (6, -22, 0), 1), (3.2, (6, 20, 0), 1), (3.5, (0, 0, 0), 1),
            (6.8, (0, 0, 0), 1), (7.1, (8, 22, 0), 1), (7.4, (4, -12, 0), 1), (7.65, (0, 0, 0), 1)]
    body = [(0.0, (0, 0, 0), 1), (2.0, (0, 0, 0), (1.0, 1.012, 1.01)), (4.0, (0, 0, 0), 1),
            (6.0, (0, 0, 0), (1.0, 1.012, 1.01))]
    return D, {"Body": _track(_PIV["Body"], body, D), "Head": _track(_PIV["Head"], head, D),
               "EarL": _track(_ear_pivot(-1, g), earl, D), "EarR": _track(_ear_pivot(1, g), earr, D),
               "Tail": _track(_PIV["Tail"], tail, D)}


def _tree_top():
    k = 4
    return 0.75 + k * 1.12 + (2.3 - 0.12 * k)


def _star():
    D = 4.0
    poses = [(0.0, (0, 0, 0), 1), (1.0, (2, 10, 6), 1), (2.0, (0, 0, 0), 1), (3.0, (-2, -10, -6), 1)]
    return D, {"Star": _track((0, 0, _tree_top()), poses, D)}


def _flame():
    D = 1.5
    poses = [(0.0, (0, 0, 0), 1), (0.4, (0, 6, 0), (0.97, 1.07, 0.97)), (0.8, (0, -4, 0), (1.03, 0.95, 1.03)),
             (1.15, (0, 3, 0), (0.98, 1.04, 0.98))]
    return D, {"Flame": _track((0, 0, 1.15), poses, D)}


CLIPS = {"sc_reindeer_a": {"idle": _reindeer_a()}, "sc_reindeer_b": {"idle": _reindeer_b()},
         "sc_tree": {"idle": _star()}, "sc_brazier": {"idle": _flame()}}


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
    raise ValueError(name)


def eval_track(keys, t, field, i):
    if t <= keys[0]["t"]:
        return keys[0][field][i]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            u = (t - a["t"]) / (b["t"] - a["t"])
            e = ease_fn(a["ease"], u)
            return a[field][i] + (b[field][i] - a[field][i]) * e
    return keys[-1][field][i]


def check_motion(m):
    """loops close exactly, first key = rest (pivot, no rotation, unit scale), times ordered, parents unscaled,
    small amplitudes (no flashing: the flame scale stays within 10 %)"""
    for oid, e in m["objects"].items():
        for clip, c in e["clips"].items():
            dur = c["duration"]
            assert c["loop"] is True
            for pname, keys in c["tracks"].items():
                piv = e["pieces"][pname]["pivot"]
                ts = [k["t"] for k in keys]
                assert ts[0] == 0 and abs(ts[-1] - dur) < 1e-6 and ts == sorted(ts) and len(set(ts)) == len(ts), (oid, pname)
                a, b = keys[0], keys[-1]
                for f in ("pos", "rotDeg", "scale"):
                    assert all(abs(x - y) < 1e-4 for x, y in zip(a[f], b[f])), (oid, clip, pname, f, "loop not closed")
                assert all(abs(x - y) < 1e-3 for x, y in zip(a["pos"], piv)), (oid, pname, "first key is not the rest")
                assert a["rotDeg"] == [0, 0, 0] or all(abs(x) < 1e-6 for x in a["rotDeg"]), (oid, pname)
                assert all(abs(x - 1) < 1e-6 for x in a["scale"]), (oid, pname)
                for k in keys:
                    assert k["ease"] in EASE_TO_BL, k["ease"]
                    assert all(abs(x - p) < 1e-3 for x, p in zip(k["pos"], piv)), (oid, pname, "pieces only rotate/scale")
                    assert all(0.9 <= s <= 1.1 for s in k["scale"]), (oid, pname, "scale amplitude")
                    assert all(abs(r) <= 45 for r in k["rotDeg"]), (oid, pname, "rotation amplitude")
            for pname, par in [(p, d.get("parent")) for p, d in e["pieces"].items() if d.get("parent")]:
                for k in c["tracks"].get(par, []):
                    assert all(abs(s - 1) < 1e-6 for s in k["scale"]), (oid, par, "a parent piece must not scale")
    return True


def _num(v):
    v = round(float(v), 4) + 0.0
    return ("%d" % v) if v == int(v) else repr(v)


def _vec(a):
    return "{ " + ", ".join(_num(x) for x in a) + " }"


def write_motion_luau(m):
    L = ["--!strict",
         "-- GENERATED by art/blender/hac_santa_corner_v1.py from art/export/santa_corner_v1/corner_motion.json",
         "-- (authored in art/blender/hac_santa_corner_v1.blend). GENERATED, do not edit by hand: change the generator,",
         "-- re-run Blender (mode all). DRAFT (M11 B16): plain data for the Santa corner idles, not yet required by code.",
         "-- Roblox axes, relative to each object's origin (base centre); -Z = the object's front.",
         "-- clips[object][clip][piece] = keys; key = { t, pos (piece pivot), rotDeg (CFrame.Angles order, about the",
         "-- pivot), scale (about the pivot), ease (of the segment starting at this key) }. Every clip loops: the last key",
         "-- equals the first, and the first key is the rest pose (the mesh as exported).",
         "-- pieces[object][piece] = { pivot, parent? }. A piece with a parent (the ears) is keyed in its parent's REST",
         "-- frame: world = objectCF * parentCF(t) * CFrame.new(parentPivot):Inverse() * pieceCF(t).",
         "-- pieceCF(t) = CFrame.new(pos) * CFrame.Angles(rad x, rad y, rad z); with scale s: SpecialMesh.Scale = s and",
         "-- Part.CFrame = objectCF * pieceCF(t) * CFrame.new(-(s * pivot)) (vertices are stored in object space).",
         "",
         "return {",
         "\tversion = %d," % m["version"],
         "\tfps = %d," % m["fps"]]
    L.append("\tdurations = {")
    for oid, e in m["objects"].items():
        L.append("\t\t%s = { %s }," % (oid, ", ".join("%s = %s" % (c, _num(v["duration"])) for c, v in e["clips"].items())))
    L.append("\t},")
    L.append("\tpieces = {")
    for oid, e in m["objects"].items():
        L.append("\t\t%s = {" % oid)
        for pname, d in e["pieces"].items():
            extra = (", parent = \"%s\"" % d["parent"]) if d.get("parent") else ""
            L.append("\t\t\t%s = { pivot = %s%s }," % (pname, _vec(d["pivot"]), extra))
        L.append("\t\t},")
    L.append("\t},")
    L.append("\tclips = {")
    for oid, e in m["objects"].items():
        L.append("\t\t%s = {" % oid)
        for clip, c in e["clips"].items():
            L.append("\t\t\t%s = {" % clip)
            for pname, keys in c["tracks"].items():
                L.append("\t\t\t\t%s = {" % pname)
                for k in keys:
                    L.append("\t\t\t\t\t{ t = %s, pos = %s, rotDeg = %s, scale = %s, ease = \"%s\" }," % (
                        _num(k["t"]), _vec(k["pos"]), _vec(k["rotDeg"]), _vec(k["scale"]), k["ease"]))
                L.append("\t\t\t\t},")
            L.append("\t\t\t},")
        L.append("\t\t},")
    L.append("\t},")
    L.append("}")
    os.makedirs(DRAFTS, exist_ok=True)
    with open(LUAU_MOTION, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")
    return LUAU_MOTION


# ================================================================== converter + manifest (Blender AND plain Python)
LIT_NOTE = ("lit at night (and warm while it snows): every stage1_lights part (lit_warm: tree bulbs, lamp lanterns, arch "
            "bulbs) and the emissive Anim pieces Star (lit) and Flame (lit_warm); all carry Emissive = true, Neon, no "
            "texture, no shadow - the lit-window convention of the building sets (World.applyStars / warmPart)")


def layout_rows():
    """the layout with the hay resolved (plain Python: same maths as layout_resolved)"""
    rows = []
    bx, by, brz = next((x, y, rz) for oid, n, x, y, rz in LAYOUT if n == "ReindeerB")
    nx, ny, nz = _PIV["Head"]
    a = math.radians(-GRAZE_DEG)
    dy, dz = 2.45 - ny, 2.88 - nz
    my = ny + dy * math.cos(a) - dz * math.sin(a)
    for oid, n, x, y, rz in LAYOUT:
        if n == "Hay":
            lx, ly = 0.0, my + 0.12
            c, s = math.cos(math.radians(brz)), math.sin(math.radians(brz))
            x, y = round(bx + c * lx - s * ly, 3), round(by + s * lx + c * ly, 3)
        rows.append((oid, n, x, y, rz))
    return rows


def convert():
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="santa_corner")
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = "santa_corner"
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["axes"] = ("Roblox axes, studs: +Y up, each object's front faces -Z (Blender +Y); origin = base centre of the object; "
                 "geometry is stored relative to the object origin (not recentred): every mesh Part sits at the object "
                 "origin, PivotOffset = the piece pivot")
    m["copy"] = ("art/export/santa_corner_v1/rbxmesh/*.mesh + art/export/santa_corner_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/santa_corner_v1/ (one flat folder)")
    m["order"] = [o[0] for o in OBJECTS]
    m["litNote"] = LIT_NOTE
    m["setTris"] = sum(b["tris"] for b in m["buildings"].values())
    m["layout"] = {"santaFacing": "-Z of the corner frame (toward the street)", "units": "studs",
                   "frame": "corner-local Roblox axes, origin = Santa's standing point on the ground",
                   "standZone": {"x": [STAND_ZONE[0], STAND_ZONE[1]], "z": [-STAND_ZONE[3], -STAND_ZONE[2]]},
                   "santaZone": {"x": [SANTA_ZONE[0], SANTA_ZONE[1]], "z": [-SANTA_ZONE[3], -SANTA_ZONE[2]]},
                   "board": {"object": "sc_arch", "piece": "Board", "faceSize": list(BOARD["size"]),
                             "faceCentre": [BOARD["centre"][0], BOARD["centre"][2], -BOARD["centre"][1]],
                             "faceNormal": "-Z (NormalId.Front)"},
                   "instances": [{"name": n, "object": oid, "pos": [x, 0, round(-y, 3) + 0.0], "yawDeg": rz}
                                 for oid, n, x, y, rz in layout_rows()]}
    m["animated"] = ANIMATED
    for oid, b in m["buildings"].items():
        b["subset"] = "santa_corner"
        b["ownBudget"] = OWN_BUDGET[oid]
        assert b["tris"] <= OWN_BUDGET[oid], (oid, b["tris"])
    assert m["setTris"] <= SET_BUDGET, m["setTris"]
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(m, indent=1) + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(DRAFTS, exist_ok=True)
    with open(LUAU_MANIFEST, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- GENERATED by art/blender/hac_santa_corner_v1.py from art/export/santa_corner_v1/manifest.json. "
                 "Do not hand-edit. DRAFT (M11 B16): move to studio/SantaCornerManifest.luau when approved.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and set(m["buildings"]) == {o[0] for o in OBJECTS}
    for oid, name, fam, rar, sig, hmax, bud in OBJECTS:
        b = m["buildings"][oid]
        lo, hi = b["bbox"]
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (oid, "height", lo[1], hi[1])
        assert hi[1] <= 9.0, (oid, "corner must stay under 9 studs")
        assert b["tris"] <= bud, (oid, b["tris"], bud)
        anim = {o["animPart"] for o in b["objects"].values() if o["group"] == "Anim"}
        assert anim == set(ANIMATED.get(oid, [])) | ({"Board"} if oid == "sc_arch" else set()), (oid, anim)
        for o in b["objects"].values():
            if o["group"] == "stage1_lights":
                assert o["emissive"] and o["colours"] == ["lit_warm"], (oid, o)
        print("  %-16s tris %4d / %4d  height %5.2f  size %s" % (oid, b["tris"], bud, hi[1], b["size"]))
    assert m["buildings"]["sc_tree"]["objects"]["sc_tree_anim_Star"]["emissive"]
    assert m["buildings"]["sc_brazier"]["objects"]["sc_brazier_anim_Flame"]["emissive"]
    assert m["setTris"] <= SET_BUDGET
    luau = open(LUAU_MANIFEST, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == m, "draft Luau manifest out of sync"
    if os.path.exists(MOTION_JSON):
        mo = json.load(open(MOTION_JSON, encoding="utf-8"))
        check_motion(mo)
        for oid, e in mo["objects"].items():
            for pname, d in e["pieces"].items():
                o = m["buildings"][oid]["objects"]["%s_anim_%s" % (oid, pname)]
                assert all(abs(a - b) < 1e-3 for a, b in zip(o["pivot"], d["pivot"])), (oid, pname, "pivot mismatch")
        assert os.path.exists(LUAU_MOTION) and "GENERATED" in open(LUAU_MOTION, encoding="utf-8").read(200)
    print("[corner] check OK: %d meshes, %d tris in the set, manifest + draft Luau in sync" % (n, m["setTris"]))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        MODE = _argv[0] if _argv else "stats"
        RESULT = main(MODE, _argv[1] if len(_argv) > 1 else "")
        print("[corner] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
