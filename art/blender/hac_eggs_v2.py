"""Hatch a City - egg art v2 generator (Blender 5.2, deterministic, no randomness).

Builds the six egg types out of 0.2-stud voxels, greedy-meshes the exposed faces (hidden faces culled, coplanar
same-colour faces merged), UV-maps every face onto ONE shared palette texture (one colour per vertical column, so the
texture is V-invariant), and writes:

  hac_eggs_v2.blend                         scene `hac_eggs` (export objects, one collection per egg, identity transforms)
                                            + render scenes built from linked duplicates
  art/export/eggs_v2/hac_egg_palette_eggs11.png  256 x 256, 32 columns x 8 px, two bands (band 0 = rows 64-191, the
                                            original colours at v = 0.5; band 1 = rows 0-63 + 192-255, Suburban-pass
                                            colours at v = 0.125); unused cells grey
  Suburban pass (worker 10): eleven eggs; background run:
    blender --background art/blender/hac_eggs_v2.blend --factory-startup --python art/blender/hac_eggs_v2.py -- eggs11
    (build + export + evidence/2026-11-12/suburban/vfx_eggs_*.png), then python tools/vox_to_rbxmesh.py
  art/export/eggs_v2/obj/<egg>.obj/.mtl     Blender OBJ exporter, forward -Z / up Y: Blender (x,y,z) -> Roblox (x,z,-y)
  art/export/eggs_v2/eggs_v2_build.json     palette + per object role / pivot / emissive (read by tools/vox_to_rbxmesh.py)
  evidence/2026-11-12/eggs/*.png            lineup / stage / shell-piece renders (+ greyscale lineup copies)

Conventions: 1 Blender unit = 1 stud, origin = egg bottom centre, egg front = Blender +Y (= Roblox -Z, LookVector).
Voxel cell (i, j, k) spans x [(i-.5)V, (i+.5)V], y [(j-.5)V, (j+.5)V], z [kV, (k+1)V] with V = 0.2.

Run through the Blender bridge (or `blender -b --python hac_eggs_v2.py`):
    exec(open(p).read(), {'__name__': '__main__', '__file__': p, 'HAC_MODE': 'all'})
HAC_MODE: 'lineup' (Snug + lineup render only), 'build', 'export', 'render', 'all' (build + export + render, default).
"""
import bpy, math, os, json, struct, zlib

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = r"D:\Vault\Roblox\Hatch a City Dev\art\blender"
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
EXPORT = os.path.join(PROJ, "art", "export", "eggs_v2")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "eggs")
BLEND = os.path.join(HERE, "hac_eggs_v2.blend")
MODE = globals().get("HAC_MODE", "all")
import sys as _sys
if "--" in _sys.argv and len(_sys.argv) > _sys.argv.index("--") + 1:
    MODE = _sys.argv[_sys.argv.index("--") + 1]   # background: blender -b hac_eggs_v2.blend --python hac_eggs_v2.py -- eggs11
TAG = globals().get("HAC_TAG", "v1")

V = 0.2
NI, NK = 6, 16                  # body cells i, j in [-6, 6] (13 wide = 2.6 studs), k in [0, 15] (3.2 tall)
A, H, ZC, P = 1.3, 3.2, 1.2, 2.8
Q_LO, Q_HI = 3.6, 1.7          # bottom fuller (stands well), top more pointed (reads as an egg)   # half width, height, widest z, radial / vertical superellipse powers
SEAM_K = (9, 10, 9, 8)          # seam zigzag rows per 30 degree sector (centres 1.9 / 2.1 / 1.9 / 1.7 -> mean 1.9)
SEAM_Y = 1.9
LEAN_DEG = 5.0
HOLE_R2 = 6.5        # Peek hole: cells within ~2.5 voxels of the front-top point, 2 voxels deep
CARVE_DEEP = False   # Ready crack channels: 1 voxel deep (2 deep costs ~+120 tris)

EGGS = ["sprout", "cozy", "market", "starter_sprout", "starter_cozy", "starter_market", "wildwest", "modern",
        "suburban", "storybook", "seaside"]
FAMILY = {"sprout": "sprout", "cozy": "cozy", "market": "market",
          "starter_sprout": "sprout", "starter_cozy": "cozy", "starter_market": "market",
          "wildwest": "wildwest", "modern": "modern",
          "suburban": "suburban", "storybook": "storybook", "seaside": "seaside"}
STAGES = ["Snug", "Crack", "Peek", "Ready"]

# ------------------------------------------------------------------ palette (sRGB hex); one texture column each
PALETTE = [
    ("crack_dark", "4A2C2A", False),   # crack lines, egg interior
    ("crack_glow", "FFA62B", True),    # CrackGlow seam (Neon)
    ("ring_glow", "FFD84D", True),     # starter ring (Neon)
    ("sp_green", "4FC25A", False),
    ("sp_light", "DDF88A", False),
    ("sp_dark", "1F8A55", False),
    ("sp_leaf", "9BEA4E", False),
    ("cz_cream", "FFEBCC", False),
    ("cz_brick", "E0553F", False),
    ("cz_brick_dark", "A93836", False),
    ("cz_window", "FFD04D", False),
    ("cz_wood", "7A4A30", False),
    ("mk_coral", "FF6B5E", False),
    ("mk_white", "FFF9F0", False),
    ("mk_sunny", "FFC83A", False),
    ("mk_teal", "26B6AE", False),
    ("st_mint", "8EE07C", False),
    ("st_cream", "FFF5D8", False),
    # themed eggs (Fable, themes pass)
    ("ww_sand", "EFCB8E", False),
    ("ww_adobe", "D9814F", False),
    ("ww_timber", "6B4226", False),
    ("ww_lantern", "FFC94A", False),
    ("md_white", "F4F7F8", False),
    ("md_teal", "2FB3C0", False),
    ("md_glass", "A9EAF5", False),
    ("md_coral", "FF7A6B", False),
    ("md_slate", "3A4A5A", False),
]
# Suburban pass (worker 10): the three new shop eggs. The first 32 colours keep their columns AND their UVs (band 0,
# v = 0.5: rows 64..191 of the texture), so the eight existing eggs export byte-identical meshes; the new colours live
# in band 1 (rows 0..63 and, mirrored, 192..255: v = 0.125 lands in band 1 whether or not a tool flips v).
# The palette CONTENT changed, so the file has a NEW name (Studio caches textures by path: docs/THEMES_PASS_RESULTS.md).
PALETTE2 = [
    ("sb_cream", "F3DEB4", False),      # Classic Suburban: cream siding (warm, so the white trim reads against it)
    ("sb_slate", "5E80AE", False),      # slate-blue roof
    ("sb_slate_dark", "3F5C82", False),  # roof ridge / door
    ("sb_trim", "FCFCF7", False),       # white trim
    ("sb_porch", "FFD25A", False),      # porch-light windows
    ("sb_stone", "A39C90", False),      # fieldstone footing
    ("sb_stone_dark", "7C766C", False),
    ("sb_brick", "C4643F", False),      # chimney
    ("sbk_plaster", "F3DDB4", False),   # Storybook: warm plaster
    ("sbk_timber", "4C3123", False),    # dark timber
    ("sbk_purple", "7D5BAA", False),    # steep roof courses
    ("sbk_blue", "4C70BA", False),
    ("ss_white", "F7FBFC", False),      # Seaside: white stripes
    ("ss_aqua", "4CCFC6", False),       # aqua stripes
    ("ss_coral", "FF7B66", False),      # float ring
    ("ss_red", "E2493E", False),        # lighthouse cap
    ("ss_navy", "2D4C6E", False),       # footing / lantern posts
]
COLS, TEX = 32, 256
COLW = TEX // COLS
PALETTE_FILE = "hac_egg_palette_eggs11.png"
PIDX = {n: i for i, (n, _, _) in enumerate(PALETTE)}
BAND = {n: 0 for n in PIDX}
for _i, (_n, _, _) in enumerate(PALETTE2):
    PIDX[_n] = _i
    BAND[_n] = 1
ALL_COLOURS = PALETTE + PALETTE2
HEX = {n: h for n, h, _ in ALL_COLOURS}
EMISSIVE = {n for n, _, e in ALL_COLOURS if e}


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def uv_of(name):
    return ((PIDX[name] + 0.5) / COLS, 0.5 if BAND[name] == 0 else 0.125)


def write_png(path, w, h, pix):
    """pix(x, y) -> (r, g, b); y = 0 is the top row. 8-bit RGB, stdlib only."""
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw.extend(pix(x, y))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(data)


def palette_png(path):
    def pix(x, y):
        c = x // COLW
        band1 = y < TEX // 4 or y >= TEX * 3 // 4
        pal = PALETTE2 if band1 else PALETTE
        return hex_rgb(pal[c][1]) if c < len(pal) else (128, 128, 128)
    write_png(path, TEX, TEX, pix)


# ------------------------------------------------------------------ shape helpers
def theta_of(i, j):
    """azimuth in degrees, 0 = front (+Y), +90 = +X"""
    if i == 0 and j == 0:
        return 0.0
    return math.degrees(math.atan2(i, j))


def rmax(z):
    q = Q_LO if z < ZC else Q_HI
    t = (ZC - z) / ZC if z < ZC else (z - ZC) / (H - ZC)
    if t >= 1.0:
        return 0.0
    return A * (1.0 - t ** q) ** (1.0 / q)


def rad(x, y):
    return (abs(x) ** P + abs(y) ** P) ** (1.0 / P)


def bump(frac):
    """semicircle bump 0..1..0 over frac 0..1"""
    d = 2.0 * frac - 1.0
    return math.sqrt(max(0.0, 1.0 - d * d))


def tri01(p):
    """triangle wave: 1 at p = 0, 0 at p = 0.5, period 1"""
    return abs((p % 1.0) * 2.0 - 1.0)


def qi(i):
    """macro column centre: columns pair up as (-6,-5) (-4,-3) (-2,-1) (0) (1,2) (3,4) (5,6) -> 0.4-stud steps, symmetric"""
    if i == 0:
        return 0.0
    s = 1 if i > 0 else -1
    return s * (2 * math.ceil(abs(i) / 2) - 0.5)


def qz(k):
    """macro terrace centre height: layers pair up (0,1) (2,3) ... -> 0.4-stud terraces"""
    return (2 * (k // 2) + 1) * V


def macro(i, j, k):
    """(theta, z) sampled on the 0.4 macro lattice, so outline steps and pattern edges coincide (cheap greedy merge)"""
    return theta_of(qi(i), qi(j)), qz(k)


def base_shape(extra=None):
    cells = set()
    for k in range(NK):
        for i in range(-NI - 2, NI + 3):
            for j in range(-NI - 2, NI + 3):
                th, z = macro(i, j, k)
                r = rmax(z)
                if extra:
                    r += extra(th, z)
                if r > 0 and rad(qi(i) * V, qi(j) * V) <= r + 1e-6:
                    cells.add((i, j, k))
    return cells


N6 = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def add3(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def surface(cells):
    return {c for c in cells if any(add3(c, d) not in cells for d in N6)}


def seam_k(theta):
    return SEAM_K[int(math.floor((theta + 180.0) / 30.0)) % 4]


def front_j(cells, i, k):
    js = [c[1] for c in cells if c[0] == i and c[2] == k]
    return max(js) if js else None


def inward(c):
    i, j, k = c
    if abs(i) >= abs(j):
        return (i - (1 if i > 0 else -1 if i < 0 else 0), j, k)
    return (i, j - (1 if j > 0 else -1), k)


# ------------------------------------------------------------------ per-egg design
def paint_sprout(i, j, k, th, z):
    if z <= 0.6:
        return "sp_dark"
    # chevron stair band: 2 terraces thick, stepping 0 / 1 / 2 / 1 / 0 terraces per 90 degrees
    lvl = 1.0 + 0.4 * round(2.0 * tri01(th / 90.0))
    if lvl - 0.01 <= z <= lvl + 0.41:
        return "sp_light"
    return "sp_green"


def paint_starter_sprout(i, j, k, th, z):
    if 1.75 <= z <= 2.25:
        return "st_cream"
    return "st_mint"


def cozy_roof(th, z, rows):
    """rows: list of (base_z, colour, phase); highest row whose scalloped edge is below z wins"""
    col = None
    for base_z, colour, phase, period, depth in rows:
        frac = (th / period + phase) % 1.0
        if z >= base_z - depth * bump(frac):
            col = colour
    return col


COZY_ROWS = [(2.3, "cz_brick", 0.0, 45.0, 0.6), (2.9, "cz_brick_dark", 0.5, 45.0, 0.45)]
SCOZY_ROWS = [(2.3, "cz_brick", 0.0, 60.0, 0.6)]


def paint_cozy(i, j, k, th, z):
    return cozy_roof(th, z, COZY_ROWS) or ("cz_brick" if z <= 0.4 else "cz_cream")   # brick footing grounds the egg


def paint_starter_cozy(i, j, k, th, z):
    return cozy_roof(th, z, SCOZY_ROWS) or ("cz_brick" if z <= 0.4 else "cz_cream")


def awning_edge(th, n, base_z, depth):
    w = 360.0 / n
    s = int(math.floor((th + 180.0) / w))
    frac = ((th + 180.0) / w) % 1.0
    return s, base_z - depth * bump(frac)


def paint_market(i, j, k, th, z):
    s, edge = awning_edge(th, 12, 1.9, 0.6)
    if z >= 2.95:
        return "mk_coral"
    if z >= edge:
        return "mk_coral" if s % 2 == 0 else "mk_white"
    return "mk_coral" if z <= 0.4 else "mk_sunny"


def extra_market(th, z):
    _, edge = awning_edge(th, 12, 1.9, 0.6)
    return 0.2 if edge <= z <= edge + 0.42 else 0.0


def paint_starter_market(i, j, k, th, z):
    """sunny egg with one big band of wide vertical coral / sunny stripes (12 sectors)"""
    s = int(math.floor((th + 180.0) / 30.0))
    if 1.75 <= z <= 2.65 and s % 2 == 0:
        return "mk_coral"
    return "mk_sunny"


def extra_starter_market(th, z):
    _, edge = awning_edge(th, 8, 2.3, 0.6)
    return 0.0


def paint_wildwest(i, j, k, th, z):
    """sandstone base, adobe upper with a stepped parapet edge, one heavy timber band with lantern-yellow viga ends"""
    if z <= 0.4:
        return "ww_timber"
    if 1.6 <= z <= 2.0:
        s = int(math.floor((th + 180.0) / 30.0))
        return "ww_lantern" if s % 3 == 0 else "ww_timber"
    edge = 2.4 + 0.4 * round(tri01(th / 60.0))          # stepped parapet line
    if z >= edge:
        return "ww_adobe"
    return "ww_sand"


def paint_modern(i, j, k, th, z):
    """clean white shell, coral footing, a teal window band with glass panes, slate flat cap"""
    if z <= 0.4:
        return "md_coral"
    if z >= 2.8:
        return "md_slate"
    if 1.2 <= z <= 2.0:
        s = int(math.floor((th + 180.0) / 22.5))
        return "md_glass" if s % 2 == 0 else "md_teal"
    return "md_white"


# ---- Suburban pass (worker 10): the three new shop eggs -------------------------------------------------------------
def suburban_eave(th):
    """gable eave line: high at the front / back gable ends (a cream triangle shows), low on the sides; 0.4 steps"""
    return 1.8 + 0.4 * round(2.0 * abs(math.cos(math.radians(th))))


def paint_suburban(i, j, k, th, z):
    """Classic Suburban, the first egg: stone footing, cream siding, a porch-light window band, white trim under a
    slate-blue gabled roof cap (the friendliest silhouette: a little house)"""
    s = int(math.floor((th + 180.0) / 30.0))
    if z <= 0.4:
        return "sb_stone" if s % 2 == 0 else "sb_stone_dark"
    eave = suburban_eave(th)
    if z >= eave:
        return "sb_slate_dark" if z >= 3.0 else "sb_slate"
    if z >= eave - 0.21:
        return "sb_trim"
    if 1.0 <= z <= 1.4:
        return "sb_porch" if s % 2 == 0 else "sb_cream"
    return "sb_cream"


def paint_storybook(i, j, k, th, z):
    """Storybook Village: warm plaster between dark timber posts and beams, a steep purple / blue roof in courses"""
    if z <= 0.4:
        return "sbk_timber"
    if z >= 2.0:
        return "sbk_purple" if (k // 2) % 2 == 0 else "sbk_blue"
    if 1.7 <= z <= 1.9:
        return "sbk_timber"                            # one eave beam under the roof (a mid beam read too dark)
    s = int(math.floor((th + 180.0) / 22.5))
    if s % 4 == 2:                                     # posts on the four corners (a front post covered the flat face)
        return "sbk_timber"
    return "sbk_plaster"


def paint_seaside(i, j, k, th, z):
    """Seaside Boardwalk: white and aqua stripes, a coral float ring with white segments, navy footing"""
    if z <= 0.4:
        return "ss_navy"
    if 1.6 <= z <= 2.0:
        s = int(math.floor((th + 180.0) / 45.0))
        return "ss_coral" if s % 2 == 0 else "ss_white"
    if z >= 2.8:
        return "ss_white"
    return "ss_aqua" if (k // 2) % 2 == 1 else "ss_white"


def extra_seaside(th, z):
    return 0.2 if 1.6 <= z <= 2.0 else 0.0     # the float ring stands out from the shell


def feat_suburban(grid, cells):
    # chimney nub on the right slope (brick, stone cap)
    put(grid, [(i, j, k) for i in (3, 4) for j in (-1, 0) for k in range(12, 16)], "sb_brick")
    put(grid, [(i, j, 16) for i in (3, 4) for j in (-1, 0)], "sb_stone_dark")
    # front door under the window band (slate, with a porch-light dot above it)
    for i in (-1, 0, 1):
        for k in (2, 3, 4):
            jf = front_j(cells, i, k)
            if jf is not None:
                grid[(i, jf, k)] = "sb_slate_dark"
    jf = front_j(cells, 0, 5)
    if jf is not None:
        grid[(0, jf + 1, 5)] = "sb_porch"


def feat_storybook(grid):
    # steep spire finial: the roof keeps climbing to a point
    put(grid, [(0, 0, 16), (1, 0, 16), (-1, 0, 16), (0, 1, 16), (0, -1, 16)], "sbk_purple")
    put(grid, [(0, 0, 17), (0, 0, 18)], "sbk_blue")
    put(grid, [(0, 0, 19)], "sb_porch")


def feat_seaside(grid):
    # a tiny lighthouse cap: navy posts around a lit lantern, red roof, red tip
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            corner = abs(i) == 1 and abs(j) == 1
            put(grid, [(i, j, 16), (i, j, 17)], "ss_navy" if corner else "sb_porch")
            put(grid, [(i, j, 18)], "ss_red")
    put(grid, [(0, 0, 19)], "ss_red")


def motif_porch_gable():
    m = {}
    for dj in range(0, 4):
        for dk, half in ((0, 2), (1, 1), (2, 0)):
            for di in range(-half, half + 1):
                m[(di, dj, dk)] = "sb_trim" if dk == 0 else ("sb_slate_dark" if dk == 2 else "sb_slate")
    m[(0, 3, -1)] = "sb_porch"          # the porch light under the eave
    return m


def motif_timber_gable():
    m = {}
    for dj in range(0, 4):
        for dk, half in ((0, 2), (1, 2), (2, 1), (3, 0)):
            for di in range(-half, half + 1):
                m[(di, dj, dk)] = "sbk_purple" if dk >= 2 else ("sbk_timber" if (di + dk) % 2 == 0 else "sbk_plaster")
    return m


def motif_float_ring():
    m = {}
    for dj in range(0, 4):
        for di in (-2, -1, 0, 1, 2):
            if abs(di) == 2 or dj in (0, 3):
                m[(di, dj, 0)] = "ss_coral" if (di + dj) % 2 == 0 else "ss_white"
    m[(0, 1, 1)] = "ss_aqua"
    m[(0, 2, 1)] = "ss_aqua"
    return m


def motif_timber_corner():
    m = {}
    for dj in range(0, 4):
        for di in (-1, 0, 1):
            m[(di, dj, 0)] = "ww_sand"
            m[(di, dj, 1)] = "ww_adobe" if dj < 3 else "ww_lantern"
    for dj in range(0, 5):
        m[(0, dj, 2)] = "ww_timber"                     # a heavy beam poking out
    return m


def motif_balcony_corner():
    m = {}
    for dj in range(0, 4):
        for di in (-2, -1, 0, 1, 2):
            m[(di, dj, 0)] = "md_white"
    for di in (-2, 0, 2):
        m[(di, 3, 1)] = "md_slate"                      # railing posts
    for di in (-1, 1):
        m[(di, 3, 1)] = "md_glass"                      # glass rail
    for dj in (0, 1):
        m[(0, dj, 1)] = "md_coral"                      # a little planter
    return m


def put(grid, cells, colour, motif=None, tag=None):
    for c in cells:
        grid[c] = colour
        if motif is not None and tag:
            motif.add(c)


def feat_sprout_cap(grid, small=False):
    """two-leaf sprout on top: dark stem + two stepped leaves (x-z plane, 3 deep in the middle)"""
    stem = [(0, j, k) for j in (0,) for k in (16, 17)]
    put(grid, stem, "sp_dark")
    if small:
        right = [(1, 0, 17), (2, 0, 17), (2, 0, 18), (3, 0, 18)]
        leaf_col = "sp_green"
    else:
        right = [(x, j, 17) for x in (1, 2, 3) for j in (-1, 0, 1)] + [(x, j, 18) for x in (2, 3, 4) for j in (-1, 0, 1)]             + [(x, 0, 19) for x in (4, 5)]
        leaf_col = "sp_leaf"
    left = [(-a, b, c + (0 if small else 0)) for a, b, c in right]
    put(grid, right + left, leaf_col)


def feat_chimney(grid, small=False):
    top = 15 if small else 16
    cells = [(i, j, k) for i in (3, 4) for j in (-1, 0) for k in range(12, top + 1)]
    put(grid, cells, "cz_brick_dark" if not small else "cz_brick")
    put(grid, [(i, j, top + 1) for i in (3, 4) for j in (-1, 0)], "cz_wood" if not small else "cz_brick_dark")


def feat_window(grid, surf_cells):
    for c in surf_cells:
        i, j, k = c
        if j <= 0 or not (-2 <= i <= 2 and 3 <= k <= 7) or abs(theta_of(i, j)) > 50:
            continue
        if abs(i) == 2 or k in (3, 7) or i == 0 or k == 5:
            grid[c] = "cz_wood"
        else:
            grid[c] = "cz_window"


def feat_sign(grid, cells):
    """hanging shop sign on the front under the awning rim: wood strings + teal board with a white dot"""
    for i in range(-2, 3):
        for k in range(2, 5):
            jf = front_j(cells, i, k)
            col = "mk_white" if (i == 0 and k == 3) else "mk_teal"
            grid[(i, jf + 1, k)] = col


def feat_finial(grid, colour):
    put(grid, [(0, 0, 16), (1, 0, 16), (-1, 0, 16), (0, 1, 16), (0, -1, 16), (0, 0, 17)], colour)


# Peek motifs: generic per family, offsets (di, dj, dk) from the hole base cell; +dj = out of the front, +dk = up
def motif_leaf_tuft():
    m = {}
    for dj in (0, 1):
        m[(0, dj, 0)] = "sp_dark"                       # stalk
    for dj in (1, 2):
        for dk in (1, 2, 3):
            m[(0, dj, dk)] = "sp_leaf"                  # centre leaf, 1 wide
    for s in (-1, 1):                                   # side leaves: 2 x 2 x 2 blocks + a tip
        for di in (1, 2):
            for dj in (1, 2):
                for dk in (0, 1):
                    m[(s * di, dj, dk)] = "sp_leaf"
        m[(3 * s, 2, 1)] = "sp_light"
    m[(0, 2, 4)] = "sp_light"
    return m


def motif_roof_corner():
    m = {}
    for dj in range(0, 4):
        for dk, half in ((0, 2), (1, 1), (2, 0)):
            for di in range(-half, half + 1):
                m[(di, dj, dk)] = "cz_window" if dk == 0 else ("cz_cream" if dk == 2 else "cz_brick_dark")   # lit eave + cream ridge: contrasts with the brick shell
    m[(0, 3, 3)] = "cz_brick_dark"   # ridge cap
    return m


def motif_awning_corner():
    m = {}
    for dj in range(0, 4):
        dk = 2 - dj // 2
        for di in range(-2, 3):
            m[(di, dj, dk)] = "mk_teal" if di % 2 == 0 else "mk_white"   # teal/white so it reads against the coral shell
    for di in (-2, 0, 2):
        m[(di, 3, 0)] = "mk_teal"
    return m


MOTIF = {"sprout": motif_leaf_tuft, "cozy": motif_roof_corner, "market": motif_awning_corner,
         "wildwest": motif_timber_corner, "modern": motif_balcony_corner,
         "suburban": motif_porch_gable, "storybook": motif_timber_gable, "seaside": motif_float_ring}

SPECS = {
    "sprout": dict(paint=paint_sprout, extra=None, ring=False),
    "cozy": dict(paint=paint_cozy, extra=None, ring=False),
    "market": dict(paint=paint_market, extra=extra_market, ring=False),
    "starter_sprout": dict(paint=paint_starter_sprout, extra=None, ring=True),
    "starter_cozy": dict(paint=paint_starter_cozy, extra=None, ring=True),
    "starter_market": dict(paint=paint_starter_market, extra=extra_starter_market, ring=True),
    "wildwest": dict(paint=paint_wildwest, extra=None, ring=False),
    "modern": dict(paint=paint_modern, extra=None, ring=False),
    "suburban": dict(paint=paint_suburban, extra=None, ring=False),
    "storybook": dict(paint=paint_storybook, extra=None, ring=False),
    "seaside": dict(paint=paint_seaside, extra=extra_seaside, ring=False),
}


def add_features(egg, grid, shape, surf):
    if egg == "sprout":
        feat_sprout_cap(grid)
    elif egg == "starter_sprout":
        feat_sprout_cap(grid, small=True)
    elif egg == "cozy":
        feat_chimney(grid)
        feat_window(grid, surf)
    elif egg == "starter_cozy":
        feat_chimney(grid, small=True)
    elif egg == "market":
        feat_finial(grid, "mk_teal")
        feat_sign(grid, shape)
    elif egg == "starter_market":
        feat_finial(grid, "mk_coral")
    elif egg == "wildwest":
        feat_finial(grid, "ww_lantern")
        put(grid, [(0, 0, 18), (0, 0, 19)], "ww_timber")
    elif egg == "modern":
        put(grid, [(2, 0, k) for k in (16, 17, 18, 19)], "md_slate")      # antenna
        put(grid, [(2, 0, 20)], "md_coral")
        put(grid, [(i, j, 16) for i in (-3, -2, -1) for j in (-1, 0)], "md_teal")   # roof unit
    elif egg == "suburban":
        feat_suburban(grid, shape)
    elif egg == "storybook":
        feat_storybook(grid)
    elif egg == "seaside":
        feat_seaside(grid)


# ------------------------------------------------------------------ stage construction (pure data)
def crack_path(surf, full):
    """surface cells on the seam zigzag (front half only unless full) + two stepped branches"""
    out = set()
    for c in surf:
        i, j, k = c
        th = theta_of(i, j)
        if k == seam_k(th) and (full or -80.0 <= th <= 70.0):
            out.add(c)
        # up branch from the seam at +20 deg, stepping right; down branch at -40 deg, stepping left
        for dk in (1, 2, 3):
            if k == seam_k(20.0) + dk and abs(th - (20.0 + 9.0 * dk)) <= 5.5:
                out.add(c)
        for dk in (1, 2):
            if k == seam_k(-40.0) - dk and abs(th - (-40.0 - 9.0 * dk)) <= 5.5:
                out.add(c)
    return out


def build_egg(egg):
    spec = SPECS[egg]
    shape = base_shape(spec["extra"])
    surf = surface(shape)
    grid = {}
    for c in shape:
        if c in surf:
            i, j, k = c
            th, z = macro(i, j, k)
            grid[c] = spec["paint"](i, j, k, th, z)
        else:
            grid[c] = "crack_dark"
    add_features(egg, grid, shape, surf)
    snug = dict(grid)

    # Crack: dark flush crack lines on the front half + one chipped voxel on the front-left shoulder
    crack = dict(snug)
    for c in crack_path(surf, full=False):
        crack[c] = "crack_dark"
    chip_row = 11
    cand = [c for c in surf if c[2] == chip_row and abs(theta_of(c[0], c[1]) - (-40.0)) <= 12.0]
    chip = max(cand, key=lambda c: (rad(c[0] * V, c[1] * V), -c[0]))
    del crack[chip]

    # Peek: + a hole near the top front with the family motif poking out
    peek = dict(crack)
    hk = 12
    jf = front_j(shape, 0, hk)
    motif_cells = set()
    for c in list(peek):
        di, dj, dk = c[0], c[1] - jf, c[2] - hk
        if dj >= -1 and di * di + dj * dj + dk * dk <= HOLE_R2:
            del peek[c]
    base = (0, jf - 1, hk)
    for off, col in MOTIF[FAMILY[egg]]().items():
        c = add3(base, off)
        peek[c] = col
        motif_cells.add(c)

    # Ready: full seam + branches carved two deep (glow cells), keep hole + motif; lean is applied at mesh time
    ready = dict(peek)
    glow = set()
    for c in crack_path(surf, full=True):
        if c in motif_cells:
            continue
        for g in ((c, inward(c)) if CARVE_DEEP else (c,)):
            if g in ready and g not in motif_cells:
                del ready[g]
                glow.add(g)
    # put back the chipped voxel? no: it stays chipped (progression)

    # hatch pieces from the Ready shell (no motif, no lean): split along the seam zigzag
    # (the Peek shell, i.e. Ready without the carved glow channels: the cut itself replaces the seam channel,
    #  which keeps ShellTop + ShellBottom inside the 900-tri budget)
    shell = {c: col for c, col in peek.items() if c not in motif_cells}
    top, bottom = {}, {}
    for c, col in shell.items():
        # surface cells follow the zigzag seam; interior cells split on a flat plane (cheap, flat cut faces)
        cut = seam_k(theta_of(c[0], c[1])) if c in surf else SEAM_K[0]
        (top if c[2] > cut else bottom)[c] = col
    # three shards taken out of the top rim just above the seam (each a 2 x 1 x 2 chunk of surface cells)
    shards = []
    for th0 in (50.0, 170.0, 290.0):
        ks = seam_k(th0) + 1
        ring = [c for c in top if c[2] == ks and c in surf and abs(((theta_of(c[0], c[1]) - th0 + 180) % 360) - 180) <= 7.0]
        ring.sort(key=lambda c: (abs(((theta_of(c[0], c[1]) - th0 + 180) % 360) - 180), c))
        pick = set(ring[:2])
        pick |= {(c[0], c[1], c[2] + 1) for c in pick if (c[0], c[1], c[2] + 1) in top}
        shard = {c: top.pop(c) for c in sorted(pick)}
        shards.append(shard)

    out = {"Snug": snug, "Crack": crack, "Peek": peek, "Ready": ready,
           "ShellTop": top, "ShellBottom": bottom, "CrackGlow": {c: "crack_glow" for c in glow}}
    for n, s in enumerate(shards, 1):
        out["Shard%d" % n] = s
    if spec["ring"]:
        rg = {}
        for i in range(-12, 13):
            for j in range(-12, 13):
                r = math.hypot(i * V, j * V)
                if 1.44 <= r <= 1.64:   # thin single-layer halo (Fable review: the first ring hid the lower body)
                    rg[(i, j, 5)] = "ring_glow"
        out["Ring"] = rg
    return out


# ------------------------------------------------------------------ greedy mesher
def corner_pos(axis, t):
    return (t - 0.5) * V if axis < 2 else t * V


def greedy(grid):
    """Exposed faces only, merged into maximal same-colour rectangles per plane. Returns [(4 points, colour)]."""
    quads = []
    for d in range(3):
        u, v = (d + 1) % 3, (d + 2) % 3
        for s in (1, -1):
            layers = {}
            for c, col in grid.items():
                n = list(c)
                n[d] += s
                if tuple(n) in grid:
                    continue
                plane = c[d] + (1 if s > 0 else 0)
                layers.setdefault(plane, {})[(c[u], c[v])] = col
            for plane in sorted(layers):
                mask = layers[plane]
                used = set()
                for key in sorted(mask, key=lambda t: (t[1], t[0])):
                    if key in used:
                        continue
                    col = mask[key]
                    a0, b0 = key
                    a1 = a0
                    while (a1 + 1, b0) in mask and (a1 + 1, b0) not in used and mask[(a1 + 1, b0)] == col:
                        a1 += 1
                    b1 = b0
                    while all((a, b1 + 1) in mask and (a, b1 + 1) not in used and mask[(a, b1 + 1)] == col
                              for a in range(a0, a1 + 1)):
                        b1 += 1
                    for a in range(a0, a1 + 1):
                        for b in range(b0, b1 + 1):
                            used.add((a, b))
                    ab = [(a0, b0), (a1 + 1, b0), (a1 + 1, b1 + 1), (a0, b1 + 1)]
                    if s < 0:
                        ab.reverse()
                    pts = []
                    for a, b in ab:
                        p = [0.0, 0.0, 0.0]
                        p[d] = corner_pos(d, plane)
                        p[u] = corner_pos(u, a)
                        p[v] = corner_pos(v, b)
                        pts.append(tuple(p))
                    quads.append((pts, col))
    return quads


def lean_pts(quads, deg=LEAN_DEG):
    """tip the egg towards +X about its +X foot edge (Blender Y axis), so nothing dips below z = 0"""
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    px = 0.5   # foot half-width (bottom row reaches x = +-0.5)
    out = []
    for pts, col in quads:
        q = []
        for x, y, z in pts:
            dx = x - px
            q.append((px + dx * ca + z * sa, y, -dx * sa + z * ca))
        out.append((q, col))
    return out


def shrink_pts(quads, f=0.94):
    return [([(x * f, y * f, z) for x, y, z in pts], col) for pts, col in quads]


def make_object(name, quads, coll, mats):
    me = bpy.data.meshes.new(name)
    verts, faces = [], []
    for pts, _ in quads:
        b = len(verts)
        verts.extend(pts)
        faces.append((b, b + 1, b + 2, b + 3))
    me.from_pydata(verts, [], faces)
    used = sorted({col for _, col in quads}, key=lambda n: (BAND[n], PIDX[n]))
    slot = {}
    for n in used:
        slot[n] = len(me.materials)
        me.materials.append(mats[n])
    uvl = me.uv_layers.new(name="UVMap")
    for poly, (_, col) in zip(me.polygons, quads):
        poly.material_index = slot[col]
        poly.use_smooth = False
        u, v = uv_of(col)
        for li in poly.loop_indices:
            uvl.data[li].uv = (u, v)
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


# ------------------------------------------------------------------ materials
def srgb_to_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def get_palette_image(path):
    img = bpy.data.images.get(os.path.basename(path))
    if img is None:
        img = bpy.data.images.load(path)
    else:
        img.filepath = path
        img.reload()
    return img


def make_materials(img):
    mats = {}
    for name, hx, emis in ALL_COLOURS:
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.interpolation = "Closest"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 0.65
        if emis:
            if "Emission Color" in bsdf.inputs:
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = 1.0
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        rgb = hex_rgb(hx)
        m.diffuse_color = (srgb_to_lin(rgb[0]), srgb_to_lin(rgb[1]), srgb_to_lin(rgb[2]), 1.0)  # Kd for the OBJ/MTL
        mats[name] = m
    return mats


# ------------------------------------------------------------------ build into scene `hac_eggs`
OBJ_ORDER = ["Snug", "Crack", "Peek", "Ready", "ShellTop", "ShellBottom", "Shard1", "Shard2", "Shard3", "CrackGlow", "Ring"]


def mesh_for(role, grid):
    q = greedy(grid)
    if role == "Ready":
        q = lean_pts(q)
    elif role == "CrackGlow":
        q = lean_pts(shrink_pts(q))
    return q


def clear_scene_objects(scene):
    for ob in list(scene.collection.all_objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for c in list(scene.collection.children_recursive):
        bpy.data.collections.remove(c)


def purge_orphans():
    for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)


def get_scene(name):
    sc = bpy.data.scenes.get(name) or bpy.data.scenes.new(name)
    return sc


def build(roles=None):
    os.makedirs(EXPORT, exist_ok=True)
    pal_path = os.path.join(EXPORT, PALETTE_FILE)
    palette_png(pal_path)
    mats = make_materials(get_palette_image(pal_path))
    sc = get_scene("hac_eggs")
    clear_scene_objects(sc)
    purge_orphans()
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    info = {}
    for egg in EGGS:
        coll = bpy.data.collections.new("egg_" + egg)
        sc.collection.children.link(coll)
        data = build_egg(egg)
        info[egg] = {}
        for role in OBJ_ORDER:
            if role not in data or (roles and role not in roles):
                continue
            q = mesh_for(role, data[role])
            ob = make_object("%s_%s" % (egg, role), q, coll, mats)
            info[egg][role] = {"object": ob.name, "quads": len(q), "tris": 2 * len(q)}
    return sc, info


# ------------------------------------------------------------------ export (OBJ per egg + build json)
def roblox_pivot(role, ob):
    if role == "ShellTop":
        return [0.0, SEAM_Y, 0.0]
    if role.startswith("Shard"):
        vs = [v.co for v in ob.data.vertices]
        cx = sum(v.x for v in vs) / len(vs)
        cy = sum(v.y for v in vs) / len(vs)
        cz = sum(v.z for v in vs) / len(vs)
        return [round(cx, 4), round(cz, 4), round(-cy, 4)]   # Blender (x,y,z) -> Roblox (x,z,-y)
    return [0.0, 0.0, 0.0]


def export(sc):
    objdir = os.path.join(EXPORT, "obj")
    os.makedirs(objdir, exist_ok=True)
    win = bpy.context.window
    prev = win.scene if win else None
    if win:
        win.scene = sc
    vl = sc.view_layers[0]
    build_info = {
        "format": "hac-eggs-v2-build/1", "generator": "art/blender/hac_eggs_v2.py",
        "blender": bpy.app.version_string, "voxel": V, "seam_y": SEAM_Y, "lean_deg": LEAN_DEG,
        "palette": {"file": PALETTE_FILE, "size": [TEX, TEX], "columns": COLS, "column_px": COLW, "bands": 2,
                    "colours": [{"name": n, "hex": "#" + h, "column": PIDX[n], "band": BAND[n], "emissive": e,
                                 "uv": list(uv_of(n))} for n, h, e in ALL_COLOURS]},
        "eggs": {},
    }
    for egg in EGGS:
        coll = bpy.data.collections["egg_" + egg]
        for ob in sc.objects:
            if ob is not None:
                ob.select_set(False, view_layer=vl)
        objs = sorted(coll.objects, key=lambda o: OBJ_ORDER.index(o.name[len(egg) + 1:]))
        for ob in objs:
            assert tuple(ob.location) == (0, 0, 0) and tuple(ob.rotation_euler) == (0, 0, 0) and tuple(ob.scale) == (1, 1, 1)
            ob.select_set(True, view_layer=vl)
        vl.objects.active = objs[0]
        path = os.path.join(objdir, egg + ".obj")
        # background Blender has no window: the exporter reads the context scene / view layer, so override them
        with bpy.context.temp_override(scene=sc, view_layer=vl):
            bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True, export_animation=False,
                                  apply_modifiers=True, export_uv=True, export_normals=True, export_colors=False,
                                  export_materials=True, export_triangulated_mesh=True, export_object_groups=False,
                                  export_material_groups=False, export_vertex_groups=False, export_smooth_groups=False,
                                  forward_axis="NEGATIVE_Z", up_axis="Y", global_scale=1.0, path_mode="STRIP")
        e = {"family": FAMILY[egg], "obj": "obj/%s.obj" % egg, "objects": {}}
        for ob in objs:
            role = ob.name[len(egg) + 1:]
            e["objects"][ob.name] = {
                "role": role, "emissive": role in ("CrackGlow", "Ring"),
                "pivot": roblox_pivot(role, ob), "blender_quads": len(ob.data.polygons),
            }
        build_info["eggs"][egg] = e
        for ob in objs:
            ob.select_set(False, view_layer=vl)
    with open(os.path.join(EXPORT, "eggs_v2_build.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(build_info, fh, indent=1)
        fh.write("\n")
    if win and prev:
        win.scene = prev
    return build_info


# ------------------------------------------------------------------ renders
LABEL_COLOUR = (0.12, 0.15, 0.22, 1.0)


def label_material():
    m = bpy.data.materials.get("hac_label") or bpy.data.materials.new("hac_label")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = LABEL_COLOUR
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def floor_material():
    m = bpy.data.materials.get("hac_floor") or bpy.data.materials.new("hac_floor")
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (0.42, 0.50, 0.58, 1.0)
        b.inputs["Roughness"].default_value = 0.9
    return m


def render_scene(name, items, labels, out_path, res=(1920, 760), ortho=None, elev=24.0, cam_center=None):
    """items: [(source object, (x, y, z), rot_z_deg)]; labels: [(text, x)]; writes one PNG."""
    old = bpy.data.scenes.get(name)
    if old:
        for ob in list(old.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    purge_orphans()
    sc = bpy.data.scenes.new(name)
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    try:
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass
    w = bpy.data.worlds.get("hac_world") or bpy.data.worlds.new("hac_world")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.30, 0.48, 0.68, 1.0)
        bg.inputs["Strength"].default_value = 0.6
    sc.world = w
    coll = sc.collection
    xs = []
    for src, loc, rz in items:
        ob = src.copy()          # linked duplicate: shares the export mesh
        ob.name = "%s__%s" % (name, src.name)
        ob.location = loc
        ob.rotation_euler = (0.0, 0.0, math.radians(rz))
        coll.objects.link(ob)
        xs.append(loc[0])
    lm = label_material()
    for text, x in labels:
        cu = bpy.data.curves.new("%s_label_%s" % (name, text), "FONT")
        cu.body = text
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        cu.size = 0.36
        cu.extrude = 0.0
        ob = bpy.data.objects.new(cu.name, cu)
        ob.data.materials.append(lm)
        ob.visible_shadow = False
        ob.location = (x, 2.2, 0.28)
        ob.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
        coll.objects.link(ob)
    # floor
    me = bpy.data.meshes.new(name + "_floor")
    s = 60.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(floor_material())
    fl = bpy.data.objects.new(name + "_floor", me)
    coll.objects.link(fl)
    # sun + fill
    sun = bpy.data.lights.new(name + "_sun", "SUN")
    sun.energy = 2.4
    sun.angle = math.radians(8)
    so = bpy.data.objects.new(name + "_sun", sun)
    so.rotation_euler = (math.radians(50), 0.0, math.radians(150))
    coll.objects.link(so)
    fill = bpy.data.lights.new(name + "_fill", "SUN")
    fill.energy = 0.5
    fill.specular_factor = 0.0
    try:
        fill.use_shadow = False
    except Exception:
        pass
    fo = bpy.data.objects.new(name + "_fill", fill)
    fo.rotation_euler = (math.radians(60), 0.0, math.radians(-120))
    coll.objects.link(fo)
    # camera: orthographic, from the front (+Y), tilted down by elev
    cam = bpy.data.cameras.new(name + "_cam")
    cam.type = "ORTHO"
    cx = cam_center if cam_center is not None else (min(xs) + max(xs)) / 2.0
    span = (max(xs) - min(xs)) + 3.6
    cam.ortho_scale = ortho or span
    co = bpy.data.objects.new(name + "_cam", cam)
    d = 30.0
    e = math.radians(elev)
    zc = 1.45
    co.location = (cx, d * math.cos(e), zc + d * math.sin(e))
    co.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
    coll.objects.link(co)
    sc.camera = co
    sc.render.filepath = out_path
    win = bpy.context.window
    prev = win.scene if win else None
    if win:
        win.scene = sc
    bpy.ops.render.render(write_still=True, scene=sc.name)
    if win and prev:
        win.scene = prev
    return out_path


def greyscale_copy(src, dst):
    import numpy as np
    img = bpy.data.images.load(src, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    lum = 0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2]
    px[:, 0] = px[:, 1] = px[:, 2] = lum
    out = bpy.data.images.new("hac_grey_tmp", w, h, alpha=False)
    out.pixels.foreach_set(px.ravel())
    out.filepath_raw = dst
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    bpy.data.images.remove(img)


def stack_rows(paths, dst):
    import numpy as np
    arrs, w = [], None
    for p in paths:
        img = bpy.data.images.load(p, check_existing=False)
        iw, ih = img.size
        a = np.empty(iw * ih * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        arrs.append(a.reshape(ih, iw, 4))
        w = iw
        bpy.data.images.remove(img)
    full = np.concatenate(list(reversed(arrs)), axis=0)   # Blender pixels start at the bottom row
    h = full.shape[0]
    out = bpy.data.images.new("hac_stack_tmp", w, h, alpha=False)
    out.pixels.foreach_set(full.ravel())
    out.filepath_raw = dst
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    for p in paths:
        os.remove(p)


def obj(name):
    return bpy.data.objects[name]


LINEUP_RZ = 35.0
SPACING = 3.7


def render_lineup(tag):
    os.makedirs(EVID, exist_ok=True)
    items, labels = [], []
    for n, egg in enumerate(EGGS):
        x = (len(EGGS) - 1 - n) * SPACING          # camera looks from +Y, so image right = world -X
        items.append((obj(egg + "_Snug"), (x, 0.0, 0.0), LINEUP_RZ))
        if egg.startswith("starter_") and (egg + "_Ring") in bpy.data.objects:
            items.append((obj(egg + "_Ring"), (x, 0.0, 0.0), LINEUP_RZ))
        labels.append((egg, x))
    p = os.path.join(EVID, "lineup_%s.png" % tag)
    render_scene("render_lineup", items, labels, p, res=(2200, 700))
    greyscale_copy(p, os.path.join(EVID, "lineup_%s_grey.png" % tag))
    return p


def render_stage_row(egg, path, res=(1800, 720)):
    items, labels = [], []
    for n, st in enumerate(STAGES):
        x = (len(STAGES) - 1 - n) * SPACING
        items.append((obj("%s_%s" % (egg, st)), (x, 0.0, 0.0), LINEUP_RZ))
        if st == "Ready":
            items.append((obj(egg + "_CrackGlow"), (x, 0.0, 0.0), LINEUP_RZ))
        if (egg + "_Ring") in bpy.data.objects:
            items.append((obj(egg + "_Ring"), (x, 0.0, 0.0), LINEUP_RZ))
        labels.append(("%s %s" % (egg, st), x))
    render_scene("render_stages", items, labels, path, res=res)


def render_all():
    os.makedirs(EVID, exist_ok=True)
    for fam in ("sprout", "cozy", "market"):
        render_stage_row(fam, os.path.join(EVID, "stages_%s.png" % fam))
    rows = []
    for egg in ("starter_sprout", "starter_cozy", "starter_market"):
        p = os.path.join(EVID, "_tmp_%s.png" % egg)
        render_stage_row(egg, p, res=(1800, 640))
        rows.append(p)
    stack_rows(rows, os.path.join(EVID, "stages_starters.png"))
    # exploded hatch pieces of one egg (cozy): assembled Ready | exploded pieces | glow seam alone
    egg = "cozy"
    items = [(obj(egg + "_Ready"), (2 * SPACING, 0, 0), LINEUP_RZ), (obj(egg + "_CrackGlow"), (2 * SPACING, 0, 0), LINEUP_RZ),
             (obj(egg + "_ShellBottom"), (0, 0, 0), LINEUP_RZ),
             (obj(egg + "_ShellTop"), (0, 0, 1.2), LINEUP_RZ)]
    for n, th in enumerate((50.0, 170.0, 290.0), 1):
        ob = obj("%s_Shard%d" % (egg, n))
        a = math.radians(th - LINEUP_RZ)          # shard's own direction after the instance rotation
        items.append((ob, (0.8 * math.sin(a), 0.8 * math.cos(a), 0.55), LINEUP_RZ))
    items.append((obj(egg + "_CrackGlow"), (-2 * SPACING, 0, 0), LINEUP_RZ))
    labels = [("Ready", 2 * SPACING), ("ShellTop / Bottom / Shard1-3", 0.0), ("CrackGlow", -2 * SPACING)]
    render_scene("render_pieces", items, labels, os.path.join(EVID, "shell_pieces.png"), res=(2200, 900))
    p = render_lineup("v2")
    return p


SUB_EVID = os.path.join(PROJ, "evidence", "2026-11-12", "suburban")
NEW_EGGS = ("suburban", "storybook", "seaside")


def render_eggs11():
    """Suburban pass: the eleven-egg line-up (+ greyscale) and the stage rows of the three new eggs."""
    os.makedirs(SUB_EVID, exist_ok=True)
    items, labels = [], []
    for n, egg in enumerate(EGGS):
        x = (len(EGGS) - 1 - n) * SPACING
        items.append((obj(egg + "_Snug"), (x, 0.0, 0.0), LINEUP_RZ))
        if egg.startswith("starter_") and (egg + "_Ring") in bpy.data.objects:
            items.append((obj(egg + "_Ring"), (x, 0.0, 0.0), LINEUP_RZ))
        labels.append((egg, x))
    p = os.path.join(SUB_EVID, "vfx_eggs_lineup_11.png")
    render_scene("render_lineup", items, labels, p, res=(3000, 640))
    greyscale_copy(p, os.path.join(SUB_EVID, "vfx_eggs_lineup_11_grey.png"))
    rows = []
    for egg in NEW_EGGS:
        q = os.path.join(SUB_EVID, "_tmp_%s.png" % egg)
        render_stage_row(egg, q, res=(1800, 640))
        rows.append(q)
    stack_rows(rows, os.path.join(SUB_EVID, "vfx_eggs_new_stages.png"))
    # exploded hatch pieces of the first-bought egg (suburban)
    egg = "suburban"
    items = [(obj(egg + "_Ready"), (2 * SPACING, 0, 0), LINEUP_RZ), (obj(egg + "_CrackGlow"), (2 * SPACING, 0, 0), LINEUP_RZ),
             (obj(egg + "_ShellBottom"), (0, 0, 0), LINEUP_RZ), (obj(egg + "_ShellTop"), (0, 0, 1.2), LINEUP_RZ)]
    for n, th in enumerate((50.0, 170.0, 290.0), 1):
        a = math.radians(th - LINEUP_RZ)
        items.append((obj("%s_Shard%d" % (egg, n)), (0.8 * math.sin(a), 0.8 * math.cos(a), 0.55), LINEUP_RZ))
    labels = [("Ready", 2 * SPACING), ("ShellTop / Bottom / Shard1-3", 0.0)]
    render_scene("render_pieces", items, labels, os.path.join(SUB_EVID, "vfx_eggs_suburban_pieces.png"), res=(1800, 900),
                 cam_center=SPACING, ortho=2 * SPACING + 6.0)
    return p


def tidy_and_save():
    win = bpy.context.window
    if win:
        win.scene = bpy.data.scenes["hac_eggs"]
    for s in list(bpy.data.scenes):
        if s.name == "Scene" and len(s.collection.all_objects) == 0 and len(bpy.data.scenes) > 1:
            bpy.data.scenes.remove(s)
    purge_orphans()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


def main():
    result = {}
    if MODE in ("lineup",):
        sc, info = build(roles=["Snug", "Ring"])
        result["info"] = info
        result["lineup"] = render_lineup(TAG)
        tidy_and_save()
        return result
    if MODE in ("build", "all"):
        sc, info = build()
        result["info"] = info
    if MODE in ("export", "all"):
        result["export"] = list(export(bpy.data.scenes["hac_eggs"])["eggs"])
    if MODE in ("render", "all"):
        result["render"] = render_all()
    if MODE == "eggs11":
        sc, info = build()
        result["info"] = info
        result["export"] = list(export(bpy.data.scenes["hac_eggs"])["eggs"])
        result["render"] = render_eggs11()
    tidy_and_save()
    return result


if __name__ == "__main__":
    RESULT = main()
