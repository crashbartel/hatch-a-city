"""Hatch a City - Contemporary set v1 (shop egg #2 `contemporary`, shown to players as "Modern"; 10 ct_* buildings).
Contract: docs/FREEBUILD_PASS.md sections 0, 1, 4. Catalog: src/shared/Buildings.luau. Notes: docs/ART_CONTEMPORARY.md.
Reference docs/reference/freebuild/theme_2_contemporary.png was used for STYLE only (glass, white slabs, warm lit
sky-garden notches); no real building is copied.

  ct_glass_bungalow      Glass Bungalow           Home   Common     glass living room under one wide white roof slab
  ct_cube_house          Cube House               Home   Common     two offset white cubes, roof deck
  ct_courtyard_home      Courtyard Home           Home   Common     U-plan: white wing, timber wing, glass wing, courtyard tree
  ct_cantilever_villa    Cantilever Villa         Home   Rare       white box cantilevered over a pool, blade wall, roof pavilion
  ct_skyline_duplex      Skyline Duplex           Home   Rare       two white-framed glass townhouses, staggered, balconies
  ct_garden_pavilion     Garden Pavilion          Green  Rare       white canopy ring on columns, tree through the middle, cafe pod
  ct_terrace_tower       Terrace Tower            Home   Legendary  terraces cascade to the front-right, blade wall, roof pool
  ct_infinity_residence  Infinity Residence       Home   Legendary  stacked shifted boxes, infinity pool spilling off a cantilever
  ct_atrium_lofts        Atrium Gallery Lofts     Shop   Legendary  white loft block, glass atrium rising to a lantern, shop floor
  ct_skygarden_tower     Skygarden Tower          Green  Mythic     slender glass tower, two sky-garden notches, white spine, crown

Look (kept apart from the retired toy-like `modern` md_* set): two glass tones (light sky glass + deep teal reflection
stripes / bands), white concrete as the brightest value, dark bronze trim lines and mullions, green roof gardens,
warm interior light in deeper amber (`lit_amber`, appended emissive column) on only ~15-20 % of the bays, grouped. No pitched roofs.

Same pipeline as the Seaside set: the SHARED kit art/blender/hac_suburban_kit.py is imported READ-ONLY and re-pointed
at runtime (never edited): suburban palette columns 0..38 kept, contemporary columns appended, written as
art/export/contemporary_v1/hac_contemporary_palette.png; mesh prefix rbxasset://HAC/contemporary_v1/.
Front = Blender +Y (Roblox -Z), origin bottom centre, design studs at FOOT 7.4, footprint <= 7.4.
No Anim parts: the Mythic uses the themed `contemporary_mythic` signature as a whole-model effect.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_contemporary_v1.py -- <mode> [tag]
Modes: lineup [tag]   build + stats + line-up renders (iteration)
       close [ids]    build + perspective close-ups
       all [tag]      build, export OBJ/FBX, convert .mesh v2.00, manifest + Luau, .blend, all renders
Plain Python 3:
  python art/blender/hac_contemporary_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

K.OPEN_BACKS = True                   # kit 1.1 opt-in: facade boxes drop their hidden back face (tri budget)

THEME = "contemporary"
EXPORT = os.path.join(PROJ, "art", "export", "contemporary_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "freebuild")
BLEND = os.path.join(HERE, "hac_contemporary_v1.blend")
LUAU = os.path.join(PROJ, "studio", "ContemporaryManifest.luau")
BUILD_JSON = "contemporary_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_contemporary_palette.png"
MESH_PREFIX = "rbxasset://HAC/contemporary_v1/"
FORMAT = "hac-contemporary-v1/1"
SCALE_REF = os.path.join(PROJ, "art", "export", "suburban_v1", "rare", "obj", "sb_foursquare.obj")

# ------------------------------------------------------------------ palette: suburban columns 0..38 + contemporary 39..
CONTEMPORARY_COLOURS = [
    ("concrete_white", "F7F6F2", False),   # slabs, cores, blades: the brightest value
    ("concrete_grey",  "BFC3C7", False),   # plinths, paths
    ("glass_sky",      "9CCBE4", False),   # light curtain glass
    ("glass_teal",     "3E8CA4", False),   # deep reflection stripes / bands
    ("glass_deep",     "2D5878", False),   # doors
    ("bronze",         "5A4A3E", False),   # dark bronze trim lines, mullions, frames
    ("steel",          "AEB6C0", False),   # columns, caps, rail tops, masts
    ("wood_soffit",    "C99766", False),   # timber soffits, decks, cladding, pergolas
    ("roof_garden",    "84C25B", False),   # roof lawns, planter greens, canopies
    ("garden_dark",    "4A9244", False),   # canopy undersides, cone trees
    ("pool",           "4CC9E0", False),   # pools
    ("paving",         "D6D3CB", False),   # plaza paving
    ("rail_glass",     "BEDDEA", False),   # glass balustrades
    ("lit_amber",      "E8892F", True),    # warm interior light (stage1_lights): deeper amber, reads as rooms not walls
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + CONTEMPORARY_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
LIT = "lit_amber"                     # deeper amber than the suburban `lit` (interior light, not yellow walls)

BUILDINGS = [
    # id, name, family, rarity, signature, max height   (names / families = src/shared/Buildings.luau)
    ("ct_glass_bungalow", "Glass Bungalow", "Home", "Common", None, 8.0),
    ("ct_cube_house", "Cube House", "Home", "Common", None, 8.0),
    ("ct_courtyard_home", "Courtyard Home", "Home", "Common", None, 8.0),
    ("ct_cantilever_villa", "Cantilever Villa", "Home", "Rare", None, 11.0),
    ("ct_skyline_duplex", "Skyline Duplex", "Home", "Rare", None, 11.0),
    ("ct_garden_pavilion", "Garden Pavilion", "Green", "Rare", None, 11.0),
    ("ct_terrace_tower", "Terrace Tower", "Home", "Legendary", None, 15.0),
    ("ct_infinity_residence", "Infinity Residence", "Home", "Legendary", None, 15.0),
    ("ct_atrium_lofts", "Atrium Gallery Lofts", "Shop", "Legendary", None, 15.0),
    ("ct_skygarden_tower", "Skygarden Tower", "Green", "Mythic", "contemporary_mythic", 19.0),
]
IDS = [b[0] for b in BUILDINGS]
BANDS = {"Common": (5.0, 8.0), "Rare": (8.5, 10.0), "Legendary": (12.0, 14.5), "Mythic": (17.0, 18.5)}

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz, facade = K.rot_xyz, K.facade
    G = 0.2   # lot top
    SIDES4 = ("front", "right", "back", "left")

    # -------------------------------------------------------------- local helpers (contemporary pieces)
    def rect(x0, x1, y0, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    def frame(x0, x1, y0, y1, side):
        """facade frame of one face of an axis box: (R, at, half width along u)"""
        C = ((x0 + x1) / 2, (y0 + y1) / 2)
        if side in ("front", "back"):
            dist, half = (y1 - y0) / 2, (x1 - x0) / 2
        else:
            dist, half = (x1 - x0) / 2, (y1 - y0) / 2
        R, at = facade(side, dist, C)
        return R, at, half

    def curtain(b, lit, box, step=1.3, sides=SIDES4, floors=1, band=0.0, lit_cells=None, refl=None, lines=None,
                mull="bronze"):
        """glass volume (light glass) with bronze mullions on `sides`; band = deep teal reflection band at the top;
        refl = {side: bays} full-height teal reflection stripes; lit_cells = {side: [(bay, floor)]} warm rooms;
        lines = colour of floor lines (floors > 1). Bay 0 = left end as seen from outside that face."""
        x0, x1, y0, y1, z0, z1 = box
        zg = z1 - band
        b.prism(rect(x0, x1, y0, y1), z0, zg, "glass_sky")
        if band > 0:
            b.prism(rect(x0, x1, y0, y1), zg, z1, "glass_teal")
        fh = (zg - z0) / floors
        if lines and floors > 1:
            for f in range(1, floors):
                z = z0 + fh * f
                b.prism(rect(x0 - 0.04, x1 + 0.04, y0 - 0.04, y1 + 0.04), z - 0.06, z + 0.06, lines)
        ns = {}
        for side in sides:
            R, at, half = frame(x0, x1, y0, y1, side)
            W = 2 * half
            n = max(1, int(round(W / step)))
            ns[side] = n
            bw = W / n
            for k in range(1, n):
                b.fbox(at(-half + bw * k, 0.03, (z0 + z1) / 2), (0.09, 0.08, z1 - z0), mull, R)
            for k in (refl or {}).get(side, ()):
                k = k % n
                b.fbox(at(-half + bw * (k + 0.5), 0.015, (z0 + zg) / 2), (bw - 0.14, 0.03, zg - z0 - 0.06),
                       "glass_teal", R)
            for k, f in (lit_cells or {}).get(side, ()):
                k = k % n
                if f < floors:
                    lit.box(at(-half + bw * (k + 0.5), 0.035, z0 + fh * f + fh * 0.46), (bw - 0.2, 0.03, fh - 0.42),
                             LIT, R)
        return ns

    def slab(b, x0, x1, y0, y1, z0, z1, line=True):
        """white floor / roof slab with a dark bronze shadow line underneath and a timber soffit"""
        if line:
            b.prism(rect(x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05), z0, z0 + 0.08, "bronze", bottom="wood_soffit")
            b.prism(rect(x0, x1, y0, y1), z0 + 0.08, z1, "concrete_white", bottom="wood_soffit")
        else:
            b.prism(rect(x0, x1, y0, y1), z0, z1, "concrete_white", bottom="wood_soffit")

    def pane(b, lit, box, side, u, v, w, h, mode="glass", mull=0):
        """framed window on a solid wall: bronze frame, light glass (or teal `refl`), warm room if mode == lit"""
        R, at, half = frame(box[0], box[1], box[2], box[3], side)
        b.fbox(at(u, 0.02, v), (w + 0.18, 0.1, h + 0.18), "bronze", R)
        b.fbox(at(u, 0.05, v), (w, 0.08, h), "glass_teal" if mode == "refl" else "glass_sky", R)
        if mode == "lit":
            lit.box(at(u, 0.1, v), (w - 0.14, 0.03, h - 0.14), LIT, R)
        for i in range(mull):
            b.fbox(at(u - w / 2 + w * (i + 1) / (mull + 1), 0.1, v), (0.07, 0.05, h), "bronze", R)

    def door(b, lit, box, side, u, z0, w=0.9, h=2.0, side_light=True):
        R, at, half = frame(box[0], box[1], box[2], box[3], side)
        b.fbox(at(u, 0.02, z0 + h / 2 + 0.05), (w + 0.18, 0.1, h + 0.1), "bronze", R)
        b.fbox(at(u, 0.05, z0 + h / 2), (w, 0.08, h), "glass_deep", R)
        b.fbox(at(u - w * 0.3, 0.1, z0 + h * 0.5), (0.05, 0.06, 0.65), "steel", R)
        if side_light:
            lit.box(at(u + w / 2 + 0.22, 0.04, z0 + h / 2), (0.24, 0.03, h - 0.2), LIT, R)

    def planter(b, x0, x1, y0, y1, z, h=0.36, box="concrete_white", green="roof_garden"):
        b.bounds(x0, x1, y0, y1, z, z + h, box)
        b.bounds(x0 + 0.06, x1 - 0.06, y0 + 0.06, y1 - 0.06, z + h, z + h + 0.13, green)

    def glass_rail(b, x0, x1, y0, y1, z, h=0.55, cap="steel"):
        b.bounds(x0, x1, y0, y1, z, z + h, "rail_glass")
        b.bounds(x0 - 0.01, x1 + 0.01, y0 - 0.01, y1 + 0.01, z + h, z + h + 0.06, cap)

    def pool(b, x0, x1, y0, y1, z, h=0.14, rim="concrete_white", rw=0.12):
        b.bounds(x0, x1, y0, y1, z - 0.02, z + h, rim)
        b.bounds(x0 + rw, x1 - rw, y0 + rw, y1 - rw, z + h, z + h + 0.015, "pool")

    def round_tree(b, x, y, z, h=1.6, r=0.55, crown="roof_garden", under="garden_dark", sub=1, trunk="wood_dark"):
        """slim trunk + faceted round crown (~32 tris at sub 1)"""
        th = max(0.3, h - r * 1.9)
        b.cyl((x, y, z), 0.08 if r < 0.9 else 0.14, th + r * 0.5, trunk, sides=4, r2=0.06 if r < 0.9 else 0.1)
        b.ico((x, y, z + th + r), r, crown, sub=sub, scale_=(1, 1, 0.95), under=under, cut=-0.2)
        return z + th + r * 1.95

    def cone_tree(b, x, y, z, h=1.3, r=0.36, mat="garden_dark", trunk="wood_dark"):
        b.cyl((x, y, z), 0.06, 0.3, trunk, sides=4)
        b.cone((x, y, z + 0.25), r, h - 0.25, mat, sides=6, under="leaf_dark")

    def column_tree(b, x, y, z, h=2.4, r=0.3, mat="roof_garden"):
        """slim columnar tree (Italian cypress feel): trunk + tall tapered hexagonal crown"""
        b.cyl((x, y, z), 0.06, 0.4, "wood_dark", sides=4)
        b.cyl((x, y, z + 0.35), r, h * 0.62, mat, sides=6, r2=r * 0.85)
        b.cone((x, y, z + 0.35 + h * 0.62), r * 0.85, h * 0.38 - 0.35, mat, sides=6)

    def lounger(b, x, y, z, mat="trim_white", rz=0.0):
        R = rot_xyz(z=rz)
        M = Matrix.Translation((x, y, z)) @ R.to_4x4()
        b.box(M @ Vector((0, 0.1, 0.16)), (0.42, 0.85, 0.1), mat, R)
        b.box(M @ Vector((0, -0.42, 0.32)), (0.42, 0.12, 0.42), mat, R @ rot_xyz(x=-30))

    def parasol(b, x, y, z, h=1.45, r=0.62, mat="trim_white", pole="steel"):
        b.cyl((x, y, z), 0.04, h, pole, sides=4)
        b.cone((x, y, z + h - 0.28), r, 0.32, mat, sides=6, under="concrete_grey")

    def bench(b, x0, x1, y0, y1, z, mat="wood_soffit"):
        b.bounds(x0, x1, y0, y1, z, z + 0.3, mat)

    def bollard(b, lit, x, y, z=G, h=0.55):
        b.bounds(x - 0.07, x + 0.07, y - 0.07, y + 0.07, z, z + h, "bronze")
        lit.bounds(x - 0.08, x + 0.08, y - 0.08, y + 0.08, z + h, z + h + 0.12, LIT)

    def pergola(b, x0, x1, y0, y1, z, h=1.35, n=5, mat="wood_soffit"):
        for x in (x0, x1):
            for y in (y0, y1):
                b.bounds(x - 0.06, x + 0.06, y - 0.06, y + 0.06, z, z + h, mat)
        for y in (y0, y1):
            b.bounds(x0 - 0.12, x1 + 0.12, y - 0.07, y + 0.07, z + h, z + h + 0.14, mat)
        for k in range(n):
            x = x0 + (x1 - x0) * k / (n - 1)
            b.bounds(x - 0.05, x + 0.05, y0 - 0.2, y1 + 0.2, z + h + 0.14, z + h + 0.24, mat)
        return z + h + 0.24

    # ============================================================== Common 1: Glass Bungalow
    def b_glass_bungalow(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        base.bounds(-3.0, 2.9, -2.7, 1.0, G, G + 0.3, "concrete_grey")                      # plinth
        Z0 = G + 0.3
        curtain(base, lit, (-2.5, 0.9, -2.3, 0.9, Z0, 3.2), step=1.15, band=0.3,
                lit_cells={"front": [(1, 0)]}, refl={"front": {0}, "left": {1}, "back": {1}, "right": {0}})
        WB = (0.9, 2.6, -2.4, 0.3)                                                           # white bedroom block
        base.bounds(WB[0], WB[1], WB[2], WB[3], Z0, 3.2, "concrete_white")
        pane(base, lit, WB, "right", 0.2, 1.95, 1.3, 1.0, "refl", mull=1)
        pane(base, lit, WB, "back", 0.0, 1.95, 0.9, 1.0, "glass")
        door(base, lit, WB, "front", -0.25, Z0, w=0.85, h=2.0)
        base.bounds(2.05, 2.55, 0.3, 0.37, Z0, 3.2, "wood_soffit")                           # timber cladding strip
        base.bounds(-3.35, -2.98, -2.75, 2.2, G, 3.55, "concrete_white")                     # white blade wall (left)
        slab(base, -3.2, 3.0, -2.75, 2.2, 3.2, 3.55)                                         # wide roof slab
        base.cyl((2.75, 1.95, G), 0.07, 3.0, "steel", sides=6)
        base.bounds(0.9, 2.85, -2.55, 1.95, 3.55, 3.63, "roof_garden")                       # green roof
        curtain(base, lit, (-1.7, 0.6, -1.9, 0.0, 3.55, 4.6), step=1.15, refl={"front": {0}},
                lit_cells={"right": [(0, 0)]})                                               # clerestory
        slab(base, -2.0, 0.9, -2.2, 0.3, 4.6, 4.9)
        base.cyl((-2.45, -2.3, 3.55), 0.11, 1.9, "steel", sides=6)                          # flue
        base.bounds(-2.9, 2.85, 0.9, 2.15, G, G + 0.32, "wood_soffit")                      # front deck
        base.bounds(1.0, 2.2, 2.15, 2.6, G, G + 0.16, "concrete_grey")                      # step
        base.bounds(1.25, 1.95, 2.6, 3.6, G - 0.02, G + 0.03, "paving")                     # path
        # stage 2: tree, shrubs, lounger, potted cone tree
        round_tree(ex, -2.5, 3.0, G, h=2.9, r=0.75)
        K.shrub(ex, 2.9, 2.95, G, r=0.32, mat="roof_garden", under="garden_dark", sub=1)
        K.shrub(ex, 0.4, 3.15, G, r=0.28, mat="hedge", under="garden_dark", sub=1)
        lounger(ex, -1.6, 1.55, G + 0.32)
        ex.bounds(-0.35, 0.15, 1.6, 2.1, G + 0.32, G + 0.7, "concrete_white")
        cone_tree(ex, -0.1, 1.85, G + 0.7, h=1.1, r=0.28)
        K.resident(res, (1.6, 1.55, G + 0.32), shirt="pool", s=0.62)

    # ============================================================== Common 2: Cube House
    def b_cube_house(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        A = (-2.7, 0.9, -2.6, 0.6)                                                           # ground cube
        base.bounds(A[0], A[1], A[2], A[3], G, 3.2, "concrete_white")
        pane(base, lit, A, "front", -0.35, 1.75, 2.0, 1.7, "refl", mull=1)
        pane(base, lit, A, "left", 0.4, 1.8, 1.3, 1.3, "glass")
        pane(base, lit, A, "back", 0.0, 1.8, 1.3, 1.3, "glass")
        GL = (0.9, 2.4, -1.6, 0.6)                                                           # glazed hall under the cantilever
        curtain(base, lit, (GL[0], GL[1], GL[2], GL[3], G, 3.2), step=1.0, sides=("front", "right"),
                refl={"right": {1}})
        door(base, lit, GL, "front", 0.05, G, w=0.8, h=2.1, side_light=False)
        B = (-1.2, 2.7, -2.2, 1.5)                                                           # upper cube
        base.prism(rect(*B), 3.2, 6.1, "concrete_white", bottom="wood_soffit")
        base.prism(rect(B[0] + 0.05, B[1] - 0.05, B[2] + 0.05, B[3] - 0.05), 3.12, 3.2, "bronze")
        pane(base, lit, B, "front", -0.9, 4.65, 1.6, 1.4, "refl")
        pane(base, lit, B, "front", 0.95, 4.65, 1.6, 1.4, "lit")
        pane(base, lit, B, "right", 0.35, 4.65, 2.0, 1.3, "glass", mull=1)
        pane(base, lit, B, "left", 0.0, 4.65, 1.2, 1.3, "refl")
        pane(base, lit, B, "back", 0.4, 4.65, 1.6, 1.3, "glass")
        base.bounds(-1.1, 2.6, -2.1, 1.4, 6.1, 6.16, "wood_soffit")                          # roof deck
        glass_rail(base, -1.15, 2.65, 1.38, 1.46, 6.1)
        glass_rail(base, 2.58, 2.66, -2.15, 1.38, 6.1)
        base.bounds(-2.65, -1.2, -2.55, 0.55, 3.2, 3.3, "roof_garden")                      # green roof (low cube)
        base.bounds(1.2, 2.1, 0.6, 3.6, G - 0.02, G + 0.03, "paving")
        # stage 2
        parasol(ex, 1.7, 0.25, 6.16, h=1.25, r=0.6)
        lounger(ex, 0.6, 0.35, 6.16)
        ex.bounds(-0.95, -0.45, -1.95, -1.45, 6.16, 6.5, "concrete_white")
        cone_tree(ex, -0.7, -1.7, 6.5, h=0.9, r=0.26)
        round_tree(ex, -2.65, 2.55, G, h=2.7, r=0.7)
        K.shrub(ex, -1.2, 3.1, G, r=0.3, mat="roof_garden", under="garden_dark", sub=1)
        K.shrub(ex, 2.9, 1.0, G, r=0.32, mat="hedge", under="garden_dark", sub=1)
        bench(ex, -0.6, 0.6, 1.0, 1.3, G)
        K.resident(res, (1.65, 1.35, G), shirt="flower_lilac", s=0.62)

    # ============================================================== Common 3: Courtyard Home
    def b_courtyard_home(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        base.bounds(-1.5, 1.45, -1.3, 2.9, G - 0.02, G + 0.04, "paving")                    # courtyard floor
        W1 = (-3.1, 3.1, -3.1, -1.3)                                                         # back wing (white)
        base.bounds(W1[0], W1[1], W1[2], W1[3], G, 3.9, "concrete_white")
        pane(base, lit, W1, "back", 0.0, 2.1, 2.0, 1.2, "glass", mull=1)
        # A16 (M10): the back was a white slab with one window: timber cladding panel, a teal window, a side window
        Rb, atb, _ = frame(*W1, "back")
        base.fbox(atb(2.05, 0.02, (G + 3.9) / 2), (1.5, 0.06, 3.9 - G), "wood_soffit", Rb)
        pane(base, lit, W1, "back", 2.05, 2.1, 0.8, 1.2, "refl")
        pane(base, lit, W1, "back", -2.1, 2.1, 1.1, 1.2, "refl")
        pane(base, lit, W1, "right", 0.0, 2.1, 1.0, 1.2, "glass")
        curtain(base, lit, (-1.45, 1.35, -1.6, -1.2, G, 3.4), step=0.95, sides=("front",),
                lit_cells={"front": [(1, 0)]}, refl={"front": {0}})
        slab(base, -3.25, 3.25, -3.25, -1.0, 3.9, 4.2)
        base.bounds(-3.1, 3.1, -3.1, -1.15, 4.2, 4.28, "roof_garden")
        pergola(base, 0.6, 2.7, -2.8, -1.4, 4.28, h=1.0, n=4)
        W2 = (-3.1, -1.5, -1.3, 2.3)                                                         # left wing (timber)
        base.bounds(W2[0], W2[1], W2[2], W2[3], G, 3.0, "wood_soffit")
        pane(base, lit, W2, "front", 0.0, 1.7, 1.0, 1.4, "refl")
        pane(base, lit, W2, "left", 0.3, 1.7, 1.6, 1.2, "glass", mull=1)
        door(base, lit, W2, "right", 0.7, G, w=0.85, h=2.0)
        slab(base, -3.25, -1.35, -1.3, 2.45, 3.0, 3.3)
        W3 = (1.45, 3.1, -1.3, 1.2)                                                          # right wing (glass)
        curtain(base, lit, (W3[0], W3[1], W3[2], W3[3], G, 3.0), step=1.0, band=0.25, sides=("front", "right", "left"),
                refl={"front": {1}, "right": {2}})
        slab(base, 1.3, 3.25, -1.3, 1.45, 3.0, 3.3)
        base.bounds(1.4, 3.15, -1.25, 1.35, 3.3, 3.37, "roof_garden")
        base.bounds(-1.5, 0.3, 2.85, 3.1, G, G + 0.95, "concrete_white")                    # low front wall
        base.bounds(2.0, 3.3, 2.85, 3.1, G, G + 0.95, "concrete_white")
        pool(base, 0.2, 1.3, -1.0, 1.7, G)                                                   # water channel
        base.bounds(0.4, 1.4, 3.1, 3.6, G - 0.02, G + 0.03, "paving")
        # stage 2: the courtyard tree (the read), shrubs, lounger
        round_tree(ex, -0.55, 0.5, G + 0.04, h=4.9, r=1.0, sub=2)
        cone_tree(ex, -2.7, 3.1, G, h=1.5, r=0.34)
        cone_tree(ex, 3.0, 2.4, G, h=1.3, r=0.3)
        K.shrub(ex, 1.8, 2.5, G, r=0.3, mat="roof_garden", under="garden_dark", sub=1)
        lounger(ex, 0.75, 2.2, G + 0.04, rz=180)
        K.resident(res, (-0.95, 1.4, G + 0.04), shirt="flower_yellow", s=0.62)

    # ============================================================== Rare 1: Cantilever Villa
    def b_cantilever_villa(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        base.bounds(-0.6, 3.45, 0.5, 3.45, G - 0.02, G + 0.05, "paving")
        base.bounds(-3.42, -3.05, -3.0, 1.7, G, 6.3, "concrete_white")                     # blade wall
        curtain(base, lit, (-3.05, 0.6, -2.6, 0.5, G, 3.0), step=1.2, band=0.3,
                lit_cells={"front": [(1, 0)]}, refl={"front": {2}, "back": {1}})
        TB = (0.6, 2.7, -2.6, -0.2)
        base.bounds(TB[0], TB[1], TB[2], TB[3], G, 3.0, "wood_soffit")                       # timber block
        pane(base, lit, TB, "right", 0.0, 1.7, 1.4, 1.3, "refl")
        door(base, lit, TB, "front", -0.4, G, w=0.8, h=2.0)
        slab(base, -3.05, 1.2, -2.8, 0.8, 3.0, 3.3)
        U = (-1.6, 3.4, -2.4, 2.6)                                                           # cantilevered upper box
        base.prism(rect(*U), 3.3, 6.0, "concrete_white", bottom="wood_soffit")
        pane(base, lit, U, "front", -1.15, 4.65, 2.1, 1.5, "refl", mull=1)
        pane(base, lit, U, "front", 1.15, 4.65, 2.1, 1.5, "lit", mull=1)
        pane(base, lit, U, "right", 0.0, 4.65, 3.8, 1.25, "glass", mull=2)
        pane(base, lit, U, "left", -0.8, 4.65, 1.6, 1.25, "refl")
        base.bounds(-1.55, 3.35, 2.6, 2.66, 3.35, 3.45, "bronze")                            # trim line under the box
        pool(base, 0.1, 3.4, 0.95, 3.4, G)                                                   # pool under the cantilever
        curtain(base, lit, (-1.4, 0.8, -2.2, -0.2, 6.0, 8.0), step=1.1, band=0.25,
                lit_cells={"right": [(0, 0)]}, refl={"front": {0}, "left": {1}})             # roof pavilion
        slab(base, -1.7, 1.1, -2.5, 0.1, 8.0, 8.3)
        base.bounds(-1.5, 0.9, -2.3, -0.1, 8.3, 8.38, "roof_garden")
        base.bounds(-0.9, -0.3, -1.6, -1.0, 8.38, 8.75, "steel")                             # skylight box
        base.bounds(0.9, 3.35, -2.35, 2.55, 6.0, 6.06, "wood_soffit")                        # roof deck
        glass_rail(base, 0.9, 3.35, 2.5, 2.58, 6.0)
        glass_rail(base, 3.3, 3.38, -2.35, 2.5, 6.0)
        # stage 2
        lounger(ex, 2.0, 1.2, 6.06)
        lounger(ex, 2.65, 1.2, 6.06)
        parasol(ex, 1.35, 1.5, 6.06)
        cone_tree(ex, 1.3, -1.8, 6.06, h=1.2, r=0.3)
        round_tree(ex, -2.55, 2.65, G, h=3.2, r=0.8)
        column_tree(ex, -1.2, 3.0, G, h=2.4)
        K.shrub(ex, -0.3, 0.9, G, r=0.3, mat="roof_garden", under="garden_dark", sub=1)
        lounger(ex, -0.25, 2.3, G + 0.05, rz=180)
        K.resident(res, (2.3, 0.2, 6.06), shirt="door_red", s=0.62)

    # ============================================================== Rare 2: Skyline Duplex
    def b_skyline_duplex(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        base.bounds(-3.4, 3.4, 1.7, 2.7, G - 0.02, G + 0.04, "paving")
        units = [(-3.3, -0.1, 0.0, 3, {"front": [(1, 0), (0, 2)]}, {"front": {2}}),
                 (0.1, 3.3, 0.45, 2, {"front": [(2, 1)]}, {"front": {0}})]
        for a, c, yo, nfl, litc, refl in units:
            top = G + 2.7 * nfl
            BK = (a, c, -3.2, -0.6 + yo)
            base.bounds(BK[0], BK[1], BK[2], BK[3], G, top, "concrete_white")
            curtain(base, lit, (a + 0.3, c - 0.3, -0.7 + yo, 0.9 + yo, G, top), step=0.95, floors=nfl,
                    sides=("front",), lines="bronze", lit_cells=litc, refl=refl)
            base.bounds(a, a + 0.3, -0.7 + yo, 1.6 + yo, G, top + 0.05, "concrete_white")   # white frame fins
            base.bounds(c - 0.3, c, -0.7 + yo, 1.6 + yo, G, top + 0.05, "concrete_white")
            slab(base, a, c, -3.2, 1.6 + yo, top, top + 0.35)                               # cap
            for f in range(1, nfl):
                z = G + 2.7 * f
                slab(base, a + 0.3, c - 0.3, 0.9 + yo, 1.55 + yo, z - 0.15, z + 0.05)       # balcony
                glass_rail(base, a + 0.3, c - 0.3, 1.47 + yo, 1.55 + yo, z + 0.05, h=0.5)
            door(base, lit, (a + 0.3, c - 0.3, -0.7 + yo, 0.9 + yo), "front", 0.55, G, w=0.8, h=2.0,
                 side_light=False)
        pane(base, lit, (-3.3, -0.1, -3.2, -0.6), "left", 0.0, 2.0, 1.4, 1.2, "refl")
        pane(base, lit, (-3.3, -0.1, -3.2, -0.6), "left", 0.0, 6.4, 1.4, 1.2, "glass")
        pane(base, lit, (0.1, 3.3, -3.2, -0.15), "right", 0.3, 2.0, 1.6, 1.2, "glass", mull=1)
        pane(base, lit, (0.1, 3.3, -3.2, -0.15), "right", 0.3, 4.6, 1.6, 1.2, "lit")
        pane(base, lit, (0.1, 3.3, -3.2, -0.15), "back", 0.0, 4.6, 1.6, 1.2, "glass")
        pane(base, lit, (-3.3, -0.1, -3.2, -0.6), "back", 0.0, 4.6, 1.6, 1.2, "glass")
        # roofs: left = garden + rail, right = deck + pergola
        zl, zr = G + 8.1 + 0.35, G + 5.4 + 0.35
        base.bounds(-3.15, -0.25, -3.05, 1.45, zl, zl + 0.08, "roof_garden")
        glass_rail(base, -3.25, -0.15, 1.5, 1.58, zl)
        base.bounds(0.25, 3.15, -3.05, 1.9, zr, zr + 0.06, "wood_soffit")
        pergola(base, 0.6, 2.8, -2.6, -0.6, zr, h=1.2, n=4)
        glass_rail(base, 0.2, 3.2, 1.95, 2.03, zr)
        # stage 2
        round_tree(ex, -2.4, -1.4, zl + 0.08, h=1.1, r=0.4)
        cone_tree(ex, -0.8, 0.6, zl + 0.08, h=1.0, r=0.28)
        parasol(ex, 2.4, 1.0, zr + 0.06, h=1.3)
        lounger(ex, 1.2, 0.9, zr + 0.06)
        for x in (-2.8, -0.6, 0.6, 2.8):
            ex.bounds(x - 0.25, x + 0.25, 2.75, 3.25, G, G + 0.4, "concrete_white")
            K.shrub(ex, x, 3.0, G + 0.4, r=0.25, mat="roof_garden", under="garden_dark", sub=1)
        K.resident(res, (1.9, 1.75, G + 2.75), shirt="shirt", s=0.62)

    # ============================================================== Rare 3: Garden Pavilion (Green)
    def b_garden_pavilion(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        base.bounds(-3.1, 3.1, -3.1, 2.3, G - 0.02, G + 0.05, "paving")
        base.bounds(-0.55, 0.55, 2.3, 3.6, G - 0.02, G + 0.03, "paving")
        ZC = 4.4
        slab(base, -3.3, 3.3, 0.9, 2.6, ZC, ZC + 0.35)                                       # canopy ring around a void
        slab(base, -3.3, 3.3, -3.3, -1.3, ZC, ZC + 0.35)
        slab(base, -3.3, -1.1, -1.3, 0.9, ZC, ZC + 0.35)
        slab(base, 1.1, 3.3, -1.3, 0.9, ZC, ZC + 0.35)
        for x0, x1, y0, y1 in ((-3.15, 3.15, 1.05, 2.45), (-3.15, 3.15, -3.15, -1.45), (-3.15, -1.25, -1.45, 1.05),
                               (1.25, 3.15, -1.45, 1.05)):
            base.bounds(x0, x1, y0, y1, ZC + 0.35, ZC + 0.43, "roof_garden")
        for x, y in ((-3.0, 2.3), (3.0, 2.3), (-3.0, -3.0), (3.0, -3.0), (-1.3, 2.3), (1.3, 2.3)):
            base.cyl((x, y, G), 0.09, ZC - G, "steel", sides=6)
        curtain(base, lit, (-2.9, -0.9, -2.9, -1.4, G, 3.2), step=1.0, band=0.25,
                lit_cells={"front": [(0, 0), (1, 0)]}, refl={"right": {1}, "left": {0}})   # cafe pod
        slab(base, -3.05, -0.75, -3.05, -1.25, 3.2, 3.45)
        base.bounds(-3.45, -3.12, -0.9, 1.9, G, 7.2, "concrete_white")                     # landmark blade
        lit.bounds(-3.15, -3.08, 0.2, 0.55, 4.9, 6.8, LIT)
        round_tree(base, 0.0, -0.2, G + 0.05, h=8.7, r=1.45, sub=2)                          # tree through the void
        base.bounds(-0.7, 0.7, -0.9, 0.5, G, G + 0.4, "concrete_white")                     # tree planter ring
        base.bounds(-0.6, 0.6, -0.8, 0.4, G + 0.4, G + 0.5, "roof_garden")
        pool(base, 0.9, 3.2, -2.9, -1.5, G)
        for x, y in ((-0.85, 2.5), (0.85, 2.5), (-0.85, 3.4), (0.85, 3.4)):
            bollard(base, lit, x, y)
        # stage 2: benches, planters, cone trees, cafe tables, roof shrubs
        bench(ex, 1.4, 2.6, 1.4, 1.7, G + 0.05)
        bench(ex, -2.6, -1.4, 1.4, 1.7, G + 0.05)
        for x in (-2.6, 2.6):
            cone_tree(ex, x, 3.05, G, h=1.6, r=0.38)
        column_tree(ex, 3.1, 0.6, G + 0.05, h=2.6)
        for x, y in ((-0.4, -2.0), (0.2, -2.5)):
            ex.cyl((x, y, G + 0.05), 0.25, 0.75, "concrete_white", sides=6)
            parasol(ex, x, y, G + 0.05, h=1.6, r=0.5)
        for x, y in ((-2.4, 1.8), (2.4, -2.4), (2.6, 1.7)):
            K.shrub(ex, x, y, ZC + 0.43, r=0.3, mat="roof_garden", under="garden_dark", sub=1)
        K.resident(res, (1.6, 0.6, G + 0.05), shirt="pool", s=0.62)

    # ============================================================== Legendary 1: Terrace Tower
    def b_terrace_tower(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="paving")
        GX0, GY0 = -3.0, -3.0
        # level boxes (x1, y1, z0, z1): double-height lobby, then four floors; terraces cascade to the front-right
        LV = [(2.2, 1.3, G, 3.5), (2.2, 1.0, 3.8, 5.7), (2.2, 0.3, 6.0, 7.9), (1.4, -0.3, 8.2, 10.1),
              (0.6, -0.9, 10.4, 12.3)]
        SL = [(3.35, 2.6), (3.0, 2.0), (2.6, 1.0), (2.6, 0.4), (1.2, -0.3)]
        LITC = [{"front": [(k, 0) for k in range(5)], "right": [(0, 0)]},
                {"front": [(2, 0), (3, 0)]}, {"right": [(0, 0)]}, {"front": [(0, 0)]},
                {"front": [(1, 0)], "right": [(0, 0)]}]
        REFL = [{"right": {2}, "back": {1, 3}}, {"front": {0}, "right": {2}, "back": {2}, "left": {1}},
                {"front": {1, 4}, "back": {0, 3}, "left": {3}}, {"front": {2}, "right": {1}, "back": {1}, "left": {0}},
                {"right": {1}, "back": {2}, "left": {2}}]
        for i, (gx1, gy1, z0, z1) in enumerate(LV):
            curtain(base, lit, (GX0, gx1, GY0, gy1, z0, z1), step=1.3, band=0.3 if i else 0.45,
                    lit_cells=LITC[i], refl=REFL[i])
            sx1, sy1 = SL[i]
            slab(base, -3.35, sx1, -3.35, sy1, z1, z1 + 0.3)
        # tall white blade wall on the right: frames the cascade and stands above it
        base.bounds(2.25, 2.6, -3.3, -0.25, G, 12.9, "concrete_white")
        base.bounds(2.6, 2.64, -1.85, -1.7, 0.6, 12.7, "bronze")                              # thin bronze reveal on its face
        zr = 12.6
        # terraces: planters + rails + varied dressing
        TER = [(3.35, 2.6, 3.8, 2.2, 1.0), (3.0, 2.0, 6.0, 2.2, 0.3), (2.6, 1.0, 8.2, 1.4, -0.3),
               (2.6, 0.4, 10.4, 0.6, -0.9)]
        for k, (sx1, sy1, zt, nx1, ny1) in enumerate(TER):
            planter(base, -2.95, sx1 - 0.1, sy1 - 0.4, sy1 - 0.06, zt)
            if sx1 - nx1 > 0.6 and k < 2:
                glass_rail(base, sx1 - 0.08, sx1 - 0.02, -0.2, sy1 - 0.42, zt)
        round_tree(ex, 2.85, 2.35, 3.8 + 0.36, h=1.5, r=0.5)
        lounger(ex, 2.75, 0.4, 3.8)
        parasol(ex, 2.75, -0.6, 3.8, h=1.3, r=0.5)
        cone_tree(ex, -1.9, 1.8, 6.0 + 0.36, h=1.0, r=0.28)
        cone_tree(ex, 1.1, 1.8, 6.0 + 0.36, h=1.2, r=0.3)
        K.shrub(ex, 2.55, 1.3, 6.0, r=0.3, mat="roof_garden", under="garden_dark", sub=1)
        round_tree(ex, 2.1, 0.8, 8.2 + 0.36, h=1.6, r=0.55)
        bench(ex, -1.2, 0.0, 0.1, 0.35, 8.2)
        K.shrub(ex, -2.2, 0.2, 10.4 + 0.36, r=0.26, mat="hedge", under="garden_dark", sub=1)
        lounger(ex, 1.6, -0.2, 10.4)
        # lobby columns + entrance
        for x, y in ((3.1, 2.35), (-3.1, 2.35)):
            base.cyl((x, y, G), 0.1, 3.3, "steel", sides=6)
        door(base, lit, (GX0, 2.2, GY0, 1.3), "front", 1.0, G, w=1.1, h=2.4, side_light=False)
        # concrete core (back-left spine) with a glowing crown band
        CX0, CX1, CY0, CY1, CZ = -3.45, -1.75, -3.45, -1.55, 14.2
        base.bounds(CX0, CX1, CY0, CY1, G, CZ, "concrete_white")
        base.bounds(CX0 - 0.06, CX1 + 0.06, CY0 - 0.06, CY1 + 0.06, CZ, CZ + 0.18, "steel")
        lit.bounds(CX0 - 0.03, CX1 + 0.03, CY0 - 0.03, CY1 + 0.03, CZ - 0.42, CZ - 0.16, LIT)
        # rooftop: pool (the luxury colour block), timber deck, glass rail
        base.bounds(-1.7, 1.15, -3.25, -0.35, zr + 0.3, zr + 0.36, "wood_soffit")
        pool(base, -1.6, 1.05, -3.15, -1.45, zr + 0.36, h=0.16)
        glass_rail(base, -1.7, 1.15, -0.4, -0.32, zr + 0.36)
        glass_rail(base, 1.12, 1.2, -3.25, -0.4, zr + 0.36)
        lounger(ex, -0.9, -0.95, zr + 0.36, rz=90)
        lounger(ex, 0.2, -0.95, zr + 0.36, rz=90)
        cone_tree(ex, 0.85, -0.7, zr + 0.36, h=0.9, r=0.25)
        # plaza
        pool(base, -3.4, -0.75, 2.85, 3.45, G)
        base.bounds(0.4, 1.7, 1.3, 3.6, G - 0.02, G + 0.03, "concrete_grey")
        base.bounds(2.0, 3.45, 2.95, 3.45, G - 0.02, G + 0.12, "roof_garden")
        column_tree(ex, 2.6, 3.2, G + 0.12, h=2.4, r=0.28)
        K.shrub(ex, 3.15, 3.2, G + 0.1, r=0.25, mat="roof_garden", under="garden_dark", sub=1)
        bench(ex, -0.6, 0.3, 3.1, 3.35, G)
        K.resident(res, (1.6, 1.6, 3.8), shirt="pool", s=0.62)

    # ============================================================== Legendary 2: Infinity Pool Residence
    def b_infinity_residence(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        base.bounds(-3.4, 3.4, 1.0, 3.45, G - 0.02, G + 0.05, "paving")
        curtain(base, lit, (-2.8, 1.6, -2.6, 0.9, G, 3.0), step=1.2, band=0.3,
                lit_cells={"front": [(1, 0), (2, 0)]}, refl={"right": {1}, "back": {0, 2}, "front": {0}})
        door(base, lit, (-2.8, 1.6, -2.6, 0.9), "front", 1.1, G, w=0.9, h=2.2, side_light=False)
        base.bounds(1.6, 1.95, -2.9, 1.6, G, 5.4, "concrete_white")                        # right blade wall
        B1 = (-3.3, 1.95, -2.8, 1.5)
        base.prism(rect(*B1), 3.0, 5.4, "concrete_white", bottom="wood_soffit")
        base.prism(rect(-3.25, 1.9, -2.75, 1.45), 2.94, 3.02, "bronze")
        pane(base, lit, B1, "front", -0.7, 4.2, 3.4, 1.15, "refl", mull=2)
        pane(base, lit, B1, "left", 0.3, 4.2, 2.6, 1.15, "lit", mull=1)
        pane(base, lit, B1, "back", 0.0, 4.2, 2.6, 1.15, "glass", mull=1)
        B2 = (-1.1, 3.4, -3.3, 0.1)                                                          # cantilevered pool box
        base.prism(rect(*B2), 5.4, 7.8, "concrete_white", bottom="wood_soffit")
        pane(base, lit, B2, "front", 0.0, 6.55, 3.9, 1.3, "glass", mull=3)
        pane(base, lit, B2, "right", 0.0, 6.55, 2.6, 1.3, "refl", mull=1)
        pane(base, lit, B2, "back", 0.0, 6.55, 3.0, 1.3, "glass", mull=1)
        # infinity pool on top of B2: rim on three sides, water spills over the right edge
        base.bounds(-1.1, 3.4, -3.3, 0.1, 7.8, 8.1, "concrete_white")
        base.bounds(-0.95, 3.42, -3.15, -0.05, 8.1, 8.14, "pool")
        base.bounds(3.4, 3.45, -3.15, -0.05, 7.35, 8.14, "pool")                            # spill sheet
        base.bounds(3.38, 3.5, -3.2, 0.0, 7.25, 7.35, "bronze")                             # catch trough
        B3 = (-3.2, -1.1, -2.6, 0.6)
        curtain(base, lit, (B3[0], B3[1], B3[2], B3[3], 5.4, 7.8), step=1.1, band=0.3,
                lit_cells={"left": [(1, 0)]}, refl={"front": {0}, "back": {1}})
        planter(base, -3.2, -1.15, 1.05, 1.45, 5.4)
        glass_rail(base, -3.25, -1.1, 1.45, 1.53, 5.4)
        TP = (-3.0, 0.4, -2.6, -0.2)                                                         # top pavilion
        slab(base, -3.3, -0.95, -2.85, 0.8, 7.8, 8.1)
        curtain(base, lit, (TP[0], TP[1], TP[2], TP[3], 8.1, 10.5), step=1.15, band=0.3,
                lit_cells={"front": [(1, 0)]}, refl={"front": {2}, "right": {0}, "left": {1}, "back": {1}})
        slab(base, -3.3, 0.7, -2.9, 0.1, 10.5, 10.85)
        curtain(base, lit, (-2.6, -1.0, -2.3, -0.9, 10.85, 12.4), step=0.9, refl={"front": {1}},
                lit_cells={"right": [(0, 0)]})                                               # sky lounge
        slab(base, -2.8, -0.8, -2.5, -0.7, 12.4, 12.7)
        base.bounds(-3.45, -3.12, -2.9, 0.3, 8.1, 12.95, "concrete_white")                  # chimney blade
        base.bounds(-0.8, 0.55, -2.75, -0.05, 10.85, 10.93, "roof_garden")
        # stage 2: loungers by the pool, roof plants, palms, shrubs
        lounger(ex, -0.4, 0.35, 8.1, rz=180)
        parasol(ex, 0.4, 0.4, 8.1, h=1.3, r=0.5)
        cone_tree(ex, 0.1, -0.5, 10.93, h=1.1, r=0.3)
        round_tree(ex, -2.2, 0.0, 10.85, h=1.5, r=0.5)
        column_tree(ex, 2.5, 2.9, G + 0.05, h=3.0)
        column_tree(ex, 3.15, 2.2, G + 0.05, h=2.5)
        round_tree(ex, -2.6, 2.6, G, h=2.8, r=0.75)
        K.shrub(ex, -1.2, 3.2, G, r=0.3, mat="roof_garden", under="garden_dark", sub=1)
        K.resident(res, (-2.1, 0.85, 5.4), shirt="door_red", s=0.62)

    # ============================================================== Legendary 3: Atrium Gallery Lofts (Shop)
    def b_atrium_lofts(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="paving")
        curtain(base, lit, (-3.0, 3.0, -2.6, 1.0, G, 3.4), step=1.2, band=0.35,
                lit_cells={"front": [(0, 0), (1, 0), (3, 0), (4, 0)]}, refl={"right": {1}, "left": {1}, "back": {2}})
        door(base, lit, (-3.0, 3.0, -2.6, 1.0), "front", 0.0, G, w=1.1, h=2.4, side_light=False)
        slab(base, -3.3, 3.3, -2.9, 2.2, 3.4, 3.7)                                          # shop canopy
        for x in (-3.1, 3.1):
            base.cyl((x, 2.0, G), 0.09, 3.2, "steel", sides=6)
        UB = (-3.2, 3.2, -2.9, 0.6)
        ZT = 11.9
        base.bounds(UB[0], UB[1], UB[2], UB[3], 3.7, ZT, "concrete_white")
        FH = (ZT - 3.7) / 3
        modes = [("refl", "glass"), ("lit", "refl"), ("glass", "lit")]
        for f in range(3):
            v = 3.7 + FH * (f + 0.5)
            pane(base, lit, UB, "front", -2.2, v, 1.6, 1.95, modes[f][0], mull=1)
            pane(base, lit, UB, "front", 2.2, v, 1.6, 1.95, modes[f][1], mull=1)
            pane(base, lit, UB, "right", 0.2, v, 2.2, 1.75, ("glass", "refl", "glass")[f], mull=1)
            pane(base, lit, UB, "back", 0.0, v, 3.0, 1.75, "glass", mull=2)
            pane(base, lit, UB, "left", 0.2, v, 2.2, 1.75, ("refl", "glass", "glass")[f], mull=1)
            if f:
                base.bounds(-3.22, 3.22, 0.6, 0.66, 3.7 + FH * f - 0.04, 3.7 + FH * f + 0.04, "bronze")
        # atrium: glass slot rising through the block to a lantern over the roof
        curtain(base, lit, (-1.15, 1.15, 0.6, 1.4, 3.7, ZT), step=0.8, floors=3, sides=("front", "right", "left"),
                lines="bronze", lit_cells={"front": [(1, 0), (1, 1), (1, 2)]}, refl={"front": {0}})
        curtain(base, lit, (-1.15, 1.15, -1.6, 1.4, ZT, 12.9), step=0.8, band=0.25,
                lit_cells={"front": [(0, 0), (2, 0)]}, refl={"right": {1}, "left": {2}})
        slab(base, -1.35, 1.35, -1.8, 1.6, 12.9, 13.15)
        base.cyl((0.0, -0.1, 13.15), 0.05, 0.85, "steel", sides=4)
        # roof: gardens either side of the lantern, pergola on the right
        base.bounds(-3.1, -1.3, -2.8, 0.5, ZT, ZT + 0.08, "roof_garden")
        base.bounds(1.3, 3.1, -2.8, 0.5, ZT, ZT + 0.08, "wood_soffit")
        pergola(base, 1.6, 2.8, -2.4, 0.1, ZT + 0.08, h=1.1, n=4)
        base.bounds(-3.2, 3.2, 0.55, 0.62, ZT, ZT + 0.35, "concrete_white")                 # parapet
        # stage 2: cafe tables, planters, roof trees
        for x in (-2.3, 2.3):
            ex.cyl((x, 2.9, G), 0.28, 0.72, "trim_white", sides=6)
            parasol(ex, x, 2.9, G, h=1.75, r=0.62, mat=("trim_white"))
            ex.bounds(x - 0.12 + 0.55, x + 0.12 + 0.55, 2.78, 3.02, G, G + 0.45, "bronze")
        for x in (-1.0, 1.0):
            ex.bounds(x - 0.25, x + 0.25, 2.4, 2.9, G, G + 0.45, "concrete_white")
            cone_tree(ex, x, 2.65, G + 0.45, h=1.2, r=0.3)
        round_tree(ex, -2.2, -1.2, ZT + 0.08, h=1.5, r=0.5)
        K.shrub(ex, -2.6, 0.0, ZT + 0.08, r=0.28, mat="roof_garden", under="garden_dark", sub=1)
        lounger(ex, 2.2, -1.1, ZT + 0.08)
        K.resident(res, (0.9, 1.9, G), shirt="flower_pink", s=0.62)

    # ============================================================== Mythic: Skygarden Tower (Green)
    def b_skygarden_tower(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="paving")
        # podium: glass lobby, green roof
        curtain(base, lit, (-3.1, 3.1, -3.1, 0.9, G, 2.4), step=1.25, band=0.3,
                lit_cells={"front": [(1, 0), (2, 0), (3, 0)]}, refl={"right": {1}, "left": {2}, "back": {0, 3}})
        door(base, lit, (-3.1, 3.1, -3.1, 0.9), "front", 0.0, G, w=1.1, h=1.8, side_light=False)
        slab(base, -3.4, 3.4, -3.4, 1.25, 2.4, 2.7)
        base.bounds(-3.3, 3.3, -3.3, 1.15, 2.7, 2.78, "roof_garden")
        pool(base, -3.35, -0.8, 1.9, 3.4, G)
        base.bounds(-0.55, 0.55, 1.25, 3.6, G - 0.02, G + 0.03, "concrete_grey")
        # shaft sections, stepping in, sky-garden notches between them
        A = (-2.2, 1.8, -3.0, 0.6, 2.78, 8.1)
        curtain(base, lit, A, step=1.0, floors=3, lines="concrete_white",
                refl={"front": {0, 3}, "right": {1}, "left": {2}, "back": {1, 3}},
                lit_cells={"front": [(1, 0), (2, 2)], "right": [(2, 1)], "left": [(0, 1)], "back": [(2, 2)]})
        Bs = (-1.85, 1.45, -2.75, 0.3, 9.9, 13.5)
        curtain(base, lit, Bs, step=1.0, floors=2, lines="concrete_white",
                refl={"front": {0, 2}, "right": {0}, "left": {1}, "back": {2}},
                lit_cells={"front": [(1, 1)], "right": [(2, 0)]})
        Cs = (-1.45, 1.05, -2.45, -0.05, 15.3, 16.9)
        curtain(base, lit, Cs, step=0.85, refl={"front": {0}, "right": {2}, "left": {1}, "back": {0}},
                lit_cells={"front": [(2, 0)]})
        # garden 1 (8.1 .. 9.9) and garden 2 (13.5 .. 15.3): slab, recessed warm-lit lounge, planters, trees
        for (sx0, sx1, sy0, sy1, z0, z1), core in (
                ((-2.35, 1.95, -3.15, 0.75, 8.1, 9.6), (-1.3, 0.9, -2.3, -0.3)),
                ((-2.0, 1.6, -2.9, 0.45, 13.5, 15.0), (-0.95, 0.55, -2.0, -0.6))):
            slab(base, sx0, sx1, sy0, sy1, z0, z0 + 0.3)
            curtain(base, lit, (core[0], core[1], core[2], core[3], z0 + 0.3, z1), step=0.8,
                    lit_cells={"front": [(k, 0) for k in range(4)], "right": [(0, 0)], "left": [(1, 0)]})
            planter(base, sx0 + 0.1, sx1 - 0.1, sy1 - 0.42, sy1 - 0.08, z0 + 0.3, h=0.32)
            planter(base, sx1 - 0.42, sx1 - 0.08, sy0 + 0.1, sy1 - 0.45, z0 + 0.3, h=0.32)
            planter(base, sx0 + 0.08, sx0 + 0.42, sy0 + 0.1, sy1 - 0.45, z0 + 0.3, h=0.32)
            cone_tree(base, sx1 - 0.35, sy1 - 0.3, z0 + 0.62, h=1.25, r=0.32)
            round_tree(base, sx0 + 0.45, sy1 - 0.3, z0 + 0.62, h=1.35, r=0.5)
            cone_tree(base, sx0 + 0.25, sy0 + 0.5, z0 + 0.62, h=1.1, r=0.28)
            round_tree(ex, sx1 - 0.3, sy0 + 0.5, z0 + 0.62, h=1.1, r=0.36)
            K.shrub(ex, (sx0 + sx1) / 2 - 0.4, sy1 - 0.25, z0 + 0.62, r=0.24, mat="hedge", under="garden_dark", sub=1)
        slab(base, -2.0, 1.6, -2.9, 0.45, 9.6, 9.9)                                           # ceilings of the gardens
        slab(base, -1.6, 1.2, -2.6, 0.2, 15.0, 15.3)
        # crown
        slab(base, -1.6, 1.2, -2.6, 0.2, 16.9, 17.15)
        lit.bounds(-1.25, 0.85, -2.25, -0.25, 17.15, 17.9, LIT)                            # glowing crown lantern
        for x in (-1.45, 1.05):                                                              # white crown fins
            for y in (-2.45, -0.05):
                base.bounds(x - 0.11, x + 0.11, y - 0.11, y + 0.11, 16.9, 18.15, "concrete_white")
        base.bounds(-1.35, 0.95, -2.35, -0.15, 17.9, 18.05, "steel")
        base.cyl((-0.2, -1.2, 18.05), 0.06, 0.4, "steel", sides=4)
        # white spine fin up the front, standing proud of each setback
        base.bounds(0.55, 0.85, -0.2, 1.0, 2.78, 17.55, "concrete_white")
        base.bounds(0.66, 0.74, 1.0, 1.04, 2.78, 17.55, "bronze")
        # stage 2: podium roof trees, plaza trees, benches
        for x, y in ((-2.7, 0.8), (2.7, 0.8), (2.6, -2.6)):
            round_tree(ex, x, y, 2.78, h=1.4, r=0.42)
        column_tree(ex, 2.5, 2.4, G, h=2.4)
        column_tree(ex, 3.1, 3.1, G, h=2.0)
        bench(ex, 1.2, 2.4, 3.1, 3.35, G)
        K.shrub(ex, -0.3, 0.95, 2.78, r=0.25, mat="roof_garden", under="garden_dark", sub=1)
        K.resident(res, (-0.6, 0.55, 8.4), shirt="pool", s=0.62)

    BUILD_FN = {
        "ct_glass_bungalow": b_glass_bungalow, "ct_cube_house": b_cube_house, "ct_courtyard_home": b_courtyard_home,
        "ct_cantilever_villa": b_cantilever_villa, "ct_skyline_duplex": b_skyline_duplex,
        "ct_garden_pavilion": b_garden_pavilion, "ct_terrace_tower": b_terrace_tower,
        "ct_infinity_residence": b_infinity_residence, "ct_atrium_lofts": b_atrium_lofts,
        "ct_skygarden_tower": b_skygarden_tower,
    }

    # -------------------------------------------------------------- build / stats
    def build():
        return K.build_buildings("hac_contemporary", BUILDINGS, BUILD_FN, palette_path=K.PALETTE_PATH)

    def stats(info):
        st, ok = K.building_stats(info, BUILDINGS, tag=THEME, verbose=False)
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            ok = ok and st[bid]["inBand"]
            print("[%s] %-22s %-9s tris %4d/%4d height %5.2f band %.1f-%.1f foot %s %s %s" % (
                THEME, bid, rar, st[bid]["tris"], st[bid]["budget"], h, lo, hi, st[bid]["footprint"],
                "OK" if st[bid]["ok"] else "OVER", "in band" if lo <= h <= hi else "OUT OF BAND"))
        return st, ok

    # -------------------------------------------------------------- scale reference: the exported sb_foursquare OBJ
    def load_scale_ref():
        """imports art/export/suburban_v1/rare/obj/sb_foursquare.obj into a collection `sb_foursquare`, baking the
        importer's axis rotation and re-pointing its materials at the palette materials (columns 0..38 = suburban)"""
        if "sb_foursquare" in bpy.data.collections:
            return
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=SCALE_REF, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new("sb_foursquare")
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
                if ob.name.endswith(g):
                    grp = g
            ob["hac_group"] = grp
            ob["hac_rest_loc"] = list(ob.location)

    def drop_scale_ref():
        coll = bpy.data.collections.get("sb_foursquare")
        if coll:
            for ob in list(coll.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.collections.remove(coll)

    # -------------------------------------------------------------- renders
    ELEV, RZ = 28.0, 32.0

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

    def downscale(src, dst, width):
        img = bpy.data.images.load(src, check_existing=False)
        w, h = img.size
        img.scale(width, max(1, int(round(h * width / w))))
        img.filepath_raw = dst
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    def lineup(path, include=None, silhouette=False, res=(5000, 1900), spacing=9.6, scale_ref=True):
        """all ten (Common -> Mythic, left to right) + the suburban Craftsman Foursquare at the far left for scale"""
        entries = ([("sb_foursquare", "Craftsman Foursquare\n(suburban, scale)")] if scale_ref else []) + \
            [(bid, "%s\n%s" % (name, rar)) for bid, name, fam, rar, sig, hmax in BUILDINGS]
        n = len(entries)
        if silhouette:
            sc = bpy.data.scenes.new("render_sil")
            engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
            sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
            sc.render.resolution_x, sc.render.resolution_y = res
            sc.render.resolution_percentage = 100
            sc.render.image_settings.file_format = "PNG"
            sc.render.image_settings.color_mode = "RGB"
            sc.view_settings.view_transform = "Standard"
            w = bpy.data.worlds.new("sil_world")
            w.use_nodes = True
            w.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
            w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
            sc.world = w
            sc.view_layers[0].material_override = K.flat_material("hac_sil", (0.08, 0.1, 0.14), emit=True)
        else:
            sc = K.new_render_scene("render_lineup", res)
        xs = [i * spacing for i in range(n)]
        for i, (bid, text) in enumerate(entries):
            x = xs[n - 1 - i]
            if not silhouette:
                K.tile(sc, x, 0, RZ)
            K.place_copy(sc, bid, x, 0, RZ, include)
            if not silhouette:
                K.label(sc, text, x, 8.4, ELEV, 0.74, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 10.6, ELEV, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def closeups(bids, path, res=(900, 1150)):
        tmp = []
        for bid in bids:
            sc = K.new_render_scene("render_close", res)
            K.tile(sc, 0, 0, 0)
            K.place_copy(sc, bid, 0, 0, 0)
            h = LAST_STATS.get(bid, {}).get("height", 10.0)
            K.persp_camera(sc, (0, 0, h * 0.45), 11.0 + h * 1.25, 26.0, -32.0, lens=50)
            p = os.path.splitext(path)[0] + "_tmp_%s.png" % bid
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tmp.append(p)
        return stitch(tmp, path)

    def plot_view(path, res=(1800, 1300)):
        """the 10 on a 5 x 2 block of 8-stud cells (+ sb_foursquare), seen like the game camera (~60 studs, 3/4)"""
        sc = K.new_render_scene("render_plot", res)
        order = IDS + ["sb_foursquare"]
        for i, bid in enumerate(order):
            col, row = (i % 5, i // 5) if i < 10 else (5, 0)     # front row Commons/Rares, back row the rest
            x, y = (2.5 - col) * 8.0, (0.5 - row) * 8.0
            K.tile(sc, x, y, 0)
            K.place_copy(sc, bid, x, y, 0)
        K.persp_camera(sc, (0, 0, 4.0), 66.0, 42.0, -24.0, lens=40)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def renders(tag):
        load_scale_ref()
        out = {}
        p = os.path.join(EVID, "art_contemporary_%s.png" % tag)
        lineup(p)
        K.greyscale_copy(p, os.path.join(EVID, "art_contemporary_%s_grey.png" % tag))
        downscale(p, os.path.join(EVID, "art_contemporary_%s_800.png" % tag), 800)
        lineup(os.path.join(EVID, "art_contemporary_%s_silhouette.png" % tag), silhouette=True)
        lineup(os.path.join(EVID, "art_contemporary_%s_0stars.png" % tag), include={"Base"})
        out["lineup"] = p
        return out

    LAST_STATS = {}

    def tidy_and_save():
        drop_scale_ref()
        win = bpy.context.window
        if win:
            win.scene = bpy.data.scenes["hac_contemporary"]
        for s in list(bpy.data.scenes):
            if s.name != "hac_contemporary":
                for ob in list(s.collection.objects):
                    bpy.data.objects.remove(ob, do_unlink=True)
                bpy.data.scenes.remove(s)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    def main(mode, arg=None):
        sc, info = build()
        st, ok = stats(info)
        LAST_STATS.update(st)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "ok", "inBand")}
                                      for b in st}}
        if mode == "lineup":
            result["renders"] = renders(arg or "lineup")
            return result
        if mode == "close":
            ids = arg.split(",") if arg else IDS
            result["close"] = closeups(ids, os.path.join(EVID, "art_contemporary_close_%s.png" % (
                arg or "all").replace(",", "_")[:40]))
            return result
        assert ok, "a building is over budget / envelope / band"
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, "art/blender/hac_contemporary_v1.py")
        convert()
        tidy_and_save()
        tag = arg or "lineup_final"
        result["renders"] = renders(tag)
        p = plot_view(os.path.join(EVID, "art_contemporary_plotview.png"))
        downscale(p, os.path.join(EVID, "art_contemporary_plotview_800.png"), 800)
        closeups(IDS[:5], os.path.join(EVID, "art_contemporary_close_a.png"))
        closeups(IDS[5:], os.path.join(EVID, "art_contemporary_close_b.png"))
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
SIG_NOTE = ("themed signature `contemporary_mythic`: NO Anim parts on purpose (whole-model effect, "
            "src/client/Signature.luau / worker 21).")


def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked) then the contemporary manifest +
    studio/ContemporaryManifest.luau"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note=THEME)
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = THEME
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/contemporary_v1/rbxmesh/*.mesh + art/export/contemporary_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/contemporary_v1/ (one flat folder)")
    m["order"] = IDS
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = THEME
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
        if b.get("signature"):
            b["signatureNote"] = SIG_NOTE
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_contemporary_v1.py (mode all) from art/export/contemporary_v1/"
                 "manifest.json. Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh listed in the manifest (kit check: faces, 36-byte vertices, positive volume, UV columns ==
    colours, budget, parts) + contemporary extras: envelope, bands, ids / names / families vs the catalog, palette
    file present, Luau manifest in sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and set(m["buildings"]) == set(IDS), "manifest ids"
    cat = open(os.path.join(PROJ, "src", "shared", "Buildings.luau"), encoding="utf-8").read()
    for bid, name, fam, rar, sig, hmax in BUILDINGS:
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig, bid
        tail = '"contemporary", "%s", "%s", "%s" }' % (fam, rar, sig or "")
        rows = [ln for ln in cat.splitlines() if '{ "%s",' % bid in ln]
        assert len(rows) == 1 and tail in rows[0], ("catalog family / rarity / signature differ", bid, rows)
        if '"%s"' % name not in rows[0]:
            print("  NOTE %s: catalog display name differs from %r: %s" % (bid, name, rows[0].strip()))
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        assert BANDS[rar][0] - 1e-3 <= hi[1] <= BANDS[rar][1] + 1e-3, (bid, "band", hi[1])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert any(o["group"] == "stage1_lights" for o in b["objects"].values()), (bid, "no lights")
        assert b["parts"] == 4, (bid, "parts")
        print("  %-22s %-9s height %5.2f / %4.1f  band %s" % (bid, rar, hi[1], hmax, BANDS[rar]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/ContemporaryManifest.luau out of sync with manifest.json"
    print("[%s] check OK: %d meshes, manifest + Luau in sync, catalog rows match" % (THEME, n))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        MODE = _argv[0] if _argv else "all"
        RESULT = main(MODE, _argv[1] if len(_argv) > 1 else None)
        print("[contemporary] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
