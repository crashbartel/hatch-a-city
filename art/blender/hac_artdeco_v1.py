"""Hatch a City - Art Deco v1 (shop egg #5, theme `artdeco`, prefix ad_). Contract: docs/FREEBUILD_PASS.md sections 0, 1, 4.
Catalog rows: src/shared/Buildings.luau (worker 09). Notes: docs/ART_ARTDECO.md.

  ad_corner_diner       Chrome Corner Diner  Shop  Common     streamline diner, rounded chrome ends, red speed lines,
                                                              ribbon windows, abstract blade sign (no text)
  ad_brass_flats        Brass Flats          Home  Common     two-storey streamline flats, rounded corner, brass bands,
                                                              tall stair window with a stepped gold cap
  ad_cinema_palace      Cinema Palace        Shop  Rare       low wide picture house, V marquee with bulbs + abstract
                                                              shapes, tall blade sign of circles / diamonds / chevrons
  ad_zigzag_apartments  Zigzag Apartments    Home  Rare       long 3-storey block, rounded ends, zigzag parapet +
                                                              friezes, stair tower
  ad_sunburst_bank      Sunburst Bank        Shop  Rare       wide stone temple on steps, fluted pilasters, central
                                                              frontispiece with a big gold sunburst
  ad_stepped_tower      Stepped Tower        Home  Legendary  three setbacks, piers, teal cornices, chevrons, gold fan
                                                              crown + needle
  ad_grand_hotel        Grand Deco Hotel     Home  Legendary  wide symmetric hotel: streamline wings with flags, piered
                                                              centre block, crown fan + needle
  ad_sunray_spire       Sunray Spire         Home  Mythic     slender tower ending in a tall radiant spire of gold fins
                                                              and four sunray fans
  ad_golden_terminal    Golden Terminal      Shop  Mythic     grand arched terminal hall (sunburst arch window, teal
                                                              barrel roof, pylons) + a beacon tower
  ad_crown_tower        Crown Tower          Home  Celestial  tallest stepped tower, two-tier radiant gold crown on four
                                                              faces, stepped crown blocks, gold star spire

Same pipeline as the Seaside set (art/blender/hac_seaside_v1.py): the SHARED kit art/blender/hac_suburban_kit.py is
imported READ-ONLY and only re-pointed at runtime (never edited): its palette keeps the 39 suburban columns and appends
the deco colours, written as art/export/artdeco_v1/hac_artdeco_palette.png; mesh prefix rbxasset://HAC/artdeco_v1/.
Front = Blender +Y (Roblox -Z), origin bottom centre, design studs at FOOT 7.4, footprint <= 7.4. No Anim parts.
Original designs (style reference only: docs/reference/freebuild/theme_5_artdeco.png); no real tower or crown.

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_artdeco_v1.py -- <mode> [tag]
Modes: lineup [tag]   build + stats + line-up renders (colour, grey, silhouette, 0 stars) for iteration, no export
       close [ids]    build + perspective close-ups
       phase1         (phase-1 renders of ad_stepped_tower alone + next to sb_foursquare)
       all            build, export OBJ/FBX, convert .mesh v2.00, manifest + Luau, .blend, all renders
Plain Python 3:
  python art/blender/hac_artdeco_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs / Luau sync
"""
import os, sys, json, math, random

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

THEME = "artdeco"
EXPORT = os.path.join(PROJ, "art", "export", "artdeco_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "freebuild")
BLEND = os.path.join(HERE, "hac_artdeco_v1.blend")
LUAU = os.path.join(PROJ, "studio", "ArtdecoManifest.luau")
BUILD_JSON = "artdeco_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_artdeco_palette.png"
MESH_PREFIX = "rbxasset://HAC/artdeco_v1/"
FORMAT = "hac-artdeco-v1/1"
SUBURBAN_RARE_OBJ = os.path.join(PROJ, "art", "export", "suburban_v1", "rare", "obj")   # scale reference (read-only)

# ------------------------------------------------------------------ palette: suburban columns 0..38 + deco 39..
DECO_COLOURS = [
    ("deco_cream",     "F3E3C3", False),   # main limestone
    ("deco_sand",      "DCC08E", False),   # piers, setback blocks
    ("deco_stone",     "B89A6A", False),   # darker stone shade, steps
    ("deco_black",     "2B2B35", False),   # polished black: plinths, portals, frames
    ("deco_teal",      "2F9A93", False),   # teal accents: cornices, doors, planters, roofs
    ("deco_teal_dark", "1E6F6C", False),
    ("deco_gold",      "DE8B1F", False),   # orange-brass gold: crowns, rays, chevrons, sunbursts
    ("deco_brass",     "A9692A", False),   # darker brass: alternate rays, frames, mullions
    ("deco_glass",     "3A3330", False),   # dark bronze / black glass (unlit panes)
    ("deco_paving",    "E6DCC8", False),   # plaza paving
    ("deco_lit",       "FFB04A", True),    # deeper amber window light (stage1_lights, Neon)
    ("deco_bronze",    "6E4A2E", False),   # bronze spandrels / grilles
    ("deco_chrome",    "CDD3DA", False),   # diner chrome
    ("deco_red",       "C9443B", False),   # diner / cinema accent
    ("deco_mint",      "A9DCCB", False),   # pastel streamline accent
]
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + DECO_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX
K.OPEN_BACKS = True                    # facade boxes drop their hidden back face (kit 1.1 opt-in)
K.HEIGHT_LIMIT = dict(K.HEIGHT_LIMIT, Celestial=27.0)
K.BUDGET = dict(K.BUDGET, Celestial=4200)
LIT = "deco_lit"

ALL_BUILDINGS = [
    # id, name, family, rarity, signature, max height  (= src/shared/Buildings.luau rows, worker 09)
    ("ad_corner_diner", "Chrome Corner Diner", "Shop", "Common", None, 8.0),
    ("ad_brass_flats", "Brass Flats", "Home", "Common", None, 8.0),
    ("ad_cinema_palace", "Cinema Palace", "Shop", "Rare", None, 11.0),
    ("ad_zigzag_apartments", "Zigzag Apartments", "Home", "Rare", None, 11.0),
    ("ad_sunburst_bank", "Sunburst Bank", "Shop", "Rare", None, 11.0),
    ("ad_stepped_tower", "Stepped Tower", "Home", "Legendary", None, 15.0),
    ("ad_grand_hotel", "Grand Deco Hotel", "Home", "Legendary", None, 15.0),
    ("ad_sunray_spire", "Sunray Spire", "Home", "Mythic", "artdeco_mythic", 19.0),
    ("ad_golden_terminal", "Golden Terminal", "Shop", "Mythic", "artdeco_mythic", 19.0),
    ("ad_crown_tower", "Crown Tower", "Home", "Celestial", "artdeco_celestial", 27.0),
]
# height bands (docs/FREEBUILD_PASS.md section 4)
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

    # -------------------------------------------------------------- deco helpers
    def frame_M(side, dist, C):
        """facade matrix: local x = u (along wall), y = w (outward), z = world height"""
        R, at = facade(side, dist, C)
        return Matrix.Translation(at(0, 0, 0)) @ R.to_4x4()

    def field(b, lit, side, dist, C, uw, v0, v1, nb, floors, seed=0, pier="deco_sand", spand="deco_bronze",
              glass="deco_glass", pw=None, lit_frac=0.55, u=0.0, pier_over=0.1):
        """Stone-dominant Deco window field: dark bronze glass sheet, bronze spandrels between floors, WIDE stone
        piers in front (wider than the glass slots), and amber light in about half of the panes (one lit box per
        lit bay covering a run of floors, deterministic per seed)."""
        R, at = facade(side, dist, C)
        h, vm = v1 - v0, (v0 + v1) / 2
        pitch = uw / nb
        pw = pw or max(0.26, pitch * 0.56)
        b.fbox(at(u, 0.03, vm), (uw, 0.06, h), glass, R)
        fh = h / floors
        for k in range(1, floors):
            b.fbox(at(u, 0.1, v0 + fh * k), (uw, 0.08, fh * 0.36), spand, R)
        for i in range(nb + 1):
            b.fbox(at(u - uw / 2 + pitch * i, 0.12, vm), (pw, 0.24, h + 2 * pier_over), pier, R)
        if lit is None:
            return
        rnd = random.Random(seed * 7919 + nb * 31 + floors * 7 + int(uw * 100))
        sw = pitch - pw - 0.03
        any_lit = False
        for i in range(nb):
            if rnd.random() > lit_frac and not (i == nb - 1 and not any_lit):
                continue
            s = rnd.randrange(floors)
            n = rnd.randint(1, floors - s)
            if floors > 1 and n == floors and rnd.random() < 0.5:
                n -= 1
            za, zb = v0 + fh * s + 0.04, v0 + fh * (s + n) - 0.04
            lit.fbox(at(u - uw / 2 + pitch * (i + 0.5), 0.075, (za + zb) / 2), (sw, 0.03, zb - za), LIT, R)
            any_lit = True

    def ribbon(b, lit, side, dist, C, uw, v, h, n, u=0.0, frame="deco_black", mull="deco_chrome", lit_run=None):
        """horizontal streamline ribbon window: frame, dark glass, n panes (n-1 mullions), amber light over panes
        lit_run = (first, count) (None = all)"""
        R, at = facade(side, dist, C)
        b.fbox(at(u, 0.03, v), (uw + 0.18, 0.1, h + 0.18), frame, R)
        b.fbox(at(u, 0.07, v), (uw, 0.06, h), "deco_glass", R)
        pw = uw / n
        if lit is not None:
            a, c = lit_run if lit_run else (0, n)
            a = min(max(a, 0), n - 1)
            c = min(c, n - a)
            if c > 0:
                lit.fbox(at(u - uw / 2 + pw * (a + c / 2), 0.115, v), (pw * c - 0.06, 0.03, h - 0.06), LIT, R)
        for i in range(1, n):
            b.fbox(at(u - uw / 2 + pw * i, 0.14, v), (0.07, 0.06, h), mull, R)

    def chevrons(b, side, dist, C, uw, v, n, h=0.36, mat="deco_gold", band="deco_black", u=0.0, up=False):
        """black frieze band with a row of gold chevrons (zigzag frieze); up=True points them upwards"""
        R, at = facade(side, dist, C)
        if band:
            b.fbox(at(u, 0.04, v), (uw, 0.08, h + 0.14), band, R)
        M = frame_M(side, dist, C)
        w = uw / n
        for i in range(n):
            u0 = u - uw / 2 + w * i
            if up:
                pts = [(u0 + 0.04, v - h / 2), (u0 + w - 0.04, v - h / 2), (u0 + w / 2, v + h / 2)]
            else:
                pts = [(u0 + 0.04, v + h / 2), (u0 + w / 2, v - h / 2), (u0 + w - 0.04, v + h / 2)]
            b.prism_y(pts, 0.08, 0.15, mat, M)

    def sunburst(b, side, dist, C, u, v, r, n=7, mats=("deco_gold", "deco_brass"), w0=0.1, w1=0.18, hub="deco_gold",
                 a0=0.0, a1=180.0, gap=0.035):
        """fan of n wedge rays (a0..a1 degrees, 90 = up) around (u, v) on a facade, plus a half hub"""
        M = frame_M(side, dist, C)
        for i in range(n):
            t0 = math.radians(a0 + (a1 - a0) * i / n) + gap
            t1 = math.radians(a0 + (a1 - a0) * (i + 1) / n) - gap
            pts = [(u, v), (u + r * math.cos(t0), v + r * math.sin(t0)), (u + r * math.cos(t1), v + r * math.sin(t1))]
            b.prism_y(pts, w0, w1, mats[i % len(mats)], M)
        if hub:
            hp = [(u + r * 0.26 * math.cos(math.radians(a)), v + r * 0.26 * math.sin(math.radians(a)))
                  for a in (0, 45, 90, 135, 180)]
            b.prism_y(hp, w0, w1 + 0.04, hub, M)

    def rays(b, side, dist, C, u, v, r, angles, width=7.0, mats=("deco_gold", "deco_brass"), w0=0.0, w1=0.12,
             lengths=None):
        """radiant crown: separate wedge rays (widening outwards) fanning from (u, v)"""
        M = frame_M(side, dist, C)
        for i, a in enumerate(angles):
            rr = r * (lengths[i % len(lengths)] if lengths else 1.0)
            t0, t1 = math.radians(a - width / 2), math.radians(a + width / 2)
            pts = [(u + 0.05 * math.cos(math.radians(a)), v + 0.05 * math.sin(math.radians(a))),
                   (u + rr * math.cos(t0), v + rr * math.sin(t0)), (u + rr * math.cos(t1), v + rr * math.sin(t1))]
            b.prism_y(pts, w0, w1, mats[i % len(mats)], M)

    def fin(b, x, y, z0, h, d, t, mat, axis="x"):
        """triangular gold fin standing on (x, y, z0): base length d along `axis`, apex h above the inner end"""
        if axis == "x":
            pts = [(x, z0), (x + d, z0), (x, z0 + h)]
            b.prism_y([(px, pz) for px, pz in pts], y - t / 2, y + t / 2, mat)
        else:
            pts = [(y, z0), (y + d, z0), (y, z0 + h)]
            M = Matrix.Translation((x, 0, 0)) @ rot_xyz(z=90).to_4x4()
            b.prism_y([(py, pz) for py, pz in pts], -t / 2, t / 2, mat, M)

    def pylon(b, x, y, z, s=1.0, mat="deco_sand", cap="deco_gold"):
        """stepped corner finial on a setback roof"""
        b.bounds(x - 0.24 * s, x + 0.24 * s, y - 0.24 * s, y + 0.24 * s, z, z + 0.55 * s, mat)
        b.cone((x, y, z + 0.55 * s), 0.21 * s, 0.55 * s, cap, sides=4, rot=45, under=mat)

    def cornice(b, x0, x1, y0, y1, z, h=0.16, out=0.1, mat="deco_teal", line="deco_gold"):
        b.bounds(x0 - out, x1 + out, y0 - out, y1 + out, z, z + h, mat)
        if line:
            b.bounds(x0 - out * 0.4, x1 + out * 0.4, y0 - out * 0.4, y1 + out * 0.4, z - 0.07, z, line)

    def deco_window(b, lit, side, dist, u, v, w, h, C=(0, 0), frame="deco_black", mull="deco_brass", n=2, lit_on=True):
        R, at = facade(side, dist, C)
        b.fbox(at(u, 0.03, v), (w + 0.22, 0.12, h + 0.22), frame, R)
        b.fbox(at(u, 0.07, v), (w, 0.06, h), "deco_glass", R)
        if lit is not None and lit_on:
            lit.fbox(at(u, 0.115, v), (w - 0.05, 0.03, h - 0.05), LIT, R)
        for i in range(1, n):
            b.fbox(at(u - w / 2 + w * i / n, 0.13, v), (0.07, 0.06, h), mull, R)

    def porthole(b, lit, side, dist, u, v, r=0.3, C=(0, 0), frame="deco_chrome", on=True):
        R, at = facade(side, dist, C)
        Rr = R @ rot_xyz(x=-90)
        b.cyl(at(u, -0.02, v), r + 0.1, 0.14, frame, sides=8, R=Rr, rot=22.5)
        b.cyl(at(u, 0.05, v), r, 0.08, "deco_glass", sides=8, R=Rr, rot=22.5)
        if lit is not None and on:
            lit.cyl(at(u, 0.11, v), r - 0.04, 0.03, LIT, sides=8, R=Rr, rot=22.5)

    def deco_lamp(b, lit, x, y, z=G, h=1.9, s=1.0):
        """black lamp standard with a gold head and an amber glass block"""
        b.cyl((x, y, z), 0.12 * s, h, "deco_black", sides=4, rot=45, r2=0.07 * s)
        b.bounds(x - 0.17 * s, x + 0.17 * s, y - 0.17 * s, y + 0.17 * s, z + h, z + h + 0.07, "deco_gold")
        if lit is not None:
            lit.bounds(x - 0.13 * s, x + 0.13 * s, y - 0.13 * s, y + 0.13 * s, z + h + 0.07, z + h + 0.47 * s, LIT)
        b.cone((x, y, z + h + 0.47 * s), 0.24 * s, 0.3 * s, "deco_gold", sides=4, rot=45)

    def planter(b, x, y, z=G, w=0.7, d=0.7, h=0.45, mat="deco_teal", trim="deco_gold", plant=True, ph=1.1):
        b.bounds(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + h, mat)
        b.bounds(x - w / 2 - 0.04, x + w / 2 + 0.04, y - d / 2 - 0.04, y + d / 2 + 0.04, z + h - 0.07, z + h, trim)
        if plant:
            b.cone((x, y, z + h), min(w, d) * 0.42, ph, "hedge", sides=6, under="leaf_dark")

    def rrect(x0, x1, y0, y1, r, corners=("fr", "fl"), seg=3):
        """rounded rectangle outline (CCW); corners in fr, fl, bl, br are rounded with radius r"""
        pts = []
        for name, cx, cy, a0 in (("br", x1, y0, -90), ("fr", x1, y1, 0), ("fl", x0, y1, 90), ("bl", x0, y0, 180)):
            if name in corners and r > 0:
                ox = cx - r if cx == x1 else cx + r
                oy = cy - r if cy == y1 else cy + r
                for k in range(seg + 1):
                    a = math.radians(a0 + 90 * k / seg)
                    pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
            else:
                pts.append((cx, cy))
        return pts

    def rblock(b, x0, x1, y0, y1, z0, z1, mat, r=0.9, corners=("fr", "fl"), seg=3):
        return b.prism(rrect(x0, x1, y0, y1, r, corners, seg), z0, z1, mat)

    def bands(b, x0, x1, y0, y1, zs, mat, r=0.9, corners=("fr", "fl"), t=0.09, out=0.05, seg=3):
        """streamline speed lines wrapping a (rounded) block"""
        for z in zs:
            b.prism(rrect(x0 - out, x1 + out, y0 - out, y1 + out, r + out if r > 0 else 0, corners, seg), z, z + t, mat)

    def star(b, c, r, t, mat, inner=0.45, R=None):
        """5-point star slab standing up, facing +Y (front) unless R"""
        poly = []
        for i in range(10):
            a = math.radians(90 + 36 * i)
            rr = r if i % 2 == 0 else r * inner
            poly.append((rr * math.cos(a), rr * math.sin(a)))
        M = Matrix.Translation(Vector(c)) @ (R if R is not None else rot_xyz(x=90)).to_4x4()
        vs = b.prism(poly, -t / 2, t / 2, mat, M)
        caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
        bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")

    def star3d(b, c, r, t=0.16, mat="deco_gold", inner=0.45):
        star(b, c, r, t, mat, inner)
        star(b, c, r, t, mat, inner, R=rot_xyz(x=90, z=90))

    def needle(b, x, y, z, h, r=0.18, base_mat="deco_black", mat="deco_gold", collar=0.3):
        b.bounds(x - r - 0.1, x + r + 0.1, y - r - 0.1, y + r + 0.1, z, z + collar, base_mat)
        b.cyl((x, y, z + collar), r + 0.04, 0.3, mat, sides=4, rot=45, r2=r - 0.02)
        b.cone((x, y, z + collar + 0.3), r - 0.02, h - collar - 0.3, mat, sides=4, rot=45)
        return z + h

    def tier(b, lit, x0, x1, y0, y1, z0, z1, specs, seed=0, mat="deco_cream"):
        """a cream block with window fields: specs = {side: (nb, floors, v0, v1, uw[, lit_frac])}"""
        b.bounds(x0, x1, y0, y1, z0, z1, mat)
        C = ((x0 + x1) / 2, (y0 + y1) / 2)
        hw, hd = (x1 - x0) / 2, (y1 - y0) / 2
        for k, (side, sp) in enumerate(specs.items()):
            dist = hd if side in ("front", "back") else hw
            nb, fl, v0, v1, uw = sp[:5]
            lf = sp[5] if len(sp) > 5 else 0.55
            field(b, lit, side, dist, C, uw, v0, v1, nb, fl, seed=seed * 10 + k, lit_frac=lf)
        return C, hw, hd

    def figure(res, pos, shirt="deco_teal", hat="deco_black", facing=0.0):
        K.resident(res, pos, R=rot_xyz(z=facing), shirt=shirt, hat=hat, s=0.62, detail=False)

    # ============================================================== Common 1: Chrome Corner Diner
    def b_corner_diner(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        X0, X1, Y0, Y1, Z1 = -2.9, 2.9, -1.9, 1.2, 3.3
        C = (0, (Y0 + Y1) / 2)
        D = (Y1 - Y0) / 2
        AC = ("fr", "fl", "bl", "br")
        rblock(base, X0, X1, Y0, Y1, G, G + 0.7, "deco_teal", r=1.05, corners=AC, seg=2)
        rblock(base, X0 + 0.04, X1 - 0.04, Y0 + 0.04, Y1 - 0.04, G + 0.7, Z1, "deco_cream", r=1.0, corners=AC, seg=2)
        bands(base, X0, X1, Y0, Y1, (G + 0.7, Z1 - 0.5), "deco_red", r=1.0, corners=AC, t=0.16, out=0.05, seg=2)
        rblock(base, X0 - 0.2, X1 + 0.2, Y0 - 0.2, Y1 + 0.2, Z1, Z1 + 0.2, "deco_chrome", r=1.2, corners=AC, seg=2)
        # front: ribbon windows either side of a centre door, door with porthole, chrome canopy
        for su, run in ((-1, (0, 3)), (1, (1, 3))):
            ribbon(base, lit, "front", D, C, 1.65, G + 1.55, 1.05, 4, u=su * 1.25, lit_run=run)
        R, at = facade("front", D, C)
        base.fbox(at(0, 0.04, G + 1.15), (0.95, 0.1, 1.95), "deco_chrome", R)
        base.fbox(at(0, 0.09, G + 1.1), (0.75, 0.08, 1.8), "deco_red", R)
        porthole(base, lit, "front", D + 0.13, 0.0, G + 1.5, r=0.2, C=C)
        base.fbox(at(0, 0.5, G + 2.3), (1.5, 1.0, 0.12), "deco_red", R)
        base.fbox(at(0, 1.0, G + 2.3), (1.54, 0.06, 0.2), "deco_chrome", R)
        # right side ribbon + left side portholes
        ribbon(base, lit, "right", X1, (0, C[1]), 1.1, G + 1.55, 1.0, 2, lit_run=(0, 2))
        for u in (-0.5, 0.5):
            porthole(base, lit, "left", -X0, u, G + 1.6, r=0.26, C=(0, C[1]), on=u > 0)
        # stepped parapet over the door + small gold sunburst
        base.bounds(-1.0, 1.0, Y1 - 0.5, Y1 - 0.05, Z1 + 0.2, Z1 + 0.75, "deco_sand")
        base.bounds(-0.55, 0.55, Y1 - 0.45, Y1 - 0.1, Z1 + 0.75, Z1 + 1.15, "deco_sand")
        sunburst(base, "front", Y1 - 0.05, (0, 0), 0.0, Z1 + 0.22, 0.48, n=5, w0=0.0, w1=0.08)
        # abstract blade sign at the front-left corner: discs + diamond + gold ball (no text)
        BX, BY = X0 + 0.85, Y1 - 0.45
        base.bounds(BX - 0.1, BX + 0.1, BY - 0.55, BY + 0.55, Z1 + 0.2, 6.15, "deco_cream")
        base.bounds(BX - 0.12, BX + 0.12, BY - 0.6, BY + 0.6, 6.1, 6.2, "deco_red")
        for i, (z, m) in enumerate(((Z1 + 0.85, "deco_red"), (Z1 + 1.65, "deco_teal"), (Z1 + 2.4, "deco_red"))):
            base.cyl((BX - 0.13, BY, z), 0.38, 0.26, m, sides=8, R=rot_xyz(y=90), rot=22.5)
        base.box((BX, BY, Z1 + 1.25), (0.3, 0.42, 0.42), "deco_gold", rot_xyz(x=45))
        base.ico((BX, BY, 6.45), 0.25, "deco_gold", sub=1)
        lit.bounds(BX - 0.13, BX + 0.13, BY + 0.57, BY + 0.6, Z1 + 0.4, 5.9, LIT)            # neon edge strip
        # stage 2: parasol table, stools, planters
        ex.cyl((2.3, 2.55, G), 0.06, 1.7, "deco_chrome", sides=4)
        ex.cone((2.3, 2.55, G + 1.5), 0.9, 0.45, "deco_teal", sides=8, under="deco_mint")
        ex.cyl((2.3, 2.55, G + 0.55), 0.45, 0.08, "deco_chrome", sides=8)
        for dx in (-0.65, 0.65):
            ex.cyl((2.3 + dx, 2.55, G), 0.18, 0.4, "deco_red", sides=6)
        for sx in (-1, 1):
            planter(ex, sx * 3.05, -2.7, w=0.6, d=0.6, ph=0.8)
        planter(ex, -2.4, 2.75, w=0.9, d=0.5, ph=0.7)
        figure(res, (-0.9, 2.2, G), shirt="deco_red", hat="trim_white")

    # ============================================================== Common 2: Brass Flats
    def b_brass_flats(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        base.cbox(0, 2.65, 7.0, 1.6, G - 0.02, G + 0.03, "lawn", 0.3)
        X0, X1, Y0, Y1, Z1 = -2.9, 2.9, -2.4, 1.15, 5.3
        C = (0, (Y0 + Y1) / 2)
        D = (Y1 - Y0) / 2
        rblock(base, X0, X1, Y0, Y1, G, G + 0.45, "deco_black", r=1.0, corners=("fr",))
        rblock(base, X0, X1, Y0, Y1, G + 0.45, Z1, "deco_cream", r=1.0, corners=("fr",))
        bands(base, X0, X1, Y0, Y1, (G + 2.6, Z1 - 0.12), "deco_brass", r=1.0, corners=("fr",), t=0.12, out=0.06)
        # ribbon windows: two floors left and right of the stair bay
        for v, runs in ((G + 1.55, ((0, 2), (1, 2))), (G + 3.75, ((1, 2), (0, 1)))):
            ribbon(base, lit, "front", D, C, 1.9, v, 1.0, 3, u=-1.7, lit_run=runs[0], mull="deco_brass")
            ribbon(base, lit, "front", D, C, 1.4, v, 1.0, 2, u=1.25, lit_run=runs[1], mull="deco_brass")
        for v in (G + 1.55, G + 3.75):
            ribbon(base, lit, "right", X1, (0, C[1]), 1.6, v, 1.0, 2, u=0.45, lit_run=(0, 1), mull="deco_brass")
            porthole(base, lit, "left", -X0, 0.0, v, r=0.3, C=(0, C[1]), frame="deco_brass", on=v < 2)
        # stair bay: projecting tall window rising above the roof, stepped gold cap
        SX0, SX1 = -0.55, 0.55
        base.bounds(SX0 - 0.15, SX1 + 0.15, Y1 - 0.2, Y1 + 0.3, G + 0.45, Z1 + 1.1, "deco_sand")
        R, at = facade("front", Y1 + 0.3, (0, 0))
        base.fbox(at(0, 0.03, G + 3.35), (0.8, 0.08, 3.1), "deco_glass", R)
        lit.fbox(at(0, 0.075, G + 3.6), (0.72, 0.03, 2.3), LIT, R)
        for v in (G + 2.6, G + 3.6, G + 4.6):
            base.fbox(at(0, 0.11, v), (0.8, 0.08, 0.1), "deco_brass", R)
        base.bounds(SX0 - 0.05, SX1 + 0.05, Y1 - 0.15, Y1 + 0.25, Z1 + 1.1, Z1 + 1.45, "deco_sand")
        base.bounds(SX0 + 0.15, SX1 - 0.15, Y1 - 0.1, Y1 + 0.2, Z1 + 1.45, Z1 + 1.75, "deco_gold")
        chevrons(base, "front", Y1 + 0.3, (0, 0), 1.3, Z1 + 0.75, 3, h=0.3, band="deco_black")
        # door + canopy
        base.fbox(at(0, 0.04, G + 0.95), (1.0, 0.1, 1.55), "deco_black", R)
        base.fbox(at(0, 0.09, G + 0.9), (0.72, 0.08, 1.4), "deco_teal", R)
        base.fbox(at(0, 0.45, G + 1.85), (1.5, 0.8, 0.1), "deco_brass", R)
        # roof edge: stepped parapet ends + brass rail on the rounded corner balcony
        for sx in (-1,):
            base.bounds(X0, X0 + 0.9, Y0, Y1, Z1, Z1 + 0.45, "deco_sand")
        base.bounds(X0 + 0.2, X0 + 0.7, Y0 + 0.4, Y1 - 0.4, Z1 + 0.45, Z1 + 0.8, "deco_sand")
        bands(base, 1.0, X1, Y0 + 1.6, Y1, (Z1 + 0.45,), "deco_teal", r=1.0, corners=("fr",), t=0.08, out=0.0)
        for x, y in ((2.6, 0.85), (1.3, 1.1), (2.85, -0.4)):
            base.bounds(x - 0.04, x + 0.04, y - 0.04, y + 0.04, Z1, Z1 + 0.45, "deco_brass")
        # stage 2: hedges, planters, lamp
        K.hedge(ex, -3.2, -1.0, 2.0, 2.45, z=G, h=0.5)
        K.hedge(ex, 1.0, 3.2, 2.0, 2.45, z=G, h=0.5)
        planter(ex, -0.85, 1.75, w=0.45, d=0.45, ph=0.7)
        planter(ex, 0.85, 1.75, w=0.45, d=0.45, ph=0.7)
        deco_lamp(ex, lit, 2.6, 3.05, G, h=1.4, s=0.9)
        figure(res, (0.45, 2.75, G), shirt="deco_mint", hat=None)

    # ============================================================== Rare 1: Cinema Palace
    def b_cinema_palace(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        X0, X1, Y0, Y1, Z1 = -3.15, 3.15, -2.7, 0.7, 4.7
        C = (0, (Y0 + Y1) / 2)
        D = (Y1 - Y0) / 2
        base.bounds(X0 - 0.06, X1 + 0.06, Y0 - 0.06, Y1 + 0.06, G, G + 0.4, "deco_black")
        base.bounds(X0, X1, Y0, Y1, G + 0.4, Z1, "deco_cream")
        cornice(base, X0, X1, Y0, Y1, Z1, mat="deco_red", line="deco_gold")
        # stepped centre parapet
        base.bounds(-1.7, 1.7, Y1 - 0.6, Y1 - 0.05, Z1 + 0.16, Z1 + 0.85, "deco_cream")
        base.bounds(-1.0, 1.0, Y1 - 0.55, Y1 - 0.1, Z1 + 0.85, Z1 + 1.4, "deco_sand")
        chevrons(base, "front", Y1 - 0.05, (0, 0), 3.2, Z1 + 0.5, 6, h=0.32, band=None, up=True)
        # side piers (fluting) on the front corners
        R, at = facade("front", D, C)
        for su in (-2.8, -2.35, 2.35, 2.8):
            base.fbox(at(su, 0.1, (G + 0.4 + Z1) / 2), (0.3, 0.2, Z1 - G - 0.4), "deco_sand", R)
        # poster frames (abstract coloured panels, brass frames, amber backlight)
        for su, m1, m2 in ((-1.75, "deco_teal", "deco_gold"), (1.75, "deco_red", "deco_teal")):
            base.fbox(at(su, 0.04, G + 1.45), (0.85, 0.08, 1.4), "deco_brass", R)
            lit.fbox(at(su, 0.09, G + 1.45), (0.7, 0.03, 1.25), LIT, R)
            base.fbox(at(su, 0.13, G + 1.7), (0.45, 0.06, 0.45), m1, R @ rot_xyz(y=45))
            base.fbox(at(su, 0.13, G + 1.05), (0.55, 0.06, 0.18), m2, R)
        # three doors under the marquee
        for su in (-0.75, 0.0, 0.75):
            base.fbox(at(su, 0.04, G + 1.2), (0.62, 0.08, 1.6), "deco_black", R)
            base.fbox(at(su, 0.09, G + 1.15), (0.48, 0.06, 1.45), "deco_teal_dark", R)
        lit.fbox(at(0, 0.1, G + 2.2), (2.1, 0.03, 0.25), LIT, R)
        # V-shaped marquee: black body, red trim, amber bulb strips, abstract shapes (no text)
        MZ0, MZ1 = G + 2.55, G + 3.35
        prof = [(-2.2, 0.0), (2.2, 0.0), (2.2, 0.55), (0.0, 1.75), (-2.2, 0.55)]
        base.prism(prof, MZ0, MZ1, "deco_black", Matrix.Translation((0, Y1, 0)))
        base.prism([(x * 1.03, y * 1.03 - 0.02) for x, y in prof], MZ1, MZ1 + 0.1, "deco_red",
                   Matrix.Translation((0, Y1, 0)))
        for sgn in (-1, 1):
            a = math.atan2(1.2, 2.2)
            Rm = rot_xyz(z=-sgn * math.degrees(a))
            mid = Vector((sgn * 1.1, Y1 + 1.15 + 0.03, (MZ0 + MZ1) / 2))
            nrm = Rm @ Vector((0, 1, 0))
            lit.box(mid + nrm * 0.02, (2.45, 0.03, 0.12), LIT, Rm)
            lit.box(mid + nrm * 0.02 + Vector((0, 0, -0.3)), (2.45, 0.03, 0.08), LIT, Rm)
            for k, (t, m) in enumerate(((0.35, "deco_gold"), (0.7, "deco_teal"))):
                p = Vector((sgn * 2.2 * (1 - t), Y1 + 0.55 + 1.2 * t, (MZ0 + MZ1) / 2 + 0.05))
                base.cyl(p + nrm * 0.02, 0.2, 0.06, m, sides=6, R=Rm @ rot_xyz(x=-90))
        # blade sign: tall cream pylon projecting from the facade over the marquee, stacked abstract shapes
        BY0, BY1, BZ0, BZ1 = Y1, Y1 + 1.05, MZ1 + 0.1, 9.05
        base.bounds(-0.17, 0.17, BY0 - 0.2, BY1, BZ0, BZ1, "deco_cream")
        base.bounds(-0.2, 0.2, BY1 - 0.1, BY1 + 0.04, BZ0, BZ1, "deco_red")
        lit.bounds(-0.08, 0.08, BY1 + 0.04, BY1 + 0.07, BZ0 + 0.2, BZ1 - 0.2, LIT)
        shapes = [("disc", "deco_teal"), ("diamond", "deco_gold"), ("disc", "deco_red"), ("chev", "deco_gold"),
                  ("disc", "deco_teal")]
        for i, (kind, m) in enumerate(shapes):
            z = BZ0 + 0.55 + i * 0.95
            yc = (BY0 + BY1) / 2 + 0.05
            if kind == "disc":
                base.cyl((-0.22, yc, z), 0.36, 0.44, m, sides=8, R=rot_xyz(y=90), rot=22.5)
            elif kind == "diamond":
                base.box((0, yc, z), (0.42, 0.55, 0.55), m, rot_xyz(x=45))
            else:
                for sx in (-1, 1):
                    base.prism_y([(-0.45, -0.2), (0.0, 0.2), (0.45, -0.2), (0.45, 0.05), (0.0, 0.45), (-0.45, 0.05)],
                                 -0.06, 0.06, m, Matrix.Translation((sx * 0.2, yc, z)) @ rot_xyz(z=90).to_4x4())
        base.cone((0, (BY0 + BY1) / 2, BZ1), 0.32, 0.5, "deco_gold", sides=4, rot=45)
        base.ico((0, (BY0 + BY1) / 2, BZ1 + 0.62), 0.18, "deco_gold", sub=1)
        # sides: tall fluted stone, a few slit windows
        for side, dist in (("left", -X0), ("right", X1)):
            field(base, lit, side, dist, (0, C[1]), 2.4, G + 2.3, Z1 - 0.5, 3, 1, seed=3, lit_frac=0.4)
        field(base, None, "back", D, C, 4.0, G + 2.3, Z1 - 0.5, 4, 1)
        # stage 2: rope posts, planters, lamp
        for x in (-1.6, -0.8, 0.8, 1.6):
            ex.cyl((x, 2.5, G), 0.07, 0.75, "deco_gold", sides=4)
            ex.ico((x, 2.5, G + 0.8), 0.1, "deco_gold", sub=1)
        for sx in (-1, 1):
            ex.box((sx * 1.2, 2.5, G + 0.62), (0.75, 0.05, 0.06), "deco_red")
            planter(ex, sx * 2.85, 2.6, w=0.7, d=0.7, ph=0.9)
        figure(res, (0.0, 2.9, G), shirt="deco_red", hat="deco_black", facing=180)

    # ============================================================== Rare 2: Zigzag Apartments
    def b_zigzag_apartments(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        base.cbox(0, 2.75, 7.0, 1.3, G - 0.02, G + 0.03, "lawn", 0.3)
        X0, X1, Y0, Y1, Z1 = -3.2, 3.2, -2.3, 0.95, 5.9
        C = (0, (Y0 + Y1) / 2)
        D = (Y1 - Y0) / 2
        rblock(base, X0, X1, Y0, Y1, G, G + 0.45, "deco_black", r=0.95)
        rblock(base, X0, X1, Y0, Y1, G + 0.45, Z1, "deco_cream", r=0.95)
        bands(base, X0, X1, Y0, Y1, (G + 2.2, G + 4.0), "deco_teal", r=0.95, t=0.14, out=0.08)
        # ribbon windows per floor (horizontal read), lit runs vary
        runs = [((0, 2), (2, 1)), ((1, 2), (0, 2)), ((0, 1), (1, 2))]
        for f, v in enumerate((G + 1.3, G + 3.1, G + 4.9)):
            ribbon(base, lit, "front", D, C, 2.2, v, 0.95, 3, u=-1.6, lit_run=runs[f][0], mull="deco_brass")
            ribbon(base, lit, "front", D, C, 2.2, v, 0.95, 3, u=1.6, lit_run=runs[f][1], mull="deco_brass")
            ribbon(base, lit, "right", X1, (0, C[1]), 1.3, v, 0.9, 2, lit_run=(f % 2, 1), mull="deco_brass")
            ribbon(base, lit, "left", -X0, (0, C[1]), 1.3, v, 0.9, 2, lit_run=((f + 1) % 2, 1), mull="deco_brass")
            ribbon(base, None, "back", D, C, 5.0, v, 0.9, 5, mull="deco_brass")
        # zigzag friezes over the ribbons + zigzag parapet on the roof edge
        for v in (G + 1.98, G + 3.78):
            for su in (-1.6, 1.6):
                chevrons(base, "front", D, C, 2.2, v, 5, h=0.24, band=None, u=su)
        PZ = Z1
        n = 12
        for i in range(n):
            x0 = X0 + 0.95 + (X1 - X0 - 1.9) * i / n
            x1 = X0 + 0.95 + (X1 - X0 - 1.9) * (i + 1) / n
            base.prism_y([(x0, PZ), (x1, PZ), ((x0 + x1) / 2, PZ + 0.75)], Y1 - 0.18, Y1, ("deco_gold", "deco_teal")[i % 2])
        cornice(base, X0 + 0.95, X1 - 0.95, Y1 - 0.2, Y1 - 0.05, Z1 - 0.15, h=0.15, out=0.06, mat="deco_sand", line=None)
        # centre stair tower: piers + tall slot, stepped teal and gold cap
        base.bounds(-0.75, 0.75, Y1 - 0.25, Y1 + 0.3, G + 0.45, Z1 + 2.3, "deco_sand")
        R, at = facade("front", Y1 + 0.3, (0, 0))
        base.fbox(at(0, 0.03, G + 4.6), (0.6, 0.08, 4.6), "deco_glass", R)
        lit.fbox(at(0, 0.075, G + 5.2), (0.52, 0.03, 3.2), LIT, R)
        for v in (G + 3.2, G + 5.0):
            base.fbox(at(0, 0.11, v), (0.6, 0.08, 0.3), "deco_bronze", R)
        base.bounds(-0.6, 0.6, Y1 - 0.2, Y1 + 0.25, Z1 + 2.3, Z1 + 2.65, "deco_teal")
        base.bounds(-0.35, 0.35, Y1 - 0.12, Y1 + 0.17, Z1 + 2.65, Z1 + 2.95, "deco_gold")
        # door + canopy
        base.fbox(at(0, 0.04, G + 1.0), (0.85, 0.1, 1.6), "deco_black", R)
        base.fbox(at(0, 0.09, G + 0.95), (0.6, 0.08, 1.45), "deco_teal", R)
        base.fbox(at(0, 0.4, G + 1.95), (1.3, 0.7, 0.1), "deco_black", R)
        base.fbox(at(0, 0.75, G + 1.95), (1.34, 0.05, 0.16), "deco_gold", R)
        # stage 2: hedges, planters, bike-rack-ish rail
        K.hedge(ex, -3.2, -1.0, 2.2, 2.6, z=G, h=0.5)
        K.hedge(ex, 1.0, 3.2, 2.2, 2.6, z=G, h=0.5)
        planter(ex, -0.75, 1.75, w=0.45, d=0.45, ph=0.75)
        planter(ex, 0.75, 1.75, w=0.45, d=0.45, ph=0.75)
        deco_lamp(ex, lit, -2.6, 3.1, G, h=1.5, s=0.9)
        figure(res, (1.3, 2.95, G), shirt="deco_teal", hat=None)

    # ============================================================== Rare 3: Sunburst Bank
    def b_sunburst_bank(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        X0, X1, Y0, Y1, ZB, Z1 = -3.05, 3.05, -2.7, 0.8, G + 0.6, 5.7
        C = (0, (Y0 + Y1) / 2)
        D = (Y1 - Y0) / 2
        # stepped stone plinth (three steps on the front)
        for i, (out, z) in enumerate(((0.55, G + 0.2), (0.35, G + 0.4), (0.15, ZB))):
            base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + out + 0.25 * (2 - i) * 0.0 + out, G, z,
                        ("deco_stone", "deco_sand", "deco_stone")[i])
        base.bounds(X0, X1, Y0, Y1, ZB, Z1, "deco_cream")
        cornice(base, X0, X1, Y0, Y1, Z1, h=0.2, mat="deco_sand", line="deco_gold")
        base.bounds(X0 + 0.1, X1 - 0.1, Y0 + 0.1, Y1 - 0.1, Z1 + 0.2, Z1 + 0.5, "deco_cream")
        # fluted pilasters + tall windows with bronze grilles
        R, at = facade("front", D, C)
        for su in (-2.75, -1.6, 1.6, 2.75):
            base.fbox(at(su, 0.12, (ZB + Z1) / 2), (0.42, 0.24, Z1 - ZB), "deco_sand", R)
            base.fbox(at(su, 0.25, Z1 - 0.35), (0.5, 0.1, 0.3), "deco_gold", R)
        for su, on in ((-2.18, True), (2.18, False)):
            base.fbox(at(su, 0.03, ZB + 2.2), (0.7, 0.08, 3.0), "deco_glass", R)
            if on:
                lit.fbox(at(su, 0.075, ZB + 1.55), (0.62, 0.03, 1.6), LIT, R)
            else:
                lit.fbox(at(su, 0.075, ZB + 3.0), (0.62, 0.03, 1.2), LIT, R)
            for v in (ZB + 1.2, ZB + 2.2, ZB + 3.2):
                base.fbox(at(su, 0.11, v), (0.7, 0.06, 0.08), "deco_bronze", R)
            base.fbox(at(su, 0.11, ZB + 2.2), (0.07, 0.06, 3.0), "deco_bronze", R)
        # frontispiece: projecting centre pylon, big gold sunburst over bronze doors, stepped crest
        FX = 1.15
        FY1 = Y1 + 0.45
        base.bounds(-FX, FX, Y1 - 0.1, FY1, ZB, 7.4, "deco_cream")
        for sx in (-1, 1):
            base.bounds(sx * FX - 0.22, sx * FX + 0.22, FY1 - 0.15, FY1 + 0.12, ZB, 7.7, "deco_sand")
        Rf, atf = facade("front", FY1, (0, 0))
        base.fbox(atf(0, 0.03, ZB + 1.15), (1.15, 0.08, 2.3), "deco_black", Rf)
        base.fbox(atf(0, 0.08, ZB + 1.0), (0.85, 0.06, 2.0), "deco_bronze", Rf)
        base.fbox(atf(0, 0.11, ZB + 1.0), (0.05, 0.04, 2.0), "deco_gold", Rf)
        lit.fbox(atf(0, 0.1, ZB + 2.1), (0.8, 0.03, 0.18), LIT, Rf)
        base.fbox(atf(0, 0.03, ZB + 3.65), (1.9, 0.06, 2.4), "deco_black", Rf)
        sunburst(base, "front", FY1, (0, 0), 0.0, ZB + 2.55, 1.0, n=9, w0=0.06, w1=0.16)
        lit.fbox(atf(0, 0.075, ZB + 3.4), (0.3, 0.03, 0.5), LIT, Rf)
        base.bounds(-0.8, 0.8, Y1 - 0.05, FY1 - 0.05, 7.4, 7.85, "deco_sand")
        base.bounds(-0.45, 0.45, Y1, FY1 - 0.1, 7.85, 8.25, "deco_gold")
        base.cone((0, (Y1 + FY1) / 2, 8.25), 0.3, 0.6, "deco_gold", sides=4, rot=45)
        chevrons(base, "front", FY1, (0, 0), 1.9, 6.75, 4, h=0.3)
        # side pylons with gold caps
        for sx in (-1, 1):
            base.bounds(sx * 2.9 - 0.25, sx * 2.9 + 0.25, Y1 - 0.4, Y1 + 0.1, Z1 + 0.2, Z1 + 0.9, "deco_sand")
            base.cone((sx * 2.9, Y1 - 0.15, Z1 + 0.9), 0.25, 0.45, "deco_gold", sides=4, rot=45)
        for side, dist in (("left", -X0), ("right", X1)):
            field(base, lit, side, dist, (0, C[1]), 2.4, ZB + 1.0, Z1 - 0.6, 3, 2, seed=5, lit_frac=0.4)
        field(base, None, "back", D, C, 4.6, ZB + 1.0, Z1 - 0.6, 4, 2)
        # stage 2: lamps, planters, brass bollards
        for sx in (-1, 1):
            deco_lamp(ex, lit, sx * 1.7, 2.65, G, h=1.6)
            planter(ex, sx * 2.9, 2.75, w=0.65, d=0.65, ph=0.9)
        figure(res, (0.8, 2.6, G), shirt="deco_teal_dark", hat="deco_black")

    # ============================================================== Legendary 1: Stepped Tower
    def b_stepped_tower(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        X1, Y10, Y11, T1 = 2.75, -2.45, 1.85, 6.4
        C1 = (0.0, (Y10 + Y11) / 2)
        D1 = (Y11 - Y10) / 2
        base.bounds(-X1 - 0.08, X1 + 0.08, Y10 - 0.08, Y11 + 0.08, G, G + 0.45, "deco_black")
        base.bounds(-X1, X1, Y10, Y11, G + 0.45, T1, "deco_cream")
        field(base, lit, "front", D1, C1, 4.7, G + 3.55, 5.85, 5, 3, seed=1)
        chevrons(base, "front", D1, C1, 4.9, 6.12, 7)
        for su, on in ((-1, True), (1, False)):
            deco_window(base, lit, "front", D1, su * 1.75, G + 1.65, 1.1, 1.55, C=C1, lit_on=on)
        R, at = facade("front", D1, C1)
        base.fbox(at(0, 0.06, G + 1.75), (1.9, 0.12, 3.1), "deco_black", R)
        base.fbox(at(0, 0.13, G + 0.95), (1.05, 0.06, 1.5), "deco_teal", R)
        base.fbox(at(0, 0.17, G + 0.95), (0.05, 0.04, 1.5), "deco_gold", R)
        lit.fbox(at(0, 0.15, G + 1.95), (1.05, 0.03, 0.36), LIT, R)
        base.fbox(at(0, 0.45, G + 2.3), (2.1, 0.9, 0.12), "deco_black", R)
        base.fbox(at(0, 0.9, G + 2.3), (2.14, 0.06, 0.18), "deco_gold", R)
        sunburst(base, "front", D1, C1, 0.0, G + 2.4, 0.86, n=7, w0=0.12, w1=0.2)
        for su in (-1.05, 1.05):
            base.fbox(at(su, 0.14, (G + 0.45 + 5.95) / 2), (0.3, 0.28, 5.95 - G - 0.45), "deco_sand", R)
        for side in ("left", "right"):
            field(base, lit, side, X1, (0, C1[1]), 3.3, G + 4.0, 5.85, 4, 2, seed=2)
        field(base, lit, "back", D1, C1, 4.4, G + 1.0, 5.85, 4, 3, seed=3, lit_frac=0.35)
        cornice(base, -X1, X1, Y10, Y11, T1)
        WX0, WX1, WY0, WY1, WT = 2.75, 3.3, -1.5, 0.95, 3.85
        for s in (-1, 1):
            xa, xb = sorted((s * WX0, s * WX1))
            base.bounds(xa, xb, WY0, WY1, G, G + 0.4, "deco_black")
            base.bounds(xa, xb, WY0, WY1, G + 0.4, WT, "deco_cream")
            side = "right" if s > 0 else "left"
            field(base, lit, side, WX1, (0, (WY0 + WY1) / 2), 1.75, G + 0.95, WT - 0.45, 2, 2, seed=4 + s)
            deco_window(base, lit, "front", WY1, 0.0, G + 2.0, 0.3, 2.1, C=((xa + xb) / 2, 0), n=1, lit_on=s < 0)
            cornice(base, xa, xb, WY0, WY1, WT, h=0.14, out=0.07)
            base.bounds(xa + 0.15, xb - 0.15, WY0 + 0.4, WY1 - 0.4, WT + 0.14, WT + 0.55, "deco_sand")
        X2, Y20, Y21, Z2, T2 = 2.0, -2.1, 1.15, T1 + 0.16, 9.35
        C2 = (0.0, (Y20 + Y21) / 2)
        D2 = (Y21 - Y20) / 2
        base.bounds(-X2, X2, Y20, Y21, Z2, T2, "deco_cream")
        field(base, lit, "front", D2, C2, 3.4, Z2 + 0.3, T2 - 0.6, 5, 3, seed=6)
        chevrons(base, "front", D2, C2, 3.6, T2 - 0.3, 5)
        for k, side in enumerate(("left", "right")):
            field(base, lit, side, X2, (0, C2[1]), 2.6, Z2 + 0.3, T2 - 0.6, 3, 3, seed=7 + k)
        field(base, lit, "back", D2, C2, 3.0, Z2 + 0.3, T2 - 0.6, 2, 2, seed=9, lit_frac=0.35)
        cornice(base, -X2, X2, Y20, Y21, T2)
        for sx in (-1, 1):
            for y in (Y10 + 0.35, Y11 - 0.3):
                pylon(base, sx * (X1 - 0.3), y, T1 + 0.16)
            pylon(base, sx * (X2 - 0.3), Y21 - 0.3, T2 + 0.16, s=0.85)
        X3, Y30, Y31, Z3, T3 = 1.38, -1.75, 0.6, T2 + 0.16, 11.45
        C3 = (0.0, (Y30 + Y31) / 2)
        D3 = (Y31 - Y30) / 2
        base.bounds(-X3, X3, Y30, Y31, Z3, T3, "deco_cream")
        field(base, lit, "front", D3, C3, 2.2, Z3 + 0.3, T3 - 0.35, 3, 2, seed=10)
        for k, side in enumerate(("left", "right")):
            field(base, lit, side, X3, (0, C3[1]), 1.7, Z3 + 0.3, T3 - 0.35, 2, 2, seed=11 + k)
        field(base, None, "back", D3, C3, 2.0, Z3 + 0.3, T3 - 0.35, 2, 2)
        cornice(base, -X3, X3, Y30, Y31, T3, mat="deco_gold", line="deco_teal")
        # crown: fan kept below the needle (needle clears the fan tips by > 1 stud)
        ZC = T3 + 0.16
        XA, YA0, YA1 = 1.0, C3[1] - 0.82, C3[1] + 0.82
        base.bounds(-XA, XA, YA0, YA1, ZC, ZC + 0.75, "deco_sand")
        base.bounds(-XA - 0.05, XA + 0.05, YA0 - 0.05, YA1 + 0.05, ZC + 0.75, ZC + 0.87, "deco_teal")
        XB, YB0, YB1 = 0.62, C3[1] - 0.5, C3[1] + 0.5
        base.bounds(-XB, XB, YB0, YB1, ZC + 0.87, ZC + 1.35, "deco_cream")
        base.bounds(-XB - 0.04, XB + 0.04, YB0 - 0.04, YB1 + 0.04, ZC + 1.35, ZC + 1.43, "deco_gold")
        rays(base, "front", (YA1 - YA0) / 2, (0, C3[1]), 0.0, ZC + 0.05, 1.55, [30, 50, 70, 90, 110, 130, 150],
             width=10.0, lengths=(0.8, 0.92, 1.0, 1.08, 1.0, 0.92, 0.8))
        needle(base, 0, C3[1], ZC + 1.43, 1.42, r=0.2)
        lit.bounds(-0.4, 0.4, YB1, YB1 + 0.03, ZC + 0.95, ZC + 1.27, LIT)
        for sx in (-1, 1):
            deco_lamp(base, lit, sx * 1.6, 3.05, G, h=1.75)
            planter(ex, sx * 2.85, 2.75, w=0.8, d=0.8)
            ex.bounds(sx * 0.65 - 0.06, sx * 0.65 + 0.06, 3.15, 3.3, G, G + 0.25, "deco_black")
        ex.bounds(-0.75, 0.75, 3.05, 3.4, G + 0.25, G + 0.33, "deco_brass")
        figure(res, (0.95, 2.55, G))

    # ============================================================== Legendary 2: Grand Deco Hotel
    def b_grand_hotel(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        # streamline wings (rounded outer front corners, ribbon windows, teal bands, flags)
        WY0, WY1, WT = -2.6, 0.75, 7.0
        for s in (-1, 1):
            xa, xb = (-3.35, -1.55) if s < 0 else (1.55, 3.35)
            cor = ("fl",) if s < 0 else ("fr",)
            rblock(base, xa, xb, WY0, WY1, G, G + 0.45, "deco_black", r=0.8, corners=cor)
            rblock(base, xa, xb, WY0, WY1, G + 0.45, WT, "deco_cream", r=0.8, corners=cor)
            bands(base, xa, xb, WY0, WY1, (G + 2.35, G + 4.35), "deco_teal", r=0.8, corners=cor, t=0.13, out=0.07)
            cornice(base, xa, xb, WY0, WY1, WT, h=0.15, out=0.08, mat="deco_teal", line="deco_gold")
            uc = (xa + xb) / 2
            for f, v in enumerate((G + 1.45, G + 3.4, G + 5.4)):
                ribbon(base, lit, "front", WY1, (uc, 0), 1.0, v, 0.95, 2, lit_run=((f + (s > 0)) % 2, 1),
                       mull="deco_brass")
                side = "left" if s < 0 else "right"
                ribbon(base, lit, side, abs(xa if s < 0 else xb), (0, (WY0 + WY1) / 2), 1.8, v, 0.9, 3,
                       lit_run=((f + 1) % 3, 1), mull="deco_brass")
            fx = xa + 0.45 if s < 0 else xb - 0.45
            base.cyl((fx, WY1 - 0.5, WT + 0.15), 0.05, 2.1, "deco_brass", sides=4)
            base.ico((fx, WY1 - 0.5, WT + 2.3), 0.1, "deco_gold", sub=1)
            base.prism_y([(fx, WT + 1.55), (fx - s * 0.9, WT + 1.8), (fx, WT + 2.2)], WY1 - 0.53, WY1 - 0.47,
                         "deco_teal")
        # centre block with piers
        CX, CY0, CY1, CT = 1.6, -2.8, 1.35, 10.0
        C, hw, hd = tier(base, lit, -CX, CX, CY0, CY1, G + 0.45, CT,
                         {"front": (4, 4, G + 3.4, CT - 0.75, 2.7), "back": (3, 3, G + 1.0, CT - 0.75, 2.6, 0.35)},
                         seed=21)
        base.bounds(-CX - 0.06, CX + 0.06, CY0 - 0.06, CY1 + 0.06, G, G + 0.45, "deco_black")
        chevrons(base, "front", hd, C, 2.9, CT - 0.35, 6)
        cornice(base, -CX, CX, CY0, CY1, CT)
        # entrance: tall black portal, revolving-door drum, gold canopy, sunburst
        R, at = facade("front", hd, C)
        base.fbox(at(0, 0.05, G + 1.6), (2.4, 0.1, 2.8), "deco_black", R)
        base.cyl((0, CY1 + 0.15, G), 0.55, 1.75, "deco_teal_dark", sides=8)
        lit.cyl((0, CY1 + 0.15, G + 0.2), 0.57, 1.25, LIT, sides=8)
        base.cyl((0, CY1 + 0.15, G + 1.75), 0.62, 0.12, "deco_gold", sides=8)
        base.fbox(at(0, 0.7, G + 2.3), (2.9, 1.4, 0.14), "deco_black", R)
        base.fbox(at(0, 1.4, G + 2.3), (2.94, 0.06, 0.24), "deco_gold", R)
        for su in (-1.35, 1.35):
            base.cyl(at(su, 1.25, G), 0.06, 2.2, "deco_brass", sides=4)
        sunburst(base, "front", hd, C, 0.0, G + 2.45, 0.8, n=7, w0=0.1, w1=0.18)
        # tower + crown
        TX, TY0, TY1, TT = 1.0, -1.9, 0.55, 11.95
        base.bounds(-TX, TX, TY0, TY1, CT + 0.16, TT, "deco_cream")
        TC = (0, (TY0 + TY1) / 2)
        for k, (side, dist, uw) in enumerate((("front", (TY1 - TY0) / 2, 1.5), ("left", TX, 1.8), ("right", TX, 1.8))):
            field(base, lit, side, dist, TC, uw, CT + 0.45, TT - 0.35, 2, 2, seed=30 + k)
        cornice(base, -TX, TX, TY0, TY1, TT, mat="deco_gold", line="deco_teal")
        for sx in (-1, 1):
            for y in (CY0 + 0.35, CY1 - 0.35):
                pylon(base, sx * (CX - 0.3), y, CT + 0.16, s=0.9)
        ZC = TT + 0.16
        base.bounds(-0.72, 0.72, TC[1] - 0.6, TC[1] + 0.6, ZC, ZC + 0.6, "deco_sand")
        base.bounds(-0.45, 0.45, TC[1] - 0.38, TC[1] + 0.38, ZC + 0.6, ZC + 0.95, "deco_teal")
        rays(base, "front", 0.6, TC, 0.0, ZC + 0.02, 1.15, [35, 62, 90, 118, 145], width=12.0,
             lengths=(0.85, 1.0, 1.1, 1.0, 0.85))
        rays(base, "back", 0.6, TC, 0.0, ZC + 0.02, 1.0, [55, 90, 125], width=13.0)
        needle(base, 0, TC[1], ZC + 0.95, 1.35, r=0.17, base_mat="deco_gold")
        # stage 2: planters, lamps, luggage cart
        for sx in (-1, 1):
            planter(ex, sx * 2.45, 1.75, w=0.7, d=0.55, ph=0.85)
            deco_lamp(ex, lit, sx * 2.0, 3.1, G, h=1.6)
        ex.bounds(-2.95, -2.35, 2.75, 3.15, G + 0.15, G + 0.25, "deco_brass")
        ex.bounds(-2.85, -2.45, 2.85, 3.05, G + 0.25, G + 0.6, "deco_red")
        ex.cyl((-2.65, 2.95, G + 0.6), 0.3, 0.06, "deco_brass", sides=6, R=rot_xyz(x=90))
        figure(res, (0.9, 2.55, G), shirt="deco_red", hat="deco_black")

    # ============================================================== Mythic 1: Sunray Spire
    def b_sunray_spire(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        # streamline podium
        PX0, PX1, PY0, PY1, PT = -3.2, 3.2, -2.8, 1.4, 3.1
        rblock(base, PX0, PX1, PY0, PY1, G, G + 0.45, "deco_black", r=1.0)
        rblock(base, PX0, PX1, PY0, PY1, G + 0.45, PT, "deco_cream", r=1.0)
        bands(base, PX0, PX1, PY0, PY1, (G + 2.15,), "deco_teal", r=1.0, t=0.14, out=0.07)
        rblock(base, PX0 - 0.1, PX1 + 0.1, PY0 - 0.1, PY1 + 0.1, PT, PT + 0.18, "deco_teal", r=1.1)
        PC = (0, (PY0 + PY1) / 2)
        for su, run in ((-1.55, (0, 2)), (1.55, (1, 2))):
            ribbon(base, lit, "front", (PY1 - PY0) / 2, PC, 1.3, G + 1.3, 0.95, 2, u=su, lit_run=run)
        for side, dist in (("left", -PX0), ("right", PX1)):
            ribbon(base, lit, side, dist, (0, PC[1]), 2.0, G + 1.3, 0.95, 3, lit_run=(1, 1))
        R, at = facade("front", PY1, (0, 0))
        base.fbox(at(0, 0.05, G + 1.35), (1.4, 0.1, 2.3), "deco_black", R)
        base.fbox(at(0, 0.1, G + 1.0), (0.8, 0.06, 1.6), "deco_teal", R)
        lit.fbox(at(0, 0.1, G + 2.0), (0.8, 0.03, 0.3), LIT, R)
        sunburst(base, "front", PY1, (0, 0), 0.0, PT + 0.18, 0.95, n=7, w0=0.0, w1=0.12)
        # shaft: chamfered piers at the corners, fields on four sides
        SX, SY0, SY1, ST = 1.75, -2.0, 1.0, 12.0
        SC = (0, (SY0 + SY1) / 2)
        base.bounds(-SX, SX, SY0, SY1, PT + 0.18, ST, "deco_cream")
        for k, (side, dist, uw, nb) in enumerate((("front", 1.5, 2.6, 4), ("back", 1.5, 2.6, 3), ("left", SX, 2.2, 3),
                                                   ("right", SX, 2.2, 3))):
            field(base, lit, side, dist, SC, uw, PT + 0.6, ST - 0.7, nb, 6, seed=40 + k,
                  lit_frac=0.35 if side == "back" else 0.55)
        for sx in (-1, 1):
            for sy in (SY0, SY1):
                base.bounds(sx * SX - 0.22, sx * SX + 0.22, sy - 0.22, sy + 0.22, PT + 0.18, ST + 0.55, "deco_sand")
                base.cone((sx * SX, sy, ST + 0.55), 0.2, 0.5, "deco_gold", sides=4, rot=45)
        chevrons(base, "front", 1.5, SC, 3.0, ST - 0.35, 6)
        cornice(base, -SX, SX, SY0, SY1, ST)
        # setback drum
        UX, UY0, UY1, UT = 1.15, -1.65, 0.65, 13.7
        base.bounds(-UX, UX, UY0, UY1, ST + 0.16, UT, "deco_cream")
        UC = (0, (UY0 + UY1) / 2)
        for k, (side, dist, uw) in enumerate((("front", 1.15, 1.6), ("left", UX, 1.6), ("right", UX, 1.6))):
            field(base, lit, side, dist, UC, uw, ST + 0.45, UT - 0.3, 2, 2, seed=50 + k)
        cornice(base, -UX, UX, UY0, UY1, UT, mat="deco_gold", line="deco_teal")
        # the sunray spire: a gold-stepped base, four big ray fans, four tall fins, octagonal needle + ring
        ZS = UT + 0.16
        base.bounds(-0.8, 0.8, UC[1] - 0.8, UC[1] + 0.8, ZS, ZS + 0.5, "deco_teal")
        for side in ("front", "back", "left", "right"):
            rays(base, side, 0.8, UC, 0.0, ZS + 0.02, 1.35, [40, 65, 90, 115, 140], width=11.0,
                 lengths=(0.8, 0.95, 1.12, 0.95, 0.8))
        for ang in (0, 90, 180, 270):
            a = math.radians(ang)
            c, s = round(math.cos(a)), round(math.sin(a))
            M = Matrix.Translation((0, UC[1], 0)) @ rot_xyz(z=ang).to_4x4()
            base.prism_y([(0.18, ZS + 0.5), (0.85, ZS + 0.5), (0.18, 17.1)], -0.07, 0.07, "deco_gold", M)
        base.cyl((0, UC[1], ZS + 0.5), 0.3, 2.6, "deco_gold", sides=8, r2=0.18)
        base.cyl((0, UC[1], ZS + 2.2), 0.42, 0.14, "deco_teal", sides=8)
        base.cone((0, UC[1], ZS + 3.1), 0.18, 1.5, "deco_gold", sides=8)
        base.ico((0, UC[1], ZS + 2.45), 0.26, "deco_gold", sub=1)
        lit.cyl((0, UC[1], ZS + 0.55), 0.82, 0.04, LIT, sides=8)
        # stage 2: planters, lamps
        for sx in (-1, 1):
            planter(ex, sx * 2.6, 2.4, w=0.75, d=0.75, ph=1.0)
            deco_lamp(ex, lit, sx * 1.35, 2.9, G, h=1.6)
        figure(res, (0.6, 2.4, G), shirt="deco_teal", hat="deco_black")

    # ============================================================== Mythic 2: Golden Terminal
    def b_golden_terminal(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        HX, HY0, HY1, HT = 3.0, -1.9, 0.9, 5.3
        HC = (0, (HY0 + HY1) / 2)
        HD = (HY1 - HY0) / 2
        base.bounds(-HX - 0.06, HX + 0.06, HY0 - 0.06, HY1 + 0.06, G, G + 0.4, "deco_black")
        base.bounds(-HX, HX, HY0, HY1, G + 0.4, HT, "deco_cream")
        # barrel-vault roof (teal) with gold ribs, along Y
        seg = 8
        prof = [(-HX + 0.05 + (2 * HX - 0.1) * (0.5 - 0.5 * math.cos(math.pi * k / seg)),
                 HT + 1.6 * math.sin(math.pi * k / seg)) for k in range(seg + 1)]
        base.prism_y(prof, HY0 - 0.05, HY1 - 0.15, "deco_teal")
        for y in (HY0 + 0.6, -0.5):
            base.prism_y([(x * 1.02, z + 0.03) for x, z in prof], y - 0.06, y + 0.06, "deco_gold")
        # frontispiece wall framing the arch, stepped top
        FY = HY1 + 0.25
        base.bounds(-HX, HX, HY1 - 0.15, FY, G + 0.4, 5.6, "deco_cream")
        base.bounds(-2.5, 2.5, HY1 - 0.12, FY, 5.6, 6.25, "deco_cream")
        base.bounds(-1.5, 1.5, HY1 - 0.1, FY - 0.03, 6.25, 6.8, "deco_sand")
        base.bounds(-0.7, 0.7, HY1 - 0.05, FY - 0.08, 6.8, 7.25, "deco_gold")
        cornice(base, -2.5, 2.5, HY1 - 0.12, FY, 6.25, h=0.12, out=0.06, mat="deco_teal", line=None)
        # the great arch: dark glass half-disc, amber wedges between gold ray mullions, black frame
        AR, AZ = 2.15, G + 2.6
        M = frame_M("front", FY, (0, 0))
        n = 9
        ring = [(AR * 1.12 * math.cos(math.pi * k / 12), AZ + AR * 1.12 * math.sin(math.pi * k / 12)) for k in range(13)]
        base.prism_y(ring, 0.0, 0.06, "deco_black", M)
        inner = [(AR * math.cos(math.pi * k / 12), AZ + AR * math.sin(math.pi * k / 12)) for k in range(13)]
        base.prism_y(inner, 0.06, 0.1, "deco_glass", M)
        for i in range(n):
            if i % 2 == 0:
                a0, a1 = math.pi * i / n + 0.03, math.pi * (i + 1) / n - 0.03
                lit.prism_y([(0, AZ), (AR * 0.94 * math.cos(a0), AZ + AR * 0.94 * math.sin(a0)),
                             (AR * 0.94 * math.cos(a1), AZ + AR * 0.94 * math.sin(a1))], 0.1, 0.13, LIT, M)
        rays(base, "front", FY, (0, 0), 0.0, AZ, AR, [180 * (i + 1) / n for i in range(n - 1)], width=2.2,
             mats=("deco_gold",), w0=0.1, w1=0.2)
        base.prism_y([(AR * 0.3 * math.cos(math.pi * k / 4), AZ + AR * 0.3 * math.sin(math.pi * k / 4)) for k in range(5)],
                     0.1, 0.24, "deco_gold", M)
        # arcade of doors under the arch + canopy
        R, at = facade("front", FY, (0, 0))
        base.fbox(at(0, 0.05, G + 1.2), (4.6, 0.1, 2.0), "deco_black", R)
        for su in (-1.5, -0.5, 0.5, 1.5):
            base.fbox(at(su, 0.1, G + 1.05), (0.7, 0.06, 1.6), "deco_bronze", R)
        lit.fbox(at(0, 0.1, G + 2.0), (4.2, 0.03, 0.25), LIT, R)
        base.fbox(at(0, 0.5, G + 2.35), (4.9, 1.0, 0.12), "deco_black", R)
        base.fbox(at(0, 1.0, G + 2.35), (4.94, 0.06, 0.22), "deco_gold", R)
        # flanking pylons with fluting + amber lantern tops
        for sx in (-1, 1):
            px = sx * 2.75
            base.bounds(px - 0.5, px + 0.5, HY1 - 0.2, FY + 0.45, G, 9.3, "deco_sand")
            for du in (-0.25, 0.0, 0.25):
                base.bounds(px + du - 0.06, px + du + 0.06, FY + 0.45, FY + 0.52, G + 0.5, 8.7, "deco_cream")
            base.bounds(px - 0.55, px + 0.55, HY1 - 0.25, FY + 0.5, 9.3, 9.45, "deco_gold")
            lit.bounds(px - 0.32, px + 0.32, HY1 - 0.05, FY + 0.3, 9.45, 10.05, LIT)
            base.bounds(px - 0.45, px + 0.45, HY1 - 0.15, FY + 0.4, 10.05, 10.2, "deco_gold")
            base.cone((px, (HY1 + FY + 0.45) / 2 - 0.1, 10.2), 0.4, 0.7, "deco_gold", sides=4, rot=45)
        # side walls: tall arched-feel windows
        for side in ("left", "right"):
            field(base, lit, side, HX, (0, HC[1]), 2.0, G + 1.0, HT - 0.4, 3, 2, seed=60, lit_frac=0.6)
        # beacon tower behind the hall
        TX, TY0, TY1, TT = 1.2, -3.3, -1.0, 13.6
        TC = (0, (TY0 + TY1) / 2)
        base.bounds(-TX, TX, TY0, TY1, G, TT, "deco_cream")
        for k, (side, dist, uw, nb) in enumerate((("front", 1.15, 1.8, 3), ("left", TX, 1.6, 2), ("right", TX, 1.6, 2),
                                                  ("back", 1.15, 1.8, 3))):
            field(base, lit, side, dist, TC, uw, 7.4 if side == "front" else 2.0, TT - 0.6, nb, 5 if side != "front" else 4,
                  seed=61 + k, lit_frac=0.4 if side == "back" else 0.55)
        chevrons(base, "front", 1.15, TC, 2.3, TT - 0.3, 4)
        cornice(base, -TX, TX, TY0, TY1, TT, mat="deco_teal", line="deco_gold")
        ZC = TT + 0.16
        base.bounds(-0.85, 0.85, TC[1] - 0.85, TC[1] + 0.85, ZC, ZC + 0.7, "deco_sand")
        for side in ("front", "back", "left", "right"):
            rays(base, side, 0.85, TC, 0.0, ZC + 0.05, 1.2, [45, 90, 135], width=13.0, lengths=(0.85, 1.1, 0.85))
        base.bounds(-0.55, 0.55, TC[1] - 0.55, TC[1] + 0.55, ZC + 0.7, ZC + 1.25, "deco_gold")
        lit.cyl((0, TC[1], ZC + 1.25), 0.42, 0.6, LIT, sides=8)
        base.cyl((0, TC[1], ZC + 1.85), 0.5, 0.1, "deco_gold", sides=8)
        needle(base, 0, TC[1], ZC + 1.95, 1.7, r=0.16, base_mat="deco_teal")
        # stage 2: planters, benches
        for sx in (-1, 1):
            planter(ex, sx * 1.6, 2.85, w=0.9, d=0.5, ph=0.8)
        ex.bounds(-0.6, 0.6, 3.05, 3.35, G + 0.25, G + 0.33, "deco_brass")
        for sx in (-0.5, 0.5):
            ex.bounds(sx - 0.06, sx + 0.06, 3.12, 3.28, G, G + 0.25, "deco_black")
        figure(res, (-0.7, 2.25, G), shirt="deco_red", hat="deco_black")

    # ============================================================== Celestial: Crown Tower
    def b_crown_tower(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="deco_paving")
        # podium
        PX, PY0, PY1, PT = 3.25, -3.0, 1.75, 3.4
        PC = (0, (PY0 + PY1) / 2)
        PD = (PY1 - PY0) / 2
        base.bounds(-PX - 0.06, PX + 0.06, PY0 - 0.06, PY1 + 0.06, G, G + 0.45, "deco_black")
        base.bounds(-PX, PX, PY0, PY1, G + 0.45, PT, "deco_cream")
        cornice(base, -PX, PX, PY0, PY1, PT)
        R, at = facade("front", PD, PC)
        base.fbox(at(0, 0.06, G + 1.7), (2.0, 0.12, 2.9), "deco_black", R)
        base.fbox(at(0, 0.13, G + 0.95), (1.1, 0.06, 1.5), "deco_teal", R)
        lit.fbox(at(0, 0.15, G + 1.95), (1.1, 0.03, 0.34), LIT, R)
        base.fbox(at(0, 0.45, G + 2.3), (2.2, 0.9, 0.12), "deco_black", R)
        base.fbox(at(0, 0.9, G + 2.3), (2.24, 0.06, 0.18), "deco_gold", R)
        sunburst(base, "front", PD, PC, 0.0, G + 2.4, 0.82, n=7, w0=0.12, w1=0.2)
        for su, on in ((-2.05, True), (2.05, False)):
            deco_window(base, lit, "front", PD, su, G + 1.75, 1.45, 1.6, C=PC, n=3, lit_on=on)
        for k, side in enumerate(("left", "right")):
            field(base, lit, side, PX, (0, PC[1]), 3.8, G + 0.9, PT - 0.4, 5, 2, seed=70 + k)
        for sx in (-1, 1):
            for y in (PY0 + 0.3, PY1 - 0.3):
                pylon(base, sx * (PX - 0.3), y, PT + 0.16)

        def shaft(x, y0, y1, z0, z1, floors, nbf, nbs, seed, chev=True, top="deco_teal", line="deco_gold"):
            C, hw, hd = tier(base, lit, -x, x, y0, y1, z0, z1,
                             {"front": (nbf, floors, z0 + 0.3, z1 - 0.65, 2 * x - 0.5),
                              "left": (nbs, floors, z0 + 0.3, z1 - 0.65, (y1 - y0) - 0.5),
                              "right": (nbs, floors, z0 + 0.3, z1 - 0.65, (y1 - y0) - 0.5),
                              "back": (nbs, floors, z0 + 0.3, z1 - 0.65, 2 * x - 0.5, 0.35)}, seed=seed)
            if chev:
                chevrons(base, "front", hd, C, 2 * x - 0.2, z1 - 0.3, max(3, int(2 * x / 0.6)))
            cornice(base, -x, x, y0, y1, z1, mat=top, line=line)
            return C
        C1 = shaft(2.45, -2.55, 1.15, PT + 0.16, 11.2, 6, 5, 4, 71)
        for sx in (-1, 1):
            for y in (-2.55 + 0.3, 1.15 - 0.3):
                pylon(base, sx * (2.45 - 0.3), y, 11.36, s=1.1)
        C2 = shaft(1.85, -2.2, 0.8, 11.36, 15.7, 4, 4, 3, 72)
        for sx in (-1, 1):
            for y in (-2.2 + 0.28, 0.8 - 0.28):
                pylon(base, sx * (1.85 - 0.28), y, 15.86, s=0.95)
        C3 = shaft(1.32, -1.85, 0.45, 15.86, 18.6, 3, 3, 2, 73, chev=False, top="deco_gold", line="deco_teal")
        # the crown: lower radiant tier on four faces, stepped blocks, upper radiant tier, star spire
        CY = C3[1]
        Z = 18.76
        base.bounds(-1.05, 1.05, CY - 1.0, CY + 1.0, Z, Z + 0.95, "deco_sand")
        for side in ("front", "back", "left", "right"):
            dist = 1.0 if side in ("front", "back") else 1.05
            rays(base, side, dist, (0, CY), 0.0, Z + 0.05, 2.9, [22, 40, 58, 76, 90, 104, 122, 140, 158], width=8.5,
                 lengths=(0.62, 0.78, 0.92, 1.02, 1.12, 1.02, 0.92, 0.78, 0.62))
        base.bounds(-1.12, 1.12, CY - 1.07, CY + 1.07, Z + 0.95, Z + 1.1, "deco_teal")
        base.bounds(-0.78, 0.78, CY - 0.74, CY + 0.74, Z + 1.1, Z + 2.0, "deco_cream")
        lit.bounds(-0.5, 0.5, CY + 0.74, CY + 0.77, Z + 1.25, Z + 1.85, LIT)
        base.bounds(-0.84, 0.84, CY - 0.8, CY + 0.8, Z + 2.0, Z + 2.12, "deco_gold")
        for side in ("front", "back", "left", "right"):
            rays(base, side, 0.74, (0, CY), 0.0, Z + 1.12, 2.15, [35, 62, 90, 118, 145], width=11.0,
                 lengths=(0.75, 0.95, 1.1, 0.95, 0.75), mats=("deco_brass", "deco_gold"))
        base.bounds(-0.52, 0.52, CY - 0.5, CY + 0.5, Z + 2.12, Z + 2.8, "deco_sand")
        base.bounds(-0.58, 0.58, CY - 0.56, CY + 0.56, Z + 2.8, Z + 2.92, "deco_teal")
        base.bounds(-0.32, 0.32, CY - 0.3, CY + 0.3, Z + 2.92, Z + 3.35, "deco_gold")
        base.cyl((0, CY, Z + 3.35), 0.24, 1.6, "deco_gold", sides=8, r2=0.1)
        star3d(base, (0, CY, Z + 5.3), 1.2, t=0.24, mat="deco_gold", inner=0.47)
        base.ico((0, CY, Z + 4.95), 0.2, "deco_gold", sub=1)
        # stage 2: planters, lamps, bench
        for sx in (-1, 1):
            planter(ex, sx * 2.85, 2.65, w=0.75, d=0.75, ph=1.0)
            deco_lamp(ex, lit, sx * 1.7, 3.05, G, h=1.8)
        ex.bounds(-0.7, 0.7, 3.05, 3.38, G + 0.25, G + 0.33, "deco_brass")
        for sx in (-0.6, 0.6):
            ex.bounds(sx - 0.06, sx + 0.06, 3.12, 3.3, G, G + 0.25, "deco_black")
        figure(res, (0.95, 2.45, G), shirt="deco_teal", hat="deco_black")

    BUILD_FN = {
        "ad_corner_diner": b_corner_diner, "ad_brass_flats": b_brass_flats, "ad_cinema_palace": b_cinema_palace,
        "ad_zigzag_apartments": b_zigzag_apartments, "ad_sunburst_bank": b_sunburst_bank,
        "ad_stepped_tower": b_stepped_tower, "ad_grand_hotel": b_grand_hotel, "ad_sunray_spire": b_sunray_spire,
        "ad_golden_terminal": b_golden_terminal, "ad_crown_tower": b_crown_tower,
    }

BUILDINGS = ALL_BUILDINGS
IDS = [b[0] for b in BUILDINGS]

if IN_BLENDER:
    # -------------------------------------------------------------- build / stats
    def build():
        return K.build_buildings("hac_artdeco", BUILDINGS, BUILD_FN, palette_path=K.PALETTE_PATH)

    def stats(info):
        st, ok = K.building_stats(info, BUILDINGS, tag=THEME, verbose=False)
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            print("[artdeco] %-22s %-9s tris %4d/%4d height %5.2f band %.1f-%.1f foot %s %s%s" % (
                bid, rar, st[bid]["tris"], st[bid]["budget"], h, lo, hi, st[bid]["footprint"],
                "OK" if st[bid]["ok"] else "OVER", "" if lo <= h <= hi else " OUT OF BAND"))
        return st, ok and all(st[b]["inBand"] for b in st)

    # -------------------------------------------------------------- scale reference: sb_foursquare (OBJ, read-only)
    def import_reference(bid="sb_foursquare", folder=SUBURBAN_RARE_OBJ):
        """imports the suburban OBJ (Roblox axes back to Blender), maps its materials onto our palette materials
        (suburban columns 0..38 are identical), and tags the parts like K.build_buildings so K.place_copy works"""
        if bid in bpy.data.collections:
            return
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=os.path.join(folder, bid + ".obj"), forward_axis="NEGATIVE_Z", up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new(bid)
        for ob in new:
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
            for slot in ob.material_slots:
                nm = slot.material.name.split(".")[0] if slot.material else None
                if nm in bpy.data.materials and nm in K.PIDX:
                    slot.material = bpy.data.materials[nm]
            grp = "Base"
            for g in ("stage1_lights", "stage2_extras", "stage3_resident"):
                if ob.name.endswith(g):
                    grp = g
            ob.data.transform(ob.matrix_basis)
            ob.matrix_basis = Matrix.Identity(4)
            ob["hac_group"] = grp
            ob["hac_rest_loc"] = [0.0, 0.0, 0.0]
        return coll

    # -------------------------------------------------------------- renders
    ELEV, RZ = 26.0, 32.0

    def lineup(path, include=None, silhouette=False, res=(5200, 2100), spacing=9.6, extra=()):
        entries = [(b[0], "%s\n%s" % (b[1], b[3])) for b in BUILDINGS] + list(extra)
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
            if not silhouette:
                K.label(sc, text, x, 8.4, ELEV, 0.72, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 11.6, ELEV, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def plot_view(path, res=(1900, 1400)):
        """all ten on a 5 x 2 block of 8-stud cells, seen like the game camera (high 3/4, perspective)"""
        sc = K.new_render_scene("render_plot", res)
        for i, bid in enumerate(IDS):
            cxi, cyi = i % 5, i // 5
            x, y = (2 - cxi) * 8.0, (0.5 - cyi) * 8.0
            K.tile(sc, x, y, 0)
            K.place_copy(sc, bid, x, y, 0)
        K.persp_camera(sc, (0, 0, 5.0), 74.0, 44.0, -24.0, lens=40)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def closeup(bid, path, res=(1100, 1300), elev=24.0, az=-34.0, dist=None, include=None, h=14.0):
        sc = K.new_render_scene("render_close", res)
        K.tile(sc, 0, 0, 0)
        K.place_copy(sc, bid, 0, 0, 0, include)
        K.persp_camera(sc, (0, 0, h * 0.46), dist or (12.0 + h * 1.55), elev, az, lens=50)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

    def closeups(bids, path, res=(900, 1150)):
        import numpy as np
        tiles = []
        for bid in bids:
            h = LAST_STATS.get(bid, {}).get("height", 10.0)
            p = os.path.splitext(path)[0] + "_tmp_%s.png" % bid
            closeup(bid, p, res=res, h=h)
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

    def game_view(bids, path, res=(1600, 1100), dist=46.0, elev=38.0, az=-30.0):
        sc = K.new_render_scene("render_game", res)
        n = len(bids)
        for i, bid in enumerate(bids):
            x = (i - (n - 1) / 2) * -8.0
            K.tile(sc, x, 0, 0)
            K.place_copy(sc, bid, x, 0, 0)
        K.persp_camera(sc, (0, 0, 4.5), dist, elev, az, lens=40)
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

    def renders(tag):
        import_reference()
        ref = [("sb_foursquare", "Craftsman Foursquare\n(suburban Rare, scale)")]
        p = os.path.join(EVID, "art_artdeco_%s.png" % tag)
        lineup(p, extra=ref, res=(5700, 2100))
        K.greyscale_copy(p, os.path.join(EVID, "art_artdeco_%s_grey.png" % tag))
        downscale(p, os.path.join(EVID, "art_artdeco_%s_800.png" % tag), 800)
        lineup(os.path.join(EVID, "art_artdeco_%s_silhouette.png" % tag), silhouette=True)
        lineup(os.path.join(EVID, "art_artdeco_%s_0stars.png" % tag), include={"Base"})
        return p

    def phase1_renders():
        import_reference()
        bid = "ad_stepped_tower"
        closeup(bid, os.path.join(EVID, "art_artdeco_phase1.png"))
        closeup(bid, os.path.join(EVID, "art_artdeco_phase1_back.png"), az=150.0)
        K.render_lineup([("sb_foursquare", "Craftsman Foursquare\nsuburban Rare"), (bid, "Stepped Tower\nLegendary")],
                        os.path.join(EVID, "art_artdeco_phase1_scale.png"), spacing=9.6, rz=32.0, elev=24.0,
                        res=(1500, 1500), ortho=24.0, zc=7.5)
        game_view(["sb_foursquare", bid], os.path.join(EVID, "art_artdeco_phase1_game.png"))

    LAST_STATS = {}

    def main(mode, arg=None):
        sc, info = build()
        st, ok = stats(info)
        LAST_STATS.update(st)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "budget", "height", "footprint", "parts", "ok",
                                                                 "inBand")} for b in st}}
        if mode == "lineup":
            result["renders"] = renders(arg or "lineup")
            return result
        if mode == "close":
            ids = arg.split(",") if arg else IDS
            result["close"] = closeups(ids, os.path.join(EVID, "art_artdeco_close_%s.png" % (arg or "all").replace(",", "_")[:40]))
            return result
        if mode == "phase1":
            phase1_renders()
            return result
        assert ok, "a building is over budget / envelope / band"
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, "art/blender/hac_artdeco_v1.py")
        convert()
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        result["renders"] = renders("lineup_final")
        p = plot_view(os.path.join(EVID, "art_artdeco_plotview.png"))
        downscale(p, os.path.join(EVID, "art_artdeco_plotview_800.png"), 800)
        closeups(IDS[:5], os.path.join(EVID, "art_artdeco_close_a.png"))
        closeups(IDS[5:], os.path.join(EVID, "art_artdeco_close_b.png"))
        game_view(["sb_foursquare", "ad_crown_tower", "ad_golden_terminal"],
                  os.path.join(EVID, "art_artdeco_game_scale.png"), res=(1800, 1150), dist=54.0)
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
SIG_NOTE = ("artdeco_mythic / artdeco_celestial are the parametric themed signatures of worker 21 (FREEBUILD_PASS "
            "section 1): NO Anim parts on purpose; the focal point is the bounding-box top (spire / star).")


def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked) then the artdeco manifest +
    studio/ArtdecoManifest.luau"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note=THEME)
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = THEME
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/artdeco_v1/rbxmesh/*.mesh + art/export/artdeco_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/artdeco_v1/ (one flat folder; tools/install_content.py does this)")
    m["order"] = [b[0] for b in ALL_BUILDINGS if b[0] in m["buildings"]]
    m["heightBands"] = BANDS
    for bid, b in m["buildings"].items():
        b["subset"] = THEME
        assert not any(o["group"] == "Anim" for o in b["objects"].values()), bid
        if b.get("signature"):
            b["signatureNote"] = SIG_NOTE
    text = json.dumps(m, indent=1)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_artdeco_v1.py (mode all) from art/export/artdeco_v1/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh listed in the manifest (kit check) + artdeco extras: all ten ids, envelope, bands,
    four standard parts, palette file, Luau in sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and m["theme"] == THEME, "manifest format"
    spec = {b[0]: b for b in ALL_BUILDINGS}
    assert set(m["buildings"]) == set(spec), ("manifest ids", set(m["buildings"]) ^ set(spec))
    for bid in [b[0] for b in ALL_BUILDINGS]:
        b = m["buildings"][bid]
        _, name, fam, rar, sig, hmax = spec[bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig, bid
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        blo, bhi = BANDS[rar]
        assert blo - 1e-3 <= hi[1] <= bhi + 1e-3, (bid, "height band", hi[1], BANDS[rar])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        groups = sorted(o["group"] for o in b["objects"].values())
        assert groups == sorted(["Base", "stage1_lights", "stage2_extras", "stage3_resident"]), (bid, groups)
        print("  %-22s %-9s height %5.2f / %4.1f  band %s" % (bid, rar, hi[1], hmax, BANDS[rar]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/ArtdecoManifest.luau out of sync with manifest.json"
    print("[artdeco] check OK: %d meshes, %d buildings, manifest + Luau in sync" % (n, len(m["buildings"])))
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        MODE = _argv[0] if _argv else "all"
        RESULT = main(MODE, _argv[1] if len(_argv) > 1 else None)
        print("[artdeco] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
