"""Hatch a City - Classic Suburban, high tier v1 (worker 7: three Legendaries + the Mythic). Contract:
docs/SUBURBAN_PASS.md section 2 (catalog, art direction, envelope, budgets, naming, `estate_lights`, file split).
Briefs: docs/RESEARCH_REWARDS_CRAFTSMAN.md section 1. Notes: docs/ART_SUBURBAN_HIGH.md.

Buildings (all family Home, 1 x 1 cell):
  sb_wraparound       Wraparound Porch House  Legendary  WIDE L: porch wrapping front + right side under one turning
                                                         roof, stacked gables on the wing, porch swing
  sb_turret_house     Turret Corner House     Legendary  TALL: round corner turret, cone roof, patterned shingles, bay
  sb_stonegate_lodge  Stonegate Lodge         Legendary  BROAD: stone + timber front, porte-cochere arch, twin end chimneys
  sb_lantern_estate   Lantern Hill Estate     Mythic     the showpiece Craftsman estate (the user's photo), three roof
                                                         tiers to a lantern cupola, gate piers; signature `estate_lights`

Built on the SHARED kit art/blender/hac_suburban_kit.py (worker 5; imported read-only): palette, Builder, roofs, porch,
windows, turret, yard, resident, OBJ/FBX export (export_set) and the .mesh v2.00 converter with self-checks
(convert_set). The ONE palette texture is art/export/suburban_v1/hac_suburban_palette.png (written by the kit owner).
Local additions are marked "REQUEST FOR KIT" (stone arch from convex pieces, fieldstone scatter, porch rail).
Front = Blender +Y; design studs at FOOT_REF 7.4 (K.scale() = K.FOOT / 7.4 rescales everything); origin = bottom centre.

Run HEADLESS only (build() wipes the scene of this generator's own file):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_suburban_high_v1.py -- <mode>
Modes: lineup [tag]  build + the 4-building line-up (phase 1)
       all           build, motions, export, convert, signature_motion.json, renders, save .blend
       beauty        dusk beauty render of the estate only
       lineup12      the 12-building line-up from the three subsets' exported OBJs (+ the high set built live)
Plain Python 3 (no Blender):
  python art/blender/hac_suburban_high_v1.py --check   re-read every high .mesh and re-assert budgets/winding/UVs
  python art/blender/hac_suburban_high_v1.py --merge   merged art/export/suburban_v1/manifest.json + studio/SuburbanManifest.luau
"""
import os, sys, json, math, struct, zlib, random

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only)

SUB = K.EXPORT_ROOT
EXPORT = os.path.join(SUB, "high")
RBX = os.path.join(EXPORT, "rbxmesh")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "suburban")
BLEND = os.path.join(HERE, "hac_suburban_high_v1.blend")
LUAU = os.path.join(PROJ, "studio", "SuburbanManifest.luau")
MESH_PREFIX = K.MESH_PREFIX
PALETTE_FILE = K.PALETTE_FILE
SHARED_PALETTE = K.PALETTE_PATH
BUILD_JSON = "suburban_high_build.json"
MANIFEST = "manifest_high.json"
FPS = 100

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

# ------------------------------------------------------------------ catalogue (docs/SUBURBAN_PASS.md section 2)
BUILDINGS = [
    # id, name, family, rarity, signature, max height (design studs)
    ("sb_wraparound", "Wraparound Porch House", "Home", "Legendary", None, 15.0),
    ("sb_turret_house", "Turret Corner House", "Home", "Legendary", None, 15.0),
    ("sb_stonegate_lodge", "Stonegate Lodge", "Home", "Legendary", None, 15.0),
    ("sb_lantern_estate", "Lantern Hill Estate", "Home", "Mythic", "estate_lights", 19.0),
]
BUDGET = K.BUDGET
MAX_PARTS = K.MAX_PARTS
PALETTE, PIDX, EMISSIVE, COLS, TEX = K.PALETTE, K.PIDX, K.EMISSIVE, K.COLS, K.TEX
hex_rgb, uv_of = K.hex_rgb, K.uv_of


def SCALE():
    return K.scale()


def palette_path():
    """the shared PNG; if it is stale versus K.PALETTE (kit appended colours, PNG not regenerated yet) the renders use
    a private regenerated copy in this generator's export folder (never the shared file)"""
    tmp = os.path.join(EXPORT, "_palette_check.png")
    os.makedirs(EXPORT, exist_ok=True)
    K.write_palette(tmp)
    same = os.path.exists(SHARED_PALETTE) and open(SHARED_PALETTE, "rb").read() == open(tmp, "rb").read()
    if same:
        os.remove(tmp)
        return SHARED_PALETTE
    print("[sbhigh] WARNING: shared palette PNG differs from K.PALETTE; rendering with %s" % tmp)
    return tmp


# ------------------------------------------------------------------ axes (Blender <-> Roblox)
def bl_to_rbx_pos(b):
    return [b[0], b[2], -b[1]]


def rbx_to_bl_pos(p):
    return (p[0], -p[2], p[1])


def rbx_to_bl_rot(r):
    return (math.radians(r[0]), math.radians(-r[2]), math.radians(r[1]))


def bl_to_rbx_rot(b):
    return [math.degrees(b[0]), math.degrees(b[2]), -math.degrees(b[1])]


def rbx_to_bl_scale(s):
    return (s[0], s[2], s[1])


def bl_to_rbx_scale(b):
    return [b[0], b[2], b[1]]


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz, facade = K.rot_xyz, K.facade
    FRONT = Matrix.Identity(3)

    # -------------------------------------------------------------- REQUEST FOR KIT (local until the kit has them)
    class HB(K.Builder):
        """the kit Builder + arch_y: a stone wall face with a round-headed opening, built from CONVEX pieces (a concave
        ngon cap gets triangulated across the opening)"""

        def arch_y(self, W, z0, H, w, zs, zc, y0, y1, mat, n=6):
            self.bounds(-W, -w, y0, y1, z0, H, mat)
            self.bounds(w, W, y0, y1, z0, H, mat)
            pts = [(w * math.cos(math.pi * (1 - i / n)), zs + (zc - zs) * math.sin(math.pi * (1 - i / n))) for i in range(n + 1)]
            for (xa, za), (xb, zb) in zip(pts, pts[1:]):
                prof = [(xa, za), (xb, zb), (xb, H), (xa, H)]
                self.ring_solid([Vector((x, y0, z)) for x, z in prof], [Vector((x, y1, z)) for x, z in prof], mat)

    class Parts(K.Parts):
        def add(self, role, pivot=(0, 0, 0), anim=None, star=None):
            name = "%s_%s" % (self.bid, role if anim is None else "anim_" + anim)
            group = role if role in self.ROLES else "Anim"
            b = HB(name, pivot)
            self.parts.append((b, {"role": role if anim is None else "anim", "group": group, "animPart": anim,
                                   "pivot_bl": list(pivot), "starStage": star}))
            return b

    def stones(b, side, dist, C, u0, u1, v0, v1, n, seed, mats=("stone_dark",)):
        """REQUEST FOR KIT: scattered fieldstone blocks proud of a stone face (reads as stone at the game camera)"""
        R, at = facade(side, dist, C)
        rnd = random.Random(seed)
        for i in range(n):
            w, h = rnd.uniform(0.32, 0.6), rnd.uniform(0.18, 0.3)
            u, v = rnd.uniform(u0 + w / 2, u1 - w / 2), rnd.uniform(v0 + h / 2, v1 - h / 2)
            b.box(at(u, 0.02, v), (w, 0.08, h), mats[i % len(mats)], R)

    def rail(b, x0, y0, x1, y1, z, mat="trim_white", t=0.1):
        """porch top rail between two column centres (inset from the columns)"""
        if abs(y1 - y0) < 1e-6:
            b.bounds(min(x0, x1) + 0.2, max(x0, x1) - 0.2, y0 - t / 2, y0 + t / 2, z, z + 0.12, mat)
        else:
            b.bounds(x0 - t / 2, x0 + t / 2, min(y0, y1) + 0.2, max(y0, y1) - 0.2, z, z + 0.12, mat)

    def column_on_pier(b, x, y, z0, z1, pier_h=0.6, pier_w=0.44, w0=0.32, w1=0.2):
        top = K.pier(b, x, y, z0, pier_h, w=pier_w, mat="stone_light", cap="stone_dark")
        K.tapered_column(b, x, y, top, z1, w0=w0, w1=w1)

    # ============================================================== Legendary 1: Wraparound Porch House (WIDE L)
    def b_wraparound(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        DECK = 0.75
        # main body: two storeys, ridge along X
        MX0, MX1, MY0, MY1, MT = -3.4, 1.5, -3.35, -0.1, 6.5
        K.plinth(base, MX0, MX1, MY0, MY1, G, DECK, "stone_light")
        K.walls(base, MX0, MX1, MY0, MY1, DECK, MT, "siding_sage")
        K.belt(base, MX0, MX1, MY0, MY1, 3.15)
        K.corner_boards(base, MX0, MX1, MY0, MY1, DECK, MT, which=(0, 1, 2))
        K.gable_roof(base, (MX0 + MX1) / 2, (MY0 + MY1) / 2, MX1 - MX0, MY1 - MY0, MT, 2.2, axis="x", over=0.32,
                     ext=0.3, roof="roof_slate", fill="siding_sage")
        # front wing: a broad lower gable with a narrower attic gable climbing behind it (the stacked gables)
        WX0, WX1, WY0, WY1, WT = -3.4, -0.6, -1.4, 1.75, 6.0
        WC = ((WX0 + WX1) / 2, 0)
        K.plinth(base, WX0, WX1, WY0, WY1, G, DECK, "stone_light")
        K.walls(base, WX0, WX1, WY0, WY1, DECK, WT, "siding_sage")
        K.belt(base, WX0, WX1, WY0, WY1, 3.15)
        K.corner_boards(base, WX0, WX1, WY0, WY1, DECK, WT, which=(2, 3))
        K.gable_roof(base, WC[0], (WY0 + WY1) / 2, WY1 - WY0, WX1 - WX0, WT, 1.8, axis="y", over=0.27, ext=0.3,
                     roof="roof_slate", fill="shingle_honey")
        AX0, AX1, AY0, AY1, AT = WC[0] - 0.85, WC[0] + 0.85, -1.4, 0.85, 9.0
        K.walls(base, AX0, AX1, AY0, AY1, 6.4, AT, "siding_sage")
        zr = K.gable_roof(base, WC[0], (AY0 + AY1) / 2, AY1 - AY0, AX1 - AX0, AT, 1.65, axis="y", over=0.3, ext=0.28,
                          roof="roof_slate", fill="shingle_honey")
        base.cyl((WC[0], AY1 + 0.2, zr - 0.05), 0.05, 0.7, "metal", sides=4)          # finial on the top gable
        base.ico((WC[0], AY1 + 0.2, zr + 0.7), 0.11, "metal", sub=1)
        K.window(base, lit, "front", AY1, 0, 8.45, 0.7, 0.75, C=WC, style="single", sill=False, head=False)
        for s in (-1, 1):
            K.knee_brace(base, "front", WY1, s * 1.25, WT - 0.05, size=0.45, C=WC, mat="trim_white")
        K.window_group(base, lit, "front", WY1, 0, 4.7, 0.52, 1.2, n=2, C=WC, head=False)
        K.window_group(base, lit, "front", WY1, 0, 1.95, 0.6, 1.15, n=2, C=WC, head=False)
        K.window(base, lit, "left", -WX0, 0.25, 4.7, 0.7, 1.15, muntins=1, head=False)
        # main front behind the porch + right side behind the side porch
        DX = 0.4
        K.door(base, lit, "front", MY1, DX, DECK, w=0.9, h=2.0, mat="door_red")
        K.wall_lantern(base, lit, "front", MY1, DX + 0.78, DECK + 1.6)
        K.window_group(base, lit, "front", MY1, 0.5, 4.8, 0.5, 1.2, n=2, head=False)
        K.window_group(base, lit, "right", MX1, 1.75, 1.9, 0.5, 1.1, n=2, head=False)
        K.window_group(base, lit, "right", MX1, 1.75, 4.8, 0.5, 1.2, n=2, head=False)
        K.window(base, None, "back", -MY0, 0.0, 4.8, 0.8, 1.0, style="single", head=False, sill=False)
        # the wraparound porch: front (x -0.6..3.55) + right side (y -3.45..-0.1) under one turning hip roof
        for x0, x1, y0, y1 in ((WX1, 3.55, MY1, 2.05), (MX1, 3.55, -3.45, MY1)):
            base.bounds(x0, x1, y0, y1, G, DECK - 0.08, "stone_light")
            base.bounds(x0, x1 + 0.05, y0 - (0.05 if y0 < -3 else 0), y1 + 0.05, DECK - 0.08, DECK, "porch_wood")
        cols = [(-0.35, 1.82), (1.15, 1.82), (2.3, 1.82), (3.3, 1.82), (3.3, 0.55), (3.3, -1.25), (3.3, -3.15)]
        for x, y in cols:
            column_on_pier(base, x, y, DECK, 3.1, pier_h=0.55, pier_w=0.42, w0=0.3, w1=0.19)
        for (x0, y0), (x1, y1) in zip(cols[1:], cols[2:]):
            rail(base, x0, y0, x1, y1, DECK + 0.62)
        base.bounds(WX1 + 0.05, 1.5, 1.72, 1.92, 3.1, 3.32, "trim_white")
        base.bounds(1.5, 3.5, 1.72, 1.92, 3.1, 3.32, "trim_white")
        base.bounds(3.2, 3.4, -3.42, 1.92, 3.1, 3.32, "trim_white")
        K.hip_roof(base, (WX1 + 3.5) / 2, (MY1 + 2.0) / 2, 3.5 - WX1, 2.0 - MY1, 3.32, 0.72, over=0.15, t=0.16)
        K.hip_roof(base, (MX1 + 3.5) / 2, (-3.42 + 0.35) / 2, 3.5 - MX1, 0.35 + 3.42, 3.32, 0.72, over=0.15, t=0.16)
        K.gable_roof(base, DX, 1.75, 0.75, 1.45, 3.32, 0.72, axis="y", over=0.12, ext=0.18, t=0.15,
                     roof="roof_slate", fill="siding_cream")
        K.porch_steps(base, DX, 2.05, DECK, w=1.1, n=2, z_ground=G)
        K.path_strip(base, DX - 0.45, DX + 0.45, 2.7, 3.62, G)
        # porch swing at the corner of the side porch
        sx, sy = 2.55, -0.75
        for dy in (-0.55, 0.55):
            base.box((sx, sy + dy, 2.3), (0.04, 0.04, 1.6), "metal")
        base.box((sx, sy, 1.45), (0.5, 1.25, 0.1), "porch_wood")
        base.box((sx + 0.22, sy, 1.75), (0.08, 1.25, 0.55), "porch_wood")
        base.box((sx - 0.02, sy, 1.55), (0.42, 1.1, 0.1), "siding_blue")
        K.post_lantern(base, lit, DX + 0.75, 3.25, G, h=1.25)
        # stage 2: hedges, flower beds, mailbox
        K.hedge(ex, -3.55, DX - 0.7, 3.05, 3.55, G, 0.5)
        K.hedge(ex, DX + 1.05, 3.55, 3.05, 3.55, G, 0.5)
        K.flower_bed(ex, 1.45, 3.45, 2.25, 2.65, ("flower_pink", "flower_yellow", "flower_lilac"), z=G, n=3)
        K.flower_bed(ex, -3.35, -0.75, 2.2, 2.6, ("flower_yellow", "flower_pink"), z=G, n=3, seed=2)
        K.shrub(ex, -3.25, -0.75, G, 0.36, sub=1)
        # stage 3: resident by the swing
        K.resident(res, (2.45, 0.75, DECK), shirt="door_teal", s=0.62)

    # ============================================================== Legendary 2: Turret Corner House (TALL)
    def b_turret_house(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        DECK = 0.7
        MX0, MX1, MY0, MY1, MT = -1.55, 3.4, -3.35, 0.55, 6.1
        K.plinth(base, MX0, MX1, MY0, MY1, G, DECK, "stone_light")
        K.walls(base, MX0, MX1, MY0, MY1, DECK, MT, "siding_blue")
        K.belt(base, MX0, MX1, MY0, MY1, 3.15)
        K.corner_boards(base, MX0, MX1, MY0, MY1, DECK, MT, which=(0, 1))
        K.gable_roof(base, (MX0 + MX1) / 2, (MY0 + MY1) / 2, MX1 - MX0, MY1 - MY0, MT, 3.0, axis="x", over=0.35,
                     ext=0.25, roof="roof_charcoal", fill="shingle_honey")
        # steep front cross gable with fish-scale shingle bands + bay window under it
        GX0, GX1, GY0, GY1 = 0.95, 3.4, -1.3, 1.45
        GC = ((GX0 + GX1) / 2, 0)
        K.plinth(base, GX0, GX1, GY0, GY1, G, DECK, "stone_light")
        K.walls(base, GX0, GX1, GY0, GY1, DECK, MT, "siding_blue")
        K.belt(base, GX0, GX1, GY0, GY1, 3.15)
        K.corner_boards(base, GX0, GX1, GY0, GY1, DECK, MT, which=(2, 3))
        K.gable_roof(base, GC[0], (GY0 + GY1) / 2, GY1 - GY0, GX1 - GX0, MT, 2.75, axis="y", over=0.24, ext=0.3,
                     roof="roof_charcoal", fill="siding_cream")
        K.shingle_band(base, "front", GY1, -0.85, 0.85, 6.55, 6.95, C=GC, mat="shingle_honey", teeth=6)
        K.shingle_band(base, "front", GY1, -0.5, 0.5, 7.35, 7.7, C=GC, mat="roof_slate", teeth=4)
        K.bay_window(base, lit, "front", GY1, 0, DECK, w=1.9, h=1.15, depth=0.6, C=GC, wall="siding_blue",
                     roof="roof_charcoal")
        K.window_group(base, lit, "front", GY1, 0, 4.65, 0.5, 1.15, n=2, C=GC, head=False)
        # the turret: front-left corner, three storeys, patterned shingle bands, tall cone (the street's tallest point)
        TC, TR, TT = (-1.75, 0.6), 1.45, 9.4
        for z in (3.15, 6.1):
            base.cyl((TC[0], TC[1], z - 0.08), TR + 0.07, 0.16, "trim_white", sides=10)
        base.cyl((TC[0], TC[1], 6.35), TR + 0.04, 0.42, "shingle_honey", sides=10)
        base.cyl((TC[0], TC[1], 8.45), TR + 0.04, 0.42, "shingle_honey", sides=10)
        K.turret(base, lit, TC[0], TC[1], TR, G, TT, 4.3, sides=10, wall="siding_cream", roof="roof_slate",
                 windows=[(60, 1.95), (125, 1.95), (60, 4.65), (125, 4.65), (95, 7.6), (160, 7.6)],
                 win_size=(0.55, 1.0), shingles=None)
        # entry porch between turret and bay: turned posts + spindle frieze
        PX0, PX1 = -0.3, 0.95
        base.bounds(PX0, PX1, MY1, 2.0, G, DECK - 0.08, "stone_light")
        base.bounds(PX0, PX1, MY1, 2.05, DECK - 0.08, DECK, "porch_wood")
        for x in (PX0 + 0.12, PX1 - 0.12):
            base.cyl((x, 1.85, DECK), 0.09, 2.2, "trim_white", sides=6)
        base.bounds(PX0 + 0.05, PX1 - 0.05, 1.8, 1.9, DECK + 2.1, DECK + 2.2, "trim_white")
        for i in range(5):
            base.box((PX0 + 0.3 + 0.16 * i, 1.85, DECK + 1.98), (0.05, 0.05, 0.22), "trim_white")
        K.gable_roof(base, (PX0 + PX1) / 2, 1.25, 1.6, PX1 - PX0 + 0.1, DECK + 2.3, 0.75, axis="y", over=0.15, ext=0.15,
                     t=0.15, roof="roof_charcoal", fill="trim_white")
        DX = (PX0 + PX1) / 2
        K.door(base, lit, "front", MY1, DX, DECK, w=0.8, h=1.95, mat="door_teal")
        K.hanging_lantern(base, lit, DX, 1.5, DECK + 2.3, drop=0.2)
        K.porch_steps(base, DX, 2.05, DECK, w=0.95, n=2, z_ground=G)
        K.path_strip(base, DX - 0.4, DX + 0.4, 2.65, 3.62, G)
        K.window(base, lit, "front", MY1, DX, 4.65, 0.7, 1.15, muntins=1, head=False)
        K.window(base, lit, "right", MX1, 1.9, 1.95, 0.75, 1.1, muntins=1, head=False)
        K.window(base, lit, "right", MX1, 1.9, 4.65, 0.75, 1.1, muntins=1, head=False)
        K.window(base, None, "back", -MY0, -0.9, 4.65, 0.8, 1.05, style="single", head=False, sill=False)
        K.chimney(base, 2.6, -2.45, 5.5, 10.0, w=0.62, d=0.62, mat="brick", cap="stone_dark", pot=False)
        K.picket_fence(base, -3.5, 3.5, 3.38, G, h=0.6, n=12, gap_at=DX, gap_w=1.0)
        K.post_lantern(base, lit, DX - 0.7, 3.12, G, h=1.3)
        # stage 2: rose bushes, flower bed under the bay, mailbox
        K.flower_bed(ex, GC[0] - 1.05, GC[0] + 1.05, 2.2, 2.6, ("flower_pink", "flower_lilac", "flower_pink"), z=G, n=4)
        for i, (x, y) in enumerate(((-3.15, 2.7), (-2.35, 2.85))):
            K.shrub(ex, x, y, G, 0.32, sub=1)
            ex.ico((x + 0.08, y + 0.12, G + 0.52), 0.11, ("flower_pink", "door_red", "flower_pink")[i], sub=1)
        K.resident(res, (DX, 1.45, DECK), shirt="flower_lilac", s=0.6)

    # ============================================================== Legendary 3: Stonegate Lodge (BROAD stone arch)
    def b_stonegate_lodge(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        MX0, MX1, MY0, MY1, ZS, MT = -2.95, 2.95, -3.1, 0.35, 3.4, 6.1
        base.bounds(MX0, MX1, MY0, MY1, G, ZS, "stone_light")
        base.bounds(MX0 + 0.06, MX1 - 0.06, MY0 + 0.06, MY1 - 0.06, ZS, MT, "shingle_honey")
        K.belt(base, MX0, MX1, MY0, MY1, ZS + 0.04, h=0.2, mat="wood_dark")
        for x in (-2.85, -2.05, 2.05, 2.85):                 # timber posts on the upper storey
            base.box((x, MY1 - 0.02, (ZS + MT) / 2), (0.16, 0.12, MT - ZS), "wood_dark")
        zr = K.gable_roof(base, 0, (MY0 + MY1) / 2, MX1 - MX0, MY1 - MY0, MT, 2.55, axis="x", over=0.55, ext=0.25,
                          roof="roof_charcoal", fill="shingle_honey", trim="wood_dark", soffit="wood_dark")
        stones(base, "front", MY1, (0, 0), MX0 + 0.1, -2.05, G + 0.15, ZS - 0.15, 5, 11)
        stones(base, "front", MY1, (0, 0), 2.05, MX1 - 0.1, G + 0.15, ZS - 0.15, 5, 12)
        # twin stone chimneys at both gable ends (bookends), log purlin ends poking from the rakes
        for s in (-1, 1):
            K.chimney(base, s * 3.15, -1.375, G, 11.0, w=0.85, d=1.1, mat="stone_light", cap="stone_dark",
                      band="stone_dark")
            stones(base, "front", -1.375 + 0.55, (s * 3.15, 0), -0.35, 0.35, 0.6, 10.2, 4, 20 + s)
            for y in (-0.35, -2.6):
                z = K.roof_z(-1.375, 1.725, MT, 2.55, y) - 0.25
                base.cyl((s * 3.0, y, z), 0.11, 0.42, "wood_dark", sides=6, R=rot_xyz(y=90 * s))
        # porte-cochere: projecting stone arch with its own half-timbered gable
        PX, PY0, PY1, PH = 1.95, MY1, 3.35, 3.75
        base.arch_y(PX, G, PH, 1.2, 2.2, 3.2, PY1 - 0.6, PY1, "stone_light")
        for sx in (-1, 1):
            xa, xb = (PX - 0.5, PX) if sx > 0 else (-PX, -PX + 0.5)
            base.bounds(xa, xb, PY0, PY0 + 0.6, G, PH, "stone_light")
            base.bounds(xa - 0.03, xb + 0.03, PY0 + 0.6, PY1 - 0.6, PH - 0.42, PH, "stone_light")
        stones(base, "front", PY1, (0, 0), -PX + 0.1, -1.25, G + 0.15, PH - 0.2, 2, 31)
        stones(base, "front", PY1, (0, 0), 1.25, PX - 0.1, G + 0.15, PH - 0.2, 2, 32)
        Rf, atf = facade("front", PY1, (0, 0))
        base.box(atf(0, 0.04, 3.32), (0.44, 0.1, 0.5), "stone_dark", Rf)              # keystone
        base.bounds(-PX - 0.15, PX + 0.15, PY0, PY1 + 0.12, PH, PH + 0.25, "wood_dark")
        z0g = PH + 0.25
        zg = K.gable_roof(base, 0, (PY0 + PY1) / 2, PY1 - PY0, 2 * PX + 0.1, z0g, 2.2, axis="y", over=0.38, ext=0.3,
                          roof="roof_charcoal", fill="siding_cream", trim="wood_dark", soffit="wood_dark")
        yf = PY1 + 0.03
        base.bounds(-PX + 0.05, PX - 0.05, yf - 0.04, yf + 0.06, z0g + 0.5, z0g + 0.62, "wood_dark")
        for x in (-0.95, 0.0, 0.95):
            top = zg - 0.12 - abs(x) * (2.2 / (PX + 0.05)) - 0.08
            base.bounds(x - 0.07, x + 0.07, yf - 0.04, yf + 0.06, z0g, top, "wood_dark")
        for s in (-1, 1):
            base.box((s * 1.05, yf + 0.01, z0g + 0.9), (0.12, 0.1, 0.95), "wood_dark", rot_xyz(y=-s * 40))
        K.window(base, lit, "front", PY1, 0.0, z0g + 1.12, 0.6, 0.55, style="single", sill=False, head=False,
                 frame="wood_dark")
        # under the arch: double door with wall lanterns; the drive
        base.bounds(-PX + 0.45, PX - 0.45, MY1 - 0.02, MY1 + 0.03, G, PH - 0.05, "wood_dark")     # dark recess: the arch reads as a hole
        base.bounds(-PX + 0.45, PX - 0.45, PY0, PY1 - 0.6, PH - 0.12, PH, "wood_dark")              # ceiling
        K.door(base, lit, "front", MY1 + 0.03, 0.0, G, w=1.3, h=2.3, mat="porch_wood", frame="stone_dark", lights=3)
        for s in (-1, 1):
            K.wall_lantern(base, lit, "front", MY1, s * 0.98, 2.3)
        K.path_strip(base, -1.15, 1.15, MY1, 3.62, G, mat="concrete")
        # windows: stone-framed ground windows, timber upper windows
        for s in (-1, 1):
            K.window(base, lit, "front", MY1, s * 2.45, 1.85, 0.8, 1.3, muntins=2, frame="stone_dark", head=False)
            K.window_group(base, lit, "front", MY1, s * 2.45, 4.85, 0.42, 1.0, n=2, frame="wood_dark", head=False)
        K.window(base, lit, "right", MX1, 2.55, 1.85, 0.8, 1.2, muntins=1, frame="stone_dark", head=False)
        K.window(base, lit, "left", -MX0, -2.55, 1.85, 0.8, 1.2, muntins=1, frame="stone_dark", head=False)
        K.window(base, None, "back", -MY0, 0.0, 1.85, 1.0, 1.2, frame="stone_dark", head=False, sill=False)
        # low stone garden walls with lantern piers either side of the drive
        for s in (-1, 1):
            xa, xb = sorted((s * 2.15, s * 3.55))
            base.bounds(xa, xb, 3.15, 3.5, G, 0.72, "stone_light")
            base.bounds(xa - 0.03, xb + 0.03, 3.12, 3.53, 0.72, 0.82, "stone_dark")
            top = K.pier(base, s * 1.62, 3.33, G, 0.95, w=0.48)
            K.post_lantern(base, lit, s * 1.62, 3.33, top, h=0.22)
        # stage 2: firewood stack, shrubs, flowers on the garden walls
        for (dy, dz) in ((-0.2, 0.1), (0.0, 0.1), (0.2, 0.1), (-0.1, 0.28), (0.1, 0.28)):
            ex.cyl((-3.2, 0.75 + dy, G + dz), 0.1, 0.9, "porch_wood", sides=5, R=rot_xyz(y=90))
        ex.box((-2.3, 0.75, G + 0.4), (0.06, 0.6, 0.8), "wood_dark")
        for x in (-2.9, -2.35, 2.35, 2.9):
            K.shrub(ex, x, 2.75, G, 0.3, sub=1)
        for s in (-1, 1):
            for i in range(3):
                ex.ico((s * (2.45 + 0.42 * i), 3.33, 0.92), 0.12, ("flower_yellow", "flower_pink", "flower_lilac")[i], sub=1)
        K.resident(res, (0.75, 1.45, G), shirt="shutter_green", s=0.62)

    # ============================================================== Mythic: Lantern Hill Estate (signature estate_lights)
    EST = dict(F=0.9, L1=0.9, L2=4.3, L3=7.7, DOORX=-0.9, CUP=(-0.325, -1.75))

    def b_lantern_estate(S):
        F, L1, L2, L3, DOORX, CUP = EST["F"], EST["L1"], EST["L2"], EST["L3"], EST["DOORX"], EST["CUP"]
        base = S.add("Base")
        lv1 = S.add("anim", pivot=(0, 0, L1), anim="Level1")
        lv2 = S.add("anim", pivot=(0, 0, L2), anim="Level2")
        lv3 = S.add("anim", pivot=(0, 0, L3), anim="Level3")
        lant = S.add("anim", pivot=(DOORX, 1.6, 3.55), anim="PorchLantern", star=1)
        w1 = S.add("anim", pivot=(0, 0, L1), anim="Windows1", star=1)
        w2 = S.add("anim", pivot=(0, 0, L2), anim="Windows2", star=1)
        w3 = S.add("anim", pivot=(0, 0, L3), anim="Windows3", star=1)
        cl = S.add("anim", pivot=(CUP[0], CUP[1], 12.15), anim="CupolaLight", star=1)
        res = S.add("stage3_resident")
        G = K.lot(base)
        # ---- Base (the yard, always there): foundation terrace, porch deck, broad steps, gate piers, hedges, beds, tree
        base.bounds(-3.55, 3.45, -3.4, 1.6, G, F, "stone_light")
        base.bounds(-3.55, 1.35, 0.35, 2.5, G, F - 0.08, "stone_light")
        base.bounds(-3.58, 1.38, 0.35, 2.53, F - 0.08, F, "porch_wood")
        stones(base, "front", 2.5, (0, 0), -3.45, -1.8, G + 0.08, F - 0.14, 3, 41)
        stones(base, "front", 2.5, (0, 0), 0.0, 1.25, G + 0.08, F - 0.14, 2, 42)
        for i in range(3):
            base.bounds(DOORX - 0.75, DOORX + 0.75, 2.45 + 0.25 * i, 2.75 + 0.25 * i, G, F - 0.14 - 0.19 * i, "path_stone")
        K.path_strip(base, DOORX - 0.55, DOORX + 0.55, 3.2, 3.62, G)
        for x in (DOORX - 0.88, DOORX + 0.88):
            top = K.pier(base, x, 3.3, G, 1.25, w=0.5)
            K.post_lantern(base, lant, x, 3.3, top, h=0.14)
        K.hedge(base, -3.6, DOORX - 1.2, 3.05, 3.6, G, 0.55)
        K.hedge(base, DOORX + 1.2, 3.6, 3.05, 3.6, G, 0.55)
        K.flower_bed(base, -3.45, DOORX - 0.85, 2.6, 2.95, ("flower_pink", "flower_yellow", "flower_lilac"), z=G, n=4)
        K.flower_bed(base, DOORX + 0.85, 1.3, 2.6, 2.95, ("flower_lilac", "flower_yellow"), z=G, n=3, seed=1)
        K.flower_bed(base, 1.5, 3.45, 1.75, 2.2, ("flower_yellow", "flower_pink", "flower_lilac"), z=G, n=4, seed=2)
        K.shrub(base, 3.2, 2.6, G, 0.34, sub=1)
        K.small_tree(base, -2.55, -2.45, G, h=6.0, r=1.05, second=False)
        # ---- Level1: ground storey (left wing, centre, stone wing), porch columns on stone piers, porch roof
        LW = (-3.42, -1.95, -3.0, 0.35)
        CB = (-1.95, 1.3, -3.25, 0.35)
        SW = (1.3, 3.4, -3.25, 1.5)
        lv1.bounds(LW[0], LW[1], LW[2], LW[3], L1, 3.9, "siding_blue")
        K.hip_roof(lv1, (LW[0] + LW[1]) / 2, (LW[2] + LW[3]) / 2, LW[1] - LW[0], LW[3] - LW[2], 3.9, 1.0, over=0.18,
                   roof="roof_charcoal")
        lv1.bounds(CB[0], CB[1], CB[2], CB[3], L1, L2, "siding_blue")
        lv1.bounds(SW[0], SW[1], SW[2], SW[3], L1, L2, "stone_light")
        stones(lv1, "front", SW[3], (0, 0), SW[0] + 0.1, SW[1] - 0.1, L1 + 0.15, L2 - 0.2, 6, 51)
        stones(lv1, "right", SW[1], (0, 0), -1.4, 0.2, L1 + 0.15, L2 - 0.2, 3, 52)
        cols = [-3.25, -1.85, 0.05, 1.1]
        for x in cols:
            column_on_pier(lv1, x, 2.2, L1, 3.95, pier_h=1.0, pier_w=0.56, w0=0.4, w1=0.26)
        lv1.bounds(-3.55, 1.38, 2.02, 2.38, 3.95, 4.22, "trim_white")
        for x0, x1 in ((cols[0], cols[1]), (cols[2], cols[3])):
            rail(lv1, x0, 2.2, x1, 2.2, L1 + 0.8)
        for x in cols[1:3]:                                                     # brackets at the entry bay
            for sx in (-1, 1):
                lv1.box((x + sx * 0.32, 2.2, 3.78), (0.42, 0.1, 0.1), "trim_white", Matrix.Rotation(math.radians(45 * sx), 3, "Y"))
        K.shed_roof(lv1, -3.62, 1.45, 0.3, 2.62, 4.15, 4.85, low="front", t=0.16, roof="roof_slate")
        for x in (-2.8, -1.65, -0.15, 0.95):                                   # standing seams on the metal porch roof
            lv1.prism_x([(0.32, 4.86), (2.6, 4.17), (2.6, 4.12), (0.32, 4.81)], x - 0.03, x + 0.03, "roof_slate_dark")
        K.door(lv1, w1, "front", CB[3], DOORX, L1, w=1.2, h=2.35, mat="porch_wood", lights=3)
        for s in (-1, 1):
            K.window(lv1, w1, "front", CB[3], DOORX + s * 0.95, L1 + 1.2, 0.3, 1.85, style="single", sill=False, head=False)
        K.window(lv1, w1, "front", CB[3], 0.8, L1 + 1.5, 0.7, 1.5, muntins=1, head=False)
        K.window_group(lv1, w1, "front", LW[3], -2.85, L1 + 1.45, 0.42, 1.5, n=2, head=False)
        K.window_group(lv1, w1, "front", SW[3], 2.35, L1 + 1.6, 0.5, 1.5, n=2, head=False)
        Rs, ats = facade("front", SW[3], (0, 0))
        for s in (-1, 1):
            lv1.box(ats(2.35 + s * 0.86, 0.06, L1 + 1.6), (0.3, 0.08, 1.6), "shutter_navy", Rs)
        K.window(lv1, w1, "left", -LW[0], -1.3, L1 + 1.5, 0.75, 1.3, muntins=1, head=False)
        K.window(lv1, w1, "right", SW[1], 0.9, L1 + 1.6, 0.75, 1.3, muntins=1, head=False)
        K.window(lv1, w1, "right", SW[1], 2.6, L1 + 1.6, 0.75, 1.3, muntins=1, head=False)
        K.hanging_lantern(lv1, lant, DOORX, 1.6, 4.32, drop=0.5, s=1.25)
        # ---- Level2: upper storey, the stone wing's front gable, the main hip roof
        K.belt(lv2, CB[0], CB[1], CB[2], CB[3], L2 + 0.07)
        lv2.bounds(CB[0], CB[1], CB[2], CB[3], L2 + 0.14, L3, "siding_blue")
        lv2.bounds(SW[0], SW[1], SW[2], SW[3], L2, 5.8, "stone_light")
        SWC = ((SW[0] + SW[1]) / 2, 0)
        K.gable_roof(lv2, SWC[0], (SW[2] + SW[3]) / 2, SW[3] - SW[2], SW[1] - SW[0], 5.8, 2.0, axis="y", over=0.2,
                     ext=0.3, roof="roof_charcoal", fill="shingle_honey")
        for s in (-1, 1):
            K.knee_brace(lv2, "front", SW[3], s * 0.82, 5.75, size=0.4, C=SWC, mat="trim_white")
        K.window(lv2, w2, "front", SW[3], 0, 6.55, 0.55, 0.55, C=SWC, style="single", sill=False, head=False)
        K.window_group(lv2, w2, "front", CB[3], -0.55, L2 + 1.6, 0.5, 1.2, n=3, head=False)
        K.window(lv2, w2, "front", CB[3], 0.85, L2 + 1.6, 0.55, 1.2, muntins=1, head=False)
        K.window(lv2, w2, "left", -CB[0], -1.5, L2 + 1.9, 0.7, 1.1, muntins=1, head=False)
        K.hip_roof(lv2, (CB[0] + CB[1]) / 2, (CB[2] + CB[3]) / 2, CB[1] - CB[0], CB[3] - CB[2], L3, 3.1, over=0.4,
                   roof="roof_charcoal")
        # ---- Level3: the big jettied attic gable (photo centre) + the lantern cupola on the hip
        AX, AW, AY0, AY1 = -0.45, 2.7, -0.6, 0.65
        K.belt(lv3, AX - AW / 2, AX + AW / 2, AY0, AY1, L3 + 0.07)
        lv3.bounds(AX - AW / 2, AX + AW / 2, AY0, AY1, L3 + 0.14, 9.3, "shingle_honey")
        zg = K.gable_roof(lv3, AX, (AY0 + AY1) / 2, AY1 - AY0, AW, 9.3, 2.4, axis="y", over=0.35, ext=0.35,
                          roof="roof_charcoal", fill="shingle_honey")
        K.shingle_band(lv3, "front", AY1, -1.25, 1.25, 9.3, 9.62, C=(AX, 0), mat="siding_cream", teeth=7)
        for s in (-1, 1):
            K.knee_brace(lv3, "front", AY1, s * 1.22, 9.25, size=0.5, C=(AX, 0), mat="trim_white")
        lv3.box((AX, AY1 + 0.25, zg - 0.6), (0.12, 0.12, 0.75), "trim_white")         # king post
        K.window_group(lv3, w3, "front", AY1, 0, 8.45, 0.5, 0.95, n=2, C=(AX, 0), head=False)
        K.window(lv3, w3, "front", AY1, 0, 10.35, 0.45, 0.42, C=(AX, 0), style="single", sill=False, head=False)
        cx, cy = CUP
        lv3.box((cx, cy, 10.35), (1.55, 1.55, 1.9), "roof_charcoal")                    # drum (rises out of the hip)
        lv3.box((cx, cy, 11.36), (1.75, 1.75, 0.14), "trim_white")
        for dx in (-0.62, 0.62):
            for dy in (-0.62, 0.62):
                lv3.box((cx + dx, cy + dy, 12.15), (0.18, 0.18, 1.45), "trim_white")
        lv3.box((cx, cy, 12.15), (1.12, 1.12, 1.42), "glass_dark")
        lv3.box((cx, cy, 12.95), (1.85, 1.85, 0.16), "trim_white")
        lv3.cone((cx, cy, 13.03), 1.62, 2.0, "roof_slate", sides=4, rot=45, under="trim_white")
        lv3.cyl((cx, cy, 14.85), 0.06, 0.9, "metal", sides=4)
        lv3.ico((cx, cy, 15.88), 0.2, "flower_yellow", sub=1)
        cl.box((cx, cy, 12.15), (1.17, 1.17, 1.38), "lit_warm")
        # ---- stage 3: resident on the porch beside the door
        K.resident(res, (DOORX + 0.85, 1.55, F), shirt="door_red", s=0.62)

    BUILD_FN = {
        "sb_wraparound": b_wraparound, "sb_turret_house": b_turret_house,
        "sb_stonegate_lodge": b_stonegate_lodge, "sb_lantern_estate": b_lantern_estate,
    }

    # -------------------------------------------------------------- materials + build + stats
    def set_emission(strength):
        for name in EMISSIVE:
            m = bpy.data.materials.get(name)
            if m and m.node_tree:
                for n in m.node_tree.nodes:
                    if n.type == "BSDF_PRINCIPLED" and "Emission Strength" in n.inputs:
                        n.inputs["Emission Strength"].default_value = strength

    def purge_orphans():
        for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights, bpy.data.actions):
            for d in list(coll):
                if d.users == 0:
                    coll.remove(d)

    MATS = {}

    def build():
        """fresh file; the shared palette (read only); every building into its own collection"""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        os.makedirs(EXPORT, exist_ok=True)
        MATS.clear()
        MATS.update(K.make_materials(K.get_palette_image(palette_path())))
        sc = bpy.context.scene
        sc.name = "hac_suburban_high"
        sc.render.fps = FPS
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            coll = bpy.data.collections.new(bid)
            sc.collection.children.link(coll)
            S = Parts(bid)
            BUILD_FN[bid](S)
            objs = []
            for b, meta in S.parts:
                if b.tris() == 0:
                    b.bm.free()
                    continue
                ob = b.finish(coll, MATS)
                ob["hac_role"] = meta["role"]
                ob["hac_group"] = meta["group"]
                ob["hac_anim"] = meta["animPart"] or ""
                ob["hac_star"] = meta["starStage"] or 0
                ob["hac_rest_loc"] = list(ob.location)
                objs.append((ob, meta))
            info[bid] = objs
        return sc, info

    def stats(info, verbose=True):
        return K.building_stats(info, BUILDINGS, tag="sbhigh", verbose=verbose)

    # -------------------------------------------------------------- render helpers
    LABEL_COLOUR = (0.13, 0.17, 0.25, 1.0)

    def flat_material(name, rgb, emit=False):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        if emit:
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (*rgb, 1.0)
            nt.links.new(em.outputs[0], out.inputs["Surface"])
        else:
            b = nt.nodes.new("ShaderNodeBsdfPrincipled")
            b.inputs["Base Color"].default_value = (*rgb, 1.0)
            b.inputs["Roughness"].default_value = 0.95
            nt.links.new(b.outputs[0], out.inputs["Surface"])
        return m

    def engine_id():
        items = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
        return "BLENDER_EEVEE" if "BLENDER_EEVEE" in items else "BLENDER_EEVEE_NEXT"

    def new_render_scene(name, res, dusk=False):
        old = bpy.data.scenes.get(name)
        if old:
            for ob in list(old.collection.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.scenes.remove(old)
        sc = bpy.data.scenes.new(name)
        sc.render.engine = engine_id()
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.resolution_percentage = 100
        sc.render.film_transparent = False
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.render.fps = FPS
        try:
            sc.eevee.taa_render_samples = 32
        except Exception:
            pass
        w = bpy.data.worlds.get(name + "_world") or bpy.data.worlds.new(name + "_world")
        w.use_nodes = True
        bg = w.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.16, 0.2, 0.42, 1.0) if dusk else (0.66, 0.80, 0.93, 1.0)
            bg.inputs["Strength"].default_value = 0.35 if dusk else 0.55
        sc.world = w
        coll = sc.collection
        me = bpy.data.meshes.new(name + "_floor")
        s = 300.0
        me.from_pydata([(-s, -s, -0.02), (s, -s, -0.02), (s, s, -0.02), (-s, s, -0.02)], [], [(0, 1, 2, 3)])
        me.materials.append(flat_material("hac_ground_dusk" if dusk else "hac_ground",
                                          (0.12, 0.22, 0.12) if dusk else (0.40, 0.64, 0.33)))
        coll.objects.link(bpy.data.objects.new(name + "_floor", me))
        sun = bpy.data.lights.new(name + "_sun", "SUN")
        sun.energy = 1.1 if dusk else 2.6
        sun.angle = math.radians(6)
        if dusk:
            sun.color = (1.0, 0.62, 0.42)
        so = bpy.data.objects.new(name + "_sun", sun)
        so.rotation_euler = (math.radians(74 if dusk else 48), 0.0, math.radians(125 if dusk else 145))
        coll.objects.link(so)
        fill = bpy.data.lights.new(name + "_fill", "SUN")
        fill.energy = 0.45 if dusk else 0.7
        fill.specular_factor = 0.0
        if dusk:
            fill.color = (0.55, 0.65, 1.0)
        try:
            fill.use_shadow = False
        except Exception:
            pass
        fo = bpy.data.objects.new(name + "_fill", fill)
        fo.rotation_euler = (math.radians(60), 0.0, math.radians(-110))
        coll.objects.link(fo)
        return sc

    def tile(sc, x, y, rz=0.0, dusk=False):
        me = bpy.data.meshes.new("tile")
        h = 3.95
        me.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(flat_material("hac_tile_dusk" if dusk else "hac_tile",
                                          (0.2, 0.33, 0.18) if dusk else (0.58, 0.80, 0.45)))
        ob = bpy.data.objects.new("tile", me)
        ob.location = (x, y, -0.005)
        ob.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(ob)

    def place_copy(sc, bid, x, y, rz, include=None):
        """linked duplicates of a building's objects at rest pose under an empty at (x, y) rotated rz"""
        emp = bpy.data.objects.new("inst_" + bid, None)
        emp.location = (x, y, 0)
        emp.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(emp)
        for ob in bpy.data.collections[bid].objects:
            if include and ob.get("hac_group") not in include:
                continue
            c = ob.copy()
            if c.animation_data:
                c.animation_data_clear()
            c.location = Vector(ob["hac_rest_loc"]) if "hac_rest_loc" in ob else ob.location.copy()
            c.rotation_euler = (0, 0, 0)
            c.scale = (1, 1, 1)
            c.parent = emp
            sc.collection.objects.link(c)
        return emp

    def label(sc, text, x, y, elev, size=0.75):
        lm = flat_material("hac_label", LABEL_COLOUR[:3], emit=True)
        cu = bpy.data.curves.new("label", "FONT")
        cu.body = text
        cu.align_x = "CENTER"
        cu.align_y = "TOP"
        cu.size = size
        ob = bpy.data.objects.new("label", cu)
        ob.data.materials.append(lm)
        ob.visible_shadow = False
        ob.location = (x, y, 2.1)
        ob.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
        sc.collection.objects.link(ob)

    def ortho_camera(sc, cx, zc, elev, scale, d=160.0):
        cam = bpy.data.cameras.new("cam")
        cam.type = "ORTHO"
        cam.ortho_scale = scale
        cam.clip_end = 1000
        co = bpy.data.objects.new("cam", cam)
        e = math.radians(elev)
        co.location = (cx, d * math.cos(e), zc + d * math.sin(e))
        co.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def persp_camera(sc, target, dist, elev, az, lens=50):
        cam = bpy.data.cameras.new("pcam")
        cam.lens = lens
        cam.clip_end = 1000
        co = bpy.data.objects.new("pcam", cam)
        e, a = math.radians(elev), math.radians(az)
        t = Vector(target)
        co.location = t + Vector((dist * math.cos(e) * math.sin(a), dist * math.cos(e) * math.cos(a), dist * math.sin(e)))
        d = (t - co.location).normalized()
        co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def do_render(sc, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        sc.render.filepath = path
        win = bpy.context.window
        prev = win.scene if win else None
        if win:
            win.scene = sc
        bpy.ops.render.render(write_still=True, scene=sc.name)
        if win and prev:
            win.scene = prev
        return path

    def _load_px(path):
        import numpy as np
        img = bpy.data.images.load(path, check_existing=False)
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        return px.reshape(h, w, 4)

    def _save_px(arr, dst):
        h, w = arr.shape[0], arr.shape[1]
        out = bpy.data.images.new("hac_tmp_out", w, h, alpha=False)
        out.pixels.foreach_set(arr.ravel())
        out.filepath_raw = dst
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)

    def greyscale_copy(src, dst):
        px = _load_px(src).copy()
        lum = 0.2126 * px[..., 0] + 0.7152 * px[..., 1] + 0.0722 * px[..., 2]
        px[..., 0] = px[..., 1] = px[..., 2] = lum
        _save_px(px, dst)

    def downscale_copy(src, dst, width):
        img = bpy.data.images.load(src, check_existing=False)
        w, h = img.size
        img.scale(width, max(1, int(round(h * width / w))))
        img.filepath_raw = dst
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    def stitch(paths, dst, horizontal=True):
        import numpy as np
        arrs = [_load_px(p) for p in paths]
        full = np.concatenate(arrs, axis=1) if horizontal else np.concatenate(list(reversed(arrs)), axis=0)
        _save_px(full, dst)
        for p in paths:
            os.remove(p)

    LINEUP_RZ = 32.0
    ELEV = 30.0

    def render_lineup(tag):
        sc = new_render_scene("render_lineup", (2600, 1300))
        xs = [0.0, 10.5, 21.0, 33.0]
        n = len(BUILDINGS)
        for i, (bid, name, fam, rar, sig, hmax) in enumerate(BUILDINGS):
            x = xs[n - 1 - i]          # camera looks from +Y: image right = world -X
            tile(sc, x, 0, LINEUP_RZ)
            place_copy(sc, bid, x, 0, LINEUP_RZ)
            label(sc, "%s\n%s" % (name, rar), x, 8.0, ELEV, 0.8)
        cx = (xs[0] + xs[-1]) / 2
        ortho_camera(sc, cx, 7.5, ELEV, 46.0)
        p = os.path.join(EVID, "art_high_%s.png" % tag)
        do_render(sc, p)
        greyscale_copy(p, os.path.join(EVID, "art_high_%s_grey.png" % tag))
        downscale_copy(os.path.join(EVID, "art_high_%s_grey.png" % tag), os.path.join(EVID, "art_high_%s_grey_400.png" % tag), 400)
        return p

    def render_beauty(bid):
        sc = new_render_scene("render_beauty", (1600, 1500), dusk=True)
        tile(sc, 0, 0, 0, dusk=True)
        place_copy(sc, bid, 0, 0, 0)
        set_emission(5.0)
        # warm interior glow: a few small point lights behind the porch / in the cupola
        for (x, y, z, e) in ((-1.05, 1.4, 2.6, 30.0), (2.4, 2.2, 2.4, 18.0), (-0.35, -1.55, 12.0, 25.0), (-1.9, 3.3, 2.2, 6.0),
                             (-0.2, 3.3, 2.2, 6.0)):
            L = bpy.data.lights.new("warm", "POINT")
            L.energy = e
            L.color = (1.0, 0.72, 0.38)
            L.shadow_soft_size = 0.4
            lo = bpy.data.objects.new("warm", L)
            lo.location = (x * SCALE(), y * SCALE(), z * SCALE())
            sc.collection.objects.link(lo)
        persp_camera(sc, (0, 0, 7.0 * SCALE()), 34.0 * SCALE(), 24.0, -30.0, lens=50)
        p = os.path.join(EVID, "art_high_beauty_%s.png" % bid)
        do_render(sc, p)
        set_emission(1.2)
        return p

    # ============================================================== signature motions
    EASE_TO_BL = {
        "linear": ("LINEAR", "AUTO"), "constant": ("CONSTANT", "AUTO"),
        "sine_in": ("SINE", "EASE_IN"), "sine_out": ("SINE", "EASE_OUT"), "sine_inout": ("SINE", "EASE_IN_OUT"),
        "quad_in": ("QUAD", "EASE_IN"), "quad_out": ("QUAD", "EASE_OUT"), "quad_inout": ("QUAD", "EASE_IN_OUT"),
        "cubic_out": ("CUBIC", "EASE_OUT"), "back_out": ("BACK", "EASE_OUT"),
    }
    BL_TO_EASE = {v: k for k, v in EASE_TO_BL.items()}


def key(t, pos, rot=(0, 0, 0), scale=(1, 1, 1), ease="sine_inout", fade=0.0):
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    return {"t": round(t, 4), "pos": [float(v) for v in pos], "rotDeg": [float(v) for v in rot],
            "scale": [float(v) for v in scale], "ease": ease, "fade": float(fade)}


def add(p, d):
    return [p[0] + d[0], p[1] + d[1], p[2] + d[2]]


ESTATE_NAMES = ["start", "level1", "level2", "level3", "crown", "settle", "end"]
ESTATE_LIGHTS = ("PorchLantern", "Windows1", "Windows2", "Windows3", "CupolaLight")


def motion_estate(P, s=1.0):
    """estate_lights: the estate rises one level at a time (small overshoot), the porch lantern warms first, then the
    windows level by level, and the cupola lantern lights last. P = rest pivots (Roblox axes); s = SCALE"""
    full = {}
    rise = {"Level1": (0.10, 0.55), "Level2": (0.80, 0.85), "Level3": (1.50, 0.85)}
    for n, (t, drop) in rise.items():
        p = P[n]
        low = add(p, (0, -drop * s, 0))
        full[n] = [
            key(0.0, low, scale=(0.96, 0.62, 0.96), ease="constant", fade=1.0),
            key(t, low, scale=(0.96, 0.62, 0.96), ease="linear", fade=1.0),
            key(t + 0.15, add(p, (0, -drop * 0.5 * s, 0)), scale=(0.97, 0.82, 0.97), ease="quad_out"),
            key(t + 0.38, add(p, (0, 0.2 * s, 0)), scale=(1.02, 1.05, 1.02), ease="sine_inout"),
            key(t + 0.52, add(p, (0, -0.04 * s, 0)), scale=(1.0, 0.985, 1.0), ease="sine_inout"),
            key(t + 0.62, p, ease="constant"),
        ]
    # lights: warm up (fade ramp >= 0.15 s, linear) after their level has landed
    for n, t in (("PorchLantern", 0.62), ("Windows1", 0.78), ("Windows2", 1.48), ("Windows3", 2.18)):
        p = P[n]
        full[n] = [key(0.0, p, ease="constant", fade=1.0), key(t, p, ease="linear", fade=1.0),
                   key(t + 0.22, p, ease="constant")]
    c = P["CupolaLight"]
    full["CupolaLight"] = [
        key(0.0, c, scale=0.55, ease="constant", fade=1.0),
        key(2.30, c, scale=0.55, ease="linear", fade=1.0),
        key(2.52, c, scale=1.1, ease="sine_inout"),
        key(2.72, c, ease="constant"),
    ]
    markers = {"start": 0.0, "level1": 0.10, "level2": 0.80, "level3": 1.50, "crown": 2.30, "settle": 2.75, "end": 3.0}
    red = {}
    for n, p in P.items():
        if n in ESTATE_LIGHTS:
            red[n] = [key(0.0, p, ease="constant", fade=1.0), key(0.15 if n != "CupolaLight" else 0.2, p, ease="linear", fade=1.0),
                      key(0.35 if n != "CupolaLight" else 0.42, p, ease="constant")]
        else:
            red[n] = [key(0.0, p, ease="linear", fade=0.6), key(0.3, p, ease="constant")]
    rmark = {"start": 0.0, "level1": 0.0, "level2": 0.0, "level3": 0.0, "crown": 0.2, "settle": 0.42, "end": 0.45}
    return list(ESTATE_NAMES), (full, markers), (red, rmark)


def ease_fn(name, u):
    if name == "linear":
        return u
    if name == "constant":
        return 0.0
    if name == "sine_in":
        return 1 - math.cos(u * math.pi / 2)
    if name == "sine_out":
        return math.sin(u * math.pi / 2)
    if name == "sine_inout":
        return -(math.cos(math.pi * u) - 1) / 2
    if name == "quad_in":
        return u * u
    if name == "quad_out":
        return 1 - (1 - u) * (1 - u)
    if name == "quad_inout":
        return 2 * u * u if u < 0.5 else 1 - (-2 * u + 2) ** 2 / 2
    if name == "cubic_out":
        return 1 - (1 - u) ** 3
    if name == "back_out":
        c1 = 1.70158
        return 1 + (c1 + 1) * (u - 1) ** 3 + c1 * (u - 1) ** 2
    raise ValueError(name)


def eval_track(keys, t, field, i):
    def g(k):
        return k[field] if field == "fade" else k[field][i]
    if t <= keys[0]["t"]:
        return g(keys[0])
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            u = (t - a["t"]) / (b["t"] - a["t"])
            return g(a) + (g(b) - g(a)) * ease_fn(a["ease"], u)
    return g(keys[-1])


if IN_BLENDER:

    def channelbag_fcurves(action):
        try:
            from bpy_extras import anim_utils
            if len(action.slots) > 0:
                cb = anim_utils.action_get_channelbag_for_slot(action, action.slots[0])
                if cb is not None:
                    return list(cb.fcurves)
        except Exception:
            pass
        return list(getattr(action, "fcurves", []))

    def author_action(ob, act_name, keys, markers):
        act = bpy.data.actions.new(act_name)
        act.use_fake_user = True
        if ob.animation_data is None:
            ob.animation_data_create()
        ob.animation_data.action = act
        for k in keys:
            f = k["t"] * FPS
            ob.location = rbx_to_bl_pos(k["pos"])
            ob.rotation_euler = rbx_to_bl_rot(k["rotDeg"])
            ob.scale = rbx_to_bl_scale(k["scale"])
            ob["fade"] = float(k["fade"])
            for path in ("location", "rotation_euler", "scale", '["fade"]'):
                ob.keyframe_insert(data_path=path, frame=f)
        fcs = channelbag_fcurves(act)
        assert fcs, act_name
        for fc in fcs:
            assert len(fc.keyframe_points) == len(keys), (act_name, fc.data_path, len(fc.keyframe_points), len(keys))
            for kp, k in zip(fc.keyframe_points, keys):
                interp, easing = EASE_TO_BL[k["ease"]]
                kp.interpolation = interp
                kp.easing = easing
                if interp == "BACK":
                    kp.back = 1.70158
            fc.update()
        for m, t in markers.items():
            pm = act.pose_markers.new(m)
            pm.frame = int(round(t * FPS))
        return act

    def anim_objects(bid):
        return {ob["hac_anim"]: ob for ob in bpy.data.collections[bid].objects if ob["hac_group"] == "Anim"}

    def build_motions():
        authored = {}
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            if not sig:
                continue
            objs = anim_objects(bid)
            P = {n: [round(v, 4) for v in bl_to_rbx_pos(ob["hac_rest_loc"])] for n, ob in objs.items()}
            names, full, red = motion_estate(P, SCALE())
            for vname, (tracks, markers) in (("full", full), ("reduced", red)):
                assert set(tracks) == set(objs), (bid, set(tracks) ^ set(objs))
                assert list(markers) == names, (bid, vname)
                for part, keys in tracks.items():
                    last = keys[-1]
                    assert last["fade"] == 0 and last["rotDeg"] == [0, 0, 0] and last["scale"] == [1, 1, 1] \
                        and all(abs(a - b) < 1e-6 for a, b in zip(last["pos"], P[part])), (bid, vname, part, "end != rest")
                    assert last["t"] <= markers["end"] + 1e-9, (bid, vname, part)
                    for a, b in zip(keys, keys[1:]):
                        assert b["t"] > a["t"], (bid, vname, part)
                        if b["fade"] < a["fade"]:      # every brightening ramps >= 0.15 s, never a constant step
                            assert a["ease"] != "constant" and b["t"] - a["t"] >= 0.15 - 1e-9, (bid, vname, part, a["t"])
                    author_action(objs[part], "%s.%s.%s" % (bid, vname, part), keys, markers)
            dur = full[1]["end"]
            assert 2.5 <= dur <= 3.5, (bid, dur)
            assert red[1]["end"] <= 0.5, (bid, red[1]["end"])
            authored[bid] = {"names": names, "pivots": P, "full": full, "reduced": red}
        return authored

    def assign_variant(bid, variant):
        for n, ob in anim_objects(bid).items():
            act = bpy.data.actions["%s.%s.%s" % (bid, variant, n)]
            ob.animation_data.action = act
            try:
                ob.animation_data.action_slot = act.slots[0]
            except Exception:
                pass

    def rest_pose(bid):
        for n, ob in anim_objects(bid).items():
            if ob.animation_data:
                ob.animation_data.action = None
            ob.location = Vector(ob["hac_rest_loc"])
            ob.rotation_euler = (0, 0, 0)
            ob.scale = (1, 1, 1)
            ob["fade"] = 0.0

    def export_motion(authored):
        out = {
            "version": 2,
            "schema": "hatch-motion v2 (art/export/hatch_motion_v2.json), keyed by building id",
            "source": "art/blender/hac_suburban_high_v1.blend (generator art/blender/hac_suburban_high_v1.py), "
                      "actions <id>.<variant>.<part>",
            "fps": FPS,
            "units": "studs",
            "axes": "Roblox: +X right, +Y up, -Z = the building front (Blender +Y). World turns the cloned model 180 "
                    "degrees about Y at placement; tracks are in the model's own space, so apply them before that turn.",
            "space": "relative to the building origin (bottom centre of the footprint); pos = the part pivot "
                     "(= the Anim part's PivotOffset at rest)",
            "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)) about the part pivot, each channel interpolated separately",
            "scale": "multiplier about the part pivot, Roblox axes (X, Y up, Z); 1 = authored size",
            "fade": "0 = shown as authored, 1 = hidden (LocalTransparencyModifier)",
            "ease": "easing of the segment that starts at this key",
            "rest": "every track ends exactly at the rest pose (pos = pivot, rot 0, scale 1, fade 0) = the finished building",
            "buildings": {},
        }
        worst = 0.0
        for bid, a in authored.items():
            meta = [b for b in BUILDINGS if b[0] == bid][0]
            objs = anim_objects(bid)
            B = {"signature": meta[4], "markerNames": a["names"], "focus": "CupolaLight", "pieces": {}, "variants": {}}
            for n, ob in sorted(objs.items()):
                B["pieces"][n] = {"pivot": a["pivots"][n], "object": ob.name, "mesh": ob.name + ".mesh",
                                  "emissive": bool(ob.get("hac_emissive", False)), "starStage": int(ob["hac_star"]) or None}
            for vname in ("full", "reduced"):
                tracks = {}
                markers = None
                for n in sorted(objs):
                    act = bpy.data.actions["%s.%s.%s" % (bid, vname, n)]
                    fcs = {(fc.data_path, fc.array_index): fc for fc in channelbag_fcurves(act)}
                    loc = [fcs[("location", i)] for i in range(3)]
                    rot = [fcs[("rotation_euler", i)] for i in range(3)]
                    scl = [fcs[("scale", i)] for i in range(3)]
                    fad = fcs[('["fade"]', 0)]
                    keys = []
                    for j in range(len(loc[0].keyframe_points)):
                        frame = loc[0].keyframe_points[j].co[0]
                        kp = loc[0].keyframe_points[j]
                        ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
                        for fc in loc + rot + scl + [fad]:
                            assert abs(fc.keyframe_points[j].co[0] - frame) < 1e-4
                            k2 = fc.keyframe_points[j]
                            assert BL_TO_EASE[(k2.interpolation, k2.easing)] == ease
                        keys.append({
                            "t": round(frame / FPS, 4),
                            "pos": [round(v, 4) + 0.0 for v in bl_to_rbx_pos([fc.keyframe_points[j].co[1] for fc in loc])],
                            "rotDeg": [round(v, 3) + 0.0 for v in bl_to_rbx_rot([fc.keyframe_points[j].co[1] for fc in rot])],
                            "scale": [round(v, 4) + 0.0 for v in bl_to_rbx_scale([fc.keyframe_points[j].co[1] for fc in scl])],
                            "fade": round(fad.keyframe_points[j].co[1], 4) + 0.0,
                            "ease": ease,
                        })
                    f = 0.0
                    while f <= keys[-1]["t"] * FPS + 10:
                        t = f / FPS
                        bl = [fc.evaluate(f) for fc in loc + rot + scl]
                        rp, rr, rs = bl_to_rbx_pos(bl[0:3]), bl_to_rbx_rot(bl[3:6]), bl_to_rbx_scale(bl[6:9])
                        for i in range(3):
                            worst = max(worst, abs(eval_track(keys, t, "pos", i) - rp[i]))
                            worst = max(worst, abs(eval_track(keys, t, "rotDeg", i) - rr[i]) / 100.0)
                            worst = max(worst, abs(eval_track(keys, t, "scale", i) - rs[i]))
                        worst = max(worst, abs(eval_track(keys, t, "fade", 0) - fad.evaluate(f)))
                        f += 0.5
                    last = keys[-1]
                    assert last["fade"] == 0 and last["scale"] == [1, 1, 1] and last["rotDeg"] == [0, 0, 0] \
                        and all(abs(x - y) < 1e-3 for x, y in zip(last["pos"], a["pivots"][n])), (bid, vname, n, "export end != rest")
                    tracks[n] = keys
                    mk = {pm.name: round(pm.frame / FPS, 4) for pm in act.pose_markers}
                    assert markers is None or mk == markers, (bid, vname, n)
                    markers = mk
                order = [markers[m] for m in a["names"]]
                assert order == sorted(order), (bid, vname, order)
                B["variants"][vname] = {"duration": markers["end"], "markers": {m: markers[m] for m in a["names"]},
                                        "tracks": tracks}
            out["buildings"][bid] = B
        assert worst < 2e-3, "motion export does not match Blender evaluation (worst %f)" % worst
        print("[sbhigh] signature_motion.json matches fcurve.evaluate (worst abs diff %.6f)" % worst)
        with open(os.path.join(EXPORT, "signature_motion.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(out, fh, indent=1)
            fh.write("\n")
        return out, worst

    # -------------------------------------------------------------- contact sheet
    def render_contact_sheet(bid, data):
        sig = [b for b in BUILDINGS if b[0] == bid][0][4]
        full = data["buildings"][bid]["variants"]["full"]
        m = full["markers"]
        times = [0.0, m["level1"] + 0.38, m["level2"] + 0.5, m["level3"] + 0.35, m["level3"] + 0.75, m["settle"]]
        assign_variant(bid, "full")
        objs = anim_objects(bid)
        coll = bpy.data.collections[bid]
        tiles = []
        for i, t in enumerate(times):
            sc = new_render_scene("render_sheet", (640, 760))
            sc.collection.children.link(coll)
            tile(sc, 0, 0, 0)
            for ob in coll.objects:
                ob.hide_render = ob["hac_group"] in ("stage2_extras", "stage3_resident")
            frame = int(round(t * FPS))
            sc.frame_set(frame)
            for n, ob in objs.items():
                act = ob.animation_data.action
                fad = [fc for fc in channelbag_fcurves(act) if fc.data_path == '["fade"]'][0].evaluate(frame)
                ob.hide_render = fad > 0.5
            persp_camera(sc, (0, 0, 7.5 * SCALE()), 46.0 * SCALE(), 30.0, -32.0, lens=85)
            p = os.path.join(EVID, "_tmp_sheet_%d.png" % i)
            do_render(sc, p)
            tiles.append(p)
            sc.collection.children.unlink(coll)
        for ob in coll.objects:
            ob.hide_render = False
        rest_pose(bid)
        dst = os.path.join(EVID, "art_high_signature_%s.png" % sig)
        stitch(tiles, dst)
        return dst, times

    # -------------------------------------------------------------- export
    def export_all(info, sc):
        """OBJ + FBX + build json through the kit (same format as the common / rare subsets)"""
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            if sig:
                rest_pose(bid)
        bpy.context.view_layer.update()
        return K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, "art/blender/hac_suburban_high_v1.py")


# ================================================================== converter (runs inside Blender and as plain Python)
def load_base():
    return K._load_rbx_tool()


def convert():
    """kit converter: .mesh v2.00 (36-byte vertices + UVs) + manifest_high.json, every file self-checked"""
    return K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="high")


def check():
    return K.check_manifest(EXPORT, MANIFEST)


# ================================================================== merged manifest over the three subsets (plain Python)
SUBSETS = [("common", "manifest_common.json"), ("rare", "manifest_rare.json"), ("high", "manifest_high.json")]
ORDER12 = ["sb_porch_bungalow", "sb_cape_cottage", "sb_maple_ranch", "sb_twin_gable",
           "sb_foursquare", "sb_stone_cottage", "sb_garden_colonial", "sb_dormer_house",
           "sb_wraparound", "sb_turret_house", "sb_stonegate_lodge", "sb_lantern_estate"]


def merge():
    """art/export/suburban_v1/manifest.json + studio/SuburbanManifest.luau from whichever subset manifests exist.
    Every mesh is re-checked on disk; mesh file names must be unique across subsets (they are flattened into one
    content folder content/HAC/suburban_v1/)."""
    base = load_base()
    merged = {"format": "hac-suburban-v1/1", "theme": "suburban", "generator": "merged by art/blender/hac_suburban_high_v1.py --merge",
              "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
              "copy": "flatten art/export/suburban_v1/{common,rare,high}/rbxmesh/*.mesh + art/export/suburban_v1/"
                      + PALETTE_FILE + " into <Studio content>/HAC/suburban_v1/",
              "subsets": {}, "palette": None, "buildings": {}}
    files, report = {}, []
    for sub, fname in SUBSETS:
        p = os.path.join(SUB, sub, fname)
        if not os.path.exists(p):
            merged["subsets"][sub] = {"present": False, "manifest": "%s/%s" % (sub, fname)}
            report.append("MISSING %s/%s" % (sub, fname))
            continue
        m = json.load(open(p, encoding="utf-8"))
        merged["subsets"][sub] = {"present": True, "manifest": "%s/%s" % (sub, fname), "generator": m.get("generator"),
                                  "buildings": sorted(m.get("buildings", {}))}
        pal = m.get("palette")
        if pal:
            sig = [(c["name"], c["hex"].upper(), c["column"]) for c in pal]
            if merged["palette"] is None:
                merged["palette"] = pal
                merged["_palsig"] = sig
            elif sig != merged["_palsig"]:
                report.append("PALETTE MISMATCH in %s (columns differ from the first subset)" % sub)
        tex = m.get("texture")
        if tex and tex != merged["texture"]:
            report.append("TEXTURE differs in %s: %s" % (sub, tex))
        for bid, b in m.get("buildings", {}).items():
            assert bid not in merged["buildings"], ("duplicate building", bid)
            b = dict(b)
            b["subset"] = sub
            tot = 0
            for oname, o in b.get("objects", {}).items():
                mp = os.path.join(SUB, sub, "rbxmesh", o["mesh"])
                assert o["mesh"] not in files, ("mesh name collides across subsets", o["mesh"], files.get(o["mesh"]))
                files[o["mesh"]] = sub
                if os.path.exists(mp):
                    info = base.check_mesh(mp)
                    assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (bid, oname, info)
                    tot += info["faces"]
                else:
                    report.append("mesh missing on disk: %s/rbxmesh/%s" % (sub, o["mesh"]))
            if tot:
                assert tot == b["tris"], (bid, tot, b["tris"])
            merged["buildings"][bid] = b
    merged.pop("_palsig", None)
    present = [b for b in ORDER12 if b in merged["buildings"]]
    merged["order"] = present
    merged["missing"] = [b for b in ORDER12 if b not in merged["buildings"]]
    merged["report"] = report
    merged["files"] = {"meshes": len(files), "texture": PALETTE_FILE}
    text = json.dumps(merged, indent=1)
    with open(os.path.join(SUB, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(merged, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_suburban_high_v1.py --merge from art/export/suburban_v1/manifest.json "
                 "(subsets common/rare/high). Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    print("[sbmerge] buildings %d/12 (%s); missing %s; meshes %d" % (len(present), ", ".join(present), merged["missing"], len(files)))
    for r in report:
        print("[sbmerge] " + r)
    return merged


# ================================================================== main
if IN_BLENDER:

    def tidy_and_save():
        win = bpy.context.window
        if win:
            win.scene = bpy.data.scenes["hac_suburban_high"]
        for s in list(bpy.data.scenes):
            if s.name != "hac_suburban_high":
                for ob in list(s.collection.objects):
                    bpy.data.objects.remove(ob, do_unlink=True)
                bpy.data.scenes.remove(s)
        for ob in list(bpy.data.objects):
            if ob.users == 0:
                bpy.data.objects.remove(ob)
        purge_orphans()
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            if sig and ("%s.full.%s" % (bid, next(iter(anim_objects(bid))))) in bpy.data.actions:
                assign_variant(bid, "full")
        sc = bpy.data.scenes["hac_suburban_high"]
        sc.frame_start, sc.frame_end = 0, int(3.0 * FPS)
        sc.frame_set(sc.frame_end)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    # ---------------------------------------------------------- 12-building line-up from the exported OBJs
    def import_subset_obj(sub, bid):
        p = os.path.join(SUB, sub, "obj", bid + ".obj")
        if not os.path.exists(p):
            return None
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=p, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0)
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new("L12_" + bid)
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
            o["hac_group"] = "Anim" if "_anim_" in o.name else "x"
            # the shared palette: re-point every material slot at this file's palette material of the same name
            for i, slot in enumerate(o.material_slots):
                nm = slot.material.name.split(".")[0] if slot.material else None
                if nm in MATS:
                    o.data.materials[i] = MATS[nm]
            o["hac_rest_loc"] = list(o.location)
        return coll

    def render_lineup12():
        sc_main, info = build()
        for bid in info:
            for ob, meta in info[bid]:
                ob["hac_rest_loc"] = list(ob.location)
        present, missing = [], []
        for bid in ORDER12:
            if bid in bpy.data.collections:
                present.append((bid, bpy.data.collections[bid]))
                continue
            got = None
            for sub in ("common", "rare"):
                c = import_subset_obj(sub, bid)
                if c:
                    got = c
                    break
            (present.append((bid, got)) if got else missing.append(bid))
        names = {}
        for sub, fname in SUBSETS:
            p = os.path.join(SUB, sub, fname)
            if os.path.exists(p):
                for bid, b in json.load(open(p, encoding="utf-8")).get("buildings", {}).items():
                    names[bid] = (b.get("name", bid), b.get("rarity", "?"))
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            names[bid] = (name, rar)
        sc = new_render_scene("render_lineup12", (4200, 1250))
        step = 9.2
        n = len(present)
        for i, (bid, coll) in enumerate(present):
            x = step * (n - 1 - i)
            tile(sc, x, 0, LINEUP_RZ)
            emp = bpy.data.objects.new("inst_" + bid, None)
            emp.location = (x, 0, 0)
            emp.rotation_euler = (0, 0, math.radians(LINEUP_RZ))
            sc.collection.objects.link(emp)
            for ob in coll.objects:
                if ob.type != "MESH":
                    continue
                c = ob.copy()
                c.animation_data_clear() if c.animation_data else None
                c.location = Vector(ob["hac_rest_loc"]) if "hac_rest_loc" in ob else ob.location.copy()
                if not bid.startswith("sb_") or bid not in [b[0] for b in BUILDINGS]:
                    c.location = ob.location.copy()
                    c.rotation_euler = ob.rotation_euler.copy()
                else:
                    c.rotation_euler = (0, 0, 0)
                    c.scale = (1, 1, 1)
                c.parent = emp
                sc.collection.objects.link(c)
            nm, rr = names.get(bid, (bid, "?"))
            label(sc, "%s\n%s" % (nm, rr), x, 7.6, ELEV, 0.62)
        cx = step * (n - 1) / 2
        ortho_camera(sc, cx, 7.0, ELEV, step * n + 2.0)
        p = os.path.join(EVID, "art_suburban_lineup_12.png")
        do_render(sc, p)
        greyscale_copy(p, os.path.join(EVID, "art_suburban_lineup_12_grey.png"))
        downscale_copy(os.path.join(EVID, "art_suburban_lineup_12_grey.png"), os.path.join(EVID, "art_suburban_lineup_12_grey_400.png"), 400)
        downscale_copy(p, os.path.join(EVID, "art_suburban_lineup_12_400.png"), 400)
        print("[sbhigh] lineup12 present %s missing %s" % ([b for b, _ in present], missing))
        return {"present": [b for b, _ in present], "missing": missing, "path": p}

    def main(mode):
        if mode == "lineup12":
            return {"ok": True, "lineup12": render_lineup12()}
        sc, info = build()
        for bid in info:
            for ob, meta in info[bid]:
                ob["hac_rest_loc"] = list(ob.location)
        st, ok = stats(info)
        result = {"stats": st, "ok": ok, "kitVersion": K.KIT_VERSION, "foot": K.FOOT}
        if mode == "lineup":
            result["lineup"] = render_lineup(globals().get("HAC_TAG") or "lineup")
            tidy_and_save()
            return result
        if mode == "close":
            result["close"] = K.render_closeups([b[0] for b in BUILDINGS], os.path.join(EVID, "art_high_closeups.png"),
                                                elev=30.0, az=-35.0, dist=34.0, res=(800, 900))
            return result
        if mode == "beauty":
            result["beauty"] = render_beauty("sb_lantern_estate")
            return result
        authored = build_motions()
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            if sig:
                rest_pose(bid)
        export_all(info, sc)
        result["manifest"] = list(convert()["buildings"])
        motion, worst = export_motion(authored)
        result["motionWorst"] = worst
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            if sig:
                rest_pose(bid)
        if mode in ("all", "render"):
            result["lineup"] = render_lineup("lineup_final")
            result["beauty"] = render_beauty("sb_lantern_estate")
            result["sheet"] = render_contact_sheet("sb_lantern_estate", motion)
        tidy_and_save()
        return result

    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    MODE = (_argv[0] if _argv else None) or os.environ.get("HAC_MODE") or "all"
    if len(_argv) > 1:
        HAC_TAG = _argv[1]
    if __name__ == "__main__":
        print("[sbhigh] kit hac_suburban_kit", K.KIT_VERSION, "FOOT", K.FOOT)
        RESULT = main(MODE)
        print("[sbhigh] RESULT", json.dumps({k: v for k, v in RESULT.items() if k != "stats"}, default=str))
        if not RESULT["ok"]:
            print("[sbhigh] WARNING: a building is over budget / envelope (see table above)")
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        elif "--merge" in sys.argv:
            merge()
        else:
            print(__doc__)
