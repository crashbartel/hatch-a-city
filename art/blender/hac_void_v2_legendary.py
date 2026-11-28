"""Hatch a City - Void set v2, part 1: the two other Void LEGENDARY buildings (worker B73, M13 Part 3 Phase B).
Report: docs/m13/B73_void_legendary_art.md. NOT wired into the game: the manifest is a draft in
B73_scratch/VoidManifest_v2_legendary.luau (the code worker B72 merges it); nothing under src/ or studio/ is touched.

  void_comet_bakery      Comet Bakery (Legendary, Shop): violet loaf-roofed night bakery, display window under a striped
                         awning, a brick bread oven with a tall warm chimney; signature = the comet weather vane (a chunky
                         star head on a pole, a three-strand gold / yellow / violet tail sweeping over the roof)
  void_moonwell_garden   Moonwell Garden (Legendary, Green): a walled star garden, round moon gate at the front, a round
                         stone well holding a glowing moon (lit water), hedges, flowers, a bench, two cypress trees;
                         signature = the crescent moon rising over the well
Each is SIX build pieces sharing ONE origin (ground centre), in build order foundation, walls, roof, trim, chimney,
signature (+ stage1_lights, the lit panes / lantern glass / well water, ONE emissive colour), plus a merged <id>_full.
Slot meanings for the garden: walls = garden walls + well drum, roof = moon gate + well frame, trim = planting +
lanterns, chimney = two cypress trees.

Same pipeline as art/blender/hac_void_v1.py (B63), which is IMPORTED READ-ONLY for its helpers (frustum, star, the
render helpers) and its palette; the shared kit hac_suburban_kit.py is re-pointed at runtime, never edited.
Palette = suburban 0..38 + B63's vd_* 39..61 (same columns) + 2 new vd2_* columns -> hac_void_v2_legendary_palette.png.
Export dir art/export/void_v2/ (shared set folder with B74: every file here starts with a building id or carries
"legendary" in its name). 1 unit = 1 stud, front = Blender +Y (Roblox -Z), +Z up.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_void_v2_legendary.py -- <mode>
Modes: stats | renders | export | all   (as hac_void_v1.py)
Plain Python 3:
  python art/blender/hac_void_v2_legendary.py --check
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only, re-pointed below
import hac_void_v1 as V1              # noqa: E402  B63's script, read-only (helpers + vd_* palette); never edited

SET = "void_v2"
EXPORT = os.path.join(PROJ, "art", "export", SET)
EVID = os.path.join(PROJ, "evidence", "2026-11-18", "m13p3b")
BLEND = os.path.join(HERE, "hac_void_v2_legendary.blend")
SCRATCH = os.path.join(PROJ, "B73_scratch")
LUAU = os.path.join(SCRATCH, "VoidManifest_v2_legendary.luau")
BUILD_JSON = "build_legendary.json"
MANIFEST = "manifest_legendary.json"
PALETTE_FILE = "hac_void_v2_legendary_palette.png"
MESH_PREFIX = "rbxasset://HAC/%s/" % SET
FORMAT = "hac-void-v1/1"              # the format studio/ImportVoid.luau asserts (same shape as void_v1)
GENERATOR = "art/blender/hac_void_v2_legendary.py"

NEW_COLOURS = [
    ("vd2_hedge",  "3E7F6E", False),   # teal-green night hedges and cypress trees (garden)
    ("vd2_glow",   "FFF4C9", False),   # comet head core / moon face (pale glow; never white)
]
assert [c[0] for c in K.PALETTE[39:41]] == ["vd_stone", "vd_stone_dark"], "B63 palette changed"
K.PALETTE = list(K.PALETTE[:39 + len(V1.VOID_COLOURS)]) + NEW_COLOURS
# round 2: the palette was full (64 / 64), so two suburban columns this set never uses (resident shirt / eye) carry the
# signature glow colours. Only untextured Neon parts use them, so a cached older copy of the PNG changes nothing.
GLOW_COLOURS = {"pale": ("vd2_lit_glow", "FFE08A", True), "violet": ("vd2_lit_violet", "B77CFF", True)}
assert [K.PALETTE[i][0] for i in (35, 36)] == ["shirt", "eye"]
K.PALETTE[35], K.PALETTE[36] = GLOW_COLOURS["pale"], GLOW_COLOURS["violet"]
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX

BUILD_ORDER = ["foundation", "walls", "roof", "trim", "chimney", "signature"]
BAKERY, GARDEN = "void_comet_bakery", "void_moonwell_garden"
BUILDINGS = {
    BAKERY: {"name": "Comet Bakery", "family": "Shop", "label": "comet vane",
             "slots": {"chimney": "bread oven + chimney", "signature": "comet weather vane"}},
    GARDEN: {"name": "Moonwell Garden", "family": "Green", "label": "crescent moon",
             "slots": {"walls": "garden walls + well drum", "roof": "moon gate + well frame",
                       "trim": "planting, lanterns", "chimney": "two cypress trees",
                       "signature": "the crescent moon"}},
}
BIDS = [BAKERY, GARDEN]
# round 2: the placed template (<id>_full) splits the signature's glowing faces into emissive stage1_lights objects;
# the merged mesh gets a new file name (Studio caches meshes by name). The six reveal pieces are unchanged.
FULL_OBJ = {b: b + "_full_b" for b in BIDS}
GLOW_OBJ = {BAKERY: {"pale": BAKERY + "_stage1_lights_signature", "violet": BAKERY + "_stage1_lights_signature_violet"},
            GARDEN: {"pale": GARDEN + "_stage1_lights_signature"}}
SPLIT_TRIS = {BAKERY: 12, GARDEN: 0}      # the comet's three tail strands are cut once each (pale | violet): +4 tris each
BUDGET = K.BUDGET["Legendary"]          # 2,400 for the whole template (pieces + lights)
ASSETS = []
for _b in BIDS:
    ASSETS.append((_b, BUILDINGS[_b]["name"], _b, BUDGET, True))
    ASSETS.append((_b + "_full", BUILDINGS[_b]["name"] + " (merged)", _b + "_full", BUDGET, True))
FOOT = K.FOOT
HEIGHT_CAP = K.HEIGHT_LIMIT["Legendary"]

IN_BLENDER = V1.IN_BLENDER

# ================================================================== Blender side
if IN_BLENDER:
    import bpy
    from mathutils import Vector as V, Matrix
    RAD = math.radians
    star, frustum, rng_for = V1.star, V1.frustum, V1.rng_for

    # -------------------------------------------------------------- shared geometry helpers
    def arc_band(b, ro, ri, t0, t1, n, y0, y1, mat, M=None, inner=None, cap=None, ends=None, closed=False):
        """closed solid band between an outer and an inner (elliptic) arc in the local XZ plane, extruded along local Y
        from y0 to y1, then M. ro / ri = (rx, rz). All faces are convex quads (8 n + 4 tris; 8 n closed)."""
        M = M or Matrix.Identity(4)
        m = n if closed else n + 1
        ts = [t0 + (t1 - t0) * i / n for i in range(m)]
        bm = b.bm

        def ring(r, y):
            return [bm.verts.new(M @ V((r[0] * math.cos(t), y, r[1] * math.sin(t)))) for t in ts]
        Of, Ob, If, Ib = ring(ro, y1), ring(ro, y0), ring(ri, y1), ring(ri, y0)
        for i in range(n):
            j = (i + 1) % m
            b._face((Ob[i], Ob[j], Of[j], Of[i]), mat)
            b._face((If[i], If[j], Ib[j], Ib[i]), inner or mat)
            b._face((Of[i], Of[j], If[j], If[i]), cap or mat)
            b._face((Ib[i], Ib[j], Ob[j], Ob[i]), cap or mat)
        if not closed:
            for k in (0, m - 1):
                b._face((Ob[k], Of[k], If[k], Ib[k]), ends or cap or mat)

    def ribbon(b, pts, widths, th, nrm, mats):
        """a tapering ribbon with thickness along a polyline in the plane with normal nrm; mats[k] colours segment k"""
        bm = b.bm
        N = V(nrm).normalized()
        rings = []
        for k, P in enumerate(pts):
            a = pts[max(k - 1, 0)]
            c = pts[min(k + 1, len(pts) - 1)]
            s = N.cross(c - a).normalized()
            w = widths[k] / 2
            rings.append([bm.verts.new(P + s * w * sx + N * th / 2 * sy) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
        for k in range(len(rings) - 1):
            A, B = rings[k], rings[k + 1]
            for q in range(4):
                r = (q + 1) % 4
                b._face((A[q], A[r], B[r], B[q]), mats[k])
        b._face(list(reversed(rings[0])), mats[0])
        b._face(rings[-1], mats[-1])

    def crescent(b, C, U, Up, N, R, r, d, ang, th, face, side, n=12):
        """crescent moon: outer circle R minus an inner circle r whose centre is d away at angle ang (deg, in the
        plane U / Up); thickness th along N. Closed solid; the two horn tips are single vertices per face."""
        a = (R * R - r * r + d * d) / (2 * d)
        h = math.sqrt(max(R * R - a * a, 1e-6))
        to = math.atan2(h, a)
        ti = math.atan2(h, a - d)
        ca, sa = math.cos(RAD(ang)), math.sin(RAD(ang))

        def p2(x, y):                                       # rotate by ang in the plane
            return x * ca - y * sa, x * sa + y * ca
        outer, inner = [], []
        for k in range(n + 1):
            f = k / n
            t = to + (2 * math.pi - 2 * to) * f
            outer.append(p2(R * math.cos(t), R * math.sin(t)))
            t2 = ti + (2 * math.pi - 2 * ti) * f
            inner.append(p2(d + r * math.cos(t2), r * math.sin(t2)))
        inner[0], inner[-1] = outer[0], outer[-1]
        bm = b.bm

        def layer(s):
            o = [bm.verts.new(C + U * x + Up * y + N * s) for x, y in outer]
            i = [o[0]] + [bm.verts.new(C + U * x + Up * y + N * s) for x, y in inner[1:-1]] + [o[-1]]
            return o, i
        Fo, Fi = layer(th / 2)
        Bo, Bi = layer(-th / 2)
        for k in range(n):
            for O, I, rev in ((Fo, Fi, False), (Bo, Bi, True)):
                q = [O[k], O[k + 1], I[k + 1], I[k]]
                q = [v for idx, v in enumerate(q) if v not in q[:idx]]
                b._face(list(reversed(q)) if rev else q, face)
            b._face((Fo[k], Bo[k], Bo[k + 1], Fo[k + 1]), side)
            b._face((Fi[k + 1], Bi[k + 1], Bi[k], Fi[k]), side)

    def facade_M(x, y):
        return Matrix.Translation((x, y, 0.0))

    def arch_prof(hw, z0, zs, n=6, k=1.0):
        """door / window profile (x, z): straight sides to zs, then a half circle of radius hw (scaled k in z)"""
        return [(-hw, z0), (hw, z0)] + [(hw * math.cos(math.pi * i / n), zs + k * hw * math.sin(math.pi * i / n))
                                        for i in range(n + 1)]

    def lantern(b, lit, x, y, z, s=1.0, wall=True):
        """small iron lantern (glass to lit); wall=True hangs it off a wall facing +Y"""
        if wall:
            b.box((x, y + 0.07 * s, z + 0.12 * s), (0.08 * s, 0.14 * s, 0.4 * s), "vd_iron")
            b.box((x, y + 0.24 * s, z + 0.3 * s), (0.06 * s, 0.36 * s, 0.06 * s), "vd_iron")
            y = y + 0.4 * s
        b.box((x, y, z - 0.17 * s), (0.3 * s, 0.3 * s, 0.05 * s), "vd_iron")
        b.cone((x, y, z + 0.17 * s), 0.26 * s, 0.2 * s, "vd_iron", sides=4, rot=45)
        b.box((x, y, z + 0.385 * s), (0.08 * s, 0.08 * s, 0.08 * s), "vd_gold")
        lit.box((x, y, z), (0.22 * s, 0.22 * s, 0.32 * s), "lit")

    def plane_basis(tilt):
        """U = screen right seen from the front (-X), N = facing the front camera tilted up by `tilt` deg, Up in plane"""
        a = RAD(tilt)
        U = V((-1.0, 0.0, 0.0))
        N = V((0.0, math.cos(a), math.sin(a)))
        return U, N.cross(U), N                       # Up = (0, -sin, cos)

    # ============================================================== COMET BAKERY (front = +Y; screen right = -X)
    BK_X, BK_Y0, BK_Y1 = 2.75, -2.55, 1.45           # wall box: x +-BK_X, y BK_Y0..BK_Y1 (front face y = BK_Y1)
    BK_Z0, BK_Z1 = 0.55, 3.85                        # plinth top, eave line
    RF_RX, RF_RZ, RF_T = 3.08, 2.7, 0.24             # loaf roof: outer half-ellipse radii, shell thickness
    RF_TOP = BK_Z1 + RF_RZ                           # 6.55
    OVEN_X, OVEN_Y = -2.78, 0.25                     # the bread oven on the screen-right wall
    VANE_X, VANE_Y = -0.75, -0.6

    def roof_z(x):
        return BK_Z1 + RF_RZ * math.sqrt(max(0.0, 1 - (x / RF_RX) ** 2))

    def bk_foundation(b, rng):
        G = K.lot(b)
        b.cbox(0, (BK_Y0 + BK_Y1) / 2 + 0.05, 2 * BK_X + 0.5, BK_Y1 - BK_Y0 + 0.5, 0.02, BK_Z0, "vd_stone_dark", 0.18,
               top="vd_stone")
        # front terrace (stone) the width of the shop, one step down to the path
        b.bounds(-2.6, 2.6, BK_Y1 + 0.2, BK_Y1 + 1.25, 0.02, 0.36, "vd_stone_dark")
        b.box((0, BK_Y1 + 0.72, 0.36), (5.2, 1.05, 0.05), "vd_stone")
        b.bounds(-1.85, -0.85, BK_Y1 + 1.2, BK_Y1 + 1.6, 0.02, 0.22, "vd_stone")           # step to the door
        K.path_strip(b, -1.75, -0.95, BK_Y1 + 1.6, 3.58, G, mat="path_stone")
        # two potted bay trees flanking the shop front (pots indigo, gold rim)
        for x in (2.35, 0.05):
            b.cyl((x, BK_Y1 + 0.95, 0.38), 0.2, 0.36, "vd_wall_dark", sides=6, r2=0.25)
            b.cyl((x, BK_Y1 + 0.95, 0.72), 0.27, 0.05, "vd_gold", sides=6)
            b.ico((x, BK_Y1 + 0.95, 1.08), 0.32, "vd_leaf", sub=1, under="leaf_dark")
        # a little bench on the terrace, screen left
        b.bounds(1.0, 1.9, BK_Y1 + 0.9, BK_Y1 + 1.2, 0.62, 0.7, "vd_door")
        for x in (1.08, 1.82):
            b.bounds(x - 0.05, x + 0.05, BK_Y1 + 0.95, BK_Y1 + 1.15, 0.36, 0.62, "vd_iron")

    def bk_walls(b, rng):
        """violet shop box, dark foot band, cream corner pilasters; the top is closed (warm wood) as in B63"""
        b.prism([(-BK_X, BK_Y0), (BK_X, BK_Y0), (BK_X, BK_Y1), (-BK_X, BK_Y1)], BK_Z0 - 0.02, BK_Z1,
                "vd_egg_violet", top="vd_attic")
        b.bounds(-BK_X - 0.05, BK_X + 0.05, BK_Y0 - 0.05, BK_Y1 + 0.05, BK_Z0 - 0.02, BK_Z0 + 0.3, "vd_wall_dark")
        for sx in (-1, 1):
            for y in (BK_Y0, BK_Y1):
                b.box((sx * (BK_X - 0.08), y, (BK_Z0 + BK_Z1) / 2 + 0.15), (0.34, 0.34, BK_Z1 - BK_Z0 - 0.3),
                      "vd_cream")

    def bk_roof(b, rng):
        """the loaf roof: a half-ellipse barrel running front to back (the facade gets an arched top, the tympanum
        in the wall colour), a midnight shell with gold arched edges, gold scoring stars along the crown"""
        n = 10
        prof = [(BK_X * math.cos(math.pi * i / n), BK_Z1 - 0.02 + (RF_RZ - 0.18) * math.sin(math.pi * i / n))
                for i in range(n + 1)]
        b.prism_y(prof, BK_Y0, BK_Y1, "vd_roof_dark", cap="vd_egg_violet")
        M = Matrix.Translation((0, 0, BK_Z1 - 0.06))
        arc_band(b, (RF_RX, RF_RZ), (RF_RX - RF_T, RF_RZ - RF_T), 0.0, math.pi, n, BK_Y0 - 0.3, BK_Y1 + 0.32,
                 "vd_roof", M=M, inner="vd_roof_dark", cap="vd_gold", ends="vd_gold")
        # a lighter band across the loaf (the "score" of the bread), two of them
        for y in (-1.55, 0.05):
            arc_band(b, (RF_RX + 0.04, RF_RZ + 0.04), (RF_RX - 0.05, RF_RZ - 0.05), 0.12, math.pi - 0.12, 8,
                     y - 0.13, y + 0.13, "vd_roof_light", M=M)
        # gold stars on the shell (both slopes and the crown)
        for t, y, r in ((0.5 * math.pi, -2.3, 0.26), (0.5 * math.pi, 0.95, 0.26), (0.32 * math.pi, -0.75, 0.24),
                        (0.7 * math.pi, -0.8, 0.24), (0.18 * math.pi, 0.75, 0.2), (0.84 * math.pi, 0.8, 0.2),
                        (0.2 * math.pi, -2.25, 0.2), (0.8 * math.pi, -2.2, 0.2)):
            x, z = RF_RX * math.cos(t), BK_Z1 - 0.06 + RF_RZ * math.sin(t)
            nn = V((math.cos(t) / RF_RX, 0.0, math.sin(t) / RF_RZ)).normalized()
            star(b, V((x, y, z)) + nn * 0.01, nn, r, "vd_gold", points=5 if r > 0.25 else 4, spin=rng.uniform(0, 72))

    def bk_trim(b, lit, rng):
        FY = BK_Y1
        # display window (screen left = +X): cream frame, lit pane, muntins, a sill with three loaves
        x0, x1, z0, z1 = 0.25, 2.3, 1.05, 2.95
        cx = (x0 + x1) / 2
        b.bounds(x0 - 0.14, x1 + 0.14, FY - 0.02, FY + 0.1, z0 - 0.14, z1 + 0.14, "vd_cream")
        lit.bounds(x0, x1, FY + 0.1, FY + 0.13, z0, z1, "lit")
        for x in (cx - 0.34, cx + 0.34):
            b.bounds(x - 0.04, x + 0.04, FY + 0.1, FY + 0.17, z0, z1, "vd_cream")
        b.bounds(x0, x1, FY + 0.1, FY + 0.17, 2.3, 2.38, "vd_cream")
        b.bounds(x0 - 0.22, x1 + 0.22, FY, FY + 0.42, z0 - 0.2, z0 - 0.06, "vd_cream")         # sill / shelf
        for i, x in enumerate((cx - 0.62, cx, cx + 0.62)):
            b.ico((x, FY + 0.27, z0 + 0.06), 0.24, "shingle_honey", sub=1, scale_=(1.25, 0.75, 0.62),
                  under="vd_door")
        # striped awning over the display window: 6 stripes cream / orchid, scalloped valance
        ax0, ax1, n = x0 - 0.3, x1 + 0.3, 6
        zt, zf, depth = 3.42, 2.95, 0.95
        slope = math.atan2(zt - zf, depth)
        R = K.rot_xyz(x=-math.degrees(slope))
        L = math.hypot(depth, zt - zf)
        w = (ax1 - ax0) / n
        for i in range(n):
            mat = "vd_cream" if i % 2 == 0 else "vd_nebula"
            xc = ax0 + w * (i + 0.5)
            b.box((xc, FY + depth / 2, (zt + zf) / 2), (w + 0.002, L, 0.07), mat, R)
            b.prism_y([(xc - w / 2, zf + 0.02), (xc + w / 2, zf + 0.02), (xc, zf - 0.26)], FY + depth - 0.03,
                      FY + depth + 0.01, mat)
        for x in (ax0 + 0.05, ax1 - 0.05):                                                        # two iron arms
            b.box((x, FY + depth / 2, zf + 0.12), (0.05, depth, 0.05), "vd_iron")
        # door (screen right): cream arched frame, wood door, round lit window, gold knob, hood star
        dx = -1.35
        M = facade_M(dx, FY)
        b.prism_y([(x * 1.25, BK_Z0 + (z - BK_Z0) * 1.07) for x, z in arch_prof(0.5, BK_Z0, BK_Z0 + 1.6)],
                  -0.03, 0.09, "vd_cream", M=M)
        b.prism_y(arch_prof(0.5, BK_Z0, BK_Z0 + 1.6), 0.05, 0.15, "vd_door", M=M)
        lit.cyl((dx, FY + 0.16, BK_Z0 + 1.55), 0.19, 0.03, "lit", sides=8, R=K.rot_xyz(x=-90), rot=22.5)
        b.cyl((dx, FY + 0.12, BK_Z0 + 1.55), 0.27, 0.06, "vd_cream", sides=8, R=K.rot_xyz(x=-90), rot=22.5)
        b.box((dx + 0.3, FY + 0.18, BK_Z0 + 0.95), (0.1, 0.08, 0.1), "vd_gold")
        star(b, (dx, FY + 0.06, BK_Z0 + 2.6), (0, 1, 0), 0.3, "vd_gold", points=5, up=0.08, down=0.05)
        lantern(b, lit, -2.25, FY, 2.4)
        # the half-moon window in the tympanum: cream half disc, lit half disc, sunburst muntins
        tz = BK_Z1 + 0.12
        hd = [(1.18 * math.cos(math.pi * i / 8), tz + 1.18 * math.sin(math.pi * i / 8)) for i in range(9)]
        b.prism_y(hd, FY - 0.02, FY + 0.08, "vd_cream")
        lit.prism_y([(x * 0.82, tz + (z - tz) * 0.82) for x, z in hd], FY + 0.08, FY + 0.11, "lit")
        b.box((0, FY + 0.1, tz + 0.02), (2.36, 0.1, 0.12), "vd_cream")
        for a in (36, 72, 108, 144):
            Ra = K.rot_xyz(y=-a)
            b.box(V((0.0, FY + 0.12, tz)) + Ra @ V((0.5, 0, 0)), (1.0, 0.05, 0.06), "vd_cream", Ra)
        b.cyl((0, FY + 0.12, tz), 0.16, 0.06, "vd_gold", sides=6, R=K.rot_xyz(x=-90))
        # two arched windows on the screen-left wall (+X)
        for y in (-1.6, 0.0):
            Rw = K.rot_xyz(z=-90)
            Mw = Matrix.Translation((BK_X, y, 0)) @ Rw.to_4x4()
            b.prism_y([(x * 1.3, 1.45 + (z - 1.45) * 1.12) for x, z in arch_prof(0.36, 1.45, 2.35, n=4)],
                      -0.03, 0.08, "vd_cream", M=Mw)
            lit.prism_y(arch_prof(0.36, 1.45, 2.35, n=4), 0.08, 0.11, "lit", M=Mw)
            b.box(Mw @ V((0, 0.12, 1.32)), (0.4, 1.0, 0.09), "vd_cream", Rw)

    def bk_chimney(b, rng):
        """the bread oven against the screen-right wall: brick drum + dome, glowing-ember mouth (painted, not lit),
        a tall brick stack past the roof with a gold band, an iron cap, a pot and two puffs of lilac smoke"""
        x, y = OVEN_X, OVEN_Y
        b.cyl((x, y, 0.18), 0.82, 0.72, "brick", sides=8, rot=22.5, top="brick")
        b.cyl((x, y, 0.88), 0.82, 0.3, "brick", sides=8, r2=0.68, rot=22.5)              # stepped brick dome
        b.cyl((x, y, 1.16), 0.68, 0.22, "brick", sides=8, r2=0.4, rot=22.5)
        b.cyl((x, y, 1.47), 0.2, 0.12, "vd_gold", sides=6)
        Mo = facade_M(x, y + 0.7)
        b.prism_y(arch_prof(0.36, 0.3, 0.62, n=4), -0.05, 0.12, "vd_iron", M=Mo)
        b.prism_y([(px * 0.75, 0.3 + (pz - 0.3) * 0.8) for px, pz in arch_prof(0.36, 0.3, 0.62, n=4)], 0.1, 0.16,
                  "maple", M=Mo)
        # the stack rises from the oven's back, outside the eave, past the roof
        sx, sy, w = -3.12, -0.75, 0.66
        b.box((sx, sy, 0.2 + 3.9), (w, w, 7.8), "brick")
        b.box((sx, sy, 3.6), (w + 0.1, w + 0.1, 0.18), "vd_gold")
        b.box((sx, sy, 6.3), (w + 0.08, w + 0.08, 0.14), "vd_stone_dark")
        b.box((sx, sy, 8.08), (w + 0.18, w + 0.18, 0.16), "vd_iron")
        b.cyl((sx, sy, 8.16), 0.16, 0.34, "vd_brass_dark", sides=6)
        b.ico((sx + 0.18, sy + 0.05, 8.95), 0.34, "flower_lilac", sub=1, scale_=(1, 1, 0.8))
        b.ico((sx + 0.55, sy + 0.12, 9.55), 0.26, "flower_lilac", sub=1, scale_=(1, 1, 0.8))
        for i in range(3):
            b.box((sx + rng.uniform(-0.15, 0.15), sy + w / 2, 4.4 + 0.55 * i), (0.26, 0.05, 0.12), "vd_door")

    def bk_signature(b, rng, glow=None):
        """the comet weather vane: an iron pole with gold cross arms on the crown; a chunky pale star head with a gold
        back plate; three tapering tail strands (pale yellow / gold-orange / violet) sweeping to screen left and down,
        tilted toward the Build camera; three sparkles along the tail"""
        base = V((VANE_X, VANE_Y, roof_z(VANE_X) - 0.15))
        top = 9.9
        b.cyl(base, 0.2, 0.18, "vd_gold", sides=6)
        b.cyl(base, 0.07, top - base.z, "vd_iron", sides=6)
        b.box((VANE_X, VANE_Y, 7.55), (1.3, 0.07, 0.07), "vd_gold")
        b.box((VANE_X, VANE_Y, 7.55), (0.07, 1.3, 0.07), "vd_gold")
        b.ico((VANE_X, VANE_Y, 7.55), 0.13, "vd_gold", sub=1)
        U, Up, N = plane_basis(28.0)
        H = V((VANE_X, VANE_Y, top + 0.55))
        star(b, H - N * 0.12, N, 1.12, "vd_gold", points=5, inner=0.48, up=0.12, down=0.22, spin=90)
        gb, gm = (glow["pale"], "vd2_lit_glow") if glow else (b, "vd2_glow")
        star(gb, H + N * 0.02, N, 0.86, gm, points=5, inner=0.5, up=0.3, down=0.08, spin=90)
        # tail: centrelines in the plane, from the head toward screen left (-U) and down
        strands = [(0.36, 1.0, 0.62, ["vd2_glow", "flower_yellow", "flower_yellow", "vd_gold", "vd_gold", "maple",
                                      "maple", "vd_nebula"]),
                   (0.0, 0.86, 0.5, ["flower_yellow", "vd_gold", "vd_gold", "maple", "maple", "vd_nebula",
                                     "vd_nebula", "vd_nebula_soft"]),
                   (-0.36, 0.7, 0.42, ["vd_gold", "maple", "vd_nebula", "vd_nebula", "vd_nebula_soft",
                                       "vd_nebula_soft", "vd_egg_violet", "vd_egg_violet"])]
        n = 8
        for off, length, w0, mats in strands:
            pts, ws = [], []
            for k in range(n + 1):
                s = k / n
                u = -(0.45 + 3.7 * length * s)
                v = off * (1.0 + 0.9 * s) - 1.5 * length * s ** 1.7 + 0.45 * math.sin(math.pi * s) * length
                pts.append(H + U * u + Up * v - N * 0.05)
                ws.append(w0 * (1.0 - 0.9 * s) + 0.03)
            if not glow:
                ribbon(b, pts, ws, 0.16, N, mats)
                continue
            kinds = ["violet" if m in ("maple", "vd_nebula", "vd_nebula_soft", "vd_egg_violet") else "pale" for m in mats]
            i0 = 0
            for i in range(1, n + 1):                    # one ribbon per run of one glow colour (runs share a point)
                if i == n or kinds[i] != kinds[i0]:
                    k = kinds[i0]
                    ribbon(glow[k], pts[i0:i + 1], ws[i0:i + 1], 0.16, N, [GLOW_COLOURS[k][0]] * (i - i0))
                    i0 = i
        for u, v, r in ((-2.4, 0.55, 0.2), (-3.4, -0.75, 0.16), (-1.6, -1.05, 0.14)):
            star(gb, H + U * u + Up * v + N * 0.05, N, r, gm, points=4, up=0.08, down=0.08, spin=rng.uniform(0, 90))

    # ============================================================== MOONWELL GARDEN
    GW, GT, GH = 3.18, 0.4, 1.35            # wall centreline (+-), thickness, height (top of body)
    GATE_HALF = 1.25                        # half gap in the front wall
    MG_R, MG_RI, MG_Z = 1.95, 1.48, 1.98    # moon gate ring outer / inner radius, centre height
    WELL = V((0.0, -0.35, 0.0))
    WELL_R, WELL_TOP = 1.05, 1.2

    def gd_foundation(b, rng):
        G = K.lot(b)
        frustum(b, G - 0.02, G + 0.07, 2.35, 2.35, "vd_stone_dark", sides=12, top="vd_stone", cx=WELL.x, cy=WELL.y)
        K.path_strip(b, -0.6, 0.6, WELL.y + 2.2, 3.58, G, mat="path_stone")
        for x, y, rz in ((-2.0, -1.75, 20), (2.0, -1.75, -20), (-2.05, 1.2, -15), (2.05, 1.2, 15)):
            K.stepping_stones(b, [(x, y, rz)], z=G, size=(0.6, 0.45))

    def gd_walls(b, rng):
        """low indigo stone walls with lavender coping round the lot, a gap at the front for the moon gate, square
        corner piers with gold caps; the round stone well drum in the middle"""
        z0, z1 = 0.05, GH
        runs = [(-GW, GW, -GW, -GW), (-GW, -GW, -GW, GW), (GW, GW, -GW, GW),
                (-GW, -GATE_HALF, GW, GW), (GATE_HALF, GW, GW, GW)]
        for xa, xb, ya, yb in runs:
            if ya == yb:
                b.bounds(xa, xb, ya - GT / 2, ya + GT / 2, z0, z1, "vd_wall_dark")
                b.bounds(xa - 0.03, xb + 0.03, ya - GT / 2 - 0.06, ya + GT / 2 + 0.06, z1, z1 + 0.15, "vd_stone")
            else:
                b.bounds(xa - GT / 2, xa + GT / 2, ya, yb, z0, z1, "vd_wall_dark")
                b.bounds(xa - GT / 2 - 0.06, xa + GT / 2 + 0.06, ya - 0.03, yb + 0.03, z1, z1 + 0.15, "vd_stone")
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.bounds(sx * GW - 0.33, sx * GW + 0.33, sy * GW - 0.33, sy * GW + 0.33, z0, 1.85, "vd_stone_dark")
                b.box((sx * GW, sy * GW, 1.89), (0.76, 0.76, 0.1), "vd_stone")
                if sy < 0:                                                  # front piers carry lanterns (trim)
                    b.ico((sx * GW, sy * GW, 2.12), 0.2, "vd_gold", sub=1)
        # the well drum: dark stone, lavender coping ring, deep inside (the water itself is the lit disc)
        frustum(b, 0.15, WELL_TOP - 0.1, WELL_R, WELL_R, "vd_stone_dark", sides=12, top="vd_roof_dark",
                cx=WELL.x, cy=WELL.y)
        Mw = Matrix.Translation((WELL.x, WELL.y, 0.0)) @ Matrix.Rotation(RAD(90), 4, "X")   # local Y -> up
        arc_band(b, (WELL_R + 0.12, WELL_R + 0.12), (WELL_R - 0.1, WELL_R - 0.1), 0.0, 2 * math.pi, 12,
                 WELL_TOP - 0.16, WELL_TOP + 0.05, "vd_stone", M=Mw, inner="vd_stone_dark", closed=True)

    def gd_roof(b, rng):
        """the moon gate (a full stone ring set into the front wall, gold inner face, gold star keystone) and the
        well's frame (two posts, a gold hoop, a roller with a brass bucket)"""
        M = Matrix.Translation((0, GW, MG_Z))
        arc_band(b, (MG_R, MG_R), (MG_RI, MG_RI), 0.0, 2 * math.pi, 16, -GT / 2 - 0.1, GT / 2 + 0.1, "vd_stone",
                 M=M, inner="vd_gold", closed=True)
        for sx in (-1, 1):                                                  # gate cheeks join the ring to the walls
            b.bounds(sx * GATE_HALF - 0.28, sx * GATE_HALF + 0.28, GW - GT / 2 - 0.02, GW + GT / 2 + 0.02, 0.05, 1.5,
                     "vd_stone")
        star(b, (0, GW + GT / 2 + 0.12, MG_Z + MG_R - 0.18), (0, 1, 0), 0.42, "vd_gold", points=5, up=0.12,
             down=0.06)
        b.bounds(-MG_RI + 0.25, MG_RI - 0.25, GW - GT / 2, GW + GT / 2, 0.05, MG_Z - MG_RI + 0.04, "vd_stone_dark")
        # well frame
        wx, wy = WELL.x, WELL.y
        for sx in (-1, 1):
            b.box((wx + sx * 0.92, wy, WELL_TOP + 0.95), (0.18, 0.18, 1.9), "vd_iron")
        Mh = Matrix.Translation((wx, wy, WELL_TOP + 1.85))
        arc_band(b, (1.01, 0.75), (0.83, 0.6), 0.0, math.pi, 8, -0.08, 0.08, "vd_gold", M=Mh)
        b.cyl((wx - 0.84, wy, WELL_TOP + 1.42), 0.11, 1.68, "vd_door", sides=6, R=K.rot_xyz(y=90))
        b.box((wx, wy, WELL_TOP + 1.12), (0.04, 0.04, 0.55), "vd_attic")
        b.cyl((wx, wy, WELL_TOP + 0.62), 0.17, 0.26, "vd_brass", sides=6, r2=0.21)
        star(b, (wx, wy, WELL_TOP + 1.85 + 0.75 + 0.05), (0, 1, 0.3), 0.24, "vd_gold", points=4, up=0.07, down=0.07)

    def gd_trim(b, lit, rng):
        """planting and lights: teal hedges along the side walls with flowers, two front flower beds inside the gate,
        a bench at the back, two lantern posts by the gate, gold star inlays on the court; lit well water"""
        G = 0.2
        for sx in (-1, 1):
            K.hedge(b, sx * 2.62 - 0.27, sx * 2.62 + 0.27, -2.25, 1.75, z=G, h=0.62, mat="vd2_hedge",
                    top="vd2_hedge")
            for i, y in enumerate((-1.6, -0.3, 1.0)):
                b.ico((sx * 2.55, y, G + 0.7), 0.16, ("flower_pink", "flower_lilac", "flower_yellow")[(i + (sx > 0)) % 3],
                      sub=1)
        for sx in (-1, 1):                                                   # front beds either side of the path
            x0, x1 = sorted((sx * 0.95, sx * 2.2))
            b.bounds(x0, x1, 2.2, 2.85, 0.15, 0.32, "vd_stone_dark")
            b.bounds(x0 + 0.06, x1 - 0.06, 2.26, 2.79, 0.32, 0.42, "vd_leaf")
            for k, col in enumerate(("flower_pink", "flower_yellow", "flower_lilac")):
                b.ico((x0 + 0.25 + 0.4 * k, 2.52 + 0.08 * (k % 2), 0.55), 0.15, col, sub=1)
        # bench against the back wall, facing the well
        b.bounds(-0.95, 0.95, -2.75, -2.35, 0.58, 0.68, "vd_door")
        b.bounds(-0.95, 0.95, -2.86, -2.76, 0.68, 1.22, "vd_door")
        for x in (-0.82, 0.82):
            b.bounds(x - 0.06, x + 0.06, -2.82, -2.4, 0.2, 0.58, "vd_iron")
        # lantern posts by the gate, inside
        for sx in (-1, 1):
            x, y = sx * 0.9, 2.05
            b.cyl((x, y, G), 0.12, 0.12, "vd_iron", sides=6)
            b.cyl((x, y, G), 0.06, 1.55, "vd_iron", sides=6)
            lantern(b, lit, x, y, G + 1.78, s=1.1, wall=False)
        # star inlays on the court (gold, flat)
        for a in (45, 135, 225, 315):
            c = V((WELL.x + 1.75 * math.cos(RAD(a)), WELL.y + 1.75 * math.sin(RAD(a)), 0.28))
            star(b, c, (0, 0, 1), 0.26, "vd_gold", points=4, up=0.03, down=0.03, spin=a)
        # the moon in the well: a glowing water disc
        lit.cyl((WELL.x, WELL.y, WELL_TOP - 0.13), WELL_R - 0.12, 0.08, "lit", sides=12)
        for sx in (-1, 1):                                                   # lanterns on the front corner piers
            lantern(b, lit, sx * GW, GW, 2.14, s=1.15, wall=False)

    def gd_chimney(b, rng):
        """two cypress trees in the back corners (stacked teal cones, gold star tips)"""
        for sx, h in ((-1, 5.4), (1, 4.8)):
            x, y = sx * 2.45, -2.45
            b.cyl((x, y, 0.2), 0.14, 0.7, "vd_door", sides=5)
            tiers = [(0.75, 0.62, 0.45), (0.62, 0.45, 0.42), (0.46, 0.3, 0.4)]
            z = 0.75
            th = (h - 0.95) / 2.1
            for r, _, f in tiers:
                b.cone((x, y, z), r, th, "vd2_hedge", sides=6, under="leaf_dark")
                z += th * f
            star(b, (x, y + 0.02, h), (0, 1, 0.25), 0.26, "vd_gold", points=4, up=0.07, down=0.07)

    def gd_signature(b, rng, glow=None):
        """the crescent moon rising over the well: a thick pale crescent (gold edges) facing the front, horns up and
        to screen right, tilted toward the Build camera; a gold back plate a little larger; three stars around it and
        three sparkles rising from the well"""
        U, Up, N = plane_basis(22.0)
        C = V((WELL.x, WELL.y, 8.25))
        crescent(b, C - N * 0.18, U, Up, N, 2.05, 1.62, 0.9, 40.0, 0.18, "vd_gold", "vd_gold", n=12)
        if glow:
            crescent(glow["pale"], C, U, Up, N, 1.85, 1.45, 0.82, 40.0, 0.42, "vd2_lit_glow", "vd2_lit_glow", n=12)
        else:
            crescent(b, C, U, Up, N, 1.85, 1.45, 0.82, 40.0, 0.42, "vd2_glow", "vd_star_pale", n=12)
        for u, v, r in ((1.55, 1.2, 0.32), (0.55, -0.15, 0.22), (1.9, -0.6, 0.18)):
            star(b, C + U * u + Up * v + N * 0.1, N, r, "vd_gold", points=5 if r > 0.25 else 4, up=0.12, down=0.12,
                 spin=rng.uniform(0, 72))
        for k, (u, z) in enumerate(((0.25, 3.9), (-0.2, 5.0), (0.3, 6.05))):
            star(glow["pale"] if glow else b, V((WELL.x - u, WELL.y, z)), N, 0.17 - 0.02 * k,
                 "vd2_lit_glow" if glow else "vd2_glow", points=4, up=0.07, down=0.07, spin=45 * k)

    # -------------------------------------------------------------- assemble
    FNS = {BAKERY: (bk_foundation, bk_walls, bk_roof, bk_trim, bk_chimney, bk_signature),
           GARDEN: (gd_foundation, gd_walls, gd_roof, gd_trim, gd_chimney, gd_signature)}

    def build_building(bid, get, glow=None):
        lit = get("stage1_lights")
        f = dict(zip(BUILD_ORDER, FNS[bid]))
        for piece in BUILD_ORDER:
            rng = rng_for(bid + "." + piece)
            if piece == "trim":
                f[piece](get(piece), lit, rng)
            elif piece == "signature":
                f[piece](get(piece), rng, glow)
            else:
                f[piece](get(piece), rng)

    def objects_for(aid):
        out = []

        def mk(oname, meta):
            bld = K.Builder(oname)
            out.append((oname, bld, meta))
            return bld
        if aid in BUILDINGS:
            bs = {r: mk("%s_%s" % (aid, r), {"group": "Anim", "piece": r, "buildIndex": i + 1})
                  for i, r in enumerate(BUILD_ORDER)}
            bs["stage1_lights"] = mk(aid + "_stage1_lights", {"group": "stage1_lights", "piece": "stage1_lights",
                                                             "buildIndex": None})
            build_building(aid, lambda r: bs[r])
        else:
            bid = aid[:-len("_full")]
            full = mk(FULL_OBJ[bid], {"group": "Base", "piece": "full", "buildIndex": None})
            glow = {k: mk(on, {"group": "stage1_lights", "piece": "stage1_lights", "buildIndex": None})
                    for k, on in GLOW_OBJ[bid].items()}
            scrap = K.Builder("scrap_lights")
            build_building(bid, lambda r: scrap if r == "stage1_lights" else full, glow)
            scrap.bm.free()
        return out

    def finish_into(coll_name, items, mats):
        coll = bpy.data.collections.new(coll_name)
        bpy.context.scene.collection.children.link(coll)
        objs = []
        for oname, bld, meta in items:
            assert bld.tris() > 0, oname
            ob = bld.finish(coll, mats)
            assert ob.name == oname, (ob.name, oname)
            ob["hac_group"] = meta["group"]
            ob["hac_piece"] = meta["piece"]
            ob["hac_rest_loc"] = [0.0, 0.0, 0.0]
            objs.append((ob, meta))
        return objs

    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_void_v2_legendary"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {aid: finish_into(aid, objects_for(aid), mats) for aid, *_ in ASSETS}
        for bid in BIDS:
            tp = sum(len(p.vertices) - 2 for ob, m in info[bid] if m["group"] == "Anim" for p in ob.data.polygons)
            tf = sum(len(p.vertices) - 2 for ob, m in info[bid + "_full"] for p in ob.data.polygons)
            assert tf == tp + SPLIT_TRIS[bid], ("full + glow != sum of pieces", bid, tp, tf)
        return sc, info, mats

    def stats(info):
        bpy.context.view_layer.update()
        out, ok = {}, True
        for aid, name, tname, budget, shadow in ASSETS:
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            objs = {}
            for ob, meta in info[aid]:
                t, lo, hi = K._ob_stats(ob)
                objs[ob.name] = {"tris": t, "sizeXYZ": [round(hi[0] - lo[0], 2), round(hi[2] - lo[2], 2),
                                                        round(hi[1] - lo[1], 2)],
                                 "bottom": round(lo[2], 3), "top": round(hi[2], 3)}
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            if aid.endswith("_full"):
                T += sum(K._ob_stats(ob)[0] for ob, m in info[aid[:-5]] if m["group"] == "stage1_lights")
            size = [round(HI[0] - LO[0], 2), round(HI[2], 2), round(HI[1] - LO[1], 2)]
            reach = [round(max(abs(LO[0]), abs(HI[0])) * 2, 2), round(max(abs(LO[1]), abs(HI[1])) * 2, 2)]
            good = (T <= budget and LO[2] >= -1e-6 and len(info[aid]) <= K.MAX_PARTS and reach[0] <= FOOT + 1e-6
                    and reach[1] <= FOOT + 1e-6 and HI[2] <= HEIGHT_CAP)
            ok = ok and good
            out[aid] = {"tris": T, "budget": budget, "parts": len(info[aid]), "sizeXYZ": size, "reach": reach,
                        "bottom": round(LO[2], 3), "ok": good, "objects": objs}
            print("[void2] %-26s tris %4d/%4d parts %d size X %5.2f  Y %5.2f  Z %5.2f  reach %s  bottom %5.2f %s" % (
                aid, T, budget, len(info[aid]), size[0], size[1], size[2], reach, LO[2], "OK" if good else "OVER"))
            for on, o in objs.items():
                print("        %-40s %4d  %s  z %.2f..%.2f" % (on, o["tris"], o["sizeXYZ"], o["bottom"], o["top"]))
        return out, ok

    def export(sc, info):
        objdir, fbxdir = os.path.join(EXPORT, "obj"), os.path.join(EXPORT, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build_info = {"format": "hac-void-v2-legendary-build/1", "generator": GENERATOR,
                      "kit": "art/blender/hac_suburban_kit.py + art/blender/hac_void_v1.py",
                      "kitVersion": K.KIT_VERSION, "blender": bpy.app.version_string,
                      "palette": {"file": PALETTE_FILE, "size": [K.TEX, K.TEX], "columns": K.COLS,
                                  "column_px": K.COLW, "colours": K.palette_rows()},
                      "assets": {}}
        for aid, name, tname, budget, shadow in ASSETS:
            objs = [ob for ob, meta in info[aid]]
            for ob in sc.objects:
                ob.select_set(False, view_layer=vl)
            for ob in objs:
                ob.select_set(True, view_layer=vl)
            vl.objects.active = objs[0]
            bpy.ops.wm.obj_export(filepath=os.path.join(objdir, aid + ".obj"), export_selected_objects=True,
                                  export_animation=False, apply_modifiers=True, export_uv=True, export_normals=True,
                                  export_colors=False, export_materials=True, export_triangulated_mesh=True,
                                  export_object_groups=False, export_material_groups=False, export_vertex_groups=False,
                                  export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0,
                                  path_mode="STRIP")
            bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, aid + ".fbx"), use_selection=True,
                                     object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                     apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                     mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP", add_leaf_bones=False)
            e = {"name": name, "folder": "Void", "template": tname, "budget": budget, "castShadow": shadow,
                 "obj": "obj/%s.obj" % aid, "fbx": "fbx/%s.fbx" % aid, "objects": {}}
            for ob, meta in info[aid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                if emissive:
                    assert len(cols) == 1, (ob.name, cols)
                e["objects"][ob.name] = dict(meta, emissive=emissive, colours=cols)
            build_info["assets"][aid] = e
            for ob in objs:
                ob.select_set(False, view_layer=vl)
        with open(os.path.join(EXPORT, BUILD_JSON), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(build_info, fh, indent=1)
            fh.write("\n")
        return build_info

    # ============================================================== renders
    PRESENT = V1.PRESENT
    TARGET = (0, 0, 5.2)

    def show_set(k):
        s = set(BUILD_ORDER[:k + 1])
        if k >= 3:
            s.add("stage1_lights")
        return s

    def r_assembly(bid):
        tmp = []
        lab = {"foundation": "1  foundation", "walls": "2  walls", "roof": "3  roof", "trim": "4  trim (+ lights)",
               "chimney": "5  chimney", "signature": "6  signature"}
        slots = BUILDINGS[bid]["slots"]
        for k, piece in enumerate(BUILD_ORDER):
            sc = V1.scene_for("r_asm", (820, 760), samples=32)
            V1.plot_floor(sc, n=3)
            V1.place(sc, bid, include=show_set(k))
            cam = V1.look_cam(sc, V1.orbit(PRESENT["dist"], PRESENT["elev"], PRESENT["az"], TARGET), TARGET, lens=50)
            text = lab[piece] + (": " + slots[piece] if piece in slots else "")
            V1.cam_label(sc, cam, text, -0.47, 0.47, size=0.04)
            p = os.path.join(EVID, "_tmp_asm_%d.png" % k)
            V1.render(sc, p)
            tmp.append(p)
        return V1.stitch(tmp, 3, os.path.join(EVID, "B73_%s_assembly.png" % bid))

    def r_present(bid, night):
        sc = V1.scene_for("r_present", (1400, 1200), night=night, samples=48)
        V1.plot_floor(sc, n=3)
        V1.place(sc, bid)
        cam = V1.look_cam(sc, V1.orbit(PRESENT["dist"], PRESENT["elev"], PRESENT["az"], TARGET), TARGET, lens=50)
        V1.cam_label(sc, cam, "%s  (%s)" % (BUILDINGS[bid]["name"], "night, lit windows" if night else "day"),
                     -0.47, 0.47, size=0.035, colour=(0.85, 0.87, 0.95) if night else (0.10, 0.12, 0.22))
        return V1.render(sc, os.path.join(EVID, "B73_%s_%s.png" % (bid, "night" if night else "present")))

    def r_street(bid):
        sc = V1.scene_for("r_street", (1500, 1000), samples=48)
        V1.plot_floor(sc, n=5)
        V1.place(sc, bid)
        tgt = (0, 0, 4.6)
        cam = V1.look_cam(sc, V1.orbit(23.0, 2.0, -18.0, tgt), tgt, lens=32)
        V1.cam_label(sc, cam, "%s: street view (eye 5.4 studs, 23 studs away)" % BUILDINGS[bid]["name"],
                     -0.47, 0.47, size=0.03)
        return V1.render(sc, os.path.join(EVID, "B73_%s_street.png" % bid))

    def cell(i, j):
        return (28.0 - 8.0 * i, 28.0 - 8.0 * j)

    def ensure_cottage(mats):
        if V1.BID not in bpy.data.collections:
            items = [(on, bld, meta) for on, bld, meta in V1.objects_for(V1.BID)]
            finish_into(V1.BID, items, mats)

    def r_buildcam(bid):
        sc = V1.scene_for("r_build", V1.RES_BUILD)
        V1.plot_floor(sc)
        V1.import_ref(V1.REF_TURRET, "ref_turret", lambda n: True, V1.REF_SUB_PAL)
        x, y = cell(3, 3)
        V1.place(sc, bid, x, y)
        x2, y2 = cell(5, 3)
        V1.place(sc, "ref_turret", x2, y2)
        C, T = V1.build_cam()
        co = V1.look_cam(sc, C, T, vfov=V1.VFOV)
        co.data.angle_y = RAD(V1.VFOV / 2.6)
        co.rotation_euler = (V((cell(4, 3)[0], cell(4, 3)[1], 3.0)) - C).normalized().to_track_quat("-Z", "Y").to_euler()
        V1.cam_label(sc, co, "Build camera (pitch 51.95, FOV 70, zoomed 2.6x): %s | Turret House" %
                     BUILDINGS[bid]["name"], -0.48, 0.47, size=0.022)
        return V1.render(sc, os.path.join(EVID, "B73_%s_buildcam.png" % bid))

    def r_side_by_side(mats):
        ensure_cottage(mats)
        rows = []
        trio = [(9.6, V1.BID), (0.0, BAKERY), (-9.6, GARDEN)]
        text = "Stargazer Cottage  |  Comet Bakery  |  Moonwell Garden"
        for k, night in enumerate((False, True)):
            sc = V1.scene_for("r_sbs", (2100, 1000), night=night, samples=48)
            for x, aid in trio:
                K.tile(sc, x, 0, 24)
                V1.place(sc, aid, x, 0, 0, 24)
            tgt = (0, 0, 5.6)
            cam = V1.look_cam(sc, V1.orbit(52.0, 16.0, 0.0, tgt), tgt, lens=42)
            V1.cam_label(sc, cam, text + ("  (night)" if night else "  (day, 3/4 front)"), -0.48, 0.47, size=0.024,
                         colour=(0.85, 0.87, 0.95) if night else (0.10, 0.12, 0.22))
            p = os.path.join(EVID, "_tmp_sbs_%d.png" % k)
            V1.render(sc, p)
            rows.append(p)
        sc = V1.scene_for("r_sbs", V1.RES_BUILD)
        V1.plot_floor(sc)
        for i, aid in ((2, V1.BID), (3, BAKERY), (4, GARDEN)):
            x, y = cell(i, 3)
            V1.place(sc, aid, x, y)
        C, T = V1.build_cam()
        co = V1.look_cam(sc, C, T, vfov=V1.VFOV)
        co.data.angle_y = RAD(V1.VFOV / 2.3)
        co.rotation_euler = (V((cell(3, 3)[0], cell(3, 3)[1], 3.0)) - C).normalized().to_track_quat("-Z", "Y").to_euler()
        V1.cam_label(sc, co, text + "  (Build camera, zoomed 2.3x)", -0.48, 0.47, size=0.02)
        p = os.path.join(EVID, "_tmp_sbs_2.png")
        V1.render(sc, p)
        # the build row is 1688 x 780: pad rows to one width by stitching each row group separately
        a = V1.stitch(rows, 1, os.path.join(EVID, "_tmp_sbs_rows.png"))
        return stitch_v([a, p], os.path.join(EVID, "B73_void_legendary_side_by_side.png"))

    def stitch_v(paths, path, pad=6):
        import numpy as np
        arrs = [V1.load_png(p) for p in paths]
        W = max(a.shape[1] for a in arrs)
        H = sum(a.shape[0] for a in arrs) + pad * (len(arrs) + 1)
        full = np.ones((H, W + 2 * pad, 4), dtype=np.float32)
        full[..., :3] = 0.18
        y = H - pad
        for a in arrs:
            h, w = a.shape[0], a.shape[1]
            y -= h
            x0 = pad + (W - w) // 2
            full[y:y + h, x0:x0 + w] = a
            y -= pad
        V1.save_png(full, path)
        for p in paths:
            os.remove(p)
        return path

    def renders(mats):
        os.makedirs(EVID, exist_ok=True)
        out = []
        for bid in BIDS:
            out += [r_assembly(bid), r_buildcam(bid), r_street(bid), r_present(bid, False), r_present(bid, True)]
        out.append(r_side_by_side(mats))
        out += r2_renders()
        return out

    def r2_renders():
        """round 2: the PLACED template at night, before (the old merged look = the six pieces + lights) and after
        (<id>_full: full_b + lights + the signature glow objects), and the after by day; then both at the Build camera"""
        tmp = []
        for bid in BIDS:
            for k, (night, after) in enumerate(((True, False), (True, True), (False, True))):
                sc = V1.scene_for("r_r2", (900, 820), night=night, samples=48)
                V1.plot_floor(sc, n=3)
                if after:
                    V1.place(sc, bid + "_full")
                    V1.place(sc, bid, include={"stage1_lights"})
                else:
                    V1.place(sc, bid)
                cam = V1.look_cam(sc, V1.orbit(PRESENT["dist"], PRESENT["elev"], PRESENT["az"], TARGET), TARGET,
                                  lens=50)
                V1.cam_label(sc, cam, "%s: %s, %s" % (BUILDINGS[bid]["name"], "night" if night else "day",
                                                      "AFTER" if after else "BEFORE"),
                             -0.47, 0.47, size=0.04, colour=(0.85, 0.87, 0.95) if night else (0.10, 0.12, 0.22))
                p = os.path.join(EVID, "_tmp_r2_%s_%d.png" % (bid, k))
                V1.render(sc, p)
                tmp.append(p)
        a = V1.stitch(tmp, 3, os.path.join(EVID, "B73r2_night_before_after.png"))
        sc = V1.scene_for("r_r2b", V1.RES_BUILD, night=True)
        V1.plot_floor(sc)
        for i, aid in ((3, BAKERY), (4, GARDEN)):
            x, y = cell(i, 3)
            V1.place(sc, aid + "_full", x, y)
            V1.place(sc, aid, x, y, include={"stage1_lights"})
        C, T = V1.build_cam()
        co = V1.look_cam(sc, C, T, vfov=V1.VFOV)
        co.data.angle_y = RAD(V1.VFOV / 2.6)
        co.rotation_euler = (V((cell(3.5, 3)[0], cell(3.5, 3)[1], 3.0)) - C).normalized().to_track_quat("-Z", "Y").to_euler()
        V1.cam_label(sc, co, "AFTER, night, Build camera (zoomed 2.6x): Comet Bakery | Moonwell Garden", -0.48, 0.47,
                     size=0.022, colour=(0.85, 0.87, 0.95))
        b = V1.render(sc, os.path.join(EVID, "B73r2_buildcam_night_after.png"))
        return [a, b]

    def save_blend():
        for sc in list(bpy.data.scenes):
            if sc.name.startswith("r_"):
                bpy.data.scenes.remove(sc)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    def main(mode):
        sc, info, mats = build()
        st, ok = stats(info)
        result = {"ok": ok, "stats": {a: {k: st[a][k] for k in ("tris", "sizeXYZ", "reach", "bottom", "ok")}
                                      for a in st}}
        if mode == "stats":
            return result
        assert ok, "an asset is over budget / envelope / below ground"
        if mode in ("all", "export"):
            export(sc, info)
            convert()
        save_blend()
        if mode in ("all", "renders"):
            result["renders"] = renders(mats)
            save_blend()
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def convert():
    """OBJ -> .mesh v2.00 (self-checked), manifest_legendary.json and the draft Luau manifest"""
    base = K._load_rbx_tool()
    build = json.load(open(os.path.join(EXPORT, BUILD_JSON), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    rbx = os.path.join(EXPORT, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):                               # only OUR files (the folder is shared with B74)
        if old.endswith(".mesh") and any(old.startswith(b) for b in BIDS):
            os.remove(os.path.join(rbx, old))
    man = {"format": FORMAT, "set": SET, "generator": "%s + %s (read-only, re-pointed) (Blender %s)" % (
        build["generator"], build["kit"], build["blender"]),
        "axes": ("Roblox axes, studs: +Y up; origin = base centre at ground level (Y 0, nothing below); front = -Z "
                 "(Blender +Y); geometry is stored relative to the asset origin (1 x 1 x 1 holder parts at the origin). "
                 "All six pieces of a building share ONE origin (the building's ground centre): placed at the same "
                 "CFrame they form the finished building."),
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                    for c in build["palette"]["colours"]],
        "buildOrder": BUILD_ORDER, "order": [a[0] for a in ASSETS], "assets": {}}
    nfiles = 0
    for aid, e in build["assets"].items():
        objects, _, V_, T_, N_ = base.read_obj(os.path.join(EXPORT, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (aid, set(by_name) ^ set(e["objects"]))
        out = {"name": e["name"], "folder": e["folder"], "template": e["template"], "budget": e["budget"],
               "castShadow": e["castShadow"], "origin": [0, 0, 0], "objects": {}}
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        for oname in sorted(by_name, key=lambda n: (e["objects"][n]["buildIndex"] or 99, n)):
            faces = by_name[oname]
            meta = e["objects"][oname]
            assert any(oname.startswith(b) for b in BIDS), oname
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None and int(T_[ti][0] * ncols) == pal[mat]["column"], (oname, mat)
            verts, tris = base.build_mesh(faces, {}, V_, T_, N_, color=False)
            path = os.path.join(rbx, oname + ".mesh")
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == len(tris) == sum(len(c) - 2 for c, _ in faces), oname
            assert K.signed_volume(path) > 0, (oname, "inward winding / negative volume")
            uvs, rfaces = K.read_mesh_uvs(path)
            assert {int(uvs[i][0] * ncols) for f in rfaces for i in f} == {pal[m]["column"] for _, m in faces}, oname
            lo, hi = info["bbox_min"], info["bbox_max"]
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
            tot += info["faces"]
            hx = pal[meta["colours"][0]]["hex"].lstrip("#")
            out["objects"][oname] = {"mesh": oname + ".mesh", "group": meta["group"], "piece": meta["piece"],
                                     "buildIndex": meta["buildIndex"], "tris": info["faces"], "verts": info["verts"],
                                     "bbox": [lo, hi], "size": info["size"], "pivot": [0, 0, 0],
                                     "emissive": meta["emissive"], "colours": meta["colours"],
                                     "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
            nfiles += 1
        if aid.endswith("_full"):                 # the merged template reuses the building's lights mesh
            bid = aid[:-5]
            lo_ = man["assets"][bid]["objects"][bid + "_stage1_lights"]
            out["objects"][bid + "_stage1_lights"] = lo_
            tot += lo_["tris"]
        assert tot <= e["budget"], (aid, "tris", tot, e["budget"])
        assert LO[1] >= -1e-3, (aid, "below ground", LO[1])
        assert max(abs(LO[0]), abs(HI[0])) * 2 <= FOOT + 1e-3 and max(abs(LO[2]), abs(HI[2])) * 2 <= FOOT + 1e-3, aid
        assert HI[1] <= HEIGHT_CAP, aid
        out.update({"tris": tot, "parts": len(out["objects"]),
                    "bbox": [[round(v, 3) for v in LO], [round(v, 3) for v in HI]],
                    "size": [round(h - l, 3) for l, h in zip(LO, HI)]})
        if aid in BUILDINGS:
            out.update({"rarity": "Legendary", "family": BUILDINGS[aid]["family"], "buildingId": aid,
                        "pieces": BUILD_ORDER, "lightsShowWith": "trim",
                        "pieceNotes": BUILDINGS[aid]["slots"]})
        man["assets"][aid] = out
        print("  %-26s tris %4d/%4d parts %d size %s" % (aid, tot, e["budget"], out["parts"], out["size"]))
    with open(os.path.join(EXPORT, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(SCRATCH, exist_ok=True)
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_void_v2_legendary.py from art/export/void_v2/manifest_legendary.json. "
                 "Do not hand-edit. DRAFT (M13P3 B73): the code worker merges it into studio/VoidManifest.luau.\n")
        fh.write("return [==[" + compact + "]==]\n")
    print("[void2] wrote %d .mesh files" % nfiles)
    check()
    return man


def check():
    """re-read every .mesh in the manifest; re-assert counts, winding, UV columns, budgets, envelope, Luau in sync"""
    base = K._load_rbx_tool()
    man = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert man["format"] == FORMAT and man["set"] == SET and list(man["assets"]) == [a[0] for a in ASSETS]
    seen = set()
    for aid, b in man["assets"].items():
        tot, LO, HI = 0, [1e9] * 3, [-1e9] * 3
        for oname, o in b["objects"].items():
            assert o["mesh"].startswith(aid[:-5] if aid.endswith("_full") else aid), o["mesh"]
            p = os.path.join(EXPORT, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (aid, oname)
            assert K.signed_volume(p) > 0, (aid, oname)
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
            tot += info["faces"]
            LO = [min(a, c) for a, c in zip(LO, info["bbox_min"])]
            HI = [max(a, c) for a, c in zip(HI, info["bbox_max"])]
            seen.add(o["mesh"])
        assert tot == b["tris"] <= b["budget"], (aid, tot)
        assert LO[1] >= -1e-3 and HI[1] <= HEIGHT_CAP, aid
        assert max(abs(LO[0]), abs(HI[0]), abs(LO[2]), abs(HI[2])) * 2 <= FOOT + 1e-3, aid
    for bid in BIDS:
        bo = man["assets"][bid]["objects"]
        assert [o["piece"] for o in bo.values() if o["group"] == "Anim"] == BUILD_ORDER, bid
        assert [o["buildIndex"] for o in bo.values() if o["group"] == "Anim"] == list(range(1, 7)), bid
        lights = [o for o in bo.values() if o["group"] == "stage1_lights"]
        assert len(lights) == 1 and lights[0]["emissive"] and lights[0]["colours"] == ["lit"], bid
        fo = man["assets"][bid + "_full"]["objects"]
        assert set(fo) == {FULL_OBJ[bid], bid + "_stage1_lights"} | set(GLOW_OBJ[bid].values()), (bid, sorted(fo))
        for k, on in GLOW_OBJ[bid].items():
            assert fo[on]["group"] == "stage1_lights" and fo[on]["emissive"], on
            assert fo[on]["colours"] == [GLOW_COLOURS[k][0]], (on, fo[on]["colours"])
        glow_t = sum(fo[on]["tris"] for on in GLOW_OBJ[bid].values())
        assert fo[FULL_OBJ[bid]]["tris"] + glow_t == sum(o["tris"] for o in bo.values() if o["group"] == "Anim") +             SPLIT_TRIS[bid], (bid, "full + glow != pieces")
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "Luau manifest out of sync"
    print("[void2] check OK: %d mesh files, manifest + draft Luau in sync" % len(seen))
    return len(seen)


def piece_table():
    """the piece table read back from the .mesh files (Roblox axes)"""
    base = K._load_rbx_tool()
    man = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    for bid in BIDS:
        print("\n%s" % bid)
        for oname, o in man["assets"][bid]["objects"].items():
            i = base.check_mesh(os.path.join(EXPORT, "rbxmesh", o["mesh"]))
            print("| %s | %d | %s | %.2f to %.2f |" % (o["piece"], i["faces"], " x ".join("%.2f" % v for v in i["size"]),
                                                       i["bbox_min"][1], i["bbox_max"][1]))
        for oname, f in man["assets"][bid + "_full"]["objects"].items():
            i = base.check_mesh(os.path.join(EXPORT, "rbxmesh", f["mesh"]))
            print("| full: %s (%s, %s) | %d | %s | %.2f to %.2f |" % (
                f["mesh"], f["group"], f["colours"][0] if f["emissive"] else "textured", i["faces"],
                " x ".join("%.2f" % v for v in i["size"]), i["bbox_min"][1], i["bbox_max"][1]))
        print("template total", man["assets"][bid]["tris"])


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[void2] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--table" in sys.argv:
            piece_table()
        else:
            print(__doc__)
