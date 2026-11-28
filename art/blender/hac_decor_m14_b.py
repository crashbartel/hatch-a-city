"""Hatch a City - M14 Part 4 decorations, "Art B" (worker DA2): the LIGHTS and WINTER groups of the fixed list
(docs/M14_PART4_CONTRACT.md 5a, docs/m14/D3_new_decorations_list.md). Report: docs/m14/DA2_decor_art_b.md.

  id              group   art              what
  candy_lamp      lights  REUSE (ref)      santa_corner_v1 sc_lamp Base + stage1_lights, imported at scale 1.5
  fire_bowl       lights  REUSE (ref)      santa_corner_v1 sc_brazier Base + Flame (Anim -> stage1_lights), scale 1.6
  string_lights   lights  NEW              two wooden poles, a sagging wire of 9 warm bulbs (stage1_lights)
  lantern_stand   lights  NEW              timber frame with three round paper lanterns (lanterns = stage1_lights)
  twinkle_bush    lights  NEW              round clipped bush wrapped in 14 warm bulbs (stage1_lights)
  snowman         winter  REUSE (ref)      winter_v1 wn_snowman Base, scale 1 (no change)
  festive_tree    winter  REUSE (ref)      santa_corner_v1 sc_tree Base + bulbs + Star (Anim -> stage1_lights), scale 1
  gift_pile       winter  REUSE (rebuilt)  the three sc_gifts builders rebuilt into ONE Base (9 parcels), x1.3
  snow_sled       winter  NEW              wooden sled on iron runners, red pull rope, snow on the slats
  snow_fort       winter  NEW              curved wall of snow blocks on a drift, a pile of snowballs behind the low end

Pipeline = hac_decor_v1.py (B52): the SHARED kit art/blender/hac_suburban_kit.py is imported READ-ONLY and re-pointed
at runtime (never edited). Palette = kit columns 0..38 + the decor_v1 / Christmas / winter colours these pieces use
(same names and hexes as in those sets) -> art/export/decor_m14_b/hac_decor_m14_b_palette.png. 1 unit = 1 stud,
origin = base centre on the ground (y 0), Blender +Y = Roblox -Z (front), +Z up. One cell = 0.95 x 8 = 7.6 studs:
every piece (after its scale) stays inside x, z in [-3.8, 3.8]. Objects per piece: <bid>_Base and, for lit pieces,
<bid>_stage1_lights (ONE emissive colour each; the tree has two light objects: bulbs lit_warm, star lit).
REUSE (ref) pieces are NOT copied: their manifest objects point at the existing meshes in their own set folder
(per-object `prefix` / `texture`) and the piece carries a uniform `scale` (SpecialMesh.Scale).

Run HEADLESS only (the build wipes the scene; two art workers can run at once):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_decor_m14_b.py -- <mode>
Modes: stats    build + stats + checks
       all      build, export OBJ/FBX, .mesh v2.00 + manifest.json + studio/DecorManifestM14B.luau, every render
       renders  renders only (needs a previous `all`) -> evidence/2026-11-20/m14/DA2/raw/*.png
Plain Python 3:
  python art/blender/hac_decor_m14_b.py --check     re-read every .mesh (own + referenced), budgets, cell, Luau sync
  python art/blender/hac_decor_m14_b.py --sheets    compose the evidence sheets from the raw renders (needs PIL)
"""
import os, sys, json, math, random, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

SET = "decor_m14_b"
EXPORT = os.path.join(PROJ, "art", "export", SET)
ART_EXPORT = os.path.join(PROJ, "art", "export")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "DA2")
RAW = os.path.join(EVID, "raw")
LUAU = os.path.join(PROJ, "studio", "DecorManifestM14B.luau")
BUILD_JSON = "decor_m14_b_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_decor_m14_b_palette.png"
MESH_PREFIX = "rbxasset://HAC/%s/" % SET
FORMAT = "hac-decor-m14b/1"
GENERATOR = "art/blender/hac_decor_m14_b.py"
HALF_CELL = 3.8          # 0.95 cell = 7.6 studs (Footprint.luau:67); nothing may reach past +-3.8 in x or z
SINK_OK = 0.25           # reused winter art is sunk a little into the snow (wn_snowman -0.209); nothing deeper

# ------------------------------------------------------------------ palette: kit columns 0..38 + appended colours
# names and hexes copied from the sets they come from, so a colour reads the same on every decoration
M14B_COLOURS = [
    ("dc_timber_dark",  "6E4729"),   # decor_v1
    ("dc_timber",       "A8703F"),
    ("dc_timber_light", "C9965E"),
    ("dc_hedge_light",  "6BB650"),
    ("dc_hedge",        "3B8C40"),
    ("dc_hedge_dark",   "275C31"),
    ("dc_stone",        "AAA196"),
    ("dc_stone_dark",   "7C746B"),
    ("dc_iron",         "353841"),
    ("dc_iron_dark",    "24262D"),
    ("dc_gold",         "E0B04A"),
    ("xm_red",          "C8433F"),   # Christmas / Santa corner set
    ("xm_red_dark",     "962F2E"),
    ("xm_green",        "2F7D4E"),
    ("xm_gold",         "EDBB3F"),
    ("xm_blue",         "5D86C2"),
    ("xm_kraft",        "D2A064"),
    ("xm_string",       "26352B"),
    ("wn_snow",         "F2F6FC"),   # winter set
    ("wn_snow_shade",   "D6E0EE"),
    ("wn_snow_deep",    "BAC8DC"),
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm" and K.PALETTE[37][0] == "lit"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + [(n, h, False) for n, h in M14B_COLOURS]
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE) and K.EMISSIVE == {"lit", "lit_warm"}
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
assert abs(K.scale() - 1.0) < 1e-9

# ------------------------------------------------------------------ the set (D3 order inside each group)
# bid, game decor id, name, shop group, art, tri target (D3), hard ceiling (target + 20 %; the two agreed
# exceptions festive_tree 776 and gift_pile 540 are their own ceiling), uniform import scale
PIECES = [
    ("dc_candy_lamp", "candy_lamp", "Candy Cane Lamp", "lights", "REUSE", 314, 376, 1.5),
    ("dc_fire_bowl", "fire_bowl", "Fire Bowl", "lights", "REUSE", 218, 261, 1.6),
    ("dc_string_lights", "string_lights", "String Lights", "lights", "NEW", 300, 360, 1.0),
    ("dc_lantern_stand", "lantern_stand", "Lantern Stand", "lights", "NEW", 320, 384, 1.0),
    ("dc_twinkle_bush", "twinkle_bush", "Twinkle Bush", "lights", "NEW", 260, 312, 1.0),
    ("dc_snowman", "snowman", "Snowman", "winter", "REUSE", 214, 256, 1.0),
    ("dc_festive_tree", "festive_tree", "Festive Tree", "winter", "REUSE", 776, 776, 1.0),
    ("dc_gift_pile", "gift_pile", "Gift Pile", "winter", "REUSE (rebuilt)", 540, 540, 1.0),
    ("dc_snow_sled", "snow_sled", "Snow Sled", "winter", "NEW", 200, 240, 1.0),
    ("dc_snow_fort", "snow_fort", "Snow Fort", "winter", "NEW", 380, 456, 1.0),
]
PIECE = {p[0]: p for p in PIECES}

# REUSE by reference: (manifest object name, source object in its set, group in the decoration)
SANTA, WINTER = "santa_corner_v1", "winter_v1"
REF = {
    "dc_candy_lamp": {"set": SANTA, "palette": "hac_santa_corner_palette.png", "src": "sc_lamp",
                      "objects": [("dc_candy_lamp_Base", "sc_lamp_Base", "Base"),
                                  ("dc_candy_lamp_stage1_lights", "sc_lamp_stage1_lights", "stage1_lights")],
                      "change": "scale 1.5 (4.35 -> 6.53 tall, beside the 7.54 lamp post); lantern glass already "
                                "stage1_lights"},
    "dc_fire_bowl": {"set": SANTA, "palette": "hac_santa_corner_palette.png", "src": "sc_brazier",
                     "objects": [("dc_fire_bowl_Base", "sc_brazier_Base", "Base"),
                                 ("dc_fire_bowl_stage1_lights", "sc_brazier_anim_Flame", "stage1_lights")],
                     "change": "scale 1.6; the Flame (Anim, lit_warm) becomes the stage1_lights part, placed at "
                               "the model origin (its vertices are stored in model space), never animated"},
    "dc_snowman": {"set": WINTER, "palette": "hac_winter_palette.png", "src": "wn_snowman",
                   "objects": [("dc_snowman_Base", "wn_snowman_Base", "Base")],
                   "change": "none (scale 1); its base is sunk 0.21 into the snow as in the winter kit"},
    "dc_festive_tree": {"set": SANTA, "palette": "hac_santa_corner_palette.png", "src": "sc_tree",
                        "objects": [("dc_festive_tree_Base", "sc_tree_Base", "Base"),
                                    ("dc_festive_tree_stage1_lights", "sc_tree_stage1_lights", "stage1_lights"),
                                    ("dc_festive_tree_stage1_lights_star", "sc_tree_anim_Star", "stage1_lights")],
                        "change": "scale 1; the Star (Anim, lit) becomes a second stage1_lights part next to the "
                                  "bulbs, placed at the model origin, never animated"},
}
BUILT = [p[0] for p in PIECES if p[0] not in REF]

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ================================================================== Blender side
if IN_BLENDER:
    V = Vector
    rot_xyz = K.rot_xyz
    RAD = math.radians
    CAPS = ("xm_red", "xm_green", "xm_gold", "xm_blue")

    def rng_for(bid):
        return random.Random(zlib.crc32(bid.encode()))

    # -------------------------------------------------------------- helpers (decor_v1 / santa corner shapes)
    def beam(b, p0, p1, w, h, mat):
        p0, p1 = V(p0), V(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def slab(b, x0, x1, y0, y1, z0, z1, mat, top=None, M=None):
        return b.prism(K.oct_pts((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, 0), z0, z1, mat, M=M, top=top)

    def octa(b, c, r, mat, rz=None):
        bm = b.bm
        C = V(c)
        rz = r * 1.3 if rz is None else rz
        ring = [bm.verts.new(C + V(d)) for d in ((r, 0, 0), (0, r, 0), (-r, 0, 0), (0, -r, 0))]
        top, bot = bm.verts.new(C + V((0, 0, rz))), bm.verts.new(C + V((0, 0, -rz)))
        for i in range(4):
            j = (i + 1) % 4
            b._face((ring[i], ring[j], top), mat)
            b._face((ring[j], ring[i], bot), mat)

    def loft(b, pts, rads, mat, sides=6, mats=None, up=None, rot=0.0):
        """closed tube through pts; rads[i] = r (0 = apex point); as hac_santa_corner_v1.loft"""
        bm = b.bm
        P = [V(p) for p in pts]
        n = len(P)
        rings = []
        for i in range(n):
            if i == 0:
                t = P[1] - P[0]
            elif i == n - 1:
                t = P[-1] - P[-2]
            else:
                t = (P[i + 1] - P[i]).normalized() + (P[i] - P[i - 1]).normalized()
            t.normalize()
            u0 = V(up) if up is not None else (V((0, 0, 1)) if abs(t.z) < 0.9 else V((1, 0, 0)))
            u = u0.cross(t)
            if u.length < 1e-6:
                u = V((0, 1, 0)).cross(t)
            u.normalize()
            v = t.cross(u)
            r = rads[i]
            if r <= 0:
                rings.append([bm.verts.new(P[i])])
                continue
            rings.append([bm.verts.new(P[i] + u * (r * math.cos(RAD(rot) + 2 * math.pi * k / sides))
                                       + v * (r * math.sin(RAD(rot) + 2 * math.pi * k / sides))) for k in range(sides)])
        for i in range(n - 1):
            A, B = rings[i], rings[i + 1]
            m = mats[i] if mats else mat
            if len(A) == 1:
                for k in range(sides):
                    b._face((A[0], B[(k + 1) % sides], B[k]), m)
            elif len(B) == 1:
                for k in range(sides):
                    b._face((A[k], A[(k + 1) % sides], B[0]), m)
            else:
                for k in range(sides):
                    j = (k + 1) % sides
                    b._face((A[k], A[j], B[j], B[k]), m)
        if len(rings[0]) > 1:
            b._face(list(reversed(rings[0])), mats[0] if mats else mat)
        if len(rings[-1]) > 1:
            b._face(rings[-1], mats[-1] if mats else mat)
        return [v for r in rings for v in r]

    def lathe(b, base, prof, mat, sides=8, mats=None, rot=0.0, scale_xy=(1.0, 1.0)):
        vs = loft(b, [(0, 0, z) for z, _ in prof], [r for _, r in prof], mat, sides=sides, mats=mats,
                  up=(1, 0, 0), rot=rot)
        M = Matrix.Translation(V(base)) @ Matrix.Diagonal((scale_xy[0], scale_xy[1], 1.0, 1.0))
        bmesh.ops.transform(b.bm, matrix=M, verts=vs)
        return vs

    def dome(b, c, rx, ry, h, mat, sides=8, rot=0.0):
        prof = [(0.0, 1.0), (0.42 * h, 0.86), (0.78 * h, 0.52), (h, 0.0)]
        return lathe(b, c, prof, mat, sides=sides, rot=rot, scale_xy=(rx, ry))

    def seg(b, p0, p1, r, mat, sides=3):
        p0, p1 = V(p0), V(p1)
        d = p1 - p0
        b.cyl(p0, r, d.length, mat, sides=sides, R=V((0, 0, 1)).rotation_difference(d.normalized()).to_matrix())

    def shade(b, verts, top, side, under, up=0.5, down=-0.3):
        """colour the faces of a blob by slope: top / side / underside"""
        for f in {f for v in verts for f in v.link_faces}:
            f.normal_update()
            n = f.normal.z
            f.material_index = K.PIDX[top if n > up else (under if n < down else side)]

    def bulb_string(b, lit, a, c, per, sag, wire=0.04, bulb=0.13):
        """a sagging wire (xm_string) from a to c with `per` bulbs: coloured socket (Base) + warm bulb (lit)"""
        a, c = V(a), V(c)
        chain = []
        for k in range(per + 1):
            t = k / (per + 1)
            chain.append((a.lerp(c, t) - V((0, 0, sag * 4 * t * (1 - t))), k > 0))
        chain.append((c, False))
        for (p, _), (q, _) in zip(chain, chain[1:]):
            seg(b, p, q, wire, "xm_string", sides=3)
        n = 0
        for p, is_bulb in chain:
            if not is_bulb:
                continue
            b.cone(p + V((0, 0, 0.03)), 0.08, 0.15, CAPS[n % len(CAPS)], sides=3, R=rot_xyz(x=180))
            octa(lit, p - V((0, 0, 0.1 + bulb * 1.2)), bulb, "lit_warm", rz=bulb * 1.45)
            n += 1

    # -------------------------------------------------------------- NEW: string lights (runs along X like the hedge)
    SL_PX, SL_H = 3.38, 5.5

    def b_string_lights(S, rng):
        """two wooden poles on stone feet at x +-3.45 with gold finials; one wire sags between them carrying 9
        warm bulbs in red / green / gold / blue sockets. In a row the neighbour's pole stands 1.1 away, so a row reads
        as one long run of lights on paired posts."""
        b, lit = S.add("Base"), S.add("stage1_lights")
        for sx in (-1, 1):
            x = sx * SL_PX
            b.cyl((x, 0, 0), 0.36, 0.26, "dc_stone_dark", sides=6, r2=0.3, top="dc_stone")
            b.cyl((x, 0, 0.26), 0.16, SL_H - 0.26, "dc_timber", sides=5, r2=0.13)
            octa(b, (x, 0, SL_H + 0.13), 0.15, "dc_gold", rz=0.18)
        z = SL_H - 0.24
        bulb_string(b, lit, (-SL_PX + 0.12, 0, z), (SL_PX - 0.12, 0, z), per=9, sag=1.2, wire=0.045, bulb=0.14)

    # -------------------------------------------------------------- NEW: lantern stand
    def b_lantern_stand(S, rng):
        """timber gallows frame 5.9 wide: two posts on cross feet, braces, a beam; three round paper lanterns
        (6-sided, lit_warm = stage1_lights) on cords, the middle one lower; dark red caps and tassels (Base). No
        marks on the paper."""
        b, lit = S.add("Base"), S.add("stage1_lights")
        PX, H = 2.35, 5.1
        for sx in (-1, 1):
            x = sx * PX
            slab(b, x - 0.2, x + 0.2, -0.2, 0.2, 0.3, H, "dc_timber")
            slab(b, x - 0.28, x + 0.28, -0.9, 0.9, 0.0, 0.3, "dc_timber_dark", top="dc_timber")
            beam(b, (x - sx * 0.05, 0, H - 1.15), (x - sx * 0.75, 0, H + 0.02), 0.16, 0.16, "dc_timber_dark")
        slab(b, -2.95, 2.95, -0.24, 0.24, H, H + 0.34, "dc_timber_dark", top="dc_timber_light")
        LH = 1.2
        for i, x in enumerate((-1.25, 0.0, 1.25)):
            ztop = H - (0.65 if i != 1 else 1.15)
            seg(b, (x, 0, H + 0.02), (x, 0, ztop), 0.035, "xm_string", sides=3)
            b.cyl((x, 0, ztop - 0.12), 0.27, 0.13, "xm_red_dark", sides=6, r2=0.2)
            z0 = ztop - 0.12 - LH
            lathe(lit, (x, 0, z0), [(0.0, 0.3), (0.3, 0.58), (0.86, 0.58), (LH, 0.3)], "lit_warm", sides=6, rot=30)
            b.cone((x, 0, z0 - 0.32), 0.1, 0.33, "xm_red_dark", sides=3)

    # -------------------------------------------------------------- NEW: twinkle bush
    def b_twinkle_bush(S, rng):
        """round clipped bush (80-face blob shaded top / side / under + 3 shoulder lumps) with 14 warm bulbs set on
        its surface in a spiral (stage1_lights). No snow, like the decor_v1 hedge."""
        b, lit = S.add("Base"), S.add("stage1_lights")
        RX, RY, RZ = 2.0, 1.9, 1.62
        C = V((0, 0, RZ))
        vs = b.ico(C, 1.0, "dc_hedge", sub=2, scale_=(RX, RY, RZ), R=rot_xyz(z=rng.uniform(0, 72)))
        shade(b, vs, "dc_hedge_light", "dc_hedge", "dc_hedge_dark", up=0.55, down=-0.35)
        for k in range(2):
            a = RAD(110 + 180 * k + rng.uniform(-12, 12))
            vs = b.ico((1.0 * math.cos(a), 0.95 * math.sin(a), 2.62), 0.78, "dc_hedge_light", sub=1,
                       scale_=(1.1, 1.0, 0.72), R=rot_xyz(z=rng.uniform(0, 72)))
            shade(b, vs, "dc_hedge_light", "dc_hedge", "dc_hedge", up=0.3, down=-0.3)
        n = 16
        for i in range(n):
            t = (i + 0.5) / n
            z = 0.5 + t * 2.55
            e = (z - C.z) / RZ
            f = math.sqrt(max(0.0, 1.0 - e * e))
            a = RAD(i * 137.5 + 15)
            d = V((math.cos(a) * f / RX, math.sin(a) * f / RY, e / RZ)).normalized()      # ellipsoid normal
            p = V((RX * f * math.cos(a), RY * f * math.sin(a), z)) + d * 0.1
            octa(lit, p, 0.21, "lit_warm", rz=0.26)

    # -------------------------------------------------------------- NEW: snow sled (along X, curl at +X)
    def b_snow_sled(S, rng):
        """wooden sled 5.5 long: two iron runners curling up at the front (+X), 4 struts, 3 slats, a front bar, a
        red pull rope looping onto the snow, two lumps of snow on the slats"""
        b = S.add("Base")
        X0 = -0.45
        for sy in (-1, 1):
            y = sy * 0.72
            pts = [(X0 - 2.2, y, 0.09), (X0 + 1.5, y, 0.09), (X0 + 2.1, y, 0.22), (X0 + 2.38, y, 0.56),
                   (X0 + 2.18, y, 0.9)]
            loft(b, pts, [0.09] * len(pts), "dc_iron", sides=4, up=(0, 1, 0), rot=45)
            for x in (-1.55, 0.95):
                slab(b, X0 + x - 0.09, X0 + x + 0.09, y - 0.07, y + 0.07, 0.15, 0.6, "dc_iron")
        for yc in (-0.52, 0.0, 0.52):
            slab(b, X0 - 2.05, X0 + 1.8, yc - 0.23, yc + 0.23, 0.6, 0.74, "dc_timber_dark", top="dc_timber")
        beam(b, (X0 + 2.18, -0.8, 0.9), (X0 + 2.18, 0.8, 0.9), 0.14, 0.14, "dc_timber_dark")
        rope = [(X0 + 2.2, -0.55, 0.86), (X0 + 2.85, -0.5, 0.38), (X0 + 3.4, 0.0, 0.06), (X0 + 2.85, 0.5, 0.38),
                (X0 + 2.2, 0.55, 0.86)]
        loft(b, rope, [0.06] * len(rope), "xm_red", sides=3)
        for c, s in (((X0 - 1.15, 0.12, 0.74), (0.95, 0.72, 0.26)), ((X0 + 0.75, -0.25, 0.74), (0.6, 0.5, 0.18))):
            vs = b.ico(c, 1.0, "wn_snow", sub=1, scale_=s, R=rot_xyz(z=rng.uniform(0, 72)))
            shade(b, vs, "wn_snow", "wn_snow", "wn_snow_shade", up=0.2, down=-0.2)

    # -------------------------------------------------------------- NEW: snow fort (front = +Y, convex side out)
    def b_snow_fort(S, rng):
        """low curved wall of snow blocks on a snow drift: 6 blocks below, 4 above (middle only), 2 crenels, so the
        ends are one block high; a pile of 6 snowballs behind the low right end"""
        b = S.add("Base")
        dome(b, (0, -0.2, 0), 3.35, 2.75, 0.26, "wn_snow", sides=8, rot=11)
        CY, R = -1.25, 3.0

        def block(a_deg, z0, h, L, D):
            a = RAD(a_deg + rng.uniform(-1.5, 1.5))
            P = V((R * math.cos(a), CY + R * math.sin(a), 0))
            M = Matrix.Translation(P) @ rot_xyz(z=a_deg + 90 + rng.uniform(-3, 3)).to_4x4()
            L += rng.uniform(-0.05, 0.05)
            slab(b, -L / 2, L / 2, -D / 2, D / 2, z0, z0 + h + rng.uniform(-0.04, 0.04), "wn_snow_deep",
                 top="wn_snow", M=M)
        step = 130.0 / 6
        for i in range(6):
            block(25 + step * (i + 0.5), 0.05, 0.68, 1.06, 0.82)
        for i in range(1, 5):
            block(25 + step * i, 0.74, 0.62, 1.04, 0.74)
        for i in (2, 4):
            block(25 + step * i - step / 2 + step * 0.0, 1.37, 0.55, 0.8, 0.66)
        balls = [((1.25, -0.75, 0.36), 0.36), ((1.95, -0.85, 0.36), 0.36), ((1.6, -1.35, 0.36), 0.36),
                 ((1.6, -0.98, 0.9), 0.34), ((0.7, -1.6, 0.3), 0.3), ((2.35, -1.55, 0.28), 0.28)]
        for c, r in balls:
            vs = b.ico(c, r, "wn_snow", sub=1, R=rot_xyz(z=rng.uniform(0, 72)))
            shade(b, vs, "wn_snow", "wn_snow", "wn_snow_shade", up=-0.1, down=-0.35)

    # -------------------------------------------------------------- REUSE (rebuilt): gift pile
    def parcel(b, x, y, z, w, d, h, mat, ribbon, rz=0.0):
        """as hac_santa_corner_v1.parcel (60 tris: box, two ribbon bands, a two-loop bow)"""
        R = rot_xyz(z=rz)
        b.box((x, y, z + h / 2), (w, d, h), mat, R)
        b.box((x, y, z + (h + 0.015) / 2), (w + 0.03, 0.12, h + 0.015), ribbon, R)
        b.box((x, y, z + (h + 0.015) / 2), (0.12, d + 0.03, h + 0.015), ribbon, R)
        for s in (-1, 1):
            b.box(V((x, y, z + h + 0.08)) + R @ V((s * 0.12, 0, 0)), (0.22, 0.08, 0.14), ribbon, R @ rot_xyz(y=s * 35))

    def gifts_a(b):          # = hac_santa_corner_v1.b_gifts_a (4 parcels)
        parcel(b, 0.0, 0.0, 0.0, 1.0, 0.9, 0.8, "xm_red", "xm_gold", rz=8)
        parcel(b, 0.05, 0.02, 0.8, 0.6, 0.6, 0.5, "xm_blue", "trim_white", rz=-20)
        parcel(b, 0.86, 0.32, 0.0, 0.7, 0.7, 0.6, "xm_green", "xm_red", rz=24)
        parcel(b, -0.78, 0.36, 0.0, 0.5, 0.48, 0.45, "flower_lilac", "xm_gold", rz=38)

    def gifts_b(b):          # = b_gifts_b (3 parcels)
        parcel(b, 0.0, 0.0, 0.0, 0.9, 0.72, 0.7, "xm_kraft", "xm_red", rz=0)
        parcel(b, -0.08, 0.04, 0.7, 0.58, 0.55, 0.55, "xm_red", "xm_green", rz=28)
        parcel(b, 0.78, 0.25, 0.0, 0.52, 0.5, 0.42, "xm_gold", "xm_red", rz=-18)

    def gifts_c(b):          # = b_gifts_c (2 parcels)
        parcel(b, -0.32, 0.0, 0.0, 0.62, 0.62, 0.92, "xm_green", "xm_gold", rz=10)
        parcel(b, 0.42, 0.08, 0.0, 0.7, 0.6, 0.45, "trim_white", "xm_red", rz=-22)

    GIFT_SCALE = 1.3

    def b_gift_pile(S, rng):
        """the three Santa-corner piles in ONE Base: A back left, B back right, C in front, each turned, then the
        heap scaled x1.3 and centred on the cell (9 parcels, 540 tris)"""
        b = S.add("Base")
        bm = b.bm
        for fn, (x, y, rz) in ((gifts_a, (-0.85, -0.35, 6)), (gifts_b, (1.05, -0.45, -24)),
                               (gifts_c, (0.05, 0.95, 32))):
            bm.verts.ensure_lookup_table()
            n0 = len(bm.verts)
            fn(b)
            bm.verts.ensure_lookup_table()
            new = [bm.verts[i] for i in range(n0, len(bm.verts))]
            bmesh.ops.transform(bm, matrix=Matrix.Translation(V((x, y, 0))) @ rot_xyz(z=rz).to_4x4(), verts=new)
        lo = [min(v.co[i] for v in bm.verts) for i in range(2)]
        hi = [max(v.co[i] for v in bm.verts) for i in range(2)]
        bmesh.ops.translate(bm, vec=V((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, 0)), verts=bm.verts)
        bmesh.ops.scale(bm, vec=(GIFT_SCALE,) * 3, verts=bm.verts)

    BUILD_FN = {"dc_string_lights": b_string_lights, "dc_lantern_stand": b_lantern_stand,
                "dc_twinkle_bush": b_twinkle_bush, "dc_snow_sled": b_snow_sled, "dc_snow_fort": b_snow_fort,
                "dc_gift_pile": b_gift_pile}
    assert set(BUILD_FN) == set(BUILT)

    # -------------------------------------------------------------- build / stats / export
    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        K.write_palette(K.PALETTE_PATH)
        mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
        sc = bpy.context.scene
        sc.name = "hac_decor_m14_b"
        info = {}
        for bid in BUILT:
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
                ob["hac_group"] = meta["group"]
                objs.append((ob, meta))
            info[bid] = objs
        return sc, info

    def stats(info):
        bpy.context.view_layer.update()
        out, ok = {}, True
        for bid in BUILT:
            ceiling = PIECE[bid][6]
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            for ob, meta in info[bid]:
                t, lo, hi = K._ob_stats(ob)
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
            reach = max(abs(LO[0]), abs(HI[0]), abs(LO[1]), abs(HI[1]))
            good = T <= ceiling and LO[2] >= -1e-6 and reach <= HALF_CELL
            ok = ok and good
            out[bid] = {"tris": T, "ceiling": ceiling, "reach": round(reach, 3), "bottom": round(LO[2], 3),
                        "size": [round(HI[0] - LO[0], 2), round(HI[2], 2), round(HI[1] - LO[1], 2)], "ok": good}
            print("[m14b] %-18s tris %4d/%4d (target %d) reach %.2f bottom %.2f size %s %s" % (
                bid, T, ceiling, PIECE[bid][5], reach, LO[2], out[bid]["size"], "OK" if good else "FAIL"))
        return out, ok

    def export(sc, info):
        objdir, fbxdir = os.path.join(EXPORT, "obj"), os.path.join(EXPORT, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        vl = sc.view_layers[0]
        build_info = {"format": "hac-decor-m14b-build/1", "generator": GENERATOR,
                      "kit": "art/blender/hac_suburban_kit.py", "kitVersion": K.KIT_VERSION,
                      "blender": bpy.app.version_string,
                      "palette": {"file": PALETTE_FILE, "size": [K.TEX, K.TEX], "columns": K.COLS,
                                  "column_px": K.COLW, "colours": K.palette_rows()}, "pieces": {}}
        for bid in BUILT:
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
            e = {"obj": "obj/%s.obj" % bid, "fbx": "fbx/%s.fbx" % bid, "objects": {}}
            for ob, meta in info[bid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in K.EMISSIVE for c in cols)
                assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                if emissive:
                    assert len(cols) == 1, (ob.name, "an emissive object must be one colour", cols)
                e["objects"][ob.name] = {"group": meta["group"], "emissive": emissive, "colours": cols}
            build_info["pieces"][bid] = e
            for ob in objs:
                ob.select_set(False, view_layer=vl)
        with open(os.path.join(EXPORT, BUILD_JSON), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(build_info, fh, indent=1)
            fh.write("\n")
        return build_info

    # ============================================================== renders (fresh file, everything read back from OBJ)
    def all_hex():
        """colour name -> (hex, emissive) from this set's palette and the three sets it sits beside"""
        out = {n: (h, e) for n, h, e in K.PALETTE}
        for rel in (("decor_v1", "manifest.json"), (SANTA, "manifest.json"), (WINTER, "manifest.json")):
            man = json.load(open(os.path.join(ART_EXPORT, *rel), encoding="utf-8"))
            for c in man["palette"]:
                h = c["hex"].lstrip("#")
                assert out.get(c["name"], (h,))[0].upper() == h.upper(), ("palette clash", c["name"])
                out[c["name"]] = (h, c["emissive"])
        return out

    HEX = {}
    RMATS = {}

    def lin(h):
        return tuple(K._srgb_to_lin(v) for v in K.hex_rgb(h))

    def rmat(name):
        if name in RMATS:
            return RMATS[name]
        h, emis = HEX[name]
        m = bpy.data.materials.new("r_" + name)
        m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value = (*lin(h), 1.0)
        bs.inputs["Roughness"].default_value = 0.8
        if "Specular IOR Level" in bs.inputs:
            bs.inputs["Specular IOR Level"].default_value = 0.2
        if emis:
            bs.inputs["Emission Color"].default_value = (*lin(h), 1.0)
            bs.inputs["Emission Strength"].default_value = 1.2
        RMATS[name] = m
        return m

    def set_emit(strength):
        for name, m in RMATS.items():
            if HEX[name][1]:
                m.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"].default_value = strength

    TEMPL = {}            # obj path -> {object name: object} (kept in an unlinked collection)
    HOLD = None

    def load_obj(path):
        global HOLD
        if path in TEMPL:
            return TEMPL[path]
        if HOLD is None:
            HOLD = bpy.data.collections.new("hold")
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        out = {}
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            HOLD.objects.link(o)
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix.Identity(4)
            for i, slot in enumerate(o.data.materials):
                o.data.materials[i] = rmat(slot.name.split(".")[0])
            for p in o.data.polygons:
                p.use_smooth = False
            out[o.name.split(".")[0]] = o
        TEMPL[path] = out
        return out

    def view_of(key):
        """what to draw for a key: [(obj path, object names or None = all)], scale"""
        if key in REF:
            r = REF[key]
            return [(os.path.join(ART_EXPORT, r["set"], "obj", r["src"] + ".obj"), None)], PIECE[key][7]
        if key in PIECE:
            return [(os.path.join(EXPORT, "obj", key + ".obj"), None)], PIECE[key][7]
        if key.startswith("dc_"):           # decor_v1
            return [(os.path.join(ART_EXPORT, "decor_v1", "obj", key + ".obj"), None)], 1.0
        if key.startswith("sc_"):
            return [(os.path.join(ART_EXPORT, SANTA, "obj", key + ".obj"), None)], 1.0
        if key.startswith("wn_"):
            return [(os.path.join(ART_EXPORT, WINTER, "obj", key + ".obj"), None)], 1.0
        raise KeyError(key)

    def place(sc, key, x, y, rz=0.0, scale=None):
        srcs, s = view_of(key)
        s = scale if scale is not None else s
        emp = bpy.data.objects.new("inst_" + key, None)
        emp.location = (x, y, 0)
        emp.rotation_euler = (0, 0, RAD(rz))
        emp.scale = (s, s, s)
        sc.collection.objects.link(emp)
        for path, names in srcs:
            for n, o in load_obj(path).items():
                if names and n not in names:
                    continue
                c = o.copy()
                c.parent = emp
                sc.collection.objects.link(c)
        return emp

    def flatm(name, h, emit=False):
        return K.flat_material(name, lin(h), emit=emit)

    def box_obj(sc, c, size, mat, name="aux"):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=K.trs(c, None, size))
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)
        return ob

    def snow_floor(sc, n=3, cell=8.0, cells=()):
        """snow plot: n x n 8-stud cells (faint checker), and a dark outline of the 7.6-stud decor cell around each
        (x, y) in `cells`"""
        floor = [o for o in sc.collection.objects if o.name.startswith(sc.name + "_floor")][0]
        floor.data.materials[0] = flatm("g_snow_out", "E6ECF3")
        me = bpy.data.meshes.new("plot")
        verts, faces, mi = [], [], []
        h = n * cell / 2
        for i in range(n):
            for j in range(n):
                x0, y0 = -h + i * cell, -h + j * cell
                k = len(verts)
                verts += [(x0 + 0.06, y0 + 0.06, 0.0), (x0 + cell - 0.06, y0 + 0.06, 0.0),
                          (x0 + cell - 0.06, y0 + cell - 0.06, 0.0), (x0 + 0.06, y0 + cell - 0.06, 0.0)]
                faces.append((k, k + 1, k + 2, k + 3))
                mi.append((i + j) % 2)
        k = len(verts)
        verts += [(-h, -h, -0.01), (h, -h, -0.01), (h, h, -0.01), (-h, h, -0.01)]
        faces.append((k, k + 1, k + 2, k + 3))
        mi.append(2)
        me.from_pydata(verts, [], faces)
        for m in (flatm("g_snow_a", "E2E9F2"), flatm("g_snow_b", "D8E1EC"), flatm("g_snow_line", "B7C6D8")):
            me.materials.append(m)
        for p, m in zip(me.polygons, mi):
            p.material_index = m
        sc.collection.objects.link(bpy.data.objects.new("plot", me))
        om = flatm("g_outline", "3A5684")
        for cx, cy in cells:
            for a, b_, sx, sy in ((cx, cy - HALF_CELL, 7.68, 0.08), (cx, cy + HALF_CELL, 7.68, 0.08),
                                  (cx - HALF_CELL, cy, 0.08, 7.68), (cx + HALF_CELL, cy, 0.08, 7.68)):
                box_obj(sc, (a, b_, 0.012), (sx, sy, 0.024), om, "outline")

    def avatar(sc, x, y, rz=0.0, col="7F93B4"):
        """5-stud blocky avatar proxy (default Roblox avatar height), not exported (= hac_decor_v1.avatar)"""
        emp = bpy.data.objects.new("avatar", None)
        emp.location = (x, y, 0)
        emp.rotation_euler = (0, 0, RAD(rz))
        sc.collection.objects.link(emp)
        parts = [((-0.5, 0, 1.0), (0.9, 0.9, 2.0), "5A6578"), ((0.5, 0, 1.0), (0.9, 0.9, 2.0), "5A6578"),
                 ((0, 0, 3.0), (2.0, 1.0, 2.0), col), ((-1.5, 0, 3.0), (0.9, 0.9, 2.0), col),
                 ((1.5, 0, 3.0), (0.9, 0.9, 2.0), col), ((0, 0, 4.55), (1.1, 1.1, 1.1), "E9C29C")]
        for c, s, h in parts:
            ob = box_obj(sc, c, s, flatm("av_" + h, h), "av")
            ob.parent = emp

    def scene(name, res, night):
        sc = K.new_render_scene(name, res, night=night)
        sc.eevee.taa_render_samples = 32
        set_emit(5.0 if night else 1.2)
        return sc

    def render_piece(path, keys, night=False, avatar_at=(-5.4, 0.6), dist=22.0, elev=30.0, az=-38.0, tz=2.8,
                     res=(1100, 950)):
        """keys = [(key, x, y, rz)] in the centre cell; same camera for every piece = same scale on screen"""
        sc = scene("r_piece", res, night)
        snow_floor(sc, n=3, cells=[(0.0, 0.0)])
        for key, x, y, rz in keys:
            place(sc, key, x, y, rz)
        if avatar_at:
            avatar(sc, *avatar_at)
        K.persp_camera(sc, (0, 0, tz), dist, elev, az, lens=50)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    LINEUP_ROWS = [
        ("existing", ["dc_flowerbed", "dc_hedge", "dc_bench", "dc_lamp_post", "path"]),
        ("lights", ["dc_candy_lamp", "dc_fire_bowl", "dc_string_lights", "dc_lantern_stand", "dc_twinkle_bush"]),
        ("winter", ["dc_snowman", "dc_festive_tree", "dc_gift_pile", "dc_snow_sled", "dc_snow_fort"]),
    ]

    def lineup(path, night):
        sc = scene("r_lineup", (2400, 1500), night)
        cells = []
        for j, (row, keys) in enumerate(LINEUP_ROWS):
            y = -8.0 + 8.0 * j
            for i, key in enumerate(keys):
                x = 16.0 - 8.0 * i                      # camera on +Y: image left = world +X
                cells.append((x, y))
                if key == "path":                       # BuildWorld's primitive stand-in (7.6 x 0.15 x 7.6 stones)
                    box_obj(sc, (x, y, 0.075), (7.6, 7.6, 0.15), flatm("path_stones", "D6CCBA"), "path")
                else:
                    place(sc, key, x, y)
        snow_floor(sc, n=7, cells=cells)
        avatar(sc, -24.0, 0.0)
        avatar(sc, -24.0, 8.0)
        K.persp_camera(sc, (-3.0, 1.5, 1.5), 74.0, 34.0, -8.0, lens=50)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)

    BEFORE = {   # REUSE piece -> how it is on disk (scale 1)
        "dc_candy_lamp": [("sc_lamp", 0.0, 0.0, 0.0)],
        "dc_fire_bowl": [("sc_brazier", 0.0, 0.0, 0.0)],
        "dc_snowman": [("wn_snowman", 0.0, 0.0, 0.0)],
        "dc_festive_tree": [("sc_tree", 0.0, 0.0, 0.0)],
        "dc_gift_pile": [("sc_gifts_a", -1.9, -1.4, 0.0), ("sc_gifts_b", 1.9, -1.1, 0.0), ("sc_gifts_c", 0.0, 1.6, 0.0)],
    }
    LIT = {"dc_candy_lamp", "dc_fire_bowl", "dc_string_lights", "dc_lantern_stand", "dc_twinkle_bush",
           "dc_festive_tree"}

    def renders():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        HEX.update(all_hex())
        RMATS.clear()
        TEMPL.clear()
        os.makedirs(RAW, exist_ok=True)
        out = []
        for p in PIECES:
            bid = p[0]
            out.append(render_piece(os.path.join(RAW, "%s_day.png" % bid), [(bid, 0, 0, 0)]))
            if bid in LIT:
                out.append(render_piece(os.path.join(RAW, "%s_night.png" % bid), [(bid, 0, 0, 0)], night=True))
        for bid, keys in BEFORE.items():
            out.append(render_piece(os.path.join(RAW, "%s_before_day.png" % bid), keys))
            if bid in LIT:
                out.append(render_piece(os.path.join(RAW, "%s_before_night.png" % bid), keys, night=True))
        # string lights in a row of three (the row read)
        out.append(render_piece(os.path.join(RAW, "dc_string_lights_row_night.png"),
                                [("dc_string_lights", 8.0, 0, 0), ("dc_string_lights", 0, 0, 0),
                                 ("dc_string_lights", -8.0, 0, 0)], night=True, avatar_at=(0.0, -3.0), dist=34.0,
                                tz=2.5, res=(1500, 900)))
        out.append(render_piece(os.path.join(RAW, "dc_string_lights_row_day.png"),
                                [("dc_string_lights", 8.0, 0, 0), ("dc_string_lights", 0, 0, 0),
                                 ("dc_string_lights", -8.0, 0, 0)], avatar_at=(0.0, -3.0), dist=34.0, tz=2.5,
                                res=(1500, 900)))
        lineup(os.path.join(RAW, "lineup_day.png"), False)
        lineup(os.path.join(RAW, "lineup_night.png"), True)
        return out

    def main(mode):
        if mode in ("stats", "all"):
            sc, info = build()
            st, ok = stats(info)
            assert ok, "a piece is over its ceiling / outside the cell / below ground"
            if mode == "stats":
                return st
            export(sc, info)
            convert()
        return renders()


# ================================================================== converter + manifest (Blender AND plain Python)
def _src_object(set_name, src_name):
    man = json.load(open(os.path.join(ART_EXPORT, set_name, "manifest.json"), encoding="utf-8"))
    pieces = man.get("pieces") or man.get("buildings")
    for b in pieces.values():
        if src_name in b["objects"]:
            return b["objects"][src_name]
    raise KeyError(src_name)


def _r(v):
    return [round(x, 3) for x in v]


def convert():
    """OBJ -> .mesh v2.00 for the built pieces (self-checked), entries for the referenced pieces, manifest.json and
    studio/DecorManifestM14B.luau"""
    base = K._load_rbx_tool()
    build = json.load(open(os.path.join(EXPORT, BUILD_JSON), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    rbx = os.path.join(EXPORT, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh"):
            os.remove(os.path.join(rbx, old))
    man = {"format": FORMAT, "theme": "decor", "set": SET,
           "generator": "%s + %s (read-only, re-pointed) (Blender %s)" % (build["generator"], build["kit"],
                                                                           build["blender"]),
           "axes": ("Roblox axes, studs: +Y up; origin = base centre at ground level; front = -Z (Blender +Y); every "
                    "mesh's vertices are stored relative to the piece origin (1 x 1 x 1 holder parts at the origin)"),
           "scaleRule": ("piece.scale is uniform: SpecialMesh.Scale = (s, s, s) on every mesh part of the piece; "
                         "bbox / size are the meshes as stored, scaledBbox / scaledSize = x s (use them for the "
                         "Collider and ArtSize)"),
           "lightRule": ("objects in group stage1_lights go under a child Model named stage1_lights of the decor "
                         "model (Neon, own colour, no texture, no shadow, attribute Emissive = true), exactly like "
                         "dc_lamp_post: SNOW.landLight / World.registerLights light them at night"),
           "cell": {"edge": 2 * HALF_CELL, "note": "every scaledBbox stays within x, z in [-3.8, 3.8]"},
           "mesh_id_prefix": MESH_PREFIX, "texture": MESH_PREFIX + PALETTE_FILE, "vertex_size": 36,
           "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                       for c in build["palette"]["colours"]],
           "order": [p[0] for p in PIECES], "pieces": {}}
    total = 0
    for bid, did, name, group, art, target, ceiling, s in PIECES:
        out = {"name": name, "decorId": did, "folder": "Decor", "template": did, "shopGroup": group, "art": art,
               "target": target, "ceiling": ceiling, "budget": ceiling, "castShadow": True, "scale": s, "objects": {}}
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        if bid in REF:
            r = REF[bid]
            out["reuseOf"] = "art/export/%s/rbxmesh/%s_*.mesh" % (r["set"], r["src"])
            out["change"] = r["change"]
            for oname, src, grp in r["objects"]:
                so = _src_object(r["set"], src)
                path = os.path.join(ART_EXPORT, r["set"], "rbxmesh", src + ".mesh")
                info = base.check_mesh(path)
                assert info["faces"] == so["tris"], (bid, src)
                emissive = so["emissive"]
                assert (grp == "stage1_lights") <= emissive, (bid, src, "light part must be emissive")
                out["objects"][oname] = {"mesh": src + ".mesh", "prefix": "rbxasset://HAC/%s/" % r["set"],
                                         "texture": "rbxasset://HAC/%s/%s" % (r["set"], r["palette"]),
                                         "source": "art/export/%s/rbxmesh/%s.mesh" % (r["set"], src), "group": grp,
                                         "tris": info["faces"], "verts": info["verts"],
                                         "bbox": [info["bbox_min"], info["bbox_max"]], "size": info["size"],
                                         "pivot": [0, 0, 0], "emissive": emissive, "colours": so["colours"],
                                         "color": so["color"]}
                LO = [min(a, c) for a, c in zip(LO, info["bbox_min"])]
                HI = [max(a, c) for a, c in zip(HI, info["bbox_max"])]
                tot += info["faces"]
        else:
            e = build["pieces"][bid]
            if art.startswith("REUSE"):
                out["reuseOf"] = "art/blender/hac_santa_corner_v1.py b_gifts_a / b_gifts_b / b_gifts_c (rebuilt)"
                out["change"] = ("the three gift-pile builders rebuilt into ONE Base mesh in this set (9 parcels, "
                                 "x1.3, centred), replacing three meshes that would overlap at the origin")
            objects, _, V_, T_, N_ = base.read_obj(os.path.join(EXPORT, e["obj"]))
            by_name = {n: f for n, f in objects if f}
            assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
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
                assert K.signed_volume(path) > 0, (oname, "inward winding")
                uvs, rfaces = K.read_mesh_uvs(path)
                assert {int(uvs[i][0] * ncols) for f in rfaces for i in f} == {pal[m]["column"] for _, m in faces}
                hx = pal[meta["colours"][0]]["hex"].lstrip("#")
                out["objects"][oname] = {"mesh": oname + ".mesh", "prefix": MESH_PREFIX,
                                         "texture": MESH_PREFIX + PALETTE_FILE, "group": meta["group"],
                                         "tris": info["faces"], "verts": info["verts"],
                                         "bbox": [info["bbox_min"], info["bbox_max"]], "size": info["size"],
                                         "pivot": [0, 0, 0], "emissive": meta["emissive"], "colours": meta["colours"],
                                         "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)]}
                LO = [min(a, c) for a, c in zip(LO, info["bbox_min"])]
                HI = [max(a, c) for a, c in zip(HI, info["bbox_max"])]
                tot += info["faces"]
        lights = [n for n, o in out["objects"].items() if o["group"] == "stage1_lights"]
        out.update({"tris": tot, "parts": len(out["objects"]), "lightParts": lights,
                    "bbox": [_r(LO), _r(HI)], "size": _r([h - l for l, h in zip(LO, HI)]),
                    "scaledBbox": [_r([v * s for v in LO]), _r([v * s for v in HI])],
                    "scaledSize": _r([(h - l) * s for l, h in zip(LO, HI)])})
        man["pieces"][bid] = out
        total += tot
        print("  %-18s %-16s tris %4d/%4d parts %d lights %s scaled size %s" % (
            bid, art, tot, ceiling, out["parts"], lights, out["scaledSize"]))
    man["totalTris"] = total
    with open(os.path.join(EXPORT, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_decor_m14_b.py from art/export/decor_m14_b/manifest.json (M14 Part 4, "
                 "DA2: lights + winter decorations). Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return man


def check():
    """re-read every .mesh in the manifest (own and referenced) and re-assert tris, ceilings, cell, ground, lights,
    winding / UVs of the own meshes, and that the Luau manifest is in sync"""
    base = K._load_rbx_tool()
    man = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert man["format"] == FORMAT and man["order"] == [p[0] for p in PIECES]
    n, total = 0, 0
    for bid, b in man["pieces"].items():
        tot = 0
        for oname, o in b["objects"].items():
            setdir = o["prefix"].rstrip("/").split("/")[-1]
            p = os.path.join(ART_EXPORT, setdir, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (bid, oname)
            if setdir == SET:
                assert K.signed_volume(p) > 0, (bid, oname)
                uvs, faces = K.read_mesh_uvs(p)
                assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}
            if o["group"] == "stage1_lights":
                assert o["emissive"] and len(o["colours"]) == 1, (bid, oname)
            tot += info["faces"]
            n += 1
        assert tot == b["tris"] <= b["ceiling"], (bid, tot)
        lo, hi = b["scaledBbox"]
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) <= HALF_CELL + 1e-3, (bid, "outside the cell")
        assert lo[1] >= -SINK_OK, (bid, "too deep below ground", lo[1])
        if b["shopGroup"] == "lights":
            assert b["lightParts"], (bid, "a light piece needs a stage1_lights part")
        total += tot
    assert total == man["totalTris"]
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    assert json.loads(luau[luau.index("[==[") + 4: luau.rindex("]==]")]) == man, "DecorManifestM14B.luau out of sync"
    print("[m14b] check OK: %d meshes (own + referenced), %d tris in 10 pieces, manifest + Luau in sync" % (n, total))
    return n


# ================================================================== evidence sheets (plain Python + PIL)
def sheets():
    from PIL import Image, ImageDraw, ImageFont
    man = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    try:
        font = ImageFont.truetype("arial.ttf", 22)
        big = ImageFont.truetype("arialbd.ttf", 30)
    except OSError:
        font = big = ImageFont.load_default()

    def tile(path, w, caption):
        im = Image.open(path).convert("RGB")
        im = im.resize((w, int(im.height * w / im.width)))
        out = Image.new("RGB", (w, im.height + 64), (245, 247, 250))
        out.paste(im, (0, 0))
        d = ImageDraw.Draw(out)
        for k, line in enumerate(caption.split("\n")[:2]):
            d.text((10, im.height + 6 + 28 * k), line, fill=(30, 40, 60), font=font)
        return out

    def grid(tiles, cols, title, path):
        w, h = tiles[0].width, max(t.height for t in tiles)
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * w + (cols + 1) * 12, rows * h + (rows + 1) * 12 + 56), (225, 230, 238))
        ImageDraw.Draw(sheet).text((14, 12), title, fill=(20, 30, 50), font=big)
        for i, t in enumerate(tiles):
            sheet.paste(t, (12 + (i % cols) * (w + 12), 56 + 12 + (i // cols) * (h + 12)))
        sheet.save(path)
        print("[m14b] sheet", path)

    def cap(bid):
        b = man["pieces"][bid]
        sz = b["scaledSize"]
        return "%s  (%s, %s)\n%d tris / target %d  |  %.1f x %.1f x %.1f studs  |  scale %g" % (
            b["name"], b["decorId"], b["art"], b["tris"], b["target"], sz[0], sz[1], sz[2], b["scale"])
    W = 560
    grid([tile(os.path.join(RAW, "%s_day.png" % p[0]), W, cap(p[0])) for p in PIECES], 5,
         "DA2 decorations by day: lights (top) and winter (bottom); outline = the 7.6-stud cell, figure = 5 studs",
         os.path.join(EVID, "DA2_pieces_day.png"))
    lit = [p[0] for p in PIECES if os.path.exists(os.path.join(RAW, "%s_night.png" % p[0]))]
    grid([tile(os.path.join(RAW, "%s_night.png" % b), W, cap(b) + "") for b in lit], 3,
         "DA2 light pieces by night: the stage1_lights parts glowing (Blender emission, not Roblox Neon)",
         os.path.join(EVID, "DA2_lights_night.png"))
    tiles = []
    for bid in ("dc_candy_lamp", "dc_fire_bowl", "dc_festive_tree", "dc_snowman", "dc_gift_pile"):
        b = man["pieces"][bid]
        src = ("sc_gifts_a + b + c (3 meshes)" if bid == "dc_gift_pile"
               else b["reuseOf"].split("/")[-1].replace("_*.mesh", ""))
        tiles.append(tile(os.path.join(RAW, "%s_before_day.png" % bid), 420, "BEFORE: %s\nas on disk (scale 1)" % src))
        tiles.append(tile(os.path.join(RAW, "%s_day.png" % bid), 420, "AFTER: %s\nscale %g, %d tris, lights %d" % (
            b["decorId"], b["scale"], b["tris"], len(b["lightParts"]))))
        for when in ("before", "after"):
            p = os.path.join(RAW, ("%s_before_night.png" if when == "before" else "%s_night.png") % bid)
            if os.path.exists(p):
                tiles.append(tile(p, 420, "%s, night" % when.upper()))
            else:
                tiles.append(Image.new("RGB", (420, tiles[-1].height), (225, 230, 238)))
    grid(tiles, 4, "DA2 REUSE pieces: before (as on disk) | after (this set), day | night",
         os.path.join(EVID, "DA2_reuse_before_after.png"))
    for when in ("day", "night"):
        im = Image.open(os.path.join(RAW, "lineup_%s.png" % when)).convert("RGB")
        out = Image.new("RGB", (im.width, im.height + 70), (245, 247, 250))
        out.paste(im, (0, 70))
        ImageDraw.Draw(out).text((16, 18), "DA2 lineup (%s), same scale, 8-stud cells, 7.6 outlines. Back row: existing "
                                 "flowerbed, hedge, bench, lamp post, path (stand-in).\nMiddle: candy lamp, fire bowl, "
                                 "string lights, lantern stand, twinkle bush. Front: snowman, festive tree, gift pile, "
                                 "snow sled, snow fort (left to right)." % when, fill=(20, 30, 50), font=font)
        out.save(os.path.join(EVID, "DA2_lineup_%s.png" % when))
    for when in ("day", "night"):
        p = os.path.join(RAW, "dc_string_lights_row_%s.png" % when)
        Image.open(p).convert("RGB").save(os.path.join(EVID, "DA2_string_lights_row_%s.png" % when))


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        RESULT = main(_argv[0] if _argv else "stats")
        print("[m14b] RESULT", json.dumps(RESULT, default=str)[:2000])
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        elif "--sheets" in sys.argv:
            sheets()
        else:
            print(__doc__)
