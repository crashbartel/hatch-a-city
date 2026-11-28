"""Hatch a City - Cyberpunk set v2 (M14 Part 4, art batch BB; contract docs/M14_PART4_CONTRACT.md 5b, list
docs/m14/D2_new_buildings_list.md). Report: docs/m14/BB_building_art_cyberpunk_artdeco.md.

New buildings (ids FIXED by the lead; round 1 built the first one, round 2 the rest):
  cy_vending_nook   Vending Nook   Shop (Shop)   Common   low dark alcove of six vending machines (cyan / magenta
                                                          fronts) under a cantilever canopy; a tall can-shaped sign
                                                          on a pylon is the hero piece and the height
  round 2 (worker BB2):
  cy_neon_grove     Neon Grove        Park (Green)  Common  three dark raised planter beds (lawn tops) around a path of
                                                            violet tiles with cyan seams; three round trees on glowing
                                                            collars, two bushes, bench; perch with a robot bird
  cy_robo_repair    Robo Repair Shop  Shop          Rare    two-storey workshop, open bay (rolled-up door, hazard
                                                            stripes) with a friendly robot on a lift; magenta gear sign
                                                            on a pylon is the height; robot arm on the roof (extras)
  cy_glow_garden    Glow Garden       Park (Green)  Rare    three terraces stepping up, giant mushroom lamps, ferns;
                                                            a glowing flower arch on the top terrace is the height

Pipeline: imports art/blender/hac_cyberpunk_v1.py READ-ONLY (it re-points the shared kit hac_suburban_kit.py to the
cyberpunk palette and gives the cyberpunk helpers); neither file is edited. This file re-points the kit's export
globals to art/export/cyberpunk_v2/ (prefix rbxasset://HAC/cyberpunk_v2/). The palette is byte-identical to the v1
PNG (asserted), so the v2 manifest's `texture` points at the SHIPPED v1 palette and no shipped v1 file is written.
Same conventions as v1: front = Blender +Y (Roblox -Z), origin bottom centre, footprint <= 7.4, four parts (Base,
stage1_lights = lit_cyan only, stage2_extras, stage3_resident), no Anim parts.

Run HEADLESS only (several workers share the machine):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_cyberpunk_v2.py -- <mode>
Modes: stats     build + stats only
       renders   build + stats + evidence renders (no export)
       all       build, export OBJ/FBX, convert .mesh v2.00 + self-check, manifest + studio/CyberpunkManifestV2.luau,
                 evidence renders
Plain Python 3:
  python art/blender/hac_cyberpunk_v2.py --check   re-read every v2 .mesh and re-assert budgets / parts / Luau sync
"""
import os, sys, json, math

sys.dont_write_bytecode = True          # never rewrite __pycache__ entries of the v1 scripts
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_cyberpunk_v1 as V1          # noqa: E402  read-only: palette + helpers + reference builders
K = V1.K

THEME = "cyberpunk"
EXPORT = os.path.join(PROJ, "art", "export", "cyberpunk_v2")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "BB")
SCRATCH = os.path.join(PROJ, "BB2_scratch")   # round 2 (round 1 used BB_scratch)
LUAU = os.path.join(PROJ, "studio", "CyberpunkManifestV2.luau")
BUILD_JSON = "cyberpunk_v2_build.json"
MANIFEST = "manifest.json"
MESH_PREFIX = "rbxasset://HAC/cyberpunk_v2/"
V1_PALETTE = os.path.join(PROJ, "art", "export", "cyberpunk_v1", V1.PALETTE_FILE)
TEXTURE = MESH_PREFIX + V1.PALETTE_FILE              # director ruling (round 2): the v2 set owns its palette
PALETTE_COPY = os.path.join(EXPORT, V1.PALETTE_FILE)   # = an unchanged byte copy of the shipped v1 palette
FORMAT = "hac-cyberpunk-v2/1"

K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.PALETTE_PATH = os.path.join(SCRATCH, "cyberpunk_v2_palette_check.png")   # written by the kit, compared to v1

NEW = [
    # id, name, family, rarity, signature, max height  (= D2 list, contract 5b)
    ("cy_vending_nook", "Vending Nook", "Shop", "Common", None, 8.0),
    # round 2 (worker BB2)
    ("cy_neon_grove", "Neon Grove", "Green", "Common", None, 8.0),
    ("cy_robo_repair", "Robo Repair Shop", "Shop", "Rare", None, 11.0),
    ("cy_glow_garden", "Glow Garden", "Green", "Rare", None, 11.0),
]
R2_IDS = ["cy_neon_grove", "cy_robo_repair", "cy_glow_garden"]
IDS = [b[0] for b in NEW]
BANDS = V1.BANDS
# comparison sheet: two of the same rarity, one house, one of the next rarity up (built by the v1 generator, read-only)
REFS = {
    "cy_vending_nook": ["cy_noodle_bar", "cy_arcade_corner", "cy_capsule_flat", "cy_holo_market"],
}
# round-2 theme sheet: the four new buildings beside three shipped ones (a Common Shop, a Common Home, a Rare Shop)
SHEET_REFS = ["cy_noodle_bar", "cy_capsule_flat", "cy_holo_market"]
V1_SPEC = {b[0]: b for b in V1.BUILDINGS}
# theme averages measured from art/export/cyberpunk_v1/manifest.json (shipped meshes)
AVG = {"Common": (1276 + 1272 + 1080) / 3.0, "Rare": (1568 + 1564 + 1408) / 3.0}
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
    beam, ribbon, dslab, disc = V1.beam, V1.ribbon, V1.dslab, V1.disc
    bollard, bench, planter, roof_unit, plaza = V1.bollard, V1.bench, V1.planter, V1.roof_unit, V1.plaza

    # ============================================================== Common Shop: Vending Nook
    def b_vending_nook(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        # pavement stripes in front of the alcove + cyan kerb marks
        for i in range(3):
            y = 2.05 + 0.45 * i
            base.bounds(-2.7, 1.5, y, y + 0.18, G - 0.02, G + 0.03, "cy_pave_light")
        # the alcove: low dark back block, two side fins, a pale floor
        BX0, BX1, BY0, BY1, BZ = -3.35, 2.15, -3.1, -0.95, 3.4
        base.bounds(BX0, BX1, BY0, BY1, G, BZ, "cy_charcoal")
        for x0, x1 in ((-3.35, -3.0), (1.8, 2.15)):
            base.bounds(x0, x1, BY1, 1.05, G, BZ, "cy_navy")
            base.bounds(x0 - 0.02, x1 + 0.02, 0.93, 1.07, G + 0.3, BZ - 0.15, "cy_cyan")     # bright fin edge
        base.bounds(-3.0, 1.8, BY1, 1.05, G - 0.02, G + 0.04, "cy_pave_light")
        # six vending machines (front faces +Y), alternating cyan / magenta fronts, lit displays
        W = 0.8
        for i in range(6):
            x0 = -3.0 + W * i
            xc = x0 + W / 2
            front = ("cy_cyan", "cy_magenta")[i % 2]
            base.bounds(x0 + 0.03, x0 + W - 0.03, -0.95, -0.2, G + 0.04, G + 2.4, ("cy_indigo", "cy_slate")[i % 2])
            base.bounds(x0 + 0.06, x0 + W - 0.06, -0.2, -0.12, G + 0.2, G + 2.3, front)
            base.bounds(xc - 0.27, xc + 0.13, -0.13, -0.08, G + 1.0, G + 2.05, "cy_glass")
            lit.bounds(xc - 0.25, xc + 0.11, -0.09, -0.05, G + 1.03, G + 2.02, "lit_cyan")
            base.bounds(xc + 0.18, xc + 0.31, -0.13, -0.07, G + 0.35, G + 1.95, "cy_indigo")   # buttons + slot
        # cantilever canopy over the alcove: dark slab, magenta lip, steel posts, cyan strip light underneath
        # (a short brim: a deep canopy hid the machine fronts from the game's high camera)
        beam(base, (-0.6, BY1 - 0.1, BZ + 0.05), (-0.6, 0.85, BZ - 0.12), 5.9, 0.14, "cy_indigo")
        base.bounds(-3.55, 2.35, 0.78, 0.94, BZ - 0.4, BZ - 0.05, "cy_magenta")
        lit.bounds(-2.95, 1.75, 0.45, 0.58, BZ - 0.32, BZ - 0.26, "lit_cyan")
        roof_unit(base, -2.2, -2.2, BZ, w=0.9, d=0.7, h=0.4)
        # left wall: abstract pixel panel (no text) so the near side is not blank
        R, at = facade("left", 3.35, (0, -1.0))
        base.box(at(0.0, 0.03, 2.1), (1.5, 0.08, 1.2), "cy_violet", R)
        base.box(at(-0.3, 0.08, 2.25), (0.42, 0.06, 0.42), "cy_yellow", R)
        base.box(at(0.25, 0.08, 1.9), (0.42, 0.06, 0.42), "cy_cyan", R)
        # HERO: can-shaped sign on a pylon at the right, the building's height
        CX, CY = 2.82, -0.3
        base.bounds(2.55, 3.1, -0.6, 0.0, G, 4.45, "cy_navy")
        base.bounds(2.66, 2.99, -0.02, 0.04, G + 0.3, 4.3, "cy_cyan")
        CZ0, CH = 4.45, 2.55
        base.cyl((CX, CY, CZ0), 0.66, 0.16, "cy_steel", sides=10, r2=0.78)                  # lower rim
        base.cyl((CX, CY, CZ0 + 0.16), 0.78, CH - 0.32, "cy_magenta", sides=10)            # can body
        base.cyl((CX, CY, CZ0 + 0.95), 0.8, 0.42, "cy_yellow", sides=10)                   # label band
        base.cyl((CX, CY, CZ0 + CH - 0.16), 0.78, 0.16, "cy_steel", sides=10, r2=0.62)     # top rim
        base.box((CX - 0.12, CY + 0.1, CZ0 + CH + 0.02), (0.36, 0.22, 0.05), "cy_steel")   # pull tab
        for z in (CZ0 + 0.55, CZ0 + 1.75):                                                 # neon rings
            lit.cyl((CX, CY, z), 0.82, 0.1, "lit_cyan", sides=10)
        beam(base, (CX + 0.25, CY, CZ0 + CH - 0.1), (CX + 0.25, CY, CZ0 + CH + 0.7), 0.12, 0.12, "cy_cyan")   # straw
        beam(base, (CX + 0.25, CY, CZ0 + CH + 0.64), (CX - 0.15, CY, CZ0 + CH + 0.84), 0.12, 0.12, "cy_cyan")
        # stage 2: crates, bench, bin, bollards
        for i, (x, y, z) in enumerate(((-3.0, 2.2, 0.0), (-2.45, 2.25, 0.0), (-2.75, 2.22, 0.5))):
            ex.bounds(x - 0.25, x + 0.25, y - 0.25, y + 0.25, G + z, G + z + 0.48, ("cy_slate", "cy_steel")[i % 2])
        ex.bounds(-2.6, -2.2, 2.0, 2.45, G + 0.98, G + 1.02, "cy_magenta")
        bench(ex, 0.5, 2.85)
        ex.cyl((1.75, 2.3, G), 0.24, 0.7, "cy_violet", sides=6)
        ex.cyl((1.75, 2.3, G + 0.7), 0.27, 0.08, "cy_cyan", sides=6)
        for x in (-1.6, 3.2):
            bollard(ex, x, 3.2)
        # stage 3: customer with a drink
        rp = Vector((-1.0, 1.55, G))
        K.resident(res, tuple(rp), shirt="cy_violet", s=0.62)
        res.cyl(tuple(rp + Vector((0.42, 0.02, 0.98))), 0.07, 0.17, "cy_magenta", sides=6)

    # ============================================================== ROUND 2 (worker BB2)
    def glow_collar(base, lit, x, y, z, r=0.42):
        """dark ring + glowing cyan collar at a tree foot (the collar is the lights piece)"""
        base.cyl((x, y, z), r, 0.14, "cy_indigo", sides=8)
        lit.cyl((x, y, z + 0.14), r - 0.08, 0.07, "lit_cyan", sides=8)

    def raised_bed(base, x0, x1, y0, y1, h, lip_front="cy_cyan", lip_side=None, side_x=None):
        """dark raised planter with a lawn top and a bright lip strip on its street face (and optionally a side)"""
        base.bounds(x0, x1, y0, y1, G, G + h, "cy_charcoal")
        base.bounds(x0 + 0.1, x1 - 0.1, y0 + 0.1, y1 - 0.1, G + h, G + h + 0.08, "lawn")
        if lip_front:
            base.bounds(x0, x1, y1 - 0.02, y1 + 0.05, G + h - 0.2, G + h - 0.1, lip_front)
        if lip_side:
            base.bounds(side_x - 0.04, side_x + 0.04, y0, y1, G + h - 0.2, G + h - 0.1, lip_side)
        return G + h + 0.08

    # -------------------------------------------------------------- Common Park: Neon Grove
    def b_neon_grove(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        # three raised dark planter beds (lawn tops) around an entrance path; more than half the plate is green
        zb = raised_bed(base, -3.3, 3.3, -3.3, -0.6, 0.45)
        raised_bed(base, -3.3, -0.85, -0.6, 2.5, 0.45, lip_side="cy_violet", side_x=-0.85)
        raised_bed(base, 0.85, 3.3, -0.6, 2.5, 0.45, lip_side="cy_violet", side_x=0.85)
        # violet path tiles with a glowing cyan seam each
        for y in (3.0, 2.2, 1.4, 0.6):
            base.bounds(-0.6, 0.6, y - 0.3, y + 0.3, G - 0.02, G + 0.05, "cy_violet")
            lit.bounds(-0.42, 0.42, y - 0.05, y + 0.05, G + 0.05, G + 0.08, "lit_cyan")
        # three round trees on glowing collars (the big one is the height) + two bushes
        for x, y, h, r in ((-1.85, -1.9, 4.6, 1.45), (2.0, -1.95, 3.9, 1.25), (2.15, 1.3, 3.0, 0.95)):
            glow_collar(base, lit, x, y, zb)
            K.small_tree(base, x, y, zb, h=h, r=r)
        for x, y, r in ((-2.55, 1.95, 0.5), (-1.55, -0.05, 0.42)):
            K.shrub(base, x, y, zb, r=r, sub=1)
        # bench at the end of the path, two short light posts at the entrance
        bench(base, 0.0, -0.25)
        for sx in (-1, 1):
            base.cyl((sx * 1.15, 3.05, G), 0.08, 1.45, "cy_steel", sides=6)
            lit.bounds(sx * 1.15 - 0.13, sx * 1.15 + 0.13, 2.92, 3.18, G + 1.45, G + 1.85, "lit_cyan")
            base.bounds(sx * 1.15 - 0.17, sx * 1.15 + 0.17, 2.88, 3.22, G + 1.85, G + 1.95, "cy_indigo")
        # stage 2: a small perch with a friendly robot bird, two bollards
        PX, PY = -2.0, 0.85
        ex.cyl((PX, PY, zb), 0.05, 1.15, "cy_steel", sides=4)
        beam(ex, (PX - 0.42, PY, zb + 1.15), (PX + 0.42, PY, zb + 1.15), 0.08, 0.08, "cy_steel")
        bz = zb + 1.19
        ex.ico((PX, PY, bz + 0.2), 0.22, "cy_magenta", sub=1, scale_=(1.0, 1.25, 0.95))
        ex.bounds(PX - 0.13, PX + 0.13, PY + 0.12, PY + 0.38, bz + 0.3, bz + 0.56, "cy_steel")          # head
        ex.bounds(PX - 0.09, PX + 0.09, PY + 0.37, PY + 0.41, bz + 0.42, bz + 0.49, "cy_cyan")          # visor eye
        ex.cone((PX, PY + 0.39, bz + 0.37), 0.06, 0.18, "cy_yellow", sides=4, R=rot_xyz(x=-90))     # beak
        ex.box((PX, PY - 0.3, bz + 0.3), (0.08, 0.3, 0.06), "cy_violet", rot_xyz(x=-30))           # tail
        ex.cyl((PX, PY + 0.25, bz + 0.56), 0.02, 0.2, "cy_steel", sides=4)                          # antenna
        ex.ico((PX, PY + 0.25, bz + 0.8), 0.06, "cy_cyan", sub=1)
        for sx in (-1, 1):
            bollard(ex, sx * 3.2, 3.2)
        # stage 3: visitor on the path
        K.resident(res, (0.3, 1.8, G), shirt="cy_cyan", s=0.62)

    # -------------------------------------------------------------- Rare Shop: Robo Repair Shop
    def b_robo_repair(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        X0, X1, Y0, Y1, Z1, ZT = -3.25, 1.85, -3.2, 0.7, 3.8, 6.5
        # ground floor: open repair bay (roll door rolled up), dark side walls + back wall
        base.bounds(X0, X1, Y0, Y0 + 0.3, G, Z1, "cy_charcoal")
        base.bounds(X0, X0 + 0.35, Y0, Y1, G, Z1, "cy_charcoal")
        base.bounds(X1 - 0.35, X1, Y0, Y1, G, Z1, "cy_charcoal")
        base.bounds(X0 + 0.35, X1 - 0.35, Y0 + 0.3, Y1, G - 0.02, G + 0.04, "cy_slate")
        lit.bounds(X0 + 0.55, X1 - 0.55, Y0 + 0.3, Y0 + 0.36, G + 0.5, Z1 - 0.45, "lit_cyan")      # glowing bay wall
        lit.bounds(X0 + 0.55, X1 - 0.55, 0.15, 0.3, Z1 - 0.1, Z1 - 0.03, "lit_cyan")              # ceiling strip
        base.cyl((X0 + 0.35, Y1 - 0.22, Z1 - 0.28), 0.27, X1 - X0 - 0.7, "cy_steel", sides=8, R=rot_xyz(y=90))
        # yellow / dark hazard stripes on both door posts and along the bay mouth
        for xp in (X0 + 0.175, X1 - 0.175):
            for k in range(4):
                z0 = G + 0.15 + 0.78 * k
                base.bounds(xp - 0.2, xp + 0.2, Y1 - 0.02, Y1 + 0.05, z0, z0 + 0.42, "cy_yellow")
        for k in range(6):
            x0 = X0 + 0.45 + 0.78 * k
            base.bounds(x0, x0 + 0.4, Y1 + 0.02, Y1 + 0.32, G - 0.02, G + 0.05, "cy_yellow")
        # two-post lift with a friendly robot on it
        LX0, LX1, LY = -2.45, 0.95, -0.35
        for x in (LX0, LX1):
            base.bounds(x - 0.14, x + 0.14, LY - 0.74, LY - 0.46, G, 2.9, "cy_yellow")
        base.bounds(LX0 + 0.15, LX1 - 0.15, LY - 0.7, LY + 0.6, G + 0.45, G + 0.59, "cy_steel")
        RX, RZ = -0.75, G + 0.59
        for dx in (-0.2, 0.2):
            base.bounds(RX + dx - 0.12, RX + dx + 0.12, LY - 0.12, LY + 0.12, RZ, RZ + 0.45, "cy_steel")
        base.cbox(RX, LY, 1.05, 0.75, RZ + 0.45, RZ + 1.25, "cy_cyan_dark", c=0.18)
        base.bounds(RX - 0.2, RX + 0.2, LY + 0.36, LY + 0.42, RZ + 0.7, RZ + 1.0, "cy_yellow")       # chest light
        base.cbox(RX, LY, 0.85, 0.65, RZ + 1.32, RZ + 1.88, "cy_steel", c=0.14)
        base.bounds(RX - 0.3, RX + 0.3, LY + 0.3, LY + 0.34, RZ + 1.45, RZ + 1.78, "cy_indigo")      # face screen
        for dx in (-0.15, 0.15):
            lit.bounds(RX + dx - 0.07, RX + dx + 0.07, LY + 0.33, LY + 0.37, RZ + 1.55, RZ + 1.69, "lit_cyan")
        base.cyl((RX, LY, RZ + 1.88), 0.03, 0.3, "cy_steel", sides=4)
        base.ico((RX, LY, RZ + 2.24), 0.09, "cy_magenta", sub=1)
        base.box((RX - 0.62, LY, RZ + 0.85), (0.16, 0.16, 0.62), "cy_steel", rot_xyz(y=-15))
        base.box((RX + 0.7, LY, RZ + 1.4), (0.16, 0.16, 0.62), "cy_steel", rot_xyz(y=40))       # waving arm
        # upper floor: yellow-edged slab, navy block with ribbon windows, magenta-edged roof slab
        dslab(base, X0, X1, Y0, Y1, Z1, Z1 + 0.3, "cy_yellow", out=0.1)
        UX0, UX1, UY0, UY1 = X0 + 0.15, X1 - 0.15, Y0 + 0.15, Y1 - 0.35
        base.bounds(UX0, UX1, UY0, UY1, Z1 + 0.3, ZT, "cy_navy")
        ribbon(base, lit, "front", UY1, (0, 0), -2.55, -0.05, Z1 + 0.95, Z1 + 2.0, 3)
        ribbon(base, lit, "left", -UX0, (0, (UY0 + UY1) / 2), -1.1, 1.1, Z1 + 0.95, Z1 + 2.0, 2)
        dslab(base, UX0, UX1, UY0, UY1, ZT, ZT + 0.25, "cy_magenta", out=0.1)
        roof_unit(base, 0.6, -2.2, ZT + 0.25)
        # left ground wall: abstract board with a cog disc and bars (no text)
        V1.holo_board(base, "left", -X0, (0, (Y0 + Y1) / 2), 0.2, 1.9, 2.0, 1.4, frame="cy_cyan", out=0.12,
                   shapes=(("disc", -0.45, 0.0, 0.38, 0, "cy_magenta"), ("bar", 0.45, 0.2, 0.6, 0.18, "cy_yellow"),
                           ("bar", 0.45, -0.2, 0.6, 0.18, "cy_violet")))
        # HERO: magenta gear sign on a navy pylon at the front right (the height)
        PX = 2.4
        base.bounds(PX - 0.3, PX + 0.3, -0.75, -0.15, G, 7.2, "cy_navy")
        base.bounds(PX - 0.09, PX + 0.09, -0.17, -0.11, G + 0.4, 7.0, "cy_cyan")
        GX, GY, GZ, GR = 2.25, -0.12, 8.05, 0.92
        disc(base, (GX, GY, GZ), GR, 0.22, "cy_magenta", n=12, rot=15)
        for k in range(8):
            a = 2 * math.pi * k / 8
            base.box((GX + (GR + 0.1) * math.cos(a), GY + 0.11, GZ + (GR + 0.1) * math.sin(a)), (0.34, 0.22, 0.3),
                     "cy_magenta", rot_xyz(y=-math.degrees(a)))
        disc(base, (GX, GY + 0.22, GZ), 0.52, 0.07, "cy_indigo", n=8)
        disc(lit, (GX, GY + 0.29, GZ), 0.34, 0.05, "lit_cyan", n=8)
        # stage 2: robot arm on the roof, part crates and a tyre stack by the bay
        AX, AY, AZ = -1.7, -1.7, ZT + 0.25
        ex.cyl((AX, AY, AZ), 0.36, 0.25, "cy_yellow", sides=8)
        j1, j2 = Vector((AX + 0.35, AY + 0.2, AZ + 1.35)), Vector((AX + 1.25, AY + 0.6, AZ + 0.95))
        beam(ex, (AX, AY, AZ + 0.2), j1, 0.2, 0.2, "cy_yellow")
        ex.ico(tuple(j1), 0.17, "cy_indigo", sub=1)
        beam(ex, j1, j2, 0.16, 0.16, "cy_yellow")
        for dz in (-0.12, 0.12):
            ex.box(tuple(j2 + Vector((0.12, 0.0, dz))), (0.24, 0.1, 0.07), "cy_steel")
        for i, (x, y, z) in enumerate(((-2.9, 2.35, 0.0), (-2.35, 2.4, 0.0), (-2.62, 2.38, 0.48))):
            ex.bounds(x - 0.25, x + 0.25, y - 0.25, y + 0.25, G + z, G + z + 0.46, ("cy_slate", "cy_violet")[i % 2])
        for k in range(2):
            ex.cyl((2.9, 2.5, G + 0.24 * k), 0.36, 0.22, "cy_indigo", sides=8)
        bollard(ex, 3.2, 1.2)
        # stage 3: mechanic with a cap and a wrench
        mp = Vector((0.55, 1.75, G))
        K.resident(res, tuple(mp), shirt="cy_yellow", hat="cy_indigo", s=0.62)
        res.box(tuple(mp + Vector((-0.24, 0.05, 0.42))), (0.06, 0.06, 0.38), "cy_steel")

    # -------------------------------------------------------------- Rare Park: Glow Garden
    def fern(b, x, y, z, n=5, h=0.85, r=0.16, rot=0.0):
        for k in range(n):
            a = rot + 360.0 * k / n
            b.cone((x, y, z), r, h, ("hedge", "leaf_dark")[k % 2], sides=3, R=rot_xyz(z=a) @ rot_xyz(y=38))

    def mushroom(base, lit, x, y, z, h, r, cap):
        base.cyl((x, y, z), 0.17 * r / 0.8, h, "cy_pave_light", sides=6, r2=0.12 * r / 0.8)
        lit.cyl((x, y, z + h - 0.1), r * 0.88, 0.1, "lit_cyan", sides=8)               # glowing gills
        base.cone((x, y, z + h), r, r * 0.75, cap, sides=8, rot=22.5)
        base.ico((x + r * 0.35, y + r * 0.3, z + h + r * 0.32), r * 0.14, "trim_white", sub=1)

    def b_glow_garden(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        # three dark terraces stepping up towards the back, lawn tops, bright lips (more than half is green)
        z1 = raised_bed(base, -3.3, 3.3, 0.1, 1.75, 0.35, lip_front="cy_violet")
        z2 = raised_bed(base, -3.3, 3.3, -1.5, 0.1, 0.8, lip_front="cy_cyan")
        z3 = raised_bed(base, -3.3, 3.3, -3.3, -1.5, 1.25, lip_front="cy_magenta")
        # centre steps up the terraces + two front tiles
        for y0, y1, zt in ((1.75, 2.1, G + 0.18), (0.1, 0.45, z1 + 0.22), (-1.5, -1.15, z2 + 0.22)):
            base.bounds(-0.6, 0.6, y0 - 0.02, y1, G, zt, "cy_pave_light")
        for y in (2.55, 3.15):
            base.bounds(-0.55, 0.55, y - 0.22, y + 0.22, G - 0.02, G + 0.05, "cy_pave_light")
        # HERO: glowing flower arch on the top terrace (the height)
        AY, AZ, AR = -2.4, z3 + 4.95, 1.95
        for sx in (-1, 1):
            base.bounds(sx * AR - 0.13, sx * AR + 0.13, AY - 0.13, AY + 0.13, z3, AZ, "cy_indigo")
            lit.bounds(sx * AR - 0.06, sx * AR + 0.06, AY + 0.13, AY + 0.17, z3 + 0.3, AZ, "lit_cyan")
            for z in (z3 + 1.2, z3 + 2.7):
                base.ico((sx * AR, AY + 0.05, z), 0.3, "hedge", sub=1, under="leaf_dark")
        P = lambda a, rr: Vector((rr * math.cos(math.radians(a)), AY, AZ + rr * math.sin(math.radians(a))))
        angs = [0, 30, 60, 90, 120, 150, 180]
        for k in range(6):
            beam(base, P(angs[k], AR), P(angs[k + 1], AR), 0.26, 0.26, "cy_indigo")
            beam(lit, P(angs[k], AR) + Vector((0, 0.15, 0)), P(angs[k + 1], AR) + Vector((0, 0.15, 0)), 0.1, 0.06,
                 "lit_cyan")
        for k, a in enumerate((15, 52, 90, 128, 165)):
            base.ico(tuple(P(a, AR + 0.12) + Vector((0, 0.08, 0))), 0.24,
                     ("cy_magenta", "cy_violet", "flower_pink")[k % 3], sub=1)
        # giant glowing mushroom lamps
        mushroom(base, lit, -2.15, -0.55, z2, 2.4, 0.95, "cy_magenta")
        mushroom(base, lit, 2.2, -0.75, z2, 1.8, 0.8, "cy_violet")
        mushroom(base, lit, 2.45, 1.05, z1, 1.15, 0.58, "cy_magenta")
        mushroom(base, lit, -2.8, -2.6, z3, 1.3, 0.55, "cy_violet")
        # fern clusters
        for x, y, z in ((-1.3, 1.0, z1), (1.3, 0.95, z1), (-2.55, 1.2, z1), (-1.1, -0.6, z2), (1.15, -0.5, z2),
                        (0.9, -2.5, z3), (2.7, -2.6, z3)):
            fern(base, x, y, z, rot=x * 40)
        # stage 2: bench at the foot of the steps, hover planter pot over a cyan pad
        bench(ex, -1.9, 2.65)
        HX, HY = 1.85, 2.7
        ex.cyl((HX, HY, G), 0.42, 0.06, "cy_cyan", sides=8)
        ex.cyl((HX, HY, G + 0.45), 0.24, 0.4, "cy_violet", sides=8, r2=0.36)
        ex.cyl((HX, HY, G + 0.85), 0.38, 0.06, "cy_cyan", sides=8)
        K.shrub(ex, HX, HY, G + 0.85, r=0.32, sub=1)
        ex.ico((HX + 0.15, HY + 0.15, G + 1.2), 0.12, "flower_pink", sub=1)
        # stage 3: gardener on the front path with a trowel
        gp = Vector((0.75, 2.4, G))
        K.resident(res, tuple(gp), shirt="cy_violet", hat="cy_cyan_dark", s=0.62)
        res.box(tuple(gp + Vector((-0.24, 0.08, 0.4))), (0.08, 0.08, 0.3), "cy_steel")

    BUILD_FN = dict(V1.BUILD_FN)
    BUILD_FN.update({"cy_vending_nook": b_vending_nook, "cy_neon_grove": b_neon_grove,
                     "cy_robo_repair": b_robo_repair, "cy_glow_garden": b_glow_garden})

    # -------------------------------------------------------------- build / stats
    def build():
        refs = []
        for bid in IDS:
            for r in list(REFS.get(bid, ())) + SHEET_REFS:
                if r not in refs:
                    refs.append(r)
        specs = [V1_SPEC[r] for r in refs] + NEW
        return K.build_buildings("hac_cyberpunk_v2", specs, BUILD_FN, palette_path=K.PALETTE_PATH)

    def stats(info):
        st, ok = K.building_stats(info, NEW, tag=THEME, verbose=True)
        for bid, name, fam, rar, sig, hmax in NEW:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            st[bid]["ceiling"] = CEIL[rar]
            st[bid]["avg"] = round(AVG[rar])
            st[bid]["accent"] = V1.accent_share(info, bid)
            under = st[bid]["tris"] <= CEIL[rar]
            print("[cyberpunk v2] %-18s %-7s tris %4d (ceiling %d, theme avg %d) height %5.2f band %s foot %s "
                  "accent %d%% %s" % (bid, rar, st[bid]["tris"], CEIL[rar], AVG[rar], h, BANDS[rar],
                                      st[bid]["footprint"], round(st[bid]["accent"] * 100),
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

    def sheet(path, entries, silhouette=False, spacing=9.6, rz=32.0, elev=26.0, zc=4.3, res=(2700, 1250), night=False):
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
        day = sheet(os.path.join(EVID, "BB_r2_tmp_cyberpunk_day.png"), ent, **kw)
        night = sheet(os.path.join(EVID, "BB_r2_tmp_cyberpunk_night.png"), ent, night=True, **kw)
        out["sheet"] = stitch_v([day, night], os.path.join(EVID, "BB_r2_sheet_cyberpunk.png"))
        return out

    def renders_r1():
        os.makedirs(EVID, exist_ok=True)
        out = {}
        for bid in IDS[:1]:
            out[bid + "_stages"] = stage_views(bid, os.path.join(EVID, "BB_%s_stages.png" % bid))
            ent = [(b, label_of(b)) for b in [bid] + REFS[bid]]
            out[bid + "_sheet"] = sheet(os.path.join(EVID, "BB_sheet_cyberpunk_%s.png" % bid), ent)
            sheet(os.path.join(EVID, "BB_sheet_cyberpunk_%s_silhouette.png" % bid), ent, silhouette=True)
        return out

    def main(mode):
        sc, info = build()
        st, ok = stats(info)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "ok", "inBand",
                                                                 "accent", "objects", "ceiling", "avg")} for b in IDS}}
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
        K.export_set(sc, NEW, info, EXPORT, BUILD_JSON, "art/blender/hac_cyberpunk_v2.py")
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
        "art/blender/hac_cyberpunk_v1.py + art/blender/hac_suburban_kit.py (both read-only, re-pointed)")
    m["texture"] = TEXTURE
    m["copy"] = ("art/export/cyberpunk_v2/rbxmesh/*.mesh and art/export/cyberpunk_v2/" + V1.PALETTE_FILE + " into <Studio content>/HAC/cyberpunk_v2/ "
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
        fh.write("-- Generated by art/blender/hac_cyberpunk_v2.py (mode all) from art/export/cyberpunk_v2/manifest.json. "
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
        assert all(o["colours"] == ["lit_cyan"] for o in b["objects"].values() if o["group"] == "stage1_lights"), bid
        print("  %-18s %-7s tris %4d (ceiling %d, avg %d) height %5.2f band %s" % (
            bid, rar, b["tris"], CEIL[rar], AVG[rar], hi[1], BANDS[rar]))
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == m, "Luau manifest out of sync"
    print("[cyberpunk v2] check OK: %d meshes, manifest + Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "all")
        print("[cyberpunk v2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
