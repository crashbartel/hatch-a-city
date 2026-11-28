"""Hatch a City - Traditional Japanese v1 (shop egg #7, theme `japanese`, prefix jp_). Contract: docs/FREEBUILD_PASS.md
sections 0, 1, 4. Catalog: src/shared/Buildings.luau. Notes: docs/ART_JAPANESE.md.

  jp_machiya_house      Machiya Townhouse   Home   Common     two-storey townhouse, lattice shop window, pent roof
  jp_tea_stall          Tea Stall           Shop   Common     open stall, indigo curtain, red bench under a parasol
  jp_bamboo_teahouse    Bamboo Teahouse     Green  Rare       low teahouse, veranda, pond, tall bamboo grove behind
  jp_ryokan_inn         Ryokan Inn          Home   Rare       long two-storey inn, gabled entrance porch, lanterns
  jp_lantern_shop       Lantern Shop        Shop   Rare       street gable, glowing shopfront, row of hanging lanterns
  jp_garden_villa       Garden Villa        Home   Legendary  white + natural-wood hall, tall gable crown, drum bridge
  jp_three_tier_pagoda  Three-Tier Pagoda   Home   Legendary  three vermilion tiers, curved slate roofs, gold finial
  jp_blossom_castle     Blossom Castle      Home   Mythic     battered stone base, white four-storey keep, gables
  jp_lake_pavilion      Lake Pavilion       Green  Mythic     golden pavilion on piles over a pond, drum bridge
  jp_sky_pagoda         Sky Pagoda          Home   Celestial  five tiers, gold-edged roofs, glowing finial, blossoms
Mythic / Celestial use the parametric themed signatures japanese_mythic / japanese_celestial (worker 21); no Anim parts.

Same pipeline as the Seaside set (art/blender/hac_seaside_v1.py): the SHARED kit art/blender/hac_suburban_kit.py is
imported READ-ONLY and only re-pointed at runtime (never edited): its palette keeps the 39 suburban columns in place and
appends the japanese colours, written as art/export/japanese_v1/hac_japanese_palette.png; mesh prefix
rbxasset://HAC/japanese_v1/; Celestial envelope 27 / 4,200 tris. Front = Blender +Y (Roblox -Z), origin bottom centre,
design studs at FOOT 7.4, footprint <= 7.4. Four parts per building (Base, stage1_lights, stage2_extras,
stage3_resident), no Anim parts.

Original designs inspired only by the style of docs/reference/freebuild/theme_7_japanese.png; no real temple, no
religious symbols or text. "Pagoda" is used as an architecture word only.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_japanese_v1.py -- <mode>
Modes: lineup [tag]  build + stats + line-up renders (normal, grey, silhouette, 0 stars)
       close [ids]   perspective close-ups;  plot  game-camera block view;  scale  next to sb_foursquare
       all           build, export OBJ/FBX, convert .mesh v2.00, manifest + studio/JapaneseManifest.luau, renders, .blend
Plain Python 3:
  python art/blender/hac_japanese_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs
"""
import os, sys, json, math, random

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

EXPORT = os.path.join(PROJ, "art", "export", "japanese_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "freebuild")
BLEND = os.path.join(HERE, "hac_japanese_v1.blend")
LUAU = os.path.join(PROJ, "studio", "JapaneseManifest.luau")
BUILD_JSON = "japanese_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_japanese_palette.png"
MESH_PREFIX = "rbxasset://HAC/japanese_v1/"
FORMAT = "hac-japanese-v1/1"

# ------------------------------------------------------------------ palette: suburban columns 0..38 + japanese 39..
JAPANESE_COLOURS = [
    ("tile_slate",      "56657C", False),   # curved roof tiles (dark slate-blue)
    ("tile_dark",       "3B4456", False),   # ridge / roof shade, finial base
    ("vermilion",       "D8462F", False),   # posts, tier walls, railings
    ("vermilion_dark",  "A8331F", False),   # bracket bands, eave undersides
    ("plaster",         "F7F1E3", False),   # white plaster, roof edge line
    ("wood_natural",    "C99A66", False),   # verandas, natural posts
    ("wood_deep",       "5E4130", False),   # shoji grids, trunks
    ("gold",            "EDBB45", False),   # finial, ornaments
    ("gold_dark",       "C08F2C", False),
    ("lantern_stone",   "B9B4A8", False),   # stone lanterns, podium
    ("lantern_stone_dk", "8E897F", False),
    ("gravel",          "E6DFCD", False),   # raked gravel lot
    ("moss",            "7DAA55", False),
    ("pine",            "3F7A4A", False),
    ("blossom",         "F6B3C8", False),   # cherry blossom canopy
    ("blossom_light",   "FCD6E2", False),
    ("blossom_deep",    "E48AA8", False),
    ("bamboo",          "9DC25B", False),
    ("bamboo_dark",     "6E9440", False),
    ("water",           "6DBACB", False),
    ("koi",             "F28A3A", False),
    ("indigo",          "34497A", False),   # noren / resident clothes
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + JAPANESE_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.OPEN_BACKS = True                 # facade frames drop their hidden back face (kit 1.1 opt-in)
K.HEIGHT_LIMIT = dict(K.HEIGHT_LIMIT, Celestial=27.0)
K.BUDGET = dict(K.BUDGET, Celestial=4200)

BUILDINGS = [
    # id, name, family, rarity, signature, max height. Names / families / signatures = src/shared/Buildings.luau
    # (worker 09's catalog rows); envelope = docs/FREEBUILD_PASS.md section 4.
    ("jp_machiya_house", "Machiya Townhouse", "Home", "Common", None, 8.0),
    ("jp_tea_stall", "Tea Stall", "Shop", "Common", None, 8.0),
    ("jp_bamboo_teahouse", "Bamboo Teahouse", "Green", "Rare", None, 11.0),
    ("jp_ryokan_inn", "Ryokan Inn", "Home", "Rare", None, 11.0),
    ("jp_lantern_shop", "Lantern Shop", "Shop", "Rare", None, 11.0),
    ("jp_garden_villa", "Garden Villa", "Home", "Legendary", None, 15.0),
    ("jp_three_tier_pagoda", "Three-Tier Pagoda", "Home", "Legendary", None, 15.0),
    ("jp_blossom_castle", "Blossom Castle", "Home", "Mythic", "japanese_mythic", 19.0),
    ("jp_lake_pavilion", "Lake Pavilion", "Green", "Mythic", "japanese_mythic", 19.0),
    ("jp_sky_pagoda", "Sky Pagoda", "Home", "Celestial", "japanese_celestial", 27.0),
]
IDS = [b[0] for b in BUILDINGS]
BANDS = {"Common": (5.0, 8.0), "Rare": (8.5, 10.0), "Legendary": (12.0, 14.5), "Mythic": (17.0, 18.5),
         "Celestial": (21.0, 26.0)}
# scale reference for the renders only (built from the suburban rare file, never exported from here)
SCALE_REF = ("sb_foursquare", "Craftsman Foursquare", "Home", "Rare", None, 11.0)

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

    # -------------------------------------------------------------- local helpers (japanese pieces)
    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1 (any direction), cross-section w x h"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def rect_ring(cx, cy, hx, hy, z, per, lift=0.0, flare=0.0):
        """rectangular ring of 4 * per points (counter-clockwise from the back-left corner); corners lifted by
        `lift` and pushed out by `flare` (fraction), easing to zero at the middle of each side"""
        cs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
        pts = []
        for c in range(4):
            (ax, ay), (bx, by) = cs[c], cs[(c + 1) % 4]
            for j in range(per):
                t = j / per
                ex, ey = ax + (bx - ax) * t, ay + (by - ay) * t
                k = abs(2 * t - 1) ** 3
                pts.append(Vector((cx + hx * (1 + flare * k) * ex, cy + hy * (1 + flare * k) * ey, z + lift * k)))
        return pts

    def tri_caps(b, verts):
        """triangulate the ngon caps of a just-built (possibly concave) prism"""
        caps = [f for f in {f for v in verts for f in v.link_faces} if len(f.verts) > 4]
        if caps:
            bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def loft(b, rings, band_mats, cap_first, cap_last):
        """closed shell through rings (same point count); band_mats[i] colours the band between ring i and i+1;
        both end rings are closed with a centre fan (no ngons)"""
        bm = b.bm
        V = [[bm.verts.new(p) for p in r] for r in rings]
        n = len(rings[0])
        for i in range(len(V) - 1):
            a, c = V[i], V[i + 1]
            for j in range(n):
                k = (j + 1) % n
                b._face((a[j], a[k], c[k], c[j]), band_mats[i])
        for ring, mat, flip in ((V[0], cap_first, True), (V[-1], cap_last, False)):
            ctr = sum((v.co for v in ring), Vector()) / n
            cv = bm.verts.new(ctr)
            for j in range(n):
                k = (j + 1) % n
                b._face((ring[k], ring[j], cv) if flip else (ring[j], ring[k], cv), mat)

    def curved_hip(b, cx, cy, hx, hy, z, over, rise, top_hx, top_hy, t=0.2, lift=0.8, flare=0.06, n=3, per=3,
                   roof="tile_slate", rim="plaster", under="vermilion_dark", tips="tile_dark", tip_out=0.08,
                   ridge=None, ridge_ends=None):
        """THE theme roof: curved hip with upturned corners over a hx x hy (half sizes) wall. z = eave edge height;
        the surface sags (shallow at the eave, steeper towards the top) up to a rectangle top_hx x top_hy at
        z + rise (top_hy ~0.06 makes a ridge). White edge line (rim), coloured underside, turned-up tip blocks.
        ridge: colour of a ridge cap beam; ridge_ends: colour of upturned end ornaments. Returns the top height."""
        X0, Y0 = hx + over, hy + over
        top = []
        for k in range(n + 1):
            f = k / n
            top.append(rect_ring(cx, cy, X0 + (top_hx - X0) * f, Y0 + (top_hy - Y0) * f,
                                 z + rise * (0.3 * f + 0.7 * f * f), per, lift * (1 - f) ** 2, flare * (1 - f)))
        rim_ring = [v - Vector((0, 0, t)) for v in top[0]]
        und = rect_ring(cx, cy, hx - 0.02, hy - 0.02, z + 0.12, per)
        loft(b, list(reversed(top)) + [rim_ring, und], [roof] * n + [rim, under], roof, under)
        for c in range(4):
            p = top[0][c * per]
            d = Vector((p.x - cx, p.y - cy, 0)).normalized()
            b.box(p + d * tip_out + Vector((0, 0, 0.1)), (0.46, 0.16, 0.15), tips,
                  Matrix.Rotation(math.atan2(d.y, d.x), 3, "Z") @ rot_xyz(y=-40))
        zt = z + rise
        if ridge:
            L = 2 * top_hx + 0.2
            b.box((cx, cy, zt + 0.06), (L, 0.24, 0.2), ridge)
            if ridge_ends:
                for s in (-1, 1):
                    b.box((cx + s * (L / 2 - 0.05), cy, zt + 0.32), (0.18, 0.2, 0.6), ridge_ends,
                          rot_xyz(y=s * 18))
                    b.box((cx + s * (L / 2 - 0.22), cy, zt + 0.62), (0.3, 0.16, 0.16), ridge_ends,
                          rot_xyz(y=-s * 35))
        return zt

    def pagoda_roof(b, cx, cy, wall_half, z, over, rise, top_half, **kw):
        """square curved hip (pagoda storey roof)"""
        return curved_hip(b, cx, cy, wall_half, wall_half, z, over, rise, top_half, top_half, **kw)

    def curved_gable(b, cx, cy, w, d, z, rise, over=0.5, ext=0.35, t=0.18, axis="x", roof="tile_slate",
                     rim="plaster", under="wood_deep", fill=None, z_wall=None, ridge="tile_dark", ends=True):
        """sagging gable roof (shallow at the eaves, steep near the ridge). axis "x": ridge along X (eaves front and
        back); axis "y": ridge along Y (gable faces the front). w = wall length along the ridge, d = wall width
        across it, z = eave edge height. fill: gable infill colour (following the curved underside, bottom at
        z_wall). Returns the ridge height."""
        D = d / 2 + over

        def H(a):
            f = 1 - abs(a) / D
            return z + rise * (0.3 * f + 0.7 * f * f)
        ys = [-D, -0.62 * D, -0.28 * D, 0.0, 0.28 * D, 0.62 * D, D]
        prof = [(y, H(y)) for y in ys] + [(y, H(y) - t) for y in reversed(ys)]
        mats = [roof] * 6 + [rim] + [under] * 6 + [rim]
        M = Matrix.Translation((cx, cy, 0))
        if axis == "y":
            M = M @ Matrix.Rotation(math.radians(90), 4, "Z")
        vs = b.prism_x(prof, -w / 2 - ext, w / 2 + ext, roof, M, edge_mats=mats, cap=rim)
        tri_caps(b, vs)
        if fill:
            hw = d / 2
            zw = z_wall if z_wall is not None else z
            fp = [(-hw, zw), (hw, zw)] + [(y, H(y) - t - 0.03) for y in (hw, 0.5 * hw, 0.0, -0.5 * hw, -hw)]
            vs = b.prism_x(fp, -w / 2, w / 2, fill, M)
            tri_caps(b, vs)
        zr = H(0)
        if ridge:
            L = w + 2 * ext + 0.15
            Rm = M.to_3x3()
            b.box(M @ Vector((0, 0, zr + 0.05)), (L, 0.26, 0.2), ridge, Rm)
            if ends:
                for s in (-1, 1):
                    b.box(M @ Vector((s * L / 2, 0, zr + 0.22)), (0.22, 0.3, 0.42), ridge, Rm @ rot_xyz(y=s * 25))
        return zr

    def fac(body, side):
        """facade frame of a wall box body = (x0, x1, y0, y1): returns (R, at, dist, C) for kit facade calls"""
        x0, x1, y0, y1 = body
        if side in ("front", "back"):
            C, dist = ((x0 + x1) / 2, 0), (y1 if side == "front" else -y0)
        else:
            C, dist = (0, (y0 + y1) / 2), (x1 if side == "right" else -x0)
        R, at = facade(side, dist, C)
        return R, at, dist, C

    def win(b, lit, body, side, u, v, w, h, cols=3, rows=2, frame="wood_deep"):
        R, at, dist, C = fac(body, side)
        shoji(b, lit, side, dist, u, v, w, h, C=C, frame=frame, cols=cols, rows=rows)

    def posts(b, body, z0, z1, mat="wood_natural", t=0.24, extra_x=()):
        """corner posts (+ extra front posts at x positions)"""
        x0, x1, y0, y1 = body
        for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)] + [(x, y1) for x in extra_x]:
            b.box((x, y, (z0 + z1) / 2), (t, t, z1 - z0), mat)

    def rail_rect(b, cx, cy, hx, hy, z, mat="vermilion", w=0.09):
        cs = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        for i in range(4):
            (ax, ay), (bx, by) = cs[i], cs[(i + 1) % 4]
            beam(b, (cx + ax, cy + ay, z), (cx + bx, cy + by, z), w, w, mat)

    def noren(b, body, u, v_top, w, n=3, h=0.6, mat="indigo"):
        """split shop curtain (no text): n strips hanging from v_top"""
        R, at, dist, C = fac(body, "front")
        sw = w / n
        for i in range(n):
            b.box(at(u - w / 2 + sw * (i + 0.5), 0.14, v_top - h / 2), (sw - 0.04, 0.04, h), mat, R)

    def red_lantern(b, lit, x, y, z_top, drop=0.15, r=0.2, h=0.42):
        """hanging vermilion paper lantern with a glowing band"""
        b.cyl((x, y, z_top - drop - 0.05), r * 0.6, drop + 0.05, "wood_deep", sides=4, r2=0.03)
        b.cyl((x, y, z_top - drop - 0.05 - h), r, h, "vermilion", sides=6)
        lit.cyl((x, y, z_top - drop - 0.05 - h * 0.62), r * 1.04, h * 0.2, "lit", sides=6)

    def pine_tree(b, x, y, z=G, h=2.6, r=0.75, lean=12):
        """cloud-pruned pine: leaning trunk + three flattened needle pads"""
        b.cyl((x, y, z), 0.13, h * 0.8, "wood_deep", sides=5, r2=0.08, R=rot_xyz(y=lean))
        tx = x + math.sin(math.radians(lean)) * h * 0.8
        for px, dz, rr in ((x - 0.35, 0.45, 1.0), (x + 0.3, 0.7, 0.8), (tx, 0.95, 0.65)):
            b.ico((px, y, z + h * dz), r * rr, "pine", sub=1, scale_=(1.25, 1.0, 0.45), under="leaf_dark")

    def pond(b, x, y, rx, ry, z=G, sides=10):
        b.cyl((x, y, z - 0.05), rx + 0.14, 0.12, "lantern_stone_dk", sides=sides, scale_=(1, ry / rx, 1))
        b.cyl((x, y, z - 0.03), rx, 0.12, "water", sides=sides, scale_=(1, ry / rx, 1))

    def arch_bridge(b, p0, p1, z0, z1, rise, width=0.85, n=4, deck="wood_natural", rail="vermilion"):
        """arched (drum) bridge from p0 to p1: deck segments + vermilion side rails + end posts"""
        P0, P1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
        d = (P1 - P0).normalized()
        sd = Vector((-d.y, d.x, 0)) * (width / 2)
        pts = []
        for i in range(n + 1):
            f = i / n
            q = P0.lerp(P1, f)
            pts.append(Vector((q.x, q.y, z0 + (z1 - z0) * f + rise * math.sin(math.pi * f))))
        for i in range(n):
            beam(b, pts[i], pts[i + 1], width, 0.14, deck)
            for s in (-1, 1):
                beam(b, pts[i] + sd * s + Vector((0, 0, 0.5)), pts[i + 1] + sd * s + Vector((0, 0, 0.5)), 0.09, 0.09,
                     rail)
        for q in (pts[0], pts[-1]):
            for s in (-1, 1):
                b.box(q + sd * s + Vector((0, 0, 0.3)), (0.13, 0.13, 0.62), rail)

    def cloud(b, x, y, z, r=0.5):
        """soft white cloud puff (sky theme)"""
        b.ico((x, y, z), r, "plaster", sub=1, scale_=(1.3, 1.0, 0.7))
        b.ico((x + r * 0.8, y + 0.1, z - r * 0.1), r * 0.7, "plaster", sub=1, scale_=(1.2, 1.0, 0.7))

    def shoji(b, lit, side, dist, u, v, w, h, C=(0, 0), frame="wood_deep", cols=3, rows=2):
        """shoji-style window: dark wood frame, glowing paper pane (lit), wood grid (cols x rows cells)"""
        R, at = facade(side, dist, C)
        b.fbox(at(u, 0.02, v), (w + 0.16, 0.08, h + 0.16), frame, R)
        lit.box(at(u, 0.07, v), (w, 0.04, h), "lit", R)
        for i in range(1, cols):
            b.box(at(u - w / 2 + w * i / cols, 0.1, v), (0.06, 0.05, h), frame, R)
        for i in range(1, rows):
            b.box(at(u, 0.1, v - h / 2 + h * i / rows), (w, 0.05, 0.06), frame, R)

    def tier_body(b, lit, cx, cy, half, z0, z1, wins, frieze=0.42, post="vermilion_dark", wall="vermilion",
                  posts=True):
        """one pagoda storey: vermilion walls, darker corner posts, white plaster frieze under the eave, a bracket
        band, shoji windows. wins = [(side, u, v, w, h)]"""
        b.bounds(cx - half, cx + half, cy - half, cy + half, z0, z1, wall)
        for sx in (-1, 1):
            for sy in (-1, 1):
                if posts:
                    b.box((cx + sx * half, cy + sy * half, (z0 + z1) / 2), (0.3, 0.3, z1 - z0), post)
        zf = z1 - 0.32
        b.bounds(cx - half - 0.04, cx + half + 0.04, cy - half - 0.04, cy + half + 0.04, zf - frieze, zf, "plaster")
        b.bounds(cx - half - 0.16, cx + half + 0.16, cy - half - 0.16, cy + half + 0.16, zf, z1, "vermilion_dark")
        for win in wins:
            side, u, v, w, h = win[:5]
            cols, rows = (win[5] if len(win) > 5 else (3, 2))
            shoji(b, lit, side, half, u, v, w, h, C=(cx, cy), cols=cols, rows=rows)

    def balcony(b, cx, cy, half, z, h=0.42, mat="vermilion", deck="wood_natural"):
        """thin deck ring + railing around a storey (sits on the roof below)"""
        b.bounds(cx - half, cx + half, cy - half, cy + half, z - 0.1, z, deck)
        cs = [(-half, -half), (half, -half), (half, half), (-half, half)]
        for i in range(4):
            x0, y0 = cs[i]
            x1, y1 = cs[(i + 1) % 4]
            beam(b, (cx + x0, cy + y0, z + h), (cx + x1, cy + y1, z + h), 0.1, 0.09, mat)

    def finial(b, cx, cy, z0, h, rings=6):
        """golden ringed finial: dark base block, bowl, pole with rings, jewel top. Returns the top height."""
        b.bounds(cx - 0.32, cx + 0.32, cy - 0.32, cy + 0.32, z0 - 0.2, z0 + 0.3, "tile_dark")
        b.cyl((cx, cy, z0 + 0.3), 0.18, 0.3, "gold_dark", sides=6, r2=0.34)
        b.cyl((cx, cy, z0 + 0.6), 0.07, h - 1.0, "gold", sides=4, rot=45)
        for i in range(rings):
            zz = z0 + 1.0 + i * (h - 2.1) / (rings - 1)
            r = 0.34 - 0.025 * i
            b.cyl((cx, cy, zz), r, 0.09, "gold", sides=4, rot=45)
        b.ico((cx, cy, z0 + h - 0.25), 0.22, "gold", sub=1, scale_=(1, 1, 1.15))
        return z0 + h

    def stone_lantern(b, lit, x, y, z=G, s=1.0):
        """original low-poly stone garden lantern: base, post, platform, glowing firebox, pyramid cap, knob"""
        b.cyl((x, y, z), 0.32 * s, 0.14 * s, "lantern_stone_dk", sides=6)
        b.cyl((x, y, z + 0.14 * s), 0.11 * s, 0.6 * s, "lantern_stone", sides=6)
        zp = z + 0.74 * s
        b.cyl((x, y, zp), 0.3 * s, 0.1 * s, "lantern_stone", sides=6)
        b.box((x, y, zp + 0.25 * s), (0.3 * s, 0.3 * s, 0.32 * s), "lantern_stone")
        lit.box((x, y, zp + 0.25 * s), (0.36 * s, 0.18 * s, 0.2 * s), "lit")
        lit.box((x, y, zp + 0.25 * s), (0.18 * s, 0.36 * s, 0.2 * s), "lit")
        b.cone((x, y, zp + 0.4 * s), 0.42 * s, 0.32 * s, "lantern_stone_dk", sides=6, rot=30)
        b.ico((x, y, zp + 0.78 * s), 0.08 * s, "lantern_stone", sub=1)
        return zp + 0.86 * s

    def paper_lantern(b, lit, x, y, z_top, drop=0.2, r=0.18, h=0.36):
        """hanging round paper lantern (glowing body in lit, wood caps in base)"""
        b.cyl((x, y, z_top - drop - 0.05), r * 0.7, drop + 0.05, "wood_deep", sides=4, r2=0.03)
        lit.cyl((x, y, z_top - drop - 0.05 - h), r, h, "lit", sides=6)
        b.cyl((x, y, z_top - drop - h - 0.1), r * 0.7, 0.05, "wood_deep", sides=6)

    def blossom_tree(b, x, y, z=G, h=3.2, r=0.95, lean=(0.25, 0.1), seed=0):
        """cherry blossom tree: crooked two-part trunk + clustered pink canopy. Returns the canopy top."""
        rnd = random.Random(seed)
        p0 = Vector((x, y, z))
        p1 = p0 + Vector((lean[0] * 0.4, lean[1] * 0.4, h * 0.45))
        p2 = p1 + Vector((lean[0], lean[1], h * 0.3))
        b.cyl(p0, 0.16, (p1 - p0).length + 0.05, "wood_deep", sides=5, r2=0.12,
              R=Vector((0, 0, 1)).rotation_difference((p1 - p0).normalized()).to_matrix())
        b.cyl(p1, 0.12, (p2 - p1).length + 0.05, "wood_deep", sides=5, r2=0.08,
              R=Vector((0, 0, 1)).rotation_difference((p2 - p1).normalized()).to_matrix())
        c = p2 + Vector((0, 0, r * 0.35))
        b.ico(c, r, "blossom", sub=1, scale_=(1.15, 1.0, 0.72), under="blossom_deep",
              R=rot_xyz(z=rnd.uniform(0, 60)))
        b.ico(c + Vector((-r * 0.65, r * 0.25, -r * 0.2)), r * 0.62, "blossom_light", sub=1, under="blossom_deep",
              scale_=(1, 1, 0.8))
        b.ico(c + Vector((r * 0.55, -r * 0.35, r * 0.15)), r * 0.58, "blossom_light", sub=1, under="blossom",
              scale_=(1, 1, 0.8))
        return c.z + r * 0.8

    def bamboo(b, pts, z=G):
        """bamboo cluster: thin 4-sided canes with a node ring and a few leaf blades at the top"""
        for i, (x, y, h) in enumerate(pts):
            b.cyl((x, y, z), 0.07, h, ("bamboo", "bamboo_dark")[i % 2], sides=4, rot=45)
            for k in range(1):
                a = math.radians(60 + 140 * k + 40 * i)
                d = Vector((math.cos(a), math.sin(a), 0))
                beam(b, (x, y, z + h - 0.15 - 0.35 * k), (x + d.x * 0.45, y + d.y * 0.45, z + h - 0.35 - 0.35 * k),
                     0.18, 0.03, "moss")

    def moss_mound(b, x, y, r, z=G, mat="moss"):
        b.ico((x, y, z + 0.02), r, mat, sub=1, scale_=(1.2, 1.0, 0.45), under="pine", cut=-0.1)

    def finial2(b, cx, cy, z0, h, rings=6, r0=0.42, pole=0.11, jewel=0.26, lit=None):
        """thick two-tone golden ringed finial (reads at game distance): dark base block, bowl, pole, alternating
        gold / dark-gold rings, jewel top (glowing when `lit` is given). Returns the top height."""
        b.bounds(cx - 0.36, cx + 0.36, cy - 0.36, cy + 0.36, z0 - 0.2, z0 + 0.3, "tile_dark")
        b.cyl((cx, cy, z0 + 0.3), 0.22, 0.34, "gold_dark", sides=6, r2=r0 + 0.04)
        b.cyl((cx, cy, z0 + 0.64), pole, h - 1.0, "gold", sides=4, rot=45)
        for i in range(rings):
            zz = z0 + 1.0 + i * (h - 2.2) / (rings - 1)
            b.cyl((cx, cy, zz), r0 - 0.03 * i, 0.13, ("gold", "gold_dark")[i % 2], sides=4, rot=45)
        if lit is not None:
            lit.ico((cx, cy, z0 + h - jewel * 1.1), jewel, "lit", sub=1, scale_=(1, 1, 1.2))
        else:
            b.ico((cx, cy, z0 + h - jewel * 1.1), jewel, "gold", sub=1, scale_=(1, 1, 1.2))
        return z0 + h

    # ============================================================== Common 1: Machiya Townhouse (Home)
    def b_machiya_house(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="gravel")
        X0, X1, Y0, Y1 = -2.9, 2.9, -2.4, 1.4
        body = (X0, X1, Y0, Y1)
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G - 0.02, 0.5, "lantern_stone_dk")
        base.bounds(X0, X1, Y0, Y1, 0.5, 2.75, "wood_natural")
        posts(base, body, 0.5, 2.75, mat="wood_deep", t=0.26)
        R, at, dist, C = fac(body, "front")
        # wide lattice shop window (koshi): glowing panel behind dark slats
        base.fbox(at(-1.5, 0.02, 1.6), (2.5, 0.08, 1.7), "wood_deep", R)
        lit.box(at(-1.5, 0.07, 1.6), (2.3, 0.04, 1.5), "lit", R)
        for i in range(7):
            base.box(at(-2.55 + 2.1 * (i + 0.5) / 7, 0.11, 1.6), (0.1, 0.05, 1.5), "wood_deep", R)
        # entrance with a warm doorway + indigo curtain
        base.fbox(at(0.8, 0.02, 1.48), (1.25, 0.08, 1.96), "wood_deep", R)
        lit.box(at(0.8, 0.07, 1.42), (1.02, 0.04, 1.8), "lit", R)
        noren(base, body, 0.8, 2.32, 1.0, n=3, h=0.55)
        win(base, lit, body, "front", 2.2, 1.65, 0.75, 0.85, cols=2, rows=2)
        win(base, lit, body, "right", 0.0, 1.65, 1.5, 0.9, cols=3, rows=2)
        win(base, lit, body, "left", 0.0, 1.65, 1.5, 0.9, cols=3, rows=2)
        # upper storey (set back) + pent roof in front of it
        U = (X0 + 0.1, X1 - 0.1, Y0 + 0.1, Y1 - 0.35)
        K.shed_roof(base, X0 - 0.22, X1 + 0.22, U[3] - 0.05, Y1 + 0.9, 2.55, 3.1, low="front", t=0.14,
                    roof="tile_slate", trim="plaster", soffit="wood_deep")
        base.bounds(U[0], U[1], U[2], U[3], 2.75, 4.75, "plaster")
        posts(base, U, 2.75, 4.75, mat="wood_deep", t=0.18)
        base.bounds(U[0] - 0.05, U[1] + 0.05, U[2] - 0.05, U[3] + 0.05, 4.55, 4.75, "wood_deep")
        win(base, lit, U, "front", -1.3, 3.8, 1.55, 0.95, cols=4, rows=2)
        win(base, lit, U, "front", 1.3, 3.8, 1.55, 0.95, cols=4, rows=2)
        win(base, lit, U, "left", 0.0, 3.8, 1.2, 0.8, cols=3, rows=2)
        curved_gable(base, 0, (U[2] + U[3]) / 2, U[1] - U[0], U[3] - U[2], 4.65, 1.45, over=0.7, ext=0.38,
                     fill="plaster", z_wall=4.7)
        paper_lantern(base, lit, 2.35, Y1 + 0.72, 2.62, drop=0.12, r=0.2, h=0.4)
        K.stepping_stones(base, [(0.8, 2.45), (0.55, 3.15, 12)], G, mat="lantern_stone")
        # stage 2: potted pine, bench, moss, little blossom bush
        ex.cyl((-2.35, 2.25, G), 0.28, 0.4, "wood_natural", sides=6, r2=0.32)
        ex.ico((-2.35, 2.25, G + 0.72), 0.42, "pine", sub=1, scale_=(1.2, 1, 0.6), under="leaf_dark")
        ex.bounds(-1.6, -0.5, 2.2, 2.55, G, G + 0.42, "wood_natural")
        ex.bounds(-1.65, -0.45, 2.15, 2.6, G + 0.42, G + 0.5, "wood_deep")
        ex.ico((2.85, 2.7, G + 0.35), 0.45, "blossom", sub=1, scale_=(1.1, 1, 0.75), under="blossom_deep")
        moss_mound(ex, 1.9, 3.15, 0.3)
        K.resident(res, (-0.1, 2.55, G), shirt="indigo", s=0.62, detail=False)

    # ============================================================== Common 2: Tea Stall (Shop)
    def b_tea_stall(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="gravel")
        X0, X1, Y0, Y1 = -2.7, 1.2, -2.6, 0.6
        body = (X0, X1, Y0, Y1)
        base.bounds(X0 - 0.05, X1 + 0.05, Y0 - 0.05, Y1 + 0.05, G - 0.02, 0.35, "lantern_stone_dk")
        ZT = 3.4
        base.bounds(X0, X1, Y0, Y0 + 0.25, 0.35, ZT, "plaster")
        base.bounds(X0, X0 + 0.2, Y0, Y1 - 0.7, 0.35, ZT, "wood_natural")
        base.bounds(X1 - 0.2, X1, Y0, Y1 - 0.7, 0.35, ZT, "wood_natural")
        for x in (X0 + 0.11, X1 - 0.11):
            base.box((x, Y1 - 0.12, (0.35 + ZT) / 2), (0.24, 0.24, ZT - 0.35), "wood_deep")
        base.bounds(X0, X1, Y1 - 0.26, Y1, ZT - 0.3, ZT, "wood_deep")
        # warm interior back wall + shelf with tea jars
        lit.box(((X0 + X1) / 2, Y0 + 0.28, 1.95), (3.3, 0.04, 1.75), "lit")
        base.bounds(X0 + 0.3, X1 - 0.3, Y0 + 0.3, Y0 + 0.55, 1.35, 1.43, "wood_deep")
        for i, m in enumerate(("vermilion", "tile_dark", "moss", "vermilion")):
            base.cyl((X0 + 0.7 + 0.8 * i, Y0 + 0.43, 1.43), 0.14, 0.3, m, sides=6)
        # counter + kettle + cups
        base.bounds(X0 + 0.22, X1 - 0.22, Y1 - 0.65, Y1 - 0.25, 0.35, 1.2, "wood_natural")
        base.bounds(X0 + 0.15, X1 - 0.15, Y1 - 0.7, Y1 - 0.18, 1.2, 1.3, "wood_deep")
        base.cyl((-1.7, Y1 - 0.45, 1.3), 0.2, 0.28, "tile_dark", sides=6, r2=0.15)
        base.box((-1.7, Y1 - 0.45, 1.65), (0.32, 0.04, 0.04), "wood_deep")
        for x in (-0.6, -0.25):
            base.cyl((x, Y1 - 0.42, 1.3), 0.08, 0.12, "plaster", sides=5)
        noren(base, body, 0.0, ZT - 0.3, X1 - X0 - 0.5, n=5, h=0.55)
        curved_gable(base, (X0 + X1) / 2, (Y0 + Y1) / 2, X1 - X0, Y1 - Y0, ZT, 1.5, over=0.72, ext=0.4,
                     fill="plaster", z_wall=ZT)
        paper_lantern(base, lit, X0 + 0.15, Y1 + 0.42, ZT - 0.08, drop=0.12, r=0.2, h=0.4)
        # red-cloth bench under a big vermilion parasol (the stall's signature)
        base.bounds(1.75, 3.2, -0.6, 0.0, G, G + 0.4, "wood_natural")
        base.bounds(1.7, 3.25, -0.65, 0.05, G + 0.4, G + 0.48, "vermilion")
        base.bounds(1.7, 3.25, 0.03, 0.08, G + 0.18, G + 0.48, "vermilion")
        # A16 (M10): parasol moved forward (it hid behind the roof from the street side)
        base.cyl((2.45, 0.35, G), 0.05, 2.75, "wood_deep", sides=4)
        base.cone((2.45, 0.35, G + 2.3), 1.12, 0.6, "vermilion", sides=10, under="vermilion_dark")
        base.ico((2.45, 0.35, G + 2.95), 0.1, "gold", sub=1)
        # A16 (M10): the back was a bare plaster wall: wood wainscot, posts and tie beam, a dark lattice window
        Rb, atb, _, _ = fac(body, "back")
        base.box(atb(0, 0.03, 0.95), (X1 - X0, 0.06, 1.2), "wood_natural", Rb)
        base.box(atb(0, 0.06, 1.6), (X1 - X0 + 0.1, 0.12, 0.14), "wood_deep", Rb)
        for u in (-1.0, 1.0):
            base.box(atb(u, 0.06, (0.35 + ZT) / 2), (0.16, 0.12, ZT - 0.35), "wood_deep", Rb)
        base.fbox(atb(0, 0.02, 2.45), (1.3, 0.08, 0.85), "wood_deep", Rb)
        base.box(atb(0, 0.06, 2.45), (1.1, 0.04, 0.65), "tile_dark", Rb)
        for i in range(4):
            base.box(atb(-0.55 + 1.1 * (i + 0.5) / 4, 0.09, 2.45), (0.07, 0.05, 0.65), "wood_deep", Rb)
        # stage 2: stool, tea crates, potted bamboo, moss
        ex.bounds(2.3, 2.9, 1.2, 1.7, G, G + 0.4, "wood_natural")
        ex.bounds(2.25, 2.95, 1.15, 1.75, G + 0.4, G + 0.46, "vermilion")
        ex.bounds(-3.3, -2.8, 1.3, 1.9, G, G + 0.5, "wood_natural")
        ex.bounds(-3.25, -2.85, 1.35, 1.85, G + 0.5, G + 0.56, "moss")
        ex.cyl((-2.9, 2.75, G), 0.25, 0.35, "lantern_stone_dk", sides=6)
        bamboo(ex, [(-2.95, 2.7, 1.8), (-2.8, 2.85, 1.4)], z=G + 0.35)
        moss_mound(ex, 3.0, 2.9, 0.32)
        K.resident(res, (-0.9, Y1 - 1.0, 0.35), shirt="vermilion", apron="plaster", s=0.62, detail=False)

    # ============================================================== Rare 1: Bamboo Teahouse (Green)
    def b_bamboo_teahouse(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="moss")
        pond(base, -1.75, 1.75, 1.35, 1.0)
        for x, y, a in ((-2.15, 1.55, 20), (-1.45, 2.05, -30)):
            base.box((x, y, G + 0.1), (0.22, 0.09, 0.05), "koi", rot_xyz(z=a))
        # teahouse on a stone base with a front veranda
        X0, X1, Y0, Y1 = -0.45, 2.45, -1.8, 0.7
        body = (X0, X1, Y0, Y1)
        cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + 0.05, G - 0.02, 0.72, "lantern_stone")
        base.bounds(X0 - 0.1, X1 + 0.1, Y1, Y1 + 0.8, 0.6, 0.72, "wood_natural")
        base.bounds(X0, X1, Y1, Y1 + 0.7, G - 0.02, 0.6, "wood_deep")
        base.bounds(X0, X1, Y0, Y1, 0.72, 3.0, "plaster")
        posts(base, body, 0.72, 3.0, mat="wood_natural", t=0.22)
        win(base, lit, body, "front", -0.72, 1.78, 1.25, 1.75, cols=3, rows=3)
        win(base, lit, body, "front", 0.72, 1.78, 1.25, 1.75, cols=3, rows=3)
        win(base, lit, body, "right", 0.0, 1.85, 1.6, 1.2, cols=3, rows=2)
        K.round_window(base, lit, "left", -X0, 0.0, 1.9, r=0.55, C=(0, cy), frame="wood_deep", sides=8)
        curved_hip(base, cx, cy, (X1 - X0) / 2, (Y1 - Y0) / 2, 2.95, 0.72, 1.55, 0.4, 0.06, lift=0.6,
                   ridge="tile_dark", ridge_ends="tile_dark")
        # tall bamboo grove behind (height read) with leafy tops
        canes = [(-3.2, -2.3, 7.4), (-2.75, -2.95, 8.6), (-2.1, -3.3, 9.2), (-1.4, -2.85, 8.0), (-0.7, -3.3, 8.9),
                 (0.3, -3.3, 7.6), (1.3, -3.25, 6.6), (2.6, -3.3, 5.8), (-3.3, -1.3, 6.4)]
        for i, (x, y, h) in enumerate(canes):
            base.cyl((x, y, G), 0.08, h, ("bamboo", "bamboo_dark")[i % 2], sides=4, rot=45)
            a0 = math.atan2(-y, -x)          # leaves fan towards the lot centre (stay inside the footprint)
            for k, da in enumerate((-0.9, 0.7)):
                a = a0 + da + 0.3 * (i % 3)
                L = 0.95 - 0.15 * k
                beam(base, (x, y, G + h - 0.05 - 0.5 * k),
                     (x + L * math.cos(a), y + L * math.sin(a), G + h - 0.55 - 0.5 * k), 0.34, 0.04,
                     ("moss", "bamboo")[(i + k) % 2])
        # bamboo water spout + stone basin by the pond
        base.cyl((-0.5, 2.85, G), 0.28, 0.35, "lantern_stone_dk", sides=6)
        beam(base, (-0.5, 2.55, G + 0.95), (-0.5, 2.95, G + 0.55), 0.1, 0.1, "bamboo")
        base.box((-0.5, 2.5, G + 0.5), (0.08, 0.08, 1.0), "bamboo_dark")
        stone_lantern(base, lit, -3.05, 0.15, s=0.85)
        K.stepping_stones(base, [(1.0, 2.05), (0.75, 2.85, 15)], G, mat="lantern_stone")
        # low bamboo fence (front right)
        for x in (1.8, 2.6, 3.35):
            base.box((x, 3.25, G + 0.4), (0.09, 0.09, 0.8), "bamboo_dark")
        for z in (0.35, 0.7):
            base.box((2.58, 3.25, G + z), (1.6, 0.07, 0.07), "bamboo")
        # stage 2: lotus pads, moss, blossom bush, stone
        for x, y in ((-2.3, 2.15), (-1.2, 1.3)):
            ex.cyl((x, y, G + 0.08), 0.24, 0.03, "moss", sides=6)
        ex.ico((-1.2, 1.3, G + 0.2), 0.1, "blossom_light", sub=1)
        moss_mound(ex, 3.05, 1.6, 0.38)
        ex.ico((3.0, -1.3, G + 0.45), 0.55, "blossom", sub=1, scale_=(1, 1, 0.8), under="blossom_deep")
        K.resident(res, (1.6, Y1 + 0.42, 0.72), shirt="moss", s=0.62, detail=False)

    # ============================================================== Rare 2: Ryokan Inn (Home)
    def b_ryokan_inn(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="gravel")
        X0, X1, Y0, Y1 = -3.1, 3.1, -2.7, 0.65
        body = (X0, X1, Y0, Y1)
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G - 0.02, 0.45, "lantern_stone_dk")
        base.bounds(X0, X1, Y0, Y1, 0.45, 3.3, "plaster")
        posts(base, body, 0.45, 3.3, mat="wood_natural", t=0.24)
        win(base, lit, body, "front", -2.1, 1.85, 1.6, 1.7, cols=3, rows=2)
        win(base, lit, body, "front", 2.1, 1.85, 1.6, 1.7, cols=3, rows=2)
        R, at, dist, C = fac(body, "front")
        base.fbox(at(0, 0.02, 1.55), (1.5, 0.08, 2.2), "wood_deep", R)
        lit.box(at(0, 0.07, 1.5), (1.28, 0.04, 2.0), "lit", R)
        noren(base, body, 0, 2.5, 1.25, n=3, h=0.6)
        win(base, lit, body, "right", 0.0, 1.85, 1.8, 1.2, cols=3, rows=2)
        win(base, lit, body, "left", 0.0, 1.85, 1.8, 1.2, cols=3, rows=2)
        U = (-2.65, 2.65, Y0 + 0.1, Y1 - 0.45)
        K.shed_roof(base, X0 - 0.2, X1 + 0.2, U[3] - 0.05, Y1 + 0.75, 3.15, 3.7, low="front", t=0.14,
                    roof="tile_slate", trim="plaster", soffit="wood_deep")
        base.bounds(U[0], U[1], U[2], U[3], 3.3, 6.05, "plaster")
        for u in (-1.75, 0.0, 1.75):
            win(base, lit, U, "front", u, 4.75, 1.35, 1.15, cols=2, rows=2)
        win(base, lit, U, "right", 0.0, 4.75, 1.4, 1.0, cols=2, rows=2)
        win(base, lit, U, "left", 0.0, 4.75, 1.4, 1.0, cols=2, rows=2)
        beam(base, (U[0], U[3] + 0.32, 4.2), (U[1], U[3] + 0.32, 4.2), 0.1, 0.1, "wood_natural")
        for x in (-2.6, 2.6):
            base.box((x, U[3] + 0.32, 3.95), (0.1, 0.1, 0.5), "wood_natural")
        curved_hip(base, 0, (U[2] + U[3]) / 2, (U[1] - U[0]) / 2, (U[3] - U[2]) / 2, 5.95, 0.5, 2.6, 1.4, 0.06,
                   lift=0.7, flare=0.03, tip_out=0.0, ridge="tile_dark")
        # entrance porch: small front-facing gable on two posts with lanterns
        for x in (-0.85, 0.85):
            base.cyl((x, Y1 + 1.45, G), 0.1, 2.9, "wood_natural", sides=6)
        base.bounds(-1.0, 1.0, Y1 + 1.35, Y1 + 1.55, 2.9, 3.1, "wood_deep")
        curved_gable(base, 0, Y1 + 0.85, 1.6, 2.0, 3.05, 0.95, over=0.3, ext=0.25, axis="y", fill="plaster",
                     z_wall=3.05, ends=False)
        for x in (-0.55, 0.55):
            paper_lantern(base, lit, x, Y1 + 1.45, 2.9, drop=0.1, r=0.17, h=0.36)
        K.porch_steps(base, 0, Y1 + 1.55, 0.45, w=1.4, n=1, tread=0.3, mat="lantern_stone", z_ground=G)
        pine_tree(base, -2.35, 2.55, h=2.6, r=0.62)
        stone_lantern(base, lit, 2.6, 2.6, s=0.9)
        K.stepping_stones(base, [(0.1, 3.05, 10)], G, mat="lantern_stone")
        # stage 2: umbrellas in a stand, bench, moss
        ex.cyl((1.45, Y1 + 0.55, G), 0.18, 0.5, "wood_natural", sides=5)
        for dx, m in ((-0.06, "vermilion"), (0.07, "indigo")):
            ex.box((1.45 + dx, Y1 + 0.55, G + 0.8), (0.07, 0.07, 0.9), m, rot_xyz(y=dx * 120))
        ex.bounds(-2.2, -1.2, Y1 + 0.4, Y1 + 0.75, G, G + 0.42, "wood_natural")
        moss_mound(ex, -1.5, 3.2, 0.32)
        moss_mound(ex, 1.6, 3.2, 0.3)
        K.resident(res, (1.0, 2.6, G), shirt="indigo", s=0.62, detail=False)

    # ============================================================== Rare 3: Lantern Shop (Shop)
    def b_lantern_shop(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="gravel")
        X0, X1, Y0, Y1 = -2.35, 2.35, -2.6, 1.0
        body = (X0, X1, Y0, Y1)
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G - 0.02, 0.35, "lantern_stone_dk")
        base.bounds(X0, X1, Y0, Y1, 0.35, 3.2, "wood_natural")
        posts(base, body, 0.35, 3.2, mat="wood_deep", t=0.26)
        R, at, dist, C = fac(body, "front")
        base.fbox(at(0, 0.02, 1.75), (4.1, 0.08, 2.5), "wood_deep", R)
        lit.box(at(0, 0.07, 1.75), (3.8, 0.04, 2.25), "lit", R)
        base.bounds(-1.9, 1.9, Y1 + 0.05, Y1 + 0.5, 0.35, 1.15, "wood_natural")
        base.bounds(-1.95, 1.95, Y1 + 0.02, Y1 + 0.53, 1.15, 1.23, "vermilion")
        for i, x in enumerate((-1.4, -0.7, 0.7, 1.4)):
            if i % 2:
                lit.cyl((x, Y1 + 0.28, 1.23), 0.16, 0.34, "lit", sides=6)
            else:
                base.cyl((x, Y1 + 0.28, 1.23), 0.16, 0.34, "vermilion", sides=6)
        win(base, lit, body, "right", 0.0, 1.8, 1.8, 1.3, cols=4, rows=2)
        win(base, lit, body, "left", 0.0, 1.8, 1.8, 1.3, cols=4, rows=2)
        K.shed_roof(base, X0 - 0.25, X1 + 0.25, Y1 - 0.3, Y1 + 1.0, 3.1, 3.6, low="front", t=0.14,
                    roof="tile_slate", trim="plaster", soffit="wood_deep")
        # a row of hanging lanterns under the pent roof (glowing and vermilion, alternating)
        for i, x in enumerate((-1.9, -0.95, 0.0, 0.95, 1.9)):
            if i % 2:
                red_lantern(base, lit, x, Y1 + 0.75, 3.12, drop=0.1)
            else:
                paper_lantern(base, lit, x, Y1 + 0.75, 3.12, drop=0.1, r=0.2, h=0.42)
        # upper storey with a round window, gable to the street
        U = (X0 + 0.1, X1 - 0.1, Y0 + 0.1, Y1 - 0.35)
        base.bounds(U[0], U[1], U[2], U[3], 3.2, 5.75, "plaster")
        posts(base, U, 3.2, 5.75, mat="wood_deep", t=0.18)
        K.round_window(base, lit, "front", U[3], 0.0, 4.5, r=0.7, C=(0, 0), frame="wood_deep", sides=8)
        for u in (-1.5, 1.5):
            win(base, lit, U, "front", u, 4.5, 0.7, 0.95, cols=2, rows=2)
        win(base, lit, U, "right", 0.0, 4.5, 1.6, 0.9, cols=3, rows=2)
        curved_gable(base, 0, (U[2] + U[3]) / 2, U[3] - U[2], U[1] - U[0], 5.7, 2.75, over=0.5, ext=0.45, axis="y",
                     fill="plaster", z_wall=5.75)
        base.box((0, U[3] + 0.05, 6.15), (3.4, 0.1, 0.16), "wood_deep")
        base.box((0, U[3] + 0.05, 6.9), (0.16, 0.1, 1.5), "wood_deep")
        # big standing lantern sign (no text)
        base.cyl((2.85, 2.35, G), 0.07, 1.1, "wood_deep", sides=4)
        base.cyl((2.85, 2.35, G + 1.1), 0.3, 0.08, "wood_deep", sides=8)
        lit.cyl((2.85, 2.35, G + 1.18), 0.42, 0.95, "lit", sides=8)
        base.cyl((2.85, 2.35, G + 2.13), 0.3, 0.1, "wood_deep", sides=8)
        # stage 2: lantern rack (left), potted plant, moss
        for x in (-3.25, -2.25):
            ex.box((x, 2.4, G + 0.8), (0.08, 0.08, 1.6), "wood_deep")
        ex.box((-2.75, 2.4, G + 1.6), (1.1, 0.08, 0.08), "wood_deep")
        red_lantern(ex, lit, -3.0, 2.4, G + 1.58, drop=0.05, r=0.16, h=0.34)
        red_lantern(ex, lit, -2.5, 2.4, G + 1.58, drop=0.05, r=0.16, h=0.34)
        ex.cyl((1.7, 2.9, G), 0.25, 0.35, "lantern_stone_dk", sides=6)
        ex.ico((1.7, 2.9, G + 0.6), 0.35, "pine", sub=1, scale_=(1.2, 1, 0.7), under="leaf_dark")
        moss_mound(ex, -0.6, 3.2, 0.3)
        K.resident(res, (-1.1, Y1 + 0.95, G), shirt="vermilion", apron="plaster", s=0.62, detail=False)

    # ============================================================== Legendary 1: Garden Villa (Home)
    def b_garden_villa(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="moss")
        X0, X1, Y0, Y1 = -2.5, 2.1, -2.75, -0.15
        body = (X0, X1, Y0, Y1)
        cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
        base.bounds(X0 - 0.12, X1 + 0.12, Y0 - 0.12, Y1 + 0.8, G - 0.02, 0.62, "lantern_stone")
        base.bounds(X0 - 0.12, X1 + 0.12, Y1, Y1 + 0.8, 0.62, 0.74, "wood_natural")
        base.bounds(X0, X1, Y0, Y1, 0.74, 4.0, "plaster")
        posts(base, body, 0.74, 4.0, mat="wood_natural", t=0.24, extra_x=(-1.35, -0.2, 0.95))
        for u in (-1.73, -0.58, 0.58, 1.73):
            win(base, lit, body, "front", u, 2.2, 0.92, 2.0, cols=2, rows=3)
        win(base, lit, body, "right", 0.0, 2.2, 1.6, 1.5, cols=3, rows=2)
        win(base, lit, body, "left", 0.0, 2.2, 1.6, 1.5, cols=3, rows=2)
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + 0.1, 3.75, 4.0, "wood_deep")
        K.porch_steps(base, -0.2, Y1 + 0.8, 0.74, w=1.3, n=2, tread=0.3, mat="lantern_stone", z_ground=G)
        r1 = curved_hip(base, cx, cy, (X1 - X0) / 2, (Y1 - Y0) / 2, 3.95, 0.6, 1.4, 1.8, 0.98, n=2, lift=0.7,
                        flare=0.04, tip_out=0.0)
        # upper hall (white plaster, natural wood) with a steep crowning roof
        UH, UD = 1.72, 0.88
        U = (cx - UH, cx + UH, cy - UD, cy + UD)
        rail_rect(base, cx, cy, UH + 0.3, UD + 0.3, r1 + 0.35, mat="wood_natural")
        ZU = 8.9
        base.bounds(U[0], U[1], U[2], U[3], r1 - 0.2, ZU, "plaster")
        posts(base, U, r1 - 0.2, ZU, mat="wood_natural", t=0.22)
        for u in (-0.85, 0.85):
            win(base, lit, U, "front", u, 7.2, 1.25, 1.7, cols=3, rows=3)
        win(base, lit, U, "right", 0.0, 7.2, 1.1, 1.4, cols=2, rows=2)
        win(base, lit, U, "left", 0.0, 7.2, 1.1, 1.4, cols=2, rows=2)
        base.bounds(U[0] - 0.08, U[1] + 0.08, U[2] - 0.08, U[3] + 0.08, ZU - 0.2, ZU, "wood_deep")
        # crowning hall roof: a tall curved GABLE along the facade (a hall, not a pagoda storey)
        zr = curved_gable(base, cx, cy, 2 * UH, 2 * UD, ZU - 0.1, 2.75, over=0.85, ext=0.6, t=0.2, fill="plaster",
                          z_wall=ZU)
        L = 2 * UH + 1.35
        for s_ in (-1, 1):
            base.box((cx + s_ * (L / 2 - 0.1), cy, zr + 0.45), (0.2, 0.22, 0.75), "gold", rot_xyz(y=s_ * 18))
            base.box((cx + s_ * (L / 2 - 0.3), cy, zr + 0.8), (0.34, 0.18, 0.18), "gold", rot_xyz(y=-s_ * 35))
        # garden: pond + vermilion drum bridge, blossom tree, stone lantern
        pond(base, 1.75, 2.15, 1.55, 1.0)
        arch_bridge(base, (0.1, 2.15), (3.35, 2.15), G, G, 0.75, width=0.8, n=4)
        blossom_tree(base, -2.5, 2.45, h=3.2, r=0.95, lean=(0.15, 0.1), seed=5)
        stone_lantern(base, lit, -1.05, 3.05, s=0.9)
        K.stepping_stones(base, [(-0.2, 1.75), (-0.35, 2.5, 15)], G, mat="lantern_stone")
        # stage 2: koi, lotus, moss, small pine
        for x, y, a in ((1.3, 1.75, 30), (2.3, 2.6, -20)):
            ex.box((x, y, G + 0.1), (0.24, 0.09, 0.05), "koi", rot_xyz(z=a))
        ex.cyl((2.6, 1.7, G + 0.08), 0.25, 0.03, "moss", sides=6)
        moss_mound(ex, 3.15, 0.75, 0.32)
        moss_mound(ex, -3.15, 1.0, 0.35)
        pine_tree(ex, 2.75, 3.05, h=1.7, r=0.45, lean=-15)
        K.resident(res, (0.6, 0.35, 0.74), shirt="indigo", s=0.62, detail=False)

    # ============================================================== Legendary 2: Three-Tier Pagoda (Home)
    def b_three_tier_pagoda(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="gravel")
        cx, cy = 0.0, -0.55
        P = 2.35
        base.bounds(cx - P, cx + P, cy - P, cy + P, G - 0.02, 0.78, "lantern_stone")
        K.porch_steps(base, cx, cy + P, 0.8, w=1.5, n=2, tread=0.36, mat="lantern_stone", z_ground=G)
        V = 2.05
        base.bounds(cx - V, cx + V, cy - V, cy + V, 0.8, 0.92, "wood_natural")
        # ---- tier 1
        H1 = 1.55
        T1z0, T1z1 = 0.92, 3.9
        tier_body(base, lit, cx, cy, H1, T1z0, T1z1, [
            ("left", 0.0, 2.15, 1.05, 1.0), ("right", 0.0, 2.15, 1.05, 1.0), ("back", 0.0, 2.15, 1.05, 1.0, (2, 2))])
        R, at = facade("front", cy + H1, (cx, 0))
        base.fbox(at(0, 0.02, T1z0 + 1.0), (1.3, 0.08, 2.0), "wood_deep", R)
        lit.box(at(0, 0.07, T1z0 + 0.94), (1.0, 0.04, 1.78), "lit", R)
        for s in (-1, 1):
            base.box(at(s * 0.93, 0.28, T1z0 + 0.92), (0.5, 0.06, 1.8), "vermilion_dark", R @ rot_xyz(z=-s * 55))
        base.box(at(0, 0.13, T1z0 + 1.75), (1.04, 0.05, 0.36), "indigo", R)
        roof1 = pagoda_roof(base, cx, cy, H1, 3.6, over=1.1, rise=1.05, top_half=1.33, lift=0.85)
        for u in (-1.45, 1.45):
            paper_lantern(base, lit, cx + u, cy + H1 + 0.55, 3.55, drop=0.18)
        # ---- tier 2
        H2 = 1.22
        balcony(base, cx, cy, 1.55, roof1 - 0.02)
        T2z0, T2z1 = roof1 - 0.15, 6.85
        tier_body(base, lit, cx, cy, H2, T2z0, T2z1, [
            ("front", 0.0, 5.6, 1.15, 0.95), ("left", 0.0, 5.6, 1.05, 0.9, (2, 2)), ("right", 0.0, 5.6, 1.05, 0.9, (2, 2))],
            frieze=0.36, posts=False)
        roof2 = pagoda_roof(base, cx, cy, H2, 6.6, over=1.0, rise=0.95, top_half=1.06, lift=0.8)
        # ---- tier 3
        H3 = 0.98
        balcony(base, cx, cy, 1.27, roof2 - 0.02, h=0.36)
        T3z0, T3z1 = roof2 - 0.15, 9.55
        tier_body(base, lit, cx, cy, H3, T3z0, T3z1, [
            ("front", 0.0, 8.45, 0.95, 0.8, (2, 2)), ("left", 0.0, 8.45, 0.85, 0.75, (2, 2)),
            ("right", 0.0, 8.45, 0.85, 0.75, (2, 2))], frieze=0.32, posts=False)
        roof3 = pagoda_roof(base, cx, cy, H3, 9.3, over=0.95, rise=1.45, top_half=0.24, lift=0.75, n=3)
        finial2(base, cx, cy, roof3 - 0.05, 14.35 - roof3 + 0.05, rings=6)
        # ---- garden: blossom tree front-left (doorway clear), stone lanterns, stepping stones
        blossom_tree(base, -2.45, 2.5, h=3.0, r=0.9, lean=(0.12, 0.1), seed=3)
        stone_lantern(base, lit, 2.6, 2.6)
        stone_lantern(base, lit, 2.7, -0.2, s=0.9)
        K.stepping_stones(base, [(0.0, 2.85), (-0.25, 3.35, 15)], G, mat="lantern_stone")
        bamboo(ex, [(-3.05, -0.9, 3.6), (-2.95, -0.3, 4.1), (-3.15, 0.25, 3.2)])
        for x, y, r in ((-2.9, 1.3, 0.42), (2.95, 1.0, 0.35), (1.3, 3.2, 0.3)):
            moss_mound(ex, x, y, r)
        ex.cyl((-1.3, 3.15, G), 0.32, 0.32, "lantern_stone_dk", sides=6)
        ex.cyl((-1.3, 3.15, G + 0.3), 0.24, 0.03, "water", sides=6)
        ex.box((-1.3, 3.15, G + 0.45), (0.6, 0.05, 0.05), "bamboo")
        K.resident(res, (0.85, 2.95, G), shirt="indigo", s=0.62, detail=False)

    # ============================================================== Mythic 1: Blossom Castle (Home)
    def b_blossom_castle(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="moss")
        cx, cy = 0.0, -0.62
        # battered stone base (square frustum) with a dark cap course
        BH = 3.2
        base.cyl((cx, cy, G - 0.02), 2.85 * 1.4142, BH - G + 0.02, "lantern_stone", sides=4, r2=2.5 * 1.4142, rot=45)
        base.bounds(cx - 2.58, cx + 2.58, cy - 2.58, cy + 2.58, BH - 0.12, BH + 0.08, "lantern_stone_dk")
        # gate in the base front + steps + path
        gy = cy + 2.62
        base.bounds(-0.7, 0.7, gy - 0.25, gy + 0.18, G, 2.0, "wood_deep")
        lit.box((0, gy + 0.2, 1.05), (0.95, 0.04, 1.55), "lit")
        K.shed_roof(base, -1.0, 1.0, gy - 0.1, gy + 0.6, 2.0, 2.35, low="front", t=0.12, roof="tile_slate",
                    trim="plaster", soffit="wood_deep")
        K.path_strip(base, -0.6, 0.6, gy + 0.2, 3.55, G, mat="lantern_stone")
        # four white storeys, each with a dark window band, lit windows and an upturned roof
        storeys = [  # hx, hy, height, over, rise, top_hx, top_hy
            (2.3, 1.85, 2.6, 0.72, 0.95, 1.95, 1.6),
            (1.95, 1.6, 2.35, 0.66, 0.85, 1.65, 1.35),
            (1.65, 1.35, 2.2, 0.6, 0.8, 1.4, 1.15),
            (1.4, 1.15, 2.3, 0.7, 2.4, 0.65, 0.06),
        ]
        z = BH
        for i, (hx, hy, hgt, ov, rs, thx, thy) in enumerate(storeys):
            body = (cx - hx, cx + hx, cy - hy, cy + hy)
            z0, z1 = z, z + hgt
            base.bounds(*body, z0, z1, "plaster")
            if i == 0:
                base.bounds(body[0] - 0.04, body[1] + 0.04, body[2] - 0.04, body[3] + 0.04, z0, z0 + 0.9, "tile_dark")
            base.bounds(body[0] - 0.12, body[1] + 0.12, body[2] - 0.12, body[3] + 0.12, z1 - 0.28, z1, "wood_deep")
            v = z0 + hgt * 0.58
            n_front = (3, 2, 2, 1)[i]
            ww = (0.75, 0.8, 0.75, 1.0)[i]
            for k in range(n_front):
                u = (k - (n_front - 1) / 2) * (2 * hx / n_front)
                win(base, lit, body, "front", u, v, ww, 0.85, cols=2, rows=1)
            for side in ("left", "right"):
                win(base, lit, body, side, 0.0, v, 0.75, 0.8, cols=2, rows=1)
            zt = curved_hip(base, cx, cy, hx, hy, z1 - 0.15, ov, rs, thx, thy, n=(2 if i < 3 else 3), lift=0.75,
                            flare=0.06, under="plaster", tips="gold",
                            ridge=("tile_dark" if i == 3 else None), ridge_ends=("gold" if i == 3 else None))
            if i in (0, 1, 2):   # white triangular gables on the front slope (castle read)
                gw = (2.5, 2.2, 1.8)[i]
                curved_gable(base, cx, cy + hy + ov * 0.25, 1.4, gw, z1 - 0.05, (1.25, 1.05, 0.9)[i], over=0.25,
                             ext=0.3, axis="y", fill="plaster", z_wall=z1 - 0.2, ridge="tile_dark", ends=False)
            z = zt - 0.12
        # cherry blossoms around the keep
        blossom_tree(base, -2.3, 2.35, h=3.3, r=0.95, lean=(0.0, 0.1), seed=11)
        blossom_tree(base, 2.35, 2.35, h=3.0, r=0.92, lean=(0.05, 0.1), seed=12)
        stone_lantern(base, lit, -1.2, 3.1, s=0.75)
        stone_lantern(base, lit, 1.2, 3.1, s=0.75)
        # stage 2: blossom bushes at the back corners, moss, petals
        for x, y in ((-3.05, -3.1), (3.05, -3.1), (-3.15, -0.6), (3.15, -0.6)):
            ex.ico((x, y, G + 0.4), 0.48, "blossom", sub=1, scale_=(1, 1, 0.85), under="blossom_deep")
        for x, y in ((-1.8, 3.3), (2.0, 1.75)):
            ex.cyl((x, y, G), 0.3, 0.03, "blossom_light", sides=6)
        K.resident(res, (0.9, 2.75, G), shirt="indigo", s=0.62, detail=False)

    # ============================================================== Mythic 2: Lake Pavilion (Green)
    def b_lake_pavilion(S):
        base, lit, ex, res = S.std()
        base.cbox(0, 0, 7.2, 7.2, 0, 0.12, "water", 0.35)
        for x0, x1, y0, y1 in ((-3.6, 3.6, 3.32, 3.6), (-3.6, 3.6, -3.6, -3.32), (-3.6, -3.32, -3.32, 3.32),
                               (3.32, 3.6, -3.32, 3.32)):
            base.bounds(x0, x1, y0, y1, 0.0, 0.24, "lantern_stone_dk")
        cx, cy = 0.0, -0.9
        D = 0.9
        for x, y in ((-1.9, -2.6), (1.9, -2.6), (-1.9, 0.75), (1.9, 0.75), (0, 0.75), (0, -2.6)):
            base.cyl((x, y, 0.0), 0.13, D, "wood_deep", sides=6)
        base.bounds(cx - 2.25, cx + 2.25, cy - 1.95, cy + 1.95, D - 0.15, D, "wood_natural")
        rail_rect(base, cx, cy, 2.2, 1.9, D + 0.45, mat="wood_deep", w=0.08)
        # storey 1: natural wood + white shoji (open veranda look)
        b1 = (cx - 1.85, cx + 1.85, cy - 1.5, cy + 1.5)
        base.bounds(*b1, D, 4.2, "plaster")
        posts(base, b1, D, 4.2, mat="wood_natural", t=0.24, extra_x=(-0.62, 0.62))
        for u in (-1.24, 0.0, 1.24):
            win(base, lit, b1, "front", u, 2.45, 1.0, 2.1, cols=2, rows=3)
        win(base, lit, b1, "right", 0.0, 2.45, 2.0, 1.8, cols=4, rows=3)
        win(base, lit, b1, "left", 0.0, 2.45, 2.0, 1.8, cols=4, rows=3)
        r1 = curved_hip(base, cx, cy, 1.85, 1.5, 4.1, 0.95, 0.65, 1.62, 1.32, n=2, lift=0.6, flare=0.05,
                        roof="tile_dark", rim="gold", under="wood_deep", tips="gold", tip_out=0.0)
        # storey 2: golden walls, gold railing
        b2 = (cx - 1.55, cx + 1.55, cy - 1.25, cy + 1.25)
        rail_rect(base, cx, cy, 1.75, 1.45, r1 + 0.42, mat="gold", w=0.1)
        base.bounds(*b2, r1 - 0.2, 8.25, "gold")
        posts(base, b2, r1 - 0.2, 8.25, mat="gold_dark", t=0.22)
        for u in (-0.75, 0.75):
            win(base, lit, b2, "front", u, 6.55, 1.0, 1.5, cols=2, rows=2, frame="gold_dark")
        for side in ("left", "right"):
            win(base, lit, b2, side, 0.0, 6.55, 1.3, 1.3, cols=3, rows=2, frame="gold_dark")
        r2 = curved_hip(base, cx, cy, 1.55, 1.25, 8.15, 0.85, 0.6, 1.32, 1.1, n=2, lift=0.6, flare=0.05,
                        roof="tile_dark", rim="gold", under="wood_deep", tips="gold", tip_out=0.0)
        # storey 3: golden lantern room with bell-shaped glowing windows
        b3 = (cx - 1.15, cx + 1.15, cy - 1.05, cy + 1.05)
        base.bounds(*b3, r2 - 0.2, 11.75, "gold")
        for side in ("front", "left", "right"):
            win(base, lit, b3, side, 0.0, 10.05, 1.0, 1.55, cols=2, rows=2, frame="gold_dark")
        base.bounds(b3[0] - 0.1, b3[1] + 0.1, b3[2] - 0.1, b3[3] + 0.1, 11.5, 11.75, "gold_dark")
        r3 = curved_hip(base, cx, cy, 1.15, 1.05, 11.6, 0.95, 2.35, 0.14, 0.12, n=3, lift=0.75, flare=0.06,
                        roof="tile_dark", rim="gold", under="wood_deep", tips="gold", tip_out=0.02)
        # golden crown ornament (abstract: tiered disc + orb, no figure)
        base.cyl((cx, cy, r3 - 0.05), 0.22, 0.4, "gold_dark", sides=6, r2=0.32)
        base.cyl((cx, cy, r3 + 0.35), 0.09, 2.3, "gold", sides=4, rot=45)
        for k, rr in enumerate((0.42, 0.32)):
            base.cyl((cx, cy, r3 + 0.9 + 0.6 * k), rr, 0.12, "gold", sides=6)
        base.ico((cx, cy, r3 + 2.75), 0.32, "gold", sub=1, scale_=(1, 1, 1.25))
        # vermilion drum bridge to the shore + pine island with a lantern
        arch_bridge(base, (1.25, cy + 1.95), (1.25, 3.45), D - 0.05, 0.24, 0.6, width=0.85, n=4)
        for i, (x, y, r) in enumerate(((-2.4, 2.3, 0.65), (-1.8, 2.75, 0.45), (-2.9, 1.65, 0.4))):
            base.ico((x, y, r * 0.55 + 0.01), r, ("lantern_stone", "lantern_stone_dk")[i % 2], sub=1,
                     scale_=(1.2, 1, 0.55))
        moss_mound(base, -2.35, 2.35, 0.55, z=0.32)
        pine_tree(base, -2.5, 2.25, z=0.4, h=2.4, r=0.65, lean=18)
        stone_lantern(base, lit, -1.75, 2.85, z=0.3, s=0.7)
        # stage 2: lotus pads + flowers, koi, reeds
        for x, y in ((2.6, 1.5), (2.9, 2.6), (-0.4, 2.8), (2.7, -2.9), (-2.9, -2.8)):
            ex.cyl((x, y, 0.1), 0.26, 0.04, "moss", sides=6)
        for x, y in ((2.6, 1.5), (-0.4, 2.8)):
            ex.ico((x, y, 0.22), 0.11, "blossom_light", sub=1)
        for x, y, a in ((0.2, 2.2, 30), (2.2, 0.6, -40)):
            ex.box((x, y, 0.13), (0.26, 0.1, 0.05), "koi", rot_xyz(z=a))
        bamboo(ex, [(3.15, -1.2, 2.2), (3.2, -0.6, 2.7)], z=0.1)
        K.resident(res, (-0.9, cy + 1.95 - 0.3, D), shirt="vermilion", s=0.62, detail=False)

    # ============================================================== Celestial: Sky Pagoda (Home)
    def b_sky_pagoda(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="gravel")
        cx, cy = 0.0, -0.3
        # two-step stone podium + deck
        base.bounds(cx - 3.1, cx + 3.1, cy - 3.1, cy + 3.1, G - 0.02, 0.6, "lantern_stone")
        base.bounds(cx - 2.6, cx + 2.6, cy - 2.6, cy + 2.6, 0.6, 1.05, "lantern_stone_dk")
        base.bounds(cx - 2.35, cx + 2.35, cy - 2.35, cy + 2.35, 1.05, 1.15, "wood_natural")
        K.porch_steps(base, cx, cy + 3.1, 0.6, w=1.4, n=2, tread=0.28, mat="lantern_stone", z_ground=G)
        K.porch_steps(base, cx, cy + 2.6, 1.05, w=1.2, n=1, tread=0.25, mat="lantern_stone_dk", z_ground=0.6)
        tiers = [  # half, storey height, over, rise
            (1.75, 3.0, 1.2, 0.95),
            (1.5, 2.7, 1.05, 0.85),
            (1.3, 2.5, 0.95, 0.8),
            (1.1, 2.3, 0.88, 0.75),
            (0.92, 2.25, 0.85, 1.65),
        ]
        z0 = 1.15
        top = z0
        for i, (h, sh, ov, rs) in enumerate(tiers):
            z1 = z0 + sh
            if i > 0:
                balcony(base, cx, cy, h + 0.32, z0 + 0.13, h=0.36)
            wins = [("left", 0.0, z0 + sh * 0.48, h * 0.72, sh * 0.36, (2, 2)),
                    ("right", 0.0, z0 + sh * 0.48, h * 0.72, sh * 0.36, (2, 2))]
            if i > 0:
                wins.append(("front", 0.0, z0 + sh * 0.48, h * 0.85, sh * 0.4, (2, 2)))
            tier_body(base, lit, cx, cy, h, z0, z1, wins, frieze=0.38, posts=(i < 2))
            if i == 0:
                R, at = facade("front", cy + h, (cx, 0))
                base.fbox(at(0, 0.02, z0 + 1.05), (1.4, 0.08, 2.1), "wood_deep", R)
                lit.box(at(0, 0.07, z0 + 1.0), (1.1, 0.04, 1.9), "lit", R)
                base.box(at(0, 0.13, z0 + 1.82), (1.14, 0.05, 0.36), "indigo", R)
            top_half = tiers[i + 1][0] + 0.1 if i < 4 else 0.24
            zr = z1 - 0.28
            top = pagoda_roof(base, cx, cy, h, zr, over=ov, rise=rs, top_half=top_half, lift=0.85 - 0.04 * i,
                              rim="gold", tips="gold", n=3)
            if i < 2:   # glowing lanterns hanging from the four corners of the two lowest roofs
                s0 = (h + ov) * 1.0
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        paper_lantern(base, lit, cx + sx * (s0 - 0.25), cy + sy * (s0 - 0.25), zr - 0.05,
                                      drop=0.25, r=0.17, h=0.34)
            if i in (1, 2):   # blossom canopy resting on the storey corners
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        ex.ico((cx + sx * (h + 0.3), cy + sy * (h + 0.3), z0 + 0.45), 0.42, "blossom", sub=1,
                               scale_=(1, 1, 0.7), under="blossom_deep")
            z0 = top - 0.15
        finial2(base, cx, cy, top - 0.05, 25.3 - top + 0.05, rings=9, r0=0.55, pole=0.16, jewel=0.36, lit=lit)
        # large cherry trees framing the front + stone lanterns
        blossom_tree(base, -2.45, 2.75, h=2.6, r=0.78, lean=(0.0, 0.05), seed=21)
        blossom_tree(base, 2.45, 2.75, h=2.5, r=0.78, lean=(0.0, 0.05), seed=22)
        stone_lantern(base, lit, -1.2, 3.25, s=0.8)
        stone_lantern(base, lit, 1.2, 3.25, s=0.8)
        # stage 2: cloud puffs around the podium (sky theme)
        for x, y, z, r in ((-3.05, -2.85, 0.55, 0.45), (2.4, -2.9, 0.6, 0.45), (-3.05, 0.2, 0.45, 0.38),
                           (2.55, 0.4, 0.5, 0.38)):
            cloud(ex, x, y, z, r)
        K.resident(res, (0.75, 3.15, G), shirt="indigo", s=0.62, detail=False)

    BUILD_FN = {
        "jp_machiya_house": b_machiya_house, "jp_tea_stall": b_tea_stall, "jp_bamboo_teahouse": b_bamboo_teahouse,
        "jp_ryokan_inn": b_ryokan_inn, "jp_lantern_shop": b_lantern_shop, "jp_garden_villa": b_garden_villa,
        "jp_three_tier_pagoda": b_three_tier_pagoda, "jp_blossom_castle": b_blossom_castle,
        "jp_lake_pavilion": b_lake_pavilion, "jp_sky_pagoda": b_sky_pagoda,
    }

    # -------------------------------------------------------------- build / stats
    def build(with_ref=False):
        specs = list(BUILDINGS)
        fns = dict(BUILD_FN)
        if with_ref:
            import hac_suburban_rare_v1 as SR     # read-only: only its builder function is called
            specs.append(SCALE_REF)
            fns[SCALE_REF[0]] = SR.b_foursquare
        sc, info = K.build_buildings("hac_japanese", specs, fns, palette_path=K.PALETTE_PATH)
        return sc, info

    def stats(info):
        st, ok = K.building_stats(info, BUILDINGS, tag="japanese")
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            print("[japanese] %-22s %-9s height %5.2f band %.1f-%.1f %s" % (bid, rar, h, lo, hi,
                                                                           "in band" if lo <= h <= hi else "OUT OF BAND"))
        return st, ok

    # -------------------------------------------------------------- renders
    ELEV, RZ = 28.0, 32.0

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

    def downscale(src, dst, width):
        img = bpy.data.images.load(src, check_existing=False)
        w, h = img.size
        img.scale(width, max(1, int(round(h * width / w))))
        img.filepath_raw = dst
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    def lineup(path, entries=None, include=None, silhouette=False, res=(5200, 2000), spacing=9.6, zc=11.0):
        """labelled ortho line-up (rarity order left -> right); silhouette = flat dark shapes on white"""
        entries = entries or [(b[0], "%s\n%s" % (b[1], b[3])) for b in BUILDINGS]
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
            w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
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
            K.label(sc, text, x, 8.4, ELEV, 0.78, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, zc, ELEV, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def plot_view(path, res=(2000, 1400)):
        """the ten on a 5 x 2 block of 8-stud cells, seen like the game camera (high 3/4, perspective)"""
        sc = K.new_render_scene("render_plot", res)
        for i, bid in enumerate(IDS):
            cxi, cyi = i % 5, i // 5
            x, y = (2.0 - cxi) * 8.0, (cyi - 0.5) * -8.0
            K.tile(sc, x, y, 0)
            K.place_copy(sc, bid, x, y, 0)
        K.persp_camera(sc, (0, 0, 5.0), 72.0, 46.0, -18.0, lens=40)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def closeups(bids, path, res=(900, 1100)):
        tmp = []
        for bid in bids:
            h = LAST_STATS.get(bid, {}).get("height", 10.0)
            sc = K.new_render_scene("render_close", res)
            K.tile(sc, 0, 0, 0)
            K.place_copy(sc, bid, 0, 0, 0)
            K.persp_camera(sc, (0, 0, h * 0.45), 11.0 + h * 1.25, 26.0, -32.0, lens=50)
            p = os.path.splitext(path)[0] + "_tmp_%s.png" % bid
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tmp.append(p)
        return stitch(tmp, path)

    def scale_view(path, res=(2600, 1300)):
        """scale check: sb_foursquare (suburban Rare) next to the japanese Legendary, Mythic and Celestial pieces"""
        names = dict((b[0], "%s\n%s" % (b[1], b[3])) for b in BUILDINGS)
        ents = [(SCALE_REF[0], "%s\n%s (suburban)" % (SCALE_REF[1], SCALE_REF[3]))] + \
               [(b, names[b]) for b in ("jp_machiya_house", "jp_three_tier_pagoda", "jp_blossom_castle",
                                        "jp_lake_pavilion", "jp_sky_pagoda")]
        return lineup(path, ents, res=res, zc=11.0)

    def renders(tag):
        out = {}
        p = os.path.join(EVID, "art_japanese_%s.png" % tag)
        lineup(p)
        K.greyscale_copy(p, os.path.join(EVID, "art_japanese_%s_grey.png" % tag))
        downscale(p, os.path.join(EVID, "art_japanese_%s_1200.png" % tag), 1200)
        lineup(os.path.join(EVID, "art_japanese_%s_silhouette.png" % tag), silhouette=True)
        lineup(os.path.join(EVID, "art_japanese_%s_0stars.png" % tag), include={"Base"})
        out["lineup"] = p
        return out

    LAST_STATS = {}

    def main(mode, arg=None):
        sc, info = build(with_ref=True)
        st, ok = stats(info)
        LAST_STATS.update(st)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "ok", "inBand")}
                                      for b in st}}
        if mode == "lineup":
            result["renders"] = renders(arg or "lineup")
            return result
        if mode == "close":
            ids = arg.split(",") if arg else IDS
            result["close"] = closeups(ids, os.path.join(EVID, "art_japanese_close_%s.png"
                                                         % (arg or "all").replace(",", "_")[:40]))
            return result
        if mode == "plot":
            result["plot"] = plot_view(os.path.join(EVID, "art_japanese_plotview.png"))
            return result
        if mode == "scale":
            result["scale"] = scale_view(os.path.join(EVID, "art_japanese_scale.png"))
            return result
        # all: export + convert + manifest + renders + blend
        assert ok, "a building is over budget / envelope"
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, "art/blender/hac_japanese_v1.py")
        convert()
        result["renders"] = renders("lineup_final")
        p = plot_view(os.path.join(EVID, "art_japanese_plotview.png"))
        downscale(p, os.path.join(EVID, "art_japanese_plotview_800.png"), 800)
        closeups(IDS[:5], os.path.join(EVID, "art_japanese_close_a.png"))
        closeups(IDS[5:], os.path.join(EVID, "art_japanese_close_b.png"))
        scale_view(os.path.join(EVID, "art_japanese_scale.png"))
        # the scale reference is not part of the set: drop it before saving the .blend
        ref = bpy.data.collections.get(SCALE_REF[0])
        if ref:
            for ob in list(ref.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.collections.remove(ref)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked) then the japanese manifest +
    studio/JapaneseManifest.luau"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note="japanese")
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = "japanese"
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/japanese_v1/rbxmesh/*.mesh + art/export/japanese_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/japanese_v1/ (one flat folder)")
    m["order"] = IDS
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = "japanese"
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
        if b.get("signature"):
            b["signatureNote"] = ("themed signature %s (worker 21, parametric): NO Anim parts on purpose, the effect "
                                  "plays on the whole model" % b["signature"])
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_japanese_v1.py (mode all) from art/export/japanese_v1/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh listed in the manifest (kit check: faces, 36-byte vertices, positive volume, UV columns ==
    colours, budget, parts) + japanese extras: envelope, height band, mesh/palette files present, Luau in sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and set(m["buildings"]) == set(IDS), "manifest ids"
    for bid, name, fam, rar, sig, hmax in BUILDINGS:
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig, bid
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        assert BANDS[rar][0] - 1e-3 <= hi[1] <= BANDS[rar][1] + 1e-3, (bid, "height band", hi[1])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert any(o["group"] == "stage1_lights" for o in b["objects"].values()), (bid, "no lights")
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), (bid, "anim part")
        print("  %-22s %-9s height %5.2f / %4.1f  band %s" % (bid, rar, hi[1], hmax, BANDS[rar]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/JapaneseManifest.luau out of sync with manifest.json"
    print("[japanese] check OK: %d meshes, manifest + Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        MODE = _argv[0] if _argv else "all"
        RESULT = main(MODE, _argv[1] if len(_argv) > 1 else None)
        print("[japanese] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
