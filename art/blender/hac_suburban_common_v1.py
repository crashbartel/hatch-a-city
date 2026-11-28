"""Hatch a City - Classic Suburban COMMON buildings v1 (worker 5). Contract: docs/SUBURBAN_PASS.md section 2.

Four Commons built from the shared kit art/blender/hac_suburban_kit.py (palette, kit pieces, export, convert, renders):
  sb_porch_bungalow  Porchlight Bungalow  low broad front gable over a full-width porch on tapered columns + stone piers
  sb_cape_cottage    Cape Cottage         steep side gable, two dormers, centre door under a little portico, shutters
  sb_maple_ranch     Maple Ranch          long low hip roof, garage wing + driveway, picture window, big maple
  sb_twin_gable      Twin Gable Duplex    two mirrored front gables, two doors, one shared porch
Front = Blender +Y, 1 unit = 1 stud (x kit scale()), origin bottom centre, lawn lot inside the footprint.

Run HEADLESS (build() wipes the scene of the dedicated file; never through a live session):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_suburban_common_v1.py -- <mode>
Modes: lineup  (build + stats + line-up + close-ups, phase 1)
       all     (build + stats + OBJ/FBX + .mesh + manifest + self-checks + final/grey/0-star renders + save .blend)
Plain Python: `python art/blender/hac_suburban_common_v1.py --check` re-reads every .mesh in manifest_common.json.

Outputs (owned by worker 5):
  art/blender/hac_suburban_common_v1.blend          scene `hac_suburban_common`, one collection per building
  art/export/suburban_v1/hac_suburban_palette.png   shared palette (written by the kit)
  art/export/suburban_v1/common/{obj,fbx,rbxmesh}/  + manifest_common.json + common_v1_build.json
  evidence/2026-11-12/suburban/art_common_lineup*.png
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K

K.OPEN_BACKS = True        # kit 1.1 opt-in: facade boxes drop their hidden back face (tri budget)

EXPORT = os.path.join(K.EXPORT_ROOT, "common")
BLEND = os.path.join(HERE, "hac_suburban_common_v1.blend")
SCENE = "hac_suburban_common"
BUILD_JSON = "common_v1_build.json"
MANIFEST = "manifest_common.json"
GEN = "art/blender/hac_suburban_common_v1.py"

BUILDINGS = [
    # id, name, family, rarity, signature, max height (at FOOT_REF)
    ("sb_porch_bungalow", "Porchlight Bungalow", "Home", "Common", None, 8.0),
    ("sb_cape_cottage", "Cape Cottage", "Home", "Common", None, 8.0),
    ("sb_maple_ranch", "Maple Ranch", "Home", "Common", None, 8.0),
    ("sb_twin_gable", "Twin Gable Duplex", "Home", "Common", None, 8.0),
]

if K.IN_BLENDER:
    import bpy
    from mathutils import Matrix, Vector

    # ------------------------------------------------------------------ cheap opening presets (tri budget 1,300)
    def win(b, lit, side, dist, u, v, w, h, C=(0, 0), rail=True, sill=True, head=False, muntins=0):
        """frame + glass (+ meeting rail) (+ sill): 24-48 tris + 12 lit"""
        K.window(b, lit, side, dist, u, v, w, h, C=C, style="dh" if rail else "single", muntins=muntins, sill=sill,
                 head=head)

    def door(b, lit, side, dist, u, z0, w, h, mat, lights=3):
        K.door(b, lit, side, dist, u, z0, w=w, h=h, mat=mat, lights=lights, head=False, mullions=False, knob=None)

    # ------------------------------------------------------------------ cheap opening presets (tri budget 1,300)
    def win(b, lit, side, dist, u, v, w, h, C=(0, 0), rail=True, sill=True, head=False, muntins=0):
        """frame + glass (+ meeting rail) (+ sill): 24-48 tris + 12 lit"""
        K.window(b, lit, side, dist, u, v, w, h, C=C, style="dh" if rail else "single", muntins=muntins, sill=sill,
                 head=head)

    def door(b, lit, side, dist, u, z0, w, h, mat, lights=3):
        K.door(b, lit, side, dist, u, z0, w=w, h=h, mat=mat, lights=lights, head=False, mullions=False, knob=None)

    # ------------------------------------------------------------------ cheap opening presets (tri budget 1,300)
    def win(b, lit, side, dist, u, v, w, h, C=(0, 0), rail=True, sill=True, head=False, muntins=0):
        """frame + glass (+ meeting rail) (+ sill): 24-48 tris + 12 lit"""
        K.window(b, lit, side, dist, u, v, w, h, C=C, style="dh" if rail else "single", muntins=muntins, sill=sill,
                 head=head)

    def door(b, lit, side, dist, u, z0, w, h, mat, lights=3):
        K.door(b, lit, side, dist, u, z0, w=w, h=h, mat=mat, lights=lights, head=False, mullions=False, knob=None)

    # ------------------------------------------------------------------ cheap opening presets (tri budget 1,300)
    def win(b, lit, side, dist, u, v, w, h, C=(0, 0), rail=True, sill=True, head=False, muntins=0):
        """frame + glass (+ meeting rail) (+ sill): 24-48 tris + 12 lit"""
        K.window(b, lit, side, dist, u, v, w, h, C=C, style="dh" if rail else "single", muntins=muntins, sill=sill,
                 head=head)

    def door(b, lit, side, dist, u, z0, w, h, mat, lights=3):
        K.door(b, lit, side, dist, u, z0, w=w, h=h, mat=mat, lights=lights, head=False, mullions=False, knob=None)

    # ------------------------------------------------------------------ cheap opening presets (tri budget 1,300)
    def win(b, lit, side, dist, u, v, w, h, C=(0, 0), rail=True, sill=True, head=False, muntins=0):
        """frame + glass (+ meeting rail) (+ sill): 24-48 tris + 12 lit"""
        K.window(b, lit, side, dist, u, v, w, h, C=C, style="dh" if rail else "single", muntins=muntins, sill=sill,
                 head=head)

    def door(b, lit, side, dist, u, z0, w, h, mat, lights=3):
        K.door(b, lit, side, dist, u, z0, w=w, h=h, mat=mat, lights=lights, head=False, mullions=False, knob=None)

    # ------------------------------------------------------------------ cheap opening presets (tri budget 1,300)
    def win(b, lit, side, dist, u, v, w, h, C=(0, 0), rail=True, sill=True, head=False, muntins=0):
        """frame + glass (+ meeting rail) (+ sill): 24-48 tris + 12 lit"""
        K.window(b, lit, side, dist, u, v, w, h, C=C, style="dh" if rail else "single", muntins=muntins, sill=sill,
                 head=head)

    def door(b, lit, side, dist, u, z0, w, h, mat, lights=3):
        K.door(b, lit, side, dist, u, z0, w=w, h=h, mat=mat, lights=lights, head=False, mullions=False, knob=None)

    # ================================================================== Porchlight Bungalow
    def b_porch_bungalow(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        X0, X1, Y0, Y1, ZP, ZT = -2.45, 2.45, -3.05, -0.05, 0.55, 3.0
        PD, ZD = 2.2, 0.6
        YF = Y1 + PD                                   # porch front edge
        K.plinth(base, X0, X1, Y0, Y1, G, ZP, "stone_light")
        K.walls(base, X0, X1, Y0, Y1, ZP, ZT, "siding_sage")
        K.corner_boards(base, X0, X1, Y0, Y1, ZP, ZT - 0.5, which=(2, 3))
        # porch: full width, stone piers + tapered white columns, beam carries the gable
        DX = 0.75                                      # door / steps x
        K.craftsman_porch(base, X0, X1, Y1, PD, ZD, cols=[X0 + 0.38, X1 - 0.38], beam_z=ZT - 0.42, pier_h=0.78,
                          step_x=DX, step_w=1.15, n_steps=2, skirt="stone_light", beam="trim_white", capitals=False,
                          col_w=(0.5, 0.3))
        # one broad, low front gable over house + porch; shingle gable end with an attic window
        rise = 1.95
        K.gable_roof(base, 0, (Y0 + YF) / 2, YF - Y0, X1 - X0, ZT, rise, axis="y", over=0.5, ext=0.3, t=0.24,
                     roof="roof_charcoal", fill="shingle_honey")
        win(base, lit, "front", YF, 0, ZT + 0.78, 0.95, 0.5, rail=False)
        for u in (-1.75, 1.75):
            K.knee_brace(base, "front", YF - 0.3, u, ZT + 0.12, size=0.42, mat="trim_white", t=0.11)
        for sx in (-1, 1):
            K.rafter_tails(base, Y0 + 0.6, YF - 0.5, sx * (X1 + 0.02), ZT - 0.78, n=3, length=0.4, axis="y", dirn=sx, size=0.12)
        # front wall (under the porch): door + triple window + lantern
        door(base, lit, "front", Y1, DX, ZD, 0.95, 1.9, "door_teal")
        K.window_group(base, lit, "front", Y1, -1.2, 1.75, 0.52, 1.05, n=3, muntins=0, head=False)
        K.wall_lantern(base, lit, "front", Y1, DX + 0.8, 2.05)
        # sides + back
        K.window_group(base, lit, "right", X1, 0.9, 1.75, 0.55, 1.05, n=2, style="single", head=False)
        win(base, lit, "left", -X0, -0.2, 1.75, 0.6, 1.05)
        win(base, lit, "back", -Y0, 0.9, 1.75, 0.75, 1.05, rail=False)
        # yard (Base): stepping stones, shrubs, small tree
        K.stepping_stones(base, [(DX - 0.05, YF + 0.98, 8)], z=G, chamfer=0, size=(0.6, 0.45))
        K.shrub(base, X0 + 0.45, YF + 0.5, G, 0.42, sub=1)
        K.shrub(base, X1 - 0.3, YF + 0.42, G, 0.36, sub=1)
        K.small_tree(base, 2.85, -2.85, G, h=2.9, r=0.72)
        K.shrub(base, -2.95, -2.9, G, 0.4, sub=1)
        K.shrub(base, -3.05, -1.6, G, 0.34, sub=1)
        # stage 2: flower bed along the porch, mailbox, extra flowers
        K.flower_bed(ex, X0 + 0.05, DX - 0.75, YF + 0.12, YF + 0.45, ("flower_pink", "flower_yellow", "flower_lilac"),
                     z=G, n=4)
        K.mailbox(ex, 2.85, 3.2, G, mat="door_navy", s=0.8, simple=True)
        # stage 3: resident on the porch
        K.resident(res, (-0.45, Y1 + 0.95, ZD), shirt="door_red", s=0.62, detail=False)

    # ================================================================== Cape Cottage
    def b_cape_cottage(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        X0, X1, Y0, Y1, ZP, ZT = -2.75, 2.75, -1.7, 1.15, 0.45, 2.75
        K.plinth(base, X0, X1, Y0, Y1, G, ZP, "brick")
        K.walls(base, X0, X1, Y0, Y1, ZP, ZT, "siding_cream")
        cy, half, rise = (Y0 + Y1) / 2, (Y1 - Y0) / 2, 2.45
        zr = K.gable_roof(base, 0, cy, X1 - X0, Y1 - Y0, ZT, rise, axis="x", over=0.32, ext=0.25, t=0.22,
                          roof="roof_slate", fill="siding_cream")
        # two gable dormers on the front slope
        yf = Y1 - 0.12
        z0 = K.roof_z(cy, half, ZT, rise, yf) - 0.12
        for x in (-1.5, 1.5):
            K.gable_dormer(base, lit, x, yf, z0, w=1.15, h=0.95, depth=1.5, rise=0.55, wall="siding_cream",
                           roof="roof_slate", win=(0.55, 0.55), corners=False, muntins=0)
        # central brick chimney through the ridge
        K.chimney(base, 0, cy - 0.05, zr - 0.8, zr + 0.75, w=0.85, d=0.7, mat="brick", cap="stone_dark",
                  pot=False)
        # front: centre door under a little pedimented portico, shuttered windows
        door(base, lit, "front", Y1, 0, 0.5, 0.92, 1.8, "door_red", lights=0)
        sx0, sx1, sy1 = -0.95, 0.95, Y1 + 0.95
        base.bounds(sx0, sx1, Y1, sy1, G, 0.5, "stone_light")                      # stoop
        K.porch_steps(base, 0, sy1, 0.5, w=1.1, n=1, z_ground=G)
        base.bounds(-0.8, 0.8, Y1, Y1 + 0.75, 2.5, 2.66, "trim_white")          # pediment hood on brackets
        for u in (-0.62, 0.62):
            K.knee_brace(base, "front", Y1, u, 2.48, size=0.5, mat="trim_white", t=0.1, strut_only=True)
        K.gable_roof(base, 0, Y1 + 0.42, 0.85, 1.6, 2.66, 0.55, axis="y", over=0.12, ext=0.06, t=0.13,
                     roof="roof_slate", fill="trim_white")
        K.wall_lantern(base, lit, "front", Y1, 0.78, 1.95, s=0.9)
        for x in (-1.75, 1.75):
            win(base, lit, "front", Y1, x, 1.55, 0.72, 1.1)
            K.shutters(base, "front", Y1, x, 1.55, 0.96, 1.1, mat="shutter_navy", rail=False)
        # gable ends (attic window) + sides + back
        for side in ("left", "right"):
            win(base, lit, side, X1, 0.0, 1.55, 0.68, 1.05, C=(0, cy), rail=False)
        win(base, lit, "back", -Y0, 0.0, 1.55, 0.9, 1.05, rail=False, sill=False)
        # yard (Base): picket fence with a gate gap, path, shrubs, tree
        K.picket_fence(base, -3.45, 3.45, 3.35, G, h=0.62, n=9, gap_at=0, gap_w=1.0, rails=1)
        K.stepping_stones(base, [(0, sy1 + 0.6), (0.06, sy1 + 1.08, 10)], z=G, chamfer=0)
        for x in (-1.75, 1.75):
            K.shrub(base, x, Y1 + 0.5, G, 0.36, sub=1)
        K.small_tree(base, -2.85, -2.75, G, h=2.7, r=0.72, second=False)
        # stage 2: flower beds inside the fence, mailbox at the gate
        K.flower_bed(ex, -2.9, -1.0, 2.8, 3.1, ("flower_pink", "flower_lilac"), z=G, n=2)
        K.flower_bed(ex, 1.0, 2.9, 2.8, 3.1, ("flower_yellow", "flower_pink"), z=G, n=2, seed=3)
        K.mailbox(ex, 0.85, 3.5, G, mat="door_red", s=0.72, simple=True)
        # stage 3: resident at the gate path
        K.resident(res, (-0.55, 2.55, G), shirt="shirt", s=0.62, detail=False)

    # ================================================================== Maple Ranch
    def b_maple_ranch(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        X0, X1, Y0, Y1, ZT = -3.3, 0.95, -2.35, 0.75, 2.4
        ZS = 0.95                                       # stone wainscot top
        K.plinth(base, X0, X1, Y0, Y1, G, ZS, "brick", out=0.06, cap="stone_light")
        K.walls(base, X0, X1, Y0, Y1, ZS - 0.05, ZT, "siding_grey")
        K.corner_boards(base, X0, X1, Y0, Y1, ZS, ZT - 0.3, which=(3,))
        # porch strip along the main front under the long hip roof
        PD, ZD = 0.95, 0.45
        YF = Y1 + PD
        base.bounds(X0 + 0.1, X1, Y1, YF, G, ZD - 0.07, "brick")                   # low porch slab
        base.bounds(X0 + 0.04, X1 + 0.06, Y1, YF + 0.06, ZD - 0.07, ZD, "concrete")
        K.porch_steps(base, 0.35, YF, ZD, w=0.95, n=1, z_ground=G)
        for x in (X0 + 0.4, -0.95):
            base.box((x, YF - 0.3, (ZD + ZT) / 2), (0.2, 0.2, ZT - ZD), "trim_white")   # plain posts
        K.hip_roof(base, (X0 + X1) / 2, (Y0 + YF) / 2, X1 - X0, YF - Y0, ZT, 1.2, over=0.35, t=0.22,
                   roof="roof_charcoal")
        # picture window + entry
        K.window(base, lit, "front", Y1, -2.0, 1.62, 1.9, 1.05, style="picture", sill=True, head=False)
        K.shutters(base, "front", Y1, -2.0, 1.62, 1.24, 1.05, mat="shutter_green", rail=False)
        door(base, lit, "front", Y1, 0.35, ZD, 0.9, 1.75, "door_red")
        K.wall_lantern(base, lit, "front", Y1, -0.35, 1.85)
        win(base, lit, "left", -X0, 0.2, 1.65, 0.75, 0.95)
        win(base, lit, "back", -Y0, 1.6, 1.65, 0.9, 0.95, rail=False)
        # garage wing (+X), a step lower, its own hip, wooden carriage door + driveway
        GX0, GX1, GY0, GY1, GZ = X1, 3.25, -2.15, 1.05, 2.2
        K.plinth(base, GX0, GX1, GY0, GY1, G, 0.42, "stone_light", out=0.04)
        K.walls(base, GX0, GX1, GY0, GY1, 0.4, GZ, "siding_grey")
        K.corner_boards(base, GX0, GX1, GY0, GY1, 0.4, GZ - 0.28, which=(2,))
        K.hip_roof(base, (GX0 + GX1) / 2, (GY0 + GY1) / 2, GX1 - GX0, GY1 - GY0, GZ, 0.95, over=0.33, t=0.2,
                   roof="roof_charcoal")
        gu = (GX0 + GX1) / 2 + 0.05
        K.garage_door(base, lit, "front", GY1, gu, G, w=1.85, h=1.6, panels=3, windows=3, mat="porch_wood",
                      groove="wood_dark")
        win(base, lit, "right", GX1, 0.2, 1.5, 0.7, 0.75, rail=False)
        base.bounds(gu - 1.0, gu + 1.0, GY1, 3.62, G - 0.02, G + 0.035, "concrete")
        # brick chimney at the back of the main house
        K.chimney(base, -2.45, -1.35, 2.6, 4.15, w=0.62, d=0.62, mat="brick", cap="stone_dark", pot=False)
        # yard (Base): the big maple, path, shrubs
        K.maple_tree(base, -2.55, 2.6, G, h=2.95, r=1.05, lean=3)
        K.stepping_stones(base, [(0.3, YF + 0.75), (0.15, YF + 1.2, 12)], z=G, chamfer=0)
        K.shrub(base, 3.25, 3.15, G, 0.32, sub=1)
        K.shrub(base, -0.6, YF + 0.32, G, 0.33, sub=1)
        K.shrub(base, 3.15, -2.85, G, 0.4, sub=1)
        # stage 2: flower bed along the porch, mailbox at the drive, pots by the garage
        K.flower_bed(ex, -2.05, -1.1, YF + 0.1, YF + 0.45, ("flower_yellow", "flower_pink"), z=G, n=3)
        K.mailbox(ex, 0.75, 3.3, G, mat="door_teal", s=0.8, simple=True)
        for i, x in enumerate((1.1, 3.05)):
            ex.cyl((x, GY1 + 0.25, G), 0.17, 0.3, "brick", sides=6, r2=0.21)
            ex.ico((x, GY1 + 0.25, G + 0.45), 0.2, ("hedge", "flower_pink")[i], sub=1)
        # stage 3: resident on the driveway
        K.resident(res, (1.6, 2.45, G + 0.03), shirt="shirt", s=0.62, detail=False)

    # ================================================================== Twin Gable Duplex
    def b_twin_gable(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        X0, X1, Y0, Y1, ZP, ZT = -3.25, 3.25, -2.75, 0.45, 0.55, 3.15
        PD, ZD = 1.5, 0.6
        YF = Y1 + PD
        K.plinth(base, X0, X1, Y0, Y1, G, ZP, "stone_light")
        K.walls(base, X0, X1, Y0, Y1, ZP, ZT, "siding_blue")
        K.corner_boards(base, X0, X1, Y0, Y1, ZP, ZT - 0.3, which=(2, 3))
        # two mirrored front gables (shingle ends) meeting in a valley
        rise = 2.55
        for gx in (-1.62, 1.62):
            K.gable_roof(base, gx, (Y0 + Y1) / 2, Y1 - Y0, 3.25, ZT, rise, axis="y", over=0.3, ext=0.3, t=0.22,
                         roof="roof_slate", fill="shingle_honey")
            win(base, lit, "front", Y1, gx, ZT + 0.8, 0.72, 0.68, rail=False)
            for du in (-1.25, 1.25):
                K.knee_brace(base, "front", Y1, gx + du, ZT + 0.3, size=0.4, mat="trim_white", t=0.1,
                             strut_only=True)
        # shared porch: three tapered columns on brick piers, shed roof, two step sets
        doors = (-0.95, 0.95)
        K.craftsman_porch(base, X0, X1, Y1, PD, ZD, cols=[X0 + 0.35, 0, X1 - 0.35], beam_z=2.5, pier_h=0.7,
                          pier_mat="brick", pier_cap="stone_light", step_x=None, braces=False, capitals=False)
        for dx in doors:
            K.porch_steps(base, dx, YF, ZD, w=0.95, n=1, z_ground=G)
        K.shed_roof(base, X0 - 0.2, X1 + 0.2, Y1 - 0.05, YF + 0.35, 2.78, 3.25, low="front", t=0.18,
                    roof="roof_slate")
        K.rafter_tails(base, X0 + 0.4, X1 - 0.4, YF + 0.3, 2.72, n=4, length=0.16, size=0.1)
        # doors (red / teal), window pairs, lanterns
        for dx, mat in zip(doors, ("door_red", "door_teal")):
            door(base, lit, "front", Y1, dx, ZD, 0.85, 1.8, mat)
        for wx in (-2.3, 2.3):
            K.window_group(base, lit, "front", Y1, wx, 1.65, 0.5, 1.0, n=2, style="single", head=False)
        K.hanging_lantern(base, lit, 0, Y1 + PD - 0.34 + 0.0, 2.5, drop=0.1, s=0.9)
        for side in ("left", "right"):
            win(base, lit, side, X1, 0.0, 1.7, 0.65, 1.0, rail=False)
        win(base, lit, "back", -Y0, -1.6, 1.7, 0.7, 1.0, rail=False, sill=False)
        win(base, lit, "back", -Y0, 1.6, 1.7, 0.7, 1.0, rail=False, sill=False)
        # yard (Base): two stone paths, a low dividing hedge, corner shrubs, small back tree
        for dx in doors:
            K.stepping_stones(base, [(dx + 0.04, YF + 1.05, 9)], z=G, chamfer=0, size=(0.6, 0.5))
        K.hedge(base, -0.42, 0.42, YF + 0.2, 3.5, G, h=0.5)
        K.shrub(base, -3.1, YF + 0.5, G, 0.38, sub=1)
        K.shrub(base, 3.1, YF + 0.5, G, 0.38, sub=1)
        # stage 2: two flower beds (one per family), two mailboxes
        K.flower_bed(ex, -3.0, -1.75, YF + 0.15, YF + 0.5, ("flower_pink", "flower_lilac"), z=G, n=2)
        K.flower_bed(ex, 1.75, 3.0, YF + 0.15, YF + 0.5, ("flower_yellow", "flower_pink"), z=G, n=2, seed=2)
        K.mailbox(ex, -2.2, 3.35, G, mat="door_red", s=0.7, simple=True)
        K.mailbox(ex, 2.2, 3.35, G, mat="door_teal", s=0.7, simple=True)
        # stage 3: resident on the shared porch
        K.resident(res, (-0.45, Y1 + 0.7, ZD), shirt="flower_lilac", s=0.62, detail=False)

    BUILD_FN = {
        "sb_porch_bungalow": b_porch_bungalow,
        "sb_cape_cottage": b_cape_cottage,
        "sb_maple_ranch": b_maple_ranch,
        "sb_twin_gable": b_twin_gable,
    }

    LINEUP_KW = {"res": (2400, 900), "zc": 2.2, "ortho": 39.0}

    def lineup_entries():
        return [(bid, "%s\n%s" % (name, rar)) for bid, name, fam, rar, sig, hmax in BUILDINGS]

    def tidy_and_save():
        win = bpy.context.window
        if win:
            win.scene = bpy.data.scenes[SCENE]
        for s in list(bpy.data.scenes):
            if s.name != SCENE:
                for ob in list(s.collection.objects):
                    bpy.data.objects.remove(ob, do_unlink=True)
                bpy.data.scenes.remove(s)
        for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights, bpy.data.objects):
            for d in list(coll):
                if d.users == 0:
                    coll.remove(d)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    def main(mode):
        sc, info = K.build_buildings(SCENE, BUILDINGS, BUILD_FN)
        st, ok = K.building_stats(info, BUILDINGS, tag="common")
        result = {"ok": ok}
        tag = (sys.argv[sys.argv.index("--") + 2] if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 2
               else "")
        if mode == "lineup":
            p = os.path.join(K.EVID, "art_common_lineup%s.png" % tag)
            result["lineup"] = K.render_lineup(lineup_entries(), p, **LINEUP_KW)
            result["close"] = K.render_closeups([b[0] for b in BUILDINGS],
                                                os.path.join(K.EVID, "art_common_close%s.png" % tag), dist=15.5)
            tidy_and_save()
            return result
        assert ok, "a building is over budget / envelope (see table above)"
        K.export_set(bpy.data.scenes[SCENE], BUILDINGS, info, EXPORT, BUILD_JSON, GEN)
        man = K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="common")
        K.check_manifest(EXPORT, MANIFEST)
        result["manifest"] = list(man["buildings"])
        if mode in ("all", "render"):
            result["lineup"] = K.render_lineup(lineup_entries(), os.path.join(K.EVID, "art_common_lineup_final.png"), **LINEUP_KW)
            result["zero"] = K.render_lineup(lineup_entries(), os.path.join(K.EVID, "art_common_lineup_0stars.png"),
                                             include={"Base"}, **LINEUP_KW)
            result["close"] = K.render_closeups([b[0] for b in BUILDINGS],
                                                os.path.join(K.EVID, "art_common_close_final.png"), dist=15.5)
        tidy_and_save()
        with open(os.path.join(EXPORT, "common_v1_stats.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(st, fh, indent=1)
            fh.write("\n")
        return result

    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    MODE = _argv[0] if _argv else "all"
    if __name__ == "__main__":
        RESULT = main(MODE)
        print("[common] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            K.check_manifest(EXPORT, MANIFEST)
        else:
            print(__doc__)
