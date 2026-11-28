"""Hatch a City - Industrial v1 (shop egg #8, theme `industrial`, prefix in_, 10 buildings incl. one Celestial).
Contract: docs/FREEBUILD_PASS.md sections 0, 1, 4. Notes: docs/ART_INDUSTRIAL.md.
Style reference (style only, no real building): docs/reference/freebuild/theme_8_industrial.webp - red brick with
arched corbel rows, black steel window grids, a glass box set onto old brick. Mood: converted loft / maker space,
friendly, warm amber windows, soft white steam (never dark smoke). Material balance (lead review of phase 1): red
brick, black steel, raw concrete; mustard and teal only as SMALL accents (a pipe, a door, a valve wheel, a cap).

  in_brick_workshop       Brick Workshop          Shop   Common     gabled brick shop, stepped parapet, corbel arches
  in_loading_dock         Loading Dock Gardens    Green  Common     brick warehouse, concrete dock turned garden
  in_sawtooth_factory     Sawtooth Factory Lofts  Home   Rare       brick hall, three-tooth sawtooth roof, chimney
  in_water_tower_lofts    Water Tower Lofts       Home   Rare       brick loft block, timber water tower on the roof
  in_boiler_house         Boiler House            Home   Rare       arched brick boiler house, round chimney, boiler
  in_gasworks_studio      Gasworks Studio Lofts   Home   Legendary  brick gasholder drum, glass drum, black frame
  in_concrete_library     Concrete Library        Shop   Legendary  brutalist inverted ziggurat, slab tower, planters
  in_smokestack_foundry   Smokestack Foundry      Shop   Mythic     brick foundry, twin chimneys, glass roof box
  in_crane_yard           Crane Yard Park         Green  Mythic     brick depot + park under a tall gantry crane
  in_monolith_powerhouse  Monolith Powerhouse     Home   Celestial  brick hall on concrete pylons, 4 chimneys,
                                                                    glowing stepped glass crown

Names / families / signatures = src/shared/Buildings.luau (worker 09). Same pipeline as the Seaside set
(art/blender/hac_seaside_v1.py): the SHARED kit art/blender/hac_suburban_kit.py is imported READ-ONLY and only
re-pointed at runtime (never edited): 39 suburban palette columns kept in place, industrial columns appended, written
as art/export/industrial_v1/hac_industrial_palette.png; mesh prefix rbxasset://HAC/industrial_v1/.
Front = Blender +Y (Roblox -Z), origin bottom centre, footprint <= 7.4. Every stage1_lights object is recoloured to
the kit's deeper amber `lit_warm` (one emissive colour per object, as the converter requires). No Anim parts.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_industrial_v1.py -- <mode> [tag]
Modes: stats            build + stats only
       lineup [tag]     build + stats + line-up renders (colour, grey, silhouette, 0 stars, 800 px) + plot view
       close [ids]      build + perspective close-ups
       all              build, export OBJ/FBX, convert .mesh v2.00, manifest + Luau, .blend, all renders
Plain Python 3:
  python art/blender/hac_industrial_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs / bands
"""
import os, sys, json, math, random

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "industrial_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "freebuild")
BLEND = os.path.join(HERE, "hac_industrial_v1.blend")
LUAU = os.path.join(PROJ, "studio", "IndustrialManifest.luau")
BUILD_JSON = "industrial_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_industrial_palette.png"
MESH_PREFIX = "rbxasset://HAC/industrial_v1/"
FORMAT = "hac-industrial-v1/1"
SUBURBAN_RARE = os.path.join(PROJ, "art", "export", "suburban_v1", "rare", "obj")   # sb_foursquare (scale renders)

# ------------------------------------------------------------------ palette: suburban columns 0..38 + industrial 39..
INDUSTRIAL_COLOURS = [
    ("brick_red",     "B04E3A", False),   # main warm red brick
    ("brick_deep",    "8C3A2D", False),   # bands, string courses
    ("brick_light",   "D07A55", False),   # cornices, arch rims, lintels
    ("steel_black",   "2F343C", False),   # structural steel, window grids, caps
    ("steel_grey",    "727A86", False),   # roll-up doors, boilers, machinery
    ("mustard",       "E8B23A", False),   # SMALL accent: a pipe, a cap, a valve wheel
    ("teal",          "2E9C94", False),   # SMALL accent: doors
    ("teal_dark",     "237A74", False),
    ("concrete_raw",  "C2BBAF", False),   # brutalist concrete
    ("concrete_dark", "9B9387", False),
    ("glass_sky",     "9CCDE6", False),   # sky glass
    ("steam",         "F4F6F8", False),   # soft white steam puffs
    ("copper",        "C9804E", False),
    ("plaza",         "D9D2C3", False),   # warm paving
    ("brick_shadow",  "5C2A23", False),   # the dark recess of the corbel arches
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + INDUSTRIAL_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.HEIGHT_LIMIT = dict(K.HEIGHT_LIMIT, Celestial=27.0)
K.BUDGET = dict(K.BUDGET, Celestial=4200)

BUILDINGS = [
    # id, name, family, rarity, signature, max height  (src/shared/Buildings.luau)
    ("in_brick_workshop", "Brick Workshop", "Shop", "Common", None, 8.0),
    ("in_loading_dock", "Loading Dock Gardens", "Green", "Common", None, 8.0),
    ("in_sawtooth_factory", "Sawtooth Factory Lofts", "Home", "Rare", None, 11.0),
    ("in_water_tower_lofts", "Water Tower Lofts", "Home", "Rare", None, 11.0),
    ("in_boiler_house", "Boiler House", "Home", "Rare", None, 11.0),
    ("in_gasworks_studio", "Gasworks Studio Lofts", "Home", "Legendary", None, 15.0),
    ("in_concrete_library", "Concrete Library", "Shop", "Legendary", None, 15.0),
    ("in_smokestack_foundry", "Smokestack Foundry", "Shop", "Mythic", "industrial_mythic", 19.0),
    ("in_crane_yard", "Crane Yard Park", "Green", "Mythic", "industrial_mythic", 19.0),
    ("in_monolith_powerhouse", "Monolith Powerhouse", "Home", "Celestial", "industrial_celestial", 27.0),
]
IDS = [b[0] for b in BUILDINGS]
BANDS = {"Common": (5.0, 8.0), "Rare": (8.5, 10.0), "Legendary": (12.0, 14.5), "Mythic": (17.0, 18.5),
         "Celestial": (21.0, 26.0)}

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz, facade = K.rot_xyz, K.facade
    G = 0.2   # lot top

    # -------------------------------------------------------------- generic helpers
    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1 (any direction), cross-section w x h"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def pipe(b, p0, p1, r, mat, sides=6):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        R = d.normalized().to_track_quat("Z", "Y").to_matrix()
        return b.cyl(p0, r, d.length, mat, sides=sides, R=R)

    def tri_caps(b, verts):
        caps = [f for f in {f for v in verts for f in v.link_faces} if len(f.verts) > 4]
        if caps:
            bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def face(cx, cy, ap, a_deg):
        """facade frame on a polygonal round wall: face normal at a_deg, apothem ap. Same (R, at) as K.facade."""
        a = math.radians(a_deg)
        Rw = Matrix.Rotation(a - math.pi / 2, 3, "Z")
        P = Vector((cx, cy, 0)) + Vector((math.cos(a), math.sin(a), 0)) * ap

        def at(u, w, v):
            return P + Rw @ Vector((u, w, v))
        return Rw, at

    def fprism(b, F, pts, w0, w1, mat):
        """(u, v) outline on a facade, extruded outward from w0 to w1"""
        R, at = F
        vs = b.ring_solid([at(u, w0, v) for u, v in pts], [at(u, w1, v) for u, v in pts], mat)
        tri_caps(b, vs)
        return vs

    def arch_pts(u, z0, w, h, segs=4):
        r = w / 2
        return [(u - r, z0), (u + r, z0)] + [(u + r * math.cos(math.pi * k / segs), z0 + h + r * math.sin(math.pi * k / segs))
                                             for k in range(segs + 1)]

    def archwin(b, lit, F, u, z0, w, h, glow=True, bars=1, rim="brick_light", grid="steel_black", pane="glass_sky"):
        """round-headed window: brick rim, warm (or sky glass) pane, black steel bars. z0 sill, h straight part."""
        R, at = F
        fprism(b, F, arch_pts(u, z0 - 0.1, w + 0.3, h + 0.1), -0.02, 0.07, rim)
        if glow:
            fprism(lit, F, arch_pts(u, z0, w, h), 0.0, 0.11, "lit")
        else:
            fprism(b, F, arch_pts(u, z0, w, h), 0.0, 0.1, pane)
        b.box(at(u, 0.13, z0 + (h + w * 0.45) / 2), (0.08, 0.05, h + w * 0.45), grid, R)
        for k in range(bars):
            b.box(at(u, 0.13, z0 + h * (k + 1) / (bars + 1)), (w, 0.05, 0.08), grid, R)

    def gridwin(b, lit, F, u, v, w, h, cols=2, rows=2, glow=True, lintel="brick_light", sill="concrete_raw",
                frame="steel_black"):
        """black steel factory window: frame, warm (or sky) pane, cols x rows grid, optional lintel + sill"""
        R, at = F
        b.box(at(u, 0.02, v), (w + 0.18, 0.1, h + 0.18), frame, R)
        if glow:
            lit.box(at(u, 0.07, v), (w, 0.06, h), "lit", R)
        else:
            b.box(at(u, 0.06, v), (w, 0.06, h), "glass_sky", R)
        for i in range(1, cols):
            b.box(at(u - w / 2 + w * i / cols, 0.11, v), (0.07, 0.05, h), frame, R)
        for j in range(1, rows):
            b.box(at(u, 0.11, v - h / 2 + h * j / rows), (w, 0.05, 0.07), frame, R)
        if lintel:
            b.box(at(u, 0.06, v + h / 2 + 0.2), (w + 0.4, 0.14, 0.22), lintel, R)
        if sill:
            b.box(at(u, 0.08, v - h / 2 - 0.14), (w + 0.3, 0.18, 0.1), sill, R)

    def corbels(b, F, u0, u1, v, n, cornice="brick_light", arch="brick_shadow", course=True, rad=None):
        """the reference's arched corbel table: a projecting cornice at v, n big dark round arches under it, a thin
        light course under the arches"""
        R, at = F
        span = (u1 - u0) / n
        r = rad or span * 0.34
        if cornice:
            b.box(at((u0 + u1) / 2, 0.1, v + 0.12), (u1 - u0 + 0.2, 0.3, 0.26), cornice, R)
        bot = v - 0.1 - r - 0.28
        for i in range(n):
            fprism(b, F, arch_pts(u0 + span * (i + 0.5), bot, 2 * r, 0.28, segs=3), -0.02, 0.05, arch)
        if course:
            b.box(at((u0 + u1) / 2, 0.03, bot - 0.1), (u1 - u0, 0.12, 0.12), cornice or "brick_light", R)

    def puff(b, c, r, seed=0):
        """soft white steam puff: two overlapping faceted blobs"""
        rnd = random.Random(seed)
        x, y, z = c
        b.ico((x, y, z), r, "steam", sub=1, R=rot_xyz(z=rnd.uniform(0, 60)), scale_=(1.15, 1, 0.9))
        b.ico((x + r * 0.75, y + r * 0.2, z - r * 0.3), r * 0.72, "steam", sub=1)

    def chimney(b, x, y, z0, z1, r0, r1, bands=(), mat="brick_red", band="brick_deep", cap="steel_black", sides=8):
        """round tapered brick chimney with contrasting bands and a black cap; returns the top z"""
        b.cyl((x, y, z0), r0, z1 - z0, mat, sides=sides, r2=r1)
        for zb, bm in bands:
            f = (zb - z0) / (z1 - z0)
            rr = r0 + (r1 - r0) * f + 0.07
            b.cyl((x, y, zb), rr, 0.32, bm or band, sides=sides)
        b.cyl((x, y, z1 - 0.06), r1 + 0.1, 0.34, cap, sides=sides)
        return z1 + 0.28

    def planter(b, x, y, z=G, w=0.9, d=0.5, h=0.45, box="concrete_raw", leaf="hedge", flowers=None):
        b.bounds(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + h, box)
        b.ico((x, y, z + h + 0.05), min(w, d) * 0.62, leaf, sub=1, scale_=(w / d * 0.85 if w > d else 1, 1, 0.7),
              under="leaf_dark")
        if flowers:
            b.box((x + w * 0.22, y + d * 0.1, z + h + 0.18), (0.14, 0.14, 0.14), flowers)

    def tree(b, x, y, z=G, h=2.4, r=0.8, mat="hedge"):
        """cheap tree: 5-sided trunk + two faceted blobs (~60 tris)"""
        th = h - r
        b.cyl((x, y, z), 0.13, th, "wood_dark", sides=5, r2=0.09)
        b.ico((x, y, z + th + r * 0.4), r, mat, sub=1, under="leaf_dark")
        b.ico((x + r * 0.45, y + r * 0.15, z + th + r * 0.95), r * 0.6, mat, sub=1, under="leaf_dark")

    def bench(b, x, y, z=G, w=1.0, R=None):
        R = R or Matrix.Identity(3)
        b.box(Vector((x, y, z + 0.4)) + R @ Vector((0, 0, 0)), (w, 0.38, 0.08), "porch_wood", R)
        b.box(Vector((x, y, z + 0.2)) + R @ Vector((0, 0, 0)), (w * 0.8, 0.3, 0.38), "steel_black", R)

    def rolldoor(b, F, u, z0, w, h, mat="steel_grey", ribs=3):
        R, at = F
        b.box(at(u, 0.02, z0 + h / 2 + 0.05), (w + 0.24, 0.1, h + 0.1), "steel_black", R)
        b.box(at(u, 0.06, z0 + h / 2), (w, 0.08, h), mat, R)
        for i in range(ribs):
            b.box(at(u, 0.1, z0 + h * (i + 1) / (ribs + 1)), (w, 0.04, 0.06), "steel_black", R)

    def door(b, lit, F, u, z0, w=0.9, h=1.9, mat="teal", glow=True):
        """steel-framed door with a lit transom"""
        R, at = F
        b.box(at(u, 0.02, z0 + (h + 0.45) / 2), (w + 0.2, 0.1, h + 0.45), "steel_black", R)
        b.box(at(u, 0.07, z0 + h / 2), (w, 0.08, h), mat, R)
        if glow:
            lit.box(at(u, 0.07, z0 + h + 0.22), (w, 0.06, 0.3), "lit", R)

    def lamp(b, lit, F, u, v):
        """black gooseneck wall lamp with a warm glow"""
        R, at = F
        b.box(at(u, 0.15, v), (0.06, 0.3, 0.06), "steel_black", R)
        b.cone(at(u, 0.32, v - 0.18), 0.2, 0.18, "steel_black", sides=4, R=R, rot=45)
        lit.box(at(u, 0.32, v - 0.22), (0.18, 0.18, 0.08), "lit", R)

    # ============================================================== Common 1: Brick Workshop (Shop)
    def b_brick_workshop(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        X0, X1, Y0, Y1, WT = -2.6, 2.6, -2.7, 1.2, 3.9
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G, G + 0.45, "concrete_raw")
        base.bounds(X0, X1, Y0, Y1, G + 0.45, WT, "brick_red")
        K.gable_roof(base, 0, (Y0 + Y1) / 2, Y1 - Y0, X1 - X0, WT, 1.55, axis="y", over=0.25, ext=0.0, t=0.18,
                     roof="roof_charcoal", fill="brick_red", trim="steel_black", soffit="steel_black")
        # stepped brick parapet gable on the front, light coping
        st = [(-2.75, WT - 0.3), (2.75, WT - 0.3), (2.75, WT + 0.45), (1.75, WT + 0.45), (1.75, WT + 1.1),
              (0.8, WT + 1.1), (0.8, WT + 1.75), (-0.8, WT + 1.75), (-0.8, WT + 1.1), (-1.75, WT + 1.1),
              (-1.75, WT + 0.45), (-2.75, WT + 0.45)]
        vs = base.prism_y([(x, z) for x, z in st], Y1 - 0.4, Y1 + 0.06, "brick_red")
        tri_caps(base, vs)
        for x0, x1, z in ((-2.85, -1.7, WT + 0.45), (1.7, 2.85, WT + 0.45), (-1.8, -0.75, WT + 1.1),
                          (0.75, 1.8, WT + 1.1), (-0.9, 0.9, WT + 1.75)):
            base.bounds(x0, x1, Y1 - 0.48, Y1 + 0.14, z, z + 0.16, "brick_light")
        F = facade("front", Y1, (0, 0))
        corbels(base, F, -2.45, 2.45, WT - 0.32, 5)
        K.round_window(base, lit, "front", Y1 + 0.06, 0.0, WT + 0.9, r=0.34, frame="brick_light")
        # big steel shop window, teal door with a black canopy
        gridwin(base, lit, F, -1.15, G + 1.75, 1.9, 1.9, cols=3, rows=2)
        door(base, lit, F, 1.3, G + 0.3, w=0.95, h=1.95)
        base.bounds(0.55, 2.05, Y1, Y1 + 0.9, 2.95, 3.05, "steel_black")
        beam(base, (0.65, Y1 + 0.85, 3.0), (0.65, Y1, 3.55), 0.05, 0.05, "steel_black")
        beam(base, (1.95, Y1 + 0.85, 3.0), (1.95, Y1, 3.55), 0.05, 0.05, "steel_black")
        K.porch_steps(base, 1.3, Y1, G + 0.3, w=1.2, n=1, tread=0.3, mat="concrete_raw", z_ground=G)
        # side windows
        gridwin(base, lit, facade("right", X1, (0, (Y0 + Y1) / 2)), 0.0, 2.2, 1.4, 1.3, cols=2, rows=2, glow=False)
        gridwin(base, lit, facade("left", -X0, (0, (Y0 + Y1) / 2)), 0.3, 2.2, 1.4, 1.3, cols=2, rows=2)
        # square brick chimney at the back with a soft puff; small mustard pipe on the left wall
        K.chimney(base, 1.55, -1.9, WT, 6.6, w=0.62, d=0.62, mat="brick_red", cap="steel_black", band="brick_deep",
                  pot=False)
        puff(base, (1.6, -1.8, 7.15), 0.38, seed=1)
        pipe(base, (X0 - 0.16, -0.4, G), (X0 - 0.16, -0.4, 3.3), 0.11, "mustard")
        pipe(base, (X0 - 0.16, -0.4, 3.3), (X0 + 0.05, -0.4, 3.3), 0.11, "mustard")
        lamp(base, lit, F, 2.15, 2.55)
        # stage 2: planters, workbench + crate, bench
        planter(ex, -2.5, 2.9, w=1.4, d=0.5, flowers="flower_yellow")
        ex.bounds(1.95, 2.95, 2.45, 2.95, G, G + 0.75, "porch_wood")               # outdoor workbench
        ex.bounds(2.0, 2.3, 2.55, 2.85, G + 0.75, G + 0.95, "steel_grey")           # vise
        ex.bounds(-0.6, -0.1, 2.5, 2.95, G, G + 0.42, "wood_dark")                  # crate
        K.resident(res, (0.45, 2.3, G), shirt="mustard", apron="steel_grey", s=0.62, detail=False)

    # ============================================================== Common 2: Loading Dock Gardens (Green)
    def b_loading_dock(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        X0, X1, Y0, Y1, WT = -3.0, 3.0, -3.3, -0.9, 5.0
        base.bounds(X0, X1, Y0, Y1, G, WT, "brick_red")
        base.bounds(X0 - 0.08, X1 + 0.08, Y0 - 0.08, Y1 + 0.08, WT, WT + 0.3, "brick_light")
        F = facade("front", Y1, (0, 0))
        corbels(base, F, -2.75, 2.75, WT - 0.2, 5, cornice=None)
        # concrete dock with black bumpers + steps
        D = 1.15
        base.bounds(X0, X1, Y1, 0.9, G, D, "concrete_raw")
        base.bounds(X0, X1, 0.85, 0.95, D - 0.08, D, "concrete_dark")
        for x in (-1.0, 1.8):
            base.bounds(x - 0.2, x + 0.2, 0.9, 1.05, G + 0.3, D - 0.15, "steel_black")
        K.porch_steps(base, -2.35, 0.9, D, w=1.0, n=3, tread=0.28, mat="concrete_raw", z_ground=G)
        # one roll-up door open (warm workshop glow), one closed
        R, at = F
        base.box(at(-1.3, 0.02, D + 1.15), (2.0, 0.1, 2.3), "steel_black", R)
        lit.box(at(-1.3, 0.06, D + 1.1), (1.75, 0.06, 2.05), "lit", R)
        base.box(at(-1.3, 0.08, D + 2.0), (1.75, 0.1, 0.35), "steel_grey", R)       # door rolled up
        rolldoor(base, F, 1.4, D, 1.75, 2.15)
        gridwin(base, lit, F, -1.3, 4.15, 1.4, 0.7, cols=3, rows=1, glow=False, lintel=None)
        gridwin(base, lit, F, 1.4, 4.15, 1.4, 0.7, cols=3, rows=1, glow=True, lintel=None)
        # black steel canopy with tie rods + festoon bulbs
        CZ = 3.85
        base.bounds(X0 + 0.1, X1 - 0.1, Y1, 0.75, CZ, CZ + 0.14, "steel_black")
        for x in (-2.2, 0.0, 2.2):
            beam(base, (x, 0.7, CZ + 0.12), (x, Y1, CZ + 1.0), 0.06, 0.06, "steel_black")
        for i in range(5):
            lit.box((-2.4 + 1.2 * i, 0.55, CZ - 0.18), (0.16, 0.16, 0.18), "lit")
        # roof vent with a puff
        base.cyl((1.9, -2.3, WT + 0.3), 0.3, 0.8, "steel_black", sides=6)
        puff(base, (2.0, -2.2, WT + 1.55), 0.42, seed=2)
        # the garden: raised beds on the dock and on the lawn, an old crate planter, a tree
        for x in (0.2, 2.2):
            base.bounds(x - 0.6, x + 0.6, -0.4, 0.4, D, D + 0.38, "porch_wood")
            base.ico((x, 0.0, D + 0.45), 0.42, "hedge", sub=1, scale_=(1.4, 0.95, 0.6), under="leaf_dark")
        base.ico((0.45, 0.1, D + 0.72), 0.12, "flower_pink", sub=1)
        base.ico((2.0, -0.1, D + 0.72), 0.12, "door_red", sub=1)
        for x, y in ((-1.8, 2.4), (0.4, 2.4)):
            base.bounds(x - 0.75, x + 0.75, y - 0.45, y + 0.45, G, G + 0.4, "porch_wood")
            base.ico((x, y, G + 0.5), 0.45, "hedge", sub=1, scale_=(1.5, 0.95, 0.6), under="leaf_dark")
        base.bounds(1.85, 3.25, 1.75, 2.75, G, G + 0.85, "teal")                        # crate planter (accent)
        base.ico((2.55, 2.25, G + 0.95), 0.55, "leaf_dark", sub=1, scale_=(1.2, 0.9, 0.6))
        tree(base, -2.75, 1.7, h=2.6, r=0.75)
        # A16 (M10): the back was a blank brick slab: a light brick course, two steel windows, a teal back door, a pipe
        Fb = facade("back", -Y0, (0, 0))
        Rb, atb = Fb
        base.box(atb(0, 0.03, 2.75), (X1 - X0, 0.1, 0.18), "brick_light", Rb)
        for u in (-1.4, 1.4):
            gridwin(base, lit, Fb, u, 3.75, 1.4, 0.9, cols=2, rows=1, glow=False, sill=None)
        door(base, lit, Fb, -1.4, G, w=0.9, h=1.85, glow=False)
        pipe(base, atb(2.6, 0.14, G), atb(2.6, 0.14, WT - 0.1), 0.11, "mustard")
        # stage 2: flowers, watering can, wheelbarrow
        ex.ico((-2.1, 2.5, G + 0.75), 0.13, "flower_yellow", sub=1)
        ex.ico((0.7, 2.3, G + 0.75), 0.13, "flower_pink", sub=1)
        ex.cyl((-0.6, 1.6, G), 0.15, 0.3, "steel_grey", sides=6)
        ex.bounds(-0.75, -0.3, 1.5, 1.7, G + 0.25, G + 0.32, "steel_grey")
        ex.bounds(1.0, 1.6, 1.25, 1.65, G + 0.2, G + 0.5, "mustard")
        K.resident(res, (-0.8, 2.0, G), shirt="hedge", hat="flower_yellow", s=0.62, detail=False)

    # ============================================================== Rare 1: Sawtooth Factory Lofts (Home)
    def b_sawtooth_factory(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        X0, X1, Y0, Y1, WT = -3.1, 3.1, -2.9, 1.9, 5.5
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G, G + 0.5, "concrete_raw")
        base.bounds(X0, X1, Y0, Y1, G + 0.5, WT, "brick_red")
        F = facade("front", Y1, (0, 0))
        corbels(base, F, -2.85, 2.85, WT - 0.15, 6)
        # three-tooth sawtooth roof: brick triangle ends front and back, slopes charcoal, glazing facing +X
        n, H = 3, 2.1
        tw = (X1 - X0) / n
        for i in range(n):
            xa, xb = X0 + tw * i, X0 + tw * (i + 1)
            base.prism_y([(xa, WT), (xb, WT), (xb, WT + H)], Y0, Y1, "roof_charcoal",
                         edge_mats=["roof_charcoal", "glass_sky", "roof_charcoal"], cap="brick_red")
            base.bounds(xa, xb - 0.05, Y1 - 0.02, Y1 + 0.08, WT, WT + 0.14, "brick_light")
            Fg = facade("right", xb, (0, (Y0 + Y1) / 2))
            Rg, atg = Fg
            for k in range(4):
                u = -2.4 + 1.6 * k
                base.box(atg(u, 0.04, WT + H / 2), (0.08, 0.06, H - 0.1), "steel_black", Rg)
            base.box(atg(0, 0.04, WT + H * 0.55), (Y1 - Y0, 0.06, 0.08), "steel_black", Rg)
            if i == 1:
                lit.box(atg(-0.8, 0.03, WT + H * 0.3), (3.0, 0.04, H * 0.45), "lit", Rg)
            base.box(atg(0, 0.03, WT + H + 0.04), (Y1 - Y0, 0.14, 0.1), "steel_black", Rg)
        # front: arched loft windows below, steel windows above, central arched teal door
        for u in (-2.0, 2.0):
            archwin(base, lit, F, u, G + 0.7, 1.1, 1.5, bars=1)
        archwin(base, lit, F, 0.0, G + 0.5, 1.1, 1.4, glow=False, pane="teal", bars=0)
        for u, g in ((-2.0, True), (0.0, False), (2.0, True)):
            gridwin(base, lit, F, u, 4.15, 1.2, 1.15, cols=2, rows=2, glow=g)
        lamp(base, lit, F, -0.95, 2.4)
        # small black balcony on the right upper loft
        base.bounds(1.25, 2.75, Y1, Y1 + 0.6, 3.3, 3.42, "steel_black")
        base.bounds(1.25, 2.75, Y1 + 0.55, Y1 + 0.6, 3.42, 4.0, "steel_black")
        # side windows + chimney with a puff
        Fr = facade("right", X1, (0, (Y0 + Y1) / 2))
        gridwin(base, lit, Fr, -1.0, 2.6, 1.2, 1.4, cols=2, rows=2, glow=False)
        gridwin(base, lit, facade("left", -X0, (0, (Y0 + Y1) / 2)), 0.6, 2.6, 1.2, 1.4, cols=2, rows=2)
        top = chimney(base, -2.45, -2.25, WT, 8.85, 0.5, 0.38, bands=((7.6, None),))
        puff(base, (-2.35, -2.15, top + 0.4), 0.4, seed=4)
        pipe(base, (X1 + 0.15, 1.2, G), (X1 + 0.15, 1.2, 3.6), 0.12, "mustard")
        # stage 2: planters, bikes rack, bench
        planter(ex, -2.55, 2.85, w=1.3, d=0.5, flowers="flower_pink")
        planter(ex, 2.55, 2.85, w=1.3, d=0.5, flowers="flower_yellow")
        bench(ex, 1.0, 2.75, w=1.0)
        K.resident(res, (-0.85, 2.6, G), shirt="shirt", s=0.62, detail=False)

    # ============================================================== Rare 2: Water Tower Lofts (Home)
    def b_water_tower_lofts(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        X0, X1, Y0, Y1, WT = -3.1, 1.3, -2.8, 1.7, 5.3
        C = ((X0 + X1) / 2, 0)
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G, G + 0.45, "concrete_raw")
        base.bounds(X0, X1, Y0, Y1, G + 0.45, WT, "brick_red")
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, 2.75, 2.92, "brick_deep")
        F = facade("front", Y1, C)
        corbels(base, F, -2.0, 2.0, WT + 0.05, 4)
        base.bounds(X0 - 0.12, X1 + 0.12, Y0 - 0.12, Y1 + 0.12, WT + 0.17, WT + 0.4, "brick_light")
        archwin(base, lit, F, -1.35, G + 0.65, 0.9, 1.15, bars=1)
        archwin(base, lit, F, 1.35, G + 0.65, 0.9, 1.15, bars=1, glow=False)
        door(base, lit, F, 0.0, G + 0.45, w=0.9, h=1.75)
        for u, g in ((-1.35, False), (0.0, True), (1.35, True)):
            gridwin(base, lit, F, u, 4.0, 0.95, 1.2, cols=2, rows=2, glow=g, lintel=None)
        gridwin(base, lit, facade("left", -X0, (0, (Y0 + Y1) / 2)), 0.0, 3.9, 1.3, 1.2, cols=2, rows=2)
        # glass + black steel stair box on the right
        GX0, GX1, GY0, GY1, GT = X1, 3.0, -1.3, 1.1, 4.2
        base.bounds(GX0, GX1, GY0, GY1, G, GT, "glass_sky")
        lit.bounds(GX0 + 0.2, GX1 + 0.01, GY0 + 0.2, GY1 + 0.01, G + 0.3, 2.2, "lit")
        base.bounds(GX0 - 0.05, GX1 + 0.1, GY0 - 0.1, GY1 + 0.1, GT, GT + 0.18, "steel_black")
        for x in (GX0 + 0.85, GX1 + 0.03):
            base.bounds(x - 0.05, x + 0.05, GY1, GY1 + 0.06, G, GT, "steel_black")
        base.bounds(GX0, GX1, GY1, GY1 + 0.06, 2.2, 2.32, "steel_black")
        for y in (GY0 + 0.05, 0.0):
            base.bounds(GX1, GX1 + 0.06, y - 0.05, y + 0.05, G, GT, "steel_black")
        # timber water tower on black steel legs (the landmark)
        TX, TY, LZ, TZ = -1.0, -0.8, WT + 0.4, 7.15
        for sx in (-1, 1):
            for sy in (-1, 1):
                beam(base, (TX + sx * 1.0, TY + sy * 1.0, LZ), (TX + sx * 0.75, TY + sy * 0.75, TZ), 0.16, 0.16,
                     "steel_black")
        beam(base, (TX - 0.9, TY + 0.9, LZ + 0.75), (TX + 0.9, TY + 0.9, LZ + 0.75), 0.08, 0.08, "steel_black")
        beam(base, (TX + 0.9, TY - 0.9, LZ + 0.75), (TX + 0.9, TY + 0.9, LZ + 0.75), 0.08, 0.08, "steel_black")
        base.cyl((TX, TY, TZ), 1.2, 0.14, "steel_black", sides=8)
        base.cyl((TX, TY, TZ + 0.14), 1.05, 1.55, "porch_wood", sides=10)
        for z in (TZ + 0.45, TZ + 1.15):
            base.cyl((TX, TY, z), 1.09, 0.1, "steel_black", sides=10)
        base.cone((TX, TY, TZ + 1.69), 1.22, 0.85, "roof_charcoal", sides=10, under="steel_black")
        base.ico((TX, TY, TZ + 2.6), 0.13, "mustard", sub=1)
        # roof planters
        planter(base, 0.6, 0.9, z=WT + 0.4, w=1.0, d=0.5)
        # stage 2: planters, bikes, bench
        planter(ex, -2.4, 2.75, w=1.3, d=0.5, flowers="flower_yellow")
        planter(ex, 2.4, 2.0, w=0.6, d=1.0, flowers="flower_pink")
        bench(ex, 1.35, 2.95, w=1.0)
        K.resident(res, (-0.7, 2.45, G), shirt="teal", s=0.62, detail=False)

    # ============================================================== Rare 3: Boiler House (Home)
    def b_boiler_house(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        X0, X1, Y0, Y1, WT = -3.1, 1.4, -2.5, 1.5, 4.6
        C = ((X0 + X1) / 2, 0)
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G, G + 0.45, "concrete_raw")
        base.bounds(X0, X1, Y0, Y1, G + 0.45, WT, "brick_red")
        zr = K.gable_roof(base, C[0], (Y0 + Y1) / 2, X1 - X0, Y1 - Y0, WT, 1.55, axis="x", over=0.3, ext=0.2, t=0.18,
                          roof="roof_charcoal", fill="brick_red", trim="steel_black", soffit="steel_black")
        # roof monitor (clerestory) along the ridge with warm glass
        MX0, MX1 = -2.4, 0.6
        base.bounds(MX0, MX1, -0.95, 0.0, zr - 0.5, zr + 0.75, "glass_sky")
        lit.bounds(MX0 + 0.3, MX1 - 0.3, -0.25, 0.01, zr - 0.2, zr + 0.6, "lit")
        for x in (MX0 + 1.0, MX0 + 2.0):
            base.bounds(x - 0.05, x + 0.05, -0.04, 0.03, zr - 0.2, zr + 0.75, "steel_black")
        K.gable_roof(base, (MX0 + MX1) / 2, -0.47, MX1 - MX0, 0.95, zr + 0.75, 0.4, axis="x", over=0.2, ext=0.15,
                     t=0.12, roof="roof_charcoal", trim="steel_black", soffit="steel_black")
        F = facade("front", Y1, C)
        corbels(base, F, -2.05, 2.05, WT - 0.15, 4)
        for u in (-1.5, 1.5):
            archwin(base, lit, F, u, G + 0.8, 0.95, 1.6, bars=1)
        door(base, lit, F, 0.0, G + 0.45, w=0.95, h=1.9)
        K.round_window(base, lit, "left", -X0, 0.0, WT + 0.75, r=0.34, C=(0, (Y0 + Y1) / 2), frame="brick_light")
        archwin(base, lit, facade("left", -X0, (0, (Y0 + Y1) / 2)), 0.0, G + 0.8, 0.95, 1.6, bars=1, glow=False)
        # round brick chimney on a concrete plinth, soft puff
        CX, CY = 2.35, -1.5
        base.bounds(CX - 0.75, CX + 0.75, CY - 0.75, CY + 0.75, G, G + 0.9, "concrete_raw")
        top = chimney(base, CX, CY, G + 0.9, 8.8, 0.62, 0.42, bands=((3.3, None), (6.4, None), (8.1, "brick_light")))
        puff(base, (CX + 0.1, CY + 0.15, top + 0.4), 0.42, seed=7)
        # the boiler (steel drum on concrete saddles), mustard pipe + valve wheel
        BX, BY = 2.35, 0.95
        for y in (BY - 0.55, BY + 0.55):
            base.bounds(BX - 0.55, BX + 0.55, y - 0.15, y + 0.15, G, G + 0.55, "concrete_dark")
        base.cyl((BX, BY - 1.0, G + 1.15), 0.75, 2.0, "steel_grey", sides=8, R=rot_xyz(x=-90))
        base.cyl((BX, BY + 1.0, G + 1.15), 0.5, 0.12, "steel_black", sides=8, R=rot_xyz(x=-90))
        pipe(base, (BX, BY, G + 1.85), (BX, BY, 3.4), 0.13, "mustard")
        pipe(base, (BX, BY, 3.4), (X1, BY, 3.4), 0.13, "mustard")
        base.cyl((BX + 0.25, BY + 1.12, G + 1.15), 0.28, 0.06, "mustard", sides=8, R=rot_xyz(x=-90))
        lamp(base, lit, F, 0.85, 2.55)
        # stage 2
        planter(ex, -2.45, 2.75, w=1.3, d=0.5, flowers="flower_pink")
        bench(ex, -0.9, 2.85, w=1.0)
        ex.bounds(0.9, 1.4, 2.5, 3.0, G, G + 0.45, "wood_dark")
        K.resident(res, (0.75, 2.4, G), shirt="door_red", s=0.62, detail=False)

    # ============================================================== Legendary 1: Gasworks Studio Lofts (Home)
    def b_gasworks_studio(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        CX, CY = 0.0, -0.15
        RB, ZB = 2.7, 6.3                    # brick drum radius / top (taller brick mass, lead review)
        AP = RB * math.cos(math.radians(15))
        base.cyl((CX, CY, G - 0.02), RB + 0.12, 0.55, "concrete_raw", sides=12, rot=15)
        base.cyl((CX, CY, G + 0.53), RB, ZB - G - 0.53, "brick_red", sides=12, rot=15)
        # corbel table: one big dark arch per face, a light course under them, a projecting cornice ring
        for k in range(12):
            corbels(base, face(CX, CY, AP, 30 * k), -0.62, 0.62, ZB - 0.32, 1, cornice=None, course=False, rad=0.48)
        base.cyl((CX, CY, ZB - 1.38), RB + 0.05, 0.16, "brick_light", sides=12, rot=15)
        base.cyl((CX, CY, ZB - 0.32), RB + 0.28, 0.4, "brick_light", sides=12, rot=15)
        # tall round-headed windows: four warm at the front, two sky-glass at the back
        for ang, g in ((30, True), (60, True), (120, True), (150, True), (240, False), (300, False)):
            archwin(base, lit, face(CX, CY, AP, ang), 0.0, 1.35, 0.85, 2.1, bars=2 if g else 1, glow=g)
        # ----- brick entrance with a stepped corbel gable (the reference read)
        PX, PY0, PY1, PZ = 0.95, CY + 1.6, 3.3, 3.6
        base.bounds(-PX, PX, PY0, PY1, G, PZ, "brick_red")
        base.prism_y([(-PX, PZ), (PX, PZ), (0, PZ + 1.15)], PY0, PY1, "brick_red")
        for s in (-1, 1):
            beam(base, (s * (PX + 0.12), PY1 + 0.08, PZ - 0.08), (0, PY1 + 0.08, PZ + 1.27), 0.22, 0.24, "brick_light")
            for i in range(3):
                f = (i + 0.6) / 4.0
                base.box((s * PX * (1 - f), PY1 + 0.06, PZ + 1.15 * f - 0.28), (0.2, 0.16, 0.3), "brick_deep")
        base.bounds(-PX - 0.06, PX + 0.06, PY1 - 0.02, PY1 + 0.08, PZ - 0.32, PZ - 0.12, "brick_light")
        Fp = facade("front", PY1, (0, 0))
        archwin(base, lit, Fp, 0.0, G + 0.05, 0.95, 1.75, glow=False, pane="teal", bars=0)
        lit.box((0, PY1 + 0.12, G + 2.05), (0.6, 0.04, 0.22), "lit")
        base.cyl((0, PY1 - 0.02, PZ + 0.38), 0.36, 0.12, "brick_light", sides=8, R=rot_xyz(x=-90), rot=22.5)
        lit.cyl((0, PY1 + 0.02, PZ + 0.38), 0.25, 0.1, "lit", sides=8, R=rot_xyz(x=-90), rot=22.5)
        K.porch_steps(base, 0.0, PY1, G + 0.18, w=1.3, n=1, tread=0.3, mat="concrete_raw", z_ground=G)
        # ----- two-storey glass drum: sky glass, black grid, about a third of the bays warm (grouped)
        RG, Z0, ZM, ZT = 2.3, ZB + 0.1, 8.55, 10.75
        APG = RG * math.cos(math.radians(15))
        base.cyl((CX, CY, Z0), RG, ZT - Z0, "glass_sky", sides=12, rot=15)
        base.cyl((CX, CY, ZM - 0.1), RG + 0.07, 0.22, "steel_black", sides=12, rot=15)
        for k in range(12):
            a = math.radians(15 + 30 * k)
            base.box((CX + RG * math.cos(a), CY + RG * math.sin(a), (Z0 + ZT) / 2), (0.14, 0.14, ZT - Z0),
                     "steel_black", rot_xyz(z=math.degrees(a)))
        fw = 2 * RG * math.sin(math.radians(15)) - 0.2
        for ang, lo, hi in ((60, Z0 + 0.25, ZM - 0.2), (90, Z0 + 0.25, ZM - 0.2), (120, Z0 + 0.25, ZM - 0.2),
                            (270, Z0 + 0.25, ZM - 0.2), (90, ZM + 0.2, ZT - 0.2), (120, ZM + 0.2, ZT - 0.2),
                            (150, ZM + 0.2, ZT - 0.2), (330, ZM + 0.2, ZT - 0.2)):
            R, at = face(CX, CY, APG, ang)
            lit.box(at(0, 0.02, (lo + hi) / 2), (fw, 0.05, hi - lo), "lit", R)
        base.cyl((CX, CY, ZT), RG + 0.3, 0.32, "concrete_raw", sides=12, rot=15)
        for i, (x, y) in enumerate(((-1.2, 0.85), (1.25, 0.75))):
            base.bounds(x - 0.42, x + 0.42, CY + y - 0.42, CY + y + 0.42, ZT + 0.3, ZT + 0.7, "concrete_raw")
            base.ico((x, CY + y, ZT + 0.95), 0.5, ("hedge", "leaf_dark")[i], sub=1, scale_=(1, 1, 0.8),
                     under="leaf_dark")
        VX, VY = -0.6, CY - 1.0
        base.cyl((VX, VY, ZT + 0.3), 0.22, 0.9, "steel_black", sides=6)
        puff(base, (VX + 0.1, VY + 0.1, ZT + 1.75), 0.5, seed=3)
        # ----- the gasholder guide frame: 6 black steel columns (entrance clear), two girders, braced top tier,
        #       small mustard caps (accent)
        RC, ZR2, ZR3 = 3.28, ZM, 12.95
        cols = []
        for k in range(6):
            a = math.radians(60 * k)
            x, y = CX + RC * math.cos(a), CY + RC * math.sin(a)
            cols.append((x, y))
            base.box((x, y, (G + ZR3 + 0.3) / 2), (0.3, 0.3, ZR3 + 0.3 - G), "steel_black", rot_xyz(z=math.degrees(a)))
            base.cone((x, y, ZR3 + 0.3), 0.22, 0.36, "mustard", sides=4, rot=45 + math.degrees(a))
        for z, hgt in ((ZR2, 0.26), (ZR3, 0.4)):
            for k in range(6):
                (x0, y0), (x1, y1) = cols[k], cols[(k + 1) % 6]
                beam(base, (x0, y0, z), (x1, y1, z), 0.2, hgt, "steel_black")
        for k in range(6):
            (x0, y0), (x1, y1) = cols[k], cols[(k + 1) % 6]
            beam(base, (x0, y0, ZR2 + 0.1), (x1, y1, ZR3 - 0.15), 0.11, 0.11, "steel_black")
            beam(base, (x1, y1, ZR2 + 0.1), (x0, y0, ZR3 - 0.15), 0.11, 0.11, "steel_black")
        # ----- one small mustard pipe (accent) + a grey duct
        a = math.radians(-25)
        px, py = CX + (RB + 0.2) * math.cos(a), CY + (RB + 0.2) * math.sin(a)
        pipe(base, (px, py, G), (px, py, ZB + 0.9), 0.13, "mustard")
        pipe(base, (px, py, ZB + 0.9), (CX + (RG - 0.1) * math.cos(a), CY + (RG - 0.1) * math.sin(a), ZB + 0.9), 0.13,
             "mustard")
        R2, at2 = face(CX, CY, AP + 0.3, 210)
        base.box(at2(0, 0, G + 1.0), (0.75, 0.55, 1.6), "steel_grey", R2)
        # ----- stage 2: planters with flowers, bench, crate
        planter(ex, -2.55, 2.95, w=1.3, d=0.55, flowers="flower_yellow")
        planter(ex, 2.55, 2.95, w=1.3, d=0.55, flowers="flower_pink")
        bench(ex, -2.1, 2.05, w=1.0)
        ex.bounds(1.55, 2.0, 1.75, 2.2, G, G + 0.45, "porch_wood")
        K.resident(res, (0.75, 3.15, G), shirt="mustard", apron="steel_grey", s=0.62, detail=False)

    # ============================================================== Legendary 2: Concrete Library (Shop)
    def b_concrete_library(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        base.cbox(-2.6, 2.7, 1.8, 1.4, G - 0.02, G + 0.03, "lawn", 0.3)
        # podium + wide steps
        base.bounds(-3.3, 3.3, -3.4, 2.0, G, 0.85, "concrete_dark")
        for i in range(2):
            base.bounds(-1.4, 1.4, 2.0, 2.0 + 0.35 * (i + 1), G, 0.85 - 0.22 * (i + 1), "concrete_raw")
        # level 1: recessed glass hall (warm) behind concrete fins
        base.bounds(-1.6, 1.6, -2.0, 0.6, 0.85, 4.1, "concrete_raw")
        F1 = facade("front", 0.6, (0, 0))
        R1, at1 = F1
        lit.box(at1(0, 0.03, 2.45), (3.0, 0.06, 2.6), "lit", R1)
        for u in (-1.5, -0.5, 0.5, 1.5):
            base.box(at1(u, 0.17, 2.45), (0.22, 0.34, 3.1), "concrete_raw", R1)
        # sculptural V piloti carrying the cantilevers (raw concrete, raking)
        for s_ in (-1, 1):
            beam(base, (s_ * 0.35, 1.5, 0.85), (s_ * 2.55, 2.25, 7.45), 0.42, 0.42, "concrete_raw")
        base.box(at1(0, 0.1, 1.45), (1.0, 0.06, 1.2), "steel_black", R1)              # entrance doors
        # level 2: cantilever, deep window band with vertical fins, hanging planter trough
        base.bounds(-2.9, 2.9, -2.9, 1.9, 4.1, 7.4, "concrete_raw")
        base.bounds(-2.95, 2.95, -2.95, 1.95, 4.1, 4.4, "concrete_dark")
        F2 = facade("front", 1.9, (0, 0))
        R2, at2 = F2
        base.box(at2(0, 0.01, 5.85), (5.4, 0.04, 1.6), "steel_black", R2)
        for i, u in enumerate((-2.25, -1.35, -0.45, 0.45, 1.35, 2.25)):
            if i in (1, 2, 4):
                lit.box(at2(u, 0.04, 5.85), (0.7, 0.05, 1.45), "lit", R2)
            else:
                base.box(at2(u, 0.04, 5.85), (0.7, 0.05, 1.45), "glass_sky", R2)
        for u in (-2.7, -1.8, -0.9, 0.0, 0.9, 1.8, 2.7):
            base.box(at2(u, 0.2, 5.85), (0.18, 0.4, 1.9), "concrete_raw", R2)
        base.box(at2(0, 0.35, 4.55), (5.6, 0.5, 0.4), "concrete_dark", R2)              # trough
        for i, u in enumerate((-2.35, -1.4, -0.45, 0.45, 1.4, 2.35)):
            base.ico(at2(u, 0.4, 4.55 - 0.12 * (i % 2)), 0.45, ("hedge", "leaf_dark")[i % 2], sub=1,
                     scale_=(1.25, 0.8, 1.05), under="leaf_dark")
        # level 3: widest, three deep square windows + a big oculus
        base.bounds(-3.45, 3.45, -3.45, 2.55, 7.4, 10.5, "concrete_raw")
        base.bounds(-3.5, 3.5, -3.5, 2.6, 10.5, 10.8, "concrete_dark")
        F3 = facade("front", 2.55, (0, 0))
        R3, at3 = F3
        for u, g in ((-0.7, True), (0.75, False), (2.2, True)):
            base.box(at3(u, 0.2, 8.95), (1.25, 0.4, 1.65), "concrete_dark", R3)
            if g:
                lit.box(at3(u, 0.41, 8.95), (0.95, 0.04, 1.35), "lit", R3)
            else:
                base.box(at3(u, 0.41, 8.95), (0.95, 0.04, 1.35), "glass_sky", R3)
            base.box(at3(u, 0.44, 8.95), (0.07, 0.05, 1.35), "steel_black", R3)
        base.cyl(at3(-2.3, -0.02, 8.95), 0.95, 0.3, "concrete_dark", sides=10, R=R3 @ rot_xyz(x=-90))
        lit.cyl(at3(-2.3, 0.2, 8.95), 0.7, 0.12, "lit", sides=10, R=R3 @ rot_xyz(x=-90))
        # side windows (level 3 + level 2) on the right
        Fr = facade("right", 3.45, (0, -0.45))
        gridwin(base, lit, Fr, 0.0, 8.95, 2.4, 1.3, cols=3, rows=1, lintel=None, sill=None)
        Fl = facade("left", 3.45, (0, -0.45))
        gridwin(base, lit, Fl, 0.0, 8.95, 2.4, 1.3, cols=3, rows=1, glow=False, lintel=None, sill=None)
        # the slab tower (lift / stair) with a warm vertical slot
        base.bounds(2.65, 3.55, -3.55, -1.3, G, 13.7, "concrete_raw")
        base.bounds(2.6, 3.6, -3.6, -1.25, 13.7, 13.95, "concrete_dark")
        lit.bounds(3.54, 3.6, -2.75, -2.1, 1.0, 12.8, "lit")
        # round stair drum, back left
        base.cyl((-2.5, -2.6, G), 0.85, 12.2, "concrete_dark", sides=10)
        base.cyl((-2.5, -2.6, 12.4), 0.95, 0.25, "concrete_raw", sides=10)
        for z in (5.5, 8.5, 11.2):
            lit.box((-3.38, -2.6, z), (0.06, 0.3, 0.9), "lit")
        # roof garden: hedges + a small tree
        for x, y in ((-1.6, 1.6), (0.2, 1.7), (1.8, 1.6)):
            base.bounds(x - 0.6, x + 0.6, y - 0.35, y + 0.35, 10.8, 11.15, "concrete_dark")
            base.ico((x, y, 11.25), 0.45, "hedge", sub=1, scale_=(1.4, 0.8, 0.7), under="leaf_dark")
        tree(base, 0.4, -1.2, z=10.8, h=2.4, r=0.85)
        # A16 (M10): the back was a blank grey slab: window bands with fins on levels 3 and 2 (unlit glass, so the
        # stage1_lights bounds stay the same), a teal service door on the podium (the set's door accent)
        Fb3 = facade("back", 3.45, (0, 0))
        Rb3, atb3 = Fb3
        base.box(atb3(-0.4, 0.01, 8.95), (4.4, 0.04, 1.5), "steel_black", Rb3)
        for u in (-2.0, -0.9, 0.2, 1.3):
            base.box(atb3(u, 0.04, 8.95), (0.85, 0.05, 1.35), "glass_sky", Rb3)
        for u in (-2.55, -1.45, -0.35, 0.75, 1.85):
            base.box(atb3(u, 0.08, 8.95), (0.2, 0.14, 1.75), "concrete_dark", Rb3)
        Fb2 = facade("back", 2.9, (0, 0))
        Rb2, atb2 = Fb2
        base.box(atb2(-0.1, 0.01, 5.85), (3.3, 0.04, 1.3), "steel_black", Rb2)
        for u in (-1.2, -0.1, 1.0):
            base.box(atb2(u, 0.04, 5.85), (0.85, 0.05, 1.15), "glass_sky", Rb2)
        for u in (-1.75, -0.65, 0.45, 1.55):
            base.box(atb2(u, 0.08, 5.85), (0.2, 0.14, 1.55), "concrete_dark", Rb2)
        Fb1 = facade("back", 2.0, (0, 0))
        door(base, lit, Fb1, 0.2, 0.85, w=1.0, h=1.9, glow=False)
        # stage 2: planters on the podium + benches + book cart
        planter(ex, -2.6, 1.55, z=0.85, w=1.1, d=0.5, flowers="flower_yellow")
        planter(ex, 2.4, 1.55, z=0.85, w=1.1, d=0.5, flowers="flower_pink")
        bench(ex, 2.2, 2.95, w=1.1)
        ex.bounds(-1.85, -1.25, 2.6, 2.95, G, G + 0.6, "teal")
        for i, m in enumerate(("door_red", "mustard", "door_navy")):
            ex.box((-1.75 + 0.18 * i, 2.77, G + 0.75), (0.12, 0.25, 0.3), m)
        K.resident(res, (0.6, 2.75, G), shirt="door_navy", s=0.62, detail=False)

    # ============================================================== Mythic 1: Smokestack Foundry (Shop)
    def b_smokestack_foundry(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        X0, X1, Y0, Y1, WT = -3.2, 3.2, -2.4, 1.8, 6.6
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G, G + 0.55, "concrete_raw")
        base.bounds(X0, X1, Y0, Y1, G + 0.55, WT, "brick_red")
        base.bounds(X0 - 0.05, X1 + 0.05, Y0 - 0.05, Y1 + 0.05, 3.75, 3.92, "brick_deep")
        F = facade("front", Y1, (0, 0))
        corbels(base, F, -2.95, 2.95, WT - 0.15, 6)
        base.bounds(X0 - 0.12, X1 + 0.12, Y0 - 0.12, Y1 + 0.12, WT + 0.1, WT + 0.4, "brick_light")
        Fr = facade("right", X1, (0, (Y0 + Y1) / 2))
        corbels(base, Fr, -1.9, 1.9, WT - 0.15, 4, cornice=None)
        Fl = facade("left", -X0, (0, (Y0 + Y1) / 2))
        corbels(base, Fl, -1.9, 1.9, WT - 0.15, 4, cornice=None)
        # two big arched foundry doors glowing warm, teal side door, upper steel windows
        for u in (-1.55, 1.55):
            archwin(base, lit, F, u, G + 0.55, 1.6, 1.75, bars=1)
        door(base, lit, F, 0.0, G + 0.55, w=0.8, h=1.8)
        for u, g in ((-2.25, False), (-0.75, True), (0.75, True), (2.25, False)):
            gridwin(base, lit, F, u, 5.15, 0.95, 1.35, cols=2, rows=2, glow=g, lintel=None)
        archwin(base, lit, Fr, -0.6, G + 0.9, 1.1, 2.0, bars=1)
        archwin(base, lit, Fl, 0.6, G + 0.9, 1.1, 2.0, bars=1, glow=False)
        gridwin(base, lit, Fr, 0.0, 5.15, 1.6, 1.3, cols=3, rows=2, glow=False, lintel=None)
        # glass box set onto the old brick: sky glass, black grid, warm bays, thin concrete roof
        GX0, GX1, GY0, GY1, GZ0, GZ1 = -1.8, 1.8, -1.35, 1.3, WT + 0.4, 9.7
        base.bounds(GX0, GX1, GY0, GY1, GZ0, GZ1, "glass_sky")
        Fg = facade("front", GY1, (0, 0))
        Rg, atg = Fg
        for u in (-1.8, -0.9, 0.0, 0.9, 1.8):
            base.box(atg(u, 0.04, (GZ0 + GZ1) / 2), (0.12, 0.1, GZ1 - GZ0), "steel_black", Rg)
        base.box(atg(0, 0.04, GZ0 + 1.45), (GX1 - GX0, 0.1, 0.1), "steel_black", Rg)
        for u in (-0.45, 0.45):
            lit.box(atg(u, 0.02, GZ0 + 1.45), (0.78, 0.05, 2.5), "lit", Rg)
        Fgr = facade("right", GX1, (0, (GY0 + GY1) / 2))
        Rr, atr = Fgr
        for u in (-0.65, 0.65):
            base.box(atr(u, 0.04, (GZ0 + GZ1) / 2), (0.1, 0.1, GZ1 - GZ0), "steel_black", Rr)
        lit.box(atr(0.0, 0.02, GZ0 + 1.45), (1.1, 0.05, 2.5), "lit", Rr)
        base.bounds(GX0 - 0.3, GX1 + 0.3, GY0 - 0.3, GY1 + 0.3, GZ1, GZ1 + 0.28, "concrete_raw")
        base.bounds(GX0 - 0.15, GX1 + 0.15, GY0 - 0.15, GY1 + 0.15, WT + 0.4, GZ0 + 0.12, "steel_black")
        for x, y in ((-2.65, 1.35), (2.65, 1.35)):
            planter(base, x, y, z=WT + 0.4, w=0.7, d=0.6)
        # twin round brick chimneys at the back corners, soft steam
        for i, sx in enumerate((-1, 1)):
            cx, cy = sx * 2.55, -2.05
            base.bounds(cx - 0.8, cx + 0.8, cy - 0.8, cy + 0.8, G, G + 1.3, "concrete_raw")
            top = chimney(base, cx, cy, G + 1.3, 16.55, 0.72, 0.5,
                          bands=((WT + 0.6, None), (11.0, None), (15.3, "brick_light")))
            puff(base, (cx + 0.1, cy + 0.2, top + 0.5), 0.55, seed=10 + i)
            puff(base, (cx + 0.45, cy + 0.3, top + 1.15), 0.4, seed=20 + i)
        # small mustard accent: a pipe bridge between the chimneys at roof height
        pipe(base, (-2.0, -2.2, WT + 1.5), (2.0, -2.2, WT + 1.5), 0.14, "mustard")
        lamp(base, lit, F, -0.75, 3.0)
        lamp(base, lit, F, 0.75, 3.0)
        # stage 2
        planter(ex, -2.55, 2.85, w=1.3, d=0.5, flowers="flower_yellow")
        planter(ex, 2.55, 2.85, w=1.3, d=0.5, flowers="flower_pink")
        ex.bounds(-0.75, -0.25, 2.3, 2.8, G, G + 0.45, "wood_dark")
        ex.bounds(-0.65, -0.35, 2.4, 2.7, G + 0.45, G + 0.75, "copper")
        bench(ex, 1.1, 2.9, w=1.0)
        K.resident(res, (0.45, 2.45, G), shirt="steel_grey", apron="brick_deep", s=0.62, detail=False)

    # ============================================================== Mythic 2: Crane Yard Park (Green)
    def b_crane_yard(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        X0, X1, Y0, Y1, WT = -2.9, 2.9, -3.4, -1.2, 4.9
        base.bounds(X0, X1, Y0, Y1, G, WT, "brick_red")
        F = facade("front", Y1, (0, 0))
        corbels(base, F, -2.65, 2.65, WT - 0.15, 5)
        K.gable_roof(base, 0, (Y0 + Y1) / 2, X1 - X0, Y1 - Y0, WT + 0.1, 1.0, axis="x", over=0.25, ext=0.15, t=0.16,
                     roof="roof_charcoal", fill="brick_red", trim="steel_black", soffit="steel_black")
        archwin(base, lit, F, -1.75, G + 0.2, 1.3, 1.9, bars=1)
        archwin(base, lit, F, 0.0, G + 0.2, 1.3, 1.9, bars=1, glow=False)
        archwin(base, lit, F, 1.75, G + 0.2, 1.3, 1.9, bars=1)
        # park: paved paths, trees, beds, benches
        base.bounds(-0.65, 0.65, Y1, 3.6, G - 0.02, G + 0.04, "plaza")
        base.bounds(-3.5, 3.5, 0.6, 1.5, G - 0.02, G + 0.04, "plaza")
        tree(base, -2.35, 2.55, h=2.9, r=0.95)
        tree(base, 2.4, -0.25, h=2.6, r=0.85, mat="leaf_dark")
        K.flower_bed(base, 1.2, 3.2, 2.2, 3.1, ("flower_pink", "flower_yellow", "flower_lilac"), n=3, edge="concrete_dark")
        # the gantry crane: two trussed A-frame legs, box girder, mustard cab + trolley (accents), hanging planter
        GY, GZ = -0.75, 15.2
        for sx in (-1, 1):
            x = sx * 3.2
            base.bounds(x - 0.35, x + 0.35, -3.45, -2.75, G, G + 0.4, "concrete_dark")
            base.bounds(x - 0.35, x + 0.35, 1.25, 1.95, G, G + 0.4, "concrete_dark")
            beam(base, (x, -3.1, G + 0.4), (x, GY - 0.35, GZ), 0.32, 0.32, "steel_black")
            beam(base, (x, 1.6, G + 0.4), (x, GY + 0.35, GZ), 0.32, 0.32, "steel_black")
            for z in (5.4, 10.4):
                f = (z - G) / (GZ - G)
                ya, yb = -3.1 + (GY - 0.35 + 3.1) * f, 1.6 + (GY + 0.35 - 1.6) * f
                beam(base, (x, ya, z), (x, yb, z), 0.16, 0.16, "steel_black")
            for za, zb in ((G + 0.5, 5.4), (5.4, 10.4)):
                fa, fb = (za - G) / (GZ - G), (zb - G) / (GZ - G)
                beam(base, (x, -3.1 + (GY - 0.35 + 3.1) * fa, za), (x, 1.6 + (GY + 0.35 - 1.6) * fb, zb), 0.12, 0.12,
                     "steel_black")
        base.bounds(-3.55, 3.55, GY - 0.45, GY + 0.45, GZ, GZ + 1.1, "steel_black")
        Fg = facade("front", GY + 0.45, (0, 0))
        Rg, atg = Fg
        for i in range(6):                                                # lattice web on the girder face
            u0, u1 = -3.3 + 1.1 * i, -3.3 + 1.1 * (i + 1)
            za, zb = (GZ + 0.12, GZ + 0.98) if i % 2 == 0 else (GZ + 0.98, GZ + 0.12)
            beam(base, atg(u0, 0.03, za), atg(u1, 0.03, zb), 0.08, 0.08, "steel_grey")
        # trolley + cab (mustard, small), lit cab window, beacon
        base.bounds(0.4, 1.4, GY - 0.55, GY + 0.55, GZ + 1.1, GZ + 1.6, "mustard")
        base.bounds(-2.9, -1.9, GY - 0.6, GY + 0.6, GZ - 1.3, GZ, "mustard")
        lit.bounds(-2.8, -2.0, GY + 0.58, GY + 0.62, GZ - 1.0, GZ - 0.35, "lit")
        base.bounds(-3.0, -1.8, GY - 0.7, GY + 0.7, GZ - 1.42, GZ - 1.3, "steel_black")
        base.cyl((0.9, GY, GZ + 1.6), 0.12, 0.35, "steel_black", sides=6)
        lit.ico((0.9, GY, GZ + 2.1), 0.2, "lit", sub=1)
        # cables down to a hook block holding a hanging garden basket
        HZ = 9.2
        for dx in (-0.15, 0.15):
            base.box((0.9 + dx, GY, (HZ + GZ) / 2), (0.04, 0.04, GZ - HZ), "steel_black")
        base.bounds(0.6, 1.2, GY - 0.25, GY + 0.25, HZ - 0.45, HZ, "mustard")
        for s in (-1, 1):
            beam(base, (0.9, GY, HZ - 0.45), (0.9 + s * 0.8, GY, HZ - 1.6), 0.04, 0.04, "steel_black")
        base.cyl((0.9, GY, HZ - 2.15), 0.85, 0.55, "porch_wood", sides=8, r2=0.95)
        base.ico((0.9, GY, HZ - 1.45), 0.85, "hedge", sub=1, scale_=(1.1, 1.1, 0.6), under="leaf_dark")
        base.ico((1.25, GY + 0.45, HZ - 1.25), 0.15, "flower_pink", sub=1)
        base.ico((0.5, GY + 0.5, HZ - 1.3), 0.15, "flower_yellow", sub=1)
        # stage 2: benches, lamp posts, kids' cart
        bench(ex, -1.6, 1.85, w=1.1)
        bench(ex, 1.65, 1.85, w=1.1)
        K.post_lantern(ex, lit, -0.95, 3.0, G, h=1.6, mat="steel_black")
        K.post_lantern(ex, lit, 0.95, 3.0, G, h=1.6, mat="steel_black")
        K.resident(res, (-0.2, 2.35, G), shirt="hedge", hat="mustard", s=0.62, detail=False)

    # ============================================================== Celestial: Monolith Powerhouse (Home)
    def b_monolith_powerhouse(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="plaza")
        P = 0.95
        base.bounds(-3.5, 3.5, -3.45, 2.4, G, P, "concrete_raw")
        for i in range(3):
            base.bounds(-1.6, 1.6, 2.4, 2.4 + 0.33 * (i + 1), G, P - 0.19 * (i + 1), "concrete_raw")
        # the brick hall
        X0, X1, Y0, Y1, WT = -2.45, 2.45, -2.1, 1.7, 11.0
        base.bounds(X0, X1, Y0, Y1, P, WT, "brick_red")
        for z in (3.9, 7.4):
            base.bounds(X0 - 0.05, X1 + 0.05, Y0 - 0.05, Y1 + 0.05, z, z + 0.18, "brick_deep")
        F = facade("front", Y1, (0, 0))
        corbels(base, F, -2.15, 2.15, WT - 0.2, 4)
        Fb = facade("back", -Y0, (0, 0))
        corbels(base, Fb, -2.15, 2.15, WT - 0.2, 4, course=False)
        Fl = facade("left", -X0, (0, (Y0 + Y1) / 2))
        Fr = facade("right", X1, (0, (Y0 + Y1) / 2))
        for Fs in (Fl, Fr):
            corbels(base, Fs, -1.6, 1.6, WT - 0.2, 3, course=False)
        base.bounds(X0 - 0.15, X1 + 0.15, Y0 - 0.15, Y1 + 0.15, WT + 0.06, WT + 0.4, "concrete_raw")
        # three giant arched windows (warm), concrete portal with a teal door
        for u in (-1.45, 1.45):
            archwin(base, lit, F, u, 4.3, 1.15, 4.1, bars=2)
        archwin(base, lit, F, 0.0, 4.3, 1.15, 4.6, bars=2)
        R, at = F
        base.box(at(0, 0.25, 2.55), (2.4, 0.5, 0.45), "concrete_raw", R)
        for u in (-1.05, 1.05):
            base.box(at(u, 0.25, 1.65), (0.3, 0.5, 1.4), "concrete_raw", R)
        base.box(at(0, 0.05, 1.6), (1.0, 0.08, 1.3), "teal", R)
        lit.box(at(0, 0.05, 2.05), (1.4, 0.04, 0.0 + 0.2), "lit", R)
        for Fs, g in ((Fl, True), (Fr, False)):
            for u in (-0.9, 0.9):
                archwin(base, lit, Fs, u, 2.0, 0.85, 5.6, bars=2, glow=g if u < 0 else not g)
        archwin(base, lit, Fb, 0.0, 2.0, 0.85, 5.6, bars=2, glow=False)
        # four concrete pylons at the corners carrying four tall round brick chimneys with soft steam
        tops = []
        for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
            cx, cy = sx * 2.8, -0.2 + sy * 2.15
            base.bounds(cx - 0.5, cx + 0.5, cy - 0.5, cy + 0.5, P, 8.2, "concrete_raw")      # slim pylon
            base.bounds(cx - 0.58, cx + 0.58, cy - 0.58, cy + 0.58, 8.2, 8.5, "concrete_dark")
            top = chimney(base, cx, cy, 8.5, 22.4, 0.55, 0.42,
                          bands=((WT + 0.1, "concrete_raw"), (16.5, None), (20.9, "concrete_raw")))
            tops.append(top)
            puff(base, (cx + 0.1, cy + 0.15, top + 0.55), 0.55, seed=30 + i)
        # the glowing glass crown: two stepped glass tiers, almost all warm, black grid, concrete caps, spire
        C1X, C1Y, C1Z0, C1Z1 = 1.8, 1.35, WT + 0.4, 14.6
        cyc = -0.2
        base.bounds(-C1X, C1X, cyc - C1Y, cyc + C1Y, C1Z0, C1Z1, "glass_sky")
        lit.bounds(-C1X + 0.05, C1X + 0.04, cyc - C1Y + 0.05, cyc + C1Y + 0.04, C1Z0 + 0.3, C1Z1 - 0.25, "lit")
        Fc = facade("front", cyc + C1Y + 0.04, (0, 0))
        Rc, atc = Fc
        for u in (-1.8, -0.9, 0.0, 0.9, 1.8):
            base.box(atc(u, 0.03, (C1Z0 + C1Z1) / 2), (0.12, 0.08, C1Z1 - C1Z0), "steel_black", Rc)
        base.box(atc(0, 0.03, (C1Z0 + C1Z1) / 2), (2 * C1X, 0.08, 0.1), "steel_black", Rc)
        for Fs in (facade("right", C1X + 0.04, (0, cyc)), facade("left", C1X + 0.04, (0, cyc))):
            Rs, ats = Fs
            for u in (-0.65, 0.65):
                base.box(ats(u, 0.03, (C1Z0 + C1Z1) / 2), (0.1, 0.08, C1Z1 - C1Z0), "steel_black", Rs)
        base.bounds(-C1X - 0.25, C1X + 0.25, cyc - C1Y - 0.25, cyc + C1Y + 0.25, C1Z1, C1Z1 + 0.3, "concrete_raw")
        C2X, C2Y, C2Z1 = 1.1, 0.8, 17.4
        lit.bounds(-C2X, C2X, cyc - C2Y, cyc + C2Y, C1Z1 + 0.3, C2Z1, "lit")
        for sx in (-1, 1):
            for sy in (-1, 1):
                base.bounds(sx * C2X - 0.09, sx * C2X + 0.09, cyc + sy * C2Y - 0.09, cyc + sy * C2Y + 0.09,
                            C1Z1 + 0.3, C2Z1, "steel_black")
        for u in (-0.37, 0.37):
            base.bounds(u - 0.05, u + 0.05, cyc + C2Y, cyc + C2Y + 0.05, C1Z1 + 0.3, C2Z1, "steel_black")
        base.bounds(-C2X - 0.2, C2X + 0.2, cyc - C2Y - 0.2, cyc + C2Y + 0.2, C2Z1, C2Z1 + 0.28, "concrete_raw")
        base.cone((0, cyc, C2Z1 + 0.28), 0.75, 1.3, "steel_black", sides=4, rot=45)
        lit.ico((0, cyc, C2Z1 + 1.85), 0.3, "lit", sub=1)
        base.cyl((0, cyc, C2Z1 + 1.5), 0.04, 1.2, "mustard", sides=4)
        # mustard pipes (accent) down the right pylon, planters + trees softening the podium
        pipe(base, (X1 + 0.1, 0.9, P), (X1 + 0.1, 0.9, 6.0), 0.13, "mustard")
        for x in (-2.75, 2.75):
            planter(base, x, 2.0, z=P, w=1.2, d=0.55, flowers="flower_yellow" if x < 0 else "flower_pink")
        tree(base, -3.0, 3.05, h=2.5, r=0.75)
        tree(base, 3.0, 3.05, h=2.3, r=0.7, mat="leaf_dark")
        # stage 2: benches, lamp posts
        bench(ex, -2.0, 3.15, w=1.0)
        bench(ex, 2.0, 3.15, w=1.0)
        K.post_lantern(ex, lit, -1.85, 2.15, P, h=1.5, mat="steel_black")
        K.post_lantern(ex, lit, 1.85, 2.15, P, h=1.5, mat="steel_black")
        K.resident(res, (0.6, 2.65, G + 0.2), shirt="mustard", s=0.62, detail=False)

    _FNS = {
        "in_brick_workshop": b_brick_workshop, "in_loading_dock": b_loading_dock,
        "in_sawtooth_factory": b_sawtooth_factory, "in_water_tower_lofts": b_water_tower_lofts,
        "in_boiler_house": b_boiler_house, "in_gasworks_studio": b_gasworks_studio,
        "in_concrete_library": b_concrete_library, "in_smokestack_foundry": b_smokestack_foundry,
        "in_crane_yard": b_crane_yard, "in_monolith_powerhouse": b_monolith_powerhouse,
    }

    def _amber(fn):
        """build, then recolour every stage1_lights face to the deeper amber `lit_warm` (one emissive colour)"""
        def run(S):
            fn(S)
            warm = K.PIDX["lit_warm"]
            for bld, meta in S.parts:
                if meta["group"] == "stage1_lights":
                    for f in bld.bm.faces:
                        f.material_index = warm
        return run

    BUILD_FN = {k: _amber(v) for k, v in _FNS.items()}

    # -------------------------------------------------------------- build / stats
    def build():
        return K.build_buildings("hac_industrial", BUILDINGS, BUILD_FN, palette_path=K.PALETTE_PATH)

    def stats(info):
        st, ok = K.building_stats(info, BUILDINGS, tag="industrial")
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            ok = ok and lo <= h <= hi
            print("[industrial] %-24s %-9s tris %4d/%4d height %5.2f band %.1f-%.1f %s" % (
                bid, rar, st[bid]["tris"], st[bid]["budget"], h, lo, hi, "in band" if lo <= h <= hi else "OUT OF BAND"))
        return st, ok

    # -------------------------------------------------------------- reference building (suburban, read-only OBJ)
    def import_reference(bid="sb_foursquare"):
        """imports art/export/suburban_v1/rare/obj/<bid>.obj back into Blender axes (importer rotation baked into the
        mesh), re-uses this file's palette materials (suburban columns 0..38 are identical), collection <bid>"""
        if bid in bpy.data.collections:
            return
        mats = {m.name: m for m in bpy.data.materials}
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=os.path.join(SUBURBAN_RARE, bid + ".obj"), forward_axis="NEGATIVE_Z",
                              up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new(bid)
        bpy.context.scene.collection.children.link(coll)
        for ob in new:
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
            for slot in ob.material_slots:
                nm = slot.material.name.split(".")[0] if slot.material else ""
                if nm in mats:
                    slot.material = mats[nm]
            ob.data.transform(ob.matrix_basis)
            ob.matrix_basis = Matrix.Identity(4)
            ob["hac_group"] = "Base" if "_Base" in ob.name else "x"
            ob["hac_rest_loc"] = list(ob.location)

    # -------------------------------------------------------------- renders
    ELEV, RZ = 28.0, 32.0

    def stitch(paths, dst):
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
        out = bpy.data.images.new("stitch", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = dst
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return dst

    def lineup(path, include=None, silhouette=False, res=(5600, 2100), spacing=9.6):
        """all ten + sb_foursquare (scale reference) at the far right"""
        import_reference()
        entries = [(b[0], "%s\n%s" % (b[1], b[3])) for b in BUILDINGS] + [("sb_foursquare", "Foursquare\n(suburban ref)")]
        n = len(entries)
        if silhouette:
            sc = bpy.data.scenes.new("render_sil")
            engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
            sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
            sc.render.resolution_x, sc.render.resolution_y = res
            sc.render.resolution_percentage = 100
            sc.render.image_settings.file_format = "PNG"
            sc.render.image_settings.color_mode = "RGB"
            sc.view_settings.view_transform = "Standard"
            w = bpy.data.worlds.new("sil_world")
            w.use_nodes = True
            w.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
            sc.world = w
            sc.view_layers[0].material_override = K.flat_material("hac_sil", (0.08, 0.1, 0.14), emit=True)
        else:
            sc = K.new_render_scene("render_lineup", res)
        xs = [i * spacing for i in range(n)]
        for i, (bid, text) in enumerate(entries):
            x = xs[n - 1 - i]
            if not silhouette:
                K.tile(sc, x, 0, RZ)
            K.place_copy(sc, bid, x, 0, RZ, include)
            if not silhouette:
                K.label(sc, text, x, 8.4, ELEV, 0.72, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 11.0, ELEV, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def plot_view(path, res=(2000, 1400)):
        """the ten on a 5 x 2 block of 8-stud cells at the game camera (high 3/4 perspective)"""
        sc = K.new_render_scene("render_plot", res)
        for i, bid in enumerate(IDS):
            cxi, cyi = i % 5, i // 5
            x, y = (2 - cxi) * 8.0, (0.5 - cyi) * 8.0
            K.tile(sc, x, y, 0)
            K.place_copy(sc, bid, x, y, 0)
        K.persp_camera(sc, (0, 0, 5.0), 70.0, 45.0, -20.0, lens=40)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def closeups(bids, path, res=(900, 1100)):
        tmp = []
        for bid in bids:
            sc = K.new_render_scene("render_close", res)
            K.tile(sc, 0, 0, 0)
            K.place_copy(sc, bid, 0, 0, 0)
            h = LAST_STATS.get(bid, {}).get("height", 10.0)
            K.persp_camera(sc, (0, 0, h * 0.45), 10.0 + h * 1.35, 26.0, -32.0, lens=50)
            p = os.path.splitext(path)[0] + "_tmp_%s.png" % bid
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tmp.append(p)
        return stitch(tmp, path)

    def downscale(src, dst, width):
        img = bpy.data.images.load(src, check_existing=False)
        w, h = img.size
        img.scale(width, max(1, int(round(h * width / w))))
        img.filepath_raw = dst
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    def renders(tag):
        p = os.path.join(EVID, "art_industrial_%s.png" % tag)
        lineup(p)
        K.greyscale_copy(p, os.path.join(EVID, "art_industrial_%s_grey.png" % tag))
        downscale(p, os.path.join(EVID, "art_industrial_%s_800.png" % tag), 800)
        lineup(os.path.join(EVID, "art_industrial_%s_silhouette.png" % tag), silhouette=True)
        lineup(os.path.join(EVID, "art_industrial_%s_0stars.png" % tag), include={"Base"})
        plot_view(os.path.join(EVID, "art_industrial_%s_plotview.png" % tag))
        return p

    LAST_STATS = {}

    def main(mode, arg=None):
        sc, info = build()
        st, ok = stats(info)
        LAST_STATS.update(st)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "ok", "inBand")}
                                      for b in st}}
        if mode == "stats":
            return result
        if mode == "lineup":
            result["renders"] = renders(arg or "lineup")
            return result
        if mode == "close":
            ids = arg.split(",") if arg else IDS
            result["close"] = closeups(ids, os.path.join(EVID, "art_industrial_close_%s.png"
                                                         % ("all" if not arg else "_".join(i[3:9] for i in ids))))
            return result
        assert ok, "a building is over budget / envelope / out of band"
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, "art/blender/hac_industrial_v1.py")
        convert()
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        result["renders"] = renders("lineup_final")
        closeups(IDS[:5], os.path.join(EVID, "art_industrial_close_a.png"))
        closeups(IDS[5:], os.path.join(EVID, "art_industrial_close_b.png"))
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
SIG_NOTE = ("themed signature (industrial_mythic / industrial_celestial, worker 21): NO Anim parts on purpose "
            "(docs/FREEBUILD_PASS.md section 4); the effect is parametric on the whole model.")


def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked) then the industrial manifest +
    studio/IndustrialManifest.luau"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="industrial")
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = "industrial"
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/industrial_v1/rbxmesh/*.mesh + art/export/industrial_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/industrial_v1/ (one flat folder)")
    m["order"] = IDS
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = "industrial"
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
        if b.get("signature"):
            b["signatureNote"] = SIG_NOTE
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_industrial_v1.py (mode all) from art/export/industrial_v1/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh listed in the manifest (kit check: faces, 36-byte vertices, positive volume, UV columns ==
    colours, budget, parts) + industrial extras: envelope, height band, 4 parts, lights amber-only, Luau in sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and set(m["buildings"]) == set(IDS), "manifest ids"
    rbx = os.path.join(EXPORT, "rbxmesh")
    listed = {o["mesh"] for b in m["buildings"].values() for o in b["objects"].values()}
    on_disk = {f for f in os.listdir(rbx) if f.endswith(".mesh")}
    assert listed == on_disk, ("stray / missing .mesh files", listed ^ on_disk)
    for bid, name, fam, rar, sig, hmax in BUILDINGS:
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig and b["name"] == name, bid
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        blo, bhi = BANDS[rar]
        assert blo <= hi[1] <= bhi + 1e-3, (bid, "height band", hi[1])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert {o["group"] for o in b["objects"].values()} == set(K.GROUP_ORDER[:4]) and b["parts"] == 4, bid
        for o in b["objects"].values():
            if o["group"] == "stage1_lights":
                assert o["colours"] == ["lit_warm"], (bid, o["colours"])
        print("  %-24s %-9s tris %4d/%4d height %5.2f / %4.1f  band %s" % (bid, rar, b["tris"], b["budget"], hi[1],
                                                                           hmax, BANDS[rar]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/IndustrialManifest.luau out of sync with manifest.json"
    print("[industrial] check OK: %d meshes, manifest + Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "all", _argv[1] if len(_argv) > 1 else None)
        print("[industrial] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
