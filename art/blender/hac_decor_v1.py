"""Hatch a City - decoration set v1 (worker B52, M13 Part 2, rows P5 / P6). Report: docs/m13/B52_decor_art.md.
NOT wired into the game: the import recipe and its manifest are DRAFTS in B52_scratch/ (ImportDecor.luau,
DecorManifest.luau); nothing under src/ or studio/ is touched.

Remodels the four legacy decor stand-ins (studio/BuildWorld.luau: flowerbed, hedge, bench, lamp_post) and adds the
Garden Stall booth (the earned-coin decoration vendor), in the house style of the winter / Santa corner sets:
faceted, flat-shaded, one palette colour per face.

  dc_flowerbed     raised timber border, dark soil, 6 leaf clumps, 18 separate blooms in 3 colours   ~6 x 6, < 1.6
  dc_hedge         lumpy two-tone clipped hedge, ends flush so neighbouring cells read as one row    ~7.6 x 2.2 x 2.5
  dc_bench         park bench: separate slats, iron side frames, wooden arm rests                     ~4.5 long, seat 1.5
  dc_lamp_post     stone plinth, slim iron post, lantern (warm glass = <id>_stage1_lights), dark cap  ~7 tall
  dc_garden_stall  timber market stall, sage / cream striped awning, counter with pots and crates,
                   hanging blank sign board (SignFace, see manifest), room for a 5-stud vendor        ~12 x 6.8 x 9.2

Pipeline = hac_winter_v1.py / hac_santa_corner_v1.py: the SHARED kit art/blender/hac_suburban_kit.py is imported
READ-ONLY and re-pointed at runtime (never edited): its 39 suburban palette columns are kept, decor columns appended,
written as art/export/decor_v1/hac_decor_palette.png; mesh prefix rbxasset://HAC/decor_v1/. 1 unit = 1 stud,
origin = base centre (y = 0 is the ground), Blender +Y = Roblox -Z (front), +Z up. Objects per piece: <id>_Base
(+ <id>_stage1_lights: ONE emissive colour `lit_warm`, the window-light convention World.registerLights picks up).

Run HEADLESS only (one job at a time; the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_decor_v1.py -- <mode>
Modes: stats    build + stats + checks
       renders  build + all renders -> evidence/2026-11-18/m13p2/B52_*.png, save .blend; no export
       all      build, export OBJ/FBX, convert .mesh v2.00 + manifest + DRAFT Luau manifest, .blend, all renders
Plain Python 3:
  python art/blender/hac_decor_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs
"""
import os, sys, json, math, random, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "decor_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-18", "m13p2")
BLEND = os.path.join(HERE, "hac_decor_v1.blend")
SCRATCH = os.path.join(PROJ, "B52_scratch")
LUAU = os.path.join(SCRATCH, "DecorManifest.luau")      # DRAFT (studio/ when approved by the lead)
COTTAGE_OBJ = os.path.join(PROJ, "art", "export", "cozy_cottage.obj")   # reference only, never exported
BUILD_JSON = "decor_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_decor_palette.png"
MESH_PREFIX = "rbxasset://HAC/decor_v1/"
FORMAT = "hac-decor-v1/1"
GENERATOR = "art/blender/hac_decor_v1.py"

# ------------------------------------------------------------------ palette: suburban columns 0..38 + decor 39..
# neighbours similar (vault "The Gradient Palette Texture Workflow"); nothing pure white (the ground is snow)
DECOR_COLOURS = [
    ("dc_soil",         "4E3628", False),   # dark bed soil
    ("dc_timber_dark",  "6E4729", False),   # sleeper sides, deck sides, kick boards
    ("dc_timber",       "A8703F", False),   # border sleepers, stall posts / beams / back wall
    ("dc_timber_light", "C9965E", False),   # sleeper tops, counter top, crates
    ("dc_bench_wood",   "BC7C43", False),   # bench slats + arm rests (warmer, more saturated than timber)
    ("dc_pot",          "C9653F", False),   # terracotta pots, baskets
    ("dc_bloom_rose",   "EE5A87", False),
    ("dc_bloom_gold",   "FFC233", False),
    ("dc_bloom_eye",    "F28A1E", False),   # flower centres
    ("dc_bloom_violet", "9063DC", False),
    ("dc_leaf",         "4FA046", False),   # flower leaves, potted plants
    ("dc_leaf_dark",    "2E6E35", False),
    ("dc_hedge_light",  "6BB650", False),   # hedge: lit top lumps
    ("dc_hedge",        "3B8C40", False),   # hedge: sides
    ("dc_hedge_dark",   "275C31", False),   # hedge: core + undersides
    ("dc_sage_dark",    "4C7A50", False),   # stall counter panels, sign frame
    ("dc_awning_sage",  "7DB07A", False),   # awning stripe A
    ("dc_awning_cream", "F1E2BF", False),   # awning stripe B, sign face (cream, never white)
    ("dc_stone",        "AAA196", False),   # lamp plinth top
    ("dc_stone_dark",   "7C746B", False),   # lamp plinth sides
    ("dc_iron",         "353841", False),   # bench frames, lamp post, lantern frame
    ("dc_iron_dark",    "24262D", False),   # lamp cap
    ("dc_gold",         "E0B04A", False),   # finials, hooks, chains
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + DECOR_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9, "the decor set is authored at 1 unit = 1 stud (K.FOOT must stay FOOT_REF)"

# ------------------------------------------------------------------ the set
# id, name, game decor id (None = not a plot decor), template folder under ReplicatedStorage.HAC.Assets, template
# name, tri budget (winter / Santa corner props of similar size: hedge 322, fence 226, sc_lamp 314, pond 404,
# sc_sleigh 1318, wn_gate 1312), castShadow
PIECES = [
    ("dc_flowerbed", "Flower bed", "flowerbed", "Decor", "flowerbed", 500, True),
    ("dc_hedge", "Hedge", "hedge", "Decor", "hedge", 350, True),
    ("dc_bench", "Park bench", "bench", "Decor", "bench", 300, True),
    ("dc_lamp_post", "Lamp post", "lamp_post", "Decor", "lamp_post", 320, True),
    ("dc_garden_stall", "Garden Stall", None, "GardenStall", "garden_stall", 1400, True),
]
PIECE = {p[0]: p for p in PIECES}
SET_BUDGET = 2870

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

EXTRA = {}            # per piece: signFace / collisionBox / vendorSpot (Roblox axes), filled while building


def b2r(p):
    """Blender (x, y, z) -> Roblox (x, z, -y)"""
    return [round(p[0], 4), round(p[2], 4), round(-p[1], 4)]


# ================================================================== Blender side
if IN_BLENDER:
    V = Vector
    rot_xyz = K.rot_xyz
    RAD = math.radians

    def rng_for(bid):
        return random.Random(zlib.crc32(bid.encode()))      # seeded per asset (vault gotchas, nuance 4)

    # -------------------------------------------------------------- small geometry helpers
    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1, cross-section w x h (local Z kept near world up)"""
        p0, p1 = V(p0), V(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def slab(b, x0, x1, y0, y1, z0, z1, mat, top=None):
        """axis box with an optional top colour (12 tris)"""
        return b.prism(K.oct_pts((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, 0), z0, z1, mat, top=top)

    def octa(b, c, r, mat, rz=None):
        bm = b.bm
        C = V(c)
        rz = r * 1.3 if rz is None else rz
        ring = [bm.verts.new(C + V(d)) for d in ((r, 0, 0), (0, r, 0), (-r, 0, 0), (0, -r, 0))]
        top, bot = bm.verts.new(C + V((0, 0, rz))), bm.verts.new(C + V((0, 0, -rz)))
        for i in range(4):
            j = (i + 1) % 4
            b._face((ring[i], ring[j], top), mat)
            b._face((ring[j], ring[i], bot), mat)

    def bloom(b, c, r, mat, up=0.13, down=0.2, eye="dc_bloom_eye", sides=5, rot=0.0, tilt=None):
        """one flower head: a flat 5-sided bipyramid (10 tris) + a 3-sided eye cone (4 tris)"""
        bm = b.bm
        C = V(c)
        R = tilt if tilt is not None else Matrix.Identity(3)
        ring = [bm.verts.new(C + R @ V((r * math.cos(RAD(rot) + 2 * math.pi * i / sides),
                                         r * math.sin(RAD(rot) + 2 * math.pi * i / sides), 0)))
                for i in range(sides)]
        top, bot = bm.verts.new(C + R @ V((0, 0, up))), bm.verts.new(C + R @ V((0, 0, -down)))
        for i in range(sides):
            j = (i + 1) % sides
            b._face((ring[i], ring[j], top), mat)
            b._face((ring[j], ring[i], bot), mat)
        if eye:
            b.cone(C + R @ V((0, 0, up * 0.45)), r * 0.32, up * 0.95, eye, sides=3, R=R, rot=rot)

    def clump(b, c, r, sx=1.0, sy=1.0, sz=0.6, rz=0.0, mat="dc_leaf", under="dc_leaf_dark", cut=-0.1):
        return b.ico(c, r, mat, sub=1, scale_=(sx, sy, sz), R=rot_xyz(z=rz), under=under, cut=cut)

    # -------------------------------------------------------------- pieces
    def b_flowerbed(S, rng):
        """raised timber bed 6 x 6: 4 sleepers + corner posts, soil, 6 leaf clumps, 18 blooms (6 per colour)"""
        b = S.add("Base")
        H, T, E = 0.5, 0.45, 3.0          # sleeper height, thickness, half edge
        slab(b, -E, E, E - T, E, 0.0, H, "dc_timber", top="dc_timber_light")                     # front
        slab(b, -E, E, -E, -E + T, 0.0, H, "dc_timber", top="dc_timber_light")                   # back
        slab(b, -E, -E + T, -E + T, E - T, 0.0, H - 0.04, "dc_timber", top="dc_timber_light")    # sides
        slab(b, E - T, E, -E + T, E - T, 0.0, H - 0.04, "dc_timber", top="dc_timber_light")
        for sx in (-1, 1):
            for sy in (-1, 1):
                cx, cy = sx * (E - 0.3), sy * (E - 0.3)
                slab(b, cx - 0.32, cx + 0.32, cy - 0.32, cy + 0.32, 0.0, H + 0.2, "dc_timber_dark",
                     top="dc_timber_light")
        slab(b, -E + T - 0.02, E - T + 0.02, -E + T - 0.02, E - T + 0.02, 0.05, H - 0.1, "dc_soil", top="dc_soil")
        # clumps: 3 x 2, a drift of one colour per clump (rose, gold, violet each twice)
        cols = ["dc_bloom_rose", "dc_bloom_gold", "dc_bloom_violet", "dc_bloom_violet", "dc_bloom_rose",
                "dc_bloom_gold"]
        k = 0
        for j, y in enumerate((-0.95, 1.0)):
            for i, x in enumerate((-1.55, 0.0, 1.55)):
                cx, cy = x + rng.uniform(-0.12, 0.12), y + rng.uniform(-0.12, 0.12)
                clump(b, (cx, cy, 0.62), 0.92, 1.0, 1.05, 0.5, rng.uniform(0, 72))
                col = cols[k]
                k += 1
                for m in range(3):
                    a = RAD(rng.uniform(0, 360) / 3 + m * 120)
                    rr = 0.5 + rng.uniform(-0.05, 0.08)
                    px, py = cx + rr * math.cos(a), cy + rr * math.sin(a)
                    pz = 0.98 + rng.uniform(0.0, 0.14) - 0.06 * (rr - 0.5)
                    tilt = rot_xyz(x=rng.uniform(-14, 14), y=rng.uniform(-14, 14))
                    bloom(b, (px, py, pz), 0.4, col, rot=rng.uniform(0, 72), tilt=tilt)

    HEDGE_L = 7.9           # 0.1 short of the 8-stud cell: neighbouring hedges meet almost flush (one row)
    HEDGE_PROF = [(-0.88, 0.0), (0.88, 0.0), (0.96, 0.8), (0.93, 1.7), (0.62, 2.28), (-0.62, 2.28), (-0.93, 1.7),
                  (-0.96, 0.8)]   # (y, z) cross-section: straight clipped sides, rounded shoulders, flat-ish top

    def b_hedge(S, rng):
        """clipped but lumpy hedge 7.9 x 2.2 x 2.45: a cross-section ring swept along X through 9 rings whose
        vertices are pushed in / out (seeded), so the sides bulge and the top undulates; faces coloured by their
        slope (top light, sides mid, bottom band dark); 4 low top lumps break the silhouette. The two END rings are
        the exact un-jittered profile, so two hedges side by side close into one continuous row."""
        b = S.add("Base")
        bm = b.bm
        n = 11
        rings = []
        for i in range(n + 1):
            x = -HEDGE_L / 2 + HEDGE_L * i / n
            end = i in (0, n)
            sw = 1.0 if end else 1.0 + 0.07 * math.sin(i * 2.3) + rng.uniform(-0.03, 0.06)
            ring = []
            for k, (y, z) in enumerate(HEDGE_PROF):
                if not end and z > 0.0:
                    dy, dz = y, z - 1.1                              # push away from the section's centre
                    L = math.hypot(dy, dz)
                    push = rng.uniform(-0.08, 0.2) * (1.0 if i % 2 else 0.6)
                    y2, z2 = y * sw + dy / L * push, z + dz / L * push + (rng.uniform(-0.12, 0.06) if z > 2 else 0)
                else:
                    y2, z2 = y * (sw if not end else 1.0), z
                ring.append(bm.verts.new((x, y2, z2)))
            rings.append(ring)

        def colour(vs):
            c = sum((v.co for v in vs), V((0, 0, 0))) / len(vs)
            nrm = (vs[1].co - vs[0].co).cross(vs[2].co - vs[0].co)
            if nrm.dot(c - V((c.x, 0, 1.1))) < 0:
                nrm = -nrm
            nrm.normalize()
            if nrm.z > 0.5:
                return "dc_hedge_light"
            if c.z < 0.75 or nrm.z < -0.3:
                return "dc_hedge_dark"
            return "dc_hedge"
        m = len(HEDGE_PROF)
        for i in range(n):
            A, B = rings[i], rings[i + 1]
            for k in range(m):
                k1 = (k + 1) % m
                quad = (A[k], A[k1], B[k1], B[k])
                b._face(quad, colour(quad))
        b._face(list(reversed(rings[0])), "dc_hedge")
        b._face(list(rings[-1]), "dc_hedge")
        for i in range(6):                                           # shoulder lumps, staggered front / back
            x = -3.1 + 1.24 * i + rng.uniform(-0.15, 0.15)
            sy = 1 if i % 2 == 0 else -1
            clump(b, (x, sy * 0.42, 2.06), 0.68, 1.15, 0.95, 0.6, rng.uniform(-5, 5),
                  mat="dc_hedge_light", under="dc_hedge", cut=0.15)

    def b_bench(S, rng):
        """park bench 4.5 long: 4 seat slats (top 1.5), 3 back slats tilted back, iron side frames, wooden arm rests"""
        b = S.add("Base")
        L = 2.07                                                   # slat half length (ends sit in the frames)
        for y in (0.6, 0.2, -0.2, -0.6):                           # seat slats, gaps 0.12
            slab(b, -L, L, y - 0.14, y + 0.14, 1.36, 1.5, "dc_bench_wood")
        tilt = RAD(14)
        for z in (1.92, 2.38, 2.84):                               # back slats
            y = -0.86 - (z - 1.6) * math.tan(tilt)
            b.box((0, y, z), (2 * L, 0.12, 0.3), "dc_bench_wood", rot_xyz(x=-14))
        for sx in (-1, 1):
            x = sx * 2.08
            w = 0.16
            beam(b, (x, 0.62, 0.04), (x, 0.58, 1.36), w, w, "dc_iron")          # front leg
            beam(b, (x, -0.66, 0.04), (x, -0.62, 1.36), w, w, "dc_iron")        # rear leg
            beam(b, (x, -0.66, 1.3), (x, -1.32, 3.06), w, w, "dc_iron")         # back upright
            beam(b, (x, 0.78, 1.28), (x, -0.8, 1.28), w, 0.14, "dc_iron")       # seat rail
            beam(b, (x, 0.6, 1.36), (x, 0.6, 2.18), w, w, "dc_iron")            # arm post
            xa, xb = sorted((x - 0.09 * sx, x + 0.17 * sx))
            slab(b, xa, xb, -0.85, 0.82, 2.16, 2.3, "dc_bench_wood")                  # arm rest
        beam(b, (0, 0.7, 1.28), (0, -0.74, 1.28), 0.14, 0.12, "dc_iron")         # centre rail under the seat
        beam(b, (0, -0.86, 1.62), (0, -1.28, 3.0), 0.14, 0.1, "dc_iron")         # centre back strap

    def b_lamp_post(S, rng):
        """stone plinth, slim iron post with collars, square lantern (glass = stage1_lights), dark pyramid cap"""
        b, lit = S.add("Base"), S.add("stage1_lights")
        b.cbox(0, 0, 1.5, 1.5, 0.0, 0.45, "dc_stone_dark", c=0.18, top="dc_stone")
        b.cbox(0, 0, 1.1, 1.1, 0.45, 0.85, "dc_stone_dark", c=0.14, top="dc_stone")
        b.cyl((0, 0, 0.85), 0.34, 0.55, "dc_iron", sides=6, r2=0.24)            # base collar
        b.cyl((0, 0, 1.38), 0.19, 4.0, "dc_iron", sides=6, r2=0.17)             # post
        b.cyl((0, 0, 3.2), 0.26, 0.16, "dc_iron", sides=6)                     # collar
        b.cyl((0, 0, 5.2), 0.2, 0.32, "dc_iron", sides=6, r2=0.38)              # flare under the lantern
        slab(b, -0.56, 0.56, -0.56, 0.56, 5.5, 5.64, "dc_iron")                  # lantern floor
        for sx in (-1, 1):
            for sy in (-1, 1):
                slab(b, sx * 0.47 - 0.07, sx * 0.47 + 0.07, sy * 0.47 - 0.07, sy * 0.47 + 0.07, 5.64, 6.62, "dc_iron")
        slab(b, -0.62, 0.62, -0.62, 0.62, 6.62, 6.76, "dc_iron")                 # lantern roof plate
        b.cone((0, 0, 6.76), 0.98, 0.58, "dc_iron_dark", sides=4, rot=45)        # cap (square pyramid)
        octa(b, (0, 0, 7.42), 0.12, "dc_gold", rz=0.12)                          # finial
        slab(lit, -0.43, 0.43, -0.43, 0.43, 5.64, 6.62, "lit_warm")              # warm glass (glows at night)

    def b_garden_stall(S, rng):
        """timber market stall 12 x 6.8 x ~9.2: deck, 4 posts, sage / cream striped awning sloping to the street
        (front = +Y), scalloped valance, counter with pots, flower crates, back wall with shelves, hanging baskets,
        a blank sign board hung from a crossbar between the front posts. The vendor stands on the deck behind the
        counter (vendorSpot)."""
        b = S.add("Base")
        # deck
        slab(b, -5.6, 5.6, -3.0, 2.2, 0.0, 0.3, "dc_timber_dark", top="dc_timber")
        # awning plane: z_top(y) from the back (y -3.4, 8.15) to the front (y 3.2, 7.05); the valance bottom (6.5)
        # stays above a street camera's line to the vendor's face
        YB, YF, ZB, ZF, TH = -3.4, 3.2, 8.15, 7.05, 0.12

        def zt(y):
            return ZB + (ZF - ZB) * (y - YB) / (YF - YB)
        # posts
        for sx in (-1, 1):
            x = sx * 5.2
            slab(b, x - 0.23, x + 0.23, 1.57, 2.03, 0.3, 9.1, "dc_timber")       # front posts pierce the awning
            slab(b, x - 0.23, x + 0.23, -2.83, -2.37, 0.3, zt(-2.6) - TH, "dc_timber")
            octa(b, (x, 1.8, 9.26), 0.2, "dc_gold", rz=0.18)
            beam(b, (x, 1.8, zt(1.8) - TH - 0.15), (x, -2.6, zt(-2.6) - TH - 0.15), 0.26, 0.3, "dc_timber")
        slab(b, -5.2, 5.2, 1.65, 1.95, zt(1.8) - TH - 0.32, zt(1.8) - TH - 0.02, "dc_timber")   # front beam
        slab(b, -5.2, 5.2, -2.75, -2.45, zt(-2.6) - TH - 0.32, zt(-2.6) - TH - 0.02, "dc_timber")  # back beam
        # awning stripes (8 x 1.5) + pointed valance flaps
        n = 8
        for i in range(n):
            x0, x1 = -6.0 + 1.5 * i, -6.0 + 1.5 * (i + 1)
            col = "dc_awning_sage" if i % 2 == 0 else "dc_awning_cream"
            prof = [(YB, ZB), (YF, ZF), (YF, ZF - TH), (YB, ZB - TH)]
            b.prism_x(prof, x0, x1, col)
            xm = (x0 + x1) / 2
            flap = [(x0, ZF), (x1, ZF), (x1, ZF - 0.32), (xm, ZF - 0.55), (x0, ZF - 0.32)]
            b.prism_y(flap, YF - 0.06, YF + 0.02, col)
        # counter
        slab(b, -3.8, 3.8, 0.9, 2.1, 0.3, 2.6, "dc_sage_dark")
        slab(b, -4.0, 4.0, 0.72, 2.3, 2.6, 2.84, "dc_timber_dark", top="dc_timber_light")
        slab(b, -3.8, 3.8, 2.08, 2.2, 0.3, 0.62, "dc_timber_dark")                 # kick board
        for x in (-3.65, -1.85, 0.0, 1.85, 3.65):                                   # front battens
            slab(b, x - 0.13, x + 0.13, 2.08, 2.18, 0.62, 2.6, "dc_timber")
        # potted plants on the counter (centre left clear for the vendor's hands)

        def pot(x, y, z, r=0.34, h=0.5, cols=("dc_bloom_rose", "dc_bloom_gold")):
            b.cyl((x, y, z), r, h, "dc_pot", sides=6, r2=r * 1.25)
            clump(b, (x, y, z + h + 0.22), r * 1.5, 1.0, 1.0, 0.85, rng.uniform(0, 72))
            for m, c in enumerate(cols):
                a = RAD(rng.uniform(0, 60) + 180 * m)
                bloom(b, (x + 0.28 * math.cos(a), y + 0.28 * math.sin(a), z + h + 0.62), 0.3, c, eye=None,
                      rot=rng.uniform(0, 72))
        pot(-3.1, 1.5, 2.84, cols=("dc_bloom_rose", "dc_bloom_violet"))
        pot(-1.8, 1.45, 2.84, r=0.28, h=0.42, cols=("dc_bloom_gold",))
        pot(2.9, 1.5, 2.84, cols=("dc_bloom_violet", "dc_bloom_gold"))
        # flower crates: one each side of the counter on the deck, one on the ground in front

        def crate(x, y, z, rz, cols):
            R = rot_xyz(z=rz)
            b.box((x, y, z + 0.42), (1.15, 1.25, 0.84), "dc_timber_light", R)
            b.box((x, y, z + 0.5), (1.2, 1.3, 0.14), "dc_timber_dark", R)
            clump(b, (x, y, z + 0.9), 0.62, 0.95, 1.05, 0.55, rz)
            for m, c in enumerate(cols):
                a = RAD(rz + 120 * m + 30)
                bloom(b, (x + 0.33 * math.cos(a), y + 0.33 * math.sin(a), z + 1.18), 0.32, c, eye=None,
                      rot=rng.uniform(0, 72))
        crate(-4.6, 0.85, 0.3, 4, ("dc_bloom_gold", "dc_bloom_rose", "dc_bloom_gold"))
        crate(4.6, 0.85, 0.3, -5, ("dc_bloom_rose", "dc_bloom_violet", "dc_bloom_rose"))
        crate(-2.4, 2.95, 0.0, 10, ("dc_bloom_violet", "dc_bloom_gold", "dc_bloom_violet"))
        # back wall + 2 shelves + small pots
        slab(b, -5.0, 5.0, -2.95, -2.75, 0.3, zt(-2.85) - TH, "dc_timber")
        for z in (3.3, 4.9):
            slab(b, -4.6, 4.6, -2.75, -2.2, z - 0.12, z, "dc_timber_dark", top="dc_timber_light")
        for x, z, c in ((-3.4, 3.3, "dc_bloom_gold"), (-1.0, 4.9, "dc_bloom_rose"), (1.4, 3.3, "dc_bloom_violet"),
                        (3.5, 4.9, "dc_bloom_gold")):
            b.cyl((x, -2.48, z), 0.24, 0.36, "dc_pot", sides=5, r2=0.3)
            clump(b, (x, -2.48, z + 0.5), 0.36, 1.0, 1.0, 0.9, rng.uniform(0, 72))
            bloom(b, (x, -2.4, z + 0.78), 0.24, c, eye=None, rot=rng.uniform(0, 72))
        # hanging baskets under the awning overhang
        for sx in (-1, 1):
            x, y = sx * 4.3, 2.6
            slab(b, x - 0.04, x + 0.04, y - 0.04, y + 0.04, 6.45, zt(y) - TH + 0.02, "dc_gold")
            b.cyl((x, y, 5.95), 0.3, 0.5, "dc_pot", sides=6, r2=0.46)
            clump(b, (x, y, 6.5), 0.5, 1.0, 1.0, 0.7, rng.uniform(0, 72))
            for m, c in enumerate(("dc_bloom_rose", "dc_bloom_gold")):
                a = RAD(90 * sx + 180 * m + 40)
                bloom(b, (x + 0.3 * math.cos(a), y + 0.3 * math.sin(a), 6.72), 0.26, c, eye=None)
        # sign: crossbar between the front posts, 2 chains, framed board with a blank cream face (front = +Y);
        # the board's bottom (7.36) clears the awning top under it (7.28 at y 1.8)
        slab(b, -5.0, 5.0, 1.68, 1.92, 8.84, 9.08, "dc_timber_dark", top="dc_timber")
        for x in (-1.6, 1.6):
            slab(b, x - 0.05, x + 0.05, 1.75, 1.85, 8.62, 8.86, "dc_gold")
        slab(b, -2.2, 2.2, 1.7, 1.9, 7.36, 8.66, "dc_sage_dark")
        face_y0, face_y1, fz0, fz1 = 1.9, 1.95, 7.41, 8.61
        slab(b, -2.0, 2.0, face_y0 - 0.02, face_y1, fz0, fz1, "dc_awning_cream")
        EXTRA["dc_garden_stall"] = {
            "signFace": {"centre": b2r((0.0, face_y1 + 0.025, (fz0 + fz1) / 2)), "size": [4.0, round(fz1 - fz0, 3), 0.05],
                         "face": "Front", "note": "invisible Part for the SurfaceGui; its Front (-Z) face is the board"},
            "collisionBox": {"centre": b2r((0.0, -0.4, 1.45)), "size": [11.2, 2.9, 5.2],
                             "note": "deck + counter + back wall volume (x +-5.6, Roblox z -2.2..3.0), up to y 2.9"},
            "vendorSpot": {"position": b2r((0.0, -0.7, 0.3)), "facing": "-Z",
                           "note": "on the deck (top y 0.3) behind the counter; 3.6 studs of depth between counter "
                                   "and back wall; awning underside above it is about 7.6"},
        }

    BUILD_FN = {"dc_flowerbed": b_flowerbed, "dc_hedge": b_hedge, "dc_bench": b_bench, "dc_lamp_post": b_lamp_post,
                "dc_garden_stall": b_garden_stall}
    assert set(BUILD_FN) == set(PIECE)

    # -------------------------------------------------------------- build / stats
    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_decor"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for bid, name, did, folder, tname, budget, shadow in PIECES:
            coll = bpy.data.collections.new(bid)
            sc.collection.children.link(coll)
            S = K.Parts(bid)
            BUILD_FN[bid](S, rng_for(bid))
            objs = []
            for bld, meta in S.parts:
                if bld.tris() == 0:
                    bld.bm.free()
                    continue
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
        for bid, name, did, folder, tname, budget, shadow in PIECES:
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            objs = {}
            for ob, meta in info[bid]:
                t, lo, hi = K._ob_stats(ob)
                objs[ob.name] = t
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            size = [round(HI[0] - LO[0], 2), round(HI[2], 2), round(HI[1] - LO[1], 2)]   # Roblox X, Y(top), Z
            centre = [round((HI[0] + LO[0]) / 2, 2), round(-(HI[1] + LO[1]) / 2, 2)]       # Roblox x, z
            good = T <= budget and LO[2] >= -1e-6
            ok = ok and good
            total += T
            out[bid] = {"tris": T, "budget": budget, "parts": len(info[bid]), "sizeXYZ": size, "bottom": round(LO[2], 3),
                        "centreXZ": centre, "ok": good, "objects": objs}
            print("[decor] %-16s tris %4d/%4d parts %d size X %5.2f  Y %5.2f  Z %5.2f  bottom %5.2f centre %s %s" % (
                bid, T, budget, len(info[bid]), size[0], size[1], size[2], LO[2], centre, "OK" if good else "OVER"))
        print("[decor] set total tris %d / %d" % (total, SET_BUDGET))
        ok = ok and total <= SET_BUDGET
        return out, ok, total

    # -------------------------------------------------------------- export (OBJ + FBX + build json)
    def export(sc, info):
        objdir, fbxdir = os.path.join(EXPORT, "obj"), os.path.join(EXPORT, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build_info = {"format": "hac-decor-v1-build/1", "generator": GENERATOR, "kit": "art/blender/hac_suburban_kit.py",
                      "kitVersion": K.KIT_VERSION, "blender": bpy.app.version_string,
                      "palette": {"file": PALETTE_FILE, "size": [K.TEX, K.TEX], "columns": K.COLS,
                                  "column_px": K.COLW, "colours": K.palette_rows()},
                      "pieces": {}}
        for bid, name, did, folder, tname, budget, shadow in PIECES:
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
            e = {"name": name, "decorId": did, "folder": folder, "template": tname, "budget": budget,
                 "castShadow": shadow, "obj": "obj/%s.obj" % bid, "fbx": "fbx/%s.fbx" % bid, "objects": {},
                 "extra": EXTRA.get(bid, {})}
            for ob, meta in info[bid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                if emissive:
                    assert len(cols) == 1, (ob.name, "an emissive object must be one colour", cols)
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

    def flat(name, hexcol):
        return K.flat_material(name, lin(hexcol))

    GROUND = {"snow": ("E6ECF3", "D3E6D8", "C8DFCD"), "grass": ("74AD52", "8DC765", "84BE5D")}

    def scene_for(name, res, ground="snow", samples=32):
        sc = K.new_render_scene(name, res)
        floor = [o for o in sc.collection.objects if o.name.startswith(name + "_floor")][0]   # .001 on re-runs
        floor.data.materials[0] = flat("g_%s_out" % ground, GROUND[ground][0])
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        return sc

    def plot_floor(sc, ground, n=8, cell=8.0, cx=0.0, cy=0.0, lines=True):
        """the plot floor: n x n cells, faint checker (cells visible as in the Build view's grid)"""
        a, c = GROUND[ground][1], GROUND[ground][2]
        me = bpy.data.meshes.new("plot")
        verts, faces, mi = [], [], []
        h = n * cell / 2
        for i in range(n):
            for j in range(n):
                x0, y0 = cx - h + i * cell, cy - h + j * cell
                k = len(verts)
                g = 0.12 if lines else 0.0
                verts += [(x0 + g, y0 + g, 0.0), (x0 + cell - g, y0 + g, 0.0), (x0 + cell - g, y0 + cell - g, 0.0),
                          (x0 + g, y0 + cell - g, 0.0)]
                faces.append((k, k + 1, k + 2, k + 3))
                mi.append((i + j) % 2)
        # grout (cell lines) under the cells
        k = len(verts)
        verts += [(cx - h, cy - h, -0.01), (cx + h, cy - h, -0.01), (cx + h, cy + h, -0.01), (cx - h, cy + h, -0.01)]
        faces.append((k, k + 1, k + 2, k + 3))
        mi.append(2)
        me.from_pydata(verts, [], faces)
        for m in (flat("g_%s_a" % ground, a), flat("g_%s_b" % ground, c),
                  flat("g_%s_line" % ground, "AFC7B6" if ground == "snow" else "6A9F4C")):
            me.materials.append(m)
        for p, m in zip(me.polygons, mi):
            p.material_index = m
        ob = bpy.data.objects.new("plot", me)
        sc.collection.objects.link(ob)
        return ob

    def avatar(sc, x, y, z=0.0, rz=0.0, col="7F93B4"):
        """a 5-stud blocky avatar proxy (default Roblox avatar size), not exported"""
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
        """reference cottage (art/export/cozy_cottage.obj, base object only), scaled the way Grid.fitModel does
        (Config art.fit 7.7: widest reach from the pivot -> 3.85, cap 1.4) -> factor 1.132; never exported"""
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
        ob.data.transform(ob.matrix_world)          # the importer puts the axis conversion on the object: bake it
        ob.matrix_world = Matrix.Identity(4)
        pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
        reach = max(max(abs(p.x) for p in pts), max(abs(p.y) for p in pts))
        f = min(3.85 / reach, 1.4)
        ob.data.transform(Matrix.Scale(f, 4))
        ob["hac_group"] = "Base"
        ob["hac_rest_loc"] = [0.0, 0.0, 0.0]
        ob["fit_factor"] = f
        for m in ob.data.materials:
            if m and m.node_tree:
                for nd in m.node_tree.nodes:
                    if nd.type == "BSDF_PRINCIPLED":
                        if "Roughness" in nd.inputs:
                            nd.inputs["Roughness"].default_value = 0.8
                        if "Specular IOR Level" in nd.inputs:
                            nd.inputs["Specular IOR Level"].default_value = 0.2
        print("[decor] reference cottage reach %.2f -> fit factor %.3f" % (reach, f))
        return coll

    def close_render(bid, path, dist, elev=30.0, az=-38.0, tz=None, ground="snow", res=(1200, 1000), extra=None):
        sc = scene_for("r_close", res, ground)
        plot_floor(sc, ground, n=2 if bid != "dc_garden_stall" else 3, cell=8.0)
        K.place_copy(sc, bid, 0, 0, 0)
        if extra:
            extra(sc)
        st = LAST_STATS[bid]
        tz = tz if tz is not None else st["sizeXYZ"][1] * 0.42
        e, a = RAD(elev), RAD(az)
        loc = (dist * math.cos(e) * math.sin(a), dist * math.cos(e) * math.cos(a), tz + dist * math.sin(e))
        look_cam(sc, loc, (0, 0, tz), lens=50)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def closeups():
        out = []
        out.append(close_render("dc_flowerbed", os.path.join(EVID, "B52_flowerbed_close.png"), 15.0, elev=38))
        out.append(close_render("dc_hedge", os.path.join(EVID, "B52_hedge_close.png"), 16.0, elev=30,
                                extra=lambda sc: K.place_copy(sc, "dc_hedge", -8.0, 0, 0)))
        out.append(close_render("dc_bench", os.path.join(EVID, "B52_bench_close.png"), 12.0, elev=26, az=-34,
                                extra=lambda sc: avatar(sc, 4.6, -0.6, 0.0, 0)))
        out.append(close_render("dc_lamp_post", os.path.join(EVID, "B52_lamp_post_close.png"), 17.0, elev=24,
                                extra=lambda sc: avatar(sc, 2.4, 0.2, 0.0, 0)))
        out.append(close_render("dc_garden_stall", os.path.join(EVID, "B52_garden_stall_close.png"), 30.0, elev=18,
                                az=-30, tz=4.0, res=(1400, 1000),
                                extra=lambda sc: avatar(sc, 0.0, -0.7, 0.3, 0, col="4F7FD8")))
        out.append(close_render("dc_garden_stall", os.path.join(EVID, "B52_garden_stall_close_grass.png"), 30.0,
                                elev=34, az=28, tz=4.0, ground="grass", res=(1400, 1000),
                                extra=lambda sc: avatar(sc, 0.0, -0.7, 0.3, 0, col="4F7FD8")))
        return out

    # the game's Build view (Config camera: pitch 51.95 deg landscape, FieldOfView 70 vertical, no yaw, looking toward
    # Roblox -Z = Blender +Y; World turns placed models 180 deg so their fronts face the porch / camera). Here: the
    # camera sits on Blender +Y looking -Y and the models are NOT turned: the same picture.
    PITCH, VFOV, RES_BUILD = 51.95, 70.0, (1688, 780)

    def build_cam(half=32.0, top=7.0, fill=0.86):
        """closest camera at the Build pitch whose view holds the whole 8 x 8 plot (+ 7-stud tall things) inside
        `fill` of the frame, the plot centred vertically (as Land.fitInRect centres the land in its free rectangle)"""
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
            lo, hi = -40.0, 40.0                          # bisection on the target's y: centre the plot vertically
            for _ in range(40):
                mid = (lo + hi) / 2
                res = ndc(V((0, mid, 0)) - f * d)
                if res is None:
                    break
                ys, xs = res
                if (max(ys) + min(ys)) / 2 > 0:            # plot sits high in the frame: aim further away (-y)
                    hi = mid
                else:
                    lo = mid
            res = ndc(V((0, (lo + hi) / 2, 0)) - f * d)
            if res and max(res[0]) - min(res[0]) <= 2 * fill and max(abs(x) for x in res[1]) <= fill:
                T = V((0, (lo + hi) / 2, 0))
                return T - f * d, T
            d += 0.25
        raise RuntimeError("no camera distance")

    def buildcam_sheet(ground, path):
        """an 8 x 8 plot at the Build-view pitch / FOV: row 2 = cottage, flowerbed, bench, lamp post; row 3 = four
        hedges in a row; far row 6 = the same four again (far-row readability)"""
        sc = scene_for("r_build", RES_BUILD, ground)
        plot_floor(sc, ground)
        import_cottage()

        def cell(i, j):     # i = column 0..7 (left -> right in the image), j = row 0 (nearest camera) .. 7
            return (28.0 - 8.0 * i, 28.0 - 8.0 * j)      # camera on +Y looking -Y: image left = world +X
        row = [("ref_cottage", 2), ("dc_flowerbed", 3), ("dc_bench", 4), ("dc_lamp_post", 5)]
        for bid, i in row:
            x, y = cell(i, 2)
            K.place_copy(sc, bid if bid != "ref_cottage" else "ref_cottage", x, y, 0)
        for i in range(2, 6):
            x, y = cell(i, 3)
            K.place_copy(sc, "dc_hedge", x, y, 0)
        far = [("dc_flowerbed", 2), ("dc_bench", 3), ("dc_lamp_post", 4), ("ref_cottage", 5)]
        for bid, i in far:
            x, y = cell(i, 6)
            K.place_copy(sc, bid, x, y, 0)
        x, y = cell(6, 2)
        K.place_copy(sc, "dc_flowerbed", x, y, 0)
        x, y = cell(1, 4)
        K.place_copy(sc, "dc_lamp_post", x, y, 0)
        C, T = build_cam()
        co = look_cam(sc, C, T, vfov=VFOV)      # C = target - forward * d: exactly the Build pitch
        print("[decor] build camera at %s looking at %s (distance %.1f)" % (tuple(round(v, 2) for v in C),
                                                                           tuple(round(v, 2) for v in T), (C - T).length))
        K.do_render(sc, path)
        # crop: same camera position, narrower FOV aimed at the near rows (rows 2-3) = a 2.6x zoom of the same view
        co.data.angle_y = RAD(VFOV / 2.6)
        co.rotation_euler = (V((0, 10.0, 0.6)) - C).normalized().to_track_quat("-Z", "Y").to_euler()
        K.do_render(sc, os.path.splitext(path)[0] + "_crop.png")
        bpy.data.scenes.remove(sc)
        return path

    # ---------- old stand-ins, reconstructed from studio/BuildWorld.luau (Roblox part sizes / CFrames) and scaled
    # by the factor Grid.fitModel gives them in game (Config art: decorFit 7.7, decorMaxUp 1.25, never below 1)
    OLD = {
        "flowerbed": [("box", (0, 0.3, 0), (5, 0.6, 3), "704C30"), ("ball", (-1.5, 1.1, 0), 1.2, "FF5CA0"),
                      ("ball", (0, 1.1, 0), 1.2, "FFD640"), ("ball", (1.5, 1.1, 0), 1.2, "FFFFFF")],
        "lamp_post": [("box", (0, 2.5, 0), (0.5, 5, 0.5), "32323C"), ("neon", (0, 5.4, 0), 1.3, "FFAA4A")],
        "bench": [("box", (0, 1.2, 0), (4, 0.4, 1.4), "B07C48"), ("box", (0, 2.1, -0.55), (4, 1.4, 0.3), "B07C48"),
                  ("box", (-1.6, 0.5, 0), (0.4, 1, 1.2), "32323C"), ("box", (1.6, 0.5, 0), (0.4, 1, 1.2), "32323C")],
        "hedge": [("box", (0, 1.2, 0), (6.5, 2.4, 2), "288C46")],
    }

    def old_factor(parts):
        reach = 0.0
        for kind, c, s, h in parts:
            half = (s[0] / 2, s[2] / 2) if kind == "box" else (s / 2, s / 2)
            reach = max(reach, abs(c[0]) + half[0], abs(c[2]) + half[1])
        return max(1.0, min(3.85 / reach, 1.25))

    def old_model(sc, did, x, y):
        parts = OLD[did]
        f = old_factor(parts)
        for kind, c, s, h in parts:
            me = bpy.data.meshes.new("old")
            bm = bmesh.new()
            loc = V((c[0], -c[2], c[1])) * f          # Roblox -> Blender
            if kind == "box":
                bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(loc, None, (s[0] * f, s[2] * f, s[1] * f)))
            else:
                bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=s * f / 2,
                                          matrix=Matrix.Translation(loc))
            bm.to_mesh(me)
            bm.free()
            for pl in me.polygons:
                pl.use_smooth = kind != "box"
            me.materials.append(K.flat_material("old_" + h, lin(h), emit=(kind == "neon")))
            ob = bpy.data.objects.new("old_" + did, me)
            ob.location = (x, y, 0)
            sc.collection.objects.link(ob)
        return f

    def old_vs_new(path):
        sc = scene_for("r_ovn", (1800, 1000), "snow")
        plot_floor(sc, "snow", n=4, cell=8.0, cx=0, cy=0)
        ids = [("flowerbed", "dc_flowerbed"), ("hedge", "dc_hedge"), ("bench", "dc_bench"),
               ("lamp_post", "dc_lamp_post")]
        facs = {}
        for k, (did, bid) in enumerate(ids):
            x = 12.0 - 8.0 * k                     # camera on +Y: image left = world +X
            facs[did] = old_model(sc, did, x, -4.0)   # far row (top of the image) = OLD
            K.place_copy(sc, bid, x, 4.0, 0)            # near row (bottom) = NEW
        K.label(sc, "old stand-ins (as fit-scaled in game)", 0, -10.0, 36, 0.8, z=4.2)   # upright, behind the row
        lb2 = K.label(sc, "new decor_v1 (authored size, factor 1)", 0, 8.6, 32, 0.8, z=0.05)
        lb2.rotation_euler = (RAD(0), 0, RAD(180))
        e = RAD(36)
        d = 50.0
        look_cam(sc, (0, d * math.cos(e), d * math.sin(e) + 1.0), (0, 0.6, 1.4), lens=50)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return facs

    def renders():
        os.makedirs(EVID, exist_ok=True)
        out = closeups()
        out.append(buildcam_sheet("snow", os.path.join(EVID, "B52_buildcam_snow.png")))
        out.append(buildcam_sheet("grass", os.path.join(EVID, "B52_buildcam_grass.png")))
        facs = old_vs_new(os.path.join(EVID, "B52_old_vs_new.png"))
        print("[decor] old stand-in fit factors", facs)
        return out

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
        result = {"ok": ok, "total": total, "stats": {b: {k: st[b][k] for k in ("tris", "sizeXYZ", "bottom",
                                                                               "centreXZ", "ok")} for b in st},
                  "extra": EXTRA}
        if mode == "stats":
            return result
        assert ok, "a piece is over budget / below ground"
        if mode == "all":
            export(sc, info)
            convert()
        save_blend()
        result["renders"] = renders()
        save_blend()
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def convert():
    """OBJ -> .mesh v2.00 (36-byte vertices + UVs, every file self-checked with the kit's checks), manifest.json and
    the DRAFT Luau manifest B52_scratch/DecorManifest.luau"""
    base = K._load_rbx_tool()
    build = json.load(open(os.path.join(EXPORT, BUILD_JSON), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    rbx = os.path.join(EXPORT, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh") and old.startswith("dc_"):
            os.remove(os.path.join(rbx, old))
    man = {"format": FORMAT, "theme": "decor", "generator": "%s + %s (read-only, re-pointed) (Blender %s)" % (
        build["generator"], build["kit"], build["blender"]),
        "axes": ("Roblox axes, studs: +Y up; origin = base centre at ground level (Y 0, nothing below); front = -Z "
                 "(Blender +Y); geometry is stored relative to the piece origin (1 x 1 x 1 holder parts at the origin)"),
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                    for c in build["palette"]["colours"]],
        "order": [p[0] for p in PIECES], "pieces": {}}
    total, nfiles = 0, 0
    for bid, e in build["pieces"].items():
        objects, _, V_, T_, N_ = base.read_obj(os.path.join(EXPORT, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
        out = {"name": e["name"], "decorId": e["decorId"], "folder": e["folder"], "template": e["template"],
               "budget": e["budget"], "castShadow": e["castShadow"], "objects": {}}
        out.update(e["extra"])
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
            vol = K.signed_volume(path)
            assert vol > 0, (oname, "inward winding / negative volume", vol)
            uvs, rfaces = K.read_mesh_uvs(path)
            used = {int(uvs[i][0] * ncols) for f in rfaces for i in f}
            assert used == {pal[m]["column"] for _, m in faces}, (oname, used)
            lo, hi = info["bbox_min"], info["bbox_max"]
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
            tot += info["faces"]
            hx = pal[meta["colours"][0]]["hex"].lstrip("#")
            out["objects"][oname] = {"mesh": oname + ".mesh", "group": meta["group"], "tris": info["faces"],
                                     "verts": info["verts"], "bbox": [lo, hi], "size": info["size"],
                                     "pivot": [0, 0, 0], "emissive": meta["emissive"], "colours": meta["colours"],
                                     "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
            nfiles += 1
        assert tot <= e["budget"], (bid, "tris", tot, e["budget"])
        assert LO[1] >= -1e-3, (bid, "below ground", LO[1])
        assert any(o["group"] == "Base" for o in out["objects"].values()), bid
        assert all(o["emissive"] for o in out["objects"].values() if o["group"] == "stage1_lights"), bid
        out.update({"tris": tot, "parts": len(out["objects"]), "bbox": [[round(v, 3) for v in LO],
                                                                        [round(v, 3) for v in HI]],
                    "size": [round(h - l, 3) for l, h in zip(LO, HI)]})
        man["pieces"][bid] = out
        total += tot
        print("  %-16s tris %4d/%4d parts %d size %s" % (bid, tot, e["budget"], out["parts"], out["size"]))
    assert total <= SET_BUDGET, total
    man["totalTris"] = total
    with open(os.path.join(EXPORT, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(os.path.dirname(LUAU), exist_ok=True)
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_decor_v1.py from art/export/decor_v1/manifest.json. Do not "
                 "hand-edit. DRAFT (M13P2 B52): move to studio/DecorManifest.luau when approved.\n")
        fh.write("return [==[" + compact + "]==]\n")
    print("[decor] wrote %d .mesh files, total %d tris" % (nfiles, total))
    check()
    return man


def check():
    """re-read every .mesh in the manifest and re-assert counts, winding, UV columns, budgets, Luau in sync"""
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
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "DecorManifest.luau out of sync"
    print("[decor] check OK: %d meshes, %d tris, manifest + draft Luau in sync" % (n, total))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[decor] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
