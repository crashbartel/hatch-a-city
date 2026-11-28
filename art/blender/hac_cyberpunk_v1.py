"""Hatch a City - Cyberpunk set v1 (shop egg #3, theme `cyberpunk`, prefix cy_). Assignment 14, docs/FREEBUILD_PASS.md
sections 1 + 4. Notes: docs/ART_CYBERPUNK.md.

  cy_noodle_bar        Neon Noodle Bar        Shop   Common     two-storey bar, open kitchen counter, round bowl sign (hero)
  cy_capsule_flat      Capsule Flat           Home   Common     three offset capsule pods on a steel frame, magenta blade sign
  cy_arcade_corner     Pixel Arcade Corner    Shop   Common     chamfered corner shop, pixel board on the roof (hero)
  cy_holo_market       Holo Market            Shop   Rare       open market hall, three stalls, big holo-board on top (hero)
  cy_stack_apartments  Stack Apartments       Home   Rare       four offset stacked blocks, magenta balcony pod (hero)
  cy_neon_garage       Neon Garage Loft       Home   Rare       garage + loft + roof pavilion, magenta hover car (hero)
  cy_data_spire        Data Spire             Home   Legendary  stacked blocks, holo-board (hero), octagonal crown + antenna
  cy_skybridge_block   Skybridge Block        Home   Legendary  two towers joined by a cyan skybridge (hero)
  cy_synth_club        Synthwave Dance Hall   Shop   Legendary  hall with a striped sunset disc (hero), speaker towers, mast
  cy_arcology_core     Arcology Biodome       Green  Mythic     garden terraces, biodome, octagonal core with a glowing core
                                                                band (hero), finned crown + tall ringed antenna

Direction (lead ruling after phase 1): about 70 % dark (indigo / charcoal / navy / slate, several dark values so the
massing reads in daylight) and 30 % accent. Slabs are dark with a bright EDGE STRIP; accents are light strips, sign
panels, window bands and antenna rings, plus ONE full-colour hero piece per building. Holo shapes are abstract only
(discs, bars, pixel squares): no text, no scripts, no logos. Neon does not glow on these textured SpecialMesh parts, so
every accent is a flat bright palette colour that reads without glow. Lit windows: pale cyan (one emissive colour).

Same pipeline as the Seaside set: the SHARED kit art/blender/hac_suburban_kit.py is imported READ-ONLY and re-pointed at
runtime (never edited): the 39 suburban palette columns are kept, cyberpunk columns are appended and written as
art/export/cyberpunk_v1/hac_cyberpunk_palette.png; mesh prefix rbxasset://HAC/cyberpunk_v1/.
Front = Blender +Y (Roblox -Z), origin bottom centre, design studs at FOOT 7.4, footprint <= 7.4. No Anim parts
(the Mythic's `cyberpunk_mythic` signature is worker 21's parametric themed effect on the whole model).

Run HEADLESS only:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_cyberpunk_v1.py -- <mode> [tag]
Modes: stats          build + stats only
       lineup [tag]   build + stats + line-up renders (iteration, no export)
       all [tag]      build, export OBJ/FBX, convert .mesh v2.00 + self-check, manifest + Luau, .blend, all renders
Plain Python 3:
  python art/blender/hac_cyberpunk_v1.py --check     re-read every .mesh and re-assert budgets / winding / UVs
"""
import os, sys, json, math

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hac_suburban_kit as K          # noqa: E402  (shared kit, read-only; re-pointed below, never edited)

THEME = "cyberpunk"
EXPORT = os.path.join(PROJ, "art", "export", "cyberpunk_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "freebuild")
BLEND = os.path.join(HERE, "hac_cyberpunk_v1.blend")
LUAU = os.path.join(PROJ, "studio", "CyberpunkManifest.luau")
BUILD_JSON = "cyberpunk_build.json"
MANIFEST = "manifest.json"
PALETTE_FILE = "hac_cyberpunk_palette.png"
MESH_PREFIX = "rbxasset://HAC/cyberpunk_v1/"
FORMAT = "hac-cyberpunk-v1/1"
SUBURBAN_REF = os.path.join(PROJ, "art", "export", "suburban_v1", "rare", "obj", "sb_foursquare.obj")

# ------------------------------------------------------------------ palette: suburban columns 0..38 + cyberpunk 39..
CYBER_COLOURS = [
    ("cy_charcoal",     "363B4E", False),   # dark value 2: main structure
    ("cy_navy",         "2F3D72", False),   # dark value 2b: main structure, blue tone
    ("cy_steel",        "6A7594", False),   # frames, mullions, posts (lighter so edges read)
    ("cy_pave",         "4D5468", False),   # lot paving
    ("cy_pave_light",   "7D86A3", False),   # paving stripes
    ("cy_glass",        "26345E", False),   # unlit glass behind the lit panes
    ("cy_cyan",         "26DDF0", False),   # accent
    ("cy_cyan_dark",    "1597BC", False),
    ("cy_magenta",      "FF4AB4", False),   # accent
    ("cy_magenta_dark", "C42D8C", False),
    ("cy_violet",       "9C6BFF", False),   # accent
    ("cy_violet_dark",  "6A45D2", False),
    ("cy_yellow",       "FFE04A", False),   # small accent shapes on the boards
    ("lit_cyan",        "A6F8FF", True),    # lit windows (stage1_lights, the one emissive colour of every building)
    ("lit_pink",        "FFA6DC", True),    # spare
    ("lit_violet",      "CDB6FF", True),    # spare
    ("cy_indigo",       "232A4E", False),   # dark value 1 (darkest): slabs, roofs, sign fields
    ("cy_slate",        "4A5578", False),   # dark value 3 (lightest dark): second massing tone
]
ACCENTS = {"cy_cyan", "cy_cyan_dark", "cy_magenta", "cy_magenta_dark", "cy_violet", "cy_violet_dark", "cy_yellow"}
GROUND = {"cy_pave", "cy_pave_light"}
BASE_COLS = 39
assert len(K.PALETTE) >= BASE_COLS and K.PALETTE[38][0] == "lit_warm"
K.PALETTE = list(K.PALETTE[:BASE_COLS]) + CYBER_COLOURS
K.PIDX = {n: i for i, (n, _, _) in enumerate(K.PALETTE)}
K.EMISSIVE = {n for n, _, e in K.PALETTE if e}
assert len(K.PALETTE) <= K.COLS and len(K.PIDX) == len(K.PALETTE)
K.PALETTE_FILE = PALETTE_FILE
K.PALETTE_PATH = os.path.join(EXPORT, PALETTE_FILE)
K.EXPORT_ROOT = EXPORT
K.MESH_PREFIX = MESH_PREFIX

BUILDINGS = [
    # id, name, family, rarity, signature, max height   (names / families: src/shared/Buildings.luau, worker 09)
    ("cy_noodle_bar", "Neon Noodle Bar", "Shop", "Common", None, 8.0),
    ("cy_capsule_flat", "Capsule Flat", "Home", "Common", None, 8.0),
    ("cy_arcade_corner", "Pixel Arcade Corner", "Shop", "Common", None, 8.0),
    ("cy_holo_market", "Holo Market", "Shop", "Rare", None, 11.0),
    ("cy_stack_apartments", "Stack Apartments", "Home", "Rare", None, 11.0),
    ("cy_neon_garage", "Neon Garage Loft", "Home", "Rare", None, 11.0),
    ("cy_data_spire", "Data Spire", "Home", "Legendary", None, 15.0),
    ("cy_skybridge_block", "Skybridge Block", "Home", "Legendary", None, 15.0),
    ("cy_synth_club", "Synthwave Dance Hall", "Shop", "Legendary", None, 15.0),
    ("cy_arcology_core", "Arcology Biodome", "Green", "Mythic", "cyberpunk_mythic", 19.0),
]
IDS = [b[0] for b in BUILDINGS]
BANDS = {"Common": (5.0, 8.0), "Rare": (8.5, 10.0), "Legendary": (12.0, 14.5), "Mythic": (17.0, 18.5)}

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
    SIDE_R = {"front": Matrix.Identity(3), "right": rot_xyz(z=-90), "left": rot_xyz(z=90), "back": rot_xyz(z=180)}

    # -------------------------------------------------------------- local helpers (cyberpunk pieces)
    def beam(b, p0, p1, w, h, mat):
        """box from p0 to p1 (any direction), cross-section w (lateral) x h"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        up = "Z" if abs(d.normalized().z) < 0.98 else "Y"
        R = d.normalized().to_track_quat("X", up).to_matrix()
        return b.box((p0 + p1) / 2, (d.length, w, h), mat, R)

    def ribbon(b, lit, side, dist, C, u0, u1, v0, v1, n, frame="cy_steel", light="lit_cyan"):
        """ribbon window: frame plate on the wall + n lit panes (gaps = mullions)"""
        R, at = facade(side, dist, C)
        b.box(at((u0 + u1) / 2, 0.03, (v0 + v1) / 2), (u1 - u0 + 0.22, 0.1, v1 - v0 + 0.22), frame, R)
        w = (u1 - u0) / n
        for i in range(n):
            lit.box(at(u0 + w * (i + 0.5), 0.1, (v0 + v1) / 2), (w - 0.13, 0.06, v1 - v0), light, R)

    def dslab(b, x0, x1, y0, y1, z0, z1, edge, out=0.15, dark="cy_indigo", eh=0.13):
        """dark overhanging slab with a bright edge strip around it (the lead's 'dark slab + bright edge')"""
        b.bounds(x0 - out, x1 + out, y0 - out, y1 + out, z0, z1, dark)
        zc = (z0 + z1) / 2
        e = out + 0.04
        b.bounds(x0 - e, x1 + e, y0 - e, y1 + e, zc - eh / 2, zc + eh / 2, edge)

    def offset_poly(pts, d):
        """outward offset of a CCW convex polygon by d (mitred)"""
        n = len(pts)
        out = []
        for i in range(n):
            p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
            e1, e2 = (p1 - p0).normalized(), (p2 - p1).normalized()
            n1, n2 = Vector((e1.y, -e1.x)), Vector((e2.y, -e2.x))
            m = n1 + n2
            out.append(tuple(p1 + m * (d / (1.0 + n1.dot(n2)))))
        return out

    def pslab(b, pts, z0, z1, edge, out=0.15, dark="cy_indigo", eh=0.13):
        b.prism(offset_poly(pts, out), z0, z1, dark)
        zc = (z0 + z1) / 2
        b.prism(offset_poly(pts, out + 0.04), zc - eh / 2, zc + eh / 2, edge)

    def edge_cbox(b, cx, cy, w, d, z0, z1, mat, edge, c=0.3, eh=0.14, at=0.2):
        b.cbox(cx, cy, w, d, z0, z1, mat, c)
        zc = z0 + at
        b.cbox(cx, cy, w + 0.09, d + 0.09, zc - eh / 2, zc + eh / 2, edge, c + 0.02)

    def disc(b, c, r, t, mat, side="front", n=8, rot=22.5):
        """flat n-gon disc standing up, facing `side`, back face at c"""
        M = Matrix.Translation(Vector(c)) @ SIDE_R[side].to_4x4() @ rot_xyz(x=-90).to_4x4()
        b.prism(K.ngon_pts(0, 0, r, n, rot), 0.0, t, mat, M)

    def holo_board(b, side, dist, C, u, v, w, h, frame="cy_magenta", field="cy_indigo", shapes=None, out=0.25,
                   brackets=True):
        """stand-off board: thick frame + inset field + BIG abstract shapes (discs / bars / squares), NO text"""
        R, at = facade(side, dist, C)
        b.box(at(u, out, v), (w, 0.16, h), frame, R)
        b.box(at(u, out + 0.06, v), (w - 0.34, 0.1, h - 0.34), field, R)
        for s in shapes or ():
            kind, su, sv, a, c, mat = s
            if kind == "disc":
                M = Matrix.Translation(at(u + su, out + 0.12, v + sv)) @ R.to_4x4() @ rot_xyz(x=-90).to_4x4()
                b.prism(K.ngon_pts(0, 0, a, 8, 22.5), 0.0, 0.07, mat, M)
            else:   # bar / square
                b.box(at(u + su, out + 0.14, v + sv), (a, 0.07, c), mat, R)
        if brackets:
            for du in (-w * 0.3, w * 0.3):
                b.box(at(u + du, out / 2, v), (0.12, out, 0.12), "cy_steel", R)

    def blade_sign(b, x, y0, y1, z0, z1, frame="cy_indigo", field="cy_charcoal",
                   dots=("cy_cyan", "cy_yellow", "cy_magenta")):
        """vertical blade sign perpendicular to the front (plane YZ at x), abstract colour blocks on both faces"""
        b.bounds(x - 0.09, x + 0.09, y0, y1, z0, z1, frame)
        b.bounds(x - 0.13, x + 0.13, y0 + 0.14, y1 - 0.14, z0 + 0.14, z1 - 0.14, field)
        n = len(dots)
        hh = (z1 - z0 - 0.4) / n
        for i, m in enumerate(dots):
            zc = z1 - 0.2 - hh * (i + 0.5)
            b.bounds(x - 0.17, x + 0.17, y0 + 0.3, y1 - 0.3, zc - hh * 0.32, zc + hh * 0.32, m)

    def antenna(b, x, y, z, h, rings=(("cy_cyan", 0.55),), tip="cy_cyan", ring_r=0.32):
        """steel mast with bright rings and a ball tip; top = z + h + 0.27"""
        b.cyl((x, y, z), 0.07, h, "cy_steel", sides=4)
        for mat, f in rings:
            b.cyl((x, y, z + h * f), ring_r, 0.08, mat, sides=8)
        b.ico((x, y, z + h + 0.12), 0.15, tip, sub=1)

    def roof_unit(b, x, y, z, w=0.6, d=0.8, h=0.45, fan="cy_cyan"):
        b.bounds(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + h, "cy_steel")
        b.cyl((x, y, z + h), min(w, d) * 0.33, 0.05, fan, sides=6)

    def lantern(b, lit, x, y, z_top, drop=0.3):
        b.box((x, y, z_top - drop / 2), (0.04, 0.04, drop), "cy_steel")
        b.box((x, y, z_top - drop - 0.03), (0.3, 0.3, 0.06), "cy_indigo")
        lit.box((x, y, z_top - drop - 0.22), (0.24, 0.24, 0.32), "lit_cyan")
        b.box((x, y, z_top - drop - 0.41), (0.3, 0.3, 0.06), "cy_indigo")

    def door(b, lit, side, dist, C, u, w=1.0, h=1.85, frame="cy_cyan", z0=G):
        R, at = facade(side, dist, C)
        b.box(at(u, 0.04, z0 + h / 2 + 0.05), (w + 0.3, 0.1, h + 0.1), frame, R)
        b.box(at(u, 0.08, z0 + h / 2), (w, 0.1, h), "cy_glass", R)
        lit.box(at(u, 0.14, z0 + h / 2 - 0.02), (w - 0.2, 0.04, h - 0.25), "lit_cyan", R)

    def plaza(b, x=0.0, y0=1.75, n=4, kerb=True):
        for i in range(n):
            y = y0 + 0.42 * i
            b.bounds(x - 0.7, x + 0.7, y, y + 0.2, G - 0.02, G + 0.03, "cy_pave_light")
        if kerb:
            for sx in (-1, 1):
                b.bounds(sx * 3.45 - 0.08, sx * 3.45 + 0.08, 1.9, 3.3, G - 0.02, G + 0.05, "cy_cyan")

    def bollard(b, x, y, z=G, h=0.6, cap="cy_cyan"):
        b.cyl((x, y, z), 0.12, h, "cy_steel", sides=6)
        b.cyl((x, y, z + h), 0.13, 0.14, cap, sides=6)

    def planter(b, x, y, w=0.9, d=0.5, z=G, edge="cy_cyan"):
        b.bounds(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + 0.4, "cy_steel")
        b.bounds(x - w / 2 + 0.05, x + w / 2 - 0.05, y - d / 2 + 0.05, y + d / 2 - 0.05, z + 0.4, z + 0.46, edge)
        K.shrub(b, x, y, z + 0.4, r=0.32, mat="hedge", u=6)

    def drone(b, c, body="cy_magenta", rotor="cy_steel"):
        x, y, z = c
        b.cbox(x, y, 0.5, 0.36, z, z + 0.18, body, c=0.08)
        b.box((x, y + 0.2, z + 0.09), (0.18, 0.05, 0.08), "cy_cyan")
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.cyl((x + sx * 0.32, y + sy * 0.22, z + 0.18), 0.15, 0.03, rotor, sides=6)

    def bench(b, x, y, w=1.1, z=G):
        b.bounds(x - w / 2, x + w / 2, y - 0.2, y + 0.2, z + 0.35, z + 0.45, "cy_slate")
        for sx in (-1, 1):
            b.bounds(x + sx * (w / 2 - 0.1) - 0.05, x + sx * (w / 2 - 0.1) + 0.05, y - 0.15, y + 0.15, z, z + 0.35,
                     "cy_steel")
        b.bounds(x - w / 2, x + w / 2, y - 0.22, y - 0.16, z + 0.45, z + 0.85, "cy_slate")

    def tree(b, x, y, z=G, h=1.6, r=0.6):
        K.small_tree(b, x, y, z, h=h, r=r)

    # ============================================================== Common 1: Neon Noodle Bar (Shop)
    def b_noodle_bar(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        plaza(base, x=1.9, y0=1.9, n=3)
        X0, X1, Y0, Y1, Z1 = -2.9, 2.9, -2.8, 0.6, 3.0
        base.bounds(X0, X1, Y0, Y1, G, Z1, "cy_charcoal")
        # open kitchen counter (pale glow) + counter with a cyan edge
        ribbon(base, lit, "front", Y1, (0, 0), -2.4, 0.7, 1.5, 2.75, 3)
        base.bounds(-2.6, 0.9, Y1, Y1 + 0.5, G, 1.3, "cy_slate")
        base.bounds(-2.7, 1.0, Y1 - 0.02, Y1 + 0.62, 1.3, 1.42, "cy_indigo")
        base.bounds(-2.72, 1.02, Y1 + 0.6, Y1 + 0.66, 1.28, 1.44, "cy_cyan")
        door(base, lit, "front", Y1, (0, 0), 1.9, w=0.8, h=1.85)
        ribbon(base, lit, "right", X1, (0, (Y0 + Y1) / 2), -1.2, 1.2, 1.2, 2.5, 2)
        # awning: dark sloped slab, magenta lip, three lanterns
        AX = -0.85
        beam(base, (AX, Y1 - 0.05, 3.05), (AX, Y1 + 1.35, 2.6), 3.7, 0.12, "cy_indigo")
        base.bounds(AX - 1.85, AX + 1.85, Y1 + 1.3, Y1 + 1.42, 2.36, 2.62, "cy_magenta")
        for x in (-2.15, -0.85, 0.45):
            lantern(base, lit, x, Y1 + 0.95, 2.72, drop=0.12)
        # upper floor
        dslab(base, X0, X1, Y0, Y1, Z1, Z1 + 0.3, "cy_magenta", out=0.1)
        UX0, UX1, UY0, UY1, UZ0, UZ1 = -2.6, 2.3, -2.6, 0.2, Z1 + 0.3, 5.4
        base.bounds(UX0, UX1, UY0, UY1, UZ0, UZ1, "cy_navy")
        ribbon(base, lit, "front", UY1, (0, 0), 0.0, 2.0, 3.95, 4.85, 2)
        ribbon(base, lit, "right", UX1, (0, (UY0 + UY1) / 2), -1.0, 1.0, 3.95, 4.85, 2)
        ribbon(base, lit, "left", -UX0, (0, (UY0 + UY1) / 2), -1.0, 1.0, 3.95, 4.85, 2)
        base.bounds(UX0 - 0.1, UX0 + 0.1, UY1 - 0.1, UY1 + 0.1, UZ0, UZ1, "cy_cyan")
        dslab(base, UX0, UX1, UY0, UY1, UZ1, UZ1 + 0.3, "cy_cyan", out=0.12)
        # HERO: round bowl sign over the front-left corner (magenta disc in an indigo ring, two violet sticks)
        SX, SY, SZ = -1.35, 0.25, 6.75
        disc(base, (SX, SY, SZ), 1.05, 0.16, "cy_indigo")
        disc(base, (SX, SY + 0.16, SZ), 0.86, 0.08, "cy_magenta")
        base.box((SX - 0.05, SY + 0.27, SZ - 0.25), (1.05, 0.06, 0.18), "cy_yellow")
        for dx in (0.12, 0.38):
            base.box((SX + dx, SY + 0.28, SZ + 0.2), (0.12, 0.05, 1.25), "cy_violet", rot_xyz(y=28))
        for dx in (-0.7, 0.7):
            base.box((SX + dx, SY - 0.1, UZ1 + 0.45), (0.12, 0.12, 0.6), "cy_steel")
        roof_unit(base, 1.2, -1.6, UZ1 + 0.3)
        antenna(base, 1.6, -0.3, UZ1 + 0.3, 1.25, rings=(("cy_cyan", 0.6),))
        # stage 2: stools, crates, bollards, planter
        for x in (-2.15, -1.35, -0.55):
            ex.cyl((x, Y1 + 0.95, G), 0.07, 0.75, "cy_steel", sides=4)
            ex.cyl((x, Y1 + 0.95, G + 0.75), 0.22, 0.1, "cy_magenta", sides=6)
        for i, (x, y) in enumerate(((3.2, -1.0), (3.2, -1.6), (3.2, -1.3))):
            ex.bounds(x - 0.25, x + 0.25, y - 0.25, y + 0.25, G + 0.5 * (i // 2), G + 0.5 * (i // 2) + 0.48,
                      ("cy_slate", "cy_steel")[i % 2])
        for x in (-3.0, 0.9, 3.0):
            bollard(ex, x, 3.2)
        planter(ex, -2.6, 2.75, edge="cy_violet")
        K.resident(res, (0.2, 2.3, G), shirt="cy_cyan", s=0.62)

    # ============================================================== Common 2: Capsule Flat (Home)
    def b_capsule_flat(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        plaza(base, x=-0.2, y0=1.9, n=3)
        CY = -0.9
        for x in (-2.55, 1.95):
            base.bounds(x - 0.13, x + 0.13, -2.43, -2.17, G, 6.55, "cy_steel")
        # ground lobby
        base.bounds(-1.7, 1.3, -2.1, 0.0, G, 1.6, "cy_charcoal")
        door(base, lit, "front", 0.0, (0, 0), -0.2, w=0.9, h=1.3)
        pods = [(-0.6, 1.7, "cy_navy", "cy_cyan"), (0.55, 3.4, "cy_slate", "cy_violet"),
                (-0.45, 5.1, "cy_navy", "cy_magenta")]
        for i, (cx, z0, body, edge) in enumerate(pods):
            edge_cbox(base, cx, CY, 3.9, 2.7, z0, z0 + 1.5, body, edge, c=0.8, at=0.16)
            yf = CY + 1.35
            disc(base, (cx - 0.75, yf, z0 + 0.8), 0.56, 0.08, "cy_steel", n=8)
            disc(lit, (cx - 0.75, yf + 0.08, z0 + 0.8), 0.43, 0.05, "lit_cyan", n=8)
            base.box((cx + 0.85, yf + 0.03, z0 + 0.8), (0.85, 0.08, 1.1), "cy_indigo")
            ribbon(base, lit, "right", cx + 1.95, (0, CY), -0.6, 0.6, z0 + 0.5, z0 + 1.1, 1)
        top = pods[-1][1] + 1.5
        base.cbox(-0.45, CY, 3.5, 2.3, top, top + 0.12, "cy_indigo", c=0.7)
        # stair tower (back right) with slit windows + walkways
        TX0, TX1, TY0, TY1, TZ = 2.25, 3.25, -3.0, -1.6, 6.35
        base.bounds(TX0, TX1, TY0, TY1, G, TZ, "cy_charcoal")
        base.bounds(TX1 - 0.1, TX1 + 0.08, TY1 - 0.1, TY1 + 0.08, G, TZ, "cy_cyan")
        for z in (1.9, 4.4):
            ribbon(base, lit, "front", TY1, ((TX0 + TX1) / 2, 0), -0.2, 0.2, z, z + 0.8, 1)
        dslab(base, TX0, TX1, TY0, TY1, TZ, TZ + 0.2, "cy_violet", out=0.08)
        for _, z0, _, _ in pods:
            base.bounds(1.4, TX0, -2.3, -1.8, z0 - 0.08, z0 + 0.04, "cy_steel")
        # HERO: magenta blade sign on the left of the stack
        blade_sign(base, -3.05, -1.4, 0.5, 2.3, 5.9, frame="cy_magenta", field="cy_indigo",
                   dots=("cy_cyan", "cy_yellow"))
        for z in (2.6, 5.5):
            base.bounds(-3.05, -2.3, -0.55, -0.4, z, z + 0.12, "cy_steel")
        # roof: water tank + antenna
        base.cyl((-1.5, -1.4, top + 0.12), 0.45, 0.6, "cy_steel", sides=8)
        base.bounds(-1.95, -1.05, -1.48, -1.32, top + 0.6, top + 0.72, "cy_cyan")
        antenna(base, 0.8, -1.2, top + 0.12, 0.95, rings=(("cy_magenta", 0.55),))
        # stage 2: scooters, planters, bollards
        for x, y in ((1.85, 1.0), (2.45, 1.0)):
            ex.bounds(x - 0.1, x + 0.1, y - 0.45, y + 0.45, G + 0.15, G + 0.3, "cy_violet")
            ex.bounds(x - 0.05, x + 0.05, y - 0.55, y - 0.25, G, G + 0.3, "cy_indigo")
            ex.box((x, y + 0.38, G + 0.55), (0.08, 0.08, 0.6), "cy_steel")
        planter(ex, -2.2, 1.5)
        bollard(ex, 3.0, 3.2)
        ex.bounds(-1.6, -1.0, -2.0, -1.6, 1.6, 1.62, "cy_cyan")
        K.resident(res, (0.75, 2.2, G), shirt="cy_magenta", s=0.62)

    # ============================================================== Common 3: Pixel Arcade Corner (Shop)
    def b_arcade_corner(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        P = [(-3.0, -3.0), (3.0, -3.0), (3.0, 0.0), (1.6, 1.4), (-3.0, 1.4)]
        base.prism(P, G, 3.0, "cy_charcoal")
        pslab(base, P, 3.0, 3.3, "cy_cyan", out=0.12)
        P2 = [(-2.7, -2.7), (2.7, -2.7), (2.7, -0.15), (1.35, 1.1), (-2.7, 1.1)]
        base.prism(P2, 3.3, 5.4, "cy_slate")
        pslab(base, P2, 5.4, 5.7, "cy_violet", out=0.14)
        # ground glow windows + corner door on the chamfer
        ribbon(base, lit, "front", 1.4, (0, 0), -2.6, 0.9, 0.6, 2.4, 3)
        ribbon(base, lit, "right", 3.0, (0, -1.5), -1.2, 1.2, 0.6, 2.4, 2)
        Rc = rot_xyz(z=-45)
        n = Rc @ Vector((0, 1, 0))
        c = Vector((2.3, 0.7, 0))
        base.box(c + n * 0.04 + Vector((0, 0, G + 1.0)), (1.5, 0.1, 2.0), "cy_cyan", Rc)
        base.box(c + n * 0.08 + Vector((0, 0, G + 0.92)), (1.15, 0.1, 1.85), "cy_glass", Rc)
        lit.box(c + n * 0.14 + Vector((0, 0, G + 0.9)), (0.95, 0.04, 1.6), "lit_cyan", Rc)
        base.box(c + n * 0.45 + Vector((0, 0, 2.35)), (1.4, 0.8, 0.12), "cy_indigo", Rc)
        base.box(c + n * 0.84 + Vector((0, 0, 2.35)), (1.4, 0.08, 0.26), "cy_magenta", Rc)
        # upper floor windows
        ribbon(base, lit, "front", 1.1, (0, 0), -2.3, 0.5, 3.95, 4.85, 3)
        ribbon(base, lit, "right", 2.7, (0, -1.45), -0.9, 0.9, 3.95, 4.85, 2)
        ribbon(base, lit, "left", 2.7, (0, -0.8), -1.4, 1.4, 3.95, 4.85, 3)
        ribbon(base, lit, "back", 2.7, (0, 0), -1.6, 1.6, 3.95, 4.85, 3)
        Rc2 = Rc
        c2 = Vector((2.05, 0.5, 0)) + n * 0.02
        base.box(c2 + Vector((0, 0, 4.4)), (0.22, 0.14, 1.9), "cy_cyan", Rc2)   # corner light strip upstairs
        # HERO: pixel board on the roof (violet frame, big pixel squares), on two legs
        BX, BY, BZ, BW, BH = -0.9, 0.45, 6.65, 3.5, 1.85
        holo_board(base, "front", BY, (0, 0), BX, BZ, BW, BH, frame="cy_violet", field="cy_indigo", out=0.0,
                   brackets=False,
                   shapes=[("sq", -1.05, 0.3, 0.42, 0.42, "cy_cyan"), ("sq", -0.6, -0.15, 0.42, 0.42, "cy_cyan"),
                           ("sq", -1.05, -0.15, 0.42, 0.42, "cy_yellow"), ("sq", 0.05, 0.3, 0.42, 0.42, "cy_magenta"),
                           ("sq", 0.5, 0.3, 0.42, 0.42, "cy_magenta"), ("sq", 0.5, -0.15, 0.42, 0.42, "cy_yellow"),
                           ("sq", 1.0, -0.15, 0.42, 0.42, "cy_cyan")])
        for dx in (-1.2, 1.2):
            base.bounds(BX + dx - 0.08, BX + dx + 0.08, BY - 0.25, BY - 0.09, 5.7, BZ - BH / 2 + 0.05, "cy_steel")
        roof_unit(base, 1.5, -1.6, 5.7)
        antenna(base, -2.0, -1.8, 5.7, 1.2, rings=(("cy_cyan", 0.6),))
        # stage 2: claw machine, bench, bollards, planter
        ex.bounds(-2.85, -2.05, 2.05, 2.75, G, G + 0.8, "cy_charcoal")
        ex.bounds(-2.8, -2.1, 2.1, 2.7, G + 0.8, G + 1.55, "glass_light")
        ex.bounds(-2.9, -2.0, 2.0, 2.8, G + 1.55, G + 1.75, "cy_magenta")
        ex.ico((-2.45, 2.4, G + 0.98), 0.14, "cy_yellow", sub=1)
        bench(ex, -0.6, 2.85)
        for x in (1.3, 3.1):
            bollard(ex, x, 3.15)
        planter(ex, 3.15, 1.75, w=0.5, d=0.8)
        K.resident(res, (1.0, 2.2, G), shirt="cy_violet", s=0.62)

    # ============================================================== Rare 1: Holo Market (Shop)
    def b_holo_market(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        base.bounds(-3.3, 3.3, -3.3, -2.7, G, 4.0, "cy_charcoal")              # back wall
        ribbon(base, lit, "front", -2.7, (0, 0), -2.8, 2.8, 2.4, 3.5, 4)
        for x in (-3.15, 0.0, 3.15):
            base.bounds(x - 0.14, x + 0.14, 1.36, 1.64, G, 4.0, "cy_steel")
        for x in (-3.15, 3.15):
            base.bounds(x - 0.14, x + 0.14, -0.84, -0.56, G, 4.0, "cy_steel")
            base.bounds(x - 0.1, x + 0.1, 1.62, 1.72, G + 0.4, 3.8, "cy_cyan")
        dslab(base, -3.3, 3.3, -3.3, 1.6, 4.0, 4.4, "cy_cyan", out=0.08)
        # stalls with dark canopies + coloured lips and colourful goods
        goods = (("cy_yellow", "hedge", "cy_magenta"), ("cy_cyan", "flower_pink", "cy_yellow"),
                 ("maple", "cy_violet", "hedge"))
        lips = ("cy_magenta", "cy_violet", "cy_cyan")
        for i, x in enumerate((-2.15, 0.0, 2.15)):
            base.bounds(x - 0.8, x + 0.8, -0.4, 0.4, G, 1.05, "cy_slate")
            base.bounds(x - 0.85, x + 0.85, -0.45, 0.45, 1.05, 1.15, "cy_indigo")
            base.bounds(x - 0.86, x + 0.86, 0.44, 0.5, 0.95, 1.15, lips[i])
            for k, m in enumerate(goods[i]):
                base.bounds(x - 0.6 + 0.42 * k, x - 0.28 + 0.42 * k, -0.25, 0.15, 1.15, 1.42, m)
            base.bounds(x - 0.06, x + 0.06, -0.5, -0.38, 1.15, 2.4, "cy_steel")
            beam(base, (x, -0.6, 2.55), (x, 0.75, 2.15), 1.75, 0.1, "cy_indigo")
            base.bounds(x - 0.88, x + 0.88, 0.7, 0.8, 1.95, 2.2, lips[i])
            lantern(base, lit, x, 1.1, 4.0, drop=0.6)
        # upper office
        OX0, OX1, OY0, OY1, OZ0, OZ1 = -2.7, 1.1, -3.0, 0.2, 4.4, 6.5
        base.bounds(OX0, OX1, OY0, OY1, OZ0, OZ1, "cy_navy")
        ribbon(base, lit, "front", OY1, (0, 0), -2.3, 0.7, 4.95, 5.95, 4)
        ribbon(base, lit, "left", -OX0, (0, (OY0 + OY1) / 2), -1.1, 1.1, 4.95, 5.95, 2)
        ribbon(base, lit, "right", OX1, (0, (OY0 + OY1) / 2), -1.1, 1.1, 4.95, 5.95, 2)
        dslab(base, OX0, OX1, OY0, OY1, OZ1, OZ1 + 0.3, "cy_violet", out=0.12)
        # HERO: big holo-board on the office roof (magenta frame, big disc + two bars)
        holo_board(base, "front", 0.05, (0, 0), -0.75, 7.85, 4.3, 2.1, frame="cy_magenta", field="cy_indigo",
                   out=0.0, brackets=False,
                   shapes=[("disc", -1.15, 0.0, 0.68, 0, "cy_cyan"), ("bar", 0.75, 0.35, 1.8, 0.42, "cy_yellow"),
                           ("bar", 0.55, -0.35, 1.4, 0.42, "cy_violet")])
        for dx in (-1.5, 1.5):
            base.bounds(-0.75 + dx - 0.09, -0.75 + dx + 0.09, -0.3, -0.12, OZ1 + 0.3, 6.95, "cy_steel")
        roof_unit(base, 2.3, -1.9, 4.4)
        antenna(base, 2.4, 0.2, 4.4, 1.6, rings=(("cy_cyan", 0.6),))
        # stage 2: crates of produce, hover cart, bollards, drone
        for i, (x, y) in enumerate(((-3.0, 2.3), (-2.45, 2.3), (-2.72, 2.3))):
            z = G if i < 2 else G + 0.5
            ex.bounds(x - 0.25, x + 0.25, y - 0.25, y + 0.25, z, z + 0.48, "cy_slate")
            ex.bounds(x - 0.2, x + 0.2, y - 0.2, y + 0.2, z + 0.48, z + 0.55, ("flower_yellow", "hedge", "maple")[i])
        ex.cbox(1.9, 2.4, 1.3, 0.75, G + 0.35, G + 0.75, "cy_violet", c=0.15)
        ex.cbox(1.9, 2.4, 1.36, 0.81, G + 0.25, G + 0.35, "cy_cyan", c=0.15)
        for x in (-1.0, 0.9, 3.1):
            bollard(ex, x, 3.25)
        drone(ex, (-0.2, 2.2, 3.2), body="cy_cyan")
        K.resident(res, (0.0, 1.0, G), shirt="cy_magenta", apron="cy_indigo", s=0.62)

    # ============================================================== Rare 2: Stack Apartments (Home)
    def b_stack_apartments(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        plaza(base, x=-1.2, y0=1.9, n=3)
        mods = [  # x0, x1, y0, y1, z0, z1, body, slab edge
            (-2.9, 1.6, -2.9, 1.0, G, 2.4, "cy_charcoal", "cy_cyan"),
            (-1.5, 2.95, -2.7, 0.5, 2.7, 4.6, "cy_navy", "cy_violet"),
            (-2.8, 1.2, -2.3, 1.15, 4.9, 6.7, "cy_slate", "cy_cyan"),
            (-1.1, 2.5, -2.7, 0.3, 7.0, 8.55, "cy_charcoal", "cy_magenta"),
        ]
        for i, (x0, x1, y0, y1, z0, z1, body, edge) in enumerate(mods):
            base.bounds(x0, x1, y0, y1, z0, z1, body)
            C = (0, (y0 + y1) / 2)
            if i == 0:
                ribbon(base, lit, "front", y1, (0, 0), 0.0, 1.3, 0.8, 1.9, 2)
                door(base, lit, "front", y1, (0, 0), -1.2, w=0.95, h=1.75)
            else:
                ribbon(base, lit, "front", y1, (0, 0), x0 + 0.35, x1 - 0.35, z0 + 0.5, z1 - 0.55, 3)
            ribbon(base, lit, "right", x1, C, -0.9, 0.9, z0 + 0.5, z1 - 0.55, 2)
            ribbon(base, lit, "left", -x0, C, -0.9, 0.9, z0 + 0.5, z1 - 0.55, 2)
            base.bounds(x0 - 0.1, x0 + 0.1, y1 - 0.1, y1 + 0.1, z0, z1, edge)
            dslab(base, x0, x1, y0, y1, z1, z1 + 0.3, edge, out=0.1)
        # door canopy
        base.bounds(-1.85, -0.55, 1.0, 1.8, 2.05, 2.17, "cy_indigo")
        base.bounds(-1.86, -0.54, 1.75, 1.83, 2.0, 2.2, "cy_cyan")
        # balconies with greens on the set-back ledges
        for x, z in ((2.25, 2.7), (-2.3, 4.9), (2.0, 7.0)):
            K.shrub(base, x, 0.0 if z != 4.9 else 0.6, z + 0.3, r=0.33, mat="hedge", u=6)
        # HERO: magenta balcony pod off the third block
        PX0, PX1, PY0, PY1, PZ0, PZ1 = 1.2, 2.75, -1.7, 0.1, 5.1, 6.45
        base.bounds(PX0, PX1, PY0, PY1, PZ0, PZ1, "cy_magenta")
        ribbon(base, lit, "front", PY1, ((PX0 + PX1) / 2, 0), -0.5, 0.5, PZ0 + 0.35, PZ1 - 0.3, 1,
               frame="cy_magenta_dark")
        ribbon(base, lit, "right", PX1, (0, (PY0 + PY1) / 2), -0.55, 0.55, PZ0 + 0.35, PZ1 - 0.3, 1,
               frame="cy_magenta_dark")
        # roof: water tank + antenna
        top = 8.85
        base.cyl((-0.3, -1.6, top), 0.45, 0.5, "cy_steel", sides=8)
        base.cyl((-0.3, -1.6, top + 0.5), 0.5, 0.08, "cy_violet", sides=8)
        antenna(base, 1.6, -1.5, top, 0.75, rings=(("cy_cyan", 0.55),))
        # stage 2: bikes, planters, bollards, bench
        for x in (0.6, 1.1):
            ex.bounds(x - 0.06, x + 0.06, 1.6, 2.5, G + 0.2, G + 0.32, "cy_cyan")
            for y in (1.65, 2.45):
                ex.bounds(x - 0.04, x + 0.04, y - 0.22, y + 0.22, G, G + 0.44, "cy_steel")
        planter(ex, -2.8, 1.6, w=0.5, d=0.8)
        planter(ex, 2.6, 1.6, edge="cy_violet")
        bench(ex, 2.4, 2.75)
        for x in (-3.1, 0.2):
            bollard(ex, x, 3.2)
        K.resident(res, (-0.3, 2.3, G), shirt="cy_cyan", s=0.62)

    # ============================================================== Rare 3: Neon Garage Loft (Home)
    def b_neon_garage(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        base.bounds(-2.8, 0.9, 1.0, 3.3, G - 0.02, G + 0.03, "cy_pave_light")    # driveway
        X0, X1, Y0, Y1, Z1 = -3.0, 3.0, -2.8, 1.0, 3.0
        base.bounds(X0, X1, Y0, Y1, G, Z1, "cy_charcoal")
        # roll door: indigo with steel slats, cyan frame
        R, at = facade("front", Y1, (0, 0))
        base.box(at(-0.95, 0.04, G + 1.15), (3.2, 0.1, 2.3), "cy_indigo", R)
        for k in range(4):
            base.box(at(-0.95, 0.1, G + 0.45 + 0.5 * k), (3.0, 0.05, 0.1), "cy_steel", R)
        for u in (-2.6, 0.7):
            base.box(at(u, 0.08, G + 1.2), (0.14, 0.12, 2.4), "cy_cyan", R)
        base.box(at(-0.95, 0.08, G + 2.42), (3.44, 0.12, 0.14), "cy_cyan", R)
        door(base, lit, "front", Y1, (0, 0), 1.9, w=0.85, h=1.8)
        ribbon(base, lit, "left", -X0, (0, (Y0 + Y1) / 2), -1.2, 1.2, 1.3, 2.4, 2)
        dslab(base, X0, X1, Y0, Y1, Z1, Z1 + 0.3, "cy_cyan", out=0.1)
        # loft
        LX0, LX1, LY0, LY1, LZ0, LZ1 = -2.6, 2.4, -2.6, 0.4, Z1 + 0.3, 6.0
        base.bounds(LX0, LX1, LY0, LY1, LZ0, LZ1, "cy_navy")
        ribbon(base, lit, "front", LY1, (0, 0), -2.2, 2.0, 3.95, 5.35, 4)
        ribbon(base, lit, "right", LX1, (0, (LY0 + LY1) / 2), -1.0, 1.0, 3.95, 5.35, 2)
        ribbon(base, lit, "left", -LX0, (0, (LY0 + LY1) / 2), -1.0, 1.0, 3.95, 5.35, 2)
        ribbon(base, lit, "back", -LY0, (0, 0), -1.5, 1.5, 3.95, 5.35, 2)
        dslab(base, LX0, LX1, LY0, LY1, LZ1, LZ1 + 0.3, "cy_magenta", out=0.1)
        # roof deck rail + pavilion
        RZ = LZ1 + 0.3
        for x in (-2.5, -1.25, 0.0, 1.25, 2.4):
            base.bounds(x - 0.05, x + 0.05, 0.38, 0.48, RZ, RZ + 0.6, "cy_steel")
        base.bounds(-2.55, 2.45, 0.37, 0.49, RZ + 0.55, RZ + 0.65, "cy_cyan")
        PX0, PX1, PY0, PY1 = -2.3, -0.4, -2.3, -0.5
        base.bounds(PX0, PX1, PY0, PY1, RZ, RZ + 1.5, "cy_slate")
        ribbon(base, lit, "front", PY1, ((PX0 + PX1) / 2, 0), -0.55, 0.55, RZ + 0.35, RZ + 1.15, 2)
        dslab(base, PX0, PX1, PY0, PY1, RZ + 1.5, RZ + 1.72, "cy_violet", out=0.12)
        antenna(base, -1.35, -1.4, RZ + 1.72, 0.8, rings=(("cy_cyan", 0.55),))
        roof_unit(base, 1.5, -1.6, RZ)
        # external stair on the right
        for k in range(9):
            y = 0.75 - 0.36 * k
            z = G + 0.15 + (Z1 + 0.3 - G) * (k + 1) / 9
            base.bounds(X1 + 0.05, X1 + 0.6, y - 0.18, y + 0.18, z - 0.1, z, "cy_steel")
        beam(base, (X1 + 0.62, 0.95, G + 0.9), (X1 + 0.62, -2.5, Z1 + 1.15), 0.06, 0.08, "cy_cyan")
        # HERO: magenta hover car on the driveway
        HX, HY = -0.95, 2.3
        for sx in (-1, 1):
            for sy in (-1, 1):
                base.cyl((HX + sx * 0.85, HY + sy * 0.4, G), 0.2, 0.3, "cy_indigo", sides=6)
        base.cbox(HX, HY, 2.75, 1.36, G + 0.3, G + 0.42, "cy_cyan", c=0.3)
        base.cbox(HX, HY, 2.6, 1.25, G + 0.42, G + 0.9, "cy_magenta", c=0.35)
        base.cbox(HX - 0.15, HY, 1.35, 0.95, G + 0.9, G + 1.35, "glass_light", c=0.3)
        base.cbox(HX - 0.15, HY, 1.2, 0.85, G + 1.35, G + 1.42, "cy_magenta", c=0.25)
        base.box((HX + 1.33, HY, G + 0.66), (0.06, 0.9, 0.14), "cy_yellow")
        # stage 2: tool cabinet, cones, planter, bollards
        ex.bounds(2.0, 2.9, 1.1, 1.5, G, G + 1.2, "cy_violet")
        ex.bounds(2.05, 2.85, 1.48, 1.52, G + 0.2, G + 1.0, "cy_indigo")
        for x, y in ((0.8, 3.15), (0.3, 3.2)):
            ex.cone((x, y, G), 0.17, 0.45, "cy_magenta", sides=6)
            ex.cyl((x, y, G), 0.22, 0.05, "cy_indigo", sides=6)
        planter(ex, 2.45, 2.6, edge="cy_magenta")
        for x in (-3.1, 3.2):
            bollard(ex, x, 3.2)
        K.resident(res, (0.75, 1.9, G), shirt="cy_violet", hat="cy_cyan", s=0.62)

    # ============================================================== Legendary 1: Data Spire (Home)
    def b_data_spire(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        plaza(base, x=0.0, y0=1.75)
        # --- podium (shop floor)
        PX0, PX1, PY0, PY1, PT = -3.1, 3.1, -3.1, 1.3, 2.45
        base.bounds(PX0, PX1, PY0, PY1, G, PT, "cy_charcoal")
        dslab(base, PX0, PX1, PY0, PY1, PT, PT + 0.35, "cy_magenta", out=0.1)
        ribbon(base, lit, "front", PY1, (0, 0), -2.75, -0.85, 0.55, 2.0, 2)
        ribbon(base, lit, "front", PY1, (0, 0), 0.85, 2.75, 0.55, 2.0, 2)
        ribbon(base, lit, "right", PX1, (0, (PY0 + PY1) / 2), -1.6, 1.6, 0.75, 2.0, 3)
        ribbon(base, lit, "left", -PX0, (0, (PY0 + PY1) / 2), -1.6, 1.6, 0.75, 2.0, 3)
        ribbon(base, lit, "back", -PY0, (0, 0), -2.4, 2.4, 0.75, 2.0, 3)
        door(base, lit, "front", PY1, (0, 0), 0.0, w=1.0, h=1.85)
        base.bounds(-1.15, 1.15, PY1, PY1 + 1.05, 2.1, 2.24, "cy_indigo")       # canopy slab
        base.bounds(-1.16, 1.16, PY1 + 0.95, PY1 + 1.07, 2.06, 2.3, "cy_cyan")   # canopy lip
        for sx in (-1, 1):
            beam(base, (sx * 1.0, PY1 + 0.95, 2.1), (sx * 1.0, PY1, 2.8), 0.08, 0.08, "cy_steel")
        # --- module A: navy block, HERO holo-board on the front left, ribbons right
        AX0, AX1, AY0, AY1, AZ0, AZ1 = -2.55, 2.15, -2.75, 0.85, PT + 0.35, 6.2
        base.bounds(AX0, AX1, AY0, AY1, AZ0, AZ1, "cy_navy")
        CA = (0, (AY0 + AY1) / 2)
        ribbon(base, lit, "front", AY1, (0, 0), 0.25, 1.75, 3.35, 4.05, 2)
        ribbon(base, lit, "front", AY1, (0, 0), 0.25, 1.75, 4.75, 5.45, 2)
        ribbon(base, lit, "right", AX1, CA, -1.4, 1.4, 3.35, 4.05, 3)
        ribbon(base, lit, "right", AX1, CA, -1.4, 1.4, 4.75, 5.45, 3)
        ribbon(base, lit, "back", -AY0, (0, 0), -1.6, 1.6, 4.0, 4.8, 3)
        ribbon(base, lit, "left", -AX0, CA, -1.2, 1.2, 4.0, 4.8, 2)
        holo_board(base, "front", AY1, (0, 0), -1.2, 4.4, 2.4, 3.0, frame="cy_magenta", field="cy_indigo",
                   shapes=[("disc", 0.0, 0.45, 0.72, 0, "cy_cyan"), ("bar", 0.0, -0.85, 1.6, 0.42, "cy_yellow")])
        for sx, sy in ((AX0, AY1), (AX1, AY1)):           # cyan corner strips
            base.bounds(sx - 0.12, sx + 0.12, sy - 0.12, sy + 0.12, AZ0, AZ1, "cy_cyan")
        dslab(base, AX0, AX1, AY0, AY1, AZ1, AZ1 + 0.32, "cy_violet", out=0.15)
        # blade sign on the LEFT corner, sticking out toward the street (dark frame, colour blocks)
        blade_sign(base, AX0 - 0.55, AY1 - 0.9, AY1 + 0.75, 2.9, 5.9)
        for z in (3.4, 5.2):
            base.bounds(AX0 - 0.5, AX0, AY1 - 0.2, AY1, z, z + 0.15, "cy_steel")
        # --- module B: slate block, dark pod with a magenta edge to the right
        BX0, BX1, BY0, BY1, BZ0, BZ1 = -1.95, 1.65, -2.35, 0.45, AZ1 + 0.32, 8.9
        base.bounds(BX0, BX1, BY0, BY1, BZ0, BZ1, "cy_slate")
        CB = (0, (BY0 + BY1) / 2)
        ribbon(base, lit, "front", BY1, (0, 0), -1.5, 1.2, 6.95, 7.5, 3)
        ribbon(base, lit, "front", BY1, (0, 0), -1.5, 1.2, 7.95, 8.5, 3)
        ribbon(base, lit, "left", -BX0, CB, -1.0, 1.0, 7.1, 8.2, 2)
        ribbon(base, lit, "back", -BY0, (0, 0), -1.2, 1.2, 7.1, 8.2, 2)
        for sx in (BX0, BX1):
            base.bounds(sx - 0.1, sx + 0.1, BY1 - 0.1, BY1 + 0.1, BZ0, BZ1, "cy_magenta")
        DX0, DX1, DY0, DY1, DZ0, DZ1 = BX1, 3.15, -1.45, 0.3, 6.85, 8.55
        base.bounds(DX0, DX1, DY0, DY1, DZ0, DZ1, "cy_charcoal")
        base.bounds(DX0, DX1 + 0.05, DY0 - 0.05, DY1 + 0.05, DZ0 + 0.5, DZ0 + 0.66, "cy_magenta")
        ribbon(base, lit, "front", DY1, ((DX0 + DX1) / 2, 0), -0.5, 0.5, DZ0 + 0.95, DZ1 - 0.25, 1)
        ribbon(base, lit, "right", DX1, (0, (DY0 + DY1) / 2), -0.5, 0.5, DZ0 + 0.95, DZ1 - 0.25, 1)
        beam(base, (DX1 - 0.15, (DY0 + DY1) / 2, DZ0), (BX1 + 0.05, (DY0 + DY1) / 2, DZ0 - 1.0), 0.16, 0.16,
             "cy_steel")
        dslab(base, BX0, BX1, BY0, BY1, BZ1, BZ1 + 0.28, "cy_cyan", out=0.12)
        antenna(base, 1.15, -1.85, BZ1 + 0.28, 1.0, rings=(("cy_magenta", 0.6),), tip="cy_magenta", ring_r=0.26)
        # --- data core: octagonal drum with cyan rings, dark halo with violet edge, spire, antenna
        CX, CY, CZ0, CZ1 = -0.2, -0.95, BZ1 + 0.28, 11.1
        base.cyl((CX, CY, CZ0), 1.42, CZ1 - CZ0, "cy_navy", sides=8, r2=1.22, rot=22.5)
        for z, r in ((CZ0 + 0.55, 1.4), (CZ0 + 1.45, 1.32)):
            base.cyl((CX, CY, z), r + 0.1, 0.18, "cy_cyan", sides=8, rot=22.5)
        for k in (1, 2, 3):
            a = math.radians(90 + 45 * (k - 2))
            n = Vector((math.cos(a), math.sin(a), 0))
            p = Vector((CX, CY, CZ0 + 1.0)) + n * 1.3
            lit.box(p + n * 0.04, (0.55, 0.06, 0.45), "lit_cyan", Matrix.Rotation(a - math.pi / 2, 3, "Z"))
        base.cyl((CX, CY, CZ1), 1.75, 0.26, "cy_indigo", sides=8, rot=22.5)                # halo deck
        base.cyl((CX, CY, CZ1 + 0.08), 1.8, 0.1, "cy_violet", sides=8, rot=22.5)          # its edge strip
        base.cyl((CX, CY, CZ1 + 0.26), 1.0, 0.35, "cy_charcoal", sides=8, rot=22.5)
        SZ0, SH = CZ1 + 0.61, 1.5
        bm = base.bm
        ring = [bm.verts.new((CX + x, CY + y, SZ0)) for x, y in K.ngon_pts(0, 0, 0.95, 8, 22.5)]
        apex = bm.verts.new((CX, CY, SZ0 + SH))
        base._face(list(reversed(ring)), "cy_indigo")
        for i in range(8):
            base._face((ring[i], ring[(i + 1) % 8], apex), ("cy_indigo", "cy_violet")[i % 2])
        AZ = SZ0 + SH - 0.3
        base.cyl((CX, CY, AZ), 0.07, 1.15, "cy_steel", sides=4)
        base.cyl((CX, CY, AZ + 0.55), 0.42, 0.08, "cy_cyan", sides=8)
        base.ico((CX, CY, AZ + 1.15), 0.2, "cy_cyan", sub=1)
        for x, y in ((2.65, -0.4), (2.65, -1.6)):
            roof_unit(base, x, y, PT + 0.35)
        # --- stage 2: bollards, planters, vending kiosk, hover drone
        for x in (-2.9, -1.6, 1.6, 2.9):
            bollard(ex, x, 3.15)
        planter(ex, -2.2, 1.85)
        planter(ex, 2.25, 1.85)
        ex.bounds(-3.3, -2.6, 2.4, 2.95, G, G + 1.3, "cy_charcoal")
        ex.bounds(-3.15, -2.75, 2.94, 2.99, G + 0.6, G + 1.15, "cy_cyan")
        ex.bounds(-3.35, -2.55, 2.35, 3.0, G + 1.3, G + 1.4, "cy_magenta")
        drone(ex, (1.9, 2.6, 3.3))
        K.resident(res, (0.9, 2.45, G), shirt="cy_violet", s=0.62)

    # ============================================================== Legendary 2: Skybridge Block (Home)
    def b_skybridge_block(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        plaza(base, x=0.1, y0=1.9, n=3)
        # left tower (tall, navy)
        LX0, LX1, LY0, LY1, LZ = -3.4, -1.0, -3.1, 1.1, 12.3
        base.bounds(LX0, LX1, LY0, LY1, G, LZ, "cy_navy")
        CL = ((LX0 + LX1) / 2, 0)
        for z in (1.1, 2.5, 4.9, 6.2, 7.5, 9.7, 11.0):
            ribbon(base, lit, "front", LY1, CL, -0.85, 0.85, z, z + 0.75, 2)
        for z in (1.1, 4.9, 7.5, 9.7):
            ribbon(base, lit, "left", -LX0, (0, (LY0 + LY1) / 2), -1.4, 1.4, z, z + 0.75, 3)
            ribbon(base, lit, "back", -LY0, CL, -0.8, 0.8, z, z + 0.75, 2)
        for z in (3.8, 8.75):
            dslab(base, LX0, LX1, LY0, LY1, z, z + 0.3, "cy_cyan", out=0.1)
        base.bounds(LX0 - 0.1, LX0 + 0.1, LY1 - 0.1, LY1 + 0.1, G, LZ, "cy_cyan")
        dslab(base, LX0, LX1, LY0, LY1, LZ, LZ + 0.3, "cy_violet", out=0.12)
        antenna(base, -2.6, -1.6, LZ + 0.3, 1.1, rings=(("cy_cyan", 0.45), ("cy_magenta", 0.8)))
        roof_unit(base, -1.7, 0.2, LZ + 0.3)
        # right tower (shorter, charcoal)
        RX0, RX1, RY0, RY1, RZ = 1.25, 3.4, -2.5, 1.3, 9.4
        base.bounds(RX0, RX1, RY0, RY1, G, RZ, "cy_charcoal")
        CR = ((RX0 + RX1) / 2, 0)
        for z in (1.1, 2.5, 4.6, 5.9, 7.9):
            ribbon(base, lit, "front", RY1, CR, -0.75, 0.75, z, z + 0.75, 2)
        for z in (1.1, 4.6, 7.9):
            ribbon(base, lit, "right", RX1, (0, (RY0 + RY1) / 2), -1.3, 1.3, z, z + 0.75, 3)
            ribbon(base, lit, "back", -RY0, CR, -0.7, 0.7, z, z + 0.75, 2)
        for z in (3.6, 6.95):
            dslab(base, RX0, RX1, RY0, RY1, z, z + 0.3, "cy_magenta", out=0.1)
        base.bounds(RX1 - 0.1, RX1 + 0.1, RY1 - 0.1, RY1 + 0.1, G, RZ, "cy_magenta")
        dslab(base, RX0, RX1, RY0, RY1, RZ, RZ + 0.3, "cy_cyan", out=0.12)
        roof_unit(base, 2.3, -1.3, RZ + 0.3, fan="cy_violet")
        antenna(base, 2.8, 0.4, RZ + 0.3, 0.9, rings=(("cy_violet", 0.6),), tip="cy_violet", ring_r=0.25)
        # HERO: the cyan skybridge (cyan frame beams, lit glass band), plus a dark lower walkway
        BZ0, BZ1, BY0, BY1 = 7.0, 8.3, -1.3, 0.5
        base.bounds(LX1, RX0, BY0, BY1, BZ0 + 0.2, BZ1 - 0.2, "cy_cyan_dark")
        base.bounds(LX1, RX0, BY0 - 0.1, BY1 + 0.1, BZ0, BZ0 + 0.22, "cy_cyan")
        base.bounds(LX1, RX0, BY0 - 0.1, BY1 + 0.1, BZ1 - 0.22, BZ1, "cy_cyan")
        ribbon(base, lit, "front", BY1, ((LX1 + RX0) / 2, 0), -0.95, 0.95, BZ0 + 0.35, BZ1 - 0.35, 3, frame="cy_cyan")
        ribbon(base, lit, "back", -BY0, ((LX1 + RX0) / 2, 0), -0.95, 0.95, BZ0 + 0.35, BZ1 - 0.35, 3, frame="cy_cyan")
        base.bounds(LX1, RX0, -1.0, 0.2, 3.85, 4.0, "cy_steel")
        for x in (-0.5, 0.15, 0.8):
            base.bounds(x - 0.04, x + 0.04, 0.12, 0.2, 4.0, 4.5, "cy_steel")
        base.bounds(LX1, RX0, 0.12, 0.2, 4.45, 4.55, "cy_steel")
        # ground lobby between the towers
        base.bounds(LX1, RX0, -2.4, 0.6, G, 2.4, "cy_slate")
        door(base, lit, "front", 0.6, (0, 0), 0.12, w=1.4, h=1.85)
        dslab(base, LX1, RX0, -2.4, 0.6, 2.4, 2.6, "cy_cyan", out=0.0)
        base.bounds(-0.85, 1.1, 0.6, 1.6, 2.2, 2.32, "cy_indigo")
        base.bounds(-0.86, 1.11, 1.55, 1.63, 2.15, 2.37, "cy_cyan")
        # stage 2: planters, bench, bollards, drone
        planter(ex, -2.3, 1.85, w=1.3)
        planter(ex, 2.4, 2.0, w=1.3, edge="cy_magenta")
        bench(ex, -2.3, 2.85)
        for x in (-0.9, 1.1, 3.1):
            bollard(ex, x, 3.2)
        drone(ex, (0.15, 1.2, 5.6), body="cy_violet")
        K.resident(res, (0.9, 2.3, G), shirt="cy_magenta", s=0.62)

    # ============================================================== Legendary 3: Synthwave Dance Hall (Shop)
    def b_synth_club(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        plaza(base, x=0.0, y0=2.2, n=3, kerb=False)
        HX0, HX1, HY0, HY1, HZ = -3.0, 3.0, -3.0, 0.8, 5.0
        base.bounds(HX0, HX1, HY0, HY1, G, HZ, "cy_charcoal")
        # HERO: striped sunset disc over the entrance (half disc in horizontal stripes)
        R0, ZC = 2.35, 2.55
        cols = ("cy_magenta", "cy_magenta", "cy_magenta_dark", "cy_violet", "cy_violet")
        for i in range(5):
            za, zb = ZC + 0.47 * i, ZC + 0.47 * i + 0.38
            zm = (za + zb) / 2 - ZC
            hw = math.sqrt(max(0.05, R0 * R0 - zm * zm))
            base.bounds(-hw, hw, HY1, HY1 + 0.14, za, zb, cols[i])
        base.bounds(-R0 - 0.1, R0 + 0.1, HY1, HY1 + 0.18, ZC - 0.2, ZC - 0.04, "cy_cyan")
        door(base, lit, "front", HY1, (0, 0), 0.0, w=1.3, h=1.85)
        base.bounds(-1.1, 1.1, HY1, HY1 + 1.1, 2.15, 2.28, "cy_indigo")
        base.bounds(-1.11, 1.11, HY1 + 1.02, HY1 + 1.1, 2.1, 2.33, "cy_cyan")
        ribbon(base, lit, "right", HX1, (0, (HY0 + HY1) / 2), -1.5, 1.5, 1.0, 1.9, 3)
        ribbon(base, lit, "left", -HX0, (0, (HY0 + HY1) / 2), -1.5, 1.5, 1.0, 1.9, 3)
        ribbon(base, lit, "right", HX1, (0, (HY0 + HY1) / 2), -1.5, 1.5, 3.0, 3.9, 3)
        ribbon(base, lit, "left", -HX0, (0, (HY0 + HY1) / 2), -1.5, 1.5, 3.0, 3.9, 3)
        ribbon(base, lit, "back", -HY0, (0, 0), -2.2, 2.2, 1.0, 1.9, 3)
        dslab(base, HX0, HX1, HY0, HY1, HZ, HZ + 0.3, "cy_magenta", out=0.12)
        # speaker towers at the front corners
        for sx in (-1, 1):
            x, y = sx * 2.75, 1.25
            base.cyl((x, y, G), 0.55, 4.3, "cy_indigo", sides=8, rot=22.5)
            for z in (1.6, 3.2):
                base.cyl((x, y, z), 0.6, 0.12, "cy_cyan", sides=8, rot=22.5)
            for z in (0.9, 2.4, 3.8):
                disc(base, (x, y + 0.45, z), 0.36, 0.08, "cy_steel")
                disc(base, (x, y + 0.53, z), 0.17, 0.04, "cy_charcoal")
            base.cyl((x, y, G + 4.3), 0.62, 0.12, "cy_violet", sides=8, rot=22.5)
        # upper tiers
        UX0, UX1, UY0, UY1, UZ0, UZ1 = -2.5, 2.5, -2.6, 0.2, HZ + 0.3, 7.9
        base.bounds(UX0, UX1, UY0, UY1, UZ0, UZ1, "cy_navy")
        ribbon(base, lit, "front", UY1, (0, 0), -2.1, 2.1, 5.95, 7.25, 4)
        ribbon(base, lit, "right", UX1, (0, (UY0 + UY1) / 2), -1.0, 1.0, 5.95, 7.25, 2)
        ribbon(base, lit, "left", -UX0, (0, (UY0 + UY1) / 2), -1.0, 1.0, 5.95, 7.25, 2)
        dslab(base, UX0, UX1, UY0, UY1, UZ1, UZ1 + 0.3, "cy_violet", out=0.12)
        TX0, TX1, TY0, TY1, TZ0, TZ1 = -1.5, 1.5, -2.2, -0.3, UZ1 + 0.3, 9.7
        base.bounds(TX0, TX1, TY0, TY1, TZ0, TZ1, "cy_slate")
        ribbon(base, lit, "front", TY1, (0, 0), -1.1, 1.1, 8.55, 9.25, 3)
        dslab(base, TX0, TX1, TY0, TY1, TZ1, TZ1 + 0.28, "cy_cyan", out=0.12)
        antenna(base, 0.0, -1.25, TZ1 + 0.28, 2.1, rings=(("cy_magenta", 0.35), ("cy_cyan", 0.7)), ring_r=0.42)
        roof_unit(base, 1.95, -1.9, UZ1 + 0.3)
        # stage 2: rope queue, bollards, planters
        for x in (-1.8, -0.9, 0.9, 1.8):
            ex.cyl((x, 2.6, G), 0.07, 0.7, "cy_steel", sides=4)
            ex.ico((x, 2.6, G + 0.75), 0.1, "cy_cyan", sub=1)
        for x0, x1 in ((-1.8, -0.9), (0.9, 1.8)):
            ex.bounds(x0, x1, 2.57, 2.63, G + 0.52, G + 0.6, "cy_magenta")
        planter(ex, -2.75, 2.55, w=0.6, d=0.8)
        planter(ex, 2.75, 2.55, w=0.6, d=0.8, edge="cy_violet")
        for x in (-1.3, 1.3):
            bollard(ex, x, 3.3)
        K.resident(res, (-0.4, 2.15, G), shirt="cy_cyan", s=0.62)

    # ============================================================== Mythic: Arcology Biodome (Green)
    def b_arcology_core(S):
        base, lit, ex, res = S.std()
        K.lot(base, mat="cy_pave")
        # terrace 1 (wide base)
        base.cbox(0, -0.5, 7.0, 6.0, G, 2.5, "cy_charcoal", c=0.6)
        ribbon(base, lit, "front", 2.5, (0, 0), -2.9, -1.1, 0.7, 1.9, 2)
        ribbon(base, lit, "front", 2.5, (0, 0), 1.1, 2.9, 0.7, 1.9, 2)
        ribbon(base, lit, "right", 3.5, (0, -0.5), -2.0, 2.0, 0.7, 1.9, 3)
        ribbon(base, lit, "left", 3.5, (0, -0.5), -2.0, 2.0, 0.7, 1.9, 3)
        ribbon(base, lit, "back", 3.5, (0, 0), -2.2, 2.2, 0.7, 1.9, 3)
        door(base, lit, "front", 2.5, (0, 0), 0.0, w=1.3, h=1.8)
        base.cbox(0, -0.5, 7.1, 6.1, 2.5, 2.8, "cy_indigo", c=0.62)
        base.cbox(0, -0.5, 7.2, 6.2, 2.6, 2.72, "cy_cyan", c=0.64)
        # terrace 2
        base.cbox(0, -1.25, 5.4, 4.3, 2.8, 5.5, "cy_navy", c=0.5)
        ribbon(base, lit, "front", 0.9, (0, 0), -2.2, -0.9, 3.4, 4.8, 2)
        ribbon(base, lit, "front", 0.9, (0, 0), 0.9, 2.2, 3.4, 4.8, 2)
        ribbon(base, lit, "right", 2.7, (0, -1.25), -1.4, 1.4, 3.4, 4.8, 2)
        ribbon(base, lit, "left", 2.7, (0, -1.25), -1.4, 1.4, 3.4, 4.8, 2)
        base.cbox(0, -1.25, 5.5, 4.4, 5.5, 5.8, "cy_indigo", c=0.52)
        base.cbox(0, -1.25, 5.6, 4.5, 5.6, 5.72, "cy_violet", c=0.54)
        # gardens: hedges along the terrace edges, trees, the BIODOME on the front right of terrace 1
        K.hedge(base, -3.2, -0.6, 2.0, 2.4, z=2.8, h=0.4)
        K.hedge(base, -3.3, -2.9, -2.8, 1.6, z=2.8, h=0.4)
        K.hedge(base, 2.9, 3.3, -2.8, 0.2, z=2.8, h=0.4)
        tree(base, -1.6, 1.55, z=2.8, h=1.5, r=0.55)
        tree(base, -2.85, 1.4, z=2.8, h=1.2, r=0.45)
        base.cyl((1.85, 1.55, 2.8), 1.25, 0.18, "cy_cyan", sides=10)
        base.sphere((1.85, 1.55, 2.98), 1.12, "glass_light", u=10, vseg=6)
        for a in (0, 60, 120):
            R = rot_xyz(z=a)
            base.box(Vector((1.85, 1.55, 2.98)), (2.3, 0.07, 0.07), "cy_steel", R @ rot_xyz(y=0))
        base.cone((1.85, 1.55, 4.05), 0.12, 0.35, "cy_cyan", sides=4)
        K.hedge(base, -2.3, 2.3, -3.3, -2.9, z=5.8, h=0.35)
        tree(base, -2.05, 0.35, z=5.8, h=1.4, r=0.55)
        tree(base, 2.0, 0.4, z=5.8, h=1.3, r=0.5)
        tree(base, 2.0, -2.9, z=5.8, h=1.2, r=0.45)
        # the core: octagonal tower, HERO glowing core band, cantilever pods
        CX, CY, Z0, Z1 = 0.0, -1.25, 5.8, 14.1
        base.cyl((CX, CY, Z0), 1.9, 3.2, "cy_slate", sides=8, rot=22.5, r2=1.8)
        KB0, KB1 = Z0 + 3.2, Z0 + 4.9
        base.cyl((CX, CY, KB0), 2.0, KB1 - KB0, "cy_cyan_dark", sides=8, rot=22.5)
        base.cyl((CX, CY, KB0 - 0.05), 2.12, 0.22, "cy_cyan", sides=8, rot=22.5)
        base.cyl((CX, CY, KB1 - 0.17), 2.12, 0.22, "cy_cyan", sides=8, rot=22.5)
        for k in range(8):
            a = math.radians(45 * k)
            n = Vector((math.cos(a), math.sin(a), 0))
            p = Vector((CX, CY, (KB0 + KB1) / 2)) + n * (2.0 * math.cos(math.pi / 8))
            lit.box(p + n * 0.04, (1.15, 0.06, 1.05), "lit_cyan", Matrix.Rotation(a - math.pi / 2, 3, "Z"))
        base.cyl((CX, CY, KB1), 1.75, Z1 - KB1, "cy_charcoal", sides=8, rot=22.5, r2=1.5)
        for z in (11.4, 12.9):
            base.cyl((CX, CY, z), 1.72 - 0.1 * (z - 11.4), 0.13, "cy_violet", sides=8, rot=22.5)
        for z in (6.4, 7.7, 11.8, 13.2):
            r = 1.85 if z < 9 else 1.62 - 0.07 * (z - 11.8)
            for k in (-1, 0, 1):
                a = math.radians(90 + 45 * k)
                n = Vector((math.cos(a), math.sin(a), 0))
                p = Vector((CX, CY, z + 0.3)) + n * (r * math.cos(math.pi / 8))
                lit.box(p + n * 0.04, (0.6, 0.06, 0.5), "lit_cyan", Matrix.Rotation(a - math.pi / 2, 3, "Z"))
        # pods
        for (px0, px1, z0, edge) in ((-3.25, -1.55, 7.0, "cy_magenta"), (1.45, 3.0, 11.6, "cy_cyan")):
            base.bounds(px0, px1, -2.1, -0.5, z0, z0 + 1.2, "cy_navy")
            base.bounds(px0 - 0.05, px1 + 0.05, -2.15, -0.45, z0 + 0.15, z0 + 0.3, edge)
            ribbon(base, lit, "front", -0.5, ((px0 + px1) / 2, 0), -0.5, 0.5, z0 + 0.45, z0 + 1.0, 2)
        # crown: dark halo deck with violet edge, four fins, cone, ringed antenna
        base.cyl((CX, CY, Z1), 2.35, 0.3, "cy_indigo", sides=8, rot=22.5)
        base.cyl((CX, CY, Z1 + 0.09), 2.42, 0.12, "cy_violet", sides=8, rot=22.5)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            d = Vector((math.cos(a), math.sin(a), 0))
            p0 = Vector((CX, CY, Z1 + 0.3)) + d * 1.9
            p1 = Vector((CX, CY, Z1 + 2.5)) + d * 0.75
            beam(base, p0, p1, 0.5, 0.2, "cy_indigo")
            base.ico(p1 + Vector((0, 0, 0.1)), 0.17, "cy_magenta", sub=1)
        base.cyl((CX, CY, Z1 + 0.3), 1.25, 1.5, "cy_navy", sides=8, rot=22.5, r2=0.65)
        base.cyl((CX, CY, Z1 + 1.0), 1.0, 0.14, "cy_cyan", sides=8, rot=22.5)
        antenna(base, CX, CY, Z1 + 1.8, 2.1, rings=(("cy_cyan", 0.25), ("cy_magenta", 0.55), ("cy_violet", 0.82)),
                ring_r=0.5)
        # stage 2: benches, bollards, planters, drones
        bench(ex, -2.2, 3.0)
        bench(ex, 2.2, 3.0)
        for x in (-1.0, 1.0):
            bollard(ex, x, 3.25)
        planter(ex, -3.15, 2.85, w=0.5, d=0.6)
        planter(ex, 3.15, 2.85, w=0.5, d=0.6, edge="cy_magenta")
        drone(ex, (2.6, -0.2, 9.6))
        drone(ex, (-2.5, 0.4, 12.2), body="cy_cyan")
        K.resident(res, (0.9, 2.95, G), shirt="cy_violet", s=0.62)

    BUILD_FN = {
        "cy_noodle_bar": b_noodle_bar, "cy_capsule_flat": b_capsule_flat, "cy_arcade_corner": b_arcade_corner,
        "cy_holo_market": b_holo_market, "cy_stack_apartments": b_stack_apartments, "cy_neon_garage": b_neon_garage,
        "cy_data_spire": b_data_spire, "cy_skybridge_block": b_skybridge_block, "cy_synth_club": b_synth_club,
        "cy_arcology_core": b_arcology_core,
    }

    # -------------------------------------------------------------- build / stats
    def build():
        return K.build_buildings("hac_cyberpunk", BUILDINGS, BUILD_FN, palette_path=K.PALETTE_PATH)

    def accent_share(info, bid):
        """share of the Base surface area (ground paving excluded, lit panes are a separate object) painted in an
        accent colour; the lead asked for about 30 %"""
        acc = tot = 0.0
        for ob, meta in info[bid]:
            if meta["group"] != "Base":
                continue
            me = ob.data
            for p in me.polygons:
                nm = me.materials[p.material_index].name
                if nm in GROUND:
                    continue
                tot += p.area
                if nm in ACCENTS:
                    acc += p.area
        return round(acc / tot, 3) if tot else 0.0

    def stats(info):
        st, ok = K.building_stats(info, BUILDINGS, tag=THEME, verbose=False)
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            lo, hi = BANDS[rar]
            h = st[bid]["height"]
            st[bid]["band"] = [lo, hi]
            st[bid]["inBand"] = lo <= h <= hi
            st[bid]["accent"] = accent_share(info, bid)
            print("[cyberpunk] %-20s %-9s tris %4d/%4d height %5.2f band %.1f-%.1f %-11s foot %s accent %2d%% %s" % (
                bid, rar, st[bid]["tris"], st[bid]["budget"], h, lo, hi, "in band" if lo <= h <= hi else "OUT OF BAND",
                st[bid]["footprint"], round(st[bid]["accent"] * 100), "OK" if st[bid]["ok"] else "OVER"))
            ok = ok and st[bid]["inBand"]
        return st, ok

    # -------------------------------------------------------------- reference: sb_foursquare from its exported OBJ
    def import_reference(bid="sb_foursquare", path=SUBURBAN_REF):
        """read-only import of a suburban building (Roblox-axes OBJ back to Blender axes) into collection `bid`,
        tagged like the kit's own objects so K.place_copy works; colours remapped to this file's palette materials
        (columns 0..38 are the unchanged suburban ones)"""
        if bid in bpy.data.collections:
            return
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new(bid)
        bpy.context.scene.collection.children.link(coll)
        for ob in new:
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
            # the importer puts the axis conversion in the object rotation; K.place_copy resets rotation, so bake it
            ob.data.transform(ob.matrix_basis)
            ob.matrix_basis = Matrix.Identity(4)
            ob["hac_group"] = ob.name[len(bid) + 1:].split(".")[0]
            ob["hac_rest_loc"] = list(ob.location)
            for slot in ob.material_slots:
                nm = slot.material.name.split(".")[0] if slot.material else ""
                if nm in bpy.data.materials and nm in K.PIDX:
                    slot.material = bpy.data.materials[nm]

    # -------------------------------------------------------------- renders
    ELEV, RZ = 28.0, 32.0

    def lineup_entries(with_ref=True):
        e = [("sb_foursquare", "Foursquare\n(suburban Rare)")] if with_ref else []
        return e + [(bid, "%s\n%s" % (name, rar)) for bid, name, fam, rar, sig, hmax in BUILDINGS]

    def lineup(path, entries, include=None, silhouette=False, res=(5000, 1900), spacing=9.6):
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
            K.label(sc, text, x, 8.4, ELEV, 0.74, z=2.1)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, 10.2, ELEV, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        return path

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

    def closeups(bids, path, st, elev=26.0, az=-32.0, res=(900, 1100), include=None):
        tmp = []
        for i, bid in enumerate(bids):
            h = st[bid]["height"]
            sc = K.new_render_scene("render_close", res)
            K.tile(sc, 0, 0, 0)
            K.place_copy(sc, bid, 0, 0, 0, include)
            K.persp_camera(sc, (0, 0, h * 0.45), 11.0 + h * 1.25, elev, az, lens=50)
            p = os.path.splitext(path)[0] + "_tmp%d.png" % i
            K.do_render(sc, p)
            bpy.data.scenes.remove(sc)
            tmp.append(p)
        return stitch(tmp, path)

    def plot_view(path, res=(1800, 1400)):
        """the ten on a 5 x 2 block of 8-stud cells, high 3/4 perspective like the game camera"""
        sc = K.new_render_scene("render_plot", res)
        for i, bid in enumerate(IDS):
            cxi, cyi = i % 5, i // 5
            x, y = (2.0 - cxi) * 8.0, (0.5 - cyi) * 8.0
            K.tile(sc, x, y, 0)
            K.place_copy(sc, bid, x, y, 0)
        K.persp_camera(sc, (0, 0, 4.0), 70.0, 50.0, -20.0, lens=40)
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

    def renders(tag, st, full=True):
        import_reference()
        ent = lineup_entries()
        p = os.path.join(EVID, "art_cyberpunk_%s.png" % tag)
        lineup(p, ent)
        K.greyscale_copy(p, os.path.join(EVID, "art_cyberpunk_%s_grey.png" % tag))
        downscale(p, os.path.join(EVID, "art_cyberpunk_%s_800.png" % tag), 800)
        lineup(os.path.join(EVID, "art_cyberpunk_%s_silhouette.png" % tag), ent, silhouette=True)
        out = {"lineup": p}
        if full:
            lineup(os.path.join(EVID, "art_cyberpunk_%s_0stars.png" % tag), ent, include={"Base"})
            out["close_a"] = closeups(IDS[:5], os.path.join(EVID, "art_cyberpunk_%s_close_a.png" % tag), st)
            out["close_b"] = closeups(IDS[5:], os.path.join(EVID, "art_cyberpunk_%s_close_b.png" % tag), st)
            out["back"] = closeups(IDS, os.path.join(EVID, "art_cyberpunk_%s_backs.png" % tag), st, az=150.0,
                                   res=(560, 800))
            out["plot"] = plot_view(os.path.join(EVID, "art_cyberpunk_%s_plotview.png" % tag))
        return out

    def main(mode, arg=None):
        sc, info = build()
        st, ok = stats(info)
        result = {"ok": ok, "stats": {b: {k: st[b][k] for k in ("tris", "height", "footprint", "parts", "ok",
                                                                 "inBand", "accent")} for b in st}}
        if mode == "stats":
            return result
        if mode == "lineup":
            result["renders"] = renders(arg or "iter", st, full=True)
            return result
        assert ok, "a building is over budget / envelope / band"
        K.export_set(sc, BUILDINGS, info, EXPORT, BUILD_JSON, "art/blender/hac_cyberpunk_v1.py")
        convert()
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)
        result["renders"] = renders(arg or "final", st, full=True)
        return result


# ================================================================== converter + manifest (Blender AND plain Python)
SIG_NOTE = ("themed signature `cyberpunk_mythic` (worker 21, one parametric themed effect on the whole model): NO Anim "
            "parts on purpose.")


def convert():
    """kit converter (.mesh v2.00, 36-byte vertices + UVs, every file self-checked) then the cyberpunk manifest +
    studio/CyberpunkManifest.luau"""
    K.convert_set(EXPORT, BUILD_JSON, MANIFEST, theme_note=THEME)
    p = os.path.join(EXPORT, MANIFEST)
    m = json.load(open(p, encoding="utf-8"))
    m["format"] = FORMAT
    m["theme"] = THEME
    m["generator"] = m["generator"].replace("art/blender/hac_suburban_kit.py",
                                            "art/blender/hac_suburban_kit.py (read-only, re-pointed)")
    m["copy"] = ("art/export/cyberpunk_v1/rbxmesh/*.mesh + art/export/cyberpunk_v1/" + PALETTE_FILE
                 + " into <Studio content>/HAC/cyberpunk_v1/ (one flat folder)")
    m["order"] = IDS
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
        fh.write("-- Generated by art/blender/hac_cyberpunk_v1.py (mode all) from art/export/cyberpunk_v1/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    check()
    return m


def check():
    """re-read every .mesh listed in the manifest (kit check: faces, 36-byte vertices, positive volume, UV columns ==
    colours, budget, parts) + envelope, height band, four parts, palette file present, Luau manifest in sync"""
    n = K.check_manifest(EXPORT, MANIFEST)
    m = json.load(open(os.path.join(EXPORT, MANIFEST), encoding="utf-8"))
    assert m["format"] == FORMAT and set(m["buildings"]) == set(IDS), "manifest ids"
    for bid, name, fam, rar, sig, hmax in BUILDINGS:
        b = m["buildings"][bid]
        lo, hi = b["bbox"]
        assert b["rarity"] == rar and b["family"] == fam and b.get("signature") == sig and b["name"] == name, bid
        assert hi[1] <= hmax + 1e-3 and lo[1] >= -1e-3, (bid, "height")
        blo, bhi = BANDS[rar]
        assert blo - 1e-3 <= hi[1] <= bhi + 1e-3, (bid, "height band", hi[1], BANDS[rar])
        assert max(abs(lo[0]), abs(hi[0]), abs(lo[2]), abs(hi[2])) * 2 <= K.FOOT + 1e-3, (bid, "footprint")
        assert set(o["group"] for o in b["objects"].values()) == {"Base", "stage1_lights", "stage2_extras",
                                                                   "stage3_resident"}, (bid, "parts")
        assert all(o["colours"] == ["lit_cyan"] for o in b["objects"].values() if o["group"] == "stage1_lights"), bid
        print("  %-20s %-9s height %5.2f / %4.1f  band %s" % (bid, rar, hi[1], hmax, BANDS[rar]))
    assert os.path.exists(os.path.join(EXPORT, PALETTE_FILE))
    luau = open(LUAU, encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "studio/CyberpunkManifest.luau out of sync with manifest.json"
    print("[cyberpunk] check OK: %d meshes, manifest + Luau in sync" % n)
    return n


if IN_BLENDER:
    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if __name__ == "__main__":
        MODE = _argv[0] if _argv else "all"
        RESULT = main(MODE, _argv[1] if len(_argv) > 1 else None)
        print("[cyberpunk] RESULT", json.dumps(RESULT, default=str))
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        else:
            print(__doc__)
