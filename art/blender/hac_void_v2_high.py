"""Hatch a City - Void set v2, part 2 (worker B74, M13 Part 3 Phase B): the four high-rarity Void buildings.
Report: docs/m13/B74_void_high_art.md. Contract: docs/M13_PART3_CONTRACT.md section 4B.

  void_orrery_tower          Orrery Tower          Home   Mythic     slender star-keeper's tower, brass orrery on top
  void_nebula_conservatory   Nebula Conservatory   Green  Mythic     glass-and-brass greenhouse, glowing teal / violet
  void_eclipse_observatory   Eclipse Observatory   Green  Celestial  rotunda observatory in a night garden, eclipse crown
  void_constellation_palace  Constellation Palace  Home   Celestial  many-spired palace, gold constellation lines

ORDINARY one-template buildings in the free-build theme form (docs/ART_VICTORIAN.md, studio/ImportVictorian.luau):
per building <id>_Base, <id>_stage1_lights (+ <id>_stage1_lights_teal / _violet: more glowing parts, each object ONE
emissive colour, all in the stage1_lights group), <id>_stage2_extras, <id>_stage3_resident. No Anim parts (the
Mythic / Celestial reveal and placement moment are code: the theme-signature path needs no named parts or motion file).
Envelope: footprint <= 7.4 (lot 7.2), Mythic <= 19 studs / 3,200 tris, Celestial <= 27 studs / 4,200 tris, <= 10 parts.

Pipeline = hac_victorian_v1.py: the SHARED kit art/blender/hac_suburban_kit.py is imported READ-ONLY and re-pointed at
runtime (never edited): the 39 suburban palette columns are kept, 24 void columns appended (the Void style of
hac_void_v1.py: midnight indigo, violet, gold, brass; warm `lit` windows), written as
art/export/void_v2/hac_void_v2_high_palette.png; mesh prefix rbxasset://HAC/void_v2/. The set folder void_v2 is shared
with B73 (hac_void_v2_legendary.py): every file here starts with a building id or carries "high" in its name.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_void_v2_high.py -- <mode>
Modes: stats    build + stats + envelope checks
       renders  build + renders -> evidence/2026-11-18/m13p3b/B74_*.png (no export)
       export   build, OBJ / FBX, .mesh v2.00 + manifest_high.json + B74_scratch/VoidHighManifest.luau, .blend
       all      export + renders
Plain Python 3:
  python art/blender/hac_void_v2_high.py --check    re-read every .mesh and re-assert budgets / winding / UVs / Luau
"""
import os, sys, json, math, random, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "void_v2")
EVID = os.path.join(PROJ, "evidence", "2026-11-18", "m13p3b")
BLEND = os.path.join(HERE, "hac_void_v2_high.blend")
SCRATCH = os.path.join(PROJ, "B74_scratch")
LUAU = os.path.join(SCRATCH, "VoidHighManifest.luau")
BUILD_JSON = "void_v2_high_build.json"
MANIFEST = "manifest_high.json"
PALETTE_FILE = "hac_void_v2_high_palette.png"
MESH_PREFIX = "rbxasset://HAC/void_v2/"
FORMAT = "hac-void-v2-high/1"
GENERATOR = "art/blender/hac_void_v2_high.py"
# reference art (read only, renders only): the Void Legendary (B63) for scale
REF_DIR = os.path.join(PROJ, "art", "export", "void_v1")
REF_COTTAGE_FULL = os.path.join(REF_DIR, "obj", "void_stargazer_cottage_full.obj")
REF_COTTAGE = os.path.join(REF_DIR, "obj", "void_stargazer_cottage.obj")
REF_PAL = os.path.join(REF_DIR, "hac_void_palette.png")

# ------------------------------------------------------------------ palette: suburban columns 0..38 + void 39..62
# emissive columns first (39, 40): the night-glow texture route samples the light mesh UVs inside a centred disc
VOID_COLOURS = [
    ("vd_glow_teal",    "56E6D2", True),    # glowing teal glass / plants (stage1_lights_teal, Neon)
    ("vd_glow_violet",  "B77CFF", True),    # glowing violet glass / blooms (stage1_lights_violet, Neon)
    ("vd_stone",        "BDB6CC", False),   # lavender stone (B63)
    ("vd_stone_dark",   "8A84A6", False),
    ("vd_wall",         "5E58B8", False),   # indigo walls (B63)
    ("vd_wall_dark",    "433E92", False),
    ("vd_violet",       "7B4BC4", False),   # violet (B63 egg lid)
    ("vd_violet_dark",  "553290", False),
    ("vd_roof",         "263372", False),   # midnight roofs (B63)
    ("vd_roof_light",   "3A4C98", False),
    ("vd_roof_dark",    "1B2453", False),
    ("vd_gold",         "F2C14E", False),   # stars, rings, finials (B63)
    ("vd_brass",        "D69B3A", False),
    ("vd_brass_dark",   "8F6024", False),
    ("vd_iron",         "3B3F55", False),
    ("vd_cream",        "EFE3CF", False),   # frames (never white: the ground is snow)
    ("vd_door",         "B5703F", False),
    ("vd_leaf",         "4C8F6A", False),
    ("vd_leaf_night",   "2F5E57", False),   # night-garden hedges, plant silhouettes on the glowing glass
    ("vd_glass",        "A8C4E6", False),   # pale glass (under the glow shells: shows at 0 stars)
    ("vd_eclipse",      "151633", False),   # the eclipse disc, the observing slit
    ("vd_star_pale",    "FFE9A8", False),
    ("vd_plant_teal",   "3FB7A6", False),   # plant leaves (opaque)
    ("vd_plant_violet", "9A5CD6", False),
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + VOID_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.HEIGHT_LIMIT = dict(K.HEIGHT_LIMIT, Mythic=19.0, Celestial=27.0)
K.BUDGET = dict(K.BUDGET, Mythic=3200, Celestial=4200)
assert abs(K.scale() - 1.0) < 1e-9

# id, name, family, rarity, signature, max height  (signature: the "<theme>_<rarity>" convention of Buildings.luau)
BUILDINGS = [
    ("void_orrery_tower", "Orrery Tower", "Home", "Mythic", "void_mythic", 19.0),
    ("void_nebula_conservatory", "Nebula Conservatory", "Green", "Mythic", "void_mythic", 19.0),
    ("void_eclipse_observatory", "Eclipse Observatory", "Green", "Celestial", "void_celestial", 27.0),
    ("void_constellation_palace", "Constellation Palace", "Home", "Celestial", "void_celestial", 27.0),
]
BANDS = {"Mythic": (17.0, 18.5), "Celestial": (21.0, 26.0)}
SHORT = {"void_orrery_tower": "orrery", "void_nebula_conservatory": "nebula",
         "void_eclipse_observatory": "eclipse", "void_constellation_palace": "palace"}

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    V = Vector
    RAD = math.radians
    rot_xyz = K.rot_xyz
    G = 0.2   # lot top

    def rng_for(name):
        return random.Random(zlib.crc32(name.encode()))

    # -------------------------------------------------------------- geometry helpers
    def frustum(b, z0, z1, r0, r1, mat, sides=12, rot=15.0, bottom=None, top=None, cx=0.0, cy=0.0):
        A = [V((cx + x, cy + y, z0)) for x, y in K.ngon_pts(0, 0, r0, sides, rot)]
        B = [V((cx + x, cy + y, z1)) for x, y in K.ngon_pts(0, 0, r1, sides, rot)]
        return b.ring_solid(A, B, mat, cap_a=bottom, cap_b=top)

    def lathe(b, prof, mat, sides=12, rot=15.0, cx=0.0, cy=0.0, mat_fn=None, top=None, bottom=None):
        """closed surface of revolution; prof = [(r, z)] bottom to top (r 0 = an apex); mat_fn(band, side)"""
        bm = b.bm
        rings = []
        for r, z in prof:
            if r <= 1e-6:
                rings.append([bm.verts.new(V((cx, cy, z)))])
            else:
                rings.append([bm.verts.new(V((cx + x, cy + y, z))) for x, y in K.ngon_pts(0, 0, r, sides, rot)])
        for k in range(len(rings) - 1):
            A, B = rings[k], rings[k + 1]
            for i in range(sides):
                j = (i + 1) % sides
                m = mat_fn(k, i) if mat_fn else mat
                if len(A) == 1:
                    b._face((A[0], B[j], B[i]), m)
                elif len(B) == 1:
                    b._face((A[i], A[j], B[0]), m)
                else:
                    b._face((A[i], A[j], B[j], B[i]), m)
        if len(rings[0]) > 1:
            b._face(list(reversed(rings[0])), bottom or mat)
        if len(rings[-1]) > 1:
            b._face(rings[-1], top or mat)

    def facet(a_deg, d, cx=0.0, cy=0.0):
        """frame on a facet whose outward normal is at azimuth a_deg (0 = +X, 90 = front +Y), d = apothem.
        local (u, w, v) = (along, outward, up); returns R, at(u, w, v), M (for prism_y profiles in (u, v))"""
        Rz = Matrix.Rotation(RAD(a_deg - 90.0), 3, "Z")

        def at(u, w, v):
            return Rz @ V((u, d + w, 0.0)) + V((cx, cy, v))
        M = Matrix.Translation((cx, cy, 0)) @ Rz.to_4x4() @ Matrix.Translation((0, d, 0))
        return Rz, at, M

    def flat_frame(side, dist, C=(0, 0)):
        R, at = K.facade(side, dist, C)
        return R, at, Matrix.Translation(at(0, 0, 0)) @ R.to_4x4()

    def beam(b, p0, p1, w, h, mat):
        p0, p1 = V(p0), V(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def rod(b, p0, p1, r, mat, sides=6):
        p0, p1 = V(p0), V(p1)
        d = p1 - p0
        R = d.normalized().to_track_quat("Z", "Y").to_matrix()
        return b.cyl(p0, r, d.length, mat, sides=sides, R=R)

    def ring(b, C, R_, w, t, Rm, mat, segs=16, a0=0.0, a1=360.0):
        """rectangular-section ring (torus) of radius R_ in the local XY plane of rotation Rm (local Z = axis);
        a0..a1 < 360 = an arc with closed ends"""
        bm = b.bm
        C = V(C)
        full = abs(a1 - a0) >= 360.0 - 1e-6
        n = segs if full else segs + 1
        secs = []
        for k in range(n):
            a = RAD(a0 + (a1 - a0) * k / segs)
            d = V((math.cos(a), math.sin(a), 0.0))
            z = V((0, 0, 1.0))
            pts = [d * (R_ - w / 2) - z * (t / 2), d * (R_ + w / 2) - z * (t / 2),
                   d * (R_ + w / 2) + z * (t / 2), d * (R_ - w / 2) + z * (t / 2)]
            secs.append([bm.verts.new(C + Rm @ p) for p in pts])
        for k in range(segs):
            A, B = secs[k], secs[(k + 1) % n]
            for q in range(4):
                r_ = (q + 1) % 4
                b._face((A[q], A[r_], B[r_], B[q]), mat)
        if not full:
            b._face(list(reversed(secs[0])), mat)
            b._face(secs[-1], mat)
        return secs

    def ring_point(C, R_, Rm, a_deg):
        a = RAD(a_deg)
        return V(C) + Rm @ V((R_ * math.cos(a), R_ * math.sin(a), 0.0))

    def star(b, c, n, r_out, mat, points=5, inner=0.42, up=0.08, down=0.08, spin=0.0):
        """bipyramid star (4 * points tris) with outward normal n"""
        n = V(n).normalized()
        R = n.to_track_quat("Z", "Y").to_matrix()
        C = V(c)
        bm = b.bm
        rg = []
        for i in range(2 * points):
            r = r_out if i % 2 == 0 else r_out * inner
            a = RAD(spin) + math.pi / 2 + math.pi * i / points
            rg.append(bm.verts.new(C + R @ V((r * math.cos(a), r * math.sin(a), 0.0))))
        top, bot = bm.verts.new(C + n * up), bm.verts.new(C - n * down)
        for i in range(2 * points):
            j = (i + 1) % (2 * points)
            b._face((rg[i], rg[j], top), mat)
            b._face((rg[j], rg[i], bot), mat)

    def star_upright(b, c, r, mat, t=0.12, points=5, cross=True):
        """standing star finial: one facing the front (+Y), optionally a second facing the side (+X), point up"""
        # in the bipyramid the first ray sits at spin + 90 deg of the local frame; local Y of a +Y-facing star is +Z
        star(b, c, (0, 1, 0), r, mat, points=points, up=t, down=t, spin=0.0)
        if cross:
            star(b, c, (1, 0, 0), r, mat, points=points, up=t, down=t, spin=0.0)

    def lancet(b, lit, M, u, v0, w, h, frame="vd_cream", pane="lit", glass="glass_dark", fw=0.12, back=-0.06,
               fill=None):
        """pointed-arch window on a frame M (prism_y profile (u, v), outward +y): frame, glass, lit pane"""
        hw = w / 2
        vs = v0 + h - hw * 1.25
        fr = [(u - hw - fw, v0 - fw), (u + hw + fw, v0 - fw), (u + hw + fw, vs), (u, v0 + h + fw * 1.7),
              (u - hw - fw, vs)]
        pts = [(u - hw, v0), (u + hw, v0), (u + hw, vs), (u, v0 + h), (u - hw, vs)]
        b.prism_y(fr, back, 0.07, frame, M=M)
        b.prism_y(pts, 0.05, 0.1, fill or glass, M=M)
        if pane and lit is not None:
            e = 0.05
            pin = [(u - hw + e, v0 + e), (u + hw - e, v0 + e), (u + hw - e, vs), (u, v0 + h - e * 1.6),
                   (u - hw + e, vs)]
            lit.prism_y(pin, 0.1, 0.125, pane, M=M)

    def round_win(b, lit, at, R, u, v, r, frame="vd_gold", pane="lit", sides=8):
        Rr = R @ rot_xyz(x=-90)
        b.cyl(at(u, -0.05, v), r + 0.13, 0.15, frame, sides=sides, R=Rr, rot=22.5)
        b.cyl(at(u, 0.05, v), r, 0.07, "glass_dark", sides=sides, R=Rr, rot=22.5)
        if lit is not None and pane:
            lit.cyl(at(u, 0.11, v), r - 0.05, 0.03, pane, sides=sides, R=Rr, rot=22.5)

    def leaf(b, M, x, z, ang, L, wd, mat, y0=0.0, t=0.03):
        """flat diamond leaf in a facet frame (u = x, v = z), pointing at angle ang (deg from up)"""
        a = RAD(ang)
        d = (math.sin(a), math.cos(a))
        p = (math.cos(a), -math.sin(a))
        pts = [(x, z), (x + d[0] * L * 0.45 + p[0] * wd, z + d[1] * L * 0.45 + p[1] * wd),
               (x + d[0] * L, z + d[1] * L), (x + d[0] * L * 0.45 - p[0] * wd, z + d[1] * L * 0.45 - p[1] * wd)]
        b.prism_y(pts, y0, y0 + t, mat, M=M)

    def frond(b, M, x, z, L, mat, y0, n=5, spread=70.0, lean=0.0):
        for k in range(n):
            ang = lean - spread + 2 * spread * k / max(n - 1, 1)
            leaf(b, M, x, z, ang, L * (0.75 + 0.25 * math.cos(RAD(ang - lean))), L * 0.16, mat, y0=y0)

    def glow(S, tag):
        """an extra emissive object in the stage1_lights group (one colour per object, as the pipeline requires)"""
        b = K.Builder("%s_stage1_lights_%s" % (S.bid, tag))
        S.parts.append((b, {"role": "stage1_lights", "group": "stage1_lights", "animPart": None,
                            "pivot_bl": [0.0, 0.0, 0.0], "starStage": None}))
        return b

    def lamp(b, lit, x, y, h=1.5):
        K.post_lantern(b, lit, x, y, G, h, mat="vd_iron")

    # ============================================================== 1. Orrery Tower (Mythic, Home)
    def b_orrery_tower(S):
        base, lit, ex, res = S.std()
        violet = glow(S, "violet")
        K.lot(base)
        TX, TY = -0.95, -0.75
        Z0, Z1, R0, R1 = 0.8, 11.0, 1.5, 1.12

        def rz(z):
            return R0 + (R1 - R0) * (z - Z0) / (Z1 - Z0)

        def ap(z):
            return rz(z) * math.cos(math.pi / 8)
        frustum(base, G - 0.02, Z0, 1.92, 1.92, "vd_stone_dark", sides=8, rot=22.5, top="vd_stone", cx=TX, cy=TY)
        frustum(base, Z0, Z1, R0, R1, "vd_wall", sides=8, rot=22.5, cx=TX, cy=TY)
        for z, h, mat in ((Z0, 0.4, "vd_wall_dark"), (3.95, 0.16, "vd_gold"), (7.45, 0.16, "vd_gold")):
            frustum(base, z, z + h, rz(z) + 0.05, rz(z + h) + 0.05, mat, sides=8, rot=22.5, cx=TX, cy=TY)
        # door (front facet) with a gold star over it, steps, a lantern
        R, at, M = facet(90, ap(1.6), TX, TY)
        lancet(base, lit, M, 0.0, Z0, 0.85, 2.0, frame="vd_cream", pane=None, fill="vd_door", back=-0.12)
        lit.box(at(0.0, 0.11, Z0 + 1.55), (0.3, 0.03, 0.26), "lit", R)
        base.box(at(0.25, 0.13, Z0 + 0.9), (0.08, 0.06, 0.08), "vd_gold", R)
        star(base, at(0.0, 0.12, Z0 + 2.75), R @ V((0, 1, 0)), 0.32, "vd_gold")
        base.bounds(TX - 0.7, TX + 0.7, TY + 1.55, TY + 2.05, G, Z0 - 0.25, "vd_stone_dark")
        base.box((TX, TY + 1.8, Z0 - 0.25), (1.4, 0.5, 0.05), "vd_stone")
        R2, at2, _ = facet(135, ap(2.6), TX, TY)
        base.box(at2(0.0, 0.07, 2.75), (0.08, 0.14, 0.4), "vd_iron", R2)
        base.box(at2(0.0, 0.3, 2.5), (0.3, 0.3, 0.05), "vd_iron", R2)
        base.cone(at2(0.0, 0.3, 2.84), 0.25, 0.2, "vd_iron", sides=4, R=R2, rot=45)
        lit.box(at2(0.0, 0.3, 2.68), (0.22, 0.22, 0.3), "lit", R2)
        # lancet windows spiralling up (the annex hides the lower right facets; the back is never seen)
        for a, v0 in ((135, 4.45), (180, 2.4), (90, 4.45), (180, 5.9), (45, 5.6), (135, 7.95), (90, 8.6),
                      (0, 7.95), (45, 9.3), (180, 9.3)):
            Rw, atw, Mw = facet(a, ap(v0 + 0.7), TX, TY)
            lancet(base, lit, Mw, 0.0, v0, 0.5, 1.25)
        for a, z in ((112, 3.3), (158, 6.9), (68, 7.0), (22, 9.0), (158, 10.4)):
            Rs, ats, _ = facet(a, ap(z), TX, TY)
            star(base, ats(0, 0.02, z), Rs @ V((0, 1, 0)), 0.2, "vd_gold", points=4, spin=a)
        # gallery: corbelled platform, gold rim, railing
        frustum(base, Z1 - 0.4, Z1 + 0.1, R1 + 0.02, 1.8, "vd_stone", sides=8, rot=22.5, cx=TX, cy=TY)
        frustum(base, Z1 + 0.1, Z1 + 0.22, 1.84, 1.84, "vd_gold", sides=8, rot=22.5, cx=TX, cy=TY)
        for k in range(8):
            a = RAD(22.5 + 45 * k)
            base.box((TX + 1.68 * math.cos(a), TY + 1.68 * math.sin(a), Z1 + 0.5), (0.08, 0.08, 0.56), "vd_brass_dark")
        ring(base, (TX, TY, Z1 + 0.8), 1.7, 0.1, 0.08, Matrix.Identity(3), "vd_brass", segs=8)
        # lantern room + violet cap
        LZ0, LZ1 = Z1 + 0.22, Z1 + 1.75
        frustum(base, LZ0, LZ1, 0.95, 0.95, "vd_violet", sides=8, rot=22.5, cx=TX, cy=TY)
        for a in (90, 0, 180, 45, 135):
            Rl, atl, Ml = facet(a, 0.95 * math.cos(math.pi / 8), TX, TY)
            base.box(atl(0, 0.03, (LZ0 + LZ1) / 2), (0.5, 0.06, 1.05), "vd_cream", Rl)
            lit.box(atl(0, 0.07, (LZ0 + LZ1) / 2), (0.38, 0.04, 0.9), "lit", Rl)
        frustum(base, LZ1, LZ1 + 0.14, 1.12, 1.12, "vd_gold", sides=8, rot=22.5, cx=TX, cy=TY)
        base.cone((TX, TY, LZ1 + 0.14), 1.1, 1.05, "vd_roof", sides=8, rot=22.5, under="vd_roof_dark")
        # the orrery: brass column, glowing sun, three rings with planets
        SC = V((TX, TY, 15.75))
        base.cyl((TX, TY, LZ1 + 0.85), 0.36, 0.16, "vd_brass_dark", sides=8)
        base.cyl((TX, TY, LZ1 + 0.95), 0.13, SC.z - LZ1 - 1.4, "vd_brass", sides=6, r2=0.1)
        base.ico(SC, 0.6, "vd_gold", sub=2)
        lit.ico(SC, 0.63, "lit", sub=2)
        RA = rot_xyz(x=14)
        RB = rot_xyz(z=25) @ rot_xyz(y=62)
        RC = rot_xyz(z=-35) @ rot_xyz(x=74)
        ring(base, SC, 2.2, 0.2, 0.1, RA, "vd_brass", segs=24)
        ring(base, SC, 1.62, 0.16, 0.09, RB, "vd_gold", segs=20)
        ring(base, SC, 2.45, 0.15, 0.09, RC, "vd_brass", segs=24)
        for Rm, Rr, angs in ((RA, 2.2, (0, 180)), (RB, 1.62, (90, 270)), (RC, 2.45, (0, 180))):
            for a in angs:
                rod(base, SC, ring_point(SC, Rr - 0.05, Rm, a), 0.05, "vd_brass_dark", sides=4)
        # planets
        pA = ring_point(SC, 2.2, RA, 40)
        base.ico(pA, 0.34, "vd_violet", sub=1)
        violet.ico(pA, 0.36, "vd_glow_violet", sub=1)         # the glowing violet planet (from 1 star on)
        base.ico(ring_point(SC, 2.2, RA, 215), 0.24, "vd_plant_teal", sub=1)
        pB = ring_point(SC, 1.62, RB, 140)
        base.ico(pB, 0.3, "vd_wall", sub=1)
        ring(base, pB, 0.52, 0.12, 0.05, rot_xyz(x=60, z=20), "vd_gold", segs=10)
        base.ico(ring_point(SC, 2.45, RC, 250), 0.2, "vd_star_pale", sub=1)
        base.ico(ring_point(SC, 2.45, RC, 110), 0.17, "vd_brass", sub=1)
        # keeper's study: lavender stone annex with a midnight barrel roof
        AX0, AX1, AY0, AY1, AZ = 0.15, 3.25, -1.15, 2.05, 3.05
        base.bounds(AX0, AX1, AY0, AY1, G, 0.6, "vd_stone_dark")
        base.bounds(AX0 + 0.05, AX1 - 0.05, AY0 + 0.05, AY1 - 0.05, 0.6, AZ, "vd_stone")
        base.bounds(AX0, AX1, AY0, AY1, AZ - 0.16, AZ, "vd_gold")
        rr, cxr = (AX1 - AX0) / 2 + 0.12, (AX0 + AX1) / 2
        arc = [(cxr + rr * math.cos(math.pi * k / 6), AZ + rr * 0.92 * math.sin(math.pi * k / 6)) for k in range(7)]
        base.prism_y(arc, AY0 - 0.15, AY1 + 0.15, "vd_roof", cap="vd_roof_light")
        for (x0_, z0_), (x1_, z1_) in zip(arc[:-1], arc[1:]):                         # gold arch trim, front
            d0 = V((x0_ - cxr, 0, (z0_ - AZ) / 0.92)).normalized()
            d1 = V((x1_ - cxr, 0, (z1_ - AZ) / 0.92)).normalized()
            beam(base, (x0_ + d0.x * 0.04, AY1 + 0.17, z0_ + d0.z * 0.04),
                 (x1_ + d1.x * 0.04, AY1 + 0.17, z1_ + d1.z * 0.04), 0.12, 0.14, "vd_gold")
        for k, (x, y) in enumerate(((0.75, 1.2), (2.65, 0.35), (1.0, -0.5), (2.35, 1.6))):
            a = math.atan2(0.92 * (x - cxr) / rr, 1.0)
            n = V((math.sin(a), 0, math.cos(a)))
            zz = AZ + rr * 0.92 * math.sqrt(max(0.0, 1 - ((x - cxr) / rr) ** 2))
            star(base, (x, y, zz + 0.02), n, 0.26 if k % 2 == 0 else 0.19, "vd_gold", points=5 if k % 2 == 0 else 4)
        Rf, atf, Mf = flat_frame("front", AY1)
        round_win(base, lit, atf, Rf, cxr, 1.75, 0.6, frame="vd_gold")
        base.box(atf(cxr, 0.08, 1.75), (1.2, 0.05, 0.07), "vd_cream", Rf)
        base.box(atf(cxr, 0.08, 1.75), (0.07, 0.05, 1.2), "vd_cream", Rf)
        base.box(atf(cxr, 0.12, 0.97), (1.5, 0.24, 0.1), "vd_cream", Rf)
        Rs_, ats_, Ms_ = flat_frame("right", AX1, C=(0, 0))
        lancet(base, lit, Ms_, -0.45, 1.15, 0.55, 1.35)
        base.bounds(2.3, 2.95, -0.75, -0.1, AZ, AZ + 1.95, "vd_stone_dark")                 # chimney
        base.bounds(2.22, 3.03, -0.83, -0.02, AZ + 1.95, AZ + 2.1, "vd_iron")
        K.path_strip(base, TX - 0.55, TX + 0.55, TY + 2.05, 3.6, G, mat="path_stone")
        # stage 2: garden telescope on a tripod, flower bed, shrubs with gold stars, lamp post
        tx, ty = 2.45, 2.95
        for a in (0, 120, 240):
            r = RAD(a + 20)
            beam(ex, (tx + 0.35 * math.cos(r), ty + 0.35 * math.sin(r), G), (tx, ty, G + 0.95), 0.05, 0.05, "vd_iron")
        beam(ex, (tx - 0.45, ty - 0.2, G + 0.85), (tx + 0.35, ty + 0.25, G + 1.35), 0.2, 0.2, "vd_brass")
        K.flower_bed(ex, -3.3, -2.0, 1.0, 1.6, ("vd_plant_violet", "vd_star_pale", "flower_lilac"), z=G, n=3,
                     edge="vd_stone_dark", leaf="vd_leaf")
        for x, y in ((0.55, 2.75), (-2.9, 2.85)):
            K.shrub(ex, x, y, G, r=0.42, mat="vd_leaf", under="leaf_dark", sub=1)
            star(ex, (x, y + 0.12, G + 0.75), (0.0, 0.4, 1.0), 0.16, "vd_gold", points=4)
        lamp(base, lit, -2.6, 2.1, h=1.45)
        K.resident(res, (TX + 0.95, TY + 2.0, G), shirt="vd_violet", hat="vd_brass", s=0.6, detail=False)

    # ============================================================== 2. Nebula Conservatory (Mythic, Green)
    def b_nebula_conservatory(S):
        base, lit, ex, res = S.std()
        teal = glow(S, "teal")
        violet = glow(S, "violet")
        CX, CY = 0.0, -0.35
        S8 = math.cos(math.pi / 8)
        K.lot(base)
        frustum(base, G - 0.02, 0.7, 3.4, 3.4, "vd_stone_dark", sides=8, rot=22.5, top="vd_stone", cx=CX, cy=CY)
        # lower glass drum (pale glass shell, teal glow shell over it, brass frame)
        LR, L0, L1 = 2.98, 0.7, 3.45
        frustum(base, L0, L1, LR - 0.04, LR - 0.04, "vd_glass", sides=8, rot=22.5, cx=CX, cy=CY)
        frustum(teal, L0 + 0.25, L1 - 0.05, LR, LR, "vd_glow_teal", sides=8, rot=22.5, cx=CX, cy=CY)
        frustum(base, L0, L0 + 0.32, LR + 0.06, LR + 0.06, "vd_brass_dark", sides=8, rot=22.5, cx=CX, cy=CY)
        frustum(base, 2.05, 2.15, LR + 0.04, LR + 0.04, "vd_brass", sides=8, rot=22.5, cx=CX, cy=CY)
        for k in range(8):
            a = RAD(22.5 + 45 * k)
            Rk = rot_xyz(z=22.5 + 45 * k)
            base.box((CX + (LR + 0.02) * math.cos(a), CY + (LR + 0.02) * math.sin(a), (L0 + L1) / 2),
                     (0.16, 0.16, L1 - L0), "vd_brass", Rk)
            am = 45 * k
            if am in (0, 45, 135, 180):                    # mid mullion on the visible facets
                Rm_, atm, _ = facet(am, LR * S8, CX, CY)
                base.box(atm(0, 0.03, (L0 + L1) / 2), (0.08, 0.06, L1 - L0), "vd_brass", Rm_)
        # lean-to glass roof ring between the tiers
        UR, U0, U1 = 2.42, 3.4, 6.2
        frustum(base, L1 - 0.05, U0 + 0.75, LR + 0.08, UR - 0.1, "vd_glass", sides=8, rot=22.5, cx=CX, cy=CY,
                bottom="vd_brass_dark")
        frustum(violet, L1 + 0.02, U0 + 0.7, LR + 0.06, UR - 0.04, "vd_glow_violet", sides=8, rot=22.5, cx=CX,
                cy=CY)
        frustum(base, L1 - 0.08, L1 + 0.06, LR + 0.14, LR + 0.14, "vd_gold", sides=8, rot=22.5, cx=CX, cy=CY)
        # upper glass drum
        frustum(base, U0, U1, UR - 0.04, UR - 0.04, "vd_glass", sides=8, rot=22.5, cx=CX, cy=CY)
        frustum(teal, U0 + 0.8, U1 - 0.05, UR, UR, "vd_glow_teal", sides=8, rot=22.5, cx=CX, cy=CY)
        for k in range(8):
            a = RAD(22.5 + 45 * k)
            base.box((CX + (UR + 0.02) * math.cos(a), CY + (UR + 0.02) * math.sin(a), (U0 + 0.8 + U1) / 2),
                     (0.14, 0.14, U1 - U0 - 0.8), "vd_brass", rot_xyz(z=22.5 + 45 * k))
        frustum(base, U1 - 0.06, U1 + 0.12, UR + 0.1, UR + 0.1, "vd_gold", sides=8, rot=22.5, cx=CX, cy=CY)
        # the dome: pale glass, violet glow shell, brass ribs, two brass rings
        D = [(2.45, U1 + 0.1), (2.36, U1 + 1.15), (2.06, U1 + 2.15), (1.55, U1 + 3.0), (0.95, U1 + 3.6),
             (0.66, U1 + 3.8)]
        lathe(base, [(r - 0.04, z) for r, z in D], "vd_glass", sides=8, rot=22.5, cx=CX, cy=CY)
        lathe(violet, [(r, z) for r, z in D[:-1]] + [(D[-1][0] + 0.02, D[-1][1] - 0.02)], "vd_glow_violet",
              sides=8, rot=22.5, cx=CX, cy=CY)
        for k in range(8):
            if 22.5 + 45 * k in (247.5, 292.5):              # the two ribs facing straight back (never seen)
                continue
            a = RAD(22.5 + 45 * k)
            d = V((math.cos(a), math.sin(a), 0))
            for (r0, z0), (r1, z1) in zip(D[:-1], D[1:]):
                beam(base, V((CX, CY, z0)) + d * (r0 + 0.05), V((CX, CY, z1)) + d * (r1 + 0.05), 0.13, 0.11,
                     "vd_brass")
        for r, z in ((2.24, U1 + 1.6), (1.36, U1 + 3.25)):
            ring(base, (CX, CY, z), r + 0.05, 0.1, 0.1, Matrix.Identity(3), "vd_gold", segs=8)
        # lantern: teal glass, violet onion cap, gold spire and star
        Z = U1 + 3.75
        frustum(base, Z, Z + 1.15, 0.72, 0.72, "vd_glass", sides=8, rot=22.5, cx=CX, cy=CY)
        frustum(teal, Z + 0.1, Z + 1.05, 0.75, 0.75, "vd_glow_teal", sides=8, rot=22.5, cx=CX, cy=CY)
        for k in range(8):
            a = RAD(22.5 + 45 * k)
            base.box((CX + 0.75 * math.cos(a), CY + 0.75 * math.sin(a), Z + 0.58), (0.1, 0.1, 1.15), "vd_brass",
                     rot_xyz(z=22.5 + 45 * k))
        Z += 1.15
        lathe(base, [(0.92, Z), (0.98, Z + 0.35), (0.7, Z + 0.85), (0.3, Z + 1.3), (0.0, Z + 1.55)], "vd_violet",
              sides=8, rot=22.5, cx=CX, cy=CY, bottom="vd_gold")
        Z += 1.45
        SZ = 17.3 - 0.74                                     # star centre: the top lands at 17.3
        base.cyl((CX, CY, Z), 0.11, SZ - 0.55 - Z, "vd_gold", sides=6, r2=0.05)
        base.ico((CX, CY, Z + 0.45), 0.2, "vd_gold", sub=1)
        ring(base, (CX, CY, (Z + SZ) / 2), 0.34, 0.08, 0.08, rot_xyz(x=25), "vd_gold", segs=10)
        star_upright(base, (CX, CY, SZ), 0.74, "vd_gold", t=0.13)
        # entrance vestibule: glass box with a brass gable, a warm door
        VX, VY0, VY1, VZ = 0.88, CY + LR * S8 - 0.2, CY + LR * S8 + 0.75, 2.7
        base.bounds(-VX - 0.06, VX + 0.06, VY0, VY1 + 0.06, 0.65, 0.78, "vd_brass_dark")
        base.bounds(-VX, VX, VY0, VY1, 0.78, VZ, "vd_glass")
        Rv, atv, Mv = flat_frame("front", VY1)
        for sx in (-1, 1):
            teal.box(atv(sx * 0.62, 0.02, 1.85), (0.36, 0.04, 1.6), "vd_glow_teal", Rv)
            base.box(atv(sx * (VX - 0.03), 0.03, (0.78 + VZ) / 2), (0.12, 0.08, VZ - 0.78), "vd_brass", Rv)
        base.bounds(-0.47, 0.47, VY1 - 0.02, VY1 + 0.06, 0.78, 2.35, "vd_brass")
        lit.bounds(-0.38, 0.38, VY1 + 0.05, VY1 + 0.08, 0.86, 2.25, "lit")
        base.box(atv(0.0, 0.1, 1.5), (0.06, 0.06, 1.5), "vd_brass_dark", Rv)
        K.gable_roof(base, 0.0, (VY0 + VY1) / 2, VY1 - VY0 + 0.1, 2 * VX, VZ, 0.85, axis="y", over=0.14, ext=0.12,
                     t=0.12, roof="vd_glass", fill="vd_glass", trim="vd_brass", soffit="vd_brass_dark")
        star(base, (0.0, VY1 + 0.2, VZ + 0.42), (0, 1, 0), 0.28, "vd_gold")
        base.bounds(-0.75, 0.75, VY1, VY1 + 0.45, G, 0.62, "vd_stone_dark")
        base.box((0, VY1 + 0.22, 0.62), (1.5, 0.45, 0.05), "vd_stone")
        # plant silhouettes on the glowing glass (dark fronds over the teal: plants seen through lit glass)
        for a, x, L, lean in ((0, -0.35, 1.85, -8), (45, 0.25, 2.0, 10), (135, -0.2, 2.05, -12), (180, 0.3, 1.8, 6),
                              (0, 0.65, 1.2, 25), (180, -0.6, 1.3, -20)):
            Rf, atf, Mf = facet(a, LR * S8, CX, CY)
            frond(base, Mf, x, L0 + 0.35, L, "vd_leaf_night", y0=0.05, n=5, spread=62, lean=lean)
        for a, x, L, lean in ((45, 0.0, 1.35, 0), (135, 0.1, 1.4, 8), (90, -0.45, 1.25, -15), (90, 0.5, 1.3, 15)):
            Rf, atf, Mf = facet(a, UR * S8, CX, CY)
            frond(base, Mf, x, U0 + 0.85, L, "vd_leaf_night", y0=0.05, n=4, spread=55, lean=lean)
        # glowing plants in stone urns at the front corners (opaque leaves + violet / teal bulbs)
        for sx in (-1, 1):
            ux, uy = sx * 2.62, 2.7
            lathe(base, [(0.32, G), (0.44, G + 0.22), (0.5, G + 0.62), (0.56, G + 0.72)], "vd_stone", sides=8,
                  rot=22.5, cx=ux, cy=uy, top="vd_leaf_night")
            for k in range(6):
                a = RAD(30 + 60 * k + sx * 10)
                p0 = V((ux, uy, G + 0.7))
                p1 = p0 + V((math.cos(a) * 0.6, math.sin(a) * 0.6, 0.85 + 0.25 * (k % 2)))
                beam(base, p0, p1, 0.2, 0.05, "vd_plant_teal" if k % 2 == 0 else "vd_plant_violet")
            for k, (dx, dy, dz) in enumerate(((0.0, 0.0, 1.45), (0.32, 0.2, 1.2), (-0.3, -0.15, 1.25))):
                (violet if k % 2 == 0 else teal).ico((ux + dx, uy + dy, G + dz), 0.17,
                                                     "vd_glow_violet" if k % 2 == 0 else "vd_glow_teal", sub=1)
        # stage 2: garden beds with violet / teal plants, two topiaries, a brass watering can
        for sx in (-1, 1):
            K.flower_bed(ex, sx * 1.35 - 0.5, sx * 1.35 + 0.5, 3.0, 3.45,
                         ("vd_plant_violet", "vd_plant_teal", "vd_star_pale"), z=G, n=3, edge="vd_stone_dark",
                         leaf="vd_leaf")
        for x, y in ((-3.05, -2.4), (3.05, -2.4)):
            K.topiary_cone(ex, x, y, G, h=1.4, r=0.38, mat="vd_leaf", pot="vd_stone")
        ex.cyl((2.2, 3.35, G), 0.18, 0.3, "vd_brass", sides=6)
        beam(ex, (2.2, 3.35, G + 0.22), (2.5, 3.5, G + 0.42), 0.06, 0.06, "vd_brass")
        K.resident(res, (-2.2, 3.3, G), shirt="vd_plant_teal", hat="vd_violet", s=0.6, detail=False)

    # ============================================================== 3. Eclipse Observatory (Celestial, Green)
    def b_eclipse_observatory(S):
        base, lit, ex, res = S.std()
        teal = glow(S, "teal")
        violet = glow(S, "violet")
        CX, CY = 0.0, -0.55
        K.lot(base)
        frustum(base, G - 0.02, 0.55, 3.25, 3.25, "vd_stone_dark", sides=12, rot=15, top="vd_stone", cx=CX, cy=CY)
        frustum(base, 0.55, 0.95, 2.98, 2.98, "vd_stone_dark", sides=12, rot=15, top="vd_stone", cx=CX, cy=CY)
        # core drum + colonnade + entablature
        CR, C0, C1 = 2.22, 0.95, 6.55
        S12 = math.cos(math.pi / 12)
        frustum(base, C0, C1, CR, CR, "vd_wall", sides=12, rot=15, cx=CX, cy=CY)
        for k in range(12):
            a = RAD(15 + 30 * k)
            if 70 < (15 + 30 * k) < 110:
                continue
            x, y = CX + 2.72 * math.cos(a), CY + 2.72 * math.sin(a)
            base.cyl((x, y, C0), 0.15, 5.0, "vd_cream", sides=6)
            base.box((x, y, C0 + 5.0 + 0.06), (0.4, 0.4, 0.12), "vd_cream")
        frustum(base, 5.95, 6.6, 3.0, 3.0, "vd_cream", sides=12, rot=15, cx=CX, cy=CY)
        frustum(base, 6.18, 6.36, 3.04, 3.04, "vd_gold", sides=12, rot=15, cx=CX, cy=CY)
        R, at, M = facet(90, CR * S12, CX, CY)
        lancet(base, lit, M, 0.0, C0, 1.05, 2.75, frame="vd_gold", pane=None, fill="vd_door", back=-0.1)
        lit.box(at(0.0, 0.11, C0 + 2.25), (0.4, 0.03, 0.42), "lit", R)
        star(base, at(0.0, 0.1, C0 + 3.5), R @ V((0, 1, 0)), 0.38, "vd_gold")
        for a in (60, 120, 30, 150, 0, 180):
            Rw, atw, Mw = facet(a, CR * S12, CX, CY)
            lancet(base, lit, Mw, 0.0, 2.0, 0.62, 2.7, frame="vd_cream")
        base.bounds(CX - 0.8, CX + 0.8, CY + 2.98, CY + 3.45, G, 0.55, "vd_stone_dark")
        base.box((CX, CY + 3.21, 0.55), (1.6, 0.47, 0.05), "vd_stone")
        # upper drum (violet) with round windows and a band of gold stars, gold cornice
        UR, U0, U1 = 2.16, 6.6, 9.35
        frustum(base, U0, U1, UR, UR, "vd_violet", sides=12, rot=15, cx=CX, cy=CY)
        for a in (90, 30, 150, 0, 180, 60, 120):
            Rw, atw, Mw = facet(a, UR * S12, CX, CY)
            if a in (90, 30, 150):
                round_win(base, lit, atw, Rw, 0.0, 8.0, 0.46)
            else:
                star(base, atw(0, 0.02, 8.0), Rw @ V((0, 1, 0)), 0.34, "vd_gold")
        frustum(base, U1, U1 + 0.24, UR + 0.16, UR + 0.16, "vd_gold", sides=12, rot=15, cx=CX, cy=CY)
        # the dome: midnight gores, gold ribs (face colours), a dark observing slit facing the front
        DZ, DR = U1 + 0.24, 2.3
        prof = [(DR * math.cos(RAD(t)), DZ + DR * math.sin(RAD(t))) for t in (0, 22, 44, 63, 80)] + [(0.0, DZ + DR)]

        def dome_mat(band, i):
            if i == 0 and band <= 3:
                return "vd_eclipse"
            return "vd_gold" if i % 4 == 2 else "vd_roof"
        lathe(base, prof, "vd_roof", sides=16, rot=78.75, cx=CX, cy=CY, mat_fn=dome_mat, bottom="vd_roof_dark")
        # telescope out of the slit
        tA = V((CX, CY + 0.9, DZ + 1.1))
        tB = V((CX, CY + 2.75, DZ + 2.45))
        rod(base, tA, tB, 0.3, "vd_brass", sides=8)
        rod(base, tB - (tB - tA).normalized() * 0.25, tB + (tB - tA).normalized() * 0.08, 0.37, "vd_brass_dark",
            sides=8)
        # the crown: gold stem + tripod struts, a crescent cradle, the dark eclipse disc with its gold corona
        TOP = DZ + DR
        DC = V((CX, CY + 0.25, 19.75))
        n = V((0.0, math.cos(RAD(20)), math.sin(RAD(20))))
        Rd = n.to_track_quat("Z", "Y").to_matrix()            # local Z = disc normal, local Y ~ up (in the plane)
        cr = ring_point(DC, 2.95, Rd, -90)                   # bottom of the cradle
        base.cyl((CX, CY, TOP - 0.1), 0.34, 0.3, "vd_brass_dark", sides=8)
        rod(base, (CX, CY, TOP + 0.1), cr, 0.2, "vd_gold", sides=8)
        for z in (TOP + 1.3, TOP + 3.2):
            f = (z - TOP) / (cr.z - TOP)
            p = V((CX, CY, TOP)) + (cr - V((CX, CY, TOP))) * f
            base.cyl(p - V((0, 0, 0.08)), 0.32, 0.16, "vd_brass", sides=8)
        for a in (30, 150, 270):
            p = V((CX + 1.75 * math.cos(RAD(a)), CY + 1.75 * math.sin(RAD(a)), DZ + 1.25))
            rod(base, p, cr + V((0, 0, -0.05)), 0.09, "vd_gold", sides=4)
        ring(base, DC, 2.95, 0.3, 0.34, Rd, "vd_gold", segs=10, a0=205, a1=335)
        for a in (205, 335):
            base.ico(ring_point(DC, 2.95, Rd, a), 0.24, "vd_gold", sub=1)
        base.cyl(DC - n * 0.15, 2.45, 0.3, "vd_eclipse", sides=20, R=Rd)
        ring(base, DC, 2.6, 0.3, 0.22, Rd, "vd_gold", segs=20)
        ring(lit, DC, 2.6, 0.2, 0.3, Rd, "lit", segs=20)
        for k in range(16):
            a = 11.25 + 22.5 * k
            long_ = k % 2 == 0
            L = 3.55 if long_ else 3.05
            if 245 < a < 295:
                L = 3.0                                      # above the cradle: short rays only
            d = V((math.cos(RAD(a)), math.sin(RAD(a)), 0))
            p = V((-d.y, d.x, 0))
            tri = [d * 2.66 + p * 0.24, d * L, d * 2.66 - p * 0.24]
            A = [DC + Rd @ (q - V((0, 0, 0.06))) for q in tri]
            B = [DC + Rd @ (q + V((0, 0, 0.06))) for q in tri]
            base.ring_solid(A, B, "vd_gold")
            if not long_:                                    # the short rays glow too (night corona)
                A = [DC + Rd @ (q - V((0, 0, 0.08))) for q in tri]
                B = [DC + Rd @ (q + V((0, 0, 0.08))) for q in tri]
                lit.ring_solid(A, B, "lit")
        bead = ring_point(DC, 2.7, Rd, 48)
        base.ico(bead, 0.26, "vd_gold", sub=1)
        lit.ico(bead, 0.32, "lit", sub=1)
        # two corner turrets framing the front
        for sx in (-1, 1):
            tx, ty = sx * 2.88, 2.3
            frustum(base, G - 0.02, 0.6, 0.6, 0.6, "vd_stone_dark", sides=8, rot=22.5, top="vd_stone", cx=tx, cy=ty)
            frustum(base, 0.6, 6.9, 0.48, 0.48, "vd_wall", sides=8, rot=22.5, cx=tx, cy=ty)
            frustum(base, 4.2, 4.34, 0.53, 0.53, "vd_gold", sides=8, rot=22.5, cx=tx, cy=ty)
            Rt, att, Mt = facet(90, 0.48 * math.cos(math.pi / 8), tx, ty)
            lancet(base, lit, Mt, 0.0, 4.75, 0.34, 1.25)
            lancet(base, lit, Mt, 0.0, 1.6, 0.34, 1.25)
            frustum(base, 6.9, 7.04, 0.66, 0.66, "vd_gold", sides=8, rot=22.5, cx=tx, cy=ty)
            base.cone((tx, ty, 7.04), 0.64, 2.3, "vd_violet", sides=8, rot=22.5, under="vd_violet_dark")
            star_upright(base, (tx, ty, 9.85), 0.42, "vd_gold", t=0.1)
        # night garden: dark hedge parterres with glowing teal / violet flowers, a path, two lamps
        K.path_strip(base, -0.6, 0.6, CY + 3.4, 3.6, G, mat="path_stone")
        for sx in (-1, 1):
            K.hedge(base, sx * 1.05 - 0.25, sx * 1.05 + 0.25, 2.95, 3.5, G, h=0.45, mat="vd_leaf_night", c=0.1)
            K.hedge(base, sx * 3.05 - 0.35, sx * 3.05 + 0.35, -3.4, -2.5, G, h=0.5, mat="vd_leaf_night", c=0.1)
            for k, (x, y) in enumerate(((sx * 1.05, 3.22), (sx * 3.05, -2.95))):
                (teal if k % 2 == 0 else violet).ico((x, y, G + 0.55), 0.14,
                                                     "vd_glow_teal" if k % 2 == 0 else "vd_glow_violet", sub=1)
            lamp(base, lit, sx * 1.6, 3.3, h=1.35)
        # stage 2: flower beds, a stone bench
        K.flower_bed(ex, -2.55, -1.95, 2.95, 3.5, ("vd_plant_violet", "vd_star_pale"), z=G, n=2,
                     edge="vd_stone_dark", leaf="vd_leaf_night")
        K.flower_bed(ex, 1.95, 2.55, 2.95, 3.5, ("vd_plant_teal", "vd_star_pale"), z=G, n=2,
                     edge="vd_stone_dark", leaf="vd_leaf_night")
        ex.bounds(-3.45, -3.05, 0.75, 1.55, G, G + 0.4, "vd_stone")
        K.resident(res, (CX - 0.95, CY + 3.25, G), shirt="vd_wall", hat="vd_gold", s=0.6, detail=False)

    # ============================================================== 4. Constellation Palace (Celestial, Home)
    def b_constellation_palace(S):
        base, lit, ex, res = S.std()
        violet = glow(S, "violet")
        K.lot(base)
        X0, X1, Y0, Y1, P, H = -2.55, 2.55, -2.45, 1.15, 0.65, 6.35
        base.bounds(X0 - 0.08, X1 + 0.08, Y0 - 0.08, Y1 + 0.08, G, P, "vd_stone_dark")
        base.bounds(X0, X1, Y0, Y1, P, H, "vd_stone")
        K.belt(base, X0, X1, Y0, Y1, 3.55, h=0.16, out=0.05, mat="vd_gold")
        base.bounds(X0 - 0.12, X1 + 0.12, Y0 - 0.12, Y1 + 0.12, H, H + 0.25, "vd_cream")
        # hipped midnight roof
        A = [V((x, y, H + 0.25)) for x, y in ((X0 - 0.25, Y0 - 0.25), (X1 + 0.25, Y0 - 0.25), (X1 + 0.25, Y1 + 0.25),
                                              (X0 - 0.25, Y1 + 0.25))]
        B = [V((x, y, H + 2.0)) for x, y in ((-1.3, -1.0), (1.3, -1.0), (1.3, -0.3), (-1.3, -0.3))]
        base.ring_solid(A, B, "vd_roof", cap_a="vd_roof_dark")
        # windows: front and sides, two storeys
        Rf, atf, Mf = flat_frame("front", Y1)
        for sx in (-1, 1):
            for v0 in (1.25, 4.05):
                lancet(base, lit, Mf, sx * 1.45, v0, 0.6, 1.75)
        for side in ("right", "left"):
            Rs, ats, Ms = flat_frame(side, X1)
            for v0 in (1.25, 4.05):                       # centred between the corner spires (y -0.67)
                lancet(base, lit, Ms, 0.67 if side == "right" else -0.67, v0, 0.6, 1.75)
        # front pavilion: tall door, rose window, steep gable, two pinnacles
        PX, PY1, PH = 0.95, 2.2, 7.3
        base.bounds(-PX, PX, Y1 - 0.1, PY1, P, PH, "vd_stone")
        base.bounds(-PX - 0.06, PX + 0.06, Y1 - 0.1, PY1 + 0.06, G, P, "vd_stone_dark")
        Rp, atp, Mp = flat_frame("front", PY1)
        lancet(base, lit, Mp, 0.0, P, 1.05, 2.7, frame="vd_gold", pane=None, fill="vd_door", back=-0.1)
        lit.box(atp(0.0, 0.11, P + 2.2), (0.4, 0.03, 0.4), "lit", Rp)
        round_win(base, lit, atp, Rp, 0.0, 5.0, 0.55, frame="vd_gold", sides=10)
        star(base, atp(0.0, 0.17, 5.0), Rp @ V((0, 1, 0)), 0.36, "vd_gold")
        K.gable_roof(base, 0.0, (Y1 + PY1) / 2, PY1 - Y1 + 0.3, 2 * PX, PH, 1.6, axis="y", over=0.16, ext=0.12,
                     t=0.16, roof="vd_roof", fill="vd_stone", trim="vd_gold", soffit="vd_roof_dark")
        base.bounds(-0.85, 0.85, PY1, PY1 + 0.5, G, P - 0.2, "vd_stone_dark")
        base.box((0, PY1 + 0.25, P - 0.2), (1.7, 0.5, 0.05), "vd_stone")
        K.path_strip(base, -0.6, 0.6, PY1 + 0.45, 3.6, G, mat="path_stone")
        stars = {}

        def spire(key, x, y, r, z0, z1, cone_h, wall="vd_wall", roof="vd_violet", win=None, sides=8, star_r=0.5):
            frustum(base, z0, z1, r, r, wall, sides=sides, rot=22.5, cx=x, cy=y)
            frustum(base, z1 - 0.22, z1, r + 0.06, r + 0.06, "vd_gold", sides=sides, rot=22.5, cx=x, cy=y)
            frustum(base, z1, z1 + 0.12, r + 0.18, r + 0.18, "vd_gold", sides=sides, rot=22.5, cx=x, cy=y)
            base.cone((x, y, z1 + 0.12), r + 0.14, cone_h, roof, sides=sides, rot=22.5, under="vd_roof_dark")
            apex = z1 + 0.12 + cone_h
            base.cyl((x, y, apex - 0.25), 0.05, 0.5, "vd_gold", sides=4)
            sc = V((x, y, apex + 0.25 + star_r))
            star_upright(base, sc, star_r, "vd_gold", t=0.12)
            lit.ico(sc, star_r * 0.32, "lit", sub=1)
            for a, v0, h in (win or ()):
                Rw, atw, Mw = facet(a, r * math.cos(math.pi / sides), x, y)
                lancet(base, lit, Mw, 0.0, v0, min(0.42, r * 0.62), h, frame="vd_cream")
            stars[key] = sc
            return apex
        # the great spire: tower from the roof, gallery, violet belfry, midnight needle, the brightest star
        frustum(base, H, 13.5, 1.05, 1.05, "vd_wall", sides=8, rot=22.5, cx=0.0, cy=-0.75)
        for z in (10.6, 13.28):
            frustum(base, z, z + 0.22, 1.11, 1.11, "vd_gold", sides=8, rot=22.5, cx=0.0, cy=-0.75)
        for a, v0, h in ((90, 8.6, 1.7), (0, 8.9, 1.5), (180, 8.9, 1.5), (90, 11.2, 1.6), (0, 11.3, 1.4),
                         (180, 11.3, 1.4)):
            Rw, atw, Mw = facet(a, 1.05 * math.cos(math.pi / 8), 0.0, -0.75)
            lancet(base, lit, Mw, 0.0, v0, 0.5, h, frame="vd_cream")
        frustum(base, 13.5, 13.75, 1.12, 1.4, "vd_stone", sides=8, rot=22.5, cx=0.0, cy=-0.75)
        frustum(base, 13.75, 13.88, 1.42, 1.42, "vd_gold", sides=8, rot=22.5, cx=0.0, cy=-0.75)
        frustum(base, 13.88, 15.7, 0.82, 0.82, "vd_violet", sides=8, rot=22.5, cx=0.0, cy=-0.75)
        for a in (90, 0, 180):
            Rb, atb, Mb = facet(a, 0.82 * math.cos(math.pi / 8), 0.0, -0.75)
            lancet(base, lit, Mb, 0.0, 14.15, 0.42, 1.25, frame="vd_gold")
        frustum(base, 15.7, 15.84, 1.0, 1.0, "vd_gold", sides=8, rot=22.5, cx=0.0, cy=-0.75)
        base.cone((0.0, -0.75, 15.84), 0.98, 8.2, "vd_roof", sides=8, rot=22.5, under="vd_roof_dark")
        for z, r in ((18.0, 0.74), (20.5, 0.45)):
            frustum(base, z, z + 0.14, r + 0.04, r + 0.0, "vd_gold", sides=8, rot=22.5, cx=0.0, cy=-0.75)
        base.cyl((0.0, -0.75, 23.8), 0.06, 0.6, "vd_gold", sides=4)
        sc = V((0.0, -0.75, 24.95))
        star_upright(base, sc, 0.78, "vd_gold", t=0.15)
        lit.ico(sc, 0.25, "lit", sub=1)
        stars["C"] = sc
        # four corner spires of different heights + two pavilion pinnacles
        spire("FL", 2.62, 1.12, 0.62, G, 8.1, 4.0, win=((90, 1.4, 1.4), (90, 4.6, 1.4), (0, 3.0, 1.3)))
        spire("FR", -2.62, 1.12, 0.62, G, 9.2, 4.4, win=((90, 1.4, 1.4), (90, 4.6, 1.4), (180, 3.0, 1.3),
                                                          (90, 7.2, 1.2)))
        spire("BL", 2.62, -2.5, 0.66, G, 10.4, 5.0, win=((0, 3.0, 1.4), (0, 6.6, 1.4), (90, 8.5, 1.2)))
        spire("BR", -2.62, -2.5, 0.66, G, 11.6, 5.6, win=((180, 3.0, 1.4), (180, 6.6, 1.4), (90, 9.6, 1.2)))
        for key, sx in (("PL", 1), ("PR", -1)):
            spire(key, sx * 0.88, 2.08, 0.26, PH - 1.1, PH + 0.35, 1.5, wall="vd_stone", star_r=0.34)
        # the constellation: gold lines star to star (glowing `lit` lines over them from 1 star on)
        lines = (("C", "BL"), ("C", "BR"), ("BL", "FL"), ("BR", "FR"), ("FL", "PL"), ("FR", "PR"), ("PL", "PR"),
                 ("BL", "BR"))
        for a, b in lines:
            beam(base, stars[a], stars[b], 0.1, 0.1, "vd_gold")
            beam(lit, stars[a], stars[b], 0.125, 0.125, "lit")
        # a few loose violet stars between the spires (the constellation's faint stars)
        for p, r in (((1.45, -1.6, 20.6), 0.28), ((-1.55, -1.75, 21.4), 0.24), ((0.0, 1.5, 11.0), 0.22)):
            star_upright(base, p, r, "vd_gold", t=0.07, cross=False)
            violet.ico(p, r * 0.45, "vd_glow_violet", sub=1)
        # stage 2: formal garden (hedges, violet topiaries, star fountain basin), lamp posts
        for sx in (-1, 1):
            K.hedge(ex, sx * 1.55 - 0.65, sx * 1.55 + 0.65, 2.9, 3.4, G, h=0.4, mat="vd_leaf_night", c=0.1)
            K.topiary_cone(ex, sx * 3.1, 2.95, G, h=1.1, r=0.3, mat="vd_leaf", pot="vd_stone")
            lamp(base, lit, sx * 0.95, 3.25, h=1.3)
        ex.cyl((-2.0, 2.1, G), 0.42, 0.25, "vd_stone", sides=8)
        star(ex, (-2.0, 2.1, G + 0.27), (0, 0, 1), 0.3, "vd_gold")
        K.resident(res, (1.55, 2.5, G), shirt="vd_violet", hat="vd_gold", s=0.6, detail=False)

    def _paint_check(fn):
        return fn

    BUILD_FN = {"void_orrery_tower": b_orrery_tower, "void_nebula_conservatory": b_nebula_conservatory,
                "void_eclipse_observatory": b_eclipse_observatory,
                "void_constellation_palace": b_constellation_palace}

    # -------------------------------------------------------------- build / stats
    def build():
        sc, info = K.build_buildings("hac_void_v2_high", BUILDINGS, BUILD_FN, palette_path=K.PALETTE_PATH)
        set_glow(False)
        return sc, info

    def set_glow(night):
        """render-only emission: by day the game dims lights ('soft'), at night they glow (World.warmPart)"""
        for nm, day, nite in (("lit", 0.55, 0.9), ("vd_glow_teal", 0.2, 0.75), ("vd_glow_violet", 0.2, 0.8)):
            m = bpy.data.materials.get(nm)
            bs = m.node_tree.nodes.get("Principled BSDF") if m else None
            if bs and "Emission Strength" in bs.inputs:
                bs.inputs["Emission Strength"].default_value = nite if night else day

    def stats(info):
        st, ok = K.building_stats(info, BUILDINGS, tag="void_v2_high")
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["inBand"] = lo <= h <= hi
            print("[void_v2_high] %-26s %-9s height %5.2f band %.1f-%.1f %s" % (
                bid, rar, h, lo, hi, "in band" if lo <= h <= hi else "OUT OF BAND"))
        return st, ok

    # ============================================================== renders
    def lin(hexcol):
        return tuple(K._srgb_to_lin(v) for v in K.hex_rgb(hexcol))

    def flat(name, hexcol, emit=False):
        return K.flat_material(name, lin(hexcol), emit=emit)

    SNOW = ("E6ECF3", "D3E6D8", "C8DFCD")

    def scene_for(name, res, night=False, samples=32):
        set_glow(night)
        sc = K.new_render_scene(name, res, night=night)
        floor = [o for o in sc.collection.objects if o.name.startswith(name + "_floor")][0]
        floor.data.materials[0] = flat("g_snow_out", SNOW[0] if not night else "9AA6C4")
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        if night:
            bg = sc.world.node_tree.nodes.get("Background")
            if bg:
                bg.inputs["Color"].default_value = (0.03, 0.04, 0.12, 1.0)
                bg.inputs["Strength"].default_value = 0.5
        return sc

    def plot_floor(sc, n=8, cell=8.0, cx=0.0, cy=0.0, night=False):
        a, c = (SNOW[1], SNOW[2]) if not night else ("8E9DB8", "8696B2")
        me = bpy.data.meshes.new("plot")
        verts, faces, mi = [], [], []
        h = n * cell / 2
        for i in range(n):
            for j in range(n):
                x0, y0 = cx - h + i * cell, cy - h + j * cell
                k = len(verts)
                g = 0.12
                verts += [(x0 + g, y0 + g, 0.0), (x0 + cell - g, y0 + g, 0.0), (x0 + cell - g, y0 + cell - g, 0.0),
                          (x0 + g, y0 + cell - g, 0.0)]
                faces.append((k, k + 1, k + 2, k + 3))
                mi.append((i + j) % 2)
        k = len(verts)
        verts += [(cx - h, cy - h, -0.01), (cx + h, cy - h, -0.01), (cx + h, cy + h, -0.01), (cx - h, cy + h, -0.01)]
        faces.append((k, k + 1, k + 2, k + 3))
        mi.append(2)
        me.from_pydata(verts, [], faces)
        for m in (flat("g_snow_a" + ("n" if night else ""), a), flat("g_snow_b" + ("n" if night else ""), c),
                  flat("g_snow_line", "AFC7B6")):
            me.materials.append(m)
        for p, m in zip(me.polygons, mi):
            p.material_index = m
        ob = bpy.data.objects.new("plot", me)
        sc.collection.objects.link(ob)
        return ob

    def look_cam(sc, loc, target, vfov=None, lens=None, name="cam", ortho=None):
        cam = bpy.data.cameras.new(name)
        if ortho is not None:
            cam.type = "ORTHO"
            cam.ortho_scale = ortho
        if vfov is not None:
            cam.sensor_fit = "VERTICAL"
            cam.angle_y = RAD(vfov)
        if lens is not None:
            cam.lens = lens
        cam.clip_end = 2000
        co = bpy.data.objects.new(name, cam)
        co.location = V(loc)
        co.rotation_euler = (V(target) - V(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def orbit(dist, elev, az, target):
        e, a = RAD(elev), RAD(az)
        t = V(target)
        return t + V((dist * math.cos(e) * math.sin(a), dist * math.cos(e) * math.cos(a), dist * math.sin(e)))

    def cam_label(sc, cam, text, nx, ny, size=0.05, colour=(0.10, 0.12, 0.22), align="LEFT"):
        """text glued to the camera: (nx, ny) in -0.5..0.5 of the frame"""
        lm = K.flat_material("lab_%02x%02x%02x" % tuple(int(c * 255) for c in colour), colour, emit=True)
        cu = bpy.data.curves.new("label", "FONT")
        cu.body = text
        cu.align_x = align
        cu.align_y = "TOP"
        cu.size = size
        ob = bpy.data.objects.new("label", cu)
        ob.data.materials.append(lm)
        ob.visible_shadow = False
        ob.parent = cam
        cd = cam.data
        rx, ry = sc.render.resolution_x, sc.render.resolution_y
        if cd.type == "ORTHO":
            hw = cd.ortho_scale / 2 if rx >= ry else cd.ortho_scale / 2 * rx / ry
            hh = hw * ry / rx
        elif cd.sensor_fit == "VERTICAL":
            hh = math.tan(cd.angle_y / 2)
            hw = hh * rx / ry
        else:
            hw = math.tan(cd.angle_x / 2) if rx >= ry else math.tan(cd.angle_y / 2) * rx / ry
            hh = hw * ry / rx
        ob.location = (nx * 2 * hw, ny * 2 * hh, -1.0)
        sc.collection.objects.link(ob)
        return ob

    def place(sc, coll_name, x=0.0, y=0.0, rz=0.0):
        emp = bpy.data.objects.new("inst_" + coll_name, None)
        emp.location = (x, y, 0.0)
        emp.rotation_euler = (0, 0, RAD(rz))
        sc.collection.objects.link(emp)
        for ob in bpy.data.collections[coll_name].objects:
            c = ob.copy()
            c.location = V(ob.get("hac_rest_loc", (0.0, 0.0, 0.0)))
            c.rotation_euler = (0, 0, 0)
            c.parent = emp
            sc.collection.objects.link(c)
        return emp

    def import_ref(path, coll_name, keep, palette_png):
        """reference OBJ (read only): axis turn baked in, palette texture re-pointed, lights glow"""
        if coll_name in bpy.data.collections:
            return bpy.data.collections[coll_name]
        before = set(bpy.data.objects)
        mats_before = set(bpy.data.materials)
        bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = sorted([o for o in bpy.data.objects if o not in before], key=lambda o: o.name)
        coll = bpy.data.collections.new(coll_name)
        img = bpy.data.images.load(palette_png, check_existing=True)
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            if not keep(o.name):
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            coll.objects.link(o)
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix.Identity(4)
        for m in set(bpy.data.materials) - mats_before:
            if not (m and m.node_tree):
                continue
            for nd in m.node_tree.nodes:
                if nd.type == "TEX_IMAGE":
                    nd.image = img
                    nd.interpolation = "Closest"
                if nd.type == "BSDF_PRINCIPLED":
                    if "Roughness" in nd.inputs:
                        nd.inputs["Roughness"].default_value = 0.75
                    if "Specular IOR Level" in nd.inputs:
                        nd.inputs["Specular IOR Level"].default_value = 0.2
                    if m.name.split(".")[0] in ("lit", "lit_warm") and "Emission Strength" in nd.inputs:
                        nd.inputs["Emission Strength"].default_value = 0.9
                        if "Emission Color" in nd.inputs and nd.inputs["Base Color"].links:
                            m.node_tree.links.new(nd.inputs["Base Color"].links[0].from_socket,
                                                  nd.inputs["Emission Color"])
        return coll

    def ref_cottage():
        import_ref(REF_COTTAGE_FULL, "ref_cottage", lambda n: True, REF_PAL)
        c = bpy.data.collections["ref_cottage"]
        lights = import_ref(REF_COTTAGE, "ref_cottage_lights", lambda n: n.endswith("_stage1_lights"), REF_PAL)
        for o in list(lights.objects):
            if o.name not in c.objects:
                c.objects.link(o)
        return "ref_cottage"

    def save_png(arr, path):
        import numpy as np
        h, w = arr.shape[0], arr.shape[1]
        out = bpy.data.images.new("hac_stitch_tmp", w, h, alpha=False)
        out.pixels.foreach_set(np.ascontiguousarray(arr).ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)

    def render(sc, path):
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    # the game's Build view (Config camera: pitch 51.95 deg landscape, FieldOfView 70 vertical, no yaw), B63 method
    PITCH, VFOV, RES_BUILD = 51.95, 70.0, (1688, 780)

    def build_cam(half=32.0, top=7.0, fill=0.86):
        p = RAD(PITCH)
        f = V((0, -math.cos(p), -math.sin(p)))
        u = V((0, -math.sin(p), math.cos(p)))
        r = f.cross(u)
        ty = math.tan(RAD(VFOV) / 2)
        tx = ty * RES_BUILD[0] / RES_BUILD[1]
        pts = [V((sx * half, sy * half, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0.0, top)]

        def ndc(C):
            ys, xs = [], []
            for P in pts:
                v = P - C
                zc = v.dot(f)
                if zc <= 0:
                    return None
                ys.append(v.dot(u) / (zc * ty))
                xs.append(v.dot(r) / (zc * tx))
            return ys, xs
        d = 10.0
        while d < 400:
            lo, hi = -40.0, 40.0
            for _ in range(40):
                mid = (lo + hi) / 2
                res = ndc(V((0, mid, 0)) - f * d)
                if res is None:
                    break
                ys, xs = res
                if (max(ys) + min(ys)) / 2 > 0:
                    hi = mid
                else:
                    lo = mid
            res = ndc(V((0, (lo + hi) / 2, 0)) - f * d)
            if res and max(res[0]) - min(res[0]) <= 2 * fill and max(abs(x) for x in res[1]) <= fill:
                T = V((0, (lo + hi) / 2, 0))
                return T - f * d, T
            d += 0.25
        raise RuntimeError("no camera distance")

    IDS = [b[0] for b in BUILDINGS]
    HEIGHT = {}

    def cell(i, j):
        return (28.0 - 8.0 * i, 28.0 - 8.0 * j)

    # cells on the plot (8 x 8): cottage, then the four, middle row, one empty cell between neighbours' lots
    BUILD_CELLS = {"ref_cottage": (1, 3), "void_orrery_tower": (2, 3), "void_nebula_conservatory": (3, 3),
                   "void_eclipse_observatory": (5, 3), "void_constellation_palace": (6, 3)}

    def r_build(night):
        tag = "night" if night else "day"
        sc = scene_for("r_build", RES_BUILD, night=night)
        plot_floor(sc, night=night)
        ref_cottage()
        for cname, (i, j) in BUILD_CELLS.items():
            x, y = cell(i, j)
            place(sc, cname, x, y)
        C, T = build_cam()
        co = look_cam(sc, C, T, vfov=VFOV)
        paths = []
        full = os.path.join(EVID, "B74_buildcam_all4_%s.png" % tag)
        K.do_render(sc, full)
        paths.append(full)
        if not night:
            for bid in IDS:                                # same camera position, zoomed on one building
                i, j = BUILD_CELLS[bid]
                x, y = cell(i, j)
                co.data.angle_y = RAD(VFOV / 2.3)
                co.rotation_euler = (V((x, y, HEIGHT[bid] * 0.5)) - C).normalized().to_track_quat(
                    "-Z", "Y").to_euler()
                p = os.path.join(EVID, "B74_%s_buildcam.png" % SHORT[bid])
                K.do_render(sc, p)
                paths.append(p)
        bpy.data.scenes.remove(sc)
        return paths

    def r_single(bid, kind):
        h = HEIGHT[bid]
        night = kind == "night"
        sc = scene_for("r_single", (1200, 1400), night=night, samples=48)
        plot_floor(sc, n=3, night=night)
        place(sc, bid)
        tgt = (0, 0, h * 0.47)
        if kind == "street":                   # a player on the sidewalk: low, front three-quarter
            loc = orbit(h * 1.05 + 6.0, 4.0, -28.0, (0, 0, h * 0.47))
            loc.z = 2.6
            look_cam(sc, loc, tgt, lens=30)
        else:                                  # night: front three-quarter, a little higher
            look_cam(sc, orbit(h * 1.2 + 7.0, 16.0, 32.0, tgt), tgt, lens=40)
        return render(sc, os.path.join(EVID, "B74_%s_%s.png" % (SHORT[bid], kind)))

    def r_sheet(night):
        tag = "night" if night else "day"
        order = ["ref_cottage"] + IDS
        names = {"ref_cottage": "Stargazer Cottage\nLegendary  12.0"}
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            names[bid] = "%s\n%s  %.1f" % (name, rar, HEIGHT[bid])
        sc = scene_for("r_sheet", (3000, 1800), night=night, samples=48)
        ref_cottage()
        sp = 10.0
        n = len(order)
        xs = [(n - 1 - i - (n - 1) / 2) * sp for i in range(n)]     # image left = +X (camera looks along -Y)
        for i, c in enumerate(order):
            K.tile(sc, xs[i], 0.0, 0.0, half=3.95)
            place(sc, c, xs[i], 0.0, 0.0)
        elev = 10.0
        tgt = V((0, 0, 11.6))
        W = sp * n + 1.0
        cam = look_cam(sc, orbit(150.0, elev, 0.0, tgt), tgt, ortho=W)
        col = (0.92, 0.9, 0.75) if night else (0.10, 0.12, 0.22)
        for i, c in enumerate(order):                      # under the lots (front edge projects at about -0.43)
            cam_label(sc, cam, names[c], -xs[i] / W, -0.445, size=0.42, colour=col, align="CENTER")
        cam_label(sc, cam, "void_v2 high (B74) with the Stargazer Cottage (void_v1) for scale - %s" % tag,
                  -0.49, 0.48, size=0.38, colour=col)
        return render(sc, os.path.join(EVID, "B74_sheet_all4_%s.png" % tag))

    def renders():
        os.makedirs(EVID, exist_ok=True)
        out = [r_sheet(False), r_sheet(True)]
        for bid in IDS:
            out += [r_single(bid, "street"), r_single(bid, "night")]
        out += r_build(False) + r_build(True)
        return out

    def save_blend():
        for sc in list(bpy.data.scenes):
            if sc.name.startswith("r_"):
                bpy.data.scenes.remove(sc)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    def main(mode):
        sc, info = build()
        st, ok = stats(info)
        for bid in st:
            HEIGHT[bid] = st[bid]["height"]
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "ok",
                                                                "inBand")} for b in st}}
        if mode == "stats":
            return result
        assert ok, "a building is over budget / envelope"
        if mode in ("all", "export"):
            K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, GENERATOR)
            convert()
        save_blend()
        if mode in ("all", "renders"):
            result["renders"] = renders()
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
SIG_NOTE = ("Ordinary one-template building: Base / stage1_lights / stage2_extras / stage3_resident, NO Anim parts. "
            "The Mythic / Celestial reveal (HatchTierMythic / HatchTierCelestial) and the placement moment "
            "(Signature.luau) need nothing else from the art: the theme-signature path reads the CollisionBox (crown "
            "= its top centre) and sweeps every part under stage1_lights bottom to top. 'void_mythic' / "
            "'void_celestial' follow the <theme>_<rarity> convention but are NOT in SignatureData.themes / "
            "tools/signature_to_luau.py THEME_SIGS yet (code work): until then Signature.entryFor falls back to the "
            "generic rise + signature_mythic / signature_celestial.")


def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked), then the high manifest +
    the DRAFT Luau manifest B74_scratch/VoidHighManifest.luau"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="void_v2_high")
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = "void"
    m["set"] = "void_v2"
    m["part"] = "void_v2 part 2 (B74): Mythic + Celestial"
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/void_v2/rbxmesh/void_{orrery_tower,nebula_conservatory,eclipse_observatory,"
                 "constellation_palace}_*.mesh + art/export/void_v2/" + PALETTE_FILE +
                 " into <Studio content>/HAC/void_v2/ (one flat folder, shared with B73's files)")
    m["order"] = [b[0] for b in BUILDINGS]
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = "void_v2_high"
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
        b["signatureNote"] = SIG_NOTE
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(m, indent=1) + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(SCRATCH, exist_ok=True)
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_void_v2_high.py from art/export/void_v2/manifest_high.json. Do not "
                 "hand-edit. DRAFT (M13P3 B74): the code worker merges it.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh in the manifest (kit check) + envelope, band, palette and Luau in sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and list(m["buildings"]) == [b[0] for b in BUILDINGS], "manifest ids"
    for bid, name, fam, rar, sig, hmax in BUILDINGS:
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b["name"] == name and b.get("signature") == sig, bid
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        assert BANDS[rar][0] - 1e-3 <= hi[1] <= BANDS[rar][1] + 1e-3, (bid, "height band", hi[1])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert b["tris"] <= b["budget"] and b["parts"] <= K.MAX_PARTS, bid
        lights = [o for o in b["objects"].values() if o["group"] == "stage1_lights"]
        assert lights and all(o["emissive"] and len(o["colours"]) == 1 for o in lights), (bid, "lights")
        assert all(o["mesh"].startswith(bid + "_") for o in b["objects"].values()), (bid, "mesh name prefix")
        print("  %-26s %-9s tris %4d/%4d  height %5.2f / %4.1f  size %s" % (bid, rar, b["tris"], b["budget"], hi[1],
                                                                          hmax, b["size"]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == m, "VoidHighManifest.luau out of sync"
    print("[void_v2_high] check OK: %d meshes, manifest + draft Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[void_v2_high] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
