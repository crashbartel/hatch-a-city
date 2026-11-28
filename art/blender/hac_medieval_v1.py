"""Hatch a City - Medieval Fantasy v1 (shop egg #6, theme `medieval`, 10 mv_* buildings incl. 1 Celestial).
Contract: docs/FREEBUILD_PASS.md sections 0, 1, 4. Notes: docs/ART_MEDIEVAL.md.

  mv_timber_cottage    Common     (phase 2)
  mv_cobble_bakery     Common     (phase 2)
  mv_blacksmith_forge  Rare       (phase 2)
  mv_market_hall       Rare       (phase 2)
  mv_mill_house        Rare       (phase 2)
  mv_guild_tower       Legendary  PHASE 1: timber-framed guild hall (stone_buff ground floor, jettied plaster upper floor,
                                  terracotta gable, slate corner turret) + tall stone_buff tower with a green copper
                                  pyramid roof, lucarne, gold finial, two red guild banners, warm windows
  mv_stone_keep        Legendary  (phase 2)
  mv_wizard_spire      Mythic     (phase 2)
  mv_gatehouse_castle  Mythic     (phase 2)
  mv_skyhold_castle    Celestial  (phase 2)

Grounded stone-and-timber storybook-castle architecture (reference photo style only: warm stone_buff walls, slate cones,
terracotta roofs, a few green copper caps). Not the retired Storybook set (no mushrooms / teapots / boots).

Same pipeline as the Seaside set (art/blender/hac_seaside_v1.py): the SHARED kit art/blender/hac_suburban_kit.py is
imported READ-ONLY and only re-pointed at runtime: palette = the 39 suburban columns + medieval columns appended, written
as art/export/medieval_v1/hac_medieval_palette.png; mesh prefix rbxasset://HAC/medieval_v1/.
Front = Blender +Y (Roblox -Z), origin bottom centre, design studs at FOOT 7.4, footprint <= 7.4. Four parts per
building (Base, stage1_lights, stage2_extras, stage3_resident), NO Anim parts.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_medieval_v1.py -- <mode> [tag]
Modes: phase1 [tag]   build + stats + export/convert/manifest + phase-1 renders (alone + next to sb_foursquare)
       lineup [tag]   build + stats + line-up renders (colour, grey, silhouette, 0 stars)
       all            build, export OBJ/FBX, convert .mesh v2.00, manifest + studio/MedievalManifest.luau, renders, .blend
Plain Python 3:
  python art/blender/hac_medieval_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs
"""
import os, sys, json, math, random

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "medieval_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "freebuild")
BLEND = os.path.join(HERE, "hac_medieval_v1.blend")
LUAU = os.path.join(PROJ, "studio", "MedievalManifest.luau")
BUILD_JSON = "medieval_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_medieval_palette.png"
MESH_PREFIX = "rbxasset://HAC/medieval_v1/"
FORMAT = "hac-medieval-v1/1"

# ------------------------------------------------------------------ palette: suburban columns 0..38 + medieval 39..
MEDIEVAL_COLOURS = [
    ("stone_buff",       "C4B9A6", False),   # grey-buff castle / cobble stone walls (lead ruling: cooler than rose)
    ("stone_buff_dark",  "9A8E7C", False),   # second stone value: blocks, quoins, plinths
    ("stone_buff_light", "E2D9C8", False),   # window surrounds, belt courses, corbel bands
    ("plaster",          "F4E5C8", False),   # timber-frame infill
    ("timber",           "5E3D2B", False),   # half-timber beams
    ("terracotta",       "CF6B45", False),   # tile roofs
    ("terracotta_dark",  "A44F34", False),
    ("slate",            "4E586C", False),   # castle cones (darker / greyer than the suburban roof_slate)
    ("slate_dark",       "393F4E", False),
    ("copper",           "63B49B", False),   # green copper caps
    ("copper_dark",      "3F8C77", False),
    ("banner_red",       "C9433F", False),
    ("banner_blue",      "3F63AD", False),
    ("gold",             "F2B83C", False),
    ("cobble",           "C2B8AA", False),   # cobbled courts
    ("cobble_dark",      "9A9083", False),
    ("iron",             "3D3B3D", False),   # straps, brackets, lantern frames
    ("stone_grey",       "A2A7AE", False),   # cool blue-grey keep stone
    ("stone_grey_dark",  "7B8089", False),
    ("produce_green",    "8CC152", False),   # produce, cabbages
    ("rock",             "9A8D7D", False),   # Skyhold rock base
    ("rock_dark",        "73685C", False),
    ("water",            "6FBCE0", False),   # mill stream
    ("star_blue",        "3C50A8", False),   # wizard / skyhold spires
    ("star_blue_dark",   "2C3B7E", False),
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + MEDIEVAL_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.HEIGHT_LIMIT = dict(K.HEIGHT_LIMIT, Celestial=27.0)
K.BUDGET = dict(K.BUDGET, Celestial=4200)

ALL_BUILDINGS = [
    # id, name, family, rarity, signature, max height: names + families = src/shared/Buildings.luau (worker 09)
    ("mv_timber_cottage", "Timber Cottage", "Home", "Common", None, 8.0),
    ("mv_cobble_bakery", "Cobblestone Bakery", "Shop", "Common", None, 8.0),
    ("mv_blacksmith_forge", "Blacksmith Forge", "Shop", "Rare", None, 11.0),
    ("mv_market_hall", "Old Market Hall", "Shop", "Rare", None, 11.0),
    ("mv_mill_house", "Waterwheel Mill", "Green", "Rare", None, 11.0),
    ("mv_guild_tower", "Guild Tower", "Home", "Legendary", None, 15.0),
    ("mv_stone_keep", "Stone Keep", "Home", "Legendary", None, 15.0),
    ("mv_wizard_spire", "Wizard Spire", "Home", "Mythic", "medieval_mythic", 19.0),
    ("mv_gatehouse_castle", "Gatehouse Castle", "Home", "Mythic", "medieval_mythic", 19.0),
    ("mv_skyhold_castle", "Skyhold Castle", "Home", "Celestial", "medieval_celestial", 27.0),
]
BANDS = {"Common": (5.0, 8.0), "Rare": (8.5, 10.0), "Legendary": (12.0, 14.5), "Mythic": (17.0, 18.5),
         "Celestial": (21.0, 26.0)}

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

PHASE1_IDS = ["mv_guild_tower"]


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz, facade = K.rot_xyz, K.facade
    G = 0.2   # lot top
    SWAP = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # (x, y, z) -> (u, w, v)

    # -------------------------------------------------------------- local helpers (medieval pieces)
    def fprism(b, side, dist, C, poly, w0, w1, mat):
        """convex polygon drawn in facade (u, v) coordinates, extruded outward from w0 to w1"""
        R, at = facade(side, dist, C)
        M = Matrix.Translation(at(0, 0, 0)) @ R.to_4x4() @ SWAP
        return b.prism(poly, w0, w1, mat, M)

    def arch_poly(u, v0, w, h, n=6):
        """round-headed opening: bottom at v0, total height h, width w (semicircle head of radius w/2)"""
        r = w / 2
        vs = v0 + h - r
        pts = [(u - r, v0), (u + r, v0)]
        for i in range(n + 1):
            a = math.pi * i / n
            pts.append((u + r * math.cos(a), vs + r * math.sin(a)))
        # (u + r, vs) duplicates the arc start; drop exact duplicates
        out = []
        for p in pts:
            if not out or (abs(out[-1][0] - p[0]) > 1e-6 or abs(out[-1][1] - p[1]) > 1e-6):
                out.append(p)
        return out

    def arch_window(b, lit, side, dist, u, v, w, h, C=(0, 0), frame="stone_buff_light", glass="glass_dark", bar="timber",
                    n=3):
        """round-headed window centred at (u, v): stone surround, glass, lit pane, one mullion (44 + 16 lit tris)"""
        v0 = v - h / 2
        fprism(b, side, dist, C, arch_poly(u, v0 - 0.12, w + 0.26, h + 0.25, n), -0.04, 0.1, frame)
        fprism(b, side, dist, C, arch_poly(u, v0, w, h, n), 0.04, 0.12, glass)
        if lit is not None:
            fprism(lit, side, dist, C, arch_poly(u, v0 + 0.03, w - 0.06, h - 0.06, n), 0.12, 0.15, "lit")
        R, at = facade(side, dist, C)
        b.box(at(u, 0.16, v - 0.06), (0.07, 0.08, h - w / 2 + 0.12), bar, R)

    def slit_window(b, lit, side, dist, u, v, w, h, C=(0, 0), frame="stone_buff_light"):
        """narrow rectangular stone window (24 + 12 lit tris)"""
        R, at = facade(side, dist, C)
        b.box(at(u, 0.03, v), (w + 0.24, 0.14, h + 0.24), frame, R)
        b.box(at(u, 0.08, v), (w, 0.08, h), "glass_dark", R)
        if lit is not None:
            lit.box(at(u, 0.135, v), (w - 0.06, 0.03, h - 0.06), "lit", R)

    def arch_door(b, lit, side, dist, u, z0, w=1.0, h=2.0, C=(0, 0), mat="wood_dark", surround="stone_buff_light"):
        """round-headed plank door: stone surround, plank slab, iron straps, small lit grille, ring handle"""
        R, at = facade(side, dist, C)
        fprism(b, side, dist, C, arch_poly(u, z0, w + 0.34, h + 0.17, 5), -0.04, 0.1, surround)
        fprism(b, side, dist, C, arch_poly(u, z0, w, h, 5), 0.06, 0.14, mat)
        b.box(at(u - 0.05, 0.16, z0 + 0.5), (w * 0.8, 0.05, 0.08), "iron", R)
        b.box(at(u, 0.15, z0 + h - w / 2 + 0.05), (0.34, 0.05, 0.26), "iron", R)
        if lit is not None:
            lit.box(at(u, 0.165, z0 + h - w / 2 + 0.05), (0.26, 0.03, 0.2), "lit", R)
        b.box(at(u + w * 0.3, 0.18, z0 + h * 0.45), (0.1, 0.07, 0.1), "gold", R)

    def timber(b, side, dist, C, u0, v0, u1, v1, t=0.16, mat="timber", out=0.06):
        """half-timber beam on a facade from (u0, v0) to (u1, v1), proud of the wall by `out`"""
        R, at = facade(side, dist, C)
        du, dv = u1 - u0, v1 - v0
        L = math.hypot(du, dv)
        a = math.atan2(dv, du)
        b.box(at((u0 + u1) / 2, out / 2, (v0 + v1) / 2), (L + t * 0.5, out + 0.02, t), mat,
              R @ Matrix.Rotation(-a, 3, "Y"))

    def banner(b, side, dist, C, u, v_top, w, h, cloth="banner_red", trim="gold", emblem="gold", rod="timber"):
        """hanging guild banner: rod, cloth with a pointed tail, gold hem, round emblem (front-facing slab)"""
        R, at = facade(side, dist, C)
        b.box(at(u, 0.2, v_top + 0.06), (w + 0.3, 0.12, 0.12), rod, R)
        vb = v_top - h
        poly = [(u - w / 2, v_top), (u - w / 2, vb + 0.35), (u, vb), (u + w / 2, vb + 0.35), (u + w / 2, v_top)]
        poly = list(reversed(poly))
        fprism(b, side, dist, C, poly, 0.12, 0.2, cloth)
        ec = v_top - h * 0.42
        b.box(at(u, 0.2, ec), (w * 0.42, 0.05, w * 0.42), emblem, R @ Matrix.Rotation(math.radians(45), 3, "Y"))

    def quoins(b, x, y, z0, z1, step=0.62, size=(0.5, 0.3), mat="stone_buff_dark", sx=1, sy=1):
        """alternating corner stones at the wall corner (x, y); sx / sy = outward directions of the two faces"""
        n = int((z1 - z0) / step)
        L, S = size
        for i in range(n):
            z = z0 + step * (i + 0.5)
            if i % 2 == 0:
                cx, cy, w, d = x - sx * (L / 2 - 0.06), y - sy * (S / 2 - 0.06), L, S
            else:
                cx, cy, w, d = x - sx * (S / 2 - 0.06), y - sy * (L / 2 - 0.06), S, L
            b.box((cx, cy, z), (w, d, step * 0.82), mat)

    def barrel(b, x, y, z=G, r=0.26, h=0.6, mat="porch_wood", hoop="iron"):
        b.cyl((x, y, z), r * 0.88, h / 2, mat, sides=8, r2=r)
        b.cyl((x, y, z + h / 2), r, h / 2, mat, sides=8, r2=r * 0.88)

    def crate(b, x, y, z, s=0.5, mat="porch_wood", rot=0.0):
        R = rot_xyz(z=rot)
        b.box((x, y, z + s / 2), (s, s, s), mat, R)
        b.box((x, y, z + s / 2), (s + 0.04, s * 0.2, s + 0.04), "wood_dark", R)

    def cart(b, x, y, z=G, rot=0.0, goods=("produce_green", "flower_yellow")):
        """small hand cart with a striped canopy and produce"""
        R = rot_xyz(z=rot)
        P0 = Vector((x, y, z))

        def P(px, py, pz):
            return P0 + R @ Vector((px, py, pz))
        b.box(P(0, 0, 0.62), (1.3, 0.75, 0.3), "porch_wood", R)
        Rw = R @ rot_xyz(y=90)
        for s in (-1, 1):
            b.cyl(P(-0.2, s * 0.42, 0.36), 0.34, 0.08, "wood_dark", sides=6, R=R @ rot_xyz(x=90), rot=0)
        for k, m in enumerate(goods):
            b.ico(P(-0.25 + 0.5 * k, 0.0, 0.88), 0.24, m, sub=1)
        for s in (-1, 1):
            b.box(P(s * 0.58, 0.3, 1.25), (0.06, 0.06, 1.0), "timber", R)
        for k in range(2):
            b.box(P(-0.33 + 0.66 * k, 0.15, 1.78), (0.66, 0.95, 0.07), ("banner_red", "plaster")[k % 2],
                  R @ rot_xyz(x=-12))

    def corner_turret(b, lit, cx, cy, z_corbel, z0, z1, r, roof_h, wall="plaster", roof="slate", trim="timber",
                      win_ang=60, sides=8):
        """corbelled corner bartizan: inverted cone corbel, round wall, small lit window, slate cone + finial"""
        b.cyl((cx, cy, z_corbel), 0.12, z0 - z_corbel, "stone_buff_dark", sides=sides, r2=r)
        b.cyl((cx, cy, z0), r, z1 - z0, wall, sides=sides)
        b.cyl((cx, cy, z1 - 0.14), r + 0.06, 0.16, trim, sides=sides)
        a = math.radians(win_ang)
        nrm = Vector((math.cos(a), math.sin(a), 0))
        Rw = Matrix.Rotation(a - math.pi / 2, 3, "Z")
        p = Vector((cx, cy, (z0 + z1) / 2 + 0.1)) + nrm * (r * math.cos(math.pi / sides))
        b.box(p + nrm * 0.08, (0.32, 0.08, 0.56), "glass_dark", Rw)
        if lit is not None:
            lit.box(p + nrm * 0.13, (0.28, 0.03, 0.5), "lit", Rw)
        zt = K.cone_roof(b, cx, cy, r, z1, roof_h, roof, sides=sides, over=0.14, trim=trim, finial=None)
        b.cyl((cx, cy, zt - 0.2), 0.05, 0.75, "iron", sides=4)
        return zt

    def pennant(b, x, y, z, L=0.75, H=0.36, mat="banner_red"):
        """small swallow pennant flying to +X from a pole at (x, y), top at z"""
        M = Matrix.Translation((x, y, 0)) @ rot_xyz(x=90).to_4x4()
        b.prism([(0.03, z - H), (L, z - H / 2 - 0.03), (0.03, z)], -0.03, 0.03, mat, M)

    # ============================================================== Legendary 1: Guild Tower
    def b_guild_tower(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        base.cbox(-0.15, 2.35, 6.6, 2.4, G - 0.02, G + 0.04, "cobble", 0.25)          # cobbled court in front

        # ---------------- the tower (back right): stone_buff, quoins, belt courses, corbel band, copper pyramid
        TX0, TX1, TY0, TY1, TT = 0.5, 3.2, -3.1, -0.4, 10.2
        TC = ((TX0 + TX1) / 2, (TY0 + TY1) / 2)
        base.bounds(TX0 - 0.1, TX1 + 0.1, TY0 - 0.1, TY1 + 0.1, G, 1.0, "stone_buff_dark")     # batter plinth
        base.bounds(TX0, TX1, TY0, TY1, 1.0, TT, "stone_buff")
        for z in (3.9, 7.0):
            K.belt(base, TX0, TX1, TY0, TY1, z, h=0.16, out=0.06, mat="stone_buff_light")
        quoins(base, TX1, TY1, 1.0, 9.7, step=0.85, size=(0.55, 0.32), sx=1, sy=1)
        stone_blocks(base, "front", TY1, (TC[0], 0), -1.15, 0.9, 1.3, 9.3, 4, seed=3)
        stone_blocks(base, "right", TX1, (0, TC[1]), -1.1, 1.1, 1.3, 9.3, 3, seed=4)
        # corbelled parapet band: a sloped corbel course + three corbel teeth on each show face
        BO = 0.2
        base.cyl((TC[0], TC[1], 9.5), (TX1 - TX0) / 2 * 1.414, 0.36, "stone_buff_dark", sides=4, rot=45,
                 r2=((TX1 - TX0) / 2 + BO) * 1.414)
        base.bounds(TX0 - BO, TX1 + BO, TY0 - BO, TY1 + BO, 9.86, 10.55, "stone_buff_light")
        for k in range(2):
            f = (k + 0.5) / 2
            x = TX0 + (TX1 - TX0) * f
            y = TY0 + (TY1 - TY0) * f
            base.box((x, TY1 + 0.12, 9.62), (0.26, 0.26, 0.42), "stone_buff_light")
            base.box((TX1 + 0.12, y, 9.62), (0.26, 0.26, 0.42), "stone_buff_light")
        RW = (TX1 - TX0) + 2 * BO
        zr = K.hip_roof(base, TC[0], TC[1], RW, RW, 10.55, 2.6, over=0.12, t=0.16, roof="copper",
                        trim="copper_dark", soffit="copper_dark")
        # lucarne on the front copper slope: little stone_buff box, copper gable, lit window
        LY = TC[1] + 1.32
        base.bounds(TC[0] - 0.42, TC[0] + 0.42, LY - 1.25, LY, 10.75, 11.65, "stone_buff_light")
        K.gable_roof(base, TC[0], LY - 0.62, 1.25, 0.84, 11.65, 0.42, axis="y", over=0.12, ext=0.1, t=0.12,
                     roof="copper", fill="stone_buff_light", trim="copper_dark", soffit="copper_dark")
        slit_window(base, lit, "front", LY, 0.0, 11.2, 0.36, 0.46, C=(TC[0], 0), frame="trim_white")
        # gold finial + pennant
        base.cyl((TC[0], TC[1], zr - 0.2), 0.06, 0.95, "gold", sides=4)
        base.ico((TC[0], TC[1], zr + 0.32), 0.15, "gold", sub=1)
        pennant(base, TC[0], TC[1], zr + 0.72, L=0.7, H=0.32, mat="banner_red")
        # tower windows: arched on the two show faces, slits on the back faces (warm at night)
        CF = (TC[0], 0)
        slit_window(base, lit, "front", TY1, 0.0, 2.55, 0.32, 0.95, C=CF)
        for v, w, h in ((5.45, 0.7, 1.35), (8.45, 0.7, 1.3)):
            arch_window(base, lit, "front", TY1, 0.0, v, w, h, C=CF)
        CR = (0, TC[1])
        arch_window(base, lit, "right", TX1, 0.0, 5.45, 0.62, 1.2, C=CR)
        arch_window(base, lit, "right", TX1, 0.0, 8.45, 0.62, 1.2, C=CR)
        slit_window(base, lit, "back", -TY0, 0.0, 8.35, 0.32, 1.0, C=(TC[0], 0))
        slit_window(base, lit, "left", -TX0, 0.0, 8.35, 0.32, 1.0, C=(0, TC[1]))
        # two long red guild banners either side of the front windows
        for u in (-0.92, 0.92):
            banner(base, "front", TY1, CF, u, 9.55, 0.62, 3.1, cloth="banner_red")

        # ---------------- the guild hall (front left): stone_buff ground floor, jettied timber-framed upper floor
        HX0, HX1, HY0, HY1 = -3.1, 0.7, -2.7, 1.0
        J = 0.3                                      # jetty
        Z1, Z2 = 2.5, 4.8                            # floor line, eaves
        CH = ((HX0 + HX1) / 2, 0)
        base.bounds(HX0 - 0.06, HX1, HY0 - 0.06, HY1 + 0.06, G, 0.55, "stone_buff_dark")       # plinth
        base.bounds(HX0, HX1, HY0, HY1, 0.55, Z1, "stone_buff")
        base.bounds(HX0 - 0.05, HX1 + 0.05, HY0 - 0.05, HY1 + J, Z1, Z2, "plaster")
        base.bounds(HX0 - 0.1, HX1 + 0.1, HY0 - 0.1, HY1 + J + 0.06, Z1 - 0.08, Z1 + 0.1, "timber")   # sill beam
        base.bounds(HX0 - 0.1, HX1 + 0.1, HY0 - 0.1, HY1 + J + 0.06, Z2 - 0.12, Z2 + 0.02, "timber")  # top plate
        for k in range(2):                                                                      # jetty brackets
            x = HX0 + 1.4 + (HX1 - HX0 - 2.0) * k
            base.box((x, HY1 + J * 0.5, Z1 - 0.2), (0.14, J + 0.05, 0.26), "timber")
        # front framing (upper floor): posts, mid rail, braces
        YF = HY1 + J
        half = (HX1 - HX0) / 2 + 0.05
        for u in (-0.95, 0.1, 1.15, half - 0.08):
            timber(base, "front", YF, CH, u, Z1 + 0.05, u, Z2 - 0.08)
        timber(base, "front", YF, CH, -half, Z1 + 0.62, half, Z1 + 0.62, t=0.12)
        timber(base, "front", YF, CH, 1.2, Z1 + 0.1, half - 0.1, Z2 - 0.15, t=0.13)
        timber(base, "front", YF, CH, 1.2, Z2 - 0.15, half - 0.1, Z1 + 0.1, t=0.13)
        for u in (-0.42, 0.62):
            K.window(base, lit, "front", YF, u, 3.75, 0.66, 0.92, C=CH, frame="timber", style="single", sill=False,
                     head=False)
        K.flower_box(base, "front", YF, -0.42, 3.12, 0.85, C=CH, box="timber", colours=("flower_pink", "flower_yellow"),
                     n=2)
        # side + back framing (seen when the building is turned)
        CL = (0, (HY0 + HY1 + J) / 2)
        hl = (HY1 + J - HY0) / 2 + 0.05
        for u in (-0.6, 0.6):
            timber(base, "left", -HX0 + 0.05, CL, u, Z1 + 0.05, u, Z2 - 0.08)
        K.window(base, lit, "left", -HX0 + 0.05, 0.0, 3.7, 0.55, 0.8, C=CL, frame="timber", style="single",
                 sill=False, head=False)
        CB = (CH[0], 0)
        for u in (-1.0, 0.75):
            timber(base, "back", -HY0 + 0.05, CB, u, Z1 + 0.05, u, Z2 - 0.08)
        timber(base, "back", -HY0 + 0.05, CB, -1.95, Z1 + 0.62, 1.95, Z1 + 0.62, t=0.12)
        K.window(base, lit, "back", -HY0 + 0.05, -0.15, 3.75, 0.6, 0.8, C=CB, frame="timber", style="single",
                 sill=False, head=False)
        # terracotta front gable + timbered gable triangle + gable window
        RISE = 2.65
        D = HX1 - HX0 + 0.1
        zr_h = K.gable_roof(base, CH[0], (HY0 + HY1 + J) / 2, HY1 + J - HY0, D, Z2, RISE, axis="y", over=0.32, ext=0.32,
                            t=0.22, roof="terracotta", fill="plaster", trim="timber", soffit="terracotta_dark")
        timber(base, "front", YF, CH, 0.0, Z2 + 1.55, 0.0, zr_h - 0.35)
        for s in (-1, 1):
            timber(base, "front", YF, CH, s * 1.55, Z2 + 0.1, s * 0.5, Z2 + 1.75, t=0.13)
        K.window(base, lit, "front", YF, 0.0, Z2 + 0.8, 0.5, 0.6, C=CH, frame="timber", style="single", sill=False,
                 head=False)
        K.chimney(base, -2.35, -1.8, 5.6, 8.05, w=0.58, d=0.58, mat="stone_buff", cap="stone_buff_dark", pot=False)
        # slate corner turret on the jettied front-left corner
        corner_turret(base, lit, HX0 + 0.27, HY1 + J - 0.32, 1.55, Z1 - 0.15, 6.15, 0.6, 2.1, win_ang=70)
        # ground floor: arched door, window, lantern, step
        arch_door(base, lit, "front", HY1, 0.4, G + 0.15, w=1.0, h=2.0, C=CH, mat="wood_dark")
        base.bounds(CH[0] + 0.4 - 0.75, CH[0] + 0.4 + 0.75, HY1, HY1 + 0.45, G, G + 0.15, "stone_buff_light")
        arch_window(base, lit, "front", HY1, -0.95, 1.5, 0.56, 0.95, C=CH)
        K.wall_lantern(base, lit, "front", HY1, 1.12, 1.95, C=CH, mat="iron")
        # hanging guild sign on an iron arm (front right corner of the hall)
        SX = HX1 - 0.1
        base.box((SX, YF + 0.45, 3.95), (0.08, 0.95, 0.08), "iron")
        base.box((SX, YF + 0.47, 3.4), (0.08, 0.7, 0.6), "banner_blue")
        base.cyl((SX - 0.06, YF + 0.47, 3.4), 0.2, 0.12, "gold", sides=8, R=rot_xyz(y=90), rot=22.5)
        # post lantern by the court
        K.post_lantern(base, lit, 2.95, 3.1, G, h=1.45, mat="iron")

        # ---------------- stage 2: barrels, crates, a market cart, a flower tub, a tree
        barrel(ex, 2.85, 0.15)
        barrel(ex, 3.25, 0.6, h=0.55, r=0.24)
        crate(ex, 2.25, -0.05, G, 0.5, rot=10)
        ex.cyl((-1.4, HY1 + 0.4, G), 0.2, 0.32, "porch_wood", sides=6, r2=0.24)
        K.shrub(ex, -1.4, HY1 + 0.4, G + 0.3, r=0.26, mat="hedge", sub=1)
        ex.cyl((-2.8, 2.75, G), 0.13, 1.3, "wood_dark", sides=5, r2=0.09)                       # low-poly tree
        ex.ico((-2.8, 2.75, G + 1.85), 0.82, "hedge", sub=1, scale_=(1, 1, 0.9), under="leaf_dark")
        ex.ico((-2.45, 2.95, G + 2.35), 0.48, "hedge", sub=1, under="leaf_dark")
        K.resident(res, (0.45, 2.15, G), shirt="banner_blue", s=0.62, detail=False)

    # -------------------------------------------------------------- phase 2 helpers
    def fpoly(b, side, dist, C, poly, w0, w1, mat):
        """CONVEX polygon in facade (u, v), extruded outward w0..w1 (concave caps: use spandrel's explicit fan;
        bmesh ear-clipping mis-triangulated them)"""
        vs = fprism(b, side, dist, C, poly, w0, w1, mat)
        caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
        if caps:
            bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")
        return vs

    def arch_wall(b, side, dist, C, u0, u1, v0, v1, arches, mat, w0=-0.4, w1=0.0, n=4, key=None):
        """wall slab u0..u1 x v0..v1 (thickness w0..w1 about the facade plane) with see-through round-headed openings
        arches = [(u_centre, width, height_from_v0)]; piers are slabs, the part above each opening is one concave
        slab (arc underside); optional keystone colour"""
        cur = u0
        for (u, w, h) in sorted(arches):
            r = w / 2
            if u - r - cur > 1e-3:
                fpoly(b, side, dist, C, [(cur, v0), (u - r, v0), (u - r, v1), (cur, v1)], w0, w1, mat)
            vs = v0 + h - r
            spandrel(b, side, dist, C, u, r, vs, v1, n, w0, w1, mat)
            if key:
                R, at = facade(side, dist, C)
                b.box(at(u, w1 + 0.03, vs + r + 0.08), (0.3, 0.14, 0.34), key, R)
            cur = u + r
        if u1 - cur > 1e-3:
            fpoly(b, side, dist, C, [(cur, v0), (u1, v0), (u1, v1), (cur, v1)], w0, w1, mat)

    def spandrel(b, side, dist, C, u, r, vs, v1, n, w0, w1, mat):
        """the wall piece above a round-headed opening (arc underside, flat top), built with an explicit fan
        triangulation (bmesh ear-clipping mis-triangulated this concave cap): n even"""
        assert n % 2 == 0
        R, at = facade(side, dist, C)
        arc = [(u + r * math.cos(math.pi - math.pi * i / n), vs + r * math.sin(math.pi - math.pi * i / n))
               for i in range(n + 1)]
        loop = [(u - r, v1)] + arc + [(u + r, v1)]
        bm = b.bm
        F = [bm.verts.new(at(pu, w1, pv)) for pu, pv in loop]
        B = [bm.verts.new(at(pu, w0, pv)) for pu, pv in loop]
        m = n // 2
        TL, TR = 0, len(loop) - 1
        tris = [(TL, 1 + i + 1, 1 + i) for i in range(m)]
        tris += [(TR, 1 + i + 1, 1 + i) for i in range(m, n)]
        tris.append((TL, TR, 1 + m))
        for t in tris:
            b._face([F[i] for i in t], mat)
            b._face([B[i] for i in reversed(t)], mat)
        N = len(loop)
        for i in range(N):
            j = (i + 1) % N
            b._face((F[i], F[j], B[j], B[i]), mat)

    def stone_blocks(b, side, dist, C, u0, u1, v0, v1, n, seed=0, mat="stone_buff_dark", size=(0.62, 0.34)):
        """n raised darker stone blocks scattered over a facade rectangle (the 'cobblestone' read, 12 tris each)"""
        rnd = random.Random(seed)
        R, at = facade(side, dist, C)
        for i in range(n):
            f = (i + rnd.uniform(0.1, 0.9)) / n
            u = rnd.uniform(u0 + size[0] / 2, u1 - size[0] / 2)
            v = v0 + (v1 - v0) * f
            sw = size[0] * rnd.uniform(0.75, 1.15)
            b.box(at(u, 0.02, v), (sw, 0.08, size[1]), mat, R)

    def battlements(b, x0, x1, y0, y1, z, h=0.55, size=0.42, step=0.82, mat="stone_buff", sides=(0, 1, 2, 3)):
        """merlons along the edges of a rectangle (0 front +Y, 1 right +X, 2 back -Y, 3 left -X), corners always"""
        edges = {0: ((x0, y1), (x1, y1)), 1: ((x1, y1), (x1, y0)), 2: ((x1, y0), (x0, y0)), 3: ((x0, y0), (x0, y1))}
        done = set()
        for e in sides:
            (ax, ay), (bx, by) = edges[e]
            L = math.hypot(bx - ax, by - ay)
            n = max(1, int(round(L / step)))
            for i in range(n + 1):
                f = i / n
                x, y = ax + (bx - ax) * f, ay + (by - ay) * f
                k = (round(x, 2), round(y, 2))
                if k in done:
                    continue
                done.add(k)
                b.box((x - (size / 2 - 0.04) * (1 if x > (x0 + x1) / 2 else -1) * (abs(x - x0) < 1e-6 or abs(x - x1) < 1e-6),
                       y - (size / 2 - 0.04) * (1 if y > (y0 + y1) / 2 else -1) * (abs(y - y0) < 1e-6 or abs(y - y1) < 1e-6),
                       z + h / 2), (size, size, h), mat)

    def ring_merlons(b, cx, cy, r, z, n=6, h=0.5, size=0.4, mat="stone_buff", rot=0.0):
        for i in range(n):
            a = math.radians(rot) + 2 * math.pi * i / n
            b.box((cx + r * math.cos(a), cy + r * math.sin(a), z + h / 2), (size, size * 0.8, h), mat,
                  rot_xyz(z=math.degrees(a)))

    def tower_window(b, lit, cx, cy, r, ang, v, w=0.36, h=0.8, sides=10, frame="stone_buff_light"):
        """window on a round tower facing `ang` degrees (0 = +X, 90 = front +Y)"""
        a = math.radians(ang)
        nrm = Vector((math.cos(a), math.sin(a), 0))
        Rw = Matrix.Rotation(a - math.pi / 2, 3, "Z")
        p = Vector((cx, cy, v)) + nrm * (r * math.cos(math.pi / sides))
        b.box(p + nrm * 0.03, (w + 0.22, 0.14, h + 0.22), frame, Rw)
        b.box(p + nrm * 0.08, (w, 0.08, h), "glass_dark", Rw)
        if lit is not None:
            lit.box(p + nrm * 0.13, (w - 0.06, 0.03, h - 0.06), "lit", Rw)

    def round_tower(b, lit, cx, cy, r, z0, z1, roof_h, wall="stone_buff", roof="slate", sides=10, band="stone_buff_light",
                    windows=(), corbel=0.18, finial="gold", merlons=False, win=(0.36, 0.8)):
        """round tower: wall z0..z1, corbelled band, cone roof (or merlons when roof_h is 0); returns the top z"""
        b.cyl((cx, cy, z0), r, z1 - z0, wall, sides=sides)
        b.cyl((cx, cy, z1 - 0.5), r, 0.32, "stone_buff_dark" if wall != "stone_grey" else "stone_grey_dark",
              sides=sides, r2=r + corbel)
        b.cyl((cx, cy, z1 - 0.18), r + corbel, 0.32, band, sides=sides)
        for ang, v in windows:
            tower_window(b, lit, cx, cy, r, ang, v, win[0], win[1], sides)
        if merlons:
            ring_merlons(b, cx, cy, r + corbel - 0.18, z1 + 0.14, n=merlons, mat=band)
        if roof_h <= 0:
            return z1 + 0.6
        b.cone((cx, cy, z1 + 0.14), r + corbel + 0.1, roof_h, roof, sides=sides,
               under=roof + "_dark" if roof + "_dark" in K.PIDX else roof)
        top = z1 + 0.14 + roof_h
        if finial:
            b.cyl((cx, cy, top - 0.25), 0.05, 0.8, finial, sides=4)
            b.ico((cx, cy, top + 0.58), 0.11, finial, sub=1)
            return top + 0.69
        return top

    def skew_cone(b, base, r, h, mat, sides=10, apex=(0.0, 0.0), under=None):
        bm = b.bm
        bx, by, bz = base
        ring = [bm.verts.new((bx + x, by + y, bz)) for x, y in K.ngon_pts(0, 0, r, sides)]
        ap = bm.verts.new((bx + apex[0], by + apex[1], bz + h))
        b._face(list(reversed(ring)), under or mat)
        for i in range(sides):
            b._face((ring[i], ring[(i + 1) % sides], ap), mat)

    def beam(b, p0, p1, w, h, mat):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def star(b, c, r, t, mat, inner=0.45, R=None):
        """5-point star slab standing up, facing +Y"""
        poly = []
        for i in range(10):
            a = math.radians(90 + 36 * i)
            rr = r if i % 2 == 0 else r * inner
            poly.append((rr * math.cos(a), rr * math.sin(a)))
        M = Matrix.Translation(Vector(c)) @ (R if R is not None else rot_xyz(x=90)).to_4x4()
        vs = b.prism(poly, -t / 2, t / 2, mat, M)
        caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
        bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def flag(b, x, y, z0, h, cloth="banner_blue", size=(1.0, 0.62), pole="gold", emblem=None):
        """flag pole with a rectangular flag flying to +X (optional gold star on it)"""
        b.cyl((x, y, z0), 0.05, h, pole, sides=4)
        b.ico((x, y, z0 + h + 0.06), 0.1, pole, sub=1)
        fw, fh = size
        b.bounds(x + 0.04, x + 0.04 + fw, y - 0.03, y + 0.03, z0 + h - fh - 0.05, z0 + h - 0.05, cloth)
        if emblem:
            star(b, (x + 0.04 + fw / 2, y + 0.05, z0 + h - fh / 2 - 0.05), fh * 0.36, 0.05, emblem)
            star(b, (x + 0.04 + fw / 2, y - 0.05, z0 + h - fh / 2 - 0.05), fh * 0.36, 0.05, emblem)

    def tree(b, x, y, z=G, h=2.3, r=0.75, mat="hedge"):
        """cheap tree: 5-sided trunk + one faceted canopy (56 tris)"""
        b.cyl((x, y, z), 0.12, h - r, "wood_dark", sides=5, r2=0.08)
        b.ico((x, y, z + h - r * 0.35), r, mat, sub=1, scale_=(1, 1, 0.9), under="leaf_dark")

    def pine(b, x, y, z=G, h=2.2, r=0.6):
        b.cyl((x, y, z), 0.1, 0.5, "wood_dark", sides=4)
        b.cone((x, y, z + 0.35), r, h * 0.6, "leaf_dark", sides=6)
        b.cone((x, y, z + 0.35 + h * 0.35), r * 0.75, h * 0.6, "hedge", sides=6, under="leaf_dark")

    def woodpile(b, x, y, z=G, n=3, axis="y"):
        R = rot_xyz(x=90) if axis == "y" else rot_xyz(y=90)
        for i in range(n):
            dx = (i - (n - 1) / 2) * 0.24
            b.cyl((x + dx, y - 0.4 if axis == "y" else y, z + 0.11), 0.11, 0.8, "porch_wood", sides=5, R=R)
        b.cyl((x, y - 0.4 if axis == "y" else y, z + 0.3), 0.11, 0.8, "wood_dark", sides=5, R=R)

    def well(b, lit, x, y, z=G, roof="terracotta"):
        b.cyl((x, y, z), 0.5, 0.6, "stone_buff", sides=8)
        b.cyl((x, y, z + 0.6), 0.55, 0.08, "stone_buff_light", sides=8)
        b.cyl((x, y, z + 0.5), 0.4, 0.12, "water", sides=6)
        for s in (-1, 1):
            b.box((x + s * 0.45, y, z + 1.0), (0.08, 0.08, 1.0), "timber")
        b.box((x, y, z + 1.3), (0.95, 0.07, 0.07), "timber")
        K.gable_roof(b, x, y, 1.1, 0.9, z + 1.5, 0.35, axis="x", over=0.1, ext=0.05, t=0.08, roof=roof,
                     trim="timber", soffit="timber")

    def market_stall(b, x, y, z=G, w=1.2, d=0.7, cloth=("banner_red", "plaster"), goods=("produce_green", "flower_yellow"),
                     rot=0.0):
        R = rot_xyz(z=rot)
        P0 = Vector((x, y, z))

        def P(px, py, pz):
            return P0 + R @ Vector((px, py, pz))
        b.box(P(0, 0, 0.42), (w, d, 0.84), "porch_wood", R)
        for k, m in enumerate(goods):
            b.ico(P(-w / 4 + w / 2 * k, 0, 0.92), 0.2, m, sub=1)
        for s in (-1, 1):
            b.box(P(s * (w / 2 - 0.05), -d / 2 + 0.05, 0.95), (0.06, 0.06, 1.9), "timber", R)
        for k in range(2):
            b.box(P(-w / 4 + w / 2 * k, 0.0, 1.85), (w / 2, d + 0.35, 0.06), cloth[k % 2], R @ rot_xyz(x=-14))

    # ============================================================== Common 1: Timber Cottage
    def b_timber_cottage(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        X0, X1, Y0, Y1 = -2.3, 1.4, -1.9, 0.9
        Z1, Z2, J = 1.75, 3.35, 0.2
        CX = ((X0 + X1) / 2, 0)
        K.path_strip(base, CX[0] - 0.95, CX[0] - 0.05, Y1, 3.5, G, mat="cobble")
        base.bounds(X0, X1, Y0, Y1, G, Z1, "stone_buff")
        stone_blocks(base, "front", Y1, CX, -1.75, 1.75, G + 0.3, Z1 - 0.25, 4, seed=11)
        stone_blocks(base, "right", X1, (0, (Y0 + Y1) / 2), -1.2, 1.2, G + 0.3, Z1 - 0.25, 2, seed=12)
        base.bounds(X0 - 0.05, X1 + 0.05, Y0 - 0.05, Y1 + J, Z1, Z2, "plaster")
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + J + 0.05, Z1 - 0.06, Z1 + 0.1, "timber")
        YF = Y1 + J
        hw = (X1 - X0) / 2 + 0.05
        for u in (-hw + 0.08, -0.55, 0.55, hw - 0.08):
            timber(base, "front", YF, CX, u, Z1 + 0.05, u, Z2 - 0.05)
        timber(base, "front", YF, CX, -hw + 0.1, Z1 + 0.1, -0.6, Z2 - 0.1, t=0.13)
        timber(base, "front", YF, CX, 0.6, Z2 - 0.1, hw - 0.1, Z1 + 0.1, t=0.13)
        K.window(base, lit, "front", YF, 0.0, 2.6, 0.62, 0.8, C=CX, frame="timber", style="cross", sill=False, head=False)
        K.flower_box(base, "front", YF, 0.0, 2.08, 0.8, C=CX, box="timber", colours=("flower_pink", "flower_yellow"), n=2)
        CR = (0, (Y0 + Y1) / 2)
        K.window(base, lit, "right", X1 + 0.05, 0.0, 2.55, 0.55, 0.7, C=CR, frame="timber", style="single", sill=False,
                 head=False)
        arch_door(base, lit, "front", Y1, -0.55, G, w=0.85, h=1.5, C=CX, mat="door_teal")
        arch_window(base, lit, "front", Y1, 0.85, 1.0, 0.5, 0.75, C=CX)
        K.wall_lantern(base, lit, "front", Y1, 0.15, 1.45, C=CX, mat="iron", s=0.9)
        zr = K.gable_roof(base, CX[0], (Y0 + Y1 + J) / 2, X1 - X0 + 0.1, Y1 + J - Y0 + 0.1, Z2, 2.25, axis="x",
                          over=0.35, ext=0.3, t=0.2, roof="slate", fill="plaster", trim="timber", soffit="slate_dark")
        K.gable_dormer(base, lit, 0.35, YF - 0.25, Z2 - 0.1, w=0.95, h=0.9, depth=1.3, rise=0.5, wall="plaster",
                       roof="slate", trim="timber", win=(0.42, 0.45), corners=False)
        K.chimney(base, X0 + 0.55, -0.45, Z2 + 0.8, zr + 0.75, w=0.55, d=0.55, mat="stone_buff", cap="stone_buff_dark",
                  pot=False)
        # lean-to wood shed on the right
        base.bounds(X1, X1 + 1.25, -1.6, 0.2, G, G + 0.12, "stone_buff_dark")
        for y in (-1.5, 0.1):
            base.box((X1 + 1.15, y, G + 0.85), (0.12, 0.12, 1.5), "timber")
        K.shed_roof(base, X1 - 0.05, X1 + 1.4, -1.8, 0.4, G + 1.55, G + 2.15, low="right", t=0.14, roof="terracotta",
                    trim="timber", soffit="terracotta_dark")
        woodpile(base, X1 + 0.6, -0.15, G + 0.12, n=3, axis="y")
        # stage 2: flower bed, bench, tree, hedge, barrel
        K.flower_bed(ex, -3.1, -1.9, 1.45, 1.85, ("flower_pink", "flower_yellow", "flower_lilac"), z=G, n=3,
                     edge="stone_buff_dark")
        ex.bounds(0.6, 1.6, 1.55, 1.85, G + 0.38, G + 0.46, "porch_wood")
        for x in (0.7, 1.5):
            ex.bounds(x - 0.05, x + 0.05, 1.6, 1.8, G, G + 0.38, "timber")
        tree(ex, 2.7, 2.3, G, h=2.5, r=0.8)
        K.hedge(ex, -3.3, -2.6, -3.2, 0.6, G, h=0.5)
        barrel(ex, 2.85, -2.4, G, r=0.24, h=0.55)
        K.resident(res, (-0.1, 2.2, G), shirt="banner_red", s=0.62, detail=False)

    # ============================================================== Common 2: Cobblestone Bakery
    def b_cobble_bakery(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        base.cbox(-0.2, 2.45, 6.4, 2.1, G - 0.02, G + 0.04, "cobble", 0.25)
        X0, X1, Y0, Y1, Z2 = -2.3, 1.2, -2.4, 0.9, 3.0
        CX = ((X0 + X1) / 2, 0)
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G, 0.5, "stone_buff_dark")
        base.bounds(X0, X1, Y0, Y1, 0.5, Z2, "stone_buff")
        stone_blocks(base, "front", Y1, CX, -1.7, 1.7, 0.8, Z2 - 0.3, 3, seed=21)
        stone_blocks(base, "right", X1, (0, (Y0 + Y1) / 2), -1.5, 1.5, 0.8, Z2 - 0.3, 4, seed=22)
        quoins(base, X1, Y1, 0.5, Z2 - 0.1, step=0.55, size=(0.45, 0.28), sx=1, sy=1)
        zr = K.gable_roof(base, CX[0], (Y0 + Y1) / 2, Y1 - Y0, X1 - X0, Z2, 2.25, axis="y", over=0.32, ext=0.32, t=0.2,
                          roof="terracotta", fill="stone_buff", trim="timber", soffit="terracotta_dark")
        K.round_window(base, lit, "front", Y1, 0.0, Z2 + 0.75, r=0.36, C=CX, frame="timber")
        # shop front: wide warm window, counter with loaves, striped awning, arched door
        K.window(base, lit, "front", Y1, -0.6, 1.75, 1.45, 0.95, C=CX, frame="timber", style="picture", sill=False,
                 head=False)
        base.bounds(CX[0] - 1.45, CX[0] + 0.25, Y1, Y1 + 0.45, G, 1.05, "porch_wood")
        for k, m in enumerate(("porch_wood", "gold", "porch_wood")):
            base.ico((CX[0] - 1.15 + 0.5 * k, Y1 + 0.24, 1.15), 0.2, m, sub=1, scale_=(1.4, 0.9, 0.7))
        for k in range(4):
            beam(base, (CX[0] - 1.5 + 0.44 * k + 0.22, Y1 + 0.02, 2.65), (CX[0] - 1.5 + 0.44 * k + 0.22, Y1 + 0.95, 2.25),
                 0.44, 0.07, ("terracotta", "plaster")[k % 2])
        arch_door(base, lit, "front", Y1, 1.1, G, w=0.85, h=1.75, C=CX, mat="wood_dark")
        K.wall_lantern(base, lit, "front", Y1, 1.75, 1.65, C=CX, mat="iron", s=0.9)
        # bread oven bulging from the right wall, glowing mouth, little chimney
        OX, OY = X1 + 0.75, -1.35
        base.cyl((OX, OY, G), 0.95, 0.95, "stone_buff_dark", sides=8)
        base.cone((OX, OY, G + 0.95), 0.95, 0.75, "stone_buff", sides=8)
        base.bounds(OX - 0.95, OX - 0.6, OY - 0.6, OY + 0.6, G, G + 1.2, "stone_buff")
        base.box((OX + 0.86, OY, G + 0.55), (0.14, 0.62, 0.5), "iron")
        lit.box((OX + 0.94, OY, G + 0.55), (0.04, 0.5, 0.4), "lit")
        K.chimney(base, OX + 0.15, OY - 0.3, G + 1.3, 6.6, w=0.42, d=0.42, mat="stone_buff", cap="stone_buff_dark",
                  pot=False)
        # hanging bread sign
        base.box((X0 + 0.15, Y1 + 0.5, 2.75), (0.07, 0.9, 0.07), "iron")
        base.box((X0 + 0.15, Y1 + 0.6, 2.3), (0.07, 0.6, 0.5), "banner_blue")
        base.ico((X0 + 0.12, Y1 + 0.6, 2.3), 0.2, "gold", sub=1, scale_=(1.2, 1.4, 0.8))
        # stage 2: flour sacks, baskets, bench, flowers, tree
        for i, (x, y) in enumerate(((1.75, 1.3), (2.05, 1.5), (1.9, 1.75))):
            ex.ico((x, y, G + 0.25), 0.26, "plaster", sub=1, scale_=(1, 1, 1.15), under="stone_buff_light")
        ex.cyl((-2.9, 1.5, G), 0.3, 0.25, "porch_wood", sides=6, r2=0.36)
        ex.ico((-2.9, 1.5, G + 0.3), 0.22, "gold", sub=1, scale_=(1.2, 1.2, 0.6))
        K.flower_bed(ex, -3.1, -2.6, -2.2, 0.6, ("flower_pink", "flower_yellow"), z=G, n=3, edge="stone_buff_dark")
        tree(ex, 2.8, -2.7, G, h=2.4, r=0.75)
        ex.bounds(-1.6, -0.6, 3.05, 3.3, G + 0.36, G + 0.44, "porch_wood")
        K.resident(res, (0.4, 2.0, G), shirt="plaster", apron="plaster", s=0.62, detail=False)

    # ============================================================== Rare 1: Blacksmith Forge
    def b_blacksmith_forge(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        base.cbox(0.0, 1.0, 6.8, 4.8, G - 0.02, G + 0.04, "cobble", 0.25)
        X0, X1, Y0, Y1 = -3.0, 0.1, -2.9, 0.4
        Z1, Z2, J = 2.4, 4.5, 0.25
        CX = ((X0 + X1) / 2, 0)
        base.bounds(X0, X1, Y0, Y1, G, Z1, "stone_buff")
        stone_blocks(base, "front", Y1, CX, -1.4, 1.4, G + 0.4, Z1 - 0.3, 4, seed=31)
        quoins(base, X0, Y1, G, Z1 - 0.1, step=0.55, size=(0.45, 0.28), sx=-1, sy=1)
        base.bounds(X0 - 0.05, X1 + 0.05, Y0 - 0.05, Y1 + J, Z1, Z2, "plaster")
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + J + 0.05, Z1 - 0.06, Z1 + 0.1, "timber")
        YF = Y1 + J
        hw = (X1 - X0) / 2 + 0.05
        for u in (-hw + 0.08, -0.5, 0.5, hw - 0.08):
            timber(base, "front", YF, CX, u, Z1 + 0.05, u, Z2 - 0.05)
        timber(base, "front", YF, CX, -hw + 0.1, Z1 + 0.1, -0.55, Z2 - 0.1, t=0.13)
        timber(base, "front", YF, CX, 0.55, Z2 - 0.1, hw - 0.1, Z1 + 0.1, t=0.13)
        K.window(base, lit, "front", YF, 0.0, 3.45, 0.6, 0.85, C=CX, frame="timber", style="cross", sill=False, head=False)
        arch_door(base, lit, "front", Y1, -0.6, G, w=0.95, h=1.85, C=CX, mat="wood_dark")
        arch_window(base, lit, "front", Y1, 0.75, 1.3, 0.55, 0.85, C=CX)
        zr = K.gable_roof(base, CX[0], (Y0 + Y1 + J) / 2, X1 - X0 + 0.1, Y1 + J - Y0 + 0.1, Z2, 2.4, axis="x",
                          over=0.35, ext=0.3, t=0.2, roof="slate", fill="plaster", trim="timber", soffit="slate_dark")
        # open forge shed on the right: timber posts, terracotta shed roof
        SX0, SX1, SY0, SY1 = X1, 3.3, -2.9, 0.9
        for x, y in ((SX1 - 0.12, SY1 - 0.12), (SX1 - 0.12, SY0 + 0.12), (SX0 + 1.1, SY1 - 0.12)):
            base.box((x, y, G + 1.45), (0.2, 0.2, 2.9), "timber")
            base.box((x, y, G + 2.55), (0.12, 0.6, 0.12), "timber", rot_xyz(x=45))
        base.bounds(SX0, SX1, SY1 - 0.22, SY1 - 0.02, G + 2.8, G + 3.0, "timber")
        K.shed_roof(base, SX0 - 0.05, SX1 + 0.18, SY0 - 0.2, SY1 + 0.25, G + 3.05, G + 3.75, low="right", t=0.16,
                    roof="terracotta", trim="timber", soffit="terracotta_dark")
        # hearth: stone block with a glowing mouth, hood, tall chimney (the silhouette)
        HX, HY = 1.75, -1.95
        base.bounds(HX - 0.85, HX + 0.85, HY - 0.6, HY + 0.6, G, G + 1.0, "stone_buff_dark")
        base.bounds(HX - 0.6, HX + 0.6, HY + 0.6, HY + 0.66, G + 0.25, G + 0.85, "iron")
        lit.bounds(HX - 0.5, HX + 0.5, HY + 0.62, HY + 0.7, G + 0.3, G + 0.8, "lit")
        lit.bounds(HX - 0.6, HX + 0.6, HY - 0.4, HY + 0.4, G + 1.0, G + 1.06, "lit")
        base.cyl((HX, HY, G + 1.5), 0.95, 1.2, "stone_buff", sides=4, rot=45, r2=0.48)
        K.chimney(base, HX, HY, G + 2.6, 9.35, w=0.72, d=0.72, mat="stone_buff", cap="stone_buff_dark", band="stone_buff_dark",
                  pot=False)
        # anvil on a stump, water tub, hanging horseshoe sign
        base.cyl((1.6, -0.15, G), 0.28, 0.45, "wood_dark", sides=6)
        base.box((1.6, -0.15, G + 0.55), (0.3, 0.2, 0.22), "iron")
        base.box((1.6, -0.15, G + 0.72), (0.7, 0.3, 0.14), "iron")
        base.cone((1.95, -0.15, G + 0.72), 0.1, 0.32, "iron", sides=4, R=rot_xyz(y=90))
        base.cyl((2.75, 0.2, G), 0.38, 0.45, "porch_wood", sides=8)
        base.cyl((2.75, 0.2, G + 0.4), 0.32, 0.06, "water", sides=8)
        base.box((SX1 - 0.12, SY1 + 0.35, G + 2.6), (0.08, 0.75, 0.08), "iron")
        base.box((SX1 - 0.12, SY1 + 0.45, G + 2.1), (0.08, 0.62, 0.62), "banner_blue")
        for s in (-1, 1):
            base.box((SX1 - 0.17, SY1 + 0.45 + s * 0.16, G + 2.12), (0.06, 0.08, 0.36), "gold", rot_xyz(x=s * 12))
        base.box((SX1 - 0.17, SY1 + 0.45, G + 1.93), (0.06, 0.3, 0.08), "gold")
        K.post_lantern(base, lit, -2.9, 3.0, G, h=1.4, mat="iron")
        # stage 2: woodpile, cart wheel leaning, barrels, buckets, tree
        woodpile(ex, 2.25, -3.2, G, n=3, axis="x")
        ex.cyl((0.35, 1.15, G + 0.55), 0.55, 0.1, "wood_dark", sides=8, R=rot_xyz(x=80))
        ex.cyl((0.35, 1.2, G + 0.55), 0.12, 0.14, "iron", sides=6, R=rot_xyz(x=80))
        barrel(ex, -2.7, 1.25, G, r=0.25, h=0.58)
        barrel(ex, -2.2, 1.45, G, r=0.23, h=0.52)
        crate(ex, 2.9, 2.6, G, 0.48, rot=8)
        tree(ex, -2.75, 2.85, G, h=2.4, r=0.7)
        K.resident(res, (1.2, 0.55, G), shirt="iron", apron="wood_dark", s=0.62, detail=False)

    # ============================================================== Rare 2: Old Market Hall
    def b_market_hall(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        X0, X1, Y0, Y1 = -3.0, 3.0, -2.5, 1.3
        Z1, Z2, J = 2.5, 4.7, 0.22
        base.cbox(0, -0.4, 7.0, 6.2, G - 0.02, G + 0.04, "cobble", 0.3)
        T = 0.26
        CF = (0, 0)
        arches = [(-2.0, 1.25, 1.95), (0.0, 1.35, 2.0), (2.0, 1.25, 1.95)]
        arch_wall(base, "front", Y1, CF, X0, X1, G, Z1, arches, "stone_buff", w0=-T, w1=0.0, key="stone_buff_light", n=6)
        arch_wall(base, "back", -Y0, CF, -X1, -X0, G, Z1, [(-1.0, 1.35, 1.9), (1.0, 1.35, 1.9)], "stone_buff",
                  w0=-T, w1=0.0)
        side_arches = [(0.0, 1.4, 1.95)]
        arch_wall(base, "right", X1, (0, (Y0 + Y1) / 2), Y0 - (Y0 + Y1) / 2 + T, Y1 - (Y0 + Y1) / 2 - T, G, Z1,
                  [(u, w, h) for u, w, h in side_arches], "stone_buff", w0=-T, w1=0.0, key="stone_buff_light", n=6)
        arch_wall(base, "left", -X0, (0, (Y0 + Y1) / 2), Y0 - (Y0 + Y1) / 2 + T, Y1 - (Y0 + Y1) / 2 - T, G, Z1,
                  side_arches, "stone_buff", w0=-T, w1=0.0)
        for x, y in ((X0, Y1), (X1, Y1), (X1, Y0), (X0, Y0)):
            base.box((x, y, G + 0.25), (0.6, 0.6, 0.5), "stone_buff_dark")
        # floor slab + jettied timber upper storey
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + J + 0.05, Z1 - 0.06, Z1 + 0.12, "timber")
        base.bounds(X0, X1, Y0, Y1 + J, Z1 + 0.12, Z2, "plaster")
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + J + 0.06, Z2 - 0.12, Z2, "timber")
        YF = Y1 + J
        for u in (-2.95, -1.0, 1.0, 2.95):
            timber(base, "front", YF, CF, u, Z1 + 0.1, u, Z2 - 0.1)
        for u0, u1 in ((-2.9, -1.05), (1.05, 2.9)):
            timber(base, "front", YF, CF, u0, Z1 + 0.15, u1, Z2 - 0.15, t=0.13)
            timber(base, "front", YF, CF, u0, Z2 - 0.15, u1, Z1 + 0.15, t=0.13)
        for u in (-0.45, 0.45):
            K.window(base, lit, "front", YF, u, 3.6, 0.6, 1.0, C=CF, frame="timber", style="cross", sill=False, head=False)
        CR = (0, (Y0 + Y1 + J) / 2)
        for u in (-0.9, 0.9):
            K.window(base, lit, "right", X1, u, 3.6, 0.6, 0.9, C=CR, frame="timber", style="single", sill=False,
                     head=False)
        K.window(base, lit, "left", -X0, 0.0, 3.6, 0.6, 0.9, C=CR, frame="timber", style="single", sill=False, head=False)
        K.window(base, lit, "back", -Y0, 0.0, 3.6, 0.6, 0.9, C=CF, frame="timber", style="single", sill=False, head=False)
        zr = K.hip_roof(base, 0, (Y0 + Y1 + J) / 2, X1 - X0, Y1 + J - Y0, Z2, 2.55, over=0.35, t=0.2, roof="terracotta",
                        trim="timber", soffit="terracotta_dark")
        # bell cupola on the ridge
        cy = (Y0 + Y1 + J) / 2
        base.bounds(-0.5, 0.5, cy - 0.5, cy + 0.5, zr - 0.6, zr + 0.75, "plaster")
        base.bounds(-0.56, 0.56, cy - 0.56, cy + 0.56, zr + 0.62, zr + 0.75, "timber")
        lit.bounds(-0.3, 0.3, cy + 0.5, cy + 0.53, zr + 0.0, zr + 0.5, "lit")
        lit.bounds(0.5, 0.53, cy - 0.3, cy + 0.3, zr + 0.0, zr + 0.5, "lit")
        top = K.hip_roof(base, 0, cy, 1.0, 1.0, zr + 0.75, 1.1, over=0.18, t=0.1, roof="slate", trim="timber",
                         soffit="slate_dark")
        base.cyl((0, cy, top - 0.15), 0.05, 0.75, "gold", sides=4)
        base.ico((0, cy, top + 0.6), 0.12, "gold", sub=1)
        # lanterns under the arcade
        K.hanging_lantern(base, lit, 0.0, Y1 - 0.6, Z1 - 0.05, drop=0.3, mat="iron")
        K.hanging_lantern(base, lit, 0.0, Y0 + 0.9, Z1 - 0.05, drop=0.3, mat="iron")
        # stage 2: stalls and crates under the arcade, flower tubs, banner pennants
        market_stall(ex, -1.6, -0.3, G, w=1.3, rot=0)
        market_stall(ex, 1.6, -0.6, G, w=1.3, cloth=("banner_blue", "plaster"), goods=("flower_pink", "produce_green"),
                     rot=0)
        crate(ex, -0.2, -1.6, G, 0.5, rot=12)
        crate(ex, 0.3, -1.4, G, 0.42, rot=-8)
        barrel(ex, 0.5, 2.4, G, r=0.25, h=0.58)
        for x in (-3.15, 3.15):
            ex.cyl((x, 2.7, G), 0.22, 0.32, "porch_wood", sides=6, r2=0.26)
            K.shrub(ex, x, 2.7, G + 0.28, r=0.3, sub=1)
        K.resident(res, (-0.9, 2.2, G), shirt="produce_green", s=0.62, detail=False)

    # ============================================================== Rare 3: Waterwheel Mill (Green)
    def b_mill_house(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        # stream along the right side, stone banks, plank footbridge at the front
        WX0, WX1 = 1.55, 3.45
        base.bounds(WX0, WX1, -3.55, 3.55, G - 0.06, G + 0.02, "water")
        for x in (WX0 - 0.12, WX1 + 0.12):
            base.bounds(x - 0.12, x + 0.12, -3.55, 3.55, G - 0.02, G + 0.16, "stone_buff_dark")
        for i in range(5):
            base.bounds(WX0 - 0.2, WX1 + 0.2, 2.25 + 0.2 * i, 2.25 + 0.2 * i + 0.17, G + 0.14, G + 0.24, "porch_wood")
        base.bounds(-0.4, 0.4, 0.85, 3.5, G - 0.02, G + 0.04, "cobble")
        # the mill: stone ground floor, timber upper floor, front gable
        X0, X1, Y0, Y1 = -2.6, 1.2, -2.6, 0.85
        Z1, Z2 = 2.5, 5.2
        CX = ((X0 + X1) / 2, 0)
        base.bounds(X0, X1, Y0, Y1, G, Z1, "stone_buff")
        stone_blocks(base, "front", Y1, CX, -1.8, 1.8, G + 0.4, Z1 - 0.3, 2, seed=41)
        stone_blocks(base, "right", X1, (0, (Y0 + Y1) / 2), -1.6, 1.6, G + 0.4, Z1 - 0.3, 2, seed=42)
        quoins(base, X1, Y1, G, Z1 - 0.1, step=0.6, size=(0.45, 0.28), sx=1, sy=1)
        base.bounds(X0 - 0.05, X1 + 0.05, Y0 - 0.05, Y1 + 0.05, Z1, Z2, "plaster")
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + 0.1, Z1 - 0.06, Z1 + 0.1, "timber")
        hw = (X1 - X0) / 2 + 0.05
        for u in (-hw + 0.08, -0.55, 0.55, hw - 0.08):
            timber(base, "front", Y1 + 0.05, CX, u, Z1 + 0.05, u, Z2 - 0.05)
        timber(base, "front", Y1 + 0.05, CX, -hw + 0.1, Z1 + 0.1, -0.6, Z2 - 0.1, t=0.13)
        timber(base, "front", Y1 + 0.05, CX, 0.6, Z2 - 0.1, hw - 0.1, Z1 + 0.1, t=0.13)
        K.window(base, lit, "front", Y1 + 0.05, 0.0, 3.7, 0.62, 0.95, C=CX, frame="timber", style="cross", sill=False,
                 head=False)
        CR = (0, (Y0 + Y1) / 2)
        for u in (-1.0, 0.9):
            timber(base, "right", X1 + 0.05, CR, u, Z1 + 0.05, u, Z2 - 0.05)
        K.window(base, lit, "right", X1 + 0.05, 0.0, 3.7, 0.55, 0.8, C=CR, frame="timber", style="single", sill=False,
                 head=False)
        zr = K.gable_roof(base, CX[0], (Y0 + Y1) / 2, Y1 - Y0 + 0.1, X1 - X0 + 0.1, Z2, 2.75, axis="y", over=0.35,
                          ext=0.32, t=0.22, roof="terracotta", fill="plaster", trim="timber", soffit="terracotta_dark")
        timber(base, "front", Y1 + 0.05, CX, 0.0, Z2 + 0.1, 0.0, zr - 0.4)
        K.window(base, lit, "front", Y1 + 0.05, -0.62, Z2 + 0.7, 0.4, 0.5, C=CX, frame="timber", style="single",
                 sill=False, head=False)
        # hoist beam with a sack
        base.box((CX[0] + 0.6, Y1 + 0.5, zr - 1.05), (0.14, 1.0, 0.14), "timber")
        base.box((CX[0] + 0.6, Y1 + 0.95, zr - 1.55), (0.03, 0.03, 0.9), "iron")
        base.ico((CX[0] + 0.6, Y1 + 0.95, zr - 2.15), 0.22, "plaster", sub=1, scale_=(1, 1, 1.2))
        K.chimney(base, X0 + 0.55, -1.6, 5.6, zr + 0.75, w=0.55, d=0.55, mat="stone_buff", cap="stone_buff_dark",
                  pot=False)
        arch_door(base, lit, "front", Y1, -0.6, G, w=0.95, h=1.85, C=CX, mat="wood_dark")
        arch_window(base, lit, "front", Y1, 0.8, 1.35, 0.5, 0.8, C=CX)
        K.wall_lantern(base, lit, "front", Y1, 0.15, 1.75, C=CX, mat="iron", s=0.9)
        # the water wheel on the right wall (plane YZ), axle into the mill, flume from the back
        WC = Vector((2.35, -0.85, 2.5))
        RR, NS = 2.05, 10
        base.cyl((X1, WC.y, WC.z), 0.16, 1.55, "iron", sides=6, R=rot_xyz(y=90))
        rim = [WC + Vector((0, RR * math.cos(2 * math.pi * i / NS), RR * math.sin(2 * math.pi * i / NS))) for i in range(NS)]
        for i in range(NS):
            beam(base, rim[i], rim[(i + 1) % NS], 0.5, 0.16, "wood_dark")
            mid = (rim[i] + rim[(i + 1) % NS]) / 2
            d = (mid - WC).normalized()
            base.box(mid - d * 0.15, (0.58, 0.08, 0.42), "porch_wood",
                     Matrix.Rotation(math.atan2(d.z, d.y), 3, "X"))
        for i in range(3):
            a = math.pi * i / 3
            p = Vector((0, RR * math.cos(a), RR * math.sin(a)))
            beam(base, WC - p, WC + p, 0.12, 0.12, "wood_dark")
        base.cyl((WC.x - 0.1, WC.y, WC.z), 0.28, 0.3, "iron", sides=6, R=rot_xyz(y=90))
        FZ = WC.z + RR + 0.25
        base.bounds(WC.x - 0.32, WC.x + 0.32, -3.55, WC.y - 0.2, FZ, FZ + 0.12, "porch_wood")
        for x in (WC.x - 0.32, WC.x + 0.32):
            base.bounds(x - 0.04, x + 0.04, -3.55, WC.y - 0.2, FZ + 0.12, FZ + 0.32, "porch_wood")
        base.bounds(WC.x - 0.25, WC.x + 0.25, -3.5, WC.y - 0.25, FZ + 0.12, FZ + 0.18, "water")
        for y in (-3.3, -2.2):
            base.box((WC.x, y, (G + FZ) / 2), (0.14, 0.14, FZ - G), "timber")
        # stage 2 (Green): garden beds, ducks, grass, flour sacks, tree
        K.flower_bed(ex, -3.1, -0.8, 1.5, 1.85, ("flower_pink", "flower_yellow", "flower_lilac"), z=G, n=4,
                     edge="stone_buff_dark")
        for x, y in ((2.45, 1.5),):
            ex.ico((x, y, G + 0.12), 0.16, "trim_white", sub=1, scale_=(1.3, 1, 0.8))
            ex.ico((x + 0.16, y, G + 0.3), 0.09, "trim_white", sub=1)
            ex.box((x + 0.27, y, G + 0.28), (0.1, 0.05, 0.04), "flower_yellow")
        for i, (x, y) in enumerate(((0.85, 1.55),)):
            ex.ico((x, y, G + 0.25), 0.25, "plaster", sub=1, scale_=(1, 1, 1.15), under="stone_buff_light")
        tree(ex, -2.6, 2.85, G, h=2.6, r=0.85)
        K.resident(res, (-0.3, 2.3, G), shirt="produce_green", hat="flower_yellow", s=0.62, detail=False)

    # ============================================================== Legendary 2: Stone Keep (squat, battlements)
    def b_stone_keep(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        X0, X1, Y0, Y1, ZT = -2.6, 2.6, -2.9, 1.0, 9.5
        C = (0, 0)
        base.bounds(-0.75, 0.75, Y1, 3.5, G - 0.02, G + 0.04, "cobble")
        base.bounds(X0 - 0.15, X1 + 0.15, Y0 - 0.15, Y1 + 0.15, G, 1.0, "stone_grey_dark")
        base.bounds(X0, X1, Y0, Y1, 1.0, ZT, "stone_grey")
        for z in (4.0, 7.0):
            K.belt(base, X0, X1, Y0, Y1, z, h=0.16, out=0.06, mat="stone_buff_light")
        stone_blocks(base, "front", Y1, C, -2.3, 2.3, 1.4, 9.0, 6, seed=51, mat="stone_grey_dark")
        stone_blocks(base, "right", X1, (0, (Y0 + Y1) / 2), -1.7, 1.7, 1.4, 9.0, 5, seed=52, mat="stone_grey_dark")
        quoins(base, X1, Y1, 1.0, ZT - 0.4, step=0.95, size=(0.6, 0.34), mat="stone_grey_dark", sx=1, sy=1)
        # corbel course, parapet band, battlements (the keep read)
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + 0.1, ZT - 0.35, ZT, "stone_grey_dark")
        base.bounds(X0 - 0.22, X1 + 0.22, Y0 - 0.22, Y1 + 0.22, ZT, ZT + 0.5, "stone_buff_light")
        battlements(base, X0 - 0.22, X1 + 0.22, Y0 - 0.22, Y1 + 0.22, ZT + 0.5, h=0.6, size=0.5, step=0.9,
                    mat="stone_grey")
        # front: big arched door up a few steps, arched windows on two floors, blue banner in the middle
        arch_door(base, lit, "front", Y1, 0.0, G + 0.5, w=1.25, h=2.3, C=C, mat="wood_dark", surround="stone_buff_light")
        K.porch_steps(base, 0.0, Y1, G + 0.5, w=1.9, n=2, tread=0.3, mat="stone_grey_dark", z_ground=G)
        for u in (-1.55, 1.55):
            arch_window(base, lit, "front", Y1, u, 5.4, 0.62, 1.2, C=C)
            arch_window(base, lit, "front", Y1, u, 2.4, 0.5, 0.9, C=C)
        banner(base, "front", Y1, C, 0.0, 8.7, 0.9, 3.3, cloth="banner_blue")
        CR = (0, (Y0 + Y1) / 2)
        for u in (-0.95, 0.95):
            arch_window(base, lit, "right", X1, u, 5.4, 0.62, 1.2, C=CR)
        slit_window(base, lit, "right", X1, 0.0, 8.0, 0.3, 0.9, C=CR)
        slit_window(base, lit, "left", -X0, 0.0, 5.4, 0.3, 0.9, C=CR)
        slit_window(base, lit, "back", -Y0, 0.0, 5.4, 0.3, 0.9, C=C)
        for u in (-1.4, 1.4):
            K.wall_lantern(base, lit, "front", Y1, u * 0.65, 2.0, C=C, mat="iron")
        # two corbelled corner bartizans with slate cones (front corners) + roof flag
        for sx in (-1, 1):
            round_tower(base, lit, sx * (X1 - 0.05), Y1 - 0.05, 0.62, 7.6, ZT + 1.25, 2.2, wall="stone_grey",
                        roof="slate", sides=8, band="stone_buff_light", windows=((90 + sx * 25, ZT - 0.2),),
                        corbel=0.1, finial="gold", win=(0.26, 0.55))
            base.cyl((sx * (X1 - 0.05), Y1 - 0.05, 6.8), 0.1, 0.8, "stone_grey_dark", sides=8, r2=0.62)
        base.bounds(-0.9, 0.9, -1.8, -0.4, ZT + 0.5, ZT + 1.6, "stone_grey")
        K.hip_roof(base, 0, -1.1, 1.8, 1.4, ZT + 1.6, 0.8, over=0.12, t=0.1, roof="slate", trim="stone_buff_light",
                   soffit="slate_dark")
        flag(base, 0.0, -1.1, ZT + 2.3, 1.95, cloth="banner_blue", size=(1.0, 0.6))
        # stage 2: well, hedges, flower beds, barrels
        well(ex, lit, -2.55, 2.55, G, roof="slate")
        K.hedge(ex, 1.0, 3.3, 2.95, 3.35, G, h=0.5)
        K.flower_bed(ex, 1.0, 2.6, 1.45, 1.8, ("flower_pink", "flower_yellow", "flower_lilac"), z=G, n=3,
                     edge="stone_grey_dark")
        barrel(ex, 3.05, 1.6, G, r=0.24, h=0.55)
        pine(ex, 3.0, -3.0, G, h=2.4, r=0.6)
        K.resident(res, (1.05, 2.3, G), shirt="banner_blue", s=0.62, detail=False)

    # ============================================================== Mythic 1: Wizard Spire
    def b_wizard_spire(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        base.cbox(0.35, 1.9, 2.3, 3.2, G - 0.02, G + 0.04, "cobble", 0.2)
        TX, TY = 0.55, -0.85
        # stage 1: stone drum
        base.cyl((TX, TY, G), 1.95, 0.5, "stone_grey_dark", sides=10)
        base.cyl((TX, TY, G + 0.5), 1.75, 4.2, "stone_grey", sides=10)
        base.cyl((TX, TY, 4.75), 1.85, 0.25, "stone_buff_light", sides=10)
        arch_door(base, lit, "front", TY + 1.72, 0.0, G + 0.5, w=0.95, h=1.95, C=(TX, 0), mat="star_blue_dark",
                  surround="stone_buff_light")
        K.porch_steps(base, TX, TY + 1.95, G + 0.5, w=1.3, n=1, tread=0.32, mat="stone_grey_dark", z_ground=G)
        for ang, v in ((20, 3.0), (160, 3.6), (-60, 3.0)):
            tower_window(base, lit, TX, TY, 1.75, ang, v, 0.4, 0.8)
        # stage 2: buff stone, slightly leaning (friendly crooked), lit windows spiralling up
        C2 = (TX + 0.18, TY + 0.1)
        base.cyl((C2[0], C2[1], 5.0), 1.42, 4.2, "stone_buff", sides=10, r2=1.3)
        base.cyl((C2[0], C2[1], 9.0), 1.55, 0.3, "timber", sides=10)
        for ang, v in ((80, 6.0), (20, 7.4), (130, 8.0)):
            tower_window(base, lit, C2[0], C2[1], 1.36, ang, v, 0.4, 0.85)
        # balcony ring with posts
        base.cyl((C2[0], C2[1], 9.25), 2.0, 0.16, "porch_wood", sides=10)
        for i in range(10):
            a = 2 * math.pi * (i + 0.5) / 10
            base.box((C2[0] + 1.9 * math.cos(a), C2[1] + 1.9 * math.sin(a), 9.65), (0.08, 0.08, 0.65), "timber")
        pts = [Vector((C2[0] + 1.9 * math.cos(2 * math.pi * (i + 0.5) / 10),
                       C2[1] + 1.9 * math.sin(2 * math.pi * (i + 0.5) / 10), 9.98)) for i in range(10)]
        for i in range(10):
            beam(base, pts[i], pts[(i + 1) % 10], 0.08, 0.08, "timber")
        # stage 3: study room, corbelled out, plaster with timber posts and round lit windows
        C3 = (TX + 0.05, TY + 0.02)
        base.cyl((C3[0], C3[1], 9.4), 1.3, 2.4, "plaster", sides=10, r2=1.45)
        for i in range(10):
            a = 2 * math.pi * i / 10
            base.box((C3[0] + 1.37 * math.cos(a), C3[1] + 1.37 * math.sin(a), 10.6), (0.14, 0.14, 2.4), "timber",
                     rot_xyz(z=math.degrees(a)))
        for ang in (90, 18, 162, -54):
            tower_window(base, lit, C3[0], C3[1], 1.4, ang, 10.65, 0.42, 0.62, frame="timber")
        base.cyl((C3[0], C3[1], 11.75), 1.7, 0.18, "gold", sides=10)
        # the star-blue hat: tall skewed cone, gold stars, crescent + star finial
        skew_cone(base, (C3[0], C3[1], 11.9), 1.85, 5.25, "star_blue", sides=10, apex=(-0.45, 0.3), under="star_blue_dark")
        apex = Vector((C3[0] - 0.45, C3[1] + 0.3, 17.15))
        for f, ang, s in ((0.25, 80, 0.32), (0.45, 25, 0.26), (0.62, 120, 0.22), (0.3, -40, 0.28)):
            a = math.radians(ang)
            r = 1.85 * (1 - f) + 0.05
            cx = C3[0] + (-0.45) * f + r * math.cos(a)
            cy = C3[1] + 0.3 * f + r * math.sin(a)
            star(base, (cx, cy, 11.9 + 5.25 * f), s, 0.06, "gold", R=rot_xyz(z=ang - 90) @ rot_xyz(x=70))
        base.cyl(apex - Vector((0, 0, 0.1)), 0.05, 0.55, "gold", sides=4)
        star(base, apex + Vector((0, 0, 0.85)), 0.42, 0.1, "gold", inner=0.45)
        # attached cottage at the base (front left) with a star-blue roof
        CX0, CX1, CY0, CY1 = -3.3, -1.25, -0.3, 1.6
        base.bounds(CX0, CX1, CY0, CY1, G, 2.3, "stone_buff")
        stone_blocks(base, "front", CY1, ((CX0 + CX1) / 2, 0), -0.8, 0.8, 0.6, 2.0, 2, seed=61)
        K.gable_roof(base, (CX0 + CX1) / 2, (CY0 + CY1) / 2, CY1 - CY0, CX1 - CX0, 2.3, 1.4, axis="y", over=0.25, ext=0.25,
                     t=0.16, roof="star_blue", fill="plaster", trim="timber", soffit="star_blue_dark")
        K.window(base, lit, "front", CY1, 0.0, 1.35, 0.6, 0.7, C=((CX0 + CX1) / 2, 0), frame="timber", style="cross",
                 sill=False, head=False)
        K.round_window(base, lit, "front", CY1, 0.0, 2.95, r=0.24, C=((CX0 + CX1) / 2, 0), frame="timber")
        K.chimney(base, CX0 + 0.4, 0.3, 2.5, 4.1, w=0.4, d=0.4, mat="stone_grey", cap="stone_grey_dark", pot=False)
        # lanterns
        K.post_lantern(base, lit, 1.85, 2.7, G, h=1.5, mat="iron")
        K.post_lantern(base, lit, -1.0, 2.7, G, h=1.5, mat="iron")
        # stage 2: telescope on the balcony, herb garden, crystal-blue lanterns, owl post, tree
        ex.cyl((C2[0] + 1.2, C2[1] + 1.0, 9.4), 0.06, 0.6, "iron", sides=4)
        ex.cyl((C2[0] + 1.2, C2[1] + 1.0, 10.0), 0.11, 0.95, "gold", sides=6, R=rot_xyz(x=-50, z=30))
        K.flower_bed(ex, 1.6, 3.3, -3.3, -2.9, ("flower_lilac", "flower_pink", "flower_lilac"), z=G, n=3,
                     edge="stone_grey_dark")
        K.flower_bed(ex, -3.3, -1.9, 2.4, 2.8, ("flower_lilac", "flower_yellow"), z=G, n=3, edge="stone_grey_dark")
        ex.box((2.9, 1.3, G + 0.7), (0.12, 0.12, 1.4), "timber")
        ex.ico((2.9, 1.3, G + 1.6), 0.22, "porch_wood", sub=1, scale_=(1, 1, 1.25))
        for s in (-1, 1):
            ex.box((2.9 + s * 0.08, 1.48, G + 1.68), (0.07, 0.04, 0.07), "flower_yellow")
        pine(ex, -2.8, -2.6, G, h=2.6, r=0.7)
        pine(ex, 3.0, -1.0, G, h=2.0, r=0.55)
        K.resident(res, (TX - 0.4, TY + 2.7, G), shirt="star_blue", hat="star_blue", s=0.62, detail=False)

    # ============================================================== Mythic 2: Gatehouse Castle (see-through gate)
    def b_gatehouse_castle(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        GY0, GY1 = -1.9, 0.7                       # gate block depth
        GX = 1.3                                   # gate block half width
        base.bounds(-0.85, 0.85, -3.55, 3.55, G - 0.02, G + 0.04, "cobble")        # road through the gate
        # gate block: front / back walls with the see-through arch, solid sides, vault
        OW, OH, ZT = 1.7, 3.3, 8.4
        arch_wall(base, "front", GY1, (0, 0), -GX, GX, G, ZT, [(0.0, OW, OH)], "stone_buff", w0=-0.45, w1=0.0,
                  key="stone_buff_light", n=6)
        arch_wall(base, "back", -GY0, (0, 0), -GX, GX, G, ZT, [(0.0, OW, OH)], "stone_buff", w0=-0.45, w1=0.0, n=6)
        for s in (-1, 1):
            x_in, x_out = s * OW / 2, s * GX
            base.bounds(min(x_in, x_out), max(x_in, x_out), GY0 + 0.4, GY1 - 0.4, G, ZT, "stone_buff")
        base.bounds(-OW / 2, OW / 2, GY0 + 0.4, GY1 - 0.4, G + OH, ZT, "stone_buff_dark")
        stone_blocks(base, "front", GY1, (0, 0), -1.2, 1.2, G + OH + 0.6, ZT - 0.6, 3, seed=71)
        # open gate leaves swung inward
        for s in (-1, 1):
            base.box((s * (OW / 2 - 0.12), GY1 - 0.85, G + 1.35), (0.08, 0.72, 2.5), "wood_dark", rot_xyz(z=s * 12))
        # hall above the gate: two lit arched windows, a red banner, corbel band, battlements, copper roof
        for u in (-0.6, 0.6):
            arch_window(base, lit, "front", GY1, u, 5.6, 0.5, 1.0, C=(0, 0))
        base.bounds(-GX - 0.15, GX + 0.15, GY0 - 0.15, GY1 + 0.15, ZT - 0.3, ZT + 0.35, "stone_buff_light")
        battlements(base, -GX - 0.15, GX + 0.15, GY0 - 0.15, GY1 + 0.15, ZT + 0.35, h=0.55, size=0.42, step=0.65,
                    mat="stone_buff", sides=(0, 2))
        zr = K.hip_roof(base, 0, (GY0 + GY1) / 2, 2.0, GY1 - GY0 - 0.5, ZT + 0.35, 2.2, over=0.1, t=0.12, roof="copper",
                        trim="copper_dark", soffit="copper_dark")
        flag(base, 0, (GY0 + GY1) / 2, zr - 0.1, 1.4, cloth="banner_red", size=(0.75, 0.45))
        K.wall_lantern(base, lit, "front", GY1, -1.1, 2.2, mat="iron")
        K.wall_lantern(base, lit, "front", GY1, 1.1, 2.2, mat="iron")
        # twin round towers, tall slate cones
        TY = -0.6
        for s in (-1, 1):
            tx = s * 2.3
            top = round_tower(base, lit, tx, TY, 1.05, G, 11.3, 5.3, wall="stone_buff", roof="slate", sides=10,
                              band="stone_buff_light", windows=((90, 3.0), (90, 6.4), (90 - s * 60, 9.4), (0 if s > 0 else 180, 6.4)),
                              corbel=0.15, finial="gold")
            base.cyl((tx, TY, G), 1.2, 0.8, "stone_buff_dark", sides=10, r2=1.05)
            banner(base, "front", TY + 1.02, (tx, 0), 0.0, 9.0, 0.55, 2.0, cloth="banner_red")
        # curtain-wall stubs to the back with battlements
        for s in (-1, 1):
            x0, x1 = (s * 2.0, s * 2.6) if s > 0 else (s * 2.6, s * 2.0)
            base.bounds(x0, x1, -3.5, TY - 0.9, G, 5.2, "stone_buff")
            battlements(base, x0, x1, -3.5, TY - 0.9, 5.2, h=0.5, size=0.38, step=0.75, mat="stone_buff",
                        sides=(1,) if s > 0 else (3,))
        stone_blocks(base, "right", 2.6, (0, -2.3), -1.0, 1.0, 1.0, 4.6, 2, seed=72)
        # stage 2: flower tubs by the gate, pennant poles, hedges, barrels
        for s in (-1, 1):
            ex.cyl((s * 1.15, 1.35, G), 0.24, 0.35, "porch_wood", sides=6, r2=0.28)
            K.shrub(ex, s * 1.15, 1.35, G + 0.3, r=0.3, sub=1)
            K.hedge(ex, s * 2.5 - 0.7, s * 2.5 + 0.7, 2.9, 3.3, G, h=0.45)
        K.flower_bed(ex, 1.6, 3.3, 1.3, 1.65, ("flower_pink", "flower_yellow", "flower_lilac"), z=G, n=3,
                     edge="stone_buff_dark")
        K.flower_bed(ex, -3.3, -1.6, 1.3, 1.65, ("flower_yellow", "flower_pink", "flower_lilac"), z=G, n=3,
                     edge="stone_buff_dark")
        barrel(ex, -1.3, -2.8, G, r=0.25, h=0.58)
        crate(ex, 1.2, -2.9, G, 0.5, rot=10)
        K.resident(res, (0.3, 2.3, G), shirt="banner_red", hat="gold", s=0.62, detail=False)

    # ============================================================== Celestial: Skyhold Castle (rock base, many towers)
    def b_skyhold_castle(S):
        base, lit, ex, res = S.std()
        K.lot(base)
        RC = (0.0, -0.55)
        P = 3.1                                    # plateau height (the hill)
        # rock base: two tiers + boulders, two tones
        base.cyl((RC[0], RC[1], 0.05), 3.2, P * 0.4, "rock_dark", sides=9, r2=3.12, rot=10)
        base.cyl((RC[0], RC[1], 0.05 + P * 0.4), 3.12, P * 0.35, "rock", sides=9, r2=3.0, rot=30)
        base.cyl((RC[0], RC[1], 0.05 + P * 0.75), 3.0, P * 0.25 - 0.05, "rock_dark", sides=9, r2=2.92, rot=50)
        for i, (x, y, r) in enumerate(((-2.9, 1.2, 0.6), (2.6, -2.6, 0.7), (-2.3, -2.85, 0.65), (3.0, 0.6, 0.5),
                                       (-3.1, -1.4, 0.55))):
            base.ico((x, y, r * 0.76), r, ("rock", "rock_dark")[i % 2], sub=1, scale_=(1.1, 1, 0.75))
        # stairs up the front (along X), landing at the gate
        n = 7
        for i in range(n):
            x = 3.25 - 0.4 * i
            ztop = G + (P - G) * (i + 1) / (n + 1)
            base.bounds(x - 0.42, x, 2.55, 3.35, G - 0.02, ztop, "stone_buff_light" if i % 2 else "stone_buff")
        base.bounds(-0.4, 0.5, 1.9, 3.35, G - 0.02, P, "stone_buff")
        # curtain wall with battlements and the front gate
        WX0, WX1, WY0, WY1, WH = -2.55, 2.55, -3.05, 1.85, P + 2.4
        T = 0.38
        arch_wall(base, "front", WY1, (0, 0), WX0, WX1, P, WH, [(0.2, 0.95, 1.55)], "stone_buff", w0=-T, w1=0.0,
                  key="stone_buff_light")
        base.bounds(WX0, WX1, WY0, WY0 + T, P, WH, "stone_buff")
        base.bounds(WX0, WX0 + T, WY0, WY1, P, WH, "stone_buff")
        base.bounds(WX1 - T, WX1, WY0, WY1, P, WH, "stone_buff")
        base.bounds(WX0 - 0.08, WX1 + 0.08, WY0 - 0.08, WY1 + 0.08, WH - 0.25, WH, "stone_buff_light")
        battlements(base, WX0 - 0.08, WX1 + 0.08, WY0 - 0.08, WY1 + 0.08, WH, h=0.45, size=0.36, step=0.85,
                    mat="stone_buff")
        stone_blocks(base, "front", WY1, (0, 0), -2.3, 2.3, P + 0.3, WH - 0.4, 3, seed=81)
        K.wall_lantern(base, lit, "front", WY1, -0.5, P + 1.3, mat="iron", s=0.9)
        K.wall_lantern(base, lit, "front", WY1, 0.9, P + 1.3, mat="iron", s=0.9)
        # corner towers at four different heights and roofs
        round_tower(base, lit, WX0, WY1, 0.85, P, P + 6.3, 2.7, roof="slate", sides=8,
                    windows=((90, P + 3.6), (160, P + 5.3)), finial="gold")
        round_tower(base, lit, WX1, WY1, 0.72, P, P + 4.3, 2.1, roof="terracotta", sides=8,
                    windows=((90, P + 3.2),), finial="gold")
        round_tower(base, lit, WX0 + 0.25, WY0 + 0.55, 0.9, P, P + 9.6, 3.2, roof="slate", sides=8,
                    windows=((90, P + 6.0), (180, P + 8.4), (20, P + 8.4)), finial="gold")
        sx0, sy0 = WX1 - 0.75, WY0 + 0.75
        base.bounds(sx0 - 0.75, sx0 + 0.75, sy0 - 0.75, sy0 + 0.75, P, P + 7.4, "stone_buff")
        base.bounds(sx0 - 0.9, sx0 + 0.9, sy0 - 0.9, sy0 + 0.9, P + 7.2, P + 7.55, "stone_buff_light")
        zc = K.hip_roof(base, sx0, sy0, 1.8, 1.8, P + 7.55, 2.0, over=0.1, t=0.1, roof="copper", trim="copper_dark",
                        soffit="copper_dark")
        base.cyl((sx0, sy0, zc - 0.1), 0.05, 0.6, "gold", sides=4)
        slit_window(base, lit, "front", sy0 + 0.75, 0.0, P + 5.6, 0.3, 0.8, C=(sx0, 0))
        slit_window(base, lit, "right", sx0 + 0.75, 0.0, P + 5.6, 0.3, 0.8, C=(0, sy0))
        # the central keep: square, corbelled, octagonal lantern stage, tall star-blue spire, star banner
        KX, KY, KW = 0.1, -0.75, 2.6
        KT = 14.6
        base.bounds(KX - KW / 2, KX + KW / 2, KY - KW / 2, KY + KW / 2, P, KT, "stone_buff")
        for z in (P + 4.0, P + 8.0):
            K.belt(base, KX - KW / 2, KX + KW / 2, KY - KW / 2, KY + KW / 2, z, h=0.16, out=0.06, mat="stone_buff_light")
        quoins(base, KX + KW / 2, KY + KW / 2, WH, KT - 0.4, step=0.95, size=(0.55, 0.32), sx=1, sy=1)
        stone_blocks(base, "front", KY + KW / 2, (KX, 0), -1.0, 1.0, WH + 0.5, KT - 1.0, 3, seed=82)
        stone_blocks(base, "right", KX + KW / 2, (0, KY), -1.0, 1.0, WH + 0.5, KT - 1.0, 3, seed=83)
        for v in (P + 5.6, P + 9.4):
            arch_window(base, lit, "front", KY + KW / 2, 0.0, v, 0.62, 1.2, C=(KX, 0))
            arch_window(base, lit, "right", KX + KW / 2, 0.0, v, 0.55, 1.1, C=(0, KY))
        slit_window(base, lit, "back", -(KY - KW / 2), 0.0, P + 9.4, 0.3, 0.9, C=(KX, 0))
        slit_window(base, lit, "left", -(KX - KW / 2), 0.0, P + 9.4, 0.3, 0.9, C=(0, KY))
        for u in (-0.85, 0.85):
            banner(base, "front", KY + KW / 2, (KX, 0), u, KT - 0.7, 0.5, 2.6, cloth="banner_blue")
        base.cyl((KX, KY, KT - 0.35), KW / 2 * 1.414, 0.35, "stone_buff_dark", sides=4, rot=45, r2=(KW / 2 + 0.2) * 1.414)
        base.bounds(KX - KW / 2 - 0.2, KX + KW / 2 + 0.2, KY - KW / 2 - 0.2, KY + KW / 2 + 0.2, KT, KT + 0.45,
                    "stone_buff_light")
        battlements(base, KX - KW / 2 - 0.2, KX + KW / 2 + 0.2, KY - KW / 2 - 0.2, KY + KW / 2 + 0.2, KT + 0.45, h=0.5,
                    size=0.4, step=0.75, mat="stone_buff")
        # octagonal lantern stage with warm windows
        LZ = KT + 0.45
        base.cyl((KX, KY, LZ), 1.0, 2.2, "plaster", sides=8, rot=22.5)
        for i in range(8):
            a = 2 * math.pi * i / 8
            base.box((KX + 1.0 * math.cos(a), KY + 1.0 * math.sin(a), LZ + 1.1), (0.14, 0.14, 2.2), "timber",
                     rot_xyz(z=math.degrees(a)))
        for i in range(4):
            ang = math.degrees(2 * math.pi * (2 * i + 0.5) / 8)
            tower_window(base, lit, KX, KY, 1.0, ang + 0.0, LZ + 1.15, 0.42, 0.95, sides=8, frame="timber")
        base.cyl((KX, KY, LZ + 2.2), 1.3, 0.16, "gold", sides=8, rot=22.5)
        SZ = LZ + 2.36
        base.cone((KX, KY, SZ), 1.3, 4.0, "star_blue", sides=8, rot=22.5, under="star_blue_dark")
        top = SZ + 4.0
        base.cyl((KX, KY, top - 0.3), 0.06, 2.5, "gold", sides=4)
        base.ico((KX, KY, top + 0.05), 0.16, "gold", sub=1)
        base.bounds(KX + 0.05, KX + 1.25, KY - 0.03, KY + 0.03, top + 1.3, top + 2.05, "banner_blue")
        star(base, (KX + 0.65, KY + 0.06, top + 1.67), 0.27, 0.05, "gold")
        star(base, (KX + 0.65, KY - 0.06, top + 1.67), 0.27, 0.05, "gold")
        star(base, (KX, KY, top + 2.75), 0.5, 0.12, "gold", inner=0.45)
        # pennants on the corner towers
        for (x, y, z) in ((WX0, WY1, P + 6.3 + 2.7 + 0.69), (WX0 + 0.25, WY0 + 0.55, P + 9.6 + 3.2 + 0.69)):
            pennant(base, x, y, z - 0.05, L=0.6, H=0.3, mat="banner_red")
        # stage 2: trees on the rock, a little garden inside, flower boxes, barrels
        pine(ex, -3.05, 2.6, G, h=2.4, r=0.6)
        pine(ex, 3.05, -3.1, G, h=2.2, r=0.5)
        tree(ex, 1.6, 0.9, P, h=1.9, r=0.6)
        K.flower_bed(ex, -1.9, -0.6, 0.9, 1.3, ("flower_pink", "flower_yellow", "flower_lilac"), z=P, n=3,
                     edge="stone_buff_dark")
        barrel(ex, 2.85, 2.95, G, r=0.22, h=0.5)
        K.post_lantern(base, lit, 3.3, 2.9, G, h=1.3, mat="iron")
        K.resident(res, (1.8, 2.95, G + (P - G) * 3 / (n + 1)), shirt="banner_blue", hat="gold", s=0.62, detail=False)

    BUILD_FN = {
        "mv_timber_cottage": b_timber_cottage, "mv_cobble_bakery": b_cobble_bakery,
        "mv_blacksmith_forge": b_blacksmith_forge, "mv_market_hall": b_market_hall, "mv_mill_house": b_mill_house,
        "mv_guild_tower": b_guild_tower, "mv_stone_keep": b_stone_keep, "mv_wizard_spire": b_wizard_spire,
        "mv_gatehouse_castle": b_gatehouse_castle, "mv_skyhold_castle": b_skyhold_castle,
    }

    def active_specs(ids=None):
        ids = ids or [b[0] for b in ALL_BUILDINGS if b[0] in BUILD_FN]
        return [b for b in ALL_BUILDINGS if b[0] in ids]

    # -------------------------------------------------------------- build / stats
    FOURSQUARE = ("sb_foursquare", "Craftsman Foursquare", "Home", "Rare", None, 11.0)

    def build(specs, with_ref=False):
        fns = dict(BUILD_FN)
        allspecs = list(specs)
        if with_ref:
            import hac_suburban_rare_v1 as SR   # read-only: only its sb_foursquare builder is used, for scale
            fns["sb_foursquare"] = SR.b_foursquare
            allspecs.append(FOURSQUARE)
        sc, info = K.build_buildings("hac_medieval", allspecs, fns, palette_path=K.PALETTE_PATH)
        return sc, info

    def stats(info, specs):
        st, ok = K.building_stats(info, specs, tag="medieval")
        for bid, name, fam, rar, sig, hmax in specs:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            print("[medieval] %-20s %-9s height %5.2f band %.1f-%.1f %s" % (bid, rar, h, lo, hi,
                                                                           "in band" if lo <= h <= hi else "OUT OF BAND"))
        return st, ok

    # -------------------------------------------------------------- renders
    def persp(bid, path, h, res=(1100, 1300), az=-32.0, elev=26.0, dist=None, night=False, include=None):
        sc = K.new_render_scene("render_close", res, night=night)
        K.tile(sc, 0, 0, 0)
        K.place_copy(sc, bid, 0, 0, 0, include)
        K.persp_camera(sc, (0, 0, h * 0.45), dist or (11.0 + h * 1.25), elev, az, lens=50)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def stitch(paths, out_path):
        import numpy as np
        arrs = []
        for p in paths:
            img = bpy.data.images.load(p, check_existing=False)
            a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(a)
            arrs.append(a.reshape(img.size[1], img.size[0], 4))
            bpy.data.images.remove(img)
        full = np.concatenate(arrs, axis=1)
        out = bpy.data.images.new("stitch", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = out_path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        for p in paths:
            os.remove(p)
        return out_path

    def phase1_renders(tag, h):
        bid = "mv_guild_tower"
        out = {}
        base = os.path.join(EVID, "art_medieval_%s" % tag)
        # alone: front-left 3/4, front-right 3/4, back 3/4 (stitched)
        tmp = [persp(bid, base + "_t%d.png" % i, h, az=az) for i, az in enumerate((-32.0, 35.0, 150.0))]
        out["alone"] = stitch(tmp, base + ".png")
        # game camera distance (about 45 studs, high 3/4), with lights-off 0-star copy beside it
        tmp = [persp(bid, base + "_g0.png", h, res=(900, 700), az=-30.0, elev=40.0, dist=45.0),
               persp(bid, base + "_g1.png", h, res=(900, 700), az=-30.0, elev=40.0, dist=45.0, include={"Base"})]
        out["game"] = stitch(tmp, base + "_game.png")
        # scale: next to sb_foursquare (suburban Rare), line-up camera
        out["scale"] = K.render_lineup([("sb_foursquare", "Craftsman Foursquare\n(suburban Rare)"),
                                        ("mv_guild_tower", "Guild Tower\nLegendary")],
                                       base + "_scale.png", spacing=9.6, rz=32.0, elev=24.0, res=(1500, 1250),
                                       zc=7.0, ortho=24.0)
        out["dusk"] = persp(bid, base + "_dusk.png", h, res=(900, 1100), night=True)
        return out

    ELEV, RZ = 28.0, 32.0

    def lineup(path, specs, include=None, silhouette=False, res=(5200, 2150), spacing=9.6):
        n = len(specs)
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
        for i, (bid, name, fam, rar, sig, hmax) in enumerate(specs):
            x = xs[n - 1 - i]
            if not silhouette:
                K.tile(sc, x, 0, RZ)
            K.place_copy(sc, bid, x, 0, RZ, include)
            K.label(sc, "%s\n%s" % (name, rar), x, 8.4, ELEV, 0.78, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 10.6, ELEV, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def downscale(src, dst, width):
        img = bpy.data.images.load(src, check_existing=False)
        w, h = img.size
        img.scale(width, max(1, int(round(h * width / w))))
        img.filepath_raw = dst
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    def renders(tag, specs):
        p = os.path.join(EVID, "art_medieval_%s.png" % tag)
        lineup(p, specs)
        K.greyscale_copy(p, os.path.join(EVID, "art_medieval_%s_grey.png" % tag))
        downscale(p, os.path.join(EVID, "art_medieval_%s_1200.png" % tag), 1200)
        lineup(os.path.join(EVID, "art_medieval_%s_silhouette.png" % tag), specs, silhouette=True)
        lineup(os.path.join(EVID, "art_medieval_%s_0stars.png" % tag), specs, include={"Base"})
        return p

    def closeups(bids, path, heights, night=False):
        tmp = [persp(bid, os.path.splitext(path)[0] + "_tmp_%s.png" % bid, heights[bid], res=(800, 1000), night=night)
               for bid in bids]
        return stitch(tmp, path)

    def tidy_and_save():
        for sc in list(bpy.data.scenes):
            if sc.name != "hac_medieval":
                bpy.data.scenes.remove(sc)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    def main(mode, arg=None):
        if mode == "phase1":
            specs = active_specs(PHASE1_IDS)
            sc, info = build(specs, with_ref=True)
        else:
            specs = active_specs()
            sc, info = build(specs, with_ref=(mode == "all"))
        st, ok = stats(info, specs)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "ok", "inBand")}
                                      for b in st}}
        heights = {b: st[b]["height"] for b in st}
        if mode == "stats":
            return result
        if mode == "lineup":
            result["renders"] = renders(arg or "lineup", specs)
            return result
        if mode == "close":
            ids = arg.split(",") if arg else [b[0] for b in specs]
            result["close"] = closeups(ids, os.path.join(EVID, "art_medieval_close_%s.png" % "_".join(
                i.replace("mv_", "")[:6] for i in ids)), heights)
            return result
        assert ok, "a building is over budget / envelope"
        K.export_set(sc, specs, info, EXPORT, BUILD_JSON, "art/blender/hac_medieval_v1.py")
        convert()
        if mode == "phase1":
            result["renders"] = phase1_renders(arg or "phase1", heights["mv_guild_tower"])
            return result
        # all: renders + .blend
        result["renders"] = renders("lineup_final", specs)
        ids = [b[0] for b in specs]
        result["close"] = [closeups(ids[:5], os.path.join(EVID, "art_medieval_close_a.png"), heights),
                           closeups(ids[5:], os.path.join(EVID, "art_medieval_close_b.png"), heights),
                           closeups(ids[5:], os.path.join(EVID, "art_medieval_close_b_dusk.png"), heights, night=True)]
        result["scale"] = K.render_lineup([("sb_foursquare", "Craftsman Foursquare\n(suburban Rare)")]
                                          + [(b[0], "%s\n%s" % (b[1], b[3])) for b in specs if b[3] in ("Common", "Rare")
                                             and b[0] in ("mv_timber_cottage", "mv_blacksmith_forge")]
                                          + [("mv_skyhold_castle", "Skyhold Castle\nCelestial")],
                                          os.path.join(EVID, "art_medieval_scale_final.png"), spacing=9.6, rz=32.0,
                                          elev=24.0, res=(2200, 1500), zc=11.0, ortho=40.0)
        bpy.data.collections.remove(bpy.data.collections["sb_foursquare"], do_unlink=True)
        tidy_and_save()
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked) then the medieval manifest +
    studio/MedievalManifest.luau"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="medieval")
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = "medieval"
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/medieval_v1/rbxmesh/*.mesh + art/export/medieval_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/medieval_v1/ (one flat folder)")
    m["order"] = [b[0] for b in ALL_BUILDINGS if b[0] in m["buildings"]]
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = "medieval"
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_medieval_v1.py from art/export/medieval_v1/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh listed in the manifest (kit check) + medieval extras: envelope, bands, files, Luau sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT, "manifest format"
    assert set(m["buildings"]) == {b[0] for b in ALL_BUILDINGS}, "manifest must hold all ten mv_* ids"
    specs = {b[0]: b for b in ALL_BUILDINGS}
    for bid, b in m["buildings"].items():
        _, name, fam, rar, sig, hmax = specs[bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig, bid
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        blo, bhi = BANDS[rar]
        assert blo - 1e-3 <= hi[1] <= bhi + 1e-3, (bid, "height band", hi[1], BANDS[rar])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert b["parts"] == 4 and {o["group"] for o in b["objects"].values()} == set(K.Parts.ROLES
                                                                                     if IN_BLENDER else
                                                                                     ["Base", "stage1_lights",
                                                                                      "stage2_extras",
                                                                                      "stage3_resident"]), (bid, "parts")
        print("  %-20s %-9s height %5.2f / %4.1f  band %s" % (bid, rar, hi[1], hmax, BANDS[rar]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/MedievalManifest.luau out of sync with manifest.json"
    print("[medieval] check OK: %d meshes, manifest + Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        MODE = _argv[0] if _argv else "all"
        RESULT = main(MODE, _argv[1] if len(_argv) > 1 else None)
        print("[medieval] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
