"""Hatch a City - Seaside Boardwalk v1 (the top egg, 8 buildings). Replaces the PLACEHOLDER models of
studio/BuildPlaceholders.luau with real local art. Catalog: docs/CATALOG_8EGGS.md + src/shared/Buildings.luau.
Notes: docs/SEASIDE_ART.md.

  ss_beach_hut         Striped Beach Hut      Home   Rare       striped hut on stilts, wide deck, coral gable
  ss_shell_shop        Seashell Shop          Shop   Rare       spiral seashell (shrinking whorls), counter + awning
  ss_boathouse         Blue Boathouse         Home   Legendary  tall blue boathouse on piles, boat slip, flag
  ss_tide_pool_park    Tide Pool Park         Green  Legendary  rock pools, palm, tall lifeguard tower
  ss_carousel_pier     Carousel Pier          Shop   Mythic     pier deck + two-tier striped carousel, flag   (generic `mythic`)
  ss_kite_dunes        Kite Hill Dunes        Green  Mythic     dunes, striped mast, four kites, glowing top  (generic `mythic`)
  ss_ferris_wheel      Sunset Ferris Wheel    Shop   Celestial  boardwalk pavilion + raised Ferris wheel, star (generic `celestial`)
  ss_coral_lighthouse  Coral Star Lighthouse  Home   Celestial  coral/white lighthouse, lit lantern, gold star (generic `celestial`)

Same pipeline as the Suburban set: the SHARED kit art/blender/hac_suburban_kit.py is imported READ-ONLY and only
re-pointed at runtime (never edited): its palette is extended with seaside colours (the 39 suburban columns are kept in
place, 21 seaside columns appended) and written as art/export/seaside_v1/hac_seaside_palette.png; mesh prefix
rbxasset://HAC/seaside_v1/; Celestial envelope 27 / 4,200 tris (docs/THEMES_PASS.md section 2/3).
Front = Blender +Y (Roblox -Z), origin bottom centre, design studs at FOOT 7.4, footprint <= 7.4.

The four Mythic / Celestial buildings use the GENERIC signatures `mythic` / `celestial`; they deliberately export NO
Anim parts: src/client/Signature.luau plays the whole-model rise only when a model has no Anim parts (an Anim part
without a data track stays at rest, i.e. nothing would move). See docs/SEASIDE_ART.md section 4.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_seaside_v1.py -- <mode> [tag]
Modes: lineup [tag]   build + stats + line-up renders (iteration)
       close [ids]    build + perspective close-ups
       all            build, export OBJ/FBX, convert .mesh v2.00, manifest + studio/SeasideManifest.luau, renders, .blend
Plain Python 3:
  python art/blender/hac_seaside_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs
"""
import os, sys, json, math, random

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "seaside_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "suburban")
BLEND = os.path.join(HERE, "hac_seaside_v1.blend")
LUAU = os.path.join(PROJ, "studio", "SeasideManifest.luau")
BUILD_JSON = "seaside_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_seaside_palette.png"
MESH_PREFIX = "rbxasset://HAC/seaside_v1/"
FORMAT = "hac-seaside-v1/1"

# ------------------------------------------------------------------ palette: suburban columns 0..38 + seaside 39..
SEASIDE_COLOURS = [
    ("sand",          "F3DFAE", False),   # beach, dunes
    ("sand_dark",     "DDC48E", False),   # dune shade, wet sand
    ("sea",           "5CC6CF", False),   # water plates, pools
    ("sea_deep",      "3A9DB5", False),
    ("aqua",          "7ED8D0", False),   # aqua stripes
    ("coral",         "F4755E", False),   # coral accents, roofs, stripes
    ("coral_dark",    "D9574A", False),
    ("plank",         "CDA57A", False),   # boardwalk planks
    ("plank_grey",    "B3A592", False),   # weathered planks
    ("navy",          "2F4C7E", False),
    ("sky_blue",      "79B9E8", False),   # boathouse boards
    ("sunny",         "FFD447", False),   # umbrella, star, gold poles
    ("shell_pink",    "F6BDB8", False),
    ("shell_cream",   "FCEBD6", False),
    ("rock",          "9496A3", False),
    ("rock_dark",     "707384", False),
    ("dune_grass",    "9CC45C", False),
    ("kite_red",      "E9505E", False),
    ("kite_purple",   "9C7CE3", False),
    ("rope",          "DDBE8E", False),
    ("gold",          "F2B43A", False),
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + SEASIDE_COLOURS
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
    # id, name, family, rarity, signature, max height (src/shared/Buildings.luau maxHeight)
    ("ss_beach_hut", "Striped Beach Hut", "Home", "Rare", None, 11.0),
    ("ss_shell_shop", "Seashell Shop", "Shop", "Rare", None, 11.0),
    ("ss_boathouse", "Blue Boathouse", "Home", "Legendary", None, 15.0),
    ("ss_tide_pool_park", "Tide Pool Park", "Green", "Legendary", None, 15.0),
    ("ss_carousel_pier", "Carousel Pier", "Shop", "Mythic", "mythic", 19.0),
    ("ss_kite_dunes", "Kite Hill Dunes", "Green", "Mythic", "mythic", 19.0),
    ("ss_ferris_wheel", "Sunset Ferris Wheel", "Shop", "Celestial", "celestial", 27.0),
    ("ss_coral_lighthouse", "Coral Star Lighthouse", "Home", "Celestial", "celestial", 27.0),
]
IDS = [b[0] for b in BUILDINGS]
# height bands inside the envelope (Suburban rulings: Rare 8.5-10, Legendary 12-14.5, Mythic 17-18; Celestial 19-26)
BANDS = {"Rare": (8.5, 10.0), "Legendary": (12.0, 14.5), "Mythic": (17.0, 18.5), "Celestial": (19.0, 26.0)}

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

    # -------------------------------------------------------------- local helpers (seaside pieces)
    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1 (any direction), cross-section w x h"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        L = d.length
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (L, w, h), mat, R)

    def stripe_cyl(b, base, r0, r1, h, mats, sides=12, rot=0.0, top=None, bottom=None, sx=1.0, sy=1.0):
        bx, by, bz = base
        A = [Vector((bx + x * sx, by + y * sy, bz)) for x, y in K.ngon_pts(0, 0, r0, sides, rot)]
        B = [Vector((bx + x * sx, by + y * sy, bz + h)) for x, y in K.ngon_pts(0, 0, r1, sides, rot)]
        side = [mats[i % len(mats)] for i in range(sides)]
        return b.ring_solid(A, B, mats[0], side_mats=side, cap_a=bottom or mats[0], cap_b=top or mats[0])

    def stripe_cone(b, base, r, h, mats, sides=12, rot=0.0, under=None):
        bm = b.bm
        bx, by, bz = base
        ring = [bm.verts.new((bx + x, by + y, bz)) for x, y in K.ngon_pts(0, 0, r, sides, rot)]
        apex = bm.verts.new((bx, by, bz + h))
        b._face(list(reversed(ring)), under or mats[0])
        for i in range(sides):
            b._face((ring[i], ring[(i + 1) % sides], apex), mats[i % len(mats)])

    def banded_tower(b, cx, cy, z0, z1, r0, r1, mats, n, sides=10):
        """tapered tower in n horizontal bands of alternating colours; returns radius at height z"""
        for i in range(n):
            za, zb = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            ra, rb = r0 + (r1 - r0) * i / n, r0 + (r1 - r0) * (i + 1) / n
            b.cyl((cx, cy, za), ra, zb - za, mats[i % len(mats)], sides=sides, r2=rb)

    def star(b, c, r, t, mat, inner=0.45, R=None):
        """5-point star slab standing up, facing +Y (front)"""
        poly = []
        for i in range(10):
            a = math.radians(90 + 36 * i)
            rr = r if i % 2 == 0 else r * inner
            poly.append((rr * math.cos(a), rr * math.sin(a)))
        M = Matrix.Translation(Vector(c)) @ (R if R is not None else rot_xyz(x=90)).to_4x4()
        vs = b.prism(poly, -t / 2, t / 2, mat, M)
        caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
        bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def deck(b, x0, x1, y0, y1, z, t=0.14, n=8, mats=("plank", "plank_grey", "plank"), axis="x"):
        """plank deck top at z: n boards running along `axis`, tiny gaps"""
        if axis == "x":
            w = (y1 - y0) / n
            for i in range(n):
                b.bounds(x0, x1, y0 + w * i + 0.02, y0 + w * (i + 1) - 0.02, z - t, z, mats[i % len(mats)])
        else:
            w = (x1 - x0) / n
            for i in range(n):
                b.bounds(x0 + w * i + 0.02, x0 + w * (i + 1) - 0.02, y0, y1, z - t, z, mats[i % len(mats)])

    def piles(b, pts, z0, z1, r=0.13, mat="wood_dark"):
        for x, y in pts:
            b.cyl((x, y, z0), r, z1 - z0, mat, sides=6)

    def rail_run(b, p0, p1, z, h=0.6, n=3, post="trim_white", top="trim_white", t=0.08):
        """posts + top rail between two points at deck height z"""
        p0, p1 = Vector((p0[0], p0[1], z)), Vector((p1[0], p1[1], z))
        for i in range(n + 1):
            p = p0.lerp(p1, i / n)
            b.box((p.x, p.y, z + h / 2), (t, t, h), post)
        beam(b, p0 + Vector((0, 0, h)), p1 + Vector((0, 0, h)), t + 0.02, 0.08, top)
        beam(b, p0 + Vector((0, 0, h * 0.5)), p1 + Vector((0, 0, h * 0.5)), 0.05, 0.05, top)

    def stripes(b, side, dist, C, u0, u1, v0, v1, n, mat, w=0.26, skip=()):
        R, at = facade(side, dist, C)
        for i in range(n):
            u = u0 + (u1 - u0) * (i + 0.5) / n
            if any(a <= u <= c for a, c in skip):
                continue
            b.box(at(u, 0.03, (v0 + v1) / 2), (w, 0.07, v1 - v0), mat, R)

    def life_ring(b, side, dist, C, u, v, r=0.36, mats=("coral", "trim_white")):
        R, at = facade(side, dist, C)
        n = 8
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            p0 = at(u + r * math.cos(a0), 0.08, v + r * math.sin(a0))
            p1 = at(u + r * math.cos(a1), 0.08, v + r * math.sin(a1))
            beam(b, p0, p1, 0.16, 0.16, mats[i % 2])

    def umbrella(b, x, y, z, h=1.9, r=1.0, mats=("sunny", "trim_white"), pole="trim_white", sides=8, tilt=0.0):
        b.cyl((x, y, z), 0.05, h, pole, sides=4)
        stripe_cone(b, (x, y, z + h - 0.35), r, 0.5, mats, sides=sides, under=mats[1])
        b.ico((x, y, z + h + 0.18), 0.08, mats[0], sub=1)

    def palm(b, x, y, z, h=6.0, lean=(0.35, -0.2), fronds=7, L=1.6):
        n = 4
        pts = []
        for i in range(n + 1):
            f = i / n
            pts.append(Vector((x + lean[0] * f * f * h / 6, y + lean[1] * f * f * h / 6, z + h * f)))
        for i in range(n):
            r = 0.2 - 0.03 * i
            b.cyl(pts[i], r, (pts[i + 1] - pts[i]).length + 0.05, "wood_dark" if i % 2 else "porch_wood", sides=6,
                  r2=r - 0.03)
        top = pts[-1]
        for k in range(fronds):
            a = math.radians(360 * k / fronds + 15)
            d = Vector((math.cos(a), math.sin(a), 0))
            mid = top + d * (L * 0.55) + Vector((0, 0, 0.25))
            tip = top + d * L + Vector((0, 0, -0.55))
            beam(b, top, mid, 0.42, 0.07, "hedge")
            beam(b, mid, tip, 0.3, 0.07, "leaf_dark" if k % 2 else "hedge")
        for k in range(3):
            a = math.radians(120 * k)
            b.ico(top + Vector((0.18 * math.cos(a), 0.18 * math.sin(a), -0.15)), 0.12, "wood_dark", sub=1)
        return top.z

    def rock(b, x, y, r, mat="rock", sz=0.7, seed=0):
        rnd = random.Random(seed)
        b.ico((x, y, r * sz + 0.005), r, mat, sub=1, scale_=(1 + rnd.uniform(-0.15, 0.2), 1 + rnd.uniform(-0.15, 0.2), sz),
              R=rot_xyz(z=rnd.uniform(0, 70)), under="rock_dark")

    def grass_tuft(b, x, y, z=G, s=1.0, mat="dune_grass"):
        for i, (dx, dy, hh) in enumerate(((0, 0, 0.55), (0.12, 0.06, 0.4), (-0.1, 0.08, 0.42))):
            b.cone((x + dx * s, y + dy * s, z), 0.09 * s, hh * s, mat if i else "hedge", sides=3, rot=30 * i)

    def starfish(b, x, y, z, r=0.28, mat="coral", R=None):
        star(b, (x, y, z), r, 0.07, mat, inner=0.42, R=R if R is not None else Matrix.Identity(3))

    def flag(b, x, y, z0, h, mats=("coral", "trim_white"), size=(0.9, 0.55), pole="trim_white"):
        b.cyl((x, y, z0), 0.05, h, pole, sides=4)
        b.ico((x, y, z0 + h + 0.06), 0.09, "gold", sub=1)
        fw, fh = size
        # swallow-tail pennant (two triangles, two colours) pointing to +X
        top = z0 + h - 0.05
        for i, (za, zb) in enumerate(((top - fh, top - fh / 2), (top - fh / 2, top))):
            pts = [(0.03, za), (fw, (za + zb) / 2 + (0.05 if i else -0.05)), (0.03, zb)]
            M = Matrix.Translation((x, y, 0)) @ rot_xyz(x=90).to_4x4()
            b.prism([(px, pz) for px, pz in pts], -0.03, 0.03, mats[i % len(mats)], M)

    def boat(b, x, y, z, L=2.2, W=1.0, hull="coral", band="trim_white", R=None):
        """small rowing boat pointing +Y (bow), keel at z"""
        R = R or Matrix.Identity(3)
        M = Matrix.Translation((x, y, 0)) @ R.to_4x4()
        out = [(-W / 2, -L / 2), (W / 2, -L / 2), (W / 2, L * 0.18), (0, L / 2), (-W / 2, L * 0.18)]
        b.prism(out, z, z + 0.42, hull, M)
        big = [(px * 1.06, py * 1.03) for px, py in out]
        b.prism(big, z + 0.42, z + 0.52, band, M)
        inner = [(px * 0.78, py * 0.8) for px, py in out]
        b.prism(inner, z + 0.5, z + 0.54, "plank", M)
        b.box(M @ Vector((0, -0.1, z + 0.55)), (W * 0.9, 0.22, 0.06), "plank", R)

    def horse(b, pos, heading, body="trim_white", saddle="coral", mane="sunny", s=1.0):
        R = rot_xyz(z=heading)
        P0 = Vector(pos)

        def P(x, y, z):
            return P0 + R @ Vector((x * s, y * s, z * s))
        b.box(P(0, 0, 0), (0.26 * s, 0.68 * s, 0.3 * s), body, R)
        b.box(P(0, 0.36, 0.22), (0.18 * s, 0.2 * s, 0.42 * s), body, R @ rot_xyz(x=-25))
        b.box(P(0, 0.5, 0.4), (0.16 * s, 0.34 * s, 0.17 * s), body, R)
        b.box(P(0, 0.3, 0.36), (0.06 * s, 0.14 * s, 0.34 * s), mane, R @ rot_xyz(x=-25))
        b.box(P(0, 0.0, 0.17), (0.3 * s, 0.3 * s, 0.07 * s), saddle, R)
        for dy, ang in ((0.24, 40), (-0.24, -40)):
            b.box(P(0, dy + 0.06 * (1 if ang > 0 else -1), -0.24), (0.2 * s, 0.07 * s, 0.38 * s), body, R @ rot_xyz(x=ang))
        b.box(P(0, -0.38, 0.0), (0.07 * s, 0.12 * s, 0.3 * s), mane, R @ rot_xyz(x=30))

    def kite(b, c, size, mats, tilt=(10, 0, 20), tail=5, tail_mat="trim_white", spar="wood_dark"):
        """diamond kite facing front (+Y), two-tone halves, cross spars, bow tail hanging down"""
        R = rot_xyz(*tilt) @ rot_xyz(x=90)
        M = Matrix.Translation(Vector(c)) @ R.to_4x4()
        w, hu, hd = size * 0.62, size * 0.75, size
        b.prism([(0, hu), (-w, 0.15 * size), (0, -hd)], -0.03, 0.03, mats[0], M)
        b.prism([(0, hu), (0, -hd), (w, 0.15 * size)], -0.03, 0.03, mats[1], M)
        b.box(M @ Vector((0, 0.15 * size, 0.05)), (2 * w, 0.05, 0.05), spar, R)
        b.box(M @ Vector((0, (hu - hd) / 2, 0.05)), (0.05, hu + hd, 0.05), spar, R)
        p = M @ Vector((0, -hd, 0))
        for i in range(tail):
            p = p + Vector((0.12 * math.sin(i * 1.3), 0.0, -0.32))
            b.box(p, (0.2, 0.05, 0.1), (tail_mat, mats[0])[i % 2], rot_xyz(y=25 * math.sin(i * 1.7)))
        return M @ Vector((0, 0, 0))

    def gondola(b, top, mat, roof="trim_white"):
        x, y, z = top
        b.box((x, y, z - 0.18), (0.06, 0.06, 0.36), "metal")
        K.hip_roof(b, x, y, 0.62, 0.5, z - 0.38, 0.22, over=0.06, t=0.07, roof=roof, trim=roof, soffit=roof)
        b.bounds(x - 0.3, x + 0.3, y - 0.24, y + 0.24, z - 0.88, z - 0.38, mat)
        b.bounds(x - 0.32, x + 0.32, y - 0.26, y + 0.26, z - 0.7, z - 0.6, "trim_white")

    # ============================================================== Rare 1: Striped Beach Hut
    def b_beach_hut(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="sand")
        D = 1.6                                   # deck height (short stilts)
        HX0, HX1, HY0, HY1, HT = -1.7, 1.5, -3.1, 0.2, 5.0
        piles(base, [(HX0 + 0.15, HY0 + 0.15), (HX1 - 0.15, HY0 + 0.15), (HX0 + 0.15, HY1), (HX1 - 0.15, HY1),
                     (-2.65, 2.3), (2.55, 2.3), (-2.65, 0.4), (2.55, 0.4)], G, D - 0.14)
        base.bounds(HX0 - 0.1, HX1 + 0.1, HY0 - 0.1, HY1, D - 0.3, D, "plank_grey")     # hut floor beam
        base.bounds(HX0, HX1, HY0, HY1, D, HT, "trim_white")
        C = ((HX0 + HX1) / 2, 0)
        stripes(base, "front", HY1, C, -1.6, 1.6, D, HT, 6, "aqua", w=0.28, skip=((-0.65, 0.65),))
        stripes(base, "left", -HX0, (0, (HY0 + HY1) / 2), -1.65, 1.65, D, HT, 6, "aqua", w=0.28)
        stripes(base, "right", HX1, (0, (HY0 + HY1) / 2), -1.65, 1.65, D, HT, 6, "aqua", w=0.28, skip=((-0.6, 0.6),))
        stripes(base, "back", -HY0, C, -1.6, 1.6, D, HT, 6, "aqua", w=0.28)
        zr = K.gable_roof(base, C[0], (HY0 + HY1) / 2, HY1 - HY0, HX1 - HX0, HT, 2.7, axis="y", over=0.38, ext=0.35,
                          t=0.22, roof="coral", fill="trim_white", trim="trim_white", soffit="coral_dark")
        K.round_window(base, lit, "front", HY1, 0.0, HT + 0.95, r=0.38, C=C)
        K.door(base, lit, "front", HY1, 0.0, D, w=0.95, h=2.05, C=C, mat="navy", lights=2)
        K.window(base, lit, "right", HX1, 0.0, D + 1.7, 0.75, 0.9, C=(0, (HY0 + HY1) / 2), style="cross", head=False)
        K.wall_lantern(base, lit, "front", HY1, 0.85, D + 1.8, C=C)
        # ridge flag with a fish weathervane feel
        flag(base, C[0], HY1 + 0.15, zr - 0.25, 2.1, ("coral", "aqua"), size=(0.8, 0.5))
        # wide front deck with railing and steps
        deck(base, -2.8, 2.7, HY1, 2.45, D, n=7, axis="y")
        rail_run(base, (-2.75, 2.4), (0.95, 2.4), D, n=4)
        rail_run(base, (-2.75, 0.25), (-2.75, 2.4), D, n=2)
        rail_run(base, (2.65, 0.25), (2.65, 2.4), D, n=2)
        K.porch_steps(base, 1.75, 2.45, D, w=1.1, n=4, tread=0.28, mat="plank", z_ground=G)
        # beach towel over the front rail (coral with white stripe)
        base.box((-1.6, 2.47, D + 0.32), (0.8, 0.05, 0.6), "coral")
        base.box((-1.6, 2.5, D + 0.4), (0.8, 0.05, 0.1), "trim_white")
        base.box((-1.6, 2.33, D + 0.6), (0.8, 0.3, 0.05), "coral")
        # surfboard leaning on the left wall
        sb = rot_xyz(y=-12)
        base.box((-2.05, -1.2, G + 1.35), (0.12, 0.55, 2.7), "sunny", sb)
        base.box((-2.03, -1.2, G + 1.35), (0.14, 0.12, 2.6), "coral", sb)
        # stage 2: umbrella + deck chair, sandcastle, beach ball, grass
        umbrella(ex, 2.75, -1.7, G, h=1.9, r=0.8, mats=("coral", "trim_white"))
        ex.box((2.75, -0.6, G + 0.18), (0.6, 0.9, 0.08), "aqua", rot_xyz(x=-20))
        ex.box((2.75, -1.0, G + 0.45), (0.6, 0.1, 0.6), "aqua", rot_xyz(x=20))
        ex.box((-0.5, 1.4, D + 0.25), (0.55, 0.7, 0.08), "sunny", rot_xyz(x=-15))   # deck chair on the deck
        ex.box((-0.5, 1.05, D + 0.45), (0.55, 0.08, 0.6), "sunny", rot_xyz(x=15))
        for dx, dy, h in ((-2.4, 3.05, 0.45), (-2.0, 3.05, 0.6), (-1.6, 3.05, 0.45)):
            ex.bounds(dx - 0.17, dx + 0.17, dy - 0.17, dy + 0.17, G, G + h, "sand_dark")
        ex.bounds(-2.45, -1.55, 2.92, 3.18, G, G + 0.3, "sand_dark")
        ex.ico((0.4, 3.1, G + 0.22), 0.22, "kite_red", sub=1, under="trim_white", cut=0.2)
        grass_tuft(ex, 3.2, 1.4)
        grass_tuft(ex, -3.2, -2.9)
        K.resident(res, (0.4, 1.3, D), shirt="coral", s=0.62)

    # ============================================================== Rare 2: Seashell Shop
    def b_shell_shop(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="sand")
        cx, cy = 0.0, -0.95
        R = [2.6, 2.2, 1.82, 1.45, 1.08]
        H = [1.9, 1.7, 1.5, 1.3, 1.1]
        z = G
        segs = []
        for i in range(5):
            base.cyl((cx, cy, z), R[i], H[i], ("shell_cream", "shell_pink")[i % 2], sides=12, r2=R[i] * 0.9, rot=15)
            segs.append((z, z + H[i], R[i], R[i] * 0.9))
            z += H[i]
        base.cone((cx, cy, z), R[4] * 0.9, 1.7, "shell_pink", sides=12, rot=15, under="shell_cream")
        base.ico((cx, cy, z + 1.7), 0.13, "coral", sub=1)
        segs.append((z, z + 1.7, R[4] * 0.9, 0.05))

        def r_at(zz):
            for z0, z1, r0, r1 in segs:
                if zz <= z1:
                    return r0 + (r1 - r0) * (zz - z0) / (z1 - z0)
            return 0.05
        # the spiral: a raised pink band winding 3.25 turns from the base to the tip (the shell read)
        N, z0, z1, turns = 22, G + 0.35, z + 1.45, 3.0
        pts = []
        for k in range(N + 1):
            f = k / N
            zz = z0 + (z1 - z0) * f
            a = math.radians(-60) + 2 * math.pi * turns * f
            r = r_at(zz) + 0.06
            pts.append(Vector((cx + r * math.cos(a), cy + r * math.sin(a), zz)))
        for k in range(N):
            th = 0.38 - 0.22 * k / N
            beam(base, pts[k], pts[k + 1], th, th * 1.1, "coral")
        # the aperture: flared pink lip at the front with a dark shop opening
        YF = cy + R[0] - 0.05
        lip = [(-1.75, 0.0), (1.75, 0.0), (1.85, 1.6), (1.4, 2.7), (0.6, 3.3), (-0.6, 3.3), (-1.4, 2.7), (-1.85, 1.6)]
        M = Matrix.Translation((0, YF, G)) @ rot_xyz(x=90).to_4x4()
        base.prism(lip, -0.35, 0.0, "shell_pink", M)                       # world y YF .. YF + 0.35
        inner = [(-1.2, 0.0), (1.2, 0.0), (1.25, 1.5), (0.85, 2.3), (0.0, 2.65), (-0.85, 2.3), (-1.25, 1.5)]
        base.prism(inner, -0.4, -0.35, "wood_dark", M)                    # dark shop opening on the lip face
        lit.box((0, YF + 0.42, G + 1.85), (1.6, 0.03, 0.7), "lit")          # warm shop glow behind the counter
        # counter with aqua stripes + shells on top
        base.bounds(-1.4, 1.4, YF + 0.45, YF + 0.95, G, G + 1.05, "trim_white")
        for i in range(5):
            x = -1.12 + 0.56 * i
            base.box((x, YF + 0.97, G + 0.52), (0.26, 0.04, 1.0), "aqua")
        base.bounds(-1.5, 1.5, YF + 0.4, YF + 1.05, G + 1.05, G + 1.15, "plank")
        for i, (x, m) in enumerate(((-1.0, "shell_pink"), (-0.45, "shell_cream"), (0.55, "coral"), (1.05, "shell_pink"))):
            base.cone((x, YF + 0.72, G + 1.15), 0.16, 0.3, m, sides=6)
        # striped awning on two posts
        AY0, AY1, AZ0, AZ1 = YF + 0.3, YF + 1.6, G + 3.2, G + 2.55
        for x in (-1.75, 1.75):
            base.cyl((x, AY1 - 0.1, G), 0.06, AZ1 - G, "trim_white", sides=4)
        n = 7
        for i in range(n):
            x0 = -1.95 + 3.9 * i / n
            x1 = -1.95 + 3.9 * (i + 1) / n
            p0 = Vector(((x0 + x1) / 2, AY0, AZ0))
            p1 = Vector(((x0 + x1) / 2, AY1, AZ1))
            beam(base, p0, p1, x1 - x0 - 0.01, 0.08, ("coral", "trim_white")[i % 2])
            base.box(((x0 + x1) / 2, AY1 + 0.02, AZ1 - 0.13), (x1 - x0 - 0.01, 0.06, 0.26), ("coral", "trim_white")[i % 2])
        K.hanging_lantern(base, lit, 0.0, AY1 - 0.25, AZ1 - 0.08, drop=0.15)
        # portholes in the whorls
        zw = G + H[0] + H[1] + 0.75
        for u in (-0.75, 0.75):
            K.round_window(base, lit, "front", cy + math.sqrt(max(0.1, r_at(zw) ** 2 - u * u)) - 0.12, u, zw, r=0.28,
                           C=(0, 0))
        starfish(base, 1.3, YF + 0.37, G + 2.75, 0.3, "coral", R=rot_xyz(x=90, z=8))
        # stage 2: shell crates, grass, bucket + spade, a big pink shell
        for x, m in ((-2.75, "shell_pink"), (2.75, "shell_cream")):
            ex.bounds(x - 0.38, x + 0.38, 2.45, 3.25, G, G + 0.45, "plank")
            for k in range(3):
                ex.ico((x - 0.2 + 0.2 * k, 2.85, G + 0.5), 0.14, (m, "coral", m)[k], sub=1)
        ex.cyl((2.85, 1.6, G), 0.2, 0.32, "aqua", sides=6, r2=0.25)
        grass_tuft(ex, -3.15, 1.2)
        grass_tuft(ex, 3.2, -2.9)
        grass_tuft(ex, -3.0, -3.1)
        K.resident(res, (0.3, YF + 0.35, G), shirt="aqua", apron="trim_white", s=0.6)

    # ============================================================== Legendary 1: Blue Boathouse
    def b_boathouse(S):
        base, lit, ex, res = S.std()
        base.cbox(0, 0, 7.2, 7.2, 0, 0.12, "sea", 0.35)                       # water plate
        base.cbox(1.75, 2.85, 3.7, 1.5, 0, 0.2, "sand", 0.2)                   # beach at the street edge (right)
        for i, (x0, x1, y) in enumerate(((-3.3, -1.2, 1.6), (-2.6, -0.4, 2.7), (-3.2, -2.0, -3.3))):
            base.bounds(x0, x1, y - 0.04, y + 0.04, 0.1, 0.14, "trim_white" if i != 2 else "sea_deep")   # ripples
        D = 0.95
        X0, X1, Y0, Y1, T = -2.75, 2.05, -3.35, 0.5, 7.2
        piles(base, [(X0, Y1), (-0.2, Y1), (X1, Y1), (X0, Y0), (X1, Y0), (X0, -1.4)], 0.0, D, r=0.17)
        base.bounds(X0, X1, Y0, Y1, D - 0.25, D, "plank_grey")
        base.bounds(X0, X1, Y0, Y1, D, T, "sky_blue")
        K.corner_boards(base, X0, X1, Y0, Y1, D, T, which=(0, 1, 2, 3))
        C = ((X0 + X1) / 2, 0)
        K.lap_siding(base, "front", Y1, -2.3, 2.3, D, T, C=C, step=0.55, mat="sky_blue")
        K.lap_siding(base, "left", -X0, -1.8, 1.8, D, T, C=(0, (Y0 + Y1) / 2), step=0.55, mat="sky_blue")
        zr = K.gable_roof(base, C[0], (Y0 + Y1) / 2, Y1 - Y0, X1 - X0, T, 3.4, axis="y", over=0.4, ext=0.28, t=0.24,
                          roof="navy", fill="sky_blue", trim="trim_white", soffit="navy")
        # boat slip: tall dark opening at water level (left), open white doors, coral boat nosing out
        SX = -1.15
        base.bounds(SX - 1.15, SX + 1.15, Y1 - 0.02, Y1 + 0.04, 0.12, 4.0, "wood_dark")
        base.bounds(SX - 1.35, SX + 1.35, Y1, Y1 + 0.14, 3.95, 4.25, "trim_white")
        for s in (-1, 1):
            base.bounds(SX + s * 1.25 - 0.1, SX + s * 1.25 + 0.1, Y1, Y1 + 0.14, 0.12, 4.0, "trim_white")
        boat(base, SX, Y1 + 0.55, 0.05, L=2.4, W=1.05, hull="coral")
        # hoist beam + pulley in the gable, loft door
        K.window(base, lit, "front", Y1, 0.0, T + 1.0, 0.9, 1.1, C=C, style="cross", head=False, sill=False)
        base.box((C[0], Y1 + 0.75, T + 2.15), (0.18, 1.6, 0.18), "wood_dark")
        base.cyl((C[0], Y1 + 1.4, T + 1.95), 0.12, 0.12, "metal", sides=6)
        base.box((C[0], Y1 + 1.4, T + 1.2), (0.03, 0.03, 1.4), "rope")
        base.box((C[0], Y1 + 1.4, T + 0.45), (0.22, 0.22, 0.12), "metal")
        # front door on the dock side + windows
        K.door(base, lit, "front", Y1, 1.15, D, w=0.85, h=2.0, C=(0, 0), mat="coral_dark", lights=2)
        K.wall_lantern(base, lit, "front", Y1, 1.75, D + 1.75)
        K.window(base, lit, "front", Y1, 1.15, 4.6, 0.75, 1.0, C=(0, 0), muntins=1, head=False)
        K.window(base, lit, "front", Y1, -1.15, 5.2, 1.2, 0.8, C=(0, 0), style="picture", head=False)
        life_ring(base, "front", Y1, (0, 0), 0.2, 3.05, r=0.34)
        for v in (2.4, 4.9):
            K.window(base, lit, "left", -X0, -0.4, v, 0.7, 0.95, C=(0, (Y0 + Y1) / 2), muntins=1, head=False)
        # lean-to on the right with a coral shed roof
        LX0, LX1, LY0, LY1 = X1, 3.45, -3.0, -0.6
        piles(base, [(LX1 - 0.12, LY0 + 0.12), (LX1 - 0.12, LY1 - 0.12)], 0.0, D, r=0.13)
        base.bounds(LX0, LX1, LY0, LY1, D - 0.2, D, "plank_grey")
        base.bounds(LX0, LX1 - 0.1, LY0, LY1, D, 3.5, "trim_white")
        stripes(base, "right", LX1 - 0.1, (0, (LY0 + LY1) / 2), -1.1, 1.1, D, 3.5, 4, "sky_blue", w=0.3)
        K.shed_roof(base, LX0 - 0.05, LX1 + 0.1, LY0 - 0.25, LY1 + 0.25, 3.5, 4.4, low="right", t=0.16, roof="coral",
                    trim="trim_white", soffit="coral_dark")
        K.window(base, lit, "front", LY1, 0.0, 2.3, 0.6, 0.7, C=((LX0 + LX1) / 2, 0), style="cross", head=False)
        # dock: planks over the beach on the right + steps to the street
        deck(base, -0.05, 3.5, Y1, 2.15, D, n=6, axis="y")
        piles(base, [(3.35, 2.0), (0.1, 2.0)], 0.0, D, r=0.13)
        rail_run(base, (0.05, 2.1), (0.05, Y1 + 0.05), D, n=2, post="wood_dark", top="rope")
        K.porch_steps(base, 1.7, 2.15, D, w=1.1, n=2, tread=0.32, mat="plank", z_ground=G)
        # mooring posts in the water
        for x, y in ((-3.2, 2.9), (-0.55, 3.15), (-3.25, 0.95)):
            base.cyl((x, y, 0.0), 0.12, 1.3, "wood_dark", sides=6)
            base.cyl((x, y, 0.85), 0.15, 0.15, "rope", sides=6)
        # ridge vent cupola + flag pole
        base.bounds(C[0] - 0.4, C[0] + 0.4, -1.95, -1.15, zr - 0.6, zr + 0.55, "trim_white")
        K.gable_roof(base, C[0], -1.55, 0.8, 0.8, zr + 0.55, 0.45, axis="y", over=0.12, ext=0.1, t=0.1, roof="navy",
                     fill="trim_white")
        flag(base, C[0], -1.55, zr + 0.95, 1.9, ("coral", "trim_white"), size=(0.95, 0.6))
        # stage 2: buoys, barrels, crab pot, oars on the dock
        for i, (x, y) in enumerate(((2.8, 1.6), (3.15, 1.2))):
            ex.cyl((x, y, D), 0.24, 0.6, ("plank", "porch_wood")[i], sides=8)
            ex.cyl((x, y, D + 0.25), 0.26, 0.08, "wood_dark", sides=8)
        ex.bounds(2.3, 2.9, 0.75, 1.15, D, D + 0.4, "rope")
        ex.bounds(2.33, 2.87, 0.78, 1.12, D + 0.4, D + 0.44, "wood_dark")
        for i, m in enumerate(("coral", "sunny", "trim_white")):
            ex.ico((-2.95 + 0.0 * i, Y1 + 0.15, 2.0 + 0.3 * i), 0.15, m, sub=1)
        ex.ico((-2.4, 2.2, 0.23), 0.22, "coral", sub=1, under="trim_white", cut=0.0)
        ex.ico((-1.0, 3.1, 0.19), 0.18, "sunny", sub=1, under="trim_white", cut=0.0)
        K.resident(res, (0.85, 1.55, D), shirt="navy", hat="sunny", s=0.62)

    # ============================================================== Legendary 2: Tide Pool Park (Green)
    def b_tide_pool_park(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="sand")
        base.cbox(-0.2, 3.0, 2.0, 1.15, G - 0.02, G + 0.04, "plank", 0.12)       # boardwalk landing at the street
        # two rock pools rimmed with boulders
        pools = [(-1.55, 1.05, 1.35, 1.0, 11), (1.4, 2.25, 0.95, 0.75, 23)]
        for px, py, rx, ry, seed in pools:
            base.cyl((px, py, G - 0.05), rx + 0.12, 0.1, "sand_dark", sides=12, scale_=(1, ry / rx, 1))
            base.cyl((px, py, G - 0.03), rx, 0.11, "sea", sides=12, scale_=(1, ry / rx, 1))
            base.cyl((px - rx * 0.2, py, G - 0.03), rx * 0.45, 0.12, "sea_deep", sides=8, scale_=(1, ry / rx, 1))
            n = 8 if rx > 1 else 6
            for k in range(n):
                a = 2 * math.pi * k / n + 0.3
                r = 0.32 + 0.12 * ((k * 7 + seed) % 3)
                rock(base, px + (rx + 0.12) * math.cos(a), py + (ry + 0.12) * math.sin(a), r,
                     ("rock", "rock_dark")[k % 2], seed=seed + k)
        rock(base, 3.0, 0.4, 0.55, "rock", seed=5)
        rock(base, -3.05, -0.6, 0.6, "rock_dark", seed=6)
        # lifeguard tower (back right): splayed white legs, plank deck, coral cabin, striped pyramid roof, flag
        TX, TY, TD = 1.45, -1.65, 7.5
        for sx in (-1, 1):
            for sy in (-1, 1):
                beam(base, (TX + sx * 1.35, TY + sy * 1.2, G), (TX + sx * 0.95, TY + sy * 0.85, TD - 0.1), 0.2, 0.2,
                     "trim_white")
        for z in (2.2, 4.3):
            k = (z - G) / (TD - G)
            ox, oy = 1.35 - 0.4 * k, 1.2 - 0.35 * k
            beam(base, (TX - ox, TY + oy, z), (TX + ox, TY + oy, z), 0.12, 0.12, "trim_white")
            beam(base, (TX - ox, TY - oy, z), (TX - ox, TY + oy, z), 0.12, 0.12, "trim_white")
            beam(base, (TX + ox, TY - oy, z), (TX + ox, TY + oy, z), 0.12, 0.12, "trim_white")
        deck(base, TX - 1.25, TX + 1.25, TY - 1.15, TY + 1.4, TD, n=6, axis="x")
        CX0, CX1, CY0, CY1, CT = TX - 0.95, TX + 0.95, TY - 0.95, TY + 0.55, TD + 2.0
        base.bounds(CX0, CX1, CY0, CY1, TD, CT, "coral")
        K.corner_boards(base, CX0, CX1, CY0, CY1, TD, CT, which=(0, 1, 2, 3), t=0.12)
        K.window(base, lit, "front", CY1, 0.0, TD + 1.25, 1.2, 0.85, C=(TX, 0), style="picture", head=False, sill=False)
        K.window(base, lit, "left", -CX0, 0.0, TD + 1.25, 0.7, 0.75, C=(0, (CY0 + CY1) / 2), style="single", head=False,
                 sill=False)
        stripe_cone(base, (TX, (CY0 + CY1) / 2, CT), 1.55, 1.25, ("aqua", "trim_white"), sides=8, rot=22.5,
                    under="trim_white")
        flag(base, TX, (CY0 + CY1) / 2, CT + 1.1, 1.85, ("sunny", "coral"), size=(0.9, 0.55))
        rail_run(base, (TX - 1.2, TY + 1.35), (TX + 1.2, TY + 1.35), TD, h=0.55, n=3)
        rail_run(base, (TX + 1.2, TY - 1.1), (TX + 1.2, TY + 1.35), TD, h=0.55, n=2)
        life_ring(base, "front", TY + 1.42, (TX, 0), 0.55, TD + 0.25, r=0.27)
        # ladder from the deck down to the sand (front left of the tower)
        lx = TX - 0.75
        for s in (-1, 1):
            beam(base, (lx + s * 0.3, TY + 2.95, G), (lx + s * 0.3, TY + 1.35, TD), 0.1, 0.1, "trim_white")
        for i in range(7):
            f = (i + 0.5) / 7
            y = TY + 2.95 - 1.6 * f
            z = G + (TD - G) * f
            base.box((lx, y, z), (0.6, 0.08, 0.06), "plank")
        K.post_lantern(base, lit, TX + 1.05, TY - 0.95, TD, h=0.75)
        # palm tree (back left)
        palm(base, -2.1, -2.0, G, h=6.2, lean=(0.5, -0.1), fronds=7, L=1.45)
        rock(base, -2.6, -2.9, 0.4, "rock", seed=31)
        for x, y in ((-3.15, -1.5), (-1.25, -2.85), (0.05, -3.2), (3.15, 2.9), (-3.1, 2.95), (-0.55, -1.05)):
            grass_tuft(base, x, y)
        # stage 2: striped umbrella + towel, beach ball, starfish, crab, bucket
        umbrella(ex, 0.15, -0.1, G, h=2.1, r=1.05, mats=("sunny", "trim_white"))
        ex.box((0.45, 0.2, G + 0.02), (0.8, 1.3, 0.04), "aqua")
        ex.box((0.45, 0.2, G + 0.04), (0.8, 0.18, 0.04), "trim_white")
        ex.ico((2.85, 1.0, G + 0.22), 0.22, "kite_red", sub=1, under="sunny", cut=0.2)
        starfish(ex, -1.2, 2.25, G + 0.4, 0.22, "coral", R=rot_xyz(x=-20))
        starfish(ex, 2.25, 2.95, G + 0.35, 0.2, "sunny", R=rot_xyz(x=-25))
        # crab
        ex.cyl((-0.15, 2.0, G), 0.18, 0.12, "coral", sides=6, scale_=(1.3, 1, 1))
        for s in (-1, 1):
            ex.box((-0.15 + s * 0.3, 2.12, G + 0.12), (0.12, 0.1, 0.1), "coral")
            ex.box((-0.15 + s * 0.07, 2.08, G + 0.17), (0.05, 0.05, 0.08), "eye")
        ex.cyl((3.0, -0.6, G), 0.18, 0.3, "aqua", sides=6, r2=0.22)
        K.resident(res, (TX - 0.3, TY + 0.95, TD), shirt="coral", hat="trim_white", s=0.6)

    # ============================================================== Mythic 1: Carousel Pier (generic `mythic`)
    def b_carousel_pier(S):
        base, lit, ex, res = S.std()
        base.cbox(0, 0, 7.2, 7.2, 0, 0.12, "sea", 0.35)
        for x0, x1, y in ((-3.3, -1.8, 3.35), (1.6, 3.3, 3.4)):
            base.bounds(x0, x1, y - 0.04, y + 0.04, 0.1, 0.14, "trim_white")
        D = 0.9
        deck(base, -3.45, 3.45, -3.45, 3.0, D, n=10, axis="x")
        piles(base, [(-3.3, 2.85), (3.3, 2.85), (-3.3, -3.3), (3.3, -3.3), (-3.3, -0.2), (3.3, -0.2), (0.0, 2.9)],
              0.0, D - 0.1, r=0.16)
        K.porch_steps(base, 0.0, 3.0, D, w=1.4, n=1, tread=0.3, mat="plank", z_ground=G)
        for sx in (-1, 1):
            rail_run(base, (sx * 3.38, 2.9), (sx * 3.38, -3.38), D, h=0.55, n=5, post="trim_white", top="trim_white")
            rail_run(base, (sx * 3.38, 2.9), (sx * 0.95, 2.9), D, h=0.55, n=2)
            K.post_lantern(base, lit, sx * 3.0, 2.55, D, h=1.6)
        life_ring(base, "front", 2.95, (0, 0), -2.1, D + 0.3, r=0.25)
        # carousel
        cx, cy = 0.0, -0.25
        P0 = D
        stripe_cyl(base, (cx, cy, P0), 2.95, 2.95, 0.38, ("aqua", "trim_white"), sides=16, top="plank")
        PT = P0 + 0.38
        base.cyl((cx, cy, PT), 0.62, 5.8, "sunny", sides=8)
        stripe_cyl(base, (cx, cy, PT + 0.6), 0.75, 0.75, 3.2, ("coral", "trim_white"), sides=8)
        RO, CT = 2.45, PT + 5.6                              # pole ring radius, canopy underside
        n = 8
        for k in range(n):
            a = 2 * math.pi * k / n + math.pi / 8
            x, y = cx + RO * math.cos(a), cy + RO * math.sin(a)
            base.cyl((x, y, PT), 0.06, CT - PT, "gold", sides=4)
            hz = PT + 1.4 + (0.35 if k % 2 else 0.0)
            horse(base, (x, y, hz), math.degrees(a) + 180, body=("trim_white", "shell_cream")[k % 2],
                  saddle=("coral", "aqua", "kite_purple", "coral")[k % 4], mane=("sunny", "coral")[k % 2], s=1.15)
        # canopy tier 1: scalloped rim + striped cone
        stripe_cyl(base, (cx, cy, CT), 3.05, 3.05, 0.55, ("coral", "trim_white"), sides=16)
        for k in range(16):
            a = 2 * math.pi * (k + 0.5) / 16
            base.box((cx + 3.08 * math.cos(a), cy + 3.08 * math.sin(a), CT - 0.06), (0.3, 0.3, 0.14), "trim_white",
                     rot_xyz(z=math.degrees(a)))
            lit.box((cx + 3.12 * math.cos(a), cy + 3.12 * math.sin(a), CT + 0.27), (0.15, 0.15, 0.15), "lit")
        stripe_cone(base, (cx, cy, CT + 0.55), 3.2, 3.0, ("aqua", "trim_white"), sides=16, under="trim_white")
        # tier 2: lantern drum with lit windows, coral cone, cupola, flag
        Z2 = CT + 2.6
        base.cyl((cx, cy, Z2), 1.25, 1.6, "trim_white", sides=10)
        for k in range(10):
            a = 2 * math.pi * (k + 0.5) / 10
            lit.box((cx + 1.22 * math.cos(a), cy + 1.22 * math.sin(a), Z2 + 0.82), (0.38, 0.38, 0.75), "lit",
                    rot_xyz(z=math.degrees(a)))
        base.cyl((cx, cy, Z2 + 1.55), 1.42, 0.16, "gold", sides=10)
        stripe_cone(base, (cx, cy, Z2 + 1.7), 1.55, 2.3, ("coral", "trim_white"), sides=10, under="trim_white")
        Z3 = Z2 + 3.65
        base.cyl((cx, cy, Z3), 0.42, 1.0, "sunny", sides=6)
        lit.cyl((cx, cy, Z3 + 0.2), 0.44, 0.55, "lit", sides=6)
        base.cone((cx, cy, Z3 + 1.0), 0.62, 1.15, "aqua", sides=6, under="trim_white")
        flag(base, cx, cy, Z3 + 2.0, 1.95, ("coral", "sunny"), size=(0.85, 0.5))
        # stage 2: benches, balloons, seagull on a post, ticket kiosk awning
        for sx in (-1, 1):
            ex.bounds(sx * 3.05 - 0.2, sx * 3.05 + 0.2, -2.6, -1.4, D, D + 0.45, "plank")
            ex.bounds(sx * 3.2 - 0.05, sx * 3.2 + 0.05, -2.6, -1.4, D + 0.45, D + 0.95, "plank")
        for i, (dx, dz, m) in enumerate(((0.0, 2.6, "kite_red"), (0.25, 2.85, "sunny"), (-0.22, 2.75, "aqua"))):
            ex.box((2.2 + dx * 0.5, 2.3, D + dz / 2), (0.02, 0.02, dz), "trim_white")
            ex.ico((2.2 + dx, 2.3, D + dz + 0.2), 0.22, m, sub=1, scale_=(1, 1, 1.2))
        ex.box((-3.3, 2.85, D + 0.82), (0.3, 0.14, 0.14), "trim_white")
        ex.box((-3.18, 2.85, D + 0.88), (0.1, 0.1, 0.1), "trim_white")
        ex.box((-3.3, 2.85, D + 0.85), (0.08, 0.5, 0.05), "rock")
        K.resident(res, (1.0, 2.0, D), shirt="kite_purple", s=0.62)

    # ============================================================== Mythic 2: Kite Hill Dunes (generic `mythic`)
    def b_kite_dunes(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="sand")

        def dune(x, y, r, h, sx, sy, rot=0, drift=(0.0, 0.0)):
            """wind-blown dune: four slumping tiers whose centres drift downwind (a soft ridge, not a dome)"""
            tiers = [(1.0, 0.9, 0.2), (0.9, 0.72, 0.3), (0.72, 0.48, 0.28), (0.48, 0.18, 0.22)]
            z = G - 0.02
            for i, (a, b2, f) in enumerate(tiers):
                ox, oy = x + drift[0] * i, y + drift[1] * i
                base.cyl((ox, oy, z), r * a, h * f + 0.02, "sand" if i != 1 else "sand_dark", sides=9, r2=r * b2,
                         scale_=(sx, sy, 1), rot=rot)
                z += h * f
            return z, (x + drift[0] * 3, y + drift[1] * 3)
        top1, (dx1, dy1) = dune(-0.7, -1.2, 2.45, 2.6, 1.15, 0.85, rot=10, drift=(-0.22, -0.08))
        dune(1.85, 1.1, 1.5, 1.35, 1.05, 0.75, rot=30, drift=(0.15, -0.05))
        # sand fence along the front
        for i in range(13):
            x = -3.3 + 0.37 * i
            if 0.0 < x < 1.2:
                continue
            base.box((x, 3.2, G + 0.38 - 0.06 * (i % 2)), (0.12, 0.05, 0.76 - 0.12 * (i % 2)), "plank_grey")
        base.bounds(-3.35, 0.0, 3.17, 3.23, G + 0.45, G + 0.52, "rope")
        base.bounds(1.2, 1.2 + 0.0 + 1.0, 3.17, 3.23, G + 0.45, G + 0.52, "rope")
        base.cbox(0.6, 2.6, 0.7, 1.9, G - 0.02, G + 0.04, "plank", 0.1)        # plank path through the fence
        for x, y in ((-2.9, 0.6), (-2.2, 1.4), (0.6, -0.1), (2.9, -0.4), (2.9, 2.4), (-3.0, -3.0), (1.3, -2.9),
                     (-0.6, 1.0), (2.2, 0.0)):
            grass_tuft(base, x, y, s=1.2)
        for x, y, z in ((-1.6, -0.5, G + 1.3), (0.4, -2.0, G + 1.1), (-2.2, -2.0, G + 0.9)):
            grass_tuft(base, x, y, z, s=1.1)
        # the striped mast on the big dune, glowing lantern top
        MX, MY = dx1, dy1
        MB = top1 - 0.05
        MT = 14.9
        banded_tower(base, MX, MY, MB, MT, 0.3, 0.18, ("trim_white", "coral"), 9, sides=6)
        base.cyl((MX, MY, MB), 0.5, 0.35, "plank", sides=6)
        # maypole bunting: four lines from a gold ring on the mast down to posts at the lot corners, pennants on each
        BZ = 9.2
        base.cyl((MX, MY, BZ - 0.1), 0.42, 0.2, "gold", sides=8)
        cols = ("coral", "sunny", "aqua", "kite_purple", "trim_white", "kite_red")
        for j, (px, py) in enumerate(((-3.3, 3.25), (3.3, 3.25), (3.3, -3.3), (-3.3, -3.3))):
            base.cyl((px, py, G), 0.07, 1.2, "plank_grey", sides=4)
            p0, p1 = Vector((MX, MY, BZ)), Vector((px, py, G + 1.2))
            beam(base, p0, p1, 0.035, 0.035, "trim_white")
            d = (p1 - p0)
            hd = Vector((d.x, d.y, 0)).normalized()
            Rf = Matrix.Rotation(math.atan2(hd.y, hd.x), 3, "Z")
            for k in range(6):
                q = p0 + d * (0.2 + 0.13 * k)
                tri = [(-0.17, 0.0), (0.17, 0.0), (0.0, -0.36)]
                M = Matrix.Translation(q) @ (Rf @ rot_xyz(x=90)).to_4x4()
                base.prism(tri, -0.025, 0.025, cols[(k + j) % len(cols)], M)
        base.cyl((MX, MY, MT), 0.5, 0.12, "gold", sides=8)
        lit.cyl((MX, MY, MT + 0.12), 0.4, 0.85, "lit", sides=8)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            base.box((MX + 0.4 * math.cos(a), MY + 0.4 * math.sin(a), MT + 0.55), (0.08, 0.08, 0.9), "gold")
        base.cone((MX, MY, MT + 0.97), 0.62, 0.8, "coral", sides=8, under="gold")
        star(base, (MX, MY, MT + 2.15), 0.55, 0.12, "sunny")
        base.box((MX, MY, MT + 1.75), (0.06, 0.06, 0.35), "gold")
        # four big kites on strings from the mast
        kites = [((1.9, -0.6, 13.4), 1.25, ("kite_red", "sunny"), (10, -10, -25)),
                 ((-2.45, 0.2, 11.6), 1.15, ("kite_purple", "aqua"), (5, 10, 20)),
                 ((2.3, -2.6, 10.6), 1.05, ("aqua", "trim_white"), (15, -10, -35)),
                 ((-2.4, -2.7, 14.6), 1.0, ("sunny", "coral"), (5, 15, 30))]
        for c, sz, mats, tilt in kites:
            kc = kite(base, c, sz, mats, tilt=tilt, tail=5, tail_mat=mats[1])
            k = (c[2] - MB) / (MT - MB)
            attach = Vector((MX, MY, min(MT - 0.4, c[2] - 2.5)))
            beam(base, attach, Vector(c), 0.03, 0.03, "trim_white")
        # windsock post at the front right
        base.cyl((2.45, 2.25, G), 0.05, 2.3, "trim_white", sides=4)
        for i in range(3):
            base.cyl((2.45 + 0.05 + 0.32 * i, 2.25, G + 2.15), 0.2 - 0.04 * i, 0.32, ("coral", "trim_white")[i % 2],
                     sides=6, r2=0.17 - 0.04 * i, R=rot_xyz(y=90))
        # stage 2: picnic blanket + basket, bucket, two small kites lying on the sand
        ex.box((-2.1, 2.2, G + 0.02), (1.3, 1.0, 0.04), "kite_red")
        for i in range(3):
            ex.box((-2.1, 1.85 + 0.35 * i, G + 0.045), (1.3, 0.12, 0.03), "trim_white")
        ex.bounds(-1.85, -1.45, 2.25, 2.55, G + 0.04, G + 0.35, "plank")
        ex.cyl((2.0, 2.9, G), 0.17, 0.28, "aqua", sides=6, r2=0.21)
        ex.prism([(0, 0.45), (0.3, 0.05), (0, -0.5), (-0.3, 0.05)], G, G + 0.05, "kite_purple",
                 Matrix.Translation((-0.4, 2.6, 0)) @ rot_xyz(z=30).to_4x4())
        K.resident(res, (0.55, 2.05, G), shirt="sunny", s=0.62)

    # ============================================================== Celestial 1: Sunset Ferris Wheel (generic `celestial`)
    def b_ferris_wheel(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="sand")
        deck(base, -3.6, 3.6, -3.6, 3.6, G + 0.12, n=12, axis="x", t=0.1)
        # two-storey striped boardwalk pavilion
        X0, X1, Y0, Y1 = -3.05, 3.05, -2.75, 0.85
        Z1, Z2 = 3.6, 6.6
        base.bounds(X0, X1, Y0, Y1, G, Z1, "trim_white")
        base.bounds(X0 + 0.1, X1 - 0.1, Y0 + 0.1, Y1 - 0.1, Z1, Z2, "shell_cream")
        K.belt(base, X0, X1, Y0, Y1, Z1, h=0.3, mat="coral")
        base.bounds(X0 - 0.12, X1 + 0.12, Y0 - 0.12, Y1 + 0.12, Z2, Z2 + 0.22, "coral")
        for i in range(12):                                         # striped parapet
            x = X0 + 0.25 + (X1 - X0 - 0.5) * i / 11
            base.box((x, Y1 + 0.02, Z2 + 0.45), (0.36, 0.14, 0.5), ("aqua", "trim_white")[i % 2])
        base.bounds(X0 - 0.05, X1 + 0.05, Y0, Y1 - 0.1, Z2 + 0.22, Z2 + 0.32, "trim_white")
        stripes(base, "front", Y1, (0, 0), X0, X1, G, Z1, 12, "aqua", w=0.24, skip=((-2.6, -1.4), (-0.6, 0.6), (1.4, 2.6)))
        stripes(base, "left", -X0, (0, (Y0 + Y1) / 2), -1.7, 1.7, G, Z1, 6, "aqua", w=0.24)
        stripes(base, "right", X1, (0, (Y0 + Y1) / 2), -1.7, 1.7, G, Z1, 6, "aqua", w=0.24)
        # ground arcade: three arched openings (dark), coral door in the middle
        for u in (-2.0, 0.0, 2.0):
            base.bounds(u - 0.6, u + 0.6, Y1 - 0.02, Y1 + 0.04, G, 2.6, "wood_dark")
            base.cyl((u, Y1 - 0.02, 2.55), 0.6, 0.06, "wood_dark", sides=8, R=rot_xyz(x=-90), scale_=(1, 1, 1))
            base.bounds(u - 0.72, u + 0.72, Y1, Y1 + 0.12, 2.75, 2.95, "trim_white")
        K.door(base, lit, "front", Y1 + 0.04, 0.0, G, w=0.95, h=2.2, mat="coral", lights=3)
        for u in (-2.0, 2.0):
            lit.box((u, Y1 + 0.08, 1.4), (0.95, 0.03, 1.6), "lit")      # warm arcade glow (stalls)
            base.box((u, Y1 + 0.1, 0.95), (1.1, 0.25, 0.9), "plank")    # stall counter
        for u in (-2.2, -0.75, 0.75, 2.2):
            K.window(base, lit, "front", Y1 - 0.1, u, 5.1, 0.7, 1.05, C=(0, 0), style="dh", muntins=1, head=False)
        for v in (5.1,):
            K.window(base, lit, "left", -X0 - 0.1, 0.0, v, 0.8, 1.0, C=(0, (Y0 + Y1) / 2), style="dh", head=False)
            K.window(base, lit, "right", X1 - 0.1, 0.0, v, 0.8, 1.0, C=(0, (Y0 + Y1) / 2), style="dh", head=False)
        # two corner kiosk towers with striped cones + pennants
        for sx in (-1, 1):
            tx, ty = sx * 2.95, Y1 - 0.05
            base.cyl((tx, ty, G), 0.6, Z2 + 1.0 - G, "trim_white", sides=8)
            base.cyl((tx, ty, Z1 - 0.15), 0.66, 0.3, "coral", sides=8)
            for v in (Z1 + 1.4,):
                lit.box((tx, ty + 0.58, v), (0.3, 0.06, 0.6), "lit")
            base.cyl((tx, ty, Z2 + 0.95), 0.7, 0.15, "gold", sides=8)
            stripe_cone(base, (tx, ty, Z2 + 1.1), 0.72, 1.6, ("coral", "trim_white"), sides=8, under="trim_white")
            flag(base, tx, ty, Z2 + 2.6, 1.0, ("sunny", "aqua"), size=(0.6, 0.38))
        # A-frame supports from the roof to the hub
        HX, HY, HZ, RR = 0.0, -1.0, 15.0, 3.15
        for sy in (-1, 1):
            yy = HY + sy * 0.62
            for sx in (-1, 1):
                beam(base, (sx * 2.3, yy, Z2 + 0.22), (0, yy, HZ), 0.22, 0.22, "trim_white")
            beam(base, (-1.45, yy, Z2 + 3.2), (1.45, yy, Z2 + 3.2), 0.14, 0.14, "trim_white")
        base.cyl((HX, HY - 0.75, HZ), 0.24, 1.5, "metal", sides=8, R=rot_xyz(x=-90))
        # the wheel: two rims, spokes, cross bars, gondolas, lit bulbs
        N = 16
        for sy in (-1, 1):
            yy = HY + sy * 0.32
            pts = [Vector((HX + RR * math.cos(2 * math.pi * k / N), yy, HZ + RR * math.sin(2 * math.pi * k / N)))
                   for k in range(N)]
            for k in range(N):
                beam(base, pts[k], pts[(k + 1) % N], 0.14, 0.16, "coral" if sy > 0 else "coral_dark")
            for k in range(0, N, 2):
                beam(base, Vector((HX, yy, HZ)), pts[k], 0.08, 0.08, "trim_white")
            if sy > 0:
                for k in range(N):
                    a = 2 * math.pi * (k + 0.5) / N
                    lit.box((HX + (RR + 0.13) * math.cos(a), yy + 0.05, HZ + (RR + 0.13) * math.sin(a)),
                            (0.13, 0.13, 0.13), "lit")
                # inner ring of the hub, gold star on the front of the hub
                lit.cyl((HX, yy + 0.08, HZ), 0.75, 0.05, "lit", sides=12, R=rot_xyz(x=-90))
                star(base, (HX, yy + 0.2, HZ), 0.62, 0.12, "gold")
        mats = ("coral", "aqua", "sunny", "kite_purple")
        for k in range(8):
            a = 2 * math.pi * (k + 0.5) / 8
            x, z = HX + RR * math.cos(a), HZ + RR * math.sin(a)
            beam(base, (x, HY - 0.36, z), (x, HY + 0.36, z), 0.08, 0.08, "metal")
            gondola(base, (x, HY, z), mats[k % 4], roof="trim_white")
        # crown: a gold star on a short mast above the wheel
        base.box((HX, HY + 0.32, HZ + RR + 0.45), (0.1, 0.1, 0.8), "gold")
        star(base, (HX, HY + 0.32, HZ + RR + 1.45), 0.75, 0.14, "sunny")
        # stage 2: balloon cart, flower boxes, bench
        ex.bounds(1.6, 2.6, 1.6, 2.2, G + 0.12, G + 0.75, "coral")
        for dx, h, m in ((-0.25, 2.2, "kite_red"), (0.0, 2.5, "sunny"), (0.25, 2.3, "aqua"), (0.1, 2.0, "kite_purple")):
            ex.box((2.1 + dx * 0.4, 1.9, G + 0.75 + h / 2), (0.02, 0.02, h), "trim_white")
            ex.ico((2.1 + dx, 1.9, G + 0.95 + h), 0.22, m, sub=1, scale_=(1, 1, 1.2))
        ex.bounds(-2.8, -1.6, 1.9, 2.3, G + 0.12, G + 0.5, "plank")
        ex.bounds(-2.8, -1.6, 2.2, 2.3, G + 0.5, G + 0.95, "plank")
        for x in (-3.0, 3.0):
            K.shrub(ex, x, 3.0, G + 0.12, 0.33, sub=1)
        K.resident(res, (-0.9, 2.1, G + 0.12), shirt="aqua", s=0.62)

    # ============================================================== Celestial 2: Coral Star Lighthouse (generic `celestial`)
    def b_coral_lighthouse(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="sand")
        TX, TY = 0.55, -0.9
        # coral rocks
        for i, (x, y, r) in enumerate(((-1.4, -2.6, 0.7), (2.6, -2.5, 0.75), (2.9, -0.4, 0.6), (-1.7, -1.0, 0.55),
                                       (2.6, 1.3, 0.45), (-0.5, -3.2, 0.5), (1.0, -3.15, 0.55), (-3.0, -2.6, 0.5))):
            rock(base, x, y, r, ("rock", "rock_dark")[i % 2], sz=0.75, seed=40 + i)
        for i, (x, y) in enumerate(((-2.3, -2.0), (3.1, 0.7), (1.8, -3.1))):         # little coral branches
            for k in range(3):
                beam(base, (x, y, G), (x + 0.2 * math.cos(k * 2.1), y + 0.2 * math.sin(k * 2.1), G + 0.55 + 0.1 * k),
                     0.1, 0.1, ("coral", "shell_pink", "coral")[(i + k) % 3])
        # base plinth + banded tapered tower
        base.cyl((TX, TY, G - 0.02), 2.0, 0.85, "stone_light", sides=10)
        base.cyl((TX, TY, G + 0.8), 2.08, 0.15, "stone_dark", sides=10)
        Z0, ZT = G + 0.95, 18.2
        banded_tower(base, TX, TY, Z0, ZT, 1.72, 1.05, ("coral", "trim_white"), 7, sides=10)
        # door + spiralling lit windows
        Rf, atf = facade("front", TY + 1.7, (TX, 0))
        K.door(base, lit, "front", TY + 1.66, 0.0, Z0, w=0.85, h=1.85, C=(TX, 0), mat="navy", lights=2)
        K.porch_steps(base, TX, TY + 1.95, Z0, w=1.0, n=2, tread=0.3, mat="path_stone", z_ground=G)
        for i, (ang, z) in enumerate(((95, 5.0), (60, 7.5), (120, 9.9), (80, 12.4), (105, 14.9))):
            a = math.radians(ang)
            f = (z - Z0) / (ZT - Z0)
            r = 1.72 + (1.05 - 1.72) * f
            n = Vector((math.cos(a), math.sin(a), 0))
            p = Vector((TX, TY, z)) + n * (r * math.cos(math.pi / 10) - 0.02)
            Rw = Matrix.Rotation(a - math.pi / 2, 3, "Z")
            base.box(p + n * 0.03, (0.62, 0.14, 0.86), "navy", Rw)
            base.box(p + n * 0.08, (0.42, 0.08, 0.64), "glass_dark", Rw)
            lit.box(p + n * 0.13, (0.36, 0.03, 0.58), "lit", Rw)
        # gallery, railing, lantern room, cap, star
        base.cyl((TX, TY, ZT), 1.55, 0.3, "navy", sides=12)
        for k in range(12):
            a = 2 * math.pi * k / 12
            base.box((TX + 1.47 * math.cos(a), TY + 1.47 * math.sin(a), ZT + 0.62), (0.07, 0.07, 0.65), "navy")
        rp = [Vector((TX + 1.47 * math.cos(2 * math.pi * k / 12), TY + 1.47 * math.sin(2 * math.pi * k / 12), ZT + 0.95))
              for k in range(12)]
        for k in range(12):
            beam(base, rp[k], rp[(k + 1) % 12], 0.09, 0.09, "trim_white")
        base.cyl((TX, TY, ZT + 0.3), 0.98, 0.35, "navy", sides=8)
        LZ = ZT + 0.65
        lit.cyl((TX, TY, LZ), 0.82, 1.65, "lit", sides=8)
        for k in range(8):
            a = 2 * math.pi * (k + 0.5) / 8
            base.box((TX + 0.85 * math.cos(a), TY + 0.85 * math.sin(a), LZ + 0.82), (0.1, 0.1, 1.65), "navy",
                     rot_xyz(z=math.degrees(a)))
        base.cyl((TX, TY, LZ + 1.65), 1.12, 0.18, "gold", sides=8)
        base.cone((TX, TY, LZ + 1.83), 1.1, 1.75, "coral", sides=8, under="navy")
        base.ico((TX, TY, LZ + 3.6), 0.2, "gold", sub=1)
        base.box((TX, TY, LZ + 3.95), (0.08, 0.08, 0.6), "gold")
        star(base, (TX, TY, LZ + 4.95), 0.9, 0.16, "sunny", inner=0.46)
        # keeper's cottage, front left
        CX0, CX1, CY0, CY1, CT = -3.35, -1.45, 0.65, 2.55, 2.4
        base.bounds(CX0, CX1, CY0, CY1, G, CT, "trim_white")
        stripes(base, "left", -CX0, (0, (CY0 + CY1) / 2), -0.85, 0.85, G, CT, 4, "aqua", w=0.22)
        zc = K.gable_roof(base, (CX0 + CX1) / 2, (CY0 + CY1) / 2, CX1 - CX0, CY1 - CY0, CT, 1.15, axis="x", over=0.25,
                          ext=0.2, t=0.16, roof="coral", fill="trim_white", soffit="coral_dark")
        K.door(base, lit, "front", CY1, -0.45, G, w=0.65, h=1.5, C=((CX0 + CX1) / 2, 0), mat="aqua", lights=0)
        K.window(base, lit, "front", CY1, 0.45, 1.35, 0.55, 0.6, C=((CX0 + CX1) / 2, 0), style="cross", head=False)
        K.chimney(base, CX0 + 0.4, (CY0 + CY1) / 2 - 0.4, CT, 3.75, w=0.38, d=0.38, mat="stone_light", pot=False)
        K.path_strip(base, TX - 0.5, TX + 0.5, TY + 2.85, 3.6, G)
        K.stepping_stones(base, [(-2.0, 2.95), (-1.4, 3.3)], G)
        K.post_lantern(base, lit, TX + 1.25, 2.7, G, h=1.35)
        life_ring(base, "front", TY + 1.62, (TX, 0), 1.0, 3.3, r=0.3)
        # stage 2: anchor, buoys, grass, flowers by the cottage
        ex.box((2.5, 2.7, G + 0.55), (0.12, 0.12, 1.0), "metal")
        ex.box((2.5, 2.7, G + 0.95), (0.5, 0.1, 0.1), "metal")
        ex.box((2.5, 2.7, G + 0.12), (0.8, 0.12, 0.12), "metal")
        for s in (-1, 1):
            ex.box((2.5 + s * 0.4, 2.7, G + 0.25), (0.1, 0.12, 0.28), "metal", rot_xyz(y=-s * 30))
        for i, (x, y) in enumerate(((3.1, 1.95), (3.2, 3.1))):
            ex.cyl((x, y, G), 0.22, 0.32, ("coral", "trim_white")[i], sides=6)
            ex.cone((x, y, G + 0.32), 0.22, 0.25, ("trim_white", "coral")[i], sides=6)
        K.flower_bed(ex, -3.3, -1.5, 2.75, 3.15, ("flower_pink", "flower_yellow", "shell_pink"), z=G, n=3)
        for x, y in ((-3.1, -0.4), (-2.6, 0.2), (1.9, 2.0)):
            grass_tuft(ex, x, y, s=1.1)
        K.resident(res, (TX - 0.95, TY + 2.4, G), shirt="navy", hat="trim_white", s=0.62)

    BUILD_FN = {
        "ss_beach_hut": b_beach_hut, "ss_shell_shop": b_shell_shop, "ss_boathouse": b_boathouse,
        "ss_tide_pool_park": b_tide_pool_park, "ss_carousel_pier": b_carousel_pier, "ss_kite_dunes": b_kite_dunes,
        "ss_ferris_wheel": b_ferris_wheel, "ss_coral_lighthouse": b_coral_lighthouse,
    }

    # -------------------------------------------------------------- build / stats
    def build():
        sc, info = K.build_buildings("hac_seaside", BUILDINGS, BUILD_FN, palette_path=K.PALETTE_PATH)
        return sc, info

    def stats(info):
        st, ok = K.building_stats(info, BUILDINGS, tag="seaside")
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            print("[seaside] %-20s %-9s height %5.2f band %.1f-%.1f %s" % (bid, rar, h, lo, hi,
                                                                          "in band" if lo <= h <= hi else "OUT OF BAND"))
        return st, ok

    # -------------------------------------------------------------- renders
    ELEV, RZ = 28.0, 32.0

    def lineup(path, include=None, silhouette=False, res=(4600, 1900), spacing=9.6):
        n = len(BUILDINGS)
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
        for i, (bid, name, fam, rar, sig, hmax) in enumerate(BUILDINGS):
            x = xs[n - 1 - i]
            if not silhouette:
                K.tile(sc, x, 0, RZ)
            K.place_copy(sc, bid, x, 0, RZ, include)
            K.label(sc, "%s\n%s" % (name, rar), x, 8.4, ELEV, 0.78, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 10.2, ELEV, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def plot_view(path, res=(1800, 1400)):
        """the 8 on a 4 x 2 block of 8-stud cells, seen like the game camera (high 3/4, perspective)"""
        sc = K.new_render_scene("render_plot", res)
        order = IDS
        for i, bid in enumerate(order):
            cxi, cyi = i % 4, i // 4
            x, y = (1.5 - cxi) * 8.0, (cyi - 0.5) * 8.0 * -1
            K.tile(sc, x, y, 0)
            K.place_copy(sc, bid, x, y, 0)
        K.persp_camera(sc, (0, 0, 4.0), 62.0, 52.0, -20.0, lens=40)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def closeups(bids, path, res=(900, 1100)):
        import numpy as np
        tiles = []
        for bid in bids:
            sc = K.new_render_scene("render_close", res)
            K.tile(sc, 0, 0, 0)
            K.place_copy(sc, bid, 0, 0, 0)
            h = max(v["height"] for k, v in LAST_STATS.items() if k == bid) if bid in LAST_STATS else 10
            K.persp_camera(sc, (0, 0, h * 0.45), 11.0 + h * 1.25, 26.0, -32.0, lens=50)
            p = os.path.splitext(path)[0] + "_tmp_%s.png" % bid
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tiles.append(p)
        arrs = []
        for p in tiles:
            img = bpy.data.images.load(p, check_existing=False)
            a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(a)
            arrs.append(a.reshape(img.size[1], img.size[0], 4))
            bpy.data.images.remove(img)
            os.remove(p)
        full = np.concatenate(arrs, axis=1)
        out = bpy.data.images.new("stitch", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return path

    def downscale(src, dst, width):
        img = bpy.data.images.load(src, check_existing=False)
        w, h = img.size
        img.scale(width, max(1, int(round(h * width / w))))
        img.filepath_raw = dst
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    def renders(tag):
        out = {}
        p = os.path.join(EVID, "art_seaside_%s.png" % tag)
        lineup(p)
        K.greyscale_copy(p, os.path.join(EVID, "art_seaside_%s_grey.png" % tag))
        downscale(p, os.path.join(EVID, "art_seaside_%s_800.png" % tag), 800)
        lineup(os.path.join(EVID, "art_seaside_%s_silhouette.png" % tag), silhouette=True)
        lineup(os.path.join(EVID, "art_seaside_%s_0stars.png" % tag), include={"Base"})
        out["lineup"] = p
        return out

    LAST_STATS = {}

    def main(mode, arg=None):
        sc, info = build()
        st, ok = stats(info)
        LAST_STATS.update(st)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "ok", "inBand")}
                                      for b in st}}
        if mode == "lineup":
            result["renders"] = renders(arg or "lineup")
            return result
        if mode == "close":
            ids = arg.split(",") if arg else IDS
            result["close"] = closeups(ids, os.path.join(EVID, "art_seaside_close_%s.png" % (arg or "all").replace(",", "_")[:40]))
            return result
        if mode == "plot":
            result["plot"] = plot_view(os.path.join(EVID, "art_seaside_plotview.png"))
            return result
        # all: export + convert + manifest + renders + blend
        assert ok, "a building is over budget / envelope"
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, "art/blender/hac_seaside_v1.py")
        convert()
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        result["renders"] = renders("lineup_final")
        p = plot_view(os.path.join(EVID, "art_seaside_plotview.png"))
        downscale(p, os.path.join(EVID, "art_seaside_plotview_600.png"), 600)
        closeups(IDS[:4], os.path.join(EVID, "art_seaside_close_a.png"))
        closeups(IDS[4:], os.path.join(EVID, "art_seaside_close_b.png"))
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
SIG_NOTE = ("generic signature: NO Anim parts on purpose. src/client/Signature.luau plays the generic whole-model rise "
            "only for a model without Anim parts (an Anim part with no data track stays at rest).")


def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked) then the seaside manifest +
    studio/SeasideManifest.luau"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="seaside")
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = "seaside"
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/seaside_v1/rbxmesh/*.mesh + art/export/seaside_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/seaside_v1/ (one flat folder)")
    m["order"] = IDS
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = "seaside"
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
        if b.get("signature"):
            b["signatureNote"] = SIG_NOTE
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_seaside_v1.py (mode all) from art/export/seaside_v1/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh listed in the manifest (kit check: faces, 36-byte vertices, positive volume, UV columns ==
    colours, budget, parts) + seaside extras: envelope, mesh/palette files present, Luau manifest in sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and set(m["buildings"]) == set(IDS), "manifest ids"
    for bid, name, fam, rar, sig, hmax in BUILDINGS:
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig, bid
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert any(o["group"] == "stage1_lights" for o in b["objects"].values()), (bid, "no lights")
        print("  %-20s %-9s height %5.2f / %4.1f  band %s" % (bid, rar, hi[1], hmax, BANDS[rar]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/SeasideManifest.luau out of sync with manifest.json"
    print("[seaside] check OK: %d meshes, manifest + Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        MODE = _argv[0] if _argv else "all"
        RESULT = main(MODE, _argv[1] if len(_argv) > 1 else None)
        print("[seaside] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
