"""Hatch a City - Medieval v2 (M14 Part 4, worker BD): the four NEW mv_* buildings of docs/m14/D2_new_buildings_list.md
(list fixed in docs/M14_PART4_CONTRACT.md section 5b). Round 1 built the Common Shop; round 2 (worker BD2) adds the other three.

  mv_cloth_stall     Cloth Stall     Shop (Shop)   Common   ROUND 1
  mv_maypole_green   Maypole Green   Park (Green)  Common   ROUND 2
  mv_potion_shop     Potion Shop     Shop (Shop)   Rare     ROUND 2
  mv_apple_orchard   Apple Orchard   Park (Green)  Rare     ROUND 2

Same pipeline, palette, scale, pivot and part structure as the shipped set (art/blender/hac_medieval_v1.py, which is
imported READ-ONLY for its palette re-pointing and helpers and never edited; shipped v1 meshes are never re-exported):
  * front = Blender +Y (Roblox -Z), origin bottom centre, footprint <= 7.4, kit lot 7.2;
  * four parts per building: Base, stage1_lights (emissive "lit" only), stage2_extras, stage3_resident; no Anim parts;
  * palette = the v1 medieval palette, byte-identical (it is full: 64 columns), written to
    art/export/medieval_v2/hac_medieval_palette.png, plus the snowfall copy hac_medieval_palette_snow.png made with the
    SAME roof columns as tools/snow_palettes.py SETS["medieval_v1"] (terracotta, copper -> snow; slate -> snow shade);
  * meshes art/export/medieval_v2/rbxmesh/<id>_<part>.mesh, prefix rbxasset://HAC/medieval_v2/;
  * manifest art/export/medieval_v2/manifest.json + studio/MedievalManifestV2.luau, same schema AND the same `format`
    string as v1 so studio/ImportMedieval.luau accepts it unchanged (it reads mesh_id_prefix / texture from the manifest).

Run HEADLESS only (several art workers run at once; never the interactive Blender session):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_medieval_v2.py -- <mode>
Modes: stats    build + measure only
       strips [ids] build + the round-2 strips only (no export)
       renders  build + evidence renders only (no export): strips + the round-2 theme sheet
       all      build, export OBJ/FBX, convert .mesh v2.00, palettes, manifest + Luau, check, evidence renders
Plain Python 3:
  python art/blender/hac_medieval_v2.py --check    re-read every .mesh, budgets, envelope, palettes, snow coverage, Luau
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(PROJ, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only (re-pointed at runtime, never edited)
import hac_medieval_v1 as V1          # noqa: E402  read-only: its import re-points K to the medieval palette
import snow_palettes as SP            # noqa: E402  read-only: snow colours, roof columns, PNG codec, OBJ face reader

THEME = "medieval"
SET = "medieval_v2"
EXPORT = os.path.join(PROJ, "art", "export", SET)
V1_EXPORT = os.path.join(PROJ, "art", "export", "medieval_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "BD")
LUAU = os.path.join(PROJ, "studio", "MedievalManifestV2.luau")
BUILD_JSON = "medieval_v2_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = V1.PALETTE_FILE                       # hac_medieval_palette.png (same name, new folder)
SNOW_FILE = PALETTE_FILE.replace("_palette.png", "_palette_snow.png")
MESH_PREFIX = "rbxasset://HAC/%s/" % SET
FORMAT = V1.FORMAT                                   # same schema: ImportMedieval.luau asserts this string
SNOW_COLS = dict(SP.SETS["medieval_v1"][1])          # roof colour -> snow hex (the shipped set's rule)

K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX

NEW_BUILDINGS = [
    # id, name, family, rarity, signature, max height (docs/m14/D2_new_buildings_list.md; family = class Shop / Green)
    ("mv_cloth_stall", "Cloth Stall", "Shop", "Common", None, 8.0),
    ("mv_maypole_green", "Maypole Green", "Green", "Common", None, 8.0),
    ("mv_potion_shop", "Potion Shop", "Shop", "Rare", None, 11.0),
    ("mv_apple_orchard", "Apple Orchard", "Green", "Rare", None, 11.0),
]
BANDS = V1.BANDS
# theme averages of the shipped set (manifest tris, measured): the hard ceiling is 15 % over these, and never over the
# kit budget (Common 1300, Rare 1600)
THEME_AVG = {"Common": (1218 + 1168) / 2, "Rare": (1332 + 1574 + 1562) / 3}
CEILING = {r: min(K.BUDGET[r], int(THEME_AVG[r] * 1.15)) for r in THEME_AVG}
# round 2: one sheet per theme, the four new buildings between four shipped ones (two Commons left, two Rares right)
SHEET_REFS = ["mv_timber_cottage", "mv_cobble_bakery", "mv_market_hall", "mv_mill_house"]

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
    V1_SPECS = V1.ALL_BUILDINGS

    # -------------------------------------------------------------- small local props (lean versions, own tri counts)
    def bolt(b, c, r, L, mat, axis="y", sides=6):
        """rolled cloth bolt lying along `axis` (20 tris at 6 sides)"""
        R = rot_xyz(x=90) if axis == "y" else rot_xyz(y=90)
        d = Vector((0, L / 2, 0)) if axis == "y" else Vector((-L / 2, 0, 0))
        b.cyl(Vector(c) + d, r, L, mat, sides=sides, R=R)

    def dye_barrel(b, x, y, dye, r=0.27, h=0.62):
        """open barrel full of dye: a 6-sided stave body + coloured surface (40 tris)"""
        b.cyl((x, y, G), r * 0.88, h, "porch_wood", sides=6, r2=r)
        b.cyl((x, y, G + h - 0.1), r * 0.84, 0.13, dye, sides=6)

    def hand_cart(b, x, y, rot, goods):
        """two-wheeled hand cart with cloth bolts on the bed"""
        R = rot_xyz(z=rot)
        P0 = Vector((x, y, G))

        def P(px, py, pz):
            return P0 + R @ Vector((px, py, pz))
        b.box(P(0, 0, 0.62), (1.25, 0.74, 0.12), "porch_wood", R)
        for s in (-1, 1):
            b.cyl(P(-0.1, s * 0.37 + (0.08 if s > 0 else 0), 0.36), 0.36, 0.08, "wood_dark", sides=6,
                  R=R @ rot_xyz(x=90))
            b.box(P(0.9, s * 0.26, 0.6), (0.7, 0.06, 0.06), "timber", R @ rot_xyz(y=-10))
        b.box(P(0.5, 0, 0.32), (0.06, 0.06, 0.6), "timber", R)
        for k, m in enumerate(goods):
            bolt(b, P(-0.35 + 0.33 * k, 0, 0.83), 0.14, 0.62, m, axis="x")   # across the bed (cart turned 90)

    # ============================================================== Common Shop: Cloth Stall
    def b_cloth_stall(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        base.cbox(0.1, 2.4, 6.8, 2.2, G - 0.02, G + 0.04, "cobble", 0.25)          # cobbled market court in front
        X0, X1, Y0, Y1 = -2.6, 1.8, -2.5, 0.7                                       # stall box (front = Y1)
        ZD, ZW = 0.42, 3.2                                                          # deck top, wall top
        CX = (X0 + X1) / 2
        # stone plinth + timber deck
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G, ZD, "stone_buff_dark")
        # back wall: plaster with half-timber framing on both faces, warm glow panel behind the cloth shelves
        base.bounds(X0, X1, Y0, Y0 + 0.22, ZD, ZW, "plaster")
        CB = (CX, 0)
        for u in (-1.35, 1.35):
            V1.timber(base, "front", Y0 + 0.22, CB, u, ZD + 0.05, u, ZW - 0.05, t=0.14)
        for u in (-1.2, 1.2):
            V1.timber(base, "back", -Y0, CB, u, ZD + 0.05, u, ZW - 0.05, t=0.14)
        V1.timber(base, "back", -Y0, CB, -1.15, ZD + 0.1, 1.15, ZW - 0.15, t=0.12)
        lit.box((CX, Y0 + 0.235, 1.72), (X1 - X0 - 0.55, 0.03, 1.55), "lit")
        # two shelves of folded bright cloth
        for z in (1.12, 2.02):
            base.bounds(X0 + 0.25, X1 - 0.25, Y0 + 0.22, Y0 + 0.62, z - 0.06, z, "wood_dark")
        shelf = (("banner_red", "gold", "banner_blue", "produce_green"),
                 ("flower_lilac", "door_teal", "maple", "flower_pink"))
        for row, z in enumerate((1.12, 2.02)):
            for k, m in enumerate(shelf[row]):
                x = X0 + 0.75 + k * 0.98
                base.box((x, Y0 + 0.43, z + 0.17), (0.66, 0.34, 0.34), m)
        # right side wall (plaster + one brace), left side open with a rail of hanging cloth lengths
        base.bounds(X1 - 0.2, X1, Y0, Y1 - 0.3, ZD, ZW, "plaster")
        V1.timber(base, "right", X1, (0, (Y0 + Y1 - 0.3) / 2), -1.2, ZD + 0.1, 1.2, ZW - 0.15, t=0.13)
        for x, y in ((X0 + 0.1, Y1 - 0.1), (X1 - 0.1, Y1 - 0.1), (X0 + 0.1, Y0 + 0.1)):
            base.box((x, y, (ZD + ZW + 0.05) / 2), (0.2, 0.2, ZW + 0.05 - ZD), "timber")
        base.bounds(X0, X1, Y1 - 0.2, Y1, ZW - 0.15, ZW + 0.05, "timber")            # front beam
        base.bounds(X0 - 0.02, X0 + 0.04, Y0 + 0.2, Y1 - 0.2, 2.86, 2.94, "timber")  # cloth rail (left side)
        for k, m in enumerate(("banner_blue", "gold", "banner_red")):
            y = Y0 + 0.75 + k * 0.95
            base.bounds(X0 - 0.07, X0 - 0.02, y - 0.33, y + 0.33, 1.05 + 0.18 * (k % 2), 2.9, m)
        # the counter: timber, cloth draped over its front, folded stacks + upright bolts on top
        base.bounds(X0 + 0.35, X1 - 0.35, Y1 - 0.75, Y1 - 0.25, ZD, 1.3, "porch_wood")
        base.bounds(X0 + 0.3, X1 - 0.3, Y1 - 0.8, Y1 - 0.2, 1.3, 1.38, "wood_dark")
        for k, m in enumerate(("banner_red", "gold", "banner_blue")):
            x = X0 + 0.95 + k * 1.2
            base.bounds(x - 0.42, x + 0.42, Y1 - 0.2, Y1 - 0.15, 0.62 + 0.1 * (k % 2), 1.4, m)
        base.box((X0 + 0.95, Y1 - 0.5, 1.48), (0.62, 0.38, 0.18), "flower_pink")
        base.box((X0 + 2.0, Y1 - 0.5, 1.46), (0.58, 0.36, 0.14), "door_teal")
        for k, m in enumerate(("banner_red", "flower_lilac")):
            base.cyl((X1 - 0.65 - 0.3 * k, Y1 - 0.5, 1.38), 0.13, 0.62 - 0.12 * k, m, sides=6)
        # striped canvas roof: a gable along X whose front slope runs out over the counter as the awning
        # (terracotta / plaster stripes = the bakery awning's colours; terracotta takes snow in the snowfall palette)
        YE, ZE = Y1 + 0.78, 2.72         # front eave
        YR, ZR = -0.85, 4.55             # ridge
        YB, ZB = Y0 - 0.32, 3.28         # back eave
        RX0, RX1 = X0 - 0.3, X1 + 0.3
        for n, (y0, z0) in ((6, (YE, ZE)), (2, (YB, ZB))):        # 6 stripes on the street slope, 2 wide at the back
            sw = (RX1 - RX0) / n
            for k in range(n):
                x = RX0 + sw * (k + 0.5)
                V1.beam(base, (x, y0, z0), (x, YR, ZR), sw, 0.07, ("terracotta", "plaster")[k % 2])
        V1.beam(base, (RX0 - 0.05, YR, ZR + 0.02), (RX1 + 0.05, YR, ZR + 0.02), 0.14, 0.14, "timber")   # ridge pole
        for x in (X0 + 0.04, X1 - 0.04):                                            # canvas gable ends
            base.prism_x([(Y0 + 0.2, ZW + 0.04), (Y1 - 0.15, ZW + 0.04), (YR, ZR - 0.06)], x - 0.04, x + 0.04,
                         "plaster")
        # scalloped valance under the front eave (blue / gold, stays colourful under snow)
        nt = 6
        tw = (RX1 - RX0) / nt
        for k in range(nt):
            u0 = RX0 + tw * k
            V1.fprism(base, "front", YE - 0.02, (0, 0), [(u0, ZE - 0.02), (u0 + tw, ZE - 0.02), (u0 + tw / 2, ZE - 0.42)],
                      -0.03, 0.03, ("banner_blue", "gold")[k % 2])
        # two lanterns hanging under the valance ends (they show from the high street camera at night)
        for x in (RX0 + 0.35, RX1 - 0.35):
            base.box((x, YE - 0.12, ZE - 0.47), (0.26, 0.26, 0.06), "iron")
            lit.box((x, YE - 0.12, ZE - 0.66), (0.2, 0.2, 0.32), "lit")
        # R2 (director, optional): two more warm cells so the stall is less dim at night (lights only, Base unchanged):
        # a lantern under the middle of the valance and a candle lantern on the counter
        lit.box((CX, YE - 0.12, ZE - 0.62), (0.2, 0.2, 0.3), "lit")
        lit.box((X1 - 1.3, Y1 - 0.5, 1.53), (0.2, 0.2, 0.3), "lit")
        # ridge pole + pennant (the height)
        base.cyl((CX + 0.1, YR, ZR), 0.05, 1.6, "timber", sides=4)
        V1.pennant(base, CX + 0.1, YR, ZR + 1.57, L=0.8, H=0.38, mat="banner_blue")
        # sign post at the front-left: hanging board with a gold-and-red spool of thread (no letters), lantern on top
        SPX, SPY = -3.05, 2.75
        base.box((SPX, SPY, G + 1.45), (0.18, 0.18, 2.9), "timber")
        base.bounds(SPX, SPX + 1.05, SPY - 0.05, SPY + 0.05, 2.78, 2.88, "iron")
        base.bounds(SPX + 0.25, SPX + 1.0, SPY - 0.03, SPY + 0.03, 1.92, 2.7, "banner_blue")
        sx = SPX + 0.625
        for z in (2.5, 2.12):
            base.box((sx, SPY, z), (0.5, 0.1, 0.1), "gold")
        base.box((sx, SPY, 2.31), (0.3, 0.1, 0.3), "banner_red")
        base.box((SPX, SPY, G + 2.92), (0.3, 0.3, 0.05), "iron")
        base.cone((SPX, SPY, G + 3.26), 0.25, 0.17, "iron", sides=4, rot=45)
        lit.box((SPX, SPY, G + 3.1), (0.22, 0.22, 0.28), "lit")
        # hand cart loaded with bolts (front right)
        hand_cart(base, 2.75, 1.45, 90, ("banner_red", "banner_blue"))
        # ---------------- stage 2: three dye barrels (blue / red / gold) and a flower tub
        dye_barrel(ex, 2.55, -1.1, "banner_blue")
        dye_barrel(ex, 3.1, -0.55, "banner_red", r=0.25, h=0.56)
        dye_barrel(ex, 2.75, -2.15, "gold", r=0.24, h=0.52)
        ex.cyl((-2.1, 3.15, G), 0.22, 0.3, "porch_wood", sides=6, r2=0.27)
        ex.ico((-2.1, 3.15, G + 0.48), 0.3, "hedge", sub=1, scale_=(1, 1, 0.8), under="leaf_dark")
        # ---------------- stage 3: the merchant beside the counter
        K.resident(res, (1.35, 1.35, G), shirt="banner_red", s=0.62, detail=False)

    # ============================================================== Common Park: Maypole Green
    def b_maypole_green(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cobble")                                      # cobbled corners: the green reads round
        base.cyl((0, 0, G - 0.02), 3.5, 0.08, "lawn", sides=12)
        # wattle fence along the back arc (woven panels between posts)
        angs = [200, 230, 260, 290, 320, 350]
        R0 = 3.22
        for a in angs:
            t = math.radians(a)
            base.box((R0 * math.cos(t), R0 * math.sin(t), G + 0.38), (0.12, 0.12, 0.76), "timber")
        for a0, a1 in zip(angs, angs[1:]):
            t0, t1 = math.radians(a0), math.radians(a1)
            p0 = Vector((R0 * math.cos(t0), R0 * math.sin(t0), G + 0.32))
            p1 = Vector((R0 * math.cos(t1), R0 * math.sin(t1), G + 0.32))
            V1.beam(base, p0, p1, 0.08, 0.5, "porch_wood")
        # round flower bed around the pole's foot
        base.cyl((0, 0, G + 0.04), 0.85, 0.16, "hedge", sides=8)
        for i in range(6):
            t = math.radians(30 + 60 * i)
            base.ico((0.68 * math.cos(t), 0.68 * math.sin(t), G + 0.24), 0.17,
                     ("flower_pink", "flower_yellow", "flower_lilac")[i % 3], sub=1)
        # the maypole (the height): white pole, green garland crown, gold knob, eight bright ribbons to the grass
        ZP = 6.85
        base.cyl((0, 0, G), 0.11, ZP, "plaster", sides=6, r2=0.07)
        base.cyl((0, 0, ZP - 0.65), 0.6, 0.16, "hedge", sides=8, r2=0.5)
        for i in range(4):
            t = math.radians(45 + 90 * i)
            base.box((0.56 * math.cos(t), 0.56 * math.sin(t), ZP - 0.52), (0.16, 0.16, 0.16), "flower_pink",
                     rot_xyz(z=45 * i))
        base.ico((0, 0, ZP + 0.18), 0.24, "gold", sub=1)
        cols = ("banner_red", "banner_blue", "gold", "flower_pink", "door_teal", "produce_green", "flower_lilac",
                "banner_red")
        for i, m in enumerate(cols):
            t = math.radians(22.5 + 45 * i)
            top = Vector((0.5 * math.cos(t), 0.5 * math.sin(t), ZP - 0.6))
            end = Vector((2.55 * math.cos(t), 2.55 * math.sin(t), G + 0.35 + 0.25 * (i % 2)))
            V1.beam(base, top, end, 0.16, 0.035, m)
        # a bench at the back of the green
        base.bounds(1.2, 2.4, -2.55, -2.2, G + 0.4, G + 0.48, "porch_wood")
        for x in (1.3, 2.3):
            base.bounds(x - 0.05, x + 0.05, -2.5, -2.25, G, G + 0.4, "timber")
        base.bounds(1.2, 2.4, -2.62, -2.54, G + 0.48, G + 0.85, "porch_wood")
        # two post lanterns at the street side (lights)
        for x in (-2.75, 2.75):
            K.post_lantern(base, lit, x, 2.75, G, h=1.75, mat="iron", s=1.1)
        # ---------------- stage 2: flower garlands from the lantern posts to the pole, a basket of flowers
        for x in (-2.75, 2.75):
            a = Vector((x, 2.75, G + 1.75))
            b_ = Vector((0.0, 0.25, 3.2))
            mid = (a + b_) / 2 + Vector((0, 0, -0.45))
            V1.beam(ex, a, mid, 0.09, 0.09, "hedge")
            V1.beam(ex, mid, b_, 0.09, 0.09, "hedge")
            for f, m in ((0.5, "flower_pink"), (1.0, "flower_yellow"), (1.5, "flower_pink")):
                p = a.lerp(mid, f) if f <= 1 else mid.lerp(b_, f - 1)
                ex.box(p + Vector((0, 0, -0.1)), (0.18, 0.18, 0.18), m, rot_xyz(z=45, x=30))
        ex.cyl((-2.2, -2.3, G), 0.3, 0.32, "porch_wood", sides=6, r2=0.36)
        ex.ico((-2.2, -2.3, G + 0.38), 0.3, "flower_pink", sub=1, scale_=(1.1, 1.1, 0.6), under="hedge")
        # ---------------- stage 3: a dancer holding a ribbon end
        K.resident(res, (1.55, 1.75, G + 0.06), R=rot_xyz(z=20), shirt="flower_lilac", s=0.62, detail=False)

    # ============================================================== Rare Shop: Potion Shop
    def b_potion_shop(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        base.cbox(-0.2, 2.75, 6.4, 1.5, G - 0.02, G + 0.04, "cobble", 0.25)            # cobbled front
        X0, X1, Y0, Y1 = -2.2, 1.7, -1.95, 1.05
        Z1, Z2, J = 2.05, 3.95, 0.25
        CX = ((X0 + X1) / 2, 0)
        YF = Y1 + J
        # stone ground floor
        base.bounds(X0, X1, Y0, Y1, G, Z1, "stone_buff")
        V1.stone_blocks(base, "front", Y1, CX, -1.75, 1.75, G + 0.3, Z1 - 0.3, 3, seed=31)
        V1.quoins(base, X0, Y1, G, Z1 - 0.1, step=0.55, size=(0.45, 0.28), sx=-1, sy=1)
        # jettied plaster upper floor, leaning a little (the "crooked" read): half-timbers on the street face
        base.box(((X0 + X1) / 2 + 0.06, (Y0 + YF) / 2, (Z1 + Z2) / 2), (X1 - X0 + 0.12, YF - Y0, Z2 - Z1), "plaster",
                 rot_xyz(y=-3))
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.06, YF + 0.06, Z1 - 0.06, Z1 + 0.1, "timber")
        hw = (X1 - X0) / 2
        for u in (-hw + 0.05, -0.55, 0.55, hw + 0.05):
            V1.timber(base, "front", YF, CX, u, Z1 + 0.05, u + 0.1, Z2 - 0.05)
        V1.timber(base, "front", YF, CX, -hw + 0.1, Z1 + 0.1, -0.6, Z2 - 0.1, t=0.12)
        V1.timber(base, "front", YF, CX, 0.6, Z2 - 0.1, hw, Z1 + 0.1, t=0.12)
        K.window(base, lit, "front", YF, 0.02, 3.0, 0.62, 0.8, C=CX, frame="timber", style="cross", sill=False,
                 head=False)
        K.window(base, lit, "left", -X0 + 0.04, 0.2, 3.0, 0.62, 0.75, C=(0, (Y0 + YF) / 2), frame="timber",
                 style="cross", sill=False, head=False)
        # steep slate gable to the street
        zr = K.gable_roof(base, CX[0] + 0.1, (Y0 + YF) / 2, YF - Y0 + 0.1, X1 - X0 + 0.2, Z2, 3.55, axis="y", over=0.35,
                          ext=0.3, t=0.2, roof="slate", fill="plaster", trim="timber", soffit="slate_dark")
        # leaning stone chimney (the height)
        V1.beam(base, (X0 + 0.65, -0.95, Z2 + 0.9), (X0 + 0.45, -1.0, 8.75), 0.55, 0.55, "stone_buff_dark")
        base.box((X0 + 0.44, -1.0, 8.85), (0.7, 0.7, 0.2), "stone_buff")
        # the bay window of coloured bottles on the street (one warm glow behind them at night)
        BX0, BX1, BY = CX[0] - 1.75, CX[0] + 0.3, Y1 + 0.6
        base.bounds(BX0, BX1, Y1, BY, 0.5, 0.7, "timber")
        for x in (BX0 + 0.06, BX1 - 0.06):
            base.box((x, BY - 0.06, 1.33), (0.12, 0.12, 1.3), "timber")
        # striped shop awning over the bay (blue / gold: shop-sign colours that stay coloured under snow)
        nst = 5
        sw = (BX1 - BX0 + 0.3) / nst
        for k in range(nst):
            x = BX0 - 0.15 + sw * (k + 0.5)
            V1.beam(base, (x, Y1 + 0.02, 2.45), (x, BY + 0.35, 1.95), sw, 0.07, ("banner_blue", "gold")[k % 2])
        lit.box(((BX0 + BX1) / 2, Y1 + 0.03, 1.33), (BX1 - BX0 - 0.2, 0.04, 1.2), "lit")
        base.bounds(BX0 + 0.1, BX1 - 0.1, Y1, BY - 0.1, 1.28, 1.34, "porch_wood")
        bottles = ("banner_red", "produce_green", "banner_blue", "gold", "flower_pink", "flower_lilac", "door_teal",
                   "banner_red", "gold", "produce_green")
        for k, m in enumerate(bottles):
            row, j = divmod(k, 5)
            x = BX0 + 0.33 + j * 0.35
            z = (0.7, 1.34)[row]
            hb = 0.46 + 0.1 * ((k * 3) % 2)
            base.cyl((x, BY - 0.3, z), 0.14, hb, m, sides=4, r2=0.05, rot=45)
        # the door, a lantern, and the cauldron by it (warm glow, nothing spooky)
        V1.arch_door(base, lit, "front", Y1, 1.15, G, w=0.82, h=1.7, C=CX, mat="door_teal")
        K.wall_lantern(base, lit, "front", Y1, 0.45, 1.75, C=CX, mat="iron", s=0.9)
        CXc, CYc = 1.95, 2.25
        base.bounds(CXc - 0.45, CXc + 0.45, CYc - 0.45, CYc + 0.45, G, G + 0.15, "stone_buff_dark")
        base.cyl((CXc, CYc, G + 0.15), 0.38, 0.5, "iron", sides=8, r2=0.46)
        base.cyl((CXc, CYc, G + 0.63), 0.48, 0.07, "gold", sides=8)
        lit.cyl((CXc, CYc, G + 0.58), 0.41, 0.1, "lit", sides=8)
        # hanging sign on an iron bracket: a gold star and a green bottle on blue, no letters
        SX, SY = X0 + 0.05, YF + 0.05
        V1.beam(base, (SX, SY - 0.2, 3.45), (SX, SY + 1.35, 3.45), 0.09, 0.09, "iron")
        base.bounds(SX - 0.04, SX + 0.04, SY + 0.2, SY + 1.3, 2.3, 3.35, "banner_blue")
        V1.star(base, (SX - 0.07, SY + 0.5, 2.95), 0.28, 0.04, "gold", R=rot_xyz(z=90) @ rot_xyz(x=90))
        base.box((SX - 0.07, SY + 1.0, 2.7), (0.05, 0.3, 0.42), "produce_green")
        base.box((SX - 0.07, SY + 1.0, 3.02), (0.05, 0.12, 0.22), "produce_green")
        # ---------------- stage 2: herb pots on the sill and by the door, a broom against the wall
        for k, (x, y) in enumerate(((-2.75, 1.7), (-2.75, 2.2), (0.55, 1.75))):
            ex.cyl((x, y, G), 0.17, 0.26, "terracotta_dark", sides=5, r2=0.21)
            ex.ico((x, y, G + 0.4), 0.2, ("produce_green", "hedge", "flower_lilac")[k], sub=1, under="leaf_dark")
        V1.beam(ex, (2.05, Y1 + 0.12, G + 1.4), (2.25, Y1 + 0.32, G + 0.35), 0.06, 0.06, "porch_wood")
        ex.cone((2.25, Y1 + 0.32, G), 0.17, 0.42, "gold", sides=4, rot=45)
        ex.bounds(2.55, 3.3, -0.9, 0.2, G + 0.4, G + 0.48, "porch_wood")
        ex.bounds(2.6, 3.25, -0.47, -0.23, G, G + 0.4, "timber")
        # ---------------- stage 3: the friendly apothecary at the cauldron
        K.resident(res, (1.05, 2.75, G), R=rot_xyz(z=-25), shirt="produce_green", apron="plaster", s=0.62,
                   detail=False)

    # ============================================================== Rare Park: Apple Orchard
    def apple_tree(b, x, y, h, r, fruit, lobe=(0.45, 0.25), sub=1):
        """round apple tree: trunk, faceted canopy + one lobe, red fruit clusters (12 tris each) on the canopy faces
        that look to the street and the left"""
        b.cyl((x, y, G), 0.16, h - r * 1.35, "wood_dark", sides=5, r2=0.11)
        c = Vector((x, y, G + h - r * 0.9))
        b.ico(c, r, "hedge", sub=sub, scale_=(1, 1, 0.88), under="leaf_dark")
        b.ico(c + Vector((r * lobe[0], -r * lobe[1], r * 0.35)), r * 0.62, "hedge", sub=1, under="leaf_dark")
        for k, (ax, ay, az) in enumerate(fruit):
            d = Vector((ax, ay, az)).normalized()
            p = c + Vector((d.x * r * 0.95, d.y * r * 0.95, d.z * r * 0.85))
            b.box(p, (0.24, 0.24, 0.24), "banner_red", rot_xyz(x=35, z=20 + 25 * k))
        return c

    FRUIT = ((-0.5, 0.8, 0.1), (-0.9, 0.2, 0.3), (0.3, 0.9, -0.25), (-0.4, 0.5, 0.75), (0.7, 0.6, 0.35))

    def b_apple_orchard(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        # a mown walk between the two rows
        base.bounds(-3.3, 3.3, -0.85, -0.25, G - 0.02, G + 0.02, "produce_green")
        # back row: two round trees and the old tall apple tree (the height); front row: two trees
        apple_tree(base, -2.35, -2.25, 4.6, 0.95, FRUIT[:4])
        apple_tree(base, 2.45, -2.3, 4.4, 0.92, FRUIT[:4], lobe=(-0.45, 0.25))
        # the old tree: crooked trunk in two parts, a big round crown with lobes
        p0, p1 = Vector((0.15, -2.0, G)), Vector((-0.1, -1.85, 3.4))
        p2 = Vector((0.2, -1.95, 6.0))
        for qa, qb, ra, rb in ((p0, p1, 0.26, 0.2), (p1, p2, 0.2, 0.14)):
            base.cyl(qa, ra, (qb - qa).length + 0.05, "wood_dark", sides=6, r2=rb,
                     R=Vector((0, 0, 1)).rotation_difference((qb - qa).normalized()).to_matrix())
        V1.beam(base, p1 + Vector((0, 0, 0.6)), Vector((-1.0, -1.7, 5.0)), 0.14, 0.14, "wood_dark")
        C0 = Vector((0.1, -1.95, 7.0))
        base.ico(C0, 1.75, "hedge", sub=2, scale_=(1, 0.92, 0.9), under="leaf_dark")
        base.ico(Vector((-1.2, -1.6, 5.75)), 0.9, "hedge", sub=1, under="leaf_dark")
        base.ico(Vector((1.25, -2.15, 6.2)), 0.85, "hedge", sub=1, under="leaf_dark")
        for k, (ax, ay, az) in enumerate(FRUIT + ((0.1, 0.7, 0.7), (-0.8, 0.5, -0.3), (0.5, 0.85, 0.0))):
            d = Vector((ax, ay, az)).normalized()
            p = C0 + Vector((d.x * 1.7, d.y * 1.58, d.z * 1.53))
            base.box(p, (0.28, 0.28, 0.28), "banner_red", rot_xyz(x=35, z=20 + 25 * k))
        for (cx_, cy_, cz_, rr) in ((-1.2, -1.6, 5.75, 0.9), (1.25, -2.15, 6.2, 0.85)):
            for k, (ax, ay, az) in enumerate(FRUIT[:3]):
                d = Vector((ax, ay, az)).normalized()
                base.box(Vector((cx_, cy_, cz_)) + d * rr * 0.92, (0.22, 0.22, 0.22), "banner_red",
                         rot_xyz(x=35, z=30 * k))
        apple_tree(base, 0.2, 1.05, 4.3, 0.95, FRUIT)
        apple_tree(base, 2.55, 1.0, 4.0, 0.88, FRUIT[:4], lobe=(-0.4, 0.3))
        # wooden ladder leaning into the front tree (the picker climbs it at 3 stars)
        L0a, L0b = Vector((0.95, 2.3, G)), Vector((0.55, 1.45, 3.4))
        for s in (-0.22, 0.22):
            V1.beam(base, L0a + Vector((s, 0, 0)), L0b + Vector((s, 0, 0)), 0.08, 0.08, "porch_wood")
        for f in (0.2, 0.42, 0.64, 0.86):
            q = L0a.lerp(L0b, f)
            base.box(q, (0.48, 0.06, 0.06), "porch_wood")
        # the small timber press shed at the front-left: plaster back, timber posts, terracotta roof, a lantern
        SX0, SX1, SY0, SY1 = -3.35, -1.45, 1.35, 3.0
        base.bounds(SX0 - 0.05, SX1 + 0.05, SY0 - 0.05, SY1 + 0.05, G, G + 0.12, "stone_buff_dark")
        base.bounds(SX0, SX0 + 0.16, SY0, SY1, G + 0.12, 2.05, "plaster")
        base.bounds(SX0, SX1, SY0, SY0 + 0.16, G + 0.12, 2.05, "plaster")
        V1.timber(base, "left", -SX0, (0, (SY0 + SY1) / 2), -0.65, G + 0.2, 0.65, 1.95, t=0.13)
        for (x, y) in ((SX1 - 0.08, SY1 - 0.08), (SX0 + 0.08, SY1 - 0.08), (SX1 - 0.08, SY0 + 0.08)):
            base.box((x, y, (G + 2.05) / 2 + 0.06), (0.16, 0.16, 2.05 - G - 0.12), "timber")
        K.gable_roof(base, (SX0 + SX1) / 2, (SY0 + SY1) / 2, SX1 - SX0, SY1 - SY0, 2.05, 1.05, axis="x", over=0.22,
                     ext=0.12, t=0.14, roof="terracotta", fill="plaster", trim="timber", soffit="terracotta_dark")
        # the cider press inside: a tub, a frame and the big screw
        V1.barrel(base, (SX0 + SX1) / 2 + 0.1, (SY0 + SY1) / 2, G + 0.12, r=0.36, h=0.5)
        for s in (-0.42, 0.42):
            base.box(((SX0 + SX1) / 2 + 0.1 + s, (SY0 + SY1) / 2, G + 0.85), (0.1, 0.1, 1.3), "timber")
        base.box(((SX0 + SX1) / 2 + 0.1, (SY0 + SY1) / 2, G + 1.45), (0.95, 0.12, 0.12), "timber")
        base.cyl(((SX0 + SX1) / 2 + 0.1, (SY0 + SY1) / 2, G + 0.62), 0.06, 0.95, "iron", sides=4)
        K.hanging_lantern(base, lit, SX1 - 0.08, SY1 + 0.08, 2.0, drop=0.18, mat="iron", s=1.1)
        # ---------------- stage 2: the apple cart and two baskets
        V1.cart(ex, 2.0, 2.7, G, rot=180, goods=("banner_red", "banner_red"))
        for (x, y) in ((-0.65, 2.75), (-0.15, 3.1)):
            ex.cyl((x, y, G), 0.24, 0.3, "porch_wood", sides=6, r2=0.3)
            ex.ico((x, y, G + 0.32), 0.24, "banner_red", sub=1, scale_=(1.1, 1.1, 0.55))
        # ---------------- stage 3: the picker on the ladder
        K.resident(res, (0.75, 1.9, G + 1.2), R=rot_xyz(z=180), shirt="banner_blue", s=0.62, detail=False)

    BUILD_FN = {"mv_cloth_stall": b_cloth_stall, "mv_maypole_green": b_maypole_green,
                "mv_potion_shop": b_potion_shop, "mv_apple_orchard": b_apple_orchard}

    # -------------------------------------------------------------- build / stats
    def ref_spec(bid):
        return next(b for b in V1.ALL_BUILDINGS if b[0] == bid)

    def build(with_refs=True):
        specs = [b for b in NEW_BUILDINGS if b[0] in BUILD_FN]
        fns = dict(BUILD_FN)
        allspecs = list(specs)
        if with_refs:
            for bid in SHEET_REFS:
                allspecs.append(ref_spec(bid))
                fns[bid] = V1.BUILD_FN[bid]
        sc, info = K.build_buildings("hac_medieval_v2", allspecs, fns, palette_path=K.PALETTE_PATH)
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
        st, ok = K.building_stats(info, specs, tag="medieval_v2")
        for bid, name, fam, rar, sig, hmax in specs:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["inBand"] = lo <= h <= hi
            st[bid]["underCeiling"] = st[bid]["tris"] <= CEILING[rar]
            ok = ok and st[bid]["inBand"] and st[bid]["underCeiling"]
            print("[medieval_v2] %-18s %-7s tris %4d (ceiling %d, theme avg %.0f) height %.2f band %.1f-%.1f %s"
                  % (bid, rar, st[bid]["tris"], CEILING[rar], THEME_AVG[rar], h, lo, hi,
                     "OK" if st[bid]["inBand"] and st[bid]["underCeiling"] else "FAIL"))
        return st, ok


# ================================================================== palettes, convert, check (Blender AND plain Python)
def write_palettes():
    """v2 palette (written by the kit build) must be byte-identical to v1 (the medieval palette is full); the snowy copy
    repaints exactly the shipped set's roof columns, so it must equal the shipped v1 snowy file too."""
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
                                            "art/blender/hac_suburban_kit.py + hac_medieval_v1.py (read-only)")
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
        fh.write("-- Generated by art/blender/hac_medieval_v2.py from art/export/medieval_v2/manifest.json. "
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
    assert set(m["buildings"]) <= set(specs), "only new mv_* ids"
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
    pal = open(os.path.join(EXPORT, PALETTE_FILE), "rb").read()
    assert pal == open(os.path.join(V1_EXPORT, PALETTE_FILE), "rb").read(), "v2 palette must equal the v1 palette"
    snow = open(os.path.join(EXPORT, SNOW_FILE), "rb").read()
    assert snow == open(os.path.join(V1_EXPORT, SNOW_FILE), "rb").read(), "v2 snow palette must equal the v1 one"
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/MedievalManifestV2.luau out of sync with manifest.json"
    print("[medieval_v2] check OK: %d meshes, palettes = v1 (plain + snow), manifest + Luau in sync" % n)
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

    def renders(st, specs, snow_ok, ids=None):
        os.makedirs(EVID, exist_ok=True)
        out = {}
        for bid, *_ in specs:
            if ids and bid not in ids:
                continue
            out[bid] = strip(bid, st[bid]["height"], bid in snow_ok)
        if not ids:
            out["sheet"] = sheet(os.path.join(EVID, R2 + "sheet_medieval.png"), snow_ok)
        return out

    def main(mode, ids=None):
        sc, info, specs = build(with_refs=(mode in ("renders", "all")))
        fix_inside_out({b[0]: info[b[0]] for b in specs}, "medieval_v2")
        st, ok = stats(info, specs)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "objects")}
                                      for b, *_ in specs}}
        if mode == "stats":
            return result
        snow_ok = set()
        if mode == "all":
            assert ok, "a building is over budget / ceiling / envelope"
            K.export_set(sc, specs, info, EXPORT, BUILD_JSON, "art/blender/hac_medieval_v2.py")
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
        print("[medieval_v2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
