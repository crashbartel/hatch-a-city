"""Hatch a City - Contemporary ("Modern" egg) M14 wave-3 ADD-ONS (worker AD1; contract docs/M14_PART4_CONTRACT.md 5d,
plan docs/m14/D5_detail_and_motion_two_list.md 1.2, 1.5, 2.2 rows 1 / 3 / 5 / 11, 2.3, 3.2, 4.1).

Shipped contemporary_v1 meshes are loaded READ-ONLY from art/export/contemporary_v1/obj as the modelling reference;
ONLY the add-ons are exported to art/export/contemporary_m14d/ (format hac-addon-m14/1). Palette = the v1 contemporary
palette columns (hac_contemporary_v1.py re-points the shared kit; nothing appended, no palette file written).
Detail ceilings = D5 2.2 targets cut by 20 % (director's ruling): 600 -> 480, 450 -> 360, 350 -> 280, 650 -> 520.

  ct_terrace_tower       L  Detail (Base): timber sun-shade louvres on the back / left faces of the four upper floors,
                              a green trellis strip with bronze bars up the blade wall; Mark on the blade top
  ct_infinity_residence  L  Detail (Base): white fins on the back / left faces, a glass-railed back balcony with a
                              planter, a rooftop pergola over a planter; LoungeLight (stage1_lights): the back window
                              of the pool box lit; Mark on the top slab's front-right corner
  ct_atrium_lofts        L  Detail (Base): bronze-framed glass back balconies with planters on the two upper loft
                              floors, solar panels on the roof pergola (round 2: each on a bronze wedge stand); Mark on
                              the front roof parapet's left corner
  ct_skygarden_tower     M  Detail (Base): planters along the back of both sky gardens, six cascading planter balconies
                              on the back / left of the two lower shafts, a green-wall strip on the spine;
                              ROUND 2c (AD1b): full Mythic Mark on MarkBracket (Base) beside the crown; PennantPole
                              (Base): a static steel pole on the crown's back ledge; Motion/Pennant: the one pennant of
                              5e ruling 8 (door-red flag 0.9 x 0.45, slim sleeve), flutter A 25, axis Y, 6.2 s

The add-on engine (marks, export, converter, clearance, --check, renders) lives in art/blender/hac_suburban_m14d.py.
Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_contemporary_m14d.py -- <look|all>
Plain Python 3:
  python art/blender/hac_contemporary_m14d.py --check
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_contemporary_v1 as C1      # noqa: E402  read-only: re-points the kit palette to the contemporary columns
import hac_suburban_m14d as AK        # noqa: E402  the AD1 add-on engine
K = C1.K

CT_V1 = os.path.join(PROJ, "art", "export", "contemporary_v1")
IDS = ["ct_terrace_tower", "ct_infinity_residence", "ct_atrium_lofts", "ct_skygarden_tower"]   # v1 line-up order

THEME = AK.Theme(
    theme="contemporary", set="contemporary_m14d", gen="art/blender/hac_contemporary_m14d.py",
    v1_manifest=os.path.join(CT_V1, "manifest.json"), v1_rbx=os.path.join(CT_V1, "rbxmesh"),
    palette=os.path.join(CT_V1, C1.PALETTE_FILE),
    luau=os.path.join(PROJ, "studio", "ContemporaryManifestM14D.luau"),
    ids=IDS, detail_ids=list(IDS),
    obj={b: os.path.join(CT_V1, "obj", b + ".obj") for b in IDS},
    ceiling={"ct_infinity_residence": 480, "ct_atrium_lofts": 360, "ct_terrace_tower": 280, "ct_skygarden_tower": 520},
    motion_max={"Pennant": 24},
    # the v1 line-up camera of hac_contemporary_v1.lineup (spacing 9.6, rz 32, elevation 28, zc 10.6, ortho 9.6 n + 1.5)
    lineup={"spacing": 9.6, "rz": 32.0, "elev": 28.0, "ortho": 9.6 * 4 + 1.5, "zc": 10.6, "res": (2200, 1500)},
    mark_az={}, mover_az={},
    # round 2: the pennant phases seen from behind and to the right, against the sky, so the flutter reads;
    # (dist, elev, az, dz)
    mover_cam={"ct_skygarden_tower": (5.0, 28.0, 140.0, 0.0)},
    r2_detail_ids=["ct_atrium_lofts", "ct_skygarden_tower"],
)
# Round 2c (AD1b, director's option (e), contract 5e ruling 3): the Skygarden mark is the FULL x2 Mythic (1.6 tall, no
# scale exception) on a static white bracket M14_MarkBracket that cantilevers out of the crown's back-right (+X, -Y)
# corner, below its corner post: the camera-left SILHOUETTE corner of the crown from the line-up camera, so the orb and
# the ring stand beside the crown against the sky. Seat (pad top) 16.85 = 18.45 - 1.60.
THEME.mark_exceptions = {}
THEME.exceptions = {"ct_skygarden_tower": {
    "Mark": "the Skygarden mark (full Mythic, 1.6) stands on M14_MarkBracket beside the crown, at its back-right "
            "silhouette corner, seat 16.85, so it is seen against the sky (director's ruling, contract 5e ruling 3)",
    "Pennant": "joint (5e ruling 10): the pennant's sleeve turns round the new static pole M14_PennantPole (axis "
               "Roblox x -0.2, z 2.535, radius 0.064, y 17.15..18.45); the pole is left out of the clearance measure, "
               "clearance_min is measured against everything else"}}

if K.IN_BLENDER:
    from mathutils import Matrix, Vector
    rot_xyz = K.rot_xyz
    GOLD, METAL, LIT = "flower_yellow", "metal", C1.LIT

    def mark_on(A, rarity, x, y, z, note, scale=AK.MARK_SCALE):
        b = A.add("Mark", "Base", "mark", place={"bl": [x, y, z], "roofY": z, "rule": note, "scale": scale})
        AK.mark(b, rarity, x, y, z, GOLD, METAL, scale=scale)

    # ============================================================== Terrace Tower (L, ceiling 280)
    def b_terrace_tower(A):
        d = A.add("Detail", "Base", "detail")
        LV = [(2.2, 1.0, 3.8, 5.7), (2.2, 0.3, 6.0, 7.9), (1.4, -0.3, 8.2, 10.1), (0.6, -0.9, 10.4, 12.3)]
        for x1, y1, z0, z1 in LV:                          # two timber louvres per upper floor, back + left faces
            for z in (z1 - 0.42, z1 - 0.78):
                d.bounds(-1.7, x1 - 0.05, -3.3, -3.04, z - 0.045, z + 0.045, "wood_soffit")
                d.bounds(-3.3, -3.04, -1.5, y1 - 0.05, z - 0.045, z + 0.045, "wood_soffit")
        # green trellis strip up the blade wall's outer face, bronze bars, one leafy clump
        d.bounds(2.6, 2.67, -3.05, -2.35, 0.55, 11.6, "roof_garden")
        for z in (2.6, 5.2, 7.8, 10.4):
            d.bounds(2.6, 2.73, -3.12, -2.28, z, z + 0.07, "bronze")
        d.ico((2.7, -2.7, 11.55), 0.26, "roof_garden", sub=1, scale_=(0.45, 1.0, 0.8), under="garden_dark")
        mark_on(A, "Legendary", 2.425, -0.55, 12.9, "blade wall top, front end (the core crown is the top and is "
                "flat: a mark there would rise above the building's top)")

    # ============================================================== Infinity Residence (L, ceiling 480)
    def b_infinity_residence(A):
        d = A.add("Detail", "Base", "detail")
        W = "concrete_white"
        for x in (-3.0, -2.35, 1.0, 1.65):                 # fins on the back of the first-floor box B1
            d.bounds(x - 0.05, x + 0.05, -3.12, -2.8, 3.02, 5.3, W)
        for x in (-0.75, 2.95):                            # fins on the back of the cantilevered pool box B2
            d.bounds(x - 0.05, x + 0.05, -3.58, -3.3, 5.45, 7.75, W)
        for y in (-2.3, 1.25):                             # fins on the left of B1
            d.bounds(-3.58, -3.3, y - 0.05, y + 0.05, 3.02, 5.38, W)
        for y in (-1.85, -0.35):                           # fins on the left of the glass box B3
            d.bounds(-3.5, -3.2, y - 0.05, y + 0.05, 5.45, 7.75, W)
        # glass-railed cantilever balcony on the back (behind B3), with a planter
        C1.slab(d, -3.25, -1.15, -3.45, -2.62, 5.36, 5.48)
        C1.glass_rail(d, -3.25, -1.15, -3.45, -3.37, 5.48)
        C1.glass_rail(d, -3.25, -3.17, -3.37, -2.62, 5.48)
        C1.planter(d, -1.9, -1.3, -3.3, -3.0, 5.48, h=0.3)
        # rooftop pergola over a planter (top slab, beside the sky lounge)
        C1.pergola(d, -0.7, 0.4, -2.6, -1.4, 10.93, h=1.0, n=4)
        C1.planter(d, -0.55, 0.25, -2.45, -2.15, 10.93, h=0.3)
        K.shrub(d, -0.15, -2.3, 11.36, r=0.22, mat="roof_garden", under="garden_dark", sub=1)
        # stage 1: the back window of the pool box lit (a warm lounge band)
        li = A.add("LoungeLight", "stage1_lights", "detail")
        R, at, half = C1.frame(-1.1, 3.4, -3.3, 0.1, "back")
        li.box(at(0.0, 0.1, 6.55), (2.86, 0.03, 1.16), LIT, R)
        mark_on(A, "Legendary", 0.5, -0.12, 10.93, "top slab, front-right corner (the chimney blade is the top; the "
                "sky lounge roof would put the mark above it)")

    # ============================================================== Atrium Gallery Lofts (L, ceiling 360)
    def b_atrium_lofts(A):
        d = A.add("Detail", "Base", "detail")
        FH = (11.9 - 3.7) / 3
        for f in (1, 2):                                   # back balconies on the two upper loft floors
            z = 3.7 + FH * f
            d.bounds(-1.85, 1.85, -3.5, -2.9, z - 0.14, z, "concrete_white")
            d.bounds(-1.8, 1.8, -3.49, -3.45, z, z + 0.4, "rail_glass")
            d.bounds(-1.85, 1.85, -3.51, -3.43, z + 0.4, z + 0.47, "bronze")
            for x in (-1.82, 1.82):
                d.bounds(x - 0.035, x + 0.035, -3.51, -2.9, z + 0.4, z + 0.47, "bronze")
            for x0 in (-1.55, 0.95):                       # planter greens + a shrub show over the (opaque) rail
                C1.planter(d, x0, x0 + 0.6, -3.4, -3.08, z, h=0.36)
                K.shrub(d, x0 + 0.3, -3.24, z + 0.42, r=0.22, mat="roof_garden", under="garden_dark", sub=1)
        # solar panels on the roof pergola (its slats top out at 13.32), tilted toward the front
        for y in (-2.0, -1.15, -0.3):
            d.box((2.2, y, 13.45), (1.36, 0.78, 0.05), "glass_deep", rot_xyz(x=-15))
            # round 2 (RA1 NOTE: from the back the panels read as floating rods): a bronze wedge stand under each
            # panel (8 tris), its top just under the panel's underside (back edge 13.527, front edge 13.325), its foot
            # on the pergola slats (13.32); from the back it shows as a 0.22 tall bronze face under the panel
            d.prism_x([(y - 0.378, 13.29), (y + 0.365, 13.29), (y - 0.378, 13.52)], 1.62, 2.78, "bronze")
        mark_on(A, "Legendary", -2.95, 0.585, 12.25, "front roof parapet, left corner (x2 mark: the lantern slab "
                "13.15 + 1.2 would pass the 14.0 top; the lantern mast is the top)")

    # ============================================================== Skygarden Tower (M, ceiling 520)
    def b_skygarden_tower(A):
        d = A.add("Detail", "Base", "detail")
        # the sky gardens continue round the back: planters along the back edge of both garden slabs + a shrub each
        for sx0, sx1, sy0, z in ((-2.35, 1.95, -3.15, 8.4), (-2.0, 1.6, -2.9, 13.8)):
            C1.planter(d, sx0 + 0.45, sx1 - 0.45, sy0 + 0.08, sy0 + 0.42, z, h=0.32)
            K.shrub(d, (sx0 + sx1) / 2 - 0.6, sy0 + 0.25, z + 0.4, r=0.24, mat="hedge", under="garden_dark", sub=1)

        def balcony(side, face, a0, a1, z):
            """a small planter balcony on a shaft face: ledge, planter, trailing green below"""
            if side == "back":
                d.bounds(a0, a1, face - 0.44, face + 0.02, z - 0.1, z + 0.02, "concrete_white")
                d.bounds(a0 + 0.05, a1 - 0.05, face - 0.4, face - 0.12, z + 0.02, z + 0.3, "concrete_white")
                d.bounds(a0 + 0.1, a1 - 0.1, face - 0.35, face - 0.17, z + 0.3, z + 0.4, "roof_garden")
                d.bounds(a0 + 0.15, a1 - 0.3, face - 0.42, face - 0.38, z - 0.5, z - 0.1, "garden_dark")
            else:   # left face at x = face
                d.bounds(face - 0.44, face + 0.02, a0, a1, z - 0.1, z + 0.02, "concrete_white")
                d.bounds(face - 0.4, face - 0.12, a0 + 0.05, a1 - 0.05, z + 0.02, z + 0.3, "concrete_white")
                d.bounds(face - 0.35, face - 0.17, a0 + 0.1, a1 - 0.1, z + 0.3, z + 0.4, "roof_garden")
                d.bounds(face - 0.42, face - 0.38, a0 + 0.3, a1 - 0.15, z - 0.5, z - 0.1, "garden_dark")
        za1, za2 = 2.78 + (8.1 - 2.78) / 3, 2.78 + 2 * (8.1 - 2.78) / 3      # shaft A floor lines
        zb = 9.9 + (13.5 - 9.9) / 2                                            # shaft B floor line
        balcony("back", -3.0, 0.2, 1.5, za1)
        balcony("back", -3.0, -1.5, -0.2, za2)
        balcony("left", -2.2, -2.6, -1.4, za1)
        balcony("left", -2.2, -1.1, 0.1, za2)
        balcony("back", -2.75, -0.6, 0.9, zb)
        balcony("left", -1.85, -2.2, -1.0, zb)
        # green-wall strip on both sides of the white spine's front edge, three leafy clumps
        d.bounds(0.85, 0.89, 0.62, 0.97, 2.85, 17.4, "roof_garden")
        d.bounds(0.51, 0.55, 0.62, 0.97, 2.85, 17.4, "roof_garden")
        for z in (5.2, 11.0, 15.6):
            d.ico((0.92, 0.8, z), 0.17, "hedge", sub=1, scale_=(0.6, 1.0, 1.3), under="garden_dark")
        # ROUND 2 (AD1b): EXCEPTION, the mark on the grey steel crown cap (17.90..18.05, x -1.35..0.95, y -2.35..-0.15),
        # front-left (-X, +Y), clear of the front-left corner post (-1.45, -0.05) and of the v1 mast (-0.2, -1.2): seen
        # from the line-up camera against the grey cap and the sky, not the orange crown band. Scale 0.5 of D5 (0.40
        # tall, top 18.45 = the building's top) is the largest that fits above the cap (see THEME.mark_exceptions)
        # ROUND 2c: replaces the 0.40 cap mark above (rejected). Bracket = a white arm (0.22 square, like the crown's
        # corner posts) out of the shaft-C corner under the back-right post (1.05, -2.45), and a pad at its end.
        # The mark's axis (1.92, -2.45) keeps the ring (r 0.60 + section) 0.116 clear of that post and the orb 0.40;
        # everything far from the pennant (swept x <= 0.153) and its pole (x -0.2); ring y -3.06 .. -1.85, x <= 2.57.
        mx_, my_, mz_ = 1.92, -2.45, 16.85
        br = A.add("MarkBracket", "Base", "mark", bracket=True)
        br.bounds(1.0, 1.76, my_ - 0.11, my_ + 0.11, mz_ - 0.22, mz_, "concrete_white")          # arm
        br.bounds(mx_ - 0.2, mx_ + 0.2, my_ - 0.2, my_ + 0.2, mz_ - 0.34, mz_, "concrete_white")  # pad (hides the spindle foot)
        mark_on(A, "Mythic", mx_, my_, mz_, "on M14_MarkBracket beside the crown's back-right corner (camera-left "
                "silhouette from the line-up camera), seat 16.85 = top 18.45 - 1.6 (round 2c, director's option e)")
        # ROUND 2 (AD1b, 5e ruling 8): the one pennant. The v1 mast (-0.2, -1.2) is a 0.40 stub on the cap (18.05 ..
        # 18.45), too short for a 0.45 flag above the cap, so a static pole M14_PennantPole (steel, 4-sided like the
        # mast, 0.09 across the flats) stands on the crown slab's back ledge behind the cap (17.15 .. 18.45 = the
        # building's top); the flag flies back (-Y) from it, past the cap's back edge, so from the line-up camera it is
        # above the roof and against the sky. Door-red (contrasts with the sky, the grey cap and the green ground).
        px, py = -0.2, -2.535
        A.add("PennantPole", "Base", "detail").cyl((px, py, 17.15), 0.064, 1.30, "steel", sides=4, rot=45)
        p = A.add("Pennant", "Motion", "motion", pivot=(px, py, 18.215), axis=[0, 1, 0],
                  motion={"type": "flutter", "A": 25.0, "period": 6.2},
                  joint={"axis": [px, -py], "radius": 0.07, "y": [17.14, 18.46]})
        # sleeve: open square tube (8 tris), 0.14 across the flats (= the pole 0.09 + the flag 0.05), 0.40 tall
        sr, zs0, zs1 = 0.099, 18.02, 18.42
        bm = p.bm
        lo_ = [bm.verts.new((px + sr * math.cos(math.radians(45 + 90 * i)), py + sr * math.sin(math.radians(45 + 90 * i)),
                             zs0)) for i in range(4)]
        hi_ = [bm.verts.new((v_.co.x, v_.co.y, zs1)) for v_ in lo_]
        for i in range(4):
            j = (i + 1) % 4
            f = p._face((lo_[i], lo_[j], hi_[j], hi_[i]), METAL)
            f[p.keep] = 1                                                 # open tube: keep the outward creation winding
        # flag: a triangle 0.45 tall at the hoist (17.99 .. 18.44), 0.9 from the pole axis to the tip, 0.05 thick
        t = 0.025
        p.prism_x([(py - 0.06, 17.99), (py - 0.06, 18.44), (py - 0.9, 18.215)], px - t, px + t, "door_red")

    THEME.build_fn = {"ct_terrace_tower": b_terrace_tower, "ct_infinity_residence": b_infinity_residence,
                      "ct_atrium_lofts": b_atrium_lofts, "ct_skygarden_tower": b_skygarden_tower}


if __name__ == "__main__":
    if K.IN_BLENDER:
        _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        RESULT = AK.main(THEME, _argv[0] if _argv else "look")
        print("[contemporary_m14d] RESULT", json.dumps(RESULT, default=str))
    elif "--check" in sys.argv:
        AK.check(THEME)
    else:
        print(__doc__)
