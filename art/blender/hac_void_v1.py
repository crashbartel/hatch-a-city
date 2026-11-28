"""Hatch a City - Void set v1 (worker B63, M13 Part 3, row A10). Report: docs/m13/B63_void_art.md.
NOT wired into the game: the import recipe and its manifest are DRAFTS in B63_scratch/ (ImportVoid.luau,
VoidManifest.luau); nothing under src/ or studio/ is touched.

Art for the ONE Void Legendary reveal prototype ("Star-stitch", contract A6):
  void_stargazer_cottage   Stargazer Cottage (Legendary, Home): round indigo cottage, starry midnight roof, brass
                           telescope. SIX build pieces sharing ONE origin (ground centre), in build order:
                           foundation, walls, roof, trim, chimney, signature  (+ stage1_lights: the lit window panes
                           and the porch-lamp glass, ONE emissive colour, the game's window-light convention)
  void_stargazer_cottage_full   the six pieces merged into one mesh (placed-building / icon use; same lights mesh)
  void_egg                 the Void egg shell for the reveal: lid (top cap, hinges back) + shell (lower, sinks away)
  egg_void                 the closed Void egg as one mesh (shop / inventory icon)

Pipeline = hac_decor_v1.py: the SHARED kit art/blender/hac_suburban_kit.py is imported READ-ONLY and re-pointed at
runtime (never edited): its 39 suburban palette columns are kept, void columns appended, written as
art/export/void_v1/hac_void_palette.png; mesh prefix rbxasset://HAC/void_v1/. 1 unit = 1 stud, origin = base centre
(ground, Y 0), Blender +Y = Roblox -Z (front), +Z up. Scale / budget = the suburban_high Legendaries (footprint 7.4,
height cap 15, 2,400 tris incl. every object, <= 10 parts). Egg = the eggs_v2 / v3 body (2.6 wide, 3.2 tall, origin
egg bottom centre, seam mean 1.9, front +Y).

Run HEADLESS only (one job at a time; the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_void_v1.py -- <mode>
Modes: stats    build + stats + checks
       renders  build + all renders -> evidence/2026-11-18/m13p3/B63_*.png, save .blend; no export
       export   build, export OBJ/FBX, convert .mesh v2.00 + manifest + DRAFT Luau manifest, .blend (no renders)
       all      export + renders
Plain Python 3:
  python art/blender/hac_void_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs / Luau
"""
import os, sys, json, math, random, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "void_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-18", "m13p3")
BLEND = os.path.join(HERE, "hac_void_v1.blend")
SCRATCH = os.path.join(PROJ, "B63_scratch")
LUAU = os.path.join(SCRATCH, "VoidManifest.luau")      # DRAFT (studio/ when approved by the lead)
BUILD_JSON = "void_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_void_palette.png"
MESH_PREFIX = "rbxasset://HAC/void_v1/"
FORMAT = "hac-void-v1/1"
GENERATOR = "art/blender/hac_void_v1.py"
# reference art (read only, renders only)
REF_TURRET = os.path.join(PROJ, "art", "export", "suburban_v1", "high", "obj", "sb_turret_house.obj")
REF_STONEGATE = os.path.join(PROJ, "art", "export", "suburban_v1", "high", "obj", "sb_stonegate_lodge.obj")
REF_SUB_PAL = os.path.join(PROJ, "art", "export", "suburban_v1", "hac_suburban_palette.png")
REF_EGGS = os.path.join(PROJ, "art", "export", "eggs_v3", "obj")
REF_EGG_PAL = os.path.join(PROJ, "art", "export", "eggs_v3", "hac_egg_palette_v3_freebuild.png")
REF_CRADLE = os.path.join(PROJ, "art", "export", "cradle.obj")
EGGS_V3 = ["contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial"]

# ------------------------------------------------------------------ palette: suburban columns 0..38 + void 39..
# nothing pure white (the ground is snow); the building is cool indigo / midnight with warm gold, brass and wood
VOID_COLOURS = [
    ("vd_stone",        "BDB6CC", False),   # plinth top, chimney band (lavender stone)
    ("vd_stone_dark",   "8A84A6", False),   # plinth sides, chimney stack
    ("vd_wall",         "5E58B8", False),   # the indigo wall drum
    ("vd_wall_dark",    "433E92", False),   # wall foot band
    ("vd_attic",        "B48A5E", False),   # warm wood: top of the drum, roof deck
    ("vd_roof",         "263372", False),   # midnight-blue roof
    ("vd_roof_light",   "3A4C98", False),   # roof band
    ("vd_roof_dark",    "1B2453", False),   # roof underside
    ("vd_gold",         "F2C14E", False),   # stars, eave ring, deck rim, star emblem
    ("vd_brass",        "D69B3A", False),   # telescope tube
    ("vd_brass_dark",   "8F6024", False),   # tube rings, fork
    ("vd_iron",         "3B3F55", False),   # pedestal, lamp, chimney cap
    ("vd_cream",        "EFE3CF", False),   # window / door frames (never white)
    ("vd_door",         "B5703F", False),   # wooden door
    ("vd_leaf",         "4C8F6A", False),   # two shrubs
    ("vd_egg_low",      "34318A", False),   # egg: lower body (indigo)
    ("vd_egg_band",     "1F2259", False),   # egg: the star band (deep navy)
    ("vd_egg_violet",   "5E3AA6", False),   # egg: upper shell / lid (violet)
    ("vd_egg_top",      "7B4BC4", False),   # egg: lid crown
    ("vd_nebula",       "B470DA", False),   # egg: nebula swirl core (orchid)
    ("vd_nebula_soft",  "8B5BCF", False),   # egg: nebula swirl edge
    ("vd_lining",       "6E52BC", False),   # egg: inside of lid and shell (lighter than outside: reads lit)
    ("vd_star_pale",    "FFE9A8", False),   # egg: pale stars
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + VOID_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9, "the void set is authored at 1 unit = 1 stud (K.FOOT must stay FOOT_REF)"

BUILD_ORDER = ["foundation", "walls", "roof", "trim", "chimney", "signature"]
BID = "void_stargazer_cottage"
# asset id, display name, template name under Assets.Void, tri budget, castShadow
ASSETS = [
    (BID, "Stargazer Cottage", "void_stargazer_cottage", K.BUDGET["Legendary"], True),
    (BID + "_full", "Stargazer Cottage (merged)", "void_stargazer_cottage_full", K.BUDGET["Legendary"], True),
    ("void_egg", "Void Egg shell (lid + shell)", "void_egg_shell", 900, True),
    ("egg_void", "Void Egg (closed, icon)", "egg_void", 900, True),
]
ASSET = {a[0]: a for a in ASSETS}
FOOT = K.FOOT                     # 7.4: the Legendary footprint (K.FOOT)
HEIGHT_CAP = K.HEIGHT_LIMIT["Legendary"]   # 15.0

# egg body (hac_eggs_v2.py: A, H, ZC, Q_LO, Q_HI, SEAM_Y) - the same outline, lathed instead of voxelised
EGG_A, EGG_H, EGG_ZC, EGG_QLO, EGG_QHI = 1.3, 3.2, 1.2, 3.6, 1.7
SEAM_Y, SEAM_AMP, EGG_SIDES = 1.9, 0.12, 16
LINING = 0.1                      # shell thickness
LID_OPEN_DEG = 110.0              # suggested open angle (positive about Roblox +X = top goes to the back, +Z)


def egg_r(z):
    q = EGG_QLO if z < EGG_ZC else EGG_QHI
    t = (EGG_ZC - z) / EGG_ZC if z < EGG_ZC else (z - EGG_ZC) / (EGG_H - EGG_ZC)
    if t >= 1.0:
        return 0.0
    return EGG_A * (1.0 - t ** q) ** (1.0 / q)


def seam_z(i):
    """zig-zag seam: vertex i of EGG_SIDES (i = 0 front +Y, counter-clockwise); even = tooth up, odd = down"""
    return SEAM_Y + (SEAM_AMP if i % 2 == 0 else -SEAM_AMP)


HINGE_Z = seam_z(EGG_SIDES // 2)                     # back vertex (i = 8, Blender -Y) is a tooth top
HINGE_R = egg_r(HINGE_Z)

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


def b2r(p):
    """Blender (x, y, z) -> Roblox (x, z, -y)"""
    return [round(p[0], 4) + 0.0, round(p[2], 4) + 0.0, round(-p[1], 4) + 0.0]


# ================================================================== Blender side
if IN_BLENDER:
    V = Vector
    rot_xyz = K.rot_xyz
    RAD = math.radians

    def rng_for(name):
        return random.Random(zlib.crc32(name.encode()))      # seeded per piece (vault gotchas, nuance 4)

    # -------------------------------------------------------------- geometry helpers
    def frustum(b, z0, z1, r0, r1, mat, sides=12, rot=15.0, bottom=None, top=None, cx=0.0, cy=0.0):
        A = [V((cx + x, cy + y, z0)) for x, y in K.ngon_pts(0, 0, r0, sides, rot)]
        B = [V((cx + x, cy + y, z1)) for x, y in K.ngon_pts(0, 0, r1, sides, rot)]
        return b.ring_solid(A, B, mat, cap_a=bottom, cap_b=top)

    def facet(a_deg, d):
        """frame on a wall facet whose outward normal points at azimuth a_deg (0 = +X, 90 = front +Y); d = facet
        distance from the axis. R maps local (u, w, v) = (along the facet, outward, up); at(u, w, v) -> world"""
        Rz = Matrix.Rotation(RAD(a_deg - 90.0), 3, "Z")

        def at(u, w, v):
            return Rz @ V((u, d + w, 0.0)) + V((0, 0, v))
        M = Rz.to_4x4() @ Matrix.Translation((0, d, 0))
        return Rz, at, M

    def star(b, c, n, r_out, mat, points=4, inner=0.42, up=0.07, down=0.06, spin=0.0):
        """flat star (bipyramid fan, 4 * points tris) lying on a surface with outward normal n"""
        n = V(n).normalized()
        R = n.to_track_quat("Z", "Y").to_matrix()
        C = V(c)
        bm = b.bm
        ring = []
        for i in range(2 * points):
            r = r_out if i % 2 == 0 else r_out * inner
            a = RAD(spin) + math.pi * i / points
            ring.append(bm.verts.new(C + R @ V((r * math.cos(a), r * math.sin(a), 0.0))))
        top, bot = bm.verts.new(C + n * up), bm.verts.new(C - n * down)
        for i in range(2 * points):
            j = (i + 1) % (2 * points)
            b._face((ring[i], ring[j], top), mat)
            b._face((ring[j], ring[i], bot), mat)

    # -------------------------------------------------------------- the cottage (front = +Y)
    PLINTH_TOP, WALL_TOP, WALL_R = 0.75, 4.9, 2.6
    WALL_D = WALL_R * math.cos(math.pi / 12)          # facet apothem (12 sides, rot 15: facets at 0, 30, ... deg)
    ROOF_Z0, ROOF_EAVE_R, FLARE_Z, FLARE_R, DECK_Z, DECK_R = 5.02, 3.2, 5.7, 2.55, 9.3, 0.98
    PIVOT_Z = 10.55                                     # telescope altitude axis
    TEL_AZ, TEL_ALT = 42.0, 34.0                        # points to the front-right sky
    CHIM_AZ, CHIM_R = 152.0, 1.95                       # chimney: left side, a little to the front

    def roof_r(z):
        """radius of the roof's upper cone at height z"""
        return FLARE_R + (DECK_R - FLARE_R) * (z - FLARE_Z) / (DECK_Z - FLARE_Z)

    def c_foundation(b, rng):
        """lawn lot (the suburban kit's plate, as every Legendary) + a round lavender stone plinth with a lip, two
        front steps, a short path, a few proud stones and two small shrubs"""
        G = K.lot(b)                                                        # 7.2 x 7.2 lawn plate, top 0.2
        frustum(b, 0.02, PLINTH_TOP - 0.1, 2.95, 2.95, "vd_stone_dark", top="vd_stone")
        frustum(b, PLINTH_TOP - 0.12, PLINTH_TOP, 3.03, 3.0, "vd_stone", bottom="vd_stone_dark")
        for i in range(5):                                                  # proud stones on the front half
            a = 135.0 + i * 52.0 + rng.uniform(-8, 8)
            R, at, _ = facet(a, 2.95 * math.cos(math.pi / 12) - 0.02)
            b.box(at(0, 0.02, rng.uniform(0.32, 0.45)), (rng.uniform(0.42, 0.62), 0.1, rng.uniform(0.16, 0.24)),
                  "vd_stone", R)
        y0 = 2.95 * math.cos(math.pi / 12) - 0.05
        b.bounds(-0.78, 0.78, y0, y0 + 0.42, 0.02, 0.5, "vd_stone_dark")        # upper step
        b.box((0, y0 + 0.21, 0.5), (1.56, 0.42, 0.06), "vd_stone")
        b.bounds(-0.92, 0.92, y0 + 0.1, y0 + 0.76, 0.02, 0.32, "vd_stone_dark")  # lower step
        b.box((0, y0 + 0.43, 0.32), (1.84, 0.66, 0.05), "vd_stone")
        K.path_strip(b, -0.55, 0.55, y0 + 0.74, 3.58, G, mat="path_stone")
        for sx in (-1, 1):                                                  # two shrubs flanking the steps
            x, y = sx * 1.75, 3.0
            b.ico((x, y, G + 0.3), 0.42, "vd_leaf", sub=1, scale_=(1.0, 1.0, 0.85), under="leaf_dark")
            star(b, (x + 0.05 * sx, y + 0.1, G + 0.68), (0.1 * sx, 0.3, 1.0), 0.16, "vd_gold", points=4)

    def c_walls(b, rng):
        """the round indigo drum: 12 facets, a dark foot band, a gold belt under the eave; the top is closed in warm
        wood (so with the roof missing it reads as a finished deck, never an empty hole)"""
        frustum(b, PLINTH_TOP - 0.02, WALL_TOP, WALL_R, WALL_R, "vd_wall", top="vd_attic")
        frustum(b, PLINTH_TOP - 0.02, PLINTH_TOP + 0.32, WALL_R + 0.05, WALL_R + 0.05, "vd_wall_dark")
        frustum(b, WALL_TOP - 0.24, WALL_TOP - 0.08, WALL_R + 0.05, WALL_R + 0.05, "vd_gold")

    def c_roof(b, rng):
        """midnight cone with a flared eave, a lighter band, a flat round star-gazing deck on top (gold rim, wood
        floor) and a sprinkle of small gold stars"""
        frustum(b, WALL_TOP - 0.06, ROOF_Z0, ROOF_EAVE_R - 0.08, ROOF_EAVE_R - 0.08, "vd_gold")     # eave ring
        frustum(b, ROOF_Z0, FLARE_Z, ROOF_EAVE_R, FLARE_R, "vd_roof", bottom="vd_roof_dark")
        zb0, zb1 = 7.25, 7.5
        frustum(b, FLARE_Z, zb0, FLARE_R, roof_r(zb0), "vd_roof")
        frustum(b, zb0, zb1, roof_r(zb0) + 0.03, roof_r(zb1) + 0.03, "vd_roof_light")
        frustum(b, zb1, DECK_Z, roof_r(zb1), DECK_R, "vd_roof")
        frustum(b, DECK_Z - 0.05, DECK_Z + 0.14, DECK_R + 0.16, DECK_R + 0.16, "vd_gold", top="vd_attic")
        # stars: seeded scatter on the upper cone + a few on the flare, never on the chimney / telescope side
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

    def c_trim(b, lit, rng):
        """everything ON the walls: arched wooden door with a cream frame and a little hood, a gold star over it, a
        porch lantern, round windows (cream frames, dark glass; the lit panes go to stage1_lights)"""
        R, at, M = facet(90.0, WALL_D)
        hw, v0, vs = 0.5, PLINTH_TOP, PLINTH_TOP + 1.55
        arch = [(-hw, v0), (hw, v0)] + [(hw * math.cos(math.pi * i / 6), vs + hw * math.sin(math.pi * i / 6))
                                        for i in range(7)]
        frame = [(x * 1.24, v0 + (z - v0) * 1.07) for x, z in arch]
        b.prism_y(frame, -0.03, 0.09, "vd_cream", M=M)
        b.prism_y(arch, 0.05, 0.15, "vd_door", M=M)
        b.box(at(0.0, 0.15, v0 + 1.55), (0.07, 0.05, 1.5), "vd_iron", R)                  # centre plank line
        b.box(at(0.3, 0.19, v0 + 0.95), (0.1, 0.08, 0.1), "vd_gold", R)                   # knob
        lit.cyl(at(0.0, 0.11, v0 + 1.72), 0.17, 0.06, "lit", sides=6, R=R @ rot_xyz(x=-90))   # door spy-window
        b.cyl(at(0.0, 0.08, v0 + 1.72), 0.24, 0.08, "vd_cream", sides=6, R=R @ rot_xyz(x=-90))
        # hood over the door (a small gable on two brackets)
        hz = vs + hw * 1.07 + 0.12
        hood = [(-0.78, hz), (0.78, hz), (0.0, hz + 0.42)]
        b.prism_y(hood, -0.02, 0.58, "vd_roof", M=M)
        b.prism_y([(-0.84, hz - 0.08), (0.84, hz - 0.08), (0.84, hz), (-0.84, hz)], -0.02, 0.62, "vd_gold", M=M)
        star(b, at(0.0, 0.05, hz + 0.95), R @ V((0, 1, 0)), 0.34, "vd_gold", points=5, up=0.08, down=0.05)
        # porch lantern on the facet right of the door (image left in the front view)
        R2, at2, _ = facet(60.0, WALL_D)
        lv = PLINTH_TOP + 1.85
        b.box(at2(0.0, 0.07, lv + 0.12), (0.08, 0.14, 0.4), "vd_iron", R2)
        b.box(at2(0.0, 0.26, lv + 0.3), (0.06, 0.4, 0.06), "vd_iron", R2)
        b.box(at2(0.0, 0.4, lv - 0.17), (0.3, 0.3, 0.05), "vd_iron", R2)
        b.cone(at2(0.0, 0.4, lv + 0.17), 0.26, 0.2, "vd_iron", sides=4, R=R2, rot=45)
        lit.box(at2(0.0, 0.4, lv), (0.22, 0.22, 0.32), "lit", R2)
        # round windows: (azimuth, height, radius)
        # (the back, 240..300 deg, is never seen by the Build or hatch cameras: no window there)
        wins = [(30.0, 2.55, 0.46), (150.0, 2.55, 0.46), (210.0, 2.55, 0.38), (330.0, 2.55, 0.38),
                (120.0, 4.0, 0.3), (0.0, 3.95, 0.34)]
        for a, v, r in wins:
            Rw, atw, _ = facet(a, WALL_D)
            Rr = Rw @ rot_xyz(x=-90)
            b.cyl(atw(0, -0.03, v), r + 0.12, 0.16, "vd_cream", sides=8, R=Rr, rot=22.5)
            b.cyl(atw(0, 0.05, v), r, 0.08, "glass_dark", sides=8, R=Rr, rot=22.5)
            lit.cyl(atw(0, 0.12, v), r - 0.05, 0.03, "lit", sides=8, R=Rr, rot=22.5)
            if r > 0.4:
                b.box(atw(0, 0.15, v), (r * 2, 0.05, 0.07), "vd_cream", Rw)                 # muntin cross
                b.box(atw(0, 0.15, v), (0.07, 0.05, r * 2), "vd_cream", Rw)
                b.box(atw(0, 0.1, v - r - 0.16), (r * 2 + 0.3, 0.22, 0.09), "vd_cream", Rw)   # sill

    def c_chimney(b, rng):
        """a small crooked stone chimney on the roof's left flank: the lower stack leans in, the upper stack out"""
        ca, sa = math.cos(RAD(CHIM_AZ)), math.sin(RAD(CHIM_AZ))
        Rz = Matrix.Rotation(RAD(CHIM_AZ), 3, "Z")         # local X = radial outward
        z0 = 7.05 - 0.9
        base = V((CHIM_R * ca, CHIM_R * sa, z0))
        segs = [(1.95, -9.0, 0.7, "vd_stone_dark"), (1.05, 19.0, 0.6, "vd_stone_dark")]
        p = base
        R0 = Rz @ Matrix.Rotation(RAD(segs[0][1]), 3, "Y")
        for h, tilt, w, mat in segs:
            Rt = Rz @ Matrix.Rotation(RAD(tilt), 3, "Y")
            u = Rt @ V((0, 0, 1))
            b.box(p + u * h / 2, (w, w, h), mat, Rt)
            p = p + u * h
            Rlast, ulast = Rt, u
        b.box(p - ulast * 0.66, (0.66, 0.66, 0.16), "vd_stone", Rlast)                     # band at the kink
        b.box(p + ulast * 0.07, (0.8, 0.8, 0.14), "vd_iron", Rlast)                        # cap
        b.cyl(p + ulast * 0.14, 0.13, 0.3, "vd_brass_dark", sides=6, R=Rlast)              # pot
        for i in range(3):                                                                 # a few proud stones
            q = base + (R0 @ V((0.34, rng.uniform(-0.18, 0.18), 1.2 + 0.3 * i)))
            b.box(q, (0.06, rng.uniform(0.2, 0.3), 0.14), "vd_stone", R0)

    def c_signature(b, rng):
        """the brass telescope on its fork mount, on the roof deck, aimed at the front-right sky"""
        b.cyl((0, 0, DECK_Z + 0.1), 0.34, 0.16, "vd_brass_dark", sides=8)                   # base plate
        b.cyl((0, 0, DECK_Z + 0.24), 0.2, PIVOT_Z - DECK_Z - 0.62, "vd_iron", sides=8, r2=0.15)   # pedestal
        az, alt = RAD(TEL_AZ), RAD(TEL_ALT)
        d = V((math.cos(az) * math.cos(alt), math.sin(az) * math.cos(alt), math.sin(alt)))
        side = V((-math.sin(az), math.cos(az), 0.0))
        Ryaw = Matrix.Rotation(az - math.pi / 2, 3, "Z")
        yoke_z = PIVOT_Z - 0.5
        b.cyl((0, 0, yoke_z - 0.14), 0.24, 0.16, "vd_brass", sides=8)                       # turntable
        b.box((0, 0, yoke_z + 0.05), (0.92, 0.18, 0.12), "vd_brass", Ryaw)                  # yoke bar
        for s in (-1, 1):
            arm = V((0, 0, yoke_z + 0.05)) + side * (0.42 * s)
            b.box(arm + V((0, 0, 0.27)), (0.1, 0.12, 0.56), "vd_brass_dark", Ryaw)          # fork arms
        P = V((0, 0, PIVOT_Z))
        Rt = d.to_track_quat("Z", "Y").to_matrix()
        back, front = P - d * 1.25, P + d * 1.95
        b.cyl(back, 0.27, 1.25 + 0.95, "vd_brass", sides=12, r2=0.31, R=Rt)                 # main tube
        b.cyl(back + d * 2.2, 0.36, 1.0, "vd_brass", sides=12, r2=0.38, R=Rt)               # dew shield
        for t, r, h in ((0.0, 0.31, 0.14), (1.25, 0.34, 0.12), (2.12, 0.39, 0.12), (3.12, 0.42, 0.1)):
            b.cyl(back + d * t, r, h, "vd_brass_dark", sides=12, R=Rt)                      # rings
        b.cyl(front - d * 0.04, 0.33, 0.06, "glass_light", sides=12, R=Rt)                  # objective lens
        b.cyl(back - d * 0.32, 0.1, 0.34, "vd_iron", sides=6, R=Rt)                         # eyepiece
        b.cyl(back - d * 0.42, 0.14, 0.1, "vd_brass_dark", sides=6, R=Rt)
        up = d.cross(side).normalized()                                                      # finder scope
        fb = P - d * 0.35 + up * 0.45
        b.cyl(fb, 0.08, 0.9, "vd_brass_dark", sides=6, R=Rt)
        for t in (0.15, 0.7):
            b.box(P - d * 0.35 + d * t + up * 0.36, (0.05, 0.05, 0.16), "vd_brass_dark", Rt)
        star(b, front - d * 0.5 + up * 0.385, up, 0.17, "vd_gold", points=4)                # gold star on the shield

    # -------------------------------------------------------------- the egg (front = +Y, lathe of the v2 outline)
    def egg_ring(z_of_i, inset=0.0):
        pts = []
        for i in range(EGG_SIDES):
            z = z_of_i(i)
            r = max(egg_r(z) - inset, 0.05)
            a = math.pi / 2 + 2 * math.pi * i / EGG_SIDES
            pts.append(V((r * math.cos(a), r * math.sin(a), z)))
        return pts

    def egg_rings(part):
        """outer rings of the lower shell ('shell'), the lid ('lid') or the whole egg ('closed'), bottom to top"""
        GOLD = 0.07
        lower = [lambda i, z=z: z for z in (0.0, 0.14, 0.5, 1.0, 1.6)] + \
                [lambda i: seam_z(i) - GOLD, lambda i: seam_z(i)]
        upper = [lambda i: seam_z(i), lambda i: seam_z(i) + GOLD] + \
                [lambda i, z=z: z for z in (2.45, 2.8, 3.06)]
        if part == "shell":
            return lower
        if part == "lid":
            return upper
        return lower + upper[1:]

    def egg_colour(th, z, part, upper_ring_gold):
        """outer face colour from the face centre (azimuth th in degrees, height z)"""
        if upper_ring_gold:
            return "vd_gold"
        if 1.0 <= z < 1.6:
            return "vd_egg_band"
        s = (th / 360.0 + z * 0.24) % 1.0                 # two-arm nebula swirl (diagonal spiral bands)
        s2 = (th / 360.0 - z * 0.17 + 0.5) % 1.0
        if z >= 1.6 and (0.05 < s < 0.15 or 0.55 < s < 0.6):
            return "vd_nebula"
        if (z >= 1.6 and (0.0 < s < 0.05 or 0.15 < s < 0.22 or 0.5 < s < 0.55)) or (z < 1.0 and 0.08 < s2 < 0.22):
            return "vd_nebula_soft"
        if z < 1.0:
            return "vd_egg_low"
        return "vd_egg_top" if z > 2.6 else "vd_egg_violet"

    def egg_surface(b, part):
        """outer surface (+ inner lining and gold rim for lid / shell); closed solid either way"""
        bm = b.bm
        rings_f = egg_rings(part)
        outer = [[bm.verts.new(p) for p in egg_ring(f)] for f in rings_f]
        n = EGG_SIDES
        gold_bands = set()
        for k in range(len(rings_f) - 1):
            zA = sum(v.co.z for v in outer[k]) / n
            zB = sum(v.co.z for v in outer[k + 1]) / n
            if abs(zA - zB) < 0.1 and SEAM_Y - 0.2 < zA < SEAM_Y + 0.2:
                gold_bands.add(k)
        for k in range(len(outer) - 1):
            A, B = outer[k], outer[k + 1]
            for i in range(n):
                j = (i + 1) % n
                c = (A[i].co + A[j].co + B[i].co + B[j].co) / 4
                th = math.degrees(math.atan2(-c.x, c.y)) % 360.0
                b._face((A[i], A[j], B[j], B[i]), egg_colour(th, c.z, part, k in gold_bands))
        bot = egg_ring(lambda i: 0.0)
        if part in ("shell", "closed"):
            b._face(list(reversed(outer[0])), "vd_egg_low")                 # flat foot (r 0.05 ngon at z 0)
        if part in ("lid", "closed"):
            apex = bm.verts.new(V((0, 0, EGG_H)))
            for i in range(n):
                b._face((outer[-1][i], outer[-1][(i + 1) % n], apex), "vd_egg_top")
        if part == "closed":
            return outer
        # inner lining (offset LINING inward) + rim between outer and inner seam rings
        if part == "shell":
            inner_f = [lambda i: 0.16, lambda i: 0.9, lambda i: 1.6, lambda i: seam_z(i)]
            inner = [[bm.verts.new(p) for p in egg_ring(f, LINING)] for f in inner_f]
            for k in range(len(inner) - 1):
                A, B = inner[k], inner[k + 1]
                for i in range(n):
                    j = (i + 1) % n
                    b._face((B[i], B[j], A[j], A[i]), "vd_lining")
            b._face(list(inner[0]), "vd_lining")                               # inner floor
            S, I = outer[-1], inner[-1]
        else:
            inner_f = [lambda i: seam_z(i), lambda i: 2.6, lambda i: 2.95]
            inner = [[bm.verts.new(p) for p in egg_ring(f, LINING)] for f in inner_f]
            for k in range(len(inner) - 1):
                A, B = inner[k], inner[k + 1]
                for i in range(n):
                    j = (i + 1) % n
                    b._face((B[i], B[j], A[j], A[i]), "vd_lining")
            iapex = bm.verts.new(V((0, 0, EGG_H - LINING - 0.02)))
            for i in range(n):
                b._face((inner[-1][(i + 1) % n], inner[-1][i], iapex), "vd_lining")
            S, I = outer[0], inner[0]
        for i in range(n):
            j = (i + 1) % n
            b._face((S[i], S[j], I[j], I[i]), "vd_gold")                       # rim
        return outer

    def egg_stars(b, part, rng):
        """the band of tiny stars (on the lower shell) + a few on the lid + the lid's star finial"""
        def on_surface(th, z, r_out, mat, points, spin):
            a = math.pi / 2 + RAD(th)
            r = egg_r(z)
            dz = 0.02
            dr = (egg_r(z + dz) - egg_r(z - dz)) / (2 * dz)
            nrm = V((math.cos(a), math.sin(a), -dr))
            c = V((r * math.cos(a), r * math.sin(a), z))
            star(b, c, nrm, r_out, mat, points=points, up=0.05, down=0.05, spin=spin)
        if part in ("shell", "closed"):
            for i in range(10):                                             # the star band, two staggered rows
                th = i * 36.0 + rng.uniform(-4, 4)
                z = 1.2 if i % 2 == 0 else 1.42
                on_surface(th, z, 0.14 if i % 2 == 0 else 0.1, "vd_gold" if i % 2 == 0 else "vd_star_pale",
                           4, rng.uniform(0, 90))
        if part in ("lid", "closed"):
            for th, z, r in ((25.0, 2.55, 0.11), (150.0, 2.75, 0.09), (250.0, 2.45, 0.1)):
                on_surface(th, z, r, "vd_star_pale", 4, th)
            b.cyl((0, 0, EGG_H - 0.04), 0.05, 0.2, "vd_gold", sides=4)            # finial: a stalk + a standing star
            bm = b.bm
            C, pts = V((0, 0, EGG_H + 0.36)), 5
            ring = []
            for i in range(2 * pts):
                r = 0.22 if i % 2 == 0 else 0.1
                a = math.pi / 2 + math.pi * i / pts
                ring.append(bm.verts.new(C + V((r * math.cos(a), 0.0, r * math.sin(a)))))
            fwd, bwd = bm.verts.new(C + V((0, 0.07, 0))), bm.verts.new(C + V((0, -0.07, 0)))
            for i in range(2 * pts):
                j = (i + 1) % (2 * pts)
                b._face((ring[i], ring[j], fwd), "vd_gold")
                b._face((ring[j], ring[i], bwd), "vd_gold")

    # -------------------------------------------------------------- assemble the assets
    def build_cottage(get):
        """get(role) -> Builder; roles = BUILD_ORDER + 'stage1_lights'"""
        lit = get("stage1_lights")
        c_foundation(get("foundation"), rng_for(BID + ".foundation"))
        c_walls(get("walls"), rng_for(BID + ".walls"))
        c_roof(get("roof"), rng_for(BID + ".roof"))
        c_trim(get("trim"), lit, rng_for(BID + ".trim"))
        c_chimney(get("chimney"), rng_for(BID + ".chimney"))
        c_signature(get("signature"), rng_for(BID + ".signature"))

    def objects_for(aid):
        """[(object name, Builder, meta)] for one asset"""
        out = []

        def mk(oname, meta):
            bld = K.Builder(oname)
            out.append((oname, bld, meta))
            return bld
        if aid == BID:
            bs = {r: mk("%s_%s" % (BID, r), {"group": "Anim", "piece": r, "buildIndex": i + 1})
                  for i, r in enumerate(BUILD_ORDER)}
            bs["stage1_lights"] = mk(BID + "_stage1_lights", {"group": "stage1_lights", "piece": "stage1_lights",
                                                             "buildIndex": None})
            build_cottage(lambda r: bs[r])
        elif aid == BID + "_full":
            full = mk(BID + "_full", {"group": "Base", "piece": "full", "buildIndex": None})
            scrap = K.Builder("scrap_lights")
            build_cottage(lambda r: scrap if r == "stage1_lights" else full)
            scrap.bm.free()
        elif aid == "void_egg":
            for part in ("lid", "shell"):
                bld = mk("void_egg_" + part, {"group": "Shell", "piece": part, "buildIndex": None})
                egg_surface(bld, part)
                egg_stars(bld, part, rng_for("void_egg." + part))
        elif aid == "egg_void":
            bld = mk("egg_void", {"group": "Base", "piece": "egg", "buildIndex": None})
            egg_surface(bld, "closed")
            egg_stars(bld, "closed", rng_for("void_egg.shell"))
        return out

    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_void"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for aid, name, tname, budget, shadow in ASSETS:
            coll = bpy.data.collections.new(aid)
            sc.collection.children.link(coll)
            objs = []
            for oname, bld, meta in objects_for(aid):
                assert bld.tris() > 0, oname
                ob = bld.finish(coll, mats)
                assert ob.name == oname, (ob.name, oname)
                ob["hac_group"] = meta["group"]
                ob["hac_piece"] = meta["piece"]
                ob["hac_rest_loc"] = [0.0, 0.0, 0.0]
                objs.append((ob, meta))
            info[aid] = objs
        # the merged mesh must be exactly the six pieces
        tp = sum(len(p.vertices) - 2 for ob, m in info[BID] if m["group"] == "Anim" for p in ob.data.polygons)
        tf = sum(len(p.vertices) - 2 for ob, m in info[BID + "_full"] for p in ob.data.polygons)
        assert tp == tf, ("full != sum of pieces", tp, tf)
        return sc, info

    def stats(info):
        bpy.context.view_layer.update()
        out, ok = {}, True
        for aid, name, tname, budget, shadow in ASSETS:
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            objs = {}
            for ob, meta in info[aid]:
                t, lo, hi = K._ob_stats(ob)
                objs[ob.name] = {"tris": t, "sizeXYZ": [round(hi[0] - lo[0], 2), round(hi[2] - lo[2], 2),
                                                        round(hi[1] - lo[1], 2)],
                                 "bottom": round(lo[2], 3), "top": round(hi[2], 3)}
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            if aid == BID + "_full":       # the template carries the cottage's lights too
                T += sum(K._ob_stats(ob)[0] for ob, m in info[BID] if m["group"] == "stage1_lights")
            size = [round(HI[0] - LO[0], 2), round(HI[2], 2), round(HI[1] - LO[1], 2)]   # Roblox X, Y(top), Z
            reach = [round(max(abs(LO[0]), abs(HI[0])) * 2, 2), round(max(abs(LO[1]), abs(HI[1])) * 2, 2)]
            good = T <= budget and LO[2] >= -1e-6 and len(info[aid]) <= K.MAX_PARTS
            if aid.startswith(BID):
                good = good and reach[0] <= FOOT + 1e-6 and reach[1] <= FOOT + 1e-6 and HI[2] <= HEIGHT_CAP
            ok = ok and good
            out[aid] = {"tris": T, "budget": budget, "parts": len(info[aid]), "sizeXYZ": size, "reach": reach,
                        "bottom": round(LO[2], 3), "ok": good, "objects": objs}
            print("[void] %-28s tris %4d/%4d parts %d size X %5.2f  Y %5.2f  Z %5.2f  reach %s  bottom %5.2f %s" % (
                aid, T, budget, len(info[aid]), size[0], size[1], size[2], reach, LO[2], "OK" if good else "OVER"))
            for on, o in objs.items():
                print("        %-40s %4d  %s  top %.2f" % (on, o["tris"], o["sizeXYZ"], o["top"]))
        return out, ok

    # -------------------------------------------------------------- export (OBJ + FBX + build json)
    def export(sc, info):
        objdir, fbxdir = os.path.join(EXPORT, "obj"), os.path.join(EXPORT, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build_info = {"format": "hac-void-v1-build/1", "generator": GENERATOR, "kit": "art/blender/hac_suburban_kit.py",
                      "kitVersion": K.KIT_VERSION, "blender": bpy.app.version_string,
                      "palette": {"file": PALETTE_FILE, "size": [K.TEX, K.TEX], "columns": K.COLS,
                                  "column_px": K.COLW, "colours": K.palette_rows()},
                      "assets": {}}
        for aid, name, tname, budget, shadow in ASSETS:
            objs = [ob for ob, meta in info[aid]]
            for ob in sc.objects:
                ob.select_set(False, view_layer=vl)
            for ob in objs:
                ob.select_set(True, view_layer=vl)
            vl.objects.active = objs[0]
            bpy.ops.wm.obj_export(filepath=os.path.join(objdir, aid + ".obj"), export_selected_objects=True,
                                  export_animation=False, apply_modifiers=True, export_uv=True, export_normals=True,
                                  export_colors=False, export_materials=True, export_triangulated_mesh=True,
                                  export_object_groups=False, export_material_groups=False, export_vertex_groups=False,
                                  export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0,
                                  path_mode="STRIP")
            bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, aid + ".fbx"), use_selection=True,
                                     object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                     apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                     mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP", add_leaf_bones=False)
            e = {"name": name, "folder": "Void", "template": tname, "budget": budget, "castShadow": shadow,
                 "obj": "obj/%s.obj" % aid, "fbx": "fbx/%s.fbx" % aid, "objects": {}}
            for ob, meta in info[aid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                if emissive:
                    assert len(cols) == 1, (ob.name, "an emissive object must be one colour", cols)
                e["objects"][ob.name] = dict(meta, emissive=emissive, colours=cols)
            build_info["assets"][aid] = e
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

    SNOW = ("E6ECF3", "D3E6D8", "C8DFCD")

    def scene_for(name, res, night=False, samples=32):
        sc = K.new_render_scene(name, res, night=night)
        floor = [o for o in sc.collection.objects if o.name.startswith(name + "_floor")][0]
        floor.data.materials[0] = flat("g_snow_out", SNOW[0])
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        if night:
            w = sc.world
            bg = w.node_tree.nodes.get("Background")
            if bg:
                bg.inputs["Color"].default_value = (0.05, 0.07, 0.17, 1.0)
                bg.inputs["Strength"].default_value = 0.6
        return sc

    def plot_floor(sc, n=8, cell=8.0, cx=0.0, cy=0.0):
        a, c = SNOW[1], SNOW[2]
        me = bpy.data.meshes.new("plot")
        verts, faces, mi = [], [], []
        h = n * cell / 2
        for i in range(n):
            for j in range(n):
                x0, y0 = cx - h + i * cell, cy - h + j * cell
                k = len(verts)
                g = 0.12
                verts += [(x0 + g, y0 + g, 0.0), (x0 + cell - g, y0 + g, 0.0), (x0 + cell - g, y0 + cell - g, 0.0),
                          (x0 + g, y0 + cell - g, 0.0)]
                faces.append((k, k + 1, k + 2, k + 3))
                mi.append((i + j) % 2)
        k = len(verts)
        verts += [(cx - h, cy - h, -0.01), (cx + h, cy - h, -0.01), (cx + h, cy + h, -0.01), (cx - h, cy + h, -0.01)]
        faces.append((k, k + 1, k + 2, k + 3))
        mi.append(2)
        me.from_pydata(verts, [], faces)
        for m in (flat("g_snow_a", a), flat("g_snow_b", c), flat("g_snow_line", "AFC7B6")):
            me.materials.append(m)
        for p, m in zip(me.polygons, mi):
            p.material_index = m
        ob = bpy.data.objects.new("plot", me)
        sc.collection.objects.link(ob)
        return ob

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

    def orbit(dist, elev, az, target):
        e, a = RAD(elev), RAD(az)
        t = V(target)
        return t + V((dist * math.cos(e) * math.sin(a), dist * math.cos(e) * math.cos(a), dist * math.sin(e)))

    def cam_label(sc, cam, text, nx, ny, size=0.05, colour=(0.10, 0.12, 0.22), align="LEFT"):
        """text glued to the camera: (nx, ny) in -0.5..0.5 of the frame width / height at distance 1"""
        lm = K.flat_material("lab_%02x%02x%02x" % tuple(int(c * 255) for c in colour), colour, emit=True)
        cu = bpy.data.curves.new("label", "FONT")
        cu.body = text
        cu.align_x = align
        cu.align_y = "TOP"
        cu.size = size
        ob = bpy.data.objects.new("label", cu)
        ob.data.materials.append(lm)
        ob.visible_shadow = False
        ob.parent = cam
        cd = cam.data
        rx, ry = sc.render.resolution_x, sc.render.resolution_y
        if cd.sensor_fit == "VERTICAL":
            hh = math.tan(cd.angle_y / 2)
            hw = hh * rx / ry
        else:
            hw = math.tan(cd.angle_x / 2) if rx >= ry else math.tan(cd.angle_y / 2) * rx / ry
            hh = hw * ry / rx
        ob.location = (nx * 2 * hw, ny * 2 * hh, -1.0)
        sc.collection.objects.link(ob)
        return ob

    def world_label(sc, cam, text, pos, size=0.6, colour=(0.10, 0.12, 0.22)):
        lm = K.flat_material("wlab_%02x%02x%02x" % tuple(int(c * 255) for c in colour), colour, emit=True)
        cu = bpy.data.curves.new("label", "FONT")
        cu.body = text
        cu.align_x = "LEFT"
        cu.align_y = "CENTER"
        cu.size = size
        ob = bpy.data.objects.new("label", cu)
        ob.data.materials.append(lm)
        ob.visible_shadow = False
        ob.location = V(pos)
        ob.rotation_euler = cam.rotation_euler.copy()
        sc.collection.objects.link(ob)
        return ob

    def place(sc, aid, x=0.0, y=0.0, z=0.0, rz=0.0, include=None, offsets=None, rot_about=None):
        """linked copies of an asset's objects under an empty; include = set of pieces (hac_piece) to show;
        offsets = {piece: (dx, dy, dz)}; rot_about = {piece: (pivot, axis_matrix)}"""
        emp = bpy.data.objects.new("inst_" + aid, None)
        emp.location = (x, y, z)
        emp.rotation_euler = (0, 0, RAD(rz))
        sc.collection.objects.link(emp)
        for ob in bpy.data.collections[aid].objects:
            pc = ob.get("hac_piece", "")
            if include is not None and pc not in include:
                continue
            c = ob.copy()
            c.location = V((0, 0, 0))
            c.rotation_euler = (0, 0, 0)
            if rot_about and pc in rot_about:
                piv, Rm = rot_about[pc]
                M = Matrix.Translation(piv) @ Rm.to_4x4() @ Matrix.Translation(-V(piv))
                c.matrix_basis = M
            if offsets and pc in offsets:
                c.location = c.location + V(offsets[pc])
            c.parent = emp
            sc.collection.objects.link(c)
        return emp

    def import_ref(path, coll_name, keep, palette_png=None):
        """reference OBJ (read only): objects whose name passes keep(name), axis turn baked into the mesh, palette
        texture re-pointed (the MTL names it without a folder)"""
        if coll_name in bpy.data.collections:
            return bpy.data.collections[coll_name]
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = sorted([o for o in bpy.data.objects if o not in before], key=lambda o: o.name)
        coll = bpy.data.collections.new(coll_name)
        img = bpy.data.images.load(palette_png, check_existing=True) if palette_png else None
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            if not keep(o.name):
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            coll.objects.link(o)
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix.Identity(4)
            o["hac_piece"] = "ref"
            for m in o.data.materials:
                if not (m and m.node_tree):
                    continue
                for nd in m.node_tree.nodes:
                    if nd.type == "TEX_IMAGE" and img is not None:
                        nd.image = img
                        nd.interpolation = "Closest"
                    if nd.type == "BSDF_PRINCIPLED":
                        if "Roughness" in nd.inputs:
                            nd.inputs["Roughness"].default_value = 0.75
                        if "Specular IOR Level" in nd.inputs:
                            nd.inputs["Specular IOR Level"].default_value = 0.2
                        if m.name in ("lit", "lit_warm", "crack_glow") and "Emission Strength" in nd.inputs:
                            nd.inputs["Emission Strength"].default_value = 1.2
                            if "Emission Color" in nd.inputs and nd.inputs["Base Color"].links:
                                m.node_tree.links.new(nd.inputs["Base Color"].links[0].from_socket,
                                                      nd.inputs["Emission Color"])
        return coll

    def save_png(arr, path):
        import numpy as np
        h, w = arr.shape[0], arr.shape[1]
        out = bpy.data.images.new("hac_stitch_tmp", w, h, alpha=False)
        out.pixels.foreach_set(np.ascontiguousarray(arr).ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)

    def load_png(path):
        import numpy as np
        img = bpy.data.images.load(path, check_existing=False)
        iw, ih = img.size
        a = np.empty(iw * ih * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        bpy.data.images.remove(img)
        return a.reshape(ih, iw, 4)

    def stitch(paths, cols, path, pad=6):
        import numpy as np
        arrs = [load_png(p) for p in paths]
        h, w = arrs[0].shape[0], arrs[0].shape[1]
        rows = (len(arrs) + cols - 1) // cols
        full = np.ones((rows * h + (rows + 1) * pad, cols * w + (cols + 1) * pad, 4), dtype=np.float32)
        full[..., :3] = 0.18
        for k, a in enumerate(arrs):
            r, c = k // cols, k % cols
            y0 = (rows - 1 - r) * h + (rows - r) * pad      # Blender images are bottom-up
            x0 = c * w + (c + 1) * pad
            full[y0:y0 + h, x0:x0 + w] = a
        save_png(full, path)
        for p in paths:
            os.remove(p)
        return path

    def render(sc, path):
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    TARGET = (0, 0, 5.4)

    # the game's Build view (Config camera: pitch 51.95 deg landscape, FieldOfView 70 vertical, no yaw) as in B52
    PITCH, VFOV, RES_BUILD = 51.95, 70.0, (1688, 780)

    def build_cam(half=32.0, top=7.0, fill=0.86):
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

    def r_buildcam(night):
        tag = "night" if night else "day"
        sc = scene_for("r_build", RES_BUILD, night=night)
        plot_floor(sc)
        ref = import_ref(REF_TURRET, "ref_turret", lambda n: True, REF_SUB_PAL)

        def cell(i, j):
            return (28.0 - 8.0 * i, 28.0 - 8.0 * j)
        x, y = cell(3, 3)
        place(sc, BID, x, y)
        x, y = cell(5, 3)
        place(sc, "ref_turret", x, y)
        C, T = build_cam()
        co = look_cam(sc, C, T, vfov=VFOV)
        path = os.path.join(EVID, "B63_buildcam_%s.png" % tag)
        K.do_render(sc, path)
        co.data.angle_y = RAD(VFOV / 2.6)                  # same camera position, 2.6x zoom on the two houses
        co.rotation_euler = (V((cell(4, 3)[0], cell(4, 3)[1], 3.0)) - C).normalized().to_track_quat("-Z", "Y").to_euler()
        K.do_render(sc, os.path.splitext(path)[0] + "_crop.png")
        bpy.data.scenes.remove(sc)
        return path

    PRESENT = dict(dist=31.0, elev=20.0, az=-36.0)       # the hatch-present angle: close 3/4 from the front, a bit above

    def r_present(night):
        tag = "night" if night else "day"
        sc = scene_for("r_present", (1400, 1200), night=night, samples=48)
        plot_floor(sc, n=3)
        place(sc, BID)
        look_cam(sc, orbit(PRESENT["dist"], PRESENT["elev"], PRESENT["az"], TARGET), TARGET, lens=50)
        return render(sc, os.path.join(EVID, "B63_present_%s.png" % tag))

    def r_assembly():
        tmp = []
        names = {"foundation": "1  foundation", "walls": "2  walls", "roof": "3  roof", "trim": "4  trim (+ lights)",
                 "chimney": "5  chimney", "signature": "6  signature: telescope"}
        for k, piece in enumerate(BUILD_ORDER):
            sc = scene_for("r_asm", (820, 760), samples=32)
            plot_floor(sc, n=3)
            show = set(BUILD_ORDER[:k + 1])
            if k >= 3:
                show.add("stage1_lights")
            place(sc, BID, include=show)
            cam = look_cam(sc, orbit(PRESENT["dist"], PRESENT["elev"], PRESENT["az"], TARGET), TARGET, lens=50)
            cam_label(sc, cam, names[piece], -0.47, 0.47, size=0.06)
            p = os.path.join(EVID, "_tmp_asm_%d.png" % k)
            render(sc, p)
            tmp.append(p)
        return stitch(tmp, 3, os.path.join(EVID, "B63_assembly_sheet.png"))

    def r_exploded():
        sc = scene_for("r_expl", (1500, 1500), samples=48)
        plot_floor(sc, n=3)
        offs = {"foundation": (0, 0, 0), "walls": (0, 0, 1.6), "trim": (2.6, 3.4, 2.4), "roof": (0, 0, 4.2),
                "chimney": (-1.4, 0.4, 6.0), "signature": (0, 0, 7.6), "stage1_lights": (2.6, 3.4, 2.4)}
        place(sc, BID, offsets=offs)
        tgt = (0, 0, 8.5)
        cam = look_cam(sc, orbit(46.0, 16.0, -36.0, tgt), tgt, lens=50)
        rgt = cam.rotation_euler.to_matrix() @ V((1, 0, 0))      # matrix_world is not evaluated yet
        anchors = {"foundation": (0, 0, 0.6), "walls": (0, 0, 4.4), "trim": (2.6, 3.4, 5.3), "roof": (0, 0, 11.5),
                   "chimney": (-1.4, 0.4, 15.2), "signature": (0, 0, 19.0)}
        for i, piece in enumerate(BUILD_ORDER):
            a = V(anchors[piece]) + rgt * (-8.5 if piece == "trim" else 4.4)
            world_label(sc, cam, "%d %s" % (i + 1, piece), a, size=0.75)
        cam_label(sc, cam, "six pieces, one origin (ground centre)", -0.47, 0.48, size=0.03)
        return render(sc, os.path.join(EVID, "B63_exploded.png"))

    def cradle_ref():
        return import_ref(REF_CRADLE, "ref_cradle", lambda n: n == "cradle")

    def r_egg(open_):
        sc = scene_for("r_egg", (1100, 1100), samples=48)
        cradle_ref()
        place(sc, "ref_cradle")
        tgt = (0, 0, 2.2)
        if not open_:
            place(sc, "egg_void", 0, 0, 0.40)
            cam = look_cam(sc, orbit(14.0, 16.0, -30.0, tgt), tgt, lens=50)
            cam_label(sc, cam, "egg_void (closed) in the cradle", -0.47, 0.47, size=0.03)
            return render(sc, os.path.join(EVID, "B63_egg_closed.png"))
        hinge = V((0.0, -HINGE_R, HINGE_Z))
        Rm = Matrix.Rotation(RAD(LID_OPEN_DEG), 3, "X")      # +X rotation: the top goes to the back (-Y)
        place(sc, "void_egg", 0, 0, 0.40, rot_about={"lid": (hinge, Rm)})
        me = bpy.data.meshes.new("hinge")
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.035, radius2=0.035, depth=3.2,
                              matrix=Matrix.Translation(hinge + V((0, 0, 0.40))) @ Matrix.Rotation(RAD(90), 4, "Y"))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(flat("hinge_red", "E0403A", emit=True))
        hob = bpy.data.objects.new("hinge", me)
        sc.collection.objects.link(hob)
        tgt = (0, -0.4, 2.0)
        cam = look_cam(sc, orbit(15.0, 30.0, -50.0, tgt), tgt, lens=50)
        cam_label(sc, cam, "lid +%d deg about the hinge (red)" % LID_OPEN_DEG, -0.47, 0.47, size=0.03)
        return render(sc, os.path.join(EVID, "B63_egg_open.png"))

    def r_egg_lineup():
        sc = scene_for("r_eggs", (2000, 700), samples=32)
        n = len(EGGS_V3) + 1
        sp = 3.6
        xs = [(i - (n - 1) / 2) * sp for i in range(n)]
        for i, egg in enumerate(EGGS_V3):
            coll = import_ref(os.path.join(REF_EGGS, egg + ".obj"), "ref_egg_" + egg, lambda nm, e=egg: nm == e + "_Snug",
                              REF_EGG_PAL)
            place(sc, coll.name, -xs[i], 0)
        place(sc, "egg_void", -xs[-1], 0)
        tgt = (0, 0, 2.0)
        cam = look_cam(sc, orbit(46.0, 12.0, 0.0, tgt), tgt, lens=58)
        cam_label(sc, cam, "seven eggs_v3 Snug eggs, Void egg on the right", -0.48, 0.47, size=0.02)
        return render(sc, os.path.join(EVID, "B63_egg_lineup.png"))

    def r_scale():
        sc = scene_for("r_scale", (1900, 1100), samples=48)
        import_ref(REF_TURRET, "ref_turret", lambda n: True, REF_SUB_PAL)
        import_ref(REF_STONEGATE, "ref_stonegate", lambda n: True, REF_SUB_PAL)
        sp = 9.6
        for x, aid in ((sp, "ref_turret"), (0.0, BID), (-sp, "ref_stonegate")):
            K.tile(sc, x, 0, 32)
            place(sc, aid, x, 0, 0, 32)
        tgt = (0, 0, 6.0)
        cam = look_cam(sc, orbit(70.0, 18.0, 0.0, tgt), tgt, lens=50)
        cam_label(sc, cam, "Turret House 14.3  |  Stargazer Cottage 12.0  |  Stonegate Lodge 11.4", -0.48, 0.47,
                  size=0.022)
        return render(sc, os.path.join(EVID, "B63_scale_vs_suburban_high.png"))

    def renders():
        os.makedirs(EVID, exist_ok=True)
        out = [r_present(False), r_present(True), r_buildcam(False), r_buildcam(True), r_assembly(), r_exploded(),
               r_egg(False), r_egg(True), r_egg_lineup(), r_scale()]
        return out

    def save_blend():
        for sc in list(bpy.data.scenes):
            if sc.name.startswith("r_"):
                bpy.data.scenes.remove(sc)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    def main(mode):
        sc, info = build()
        st, ok = stats(info)
        result = {"ok": ok, "stats": {a: {k: st[a][k] for k in ("tris", "sizeXYZ", "reach", "bottom", "ok")}
                                      for a in st}}
        if mode == "stats":
            return result
        assert ok, "an asset is over budget / envelope / below ground"
        if mode in ("all", "export"):
            export(sc, info)
            convert()
        save_blend()
        if mode in ("all", "renders"):
            result["renders"] = renders()
            save_blend()
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def hinge_info():
    return {"point": b2r((0.0, -HINGE_R, HINGE_Z)), "axis": [1, 0, 0], "openAngleDeg": LID_OPEN_DEG,
            "note": ("Roblox axes, egg space (origin = egg bottom centre). The lid part's PivotOffset IS this point "
                     "(identity rotation). Open: lid:PivotTo(eggCF * CFrame.new(point) * CFrame.Angles(math.rad(a), 0, 0)) "
                     "with a from 0 to openAngleDeg: positive a swings the top to the back (+Z), away from the "
                     "player. The hinge is the outer back edge of the seam (a tooth top of the zig-zag).")}


def convert():
    """OBJ -> .mesh v2.00 (36-byte vertices + UVs, every file self-checked with the kit's checks), manifest.json and
    the DRAFT Luau manifest B63_scratch/VoidManifest.luau"""
    base = K._load_rbx_tool()
    build = json.load(open(os.path.join(EXPORT, BUILD_JSON), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    rbx = os.path.join(EXPORT, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh"):
            os.remove(os.path.join(rbx, old))
    man = {"format": FORMAT, "set": "void_v1", "generator": "%s + %s (read-only, re-pointed) (Blender %s)" % (
        build["generator"], build["kit"], build["blender"]),
        "axes": ("Roblox axes, studs: +Y up; origin = base centre at ground level (Y 0, nothing below); front = -Z "
                 "(Blender +Y); geometry is stored relative to the asset origin (1 x 1 x 1 holder parts at the origin). "
                 "All six cottage pieces share ONE origin (the building's ground centre): placed at the same CFrame "
                 "they form the finished building."),
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                    for c in build["palette"]["colours"]],
        "buildOrder": BUILD_ORDER, "order": [a[0] for a in ASSETS], "assets": {}}
    nfiles = 0
    for aid, e in build["assets"].items():
        objects, _, V_, T_, N_ = base.read_obj(os.path.join(EXPORT, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (aid, set(by_name) ^ set(e["objects"]))
        out = {"name": e["name"], "folder": e["folder"], "template": e["template"], "budget": e["budget"],
               "castShadow": e["castShadow"], "origin": [0, 0, 0], "objects": {}}
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        order = sorted(by_name, key=lambda n: (e["objects"][n]["buildIndex"] or 99, n))
        for oname in order:
            faces = by_name[oname]
            meta = e["objects"][oname]
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None and int(T_[ti][0] * ncols) == pal[mat]["column"], (oname, mat)
            verts, tris = base.build_mesh(faces, {}, V_, T_, N_, color=False)
            path = os.path.join(rbx, oname + ".mesh")
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == len(tris) == sum(len(c) - 2 for c, _ in faces), oname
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
            pivot = hinge_info()["point"] if meta["piece"] == "lid" else [0, 0, 0]
            out["objects"][oname] = {"mesh": oname + ".mesh", "group": meta["group"], "piece": meta["piece"],
                                     "buildIndex": meta["buildIndex"], "tris": info["faces"], "verts": info["verts"],
                                     "bbox": [lo, hi], "size": info["size"], "pivot": pivot,
                                     "emissive": meta["emissive"], "colours": meta["colours"],
                                     "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
            nfiles += 1
        if aid == BID + "_full":   # the merged template reuses the cottage's lights mesh (same file)
            lo_ = man["assets"][BID]["objects"][BID + "_stage1_lights"]
            out["objects"][BID + "_stage1_lights"] = lo_
            tot += lo_["tris"]
        assert tot <= e["budget"], (aid, "tris", tot, e["budget"])
        assert LO[1] >= -1e-3, (aid, "below ground", LO[1])
        if aid.startswith(BID):
            assert max(abs(LO[0]), abs(HI[0])) * 2 <= FOOT + 1e-3 and max(abs(LO[2]), abs(HI[2])) * 2 <= FOOT + 1e-3, aid
            assert HI[1] <= HEIGHT_CAP, aid
        out.update({"tris": tot, "parts": len(out["objects"]), "bbox": [[round(v, 3) for v in LO],
                                                                        [round(v, 3) for v in HI]],
                    "size": [round(h - l, 3) for l, h in zip(LO, HI)]})
        if aid == BID:
            out.update({"rarity": "Legendary", "family": "Home", "buildingId": BID,
                        "pieces": BUILD_ORDER, "lightsShowWith": "trim"})
        if aid == "void_egg":
            out["hinge"] = hinge_info()
            out["seam"] = {"meanY": SEAM_Y, "zigzag": SEAM_AMP, "teeth": EGG_SIDES // 2,
                           "note": "lid = everything above the zig-zag seam; shell = below; they meet exactly"}
        man["assets"][aid] = out
        print("  %-28s tris %4d/%4d parts %d size %s" % (aid, tot, e["budget"], out["parts"], out["size"]))
    with open(os.path.join(EXPORT, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(os.path.dirname(LUAU), exist_ok=True)
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_void_v1.py from art/export/void_v1/manifest.json. Do not "
                 "hand-edit. DRAFT (M13P3 B63): move to studio/VoidManifest.luau when approved.\n")
        fh.write("return [==[" + compact + "]==]\n")
    print("[void] wrote %d .mesh files" % nfiles)
    check()
    return man


def check():
    """re-read every .mesh in the manifest and re-assert counts, winding, UV columns, budgets, Luau in sync"""
    base = K._load_rbx_tool()
    man = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert man["format"] == FORMAT and list(man["assets"]) == [a[0] for a in ASSETS]
    n = 0
    seen = set()
    for aid, b in man["assets"].items():
        tot = 0
        for oname, o in b["objects"].items():
            p = os.path.join(EXPORT, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (aid, oname)
            assert K.signed_volume(p) > 0, (aid, oname)
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
            tot += info["faces"]
            if o["mesh"] not in seen:
                n += 1
                seen.add(o["mesh"])
        assert tot == b["tris"] <= b["budget"], (aid, tot)
    cot = man["assets"][BID]
    assert [o["piece"] for o in cot["objects"].values() if o["group"] == "Anim"] == BUILD_ORDER
    full = man["assets"][BID + "_full"]["objects"][BID + "_full"]["tris"]
    assert full == sum(o["tris"] for o in cot["objects"].values() if o["group"] == "Anim"), "full != pieces"
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "VoidManifest.luau out of sync"
    print("[void] check OK: %d mesh files, manifest + draft Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[void] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
