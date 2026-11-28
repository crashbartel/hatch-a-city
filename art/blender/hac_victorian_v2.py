"""Hatch a City - Victorian v2 (M14 Part 4: new Shop / Park buildings for the Victorian egg, art batch BC).
List fixed in docs/M14_PART4_CONTRACT.md section 5b from docs/m14/D2_new_buildings_list.md (ids may not change):

  vc_sweet_shop     Sweet Shop        Shop   Common   round 1
  vc_croquet_lawn   Croquet Lawn      Green  Common   round 2
  vc_hat_shop       Top Hat Shop      Shop   Rare     round 2
  vc_bandstand      Bandstand Green   Green  Rare     round 2

Pipeline: the v1 generator art/blender/hac_victorian_v1.py is IMPORTED READ-ONLY (its import re-points the shared kit
art/blender/hac_suburban_kit.py to the victorian palette and gives its helpers: vwin, sdoor, finial, beam, ...); this
file then re-points the kit's output to art/export/victorian_v2/ (mesh prefix rbxasset://HAC/victorian_v2/). Neither
file is edited. The palette is the v1 palette (columns 0..56, same order) plus any colours in NEW_COLOURS (none yet), so
hac_victorian_palette.png here is the v1 file's columns; the snow copy hac_victorian_palette_snow.png repaints the same
roof column as tools/snow_palettes.py does for victorian_v1 (vc_slate -> F0F4F8).
Same part structure as v1: <id>_Base, <id>_stage1_lights (lit_warm only), <id>_stage2_extras, <id>_stage3_resident.
Front = Blender +Y (Roblox -Z), origin bottom centre, footprint <= 7.4 (cell 8), no Anim parts.
Manifest: art/export/victorian_v2/manifest.json + studio/VictorianManifestV2.luau, same shape and `format` as v1 (so
studio/ImportVictorian.luau accepts it unchanged; mesh_id_prefix / texture point at victorian_v2).

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_victorian_v2.py -- <mode> [tag]
Modes: stats          build + stats (tris per part, height, footprint, ceiling)
       render [tag]   build + evidence renders (no export)
       all [tag]      build, export OBJ/FBX, convert .mesh v2.00 + self-check, manifest + Luau, snow palette, renders
Plain Python 3:
  python art/blender/hac_victorian_v2.py --check
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only
import hac_victorian_v1 as V1         # noqa: E402  v1 generator, read-only (its import re-points K: victorian palette)

THEME = "victorian"
SET = "victorian_v2"
EXPORT = os.path.join(PROJ, "art", "export", SET)
V1_EXPORT = os.path.join(PROJ, "art", "export", "victorian_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "BC")
SCRATCH = os.path.join(PROJ, "BC2_scratch")        # round 2 (round 1 used BC_scratch)
BLEND = os.path.join(SCRATCH, "hac_victorian_v2.blend")
LUAU = os.path.join(PROJ, "studio", "VictorianManifestV2.luau")
BUILD_JSON = "victorian_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_victorian_palette.png"
SNOW_FILE = "hac_victorian_palette_snow.png"
MESH_PREFIX = "rbxasset://HAC/%s/" % SET
FORMAT = V1.FORMAT                      # same manifest shape: ImportVictorian.luau asserts this string
SNOW_COLS = {"vc_slate": "F0F4F8"}      # = tools/snow_palettes.py SETS["victorian_v1"]
GENERATOR = "art/blender/hac_victorian_v2.py"

# ------------------------------------------------------------------ palette: v1 columns unchanged + appended colours
NEW_COLOURS = []                        # append-only; none needed in round 1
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
    ("vc_sweet_shop", "Sweet Shop", "Shop", "Common", None, 8.0),
    ("vc_croquet_lawn", "Croquet Lawn", "Green", "Common", None, 8.0),
    ("vc_hat_shop", "Top Hat Shop", "Shop", "Rare", None, 11.0),
    ("vc_bandstand", "Bandstand Green", "Green", "Rare", None, 11.0),
]
BANDS = V1.BANDS
CLASS_WORD = {"Shop": "Shop", "Green": "Park", "Home": "Home"}
# comparison rows for the sheets: two of the same rarity, one house, one of the next rarity up (shipped v1 OBJs)
COMPARE = {
    "vc_sweet_shop": ["vc_painted_cottage", "vc_row_house", "vc_widow_walk_house", "vc_tea_parlor"],
}
ROUND = {"vc_sweet_shop": 1, "vc_croquet_lawn": 2, "vc_hat_shop": 2, "vc_bandstand": 2}
# round 2 theme sheet: the four new buildings beside four shipped v1 ones (two Commons, the Rare Shop, a Rare Home)
SHEET_SHIPPED = ["vc_painted_cottage", "vc_row_house", "vc_tea_parlor", "vc_gabled_manor"]
# new buildings that take snow (tools/snow_palettes.py rule, measured in BC2_scratch/snow_cover.py)
SNOW_IDS = ["vc_sweet_shop", "vc_hat_shop", "vc_bandstand"]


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
    beam, vwin, sdoor, finial = V1.beam, V1.vwin, V1.sdoor, V1.finial
    octwin, mansard, sdormer, cresting, iron_fence, lamp = (V1.octwin, V1.mansard, V1.sdormer, V1.cresting,
                                                            V1.iron_fence, V1.lamp)

    def jar(b, x, y, z, h, mat, r=0.13):
        """a sweet jar: 6-sided glass-coloured body + gold lid"""
        b.cyl((x, y, z), r, h, mat, sides=6)
        b.box((x, y, z + h + 0.04), (r * 1.5, r * 1.5, 0.08), "vc_gold")

    def bow(b, lit, side, dist, u, z0, w, h, d, wall="vc_plum_dark", frame="vc_cream", roof="vc_slate", C=(0, 0)):
        """cheap 3-sided bow window (about half the kit bay_window's triangles): body, slate cap, cream frames,
        one amber pane per face in `lit`, a sill"""
        R, at = facade(side, dist, C)
        i = d * 0.8
        top = z0 + h + 0.5
        pts = [(-w / 2, 0.0), (w / 2, 0.0), (w / 2 - i, d), (-w / 2 + i, d)]
        b.ring_solid([at(u + p, q, z0) for p, q in pts], [at(u + p, q, top) for p, q in pts], wall)
        o = 0.14
        p2 = [(-w / 2 - o, -0.02), (w / 2 + o, -0.02), (w / 2 - i + o * 0.4, d + o), (-w / 2 + i - o * 0.4, d + o)]
        b.ring_solid([at(u + p, q, top) for p, q in p2], [at(u + p * 0.85, q * 0.25, top + 0.42) for p, q in p2],
                     roof, cap_a=frame)
        vc = z0 + 0.25 + h / 2
        fw = w - 2 * i
        b.box(at(u, d, vc), (fw - 0.1, 0.1, h + 0.14), frame, R)
        lit.box(at(u, d + 0.065, vc), (fw - 0.3, 0.04, h - 0.1), "lit", R)
        for s in (-1, 1):
            ang = math.degrees(math.atan2(d, i)) * (-s)
            Rs = R @ Matrix.Rotation(math.radians(ang), 3, "Z")
            p = at(u + s * (w / 2 - i / 2), d / 2, vc)
            nrm = Rs @ Vector((0, 1, 0))
            sw = math.hypot(i, d)
            b.box(p, (sw - 0.08, 0.1, h + 0.14), frame, Rs)
            lit.box(p + nrm * 0.065, (sw - 0.28, 0.04, h - 0.1), "lit", Rs)
        b.box(at(u, d * 0.5 + 0.06, vc - h / 2 - 0.12), (w + 0.1, d + 0.14, 0.1), frame, R)

    # ============================================================== Common Shop: Sweet Shop
    def b_sweet_shop(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, WT = 0.3, 3.3, 5.4
        X0, X1, Y0, Y1 = -2.0, 2.0, -2.6, 0.75
        K.path_strip(base, -3.5, 3.5, Y1 + 0.1, 3.5, G, mat="path_stone")          # shop pavement
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + 0.1, G - 0.02, P0, "vc_stone")
        base.bounds(X0, X1, Y0, Y1, P0, WT, "vc_plum")
        # shopfront: cream pilasters, plain cream sign band (no letters) with a wrapped-sweet emblem
        for x in (X0 + 0.12, X1 - 0.12):
            base.box((x, Y1 + 0.08, (P0 + F1) / 2), (0.26, 0.16, F1 - P0), "vc_cream")
        base.bounds(X0 - 0.12, X1 + 0.12, Y1, Y1 + 0.18, F1 - 0.05, F1 + 0.5, "vc_cream")
        base.ico((0.0, Y1 + 0.24, F1 + 0.22), 0.2, "vc_rose", sub=1, scale_=(1.5, 0.6, 0.95))
        for s in (-1, 1):
            base.cone((s * 0.28, Y1 + 0.24, F1 + 0.22), 0.16, 0.26 * s, "vc_gold", sides=4, R=rot_xyz(y=90))
        # the bow window full of sweet jars (plum-dark bay, cream frames, amber glow behind)
        BU, BZ, BH, BD = -0.65, 0.5, 1.55, 0.72
        bow(base, lit, "front", Y1, BU, BZ, 2.4, BH, BD)
        yj = Y1 + BD + 0.15
        zs = BZ + 0.25 - 0.03
        for dx, h, m in ((-0.3, 0.46, "vc_rose"), (0.0, 0.6, "flower_yellow"), (0.3, 0.46, "door_teal")):
            jar(base, BU + dx, yj, zs, h, m, r=0.14)
        # glazed door with lit transom + one step
        sdoor(base, lit, "front", Y1, 1.25, P0, w=0.85, h=2.05, mat="vc_green_dark", glass=True)
        K.porch_steps(base, 1.25, Y1, P0, w=0.95, n=1, tread=0.3, mat="vc_stone", z_ground=G)
        # pink / cream striped awning across the front, scalloped valance, iron brackets
        AY0, AY1, AZ0, AZ1 = Y1 + 0.18, Y1 + 1.0, F1 - 0.1, F1 - 0.42
        n = 5
        for i in range(n):
            x0 = X0 - 0.15 + (X1 - X0 + 0.3) * i / n
            x1 = X0 - 0.15 + (X1 - X0 + 0.3) * (i + 1) / n
            m = ("vc_rose", "vc_cream")[i % 2]
            beam(base, ((x0 + x1) / 2, AY0, AZ0), ((x0 + x1) / 2, AY1, AZ1), x1 - x0 - 0.01, 0.08, m)
            base.prism([(-(x1 - x0) / 2 + 0.005, 0), ((x1 - x0) / 2 - 0.005, 0), (0, -0.28)], -0.03, 0.03, m,
                       Matrix.Translation(((x0 + x1) / 2, AY1 + 0.02, AZ1 - 0.02)) @ rot_xyz(x=90).to_4x4())
        for x in (X0 + 0.05, X1 - 0.05):
            beam(base, (x, Y1 + 0.05, AZ0 - 0.75), (x, AY1 - 0.1, AZ1 - 0.02), 0.06, 0.06, "vc_iron")
        # upper floor: two hooded windows; front gable (rose fill) with a lit round window; finial; chimney
        vwin(base, lit, "front", Y1, -0.9, 4.55, 0.62, 1.05, head="hood", pane="lace")
        vwin(base, lit, "front", Y1, 0.9, 4.55, 0.62, 1.05, head="hood", pane="lit")
        zr = K.gable_roof(base, 0, (Y0 + Y1) / 2, Y1 - Y0, X1 - X0, WT, 1.75, axis="y", over=0.3, ext=0.3, t=0.2,
                          roof="vc_slate", fill="vc_rose", trim="vc_cream", soffit="vc_slate_dark")
        vwin(base, lit, "front", Y1, 0.0, WT + 0.6, 0.5, 0.62, head=None, pane="lit", cross=False)
        finial(base, 0, Y1 + 0.32, zr - 0.12, h=0.55)
        K.chimney(base, -1.15, -1.85, WT + 0.3, 7.2, w=0.45, d=0.45, mat="vc_brick", cap="vc_stone", pot=False)
        # side and back: plain windows (the backs of v1 buildings are dressed too, A16)
        vwin(base, lit, "right", X1, -0.2, 4.55, 0.6, 1.05, C=(0, (Y0 + Y1) / 2), head=None, pane="lit", cross=False)
        vwin(base, lit, "back", -Y0, 0.0, 1.9, 0.7, 1.2, head=None, pane="dark", cross=False)
        # lollipop bracket sign: iron arm out from the left corner, a rose disc with a cream pinwheel swirl + stick
        SX, SZ = X0 + 0.08, 5.15
        beam(base, (SX, Y1, SZ), (SX, Y1 + 1.05, SZ), 0.07, 0.07, "vc_iron")
        DY, DZ = Y1 + 0.75, SZ - 0.58
        base.cyl((SX - 0.04, DY, DZ), 0.5, 0.08, "vc_rose", sides=8, R=rot_xyz(y=90))
        for a in (0, 60, 120):
            base.box((SX, DY, DZ), (0.12, 0.94, 0.11), "vc_cream", rot_xyz(x=a))
        base.box((SX, DY, DZ - 0.75), (0.08, 0.08, 0.5), "vc_cream")
        # stage 2: sweets cart with a striped canopy and jars, a flower tub by the door
        CX, CY = -2.55, 2.55
        ex.bounds(CX - 0.55, CX + 0.55, CY - 0.3, CY + 0.3, G + 0.3, G + 0.78, "vc_cream")
        ex.bounds(CX - 0.6, CX + 0.6, CY - 0.33, CY + 0.33, G + 0.78, G + 0.84, "vc_plum")
        for sx in (-1, 1):
            ex.cyl((CX + sx * 0.38, CY + 0.34, G + 0.28), 0.27, 0.06, "vc_plum_dark", sides=6, R=rot_xyz(x=-90))
            ex.box((CX + sx * 0.5, CY - 0.25, G + 1.25), (0.05, 0.05, 0.85), "vc_iron")
        for i, m in enumerate(("vc_rose", "vc_cream", "vc_rose")):
            ex.box((CX - 0.42 + 0.42 * i, CY - 0.05, G + 1.68), (0.42, 0.85, 0.06), m, rot_xyz(x=-12))
        jar(ex, CX + 0.15, CY + 0.05, G + 0.84, 0.34, "flower_yellow", r=0.12)
        ex.cyl((2.75, 1.45, G), 0.3, 0.42, "vc_stone", sides=6, r2=0.34)
        ex.ico((2.75, 1.45, G + 0.6), 0.32, "hedge", sub=1, under="leaf_dark")
        # stage 3: the shopkeeper on the pavement by the door
        K.resident(res, (0.45, 2.0, G), shirt="vc_rose", apron="vc_cream", s=0.6, detail=False)

    # ============================================================== ROUND 2 (worker BC2)
    def hoop(b, x, y, w=0.36, h=0.34, mat="trim_white", rz=0.0):
        """a croquet hoop: two legs + a top bar (thin white boxes)"""
        R = rot_xyz(z=rz)
        for s in (-1, 1):
            b.box(Vector((x, y, G + h / 2)) + R @ Vector((s * w / 2, 0, 0)), (0.05, 0.05, h), mat, R)
        b.box((x, y, G + h), (w + 0.05, 0.05, 0.05), mat, R)

    def park_bench(b, x, y, w=1.3, R=None, seat="porch_wood", frame="vc_iron"):
        """Victorian park bench facing R's +Y: wooden seat + back, two iron end frames"""
        R = R if R is not None else Matrix.Identity(3)
        P = lambda dx, dy, dz: Vector((x, y, G)) + R @ Vector((dx, dy, dz))  # noqa: E731
        b.box(P(0, 0.02, 0.44), (w, 0.42, 0.07), seat, R)
        b.box(P(0, -0.2, 0.75), (w, 0.07, 0.4), seat, R @ rot_xyz(x=-10))
        for s in (-1, 1):
            b.box(P(s * (w / 2 - 0.08), -0.02, 0.42), (0.07, 0.5, 0.84), frame, R)

    # ============================================================== Common Park: Croquet Lawn
    def b_croquet_lawn(S):
        """a striped croquet lawn with hoops and a peg, low clipped hedges on two sides, an iron bench, one
        gaslight; a big chestnut tree in the back corner is the height (5 to 8 band)"""
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        # the court: stone kerb, mown stripes (lawn plate + darker stripes running front to back)
        CX0, CX1, CY0, CY1 = -2.55, 2.55, -2.15, 2.55
        base.bounds(CX0 - 0.12, CX1 + 0.12, CY0 - 0.12, CY1 + 0.12, G - 0.02, G + 0.03, "vc_stone")
        base.bounds(CX0, CX1, CY0, CY1, G - 0.02, G + 0.05, "lawn")
        n = 6
        for i in range(1, n, 2):
            x0 = CX0 + (CX1 - CX0) * i / n
            x1 = CX0 + (CX1 - CX0) * (i + 1) / n
            base.bounds(x0, x1, CY0, CY1, G - 0.02, G + 0.06, "hedge")
        # hoops (six-hoop pattern, shrunk) and the striped centre peg
        for x, y in ((-1.7, 1.75), (1.7, 1.75), (-0.65, 0.65), (0.65, -0.35), (-1.7, -1.35), (1.7, -1.35)):
            hoop(base, x, y)
        base.cyl((0.0, 0.2, G), 0.07, 0.62, "vc_cream", sides=4, rot=45)
        for k, m in enumerate(("door_navy", "door_red", "vc_iron", "flower_yellow")):
            base.cyl((0.0, 0.2, G + 0.3 + 0.075 * k), 0.085, 0.07, m, sides=4, rot=45)
        # low clipped hedges: along the back and down the left side, round topiary balls at the ends
        K.hedge(base, -3.45, 3.45, -3.45, -2.85, G, h=0.75, mat="leaf_dark", c=0.15)
        K.hedge(base, -3.45, -2.85, -2.85, 2.25, G, h=0.75, mat="leaf_dark", c=0.15)
        for x, y in ((-3.15, 2.65), (3.15, -3.15)):
            base.ico((x, y, G + 0.5), 0.42, "hedge", sub=1, under="leaf_dark")
        # gravel walk across the front with a low iron edge rail, the gaslight at the corner
        K.path_strip(base, -3.5, 3.5, CY1 + 0.25, 3.5, G, mat="path_stone")
        iron_fence(base, -2.3, -0.5, CY1 + 0.22, h=0.42, n=4)
        iron_fence(base, 0.5, 2.3, CY1 + 0.22, h=0.42, n=4)
        lamp(base, lit, 2.95, 3.05, h=2.2)
        # flower border at the foot of the left hedge
        K.flower_bed(base, -2.8, -2.6, -1.9, 1.9, ("vc_rose", "flower_lilac"), z=G, n=3, edge="vc_stone",
                     leaf="leaf_dark", r=0.13)
        # the iron bench in front of the back hedge, facing the court
        park_bench(base, -0.9, -2.55, w=1.5)
        # the height: a big chestnut tree in the back right corner (with a cream-flower blob or two)
        K.small_tree(base, 2.0, -2.05, G, h=4.95, r=1.55, mat="leaf_dark", under="leaf_dark", trunk="wood_dark",
                     second=True)
        # stage 2: the mallet rack (four mallets) and four balls on the lawn
        RX, RY = -1.9, -2.45
        ex.bounds(RX - 0.45, RX + 0.45, RY - 0.12, RY + 0.12, G, G + 0.1, "wood_dark")
        ex.bounds(RX - 0.45, RX + 0.45, RY - 0.05, RY + 0.05, G + 0.7, G + 0.78, "wood_dark")
        for k, m in enumerate(("door_navy", "door_red", "vc_iron", "flower_yellow")):
            x = RX - 0.33 + 0.22 * k
            ex.box((x, RY + 0.08, G + 0.45), (0.04, 0.04, 0.8), "porch_wood")
            ex.box((x, RY + 0.08, G + 0.08), (0.11, 0.26, 0.11), m)
        for (x, y), m in zip(((-1.2, 1.15), (0.3, 0.95), (1.25, -0.8), (-0.35, -1.0)),
                             ("door_navy", "door_red", "vc_iron", "flower_yellow")):
            ex.ico((x, y, G + 0.13), 0.12, m, sub=1)
        # stage 3: a player mid-swing (body turned, mallet swung forward-down towards a ball)
        RR = rot_xyz(z=-30)
        px, py = 0.85, 1.55
        K.resident(res, (px, py, G), R=RR, shirt="vc_cream", s=0.6, hat="vc_green", wave=False, detail=False)
        hand = Vector((px, py, G)) + RR @ Vector((0.0, 0.32, 0.62))
        tip = Vector((px, py, G)) + RR @ Vector((0.15, 0.95, 0.14))
        beam(res, hand, tip, 0.05, 0.05, "porch_wood")
        res.box(tip, (0.3, 0.12, 0.12), "door_red", RR)

    # ============================================================== Rare Shop: Top Hat Shop
    def b_hat_shop(S):
        """green two-storey shop: deep display window with three hat stands, gold top-hat bracket sign, cream
        sign band with a hat emblem (no letters), mansard with three dormers (the centre one tall)"""
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, TOP = 0.3, 3.45, 6.3
        X0, X1, Y0, Y1 = -2.75, 2.75, -2.6, 0.55
        K.path_strip(base, -3.5, 3.5, Y1 + 0.1, 3.5, G, mat="path_stone")
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + 0.1, G - 0.02, P0, "vc_stone")
        base.bounds(X0, X1, Y0, Y1, P0, TOP, "vc_green")
        # shopfront: dark-green pilasters and bulkhead, cream sign band with a gold top-hat emblem
        for x in (X0 + 0.14, X1 - 0.14, 0.82):
            base.box((x, Y1 + 0.09, (P0 + F1) / 2), (0.28, 0.18, F1 - P0), "vc_green_dark")
        base.bounds(X0 - 0.12, X1 + 0.12, Y1, Y1 + 0.2, F1 - 0.05, F1 + 0.55, "vc_cream")
        base.cyl((-0.3, Y1 + 0.2, F1 + 0.08), 0.3, 0.05, "vc_gold", sides=6, R=rot_xyz(x=-90), rot=0)
        base.box((-0.3, Y1 + 0.24, F1 + 0.3), (0.34, 0.06, 0.38), "vc_gold")
        base.box((-0.3, Y1 + 0.27, F1 + 0.17), (0.36, 0.06, 0.07), "vc_plum")
        # the display window: lit back pane, a plum shelf, three hat stands, an open cream frame in front
        DX0, DX1, DZ0, DZ1, DD = X0 + 0.3, 0.66, P0 + 0.5, F1 - 0.2, 0.55
        base.bounds(DX0, DX1, Y1, Y1 + DD, P0, DZ0, "vc_green_dark")                    # bulkhead
        base.bounds(DX0, DX1, Y1, Y1 + DD, DZ0, DZ0 + 0.08, "vc_plum_dark")             # shelf
        lit.bounds(DX0 + 0.05, DX1 - 0.05, Y1 + 0.0, Y1 + 0.04, DZ0 + 0.08, DZ1 - 0.05, "lit")
        base.bounds(DX0 - 0.08, DX1 + 0.08, Y1, Y1 + DD + 0.06, DZ1, DZ1 + 0.16, "vc_cream")   # head
        for x in (DX0 - 0.04, DX1 + 0.04, DX0 + (DX1 - DX0) / 3, DX0 + 2 * (DX1 - DX0) / 3):
            base.box((x, Y1 + DD, (DZ0 + DZ1) / 2 + 0.04), (0.08, 0.08, DZ1 - DZ0), "vc_cream")
        base.bounds(DX0 - 0.08, DX1 + 0.08, Y1 + DD - 0.05, Y1 + DD + 0.06, DZ0 - 0.05, DZ0 + 0.06, "vc_cream")
        for k, (hat, band) in enumerate((("vc_iron", "vc_rose"), ("vc_plum_dark", "vc_gold"), ("vc_iron", "vc_lace"))):
            x = DX0 + (DX1 - DX0) * (k + 0.5) / 3
            y = Y1 + 0.3
            z = DZ0 + 0.08
            hz = z + 0.75 + 0.15 * (k % 2)
            base.cyl((x, y, z), 0.04, hz - z, "vc_brass", sides=4)
            base.cyl((x, y, hz), 0.26, 0.04, hat, sides=6)
            base.cyl((x, y, hz + 0.04), 0.16, 0.42, hat, sides=6, r2=0.17)
            base.cyl((x, y, hz + 0.06), 0.17, 0.09, band, sides=6)
        # glazed door with a lit transom, one step; a lantern beside it
        sdoor(base, lit, "front", Y1, 1.75, P0, w=0.9, h=2.15, mat="vc_green_dark", glass=True)
        K.porch_steps(base, 1.75, Y1, P0, w=1.0, n=1, tread=0.3, mat="vc_stone", z_ground=G)
        # upper floor: three tall pedimented windows, cream belt and cornice
        for u, pane in ((-1.75, "lace"), (0.0, "lit"), (1.75, "lit")):
            vwin(base, lit, "front", Y1, u, F1 + 1.5, 0.66, 1.3, head="pediment", pane=pane)
        base.bounds(X0 - 0.15, X1 + 0.15, Y0 - 0.15, Y1 + 0.2, TOP, TOP + 0.25, "vc_cream")
        zt = mansard(base, X0, X1, Y0, Y1, TOP + 0.25, 1.65, inset=0.55, over=0.1, curb=None)
        for x, pane in ((-1.75, "lace"), (1.75, "lit")):
            sdormer(base, lit, x, Y1 + 0.0, TOP + 0.4, w=0.8, h=0.9, depth=1.0, wall="vc_cream",
                    frame="vc_green_dark", pane=pane, rise=0.4, cross=False)
        # the tall centre dormer: round-headed lit window under a pediment and a gold finial
        CW, CZ0, CH = 1.1, TOP + 0.4, 1.55
        base.bounds(-CW / 2, CW / 2, Y1 - 1.05, Y1, CZ0, CZ0 + CH, "vc_cream")
        zc = K.gable_roof(base, 0.0, Y1 - 0.5, 1.0, CW, CZ0 + CH, 0.55, axis="y", over=0.12, ext=0.1, t=0.1,
                          roof="vc_slate", fill="vc_cream", trim="vc_cream", soffit="vc_slate_dark")
        vwin(base, lit, "front", Y1, 0.0, CZ0 + 0.75, 0.55, 0.9, head=None, frame="vc_green_dark", pane="lit",
             cross=True)
        finial(base, 0.0, Y1 + 0.08, zc - 0.1, h=0.5)
        # the gold top-hat bracket sign at the right corner (iron arm out over the pavement)
        SX, SZ = X1 - 0.12, F1 + 1.75
        beam(base, (SX, Y1, SZ), (SX, Y1 + 1.1, SZ), 0.07, 0.07, "vc_iron")
        beam(base, (SX, Y1, SZ - 0.5), (SX, Y1 + 0.7, SZ), 0.05, 0.05, "vc_iron")
        HY, HZ = Y1 + 0.8, SZ - 0.95
        base.box((SX, HY, SZ - 0.15), (0.03, 0.03, 0.3), "vc_iron")
        base.cyl((SX, HY, HZ), 0.4, 0.07, "vc_gold", sides=6)
        base.cyl((SX, HY, HZ + 0.07), 0.25, 0.55, "vc_gold", sides=6, r2=0.27)
        base.cyl((SX, HY, HZ + 0.1), 0.265, 0.13, "vc_plum", sides=6)
        # sides and back (dressed, A16)
        vwin(base, lit, "back", -Y0, 0.0, F1 + 1.5, 0.6, 1.2, head="hood", pane="dark", cross=False)
        # stage 2: striped hatbox stacks by the window, a bench on the pavement
        for (x, y), stack in (((-2.75, 2.15), (("vc_rose", 0.32), ("vc_lace", 0.26), ("vc_mauve", 0.2))),
                              ((-1.75, 2.55), (("vc_mauve", 0.28), ("vc_rose", 0.22)))):
            z = G
            for m, r in stack:
                ex.cyl((x, y, z), r, 0.32, m, sides=6, top="vc_cream")
                z += 0.32
        park_bench(ex, 1.55, 2.6, w=1.4)
        # stage 3: the shopkeeper in a tall top hat on the pavement
        K.resident(res, (0.15, 1.7, G), shirt="vc_plum", s=0.6, hat="vc_iron", detail=False)
        res.cyl((0.15, 1.7, G + 1.66 * 0.6), 0.16, 0.3, "vc_iron", sides=6)

    # ============================================================== Rare Park: Bandstand Green
    def b_bandstand(S):
        """an octagonal cream-and-green iron bandstand on a lawn with flower borders: stone plinth, green posts,
        cream scalloped valance, flared slate roof with a little lantern and a tall gold finial (the height)"""
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        CX, CY = 0.0, -0.55
        RP, PZ = 2.45, G + 0.7                        # platform radius / deck height
        RO = 22.5                                     # octagon rotation (a flat face to the front)
        base.cyl((CX, CY, G - 0.02), RP + 0.15, 0.12, "path_stone", sides=8, rot=RO)
        base.cyl((CX, CY, G), RP, PZ - G - 0.08, "vc_stone", sides=8, rot=RO)
        base.cyl((CX, CY, PZ - 0.08), RP + 0.06, 0.08, "vc_cream", sides=8, rot=RO, top="porch_wood")
        K.porch_steps(base, CX, CY + RP * math.cos(math.radians(22.5)) - 0.05, PZ, w=1.2, n=2, tread=0.28,
                      mat="vc_stone", z_ground=G)
        K.path_strip(base, -0.6, 0.6, CY + RP + 0.55, 3.55, G, mat="path_stone")
        # posts at the octagon corners, rails on every face but the front
        RC, EZ = RP - 0.2, 4.35
        corners = [(CX + RC * math.cos(math.radians(RO + 45 * i)), CY + RC * math.sin(math.radians(RO + 45 * i)))
                   for i in range(8)]
        for x, y in corners:
            base.cyl((x, y, PZ), 0.08, EZ - PZ, "vc_green", sides=4, rot=45)
        for i in range(8):
            (xa, ya), (xb, yb) = corners[i], corners[(i + 1) % 8]
            mx, my = (xa + xb) / 2, (ya + yb) / 2
            if my - CY > RC * 0.8:                    # the front face stays open (steps)
                continue
            beam(base, (xa, ya, PZ + 0.45), (xb, yb, PZ + 0.45), 0.1, 0.5, "vc_green_dark")
        # cream eave ring with a scalloped valance (two points per face)
        base.cyl((CX, CY, EZ), RP + 0.42, 0.18, "vc_cream", sides=8, rot=RO)
        RV = (RP + 0.3) * math.cos(math.radians(22.5))
        for i in range(8):
            a = math.radians(RO + 22.5 + 45 * i)
            n = Vector((math.cos(a), math.sin(a), 0.0))
            Rz = Matrix.Rotation(a - math.pi / 2, 4, "Z")
            side = 2 * RV * math.tan(math.radians(22.5))
            for k in (-1, 1):
                p = Vector((CX, CY, EZ)) + n * RV
                M = Matrix.Translation(p) @ Rz @ Matrix.Translation((k * side / 4, 0, 0)) @ rot_xyz(x=90).to_4x4()
                base.prism([(-side / 4 + 0.02, 0.0), (side / 4 - 0.02, 0.0), (0.0, -0.36)], -0.04, 0.04,
                           "vc_cream", M)
        # roof: a shallow flare then a steep slate cone, a little green lantern, a tall gold finial
        z1 = EZ + 0.18
        base.cyl((CX, CY, z1), RP + 0.42, 0.55, "vc_slate", sides=8, r2=RP - 0.35, rot=RO)
        z2 = z1 + 0.55
        base.cone((CX, CY, z2), RP - 0.35, 1.95, "vc_slate", sides=8, rot=RO, under="vc_slate_dark")
        LZ = z2 + 1.35
        base.cyl((CX, CY, LZ), 0.42, 0.55, "vc_green", sides=8, rot=RO)
        lit.cyl((CX, CY, LZ + 0.14), 0.44, 0.26, "lit", sides=8, rot=RO)
        base.cyl((CX, CY, LZ + 0.55), 0.55, 0.08, "vc_cream", sides=8, rot=RO)
        base.cone((CX, CY, LZ + 0.63), 0.55, 0.6, "vc_slate", sides=8, rot=RO, under="vc_slate_dark")
        fz = LZ + 1.15
        base.cyl((CX, CY, fz), 0.06, 1.05, "vc_gold", sides=4)
        base.ico((CX, CY, fz + 0.35), 0.15, "vc_gold", sub=1)
        base.cone((CX, CY, fz + 1.0), 0.1, 0.4, "vc_gold", sides=4)
        base.box((CX + 0.18, CY, fz + 0.75), (0.36, 0.03, 0.16), "vc_gold")      # pennant
        # flower borders across the front, clipped shrubs at the back, two lamps on the path
        K.flower_bed(base, -3.4, -1.15, 2.75, 3.35, ("vc_rose", "flower_lilac", "flower_yellow"), z=G, n=4,
                     edge="vc_stone", leaf="leaf_dark", seed=1)
        K.flower_bed(base, 1.15, 3.4, 2.75, 3.35, ("flower_lilac", "vc_rose", "flower_yellow"), z=G, n=4,
                     edge="vc_stone", leaf="leaf_dark", seed=2)
        for x, y in ((-3.05, -3.05), (3.05, -3.05)):
            K.topiary_cone(base, x, y, G, h=1.3, r=0.4, mat="leaf_dark", pot=None)
        lamp(base, lit, -0.95, 3.0, h=1.7)
        lamp(base, lit, 0.95, 3.0, h=1.7)
        # stage 1 (with the windows above): the lamp ring under the eaves
        for i in range(8):
            a = math.radians(RO + 45 * i)
            lit.box((CX + (RP + 0.1) * math.cos(a), CY + (RP + 0.1) * math.sin(a), EZ - 0.12), (0.2, 0.2, 0.2), "lit")
        # stage 2: striped deck chairs on the lawn and music stands on the deck
        for (x, y, rz), m in (((-2.9, 1.2, -115), "vc_rose"), ((-2.55, 2.2, -135), "door_teal"),
                              ((2.75, 1.7, 120), "vc_rose")):
            Rc = rot_xyz(z=rz)
            P = lambda dx, dy, dz: Vector((x, y, G)) + Rc @ Vector((dx, dy, dz))  # noqa: E731
            ex.box(P(0, 0.12, 0.25), (0.6, 0.5, 0.05), m, Rc @ rot_xyz(x=-12))
            ex.box(P(0, -0.22, 0.55), (0.6, 0.06, 0.7), m, Rc @ rot_xyz(x=-25))
            ex.box(P(0, -0.2, 0.56), (0.2, 0.08, 0.7), "vc_cream", Rc @ rot_xyz(x=-25))
        for x, y in ((-0.75, -1.3), (0.75, -1.3)):
            ex.cyl((x, y, PZ), 0.03, 0.95, "vc_iron", sides=4)
            ex.box((x, y + 0.04, PZ + 1.0), (0.42, 0.04, 0.3), "vc_iron", rot_xyz(x=-25))
            ex.box((x, y + 0.08, PZ + 1.02), (0.34, 0.02, 0.22), "vc_cream", rot_xyz(x=-25))
        # stage 3: the brass player at the front of the bandstand
        bx, by = 0.55, CY + 0.95
        K.resident(res, (bx, by, PZ), shirt="door_red", s=0.6, hat="vc_iron", wave=False, detail=False)
        res.cyl((bx + 0.2, by + 0.3, PZ + 0.8), 0.06, 0.5, "vc_brass", sides=6, R=rot_xyz(x=-70))
        res.cone((bx + 0.2, by + 0.82, PZ + 0.99), 0.2, 0.3, "vc_brass", sides=8, R=rot_xyz(x=110))
        res.ico((bx + 0.2, by + 0.2, PZ + 0.68), 0.14, "vc_brass", sub=1, scale_=(1.0, 0.6, 1.0))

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
        "vc_sweet_shop": b_sweet_shop,
        "vc_croquet_lawn": b_croquet_lawn,
        "vc_hat_shop": b_hat_shop,
        "vc_bandstand": b_bandstand,
    }.items()}

    def active_specs():
        return [b for b in ALL_BUILDINGS if b[0] in BUILD_FN]

    def build():
        sc, info = K.build_buildings("hac_victorian_v2", active_specs(), BUILD_FN, palette_path=K.PALETTE_PATH)
        m = bpy.data.materials.get("lit_warm")          # render-only (as v1): keep the amber from clipping to yellow
        bs = m.node_tree.nodes.get("Principled BSDF") if m else None
        if bs and "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = 0.55
        return sc, info

    def stats(info):
        specs = active_specs()
        st, ok = K.building_stats(info, specs, tag="victorian_v2")
        for bid, name, fam, rar, sig, hmax in specs:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["inBand"] = lo <= h <= hi
            st[bid]["ceiling"] = CEIL[rar]["ceiling"]
            good = lo <= h <= hi and st[bid]["tris"] <= CEIL[rar]["ceiling"]
            ok = ok and good
            print("[victorian_v2] %-18s %-7s tris %4d / ceiling %4d (theme avg %.0f) height %5.2f band %.1f-%.1f %s"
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
                                            "art/blender/hac_victorian_v1.py + art/blender/hac_suburban_kit.py "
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
    assert json.loads(body) == m, "studio/VictorianManifestV2.luau out of sync with manifest.json"
    print("[victorian_v2] check OK: %d meshes, ceilings %s, manifest + Luau in sync" % (n, CEIL))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats", _argv[1] if len(_argv) > 1 else None)
        print("[victorian_v2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
