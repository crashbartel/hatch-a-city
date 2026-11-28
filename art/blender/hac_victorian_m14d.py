"""Hatch a City - Victorian M14 wave 3 ADD-ONS (worker AD3; contract docs/M14_PART4_CONTRACT.md 5d, plan
docs/m14/D5_detail_and_motion_two_list.md). Adds pieces to SHIPPED v1 buildings; never re-exports a v1 mesh.

  vc_turret_mansion       Legendary  mark
  vc_clock_conservatory   Legendary  mark
  vc_raven_tower_house    Mythic     mark, Pennant (flutter) on a staff at the back end of the house gable ridge
  vc_moonlit_manor        Mythic     mark, StarOrbit (spin) round the crescent mast (+ a static hub)
  vc_star_observatory     Celestial  mark, detail (dome slit with shutter rails, wing cresting, glass conservatory
                                     bay at the back with a lit pane), MoonOrbit (spin, + hub), Pennant (flutter) on a
                                     new slim pole above the LEFT turret's finial (round 2, AD3b)
Round 2 (AD3b, contract 5e): dark vc_iron spindle + ring, the one star crown (100 tris), the one pennant of ruling 8
(sleeve joint exempt, listed in `exceptions`), larger MoonOrbit / StarOrbit, re-seated marks; renders write *_r2 files.

Pipeline: art/blender/hac_victorian_v1.py is IMPORTED READ-ONLY (it re-points the shared kit to the victorian palette
and gives its helpers); the shipped v1 OBJs are imported read-only as the modelling reference (exactly what ships);
the add-ons are built in the same building space with art/blender/hac_m14d_ad3_kit.py and exported ALONE to
art/export/victorian_m14d/ (manifest hac-addon-m14/1) + studio/VictorianManifestM14D.luau. Colours: v1 palette
columns only (the template's own Base texture is used in Studio). Nothing is written under art/export/victorian_v1/.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_victorian_m14d.py -- <mode>
Modes: stats (build + numbers), all (build, export, convert, measure, manifest + Luau, check, renders), render
Plain Python 3:
  python art/blender/hac_victorian_m14d.py --check
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only
import hac_victorian_v1 as V1         # noqa: E402  v1 generator, read-only (its import re-points K: victorian palette)
import hac_m14d_ad3_kit as A          # noqa: E402

THEME, SET = "victorian", "victorian_m14d"
EXPORT = os.path.join(PROJ, "art", "export", SET)
V1_EXPORT = os.path.join(PROJ, "art", "export", "victorian_v1")
LUAU = os.path.join(PROJ, "studio", "VictorianManifestM14D.luau")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "AD3")
GOLD, METAL = "vc_gold", "vc_iron"             # 5e ruling 2: orb / star vc_gold, spindle + ring the near-black vc_iron
ORDER = ["vc_turret_mansion", "vc_clock_conservatory", "vc_raven_tower_house", "vc_moonlit_manor",
         "vc_star_observatory"]
# where each mark stands (Blender x, y; z from a ray on the shipped mesh) and why (D5 2.3 placement rule)
MARKS = {
    "vc_turret_mansion": ((-1.9, -0.2), "on the front wing's gable ridge (the tower spire and the wing's front gable "
                                        "end carry finials)"),
    "vc_clock_conservatory": ((1.25, 0.25), "on the front-left corner of the clock tower's iron belfry deck beside "
                                            "the brass dome (the dome and the rotunda carry finials)"),
    "vc_raven_tower_house": ((-1.45, 0.55), "on the house gable ridge, between the front finial and the pennant "
                                           "staff (the tower spire carries the raven vane); round 2: slid 0.85 toward "
                                           "the front finial so it no longer lines up with the chimney behind it"),
    "vc_moonlit_manor": ((2.05, -1.0), "on the right wing's mansard top behind the cresting (the pavilion carries "
                                       "the crescent and its front corners finials; the belvedere cap has no room for "
                                       "the 1.2-wide ring next to the star orbit)"),
    "vc_star_observatory": ((2.45, -2.0), "on the right wing's mansard top inside the new cresting, the side that "
                                          "faces the line-up camera (the star mast, the turrets and the gallery corners "
                                          "carry finials; the gallery deck is too narrow for the 1.2-wide ring); round 2: "
                                          "moved to the back outer corner of that top, clear of the front turret's "
                                          "finial on screen (the pennant now flies from the other turret)"),
}
FLUTTER = {"flutter": 25}                       # 5e ruling 8
PENNANT_TRIS = 40
SPEC = {
    "vc_turret_mansion": {"rarity": "Legendary", "ceiling": 0, "movers": {}},
    "vc_clock_conservatory": {"rarity": "Legendary", "ceiling": 0, "movers": {}},
    "vc_raven_tower_house": {"rarity": "Mythic", "ceiling": 0,
                             "movers": {"Pennant": {"motions": FLUTTER, "period": 7.6, "tris": PENNANT_TRIS}}},
    "vc_moonlit_manor": {"rarity": "Mythic", "ceiling": 0,
                         "movers": {"StarOrbit": {"motions": {"spin": 1}, "period": 16.0, "tris": 48}}},
    "vc_star_observatory": {"rarity": "Celestial", "ceiling": 560,          # D5 700 cut by 20 %
                            "movers": {"MoonOrbit": {"motions": {"spin": 1}, "period": 20.0, "tris": 48},
                                       "Pennant": {"motions": FLUTTER, "period": 7.4, "tris": PENNANT_TRIS}}},
}
JOINT = ("joint exempt from clearance_min (contract 5e ruling 10): the Pennant's cloth sleeve round its own pole "
         "M14_%s; clearance_min is measured against everything else")
EXCEPTIONS = {"vc_raven_tower_house": {"Pennant": JOINT % "PennantStaff"},
              "vc_star_observatory": {"Pennant": JOINT % "PennantPole"}}
DETAIL_IDS = ["vc_star_observatory"]
GENERATOR = "art/blender/hac_victorian_m14d.py"


def ctx():
    v1m = json.load(open(os.path.join(V1_EXPORT, "manifest.json"), encoding="utf-8"))
    return {"K": K, "theme": THEME, "set": SET, "export": EXPORT, "v1_export": V1_EXPORT, "v1_set": "victorian_v1",
            "luau": LUAU, "generator": GENERATOR, "v1_generator": "art/blender/hac_victorian_v1.py", "order": ORDER,
            "spec": SPEC, "guard": A.baseline(THEME), "evid": EVID, "lineup_zc": 10.0, "detail_ids": DETAIL_IDS,
            "exceptions": EXCEPTIONS, "scratch": os.path.join(PROJ, "AD3b_scratch", "r2_" + THEME),
            "names": {b: v1m["buildings"][b]["name"] for b in ORDER},
            "rarity": {b: v1m["buildings"][b]["rarity"] for b in ORDER}}


try:
    import bpy
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

if IN_BLENDER:
    PEN_L, PEN_H = 0.9, 0.45   # 5e ruling 8: flag 0.9 from the pole axis to the tip, 0.45 at the hoist

    def add_mark(AO, bid):
        (x, y), why = MARKS[bid]
        z = A.roof_z(bid, x, y)
        rar = SPEC[bid]["rarity"]
        b = AO.new(bid, "Mark", "Base", "mark")
        top = A.mark(b, rar, (x, y, z), GOLD, METAL)
        SPEC[bid]["mark_info"] = {"roofPoint": A.bl_to_rbx((x, y, z)), "roofY": round(z, 4), "topY": round(top, 4),
                                  "where": why, "at_bl": [x, y, z], "height": top - z}

    def add_pennant(AO, bid, axis_xy, z_top, phase_shift, period, direction, cloth, pole):
        """the one pennant of 5e ruling 8 (A.pennant_r2): cloth sleeve on the pole + flag; the sleeve is the joint"""
        b = AO.new(bid, "Pennant", "Motion", "motion", pivot=(axis_xy[0], axis_xy[1], z_top), axis=(0, 0, 1),
                   motions=FLUTTER, period=period, phaseShift=phase_shift, tipRadius=PEN_L, clearanceExempt=[pole])
        A.pennant_r2(b, axis_xy, z_top, direction, cloth, length=PEN_L, h=PEN_H)

    # ---------------------------------------------------------------- Raven Tower House: Pennant on a ridge staff
    def raven(AO):
        bid = "vc_raven_tower_house"
        sx, sy = -1.45, -1.8          # round 2: 0.75 forward along the ridge, clear of the tower balcony on screen
        z = A.roof_z(bid, sx, sy)
        st = AO.new(bid, "PennantStaff", "Base", "motion_static")
        top = z + 1.55
        A.ngon_cyl(st, (sx, sy), 0.035, z - 0.15, top, "vc_iron", n=4, rot=45)
        add_pennant(AO, bid, (sx, sy), top - 0.03, 0.0, 7.6, 150.0, "vc_plum", "PennantStaff")

    # ---------------------------------------------------------------- Moonlit Manor: StarOrbit round the crescent mast
    def moonlit(AO):
        """round 2 (5e ruling 15): a larger star (r 0.30) on a thicker arm that starts over the hub round the mast;
        reach at most 1.0"""
        bid = "vc_moonlit_manor"
        cx, cy, zo, R, rs = 0.0, -0.45, 15.65, 0.68, 0.30
        hub = AO.new(bid, "StarOrbitHub", "Base", "motion_static")
        A.ngon_cyl(hub, (cx, cy), 0.2, zo - 0.2, zo - 0.13, GOLD, n=6)
        b = AO.new(bid, "StarOrbit", "Motion", "motion", pivot=(cx, cy, zo), axis=(0, 0, 1), motions={"spin": 1},
                   period=16.0, phaseShift=0.0, tipRadius=R + rs)
        A.beam_m(b, (cx + 0.16, cy, zo), (cx + R - 0.05, cy, zo), 0.06, 0.06, GOLD)
        A.star_bipyramid(b, Matrix.Translation((cx + R, cy, zo)), rs, rs * 0.45, 0.1, GOLD)

    # ---------------------------------------------------------------- Starglass Observatory: detail + two movers
    def observatory(AO):
        bid = "vc_star_observatory"
        base = AO.new(bid, "Detail", "Base", "detail")
        lit = AO.new(bid, "DetailLights", "stage1_lights", "detail")
        # (a) the dome slit: a dark strip over the three old slit boxes, between two raised brass shutter rails
        TCY, Z0, R = -0.25, 16.7, 1.34
        def arc(rs, x, n=7, a0=0.05, a1=1.30):
            pts = []
            for i in range(n):
                a = a0 + (a1 - a0) * i / (n - 1)
                pts.append(((x, TCY + rs * math.cos(a), Z0 + rs * math.sin(a)), (0, math.cos(a), math.sin(a))))
            return pts
        A.ribbon(base, arc(R + 0.075, 0.0), (1, 0, 0), 0.44, 0.07, "vc_iron")
        for x in (-0.27, 0.27):
            A.ribbon(base, arc(R + 0.13, x), (1, 0, 0), 0.08, 0.12, "vc_brass_dark")
        # (b) iron cresting on the wing mansard tops (front edge + outer edge, both wings)
        zt = A.roof_z(bid, -2.2, -1.0)
        for s in (-1, 1):
            V1.cresting(base, (s * 1.75, -0.38), (s * 2.55, -0.38), zt, n=3)
            V1.cresting(base, (s * 2.57, -0.5), (s * 2.57, -2.1), zt, n=3)
        # (c) the glass conservatory bay at the back of the wing, iron frame, a warm pane
        G, YB0, YB1, X1 = 0.2, -3.42, -2.72, 1.1
        A.box_m(base, Matrix.Translation((0, (YB0 + YB1) / 2, (G + 0.75) / 2)), (2 * X1 + 0.1, YB1 - YB0 + 0.08,
                                                                                 0.75 - G), "vc_stone")
        A.box_m(base, Matrix.Translation((0, (YB0 + YB1) / 2 + 0.02, 1.55)), (2 * X1, YB1 - YB0, 1.6), "glass_light")
        for x in (-X1, X1):
            A.box_m(base, Matrix.Translation((x, YB0, 1.55)), (0.1, 0.1, 1.62), "vc_iron")
        for x in (-0.37, 0.37):
            A.box_m(base, Matrix.Translation((x, YB0 - 0.01, 1.55)), (0.07, 0.06, 1.6), "vc_iron")
        A.beam_m(base, (-X1 - 0.05, YB0, 2.36), (X1 + 0.05, YB0, 2.36), 0.1, 0.1, "vc_iron")
        A.beam_m(base, (-X1 - 0.05, YB0, 0.79), (X1 + 0.05, YB0, 0.79), 0.1, 0.08, "vc_cream")
        roof = [(YB1 + 0.02, 2.95), (YB0 - 0.1, 2.33), (YB1 + 0.02, 2.33)]
        A.shell(base, [(-X1 - 0.08, y, z) for y, z in roof] + [(X1 + 0.08, y, z) for y, z in roof],
                [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)],
                ["glass_light", "glass_light", "glass_light", "vc_iron", "vc_cream"])
        A.box_m(lit, Matrix.Translation((0, YB0 - 0.03, 1.55)), (0.62, 0.04, 1.25), "lit_warm")
        # MoonOrbit: a 3D crescent on a fine arm circling the star mast below the star (+ a static gold hub)
        # round 2 (5e rulings 10, 15): the crescent 1.75 x larger (r 0.35) and the arm thicker, running from over the
        # hub round the mast INTO the crescent's back (no gap); reach at most 1.0
        mz, R2, r = 20.48, 0.62, 0.35
        hub = AO.new(bid, "MoonOrbitHub", "Base", "motion_static")
        A.ngon_cyl(hub, (0.0, TCY), 0.27, mz - 0.2, mz - 0.13, GOLD, n=6)
        mo = AO.new(bid, "MoonOrbit", "Motion", "motion", pivot=(0.0, TCY, mz), axis=(0, 0, 1), motions={"spin": 1},
                    period=20.0, phaseShift=0.0, tipRadius=R2 + r)
        A.beam_m(mo, (0.22, TCY, mz), (R2 + 0.3 * r, TCY, mz), 0.06, 0.06, GOLD)
        outer = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in (45, 112.5, 180, 247.5, 315)]
        c0 = 0.42 * r
        ri = math.hypot(r * math.cos(math.radians(45)) - c0, r * math.sin(math.radians(45)))
        a0 = math.degrees(math.atan2(-r * math.sin(math.radians(45)), r * math.cos(math.radians(45)) - c0))
        inner = [(c0 + ri * math.cos(math.radians(a0 - k * (360 + 2 * a0) / 5)),
                  ri * math.sin(math.radians(a0 - k * (360 + 2 * a0) / 5))) for k in range(1, 5)]
        poly = outer + inner
        n = len(poly)
        pts = [(u, 0.06, v) for u, v in poly] + [(u, -0.06, v) for u, v in poly]
        faces = [tuple(range(n)), tuple(n + k for k in reversed(range(n)))]
        faces += [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)]
        A.shell(mo, pts, faces, "vc_cream", Matrix.Translation((R2, TCY, mz)) @ Matrix.Rotation(math.radians(180), 4, "Z"))
        # Pennant (round 2, 5e ruling 8): moved to the LEFT corner turret, whose finial stands clear of the tower on
        # screen, on a new slim pole above its gold ball (finial staff r 0.05, ball r 0.1 at 9.98), flag pointing to the
        # front so the whole flag is against the sky; vc_rose (the plum cloth vanished against the plum tower)
        px, py = -3.05, 0.15
        zb = A.roof_z(bid, px, py)
        assert abs(zb - 10.08) < 0.05, ("left turret finial ball top", zb)
        pole = AO.new(bid, "PennantPole", "Base", "motion_static")
        ptop = zb + 0.62
        A.ngon_cyl(pole, (px, py), 0.035, zb - 0.06, ptop, "vc_iron", n=4, rot=45)
        add_pennant(AO, bid, (px, py), ptop - 0.03, 0.37, 7.4, 100.0, "vc_rose", "PennantPole")

    def build_all():
        mats = A.setup(K, V1_EXPORT, V1.PALETTE_FILE)
        for bid in ORDER:
            A.import_v1(K, V1_EXPORT, bid, mats)
        AO = A.AddOns(K, mats)
        for bid in ORDER:
            add_mark(AO, bid)
        raven(AO)
        moonlit(AO)
        observatory(AO)
        objs = AO.finish()
        for bid in ORDER:
            vb = A.v1_object(bid)
            SPEC[bid]["top_bl"] = max(v.co.z for v in vb.data.vertices)
        return objs

    def stats(objs):
        for bid in ORDER:
            row = {}
            for ob, meta in objs[bid]:
                row[meta["piece"]] = A.tris_of(ob)
            print("[victorian_m14d] %-22s %s" % (bid, row))

    def main(mode):
        c = ctx()
        A.assert_guard(THEME, c["guard"])
        objs = build_all()
        stats(objs)
        if mode in ("all", "export"):
            build = A.export(K, c, objs, SPEC)
            man = A.convert_and_measure(c, build)
            A.write_outputs(c, man)
            A.check(c, recompute=False)
        if mode in ("all", "render"):
            A.renders_r2(K, c, objs)       # round 2: *_r2 files only (round-1 sheets are kept)
        A.assert_guard(THEME, c["guard"])
        print("[victorian_m14d] DONE", mode)


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        main(_argv[0] if _argv else "stats")
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            A.check(ctx())
        elif "--sheets" in sys.argv:
            A.compose_r2(ctx())
        else:
            print(__doc__)
