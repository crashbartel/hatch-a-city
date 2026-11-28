"""Hatch a City - Industrial M14 wave 3 ADD-ONS (worker AD3; contract docs/M14_PART4_CONTRACT.md 5d, plan
docs/m14/D5_detail_and_motion_two_list.md). Adds pieces to SHIPPED v1 buildings; never re-exports a v1 mesh.

  in_gasworks_studio      Legendary  mark
  in_concrete_library     Legendary  mark, detail (copper reading bay with a lit window and board-formed fins on the
                                     plain sides, sawtooth skylight on the roof; planter troughs on the back ledge)
  in_smokestack_foundry   Mythic     mark, detail (walkway bridge between the chimneys, chimney ladders and iron
                                     bands, a static jib with a crate stack; coal carts), VentTurbine (spin)
  in_crane_yard           Mythic     mark, detail (two rail tracks with buffer stops, stacked teal / mustard
                                     containers, operator ladder, girder walkway rail, small brick lamp room with a lit
                                     lamp; flower barrows), Anemometer (spin) on a mast at the girder's left end
  in_monolith_powerhouse  Celestial  mark, detail (two arched back windows mirroring the front + lit back panes, steel
                                     truss bridges between the side pylons, chimney caps and bands), Beacon (spin,
                                     emissive) round the crown spire on a static plate, VentTurbine (spin) on the hall roof

Round 2 (AD3b, contract 5e): dark steel_black spindle + ring, the one star crown (100 tris), a mustard fin on both
VentTurbines, a larger Anemometer (k 1, 10 s), re-seated gasworks / crane-yard / powerhouse marks, the crane-yard
containers moved clear of the lit window; renders write *_r2 files (`--sheets` composes the labelled ones).

Pipeline: as art/blender/hac_victorian_m14d.py (v1 generator imported read-only for its palette and helpers, shipped
v1 OBJs as the reference, add-ons only exported to art/export/industrial_m14d/ + studio/IndustrialManifestM14D.luau).

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_industrial_m14d.py -- <mode>
Modes: stats, all, render.   Plain Python 3:  python art/blender/hac_industrial_m14d.py --check
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only
import hac_industrial_v1 as V1        # noqa: E402  v1 generator, read-only (its import re-points K: industrial palette)
import hac_m14d_ad3_kit as A          # noqa: E402

THEME, SET = "industrial", "industrial_m14d"
EXPORT = os.path.join(PROJ, "art", "export", SET)
V1_EXPORT = os.path.join(PROJ, "art", "export", "industrial_v1")
LUAU = os.path.join(PROJ, "studio", "IndustrialManifestM14D.luau")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "AD3")
GOLD, METAL = "mustard", "steel_black"         # 5e ruling 2: orb / star mustard, spindle + ring the near-black steel_black
ORDER = ["in_gasworks_studio", "in_concrete_library", "in_smokestack_foundry", "in_crane_yard",
         "in_monolith_powerhouse"]
MARKS = {
    "in_gasworks_studio": ((0.9, -1.45), "on the concrete roof of the glass drum, toward its back and to the left of "
                                         "the steam vent as the camera sees it (round 2: the first seat hid the orb "
                                         "behind the front frame column and its mustard cap; the six frame columns "
                                         "carry mustard caps)"),
    "in_concrete_library": ((-2.5, -2.6), "on the round stair drum (the slab tower is the building's top: no room "
                                          "above it)"),
    "in_smokestack_foundry": ((-1.5, 1.0), "on the front-left corner of the glass box roof (the chimney tops carry "
                                           "the steam)"),
    "in_crane_yard": ((-2.4, -2.3), "on the depot's gable ridge (the girder top is 1.2 below the beacon top: no "
                                    "room for the 1.6-tall mark there); round 2: slid 1.2 along the ridge toward the "
                                    "back gable end, clear of the hanging basket, in the gantry's open frame"),
    "in_monolith_powerhouse": ((-1.9, 1.15), "on the front corner of the lower crown tier's concrete cap that the "
                                             "line-up camera sees past the chimneys (the spire carries the lit finial "
                                             "and the beacon; the chimney tops carry steam); round 2: moved 0.35 out "
                                             "and 0.25 forward to the cap's outer corner, so the star and orb stand "
                                             "against the sky instead of the amber glass of the upper tier"),
}
SPIN2 = {"spin": 2}
SPEC = {
    "in_gasworks_studio": {"rarity": "Legendary", "ceiling": 0, "movers": {}},
    "in_concrete_library": {"rarity": "Legendary", "ceiling": 440, "movers": {}},             # 550 - 20 %
    "in_smokestack_foundry": {"rarity": "Mythic", "ceiling": 560,                             # 700 - 20 %
                              "movers": {"VentTurbine": {"motions": SPIN2, "period": 12.0, "tris": 60}}},
    "in_crane_yard": {"rarity": "Mythic", "ceiling": 800,                                     # 1,000 - 20 %
                      "movers": {"Anemometer": {"motions": {"spin": 1}, "period": 10.0, "tris": 72}}},
    "in_monolith_powerhouse": {"rarity": "Celestial", "ceiling": 720,                         # 900 - 20 %
                               "movers": {"Beacon": {"motions": {"spin": 1}, "period": 10.0, "tris": 60},
                                          "VentTurbine": {"motions": SPIN2, "period": 12.0, "tris": 60}}},
}
DETAIL_IDS = ["in_concrete_library", "in_smokestack_foundry", "in_crane_yard", "in_monolith_powerhouse"]
GENERATOR = "art/blender/hac_industrial_m14d.py"


def ctx():
    v1m = json.load(open(os.path.join(V1_EXPORT, "manifest.json"), encoding="utf-8"))
    return {"K": K, "theme": THEME, "set": SET, "export": EXPORT, "v1_export": V1_EXPORT, "v1_set": "industrial_v1",
            "luau": LUAU, "generator": GENERATOR, "v1_generator": "art/blender/hac_industrial_v1.py", "order": ORDER,
            "spec": SPEC, "guard": A.baseline(THEME), "evid": EVID, "lineup_zc": 11.0, "detail_ids": DETAIL_IDS,
            "exceptions": {}, "scratch": os.path.join(PROJ, "AD3b_scratch", "r2_" + THEME),
            "detail_r2": [("in_crane_yard", (-1.2, -1.0, 2.2), 6.5)],
            "names": {b: v1m["buildings"][b]["name"] for b in ORDER},
            "rarity": {b: v1m["buildings"][b]["rarity"] for b in ORDER}}


try:
    import bpy
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

if IN_BLENDER:
    G = 0.2
    FIN_R = 0.42
    T = Matrix.Translation
    box, beam, rod, cyl, shell = A.box_m, A.beam_m, A.tri_rod, A.ngon_cyl, A.shell

    def add_mark(AO, bid):
        (x, y), why = MARKS[bid]
        z = A.roof_z(bid, x, y)
        b = AO.new(bid, "Mark", "Base", "mark")
        top = A.mark(b, SPEC[bid]["rarity"], (x, y, z), GOLD, METAL)
        SPEC[bid]["mark_info"] = {"roofPoint": A.bl_to_rbx((x, y, z)), "roofY": round(z, 4), "topY": round(top, 4),
                                  "where": why, "at_bl": [x, y, z], "height": top - z}

    def ridge_prism(b, x0, x1, prof, mats):
        """closed (y, z) triangle profile extruded along X"""
        pts = [(x0, y, z) for y, z in prof] + [(x1, y, z) for y, z in prof]
        shell(b, pts, [(2, 1, 0), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], mats)

    # ---------------------------------------------------------------- the roof ventilator (VentTurbine)
    def vent_turbine(AO, bid, x, y, phase_shift):
        z = A.roof_z(bid, x, y)
        mt = AO.new(bid, "TurbineMount", "Base", "motion_static")
        cyl(mt, (x, y), 0.12, z - 0.05, z + 0.22, "steel_black", n=6)
        z0, r0, r1, r2 = z + 0.31, 0.14, 0.243, 0.14
        b = AO.new(bid, "VentTurbine", "Motion", "motion", pivot=(x, y, z0), axis=(0, 0, 1), motions=SPIN2,
                   period=12.0, phaseShift=phase_shift, tipRadius=FIN_R)
        n = 6
        ring = lambda r, zz, tw: [(x + r * math.cos(math.radians(tw) + 2 * math.pi * k / n),  # noqa: E731
                                   y + r * math.sin(math.radians(tw) + 2 * math.pi * k / n), zz) for k in range(n)]
        pts = ring(r0, z0, 0) + ring(r1, z0 + 0.2, 30) + ring(r2, z0 + 0.38, 60) + [(x, y, z0 + 0.46)]
        faces = [tuple(reversed(range(n)))]
        mats = ["steel_grey"]
        for k in range(n):
            j = (k + 1) % n
            faces.append((k, j, n + j, n + k))
            mats.append(("steel_grey", "concrete_raw")[k % 2])
        for k in range(n):
            j = (k + 1) % n
            faces.append((n + k, n + j, 2 * n + j, 2 * n + k))
            mats.append(("steel_grey", "concrete_raw")[k % 2])
        for k in range(n):
            faces.append((2 * n + k, 2 * n + (k + 1) % n, 3 * n))
            mats.append("steel_grey")
        shell(b, pts, faces, mats)
        A.bipyramid(b, T((x, y, z0 + 0.43)), 4, 0.05, 0.0, 0.04, 0.14, GOLD, rot=45)
        # round 2 (5e ruling 15): ONE mustard fin on one side, so the turn of the round bulb shows; reach 0.42 keeps
        # spin k 2 / 12 s under 0.45 studs per second
        fin = [(0.13, z0 + 0.04), (FIN_R, z0 + 0.13), (FIN_R, z0 + 0.30), (0.11, z0 + 0.38)]
        A.prism_pts(b, T((x, y, 0)), fin, 0.025, GOLD)

    # ---------------------------------------------------------------- Concrete Library
    def library(AO):
        bid = "in_concrete_library"
        b = AO.new(bid, "Detail", "Base", "detail")
        lit = AO.new(bid, "DetailLights", "stage1_lights", "detail")
        ex = AO.new(bid, "DetailExtras", "stage2_extras", "detail")
        # copper-clad reading bay on the plain left face of level 2, under the level-3 cantilever
        box(b, T((-3.2, -0.45, 5.75)), (0.6, 2.0, 2.3), "copper")
        box(b, T((-3.215, -0.45, 6.98)), (0.68, 2.1, 0.12), "concrete_dark")
        box(b, T((-3.515, -0.45, 5.7)), (0.04, 1.55, 1.5), "steel_black")
        box(lit, T((-3.548, -0.45, 5.7)), (0.04, 1.35, 1.3), "lit_warm")
        for y in (-0.9, 0.0):
            box(b, T((-3.578, y, 5.7)), (0.03, 0.06, 1.32), "steel_black")
        # board-formed fins: level 1 left and right faces, level 2 left face beside the bay
        for sx in (-1, 1):
            for y in (-1.6, -0.9, -0.2):
                box(b, T((sx * 1.7, y, 2.475)), (0.2, 0.16, 3.25), "concrete_dark")
        for y in (0.9, 1.5):
            box(b, T((-2.98, y, 5.9)), (0.16, 0.16, 3.0), "concrete_dark")
        # sawtooth skylight on the level-3 roof (glazing faces the front, as the reference's north lights)
        zr = A.roof_z(bid, 1.0, -2.5)
        for i in range(3):
            y0 = -3.2 + 0.5 * i
            ridge_prism(b, -1.35, 2.35, [(y0, zr), (y0 + 0.5, zr), (y0 + 0.5, zr + 0.5)],
                        ["concrete_raw", "concrete_raw", "concrete_dark", "glass_sky", "concrete_raw"])
        # planter troughs on the back ledge of the podium (stage 2)
        for x0, x1 in ((-1.55, -0.8), (0.55, 2.3)):
            xc, w = (x0 + x1) / 2, x1 - x0
            box(ex, T((xc, -3.15, 1.05)), (w, 0.42, 0.4), "concrete_dark")
            ex.ico((xc, -3.15, 1.3), 0.3, "hedge", sub=1, scale_=(w / 0.62, 0.7, 0.6), under="leaf_dark")
            box(ex, T((xc + w * 0.25, -3.1, 1.48)), (0.14, 0.14, 0.14), "flower_yellow" if x0 < 0 else "flower_pink")

    # ---------------------------------------------------------------- Smokestack Foundry
    def chim_r(z):
        return 0.72 - 0.22 * (z - 1.5) / 15.05

    def foundry(AO):
        bid = "in_smokestack_foundry"
        b = AO.new(bid, "Detail", "Base", "detail")
        ex = AO.new(bid, "DetailExtras", "stage2_extras", "detail")
        # walkway bridge between the chimneys (deck into both chimneys, railings, posts)
        CY, ZB = -2.05, 12.0
        box(b, T((0, CY, ZB)), (4.2, 0.6, 0.08), "steel_black")
        for sy in (-1, 1):
            beam(b, (-2.0, CY + sy * 0.27, ZB + 0.45), (2.0, CY + sy * 0.27, ZB + 0.45), 0.05, 0.05, "steel_black")
            for x in (-1.2, 0.0, 1.2):
                rod(b, (x, CY + sy * 0.27, ZB), (x, CY + sy * 0.27, ZB + 0.47), 0.03, "steel_black")
        for sx in (-1, 1):
            cx = sx * 2.55
            # ladder on the outer face, following the taper; iron band
            for dy in (-0.15, 0.15):
                beam(b, (cx + sx * (chim_r(7.0) + 0.06), CY + dy, 7.0), (cx + sx * (chim_r(15.2) + 0.06), CY + dy, 15.2),
                     0.04, 0.04, "steel_black")
            for k in range(7):
                z = 7.6 + 1.2 * k
                xr = cx + sx * (chim_r(z) + 0.06)
                rod(b, (xr, CY - 0.16, z), (xr, CY + 0.16, z), 0.025, "steel_black")
            cyl(b, (cx, CY), chim_r(13.3) + 0.05, 13.3, 13.44, "steel_black", n=8)
        # static jib crane by the front-right corner with a crate stack
        cyl(b, (3.35, 2.05), 0.06, G, 2.65, "steel_black", n=4, rot=45)
        beam(b, (3.35, 2.05, 2.55), (2.55, 2.05, 2.55), 0.08, 0.1, "steel_black")
        beam(b, (3.35, 2.05, 1.9), (2.95, 2.05, 2.5), 0.05, 0.05, "steel_black")
        box(b, T((2.65, 2.05, 2.25)), (0.03, 0.03, 0.55), "steel_black")
        box(b, T((2.65, 2.05, 1.92)), (0.14, 0.14, 0.12), GOLD)
        box(b, T((2.75, 2.27, G + 0.21)), (0.42, 0.42, 0.42), "porch_wood")
        box(b, T((2.78, 2.25, G + 0.6)), (0.36, 0.36, 0.36), "wood_dark")
        box(b, T((2.28, 2.24, G + 0.18)), (0.36, 0.36, 0.36), "porch_wood")
        # coal carts by the foundry doors (stage 2)
        for x, y in ((-2.45, 2.25), (-1.45, 2.3)):
            cyl(ex, (x, y), 0.26, G + 0.12, G + 0.5, "steel_grey", n=4, rot=45, r2=0.33)
            box(ex, T((x, y, G + 0.5)), (0.34, 0.34, 0.08), "steel_black")
            for sy in (-1, 1):
                box(ex, T((x, y + sy * 0.2, G + 0.12)), (0.36, 0.05, 0.16), "steel_black")
        vent_turbine(AO, bid, 0.7, -0.55, 0.0)

    # ---------------------------------------------------------------- Crane Yard Park
    def crane_yard(AO):
        bid = "in_crane_yard"
        b = AO.new(bid, "Detail", "Base", "detail")
        lit = AO.new(bid, "DetailLights", "stage1_lights", "detail")
        ex = AO.new(bid, "DetailExtras", "stage2_extras", "detail")
        # two rail tracks under the gantry legs, three sleepers each, buffer stops at the front ends
        for sx in (-1, 1):
            x = sx * 3.2
            for dx in (-0.17, 0.17):
                box(b, T((x + dx, 0.0, G + 0.04)), (0.06, 7.1, 0.07), "steel_grey")
            for y in (-1.6, 0.0, 2.6):
                box(b, T((x, y, G + 0.01)), (0.56, 0.14, 0.05), "wood_dark")
            box(b, T((x, 3.42, G + 0.2)), (0.5, 0.1, 0.36), "steel_black")
            box(b, T((x, 3.32, G + 0.26)), (0.46, 0.1, 0.14), GOLD)
        # two stacked containers (teal under mustard) on the lawn under the gantry, steel doors on the front end.
        # Round 2: turned to run front-to-back and moved outward beside the right rail track (camera right), clear of
        # the depot's lit right window (they stood in front of it)
        CX, CY = -2.5, 0.15
        for (z0, mat, dy) in ((G, "teal", 0.0), (G + 0.66, GOLD, -0.12)):
            box(b, T((CX, CY + dy, z0 + 0.33)), (0.64, 1.5, 0.66), mat)
            box(b, T((CX, CY + dy + 0.76, z0 + 0.33)), (0.6, 0.04, 0.6), "steel_black")
        # operator ladder up the outside of the left leg to the cab
        LX = -3.52
        for y in (-0.95, -0.55):
            box(b, T((LX, y, (G + 0.05 + 13.7) / 2)), (0.05, 0.05, 13.7 - G - 0.05), "steel_black")
        for k in range(15):
            z = 0.7 + 0.9 * k
            rod(b, (LX, -0.97, z), (LX, -0.53, z), 0.025, "steel_black")
        # walkway rail along the girder top (front edge), clear of the trolley
        GZ = 16.3
        for x0, x1, posts in ((-2.45, 0.2, (-2.4, -1.3, -0.2, 0.15)), (1.6, 2.65, (1.65, 2.6))):
            beam(b, (x0, -0.35, GZ + 0.45), (x1, -0.35, GZ + 0.45), 0.05, 0.05, "steel_black")
            for x in posts:
                rod(b, (x, -0.35, GZ - 0.02), (x, -0.35, GZ + 0.47), 0.03, "steel_black")
        # a small brick lamp room with a teal door and a lit lamp over it
        box(b, T((1.15, -0.45, G + 0.55)), (0.7, 0.8, 1.1), "brick_red")
        ridge_prism(b, 1.15 - 0.42, 1.15 + 0.42, [(-0.9, 1.3), (0.0, 1.3), (-0.45, 1.68)],
                    ["roof_charcoal", "roof_charcoal", "brick_deep", "roof_charcoal", "roof_charcoal"])
        box(b, T((1.15, -0.04, G + 0.4)), (0.32, 0.04, 0.66), "teal")
        box(b, T((1.15, 0.02, 1.08)), (0.1, 0.14, 0.06), "steel_black")
        box(lit, T((1.15, 0.06, 1.0)), (0.14, 0.1, 0.1), "lit_warm")
        # flower barrows on the park (stage 2)
        for x, y, rz in ((-1.35, 3.15, 20), (0.95, 0.3, -30)):
            R = Matrix.Rotation(math.radians(rz), 4, "Z")
            M = T((x, y, G)) @ R
            box(ex, M @ T((0, 0, 0.32)), (0.5, 0.34, 0.2), "teal")
            box(ex, M @ T((0.28, 0, 0.14)), (0.06, 0.22, 0.22), "steel_black")
            box(ex, M @ T((-0.38, 0, 0.3)), (0.36, 0.3, 0.04), "porch_wood")
            ex.ico(tuple(M @ Vector((0, 0, 0.48))), 0.2, "hedge", sub=1, scale_=(1.3, 1.0, 0.7), under="leaf_dark")
            box(ex, M @ T((0.08, 0.05, 0.6)), (0.12, 0.12, 0.12), "flower_pink" if x < 0 else "flower_yellow")
        # Anemometer on a mast at the girder's left end
        # round 2 (5e ruling 15): three large cups (hex cones, mustard with a dark mouth) on arms 0.55 long, reach
        # 0.67 at most 0.7, one turn per 10 s; the mast moves 0.15 inward so the sweep stays in the box
        ax, ay = -2.85, -0.75
        mast = AO.new(bid, "AnemometerMast", "Base", "motion_static")
        box(mast, T((ax, ay, GZ + 0.02)), (0.3, 0.3, 0.06), "steel_black")
        cyl(mast, (ax, ay), 0.04, GZ, GZ + 0.6, "steel_black", n=4, rot=45)
        zr = GZ + 0.75
        an = AO.new(bid, "Anemometer", "Motion", "motion", pivot=(ax, ay, zr), axis=(0, 0, 1), motions={"spin": 1},
                    period=10.0, phaseShift=0.0, tipRadius=0.67)
        P0 = Vector((ax, ay, zr))
        A.bipyramid(an, T((ax, ay, zr)), 4, 0.07, -0.065, 0.0, 0.09, "steel_black", rot=45)
        for k in range(3):
            a = math.radians(90 + 120 * k)
            d = Vector((math.cos(a), math.sin(a), 0))
            rod(an, tuple(P0), tuple(P0 + d * 0.5), 0.03, "steel_black")
            t = Vector((-d.y, d.x, 0))                   # the cup opens along the tangent
            c = P0 + d * 0.55
            rim = [c + t * 0.05 + (d * math.cos(2 * math.pi * i / 6) + Vector((0, 0, 1)) * math.sin(2 * math.pi * i / 6))
                   * 0.12 for i in range(6)]
            ap = c - t * 0.12
            shell(an, [tuple(p) for p in rim] + [tuple(ap)],
                  [tuple(range(6))] + [((i + 1) % 6, i, 6) for i in range(6)],
                  GOLD)

    # ---------------------------------------------------------------- Monolith Powerhouse
    def powerhouse(AO):
        bid = "in_monolith_powerhouse"
        b = AO.new(bid, "Detail", "Base", "detail")
        lit = AO.new(bid, "DetailLights", "stage1_lights", "detail")
        # the back: two arched windows mirroring the front's outer pair, all three back windows lit
        Fb = K.facade("back", 2.1, (0, 0))
        for u in (-1.45, 1.45):
            V1.archwin(b, lit, Fb, u, 4.3, 1.15, 4.1, bars=2)
        V1.fprism(lit, Fb, V1.arch_pts(0.0, 2.02, 0.81, 5.58), 0.0, 0.115, "lit")
        # steel truss bridges between the side pylons (on the pylon caps, below the chimneys)
        for sx in (-1, 1):
            x = sx * 2.8
            for z in (8.3, 8.86):
                beam(b, (x, -1.85, z), (x, 1.45, z), 0.14, 0.12, "steel_black")
            ys = [-1.8, -0.98, -0.16, 0.66, 1.4]
            for i in range(4):
                za, zb = (8.3, 8.86) if i % 2 == 0 else (8.86, 8.3)
                rod(b, (x, ys[i], za), (x, ys[i + 1], zb), 0.04, "steel_black")
        # chimney caps (a light corbel ring under the black cap) and one iron band each
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            cx, cy = sx * 2.8, -0.2 + sy * 2.15
            r = lambda z: 0.55 - 0.13 * (z - 8.5) / 13.9      # noqa: E731
            cyl(b, (cx, cy), r(21.7) + 0.12, 21.72, 21.98, "brick_light", n=8)
            cyl(b, (cx, cy), r(13.6) + 0.06, 13.6, 13.75, "steel_black", n=8)
        # Beacon: lit lens ring with two lamps spinning round the crown spire, on a static black plate
        CYC, ZB = -0.2, 18.55
        mt = AO.new(bid, "BeaconMount", "Base", "motion_static")
        cyl(mt, (0.0, CYC), 0.52, 18.3, 18.36, "steel_black", n=6)
        bc = AO.new(bid, "Beacon", "Motion", "motion", emissive=True, pivot=(0.0, CYC, ZB), axis=(0, 0, 1),
                    motions={"spin": 1}, period=10.0, phaseShift=0.0, tipRadius=0.68)
        n = 6
        sec = [(0.44, -0.05), (0.56, 0.0), (0.44, 0.05)]
        pts = [(r * math.cos(2 * math.pi * k / n), CYC + r * math.sin(2 * math.pi * k / n), ZB + dz)
               for k in range(n) for r, dz in sec]
        faces = []
        for k in range(n):
            j = (k + 1) % n
            for s in range(3):
                faces.append((3 * k + s, 3 * j + s, 3 * j + (s + 1) % 3, 3 * k + (s + 1) % 3))
        shell(bc, pts, faces, "lit_warm")
        for sx in (-1, 1):
            box(bc, T((sx * 0.6, CYC, ZB)), (0.14, 0.2, 0.14), "lit_warm")
        vent_turbine(AO, bid, -1.0, 1.78, 0.37)    # round 2: 0.18 forward, so the fin clears the crown tier wall

    def build_all():
        mats = A.setup(K, V1_EXPORT, V1.PALETTE_FILE)
        for bid in ORDER:
            A.import_v1(K, V1_EXPORT, bid, mats)
        AO = A.AddOns(K, mats)
        for bid in ORDER:
            add_mark(AO, bid)
        library(AO)
        foundry(AO)
        crane_yard(AO)
        powerhouse(AO)
        objs = AO.finish()
        for bid in ORDER:
            SPEC[bid]["top_bl"] = max(v.co.z for v in A.v1_object(bid).data.vertices)
        return objs

    def main(mode):
        c = ctx()
        A.assert_guard(THEME, c["guard"])
        objs = build_all()
        for bid in ORDER:
            print("[industrial_m14d] %-24s %s" % (bid, {m["piece"]: A.tris_of(o) for o, m in objs[bid]}))
        if mode in ("all", "export"):
            build = A.export(K, c, objs, SPEC)
            man = A.convert_and_measure(c, build)
            A.write_outputs(c, man)
            A.check(c, recompute=False)
        if mode in ("all", "render"):
            A.renders_r2(K, c, objs)       # round 2: *_r2 files only (round-1 sheets are kept)
        A.assert_guard(THEME, c["guard"])
        print("[industrial_m14d] DONE", mode)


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
