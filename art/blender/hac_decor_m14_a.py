"""Hatch a City - M14 decoration set A (worker DA1, M14 Part 4, contract section 5a). Report: docs/m14/DA1_decor_art_a.md.
List: docs/m14/D3_new_decorations_list.md (FIXED by the lead). Art B (lights + winter) is DA2's separate script
art/blender/hac_decor_m14_b.py: nothing is shared or imported between the two.

The GARDEN and STREET decorations of the fixed list, in the style of art/blender/hac_decor_v1.py (B52): faceted,
flat-shaded, one palette colour per face; 1 unit = 1 stud; origin = base centre at ground level (z 0, nothing below);
Blender +Y = Roblox -Z = the piece's front; every piece inside ONE cell: |x|, |y| <= 3.8 (0.95 x 8 studs).

  NEW (meshes made here)                                                          tri target (D3)
  dc_tulip_planter    long timber box of red and yellow tulips                     400
  dc_bird_bath        stone pedestal bowl, pale-blue water, a small blue bird      260
  dc_topiary_ball     clipped green ball on a stem in a terracotta pot             300
  dc_rose_arch        cream wooden garden arch twined with pink roses              450
  dc_picnic_table     wooden table with two attached benches, a pot of flowers     280
  dc_little_fountain  two-tier round stone fountain, pale-blue water               450
  dc_bike_rack        two iron hoops with one parked teal bicycle                  320
  dc_flower_cart      two-wheeled wooden hand cart full of potted flowers          480
  REUSE (rebuilt)
  dc_picket_fence     wn_fence (hac_winter_v1.py b_fence) re-run at L = 7.6: 3 posts, 2 rails, 6 pointed
                      pickets, the snow line on the rails and post tops (kept from the winter source)   160
  REUSE (no new mesh; manifest entries only, pointing at art/export/winter_v1, its own palette)
  round_shrub         wn_bush_Base.mesh   at scale 1.5                                                 120
  small_pine          wn_pine_s_Base.mesh at scale 1.0                                                 208

Palette = decor_v1's 62 columns UNCHANGED (kit 0..38 + B52's 23 decor colours, asserted against decor_v1's manifest)
+ 2 snow columns (the winter kit's snow / snow shade) = 64 of 64 columns, written as
art/export/decor_m14_a/hac_decor_m14a_palette.png. The kit art/blender/hac_suburban_kit.py is imported READ-ONLY and
re-pointed at runtime (never edited), exactly as hac_decor_v1.py does.

Run HEADLESS only (the build wipes the scene; safe to run beside another Blender job):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_decor_m14_a.py -- <mode>
Modes: stats    build + stats + checks
       renders  build + all renders -> evidence/2026-11-20/m14/DA1/; no export
       all      build, export OBJ/FBX, convert .mesh v2.00 + manifest.json + studio/DecorManifestM14A.luau, renders
Plain Python 3:
  python art/blender/hac_decor_m14_a.py --check     re-read every .mesh and re-assert budgets / cell / winding / UVs
"""
import os, sys, json, math, random, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

SET = "decor_m14_a"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "DA1")
LUAU = os.path.join(PROJ, "studio", "DecorManifestM14A.luau")
BUILD_JSON = "decor_m14a_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_decor_m14a_palette.png"
MESH_PREFIX = "rbxasset://HAC/%s/" % SET
FORMAT = "hac-decor-v2/1"
GENERATOR = "art/blender/hac_decor_m14_a.py"
DECOR_V1 = os.path.join(PROJ, "art", "export", "decor_v1")
WINTER = os.path.join(PROJ, "art", "export", "winter_v1")
CELL = 8.0
HALF = 3.8                      # 0.95 cell / 2: nothing may reach past |x| or |z| 3.8 (Footprint.luau:67)
CEILING = 1.2                   # hard ceiling = 20 % over the D3 target

# ------------------------------------------------------------------ palette: decor_v1 columns 0..61 + 2 snow
DECOR_V1_COLOURS = [                 # copied from hac_decor_v1.py (B52); asserted against decor_v1/manifest.json
    ("dc_soil", "4E3628", False), ("dc_timber_dark", "6E4729", False), ("dc_timber", "A8703F", False),
    ("dc_timber_light", "C9965E", False), ("dc_bench_wood", "BC7C43", False), ("dc_pot", "C9653F", False),
    ("dc_bloom_rose", "EE5A87", False), ("dc_bloom_gold", "FFC233", False), ("dc_bloom_eye", "F28A1E", False),
    ("dc_bloom_violet", "9063DC", False), ("dc_leaf", "4FA046", False), ("dc_leaf_dark", "2E6E35", False),
    ("dc_hedge_light", "6BB650", False), ("dc_hedge", "3B8C40", False), ("dc_hedge_dark", "275C31", False),
    ("dc_sage_dark", "4C7A50", False), ("dc_awning_sage", "7DB07A", False), ("dc_awning_cream", "F1E2BF", False),
    ("dc_stone", "AAA196", False), ("dc_stone_dark", "7C746B", False), ("dc_iron", "353841", False),
    ("dc_iron_dark", "24262D", False), ("dc_gold", "E0B04A", False),
]
M14A_COLOURS = [
    ("m14_snow", "F2F6FC", False),        # = winter wn_snow (fence snow line)
    ("m14_snow_shade", "D6E0EE", False),  # = winter wn_snow_shade
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + DECOR_V1_COLOURS + M14A_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9, "authored at 1 unit = 1 stud (K.FOOT must stay FOOT_REF)"


def assert_palette_superset():
    """columns 0..61 must equal decor_v1's palette (same colours at the same columns)"""
    v1 = json.load(open(os.path.join(DECOR_V1, "manifest.json"), encoding="utf-8"))["palette"]
    for c in v1:
        n, h, _ = K.PALETTE[c["column"]]
        assert n == c["name"] and ("#" + h).upper() == c["hex"].upper(), ("palette drift vs decor_v1", c, n, h)
    return len(v1)


# ------------------------------------------------------------------ the set
# art id, name, decor id, group, D3 tri target, castShadow, source
PIECES = [
    ("dc_tulip_planter", "Tulip Planter", "tulip_planter", "garden", 400, True, "NEW"),
    ("dc_topiary_ball", "Topiary Ball", "topiary_ball", "garden", 300, True, "NEW"),
    ("dc_bird_bath", "Bird Bath", "bird_bath", "garden", 260, True, "NEW"),
    ("dc_rose_arch", "Rose Arch", "rose_arch", "garden", 450, True, "NEW"),
    ("dc_picket_fence", "Picket Fence", "picket_fence", "street", 160, True, "REUSE (rebuilt)"),
    ("dc_bike_rack", "Bike Rack", "bike_rack", "street", 320, True, "NEW"),
    ("dc_picnic_table", "Picnic Table", "picnic_table", "street", 280, True, "NEW"),
    ("dc_flower_cart", "Flower Cart", "flower_cart", "street", 480, True, "NEW"),
    ("dc_little_fountain", "Little Fountain", "little_fountain", "street", 450, True, "NEW"),
]
PIECE = {p[0]: p for p in PIECES}
# art id, name, decor id, group, target, castShadow, source set, source piece, scale
REUSE = [
    ("dc_round_shrub", "Round Shrub", "round_shrub", "garden", 120, True, "winter_v1", "wn_bush", 1.5),
    ("dc_small_pine", "Little Pine", "small_pine", "garden", 208, True, "winter_v1", "wn_pine_s", 1.0),
]
# manifest order = D3's price ladder inside each group (garden, then street)
ORDER = ["dc_round_shrub", "dc_tulip_planter", "dc_small_pine", "dc_topiary_ball", "dc_bird_bath", "dc_rose_arch",
         "dc_picket_fence", "dc_bike_rack", "dc_picnic_table", "dc_flower_cart", "dc_little_fountain"]
assert sorted(ORDER) == sorted([p[0] for p in PIECES] + [r[0] for r in REUSE])

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


def b2r(p):
    """Blender (x, y, z) -> Roblox (x, z, -y)"""
    return [round(p[0], 4), round(p[2], 4), round(-p[1], 4)]


# ================================================================== Blender side
if IN_BLENDER:
    V = Vector
    rot_xyz = K.rot_xyz
    RAD = math.radians

    def rng_for(bid):
        return random.Random(zlib.crc32(bid.encode()))      # seeded per asset

    # -------------------------------------------------------------- shared helpers (kept inside this script)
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

    def octa(b, c, r, mat, rz=None, ry=None):
        bm = b.bm
        C = V(c)
        rz = r * 1.3 if rz is None else rz
        ry = r if ry is None else ry
        ring = [bm.verts.new(C + V(d)) for d in ((r, 0, 0), (0, ry, 0), (-r, 0, 0), (0, -ry, 0))]
        top, bot = bm.verts.new(C + V((0, 0, rz))), bm.verts.new(C + V((0, 0, -rz)))
        for i in range(4):
            j = (i + 1) % 4
            b._face((ring[i], ring[j], top), mat)
            b._face((ring[j], ring[i], bot), mat)

    def bloom(b, c, r, mat, up=0.13, down=0.2, eye="dc_bloom_eye", sides=5, rot=0.0, tilt=None):
        """one flower head: a flat 5-sided bipyramid (10 tris) + optional 3-sided eye cone (4 tris)"""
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

    def shade_by_normal(verts, top, mid, under, hi=0.45, lo=-0.3):
        """recolour the faces of a fresh shell by slope (lit top / side / dark underside)"""
        for f in {f for v in verts for f in v.link_faces}:
            f.normal_update()
            n = f.normal.z
            f.material_index = K.PIDX[top] if n > hi else (K.PIDX[under] if n < lo else K.PIDX[mid])

    def seg(b, p0, p1, r, mat, sides=4, r2=None, rot=45.0):
        """round-ish rod from p0 to p1 (n-sided frustum)"""
        p0, p1 = V(p0), V(p1)
        d = p1 - p0
        return b.cyl(p0, r, d.length, mat, sides=sides, r2=r2, rot=rot,
                     R=V((0, 0, 1)).rotation_difference(d.normalized()).to_matrix())

    def torus(b, c, R, r, mat, n=8, m=3, M=None, rot=0.0):
        """closed n x m torus around local Z (n*m quads = 2nm tris); M = 3x3 orientation"""
        bm = b.bm
        M = M if M is not None else Matrix.Identity(3)
        C = V(c)
        rings = []
        for i in range(n):
            a = 2 * math.pi * i / n + RAD(rot)
            d = V((math.cos(a), math.sin(a), 0))
            rings.append([bm.verts.new(C + M @ (d * (R + r * math.cos(2 * math.pi * j / m))
                                                + V((0, 0, r * math.sin(2 * math.pi * j / m)))))
                          for j in range(m)])
        for i in range(n):
            i1 = (i + 1) % n
            for j in range(m):
                j1 = (j + 1) % m
                b._face((rings[i][j], rings[i1][j], rings[i1][j1], rings[i][j1]), mat)

    def disc(b, c, r, t, rim, face, sides=8, M=None, rot=0.0):
        """flat n-gon disc of thickness t centred on c, axis = M @ Z; rim colour on the edge, face on both caps"""
        M = M if M is not None else Matrix.Identity(3)
        C = V(c)
        A = [C + M @ V((x, y, -t / 2)) for x, y in K.ngon_pts(0, 0, r, sides, rot)]
        B = [C + M @ V((x, y, t / 2)) for x, y in K.ngon_pts(0, 0, r, sides, rot)]
        return b.ring_solid(A, B, rim, cap_a=face, cap_b=face)

    def pot_with_flowers(b, rng, x, y, z, r=0.42, h=0.7, cols=("dc_bloom_rose", "dc_bloom_gold"), sides=6,
                         leaf_r=None, bloom_r=0.3):
        """terracotta pot (n-gon frustum) + leaf clump + blooms (no eye)"""
        b.cyl((x, y, z), r, h, "dc_pot", sides=sides, r2=r * 1.25, rot=rng.uniform(0, 30))
        lr = leaf_r or r * 1.45
        clump(b, (x, y, z + h + lr * 0.35), lr, 1.0, 1.0, 0.8, rng.uniform(0, 72))
        for m, c in enumerate(cols):
            a = RAD(rng.uniform(0, 60) + 360.0 / len(cols) * m)
            rr = lr * 0.55
            bloom(b, (x + rr * math.cos(a), y + rr * math.sin(a), z + h + lr * 0.95), bloom_r, c, eye=None,
                  rot=rng.uniform(0, 72), tilt=rot_xyz(x=rng.uniform(-12, 12), y=rng.uniform(-12, 12)))

    # -------------------------------------------------------------- pieces
    def b_tulip_planter(S, rng):
        """timber planter 6.4 x 1.9 x 1.15 on two skids, dark soil, 3 leaf clumps, 11 tulips (red / gold) in two
        staggered rows; heads are 4-sided cups so they read as tulips, not daisies"""
        b = S.add("Base")
        L, D, H, T = 3.2, 0.95, 1.15, 0.28
        slab(b, -L, L, D - T, D, 0.22, H, "dc_timber", top="dc_timber_light")              # front
        slab(b, -L, L, -D, -D + T, 0.22, H, "dc_timber", top="dc_timber_light")            # back
        slab(b, -L, -L + T, -D + T, D - T, 0.22, H, "dc_timber_dark", top="dc_timber_light")   # ends
        slab(b, L - T, L, -D + T, D - T, 0.22, H, "dc_timber_dark", top="dc_timber_light")
        for x in (-L + 0.55, L - 0.55):                                                    # skids
            slab(b, x - 0.3, x + 0.3, -D - 0.02, D + 0.02, 0.0, 0.22, "dc_timber_dark")
        slab(b, -L + T, L - T, -D + T, D - T, 0.3, H - 0.1, "dc_soil", top="dc_soil")
        for x in (-2.0, 0.05, 2.05):
            clump(b, (x + rng.uniform(-0.1, 0.1), rng.uniform(-0.08, 0.08), H + 0.05), 0.95, 1.15, 0.62, 0.42,
                  rng.uniform(0, 72))
        k = 0
        for row, (y, xs) in enumerate(((0.3, (-2.55, -1.55, -0.5, 0.5, 1.55, 2.55)), (-0.32, (-2.05, -1.0, 0.0, 1.0, 2.05)))):
            for x in xs:
                col = "door_red" if k % 2 == 0 else "dc_bloom_gold"
                k += 1
                x2, y2 = x + rng.uniform(-0.1, 0.1), y + rng.uniform(-0.06, 0.06)
                h = (1.0 if row == 0 else 1.25) + rng.uniform(-0.08, 0.1)
                z0 = H - 0.15
                lean = rot_xyz(x=rng.uniform(-6, 6), y=rng.uniform(-6, 6))
                b.cyl((x2, y2, z0), 0.07, h, "dc_leaf_dark", sides=3, R=lean, rot=rng.uniform(0, 120))
                top = V((x2, y2, z0)) + lean @ V((0, 0, h - 0.05))
                b.cyl(top, 0.17, 0.46, col, sides=4, r2=0.28, R=lean, rot=45 + rng.uniform(-15, 15))

    def b_topiary_ball(S, rng):
        """terracotta pot with a rolled rim and soil, a thin trunk, one clipped ball (80-tri ico, lit top /
        mid sides / dark underside)"""
        b = S.add("Base")
        b.cyl((0, 0, 0), 0.95, 1.2, "dc_pot", sides=8, r2=1.2, rot=22.5)
        b.cyl((0, 0, 1.12), 1.32, 0.34, "maple_dark", sides=8, rot=22.5, top="dc_pot")
        b.cyl((0, 0, 1.3), 1.16, 0.2, "dc_soil", sides=8, rot=22.5)
        b.cyl((0, 0, 1.4), 0.17, 1.9, "wood_dark", sides=5, r2=0.13)
        v = b.ico((0, 0, 4.35), 1.6, "dc_hedge", sub=2, scale_=(1, 1, 0.96), R=rot_xyz(z=rng.uniform(0, 72)))
        shade_by_normal(v, "dc_hedge_light", "dc_hedge", "dc_hedge_dark", hi=0.42, lo=-0.35)

    def b_bird_bath(S, rng):
        """octagonal stone footing, waisted pedestal, wide bowl with a pale-blue water disc filled to the brim, a
        small round blue bird on the rim (front right)"""
        b = S.add("Base")
        b.cbox(0, 0, 2.2, 2.2, 0.0, 0.3, "dc_stone_dark", c=0.32, top="dc_stone")
        b.cyl((0, 0, 0.3), 0.62, 0.32, "dc_stone_dark", sides=6, r2=0.44, top="dc_stone")
        b.cyl((0, 0, 0.62), 0.36, 1.55, "dc_stone", sides=6, r2=0.3)
        b.cyl((0, 0, 2.17), 0.36, 0.3, "dc_stone_dark", sides=6, r2=0.62)
        b.cyl((0, 0, 2.47), 0.62, 0.55, "dc_stone", sides=8, r2=1.62, rot=22.5)
        b.cyl((0, 0, 3.02), 1.68, 0.24, "dc_stone_dark", sides=8, rot=22.5, top="dc_stone")
        b.cyl((0, 0, 3.0), 1.42, 0.3, "siding_blue", sides=8, rot=22.5, top="glass_light")     # water, top 3.30
        # bird on the rim (rim top 3.26), facing left-front
        bx, by, bz = 1.05, 1.0, 3.26
        b.ico((bx, by, bz + 0.3), 0.3, "shirt", sub=1, scale_=(1.35, 0.95, 0.9), R=rot_xyz(z=-40),
              under="door_navy", cut=-0.2)
        octa(b, (bx - 0.28, by + 0.24, bz + 0.62), 0.19, "shirt", rz=0.19)                       # head
        b.cone((bx - 0.4, by + 0.36, bz + 0.62), 0.07, 0.24, "dc_bloom_eye", sides=3,
               R=V((0, 0, 1)).rotation_difference(V((-0.6, 0.6, -0.1)).normalized()).to_matrix())
        beam(b, (bx + 0.25, by - 0.22, bz + 0.38), (bx + 0.55, by - 0.5, bz + 0.6), 0.2, 0.06, "door_navy")  # tail

    def b_rose_arch(S, rng):
        """cream garden arch 5.3 wide x 1.3 deep x 7.3: four square posts, two lattice rungs per side, two curved
        ribs (one 14-point profile each) joined by five cross slats; climbing leaf clumps and pink roses"""
        b = S.add("Base")
        W, Y, P = 2.45, 0.52, 0.18               # post centre x, post centre y, post half width
        ZS = 4.5                                 # spring line of the arch
        wood, wood_side = "dc_awning_cream", "stone_light"
        for sx in (-1, 1):
            for sy in (-1, 1):
                slab(b, sx * W - P, sx * W + P, sy * Y - P, sy * Y + P, 0.0, ZS + 0.05, wood)
            for z in (1.5, 3.1):
                slab(b, sx * W - 0.1, sx * W + 0.1, -Y + P, Y - P, z - 0.1, z + 0.1, wood_side)
        Ro, Ri, n = W + P, W - P, 6
        prof = [(Ro * math.cos(math.pi * (1 - i / n)), ZS + Ro * math.sin(math.pi * (1 - i / n))) for i in range(n + 1)]
        prof += [(Ri * math.cos(math.pi * i / n), ZS + Ri * math.sin(math.pi * i / n)) for i in range(n + 1)]
        for sy in (-1, 1):
            b.prism_y(prof, sy * Y - P, sy * Y + P, wood)
        for i in (1, 3, 5):
            a = math.pi * i / n
            r = W + 0.02
            x, z = r * math.cos(a), ZS + r * math.sin(a) + 0.2
            b.box((x, 0, z), (0.24, 2 * Y + 0.5, 0.16), wood_side, rot_xyz(y=-math.degrees(a) + 90))
        # climbing greenery up both front posts and over the top
        leaves = [((-W, Y + 0.05, 1.2), 0.6, 0.55, 0.7, 1.2), ((-W + 0.1, Y, 3.1), 0.62, 0.6, 0.62, 1.2),
                  ((-1.45, 0.0, ZS + 2.05), 0.8, 1.0, 0.8, 0.62), ((0.3, 0.0, ZS + 2.6), 0.7, 1.1, 0.8, 0.5),
                  ((W, Y + 0.05, 2.5), 0.6, 0.55, 0.7, 1.25), ((W - 0.6, 0.0, ZS + 1.8), 0.6, 0.9, 0.8, 0.7)]
        for c, r, sx, sy, sz in leaves:
            clump(b, c, r, sx, sy, sz, rng.uniform(0, 72), mat="dc_leaf", under="dc_leaf_dark", cut=-0.2)
        roses = [((-W + 0.25, Y + 0.45, 1.6), "dc_bloom_rose"), ((-W - 0.3, Y + 0.35, 2.9), "flower_pink"),
                 ((-W + 0.3, Y + 0.4, 3.5), "dc_bloom_rose"), ((-1.75, 0.55, ZS + 2.3), "flower_pink"),
                 ((-0.95, 0.5, ZS + 2.5), "dc_bloom_rose"), ((-1.25, -0.2, ZS + 2.75), "flower_pink"),
                 ((W - 0.2, Y + 0.45, 2.9), "dc_bloom_rose"), ((W + 0.25, Y + 0.4, 2.2), "flower_pink"),
                 ((W - 0.15, Y + 0.42, 1.9), "dc_bloom_rose")]
        for c, col in roses:
            up = c[2] > ZS + 1.5
            tilt = rot_xyz(x=rng.uniform(-20, 20), y=rng.uniform(-20, 20)) if up else rot_xyz(x=-65 + rng.uniform(-10, 10), z=rng.uniform(-15, 15))
            bloom(b, c, 0.34, col, up=0.16, down=0.16, eye=None, rot=rng.uniform(0, 72), tilt=tilt)

    def b_picket_fence(S, rng):
        """wn_fence re-run at L = 7.6 (D3): 3 posts (end posts flush with the cell so neighbours join into one
        fence line), 2 rails, 6 pointed pickets in front of the rails; the winter source's snow line is kept as the
        top colour of the rails and the post tops (no extra triangles)"""
        b = S.add("Base")
        L = 7.6
        PH = 0.18
        for x in (-L / 2 + PH, 0.0, L / 2 - PH):
            h = 2.45 + rng.uniform(-0.05, 0.05)
            slab(b, x - PH, x + PH, -PH, PH, 0.0, h, "dc_timber", top="m14_snow")
        for z in (0.75, 1.65):
            slab(b, -L / 2 + 0.05, L / 2 - 0.05, PH - 0.02, PH + 0.12, z - 0.15, z + 0.15, "dc_timber_dark",
                 top="m14_snow")
        y0, y1 = PH + 0.12, PH + 0.24
        for bay in (-1, 1):
            for t in (0.27, 0.5, 0.73):
                x = bay * (PH + t * (L / 2 - 2 * PH))
                h = 2.05 + rng.uniform(-0.06, 0.06)
                w = 0.17
                b.prism_y([(x - w, 0.12), (x + w, 0.12), (x + w, h), (x, h + 0.3), (x - w, h)], y0, y1,
                          "dc_timber_light")

    def b_bike_rack(S, rng):
        """two Sheffield hoops (iron, square tube, bevelled corners) and one teal bicycle parked side-on in
        front of them (8 x 3 torus wheels, six frame tubes, bars, saddle)"""
        b = S.add("Base")
        P = 0.1                                                  # concrete pad under the rack
        slab(b, -3.3, 3.55, -1.0, 0.95, 0.0, P, "concrete")
        for cx, hw, hh in ((-0.6, 0.42, 2.65), (2.65, 0.8, 2.45)):   # hoop A (bike leans on it), hoop B (empty)
            y = -0.4
            pts = [(cx - hw, P), (cx - hw, hh), (cx + hw, hh), (cx + hw, P)]
            for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
                ext = 0.09 if z0 > 1 and z1 > 1 else 0.0
                d = V((x1 - x0, 0, z1 - z0)).normalized() * ext
                beam(b, V((x0, y, z0)) - d, V((x1, y, z1)) + d, 0.19, 0.19, "roof_slate")
        y = 0.35
        WR = 0.98
        rear, front = V((-2.0, y, P + WR)), V((0.8, y, P + WR))
        for c in (rear, front):
            torus(b, c, WR - 0.1, 0.11, "dc_iron_dark", n=8, m=3, M=rot_xyz(x=90), rot=22.5)
        bb = V((-0.75, y, 1.15))
        seat_c = V((-1.3, y, 2.35))
        head = V((0.42, y, 2.3))
        head_lo = V((0.52, y, 1.95))
        teal = "door_teal"
        beam(b, rear, seat_c, 0.15, 0.15, teal)                 # seat stay
        beam(b, rear, bb, 0.15, 0.15, teal)                     # chain stay
        beam(b, bb, seat_c + V((-0.06, 0, 0.28)), 0.17, 0.17, teal)   # seat tube + post
        beam(b, seat_c, head, 0.18, 0.18, teal)                 # top tube
        beam(b, bb, head_lo, 0.19, 0.19, teal)                  # down tube
        beam(b, front, head + V((-0.05, 0, 0.45)), 0.15, 0.15, teal)  # fork + stem
        beam(b, V((0.36, y - 0.6, 2.75)), V((0.36, y + 0.6, 2.75)), 0.13, 0.13, "dc_iron_dark")  # bars
        b.box((-1.44, y, 2.7), (0.75, 0.38, 0.16), "dc_iron_dark")                               # saddle
        b.box((0.85, y, 2.5), (0.62, 0.72, 0.45), "dc_timber_light")                             # front basket
        for dx, c in ((-0.1, "dc_bloom_rose"), (0.14, "dc_bloom_gold")):
            bloom(b, (0.85 + dx, y + dx, 2.78), 0.24, c, eye=None, rot=rng.uniform(0, 72))

    def b_picnic_table(S, rng):
        """three-plank table top on two A-frames, one plank bench each side, a red runner and a pot of flowers"""
        b = S.add("Base")
        L = 2.5
        for y in (-0.66, 0.0, 0.66):
            slab(b, -L, L, y - 0.3, y + 0.3, 2.45, 2.65, "dc_bench_wood")
        for sy in (-1, 1):
            slab(b, -L + 0.2, L - 0.2, sy * 1.75 - 0.36, sy * 1.75 + 0.36, 1.42, 1.6, "dc_bench_wood")
        for x in (-1.85, 1.85):
            for sy in (-1, 1):
                beam(b, (x, sy * 1.95, 0.07), (x, sy * 0.45, 2.45), 0.22, 0.22, "dc_timber")
            slab(b, x - 0.12, x + 0.12, -2.15, 2.15, 1.22, 1.42, "dc_timber_dark")         # bench support
            slab(b, x - 0.12, x + 0.12, -0.98, 0.98, 2.27, 2.45, "dc_timber_dark")         # top support
        slab(b, -0.8, 0.8, -1.0, 1.0, 2.65, 2.69, "door_red")                              # runner
        pot_with_flowers(b, rng, 0.15, -0.05, 2.69, r=0.32, h=0.48,
                         cols=("dc_bloom_gold", "dc_bloom_rose", "dc_bloom_violet"), leaf_r=0.48, bloom_r=0.26)

    def b_flower_cart(S, rng):
        """timber hand cart: open bed on two big wheels at the right, two legs and two long handles at the left;
        three pots of flowers and a leafy bunch inside; the whole cart shifted to sit centred in the cell"""
        b = S.add("Base")
        o = 0.8                                  # shift +X so handles + wheels sit centred
        x0, x1, Dy, z0, z1 = -2.0 + o, 2.0 + o, 1.12, 1.3, 2.2
        slab(b, x0, x1, -Dy, Dy, z0, z0 + 0.15, "dc_timber_dark")                            # floor
        slab(b, x0, x1, Dy - 0.14, Dy, z0, z1, "dc_timber", top="dc_timber_light")           # front
        slab(b, x0, x1, -Dy, -Dy + 0.14, z0, z1, "dc_timber", top="dc_timber_light")         # back
        slab(b, x0, x0 + 0.14, -Dy + 0.14, Dy - 0.14, z0, z1 - 0.1, "dc_timber_dark", top="dc_timber_light")
        slab(b, x1 - 0.14, x1, -Dy + 0.14, Dy - 0.14, z0, z1 - 0.1, "dc_timber_dark", top="dc_timber_light")
        for sy in (-1, 1):
            disc(b, (1.05 + o, sy * 1.33, 1.0), 1.0, 0.18, "dc_timber_dark", "dc_timber", sides=8, M=rot_xyz(x=90),
                 rot=22.5)
            beam(b, (x0 + 0.35, sy * 0.95, 0.0), (x0 + 0.35, sy * 0.95, z0), 0.18, 0.18, "dc_timber_dark")   # leg
            beam(b, (x0 + 0.1, sy * 0.9, 1.65), (-3.5, sy * 0.9, 2.0), 0.16, 0.16, "dc_timber")          # handle
        clump(b, (0.0 + o, 0.0, 2.15), 1.0, 1.75, 0.95, 0.42, rng.uniform(0, 72))
        for (x, y), cols in (((-1.25 + o, -0.35), ("dc_bloom_rose", "dc_bloom_gold")),
                             ((0.05 + o, 0.42), ("dc_bloom_violet", "dc_bloom_rose")),
                             ((1.3 + o, -0.3), ("dc_bloom_gold", "dc_bloom_violet"))):
            pot_with_flowers(b, rng, x, y, z0 + 0.15, r=0.4, h=0.85, cols=cols, leaf_r=0.55, bloom_r=0.32)
        for (x, y, c) in ((-0.6 + o, 0.55, "dc_bloom_gold"), (0.75 + o, -0.6, "dc_bloom_rose"),
                          (0.7 + o, 0.65, "dc_bloom_gold")):
            bloom(b, (x, y, 2.5), 0.3, c, eye=None, rot=rng.uniform(0, 72),
                  tilt=rot_xyz(x=rng.uniform(-15, 15), y=rng.uniform(-15, 15)))

    def b_little_fountain(S, rng):
        """two-tier round fountain: 12-gon stone step and basin wall with the pale-blue water filled above the
        wall top (so the rim reads as a stone ring), pedestal, upper bowl with water, four falling streams, a
        small top bowl and a spout"""
        b = S.add("Base")
        b.cyl((0, 0, 0), 3.3, 0.24, "dc_stone_dark", sides=12, rot=15, top="dc_stone")
        b.cyl((0, 0, 0.24), 3.0, 1.08, "dc_stone_dark", sides=12, rot=15, top="stone_light")      # wall top 1.32
        b.cyl((0, 0, 1.0), 2.62, 0.36, "siding_blue", sides=12, rot=15, top="glass_light")       # water top 1.36
        b.cyl((0, 0, 1.3), 0.55, 1.3, "dc_stone", sides=6, r2=0.4)
        b.cyl((0, 0, 2.6), 0.45, 0.5, "dc_stone", sides=8, r2=1.5, rot=22.5)
        b.cyl((0, 0, 3.1), 1.56, 0.2, "dc_stone_dark", sides=8, rot=22.5, top="stone_light")    # rim top 3.30
        b.cyl((0, 0, 3.15), 1.34, 0.19, "siding_blue", sides=8, rot=22.5, top="glass_light")    # water top 3.34
        for k in range(4):
            a = RAD(45 + 90 * k)
            d = V((math.cos(a), math.sin(a), 0))
            beam(b, d * 1.52 + V((0, 0, 3.2)), d * 1.95 + V((0, 0, 1.36)), 0.32, 0.08, "glass_light")
        b.cyl((0, 0, 3.3), 0.24, 0.6, "dc_stone", sides=6, r2=0.2)
        b.cyl((0, 0, 3.9), 0.22, 0.28, "dc_stone_dark", sides=6, r2=0.62, top="glass_light")
        b.cone((0, 0, 4.18), 0.22, 0.62, "glass_light", sides=5)

    BUILD_FN = {"dc_tulip_planter": b_tulip_planter, "dc_topiary_ball": b_topiary_ball, "dc_bird_bath": b_bird_bath,
                "dc_rose_arch": b_rose_arch, "dc_picket_fence": b_picket_fence, "dc_bike_rack": b_bike_rack,
                "dc_picnic_table": b_picnic_table, "dc_flower_cart": b_flower_cart,
                "dc_little_fountain": b_little_fountain}
    assert set(BUILD_FN) == set(PIECE)

    # -------------------------------------------------------------- build / stats
    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_decor_m14a"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for bid, *_ in PIECES:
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
        out, ok = {}, True
        for bid, name, did, grp, target, shadow, src in PIECES:
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            for ob, meta in info[bid]:
                t, lo, hi = K._ob_stats(ob)
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            size = [round(HI[0] - LO[0], 2), round(HI[2], 2), round(HI[1] - LO[1], 2)]   # Roblox X, Y(top), Z
            reach = max(abs(LO[0]), abs(HI[0]), abs(LO[1]), abs(HI[1]))
            ceil_ = int(target * CEILING)
            good = T <= ceil_ and LO[2] >= -1e-6 and reach <= HALF + 1e-6
            ok = ok and good
            out[bid] = {"tris": T, "target": target, "ceiling": ceil_, "parts": len(info[bid]), "sizeXYZ": size,
                        "bottom": round(LO[2], 3), "reach": round(reach, 3), "ok": good}
            print("[m14a] %-19s tris %4d / target %4d (ceiling %4d) %s parts %d size X %5.2f Y %5.2f Z %5.2f "
                  "bottom %5.2f reach %.2f %s" % (bid, T, target, ceil_, "OVER-TARGET" if T > target else "",
                                                  len(info[bid]), size[0], size[1], size[2], LO[2], reach,
                                                  "OK" if good else "FAIL"))
        return out, ok

    # -------------------------------------------------------------- export (OBJ + FBX + build json)
    def export(sc, info):
        objdir, fbxdir = os.path.join(EXPORT, "obj"), os.path.join(EXPORT, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build_info = {"format": "hac-decor-v2-build/1", "generator": GENERATOR, "kit": "art/blender/hac_suburban_kit.py",
                      "kitVersion": K.KIT_VERSION, "blender": bpy.app.version_string,
                      "palette": {"file": PALETTE_FILE, "size": [K.TEX, K.TEX], "columns": K.COLS,
                                  "column_px": K.COLW, "colours": K.palette_rows()},
                      "pieces": {}}
        for bid, name, did, grp, target, shadow, src in PIECES:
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
            e = {"name": name, "decorId": did, "group": grp, "target": target, "castShadow": shadow, "source": src,
                 "obj": "obj/%s.obj" % bid, "fbx": "fbx/%s.fbx" % bid, "objects": {}}
            for ob, meta in info[bid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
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
        return K.flat_material(name, lin(hexcol), emit=emit)

    SNOW = ("E6ECF3", "DCE5EE", "D3DEEA")      # outer ground, cell checker a / b (snowy plot, as B52's snow look)

    def scene_for(name, res, samples=32):
        sc = K.new_render_scene(name, res)
        floor = [o for o in sc.collection.objects if o.name.startswith(name + "_floor")][0]
        floor.data.materials[0] = flat("g_snow_out", SNOW[0])
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        return sc

    def plot_floor(sc, nx, ny, cx=0.0, cy=0.0):
        """nx x ny 8-stud cells (faint checker + grout lines) centred on (cx, cy)"""
        me = bpy.data.meshes.new("plot")
        verts, faces, mi = [], [], []
        hx, hy = nx * CELL / 2, ny * CELL / 2
        for i in range(nx):
            for j in range(ny):
                x0, y0 = cx - hx + i * CELL, cy - hy + j * CELL
                k = len(verts)
                g = 0.1
                verts += [(x0 + g, y0 + g, 0.0), (x0 + CELL - g, y0 + g, 0.0), (x0 + CELL - g, y0 + CELL - g, 0.0),
                          (x0 + g, y0 + CELL - g, 0.0)]
                faces.append((k, k + 1, k + 2, k + 3))
                mi.append((i + j) % 2)
        k = len(verts)
        verts += [(cx - hx, cy - hy, -0.01), (cx + hx, cy - hy, -0.01), (cx + hx, cy + hy, -0.01), (cx - hx, cy + hy, -0.01)]
        faces.append((k, k + 1, k + 2, k + 3))
        mi.append(2)
        me.from_pydata(verts, [], faces)
        for m in (flat("g_snow_a", SNOW[1]), flat("g_snow_b", SNOW[2]), flat("g_snow_line", "B9C9DA")):
            me.materials.append(m)
        for p, m in zip(me.polygons, mi):
            p.material_index = m
        ob = bpy.data.objects.new("plot", me)
        sc.collection.objects.link(ob)
        return ob

    def cell_outline(sc, x, y, half=HALF, w=0.1, col="3A5684"):
        """the 0.95-cell footprint (7.6 x 7.6) as a thin dark-blue frame on the ground"""
        me = bpy.data.meshes.new("outline")
        bm = bmesh.new()
        for (cx, cy, sx, sy) in ((0, half, 2 * half + w, w), (0, -half, 2 * half + w, w),
                                 (half, 0, w, 2 * half + w), (-half, 0, w, 2 * half + w)):
            bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((x + cx, y + cy, 0.012), None, (sx, sy, 0.02)))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(flat("outline_" + col, col))
        ob = bpy.data.objects.new("outline", me)
        ob.visible_shadow = False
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

    def look_cam(sc, loc, target, lens=50, ortho=None, name="cam"):
        cam = bpy.data.cameras.new(name)
        if ortho:
            cam.type = "ORTHO"
            cam.ortho_scale = ortho
        else:
            cam.lens = lens
        cam.clip_end = 2000
        co = bpy.data.objects.new(name, cam)
        co.location = V(loc)
        co.rotation_euler = (V(target) - V(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def orbit(target, dist, elev, az):
        e, a = RAD(elev), RAD(az)
        t = V(target)
        return t + V((dist * math.cos(e) * math.sin(a), dist * math.cos(e) * math.cos(a), dist * math.sin(e)))

    def text(sc, s, x, y, elev, az=0.0, size=0.8, z=None):
        ob = K.label(sc, s, x, y, elev, size, z=size * 1.35 if z is None else z)   # top-aligned: lift above ground
        ob.rotation_euler = (RAD(90 - elev), 0.0, RAD(180 - az))
        return ob

    # ---------- reference pieces read from OBJ (existing decor_v1 five, winter sources), coloured by palette name
    def palette_of(export_dir):
        man = json.load(open(os.path.join(export_dir, "manifest.json"), encoding="utf-8"))
        return {c["name"]: (c["hex"].lstrip("#"), c["emissive"]) for c in man["palette"]}

    def import_ref(key, obj_path, pal, scale=1.0):
        """OBJ (Roblox axes) -> a collection `key` usable by K.place_copy; scale baked into the mesh"""
        if key in bpy.data.collections:
            return bpy.data.collections[key]
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=obj_path, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new(key)
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix.Identity(4)
            if abs(scale - 1.0) > 1e-9:
                o.data.transform(Matrix.Scale(scale, 4))
            o["hac_group"] = "Base"
            o["hac_rest_loc"] = [0.0, 0.0, 0.0]
            for i, m in enumerate(o.data.materials):
                nm = m.name.split(".")[0] if m else "?"
                hx, em = pal.get(nm, ("FF00FF", False))
                o.data.materials[i] = flat("ref_" + nm, hx, emit=em)
            for p in o.data.polygons:
                p.use_smooth = False
        return coll

    def path_ref():
        """the 'path' decoration = BuildWorld's primitive stand-in (7.6 x 0.15 x 7.6 slab, D6CCBA)"""
        if "ref_path" in bpy.data.collections:
            return
        me = bpy.data.meshes.new("ref_path")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((0, 0, 0.08), None, (7.6, 7.6, 0.15)))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(flat("ref_path_stone", "D6CCBA"))
        ob = bpy.data.objects.new("ref_path", me)
        ob["hac_group"] = "Base"
        ob["hac_rest_loc"] = [0.0, 0.0, 0.0]
        bpy.data.collections.new("ref_path").objects.link(ob)

    def load_refs():
        dpal, wpal = palette_of(DECOR_V1), palette_of(WINTER)
        for n in ("flowerbed", "hedge", "bench", "lamp_post"):
            import_ref("ref_" + n, os.path.join(DECOR_V1, "obj", "dc_%s.obj" % n), dpal)
        path_ref()
        for bid, name, did, grp, target, shadow, sset, src, s in REUSE:
            import_ref(bid, os.path.join(WINTER, "obj", src + ".obj"), wpal, s)              # as placed (after)
            import_ref("src_" + src, os.path.join(WINTER, "obj", src + ".obj"), wpal, 1.0)    # source (before)
        import_ref("src_wn_fence", os.path.join(WINTER, "obj", "wn_fence.obj"), wpal, 1.0)

    def ref_stats(key):
        T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
        for ob in bpy.data.collections[key].objects:
            t, lo, hi = K._ob_stats(ob)
            T += t
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
        return T, LO, HI

    # ---------- renders
    def piece_render(bid, path, label_text):
        """one piece on a snowy 3 x 3-cell plot, its 7.6 footprint outlined, a 5-stud avatar beside the cell;
        three-quarter view (elev 32, az -38: the B52 close-up angle), front = Blender +Y toward the camera"""
        sc = scene_for("r_piece", (1200, 1000))
        plot_floor(sc, 3, 3)
        cell_outline(sc, 0, 0)
        K.place_copy(sc, bid, 0, 0, 0)
        avatar(sc, 6.3, 0.8, 0.0, 0)
        T, LO, HI = ref_stats(bid)
        h = max(HI[2], 5.0)
        tgt = (1.6, 0.0, h * 0.42)
        dist = 20.0 + h * 1.3
        look_cam(sc, orbit(tgt, dist, 32, -38), tgt, lens=50)
        text(sc, label_text, 0, HALF + 1.6, 32, -38, 0.75)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def sheet_all(path):
        """same scale (orthographic): back row = the five existing decorations, middle = the 6 garden pieces,
        front = the 5 street pieces + avatar; every cell outlined"""
        sc = scene_for("r_sheet", (2600, 1700))
        rows = [
            (-11.5, [("ref_flowerbed", "Flowerbed (v1)"), ("ref_hedge", "Hedge (v1)"), ("ref_bench", "Bench (v1)"),
                    ("ref_lamp_post", "Lamp Post (v1)"), ("ref_path", "Path (v1)")]),
            (0.0, [(i, n) for i, n in (("dc_round_shrub", "Round Shrub"), ("dc_tulip_planter", "Tulip Planter"),
                                        ("dc_small_pine", "Little Pine"), ("dc_topiary_ball", "Topiary Ball"),
                                        ("dc_bird_bath", "Bird Bath"), ("dc_rose_arch", "Rose Arch"))]),
            (11.5, [(i, n) for i, n in (("dc_picket_fence", "Picket Fence"), ("dc_bike_rack", "Bike Rack"),
                                        ("dc_picnic_table", "Picnic Table"), ("dc_flower_cart", "Flower Cart"),
                                        ("dc_little_fountain", "Little Fountain"), ("avatar", "5-stud avatar"))]),
        ]
        snow_ground = plot_floor(sc, 7, 4, 0, 0)
        snow_ground.scale = (1.0, 1.35, 1.0)
        for y, items in rows:
            n = len(items)
            for k, (key, lab) in enumerate(items):
                x = (n - 1) / 2 * 9.0 - 9.0 * k            # camera on +Y: image left = world +X
                if key == "avatar":
                    avatar(sc, x, y, 0, 0)
                else:
                    cell_outline(sc, x, y)
                    K.place_copy(sc, key, x, y, 0)
                text(sc, lab, x, y + HALF + 1.2, 38, 0, 0.85)
        tgt = (0, 1.5, 2.5)
        look_cam(sc, orbit(tgt, 160, 38, 0), tgt, ortho=60)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def before_after(path, before_key, after_key, before_lab, after_lab):
        sc = scene_for("r_ba", (1800, 1000))
        plot_floor(sc, 4, 2, 0, 0)
        for x, key, lab in ((7.0, before_key, before_lab), (-7.0, after_key, after_lab)):
            cell_outline(sc, x, 0)
            K.place_copy(sc, key, x, 0, 0)
            text(sc, lab, x, HALF + 1.4, 30, -20, 0.8)
        avatar(sc, 0.0, -2.0, 0, 0)
        tgt = (0, 0, 2.8)
        look_cam(sc, orbit(tgt, 120, 30, -20), tgt, ortho=30)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    PITCH, VFOV, RES_BUILD = 51.95, 70.0, (1688, 780)

    def build_cam(half=32.0, top=7.0, fill=0.86):
        """B52's Build-view camera: pitch 51.95, vertical FOV 70, the whole 8 x 8 plot in frame"""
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
                ys, xs = res
                if (max(ys) + min(ys)) / 2 > 0:
                    hi = mid
                else:
                    lo = mid
            res = ndc(V((0, (lo + hi) / 2, 0)) - f * d)
            if res and max(res[0]) - min(res[0]) <= 2 * fill and max(abs(x) for x in res[1]) <= fill:
                T = V((0, (lo + hi) / 2, 0))
                return T - f * d, T
            d += 0.25
        raise RuntimeError("no camera distance")

    def buildcam_sheet(path):
        """the 11 pieces + 4 existing decor on an 8 x 8 snowy plot at the game's Build-view pitch / FOV (small-size
        readability check, like B52_buildcam_snow)"""
        sc = scene_for("r_build", RES_BUILD)
        plot_floor(sc, 8, 8)

        def cell(i, j):
            return (28.0 - 8.0 * i, 28.0 - 8.0 * j)
        layout = [("dc_round_shrub", 1, 1), ("dc_tulip_planter", 2, 1), ("dc_small_pine", 3, 1),
                  ("dc_topiary_ball", 4, 1), ("dc_bird_bath", 5, 1), ("dc_rose_arch", 6, 1),
                  ("dc_picket_fence", 1, 3), ("dc_picket_fence", 2, 3), ("dc_bike_rack", 3, 3),
                  ("dc_picnic_table", 4, 3), ("dc_flower_cart", 5, 3), ("dc_little_fountain", 6, 3),
                  ("ref_flowerbed", 2, 5), ("ref_hedge", 3, 5), ("ref_bench", 4, 5), ("ref_lamp_post", 5, 5),
                  ("dc_round_shrub", 2, 6), ("dc_rose_arch", 3, 6), ("dc_little_fountain", 4, 6),
                  ("dc_small_pine", 5, 6), ("dc_flower_cart", 6, 6)]
        for key, i, j in layout:
            x, y = cell(i, j)
            K.place_copy(sc, key, x, y, 0)
        C, T = build_cam()
        cam = bpy.data.cameras.new("bcam")
        cam.sensor_fit = "VERTICAL"
        cam.angle_y = RAD(VFOV)
        cam.clip_end = 2000
        co = bpy.data.objects.new("bcam", cam)
        co.location = C
        co.rotation_euler = (T - C).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def renders(st):
        os.makedirs(EVID, exist_ok=True)
        load_refs()
        out = []
        names = {p[0]: p[1] for p in PIECES}
        names.update({r[0]: r[1] for r in REUSE})
        for bid in ORDER:
            T, LO, HI = ref_stats(bid)
            lab = "%s  %d tris  %.1f x %.1f x %.1f" % (names[bid], T, HI[0] - LO[0], HI[2], HI[1] - LO[1])
            out.append(piece_render(bid, os.path.join(EVID, "DA1_%s.png" % bid[3:]), lab))
        out.append(sheet_all(os.path.join(EVID, "DA1_sheet_all_vs_existing.png")))
        out.append(before_after(os.path.join(EVID, "DA1_reuse_round_shrub.png"), "src_wn_bush", "dc_round_shrub",
                                "before: wn_bush x1.0", "after: round_shrub x1.5"))
        out.append(before_after(os.path.join(EVID, "DA1_reuse_small_pine.png"), "src_wn_pine_s", "dc_small_pine",
                                "before: wn_pine_s", "after: small_pine (x1.0, same)"))
        out.append(before_after(os.path.join(EVID, "DA1_reuse_picket_fence.png"), "src_wn_fence", "dc_picket_fence",
                                "before: wn_fence (12.08 long)", "after: picket_fence (7.6)"))
        out.append(buildcam_sheet(os.path.join(EVID, "DA1_buildcam_snow.png")))
        return out

    def main(mode):
        n = assert_palette_superset()
        print("[m14a] palette columns 0..%d match decor_v1" % (n - 1))
        sc, info = build()
        st, ok = stats(info)
        result = {"ok": ok, "stats": st}
        if mode == "stats":
            return result
        assert ok, "a piece is over the ceiling / below ground / outside its cell"
        if mode == "all":
            export(sc, info)
            convert()
        result["renders"] = renders(st)
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def _winter_piece(src):
    man = json.load(open(os.path.join(WINTER, "manifest.json"), encoding="utf-8"))
    return man, man["pieces"][src]


def convert():
    """OBJ -> .mesh v2.00 (36-byte vertices + UVs, self-checked), manifest.json and studio/DecorManifestM14A.luau"""
    base = K._load_rbx_tool()
    build = json.load(open(os.path.join(EXPORT, BUILD_JSON), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    rbx = os.path.join(EXPORT, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh") and old.startswith("dc_"):
            os.remove(os.path.join(rbx, old))
    man = {"format": FORMAT, "theme": "decor", "set": SET,
           "generator": "%s + %s (read-only, re-pointed) (Blender %s)" % (build["generator"], build["kit"],
                                                                          build["blender"]),
           "axes": ("Roblox axes, studs: +Y up; origin = base centre at ground level; front = -Z (Blender +Y); geometry "
                    "is stored relative to the piece origin (1 x 1 x 1 holder parts at the origin). bbox / size are the "
                    "MESH bounds before `scale`; bboxScaled / artSize = after SpecialMesh.Scale = scale (use these for "
                    "Collider and ArtSize). REUSE pieces keep their source set's slightly sunk base (bbox y < 0)."),
           "cell": {"edge": CELL, "footprint": 2 * HALF, "note": "every piece fits |x|, |z| <= 3.8 after scale"},
           "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
           "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                       for c in build["palette"]["colours"]],
           "order": list(ORDER), "pieces": {}}
    entries, total, nfiles = {}, 0, 0
    for bid, e in build["pieces"].items():
        objects, _, V_, T_, N_ = base.read_obj(os.path.join(EXPORT, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
        out = {"name": e["name"], "decorId": e["decorId"], "group": e["group"], "folder": "Decor",
               "template": e["decorId"], "source": e["source"], "budget": e["target"],
               "ceiling": int(e["target"] * CEILING), "castShadow": e["castShadow"],
               "texture": MESH_PREFIX + PALETTE_FILE, "scale": 1.0, "objects": {}}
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
            used = {int(uvs[i][0] * ncols) for f in rfaces for i in f}
            assert used == {pal[m]["column"] for _, m in faces}, (oname, used)
            lo, hi = info["bbox_min"], info["bbox_max"]
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
            tot += info["faces"]
            hx = pal[meta["colours"][0]]["hex"].lstrip("#")
            out["objects"][oname] = {"mesh": oname + ".mesh", "meshId": MESH_PREFIX + oname + ".mesh",
                                     "group": meta["group"], "tris": info["faces"], "verts": info["verts"],
                                     "bbox": [lo, hi], "size": info["size"], "pivot": [0, 0, 0],
                                     "emissive": meta["emissive"], "colours": meta["colours"],
                                     "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
            nfiles += 1
        assert tot <= out["ceiling"], (bid, "tris over the ceiling", tot)
        assert LO[1] >= -1e-3, (bid, "below ground", LO[1])
        entries[bid] = (out, LO, HI, tot)
    for bid, name, did, grp, target, shadow, sset, src, s in REUSE:
        wman, w = _winter_piece(src)
        wpal = {c["name"]: c for c in wman["palette"]}
        prefix = wman["mesh_id_prefix"]
        out = {"name": name, "decorId": did, "group": grp, "folder": "Decor", "template": did,
               "source": "REUSE: art/export/%s/rbxmesh/%s (no new mesh)" % (sset, ", ".join(
                   o["mesh"] for o in w["objects"].values())),
               "budget": target, "ceiling": int(target * CEILING), "castShadow": shadow,
               "texture": wman["texture"], "scale": s, "objects": {}}
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        for oname, o in w["objects"].items():
            p = os.path.join(WINTER, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"], (bid, oname)
            hx = wpal[o["colours"][0]]["hex"].lstrip("#")
            out["objects"][oname] = {"mesh": o["mesh"], "meshId": prefix + o["mesh"], "group": o["group"],
                                     "tris": o["tris"], "verts": o["verts"], "bbox": o["bbox"], "size": o["size"],
                                     "pivot": [0, 0, 0], "emissive": o["emissive"], "colours": o["colours"],
                                     "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
            LO = [min(a, c) for a, c in zip(LO, o["bbox"][0])]
            HI = [max(a, c) for a, c in zip(HI, o["bbox"][1])]
            tot += o["tris"]
        assert tot <= out["ceiling"], (bid, tot)
        entries[bid] = (out, LO, HI, tot)
    for bid in ORDER:
        out, LO, HI, tot = entries[bid]
        s = out["scale"]
        sLO, sHI = [round(v * s, 3) for v in LO], [round(v * s, 3) for v in HI]
        reach = max(abs(sLO[0]), abs(sHI[0]), abs(sLO[2]), abs(sHI[2]))
        assert reach <= HALF + 1e-3, (bid, "outside the cell", reach)
        assert any(o["group"] == "Base" for o in out["objects"].values()), bid
        out.update({"tris": tot, "parts": len(out["objects"]),
                    "bbox": [[round(v, 3) for v in LO], [round(v, 3) for v in HI]],
                    "size": [round(h - l, 3) for l, h in zip(LO, HI)],
                    "bboxScaled": [sLO, sHI], "artSize": [round(h - l, 3) for l, h in zip(sLO, sHI)],
                    "reach": round(reach, 3), "overTarget": tot > out["budget"]})
        man["pieces"][bid] = out
        total += tot
        print("  %-19s tris %4d / %4d %s parts %d artSize %s reach %.2f" % (bid, tot, out["budget"],
              "OVER" if tot > out["budget"] else "    ", out["parts"], out["artSize"], reach))
    man["totalTris"] = total
    with open(os.path.join(EXPORT, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_decor_m14_a.py from art/export/decor_m14_a/manifest.json. Do not "
                 "hand-edit. M14 Part 4 DA1 (garden + street decorations, format hac-decor-v2/1).\n")
        fh.write("return [==[" + compact + "]==]\n")
    print("[m14a] wrote %d .mesh files, %d pieces, total %d tris" % (nfiles, len(ORDER), total))
    check()
    return man


def check():
    """re-read every .mesh in the manifest and re-assert counts, winding, UV columns, ceilings, cell, Luau in sync"""
    base = K._load_rbx_tool()
    assert_palette_superset()
    man = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert man["format"] == FORMAT and list(man["pieces"]) == ORDER == man["order"]
    n, total = 0, 0
    for bid, b in man["pieces"].items():
        tot = 0
        own = b["source"].startswith(("NEW", "REUSE (rebuilt)"))
        for oname, o in b["objects"].items():
            d = EXPORT if own else os.path.join(PROJ, "art", "export", o["meshId"].split("/")[-2])
            p = os.path.join(d, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (bid, oname)
            assert K.signed_volume(p) > 0, (bid, oname)
            if own:
                uvs, faces = K.read_mesh_uvs(p)
                assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
                assert o["meshId"] == MESH_PREFIX + o["mesh"]
            tot += info["faces"]
            n += 1
        assert tot == b["tris"] <= b["ceiling"], (bid, tot)
        assert b["reach"] <= HALF + 1e-3, bid
        total += tot
    assert total == man["totalTris"]
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "DecorManifestM14A.luau out of sync"
    print("[m14a] check OK: %d meshes, %d pieces, %d tris, manifest + studio/DecorManifestM14A.luau in sync"
          % (n, len(man["pieces"]), total))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[m14a] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
