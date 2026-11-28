"""Hatch a City - Japanese v2 (M14 Part 4, worker BD): the four NEW jp_* buildings of docs/m14/D2_new_buildings_list.md
(list fixed in docs/M14_PART4_CONTRACT.md section 5b). Round 1 builds the Rare Park; round 2 adds the other three.

  jp_pottery_stall   Pottery Stall    Shop (Shop)   Common   round 2
  jp_rock_garden     Rock Garden      Park (Green)  Common   round 2
  jp_umbrella_shop   Umbrella Shop    Shop (Shop)   Rare     round 2
  jp_wisteria_arbor  Wisteria Arbor   Park (Green)  Rare     ROUND 1

Same pipeline, scale, pivot and part structure as the shipped set (art/blender/hac_japanese_v1.py, imported READ-ONLY
for its palette re-pointing and helpers, never edited; shipped v1 meshes are never re-exported):
  * front = Blender +Y (Roblox -Z), origin bottom centre, footprint <= 7.4, kit lot 7.2, K.OPEN_BACKS as in v1;
  * four parts per building: Base, stage1_lights (emissive "lit" only), stage2_extras, stage3_resident; no Anim parts;
  * palette = the v1 japanese palette (61 columns, unchanged) + 2 APPENDED wisteria violets (columns 61, 62), written to
    art/export/japanese_v2/hac_japanese_palette.png, plus hac_japanese_palette_snow.png with the SAME roof columns as
    tools/snow_palettes.py SETS["japanese_v1"] (tile_slate -> snow, tile_dark -> snow shade);
  * meshes art/export/japanese_v2/rbxmesh/<id>_<part>.mesh, prefix rbxasset://HAC/japanese_v2/;
  * manifest art/export/japanese_v2/manifest.json + studio/JapaneseManifestV2.luau, same schema AND the same `format`
    string as v1 so studio/ImportJapanese.luau accepts it unchanged (it reads mesh_id_prefix / texture from the manifest).

Run HEADLESS only (several art workers run at once; never the interactive Blender session):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_japanese_v2.py -- <mode>
Modes: stats | strips <id ...> | renders | all (as hac_medieval_v2.py)
Plain Python 3:
  python art/blender/hac_japanese_v2.py --check    re-read every .mesh, budgets, envelope, palettes, snow coverage, Luau
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(PROJ, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only (re-pointed at runtime, never edited)
import hac_japanese_v1 as V1          # noqa: E402  read-only: its import re-points K to the japanese palette
import snow_palettes as SP            # noqa: E402  read-only: snow colours, roof columns, PNG codec, OBJ face reader

THEME = "japanese"
SET = "japanese_v2"
EXPORT = os.path.join(PROJ, "art", "export", SET)
V1_EXPORT = os.path.join(PROJ, "art", "export", "japanese_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "BD")
LUAU = os.path.join(PROJ, "studio", "JapaneseManifestV2.luau")
BUILD_JSON = "japanese_v2_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = V1.PALETTE_FILE                       # hac_japanese_palette.png (same name, new folder)
SNOW_FILE = PALETTE_FILE.replace("_palette.png", "_palette_snow.png")
MESH_PREFIX = "rbxasset://HAC/%s/" % SET
FORMAT = V1.FORMAT                                   # same schema: ImportJapanese.luau asserts this string
SNOW_COLS = dict(SP.SETS["japanese_v1"][1])          # roof colour -> snow hex (the shipped set's rule)

V1_COLS = len(K.PALETTE)                             # 61: the shipped columns stay exactly where they are
V2_COLOURS = [                                       # APPENDED only (kit rule: never reorder or remove)
    ("wisteria",      "9C80D8", False),              # wisteria blossom (violet; flower_lilac is the light tone)
    ("wisteria_dark", "6B55A8", False),              # cluster shade / canopy underside
]
K.PALETTE = list(K.PALETTE) + V2_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX

NEW_BUILDINGS = [
    # id, name, family, rarity, signature, max height (docs/m14/D2_new_buildings_list.md; family = class Shop / Green)
    # catalogue order (D2 table order)
    ("jp_pottery_stall", "Pottery Stall", "Shop", "Common", None, 8.0),
    ("jp_rock_garden", "Rock Garden", "Green", "Common", None, 8.0),
    ("jp_umbrella_shop", "Umbrella Shop", "Shop", "Rare", None, 11.0),
    ("jp_wisteria_arbor", "Wisteria Arbor", "Green", "Rare", None, 11.0),
]
BANDS = V1.BANDS
# theme averages of the shipped set (manifest tris, measured): the hard ceiling is 15 % over these, and never over the
# kit budget (Common 1300, Rare 1600)
THEME_AVG = {"Common": (1148 + 996) / 2, "Rare": (1592 + 1578 + 1504) / 3}
CEILING = {r: min(K.BUDGET[r], int(THEME_AVG[r] * 1.15)) for r in THEME_AVG}
# round 2: one sheet per theme, the four new buildings between four shipped ones (two Commons left, two Rares right)
SHEET_REFS = ["jp_machiya_house", "jp_tea_stall", "jp_bamboo_teahouse", "jp_lantern_shop"]
R1_ARBOR_VIEWS = os.path.join(PROJ, "BD2_scratch", "round1_backup", "BD_jp_wisteria_arbor_views.png")

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz, facade = K.rot_xyz, K.facade
    G = V1.G   # lot top (0.2)
    V1_SPECS = V1.BUILDINGS

    # -------------------------------------------------------------- round-2 helpers (lean, own tri counts)
    def tri_poly(b, pts, c, t, mat, R=None):
        """flat polygon slab (pts in a local (u, v) plane, u = +X, v = +Z) facing +Y, thickness t, centred at c;
        concave outlines are triangulated (caps n-2 tris each + 2n side tris)"""
        R = R if R is not None else Matrix.Identity(3)
        M = Matrix.Translation(Vector(c)) @ R.to_4x4() @ rot_xyz(x=90).to_4x4()
        vs = b.prism(pts, -t / 2, t / 2, mat, M)
        V1.tri_caps(b, vs)

    def cloud_pine(b, trunk, pads, branches=(), r0=0.2):
        """tall cloud-pruned pine: a crooked trunk through `trunk` points (5-sided, tapering), thin branches, and
        flattened needle pads (x, y, z, r): 20 tris each"""
        n = len(trunk) - 1
        for i in range(n):
            qa, qb = Vector(trunk[i]), Vector(trunk[i + 1])
            ra, rb = r0 * (1 - 0.6 * i / n), r0 * (1 - 0.6 * (i + 1) / n)
            b.cyl(qa, ra, (qb - qa).length + 0.05, "wood_deep", sides=5, r2=rb,
                  R=Vector((0, 0, 1)).rotation_difference((qb - qa).normalized()).to_matrix())
        for p0, p1 in branches:
            V1.beam(b, p0, p1, 0.1, 0.1, "wood_deep")
        for x, y, z, r in pads:
            b.ico((x, y, z), r, "pine", sub=1, scale_=(1.3, 1.1, 0.42), under="leaf_dark")

    def parasol(b, c, r, mat, R=None, ring="plaster", under=None, handle=True):
        """open paper parasol (wagasa): shallow 8-sided canopy with a contrasting centre ring, thin handle
        (40 tris with the handle). c = canopy base centre, R tilts it (canopy axis = R's +Z)."""
        R = R if R is not None else Matrix.Identity(3)
        c = Vector(c)
        up = R @ Vector((0, 0, 1))
        h = r * 0.42
        b.cone(c, r, h, mat, sides=8, R=R, under=under or mat)
        b.cone(c + up * (0.62 * h), 0.38 * r + 0.05, 0.38 * h + 0.05, ring, sides=8, R=R)
        if handle:
            b.cyl(c - up * (r * 0.95), 0.035, r * 0.95 + h, "wood_deep", sides=4, R=R)

    # ============================================================== Common Shop: Pottery Stall
    def b_pottery_stall(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="gravel")
        X0, X1, Y0, Y1 = -2.9, 0.9, -2.5, 0.45
        body = (X0, X1, Y0, Y1)
        CX = (X0 + X1) / 2
        ZT = 3.15
        base.bounds(X0 - 0.05, X1 + 0.05, Y0 - 0.05, Y1 + 0.05, G - 0.02, 0.35, "lantern_stone_dk")
        # plaster back wall, timber side cheeks, front posts and beam (open stall front)
        base.bounds(X0, X1, Y0, Y0 + 0.22, 0.35, ZT, "plaster")
        for x0 in (X0, X1 - 0.2):
            base.bounds(x0, x0 + 0.2, Y0, Y1 - 0.75, 0.35, ZT, "wood_natural")
        for x in (X0 + 0.11, X1 - 0.11):
            base.box((x, Y1 - 0.12, (0.35 + ZT) / 2), (0.24, 0.24, ZT - 0.35), "wood_deep")
        base.bounds(X0, X1, Y1 - 0.26, Y1, ZT - 0.28, ZT, "wood_deep")
        # warm back wall glow + two shelves of white and indigo bowls and vases
        lit.box((CX, Y0 + 0.25, 1.95), (X1 - X0 - 0.5, 0.04, 1.75), "lit")
        for z in (1.3, 2.2):
            base.bounds(X0 + 0.25, X1 - 0.25, Y0 + 0.22, Y0 + 0.62, z - 0.07, z, "wood_deep")
        for row, z in enumerate((1.3, 2.2)):
            for k in range(4):
                x = X0 + 0.75 + k * 0.78
                m = ("plaster", "indigo")[(k + row) % 2]
                if (k + row) % 2 == 0:      # bowl
                    base.cyl((x, Y0 + 0.42, z), 0.13, 0.17, m, sides=6, r2=0.27)
                else:                       # vase (one tapering frustum)
                    base.cyl((x, Y0 + 0.42, z), 0.21, 0.55, m, sides=5, r2=0.08)
        # the counter with a big indigo jar and a stack of white bowls
        base.bounds(X0 + 0.25, X1 - 0.25, Y1 - 0.62, Y1 - 0.22, 0.35, 1.15, "wood_natural")
        base.bounds(X0 + 0.18, X1 - 0.18, Y1 - 0.68, Y1 - 0.16, 1.15, 1.25, "wood_deep")
        base.cyl((X0 + 0.75, Y1 - 0.42, 1.25), 0.3, 0.55, "indigo", sides=6, r2=0.16)
        for k in range(2):
            base.cyl((X0 + 1.55, Y1 - 0.42, 1.25 + 0.15 * k), 0.14, 0.15, "plaster", sides=6, r2=0.28)
        base.cyl((X1 - 0.75, Y1 - 0.42, 1.25), 0.11, 0.42, "plaster", sides=5, r2=0.17)
        V1.noren(base, body, 0.0, ZT - 0.28, X1 - X0 - 0.6, n=4, h=0.5)
        # short tiled roof
        V1.curved_gable(base, CX, (Y0 + Y1) / 2, X1 - X0, Y1 - Y0, ZT, 1.75, over=0.7, ext=0.38,
                        fill="plaster", z_wall=ZT)
        V1.paper_lantern(base, lit, X0 + 0.1, Y1 + 0.45, ZT - 0.06, drop=0.12, r=0.2, h=0.4)
        # low display bench at the street: white and indigo bowls (the shop faces the street)
        base.bounds(-2.7, -0.3, 1.45, 1.95, G, G + 0.42, "wood_natural")
        base.bounds(-2.75, -0.25, 1.4, 2.0, G + 0.42, G + 0.5, "wood_deep")
        for k, (m, kind) in enumerate((("indigo", 0), ("plaster", 1), ("indigo", 1), ("plaster", 0))):
            x = -2.35 + 0.6 * k
            if kind:
                base.cyl((x, 1.7, G + 0.5), 0.12, 0.17, m, sides=6, r2=0.26)
            else:
                base.cyl((x, 1.7, G + 0.5), 0.22, 0.55, m, sides=5, r2=0.08)
        # signboard (kanban) on a post: a white vase on an indigo board, no letters
        SPX, SPY = -2.9, 2.95
        base.box((SPX, SPY, G + 1.25), (0.16, 0.16, 2.5), "wood_deep")
        base.bounds(SPX - 0.5, SPX + 0.5, SPY + 0.08, SPY + 0.14, G + 1.25, G + 2.75, "indigo")
        vase = [(-0.1, 0.55), (-0.1, 0.42), (-0.3, 0.18), (-0.32, -0.08), (-0.2, -0.5), (0.2, -0.5), (0.32, -0.08),
                (0.3, 0.18), (0.1, 0.42), (0.1, 0.55)]
        tri_poly(base, vase, (SPX, SPY + 0.16, G + 2.0), 0.05, "plaster")
        # the domed kiln at the side, glowing mouth to the street, little chimney
        KX, KY = 2.25, -0.75
        base.cyl((KX, KY, G), 1.0, 0.62, "lantern_stone_dk", sides=8)
        base.ico((KX, KY, G + 0.62), 0.98, "brick", sub=1, scale_=(1, 1, 0.82))
        base.box((KX, KY + 0.82, G + 0.45), (0.62, 0.3, 0.58), "wood_deep")
        lit.box((KX, KY + 0.96, G + 0.43), (0.46, 0.06, 0.42), "lit")
        base.cyl((KX + 0.25, KY - 0.55, G + 0.9), 0.17, 1.7, "brick", sides=5, r2=0.14)
        # ---------------- stage 2: a stack of big jars, the potter's wheel with clay, moss and a pine pot
        for (x, y, r, h, m) in ((2.5, 1.65, 0.3, 0.55, "indigo"), (2.95, 1.2, 0.26, 0.48, "plaster"),
                                (2.95, 2.1, 0.24, 0.42, "wood_natural")):
            ex.cyl((x, y, G), r * 0.8, h + 0.12, m, sides=6, r2=r * 0.55)
        ex.cyl((0.75, 2.45, G), 0.14, 0.42, "wood_deep", sides=5)
        ex.cyl((0.75, 2.45, G + 0.42), 0.42, 0.08, "wood_natural", sides=8)
        ex.cyl((0.75, 2.45, G + 0.5), 0.2, 0.26, "brick", sides=6, r2=0.13)
        V1.moss_mound(ex, -1.2, 3.05, 0.3)
        ex.cyl((-3.0, -2.95, G), 0.25, 0.32, "lantern_stone_dk", sides=6)
        ex.ico((-3.0, -2.95, G + 0.6), 0.36, "pine", sub=1, scale_=(1.2, 1, 0.7), under="leaf_dark")
        # ---------------- stage 3: the potter at the wheel
        K.resident(res, (0.75, 1.85, G), shirt="indigo", apron="plaster", s=0.62, detail=False, wave=False)

    # ============================================================== Common Park: Rock Garden
    def b_rock_garden(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="moss")
        # the raked white gravel square, its rake lines and one ring around the big rock
        GX0, GX1, GY0, GY1 = -2.25, 2.0, -2.0, 1.75
        base.bounds(GX0, GX1, GY0, GY1, G - 0.02, G + 0.04, "gravel")
        for i in range(6):
            y = GY0 + 0.32 + i * 0.62
            base.bounds(GX0 + 0.12, GX1 - 0.12, y - 0.05, y + 0.05, G + 0.04, G + 0.065, "plaster")
        RX, RY = -0.9, 0.05
        base.cyl((RX, RY, G + 0.04), 1.05, 0.035, "plaster", sides=10)
        base.cyl((RX, RY, G + 0.04), 0.88, 0.045, "gravel", sides=10)
        # three mossy rocks (one big, two small)
        for (x, y, r, sc_) in ((RX, RY, 0.72, (1.1, 0.9, 0.8)), (1.05, -0.95, 0.5, (1.2, 1.0, 0.8)),
                              (1.25, 0.85, 0.36, (1.0, 1.1, 0.75))):
            zc = r * sc_[2] + 0.01                     # sits on the plate (nothing below ground)
            base.ico((x, y, zc), r, "lantern_stone_dk", sub=1, scale_=sc_)
            base.ico((x - 0.1 * r, y + 0.1 * r, zc + r * 0.62 * sc_[2]), r * 0.62, "moss", sub=1,
                     scale_=(1.1, 1.0, 0.45), under="pine")
        # low tiled walls on two sides (back and left), plaster on a stone footing, tile cap + dark ridge
        def tiled_wall(x0, x1, y0, y1, along_x):
            base.bounds(x0, x1, y0, y1, G - 0.02, G + 0.3, "lantern_stone_dk")
            base.bounds(x0 + 0.03, x1 - 0.03, y0 + 0.03, y1 - 0.03, G + 0.3, 1.45, "plaster")
            prof = [(-0.42, 1.38), (0.42, 1.38), (0.12, 1.72), (-0.12, 1.72)]
            if along_x:
                c = (y0 + y1) / 2
                base.prism_x([(c + a, z) for a, z in prof], x0 - 0.12, x1 + 0.12, "tile_slate")
                base.bounds(x0 - 0.14, x1 + 0.14, c - 0.13, c + 0.13, 1.7, 1.84, "tile_dark")
            else:
                c = (x0 + x1) / 2
                base.prism_y([(c + a, z) for a, z in prof], y0 - 0.12, y1 + 0.12, "tile_slate")
                base.bounds(c - 0.13, c + 0.13, y0 - 0.14, y1 + 0.14, 1.7, 1.84, "tile_dark")
        tiled_wall(-3.3, 3.3, -3.32, -3.0, True)
        tiled_wall(-3.32, -3.0, -2.85, 1.6, False)
        # the one cloud pine (the height), back right
        cloud_pine(base, [(2.55, -2.25, G), (2.2, -2.0, 1.8), (2.6, -1.85, 3.6), (2.3, -2.05, 5.0)],
                   [(1.7, -1.75, 2.35, 0.85), (2.6, -2.3, 3.5, 0.72), (1.95, -1.7, 4.45, 0.66),
                    (2.4, -2.1, 5.35, 0.55)],
                   branches=[((2.25, -1.98, 2.0), (1.75, -1.75, 2.3))], r0=0.2)
        # azalea and a low clipped shrub on the moss
        base.ico((2.85, 2.6, G + 0.3), 0.48, "blossom", sub=1, scale_=(1.1, 1.0, 0.7), under="blossom_deep")
        base.ico((-2.45, -2.4, G + 0.25), 0.42, "hedge", sub=1, scale_=(1.2, 1.0, 0.65), under="leaf_dark")
        # stone lantern by the gravel (light)
        V1.stone_lantern(base, lit, -2.6, 2.6, s=1.0)
        # ---------------- stage 2: stepping stones from the street, three moss mounds
        K.stepping_stones(ex, [(0.15, 3.05, 8), (-0.25, 2.35, -10), (0.05, 1.95, 4)], G + 0.02, size=(0.62, 0.48),
                          mat="lantern_stone")
        V1.moss_mound(ex, 2.85, 0.0, 0.42)
        V1.moss_mound(ex, -1.6, 2.6, 0.36)
        V1.moss_mound(ex, 1.8, 2.75, 0.3)
        # ---------------- stage 3: the gardener with a rake (straw hat)
        P = Vector((1.25, 2.25, G))
        K.resident(res, P, R=rot_xyz(z=200), shirt="indigo", hat="wood_natural", s=0.62, detail=False, wave=False)
        V1.beam(res, P + Vector((0.3, -0.1, 0.6)), P + Vector((0.15, -1.15, 0.03)), 0.05, 0.05, "wood_natural")
        res.box(P + Vector((0.15, -1.18, 0.07)), (0.55, 0.08, 0.1), "wood_deep")

    # ============================================================== Rare Shop: Umbrella Shop
    def b_umbrella_shop(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="gravel")
        X0, X1, Y0, Y1 = -2.4, 2.4, -2.5, 0.75
        body = (X0, X1, Y0, Y1)
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G - 0.02, 0.35, "lantern_stone_dk")
        base.bounds(X0, X1, Y0, Y1, 0.35, 3.1, "wood_natural")
        V1.posts(base, body, 0.35, 3.1, mat="wood_deep", t=0.26, extra_x=(0.75,))
        R, at, dist, C = V1.fac(body, "front")
        # shopfront: wide glowing display window (left) and the door with an indigo curtain (right)
        base.fbox(at(-0.85, 0.02, 1.7), (2.75, 0.08, 2.3), "wood_deep", R)
        lit.box(at(-0.85, 0.07, 1.7), (2.5, 0.04, 2.05), "lit", R)
        for u in (-1.5, -0.2):
            base.box(at(u, 0.11, 1.7), (0.08, 0.05, 2.05), "wood_deep", R)
        base.fbox(at(1.55, 0.02, 1.4), (1.05, 0.08, 2.1), "wood_deep", R)
        lit.box(at(1.55, 0.07, 1.35), (0.85, 0.04, 1.95), "lit", R)
        V1.noren(base, body, 1.55, 2.6, 1.0, n=3, h=0.8)
        V1.win(base, lit, body, "left", 0.0, 1.8, 1.9, 1.1, cols=4, rows=2)
        # closed parasols leaning in the window (vermilion / indigo / cream sticks)
        for k, m in enumerate(("vermilion", "indigo", "plaster", "vermilion")):
            base.cyl(at(-1.85 + 0.6 * k + (0.3 if k > 1 else 0), 0.16, 0.65), 0.12, 1.25, m, sides=4, r2=0.04,
                     R=R @ rot_xyz(y=8 - 5 * k))
        K.shed_roof(base, X0 - 0.25, X1 + 0.25, Y1 - 0.3, Y1 + 1.0, 3.0, 3.5, low="front", t=0.14,
                    roof="tile_slate", trim="plaster", soffit="wood_deep")
        V1.paper_lantern(base, lit, 2.2, Y1 + 0.75, 3.02, drop=0.1, r=0.21, h=0.44)
        # upper storey: plaster with dark posts, a small window between the hung parasols, curved gable roof
        U = (X0 + 0.1, X1 - 0.1, Y0 + 0.1, Y1 - 0.3)
        base.bounds(U[0], U[1], U[2], U[3], 3.1, 5.6, "plaster")
        V1.posts(base, U, 3.1, 5.6, mat="wood_deep", t=0.18)
        base.bounds(U[0] - 0.05, U[1] + 0.05, U[2] - 0.05, U[3] + 0.05, 5.4, 5.6, "wood_deep")
        V1.win(base, lit, U, "front", 0.0, 4.45, 0.95, 0.85, cols=2, rows=2)
        V1.win(base, lit, U, "left", 0.0, 4.45, 1.5, 0.85, cols=3, rows=2)
        V1.curved_gable(base, 0, (U[2] + U[3]) / 2, U[1] - U[0], U[3] - U[2], 5.5, 2.95, over=0.55, ext=0.4,
                        axis="x", fill="plaster", z_wall=5.6)
        # the drying rail in front of the upper storey: two open parasols hung facing the street
        YR = U[3] + 0.5
        for x in (-2.05, 2.05):
            V1.beam(base, (x, U[3], 5.15), (x, YR + 0.05, 5.15), 0.1, 0.1, "wood_deep")
        base.bounds(-2.15, 2.15, YR - 0.05, YR + 0.05, 5.1, 5.2, "wood_deep")
        for x, m, und in ((-1.25, "plaster", "wood_natural"), (1.25, "indigo", "tile_dark")):
            base.box((x, YR, 5.05), (0.04, 0.04, 0.16), "wood_deep")
            parasol(base, (x, YR - 0.05, 4.4), 0.6, m, R=rot_xyz(x=-90), under=und,
                    ring=("vermilion" if m == "plaster" else "plaster"), handle=False)
        # the street rack: two open parasols fanned on a low wooden stand (vermilion, indigo)
        base.bounds(-3.2, -1.3, 2.5, 2.8, G, G + 0.35, "wood_deep")
        for (x, y, m, und, rz) in ((-2.8, 2.65, "vermilion", "vermilion_dark", 25),
                                   (-1.75, 2.7, "indigo", "tile_dark", -20)):
            parasol(base, (x, y + 0.4, G + 1.55), 0.66, m, R=rot_xyz(z=rz) @ rot_xyz(x=-45), under=und)
        # bracket sign at the upper corner: a cream disc with a small vermilion parasol, no letters
        V1.beam(base, (X0 + 0.05, Y1 - 0.35, 5.05), (X0 + 0.05, Y1 + 0.75, 5.05), 0.1, 0.1, "wood_deep")
        base.cyl((X0 + 0.05, Y1 + 0.5, 4.45), 0.5, 0.1, "plaster", sides=8, R=rot_xyz(y=90))
        base.box((X0 + 0.05, Y1 + 0.5, 4.98), (0.04, 0.04, 0.12), "wood_deep")
        parasol(base, (X0 - 0.02, Y1 + 0.5, 4.45), 0.36, "vermilion", R=rot_xyz(y=-90), under="vermilion_dark",
                handle=False)
        # ---------------- stage 2: two parasols drying on the pent roof, a potted pine
        for (x, m, und, ring) in ((-0.2, "vermilion", "vermilion_dark", "plaster"),
                                  (1.85, "plaster", "wood_natural", "indigo")):
            parasol(ex, (x, Y1 + 0.75, 3.36), 0.55, m, R=rot_xyz(z=12) @ rot_xyz(x=-25), under=und, ring=ring,
                    handle=False)
        ex.cyl((2.9, 2.3, G), 0.26, 0.36, "lantern_stone_dk", sides=6)
        ex.ico((2.9, 2.3, G + 0.65), 0.38, "pine", sub=1, scale_=(1.2, 1, 0.7), under="leaf_dark")
        # ---------------- stage 3: the shopkeeper at the door
        K.resident(res, (0.6, Y1 + 1.55, G), shirt="indigo", apron="plaster", s=0.62, detail=False)

    # ============================================================== Rare Park: Wisteria Arbor (round 2 rework)
    def b_wisteria_arbor(S):
        """R2 rework (director ruling): a LOW flat trellis (~4.5) with hanging blossom curtains; the height is a tall
        cloud pine, not a violet crown."""
        base, lit, ex, res = S.std()
        K.lot(base, mat="moss")
        # gravel walk under the trellis with stepping stones
        base.bounds(-2.3, -0.9, -3.3, 3.45, G - 0.02, G + 0.03, "gravel")
        for i, y in enumerate((2.75, 1.55, 0.35, -0.85, -2.05)):
            base.box((-1.6 + 0.14 * (1 if i % 2 else -1), y, G + 0.06), (0.72, 0.52, 0.08), "lantern_stone",
                     rot_xyz(z=8 * (1 if i % 2 else -1)))
        # the flat trellis (fujidana): eight posts, two long beams, seven cross beams on top (top at 4.5)
        XL, XR, PZ = -3.0, -0.2, 4.1
        for x in (XL, XR):
            for y in (-2.9, -0.95, 1.0, 2.8):
                base.box((x, y, (G + PZ) / 2), (0.26, 0.26, PZ - G), "wood_deep")
            base.bounds(x - 0.14, x + 0.14, -3.25, 3.2, PZ, PZ + 0.22, "wood_natural")
        for i in range(7):
            y = -3.05 + i * 1.0
            base.bounds(XL - 0.4, XR + 0.4, y - 0.08, y + 0.08, PZ + 0.22, PZ + 0.38, "wood_natural")
        # flat blossom laid in the frame between the cross beams (thin, so the timber grid still shows)
        clumps = ((-2.5, -2.55, 1.3, 0.95, 8), (-0.75, -2.3, 1.2, 1.1, -10), (-1.6, -1.2, 1.6, 1.0, 5),
                  (-2.45, 0.1, 1.2, 1.25, -6), (-0.7, 0.35, 1.25, 1.0, 9), (-1.65, 1.45, 1.5, 1.05, -4),
                  (-2.5, 2.55, 1.2, 1.0, 7), (-0.8, 2.45, 1.3, 1.15, -8))
        for k, (x, y, w, d, rz) in enumerate(clumps):
            base.box((x, y, PZ + 0.2 + 0.05 * (k % 2)), (w, d, 0.3), ("wisteria", "flower_lilac", "wisteria_dark")[k % 3],
                     rot_xyz(z=rz))
        # blossom curtains dripping down both long sides and the street end (the arbor read)
        k = 0
        for x, ox in ((XL, -0.3), (XR, 0.3)):
            for y in (-2.75, -2.15, -1.5, -0.8, -0.15, 0.5, 1.2, 1.85, 2.5, 3.05):
                L = 1.35 + 0.45 * ((k * 7) % 3)
                base.cone((x + ox, y, PZ + 0.12), 0.25, L, ("wisteria", "flower_lilac", "wisteria_dark")[k % 3],
                          sides=4, R=rot_xyz(x=180), rot=45)
                k += 1
        for x in (-2.55, -1.95, -1.25, -0.65):
            base.cone((x, 3.25, PZ + 0.12), 0.24, 1.0 + 0.5 * (k % 2), ("flower_lilac", "wisteria")[k % 2], sides=4,
                      R=rot_xyz(x=180), rot=45)
            k += 1
        # a bench under the trellis
        base.bounds(-2.85, -2.4, -0.65, 0.65, G + 0.38, G + 0.46, "wood_natural")
        for y in (-0.5, 0.5):
            base.bounds(-2.8, -2.45, y - 0.06, y + 0.06, G, G + 0.38, "wood_deep")
        # the tall cloud pine (the height), back right
        cloud_pine(base, [(2.0, -2.2, G), (1.55, -1.85, 2.6), (2.25, -1.55, 5.0), (1.8, -1.8, 7.0),
                          (2.0, -1.7, 8.2)],
                   [(1.0, -1.7, 3.1, 0.95), (2.55, -2.25, 4.3, 0.82), (1.4, -1.25, 5.55, 0.8),
                    (2.5, -1.75, 6.75, 0.7), (1.75, -1.85, 7.75, 0.62), (2.05, -1.7, 8.5, 0.48)],
                   branches=[((1.65, -1.88, 2.7), (1.1, -1.7, 3.0)), ((2.1, -1.65, 4.4), (2.5, -2.2, 4.25)),
                             ((2.15, -1.6, 5.3), (1.5, -1.3, 5.5))], r0=0.24)
        # the open moss garden: a small pond, two stone lanterns, moss, a rock, an azalea and irises
        V1.pond(base, 1.85, 1.75, 1.05, 0.8, sides=8)
        V1.stone_lantern(base, lit, 0.55, 2.95, s=0.95)
        V1.stone_lantern(base, lit, 3.05, -0.05, s=1.0)
        V1.moss_mound(base, 3.0, 2.95, 0.42)
        V1.moss_mound(base, 0.55, -0.6, 0.38)
        base.ico((0.75, 0.85, G + 0.1), 0.36, "lantern_stone_dk", sub=1, scale_=(1.3, 1.0, 0.6))
        base.ico((3.05, -3.0, G + 0.3), 0.45, "blossom", sub=1, scale_=(1.1, 1.0, 0.75), under="blossom_deep")
        for (x, y) in ((1.0, 2.15), (2.9, 1.25), (1.2, 1.15)):
            base.cone((x, y, G), 0.2, 0.5, "wisteria_dark", sides=4, rot=45)
        # ---------------- stage 2: shorter clusters between the curtains, stone water basin with a bamboo spout
        k = 0
        for x, ox in ((XL, -0.12), (XR, 0.12)):
            for y in (-2.45, -1.15, 0.15, 1.5, 2.75):
                ex.cone((x + ox, y, PZ + 0.1), 0.2, 0.9 + 0.3 * (k % 2), ("flower_lilac", "wisteria")[k % 2], sides=4,
                        R=rot_xyz(x=180), rot=45)
                k += 1
        ex.cyl((0.6, -1.85, G), 0.42, 0.42, "lantern_stone", sides=6, r2=0.36)
        ex.cyl((0.6, -1.85, G + 0.35), 0.29, 0.09, "water", sides=6)
        ex.box((1.2, -1.85, G + 0.42), (0.09, 0.09, 0.84), "bamboo_dark")
        V1.beam(ex, (1.23, -1.85, G + 0.78), (0.75, -1.85, G + 0.58), 0.08, 0.08, "bamboo")
        # ---------------- stage 3: a visitor on the walk
        K.resident(res, (-1.6, 1.95, G + 0.04), shirt="indigo", s=0.62, detail=False)

    BUILD_FN = {"jp_pottery_stall": b_pottery_stall, "jp_rock_garden": b_rock_garden,
                "jp_umbrella_shop": b_umbrella_shop, "jp_wisteria_arbor": b_wisteria_arbor}

    # -------------------------------------------------------------- build / stats
    def ref_spec(bid):
        return next(b for b in V1.BUILDINGS if b[0] == bid)

    def build(with_refs=True):
        specs = [b for b in NEW_BUILDINGS if b[0] in BUILD_FN]
        fns = dict(BUILD_FN)
        allspecs = list(specs)
        if with_refs:
            for bid in SHEET_REFS:
                allspecs.append(ref_spec(bid))
                fns[bid] = V1.BUILD_FN[bid]
        sc, info = K.build_buildings("hac_japanese_v2", allspecs, fns, palette_path=K.PALETTE_PATH)
        return sc, info, specs


    def fix_inside_out(info, tag):
        """flip closed mesh islands that bmesh's normal recalculation left inside-out (negative signed volume). This
        happens to some curved roof shells depending on where they stand, and to thin concave star slabs; renders do
        not show it (no backface culling) but Roblox draws back faces as holes. check() re-asserts it on the OBJ."""
        flipped = []
        for bid, objs in info.items():
            for ob, meta in objs:
                bm = bmesh.new()
                bm.from_mesh(ob.data)
                seen = set()
                for f0 in bm.faces:
                    if f0 in seen:
                        continue
                    isl, stack = {f0}, [f0]
                    while stack:
                        f = stack.pop()
                        for e in f.edges:
                            for g in e.link_faces:
                                if g not in isl:
                                    isl.add(g)
                                    stack.append(g)
                    seen |= isl
                    if any(len(e.link_faces) != 2 for f in isl for e in f.edges):
                        continue
                    vol = 0.0
                    for f in isl:
                        p0 = f.verts[0].co
                        for k in range(1, len(f.verts) - 1):
                            vol += p0.dot(f.verts[k].co.cross(f.verts[k + 1].co)) / 6.0
                    if vol < -1e-6:
                        bmesh.ops.reverse_faces(bm, faces=list(isl))
                        flipped.append((ob.name, len(isl), round(vol, 4)))
                if flipped and flipped[-1][0] == ob.name:
                    bm.to_mesh(ob.data)
                    ob.data.update()
                bm.free()
        for row in flipped:
            print("[%s] fixed an inside-out island: %s (%d faces, volume %.4f)" % ((tag,) + row))
        return flipped

    def stats(info, specs):
        st, ok = K.building_stats(info, specs, tag="japanese_v2")
        for bid, name, fam, rar, sig, hmax in specs:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["inBand"] = lo <= h <= hi
            st[bid]["underCeiling"] = st[bid]["tris"] <= CEILING[rar]
            ok = ok and st[bid]["inBand"] and st[bid]["underCeiling"]
            print("[japanese_v2] %-18s %-7s tris %4d (ceiling %d, theme avg %.0f) height %.2f band %.1f-%.1f %s"
                  % (bid, rar, st[bid]["tris"], CEILING[rar], THEME_AVG[rar], h, lo, hi,
                     "OK" if st[bid]["inBand"] and st[bid]["underCeiling"] else "FAIL"))
        return st, ok


# ================================================================== palettes, convert, check (Blender AND plain Python)
def write_palettes():
    """v2 palette = the v1 palette + the appended columns (written by the kit build); the snowy copy repaints exactly the
    shipped set's roof columns (check() compares both with the shipped v1 files column by column)."""
    K.write_palette(K.PALETTE_PATH)
    w, h, rows = SP.read_png(K.PALETTE_PATH)
    for name, hexv in SNOW_COLS.items():
        c = K.PIDX[name]
        rgb = SP.hex_rgb(hexv)
        for r in rows:
            for x in range(c * SP.COLW, (c + 1) * SP.COLW):
                r[3 * x:3 * x + 3] = rgb
    with open(os.path.join(EXPORT, SNOW_FILE), "wb") as fh:
        fh.write(SP.encode_png(w, h, rows))


def snow_cover(obj_path):
    """tools/snow_palettes.py --report rule on one OBJ: (cover of the roof-like area, sq studs of wall turning white)"""
    roof = cover = wall = 0.0
    for mat, ar, ny, cy, _ in SP.obj_faces(obj_path):
        if ny > 0.25 and cy > 2.2:
            roof += ar
            cover += ar if mat in SNOW_COLS else 0
        elif abs(ny) <= 0.25 and mat in SNOW_COLS:
            wall += ar
    frac = cover / roof if roof else 0.0
    return frac, wall, (roof > 0 and frac >= SP.COVER_MIN and wall <= SP.WALL_MAX)


def convert():
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note=THEME)
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = THEME
    m["set"] = SET
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py + hac_japanese_v1.py (read-only)")
    m["copy"] = ("art/export/%s/rbxmesh/*.mesh + art/export/%s/%s + %s into <Studio content>/HAC/%s/ (one flat folder)"
                 % (SET, SET, PALETTE_FILE, SNOW_FILE, SET))
    m["order"] = [b[0] for b in NEW_BUILDINGS if b[0] in m["buildings"]]
    m["heightBands"] = BANDS
    m["snow"] = {"palette": MESH_PREFIX + SNOW_FILE, "roofColumns": sorted(SNOW_COLS), "eligible": []}
    for bid, b in m["buildings"].items():
        b["subset"] = THEME
        b["class"] = {"Shop": "Shop", "Green": "Park", "Home": "Home"}[b["family"]]
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
        frac, wall, ok = snow_cover(os.path.join(EXPORT, "obj", bid + ".obj"))
        b["snowCover"] = round(frac, 3)
        if ok:
            m["snow"]["eligible"].append(bid)
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_japanese_v2.py from art/export/japanese_v2/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    return m


def inverted_islands(obj_path):
    """closed mesh islands of an OBJ whose faces point inwards (negative signed volume). bmesh's normal recalculation
    can flip a whole curved roof shell depending on where it stands (found in round 2: the Pottery Stall roof); the
    renders do not show it (no backface culling) but Roblox would draw that roof from inside only."""
    verts, faces, mat = [], [], None
    with open(obj_path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("v "):
                verts.append(tuple(float(t) for t in line.split()[1:4]))
            elif line.startswith("usemtl "):
                mat = line.split()[1].split(".")[0]
            elif line.startswith("f "):
                faces.append(([int(t.split("/")[0]) - 1 for t in line.split()[1:]], mat))
    parent = list(range(len(verts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for idx, _ in faces:
        for j in idx[1:]:
            a, b = find(idx[0]), find(j)
            if a != b:
                parent[a] = b
    isl = {}
    for idx, m in faces:
        isl.setdefault(find(idx[0]), []).append((idx, m))
    bad = []
    for fs in isl.values():
        edges = {}
        vol = 0.0
        for idx, m in fs:
            for k in range(len(idx)):
                e = (idx[k], idx[(k + 1) % len(idx)])
                edges[e] = edges.get(e, 0) + 1
            p0 = verts[idx[0]]
            for k in range(1, len(idx) - 1):
                p1, p2 = verts[idx[k]], verts[idx[k + 1]]
                vol += (p0[0] * (p1[1] * p2[2] - p1[2] * p2[1]) - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0])
                        + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0])) / 6.0
        closed = all(edges.get((b, a), 0) == n for (a, b), n in edges.items())
        if closed and vol < -1e-6:
            bad.append((sorted({m for _, m in fs}), round(vol, 4)))
    return bad


def check():
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and m["mesh_id_prefix"] == MESH_PREFIX, "manifest format / prefix"
    specs = {b[0]: b for b in NEW_BUILDINGS}
    assert set(m["buildings"]) <= set(specs), "only new jp_* ids"
    v1 = json.load(open(os.path.join(V1_EXPORT, MANIFEST), encoding="utf-8"))
    assert not set(m["buildings"]) & set(v1["buildings"]), "a v2 id collides with a shipped v1 id"
    for bid, b in m["buildings"].items():
        _, name, fam, rar, sig, hmax = specs[bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig, bid
        assert BANDS[rar][0] - 1e-3 <= hi[1] <= BANDS[rar][1] + 1e-3 and lo[1] >= -1e-3, (bid, "height band", hi[1])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        groups = sorted(o["group"] for o in b["objects"].values())
        assert groups == sorted(["Base", "stage1_lights", "stage2_extras", "stage3_resident"]), (bid, groups)
        assert b["tris"] <= CEILING[rar], (bid, "over the theme ceiling", b["tris"], CEILING[rar])
        bad = inverted_islands(os.path.join(EXPORT, "obj", bid + ".obj"))
        assert not bad, (bid, "inside-out mesh islands (colours, volume)", bad)
        print("  %-18s %-7s tris %4d / ceiling %d  height %5.2f  footprint %.2f x %.2f  snow cover %.0f%%"
              % (bid, rar, b["tris"], CEILING[rar], hi[1], hi[0] - lo[0], hi[2] - lo[2], 100 * b["snowCover"]))
    # the shipped 61 columns are pixel-identical to v1 (plain and snowy); the appended ones are the v2 colours
    for f in (PALETTE_FILE, SNOW_FILE):
        w2, h2, r2 = SP.read_png(os.path.join(EXPORT, f))
        w1, h1, r1 = SP.read_png(os.path.join(V1_EXPORT, f))
        assert (w2, h2) == (w1, h1)
        n1 = V1_COLS * SP.COLW * 3
        assert all(a[:n1] == b[:n1] for a, b in zip(r2, r1)), (f, "a shipped column changed")
        for k, (name, hx, _) in enumerate(V2_COLOURS):
            x = (V1_COLS + k) * SP.COLW + 3
            assert bytes(r2[0][3 * x:3 * x + 3]) == SP.hex_rgb(hx), (f, name)
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/JapaneseManifestV2.luau out of sync with manifest.json"
    print("[japanese_v2] check OK: %d meshes, palettes = v1 + appended columns (plain + snow), manifest + Luau in sync" % n)
    return n


# ================================================================== evidence renders (Blender)
if IN_BLENDER:
    SNOW_GROUND = (0.80, 0.85, 0.92)

    def snow_scene(name, res, night=False):
        sc = K.new_render_scene(name, res, night=night)
        for fl in sc.collection.objects:
            if fl.type == "MESH" and fl.name.startswith(name + "_floor"):
                fl.data.materials[0] = K.flat_material("bd_snow_ground", SNOW_GROUND)
        return sc

    def cell_outline(sc, x, y, rz=0.0, half=4.0, w=0.1):
        """the one 8-stud cell the building stands on, as a dark line on the snow"""
        vs, fs = [], []
        for (ax, ay, bx, by) in ((-half, -half, half, -half + w), (-half, half - w, half, half),
                                 (-half, -half, -half + w, half), (half - w, -half, half, half)):
            i = len(vs)
            vs += [(ax, ay, 0.012), (bx, ay, 0.012), (bx, by, 0.012), (ax, by, 0.012)]
            fs.append((i, i + 1, i + 2, i + 3))
        me = bpy.data.meshes.new("cell")
        me.from_pydata(vs, [], fs)
        me.materials.append(K.flat_material("bd_cell", (0.10, 0.13, 0.22), emit=True))
        ob = bpy.data.objects.new("cell", me)
        ob.location = (x, y, 0)
        ob.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(ob)

    _SNOW_MATS = {}

    def snow_materials():
        if not _SNOW_MATS:
            img = bpy.data.images.load(os.path.join(EXPORT, SNOW_FILE), check_existing=True)
            for name, hx, emis in K.PALETTE:
                m = bpy.data.materials.new("snow_" + name)
                m.use_nodes = True
                nt = m.node_tree
                nt.nodes.clear()
                out = nt.nodes.new("ShaderNodeOutputMaterial")
                bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = img
                tex.interpolation = "Closest"
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
                bsdf.inputs["Roughness"].default_value = 0.75
                nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
                _SNOW_MATS[name] = m
        return _SNOW_MATS

    def place(sc, bid, x, y, rz, include=None, snowy=False):
        emp = K.place_copy(sc, bid, x, y, rz, include)
        if snowy:
            mats = snow_materials()
            for c in emp.children:
                if c.get("hac_group") == "Base":
                    c.data = c.data.copy()
                    for i, mt in enumerate(c.data.materials):
                        c.data.materials[i] = mats[mt.name.split(".")[0]]
        return emp

    def cam_label(sc, cam, text, size=0.32, light=False, lens=50):
        k = 50.0 / lens                                   # keep the label in the same screen corner for any lens
        cu = bpy.data.curves.new("plabel", "FONT")
        cu.body = text
        cu.size = size * k
        ob = bpy.data.objects.new("plabel", cu)
        ob.data.materials.append(K.flat_material("bd_label_light" if light else "bd_label",
                                                 (0.9, 0.92, 1.0) if light else (0.08, 0.1, 0.18), emit=True))
        ob.parent = cam
        ob.location = (-3.45 * k, 2.3 * k, -10.0)
        ob.visible_shadow = False
        sc.collection.objects.link(ob)

    def game_view(bid, path, h, include=None, night=False, snowy=False, text="", lens=50):
        """the themes' game camera (about 45 studs, high three-quarter from the front-left), snowy ground, cell line;
        lens 50 = the round-1 framing, a longer lens = the same camera position, cropped tighter"""
        sc = snow_scene("bd_view", (900, 720), night=night)
        cell_outline(sc, 0, 0)
        place(sc, bid, 0, 0, 0, include, snowy)
        cam = K.persp_camera(sc, (0, 0, h * 0.42), 45.0, 40.0, -30.0, lens=lens)
        cam_label(sc, cam, text, light=night, lens=lens)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def save_np(arr, path):
        out = bpy.data.images.new("np_tmp", arr.shape[1], arr.shape[0], alpha=False)
        out.pixels.foreach_set(arr.ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return path

    def stitch(paths, out_path, cols=None):
        import numpy as np
        arrs = []
        for p in paths:
            img = bpy.data.images.load(p, check_existing=False)
            a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(a)
            arrs.append(a.reshape(img.size[1], img.size[0], 4))
            bpy.data.images.remove(img)
        cols = cols or len(arrs)
        rows = [np.concatenate(arrs[i:i + cols], axis=1) for i in range(0, len(arrs), cols)]
        full = np.concatenate(list(reversed(rows)), axis=0)   # image rows are bottom-up
        save_np(full, out_path)
        for p in paths:
            os.remove(p)
        return out_path

    R2 = "BD_r2_"
    STRIP_LENS = 95

    def strip(bid, h, snow_ok):
        """round 2: one strip per new building, game camera position with a tighter crop:
        1 star day | 3 stars day | 3 stars night (| 3 stars snowfall when the building takes snow)"""
        base = os.path.join(EVID, R2 + bid)
        tmp = [game_view(bid, base + "_t0.png", h, include={"Base", "stage1_lights"}, text="1 star, day",
                         lens=STRIP_LENS),
               game_view(bid, base + "_t1.png", h, text="3 stars, day", lens=STRIP_LENS),
               game_view(bid, base + "_t2.png", h, night=True, text="3 stars, night", lens=STRIP_LENS)]
        if snow_ok:
            tmp.append(game_view(bid, base + "_t3.png", h, snowy=True, text="3 stars, snowfall", lens=STRIP_LENS))
        return stitch(tmp, base + "_strip.png")

    def lineup_row(entries, path, new_ids, snowy_ids=(), night=False, title="", res=(3400, 1150), spacing=11.4):
        n = len(entries)
        sc = snow_scene("bd_lineup", res, night=night)
        xs = [i * spacing for i in range(n)]
        spec = {b[0]: b for b in list(V1_SPECS) + NEW_BUILDINGS}
        for i, bid in enumerate(entries):
            x = xs[n - 1 - i]                          # camera looks from +Y: image right = world -X
            cell_outline(sc, x, 0, 32.0)
            place(sc, bid, x, 0, 32.0, None, bid in snowy_ids)
            _, name, fam, rar, _, _ = spec[bid]
            cls = {"Shop": "Shop", "Green": "Park", "Home": "Home"}[fam]
            lb = K.label(sc, "%s%s\n%s %s" % ("NEW: " if bid in new_ids else "", name, rar, cls), x, 13.3, 24.0,
                         0.8, z=2.1)
            if night:                                  # light labels on the dark row
                lb.data.materials[0] = K.flat_material("bd_label_light", (0.9, 0.92, 1.0), emit=True)
        ortho = spacing * n + 1.5
        cam = K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 4.2, 24.0, ortho)
        if title:
            cu = bpy.data.curves.new("rowlabel", "FONT")
            cu.body = title
            cu.size = 1.5
            ob = bpy.data.objects.new("rowlabel", cu)
            ob.data.materials.append(K.flat_material("bd_label_light" if night else "bd_label",
                                                     (0.9, 0.92, 1.0) if night else (0.08, 0.1, 0.18), emit=True))
            ob.parent = cam
            ob.location = (-ortho / 2 + 1.0, ortho / 2 * res[1] / res[0] - 2.2, -10.0)
            ob.visible_shadow = False
            sc.collection.objects.link(ob)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def sheet(path, snow_ok):
        """round 2: the theme's four new buildings between four shipped ones; rows day / night / snowfall"""
        new_ids = [b[0] for b in NEW_BUILDINGS]
        entries = SHEET_REFS[:2] + new_ids + SHEET_REFS[2:]
        elig = set(SP.ELIGIBLE) | set(snow_ok)
        stem = os.path.splitext(path)[0]
        tmp = [lineup_row(entries, stem + "_d.png", new_ids, title="3 stars, day"),
               lineup_row(entries, stem + "_n.png", new_ids, night=True, title="3 stars, night"),
               lineup_row(entries, stem + "_s.png", new_ids, snowy_ids=elig,
                          title="3 stars, snowfall (snow palette on the buildings that take snow)")]
        return stitch(tmp, path, cols=1)

    def before_after(h):
        """the arbor before (round 1, cropped from its evidence picture) and after (round 2), same game camera"""
        out = os.path.join(EVID, R2 + "jp_wisteria_arbor_before_after.png")
        if not os.path.exists(R1_ARBOR_VIEWS):
            print("[japanese_v2] round-1 arbor picture not found, before/after skipped:", R1_ARBOR_VIEWS)
            return None
        import numpy as np
        img = bpy.data.images.load(R1_ARBOR_VIEWS, check_existing=False)
        W, H = img.size
        a = np.empty(W * H * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        bpy.data.images.remove(img)
        a = a.reshape(H, W, 4)
        before = save_np(np.ascontiguousarray(a[H // 2:, W // 2:, :]), os.path.join(EVID, R2 + "ba_before.png"))
        after = game_view("jp_wisteria_arbor", os.path.join(EVID, R2 + "ba_after.png"), h,
                          text="AFTER (round 2): 3 stars, day")
        return stitch([before, after], out)

    def renders(st, specs, snow_ok, ids=None):
        os.makedirs(EVID, exist_ok=True)
        out = {}
        for bid, *_ in specs:
            if ids and bid not in ids:
                continue
            out[bid] = strip(bid, st[bid]["height"], bid in snow_ok)
        if not ids:
            out["sheet"] = sheet(os.path.join(EVID, R2 + "sheet_japanese.png"), snow_ok)
            out["before_after"] = before_after(st["jp_wisteria_arbor"]["height"])
        return out

    def main(mode, ids=None):
        sc, info, specs = build(with_refs=(mode in ("renders", "all")))
        fix_inside_out({b[0]: info[b[0]] for b in specs}, "japanese_v2")
        st, ok = stats(info, specs)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "objects")}
                                      for b, *_ in specs}}
        if mode == "stats":
            return result
        snow_ok = set()
        if mode == "all":
            assert ok, "a building is over budget / ceiling / envelope"
            K.export_set(sc, specs, info, EXPORT, BUILD_JSON, "art/blender/hac_japanese_v2.py")
            write_palettes()
            m = convert()
            check()
            snow_ok = set(m["snow"]["eligible"])
            result["snow"] = {b: m["buildings"][b]["snowCover"] for b in m["buildings"]}
        else:
            write_palettes()
            for bid, *_ in specs:
                p = os.path.join(EXPORT, "obj", bid + ".obj")
                if os.path.exists(p) and snow_cover(p)[2]:
                    snow_ok.add(bid)
        result["renders"] = renders(st, specs, snow_ok, (ids or [b[0] for b in specs]) if mode == "strips" else None)
        return result


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "all", _argv[1:] or None)
        print("[japanese_v2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
