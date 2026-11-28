"""Hatch a City - Art Deco set v2 (M14 Part 4, art batch BB; contract docs/M14_PART4_CONTRACT.md 5b, list
docs/m14/D2_new_buildings_list.md). Report: docs/m14/BB_building_art_cyberpunk_artdeco.md.

New buildings (ids FIXED by the lead; round 1 built the first one, round 2 the rest):
  ad_radiant_garden  Radiant Garden  Park (Green)  Rare   lawn plate; flower beds fan in a half sunburst from a
                                                          stepped gold obelisk (the height) towards the street; a teal
                                                          pergola arc behind; topiary planters, Deco lamps
  round 2 (worker BB2):
  ad_radio_corner    Radio Corner    Shop          Common  the shop IS a giant arched cabinet radio: wood body, chrome
                                                          rim, gold grille with bronze sunburst rays, two lit dials,
                                                          shop window + door in the lower front, teal kick base
  ad_palm_court      Palm Court      Park (Green)  Common  lawn quadrants, paved cross with chevrons, teal-and-gold
                                                          stepped planter, four potted palms (the height), four globe
                                                          lamps, one chrome bench
  ad_aviary          Aviary Garden   Park (Green)  Rare    gilded 8-rib birdcage dome on a teal base (the height),
                                                          three round birds on a perch, two palms, hedges

Pipeline: imports art/blender/hac_artdeco_v1.py READ-ONLY (it re-points the shared kit hac_suburban_kit.py to the
art deco palette and gives the deco helpers); neither file is edited. This file re-points the kit's export
globals to art/export/artdeco_v2/ (prefix rbxasset://HAC/artdeco_v2/). The palette is byte-identical to the v1
PNG (asserted), so the v2 manifest's `texture` points at the SHIPPED v1 palette and no shipped v1 file is written.
Same conventions as v1: front = Blender +Y (Roblox -Z), origin bottom centre, footprint <= 7.4, four parts (Base,
stage1_lights = deco_lit only, stage2_extras, stage3_resident), no Anim parts.

Run HEADLESS only (several workers share the machine):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_artdeco_v2.py -- <mode>
Modes: stats     build + stats only
       renders   build + stats + evidence renders (no export)
       all       build, export OBJ/FBX, convert .mesh v2.00 + self-check, manifest + studio/ArtdecoManifestV2.luau,
                 evidence renders
Plain Python 3:
  python art/blender/hac_artdeco_v2.py --check   re-read every v2 .mesh and re-assert budgets / parts / Luau sync
"""
import os, sys, json, math

sys.dont_write_bytecode = True          # never rewrite __pycache__ entries of the v1 scripts
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_artdeco_v1 as V1          # noqa: E402  read-only: palette + helpers + reference builders
K = V1.K

THEME = "artdeco"
EXPORT = os.path.join(PROJ, "art", "export", "artdeco_v2")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "BB")
SCRATCH = os.path.join(PROJ, "BB2_scratch")   # round 2 (round 1 used BB_scratch)
LUAU = os.path.join(PROJ, "studio", "ArtdecoManifestV2.luau")
BUILD_JSON = "artdeco_v2_build.json"
MANIFEST = "manifest.json"
MESH_PREFIX = "rbxasset://HAC/artdeco_v2/"
V1_PALETTE = os.path.join(PROJ, "art", "export", "artdeco_v1", V1.PALETTE_FILE)
TEXTURE = MESH_PREFIX + V1.PALETTE_FILE              # director ruling (round 2): the v2 set owns its palette
PALETTE_COPY = os.path.join(EXPORT, V1.PALETTE_FILE)   # = an unchanged byte copy of the shipped v1 palette
FORMAT = "hac-artdeco-v2/1"

K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.PALETTE_PATH = os.path.join(SCRATCH, "artdeco_v2_palette_check.png")   # written by the kit, compared to v1

NEW = [
    # id, name, family, rarity, signature, max height  (= D2 list, contract 5b)
    ("ad_radiant_garden", "Radiant Garden", "Green", "Rare", None, 11.0),
    # round 2 (worker BB2)
    ("ad_radio_corner", "Radio Corner", "Shop", "Common", None, 8.0),
    ("ad_palm_court", "Palm Court", "Green", "Common", None, 8.0),
    ("ad_aviary", "Aviary Garden", "Green", "Rare", None, 11.0),
]
R2_IDS = ["ad_radio_corner", "ad_palm_court", "ad_aviary"]
IDS = [b[0] for b in NEW]
BANDS = V1.BANDS
# comparison sheet: two of the same rarity, one house, one of the next rarity up (built by the v1 generator, read-only)
REFS = {
    "ad_radiant_garden": ["ad_cinema_palace", "ad_sunburst_bank", "ad_zigzag_apartments", "ad_stepped_tower"],
}
# round-2 theme sheet: the four new buildings beside three shipped ones (a Common Shop, a Common Home, a Rare Shop)
SHEET_REFS = ["ad_corner_diner", "ad_brass_flats", "ad_sunburst_bank"]
V1_SPEC = {b[0]: b for b in V1.ALL_BUILDINGS}
# theme averages measured from art/export/artdeco_v1/manifest.json (shipped meshes)
AVG = {"Common": (1252 + 1068) / 2.0, "Rare": (1248 + 1586 + 1118) / 3.0}
CEIL = {r: min(K.BUDGET[r], int(AVG[r] * 1.15)) for r in AVG}

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


if IN_BLENDER:
    rot_xyz, facade = K.rot_xyz, K.facade
    G = V1.G
    LIT = V1.LIT

    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1 (any direction), cross-section w (lateral) x h (same as the cyberpunk v1 helper)"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def deco_bench(b, x, y, rz, w=1.1):
        """teal slab bench with black legs and a low back, facing local +Y rotated by rz degrees"""
        R = rot_xyz(z=rz)
        P = lambda u, v, z: Vector((x, y, 0)) + R @ Vector((u, v, z))
        b.box(P(0, 0, G + 0.4), (w, 0.42, 0.1), "deco_teal", R)
        b.box(P(0, -0.19, G + 0.68), (w, 0.08, 0.42), "deco_teal_dark", R)
        for su in (-1, 1):
            b.box(P(su * (w / 2 - 0.12), 0, G + 0.18), (0.1, 0.36, 0.36), "deco_black", R)

    # ============================================================== Rare Park: Radiant Garden
    def b_radiant_garden(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn", edge="deco_paving", edge_w=0.22)
        OX, OY = 0.0, -0.75                      # obelisk centre (set back so the beds fan towards the street)
        # entrance path + round plaza
        base.bounds(-0.42, 0.42, 0.6, 3.45, G - 0.05, G + 0.025, "deco_paving")
        base.cyl((OX, OY, G - 0.05), 1.5, 0.08, "deco_paving", sides=12)
        # HALF SUNBURST of flower beds fanning from the obelisk to the street, lawn rays between them
        beds = ((14, 36, "flower_lilac"), (40, 62, "flower_yellow"), (66, 85, "flower_pink"),
                (95, 114, "flower_pink"), (118, 140, "flower_yellow"), (144, 166, "flower_lilac"))
        r1 = 1.75

        def r_out(a):
            ca, sa = abs(math.cos(math.radians(a))), math.sin(math.radians(a))
            return min(3.25 / max(ca, 1e-6), (3.25 - OY) / max(sa, 1e-6), 3.55)
        for a0, a1, col in beds:
            P = lambda a, r: (OX + r * math.cos(math.radians(a)), OY + r * math.sin(math.radians(a)))
            pts = [P(a0, r1), P(a0, r_out(a0)), P(a1, r_out(a1)), P(a1, r1)]
            base.prism(pts, G - 0.02, G + 0.1, "deco_cream")
            cx = sum(p[0] for p in pts) / 4
            cy = sum(p[1] for p in pts) / 4
            inner = [(cx + (px - cx) * 0.84, cy + (py - cy) * 0.84) for px, py in pts]
            base.prism(inner, G + 0.1, G + 0.24, col)
        # HERO: stepped gold obelisk (the height)
        def sq(h0, h1, s, mat):
            base.bounds(OX - s, OX + s, OY - s, OY + s, h0, h1, mat)
        sq(G, G + 0.28, 0.78, "deco_black")
        sq(G + 0.28, G + 0.55, 0.62, "deco_sand")
        sq(G + 0.55, G + 0.85, 0.5, "deco_cream")
        sq(G + 0.85, 4.3, 0.36, "deco_cream")
        sq(4.3, 4.45, 0.41, "deco_gold")
        sq(4.45, 6.5, 0.28, "deco_sand")
        sq(6.5, 6.62, 0.33, "deco_gold")
        sq(6.62, 7.85, 0.2, "deco_gold")
        lit.bounds(OX - 0.215, OX + 0.215, OY - 0.215, OY + 0.215, 7.2, 7.48, V1.LIT)        # glowing tip band
        sq(7.85, 7.97, 0.26, "deco_brass")
        base.cone((OX, OY, 7.97), 0.24, 1.05, "deco_gold", sides=4, rot=45)
        base.ico((OX, OY, 9.12), 0.14, "deco_gold", sub=1)
        for sgn in (-1, 1):                                                                # four gold buttress fins
            V1.fin(base, OX + sgn * 0.36, OY, G + 0.85, 2.1, sgn * 0.5, 0.1, "deco_gold")
            V1.fin(base, OX, OY + sgn * 0.36, G + 0.85, 2.1, sgn * 0.5, 0.1, "deco_gold", axis="y")
        # teal pergola arc behind the obelisk, gold caps, amber strip lights, climbing green
        RO, RI, ZT = 2.55, 1.9, G + 2.45
        angs = [205 + 26 * k for k in range(6)]
        P3 = lambda a, r, z: Vector((OX + r * math.cos(math.radians(a)), OY + r * math.sin(math.radians(a)), z))
        for k, a in enumerate(angs):
            p = P3(a, RO, 0)
            base.bounds(p.x - 0.11, p.x + 0.11, p.y - 0.11, p.y + 0.11, G, ZT, "deco_teal")
            beam(base, P3(a, RO + 0.2, ZT + 0.26), P3(a, RI - 0.1, ZT + 0.26), 0.12, 0.12, "deco_teal")
            base.cone(tuple(P3(a, RO, ZT + 0.32)), 0.15, 0.32, "deco_gold", sides=4, rot=45)
            if k not in (2, 3):                    # the two behind the obelisk are hidden: budget
                K.shrub(base, p.x, p.y, G, r=0.34, sub=1)
            if k < len(angs) - 1:
                b2 = angs[k + 1]
                beam(base, P3(a, RO, ZT + 0.1), P3(b2, RO, ZT + 0.1), 0.18, 0.2, "deco_teal_dark")
                beam(base, P3(a, RI, ZT + 0.38), P3(b2, RI, ZT + 0.38), 0.12, 0.12, "deco_teal_dark")
                beam(lit, P3(a, RO, ZT + 0.22), P3(b2, RO, ZT + 0.22), 0.08, 0.05, V1.LIT)   # on top: seen from above
        for a in (231, 309):
            p = P3(a, (RO + RI) / 2, ZT + 0.42)
            base.ico(tuple(p), 0.36, "hedge", sub=1, scale_=(1.3, 1.0, 0.6), under="leaf_dark")
        # hedges in the back corners, topiary planters in the front corners, two lamps at the path
        K.hedge(base, -3.35, -2.55, -3.35, -2.35, h=0.5)
        K.hedge(base, 2.55, 3.35, -3.35, -2.35, h=0.5)
        for sx in (-1, 1):
            V1.planter(base, sx * 3.0, 3.0, w=0.55, d=0.55, ph=1.0)
            V1.deco_lamp(base, lit, sx * 0.72, 1.15, G, h=1.5, s=0.9)
        # stage 2: benches under the pergola ends, urns at the entrance
        deco_bench(ex, OX - 1.95, OY - 0.35, -100)
        deco_bench(ex, OX + 1.95, OY - 0.35, 100)
        for sx in (-1, 1):
            ex.cyl((sx * 0.75, 3.05, G), 0.16, 0.42, "deco_sand", sides=6, r2=0.27)
            ex.cyl((sx * 0.75, 3.05, G + 0.42), 0.3, 0.07, "deco_gold", sides=6)
        # stage 3: gardener with a watering can, among the beds
        gx, gy = 1.15, 1.0
        V1.figure(res, (gx, gy, G), shirt="deco_teal_dark", hat="deco_sand", facing=0)
        res.bounds(gx - 0.5, gx - 0.25, gy - 0.12, gy + 0.08, G + 0.3, G + 0.55, "deco_teal")
        beam(res, (gx - 0.5, gy - 0.02, G + 0.45), (gx - 0.75, gy - 0.02, G + 0.62), 0.05, 0.05, "deco_teal")

    # ============================================================== ROUND 2 (worker BB2)
    def arch_prof(hw, z0, zs, n=8):
        """(x, z) outline: a rectangle from z0 to zs topped by a half circle of radius hw"""
        pts = [(-hw, z0), (hw, z0)]
        for k in range(n + 1):
            a = math.pi * k / n
            pts.append((hw * math.cos(a), zs + hw * math.sin(a)))
        return pts

    def palm(b, x, y, z, h, n=5, frond=1.2, pot=True, rot=0.0, pitch=28.0):
        """simple palm: (teal pot with a gold rim), tapered trunk, n flat drooping fronds"""
        if pot:
            b.cyl((x, y, z), 0.3, 0.42, "deco_teal", sides=6, r2=0.4)
            b.cyl((x, y, z + 0.42), 0.43, 0.07, "deco_gold", sides=6)
            z += 0.42
        b.cyl((x, y, z), 0.14, h, "deco_stone", sides=5, r2=0.09)
        top = Vector((x, y, z + h))
        for k in range(n):
            a = rot + 360.0 * k / n
            d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0))
            p = math.radians(pitch)
            c = top + d * (frond / 2 * math.cos(p)) - Vector((0, 0, frond / 2 * math.sin(p) - 0.05))
            b.box(c, (frond, 0.36, 0.05), ("hedge", "leaf_dark")[k % 2], rot_xyz(z=a) @ rot_xyz(y=pitch))
        return z + h

    # -------------------------------------------------------------- Common Shop: Radio Corner
    def b_radio_corner(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        YB, YF = -2.4, 0.9
        # teal kick base with a gold line, then the arched wooden cabinet with a chrome rim
        base.bounds(-2.85, 2.85, YB - 0.15, YF + 0.15, G, G + 0.5, "deco_teal")
        base.bounds(-2.9, 2.9, YB - 0.2, YF + 0.2, G + 0.5, G + 0.58, "deco_gold")
        base.prism_y(arch_prof(2.7, G + 0.58, 4.0), YB, YF, "porch_wood")
        base.prism_y(arch_prof(2.84, G + 0.58, 4.0), YF - 0.3, YF - 0.12, "deco_chrome")
        # gold grille arch with bronze sunburst rays
        base.prism_y(arch_prof(2.1, 3.35, 4.1, n=6), YF, YF + 0.08, "deco_gold")
        V1.sunburst(base, "front", YF + 0.08, (0, 0), 0.0, 3.42, 1.95, n=7, mats=("deco_bronze",), w0=0.0, w1=0.06,
                    hub="deco_bronze", gap=0.06)
        # dial band: two lit dials + a lit tuning strip
        base.bounds(-2.35, 2.35, YF, YF + 0.1, 2.5, 3.22, "deco_black")
        for x in (-1.5, 1.5):
            base.cyl((x, YF + 0.1, 2.86), 0.4, 0.08, "deco_chrome", sides=8, R=rot_xyz(x=-90), rot=22.5)
            lit.cyl((x, YF + 0.18, 2.86), 0.3, 0.04, LIT, sides=8, R=rot_xyz(x=-90), rot=22.5)
            base.box((x + 0.08, YF + 0.24, 2.92), (0.05, 0.03, 0.26), "deco_black", rot_xyz(y=-30))
        lit.bounds(-0.8, 0.8, YF + 0.1, YF + 0.14, 2.74, 2.98, LIT)
        # shop window + teal door with a porthole, short chrome brim
        base.bounds(-2.45, 0.55, YF, YF + 0.08, G + 0.75, 2.32, "deco_black")
        lit.bounds(-2.3, 0.4, YF + 0.08, YF + 0.11, G + 0.88, 2.19, LIT)
        for x in (-1.35, -0.4):
            base.bounds(x - 0.04, x + 0.04, YF + 0.1, YF + 0.15, G + 0.88, 2.19, "deco_chrome")
        base.bounds(0.85, 2.05, YF, YF + 0.08, G + 0.58, 2.38, "deco_chrome")
        base.bounds(0.98, 1.92, YF + 0.08, YF + 0.13, G + 0.58, 2.26, "deco_teal")
        V1.porthole(base, lit, "front", YF + 0.13, 1.45, 1.75, r=0.2)
        base.bounds(-2.55, 2.15, YF, YF + 0.55, 2.38, 2.46, "deco_chrome")
        # chrome speed lines on both sides, stepped gold crest on top
        for sx in (-1, 1):
            for z in (1.35, 1.7):
                base.bounds(sx * 2.7 - 0.05, sx * 2.7 + 0.05, YB + 0.3, YF - 0.3, z, z + 0.1, "deco_chrome")
        base.bounds(-0.45, 0.45, -0.95, -0.15, 6.55, 6.85, "deco_gold")
        base.bounds(-0.25, 0.25, -0.8, -0.3, 6.85, 7.1, "deco_gold")
        base.ico((0, -0.55, 7.3), 0.2, "deco_gold", sub=1)
        # stage 2: pavement speaker cabinet + a planter
        base_spk = (2.55, 2.5)
        sx_, sy_ = base_spk
        ex.bounds(sx_ - 0.4, sx_ + 0.4, sy_ - 0.3, sy_ + 0.25, G, G + 1.1, "porch_wood")
        ex.bounds(sx_ - 0.45, sx_ + 0.45, sy_ - 0.35, sy_ + 0.3, G + 1.1, G + 1.18, "deco_chrome")
        ex.cyl((sx_, sy_ + 0.25, G + 0.62), 0.3, 0.05, "deco_gold", sides=8, R=rot_xyz(x=-90), rot=22.5)
        ex.cyl((sx_, sy_ + 0.3, G + 0.62), 0.12, 0.04, "deco_bronze", sides=6, R=rot_xyz(x=-90))
        V1.planter(ex, -2.9, 2.85, w=0.6, d=0.6, ph=0.8)
        # stage 3: shopkeeper by the door
        V1.figure(res, (0.35, 2.0, G), shirt="deco_red", hat="deco_black")

    # -------------------------------------------------------------- Common Park: Palm Court
    def chrome_bench(b, x, y, rz, w=1.1):
        R = rot_xyz(z=rz)
        P = lambda u, v, z: Vector((x, y, 0)) + R @ Vector((u, v, z))
        b.box(P(0, 0, G + 0.4), (w, 0.42, 0.08), "deco_chrome", R)
        b.box(P(0, -0.19, G + 0.68), (w, 0.06, 0.36), "deco_chrome", R)
        for su in (-1, 1):
            b.box(P(su * (w / 2 - 0.12), 0, G + 0.18), (0.08, 0.36, 0.36), "deco_black", R)

    def b_palm_court(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn", edge="deco_paving", edge_w=0.22)
        # paved cross with gold / teal chevrons pointing at the centre; four lawn quadrants stay green
        base.bounds(-0.8, 0.8, -3.38, 3.38, G - 0.05, G + 0.025, "deco_paving")
        base.bounds(-3.38, 3.38, -0.8, 0.8, G - 0.05, G + 0.025, "deco_paving")
        zc = G + 0.045
        chev = [((0, 1.45), (0, 1), "deco_gold"), ((0, 2.2), (0, 1), "deco_teal"), ((0, 2.95), (0, 1), "deco_gold"),
                ((-1.5, 0), (-1, 0), "deco_gold"), ((1.5, 0), (1, 0), "deco_gold")]
        for (tx, ty), (dx, dy), m in chev:
            for s in (-1, 1):
                end = (tx + dx * 0.35 + dy * s * 0.55, ty + dy * 0.35 + dx * s * 0.55, zc)
                beam(base, (tx, ty, zc), end, 0.17, 0.05, m)
        # low teal-and-gold stepped planter in the middle
        base.cbox(0, 0, 2.0, 2.0, G, G + 0.35, "deco_teal", c=0.3)
        base.cbox(0, 0, 2.1, 2.1, G + 0.35, G + 0.42, "deco_gold", c=0.32)
        base.cbox(0, 0, 1.4, 1.4, G + 0.42, G + 0.75, "deco_teal", c=0.2)
        base.cbox(0, 0, 1.26, 1.26, G + 0.75, G + 0.82, "hedge", c=0.18)
        K.shrub(base, 0, 0, G + 0.82, r=0.48, sub=1)
        base.ico((0.4, 0.35, G + 1.0), 0.16, "flower_pink", sub=1)
        # four potted palms (the height)
        for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
            palm(base, sx * 2.2, sy * 2.2, G, 4.75, rot=18 + 25 * k)
        # one chrome bench at the end of the left arm, facing the planter
        chrome_bench(base, -2.55, 0.0, -90)
        # lights: four gold globe lamps around the planter
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = sx * 1.3, sy * 1.3
                base.cyl((x, y, G), 0.07, 1.5, "deco_black", sides=4, rot=45)
                lit.ico((x, y, G + 1.76), 0.2, LIT, sub=1)
                base.cone((x, y, G + 1.92), 0.12, 0.22, "deco_gold", sides=4, rot=45)
        # stage 2: urns at the entrance
        for sx in (-1, 1):
            ex.cyl((sx * 1.05, 3.1, G), 0.16, 0.42, "deco_sand", sides=6, r2=0.27)
            ex.cyl((sx * 1.05, 3.1, G + 0.42), 0.3, 0.07, "deco_gold", sides=6)
            K.shrub(ex, sx * 1.05, 3.1, G + 0.45, r=0.22, sub=1)
        # stage 3: visitor reading on the front path
        vp = Vector((0.35, 2.05, G))
        V1.figure(res, tuple(vp), shirt="deco_mint", hat="deco_sand")
        res.box(tuple(vp + Vector((0.0, 0.28, 0.62))), (0.34, 0.06, 0.26), "deco_red", rot_xyz(x=-30))

    # -------------------------------------------------------------- Rare Park: Aviary Garden
    def bird(b, x, y, z, col, face=0.0):
        R = rot_xyz(z=face)
        P = lambda u, v, w: Vector((x, y, z)) + R @ Vector((u, v, w))
        b.ico(P(0, 0, 0.22), 0.24, col, sub=1, scale_=(0.9, 1.15, 0.95))
        b.ico(P(0, 0.2, 0.46), 0.16, col, sub=1)
        b.cone(P(0, 0.34, 0.45), 0.06, 0.16, "deco_gold", sides=4, R=R @ rot_xyz(x=-90))

    def b_aviary(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn", edge="deco_paving", edge_w=0.22)
        CX, CY = 0.0, -0.75
        base.bounds(-0.45, 0.45, 1.3, 3.38, G - 0.05, G + 0.025, "deco_paving")
        # teal base with a gold rim and a lawn floor
        base.cyl((CX, CY, G), 2.35, 0.45, "deco_teal", sides=10)
        base.cyl((CX, CY, G + 0.45), 2.42, 0.08, "deco_gold", sides=10)
        ZB = G + 0.53
        base.cyl((CX, CY, ZB), 2.2, 0.04, "lawn", sides=10)
        # HERO: gilded birdcage dome, 8 ribs (straight + 3 dome segments), a band ring, gold finial (the height)
        R0, ZS, VR = 2.1, 5.0, 2.9
        prof = [(R0, ZB), (R0, ZS)] + [(R0 * math.cos(math.radians(a)), ZS + VR * math.sin(math.radians(a)))
                                        for a in (30, 60, 90)]
        for k in range(8):
            a = math.radians(22.5 + 45 * k)
            d = (math.cos(a), math.sin(a))
            P = lambda r, z: (CX + r * d[0], CY + r * d[1], z)
            for i in range(len(prof) - 1):
                beam(base, P(*prof[i]), P(*prof[i + 1]), 0.11, 0.11, "deco_gold")
            beam(lit, P(R0 + 0.07, ZB + 0.35), P(R0 + 0.07, ZS - 0.25), 0.07, 0.07, LIT)       # glowing rib strips
            a2 = math.radians(22.5 + 45 * (k + 1))
            beam(base, P(R0, ZS), (CX + R0 * math.cos(a2), CY + R0 * math.sin(a2), ZS), 0.12, 0.12, "deco_gold")
        ZA = ZS + VR
        base.cyl((CX, CY, ZA - 0.05), 0.24, 0.16, "deco_gold", sides=6)
        base.ico((CX, CY, ZA + 0.32), 0.2, "deco_gold", sub=1)
        base.cone((CX, CY, ZA + 0.45), 0.08, 0.6, "deco_gold", sides=4, rot=45)
        # perch tree inside with three round birds
        PX, PY = CX + 0.25, CY - 0.2
        base.cyl((PX, PY, ZB), 0.08, 3.0, "wood_dark", sides=5, r2=0.06)
        beam(base, (PX - 1.25, PY, 2.4), (PX + 0.95, PY, 2.4), 0.08, 0.08, "wood_dark")
        beam(base, (PX - 0.7, PY, 3.45), (PX + 0.8, PY, 3.45), 0.08, 0.08, "wood_dark")
        bird(base, PX - 0.75, PY, 2.44, "flower_yellow", face=15)
        bird(base, PX + 0.6, PY, 2.44, "deco_red", face=-20)
        bird(base, PX + 0.05, PY, 3.49, "deco_mint", face=5)
        # two simple palms at the front corners, hedges at the back corners and along the path
        for sx in (-1, 1):
            palm(base, sx * 2.6, 2.3, G, 3.2, frond=1.0, pot=False, rot=10 * sx)
        K.hedge(base, -3.35, -2.5, -3.35, -2.3, h=0.6)
        K.hedge(base, 2.5, 3.35, -3.35, -2.3, h=0.6)
        K.hedge(base, -1.55, -0.6, 2.25, 2.7, h=0.45)
        K.hedge(base, 0.6, 1.55, 2.25, 2.7, h=0.45)
        # stage 2: bird feeder + bench facing the cage
        FX, FY = 1.9, 1.55
        ex.cyl((FX, FY, G), 0.05, 1.2, "deco_black", sides=4, rot=45)
        ex.bounds(FX - 0.28, FX + 0.28, FY - 0.28, FY + 0.28, G + 1.2, G + 1.28, "deco_brass")
        ex.cone((FX, FY, G + 1.5), 0.36, 0.3, "deco_teal", sides=4, rot=45)
        for sx in (-1, 1):
            ex.cyl((FX + sx * 0.2, FY, G + 1.28), 0.03, 0.24, "deco_black", sides=4)
        deco_bench(ex, -1.95, 1.6, 180)
        # stage 3: keeper with a seed bag
        kp = Vector((0.95, 1.85, G))
        V1.figure(res, tuple(kp), shirt="deco_teal_dark", hat="deco_sand")
        res.bounds(kp.x - 0.38, kp.x - 0.18, kp.y - 0.08, kp.y + 0.12, G + 0.3, G + 0.6, "deco_sand")

    BUILD_FN = dict(V1.BUILD_FN)
    BUILD_FN.update({"ad_radiant_garden": b_radiant_garden, "ad_radio_corner": b_radio_corner,
                     "ad_palm_court": b_palm_court, "ad_aviary": b_aviary})

    # -------------------------------------------------------------- build / stats
    def build():
        refs = []
        for bid in IDS:
            for r in list(REFS.get(bid, ())) + SHEET_REFS:
                if r not in refs:
                    refs.append(r)
        specs = [V1_SPEC[r] for r in refs] + NEW
        return K.build_buildings("hac_artdeco_v2", specs, BUILD_FN, palette_path=K.PALETTE_PATH)

    def stats(info):
        st, ok = K.building_stats(info, NEW, tag=THEME, verbose=True)
        for bid, name, fam, rar, sig, hmax in NEW:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            st[bid]["ceiling"] = CEIL[rar]
            st[bid]["avg"] = round(AVG[rar])
            under = st[bid]["tris"] <= CEIL[rar]
            print("[artdeco v2] %-18s %-7s tris %4d (ceiling %d, theme avg %d) height %5.2f band %s foot %s "
                  "%s" % (bid, rar, st[bid]["tris"], CEIL[rar], AVG[rar], h, BANDS[rar],
                                      st[bid]["footprint"],
                                      "OK" if st[bid]["ok"] and under and st[bid]["inBand"] else "FAIL"))
            ok = ok and st[bid]["inBand"] and under
        return st, ok

    # -------------------------------------------------------------- renders (snowy ground, one-cell outline)
    ELEV, AZ = 36.0, -32.0
    SNOW_RGB = (0.78, 0.82, 0.88)
    CELL_RGB = (0.66, 0.71, 0.80)
    LINE_RGB = (0.09, 0.12, 0.22)

    def _box_obj(sc, name, boxes, mat, loc=(0, 0, 0), rz=0.0):
        bm = bmesh.new()
        for c, s in boxes:
            bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(Vector(c)) @ Matrix.Diagonal((*s, 1.0)))
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        ob.location = loc
        ob.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(ob)
        return ob

    def snow_scene(name, res, night=False):
        sc = K.new_render_scene(name, res, night=night)
        fl = [o for o in sc.collection.objects if o.name.startswith(name + "_floor")][0]
        fl.data.materials[0] = K.flat_material("bb_snow", SNOW_RGB)
        return sc

    def cell(sc, x, y, rz=0.0):
        """the 8-stud plot cell (slightly bluer snow) with a dark one-cell outline"""
        _box_obj(sc, "bb_cell", [((0, 0, -0.006), (7.96, 7.96, 0.008))], K.flat_material("bb_cell", CELL_RGB),
                 (x, y, 0), rz)
        L = K.flat_material("bb_line", LINE_RGB)
        _box_obj(sc, "bb_outline", [((0, 4.0, 0.0), (8.12, 0.12, 0.03)), ((0, -4.0, 0.0), (8.12, 0.12, 0.03)),
                                    ((4.0, 0, 0.0), (0.12, 8.12, 0.03)), ((-4.0, 0, 0.0), (0.12, 8.12, 0.03))],
                 L, (x, y, 0), rz)

    def stitch(paths, out_path):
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
        out = bpy.data.images.new("bb_stitch", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = out_path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return out_path

    def stage_views(bid, path, res=(1000, 1000)):
        """three panels, left to right: star stage 1 (Base + lights, day), star stage 3 (all parts, day),
        night (all parts, lights glowing). Same fixed camera for every building, so sizes compare."""
        tmp = []
        for k, (inc, night) in enumerate(((("Base", "stage1_lights"), False), (None, False), (None, True))):
            sc = snow_scene("bb_stage", res, night=night)
            cell(sc, 0, 0)
            K.place_copy(sc, bid, 0, 0, 0, set(inc) if inc else None)
            K.persp_camera(sc, (0, 0, 3.6), 25.0, ELEV, AZ, lens=50)
            p = os.path.splitext(path)[0] + "_tmp%d.png" % k
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tmp.append(p)
        return stitch(tmp, path)

    def sheet(path, entries, silhouette=False, spacing=9.6, rz=32.0, elev=26.0, zc=6.4, res=(2700, 1450), night=False):
        """ortho line-up on snow, one cell each, same scale (the v1 line-up camera); entries left to right"""
        n = len(entries)
        if silhouette:
            sc = bpy.data.scenes.new("bb_sil")
            engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
            sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
            sc.render.resolution_x, sc.render.resolution_y = res
            sc.render.resolution_percentage = 100
            sc.render.image_settings.file_format = "PNG"
            sc.render.image_settings.color_mode = "RGB"
            sc.view_settings.view_transform = "Standard"
            w = bpy.data.worlds.new("bb_sil_world")
            w.use_nodes = True
            w.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
            sc.world = w
            sc.view_layers[0].material_override = K.flat_material("hac_sil", (0.08, 0.1, 0.14), emit=True)
        else:
            sc = snow_scene("bb_sheet", res, night=night)
        xs = [i * spacing for i in range(n)]
        for i, (bid, text) in enumerate(entries):
            x = xs[n - 1 - i]
            if not silhouette:
                cell(sc, x, 0, rz)
                K.label(sc, text, x, 9.4, elev, 0.7, z=1.7)
            K.place_copy(sc, bid, x, 0, rz)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, zc, elev, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def label_of(bid):
        b = V1_SPEC.get(bid) or [x for x in NEW if x[0] == bid][0]
        cls = {"Green": "Park"}.get(b[2], b[2])
        return "%s%s\n%s %s" % ("NEW " if bid in IDS else "", b[1], b[3], cls)

    def stitch_v(paths, out_path):
        """stack images top to bottom (paths[0] on top); Blender pixel rows run bottom-up"""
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
        out = bpy.data.images.new("bb_stitch_v", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = out_path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return out_path

    def renders():
        """ROUND 2 evidence only (the round-1 evidence files are left as they are): one strip per round-2 building
        (star 1, star 3, night) and one theme sheet (all four new buildings + three shipped ones, day row over a
        night row)"""
        os.makedirs(EVID, exist_ok=True)
        out = {}
        for bid in R2_IDS:
            out[bid + "_stages"] = stage_views(bid, os.path.join(EVID, "BB_r2_%s_stages.png" % bid))
        ent = [(b, label_of(b)) for b in IDS + SHEET_REFS]
        kw = dict(res=(3780, 1300), zc=4.6)
        day = sheet(os.path.join(EVID, "BB_r2_tmp_artdeco_day.png"), ent, **kw)
        night = sheet(os.path.join(EVID, "BB_r2_tmp_artdeco_night.png"), ent, night=True, **kw)
        out["sheet"] = stitch_v([day, night], os.path.join(EVID, "BB_r2_sheet_artdeco.png"))
        return out

    def renders_r1():
        os.makedirs(EVID, exist_ok=True)
        out = {}
        for bid in IDS[:1]:
            out[bid + "_stages"] = stage_views(bid, os.path.join(EVID, "BB_%s_stages.png" % bid))
            ent = [(b, label_of(b)) for b in [bid] + REFS[bid]]
            out[bid + "_sheet"] = sheet(os.path.join(EVID, "BB_sheet_artdeco_%s.png" % bid), ent)
            sheet(os.path.join(EVID, "BB_sheet_artdeco_%s_silhouette.png" % bid), ent, silhouette=True)
        return out

    def main(mode):
        sc, info = build()
        st, ok = stats(info)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "ok", "inBand",
                                                                 "objects", "ceiling", "avg")} for b in IDS}}
        assert open(K.PALETTE_PATH, "rb").read() == open(V1_PALETTE, "rb").read(), "palette differs from v1"
        if mode == "stats":
            return result
        if mode == "renders":
            result["renders"] = renders()
            return result
        if mode == "strips":     # quick look: round-2 strips only
            result["renders"] = {b: stage_views(b, os.path.join(EVID, "BB_r2_%s_stages.png" % b)) for b in R2_IDS}
            return result
        assert ok, "a building is over budget / ceiling / envelope / band"
        K.export_set(sc, NEW, info, EXPORT, BUILD_JSON, "art/blender/hac_artdeco_v2.py")
        convert()
        result["renders"] = renders()
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def convert():
    import shutil
    if not (os.path.exists(PALETTE_COPY) and open(PALETTE_COPY, "rb").read() == open(V1_PALETTE, "rb").read()):
        shutil.copyfile(V1_PALETTE, PALETTE_COPY)
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note=THEME)
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = THEME
    m["generator"] = m["generator"].replace(
        "art/blender/hac_suburban_kit.py",
        "art/blender/hac_artdeco_v1.py + art/blender/hac_suburban_kit.py (both read-only, re-pointed)")
    m["texture"] = TEXTURE
    m["copy"] = ("art/export/artdeco_v2/rbxmesh/*.mesh and art/export/artdeco_v2/" + V1.PALETTE_FILE + " into <Studio content>/HAC/artdeco_v2/ "
                 "(one flat folder); the palette is an unchanged copy of the shipped v1 palette")
    m["order"] = IDS
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = THEME
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(m, indent=1) + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_artdeco_v2.py (mode all) from art/export/artdeco_v2/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and m["theme"] == THEME and set(m["buildings"]) == set(IDS), "manifest ids"
    assert m["texture"] == TEXTURE and os.path.exists(V1_PALETTE)
    assert open(PALETTE_COPY, "rb").read() == open(V1_PALETTE, "rb").read(), "v2 palette copy differs from v1"
    for bid, name, fam, rar, sig, hmax in NEW:
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig and b["name"] == name, bid
        assert b["tris"] <= CEIL[rar], (bid, "over the 15 % ceiling", b["tris"], CEIL[rar])
        blo, bhi = BANDS[rar]
        assert blo - 1e-3 <= hi[1] <= bhi + 1e-3 and hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height", hi[1])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert sorted(o["group"] for o in b["objects"].values()) == sorted(
            ["Base", "stage1_lights", "stage2_extras", "stage3_resident"]), (bid, "parts")
        assert all(o["colours"] == [V1.LIT] for o in b["objects"].values() if o["group"] == "stage1_lights"), bid
        print("  %-18s %-7s tris %4d (ceiling %d, avg %d) height %5.2f band %s" % (
            bid, rar, b["tris"], CEIL[rar], AVG[rar], hi[1], BANDS[rar]))
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == m, "Luau manifest out of sync"
    print("[artdeco v2] check OK: %d meshes, manifest + Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "all")
        print("[artdeco v2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
