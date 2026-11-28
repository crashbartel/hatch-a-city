"""Hatch a City - Contemporary v2 (shop egg #2 `contemporary`, shown as "Modern"; M14 Part 4, art batch A, worker BA).
Contract: docs/M14_PART4_CONTRACT.md 5b; list: docs/m14/D2_new_buildings_list.md (ids fixed). New buildings ONLY: the
shipped contemporary_v1 set is never re-exported.

  ct_skate_park   Skate Park   Green (Park)   Rare   pale concrete bowl set into a grassy berm, a fun box with two
                                                      ramps on a concrete pad, white blade wall with a teal stripe,
                                                      trees, two light masts (the height)
  round 2 (worker BA2):
  ct_juice_bar      Juice Bar       Shop    Common  white concrete kiosk pod, glass front, timber slat counter before a
                                                    lit back wall, orange-slice disc on a white blade, green roof
  ct_sculpture_lawn Sculpture Lawn  Park    Common  lawn with a big white looping ribbon (a half-twisted band on a
                                                    plinth), timber deck benches, three cone trees, gravel path
  ct_music_shop     Music Shop      Shop    Rare    two-storey white box over an OPEN shop floor (piano + drum kit as
                                                    silhouettes before an amber back wall), guitar blade sign
Mode `stills [tag]` = build + the round-2 stills only (no sheet, no export).

Same pipeline as hac_contemporary_v1.py, which is imported READ-ONLY for its palette re-pointing and its pieces
(curtain, slab, round_tree, cone_tree, bench, bollard, ...); the shared kit is re-pointed again here at the v2 folder.
Palette = the contemporary v1 palette unchanged (53 columns, nothing appended), written as
art/export/contemporary_v2/hac_contemporary_palette.png. The contemporary set has no snow palette (flat roofs; not in
tools/snow_palettes.py SETS), so neither has v2. Render helpers come from hac_suburban_v2.py (no side effects).
Front = Blender +Y (Roblox -Z), origin bottom centre, design studs at FOOT 7.4, footprint <= 7.4, 4 parts.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_contemporary_v2.py -- <mode> [tag]
Modes: look [tag]   build + stats + game-view stills (iteration, no export)
       all  [tag]   build, export OBJ/FBX, convert .mesh v2.00, manifest + studio/ContemporaryManifestV2.luau, stills,
                    comparison sheet
Plain Python 3:
  python art/blender/hac_contemporary_v2.py --check
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_contemporary_v1 as C1      # noqa: E402  read-only: re-points the kit palette to the contemporary columns
import hac_suburban_v2 as SB          # noqa: E402  BA render helpers (no side effect at import)
K = C1.K

THEME = "contemporary"
EXPORT = os.path.join(PROJ, "art", "export", "contemporary_v2")
V1 = os.path.join(PROJ, "art", "export", "contemporary_v1")
EVID = SB.EVID
LUAU = os.path.join(PROJ, "studio", "ContemporaryManifestV2.luau")
BUILD_JSON = "contemporary_v2_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = C1.PALETTE_FILE
MESH_PREFIX = "rbxasset://HAC/contemporary_v2/"
FORMAT = "hac-contemporary-v1/1"       # same schema as the v1 manifest
GEN = "art/blender/hac_contemporary_v2.py"
LIT = C1.LIT

# theme facts (measured from art/export/contemporary_v1/manifest.json): average tris per rarity, ceiling = +15 %
THEME_AVG = {"Common": 845.3, "Rare": 1126.7}
CEILING = {r: min(K.BUDGET[r], int(THEME_AVG[r] * 1.15)) for r in THEME_AVG}
BANDS = dict(C1.BANDS)

BUILDINGS = [
    ("ct_skate_park", "Skate Park", "Green", "Rare", None, 11.0),
    # round 2 (worker BA2)
    ("ct_juice_bar", "Juice Bar", "Shop", "Common", None, 8.0),
    ("ct_sculpture_lawn", "Sculpture Lawn", "Green", "Common", None, 8.0),
    ("ct_music_shop", "Music Shop", "Shop", "Rare", None, 11.0),
]
PLANNED = ["ct_juice_bar", "ct_sculpture_lawn", "ct_music_shop", "ct_skate_park"]
IDS = [b[0] for b in BUILDINGS]
ROUND2 = ["ct_juice_bar", "ct_sculpture_lawn", "ct_music_shop"]


def setup():
    K.OPEN_BACKS = True
    K.EXPORT_ROOT = EXPORT
    K.PALETTE_FILE = PALETTE_FILE
    K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
    K.MESH_PREFIX = MESH_PREFIX
    K.EVID = EVID


if K.IN_BLENDER:
    import bpy
    from mathutils import Matrix, Vector
    G = C1.G
    rot_xyz = K.rot_xyz

    # ------------------------------------------------------------------ local pieces
    def bowl(b, cx, cy, n=16, sx=1.0, sy=1.0, r_foot=2.1, r_cope=1.62, r_lip=1.46, r_floor=0.85, z_rim=0.95,
             z_floor=0.25, berm="roof_garden", cope="steel", wall="paving", floor="concrete_grey"):
        """skate bowl in a grassy berm: one closed ring solid (foot -> berm top -> coping -> inner wall -> floor
        edge -> back to the foot underneath) + a floor disc. Elliptical with sx / sy. 8n + (4n - 4) tris."""
        bm = b.bm

        def ring(r, z):
            return [bm.verts.new((cx + sx * r * math.cos(2 * math.pi * i / n),
                                  cy + sy * r * math.sin(2 * math.pi * i / n), z)) for i in range(n)]
        rings = [ring(r_foot, G - 0.02), ring(r_cope, z_rim), ring(r_lip, z_rim), ring(r_floor, z_floor)]
        mats = [berm, cope, wall, floor]
        for k in range(4):
            A, B = rings[k], rings[(k + 1) % 4]
            for i in range(n):
                j = (i + 1) % n
                b._face((A[i], A[j], B[j], B[i]), mats[k])
        pts = [(cx + sx * r_floor * 1.02 * math.cos(2 * math.pi * i / n),
                cy + sy * r_floor * 1.02 * math.sin(2 * math.pi * i / n)) for i in range(n)]
        b.prism(pts, G - 0.01, z_floor + 0.01, floor)

    def mast(b, lit, x, y, h, face_rz):
        """light mast: slim steel pole, crossbar, two lamp heads whose lit faces turn to face_rz (degrees about Z,
        0 = toward +Y / the street)"""
        b.cyl((x, y, G), 0.11, h - G, "steel", sides=6, r2=0.07)
        R = rot_xyz(z=face_rz)
        M = Matrix.Translation((x, y, h)) @ R.to_4x4()
        b.box(M @ Vector((0, 0.02, 0.05)), (1.0, 0.1, 0.1), "steel", R)
        for dx in (-0.34, 0.34):
            b.box(M @ Vector((dx, 0.0, 0.32)), (0.44, 0.26, 0.42), "bronze", R @ rot_xyz(x=-18))
            lit.box(M @ Vector((dx, 0.0, 0.32)), (0.36, 0.3, 0.32), LIT, R @ rot_xyz(x=-18))   # glows on both faces
        return h + 0.6

    def kicker(b, x0, x1, y0, y1, z0, z1, up="+x", mat="concrete_white"):
        """wedge ramp: rises toward `up` (+x or -x), extruded along y"""
        prof = [(x0, z0), (x1, z0), (x1, z1)] if up == "+x" else [(x0, z0), (x1, z0), (x0, z1)]
        b.prism_y(prof, y0, y1, mat, edge_mats=["concrete_grey", "steel" if up == "+x" else "paving",
                                                  "paving" if up == "+x" else "steel"])

    # ================================================================== Skate Park (Park, Rare)
    def b_skate_park(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        # the bowl, back-left, set into a grassy berm
        BX, BY, SX_, SY_ = -1.15, -1.0, 1.08, 0.86
        ZR = 0.95
        bowl(base, BX, BY, sx=SX_, sy=SY_, z_rim=ZR)
        # concrete pad front-right with a fun box (two ramps + a flat deck with steel edges)
        base.bounds(0.3, 3.3, 0.2, 3.3, G - 0.02, G + 0.05, "paving")
        PZ = G + 0.05
        base.bounds(1.25, 2.15, 0.7, 2.3, PZ, PZ + 0.48, "concrete_white")
        kicker(base, 0.45, 1.25, 0.7, 2.3, PZ, PZ + 0.48, up="+x")
        kicker(base, 2.15, 2.95, 0.7, 2.3, PZ, PZ + 0.48, up="-x")
        for x in (1.25, 2.15):
            base.bounds(x - 0.04, x + 0.04, 0.7, 2.3, PZ + 0.44, PZ + 0.52, "steel")
        # white blade wall at the back with a rising teal stripe (both faces)
        WX0, WX1, WY0, WY1, WZ = 0.55, 3.35, -3.35, -3.05, 3.3
        base.bounds(WX0, WX1, WY0, WY1, G - 0.02, WZ, "concrete_white")
        stripe = [(0.85, G + 0.45), (1.55, G + 0.45), (3.35, WZ - 0.75), (3.35, WZ - 0.05), (2.95, WZ - 0.05)]
        base.prism_y(stripe, WY1 - 0.01, WY1 + 0.03, "glass_teal")
        base.bounds(WX1 - 0.01, WX1 + 0.03, WY0, WY1, WZ - 0.75, WZ - 0.05, "glass_teal")
        base.bounds(WX0 - 0.03, WX1 + 0.03, WY0 - 0.03, WY1 + 0.03, WZ, WZ + 0.08, "bronze")
        # two light masts on opposite corners (the height), lamps turned to the bowl / pad
        mast(base, lit, 2.95, 3.0, 8.75, 135)
        mast(base, lit, -2.95, -2.95, 8.75, -45)
        # trees, cone trees on the berm side, a timber ledge seat along the left edge, path from the street
        C1.round_tree(base, 0.0, -0.05, G, h=2.9, r=0.72, sub=1)
        C1.cone_tree(base, -2.95, 2.85, G, h=1.5, r=0.34)
        C1.round_tree(base, 0.05, -2.85, G, h=2.5, r=0.7, sub=1)
        C1.cone_tree(base, -3.1, 0.75, G, h=1.6, r=0.36)
        C1.cone_tree(base, 0.8, -1.55, G, h=1.3, r=0.3)
        base.bounds(-3.35, -3.0, 1.15, 2.0, G - 0.02, G + 0.36, "concrete_white")
        base.bounds(-3.33, -3.02, 1.17, 1.98, G + 0.36, G + 0.42, "wood_soffit")
        base.bounds(-1.55, -0.65, 0.9, 3.55, G - 0.02, G + 0.04, "paving")
        for x, y in ((-1.75, 3.25), (-0.45, 3.25)):
            C1.bollard(base, lit, x, y)
        # stage 2: steel grind rail on the pad, quarter-pipe against the blade wall, bench, planter cubes
        for x in (0.75, 2.75):
            ex.bounds(x - 0.04, x + 0.04, 2.83, 2.91, PZ, PZ + 0.32, "steel")
        ex.bounds(0.55, 2.95, 2.82, 2.92, PZ + 0.32, PZ + 0.4, "steel")
        qp = [(-1.85, PZ), (-2.2, PZ + 0.05), (-2.45, PZ + 0.2), (-2.68, PZ + 0.48), (-2.84, PZ + 0.85),
              (-2.9, PZ + 1.15), (-3.03, PZ + 1.15), (-3.03, PZ)]
        ex.prism_x(qp, 1.0, 3.1, "concrete_white",
                   edge_mats=["paving", "paving", "paving", "paving", "paving", "steel", "concrete_white",
                              "concrete_grey"])
        C1.bench(ex, -2.45, -1.55, 1.75, 2.0, G)
        for x, y in ((3.0, -0.75), (-0.55, 0.85)):
            C1.planter(ex, x - 0.25, x + 0.25, y - 0.25, y + 0.25, G - 0.02, h=0.34)
        # stage 3: skater on the bowl lip (board across the coping, helmet)
        sy = BY + SY_ * 1.54
        res.box((BX, sy, ZR + 0.06), (0.9, 0.26, 0.05), "door_red")
        for dx in (-0.28, 0.28):
            res.box((BX + dx, sy, ZR + 0.02), (0.08, 0.22, 0.06), "steel")
        K.resident(res, (BX, sy, ZR + 0.085), shirt="pool", hat="door_red", s=0.62)

    # ================================================================== round 2 (worker BA2) local pieces
    FACE = rot_xyz(x=-90)                     # a cylinder along +Y: a disc that faces the street

    def disc(b, c, r, depth, mat, sides=10):
        return b.cyl(c, r, depth, mat, sides=sides, R=FACE)

    def ribbon(b, cx, cy, rx, rz, z_bot, w=0.5, th=0.1, n=16, wob=0.45, mat="concrete_white"):
        """a looping ribbon: a band swept round an upright loop (in the XZ plane, facing the street) with a half
        twist (Moebius), so it closes on itself with the cross-section turned over. n segments, 8 n tris."""
        bm = b.bm
        zc = z_bot + rz

        def c(t):
            return Vector((cx + rx * math.sin(t), cy + wob * math.sin(2 * t), zc - rz * math.cos(t)))
        rings = []
        for i in range(n):
            t = 2 * math.pi * i / n
            T = (c(t + 1e-3) - c(t - 1e-3)).normalized()
            N0 = Vector((0, 1, 0))
            N0 = (N0 - T * N0.dot(T)).normalized()
            B = T.cross(N0)
            th_ = t / 2
            W = N0 * math.cos(th_) + B * math.sin(th_)
            H = -N0 * math.sin(th_) + B * math.cos(th_)
            p = c(t)
            rings.append([bm.verts.new(p + W * sw * w / 2 + H * sh * th / 2)
                          for sw, sh in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
        for i in range(n):
            A = rings[i]
            if i < n - 1:
                Bv = rings[i + 1]
            else:
                Bv = [rings[0][(k + 2) % 4] for k in range(4)]      # half twist: the section comes back turned over
            for k in range(4):
                b._face((A[k], A[(k + 1) % 4], Bv[(k + 1) % 4], Bv[k]), mat)

    # ================================================================== Juice Bar (Shop, Common)
    def b_juice_bar(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        base.bounds(-2.2, 1.6, 0.4, 2.1, G - 0.02, G + 0.04, "paving")                     # forecourt
        base.bounds(-0.6, 0.5, 2.1, 3.6, G - 0.02, G + 0.04, "paving")
        X0, X1, Y0, Y1, ZT = -2.5, 1.6, -2.4, 0.4, 3.0
        YB = Y0 + 1.05                                                                      # back block face
        base.bounds(X0, X1, Y0, YB, G, ZT, "concrete_white")                               # back block
        base.bounds(X0, X0 + 0.32, YB, Y1, G, ZT, "concrete_white")                        # cheeks
        base.bounds(X1 - 0.32, X1, YB, Y1, G, ZT, "concrete_white")
        base.prism(K.oct_pts((X0 + X1) / 2, (Y0 + Y1) / 2 + 0.1, X1 - X0 + 0.5, Y1 - Y0 + 0.6, 0.45), ZT, ZT + 0.34,
                   "concrete_white", bottom="wood_soffit")                                 # pod roof slab
        base.prism(K.oct_pts((X0 + X1) / 2, (Y0 + Y1) / 2 + 0.1, X1 - X0 + 0.2, Y1 - Y0 + 0.3, 0.35), ZT + 0.34,
                   ZT + 0.42, "roof_garden")                                               # green roof
        base.bounds(X0 + 0.32, X1 - 0.32, YB, Y1, G, 0.55, "concrete_grey")                # raised kiosk floor
        # glass front (left part), timber slat counter (right part), lit back wall + a shelf of juice bottles
        GX = -1.05
        base.bounds(X0 + 0.32, GX, Y1 - 0.08, Y1 - 0.02, 0.55, ZT, "glass_sky")
        base.bounds(GX - 0.05, GX + 0.05, Y1 - 0.1, Y1, 0.55, ZT, "bronze")
        base.bounds(GX, X1 - 0.32, Y1 - 0.35, Y1, G, 1.3, "wood_soffit")                   # counter body
        for k in range(6):
            x = GX + 0.2 + k * (X1 - 0.32 - GX - 0.4) / 5
            base.bounds(x - 0.05, x + 0.05, Y1, Y1 + 0.05, G + 0.08, 1.24, "wood_dark")    # slats
        base.bounds(GX - 0.05, X1 - 0.27, Y1 - 0.4, Y1 + 0.12, 1.3, 1.38, "concrete_white")  # counter top
        lit.bounds(X0 + 0.4, X1 - 0.4, YB, YB + 0.03, 0.8, ZT - 0.25, LIT)                  # lit back wall
        lit.bounds(GX + 0.05, X1 - 0.35, Y1 + 0.05, Y1 + 0.08, 1.24, 1.29, LIT)             # glow under the top
        base.bounds(X0 + 0.5, X1 - 0.5, YB, YB + 0.22, 1.85, 1.92, "bronze")               # shelf
        for k, col in enumerate(("maple", "flower_yellow", "hedge", "flower_pink", "maple", "flower_yellow")):
            x = X0 + 0.75 + k * 0.52
            base.bounds(x - 0.09, x + 0.09, YB + 0.05, YB + 0.17, 1.92, 2.22, col)
        # the white blade with the orange-slice disc (no text): broad face to the street
        BX0, BX1, BY0, BY1, BZ = 1.95, 3.4, -0.25, 0.0, 5.75
        base.bounds(BX0, BX1, BY0, BY1, G, BZ, "concrete_white")
        base.bounds(BX0 - 0.02, BX1 + 0.02, BY0 - 0.02, BY1 + 0.02, BZ, BZ + 0.06, "bronze")
        OC = Vector(((BX0 + BX1) / 2, BY1, 4.65))
        disc(base, OC, 0.66, 0.07, "maple", sides=10)                                       # peel
        disc(base, OC, 0.56, 0.1, "trim_white", sides=10)                                   # pith
        disc(base, OC, 0.48, 0.12, "maple", sides=10)              # flesh
        for a in (0, 60, 120):
            base.box(OC + Vector((0, 0.13, 0)), (0.05, 0.03, 0.94), "trim_white", rot_xyz(y=a))   # segments
        base.box(OC + Vector((0, 0.14, 0)), (0.12, 0.03, 0.12), "trim_white")
        C1.round_tree(base, 2.75, -2.55, G, h=3.0, r=0.72)
        C1.cone_tree(base, -3.05, -2.95, G, h=1.6, r=0.36)
        K.shrub(base, 2.9, 1.4, G, r=0.34, mat="roof_garden", under="garden_dark", sub=1)
        # stage 2: three stools at the counter, two planter cubes
        for x in (-0.55, 0.25, 1.05):
            ex.cyl((x, Y1 + 0.55, G + 0.04), 0.04, 0.62, "steel", sides=4)
            ex.cyl((x, Y1 + 0.55, G + 0.66), 0.17, 0.07, "maple", sides=6)
        for x, y in ((-1.85, 2.45), (1.25, 2.45)):
            C1.planter(ex, x - 0.25, x + 0.25, y - 0.25, y + 0.25, G + 0.04, h=0.4)
        # stage 3: the server behind the counter
        K.resident(res, (0.25, Y1 - 0.75, 0.55), shirt="maple", apron="trim_white", s=0.62, detail=False)

    # ================================================================== Sculpture Lawn (Park, Common)
    def b_sculpture_lawn(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        SX, SY = 0.35, -0.85
        base.bounds(-0.45, 0.45, 0.5, 3.6, G - 0.02, G + 0.03, "concrete_grey")             # gravel path
        base.cyl((SX, SY, G - 0.02), 1.25, 0.08, "concrete_grey", sides=10)                 # gravel round
        base.cyl((SX, SY, G), 0.72, 0.25, "concrete_white", sides=8)                        # plinth
        ribbon(base, SX, SY, 1.3, 1.75, G + 0.25, w=0.55, th=0.1, n=20, wob=0.4)
        # timber deck benches on white feet
        for x0, x1, y0, y1 in ((-2.95, -2.45, -0.4, 1.4), (1.15, 2.75, 1.75, 2.25)):
            long_y = (y1 - y0) > (x1 - x0)
            for f in (0.15, 0.85):
                if long_y:
                    yy = y0 + (y1 - y0) * f
                    base.bounds(x0 + 0.05, x1 - 0.05, yy - 0.1, yy + 0.1, G, G + 0.32, "concrete_white")
                else:
                    xx = x0 + (x1 - x0) * f
                    base.bounds(xx - 0.1, xx + 0.1, y0 + 0.05, y1 - 0.05, G, G + 0.32, "concrete_white")
            base.bounds(x0, x1, y0, y1, G + 0.32, G + 0.42, "wood_soffit")
        # three cone trees (the tallest is the height)
        C1.cone_tree(base, -2.75, -2.7, G, h=5.4, r=0.62)
        C1.cone_tree(base, 2.85, -2.6, G, h=3.7, r=0.5)
        C1.cone_tree(base, -2.85, 2.85, G, h=2.6, r=0.42)
        K.shrub(base, 2.9, 0.35, G, r=0.34, mat="roof_garden", under="garden_dark", sub=1)
        # stage 1: bollard lights along the path
        for x, y in ((-0.7, 1.25), (0.7, 1.25), (-0.7, 3.1), (0.7, 3.1)):
            C1.bollard(base, lit, x, y)
        # stage 2: a small bronze piece on a white cube, two planters
        ex.bounds(2.15, 2.65, -0.85, -0.35, G, G + 0.55, "concrete_white")
        ex.ico((2.4, -0.6, G + 0.85), 0.3, "bronze", sub=1, scale_=(0.8, 0.8, 1.15))
        for x, y in ((-1.3, 3.05), (1.3, 3.05)):
            C1.planter(ex, x - 0.25, x + 0.25, y - 0.25, y + 0.25, G - 0.02, h=0.34)
        # stage 3: a visitor sitting on the left bench
        K.resident(res, (-2.7, 0.5, G + 0.2), R=rot_xyz(z=-90), shirt="flower_lilac", s=0.62)

    # ================================================================== Music Shop (Shop, Rare)
    def b_music_shop(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        X0, X1, Y0, Y1 = -2.95, 2.4, -2.75, 0.55
        YB, Z1, Z2 = -1.35, 3.2, 6.35
        base.bounds(-3.3, 3.3, Y1, 2.9, G - 0.02, G + 0.04, "paving")
        base.bounds(1.4, 2.4, 2.9, 3.6, G - 0.02, G + 0.04, "paving")
        base.bounds(X0, X1, Y0, YB, G, Z1, "concrete_white")                                # back block
        base.bounds(X0, X0 + 0.3, YB, Y1, G, Z1, "concrete_white")                         # cheeks
        base.bounds(X1 - 0.3, X1, YB, Y1, G, Z1, "concrete_white")
        base.bounds(X0 + 0.3, X1 - 0.3, YB, Y1, G, G + 0.1, "concrete_grey")               # shop floor
        # upper box (overhangs the shop floor, timber soffit) + roof deck
        UB = (X0, X1, Y0, Y1 + 0.35)
        base.prism(C1.rect(*UB), Z1, Z2, "concrete_white", bottom="wood_soffit")
        base.prism(C1.rect(UB[0] + 0.05, UB[1] - 0.05, UB[2] + 0.05, UB[3] - 0.05), Z1 - 0.08, Z1, "bronze")
        C1.pane(base, lit, UB, "front", -1.05, 4.75, 2.2, 1.5, "lit", mull=1)              # the studio bay
        C1.pane(base, lit, UB, "front", 1.45, 4.75, 1.3, 1.5, "refl")
        C1.pane(base, lit, UB, "left", -0.4, 4.75, 1.8, 1.25, "refl")
        C1.pane(base, lit, UB, "right", -0.4, 4.75, 1.8, 1.25, "glass")
        base.bounds(X0 + 0.1, X1 - 0.1, -0.6, UB[3] - 0.1, Z2, Z2 + 0.06, "wood_soffit")      # roof deck (front)
        base.bounds(X0 + 0.1, X1 - 0.1, Y0 + 0.1, -0.6, Z2, Z2 + 0.08, "roof_garden")         # green roof (back)
        C1.glass_rail(base, X0 + 0.05, X1 - 0.05, UB[3] - 0.13, UB[3] - 0.05, Z2)
        # open shop floor: glass at both ends, a door on the right, a lit back wall with a piano and a drum kit
        base.bounds(X0 + 0.3, X0 + 0.6, Y1 - 0.08, Y1 - 0.02, G + 0.1, Z1, "glass_sky")
        base.bounds(X0 + 0.6, X0 + 0.68, Y1 - 0.1, Y1, G + 0.1, Z1, "bronze")
        DX = X1 - 0.75
        base.bounds(DX - 0.45, DX + 0.45, Y1 - 0.08, Y1 - 0.02, G + 0.1, G + 2.3, "glass_deep")
        base.bounds(DX - 0.52, DX + 0.52, Y1 - 0.1, Y1, G + 2.3, Z1, "bronze")
        base.bounds(DX - 0.52, DX - 0.45, Y1 - 0.1, Y1, G + 0.1, G + 2.3, "bronze")
        lit.bounds(X0 + 0.35, X1 - 0.35, YB, YB + 0.03, G + 0.35, Z1 - 0.15, LIT)           # amber shop floor
        PZ = G + 0.1
        PX = 0.55                                     # piano moved right, out from behind the cheek
        piano = [(-2.45 + PX, -1.05), (-1.05 + PX, -1.05), (-1.05 + PX, -0.65), (-1.45 + PX, -0.35), (-1.75 + PX, 0.05),
                 (-2.45 + PX, 0.05)]
        base.prism(piano, PZ + 0.62, PZ + 0.95, "eye")
        base.box((-1.95 + PX, -0.48, PZ + 1.25), (0.85, 0.06, 0.62), "eye", rot_xyz(x=-58))       # lid up
        for x, y in ((-2.35 + PX, -0.95), (-1.15 + PX, -0.95), (-2.35 + PX, -0.05)):
            base.bounds(x - 0.05, x + 0.05, y - 0.05, y + 0.05, PZ, PZ + 0.62, "eye")
        base.bounds(-2.45 + PX, -1.05 + PX, -1.25, -1.05, PZ + 0.78, PZ + 0.86, "trim_white")          # keys
        # drum kit: bass drum (faces the street), two toms, snare, two cymbals
        DKX = 0.95
        disc(base, (DKX, -0.75, PZ + 0.38), 0.38, 0.32, "door_red", sides=8)
        disc(base, (DKX, -0.42, PZ + 0.38), 0.31, 0.02, "trim_white", sides=8)
        for dx, z in ((-0.22, 0.95), (0.22, 0.98)):
            base.cyl((DKX + dx, -0.75, PZ + z), 0.17, 0.2, "door_red", sides=6)
        base.cyl((DKX - 0.6, -0.5, PZ), 0.03, 0.62, "steel", sides=4)
        base.cyl((DKX - 0.6, -0.5, PZ + 0.62), 0.2, 0.16, "steel", sides=6)                 # snare
        for dx in (-0.75, 0.75):
            base.cyl((DKX + dx, -0.85, PZ), 0.025, 1.25, "steel", sides=4)
            base.cyl((DKX + dx, -0.85, PZ + 1.25), 0.3, 0.03, "flower_yellow", sides=8)      # brass cymbals
        # the guitar blade sign: a tall white blade at the right front corner, broad face to the street (no text)
        BX0, BX1, BY0, BY1, BZ = 2.45, 3.55, 0.25, 0.5, 9.35
        base.bounds(BX0, BX1, BY0, BY1, G, BZ, "concrete_white")
        base.bounds(BX0 - 0.02, BX1 + 0.02, BY0 - 0.02, BY1 + 0.02, BZ, BZ + 0.06, "bronze")
        gc, tilt = Vector(((BX0 + BX1) / 2 - 0.15, BY1, 7.8)), math.radians(-22)

        def gp(u, v, w=0.0):                       # guitar plane: u across, v up, tilted
            u, v = u * 1.2, v * 1.2
            return gc + Vector((u * math.cos(tilt) + v * math.sin(tilt), w, -u * math.sin(tilt) + v * math.cos(tilt)))
        disc(base, gp(0, -0.55), 0.4, 0.07, "maple", sides=10)                             # lower bout
        disc(base, gp(0, -0.12), 0.3, 0.07, "maple", sides=8)                              # upper bout
        disc(base, gp(0, -0.3, 0.05), 0.12, 0.05, "bronze", sides=6)                         # sound hole
        base.box(gp(0, 0.45, 0.06), (0.12, 0.05, 1.0), "bronze", rot_xyz(y=math.degrees(tilt)))   # neck
        base.box(gp(0, 0.95, 0.06), (0.2, 0.05, 0.3), "bronze", rot_xyz(y=math.degrees(tilt)))  # head
        C1.cone_tree(base, -3.05, 3.0, G, h=1.7, r=0.36)
        K.shrub(base, 0.8, 3.05, G, r=0.34, mat="roof_garden", under="garden_dark", sub=1)
        for x in (0.95, 2.85):
            C1.bollard(base, lit, x, 3.25)
        # stage 2: two speaker cubes by the shop floor, a parasol and a planter on the roof deck
        for x in (-2.55, 2.95):
            ex.bounds(x - 0.3, x + 0.3, 0.9, 1.45, G + 0.04, G + 0.72, "eye")
            ex.cyl((x, 1.45, G + 0.42), 0.2, 0.03, "steel", sides=8, R=FACE)
        C1.parasol(ex, -1.6, 0.0, Z2 + 0.06, h=1.5, r=0.75, mat="trim_white")
        C1.planter(ex, 0.8, 1.4, -0.45, 0.15, Z2 + 0.06, h=0.36)
        # stage 3: the musician at the door with a small guitar
        mp = Vector((DX - 0.1, Y1 + 0.75, G + 0.04))
        K.resident(res, mp, shirt="flower_lilac", s=0.62, wave=False, detail=False)
        res.box(mp + Vector((0.0, 0.2, 0.5)), (0.36, 0.08, 0.28), "maple", rot_xyz(y=-35))
        res.box(mp + Vector((0.28, 0.2, 0.72)), (0.05, 0.05, 0.45), "bronze", rot_xyz(y=-55))

    BUILD_FN = {"ct_skate_park": b_skate_park, "ct_juice_bar": b_juice_bar, "ct_sculpture_lawn": b_sculpture_lawn,
                "ct_music_shop": b_music_shop}

    # ================================================================== build / stats / renders
    def build():
        return K.build_buildings("hac_contemporary_v2", BUILDINGS, BUILD_FN, palette_path=K.PALETTE_PATH)

    def green_share(info):
        """share of the lot plate seen from above that is green (lawn / garden colours on up-facing faces),
        from a top-down sample grid over the 7.2 lot (ray casts, render-independent)"""
        from mathutils.bvhtree import BVHTree
        out = {}
        GREEN = {"lawn", "hedge", "leaf_dark", "roof_garden", "garden_dark"}
        dg = bpy.context.evaluated_depsgraph_get()
        for bid, objs in info.items():
            trees = []
            for ob, meta in objs:
                if meta["group"] not in ("Base", "stage2_extras"):
                    continue
                me = ob.data
                vs = [ob.matrix_world @ v.co for v in me.vertices]
                trees.append((BVHTree.FromPolygons(vs, [p.vertices[:] for p in me.polygons]), me))
            g = t = 0
            N = 72
            for i in range(N):
                for j in range(N):
                    x = -3.6 + 7.2 * (i + 0.5) / N
                    y = -3.6 + 7.2 * (j + 0.5) / N
                    best = None
                    for tr, me in trees:
                        hit = tr.ray_cast(Vector((x, y, 50)), Vector((0, 0, -1)))
                        if hit[0] is not None and (best is None or hit[3] < best[0]):
                            best = (hit[3], me.materials[me.polygons[hit[2]].material_index].name)
                    if best is None:
                        continue
                    t += 1
                    g += best[1] in GREEN
            out[bid] = round(g / max(1, t), 3)
            print("[contemporary_v2] %s: green share seen from above (Base + extras, trees count) %.1f %%" % (
                bid, 100 * out[bid]))
        return out

    def stats(info):
        st, ok = K.building_stats(info, BUILDINGS, tag="contemporary_v2", verbose=True)
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            good = st[bid]["tris"] <= CEILING[rar] and lo <= h <= hi and st[bid]["parts"] == 4
            st[bid].update({"ceiling": CEILING[rar], "themeAvg": THEME_AVG[rar], "band": [lo, hi], "okV2": good})
            ok = ok and good
            print("[contemporary_v2] %-16s %s tris %d / ceiling %d (theme avg %.0f)  height %.2f band %s  %s" % (
                bid, rar, st[bid]["tris"], CEILING[rar], THEME_AVG[rar], h, BANDS[rar], "OK" if good else "FAIL"))
        return st, ok

    def renders(st, tag="", sheet_too=True):
        """round 2: stills + strip for the round-2 ids only (round-1 evidence stays), and the r2 sheet with all four
        new buildings beside four existing ones (day / night; the set has no snow palette)"""
        out = {}
        for bid in ROUND2:
            out[bid] = SB.stills(bid, "BA_r2_%s%s" % (bid, tag), st[bid]["height"])
        if not sheet_too:
            return out
        refs = ["ct_glass_bungalow", "ct_garden_pavilion", "ct_cantilever_villa", "ct_terrace_tower"]
        for bid in refs:
            SB.load_obj_building(bid, os.path.join(V1, "obj", bid + ".obj"))
        names = {"ct_garden_pavilion": "Garden Pavilion\nRare Park", "ct_cantilever_villa": "Cantilever Villa\nRare Home",
                 "ct_glass_bungalow": "Glass Bungalow\nCommon Home", "ct_terrace_tower": "Terrace Tower\nLegendary Home",
                 "ct_juice_bar": "Juice Bar (new)\nCommon Shop", "ct_sculpture_lawn": "Sculpture Lawn (new)\nCommon Park",
                 "ct_music_shop": "Music Shop (new)\nRare Shop", "ct_skate_park": "Skate Park (r1)\nRare Park"}
        entries = [(b, names[b]) for b in PLANNED] + [(b, names[b]) for b in refs]
        out["sheet"] = SB.sheet(entries, os.path.join(EVID, "BA_r2_sheet_contemporary%s.png" % tag),
                                res=(560 * len(entries), 1500), zc=7.6)
        return out

    def main(mode, tag=""):
        setup()
        sc, info = build()
        st, ok = stats(info)
        gs = green_share({b: info[b] for b in info if dict((x[0], x[2]) for x in BUILDINGS)[b] == "Green"})
        for bid in gs:
            ok = ok and gs[bid] >= 0.5
        result = {"ok": ok, "green": gs,
                  "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "objects")} for b in st}}
        if mode in ("look", "stills"):
            result["renders"] = renders(st, tag, sheet_too=(mode == "look"))
            return result
        assert ok, "a building is over budget / ceiling / envelope / band"
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, GEN)
        convert(gs)
        result["renders"] = renders(st, tag)
        return result


# ====================================================================== converter + manifest (Blender AND plain Python)
def convert(green=None):
    setup()
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note=THEME)
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = THEME
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/contemporary_v2/rbxmesh/*.mesh + art/export/contemporary_v2/" + PALETTE_FILE
                 + " into <Studio content>/HAC/contemporary_v2/ (one flat folder)")
    m["order"] = [b for b in PLANNED if b in m["buildings"]]
    m["missing"] = [b for b in PLANNED if b not in m["buildings"]]
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = "contemporary_v2"
        b["themeAvgTris"] = THEME_AVG[b["rarity"]]
        b["ceilingTris"] = CEILING[b["rarity"]]
        if green and bid in green:
            b["greenShare"] = green[bid]
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(m, indent=1) + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_contemporary_v2.py (mode all) from art/export/contemporary_v2/"
                 "manifest.json. Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    setup()
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT
    for bid, name, fam, rar, sig, hmax in BUILDINGS:
        assert bid in PLANNED, bid
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b["parts"] == 4, bid
        assert b["tris"] <= CEILING[rar], (bid, b["tris"], CEILING[rar])
        assert BANDS[rar][0] - 1e-3 <= hi[1] <= BANDS[rar][1] + 1e-3 and lo[1] >= -1e-3, (bid, "band", hi[1])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        groups = sorted(o["group"] for o in b["objects"].values())
        assert groups == ["Base", "stage1_lights", "stage2_extras", "stage3_resident"], (bid, groups)
        if fam == "Green":
            assert b.get("greenShare", 1.0) >= 0.5, (bid, "Park: less than half the plate is green", b["greenShare"])
        print("  %-16s %-7s %-5s tris %d / ceiling %d  size %s" % (bid, rar, fam, b["tris"], CEILING[rar], b["size"]))
    assert open(os.path.join(EXPORT, PALETTE_FILE), "rb").read() == open(os.path.join(V1, PALETTE_FILE), "rb").read()
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == m, "Luau out of sync"
    print("[contemporary_v2] check OK: %d meshes, manifest + Luau in sync, palette = v1 palette" % n)
    return n


if K.IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "all", _argv[1] if len(_argv) > 1 else "")
        print("[contemporary_v2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
