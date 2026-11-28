"""Hatch a City - Storybook Village v1: the 8 st_* buildings (replaces the BuildPlaceholders.luau stand-ins).
Catalog: docs/CATALOG_8EGGS.md + src/shared/Buildings.luau. Notes: docs/STORYBOOK_ART.md.

  st_toadstool_cottage  Toadstool Cottage    Home   Rare       mushroom house: cream stem, red spotted cap, round door
  st_teapot_tearoom     Teapot Tea Room      Shop   Rare       round blue teapot, spout, handle, gold-knob lid, pink awning
  st_boot_house         Button Boot House    Home   Legendary  giant button boot: toe porch, laces, gold buttons, plum roof
  st_wishing_well       Wishing Well Green   Green  Legendary  roofed stone well + crank, tall hedge arch with lanterns
  st_cuckoo_clock_shop  Cuckoo Clock Shop    Shop   Mythic     carved clock tower, steep plum roof, lit clock ring, pine-cone
                                                               weights, balcony, cuckoo; generic signature `mythic`
  st_hedge_maze         Hedge Maze Garden    Green  Mythic     hedge rings, four-ball topiary tower, gold gem; `mythic`
  st_beanstalk_house    Beanstalk Sky House  Home   Celestial  twin twisting beanstalk to a cloud cottage + star; `celestial`
  st_starlight_library  Starlight Library    Shop   Celestial  eight stacked books, domed reading room, gold spire + star;
                                                               `celestial`

Pipeline = the Suburban one, unchanged: the shared kit art/blender/hac_suburban_kit.py is IMPORTED READ-ONLY (Builder,
roofs, windows, yard, resident, export_set, convert_set, check_manifest, render helpers). At import time this script
only APPENDS its storybook colours to the kit's in-memory palette (columns 39+; columns 0-38 stay the suburban ones)
and points the kit's module globals (MESH_PREFIX, PALETTE_FILE, BUDGET.Celestial) at this set. The kit file is never
written. Front = Blender +Y (Roblox -Z); 1 unit = 1 stud; origin bottom centre; footprint <= 7.4.

Generic signatures: Signature.luau's generic entry (`mythic` / `celestial`) has no tracks, and the player plays the
whole-model rise ONLY when the model has no Anim parts. So these buildings export NO <id>_anim_* objects (asserted).
Their crown piece (gem / star) is gold in Base (reads at 0 stars) with a slightly larger lit shell in stage1_lights.

Run HEADLESS only (build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_storybook_v1.py -- <mode> [tag]
Modes: stats          build + per-building table only
       lineup [tag]   build + line-up renders (colour, grey, silhouette, 0 stars) + close-ups, save .blend
       all            build, export OBJ/FBX, convert .mesh v2.00 + manifest.json + StorybookManifest.luau,
                      re-check every .mesh, renders, save .blend
Plain Python 3:
  python art/blender/hac_storybook_v1.py --check   re-read every .mesh listed in the manifest (counts, winding, UVs)
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only)

EXPORT = os.path.join(PROJ, "art", "export", "storybook_v1")
PALETTE_FILE = "hac_storybook_palette.png"
PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
MESH_PREFIX = "rbxasset://HAC/storybook_v1/"
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "suburban")
BLEND = os.path.join(HERE, "hac_storybook_v1.blend")
LUAU = os.path.join(PROJ, "studio", "StorybookManifest.luau")
BUILD_JSON = "storybook_build.json"
MANIFEST = "manifest.json"
GENERATOR = "art/blender/hac_storybook_v1.py"

# ------------------------------------------------------------------ storybook colours, APPENDED to the kit palette
ST_PALETTE = [
    ("plaster",        "F4E6CC", False),   # fairy-tale plaster
    ("timber",         "5B3D2A", False),   # dark timber framing
    ("roof_plum",      "7D4B91", False),
    ("roof_plum_dark", "5A346B", False),
    ("roof_blue",      "4E6AB3", False),
    ("roof_blue_dark", "394E8A", False),
    ("mush_red",       "D8443C", False),
    ("mush_red_dark",  "A3302C", False),
    ("mush_cream",     "FFF4E0", False),   # toadstool stem + spots, clock face
    ("teapot_blue",    "74A9DE", False),
    ("teapot_dark",    "4C7FBF", False),
    ("gold",           "F2C24F", False),
    ("gold_dark",      "C99430", False),
    ("bean_green",     "6CC04A", False),
    ("bean_dark",      "3E8E34", False),
    ("cloud",          "F2F5FF", False),
    ("book_red",       "C9514A", False),
    ("book_teal",      "3A9D96", False),
    ("book_navy",      "3F4F92", False),
    ("pages",          "FBF2D8", False),
    ("boot_brown",     "92603C", False),
    ("boot_dark",      "66412A", False),
    ("water",          "62B8DC", False),
]
for _n, _h, _e in ST_PALETTE:
    if _n not in K.PIDX:
        K.PALETTE.append((_n, _h, _e))
        K.PIDX[_n] = len(K.PALETTE) - 1
        if _e:
            K.EMISSIVE.add(_n)
assert len(K.PALETTE) <= K.COLS, len(K.PALETTE)

# kit module globals pointed at this set (in memory only)
K.MESH_PREFIX = MESH_PREFIX
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = PALETTE_PATH
K.BUDGET["Celestial"] = 4200                 # docs/THEMES_PASS.md section 3
K.HEIGHT_LIMIT["Celestial"] = 27.0

BUILDINGS = [
    # id, name, family, rarity, signature, catalog maxHeight
    ("st_toadstool_cottage", "Toadstool Cottage", "Home", "Rare", None, 11.0),
    ("st_teapot_tearoom", "Teapot Tea Room", "Shop", "Rare", None, 11.0),
    ("st_boot_house", "Button Boot House", "Home", "Legendary", None, 15.0),
    ("st_wishing_well", "Wishing Well Green", "Green", "Legendary", None, 15.0),
    ("st_cuckoo_clock_shop", "Cuckoo Clock Shop", "Shop", "Mythic", "mythic", 19.0),
    ("st_hedge_maze", "Hedge Maze Garden", "Green", "Mythic", "mythic", 19.0),
    ("st_beanstalk_house", "Beanstalk Sky House", "Home", "Celestial", "celestial", 27.0),
    ("st_starlight_library", "Starlight Library", "Shop", "Celestial", "celestial", 27.0),
]
ORDER = [b[0] for b in BUILDINGS]
# per-tier height bands this set aims for (inside the catalog envelope; Suburban rulings + Celestial from other themes)
BANDS = {"Rare": (8.5, 10.0), "Legendary": (12.0, 14.5), "Mythic": (17.0, 18.0), "Celestial": (21.0, 26.0)}

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz, facade = K.rot_xyz, K.facade
    RAD = math.radians

    # -------------------------------------------------------------- local helpers (built on kit Builder primitives)
    def R_to(n):
        """rotation taking local +Z to direction n"""
        return Vector((0, 0, 1)).rotation_difference(Vector(n).normalized()).to_matrix()

    def seg(b, p0, p1, r0, r1, mat, sides=6):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        b.cyl(p0, r0, d.length, mat, sides=sides, r2=r1, R=R_to(d))

    def dome(b, c, r, h, mat, sides=12, rings=3, rot=0.0):
        """closed half-ellipsoid dome standing on c (flat bottom), apex at c.z + h"""
        bm = b.bm
        C = Vector(c)
        angs = [RAD(rot) + 2 * math.pi * i / sides for i in range(sides)]
        layers = []
        for k in range(rings):
            a = (math.pi / 2) * k / rings
            rr, z = r * math.cos(a), h * math.sin(a)
            layers.append([bm.verts.new(C + Vector((rr * math.cos(t), rr * math.sin(t), z))) for t in angs])
        apex = bm.verts.new(C + Vector((0, 0, h)))
        b._face(list(reversed(layers[0])), mat)
        for k in range(rings - 1):
            A, B = layers[k], layers[k + 1]
            for i in range(sides):
                j = (i + 1) % sides
                b._face((A[i], A[j], B[j], B[i]), mat)
        L = layers[-1]
        for i in range(sides):
            b._face((L[i], L[(i + 1) % sides], apex), mat)

    def star(b, c, r, t, mat, R=None, n=5, inner=0.45):
        """chunky 5-point star facing +Y (local XZ plane), closed, centre-fanned caps with a slight bulge"""
        R = R if R is not None else Matrix.Identity(3)
        bm = b.bm
        C = Vector(c)
        pts = []
        for i in range(2 * n):
            a = math.pi / 2 + i * math.pi / n
            rr = r if i % 2 == 0 else r * inner
            pts.append((rr * math.cos(a), rr * math.sin(a)))
        F = [bm.verts.new(C + R @ Vector((x, t / 2, z))) for x, z in pts]
        Bk = [bm.verts.new(C + R @ Vector((x, -t / 2, z))) for x, z in pts]
        cf = bm.verts.new(C + R @ Vector((0, t * 0.85, 0)))
        cb = bm.verts.new(C + R @ Vector((0, -t * 0.85, 0)))
        m = len(pts)
        for i in range(m):
            j = (i + 1) % m
            b._face((F[i], F[j], cf), mat)
            b._face((Bk[j], Bk[i], cb), mat)
            b._face((F[j], F[i], Bk[i], Bk[j]), mat)

    def gem(b, c, r, up, down, mat, sides=6):
        b.cone(c, r, up, mat, sides=sides)
        b.cone(c, r, down, mat, sides=sides, R=rot_xyz(x=180))

    def curved_window(b, lit, cx, cy, r, ang, v, w, h=None, frame="timber", shape="round", glass="glass_dark"):
        """window on a round wall of radius r (centre cx, cy) at angle ang (deg; 90 = front +Y)"""
        a = RAD(ang)
        n = Vector((math.cos(a), math.sin(a), 0))
        Rw = Matrix.Rotation(a - math.pi / 2, 3, "Z")
        p = Vector((cx, cy, v)) + n * r
        if shape == "round":
            Rr = Rw @ rot_xyz(x=-90)
            b.cyl(p - n * 0.1, w / 2 + 0.13, 0.2, frame, sides=8, R=Rr, rot=22.5)
            b.cyl(p - n * 0.02, w / 2, 0.15, glass, sides=8, R=Rr, rot=22.5)
            if lit is not None:
                lit.cyl(p + n * 0.13, w / 2 - 0.05, 0.03, "lit", sides=8, R=Rr, rot=22.5)
            b.box(p + n * 0.15, (w, 0.05, 0.07), frame, Rw)
        else:
            b.box(p, (w + 0.24, 0.2, h + 0.24), frame, Rw)
            b.box(p + n * 0.06, (w, 0.14, h), glass, Rw)
            if lit is not None:
                lit.box(p + n * 0.145, (w - 0.06, 0.03, h - 0.06), "lit", Rw)
            b.box(p + n * 0.16, (w, 0.05, 0.07), frame, Rw)
            b.box(p + n * 0.16, (0.07, 0.05, h), frame, Rw)

    def arch_door(b, lit, side, dist, u, z0, w=0.9, h=1.9, C=(0, 0), mat="door_red", frame="timber", knob="gold"):
        """round-topped storybook door with a little lit porthole"""
        R, at = facade(side, dist, C)
        Rr = R @ rot_xyz(x=-90)
        hs = h - w / 2
        b.box(at(u, 0.02, z0 + hs / 2), (w + 0.28, 0.14, hs), frame, R)
        b.cyl(at(u, -0.05, z0 + hs), w / 2 + 0.14, 0.14, frame, sides=8, R=Rr, rot=22.5)
        b.box(at(u, 0.08, z0 + hs / 2), (w, 0.1, hs), mat, R)
        b.cyl(at(u, 0.03, z0 + hs), w / 2, 0.1, mat, sides=8, R=Rr, rot=22.5)
        b.cyl(at(u, 0.1, z0 + hs), w * 0.2, 0.05, "glass_dark", sides=8, R=Rr, rot=22.5)
        if lit is not None:
            lit.cyl(at(u, 0.15, z0 + hs), w * 0.16, 0.025, "lit", sides=8, R=Rr, rot=22.5)
        b.box(at(u, 0.14, z0 + hs * 0.45), (w * 0.8, 0.04, 0.07), frame, R)
        if knob:
            b.box(at(u + w * 0.3, 0.16, z0 + hs * 0.6), (0.1, 0.08, 0.1), knob, R)

    def spots(b, c, a, cz, items, mat="mush_cream", thick=0.28):
        """flattened discs on an ellipsoid (radii a, a, cz) centred c: items (azimuth deg, elevation deg, radius)"""
        C = Vector(c)
        for th, ph, rs in items:
            t, p = RAD(th), RAD(ph)
            pos = Vector((a * math.cos(p) * math.cos(t), a * math.cos(p) * math.sin(t), cz * math.sin(p)))
            nrm = Vector((pos.x / a ** 2, pos.y / a ** 2, pos.z / cz ** 2)).normalized()
            b.ico(C + pos + nrm * 0.02, rs, mat, sub=1, scale_=(1, 1, thick), R=R_to(nrm))

    def mini_toadstool(b, x, y, z, s=1.0):
        b.cyl((x, y, z), 0.11 * s, 0.38 * s, "mush_cream", sides=5)
        b.sphere((x, y, z + 0.38 * s), 0.27 * s, "mush_red", u=6, vseg=3, scale_=(1, 1, 0.55), under="mush_cream")

    def pine(b, x, y, z, h=3.0, r=0.8):
        b.cyl((x, y, z), 0.12, 0.5, "wood_dark", sides=5)
        for k, f in enumerate((0.0, 0.33, 0.62)):
            b.cone((x, y, z + 0.35 + f * h), r * (1 - 0.25 * k), h * 0.48, "bean_dark", sides=7, under="leaf_dark")

    def bench(b, x, y, z, rz=0.0, w=1.3):
        R = rot_xyz(z=rz)
        P = lambda px, py, pz: Vector((x, y, z)) + R @ Vector((px, py, pz))
        b.box(P(0, 0, 0.42), (w, 0.42, 0.08), "porch_wood", R)
        b.box(P(0, -0.2, 0.72), (w, 0.07, 0.4), "porch_wood", R)
        for sx in (-1, 1):
            b.box(P(sx * (w / 2 - 0.1), 0, 0.2), (0.08, 0.38, 0.4), "metal", R)

    # ============================================================== Rare 1: Toadstool Cottage
    def b_toadstool(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        SC = (0.0, -0.3)
        base.cyl((SC[0], SC[1], G), 2.25, 0.32, "stone_light", sides=12, rot=15)
        base.cyl((SC[0], SC[1], G + 0.3), 2.05, 4.7, "mush_cream", sides=12, r2=1.7, rot=15)
        CAP = (0.0, -0.15, 6.05)
        CR, SQ = 3.45, 0.62
        base.sphere(CAP, CR, "mush_red", u=12, vseg=6, scale_=(1, 1, SQ), under="path_stone", cut=-0.3)
        spots(base, CAP, CR, CR * SQ, [(30, 32, 0.52), (150, 30, 0.52), (215, 28, 0.5), (270, 40, 0.48),
                                       (330, 26, 0.48), (0, 62, 0.42), (120, 62, 0.44)])
        # attic window in the cap (front)
        t, p = RAD(90), RAD(18)
        pos = Vector((CR * math.cos(p) * math.cos(t), CR * math.cos(p) * math.sin(t), CR * SQ * math.sin(p)))
        nrm = Vector((pos.x / CR ** 2, pos.y / CR ** 2, pos.z / (CR * SQ) ** 2)).normalized()
        P = Vector(CAP) + pos
        Rn = R_to(nrm)
        base.cyl(P - nrm * 0.15, 0.55, 0.26, "timber", sides=8, R=Rn, rot=22.5)
        base.cyl(P - nrm * 0.05, 0.42, 0.2, "glass_dark", sides=8, R=Rn, rot=22.5)
        lit.cyl(P + nrm * 0.15, 0.37, 0.03, "lit", sides=8, R=Rn, rot=22.5)
        K.chimney(base, 1.45, -1.65, 7.0, 8.95, w=0.6, d=0.6, mat="stone_light", cap="stone_dark")
        # entry porch with a little plum gable
        PX0, PX1, PY0, PY1 = -0.8, 0.8, 1.0, 2.3
        base.bounds(PX0, PX1, PY0, PY1, G, 2.75, "plaster")
        K.corner_boards(base, PX0, PX1, PY0, PY1, G, 2.75, "timber", t=0.14, which=(2, 3))
        K.gable_roof(base, 0, (PY0 + PY1) / 2 + 0.1, PY1 - PY0 + 0.2, PX1 - PX0, 2.75, 0.85, axis="y", over=0.18,
                     ext=0.18, t=0.15, roof="roof_plum", fill="plaster", trim="timber", soffit="timber")
        arch_door(base, lit, "front", PY1, 0, G + 0.12, w=0.82, h=1.95, mat="door_red")
        base.bounds(-0.6, 0.6, PY1, PY1 + 0.4, G - 0.02, G + 0.12, "path_stone")
        # round windows on the stem
        for ang, v, w in ((30, 2.3, 0.85), (150, 2.3, 0.85), (0, 3.4, 0.6), (180, 3.4, 0.6)):
            rr = 2.05 - 0.35 * ((v - G - 0.3) / 4.7)
            curved_window(base, lit, SC[0], SC[1], rr * math.cos(RAD(15)), ang, v, w, frame="timber")
        K.post_lantern(base, lit, 1.35, 3.05, G, h=1.15)
        K.stepping_stones(base, [(0.05, 2.95), (-0.1, 3.38, 10)], G, size=(0.5, 0.36))
        # stage 2: flower bed, little toadstools, shrubs
        K.flower_bed(ex, -3.3, -1.5, 2.55, 3.15, ("flower_pink", "flower_yellow", "flower_lilac"), z=G, n=4)
        for x, y, s in ((2.35, 2.2, 1.0), (-2.9, -2.6, 0.9)):
            mini_toadstool(ex, x, y, G, s)
        K.shrub(ex, 2.9, -2.7, G, 0.42, sub=1)
        K.resident(res, (0.95, 2.75, G), shirt="mush_red", s=0.6)

    # ============================================================== Rare 2: Teapot Tea Room
    def b_teapot(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        TC = (0.0, -0.5)
        RX, RZ = 2.85, 2.78
        ZC = G + 0.35 + RZ - 0.15
        base.cyl((TC[0], TC[1], G), 1.95, 0.45, "trim_white", sides=10, r2=2.15)
        base.sphere((TC[0], TC[1], ZC), RX, "teapot_blue", u=12, vseg=6, scale_=(1, 1, RZ / RX), under="teapot_dark",
                    cut=-0.6)
        base.cyl((TC[0], TC[1], ZC - 0.5), 2.98, 0.3, "gold", sides=12, rot=15)
        spots(base, (TC[0], TC[1], ZC), RX, RZ, [(70, 40, 0.32), (120, 36, 0.32), (95, 60, 0.28)],
              mat="flower_pink", thick=0.3)
        ZL = ZC + RZ - 0.15
        base.cyl((TC[0], TC[1], ZL - 0.1), 1.5, 0.45, "trim_white", sides=10)
        dome(base, (TC[0], TC[1], ZL + 0.3), 1.52, 1.05, "teapot_blue", sides=10, rings=3)
        zk = ZL + 1.3
        base.cyl((TC[0], TC[1], zk), 0.17, 0.35, "gold", sides=6)
        base.ico((TC[0], TC[1], zk + 0.65), 0.42, "gold", sub=1)
        base.cone((TC[0], TC[1], zk + 0.95), 0.2, 0.85, "gold", sides=6)
        # spout (+X) and handle (-X)
        sd = Vector((math.cos(RAD(28)), math.sin(RAD(28)), 0))      # spout turned towards the front-right
        T0 = Vector((TC[0], TC[1], 0))
        seg(base, T0 + sd * 2.2 + Vector((0, 0, 2.3)), T0 + sd * 3.0 + Vector((0, 0, 4.4)), 0.62, 0.3, "teapot_blue",
            sides=8)
        seg(base, T0 + sd * 2.98 + Vector((0, 0, 4.35)), T0 + sd * 3.1 + Vector((0, 0, 4.7)), 0.34, 0.38,
            "trim_white", sides=8)
        hd = -sd
        pts = [T0 + hd * (2.45 + 0.9 * math.cos(RAD(a))) + Vector((0, 0, ZC + 0.15 + 1.3 * math.sin(RAD(a))))
               for a in range(-90, 91, 30)]
        for a, bb in zip(pts, pts[1:]):
            d = (bb - a).normalized()
            seg(base, a - d * 0.1, bb + d * 0.1, 0.26, 0.26, "trim_white", sides=5)
        # entry vestibule + striped awning (front)
        VX, VY0, VY1, VT = 0.85, 1.15, 2.75, 2.75
        base.bounds(-VX, VX, VY0, VY1, G, VT, "plaster")
        base.bounds(-VX - 0.06, VX + 0.06, VY0, VY1 + 0.06, VT, VT + 0.14, "trim_white")
        K.corner_boards(base, -VX, VX, VY0, VY1, G, VT, "trim_white", t=0.12, which=(2, 3))
        arch_door(base, lit, "front", VY1, 0, G + 0.02, w=0.85, h=1.95, mat="door_teal", frame="trim_white")
        tilt = math.degrees(math.atan2(0.45, 0.75))
        for i in range(6):
            x = -1.25 + 0.5 * (i + 0.5) / 1.0 * (2.5 / 3.0)
            col = "flower_pink" if i % 2 == 0 else "trim_white"
            xc = -1.25 + (i + 0.5) * (2.5 / 6)
            base.box((xc, VY1 + 0.35, VT + 0.15), (2.5 / 6 + 0.002, 0.82, 0.08), col, rot_xyz(x=-tilt))
        base.bounds(-0.65, 0.65, VY1, VY1 + 0.38, G - 0.02, G + 0.1, "path_stone")
        # round windows
        for ang, v, w in ((60, ZC + 0.15, 0.85), (132, ZC + 0.15, 0.85), (270, ZC + 0.15, 0.8)):
            dz = (v - ZC) / RZ
            rr = RX * math.sqrt(max(0.0, 1 - dz * dz)) * math.cos(RAD(11.25)) - 0.05
            curved_window(base, lit, TC[0], TC[1], rr, ang, v, w, frame="trim_white")
        K.stepping_stones(base, [(0.05, 3.3)], G, size=(0.5, 0.36))
        # stage 2: cafe tables with parasols, teacup planter, shrubs
        for x, y, col in ((2.5, 2.55, "flower_pink"), (-2.75, 2.65, "teapot_blue")):
            ex.cyl((x, y, G), 0.06, 0.75, "metal", sides=4)
            ex.cyl((x, y, G + 0.75), 0.4, 0.06, "trim_white", sides=8)
            ex.cyl((x, y, G + 0.8), 0.04, 1.0, "trim_white", sides=4)
            ex.cone((x, y, G + 1.65), 0.75, 0.4, col, sides=8, under="trim_white")
        K.shrub(ex, -2.95, -2.9, G, 0.42, sub=1)
        K.resident(res, (-1.25, 3.0, G), shirt="teapot_dark", s=0.6)

    # ============================================================== Legendary 1: Button Boot House
    def b_boot(S):
        """v2: the boot stands in PROFILE (toe points +X) so it reads as a boot from the plot camera; the door is on
        the toe's front (+Y) side under a little plum gable"""
        base, lit, ex, res = S.std()
        G = K.lot(base)
        SX, SYC = -1.15, -0.6           # shaft centre
        TY0, TY1 = -2.55, 1.35          # toe width (y)
        base.cbox(0, SYC, 6.8, 4.6, G, G + 0.45, "boot_dark", c=1.0)                    # sole
        base.cbox(-2.6, SYC, 1.6, 4.3, G, G + 1.05, "boot_dark", c=0.35)                # heel (back, -X)
        z1 = G + 0.45
        prof = [(-0.6, z1), (2.75, z1), (3.25, 1.2), (3.1, 2.05), (2.5, 2.75), (1.2, 3.3), (-0.6, 3.45)]
        base.prism_y(prof, TY0, TY1, "boot_brown")
        prof2 = [(x * 0.94 - 0.04, z1 + (z - z1) * 0.88) for x, z in prof]
        base.prism_y(prof2, TY0 - 0.3, TY0 + 0.01, "boot_brown")
        base.prism_y(prof2, TY1 - 0.01, TY1 + 0.3, "boot_brown")
        cap = [(1.95, z1), (2.82, z1), (3.29, 1.2), (3.14, 2.08), (2.53, 2.8), (1.95, 3.05)]
        base.prism_y(cap, TY0 + 0.05, TY1 - 0.05, "boot_dark")
        # shaft + turned-down cuff with a honey stitch line
        base.cbox(SX, SYC, 4.1, 4.3, z1, 9.0, "boot_brown", c=0.7)
        base.cbox(SX, SYC, 4.45, 4.65, 8.4, 9.5, "boot_dark", c=0.8)
        base.cbox(SX, SYC, 4.5, 4.7, 8.35, 8.5, "shingle_honey", c=0.8)
        # tongue + eyelets + criss-cross laces + bow on the instep face (+X)
        FX = SX + 2.05
        base.box((FX + 0.08, SYC, 6.15), (0.18, 1.35, 5.3), "shingle_honey")
        for i in range(5):
            z = 4.0 + i * 1.0
            for sy in (-1, 1):
                base.box((FX + 0.12, SYC + sy * 0.85, z), (0.12, 0.22, 0.22), "gold")
        for i in range(4):
            z = 4.0 + i * 1.0 + 0.5
            for sg in (-1, 1):
                base.box((FX + 0.22, SYC, z), (0.08, 1.95, 0.11), "door_red", rot_xyz(x=sg * 30))
        for sy in (-1, 1):
            base.ico((FX + 0.28, SYC + sy * 0.38, 8.55), 0.3, "door_red", sub=1, scale_=(0.4, 1.2, 0.8))
            base.box((FX + 0.25, SYC + sy * 0.3, 8.0), (0.06, 0.08, 0.8), "door_red", rot_xyz(x=-sy * 15))
        base.ico((FX + 0.3, SYC, 8.55), 0.16, "door_red", sub=1)
        # gold buttons up the front (+Y) of the shaft on a flap
        FY = SYC + 2.15
        base.box((SX + 1.25, FY + 0.05, 6.0), (0.7, 0.1, 5.4), "boot_dark")
        for i in range(6):
            base.ico((SX + 1.25, FY + 0.15, 3.7 + i * 0.9), 0.2, "gold", sub=1, scale_=(1, 0.6, 1))
        for v in (4.9, 7.2):
            K.window(base, lit, "front", 2.15, -0.45, v, 0.75, 1.0, C=(SX, SYC), frame="timber", style="cross",
                     sill=True, head=False)
            K.window(base, lit, "left", 2.05, 0.0, v, 0.75, 1.0, C=(SX, SYC), frame="timber", style="cross",
                     sill=True, head=False)
        K.flower_box(base, "front", 2.15, -0.45, 4.25, 1.0, C=(SX, SYC), box="boot_dark")
        K.window(base, lit, "back", 2.15, 0.0, 5.8, 0.8, 1.0, C=(SX, SYC), frame="timber", style="cross", head=False)
        # door porch on the toe's front side
        VX0, VX1, VY0, VY1, VT = 1.05, 2.45, 1.1, 2.3, 2.8
        base.bounds(VX0, VX1, VY0, VY1, z1, VT, "plaster")
        K.corner_boards(base, VX0, VX1, VY0, VY1, z1, VT, "timber", t=0.14, which=(2, 3))
        K.gable_roof(base, (VX0 + VX1) / 2, (VY0 + VY1) / 2, VY1 - VY0, VX1 - VX0, VT, 0.7, axis="y", over=0.16,
                     ext=0.14, t=0.14, roof="roof_plum", fill="plaster", trim="timber", soffit="timber")
        DXc = (VX0 + VX1) / 2
        arch_door(base, lit, "front", VY1, DXc, z1, w=0.82, h=1.95, mat="door_teal")
        base.bounds(DXc - 0.6, DXc + 0.6, VY1 - 0.05, VY1 + 0.4, G - 0.02, z1 - 0.05, "path_stone")
        K.wall_lantern(base, lit, "front", VY1, DXc + 0.6, 2.05, s=0.8)
        nrm = Vector((0.76, 0, 0.65)).normalized()
        for y in (-1.6, -0.2):
            P = Vector((2.73, y, 2.42))
            Rn = R_to(nrm)
            base.cyl(P - nrm * 0.12, 0.4, 0.2, "timber", sides=8, R=Rn, rot=22.5)
            base.cyl(P - nrm * 0.04, 0.3, 0.15, "glass_dark", sides=8, R=Rn, rot=22.5)
            lit.cyl(P + nrm * 0.1, 0.26, 0.03, "lit", sides=8, R=Rn, rot=22.5)
        # plum gable roof (gable to the front), timber gable, chimney
        zr = K.gable_roof(base, SX, SYC, 4.3, 4.45, 9.5, 2.6, axis="y", over=0.25, ext=0.2, t=0.24, roof="roof_plum",
                          fill="plaster", trim="timber", soffit="timber")
        GY = SYC + 2.15
        for sg in (-1, 1):
            base.box((SX + sg * 0.75, GY + 0.03, 10.35), (0.14, 0.1, 1.5), "timber", rot_xyz(y=sg * 40))
        curved_window(base, lit, SX, GY - 0.05, 0.0, 90, 10.75, 0.7, frame="timber")
        K.chimney(base, -2.35, -1.75, 10.3, 13.15, w=0.6, d=0.6, mat="stone_light", cap="stone_dark")
        # stage 2: flower beds, shrubs, clothesline with little socks, mailbox
        K.flower_bed(ex, -3.35, -0.2, 2.4, 2.95, ("flower_pink", "flower_yellow", "flower_lilac"), z=G, n=4)
        K.flower_bed(ex, 2.75, 3.35, -2.6, -0.3, ("flower_yellow", "flower_pink"), z=G, n=3, seed=3)
        for x in (-3.15, 3.15):
            ex.box((x, -3.35, G + 0.75), (0.08, 0.08, 1.5), "porch_wood")
        ex.box((0, -3.35, G + 1.45), (6.3, 0.03, 0.03), "trim_white")
        for x, col in ((-0.4, "flower_pink"), (0.3, "door_teal"), (1.6, "flower_yellow"), (2.3, "book_navy")):
            ex.box((x, -3.35, G + 1.22), (0.18, 0.08, 0.42), col)
            ex.box((x + 0.08, -3.35, G + 1.04), (0.3, 0.08, 0.12), col)
        K.shrub(ex, 3.0, 2.7, G, 0.4, sub=1)
        K.mailbox(ex, -2.9, 3.25, G, mat="roof_plum", simple=True, s=0.85)
        K.resident(res, (0.45, 3.0, G), shirt="book_teal", s=0.6)

    # ============================================================== Legendary 2: Wishing Well Green
    def b_well(S):
        base, lit, ex, res = S.std()
        G = K.lot(base, edge_w=0.22)
        WC = (0.0, 0.85)
        base.cyl((WC[0], WC[1], G - 0.02), 1.95, 0.07, "path_stone", sides=12)
        base.cyl((WC[0], WC[1], G), 1.15, 1.05, "stone_light", sides=10)
        ri = 1.15 * math.cos(RAD(18))
        for i in range(10):
            a = RAD(18 + 36 * i)
            p = (WC[0] + (ri + 0.03) * math.cos(a), WC[1] + (ri + 0.03) * math.sin(a), G + 0.3 + (i % 2) * 0.38)
            base.box(p, (0.46, 0.12, 0.26), "stone_dark", Matrix.Rotation(a + math.pi / 2, 3, "Z"))
        base.cyl((WC[0], WC[1], G + 1.05), 0.88, 0.04, "water", sides=10)
        for i in range(10):
            a = RAD(36 * i)
            base.box((WC[0] + 1.0 * math.cos(a), WC[1] + 1.0 * math.sin(a), G + 1.15), (0.62, 0.32, 0.2), "stone_dark",
                     Matrix.Rotation(a + math.pi / 2, 3, "Z"))
        for x in (-1.05, 1.05):
            base.box((x, WC[1], (G + 1.05 + 3.55) / 2), (0.22, 0.22, 3.55 - G - 1.05), "timber")
        seg(base, (-0.95, WC[1], 2.75), (0.95, WC[1], 2.75), 0.17, 0.17, "boot_brown", sides=6)
        seg(base, (1.1, WC[1], 2.75), (1.38, WC[1], 2.75), 0.05, 0.05, "metal", sides=4)
        base.box((1.4, WC[1] + 0.16, 2.6), (0.07, 0.07, 0.42), "metal")
        base.box((1.4, WC[1] + 0.16, 2.4), (0.1, 0.32, 0.1), "boot_brown")
        base.box((0, WC[1], 2.15), (0.04, 0.04, 1.1), "metal")
        base.cyl((0, WC[1], 1.32), 0.24, 0.36, "boot_brown", sides=8, r2=0.3)
        base.cyl((0, WC[1], 1.5), 0.3, 0.06, "metal", sides=8)
        K.gable_roof(base, 0, WC[1], 2.3, 1.7, 3.55, 0.95, axis="x", over=0.32, ext=0.22, t=0.16, roof="roof_plum",
                     fill=None, trim="timber", soffit="timber")
        lit.box((0.3, WC[1] - 0.15, G + 1.1), (0.14, 0.14, 0.02), "lit")
        lit.box((-0.35, WC[1] + 0.3, G + 1.1), (0.12, 0.12, 0.02), "lit")
        lit.box((0.05, WC[1] + 0.45, G + 1.1), (0.1, 0.1, 0.02), "lit")
        # hedge arch behind the well
        AY0, AY1, AZ, RI, RO = -3.1, -1.7, 7.7, 1.75, 3.3
        for sx in (-1, 1):
            K.hedge(base, min(sx * RI, sx * RO), max(sx * RI, sx * RO), AY0, AY1, G, AZ - G, mat="hedge",
                    top="bean_green", c=0.18)
        n = 8
        for k in range(n):
            a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
            prof = [(RI * math.cos(a0), AZ + RI * math.sin(a0)), (RO * math.cos(a0), AZ + RO * math.sin(a0)),
                    (RO * math.cos(a1), AZ + RO * math.sin(a1)), (RI * math.cos(a1), AZ + RI * math.sin(a1))]
            base.prism_y(prof, AY0, AY1, "hedge")
        for k in range(9):
            a = math.pi * (k + 0.5) / 9
            col = ("flower_pink", "flower_yellow", "flower_lilac")[k % 3]
            base.ico((2.52 * math.cos(a), AY1 + 0.04, AZ + 2.52 * math.sin(a)), 0.17, col, sub=1)
        for sx in (-1, 1):
            for z in (2.2, 4.4, 6.6):
                base.ico((sx * 2.52, AY1 + 0.04, z + sx * 0.3), 0.17, "flower_pink" if z != 4.4 else "flower_yellow",
                         sub=1)
        base.ico((0, (AY0 + AY1) / 2, AZ + RO + 0.6), 0.85, "hedge", sub=2, under="leaf_dark")
        for sx in (-1, 1):
            base.ico((sx * 2.55, (AY0 + AY1) / 2, AZ + 1.9), 0.62, "hedge", sub=1, under="leaf_dark")
        base.cone((0, (AY0 + AY1) / 2, AZ + RO + 1.35), 0.2, 0.75, "gold", sides=6)
        base.ico((0, (AY0 + AY1) / 2, AZ + RO + 2.15), 0.14, "gold", sub=1)
        # low hedge wall filling the bottom of the arch + the hanging wishing star
        K.hedge(base, -RI - 0.05, RI + 0.05, AY0 + 0.1, AY0 + 0.75, G, 2.3, mat="hedge", top="bean_green", c=0.1)
        WY = (AY0 + AY1) / 2
        base.box((0, WY, AZ + RI - 0.75), (0.04, 0.04, 1.5), "metal")
        star(base, (0, WY, AZ + RI - 1.95), 0.62, 0.22, "gold")
        star(lit, (0, WY, AZ + RI - 1.95), 0.68, 0.3, "lit")
        for x, drop in ((-1.1, 0.45), (1.1, 0.45)):
            zt = AZ + math.sqrt(max(0.0, RI * RI - x * x))
            K.hanging_lantern(base, lit, x, (AY0 + AY1) / 2, zt, drop=drop, s=1.15)
        K.hedge(base, -3.45, 3.45, -3.5, -3.0, G, 0.8, mat="hedge", top="bean_green")
        bench(base, 2.75, 1.0, G, rz=90)
        for x in (-1.25, 1.25):
            K.post_lantern(base, lit, x, 3.15, G, h=1.05)
        K.stepping_stones(base, [(0.0, 3.05), (0.08, 3.42, 10)], G, size=(0.5, 0.34))
        # stage 2: flower beds, shrubs, toadstools, ducklings? (no: a little birdbath)
        K.flower_bed(ex, -3.3, -1.75, 2.45, 3.1, ("flower_pink", "flower_lilac", "flower_yellow"), z=G, n=4)
        K.flower_bed(ex, 1.75, 3.3, 2.45, 3.1, ("flower_yellow", "flower_pink"), z=G, n=4, seed=2)
        K.shrub(ex, -2.85, 0.6, G, 0.45, sub=1)
        K.shrub(ex, -2.9, -1.3, G, 0.38, sub=1)
        mini_toadstool(ex, 2.9, -1.2, G, 0.8)
        mini_toadstool(ex, 2.6, -0.8, G, 0.6)
        K.resident(res, (1.55, 2.0, G), R=Matrix.Rotation(RAD(40), 3, "Z"), shirt="flower_lilac", s=0.55)

    # ============================================================== Mythic 1: Cuckoo Clock Shop
    def b_cuckoo(S):
        base, lit, ex, res = S.std()
        G = K.lot(base, edge_w=0.22)
        X0, X1, Y0, Y1 = -2.25, 2.25, -2.7, 0.9
        K.plinth(base, X0, X1, Y0, Y1, G, 0.7, "stone_light", cap="stone_dark")
        K.walls(base, X0, X1, Y0, Y1, 0.7, 4.45, "plaster")
        K.corner_boards(base, X0, X1, Y0, Y1, 0.7, 4.45, "timber", t=0.2)
        for x in (-1.0, 1.0):
            base.box((x, Y1 + 0.03, 2.6), (0.14, 0.08, 3.7), "timber")
        CX0, CX1, CY0, CY1, CT = -2.35, 2.35, -2.8, 1.0, 10.8
        K.walls(base, CX0, CX1, CY0, CY1, 4.45, CT, "boot_brown")
        K.belt(base, CX0, CX1, CY0, CY1, 4.5, h=0.3, mat="timber")
        K.corner_boards(base, CX0, CX1, CY0, CY1, 4.45, CT, "boot_dark", t=0.22)
        zr = K.gable_roof(base, 0, (CY0 + CY1) / 2, CY1 - CY0, CX1 - CX0, CT, 4.0, axis="y", over=0.55, ext=0.5,
                          t=0.3, roof="roof_plum", fill="boot_brown", trim="timber", soffit="timber")
        # carved leaf bargeboard along the front rakes
        half, FYR = (CX1 - CX0) / 2, CY1 + 0.5
        slope = 4.0 / half
        for i in range(5):
            x = 0.45 + i * 0.52
            for sx in (-1, 1):
                z = zr - x * slope - 0.4
                base.ico((sx * x, FYR - 0.05, z), 0.26, "boot_dark", sub=1, scale_=(1, 0.35, 0.65),
                         R=rot_xyz(y=-sx * math.degrees(math.atan(slope)) * 0.6))
        # crest: leaves + cuckoo bird on the apex, gold finial with the crown gem
        for sx in (-1, 1):
            base.ico((sx * 0.48, FYR - 0.1, zr + 0.05), 0.55, "boot_dark", sub=1, scale_=(1.1, 0.35, 0.7),
                     R=rot_xyz(y=sx * 30))
        base.ico((0, FYR - 0.15, zr + 0.45), 0.36, "flower_yellow", sub=1, scale_=(0.9, 1.1, 0.9))
        base.ico((0, FYR + 0.12, zr + 0.8), 0.24, "flower_yellow", sub=1)
        base.cone((0, FYR + 0.32, zr + 0.8), 0.08, 0.25, "maple", sides=4, R=rot_xyz(x=-90))
        GZ = 16.55
        base.cyl((0, (CY0 + CY1) / 2, zr - 0.2), 0.09, GZ - zr - 0.2, "gold", sides=6)
        base.ico((0, (CY0 + CY1) / 2, GZ - 0.65), 0.2, "gold", sub=1)
        gem(base, (0, (CY0 + CY1) / 2, GZ), 0.42, 1.0, 0.45, "gold")
        gem(lit, (0, (CY0 + CY1) / 2, GZ), 0.47, 1.1, 0.52, "lit")
        # clock face with lit ring, hands, cuckoo door above
        FC = 7.9
        R, at = facade("front", CY1, (0, 0))
        Rr = R @ rot_xyz(x=-90)
        base.cyl(at(0, -0.05, FC), 1.55, 0.2, "gold", sides=16, R=Rr)
        base.cyl(at(0, 0.0, FC), 1.3, 0.22, "mush_cream", sides=16, R=Rr)
        for k in range(12):
            th = 30 * k
            base.box(at(1.06 * math.sin(RAD(th)), 0.23, FC + 1.06 * math.cos(RAD(th))),
                     (0.09, 0.06, 0.28 if k % 3 == 0 else 0.16), "boot_dark", rot_xyz(y=th))
        for th, L, wd in ((300, 0.62, 0.13), (60, 0.95, 0.09)):
            base.box(at(L / 2 * math.sin(RAD(th)), 0.27, FC + L / 2 * math.cos(RAD(th))), (wd, 0.05, L), "boot_dark",
                     rot_xyz(y=th))
        base.ico(at(0, 0.3, FC), 0.13, "gold", sub=1)
        for k in range(12):
            th = 360 * k / 12
            lit.box(at(1.42 * math.sin(RAD(th)), 0.16, FC + 1.42 * math.cos(RAD(th))), (0.62, 0.04, 0.11), "lit",
                    rot_xyz(y=th + 90))
        DZ = 10.05
        base.box(at(0, 0.02, DZ), (0.95, 0.14, 0.95), "timber")
        base.box(at(0, 0.08, DZ), (0.7, 0.1, 0.7), "glass_dark")
        lit.box(at(0, 0.135, DZ), (0.64, 0.02, 0.64), "lit")
        for sx in (-1, 1):
            base.box(at(sx * 0.55, 0.3, DZ), (0.32, 0.06, 0.66), "boot_brown", rot_xyz(z=sx * 50))
        base.box(at(0, 0.45, DZ - 0.35), (0.6, 0.5, 0.06), "timber")
        base.ico(at(0, 0.45, DZ - 0.1), 0.22, "flower_yellow", sub=1, scale_=(0.9, 1.2, 0.9))
        base.ico(at(0, 0.62, DZ + 0.12), 0.15, "flower_yellow", sub=1)
        base.cone(at(0, 0.75, DZ + 0.1), 0.06, 0.2, "maple", sides=4, R=rot_xyz(x=-90))
        # balcony with railing and flower pots
        BZ = 4.5
        base.bounds(-2.05, 2.05, CY1, CY1 + 0.9, BZ - 0.15, BZ + 0.05, "porch_wood")
        for sx in (-1.6, 0, 1.6):
            base.box((sx, CY1 + 0.3, BZ - 0.45), (0.12, 0.6, 0.12), "timber", rot_xyz(x=-35))
        for i in range(7):
            x = -1.95 + i * (3.9 / 6)
            base.box((x, CY1 + 0.84, BZ + 0.38), (0.09, 0.09, 0.66), "timber")
        base.bounds(-2.05, 2.05, CY1 + 0.78, CY1 + 0.9, BZ + 0.7, BZ + 0.8, "timber")
        for u in (-1.35, 1.35):
            K.window(base, lit, "front", CY1, u, 5.55, 0.55, 0.85, frame="timber", style="cross", sill=False,
                     head=False)
        # pine-cone weights on chains
        for sx in (-1.92, 1.92):
            base.box((sx, CY1 + 0.6, (BZ - 0.15 + 2.85) / 2), (0.05, 0.05, BZ - 0.15 - 2.85), "metal")
            base.cyl((sx, CY1 + 0.6, 2.75), 0.2, 0.12, "gold", sides=6)
            base.cone((sx, CY1 + 0.6, 2.78), 0.33, 1.05, "boot_dark", sides=8, R=rot_xyz(x=180))
            base.cone((sx, CY1 + 0.6, 2.45), 0.36, 0.5, "boot_brown", sides=8, R=rot_xyz(x=180), rot=22.5)
        # shop front: door, display windows, awning
        arch_door(base, lit, "front", Y1, 0, 0.7, w=0.95, h=2.15, mat="door_teal")
        for u in (-1.5, 1.5):
            K.window(base, lit, "front", Y1, u, 2.25, 0.65, 1.2, frame="timber", style="cross", sill=True, head=False)
        K.shed_roof(base, -2.3, 2.3, Y1, Y1 + 0.6, 3.15, 3.6, low="front", t=0.12, roof="roof_plum", trim="timber",
                    soffit="timber")
        base.bounds(-0.75, 0.75, Y1, Y1 + 0.45, G - 0.02, 0.62, "stone_light")
        base.bounds(-0.75, 0.75, Y1 + 0.45, Y1 + 0.85, G - 0.02, 0.4, "stone_light")
        # side + back windows
        for side, u in (("left", 0.6), ("right", -0.6)):
            K.window(base, lit, side, 2.25, u, 2.3, 0.7, 1.1, C=(0, (Y0 + Y1) / 2), frame="timber", style="cross",
                     head=False)
            K.window(base, lit, side, 2.35, u, 7.4, 0.75, 1.15, C=(0, (CY0 + CY1) / 2), frame="timber", style="cross",
                     head=False)
            K.shutters(base, side, 2.35, u, 7.4, 0.99, 1.15, C=(0, (CY0 + CY1) / 2), mat="shutter_green")
        K.window(base, None, "back", 1.9, 0, 7.4, 0.8, 1.1, C=(0, (CY0 + CY1) / 2 + 0.0), frame="timber", style="cross",
                 head=False)
        for sx in (-2.75, 2.75):
            K.post_lantern(base, lit, sx, 3.1, G, h=1.2)
        K.stepping_stones(base, [(0.0, 2.25), (-0.1, 2.8, 15), (0.05, 3.35)], G)
        # stage 2: pines at the back corners, flower beds, bench
        pine(ex, -2.95, -3.0, G, 3.4, 0.7)
        pine(ex, 2.95, -3.05, G, 2.8, 0.62)
        K.flower_bed(ex, -3.3, -1.1, 1.8, 2.4, ("flower_pink", "flower_yellow", "flower_lilac"), z=G, n=4)
        K.flower_bed(ex, 1.1, 3.3, 1.8, 2.4, ("flower_lilac", "flower_pink"), z=G, n=4, seed=4)
        bench(ex, -2.2, 3.05, G, rz=0, w=1.1)
        K.resident(res, (1.0, 2.9, G), shirt="roof_plum", s=0.6)

    # ============================================================== Mythic 2: Hedge Maze Garden
    def b_maze(S):
        base, lit, ex, res = S.std()
        G = K.lot(base, edge_w=0.22)
        base.bounds(-3.25, 3.25, -3.25, 3.25, G - 0.02, G + 0.03, "path_stone")
        H = 0.95

        def hz(x0, x1, y0, y1, h=H):
            K.hedge(base, x0, x1, y0, y1, G, h, mat="hedge", top="bean_green", c=0.07)
        E1, T1 = 3.3, 0.45
        hz(-E1, -0.6, E1 - T1, E1)
        hz(0.6, E1, E1 - T1, E1)
        hz(-E1, E1, -E1, -E1 + T1)
        hz(-E1, -E1 + T1, -E1 + T1, E1 - T1)
        hz(E1 - T1, E1, -E1 + T1, E1 - T1)
        E2, T2 = 2.25, 0.4
        hz(-E2, E2, E2 - T2, E2)
        hz(-E2, E2, -E2, -E2 + T2)
        hz(-E2, -E2 + T2, -E2 + T2, E2 - T2)
        hz(E2 - T2, E2, -E2 + T2, -0.55)
        hz(E2 - T2, E2, 0.55, E2 - T2)
        E3, T3 = 1.55, 0.32
        hz(-E3, E3, E3 - T3, E3, 0.8)
        hz(-E3, -E3 + T3, -E3, E3 - T3, 0.8)
        hz(E3 - T3, E3, -E3, E3 - T3, 0.8)
        hz(-E3, -0.45, -E3, -E3 + T3, 0.8)
        hz(-1.5, -1.1, E2, E1 - T1)            # stubs between rings
        hz(1.0, 1.4, -E1 + T1, -E2)
        hz(-E1 + T1, -E2, -0.9, -0.5)
        # entrance arch with a lantern
        for sx in (-1, 1):
            hz(sx * 0.6 if sx > 0 else -0.98, 0.98 if sx > 0 else -0.6, E1 - T1, E1, 2.05)
        K.hedge(base, -0.98, 0.98, E1 - T1, E1, G + 2.05, 0.42, mat="hedge", top="bean_green", c=0.07)
        for x, col in ((-0.75, "flower_pink"), (0.0, "flower_yellow"), (0.75, "flower_lilac")):
            base.ico((x, E1 + 0.02, G + 2.3), 0.14, col, sub=1)
        K.hanging_lantern(base, lit, 0, E1 - T1 / 2, G + 2.05, drop=0.25)
        for x, y in ((-E1 + 0.22, E1 - 0.22), (E1 - 0.22, E1 - 0.22), (-E1 + 0.22, -E1 + 0.22), (E1 - 0.22, -E1 + 0.22)):
            K.topiary_cone(base, x, y, G + H, h=1.1, r=0.3, pot=None)
        for x, y in ((-E2 + 0.2, E2 - 0.2), (E2 - 0.2, E2 - 0.2), (-E2 + 0.2, -E2 + 0.2), (E2 - 0.2, -E2 + 0.2)):
            base.cyl((x, y, G + H), 0.05, 0.35, "gold", sides=4)
            lit.ico((x, y, G + H + 0.45), 0.13, "lit", sub=1)
        # central topiary tower
        base.cbox(0, 0, 2.0, 2.0, G, G + 1.1, "stone_light", c=0.5)
        base.cbox(0, 0, 2.2, 2.2, G + 1.1, G + 1.25, "stone_dark", c=0.55)
        for a in (90, 0, 180):
            Rw = Matrix.Rotation(RAD(a) - math.pi / 2, 3, "Z")
            n = Vector((math.cos(RAD(a)), math.sin(RAD(a)), 0))
            base.box(n * 1.0 + Vector((0, 0, G + 0.6)), (0.55, 0.06, 0.55), "gold", Rw)
            lit.box(n * 1.04 + Vector((0, 0, G + 0.6)), (0.4, 0.03, 0.4), "lit", Rw)
        base.cyl((0, 0, G + 1.25), 0.22, 13.3 - G - 1.25, "wood_dark", sides=6)
        balls = [(3.0, 1.45), (5.85, 1.25), (8.4, 1.05), (10.65, 0.88), (12.55, 0.72)]
        for i, (z, r) in enumerate(balls):
            base.ico((0, 0, z), r, "hedge", sub=2, under="leaf_dark", cut=-0.5)
            base.cyl((0, 0, z - r - 0.05), 0.3, 0.12, "gold", sides=6)
            for k, ang in enumerate((60 + 40 * i, 140 + 40 * i)):
                a = RAD(ang)
                col = ("flower_pink", "flower_yellow", "flower_lilac")[(i + k) % 3]
                base.ico((r * 0.92 * math.cos(a), r * 0.92 * math.sin(a), z + r * 0.3), 0.16, col, sub=1)
        base.cyl((0, 0, 13.15), 0.35, 0.4, "gold", sides=6, r2=0.62)
        for k in range(4):
            a = RAD(45 + 90 * k)
            base.box((0.5 * math.cos(a), 0.5 * math.sin(a), 14.1), (0.1, 0.1, 1.0), "gold", rot_xyz(z=45 + 90 * k))
        GZ = 14.75
        gem(base, (0, 0, GZ), 0.6, 1.95, 0.9, "gold")
        gem(lit, (0, 0, GZ), 0.66, 2.1, 0.98, "lit")
        base.ico((0, 0, GZ + 2.25), 0.14, "gold", sub=1)
        # stage 2: flowers in corners, topiary bunny, bench
        for x, y in ((-2.75, 2.55), (2.75, -2.55)):
            ex.ico((x, y, G + 0.12), 0.15, "flower_pink", sub=1)
            ex.ico((x + 0.2, y - 0.15, G + 0.12), 0.14, "flower_yellow", sub=1)
        ex.ico((2.7, 2.55, G + 0.35), 0.3, "hedge", sub=1, scale_=(1.1, 0.9, 0.9))
        ex.ico((2.7, 2.78, G + 0.65), 0.18, "hedge", sub=1)
        for sx in (-0.07, 0.07):
            ex.box((2.7 + sx, 2.8, G + 0.92), (0.06, 0.06, 0.32), "hedge")
        bench(ex, 0.0, -1.95, G, rz=0, w=1.1)
        K.resident(res, (-2.75, 0.4, G), shirt="book_red", s=0.55)

    # ============================================================== Celestial 1: Beanstalk Sky House
    def b_bean(S):
        base, lit, ex, res = S.std()
        G = K.lot(base)
        A = (0.0, -0.35)
        dome(base, (A[0], A[1], G - 0.02), 2.75, 1.25, "hedge", sides=12, rings=3)
        for ang in (20, 140, 260):
            a = RAD(ang)
            seg(base, (A[0] + 0.5 * math.cos(a), A[1] + 0.5 * math.sin(a), 1.2),
                (A[0] + 1.9 * math.cos(a), A[1] + 1.9 * math.sin(a), G + 0.6), 0.22, 0.1, "boot_brown", sides=5)
        ZT = 18.4
        N = 13
        helix = []
        for ph in (0.0, math.pi):
            pts = []
            for i in range(N + 1):
                f = i / N
                z = 0.9 + f * (ZT - 0.9)
                ang = ph + f * 2 * math.pi * 1.6
                rad = 0.5 + 0.3 * math.sin(f * math.pi)
                pts.append(Vector((A[0] + rad * math.cos(ang), A[1] + rad * math.sin(ang), z)))
            helix.append(pts)
            for i in range(N):
                r0, r1 = 0.6 - 0.24 * i / N, 0.6 - 0.24 * (i + 1) / N
                d = (pts[i + 1] - pts[i]).normalized()
                seg(base, pts[i], pts[i + 1] + d * 0.12, r0, r1, "bean_green", sides=6)
                if i:
                    base.ico(pts[i], r0 * 0.98, "bean_green", sub=1)
        leaves = [(0.12, 0, 0.9), (0.2, 1, 1.0), (0.3, 0, 0.95), (0.38, 1, 0.9), (0.47, 0, 0.9), (0.55, 1, 0.85),
                  (0.64, 0, 0.85), (0.72, 1, 0.8), (0.81, 0, 0.75), (0.88, 1, 0.75)]
        for k, (f, h, s) in enumerate(leaves):
            i = int(f * N)
            p = helix[h][i]
            out = Vector((p.x - A[0], p.y - A[1], 0))
            if out.length < 1e-3:
                out = Vector((1, 0, 0))
            out.normalize()
            ang = math.atan2(out.y, out.x)
            R = Matrix.Rotation(ang, 3, "Z") @ rot_xyz(y=-28)
            c = p + out * (0.45 + 0.85 * s)
            base.ico(c, 0.95 * s, "bean_green" if k % 2 else "bean_dark", sub=1, scale_=(1.0, 0.55, 0.1), R=R)
            if k in (2, 5, 8):
                tip = p + out * (0.45 + 1.6 * s)
                K.hanging_lantern(base, lit, tip.x, tip.y, tip.z + 0.2, drop=0.3, s=0.9)
        for f, h in ((0.25, 0), (0.6, 1)):
            p = helix[h][int(f * N)]
            out = Vector((p.x - A[0], p.y - A[1], 0)).normalized()
            base.ico(p + out * 0.8 - Vector((0, 0, 0.6)), 0.24, "bean_dark", sub=1, scale_=(1, 1, 3.0))
        for k, f in enumerate((0.15, 0.33, 0.5, 0.67, 0.84)):
            p = helix[k % 2][int(f * N)]
            ang = RAD(70 * k + 30)
            lit.ico(p + Vector((1.15 * math.cos(ang), 1.15 * math.sin(ang), 0.5)), 0.09, "lit", sub=1)
        # cloud
        CZ = ZT + 0.2
        for c, r, sc in (((A[0], A[1], CZ), 2.2, (1.3, 1.2, 0.55)), ((-1.95, 0.45, CZ + 0.15), 1.15, (1, 1, 0.75)),
                         ((2.0, 0.15, CZ + 0.05), 1.2, (1, 1, 0.72)), ((0.7, -2.1, CZ + 0.2), 1.15, (1, 1, 0.7)),
                         ((-0.9, 1.65, CZ - 0.15), 1.05, (1, 1, 0.72)), ((-1.35, -1.7, CZ), 1.0, (1, 1, 0.7))):
            base.ico(c, r, "cloud", sub=2, scale_=sc, under="glass_light", cut=-0.45)
        # cloud cottage
        HZ = CZ + 0.95
        X0, X1, Y0, Y1, WT = -1.35, 1.35, -1.55, 0.7, HZ + 2.1
        base.bounds(X0, X1, Y0, Y1, HZ - 0.4, WT, "plaster")
        K.corner_boards(base, X0, X1, Y0, Y1, HZ, WT, "timber", t=0.16)
        K.belt(base, X0, X1, Y0, Y1, HZ + 1.15, h=0.14, out=0.04, mat="timber")
        zr = K.gable_roof(base, 0, (Y0 + Y1) / 2, Y1 - Y0, X1 - X0, WT, 1.55, axis="y", over=0.3, ext=0.28, t=0.18,
                          roof="mush_red", fill="plaster", trim="timber", soffit="timber")
        arch_door(base, lit, "front", Y1, 0, HZ, w=0.7, h=1.5, mat="door_teal")
        for u in (-0.92, 0.92):
            K.window(base, lit, "front", Y1, u, HZ + 0.95, 0.45, 0.6, frame="timber", style="cross", sill=False,
                     head=False)
            K.flower_box(base, "front", Y1, u, HZ + 0.6, 0.62, box="timber", n=2)
        for side in ("left", "right"):
            K.window(base, lit, side, 1.35, 0.0, HZ + 1.0, 0.55, 0.65, C=(0, (Y0 + Y1) / 2), frame="timber",
                     style="cross", head=False)
        curved_window(base, lit, 0, Y1 - 0.02, 0.0, 90, WT + 0.6, 0.55, frame="timber")
        K.chimney(base, 0.75, -1.1, WT + 0.5, zr + 0.55, w=0.45, d=0.45, mat="stone_light", cap="stone_dark")
        SZ = zr + 1.7
        base.cyl((0, (Y0 + Y1) / 2 + 0.3, zr - 0.3), 0.07, SZ - zr - 0.3, "gold", sides=6)
        star(base, (0, (Y0 + Y1) / 2 + 0.3, SZ), 0.88, 0.3, "gold")
        star(lit, (0, (Y0 + Y1) / 2 + 0.3, SZ), 0.95, 0.4, "lit")
        # ground garden
        K.post_lantern(base, lit, 1.9, 2.6, G, h=1.1)
        K.stepping_stones(base, [(0.4, 2.7), (0.6, 3.3, 20)], G)
        # stage 2: pumpkins, veggie bed, watering can, fence
        for x, y, r in ((-2.55, 2.4, 0.4), (-1.85, 2.95, 0.3), (2.7, -2.4, 0.36)):
            ex.ico((x, y, G + r * 0.7), r, "maple", sub=1, scale_=(1, 1, 0.75))
            ex.cyl((x, y, G + r * 1.2), 0.05, 0.18, "bean_dark", sides=4)
        K.flower_bed(ex, 2.3, 3.35, -1.2, 1.5, ("flower_yellow", "flower_pink", "flower_lilac"), z=G, n=4)
        ex.cyl((-2.75, -2.6, G), 0.25, 0.4, "teapot_blue", sides=8)
        seg(ex, (-2.55, -2.6, G + 0.3), (-2.15, -2.6, G + 0.55), 0.06, 0.04, "teapot_blue", sides=4)
        K.picket_fence(ex, -3.4, 3.4, 3.45, G, h=0.55, n=12, gap_at=0.5, gap_w=1.1)
        K.resident(res, (1.25, 1.95, G), R=Matrix.Rotation(RAD(25), 3, "Z"), shirt="mush_red", s=0.6)

    # ============================================================== Celestial 2: Starlight Library
    def b_library(S):
        base, lit, ex, res = S.std()
        G = K.lot(base, edge_w=0.22)
        BC = (0.0, -0.45)
        books = [(6.5, 5.5, 1.5, 0, "book_red"), (5.9, 5.0, 1.3, 8, "book_teal"), (5.5, 4.6, 1.2, -7, "book_navy"),
                 (5.1, 4.3, 1.1, 11, "roof_plum"), (4.7, 3.9, 1.0, -5, "bean_dark"), (4.3, 3.6, 1.0, 9, "gold_dark"),
                 (3.9, 3.3, 0.95, -8, "book_red"), (3.5, 3.0, 0.9, 5, "book_teal")]
        z = G
        for i, (w, d, t, rz, col) in enumerate(books):
            R = rot_xyz(z=rz)
            O = Vector((BC[0], BC[1], z))

            def M(p):
                return O + R @ Vector(p)
            base.box(M((0, 0, 0.07)), (w, d, 0.14), col, R)
            base.box(M((0, 0, t - 0.07)), (w, d, 0.14), col, R)
            base.box(M((0, -d / 2 + 0.08, t / 2)), (w, 0.16, t), col, R)
            base.box(M((0, -0.06, t / 2)), (w - 0.24, d - 0.2, t - 0.2), "pages", R)
            for k in (1, 2):
                zz = 0.1 + k * (t - 0.2) / 3
                base.box(M((0, d / 2 - 0.15, zz)), (w - 0.3, 0.03, 0.035), "stone_light", R)
            base.box(M((-w / 2 + 0.6, -d / 2 + 0.01, t / 2)), (0.12, 0.04, t + 0.02), "gold", R)
            base.box(M((w / 2 - 0.6, -d / 2 + 0.01, t / 2)), (0.12, 0.04, t + 0.02), "gold", R)
            us = (-2.15, 2.15) if i == 0 else ((-w * 0.27, w * 0.27) if i % 2 else (-w * 0.3, 0.0, w * 0.3))
            for u in us:
                base.box(M((u, d / 2 - 0.15, t / 2)), (0.66, 0.05, t * 0.62), "timber", R)
                base.box(M((u, d / 2 - 0.12, t / 2)), (0.52, 0.04, t * 0.48), "glass_dark", R)
                lit.box(M((u, d / 2 - 0.09, t / 2)), (0.46, 0.03, t * 0.42), "lit", R)
            if i:
                for sx in (-1, 1):
                    base.box(M((sx * (w / 2 - 0.14), 0.1, t / 2)), (0.05, 0.62, t * 0.6), "timber", R)
                    lit.box(M((sx * (w / 2 - 0.1), 0.1, t / 2)), (0.03, 0.44, t * 0.42), "lit", R)
            z += t
        ZB = z
        # porch on the bottom book
        VX, VY0, VY1, VT = 0.85, 1.95, 2.95, 2.35
        base.bounds(-VX, VX, VY0, VY1, G, VT, "plaster")
        K.corner_boards(base, -VX, VX, VY0, VY1, G, VT, "trim_white", t=0.13, which=(2, 3))
        K.gable_roof(base, 0, (VY0 + VY1) / 2, VY1 - VY0, 2 * VX, VT, 0.75, axis="y", over=0.15, ext=0.15, t=0.14,
                     roof="roof_blue", fill="plaster", trim="trim_white", soffit="trim_white")
        arch_door(base, lit, "front", VY1, 0, G + 0.05, w=0.85, h=1.85, mat="door_navy", frame="trim_white")
        base.bounds(-0.62, 0.62, VY1, VY1 + 0.42, G - 0.02, G + 0.1, "path_stone")
        # domed reading room
        base.cyl((BC[0], BC[1], ZB), 1.6, 2.1, "plaster", sides=8, rot=22.5)
        base.cyl((BC[0], BC[1], ZB + 2.0), 1.72, 0.2, "gold", sides=8, rot=22.5)
        base.cyl((BC[0], BC[1], ZB - 0.02), 1.7, 0.18, "gold", sides=8, rot=22.5)
        for ang in (0, 45, 90, 135, 180, 270):
            curved_window(base, lit, BC[0], BC[1], 1.6 * math.cos(RAD(22.5)), ang, ZB + 1.0, 0.42, 1.15,
                          frame="trim_white", shape="rect")
        DZ = ZB + 2.2
        dome(base, (BC[0], BC[1], DZ), 1.78, 1.55, "roof_blue", sides=8, rings=3, rot=22.5)
        for k in range(8):
            a = RAD(22.5 + 45 * k)
            seg(base, (BC[0] + 1.74 * math.cos(a), BC[1] + 1.74 * math.sin(a), DZ),
                (BC[0] + 0.45 * math.cos(a), BC[1] + 0.45 * math.sin(a), DZ + 1.45), 0.06, 0.06, "gold", sides=4)
        CZ = DZ + 1.4
        base.cyl((BC[0], BC[1], CZ), 0.5, 0.1, "gold", sides=8)
        for k in range(4):
            a = RAD(45 + 90 * k)
            base.box((BC[0] + 0.38 * math.cos(a), BC[1] + 0.38 * math.sin(a), CZ + 0.4), (0.09, 0.09, 0.62), "gold")
        lit.cyl((BC[0], BC[1], CZ + 0.1), 0.28, 0.6, "lit", sides=8)
        base.cyl((BC[0], BC[1], CZ + 0.7), 0.52, 0.1, "gold", sides=8)
        SP = CZ + 0.8
        base.cone((BC[0], BC[1], SP), 0.42, 6.0, "gold", sides=8)
        for zz, rr in ((SP + 1.6, 0.34), (SP + 3.4, 0.26)):
            base.ico((BC[0], BC[1], zz), rr, "gold", sub=1)
        SZ = SP + 6.5
        star(base, (BC[0], BC[1], SZ), 1.05, 0.34, "gold")
        star(lit, (BC[0], BC[1], SZ), 1.13, 0.44, "lit")
        # rolling ladder on the right
        for y in (0.55, 1.05):
            seg(base, (3.3, y, G), (2.6, y, 6.2), 0.06, 0.06, "porch_wood", sides=4)
        for k in range(8):
            f = (k + 0.7) / 8.5
            base.box((3.3 - 0.7 * f, 0.8, G + 6.0 * f), (0.08, 0.5, 0.07), "porch_wood")
        for sx in (-2.7, 2.7):
            K.post_lantern(base, lit, sx, 3.15, G, h=1.15)
        # stage 2: little book piles, bench, flower beds
        for x, y, rz in ((-2.75, 2.6, 15), (2.6, 2.75, -10)):
            for k, col in enumerate(("book_navy", "book_red", "gold_dark")):
                ex.box((x, y, G + 0.09 + 0.18 * k), (0.62 - 0.08 * k, 0.45 - 0.05 * k, 0.17), col, rot_xyz(z=rz + 12 * k))
        bench(ex, -1.9, 3.15, G, rz=0, w=1.0)
        K.flower_bed(ex, 1.0, 2.2, 3.0, 3.4, ("flower_pink", "flower_lilac"), z=G, n=3)
        K.shrub(ex, -3.0, -3.0, G, 0.4, sub=1)
        K.shrub(ex, 3.0, -3.0, G, 0.4, sub=1)
        K.resident(res, (1.25, 3.05, G), shirt="book_navy", s=0.6)

    BUILD_FN = {
        "st_toadstool_cottage": b_toadstool, "st_teapot_tearoom": b_teapot, "st_boot_house": b_boot,
        "st_wishing_well": b_well, "st_cuckoo_clock_shop": b_cuckoo, "st_hedge_maze": b_maze,
        "st_beanstalk_house": b_bean, "st_starlight_library": b_library,
    }

    # -------------------------------------------------------------- build + stats
    def build():
        os.makedirs(EXPORT, exist_ok=True)
        sc, info = K.build_buildings("hac_storybook", BUILDINGS, BUILD_FN, palette_path=PALETTE_PATH)
        for bid in info:
            for ob, meta in info[bid]:
                assert meta["group"] != "Anim", (bid, ob.name, "generic signatures need NO Anim parts")
        return sc, info

    def band_report(st):
        rows = []
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            s = st[bid]
            lo, hi = BANDS[rar]
            inb = lo - 1e-6 <= s["height"] <= hi + 1e-6
            rows.append({"id": bid, "rarity": rar, "tris": s["tris"], "budget": s["budget"], "parts": s["parts"],
                         "height": s["height"], "band": [lo, hi], "inBand": inb, "max": s["maxHeight"],
                         "footprint": s["footprint"], "ok": s["ok"]})
            print("[storybook] %-21s %-9s tris %4d/%4d height %5.2f band %.1f-%.1f %s max %.0f foot %s %s"
                  % (bid, rar, s["tris"], s["budget"], s["height"], lo, hi, "in" if inb else "OUT", s["maxHeight"],
                     s["footprint"], "OK" if s["ok"] else "OVER"))
        return rows

    # -------------------------------------------------------------- renders
    import numpy as np

    def _load_px(path):
        img = bpy.data.images.load(path, check_existing=False)
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        bpy.data.images.remove(img)
        return px.reshape(h, w, 4)

    def _save_px(arr, dst):
        h, w = arr.shape[0], arr.shape[1]
        out = bpy.data.images.new("hac_tmp_out", w, h, alpha=False)
        out.pixels.foreach_set(arr.ravel())
        out.filepath_raw = dst
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)

    LINEUP_RZ, ELEV, SPACING = 32.0, 26.0, 9.6

    def render_lineup(path, include=None, silhouette=False, night=False):
        n = len(BUILDINGS)
        sc = K.new_render_scene("render_lineup", (4400, 1650), night=night)
        if silhouette:
            for ob in list(sc.collection.objects):
                if ob.name.endswith("_floor"):
                    bpy.data.objects.remove(ob, do_unlink=True)
            bg = sc.world.node_tree.nodes.get("Background")
            bg.inputs["Color"].default_value = (1, 1, 1, 1)
            bg.inputs["Strength"].default_value = 1.0
            sc.view_layers[0].material_override = K.flat_material("hac_sil", (0.03, 0.03, 0.05), emit=True)
        xs = [i * SPACING for i in range(n)]
        for i, (bid, name, fam, rar, sig, hmax) in enumerate(BUILDINGS):
            x = xs[n - 1 - i]
            if not silhouette:
                K.tile(sc, x, 0, LINEUP_RZ)
            K.place_copy(sc, bid, x, 0, LINEUP_RZ, include)
            K.label(sc, "%s\n%s" % (name, rar), x, 8.6, ELEV, 0.8, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 11.1, ELEV, SPACING * n + 2.5)
        K.do_render(sc, path)
        return path

    def render_close(bids, path, night=False):
        tiles = []
        for bid in bids:
            h = [b for b in BUILDINGS if b[0] == bid][0]
            sc = K.new_render_scene("render_close", (900, 1150), night=night)
            K.tile(sc, 0, 0, 0)
            K.place_copy(sc, bid, 0, 0, 0)
            H = {"Rare": 9.5, "Legendary": 14.0, "Mythic": 17.5, "Celestial": 24.0}[h[3]]
            K.persp_camera(sc, (0, 0, H * 0.45), max(22.0, H * 1.65), 24.0, -32.0, lens=50)
            p = os.path.join(EVID, "_tmp_close_%s.png" % bid)
            K.do_render(sc, p)
            tiles.append(p)
        arrs = [_load_px(p) for p in tiles]
        _save_px(np.concatenate(arrs, axis=1), path)
        for p in tiles:
            os.remove(p)
        return path

    def renders(tag):
        out = {}
        sfx = "" if tag in ("", "final") else "_" + tag
        p = os.path.join(EVID, "art_storybook_lineup%s.png" % sfx)
        out["lineup"] = render_lineup(p)
        K.greyscale_copy(p, os.path.join(EVID, "art_storybook_lineup%s_grey.png" % sfx))
        out["silhouette"] = render_lineup(os.path.join(EVID, "art_storybook_lineup%s_silhouette.png" % sfx),
                                          silhouette=True)
        out["0stars"] = render_lineup(os.path.join(EVID, "art_storybook_lineup%s_0stars.png" % sfx), include={"Base"})
        out["dusk"] = render_lineup(os.path.join(EVID, "art_storybook_lineup%s_dusk.png" % sfx), night=True)
        out["close_a"] = render_close(ORDER[:4], os.path.join(EVID, "art_storybook_close_rare_legendary%s.png" % sfx))
        out["close_b"] = render_close(ORDER[4:], os.path.join(EVID, "art_storybook_close_mythic_celestial%s.png" % sfx))
        return out

    def tidy_and_save():
        for s in list(bpy.data.scenes):
            if s.name != "hac_storybook":
                for ob in list(s.collection.objects):
                    bpy.data.objects.remove(ob, do_unlink=True)
                bpy.data.scenes.remove(s)
        for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
            for d in list(coll):
                if d.users == 0:
                    coll.remove(d)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)


# ================================================================== export finishing (plain Python OK)
def finish_manifest():
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = "hac-storybook-v1/1"
    m["theme"] = "storybook"
    m["part"] = "storybook"
    m["mesh_id_prefix"] = MESH_PREFIX
    m["texture"] = MESH_PREFIX + PALETTE_FILE
    m["copy"] = ("art/export/storybook_v1/rbxmesh/*.mesh + art/export/storybook_v1/" + PALETTE_FILE
                 + " -> <Studio content>/HAC/storybook_v1/ (one flat folder)")
    m["signatures"] = ("st_cuckoo_clock_shop / st_hedge_maze = generic 'mythic', st_beanstalk_house / "
                       "st_starlight_library = generic 'celestial': no Anim parts on purpose (Signature.luau plays "
                       "the whole-model rise only when a model has no Anim parts); no signature_motion.json")
    m["paletteNote"] = ("columns 0-38 = the Suburban kit palette unchanged, 39+ = storybook colours appended by "
                        "hac_storybook_v1.py")
    m["order"] = [b for b in ORDER if b in m["buildings"]]
    m["missing"] = [b for b in ORDER if b not in m["buildings"]]
    for bid, b in m["buildings"].items():
        assert all(o["group"] != "Anim" for o in b["objects"].values()), bid
        b["theme"] = "storybook"
        b["catalogMaxHeight"] = b["maxHeight"]
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_storybook_v1.py from art/export/storybook_v1/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    return m


def check():
    return K.check_manifest(EXPORT, MANIFEST)


# ================================================================== main
if IN_BLENDER:
    def main(mode, tag):
        sc, info = build()
        st, ok = K.building_stats(info, BUILDINGS, tag="storybook", verbose=True)
        result = {"ok": ok, "bands": band_report(st)}
        if mode == "stats":
            return result
        if mode == "lineup":
            result["renders"] = renders(tag or "v1")
            tidy_and_save()
            return result
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, GENERATOR)
        bj = os.path.join(EXPORT, BUILD_JSON)
        b = json.load(open(bj, encoding="utf-8"))
        b["format"] = "hac-storybook-v1-build/1"
        with open(bj, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(b, fh, indent=1)
            fh.write("\n")
        K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="storybook")
        m = finish_manifest()
        result["meshes"] = check()
        result["manifest"] = m["order"]
        if mode == "all":
            result["renders"] = renders(tag or "final")
        tidy_and_save()
        return result

    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    MODE = _argv[0] if _argv else "all"
    TAG = _argv[1] if len(_argv) > 1 else ""
    if __name__ == "__main__":
        print("[storybook] kit", K.KIT_VERSION, "FOOT", K.FOOT, "palette", len(K.PALETTE))
        RESULT = main(MODE, TAG)
        print("[storybook] RESULT", json.dumps({k: v for k, v in RESULT.items() if k != "bands"}, default=str))
        if not RESULT["ok"]:
            print("[storybook] WARNING: a building is over budget / envelope (see table above)")
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
