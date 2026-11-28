"""Hatch a City - city wall kit `walls_v2`, tier 2 "Town Brick" (worker B75, M13 Part 3 Phase B). Report:
docs/m13/B75_wall_tiers_art.md. Started as a copy of art/blender/hac_walls_v1.py (B62, never edited); this file is ALSO
the shared wall-kit engine for art/blender/hac_walls_v3.py ("Royal Marble"), which imports it read-only and calls
configure() with its own colours and builders.

Same seven piece kinds, pivots, nominal boxes and envelope as walls_v1 (contract section 3, studs):

  bay_low   8 x 3   x 1   brick on a pale stone footing, pale coping, a clipped hedge + flower planter on top
                           (asymmetric, so the low front run reads from above and a run of bays does not tile evenly)
  bay_high  8 x 5   x 1   brick, footing, coping; ivy falls over one end of each face (a different end per face)
  post_low  2 x 3.6 x 2   brick pier on a stone base, cornice + pyramid cap
  post_high 2 x 5.6 x 2   the same, a stone belt at 2.4..2.7 (= the low run's coping line)
  gate_post 2 x 6.5 x 2   the same belt, flat stone cap at 6.5 (the arch sits on it)
  arch      12 x (6.5..9.5) x 2   brick legs, 7 pale stone voussoirs in two tones, pale keystone with a
                           brass plate, stone coping, stone finials over both gate posts (top 9.5); clear opening 8,
                           clear height >= 7.5
  lantern   brass carriage lantern (bronze roof, brass drop finial); glass = <id>_stage1_lights (lit_warm)

PIECE FRAME = walls_v1 exactly: origin = bottom centre of the INNER face line, Blender +Y = outward (Roblox local -Z
after export, LookVector outward). Posts' brick shafts are set in 0.1 from the stone base / cap, so each post kind's
lanternMount sits on the SHAFT face (local Z -1.9, not -2.0); the lantern then reaches 0.1 LESS far out than v1's.
Manifest piece keys are walls_v1's ("wl_<kind>": the slot the importer looks up); every FILE / object / mesh name is new
("w2_<kind>...", "w3_<kind>..."), never one walls_v1 uses.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_walls_v2.py -- <mode>
Modes: stats | renders | all (build, export OBJ/FBX, .mesh + manifest + draft Luau manifest, .blend, renders)
Plain Python 3:  python art/blender/hac_walls_v2.py --check   (also checks the envelope against walls_v1's manifest)
"""
import os, sys, json, math, random, zlib, struct

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed in configure(), never edited)

EVID = os.path.join(PROJ, "evidence", "2026-11-18", "m13p3b")
SCRATCH = os.path.join(PROJ, "B75_scratch")
COTTAGE_OBJ = os.path.join(PROJ, "art", "export", "cozy_cottage.obj")   # reference only, never exported
V1_EXPORT = os.path.join(PROJ, "art", "export", "walls_v1")
FORMAT = "hac-walls-v1/1"             # the schema studio/ImportWalls.luau asserts; unchanged on purpose
BASE_COLS = 39
assert K.PALETTE[38][0] == "lit_warm" and K.PALETTE[37][0] == "lit"
KIT_BASE = list(K.PALETTE[:BASE_COLS])

# kind, nominal size (Roblox X, Y top, Z thickness) or None, tri budget, castShadow
KINDS = [
    ("bay_low", (8.0, 3.0, 1.0), 240, True),
    ("bay_high", (8.0, 5.0, 1.0), 240, True),
    ("post_low", (2.0, 3.6, 2.0), 200, True),
    ("post_high", (2.0, 5.6, 2.0), 200, True),
    ("gate_post", (2.0, 6.5, 2.0), 240, True),
    ("arch", (12.0, 9.5, 2.0), 450, True),
    ("lantern", None, 100, False),
]
KIND = {k[0]: k for k in KINDS}
SET_BUDGET = sum(k[2] for k in KINDS)
POST_KINDS = ("post_low", "post_high", "gate_post")
MOUNT_Z = {"post_low": 2.75, "post_high": 4.75, "gate_post": 5.45}   # walls_v1's lantern wall-plate heights
LANTERN_BOX = (-0.41, 0.41, 0.0, 1.36, -1.53, 0.2)   # walls_v1 lantern bbox rel. its origin (Blender x, y out, z)
BAY_STRETCH = (0.85, 1.15)

CFG = {}


def configure(cfg):
    """point the shared kit and this engine at one wall set (called once, before anything else)"""
    CFG.clear()
    CFG.update(cfg)
    s = cfg["set"]
    CFG["export"] = os.path.join(PROJ, "art", "export", s)
    CFG["palette_file"] = "hac_%s_palette.png" % s
    CFG["prefix"] = "rbxasset://HAC/%s/" % s
    CFG["manifest"] = "%s_manifest.json" % s
    CFG["build_json"] = "%s_build.json" % s
    CFG["blend"] = os.path.join(HERE, "hac_%s.blend" % s)
    CFG["luau"] = os.path.join(SCRATCH, "WallsManifest_%s.luau" % s)
    K.PALETTE = KIT_BASE + list(cfg["colours"])
    K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
    K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
    assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
    K.PALETTE_FILE = CFG["palette_file"]
    K.PALETTE_PATH = os.path.join(CFG["export"], CFG["palette_file"])
    K.EXPORT_ROOT = CFG["export"]
    K.MESH_PREFIX = CFG["prefix"]
    assert abs(K.scale() - 1.0) < 1e-9


def bid(kind):
    return "%s_%s" % (CFG["short"], kind)


def key(kind):
    return "wl_" + kind          # walls_v1's manifest slot for this kind (studio/ImportWalls.luau IDS)


def b2r(p):
    """Blender (x, y, z) -> Roblox (x, z, -y)"""
    return [round(p[0], 4) + 0.0, round(p[2], 4) + 0.0, round(-p[1], 4) + 0.0]


def mount_bl(kind):
    return (0.0, CFG["mount_y"], MOUNT_Z[kind])


def extras():
    ex = {}
    L = CFG["light"]
    for kind, nom, budget, shadow in KINDS:
        e = {"kind": kind}
        if nom:
            e["nominal"] = list(nom)
        if kind in POST_KINDS:
            m = mount_bl(kind)
            e["lanternMount"] = {"position": b2r(m), "facing": "-Z",
                                 "note": "lantern origin on the post shaft's OUTER face; same rotation as the post"}
            e["lanternLight"] = b2r((m[0] + L[0], m[1] + L[1], m[2] + L[2]))
        if kind in ("bay_low", "bay_high"):
            e["stretchX"] = list(BAY_STRETCH)
        if kind == "arch":
            e["arch"] = {"clearWidth": 8.0, "clearHeightMin": 7.5, "gatePostOrigins": [[-5.0, 0, 0], [5.0, 0, 0]],
                         "footprint": [12.0, 2.0], "bottom": 6.5, "top": 9.5, "note": CFG["arch_note"]}
        if kind == "lantern":
            e["lightPoint"] = b2r(L)
        ex[kind] = e
    return ex


try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side: geometry helpers (used by v2 + v3)
if IN_BLENDER:
    V = Vector
    RAD = math.radians
    ZUP = V((0, 0, 1))

    def rng_for(name):
        return random.Random(zlib.crc32(name.encode()))

    def slab(b, x0, x1, y0, y1, z0, z1, mat, top=None):
        return b.prism(K.oct_pts((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, 0), z0, z1, mat, top=top)

    def pick(rng, prev, cols, wts):
        while True:
            c = rng.choices(cols, wts)[0]
            if c != prev or len(cols) == 1:
                return c

    def plate(b, pts, N, col):
        """one single-sided planar polygon facing N (kept: Builder.finish must not 'fix' an open plate)"""
        vs = [b.bm.verts.new(V(p)) for p in pts]
        f = b._face(vs, col)
        f.normal_update()
        if f.normal.dot(V(N)) < 0:
            f.normal_flip()
        f[b.keep] = 1
        return f

    def face_poly(b, O, U, N, uv, col, d=0.0):
        """polygon on a face frame: point = O + U*u + Z*v - N*d (d > 0 sinks INTO the wall, never past the face)"""
        O, U, N = V(O), V(U), V(N)
        return plate(b, [O + U * u + ZUP * v - N * d for u, v in uv], N, col)

    def face_rect(b, O, U, N, u0, u1, v0, v1, col, d=0.0):
        return face_poly(b, O, U, N, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], col, d)

    def bricks(b, rng, O, U, N, u0, u1, z0, z1, ch, L, cols, wts, gap=0.07, d0=0.0, bulge=0.02):
        """running-bond brick plates (half brick at alternate course ends); returns the plate count"""
        n = max(1, int(round((z1 - z0) / ch)))
        h, g, cnt = (z1 - z0) / n, gap / 2, 0
        for i in range(n):
            v0, v1 = z0 + i * h, z0 + (i + 1) * h
            cuts = [u0]
            u = u0 + L * (0.5 if i % 2 else 1.0) * rng.uniform(0.85, 1.1)
            while u < u1 - 0.3 * L:
                cuts.append(u)
                u += L * rng.uniform(0.9, 1.1)
            cuts.append(u1)
            prev = None
            for a, c in zip(cuts[:-1], cuts[1:]):
                prev = pick(rng, prev, cols, wts)
                face_rect(b, O, U, N, a + g, c - g, v0 + g, v1 - g, prev, d0 + rng.uniform(0, bulge))
                cnt += 1
        return cnt

    def coping(b, zc, h, side, top, x0=-4.0, x1=4.0, t=1.0, ch=0.18):
        prof = [(0.0, zc), (t, zc), (t, zc + h * 0.5), (t - ch, zc + h), (ch, zc + h), (0.0, zc + h * 0.5)]
        b.prism_x(prof, x0, x1, side, edge_mats=[side, side, top, top, top, side], cap=side)

    def band(b, A, B, col, axis):
        """open side wall between two rings (lists of points), normals pointing away from `axis` (x, y)"""
        n = len(A)
        for i in range(n):
            j = (i + 1) % n
            q = [A[i], A[j], B[j], B[i]]
            c = sum((V(p) for p in q), V((0, 0, 0))) / 4
            plate(b, q, (c.x - axis[0], c.y - axis[1], 0.0), col)

    def baluster(b, x, y, z0, z1, radii=(0.14, 0.27, 0.13), at=0.38, col="w3_marble"):
        """4-sided (diamond) vase baluster: two open bands, no caps (rail and plinth hide the ends)"""
        zs = (z0, z0 + (z1 - z0) * at, z1)
        rings = [[(x + r * math.cos(RAD(90 * k)), y + r * math.sin(RAD(90 * k)), z) for k in range(4)]
                 for r, z in zip(radii, zs)]
        band(b, rings[0], rings[1], col, (x, y))
        band(b, rings[1], rings[2], col, (x, y))

    def ivy(b, rng, O, U, N, uc, ztop, length, width, umin, umax, zmin, cols, n=7):
        """a hanging ivy cluster of pentagon leaves at the face plane (bricks sit deeper, so no z-fight)"""
        for k in range(n):
            t = k / (n - 1)
            s = rng.uniform(0.5, 0.72) * (1 - 0.35 * t)
            cz = ztop - s * 0.8 - t * length * rng.uniform(0.85, 1.0)
            cu = uc + rng.uniform(-width / 2, width / 2) * (1 - 0.5 * t)
            pts = [(cu - s, cz), (cu - s * 0.3, cz - s * 0.9), (cu + s * 0.8, cz - s * 0.5), (cu + s * 0.6, cz + s * 0.7),
                   (cu - s * 0.4, cz + s * 0.8)]
            pts = [(min(max(u, umin), umax), min(max(v, zmin), ztop)) for u, v in pts]
            face_poly(b, O, U, N, pts, cols[k % len(cols)], d=0.004 * (k % 3))

    # ============================================================== Town Brick builders
    B2 = ("w2_brick_a", "w2_brick_b", "w2_brick_c", "w2_brick_d")
    B2W = (5, 3, 3, 2)
    FOOT2 = 0.5

    def bay2(S, rng, H, zc, h, ch=0.5):
        b = S.add("Base")
        slab(b, -4.0, 4.0, 0.0, 1.0, 0.0, FOOT2, "w2_stone", top="w2_stone_top")
        slab(b, -4.0, 4.0, 0.08, 0.92, FOOT2, zc, "w2_mortar")
        coping(b, zc, h, "w2_stone", "w2_stone_top")
        faces = [((0, 0, 0), (1, 0, 0), (0, -1, 0)), ((0, 1.0, 0), (1, 0, 0), (0, 1, 0))]
        for O, U, N in faces:
            bricks(b, rng, O, U, N, -4.0, 4.0, FOOT2, zc, ch, 1.75, B2, B2W, d0=0.04)
        return b, faces

    def b2_bay_low(S, rng):
        """planter top: clipped hedge over 4.6 studs, a soil bed with three flower clumps over 1.8 (asymmetric)"""
        b, _ = bay2(S, rng, 3.0, 2.4, 0.3)
        b.cbox(-1.1, 0.5, 4.6, 0.64, 2.68, 3.0, "hedge", c=0.12, top="hedge")
        slab(b, 1.55, 3.45, 0.2, 0.8, 2.68, 2.76, "w2_soil")
        for x, col, r, hgt in ((1.95, "flower_pink", 0.36, 0.24), (2.55, "flower_yellow", 0.34, 0.22),
                               (3.12, "flower_lilac", 0.35, 0.23)):
            b.cone((x, 0.5, 2.76), r, hgt, col, sides=5, rot=18, under="leaf_dark")

    def b2_bay_high(S, rng):
        b, faces = bay2(S, rng, 5.0, 4.5, 0.5, ch=0.57)
        (Oi, Ui, Ni), (Oo, Uo, No) = faces
        ivy(b, rng, Oo, Uo, No, -2.4, 4.48, 3.0, 2.2, -3.95, 3.95, 0.55, ("w2_ivy", "w2_ivy_dark"), n=9)
        ivy(b, rng, Oi, Ui, Ni, 2.3, 4.48, 2.2, 1.8, -3.95, 3.95, 0.55, ("w2_ivy_dark", "w2_ivy"), n=7)

    def post2(S, rng, body, belts, cap):
        """brick shaft set in 0.1 from a stone base / belts / cornice (so the cornice reads as a cap inside the box)"""
        b = S.add("Base")
        I = 2.0 - CFG["mount_y"]                      # 0.1
        slab(b, -1, 1, 0, 2, 0.0, FOOT2, "w2_stone", top="w2_stone_top")
        slab(b, -1 + I + 0.04, 1 - I - 0.04, I + 0.04, 2 - I - 0.04, FOOT2, body, "w2_mortar")
        zones, z = [], FOOT2
        for z0, z1 in belts:
            slab(b, -1, 1, 0, 2, z0, z1, "w2_stone", top="w2_stone_top")
            zones.append((z, z0))
            z = z1
        zones.append((z, body))
        e = 1 - I
        faces = [((0, I, 0), (1, 0, 0), (0, -1, 0)), ((0, 2 - I, 0), (1, 0, 0), (0, 1, 0)),
                 ((-e, 1, 0), (0, 1, 0), (-1, 0, 0)), ((e, 1, 0), (0, 1, 0), (1, 0, 0))]
        for z0, z1 in zones:
            for O, U, N in faces:
                bricks(b, rng, O, U, N, -e, e, z0, z1, 0.5, 1.2, B2, B2W)
        kind, top = cap
        if kind == "flat":
            slab(b, -1, 1, 0, 2, body, body + 0.25, "w2_stone", top="w2_stone_top")
            slab(b, -0.92, 0.92, 0.08, 1.92, body + 0.25, top, "w2_stone_top", top="w2_stone_top")
        else:
            slab(b, -1, 1, 0, 2, body, body + 0.25, "w2_stone", top="w2_stone_top")
            b.cone((0, 1.0, body + 0.25), math.sqrt(2) * 0.85, top - body - 0.25, "w2_stone_top", sides=4, rot=45,
                   under="w2_stone")

    def b2_post_low(S, rng):
        post2(S, rng, 3.0, [], ("pyramid", 3.6))

    def b2_post_high(S, rng):
        post2(S, rng, 5.0, [(2.4, 2.7)], ("pyramid", 5.6))

    def b2_gate_post(S, rng):
        post2(S, rng, 5.8, [(2.4, 2.7)], ("flat", 6.5))

    def b2_arch(S, rng):
        """brick legs, 7 pale stone voussoirs in two tones, pale keystone (dropped 0.2) with a brass
        plate on both faces, inset stone coping, stone finials over both gate posts (top 9.5)"""
        b = S.add("Base")
        T, o, span = 2.0, 4.0, 6.0

        def under(t):
            return (-o + 2 * o * t, 7.5 + 1.0 * math.sin(math.pi * t))

        n = 7
        peak = math.sin(math.pi * (n // 2) / n)

        def ext(t, top=False):
            return (-span + 2 * span * t, 8.5 + 0.45 * math.sin(math.pi * t) / peak + (0.3 if top else 0.0))
        for s in (-1, 1):
            prof = [(-span, 6.5), (-o, 6.5), (-o, 7.5), (-span, ext(0)[1])]
            if s > 0:
                prof = [(-x, z) for x, z in reversed(prof)]
            b.prism_y(prof, 0.0, T, "w2_brick_a")
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            u0, u1, e0, e1 = under(t0), under(t1), ext(t0), ext(t1)
            y0, y1 = 0.0, T
            if i == n // 2:              # keystone set in 0.03 so its brass plate sits on the face plane
                col, y0, y1 = "w2_stone_top", 0.03, T - 0.03
                u0, u1 = (u0[0], u0[1] - 0.2), (u1[0], u1[1] - 0.2)
                for O, N in (((0, 0, 0), (0, -1, 0)), ((0, T, 0), (0, 1, 0))):
                    face_rect(b, O, (1, 0, 0), N, -0.22, 0.22, 8.35, 8.62, "w2_brass")
            else:
                col = "w2_stone" if i % 2 == 0 else "w2_stone_dark"
            b.prism_y([u0, u1, e1, e0], y0, y1, col)
            b.prism_y([e0, e1, ext(t1, True), ext(t0, True)], 0.2, T - 0.2, "w2_stone",
                      edge_mats=["w2_stone", "w2_stone", "w2_stone_top", "w2_stone"])
        for s in (-1, 1):                                  # finials over the gate posts
            slab(b, s * 5 - 0.45, s * 5 + 0.45, 0.55, 1.45, 8.9, 9.15, "w2_stone", top="w2_stone_top")
            b.cone((s * 5, 1.0, 9.15), 0.45 * math.sqrt(2) * 0.9, 0.35, "w2_stone_top", sides=4, rot=45,
                   under="w2_stone")

    def lantern_common(S, frame, roof, glass, drop=True):
        """walls_v1's lantern shape (plate, arm, brace, pyramid roof, roof + base plate, glass) in other colours,
        base plate raised 0.13 for a drop finial; stays inside walls_v1's lantern box"""
        b, lit = S.add("Base"), S.add("stage1_lights")
        cy = 0.95
        slab(b, -0.16, 0.16, 0.0, 0.08, -0.45, 0.2, frame)                      # wall plate
        slab(b, -0.06, 0.06, 0.08, cy + 0.06, -0.06, 0.06, frame)               # arm
        d = V((0, cy - 0.35, 0.3))
        b.box(V((0, 0.08, -0.38)) + d / 2, (0.08, d.length, 0.08), frame, d.normalized().to_track_quat("Y", "Z").to_matrix())
        b.cone((0, cy, -0.67), 0.58, 0.62, roof, sides=4, rot=45)               # roof (apex meets the arm)
        slab(b, -0.4, 0.4, cy - 0.4, cy + 0.4, -0.75, -0.67, frame)             # roof plate
        z0 = -1.4 if drop else -1.53
        slab(b, -0.4, 0.4, cy - 0.4, cy + 0.4, z0, z0 + 0.08, frame)            # base plate
        if drop:
            b.cone((0, cy, z0), 0.2, 0.13, frame, sides=4, rot=45, R=K.rot_xyz(x=180))
        slab(lit, -0.32, 0.32, cy - 0.32, cy + 0.32, z0 + 0.08, -0.75, glass)   # glass

    def b2_lantern(S, rng):
        lantern_common(S, "w2_brass", "w2_bronze", "lit_warm")


# ================================================================== Town Brick configuration
V2_COLOURS = [
    ("w2_brick_a", "A0503C", False),    # main red-brown brick
    ("w2_brick_b", "8A4332", False),    # darker
    ("w2_brick_c", "B5664A", False),    # lighter, warm
    ("w2_brick_d", "7B3B2E", False),    # deep
    ("w2_mortar", "BDAE99", False),     # pale mortar core (shows in the joints)
    ("w2_stone", "CDBFA6", False),      # pale stone footing / coping / caps (sides)
    ("w2_stone_top", "DDD2BC", False),  # pale stone tops (still far from the snow E6ECF3)
    ("w2_stone_dark", "B8A98E", False), # arch voussoirs, alternate with w2_stone
    ("w2_soil", "5B4130", False),       # planter bed
    ("w2_ivy", "4C7D38", False),
    ("w2_ivy_dark", "335C2A", False),
    ("w2_brass", "C99A3E", False),      # lantern frame, keystone plate
    ("w2_bronze", "6B4E2A", False),     # lantern roof
]


def v2_config():
    cfg = {"set": "walls_v2", "short": "w2", "tier": "town_brick", "tierName": "Town Brick",
           "generator": "art/blender/hac_walls_v2.py", "colours": V2_COLOURS, "glass": "lit_warm",
           "mount_y": 1.9, "light": (0.0, 0.95, -1.06), "evid": "B75_v2",
           "arch_note": ("origin at ground under the middle of the opening on the inner face line; legs sit on both "
                         "gate post caps (y 6.5); underside 7.5 at the posts, 8.3 at the keystone; finials over the "
                         "posts reach 9.5")}
    if IN_BLENDER:
        cfg["build"] = {"bay_low": b2_bay_low, "bay_high": b2_bay_high, "post_low": b2_post_low,
                        "post_high": b2_post_high, "gate_post": b2_gate_post, "arch": b2_arch,
                        "lantern": b2_lantern}
    return cfg


# ================================================================== Blender side: build, stats, export, renders
if IN_BLENDER:
    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        os.makedirs(CFG["export"], exist_ok=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_" + CFG["set"]
        info = {}
        for kind, nom, budget, shadow in KINDS:
            coll = bpy.data.collections.new(bid(kind))
            sc.collection.children.link(coll)
            S = K.Parts(bid(kind))
            CFG["build"][kind](S, rng_for(bid(kind)))
            objs = []
            for bld, meta in S.parts:
                ob = bld.finish(coll, mats)
                ob["hac_role"] = meta["role"]
                ob["hac_group"] = meta["group"]
                ob["hac_rest_loc"] = list(ob.location)
                objs.append((ob, meta))
            info[kind] = objs
        return sc, info

    def stats(info):
        bpy.context.view_layer.update()
        out, ok, total = {}, True, 0
        for kind, nom, budget, shadow in KINDS:
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            for ob, meta in info[kind]:
                t, lo, hi = K._ob_stats(ob)
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            size = [round(HI[0] - LO[0], 3), round(HI[2], 3), round(HI[1] - LO[1], 3)]
            good = T <= budget
            if nom:
                good = good and LO[2] >= -1e-6 and abs(LO[0] + nom[0] / 2) < 1e-4 and abs(HI[0] - nom[0] / 2) < 1e-4
                good = good and abs(HI[2] - nom[1]) < 1e-4 and abs(LO[1]) < 1e-4 and abs(HI[1] - nom[2]) < 1e-4
            else:          # the lantern: inside walls_v1's lantern box
                bx = LANTERN_BOX
                good = good and LO[0] >= bx[0] - 1e-3 and HI[0] <= bx[1] + 1e-3 and LO[1] >= bx[2] - 1e-3
                good = good and HI[1] <= bx[3] + 1e-3 and LO[2] >= bx[4] - 1e-3 and HI[2] <= bx[5] + 1e-3
            ok = ok and good
            total += T
            out[kind] = {"tris": T, "budget": budget, "sizeXYZ": size, "bottom": round(LO[2], 3),
                         "innerY": round(LO[1], 4), "ok": good}
            print("[walls %s] %-10s tris %4d/%4d size X %6.3f  Ytop %6.3f  Z %6.3f  bottom %5.2f inner %6.3f %s" % (
                CFG["short"], kind, T, budget, size[0], size[1], size[2], LO[2], LO[1], "OK" if good else "BAD"))
        print("[walls %s] set total tris %d / %d" % (CFG["short"], total, SET_BUDGET))
        return out, ok and total <= SET_BUDGET, total

    def export(sc, info):
        objdir, fbxdir = os.path.join(CFG["export"], "obj"), os.path.join(CFG["export"], "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build_info = {"format": "hac-walls-v1-build/1", "generator": CFG["generator"],
                      "kit": "art/blender/hac_suburban_kit.py", "kitVersion": K.KIT_VERSION,
                      "blender": bpy.app.version_string,
                      "palette": {"file": CFG["palette_file"], "size": [K.TEX, K.TEX], "columns": K.COLS,
                                  "column_px": K.COLW, "colours": K.palette_rows()},
                      "pieces": {}}
        for kind, nom, budget, shadow in KINDS:
            name = bid(kind)
            objs = [ob for ob, meta in info[kind]]
            for ob in sc.objects:
                ob.select_set(False, view_layer=vl)
            for ob in objs:
                ob.select_set(True, view_layer=vl)
            vl.objects.active = objs[0]
            bpy.ops.wm.obj_export(filepath=os.path.join(objdir, name + ".obj"), export_selected_objects=True,
                                  export_animation=False, apply_modifiers=True, export_uv=True, export_normals=True,
                                  export_colors=False, export_materials=True, export_triangulated_mesh=True,
                                  export_object_groups=False, export_material_groups=False, export_vertex_groups=False,
                                  export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0,
                                  path_mode="STRIP")
            bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, name + ".fbx"), use_selection=True,
                                     object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                     apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                     mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP", add_leaf_bones=False)
            e = {"kind": kind, "tier": CFG["tier"], "budget": budget, "castShadow": shadow,
                 "obj": "obj/%s.obj" % name, "fbx": "fbx/%s.fbx" % name, "objects": {}}
            for ob, meta in info[kind]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                if emissive:
                    assert len(cols) == 1, (ob.name, cols)
                e["objects"][ob.name] = {"role": meta["role"], "group": meta["group"], "emissive": emissive,
                                         "colours": cols}
            build_info["pieces"][name] = e
            for ob in objs:
                ob.select_set(False, view_layer=vl)
        with open(os.path.join(CFG["export"], CFG["build_json"]), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(build_info, fh, indent=1)
            fh.write("\n")
        return build_info

    # ============================================================== renders
    def lin(hexcol):
        return tuple(K._srgb_to_lin(v) for v in K.hex_rgb(hexcol))

    def flat(name, hexcol, emit=False):
        return K.flat_material(name, lin(hexcol), emit)

    SNOW = ("E6ECF3", "D3E6D8", "C8DFCD")

    def scene_for(name, res, night=False, samples=32):
        sc = K.new_render_scene(name, res, night=night)
        floor = [o for o in sc.collection.objects if o.name.startswith(name + "_floor")][0]
        floor.data.materials[0] = flat("g_snow_out", SNOW[0])
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        return sc

    def plot_floor(sc, n=8, cell=8.0):
        me = bpy.data.meshes.new("plot")
        verts, faces, mi = [], [], []
        h = n * cell / 2
        for i in range(n):
            for j in range(n):
                x0, y0 = -h + i * cell, -h + j * cell
                k = len(verts)
                g = 0.12
                verts += [(x0 + g, y0 + g, 0.0), (x0 + cell - g, y0 + g, 0.0), (x0 + cell - g, y0 + cell - g, 0.0),
                          (x0 + g, y0 + cell - g, 0.0)]
                faces.append((k, k + 1, k + 2, k + 3))
                mi.append((i + j) % 2)
        k = len(verts)
        verts += [(-h, -h, -0.01), (h, -h, -0.01), (h, h, -0.01), (-h, h, -0.01)]
        faces.append((k, k + 1, k + 2, k + 3))
        mi.append(2)
        me.from_pydata(verts, [], faces)
        for m in (flat("g_snow_a", SNOW[1]), flat("g_snow_b", SNOW[2]), flat("g_snow_line", "AFC7B6")):
            me.materials.append(m)
        for p, m in zip(me.polygons, mi):
            p.material_index = m
        ob = bpy.data.objects.new("plot", me)
        sc.collection.objects.link(ob)
        return ob

    def quad(sc, name, x0, x1, y0, y1, z, hexcol):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
        me.materials.append(flat("q_" + hexcol, hexcol))
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    def avatar(sc, x, y, z=0.0, rz=0.0, col="4F7FD8"):
        """a 5-stud blocky avatar stand-in, not exported"""
        emp = bpy.data.objects.new("avatar", None)
        emp.location = (x, y, z)
        emp.rotation_euler = (0, 0, RAD(rz))
        sc.collection.objects.link(emp)
        parts = [((-0.5, 0, 1.0), (0.9, 0.9, 2.0), "5A6578"), ((0.5, 0, 1.0), (0.9, 0.9, 2.0), "5A6578"),
                 ((0, 0, 3.0), (2.0, 1.0, 2.0), col), ((-1.5, 0, 3.0), (0.9, 0.9, 2.0), col),
                 ((1.5, 0, 3.0), (0.9, 0.9, 2.0), col), ((0, 0, 4.55), (1.1, 1.1, 1.1), "E9C29C")]
        for c, s, h in parts:
            me = bpy.data.meshes.new("av")
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(c, None, s))
            bm.to_mesh(me)
            bm.free()
            me.materials.append(flat("av_" + h, h))
            ob = bpy.data.objects.new("av", me)
            ob.parent = emp
            sc.collection.objects.link(ob)
        return emp

    def look_cam(sc, loc, target, vfov=None, lens=None, name="cam"):
        cam = bpy.data.cameras.new(name)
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

    def import_cottage():
        if "ref_cottage" in bpy.data.collections:
            return bpy.data.collections["ref_cottage"]
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=COTTAGE_OBJ, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new("ref_cottage")
        keep = [o for o in new if o.name == "cozy_cottage"]
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            if o not in keep:
                bpy.data.objects.remove(o, do_unlink=True)
        ob = keep[0]
        coll.objects.link(ob)
        ob.data.transform(ob.matrix_world)
        ob.matrix_world = Matrix.Identity(4)
        pts = [v.co for v in ob.data.vertices]
        reach = max(max(abs(p.x) for p in pts), max(abs(p.y) for p in pts))
        ob.data.transform(Matrix.Scale(min(3.85 / reach, 1.4), 4))
        ob["hac_group"] = "Base"
        ob["hac_rest_loc"] = [0.0, 0.0, 0.0]
        return coll

    def rot2(rz, x, y):
        a = RAD(rz)
        return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))

    def put(sc, coll, x, y, rz, sx=1.0, z=0.0, s=1.0):
        emp = K.place_copy(sc, coll, x, y, rz)
        emp.location.z = z
        emp.scale = (sx * s, s, s)
        return emp

    # a "kit descriptor" D: {"coll": {kind: collection name}, "mount_y": float, "light": (x, y, z), "name": str}
    def own_kit():
        return {"coll": {k: bid(k) for k, *_ in KINDS}, "mount_y": CFG["mount_y"], "light": CFG["light"],
                "name": "%s (%s)" % (CFG["tierName"], CFG["set"])}

    def put_post(sc, D, kind, x, y, rz, lights):
        put(sc, D["coll"][kind], x, y, rz)
        mx, my = rot2(rz, 0.0, D["mount_y"])
        put(sc, D["coll"]["lantern"], x + mx, y + my, rz, z=MOUNT_Z[kind])
        L = D["light"]
        lx, ly = rot2(rz, L[0], D["mount_y"] + L[1])
        lights.append((x + lx, y + ly, MOUNT_Z[kind] + L[2]))

    def run_items(length, bay_kind, post_kind, n_bays, every):
        n_posts = (n_bays - 1) // every
        bl = (length - n_posts * 2.0) / n_bays
        out, u = [], 0.0
        for i in range(n_bays):
            out.append((bay_kind, u + bl / 2, bl / 8.0))
            u += bl
            if (i + 1) % every == 0 and i + 1 < n_bays:
                out.append((post_kind, u + 1.0, 1.0))
                u += 2.0
        assert abs(u - length) < 1e-6
        return out

    def perimeter(sc, D, half=32.0):
        """walls_v1's ILLUSTRATIVE layout of the 8 x 8 plot (B60's Walls.luau decides the real one)"""
        lights, H = [], half
        for s in (-1, 1):
            put_post(sc, D, "gate_post", s * 5.0, H, 0, lights)
            for c in (10.0, 20.0, 28.0):
                put(sc, D["coll"]["bay_low"], s * c, H, 0)
            put_post(sc, D, "post_low", s * 15.0, H, 0, lights)
            put_post(sc, D, "post_high", s * (H + 1), H, 0, lights)
            put_post(sc, D, "post_high", s * (H + 1), -H, 180, lights)
        put(sc, D["coll"]["arch"], 0.0, H, 0)
        for kind, u, sx in run_items(2 * H, "bay_high", "post_high", 8, 2):
            for s in (-1, 1):
                rz = -90 if s > 0 else 90
                if kind in POST_KINDS:
                    put_post(sc, D, kind, s * H, H - u, rz, lights)
                else:
                    put(sc, D["coll"][kind], s * H, H - u, rz, sx)
            if kind in POST_KINDS:
                put_post(sc, D, kind, -H + u, -H, 180, lights)
            else:
                put(sc, D["coll"][kind], -H + u, -H, 180, sx)
        return lights

    def add_lights(sc, pts, energy=60.0):
        for i, p in enumerate(pts):
            L = bpy.data.lights.new("lan%d" % i, "POINT")
            L.energy = energy
            L.color = (1.0, 0.72, 0.38)
            L.shadow_soft_size = 0.3
            L.use_shadow = False
            ob = bpy.data.objects.new("lan%d" % i, L)
            ob.location = p
            sc.collection.objects.link(ob)

    PITCH, VFOV, RES_BUILD = 51.95, 70.0, (1688, 780)
    STREET = ((7.0, 60.0, 4.6), (0.0, 33.0, 4.4))
    GATE_CAM = ((7.5, 45.0, 3.4), (0.0, 32.6, 5.3))

    def build_cam(half=34.0, top=9.5, fill=0.86, res=RES_BUILD):
        """the Build view (pitch 51.95, vertical FOV 70, no yaw): closest camera holding the plot + wall (B62's)"""
        p = RAD(PITCH)
        f = V((0, -math.cos(p), -math.sin(p)))
        u = V((0, -math.sin(p), math.cos(p)))
        r = f.cross(u)
        ty = math.tan(RAD(VFOV) / 2)
        tx = ty * res[0] / res[1]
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
                res_ = ndc(V((0, mid, 0)) - f * d)
                if res_ is None:
                    break
                if (max(res_[0]) + min(res_[0])) / 2 > 0:
                    hi = mid
                else:
                    lo = mid
            res_ = ndc(V((0, (lo + hi) / 2, 0)) - f * d)
            if res_ and max(res_[0]) - min(res_[0]) <= 2 * fill and max(abs(x) for x in res_[1]) <= fill:
                T = V((0, (lo + hi) / 2, 0))
                return T - f * d, T
            d += 0.25
        raise RuntimeError("no camera distance")

    def plot_scene(name, res, D, night=False):
        sc = scene_for(name, res, night=night)
        plot_floor(sc)
        quad(sc, "path", -3.0, 3.0, 34.0, 60.0, 0.004, "B9AE9C")
        quad(sc, "walk", -60.0, 60.0, 44.0, 50.0, 0.003, "C3BCB2")
        import_cottage()
        for x, y in ((-20.0, 4.0), (12.0, -12.0), (-4.0, -20.0), (20.0, 12.0)):
            K.place_copy(sc, "ref_cottage", x, y, 0)
        return sc, perimeter(sc, D)

    def renders():
        os.makedirs(EVID, exist_ok=True)
        D, pre = own_kit(), os.path.join(EVID, CFG["evid"])
        out = [kit_sheet(pre + "_kit_sheet.png")]
        C, T = build_cam()
        for night in (False, True):
            tag = "night" if night else "day"
            sc, lights = plot_scene("r_plot_" + tag, RES_BUILD, D, night)
            if night:
                add_lights(sc, lights)
            avatar(sc, 0.0, 33.0, 0.0, 0)
            if not night:
                co = look_cam(sc, C, T, vfov=VFOV)
                out.append(K.do_render(sc, pre + "_buildcam_day.png"))
                co.data.angle_y = RAD(VFOV / 2.4)                          # same camera, 2.4x zoom on the gate side
                co.rotation_euler = (V((14.0, 26.0, 2.0)) - C).normalized().to_track_quat("-Z", "Y").to_euler()
                out.append(K.do_render(sc, pre + "_buildcam_day_zoom.png"))
            sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
            look_cam(sc, STREET[0], STREET[1], lens=24, name="street")
            out.append(K.do_render(sc, pre + "_street_%s.png" % tag))
            if not night:
                sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
                look_cam(sc, GATE_CAM[0], GATE_CAM[1], lens=24, name="gate")
                out.append(K.do_render(sc, pre + "_gate_closeup.png"))
            bpy.data.scenes.remove(sc)
        return out

    def kit_sheet(path):
        D = own_kit()
        sc = scene_for("r_kit", (2600, 1100))
        quad(sc, "kitfloor", -40, 40, -6, 18, 0.003, SNOW[1])
        entries = [("bay_low", 8.0), ("bay_high", 8.0), ("post_low", 2.0), ("post_high", 2.0),
                   ("gate_post", 2.0), ("gate", 12.0), ("lantern", 3.0)]
        gap = 3.6
        W = sum(w for _, w in entries) + gap * (len(entries) - 1)
        x = W / 2
        lights = []
        for kind, w in entries:
            cx = x - w / 2
            if kind == "gate":
                put_post(sc, D, "gate_post", cx - 5.0, 0.0, 0, lights)
                put_post(sc, D, "gate_post", cx + 5.0, 0.0, 0, lights)
                put(sc, D["coll"]["arch"], cx, 0.0, 0)
                text = "arch on 2 gate_posts\nfootprint 12 x 2, top 9.5\nopening 8, clear >= 7.5\n%d tris" % (
                    LAST_STATS["arch"]["tris"])
            elif kind == "lantern":
                put(sc, D["coll"]["lantern"], cx, -1.0, 0, z=5.6, s=3.0)
                text = "lantern (shown x3)\nglass = stage1_lights\n%d tris" % LAST_STATS[kind]["tris"]
            else:
                if kind in POST_KINDS:
                    put_post(sc, D, kind, cx, 0.0, 0, lights)
                else:
                    put(sc, D["coll"][kind], cx, 0.0, 0)
                nm = KIND[kind][1]
                text = "%s\n%g x %g x %g\n%d tris" % (kind, nm[0], nm[1], nm[2], LAST_STATS[kind]["tris"])
            K.label(sc, text, cx, 14.0, 20, 0.7, z=3.6)
            x -= w + gap
        K.label(sc, "%s  (%s)" % (CFG["tierName"], CFG["set"]), 0.0, 14.0, 20, 1.1, z=13.4)
        K.ortho_camera(sc, 0.0, 2.0, 20, W + 6.0)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    # ============================================================== the three-tier sheet (exports only, read-only)
    def import_tier(setdir, manifest_name):
        """a set's exported OBJs (read-only) as collections t_<set>_<kind>, flat palette materials; -> descriptor"""
        exp = os.path.join(PROJ, "art", "export", setdir)
        man = json.load(open(os.path.join(exp, manifest_name), encoding="utf-8"))
        hexes = {c["name"]: (c["hex"].lstrip("#"), c["emissive"]) for c in man["palette"]}
        objdir = os.path.join(exp, "obj")
        D = {"coll": {}, "name": "%s (%s)" % (man["tierName"], setdir)}
        for pkey, p in man["pieces"].items():
            stem = sorted(p["objects"])[0].rsplit("_", 1)[0]      # <id>_Base -> <id>.obj
            cname = "t_%s_%s" % (setdir, p["kind"])
            if cname not in bpy.data.collections:
                before = set(bpy.data.objects)
                bpy.ops.wm.obj_import(filepath=os.path.join(objdir, stem + ".obj"), forward_axis="NEGATIVE_Z",
                                      up_axis="Y")
                coll = bpy.data.collections.new(cname)
                for o in sorted((o for o in bpy.data.objects if o not in before), key=lambda o: o.name):
                    for c in list(o.users_collection):
                        c.objects.unlink(o)
                    coll.objects.link(o)
                    o.data.transform(o.matrix_world)          # the importer's axis turn lives on the object
                    o.matrix_world = Matrix.Identity(4)
                    o["hac_group"] = "Base"
                    o["hac_rest_loc"] = [0.0, 0.0, 0.0]
                    for i, m in enumerate(o.data.materials):
                        nm = m.name.split(".")[0]
                        hx, em = hexes[nm]
                        o.data.materials[i] = flat("t_%s_%s" % (setdir, nm), hx, em)
            D["coll"][p["kind"]] = cname
            if "lanternMount" in p:
                D["mount_y"] = -p["lanternMount"]["position"][2]
            if "lightPoint" in p:
                lp = p["lightPoint"]
                D["light"] = (lp[0], -lp[2], lp[1])
        return D

    def caption(sc, co, text, res):
        """dark text in the top-left corner of the frame, parented to the camera"""
        cam, d = co.data, 4.0
        aspect = res[0] / res[1]
        if cam.sensor_fit == "VERTICAL":
            hh = math.tan(cam.angle_y / 2) * d
            hw = hh * aspect
        else:
            hw = math.tan(cam.angle_x / 2) * d
            hh = hw / aspect
        cu = bpy.data.curves.new("cap", "FONT")
        cu.body = text
        cu.align_x, cu.align_y = "LEFT", "TOP"
        cu.size = hh * 0.085
        ob = bpy.data.objects.new("cap", cu)
        ob.data.materials.append(K.flat_material("hac_caption", (0.04, 0.05, 0.09), emit=True))
        ob.visible_shadow = False
        ob.parent = co
        ob.location = (-hw * 0.965, hh * 0.93, -d)
        sc.collection.objects.link(ob)
        return ob

    def compose(paths, cols, out, gutter=16, bg=(0.93, 0.94, 0.96)):
        import numpy as np
        imgs = []
        for p in paths:
            im = bpy.data.images.load(p, check_existing=False)
            w, h = im.size
            a = np.empty(w * h * 4, dtype=np.float32)
            im.pixels.foreach_get(a)
            imgs.append(a.reshape(h, w, 4))
            bpy.data.images.remove(im)
        h, w = imgs[0].shape[:2]
        rows = (len(imgs) + cols - 1) // cols
        W, H = cols * w + (cols + 1) * gutter, rows * h + (rows + 1) * gutter
        sheet = np.empty((H, W, 4), dtype=np.float32)
        sheet[:, :] = (*bg, 1.0)
        for i, a in enumerate(imgs):
            r, c = divmod(i, cols)
            y0 = H - (r + 1) * (h + gutter)                    # Blender pixel rows run bottom-up
            x0 = gutter + c * (w + gutter)
            sheet[y0:y0 + h, x0:x0 + w] = a
        im = bpy.data.images.new("sheet", W, H, alpha=False)
        im.pixels.foreach_set(sheet.ravel())
        im.filepath_raw = out
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        return out

    def render_tiers(sets, out, tmpdir, res=(1200, 760)):
        """tiers side by side (columns), street view (row 1) and Build camera (row 2), same cameras and light"""
        os.makedirs(tmpdir, exist_ok=True)
        kits = [import_tier(s, m) for s, m in sets]
        rows = {"street": [], "build": []}
        C, T = build_cam(res=res)
        for i, D in enumerate(kits):
            sc, _ = plot_scene("r_tier%d" % i, res, D)
            avatar(sc, 0.0, 33.0, 0.0, 0)
            co = look_cam(sc, STREET[0], STREET[1], lens=24, name="street")
            cap = caption(sc, co, "Tier %d  %s  - street" % (i + 1, D["name"]), res)
            rows["street"].append(K.do_render(sc, os.path.join(tmpdir, "tier%d_street.png" % (i + 1))))
            bpy.data.objects.remove(cap, do_unlink=True)
            co = look_cam(sc, C, T, vfov=VFOV, name="build")
            caption(sc, co, "Tier %d  %s  - Build camera" % (i + 1, D["name"]), res)
            rows["build"].append(K.do_render(sc, os.path.join(tmpdir, "tier%d_build.png" % (i + 1))))
            bpy.data.scenes.remove(sc)
        return compose(rows["street"] + rows["build"], len(kits), out)

    def save_blend():
        for sc in list(bpy.data.scenes):
            if sc.name.startswith("r_"):
                bpy.data.scenes.remove(sc)
        bpy.ops.wm.save_as_mainfile(filepath=CFG["blend"])

    LAST_STATS = {}

    def main(mode):
        sc, info = build()
        st, ok, total = stats(info)
        LAST_STATS.clear()
        LAST_STATS.update(st)
        result = {"ok": ok, "total": total, "stats": st}
        if mode == "stats":
            return result
        assert ok, "a piece is over budget / off its nominal box / outside walls_v1's lantern box"
        if mode == "all":
            export(sc, info)
            convert()
        save_blend()
        result["renders"] = renders()
        save_blend()
        return result


# ================================================================== converter + manifest + checks (Blender AND plain Python)
def mesh_tris(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P = [struct.unpack_from("<3f", data, 25 + vsize * i) for i in range(nv)]
    off = 25 + vsize * nv
    return [tuple(P[x] for x in struct.unpack_from("<3I", data, off + 12 * i)) for i in range(nf)]


def arch_clear_low(tris, half_w=4.0, eps=1e-3):
    """lowest point of the arch inside the opening (|x| < half_w), sampled over every triangle"""
    low = 1e9
    for a, b, c in tris:
        for i in range(11):
            for j in range(11 - i):
                u, v = i / 10, j / 10
                w = 1 - u - v
                x = a[0] * u + b[0] * v + c[0] * w
                if abs(x) < half_w - eps:
                    low = min(low, a[1] * u + b[1] * v + c[1] * w)
    return low


def convert():
    base = K._load_rbx_tool()
    exp = CFG["export"]
    build = json.load(open(os.path.join(exp, CFG["build_json"]), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    rbx = os.path.join(exp, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh") and old.startswith(CFG["short"] + "_"):
            os.remove(os.path.join(rbx, old))
    ex = extras()
    man = {"format": FORMAT, "theme": "walls", "set": CFG["set"], "tier": CFG["tier"], "tierName": CFG["tierName"],
           "generator": "%s + %s (read-only, re-pointed) (Blender %s)" % (build["generator"], build["kit"],
                                                                         build["blender"]),
           "axes": ("Roblox axes, studs: X along the run, +Y up; origin = bottom centre of the INNER face line "
                    "(ground, local Z 0); thickness on local -Z, so the piece's LookVector (-Z) points OUTWARD from the "
                    "plot; geometry is stored relative to the origin (1 x 1 x 1 holder parts at the origin). The arch's "
                    "origin is at ground under the middle of the opening; a lantern's origin is its wall plate. Piece "
                    "keys are walls_v1's (wl_<kind>); mesh files are this set's own."),
           "mesh_id_prefix": CFG["prefix"], "texture": CFG["prefix"] + CFG["palette_file"], "vertex_size": 36,
           "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                       for c in build["palette"]["colours"]],
           "order": [key(k[0]) for k in KINDS], "pieces": {}}
    total = 0
    for kind, nom, budget, shadow in KINDS:
        e = build["pieces"][bid(kind)]
        objects, _, V_, T_, N_ = base.read_obj(os.path.join(exp, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (kind, set(by_name) ^ set(e["objects"]))
        out = {"kind": kind, "tier": e["tier"], "budget": e["budget"], "castShadow": e["castShadow"], "objects": {}}
        out.update(ex[kind])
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
            assert K.signed_volume(path) > 0, (oname, "inward winding / negative volume")
            uvs, rfaces = K.read_mesh_uvs(path)
            assert {int(uvs[i][0] * ncols) for f in rfaces for i in f} == {pal[m]["column"] for _, m in faces}, oname
            lo, hi = info["bbox_min"], info["bbox_max"]
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
            tot += info["faces"]
            hx = pal[meta["colours"][0]]["hex"].lstrip("#")
            out["objects"][oname] = {"mesh": oname + ".mesh", "group": meta["group"], "tris": info["faces"],
                                     "verts": info["verts"], "bbox": [lo, hi], "size": info["size"],
                                     "pivot": [0, 0, 0], "emissive": meta["emissive"], "colours": meta["colours"],
                                     "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
        assert tot <= e["budget"], (kind, tot)
        out.update({"tris": tot, "parts": len(out["objects"]),
                    "bbox": [[round(v, 3) for v in LO], [round(v, 3) for v in HI]],
                    "size": [round(h - l, 3) for l, h in zip(LO, HI)]})
        man["pieces"][key(kind)] = out
        total += tot
        print("  %-10s tris %4d/%4d size %s bbox %s" % (kind, tot, e["budget"], out["size"], out["bbox"]))
    man["totalTris"] = total
    with open(os.path.join(exp, CFG["manifest"]), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    os.makedirs(SCRATCH, exist_ok=True)
    with open(CFG["luau"], "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by %s from art/export/%s/%s. Do not hand-edit. DRAFT (M13P3 B75): the code worker "
                 "merges it (tier '%s').\n" % (CFG["generator"], CFG["set"], CFG["manifest"], CFG["tier"]))
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return man


def check():
    """mesh files == manifest == draft Luau; and the ENVELOPE against walls_v1's manifest (read-only)"""
    base = K._load_rbx_tool()
    exp = CFG["export"]
    man = json.load(open(os.path.join(exp, CFG["manifest"]), encoding="utf-8"))
    v1 = json.load(open(os.path.join(V1_EXPORT, "manifest.json"), encoding="utf-8"))
    assert man["format"] == FORMAT and list(man["pieces"]) == [key(k[0]) for k in KINDS] == v1["order"]
    n, total, rows = 0, 0, []
    for pk, b in man["pieces"].items():
        tot = 0
        for oname, o in b["objects"].items():
            assert oname.startswith(CFG["short"] + "_"), oname          # never a walls_v1 file name
            p = os.path.join(exp, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (pk, oname)
            assert K.signed_volume(p) > 0, (pk, oname)
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
            tot += info["faces"]
            n += 1
        assert tot == b["tris"] <= b["budget"], (pk, tot)
        total += tot
        w = v1["pieces"][pk]
        lo, hi, wlo, whi = b["bbox"][0], b["bbox"][1], w["bbox"][0], w["bbox"][1]
        if "lanternMount" in b:     # absolute reach of the lantern = mount + lantern box: never past v1's
            mz, wmz = b["lanternMount"]["position"], w["lanternMount"]["position"]
            assert mz[1] == wmz[1] and mz[2] >= wmz[2] - 1e-6, (pk, "lantern mount", mz, wmz)
        # sideways (X) and outward (-Z) never past walls_v1; inward never past the inner face; heights within 0.5
        assert lo[0] >= wlo[0] - 2e-3 and hi[0] <= whi[0] + 2e-3, (pk, "sideways", lo, hi)
        assert lo[2] >= wlo[2] - 2e-3 and hi[2] <= max(whi[2], 0.0) + 2e-3, (pk, "outward / inward", lo, hi)
        assert abs(hi[1] - whi[1]) <= 0.5 + 1e-6 and lo[1] >= wlo[1] - 0.5 - 1e-6, (pk, "height", hi[1], whi[1])
        clear = ""
        if b["kind"] == "arch":
            assert hi[1] <= 9.5 + 2e-3, (pk, "arch top")
            tris = [t for o in b["objects"].values() for t in mesh_tris(os.path.join(exp, "rbxmesh", o["mesh"]))]
            low = arch_clear_low(tris)
            assert low >= 7.5 - 2e-3, (pk, "clear walking height", low)
            assert lo[1] >= 6.5 - 2e-3, (pk, "arch below the gate post tops")
            clear = " clear %.2f" % low
        rows.append("  %-10s %4d tris  size %s  (walls_v1 %d tris, %s)%s" % (b["kind"], tot, b["size"], w["tris"],
                                                                            w["size"], clear))
    assert total == man["totalTris"] <= SET_BUDGET
    assert os.path.exists(os.path.join(exp, CFG["palette_file"]))
    luau = open(CFG["luau"], encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "draft Luau manifest out of sync"
    print("\n".join(rows))
    print("[walls %s] check OK: %d meshes, %d tris, envelope within walls_v1, manifest + draft Luau in sync" % (
        CFG["short"], n, total))
    return n


def cli(cfg_fn):
    configure(cfg_fn())
    if IN_BLENDER:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        res = main(argv[0] if argv else "stats")
        print("[walls] RESULT", json.dumps({k: v for k, v in res.items() if k != "stats"}, default=str))
    elif "--check" in sys.argv:
        check()
    elif "--convert" in sys.argv:
        convert()
    else:
        print(__doc__)


if __name__ == "__main__":
    cli(v2_config)
