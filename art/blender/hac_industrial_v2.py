"""Hatch a City - Industrial v2 (M14 Part 4: new Shop / Park buildings for the Industrial egg, art batch BC).
List fixed in docs/M14_PART4_CONTRACT.md section 5b from docs/m14/D2_new_buildings_list.md (ids may not change):

  in_food_truck_yard   Food Truck Yard   Shop   Common   round 2
  in_canal_towpath     Canal Towpath     Green  Common   round 2
  in_container_shops   Container Shops   Shop   Rare     round 2
  in_rail_trail        Rail Trail Park   Green  Rare     round 1

Pipeline: the v1 generator art/blender/hac_industrial_v1.py is IMPORTED READ-ONLY (its import re-points the shared
kit art/blender/hac_suburban_kit.py to the industrial palette and gives its helpers: beam, pipe, tree, bench, corbels,
archwin, gridwin, puff, ...); this file then re-points the kit's output to art/export/industrial_v2/ (mesh prefix
rbxasset://HAC/industrial_v2/). Neither file is edited. Palette = the v1 palette (columns 0..53, same order) plus any
colours in NEW_COLOURS (none yet); the snow copy hac_industrial_palette_snow.png repaints the same roof column as
tools/snow_palettes.py does for industrial_v1 (roof_charcoal -> F0F4F8).
Same part structure as v1: <id>_Base, <id>_stage1_lights (lit_warm only), <id>_stage2_extras, <id>_stage3_resident.
Material balance as v1: red brick, black steel, raw concrete carry it; mustard / teal only as small accents.
Front = Blender +Y (Roblox -Z), origin bottom centre, footprint <= 7.4 (cell 8), no Anim parts.
Manifest: art/export/industrial_v2/manifest.json + studio/IndustrialManifestV2.luau, same shape and `format` as v1
(studio/ImportIndustrial.luau accepts it unchanged; mesh_id_prefix / texture point at industrial_v2).

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_industrial_v2.py -- <mode> [tag]
Modes: stats          build + stats (tris per part, height, footprint, ceiling)
       render [tag]   build + evidence renders (no export)
       all [tag]      build, export OBJ/FBX, convert .mesh v2.00 + self-check, manifest + Luau, snow palette, renders
Plain Python 3:
  python art/blender/hac_industrial_v2.py --check
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only
import hac_industrial_v1 as V1        # noqa: E402  v1 generator, read-only (its import re-points K: industrial palette)

THEME = "industrial"
SET = "industrial_v2"
EXPORT = os.path.join(PROJ, "art", "export", SET)
V1_EXPORT = os.path.join(PROJ, "art", "export", "industrial_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "BC")
SCRATCH = os.path.join(PROJ, "BC2_scratch")        # round 2 (round 1 used BC_scratch)
BLEND = os.path.join(SCRATCH, "hac_industrial_v2.blend")
LUAU = os.path.join(PROJ, "studio", "IndustrialManifestV2.luau")
BUILD_JSON = "industrial_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_industrial_palette.png"
SNOW_FILE = "hac_industrial_palette_snow.png"
MESH_PREFIX = "rbxasset://HAC/%s/" % SET
FORMAT = V1.FORMAT                      # same manifest shape: ImportIndustrial.luau asserts this string
SNOW_COLS = {"roof_charcoal": "F0F4F8"}  # = tools/snow_palettes.py SETS["industrial_v1"]
GENERATOR = "art/blender/hac_industrial_v2.py"

# ------------------------------------------------------------------ palette: v1 columns unchanged + appended colours
# append-only, after the v1 columns 0..53 (round 2: the canal water, column 54, an unused cell before)
NEW_COLOURS = [("canal_water", "3F8FA6", False)]
K.PALETTE = list(K.PALETTE) + NEW_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX

ALL_BUILDINGS = [
    # id, name, family, rarity, signature, max height   (D2 list, contract 5b)
    ("in_food_truck_yard", "Food Truck Yard", "Shop", "Common", None, 8.0),
    ("in_canal_towpath", "Canal Towpath", "Green", "Common", None, 8.0),
    ("in_container_shops", "Container Shops", "Shop", "Rare", None, 11.0),
    ("in_rail_trail", "Rail Trail Park", "Green", "Rare", None, 11.0),
]
BANDS = V1.BANDS
CLASS_WORD = {"Shop": "Shop", "Green": "Park", "Home": "Home"}
# comparison rows for the sheets: two of the same rarity, one house, one of the next rarity up (shipped v1 OBJs)
COMPARE = {
    "in_rail_trail": ["in_sawtooth_factory", "in_water_tower_lofts", "in_boiler_house", "in_gasworks_studio"],
}
ROUND = {"in_food_truck_yard": 2, "in_canal_towpath": 2, "in_container_shops": 2, "in_rail_trail": 1}
# round 2 theme sheet: the four new buildings beside four shipped v1 ones (the Common Shop + Park, two Rare Homes)
SHEET_SHIPPED = ["in_brick_workshop", "in_loading_dock", "in_sawtooth_factory", "in_boiler_house"]
# new buildings that take snow (tools/snow_palettes.py rule, measured in BC2_scratch/snow_cover.py)
SNOW_IDS = []                           # none: Container Shops roof cover 20 % < 30 %


def v1_manifest():
    return json.load(open(os.path.join(V1_EXPORT, MANIFEST), encoding="utf-8"))


def ceilings():
    """theme average per rarity from the SHIPPED v1 meshes; ceiling = min(kit budget, 15 % over that average)"""
    m = v1_manifest()
    out = {}
    for rar in ("Common", "Rare"):
        t = [b["tris"] for b in m["buildings"].values() if b["rarity"] == rar]
        avg = sum(t) / len(t)
        out[rar] = {"avg": round(avg, 1), "n": len(t), "ceiling": min(K.BUDGET[rar], int(avg * 1.15))}
    return out


CEIL = ceilings()

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz, facade = K.rot_xyz, K.facade
    G = V1.G
    beam, pipe, tree, bench, corbels, fprism, arch_pts, puff = (V1.beam, V1.pipe, V1.tree, V1.bench, V1.corbels,
                                                                 V1.fprism, V1.arch_pts, V1.puff)
    tri_caps, planter, gridwin = V1.tri_caps, V1.planter, V1.gridwin

    def tuft(b, x, y, h=0.7, r=0.32, mat="hedge"):
        """a clump of tall grass: one tall faceted blob (20 tris)"""
        b.ico((x, y, G + h * 0.45), r, mat, sub=1, scale_=(1.0, 1.0, h / (2 * r)), under="leaf_dark")

    def wildflowers(b, x, y, cols=("flower_yellow", "flower_pink")):
        """a low meadow mound with two flower heads"""
        b.ico((x, y, G + 0.1), 0.45, "hedge", sub=1, scale_=(1.3, 1.0, 0.45), under="leaf_dark")
        for k, c in enumerate(cols):
            b.box((x - 0.2 + 0.4 * k, y + 0.1 - 0.2 * k, G + 0.36), (0.16, 0.16, 0.16), c)

    # ============================================================== Rare Park: Rail Trail Park
    def b_rail_trail(S):
        """an old rail line turned into a park: track through tall grass and wildflowers, a short brick viaduct stub
        with planting on its deck, a black signal mast (the height), a bench made of sleepers, two lamp posts"""
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        # the track: ballast bed, sleepers, two rails running off both lot edges
        TY0, TY1 = 0.25, 1.55
        base.bounds(-3.5, 3.5, TY0, TY1, G - 0.02, G + 0.1, "concrete_dark")
        for k in range(7):
            x = -3.0 + k * 1.0
            base.bounds(x - 0.15, x + 0.15, TY0 + 0.02, TY1 - 0.02, G + 0.1, G + 0.19, "wood_dark")
        for y in (0.6, 1.2):
            base.bounds(-3.5, 3.5, y - 0.05, y + 0.05, G + 0.19, G + 0.31, "steel_grey")
        # the trail beside it (warm paving), a bench built from old sleepers facing the track
        base.bounds(-3.5, 3.5, 1.85, 2.5, G - 0.02, G + 0.04, "plaza")
        for x in (-1.3, -0.3):
            base.bounds(x - 0.14, x + 0.14, 2.75, 3.15, G, G + 0.42, "wood_dark")
        base.bounds(-1.55, -0.05, 2.7, 3.2, G + 0.42, G + 0.54, "porch_wood")
        base.bounds(-1.55, -0.05, 3.12, 3.24, G + 0.54, G + 1.0, "porch_wood")
        # brick viaduct stub (back left): one arch through it, corbel row, light coping, planting on the old deck
        VX0, VX1, VY0, VY1, VZ = -3.45, 0.65, -3.3, -1.85, 3.3
        base.bounds(VX0, VX1, VY0, VY1, G, VZ, "brick_red")
        base.bounds(VX0 - 0.1, VX1 + 0.1, VY0 - 0.1, VY1 + 0.1, VZ, VZ + 0.22, "brick_light")
        CXV = (VX0 + VX1) / 2
        for F in (K.facade("front", VY1, (CXV, 0)), K.facade("back", -VY0, (CXV, 0))):
            fprism(base, F, arch_pts(0.0, G - 0.02, 2.5, 0.95, segs=4), -0.03, 0.04, "brick_light")
            fprism(base, F, arch_pts(0.0, G - 0.02, 2.1, 0.9, segs=4), -0.03, 0.07, "brick_shadow")
            R, at = F
            base.box(at(0.0, 0.03, VZ - 0.45), (VX1 - VX0, 0.1, 0.14), "brick_deep", R)
        for x, m in ((-2.6, "hedge"), (-0.3, "leaf_dark")):
            base.ico((x, (VY0 + VY1) / 2, VZ + 0.32), 0.62, m, sub=1, scale_=(1.25, 0.95, 0.6), under="leaf_dark")
        base.box((-1.45, -2.3, VZ + 0.4), (0.16, 0.16, 0.16), "flower_yellow")
        base.box((-0.2, -2.75, VZ + 0.58), (0.16, 0.16, 0.16), "flower_pink")
        # the black signal mast (back right): plinth, post, ladder, small railed platform, lamp head, mustard arm
        MX, MY = 2.45, -2.35
        base.bounds(MX - 0.45, MX + 0.45, MY - 0.45, MY + 0.45, G, G + 0.35, "concrete_raw")
        base.cyl((MX, MY, G + 0.35), 0.17, 8.1, "steel_black", sides=4, r2=0.12, rot=45)
        for dx in (-0.16, 0.16):
            base.box((MX + dx, MY + 0.25, G + 0.35 + 3.3), (0.05, 0.05, 6.6), "steel_black")
        for k in range(4):
            base.box((MX, MY + 0.25, G + 1.4 + 1.4 * k), (0.32, 0.05, 0.05), "steel_black")
        PZ = 7.05
        base.bounds(MX - 0.55, MX + 0.55, MY - 0.4, MY + 0.55, PZ - 0.08, PZ, "steel_black")
        beam(base, (MX - 0.55, MY + 0.55, PZ + 0.5), (MX + 0.55, MY + 0.55, PZ + 0.5), 0.05, 0.05, "steel_black")
        for x in (MX - 0.55, MX + 0.55):
            base.box((x, MY + 0.55, PZ + 0.25), (0.05, 0.05, 0.5), "steel_black")
        HZ = 7.95
        base.bounds(MX - 0.28, MX + 0.28, MY + 0.05, MY + 0.35, HZ - 0.6, HZ + 0.6, "steel_black")
        for dz in (-0.3, 0.3):
            lit.box((MX, MY + 0.37, HZ + dz), (0.24, 0.04, 0.24), "lit")
            base.box((MX, MY + 0.47, HZ + dz + 0.16), (0.32, 0.22, 0.04), "steel_black")
        beam(base, (MX + 0.12, MY + 0.12, 8.6), (MX + 1.0, MY + 0.12, 8.95), 0.08, 0.22, "mustard")
        beam(base, (MX + 0.75, MY + 0.12, 8.85), (MX + 0.95, MY + 0.12, 8.93), 0.1, 0.24, "steel_black")
        base.cone((MX, MY, G + 8.45), 0.2, 0.55, "steel_black", sides=4, rot=45)
        base.ico((MX, MY, G + 9.05), 0.09, "mustard", sub=1)
        # trees, tall grass, wildflowers, two lamp posts along the trail
        tree(base, 1.3, -1.25, h=2.9, r=0.9)
        tree(base, 2.7, 2.95, h=2.4, r=0.72, mat="leaf_dark")
        for x, y, m in ((-0.4, -0.45, "hedge"), (2.2, -0.45, "leaf_dark"), (-2.95, -0.6, "hedge"),
                        (3.15, -0.7, "hedge"), (-3.1, 3.05, "leaf_dark")):
            tuft(base, x, y, mat=m)
        wildflowers(base, -1.75, -0.6)
        wildflowers(base, 1.85, 3.05, ("flower_lilac", "flower_yellow"))
        wildflowers(base, 0.2, -1.25, ("flower_pink", "flower_lilac"))
        K.post_lantern(base, lit, -2.55, 2.75, G, h=1.6, mat="steel_black")
        K.post_lantern(base, lit, 1.05, 2.75, G, h=1.6, mat="steel_black")
        # stage 2: a little hand cart (teal accent) on the rails, with a crate of flowers
        HX, HY = 0.9, 0.9
        for dx in (-0.4, 0.4):
            for y in (0.6, 1.2):
                ex.cyl((HX + dx, y - 0.04 if y < 1 else y + 0.04, G + 0.5), 0.2, 0.08, "steel_black", sides=6,
                       R=rot_xyz(x=90 if y < 1 else -90))
        ex.bounds(HX - 0.65, HX + 0.65, 0.45, 1.35, G + 0.48, G + 0.62, "teal")
        ex.bounds(HX - 0.05, HX + 0.05, 0.85, 0.95, G + 0.62, G + 1.3, "steel_black")
        ex.box((HX, 0.9, G + 1.3), (1.0, 0.07, 0.07), "steel_black", rot_xyz(y=12))
        ex.bounds(HX + 0.2, HX + 0.6, 1.0, 1.3, G + 0.62, G + 0.85, "porch_wood")
        ex.ico((HX + 0.4, 1.15, G + 0.92), 0.2, "flower_yellow", sub=1, scale_=(1.2, 1.0, 0.6))
        # stage 3: a walker on the trail
        K.resident(res, (0.35, 2.15, G), shirt="teal", s=0.62, detail=False)

    # ============================================================== ROUND 2 (worker BC2)
    def food_truck(b, lit, res, x, y, body, trim, cook=None):
        """a small brand-free food truck, serving side to the front (+Y): body, lower cab with a windscreen,
        lit serving hatch with its flap propped up as an awning, a counter shelf, a white stripe, simplified
        wheels (one 6-sided cylinder per axle), a little roof vent"""
        L, W = 2.5, 1.25
        x0, x1, y0, y1 = x - L / 2, x + L / 2, y - W / 2, y + W / 2
        Z0, ZT = G + 0.42, G + 2.25
        b.bounds(x0, x1 - 0.65, y0, y1, Z0, ZT, body)                                   # box body
        b.bounds(x1 - 0.65, x1, y0 + 0.05, y1 - 0.05, Z0, G + 1.55, body)              # cab
        b.box((x1 - 0.12, y, G + 1.3), (0.1, W - 0.25, 0.42), "glass_dark", rot_xyz(y=-15))
        b.bounds(x0 - 0.02, x1 + 0.02, y0 - 0.02, y1 + 0.02, Z0 + 0.12, Z0 + 0.26, trim)  # stripe
        lit.bounds(x0 + 0.2, x1 - 0.9, y1, y1 + 0.03, G + 1.15, G + 1.95, "lit")        # serving hatch
        b.box(((x0 + x1 - 0.7) / 2, y1 + 0.33, G + 2.12), (L - 0.95, 0.7, 0.05), trim, rot_xyz(x=18))
        b.bounds(x0 + 0.15, x1 - 0.85, y1, y1 + 0.28, G + 1.08, G + 1.14, "steel_grey")  # counter
        for ax in (x0 + 0.5, x1 - 0.4):
            b.cyl((ax, y0 - 0.04, G + 0.3), 0.27, W + 0.08, "steel_black", sides=6, R=rot_xyz(x=-90))
        b.bounds(x0 + 0.35, x0 + 0.75, y - 0.2, y + 0.2, ZT, ZT + 0.22, "steel_grey")
        if cook:
            K.resident(res, (x - 0.45, y1 - 0.05, G + 0.45), shirt="trim_white", hat="trim_white", s=0.6,
                       detail=False)

    # ============================================================== Common Shop: Food Truck Yard
    def b_food_truck_yard(S):
        """a paved yard inside an old brick factory wall (stepped parapet = the height): two little food trucks
        (teal, mustard) with open hatches, picnic tables, festoon bulbs on a black steel frame"""
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        # the old factory end wall across the back: brick, light coping, a stepped parapet, a blind arch
        WY0, WY1, WH = -3.5, -3.05, 3.6
        base.bounds(-3.55, 3.55, WY0, WY1, G, WH, "brick_red")
        st = [(-3.55, WH - 0.05), (3.55, WH - 0.05), (3.55, WH + 0.35), (2.0, WH + 0.35), (2.0, WH + 0.95),
              (0.9, WH + 0.95), (0.9, WH + 1.55), (-0.9, WH + 1.55), (-0.9, WH + 0.95), (-2.0, WH + 0.95),
              (-2.0, WH + 0.35), (-3.55, WH + 0.35)]
        vs = base.prism_y(st, WY0, WY1, "brick_red")
        tri_caps(base, vs)
        for xa, xb, z in ((-3.6, -1.95, WH + 0.35), (1.95, 3.6, WH + 0.35), (-2.05, -0.85, WH + 0.95),
                          (0.85, 2.05, WH + 0.95), (-0.95, 0.95, WH + 1.55)):
            base.bounds(xa, xb, WY0 - 0.05, WY1 + 0.05, z, z + 0.14, "brick_light")
        F = facade("front", WY1, (0, 0))
        fprism(base, F, arch_pts(0.0, G - 0.02, 2.0, 1.6, segs=4), -0.02, 0.05, "brick_light")
        fprism(base, F, arch_pts(0.0, G - 0.02, 1.65, 1.5, segs=4), -0.02, 0.08, "brick_deep")
        K.round_window(base, lit, "front", WY1, 0.0, WH + 0.7, r=0.32, frame="brick_light")
        R, at = F
        base.box(at(0.0, 0.04, WH - 0.3), (7.1, 0.12, 0.14), "brick_deep", R)
        # low brick side wall on the left with a pier at the gate
        base.bounds(-3.55, -3.15, WY1, 1.6, G, G + 1.1, "brick_red")
        base.bounds(-3.6, -3.1, WY1, 1.6, G + 1.1, G + 1.2, "brick_light")
        base.bounds(-3.6, -3.1, 1.6, 2.1, G, G + 1.7, "brick_red")
        base.bounds(-3.66, -3.04, 1.54, 2.16, G + 1.7, G + 1.82, "brick_light")
        # the festoon frame: two black posts at the front, strings back to the wall top (bulbs in stage 1)
        for px in (-3.35, 3.35):
            base.cyl((px, 3.3, G), 0.07, 3.7, "steel_black", sides=4, rot=45)
        anchors = [(-3.35, 3.3, G + 3.6), (3.35, 3.3, G + 3.6)]
        wall = [(-2.6, WY1, WH - 0.1), (0.0, WY1, WH - 0.1), (2.6, WY1, WH - 0.1)]
        strings = [(anchors[0], wall[1]), (anchors[1], wall[1]), (anchors[0], wall[0]), (anchors[1], wall[2]),
                   (anchors[0], anchors[1])]
        for pa, pb in strings:
            pa, pb = Vector(pa), Vector(pb)
            mid = (pa + pb) / 2 - Vector((0, 0, 0.45))
            beam(base, pa, mid, 0.025, 0.025, "steel_black")
            beam(base, mid, pb, 0.025, 0.025, "steel_black")
            for q in (pa.lerp(mid, 0.55), mid.lerp(pb, 0.45)):
                lit.box(q - Vector((0, 0, 0.1)), (0.14, 0.14, 0.16), "lit")
        # the two trucks (teal left, mustard right as seen from the street), the cook in the teal one
        food_truck(base, lit, res, 1.7, -1.6, "teal", "trim_white", cook=True)
        food_truck(base, lit, res, -1.45, -1.6, "mustard", "trim_white")
        # two picnic tables
        for tx, ty in ((-1.3, 1.45), (1.5, 1.55)):
            base.bounds(tx - 0.7, tx + 0.7, ty - 0.35, ty + 0.35, G + 0.62, G + 0.7, "porch_wood")
            for sy in (-1, 1):
                base.bounds(tx - 0.7, tx + 0.7, ty + sy * 0.62 - 0.13, ty + sy * 0.62 + 0.13, G + 0.36, G + 0.42,
                            "porch_wood")
            for sx in (-1, 1):
                base.bounds(tx + sx * 0.52 - 0.05, tx + sx * 0.52 + 0.05, ty - 0.7, ty + 0.7, G, G + 0.62,
                            "steel_black")
        # stage 2: crate planters with greens and flowers along the front, a bin
        for x, y, f in ((-2.6, 3.05, "flower_yellow"), (0.15, 3.05, "flower_pink"), (2.6, 2.75, None)):
            planter(ex, x, y, w=0.85, d=0.55, h=0.42, box="wood_dark", flowers=f)

    # ============================================================== Common Park: Canal Towpath
    def b_canal_towpath(S):
        """a short teal canal between brick edges running off both lot edges, a black steel footbridge, the
        towpath with planters and mooring bollards, two lamp posts; a tall poplar on the far bank is the height"""
        base, lit, ex, res = S.std()
        H, c = 3.6, 0.35
        YB, YF = -1.75, 0.45                     # canal: back and front edge
        base.prism([(-H + c, -H), (H - c, -H), (H, -H + c), (H, YB), (-H, YB), (-H, -H + c)], 0, G, "lawn")
        base.prism([(-H, YF), (H, YF), (H, H - c), (H - c, H), (-H + c, H), (-H, H - c)], 0, G, "lawn")
        # CW1 (Q5b MINOR 1): in the game the plot ground lies 0.10 above the mesh origin (the model pivots on its Root's
        # centre, PlotService.facePorch), so the water top sits at WZ = 0.19 (0.09 above the ground, 0.07 in grid mode B)
        # and the brick banks + coping stand 0.14 above the water as low kerbs (were: water 0.06, buried)
        WZ = 0.19
        base.bounds(-H, H, YB, YF, 0.0, WZ, "canal_water")
        for y0, y1 in ((YB - 0.02, YB + 0.22), (YF - 0.22, YF + 0.02)):
            base.bounds(-H, H, y0, y1, 0.0, G + 0.06, "brick_red")
            base.bounds(-H, H, y0 - 0.03, y1 + 0.03, G + 0.06, G + 0.13, "concrete_raw")
        # the towpath: warm paving running off both edges
        base.bounds(-H, H, YF + 0.25, YF + 1.45, G - 0.02, G + 0.05, "plaza")
        # black steel footbridge (ramp up, flat span, ramp down) with railings
        BX, BW = -1.0, 0.9
        pts = [Vector((0, YF + 0.95, G + 0.05)), Vector((0, YF - 0.05, G + 0.65)), Vector((0, YB + 0.05, G + 0.65)),
               Vector((0, YB - 0.95, G + 0.05))]
        for a, b2 in zip(pts, pts[1:]):
            beam(base, a + Vector((BX, 0, 0)), b2 + Vector((BX, 0, 0)), BW, 0.1, "steel_grey")
            for s in (-1, 1):
                off = Vector((BX + s * BW / 2, 0, 0))
                beam(base, a + off + Vector((0, 0, 0.6)), b2 + off + Vector((0, 0, 0.6)), 0.06, 0.06, "steel_black")
                beam(base, a + off + Vector((0, 0, -0.08)), b2 + off + Vector((0, 0, -0.08)), 0.08, 0.2,
                     "steel_black")
        for p in pts[1:3]:
            for s in (-1, 1):
                base.box(p + Vector((BX + s * BW / 2, 0, 0.3)), (0.06, 0.06, 0.6), "steel_black")
        # mooring bollards on the towpath edge, two planters, two lamp posts (heads lit)
        for x in (0.75, 2.6):
            base.cyl((x, YF + 0.12, G + 0.13), 0.11, 0.24, "steel_black", sides=6, r2=0.09)   # CW1: on the new coping
            base.cyl((x, YF + 0.12, G + 0.37), 0.15, 0.06, "steel_black", sides=6)
        planter(base, -2.75, YF + 1.85, w=1.0, d=0.5, box="brick_red", flowers="flower_yellow")
        planter(base, 1.7, YF + 1.85, w=1.0, d=0.5, box="brick_red", flowers="flower_pink")
        K.post_lantern(base, lit, -0.05, YF + 1.75, G, h=2.1, mat="steel_black")
        K.post_lantern(base, lit, 3.0, YF + 1.75, G, h=2.1, mat="steel_black")
        # far bank: the tall poplar (the height), a round tree, reeds, a bench facing the water
        base.cyl((2.5, -2.75, G), 0.13, 1.4, "wood_dark", sides=5, r2=0.1)
        base.ico((2.5, -2.75, G + 3.2), 0.9, "hedge", sub=2, scale_=(1.0, 1.0, 2.3), under="leaf_dark")
        tree(base, -2.6, -2.75, h=2.6, r=0.85, mat="leaf_dark")
        for x, y in ((-1.2, YB - 0.4), (0.9, YB - 0.35), (3.15, YB - 0.4)):
            tuft(base, x, y, h=0.6, r=0.26)
        bench(base, 0.5, -2.85, w=1.2)
        base.box((0.5, -3.02, G + 0.68), (1.2, 0.08, 0.38), "porch_wood")
        # front lawn edge: tufts and a flower mound
        wildflowers(base, -0.9, 3.05)
        tuft(base, 3.15, 3.1)
        # stage 2: a small narrowboat moored on the canal (teal hull, mustard trim, cream cabin, roof plants)
        NY, NX0, NX1 = (YB + YF) / 2, 0.55, 3.55
        hull = [(NX0, NY - 0.38), (NX1 - 0.1, NY - 0.38), (NX1 - 0.1, NY + 0.38), (NX0, NY + 0.38),
                (NX0 - 0.55, NY)]
        BZ = 0.12                                # CW1: the boat floats on the raised water (same freeboard as before)
        ex.prism(hull, BZ + 0.02, BZ + 0.38, "teal")
        ex.bounds(NX0 + 0.1, NX1 - 0.15, NY - 0.4, NY + 0.4, BZ + 0.34, BZ + 0.42, "mustard")
        ex.bounds(NX0 + 0.45, NX1 - 0.45, NY - 0.3, NY + 0.3, BZ + 0.42, BZ + 0.95, "siding_cream")
        ex.bounds(NX0 + 0.38, NX1 - 0.38, NY - 0.34, NY + 0.34, BZ + 0.95, BZ + 1.03, "teal_dark")
        for k in range(3):
            ex.box((NX0 + 0.8 + 0.55 * k, NY + 0.31, BZ + 0.7), (0.3, 0.04, 0.26), "glass_dark")
        ex.ico((NX0 + 1.0, NY, BZ + 1.12), 0.18, "hedge", sub=1, scale_=(1.3, 1.0, 0.7))
        ex.ico((NX1 - 0.9, NY, BZ + 1.12), 0.14, "flower_pink", sub=1)
        ex.cyl((NX1 - 0.6, NY, BZ + 1.03), 0.05, 0.35, "steel_black", sides=4)
        # stage 3: a walker on the towpath
        K.resident(res, (-2.85, YF + 0.85, G), shirt="mustard", s=0.62, detail=False)

    # ============================================================== Rare Shop: Container Shops
    def container(b, x0, x1, y0, y1, z0, z1, body, ribs=2):
        """a shipping container block with black corner posts, top / bottom rails and a few end ribs"""
        b.bounds(x0, x1, y0, y1, z0, z1, body)
        for x in (x0, x1):
            for y in (y0, y1):
                b.bounds(x - 0.06, x + 0.06, y - 0.06, y + 0.06, z0, z1, "steel_black")
        for z in (z0 + 0.06, z1 - 0.06):
            b.bounds(x0, x1, y1 - 0.02, y1 + 0.06, z - 0.06, z + 0.06, "steel_black")
        for k in range(ribs):
            y = y0 + (y1 - y0) * (k + 1) / (ribs + 1)
            for x, s in ((x0, -1), (x1, 1)):
                b.bounds(x + s * 0.0 - 0.04, x + s * 0.0 + 0.04, y - 0.06, y + 0.06, z0 + 0.1, z1 - 0.1, body)

    def shop_bay(b, lit, x0, x1, y, z0, z1, shutter="steel_grey"):
        """an open shop bay on a container front: lit interior, black frame, the roll shutter rolled up"""
        lit.bounds(x0, x1, y, y + 0.03, z0, z1 - 0.3, "lit")
        b.bounds(x0 - 0.08, x1 + 0.08, y - 0.01, y + 0.07, z0 - 0.06, z0 + 0.02, "steel_black")
        for x in (x0 - 0.04, x1 + 0.04):
            b.bounds(x - 0.05, x + 0.05, y - 0.01, y + 0.07, z0, z1, "steel_black")
        b.bounds(x0 - 0.04, x1 + 0.04, y, y + 0.22, z1 - 0.32, z1, shutter)
        b.bounds(x0 + 0.05, x1 - 0.05, y, y + 0.16, z0, z0 + 0.8, "wood_dark")              # counter
        zs = z0 + 1.55
        b.bounds(x0 + 0.05, x1 - 0.05, y, y + 0.1, zs - 0.05, zs, "steel_black")           # shelf + goods
        b.bounds(x0 + 0.25, x0 + 0.65, y, y + 0.12, zs, zs + 0.35, "flower_pink")
        b.bounds(x1 - 0.75, x1 - 0.3, y, y + 0.12, zs, zs + 0.28, "glass_sky")

    def b_container_shops(S):
        """two stacked shipping containers made into shops (mustard below, teal above, set back as a terrace),
        roll shutters up, a black steel stair, rooftop planters under a little steel shade roof (the height)"""
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        XA, XB = -3.4, 2.15
        base.bounds(XA - 0.1, XB + 0.1, -3.0, 1.35, G, G + 0.22, "concrete_raw")
        Z1, Z2, Z3 = G + 0.22, G + 3.0, G + 5.75
        LY0, LY1 = -1.35, 1.2                              # lower (mustard) container
        UY0, UY1 = -2.95, -0.4                             # upper (teal) container, set back
        container(base, XA, XB, LY0, LY1, Z1, Z2, "mustard")
        container(base, XA, XB, UY0, UY1, Z2, Z3, "teal")
        for x in (XA + 0.06, XB - 0.06):                   # steel columns under the overhang at the back
            base.bounds(x - 0.07, x + 0.07, UY0 - 0.01, UY0 + 0.13, G, Z2, "steel_black")
        # two open shops below, one above + a glazed door to the terrace
        shop_bay(base, lit, -3.05, -1.0, LY1 + 0.06, Z1 + 0.15, Z2 - 0.2)
        shop_bay(base, lit, -0.6, 1.75, LY1 + 0.06, Z1 + 0.15, Z2 - 0.2)
        shop_bay(base, lit, -2.9, -0.3, UY1 + 0.06, Z2 + 0.15, Z3 - 0.25, shutter="steel_grey")
        base.bounds(0.35, 1.25, UY1 + 0.02, UY1 + 0.07, Z2 + 0.1, Z2 + 2.1, "steel_black")
        lit.bounds(0.45, 1.15, UY1 + 0.07, UY1 + 0.1, Z2 + 0.2, Z2 + 2.0, "lit")
        # terrace railing on the lower roof
        base.bounds(XA, XB, LY1 - 0.04, LY1 + 0.04, Z2 + 0.95, Z2 + 1.02, "steel_black")
        for x in (XA + 0.1, -1.6, 0.2, XB - 0.1):
            base.bounds(x - 0.03, x + 0.03, LY1 - 0.03, LY1 + 0.03, Z2, Z2 + 1.0, "steel_black")
        base.bounds(XA - 0.03, XA + 0.03, -0.4, LY1, Z2 + 0.95, Z2 + 1.02, "steel_black")
        # strip lights along the container lips (stage 1)
        lit.bounds(XA + 0.2, XB - 0.2, LY1 + 0.07, LY1 + 0.11, Z2 - 0.17, Z2 - 0.1, "lit")
        # the black steel stair up the right end: stringers, treads, a landing, a handrail
        SX0, SX1 = 2.45, 3.35
        SY0, SY1 = 2.6, 0.2
        n = 8
        for s in (SX0, SX1):
            beam(base, (s, SY0, G), (s, SY1, Z2), 0.06, 0.18, "steel_black")
            beam(base, (s, SY0, G + 1.0), (s, SY1, Z2 + 1.0), 0.04, 0.04, "steel_black")
        for k in range(1, n):
            t = k / n
            base.bounds(SX0, SX1, SY0 + (SY1 - SY0) * t - 0.13, SY0 + (SY1 - SY0) * t + 0.13,
                        G + (Z2 - G) * t - 0.03, G + (Z2 - G) * t + 0.03, "steel_grey")
        base.bounds(XB, SX1 + 0.05, -0.4, SY1 + 0.05, Z2 - 0.06, Z2, "steel_grey")
        base.bounds(SX1 - 0.04, SX1 + 0.04, SY1, SY1 + 0.08, Z2, Z2 + 1.0, "steel_black")
        # roof: two rooftop planters and a black-steel shade roof on four posts (the height)
        RZ = Z3
        for x in (-2.85, -1.75):
            planter(base, x, (UY0 + UY1) / 2, z=RZ, w=0.85, d=0.85, h=0.4, box="wood_dark",
                    flowers="flower_yellow" if x < -2 else None)
        PX0, PX1, PY0, PY1, PZ = -0.85, 2.05, UY0 + 0.15, UY1 - 0.1, RZ + 2.3
        for x in (PX0, PX1):
            for y in (PY0, PY1):
                base.bounds(x - 0.06, x + 0.06, y - 0.06, y + 0.06, RZ, PZ, "steel_black")
        K.shed_roof(base, PX0 - 0.25, PX1 + 0.25, PY0 - 0.25, PY1 + 0.3, PZ, PZ + 0.45, low="front", t=0.12,
                    roof="roof_charcoal", trim="steel_black", soffit="steel_black")
        # back and ends (dressed): a small window each end of the upper box, a pipe
        Fb = facade("back", -UY0, (0, 0))
        gridwin(base, lit, Fb, 0.8, Z2 + 1.4, 1.2, 0.8, cols=2, rows=1, glow=False, lintel=None, sill=None)
        pipe(base, (XA - 0.12, LY0 + 0.3, G), (XA - 0.12, LY0 + 0.3, Z2 + 0.4), 0.09, "steel_grey")
        # stage 2: fabric awnings over the two lower shops, potted trees
        for x0, x1 in ((-3.15, -0.9), (-0.7, 1.85)):
            ex.box(((x0 + x1) / 2, LY1 + 0.5, Z2 - 0.05), (x1 - x0, 0.95, 0.05), "trim_white", rot_xyz(x=-18))
            ex.box(((x0 + x1) / 2, LY1 + 0.97, Z2 - 0.28), (x1 - x0, 0.04, 0.22), "teal")
        for x, y in ((-3.05, 2.75), (1.95, 2.9)):
            ex.cyl((x, y, G), 0.28, 0.42, "concrete_dark", sides=6, r2=0.32)
            tree(ex, x, y, z=G + 0.42, h=1.6, r=0.5, mat="hedge")
        # stage 3: a shopper with a paper bag
        K.resident(res, (-0.3, 2.3, G), shirt="flower_pink", s=0.62, detail=False)
        res.bounds(-0.62, -0.42, 2.25, 2.4, G + 0.25, G + 0.55, "porch_wood")

    def _warm(fn):
        """windows glow a deeper amber: every `lit` face becomes `lit_warm` (stage1 stays one colour), as v1"""
        def g(S):
            fn(S)
            a, w = K.PIDX["lit"], K.PIDX["lit_warm"]
            for bld, meta in S.parts:
                for f in bld.bm.faces:
                    if f.material_index == a:
                        f.material_index = w
        return g

    BUILD_FN = {bid: _warm(fn) for bid, fn in {
        "in_food_truck_yard": b_food_truck_yard,
        "in_canal_towpath": b_canal_towpath,
        "in_container_shops": b_container_shops,
        "in_rail_trail": b_rail_trail,
    }.items()}

    def active_specs():
        return [b for b in ALL_BUILDINGS if b[0] in BUILD_FN]

    def build():
        sc, info = K.build_buildings("hac_industrial_v2", active_specs(), BUILD_FN, palette_path=K.PALETTE_PATH)
        m = bpy.data.materials.get("lit_warm")          # render-only (as v1): keep the amber from clipping to yellow
        bs = m.node_tree.nodes.get("Principled BSDF") if m else None
        if bs and "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = 0.55
        return sc, info

    def stats(info):
        specs = active_specs()
        st, ok = K.building_stats(info, specs, tag="industrial_v2")
        for bid, name, fam, rar, sig, hmax in specs:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["inBand"] = lo <= h <= hi
            st[bid]["ceiling"] = CEIL[rar]["ceiling"]
            good = lo <= h <= hi and st[bid]["tris"] <= CEIL[rar]["ceiling"]
            ok = ok and good
            print("[industrial_v2] %-18s %-7s tris %4d / ceiling %4d (theme avg %.0f) height %5.2f band %.1f-%.1f %s"
                  % (bid, rar, st[bid]["tris"], CEIL[rar]["ceiling"], CEIL[rar]["avg"], h, lo, hi,
                     "OK" if good else "FAIL"))
        return st, ok

    # -------------------------------------------------------------- shipped v1 buildings for the sheets (OBJ, read-only)
    def import_shipped(bid):
        if bid in bpy.data.collections:
            return
        mats = {m.name: m for m in bpy.data.materials}
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=os.path.join(V1_EXPORT, "obj", bid + ".obj"), forward_axis="NEGATIVE_Z",
                              up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new(bid)
        bpy.context.scene.collection.children.link(coll)
        for ob in new:
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
            for slot in ob.material_slots:
                nm = slot.material.name.split(".")[0] if slot.material else ""
                if nm in mats:
                    slot.material = mats[nm]
            ob.data.transform(ob.matrix_basis)
            ob.matrix_basis = Matrix.Identity(4)
            ob["hac_group"] = ob.name[len(bid) + 1:].split(".")[0]
            ob["hac_rest_loc"] = [0.0, 0.0, 0.0]

    # -------------------------------------------------------------- render helpers (snowy ground, cell outline)
    SNOW_GROUND = (0.80, 0.84, 0.90)

    def scene(name, res, night=False):
        sc = K.new_render_scene(name, res, night=night)
        fl = [o for o in sc.objects if o.type == "MESH" and "_floor" in o.name][0]
        fl.data.materials[0] = K.flat_material("hac_snow_ground", SNOW_GROUND)
        return sc

    def cell_outline(sc, x, y, rz=0.0, half=4.0, w=0.09):
        """the 8-stud plot cell drawn as a thin dark frame on the snow"""
        bm = bmesh.new()
        for (cx, cy, sx, sy) in ((0, half, 2 * half + w, w), (0, -half, 2 * half + w, w),
                                 (half, 0, w, 2 * half + w), (-half, 0, w, 2 * half + w)):
            bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs((cx, cy, 0.01), None, (sx, sy, 0.02)))
        me = bpy.data.meshes.new("cell")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(K.flat_material("hac_cell_line", (0.12, 0.16, 0.24)))
        ob = bpy.data.objects.new("cell", me)
        ob.location = (x, y, 0)
        ob.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(ob)

    _SNOW_MATS = {}

    def snow_mats():
        if not _SNOW_MATS:
            img = bpy.data.images.load(os.path.join(EXPORT, SNOW_FILE), check_existing=False)
            for n, _, _ in K.PALETTE:
                m = bpy.data.materials[n].copy()
                m.name = "snow_" + n
                for nd in m.node_tree.nodes:
                    if nd.type == "TEX_IMAGE":
                        nd.image = img
                _SNOW_MATS[n] = m
        return _SNOW_MATS

    def place(sc, bid, x, y, rz, include=None, snow=False):
        emp = K.place_copy(sc, bid, x, y, rz, include)
        if snow:
            sm = snow_mats()
            for c in emp.children:
                if c.get("hac_group") == "Base":
                    c.data = c.data.copy()
                    for i, m in enumerate(c.data.materials):
                        nm = m.name.split(".")[0]
                        if nm in sm:
                            c.data.materials[i] = sm[nm]
        return emp

    STAGES = {1: {"Base", "stage1_lights"}, 2: {"Base", "stage1_lights", "stage2_extras"}, 3: None}

    def night_glow(on):
        """render-only: the amber reads like Studio Neon at night (day keeps v1's 0.55)"""
        m = bpy.data.materials.get("lit_warm")
        bs = m.node_tree.nodes.get("Principled BSDF") if m else None
        if bs and "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = 3.0 if on else 0.55

    def tile_render(bid, h, path, include=None, night=False, snow=False, far=False, res=(900, 1000)):
        night_glow(night)
        sc = scene("bc_view", res, night=night)
        cell_outline(sc, 0, 0)
        place(sc, bid, 0, 0, 0, include, snow)
        if far:     # the game's high three-quarter street view (as the v1 passes' game-camera tile)
            K.persp_camera(sc, (0, 0, h * 0.35), 48.0, 45.0, -30.0, lens=50)
        else:
            K.persp_camera(sc, (0, 0, h * 0.42), 12.5 + h * 1.25, 35.0, -35.0, lens=50)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def stitch(paths, dst):
        import numpy as np
        arrs = []
        for p in paths:
            img = bpy.data.images.load(p, check_existing=False)
            a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(a)
            arrs.append(a.reshape(img.size[1], img.size[0], 4))
            bpy.data.images.remove(img)
            os.remove(p)
        full = np.concatenate(arrs, axis=1)
        out = bpy.data.images.new("stitch", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = dst
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return dst

    def building_sheet(bid, h, tag, snow_ok):
        """stars 1 | stars 3 | night (stars 3) | snowfall roofs | far game view; all on snow with the cell outline"""
        b = os.path.join(EVID, "BC_%s_%s" % (bid, tag))
        tiles = [tile_render(bid, h, b + "_t1.png", include=STAGES[1]),
                 tile_render(bid, h, b + "_t3.png"),
                 tile_render(bid, h, b + "_tn.png", night=True),
                 tile_render(bid, h, b + "_ts.png", snow=snow_ok),
                 tile_render(bid, h, b + "_tf.png", far=True)]
        return stitch(tiles, b + ".png")

    def compare_sheet(bid, tag, night=False):
        ids = [bid] + COMPARE[bid]
        for c in COMPARE[bid]:
            import_shipped(c)
        names = {b[0]: b for b in ALL_BUILDINGS}
        v1 = v1_manifest()["buildings"]
        n, sp = len(ids), 9.6
        night_glow(night)
        sc = scene("bc_sheet", (3400, 1550), night=night)
        xs = [i * sp for i in range(n)]
        for i, b in enumerate(ids):
            x = xs[n - 1 - i]
            cell_outline(sc, x, 0, 32.0)
            place(sc, b, x, 0, 32.0)
            if b in names:
                txt = "%s (NEW)\n%s %s" % (names[b][1], names[b][3], CLASS_WORD[names[b][2]])
            else:
                txt = "%s\n%s %s" % (v1[b]["name"], v1[b]["rarity"], CLASS_WORD[v1[b]["family"]])
            K.label(sc, txt, x, 8.4, 28.0, 0.7, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 5.4, 28.0, sp * n + 2.0)
        p = os.path.join(EVID, "BC_sheet_%s_%s%s.png" % (THEME, tag, "_night" if night else ""))
        K.do_render(sc, p)
        bpy.data.scenes.remove(sc)
        return p

    # -------------------------------------------------------------- round 2: strips + one theme sheet
    def building_strip(bid, h, tag):
        """round 2 strip: stars 1 | stars 3 | night (stars 3); on snow with the cell outline"""
        b = os.path.join(EVID, "BC_%s_%s" % (bid, tag))
        tiles = [tile_render(bid, h, b + "_t1.png", include=STAGES[1]),
                 tile_render(bid, h, b + "_t3.png"),
                 tile_render(bid, h, b + "_tn.png", night=True)]
        return stitch(tiles, b + ".png")

    def vstack(paths, dst):
        """stack row images top to bottom (Blender pixel rows run bottom-up)"""
        import numpy as np
        arrs = []
        for p in paths:
            img = bpy.data.images.load(p, check_existing=False)
            a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(a)
            arrs.append(a.reshape(img.size[1], img.size[0], 4))
            bpy.data.images.remove(img)
            os.remove(p)
        full = np.concatenate(arrs[::-1], axis=0)
        out = bpy.data.images.new("vstack", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = dst
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return dst

    def v1_snow_ids():
        """the shipped buildings that take snow (tools/snow_palettes.py ELIGIBLE, imported read-only)"""
        sys.path.insert(0, os.path.join(PROJ, "tools"))
        try:
            import snow_palettes as SP
            return set(SP.ELIGIBLE)
        finally:
            sys.path.pop(0)

    def theme_row(ids, path, mode):
        """one sheet row: day / night / snow (snow = snowy palette on the Base of every building that takes snow)"""
        night = mode == "night"
        names = {b[0]: b for b in ALL_BUILDINGS}
        v1 = v1_manifest()["buildings"]
        snowy = (v1_snow_ids() | set(SNOW_IDS)) if mode == "snow" else set()
        n, sp = len(ids), 9.6
        night_glow(night)
        sc = scene("bc_row", (4400, 1300), night=night)
        xs = [i * sp for i in range(n)]
        for i, b in enumerate(ids):
            x = xs[n - 1 - i]
            cell_outline(sc, x, 0, 32.0)
            place(sc, b, x, 0, 32.0, snow=b in snowy)
            if b in names:
                txt = "%s (NEW)\n%s %s" % (names[b][1], names[b][3], CLASS_WORD[names[b][2]])
            else:
                txt = "%s\n%s %s" % (v1[b]["name"], v1[b]["rarity"], CLASS_WORD[v1[b]["family"]])
            if mode == "snow":
                txt += "\n%s" % ("takes snow" if b in snowy else "no snow")
            K.label(sc, txt, x, 8.4, 28.0, 0.7, z=2.1)
        lm = bpy.data.materials.get("hac_label")
        if night and lm:                    # light labels on the night row (render only)
            for nd in lm.node_tree.nodes:
                if nd.type == "EMISSION":
                    nd.inputs["Color"].default_value = (0.85, 0.88, 0.95, 1.0)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 5.0, 28.0, sp * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def theme_sheet(tag):
        """all four new buildings beside four shipped ones; rows: day, night, snow"""
        for c in SHEET_SHIPPED:
            import_shipped(c)
        ids = [b[0] for b in ALL_BUILDINGS] + SHEET_SHIPPED
        b = os.path.join(EVID, "BC_sheet_%s_%s" % (THEME, tag))
        rows = [theme_row(ids, b + "_day.png", "day"), theme_row(ids, b + "_night.png", "night"),
                theme_row(ids, b + "_snow.png", "snow")]
        return vstack(rows, b + ".png")

    def renders(st, tag):
        out = {}
        write_snow_palette()
        rnd = 2 if tag.startswith("r2") else 1
        only = [x for x in os.environ.get("HAC_ONLY", "").split(",") if x]
        for bid, name, fam, rar, sig, hmax in active_specs():
            if ROUND[bid] != rnd or (only and bid not in only):
                continue
            if rnd == 1:
                out[bid] = building_sheet(bid, st[bid]["height"], tag, True)
                if bid in COMPARE:
                    out[bid + "_sheet"] = compare_sheet(bid, tag)
                    out[bid + "_sheet_night"] = compare_sheet(bid, tag, night=True)
            else:
                out[bid] = building_strip(bid, st[bid]["height"], tag)
        if rnd == 2 and os.environ.get("HAC_SHEET", "1") == "1":
            out["sheet"] = theme_sheet(tag)
        return out

    def main(mode, arg=None):
        sc, info = build()
        st, ok = stats(info)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "objects")}
                                      for b in st}}
        if mode == "stats":
            return result
        if mode == "all":
            assert ok, "a building is over budget / ceiling / envelope / band"
            K.export_set(sc, active_specs(), info, EXPORT, BUILD_JSON, GENERATOR)
            convert()
            os.makedirs(SCRATCH, exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        result["renders"] = renders(st, arg or "r1")
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def built_ids():
    return list(json.load(open(os.path.join(EXPORT, BUILD_JSON), encoding="utf-8"))["buildings"])


def write_snow_palette():
    snow = {K.PIDX[n]: K.hex_rgb(h) for n, h in SNOW_COLS.items()}

    def pix(x, y):
        c = x // K.COLW
        if c in snow:
            return snow[c]
        return K.hex_rgb(K.PALETTE[c][1]) if c < len(K.PALETTE) else (128, 128, 128)
    p = os.path.join(EXPORT, SNOW_FILE)
    K._write_png(p, K.TEX, K.TEX, pix)
    return p


def convert():
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note=THEME)
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = THEME
    m["set"] = SET
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_industrial_v1.py + art/blender/hac_suburban_kit.py "
                                            "(both read-only, re-pointed)")
    m["copy"] = ("art/export/%s/rbxmesh/*.mesh + art/export/%s/%s (+ %s) into <Studio content>/HAC/%s/ "
                 "(one flat folder)" % (SET, SET, PALETTE_FILE, SNOW_FILE, SET))
    ids = built_ids()
    m["order"] = [b[0] for b in ALL_BUILDINGS if b[0] in ids]
    m["heightBands"] = BANDS
    m["snowPalette"] = {"file": SNOW_FILE, "roofColours": SNOW_COLS}
    for bid, b in m["buildings"].items():
        b["subset"] = THEME
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(m, indent=1) + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by %s from art/export/%s/manifest.json. Do not hand-edit.\n" % (GENERATOR, SET))
        fh.write("return [==[" + compact + "]==]\n")
    write_snow_palette()
    check()
    return m


def check():
    """kit re-read of every .mesh + v2 extras: ids / names / classes, band, footprint, 4 parts, amber-only lights,
    ceiling (15 % over the v1 average), no stray files, v1 palette columns unchanged, snow copy, Luau in sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    ids = built_ids()
    assert m["format"] == FORMAT and set(m["buildings"]) == set(ids), "manifest ids"
    assert m["mesh_id_prefix"] == MESH_PREFIX
    rbx = os.path.join(EXPORT, "rbxmesh")
    listed = {o["mesh"] for b in m["buildings"].values() for o in b["objects"].values()}
    on_disk = {f for f in os.listdir(rbx) if f.endswith(".mesh")}
    assert listed == on_disk, ("stray / missing .mesh files", listed ^ on_disk)
    for bid, name, fam, rar, sig, hmax in ALL_BUILDINGS:
        if bid not in ids:
            continue
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig and b["name"] == name, bid
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        assert BANDS[rar][0] - 1e-3 <= hi[1] <= BANDS[rar][1] + 1e-3, (bid, "height band", hi[1])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert {o["group"] for o in b["objects"].values()} == set(K.GROUP_ORDER[:4]) and b["parts"] == 4, bid
        for o in b["objects"].values():
            if o["group"] == "stage1_lights":
                assert o["colours"] == ["lit_warm"], (bid, o["colours"])
        assert b["tris"] <= CEIL[rar]["ceiling"], (bid, "over the 15 % ceiling", b["tris"], CEIL[rar])
        print("  %-18s %-7s tris %4d / ceiling %4d  height %5.2f  size %s" % (bid, rar, b["tris"],
                                                                             CEIL[rar]["ceiling"], hi[1], b["size"]))
    v1p = {c["name"]: (c["hex"], c["column"]) for c in v1_manifest()["palette"]}
    for c in m["palette"]:
        if c["name"] in v1p:
            assert v1p[c["name"]] == (c["hex"], c["column"]), ("v1 palette column changed", c)
    assert len(m["palette"]) >= len(v1p)
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE)) and os.path.exists(os.path.join(EXPORT, SNOW_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/IndustrialManifestV2.luau out of sync with manifest.json"
    print("[industrial_v2] check OK: %d meshes, ceilings %s, manifest + Luau in sync" % (n, CEIL))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats", _argv[1] if len(_argv) > 1 else None)
        print("[industrial_v2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
