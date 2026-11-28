"""Hatch a City - Medieval M14 wave 3 add-ons (worker AD4; docs/M14_PART4_CONTRACT.md 5d, docs/m14/D5_detail_and_motion_two_list.md
2.2 rows 10 + 15, 2.3, 3.2). Adds pieces to SHIPPED v1 buildings; never re-exports or changes a v1 mesh or palette.

  mv_guild_tower       Legendary  M14_Mark (orb) on the front end of the lucarne ridge
  mv_stone_keep        Legendary  M14_Mark (orb) on the front-centre merlon
  mv_wizard_spire      Mythic     M14_Mark on the cottage ridge; Motion StarMobile (three stars on a fine ring, spin)
  mv_gatehouse_castle  Mythic     M14_Mark on the front-centre merlon; M14_Detail (machicolations, portcullis, two
                                  timber hoardings, ivy; ceiling 560); Motion Pennant (left tower finial, flutter)
  mv_skyhold_castle    Celestial  M14_Mark on the keep's front-centre merlon; M14_Detail (stair lantern posts, drawbridge
                                  with chains, window hoods + sills, ivy) + M14_DetailLights (lantern heads, stage1);
                                  Motion PennantKeep (keep spire pole) + PennantTower (copper tower spike)

Round 2 (AD4b, contract 5e): marks in gold + `iron`; the three pennants rebuilt to the one pennant (0.9 x 0.45, slim
sleeve, flutter 25, 7.0-7.6 s); static M14_PennantTowerPole lengthens the copper tower spike; `reach`, joint exemptions.

Run HEADLESS only (never the interactive Blender / MCP session):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_medieval_m14d.py -- <mode>
Modes: build              build + measure (clearance, box) only, no files written
       all                build, export OBJ/FBX, .mesh, manifest + studio/MedievalManifestM14D.luau, check, renders
       renders [what]     build + renders only (lineup, marks, movers, detail; comma list)
Plain Python 3:
  python art/blender/hac_medieval_m14d.py --check [--fast]   v1 byte-identical, meshes, ceilings, box, clearance
                                                               (recomputed without Blender unless --fast), islands
"""
import os, sys, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402
import hac_medieval_v1 as V1          # noqa: E402  read-only: re-points K to the medieval palette (v1 columns)
import hac_m14d_addons as A           # noqa: E402

THEME, SET = "medieval", "medieval_m14d"
GOLD, METAL = "gold", "iron"                # contract 5e ruling 2: orb / star gold; ring + spindle dark iron
                                            # (round 1 used `copper`, which renders light teal)
CFG = {
    "theme": THEME, "set": SET, "gold": GOLD, "metal": METAL,
    "changed_movers": ["Pennant", "PennantKeep", "PennantTower"],
    "export": os.path.join(PROJ, "art", "export", SET),
    "v1_export": os.path.join(PROJ, "art", "export", "medieval_v1"),
    "v1_script": "art/blender/hac_medieval_v1.py", "v1_palette": "medieval_v1/hac_medieval_palette.png",
    "generator": "art/blender/hac_medieval_m14d.py",
    "luau": os.path.join(PROJ, "studio", "MedievalManifestM14D.luau"),
    "lineup_zc": 10.6, "lineup_h": 2150,
    "expect": {
        "mv_guild_tower": {},
        "mv_stone_keep": {},
        "mv_wizard_spire": {"movers": ["StarMobile"]},
        "mv_gatehouse_castle": {"detail_ceiling": 560, "movers": ["Pennant"]},     # D5 700 cut by 20 %
        "mv_skyhold_castle": {"detail_ceiling": 440, "movers": ["PennantKeep", "PennantTower"]},   # D5 550 - 20 %
    },
    "detail_ids": ["mv_gatehouse_castle", "mv_skyhold_castle"],
    "mover_views": {
        "StarMobile": {"target": (0.26, -0.6, 15.6), "dist": 7.5, "elev": 18.0},
        "Pennant": {"target": (-1.95, -0.6, 16.95), "dist": 4.2, "elev": 18.0},
        "PennantKeep": {"target": (0.5, -0.75, 22.2), "dist": 4.6, "elev": 18.0},
        "PennantTower": {"target": (2.2, -2.3, 13.6), "dist": 4.2, "elev": 18.0, "az": 60.0},
    },
}
SPECS = [b for b in V1.ALL_BUILDINGS if b[3] in ("Legendary", "Mythic", "Celestial")]
assert [b[0] for b in SPECS] == list(CFG["expect"])

if A.IN_BLENDER:
    from mathutils import Vector, Matrix
    rot_xyz = K.rot_xyz
    G = V1.G
    P_SKY = 3.1                     # skyhold plateau (v1 b_skyhold_castle P)
    SWAP = V1.SWAP

    def mark(S, bid, x, y, r, zmin, rarity, note):
        """roof point = the shipped v1 Base surface straight below (x, y), seen from above; must be above zmin"""
        bvh, _ = A.bvh_of(A.obj_tris_bl(os.path.join(CFG["v1_export"], "obj", bid + ".obj"), ["Base"]))
        z = A.surface_z(bvh, x, y)
        assert z is not None and z >= zmin, (bid, "roof point", z, zmin)
        print("[%s] mark %s roof point (%.3f, %.3f, %.3f)" % (SET, bid, x, y, z))
        b = S.builder(bid, "Mark")
        A.build_mark(b, rarity, (x, y, z), GOLD, METAL)
        S.add(bid, "Mark", b, "Base", "mark", {"place": {"roof": A.bl_to_rbx((x, y, z)), "rule": note}})
        return z

    FLAG_L, FLAG_H, FLAG_T = 0.899, 0.45, 0.03      # contract 5e ruling 8: 0.9 from the pole axis, 0.45 at the hoist

    def pennant_piece(S, bid, piece, cx, cy, z0, pole_r, period, phase, ex_lo, ex_hi, ex_r=None, sleeve=None,
                      cloth="banner_red"):
        """the ONE pennant (contract 5e ruling 8): a triangular flag flying to +X off the pole at (cx, cy), hoist z0 ..
        z0 + 0.45, tip 0.9 from the pole axis (0.06 thick); a slim gold sleeve round the pole (outer radius = pole radius
        + half the flag's thickness: as wide as the pole plus the flag's thickness; no taller than the hoist). The sleeve-to-pole joint is
        exempt from the clearance (ruling 10): the pole triangles between ex_lo and ex_hi (all corners within ex_r of
        the axis) are left out of the measure; everything else (roof, finial, banners) stays measured."""
        z1 = z0 + FLAG_H
        zc = (z0 + z1) / 2
        rs = pole_r + FLAG_T
        b = S.builder(bid, piece, pivot=(cx, cy, zc))
        M = Matrix.Translation((cx, cy, 0)) @ rot_xyz(x=90).to_4x4()
        b.prism([(rs - 0.005, z0), (FLAG_L, zc - 0.04), (rs - 0.005, z1)], -FLAG_T, FLAG_T, cloth, M)
        s0, s1 = sleeve or (z0, z1)
        b.cyl((cx, cy, s0), rs, s1 - s0, GOLD, sides=6)
        p = A.bl_to_rbx((cx, cy, zc))
        mot = {"axis": [0, 1, 0], "motion": {"flutter": 25}, "period": period, "phase": phase,
               "clearance_exempt": [{"p": [round(v, 4) + 0.0 for v in p], "d": [0, 1, 0],
                                     "r": round(ex_r or pole_r + 0.02, 3),
                                     "h": [round(ex_lo - zc, 3), round(ex_hi - zc, 3)]}],
               "exception": "joint (contract 5e ruling 10): the gold sleeve round the pole; the pole%s between y %.2f and %.2f "
                            "is left out of clearance_min, which is measured against everything else"
                            % (" and its finial ball" if (ex_r or 0) >= 0.1 else "", ex_lo, ex_hi)}
        S.add(bid, piece, b, "Motion", "motion", mot)

    def pole_piece(S, bid, piece, cx, cy, z0, z1, r, knob):
        """static pole M14_<Piece>Pole (Base) lengthening a stub mast, gold, with a small ball on top"""
        b = S.builder(bid, piece)
        b.cyl((cx, cy, z0), r, z1 - z0, GOLD, sides=4, rot=45)
        b.ico((cx, cy, z1 + knob * 0.7), knob, GOLD, sub=1)
        S.add(bid, piece, b, "Base", "static")

    def tower_frame(b, cx, cy, r, ang, v, w, h, sides=8, mat="stone_buff_dark"):
        """a pointed hood mould over and a sill under a v1 round-tower window (20 tris)"""
        a = math.radians(ang)
        nrm = Vector((math.cos(a), math.sin(a), 0))
        Rw = Matrix.Rotation(a - math.pi / 2, 4, "Z")
        p = Vector((cx, cy, 0)) + nrm * (r * math.cos(math.pi / sides))
        M = Matrix.Translation(p) @ Rw @ SWAP
        hw = (w + 0.28) / 2
        zb = v + h / 2 + 0.1
        b.prism([(-hw, zb), (hw, zb), (0, zb + 0.22)], -0.05, 0.17, mat, M)
        b.box(p + nrm * 0.07 + Vector((0, 0, v - h / 2 - 0.15)), (w + 0.26, 0.2, 0.07), mat, Rw.to_3x3())

    def facade_frame(b, side, dist, C, u, v, w, h, mat="stone_buff_dark"):
        hw = (w + 0.3) / 2
        zb = v + h / 2 + 0.12
        V1.fprism(b, side, dist, C, [(u - hw, zb), (u + hw, zb), (u, zb + 0.22)], -0.05, 0.17, mat)
        R, at = K.facade(side, dist, C)
        b.box(at(u, 0.07, v - h / 2 - 0.16), (w + 0.3, 0.2, 0.07), mat, R)

    def ivy(b, c, nrm_deg, s=(0.55, 0.85)):
        """a flat ivy patch on a wall facing nrm_deg (20 tris)"""
        b.ico(c, 0.8, "hedge", sub=1, scale_=(s[0], 0.16, s[1]), R=rot_xyz(z=nrm_deg - 90), under="leaf_dark")

    def hoarding(b, y_wall, out, x0=-1.15, x1=1.15):
        """timber hoarding (covered gallery) on a gate-block face: gallery, posts, slanted board roof, two braces"""
        s = 1 if out > 0 else -1
        yo = y_wall + out
        b.bounds(x0, x1, min(y_wall, yo), max(y_wall, yo), 7.05, 7.85, "porch_wood")
        for x in (x0 + 0.08, 0.0, x1 - 0.08):
            b.bounds(x - 0.05, x + 0.05, yo - s * 0.02 if s > 0 else yo - 0.04, yo + 0.04 if s > 0 else yo + 0.02,
                     7.0, 7.9, "timber")
        L = abs(out) + 0.18
        b.box(((x0 + x1) / 2, y_wall + s * L / 2, 7.97), (x1 - x0 + 0.2, L / math.cos(math.radians(20)), 0.07),
              "terracotta", rot_xyz(x=-s * 20))
        for x in (x0 + 0.35, x1 - 0.35):
            V1.beam(b, (x, y_wall + s * 0.02, 6.45), (x, yo - s * 0.08, 7.05), 0.1, 0.1, "timber")

    # ============================================================== the add-ons
    def build_addons(S):
        # ---------------------------------------------------------- marks (D5 2.3)
        mark(S, "mv_guild_tower", 1.85, -0.45, 0.2, 11.8, "Legendary",
             "front end of the lucarne ridge on the tower roof (the pyramid top carries the finial and pennant)")
        mark(S, "mv_stone_keep", 0.0, 1.01, 0.25, 10.3, "Legendary",
             "front-centre merlon over the banner (bartizans have finials, the roof house has the flag)")
        mark(S, "mv_wizard_spire", -2.275, 1.62, 0.25, 3.4, "Mythic",
             "front end of the cottage ridge (the hat apex carries the star finial)")
        mark(S, "mv_gatehouse_castle", 0.0, 0.68, 0.25, 9.0, "Mythic",
             "front-centre merlon over the gate (tower cones have finials, the hip roof has the flag)")
        mark(S, "mv_skyhold_castle", -1.24, 0.59, 0.25, 15.3, "Celestial",
             "front-left corner merlon of the keep (the spire carries flag and star; the front-centre merlon was too "
             "close to the lantern stage for the ring)")

        # ---------------------------------------------------------- wizard spire: StarMobile
        bid = "mv_wizard_spire"
        C3 = (0.6, -0.83)                      # hat base centre (v1: TX + 0.05, TY + 0.02); apex offset (-0.45, 0.3)
        ZR = 15.85
        f = (ZR - 11.9) / 5.25
        ax = (C3[0] - 0.45 * f, C3[1] + 0.3 * f)
        b = S.builder(bid, "StarMobile", pivot=(ax[0], ax[1], ZR))
        A.flat_ring(b, (ax[0], ax[1], ZR), 0.98, 0.91, 0.035, GOLD, 8)
        for k, ang in enumerate((-60.0, 60.0, 180.0)):
            a = math.radians(ang)
            p = Vector((ax[0] + 0.945 * math.cos(a), ax[1] + 0.945 * math.sin(a), ZR + 0.02 + 0.24 * 0.81 + 0.01))
            A.star3d(b, p, 0.24, 0.07, GOLD, R=rot_xyz(z=ang - 90))
        S.add(bid, "StarMobile", b, "Motion", "motion",
              {"axis": [0, 1, 0], "motion": {"spin": 1}, "period": 18.0, "phase": 0.0})

        # ---------------------------------------------------------- gatehouse: detail + Pennant
        bid = "mv_gatehouse_castle"
        d = S.builder(bid, "Detail")
        TY = -0.6
        for s in (-1, 1):                                       # machicolation brackets under both tower corbels
            tx = 2.3 * s
            inner = 180.0 if s > 0 else 0.0
            for i in range(10):
                ang = 18.0 + 36.0 * i
                if abs(((ang - inner) + 180) % 360 - 180) < 55:
                    continue
                a = math.radians(ang)
                d.box((tx + 1.1 * math.cos(a), TY + 1.1 * math.sin(a), 10.63), (0.22, 0.16, 0.34),
                      "stone_buff_dark", rot_xyz(z=ang))
        YP = 0.475                                              # portcullis in the front arch (wall 0.25..0.7)
        for u in (-0.6, -0.2, 0.2, 0.6):
            top = 2.65 + math.sqrt(0.85 ** 2 - u ** 2) + 0.06
            d.bounds(u - 0.04, u + 0.04, YP - 0.04, YP + 0.04, 2.42, top, "iron")
            d.cone((u, YP, 2.43), 0.06, -0.16, "iron", sides=4, rot=45)
        d.bounds(-0.88, 0.88, YP - 0.035, YP + 0.035, 2.56, 2.64, "iron")
        hw = math.sqrt(0.85 ** 2 - (3.0 - 2.65) ** 2) + 0.03
        d.bounds(-hw, hw, YP - 0.035, YP + 0.035, 2.96, 3.04, "iron")
        hoarding(d, 0.7, 0.5)                                   # timber hoardings, front and back of the gate block
        hoarding(d, -1.9, -0.5)
        ivy(d, (2.3, -3.47, 1.35), -90)                         # ivy: curtain stubs (back, sides), towers
        ivy(d, (-2.3, -3.47, 0.95), -90, (0.5, 0.7))
        ivy(d, (2.62, -2.15, 2.5), 0, (0.6, 0.8))
        ivy(d, (-2.62, -2.85, 1.7), 180, (0.55, 0.75))
        a = math.radians(60)
        ivy(d, (2.3 + 1.07 * math.cos(a), TY + 1.07 * math.sin(a), 1.55), 60, (0.45, 0.8))
        ivy(d, (3.36, TY - 0.2, 3.2), 0, (0.45, 0.9))
        ivy(d, (-3.36, TY - 0.4, 2.4), 180, (0.45, 0.8))
        S.add(bid, "Detail", d, "Base", "detail")
        # v1 finial: pole r 0.05 from 16.49 to 17.29, the cone apex at 16.74 inside it, the gold ball r 0.11 at 17.32
        pennant_piece(S, bid, "Pennant", -2.3, TY, 16.78, 0.05, 7.1, 0.0, 16.45, 17.45, ex_r=0.12,
                      sleeve=(16.83, 17.19))

        # ---------------------------------------------------------- skyhold: detail + two pennants
        bid = "mv_skyhold_castle"
        P = P_SKY
        d = S.builder(bid, "Detail")
        li = S.builder(bid, "DetailLights")
        for x, z in ((2.24, G + (P - G) * 3 / 8), (1.04, G + (P - G) * 6 / 8)):     # lantern posts on the stair
            K.post_lantern(d, li, x, 3.2, z, h=1.1, mat="iron", s=0.9)
        d.bounds(-0.22, 0.62, 1.86, 2.85, P, P + 0.07, "porch_wood")               # lowered drawbridge + chains
        for y in (2.12, 2.6):
            d.bounds(-0.23, 0.63, y - 0.03, y + 0.03, P + 0.07, P + 0.1, "iron")
        for x in (-0.18, 0.58):
            V1.beam(d, (x, 1.88, 4.5), (x, 2.78, P + 0.1), 0.045, 0.045, "iron")
        WX0, WX1, WY0, WY1 = -2.55, 2.55, -3.05, 1.85
        for cx, cy, r, wins in ((WX0, WY1, 0.85, ((90, P + 3.6), (160, P + 5.3))),
                                (WX1, WY1, 0.72, ((90, P + 3.2),)),
                                (WX0 + 0.25, WY0 + 0.55, 0.9, ((90, P + 6.0), (180, P + 8.4), (20, P + 8.4)))):
            for ang, v in wins:
                tower_frame(d, cx, cy, r, ang, v, 0.36, 0.8)
        sx0, sy0 = WX1 - 0.75, WY0 + 0.75
        facade_frame(d, "front", sy0 + 0.75, (sx0, 0), 0.0, P + 5.6, 0.3, 0.8)
        facade_frame(d, "right", sx0 + 0.75, (0, sy0), 0.0, P + 5.6, 0.3, 0.8)
        KX, KY, KW = 0.1, -0.75, 2.6
        facade_frame(d, "back", -(KY - KW / 2), (KX, 0), 0.0, P + 9.4, 0.3, 0.9)
        facade_frame(d, "left", -(KX - KW / 2), (0, KY), 0.0, P + 9.4, 0.3, 0.9)
        ivy(d, (-0.6, WY0 - 0.02, 4.1), -90, (0.6, 0.8))                            # back curtain wall
        ivy(d, (1.0, WY0 - 0.02, 3.75), -90, (0.5, 0.65))
        ivy(d, (WX1 + 0.02, -1.6, 4.4), 0, (0.5, 0.75))                             # right curtain wall
        ivy(d, (WX0 - 0.02, -0.4, 4.2), 180, (0.5, 0.7))                            # left curtain wall
        S.add(bid, "Detail", d, "Base", "detail")
        S.add(bid, "DetailLights", li, "stage1_lights", "detail")
        top = 14.6 + 0.45 + 2.36 + 4.0                                # keep spire tip (v1: SZ + 4.0)
        # keep spire pole r 0.06 from 21.11 to 23.61 (ball r 0.16 at 21.46, the v1 blue banner from 22.71 up)
        pennant_piece(S, bid, "PennantKeep", KX, KY, top + 0.44, 0.06, 7.0, 0.0, 21.0, 23.7)
        # copper tower: the v1 gold spike (r 0.05, 12.55 .. 13.15) is a stub: a static pole lengthens it to 14.0
        zc = P + 7.55 + 2.0                                                         # copper tower apex (12.65)
        pole_piece(S, bid, "PennantTowerPole", sx0, sy0, zc + 0.35, 14.0, 0.05, 0.08)
        pennant_piece(S, bid, "PennantTower", sx0, sy0, 13.40, 0.05, 7.6, 0.37, 12.5, 14.01, ex_r=0.07)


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
