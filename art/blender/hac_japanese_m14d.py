"""Hatch a City - Japanese M14 wave 3 add-ons (worker AD4; docs/M14_PART4_CONTRACT.md 5d, docs/m14/D5_detail_and_motion_two_list.md
2.3, 3.2). Adds pieces to SHIPPED v1 buildings; never re-exports or changes a v1 mesh or palette. No detail rows here.

  jp_garden_villa       Legendary  M14_Mark (orb) on the front-right upturned corner of the lower hall roof
  jp_three_tier_pagoda  Legendary  M14_Mark (orb) on the front-left upturned corner of the top roof
  jp_blossom_castle     Mythic     M14_Mark on the front end of the third storey's gable ridge; M14_KoiPole (static
                                   pole, front-right corner of the grounds); Motion Koinobori (carp streamer, flutter)
  jp_lake_pavilion      Mythic     M14_Mark on the front-left corner of the top roof; Motion Boat (moored boat, roll +
                                   bob)
  jp_sky_pagoda         Celestial  M14_Mark on the front-left corner of the fifth roof; M14_BellHook (static);
                                   Motion Bell (wind bell under the front eave of the lowest roof, swing about X) +
                                   Cloud (cloud puff beside the third tier, slide along X + bob)

Round 2 (AD4b, contract 5e): marks in gold + `metal`; Three-Tier and Blossom marks re-seated on bare slopes; Koinobori
(1.0 carp, tall pole, flutter 22, 7.6 s), Boat (sunk 0.10, x1.3, swing 5 + bob 0.06), Bell (loop on a pin, -X of the door).

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_japanese_m14d.py -- <mode>
Modes: build | all | renders [lineup,marks,movers]   (see art/blender/hac_medieval_m14d.py)
Plain Python 3:
  python art/blender/hac_japanese_m14d.py --check [--fast]
"""
import os, sys, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402
import hac_japanese_v1 as V1          # noqa: E402  read-only: re-points K to the japanese v1 palette (61 columns)
import hac_m14d_addons as A           # noqa: E402

THEME, SET = "japanese", "japanese_m14d"
GOLD, METAL = "gold", "metal"               # contract 5e ruling 2: orb / star gold; ring + spindle `metal`, the
                                            # darkest metal of the palette (round 1: `gold_dark`, gold on gold)
CFG = {
    "theme": THEME, "set": SET, "gold": GOLD, "metal": METAL,
    "changed_movers": ["Koinobori", "Boat", "Bell"],
    "export": os.path.join(PROJ, "art", "export", SET),
    "v1_export": os.path.join(PROJ, "art", "export", "japanese_v1"),
    "v1_script": "art/blender/hac_japanese_v1.py", "v1_palette": "japanese_v1/hac_japanese_palette.png",
    "generator": "art/blender/hac_japanese_m14d.py",
    "luau": os.path.join(PROJ, "studio", "JapaneseManifestM14D.luau"),
    "lineup_zc": 11.0, "lineup_h": 2000,
    "expect": {
        "jp_garden_villa": {},
        "jp_three_tier_pagoda": {},
        "jp_blossom_castle": {"movers": ["Koinobori"]},
        "jp_lake_pavilion": {"movers": ["Boat"]},
        "jp_sky_pagoda": {"movers": ["Bell", "Cloud"]},
    },
    "detail_ids": [],
    "mover_views": {
        "Koinobori": {"target": (2.9, 1.2, 7.7), "dist": 4.0, "elev": 15.0},
        "Boat": {"target": (-0.95, 2.05, 0.2), "dist": 3.4, "elev": 12.0, "az": 25.0},
        "Bell": {"target": (-0.95, 2.2, 3.2), "dist": 2.6, "elev": 6.0, "az": -60.0},
        "Cloud": {"target": (2.3, -1.0, 8.8), "dist": 7.0, "elev": 15.0, "az": 60.0},
    },
}
SPECS = [b for b in V1.BUILDINGS if b[3] in ("Legendary", "Mythic", "Celestial")]
assert [b[0] for b in SPECS] == list(CFG["expect"])

if A.IN_BLENDER:
    from mathutils import Vector, Matrix
    rot_xyz = K.rot_xyz
    G = V1.G

    KOI = {"px": 3.35, "py": 1.0, "zk": 7.9, "phi": 160.0, "droop": 30.0}      # Koinobori pole (x, y), carp height, heading

    def base_tris(bid):
        return A.obj_tris_bl(os.path.join(CFG["v1_export"], "obj", bid + ".obj"), ["Base"])

    def mark(S, bid, x, y, rarity, note, peak=None):
        """roof point: the shipped Base surface below (x, y) seen from above, or with peak=(r, zmin) the highest Base
        vertex within r of (x, y) (an upturned roof-corner tip)"""
        tris = base_tris(bid)
        if peak:
            p = A.peak_near(tris, x, y, peak[0], peak[1])
            assert p is not None, (bid, "no roof corner found")
            x, y, z = p
        else:
            bvh, _ = A.bvh_of(tris)
            z = A.surface_z(bvh, x, y)
        print("[%s] mark %s roof point (%.3f, %.3f, %.3f)" % (SET, bid, x, y, z))
        b = S.builder(bid, "Mark")
        A.build_mark(b, rarity, (x, y, z), GOLD, METAL)
        S.add(bid, "Mark", b, "Base", "mark", {"place": {"roof": A.bl_to_rbx((x, y, z)), "rule": note}})

    def along(b, p0, d, r0, r1, L, mat, sides=6):
        """frustum from p0 along unit d (length L, radius r0 -> r1)"""
        R = Vector((0, 0, 1)).rotation_difference(d).to_matrix()
        b.cyl(p0, r0, L, mat, sides=sides, r2=r1, R=R)

    # ============================================================== the add-ons
    def build_addons(S):
        # ---------------------------------------------------------- marks
        mark(S, "jp_garden_villa", 2.82, 0.53, "Legendary",
             "front-right upturned corner of the lower hall roof (the crowning gable is too close to the top for "
             "the doubled mark; its ridge ends carry gold ornaments)", peak=(0.4, 4.0))
        mark(S, "jp_three_tier_pagoda", -0.8, 0.5, "Legendary",
             "round 2: halfway up the top roof's bare front slope, beside the hip from the front-left corner (round 1 "
             "sat on the corner tip and read as one more pagoda ornament; the apex carries the finial)")
        mark(S, "jp_blossom_castle", 0.25, 0.3, "Mythic",
             "round 2: the top roof's camera-facing (front) bare slope, roof point below y 15.86, between and below "
             "the two gold ridge horns (round 1 sat in front of a lit window among the eave horns)")
        mark(S, "jp_lake_pavilion", -2.25, 1.25, "Mythic",
             "front-left upturned corner of the top roof (the apex carries the gold crown)", peak=(0.4, 11.5))
        mark(S, "jp_sky_pagoda", -1.9, 1.6, "Celestial",
             "front-left upturned corner of the fifth roof (the apex carries the glowing finial)", peak=(0.4, 15.0))

        # ---------------------------------------------------------- blossom castle: pole + Koinobori (round 2)
        # contract 5e ruling 9: a carp about 1.0 long on its pole, clear of the cherry tree, seen against the sky: a
        # tall pole on the right side (outside the first roof's eave, far from the front cherry tree); the carp flies
        # at second-storey height, between the first roof and the second eave, where the line-up camera sees it
        # against the sky past the castle's left edge (seats tried in AD4b_scratch/explore_koi.py)
        bid = "jp_blossom_castle"
        PX, PY, ZK, PHI = KOI["px"], KOI["py"], KOI["zk"], KOI["phi"]
        PT = ZK + 0.3
        pole = S.builder(bid, "KoiPole")
        pole.cyl((PX, PY, G - 0.02), 0.05, PT - G + 0.02, "wood_deep", sides=4, rot=45)
        A.bipyramid(pole, (PX, PY, PT - 0.02), (PX, PY, PT + 0.22), 0.08, 4, GOLD)
        S.add(bid, "KoiPole", pole, "Base", "static")
        b = S.builder(bid, "Koinobori", pivot=(PX, PY, ZK))
        b.cyl((PX, PY, ZK - 0.06), 0.08, 0.12, GOLD, sides=6)                      # collar round the pole
        hd = Vector((math.cos(math.radians(PHI)), math.sin(math.radians(PHI)), 0))
        d = (hd - Vector((0, 0, math.tan(math.radians(KOI["droop"]))))).normalized()   # hangs down
        side = Vector((0, 0, 1)).cross(hd).normalized()
        up = side.cross(d).normalized()
        p0 = Vector((PX, PY, ZK)) + hd * 0.06 - Vector((0, 0, 0.02))
        along(b, p0, d, 0.14, 0.075, 0.72, "koi")                                 # body (mouth at the collar)
        along(b, p0 + d * 0.05, d, 0.152, 0.148, 0.08, "plaster")                 # white eye band
        for s_ in (1, -1):
            b.box(p0 + d * 0.09 + side * (0.15 * s_) + up * 0.04, (0.05, 0.05, 0.05), "eye",
                  Matrix((d, side, up)).transposed())
        tail = p0 + d * 0.70
        for s_ in (1, -1):                      # two-lobed tail: two thin triangle prisms
            pts = [tail, tail + d * 0.28 + up * (0.15 * s_), tail + d * 0.16]
            bm = b.bm
            vs = [bm.verts.new(p + side * 0.02) for p in pts] + [bm.verts.new(p - side * 0.02) for p in pts]
            b._face([vs[0], vs[1], vs[2]], "vermilion")
            b._face([vs[5], vs[4], vs[3]], "vermilion")
            for i in range(3):
                j = (i + 1) % 3
                b._face((vs[j], vs[i], vs[3 + i], vs[3 + j]), "vermilion")
        piv = A.bl_to_rbx((PX, PY, ZK))
        S.add(bid, "Koinobori", b, "Motion", "motion",
              {"axis": [0, 1, 0], "motion": {"flutter": 22}, "period": 7.6, "phase": 0.0,
               "clearance_exempt": [{"p": [round(v, 4) + 0.0 for v in piv], "d": [0, 1, 0], "r": 0.07,
                                     "h": [round(G - 0.1 - ZK, 3), round(PT - ZK, 3)]}],
               "exception": "joint (contract 5e ruling 10): the gold collar round M14_KoiPole; the pole shaft is left "
                            "out of clearance_min, which is measured against everything else (the knob included)"})

        # ---------------------------------------------------------- lake pavilion: Boat (round 2)
        # contract 5e ruling 10: the hull sunk 0.10 into the pond water, 1.3 times larger, swing 5 + bob 0.06
        bid = "jp_lake_pavilion"
        BX, BY, WL, SB = -0.95, 2.05, 0.12, 1.3
        zb = WL - 0.10
        zt = zb + 0.18 * SB
        b = S.builder(bid, "Boat", pivot=(BX, BY, WL))
        top = [(0, 0.55), (-0.2, 0.33), (-0.2, -0.33), (0, -0.55), (0.2, -0.33), (0.2, 0.33)]
        bot = [(0, 0.42), (-0.1, 0.24), (-0.1, -0.24), (0, -0.42), (0.1, -0.24), (0.1, 0.24)]
        b.ring_solid([Vector((BX + SB * x, BY + SB * y, zb)) for x, y in bot],
                     [Vector((BX + SB * x, BY + SB * y, zt)) for x, y in top], "wood_natural", cap_b="wood_deep")
        b.box((BX, BY + 0.05 * SB, zt + 0.02 * SB), (0.4 * SB, 0.08 * SB, 0.05 * SB), "wood_natural")
        V1.beam(b, (BX - 0.12 * SB, BY - 0.3 * SB, zt + 0.03 * SB), (BX + 0.1 * SB, BY + 0.42 * SB, zt + 0.03 * SB),
                0.05 * SB, 0.03 * SB, "wood_deep")
        piv = A.bl_to_rbx((BX, BY, WL))
        S.add(bid, "Boat", b, "Motion", "motion",
              {"axis": [0, 0, 1], "motion": {"swing": 5, "bob": 0.06}, "period": 5.0, "phase": 0.0,
               "clearance_exempt": [{"p": [round(v, 4) + 0.0 for v in piv], "d": [0, 1, 0], "r": 10.0,
                                     "h": [-0.121, 0.001]}],
               "exception": "joint (contract 5e ruling 10): the hull is sunk 0.10 into the pond; the pond's water slab "
                            "(its surface at y 0.12 and its floor face at y 0) is left out of clearance_min, which is "
                            "measured against everything else (bridge, rocks, lotus pads, deck, posts)"})

        # ---------------------------------------------------------- sky pagoda: BellHook + Bell (round 2), Cloud
        # contract 5e ruling 10: a loop on the bell round the hook's pin (no gap); moved to the -X side of the door
        # so that a red wall, not the lit door, is behind it from the line-up camera
        bid = "jp_sky_pagoda"
        bvh, _ = A.bvh_of(base_tris(bid))
        HX, HY = -0.95, 2.2
        hit = bvh.ray_cast(Vector((HX, HY, 3.0)), Vector((0, 0, 1)))
        zu = hit[0].z
        zp = zu - 0.34
        print("[%s] bell: eave underside at (%.2f, %.2f) is z %.3f, pivot z %.3f" % (SET, HX, HY, zu, zp))
        hook = S.builder(bid, "BellHook")
        hook.bounds(HX - 0.025, HX + 0.025, HY - 0.025, HY + 0.025, zp + 0.17, zu + 0.03, "wood_deep")   # rod
        hook.bounds(HX - 0.095, HX + 0.095, HY - 0.025, HY + 0.025, zp + 0.14, zp + 0.18, "wood_deep")  # yoke
        for s_ in (1, -1):                                                                              # cheeks
            hook.bounds(HX + s_ * 0.065 - 0.015, HX + s_ * 0.065 + 0.015, HY - 0.025, HY + 0.025, zp - 0.04,
                        zp + 0.15, "wood_deep")
        hook.bounds(HX - 0.07, HX + 0.07, HY - 0.016, HY + 0.016, zp - 0.016, zp + 0.016, "wood_deep")   # pin
        S.add(bid, "BellHook", hook, "Base", "static")
        b = S.builder(bid, "Bell", pivot=(HX, HY, zp))
        BELL = "gold_dark"                                  # the bell keeps its round-1 bronze (not the mark metal)
        b.cyl((HX, HY, zp - 0.42), 0.17, 0.3, BELL, sides=6, r2=0.1)
        b.cone((HX, HY, zp - 0.12), 0.1, 0.03, BELL, sides=6)
        b.box((HX, HY, zp - 0.56), (0.11, 0.02, 0.26), "plaster")
        A.flat_ring(b, (HX, HY, zp), 0.1, 0.035, 0.04, BELL, 8, R=rot_xyz(y=90))   # the loop round the pin
        piv = A.bl_to_rbx((HX, HY, zp))
        S.add(bid, "Bell", b, "Motion", "motion",
              {"axis": [1, 0, 0], "motion": {"swing": 6}, "period": 3.2, "phase": 0.0,
               "clearance_exempt": [{"p": [round(v, 4) + 0.0 for v in piv], "d": [0, 1, 0], "r": 0.13,
                                     "h": [-0.05, round(zu + 0.04 - zp, 3)]}],
               "exception": "joint (contract 5e ruling 10): the bell's loop hangs on the pin of M14_BellHook; the hook "
                            "(rod, yoke, cheeks, pin) is left out of clearance_min, which is measured against "
                            "everything else (eave, wall, lanterns)"})
        CX, CY, CZ = 2.25, -1.1, 8.8
        b = S.builder(bid, "Cloud", pivot=(CX, CY, CZ))
        b.ico((CX, CY, CZ), 0.42, "plaster", sub=1, scale_=(1.3, 1.0, 0.7))
        b.ico((CX + 0.27, CY + 0.1, CZ - 0.05), 0.3, "plaster", sub=1, scale_=(1.2, 1.0, 0.7))
        S.add(bid, "Cloud", b, "Motion", "motion",
              {"axis": [1, 0, 0], "motion": {"slide": 0.6, "axis": [1, 0, 0], "bob": 0.05}, "period": 14.0,
               "phase": 0.37})


if A.IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        A.run(CFG, V1, SPECS, build_addons, _argv[0] if _argv else "all", _argv[1:])
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            A.check(CFG, recompute="--fast" not in sys.argv)
        else:
            print(__doc__)
