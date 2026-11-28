"""Hatch a City - M14 Part 2 wall art pass (worker A1): the three wall tiers rebuilt so each reads from across the street.

  tier 1  walls_m14_t1  "Cottage Stone"  low garden wall: fieldstone in three warm greys, chunky uneven cap stones with a
                                         snow chamfer, short square posts, small iron lanterns (the lowest, friendliest)
  tier 2  walls_m14_t2  "Town Brick"     red-brown brick on a pale stone base and coping, square iron pickets with points
                                         between taller piers with pyramid caps, a snow-roofed lych arch
  tier 3  walls_m14_t3  "Royal Marble"   warm marble over a dark slate base course with gold bands, balustrade, tall piers
                                         with gold spires and pennants, the tallest arch with a shield, crown and pennants

Report: docs/m14/A1_wall_art.md. The pipeline (build, export OBJ/FBX, .mesh conversion, manifest) is the B75 engine
art/blender/hac_walls_v2.py, imported READ-ONLY and re-pointed at run time (module globals only, the file is never
edited); this file adds the M14 builders, per-tier budgets (= the same tier's M13 kit, per kind) and its own checks.
The M13 scripts and exports (hac_walls_v1..3, art/export/walls_v1..3) are never written.

Unchanged contract (studio/ImportWalls.luau, src/shared/Walls.luau): the 7 kinds, the piece frame (origin = bottom
centre of the INNER face line, Blender +Y = outward = Roblox local -Z), the nominal boxes in X (run) and thickness, the
manifest format and piece keys (wl_<kind>), manifest `tier` = the M13 Walls.TIERS set names (cottage_stone, town_brick,
royal_marble), so WallView and Walls.layout need no change. HEIGHTS are the art pass: the geometry may sit below the
nominal top (tier 1) or rise above it (posts of tiers 2 and 3, every arch); the invisible Root keeps the nominal box.

Lanterns: every post has a recessed shaft whose outer face is at Blender y = SHAFT_OUT (1.42); the lantern (depth <= 0.53)
hangs on that face, so the lantern never reaches past the post's outer face (y 2.0 = Roblox local z -2): 0 studs into
the land-purchase prompt zone (LandView: the next strip inset CELL / 4 = 2 studs).

Run HEADLESS only (Blender 5.2):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_walls_m14.py -- <1|2|3> <stats|all>
  python art/blender/hac_walls_m14.py --check [1|2|3]      (plain Python: meshes == manifest, budgets, envelope)
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_walls_v2 as E              # noqa: E402  (B75 wall engine, read-only; re-pointed below)
K = E.K

PROJ = E.PROJ
SCRATCH = os.path.join(PROJ, "A1_scratch")
EVID = os.path.join(SCRATCH, "renders")
E.SCRATCH = SCRATCH                   # draft Luau manifests + renders go to the A1 scratch folder, never B75's
E.EVID = EVID

SHAFT_OUT = 1.42                      # recessed shaft face (Blender y) where every lantern hangs
LANTERN_DEPTH = 0.56                  # lantern's reach from its wall plate (Blender +y)
LIGHT = (0.0, 0.30, -0.35)            # glass centre relative to the wall plate (Blender)
OLD = {1: ("walls_v1", "manifest.json"), 2: ("walls_v2", "walls_v2_manifest.json"),
       3: ("walls_v3", "walls_v3_manifest.json")}
NOMINAL = {"bay_low": (8.0, 3.0, 1.0), "bay_high": (8.0, 5.0, 1.0), "post_low": (2.0, 3.6, 2.0),
           "post_high": (2.0, 5.6, 2.0), "gate_post": (2.0, 6.5, 2.0), "arch": (12.0, 9.5, 2.0), "lantern": None}
ORDER = ["bay_low", "bay_high", "post_low", "post_high", "gate_post", "arch", "lantern"]
# REV: a revision letter in every mesh and palette FILE name. Studio caches rbxasset:// content per session, so a
# rebuilt kit needs new file names to show in an open Studio; the set folder (walls_m14_tN) and tier names stay.
REV = "e"
MAX_TOP = 9.5                         # nothing but the arch above this (pennants / finials included, they stay <= 9.5)

SNOW = [("snow", "F4F7FB", False), ("snow_side", "DCE6F0", False)]
T1_COLOURS = SNOW + [
    ("t1_stone_a", "C9A57B", False),   # warm grey-brown fieldstone (the blue sky light greys it)
    ("t1_stone_b", "A6845F", False),   # darker warm grey
    ("t1_stone_c", "DEC49C", False),   # pale warm grey
    ("t1_core", "63493A", False),      # mortar / core between the stones
    ("t1_cap", "93775A", False),       # cap stones
    ("t1_iron", "33353C", False),      # lantern iron
    ("t1_roof", "4E3E31", False),      # lantern roof (dark bronze)
]
T2_COLOURS = SNOW + [
    ("t2_brick", "A9533C", False),     # red-brown brick
    ("t2_brick_dark", "8C4232", False),
    ("t2_brick_light", "BE6B4C", False),
    ("t2_mortar", "CDBFA8", False),
    ("t2_stone", "D6C9B0", False),     # pale stone base / coping / caps
    ("t2_stone_top", "E2D7C2", False),
    ("t2_iron", "2B2E35", False),      # railing
    ("t2_slate", "4A5466", False),     # arch roof
    ("t2_brass", "C99A3E", False),
]
T3_COLOURS = SNOW + [
    ("t3_marble", "EBCFA2", False),    # warm marble (warmer and darker than the snow F4F7FB)
    ("t3_marble_shade", "D5B484", False),
    ("t3_marble_top", "F2DCB4", False),
    ("t3_slate", "2F3D5C", False),     # the DARK base course and trim
    ("t3_slate_dark", "212B42", False),
    ("t3_gold", "DAAB37", False),
    ("t3_gold_dark", "A87E21", False),
    ("t3_blue", "2545A0", False),      # banners, pennants
]

TIERS = {
    1: {"set": "walls_m14_t1", "short": "m14t1" + REV, "tier": "cottage_stone", "tierName": "Cottage Stone",
        "colours": T1_COLOURS, "glass": "lit_warm",
        "mount": {"post_low": 2.15, "post_high": 3.2, "gate_post": 5.55}, "arch_top": 8.92},
    2: {"set": "walls_m14_t2", "short": "m14t2" + REV, "tier": "town_brick", "tierName": "Town Brick",
        "colours": T2_COLOURS, "glass": "lit_warm",
        "mount": {"post_low": 2.9, "post_high": 4.7, "gate_post": 5.45}, "arch_top": 10.72},
    3: {"set": "walls_m14_t3", "short": "m14t3" + REV, "tier": "royal_marble", "tierName": "Royal Marble",
        "colours": T3_COLOURS, "glass": "lit",
        "mount": {"post_low": 4.05, "post_high": 5.6, "gate_post": 5.45}, "arch_top": 12.0},
}


def old_manifest(n):
    d, f = OLD[n]
    return json.load(open(os.path.join(PROJ, "art", "export", d, f), encoding="utf-8"))


def kinds_for(n):
    """(kind, nominal, tri budget = the same tier's M13 tris for that kind, castShadow)"""
    old = old_manifest(n)
    by_kind = {p["kind"]: p for p in old["pieces"].values()}
    return [(k, NOMINAL[k], by_kind[k]["tris"], k != "lantern") for k in ORDER]


def extras():
    """manifest extras: lanternMount per post kind on the recessed shaft face, light point, arch heights"""
    ex = {}
    L = E.CFG["light"]
    for kind, nom, budget, shadow in E.KINDS:
        e = {"kind": kind}
        if nom:
            e["nominal"] = list(nom)
        if kind in E.POST_KINDS:
            m = (0.0, SHAFT_OUT, E.MOUNT_Z[kind])
            e["lanternMount"] = {"position": E.b2r(m), "facing": "-Z",
                                 "note": "lantern origin on the post's recessed shaft face (local z -%.2f); the "
                                         "lantern ends at local z -%.2f, inside the post's 2 x 2 footprint"
                                         % (SHAFT_OUT, SHAFT_OUT + LANTERN_DEPTH)}
            e["lanternLight"] = E.b2r((m[0] + L[0], m[1] + L[1], m[2] + L[2]))
        if kind in ("bay_low", "bay_high"):
            e["stretchX"] = list(E.BAY_STRETCH)
        if kind == "arch":
            e["arch"] = {"clearWidth": 8.0, "clearHeightMin": 7.5, "gatePostOrigins": [[-5.0, 0, 0], [5.0, 0, 0]],
                         "footprint": [12.0, 2.0], "bottom": 6.5, "top": E.CFG["arch_top"], "note": E.CFG["arch_note"]}
        if kind == "lantern":
            e["lightPoint"] = E.b2r(L)
        ex[kind] = e
    return ex


def configure(n):
    t = TIERS[n]
    E.KINDS = kinds_for(n)
    E.KIND = {k[0]: k for k in E.KINDS}
    E.SET_BUDGET = sum(k[2] for k in E.KINDS)
    E.MOUNT_Z = dict(t["mount"])
    E.extras = extras
    E.check = check
    if E.IN_BLENDER:
        E.stats = stats
    cfg = {"set": t["set"], "short": t["short"], "tier": t["tier"], "tierName": t["tierName"],
           "generator": "art/blender/hac_walls_m14.py", "colours": t["colours"], "glass": t["glass"],
           "mount_y": SHAFT_OUT, "light": LIGHT, "evid": "A1_%s" % t["set"], "arch_top": t["arch_top"],
           "arch_note": ("origin at ground under the middle of the opening on the inner face line; legs sit on both "
                         "gate post caps (y 6.5); clear walking height >= 7.5 over the 8-wide opening; top %.2f"
                         % t["arch_top"])}
    if E.IN_BLENDER:
        cfg["build"] = BUILD[n]
    E.configure(cfg)
    pf = "hac_%s%s_palette.png" % (t["set"], REV)
    E.CFG["palette_file"] = K.PALETTE_FILE = pf
    K.PALETTE_PATH = os.path.join(E.CFG["export"], pf)
    return cfg


def clean_export():
    """remove the previous build's files (older REV names) from this set's export folder before an `all` build"""
    exp = E.CFG["export"]
    for sub in ("rbxmesh", "obj", "fbx"):
        d = os.path.join(exp, sub)
        for f in (os.listdir(d) if os.path.isdir(d) else []):
            os.remove(os.path.join(d, f))
    for f in (os.listdir(exp) if os.path.isdir(exp) else []):
        if f.endswith("_palette.png"):
            os.remove(os.path.join(exp, f))


# ======================================================================================== builders (Blender only)
if E.IN_BLENDER:
    from mathutils import Vector as V
    slab, face_poly, face_rect, plate = E.slab, E.face_poly, E.face_rect, E.plate

    def inner(y):
        return ((0, y, 0), (1, 0, 0), (0, -1, 0))

    def outer(y):
        return ((0, y, 0), (1, 0, 0), (0, 1, 0))

    def side(sx, x=1.0):
        return ((sx * x, 0, 0), (0, 1, 0), (sx, 0, 0))

    def hexstone(b, F, cu, cv, w, h, col, rng, jit=0.08):
        """a rounded fieldstone: 6-point plate (4 tris) on face frame F"""
        O, U, N = F
        ju = lambda: rng.uniform(-1, 1) * max(jit, w * 0.07)
        jv = lambda: rng.uniform(-1, 1) * max(jit * 0.5, h * 0.08)
        a, c = rng.uniform(0.2, 0.36), rng.uniform(0.2, 0.36)     # uneven shoulders: no two stones alike
        pts = [(cu - w / 2 + ju() * 0.5, cv + jv()), (cu - w * a + ju(), cv - h / 2 + abs(jv())),
               (cu + w * c + ju(), cv - h / 2 + abs(jv())), (cu + w / 2 + ju() * 0.5, cv + jv()),
               (cu + w * a + ju(), cv + h / 2 - abs(jv())), (cu - w * c + ju(), cv + h / 2 - abs(jv()))]
        return face_poly(b, O, U, N, pts, col)

    def snowcap_x(b, x0, x1, y0, y1, z0, z1, col, chamfer=0.14, snowh=0.14):
        """a cap extruded along X: sides `col`, a snow chamfer + snow top (the white snow line seen from the street)"""
        prof = [(y0, z0), (y1, z0), (y1, z1), (y1 - chamfer, z1 + snowh), (y0 + chamfer, z1 + snowh), (y0, z1)]
        b.prism_x(prof, x0, x1, col, edge_mats=[col, col, "snow", "snow", "snow", col], cap=col)

    def snow_slab(b, x0, x1, y0, y1, z0, z1):
        slab(b, x0, x1, y0, y1, z0, z1, "snow_side", top="snow")

    def lantern(S, frame, roof, glass, extra=False):
        """compact wall lantern, depth <= LANTERN_DEPTH: wall plate, lit box with two front bars, pyramid roof,
        base plate and a drop (+ an optional finial knob). Origin = the wall plate's top centre on the shaft face."""
        b, lit = S.add("Base"), S.add("stage1_lights")
        slab(b, -0.13, 0.13, 0.0, 0.08, -0.72, 0.2, frame)                       # wall plate (the lantern's back)
        b.cone((0, 0.30, -0.04), 0.36, 0.30, roof, sides=4, rot=45)              # roof (half side 0.255)
        slab(b, -0.26, 0.26, 0.08, 0.54, -0.72, -0.66, frame)                   # base plate
        b.cone((0, 0.30, -0.72), 0.15, 0.12, frame, sides=4, rot=45, R=K.rot_xyz(x=180))   # drop
        for sx in (-1, 1):                                                       # two front bars
            slab(b, sx * 0.26 - 0.03, sx * 0.26 + 0.03, 0.48, 0.54, -0.66, -0.04, frame)
        if extra:
            b.cone((0, 0.30, 0.26), 0.07, 0.12, frame, sides=4, rot=45)          # finial knob on the roof apex
        slab(lit, -0.22, 0.22, 0.12, 0.48, -0.66, -0.04, glass)                  # glass 0.44 x 0.62 (reads at night)

    # ------------------------------------------------------------------------------------------- tier 1 Cottage Stone
    T1S = ("t1_stone_a", "t1_stone_b", "t1_stone_c")

    def t1_bay(S, rng, body, caps, rows, per_face):
        b = S.add("Base")
        slab(b, -4, 4, 0.08, 0.92, 0.0, body, "t1_core")
        # two chunky cap stones of uneven height, a small joint between them; each carries a snow chamfer
        for (x0, x1), h in zip(((-3.97, -0.05), (0.05, 3.97)), caps):
            snowcap_x(b, x0, x1, 0.03, 0.97, body, body + h, "t1_cap")
        k = 0
        for f, F in enumerate((inner(0.06), outer(0.94))):
            h = body / rows
            for r in range(rows):
                n = per_face[r] if isinstance(per_face, (list, tuple)) else per_face
                # uneven joints: n stones of random width, staggered per course, each an irregular 4-gon (2 tris)
                cuts = sorted(rng.uniform(-4 + 8.0 * i / n - 0.45, -4 + 8.0 * i / n + 0.45) for i in range(1, n))
                xs = [-4.0] + cuts + [4.0]
                for i in range(n):
                    u0, u1 = xs[i] + 0.07, xs[i + 1] - 0.07
                    v0, v1 = h * r + 0.07, h * (r + 1) - 0.07
                    ju = lambda: rng.uniform(0.0, 0.16)
                    jv = lambda: rng.uniform(0.0, 0.12)
                    pts = [(u0 + ju() * (i > 0), v0 + jv()), (u1 - ju() * (i < n - 1), v0 + jv()),
                           (u1 - ju() * (i < n - 1), v1 - jv()), (u0 + ju() * (i > 0), v1 - jv())]
                    face_poly(b, F[0], F[1], F[2], pts, T1S[(k + rng.randrange(2)) % 3])
                    k += 1

    def b1_bay_low(S, rng):
        t1_bay(S, rng, 1.7, (0.36, 0.26), 2, 3)          # top 2.20 / 2.10, 2 courses of 3 stones per face

    def b1_bay_high(S, rng):
        t1_bay(S, rng, 2.9, (0.36, 0.28), 3, (4, 4, 4))   # top 3.40 / 3.32, 3 courses of 4

    def t1_post(S, rng, base, cap, flat=False, stones=None):
        """fieldstone pier: full 2 x 2 base, recessed shaft (lantern face y 1.42), full cap (snow chamfer)"""
        b = S.add("Base")
        slab(b, -0.97, 0.97, 0.03, 1.97, 0.0, base, "t1_core")     # stones sit 0.03 proud on every face
        slab(b, -0.97, 0.97, 0.03, SHAFT_OUT, base, cap, "t1_stone_b")
        if flat:                                          # gate post: an impost block for the arch, no snow
            slab(b, -1, 1, 0.0, 2.0, cap, 6.5, "t1_cap", top="t1_cap")
        else:
            snowcap_x(b, -1, 1, 0.0, 2.0, cap, cap + 0.3, "t1_cap", chamfer=0.16, snowh=0.18)
        k = 0
        # stones on the base (outer, inner, both sides) and on the shaft's sides / inner face
        faces_base = [outer(2.0), inner(0.0), side(-1), side(1)]
        for F in faces_base:
            O, U, N = F
            if N[0] != 0:   # side faces: u = Blender y (0..2)
                hexstone(b, F, 1.45, base / 2, 0.9, base * 0.8, T1S[k % 3], rng, 0.05)
            else:
                for cu in (-0.48, 0.48):
                    hexstone(b, F, cu, base / 2, 0.86, base * 0.8, T1S[k % 3], rng, 0.05)
                    k += 1
            k += 1
        mz = E.MOUNT_Z[S.bid.split("_", 1)[1]] - 0.78                      # below the lantern on the shaft's face
        lan_rows = int((mz - base) // 1.15)
        Fo = outer(SHAFT_OUT + 0.03)
        if lan_rows == 0:                                                   # short post: two stones beside the lantern
            for cu in (-0.64, 0.64):
                hexstone(b, Fo, cu, (base + cap) / 2, 0.6, (cap - base) * 0.7, T1S[k % 3], rng, 0.03)
                k += 1
        for r in range(lan_rows):
            hl = (mz - base) / lan_rows
            for cu in (-0.47, 0.47):
                hexstone(b, Fo, cu + (0.06 if r % 2 else -0.06), base + hl * (r + 0.5), 0.86, hl * 0.84,
                         T1S[k % 3], rng, 0.03)
                k += 1
        rows = stones or 1
        h = (cap - base) / rows
        for r in range(rows):
            v = base + h * (r + 0.5)
            for F in (side(-1), side(1)):
                hexstone(b, F, 0.71 + (0.08 if r % 2 else -0.08), v, 1.0, h * 0.82, T1S[k % 3], rng, 0.05)
                k += 1
            O, U, N = inner(0.0)
            hexstone(b, (O, U, N), 0.3 if r % 2 else -0.3, v, 1.2, h * 0.82, T1S[k % 3], rng, 0.05)
            k += 1

    def b1_post_low(S, rng):
        t1_post(S, rng, 1.0, 2.5, stones=1)               # top 2.98

    def b1_post_high(S, rng):
        t1_post(S, rng, 1.2, 3.55, stones=2)              # top 4.03

    def b1_gate_post(S, rng):
        t1_post(S, rng, 1.2, 5.95, flat=True, stones=4)

    def b1_arch(S, rng):
        """rustic fieldstone arch: low (top 8.75), 7 voussoirs, a snow ridge along the extrados"""
        b = S.add("Base")
        T, o, span, ZC = 2.0, 4.0, 6.0, 8.2

        def under(t):
            return (-o + 2 * o * t, 7.5 + 0.75 * math.sin(math.pi * t))

        def ext(t):
            return (-span + 2 * span * t, ZC + 0.42 * math.sin(math.pi * t))
        for s in (-1, 1):
            prof = [(-span, 6.5), (-o, 6.5), (-o, 7.5), (-span, ZC)]
            if s > 0:
                prof = [(-x, z) for x, z in reversed(prof)]
            b.prism_y(prof, 0.02, T - 0.02, "t1_stone_b")
        n = 7
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            u0, u1, e0, e1 = under(t0), under(t1), ext(t0), ext(t1)
            col = ("t1_stone_c", "t1_stone_b")[i % 2] if i != n // 2 else "t1_core"
            y0, y1 = (0.0, T) if i == n // 2 else (0.04, T - 0.04)        # keystone proud of the ring
            b.prism_y([u0, u1, e1, e0], y0, y1, col, edge_mats=["t1_core", col, "t1_core", col])
            b.prism_y([e0, e1, (e1[0], e1[1] + 0.3), (e0[0], e0[1] + 0.3)], 0.1, T - 0.1, "snow_side",
                      edge_mats=["snow_side", "snow_side", "snow", "snow_side"])

    def b1_lantern(S, rng):
        lantern(S, "t1_iron", "t1_roof", "lit_warm")

    # ------------------------------------------------------------------------------------------- tier 2 Town Brick
    def t2_bricks(b, rng, faces, x0, x1, z0, z1, course=0.5, every=1.6, dark=2):
        """mortar course lines + staggered head joints + a few darker bricks, as plates on face frames"""
        n = max(1, int(round((z1 - z0) / course)))
        h = (z1 - z0) / n
        for k, F in enumerate(faces):
            O, U, N = F
            for i in range(1, n):
                face_rect(b, O, U, N, x0, x1, z0 + i * h - 0.03, z0 + i * h + 0.03, "t2_mortar")
            for i in range(n):
                u = x0 + every * (0.5 if (i + k) % 2 else 1.0)
                while u < x1 - 0.3:
                    face_rect(b, O, U, N, u - 0.03, u + 0.03, z0 + i * h + 0.03, z0 + (i + 1) * h - 0.03, "t2_mortar")
                    u += every
            for j in range(dark):
                i = rng.randrange(n)
                u = rng.uniform(x0 + 0.2, x1 - every)
                face_rect(b, O, U, N, u + 0.05, u + every * 0.55, z0 + i * h + 0.05, z0 + (i + 1) * h - 0.05,
                          "t2_brick_dark" if j % 2 == 0 else "t2_brick_light")

    def t2_pickets(b, n, z0, z1, rail):
        """square iron pickets with pyramid points + one rail (between the posts: a spiky, see-through top)"""
        for i in range(n):
            x = -4 + 8.0 * (i + 0.5) / n
            slab(b, x - 0.075, x + 0.075, 0.425, 0.575, z0, z1 - 0.3, "t2_iron")
            b.cone((x, 0.5, z1 - 0.3), 0.16, 0.3, "t2_iron", sides=4, rot=45)
        slab(b, -3.97, 3.97, 0.44, 0.56, rail, rail + 0.1, "t2_iron")

    def t2_bay(S, rng, body, picket_top, n_pickets, rail, dark, every):
        b = S.add("Base")
        slab(b, -4, 4, 0.04, 0.96, 0.0, 0.45, "t2_stone", top="t2_stone_top")
        slab(b, -4, 4, 0.1, 0.9, 0.45, body, "t2_brick")
        t2_bricks(b, rng, [inner(0.08), outer(0.92)], -4, 4, 0.45, body, every=every, dark=dark)
        snowcap_x(b, -4, 4, 0.02, 0.98, body, body + 0.2, "t2_stone", chamfer=0.14, snowh=0.12)
        t2_pickets(b, n_pickets, body + 0.32, picket_top, rail)

    def b2_bay_low(S, rng):
        t2_bay(S, rng, 1.85, 3.0, 4, 2.62, 1, 2.0)       # brick 1.85, coping 2.17, pickets to 3.0

    def b2_bay_high(S, rng):
        t2_bay(S, rng, 3.75, 5.0, 4, 4.55, 1, 2.6)       # brick 3.75, coping 4.07, pickets to 5.0

    def t2_post(S, rng, shaft_top, top, belt=None, flat=False):
        """brick pier: pale stone base, recessed brick shaft (lantern face), stone cap and a pyramid cap with a
        snow tip (or a flat stone impost for the arch)"""
        b = S.add("Base")
        slab(b, -1, 1, 0.0, 2.0, 0.0, 0.55, "t2_stone", top="t2_stone_top")
        z = 0.55
        if belt:
            slab(b, -1, 1, 0.02, SHAFT_OUT, z, belt, "t2_brick")
            slab(b, -1, 1, 0.0, 2.0, belt, belt + 0.25, "t2_stone", top="t2_stone_top")
            z = belt + 0.25
        slab(b, -1, 1, 0.02, SHAFT_OUT, z, shaft_top, "t2_brick")
        O, U, N = inner(0.0)                       # mortar courses on the shaft's inner face (0.02 proud)
        zz = 0.55 + 0.5
        while zz < shaft_top - 0.2:
            if not (belt and belt - 0.05 < zz < belt + 0.3):
                face_rect(b, O, U, N, -0.97, 0.97, zz - 0.03, zz + 0.03, "t2_mortar")
            zz += 0.5
        if flat:
            slab(b, -1, 1, 0.0, 2.0, shaft_top, shaft_top + 0.25, "t2_stone", top="t2_stone_top")
            slab(b, -1, 1, 0.0, 2.0, shaft_top + 0.25, 6.5, "t2_stone_top")
            return
        slab(b, -1, 1, 0.0, 2.0, shaft_top, shaft_top + 0.28, "t2_stone", top="t2_stone_top")
        zc = shaft_top + 0.28
        r = math.sqrt(2) * 0.9
        rise = top - zc
        b.cyl((0, 1.0, zc), r, rise * 0.62, "t2_slate", sides=4, rot=45, r2=r * 0.38, top="snow")
        b.cone((0, 1.0, zc + rise * 0.62), r * 0.38, rise * 0.38, "snow", sides=4, rot=45)

    def b2_post_low(S, rng):
        t2_post(S, rng, 3.3, 4.6)

    def b2_post_high(S, rng):
        t2_post(S, rng, 5.3, 6.7, belt=2.3)

    def b2_gate_post(S, rng):
        t2_post(S, rng, 5.9, 6.5, belt=2.3, flat=True)

    def b2_arch(S, rng):
        """brick lych arch: brick legs, pale stone voussoirs, a brick lintel with a brass plate, stone cornice and a
        pitched slate roof with snow (ridge along the wall, so both slopes face the street and the porch)"""
        b = S.add("Base")
        T, o, span, ZC = 2.0, 4.0, 6.0, 8.55

        def under(t):
            return (-o + 2 * o * t, 7.5 + 0.7 * math.sin(math.pi * t))

        def ext(t):
            return (-span + 2 * span * t, ZC)
        for s in (-1, 1):
            prof = [(-span, 6.5), (-o, 6.5), (-o, 7.5), (-span, ZC)]
            if s > 0:
                prof = [(-x, z) for x, z in reversed(prof)]
            b.prism_y(prof, 0.06, T - 0.06, "t2_brick")
        n = 5
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            u0, u1, e0, e1 = under(t0), under(t1), ext(t0), ext(t1)
            col = "t2_stone_top" if i % 2 == 0 else "t2_stone"
            b.prism_y([u0, u1, e1, e0], 0.03, T - 0.03, col)
        slab(b, -6, 6, 0.06, 1.94, ZC, 9.0, "t2_brick")                          # lintel
        for F in (inner(0.04), outer(1.96)):
            O, U, N = F
            face_rect(b, O, U, N, -0.9, 0.9, 8.62, 8.93, "t2_brass")
        snowcap_x(b, -6, 6, 0.0, 2.0, 9.0, 9.18, "t2_stone", chamfer=0.1, snowh=0.08)   # cornice
        prof = [(0.0, 9.26), (2.0, 9.26), (2.0, 9.4), (1.0, 10.55), (0.0, 9.4)]   # slate roof, ridge along X
        b.prism_x(prof, -6.0, 6.0, "t2_slate", edge_mats=["t2_slate", "t2_slate", "t2_slate", "t2_slate", "t2_slate"],
                  cap="t2_slate")
        b.prism_x([(0.42, 9.85), (1.58, 9.85), (1.0, 10.72)], -5.8, 5.8, "snow",           # snow over the upper roof
                  edge_mats=["snow_side", "snow", "snow"], cap="snow_side")

    def b2_lantern(S, rng):
        lantern(S, "t2_brass", "t2_iron", "lit_warm", extra=True)

    # ------------------------------------------------------------------------------------------- tier 3 Royal Marble
    def t3_panel(b, F, cu, v0, v1, w):
        O, U, N = F
        face_rect(b, O, U, N, cu - w / 2 + 0.08, cu + w / 2 - 0.08, v0 + 0.08, v1 - 0.08, "t3_blue")
        for a in ((cu - w / 2, cu + w / 2, v0, v0 + 0.08), (cu - w / 2, cu + w / 2, v1 - 0.08, v1),
                  (cu - w / 2, cu - w / 2 + 0.08, v0 + 0.08, v1 - 0.08), (cu + w / 2 - 0.08, cu + w / 2, v0 + 0.08, v1 - 0.08)):
            face_rect(b, O, U, N, *a, "t3_gold", d=-0.006)

    def t3_cornice(b, x0, x1, z0):
        prof = [(0.03, z0), (0.97, z0), (0.97, z0 + 0.22), (0.84, z0 + 0.38), (0.16, z0 + 0.38), (0.03, z0 + 0.22)]
        b.prism_x(prof, x0, x1, "t3_slate", edge_mats=["t3_slate_dark", "t3_slate", "snow", "snow", "snow", "t3_slate"],
                  cap="t3_slate")

    def b3_bay_low(S, rng):
        """dark slate plinth with a gold band, 6 marble balusters, a slate rail with a snow top"""
        b = S.add("Base")
        slab(b, -4, 4, 0.06, 0.94, 0.0, 0.75, "t3_slate", top="t3_slate_dark")
        slab(b, -4, 4, 0.04, 0.96, 0.75, 0.84, "t3_gold")
        for i in range(6):
            E.baluster(b, -4 + 8.0 * (i + 0.5) / 6, 0.5, 0.84, 2.42, radii=(0.16, 0.29, 0.14), col="t3_marble")
        slab(b, -4, 4, 0.1, 0.9, 2.42, 2.5, "t3_marble_shade")
        t3_cornice(b, -4, 4, 2.5)                                            # top 2.88

    def b3_bay_high(S, rng):
        """slate base course, gold band, warm marble wall with two blue gold-framed panels per face, slate cornice"""
        b = S.add("Base")
        slab(b, -4, 4, 0.06, 0.94, 0.0, 1.0, "t3_slate", top="t3_slate_dark")
        slab(b, -4, 4, 0.04, 0.96, 1.0, 1.1, "t3_gold")
        slab(b, -4, 4, 0.1, 0.9, 1.1, 4.4, "t3_marble")
        t3_cornice(b, -4, 4, 4.4)                                            # top 4.78
        for k, F in enumerate((inner(0.08), outer(0.92))):
            for cu in (-2.0, 2.0):
                t3_panel(b, F, cu, 1.6, 3.9, 2.4)

    def t3_post(S, rng, plinth, shaft_top, kind):
        b = S.add("Base")
        slab(b, -1, 1, 0.0, 2.0, 0.0, plinth, "t3_slate", top="t3_slate_dark")
        slab(b, -1, 1, 0.0, 2.0, plinth, plinth + 0.1, "t3_gold")
        slab(b, -1, 1, 0.02, SHAFT_OUT, plinth + 0.1, shaft_top, "t3_marble")
        O, U, N = inner(0.0)                                                  # blue swallowtail banner, inner face
        top, bot = shaft_top - 0.35, shaft_top - 0.35 - min(2.2, (shaft_top - plinth) * 0.55)
        face_poly(b, O, U, N, [(-0.5, top), (0.5, top), (0.5, bot), (0.0, bot + 0.3), (-0.5, bot)], "t3_blue")
        if kind == "gate":
            slab(b, -1, 1, 0.0, 2.0, shaft_top, shaft_top + 0.1, "t3_gold")
            slab(b, -1, 1, 0.0, 2.0, shaft_top + 0.1, 6.5, "t3_slate", top="t3_slate_dark")
            return
        slab(b, -1, 1, 0.0, 2.0, shaft_top, shaft_top + 0.3, "t3_slate")
        snow_slab(b, -0.94, 0.94, 0.06, 1.94, shaft_top + 0.3, shaft_top + 0.45)
        z = shaft_top + 0.45
        if kind == "spire":                                                    # gold spire
            b.cone((0, 1.0, z), 0.5, 1.0, "t3_gold", sides=4, rot=45, under="t3_gold_dark")
        else:                                                                  # pennant pole, gold tip, blue flag
            b.cyl((0, 1.0, z), 0.09, MAX_TOP - 0.2 - z, "t3_gold_dark", sides=4, rot=45)
            b.cone((0, 1.0, MAX_TOP - 0.2), 0.14, 0.2, "t3_gold", sides=4, rot=45)
            ft, fb = MAX_TOP - 0.3, MAX_TOP - 1.0
            for N in ((0, -1, 0), (0, 1, 0)):
                plate(b, [(0.07, 1.0, ft), (0.98, 1.0, (ft + fb) / 2 + 0.05), (0.07, 1.0, fb)], N, "t3_blue")

    def b3_post_low(S, rng):
        t3_post(S, rng, 0.9, 4.5, "spire")              # cap 4.95, spire to 5.95

    def b3_post_high(S, rng):
        t3_post(S, rng, 1.1, 6.7, "pennant")            # cap 7.15, pennant to 9.5

    def b3_gate_post(S, rng):
        t3_post(S, rng, 1.1, 5.95, "gate")

    def b3_arch(S, rng):
        """the hero gate: marble legs, 7 voussoirs with a gold intrados, slate lintel, gold band, slate cornice with
        snow, a blue shield with a gold crown, pennant poles over both gate posts (top 12.0)"""
        b = S.add("Base")
        T, o, span, ZC = 2.0, 4.0, 6.0, 8.6

        def under(t):
            return (-o + 2 * o * t, 7.5 + 0.75 * math.sin(math.pi * t))

        def ext(t):
            return (-span + 2 * span * t, ZC)
        for s in (-1, 1):
            prof = [(-span, 6.5), (-o, 6.5), (-o, 7.5), (-span, ZC)]
            if s > 0:
                prof = [(-x, z) for x, z in reversed(prof)]
            b.prism_y(prof, 0.05, T - 0.05, "t3_marble_shade")
        n = 7
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            u0, u1, e0, e1 = under(t0), under(t1), ext(t0), ext(t1)
            col = "t3_marble" if i % 2 == 0 else "t3_marble_top"
            b.prism_y([u0, u1, e1, e0], 0.08, T - 0.08, col, edge_mats=["t3_gold", col, col, col])
        slab(b, -6, 6, 0.04, 1.96, ZC, 9.2, "t3_slate")                          # dark lintel
        slab(b, -6, 6, 0.02, 1.98, 9.2, 9.3, "t3_gold")
        prof = [(0.0, 9.3), (2.0, 9.3), (2.0, 9.5), (1.84, 9.66), (0.16, 9.66), (0.0, 9.5)]
        b.prism_x(prof, -6, 6, "t3_slate", edge_mats=["t3_slate_dark", "t3_slate", "snow", "snow", "snow", "t3_slate"],
                  cap="t3_slate")
        shield = [(0.0, 9.62), (0.7, 9.95), (0.95, 10.4), (0.95, 11.0), (-0.95, 11.0), (-0.95, 10.4), (-0.7, 9.95)]
        b.prism_y(shield, 0.5, 1.5, "t3_blue", edge_mats=["t3_gold"] * 7, cap="t3_blue")
        hw, z0, h = 0.8, 11.0, 0.55                                              # gold crown on the shield
        crown = [(-hw, z0), (hw, z0), (hw, z0 + h), (hw * 0.5, z0 + h * 0.5), (0, z0 + h), (-hw * 0.5, z0 + h * 0.5),
                 (-hw, z0 + h)]
        b.prism_y(crown, 0.6, 1.4, "t3_gold", edge_mats=["t3_gold_dark"] + ["t3_gold"] * 6, cap="t3_gold")
        top = TIERS[3]["arch_top"]
        for s in (-1, 1):                                                        # pennants over the gate posts
            x = s * 5.0
            slab(b, x - 0.35, x + 0.35, 0.65, 1.35, 9.66, 9.9, "t3_gold")
            b.cyl((x, 1.0, 9.9), 0.09, top - 0.22 - 9.9, "t3_gold_dark", sides=4, rot=45)
            b.cone((x, 1.0, top - 0.22), 0.15, 0.22, "t3_gold", sides=4, rot=45)
            ft, fb = top - 0.32, top - 1.1
            fx = -s * 0.9                                                       # flags fly toward the middle
            for N in ((0, -1, 0), (0, 1, 0)):
                plate(b, [(x - s * 0.07, 1.0, ft), (x + fx, 1.0, (ft + fb) / 2 + 0.05), (x - s * 0.07, 1.0, fb)], N,
                      "t3_blue")

    def b3_lantern(S, rng):
        lantern(S, "t3_gold", "t3_slate_dark", "lit", extra=True)

    BUILD = {
        1: {"bay_low": b1_bay_low, "bay_high": b1_bay_high, "post_low": b1_post_low, "post_high": b1_post_high,
            "gate_post": b1_gate_post, "arch": b1_arch, "lantern": b1_lantern},
        2: {"bay_low": b2_bay_low, "bay_high": b2_bay_high, "post_low": b2_post_low, "post_high": b2_post_high,
            "gate_post": b2_gate_post, "arch": b2_arch, "lantern": b2_lantern},
        3: {"bay_low": b3_bay_low, "bay_high": b3_bay_high, "post_low": b3_post_low, "post_high": b3_post_high,
            "gate_post": b3_gate_post, "arch": b3_arch, "lantern": b3_lantern},
    }

    # ------------------------------------------------------------------------------------------- stats (in Blender)
    def stats(info):
        import bpy
        bpy.context.view_layer.update()
        out, ok, total = {}, True, 0
        for kind, nom, budget, shadow in E.KINDS:
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            for ob, meta in info[kind]:
                t, lo, hi = K._ob_stats(ob)
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            why = []
            if T > budget:
                why.append("tris")
            if nom:
                L, H, D = nom
                if abs(LO[0] + L / 2) > 1e-3 or abs(HI[0] - L / 2) > 1e-3:
                    why.append("x extent %.3f..%.3f" % (LO[0], HI[0]))
                if LO[1] < -1e-4 or HI[1] > D + 1e-4:
                    why.append("y extent %.3f..%.3f" % (LO[1], HI[1]))
                if kind == "arch":
                    if LO[2] < 6.5 - 1e-4:
                        why.append("arch below 6.5")
                elif LO[2] < -1e-4 or HI[2] > MAX_TOP + 1e-3:
                    why.append("z %.3f..%.3f" % (LO[2], HI[2]))
                if kind == "gate_post" and abs(HI[2] - 6.5) > 1e-4:
                    why.append("gate post top %.3f != 6.5" % HI[2])
            else:
                if LO[1] < -1e-4 or HI[1] > LANTERN_DEPTH + 1e-4 or abs(LO[0]) > 0.41 or HI[0] > 0.41:
                    why.append("lantern box %s %s" % (LO, HI))
            good = not why
            ok = ok and good
            total += T
            out[kind] = {"tris": T, "budget": budget, "sizeXYZ": [round(HI[0] - LO[0], 3), round(HI[2], 3),
                                                                  round(HI[1] - LO[1], 3)],
                         "bottom": round(LO[2], 3), "innerY": round(LO[1], 4), "ok": good}
            print("[walls %s] %-10s tris %4d/%4d  x %6.2f..%6.2f  y %5.2f..%5.2f  z %5.2f..%5.2f  %s" % (
                E.CFG["short"], kind, T, budget, LO[0], HI[0], LO[1], HI[1], LO[2], HI[2],
                "OK" if good else "BAD " + "; ".join(why)))
        print("[walls %s] set total tris %d / %d" % (E.CFG["short"], total, E.SET_BUDGET))
        return out, ok, total


# ================================================================================ plain-Python check (and after convert)
def check():
    base = K._load_rbx_tool()
    exp = E.CFG["export"]
    man = json.load(open(os.path.join(exp, E.CFG["manifest"]), encoding="utf-8"))
    n_tier = [k for k, t in TIERS.items() if t["set"] == E.CFG["set"]][0]
    old = old_manifest(n_tier)
    assert man["format"] == E.FORMAT and man["order"] == old["order"], "piece keys / order differ from the M13 kit"
    assert man["tier"] == old["tier"], ("tier folder", man["tier"], old["tier"])
    rows, total, n = [], 0, 0
    for pk, b in man["pieces"].items():
        w = old["pieces"][pk]
        tot = 0
        for oname, o in b["objects"].items():
            assert oname.startswith(E.CFG["short"] + "_"), oname
            p = os.path.join(exp, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (pk, oname)
            assert K.signed_volume(p) > 0, (pk, oname, "winding")
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
            tot += info["faces"]
            n += 1
        assert tot == b["tris"] <= w["tris"], (pk, "tris over the M13 kit", tot, w["tris"])
        assert b["parts"] <= w["parts"], (pk, "parts over the M13 kit", b["parts"], w["parts"])
        lo, hi = b["bbox"]
        if b.get("nominal"):
            L, H, D = b["nominal"]
            assert lo[0] >= -L / 2 - 2e-3 and hi[0] <= L / 2 + 2e-3, (pk, "sideways", lo, hi)
            assert lo[2] >= -D - 2e-3 and hi[2] <= 2e-3, (pk, "outward / inward", lo, hi)
            assert b["nominal"] == w["nominal"], (pk, "nominal box changed")
        clear = ""
        if b["kind"] == "arch":
            tris = [t for o in b["objects"].values() for t in E.mesh_tris(os.path.join(exp, "rbxmesh", o["mesh"]))]
            low = E.arch_clear_low(tris)
            assert low >= 7.5 - 2e-3 and lo[1] >= 6.5 - 2e-3, (pk, "clear walking height", low)
            clear = " clear %.2f" % low
        elif b["kind"] != "lantern":
            assert hi[1] <= MAX_TOP + 2e-3, (pk, "taller than %.1f" % MAX_TOP, hi[1])
        if "lanternMount" in b:
            lan = [p for p in man["pieces"].values() if p["kind"] == "lantern"][0]
            reach = -(b["lanternMount"]["position"][2] + lan["bbox"][0][2])
            assert reach <= 2.0 + 1e-6, (pk, "lantern reaches past the post's outer face", reach)
            clear += " lantern reach %.2f (post face 2.00)" % reach
        rows.append("  %-10s %4d / %4d tris  parts %d / %d  height %5.2f (M13 %5.2f)%s" % (
            b["kind"], tot, w["tris"], b["parts"], w["parts"], hi[1], w["bbox"][1][1], clear))
        total += tot
    assert total == man["totalTris"]
    assert os.path.exists(os.path.join(exp, E.CFG["palette_file"]))
    luau = open(E.CFG["luau"], encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "draft Luau manifest out of sync"
    print("\n".join(rows))
    print("[walls %s] check OK: %d meshes, %d tris (M13 %d), budgets / envelope / arch / lanterns" % (
        E.CFG["short"], n, total, old["totalTris"]))
    return n


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if E.IN_BLENDER:
        tier = int(argv[0]) if argv else 1
        mode = argv[1] if len(argv) > 1 else "stats"
        configure(tier)
        if mode == "all":
            clean_export()
        res = E.main(mode)
        print("[walls] RESULT", json.dumps({k: v for k, v in res.items() if k != "stats"}, default=str))
    elif "--luau" in argv:
        # the importer's manifest module: a LIST of the three exported manifests (tier 1, 2, 3)
        out = argv[argv.index("--luau") + 1]
        rows = []
        for t in (1, 2, 3):
            s = TIERS[t]["set"]
            man = json.load(open(os.path.join(PROJ, "art", "export", s, "%s_manifest.json" % s), encoding="utf-8"))
            compact = json.dumps(man, separators=(",", ":"))
            assert "]==]" not in compact
            rows.append("\t[==[" + compact + "]==],\n")
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("-- Generated by art/blender/hac_walls_m14.py --luau from art/export/walls_m14_t1..t3/*_manifest.json. "
                     "Do not hand-edit.\n-- M14P2 A1: the wall art pass. A LIST of manifest JSON strings, one per tier "
                     "(studio/ImportWalls.luau imports each into\n-- Assets.Walls.<tier>: cottage_stone, town_brick, "
                     "royal_marble = Walls.TIERS[n].set). The M13 sets: studio/WallsManifestM13.luau.\nreturn {\n")
            fh.writelines(rows)
            fh.write("}\n")
        print("wrote", out)
    elif "--check" in argv:
        rest = [a for a in argv if a != "--check"]
        for t in ([int(rest[0])] if rest else [1, 2, 3]):
            configure(t)
            check()
    else:
        print(__doc__)
