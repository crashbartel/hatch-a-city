"""Hatch a City - street set v1 (worker ST1, M15 Part B, plan sections 3.2 and 4.2). Report: docs/m15/ST1_street_set.md.
NOT wired into the game: ST2 writes the import recipe / manifest under studio/ from art/export/street_v1/manifest.json.

The middle street's dressing and the sign hardware as ONE family (same post profile, cream collar bands, maple-red
finials / leaves, green boards, dark green iron), in the house style of the winter / decor sets: faceted, flat-shaded,
one palette colour per face.

  piece             objects (mesh files)                          what
  st1_lamp          st1_lamp_Base, st1_lamp_stage1_lights          kerb lamp post, lantern glass centre at 8.0
  st1_bollard       st1_bollard_Base, st1_bollard_stage1_lights    kerb / gap-park bollard (also the median "low
                                                                   lantern" accent), light head centre at 1.82
  st1_tree_a        st1_tree_a_Base                                round median tree, canopy radius <= 2.5
  st1_tree_b        st1_tree_b_Base                                tiered median pine, radius <= 2.5
  st1_planter       st1_planter_Base                               square flower planter 2.8 x 2.8
  st1_planter_nose  st1_planter_nose_Base                          rounded nose planter for the median ends
  st1_hedge         st1_hedge_Base                                 low hedge, exactly 10 long, tiles end to end
  st1_shrub         st1_shrub_Base                                 round shrub accent
  st1_topiary       st1_topiary_Base                               topiary ball in a pot accent
  st1_post          st1_post_Base                                  plain sign post (fingerposts), same profile
  st1_blade_post    st1_blade_post_Base                            street-name post: saddle top at 8.5
  st1_blade_cap     st1_blade_cap_Base                             maple-leaf end cap for a blade of ANY length
  st1_finger_tip    st1_finger_tip_Base                            arrow end of a wayfinding arm of any length
  st1_hanger        st1_hanger_Base                                wall bracket + hook for shop boards (used in pairs)

Snow: the set's palette has "top" colour columns (leaf / pine / hedge tops, planter rims, lamp and post caps). The
snow palette twin hac_street_palette_snow.png repaints ONLY those columns snow white (the A26 / tools/snow_palettes.py
mechanism: same size, same columns, only the snow columns differ), so a TextureId swap turns every top white.

Pipeline = hac_decor_v1.py: the shared kit art/blender/hac_suburban_kit.py is imported READ-ONLY and re-pointed at
runtime (never edited). 1 unit = 1 stud, origin = base centre at ground (z = 0), Blender +Y = Roblox -Z (front).
Own palette (32 columns used of 64); the emissive colour sits in column 31 (u ~ 0.49), inside the white disc of the
night glow texture World.warmPart swaps in.

Run HEADLESS only (one job at a time; the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_street_v1.py -- <mode>
Modes: stats    build + stats
       renders  build + renders (evidence/2026-11-22/m15/ST1/), save .blend; no export
       all      build, export OBJ/FBX, .mesh v2.00 + manifest + snow twin, .blend, renders
Plain Python 3:
  python art/blender/hac_street_v1.py --check    re-read every .mesh + both palettes, re-assert everything
"""
import os, sys, json, math, random, zlib, struct

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "street_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-22", "m15", "ST1")
BLEND = os.path.join(HERE, "hac_street_v1.blend")
BUILD_JSON = "street_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_street_palette.png"
SNOW_FILE = "hac_street_palette_snow.png"
MESH_PREFIX = "rbxasset://HAC/street_v1/"
FORMAT = "hac-street-v1/1"
GENERATOR = "art/blender/hac_street_v1.py"

# ------------------------------------------------------------------ palette (own; neighbours similar)
# (name, hex, emissive). Columns marked SNOW below are repainted in the twin.
PALETTE = [
    ("st_iron_dark",    "1F302B", False),   # 0  undersides of iron, lantern roof plate
    ("st_iron",         "2E463E", False),   # 1  posts, frames, brackets (deep green iron)
    ("st_cap_top",      "38544A", False),   # 2  SNOW: up-facing caps (lamp roof, post caps, base tops)
    ("st_sign_dark",    "245A45", False),   # 3  board-green shade
    ("st_sign",         "2E6F55", False),   # 4  board green (= winter wn_sign), finger tips
    ("st_pine_dark",    "22513C", False),   # 5  pine skirts underside
    ("st_pine",         "2F6E50", False),   # 6  pine tiers
    ("st_pine_top",     "3B7F5C", False),   # 7  SNOW: upper half of each pine tier
    ("st_hedge_dark",   "275C31", False),   # 8  hedge foot
    ("st_hedge",        "3B8C40", False),   # 9  hedge sides
    ("st_hedge_top",    "5AA84A", False),   # 10 SNOW: hedge top
    ("st_leaf_dark",    "2E6E35", False),   # 11 canopy undersides
    ("st_leaf",         "4F9A45", False),   # 12 canopy sides
    ("st_leaf_top",     "6BB650", False),   # 13 SNOW: canopy tops, planter mounds
    ("st_bark",         "7A5238", False),   # 14 trunks
    ("st_bark_dark",    "5C3D2A", False),   # 15 trunk shade, soil
    ("st_planter_dark", "B9A27C", False),   # 16 planter body shade
    ("st_planter",      "D9C59B", False),   # 17 planter body (warm cream stone)
    ("st_rim",          "EADBB8", False),   # 18 planter rims (sides)
    ("st_rim_top",      "F1E5C8", False),   # 19 SNOW: planter rim tops
    ("st_cream",        "F1E2BF", False),   # 20 collar bands, blade end bars
    ("st_stone",        "C9BFAF", False),   # 21 grate / pads
    ("st_stone_dark",   "978B7C", False),   # 22
    ("st_red_dark",     "962F2E", False),   # 23 maple red shade
    ("st_red",          "C8433F", False),   # 24 maple red: leaves, finials
    ("st_bloom_rose",   "EE5A87", False),   # 25
    ("st_bloom_gold",   "FFC233", False),   # 26
    ("st_bloom_violet", "9063DC", False),   # 27
    ("st_bloom_white",  "FFF1D6", False),   # 28 (cream, never pure white)
    ("st_gold",         "E0B04A", False),   # 29
    ("st_spare",        "808080", False),   # 30 (unused)
    ("lit",             "FFC85E", True),    # 31 lantern glass (stage1_lights, Neon in Studio)
]
SNOW_COLS = {"st_cap_top": "F0F4F8", "st_pine_top": "F0F4F8", "st_hedge_top": "F0F4F8", "st_leaf_top": "F0F4F8",
             "st_rim_top": "E6ECF3"}
K.PALETTE = list(PALETTE)
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9

# ------------------------------------------------------------------ the set
# id, name, budget (tris, all objects), uses on the planned street (plan 3.1 / 3.2 / 4), castShadow
PIECES = [
    ("st1_lamp", "Street lamp", 160, 28, True),
    ("st1_bollard", "Bollard / low lantern", 100, 8 + 3, True),       # 8 gap-park bollards + 3 median accents
    ("st1_tree_a", "Median tree (round)", 260, 5, True),
    ("st1_tree_b", "Median tree (pine)", 260, 4, True),
    ("st1_planter", "Flower planter", 130, 18, True),
    ("st1_planter_nose", "Nose planter", 160, 8, True),
    ("st1_hedge", "Hedge 10", 180, 18, True),
    ("st1_shrub", "Round shrub", 110, 3, True),
    ("st1_topiary", "Topiary ball", 140, 3, True),
    ("st1_post", "Sign post", 140, 4, True),                          # 4 fingerposts (plan 3.1, 4.2)
    ("st1_blade_post", "Street-name post", 180, 2, True),             # Maple Lane at x -88, its twin at 88
    ("st1_blade_cap", "Blade end cap", 110, 4, True),
    ("st1_finger_tip", "Fingerpost arrow tip", 30, 8, True),          # 2 arms per fingerpost
    ("st1_hanger", "Shop board bracket", 80, 4, True),                # Egg Shop, Garden Stall: a pair each
]
PIECE = {p[0]: p for p in PIECES}
STREET_BUDGET = 16500          # fix round 1: the lead allowed about 16,500 for the hedge
MIN_BAR = 0.18          # plan 5 item 5: nothing thinner than this (thin geometry flickers)

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

EXTRA = {}


def b2r(p):
    """Blender (x, y, z) -> Roblox (x, z, -y)"""
    return [round(p[0], 4) + 0.0, round(p[2], 4) + 0.0, round(-p[1], 4) + 0.0]


# ================================================================== Blender side
if IN_BLENDER:
    V = Vector
    rot_xyz = K.rot_xyz
    RAD = math.radians

    def rng_for(bid):
        return random.Random(zlib.crc32(bid.encode()))

    def paint_by_normal(b, verts, top, side, under, ztop=0.55, zunder=-0.3, centre=None):
        """recolour the faces of a blob by their normal: up -> top, down -> under, else side"""
        fs = {f for v in verts for f in v.link_faces}
        for f in fs:
            f.normal_update()
            n = f.normal
            if centre is not None:
                c = f.calc_center_median()
                if n.dot(c - V(centre)) < 0:
                    n = -n
            nm = top if n.z > ztop else (under if n.z < zunder else side)
            f.material_index = K.PIDX[nm]

    def beam(b, p0, p1, w, h, mat):
        p0, p1 = V(p0), V(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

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

    def bloom(b, c, r, mat, up=0.12, down=0.16, rot=0.0, tilt=None, sides=5):
        """flat 5-sided bipyramid flower head (10 tris)"""
        bm = b.bm
        C = V(c)
        R = tilt if tilt is not None else Matrix.Identity(3)
        ring = [bm.verts.new(C + R @ V((r * math.cos(RAD(rot) + 2 * math.pi * i / sides),
                                         r * math.sin(RAD(rot) + 2 * math.pi * i / sides), 0))) for i in range(sides)]
        top, bot = bm.verts.new(C + R @ V((0, 0, up))), bm.verts.new(C + R @ V((0, 0, -down)))
        for i in range(sides):
            j = (i + 1) % sides
            b._face((ring[i], ring[j], top), mat)
            b._face((ring[j], ring[i], bot), mat)

    def hexc(b, z0, h, r, mat, r2=None, top=None, rot=30.0):
        """6-sided frustum on the axis (20 tris); rot 30 = a flat face toward +Y (the front)"""
        return b.cyl((0, 0, z0), r, h, mat, sides=6, r2=r2, rot=rot, top=top)

    # -------------------------------------------------------------- the family's post profile
    def post_foot(b):
        """shared base of every post: tapered iron foot 0..0.9 with a capped top, cream collar 0.9..1.08 (40 tris)"""
        hexc(b, 0.0, 0.9, 0.6, "st_iron", r2=0.42, top="st_cap_top")
        hexc(b, 0.9, 0.18, 0.44, "st_cream")
        return 1.08

    def post_shaft(b, z0, z1, r=0.21, r2=0.18):
        hexc(b, z0, z1 - z0, r, "st_iron", r2=r2)

    def cap_top(b, z, r=0.34, finial=True):
        """plate + pyramid cap + maple-red finial; returns the top height"""
        hexc(b, z, 0.12, r, "st_iron_dark")
        b.cone((0, 0, z + 0.12), r + 0.08, 0.34, "st_cap_top", sides=6, rot=30, under="st_iron_dark")
        if finial:
            octa(b, (0, 0, z + 0.62), 0.14, "st_red", rz=0.16)
            return z + 0.78
        return z + 0.46

    # -------------------------------------------------------------- pieces
    def b_lamp(S, rng):
        """kerb lamp: family foot, slim shaft, flare, hexagonal lantern (glass = stage1_lights, centre 8.0), dark
        plate, snow-capped hex roof, red finial. 9.56 tall."""
        b, lit = S.add("Base"), S.add("stage1_lights")
        z = post_foot(b)
        post_shaft(b, z, 6.95)
        hexc(b, 6.95, 0.25, 0.19, "st_iron", r2=0.44)                       # flare under the lantern
        hexc(b, 7.2, 0.14, 0.58, "st_iron_dark", top="st_iron")             # lantern floor plate
        hexc(lit, 7.34, 1.32, 0.40, "lit", r2=0.50)                         # glass 7.34..8.66, centre 8.0
        hexc(b, 8.66, 0.14, 0.64, "st_iron_dark", top="st_iron")            # roof plate
        b.cone((0, 0, 8.8), 0.76, 0.5, "st_cap_top", sides=6, rot=30, under="st_iron_dark")
        octa(b, (0, 0, 9.42), 0.14, "st_red", rz=0.16)
        EXTRA["st1_lamp"] = {"light": {"position": b2r((0, 0, 8.0)), "note": "PointLight here (lantern centre)"}}

    def b_bollard(S, rng):
        """kerb bollard / low lantern: short foot, shaft, cream band, hex light head (stage1_lights, centre 1.82),
        cap, red finial. 2.5 tall."""
        b, lit = S.add("Base"), S.add("stage1_lights")
        hexc(b, 0.0, 0.42, 0.44, "st_iron", r2=0.33, top="st_cap_top")
        hexc(b, 0.42, 1.08, 0.27, "st_iron", r2=0.25)
        hexc(b, 1.44, 0.16, 0.33, "st_cream")
        hexc(lit, 1.6, 0.44, 0.22, "lit", r2=0.26)                           # 1.60..2.04
        b.cone((0, 0, 2.04), 0.38, 0.3, "st_cap_top", sides=6, rot=30, under="st_iron_dark")
        octa(b, (0, 0, 2.44), 0.1, "st_red", rz=0.12)
        EXTRA["st1_bollard"] = {"light": {"position": b2r((0, 0, 1.82)), "note": "PointLight here (head centre)"}}

    def grate(b):
        """square iron tree grate on the ground with a stone edge (flush tops 0.08 / 0.1, no coplanar faces)"""
        K.Builder.cbox(b, 0, 0, 2.2, 2.2, 0.0, 0.08, "st_stone", c=0.2, top="st_stone")
        K.Builder.cbox(b, 0, 0, 1.7, 1.7, 0.0, 0.1, "st_iron_dark", c=0.15, top="st_iron")

    def b_tree_a(S, rng):
        """round median tree: trunk + three-lobe faceted canopy, radius <= 2.4 (median half width 3), canopy bottom
        ~4.6 (heads clear). Tops (normal.z > 0.5) take st_leaf_top = snow in the twin."""
        b = S.add("Base")
        grate(b)
        b.cyl((0, 0, 0.05), 0.34, 5.2, "st_bark", sides=6, r2=0.2, rot=30)
        lobes = [((0, 0, 6.3), 2.05, 2, (1, 1, 0.92)),
                 ((0.35, -0.25, 7.85), 1.25, 1, (1, 1, 0.95)),
                 ((-1.05, 0.7, 5.75), 1.15, 1, (1, 1, 0.9)),
                 ((1.15, 0.85, 5.6), 1.05, 1, (1, 1, 0.9))]
        for c, r, sub, sc in lobes:
            v = b.ico(c, r, "st_leaf", sub=sub, scale_=sc, R=rot_xyz(z=rng.uniform(0, 72)))
            zt = 0.0 if c[2] > 7.0 else (0.38 if r > 2.0 else 0.5)           # fix round 1: the whole upper half of the crown lobe takes snow
            paint_by_normal(b, v, "st_leaf_top", "st_leaf", "st_leaf_dark", ztop=zt, zunder=-0.25, centre=c)
        for f in b.bm.faces:                           # fix round 1: everything on the crown's top takes snow
            if f.material_index in (K.PIDX["st_leaf"], K.PIDX["st_leaf_dark"]) and f.calc_center_median().z > 7.6:
                f.material_index = K.PIDX["st_leaf_top"]

    def b_tree_b(S, rng):
        """tiered median pine (winter-kit look): 4 tiers, each a 7-sided skirt (st_pine) + an upper cone
        (st_pine_top = snow in the twin), radius <= 2.4"""
        b = S.add("Base")
        grate(b)
        b.cyl((0, 0, 0.05), 0.3, 1.9, "st_bark", sides=6, r2=0.24, rot=30)
        tiers = [(1.5, 2.4, 2.9), (3.3, 1.95, 2.7), (4.95, 1.48, 2.45), (6.45, 0.95, 2.0)]
        for i, (z0, r, h) in enumerate(tiers):
            rot = rng.uniform(0, 51)
            k = 0.5
            b.cyl((0, 0, z0), r, h * k, "st_pine", sides=7, r2=r * 0.48, rot=rot, top="st_pine")
            fs = list(b.bm.faces)[-9:]
            for f in fs:                                  # the skirt's bottom cap: dark
                f.normal_update()
                if f.normal.z < -0.5:
                    f.material_index = K.PIDX["st_pine_dark"]
            b.cone((0, 0, z0 + h * k - 0.06), r * 0.56, h * (1 - k) + 0.06, "st_pine_top", sides=7, rot=rot + 25,
                   under="st_pine_dark")

    def b_planter(S, rng):
        """square planter 2.8 x 2.8 x 1.05: cream stone body, rim (top = snow column), leafy mound, 4 blooms"""
        b = S.add("Base")
        b.cbox(0, 0, 2.6, 2.6, 0.0, 0.85, "st_planter", c=0.32, top="st_planter")
        b.cbox(0, 0, 2.8, 2.8, 0.85, 1.05, "st_rim", c=0.36, top="st_rim_top")
        v = b.ico((0, 0, 1.12), 1.18, "st_leaf", sub=1, scale_=(1.0, 1.0, 0.5), R=rot_xyz(z=18))
        paint_by_normal(b, v, "st_leaf_top", "st_leaf", "st_leaf_dark", ztop=0.6, centre=(0, 0, 1.12))
        cols = ["st_bloom_rose", "st_bloom_gold", "st_bloom_rose", "st_bloom_violet"]
        for i in range(4):
            a = RAD(45 + 90 * i + rng.uniform(-12, 12))
            bloom(b, (0.72 * math.cos(a), 0.72 * math.sin(a), 1.62 + rng.uniform(-0.04, 0.06)), 0.32, cols[i],
                  rot=rng.uniform(0, 72), tilt=rot_xyz(x=rng.uniform(-12, 12), y=rng.uniform(-12, 12)))

    def nose_pts(R, back, n=7, grow=0.0):
        """D shape: half circle of radius R toward +Y (the nose), straight back edge at y = -back"""
        R += grow
        pts = [(R * math.cos(math.pi * i / (n - 1)), R * math.sin(math.pi * i / (n - 1))) for i in range(n)]
        return pts + [(-R, -back - grow), (R, -back - grow)]

    def b_planter_nose(S, rng):
        """rounded nose planter for a median end: D shape 5.2 wide, 3.9 long, nose toward +Y (Roblox -Z, i.e. the
        piece's LookVector points at the crossing), body + rim + mound + 6 blooms. The street-name post may stand at
        its centre (signPost in the manifest)"""
        b = S.add("Base")
        b.prism(nose_pts(2.5, 1.3), 0.0, 0.8, "st_planter", top="st_planter")
        b.prism(nose_pts(2.5, 1.3, grow=0.12), 0.8, 1.0, "st_rim", top="st_rim_top")
        v = b.ico((0, 0.2, 1.05), 1.0, "st_leaf", sub=1, scale_=(2.15, 1.55, 0.5), R=rot_xyz(z=0))
        paint_by_normal(b, v, "st_leaf_top", "st_leaf", "st_leaf_dark", ztop=0.6, centre=(0, 0.2, 1.05))
        cols = ["st_bloom_gold", "st_bloom_rose", "st_bloom_white", "st_bloom_rose", "st_bloom_gold", "st_bloom_violet"]
        spots = [(-1.55, 0.2), (-0.85, 1.25), (0.0, 1.65), (0.85, 1.25), (1.55, 0.2), (0.0, -0.75)]
        for (x, y), c in zip(spots, cols):
            bloom(b, (x, y, 1.48 + rng.uniform(-0.03, 0.05)), 0.32, c, rot=rng.uniform(0, 72),
                  tilt=rot_xyz(x=rng.uniform(-12, 12), y=rng.uniform(-12, 12)))
        EXTRA["st1_planter_nose"] = {"signPost": {"position": b2r((0, 0.0, 0)),
                                                  "note": "a st1_blade_post may stand here (its foot sinks into the "
                                                          "mound; no coplanar faces)"}}

    HEDGE_L = 10.0
    # fix round 1: tapered clipped sides, rounded shoulders, a domed top (apex on the centre line)
    HEDGE_PROF = [(-0.84, 0.0), (0.84, 0.0), (0.9, 0.55), (0.82, 1.08), (0.6, 1.44), (0.0, 1.64), (-0.6, 1.44),
                  (-0.82, 1.08), (-0.9, 0.55)]

    def b_hedge(S, rng):
        """clipped low hedge 10.0 long, ~1.8 wide, ~1.8 tall at the bumps (fix round 1): the 9-point profile (tapered
        sides, rounded shoulders, domed top) swept along X through 10 rings; three soft bumps along the length raise
        and widen the upper rings (bump = 0 at both ends), plus a little seeded jitter. The two END rings are the
        exact profile, so runs tile end to end into one continuous hedge. Faces by slope: top = snow column, sides
        mid, foot dark (as decor_v1's dc_hedge)."""
        b = S.add("Base")
        bm = b.bm
        n = 9
        rings = []
        for i in range(n + 1):
            x = -HEDGE_L / 2 + HEDGE_L * i / n
            end = i in (0, n)
            bump = 0.5 - 0.5 * math.cos(2 * math.pi * 3 * i / n)
            ring = []
            for (y, z) in HEDGE_PROF:
                if end or z == 0.0:
                    ring.append(bm.verts.new((x, y, z)))
                    continue
                up = z / 1.64
                yy = y * (1.0 + 0.07 * bump * up + rng.uniform(-0.02, 0.03))
                zz = z + 0.2 * bump * up * up + rng.uniform(-0.03, 0.04) * up
                ring.append(bm.verts.new((x, yy, zz)))
            rings.append(ring)
        m = len(HEDGE_PROF)
        for i in range(n):
            A, B = rings[i], rings[i + 1]
            for k in range(m):
                k1 = (k + 1) % m
                quad = (A[k], A[k1], B[k1], B[k])
                c = sum((v.co for v in quad), V((0, 0, 0))) / 4
                f = b._face(quad, "st_hedge")
                f.normal_update()
                nrm = f.normal if f.normal.dot(c - V((c.x, 0, 0.75))) >= 0 else -f.normal
                f.material_index = K.PIDX["st_hedge_top" if nrm.z > 0.55 else
                                          ("st_hedge_dark" if (c.z < 0.3 or nrm.z < -0.3) else "st_hedge")]
        b._face(list(reversed(rings[0])), "st_hedge")
        b._face(list(rings[-1]), "st_hedge")

    def b_shrub(S, rng):
        """round shrub accent ~2.3 wide, 1.9 tall: one 80-tri faceted ball + a small side ball"""
        b = S.add("Base")
        c = (0, 0, 0.96)
        v = b.ico(c, 1.1, "st_hedge", sub=2, scale_=(1.05, 1.0, 0.86), R=rot_xyz(z=12))
        paint_by_normal(b, v, "st_hedge_top", "st_hedge", "st_hedge_dark", ztop=0.55, centre=c)
        c2 = (0.55, -0.45, 0.56)
        v = b.ico(c2, 0.62, "st_hedge", sub=1, scale_=(1, 1, 0.85))
        paint_by_normal(b, v, "st_hedge_top", "st_hedge", "st_hedge_dark", ztop=0.55, centre=c2)

    def b_topiary(S, rng):
        """topiary ball in a square cream pot with a green iron rim: pot 1.3, stem, ball r 0.8, ~2.8 tall"""
        b = S.add("Base")
        b.cbox(0, 0, 1.3, 1.3, 0.0, 0.85, "st_planter", c=0.16, top="st_planter")
        b.cbox(0, 0, 1.46, 1.46, 0.85, 1.03, "st_iron", c=0.18, top="st_rim_top")
        b.cyl((0, 0, 1.0), 0.13, 1.0, "st_bark", sides=6, rot=30)
        c = (0, 0, 2.08)
        v = b.sphere(c, 0.8, "st_hedge", u=8, vseg=5)
        paint_by_normal(b, v, "st_hedge_top", "st_hedge", "st_hedge_dark", ztop=0.55, centre=c)

    def b_post(S, rng):
        """plain sign post for fingerposts: family foot, shaft to 9.0, cream band at 4.2, cap + red finial (9.78)"""
        b = S.add("Base")
        z = post_foot(b)
        post_shaft(b, z, 9.0, r=0.22, r2=0.2)
        hexc(b, 4.2, 0.16, 0.29, "st_cream")
        cap_top(b, 9.0)
        EXTRA["st1_post"] = {"arms": {"heights": [6.9, 5.0], "boardHeight": 1.7, "boardThick": 0.3,
                                      "note": "lower edge of each arm board (Roblox Y); arm board starts at the post "
                                              "axis (its inner end hidden in the shaft, r 0.2)"}}

    SADDLE_TOP = 8.5
    BOARD_T = 0.3
    BOARD_H = 2.8

    def b_blade_post(S, rng):
        """street-name post: family foot, shaft, cream band, collar at 7.4, a saddle (bar 2.8 long along X with two
        lips) whose top is exactly 8.5 = the blade's lower edge, two braces. The blade board (0.3 thick, along X,
        CENTRED on the post) sits between the lips."""
        b = S.add("Base")
        z = post_foot(b)
        post_shaft(b, z, SADDLE_TOP - 0.17, r=0.23, r2=0.21)
        hexc(b, 4.2, 0.16, 0.3, "st_cream")
        hexc(b, 7.3, 0.18, 0.3, "st_cream")
        # fix round 1: slim saddle, mostly tucked behind the board's lower edge (lips rise 0.22 up the board faces)
        b.bounds(-1.0, 1.0, -0.35, 0.35, SADDLE_TOP - 0.18, SADDLE_TOP, "st_iron")         # bar 0.18 tall
        for sy in (-1, 1):                                                                # lips (0.01 gap to board)
            y0, y1 = sorted((sy * (BOARD_T / 2 + 0.01), sy * (BOARD_T / 2 + 0.20)))
            b.bounds(-0.95, 0.95, y0, y1, SADDLE_TOP - 0.02, SADDLE_TOP + 0.22, "st_iron")
        for sx in (-1, 1):
            beam(b, (0, 0, 7.55), (sx * 0.85, 0, SADDLE_TOP - 0.17), 0.18, 0.18, "st_iron")
        EXTRA["st1_blade_post"] = {"board": {"lowerEdge": SADDLE_TOP, "height": BOARD_H, "thick": BOARD_T,
                                             "axis": "X (Roblox X): the board's length runs along the post's X",
                                             "centre": b2r((0, 0, SADDLE_TOP + BOARD_H / 2)),
                                             "note": "board centred on the post; any length"}}

    # upright maple leaf, right half from the stem to the top tip (unit size; mirrored for the left half)
    LEAF = [(0.08, -1.0), (0.08, -0.5), (0.50, -0.62), (0.40, -0.35), (0.98, -0.20), (0.80, 0.0), (1.00, 0.30),
            (0.62, 0.22), (0.58, 0.55), (0.30, 0.40), (0.32, 0.85), (0.12, 0.70), (0.0, 1.05)]

    def b_blade_cap(S, rng):
        """maple-leaf end cap of a street blade, for a board of ANY length: origin = the board's END at its LOWER
        edge, on the board's mid plane; the cap reaches +X (outward). A cream end bar (wraps the board end by 0.14,
        0.05 proud of both faces) and an upright red maple leaf (0.26 thick, stem down) beside it. The far end uses the same mesh
        turned 180 degrees about Y."""
        b = S.add("Base")
        t = BOARD_T / 2
        b.bounds(-0.14, 0.3, -(t + 0.05), t + 0.05, -0.16, BOARD_H + 0.16, "st_cream")
        s = 1.2
        right = [(u * s, v * s) for u, v in LEAF]
        pts = right + [(-u, v) for u, v in reversed(right[:-1])]
        cu = 0.27 + 0.98 * s                                                              # left lobes touch the bar
        pts = [(cu + u, BOARD_H / 2 + 0.05 + v) for u, v in pts]                          # (x, z), tip up
        b.prism_y(pts, -0.13, 0.13, "st_red")
        fs = [f for f in b.bm.faces if f.material_index == K.PIDX["st_red"]]
        for f in fs:                                                                      # leaf rim faces: shade
            f.normal_update()
            if abs(f.normal.y) < 0.5:
                f.material_index = K.PIDX["st_red_dark"]

    def b_finger_tip(S, rng):
        """arrow end of a wayfinding arm of ANY length: origin = the arm board's END at its LOWER edge, mid plane;
        the point reaches +X. Overlaps the board by 0.12 and stands 0.02 proud of both faces (no coplanar faces)."""
        b = S.add("Base")
        H, t = 1.7, BOARD_T / 2 + 0.02
        prof = [(-0.12, -0.06), (0.35, -0.06), (1.05, H / 2), (0.35, H + 0.06), (-0.12, H + 0.06)]
        b.prism_y(prof, -t, t, "st_sign")
        for f in b.bm.faces:
            f.normal_update()
            if abs(f.normal.y) < 0.5:
                f.material_index = K.PIDX["st_sign_dark"]

    def b_hanger(S, rng):
        """wall bracket for a shop board, used in PAIRS (one above each board end, any board length): origin = the
        wall face at the arm's top, the arm reaches +Y (Roblox -Z, out of the wall). Wall plate, arm 2.3, brace, red
        finial; the hook's bottom (where the board's top edge hangs) is at (0, 2.0, -1.0) Blender."""
        b = S.add("Base")
        b.bounds(-0.3, 0.3, 0.0, 0.2, -1.4, 0.3, "st_iron_dark")
        b.bounds(-0.11, 0.11, 0.2, 2.3, -0.22, 0.0, "st_iron")
        beam(b, (0, 0.2, -1.2), (0, 1.45, -0.2), 0.2, 0.2, "st_iron")
        b.cyl((0, 2.0, -0.8), 0.1, 0.6, "st_iron", sides=6, rot=30)           # hook rod 0.2
        octa(b, (0, 2.36, -0.11), 0.15, "st_red", rz=0.18)
        b.bounds(-0.2, 0.2, 1.9, 2.1, -1.0, -0.8, "st_gold")                             # hook plate 0.4 x 0.2 x 0.2
        EXTRA["st1_hanger"] = {"hook": {"position": b2r((0, 2.0, -1.0)),
                                        "note": "board top edge hangs here; place the bracket at each board end"}}

    BUILD_FN = {"st1_lamp": b_lamp, "st1_bollard": b_bollard, "st1_tree_a": b_tree_a, "st1_tree_b": b_tree_b,
                "st1_planter": b_planter, "st1_planter_nose": b_planter_nose, "st1_hedge": b_hedge,
                "st1_shrub": b_shrub, "st1_topiary": b_topiary, "st1_post": b_post, "st1_blade_post": b_blade_post,
                "st1_blade_cap": b_blade_cap, "st1_finger_tip": b_finger_tip, "st1_hanger": b_hanger}
    assert set(BUILD_FN) == set(PIECE)

    # -------------------------------------------------------------- build / stats
    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        write_snow_twin()
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_street"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for bid, name, budget, uses, shadow in PIECES:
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
        out, ok, total, street = {}, True, 0, 0
        for bid, name, budget, uses, shadow in PIECES:
            T, LO, HI, objs = 0, [1e9] * 3, [-1e9] * 3, {}
            for ob, meta in info[bid]:
                t, lo, hi = K._ob_stats(ob)
                objs[ob.name] = t
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            size = [round(HI[0] - LO[0], 2), round(HI[2] - LO[2], 2), round(HI[1] - LO[1], 2)]   # Roblox X, Y, Z
            good = T <= budget
            ok = ok and good
            total += T
            street += T * uses
            out[bid] = {"tris": T, "budget": budget, "uses": uses, "street": T * uses, "sizeXYZ": size,
                        "bottom": round(LO[2], 3), "top": round(HI[2], 3), "ok": good, "objects": objs}
            print("[street] %-17s tris %4d/%4d x%2d = %5d  size X %5.2f Y %5.2f Z %5.2f  y %5.2f..%5.2f %s" % (
                bid, T, budget, uses, T * uses, size[0], size[1], size[2], LO[2], HI[2], "OK" if good else "OVER"))
        print("[street] set %d tris, planned street %d / %d" % (total, street, STREET_BUDGET))
        ok = ok and street <= STREET_BUDGET
        return out, ok, total, street

    # -------------------------------------------------------------- export
    def export(sc, info):
        objdir, fbxdir = os.path.join(EXPORT, "obj"), os.path.join(EXPORT, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build_info = {"format": "hac-street-v1-build/1", "generator": GENERATOR,
                      "kit": "art/blender/hac_suburban_kit.py", "kitVersion": K.KIT_VERSION,
                      "blender": bpy.app.version_string,
                      "palette": {"file": PALETTE_FILE, "snow": SNOW_FILE, "size": [K.TEX, K.TEX], "columns": K.COLS,
                                  "column_px": K.COLW, "colours": K.palette_rows()},
                      "pieces": {}}
        for bid, name, budget, uses, shadow in PIECES:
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
            e = {"name": name, "budget": budget, "uses": uses, "castShadow": shadow, "obj": "obj/%s.obj" % bid,
                 "fbx": "fbx/%s.fbx" % bid, "objects": {}, "extra": EXTRA.get(bid, {})}
            for ob, meta in info[bid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                if emissive:
                    assert len(cols) == 1, (ob.name, cols)
                e["objects"][ob.name] = {"role": meta["role"], "group": meta["group"], "emissive": emissive,
                                         "colours": cols}
            build_info["pieces"][bid] = e
        with open(os.path.join(EXPORT, BUILD_JSON), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(build_info, fh, indent=1)
            fh.write("\n")
        return build_info

    # ============================================================== renders
    def lin(hexcol):
        return tuple(K._srgb_to_lin(v) for v in K.hex_rgb(hexcol))

    def flat(name, hexcol, emit=False):
        return K.flat_material(name, lin(hexcol), emit=emit)

    def set_palette(snow):
        img = K.get_palette_image(K.PALETTE_PATH)
        if snow:
            p = os.path.join(EXPORT, SNOW_FILE)
            img = bpy.data.images.get(SNOW_FILE) or bpy.data.images.load(p)
        for n, _, _ in K.PALETTE:
            m = bpy.data.materials.get(n)
            for nd in m.node_tree.nodes:
                if nd.type == "TEX_IMAGE":
                    nd.image = img

    def set_emit(strength):
        for n, _, e in K.PALETTE:
            if e:
                m = bpy.data.materials.get(n)
                for nd in m.node_tree.nodes:
                    if nd.type == "BSDF_PRINCIPLED" and "Emission Strength" in nd.inputs:
                        nd.inputs["Emission Strength"].default_value = strength

    def place(sc, bid, loc=(0, 0, 0), rz=0.0, rx=0.0, ry=0.0, include=None):
        emp = bpy.data.objects.new("inst_" + bid, None)
        emp.location = V(loc)
        emp.rotation_euler = (RAD(rx), RAD(ry), RAD(rz))
        sc.collection.objects.link(emp)
        for ob in bpy.data.collections[bid].objects:
            if include and ob["hac_group"] not in include:
                continue
            c = ob.copy()
            c.location = V(ob.get("hac_rest_loc", ob.location))
            c.rotation_euler = (0, 0, 0)
            c.parent = emp
            sc.collection.objects.link(c)
        return emp

    def box_obj(sc, name, c, size, hexcol, emit=False):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(c, None, size))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(flat("m_" + name + hexcol, hexcol, emit))
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    def figure(sc, x, y, z=0.0, rz=0.0, col="7F93B4", h=6.7):
        """blocky avatar proxy scaled to h studs (the owner's avatar is 6.7), not exported"""
        f = h / 5.1
        emp = bpy.data.objects.new("figure", None)
        emp.location = (x, y, z)
        emp.rotation_euler = (0, 0, RAD(rz))
        emp.scale = (f, f, f)
        sc.collection.objects.link(emp)
        parts = [((-0.5, 0, 1.0), (0.9, 0.9, 2.0), "5A6578"), ((0.5, 0, 1.0), (0.9, 0.9, 2.0), "5A6578"),
                 ((0, 0, 3.0), (2.0, 1.0, 2.0), col), ((-1.5, 0, 3.0), (0.9, 0.9, 2.0), col),
                 ((1.5, 0, 3.0), (0.9, 0.9, 2.0), col), ((0, 0, 4.55), (1.1, 1.1, 1.1), "E9C29C")]
        for c, s, hx in parts:
            ob = box_obj(sc, "fig", c, s, hx)
            ob.parent = emp
        return emp

    def text_obj(sc, body, loc, size, hexcol, rz=0.0, rx=90.0, align="CENTER", emit=False):
        cu = bpy.data.curves.new("txt", "FONT")
        cu.body = body
        cu.align_x = align
        cu.align_y = "BOTTOM_BASELINE" if False else "BOTTOM"
        cu.size = size
        ob = bpy.data.objects.new("txt", cu)
        ob.data.materials.append(flat("txt_" + hexcol, hexcol, emit=emit))
        ob.location = V(loc)
        ob.rotation_euler = (RAD(rx), 0, RAD(rz))
        sc.collection.objects.link(ob)
        return ob

    def text_width(body, size):
        cu = bpy.data.curves.new("tmp", "FONT")
        cu.body = body
        cu.size = size
        ob = bpy.data.objects.new("tmp", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        w, h = ob.dimensions.x, ob.dimensions.y
        bpy.data.objects.remove(ob, do_unlink=True)
        return w, h

    def look_cam(sc, loc, target, vfov=70.0, name="cam"):
        cam = bpy.data.cameras.new(name)
        cam.sensor_fit = "VERTICAL"
        cam.angle_y = RAD(vfov)
        cam.clip_start = 0.1
        cam.clip_end = 3000
        co = bpy.data.objects.new(name, cam)
        co.location = V(loc)
        co.rotation_euler = (V(target) - V(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def new_scene(name, res, night=False, ground="8DC765", samples=48):
        sc = K.new_render_scene(name, res, night=night)
        floor = [o for o in sc.collection.objects if o.name.startswith(name + "_floor")][0]
        floor.data.materials[0] = flat("g_" + ground, ground)
        floor.scale = (6, 6, 1)
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        if night:
            w = sc.world
            bg = w.node_tree.nodes.get("Background")
            bg.inputs["Color"].default_value = (0.05, 0.07, 0.16, 1.0)
            bg.inputs["Strength"].default_value = 0.6
            for o in sc.collection.objects:
                if o.type == "LIGHT" and o.data.type == "SUN":
                    o.data.energy = 0.12 if o.name.endswith("_sun") else 0.08
                    o.data.color = (0.6, 0.7, 1.0)
        return sc

    def point_light(sc, loc, energy=600.0, dist=24.0, col=(1.0, 0.78, 0.5)):
        L = bpy.data.lights.new("pl", "POINT")
        L.energy = energy
        L.color = col
        L.shadow_soft_size = 0.4
        L.use_shadow = False          # as the game's PointLight (Shadows false); the lantern would block it
        try:
            L.use_custom_distance = True
            L.cutoff_distance = dist
        except Exception:
            pass
        o = bpy.data.objects.new("pl", L)
        o.location = V(loc)
        sc.collection.objects.link(o)
        return o

    # ---------- the street stand-in (Blender: street along X; Roblox z = -Blender y; symmetric anyway)
    def street(sc, x0, x1, snow=False):
        road = "5E6A8C" if not snow else "6A7594"
        walk = "C9C6C0" if not snow else "E4E8EF"
        grass = "9ED67F" if not snow else "E6ECF3"
        kerb = "B4B0A8" if not snow else "CBD1DB"
        L = x1 - x0
        cx = (x0 + x1) / 2
        box_obj(sc, "road", (cx, 0, -0.05), (L, 32.0, 0.1), road)
        for sy in (-1, 1):
            box_obj(sc, "walk", (cx, sy * 21.0, 0.15), (L, 10.0, 0.3), walk)          # sidewalk y 16..26
            box_obj(sc, "kerb", (cx, sy * 16.08, 0.16), (L, 0.16, 0.32), kerb)
            for k in range(int(L // 12)):                                          # lane chevrons (hint)
                x = x0 + 6 + 12 * k
                box_obj(sc, "lane", (x, sy * 9.5, 0.005), (3.0, 0.5, 0.02), "B9C0D4" if not snow else "C7CDDD")
        box_obj(sc, "median_kerb", (cx, 0, 0.12), (L, 6.0, 0.24), kerb)
        box_obj(sc, "median_grass", (cx, 0, 0.13), (L - 0.4, 5.6, 0.24), grass)
        return 0.25                                                                  # median top

    def module(sc, cx, tree="st1_tree_a", z=0.25, accents=("st1_shrub", "st1_topiary")):
        """one 48-stud module (plan 3.2): tree at cx, hedge runs centred at +-9 (4..14), planters at +-20, the
        boundary accent at -24 and +24 (one belongs to each neighbouring module)"""
        place(sc, tree, (cx, 0, z))
        for s in (-1, 1):
            place(sc, "st1_hedge", (cx + s * 9.0, 0, z))
            place(sc, "st1_planter", (cx + s * 20.0, 0, z))
        place(sc, accents[0], (cx - 24.0, 0, z))
        place(sc, accents[1], (cx + 24.0, 0, z), rz=20)

    def lamps(sc, xs, night=False):
        for x in xs:
            for sy in (-1, 1):
                place(sc, "st1_lamp", (x, sy * 16.5, 0.3), rz=0)
                if night:
                    point_light(sc, (x, sy * 16.5, 7.6), energy=2500.0, dist=24.0)

    def sheet(snow, path):
        """every piece in a row beside a 6.7-stud figure, plus the blade and fingerpost assembled"""
        set_palette(snow)
        sc = new_scene("r_sheet", (2400, 1000), ground="E6ECF3" if snow else "9ED67F")
        row = [("st1_lamp", 0), ("st1_bollard", 0), ("st1_tree_a", 0), ("st1_tree_b", 0), ("st1_planter", 0),
               ("st1_planter_nose", 0), ("st1_hedge", 0), ("st1_shrub", 0), ("st1_topiary", 0),
               ("st1_post", 0), ("st1_blade_post", 0), ("st1_hanger", 0)]
        widths = {"st1_hedge": 10.6, "st1_planter_nose": 5.8, "st1_tree_a": 5.2, "st1_tree_b": 5.2,
                  "st1_hanger": 3.2, "st1_planter": 3.4}
        x = 0.0
        pos = {}
        for bid, _ in row:
            w = widths.get(bid, 2.8)
            pos[bid] = x + w / 2
            x += w + 1.4
        fig_x = -3.2
        figure(sc, fig_x, 0.0, 0, rz=0)
        for bid, _ in row:
            if bid == "st1_hanger":
                box_obj(sc, "wall", (pos[bid], 0.5, 4.5), (2.0, 1.0, 9.0), "D9CDBD")
                place(sc, bid, (pos[bid], 0, 7.0), rz=180)
            else:
                place(sc, bid, (pos[bid], 0, 0), rz=0 if bid != "st1_planter_nose" else 0)
        # blade cap + finger tip on a little stand-in board at eye height so their shape reads
        bx = pos["st1_blade_post"]
        L = 3.2
        box_obj(sc, "board", (bx, 0, SADDLE_TOP + BOARD_H / 2), (L, BOARD_T, BOARD_H), "2E6F55")
        place(sc, "st1_blade_cap", (bx + L / 2, 0, SADDLE_TOP))
        place(sc, "st1_blade_cap", (bx - L / 2, 0, SADDLE_TOP), rz=180)
        px = pos["st1_post"]
        for zz, sx in ((6.9, 1), (5.0, -1)):
            box_obj(sc, "arm", (px + sx * 1.4, 0, zz + 0.85), (2.8, BOARD_T, 1.7), "2E6F55")
            place(sc, "st1_finger_tip", (px + sx * 2.8, 0, zz), rz=0 if sx > 0 else 180)
        cx = (fig_x - 1.5 + x) / 2
        look_cam(sc, (cx, -96.0, 26.0), (cx, 0, 4.4), vfov=19.0)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        set_palette(False)
        return path

    def module_scene(night, snow, name, res=(1600, 900)):
        set_palette(snow)
        sc = new_scene(name, res, night=night, ground="E6ECF3" if snow else "9ED67F")
        z = street(sc, -130, 90, snow)
        module(sc, 0.0, "st1_tree_a", z)
        for s in (-1, 1):                                               # neighbouring trees (other variant) for context
            place(sc, "st1_tree_b", (s * 48.0, 0, z))
            place(sc, "st1_hedge", (s * 48.0 - s * 9.0, 0, z))
            place(sc, "st1_planter", (s * 48.0 - s * 20.0, 0, z))
        lamps(sc, (-24.0, 24.0), night=night)
        if night:
            set_emit(3.0)
        return sc

    def module_renders(snow=False):
        out = []
        tag = "snow" if snow else "nosnow"
        for night in (False, True):
            sc = module_scene(night, snow, "r_mod")
            figure(sc, -14.0, 19.5, 0.3, rz=200)
            look_cam(sc, (-40.0, 22.0, 5.5), (2.0, 0.0, 3.6), vfov=70.0)
            p = os.path.join(EVID, "ST1_%d_module_%s_eye5.5_%s.png" % (3 if night else 2, "night" if night else "day", tag))
            K.do_render(sc, p)
            out.append(p)
            look_cam(sc, (0.0, 46.0, 52.0), (0.0, 0.0, 0.0), vfov=60.0)
            p = os.path.join(EVID, "ST1_%d_module_%s_above_%s.png" % (3 if night else 2, "night" if night else "day", tag))
            K.do_render(sc, p)
            out.append(p)
            look_cam(sc, (-90.0, -9.5, 5.5), (30.0, 0.0, 3.5), vfov=70.0)               # from the lane, 40-110 out
            p = os.path.join(EVID, "ST1_%d_module_%s_along_median_%s.png" % (3 if night else 2, "night" if night else "day", tag))
            K.do_render(sc, p)
            out.append(p)
            bpy.data.scenes.remove(sc)
        set_emit(1.2)
        set_palette(False)
        return out

    def blade(sc, x, y, word, z0=0.0, rz=0.0, nose=True):
        """the Maple Lane blade assembled: nose planter, blade post at its centre, board sized from the word,
        end caps, the word on both faces (emissive cream text, as the SurfaceGui is self-lit)"""
        size = 2.0
        w, h = text_width(word, size)
        L = round(w + 2 * 0.75, 2)
        if nose:                       # fix round 1: the nose planter in front, the post on the grass behind it
            place(sc, "st1_planter_nose", (x - L / 2 - 4.5, y, z0), rz=rz + 90)
        emp = place(sc, "st1_blade_post", (x, y, z0), rz=rz)
        b = box_obj(sc, "board", (0, 0, SADDLE_TOP + BOARD_H / 2), (L, BOARD_T, BOARD_H), "2E6F55")
        b.parent = emp
        for s, r in ((1, 0), (-1, 180)):
            c = place(sc, "st1_blade_cap", (s * L / 2, 0, SADDLE_TOP), rz=r)
            c.parent = emp
            c.location = (s * L / 2, 0, z0 * 0 + SADDLE_TOP)
            t = text_obj(sc, word, (0, s * -(BOARD_T / 2 + 0.01), SADDLE_TOP + (BOARD_H - 1.45) / 2), size,
                         "F1E2BF", rz=r, emit=True)
            t.parent = emp
        return L

    def finger(sc, x, y, z0, arms, rz=0.0):
        emp = place(sc, "st1_post", (x, y, z0), rz=rz)
        for zz, sx, word in arms:
            w, h = text_width(word, 1.2)
            L = round(w + 2 * 0.45 + 0.2, 2)
            a = box_obj(sc, "arm", (sx * L / 2, 0, zz + 0.85), (L, BOARD_T, 1.7), "2E6F55")
            a.parent = emp
            tp = place(sc, "st1_finger_tip", (sx * L, 0, zz), rz=0 if sx > 0 else 180)
            tp.parent = emp
            tp.location = (sx * L, 0, zz)
            for s, r in ((1, 0), (-1, 180)):
                cx = sx * (L / 2 + 0.1)
                t = text_obj(sc, word, (cx, s * -(BOARD_T / 2 + 0.01), zz + (1.7 - 0.87) / 2), 1.2, "F1E2BF", rz=r,
                             emit=True)
                t.parent = emp
        return emp

    def sign_renders():
        out = []
        for night in (False, True):
            set_palette(True)
            sc = new_scene("r_sign", (1600, 900), night=night, ground="E6ECF3")
            z = street(sc, -90, 90, snow=True)
            L = blade(sc, 0.0, 0.0, "Maple Lane", z0=z)
            place(sc, "st1_hedge", (L / 2 + 7.0, 0, z))
            place(sc, "st1_planter", (L / 2 + 14.0, 0, z))
            finger(sc, -13.0, 18.6, 0.3, [(6.9, 1, "Egg Shop"), (5.0, -1, "Park")], rz=0)
            lamps(sc, (-24.0, 24.0), night=night)
            figure(sc, -4.0, 17.6, 0.3, rz=170)
            if night:
                set_emit(3.0)
                point_light(sc, (0.0, 0.0, 8.0), energy=0.0)
            tag = "night" if night else "day"
            for d in (20.0, 40.0):
                look_cam(sc, (4.0, d, 5.5), (0.0, 0.0, 8.8), vfov=70.0)
                p = os.path.join(EVID, "ST1_4_maple_lane_%d_%s.png" % (int(d), tag))
                K.do_render(sc, p)
                out.append(p)
            if not night:
                look_cam(sc, (6.0, 80.0, 5.5), (0.0, 0.0, 8.8), vfov=70.0)
                p = os.path.join(EVID, "ST1_4_maple_lane_80_day.png")
                K.do_render(sc, p)
                out.append(p)
            look_cam(sc, (-6.0, 37.5, 5.5), (-13.0, 18.6, 6.6), vfov=45.0)
            p = os.path.join(EVID, "ST1_4_fingerpost_20_%s.png" % tag)
            K.do_render(sc, p)
            out.append(p)
            bpy.data.scenes.remove(sc)
            set_emit(1.2)
        set_palette(False)
        print("[street] Maple Lane board length %.2f" % L)
        return out

    def renders():
        os.makedirs(EVID, exist_ok=True)
        out = [sheet(False, os.path.join(EVID, "ST1_1_sheet_snow_off.png")),
               sheet(True, os.path.join(EVID, "ST1_1_sheet_snow_on.png"))]
        out += module_renders(snow=False)
        out += module_renders(snow=True)
        out += sign_renders()
        return out

    def save_blend():
        for sc in list(bpy.data.scenes):
            if sc.name.startswith("r_"):
                bpy.data.scenes.remove(sc)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    LAST = {}

    def main(mode):
        sc, info = build()
        st, ok, total, street_t = stats(info)
        result = {"ok": ok, "set": total, "street": street_t,
                  "stats": {b: {k: st[b][k] for k in ("tris", "uses", "street", "sizeXYZ", "bottom", "top")}
                            for b in st}, "extra": EXTRA}
        if mode == "stats":
            return result
        assert ok, "over budget"
        if mode == "all":
            export(sc, info)
            convert()
        save_blend()
        only = os.environ.get("ST1_ONLY")
        if only == "sheet":
            result["renders"] = [sheet(False, os.path.join(EVID, "ST1_1_sheet_snow_off.png")),
                                 sheet(True, os.path.join(EVID, "ST1_1_sheet_snow_on.png"))]
        elif only == "module":
            result["renders"] = module_renders(False) + module_renders(True)
        elif only == "sign":
            result["renders"] = sign_renders()
        else:
            result["renders"] = renders()
        save_blend()
        return result


# ================================================================== snow twin, converter, check (plain Python too)
def _png_rows(path):
    d = open(path, "rb").read()
    i, idat, ihdr = 8, b"", None
    while i < len(d):
        n, = struct.unpack(">I", d[i:i + 4])
        t = d[i + 4:i + 8]
        if t == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", d[i + 8:i + 21])
        elif t == b"IDAT":
            idat += d[i + 8:i + 8 + n]
        i += 12 + n
    w, h = ihdr[0], ihdr[1]
    raw = zlib.decompress(idat)
    stride = 1 + 3 * w
    return w, h, [bytearray(raw[y * stride + 1:(y + 1) * stride]) for y in range(h)]


def snow_twin_bytes():
    """the palette with only the SNOW_COLS columns repainted (same encoder as the kit: filter 0, 8-bit RGB)"""
    pidx = {n: i for i, (n, _, _) in enumerate(PALETTE)}
    snow = {pidx[n]: K.hex_rgb(hx) for n, hx in SNOW_COLS.items()}

    def pix(x, y):
        c = x // K.COLW
        if c in snow:
            return snow[c]
        return K.hex_rgb(PALETTE[c][1]) if c < len(PALETTE) else (128, 128, 128)
    tmp = os.path.join(EXPORT, "_snow_tmp.png")
    K._write_png(tmp, K.TEX, K.TEX, pix)
    data = open(tmp, "rb").read()
    os.remove(tmp)
    return data


def write_snow_twin():
    os.makedirs(EXPORT, exist_ok=True)
    data = snow_twin_bytes()
    with open(os.path.join(EXPORT, SNOW_FILE), "wb") as fh:
        fh.write(data)


def convert():
    base = K._load_rbx_tool()
    build = json.load(open(os.path.join(EXPORT, BUILD_JSON), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    rbx = os.path.join(EXPORT, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh") and old.startswith("st1_"):
            os.remove(os.path.join(rbx, old))
    man = {"format": FORMAT, "theme": "street",
           "generator": "%s + %s (read-only, re-pointed) (Blender %s)" % (build["generator"], build["kit"],
                                                                         build["blender"]),
           "axes": ("Roblox axes, studs: +Y up; origin = the piece's base point (see 'pivotNote'); front = -Z "
                    "(Blender +Y); geometry is stored relative to the piece origin (1 x 1 x 1 holder parts at the "
                    "origin, as decor_v1)"),
           "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE,
           "textureSnow": MESH_PREFIX + SNOW_FILE, "vertex_size": 36,
           "snowColumns": {n: {"column": pal[n]["column"], "snow": "#" + hx} for n, hx in SNOW_COLS.items()},
           "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                       for c in build["palette"]["colours"]],
           "order": [p[0] for p in PIECES], "pieces": {}}
    total, street, nfiles = 0, 0, 0
    for bid, e in build["pieces"].items():
        objects, _, V_, T_, N_ = base.read_obj(os.path.join(EXPORT, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
        out = {"name": e["name"], "budget": e["budget"], "uses": e["uses"], "castShadow": e["castShadow"],
               "objects": {}}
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
                                     "snowColours": sorted(c for c in meta["colours"] if c in SNOW_COLS),
                                     "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
            nfiles += 1
        assert tot <= e["budget"], (bid, "tris", tot, e["budget"])
        out.update({"tris": tot, "streetTris": tot * e["uses"], "parts": len(out["objects"]),
                    "bbox": [[round(v, 3) for v in LO], [round(v, 3) for v in HI]],
                    "size": [round(h - l, 3) for l, h in zip(LO, HI)]})
        man["pieces"][bid] = out
        total += tot
        street += tot * e["uses"]
        print("  %-17s tris %4d/%4d x%2d parts %d size %s" % (bid, tot, e["budget"], e["uses"], out["parts"],
                                                              out["size"]))
    assert street <= STREET_BUDGET, street
    man["totalTris"] = total
    man["streetTris"] = street
    with open(os.path.join(EXPORT, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    print("[street] wrote %d .mesh files, set %d tris, planned street %d" % (nfiles, total, street))
    check()
    return man


def check():
    base = K._load_rbx_tool()
    man = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert man["format"] == FORMAT and list(man["pieces"]) == [p[0] for p in PIECES]
    n, total, street = 0, 0, 0
    for bid, b in man["pieces"].items():
        tot = 0
        for oname, o in b["objects"].items():
            assert oname.startswith("st1_")
            p = os.path.join(EXPORT, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (bid, oname)
            assert K.signed_volume(p) > 0, (bid, oname)
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
            if o["emissive"]:
                assert o["colours"] == ["lit"] and abs(uvs[0][0] - 0.5) < 0.2, (oname, "glow disc")
            tot += info["faces"]
            n += 1
        assert tot == b["tris"] <= b["budget"], (bid, tot)
        total += tot
        street += tot * b["uses"]
    assert total == man["totalTris"] and street == man["streetTris"] <= STREET_BUDGET
    # palettes: the twin differs from the palette in exactly the snow columns
    w, h, a = _png_rows(os.path.join(EXPORT, PALETTE_FILE))
    w2, h2, s = _png_rows(os.path.join(EXPORT, SNOW_FILE))
    assert (w, h) == (w2, h2) == (K.TEX, K.TEX)
    snowc = {K.PIDX[nm] for nm in SNOW_COLS}
    diff = {x // K.COLW for x in range(w) if a[h // 2][3 * x:3 * x + 3] != s[h // 2][3 * x:3 * x + 3]}
    assert diff == snowc, (diff, snowc)
    assert all(a[y] == a[0] and s[y] == s[0] for y in range(h))
    assert open(os.path.join(EXPORT, SNOW_FILE), "rb").read() == snow_twin_bytes(), "snow twin stale"
    print("[street] check OK: %d meshes, set %d tris, planned street %d, twin differs in columns %s" % (
        n, total, street, sorted(diff)))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[street] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
