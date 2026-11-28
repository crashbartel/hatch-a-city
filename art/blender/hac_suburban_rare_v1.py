"""Hatch a City - Classic Suburban RARE buildings v1 (worker 6). Contract: docs/SUBURBAN_PASS.md section 2.

Four Rares: sb_foursquare (Craftsman Foursquare), sb_stone_cottage (Stone Chimney Cottage), sb_garden_colonial
(Garden Colonial), sb_dormer_house (Blue Dormer House). Briefs: docs/RESEARCH_REWARDS_CRAFTSMAN.md section 1.
Built on the SHARED kit + palette art/blender/hac_suburban_kit.py (worker 5), imported read-only. Pieces the kit does not
have live in this file under "REQUEST FOR KIT" (listed in docs/ART_SUBURBAN_RARE.md).
Front = Blender +Y, 1 unit = 1 stud (DESIGN studs at FOOT_REF 7.4; the kit scales by FOOT), origin = bottom centre.

Run HEADLESS (build() resets this process's file; never through a live Blender session):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_suburban_rare_v1.py -- all
Modes: lineup (build + phase 1 renders only), all (build, export OBJ/FBX, convert to .mesh with self-checks, renders,
save .blend). Plain Python: `python art/blender/hac_suburban_rare_v1.py --check` re-reads every .mesh listed in
art/export/suburban_v1/rare/manifest_rare.json and re-asserts counts, budgets, UV columns and winding.

Outputs (owned by worker 6):
  art/blender/hac_suburban_rare_v1.blend                 scene `hac_suburban_rare`, one collection per building
  art/export/suburban_v1/rare/obj/<id>.obj/.mtl, fbx/<id>.fbx   Roblox axes (-Z forward, Y up), studs
  art/export/suburban_v1/rare/rbxmesh/<object>.mesh      v2.00, 36-byte vertices, UVs into the shared palette
  art/export/suburban_v1/rare/manifest_rare.json, suburban_rare_build.json
  evidence/2026-11-12/suburban/art_rare_lineup*.png      line-ups (phase 1, final, grey, lights off, fronts)
The shared palette PNG (art/export/suburban_v1/hac_suburban_palette.png) is READ, never written, by this file.
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K     # read-only shared kit

PROJ = K.PROJ
EXPORT = os.path.join(K.EXPORT_ROOT, "rare")
EVID = K.EVID
BLEND = os.path.join(HERE, "hac_suburban_rare_v1.blend")
BUILD_JSON = "suburban_rare_build.json"
MANIFEST = "manifest_rare.json"
GENERATOR = "art/blender/hac_suburban_rare_v1.py"

BUILDINGS = [
    # id, name, family, rarity, signature, max height (design studs; the kit scales by FOOT)
    ("sb_foursquare", "Craftsman Foursquare", "Home", "Rare", None, 11.0),
    ("sb_stone_cottage", "Stone Chimney Cottage", "Home", "Rare", None, 11.0),
    ("sb_garden_colonial", "Garden Colonial", "Home", "Rare", None, 11.0),
    ("sb_dormer_house", "Blue Dormer House", "Home", "Rare", None, 11.0),
]

if K.IN_BLENDER:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    from hac_suburban_kit import (lot, plinth, belt, corner_boards, gable_roof, hip_roof, shed_roof, shed_dormer,
                                  chimney, pier, tapered_column, craftsman_porch, porch_steps, window, window_group,
                                  bay_window, door, shutters, round_window, wall_lantern, path_strip, stepping_stones,
                                  hedge, shrub, flower_bed, small_tree, maple_tree, picket_fence, resident, facade,
                                  rot_xyz, rafter_tails, knee_brace, FRONT)

    Z0 = 0.2          # lot top (K.lot default)

    # ================================================================ REQUEST FOR KIT (local helpers)
    def prism_y(b, prof, y0, y1, mat, edge_mats=None, cap=None):
        """REQUEST FOR KIT: closed (x, z) profile extruded along Y from y0 to y1 (kit only has prism_x)"""
        return b.ring_solid([Vector((x, y0, z)) for x, z in prof], [Vector((x, y1, z)) for x, z in prof],
                            mat, edge_mats, cap, cap)

    def sweep_roof(b, x0, x1, y_back, z_back, y_ridge, z_ridge, y_front, z_front, t=0.22, roof="roof_charcoal",
                   trim="trim_white", soffit="trim_white"):
        """REQUEST FOR KIT: asymmetric side-gable roof (ridge along X) whose front slope sweeps far down over an
        integral porch. Eave points given directly. Rake ends + fascias in trim, underside soffit."""
        prof = [(y_back, z_back), (y_ridge, z_ridge), (y_front, z_front), (y_front, z_front - t),
                (y_ridge, z_ridge - t * 1.25), (y_back, z_back - t)]
        b.prism_x(prof, x0, x1, roof, edge_mats=[roof, roof, trim, soffit, soffit, trim], cap=trim)

    def arched_door(b, lit, side, dist, u, z0, w=0.95, h=1.95, C=(0, 0), mat="wood_dark", surround="stone_dark",
                    lights=True):
        """REQUEST FOR KIT: round-arched (Tudor) door: thick surround + slab with a half-round head (octagon discs
        hidden behind the wall plane below the spring line), small lit light, knob"""
        R, at = facade(side, dist, C)
        Rr = R @ rot_xyz(x=-90)
        hs = h - w / 2                     # spring line
        b.box(at(u, 0.02, z0 + hs / 2), (w + 0.34, 0.16, hs), surround, R)
        b.cyl(at(u, -0.06, z0 + hs), w / 2 + 0.17, 0.24, surround, sides=10, R=Rr, rot=18)
        b.box(at(u, 0.08, z0 + hs / 2), (w, 0.12, hs), mat, R)
        b.cyl(at(u, -0.04, z0 + hs), w / 2, 0.26, mat, sides=10, R=Rr, rot=18)
        for du in (-w * 0.22, w * 0.22):
            b.box(at(u + du, 0.15, z0 + hs * 0.5), (0.06, 0.04, hs * 0.9), "metal", R)      # strap hinges/planks
        if lights:
            b.box(at(u, 0.15, z0 + hs + 0.05), (0.32, 0.06, 0.26), "glass_dark", R)
            if lit is not None:
                lit.box(at(u, 0.19, z0 + hs + 0.05), (0.27, 0.03, 0.21), "lit", R)
        b.box(at(u + w * 0.3, 0.17, z0 + hs * 0.55), (0.1, 0.07, 0.1), "flower_yellow", R)

    def flower_box(b, side, dist, u, v, w, colours, C=(0, 0), mat="porch_wood"):
        """REQUEST FOR KIT: window box under a sill with flower heads"""
        R, at = facade(side, dist, C)
        b.box(at(u, 0.2, v), (w, 0.3, 0.24), mat, R)
        n = len(colours)
        for i, c in enumerate(colours):
            b.ico(at(u - w / 2 + w * (i + 0.5) / n, 0.2, v + 0.17), 0.14, c, sub=1, scale_=(1.25, 1, 0.8))

    def flat_shutters(b, side, dist, u, v, w, h, C=(0, 0), mat="shutter_navy"):
        """REQUEST FOR KIT: budget shutters, one plain board each side (kit `shutters` adds a rail: 2 boxes each)"""
        R, at = facade(side, dist, C)
        sw = w * 0.4
        for sx in (-1, 1):
            b.box(at(u + sx * (w / 2 + 0.1 + sw / 2), 0.06, v), (sw, 0.08, h + 0.1), mat, R)

    def topiary_cone(b, x, y, z=Z0, h=1.0, r=0.28, pot="brick"):
        """REQUEST FOR KIT: clipped cone topiary in a square pot"""
        if pot:
            b.box((x, y, z + 0.12), (0.4, 0.4, 0.24), pot)
        b.cone((x, y, z + (0.2 if pot else 0.0)), r, h, "hedge", sides=6, under="leaf_dark")

    def half_timber(b, side, dist, C, studs, z0, ridge_u, ridge_z, half, rise, beam=(0.0, 0.0), mat="wood_dark"):
        """REQUEST FOR KIT: painted-look half-timber boards on a front gable triangle: a tie beam at z0 and vertical
        studs at u offsets, each clipped under the rake line"""
        R, at = facade(side, dist, C)
        b.box(at(ridge_u, 0.05, z0), (2 * half, 0.08, 0.16), mat, R)
        for du in studs:
            top = ridge_z - abs(du) * rise / half - 0.25
            if top > z0 + 0.3:
                b.box(at(ridge_u + du, 0.05, (z0 + top) / 2), (0.12, 0.08, top - z0), mat, R)

    # ================================================================ 1. Craftsman Foursquare
    def b_foursquare(S):
        """tall cream cube with a honey-shingle upper storey, low charcoal pyramid hip with deep eaves and ONE centred
        hipped dormer; full-width porch on red brick piers with tapered white columns; brick chimney"""
        base, lit, ex, res = S.std()
        lot(base)
        X0, X1, Y0, Y1 = -2.3, 2.3, -3.0, 1.0
        CX, CY = 0.0, -1.0
        ZB, ZT = 3.3, 6.35
        plinth(base, X0, X1, Y0, Y1, Z0, 0.85, "brick")
        base.bounds(X0, X1, Y0, Y1, 0.85, ZB, "siding_cream")
        base.bounds(X0 - 0.02, X1 + 0.02, Y0 - 0.02, Y1 + 0.02, ZB, ZT, "shingle_honey")
        belt(base, X0, X1, Y0, Y1, ZB, h=0.2, out=0.08)
        belt(base, X0, X1, Y0, Y1, ZT - 0.17, h=0.34, out=0.05)                        # frieze board
        corner_boards(base, X0, X1, Y0, Y1, 0.85, ZB, which=(2,))
        RISE, OVER = 1.95, 0.62
        zr = hip_roof(base, CX, CY, X1 - X0, Y1 - Y0, ZT, RISE, over=OVER, t=0.24, roof="roof_charcoal")
        slope = RISE / 2.0
        # one centred hipped dormer (the "eye")
        DY1 = 0.75
        dz0 = zr - (DY1 - CY) * slope - 0.35
        base.bounds(-0.9, 0.9, DY1 - 2.0, DY1, dz0, 7.75, "shingle_honey")
        hip_roof(base, 0.0, DY1 - 1.0, 1.8, 2.0, 7.75, 0.5, over=0.24, t=0.16, roof="roof_charcoal")
        window_group(base, lit, "front", DY1, 0.0, 7.18, 0.5, 0.52, n=2, sill=False, head=False)
        # brick chimney through the right-back slope
        chimney(base, 1.45, -2.15, 6.0, 9.15, w=0.72, d=0.72, mat="brick", cap="stone_dark")
        # porch: brick skirt + piers, tapered columns, beam, shed roof with rafter tails; broad steps at the door
        DOOR_X = -0.95
        top = craftsman_porch(base, X0 - 0.12, X1 + 0.12, Y1, 1.7, 0.85, [-2.2, 0.15, 2.2], 2.95, z_ground=Z0,
                              pier_h=0.85, pier_mat="brick", pier_cap="stone_dark", skirt="brick", step_x=DOOR_X,
                              step_w=1.45, n_steps=2, braces=False)
        PY = Y1 + 1.7
        shed_roof(base, X0 - 0.38, X1 + 0.38, Y1 - 0.05, PY + 0.4, top - 0.06, top + 0.62, low="front", t=0.2,
                  roof="roof_charcoal")
        # front: door + porch lantern + a wide pair; upstairs two windows
        door(base, lit, "front", Y1, DOOR_X, 0.85, w=0.98, h=1.95, mat="door_teal", lights=1)
        wall_lantern(base, lit, "front", Y1, DOOR_X + 0.85, 2.25)
        window_group(base, lit, "front", Y1, 1.2, 2.05, 0.62, 1.2, n=2)
        for u in (-1.2, 1.2):
            window(base, lit, "front", Y1, u, 4.85, 0.95, 1.2, style="dh", muntins=1)
        # right side (seen in the three-quarter view), left; nothing on the back
        window(base, lit, "right", X1, 0.2, 4.85, 0.85, 1.15, muntins=0, head=False)
        window(base, lit, "right", X1, 1.8, 4.85, 0.85, 1.15, muntins=0, head=False)
        window(base, lit, "right", X1, 1.0, 2.0, 1.05, 1.15, muntins=0, head=False)
        window(base, lit, "left", -X0, -1.0, 4.85, 0.85, 1.15, style="single", head=False)
        window(base, lit, "left", -X0, -1.0, 2.0, 0.85, 1.15, style="single", head=False)
        # stage 2: path, flower bed, shrub, a small maple
        path_strip(ex, DOOR_X - 0.5, DOOR_X + 0.5, PY + 0.64, 3.62)
        flower_bed(ex, 0.35, 2.55, 2.98, 3.4, ("flower_pink", "flower_yellow", "flower_lilac"), n=3)
        shrub(ex, 3.15, -0.4, r=0.42)
        small_tree(ex, -2.95, 3.0, h=2.55, r=0.62, mat="maple", under="maple_dark", second=False)
        # stage 3: resident waving on the porch
        resident(res, (-0.15, Y1 + 0.75, 0.85), FRONT, shirt="shirt", s=0.6)

    # ================================================================ 2. Stone Chimney Cottage
    def b_stone_cottage(S):
        """storybook cross-gable: very steep front gable (fieldstone below, cream half-timber above) with a round-
        arched door, sage stucco main wing under a steep slate roof, one fat tapering fieldstone chimney on the front"""
        base, lit, ex, res = S.std()
        lot(base)
        X0, X1, Y0, Y1 = -2.7, 2.0, -2.45, 0.55
        ZT = 2.7
        ROOF = "roof_slate_dark"
        plinth(base, X0, X1, Y0, Y1, Z0, 0.7, "stone_light")
        base.bounds(X0, X1, Y0, Y1, 0.7, ZT, "siding_sage")
        WX, WW, WY0, WY1 = 1.18, 2.5, -2.7, 1.95
        # main roof stops inside the taller wing roof (its right rake would poke through the steep wing slope)
        gable_roof(base, (X0 + WX) / 2, (Y0 + Y1) / 2, WX - X0, Y1 - Y0, ZT, 2.85, axis="x", over=0.4, ext=0.3, t=0.22,
                   roof=ROOF, fill="siding_sage")
        # steep front cross gable through the whole depth (proud of the main wing on the right)
        base.bounds(WX - WW / 2, WX + WW / 2, WY0, WY1, Z0, ZT, "stone_light")
        RISE = 3.85
        zw = gable_roof(base, WX, (WY0 + WY1) / 2, WY1 - WY0, WW, ZT, RISE, axis="y", over=0.34, ext=0.32, t=0.22,
                        roof=ROOF, fill="siding_cream")
        half_timber(base, "front", WY1, (0, 0), (-0.72, 0.72), ZT + 0.06, WX, zw, WW / 2, RISE)
        base.box((WX, WY1 + 0.04, ZT + 0.02), (WW + 0.12, 0.12, 0.14), "stone_dark")                    # lintel course
        arched_door(base, lit, "front", WY1, WX, Z0, w=0.98, h=2.05)
        wall_lantern(base, lit, "front", WY1, WX + 0.86, 1.85)
        round_window(base, lit, "front", WY1, WX, 4.05, r=0.36)
        window(base, lit, "front", WY1, WX, 5.2, 0.32, 0.42, style="single", sill=False, head=False)
        base.bounds(WX - 0.6, WX + 0.6, WY1, WY1 + 0.38, Z0 - 0.02, 0.32, "path_stone")                  # door step
        # the fat chimney: wide base, sloped shoulders, tall stack above the ridge, cap + pot
        CX, CW, SW, SW2 = -1.2, 1.5, 1.02, 0.8
        CY0, CY1 = Y1, Y1 + 0.85
        CD = CY1 - CY0
        base.bounds(CX - CW / 2, CX + CW / 2, CY0, CY1, Z0, 1.9, "stone_dark")
        prism_y(base, [(CX - CW / 2, 1.9), (CX + CW / 2, 1.9), (CX + SW / 2, 2.6), (CX - SW / 2, 2.6)],
                CY0 + 0.02, CY1 - 0.02, "stone_dark")
        base.bounds(CX - SW / 2, CX + SW / 2, CY0 + 0.04, CY1 - 0.06, 2.6, 5.4, "stone_dark")
        prism_y(base, [(CX - SW / 2, 5.4), (CX + SW / 2, 5.4), (CX + SW2 / 2, 5.85), (CX - SW2 / 2, 5.85)],
                CY0 + 0.06, CY1 - 0.1, "stone_dark")
        chimney(base, CX, (CY0 + CY1) / 2 - 0.02, 5.85, 8.3, w=SW2, d=CD - 0.18, mat="stone_dark", cap="stone_light",
                pot=True)
        for dx, z, sw_, sh, yf in ((-0.3, 1.0, 0.5, 0.3, CY1), (0.38, 1.55, 0.42, 0.28, CY1),
                                   (0.2, 3.3, 0.44, 0.3, CY1 - 0.06), (-0.26, 4.5, 0.4, 0.28, CY1 - 0.06),
                                   (0.12, 6.9, 0.36, 0.26, CY1 - 0.11)):
            base.box((CX + dx, yf + 0.03, z), (sw_, 0.12, sh), "stone_light")                         # fieldstones
        # main wing: a small cross window with a window box left of the chimney; sides; back
        window(base, lit, "front", Y1, -2.2, 1.6, 0.56, 0.85, style="cross", head=False)
        flower_box(ex, "front", Y1, -2.2, 1.0, 0.8, ["flower_pink", "flower_yellow"])
        window(base, lit, "left", -X0, (Y0 + Y1) / 2, 1.6, 0.9, 0.9, style="cross", head=False)
        window(base, lit, "left", -X0, (Y0 + Y1) / 2, 3.85, 0.5, 0.6, style="single", sill=False, head=False)
        window(base, lit, "right", WX + WW / 2, -0.75, 1.6, 0.85, 0.9, C=(0, 0), style="cross", head=False)
        flower_box(ex, "right", WX + WW / 2, -0.75, 1.0, 1.0, ["flower_lilac", "flower_pink"])
        # stage 2: curved flagstone path, picket fence with a gate gap, round tree, bed, shrub
        stepping_stones(ex, [(1.12, 2.62, 8), (0.72, 3.25, 30)], size=(0.62, 0.48))
        picket_fence(ex, -3.55, 3.55, 3.5, n=8, h=0.58, gap_at=0.6, gap_w=1.0)
        small_tree(ex, -2.75, 2.45, h=3.05, r=0.82, mat="hedge", lean=3.0, second=False)
        flower_bed(ex, -1.95, -0.35, 1.55, 1.95, ("flower_lilac", "flower_pink", "flower_yellow"), n=3)
        # stage 3: resident beside the door
        resident(res, (WX - 0.95, 2.35, Z0), FRONT, shirt="door_red", s=0.6)

    # ================================================================ 3. Garden Colonial
    def b_garden_colonial(S):
        """strictly symmetrical warm-grey two-storey box under a slate side gable with twin end chimneys, a white
        pedimented portico on two round columns, navy shutters, a white-framed glass sunroom on the right with a
        flat roof and rail, clipped box hedges and topiary cones at the walk"""
        base, lit, ex, res = S.std()
        lot(base)
        X0, X1, Y0, Y1 = -3.1, 1.3, -2.45, 1.1
        cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
        ZB, ZT = 3.0, 5.8
        plinth(base, X0, X1, Y0, Y1, Z0, 0.6, "brick")
        base.bounds(X0, X1, Y0, Y1, 0.6, ZT, "siding_grey")
        belt(base, X0, X1, Y0, Y1, ZT - 0.14, h=0.28, out=0.06)
        gable_roof(base, cx, cy, X1 - X0, Y1 - Y0, ZT, 1.8, axis="x", over=0.32, ext=0.24, t=0.22, roof="roof_slate",
                   fill="siding_grey")
        for x in (X0 + 0.42, X1 - 0.42):
            chimney(base, x, cy, 6.2, 8.55, w=0.66, d=0.92, mat="brick", cap="stone_dark", pot=False)
        # portico
        PY = 2.3
        base.bounds(cx - 1.12, cx + 1.12, Y1, PY, Z0 - 0.02, 0.52, "path_stone")
        porch_steps(base, cx, PY, 0.52, w=1.6, n=1, tread=0.36, z_ground=Z0)
        for dx in (-0.8, 0.8):
            base.box((cx + dx, PY - 0.3, 0.6), (0.4, 0.4, 0.16), "trim_white")
            base.cyl((cx + dx, PY - 0.3, 0.68), 0.15, 2.32, "trim_white", sides=8, r2=0.12)
            base.box((cx + dx, PY - 0.3, 3.04), (0.36, 0.36, 0.12), "trim_white")
        base.bounds(cx - 1.08, cx + 1.08, Y1, PY, 3.1, 3.36, "trim_white")
        gable_roof(base, cx, (Y1 + PY) / 2 + 0.05, PY - Y1 + 0.1, 2.16, 3.36, 0.72, axis="y", over=0.14, ext=0.1,
                   t=0.16, roof="roof_slate", fill="trim_white")
        door(base, lit, "front", Y1, cx, 0.52, w=0.95, h=1.95, mat="door_red", lights=0, head=False)
        R, at = facade("front", Y1, (0, 0))
        Rr = R @ rot_xyz(x=-90)
        base.cyl(at(cx, -0.05, 2.5), 0.6, 0.17, "trim_white", sides=6, R=Rr, rot=0)                    # fanlight
        base.cyl(at(cx, -0.02, 2.5), 0.47, 0.16, "glass_dark", sides=6, R=Rr, rot=0)
        lit.cyl(at(cx, -0.01, 2.5), 0.43, 0.16, "lit", sides=6, R=Rr, rot=0)
        wall_lantern(base, lit, "front", Y1, cx - 0.82, 2.0)
        wall_lantern(base, lit, "front", Y1, cx + 0.82, 2.0)
        # symmetrical shuttered windows: 2 below, 3 above
        for u in (-1.55, 1.55):
            window(base, lit, "front", Y1, cx + u, 1.85, 0.72, 1.25, muntins=0, head=True)
            flat_shutters(base, "front", Y1, cx + u, 1.85, 0.96, 1.25)
            window(base, lit, "front", Y1, cx + u, 4.45, 0.72, 1.12, muntins=0, head=False)
            flat_shutters(base, "front", Y1, cx + u, 4.45, 0.96, 1.12)
        window(base, lit, "front", Y1, cx, 4.45, 0.62, 0.95, style="single", head=False, sill=False)
        window(base, lit, "right", X1, -cy, 4.45, 0.72, 1.1, muntins=0, head=False)
        # sunroom (right): white knee wall, glass, white posts, flat roof + rail
        SX0, SX1, SY0, SY1 = X1, 3.45, -1.75, 0.8
        ZS = 2.45
        base.bounds(SX0, SX1, SY0, SY1, Z0, 0.8, "trim_white")
        base.bounds(SX0 + 0.05, SX1 - 0.05, SY0 + 0.05, SY1 - 0.05, 0.8, ZS, "glass_light")
        lit.bounds(SX0 + 0.12, SX1 - 0.12, SY1 - 0.08, SY1 - 0.01, 0.9, ZS - 0.1, "lit")
        lit.bounds(SX1 - 0.08, SX1 - 0.01, SY0 + 0.12, SY1 - 0.12, 0.9, ZS - 0.1, "lit")
        for x in (SX0 + 0.08, SX0 + 1.08, SX1 - 0.08):
            base.bounds(x - 0.08, x + 0.08, SY1 - 0.08, SY1 + 0.04, 0.8, ZS, "trim_white")
        for y in (SY0 + 0.08, SY0 + 1.28):
            base.bounds(SX1 - 0.08, SX1 + 0.04, y - 0.08, y + 0.08, 0.8, ZS, "trim_white")
        base.bounds(SX0 - 0.04, SX1 + 0.14, SY0 - 0.14, SY1 + 0.14, ZS, ZS + 0.3, "trim_white")
        RZ = ZS + 0.3
        for (x0, x1, y0, y1) in ((SX0, SX1 + 0.1, SY1 + 0.0, SY1 + 0.1), (SX1, SX1 + 0.1, SY0 - 0.1, SY1 + 0.1)):
            base.bounds(x0, x1, y0, y1, RZ + 0.36, RZ + 0.46, "trim_white")
        for (x, y) in ((SX0 + 0.05, SY1 + 0.05), (SX1 + 0.05, SY1 + 0.05), (SX1 + 0.05, SY0 - 0.05)):
            base.bounds(x - 0.06, x + 0.06, y - 0.06, y + 0.06, RZ, RZ + 0.42, "trim_white")
        # clipped box hedges (identity, in Base): two blocks either side of the walk, one under the sunroom
        base.bounds(-3.45, -1.55, 2.82, 3.32, Z0, Z0 + 0.62, "hedge")
        base.bounds(-0.15, 1.6, 2.82, 3.32, Z0, Z0 + 0.62, "hedge")
        # stage 2: walk, topiary cones at the walk, flower beds under the lower windows, a small round tree
        path_strip(ex, cx - 0.45, cx + 0.45, PY + 0.36, 3.62)
        for dx in (-0.72, 0.72):
            topiary_cone(ex, cx + dx, 2.62, h=1.15, r=0.3, pot=None)
        flower_bed(ex, cx - 2.3, cx - 1.18, 1.28, 1.68, ("flower_pink", "flower_yellow"), n=2)
        flower_bed(ex, SX0 + 0.2, SX1 + 0.05, 1.12, 1.52, ("flower_yellow", "flower_pink"), n=2)
        small_tree(ex, 3.05, 2.8, h=2.35, r=0.56, mat="hedge", second=False)
        # stage 3: resident on the portico
        resident(res, (cx + 0.38, 1.62, 0.52), FRONT, shirt="flower_lilac", s=0.6)

    # ================================================================ 4. Blue Dormer House
    def b_dormer_house(S):
        """1.5-storey Craftsman like the photo: blue siding, one big charcoal roof sweeping low over a full-width
        porch, a long shed dormer with three windows, a fieldstone porch wall with stubby tapered columns, a three-
        sided bay on the right gable end, stone chimney on the left gable end"""
        base, lit, ex, res = S.std()
        lot(base)
        X0, X1, Y0, Y1 = -2.85, 2.85, -2.7, 0.9
        RZ, YR = 7.05, -0.85
        YF, ZF, YB = 2.75, 2.55, -3.05
        SF = (RZ - ZF) / (YF - YR)
        SB = 1.35
        ROOF = "roof_charcoal"

        def roofz(y):
            return RZ - (y - YR) * SF if y >= YR else RZ - (YR - y) * SB
        T = 0.22
        plinth(base, X0, X1, Y0, Y1, Z0, 0.6, "stone_light")
        base.prism_x([(Y0, 0.6), (Y1, 0.6), (Y1, roofz(Y1) - 0.12), (YR, RZ - 0.3), (Y0, roofz(Y0) - 0.12)],
                     X0, X1, "siding_blue")
        sweep_roof(base, X0 - 0.32, X1 + 0.32, YB, roofz(YB), YR, RZ, YF, ZF, t=T, roof=ROOF)
        # the long shed dormer (about 70 % of the front), three windows
        DY = 0.42
        dz0 = roofz(DY) - 0.35
        shed_dormer(base, lit, -2.05, 2.05, DY, dz0, 6.42 - dz0, 1.45, slope_drop=0.32, wall="siding_blue",
                    roof=ROOF, windows=[(-1.38, 0.78, 0.5), (0.0, 0.78, 0.5), (1.38, 0.78, 0.5)])
        # porch: stone base + deck, fieldstone knee wall with a step gap, piers with stubby tapered columns, beam
        base.bounds(X0 - 0.06, X1 + 0.06, Y1, 2.5, Z0 - 0.02, 0.44, "stone_light")
        base.bounds(X0 - 0.02, X1 + 0.02, Y1, 2.52, 0.44, 0.52, "porch_wood")
        G0, G1 = 0.82, 1.78                               # step gap
        for a0, a1 in ((X0, G0), (G1, X1)):
            base.bounds(a0, a1, 2.18, 2.48, 0.52, 1.18, "stone_light")
            base.bounds(a0 - 0.04, a1 + 0.04, 2.14, 2.52, 1.18, 1.27, "stone_dark")
        ybeam = 2.33
        zc = roofz(ybeam + 0.2) - T - 0.02
        for x in (X0 + 0.27, -0.45, G1 + 0.08, X1 - 0.27):
            zt = pier(base, x, ybeam, 0.52, 1.0, w=0.54, mat="stone_light", cap="stone_dark")
            tapered_column(base, x, ybeam, zt, zc - 0.26, w0=0.4, w1=0.26)
        base.bounds(X0 - 0.12, X1 + 0.12, ybeam - 0.2, ybeam + 0.2, zc - 0.28, zc, "trim_white")
        porch_steps(base, (G0 + G1) / 2, 2.5, 0.52, w=G1 - G0 - 0.08, n=2, tread=0.27, z_ground=Z0)
        # front wall: door, picture window with side lights, small windows, lantern
        door(base, lit, "front", Y1, 1.3, 0.52, w=0.92, h=1.92, mat="door_red", lights=1)
        wall_lantern(base, lit, "front", Y1, 0.6, 2.05)
        window(base, lit, "front", Y1, -1.85, 1.75, 1.75, 1.15, style="picture", head=False)
        window(base, lit, "front", Y1, 2.32, 1.75, 0.55, 1.1, style="dh", muntins=0, head=False)
        # right gable end: three-sided bay + attic window; left gable end: stone chimney + windows
        bay_window(base, lit, "right", X1, 1.0, Z0, w=2.0, h=1.05, depth=0.62, wall="siding_blue", roof=ROOF,
                   base_mat="stone_light")
        window(base, lit, "right", X1, 0.85, 4.45, 0.62, 0.78, style="single", head=False, sill=False)
        CXc = X0 - 0.3
        base.bounds(CXc - 0.3, CXc + 0.3, -1.95, -0.75, Z0, 2.6, "stone_light")
        base.prism_x([(-1.95, 2.6), (-0.75, 2.6), (-1.05, 3.25), (-1.65, 3.25)], CXc - 0.28, CXc + 0.28, "stone_light")
        chimney(base, CXc, -1.35, 3.25, 8.05, w=0.52, d=0.6, mat="stone_light", cap="stone_dark", pot=False)
        window(base, lit, "left", -X0, 0.4, 1.75, 0.62, 1.05, style="single", head=False)
        # stage 2: stepping stones, bed with hydrangeas, a small tree front-left, a lilac shrub on the bay side
        stepping_stones(ex, [(1.3, 3.05, 0), (1.2, 3.42, 8)], size=(0.55, 0.36))
        flower_bed(ex, -2.7, 0.45, 2.85, 3.3, ("flower_lilac", "flower_pink"), n=3)
        small_tree(ex, -3.15, 3.15, h=2.2, r=0.48, mat="hedge", second=False)
        # stage 3: resident on the porch
        resident(res, (0.2, 1.6, 0.52), FRONT, shirt="flower_yellow", s=0.6)

    BUILD_FN = {"sb_foursquare": b_foursquare, "sb_stone_cottage": b_stone_cottage,
                "sb_garden_colonial": b_garden_colonial, "sb_dormer_house": b_dormer_house}

    # ================================================================ build (as K.build_buildings, but READS the palette)
    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        assert os.path.exists(K.PALETTE_PATH), ("shared palette missing (worker 5 writes it)", K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_suburban_rare"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            coll = bpy.data.collections.new(bid)
            sc.collection.children.link(coll)
            S = K.Parts(bid)
            BUILD_FN[bid](S)
            objs = []
            for bld, meta in S.parts:
                if bld.tris() == 0:
                    bld.bm.free()
                    continue
                ob = bld.finish(coll, mats)
                ob["hac_role"] = meta["role"]
                ob["hac_group"] = meta["group"]
                ob["hac_anim"] = meta["animPart"] or ""
                ob["hac_star"] = meta["starStage"] or 0
                ob["hac_rest_loc"] = list(ob.location)
                objs.append((ob, meta))
            info[bid] = objs
        return sc, info

    def entries():
        return [(bid, "%s\n%s" % (name, rar)) for bid, name, fam, rar, sig, hmax in BUILDINGS]

    def renders(tag, final=False):
        out = {}
        p = os.path.join(EVID, "art_rare_%s.png" % tag)
        out["lineup"] = K.render_lineup(entries(), p, spacing=9.6, res=(2600, 1150), ortho=41.5)
        p = os.path.join(EVID, "art_rare_%s_lightsoff.png" % tag)
        out["lightsoff"] = K.render_lineup(entries(), p, include={"Base", "stage2_extras", "stage3_resident"},
                                           spacing=9.6, res=(2600, 1150), ortho=41.5, grey=False)
        p = os.path.join(EVID, "art_rare_%s_front.png" % tag)
        out["front"] = K.render_lineup(entries(), p, spacing=9.6, res=(2600, 1150), ortho=41.5, rz=0.0, elev=40.0,
                                       grey=False)
        if final:
            p = os.path.join(EVID, "art_rare_%s_dusk.png" % tag)
            out["dusk"] = K.render_lineup(entries(), p, spacing=9.6, res=(2600, 1150), ortho=41.5, grey=False,
                                          night=True)
        return out

    def tidy_and_save():
        win_ = bpy.context.window
        if win_:
            win_.scene = bpy.data.scenes["hac_suburban_rare"]
        for s in list(bpy.data.scenes):
            if s.name != "hac_suburban_rare":
                for ob in list(s.collection.objects):
                    bpy.data.objects.remove(ob, do_unlink=True)
                bpy.data.scenes.remove(s)
        for ob in list(bpy.data.objects):
            if ob.users == 0:
                bpy.data.objects.remove(ob)
        for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
            for d in list(coll):
                if d.users == 0:
                    coll.remove(d)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    def main(mode):
        print("[sb-rare] kit", K.KIT_VERSION, "FOOT", K.FOOT, "scale", K.scale())
        sc, info = build()
        st, ok = K.building_stats(info, BUILDINGS, tag="sb-rare")
        result = {"ok": ok, "stats": {b: {k: v for k, v in s.items() if k != "objects"} for b, s in st.items()}}
        tag = globals().get("HAC_TAG")
        if mode == "lineup":
            result.update(renders(tag or "lineup"))
            tidy_and_save()
            return result
        assert ok, "a building is over budget / envelope (see table above)"
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, GENERATOR)
        result["manifest"] = list(K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="rare")["buildings"])
        if mode in ("all", "render"):
            result.update(renders("lineup_final", final=True))
        tidy_and_save()
        return result

    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    MODE = (_argv[0] if _argv else None) or os.environ.get("HAC_MODE") or "all"
    if len(_argv) > 1:
        HAC_TAG = _argv[1]
    if __name__ == "__main__":
        RESULT = main(MODE)
        print("[sb-rare] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            K.check_manifest(EXPORT, MANIFEST)
        else:
            print(__doc__)
