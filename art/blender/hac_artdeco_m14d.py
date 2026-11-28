"""Hatch a City - Art Deco M14 wave 3 add-ons (worker AD2; contract docs/M14_PART4_CONTRACT.md 5d, plan
docs/m14/D5_detail_and_motion_two_list.md). Report: docs/m14/AD2_addon_art_cyberpunk_artdeco.md.

ADDS pieces to shipped v1 buildings; never re-exports or changes a v1 mesh or the palette.
  marks      M14_Mark on ad_stepped_tower, ad_grand_hotel (Legendary), ad_sunray_spire, ad_golden_terminal (Mythic),
             ad_crown_tower (Celestial)
  detail     ad_golden_terminal (ceiling 720), ad_sunray_spire (640), ad_crown_tower (480)   [D5 2.2 targets - 20 %]
  movers     Motion/RayCollar (ad_sunray_spire), Motion/Searchlight (ad_golden_terminal),
             Motion/StarRing + Motion/Searchlight (ad_crown_tower)
Pipeline: imports art/blender/hac_artdeco_v1.py READ-ONLY (palette + kit re-pointing; its builders are not used: the
reference geometry is the SHIPPED v1 OBJ), engine art/blender/hac_m14d_ad2_common.py.
Output: art/export/artdeco_m14d/ (obj, fbx, rbxmesh, manifest.json hac-addon-m14/1, v1_guard_sha256.json),
studio/ArtdecoManifestM14D.luau, evidence/2026-11-20/m14/AD2/AD2_artdeco_*.png.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_artdeco_m14d.py -- <mode>
Modes: stats   build + checks only
       probe   build + checks + mark / mover / detail renders (no export, no line-ups)
       all     build + checks + export + convert + manifest + Luau + every render
Plain Python 3:
  python art/blender/hac_artdeco_m14d.py --check
"""
import os, sys, json, math

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_artdeco_v1 as V1          # noqa: E402  read-only (re-points the shared kit to the art deco palette)
import hac_m14d_ad2_common as E      # noqa: E402
K = V1.K

THEME, SET = "artdeco", "artdeco_m14d"
LUAU = os.path.join(PROJ, "studio", "ArtdecoManifestM14D.luau")
GENERATOR = "art/blender/hac_artdeco_m14d.py"
IDS = {"ad_stepped_tower": "Legendary", "ad_grand_hotel": "Legendary", "ad_sunray_spire": "Mythic",
       "ad_golden_terminal": "Mythic", "ad_crown_tower": "Celestial"}
NAMES = {b[0]: b[1] for b in V1.ALL_BUILDINGS}
# D5 2.2 targets cut by 20 % (director's ruling) = ceilings
DETAIL_CEILING = {"ad_golden_terminal": 720, "ad_sunray_spire": 640, "ad_crown_tower": 480}
# D5 3.2 triangle column (ceiling per piece) and MC2's declared reach (lanes/p3_server MotionPlan.LAYER2 radius)
MOTION_TARGET = {("ad_sunray_spire", "RayCollar"): 64, ("ad_golden_terminal", "Searchlight"): 60,
                 ("ad_crown_tower", "StarRing"): 116,   # D5 96; four 3D stars (80) + a closed 6-segment ring (36)
                  ("ad_crown_tower", "Searchlight"): 60}
RADIUS = {("ad_sunray_spire", "RayCollar"): 0.6, ("ad_golden_terminal", "Searchlight"): 0.4,
          ("ad_crown_tower", "StarRing"): 0.8, ("ad_crown_tower", "Searchlight"): 0.4}
GOLD, METAL, LIT = "deco_gold", "deco_brass", V1.LIT
# round 2 (AD2b, contract 5e ruling 2): the mark's spindle + ring in the darkest neutral, the orb + star in the lightest
# warm yellow of the palette. flower_yellow FFD65F is column 28 of the shipped hac_artdeco_palette.png (the shared kit
# columns 0..38 the theme keeps); deco_lit FFB04A / lit FFC85E are Neon, so FFD65F is the lightest usable warm yellow.
MARK_GOLD, MARK_METAL = "flower_yellow", "deco_black"
assert dict((n, h) for n, h, _ in K.PALETTE)[MARK_GOLD] == "FFD65F" and MARK_GOLD not in K.EMISSIVE
assert dict((n, h) for n, h, _ in K.PALETTE)[MARK_METAL] == "2B2B35"
# round 2 seats (Roblox studs as Blender design coords x, y, z; see the report's Round 2 section)
MARK_AT = {
    # front-right pier of the FIRST setback (its gold cone apex, the Sunray / Golden Terminal "pylon top" idiom):
    # the orb stands against the sky, clear of the gold crown. Tried and rejected (AD2b_scratch/st_crops.png): the
    # second-setback pier apex (orb cuts the third tier's gold cornice, gap 0), off-apex on that pier (cone tip beside
    # the spindle), the third-tier corner (against the ray fan, gap 0.047)
    "ad_stepped_tower": (-2.45, 1.55, 6.4 + 0.16 + 1.1),
    # front-right pier of the centre block's roof (gold cone apex): against the sky, clear of the tower crown
    "ad_grand_hotel": (-1.3, 1.0, 10.16 + 0.99),
    "ad_sunray_spire": (-1.75, 1.0, 12.0 + 1.05),      # round 1, PASS / NOTE: does not move
    "ad_golden_terminal": (-2.75, 1.15, 10.9),        # round 1, PASS / NOTE: does not move
    # 5e ruling 5: the shoulder terrace (round-1 option a), moved in along the corner diagonal so the foot stands on
    # the cornice top, spindle shortened (buried CROWN_EMBED, not 0.30) so it never hangs below the cornice lip
    "ad_crown_tower": (-1.83, 0.78, 15.86),
}
CROWN_EMBED = 0.10
# round-1 star radius 0.24; teal alone was still faint at line-up size (AD2b_scratch/starring_cmp.png), so larger:
# x1.5 (0.36) cleared the crown by only 0.069 at 64 phases, so x1.375 (clearance 0.099)
STAR_RING_STAR = 0.33
EXCEPTIONS = {
    "ad_crown_tower/Mark": "5e ruling 5: the star crown stands on the shoulder terrace (second setback, front-right, "
                           "roof point -1.83, 15.86, -0.78); the spindle is buried 0.10 instead of 0.30 so it starts on "
                           "the cornice top and never hangs below the cornice lip; the ring grazes the terrace's corner "
                           "pier (gap 0, accepted by the ruling); the orb clears the pier's cone tip by 0.023",
}

try:
    import bpy
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


if IN_BLENDER:
    G = V1.G
    rot_xyz, facade = K.rot_xyz, K.facade

    def urn(b, x, y, z, s=1.0, body="deco_sand", rim="deco_gold", plant=True):
        """setback urn: 6-sided lathe (foot, bowl, gold rim) + a small clipped shrub cone"""
        E.lathe(b, (x, y, z), [(0.08 * s, 0.0), (0.1 * s, 0.05 * s), (0.2 * s, 0.24 * s), (0.22 * s, 0.24 * s),
                               (0.22 * s, 0.3 * s)], 6, [body, body, body, rim])
        if plant:
            b.cone((x, y, z + 0.3 * s), 0.15 * s, 0.32 * s, "hedge", sides=5, under="leaf_dark")

    # ------------------------------------------------------------------ Golden Terminal (Mythic)
    def golden_terminal(e):
        bid = "ad_golden_terminal"
        d = e.piece(bid, "Detail", "Base")
        HX, HY0, HY1, HT = 3.0, -1.9, 0.9, 5.3
        # two low flanking colonnades: three gold-capped piers each, a cream roof slab with a teal fascia + gold line
        ZR = 3.0
        for s in (-1, 1):
            xo = s * 3.36
            for y in (-1.55, -0.5, 0.45):
                d.bounds(xo - 0.1, xo + 0.1, y - 0.1, y + 0.1, G, ZR, "deco_sand")
                d.bounds(xo - 0.15, xo + 0.15, y - 0.15, y + 0.15, ZR - 0.14, ZR, "deco_gold")
            xa, xb = sorted((s * 3.22, s * 3.54))
            d.bounds(xa, xb, -1.8, 0.62, ZR, ZR + 0.16, "deco_cream")
            xc, xd = sorted((s * 3.5, s * 3.56))
            d.bounds(xc, xd, -1.8, 0.62, ZR + 0.02, ZR + 0.14, "deco_teal")
        # ribbed teal roof lanterns on the back half of the barrel vault
        for s in (-1, 1):
            x0, x1 = sorted((s * 1.68, s * 2.36))
            yc = -1.2
            d.bounds(x0, x1, yc - 0.42, yc + 0.42, 6.12, 6.86, "deco_glass")
            for dy in (-0.42, 0.0, 0.42):
                d.bounds(x0 - 0.04, x1 + 0.04, yc + dy - 0.05, yc + dy + 0.05, 6.12, 6.9, "deco_teal")
            d.bounds(x0 - 0.06, x1 + 0.06, yc - 0.48, yc + 0.48, 6.86, 6.94, "deco_teal_dark")
            d.cone(((x0 + x1) / 2, yc, 6.94), 0.5, 0.22, "deco_teal", sides=4, rot=45)
        # thick clock disc on the beacon tower front, static hands, four gold hour blocks, no numerals
        cz, cy = 8.35, -0.76          # tower front field piers stand 0.24 proud of the wall (y -1.0)
        Rf = rot_xyz(x=-90)
        d.cyl((0, cy, cz), 0.66, 0.12, "deco_gold", sides=12, R=Rf, rot=15)
        d.cyl((0, cy + 0.12, cz), 0.56, 0.06, "deco_cream", sides=12, R=Rf, rot=15)
        for a in (0, 90, 180, 270):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            d.box((0.45 * ca, cy + 0.2, cz + 0.45 * sa), (0.09, 0.04, 0.09), "deco_gold")
        d.box((0.0, cy + 0.21, cz + 0.17), (0.06, 0.04, 0.36), "deco_black")                       # hour hand (12)
        d.box((0.0, cy + 0.23, cz), (0.06, 0.04, 0.46), "deco_black", rot_xyz(y=-60))             # minute hand
        d.box((0.0, cy + 0.25, cz), (0.1, 0.04, 0.1), "deco_gold")                                 # boss
        # mark: on the front-right pylon's gold cone (D5 2.3 "pylon top"): on the beacon tower corner the gold orb
        # merged into the gold crown in the renders; here it stands alone against the sky, apex z 10.9
        TCY = (-3.3 - 1.0) / 2
        e.mark(bid, MARK_AT[bid])
        # searchlight: a lit collar + lamp head round the needle shaft above the needle base (needle r 0.2 -> 0.14)
        piv = (0.0, TCY, 16.3)
        m = e.mover(bid, "Searchlight", piv, {"spin": 1}, 12.0)
        E.tri_ring(m, (0.0, TCY, 16.2), 0.285, 0.36, 0.13, 8, LIT, rot=22.5)
        m.bounds(-0.075, 0.075, TCY + 0.25, TCY + 0.37, 16.24, 16.38, LIT)          # lamp box on the collar, front

    def lamp_head(m, piv, r0, r1, mat, ang=0.0, tilt=18.0):
        """searchlight lamp: a 4-sided frustum pointing out (+Y, rotated ang about Z) and tilted up by `tilt`"""
        R = rot_xyz(z=ang) @ rot_xyz(x=tilt - 90)
        base = Vector(piv) + rot_xyz(z=ang) @ Vector((0.0, r0, 0.0))
        m.cyl(tuple(base), 0.055, (r1 - r0) / math.cos(math.radians(tilt)), mat, sides=4, r2=0.085, R=R, rot=45)

    # ------------------------------------------------------------------ Sunray Spire (Mythic)
    def sunray_spire(e):
        bid = "ad_sunray_spire"
        d = e.piece(bid, "Detail", "Base")
        PX0, PX1, PY0, PY1, PT = -3.2, 3.2, -2.8, 1.4, 3.1
        SX, SY0, SY1, ST = 1.75, -2.0, 1.0, 12.0
        # gold pilaster ribs: one on each outer face of the four corner piers (8 ribs: two on every shaft face)
        z0, z1 = PT + 0.45, ST + 0.35
        for sx in (-1, 1):
            for sy in (SY0, SY1):
                ys = 1 if sy > 0 else -1
                d.bounds(sx * SX - 0.06, sx * SX + 0.06, sy + ys * 0.22, sy + ys * 0.26, z0, z1, GOLD)   # front / back
                xa, xb = sorted((sx * (SX + 0.22), sx * (SX + 0.26)))
                d.bounds(xa, xb, sy - 0.06, sy + 0.06, z0, z1, GOLD)                                   # side
        # streamline speed lines wrapping the podium back: two gold lines under the roof slab round back + sides,
        # three teal lines across the (window-less) back wall
        for z in (2.66, 2.86):
            d.bounds(PX0 - 0.05, PX1 + 0.05, PY0 - 0.05, PY0, z, z + 0.08, GOLD)
            for s in (-1, 1):
                xa, xb = sorted((s * PX1, s * (PX1 + 0.05)))
                d.bounds(xa, xb, PY0 - 0.05, 0.35, z, z + 0.08, GOLD)
        for z in (1.0, 1.25, 1.5):
            d.bounds(-2.6, 2.6, PY0 - 0.05, PY0, z, z + 0.09, "deco_teal")
        # setback urns: four on the podium roof (front corners in the rounded ends, back corners), two on the shaft
        # setback beside the drum
        for sx in (-1, 1):
            urn(d, sx * 2.55, 0.3, PT + 0.18)
            urn(d, sx * 2.65, -2.3, PT + 0.18)
            urn(d, sx * 1.57, -0.5, ST + 0.16, s=0.75)
        # mark: on the front-right corner pier's gold cap (D5 2.3 "pylon top"; the drum roof has no room for the
        # doubled ring: it would cut the spire's ray fans), apex z 13.05
        assert MARK_AT[bid] == (-SX, SY1, ST + 1.05)
        e.mark(bid, MARK_AT[bid])
        # ray collar: gold ring round the four spire fins just above the orb, four 3D ray spikes between the fins
        UCY = (-1.65 + 0.65) / 2
        piv = (0.0, UCY, 16.8)
        m = e.mover(bid, "RayCollar", piv, {"spin": 1}, 30.0)
        E.tri_ring(m, piv, 0.40, 0.48, 0.09, 8, GOLD, rot=22.5)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            dvec = Vector((math.cos(a), math.sin(a), 0.0))
            E.tetra_spike(m, Vector(piv) + dvec * 0.44, dvec + Vector((0, 0, 0.18)), (0, 0, 1), 0.14, 0.05, GOLD)

    # ------------------------------------------------------------------ Crown Tower (Celestial)
    def crown_tower(e):
        bid = "ad_crown_tower"
        d = e.piece(bid, "Detail", "Base")
        # gold pilaster ribs on the three back faces, one in front of every back field pier
        for x, y0, z0, z1, nbs in ((2.45, -2.55, 3.56, 11.2, 4), (1.85, -2.2, 11.36, 15.7, 3),
                                   (1.32, -1.85, 15.86, 18.6, 2)):
            uw = 2 * x - 0.5
            for i in range(nbs + 1):
                u = -uw / 2 + uw / nbs * i
                d.bounds(u - 0.06, u + 0.06, y0 - 0.28, y0 - 0.24, z0 + 0.25, z1 - 0.5, GOLD)
        # setback urns on the side ledges of the first and second setbacks
        for sx in (-1, 1):
            urn(d, sx * 2.22, -0.7, 11.36, s=0.62, plant=False)
            urn(d, sx * 1.66, -1.15, 15.86, s=0.62, plant=False)
        # lit beads: a ring of twelve 3D beads on the teal cap of the crown block (stage1, deco_lit)
        CY = (-1.85 + 0.45) / 2
        lt = e.piece(bid, "DetailLights", "stage1_lights")
        zb = 18.76 + 1.1 + 0.07
        for bx, by in ((1.0, 0.95), (-1.0, 0.95), (1.0, -0.95), (-1.0, -0.95), (0.5, 0.97), (-0.5, 0.97),
                       (0.5, -0.97), (-0.5, -0.97), (1.02, 0.45), (1.02, -0.45), (-1.02, 0.45), (-1.02, -0.45)):
            E.octa(lt, (bx, CY + by, zb), 0.075, LIT, sz=(1.0, 1.0, 1.0))
        # mark: no roof point of this tower has room for the doubled star crown (every setback ledge is 0.2-0.6
        # wide against the next shaft; the crown is ray fans). Director's ruling (5e ruling 5): the shoulder terrace
        # of the second setback, front-right; round 2 moves it 0.12 in along x and z so the spindle foot stands on
        # the cornice top, and buries the spindle CROWN_EMBED (< the 0.16 cornice) so it never hangs below the lip.
        # The ring grazes the corner pier (accepted, `exceptions`).
        e.mark(bid, MARK_AT[bid], embed=CROWN_EMBED)
        # star ring: a ring with four small 3D stars round the spire, between the ray tips and the star; round 2
        # (5e ruling 11): ring and stars in the theme's teal so they read against the gold rays
        piv = (0.0, CY, 22.66)
        m = e.mover(bid, "StarRing", piv, {"spin": 1}, 24.0)
        E.tri_ring(m, piv, 0.54, 0.6, 0.05, 6, "deco_teal")
        for k in range(4):
            a = math.radians(45 + 90 * k)
            c = Vector(piv) + Vector((math.cos(a), math.sin(a), 0.0)) * 0.6
            E.star_bipyramid(m, tuple(c), STAR_RING_STAR, 0.45, 0.07, "deco_teal",
                             R=rot_xyz(z=math.degrees(a) - 90))
        # searchlight: static gold post on the second setback's front ledge + a lit yoke ring and lamp that turn
        sp = e.piece(bid, "SearchlightPost", "Base", kind="support")
        px, py = 0.0, 0.92            # front edge of the ledge: the C3 field piers stand to y 0.69
        sp.cyl((px, py, 15.86), 0.09, 0.07, "deco_black", sides=6)
        sp.cyl((px, py, 15.93), 0.03, 0.42, GOLD, sides=4, rot=45)
        piv2 = (px, py, 16.38)
        m2 = e.mover(bid, "Searchlight", piv2, {"turn": 35}, 10.0, phase=0.37)
        E.tri_ring(m2, (px, py, 16.2), 0.155, 0.19, 0.1, 6, LIT)                     # yoke ring round the post
        m2.bounds(px - 0.04, px + 0.04, py - 0.185, py - 0.145, 16.2, 16.5, LIT)      # yoke back plate
        m2.bounds(px - 0.09, px + 0.09, py - 0.12, py + 0.3, 16.46, 16.6, LIT)      # lamp box above the post top

    # ------------------------------------------------------------------ the two Legendaries: marks only
    def legendaries(e):
        # round 1 seats (gold on gold, RA2 NOTE / FAIL): Stepped Tower (-0.9, -0.575, 12.48) on the crown block's
        # teal cap; Grand Hotel (-0.72, 0.42, 12.11) on the tower roof in front of the crown. Round 2: MARK_AT.
        e.mark("ad_stepped_tower", MARK_AT["ad_stepped_tower"])
        e.mark("ad_grand_hotel", MARK_AT["ad_grand_hotel"])

    def declare(e):
        legendaries(e)
        sunray_spire(e)
        golden_terminal(e)
        crown_tower(e)

    CFG = dict(theme=THEME, set=SET, V1=V1, K=K, gold=GOLD, metal=METAL, ids=IDS, names=NAMES,
               detail_ceiling=DETAIL_CEILING, motion_target=MOTION_TARGET, radius=RADIUS, luau=LUAU,
               generator=GENERATOR, declare=declare,
               mark_gold=MARK_GOLD, mark_metal=MARK_METAL, exceptions=EXCEPTIONS,
               changed_movers=(("ad_crown_tower", "StarRing"),),
               lineup=dict(elev=26.0, rz=32.0, zc=11.6, spacing=9.6, res=(2600, 2000)))

    def main(mode):
        ref = json.load(open(E.BASELINE, encoding="utf-8"))[THEME]
        E.guard_assert(THEME, ref, "before")
        eng = E.Engine(CFG)
        eng.setup()
        eng.build()
        res, ok = eng.check_all()
        for bid in IDS:
            print("[AD2 artdeco] mark gap %-20s %.3f" % (bid, eng.mark_gap(bid)))
        if mode == "probe":
            eng.renders(which=("marks", "movers", "detail"))
        if mode == "all":
            assert ok, "a check failed"
            eng.export_all()
            eng.convert(res)
            with open(os.path.join(eng.export, "v1_guard_sha256.json"), "w", encoding="utf-8", newline="\n") as fh:
                json.dump(ref, fh, indent=1)
                fh.write("\n")
            eng.renders(which=("lineup", "marks", "movers"))      # round 2: detail is unchanged (no new sheet)
        if mode == "lineup":
            eng.renders(which=("lineup",))
        E.guard_assert(THEME, ref, "after")
        return ok


def check():
    return E.check(THEME, SET, LUAU, IDS, DETAIL_CEILING, MOTION_TARGET, RADIUS, K)


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        print("[AD2 artdeco] RESULT ok=%s" % main(_argv[0] if _argv else "all"))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
