"""Hatch a City - Classic Suburban v2 (M14 Part 4, art batch A, worker BA). Contract: docs/M14_PART4_CONTRACT.md 5b;
list: docs/m14/D2_new_buildings_list.md (ids fixed). New buildings ONLY: the shipped v1 sets are never re-exported.

  sb_pizza_corner   Pizza Corner        Shop   Common   one-storey brick-and-siding corner shop under a brick false
                                                         front, red / white striped awning, big pizza-disc sign on the
                                                         parapet, brick bread oven in the side yard
  round 2 (worker BA2):
  sb_playground     Playground Park     Park   Common   lawn, teal swing frame, slide tower with a little slate roof,
                                                         sandbox, two trees, pickets on the street side only
  sb_pet_shop       Corner Pet Shop     Shop   Rare     two-storey sage siding shop, front gable with a paw-print disc,
                                                         teal / white awning over an OPEN display bay (fish tank, dog bed)
  sb_ball_field     Little Ball Field   Park   Rare     diamond corner on grass, post-and-rail backstop with a few wires,
                                                         bleacher, roofed dugout, field-light pole (the height)
Mode `stills [tag]` = build + the round-2 stills only (no sheet, no export).

Same pipeline as hac_suburban_common_v1.py: the SHARED kit art/blender/hac_suburban_kit.py is imported READ-ONLY and
re-pointed at runtime (never edited). Palette = the v1 suburban palette unchanged (39 columns, nothing appended so
far), written as art/export/suburban_v2/hac_suburban_palette.png + its snowy twin hac_suburban_palette_snow.png
(the same roof columns tools/snow_palettes.py repaints for suburban_v1). Mesh prefix rbxasset://HAC/suburban_v2/.
Front = Blender +Y (Roblox -Z), origin bottom centre, design studs at FOOT 7.4, footprint <= 7.4, 4 parts.

This file also holds the BA render helpers (snowy ground, one-cell outline, game-view stills, line-up sheets); the
Contemporary v2 script imports them. Importing this module has NO side effect on the kit: `setup()` re-points it.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_suburban_v2.py -- <mode> [tag]
Modes: look [tag]   build + stats + game-view stills (iteration, no export)
       all  [tag]   build, export OBJ/FBX, convert .mesh v2.00, manifest + studio/SuburbanManifestV2.luau, snow palette,
                    stills + comparison sheet
Plain Python 3:
  python art/blender/hac_suburban_v2.py --check    re-read every .mesh, re-assert budget / envelope / parts / snow
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed in setup(), never edited)

THEME = "suburban"
EXPORT = os.path.join(PROJ, "art", "export", "suburban_v2")
V1 = os.path.join(PROJ, "art", "export", "suburban_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "BA")
LUAU = os.path.join(PROJ, "studio", "SuburbanManifestV2.luau")
BUILD_JSON = "suburban_v2_build.json"
PARTS_MANIFEST = "manifest_v2_parts.json"     # the kit converter's per-subset manifest
MANIFEST = "manifest.json"                    # merged shape, same as art/export/suburban_v1/manifest.json
PALETTE_FILE = "hac_suburban_palette.png"
SNOW_FILE = "hac_suburban_palette_snow.png"
MESH_PREFIX = "rbxasset://HAC/suburban_v2/"
GEN = "art/blender/hac_suburban_v2.py"

# the same roof columns tools/snow_palettes.py SETS["suburban_v1"] repaints
SNOW, SNOW_SHADE = "F0F4F8", "D9E1EA"
SNOW_COLS = {"roof_slate": SNOW, "roof_charcoal": SNOW, "roof_slate_dark": SNOW_SHADE, "roof_charcoal_dark": SNOW_SHADE}

# theme facts (measured from art/export/suburban_v1/manifest.json): average tris per rarity, ceiling = +15 %
THEME_AVG = {"Common": 1227.0, "Rare": 1568.0}
CEILING = {r: min(K.BUDGET[r], int(THEME_AVG[r] * 1.15)) for r in THEME_AVG}
BANDS = {"Common": (4.2, 8.0), "Rare": (8.0, 11.0)}   # v1 Commons 4.29-6.09, Rares 8.19-9.57

BUILDINGS = [
    # id, name, family, rarity, signature, max height (at FOOT_REF)
    ("sb_pizza_corner", "Pizza Corner", "Shop", "Common", None, 8.0),
    # round 2 (worker BA2)
    ("sb_playground", "Playground Park", "Green", "Common", None, 8.0),
    ("sb_pet_shop", "Corner Pet Shop", "Shop", "Rare", None, 11.0),
    ("sb_ball_field", "Little Ball Field", "Green", "Rare", None, 11.0),
]
PLANNED = ["sb_pizza_corner", "sb_playground", "sb_pet_shop", "sb_ball_field"]
IDS = [b[0] for b in BUILDINGS]
ROUND2 = ["sb_playground", "sb_pet_shop", "sb_ball_field"]
# Park rule (D2): at least half of the plate, seen from above, is green (grass or planting; Base + extras)
GREEN_COLS = {"lawn", "hedge", "leaf_dark", "maple", "maple_dark"}
# tools/snow_palettes.py eligibility: roof-like = Base faces with normal up > 0.25 and centroid above 2.2 studs;
# snow must cover >= 30 % of that area, and <= 5 sq studs of wall (|normal up| <= 0.25) may turn white
SNOW_COVER_MIN, SNOW_WALL_MAX, SNOW_ROOF_Z = 0.30, 5.0, 2.2


def setup():
    """re-point the shared kit at the v2 folder (palette unchanged)"""
    K.OPEN_BACKS = True
    K.EXPORT_ROOT = EXPORT
    K.PALETTE_FILE = PALETTE_FILE
    K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
    K.MESH_PREFIX = MESH_PREFIX
    K.EVID = EVID


def write_snow_palette(export_dir, palette_file, snow_file, cols):
    """the set palette with only the roof columns repainted (what tools/snow_palettes.py writes)"""
    keep = K.PALETTE
    try:
        K.PALETTE = [(n, cols.get(n, h), e) for n, h, e in keep]
        K.write_palette(os.path.join(export_dir, snow_file))
    finally:
        K.PALETTE = keep
    return os.path.join(export_dir, snow_file)


# ====================================================================== Blender side
if K.IN_BLENDER:
    import bpy
    from mathutils import Matrix, Vector
    rot_xyz = K.rot_xyz

    # ------------------------------------------------------------------ local pieces
    def pacman(cx, cy, r, a0, a1, n):
        """disc outline with a wedge missing: centre + arc from a0 to a1 (degrees, local XY)"""
        pts = [(cx, cy)]
        for i in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return pts

    def bistro(b, x, y, z, chair="door_red"):
        b.cyl((x, y, z), 0.05, 0.62, "metal", sides=4)
        b.cyl((x, y, z + 0.62), 0.32, 0.05, "trim_white", sides=8)
        for dx in (-0.48, 0.48):
            b.cyl((x + dx, y, z), 0.13, 0.4, chair, sides=5, r2=0.15)

    # ================================================================== Pizza Corner (Shop, Common)
    def b_pizza_corner(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        X0, X1, Y0, Y1 = -2.2, 3.05, -2.8, 0.5
        ZB, ZT, ZP = 0.85, 3.0, 4.1                      # brick base course top, eave, parapet top
        K.plinth(base, X0, X1, Y0, Y1, G, ZB, "brick", out=0.05)
        K.walls(base, X0, X1, Y0, Y1, ZB - 0.05, ZT, "siding_cream")
        # low gable roof running back from behind the false front (snow reads on it from the street)
        K.gable_roof(base, (X0 + X1) / 2, (Y0 + Y1) / 2 - 0.2, (Y1 - Y0) - 0.4, X1 - X0, ZT, 0.95, axis="y",
                     over=0.28, ext=0.2, t=0.2, roof="roof_charcoal", fill="siding_cream")
        # brick false front with a white cornice and a raised centre step that carries the sign
        base.bounds(X0 - 0.08, X1 + 0.08, Y1 - 0.12, Y1 + 0.16, ZT - 0.1, ZP, "brick")
        base.bounds(X0 - 0.16, X1 + 0.16, Y1 - 0.16, Y1 + 0.26, ZP, ZP + 0.13, "trim_white")
        SX = (X0 + X1) / 2
        base.bounds(SX - 1.05, SX + 1.05, Y1 - 0.12, Y1 + 0.16, ZP + 0.13, ZP + 0.5, "brick")
        base.bounds(SX - 1.12, SX + 1.12, Y1 - 0.16, Y1 + 0.24, ZP + 0.5, ZP + 0.6, "trim_white")
        base.bounds(X0 - 0.08, X1 + 0.08, Y1 + 0.1, Y1 + 0.2, ZT - 0.1, ZT, "trim_white")       # sign band edge
        # the pizza-disc sign: crust + cheese with one slice pulled out, pepperoni, on two posts
        C = Vector((SX, Y1 + 0.42, ZP + 1.55))
        Rd = rot_xyz(x=-90)                                    # local z -> world +Y (faces the street), local y -> down
        M = Matrix.Translation(C) @ Rd.to_4x4()
        RAD = 0.92
        base.prism(pacman(0, 0, RAD, 42, 338, 10), 0.0, 0.14, "shingle_honey", M)
        base.prism(pacman(0, 0, RAD - 0.16, 42, 338, 10), 0.14, 0.19, "flower_yellow", M)
        off = Vector((math.cos(math.radians(10)) * 0.2, math.sin(math.radians(10)) * 0.2, 0.08))
        M2 = M @ Matrix.Translation(off)
        base.prism(pacman(0, 0, RAD, -16, 36, 3), 0.0, 0.14, "shingle_honey", M2)
        base.prism(pacman(0, 0, RAD - 0.16, -16, 36, 3), 0.14, 0.19, "flower_yellow", M2)
        for a, d in ((80, 0.42), (150, 0.5), (215, 0.28), (275, 0.52), (330, 0.4), (10, 0.55)):
            p = (math.cos(math.radians(a)) * d, math.sin(math.radians(a)) * d)
            o = M2 if a == 10 else M
            base.cyl(o @ Vector((p[0], p[1], 0.17)), 0.12, 0.05, "door_red", sides=4, R=Rd)
        for dx in (-0.55, 0.55):
            base.bounds(SX + dx - 0.06, SX + dx + 0.06, Y1 + 0.16, Y1 + 0.3, ZP + 0.6, ZP + 1.3, "metal")
        # striped awning over the whole shopfront
        n = 8
        AX0, AX1 = X0 - 0.06, X1 + 0.06
        prof = [(Y1, 3.0), (Y1 + 1.05, 2.5), (Y1 + 1.05, 2.27), (Y1 + 0.97, 2.27), (Y1 + 0.97, 2.44), (Y1, 2.88)]
        for i in range(n):
            xa = AX0 + (AX1 - AX0) * i / n
            xb = AX0 + (AX1 - AX0) * (i + 1) / n
            base.prism_x(prof, xa, xb, "door_red" if i % 2 == 0 else "trim_white")
        # shopfront: display window, glass door, walk-up counter window with a wooden counter
        K.window(base, lit, "front", Y1, 1.75, 1.62, 2.0, 1.3, style="picture", sill=True, head=False)
        DX = -0.05
        base.bounds(DX - 0.6, DX + 0.6, Y1, Y1 + 0.4, G - 0.02, 0.42, "stone_light")
        K.door(base, lit, "front", Y1, DX, 0.42, w=0.92, h=1.95, mat="door_teal", lights=3, head=False,
               mullions=False, knob=None)
        K.window(base, lit, "front", Y1, -1.4, 1.8, 0.95, 0.95, style="single", sill=False, head=False)
        base.bounds(-1.95, -0.85, Y1, Y1 + 0.42, 1.22, 1.3, "porch_wood")
        # sides
        K.window(base, lit, "left", -X0, -1.25, 1.75, 0.85, 1.0, style="single", sill=False, head=False)
        K.window(base, lit, "right", X1, 1.0, 1.75, 1.2, 1.0, style="single", sill=False, head=False)
        # brick bread oven in the side yard: stone stand, dome, mouth (glows), flue
        OX, OY = -2.92, -0.1
        base.bounds(OX - 0.55, OX + 0.55, OY - 0.6, OY + 0.5, G - 0.02, 0.72, "stone_light")
        base.ico((OX, OY - 0.05, 0.72), 0.52, "brick", sub=1, scale_=(1.0, 1.05, 0.95))
        base.bounds(OX - 0.27, OX + 0.27, OY + 0.2, OY + 0.62, 0.72, 1.12, "brick")
        lit.bounds(OX - 0.17, OX + 0.17, OY + 0.62, OY + 0.65, 0.76, 1.02, "lit")
        base.cyl((OX, OY - 0.25, 1.05), 0.09, 0.85, "metal", sides=5)
        # forecourt paving, step, yard
        base.bounds(-2.4, 3.35, Y1, Y1 + 1.95, G - 0.02, G + 0.04, "path_stone")
        K.porch_steps(base, DX, Y1 + 0.4, 0.42, w=1.0, n=1, z_ground=G)
        K.stepping_stones(base, [(DX, Y1 + 2.45), (DX + 0.05, Y1 + 2.75, 8)], z=G, chamfer=0)
        K.shrub(base, -2.9, 3.05, G, 0.4, sub=1)
        K.shrub(base, 2.9, 3.0, G, 0.4, sub=1)
        K.shrub(base, 1.9, 3.15, G, 0.32, sub=1)
        K.shrub(base, -2.85, -2.7, G, 0.45, sub=1)
        # stage 2: two bistro tables and a parasol
        bistro(ex, 2.45, Y1 + 1.15, G + 0.04)
        bistro(ex, 1.05, Y1 + 1.25, G + 0.04)
        ex.cyl((2.45, Y1 + 1.15, G + 0.66), 0.03, 1.05, "metal", sides=4)
        ex.cone((2.45, Y1 + 1.15, G + 1.55), 0.85, 0.36, "shutter_green", sides=8, under="trim_white")
        # stage 3: the cook at the counter window (white shirt, chef hat, red apron)
        K.resident(res, (-1.4, Y1 + 0.75, G + 0.04), shirt="trim_white", hat="trim_white", apron="door_red", s=0.62,
                   detail=False)

    # ================================================================== round 2 (worker BA2) local pieces
    def strut(b, p0, p1, t, mat, sides=None):
        """square bar (box, 12 tris; or a `sides`-gon cylinder) from p0 to p1"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        R = d.to_track_quat("Z", "Y").to_matrix()
        if sides:
            return b.cyl(p0, t / 2, d.length, mat, sides=sides, R=R)
        return b.box((p0 + p1) / 2, (t, t, d.length), mat, R)

    def disc(b, c, r, depth, mat, sides=10, R=None, scale_=(1, 1, 1)):
        """flat disc whose face looks along R's +Z (default: rot_xyz(x=-90) = faces the street, +Y)"""
        R = R if R is not None else rot_xyz(x=-90)
        return b.cyl(c, r, depth, mat, sides=sides, R=R, scale_=scale_)

    def awning(b, x0, x1, y1, z_top, z_low, depth, n, mats):
        """striped shop awning off the wall plane y1: n stripes alternating `mats`"""
        prof = [(y1, z_top), (y1 + depth, z_low), (y1 + depth, z_low - 0.22), (y1 + depth - 0.08, z_low - 0.22),
                (y1 + depth - 0.08, z_low - 0.06), (y1, z_top - 0.12)]
        for i in range(n):
            xa = x0 + (x1 - x0) * i / n
            xb = x0 + (x1 - x0) * (i + 1) / n
            b.prism_x(prof, xa, xb, mats[i % len(mats)])

    # ================================================================== Playground Park (Park, Common)
    def b_playground(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        # swing frame, back-left: two A-frames and a top beam, two seats on chains
        SY, ZB = -2.15, 2.75
        for x in (-2.95, 0.15):
            for dy in (-0.62, 0.62):
                strut(base, (x, SY + dy, G), (x, SY, ZB), 0.13, "door_teal")
        base.bounds(-3.05, 0.25, SY - 0.07, SY + 0.07, ZB - 0.12, ZB + 0.04, "door_teal")
        SEATS = (-2.05, -0.75)
        for i, x in enumerate(SEATS):
            for dx in (-0.22, 0.22):
                base.bounds(x + dx - 0.025, x + dx + 0.025, SY - 0.025, SY + 0.025, 0.86, ZB - 0.12, "metal")
            base.bounds(x - 0.3, x + 0.3, SY - 0.14, SY + 0.14, 0.8, 0.88, "door_red" if i == 0 else "flower_yellow")
        # bark / sand pad under the swings
        base.bounds(-3.1, 0.3, SY - 0.75, SY + 0.75, G - 0.02, G + 0.03, "path_stone")
        # slide tower, back-right: four posts, deck, half walls, a little roof; ladder on the right, slide to the front
        TX0, TX1, TY0, TY1, ZD, ZT = 1.45, 2.65, -2.85, -1.65, 1.45, 2.65
        for x in (TX0, TX1):
            for y in (TY0, TY1):
                base.bounds(x - 0.07, x + 0.07, y - 0.07, y + 0.07, G, ZT, "trim_white")
        base.bounds(TX0 - 0.05, TX1 + 0.05, TY0 - 0.05, TY1 + 0.05, ZD - 0.1, ZD, "porch_wood")
        base.bounds(TX0, TX1, TY0 - 0.04, TY0 + 0.04, ZD, ZD + 0.55, "door_red")             # back half wall
        base.bounds(TX0 - 0.04, TX0 + 0.04, TY0, TY1, ZD, ZD + 0.55, "door_red")             # left half wall
        K.gable_roof(base, (TX0 + TX1) / 2, (TY0 + TY1) / 2, TY1 - TY0, TX1 - TX0, ZT, 0.75, axis="y", over=0.22,
                     ext=0.18, t=0.12, roof="roof_slate", fill="shingle_honey")
        for z in (0.55, 0.95):                                                                  # ladder (right)
            base.bounds(TX1 + 0.02, TX1 + 0.1, TY0 + 0.25, TY1 - 0.25, z - 0.03, z + 0.03, "trim_white")
        prof = [(TY1, ZD), (TY1 + 0.25, ZD), (1.05, G + 0.2), (1.3, G + 0.2), (1.3, G + 0.1), (1.05, G + 0.1),
                (TY1 + 0.25, ZD - 0.1), (TY1, ZD - 0.1)]
        SX0, SX1 = 1.75, 2.35
        base.prism_x(prof, SX0, SX1, "flower_yellow")
        for xa, xb in ((SX0 - 0.06, SX0), (SX1, SX1 + 0.06)):                                  # chute side rails
            rail = [(TY1 + 0.25, ZD), (1.05, G + 0.2), (1.05, G + 0.38), (TY1 + 0.25, ZD + 0.2)]
            base.prism_x(rail, xa, xb, "flower_yellow")
        # sandbox, front-left: timber frame + sand
        BX0, BX1, BY0, BY1 = -2.95, -1.35, 0.35, 1.85
        base.bounds(BX0, BX1, BY0, BY0 + 0.12, G, G + 0.22, "porch_wood")
        base.bounds(BX0, BX1, BY1 - 0.12, BY1, G, G + 0.22, "porch_wood")
        base.bounds(BX0, BX0 + 0.12, BY0 + 0.12, BY1 - 0.12, G, G + 0.22, "porch_wood")
        base.bounds(BX1 - 0.12, BX1, BY0 + 0.12, BY1 - 0.12, G, G + 0.22, "porch_wood")
        base.bounds(BX0 + 0.12, BX1 - 0.12, BY0 + 0.12, BY1 - 0.12, G, G + 0.13, "shingle_honey")
        base.ico((BX0 + 0.55, BY0 + 0.6, G + 0.13), 0.22, "shingle_honey", sub=1, scale_=(1, 1, 0.5))   # sand heap
        # trees: a tall one at the back (the height) and a maple at the front-right corner
        K.small_tree(base, 0.75, -2.6, G, h=4.6, r=0.85)
        K.maple_tree(base, 2.85, 2.55, G, h=3.3, r=0.72)
        # pickets on the street side only (gate gap on the path), low hedges on the two sides
        GX = -0.35
        K.picket_fence(base, -3.3, 3.3, 3.32, z=G, h=0.62, n=12, gap_at=GX, gap_w=1.0)
        K.hedge(base, -3.45, -3.1, -3.0, 2.95, z=G, h=0.42)
        K.hedge(base, 3.1, 3.45, -0.9, 1.7, z=G, h=0.42)
        base.bounds(GX - 0.45, GX + 0.45, 0.6, 3.6, G - 0.02, G + 0.04, "path_stone")         # path from the gate
        # stage 1: two low lamp posts at the gate
        for x in (GX - 0.75, GX + 0.75):
            K.post_lantern(base, lit, x, 2.95, z=G, h=1.25, s=0.9)
        # stage 2: a seesaw and a bench
        SSY = 1.95
        ex.bounds(1.05, 1.35, SSY - 0.1, SSY + 0.1, G, G + 0.32, "door_red")
        ex.box((1.2, SSY, G + 0.36), (2.1, 0.22, 0.07), "door_teal", rot_xyz(y=9))
        for x in (0.33, 2.07):
            zt = G + 0.36 + (1.2 - x) * math.tan(math.radians(9))
            ex.bounds(x - 0.04, x + 0.04, SSY - 0.12, SSY + 0.12, zt, zt + 0.3, "flower_yellow")
        ex.bounds(-3.05, -2.65, -0.85, 0.15, G, G + 0.36, "porch_wood")                       # bench seat
        ex.bounds(-3.12, -3.02, -0.85, 0.15, G + 0.3, G + 0.75, "porch_wood")                 # bench back
        ex.cyl((BX1 - 0.45, BY1 - 0.5, G + 0.13), 0.1, 0.16, "door_red", sides=5, r2=0.13)    # sand bucket
        # stage 3: a child on the left swing
        K.resident(res, (SEATS[0], SY + 0.02, 0.66), shirt="door_red", s=0.46, detail=False)

    # ================================================================== Corner Pet Shop (Shop, Rare)
    def b_pet_shop(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        X0, X1, Y0, Y1 = -2.6, 2.6, -2.55, 0.75
        Z1, Z2 = 3.0, 5.45                                         # floor line, eave
        K.plinth(base, X0, X1, Y0, Y1, G, 0.5, "stone_light", out=0.06)
        # the wall box top and the gable infill slopes are hidden under the roof; they carry the roof colour, so the
        # snow rule (tools/snow_palettes.py counts every up-facing Base face above 2.2 studs) sees the roof it shows
        base.prism([(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)], 0.45, Z2, "siding_sage", top="roof_slate")
        K.belt(base, X0, X1, Y0, Y1, Z1, h=0.16, out=0.05)
        RISE = 2.35
        K.gable_roof(base, 0.0, (Y0 + Y1) / 2, Y1 - Y0, X1 - X0, Z2, RISE, axis="y", over=0.32, ext=0.3,
                     t=0.2, roof="roof_slate", fill=None)
        Mg = Matrix.Translation((0.0, (Y0 + Y1) / 2, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z")
        hw = (X1 - X0) / 2
        base.prism_x([(-hw, Z2 - 0.02), (hw, Z2 - 0.02), (0, Z2 + RISE - 0.12)], -(Y1 - Y0) / 2, (Y1 - Y0) / 2,
                     "siding_sage", Mg, edge_mats=["siding_sage", "roof_slate", "roof_slate"], cap="siding_sage")
        K.chimney(base, 1.55, -1.75, 5.6, 8.75, w=0.65, d=0.65, mat="brick", cap="stone_dark", pot=False)
        # the paw-print disc sign in the front gable (no text)
        SC = Vector((0.0, Y1 + 0.32 + 0.04, 6.45))
        disc(base, SC - Vector((0, 0.06, 0)), 0.86, 0.1, "door_teal", sides=10)
        disc(base, SC, 0.74, 0.08, "trim_white", sides=10)
        disc(base, SC + Vector((0, 0.06, -0.12)), 0.27, 0.06, "wood_dark", sides=8, scale_=(1.2, 0.95, 1))
        for ax, az in ((-0.36, 0.13), (-0.13, 0.33), (0.13, 0.33), (0.36, 0.13)):
            disc(base, SC + Vector((ax, 0.06, az + 0.02)), 0.115, 0.06, "wood_dark", sides=6)
        # open display bay (left of the door): cheeks, plinth ledge, header, lit back panel; a fish tank and a dog bed
        BX0, BX1, BD, BZ = -2.4, 0.45, 0.75, 2.45
        base.bounds(BX0, BX0 + 0.16, Y1, Y1 + BD, 0.45, BZ, "trim_white")
        base.bounds(BX1 - 0.16, BX1, Y1, Y1 + BD, 0.45, BZ, "trim_white")
        base.bounds(BX0, BX1, Y1, Y1 + BD, G, 0.75, "stone_light")
        base.bounds(BX0 - 0.04, BX1 + 0.04, Y1, Y1 + BD + 0.04, BZ - 0.22, BZ, "trim_white")
        base.bounds(BX0 + 0.16, BX1 - 0.16, Y1, Y1 + 0.04, 0.75, BZ - 0.22, "glass_dark")
        lit.bounds(BX0 + 0.2, BX1 - 0.2, Y1 + 0.04, Y1 + 0.07, 0.8, BZ - 0.27, "lit")
        TK = (-1.95, -0.85)                                          # fish tank on a little stand
        base.bounds(TK[0] + 0.05, TK[1] - 0.05, Y1 + 0.2, Y1 + 0.6, 0.75, 1.0, "wood_dark")
        base.bounds(TK[0], TK[1], Y1 + 0.18, Y1 + 0.62, 1.0, 1.72, "glass_light")
        base.bounds(TK[0] + 0.08, TK[0] + 0.14, Y1 + 0.3, Y1 + 0.5, 1.0, 1.45, "hedge")       # weed
        base.bounds(TK[0] + 0.5, TK[0] + 0.56, Y1 + 0.3, Y1 + 0.5, 1.0, 1.32, "hedge")
        base.box((TK[0] + 0.32, Y1 + 0.63, 1.48), (0.24, 0.04, 0.13), "maple")                # fish
        base.box((TK[0] + 0.78, Y1 + 0.63, 1.24), (0.2, 0.04, 0.11), "flower_yellow")
        base.bounds(TK[0] - 0.02, TK[1] + 0.02, Y1 + 0.16, Y1 + 0.64, 1.72, 1.78, "metal")      # lid
        base.cyl((-0.15, Y1 + 0.4, 0.75), 0.42, 0.17, "door_red", sides=8)                   # dog bed
        base.cyl((-0.15, Y1 + 0.4, 0.75), 0.3, 0.2, "shirt", sides=8)                        # cushion
        # door + a window on the right of the shopfront
        K.door(base, lit, "front", Y1, 1.15, 0.45, w=0.88, h=1.95, mat="door_navy", lights=3, head=False,
               mullions=False, knob=None)
        base.bounds(0.6, 1.7, Y1, Y1 + 0.35, G - 0.02, 0.45, "stone_light")
        K.window(base, lit, "front", Y1, 2.12, 1.7, 0.5, 1.15, style="single", sill=False, head=False)
        awning(base, -2.55, 2.55, Y1, 3.12, 2.72, 1.0, 9, ("door_teal", "trim_white"))
        # flat above: two windows, a round window in the gable; side windows
        for u in (-1.45, 1.45):
            K.window(base, lit, "front", Y1, u, 4.2, 0.9, 1.1, style="dh", head=True)
        for side, dist in (("left", -X0), ("right", X1)):
            K.window(base, lit, side, dist, -0.85, 1.7, 0.85, 1.05, style="single", sill=False, head=False)
            K.window(base, lit, side, dist, -0.85, 4.2, 0.85, 1.05, style="single", sill=False, head=False)
        K.wall_lantern(base, lit, "front", Y1, 1.85, 2.2, s=0.85)
        # forecourt paving, step, shrubs, a small tree at the back-left
        base.bounds(-2.9, 2.9, Y1, Y1 + 2.0, G - 0.02, G + 0.04, "path_stone")
        base.bounds(0.7, 1.6, Y1 + 2.0, 3.6, G - 0.02, G + 0.04, "path_stone")
        K.shrub(base, -2.85, 3.05, G, 0.42, sub=1)
        K.shrub(base, 2.85, 3.05, G, 0.4, sub=1)
        K.shrub(base, -2.95, -0.9, G, 0.42, sub=1)
        # stage 2: water bowl, a cat on the right upper sill, two planters by the door
        ex.cyl((0.55, Y1 + 0.75, G + 0.04), 0.17, 0.08, "door_navy", sides=8)
        ex.cyl((0.55, Y1 + 0.75, G + 0.06), 0.12, 0.07, "glass_light", sides=8)
        CX, CZ = 1.45, 3.56
        ex.box((CX, Y1 + 0.24, CZ + 0.12), (0.42, 0.2, 0.22), "maple")                     # cat body
        ex.box((CX - 0.24, Y1 + 0.27, CZ + 0.3), (0.2, 0.18, 0.18), "maple")                # head
        for dx in (-0.06, 0.06):
            ex.cone((CX - 0.24 + dx, Y1 + 0.27, CZ + 0.39), 0.05, 0.1, "maple_dark", sides=3)
        ex.box((CX + 0.27, Y1 + 0.24, CZ + 0.24), (0.06, 0.06, 0.32), "maple_dark", rot_xyz(y=-25))   # tail
        for x in (0.62, 2.0):
            ex.cyl((x, Y1 + 0.45, G + 0.04), 0.2, 0.32, "brick", sides=6, r2=0.24)
            ex.ico((x, Y1 + 0.45, G + 0.5), 0.22, "flower_pink" if x < 1 else "flower_lilac", sub=1)
        # stage 3: shopkeeper with a puppy
        K.resident(res, (2.25, Y1 + 1.15, G + 0.04), shirt="door_teal", apron="trim_white", s=0.62, detail=False)
        PX, PY = 1.55, Y1 + 1.35
        res.box((PX, PY, G + 0.28), (0.36, 0.2, 0.17), "shingle_honey")                    # puppy body
        res.box((PX - 0.2, PY + 0.02, G + 0.42), (0.2, 0.19, 0.18), "shingle_honey")       # head
        res.box((PX - 0.3, PY + 0.02, G + 0.38), (0.08, 0.12, 0.08), "wood_dark")         # nose
        res.box((PX - 0.18, PY + 0.02, G + 0.48), (0.08, 0.26, 0.12), "wood_dark")        # ears
        res.box((PX, PY, G + 0.12), (0.3, 0.16, 0.16), "wood_dark")                       # legs
        res.box((PX + 0.22, PY, G + 0.38), (0.05, 0.05, 0.16), "shingle_honey", rot_xyz(y=30))

    # ================================================================== Little Ball Field (Park, Rare)
    def b_ball_field(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        HX, HY = 2.15, -2.15                     # home plate (back-right); the diamond opens to the front-left
        D = 3.05
        B1, B2, B3 = (HX, HY + D), (HX - D, HY + D), (HX - D, HY)
        o, i_ = 0.4, 0.35
        dirt = [(HX + o, HY - o), (HX + o, HY + D + o), (HX - D - o, HY + D + o), (HX - D - o, HY - o)]
        base.prism(dirt, G - 0.02, G + 0.02, "shingle_honey")
        grass = [(HX - i_, HY + i_), (HX - i_, HY + D - i_), (HX - D + i_, HY + D - i_), (HX - D + i_, HY + i_)]
        base.prism(grass, G + 0.02, G + 0.035, "lawn")
        MX, MY = HX - D / 2, HY + D / 2
        base.cyl((MX, MY, G + 0.02), 0.42, 0.06, "shingle_honey", sides=8)                 # pitcher's mound
        base.bounds(MX - 0.12, MX + 0.12, MY - 0.03, MY + 0.03, G + 0.08, G + 0.1, "trim_white")
        for bx, by in (B1, B2, B3):                                                      # base pads
            base.box((bx, by, G + 0.06), (0.3, 0.3, 0.07), "trim_white", rot_xyz(z=45))
        base.prism(K.ngon_pts(HX, HY, 0.2, 5, rot=-45), G + 0.02, G + 0.06, "trim_white")   # home plate
        # foul lines out past first and third
        base.bounds(HX - 0.04, HX + 0.04, B1[1] + o, 3.45, G, G + 0.03, "trim_white")
        base.bounds(-3.45, B3[0] - o, HY - 0.04, HY + 0.04, G, G + 0.03, "trim_white")
        # backstop behind home: post and rail with a few thin wires (no see-through mesh)
        PZ = 3.1
        posts = [(3.25, -0.75), (3.25, -3.25), (0.75, -3.25)]
        for x, y in posts:
            base.cyl((x, y, G), 0.07, PZ - G, "metal", sides=4)
        for (ax, ay), (bx, by) in ((posts[0], posts[1]), (posts[1], posts[2])):
            for z, t in ((PZ - 0.04, 0.08), (0.55, 0.08), (1.2, 0.035), (1.85, 0.035), (2.5, 0.035)):
                strut(base, (ax, ay, z), (bx, by, z), t, "metal")
        # small bleacher behind the third-base line (faces the field / the street)
        prof = [(-3.3, G), (-2.45, G), (-2.45, G + 0.32), (-2.73, G + 0.32), (-2.73, G + 0.62), (-3.0, G + 0.62),
                (-3.0, G + 0.92), (-3.3, G + 0.92)]
        base.prism_x(prof, -2.7, -0.15, "concrete", edge_mats=["concrete", "concrete", "porch_wood", "concrete",
                                                              "porch_wood", "concrete", "porch_wood", "concrete"])
        # roofed dugout bench along the first-base side, open to the field
        DX0, DX1, DY0, DY1 = 2.6, 3.4, -0.35, 2.25
        base.bounds(DX1 - 0.14, DX1, DY0, DY1, G, 1.75, "brick")
        for y in (DY0, DY1 - 0.12):
            base.bounds(DX0 + 0.1, DX1, y, y + 0.12, G, 1.75, "brick")
        base.prism_y([(DX0 - 0.1, 1.72), (DX1 + 0.08, 1.98), (DX1 + 0.08, 2.1), (DX0 - 0.1, 1.84)], DY0 - 0.1,
                     DY1 + 0.1, "roof_charcoal", edge_mats=["wood_dark", "trim_white", "roof_charcoal", "trim_white"],
                     cap="trim_white")
        base.bounds(DX1 - 0.5, DX1 - 0.14, DY0 + 0.15, DY1 - 0.15, G, G + 0.42, "porch_wood")
        # the field-light pole (the height): back-left corner, lamp bank turned to the field
        LX, LY, LZ = -2.8, -2.8, 9.25
        base.cyl((LX, LY, G), 0.13, LZ - G, "metal", sides=6, r2=0.09)
        R = rot_xyz(z=-45)
        M = Matrix.Translation((LX, LY, LZ)) @ R.to_4x4()
        base.box(M @ Vector((0, 0.0, 0.0)), (1.5, 0.16, 0.08), "metal", R)
        base.box(M @ Vector((0, -0.02, 0.45)), (1.5, 0.2, 0.95), "metal", R)
        for cx in (-0.48, 0.0, 0.48):
            for cz in (0.22, 0.68):
                lit.box(M @ Vector((cx, 0.1, cz)), (0.38, 0.04, 0.34), "lit", R)
        K.small_tree(base, -3.0, 0.55, G, h=3.0, r=0.6, second=False)
        K.shrub(base, 0.2, 3.1, G, 0.38, sub=1)
        # stage 2: a blank scoreboard frame with yellow squares (no digits) over the bleacher, a bat rack
        SBX0, SBX1, SBY = -2.65, -0.85, -3.3
        for x in (SBX0 + 0.15, SBX1 - 0.15):
            ex.bounds(x - 0.06, x + 0.06, SBY - 0.06, SBY + 0.06, G, 2.3, "metal")
        ex.bounds(SBX0, SBX1, SBY - 0.05, SBY + 0.08, 2.15, 3.35, "shutter_green")
        for k in range(4):
            for zz in (2.48, 2.95):
                cx = SBX0 + 0.3 + k * (SBX1 - SBX0 - 0.6) / 3
                ex.bounds(cx - 0.13, cx + 0.13, SBY + 0.08, SBY + 0.11, zz - 0.13, zz + 0.13, "flower_yellow")
        ex.bounds(2.55, 2.65, 2.55, 3.2, G, G + 0.75, "porch_wood")                       # bat rack
        for y in (2.68, 2.88, 3.08):
            ex.box((2.68, y, G + 0.42), (0.06, 0.06, 0.62), "wood_dark", rot_xyz(y=-12))
        ex.cyl((2.0, 3.1, G), 0.2, 0.3, "door_navy", sides=6)                             # ball bucket
        ex.ico((2.0, 3.1, G + 0.32), 0.14, "trim_white", sub=1)
        # stage 3: the batter beside home plate, facing the pitcher, bat up
        Rb = rot_xyz(z=45)
        bp = Vector((HX - 0.15, HY - 0.5, G + 0.02))
        K.resident(res, bp, R=Rb, shirt="door_red", hat="door_navy", s=0.62, wave=False, detail=False)
        res.box(bp + Rb @ Vector((0.32, -0.12, 1.15)), (0.07, 0.07, 0.7), "porch_wood", Rb @ rot_xyz(y=35))

    BUILD_FN = {"sb_pizza_corner": b_pizza_corner, "sb_playground": b_playground, "sb_pet_shop": b_pet_shop,
                "sb_ball_field": b_ball_field}

    # ================================================================== BA render helpers (shared with contemporary)
    SNOW_GROUND = (224, 232, 244)          # World.luau SNOW.groundColor (the street's open ground while it snows)
    CELL = 8.0                             # one plot cell (studs)

    def lin(rgb):
        return tuple(K._srgb_to_lin(c) for c in rgb)

    def snow_scene(name, res, night=False):
        sc = K.new_render_scene(name, res, night=night)
        fl = [o for o in sc.collection.objects if o.name.startswith(name + "_floor")][0]
        fl.data.materials[0] = K.flat_material("hac_snow_ground", lin(SNOW_GROUND))
        return sc

    def cell_outline(sc, x, y, rz=0.0, half=CELL / 2, w=0.1):
        """one-cell outline: a thin dark frame flush with the ground (render aid only)"""
        h0, h1 = half - w / 2, half + w / 2
        V, F = [], []
        for (ax, ay, bx, by) in ((-h1, -h1, h1, -h0), (-h1, h0, h1, h1), (-h1, -h0, -h0, h0), (h0, -h0, h1, h0)):
            k = len(V)
            V += [(ax, ay, 0.012), (bx, ay, 0.012), (bx, by, 0.012), (ax, by, 0.012)]
            F.append((k, k + 1, k + 2, k + 3))
        me = bpy.data.meshes.new("cell")
        me.from_pydata(V, [], F)
        me.materials.append(K.flat_material("hac_cell_line", (0.06, 0.09, 0.16)))
        ob = bpy.data.objects.new("cell", me)
        ob.location = (x, y, 0)
        ob.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(ob)
        return ob

    def palette_image():
        imgs = [i for i in bpy.data.images if i.name.endswith("_palette.png")]
        assert len(imgs) == 1, [i.name for i in bpy.data.images]
        return imgs[0]

    class SnowPalette:
        """swap the palette texture for its snowy twin while rendering (what World.luau does to the Base mesh)"""
        def __init__(self, snow_png):
            self.snow, self.img = snow_png, palette_image()

        def __enter__(self):
            self.orig = self.img.filepath
            if self.snow:
                self.img.filepath = self.snow
                self.img.reload()

        def __exit__(self, *a):
            if self.snow:
                self.img.filepath = self.orig
                self.img.reload()

    def load_obj_building(bid, objpath):
        """an EXISTING building from its exported OBJ (Roblox axes baked back), materials re-pointed at the palette
        materials so it renders with the same texture (and the same snow swap)"""
        if bid in bpy.data.collections:
            return
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=objpath, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new(bid)
        for ob in new:
            ob.data.transform(ob.matrix_basis)
            ob.matrix_basis = Matrix.Identity(4)
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
            for slot in ob.material_slots:
                if slot.material:
                    nm = slot.material.name.split(".")[0]
                    if nm in bpy.data.materials and nm in K.PIDX:
                        slot.material = bpy.data.materials[nm]
            grp = "Base"
            for g in ("stage1_lights", "stage2_extras", "stage3_resident"):
                if ob.name.split(".")[0].endswith(g):
                    grp = g
            ob["hac_group"] = grp
            ob["hac_rest_loc"] = [0.0, 0.0, 0.0]

    def np_load(p):
        import numpy as np
        img = bpy.data.images.load(p, check_existing=False)
        a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        a = a.reshape(img.size[1], img.size[0], 4)
        bpy.data.images.remove(img)
        return a

    def np_save(a, dst):
        out = bpy.data.images.new("ba_out", a.shape[1], a.shape[0], alpha=False)
        out.pixels.foreach_set(a.ravel())
        out.filepath_raw = dst
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return dst

    def stitch(paths, dst, axis=1, remove=False):
        """axis 1: left to right; axis 0: top to bottom (Blender rows run bottom-up, so the list is reversed)"""
        import numpy as np
        arrs = [np_load(p) for p in paths]
        if axis == 0:
            w = max(a.shape[1] for a in arrs)
            arrs = [np.pad(a, ((0, 0), (0, w - a.shape[1]), (0, 0)), constant_values=1.0) for a in arrs][::-1]
        else:
            h = max(a.shape[0] for a in arrs)
            arrs = [np.pad(a, ((h - a.shape[0], 0), (0, 0), (0, 0)), constant_values=1.0) for a in arrs]
        np_save(np.concatenate(arrs, axis=axis), dst)
        if remove:
            for p in paths:
                os.remove(p)
        return dst

    # game camera: about 30-60 studs, 3/4 view (FREEBUILD_PASS 4). These stills are a crop of the view from 40 studs
    GAME_DIST, GAME_ELEV, GAME_AZ = 40.0, 34.0, -32.0

    def game_still(bid, path, include=None, night=False, snow_png=None, height=6.0, res=(1100, 1000), span=17.0):
        sc = snow_scene("ba_still", res, night=night)
        cell_outline(sc, 0, 0)
        K.place_copy(sc, bid, 0, 0, 0, include)
        lens = 36.0 * GAME_DIST / span
        K.persp_camera(sc, (0, 0, height * 0.42), GAME_DIST, GAME_ELEV, GAME_AZ, lens=lens)
        with SnowPalette(snow_png):
            K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def stills(bid, prefix, height, snow_png=None):
        """star 1 (Base + lights), star 3 (all four parts), night (all), [+ snow palette]; also one strip"""
        views = [("star1", {"Base", "stage1_lights"}, False, None), ("star3", None, False, None),
                 ("night", None, True, None)]
        if snow_png:
            views.append(("star3_snowroof", None, False, snow_png))
        out = []
        for tag, inc, night, snow in views:
            p = os.path.join(EVID, "%s_%s.png" % (prefix, tag))
            game_still(bid, p, inc, night, snow, height)
            out.append(p)
        strip = stitch(out, os.path.join(EVID, "%s_strip.png" % prefix))
        return out + [strip]

    def lineup_row(entries, path, include=None, night=False, snow_png=None, spacing=9.6, rz=32.0, elev=24.0,
                   res=None, zc=5.2, ortho=None):
        n = len(entries)
        sc = snow_scene("ba_lineup", res or (620 * n, 1150), night=night)
        xs = [i * spacing for i in range(n)]
        for i, (bid, text) in enumerate(entries):
            x = xs[n - 1 - i]
            cell_outline(sc, x, 0, rz)
            K.place_copy(sc, bid, x, 0, rz, include)
            if text:
                K.label(sc, text, x, 9.9, elev, 0.72, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, zc, elev, ortho or (spacing * n + 2.5))
        with SnowPalette(snow_png):
            K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def sheet(entries, path, snow_png=None, **kw):
        """day (all stars) / night / [snowy roofs] rows of the same line-up, stacked"""
        rows = [lineup_row(entries, path + ".day.png", **kw),
                lineup_row([(b, "") for b, t in entries], path + ".night.png", night=True, **kw)]
        if snow_png:
            rows.append(lineup_row([(b, "") for b, t in entries], path + ".snow.png", snow_png=snow_png, **kw))
        return stitch(rows, path, axis=0, remove=True)

    # ================================================================== build / stats / snow measure
    def build():
        return K.build_buildings("hac_suburban_v2", BUILDINGS, BUILD_FN, palette_path=K.PALETTE_PATH)

    def stats(info):
        st, ok = K.building_stats(info, BUILDINGS, tag="suburban_v2", verbose=True)
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            good = st[bid]["tris"] <= CEILING[rar] and lo <= h <= hi and st[bid]["parts"] == 4
            st[bid].update({"ceiling": CEILING[rar], "themeAvg": THEME_AVG[rar], "band": [lo, hi], "okV2": good})
            ok = ok and good
            print("[suburban_v2] %-18s %s tris %d / ceiling %d (theme avg %.0f)  height %.2f band %s  %s" % (
                bid, rar, st[bid]["tris"], CEILING[rar], THEME_AVG[rar], h, BANDS[rar], "OK" if good else "FAIL"))
        return st, ok

    def snow_measure(info):
        """roof-colour area on the Base (sq studs) split into roof-like (normal.z >= 0.3) and wall-like faces:
        tools/snow_palettes.py's rule is >= 30 % cover of the roof-like area and <= 5 sq studs of wall turning white"""
        out = {}
        for bid, objs in info.items():
            roof = wall = up = 0.0
            for ob, meta in objs:
                if meta["group"] != "Base":
                    continue
                me = ob.data
                for p in me.polygons:
                    nm = me.materials[p.material_index].name
                    a = p.area
                    if p.normal.z >= 0.3:
                        up += a
                    if nm in SNOW_COLS:
                        if p.normal.z >= 0.3:
                            roof += a
                        else:
                            wall += a
            out[bid] = {"snowRoofArea": round(roof, 2), "snowWallArea": round(wall, 2), "upArea": round(up, 2)}
            print("[suburban_v2] snow %s: roof colour on up faces %.2f sq studs, on walls %.2f (rule <= 5)" % (
                bid, roof, wall))
        return out

    def snow_rule(info):
        """round 2: tools/snow_palettes.py's own eligibility test, recomputed on the Base mesh (polygon centroid
        height = Roblox Y; FOOT scale is 1). Kept apart from snow_measure so the round-1 manifest entry is unchanged."""
        out = {}
        for bid, objs in info.items():
            roof = cover = wall = 0.0
            for ob, meta in objs:
                if meta["group"] != "Base":
                    continue
                me = ob.data
                for p in me.polygons:
                    nm = me.materials[p.material_index].name
                    if p.normal.z > 0.25 and p.center.z > SNOW_ROOF_Z:
                        roof += p.area
                        cover += p.area if nm in SNOW_COLS else 0.0
                    elif abs(p.normal.z) <= 0.25 and nm in SNOW_COLS:
                        wall += p.area
            frac = cover / roof if roof else 0.0
            ok = roof > 0 and frac >= SNOW_COVER_MIN and wall <= SNOW_WALL_MAX
            out[bid] = {"roofLikeArea": round(roof, 2), "cover": round(frac, 3), "wall": round(wall, 2),
                        "eligible": ok}
            print("[suburban_v2] snow rule %-16s cover %3.0f %% of %.1f sq studs, wall %.1f -> %s" % (
                bid, 100 * frac, roof, wall, "ELIGIBLE" if ok else "not eligible"))
        return out

    def green_share(info, green=GREEN_COLS, tag="suburban_v2"):
        """share of the lot plate seen from straight above that is green (Base + extras, ray casts on a 72 x 72
        grid over the 7.2 lot; the same method as round 1's contemporary Park measure)"""
        from mathutils.bvhtree import BVHTree
        out = {}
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
                    g += best[1] in green
            out[bid] = round(g / max(1, t), 3)
            print("[%s] %s: green share seen from above %.1f %%" % (tag, bid, 100 * out[bid]))
        return out

    def renders(st, tag="", rule=None, sheet_too=True):
        """round 2: stills + strip for the round-2 ids only (round-1 evidence stays as it is), and the r2 sheet
        with all four new buildings beside four existing ones (day / night / snowy roofs)"""
        snow = os.path.join(EXPORT, SNOW_FILE)
        if not os.path.exists(snow):
            snow = write_snow_palette(EXPORT, PALETTE_FILE, SNOW_FILE, SNOW_COLS)
        out = {}
        for bid in ROUND2:
            takes = bool(rule and rule[bid]["eligible"])
            out[bid] = stills(bid, "BA_r2_%s%s" % (bid, tag), st[bid]["height"], snow_png=snow if takes else None)
        if not sheet_too:
            return out
        refs = [("sb_porch_bungalow", "common"), ("sb_maple_ranch", "common"), ("sb_cape_cottage", "common"),
                ("sb_foursquare", "rare")]
        for bid, sub in refs:
            load_obj_building(bid, os.path.join(V1, sub, "obj", bid + ".obj"))
        names = {"sb_porch_bungalow": "Porchlight Bungalow\nCommon Home", "sb_maple_ranch": "Maple Ranch\nCommon Home",
                 "sb_cape_cottage": "Cape Cottage\nCommon Home", "sb_foursquare": "Craftsman Foursquare\nRare Home",
                 "sb_pizza_corner": "Pizza Corner (r1)\nCommon Shop", "sb_playground": "Playground Park (new)\nCommon Park",
                 "sb_pet_shop": "Corner Pet Shop (new)\nRare Shop", "sb_ball_field": "Little Ball Field (new)\nRare Park"}
        entries = [(b, names[b]) for b in PLANNED] + [(b, names[b]) for b, s in refs]
        out["sheet"] = sheet(entries, os.path.join(EVID, "BA_r2_sheet_suburban%s.png" % tag), snow_png=snow,
                             zc=4.9, res=(560 * len(entries), 1150))
        return out

    def main(mode, tag=""):
        setup()
        sc, info = build()
        st, ok = stats(info)
        sn = snow_measure(info)
        rule = snow_rule(info)
        gs = green_share({b: info[b] for b in info if dict((x[0], x[2]) for x in BUILDINGS)[b] == "Green"})
        for bid in gs:
            ok = ok and gs[bid] >= 0.5
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "objects")}
                                      for b in st}, "snow": sn, "snowRule": rule, "green": gs}
        if mode in ("look", "stills"):
            result["renders"] = renders(st, tag, rule, sheet_too=(mode == "look"))
            return result
        assert ok, "a building is over budget / ceiling / envelope / band / green share"
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, GEN)
        write_snow_palette(EXPORT, PALETTE_FILE, SNOW_FILE, SNOW_COLS)
        convert(sn, rule, gs)
        result["renders"] = renders(st, tag, rule)
        return result


# ====================================================================== converter + manifest (Blender AND plain Python)
def convert(snow=None, rule=None, green=None):
    """kit converter (.mesh v2.00, every file self-checked) -> manifest_v2_parts.json; then the merged-shape
    manifest.json (same keys as art/export/suburban_v1/manifest.json) and studio/SuburbanManifestV2.luau"""
    setup()
    m = K.convert_set(EXPORT, BUILD_JSON, PARTS_MANIFEST, theme_note="v2")
    merged = {"format": "hac-suburban-v1/1", "theme": THEME, "generator": GEN + " + art/blender/hac_suburban_kit.py "
              "(read-only, re-pointed)", "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE,
              "vertex_size": 36,
              "copy": "art/export/suburban_v2/rbxmesh/*.mesh + art/export/suburban_v2/" + PALETTE_FILE + " + "
                      + SNOW_FILE + " into <Studio content>/HAC/suburban_v2/ (one flat folder)",
              "subsets": {"v2": {"present": True, "manifest": PARTS_MANIFEST, "generator": m["generator"],
                                 "buildings": sorted(m["buildings"])}},
              "palette": m["palette"], "buildings": {}}
    for bid, b in m["buildings"].items():
        b = dict(b)
        b["subset"] = "v2"
        b["themeAvgTris"] = THEME_AVG[b["rarity"]]
        b["ceilingTris"] = CEILING[b["rarity"]]
        if snow and bid in snow:
            b["snow"] = snow[bid]
        if green and bid in green:
            b["greenShare"] = green[bid]
        merged["buildings"][bid] = b
    merged["order"] = [b for b in PLANNED if b in merged["buildings"]]
    merged["missing"] = [b for b in PLANNED if b not in merged["buildings"]]
    merged["report"] = ["round 1 of 2 (M14 Part 4 batch A, worker BA): sb_pizza_corner",
                        "round 2 of 2 (worker BA2): sb_playground, sb_pet_shop, sb_ball_field; %d of %d built" % (
                            len(merged["order"]), len(PLANNED))]
    if rule:
        # tools/snow_palettes.py's eligibility test recomputed here (the code side still decides SNOW.ids)
        merged["snowRule"] = {"rule": "cover >= 30 % of Base faces with normal up > 0.25 above 2.2 studs; "
                                      "<= 5 sq studs of wall", "buildings": rule,
                              "eligible": sorted(b for b in rule if rule[b]["eligible"])}
    merged["files"] = {"meshes": sum(len(b["objects"]) for b in m["buildings"].values()), "texture": PALETTE_FILE,
                       "snowTexture": SNOW_FILE}
    with open(os.path.join(EXPORT, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(merged, indent=1) + "\n")
    compact = json.dumps(merged, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_suburban_v2.py (mode all) from art/export/suburban_v2/manifest.json."
                 " Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return merged


def check():
    """re-read every .mesh (kit check) + v2 extras: ids are the fixed D2 ids, 4 parts, ceiling, band, footprint,
    palette + snow palette present (snow differs only in the roof columns), Luau in sync"""
    setup()
    n = K.check_manifest(EXPORT, PARTS_MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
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
            assert b.get("greenShare", 0.0) >= 0.5, (bid, "Park: less than half the plate is green")
        print("  %-18s %-7s %-5s tris %d / ceiling %d  size %s" % (bid, rar, fam, b["tris"], CEILING[rar], b["size"]))
    pal = os.path.join(EXPORT, PALETTE_FILE)
    snow = os.path.join(EXPORT, SNOW_FILE)
    assert open(pal, "rb").read() == open(os.path.join(V1, PALETTE_FILE), "rb").read(), "v2 palette != v1 palette"
    assert os.path.exists(snow)
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == m, "Luau out of sync"
    print("[suburban_v2] check OK: %d meshes, manifest + Luau in sync, palette = v1 palette, snow palette present" % n)
    return n


if K.IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "all", _argv[1] if len(_argv) > 1 else "")
        print("[suburban_v2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
