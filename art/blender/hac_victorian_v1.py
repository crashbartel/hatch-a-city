"""Hatch a City - Victorian / Gothic v1 (shop egg #4, theme `victorian`, 10 vc_* buildings incl. one Celestial).
Contract: docs/FREEBUILD_PASS.md sections 0, 1, 4. Notes: docs/ART_VICTORIAN.md.

  vc_painted_cottage     Common
  vc_row_house           Common
  vc_gabled_manor        Rare
  vc_tea_parlor          Rare
  vc_widow_walk_house    Rare
  vc_turret_mansion      Legendary   (PHASE 1 piece)
  vc_clock_conservatory  Legendary
  vc_raven_tower_house   Mythic      signature victorian_mythic
  vc_moonlit_manor       Mythic      signature victorian_mythic
  vc_star_observatory    Celestial   signature victorian_celestial

Same pipeline as the Seaside set (art/blender/hac_seaside_v1.py): the SHARED kit art/blender/hac_suburban_kit.py is
imported READ-ONLY and only re-pointed at runtime (never edited): the 39 suburban palette columns are kept, victorian
columns are appended, written as art/export/victorian_v1/hac_victorian_palette.png; mesh prefix
rbxasset://HAC/victorian_v1/. Front = Blender +Y (Roblox -Z), origin bottom centre, footprint <= 7.4. No Anim parts.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_victorian_v1.py -- <mode> [tag]
Modes: stats            build + stats only
       phase1 [tag]     build, export OBJ/FBX, convert .mesh v2.00, manifest + Luau, .blend, phase-1 renders
       lineup [tag]     build + line-up (colour, _grey, _800, _silhouette, _0stars) + close-ups, no export
       all [tag]        build, export, convert + self-check, manifest + Luau, .blend, line-up + close-up renders
Plain Python 3:
  python art/blender/hac_victorian_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "victorian_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "freebuild")
BLEND = os.path.join(HERE, "hac_victorian_v1.blend")
LUAU = os.path.join(PROJ, "studio", "VictorianManifest.luau")
BUILD_JSON = "victorian_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_victorian_palette.png"
MESH_PREFIX = "rbxasset://HAC/victorian_v1/"
FORMAT = "hac-victorian-v1/1"
SB_FOURSQUARE_OBJ = os.path.join(PROJ, "art", "export", "suburban_v1", "rare", "obj", "sb_foursquare.obj")

# ------------------------------------------------------------------ palette: suburban columns 0..38 + victorian 39..
VICTORIAN_COLOURS = [
    ("vc_green",      "47795F", False),   # main siding (deep green)
    ("vc_green_dark", "305446", False),   # shutters, plinth shade, under-eaves
    ("vc_plum",       "7A4374", False),   # gable panels, tower top storey, accents
    ("vc_plum_dark",  "552D53", False),   # doors, shingle scallops
    ("vc_slate",      "4C4B63", False),   # roofs (violet slate)
    ("vc_slate_dark", "36354A", False),   # roof undersides / ridge
    ("vc_cream",      "F2E3BF", False),   # trim, columns, window frames
    ("vc_gold",       "E3AE3C", False),   # finials, cresting tips, knobs
    ("vc_iron",       "2D2A36", False),   # wrought iron cresting, fence
    ("vc_brick",      "93503F", False),   # chimneys
    ("vc_deck",       "8F8A9C", False),   # painted porch floor
    ("vc_stone",      "A69D90", False),   # plinth / foundation
    ("vc_rose",       "D0668A", False),   # flowers
    ("vc_lace",       "F1DDB8", False),   # lace-curtain panes (never lit)
    ("vc_brass",      "C9913B", False),   # observatory / clock domes, telescopes
    ("vc_brass_dark", "93652A", False),
    ("vc_mauve",      "8F6C8C", False),   # dusty mauve siding (captain's walk house)
    ("vc_night",      "56658F", False),   # twilight-blue siding (moonlit manor)
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + VICTORIAN_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.HEIGHT_LIMIT = dict(K.HEIGHT_LIMIT, Common=8.0, Rare=11.0, Legendary=15.0, Mythic=19.0, Celestial=27.0)
K.BUDGET = dict(K.BUDGET, Common=1300, Rare=1600, Legendary=2400, Mythic=3200, Celestial=4200)

ALL_BUILDINGS = [
    # id, name, family, rarity, signature, max height
    ("vc_painted_cottage", "Painted Lady Cottage", "Home", "Common", None, 8.0),
    ("vc_row_house", "Gaslight Row House", "Home", "Common", None, 8.0),
    ("vc_gabled_manor", "Gabled Manor", "Home", "Rare", None, 11.0),
    ("vc_tea_parlor", "Lace Tea Parlor", "Shop", "Rare", None, 11.0),
    ("vc_widow_walk_house", "Captain's Walk House", "Home", "Rare", None, 11.0),
    ("vc_turret_mansion", "Turret Mansion", "Home", "Legendary", None, 15.0),
    ("vc_clock_conservatory", "Clock Conservatory", "Green", "Legendary", None, 15.0),
    ("vc_raven_tower_house", "Raven Tower House", "Home", "Mythic", "victorian_mythic", 19.0),
    ("vc_moonlit_manor", "Moonlit Manor", "Home", "Mythic", "victorian_mythic", 19.0),
    ("vc_star_observatory", "Starglass Observatory", "Green", "Celestial", "victorian_celestial", 27.0),
]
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

    # -------------------------------------------------------------- local helpers (victorian pieces)
    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1 (any direction), cross-section w x h"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        L = d.length
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (L, w, h), mat, R)

    def _head(b, R, at, u, v, w, h, frame, head):
        if head == "pediment":
            hw, hh = w / 2 + 0.24, 0.32
            M = Matrix.Translation(at(u, 0.0, v + h / 2 + 0.1)) @ R.to_4x4() @ rot_xyz(x=90).to_4x4()
            b.prism([(-hw, 0.0), (hw, 0.0), (0.0, hh)], -0.24, -0.02, frame, M)   # local z = -w -> outward
        elif head == "hood":
            b.box(at(u, 0.1, v + h / 2 + 0.16), (w + 0.4, 0.22, 0.12), frame, R)

    def vwin(b, lit, side, dist, u, v, w, h, C=(0, 0), frame="vc_cream", head="pediment", pane="lit", cross=True,
             sill=False):
        """Victorian window: frame, pane, cross mullions, optional sill and pediment / hood head.
        pane: "lit" (dark glass + amber pane in stage1_lights), "lace" (cream lace curtain, never lit), "dark" (glass)"""
        R, at = facade(side, dist, C)
        b.box(at(u, 0.03, v), (w + 0.22, 0.14, h + 0.22), frame, R)
        b.box(at(u, 0.08, v), (w, 0.08, h), "vc_lace" if pane == "lace" else "glass_dark", R)
        if pane == "lit" and lit is not None:
            lit.box(at(u, 0.135, v), (w - 0.06, 0.03, h - 0.06), "lit", R)
        if cross:
            b.box(at(u, 0.16, v + h * 0.08), (w, 0.06, 0.08), frame, R)
            b.box(at(u, 0.16, v), (0.08, 0.06, h), frame, R)
        if sill:
            b.box(at(u, 0.1, v - h / 2 - 0.13), (w + 0.36, 0.22, 0.09), frame, R)
        _head(b, R, at, u, v, w, h, frame, head)

    def octwin(b, lit, cx, cy, r, sides, ang, v, w, h, pane="lit", frame="vc_cream"):
        """window on a flat face of an n-gon tower whose face normal points at `ang` degrees"""
        a = math.radians(ang)
        n = Vector((math.cos(a), math.sin(a), 0))
        Rw = Matrix.Rotation(a - math.pi / 2, 3, "Z")
        p = Vector((cx, cy, v)) + n * (r * math.cos(math.pi / sides))
        b.box(p + n * 0.03, (w + 0.2, 0.14, h + 0.2), frame, Rw)
        b.box(p + n * 0.08, (w, 0.08, h), "vc_lace" if pane == "lace" else "glass_dark", Rw)
        if pane == "lit" and lit is not None:
            lit.box(p + n * 0.135, (w - 0.06, 0.03, h - 0.06), "lit", Rw)
        b.box(p + n * 0.16, (0.07, 0.06, h), frame, Rw)

    def sdoor(b, lit, side, dist, u, z0, w=0.9, h=2.0, C=(0, 0), mat="vc_plum_dark", frame="vc_cream", glass=False):
        """door: frame, slab (or glazed door), lit transom"""
        R, at = facade(side, dist, C)
        b.box(at(u, 0.02, z0 + (h + 0.4) / 2), (w + 0.28, 0.14, h + 0.4), frame, R)
        b.box(at(u, 0.08, z0 + h / 2), (w, 0.1, h), mat, R)
        b.box(at(u, 0.08, z0 + h + 0.2), (w, 0.1, 0.26), "glass_dark", R)
        if lit is not None:
            lit.box(at(u, 0.145, z0 + h + 0.2), (w - 0.08, 0.03, 0.2), "lit", R)
            if glass:
                lit.box(at(u, 0.145, z0 + h * 0.6), (w * 0.6, 0.03, h * 0.55), "lit", R)
        b.box(at(u + w * 0.3, 0.16, z0 + h * 0.48), (0.08, 0.06, 0.08), "vc_gold", R)

    def finial(b, x, y, z, h=0.8, mat="vc_gold", ball=0.12):
        b.cyl((x, y, z), 0.06, h, mat, sides=4)
        b.ico((x, y, z + h * 0.45), ball, mat, sub=1)
        b.cone((x, y, z + h), 0.09, 0.28, mat, sides=4)

    def cresting(b, p0, p1, z, n=5, h=0.45, rail="vc_iron", tip="vc_gold"):
        """chunky wrought-iron roof cresting: a heavy rail + n+1 broad spear points (alternate gold)"""
        p0, p1 = Vector((p0[0], p0[1], z)), Vector((p1[0], p1[1], z))
        beam(b, p0 + Vector((0, 0, h * 0.3)), p1 + Vector((0, 0, h * 0.3)), 0.1, 0.1, rail)
        d = (p1 - p0)
        Rz = Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z")
        for i in range(n + 1):
            p = p0.lerp(p1, i / n)
            M = Matrix.Translation(p) @ Rz @ rot_xyz(x=90).to_4x4()
            hh = h if i % 2 == 0 else h * 0.8
            b.prism([(-0.1, 0.0), (0.1, 0.0), (0.0, hh)], -0.045, 0.045, tip if i % 2 == 0 else rail, M)

    def turned_post(b, x, y, z0, z1, mat="vc_cream", r=0.12):
        b.box((x, y, z0 + 0.12), (0.26, 0.26, 0.24), mat)
        b.cyl((x, y, z0 + 0.24), r, z1 - z0 - 0.24, mat, sides=4, rot=45)

    def bracket(b, x, y, z, s=0.35, mat="vc_cream", sgn=1):
        """triangular gingerbread bracket hanging under a beam at z (in the X-Z plane, pointing sgn*X)"""
        M = Matrix.Translation((x, y, z)) @ rot_xyz(x=90).to_4x4()
        b.prism([(0, 0), (sgn * s, 0), (0, -s)], -0.03, 0.03, mat, M)

    def iron_fence(b, x0, x1, y, z=G, h=0.75, n=6, mat="vc_iron", tip="vc_gold", axis="x"):
        if x1 - x0 < 0.2:
            return
        if axis == "x":
            b.bounds(x0, x1, y - 0.03, y + 0.03, z + h * 0.18, z + h * 0.25, mat)
            b.bounds(x0, x1, y - 0.03, y + 0.03, z + h * 0.76, z + h * 0.83, mat)
        else:
            b.bounds(y - 0.03, y + 0.03, x0, x1, z + h * 0.18, z + h * 0.25, mat)
            b.bounds(y - 0.03, y + 0.03, x0, x1, z + h * 0.76, z + h * 0.83, mat)
        for i in range(n):
            a = x0 + (x1 - x0) * i / (n - 1)
            if axis == "x":
                M = Matrix.Translation((a, y, z)) @ rot_xyz(x=90).to_4x4()
            else:
                M = Matrix.Translation((y, a, z)) @ rot_xyz(x=90, z=90).to_4x4()
            b.prism([(-0.05, 0), (0.05, 0), (0, h + 0.14)], -0.03, 0.03, tip if i % 2 == 0 else mat, M)

    def mansard(b, x0, x1, y0, y1, z, h, inset=0.55, over=0.15, mat="vc_slate", top="vc_slate_dark", curb="vc_cream"):
        """steep mansard: cream curb, sloped slate sides rising `h` with the top rectangle inset; returns top z"""
        if curb:
            b.bounds(x0 - over - 0.06, x1 + over + 0.06, y0 - over - 0.06, y1 + over + 0.06, z, z + 0.16, curb)
            z += 0.16
        A = [Vector((x0 - over, y0 - over, z)), Vector((x1 + over, y0 - over, z)), Vector((x1 + over, y1 + over, z)),
             Vector((x0 - over, y1 + over, z))]
        B = [Vector((x0 + inset, y0 + inset, z + h)), Vector((x1 - inset, y0 + inset, z + h)),
             Vector((x1 - inset, y1 - inset, z + h)), Vector((x0 + inset, y1 - inset, z + h))]
        b.ring_solid(A, B, mat, cap_a=top, cap_b=top)
        return z + h

    def pyramid(b, cx, cy, w, d, z, h, mat="vc_slate", under="vc_slate_dark"):
        bm = b.bm
        ring = [bm.verts.new((cx + sx * w / 2, cy + sy * d / 2, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        ap = bm.verts.new((cx, cy, z + h))
        b._face(list(reversed(ring)), under)
        for i in range(4):
            b._face((ring[i], ring[(i + 1) % 4], ap), mat)
        return z + h

    def sdormer(b, lit, x, y_face, z0, w=0.9, h=1.0, depth=1.0, wall="vc_cream", frame="vc_plum_dark", pane="lit",
                rise=0.5, cross=True):
        b.bounds(x - w / 2, x + w / 2, y_face - depth, y_face, z0, z0 + h, wall)
        K.gable_roof(b, x, y_face - depth / 2, depth, w, z0 + h, rise, axis="y", over=0.1, ext=0.08, t=0.1,
                     roof="vc_slate", fill=wall, trim="vc_cream", soffit="vc_slate_dark")
        vwin(b, lit, "front", y_face, 0.0, z0 + h * 0.48, w - 0.42, h - 0.38, C=(x, 0), frame=frame, head=None,
             pane=pane, cross=cross)

    def dome(b, cx, cy, z, r, mat, sides=12, stacks=3, rot=0.0, cap=None):
        """faceted hemisphere: stacked frustums + a top cone; returns the apex z"""
        for i in range(stacks):
            a0, a1 = math.pi / 2 * i / (stacks + 1), math.pi / 2 * (i + 1) / (stacks + 1)
            z0, z1 = z + r * math.sin(a0), z + r * math.sin(a1)
            b.cyl((cx, cy, z0), r * math.cos(a0), z1 - z0, mat, sides=sides, r2=r * math.cos(a1), rot=rot)
        a = math.pi / 2 * stacks / (stacks + 1)
        b.cone((cx, cy, z + r * math.sin(a)), r * math.cos(a), r * (1 - math.sin(a)), cap or mat, sides=sides, rot=rot)
        return z + r

    def _flat_shape(b, poly, c, t, mat, R=None):
        M = Matrix.Translation(Vector(c)) @ (R if R is not None else rot_xyz(x=90)).to_4x4()
        vs = b.prism(poly, -t / 2, t / 2, mat, M)
        caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
        bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def star(b, c, r, t, mat, inner=0.45, R=None):
        """5-point star slab standing up, facing +Y (front)"""
        poly = []
        for i in range(10):
            a = math.radians(90 + 36 * i)
            rr = r if i % 2 == 0 else r * inner
            poly.append((rr * math.cos(a), rr * math.sin(a)))
        _flat_shape(b, poly, c, t, mat, R)

    def crescent(b, c, r, t, mat, R=None):
        """crescent moon slab facing front, horns pointing up-right"""
        outer = [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(45, 316, 30)]
        c0 = 0.4 * r
        ri = math.hypot(r * math.cos(math.radians(45)) - c0, r * math.sin(math.radians(45)))
        a0 = math.degrees(math.atan2(-r * math.sin(math.radians(45)), r * math.cos(math.radians(45)) - c0))
        inner = [(c0 + ri * math.cos(math.radians(a0 - k * (360 + 2 * a0) / 7)),
                  ri * math.sin(math.radians(a0 - k * (360 + 2 * a0) / 7))) for k in range(1, 7)]
        _flat_shape(b, outer + inner, c, t, mat, R)

    def clock(b, side, dist, C, u, v, r=0.7, hands="vc_iron"):
        R, at = facade(side, dist, C)
        Rr = R @ rot_xyz(x=-90)
        b.cyl(at(u, -0.02, v), r + 0.12, 0.14, "vc_gold", sides=12, R=Rr)
        b.cyl(at(u, 0.1, v), r, 0.06, "vc_cream", sides=12, R=Rr)
        b.box(at(u, 0.2, v + r * 0.3), (0.08, 0.05, r * 0.6), hands, R)
        b.box(at(u + r * 0.2, 0.2, v - r * 0.12), (r * 0.45, 0.05, 0.08), hands, R @ rot_xyz(y=-30))

    def raven(b, x, y, z, s=1.0, body="vc_iron", beak="vc_gold", heading=0.0):
        """round friendly raven (side profile faces +X rotated by heading): plump body, head, gold beak + eye"""
        R = rot_xyz(z=heading)
        P = lambda dx, dy, dz: Vector((x, y, z)) + R @ Vector((dx * s, dy * s, dz * s))  # noqa: E731
        b.ico(P(0, 0, 0.25), 0.3 * s, body, sub=1, scale_=(1.3, 0.85, 0.95), R=R)
        b.ico(P(0.34, 0, 0.55), 0.2 * s, body, sub=1, R=R)
        b.cone(P(0.5, 0, 0.53), 0.08 * s, 0.24 * s, beak, sides=4, R=R @ rot_xyz(y=90))
        b.box(P(0.43, 0.15, 0.6), (0.07 * s, 0.05 * s, 0.07 * s), beak, R)
        b.box(P(0.43, -0.15, 0.6), (0.07 * s, 0.05 * s, 0.07 * s), beak, R)
        b.prism([(-0.3, 0.15), (-0.72, 0.36), (-0.62, 0.05)], -0.06 * s, 0.06 * s, body,
                Matrix.Translation(P(0, 0, 0)) @ R.to_4x4() @ rot_xyz(x=90).to_4x4() @ Matrix.Diagonal((s, s, 1, 1)))

    def lamp(b, lit, x, y, h=1.5):
        K.post_lantern(b, lit, x, y, G, h=h, mat="vc_iron")

    def table_set(b, x, y, top="vc_cream", chair="vc_plum", pot="vc_gold"):
        b.cyl((x, y, G), 0.05, 0.7, "vc_iron", sides=4)
        b.cyl((x, y, G + 0.7), 0.42, 0.06, top, sides=6)
        b.ico((x, y, G + 0.86), 0.11, pot, sub=1, scale_=(1.2, 1.2, 0.9))
        for sx in (-1, 1):
            b.bounds(x + sx * 0.62 - 0.17, x + sx * 0.62 + 0.17, y - 0.17, y + 0.17, G + 0.4, G + 0.46, chair)
            b.bounds(x + sx * 0.78 - 0.03, x + sx * 0.78 + 0.03, y - 0.17, y + 0.17, G + 0.46, G + 0.86, chair)

    # ============================================================== Common 1: Painted Lady Cottage
    def b_painted_cottage(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, WT = 0.6, 4.0
        base.bounds(-2.15, 2.15, -2.55, 0.95, G, P0, "vc_stone")
        base.bounds(-2.0, 2.0, -2.4, 0.8, P0, WT, "vc_plum")
        K.belt(base, -2.0, 2.0, -2.4, 0.8, WT - 0.08, h=0.16, out=0.05, mat="vc_cream")
        zr = K.gable_roof(base, 0, -0.8, 3.2, 4.0, WT, 2.9, axis="y", over=0.32, ext=0.3, t=0.2, roof="vc_slate",
                          fill="vc_green", trim="vc_cream", soffit="vc_slate_dark")
        K.shingle_band(base, "front", 0.8, -1.4, 1.4, WT + 0.35, WT + 0.8, C=(0, 0), mat="vc_cream", teeth=7,
                       tooth=0.16)
        vwin(base, lit, "front", 0.8, 0.0, WT + 1.45, 0.62, 0.95, head=None, frame="vc_cream", pane="lit")
        finial(base, 0, 1.12, zr - 0.12, h=0.62)
        # ground floor: big lit parlour window + door, side windows
        vwin(base, lit, "front", 0.8, -0.95, P0 + 1.35, 1.2, 1.45, head="hood", pane="lit")
        sdoor(base, lit, "front", 0.8, 0.95, P0, w=0.85, h=1.95, mat="vc_green_dark")
        vwin(base, lit, "right", 2.0, 0.2, P0 + 1.4, 0.65, 1.3, C=(0, -0.8), head="pediment", pane="lace")
        vwin(base, lit, "left", 2.0, -0.2, P0 + 1.4, 0.65, 1.3, C=(0, -0.8), head="pediment", pane="dark")
        K.chimney(base, 1.25, -1.9, WT + 0.4, 7.25, w=0.5, d=0.5, mat="vc_brick", cap="vc_stone", pot=False)
        # porch: deck, three posts, brackets, shed roof
        PY = 2.05
        base.bounds(-2.1, 2.1, 0.8, PY, G, P0, "vc_deck")
        for x in (-1.92, 0.3, 1.92):
            turned_post(base, x, PY - 0.15, P0, 2.95)
        base.bounds(-2.05, 2.05, PY - 0.27, PY - 0.03, 2.95, 3.18, "vc_cream")
        for x, s in ((-1.8, 1), (0.18, -1), (0.42, 1), (1.8, -1)):
            bracket(base, x, PY - 0.15, 2.95, s=0.3, sgn=s)
        K.shed_roof(base, -2.25, 2.25, 0.75, PY + 0.25, 3.18, 3.6, low="front", t=0.14, roof="vc_slate",
                    trim="vc_cream", soffit="vc_cream")
        base.bounds(-1.92, 0.3, PY - 0.19, PY - 0.11, P0 + 0.55, P0 + 0.64, "vc_cream")
        K.porch_steps(base, 0.95, PY, P0, w=0.9, n=1, tread=0.3, mat="vc_stone", z_ground=G)
        K.path_strip(base, 0.5, 1.4, PY + 0.3, 3.6, G)
        K.wall_lantern(base, lit, "front", 0.8, 1.6, P0 + 1.7, C=(0, 0), mat="vc_iron")
        # A16 (M10): the back was a bare plum wall: two hooded windows, the front's cream shingle band and a gable
        # window (glass only, so the stage1_lights bounds stay the same)
        for u in (-1.0, 1.0):
            vwin(base, lit, "back", 2.4, u, P0 + 1.4, 0.65, 1.3, head="hood", pane="dark", cross=False)
        K.shingle_band(base, "back", 2.4, -1.4, 1.4, WT + 0.35, WT + 0.8, C=(0, 0), mat="vc_cream", teeth=7,
                       tooth=0.16)
        vwin(base, lit, "back", 2.4, 0.0, WT + 1.45, 0.62, 0.95, head=None, pane="dark", cross=False)
        # stage 2: iron fence, rose bed, topiary
        iron_fence(ex, -3.5, 0.3, 3.35, n=7)
        iron_fence(ex, 1.6, 3.5, 3.35, n=4)
        K.flower_bed(ex, -3.2, -1.2, 2.45, 2.95, ("vc_rose", "flower_lilac"), z=G, n=3, edge="vc_stone",
                     leaf="leaf_dark")
        K.topiary_cone(ex, 2.75, 1.8, G, h=1.1, r=0.32, mat="leaf_dark", pot="vc_stone")
        K.shrub(ex, -2.75, -2.75, G, r=0.45, mat="leaf_dark", under="leaf_dark", sub=1)
        K.resident(res, (-0.6, 1.45, P0), shirt="vc_green", s=0.6, detail=False)

    # ============================================================== Common 2: Gaslight Row House
    def b_row_house(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, TOP = 0.8, 3.4, 6.0
        Y0, Y1 = -2.6, 0.6
        base.bounds(-3.4, 3.4, Y0 - 0.1, Y1 + 0.1, G, P0, "vc_stone")
        base.bounds(-3.3, 0.0, Y0, Y1, P0, TOP, "vc_plum")
        base.bounds(0.0, 3.3, Y0, Y1, P0, TOP, "vc_green")
        base.bounds(-0.13, 0.13, Y1, Y1 + 0.12, P0, TOP, "vc_cream")                  # party-wall pilaster
        K.belt(base, -3.3, 3.3, Y0, Y1, F1, h=0.14, out=0.05, mat="vc_cream")
        base.bounds(-3.45, 3.45, Y0 - 0.15, Y1 + 0.2, TOP, TOP + 0.25, "vc_cream")     # cornice
        zt = mansard(base, -3.3, 3.3, Y0, Y1, TOP + 0.25, 1.15, inset=0.5, over=0.08, curb=None)
        K.chimney(base, 0.0, -1.2, zt - 0.3, 7.65, w=0.7, d=0.5, mat="vc_brick", cap="vc_stone", pot=False)
        for sx, (wa, wb, wc, wd) in ((-1, ("lit", "lace", "lit", "dark")), (1, ("lace", "lit", "dark", "lit"))):
            cx = sx * 1.65
            dx = sx * 2.45                                                          # door towards the outside
            sdoor(base, lit, "front", Y1, dx, P0, w=0.8, h=1.95, mat="vc_plum_dark" if sx > 0 else "vc_green_dark")
            vwin(base, lit, "front", Y1, sx * 1.05, P0 + 1.3, 0.95, 1.5, head="hood", pane=wa)
            vwin(base, lit, "front", Y1, sx * 2.35, F1 + 1.3, 0.62, 1.4, head="pediment", pane=wb)
            vwin(base, lit, "front", Y1, sx * 1.05, F1 + 1.3, 0.62, 1.4, head="pediment", pane=wc)
            sdormer(base, lit, cx, Y1 + 0.02, TOP + 0.35, w=0.85, h=0.85, depth=0.9, wall="vc_cream",
                    frame="vc_plum_dark", pane=wd, rise=0.4, cross=False)
            K.porch_steps(base, dx, Y1, P0, w=0.85, n=3, tread=0.26, mat="vc_stone", z_ground=G)
            for e in (-0.47, 0.47):
                beam(base, (dx + e, Y1 + 0.85, G + 0.75), (dx + e, Y1 + 0.05, P0 + 0.75), 0.06, 0.06, "vc_iron")
        lamp(base, lit, 0.0, 2.25, h=2.0)
        # stage 2: front railings, window boxes, flower pots
        iron_fence(ex, -1.95, 1.95, 2.95, n=8)
        for sx in (-1, 1):
            K.flower_box(ex, "front", Y1, sx * 1.05, P0 + 0.36, 1.1, C=(0, 0), box="vc_cream", leaf="leaf_dark",
                         colours=("vc_rose", "flower_lilac"), n=1)
        K.resident(res, (-2.45, 1.2, G + 0.2), shirt="vc_gold", s=0.6, detail=False)

    # ============================================================== Rare 1: Gabled Manor
    def b_gabled_manor(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, F2 = 0.6, 3.2, 5.8
        base.bounds(-3.0, 3.0, -2.8, 1.4, G, P0, "vc_stone")
        base.bounds(-2.9, 2.9, -2.7, 0.4, P0, F2, "vc_green")
        for sx in (-1, 1):
            base.bounds(min(sx * 0.7, sx * 2.9), max(sx * 0.7, sx * 2.9), 0.4, 1.3, P0, F2, "vc_green")
        K.belt(base, -2.9, 2.9, -2.7, 0.4, F1, h=0.14, out=0.05, mat="vc_cream")
        for sx in (-1, 1):
            K.belt(base, min(sx * 0.7, sx * 2.9), max(sx * 0.7, sx * 2.9), 0.4, 1.3, F1, h=0.14, out=0.05,
                   mat="vc_cream")
        zm = K.gable_roof(base, 0, -1.15, 5.8, 3.1, F2, 2.3, axis="x", over=0.3, ext=0.25, t=0.2, roof="vc_slate",
                          fill="vc_plum", trim="vc_cream", soffit="vc_slate_dark")
        for sx, panes in ((-1, ("lit", "lace", "lit")), (1, ("lace", "lit", "dark"))):
            cx = sx * 1.8
            zw = K.gable_roof(base, cx, -0.7, 4.0, 2.2, F2, 2.9, axis="y", over=0.3, ext=0.3, t=0.2,
                              roof="vc_slate", fill="vc_plum", trim="vc_cream", soffit="vc_slate_dark")
            K.shingle_band(base, "front", 1.3, -0.95, 0.95, F2 + 0.3, F2 + 0.75, C=(cx, 0), mat="vc_cream", teeth=5,
                           tooth=0.15)
            vwin(base, lit, "front", 1.3, 0.0, F2 + 1.35, 0.45, 0.75, C=(cx, 0), head=None, pane=panes[2], cross=False)
            vwin(base, lit, "front", 1.3, 0.0, P0 + 1.3, 0.95, 1.5, C=(cx, 0), head="hood", pane=panes[0])
            vwin(base, lit, "front", 1.3, 0.0, F1 + 1.25, 0.8, 1.4, C=(cx, 0), head="pediment", pane=panes[1])
            finial(base, cx, 1.62, zw - 0.12, h=0.62)
        # centre: porch with a little pedimented roof, door, window above
        sdoor(base, lit, "front", 0.4, 0.0, P0, w=0.85, h=2.0, mat="vc_plum_dark")
        vwin(base, lit, "front", 0.4, 0.0, F1 + 1.25, 0.65, 1.3, head="pediment", pane="lit")
        base.bounds(-0.75, 0.75, 0.4, 2.05, G, P0, "vc_deck")
        for x in (-0.58, 0.58):
            turned_post(base, x, 1.88, P0, 2.95)
        K.gable_roof(base, 0, 1.22, 1.75, 1.45, 2.95, 0.75, axis="y", over=0.15, ext=0.12, t=0.14, roof="vc_slate",
                     fill="vc_cream", trim="vc_cream", soffit="vc_slate_dark")
        K.porch_steps(base, 0.0, 2.05, P0, w=1.0, n=1, tread=0.3, mat="vc_stone", z_ground=G)
        vwin(base, lit, "right", 2.9, -0.8, P0 + 1.3, 0.7, 1.4, C=(0, -1.15), head="pediment", pane="lit")
        K.chimney(base, 0.0, -2.05, F2, 8.9, w=0.55, d=0.55, mat="vc_brick", cap="vc_stone", pot=False)
        K.path_strip(base, -0.45, 0.45, 2.4, 3.6, G)
        lamp(base, lit, -0.8, 3.0)
        lamp(base, lit, 0.8, 3.0)
        # stage 2
        iron_fence(ex, -3.5, -1.0, 3.35, n=7)
        iron_fence(ex, 1.0, 3.5, 3.35, n=7)
        K.flower_bed(ex, -2.9, -1.0, 2.0, 2.5, ("vc_rose", "flower_lilac", "vc_rose"), z=G, n=3, edge="vc_stone",
                     leaf="leaf_dark")
        K.flower_bed(ex, 1.0, 2.9, 2.0, 2.5, ("flower_lilac", "vc_rose", "flower_lilac"), z=G, n=3, edge="vc_stone",
                     leaf="leaf_dark")
        K.topiary_cone(ex, 3.15, -2.9, G, h=1.4, r=0.38, mat="leaf_dark", pot=None)
        K.topiary_cone(ex, -3.15, -2.9, G, h=1.4, r=0.38, mat="leaf_dark", pot=None)
        K.resident(res, (0.3, 1.5, P0), shirt="vc_rose", s=0.6, detail=False)

    # ============================================================== Rare 2: Lace Tea Parlor (Shop)
    def b_tea_parlor(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, TOP = 0.3, 3.3, 6.2
        Y0, Y1 = -2.5, 0.6
        base.bounds(-2.9, 2.9, Y0 - 0.1, Y1 + 0.1, G - 0.02, P0, "vc_stone")
        base.bounds(-2.8, 2.8, Y0, Y1, P0, F1, "vc_plum")
        base.bounds(-2.8, 2.8, Y0, Y1, F1, TOP, "vc_green")
        # shopfront: bulkhead, two big lit display windows, glazed door, sign board with gold teacup
        base.bounds(-2.7, 2.7, Y1, Y1 + 0.12, P0, P0 + 0.55, "vc_plum_dark")
        for u, pane in ((-1.55, "lit"), (1.55, "lit")):
            vwin(base, lit, "front", Y1, u, P0 + 1.55, 1.6, 1.85, head=None, pane=pane)
        sdoor(base, lit, "front", Y1, 0.0, P0, w=0.95, h=2.15, mat="vc_plum_dark", glass=True)
        base.bounds(-2.95, 2.95, Y0 - 0.12, Y1 + 0.18, F1 - 0.05, F1 + 0.6, "vc_cream")       # sign band
        base.cyl((0.0, Y1 + 0.24, F1 + 0.28), 0.17, 0.06, "vc_gold", sides=8, R=rot_xyz(x=-90))
        base.box((0.0, Y1 + 0.3, F1 + 0.18), (0.46, 0.05, 0.06), "vc_gold")
        # striped awning (plum / cream) with a scalloped valance and iron brackets
        AY0, AY1, AZ0, AZ1 = Y1 + 0.2, Y1 + 1.45, F1 - 0.15, F1 - 0.75
        n = 6
        for i in range(n):
            x0 = -2.75 + 5.5 * i / n
            x1 = -2.75 + 5.5 * (i + 1) / n
            m = ("vc_plum", "vc_cream")[i % 2]
            beam(base, ((x0 + x1) / 2, AY0, AZ0), ((x0 + x1) / 2, AY1, AZ1), x1 - x0 - 0.01, 0.08, m)
            base.box(((x0 + x1) / 2, AY1 + 0.02, AZ1 - 0.15), (x1 - x0 - 0.01, 0.06, 0.3), m)
        for x in (-2.6, 2.6):
            beam(base, (x, Y1 + 0.05, AZ0 - 0.9), (x, AY1 - 0.1, AZ1 - 0.02), 0.06, 0.06, "vc_iron")
        # upper floor: oriel bay + lace / lit windows, cornice, mansard with dormers, cresting
        K.bay_window(base, lit, "front", Y1, 0.0, F1 + 0.7, w=1.8, h=1.3, depth=0.55, C=(0, 0), wall="vc_green",
                     roof="vc_slate", frame="vc_cream", base_mat="vc_cream")
        vwin(base, lit, "front", Y1, -2.0, F1 + 1.45, 0.62, 1.35, head="pediment", pane="lace")
        vwin(base, lit, "front", Y1, 2.0, F1 + 1.45, 0.62, 1.35, head="pediment", pane="lit")
        base.bounds(-2.95, 2.95, Y0 - 0.15, Y1 + 0.18, TOP, TOP + 0.25, "vc_cream")
        zt = mansard(base, -2.8, 2.8, Y0, Y1, TOP + 0.25, 1.75, inset=0.55, over=0.1, curb=None)
        for x, pane in ((-1.45, "lit"), (1.45, "lace")):
            sdormer(base, lit, x, Y1 + 0.0, TOP + 0.4, w=0.85, h=1.0, depth=1.0, wall="vc_cream", frame="vc_plum_dark",
                    pane=pane, rise=0.45)
        cresting(base, (-2.15, Y1 - 0.45), (2.15, Y1 - 0.45), zt, n=5)
        # hanging gold teapot sign at the left corner
        beam(base, (-2.8, Y1 - 0.2, F1 + 1.6), (-3.45, Y1 - 0.2, F1 + 1.6), 0.06, 0.06, "vc_iron")
        base.box((-3.3, Y1 - 0.2, F1 + 1.45), (0.03, 0.03, 0.3), "vc_iron")
        base.ico((-3.3, Y1 - 0.2, F1 + 1.1), 0.24, "vc_gold", sub=1, scale_=(1.15, 1.0, 0.85))
        base.cone((-3.08, Y1 - 0.2, F1 + 1.08), 0.06, 0.25, "vc_gold", sides=4, R=rot_xyz(y=60))
        base.ico((-3.3, Y1 - 0.2, F1 + 1.33), 0.07, "vc_gold", sub=1)
        K.wall_lantern(base, lit, "front", Y1, -0.75, P0 + 1.75, C=(0, 0), mat="vc_iron")
        K.path_strip(base, -3.5, 3.5, Y1 + 0.1, 3.5, G, mat="path_stone")
        # stage 2: bistro tables with teapots, planters
        table_set(ex, -1.65, 2.55)
        table_set(ex, 1.65, 2.55)
        for x in (-3.15, 3.15):
            ex.cyl((x, 3.15, G), 0.28, 0.4, "vc_stone", sides=6, r2=0.32)
            ex.ico((x, 3.15, G + 0.55), 0.3, "leaf_dark", sub=1)
        K.resident(res, (0.0, 1.45, P0), shirt="vc_plum", apron="vc_cream", s=0.6, detail=False)

    # ============================================================== Rare 3: Captain's Walk House
    def b_widow_walk_house(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, F2 = 0.7, 3.55, 6.3
        X0, X1, Y0, Y1 = -2.5, 2.5, -2.5, 0.9
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + 0.1, G, P0, "vc_stone")
        base.bounds(X0, X1, Y0, Y1, P0, F2, "vc_mauve")
        K.belt(base, X0, X1, Y0, Y1, F1, h=0.14, out=0.05, mat="vc_cream")
        base.bounds(X0 - 0.4, X1 + 0.4, Y0 - 0.4, Y1 + 0.4, F2, F2 + 0.25, "vc_cream")      # deep cornice
        for x in (-2.1, 0.0, 2.1):
            base.box((x, Y1 + 0.22, F2 - 0.18), (0.14, 0.38, 0.4), "vc_cream")
        zt = mansard(base, X0, X1, Y0, Y1, F2 + 0.25, 0.9, inset=0.9, over=0.32, curb=None)
        # the captain's walk: deck, iron railing, gold corner finials, lit lookout cupola
        WX0, WX1, WY0, WY1 = X0 + 0.9, X1 - 0.9, Y0 + 0.9, Y1 - 0.9
        base.bounds(WX0 - 0.05, WX1 + 0.05, WY0 - 0.05, WY1 + 0.05, zt, zt + 0.08, "vc_deck")
        zd = zt + 0.08
        for a, b2 in (((WX0, WY1), (WX1, WY1)), ((WX0, WY0), (WX1, WY0)), ((WX0, WY0), (WX0, WY1)),
                      ((WX1, WY0), (WX1, WY1))):
            beam(base, (a[0], a[1], zd + 0.55), (b2[0], b2[1], zd + 0.55), 0.08, 0.08, "vc_iron")
        for x, y in ((WX0, WY1), (WX1, WY1)):
            finial(base, x, y, zd, h=0.6)
        for x, y in ((WX0, WY0), (WX1, WY0)):
            base.box((x, y, zd + 0.3), (0.08, 0.08, 0.6), "vc_iron")
        for x in (-0.5, 0.5):
            base.box((x, WY1, zd + 0.28), (0.06, 0.06, 0.55), "vc_iron")
        CX, CY = -0.55, -0.9
        base.bounds(CX - 0.5, CX + 0.5, CY - 0.5, CY + 0.5, zd, zd + 0.95, "vc_cream")
        lit.box((CX, CY + 0.52, zd + 0.5), (0.6, 0.03, 0.55), "lit")
        lit.box((CX + 0.52, CY, zd + 0.5), (0.03, 0.6, 0.55), "lit")
        for p in ((CX, CY + 0.53, zd + 0.5, (0.07, 0.04, 0.55)), (CX + 0.53, CY, zd + 0.5, (0.04, 0.07, 0.55))):
            base.box(p[:3], p[3], "vc_cream")
        zc = pyramid(base, CX, CY, 1.25, 1.25, zd + 0.95, 0.65)
        finial(base, CX, CY, zc - 0.08, h=0.35, ball=0.09)
        # front: porch with balcony, doors, windows (green shutters upstairs)
        sdoor(base, lit, "front", Y1, 0.0, P0, w=1.1, h=2.1, mat="vc_plum_dark")
        sdoor(base, lit, "front", Y1, 0.0, F1 + 0.1, w=0.85, h=1.85, mat="vc_plum_dark", glass=True)
        base.bounds(-1.15, 1.15, Y1, 2.3, G, P0, "vc_deck")
        for x in (-1.0, 1.0):
            turned_post(base, x, 2.12, P0, 3.2)
        base.bounds(-1.2, 1.2, Y1, 2.35, 3.2, 3.42, "vc_cream")
        for x, s in ((-0.88, 1), (0.88, -1)):
            bracket(base, x, 2.12, 3.2, s=0.3, sgn=s)
        base.bounds(-1.15, 1.15, 2.25, 2.31, 3.95, 4.03, "vc_iron")                         # balcony rail
        for x in (-1.1, 1.1):
            base.box((x, 2.28, 3.68), (0.06, 0.06, 0.52), "vc_iron")
        K.porch_steps(base, 0.0, 2.3, P0, w=1.2, n=1, tread=0.32, mat="vc_stone", z_ground=G)
        for sx, (pa, pb) in ((-1, ("lit", "lace")), (1, ("lace", "lit"))):
            vwin(base, lit, "front", Y1, sx * 1.75, P0 + 1.45, 0.72, 1.6, head="hood", pane=pa)
            vwin(base, lit, "front", Y1, sx * 1.75, F1 + 1.35, 0.72, 1.5, head="hood", pane=pb)
            K.shutters(base, "front", Y1, sx * 1.75, F1 + 1.35, 0.94, 1.5, C=(0, 0), mat="vc_green_dark", rail=False)
        vwin(base, lit, "right", X1, 0.0, F1 + 1.35, 0.7, 1.45, C=(0, -0.8), head="hood", pane="lit")
        for x in (2.0,):
            K.chimney(base, x, -1.85, F2, 8.55, w=0.5, d=0.5, mat="vc_brick", cap="vc_stone", pot=False)
        K.path_strip(base, -0.5, 0.5, 2.6, 3.6, G)
        lamp(base, lit, 1.4, 3.0)
        # stage 2: fence, stone urns, brass telescope on the walk, anchor in the lawn
        iron_fence(ex, -3.5, -0.75, 3.35, n=6)
        iron_fence(ex, 0.75, 3.5, 3.35, n=6)
        for x in (-2.5, 2.5):
            ex.cyl((x, 2.3, G), 0.22, 0.5, "vc_stone", sides=6, r2=0.3)
            ex.ico((x, 2.3, G + 0.65), 0.28, "leaf_dark", sub=1)
        beam(ex, (0.55, -0.1, zd + 0.85), (1.15, 0.35, zd + 1.15), 0.14, 0.14, "vc_brass")
        for dx in (-0.12, 0.12):
            beam(ex, (0.75 + dx, -0.05 - abs(dx), zd), (0.75, 0.05, zd + 0.85), 0.04, 0.04, "vc_iron")
        K.resident(res, (0.75, -0.75, zd), shirt="vc_green", hat="vc_iron", s=0.55, detail=False)

    # ============================================================== Legendary 1: Turret Mansion (approved, phase 1)
    def b_turret_mansion(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, F2, F3 = 0.75, 3.65, 6.6, 9.95          # plinth top, floor lines, tower top storey top
        base.bounds(-3.2, 3.0, -3.2, 1.5, G, P0, "vc_stone")
        base.bounds(-2.6, 2.6, -3.1, 0.2, P0, F2, "vc_green")              # main body
        base.bounds(-3.1, -0.7, -3.1, 1.4, P0, F2, "vc_green")             # left front gable wing
        K.belt(base, -2.6, 2.6, -3.1, 0.2, F1, h=0.16, out=0.05, mat="vc_cream")
        K.belt(base, -3.1, -0.7, -3.1, 1.4, F1, h=0.16, out=0.05, mat="vc_cream")
        K.belt(base, -3.1, -0.7, -3.1, 1.4, F2 - 0.08, h=0.16, out=0.06, mat="vc_cream")
        zr = K.gable_roof(base, 0.85, -1.45, 3.5, 3.3, F2, 3.0, axis="x", over=0.32, ext=0.28, t=0.2,
                          roof="vc_slate", fill="vc_plum", trim="vc_cream", soffit="vc_slate_dark")
        cresting(base, (-0.3, -1.45), (2.7, -1.45), zr, n=5)
        zw = K.gable_roof(base, -1.9, -0.85, 4.5, 2.4, F2, 3.4, axis="y", over=0.34, ext=0.32, t=0.22,
                          roof="vc_slate", fill="vc_plum", trim="vc_cream", soffit="vc_slate_dark")
        K.shingle_band(base, "front", 1.4, -1.0, 1.0, F2 + 0.55, F2 + 1.2, C=(-1.9, 0), mat="vc_plum_dark", teeth=6,
                       tooth=0.18)
        K.round_window(base, lit, "front", 1.4, 0.0, F2 + 1.75, r=0.36, C=(-1.9, 0), frame="vc_cream")
        finial(base, -1.9, 1.62, zw - 0.1, h=0.75)
        # the tower (front right): two green storeys, cream frieze, plum belvedere, bell-cast spire
        TX0, TX1, TY0, TY1 = 0.7, 2.9, -0.8, 1.4
        TC = ((TX0 + TX1) / 2, (TY0 + TY1) / 2)
        base.bounds(TX0, TX1, TY0, TY1, P0, F2, "vc_green")
        base.bounds(TX0, TX1, TY0, TY1, F2, F3, "vc_plum")
        K.belt(base, TX0, TX1, TY0, TY1, F1, h=0.16, out=0.06, mat="vc_cream")
        base.bounds(TX0 - 0.1, TX1 + 0.1, TY0 - 0.1, TY1 + 0.1, F2 - 0.3, F2 + 0.12, "vc_cream")   # frieze
        base.bounds(TX0 - 0.14, TX1 + 0.14, TY0 - 0.14, TY1 + 0.14, F2 - 0.4, F2 - 0.3, "vc_plum_dark")
        base.bounds(TX0 - 0.28, TX1 + 0.28, TY0 - 0.28, TY1 + 0.28, F3 - 0.05, F3 + 0.12, "vc_cream")
        half = (TX1 - TX0) / 2
        r_sk0, r_sk1 = (half + 0.48) * math.sqrt(2), (half + 0.08) * math.sqrt(2)
        base.cyl((TC[0], TC[1], F3 + 0.12), r_sk0, 0.55, "vc_slate", sides=4, r2=r_sk1, rot=45, top="vc_slate")
        ZS = F3 + 0.67
        base.cone((TC[0], TC[1], ZS), r_sk1, 2.8, "vc_slate", sides=4, rot=45, under="vc_slate_dark")
        zt = ZS + 2.8
        finial(base, TC[0], TC[1], zt - 0.12, h=0.8, ball=0.14)
        vwin(base, lit, "front", TY1, 0.0, F1 + 1.4, 0.75, 1.45, C=(TC[0], 0), pane="lace")
        vwin(base, lit, "right", TX1, 0.0, F1 + 1.4, 0.75, 1.45, C=(0, TC[1]), pane="lit")
        vwin(base, lit, "front", TY1, 0.0, F2 + 1.65, 1.3, 1.75, C=(TC[0], 0), head="hood", pane="lit")
        vwin(base, lit, "right", TX1, 0.0, F2 + 1.65, 1.3, 1.75, C=(0, TC[1]), head="hood", pane="lit")
        # small round corner turret on the wing (front left), corbelled, plum witch hat
        RX, RY, RR = -2.98, 1.22, 0.52
        base.cone((RX, RY, F1 - 0.1), RR + 0.04, -1.1, "vc_cream", sides=8, rot=22.5, under="vc_cream")
        base.cyl((RX, RY, F1 - 0.12), RR, F2 + 0.7 - F1 + 0.12, "vc_green", sides=8, rot=22.5)
        for ang, pane in ((90.0, "lit"), (180.0, "lace")):
            a = math.radians(ang)
            n = Vector((math.cos(a), math.sin(a), 0))
            Rw = Matrix.Rotation(a - math.pi / 2, 3, "Z")
            pw = Vector((RX, RY, F1 + 1.55)) + n * (RR * math.cos(math.pi / 8))
            base.box(pw + n * 0.03, (0.42, 0.12, 0.95), "vc_cream", Rw)
            if pane == "lit":
                lit.box(pw + n * 0.1, (0.3, 0.04, 0.8), "lit", Rw)
            else:
                base.box(pw + n * 0.1, (0.3, 0.04, 0.8), "vc_lace", Rw)
        K.cone_roof(base, RX, RY, RR, F2 + 0.73, 2.9, mat="vc_plum", sides=8, over=0.12, trim="vc_cream", rot=22.5,
                    finial="vc_gold")
        # wing front: bay window (ground), pair of tall windows (upper)
        K.bay_window(base, lit, "front", 1.4, -0.2, P0, w=1.7, h=1.35, depth=0.6, C=(-1.9, 0), wall="vc_green",
                     roof="vc_slate", frame="vc_cream", base_mat="vc_stone")
        for u, pane in ((-0.45, "lit"), (0.45, "lace")):
            vwin(base, lit, "front", 1.4, -0.2 + u, F1 + 1.4, 0.6, 1.55, C=(-1.9, 0), head=None, pane=pane)
        base.box((-2.1, 1.48, F1 + 2.35), (1.6, 0.16, 0.12), "vc_cream")             # shared hood over the pair
        # recess (centre front): door with transom + upper window
        sdoor(base, lit, "front", 0.2, 0.0, P0, w=0.9, h=2.05, mat="vc_plum_dark")
        vwin(base, lit, "front", 0.2, 0.0, F1 + 1.4, 0.65, 1.5, C=(0, 0), head="pediment", pane="dark")
        for cx_, cy_, z0, z1 in ((2.05, -2.55, F2 + 0.5, zr + 1.0), (-2.45, -2.4, F2 + 1.0, zw + 0.55)):
            base.box((cx_, cy_, (z0 + z1) / 2), (0.55, 0.55, z1 - z0), "vc_brick")
            base.box((cx_, cy_, z1 + 0.06), (0.72, 0.72, 0.12), "vc_stone")
        # wraparound porch: deck, posts, brackets, rail, roof
        PY1 = 2.95
        base.bounds(-0.75, 3.3, 0.2, PY1, G, P0 - 0.08, "vc_stone")
        base.bounds(-0.8, 3.35, 0.2, PY1 + 0.05, P0 - 0.08, P0, "vc_deck")
        BZ = 3.2
        posts = (-0.62, 0.72, 1.95, 3.17)
        for x in posts:
            turned_post(base, x, PY1 - 0.15, P0, BZ)
        base.bounds(-0.75, 3.3, PY1 - 0.27, PY1 - 0.03, BZ, BZ + 0.26, "vc_cream")      # beam
        base.bounds(3.05, 3.29, 0.3, PY1 - 0.03, BZ, BZ + 0.26, "vc_cream")             # side beam
        for x in posts:
            for s in (-1, 1):
                if (x == posts[0] and s < 0) or (x == posts[-1] and s > 0):
                    continue
                bracket(base, x + s * 0.12, PY1 - 0.15, BZ, s=0.32, sgn=s)
        for xa, xb in ((0.72, 1.95), (1.95, 3.17)):
            base.bounds(xa, xb, PY1 - 0.19, PY1 - 0.11, P0 + 0.62, P0 + 0.72, "vc_cream")
            base.box(((xa + xb) / 2, PY1 - 0.15, P0 + 0.33), (0.06, 0.06, 0.6), "vc_cream")
        K.shed_roof(base, -0.95, 3.5, 0.15, PY1 + 0.25, BZ + 0.26, BZ + 0.7, low="front", t=0.16, roof="vc_slate",
                    trim="vc_cream", soffit="vc_cream")
        K.porch_steps(base, 0.05, PY1 + 0.05, P0, w=1.05, n=2, tread=0.28, mat="vc_stone", z_ground=G)
        K.path_strip(base, -0.45, 0.55, PY1 + 0.6, 3.6, G, mat="path_stone")
        for x in (-0.75, 0.85):
            lamp(base, lit, x, 3.3, h=1.45)
        # stage 2: iron fence with gold tips, topiaries, rose bed
        iron_fence(ex, -3.5, -1.0, 3.45, n=5)
        iron_fence(ex, 1.1, 3.5, 3.45, n=5)
        for x in (-2.55, 2.4):
            K.topiary_cone(ex, x, -3.0 if x > 0 else 2.6, G, h=1.3, r=0.36, mat="leaf_dark", pot="vc_stone")
        K.flower_bed(ex, -3.3, -1.4, 2.35, 2.95, ("vc_rose", "flower_lilac"), z=G, n=2, edge="vc_stone",
                     leaf="leaf_dark")
        K.resident(res, (0.75, 2.2, P0), shirt="vc_plum", hat="vc_iron", s=0.62, detail=False)

    # ============================================================== Legendary 2: Clock Conservatory (Green)
    def b_clock_conservatory(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        # glass hall (back left): stone sill, light glass walls with iron ribs, glass gable roof with iron rafters
        HX0, HX1, HY0, HY1, HT = -3.25, 0.9, -2.9, 0.2, 3.5
        base.bounds(HX0 - 0.05, HX1 + 0.05, HY0 - 0.05, HY1 + 0.05, G, 1.0, "vc_stone")
        base.bounds(HX0, HX1, HY0, HY1, 1.0, HT, "glass_light")
        for i in range(6):
            x = HX0 + (HX1 - HX0) * i / 5
            base.box((x, HY1 + 0.03, (1.0 + HT) / 2), (0.1, 0.1, HT - 1.0), "vc_iron")
        for i in range(4):
            y = HY0 + (HY1 - HY0) * i / 3
            base.box((HX0 - 0.03, y, (1.0 + HT) / 2), (0.1, 0.1, HT - 1.0), "vc_iron")
        base.bounds(HX0 - 0.06, HX1 + 0.06, HY0 - 0.06, HY1 + 0.06, HT - 0.06, HT + 0.06, "vc_iron")
        base.bounds(HX0 - 0.06, HX1 + 0.06, HY1, HY1 + 0.08, 2.25, 2.33, "vc_iron")
        for i in range(5):                                                        # warm glow behind some panes
            if i in (1, 3):
                x = HX0 + (HX1 - HX0) * (i + 0.5) / 5
                lit.box((x, HY1 + 0.02, 1.65), (0.62, 0.03, 1.0), "lit")
        zr = K.gable_roof(base, (HX0 + HX1) / 2, (HY0 + HY1) / 2, HX1 - HX0, HY1 - HY0, HT, 1.6, axis="x", over=0.15,
                          ext=0.12, t=0.12, roof="glass_light", fill="glass_light", trim="vc_iron", soffit="vc_iron")
        ym = (HY0 + HY1) / 2
        for i in range(5):
            x = HX0 + 0.2 + (HX1 - HX0 - 0.4) * i / 4
            beam(base, (x, HY1 + 0.15, HT - 0.05), (x, ym, zr + 0.04), 0.08, 0.08, "vc_iron")
        cresting(base, (HX0 + 0.1, ym), (HX1 - 0.1, ym), zr, n=6)
        # octagonal glass rotunda (front left) with a glass dome and a lantern
        RX, RY, RR = -1.2, 1.35, 1.5
        base.cyl((RX, RY, G), RR + 0.08, 0.8, "vc_stone", sides=8, rot=22.5)
        base.cyl((RX, RY, 1.0), RR, 2.6, "glass_light", sides=8, rot=22.5)
        for k in range(8):
            a = math.radians(22.5 + 45 * k)
            base.box((RX + (RR + 0.02) * math.cos(a), RY + (RR + 0.02) * math.sin(a), 2.3), (0.12, 0.12, 2.6),
                     "vc_iron", rot_xyz(z=math.degrees(a)))
        base.cyl((RX, RY, 3.6), RR + 0.12, 0.16, "vc_iron", sides=8, rot=22.5)
        for ang in (45.0, 135.0):
            a = math.radians(ang)
            lit.box((RX + RR * 0.93 * math.cos(a), RY + RR * 0.93 * math.sin(a), 1.7), (0.7, 0.04, 1.05), "lit",
                    rot_xyz(z=ang - 90))
        zd = dome(base, RX, RY, 3.76, RR + 0.05, "glass_light", sides=8, stacks=2, rot=22.5)
        base.cyl((RX, RY, zd - 0.12), 0.32, 0.55, "vc_iron", sides=6)
        lit.cyl((RX, RY, zd + 0.02), 0.26, 0.3, "lit", sides=6)
        base.cone((RX, RY, zd + 0.43), 0.42, 0.45, "vc_brass", sides=6, under="vc_iron")
        finial(base, RX, RY, zd + 0.8, h=0.45, ball=0.09)
        sdoor(base, lit, "front", RR * math.cos(math.pi / 8), 0.0, 1.0, w=0.8, h=1.75, C=(RX, RY), mat="vc_green_dark",
              frame="vc_iron", glass=True)
        K.porch_steps(base, RX, RY + RR * 0.92 + 0.08, 1.0, w=1.0, n=2, tread=0.26, mat="vc_stone", z_ground=G)
        # clock tower (front right): green shaft with cream quoins, cream clock stage, iron belfry, brass dome
        TX0, TX1, TY0, TY1 = 1.3, 3.1, -1.6, 0.2
        TCX, TCY = (TX0 + TX1) / 2, (TY0 + TY1) / 2
        base.bounds(TX0 - 0.08, TX1 + 0.08, TY0 - 0.08, TY1 + 0.08, G, 0.9, "vc_stone")
        base.bounds(TX0, TX1, TY0, TY1, 0.9, 9.0, "vc_green")
        K.corner_boards(base, TX0, TX1, TY0, TY1, 0.9, 9.0, mat="vc_cream", t=0.2, which=(1, 2, 3))
        K.belt(base, TX0, TX1, TY0, TY1, 3.6, h=0.16, out=0.06, mat="vc_cream")
        K.belt(base, TX0, TX1, TY0, TY1, 6.4, h=0.16, out=0.06, mat="vc_cream")
        sdoor(base, lit, "front", TY1, 0.0, 0.9, w=0.85, h=1.95, C=(TCX, 0), mat="vc_plum_dark")
        vwin(base, lit, "front", TY1, 0.0, 5.0, 0.55, 1.5, C=(TCX, 0), head="pediment", pane="lit")
        vwin(base, lit, "right", TX1, 0.0, 5.0, 0.55, 1.5, C=(0, TCY), head="pediment", pane="lace")
        vwin(base, lit, "front", TY1, 0.0, 7.7, 0.55, 1.2, C=(TCX, 0), head=None, pane="dark", cross=False)
        base.bounds(TX0 - 0.15, TX1 + 0.15, TY0 - 0.15, TY1 + 0.15, 9.0, 10.85, "vc_cream")
        clock(base, "front", TY1 + 0.15, (TCX, 0), 0.0, 9.92, r=0.68)
        clock(base, "right", TX1 + 0.15, (0, TCY), 0.0, 9.92, r=0.68)
        base.bounds(TX0 - 0.3, TX1 + 0.3, TY0 - 0.3, TY1 + 0.3, 10.85, 11.05, "vc_slate_dark")
        for sx in (TX0 - 0.1, TX1 + 0.1):
            for sy in (TY0 - 0.1, TY1 + 0.1):
                base.box((sx, sy, 11.55), (0.16, 0.16, 1.0), "vc_iron")
        base.cone((TCX, TCY, 11.25), 0.38, 0.55, "vc_gold", sides=8, under="vc_brass_dark")
        base.bounds(TX0 - 0.25, TX1 + 0.25, TY0 - 0.25, TY1 + 0.25, 12.05, 12.22, "vc_iron")
        zb = dome(base, TCX, TCY, 12.22, 1.0, "vc_brass", sides=8, stacks=2, rot=22.5)
        finial(base, TCX, TCY, zb - 0.06, h=0.5, ball=0.1)
        # yard: planters, palm-like little trees, path, lamps
        K.path_strip(base, RX - 0.5, RX + 0.5, RY + RR + 0.3, 3.6, G)
        lamp(base, lit, 0.15, 3.0, h=1.5)
        lamp(base, lit, -2.6, 3.0, h=1.5)
        # stage 2: fence, flower beds, small trees, topiaries
        iron_fence(ex, -3.5, -1.85, 3.4, n=4)
        iron_fence(ex, -0.55, 3.5, 3.4, n=8)
        K.flower_bed(ex, 0.5, 3.3, 1.0, 1.5, ("vc_rose", "flower_lilac", "flower_yellow", "vc_rose"), z=G, n=4,
                     edge="vc_stone", leaf="leaf_dark")
        K.small_tree(ex, 3.0, 2.55, G, h=2.4, r=0.65, mat="hedge", under="leaf_dark")
        K.topiary_cone(ex, -3.0, 2.2, G, h=1.2, r=0.32, mat="leaf_dark", pot="vc_stone")
        K.topiary_cone(ex, 0.55, 2.2, G, h=1.2, r=0.32, mat="leaf_dark", pot="vc_stone")
        K.resident(res, (-0.15, 2.6, G), shirt="vc_green", hat="vc_cream", s=0.6, detail=False)

    # ============================================================== Mythic 1: Raven Tower House
    def b_raven_tower_house(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, F2 = 0.6, 3.3, 6.0
        HX0, HX1, HY0, HY1 = -3.3, 0.4, -2.8, 0.8
        base.bounds(HX0 - 0.08, HX1, HY0 - 0.08, HY1 + 0.08, G, P0, "vc_stone")
        base.bounds(HX0, HX1, HY0, HY1, P0, F2, "vc_green")
        K.belt(base, HX0, HX1, HY0, HY1, F1, h=0.14, out=0.05, mat="vc_cream")
        hc = (HX0 + HX1) / 2
        zw = K.gable_roof(base, hc, (HY0 + HY1) / 2, HY1 - HY0, HX1 - HX0, F2, 3.1, axis="y", over=0.3, ext=0.3,
                          t=0.2, roof="vc_slate", fill="vc_plum", trim="vc_cream", soffit="vc_slate_dark")
        K.shingle_band(base, "front", HY1, -1.4, 1.4, F2 + 0.35, F2 + 0.85, C=(hc, 0), mat="vc_cream", teeth=7,
                       tooth=0.16)
        K.round_window(base, lit, "front", HY1, 0.0, F2 + 1.55, r=0.38, C=(hc, 0), frame="vc_cream")
        finial(base, hc, HY1 + 0.32, zw - 0.12, h=0.65)
        vwin(base, lit, "front", HY1, -0.75, F1 + 1.3, 0.62, 1.4, C=(hc, 0), head="pediment", pane="lit")
        vwin(base, lit, "front", HY1, 0.75, F1 + 1.3, 0.62, 1.4, C=(hc, 0), head="pediment", pane="lace")
        vwin(base, lit, "front", HY1, -0.8, P0 + 1.35, 1.0, 1.45, C=(hc, 0), head="hood", pane="lit")
        sdoor(base, lit, "front", HY1, 0.75, P0, w=0.85, h=2.0, C=(hc, 0), mat="vc_plum_dark")
        vwin(base, lit, "left", -HX0, -0.8, F1 + 1.3, 0.62, 1.3, C=(0, 0), head="pediment", pane="dark")
        K.chimney(base, -2.6, -2.2, F2, zw - 0.2, w=0.5, d=0.5, mat="vc_brick", cap="vc_stone", pot=False)
        # porch across the house front
        base.bounds(HX0, HX1, HY1, 2.1, G, P0, "vc_deck")
        for x in (HX0 + 0.15, hc + 0.2, HX1 - 0.15):
            turned_post(base, x, 1.95, P0, 2.9)
        base.bounds(HX0, HX1, 1.83, 2.07, 2.9, 3.1, "vc_cream")
        K.shed_roof(base, HX0 - 0.15, HX1 + 0.1, HY1 - 0.05, 2.3, 3.1, 3.5, low="front", t=0.14, roof="vc_slate",
                    trim="vc_cream", soffit="vc_cream")
        K.porch_steps(base, hc + 0.95, 2.1, P0, w=0.9, n=1, tread=0.3, mat="vc_stone", z_ground=G)
        # the tall slender tower: banded octagon, cream belts, lit lookout with gallery, steep spire, raven vane
        TX, TY, TR = 1.85, -0.35, 1.3
        bands = [(P0, F1, "vc_green"), (F1, F2, "vc_plum"), (F2, 8.7, "vc_green"), (8.7, 11.3, "vc_plum")]
        base.cyl((TX, TY, G), TR + 0.1, P0 - G, "vc_stone", sides=8, rot=22.5)
        for z0, z1, m in bands:
            base.cyl((TX, TY, z0), TR, z1 - z0, m, sides=8, rot=22.5)
            base.cyl((TX, TY, z1 - 0.08), TR + 0.07, 0.16, "vc_cream", sides=8, rot=22.5)
        tw = [(90, P0 + 1.35, "lit"), (0, F1 + 1.3, "lace"), (90, F1 + 1.3, "lit"), (45, F2 + 1.3, "lit"),
              (90, 8.7 + 1.3, "dark"), (0, 8.7 + 1.3, "lit")]
        for ang, v, pane in tw:
            octwin(base, lit, TX, TY, TR, 8, ang, v, 0.55, 1.3, pane=pane)
        base.cyl((TX, TY, 11.3), TR + 0.45, 0.14, "vc_deck", sides=8, rot=22.5)            # gallery floor
        base.cyl((TX, TY, 11.12), TR + 0.45, 0.18, "vc_cream", sides=8, rot=22.5, r2=TR + 0.05)
        LT = 13.0
        base.cyl((TX, TY, 11.44), TR - 0.12, LT - 11.44, "vc_cream", sides=8, rot=22.5)
        for k in range(8):                                                       # lookout lights on each face
            a = math.radians(45 * k)
            n = Vector((math.cos(a), math.sin(a), 0))
            p = Vector((TX, TY, 12.2)) + n * ((TR - 0.12) * math.cos(math.pi / 8))
            if k in (0, 1, 2, 3, 4):
                lit.box(p + n * 0.02, (0.55, 0.06, 1.1), "lit", rot_xyz(z=45 * k - 90))
        rp = [Vector((TX + (TR + 0.38) * math.cos(math.radians(22.5 + 45 * k)),
                      TY + (TR + 0.38) * math.sin(math.radians(22.5 + 45 * k)), 12.0)) for k in range(8)]
        for k in range(8):
            beam(base, rp[k], rp[(k + 1) % 8], 0.08, 0.08, "vc_iron")
            base.box(rp[k] - Vector((0, 0, 0.28)), (0.07, 0.07, 0.56), "vc_gold" if k % 2 == 0 else "vc_iron")
        base.cyl((TX, TY, LT), TR + 0.15, 0.16, "vc_cream", sides=8, rot=22.5)
        ZS = LT + 0.16
        base.cone((TX, TY, ZS), TR + 0.15, 3.25, "vc_slate", sides=8, rot=22.5, under="vc_slate_dark")
        base.cyl((TX, TY, ZS + 1.3), (TR + 0.15) * 0.6 + 0.04, 0.14, "vc_gold", sides=8, rot=22.5)
        zt = ZS + 3.25
        base.cyl((TX, TY, zt - 0.2), 0.06, 0.75, "vc_gold", sides=4)
        base.ico((TX, TY, zt + 0.1), 0.1, "vc_gold", sub=1)
        beam(base, (TX - 0.55, TY, zt + 0.42), (TX + 0.5, TY, zt + 0.42), 0.05, 0.05, "vc_gold")
        base.cone((TX + 0.5, TY, zt + 0.42), 0.1, 0.22, "vc_gold", sides=4, R=rot_xyz(y=90))
        raven(base, TX - 0.05, TY, zt + 0.47, s=0.85)
        # stage 2: fence, a second little raven on the porch roof, pumpkins? (no: roses), bench
        iron_fence(ex, -3.5, hc + 0.4, 3.4, n=6)
        iron_fence(ex, hc + 1.5, 3.5, 3.4, n=7)
        raven(ex, -2.6, 1.6, 3.42, s=0.55, heading=-20)
        K.flower_bed(ex, 0.8, 3.2, 1.6, 2.1, ("vc_rose", "flower_lilac", "vc_rose"), z=G, n=3, edge="vc_stone",
                     leaf="leaf_dark")
        K.topiary_cone(ex, 3.2, -2.9, G, h=1.3, r=0.34, mat="leaf_dark", pot=None)
        lamp(base, lit, hc + 1.75, 3.0, h=1.5)
        K.resident(res, (hc - 0.6, 1.45, P0), shirt="vc_gold", s=0.6, detail=False)

    # ============================================================== Mythic 2: Moonlit Manor
    def b_moonlit_manor(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, F2 = 0.6, 3.4, 6.2
        WX0, WX1, WY0, WY1 = -3.4, 3.4, -2.7, 0.3
        base.bounds(WX0 - 0.05, WX1 + 0.05, WY0 - 0.05, WY1 + 0.05, G, P0, "vc_stone")
        base.bounds(WX0, WX1, WY0, WY1, P0, F2, "vc_night")
        K.belt(base, WX0, WX1, WY0, WY1, F1, h=0.14, out=0.05, mat="vc_cream")
        K.corner_boards(base, WX0, WX1, WY0, WY1, P0, F2, mat="vc_cream", t=0.18, which=(2, 3))
        base.bounds(WX0 - 0.1, WX1 + 0.1, WY0 - 0.1, WY1 + 0.2, F2, F2 + 0.22, "vc_cream")
        zt = mansard(base, WX0, WX1, WY0, WY1, F2 + 0.22, 1.85, inset=0.55, over=0.05, curb=None)
        for sx in (-1, 1):
            sdormer(base, lit, sx * 2.35, WY1 - 0.05, F2 + 0.45, w=0.85, h=1.0, depth=1.0, wall="vc_cream",
                    frame="vc_plum_dark", pane="lit" if sx < 0 else "lace", rise=0.45)
            cresting(base, (sx * 1.5, WY1 - 0.55), (sx * 2.85, WY1 - 0.55), zt, n=3)
            K.chimney(base, sx * 2.9, -1.7, zt - 0.4, zt + 1.15, w=0.5, d=0.6, mat="vc_brick", cap="vc_stone",
                      pot=False)
            vwin(base, lit, "front", WY1, sx * 2.35, P0 + 1.4, 0.72, 1.55, head="pediment",
                 pane="lit" if sx < 0 else "lace")
            vwin(base, lit, "front", WY1, sx * 2.35, F1 + 1.35, 0.72, 1.45, head="pediment",
                 pane="lace" if sx < 0 else "lit")
        vwin(base, lit, "right", WX1, -0.6, P0 + 1.4, 0.7, 1.5, C=(0, -1.2), head="pediment", pane="lit")
        vwin(base, lit, "right", WX1, -0.6, F1 + 1.35, 0.7, 1.4, C=(0, -1.2), head="pediment", pane="dark")
        # the central pavilion: three storeys, cream quoins, big round moon window, tall mansard, belvedere
        PX0, PX1, PY0, PY1, PT = -1.25, 1.25, -2.1, 1.2, 10.0
        base.bounds(PX0, PX1, PY0, PY1, P0, PT, "vc_night")
        K.corner_boards(base, PX0, PX1, PY0, PY1, P0, PT, mat="vc_cream", t=0.2, which=(2, 3))
        K.belt(base, PX0, PX1, PY0, PY1, F1, h=0.16, out=0.06, mat="vc_cream")
        K.belt(base, PX0, PX1, PY0, PY1, F2 + 0.3, h=0.16, out=0.06, mat="vc_cream")
        base.bounds(PX0 - 0.15, PX1 + 0.15, PY0 - 0.15, PY1 + 0.15, PT, PT + 0.25, "vc_cream")
        for x in (-1.05, -0.35, 0.35, 1.05):
            base.box((x, PY1 + 0.08, PT - 0.15), (0.14, 0.2, 0.3), "vc_cream")
        sdoor(base, lit, "front", PY1, 0.0, P0, w=1.15, h=2.15, mat="vc_green_dark")
        vwin(base, lit, "front", PY1, 0.0, F1 + 1.4, 0.95, 1.6, head="pediment", pane="lit")
        MV, MR = 8.3, 0.95                                                    # the moon window
        R, at = facade("front", PY1, (0, 0))
        Rr = R @ rot_xyz(x=-90)
        base.cyl(at(0, -0.03, MV), MR + 0.24, 0.12, "vc_gold", sides=16, R=Rr)
        base.cyl(at(0, 0.05, MV), MR + 0.1, 0.1, "vc_cream", sides=16, R=Rr)
        base.cyl(at(0, 0.1, MV), MR, 0.06, "glass_dark", sides=16, R=Rr)
        lit.cyl(at(0, 0.14, MV), MR - 0.05, 0.03, "lit", sides=16, R=Rr)
        base.box(at(0, 0.2, MV), (2 * MR, 0.06, 0.08), "vc_cream", R)
        base.box(at(0, 0.2, MV), (0.08, 0.06, 2 * MR), "vc_cream", R)
        crescent(base, at(-0.32, 0.26, MV + 0.3), 0.3, 0.06, "vc_gold", R=R @ rot_xyz(x=90))
        zp = mansard(base, PX0, PX1, PY0, PY1, PT + 0.25, 2.9, inset=0.45, over=0.12, curb=None)
        sdormer(base, lit, 0.0, PY1 + 0.05, PT + 0.6, w=0.9, h=1.2, depth=1.1, wall="vc_cream", frame="vc_plum_dark",
                pane="lit", rise=0.5)
        for a, b2 in (((PX0 + 0.33, PY1 - 0.33), (PX1 - 0.33, PY1 - 0.33)),
                      ((PX1 - 0.33, PY0 + 0.33), (PX1 - 0.33, PY1 - 0.33)),
                      ((PX0 + 0.33, PY0 + 0.33), (PX0 + 0.33, PY1 - 0.33))):
            cresting(base, a, b2, zp, n=4)
        for x, y in ((PX0 + 0.33, PY1 - 0.33), (PX1 - 0.33, PY1 - 0.33)):
            finial(base, x, y, zp, h=0.65)
        # belvedere lantern + small brass dome + crescent-moon finial
        BY = (PY0 + PY1) / 2
        base.bounds(-0.5, 0.5, BY - 0.5, BY + 0.5, zp, zp + 1.0, "vc_cream")
        lit.box((0, BY + 0.52, zp + 0.52), (0.6, 0.03, 0.62), "lit")
        lit.box((0.52, BY, zp + 0.52), (0.03, 0.6, 0.62), "lit")
        base.box((0, BY + 0.54, zp + 0.52), (0.07, 0.04, 0.62), "vc_cream")
        base.box((0.54, BY, zp + 0.52), (0.04, 0.07, 0.62), "vc_cream")
        base.bounds(-0.62, 0.62, BY - 0.62, BY + 0.62, zp + 1.0, zp + 1.12, "vc_slate_dark")
        zd = dome(base, 0, BY, zp + 1.12, 0.6, "vc_brass", sides=8, stacks=2, rot=22.5)
        base.cyl((0, BY, zd - 0.05), 0.06, 1.35, "vc_gold", sides=4)
        crescent(base, (0, BY, zd + 1.8), 0.55, 0.14, "vc_gold")
        # portico across the pavilion front: paired posts, flat roof with balustrade
        base.bounds(PX0 - 0.15, PX1 + 0.15, PY1, 2.55, G, P0, "vc_deck")
        for x in (-1.3, -1.0, 1.0, 1.3):
            turned_post(base, x, 2.4, P0, 3.1, r=0.1)
        base.bounds(PX0 - 0.2, PX1 + 0.2, PY1, 2.62, 3.1, 3.38, "vc_cream")
        base.bounds(PX0 - 0.15, PX1 + 0.15, 2.5, 2.56, 3.85, 3.93, "vc_iron")
        for x in (-1.3, -0.45, 0.45, 1.3):
            finial(base, x, 2.53, 3.38, h=0.45, ball=0.08)
        K.porch_steps(base, 0.0, 2.55, P0, w=1.4, n=1, tread=0.32, mat="vc_stone", z_ground=G)
        K.path_strip(base, -0.55, 0.55, 2.9, 3.6, G)
        lamp(base, lit, -1.0, 3.15, h=1.6)
        lamp(base, lit, 1.0, 3.15, h=1.6)
        # stage 2: fence, topiaries, lilac beds
        iron_fence(ex, -3.5, -1.3, 3.4, n=6)
        iron_fence(ex, 1.3, 3.5, 3.4, n=6)
        K.flower_bed(ex, -3.3, -1.7, 1.0, 1.5, ("flower_lilac", "vc_rose", "flower_lilac"), z=G, n=3, edge="vc_stone",
                     leaf="leaf_dark")
        K.flower_bed(ex, 1.7, 3.3, 1.0, 1.5, ("vc_rose", "flower_lilac", "vc_rose"), z=G, n=3, edge="vc_stone",
                     leaf="leaf_dark")
        for sx in (-1, 1):
            K.topiary_cone(ex, sx * 1.75, 2.45, G, h=1.15, r=0.3, mat="leaf_dark", pot="vc_stone")
        K.resident(res, (0.55, 1.8, P0), shirt="vc_green", hat="vc_iron", s=0.6, detail=False)

    # ============================================================== Celestial: Starglass Observatory
    def b_star_observatory(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="lawn")
        P0, F1, F2 = 0.6, 3.4, 6.2
        WX0, WX1, WY0, WY1 = -3.15, 3.15, -2.7, 0.2
        base.bounds(WX0 - 0.05, WX1 + 0.05, WY0 - 0.05, WY1 + 0.05, G, P0, "vc_stone")
        base.bounds(WX0, WX1, WY0, WY1, P0, F2, "vc_green")
        K.belt(base, WX0, WX1, WY0, WY1, F1, h=0.14, out=0.05, mat="vc_cream")
        base.bounds(WX0 - 0.1, WX1 + 0.1, WY0 - 0.1, WY1 + 0.15, F2, F2 + 0.22, "vc_cream")
        zt = mansard(base, WX0, WX1, WY0, WY1, F2 + 0.22, 1.7, inset=0.55, over=0.05, curb=None)
        for sx in (-1, 1):
            sdormer(base, lit, sx * 2.05, WY1 - 0.05, F2 + 0.45, w=0.8, h=0.95, depth=1.0, wall="vc_cream",
                    frame="vc_plum_dark", pane="lit" if sx > 0 else "lace", rise=0.42)
            vwin(base, lit, "front", WY1, sx * 2.05, P0 + 1.4, 0.72, 1.55, head="pediment",
                 pane="lit" if sx < 0 else "lace")
            vwin(base, lit, "front", WY1, sx * 2.05, F1 + 1.35, 0.72, 1.45, head="pediment",
                 pane="lace" if sx < 0 else "lit")
            # corner turrets with plum witch hats and gold finials
            cx = sx * 3.05
            base.cyl((cx, 0.15, P0), 0.5, F2 + 0.9 - P0, "vc_plum", sides=8, rot=22.5)
            base.cyl((cx, 0.15, F2 - 0.1), 0.57, 0.18, "vc_cream", sides=8, rot=22.5)
            octwin(base, lit, cx, 0.15, 0.5, 8, 90, F1 + 1.35, 0.32, 1.0, pane="lit")
            K.cone_roof(base, cx, 0.15, 0.5, F2 + 0.9, 2.4, mat="vc_plum", sides=8, over=0.1, trim="vc_cream",
                        rot=22.5, finial="vc_gold")
        vwin(base, lit, "right", WX1, -0.8, P0 + 1.4, 0.7, 1.5, C=(0, -1.25), head="pediment", pane="lit")
        vwin(base, lit, "right", WX1, -0.8, F1 + 1.35, 0.7, 1.4, C=(0, -1.25), head="pediment", pane="dark")
        # central tower: four plum storeys with cream belts, lit windows, portico at the foot
        TX0, TX1, TY0, TY1, TT = -1.35, 1.35, -1.6, 1.1, 14.0
        base.bounds(TX0, TX1, TY0, TY1, P0, TT, "vc_plum")
        K.corner_boards(base, TX0, TX1, TY0, TY1, P0, TT, mat="vc_cream", t=0.2, which=(1, 2, 3))
        for z in (F1, F2 + 0.2, 10.0):
            K.belt(base, TX0, TX1, TY0, TY1, z, h=0.16, out=0.06, mat="vc_cream")
        sdoor(base, lit, "front", TY1, 0.0, P0, w=1.1, h=2.1, mat="vc_green_dark")
        for v, pane, w in ((F1 + 1.4, "lit", 0.9), (F2 + 2.0, "lace", 0.85), (10.0 + 1.9, "lit", 1.0)):
            vwin(base, lit, "front", TY1, 0.0, v, w, 1.6, head="pediment", pane=pane)
        vwin(base, lit, "right", TX1, 0.0, F2 + 2.0, 0.75, 1.5, C=(0, (TY0 + TY1) / 2), head="pediment", pane="lit")
        vwin(base, lit, "right", TX1, 0.0, 10.0 + 1.9, 0.75, 1.5, C=(0, (TY0 + TY1) / 2), head="pediment",
             pane="dark")
        star(base, (0.0, TY1 + 0.12, 10.0 - 0.6), 0.36, 0.08, "vc_gold")
        # portico
        base.bounds(TX0 - 0.1, TX1 + 0.1, TY1, 2.55, G, P0, "vc_deck")
        for x in (-1.3, -0.5, 0.5, 1.3):
            turned_post(base, x, 2.4, P0, 3.1, r=0.11)
        K.gable_roof(base, 0, (TY1 + 2.6) / 2, 2.6 - TY1 + 0.1, 2.9, 3.1, 0.85, axis="y", over=0.15, ext=0.1, t=0.16,
                     roof="vc_slate", fill="vc_cream", trim="vc_cream", soffit="vc_slate_dark")
        star(base, (0.0, 2.72, 3.45), 0.22, 0.06, "vc_gold")
        K.porch_steps(base, 0.0, 2.55, P0, w=1.6, n=1, tread=0.32, mat="vc_stone", z_ground=G)
        # gallery, lit drum, brass dome with slit and telescope, star mast
        TCX, TCY = 0.0, (TY0 + TY1) / 2
        base.bounds(TX0 - 0.25, TX1 + 0.25, TY0 - 0.25, TY1 + 0.25, TT, TT + 0.22, "vc_cream")
        gp = [Vector((TCX + sx * 1.55, TCY + sy * 1.55, TT + 0.75)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k in range(4):
            beam(base, gp[k], gp[(k + 1) % 4], 0.08, 0.08, "vc_iron")
            finial(base, gp[k].x, gp[k].y, TT + 0.22, h=0.7, ball=0.1)
        DZ0, DZ1, DR = TT + 0.22, TT + 2.5, 1.22
        base.cyl((TCX, TCY, DZ0), DR, DZ1 - DZ0, "vc_cream", sides=12)
        for k in range(12):
            a = math.radians(15 + 30 * k)
            n = Vector((math.cos(a), math.sin(a), 0))
            p = Vector((TCX, TCY, (DZ0 + DZ1) / 2 + 0.05)) + n * (DR * math.cos(math.pi / 12))
            if k % 2 == 0:
                base.box(p + n * 0.03, (0.36, 0.06, 1.35), "vc_plum_dark", rot_xyz(z=15 + 30 * k - 90))
                if k in (2, 4, 6, 0, 10):
                    lit.box(p + n * 0.07, (0.26, 0.04, 1.2), "lit", rot_xyz(z=15 + 30 * k - 90))
        base.cyl((TCX, TCY, DZ1), DR + 0.14, 0.2, "vc_gold", sides=12)
        zd = dome(base, TCX, TCY, DZ1 + 0.2, DR + 0.12, "vc_brass", sides=12, stacks=3)
        for t in (0.25, 0.5, 0.72):                                                # dark observing slit
            a = math.pi / 2 * t
            p = Vector((TCX, TCY + (DR + 0.12) * math.cos(a), DZ1 + 0.2 + (DR + 0.12) * math.sin(a)))
            base.box(p, (0.34, 0.12, 0.5), "vc_iron", rot_xyz(x=-math.degrees(a)))
        beam(base, (TCX + 0.15, TCY + 0.6, DZ1 + 1.0), (TCX + 0.85, TCY + 1.75, DZ1 + 2.1), 0.3, 0.3, "vc_brass")
        beam(base, (TCX + 0.82, TCY + 1.7, DZ1 + 2.05), (TCX + 0.92, TCY + 1.86, DZ1 + 2.2), 0.38, 0.38,
             "vc_brass_dark")
        MZ = zd - 0.1
        base.cyl((TCX, TCY, MZ), 0.09, 3.0, "vc_gold", sides=6)
        base.ico((TCX, TCY, MZ + 0.35), 0.2, "vc_gold", sub=1)
        for s, z in ((-1, MZ + 1.4), (1, MZ + 2.0)):                               # two little "planets"
            beam(base, (TCX, TCY, z), (TCX + s * 0.6, TCY, z), 0.04, 0.04, "vc_gold")
            base.ico((TCX + s * 0.66, TCY, z), 0.14, "vc_brass" if s < 0 else "vc_plum", sub=1)
        star(base, (TCX, TCY, MZ + 3.95), 1.2, 0.24, "flower_yellow", inner=0.45)
        star(base, (TCX, TCY, MZ + 3.95), 1.2, 0.24, "flower_yellow", inner=0.45, R=rot_xyz(x=90, z=90))
        # yard: path, lamps
        K.path_strip(base, -0.6, 0.6, 2.9, 3.6, G)
        lamp(base, lit, -1.2, 3.1, h=1.6)
        lamp(base, lit, 1.2, 3.1, h=1.6)
        # stage 2: fence, garden telescope on a tripod, flower beds, topiaries
        iron_fence(ex, -3.5, -1.45, 3.45, n=6)
        iron_fence(ex, 1.45, 3.5, 3.45, n=6)
        tx, ty = 2.45, 2.0
        for a in (0, 120, 240):
            r = math.radians(a)
            beam(ex, (tx + 0.35 * math.cos(r), ty + 0.35 * math.sin(r), G), (tx, ty, G + 1.0), 0.05, 0.05, "vc_iron")
        beam(ex, (tx - 0.35, ty - 0.25, G + 0.85), (tx + 0.35, ty + 0.3, G + 1.35), 0.18, 0.18, "vc_brass")
        K.flower_bed(ex, -3.3, -1.7, 1.0, 1.55, ("flower_lilac", "flower_yellow", "vc_rose"), z=G, n=3,
                     edge="vc_stone", leaf="leaf_dark")
        for x in (-1.85, 1.85):
            K.topiary_cone(ex, x, 2.55, G, h=1.2, r=0.32, mat="leaf_dark", pot="vc_stone")
        K.resident(res, (0.7, 1.75, P0), shirt="vc_plum", hat="vc_brass", s=0.6, detail=False)

    def _warm(fn):
        """windows glow a deeper amber: every `lit` face becomes `lit_warm` (stage1 stays one colour)"""
        def g(S):
            fn(S)
            a, w = K.PIDX["lit"], K.PIDX["lit_warm"]
            for bld, meta in S.parts:
                for f in bld.bm.faces:
                    if f.material_index == a:
                        f.material_index = w
        return g

    BUILD_FN = {bid: _warm(fn) for bid, fn in {
        "vc_painted_cottage": b_painted_cottage, "vc_row_house": b_row_house, "vc_gabled_manor": b_gabled_manor,
        "vc_tea_parlor": b_tea_parlor, "vc_widow_walk_house": b_widow_walk_house,
        "vc_turret_mansion": b_turret_mansion, "vc_clock_conservatory": b_clock_conservatory,
        "vc_raven_tower_house": b_raven_tower_house, "vc_moonlit_manor": b_moonlit_manor,
        "vc_star_observatory": b_star_observatory}.items()}

    def active_specs():
        return [b for b in ALL_BUILDINGS if b[0] in BUILD_FN]

    # -------------------------------------------------------------- build / stats
    def build():
        sc, info = K.build_buildings("hac_victorian", active_specs(), BUILD_FN, palette_path=K.PALETTE_PATH)
        m = bpy.data.materials.get("lit_warm")          # render-only: keep the amber from clipping to yellow
        bs = m.node_tree.nodes.get("Principled BSDF") if m else None
        if bs and "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = 0.55
        return sc, info

    def stats(info):
        specs = active_specs()
        st, ok = K.building_stats(info, specs, tag="victorian")
        for bid, name, fam, rar, sig, hmax in specs:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            print("[victorian] %-22s %-9s height %5.2f band %.1f-%.1f %s" % (
                bid, rar, h, lo, hi, "in band" if lo <= h <= hi else "OUT OF BAND"))
        return st, ok

    # -------------------------------------------------------------- reference: sb_foursquare (read-only OBJ import)
    def import_reference(bid="sb_foursquare", path=SB_FOURSQUARE_OBJ):
        """imports the exported suburban OBJ (Roblox axes) back into Blender axes as a collection `bid`, with this
        set's palette materials (suburban columns 0..38 are identical); read-only, nothing is written back"""
        if bid in bpy.data.collections:
            return bpy.data.collections[bid]
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=path, forward_axis="Y", up_axis="Z")       # raw file coordinates
        new = [o for o in bpy.data.objects if o not in before]
        fix = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # Roblox (x, y, z) -> Blender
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
                if nm in bpy.data.materials and nm in K.PIDX:
                    slot.material = bpy.data.materials[nm]
            grp = ob.name[len(bid) + 1:].split(".")[0]
            ob["hac_group"] = grp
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

    def scale_pair(path, entries, res=(2000, 1500), elev=28.0, rz=32.0, spacing=9.6, grey=True):
        sc = K.new_render_scene("render_pair", res)
        n = len(entries)
        xs = [i * spacing for i in range(n)]
        for i, (bid, text) in enumerate(entries):
            x = xs[n - 1 - i]
            K.tile(sc, x, 0, rz)
            K.place_copy(sc, bid, x, 0, rz)
            K.label(sc, text, x, 8.4, elev, 0.7, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 5.6, elev, spacing * n + 6.0)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        if grey:
            K.greyscale_copy(path, os.path.splitext(path)[0] + "_grey.png")
        return path

    def phase1_renders(st, tag):
        bid = "vc_turret_mansion"
        import_reference()
        out = {}
        out["alone"] = views(bid, os.path.join(EVID, "art_victorian_%s.png" % tag), st[bid]["height"])
        out["scale"] = scale_pair(os.path.join(EVID, "art_victorian_%s_scale.png" % tag),
                                  [("sb_foursquare", "Craftsman Foursquare\nsuburban Rare"),
                                   (bid, "Turret Mansion\nvictorian Legendary")])
        return out

    ELEV, RZ = 28.0, 32.0

    def lineup(path, include=None, silhouette=False, res=(4800, 2100), spacing=9.6):
        specs = active_specs()
        n = len(specs)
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
            dark = K.flat_material("hac_sil", (0.08, 0.1, 0.14), emit=True)
            sc.view_layers[0].material_override = dark
        else:
            sc = K.new_render_scene("render_lineup", res)
        xs = [i * spacing for i in range(n)]
        for i, (bid, name, fam, rar, sig, hmax) in enumerate(specs):
            x = xs[n - 1 - i]
            if not silhouette:
                K.tile(sc, x, 0, RZ)
            K.place_copy(sc, bid, x, 0, RZ, include)
            K.label(sc, name + "\n" + rar, x, 8.4, ELEV, 0.78, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 10.0, ELEV, spacing * n + 1.5)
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
            h = LAST_STATS.get(bid, {}).get("height", 10.0)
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
        p = os.path.join(EVID, "art_victorian_lineup_%s.png" % tag)
        lineup(p)
        K.greyscale_copy(p, os.path.splitext(p)[0] + "_grey.png")
        downscale(p, os.path.splitext(p)[0] + "_800.png", 800)
        lineup(os.path.splitext(p)[0] + "_silhouette.png", silhouette=True)
        lineup(os.path.splitext(p)[0] + "_0stars.png", include={"Base"})
        ids = [b[0] for b in active_specs()]
        closeups(ids[:5], os.path.join(EVID, "art_victorian_close_a_%s.png" % tag))
        closeups(ids[5:], os.path.join(EVID, "art_victorian_close_b_%s.png" % tag))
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
        if mode == "preview":
            result["renders"] = phase1_renders(st, arg or "phase1_wip")
            return result
        if mode == "lineup":
            result["renders"] = renders(arg or "wip")
            return result
        assert ok, "a building is over budget / envelope"
        K.export_set(sc, active_specs(), info, EXPORT, BUILD_JSON, "art/blender/hac_victorian_v1.py")
        convert()
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        if mode == "phase1":
            result["renders"] = phase1_renders(st, arg or "phase1")
        if mode == "all":
            result["renders"] = renders(arg or "final")
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
SIG_NOTE = ("theme signature (victorian_mythic / victorian_celestial, worker 21 parametric effect): NO Anim parts on "
            "purpose, as in the Seaside set.")


def built_ids():
    p = os.path.join(EXPORT, BUILD_JSON)
    return list(json.load(open(p, encoding="utf-8"))["buildings"])


def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked) then the victorian manifest +
    studio/VictorianManifest.luau"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="victorian")
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = "victorian"
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/victorian_v1/rbxmesh/*.mesh + art/export/victorian_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/victorian_v1/ (one flat folder)")
    ids = built_ids()
    m["order"] = [b[0] for b in ALL_BUILDINGS if b[0] in ids]
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = "victorian"
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
        if b.get("signature"):
            b["signatureNote"] = SIG_NOTE
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_victorian_v1.py from art/export/victorian_v1/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh listed in the manifest (kit check) + victorian extras: envelope, height band, palette and
    Luau manifest in sync"""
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
        print("  %-22s %-9s height %5.2f / %4.1f  band %s" % (bid, rar, hi[1], hmax, BANDS[rar]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/VictorianManifest.luau out of sync with manifest.json"
    print("[victorian] check OK: %d meshes, manifest + Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        MODE = _argv[0] if _argv else "stats"
        RESULT = main(MODE, _argv[1] if len(_argv) > 1 else None)
        print("[victorian] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
