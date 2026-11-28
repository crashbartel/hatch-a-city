"""Hatch a City - egg art v3 (free-build pass, worker 20): seven new shop egg shells.

contemporary ("Modern"), cyberpunk, victorian, artdeco, medieval, japanese, industrial. The existing `suburban` shell
(eggs_v2) is NOT rebuilt or exported here; it is only rebuilt in memory, read-only, for the side-by-side renders.

Reuses art/blender/hac_eggs_v2.py READ-ONLY as a library (loaded with importlib under another module name, so its
main() never runs; the file is never written). Its module globals (palette, egg list, specs, motifs, export folder) are
re-pointed at v3 values in THIS process only, so the stage construction (Snug / Crack / Peek / Ready / ShellTop /
ShellBottom / Shard1-3 / CrackGlow), the 0.2-stud voxel lattice, the seam (y 1.9), the lean, the greedy mesher, the UV
scheme and the OBJ export are byte-for-byte the v2 code: HatchSequence sees exactly the same pieces and pivots.
The .mesh conversion reuses tools/vox_to_rbxmesh.py read-only (its convert_egg + self-checks), re-pointed at eggs_v3.

Writes:
  art/blender/hac_eggs_v3.blend
  art/export/eggs_v3/hac_egg_palette_v3_freebuild.png   256 x 256, 32 columns x 8 px, 2 bands (band 0 v = .5, band 1
                                                         v = .125), NEW file name (Studio caches textures by path)
  art/export/eggs_v3/obj/<egg>.obj/.mtl                 (installer skips obj/)
  art/export/eggs_v3/eggs_v3_build.json
  art/export/eggs_v3/rbxmesh/<egg>_<Role>.mesh          textured, 36-byte vertices
  art/export/eggs_v3/rbxmesh_split/<egg>_<Role>__<colour>.mesh   per-colour fallback
  art/export/eggs_v3/manifest.json + studio/Eggs3Manifest.luau
  evidence/2026-11-12/freebuild/art_eggs_v3_*.png

Run (background only):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup
      --python art/blender/hac_eggs_v3.py -- all        (build + export + convert + all renders)
  modes: all | export (no renders) | look (build + lineup + icons only, nothing exported)
"""
import bpy, bmesh, math, os, sys, json, glob, importlib.util

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    HERE = r"D:\Vault\Roblox\Hatch a City Dev\art\blender"
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
V2_PATH = os.path.join(HERE, "hac_eggs_v2.py")
EXPORT = os.path.join(PROJ, "art", "export", "eggs_v3")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "freebuild")
BLEND = os.path.join(HERE, "hac_eggs_v3.blend")
LUAU = os.path.join(PROJ, "studio", "Eggs3Manifest.luau")
MODE = "all"
if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 1:
    MODE = sys.argv[sys.argv.index("--") + 1]

_spec = importlib.util.spec_from_file_location("hac_eggs_v2_lib", V2_PATH)
v2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v2)          # defines functions only (main() is guarded by __name__ == "__main__")

V = v2.V
put, front_j, theta_of, rad = v2.put, v2.front_j, v2.theta_of, v2.rad

# ---- the existing suburban egg, rebuilt in memory with the UNCHANGED v2 configuration (render comparison only)
SUB_DATA = v2.build_egg("suburban")
SUB_HEX = dict(v2.HEX)

# ------------------------------------------------------------------ v3 palette (sRGB); one texture column each
PAL3 = [
    ("crack_dark", "4A2C2A", False),     # crack lines, interior, cut faces (same as v2)
    ("crack_glow", "FFA62B", True),      # CrackGlow seam (Neon, same as v2)
    # contemporary ("Modern"): white concrete, sky glass, charcoal flat roof, warm wood, a green planter
    ("ct_white", "F3F5F6", False),
    ("ct_glass", "86D0F2", False),
    ("ct_frame", "2F3742", False),
    ("ct_roof", "4C5662", False),
    ("ct_concrete", "B7BDC3", False),
    ("ct_wood", "C98A55", False),
    ("ct_green", "62C463", False),
    # cyberpunk: night shell, cyan / magenta / violet glow lines
    ("cy_night", "2C2448", False),
    ("cy_steel", "1A1A2C", False),
    ("cy_cyan", "3FF2FF", False),
    ("cy_magenta", "FF3FC9", False),
    ("cy_violet", "8E62FF", False),
    # victorian: painted-lady rose, plum fish-scale roof, cream gingerbread trim, warm windows, gold finials
    ("vc_rose", "EC8FA6", False),
    ("vc_plum", "73407F", False),
    ("vc_plum_dark", "4C2A5C", False),
    ("vc_cream", "FFF2D8", False),
    ("vc_window", "FFCF4F", False),
    ("vc_stone", "9C8C88", False),
    ("vc_gold", "E9B437", False),
    # art deco: jade + ivory stepped stone, gold setback rings, brass sunburst crown, onyx plinth
    ("ad_jade", "1F8070", False),
    ("ad_ivory", "F4E8CE", False),
    ("ad_gold", "E7AF2F", False),
    ("ad_brass", "FFDA6A", False),
    ("ad_onyx", "23272D", False),
    # medieval: cobblestone, timber + plaster, blue castle-roof cone, red flag, lantern
    ("mv_stone", "A7AAAD", False),
    ("mv_stone_dark", "7C8086", False),
    ("mv_plaster", "F1E3C6", False),
    ("mv_timber", "5B3A26", False),
    ("mv_roof", "4F6FA8", False),        # slate-blue cone roof (lead review)
    ("mv_flag", "E5484A", False),
    # ---- band 1 from here (columns restart at 0, v = 0.125)
    ("mv_lantern", "FFC94A", False),
    ("mv_gold", "EAB43A", False),
    # japanese: white plaster + vermilion posts, curved indigo tile roof, cherry blossom, red lantern, gold ridge
    ("jp_plaster", "FBF5EA", False),
    ("jp_red", "E2422F", False),
    ("jp_tile", "394562", False),
    ("jp_tile_light", "5A6888", False),
    ("jp_wood", "4E3626", False),
    ("jp_pink", "FF97C1", False),
    ("jp_pink_light", "FFD5E7", False),
    ("jp_gold", "EFBB3C", False),
    # industrial: red brick, steel window grid, lit panes, concrete cap, copper pipe, gold stack rim
    ("in_brick", "B5533A", False),
    ("in_brick_dark", "873A2A", False),
    ("in_steel", "4D5965", False),
    ("in_window", "FFD36B", False),
    ("in_concrete", "CBC8C1", False),
    ("in_concrete_dark", "8E8B85", False),
    ("in_copper", "DB8440", False),
    ("in_gold", "F2BC3A", False),
    ("cy_crack", "D9CCFF", False),       # cyberpunk crack lines (light lilac, readable on the night shell)
    ("ct_pool", "35B6EE", False),        # Modern: rooftop pool
]
assert len(PAL3) <= 64 and len({n for n, _, _ in PAL3}) == len(PAL3)

EGGS3 = ["contemporary", "cyberpunk", "victorian", "artdeco", "medieval", "japanese", "industrial"]
LADDER = ["suburban"] + EGGS3                     # shop price order (docs/FREEBUILD_PASS.md section 1)
PLAYER_NAME = {"suburban": "Classic Suburban", "contemporary": "Modern", "cyberpunk": "Cyberpunk",
               "victorian": "Victorian", "artdeco": "Art Deco", "medieval": "Medieval Fantasy",
               "japanese": "Traditional Japanese", "industrial": "Industrial"}


def sec(th, w):
    return int(math.floor((th + 180.0) / w))


# ------------------------------------------------------------------ paint functions: (i, j, k, th, z) -> colour
# z is the 0.4-terrace centre (0.2, 0.6, ... 3.0), th the 0.4-column azimuth (0 = front, +90 = +X); k the raw layer.
def paint_contemporary(i, j, k, th, z):
    """lead review: read as glass + white concrete, not a dark hat on a blue blob"""
    if z <= 0.2:
        return "ct_concrete"
    if z >= 2.5:
        return "ct_frame" if k == 12 else "ct_white"     # white flat roof slab with a thin dark edge
    if 1.4 <= z <= 1.8:                                    # clear glass band, white mullions
        return "ct_white" if sec(th, 22.5) % 4 == 0 else "ct_glass"
    if 0.6 <= z <= 1.0 and sec(th, 22.5) % 4 == 2:
        return "ct_glass"                                  # sky-blue glass panels in the white lower body
    return "ct_white"


def extra_contemporary(th, z):
    if z > 2.85:
        return -9.0                                        # nothing above the slab: a flat roof
    if 2.5 < z < 2.7:
        return 0.32                                        # roof slab overhang
    return 0.0


def paint_cyberpunk(i, j, k, th, z):
    if k <= 1:
        return "cy_steel"
    if k == 2:
        return "cy_cyan"                                   # glow line at the foot
    if k == 13:
        return "cy_magenta"                                # glow ledge under the cap
    if k >= 14:
        return "cy_steel"
    if sec(th, 22.5) % 4 == 1 and 0.6 <= z <= 2.2:
        return "cy_violet"                                 # vertical glow strips
    return "cy_night"


def vc_eave(th):
    return 2.2 - 0.4 * v2.bump((th / 40.0) % 1.0)          # fish-scale scallops


def paint_victorian(i, j, k, th, z):
    if z <= 0.2:
        return "vc_stone"
    e = vc_eave(th)
    if z >= e:
        return "vc_plum_dark" if z >= 2.95 else "vc_plum"
    if z >= e - 0.41:
        return "vc_cream"                                  # gingerbread trim under the scallops
    return "vc_rose"


AD_TARGET = {1.8: 1.25, 2.2: 0.95, 2.6: 0.74}            # straight walls, then sharp setbacks (ziggurat)


def extra_artdeco(th, z):
    t = AD_TARGET.get(round(z, 1))
    return 0.0 if t is None else t - v2.rmax(z)


def paint_artdeco(i, j, k, th, z):
    if z <= 0.2:
        return "ad_onyx"
    if z >= 2.0:                                           # stepped crown tiers: ivory, each setback edged in gold
        return "ad_gold" if k % 2 == 1 else "ad_ivory"
    if k == 9:
        return "ad_gold"
    if sec(th, 22.5) % 4 == 2:
        return "ad_ivory"                                  # ivory piers on jade
    return "ad_jade"


def paint_medieval(i, j, k, th, z):
    """lead review: timber framing on cream plaster over a cobble base band; slate cone cap; little grey"""
    if z <= 0.6:                                           # cobble base band (two courses)
        return "mv_stone" if k >= 2 else "mv_stone_dark"
    if z >= 2.5:
        return "mv_roof"                                   # slate roof under the turret
    if k in (4, 8, 11):
        return "mv_timber"                                 # sill, mid rail, eave beam
    if sec(th + 11.25, 22.5) % 2 == 0:
        return "mv_timber"                                 # eight posts
    return "mv_plaster"


def extra_japanese(th, z):
    if 2.1 < z < 2.3:
        return 0.40                                        # broad eave (corners: raised blocks, see feat_japanese)
    return 0.0


def paint_japanese(i, j, k, th, z):
    if z <= 0.2:
        return "jp_wood"
    if z >= 2.1:
        return "jp_tile_light" if k in (11, 13) else "jp_tile"
    if k == 9:
        return "jp_red"                                    # beam under the eave
    if sec(th, 22.5) % 4 == 0:
        return "jp_red"                                    # posts
    return "jp_plaster"


def extra_industrial(th, z):
    return -9.0 if z > 2.85 else 0.0                       # flat concrete deck for the sawtooth roof


def paint_industrial(i, j, k, th, z):
    if z <= 0.2:
        return "in_concrete_dark"
    if z >= 2.5:
        return "in_concrete"
    if k == 9:
        return "in_copper"                                 # copper band under the deck
    if k == 3:
        return "in_brick_dark"                             # header course
    return "in_brick"


# ------------------------------------------------------------------ features (on top of the painted shell)
def edge_i(cells, j, k, side=1):
    xs = [c[0] for c in cells if c[1] == j and c[2] == k]
    if not xs:
        return None
    return max(xs) if side > 0 else min(xs)


def face_window(grid, surf, i0, i1, k0, k1, frame, pane, is_frame, front=True):
    """window on the front (front=True, cells with j > 0 within 50 deg of 0) or on the +X side"""
    for c in surf:
        i, j, k = c
        th = theta_of(i, j)
        if front:
            if j <= 0 or abs(th) > 50 or not (i0 <= i <= i1 and k0 <= k <= k1):
                continue
            a = i
        else:
            if i <= 0 or abs(th - 90.0) > 45 or not (i0 <= j <= i1 and k0 <= k <= k1):
                continue
            a = j
        grid[c] = frame if is_frame(a, k) else pane


def feat_contemporary(grid, shape, surf):
    # small rooftop pavilion (back-left): white box, glass front, thin white roof
    for i in range(-3, 1):
        for j in range(-3, 0):
            for k in (14, 15):
                grid[(i, j, k)] = "ct_glass" if (j == -1 and -2 <= i <= -1) else "ct_white"
    put(grid, [(i, j, 16) for i in range(-4, 2) for j in range(-4, 1)], "ct_white")
    # roof garden (green block, back-right) and a pool (front)
    put(grid, [(i, j, k) for i in (2, 3) for j in (-2, -1) for k in (14, 15)], "ct_green")
    put(grid, [(i, j, 14) for i in (-1, 0, 1, 2) for j in (1, 2)], "ct_pool")
    # wood front door under the glass band
    for i in (-1, 0):
        for k in (1, 2, 3):
            jf = front_j(shape, i, k)
            grid[(i, jf, k)] = "ct_wood"


def feat_cyberpunk(grid, shape, surf):
    # antenna spire with cross-bar, magenta tip
    put(grid, [(0, 0, k) for k in (16, 17, 18, 19, 20)], "cy_steel")
    put(grid, [(-1, 0, 18), (1, 0, 18)], "cy_cyan")
    put(grid, [(0, 0, 21)], "cy_magenta")
    # a little dish on the roof (back-left)
    put(grid, [(-2, -1, 16), (-2, -2, 16), (-1, -2, 16)], "cy_violet")
    # lit window dots on the front
    for n, (i, k) in enumerate(((-3, 4), (-1, 6), (1, 4), (3, 6), (-3, 7), (1, 7))):
        jf = front_j(shape, i, k)
        if jf is not None:
            grid[(i, jf, k)] = "cy_cyan" if n % 2 == 0 else "cy_magenta"
    # blade sign on the +X side: magenta board with a cyan border, two cells out from the shell
    for k in range(4, 12):
        e = edge_i(shape, 0, k, 1)
        for di in (1, 2):
            border = k in (4, 11) or di == 2
            grid[(e + di, 0, k)] = "cy_cyan" if border else "cy_magenta"


def feat_victorian(grid, shape, surf):
    # steep spire on the roof + gold finial
    put(grid, [(i, j, 16) for i in (-1, 0, 1) for j in (-1, 0, 1)], "vc_plum_dark")
    put(grid, [(0, 0, 17), (1, 0, 17), (-1, 0, 17), (0, 1, 17), (0, -1, 17)], "vc_plum_dark")
    put(grid, [(0, 0, 18), (0, 0, 19)], "vc_plum")
    put(grid, [(0, 0, 20), (0, 0, 21)], "vc_gold")
    # turret nub on the front-left shoulder: rose column, warm windows, plum cone, gold tip
    ci, cj = -5, 2
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            for k in range(6, 13):
                grid[(ci + di, cj + dj, k)] = "vc_rose"
    for k in (9, 10):
        grid[(ci, cj + 1, k)] = "vc_window"
        grid[(ci - 1, cj, k)] = "vc_window"
    put(grid, [(ci + di, cj + dj, 13) for di in (-2, -1, 0, 1, 2) for dj in (-2, -1, 0, 1, 2)
               if di * di + dj * dj <= 5], "vc_plum")
    put(grid, [(ci + di, cj + dj, 14) for di in (-1, 0, 1) for dj in (-1, 0, 1)], "vc_plum")
    put(grid, [(ci, cj, 15)], "vc_plum_dark")
    put(grid, [(ci, cj, 16)], "vc_gold")
    # bay window on the front (cream frame, warm panes)
    face_window(grid, surf, -2, 2, 3, 7, "vc_cream", "vc_window",
                lambda a, k: abs(a) == 2 or k in (3, 7) or a == 0 or k == 5)


def feat_artdeco(grid, shape, surf):
    # brass sunburst crown: a two-voxel-thick half disc facing front, rays alternating gold / brass, jade hub
    for i in range(-6, 7):
        for k in range(16, 23):
            dk = k - 15.5
            r = math.hypot(i, dk)
            if r > 6.2:
                continue
            ang = math.degrees(math.atan2(i, dk))
            if r <= 1.8:
                col = "ad_jade"
            else:
                col = "ad_brass" if int(math.floor((ang + 90.0) / 22.5)) % 2 == 0 else "ad_gold"
            for j in (-1, 0):
                grid[(i, j, k)] = col
    put(grid, [(0, j, 23) for j in (-1, 0)], "ad_gold")       # spire tip
    # gold doorway on the front
    for i in (-1, 0, 1):
        for k in (1, 2, 3, 4):
            jf = front_j(shape, i, k)
            grid[(i, jf, k)] = "ad_gold" if (k == 4 or abs(i) == 1) else "ad_onyx"


def feat_medieval(grid, shape, surf):
    # turret cap: plaster drum on a timber band with a lit window, tall slate-blue cone, red pennant on a gold pole
    put(grid, [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (14, 15, 16)], "mv_plaster")
    put(grid, [(i, j, 14) for i in (-1, 0, 1) for j in (-1, 0, 1)], "mv_timber")
    grid[(0, 1, 15)] = "mv_lantern"
    put(grid, [(i, j, 17) for i in range(-2, 3) for j in range(-2, 3) if i * i + j * j <= 5], "mv_roof")
    put(grid, [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (18, 19)], "mv_roof")
    put(grid, [(0, 0, 20), (0, 0, 21), (0, 0, 22)], "mv_roof")
    put(grid, [(0, 0, 23), (0, 0, 24)], "mv_gold")
    put(grid, [(1, 0, 24), (2, 0, 24), (3, 0, 24), (1, 0, 23), (2, 0, 23)], "mv_flag")
    # arched timber door
    for i in (-1, 0, 1):
        for k in (1, 2, 3, 4):
            if k == 4 and i != 0:
                continue
            jf = front_j(shape, i, k)
            grid[(i, jf, k)] = "mv_timber"
    # leaded window above the door: timber frame, warm panes
    face_window(grid, surf, -2, 2, 6, 8, "mv_timber", "mv_lantern",
                lambda a, k: abs(a) == 2 or k in (6, 8))
    # wall lantern on the front-right: timber bracket, warm lantern block
    jf = front_j(shape, 3, 8)
    grid[(3, jf + 1, 9)] = "mv_timber"
    grid[(3, jf + 1, 8)] = "mv_lantern"
    grid[(3, jf + 1, 7)] = "mv_lantern"


def feat_japanese(grid, shape, surf):
    # raised eave corners: at each of the four eave tips blocks step up and out (reads from the front too)
    for sx in (-1, 1):
        for sy in (-1, 1):
            tip = max((c for c in shape if c[2] == 11),
                      key=lambda c: (sx * c[0] + sy * c[1], -abs(abs(c[0]) - abs(c[1]))))
            ti, tj = tip[0], tip[1]
            grid[(ti, tj, 12)] = "jp_tile_light"
            grid[(ti, tj, 13)] = "jp_gold"
    # second, smaller roof tier: red storey, square tile roof with raised corners, then the gold finial
    put(grid, [(i, j, 16) for i in (-1, 0, 1) for j in (-1, 0, 1)], "jp_red")
    put(grid, [(i, j, 17) for i in range(-2, 3) for j in range(-2, 3)], "jp_tile")
    put(grid, [(i, j, 18) for i in (-1, 0, 1) for j in (-1, 0, 1)], "jp_tile")
    put(grid, [(0, 0, k) for k in (19, 20, 21)], "jp_gold")
    # cherry blossom branch on the +X shoulder: wood branch, three pink puffs
    put(grid, [(4, 0, 12), (5, 0, 13), (6, 0, 14), (5, 0, 15)], "jp_wood")
    put(grid, [(i, j, k) for i in (6, 7) for j in (0, 1) for k in (14, 15)], "jp_pink")
    put(grid, [(7, 1, 16), (5, 1, 15)], "jp_pink_light")
    # hanging red lantern on the front-left under the eave
    for i in (-3, -2):
        for j in (7,):
            put(grid, [(i, j, 5), (i, j, 6), (i, j, 7)], "jp_red")
            grid[(i, j, 8)] = "jp_gold"
    put(grid, [(-3, 7, 4)], "jp_gold")
    put(grid, [(-3, 7, 9)], "jp_wood")


def feat_industrial(grid, shape, surf):
    # steel window grid, lit panes (front and +X side)
    face_window(grid, surf, -3, 3, 2, 8, "in_steel", "in_window",
                lambda a, k: a in (-3, 0, 3) or k in (2, 5, 8))
    face_window(grid, surf, -2, 2, 3, 7, "in_steel", "in_window",
                lambda a, k: abs(a) == 2 or k in (3, 7) or a == 0, front=False)
    # copper pipe up the -X side with steel flanges, elbowing into the cap
    for k in range(0, 12):
        grid[(-7, 1, k)] = "in_copper"
    for k in (3, 8):
        put(grid, [(-8, 1, k), (-7, 0, k), (-7, 2, k)], "in_steel")
    put(grid, [(-6, 1, 11), (-6, 1, 12), (-5, 1, 12)], "in_copper")
    # tall brick smokestack (back-right) with a white band and a gold rim
    for k in range(12, 22):
        col = "in_brick_dark" if k in (18,) else "in_brick"
        if k == 17:
            col = "in_concrete"
        put(grid, [(i, j, k) for i in (2, 3) for j in (-3, -2)], col)
    put(grid, [(i, j, 22) for i in (1, 2, 3, 4) for j in (-4, -3, -2, -1)
               if not (i in (2, 3) and j in (-3, -2))], "in_gold")
    put(grid, [(i, j, 22) for i in (2, 3) for j in (-3, -2)], "in_steel")   # dark mouth
    # sawtooth north-light roof on the deck: teeth rise towards the front, lit glass on each tooth's front face
    for (i, j, k) in list(shape):
        if k != 13 or (2 <= i <= 3 and -3 <= j <= -2):
            continue
        t = (j + 7) % 3
        for kk in range(14, 15 + t):
            grid[(i, j, kk)] = "in_window" if (t == 2 and kk == 14 + t) else "in_concrete"


FEATURES = {"contemporary": feat_contemporary, "cyberpunk": feat_cyberpunk, "victorian": feat_victorian,
            "artdeco": feat_artdeco, "medieval": feat_medieval, "japanese": feat_japanese, "industrial": feat_industrial}


def add_features3(egg, grid, shape, surf):
    FEATURES[egg](grid, shape, surf)


# ------------------------------------------------------------------ Peek motifs: (di, dj, dk) from the hole base; +dj out
def motif_glass_box():
    """a tiny glass pavilion: wood deck, glass walls between wood posts, green roof garden (contrasts with the
    charcoal slab and white shell around the hole)"""
    m = {}
    for dj in range(0, 4):
        for di in range(-2, 3):
            m[(di, dj, 0)] = "ct_wood"
            m[(di, dj, 2)] = "ct_green"
            if dj == 3 or abs(di) == 2:
                m[(di, dj, 1)] = "ct_wood" if (abs(di) == 2 and dj in (0, 3)) else "ct_glass"
    return m


def motif_neon_sign():
    m = {}
    for dj in (0, 1, 2):
        m[(0, dj, 0)] = "cy_steel"
    for di in range(-2, 3):
        for dk in range(0, 4):
            edge = abs(di) == 2 or dk in (0, 3)
            m[(di, 3, dk)] = "cy_magenta" if edge else "cy_cyan"
    return m


def motif_mini_turret():
    m = {}
    for di in (-1, 0, 1):
        for dj in (1, 2, 3):
            m[(di, dj, 0)] = "vc_rose"
            m[(di, dj, 1)] = "vc_window" if (dj == 3 and di == 0) else "vc_rose"
            m[(di, dj, 2)] = "vc_plum"
    m[(0, 2, 3)] = "vc_plum_dark"
    m[(0, 2, 4)] = "vc_gold"
    m[(0, 0, 0)] = "vc_cream"
    return m


def motif_mini_sunburst():
    m = {}
    for di in range(-3, 4):
        for dk in range(0, 4):
            r = math.hypot(di, dk)
            if r > 3.3:
                continue
            col = "ad_jade" if r <= 1.0 else ("ad_brass" if (di + dk) % 2 == 0 else "ad_gold")
            m[(di, 2, dk)] = col
    for dj in (0, 1):
        m[(0, dj, 0)] = "ad_gold"
    return m


def motif_mini_keep():
    """a tiny tower: plaster + timber body with a lit window, blue cone roof, red pennant (grey-on-grey read poorly)"""
    m = {}
    for di in (-1, 0, 1):
        for dj in (1, 2, 3):
            m[(di, dj, 0)] = "mv_timber"
            m[(di, dj, 1)] = "mv_lantern" if (dj == 3 and di == 0) else "mv_plaster"
            m[(di, dj, 2)] = "mv_roof"
    m[(0, 2, 3)] = "mv_roof"
    m[(0, 2, 4)] = "mv_gold"
    m[(1, 2, 4)] = "mv_flag"
    m[(0, 0, 0)] = "mv_timber"
    return m


def motif_roof_flick():
    m = {}
    for dj in (0, 1, 2):
        m[(0, dj, 0)] = "jp_red"
    for di in range(-2, 3):
        for dj in (1, 2, 3):
            m[(di, dj, 1)] = "jp_tile"
    for di in (-3, 3):
        m[(di, 3, 2)] = "jp_tile_light"
        m[(di, 2, 1)] = "jp_tile"
    m[(0, 2, 2)] = "jp_gold"
    m[(1, 3, 2)] = "jp_pink"
    m[(-1, 3, 2)] = "jp_pink_light"
    return m


def motif_mini_stack():
    m = {}
    for dj in (1, 2):
        for di in (0, 1):
            for dk in (0, 1, 2):
                m[(di, dj, dk)] = "in_brick"
            m[(di, dj, 3)] = "in_gold"
    m[(0, 0, 0)] = "in_copper"
    m[(-1, 1, 0)] = "in_copper"
    m[(-1, 2, 0)] = "in_steel"
    return m


MOTIFS3 = {"contemporary": motif_glass_box, "cyberpunk": motif_neon_sign, "victorian": motif_mini_turret,
           "artdeco": motif_mini_sunburst, "medieval": motif_mini_keep, "japanese": motif_roof_flick,
           "industrial": motif_mini_stack}
SPECS3 = {
    "contemporary": dict(paint=paint_contemporary, extra=extra_contemporary, ring=False),
    "cyberpunk": dict(paint=paint_cyberpunk, extra=None, ring=False),
    "victorian": dict(paint=paint_victorian, extra=None, ring=False),
    "artdeco": dict(paint=paint_artdeco, extra=extra_artdeco, ring=False),
    "medieval": dict(paint=paint_medieval, extra=None, ring=False),
    "japanese": dict(paint=paint_japanese, extra=extra_japanese, ring=False),
    "industrial": dict(paint=paint_industrial, extra=extra_industrial, ring=False),
}


# ------------------------------------------------------------------ cyberpunk: light crack lines (dark-on-dark read poorly)
_v2_build_egg = v2.build_egg
LIGHT_CRACK = {"cyberpunk": "cy_crack"}


def build_egg3(egg):
    out = _v2_build_egg(egg)
    lc = LIGHT_CRACK.get(egg)
    if lc:
        snug = out["Snug"]
        for role in ("Crack", "Peek", "Ready", "ShellTop", "ShellBottom", "Shard1", "Shard2", "Shard3"):
            g = out[role]
            for c, col in g.items():
                if col == "crack_dark" and snug.get(c) not in (None, "crack_dark"):
                    g[c] = lc            # surface crack lines only; interior + cut faces stay crack_dark
    return out


# ------------------------------------------------------------------ re-point the v2 library at v3 (this process only)
def configure_v2():
    v2.PALETTE = PAL3[:32]
    v2.PALETTE2 = PAL3[32:]
    v2.PIDX = {}
    v2.BAND = {}
    for n, (name, _, _) in enumerate(PAL3):
        v2.PIDX[name] = n % 32
        v2.BAND[name] = n // 32
    v2.ALL_COLOURS = list(PAL3)
    v2.HEX = {n: h for n, h, _ in PAL3}
    v2.EMISSIVE = {n for n, _, e in PAL3 if e}
    v2.PALETTE_FILE = "hac_egg_palette_v3_freebuild.png"
    v2.EXPORT = EXPORT
    v2.EVID = EVID
    v2.BLEND = BLEND
    v2.EGGS = list(EGGS3)
    v2.FAMILY = {e: e for e in EGGS3}
    v2.SPECS = dict(SPECS3)
    v2.MOTIF = dict(MOTIFS3)
    v2.add_features = add_features3
    v2.build_egg = build_egg3


configure_v2()


# ------------------------------------------------------------------ suburban (read-only) render object
def srgb_lin(hx):
    r, g, b = v2.hex_rgb(hx)
    return (v2.srgb_to_lin(r), v2.srgb_to_lin(g), v2.srgb_to_lin(b), 1.0)


def flat_material(name, hx):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = srgb_lin(hx)
    b.inputs["Roughness"].default_value = 0.65
    return m


def make_suburban_objects():
    coll = bpy.data.collections.get("ref_suburban_v2") or bpy.data.collections.new("ref_suburban_v2")
    sc = bpy.data.scenes["hac_eggs"]
    if coll.name not in sc.collection.children:
        sc.collection.children.link(coll)
    for ob in list(coll.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for role in ("Snug", "Crack", "Peek", "Ready", "CrackGlow"):
        q = v2.mesh_for(role, SUB_DATA[role])
        me = bpy.data.meshes.new("suburban_%s" % role)
        verts, faces = [], []
        for pts, _ in q:
            b = len(verts)
            verts.extend(pts)
            faces.append((b, b + 1, b + 2, b + 3))
        me.from_pydata(verts, [], faces)
        cols = sorted({c for _, c in q})
        for c in cols:
            me.materials.append(flat_material("v2flat_" + c, SUB_HEX[c]))
        for poly, (_, c) in zip(me.polygons, q):
            poly.material_index = cols.index(c)
        ob = bpy.data.objects.new("suburban_%s" % role, me)
        coll.objects.link(ob)
    return coll


# ------------------------------------------------------------------ export + convert
def export_and_convert():
    sc = bpy.data.scenes["hac_eggs"]
    # the reference suburban collection must not end up in the OBJ export: export() selects per egg collection only
    build = v2.export(sc)
    old = os.path.join(EXPORT, "eggs_v2_build.json")
    build["format"] = "hac-eggs-v3-build/1"
    build["generator"] = "art/blender/hac_eggs_v3.py (library: art/blender/hac_eggs_v2.py, read-only)"
    with open(os.path.join(EXPORT, "eggs_v3_build.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(build, fh, indent=1)
        fh.write("\n")
    if os.path.exists(old):
        os.remove(old)

    sys.path.insert(0, os.path.join(PROJ, "tools"))
    import vox_to_rbxmesh as vox
    vox.EXPORT = EXPORT
    vox.OUT_TEX = os.path.join(EXPORT, "rbxmesh")
    vox.OUT_SPLIT = os.path.join(EXPORT, "rbxmesh_split")
    for d in (vox.OUT_TEX, vox.OUT_SPLIT):
        os.makedirs(d, exist_ok=True)
        for f in glob.glob(os.path.join(d, "*.mesh")):
            os.remove(f)
    pal = build["palette"]
    palette = {c["name"]: c for c in pal["colours"]}
    prefix, split_prefix = "rbxasset://HAC/eggs_v3/", "rbxasset://HAC/eggs_v3_split/"
    manifest = {
        "format": "hac-eggs-v2/1",          # same shape as eggs_v2 (ImportEggs / HatchSequence read it unchanged)
        "set": "eggs_v3",
        "generator": "art/blender/hac_eggs_v3.py + tools/vox_to_rbxmesh.py convert_egg (Blender %s)" % build["blender"],
        "axes": "Roblox axes, studs: +Y up, egg front faces -Z (LookVector); origin = egg bottom centre; "
                "geometry is stored relative to the egg origin (not recentred)",
        "mesh_id_prefix": prefix,
        "split_mesh_id_prefix": split_prefix,
        "texture": prefix + pal["file"],
        "vertex_size": 36,
        "voxel": build["voxel"], "seam_y": build["seam_y"], "ready_lean_deg": build["lean_deg"],
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "band": c.get("band", 0),
                     "emissive": c["emissive"]} for c in pal["colours"]],
        "eggs": {},
    }
    for egg, e in build["eggs"].items():
        print("==", egg)
        manifest["eggs"][egg] = vox.convert_egg(egg, e, palette, pal["columns"])
    # independent re-read of every listed file (header text, sizes, tri counts, split totals, outward winding)
    base = vox.base
    n = 0
    for egg, e in manifest["eggs"].items():
        for role, o in e["objects"].items():
            p = os.path.join(vox.OUT_TEX, o["mesh"])
            with open(p, "rb") as fh:
                head = fh.read(13)
            assert head == b"version 2.00\n", (p, head)
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (egg, role)
            assert vox.signed_volume(p) > 0, (egg, role)
            assert sum(base.check_mesh(os.path.join(vox.OUT_SPLIT, f["mesh"]))["faces"] for f in o["fallback"]) == o["tris"]
            n += 1 + len(o["fallback"])
    files = len(glob.glob(os.path.join(vox.OUT_TEX, "*.mesh"))) + len(glob.glob(os.path.join(vox.OUT_SPLIT, "*.mesh")))
    assert files == n, (files, n)
    text = json.dumps(manifest, indent=1)
    with open(os.path.join(EXPORT, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(manifest, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_eggs_v3.py from art/export/eggs_v3/manifest.json. Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    summary = {}
    for egg, e in manifest["eggs"].items():
        summary[egg] = {"total": e["tris"], "shell": e["shell_tris"],
                        **{r: e["objects"][r]["tris"] for r in v2.OBJ_ORDER if r in e["objects"]},
                        "Snug_size": e["objects"]["Snug"]["size"], "Ready_size": e["objects"]["Ready"]["size"]}
    print("RE-READ OK: %d .mesh files" % n)
    print(json.dumps(summary, indent=1))
    with open(os.path.join(EXPORT, "_tri_summary.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=1)
    return summary


# ------------------------------------------------------------------ renders
def cyl_mesh(name, r, h, z0, mat, segs=40, x=0.0):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, 0, z0 + h / 2.0))
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return me


def box_mesh(name, sx, sy, sz, loc, mat):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, verts=bm.verts, vec=loc)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return me


def render3(name, items, labels, out_path, res, ortho=None, elev=24.0, cam_center=None, zc=1.45, transparent=False,
            extra=None, label_y=2.2, label_size=0.36, floor=True, persp=None):
    """like v2.render_scene, plus: per-item scale, camera height, transparent film, extra objects callback."""
    old = bpy.data.scenes.get(name)
    if old:
        for ob in list(old.collection.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    v2.purge_orphans()
    sc = bpy.data.scenes.new(name)
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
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
    for it in items:
        src, loc, rz = it[0], it[1], it[2]
        s = it[3] if len(it) > 3 else 1.0
        ob = src.copy()
        ob.name = "%s__%s" % (name, src.name)
        ob.location = loc
        ob.rotation_euler = (0.0, 0.0, math.radians(rz))
        ob.scale = (s, s, s)
        coll.objects.link(ob)
        xs.append(loc[0])
    lm = v2.label_material()
    for lab in labels:
        text, x = lab[0], lab[1]
        z = lab[2] if len(lab) > 2 else 0.28
        cu = bpy.data.curves.new("%s_label_%d" % (name, len(coll.objects)), "FONT")
        cu.body = text
        cu.align_x = "CENTER"
        cu.align_y = "CENTER"
        cu.size = label_size
        ob = bpy.data.objects.new(cu.name, cu)
        ob.data.materials.append(lm)
        ob.visible_shadow = False
        ob.location = (x, label_y, z)
        ob.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
        coll.objects.link(ob)
    if floor:
        me = bpy.data.meshes.new(name + "_floor")
        s = 80.0
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(v2.floor_material())
        fl = bpy.data.objects.new(name + "_floor", me)
        coll.objects.link(fl)
    if extra:
        extra(coll)
    sun = bpy.data.lights.new(name + "_sun", "SUN")
    sun.energy = 2.4
    sun.angle = math.radians(8)
    so = bpy.data.objects.new(name + "_sun", sun)
    so.rotation_euler = (math.radians(50), 0.0, math.radians(150))
    coll.objects.link(so)
    fill = bpy.data.lights.new(name + "_fill", "SUN")
    fill.energy = 0.5
    fill.specular_factor = 0.0
    fo = bpy.data.objects.new(name + "_fill", fill)
    fo.rotation_euler = (math.radians(60), 0.0, math.radians(-120))
    coll.objects.link(fo)
    cam = bpy.data.cameras.new(name + "_cam")
    cx = cam_center if cam_center is not None else (min(xs) + max(xs)) / 2.0
    co = bpy.data.objects.new(name + "_cam", cam)
    e = math.radians(elev)
    if persp:
        cam.type = "PERSP"
        cam.lens = persp[0]
        d = persp[1]
    else:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho or ((max(xs) - min(xs)) + 3.6)
        d = 30.0
    co.location = (cx, d * math.cos(e), zc + d * math.sin(e))
    co.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
    coll.objects.link(co)
    sc.camera = co
    sc.render.filepath = out_path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return out_path


def obj(n):
    return bpy.data.objects[n]


SP = 3.7
RZ = 35.0


def render_lineup():
    os.makedirs(EVID, exist_ok=True)
    items, labels = [], []
    N = len(LADDER)
    for n, egg in enumerate(LADDER):
        x = (N - 1 - n) * SP
        items.append((obj(egg + "_Snug"), (x, 0.0, 0.0), RZ))
        labels.append(("%d  %s" % (n + 1, PLAYER_NAME[egg]), x))
    p = os.path.join(EVID, "art_eggs_v3_lineup.png")
    render3("r_lineup", items, labels, p, res=(3000, 760), zc=1.9, label_size=0.30)
    v2.greyscale_copy(p, os.path.join(EVID, "art_eggs_v3_lineup_grey.png"))
    return p


def np_image(path):
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)          # row 0 = bottom


def save_np(arr, path):
    h, w = arr.shape[:2]
    out = bpy.data.images.new("hac_np_tmp", w, h, alpha=True)
    out.pixels.foreach_set(arr.astype("float32").ravel())
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)


def render_icons():
    """each Snug alone at 256 px (transparent), box-filtered to 64 px; sheet = 64 px rows on a light and a dark UI
    background, plus the same icons shown 3x (nearest) for review"""
    import numpy as np
    tiles = []
    for egg in LADDER:
        p = os.path.join(EVID, "_icon_%s.png" % egg)
        render3("r_icon", [(obj(egg + "_Snug"), (0.0, 0.0, 0.0), RZ)], [], p, res=(256, 256), ortho=5.1, elev=20.0,
                cam_center=0.0, zc=2.3, transparent=True, floor=False)
        a = np_image(p)
        os.remove(p)
        a = a.reshape(64, 4, 64, 4, 4)
        rgb = (a[..., :3] * a[..., 3:4]).mean(axis=(1, 3))
        al = a[..., 3].mean(axis=(1, 3))
        tiles.append((rgb, al))
    gap, n = 8, len(tiles)
    W = n * 64 + (n + 1) * gap

    def row(bgc, scale):
        h = 64 * scale + 2 * gap
        ww = n * 64 * scale + (n + 1) * gap
        out = np.ones((h, ww, 4), dtype=np.float32)
        out[..., :3] = bgc
        for t, (rgb, al) in enumerate(tiles):
            comp = rgb + (1 - al[..., None]) * np.array(bgc, dtype=np.float32)
            if scale > 1:
                comp = comp.repeat(scale, axis=0).repeat(scale, axis=1)
            x0 = gap + t * (64 * scale + gap)
            out[gap:gap + 64 * scale, x0:x0 + 64 * scale, :3] = comp
        return out
    light = (0.93, 0.89, 0.80)      # linear-ish values written as-is (PNG float -> 8-bit sRGB by Blender)
    dark = (0.06, 0.08, 0.14)
    rows = [row(light, 1), row(dark, 1), row(light, 3), row(dark, 3)]
    Wmax = max(r.shape[1] for r in rows)
    padded = []
    for r in rows:
        if r.shape[1] < Wmax:
            pad = np.ones((r.shape[0], Wmax - r.shape[1], 4), dtype=np.float32)
            pad[..., :3] = r[0, 0, :3]
            r = np.concatenate([r, pad], axis=1)
        padded.append(r)
    sheet = np.concatenate(list(reversed(padded)), axis=0)
    p = os.path.join(EVID, "art_eggs_v3_icons64.png")
    save_np(sheet, p)
    return p


def render_stages(egg):
    items, labels = [], []
    names = ["Snug", "Crack", "Peek", "Ready", "pieces"]
    for n, st in enumerate(names):
        x = (len(names) - 1 - n) * SP
        if st == "pieces":
            items.append((obj(egg + "_ShellBottom"), (x, 0, 0), RZ))
            items.append((obj(egg + "_ShellTop"), (x, 0, 1.2), RZ))
            for m, th in enumerate((50.0, 170.0, 290.0), 1):
                a = math.radians(th - RZ)
                items.append((obj("%s_Shard%d" % (egg, m)), (x + 0.8 * math.sin(a), 0.8 * math.cos(a), 0.55), RZ))
            labels.append(("ShellTop/Bottom/Shards", x))
            continue
        items.append((obj("%s_%s" % (egg, st)), (x, 0.0, 0.0), RZ))
        if st == "Ready":
            items.append((obj(egg + "_CrackGlow"), (x, 0.0, 0.0), RZ))
        labels.append(("%s %s" % (egg, st), x))
    p = os.path.join(EVID, "art_eggs_v3_stages_%s.png" % egg)
    render3("r_stages", items, labels, p, res=(2000, 640), zc=2.0, ortho=len(names) * SP + 1.2, label_size=0.3,
            cam_center=(len(names) - 1) * SP / 2.0)
    return p


# ------------------------------------------------------------------ pedestal proposal sketch
PED_TIER = {1: 1, 2: 1, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3}
TIER_STYLE = {   # (height above the counter slab, body hex, rim hex)
    1: (0.35, "FFF6E8", "E9DCC6"),
    2: (0.65, "EDEFF3", "B8C2CF"),
    3: (0.95, "FFF4DA", "E8B23A"),
}
ACCENT = {"suburban": "5E80AE", "contemporary": "86D0F2", "cyberpunk": "FF3FC9", "victorian": "73407F",
          "artdeco": "1F8070", "medieval": "3E62C2", "japanese": "E2422F", "industrial": "DB8440"}
NOT_TODAY = "medieval"          # the sketch shows one egg absent this window


def render_pedestals():
    pitch = 4.0
    N = len(LADDER)
    slab = 0.0           # counter slab top = floor of the sketch
    items, labels = [], []
    xs = {}
    for n, egg in enumerate(LADDER):
        xs[egg] = (N - 1 - n) * pitch

    def extra(coll):
        counter = flat_material("ped_counter", "8A5A3C")
        me = box_mesh("ped_counter", N * pitch + 1.2, 2.6, 3.0, ((N - 1) * pitch / 2.0, 0.0, -1.5), counter)
        coll.objects.link(bpy.data.objects.new("ped_counter", me))
        for n, egg in enumerate(LADDER):
            tier = PED_TIER[n + 1]
            h, body, rim = TIER_STYLE[tier]
            x = xs[egg]
            mb = flat_material("ped_body_%d" % tier, body)
            mr = flat_material("ped_rim_%d" % tier, rim)
            ma = flat_material("ped_accent_" + egg, ACCENT[egg])
            parts = []
            # stepped drum: tier 1 one drum, tier 2 two steps, tier 3 three steps (gold rims)
            steps = tier
            for s in range(steps):
                r = 1.3 - 0.12 * s
                z0 = slab + h * s / steps
                hh = h / steps
                parts.append(cyl_mesh("ped_%s_%d" % (egg, s), r, hh - 0.06, z0, mb, x=x))
                parts.append(cyl_mesh("ped_%s_rim%d" % (egg, s), r + 0.04, 0.06, z0 + hh - 0.06, mr, x=x))
            # theme-coloured inset disc on top (ties the pedestal to its egg)
            parts.append(cyl_mesh("ped_%s_acc" % egg, 0.95, 0.03, slab + h, ma, x=x))
            if egg == NOT_TODAY:
                # "Not today": nest ring (torus-ish: low ring of the tier rim colour), no ghost egg
                parts.append(cyl_mesh("ped_%s_nest" % egg, 0.85, 0.22, slab + h + 0.03, mr, x=x))
                parts.append(cyl_mesh("ped_%s_nest_in" % egg, 0.62, 0.23, slab + h + 0.04, flat_material("ped_nest_in", "5A4636"), x=x))
            # tag plate on the counter front: tier-coloured frame, cream face
            tag_f = flat_material("tag_frame_%d" % tier, rim)
            tag_c = flat_material("tag_face", "FFF9EE")
            parts.append(box_mesh("tag_%s_f" % egg, 3.6, 0.1, 1.8, (x, 1.36, -1.6), tag_f))
            parts.append(box_mesh("tag_%s_c" % egg, 3.3, 0.1, 1.5, (x, 1.42, -1.6), tag_c))
            # ladder pips: n+1 small dots across the top of the plate
            for p in range(n + 1):
                px = x + (p - n / 2.0) * 0.32
                parts.append(box_mesh("pip_%s_%d" % (egg, p), 0.2, 0.08, 0.2, (px, 1.48, -0.95), tag_f))
            for me in parts:
                coll.objects.link(bpy.data.objects.new(me.name, me))

    for n, egg in enumerate(LADDER):
        tier = PED_TIER[n + 1]
        h = TIER_STYLE[tier][0]
        x = xs[egg]
        if egg != NOT_TODAY:
            items.append((obj(egg + "_Snug"), (x, 0.0, slab + h), 0.0, 0.8))
        line2 = "Not today" if egg == NOT_TODAY else "price"
        labels.append((PLAYER_NAME[egg], x, -1.35))
        labels.append((line2, x, -1.95))
    p = os.path.join(EVID, "art_eggs_v3_pedestals.png")
    render3("r_ped", items, labels, p, res=(2800, 900), elev=14.0, zc=0.6, ortho=N * pitch + 1.0,
            label_y=1.5, label_size=0.30, extra=extra, floor=False)
    return p


# ------------------------------------------------------------------ main
def tri_report():
    out = {}
    for egg in EGGS3:
        coll = bpy.data.collections["egg_" + egg]
        out[egg] = {o.name[len(egg) + 1:]: 2 * len(o.data.polygons) for o in coll.objects}
    return out


def main():
    os.makedirs(EVID, exist_ok=True)
    sc, info = v2.build()
    make_suburban_objects()
    rep = tri_report()
    for egg, r in rep.items():
        st = max(r[s] for s in ("Snug", "Crack", "Peek", "Ready"))
        print("%-13s largest stage %4d  shell %4d  total %5d  %s" % (egg, st, r["ShellTop"] + r["ShellBottom"],
                                                                    sum(r.values()), r))
    if MODE in ("all", "export"):
        export_and_convert()
    if MODE in ("all", "look"):
        render_lineup()
        render_icons()
    if MODE == "all":
        for egg in EGGS3:
            render_stages(egg)
    if MODE in ("all", "ped"):
        render_pedestals()
    if MODE in ("all", "export"):
        v2.tidy_and_save()


main()
