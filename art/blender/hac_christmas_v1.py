"""Hatch a City - Christmas Egg v1 (asset study, worker A24, M10): 8 xm_* winter-village buildings.
Contract: docs/M10_CONTRACT.md. Notes + pool table: docs/m10/A24_christmas_buildings.md. NOT wired into the game:
no Buildings.luau / Eggs.luau rows exist for these ids yet (another worker adds them later).

  xm_cocoa_stand         Cocoa Stand         Shop   Common     red stall, striped awning, giant cocoa mug on the ridge
  xm_gingerbread_bakery  Gingerbread Bakery  Shop   Common     ginger walls, icing drips, gumdrops, candy-cane door posts
  xm_tree_lot            Tree Lot            Green  Common     little booth, rows of snowy pines, lit fence string
  xm_skate_hut           Skating Hut         Green  Common     oval ice rink with boards, hexagonal warming hut, lamp string
  xm_toy_workshop        Toy Workshop        Shop   Rare       two-storey red workshop, round gable window, toy blocks,
                                                               spinning-top finial
  xm_post_office         Parcel Post Office  Shop   Rare       blue post office, columned porch, bell cupola, parcel pile,
                                                               letter pillar
  xm_clock_tower         Wreath Clock Tower  Green  Rare       cream tower, wreathed clock, open belfry + bell, light strings
                                                               fanning out to four lamp posts
  xm_grand_lodge         Evergreen Lodge     Home   Legendary  tall A-frame lodge with a glass gable, big wreath, balcony,
                                                               stone chimney and a tall star-topped pine

Same pipeline as the Victorian set (art/blender/hac_victorian_v1.py, itself the Seaside pipeline): the SHARED kit
art/blender/hac_suburban_kit.py is imported READ-ONLY and only re-pointed at runtime (never edited): the 39 suburban
palette columns are kept, christmas columns are appended, written as art/export/christmas_v1/hac_christmas_palette.png;
mesh prefix rbxasset://HAC/christmas_v1/. Front = Blender +Y (Roblox -Z), origin bottom centre, footprint <= 7.4,
1 unit = 1 stud. Four objects per building (Base, stage1_lights, stage2_extras, stage3_resident), no Anim parts.

Material slots (Blender materials = palette colour names, one per OBJ `usemtl`; the importer makes ONE part per OBJECT):
  walls   xm_red / xm_ginger / xm_blue / xm_cream / xm_log (per building)
  roof    xm_roof_green / xm_roof_choc / xm_roof_red
  snow    xm_snow  (roof / chimney / cap snow ONLY; ALWAYS ON in this set, built into Base)
  windows glass_dark (Base) + lit -> lit_warm (stage1_lights, emissive) - the kit / Victorian names, unchanged
  door    door_red / door_navy / door_green (door_green appended here, kit door_* naming)
  trim    trim_white (kit name)
  string  xm_string (the wire, Base), bulb caps xm_red / xm_green / xm_gold / xm_blue (Base), bulbs lit_warm
          (stage1_lights, they glow with the windows from 1 star)

Run HEADLESS only (one job at a time; the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_christmas_v1.py -- <mode> [tag]
Modes: stats            build + stats only
       lineup [tag]     build + line-up renders (colour, _grey, _800, _silhouette, _0stars, _dusk) + close-ups +
                        Legendary views into evidence/2026-11-16/m10/A24_lineup_<tag>*.png, save .blend; no export
       all [tag]        build, export OBJ/FBX, convert .mesh v2.00 + manifest + Luau (DRAFT path), .blend, renders
Plain Python 3:
  python art/blender/hac_christmas_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "christmas_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-16", "m10")
BLEND = os.path.join(HERE, "hac_christmas_v1.blend")
# DRAFT: the other sets write studio/<Set>Manifest.luau here. When the set is approved, change this one line to
#   LUAU = os.path.join(PROJ, "studio", "ChristmasManifest.luau")
LUAU = os.path.join(PROJ, "studio", "ChristmasManifest.luau")  # lead M10: promoted from drafts
BUILD_JSON = "christmas_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_christmas_palette.png"
MESH_PREFIX = "rbxasset://HAC/christmas_v1/"
FORMAT = "hac-christmas-v1/1"
REF_ID = "vc_painted_cottage"     # scale reference: a Common of the studied (active) Victorian set, read-only OBJ
REF_OBJ = os.path.join(PROJ, "art", "export", "victorian_v1", "obj", REF_ID + ".obj")
REF_MANIFEST = os.path.join(PROJ, "art", "export", "victorian_v1", "manifest.json")

# ------------------------------------------------------------------ palette: suburban columns 0..38 + christmas 39..
CHRISTMAS_COLOURS = [
    ("xm_red",         "C8433F", False),   # walls (stall, workshop, booth), stripes, bulb caps, bows
    ("xm_red_dark",    "962F2E", False),   # soffits, shade
    ("xm_green",       "2F7D4E", False),   # wreaths, garlands, shutters, bulb caps
    ("xm_ginger",      "B97440", False),   # gingerbread walls
    ("xm_ginger_dark", "8C5330", False),
    ("xm_cream",       "F2E2C2", False),   # tower shaft, gable infill
    ("xm_blue",        "5D86C2", False),   # post office walls, bulb caps
    ("xm_blue_dark",   "3D5F96", False),
    ("xm_log",         "9A6B45", False),   # log walls, posts, counters
    ("xm_log_dark",    "6E4A30", False),   # beams, trunks, rails
    ("xm_stone",       "A8A196", False),   # plinths, chimneys
    ("xm_roof_red",    "A23A3A", False),
    ("xm_roof_green",  "2D6A4C", False),
    ("xm_roof_choc",   "5E3B2A", False),   # gingerbread roof
    ("xm_snow",        "F5F8FF", False),   # ROOF SNOW ONLY (caps on roofs, chimneys, lamps)
    ("xm_snow_ground", "E3ECF6", False),   # snowy lot (slightly bluish, so roof snow reads against it)
    ("xm_ice",         "BDE3F3", False),   # rink ice, icicles
    ("xm_gold",        "EDBB3F", False),   # stars, bells, knobs, bulb caps
    ("xm_cocoa",       "6A3E28", False),
    ("xm_string",      "26352B", False),   # light-string wire
    ("xm_kraft",       "D2A064", False),   # parcels
    ("xm_pine",        "3B8A55", False),   # pine trees
    ("door_green",     "2F6B45", False),   # kit door_* naming
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + CHRISTMAS_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.HEIGHT_LIMIT = dict(K.HEIGHT_LIMIT, Common=8.0, Rare=11.0, Legendary=15.0, Mythic=19.0, Celestial=27.0)
K.BUDGET = dict(K.BUDGET, Common=1300, Rare=1600, Legendary=2400, Mythic=3200, Celestial=4200)
K.OPEN_BACKS = True       # kit 1.1 opt-in: facade boxes (windows, doors) drop their hidden back face; Base only:
                          # lit panes stay closed boxes so the converter's signed-volume winding check holds

ALL_BUILDINGS = [
    # id, name, family, rarity, signature, max height (Buildings.luau MAX_HEIGHT_BY_THEME for free-build themes)
    ("xm_cocoa_stand", "Cocoa Stand", "Shop", "Common", None, 8.0),
    ("xm_gingerbread_bakery", "Gingerbread Bakery", "Shop", "Common", None, 8.0),
    ("xm_tree_lot", "Tree Lot", "Green", "Common", None, 8.0),
    ("xm_skate_hut", "Skating Hut", "Green", "Common", None, 8.0),
    ("xm_toy_workshop", "Toy Workshop", "Shop", "Rare", None, 11.0),
    ("xm_post_office", "Parcel Post Office", "Shop", "Rare", None, 11.0),
    ("xm_clock_tower", "Wreath Clock Tower", "Green", "Rare", None, 11.0),
    ("xm_grand_lodge", "Evergreen Lodge", "Home", "Legendary", None, 15.0),
]
# proposed egg weights (sum 1000, tenths of a percent): the Suburban egg's tier shares (Common 68.0 %, Rare 25.2 %,
# top tier 6.8 % = its Legendary 6.3 % + Mythic 0.5 %) on a 4 / 3 / 1 pool. Not applied anywhere (design only).
WEIGHTS = {"xm_cocoa_stand": 170, "xm_gingerbread_bakery": 170, "xm_tree_lot": 170, "xm_skate_hut": 170,
           "xm_toy_workshop": 84, "xm_post_office": 84, "xm_clock_tower": 84, "xm_grand_lodge": 68}
assert sum(WEIGHTS.values()) == 1000
BANDS = {"Common": (5.0, 8.0), "Rare": (8.5, 10.0), "Legendary": (12.0, 14.5)}

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    rot_xyz, F = K.rot_xyz, K.facade
    RAD = math.radians
    G = 0.2   # lot top
    LOT = "xm_snow_ground"
    CAPS = ("xm_red", "xm_green", "xm_gold", "xm_blue")

    # -------------------------------------------------------------- local helpers (christmas pieces)
    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1 (any direction), cross-section w x h (as hac_victorian_v1.beam)"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def seg(b, p0, p1, r, mat, sides=6):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        b.cyl(p0, r, d.length, mat, sides=sides, R=Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix())

    def face_frame(cx, cy, r, sides, ang):
        """facade frame (like K.facade) on the flat face of an n-gon whose face normal points at `ang` degrees"""
        a = RAD(ang)
        n = Vector((math.cos(a), math.sin(a), 0))
        R = Matrix.Rotation(a - math.pi / 2, 3, "Z")
        p0 = Vector((cx, cy, 0)) + n * (r * math.cos(math.pi / sides))

        def at(u, w, v):
            return p0 + R @ Vector((u, 0, 0)) + n * w + Vector((0, 0, v))
        return R, at

    def xwin(b, lit, R, at, u, v, w, h, frame="trim_white", style="cross", sill=True):
        """window: frame, glass_dark pane (Base), lit pane (stage1_lights), cross bars, sill"""
        b.fbox(at(u, 0.03, v), (w + 0.24, 0.14, h + 0.24), frame, R)
        b.fbox(at(u, 0.08, v), (w, 0.08, h), "glass_dark", R)
        if lit is not None:
            lit.box(at(u, 0.135, v), (w - 0.06, 0.03, h - 0.06), "lit", R)
        if style == "cross":
            b.fbox(at(u, 0.15, v), (w, 0.06, 0.08), frame, R)
            b.fbox(at(u, 0.15, v), (0.08, 0.06, h), frame, R)
        elif style == "picture":
            for du in (-w / 2 + w * 0.25, w / 2 - w * 0.25):
                b.fbox(at(u + du, 0.15, v), (0.08, 0.06, h), frame, R)
        if sill:
            b.fbox(at(u, 0.1, v - h / 2 - 0.14), (w + 0.4, 0.24, 0.1), frame, R)

    def wreath(b, R, at, u, w, v, rad=0.3, tube=0.09, n=10, m=4, bow=True):
        """low-poly torus wreath on a facade (ring in the facade plane) + red bow at the bottom"""
        bm = b.bm
        rings = []
        for i in range(n):
            a = 2 * math.pi * i / n
            ring = []
            for j in range(m):
                t = 2 * math.pi * j / m + math.pi / 4
                loc = Vector((math.cos(a) * (rad + tube * math.cos(t)), tube * math.sin(t),
                              math.sin(a) * (rad + tube * math.cos(t))))
                ring.append(bm.verts.new(at(u, w, v) + R @ loc))
            rings.append(ring)
        for i in range(n):
            A, B = rings[i], rings[(i + 1) % n]
            for j in range(m):
                k = (j + 1) % m
                b._face((A[j], A[k], B[k], B[j]), "xm_green")
        if bow:
            s = rad / 0.3
            Rb = R @ rot_xyz(x=90)
            M = Matrix.Translation(at(u, w + tube + 0.03, v - rad)) @ Rb.to_4x4()
            for sg in (-1, 1):
                b.prism([(0, 0), (sg * 0.17 * s, 0.09 * s), (sg * 0.17 * s, -0.09 * s)], -0.03, 0.03, "xm_red", M)

    def xdoor(b, lit, R, at, u, z0, w=0.9, h=1.95, mat="door_red", frame="trim_white", wreath_on=False):
        """door: frame, slab, lit transom, gold knob (+ a small wreath)"""
        b.fbox(at(u, 0.02, z0 + (h + 0.36) / 2), (w + 0.28, 0.14, h + 0.36), frame, R)
        b.fbox(at(u, 0.08, z0 + h / 2), (w, 0.1, h), mat, R)
        b.fbox(at(u, 0.08, z0 + h + 0.18), (w, 0.1, 0.24), "glass_dark", R)
        if lit is not None:
            lit.box(at(u, 0.145, z0 + h + 0.18), (w - 0.08, 0.03, 0.18), "lit", R)
        b.fbox(at(u + w * 0.32, 0.16, z0 + h * 0.48), (0.08, 0.06, 0.08), "xm_gold", R)
        if wreath_on:
            wreath(b, R, at, u, 0.19, z0 + h * 0.7, rad=0.22, tube=0.065, n=8, m=3)

    def snow_gable(b, cx, cy, w, d, z, rise, axis="x", over=0.35, ext=0.3, th=0.16, hang=0.08, frac=1.0):
        """snow cap on a K.gable_roof with the same arguments: a slab following the slopes from the ridge down to
        `frac` of the slope (frac 1 = past the eaves by `hang`, a soft lip); bottom buried 0.03 in the roof"""
        half = d / 2
        slope = rise / half
        zr = z + rise
        D = (half + over + hang) if frac >= 1.0 else (half + over) * frac

        def top(p):
            return zr - abs(p) * slope
        prof = [(-D, top(D) - 0.03), (0, zr - 0.03), (D, top(D) - 0.03), (D, top(D) + th), (0, zr + th * 1.15),
                (-D, top(D) + th)]
        M = Matrix.Translation((cx, cy, 0))
        if axis == "y":
            M = M @ Matrix.Rotation(RAD(90), 4, "Z")
        e = w / 2 + ext + 0.05
        b.prism_x(prof, -e, e, "xm_snow", M)

    def sgable(b, cx, cy, w, d, z, rise, axis="x", over=0.35, ext=0.3, t=0.22, roof="xm_roof_red", fill=None,
               trim="trim_white", soffit="trim_white", th=0.16, frac=1.0):
        zr = K.gable_roof(b, cx, cy, w, d, z, rise, axis=axis, over=over, ext=ext, t=t, roof=roof, fill=fill,
                          trim=trim, soffit=soffit)
        snow_gable(b, cx, cy, w, d, z, rise, axis=axis, over=over, ext=ext, th=th, frac=frac)
        return zr

    def cone_snow(b, cx, cy, r, z, h, frac=0.5, sides=8, rot=0.0, th=0.1):
        """snow cap on the top `frac` of a cone (base radius r at z, apex z + h); its rim is buried in the cone"""
        rs = r * frac + 0.06
        zs = z + h * (1 - rs / r) - 0.03
        b.cone((cx, cy, zs), rs, z + h + th - zs, "xm_snow", sides=sides, rot=rot)

    def snow_box(b, x, y, z, w, d, t=0.12):
        """snow pad lying on a flat top at z"""
        b.box((x, y, z - 0.02 + (t + 0.02) / 2), (w, d, t + 0.02), "xm_snow")

    def icicles(b, pts, L=0.3, r=0.06):
        for p in pts:
            b.cone(p, r, L, "xm_ice", sides=4, R=rot_xyz(x=180), rot=45)

    def octa(b, c, rx, rz, mat):
        """8-tri diamond (bulbs, ornaments)"""
        bm = b.bm
        C = Vector(c)
        ring = [bm.verts.new(C + Vector(d)) for d in ((rx, 0, 0), (0, rx, 0), (-rx, 0, 0), (0, -rx, 0))]
        top, bot = bm.verts.new(C + Vector((0, 0, rz))), bm.verts.new(C + Vector((0, 0, -rz)))
        for i in range(4):
            j = (i + 1) % 4
            b._face((ring[i], ring[j], top), mat)
            b._face((ring[j], ring[i], bot), mat)

    def string_lights(b, lit, pts, per=3, sag=0.2, wire=0.035, bulb=0.085):
        """light string: sagging wire (xm_string, 3-sided, 8 tris a span) through the anchor points, `per` bulbs per
        span: a coloured socket (Base, 4 tris, cycling xm_red / xm_green / xm_gold / xm_blue) and a glowing diamond
        bulb (stage1_lights, 8 tris, lit -> lit_warm)"""
        chain = []
        for a, c in zip(pts, pts[1:]):
            a, c = Vector(a), Vector(c)
            for k in range(per + 1):
                t = k / (per + 1)
                chain.append((a.lerp(c, t) - Vector((0, 0, sag * 4 * t * (1 - t))), k > 0))
        chain.append((Vector(pts[-1]), False))
        for (p, _), (q, _) in zip(chain, chain[1:]):
            seg(b, p, q, wire, "xm_string", sides=3)
        n = 0
        for p, is_bulb in chain:
            if not is_bulb:
                continue
            b.cone(p + Vector((0, 0, 0.02)), 0.06, 0.12, CAPS[n % len(CAPS)], sides=3, R=rot_xyz(x=180))
            if lit is not None:
                octa(lit, p - Vector((0, 0, 0.1 + bulb * 1.2)), bulb, bulb * 1.4, "lit")
            n += 1

    def pine(b, x, y, z, h, r, tiers=3, mat="xm_pine", snow=True, trunk="xm_log_dark", sides=6):
        """stacked-cone pine (trunk + tiers) with a snow cap on the top tier; returns the apex z"""
        th = h * 0.12
        b.cyl((x, y, z), r * 0.14, th + 0.1, trunk, sides=4)
        H = (h - th) / (1 + (tiers - 1) * 0.55)
        for k in range(tiers):
            rk = r * (1 - 0.7 * k / tiers)
            zk = z + th + k * 0.55 * H
            b.cone((x, y, zk), rk, H, mat, sides=sides, under="leaf_dark", rot=k * 20)
            if snow and k == tiers - 1:
                cone_snow(b, x, y, rk, zk, H, frac=0.38, sides=sides, rot=k * 20, th=0.06)
        return z + h

    def _flat_shape(b, poly, c, t, mat, R=None):
        M = Matrix.Translation(Vector(c)) @ (R if R is not None else rot_xyz(x=90)).to_4x4()
        vs = b.prism(poly, -t / 2, t / 2, mat, M)
        caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
        bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def star(b, c, r, t, mat, inner=0.45, R=None):
        """5-point star slab standing up, facing +Y (as hac_victorian_v1.star)"""
        poly = []
        for i in range(10):
            a = RAD(90 + 36 * i)
            rr = r if i % 2 == 0 else r * inner
            poly.append((rr * math.cos(a), rr * math.sin(a)))
        _flat_shape(b, poly, c, t, mat, R)

    def bell(b, x, y, z, s=1.0):
        """gold bell hanging with its rim at z"""
        b.cyl((x, y, z), 0.3 * s, 0.12 * s, "xm_gold", sides=8, r2=0.26 * s)
        b.cyl((x, y, z + 0.12 * s), 0.26 * s, 0.3 * s, "xm_gold", sides=8, r2=0.15 * s)
        b.cyl((x, y, z + 0.42 * s), 0.15 * s, 0.08 * s, "xm_gold", sides=8, r2=0.06 * s)

    def candy_cane(b, x, y, z, h=2.2, r=0.09, hook=1):
        """red / white candy-cane post, the hook curling towards hook * X"""
        n = 5
        for i in range(n):
            b.cyl((x, y, z + i * h / n), r, h / n, "xm_red" if i % 2 == 0 else "trim_white", sides=4, rot=45)
        c = Vector((x + hook * 0.26, y, z + h))
        pts = [c + Vector((hook * 0.26 * math.cos(RAD(a)), 0, 0.26 * math.sin(RAD(a)))) for a in (180, 90, 0)]
        pts[0] = Vector((x, y, z + h - 0.02))
        pts.append(pts[-1] + Vector((0, 0, -0.2)))
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            d = (q - p).normalized()
            seg(b, p - d * 0.04, q + d * 0.04, r, "trim_white" if i % 2 == 0 else "xm_red", sides=4)

    def snowman(b, x, y, z, s=1.0, heading=0.0):
        R = rot_xyz(z=heading)
        P = lambda dx, dy, dz: Vector((x, y, z)) + R @ Vector((dx * s, dy * s, dz * s))  # noqa: E731
        b.ico(P(0, 0, 0.36), 0.42 * s, "trim_white", sub=1)
        b.ico(P(0, 0, 0.95), 0.31 * s, "trim_white", sub=1)
        b.ico(P(0, 0, 1.36), 0.23 * s, "trim_white", sub=1)
        b.cyl(P(0, 0, 1.1), 0.27 * s, 0.1 * s, "xm_red", sides=5)
        b.cyl(P(0, 0, 1.52), 0.17 * s, 0.26 * s, "metal", sides=5)
        b.cone(P(0, 0.2, 1.36), 0.05 * s, 0.22 * s, "maple", sides=3, R=R @ rot_xyz(x=-90))

    def sled(b, x, y, z, rz=0.0, mat="xm_red"):
        R = rot_xyz(z=rz)
        P = lambda px, py, pz: Vector((x, y, z)) + R @ Vector((px, py, pz))  # noqa: E731
        for sx in (-0.28, 0.28):
            b.box(P(sx, 0, 0.04), (0.06, 1.1, 0.06), "metal", R)
            b.box(P(sx, 0.56, 0.14), (0.06, 0.08, 0.24), "metal", R)
        b.box(P(0, -0.05, 0.22), (0.72, 0.95, 0.08), mat, R)
        for py in (-0.35, 0.3):
            b.box(P(0, py, 0.12), (0.6, 0.08, 0.14), mat, R)

    def parcel(b, x, y, z, w, d, h, mat, ribbon="xm_gold", rz=0.0):
        R = rot_xyz(z=rz)
        b.box((x, y, z + h / 2), (w, d, h), mat, R)
        if ribbon:
            b.box((x, y, z + h / 2), (w + 0.02, 0.08, h + 0.02), ribbon, R)
            b.box((x, y, z + h / 2), (0.08, d + 0.02, h + 0.02), ribbon, R)

    def lamp(b, lit, x, y, h=1.6):
        """lamp post: square post, lantern cap with a snow tip (Base), lantern glass (stage1_lights)"""
        b.box((x, y, G + h / 2), (0.1, 0.1, h), "metal")
        b.cone((x, y, G + h + 0.3), 0.24, 0.18, "metal", sides=4, rot=45)
        b.cone((x, y, G + h + 0.4), 0.15, 0.12, "xm_snow", sides=4, rot=45)
        if lit is not None:
            lit.box((x, y, G + h + 0.15), (0.24, 0.24, 0.3), "lit")
        return G + h

    # ============================================================== Common 1: Cocoa Stand
    def b_cocoa_stand(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat=LOT)
        X0, X1, Y0, Y1, P0, WT = -2.3, 2.3, -2.7, -0.3, 0.45, 3.0
        CY = (Y0 + Y1) / 2
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G, P0, "xm_stone")
        base.bounds(X0, X1, Y0, Y1, P0, WT, "xm_red")
        K.corner_boards(base, X0, X1, Y0, Y1, P0, WT, "trim_white", t=0.14)
        zr = sgable(base, 0, CY, X1 - X0, Y1 - Y0, WT, 1.3, axis="x", over=0.3, ext=0.25, t=0.2,
                    roof="xm_roof_green", fill="xm_red", soffit="xm_red_dark", th=0.18)
        R, at = F("front", Y1)
        xwin(base, lit, R, at, 0.0, 1.95, 2.5, 0.85, style="picture", sill=False)
        # counter + mugs
        base.bounds(-1.7, 1.7, Y1, Y1 + 0.7, G, 1.25, "xm_log")
        base.bounds(-1.82, 1.82, Y1 - 0.05, Y1 + 0.82, 1.25, 1.36, "trim_white")
        base.cyl((0.75, Y1 + 0.5, 1.36), 0.1, 0.2, "trim_white", sides=5)
        # striped awning on two posts + its snow slab
        AY0, AY1, AZ0, AZ1 = Y1, Y1 + 1.45, WT - 0.05, 2.5
        L = math.hypot(AY1 - AY0, AZ0 - AZ1)
        tilt = math.degrees(math.atan2(AZ0 - AZ1, AY1 - AY0))
        Ra = rot_xyz(x=-tilt)
        n = 6
        for i in range(n):
            xc = -2.2 + (i + 0.5) * 4.4 / n
            base.box((xc, (AY0 + AY1) / 2, (AZ0 + AZ1) / 2), (4.4 / n + 0.002, L, 0.07),
                     "xm_red" if i % 2 == 0 else "trim_white", Ra)
        nrm = Ra @ Vector((0, 0, 1))
        base.box(Vector((0, (AY0 + AY1) / 2, (AZ0 + AZ1) / 2)) + nrm * 0.085, (4.5, L + 0.04, 0.11), "xm_snow", Ra)
        for x in (-2.1, 2.1):
            base.cyl((x, AY1 - 0.12, G), 0.07, AZ1 - G, "xm_log_dark", sides=4, rot=45)
        icicles(base, [(x, AY1 + 0.02, AZ1 - 0.03) for x in (-1.6, -0.3, 0.9, 1.9)], L=0.26)
        string_lights(base, lit, [(-2.1, AY1 + 0.04, AZ1 - 0.08), (0.0, AY1 + 0.04, AZ1 - 0.08),
                                  (2.1, AY1 + 0.04, AZ1 - 0.08)], per=3, sag=0.22)
        # giant cocoa mug on the ridge (shop sign)
        MC = (0.0, CY)
        base.cyl((MC[0], MC[1], zr - 0.1), 0.09, 0.45, "metal", sides=6)
        MZ = zr + 0.3
        base.cyl((MC[0], MC[1], MZ), 0.72, 1.15, "trim_white", sides=8, rot=22.5)
        base.cyl((MC[0], MC[1], MZ + 0.42), 0.745, 0.28, "xm_red", sides=8, rot=22.5)
        base.cyl((MC[0], MC[1], MZ + 1.15), 0.6, 0.02, "xm_cocoa", sides=8, rot=22.5)
        base.box((0.18, MC[1] - 0.05, MZ + 1.22), (0.24, 0.24, 0.16), "trim_white", rot_xyz(z=20))
        base.box((-0.22, MC[1] + 0.15, MZ + 1.22), (0.22, 0.22, 0.15), "trim_white", rot_xyz(z=-15))
        for p0, p1 in (((0.66, MC[1], MZ + 0.95), (1.08, MC[1], MZ + 0.95)),
                       ((1.0, MC[1], MZ + 1.0), (1.0, MC[1], MZ + 0.3)),
                       ((1.08, MC[1], MZ + 0.35), (0.66, MC[1], MZ + 0.35))):
            beam(base, p0, p1, 0.16, 0.16, "trim_white")
        # stove pipe with snow, door with wreath on the left, side window
        zp = K.roof_z(CY, (Y1 - Y0) / 2, WT, 1.3, -2.15)
        base.cyl((-1.6, -2.15, zp - 0.3), 0.12, 5.1 - zp + 0.3, "metal", sides=5)
        base.cyl((-1.6, -2.15, 5.1), 0.2, 0.08, "metal", sides=5)
        base.cyl((-1.6, -2.15, 5.18), 0.2, 0.08, "xm_snow", sides=5)
        R, at = F("left", -X0, (0, CY))
        xdoor(base, lit, R, at, 0.15, P0, w=0.85, h=1.9, mat="door_green", wreath_on=True)
        base.bounds(X0 - 0.5, X0, CY - 0.7, CY + 0.4, G - 0.02, P0 - 0.02, "path_stone")
        R, at = F("right", X1, (0, CY))
        xwin(base, lit, R, at, 0.0, 1.9, 0.8, 0.75)
        lamp(base, lit, 3.0, 2.9, h=1.5)
        K.path_strip(base, -0.45, 0.45, 1.55, 3.6, G)
        # stage 2: barrel table, little pine, snowman
        for x, y in ((-2.7, 2.1),):
            ex.cyl((x, y, G), 0.3, 0.8, "xm_log", sides=6, r2=0.27)
            ex.cyl((x, y, G + 0.8), 0.36, 0.06, "trim_white", sides=6)
        pine(ex, -3.0, -3.0, G, 1.9, 0.55)
        snowman(ex, 2.9, 0.3, G, s=0.85, heading=-20)
        K.resident(res, (-0.9, 1.75, G), shirt="xm_green", s=0.6, detail=False)

    # ============================================================== Common 2: Gingerbread Bakery
    def b_gingerbread_bakery(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat=LOT)
        X0, X1, Y0, Y1, P0, WT = -2.1, 2.1, -2.4, 0.8, 0.45, 3.3
        CY = (Y0 + Y1) / 2
        base.bounds(X0 - 0.08, X1 + 0.08, Y0 - 0.08, Y1 + 0.08, G, P0, "xm_stone")
        base.bounds(X0, X1, Y0, Y1, P0, WT, "xm_ginger")
        K.corner_boards(base, X0, X1, Y0, Y1, P0, WT, "trim_white", t=0.16)
        K.belt(base, X0, X1, Y0, Y1, WT, h=0.14, out=0.06, mat="trim_white")
        RISE, OVER, EXT, T = 2.6, 0.38, 0.3, 0.22
        zr = sgable(base, 0, CY, Y1 - Y0, X1 - X0, WT, RISE, axis="y", over=OVER, ext=EXT, t=T, roof="xm_roof_choc",
                    fill="xm_ginger", soffit="xm_ginger_dark", th=0.24)
        # icing drips under the front rakes
        slope = RISE / ((X1 - X0) / 2)
        YF = CY + (Y1 - Y0) / 2 + EXT
        icing = []
        for x in (0.55, 1.15, 1.75):
            for sx in (-1, 1):
                icing.append((sx * x, YF - 0.06, zr - x * slope - T * 1.05))
        for p in icing:
            base.cone(p, 0.08, 0.2, "trim_white", sides=3, R=rot_xyz(x=180))
        # gumdrops on the belt ledge
        for i, x in enumerate((-1.6, -0.8, 0.8, 1.6)):
            base.cone((x, Y1 + 0.07, WT + 0.07), 0.13, 0.2, CAPS[i % 3], sides=5)
        R, at = F("front", Y1)
        xdoor(base, lit, R, at, 0.0, P0, w=0.95, h=1.95, mat="door_red", wreath_on=True)
        for sx in (-1, 1):
            xwin(base, lit, R, at, sx * 1.55, 1.65, 0.6, 0.85)
            candy_cane(base, sx * 0.83, Y1 + 0.2, G, h=2.25, r=0.085, hook=-sx)
        K.round_window(base, lit, "front", Y1, 0.0, 4.35, r=0.42, frame="trim_white", sides=6)
        # cookie sign on a bracket at the front-right corner
        beam(base, (X1 - 0.05, Y1 + 0.2, 2.95), (2.95, Y1 + 0.2, 2.95), 0.07, 0.07, "metal")
        base.cyl((2.55, Y1 + 0.13, 2.3), 0.42, 0.12, "trim_white", sides=8, R=rot_xyz(x=-90), rot=22.5)
        base.cyl((2.55, Y1 + 0.15, 2.3), 0.35, 0.12, "xm_ginger_dark", sides=8, R=rot_xyz(x=-90), rot=22.5)
        for side, u in (("left", 0.0), ("right", 0.0)):
            R2, at2 = F(side, X1, (0, CY))
            xwin(base, lit, R2, at2, u, 1.75, 0.65, 0.8, style=None, sill=False)
        zc = K.roof_z(0, (X1 - X0) / 2, WT, RISE, 1.2)
        K.chimney(base, 1.2, -1.75, zc - 0.3, 6.45, w=0.55, d=0.55, mat="xm_stone", cap="stone_dark", pot=False)
        snow_box(base, 1.2, -1.75, 6.6, 0.68, 0.68)
        string_lights(base, lit, [(X0 - 0.05, Y1 + 0.14, WT - 0.15), (0.0, Y1 + 0.14, WT - 0.15),
                                  (X1 + 0.05, Y1 + 0.14, WT - 0.15)], per=3, sag=0.2)
        K.path_strip(base, -0.5, 0.5, 1.2, 3.6, G)
        # stage 2: sled, potted pines
        sled(ex, 2.65, 2.35, G, rz=-20)
        ex.cyl((-1.5, 1.45, G), 0.24, 0.28, "xm_red_dark", sides=5, r2=0.28)
        pine(ex, -1.5, 1.45, G + 0.28, 1.15, 0.36, tiers=2)
        K.resident(res, (-1.0, 2.35, G), shirt="xm_red", s=0.6, detail=False)

    # ============================================================== Common 3: Tree Lot
    def b_tree_lot(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat=LOT)
        BX0, BX1, BY0, BY1, WT = -3.25, -1.3, -3.2, -1.5, 2.45
        BC = ((BX0 + BX1) / 2, (BY0 + BY1) / 2)
        base.bounds(BX0, BX1, BY0, BY1, G, WT, "xm_red")
        K.corner_boards(base, BX0, BX1, BY0, BY1, G, WT, "trim_white", t=0.12)
        zr = sgable(base, BC[0], BC[1], BX1 - BX0, BY1 - BY0, WT, 0.9, axis="x", over=0.25, ext=0.2, t=0.16,
                    roof="xm_roof_green", fill="xm_red", soffit="xm_red_dark", th=0.15)
        R, at = F("front", BY1, (BC[0], 0))
        xwin(base, lit, R, at, 0.0, 1.55, 1.15, 0.65, style="picture", sill=False)
        R, at = F("right", BX1 - BC[0], (BC[0], BC[1]))
        xdoor(base, lit, R, at, 0.0, G, w=0.75, h=1.75, mat="door_green")
        # sign board on the ridge: cream board, pine emblem, gold star
        base.bounds(BC[0] - 0.75, BC[0] + 0.75, BC[1] - 0.05, BC[1] + 0.05, zr - 0.15, zr + 0.55, "xm_cream")
        M = Matrix.Translation((BC[0], BC[1] + 0.06, zr - 0.05)) @ rot_xyz(x=90).to_4x4()
        base.prism([(-0.32, 0.0), (0.32, 0.0), (0.0, 0.52)], 0.0, 0.05, "xm_green", M)
        star(base, (BC[0] + 0.45, BC[1] + 0.09, zr + 0.3), 0.14, 0.05, "xm_gold")
        # the trees for sale (+ one tall display pine with a star)
        trees = [(2.55, -2.55, 5.3, 1.05, 4), (0.35, -2.4, 3.2, 0.82, 3), (-0.55, -0.5, 2.6, 0.7, 3),
                 (1.35, -0.3, 3.0, 0.75, 3), (-2.55, 0.35, 2.2, 0.66, 3),
                 (0.35, 1.35, 2.0, 0.6, 3), (1.95, 1.45, 2.4, 0.62, 3)]
        for i, (x, y, h, r, tiers) in enumerate(trees):
            top = pine(base, x, y, G, h, r, tiers=tiers)
            if i == 0:
                star(base, (x, y, top + 0.3), 0.36, 0.12, "xm_gold")
                star(lit, (x, y, top + 0.3), 0.4, 0.16, "lit")
        # front fence with the light string on its posts
        PX = (-3.2, -1.1, 1.1, 3.2)
        FY = 3.05
        for x in PX:
            base.box((x, FY, G + 0.7), (0.16, 0.16, 1.4), "xm_log_dark")
            snow_box(base, x, FY, G + 1.4, 0.22, 0.22, t=0.1)
        for a, c in ((-3.2, -1.1), (1.1, 3.2)):
            for z in (0.55, 1.0):
                base.bounds(a, c, FY - 0.04, FY + 0.04, G + z, G + z + 0.09, "xm_log")
        string_lights(base, lit, [(x, FY, G + 1.36) for x in PX], per=2, sag=0.25)
        K.path_strip(base, -0.5, 0.5, 2.0, 3.6, G)
        # stage 2: sled with a bundled tree, crate of wreaths
        sled(ex, -2.35, 2.05, G, rz=15, mat="xm_blue")
        ex.cone((-2.35, 2.55, G + 0.32), 0.3, 1.25, "xm_pine", sides=6, R=rot_xyz(x=90 + 5, z=15), under="xm_log_dark")
        ex.box((2.85, 2.25, G + 0.25), (0.75, 0.55, 0.5), "xm_log")
        ex.box((2.85, 2.25, G + 0.52), (0.42, 0.42, 0.08), "xm_green", rot_xyz(z=45))
        K.resident(res, (-0.85, 2.15, G), shirt="xm_red", s=0.6, detail=False)

    # ============================================================== Common 4: Skating Hut
    def b_skate_hut(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat=LOT)
        RC, RA, RB = (0.8, 0.75), 2.5, 2.15
        base.cyl((RC[0], RC[1], G - 0.02), RA, 0.08, "xm_ice", sides=14, scale_=(1, RB / RA, 1))
        # rink boards: low segments around the ice, gap towards the hut
        n = 12
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            am = (a0 + a1) / 2
            if 3.6 < am < 4.3:
                continue
            p0 = Vector((RC[0] + (RA + 0.12) * math.cos(a0), RC[1] + (RB + 0.12) * math.sin(a0), G + 0.22))
            p1 = Vector((RC[0] + (RA + 0.12) * math.cos(a1), RC[1] + (RB + 0.12) * math.sin(a1), G + 0.22))
            beam(base, p0, p1, 0.12, 0.44, "xm_red" if i % 2 == 0 else "trim_white")
        # hexagonal warming hut
        HC, HR, WT, RH = (-2.0, -1.95), 1.35, 3.0, 2.0
        base.cyl((HC[0], HC[1], G), HR + 0.08, 0.3, "xm_stone", sides=6)
        base.cyl((HC[0], HC[1], G + 0.3), HR, WT - G - 0.3, "xm_log", sides=6)
        base.cyl((HC[0], HC[1], WT - 0.12), HR + 0.06, 0.16, "trim_white", sides=6)
        K.cone_roof(base, HC[0], HC[1], HR, WT, RH, mat="xm_roof_red", sides=6, over=0.2, trim="trim_white",
                    finial=None)
        cone_snow(base, HC[0], HC[1], HR + 0.2, WT, RH, frac=0.62, sides=6, th=0.12)
        R, at = face_frame(HC[0], HC[1], HR, 6, 30)
        xdoor(base, lit, R, at, 0.0, G + 0.3, w=0.75, h=1.8, mat="door_green", wreath_on=True)
        for ang in (90, 330, 150):
            R, at = face_frame(HC[0], HC[1], HR, 6, ang)
            xwin(base, lit, R, at, 0.0, 1.75, 0.6, 0.7)
        base.cyl((HC[0] - 0.45, HC[1] - 0.45, 3.6), 0.11, 2.15, "metal", sides=5)
        base.cyl((HC[0] - 0.45, HC[1] - 0.45, 5.75), 0.19, 0.08, "metal", sides=5)
        base.cyl((HC[0] - 0.45, HC[1] - 0.45, 5.83), 0.19, 0.07, "xm_snow", sides=5)
        # lamp posts + light string around the rink's open sides
        h = 2.3
        P1, P2, P3 = (3.3, -1.7), (3.3, 3.15), (-1.45, 3.2)
        for x, y in (P1, P2, P3):
            lamp(base, lit, x, y, h=h)
        string_lights(base, lit, [(P1[0], P1[1], G + h - 0.1), (P2[0], P2[1], G + h - 0.1),
                                  (P3[0], P3[1], G + h - 0.1)], per=4, sag=0.35)
        # stage 2: snowman, bench, skates rack
        snowman(ex, -2.75, 1.25, G, s=0.9, heading=20)
        ex.box((-0.95, -3.0, G + 0.42), (1.3, 0.42, 0.08), "xm_log")
        for sx in (-0.55, 0.55):
            ex.box((-0.95 + sx, -3.0, G + 0.2), (0.08, 0.38, 0.4), "metal")
        pine(ex, 2.95, -3.0, G, 1.8, 0.5, tiers=2)
        K.resident(res, (1.15, 1.0, G + 0.06), R=Matrix.Rotation(RAD(25), 3, "Z"), shirt="xm_blue",
                   s=0.6, detail=False)

    # ============================================================== Rare 1: Toy Workshop
    def b_toy_workshop(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat=LOT)
        X0, X1, Y0, Y1, P0, F1, WT = -2.3, 2.3, -2.4, 0.9, 0.5, 2.95, 5.3
        CY = (Y0 + Y1) / 2
        base.bounds(X0 - 0.08, X1 + 0.08, Y0 - 0.08, Y1 + 0.08, G, P0, "xm_stone")
        base.bounds(X0, X1, Y0, Y1, P0, WT, "xm_red")
        K.corner_boards(base, X0, X1, Y0, Y1, P0, WT, "trim_white", t=0.18)
        K.belt(base, X0, X1, Y0, Y1, F1, h=0.16, out=0.06, mat="trim_white")
        RISE, OVER, EXT, T = 2.55, 0.38, 0.3, 0.22
        zr = sgable(base, 0, CY, Y1 - Y0, X1 - X0, WT, RISE, axis="y", over=OVER, ext=EXT, t=T, roof="xm_roof_green",
                    fill="xm_cream", soffit="xm_red_dark", th=0.2)
        R, at = F("front", Y1)
        # gable: round window + two timber boards
        K.round_window(base, lit, "front", Y1, 0.0, 6.45, r=0.55, frame="trim_white", sides=6)
        base.box(at(0, 0.05, 6.45), (0.08, 0.05, 1.1), "trim_white", R)
        for sx in (-1, 1):
            base.box(at(sx * 1.05, 0.04, WT + 0.55), (0.12, 0.06, 0.9), "xm_log_dark", R)
        # ground floor: double doors, display windows; upper floor: windows with shutters
        xdoor(base, lit, R, at, 0.0, P0, w=1.4, h=2.05, mat="door_green", wreath_on=True)
        base.box(at(0.0, 0.14, P0 + 1.0), (0.05, 0.04, 1.9), "xm_log_dark", R)
        for sx in (-1, 1):
            xwin(base, lit, R, at, sx * 1.55, 1.75, 0.8, 1.05, style="cross")
            xwin(base, lit, R, at, sx * 1.15, 4.15, 0.72, 0.95, style="cross", sill=False)
            base.fbox(at(sx * 1.15 + sx * 0.62, 0.06, 4.15), (0.3, 0.08, 1.05), "xm_green", R)
        # hanging toy-block sign at the front-right corner
        beam(base, (X1 - 0.05, Y1 + 0.25, 3.75), (3.05, Y1 + 0.25, 3.75), 0.08, 0.08, "metal")
        base.box((2.75, Y1 + 0.25, 3.3), (0.55, 0.55, 0.55), "xm_gold", rot_xyz(z=12))
        # toy-block stack at the front-left
        for (x, y, z, s, col, rz) in ((-2.9, 1.65, G, 0.62, "xm_red", 8), (-2.25, 2.25, G, 0.5, "xm_blue", -14),
                                      (-2.88, 1.7, G + 0.62, 0.48, "xm_gold", 25)):
            base.box((x, y, z + s / 2), (s, s, s), col, rot_xyz(z=rz))
        # spinning-top finial on the ridge (front end)
        TY = Y1 - 0.05
        base.cone((0, TY, zr + 0.62), 0.38, 0.5, "xm_red", sides=6, R=rot_xyz(x=180))
        base.cyl((0, TY, zr + 0.6), 0.4, 0.1, "xm_gold", sides=6)
        base.cone((0, TY, zr + 0.7), 0.38, 0.32, "xm_red", sides=6)
        base.cyl((0, TY, zr + 0.95), 0.06, 0.25, "xm_gold", sides=4)
        zc = K.roof_z(0, (X1 - X0) / 2, WT, RISE, -1.3)
        K.chimney(base, -1.3, -1.6, zc - 0.3, 8.0, w=0.6, d=0.6, mat="xm_stone", cap="stone_dark", pot=False)
        snow_box(base, -1.3, -1.6, 8.15, 0.74, 0.74)
        # side windows
        for side in ("left", "right"):
            R2, at2 = F(side, X1, (0, CY))
            xwin(base, lit, R2, at2, 0.0, 1.75, 0.7, 0.9, style=None, sill=False)
            xwin(base, lit, R2, at2, 0.0, 4.15, 0.7, 0.9, style=None, sill=False)
        # light strings down both front rakes
        slope = RISE / ((X1 - X0) / 2)
        YF = CY + (Y1 - Y0) / 2 + EXT + 0.07
        zt = lambda x: zr - abs(x) * slope - 0.32  # noqa: E731
        string_lights(base, lit, [(-2.55, YF, zt(2.55)), (0.0, YF, zr - 0.5), (2.55, YF, zt(2.55))], per=4,
                      sag=0.12)
        K.path_strip(base, -0.75, 0.75, 1.3, 3.6, G)
        lamp(base, lit, 3.0, 3.0, h=1.6)
        # stage 2: toy train, workbench, potted pine
        for i, (x, col) in enumerate(((-1.75, "xm_red"), (-1.05, "xm_blue"))):
            ex.box((x, 2.75, G + 0.3), (0.6, 0.42, 0.36), col)
            for dx in (-0.18, 0.18):
                ex.box((x + dx, 2.75, G + 0.12), (0.18, 0.5, 0.18), "metal")
            if i == 0:
                ex.cyl((x + 0.15, 2.75, G + 0.48), 0.09, 0.3, "metal", sides=4)
                ex.box((x - 0.15, 2.75, G + 0.62), (0.3, 0.42, 0.28), "xm_gold")
        ex.box((2.85, 1.75, G + 0.7), (0.7, 1.2, 0.08), "xm_log")
        for dy in (-0.5, 0.5):
            ex.box((2.85, 1.75 + dy, G + 0.35), (0.6, 0.08, 0.7), "xm_log_dark")
        ex.cyl((-2.95, -2.9, G), 0.26, 0.3, "xm_red_dark", sides=6, r2=0.3)
        pine(ex, -2.95, -2.9, G + 0.3, 1.5, 0.45, tiers=2)
        K.resident(res, (0.95, 2.0, G), shirt="xm_green", apron="xm_cream", s=0.6, detail=False)

    # ============================================================== Rare 2: Parcel Post Office
    def b_post_office(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat=LOT)
        X0, X1, Y0, Y1, P0, F1, WT = -2.4, 2.4, -2.3, 0.6, 0.55, 2.75, 5.3
        CY = (Y0 + Y1) / 2
        base.bounds(X0 - 0.08, X1 + 0.08, Y0 - 0.08, Y1 + 0.08, G, P0, "xm_stone")
        base.bounds(X0, X1, Y0, Y1, P0, WT, "xm_blue")
        K.corner_boards(base, X0, X1, Y0, Y1, P0, WT, "trim_white", t=0.22)
        K.belt(base, X0, X1, Y0, Y1, F1, h=0.14, out=0.05, mat="trim_white")
        base.bounds(X0 - 0.12, X1 + 0.12, Y0 - 0.12, Y1 + 0.12, WT - 0.18, WT, "trim_white")
        RISE, OVER, EXT, T = 1.6, 0.35, 0.3, 0.22
        zr = sgable(base, 0, CY, X1 - X0, Y1 - Y0, WT, RISE, axis="x", over=OVER, ext=EXT, t=T, roof="xm_roof_red",
                    fill="xm_blue", soffit="xm_blue_dark", th=0.18)
        R, at = F("front", Y1)
        # columned entry porch with a snowy pediment and an envelope emblem
        PY1, PZ = Y1 + 1.0, 3.0
        base.bounds(-1.2, 1.2, Y1, PY1 + 0.1, G, P0, "xm_stone")
        for sx in (-1, 1):
            base.cyl((sx * 0.92, PY1 - 0.12, P0), 0.13, PZ - P0, "trim_white", sides=6)
            base.box((sx * 0.92, PY1 - 0.12, P0 + 0.06), (0.36, 0.36, 0.12), "trim_white")
        base.bounds(-1.18, 1.18, Y1, PY1 + 0.02, PZ, PZ + 0.18, "trim_white")
        pr = sgable(base, 0, (Y1 + PY1) / 2, PY1 - Y1, 2.36, PZ + 0.18, 0.7, axis="y", over=0.14, ext=0.14, t=0.14,
                    roof="xm_roof_red", fill="xm_cream", soffit="trim_white", th=0.14)
        base.box((0, PY1 + 0.02, PZ + 0.48), (0.6, 0.05, 0.36), "trim_white")
        base.prism([(-0.3, 0.0), (0.3, 0.0), (0.0, -0.2)], 0.0, 0.03, "xm_kraft",
                   Matrix.Translation((0, PY1 + 0.045, PZ + 0.66)) @ rot_xyz(x=90).to_4x4())
        base.box((0, PY1 + 0.07, PZ + 0.48), (0.12, 0.04, 0.12), "xm_red")
        xdoor(base, lit, R, at, 0.0, P0, w=1.0, h=1.95, mat="door_navy", wreath_on=True)
        for sx in (-1, 1):
            xwin(base, lit, R, at, sx * 1.75, 1.7, 0.65, 1.05)
            xwin(base, lit, R, at, sx * 1.75, 4.05, 0.62, 0.95, sill=False)
        K.round_window(base, lit, "front", Y1, 0.0, 4.5, r=0.32, frame="trim_white", sides=6)
        for side in ("left", "right"):
            R2, at2 = F(side, X1, (0, CY))
            xwin(base, lit, R2, at2, 0.0, 1.7, 0.65, 1.0, style=None, sill=False)
        # bell cupola on the ridge
        CZ0 = zr - 0.45
        base.bounds(-0.5, 0.5, CY - 0.5, CY + 0.5, CZ0, CZ0 + 1.05, "xm_cream")
        for sx, sy, w, d in ((0, 1, 0.45, 0.06), (1, 0, 0.06, 0.45)):
            base.box((sx * 0.5, CY + sy * 0.5, CZ0 + 0.68), (w if sy else 0.06, 0.06 if sy else d, 0.55), "glass_dark")
        bell(base, 0, CY + 0.58, CZ0 + 0.5, s=0.55)
        base.bounds(-0.58, 0.58, CY - 0.58, CY + 0.58, CZ0 + 1.05, CZ0 + 1.15, "trim_white")
        zc = K.hip_roof(base, 0, CY, 1.0, 1.0, CZ0 + 1.15, 0.7, over=0.1, t=0.1, roof="xm_roof_red",
                        trim="trim_white", soffit="trim_white")
        cone_snow(base, 0, CY, 0.6 * math.sqrt(2), CZ0 + 1.15 - 0.1 * 0.7 / 0.5, zc - (CZ0 + 1.15 - 0.14), frac=0.7,
                  sides=4, rot=45, th=0.06)
        base.cyl((0, CY, zc - 0.05), 0.05, 0.4, "xm_gold", sides=4)
        base.ico((0, CY, zc + 0.45), 0.11, "xm_gold", sub=1)
        # light string under the front eave
        half = (Y1 - Y0) / 2
        ze = zr - (half + OVER) * RISE / half
        YF = CY + half + OVER + 0.05
        string_lights(base, lit, [(-2.6, YF, ze - 0.12), (-0.87, YF, ze - 0.12), (0.87, YF, ze - 0.12),
                                  (2.6, YF, ze - 0.12)], per=2, sag=0.16)
        # parcel pile (front-right) + letter pillar (front-left)
        parcel(base, 2.5, 1.8, G, 0.85, 0.7, 0.6, "xm_kraft", ribbon="xm_red", rz=8)
        parcel(base, 2.85, 2.55, G, 0.6, 0.55, 0.5, "xm_red", ribbon=None, rz=-12)
        parcel(base, 2.45, 1.85, G + 0.6, 0.6, 0.5, 0.45, "xm_green", ribbon=None, rz=20)
        parcel(base, 2.5, 1.8, G + 1.05, 0.38, 0.38, 0.36, "xm_blue", ribbon="trim_white", rz=-5)
        LX, LY = -2.7, 1.75
        base.cyl((LX, LY, G), 0.32, 1.05, "xm_red", sides=6)
        base.cyl((LX, LY, G + 0.82), 0.34, 0.08, "xm_gold", sides=6)
        base.cone((LX, LY, G + 1.05), 0.34, 0.28, "xm_red", sides=6)
        cone_snow(base, LX, LY, 0.34, G + 1.05, 0.28, frac=0.75, sides=6, th=0.05)
        base.box((LX, LY + 0.31, G + 0.68), (0.32, 0.04, 0.07), "metal")
        K.path_strip(base, -0.5, 0.5, 1.7, 3.6, G)
        # stage 2: mail sled with parcels, potted pines, bench
        sled(ex, 1.35, 2.9, G, rz=-75, mat="xm_blue")
        parcel(ex, 1.35, 2.9, G + 0.26, 0.4, 0.32, 0.3, "xm_kraft", ribbon="xm_red", rz=15)
        K.resident(res, (-0.95, 2.3, G), shirt="xm_blue_dark", s=0.6, detail=False)

    # ============================================================== Rare 3: Wreath Clock Tower
    def b_clock_tower(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat=LOT)
        base.cyl((0, 0, G - 0.02), 2.95, 0.07, "path_stone", sides=8, rot=22.5)
        base.cbox(0, 0, 2.8, 2.8, G, 1.0, "xm_stone", c=0.3)
        base.bounds(-1.47, 1.47, -1.47, 1.47, 0.92, 1.04, "stone_dark")
        H0, H1 = 1.04, 5.6
        base.bounds(-1.05, 1.05, -1.05, 1.05, H0, H1, "xm_cream")
        K.corner_boards(base, -1.05, 1.05, -1.05, 1.05, H0, H1, "xm_red", t=0.24)
        K.belt(base, -1.05, 1.05, -1.05, 1.05, H1, h=0.16, out=0.08, mat="trim_white")
        R, at = F("front", 1.05)
        xdoor(base, lit, R, at, 0.0, H0, w=0.8, h=1.75, mat="door_green")
        K.porch_steps(base, 0.0, 1.4, H0, w=1.0, n=1, tread=0.4, mat="xm_stone", z_ground=G)
        for side in ("front", "right"):
            R2, at2 = F(side, 1.05)
            xwin(base, lit, R2, at2, 0.0, 4.15 if side == "front" else 3.4, 0.36, 0.85, style=None, sill=False)
        # clock stage: red box, cream cornice, clocks (front + right with wreaths), plain discs back / left
        C0, C1 = 5.68, 7.05
        base.bounds(-1.25, 1.25, -1.25, 1.25, C0, C1, "xm_red")
        base.bounds(-1.36, 1.36, -1.36, 1.36, C1, C1 + 0.14, "trim_white")
        CV = (C0 + C1) / 2
        for side in ("front", "right", "left"):
            R2, at2 = F(side, 1.25)
            Rr = R2 @ rot_xyz(x=-90)
            if side != "left":
                base.cyl(at2(0, -0.02, CV), 0.6, 0.1, "xm_gold", sides=8, R=Rr, rot=22.5)
            base.cyl(at2(0, 0.06, CV), 0.5, 0.06, "xm_cream", sides=8, R=Rr, rot=22.5)
            base.fbox(at2(0, 0.14, CV + 0.17), (0.07, 0.04, 0.36), "metal", R2)
            base.fbox(at2(0.11, 0.14, CV - 0.05), (0.26, 0.04, 0.07), "metal", R2 @ rot_xyz(y=-25))
            if side in ("front", "right"):
                wreath(base, R2, at2, 0.0, 0.12, CV, rad=0.66, tube=0.13, n=10, m=3)
        # open belfry with a bell, pyramid roof with snow, gold star
        B0, B1 = C1 + 0.14, C1 + 1.1
        for sx in (-1, 1):
            for sy in (-1, 1):
                base.box((sx * 1.05, sy * 1.05, (B0 + B1) / 2), (0.24, 0.24, B1 - B0), "xm_cream")
        bell(base, 0, 0, B0 + 0.2, s=0.9)
        base.bounds(-1.3, 1.3, -1.3, 1.3, B1, B1 + 0.14, "trim_white")
        RZ0, RRISE, ROV = B1 + 0.14, 0.95, 0.18
        zp = K.hip_roof(base, 0, 0, 2.6, 2.6, RZ0, RRISE, over=ROV, t=0.14, roof="xm_roof_green", trim="trim_white",
                        soffit="xm_red_dark")
        W2 = 1.3 + ROV
        ze = RZ0 - ROV * RRISE / 1.3
        cone_snow(base, 0, 0, W2 * math.sqrt(2), ze, zp - ze, frac=0.72, sides=4, rot=45, th=0.08)
        base.cyl((0, 0, zp - 0.05), 0.05, 0.22, "xm_gold", sides=4)
        star(base, (0, 0, zp + 0.36), 0.25, 0.1, "xm_gold")
        star(lit, (0, 0, zp + 0.36), 0.28, 0.14, "lit")
        # light strings from the clock-stage corners down to four lamp posts
        h = 1.75
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = sx * 2.85, sy * 2.85
                lamp(base, lit, x, y, h=h)
                string_lights(base, lit, [(sx * 1.3, sy * 1.3, C0 + 0.05), (x, y, G + h - 0.12)], per=3, sag=0.3)
        # stage 2: benches, snowman, small pines
        ex.box((-2.2, 0.0, G + 0.42), (0.42, 1.3, 0.08), "xm_log")
        ex.box((-2.2, 0.0, G + 0.2), (0.3, 1.0, 0.4), "metal")
        snowman(ex, 1.9, 2.0, G, s=0.8, heading=-25)
        K.resident(res, (-1.35, 2.05, G), shirt="xm_red", s=0.6, detail=False)

    # ============================================================== Legendary: Evergreen Lodge
    def b_grand_lodge(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat=LOT)
        CX, CY, W, D, Z, RISE, OVER, EXT = -0.55, 0.45, 3.5, 5.0, 1.5, 7.7, 0.35, 0.35
        P0 = 0.55
        YF = CY + W / 2                       # glass gable face
        base.bounds(CX - 2.6, CX + 2.6, CY - W / 2 - 0.1, 3.05, G, P0, "xm_stone")      # plinth + front terrace
        base.bounds(CX - D / 2, CX + D / 2, CY - W / 2, CY + W / 2, P0, Z, "xm_log")    # A-frame knee walls
        zr = sgable(base, CX, CY, W, D, Z, RISE, axis="y", over=OVER, ext=EXT, t=0.3, roof="xm_roof_red",
                    fill="xm_log", trim="xm_log_dark", soffit="xm_log_dark", th=0.42, frac=0.8)
        slope = RISE / (D / 2)

        def halfw(z):
            return (D / 2) * (zr - z) / RISE
        R, at = F("front", YF, (CX, 0))
        # glazed gable: door + tall windows, balcony, upper windows, round window ringed by the big wreath
        xdoor(base, lit, R, at, 0.0, P0, w=1.1, h=2.1, mat="door_red")
        for sx in (-1, 1):
            xwin(base, lit, R, at, sx * 1.35, 1.85, 0.75, 1.9, style="cross", sill=False)
            xwin(base, lit, R, at, sx * 0.6, 4.6, 0.7, 1.45, style="cross", sill=False)
        K.round_window(base, lit, "front", YF, CX, 6.35, r=0.48, frame="trim_white")
        wreath(base, R, at, 0.0, 0.2, 6.35, rad=0.74, tube=0.17, n=14, m=4)
        for ang in (30, 70, 110, 150):
            base.ico(at(0.74 * math.cos(RAD(ang)), 0.38, 6.35 + 0.74 * math.sin(RAD(ang))), 0.08, "xm_red", sub=1)
        # timber rafters framing the glass (follow the rakes)
        for sx in (-1, 1):
            beam(base, at(sx * halfw(P0 + 0.6), 0.1, P0 + 0.6), at(0, 0.1, zr - 0.3), 0.16, 0.16, "xm_log_dark")
        base.box(at(0, 0.1, 3.25), (2 * halfw(3.25) - 0.1, 0.16, 0.14), "xm_log_dark", R)
        # balcony
        BZ = 3.3
        base.bounds(CX - 1.7, CX + 1.7, YF, YF + 0.85, BZ - 0.14, BZ, "xm_log_dark")
        for i in range(8):
            x = CX - 1.62 + i * 3.24 / 7
            base.box((x, YF + 0.8, BZ + 0.32), (0.08, 0.08, 0.64), "xm_log")
        base.bounds(CX - 1.7, CX + 1.7, YF + 0.74, YF + 0.86, BZ + 0.64, BZ + 0.74, "xm_log_dark")
        snow_box(base, CX, YF + 0.8, BZ + 0.74, 3.4, 0.14, t=0.06)
        for sx in (-1.4, 1.4):
            beam(base, (CX + sx, YF + 0.02, BZ - 0.9), (CX + sx, YF + 0.7, BZ - 0.12), 0.12, 0.12, "xm_log_dark")
        string_lights(base, lit, [(CX - 1.7, YF + 0.88, BZ + 0.66), (CX, YF + 0.88, BZ + 0.66),
                                  (CX + 1.7, YF + 0.88, BZ + 0.66)], per=3, sag=0.16)
        # light strings down both front rakes of the A-frame
        YS = CY + W / 2 + EXT + 0.1
        zt = lambda dx: zr - abs(dx) * slope - 0.45  # noqa: E731
        string_lights(base, lit, [(CX - 2.35, YS, zt(2.35)), (CX, YS, zr - 0.6), (CX + 2.35, YS, zt(2.35))], per=5,
                      sag=0.18)
        # stone chimney through the left slope
        chx, chy = CX - 1.45, CY - 0.6
        zc = zr - 1.45 * slope
        K.chimney(base, chx, chy, zc - 0.4, 10.3, w=0.8, d=0.8, mat="xm_stone", cap="stone_dark", pot=False)
        snow_box(base, chx, chy, 10.45, 0.96, 0.96, t=0.16)
        # terrace steps, lanterns
        K.porch_steps(base, CX, 3.05, P0, w=1.4, n=2, tread=0.26, mat="xm_stone", z_ground=G)
        for sx in (-1, 1):
            lamp(base, lit, CX + sx * 2.35, 2.75, h=1.3)
        # the tall star-topped pine (back-right): ornaments in Base, bulbs + star shell in stage1_lights
        TX, TY, TH, TR, NT = 2.47, -2.5, 12.5, 1.12, 6
        top = pine(base, TX, TY, G, TH, TR, tiers=NT)
        th = TH * 0.12
        Ht = (TH - th) / (1 + (NT - 1) * 0.55)
        orn = []
        for k in range(4):
            rk = TR * (1 - 0.7 * k / NT)
            zk = G + th + k * 0.55 * Ht + 0.25
            for j, ang in enumerate((60 + 50 * k, 160 + 50 * k)):
                orn.append((k, j, TX + rk * 0.86 * math.cos(RAD(ang)), TY + rk * 0.86 * math.sin(RAD(ang)), zk))
        for k, j, x, y, z in orn:
            base.box((x, y, z), (0.2, 0.2, 0.2), CAPS[(k + j) % 4], rot_xyz(x=45, z=45))
        for k in range(4):
            rk = TR * (1 - 0.7 * k / NT)
            zk = G + th + k * 0.55 * Ht + 0.2
            for ang in (110 + 40 * k, 220 + 40 * k):
                lit.box((TX + rk * 0.84 * math.cos(RAD(ang)), TY + rk * 0.84 * math.sin(RAD(ang)), zk),
                        (0.14, 0.14, 0.18), "lit")
        star(base, (TX, TY, top + 0.42), 0.48, 0.16, "xm_gold")
        star(lit, (TX, TY, top + 0.42), 0.53, 0.22, "lit")
        # stage 2: firewood stack, sled, snowman, small pines
        for j, (dy, dz) in enumerate(((-0.12, 0.11), (0.12, 0.11), (0.0, 0.31))):
            ex.cyl((CX - 2.35, 2.45 + dy, P0 + dz), 0.11, 0.6, "xm_log", sides=6, R=rot_xyz(x=-90, z=90))
        sled(ex, 3.0, 2.5, G, rz=-30)
        snowman(ex, 3.05, 0.75, G, s=0.85, heading=-30)
        pine(ex, -3.05, -2.95, G, 1.8, 0.5, tiers=2)
        K.resident(res, (CX + 0.75, YF + 0.45, BZ), shirt="xm_red", hat="xm_green", s=0.6, detail=False)

    def _warm(fn):
        """windows and bulbs glow a deeper amber: every `lit` face becomes `lit_warm` (stage1 stays one colour);
        the same remap as hac_victorian_v1._warm"""
        def g(S):
            fn(S)
            a, w = K.PIDX["lit"], K.PIDX["lit_warm"]
            for bld, meta in S.parts:
                for f in bld.bm.faces:
                    if f.material_index == a:
                        f.material_index = w
        return g

    BUILD_FN = {bid: _warm(fn) for bid, fn in {
        "xm_cocoa_stand": b_cocoa_stand, "xm_gingerbread_bakery": b_gingerbread_bakery, "xm_tree_lot": b_tree_lot,
        "xm_skate_hut": b_skate_hut, "xm_toy_workshop": b_toy_workshop, "xm_post_office": b_post_office,
        "xm_clock_tower": b_clock_tower, "xm_grand_lodge": b_grand_lodge}.items()}

    def active_specs():
        return [b for b in ALL_BUILDINGS if b[0] in BUILD_FN]

    # -------------------------------------------------------------- build / stats
    def build():
        sc, info = K.build_buildings("hac_christmas", active_specs(), BUILD_FN, palette_path=K.PALETTE_PATH)
        m = bpy.data.materials.get("lit_warm")          # render-only: keep the amber from clipping to yellow
        bs = m.node_tree.nodes.get("Principled BSDF") if m else None
        if bs and "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = 0.55
        return sc, info

    def stats(info):
        specs = active_specs()
        st, ok = K.building_stats(info, specs, tag="christmas")
        for bid, name, fam, rar, sig, hmax in specs:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            cols = sorted({ob.data.materials[p.material_index].name for ob, meta in info[bid] for p in ob.data.polygons})
            st[bid]["colours"] = cols
            for need in ("xm_snow", "glass_dark", "lit_warm", "trim_white", "xm_string"):
                assert need in cols, (bid, "missing material slot", need)
            print("[christmas] %-22s %-9s height %5.2f band %.1f-%.1f %s" % (
                bid, rar, h, lo, hi, "in band" if lo <= h <= hi else "OUT OF BAND"))
        return st, ok

    # -------------------------------------------------------------- reference: vc_painted_cottage (read-only OBJ)
    def import_reference(bid=REF_ID, path=REF_OBJ):
        """imports the exported victorian OBJ (Roblox axes) back into Blender axes as a collection `bid`; kit colours
        use this set's materials (columns 0..38 identical), victorian colours get flat materials from the victorian
        manifest palette. Read-only, nothing is written back (same method as hac_victorian_v1.import_reference)"""
        if bid in bpy.data.collections:
            return bpy.data.collections[bid]
        vpal = {c["name"]: c["hex"] for c in json.load(open(REF_MANIFEST, encoding="utf-8"))["palette"]}
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=path, forward_axis="Y", up_axis="Z")
        new = [o for o in bpy.data.objects if o not in before]
        fix = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
        for ob in new:
            ob.data.transform(fix @ ob.matrix_world)
            ob.matrix_world = Matrix.Identity(4)
        coll = bpy.data.collections.new(bid)
        for ob in new:
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
            for slot in ob.material_slots:
                nm = slot.material.name.split(".")[0] if slot.material else None
                if nm in K.PIDX and nm in bpy.data.materials:
                    slot.material = bpy.data.materials[nm]
                elif nm in vpal:
                    rgb = K.hex_rgb(vpal[nm])
                    slot.material = K.flat_material("ref_" + nm, tuple(K._srgb_to_lin(v) for v in rgb))
            ob["hac_group"] = ob.name[len(bid) + 1:].split(".")[0]
            ob["hac_rest_loc"] = list(ob.location)
        return coll

    # -------------------------------------------------------------- renders
    def stitch(paths, out_path):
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
        out.filepath_raw = out_path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return out_path

    def views(bid, path, h, res=(1000, 1200)):
        """three perspective views stitched: front-left 3/4, front-right 3/4, game camera (high 3/4, far)"""
        tiles = []
        for k, (dist, elev, az, lens, tz) in enumerate(((11.0 + h * 1.3, 18.0, -35.0, 50, h * 0.45),
                                                       (11.0 + h * 1.3, 18.0, 38.0, 50, h * 0.45),
                                                       (48.0, 45.0, -30.0, 50, h * 0.35))):
            sc = K.new_render_scene("render_view", res)
            K.tile(sc, 0, 0, 0)
            K.place_copy(sc, bid, 0, 0, 0)
            K.persp_camera(sc, (0, 0, tz), dist, elev, az, lens=lens)
            p = os.path.splitext(path)[0] + "_tmp%d.png" % k
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        return stitch(tiles, path)

    ELEV, RZ = 28.0, 32.0

    def entries():
        out = [(REF_ID, "Painted Lady Cottage\nvictorian Common (ref)")]
        for bid, name, fam, rar, sig, hmax in active_specs():
            out.append((bid, "%s\n%s" % (name, rar)))
        return out

    def lineup(path, include=None, silhouette=False, night=False, res=(4800, 1900), spacing=9.6):
        ents = entries()
        n = len(ents)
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
            w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
            sc.world = w
            sc.view_layers[0].material_override = K.flat_material("hac_sil", (0.08, 0.1, 0.14), emit=True)
        else:
            sc = K.new_render_scene("render_lineup", res, night=night)
        xs = [i * spacing for i in range(n)]
        for i, (bid, text) in enumerate(ents):
            x = xs[n - 1 - i]
            if not silhouette:
                K.tile(sc, x, 0, RZ)
            K.place_copy(sc, bid, x, 0, RZ, include)
            K.label(sc, text, x, 8.4, ELEV, 0.74, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 7.2, ELEV, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def downscale(src, dst, width):
        img = bpy.data.images.load(src, check_existing=False)
        w, h = img.size
        img.scale(width, max(1, int(round(h * width / w))))
        img.filepath_raw = dst
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    def closeups(bids, path, res=(900, 1150)):
        tiles = []
        for k, bid in enumerate(bids):
            h = LAST_STATS.get(bid, {}).get("height", 8.0)
            sc = K.new_render_scene("render_close", res)
            K.tile(sc, 0, 0, 0)
            K.place_copy(sc, bid, 0, 0, 0)
            K.persp_camera(sc, (0, 0, h * 0.45), 11.0 + h * 1.25, 24.0, -32.0, lens=50)
            p = os.path.splitext(path)[0] + "_tmp%d.png" % k
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        return stitch(tiles, path)

    def renders(tag):
        import_reference()
        p = os.path.join(EVID, "A24_lineup_%s.png" % tag)
        lineup(p)
        K.greyscale_copy(p, os.path.splitext(p)[0] + "_grey.png")
        downscale(p, os.path.splitext(p)[0] + "_800.png", 800)
        lineup(os.path.splitext(p)[0] + "_silhouette.png", silhouette=True)
        lineup(os.path.splitext(p)[0] + "_0stars.png", include={"Base"})
        lineup(os.path.splitext(p)[0] + "_dusk.png", night=True)
        ids = [b[0] for b in active_specs()]
        closeups(ids[:4], os.path.splitext(p)[0] + "_close_a.png")
        closeups(ids[4:], os.path.splitext(p)[0] + "_close_b.png")
        views("xm_grand_lodge", os.path.splitext(p)[0] + "_legendary.png", LAST_STATS["xm_grand_lodge"]["height"])
        return p

    def save_blend():
        if REF_ID in bpy.data.collections:
            for ob in list(bpy.data.collections[REF_ID].objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.collections.remove(bpy.data.collections[REF_ID])
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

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
            result["renders"] = renders(arg or "wip")
            save_blend()
            return result
        assert ok, "a building is over budget / envelope"
        K.export_set(sc, active_specs(), info, EXPORT, BUILD_JSON, "art/blender/hac_christmas_v1.py")
        convert()
        save_blend()
        if mode == "all":
            result["renders"] = renders(arg or "final")
            save_blend()
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
SNOW_NOTE = ("roof snow is ALWAYS ON for this festive set: it is the palette colour xm_snow inside each Base mesh "
             "(caps on roofs, chimneys, lamps and the letter pillar only). A toggleable snow layer would need its own "
             "object / group; see docs/m10/A24_christmas_buildings.md")
SLOTS = {"walls": ["xm_red", "xm_ginger", "xm_blue", "xm_cream", "xm_log"],
         "roof": ["xm_roof_green", "xm_roof_choc", "xm_roof_red"], "roofSnow": ["xm_snow"],
         "windows": ["glass_dark", "lit_warm"], "door": ["door_red", "door_navy", "door_green"],
         "trim": ["trim_white"], "lightString": ["xm_string", "lit_warm", "xm_red", "xm_green", "xm_gold", "xm_blue"]}


def built_ids():
    p = os.path.join(EXPORT, BUILD_JSON)
    return list(json.load(open(p, encoding="utf-8"))["buildings"])


def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked) then the christmas manifest +
    the DRAFT Luau manifest (docs/m10/drafts/ChristmasManifest.luau)"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="christmas")
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = "christmas"
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/christmas_v1/rbxmesh/*.mesh + art/export/christmas_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/christmas_v1/ (one flat folder)")
    ids = built_ids()
    m["order"] = [b[0] for b in ALL_BUILDINGS if b[0] in ids]
    m["heightBands"] = BANDS
    m["proposedWeights"] = WEIGHTS
    m["snowNote"] = SNOW_NOTE
    m["materialSlots"] = SLOTS
    for bid, b in m["buildings"].items():
        b["subset"] = "christmas"
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(os.path.dirname(LUAU), exist_ok=True)
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_christmas_v1.py from art/export/christmas_v1/manifest.json. "
                 "Do not hand-edit. DRAFT (M10 A24): move to studio/ChristmasManifest.luau when approved.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh listed in the manifest (kit check) + christmas extras: envelope, height band, slots and
    the draft Luau manifest in sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    ids = built_ids()
    assert m["format"] == FORMAT and set(m["buildings"]) == set(ids), "manifest ids"
    for bid, name, fam, rar, sig, hmax in ALL_BUILDINGS:
        if bid not in ids:
            continue
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig, bid
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        assert BANDS[rar][0] - 1e-3 <= hi[1] <= BANDS[rar][1] + 1e-3, (bid, "height band", hi[1])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert any(o["group"] == "stage1_lights" for o in b["objects"].values()), (bid, "no lights")
        base_cols = set(c for o in b["objects"].values() if o["group"] == "Base" for c in o["colours"])
        assert {"xm_snow", "glass_dark", "trim_white", "xm_string"} <= base_cols, (bid, "slots", base_cols)
        print("  %-22s %-9s height %5.2f / %4.1f  band %s" % (bid, rar, hi[1], hmax, BANDS[rar]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "docs/m10/drafts/ChristmasManifest.luau out of sync with manifest.json"
    print("[christmas] check OK: %d meshes, manifest + draft Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        MODE = _argv[0] if _argv else "stats"
        RESULT = main(MODE, _argv[1] if len(_argv) > 1 else None)
        print("[christmas] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
