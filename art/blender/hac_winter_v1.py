"""Hatch a City - winter landscape kit v1 (worker B08, M11). Contract: docs/M11_CONTRACT.md (+ M10 sections 1, 2).
Report: docs/m11/B08_winter_kit.md. Swap table for the world lane: docs/m11/drafts/B08_landscape_swap.md.
NOT wired into the game: the import recipe and its manifest are DRAFTS in docs/m11/drafts/ (ImportWinter.luau,
WinterManifest.luau); studio/BuildLandscape.luau is not touched.

Replaces the primitive blockout of the landscape (A09, docs/m10/A09_landscape_study.md) with real low-poly winter
models in the house style of the building sets (faceted, flat-shaded, one palette colour per face, snow caps):

  Groves   wn_pine_s / wn_pine_m / wn_pine_l   layered snowy pines ~9 / 14 / 20 studs, every tier carries snow
           wn_tree_bare                       bare winter tree with snow lines on its main branches
           wn_bush                            small snowy bush (verge height)
  Hills    wn_hill_60 / wn_hill_100           rolling snow hills, WALKABLE: union of 4 sphere caps (rim and every
           wn_knoll_30                        crease <= 34 deg); the caps are the Ball colliders (manifest)
           wn_ridge_160                       long low ridge, not walkable (no collider)
  Far      wn_mtn_a / wn_mtn_b / wn_mtn_c     distant mountain silhouettes, lit snow / blue-grey shadow faces
  Skyline  wn_skyline                         a cozy distant town (east gap): gabled houses, clock tower, hall,
                                              chimney smoke; lit windows + clock face in <id>_stage1_lights
  Verge    wn_hedge                           snow-capped hedge 14 x 2 x 2.6 (BuildLandscape T.hedge: len 14, depth 2)
           wn_drift_2 / _4 / _7, wn_snow_pile, wn_fence
  Groves   wn_snowman, wn_pond                (dressing)
  Gate     wn_gate                            stone-and-timber entrance arch over Maple Lane, lanterns + garland
                                              bulbs in <id>_stage1_lights, a flat sign panel for the SurfaceGui

Pipeline = the set generators (hac_christmas_v1.py): the SHARED kit art/blender/hac_suburban_kit.py is imported
READ-ONLY and re-pointed at runtime (never edited): its 39 suburban palette columns are kept, winter columns appended,
written as art/export/winter_v1/hac_winter_palette.png; mesh prefix rbxasset://HAC/winter_v1/. 1 unit = 1 stud,
origin = base centre, Blender +Y = Roblox -Z (front), +Z up. Objects per piece: <id>_Base (+ <id>_stage1_lights, one
emissive colour `lit_warm`, the window-light convention). Every piece is ONE Base part (trees: one part each).

Run HEADLESS only (one job at a time; the build wipes the scene):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_winter_v1.py -- <mode>
Modes: stats   build + stats + checks
       lineup  build + labelled line-ups -> evidence/2026-11-16/m11/B08_lineup_*.png, save .blend; no export
       scene   build + composed valley renders -> evidence/2026-11-16/m11/B08_scene_*.png, save .blend; no export
       all     build, export OBJ/FBX, convert .mesh v2.00 + manifest + DRAFT Luau manifest, .blend, all renders
Plain Python 3:
  python art/blender/hac_winter_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs
"""
import os, sys, json, math, random, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "winter_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-16", "m11")
BLEND = os.path.join(HERE, "hac_winter_v1.blend")
LUAU = os.path.join(PROJ, "docs", "m11", "drafts", "WinterManifest.luau")   # DRAFT (studio/ when approved)
BUILD_JSON = "winter_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_winter_palette.png"
THAW_FILE = "hac_winter_palette_thaw.png"
MESH_PREFIX = "rbxasset://HAC/winter_v1/"
FORMAT = "hac-winter-v1/1"
GENERATOR = "art/blender/hac_winter_v1.py"

# ------------------------------------------------------------------ palette: suburban columns 0..38 + winter 39..
# ordered so neighbouring columns are similar (snow next to snow, rock next to rock): vault "The Gradient Palette
# Texture Workflow" (order strips so neighbours are similar; far assets sample low mips)
WINTER_COLOURS = [
    ("wn_snow",          "F2F6FC", False),   # lit snow (hills, caps, drifts)
    ("wn_snow_shade",    "D6E0EE", False),   # snow in shadow / steep faces: the blue shadow tint
    ("wn_snow_deep",     "BAC8DC", False),   # deep snow shadow, bottoms, plowed snow
    ("wn_ice",           "BCDCEC", False),   # pond ice
    ("wn_ice_dark",      "94BCD4", False),   # skate marks, ice edge
    ("wn_mtn_snow",      "E1E8F2", False),   # far peaks, lit (a touch darker than wn_snow: they sit in haze)
    ("wn_mtn_shade",     "AEBDD3", False),   # far peaks, blue-grey shadow faces
    ("wn_mtn_rock",      "9AA6BA", False),   # far rock, lit
    ("wn_mtn_rock_dark", "7C88A0", False),   # far rock, shadow
    ("wn_rock",          "7F8792", False),   # slate outcrops
    ("wn_rock_dark",     "5F6773", False),
    ("wn_pine",          "2F6E50", False),   # pine boughs
    ("wn_pine_dark",     "22513C", False),   # bough undersides
    ("wn_pine_light",    "3F8560", False),   # bush, distant pines
    ("wn_wood",          "9C6C45", False),   # warm timber (gate, fence)
    ("wn_wood_dark",     "6B4830", False),   # trunks, beams, rails
    ("wn_town_wall",     "D9CDBD", False),   # distant town walls (hazy warm)
    ("wn_town_wall_b",   "C4B8AA", False),
    ("wn_town_roof",     "75839C", False),   # slate fascia
    ("wn_town_roof_b",   "8F7470", False),   # muted red-brown fascia
    ("wn_smoke",         "E8ECF2", False),   # chimney smoke puffs
    ("wn_holly",         "2F7D4E", False),   # garland
    ("wn_sign",          "2E6F55", False),   # gate sign panel (the street sign green: the cream text reads on it)
    ("wn_gold",          "E2B54A", False),   # finial, bulb sockets
]
# thaw variant (same layout, only snow / ice columns differ): an OPTIONAL TextureId swap for when the owner turns the
# snow off (the A26 `_palette_snow.png` mechanism in reverse). Not rendered, not verified anywhere.
THAW = {"wn_snow": "9CCB78", "wn_snow_shade": "84B966", "wn_snow_deep": "6E9F57", "wn_ice": "79AFCB",
        "wn_ice_dark": "6597B4", "wn_smoke": "E8ECF2"}
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + WINTER_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9, "the winter kit is authored at 1 unit = 1 stud (K.FOOT must stay FOOT_REF)"

# ------------------------------------------------------------------ the kit
# id, name, landscape group (BuildLandscape sub-model), tri budget, castShadow
PIECES = [
    ("wn_pine_s", "Snowy pine S", "Groves", 350, True),
    ("wn_pine_m", "Snowy pine M", "Groves", 350, True),
    ("wn_pine_l", "Snowy pine L", "Groves", 350, True),
    ("wn_tree_bare", "Bare winter tree", "Groves", 350, True),
    ("wn_bush", "Snowy bush", "Groves", 350, True),
    ("wn_hill_60", "Snow hill 60", "Hills", 500, False),
    ("wn_hill_100", "Snow hill 100", "Hills", 500, False),
    ("wn_ridge_160", "Snow ridge 160", "Hills", 500, False),
    ("wn_knoll_30", "Knoll with drift", "Hills", 500, False),
    ("wn_mtn_a", "Mountain A", "Far", 200, False),
    ("wn_mtn_b", "Mountain B", "Far", 200, False),
    ("wn_mtn_c", "Mountain C", "Far", 200, False),
    ("wn_skyline", "Distant town", "Skyline", 1200, False),
    ("wn_drift_2", "Snowdrift 2", "Verge", 200, False),
    ("wn_drift_4", "Snowdrift 4", "Verge", 200, False),
    ("wn_drift_7", "Snowdrift 7", "Verge", 200, False),
    ("wn_hedge", "Snowy hedge 14", "Verge", 400, True),
    ("wn_snowman", "Snowman", "Groves", 400, True),
    ("wn_pond", "Frozen pond", "Groves", 450, False),
    ("wn_fence", "Snowy fence 12", "Verge", 300, True),
    ("wn_snow_pile", "Snow pile", "Verge", 200, False),
    ("wn_gate", "Neighbourhood gate", "Gate", 1400, True),
]
PIECE = {p[0]: p for p in PIECES}
KIT_BUDGET = 12000
SINK_MAX = 2.5        # deepest a base may go below Y 0 (bases are flat and slightly sunk)

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

EXTRA = {}            # per piece: walkable / colliders / maxSlope / signFace (filled while building)


def r2b(x, y, z):
    """Roblox (x, y, z) -> Blender (x, -z, y)"""
    return (x, -z, y)


# ================================================================== Blender side
if IN_BLENDER:
    V = Vector
    rot_xyz = K.rot_xyz
    RAD = math.radians

    def rng_for(bid):
        return random.Random(zlib.crc32(bid.encode()))      # seeded per asset (vault gotchas, nuance 4)

    # -------------------------------------------------------------- small geometry helpers
    def seg(b, p0, p1, r, mat, sides=4, r2=None):
        p0, p1 = V(p0), V(p1)
        d = p1 - p0
        return b.cyl(p0, r, d.length, mat, sides=sides, r2=r2,
                     R=V((0, 0, 1)).rotation_difference(d.normalized()).to_matrix())

    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1, cross-section w x h (local Z kept near world up)"""
        p0, p1 = V(p0), V(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def octa(b, c, rx, rz, mat, ry=None):
        bm = b.bm
        C = V(c)
        ry = rx if ry is None else ry
        ring = [bm.verts.new(C + V(d)) for d in ((rx, 0, 0), (0, ry, 0), (-rx, 0, 0), (0, -ry, 0))]
        top, bot = bm.verts.new(C + V((0, 0, rz))), bm.verts.new(C + V((0, 0, -rz)))
        for i in range(4):
            j = (i + 1) % 4
            b._face((ring[i], ring[j], top), mat)
            b._face((ring[j], ring[i], bot), mat)

    def up_tri(b, p, q, r, matfun, keep=None):
        """triangle of a height field, oriented up; colour from matfun(centroid, normal)"""
        n = (q.co - p.co).cross(r.co - p.co)
        if n.length < 1e-9:
            return None
        if n.z < 0:
            q, r = r, q
            n = -n
        n.normalize()
        cen = (p.co + q.co + r.co) / 3
        f = b._face((p, q, r), matfun(cen, n))
        if keep is not None:
            keep.append((p.co.copy(), q.co.copy(), r.co.copy(), n.copy()))
        return f

    def away(n, t=-0.22):
        """baked shadow side of a landform: faces pointing to Blender (-0.8, -0.6) = Roblox local (-X, +Z)"""
        return n.x * 0.8 + n.y * 0.6 < t

    def slope_of(n):
        return math.degrees(math.acos(max(-1.0, min(1.0, n.z))))

    def hash01(x, y, k=0.0):
        v = math.sin(x * 12.9898 + y * 78.233 + k * 37.719) * 43758.5453
        return v - math.floor(v)

    def polar_field(b, radii, segs, hfun, matfun, sink, rng, rjit=0.0, ajit=0.0, ell=(1.0, 1.0), keep=None,
                    nojit=(), circ=False):
        """round height field: centre vertex + rings (alternate rings offset half a step -> even triangles); the
        LAST ring is the base outline at z = -sink; closed by one bottom n-gon. circ=True (walkable hills): the
        height is taken at the NOMINAL radius but the vertex sits on the circumscribed radius (jitter outward only),
        so every ring chord lies on or outside the nominal circle and the mesh never dips under the collider"""
        cf = 1.0 / math.cos(math.pi * (1 + 2 * ajit) / segs) if circ else 1.0
        bm = b.bm
        c = bm.verts.new((0.0, 0.0, hfun(0.0, 0.0)))
        rings = []
        n = len(radii)
        for i, r in enumerate(radii):
            off = 0.5 * (i % 2)
            ring = []
            for j in range(segs):
                jit = 0.0 if i in nojit else 1.0
                a = 2 * math.pi * (j + off + jit * rng.uniform(-ajit, ajit)) / segs
                z = -sink if i == n - 1 else hfun(r * math.cos(a) * ell[0], r * math.sin(a) * ell[1])
                rr = r * cf * (1 + jit * (rng.uniform(0, rjit) if circ else rng.uniform(-rjit, rjit)))
                x, y = rr * math.cos(a) * ell[0], rr * math.sin(a) * ell[1]
                ring.append(bm.verts.new((x, y, z)))
            rings.append(ring)
        R0 = rings[0]
        for j in range(segs):
            up_tri(b, c, R0[j], R0[(j + 1) % segs], matfun, keep)
        for i in range(n - 1):
            A, B = rings[i], rings[i + 1]
            for j in range(segs):
                j1 = (j + 1) % segs
                if i % 2 == 0:
                    up_tri(b, A[j], A[j1], B[j], matfun, keep)
                    up_tri(b, A[j1], B[j1], B[j], matfun, keep)
                else:
                    up_tri(b, B[j], B[j1], A[j], matfun, keep)
                    up_tri(b, A[j], B[j1], A[j1], matfun, keep)
        b._face(list(rings[-1]), "wn_snow_deep")
        return rings

    def grid_field(b, xs, vs, ywid, hfun, matfun, sink, rng=None, xjit=0.0, yjit=0.0, vrow=None):
        """long height field on columns xs and rows v in [-1, 1] (y = v * ywid(x)); the outline (first / last row
        and column) sits at z = -sink; quads split along the higher diagonal (keeps ridges crisp); one bottom n-gon"""
        bm = b.bm
        nx, ny = len(xs), len(vs)
        G = [[None] * ny for _ in range(nx)]
        for i, x in enumerate(xs):
            xx = x + (rng.uniform(-xjit, xjit) if rng and 0 < i < nx - 1 else 0.0)
            for j, v in enumerate(vs):
                vv = vrow(i, j, v) if vrow else v
                y = vv * ywid(xx) + (rng.uniform(-yjit, yjit) * ywid(xx) if rng and 0 < j < ny - 1 else 0.0)
                bnd = i in (0, nx - 1) or j in (0, ny - 1)
                G[i][j] = bm.verts.new((xx, y, -sink if bnd else hfun(xx, y)))
        for i in range(nx - 1):
            for j in range(ny - 1):
                a, q, c, d = G[i][j], G[i + 1][j], G[i + 1][j + 1], G[i][j + 1]
                if a.co.z + c.co.z >= q.co.z + d.co.z:
                    up_tri(b, a, q, c, matfun)
                    up_tri(b, a, c, d, matfun)
                else:
                    up_tri(b, a, q, d, matfun)
                    up_tri(b, q, c, d, matfun)
        loop = ([G[i][0] for i in range(nx)] + [G[nx - 1][j] for j in range(1, ny)]
                + [G[i][ny - 1] for i in range(nx - 2, -1, -1)] + [G[0][j] for j in range(ny - 2, 0, -1)])
        b._face(loop, "wn_snow_deep")
        return G

    def rock(b, c, s, rng, snow=True, sq=0.62):
        """slate outcrop: squashed 20-tri ico (dark undersides) + a small snow cap"""
        R = rot_xyz(z=rng.uniform(0, 360), y=rng.uniform(-12, 12))
        b.ico(c, s, "wn_rock", sub=1, scale_=(1.25, 0.95, sq), R=R, under="wn_rock_dark", cut=0.15)
        if snow:
            b.ico(V(c) + V((0, 0, s * sq * 0.55)), s * 0.78, "wn_snow", sub=1, scale_=(1.2, 0.9, 0.32), R=R,
                  under="wn_snow_shade", cut=0.2)

    def mini_pine(b, c, r, h, rng):
        """distant tree-line hint: one 5-sided cone + a snow tip (16 tris)"""
        rot = rng.uniform(0, 72)
        b.cone(c, r, h, "wn_pine", sides=5, rot=rot, under="wn_pine_dark")
        f = 0.42
        b.cone(V(c) + V((0, 0, h * (1 - f) - 0.05)), r * f + 0.08, h * f + 0.12, "wn_snow", sides=5, rot=rot,
               under="wn_snow_shade")

    # -------------------------------------------------------------- walkable hill profile: a union of sphere caps
    def caps_profile(r, h, alpha=30.0, k=0.7, maxn=6):
        """concentric sphere caps (R, top) whose union rises to ~h over footprint radius r with the slope at the rim
        and at every crease = alpha; the caps ARE the collider (Ball parts of diameter 2R at Y top - R)"""
        sa, ca = math.sin(RAD(alpha)), math.cos(RAD(alpha))
        R = r / sa
        t = R * (1 - ca)
        caps = [(R, t)]
        while t < h - 0.25 and len(caps) < maxn:
            Rn = k * R
            s = Rn * sa
            prev = caps_h(caps, s)
            t = prev + Rn * (1 - ca)
            R = Rn
            caps.append((R, t))
        return caps

    def caps_h(caps, s):
        return max([0.0] + [t - R + math.sqrt(R * R - s * s) for R, t in caps if s < R])

    def caps_slope(caps, s):
        best, g = -1.0, 0.0
        for R, t in caps:
            if s < R:
                z = t - R + math.sqrt(R * R - s * s)
                if z > best:
                    best, g = z, s / math.sqrt(R * R - s * s)
        return g if best > 0 else 0.0

    def creases(caps, alpha=30.0):
        sa = math.sin(RAD(alpha))
        return [R * sa for R, t in caps]

    def walk_hill(S, rng, bid, r, h, segs, step, rocks, pines, pine_size, drift=None):
        """walkable snow hill = sphere-cap union + an upward-only bias (ring chords never dip under the collider) and
        a small upward noise, rock outcrops with snow caps, a short tree line on one flank"""
        b = S.add("Base")
        caps = caps_profile(r, h)
        # evenly spaced rings (creases are concave: a chord across one lies above the collider), rim, sunk outline
        n = max(2, int(math.ceil(r / step)))
        radii = [r * q / n for q in range(1, n + 1)] + [r * 1.07]
        crease_idx = {n - 1}
        ph = rng.uniform(0, 6.28)

        def hfun(x, y):
            s_ = math.hypot(x, y)
            taper = math.sin(math.pi * min(s_ / r, 1.0)) if s_ < r else 0.0
            noise = 0.18 * taper * (0.5 + 0.5 * math.sin(3 * math.atan2(y, x) + ph + s_ * 0.13))
            return caps_h(caps, s_) + (0.03 if s_ < r else 0.0) + noise

        def mat(c, n):
            if c.z < 0.02:
                return "wn_snow_deep"
            return "wn_snow_shade" if away(n) else "wn_snow"
        keep = []
        polar_field(b, radii, segs, hfun, mat, 1.0, rng, rjit=0.025, ajit=0.05, keep=keep, nojit=crease_idx, circ=True)
        # outcrops on the mid flank, tree line on one side
        for q in range(rocks):
            a = rng.uniform(0, 6.28)
            sr = r * rng.uniform(0.35, 0.72)
            x, y = sr * math.cos(a), sr * math.sin(a)
            sz = r * rng.uniform(0.045, 0.07)
            rock(b, (x, y, hfun(x, y) - sz * 0.25), sz, rng)
        a0 = rng.uniform(0, 6.28)
        for q in range(pines):
            a = a0 + (q - pines / 2) * rng.uniform(0.16, 0.24)
            sr = r * rng.uniform(0.62, 0.9)
            x, y = sr * math.cos(a), sr * math.sin(a)
            hh = pine_size * rng.uniform(0.75, 1.2)
            mini_pine(b, (x, y, hfun(x, y) - 0.25), hh * 0.3, hh, rng)
        if drift:
            drift(b, caps, hfun)
        # validation against the collider (SIM): slope of every surface triangle above ground, float / sink
        mx, flo, snk = 0.0, 0.0, 0.0
        for p, q, w, n in keep:
            cz = (p.z + q.z + w.z) / 3
            if cz <= 0.05:
                continue
            mx = max(mx, slope_of(n))
            for u, v in ((1 / 3, 1 / 3), (0.5, 0.5), (0.5, 0.0), (0.0, 0.5), (0.8, 0.1), (0.1, 0.8), (0.1, 0.1)):
                P = p + (q - p) * u + (w - p) * v
                if P.z < 0:
                    continue
                cz2 = caps_h(caps, math.hypot(P.x, P.y))
                flo = max(flo, cz2 - P.z)
                snk = max(snk, P.z - cz2)
        EXTRA[bid] = {"walkable": True, "maxSlopeDeg": round(mx, 1), "colliderFloatMax": round(flo, 3),
                      "colliderSinkMax": round(snk, 3), "capTop": round(caps[-1][1], 2),
                      "colliders": [{"shape": "Ball", "diameter": round(2 * R, 3), "centre": [0.0, round(t - R, 3), 0.0]}
                                    for R, t in caps]}
        return b

    # -------------------------------------------------------------- Groves: pines, bare tree, bush
    def pine(S, rng, H, r0, tiers, sides=6):
        b = S.add("Base")
        bm = b.bm
        th = H * 0.12
        hc = (H - th - 0.12) / (1 + 0.52 * (tiers - 1))
        b.cyl((0, 0, -0.3), r0 * 0.11, th + hc * 0.7 + 0.3, "wn_wood_dark", sides=5, r2=r0 * 0.07)
        lean = V((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)) * H * 0.018

        def mat_snow(c, n):
            return "wn_snow" if n.z > 0.5 else "wn_snow_shade"

        def mat_bough(c, n):
            return "wn_pine"
        for k in range(tiers):
            t = k / max(1, tiers - 1)
            zb = th + k * 0.52 * hc
            rk = r0 * (1 - 0.7 * t) * rng.uniform(0.92, 1.08)
            hk = hc * (1.0 if k < tiers - 1 else 1.1)
            ctr = lean * ((zb + hk) / H)
            apex = V((ctr.x + rng.uniform(-0.06, 0.06) * rk, ctr.y + rng.uniform(-0.06, 0.06) * rk, zb + hk))
            rot = rng.uniform(0, 2 * math.pi)
            rim, fr = [], []
            for i in range(2 * sides):
                a = rot + math.pi * i / sides + rng.uniform(-0.1, 0.1)
                tip = i % 2 == 0
                rr = rk * (rng.uniform(0.92, 1.08) if tip else rng.uniform(0.6, 0.7))
                z = zb - hk * rng.uniform(0.15, 0.24) if tip else zb + hk * 0.07
                rim.append(bm.verts.new((ctr.x + rr * math.cos(a), ctr.y + rr * math.sin(a), z)))
                fr.append(rng.uniform(0.64, 0.76) if tip else rng.uniform(0.44, 0.54))
            av = bm.verts.new(apex)
            uc = bm.verts.new((ctr.x, ctr.y, zb + hk * 0.1))
            m = 2 * sides
            for i in range(m):
                up_tri(b, rim[i], rim[(i + 1) % m], av, mat_bough)
                b._face((rim[(i + 1) % m], rim[i], uc), "wn_pine_dark")
            # the snow resting on this tier: a thin star-shaped cap over the upper part, ragged rim
            lift = V((0, 0, 0.1 + 0.012 * H))
            sa = bm.verts.new(apex + lift * 1.3)
            srim = [bm.verts.new(apex.lerp(rim[i].co, fr[i]) + lift) for i in range(m)]
            su = bm.verts.new(apex - V((0, 0, hk * 0.35)))
            for i in range(m):
                up_tri(b, srim[i], srim[(i + 1) % m], sa, mat_snow)
                b._face((srim[(i + 1) % m], srim[i], su), "wn_snow_shade")
        return b

    def b_pine_s(S, rng):
        pine(S, rng, 9.0, 3.0, 4)

    def b_pine_m(S, rng):
        pine(S, rng, 14.0, 4.3, 5)

    def b_pine_l(S, rng):
        pine(S, rng, 20.0, 5.7, 6)

    def b_tree_bare(S, rng):
        b = S.add("Base")
        snow = []
        H = 12.0

        def branch(p0, d, L, r, depth):
            p1 = p0 + d * L
            seg(b, p0, p1, r, "wn_wood_dark", sides=4 if depth < 2 else 3, r2=r * 0.7)
            if 1 <= depth <= 2 and abs(d.z) < 0.85:
                snow.append((p0, p1, r))
            if depth == 3:
                return
            n = 3 if depth == 0 else 2
            az0 = rng.uniform(0, 6.28)
            for i in range(n):
                az = az0 + 2 * math.pi * i / n + rng.uniform(-0.4, 0.4)
                el = RAD(rng.uniform(28, 52) if depth == 0 else rng.uniform(15, 45))
                nd = V((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
                nd = (nd + d * 0.35).normalized()
                start = p1 if (depth > 0 or i > 0) else p0 + d * L * 0.62
                branch(start, nd, L * rng.uniform(0.58, 0.7), r * 0.58, depth + 1)
        trunk_d = V((rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), 1)).normalized()
        seg(b, (0, 0, -0.3), (0, 0, 0.6), 0.62, "wn_wood_dark", sides=5, r2=0.5)
        branch(V((0, 0, 0.5)), trunk_d, H * 0.42, 0.5, 0)
        for p0, p1, r in snow[:7]:
            a, c = p0.lerp(p1, 0.12), p0.lerp(p1, 0.88)
            off = V((0, 0, r * 0.85))
            beam(b, a + off, c + off, r * 1.5, r * 0.75, "wn_snow")
        # a little drift at the foot
        b.ico((0.3, 0.2, -0.05), 1.1, "wn_snow", sub=1, scale_=(1.4, 1.1, 0.3), under="wn_snow_shade")

    def b_bush(S, rng):
        b = S.add("Base")
        for i in range(3):
            a = 2 * math.pi * i / 3 + rng.uniform(-0.3, 0.3)
            rb = rng.uniform(0.85, 1.15)
            c = V((math.cos(a) * 0.75, math.sin(a) * 0.6, 0.85 + rng.uniform(-0.05, 0.12)))
            R = rot_xyz(z=rng.uniform(0, 360))
            b.ico(c, rb, "wn_pine_light", sub=1, scale_=(1.2, 1.05, 1.0), R=R, under="wn_pine_dark", cut=0.0)
            b.ico(c + V((0, 0, rb * 0.5)), rb * 0.82, "wn_snow", sub=1, scale_=(1.25, 1.1, 0.42), R=R,
                  under="wn_snow_shade", cut=0.1)

    # -------------------------------------------------------------- Hills
    def b_hill_60(S, rng):
        walk_hill(S, rng, "wn_hill_60", 30.0, 14.0, 18, 4.3, 2, 4, 5.0)

    def b_hill_100(S, rng):
        walk_hill(S, rng, "wn_hill_100", 50.0, 24.0, 18, 7.2, 2, 6, 7.5)

    def b_knoll_30(S, rng):
        def drift(b, caps, hfun):
            # a wind drift on the lee (+X) side: low, sharp crest, tapering out past the rim (no overhang)
            L, W, H = 16.0, 5.5, 1.1
            x0 = 12.5

            def h(x, y):
                u = (x - x0) / (L / 2)
                v = y / (W / 2)
                base = hfun(x, y) if math.hypot(x, y) < 15 else 0.0
                along = max(0.0, 1 - u * u) ** 0.8
                across = max(0.0, 1 - abs(v - 0.15) ** 1.4)
                return base + H * along * across
            grid_field(b, [x0 + L / 2 * t for t in (-1, -0.66, -0.33, 0, 0.33, 0.66, 1)], [-1, -0.45, 0.15, 0.6, 1],
                       lambda x: W / 2 * (0.45 + 0.55 * math.sqrt(max(0.0, 1 - ((x - x0) / (L / 2)) ** 2))),
                       h, lambda c, n: "wn_snow" if n.x < 0.35 else "wn_snow_shade", 0.3)
        walk_hill(S, rng, "wn_knoll_30", 15.0, 6.5, 16, 3.0, 1, 0, 3.0, drift=drift)

    def b_ridge_160(S, rng):
        b = S.add("Base")
        L, W, H = 160.0, 50.0, 16.0
        bumps = [(-38.0, 26.0, 0.72), (14.0, 30.0, 1.0), (52.0, 18.0, 0.62)]
        norm = max(sum(a * math.exp(-((x - c) / w) ** 2) for c, w, a in bumps) for x in range(-80, 81))

        def along(x):
            e = max(0.0, 1 - (x / (L / 2)) ** 2)
            return sum(a * math.exp(-((x - c) / w) ** 2) for c, w, a in bumps) / norm * e ** 0.9

        def hfun(x, y):
            v = y / (W / 2 * (0.3 + 0.7 * math.sqrt(max(0.0, 1 - (x / (L / 2)) ** 2))))
            v = v - 0.12
            prof = max(0.0, math.cos(min(1.0, abs(v)) * math.pi / 2)) ** (1.15 if v < 0 else 1.5)
            return H * along(x) * prof + 0.4 * hash01(round(x, 1), round(y, 1), 5.0)

        def mat(c, n):
            if c.z < 0.02:
                return "wn_snow_deep"
            return "wn_snow_shade" if away(n) or slope_of(n) > 33 else "wn_snow"
        xs = [-80.0 + 160.0 * i / 14 for i in range(15)]
        grid_field(b, xs, [-1, -0.62, -0.28, 0.08, 0.42, 0.75, 1], lambda x: W / 2 * (0.3 + 0.7 * math.sqrt(
            max(0.0, 1 - (x / (L / 2)) ** 2))), hfun, mat, 1.0, rng, xjit=2.5, yjit=0.04)
        for x, y, s in ((-30, 8, 3.6), (18, -9, 4.4), (48, 6, 3.0)):
            rock(b, (x, y, hfun(x, y) - s * 0.3), s, rng)
        for q in range(9):
            x = -66 + q * 7.5 + rng.uniform(-2, 2)
            y = -W / 2 * 0.5 * (0.3 + 0.7 * math.sqrt(max(0.0, 1 - (x / 80) ** 2))) + rng.uniform(-3, 3)
            hh = rng.uniform(5.5, 8.0)
            mini_pine(b, (x, y, hfun(x, y) - 0.3), hh * 0.3, hh, rng)
        EXTRA["wn_ridge_160"] = {"walkable": False, "colliders": []}

    # -------------------------------------------------------------- Far: mountains
    def mountain(S, rng, bid, W, D, peaks):
        """peaks: (x, v, height, half-width left, half-width right); v = row (0 = crest row, -0.5 = foothill row).
        Each peak is a skewed pyramid reaching the ground at the base outline; grid columns sit on every apex and
        near its half-height points so each slope splits into a snow cap and rock; interior vertices get a little
        height noise (broken facets), the snowline is jittered per face; lit / blue-grey shadow by face normal"""
        b = S.add("Base")

        def ywid(x):
            return D / 2 * (0.55 + 0.45 * math.sqrt(max(0.0, 1 - (x / (W / 2)) ** 2)))

        def pyr(x, y, px, pv, ph, sl, sr):
            py = pv * ywid(px)
            sy = ywid(px) * (1.0 - abs(pv)) + 1e-6
            sx = sl if x < px else sr
            return ph - abs(x - px) * ph / sx - abs(y - py) * ph / sy

        apex = {(round(pk[0], 3)) for pk in peaks}

        def hfun(x, y):
            h = max([0.0] + [pyr(x, y, *pk) for pk in peaks])
            if round(x, 3) in apex and abs(y) < 1e-6:
                return h
            return max(0.0, h * (1 + 0.09 * (hash01(round(x, 1), round(y, 1), 7.0) - 0.5)))

        def mat(c, n):
            ph = max((pyr(c.x, c.y, *pk), pk[2]) for pk in peaks)[1]
            shade = n.x < -0.08 or n.y < -0.5
            line = ph * (0.4 + 0.12 * (hash01(round(c.x, 1), round(c.y, 1), 2.0) - 0.5))
            if c.z > line:
                return "wn_mtn_shade" if shade else "wn_mtn_snow"
            return "wn_mtn_rock_dark" if shade else "wn_mtn_rock"
        xs = {-W / 2, W / 2}
        for px, pv, ph, sl, sr in peaks:
            xs.add(px)
            if pv == 0:
                xs.add(px - sl * rng.uniform(0.42, 0.56))
                xs.add(px + sr * rng.uniform(0.42, 0.56))
        xs = sorted(x for x in xs if -W / 2 <= x <= W / 2)
        xs = [x for i, x in enumerate(xs) if i == 0 or x - xs[i - 1] > W * 0.02]
        xs[-1] = W / 2
        grid_field(b, xs, [-1.0, -0.5, -0.22, 0.0, 0.3, 0.6, 1.0], ywid, hfun, mat, 2.0)
        EXTRA[bid] = {"walkable": False, "colliders": []}

    def b_mtn_a(S, rng):
        mountain(S, rng, "wn_mtn_a", 480.0, 180.0, [(-150, 0, 112, 84, 110), (-24, 0, 150, 120, 140),
                                                     (128, 0, 124, 118, 86), (-84, -0.5, 58, 46, 60),
                                                     (205, 0, 66, 50, 34)])

    def b_mtn_b(S, rng):
        mountain(S, rng, "wn_mtn_b", 380.0, 150.0, [(-95, 0, 118, 88, 120), (56, 0, 96, 104, 78),
                                                     (150, 0, 60, 46, 38), (-20, -0.5, 46, 34, 48)])

    def b_mtn_c(S, rng):
        mountain(S, rng, "wn_mtn_c", 310.0, 130.0, [(-62, 0, 92, 70, 96), (46, 0, 84, 82, 64),
                                                     (125, 0, 42, 36, 28), (-128, 0, 36, 24, 30)])

    # -------------------------------------------------------------- Skyline: a distant cozy town (front = +Y)
    def win_dot(lit, x, yf, z, w, h, nrm=1):
        """lit window as a flat square pyramid on a wall facing +-Y (6 tris, reads as a square)"""
        bm = lit.bm
        y0 = yf - nrm * 0.1
        q = [bm.verts.new((x + sx * w / 2, y0, z + sz * h / 2)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        ap = bm.verts.new((x, yf + nrm * 0.35, z))
        for i in range(4):
            lit._face((q[i], q[(i + 1) % 4], ap), "lit_warm")
        lit._face(list(reversed(q)), "lit_warm")

    def town_house(b, lit, x, y, z0, w, d, hw, rise, wall, roof, ridge="x", chim=None, wins=2, rng=None):
        b.box((x, y, z0 - 3 + (hw + 3) / 2), (w, d, hw + 3), wall)
        o = 1.4
        if ridge == "x":
            dd = d / 2 + o
            prof = [(-dd, hw + z0 - 0.7), (0, hw + z0 + rise), (dd, hw + z0 - 0.7), (dd, hw + z0 - 1.9),
                    (0, hw + z0 + rise - 1.5), (-dd, hw + z0 - 1.9)]
            M = Matrix.Translation((0, y, 0))
            b.prism_x(prof, x - w / 2 - o, x + w / 2 + o, "wn_snow", M,
                      edge_mats=["wn_snow", "wn_snow", roof, roof, roof, roof], cap=roof)
            b.prism_x([(-d / 2, hw + z0), (0, hw + z0 + rise - 1.5), (d / 2, hw + z0)], x - w / 2, x + w / 2, wall, M)
        else:
            dd = w / 2 + o
            prof = [(-dd, hw + z0 - 0.7), (0, hw + z0 + rise), (dd, hw + z0 - 0.7), (dd, hw + z0 - 1.9),
                    (0, hw + z0 + rise - 1.5), (-dd, hw + z0 - 1.9)]
            M = Matrix.Translation((x, 0, 0))
            b.prism_y(prof, y - d / 2 - o, y + d / 2 + o, "wn_snow", M,
                      edge_mats=["wn_snow", "wn_snow", roof, roof, roof, roof], cap=roof)
            b.prism_y([(-w / 2, hw + z0), (0, hw + z0 + rise - 1.5), (w / 2, hw + z0)], y - d / 2, y + d / 2, wall, M)
        if chim:
            cx, cy = chim
            top = hw + z0 + rise + 2.5
            b.prism(K.oct_pts(x + cx, y + cy, 3.0, 3.0, 0.0), hw + z0, top, "wn_town_wall_b" if wall != "wn_town_wall_b"
                    else "wn_town_wall", top="wn_snow")
        yf = y + d / 2
        for i in range(wins):
            u = (i - (wins - 1) / 2) * (w / max(wins, 1.6)) * 0.95
            win_dot(lit, x + u, yf, z0 + hw * 0.52, 3.4, 4.4)
        return hw + z0 + rise

    def smoke(b, x, y, z, rng, n=3, s=1.0):
        for i in range(n):
            r_ = (1.9 + 1.2 * i) * s
            b.ico((x + i * 3.4 * s + rng.uniform(-0.6, 0.6), y + rng.uniform(-1, 1), z + 2.2 + i * 5.0 * s), r_,
                  "wn_smoke", sub=1, scale_=(1.15, 1.0, 0.85), R=rot_xyz(z=rng.uniform(0, 72)))

    def b_skyline(S, rng):
        b = S.add("Base")
        lit = S.add("stage1_lights")
        # terraced snowy rise under the town (front row on the ground, back rows higher)
        def hfun(x, y):
            v = (y + 40) / 80.0
            return 3.0 + 12.0 * max(0.0, min(1.0, 1 - v)) ** 1.2 * (0.6 + 0.4 * math.cos(x / 140 * 1.2))

        def mat(c, n):
            return "wn_snow" if n.z > 0.9 else "wn_snow_shade"
        grid_field(b, [-140 + 280 * i / 8 for i in range(9)], [-1, -0.3, 0.3, 1], lambda x: 46.0, hfun, mat, 1.0)

        def zb(x, y):
            return hfun(x, y) - 0.5
        walls = ["wn_town_wall", "wn_town_wall_b"]
        roofs = ["wn_town_roof", "wn_town_roof_b"]
        houses = [  # x, y, w, d, wall h, rise, ridge, chimney offset, windows
            (-118, 22, 22, 16, 15, 11, "x", (5, 0), 2), (-92, 26, 18, 18, 18, 12, "y", None, 1),
            (-66, 20, 24, 16, 14, 10, "x", (-6, 0), 2), (-6, 24, 20, 16, 16, 11, "y", (4, -2), 1),
            (20, 22, 26, 16, 17, 12, "x", None, 2), (98, 24, 22, 18, 15, 11, "x", (-5, 0), 2),
            (122, 18, 18, 16, 19, 13, "y", None, 1),
            (-104, -6, 24, 18, 20, 13, "y", (6, 2), 1), (-40, -10, 22, 18, 22, 13, "x", (6, 0), 2),
            (84, -8, 26, 18, 21, 14, "y", (-6, 2), 1), (118, -16, 20, 16, 24, 12, "x", None, 2),
        ]
        chimneys = []
        for i, (x, y, w, d, hw, rise, rd, ch, wn) in enumerate(houses):
            z0 = zb(x, y + d / 2)
            town_house(b, lit, x, y, z0, w, d, hw, rise, walls[i % 2], roofs[(i // 2) % 2], rd, ch, wn, rng)
            if ch and i % 3 != 2:
                chimneys.append((x + ch[0], y + ch[1], z0 + hw + rise + 2.5))
        # the hall (spire-free, no symbols): long, steep roof, tall windows
        hx, hy = 48, -4
        z0 = zb(hx, hy + 13)
        town_house(b, lit, hx, hy, z0, 40, 26, 24, 18, "wn_town_wall", "wn_town_roof", "x", None, 0, rng)
        for u in (-13, -4.5, 4.5, 13):
            win_dot(lit, hx + u, hy + 13, z0 + 12, 3.4, 9.0)
        # the clock tower (left of centre): shaft, belfry, glowing clock face, pyramid roof, gold ball finial
        tx, ty = -66, -16
        z0 = zb(tx, ty + 8)
        b.box((tx, ty, z0 - 2 + 33), (13, 13, 66), "wn_town_wall_b")
        b.box((tx, ty, z0 + 64 + 7), (15.5, 15.5, 14), "wn_town_wall")
        b.box((tx, ty, z0 + 78.5), (18.5, 18.5, 1.6), "wn_town_roof")
        b.cone((tx, ty, z0 + 79.3), 12.4, 22, "wn_town_roof", sides=4, rot=45)
        b.cone((tx, ty, z0 + 79.3 + 22 * 0.45 - 0.2), 12.4 * 0.55 + 0.35, 22 * 0.55 + 0.6, "wn_snow", sides=4, rot=45)
        octa(b, (tx, ty, z0 + 103.6), 1.6, 2.2, "wn_gold")
        cf = (tx, ty + 7.75, z0 + 71)
        lit.cyl(cf, 4.6, 0.5, "lit_warm", sides=8, rot=22.5, R=rot_xyz(x=-90))
        b.box((cf[0] + 0.0, cf[1] + 0.75, cf[2] + 1.6), (0.7, 0.3, 3.4), "metal")
        b.box((cf[0] + 1.0, cf[1] + 0.75, cf[2] + 0.1), (2.4, 0.3, 0.6), "metal")
        win_dot(lit, tx, ty + 6.5, z0 + 40, 3.0, 5.0)
        # pines between the houses (silhouette breaks)
        for x, y, h in ((-136, 8, 22), (-80, 30, 18), (-24, 30, 16), (8, -18, 24), (72, 30, 18), (140, 4, 22)):
            z = zb(x, y)
            r_ = h * 0.3
            b.cone((x, y, z), r_, h, "wn_pine", sides=5, rot=rng.uniform(0, 72))
            b.cone((x, y, z + h * 0.55), r_ * 0.45 + 0.4, h * 0.45 + 0.5, "wn_snow", sides=5, rot=rng.uniform(0, 72))
        for x, y, z in chimneys[:3]:
            smoke(b, x, y, z, rng, 3, 1.15)
        EXTRA["wn_skyline"] = {"walkable": False, "colliders": [], "front": "Blender +Y = Roblox -Z (yaw 90 deg -> faces -X)"}

    # -------------------------------------------------------------- Verge / dressing
    def drift(S, rng, L, W, H, cols):
        b = S.add("Base")
        c = 0.25   # crest offset toward +v (the lee side is steep)

        def ywid(x):
            return W / 2 * (0.3 + 0.7 * math.sqrt(max(0.0, 1 - (x / (L / 2)) ** 2)))

        def hfun(x, y):
            u = x / (L / 2)
            v = y / ywid(x)
            along = max(0.0, 1 - u * u) ** 0.65
            across = ((v + 1) / (c + 1)) ** 0.85 if v < c else max(0.0, (1 - v) / (1 - c)) ** 0.55
            return H * along * across * (0.9 + 0.2 * hash01(round(x, 2), 1.0))

        def mat(cn, n):
            if cn.z < 0.02:
                return "wn_snow_deep"
            return "wn_snow_shade" if n.y > 0.35 else "wn_snow"
        xs = [-L / 2 + L * i / (cols - 1) for i in range(cols)]
        grid_field(b, xs, [-1, -0.45, 0.05, c + 0.05, 0.62, 1], ywid, hfun, mat, 0.12, rng, yjit=0.03)

    def b_drift_2(S, rng):
        drift(S, rng, 2.0, 1.1, 0.45, 5)

    def b_drift_4(S, rng):
        drift(S, rng, 4.0, 1.7, 0.7, 7)

    def b_drift_7(S, rng):
        drift(S, rng, 7.0, 2.5, 1.05, 9)

    def b_hedge(S, rng):
        """snow-capped hedge: 14 long (X), 2 deep (Y), body 2.0-2.25 + snow to <= 2.6 (verge cap 3)"""
        b = S.add("Base")
        n = 5
        L = 14.0
        step = L / n
        for i in range(n):
            x = -L / 2 + step * (i + 0.5)
            w = step + (0.7 if 0 < i < n - 1 else 0.0)
            x0, x1 = max(-L / 2, x - w / 2), min(L / 2, x + w / 2)
            hh = 2.02 + 0.2 * rng.random()
            d = 1.86 + 0.12 * rng.random()
            cx, cw = (x0 + x1) / 2, x1 - x0
            b.prism(K.oct_pts(cx, rng.uniform(-0.04, 0.04), cw, d, 0.32), -0.1, hh, "wn_pine", top="wn_pine")
            b.prism(K.oct_pts(cx, 0, cw + 0.08, d + 0.14, 0.42), hh - 0.08, hh + 0.3 + 0.05 * rng.random(), "wn_snow",
                    top="wn_snow", side_mats=["wn_snow_shade" if k % 2 else "wn_snow" for k in range(8)])
        # a few drips of snow down the faces
        for i in range(4):
            x = -5.5 + i * 3.6 + rng.uniform(-0.6, 0.6)
            for sy in (-1, 1):
                if rng.random() < 0.6:
                    b.cone((x, sy * 1.0, 1.95), 0.32, 0.45, "wn_snow", sides=4, R=rot_xyz(x=180), rot=45)

    def b_snowman(S, rng):
        b = S.add("Base")
        for c, r in (((0, 0, 1.0), 1.3), ((0.05, 0, 2.75), 0.95), ((0.08, 0.02, 4.05), 0.66)):
            b.ico(c, r, "wn_snow", sub=1, scale_=(1, 1, 0.93), R=rot_xyz(z=rng.uniform(0, 72)), under="wn_snow_shade",
                  cut=-0.35)
        b.cyl((0.06, 0, 3.4), 0.74, 0.28, "door_red", sides=7)                         # scarf
        b.box((0.55, 0.62, 3.0), (0.26, 0.12, 0.9), "door_red", rot_xyz(z=20, y=12))  # scarf end
        b.cyl((0.08, 0.02, 4.55), 0.62, 0.12, "metal", sides=6)                       # hat brim
        b.cyl((0.08, 0.02, 4.62), 0.42, 0.75, "metal", sides=6)                       # hat
        b.cone((0.1, 0.62, 4.05), 0.1, 0.55, "maple", sides=4, R=rot_xyz(x=-90))     # carrot nose (Blender +Y = front)
        for x in (-0.22, 0.38):
            octa(b, (x, 0.6, 4.28), 0.07, 0.08, "eye")
        for z in (2.45, 2.85, 3.15):
            octa(b, (0.05, 0.92 - abs(z - 2.8) * 0.18, z), 0.08, 0.09, "eye")
        for sx in (-1, 1):
            p0 = V((sx * 0.85, 0, 2.9))
            p1 = p0 + V((sx * 1.3, 0.2, 0.7))
            seg(b, p0, p1, 0.08, "wn_wood_dark", sides=3)
            seg(b, p1, p1 + V((sx * 0.3, 0.1, 0.45)), 0.05, "wn_wood_dark", sides=3)

    def b_pond(S, rng):
        """frozen pond ~24 across: recessed ice disc, a lumpy snow rim with a few stones, two skate marks"""
        b = S.add("Base")
        n = 16
        Ri, Ro = 10.4, 12.0
        b.cyl((0, 0, -0.3), Ri + 0.4, 0.38, "wn_ice", sides=n, rot=rng.uniform(0, 20))
        bm = b.bm
        secs = []
        for j in range(n):
            a = 2 * math.pi * j / n
            h = rng.uniform(0.35, 0.75)
            ri = Ri * rng.uniform(0.97, 1.02)
            ro = Ro * rng.uniform(0.97, 1.04)
            pts = [(ri - 0.2, -0.1), (ri + 0.15, h * 0.85), ((ri + ro) / 2, h), (ro, -0.1)]
            secs.append([bm.verts.new((r_ * math.cos(a), r_ * math.sin(a), z)) for r_, z in pts])
        for j in range(n):
            A, B = secs[j], secs[(j + 1) % n]
            for k in range(4):
                k1 = (k + 1) % 4
                f = b._face((A[k], A[k1], B[k1], B[k]), "wn_snow")
                f.normal_update()
        # colour the inner rim faces shade (they face the ice)
        for f in list(bm.faces):
            if f.material_index == K.PIDX["wn_snow"] and len(f.verts) == 4:
                cen = f.calc_center_median()
                if math.hypot(cen.x, cen.y) < Ri + 0.4 and cen.z > 0.1:
                    f.material_index = K.PIDX["wn_snow_shade"]
        for j in (2, 7, 12):
            a = 2 * math.pi * j / n + 0.15
            rock(b, ((Ro - 0.4) * math.cos(a), (Ro - 0.4) * math.sin(a), 0.2), 0.75, rng, snow=True, sq=0.7)
        # skate marks: two shallow curves just above the ice
        for k, (cx, cy, r_, a0, a1) in enumerate(((-1.5, 1.0, 5.0, 0.3, 2.2), (2.0, -1.2, 4.0, 3.6, 5.3))):
            pts = [V((cx + r_ * math.cos(a0 + (a1 - a0) * t / 4), cy + r_ * math.sin(a0 + (a1 - a0) * t / 4), 0.1))
                   for t in range(5)]
            for p, q in zip(pts, pts[1:]):
                beam(b, p, q, 0.12, 0.04, "wn_ice_dark")
        EXTRA["wn_pond"] = {"walkable": False, "colliders": [], "note": "ice top Y 0.08: walk over it on the ground"}

    def b_fence(S, rng):
        """wooden fence run 12 long (X): 5 posts, 2 rails, snow on the top rail and the post tops; top <= 2.9"""
        b = S.add("Base")
        L = 12.0
        for i in range(5):
            x = -L / 2 + 0.2 + (L - 0.4) * i / 4
            h = 2.3 + rng.uniform(-0.08, 0.08)
            tilt = rot_xyz(y=rng.uniform(-2.5, 2.5), x=rng.uniform(-2, 2))
            b.box((x, 0, (h - 0.3) / 2), (0.36, 0.36, h + 0.3), "wn_wood", tilt)
            b.cone((x, 0, h - 0.18), 0.34, 0.5, "wn_snow", sides=4, rot=45, under="wn_snow_shade")
        for z in (0.9, 1.75):
            b.box((0, 0.24, z), (L, 0.14, 0.32), "wn_wood_dark")
        for k in range(4):
            x0 = -L / 2 + L * k / 4
            th = 0.12 + 0.08 * rng.random()
            b.prism(K.oct_pts(x0 + L / 8, 0.24, L / 4 + 0.05, 0.3, 0.1), 1.9, 1.9 + th, "wn_snow", top="wn_snow")

    def b_snow_pile(S, rng):
        """street-side plowed snow pile ~5 x 3 x 1.8 with a few chunks"""
        b = S.add("Base")

        def hfun(x, y):
            s = math.hypot(x / 2.5, y / 1.5)
            return 1.75 * max(0.0, 1 - s * s) ** 0.75 + 0.2 * hash01(round(x, 2), round(y, 2), 9.0) * (1 - min(s, 1))

        def mat(c, n):
            if c.z < 0.3:
                return "wn_snow_deep"
            return "wn_snow" if n.z > 0.72 else "wn_snow_shade"
        polar_field(b, [0.9, 1.7, 2.3, 2.62], 10, lambda x, y: hfun(x, y), mat, 0.15, rng, rjit=0.06, ajit=0.1,
                    ell=(1.0, 0.6))
        for x, y, r_ in ((1.9, 0.9, 0.42), (-2.2, -0.6, 0.36), (0.8, -1.3, 0.3)):
            b.ico((x, y, 0.12), r_, "wn_snow_shade", sub=1, scale_=(1.3, 1, 0.8), R=rot_xyz(z=rng.uniform(0, 90)),
                  under="wn_snow_deep")

    # -------------------------------------------------------------- Gate (span along Blender Y = Roblox Z)
    GATE = {"pillarY": 18.0, "signFace": {"size": [0.70, 2.6, 13.6], "centre": [0.0, 15.2, 0.0],
                                          "faces": ["Left", "Right"]}}

    def lantern(base, lit, x, y, z, sx):
        base.box((x + sx * 0.5, y, z + 1.25), (1.0, 0.22, 0.22), "metal")
        cx = x + sx * 1.15
        base.cone((cx, y, z + 0.66), 0.78, 0.62, "metal", sides=4, rot=45)
        base.cone((cx, y, z + 1.0), 0.42, 0.34, "wn_snow", sides=4, rot=45)
        base.box((cx, y, z - 0.74), (1.0, 1.0, 0.18), "metal")
        for dx, dy in ((-0.42, -0.42), (0.42, -0.42), (0.42, 0.42), (-0.42, 0.42)):
            base.box((cx + dx, y + dy, z), (0.12, 0.12, 1.36), "metal")
        lit.box((cx, y, z), (0.78, 0.78, 1.3), "lit_warm")

    def b_gate(S, rng):
        base = S.add("Base")
        lit = S.add("stage1_lights")
        PY = GATE["pillarY"]
        for sg in (-1, 1):
            y = sg * PY
            base.prism(K.oct_pts(0, y, 5.0, 5.0, 0.55), -0.3, 5.0, "stone_light", top="stone_light")
            for k in range(6):                                    # a few proud stones break the block
                sx = (-1, 1)[k % 2]
                base.box((sx * 2.55, y + rng.uniform(-1.6, 1.6), 0.8 + k * 0.7), (0.22, rng.uniform(1.0, 1.6), 0.62),
                         "stone_dark")
            base.prism(K.oct_pts(0, y, 5.7, 5.7, 0.6), 5.0, 5.6, "stone_dark", top="stone_dark")
            base.prism(K.oct_pts(0, y, 5.5, 5.5, 0.75), 5.55, 5.95, "wn_snow", top="wn_snow")
            base.prism(K.oct_pts(0, y, 3.0, 3.0, 0.35), 5.6, 17.6, "wn_wood", top="wn_wood")
            # knee brace into the beam, on the lane side
            beam(base, (0, y - sg * 1.4, 13.6), (0, y - sg * 5.2, 17.65), 0.8, 0.8, "wn_wood_dark")
            for sx in (-1, 1):
                lantern(base, lit, sx * 1.5, y, 11.6, sx)
            # drift at the foot (outer side of the lane)
            base.ico((0, y + sg * 2.8, -0.15), 2.2, "wn_snow", sub=1, scale_=(1.4, 0.9, 0.42), under="wn_snow_shade")
        # beam, roof board with snow
        base.box((0, 0, 18.5), (2.2, 2 * PY + 6.4, 1.8), "wn_wood_dark")
        roof = [(-2.3, 19.3), (0, 20.75), (2.3, 19.3), (2.3, 19.0), (0, 20.45), (-2.3, 19.0)]
        base.prism_y(roof, -PY - 3.6, PY + 3.6, "door_red", cap="door_red")
        snow = [(-2.45, 19.25), (0, 20.76), (2.45, 19.25), (2.45, 19.6), (0, 21.3), (-2.45, 19.6)]
        base.prism_y(snow, -PY - 3.75, PY + 3.75, "wn_snow", cap="wn_snow_shade",
                     edge_mats=["wn_snow_shade", "wn_snow_shade", "wn_snow", "wn_snow", "wn_snow", "wn_snow"])
        # hanging sign: wood frame + a flat green panel on both faces (NO text; SurfaceGui face in GATE)
        for sy in (-5.6, 5.6):
            base.box((0, sy, 17.27), (0.18, 0.18, 0.7), "metal")
        base.box((0, 0, 15.2), (0.6, 14.4, 3.4), "wn_wood")
        base.box((0, 0, 15.2), (0.66, 13.6, 2.6), "wn_sign")
        base.box((0, 0, 16.98), (0.72, 14.3, 0.2), "wn_snow")
        # garland along both faces of the beam, swagging between the pillars and the sign chains, with bulbs + bows
        hang = [-PY - 1.0, -5.6, 5.6, PY + 1.0]
        for sx in (-1, 1):
            xg = sx * 1.25
            for a, c in zip(hang, hang[1:]):
                sag = 1.25 if abs(c - a) > 12 else 0.55
                pts = [V((xg, a + (c - a) * t / 4, 17.55 - sag * 4 * (t / 4) * (1 - t / 4))) for t in range(5)]
                for p, q in zip(pts, pts[1:]):
                    seg(base, p, q, 0.36, "wn_holly", sides=3)
                for p in pts[1:-1:2] if sag < 1 else pts[1:-1]:
                    octa(lit, p + V((sx * 0.25, 0, -0.42)), 0.17, 0.24, "lit_warm")
            for yy in hang:
                if abs(yy) > 6:
                    M = Matrix.Translation((xg + sx * 0.2, yy - math.copysign(0.8, yy), 17.4)) @ rot_xyz(z=90).to_4x4()
                    for s_ in (-1, 1):
                        base.prism([(0, 0), (s_ * 0.5, 0.28), (s_ * 0.5, -0.28)], -0.1, 0.1, "door_red",
                                   M @ rot_xyz(x=90).to_4x4())
        EXTRA["wn_gate"] = {"walkable": False, "colliders": [], "signFace": GATE["signFace"],
                            "pillars": {"centresZ": [-PY, PY], "footprint": [5.7, 5.7], "postTop": 17.6}}

    BUILD_FN = {
        "wn_pine_s": b_pine_s, "wn_pine_m": b_pine_m, "wn_pine_l": b_pine_l, "wn_tree_bare": b_tree_bare,
        "wn_bush": b_bush, "wn_hill_60": b_hill_60, "wn_hill_100": b_hill_100, "wn_ridge_160": b_ridge_160,
        "wn_knoll_30": b_knoll_30, "wn_mtn_a": b_mtn_a, "wn_mtn_b": b_mtn_b, "wn_mtn_c": b_mtn_c,
        "wn_skyline": b_skyline, "wn_drift_2": b_drift_2, "wn_drift_4": b_drift_4, "wn_drift_7": b_drift_7,
        "wn_hedge": b_hedge, "wn_snowman": b_snowman, "wn_pond": b_pond, "wn_fence": b_fence,
        "wn_snow_pile": b_snow_pile, "wn_gate": b_gate,
    }
    assert set(BUILD_FN) == set(PIECE)

    # -------------------------------------------------------------- build / stats
    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        write_thaw()
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_winter"
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for bid, name, grp, budget, shadow in PIECES:
            coll = bpy.data.collections.new(bid)
            sc.collection.children.link(coll)
            S = K.Parts(bid)
            BUILD_FN[bid](S, rng_for(bid))
            objs = []
            for bld, meta in S.parts:
                if bld.tris() == 0:
                    bld.bm.free()
                    continue
                ob = bld.finish(coll, mats)
                ob["hac_role"] = meta["role"]
                ob["hac_group"] = meta["group"]
                ob["hac_rest_loc"] = list(ob.location)
                objs.append((ob, meta))
            info[bid] = objs
        return sc, info

    def stats(info):
        bpy.context.view_layer.update()
        out, ok, total = {}, True, 0
        for bid, name, grp, budget, shadow in PIECES:
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            objs = {}
            for ob, meta in info[bid]:
                t, lo, hi = K._ob_stats(ob)
                objs[ob.name] = t
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            size = [round(HI[0] - LO[0], 2), round(HI[2], 2), round(HI[1] - LO[1], 2)]   # Roblox X, Y(top), Z
            good = T <= budget and LO[2] >= -SINK_MAX - 1e-6 and len(info[bid]) <= 2
            ex = EXTRA.get(bid, {})
            if ex.get("walkable"):
                good = good and ex["maxSlopeDeg"] <= 36.0 and ex["colliderFloatMax"] <= 0.4
            ok = ok and good
            total += T
            out[bid] = {"tris": T, "budget": budget, "parts": len(info[bid]), "sizeXYZ": size,
                        "bottom": round(LO[2], 2), "ok": good, "objects": objs}
            print("[winter] %-13s %-8s tris %4d/%4d parts %d size X %6.1f  Y %6.2f  Z %6.1f  bottom %5.2f %s %s" % (
                bid, grp, T, budget, len(info[bid]), size[0], size[1], size[2], LO[2], "OK" if good else "OVER",
                {k: v for k, v in ex.items() if k in ("maxSlopeDeg", "colliderFloatMax", "colliderSinkMax", "capTop")}))
        print("[winter] kit total tris %d / %d" % (total, KIT_BUDGET))
        ok = ok and total <= KIT_BUDGET
        return out, ok, total

    def write_thaw():
        pal = [(n, THAW.get(n, h), e) for n, h, e in K.PALETTE]

        def pix(x, y):
            c = x // K.COLW
            return K.hex_rgb(pal[c][1]) if c < len(pal) else (128, 128, 128)
        K._write_png(os.path.join(EXPORT, THAW_FILE), K.TEX, K.TEX, pix)

    # -------------------------------------------------------------- export (OBJ + FBX + build json)
    def export(sc, info):
        objdir, fbxdir = os.path.join(EXPORT, "obj"), os.path.join(EXPORT, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build_info = {"format": "hac-winter-v1-build/1", "generator": GENERATOR, "kit": "art/blender/hac_suburban_kit.py",
                      "kitVersion": K.KIT_VERSION, "blender": bpy.app.version_string,
                      "palette": {"file": PALETTE_FILE, "thaw": THAW_FILE, "size": [K.TEX, K.TEX], "columns": K.COLS,
                                  "column_px": K.COLW, "colours": K.palette_rows()},
                      "pieces": {}}
        for bid, name, grp, budget, shadow in PIECES:
            objs = [ob for ob, meta in info[bid]]
            for ob in sc.objects:
                ob.select_set(False, view_layer=vl)
            for ob in objs:
                ob.select_set(True, view_layer=vl)
            vl.objects.active = objs[0]
            bpy.ops.wm.obj_export(filepath=os.path.join(objdir, bid + ".obj"), export_selected_objects=True,
                                  export_animation=False, apply_modifiers=True, export_uv=True, export_normals=True,
                                  export_colors=False, export_materials=True, export_triangulated_mesh=True,
                                  export_object_groups=False, export_material_groups=False, export_vertex_groups=False,
                                  export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0,
                                  path_mode="STRIP")
            bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, bid + ".fbx"), use_selection=True,
                                     object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                     apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                     mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP", add_leaf_bones=False)
            e = {"name": name, "landscapeGroup": grp, "budget": budget, "castShadow": shadow,
                 "obj": "obj/%s.obj" % bid, "fbx": "fbx/%s.fbx" % bid, "objects": {}, "extra": EXTRA.get(bid, {})}
            for ob, meta in info[bid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                if emissive:
                    assert len(cols) == 1, (ob.name, "an emissive object must be one colour", cols)
                e["objects"][ob.name] = {"role": meta["role"], "group": meta["group"], "emissive": emissive,
                                         "colours": cols}
            build_info["pieces"][bid] = e
            for ob in objs:
                ob.select_set(False, view_layer=vl)
        with open(os.path.join(EXPORT, BUILD_JSON), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(build_info, fh, indent=1)
            fh.write("\n")
        return build_info

    # ============================================================== renders
    HAZE = {"col": (0.80, 0.86, 0.93), "near": 90.0, "far": 1500.0, "max": 0.82, "emit": 1.0}

    def add_haze(m):
        """distance haze in the shader (cheap aerial perspective): Mix(BSDF, Emission(haze), f(view distance))"""
        nt = m.node_tree
        if nt.nodes.get("haze_mix"):
            return
        out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
        src = out.inputs["Surface"].links[0].from_socket
        cam = nt.nodes.new("ShaderNodeCameraData")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.name = "haze_rng"
        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = "POWER"
        pw.inputs[1].default_value = 0.75
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.name = "haze_mul"
        em = nt.nodes.new("ShaderNodeEmission")
        em.name = "haze_col"
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.name = "haze_mix"
        nt.links.new(cam.outputs["View Distance"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], pw.inputs[0])
        nt.links.new(pw.outputs[0], mul.inputs[0])
        nt.links.new(mul.outputs[0], mix.inputs["Fac"])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])

    def set_haze(on=True, col=None, maxf=None, emit=None, lit_strength=1.2):
        for m in bpy.data.materials:
            if not m.use_nodes or not m.node_tree.nodes.get("haze_mix"):
                continue
            nt = m.node_tree
            mr = nt.nodes["haze_rng"]
            mr.inputs["From Min"].default_value = HAZE["near"]
            mr.inputs["From Max"].default_value = HAZE["far"]
            mr.inputs["To Min"].default_value = 0.0
            mr.inputs["To Max"].default_value = 1.0
            f = (maxf if maxf is not None else HAZE["max"]) if on else 0.0
            if m.name == "lit_warm":
                f *= 0.3
            nt.nodes["haze_mul"].inputs[1].default_value = f
            c = col or HAZE["col"]
            nt.nodes["haze_col"].inputs["Color"].default_value = (*c, 1.0)
            nt.nodes["haze_col"].inputs["Strength"].default_value = emit if emit is not None else HAZE["emit"]
        m = bpy.data.materials.get("lit_warm")
        bs = m.node_tree.nodes.get("Principled BSDF") if m else None
        if bs and "Emission Strength" in bs.inputs:
            bs.inputs["Emission Strength"].default_value = lit_strength

    def flat(name, hexcol, rough=0.9):
        rgb = tuple(K._srgb_to_lin(v) for v in K.hex_rgb(hexcol))
        m = K.flat_material(name, rgb)
        bs = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]
        if bs:
            bs[0].inputs["Roughness"].default_value = rough
        add_haze(m)
        return m

    def flat_noh(name, hexcol):
        return K.flat_material(name, lin(hexcol), emit=True)

    def emit_mat(name, hexcol, strength):
        rgb = tuple(K._srgb_to_lin(v) for v in K.hex_rgb(hexcol))
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        em.name = "glow"
        em.inputs["Color"].default_value = (*rgb, 1)
        em.inputs["Strength"].default_value = strength
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        return m

    def quad_obj(coll, name, x0, x1, z0, z1, y, mat):
        """flat rectangle in ROBLOX coordinates (x0..x1, z0..z1) at Roblox height y"""
        me = bpy.data.meshes.new(name)
        pts = [r2b(x0, y, z0), r2b(x1, y, z0), r2b(x1, y, z1), r2b(x0, y, z1)]
        me.from_pydata(pts, [], [(0, 1, 2, 3)])
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        ob.visible_shadow = False
        return ob

    def box_obj(coll, name, x0, x1, y0, y1, z0, z1, mat):
        """axis-aligned box in ROBLOX coordinates"""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        cx, cy, cz = r2b((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        bmesh.ops.scale(bm, vec=(x1 - x0, z1 - z0, y1 - y0), verts=bm.verts)
        bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=bm.verts)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob

    def inst(coll, bid, x, y, z, yaw=0.0, s=1.0, sv=None):
        """a placed copy (linked mesh data) at Roblox (x, y, z), CFrame.Angles(0, yaw deg, 0), uniform scale s"""
        emp = bpy.data.objects.new("i_" + bid, None)
        emp.location = r2b(x, y, z)
        emp.rotation_euler = (0, 0, RAD(yaw))
        emp.scale = (s, s, s if sv is None else sv)
        coll.objects.link(emp)
        for ob in bpy.data.collections[bid].objects:
            c = ob.copy()
            c.location = V(ob.get("hac_rest_loc", ob.location))
            c.parent = emp
            coll.objects.link(c)
            if ob["hac_group"] == "stage1_lights":
                c.visible_shadow = False
        return emp

    # -------------------------------------------------------------- the measured world (A09 section 1, mode A)
    COLS_X = (-84.0, 0.0, 84.0)
    KEEP = ([("Plot%d" % (i + 1), cx - 40, cx + 40, -158.0, -22.45) for i, cx in enumerate(COLS_X)]
            + [("Plot%d" % (i + 4), cx - 40, cx + 40, 22.45, 158.0) for i, cx in enumerate(COLS_X)]
            + [("Cam%d" % (i + 1), cx - 40, cx + 40, -158.0, 34.0) for i, cx in enumerate(COLS_X)]
            + [("Cam%d" % (i + 4), cx - 40, cx + 40, -34.0, 158.0) for i, cx in enumerate(COLS_X)]
            + [("Street", -156.7, 158.0, -27.0, 27.0), ("Shop", -179.4, -149.5, -23.4, 23.4),
               ("Plaza", 158.0, 192.0, -17.0, 17.0)])
    SPOT = ("StockSpawn", -206.0, -194.0, -6.0, 6.0)
    VISTA = (192.0, 622.0, -30.0, 30.0)
    CORE = {"coreW": -179.4, "coreE": 192.0, "plotX0": -124.0, "plotX1": 124.0, "plotZ0": -158.0, "plotZ1": 158.0,
            "streetHalf": 27.0, "midX": (-179.4 + 192.0) / 2}

    def rect_d(x, z, r):
        dx = max(r[1] - x, x - r[2], 0.0)
        dz = max(r[3] - z, z - r[4], 0.0)
        if dx == 0 and dz == 0:
            return -1.0
        return math.hypot(dx, dz)

    def allowed(d):
        if d < 0:
            return 0.0
        if d < 4:
            return 0.4
        if d < 12:
            return 3.0
        if d < 40:
            return 18.0
        return min(18 + (d - 40) * 0.3, 150.0)

    def envelope_check(placed):
        """every vertex of every placed piece (Roblox coords) against the A09 keep-clear envelope (SIM)"""
        bpy.context.view_layer.update()
        fails = []
        for bid, emp in placed:
            worst = None
            for c in emp.children:
                M = emp.matrix_basis @ c.matrix_basis   # not linked to a view layer yet
                for v in c.data.vertices:
                    p = M @ v.co
                    x, y, z = p.x, p.z, -p.y
                    if y <= 0.4:
                        continue
                    d = min(rect_d(x, z, r) for r in KEEP)
                    if bid == "wn_gate":
                        lim = 22.0 if d >= 12 else 0.0
                    else:
                        lim = allowed(d)
                        if VISTA[0] <= x <= VISTA[1] and VISTA[2] <= z <= VISTA[3]:
                            lim = min(lim, 3.0)
                        if rect_d(x, z, SPOT) < 0:
                            lim = 0.0
                    if y > lim + 0.01 and (worst is None or y - lim > worst[0]):
                        worst = (y - lim, x, y, z, d, lim)
            if worst:
                fails.append("%s at (%.0f, %.0f): top %.1f > %.1f by %.1f (d %.1f)" % (
                    bid, emp.location.x, -emp.location.y, worst[2], worst[5], worst[0], worst[4]))
        return fails

    def layout(coll):
        """the composed valley: the real landscape plan (BuildLandscape T table, A09) dressed with the kit"""
        rng = random.Random(4242)
        placed = []

        def P(bid, x, z, yaw=None, s=1.0, y=0.0):
            yaw = rng.uniform(0, 360) if yaw is None else yaw
            placed.append((bid, inst(coll, bid, x, y, z, yaw, s)))

        c = CORE
        # --- ground pieces of the town (stand-ins, not kit): snow meadow, plots, street, shop, plaza, lane, lamps
        snow_g = flat("g_snow", "E4EBF3")
        quad_obj(coll, "ground", -2400, 2400, -2400, 2400, 0.0, snow_g)
        plot_m, land_m, porch_m = flat("g_plot", "9EA4AD"), flat("g_land", "B5BBC3"), flat("g_porch", "D9D6CF")
        for cx in COLS_X:
            for sz in (-1, 1):
                z0, z1 = sorted((sz * 158.0, sz * 37.0))
                quad_obj(coll, "land", cx - 40, cx + 40, z0, z1, 0.04, land_m)
                z0, z1 = sorted((sz * 101.0, sz * 37.0))
                quad_obj(coll, "plot", cx - 32, cx + 32, z0, z1, 0.06, plot_m)
                z0, z1 = sorted((sz * 37.0, sz * 27.0))
                box_obj(coll, "porch", cx - 32, cx + 32, 0, 1.0, z0, z1, porch_m)
        road, walk = flat("g_road", "4B5566"), flat("g_walk", "D2D6DC")
        quad_obj(coll, "road", -150, 150, -15, 15, 0.1, road)
        for sz in (-1, 1):
            z0, z1 = sorted((sz * 15.0, sz * 23.0))
            box_obj(coll, "walk", -150, 150, 0, 0.4, z0, z1, walk)
        box_obj(coll, "median", -150, 150, 0, 0.72, -3, 3, flat("g_median", "E8EDF3"))
        box_obj(coll, "plaza", 150, 192, 0, 0.4, -23, 23, walk)
        box_obj(coll, "shopplaza", -157, -150, 0, 0.4, -23, 23, walk)
        box_obj(coll, "shop", -179, -157, 0, 24, -22, 22, flat("g_shop", "C8655A"))
        box_obj(coll, "shoproof", -180, -156, 24, 27, -23.4, 23.4, flat("g_shoproof", "F2F6FC"))
        box_obj(coll, "shoptower", -172, -164, 24, 31.4, -4, 4, flat("g_shoptower", "E8D9B8"))
        board = flat("g_board", "2E7D5B")
        box_obj(coll, "boardA", 185.75, 186.9, 0, 14.8, -13.6, -1.4, board)
        box_obj(coll, "boardB", 185.75, 186.9, 0, 14.8, 1.4, 13.6, board)
        box_obj(coll, "lane", 192, 602, 0, 0.4, -8, 8, flat("g_lane", "DCD3C6"))
        post, glow = flat("g_post", "39404D"), emit_mat("g_lamp", "FFD27A", 3.0)
        for x, z in ((-120, -16.5), (-60, -16.5), (24, -16.5), (104, -16.5), (-104, 16.5), (-24, 16.5), (60, 16.5),
                     (120, 16.5), (-153.5, -19.5), (-153.5, 19.5), (189.5, -15.5), (189.5, 15.5)):
            box_obj(coll, "lamppost", x - 0.2, x + 0.2, 0, 8.0, z - 0.2, z + 0.2, post)
            box_obj(coll, "lamp", x - 0.55, x + 0.55, 7.7, 8.8, z - 0.55, z + 0.55, glow)

        # --- Verge: snowy hedges exactly where BuildLandscape puts its hedge runs (14 long, 2 gaps)
        def run(axis, fixed, a, b_):
            at = a
            while at + 14 <= b_ + 0.01:
                if axis == "x":
                    P("wn_hedge", at + 7, fixed, 0 if rng.random() < 0.5 else 180)
                else:
                    P("wn_hedge", fixed, at + 7, 90 if rng.random() < 0.5 else 270)
                if rng.random() < 0.55:          # a drift at the hedge foot, on the outer side
                    k = rng.choice(["wn_drift_4", "wn_drift_7", "wn_drift_2"])
                    off = 2.4 * (1 if fixed > 0 else -1)
                    if axis == "x":
                        P(k, at + 7 + rng.uniform(-4, 4), fixed + off, 0 if fixed > 0 else 180)
                    else:
                        P(k, fixed + off, at + 7 + rng.uniform(-4, 4), 90 if fixed < 0 else 270)
                at += 16
        hz = 7.0
        run("x", c["plotZ0"] - hz, c["plotX0"], c["plotX1"])
        run("x", c["plotZ1"] + hz, c["plotX0"], c["plotX1"])
        for xs_ in (c["plotX0"] - hz, c["plotX1"] + hz):
            run("z", xs_, c["plotZ0"], -c["streetHalf"] - 8)
            run("z", xs_, c["streetHalf"] + 8, c["plotZ1"])
        run("x", -11.0, c["coreE"] + 6, c["coreE"] + 22 + 48)
        run("x", 11.0, c["coreE"] + 6, c["coreE"] + 22 + 48)

        # --- Groves: the recipe's grove centres, trees mixed so no two neighbours are the same
        mix = ["wn_pine_m", "wn_pine_s", "wn_pine_m", "wn_tree_bare", "wn_pine_m", "wn_bush", "wn_pine_s"]

        def grove(cx, cz, n, kinds=None, radius=10.0):
            ks = kinds or mix
            o = rng.randrange(len(ks))
            for i in range(1, n + 1):
                a, r = i * 2.399963, radius * math.sqrt((i - 0.5) / n)
                P(ks[(i + o) % len(ks)], cx + r * math.cos(a) + rng.uniform(-1.5, 1.5),
                  cz + r * math.sin(a) + rng.uniform(-1.5, 1.5), None, rng.uniform(0.85, 1.12))
            if rng.random() < 0.7:
                P("wn_bush", cx + rng.uniform(-radius, radius), cz + radius + 2, None, rng.uniform(0.8, 1.1))
        gEdge = 27.0
        for sz in (-1, 1):
            cz = sz * (c["streetHalf"] + c["plotZ1"]) / 2
            grove(c["plotX0"] - gEdge, cz, 6)
            grove(c["plotX1"] + gEdge, cz, 6)
            grove(c["coreW"] - gEdge, sz * 60.0, 6)
            zb = (c["plotZ0"] if sz < 0 else c["plotZ1"]) + sz * gEdge
            for x in (c["plotX0"] + 10, -42.0, 42.0, c["plotX1"] - 10):
                grove(x, zb, 4)
        # tall pines only where the envelope allows 20 studs (d >= 47): between the near hills, outer ring
        for x, z in ((-200, -205), (-40, -240), (60, -236), (215, -180), (-235, 185), (-30, 236), (70, 232),
                     (220, 175), (-268, -30), (-262, 32)):
            grove(x, z, 5, ["wn_pine_l", "wn_pine_m", "wn_pine_l", "wn_pine_s"], 14.0)

        # --- Hills: near ring (dist 40 from the core edges), mid ring (dist 110), sizes from T.nearHills / midHills
        def ring_pos(side, along, off):
            if side == "N":
                return along, c["plotZ0"] - off
            if side == "S":
                return along, c["plotZ1"] + off
            if side == "W":
                return c["coreW"] - off, along
            return c["coreE"] + off, along
        near = [("N", -120, 55, "wn_hill_100"), ("N", -10, 60, "wn_hill_60"), ("N", 105, 55, "wn_hill_100"),
                ("S", -95, 55, "wn_hill_60"), ("S", 15, 60, "wn_hill_100"), ("S", 120, 55, "wn_hill_60"),
                ("W", -90, 60, "wn_hill_100"), ("W", 40, 60, "wn_hill_60"),
                ("E", -94, 60, "wn_hill_100"), ("E", 94, 60, "wn_hill_60")]
        for side, along, r, bid in near:
            x, z = ring_pos(side, along, 40 + r)
            P(bid, x, z, None, r / (50.0 if bid == "wn_hill_100" else 30.0))
        mid = [("N", -300, 120), ("N", -60, 140), ("N", 200, 120), ("N", 420, 110), ("S", -380, 110), ("S", -140, 130),
               ("S", 110, 140), ("S", 340, 120), ("W", -180, 120), ("W", 150, 120), ("E", -200, 110), ("E", 200, 110)]
        for side, along, r in mid:
            x, z = ring_pos(side, along, 110 + r)
            P("wn_hill_100", x, z, None, r / 50.0)
        # knolls in the side lots and by the lane, ridges layering the distance between the mid ring and the far ring
        for x, z, s in ((-200, -140, 1.0), (-205, 130, 1.1), (232, -95, 0.9), (240, 100, 1.0)):
            P("wn_knoll_30", x, z, None, s)
        for deg, rad, s in ((60, 470, 2.2), (115, 500, 2.4), (160, 455, 2.0), (205, 490, 2.3), (250, 470, 2.2),
                            (300, 495, 2.4), (30, 520, 2.0), (-30, 520, 2.0)):
            a = RAD(deg)
            x, z = c["midX"] + rad * math.cos(a), rad * math.sin(a)
            P("wn_ridge_160", x, z, math.degrees(math.pi / 2 - a) + 90 + rng.uniform(-15, 15), s)

        # --- Far: mountains on the 600-680 ring, gap +-20 deg toward the east vista; front faces the town
        k = 0
        for i in range(20):
            deg = i * 18 + 9
            wrapped = (deg + 180) % 360 - 180
            if abs(wrapped) < 22:
                continue
            a = RAD(deg)
            rad = 600 + (i % 3) * 40
            x, z = c["midX"] + rad * math.cos(a), rad * math.sin(a)
            bid = ("wn_mtn_a", "wn_mtn_b", "wn_mtn_c")[k % 3]
            s = (0.9, 1.1, 1.2)[k % 3] * rng.uniform(0.94, 1.0)     # mtn_a 150 x 0.9 stays under the 140 cap
            P(bid, x, z, math.degrees(math.pi / 2 - a) + rng.uniform(-8, 8), s)
            k += 1
        # --- Skyline beyond the lane (the old 14 towers: x 662..742, z -130..130), front toward the town (-X)
        P("wn_skyline", c["coreE"] + 470 + 58, 0, 90.0, 1.25)
        # --- Gate across the lane, 22 past the plaza
        P("wn_gate", c["coreE"] + 22, 0, 0.0, 1.0)
        # --- dressing: lane drifts and fences, snow piles at the street ends, snowmen, the pond
        for i in range(9):
            x = 272 + i * 36 + rng.uniform(-6, 6)
            for sz in (-1, 1):
                if rng.random() < 0.7:
                    P(rng.choice(["wn_drift_4", "wn_drift_7", "wn_drift_2"]), x, sz * 9.6, 0 if sz > 0 else 180)
        for i in range(6):
            for sz in (-1, 1):
                P("wn_fence", 282 + i * 12.2, sz * 13.5, 0 if sz < 0 else 180)
        for x, z in ((168, -35), (168, 35), (-162, -36), (-162, 36)):
            P("wn_snow_pile", x, z)
        P("wn_snowman", 206, -42, 200)
        P("wn_snowman", -200, 42, 30)
        P("wn_pond", -200, -112, None, 1.0)
        P("wn_fence", -186, -126, 30)
        P("wn_snowman", -185, -96, 160, 0.9)
        return placed

    # -------------------------------------------------------------- render scenes
    def sky_world(name, stops, strength):
        w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
        w.use_nodes = True
        nt = w.node_tree
        for n in list(nt.nodes):
            if n.type not in ("BACKGROUND", "OUTPUT_WORLD"):
                nt.nodes.remove(n)
        bg = nt.nodes.get("Background")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        els = ramp.color_ramp.elements
        while len(els) > 1:
            els.remove(els[-1])
        els[0].position, els[0].color = stops[0][0], (*stops[0][1], 1)
        for pos, col in stops[1:]:
            e = els.new(pos)
            e.color = (*col, 1)
        nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = strength
        return w

    def lin(hexcol):
        return tuple(K._srgb_to_lin(v) for v in K.hex_rgb(hexcol))

    LOOKS = {
        "day": {"sky": [(0.0, lin("D7E3EF")), (0.08, lin("BCD2E8")), (0.45, lin("7FA9D6"))], "sky_s": 1.0,
                "sun": (2.3, 36.0, 140.0, (1.0, 0.96, 0.9)), "haze": lin("CFDCE9"), "hmax": 0.78, "hemit": 1.0,
                "lit": 0.7, "lamp": 1.2},
        "dusk": {"sky": [(0.0, lin("E8A07A")), (0.05, lin("B98DA4")), (0.22, lin("4F5D8E")), (0.6, lin("1F2A52"))],
                 "sky_s": 0.55, "sun": (0.55, 4.0, 115.0, (1.0, 0.62, 0.42)), "haze": lin("6E6F92"), "hmax": 0.7,
                 "hemit": 0.55, "lit": 9.0, "lamp": 8.0},
    }

    def render_scene(name, res, look):
        old = bpy.data.scenes.get(name)
        if old:
            bpy.data.scenes.remove(old)
        sc = bpy.data.scenes.new(name)
        engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
        sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.resolution_percentage = 100
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        try:
            sc.eevee.taa_render_samples = 16
        except Exception:
            pass
        L = LOOKS[look]
        sc.world = sky_world("w_" + look, L["sky"], L["sky_s"])
        e, sun_el, sun_az, col = L["sun"]
        sun = bpy.data.lights.new(name + "_sun", "SUN")
        sun.energy = e
        sun.color = col
        sun.angle = RAD(3)
        so = bpy.data.objects.new(name + "_sun", sun)
        so.rotation_euler = (RAD(90 - sun_el), 0.0, RAD(sun_az))
        sc.collection.objects.link(so)
        set_haze(True, L["haze"], L["hmax"], L["hemit"], L["lit"])
        lm = bpy.data.materials.get("g_lamp")
        if lm:
            lm.node_tree.nodes["glow"].inputs["Strength"].default_value = L["lamp"]
        return sc

    def cam_at(sc, pos, look_at, fov_v, clip=6000.0):
        """camera from Roblox position / look-at, vertical field of view (Roblox FieldOfView)"""
        cam = bpy.data.cameras.new("cam")
        cam.sensor_fit = "VERTICAL"
        cam.sensor_height = 24.0
        cam.lens = 12.0 / math.tan(RAD(fov_v) / 2)
        cam.clip_start = 0.5
        cam.clip_end = clip
        co = bpy.data.objects.new("cam", cam)
        p, t = V(r2b(*pos)), V(r2b(*look_at))
        co.location = p
        co.rotation_euler = (t - p).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    VIEWS = {   # name: (pos, look_at, FieldOfView) in Roblox coordinates
        "porch": ((80.0, 9.0, -30.0), (242.0, 7.0, -145.0), 70.0),
        "street_east": ((60.0, 6.0, 0.0), (400.0, 14.0, 0.0), 70.0),
        "porch_north": ((0.0, 9.0, -24.0), (0.0, 4.0, -200.0), 70.0),
        "topdown": ((6.0, 1500.0, 40.0), (6.0, 0.0, 0.0), 62.0),
        "topdown_core": ((6.0, 460.0, 40.0), (6.0, 0.0, 0.0), 70.0),
        "gate_close": ((248.0, 7.0, 30.0), (214.0, 12.5, 0.0), 60.0),
    }

    def scene_renders(tag=""):
        coll = bpy.data.collections.new("valley")
        placed = layout(coll)
        fails = envelope_check(placed)
        print("[winter] envelope check: %d placed pieces, %d failures" % (len(placed), len(fails)))
        for f in fails:
            print("   ENVELOPE", f)
        counts = {}
        for bid, emp in placed:
            counts[bid] = counts.get(bid, 0) + 1
        out = []
        jobs = [("porch", "day"), ("street_east", "day"), ("porch_north", "day"), ("topdown", "day"),
                ("topdown_core", "day"), ("gate_close", "day"), ("porch", "dusk"), ("street_east", "dusk"),
                ("gate_close", "dusk")]
        for view, look in jobs:
            sc = render_scene("r_%s_%s" % (view, look), (1600, 900), look)
            sc.collection.children.link(coll)
            pos, at, fov = VIEWS[view]
            cam_at(sc, pos, at, fov)
            p = os.path.join(EVID, "B08_scene_%s%s%s.png" % (view, "" if look == "day" else "_" + look, tag))
            K.do_render(sc, p)
            out.append(p)
            bpy.data.scenes.remove(sc)
        return {"renders": out, "envelopeFailures": fails, "placed": counts}

    # -------------------------------------------------------------- line-ups
    def lineup(path, ids, spacing_extra, elev, res, label_size, zc=None, player=True, yaw=None, label_y=None):
        sc = render_scene("r_lineup", res, "day")
        set_haze(False, lit_strength=0.8)
        coll = sc.collection
        quad_obj(coll, "ground", -6000, 6000, -6000, 6000, 0.0, flat("g_snow", "E4EBF3"))
        items = list(ids) + (["player"] if player else [])
        widths = []
        yaw = yaw or {}
        for bid in items:
            if bid == "player":
                widths.append(2.0)
                continue
            Rz = Matrix.Rotation(RAD(yaw.get(bid, 0.0)), 4, "Z")
            xs = [(Rz @ ob.matrix_world @ v.co).x for ob in bpy.data.collections[bid].objects for v in ob.data.vertices]
            widths.append(max(xs) - min(xs))
        total = sum(widths) + spacing_extra * (len(items) - 1)
        x = total / 2
        for bid, w in zip(items, widths):          # camera looks from +Y: image left = world +X
            cx = x - w / 2
            if bid == "player":
                box_obj(coll, "player", cx - 1.0, cx + 1.0, 0, 5.0, -0.5, 0.5, flat_noh("g_player", "C83A32"))
                text = "player\n5 studs"
            else:
                e = bpy.data.objects.new("i_" + bid, None)
                e.location = (cx, 0, 0)
                e.rotation_euler = (0, 0, RAD(yaw.get(bid, 0.0)))
                coll.objects.link(e)
                for ob in bpy.data.collections[bid].objects:
                    c = ob.copy()
                    c.parent = e
                    coll.objects.link(c)
                st = LAST_STATS.get(bid, {})
                text = "%s\n%d tris" % (PIECE[bid][1], st.get("tris", 0))
            ly = label_y if label_y is not None else label_size * 2.0 + 2.0
            lb = K.label(sc, text, cx, ly, elev, label_size, z=label_size * 2.7 + 0.2)
            lb.data.materials[0] = flat_noh("g_label", "1F2A3D")
            x -= w + spacing_extra
        cam = bpy.data.cameras.new("ocam")
        cam.type = "ORTHO"
        cam.ortho_scale = total * 1.04
        cam.clip_end = 20000
        co = bpy.data.objects.new("ocam", cam)
        e = RAD(elev)
        d = 4000.0
        zc = zc if zc is not None else total * 0.12
        co.location = (0, d * math.cos(e), zc + d * math.sin(e))
        co.rotation_euler = (RAD(90 - elev), 0.0, RAD(180))
        coll.objects.link(co)
        sc.camera = co
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def lineups(tag=""):
        p0 = lineup(os.path.join(EVID, "B08_lineup_trees%s.png" % tag),
                    ["wn_pine_l", "wn_pine_m", "wn_pine_s", "wn_tree_bare", "wn_bush", "wn_snowman", "wn_hedge",
                     "wn_fence"], 3.0, 14.0, (1600, 620), 0.9, zc=7.0, label_y=26.0)
        p1 = lineup(os.path.join(EVID, "B08_lineup_props%s.png" % tag),
                    ["wn_gate", "wn_pond", "wn_snow_pile", "wn_drift_7", "wn_drift_4", "wn_drift_2"],
                    5.0, 18.0, (1600, 620), 1.6, zc=9.0, yaw={"wn_gate": 90.0}, label_y=40.0)
        p2 = lineup(os.path.join(EVID, "B08_lineup_landforms%s.png" % tag),
                    ["wn_knoll_30", "wn_hill_60", "wn_hill_100", "wn_ridge_160", "wn_skyline"],
                    18.0, 14.0, (1600, 620), 5.0, zc=36.0, label_y=150.0)
        p3 = lineup(os.path.join(EVID, "B08_lineup_mountains%s.png" % tag),
                    ["wn_mtn_a", "wn_mtn_b", "wn_mtn_c"], 30.0, 8.0, (1600, 520), 13.0, zc=80.0, label_y=420.0)
        return [p0, p1, p2, p3]

    def save_blend():
        for sc in list(bpy.data.scenes):
            if sc.name.startswith("r_"):
                bpy.data.scenes.remove(sc)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    LAST_STATS = {}

    def main(mode):
        sc, info = build()
        st, ok, total = stats(info)
        LAST_STATS.update(st)
        result = {"ok": ok, "total": total, "stats": {b: {k: st[b][k] for k in ("tris", "sizeXYZ", "bottom", "ok")}
                                                     for b in st}, "extra": EXTRA}
        if mode == "stats":
            return result
        if mode == "lineup":
            result["renders"] = lineups()
            save_blend()
            return result
        if mode == "scene":
            result["scene"] = scene_renders()
            save_blend()
            return result
        assert ok, "a piece is over budget / sink / walkability"
        export(sc, info)
        convert()
        save_blend()
        result["renders"] = lineups()
        result["scene"] = scene_renders()
        save_blend()
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def convert():
    """OBJ -> .mesh v2.00 (36-byte vertices + UVs, every file self-checked with the kit's checks), manifest.json and
    the DRAFT Luau manifest docs/m11/drafts/WinterManifest.luau"""
    base = K._load_rbx_tool()
    build = json.load(open(os.path.join(EXPORT, BUILD_JSON), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    rbx = os.path.join(EXPORT, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh") and old.startswith("wn_"):
            os.remove(os.path.join(rbx, old))
    man = {"format": FORMAT, "theme": "winter", "generator": "%s + %s (read-only, re-pointed) (Blender %s)" % (
        build["generator"], build["kit"], build["blender"]),
        "axes": ("Roblox axes, studs: +Y up; origin = base centre at ground level (Y 0); bases are sunk up to %.1f; "
                 "front = -Z (Blender +Y); geometry is stored relative to the piece origin" % SINK_MAX),
        "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "textureThaw": MESH_PREFIX + THAW_FILE,
        "vertex_size": 36,
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                    for c in build["palette"]["colours"]],
        "order": [p[0] for p in PIECES], "pieces": {}}
    total, nfiles = 0, 0
    for bid, e in build["pieces"].items():
        objects, _, V_, T_, N_ = base.read_obj(os.path.join(EXPORT, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
        out = {"name": e["name"], "landscapeGroup": e["landscapeGroup"], "budget": e["budget"],
               "castShadow": e["castShadow"], "objects": {}}
        out.update(e["extra"])
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        for oname in sorted(by_name, key=lambda n: (K.GROUP_ORDER.index(e["objects"][n]["group"]), n)):
            faces = by_name[oname]
            meta = e["objects"][oname]
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None and int(T_[ti][0] * ncols) == pal[mat]["column"], (oname, mat)
            verts, tris = base.build_mesh(faces, {}, V_, T_, N_, color=False)
            path = os.path.join(rbx, oname + ".mesh")
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == len(tris), (oname, info)
            vol = K.signed_volume(path)
            assert vol > 0, (oname, "inward winding / negative volume", vol)
            uvs, rfaces = K.read_mesh_uvs(path)
            used = {int(uvs[i][0] * ncols) for f in rfaces for i in f}
            assert used == {pal[m]["column"] for _, m in faces}, (oname, used)
            lo, hi = info["bbox_min"], info["bbox_max"]
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
            tot += info["faces"]
            hx = pal[meta["colours"][0]]["hex"].lstrip("#")
            out["objects"][oname] = {"mesh": oname + ".mesh", "group": meta["group"], "tris": info["faces"],
                                     "verts": info["verts"], "bbox": [lo, hi], "size": info["size"],
                                     "emissive": meta["emissive"], "colours": meta["colours"],
                                     "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
            nfiles += 1
        assert tot <= e["budget"], (bid, "tris", tot, e["budget"])
        assert LO[1] >= -SINK_MAX - 1e-3, (bid, "sunk too deep", LO[1])
        assert len(out["objects"]) <= 2 and any(o["group"] == "Base" for o in out["objects"].values()), bid
        assert all(o["emissive"] for o in out["objects"].values() if o["group"] == "stage1_lights"), bid
        out.update({"tris": tot, "parts": len(out["objects"]), "bbox": [[round(v, 3) for v in LO],
                                                                        [round(v, 3) for v in HI]],
                    "size": [round(h - l, 3) for l, h in zip(LO, HI)]})
        man["pieces"][bid] = out
        total += tot
        print("  %-13s %-8s tris %4d/%4d parts %d size %s" % (bid, e["landscapeGroup"], tot, e["budget"],
                                                             out["parts"], out["size"]))
    assert total <= KIT_BUDGET, total
    man["totalTris"] = total
    with open(os.path.join(EXPORT, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(os.path.dirname(LUAU), exist_ok=True)
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_winter_v1.py from art/export/winter_v1/manifest.json. Do not "
                 "hand-edit. DRAFT (M11 B08): move to studio/WinterManifest.luau when approved.\n")
        fh.write("return [==[" + compact + "]==]\n")
    print("[winter] wrote %d .mesh files, total %d tris" % (nfiles, total))
    check()
    return man


def check():
    """re-read every .mesh in the manifest and re-assert counts, winding, UV columns, budgets, Luau in sync"""
    base = K._load_rbx_tool()
    man = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert man["format"] == FORMAT and list(man["pieces"]) == [p[0] for p in PIECES]
    n, total = 0, 0
    for bid, b in man["pieces"].items():
        tot = 0
        for oname, o in b["objects"].items():
            p = os.path.join(EXPORT, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (bid, oname)
            assert K.signed_volume(p) > 0, (bid, oname)
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
            tot += info["faces"]
            n += 1
        assert tot == b["tris"] <= b["budget"], (bid, tot)
        total += tot
    assert total == man["totalTris"] <= KIT_BUDGET
    for f in (PALETTE_FILE, THAW_FILE):
        assert os.path.exists(os.path.join(EXPORT, f)), f
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "WinterManifest.luau out of sync"
    print("[winter] check OK: %d meshes, %d tris, manifest + draft Luau in sync" % (n, total))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[winter] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
