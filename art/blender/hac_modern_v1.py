"""Hatch a City - Modern building set v1 (worker T6). Contract: docs/THEMES_PASS.md sections 2, 3, 8.

Procedural generator for the eight `md_*` buildings, built from a small reusable kit (chamfered wall volumes, pitched /
flat roofs with parapets, window bands and grids, balconies, glass corners, canopies, awnings, roof gardens, trees,
stacked floor modules, tower crowns). Cozy, toy-like, warm saturated colours; front = Blender +Y; 1 unit = 1 stud;
origin = bottom centre of the footprint.

Run HEADLESS (never through a live Blender session: build() wipes the scene of the dedicated file):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_modern_v1.py -- all
Modes (after "--"): lineup (build + line-up render only, phase 1), all (build, motions, export, convert, renders,
save .blend). Outside Blender (plain Python 3): `python art/blender/hac_modern_v1.py --check` re-reads every .mesh
listed in art/export/modern_v1/manifest.json and re-asserts counts and budgets.

Outputs (all owned by T6):
  art/blender/hac_modern_v1.blend                         scene `hac_modern` (one collection per building) + actions
  art/export/modern_v1/hac_modern_palette.png             256 x 256, 32 colour columns x 8 px (like the egg palette)
  art/export/modern_v1/obj/<id>.obj/.mtl, fbx/<id>.fbx    rest pose, Roblox axes (-Z forward, Y up), studs
  art/export/modern_v1/rbxmesh/<object>.mesh              v2.00, 36-byte vertices with UVs (tools/obj_to_rbxmesh.py)
  art/export/modern_v1/manifest.json, signature_motion.json, modern_v1_build.json
  studio/ModernManifest.luau                              return [==[<manifest json>]==]
  evidence/2026-11-12/themes/modern_*.png                 line-ups, beauty renders, motion contact sheets
"""
import os, sys, json, math, struct, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
EXPORT = os.path.join(PROJ, "art", "export", "modern_v1")
RBX = os.path.join(EXPORT, "rbxmesh")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "themes")
BLEND = os.path.join(HERE, "hac_modern_v1.blend")
LUAU = os.path.join(PROJ, "studio", "ModernManifest.luau")
MESH_PREFIX = "rbxasset://HAC/modern_v1/"
FPS = 100

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

# ------------------------------------------------------------------ catalogue (docs/THEMES_PASS.md section 2)
BUILDINGS = [
    # id, name, family, rarity, signature, max height
    ("md_maple_bungalow", "Maple Bungalow", "Home", "Rare", None, 11.0),
    ("md_corner_cafe", "Glass Corner Cafe", "Shop", "Rare", None, 11.0),
    ("md_balcony_row", "Balcony Row", "Home", "Legendary", None, 15.0),
    ("md_pocket_park", "Rooftop Pocket Park", "Green", "Legendary", None, 15.0),
    ("md_lantern_lofts", "Lantern Lofts", "Home", "Mythic", "lofts_lightup", 19.0),
    ("md_skylight_market", "Skylight Market", "Shop", "Mythic", "market_unfold", 19.0),
    ("md_aurora_tower", "Aurora Tower", "Home", "Celestial", "tower_rise", 27.0),
    ("md_garden_spire", "Sky Garden Spire", "Green", "Celestial", "spire_bloom", 27.0),
]
BUDGET = {"Rare": 1600, "Legendary": 2400, "Mythic": 3200, "Celestial": 4200}
FOOTPRINT = 7.4
MAX_PARTS = 10

# ------------------------------------------------------------------ palette (sRGB hex); one texture column each
PALETTE = [
    ("wall_white", "FFF4E4", False),   # warm white walls
    ("wall_cream", "F7E2C0", False),
    ("concrete", "DCD5CC", False),     # plinths, slabs undersides
    ("paving", "BDB3A6", False),       # paths, plinth edge
    ("teal", "4FC1B4", False),
    ("teal_dark", "2C8F8A", False),
    ("mint", "A9E8CF", False),
    ("coral", "FF7D68", False),
    ("coral_dark", "D9574B", False),
    ("sunny", "FFC94D", False),
    ("peach", "FFC6A2", False),
    ("lilac", "B9A6F0", False),
    ("roof_navy", "45597C", False),    # pitched roofs
    ("glass_dark", "4E6E99", False),   # unlit window panes
    ("glass_sky", "9ED8F2", False),    # glass roofs, balustrades
    ("metal", "4A5062", False),        # rails, frames
    ("trim", "FFFCF5", False),         # slabs, cornices, frames
    ("wood", "C98A55", False),         # timber cladding
    ("wood_dark", "7E5034", False),
    ("leaf", "6CC24A", False),
    ("leaf_dark", "3F8F3A", False),
    ("leaf_light", "A5DE63", False),   # lawns
    ("flower_pink", "FF8FB1", False),
    ("maple", "F2733A", False),        # maple canopy
    ("terracotta", "D2774A", False),
    ("skin", "FFC9A0", False),
    ("hair", "7A4A2A", False),
    ("shirt", "4F8FE6", False),
    ("eye", "2A2230", False),
    ("lit", "FFCF57", True),           # lit windows / lanterns (Neon)
    ("aurora", "8CF5E0", True),        # aurora crown glow (Neon)
    ("ribbon", "FFE27A", True),        # spire light ribbon (Neon)
]
COLS, TEX = 32, 256
COLW = TEX // COLS
PIDX = {n: i for i, (n, _, _) in enumerate(PALETTE)}
EMISSIVE = {n for n, _, e in PALETTE if e}
assert len(PALETTE) <= COLS


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def uv_of(name):
    return ((PIDX[name] + 0.5) / COLS, 0.5)


def write_png(path, w, h, pix):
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
        return hex_rgb(PALETTE[c][1]) if c < len(PALETTE) else (128, 128, 128)
    write_png(path, TEX, TEX, pix)


# ------------------------------------------------------------------ axes
def bl_to_rbx_pos(b):
    return [b[0], b[2], -b[1]]


def rbx_to_bl_pos(p):
    return (p[0], -p[2], p[1])


def rbx_to_bl_rot(r):
    return (math.radians(r[0]), math.radians(-r[2]), math.radians(r[1]))


def bl_to_rbx_rot(b):
    return [math.degrees(b[0]), math.degrees(b[2]), -math.degrees(b[1])]


def rbx_to_bl_scale(s):
    return (s[0], s[2], s[1])


def bl_to_rbx_scale(b):
    return [b[0], b[2], b[1]]


# ================================================================== Blender side
if IN_BLENDER:

    def trs(loc=(0, 0, 0), R=None, scale=(1, 1, 1)):
        R = R if R is not None else Matrix.Identity(3)
        if not isinstance(R, Matrix):
            R = Matrix(R)
        if len(R) == 3:
            R = R.to_4x4()
        return Matrix.Translation(Vector(loc)) @ R @ Matrix.Diagonal((*scale, 1.0))

    def rot_xyz(x=0, y=0, z=0):
        return (Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(y), 3, "Y")
                @ Matrix.Rotation(math.radians(x), 3, "X"))

    # -------------------------------------------------------------- builder: bmesh shells, one palette colour per face
    class Builder:
        def __init__(self, name, pivot=(0, 0, 0)):
            self.name = name
            self.bm = bmesh.new()
            self.pivot = Vector(pivot)

        def _paint(self, verts, mat):
            idx = PIDX[mat]
            for f in {f for v in verts for f in v.link_faces}:
                f.material_index = idx
                f.smooth = False
            return verts

        def box(self, c, size, mat, R=None):
            v = bmesh.ops.create_cube(self.bm, size=1.0, matrix=trs(c, R, size))["verts"]
            return self._paint(v, mat)

        def bounds(self, x0, x1, y0, y1, z0, z1, mat):
            return self.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), mat)

        def prism(self, pts, z0, z1, mat, M=None):
            """closed CCW polygon in XY extruded from z0 to z1, then transformed by M"""
            M = M or Matrix.Identity(4)
            bm = self.bm
            a = [bm.verts.new(M @ Vector((x, y, z0))) for x, y in pts]
            b = [bm.verts.new(M @ Vector((x, y, z1))) for x, y in pts]
            n = len(pts)
            bm.faces.new(list(reversed(a)))
            bm.faces.new(b)
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], b[j], b[i]))
            return self._paint(a + b, mat)

        def cbox(self, cx, cy, w, d, z0, z1, mat, c=0.15):
            return self.prism(oct_pts(cx, cy, w, d, c), z0, z1, mat)

        def prism_x(self, prof, x0, x1, mat, M=None):
            """closed (y, z) profile extruded along X from x0 to x1, then M"""
            M = M or Matrix.Identity(4)
            bm = self.bm
            a = [bm.verts.new(M @ Vector((x0, y, z))) for y, z in prof]
            b = [bm.verts.new(M @ Vector((x1, y, z))) for y, z in prof]
            n = len(prof)
            bm.faces.new(list(reversed(a)))
            bm.faces.new(b)
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], b[j], b[i]))
            return self._paint(a + b, mat)

        def cyl(self, base, r, h, mat, sides=8, r2=None, R=None, scale=(1, 1, 1)):
            Rm = (R if R is not None else Matrix.Identity(3)).to_4x4()
            M = Matrix.Translation(Vector(base)) @ Rm @ Matrix.Translation((0, 0, h / 2)) @ Matrix.Diagonal((*scale, 1))
            v = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=sides, radius1=r,
                                      radius2=(r if r2 is None else r2), depth=h, matrix=M)["verts"]
            return self._paint(v, mat)

        def ico(self, c, r, mat, sub=1, scale=(1, 1, 1), R=None, under=None, cut=-0.3):
            v = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=r, matrix=trs(c, R, scale))["verts"]
            self._paint(v, mat)
            if under:
                ui = PIDX[under]
                for f in {f for vv in v for f in vv.link_faces}:
                    f.normal_update()
                    if f.normal.z < cut:
                        f.material_index = ui
            return v

        def sphere(self, c, r, mat, u=8, vseg=6, scale=(1, 1, 1), R=None):
            v = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=vseg, radius=r, matrix=trs(c, R, scale))["verts"]
            return self._paint(v, mat)

        def tris(self):
            return sum(len(f.verts) - 2 for f in self.bm.faces)

        def finish(self, coll, mats):
            bm = self.bm
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bmesh.ops.translate(bm, vec=-self.pivot, verts=bm.verts)
            me = bpy.data.meshes.new(self.name)
            bm.to_mesh(me)
            bm.free()
            used = sorted({p.material_index for p in me.polygons})
            slot = {}
            for gi in used:
                slot[gi] = len(me.materials)
                me.materials.append(mats[PALETTE[gi][0]])
            uvl = me.uv_layers.new(name="UVMap")
            for p in me.polygons:
                gi = p.material_index
                u, v = uv_of(PALETTE[gi][0])
                p.material_index = slot[gi]
                p.use_smooth = False
                for li in p.loop_indices:
                    uvl.data[li].uv = (u, v)
            me.update()
            ob = bpy.data.objects.new(self.name, me)
            ob.location = self.pivot
            ob.rotation_mode = "YZX"
            coll.objects.link(ob)
            return ob

    # -------------------------------------------------------------- kit
    def oct_pts(cx, cy, w, d, c):
        x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2
        if c <= 0:
            return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]

    def ngon_pts(cx, cy, r, n, rot=0.0):
        return [(cx + r * math.cos(math.radians(rot) + 2 * math.pi * i / n),
                 cy + r * math.sin(math.radians(rot) + 2 * math.pi * i / n)) for i in range(n)]

    SIDES = {"front": ((1, 0, 0), (0, 1, 0)), "back": ((-1, 0, 0), (0, -1, 0)),
             "right": ((0, -1, 0), (1, 0, 0)), "left": ((0, 1, 0), (-1, 0, 0))}

    def facade(side, dist, C=(0, 0)):
        """R maps local (u, w, v) = (along the wall, outward, up) to world; at(u, w, v) = point on the facade"""
        U, W = (Vector(t) for t in SIDES[side])
        Z = Vector((0, 0, 1))
        R = Matrix((U, W, Z)).transposed()
        C3 = Vector((C[0], C[1], 0))

        def at(u, w, v):
            return C3 + W * (dist + w) + U * u + Z * v
        return R, at

    def plinth(b, w=6.9, d=6.9, h=0.25, mat="concrete", c=0.45):
        b.cbox(0, 0, w, d, 0, h, mat, c)

    def window(b, lit, side, dist, u, v, w, h, C=(0, 0), frame="trim", cross=False, mull=True):
        """framed window: frame -0.04..0.10, pane 0.04..0.12, lit 0.12..0.15, mullion 0.10..0.18 (outward)"""
        R, at = facade(side, dist, C)
        b.box(at(u, 0.03, v), (w + 0.26, 0.14, h + 0.26), frame, R)
        b.box(at(u, 0.08, v), (w, 0.08, h), "glass_dark", R)
        if mull:
            b.box(at(u, 0.14, v), (0.09, 0.08, h), frame, R)
        if cross:
            b.box(at(u, 0.14, v), (w, 0.08, 0.09), frame, R)
        if lit is not None:
            lit.box(at(u, 0.135, v), (w - 0.06, 0.03, h - 0.06), "lit", R)

    def band(b, lit, side, dist, u0, u1, v0, v1, C=(0, 0), step=1.1, frame="trim", sill=True, mullion="trim"):
        """continuous glazing strip with mullions; optional head/sill trims"""
        R, at = facade(side, dist, C)
        uc, w, vc, h = (u0 + u1) / 2, u1 - u0, (v0 + v1) / 2, v1 - v0
        b.box(at(uc, 0.04, vc), (w, 0.1, h), "glass_dark", R)
        if lit is not None:
            lit.box(at(uc, 0.105, vc), (w - 0.05, 0.03, h - 0.05), "lit", R)
        if sill:
            b.box(at(uc, 0.08, v1 + 0.08), (w + 0.24, 0.18, 0.16), frame, R)
            b.box(at(uc, 0.1, v0 - 0.08), (w + 0.24, 0.22, 0.16), frame, R)
        n = max(1, int(round(w / step)))
        for i in range(1, n):
            b.box(at(u0 + w * i / n, 0.1, vc), (0.1, 0.12, h), mullion, R)

    def door(b, side, dist, u, z0, w=1.0, h=1.95, C=(0, 0), mat="coral", lit=None, glass=False):
        R, at = facade(side, dist, C)
        b.box(at(u, 0.02, z0 + h / 2 + 0.06), (w + 0.26, 0.14, h + 0.12), "trim", R)
        b.box(at(u, 0.08, z0 + h / 2), (w, 0.1, h), mat, R)
        if glass:
            b.box(at(u, 0.11, z0 + h * 0.6), (w * 0.6, 0.06, h * 0.55), "glass_dark", R)
            if lit is not None:
                lit.box(at(u, 0.135, z0 + h * 0.6), (w * 0.55, 0.03, h * 0.5), "lit", R)
        b.box(at(u + w * 0.32, 0.15, z0 + h * 0.48), (0.1, 0.07, 0.1), "sunny", R)

    def canopy(b, side, dist, u, z, w, depth, C=(0, 0), mat="trim", posts=False, t=0.16):
        R, at = facade(side, dist, C)
        b.box(at(u, depth / 2, z + t / 2), (w, depth, t), mat, R)
        if posts:
            for du in (-w / 2 + 0.12, w / 2 - 0.12):
                b.box(at(u + du, depth - 0.12, z / 2), (0.1, 0.1, z), "metal", R)

    def balcony(b, side, dist, u, z, w, depth, C=(0, 0), slab="trim", rail="glass_sky", top="metal", h=0.7):
        """slab (top at z) + three balustrade panels + top rail"""
        R, at = facade(side, dist, C)
        b.box(at(u, depth / 2, z - 0.09), (w, depth, 0.18), slab, R)
        b.box(at(u, depth - 0.05, z + h / 2), (w, 0.08, h), rail, R)
        b.box(at(u, depth - 0.05, z + h + 0.03), (w + 0.04, 0.12, 0.08), top, R)
        for du in (-w / 2 + 0.04, w / 2 - 0.04):
            b.box(at(u + du, depth / 2, z + h / 2), (0.08, depth - 0.02, h), rail, R)

    def planter_box(b, c, w, d, h=0.35, mat="terracotta", leaf="leaf", flowers=None, R=None):
        x, y, z = c
        b.box((x, y, z + h / 2), (w, d, h), mat, R)
        b.box((x, y, z + h + 0.04), (w - 0.1, d - 0.1, 0.12), leaf, R)
        if flowers:
            n = len(flowers)
            for i, fc in enumerate(flowers):
                off = (i + 0.5) / n - 0.5
                p = Vector((x, y, z)) + (R if R is not None else Matrix.Identity(3)) @ Vector((off * (w - 0.2), 0, 0))
                b.ico((p.x, p.y, z + h + 0.2), 0.15, fc, sub=1)

    def tree(b, x, y, z, h=2.2, r=0.95, mat="leaf", under="leaf_dark", trunk="wood_dark", sub=2, squash=0.92):
        th = h - r * 0.9
        b.cyl((x, y, z), 0.15, th, trunk, sides=6, r2=0.11)
        b.ico((x, y, z + th + r * 0.55), r, mat, sub=sub, scale=(1, 1, squash), under=under, cut=-0.25)

    def bush(b, x, y, z, r=0.35, mat="leaf", sub=1):
        b.ico((x, y, z + r * 0.6), r, mat, sub=sub, scale=(1, 1, 0.8))

    def gable_x(b, cx, cy, w, d, z, rise, over=0.35, t=0.2, roof="roof_navy", wall="wall_white", ext=0.25):
        """pitched roof, ridge along X; eaves front/back; triangular gable infill in the wall colour"""
        half = d / 2
        slope = rise / half
        D = half + over
        zr = z + rise
        ze = zr - D * slope
        prof = [(-D, ze), (0, zr), (D, ze), (D, ze - t), (0, zr - t * 1.3), (-D, ze - t)]
        M = Matrix.Translation((0, cy, 0))
        b.prism_x(prof, cx - w / 2 - ext, cx + w / 2 + ext, roof, M)
        b.prism_x([(-half, z - 0.02), (half, z - 0.02), (0, zr - 0.15)], cx - w / 2, cx + w / 2, wall, M)
        return zr

    def gable_y(b, cx, cy, w, d, z, rise, over=0.3, t=0.2, roof="roof_navy", wall="wall_white", ext=0.25):
        """pitched roof, ridge along Y (gable faces the front)"""
        half = w / 2
        slope = rise / half
        D = half + over
        zr = z + rise
        ze = zr - D * slope
        Rz = Matrix.Translation((cx, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z")
        # after rot Z 90: prism along X -> along Y; profile y -> -x. extrude along local X = world Y
        prof = [(-D, ze), (0, zr), (D, ze), (D, ze - t), (0, zr - t * 1.3), (-D, ze - t)]
        b.prism_x(prof, cy - d / 2 - ext, cy + d / 2 + ext, roof, Rz)
        b.prism_x([(-half, z - 0.02), (half, z - 0.02), (0, zr - 0.15)], cy - d / 2, cy + d / 2, wall, Rz)
        return zr

    def parapet(b, x0, x1, y0, y1, z, h=0.45, t=0.22, mat="trim"):
        b.bounds(x0, x1, y1 - t, y1, z, z + h, mat)
        b.bounds(x0, x1, y0, y0 + t, z, z + h, mat)
        b.bounds(x0, x0 + t, y0 + t, y1 - t, z, z + h, mat)
        b.bounds(x1 - t, x1, y0 + t, y1 - t, z, z + h, mat)

    def awning(b, side, dist, u0, u1, v_top, depth, drop, colours, stripes, C=(0, 0)):
        R, at = facade(side, dist, C)
        tilt = math.degrees(math.atan2(drop, depth))
        L = math.hypot(depth, drop)
        sw = (u1 - u0) / stripes
        Rt = R @ Matrix.Rotation(-math.radians(tilt), 3, "X")
        for i in range(stripes):
            uc = u0 + sw * (i + 0.5)
            b.box(at(uc, depth / 2, v_top - drop / 2), (sw, L, 0.1), colours[i % 2], Rt)
            b.box(at(uc, depth + 0.02, v_top - drop - 0.12), (sw - 0.02, 0.08, 0.26), colours[i % 2], R)
        for uu in (u0 + 0.06, u1 - 0.06):
            b.box(at(uu, depth / 2, v_top - drop - 0.04), (0.07, depth, 0.07), "metal", R)

    def person(b, base, R, shirt="shirt", s=0.62, apron=False, hat=False, wave=True):
        def P(x, y, z):
            return Vector(base) + R @ Vector((x * s, y * s, z * s))
        b.box(P(0, 0, 0.22), (0.42 * s, 0.2 * s, 0.44 * s), "metal", R)
        b.cyl(P(0, 0, 0.4), 0.3 * s, 0.75 * s, shirt, sides=6, r2=0.24 * s, R=R)
        if apron:
            b.box(P(0, 0.22, 0.75), (0.36 * s, 0.08 * s, 0.6 * s), "trim", R)
        b.sphere(P(0, 0, 1.45), 0.32 * s, "skin", u=6, vseg=4)
        if hat:
            b.cyl(P(0, 0, 1.66), 0.3 * s, 0.22 * s, "trim", sides=6)
        else:
            b.sphere(P(0, -0.06, 1.6), 0.3 * s, "hair", u=6, vseg=3, scale=(1.05, 1.0, 0.7))
        for ex in (-0.11, 0.11):
            b.box(P(ex, 0.29, 1.5), (0.07 * s, 0.05 * s, 0.09 * s), "eye", R)
        b.box(P(-0.36, 0, 0.82), (0.13 * s, 0.13 * s, 0.5 * s), shirt, R @ rot_xyz(y=-12))
        if wave:
            Ra = R @ rot_xyz(y=35)
            b.box(P(0.5, 0, 1.4), (0.13 * s, 0.13 * s, 0.6 * s), shirt, Ra)
            b.box(P(0.68, 0, 1.72), (0.17 * s, 0.15 * s, 0.17 * s), "skin", Ra)
        else:
            b.box(P(0.36, 0, 0.82), (0.13 * s, 0.13 * s, 0.5 * s), shirt, R @ rot_xyz(y=12))

    def lamp_post(b, lit, x, y, z=0.25, h=1.7):
        b.cyl((x, y, z), 0.07, h, "metal", sides=6)
        b.box((x, y, z + h + 0.02), (0.36, 0.36, 0.06), "metal")
        if lit is not None:
            lit.box((x, y, z + h + 0.22), (0.28, 0.28, 0.34), "lit")
        b.cyl((x, y, z + h + 0.39), 0.26, 0.2, "metal", sides=4, r2=0.02, R=rot_xyz(z=45))

    FRONT = Matrix.Identity(3)

    # -------------------------------------------------------------- set of objects for one building
    class Parts:
        def __init__(self, bid):
            self.bid = bid
            self.parts = []   # (Builder, meta)

        def add(self, role, pivot=(0, 0, 0), anim=None, star=None):
            name = "%s_%s" % (self.bid, role if anim is None else "anim_" + anim)
            group = {"Base": "Base", "stage1_lights": "stage1_lights", "stage2_extras": "stage2_extras",
                     "stage3_resident": "stage3_resident"}.get(role, "Anim")
            b = Builder(name, pivot)
            self.parts.append((b, {"role": role if anim is None else "anim", "group": group, "animPart": anim,
                                   "pivot_bl": list(pivot), "starStage": star}))
            return b

        def std(self):
            return (self.add("Base"), self.add("stage1_lights"), self.add("stage2_extras"), self.add("stage3_resident"))

    # ============================================================== the eight buildings
    def b_maple_bungalow(S):
        base, lit, ex, res = S.std()
        plinth(base, 6.9, 6.9)
        base.bounds(-1.95, -0.85, 1.6, 3.35, 0.25, 0.31, "paving")                       # path to the door
        MX, MY, MW, MD, Z0, ZT = -0.75, -0.45, 4.3, 3.9, 0.25, 3.0
        base.cbox(MX, MY, MW, MD, Z0, ZT, "wall_white", 0.08)
        base.bounds(MX - MW / 2 - 0.04, MX + MW / 2 + 0.04, MY - MD / 2 - 0.04, MY + MD / 2 + 0.04, Z0, Z0 + 0.35, "concrete")
        zr = gable_x(base, MX, MY, MW, MD, ZT, rise=1.85, over=0.45, t=0.22, roof="roof_navy", wall="wall_white", ext=0.3)
        # chimney + skylight on the roof
        base.box((MX - 1.15, MY - 0.75, 4.35), (0.62, 0.62, 2.2), "wall_white")
        base.box((MX - 1.15, MY - 0.75, 5.5), (0.8, 0.8, 0.18), "teal")
        F = MD / 2
        C = (MX, MY)
        door(base, "front", F, -1.15, Z0, w=0.95, h=1.95, C=C, mat="coral")
        canopy(base, "front", F, -1.15, 2.42, 1.7, 1.05, C=C, mat="trim", posts=True)
        band(base, lit, "front", F, -0.25, 1.85, 0.95, 2.45, C=C, step=0.7)
        lit.box((MX - 1.15 + 0.75, MY + F + 0.15, 1.95), (0.16, 0.12, 0.3), "lit")                # porch light
        window(base, lit, "left", MW / 2, 0.0, 1.75, 1.0, 1.0, C=C, cross=True)
        window(base, lit, "back", F, -0.9, 1.75, 1.2, 1.0, C=C)
        window(base, lit, "back", F, 1.0, 1.75, 0.8, 1.0, C=C)
        # round gable window (left end)
        Rl, atl = facade("left", MW / 2, C)
        base.cyl(atl(0, -0.02, 3.65), 0.38, 0.16, "trim", sides=8, R=Rl @ rot_xyz(x=-90))
        base.cyl(atl(0, 0.06, 3.65), 0.27, 0.1, "glass_dark", sides=8, R=Rl @ rot_xyz(x=-90))
        lit.cyl(atl(0, 0.1, 3.65), 0.24, 0.05, "lit", sides=8, R=Rl @ rot_xyz(x=-90))
        # timber wing (+X) with a flat roof deck and a corner window
        WX, WY, WW, WD, WT = 2.25, -0.15, 2.1, 3.3, 2.45
        base.cbox(WX, WY, WW, WD, Z0, WT, "wood", 0.05)
        base.bounds(WX - WW / 2 - 0.12, WX + WW / 2 + 0.16, WY - WD / 2 - 0.16, WY + WD / 2 + 0.16, WT, WT + 0.2, "trim")
        base.bounds(WX - WW / 2 + 0.05, WX + WW / 2, WY - WD / 2, WY + WD / 2, WT + 0.2, WT + 0.26, "teal_dark")
        band(base, lit, "front", WD / 2, -0.55, 0.75, 0.85, 2.0, C=(WX, WY), step=0.65)
        band(base, lit, "right", WW / 2, -0.9, 0.9, 0.85, 2.0, C=(WX, WY), step=0.9)
        # maple tree in the front yard
        base.cyl((-2.65, 2.55, 0.25), 0.17, 1.6, "wood_dark", sides=6, r2=0.12)
        base.ico((-2.65, 2.55, 2.45), 0.98, "maple", sub=2, scale=(1, 1, 0.88), under="coral_dark", cut=-0.3)
        base.ico((-2.35, 2.75, 3.15), 0.6, "maple", sub=1, scale=(1, 1, 0.9))
        # stage 2: hedge + planters + flowers
        for x in (0.15, 1.05, 1.95, 2.85):
            ex.ico((x, 2.95, 0.55), 0.4, "leaf", sub=1, scale=(1.15, 0.8, 0.75), under="leaf_dark")
        planter_box(ex, (-0.1, MY + F + 0.45, 0.25), 0.8, 0.45, flowers=["flower_pink", "sunny", "flower_pink"])
        planter_box(ex, (-2.25, MY + F + 0.45, 0.25), 0.5, 0.45, flowers=["sunny", "flower_pink"])
        for i, (x, y) in enumerate(((-3.0, 1.35), (-2.1, 1.5), (-3.15, 3.25))):
            ex.ico((x, y, 0.42), 0.17, ("flower_pink", "sunny", "flower_pink")[i], sub=1)
        # stage 3: resident waving at the door
        person(res, (-0.55, MY + F + 0.85, 0.25), FRONT, shirt="shirt", s=0.62)

    def b_corner_cafe(S):
        base, lit, ex, res = S.std()
        plinth(base, 6.9, 6.9)
        X0, X1, Y0, Y1 = -2.95, 2.45, -2.95, 1.75
        CX, CY, CR = 0.95, 0.25, 1.5
        Z0, ZF, ZT = 0.25, 3.0, 5.55
        for (z0, z1, mat) in ((Z0, ZF, "teal"), (ZF, ZT, "wall_white")):
            base.bounds(X0, CX, Y0, Y1, z0, z1, mat)
            base.bounds(CX, X1, Y0, CY, z0, z1, mat)
        # glass corner (round), lit glass both floors, mullions
        base.cyl((CX, CY, Z0), CR, ZT - Z0, "glass_dark", sides=10)
        for z0, z1 in ((0.4, 2.85), (3.3, 5.35)):
            lit.cyl((CX, CY, z0), CR + 0.03, z1 - z0, "lit", sides=10)
        for k in range(4):
            a = math.radians(k * 30)
            base.box((CX + (CR + 0.06) * math.cos(a), CY + (CR + 0.06) * math.sin(a), (Z0 + ZT) / 2), (0.1, 0.1, ZT - Z0),
                     "metal", rot_xyz(z=k * 30))
        # floor band + cornice (wrap the corner)
        for z0, z1 in ((ZF - 0.12, ZF + 0.18), (ZT, ZT + 0.24)):
            base.bounds(X0 - 0.1, CX, Y0 - 0.1, Y1 + 0.1, z0, z1, "trim")
            base.bounds(CX, X1 + 0.1, Y0 - 0.1, CY, z0, z1, "trim")
            base.cyl((CX, CY, z0), CR + 0.12, z1 - z0, "trim", sides=10)
        parapet(base, X0 - 0.1, CX - 0.2, Y0 - 0.1, Y1 + 0.1, ZT + 0.24, h=0.35, t=0.18)
        # round cafe sign on the roof (icon: a cup), no text
        Rf = rot_xyz(x=-90)
        sx, sy, sz = -1.55, 0.9, 7.1
        for dx in (-0.35, 0.35):
            base.box((sx + dx, sy - 0.1, ZT + 0.6), (0.1, 0.1, 1.0), "metal")
        base.cyl((sx, sy - 0.08, sz), 0.95, 0.16, "coral", sides=10, R=Rf)
        base.cyl((sx, sy + 0.02, sz), 0.78, 0.1, "trim", sides=10, R=Rf)
        base.cyl((sx - 0.08, sy + 0.12, sz - 0.32), 0.3, 0.55, "teal", sides=8, r2=0.36)
        base.box((sx + 0.32, sy + 0.12, sz - 0.05), (0.18, 0.12, 0.26), "teal")
        # front: door, display band, awning; upper band
        F = Y1
        door(base, "front", F, -2.35, Z0, w=0.95, h=2.0, mat="wood_dark", lit=lit, glass=True)
        band(base, lit, "front", F, -1.7, 0.2, 0.85, 2.45, step=0.95)
        awning(base, "front", F, -1.85, 0.35, 2.85, 0.95, 0.4, ["sunny", "trim"], 5)
        band(base, lit, "front", F, -2.6, -0.4, 3.55, 5.0, step=1.1, sill=False)
        band(base, lit, "right", X1, 0.3, 2.65, 3.55, 5.0, step=1.15, sill=False)
        band(base, lit, "right", X1, 0.4, 2.55, 0.9, 2.45, step=1.05)
        window(base, lit, "left", -X0, 0.6, 1.7, 1.0, 1.1, cross=True)
        window(base, lit, "left", -X0, 0.6, 4.3, 1.0, 1.1, cross=True)
        window(base, lit, "back", -Y0, 0.0, 4.3, 1.4, 1.1)
        # roof planter
        planter_box(base, (1.6, -2.1, ZT + 0.24), 1.2, 0.6, mat="wood", leaf="leaf")
        bush(base, 1.85, -2.05, ZT + 0.6, 0.36)
        # stage 2: bistro tables with parasols + planters
        for i, (x, y) in enumerate(((-0.95, 2.65), (1.35, 2.65))):
            ex.cyl((x, y, 0.25), 0.06, 0.75, "metal", sides=6)
            ex.cyl((x, y, 1.0), 0.42, 0.08, "trim", sides=8)
            ex.cyl((x, y, 1.08), 0.04, 1.2, "metal", sides=4)
            ex.cyl((x, y, 1.95), 0.8, 0.42, ("coral", "teal")[i], sides=8, r2=0.05)
            ex.box((x + 0.55, y, 0.5), (0.34, 0.34, 0.5), "sunny")
        planter_box(ex, (-2.95, 2.35, 0.25), 0.55, 0.55, flowers=["flower_pink"])
        planter_box(ex, (2.95, 1.0, 0.25), 0.55, 0.55, flowers=["sunny"])
        # stage 3: barista with apron
        person(res, (-1.75, 2.5, 0.25), FRONT, shirt="teal", s=0.62, apron=True)

    def b_balcony_row(S):
        base, lit, ex, res = S.std()
        plinth(base, 7.0, 6.9)
        houses = [
            # cx, cy, floors, floor h, wall, roof, accent, rise
            (-2.3, 0.15, 3, 2.6, "teal", "roof_navy", "trim", 2.05),
            (0.0, -0.15, 4, 2.55, "wall_white", "teal_dark", "coral", 2.3),
            (2.3, 0.05, 3, 2.45, "peach", "coral_dark", "trim", 1.9),
        ]
        W, D, Z0 = 2.3, 4.5, 0.25
        for hi, (cx, cy, nf, fh, wall, roof, acc, rise) in enumerate(houses):
            zt = Z0 + nf * fh
            base.bounds(cx - W / 2, cx + W / 2, cy - D / 2, cy + D / 2, Z0, zt, wall)
            # floor bands
            for f in range(1, nf):
                base.bounds(cx - W / 2 - 0.05, cx + W / 2 + 0.05, cy - D / 2 - 0.05, cy + D / 2 + 0.05,
                            Z0 + f * fh - 0.08, Z0 + f * fh + 0.08, "trim" if wall != "wall_white" else "concrete")
            gable_y(base, cx, cy, W, D, zt, rise, over=0.18, t=0.2, roof=roof, wall=wall, ext=0.22)
            F = D / 2
            C = (cx, cy)
            # ground floor: door + window
            door(base, "front", F, -0.45, Z0, w=0.8, h=1.9, C=C, mat=("coral", "teal", "sunny")[hi])
            window(base, lit, "front", F, 0.55, 1.3, 0.55, 1.0, C=C)
            canopy(base, "front", F, -0.45, 2.35, 1.1, 0.55, C=C, mat=acc if acc != "trim" else "trim")
            # upper floors: french windows + balconies on alternating floors
            for f in range(1, nf):
                z = Z0 + f * fh
                if (f + hi) % 2 == 1 or f == 1:
                    window(base, lit, "front", F, 0.0, z + 1.0, 1.15, 1.65, C=C)
                    balcony(base, "front", F, 0.0, z + 0.12, 1.85, 0.75, C=C,
                            rail=("glass_sky", "coral", "glass_sky")[hi], top="metal")
                    planter_box(ex, (cx + (-0.55 if hi != 1 else 0.55), cy + F + 0.45, z + 0.12), 0.55, 0.32,
                                flowers=["flower_pink", "sunny"])
                else:
                    window(base, lit, "front", F, -0.45, z + 1.15, 0.6, 1.1, C=C, cross=True)
                    window(base, lit, "front", F, 0.5, z + 1.15, 0.6, 1.1, C=C, cross=True)
            # gable windows
            Rf, atf = facade("front", F, C)
            if hi == 1:
                base.cyl(atf(0, -0.02, zt + 0.8), 0.5, 0.16, "trim", sides=10, R=Rf @ rot_xyz(x=-90))
                base.cyl(atf(0, 0.06, zt + 0.8), 0.38, 0.1, "glass_dark", sides=10, R=Rf @ rot_xyz(x=-90))
                lit.cyl(atf(0, 0.1, zt + 0.8), 0.35, 0.05, "lit", sides=10, R=Rf @ rot_xyz(x=-90))
            else:
                window(base, lit, "front", F, 0.0, zt + 0.55, 0.5, 0.55, C=C, mull=False)
            # outer side windows
            if hi != 1:
                side = "left" if hi == 0 else "right"
                for f in range(nf):
                    window(base, lit, side, W / 2, 0.0, Z0 + f * fh + 1.35, 0.9, 1.0, C=C)
            window(base, lit, "back", F, 0.0, Z0 + fh * (nf - 1) + 1.3, 0.9, 1.0, C=C)
        # stage 2 extras on the ground: bushes
        for x in (-3.15, 3.15):
            bush(ex, x, 2.9, 0.25, 0.4)
        # stage 3: resident on the middle house balcony
        person(res, (0.45, -0.15 + D / 2 + 0.35, Z0 + houses[1][3] + 0.12), FRONT, shirt="coral", s=0.6)

    def b_pocket_park(S):
        base, lit, ex, res = S.std()
        plinth(base, 7.0, 7.0)
        X0, X1, Y0, Y1 = -3.1, 3.1, -3.0, 2.3
        Z0, ZF, ZT = 0.25, 2.85, 5.25
        # ground floor: glazed garden cafe with mint frame; upper floor mint walls
        base.bounds(X0, X1, Y0, Y1, Z0, ZF, "wall_white")
        base.bounds(X0, X1, Y0, Y1, ZF, ZT, "mint")
        base.bounds(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + 0.1, ZF - 0.1, ZF + 0.14, "trim")
        band(base, lit, "front", Y1, -2.75, -0.55, 0.75, 2.45, step=0.75, mullion="teal_dark", frame="trim")
        door(base, "front", Y1, 0.15, Z0, w=0.95, h=2.05, mat="teal", lit=lit, glass=True)
        band(base, lit, "front", Y1, 0.9, 2.8, 0.75, 2.45, step=0.65, mullion="teal_dark")
        canopy(base, "front", Y1, 0.15, 2.5, 1.5, 0.9, mat="teal_dark")
        band(base, lit, "front", Y1, -2.7, 2.7, 3.45, 4.65, step=1.35, sill=False)
        band(base, lit, "right", X1, -2.5, 2.0, 0.75, 2.45, step=0.9, mullion="teal_dark")
        band(base, lit, "right", X1, -2.4, 1.9, 3.45, 4.65, step=1.5, sill=False)
        window(base, lit, "left", -X0, 0.0, 1.6, 1.4, 1.2)
        window(base, lit, "left", -X0, 0.0, 4.05, 1.4, 1.0)
        window(base, lit, "back", -Y0, 0.0, 4.05, 2.0, 1.0)
        # hanging vines along the roof edge (front/right)
        for i, x in enumerate((-2.6, -1.4, 1.2, 2.5)):
            base.box((x, Y1 + 0.16, ZT - 0.35 - 0.15 * (i % 2)), (0.42, 0.14, 0.75 + 0.3 * (i % 2)), "leaf_dark")
        for i, y in enumerate((-2.2, -0.6, 1.0)):
            base.box((X1 + 0.16, y, ZT - 0.4 - 0.15 * (i % 2)), (0.14, 0.42, 0.85 + 0.3 * (i % 2)), "leaf_dark")
        # roof slab + lawn + planter edge
        base.bounds(X0 - 0.15, X1 + 0.15, Y0 - 0.15, Y1 + 0.15, ZT, ZT + 0.22, "trim")
        base.bounds(X0 + 0.05, X1 - 0.05, Y0 + 0.05, Y1 - 0.05, ZT + 0.22, ZT + 0.32, "leaf_light")
        ZR = ZT + 0.32
        for (x0, x1, y0, y1) in ((X0 - 0.1, X1 + 0.1, Y1 - 0.2, Y1 + 0.1), (X1 - 0.2, X1 + 0.1, Y0 - 0.1, Y1 - 0.2)):
            base.bounds(x0, x1, y0, y1, ZT + 0.22, ZR + 0.32, "wood")
        for x in (-2.4, -1.1, 0.3, 1.6):
            bush(base, x, Y1 - 0.05, ZR + 0.15, 0.32, "leaf")
        for y in (-2.2, -0.9, 0.4):
            bush(base, X1 - 0.05, y, ZR + 0.15, 0.32, "leaf")
        # pavilion (back-left) with its own roof garden + tree
        PX, PY, PW, PD, PZ = -1.35, -1.35, 3.1, 2.7, ZR + 2.6
        base.cbox(PX, PY, PW, PD, ZR, PZ, "sunny", 0.12)
        band(base, lit, "front", PD / 2, -1.2, 1.2, ZR + 0.55, ZR + 2.1, C=(PX, PY), step=0.8)
        band(base, lit, "right", PW / 2, -0.9, 0.9, ZR + 0.55, ZR + 2.1, C=(PX, PY), step=0.9)
        base.bounds(PX - PW / 2 - 0.18, PX + PW / 2 + 0.18, PY - PD / 2 - 0.18, PY + PD / 2 + 0.18, PZ, PZ + 0.2, "trim")
        base.bounds(PX - PW / 2 - 0.05, PX + PW / 2 + 0.05, PY - PD / 2 - 0.05, PY + PD / 2 + 0.05, PZ + 0.2, PZ + 0.5, "wood")
        base.bounds(PX - PW / 2 + 0.05, PX + PW / 2 - 0.05, PY - PD / 2 + 0.05, PY + PD / 2 - 0.05, PZ + 0.5, PZ + 0.56, "leaf_light")
        tree(base, PX - 0.4, PY - 0.2, PZ + 0.56, h=2.9, r=1.15, mat="leaf_light", under="leaf")
        bush(base, PX + 0.9, PY + 0.7, PZ + 0.5, 0.4, "leaf")
        # roof trees + pergola + bench
        tree(base, 1.7, -1.5, ZR, h=3.0, r=1.05, mat="leaf", under="leaf_dark")
        tree(base, 2.15, 0.7, ZR, h=2.3, r=0.75, mat="leaf_light", under="leaf")
        gx, gy = -1.2, 1.15
        for dx in (-1.0, 1.0):
            for dy in (-0.55, 0.55):
                base.box((gx + dx, gy + dy, ZR + 1.0), (0.14, 0.14, 2.0), "teal_dark")
        for dy in (-0.55, 0.55):
            base.box((gx, gy + dy, ZR + 2.05), (2.4, 0.14, 0.14), "teal_dark")
        for dx in (-0.8, -0.27, 0.27, 0.8):
            base.box((gx + dx, gy, ZR + 2.16), (0.12, 1.5, 0.1), "teal")
        base.box((gx, gy - 0.2, ZR + 0.3), (1.3, 0.45, 0.12), "wood")
        base.box((gx, gy - 0.4, ZR + 0.55), (1.3, 0.08, 0.4), "wood")
        for i in range(5):
            lit.ico((gx - 1.0 + 0.5 * i, gy + 0.55, ZR + 1.9 - 0.08 * (i % 2)), 0.1, "lit", sub=1)
            lit.ico((gx - 1.0 + 0.5 * i, gy - 0.55, ZR + 1.9 - 0.08 * ((i + 1) % 2)), 0.1, "lit", sub=1)
        # ground: planters by the door
        planter_box(base, (-2.75, 2.85, 0.25), 0.9, 0.55, mat="wood", leaf="leaf")
        planter_box(base, (2.75, 2.85, 0.25), 0.9, 0.55, mat="wood", leaf="leaf")
        # stage 2: flowers on the roof + door planters
        for i, (x, y) in enumerate(((-2.3, -0.4), (-0.3, -2.4), (0.6, 0.3), (2.6, -2.5), (-2.6, 1.6))):
            ex.ico((x, y, ZR + 0.15), 0.2, ("flower_pink", "sunny")[i % 2], sub=1)
        for x in (-2.95, -2.55, 2.55, 2.95):
            ex.ico((x, 2.85, 0.75), 0.16, "flower_pink" if x < 0 else "sunny", sub=1)
        # stage 3: gardener on the roof
        person(res, (-0.35, 0.95, ZR), FRONT, shirt="leaf_dark", s=0.6)

    # ---- Mythic: Lantern Lofts (floors pop up, windows light row by row)
    LOFT_FLOORS = [  # cx, cy, w, d, z0, z1, wall
        (0.3, 0.2, 5.8, 5.0, 3.65, 6.8, "teal"),
        (-0.3, -0.15, 5.9, 5.2, 6.8, 9.95, "coral"),
        (0.2, 0.25, 5.6, 4.8, 9.95, 13.1, "sunny"),
    ]

    def b_lantern_lofts(S):
        base, lit = S.add("Base"), S.add("stage1_lights")
        floors, wins = [], []
        for k, (cx, cy, w, d, z0, z1, wall) in enumerate(LOFT_FLOORS, 1):
            floors.append(S.add("anim", pivot=(cx, cy, z0), anim="Floor%d" % k))
        for k, (cx, cy, w, d, z0, z1, wall) in enumerate(LOFT_FLOORS, 1):
            wins.append(S.add("anim", pivot=(cx, cy, z0), anim="Windows%d" % k, star=1))
        ex, res = S.add("stage2_extras"), S.add("stage3_resident")
        plinth(base, 7.1, 7.1)
        # ground floor: timber lobby
        GX, GY, GW, GD, Z0, ZG = 0.0, 0.0, 5.4, 4.7, 0.25, 3.65
        base.cbox(GX, GY, GW, GD, Z0, ZG, "wood", 0.1)
        band(base, lit, "front", GD / 2, -2.3, -0.75, 0.8, 2.75, step=0.75)
        door(base, "front", GD / 2, 0.0, Z0, w=1.1, h=2.3, mat="teal_dark", lit=lit, glass=True)
        band(base, lit, "front", GD / 2, 0.75, 2.3, 0.8, 2.75, step=0.75)
        canopy(base, "front", GD / 2, 0.0, 2.75, 2.2, 1.1, mat="trim")
        band(base, lit, "right", GW / 2, -1.9, 1.9, 0.8, 2.75, step=0.95)
        band(base, lit, "left", GW / 2, -1.6, 1.6, 0.8, 2.75, step=1.6)
        lamp_post(base, lit, -2.9, 2.9)
        lamp_post(base, lit, 2.9, 2.9)
        # stacked floor modules
        for k, (cx, cy, w, d, z0, z1, wall) in enumerate(LOFT_FLOORS):
            f, wl = floors[k], wins[k]
            f.bounds(cx - w / 2 - 0.12, cx + w / 2 + 0.12, cy - d / 2 - 0.12, cy + d / 2 + 0.12, z0, z0 + 0.28, "trim")
            f.cbox(cx, cy, w, d, z0 + 0.28, z1, wall, 0.1)
            C = (cx, cy)
            zc = z0 + 0.28 + (z1 - z0 - 0.28) / 2
            # big loft windows (cross mullions) + wall lanterns
            for u in (-1.45, 1.45):
                window(f, wl, "front", d / 2, u, zc, 1.55, 1.9, C=C, cross=True)
                window(f, wl, "back", d / 2, u, zc, 1.3, 1.6, C=C)
            for u in (-1.2, 1.2):
                window(f, wl, "right", w / 2, u, zc, 1.3, 1.8, C=C, cross=True)
                window(f, wl, "left", w / 2, u, zc, 1.1, 1.6, C=C)
            Rf, atf = facade("front", d / 2, C)
            f.box(atf(0, 0.08, zc + 0.35), (0.34, 0.16, 0.12), "metal", Rf)
            wl.box(atf(0, 0.15, zc + 0.12), (0.26, 0.2, 0.38), "lit", Rf)
            f.box(atf(0, 0.08, zc - 0.12), (0.3, 0.16, 0.08), "metal", Rf)
        # flower boxes under the front loft windows (part of each floor module)
        for k, (cx, cy, w, d, z0, z1, wall) in enumerate(LOFT_FLOORS):
            zc = z0 + 0.28 + (z1 - z0 - 0.28) / 2
            for u in (-1.45, 1.45):
                planter_box(floors[k], (cx + u, cy + d / 2 + 0.3, zc - 1.25), 1.4, 0.38, mat="wood", leaf="leaf")
        # top floor: roof parapet + lantern pavilion (glass, pitched teal roof) + planters
        cx, cy, w, d, z0, z1, wall = LOFT_FLOORS[2]
        top = floors[2]
        parapet(top, cx - w / 2 - 0.1, cx + w / 2 + 0.1, cy - d / 2 - 0.1, cy + d / 2 + 0.1, z1, h=0.4, t=0.22)
        top.bounds(cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2, z1 - 0.02, z1 + 0.12, "concrete")
        LX, LY, LW, LD = cx - 0.3, cy - 0.3, 2.6, 2.1
        top.cbox(LX, LY, LW, LD, z1 + 0.12, z1 + 2.0, "glass_sky", 0.0)
        for dx in (-LW / 2, 0, LW / 2):
            for dy in (-LD / 2, LD / 2):
                top.box((LX + dx, LY + dy, z1 + 1.06), (0.12, 0.12, 1.9), "metal")
        wins[2].cbox(LX, LY, LW + 0.04, LD + 0.04, z1 + 0.3, z1 + 1.85, "lit", 0.0)
        gable_x(top, LX, LY, LW, LD, z1 + 2.0, rise=1.0, over=0.25, t=0.16, roof="teal_dark", wall="glass_sky", ext=0.2)
        top.box((LX, LY, z1 + 3.3), (0.12, 0.12, 0.6), "metal")
        top.ico((LX, LY, z1 + 3.65), 0.2, "sunny", sub=1)
        planter_box(top, (cx + 1.85, cy + 1.6, z1 + 0.12), 1.0, 0.6, mat="wood")
        bush(top, cx + 1.7, cy + 1.6, z1 + 0.5, 0.36)
        bush(top, cx + 2.05, cy + 1.6, z1 + 0.5, 0.3, "leaf_light")
        # stage 2 (ground only, so nothing floats while floors pop): planters with small trees
        for x in (-2.85, 2.85):
            planter_box(ex, (x, -2.6, 0.25), 0.8, 0.8, mat="wood")
            ex.ico((x, -2.6, 1.15), 0.45, "leaf_light", sub=1, under="leaf")
        planter_box(ex, (-1.75, 2.8, 0.25), 1.0, 0.45, flowers=["flower_pink", "sunny", "flower_pink"])
        planter_box(ex, (1.75, 2.8, 0.25), 1.0, 0.45, flowers=["sunny", "flower_pink", "sunny"])
        person(res, (0.95, 2.85, 0.25), FRONT, shirt="coral", s=0.62)

    # ---- Mythic: Skylight Market (glass roof panels unfold, awnings roll out)
    MK = dict(X0=-3.2, X1=3.2, Y0=-2.6, Y1=2.0, Z0=0.25, ZT=4.7, slope=48.0, over=0.3)

    def market_panels():
        """four roof panels: (name, hinge (bl), side sign, run). Two gables, ridges along Y at x = -1.6 / +1.6.
        Numbered from the viewer's left (+X) to right (-X) as seen from the front."""
        X0, X1 = MK["X0"], MK["X1"]
        return [("RoofPanel1", (X1, 0.0, MK["ZT"]), -1), ("RoofPanel2", (0.0, 0.0, MK["ZT"]), +1),
                ("RoofPanel3", (0.0, 0.0, MK["ZT"]), -1), ("RoofPanel4", (X0, 0.0, MK["ZT"]), +1)]

    def b_skylight_market(S):
        base, lit = S.add("Base"), S.add("stage1_lights")
        X0, X1, Y0, Y1, Z0, ZT = MK["X0"], MK["X1"], MK["Y0"], MK["Y1"], MK["Z0"], MK["ZT"]
        s = math.radians(MK["slope"])
        run = (X1 - X0) / 4.0
        rise = run * math.tan(s)
        cy = (Y0 + Y1) / 2
        D = Y1 - Y0
        panels = []
        for name, hinge, sgn in market_panels():
            # hinge on the wall top; the pivot sits at the hinge line, mid-depth
            panels.append((S.add("anim", pivot=(hinge[0], cy, hinge[2]), anim=name), hinge, sgn))
        aw = [S.add("anim", pivot=(-1.65 + 3.3 * j, Y1, 2.95), anim="Awning%d" % (j + 1)) for j in range(2)]
        ex, res = S.add("stage2_extras"), S.add("stage3_resident")
        plinth(base, 7.2, 7.1, mat="paving")
        base.bounds(-3.45, 3.45, -3.35, 3.35, 0.0, 0.26, "concrete")
        # hall walls: warm white with teal pilasters, coral base band
        base.bounds(X0, X1, Y0, Y1, Z0, ZT, "wall_white")
        base.bounds(X0 - 0.05, X1 + 0.05, Y0 - 0.05, Y1 + 0.05, Z0, Z0 + 0.45, "coral")
        base.bounds(X0 - 0.12, X1 + 0.12, Y0 - 0.12, Y1 + 0.12, ZT - 0.2, ZT, "trim")
        for x in (X0, -1.6, 1.6, X1):
            for y in (Y0, Y1):
                base.box((x, y, (Z0 + ZT) / 2), (0.36, 0.36, ZT - Z0), "teal")
        for y in (-1.25, 0.65):
            for x in (X0, X1):
                base.box((x, y, (Z0 + ZT) / 2), (0.3, 0.3, ZT - Z0), "teal")
        # front: two stall openings (lit) + tall glass entrance; clerestory band
        F = Y1
        for x in (-1.65, 1.65):
            band(base, lit, "front", F, x - 0.85, x + 0.85, 0.8, 2.55, step=0.85, sill=False, mullion="teal_dark")
            base.box((x, F + 0.35, 0.75), (1.75, 0.55, 1.0), "wood")                         # stall counter
            base.box((x, F + 0.35, 1.3), (1.85, 0.65, 0.1), "trim")
        door(base, "front", F, 0.0, Z0, w=0.95, h=2.7, mat="teal_dark", lit=lit, glass=True)
        band(base, lit, "front", F, -2.7, 2.7, 3.35, 4.25, step=0.68, sill=False, mullion="teal")
        band(base, lit, "right", X1, -2.0, 1.4, 3.35, 4.25, step=0.68, sill=False, mullion="teal")
        band(base, lit, "right", X1, -1.9, 1.3, 0.9, 2.5, step=1.1, mullion="teal")
        band(base, lit, "left", -X0, -1.4, 2.0, 3.35, 4.25, step=0.68, sill=False, mullion="teal")
        band(base, lit, "back", -Y0, -2.7, 2.7, 3.35, 4.25, step=0.9, sill=False, mullion="teal")
        # gable ends (front/back): glazed triangles with a teal frame, part of the static hall
        for gx in (-1.6, 1.6):
            for yy, dy in ((Y1, -0.08), (Y0, 0.08)):
                prof = [(-run, ZT), (run, ZT), (0, ZT + rise)]
                M = Matrix.Translation((gx, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z")
                base.prism_x([(-run + 0.05, ZT), (run - 0.05, ZT), (0, ZT + rise - 0.08)], yy - 0.1 + dy, yy + 0.1 + dy,
                             "glass_sky", M)
                lit.prism_x([(-run + 0.35, ZT + 0.12), (run - 0.35, ZT + 0.12), (0, ZT + rise - 0.45)],
                            yy - 0.13 + dy, yy + 0.13 + dy, "lit", M)
                base.box((gx, yy + dy, ZT + rise / 2), (0.1, 0.24, rise), "teal_dark")
        # roof panels (anim): glass sheet + teal ribs; outer panels carry the ridge caps
        L = run / math.cos(s)
        for pi, (b, hinge, sgn) in enumerate(panels):
            hx, _, hz = hinge
            # local frame: x along the slope (toward the ridge), y along the depth, z normal
            a = s if sgn > 0 else math.pi - s
            dirv = Vector((math.cos(a), 0, math.sin(a)))
            nrm = Vector((-math.sin(a), 0, math.cos(a))) * (1 if sgn > 0 else -1)
            Rm = Matrix((dirv, Vector((0, 1, 0)), nrm)).transposed()
            o = Vector((hx, cy, hz))
            ext0 = MK["over"] if pi in (0, 3) else 0.0
            mid = o + dirv * ((L - ext0) / 2) + nrm * 0.08
            b.box(mid, (L + ext0, D + 0.5, 0.1), "glass_sky", Rm)
            for k in range(4):
                yk = Y0 - 0.2 + (D + 0.4) * k / 3
                b.box(o + dirv * ((L - ext0) / 2) + nrm * 0.18 + Vector((0, yk - cy, 0)), (L + ext0, 0.14, 0.14), "teal_dark", Rm)
            b.box(o + dirv * (L - 0.06) + nrm * 0.16, (0.18, D + 0.5, 0.16), "teal", Rm)
            if pi in (0, 3):
                ridge = Vector((hx + sgn * run, cy, hz + rise + 0.12))
                b.cyl(ridge + Vector((0, -(D + 0.6) / 2, 0)), 0.16, D + 0.6, "teal", sides=6, R=rot_xyz(x=-90))
        # corner clock-less stair tower (front-left = -X) with a lit strip, cupola + pennant
        TX, TY, TW = -2.55, -1.95, 1.5
        base.cbox(TX, TY, TW, TW, Z0, 9.4, "teal", 0.12)
        base.bounds(TX - TW / 2 - 0.12, TX + TW / 2 + 0.12, TY - TW / 2 - 0.12, TY + TW / 2 + 0.12, 9.4, 9.62, "trim")
        band(base, lit, "front", TW / 2, -0.28, 0.28, 6.9, 8.9, C=(TX, TY), step=10, sill=False)
        band(base, lit, "right", TW / 2, -0.28, 0.28, 6.9, 8.9, C=(TX, TY), step=10, sill=False)
        band(base, lit, "left", TW / 2, -0.28, 0.28, 6.9, 8.9, C=(TX, TY), step=10, sill=False)
        for z in (6.55,):
            base.bounds(TX - TW / 2 - 0.06, TX + TW / 2 + 0.06, TY - TW / 2 - 0.06, TY + TW / 2 + 0.06, z, z + 0.16, "trim")
        for dx in (-0.5, 0.5):
            for dy in (-0.5, 0.5):
                base.box((TX + dx, TY + dy, 10.25), (0.14, 0.14, 1.3), "trim")
        lit.box((TX, TY, 10.2), (0.7, 0.7, 0.9), "lit")
        base.cyl((TX, TY, 10.9), 1.02, 1.3, "coral", sides=4, r2=0.06, R=rot_xyz(z=45))
        base.cyl((TX, TY, 12.15), 0.05, 1.5, "metal", sides=4)
        base.prism_x([(0, 0), (0.7, 0.18), (0, 0.42)], -0.03, 0.03, "sunny",
                     Matrix.Translation((TX, TY, 13.15)) @ Matrix.Rotation(math.radians(-90), 4, "Z"))
        # awnings (anim): pivot = wall line at the awning top; projecting toward +Y
        for j, b in enumerate(aw):
            x = -1.65 + 3.3 * j
            awning(b, "front", F, x - 1.0, x + 1.0, 2.95, 1.05, 0.45, [("coral", "sunny")[j], "trim"], 5)
        # stage 2: produce crates on the counters + planters
        fruit = ["coral", "sunny", "leaf", "flower_pink", "maple"]
        for x in (-1.65, 1.65):
            for i in range(3):
                ex.box((x - 0.55 + 0.55 * i, F + 0.35, 1.47), (0.46, 0.4, 0.22), "wood")
                for dxx in (-0.1, 0.1):
                    ex.ico((x - 0.55 + 0.55 * i + dxx, F + 0.35, 1.66), 0.12, fruit[(i + (x > 0) * 2) % 5], sub=1)
        planter_box(ex, (3.0, 2.85, 0.25), 0.6, 0.6, flowers=["flower_pink"])
        planter_box(ex, (-0.95, 2.95, 0.25), 0.5, 0.45, flowers=["sunny"])
        # stage 3: vendor
        person(res, (1.65, F + 1.05, 0.25), FRONT, shirt="sunny", s=0.62, apron=True)

    # ---- Celestial: Aurora Tower (sections rise, windows light floor by floor, aurora crown)
    TW_SECT = [  # w (octagon width), z0, z1, wall, chamfer
        (5.0, 4.15, 9.55, "teal", 1.1),
        (4.6, 9.55, 14.95, "mint", 1.0),
        (4.2, 14.95, 20.35, "lilac", 0.9),
    ]

    def b_aurora_tower(S):
        base, lit = S.add("Base"), S.add("stage1_lights")
        secs = [S.add("anim", pivot=(0, 0, z0), anim="Section%d" % k) for k, (w, z0, z1, wall, c) in enumerate(TW_SECT, 1)]
        wins = [S.add("anim", pivot=(0, 0, z0), anim="Windows%d" % k, star=1) for k, (w, z0, z1, wall, c) in enumerate(TW_SECT, 1)]
        ztop = TW_SECT[-1][2]
        crown = S.add("anim", pivot=(0, 0, ztop), anim="Crown")
        aur = S.add("anim", pivot=(0, 0, ztop + 2.35), anim="Aurora", star=1)
        plinth(base, 7.2, 7.2, mat="paving", c=0.6)
        base.cbox(0, 0, 6.9, 6.9, 0.0, 0.28, "concrete", 0.55)
        # podium (lobby, 1 tall storey) with a planted terrace on top
        PW, PD, Z0, ZP = 6.3, 5.7, 0.28, 3.9
        base.cbox(0, -0.1, PW, PD, Z0, ZP, "wall_white", 0.35)
        band(base, lit, "front", PD / 2 - 0.1, -2.5, -0.75, 0.75, 3.0, step=0.6, mullion="teal_dark")
        door(base, "front", PD / 2 - 0.1, 0.0, Z0, w=1.2, h=2.5, mat="teal", lit=lit, glass=True)
        band(base, lit, "front", PD / 2 - 0.1, 0.75, 2.5, 0.75, 3.0, step=0.6, mullion="teal_dark")
        canopy(base, "front", PD / 2 - 0.1, 0.0, 3.05, 2.6, 0.85, mat="coral")
        band(base, lit, "right", PW / 2, -2.0, 2.0, 0.75, 3.0, step=0.65, mullion="teal_dark")
        band(base, lit, "left", PW / 2, -2.0, 2.0, 0.75, 3.0, step=0.8, mullion="teal_dark")
        base.cbox(0, -0.1, PW + 0.3, PD + 0.3, ZP, ZP + 0.25, "trim", 0.45)
        base.cbox(0, -0.1, PW - 0.1, PD - 0.1, ZP + 0.25, ZP + 0.55, "wood", 0.3)
        base.cbox(0, -0.1, PW - 0.35, PD - 0.35, ZP + 0.55, ZP + 0.6, "leaf_light", 0.2)
        for (x, y) in ((2.45, 1.95), (-2.45, 1.95), (2.45, -2.25), (-2.45, -2.25)):
            base.ico((x, y, ZP + 1.05), 0.55, "leaf", sub=1, scale=(1, 1, 0.85), under="leaf_dark")
        lamp_post(base, lit, -3.0, 3.0, z=0.28, h=1.5)
        lamp_post(base, lit, 3.0, 3.0, z=0.28, h=1.5)
        # sections: octagon body, floor slabs (balconies), balustrade, window bands on 4 faces per floor
        for k, (w, z0, z1, wall, c) in enumerate(TW_SECT):
            sb, wl = secs[k], wins[k]
            fh = (z1 - z0) / 2
            sb.cbox(0, 0, w, w, z0, z1, wall, c)
            for f in range(2):
                zf = z0 + f * fh
                ow = w + (0.55 if k == 0 else 0.3)
                sb.cbox(0, 0, ow, ow, zf, zf + 0.2, "trim", c + 0.15)
                if f == 1:
                    sb.cbox(0, 0, ow - 0.02, ow - 0.02, zf + 0.2, zf + 0.62, "glass_sky", c + 0.14)
                    sb.cbox(0, 0, ow + 0.02, ow + 0.02, zf + 0.62, zf + 0.7, "metal", c + 0.16)
                face = w / 2
                fw = w - 2 * c - 0.3
                v0, v1 = zf + 0.75 - z0, zf + fh - 0.35 - z0
                for side in ("front", "back", "left", "right"):
                    R, at = facade(side, face)
                    sb.box(at(0, 0.03, z0 + (v0 + v1) / 2), (fw, 0.1, v1 - v0), "glass_dark", R)
                    wl.box(at(0, 0.095, z0 + (v0 + v1) / 2), (fw - 0.06, 0.03, v1 - v0 - 0.06), "lit", R)
                    for i in (-1, 1):
                        sb.box(at(i * fw / 6, 0.1, z0 + (v0 + v1) / 2), (0.12, 0.1, v1 - v0), "trim", R)
            sb.cbox(0, 0, w + 0.25, w + 0.25, z1 - 0.18, z1, "trim", c + 0.1)
        # crown: ring slab + 8 aurora fins (tilted out) + spire with a star
        cb = crown
        z = ztop
        cb.cbox(0, 0, 4.4, 4.4, z, z + 0.3, "trim", 1.0)
        cb.cyl((0, 0, z + 0.3), 1.35, 0.8, "teal_dark", sides=8)
        fins = ["teal", "mint", "lilac", "flower_pink", "teal", "mint", "lilac", "sunny"]
        for i in range(8):
            a = 22.5 + 45 * i
            r = 1.65
            hfin = 3.0 if i % 2 == 0 else 2.3
            Rz = rot_xyz(z=a)
            prof = [(-0.32, 0.0), (0.32, 0.0), (0.12, hfin), (-0.05, hfin * 0.92)]   # (along tangent, up)
            M = Matrix.Translation((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z + 0.25)) \
                @ Rz.to_4x4() @ Matrix.Rotation(math.radians(14), 4, "Y")
            # prism_x extrudes along local X = radial thickness after the rotations; profile (y, z) = (tangent, up)
            cb.prism_x(prof, -0.09, 0.09, fins[i], M)
        cb.cyl((0, 0, z + 1.1), 0.55, 3.6, "trim", sides=8, r2=0.08)
        cb.ico((0, 0, z + 4.95), 0.42, "sunny", sub=1, scale=(1, 1, 1.25))
        # aurora: glowing halo ring (12 segments) + small orbit beads
        zr = z + 2.35
        n = 12
        for i in range(n):
            a = 2 * math.pi * (i + 0.5) / n
            L = 2 * 2.3 * math.sin(math.pi / n) + 0.05
            aur.box((2.3 * math.cos(a), 2.3 * math.sin(a), zr), (0.22, L, 0.22), "aurora", rot_xyz(z=math.degrees(a)))
        # stage 2 skipped (10-part cap); residents on the podium terrace would float during the rise anyway

    # ---- Celestial: Sky Garden Spire (terraces fan out and bloom, a light ribbon climbs)
    SP_TERR = [(20.0, 5.0), (105.0, 9.3), (190.0, 13.6), (275.0, 17.9)]   # azimuth deg (from +X toward +Y), slab z
    SP_RIB = [(1.2, 8.4), (8.4, 15.6), (15.6, 22.6)]                     # ribbon segments z0, z1
    SP_CORE = 1.55

    def b_garden_spire(S):
        base, lit = S.add("Base"), S.add("stage1_lights")
        terr = [S.add("anim", pivot=(0, 0, z), anim="Terrace%d" % k) for k, (a, z) in enumerate(SP_TERR, 1)]
        ribs = [S.add("anim", pivot=(0, 0, z0), anim="Ribbon%d" % k, star=1) for k, (z0, z1) in enumerate(SP_RIB, 1)]
        ex = S.add("stage2_extras")
        # round garden plinth: paving octagon + lawn ring + flower beds
        base.prism(ngon_pts(0, 0, 3.65, 12, 15), 0.0, 0.25, "paving")
        base.prism(ngon_pts(0, 0, 3.35, 12, 15), 0.25, 0.33, "leaf_light")
        base.bounds(-0.65, 0.65, 1.0, 3.6, 0.25, 0.36, "paving")                    # path to the door
        # core: 8-sided warm white column with glass slots
        ZC = 22.9
        base.prism(ngon_pts(0, 0, SP_CORE, 8, 22.5), 0.25, ZC, "mint")
        for k in range(4):
            a = 90 * k
            R = rot_xyz(z=a - 90)
            d = SP_CORE * math.cos(math.radians(22.5)) + 0.02
            p = Vector((d * math.cos(math.radians(a)), d * math.sin(math.radians(a)), 0))
            base.box((p.x, p.y, 12.0), (0.46, 0.1, 19.0), "glass_dark", R)
            q = Vector(((d + 0.1) * math.cos(math.radians(a)), (d + 0.1) * math.sin(math.radians(a)), 0))
            for zz in (3.0, 7.2, 11.5, 15.8, 20.0):
                lit.box((q.x, q.y, zz), (0.36, 0.04, 1.6), "lit", R)
        for zz in (4.6, 8.9, 13.2, 17.5, 21.8):
            base.prism(ngon_pts(0, 0, SP_CORE + 0.12, 8, 22.5), zz - 0.12, zz + 0.12, "trim")
        # entrance: glass door + round canopy
        d = SP_CORE * math.cos(math.radians(22.5))
        base.box((0, d + 0.02, 1.35), (0.85, 0.12, 2.1), "trim")
        base.box((0, d + 0.07, 1.3), (0.65, 0.1, 1.9), "glass_dark")
        lit.box((0, d + 0.13, 1.3), (0.6, 0.03, 1.85), "lit")
        base.cyl((0, d + 0.45, 2.45), 0.95, 0.16, "teal", sides=8, scale=(1, 0.6, 1))
        # crown (static): a blooming flower on a teal stem cone: 6 petals open outward around a sunny bud
        base.prism(ngon_pts(0, 0, SP_CORE + 0.3, 8, 22.5), ZC, ZC + 0.3, "trim")
        base.cyl((0, 0, ZC + 0.3), 1.1, 1.2, "teal", sides=8, r2=0.7)
        for k in range(6):
            a = 30 + 60 * k
            M = Matrix.Translation((0, 0, ZC + 1.2)) @ rot_xyz(z=a).to_4x4() @ Matrix.Rotation(math.radians(-90), 4, "Z")
            prof = [(0.2, 0.0), (1.2, 0.75), (1.75, 1.75), (1.1, 2.3), (0.45, 1.3)]   # (radial, up), open petal
            base.prism_x(prof, -0.11, 0.11, ("coral", "flower_pink")[k % 2], M)
        for k in range(4):
            a = 90 * k
            M = Matrix.Translation((0, 0, ZC + 0.35)) @ rot_xyz(z=a).to_4x4() @ Matrix.Rotation(math.radians(-90), 4, "Z")
            base.prism_x([(0.9, 0.0), (1.9, 0.25), (2.05, 0.55), (1.0, 0.45)], -0.09, 0.09, "leaf", M)
        base.cyl((0, 0, ZC + 1.2), 0.18, 1.3, "leaf_dark", sides=6)
        base.ico((0, 0, ZC + 2.75), 0.62, "sunny", sub=2, scale=(1, 1, 1.05), under="coral", cut=-0.55)
        # terraces (anim): slab cantilevered from the core toward the azimuth, lawn, rim, tree / bushes, vines
        for k, (a, z) in enumerate(SP_TERR):
            t = terr[k]
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            off = 1.3
            cx, cy = off * ca, off * sa
            r = 2.3
            pts = ngon_pts(cx, cy, r, 10, a + 18)
            t.prism(pts, z - 0.35, z, "concrete")
            t.prism(ngon_pts(cx, cy, r + 0.08, 10, a + 18), z, z + 0.42, ("wood", "trim", "wood", "trim")[k])
            t.prism(ngon_pts(cx, cy, r - 0.1, 10, a + 18), z + 0.42, z + 0.48, "leaf_light")
            # tree (or a big bush on alternate terraces) on the outer side
            tx, ty = (off + 0.9) * ca, (off + 0.9) * sa
            if k % 2 == 0:
                tree(t, tx, ty, z + 0.48, h=2.6, r=0.95, mat="leaf", under="leaf_dark")
            else:
                tree(t, tx, ty, z + 0.48, h=2.2, r=0.8, mat="leaf_light", under="leaf")
            px, py = (off + 0.7) * math.cos(math.radians(a + 60)), (off + 0.7) * math.sin(math.radians(a + 60))
            t.ico((px, py, z + 0.75), 0.42, "leaf", sub=1, scale=(1, 1, 0.8), under="leaf_dark")
            qx, qy = (off + 0.6) * math.cos(math.radians(a - 60)), (off + 0.6) * math.sin(math.radians(a - 60))
            t.ico((qx, qy, z + 0.7), 0.32, ("flower_pink", "sunny", "flower_pink", "sunny")[k], sub=1, scale=(1, 1, 0.8))
            for da in (-35, 0, 35):
                vx = cx + (r - 0.02) * math.cos(math.radians(a + da))
                vy = cy + (r - 0.02) * math.sin(math.radians(a + da))
                t.box((vx, vy, z - 0.45 - 0.2 * (da == 0)), (0.4, 0.14, 0.9 + 0.4 * (da == 0)), "leaf_dark",
                      rot_xyz(z=a + da - 90))
        # light ribbon (anim): helix strip around the core, 3 segments, 14 pieces per turn
        RR = SP_CORE + 0.28
        turn = 7.2      # studs per turn
        for k, (z0, z1) in enumerate(SP_RIB):
            rb = ribs[k]
            steps = int(round((z1 - z0) / turn * 14))
            for i in range(steps):
                za, zb = z0 + (z1 - z0) * i / steps, z0 + (z1 - z0) * (i + 1) / steps
                aa = 2 * math.pi * (za - SP_RIB[0][0]) / turn
                ab = 2 * math.pi * (zb - SP_RIB[0][0]) / turn
                pa = Vector((RR * math.cos(aa), RR * math.sin(aa), za))
                pb = Vector((RR * math.cos(ab), RR * math.sin(ab), zb))
                mid = (pa + pb) / 2
                dv = pb - pa
                L = dv.length + 0.06
                yaw = math.degrees(math.atan2(dv.y, dv.x))
                pitch = math.degrees(math.atan2(dv.z, math.hypot(dv.x, dv.y)))
                rb.box(mid, (L, 0.12, 0.3), "ribbon", rot_xyz(z=yaw) @ rot_xyz(y=-pitch))
        # stage 2 (ground): flower beds + benches
        for i in range(8):
            a = math.radians(30 + 45 * i)
            ex.ico((2.9 * math.cos(a), 2.9 * math.sin(a), 0.42), 0.18, ("flower_pink", "sunny")[i % 2], sub=1)
            ex.ico((2.55 * math.cos(a + 0.35), 2.55 * math.sin(a + 0.35), 0.33), 0.3, "leaf", sub=1, scale=(1, 1, 0.7))
        for sx in (-1.0, 1.0):
            ex.box((sx * 2.0, 1.8, 0.6), (0.9, 0.4, 0.1), "wood", rot_xyz(z=sx * 30))
            ex.box((sx * 2.0, 1.8, 0.45), (0.8, 0.3, 0.3), "metal", rot_xyz(z=sx * 30))

    BUILD_FN = {
        "md_maple_bungalow": b_maple_bungalow, "md_corner_cafe": b_corner_cafe,
        "md_balcony_row": b_balcony_row, "md_pocket_park": b_pocket_park,
        "md_lantern_lofts": b_lantern_lofts, "md_skylight_market": b_skylight_market,
        "md_aurora_tower": b_aurora_tower, "md_garden_spire": b_garden_spire,
    }

    # -------------------------------------------------------------- materials
    def srgb_to_lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    def make_materials(img):
        mats = {}
        for name, hx, emis in PALETTE:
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
                bsdf.inputs["Roughness"].default_value = 0.7
            if emis:
                if "Emission Color" in bsdf.inputs:
                    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = 1.2
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
            rgb = hex_rgb(hx)
            m.diffuse_color = (srgb_to_lin(rgb[0]), srgb_to_lin(rgb[1]), srgb_to_lin(rgb[2]), 1.0)
            mats[name] = m
        return mats

    def get_palette_image(path):
        img = bpy.data.images.get("hac_modern_palette.png")
        if img is None:
            img = bpy.data.images.load(path)
        else:
            img.filepath = path
            img.reload()
        return img

    # -------------------------------------------------------------- build
    def purge_orphans():
        for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights, bpy.data.actions):
            for d in list(coll):
                if d.users == 0:
                    coll.remove(d)

    def build():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        os.makedirs(EXPORT, exist_ok=True)
        pal_path = os.path.join(EXPORT, "hac_modern_palette.png")
        palette_png(pal_path)
        mats = make_materials(get_palette_image(pal_path))
        sc = bpy.context.scene
        sc.name = "hac_modern"
        sc.render.fps = FPS
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            coll = bpy.data.collections.new(bid)
            sc.collection.children.link(coll)
            S = Parts(bid)
            BUILD_FN[bid](S)
            objs = []
            for b, meta in S.parts:
                if b.tris() == 0:
                    b.bm.free()
                    continue
                ob = b.finish(coll, mats)
                ob["hac_role"] = meta["role"]
                ob["hac_group"] = meta["group"]
                ob["hac_anim"] = meta["animPart"] or ""
                ob["hac_star"] = meta["starStage"] or 0
                objs.append((ob, meta))
            info[bid] = objs
        return sc, info

    def ob_stats(ob):
        me = ob.data
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        M = ob.matrix_world
        pts = [M @ v.co for v in me.vertices]
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        return tris, lo, hi

    def stats(info, verbose=True):
        bpy.context.view_layer.update()
        out = {}
        ok = True
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            objs = info[bid]
            T, LO, HI = 0, [1e9] * 3, [-1e9] * 3
            rows = []
            for ob, meta in objs:
                t, lo, hi = ob_stats(ob)
                T += t
                LO = [min(a, b) for a, b in zip(LO, lo)]
                HI = [max(a, b) for a, b in zip(HI, hi)]
                rows.append((ob.name, t, [round(x, 2) for x in lo], [round(x, 2) for x in hi]))
            size = [HI[i] - LO[i] for i in range(3)]
            fx = max(abs(LO[0]), abs(HI[0])) * 2
            fy = max(abs(LO[1]), abs(HI[1])) * 2
            good = T <= BUDGET[rar] and fx <= FOOTPRINT + 1e-6 and fy <= FOOTPRINT + 1e-6 and HI[2] <= hmax + 1e-6 \
                and len(objs) <= MAX_PARTS and LO[2] >= -1e-6
            ok = ok and good
            out[bid] = {"tris": T, "budget": BUDGET[rar], "parts": len(objs), "height": round(HI[2], 2),
                        "maxHeight": hmax, "footprint": [round(fx, 2), round(fy, 2)], "ok": good,
                        "objects": {r[0]: r[1] for r in rows}}
            if verbose:
                print("[modern] %-20s %-9s tris %4d/%4d parts %2d height %5.2f/%4.1f footprint %.2f x %.2f %s"
                      % (bid, rar, T, BUDGET[rar], len(objs), HI[2], hmax, fx, fy, "OK" if good else "OVER"))
                for r in rows:
                    print("           %-40s %4d  %s %s" % r)
        return out, ok

    # -------------------------------------------------------------- render helpers
    LABEL_COLOUR = (0.13, 0.17, 0.25, 1.0)

    def flat_material(name, rgb, emit=False):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        if emit:
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (*rgb, 1.0)
            nt.links.new(em.outputs[0], out.inputs["Surface"])
        else:
            b = nt.nodes.new("ShaderNodeBsdfPrincipled")
            b.inputs["Base Color"].default_value = (*rgb, 1.0)
            b.inputs["Roughness"].default_value = 0.95
            nt.links.new(b.outputs[0], out.inputs["Surface"])
        return m

    def new_render_scene(name, res):
        old = bpy.data.scenes.get(name)
        if old:
            for ob in list(old.collection.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.scenes.remove(old)
        sc = bpy.data.scenes.new(name)
        sc.render.engine = "BLENDER_EEVEE"
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.resolution_percentage = 100
        sc.render.film_transparent = False
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.render.fps = FPS
        try:
            sc.eevee.taa_render_samples = 32
        except Exception:
            pass
        w = bpy.data.worlds.get("hac_world") or bpy.data.worlds.new("hac_world")
        w.use_nodes = True
        bg = w.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.62, 0.80, 0.95, 1.0)
            bg.inputs["Strength"].default_value = 0.55
        sc.world = w
        coll = sc.collection
        # ground + lights
        me = bpy.data.meshes.new(name + "_floor")
        s = 200.0
        me.from_pydata([(-s, -s, -0.02), (s, -s, -0.02), (s, s, -0.02), (-s, s, -0.02)], [], [(0, 1, 2, 3)])
        me.materials.append(flat_material("hac_ground", (0.36, 0.62, 0.27)))
        coll.objects.link(bpy.data.objects.new(name + "_floor", me))
        sun = bpy.data.lights.new(name + "_sun", "SUN")
        sun.energy = 2.6
        sun.angle = math.radians(6)
        so = bpy.data.objects.new(name + "_sun", sun)
        so.rotation_euler = (math.radians(48), 0.0, math.radians(145))
        coll.objects.link(so)
        fill = bpy.data.lights.new(name + "_fill", "SUN")
        fill.energy = 0.7
        fill.specular_factor = 0.0
        try:
            fill.use_shadow = False
        except Exception:
            pass
        fo = bpy.data.objects.new(name + "_fill", fill)
        fo.rotation_euler = (math.radians(60), 0.0, math.radians(-110))
        coll.objects.link(fo)
        return sc

    def tile(sc, x, y, rz=0.0):
        me = bpy.data.meshes.new("tile")
        h = 3.95
        me.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(flat_material("hac_tile", (0.55, 0.80, 0.42)))
        ob = bpy.data.objects.new("tile", me)
        ob.location = (x, y, -0.005)
        ob.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(ob)

    def place_copy(sc, bid, x, y, rz, include=None):
        """linked duplicates of a building's objects at rest pose under an empty at (x, y) rotated rz"""
        emp = bpy.data.objects.new("inst_" + bid, None)
        emp.location = (x, y, 0)
        emp.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(emp)
        for ob in bpy.data.collections[bid].objects:
            if include and ob["hac_group"] not in include:
                continue
            c = ob.copy()
            if c.animation_data:
                c.animation_data_clear()
            c.location = ob.location.copy() if ob["hac_group"] != "Anim" else Vector(ob.get("hac_rest_loc", ob.location))
            c.rotation_euler = (0, 0, 0)
            c.scale = (1, 1, 1)
            c.parent = emp
            sc.collection.objects.link(c)
        return emp

    def label(sc, text, x, y, elev, size=0.75):
        lm = flat_material("hac_label", LABEL_COLOUR[:3], emit=True)
        cu = bpy.data.curves.new("label", "FONT")
        cu.body = text
        cu.align_x = "CENTER"
        cu.align_y = "TOP"
        cu.size = size
        ob = bpy.data.objects.new("label", cu)
        ob.data.materials.append(lm)
        ob.visible_shadow = False
        ob.location = (x, y, 2.1)
        ob.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
        sc.collection.objects.link(ob)

    def ortho_camera(sc, cx, zc, elev, scale, d=120.0, az=0.0):
        cam = bpy.data.cameras.new("cam")
        cam.type = "ORTHO"
        cam.ortho_scale = scale
        cam.clip_end = 1000
        co = bpy.data.objects.new("cam", cam)
        e = math.radians(elev)
        co.location = (cx, d * math.cos(e), zc + d * math.sin(e))
        co.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def persp_camera(sc, target, dist, elev, az, lens=50):
        cam = bpy.data.cameras.new("pcam")
        cam.lens = lens
        cam.clip_end = 1000
        co = bpy.data.objects.new("pcam", cam)
        e, a = math.radians(elev), math.radians(az)
        t = Vector(target)
        co.location = t + Vector((dist * math.cos(e) * math.sin(a), dist * math.cos(e) * math.cos(a), dist * math.sin(e)))
        d = (t - co.location).normalized()
        co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def do_render(sc, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        sc.render.filepath = path
        win = bpy.context.window
        prev = win.scene if win else None
        if win:
            win.scene = sc
        bpy.ops.render.render(write_still=True, scene=sc.name)
        if win and prev:
            win.scene = prev
        return path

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

    def stitch(paths, dst, horizontal=True):
        import numpy as np
        arrs = []
        for p in paths:
            img = bpy.data.images.load(p, check_existing=False)
            iw, ih = img.size
            a = np.empty(iw * ih * 4, dtype=np.float32)
            img.pixels.foreach_get(a)
            arrs.append(a.reshape(ih, iw, 4))
            bpy.data.images.remove(img)
        full = np.concatenate(arrs, axis=1) if horizontal else np.concatenate(list(reversed(arrs)), axis=0)
        h, w = full.shape[0], full.shape[1]
        out = bpy.data.images.new("hac_stitch_tmp", w, h, alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = dst
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        for p in paths:
            os.remove(p)

    LINEUP_RZ = 32.0
    LINEUP_X = [0.0, 9.0, 20.5, 29.5, 41.0, 50.0, 61.5, 70.5]

    def render_lineup(tag):
        sc = new_render_scene("render_lineup", (3200, 1300))
        elev = 24.0
        n = len(BUILDINGS)
        for i, (bid, name, fam, rar, sig, hmax) in enumerate(BUILDINGS):
            x = LINEUP_X[n - 1 - i]          # camera looks from +Y: image right = world -X, so Rare sits at max x
            tile(sc, x, 0, LINEUP_RZ)
            place_copy(sc, bid, x, 0, LINEUP_RZ)
            label(sc, "%s\n%s" % (name, rar), x, 8.6, elev, 0.85)
        cx = (LINEUP_X[0] + LINEUP_X[-1]) / 2
        ortho_camera(sc, cx, 10.0, elev, 82.0)
        p = os.path.join(EVID, "modern_%s.png" % tag)
        do_render(sc, p)
        greyscale_copy(p, os.path.join(EVID, "modern_%s_grey.png" % tag))
        return p

    def render_beauty(bid):
        hmax = [b for b in BUILDINGS if b[0] == bid][0][5]
        tall = hmax > 20
        sc = new_render_scene("render_beauty", (1400, 1750) if tall else (1600, 1400))
        tile(sc, 0, 0, 0)
        place_copy(sc, bid, 0, 0, 0)
        if tall:
            persp_camera(sc, (0, 0, 12.0), 50.0, 30.0, -38.0, lens=50)
        else:
            persp_camera(sc, (0, 0, 7.0), 36.0, 32.0, -38.0, lens=50)
        p = os.path.join(EVID, "modern_beauty_%s.png" % bid)
        return do_render(sc, p)

    # ============================================================== signature motions
    EASE_TO_BL = {
        "linear": ("LINEAR", "AUTO"), "constant": ("CONSTANT", "AUTO"),
        "sine_in": ("SINE", "EASE_IN"), "sine_out": ("SINE", "EASE_OUT"), "sine_inout": ("SINE", "EASE_IN_OUT"),
        "quad_in": ("QUAD", "EASE_IN"), "quad_out": ("QUAD", "EASE_OUT"), "quad_inout": ("QUAD", "EASE_IN_OUT"),
        "cubic_out": ("CUBIC", "EASE_OUT"), "back_out": ("BACK", "EASE_OUT"),
    }
    BL_TO_EASE = {v: k for k, v in EASE_TO_BL.items()}


def key(t, pos, rot=(0, 0, 0), scale=(1, 1, 1), ease="sine_inout", fade=0.0):
    if isinstance(scale, (int, float)):
        scale = (scale, scale, scale)
    return {"t": round(t, 4), "pos": [float(v) for v in pos], "rotDeg": [float(v) for v in rot],
            "scale": [float(v) for v in scale], "ease": ease, "fade": float(fade)}


def add(p, d):
    return [p[0] + d[0], p[1] + d[1], p[2] + d[2]]


def reduced_tracks(pieces, lights, accent=None):
    """<= 0.5 s: shells fade in place (0.6 -> 0), lights simply switch on, one soft accent"""
    tr = {}
    for name, piv in pieces.items():
        if name in lights:
            tr[name] = [key(0.0, piv, ease="constant", fade=1.0), key(0.15, piv, ease="linear", fade=1.0),
                        key(0.35, piv, ease="constant")]
        elif name == accent:
            tr[name] = [key(0.0, piv, scale=0.92, ease="sine_inout", fade=0.5), key(0.4, piv, ease="constant")]
        else:
            tr[name] = [key(0.0, piv, ease="linear", fade=0.6), key(0.3, piv, ease="constant")]
    return tr


def motion_lofts(P):
    F = {}
    T = [0.15, 0.75, 1.35]
    full = {}
    for k in (1, 2, 3):
        p, t = P["Floor%d" % k], T[k - 1]
        full["Floor%d" % k] = [
            key(0.0, p, scale=(0.9, 0.08, 0.9), ease="constant", fade=1.0),
            key(t, p, scale=(0.9, 0.08, 0.9), ease="quad_out"),
            key(t + 0.24, p, scale=(1.05, 1.12, 1.05), ease="sine_inout"),
            key(t + 0.4, p, scale=(0.98, 0.95, 0.98), ease="sine_inout"),
            key(t + 0.52, p, ease="constant") if k < 3 else key(t + 0.52, p, ease="sine_inout"),
        ]
        if k < 3:
            full["Floor%d" % k] += []
        w = P["Windows%d" % k]
        full["Windows%d" % k] = [
            key(0.0, w, ease="constant", fade=1.0),
            key(t + 0.55, w, scale=0.94, ease="linear", fade=1.0),
            key(t + 0.67, w, scale=1.03, ease="sine_inout"),
            key(t + 0.8, w, ease="constant"),
        ]
    # settle: the stack takes one soft breath after the last window row lights
    f3 = full["Floor3"]
    f3.append(key(2.1, P["Floor3"], scale=(1.02, 1.04, 1.02), ease="sine_inout"))
    f3.append(key(2.4, P["Floor3"], ease="constant"))
    markers = {"start": 0.0, "floor1": T[0], "floor2": T[1], "floor3": T[2], "settle": 2.4, "end": 2.6}
    red = reduced_tracks(P, {"Windows1", "Windows2", "Windows3"})
    rmark = {"start": 0.0, "floor1": 0.0, "floor2": 0.0, "floor3": 0.0, "settle": 0.35, "end": 0.45}
    return ["start", "floor1", "floor2", "floor3", "settle", "end"], (full, markers), (red, rmark)


def motion_market(P, folded):
    T = [0.2, 0.5, 0.8, 1.1]
    full = {}
    for k in (1, 2, 3, 4):
        n = "RoofPanel%d" % k
        p, t, fz = P[n], T[k - 1], folded[n]
        over = -math.copysign(7.0, fz)
        full[n] = [
            key(0.0, p, rot=(0, 0, fz), scale=0.9, ease="constant", fade=1.0),
            key(t, p, rot=(0, 0, fz), scale=0.9, ease="quad_out"),
            key(t + 0.38, p, rot=(0, 0, over), scale=1.0, ease="sine_inout"),
            key(t + 0.56, p, ease="constant"),
        ]
    for j in (1, 2):
        n = "Awning%d" % j
        p, t = P[n], 1.75 + 0.22 * (j - 1)
        full[n] = [
            key(0.0, p, scale=(1, 1, 0.04), ease="constant", fade=1.0),
            key(t, p, scale=(1, 1, 0.04), ease="quad_out"),
            key(t + 0.32, p, scale=(1.0, 1.0, 1.1), ease="sine_inout"),
            key(t + 0.48, p, ease="constant"),
        ]
    markers = {"start": 0.0, "panel1": T[0], "panel2": T[1], "panel3": T[2], "panel4": T[3], "awnings": 1.75,
               "settle": 2.45, "end": 2.7}
    red = reduced_tracks(P, set(), accent="Awning1")
    rmark = {m: 0.0 for m in markers}
    rmark.update({"settle": 0.4, "end": 0.45})
    return ["start", "panel1", "panel2", "panel3", "panel4", "awnings", "settle", "end"], (full, markers), (red, rmark)


def motion_tower(P, heights):
    T = [0.1, 0.65, 1.2]
    full = {}
    for k in (1, 2, 3):
        n = "Section%d" % k
        p, t, h = P[n], T[k - 1], heights[n]
        low = add(p, (0, -h, 0))
        full[n] = [
            key(0.0, low, ease="constant", fade=1.0),
            key(t, low, ease="quad_out"),
            key(t + 0.42, add(p, (0, 0.3, 0)), scale=(0.98, 1.03, 0.98), ease="sine_inout"),
            key(t + 0.6, p, ease="constant"),
        ]
        w = P["Windows%d" % k]
        full["Windows%d" % k] = [
            key(0.0, w, ease="constant", fade=1.0),
            key(t + 0.6, w, scale=0.95, ease="linear", fade=1.0),
            key(t + 0.72, w, scale=1.02, ease="sine_inout"),
            key(t + 0.85, w, ease="constant"),
        ]
    c = P["Crown"]
    full["Crown"] = [
        key(0.0, c, rot=(0, -90, 0), scale=0.15, ease="constant", fade=1.0),
        key(1.85, c, rot=(0, -90, 0), scale=0.15, ease="quad_out"),
        key(2.3, c, rot=(0, 10, 0), scale=1.08, ease="sine_inout"),
        key(2.5, c, ease="constant"),
    ]
    a = P["Aurora"]
    full["Aurora"] = [
        key(0.0, a, rot=(0, -120, 0), scale=0.3, ease="constant", fade=1.0),
        key(2.3, a, rot=(0, -120, 0), scale=0.3, ease="back_out"),
        key(2.75, a, rot=(0, -10, 0), scale=1.0, ease="sine_inout"),
        key(3.05, a, ease="constant"),
    ]
    markers = {"start": 0.0, "floor1": T[0], "floor2": T[1], "floor3": T[2], "crown": 1.85, "settle": 3.05, "end": 3.3}
    red = reduced_tracks(P, {"Windows1", "Windows2", "Windows3"}, accent="Aurora")
    rmark = {m: 0.0 for m in markers}
    rmark.update({"settle": 0.4, "end": 0.45})
    return ["start", "floor1", "floor2", "floor3", "crown", "settle", "end"], (full, markers), (red, rmark)


def motion_spire(P, az):
    T = [0.15, 0.55, 0.95, 1.35]
    full = {}
    for k in (1, 2, 3, 4):
        n = "Terrace%d" % k
        p, t = P[n], T[k - 1]
        start_rot = -(az[n] - az["Terrace1"])     # all terraces start aligned with terrace 1, then fan out
        full[n] = [
            key(0.0, p, rot=(0, start_rot, 0), scale=0.3, ease="constant", fade=1.0),
            key(t, p, rot=(0, start_rot, 0), scale=0.3, ease="quad_out"),
            key(t + 0.5, p, rot=(0, 6, 0), scale=1.07, ease="sine_inout"),
            key(t + 0.7, p, ease="constant"),
        ]
    for k in (1, 2, 3):
        n = "Ribbon%d" % k
        p, t = P[n], 1.55 + 0.38 * (k - 1)
        full[n] = [
            key(0.0, p, scale=(1, 0.04, 1), ease="constant", fade=1.0),
            key(t, p, scale=(1, 0.04, 1), ease="quad_out"),
            key(t + 0.42, p, scale=(1, 1.03, 1), ease="sine_inout"),
            key(t + 0.52, p, ease="constant"),
        ]
    markers = {"start": 0.0, "terrace1": T[0], "terrace2": T[1], "terrace3": T[2], "terrace4": T[3], "ribbon": 1.55,
               "settle": 2.85, "end": 3.1}
    red = reduced_tracks(P, {"Ribbon1", "Ribbon2", "Ribbon3"})
    rmark = {m: 0.0 for m in markers}
    rmark.update({"settle": 0.35, "end": 0.45})
    return ["start", "terrace1", "terrace2", "terrace3", "terrace4", "ribbon", "settle", "end"], (full, markers), (red, rmark)


def ease_fn(name, u):
    if name == "linear":
        return u
    if name == "constant":
        return 0.0
    if name == "sine_in":
        return 1 - math.cos(u * math.pi / 2)
    if name == "sine_out":
        return math.sin(u * math.pi / 2)
    if name == "sine_inout":
        return -(math.cos(math.pi * u) - 1) / 2
    if name == "quad_in":
        return u * u
    if name == "quad_out":
        return 1 - (1 - u) * (1 - u)
    if name == "quad_inout":
        return 2 * u * u if u < 0.5 else 1 - (-2 * u + 2) ** 2 / 2
    if name == "cubic_out":
        return 1 - (1 - u) ** 3
    if name == "back_out":
        c1 = 1.70158
        return 1 + (c1 + 1) * (u - 1) ** 3 + c1 * (u - 1) ** 2
    raise ValueError(name)


def eval_track(keys, t, field, i):
    def g(k):
        return k[field] if field == "fade" else k[field][i]
    if t <= keys[0]["t"]:
        return g(keys[0])
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            u = (t - a["t"]) / (b["t"] - a["t"])
            return g(a) + (g(b) - g(a)) * ease_fn(a["ease"], u)
    return g(keys[-1])


if IN_BLENDER:

    def channelbag_fcurves(action):
        try:
            from bpy_extras import anim_utils
            if len(action.slots) > 0:
                cb = anim_utils.action_get_channelbag_for_slot(action, action.slots[0])
                if cb is not None:
                    return list(cb.fcurves)
        except Exception:
            pass
        return list(getattr(action, "fcurves", []))

    def author_action(ob, act_name, keys, markers):
        act = bpy.data.actions.new(act_name)
        act.use_fake_user = True
        if ob.animation_data is None:
            ob.animation_data_create()
        ob.animation_data.action = act
        for k in keys:
            f = k["t"] * FPS
            ob.location = rbx_to_bl_pos(k["pos"])
            ob.rotation_euler = rbx_to_bl_rot(k["rotDeg"])
            ob.scale = rbx_to_bl_scale(k["scale"])
            ob["fade"] = float(k["fade"])
            for path in ("location", "rotation_euler", "scale", '["fade"]'):
                ob.keyframe_insert(data_path=path, frame=f)
        fcs = channelbag_fcurves(act)
        assert fcs, act_name
        for fc in fcs:
            assert len(fc.keyframe_points) == len(keys), (act_name, fc.data_path, len(fc.keyframe_points), len(keys))
            for kp, k in zip(fc.keyframe_points, keys):
                interp, easing = EASE_TO_BL[k["ease"]]
                kp.interpolation = interp
                kp.easing = easing
                if interp == "BACK":
                    kp.back = 1.70158
            fc.update()
        for m, t in markers.items():
            pm = act.pose_markers.new(m)
            pm.frame = int(round(t * FPS))
        return act

    def anim_objects(bid):
        return {ob["hac_anim"]: ob for ob in bpy.data.collections[bid].objects if ob["hac_group"] == "Anim"}

    def build_motions():
        """author full + reduced actions per signature building (keys in Roblox axes, converted to Blender)"""
        authored = {}
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            if not sig:
                continue
            objs = anim_objects(bid)
            P = {n: [round(v, 4) for v in bl_to_rbx_pos(ob["hac_rest_loc"])] for n, ob in objs.items()}
            if bid == "md_lantern_lofts":
                names, full, red = motion_lofts(P)
            elif bid == "md_skylight_market":
                s = MK["slope"]
                # a panel hinged at the +X wall slopes up toward -X: flattening it is a +Z (Roblox) roll; and vice versa
                folded = {n: (s if sgn < 0 else -s) for n, h, sgn in market_panels()}
                names, full, red = motion_market(P, folded)
            elif bid == "md_aurora_tower":
                hts = {"Section%d" % k: TW_SECT[k - 1][2] - TW_SECT[k - 1][1] for k in (1, 2, 3)}
                names, full, red = motion_tower(P, hts)
            elif bid == "md_garden_spire":
                az = {"Terrace%d" % k: SP_TERR[k - 1][0] for k in (1, 2, 3, 4)}
                names, full, red = motion_spire(P, az)
            for vname, (tracks, markers) in (("full", full), ("reduced", red)):
                assert set(tracks) == set(objs), (bid, set(tracks) ^ set(objs))
                assert list(markers) == names, (bid, vname)
                for part, keys in tracks.items():
                    last = keys[-1]
                    assert last["fade"] == 0 and last["rotDeg"] == [0, 0, 0] and last["scale"] == [1, 1, 1] \
                        and all(abs(a - b) < 1e-6 for a, b in zip(last["pos"], P[part])), (bid, vname, part, "end != rest")
                    assert last["t"] <= markers["end"] + 1e-9, (bid, vname, part)
                    author_action(objs[part], "%s.%s.%s" % (bid, vname, part), keys, markers)
            dur = full[1]["end"]
            assert 2.0 <= dur <= 3.5, (bid, dur)
            assert red[1]["end"] <= 0.5, (bid, red[1]["end"])
            authored[bid] = {"names": names, "pivots": P, "full": full, "reduced": red}
        return authored

    def assign_variant(bid, variant):
        for n, ob in anim_objects(bid).items():
            act = bpy.data.actions["%s.%s.%s" % (bid, variant, n)]
            ob.animation_data.action = act
            try:
                ob.animation_data.action_slot = act.slots[0]
            except Exception:
                pass

    def rest_pose(bid):
        for n, ob in anim_objects(bid).items():
            if ob.animation_data:
                ob.animation_data.action = None
            ob.location = Vector(ob["hac_rest_loc"])
            ob.rotation_euler = (0, 0, 0)
            ob.scale = (1, 1, 1)
            ob["fade"] = 0.0

    def export_motion(authored):
        out = {
            "version": 2,
            "schema": "hatch-motion v2 (art/export/hatch_motion_v2.json), keyed by building id",
            "source": "art/blender/hac_modern_v1.blend (generator art/blender/hac_modern_v1.py), actions <id>.<variant>.<part>",
            "fps": FPS,
            "units": "studs",
            "axes": "Roblox: +X right, +Y up, -Z = the building front (Blender +Y). World turns the cloned model 180 "
                    "degrees about Y at placement; tracks are in the model's own space, so apply them before that turn.",
            "space": "relative to the building origin (bottom centre of the footprint); pos = the part pivot "
                     "(= the Anim part's PivotOffset at rest)",
            "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)) about the part pivot, each channel interpolated separately",
            "scale": "multiplier about the part pivot, Roblox axes (X, Y up, Z); 1 = authored size",
            "fade": "0 = shown as authored, 1 = hidden (LocalTransparencyModifier)",
            "ease": "easing of the segment that starts at this key",
            "rest": "every track ends exactly at the rest pose (pos = pivot, rot 0, scale 1, fade 0) = the finished building",
            "buildings": {},
        }
        worst = 0.0
        for bid, a in authored.items():
            meta = [b for b in BUILDINGS if b[0] == bid][0]
            objs = anim_objects(bid)
            B = {"signature": meta[4], "markerNames": a["names"], "pieces": {}, "variants": {}}
            for n, ob in sorted(objs.items()):
                B["pieces"][n] = {"pivot": a["pivots"][n], "object": ob.name, "mesh": ob.name + ".mesh",
                                  "emissive": bool(ob.get("hac_emissive", False)), "starStage": int(ob["hac_star"]) or None}
            for vname in ("full", "reduced"):
                tracks = {}
                markers = None
                for n in sorted(objs):
                    act = bpy.data.actions["%s.%s.%s" % (bid, vname, n)]
                    fcs = {(fc.data_path, fc.array_index): fc for fc in channelbag_fcurves(act)}
                    loc = [fcs[("location", i)] for i in range(3)]
                    rot = [fcs[("rotation_euler", i)] for i in range(3)]
                    scl = [fcs[("scale", i)] for i in range(3)]
                    fad = fcs[('["fade"]', 0)]
                    keys = []
                    for j in range(len(loc[0].keyframe_points)):
                        frame = loc[0].keyframe_points[j].co[0]
                        kp = loc[0].keyframe_points[j]
                        ease = BL_TO_EASE[(kp.interpolation, kp.easing)]
                        for fc in loc + rot + scl + [fad]:
                            assert abs(fc.keyframe_points[j].co[0] - frame) < 1e-4
                            k2 = fc.keyframe_points[j]
                            assert BL_TO_EASE[(k2.interpolation, k2.easing)] == ease
                        keys.append({
                            "t": round(frame / FPS, 4),
                            "pos": [round(v, 4) + 0.0 for v in bl_to_rbx_pos([fc.keyframe_points[j].co[1] for fc in loc])],
                            "rotDeg": [round(v, 3) + 0.0 for v in bl_to_rbx_rot([fc.keyframe_points[j].co[1] for fc in rot])],
                            "scale": [round(v, 4) + 0.0 for v in bl_to_rbx_scale([fc.keyframe_points[j].co[1] for fc in scl])],
                            "fade": round(fad.keyframe_points[j].co[1], 4) + 0.0,
                            "ease": ease,
                        })
                    f = 0.0
                    while f <= keys[-1]["t"] * FPS + 10:
                        t = f / FPS
                        bl = [fc.evaluate(f) for fc in loc + rot + scl]
                        rp, rr, rs = bl_to_rbx_pos(bl[0:3]), bl_to_rbx_rot(bl[3:6]), bl_to_rbx_scale(bl[6:9])
                        for i in range(3):
                            worst = max(worst, abs(eval_track(keys, t, "pos", i) - rp[i]))
                            worst = max(worst, abs(eval_track(keys, t, "rotDeg", i) - rr[i]) / 100.0)
                            worst = max(worst, abs(eval_track(keys, t, "scale", i) - rs[i]))
                        worst = max(worst, abs(eval_track(keys, t, "fade", 0) - fad.evaluate(f)))
                        f += 0.5
                    tracks[n] = keys
                    mk = {pm.name: round(pm.frame / FPS, 4) for pm in act.pose_markers}
                    assert markers is None or mk == markers, (bid, vname, n)
                    markers = mk
                order = [markers[m] for m in a["names"]]
                assert order == sorted(order), (bid, vname, order)
                B["variants"][vname] = {"duration": markers["end"], "markers": {m: markers[m] for m in a["names"]},
                                        "tracks": tracks}
            out["buildings"][bid] = B
        assert worst < 2e-3, "motion export does not match Blender evaluation (worst %f)" % worst
        print("[modern] signature_motion.json matches fcurve.evaluate (worst abs diff %.6f)" % worst)
        with open(os.path.join(EXPORT, "signature_motion.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(out, fh, indent=1)
            fh.write("\n")
        return out

    # -------------------------------------------------------------- contact sheets
    def render_contact_sheet(bid, data):
        sig = [b for b in BUILDINGS if b[0] == bid][0][4]
        B = data["buildings"][bid]
        full = B["variants"]["full"]
        settle = full["markers"]["settle"]
        times = [round(settle * i / 5, 2) for i in range(6)]
        hmax = [b for b in BUILDINGS if b[0] == bid][0][5]
        tall = hmax > 20
        assign_variant(bid, "full")
        objs = anim_objects(bid)
        coll = bpy.data.collections[bid]
        tiles = []
        for i, t in enumerate(times):
            sc = new_render_scene("render_sheet", (560, 860) if tall else (640, 700))
            sc.collection.children.link(coll)
            tile(sc, 0, 0, 0)
            # hide the star-stage extras that would distract; show Base + stage1 + Anim
            for ob in coll.objects:
                ob.hide_render = ob["hac_group"] in ("stage2_extras", "stage3_resident")
            frame = int(round(t * FPS))
            sc.frame_set(frame)
            for n, ob in objs.items():
                act = ob.animation_data.action
                fad = [fc for fc in channelbag_fcurves(act) if fc.data_path == '["fade"]'][0].evaluate(frame)
                ob.hide_render = fad > 0.5
            if tall:
                persp_camera(sc, (0, 0, 12.5), 64.0, 30.0, -35.0, lens=85)
            else:
                persp_camera(sc, (0, 0, 7.5), 42.0, 30.0, -35.0, lens=85)
            p = os.path.join(EVID, "_tmp_sheet_%d.png" % i)
            do_render(sc, p)
            tiles.append(p)
            sc.collection.children.unlink(coll)
        for ob in coll.objects:
            ob.hide_render = False
        rest_pose(bid)
        dst = os.path.join(EVID, "modern_signature_%s.png" % sig)
        stitch(tiles, dst)
        return dst, times

    # -------------------------------------------------------------- export
    def export_all(info):
        objdir = os.path.join(EXPORT, "obj")
        fbxdir = os.path.join(EXPORT, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        sc = bpy.data.scenes["hac_modern"]
        win = bpy.context.window
        if win:
            win.scene = sc
        vl = sc.view_layers[0]
        build_info = {
            "format": "hac-modern-v1-build/1", "generator": "art/blender/hac_modern_v1.py",
            "blender": bpy.app.version_string,
            "palette": {"file": "hac_modern_palette.png", "size": [TEX, TEX], "columns": COLS, "column_px": COLW,
                        "colours": [{"name": n, "hex": "#" + h, "column": PIDX[n], "emissive": e, "uv": list(uv_of(n))}
                                    for n, h, e in PALETTE]},
            "buildings": {},
        }
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            rest_pose(bid)
        bpy.context.view_layer.update()
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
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
                                     apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", mesh_smooth_type="FACE",
                                     bake_anim=False, path_mode="STRIP", add_leaf_bones=False)
            e = {"name": name, "family": fam, "rarity": rar, "signature": sig, "maxHeight": hmax, "budget": BUDGET[rar],
                 "obj": "obj/%s.obj" % bid, "fbx": "fbx/%s.fbx" % bid, "objects": {}}
            for ob, meta in info[bid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                emissive = all(c in EMISSIVE for c in cols)
                assert emissive or not any(c in EMISSIVE for c in cols), (ob.name, "mixed emissive / textured colours")
                if emissive:
                    assert len(cols) == 1, (ob.name, "an emissive object must be one colour", cols)
                ob["hac_emissive"] = emissive
                e["objects"][ob.name] = {
                    "role": meta["role"], "group": meta["group"], "animPart": meta["animPart"],
                    "pivot": [round(v, 4) + 0.0 for v in bl_to_rbx_pos(ob["hac_rest_loc"])],
                    "emissive": emissive, "colours": cols, "starStage": meta["starStage"],
                }
            build_info["buildings"][bid] = e
            for ob in objs:
                ob.select_set(False, view_layer=vl)
        with open(os.path.join(EXPORT, "modern_v1_build.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(build_info, fh, indent=1)
            fh.write("\n")
        return build_info


# ================================================================== converter (runs inside Blender and as plain Python)
def load_base():
    sys.path.insert(0, os.path.join(PROJ, "tools"))
    import obj_to_rbxmesh as base   # verified v2.00 reader/writer/checker (same axes, winding, v flip)
    return base


def read_uvs(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    off, uvs = 25, []
    for _ in range(nv):
        uvs.append(struct.unpack_from("<2f", data, off + 24))
        off += vsize
    faces = [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]
    return uvs, faces


def signed_volume(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P = [struct.unpack_from("<3f", data, 25 + vsize * i) for i in range(nv)]
    off = 25 + vsize * nv
    vol = 0.0
    for i in range(nf):
        a, b, c = (P[x] for x in struct.unpack_from("<3I", data, off + 12 * i))
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return vol / 6.0


GROUP_ORDER = ["Base", "stage1_lights", "stage2_extras", "stage3_resident", "Anim"]


def convert():
    base = load_base()
    build = json.load(open(os.path.join(EXPORT, "modern_v1_build.json"), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    os.makedirs(RBX, exist_ok=True)
    for old in os.listdir(RBX):
        if old.endswith(".mesh"):
            os.remove(os.path.join(RBX, old))
    manifest = {
        "format": "hac-modern-v1/1",
        "theme": "modern",
        "generator": "art/blender/hac_modern_v1.py (Blender %s)" % build["blender"],
        "axes": "Roblox axes, studs: +Y up, building front faces -Z (Blender +Y); origin = bottom centre of the "
                "footprint; geometry is stored relative to the building origin (not recentred); World turns the "
                "model 180 degrees at clone time so the front faces the porch",
        "mesh_id_prefix": MESH_PREFIX,
        "texture": MESH_PREFIX + build["palette"]["file"],
        "vertex_size": 36,
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                    for c in build["palette"]["colours"]],
        "buildings": {},
    }
    total_files = 0
    for bid, e in build["buildings"].items():
        objects, _, V, T, N = base.read_obj(os.path.join(EXPORT, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
        out = {"name": e["name"], "family": e["family"], "rarity": e["rarity"], "signature": e["signature"],
               "maxHeight": e["maxHeight"], "budget": e["budget"], "objects": {}}
        LO, HI, tot = [1e9] * 3, [-1e9] * 3, 0
        order = sorted(by_name, key=lambda n: (GROUP_ORDER.index(e["objects"][n]["group"]), n))
        for oname in order:
            faces = by_name[oname]
            meta = e["objects"][oname]
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None, (oname, "face without UV")
                    assert int(T[ti][0] * build["palette"]["columns"]) == pal[mat]["column"], (oname, mat, T[ti])
            verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
            expected = sum(len(c) - 2 for c, _ in faces)
            fname = oname + ".mesh"
            path = os.path.join(RBX, fname)
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == expected == len(tris), (fname, info, expected)
            vol = signed_volume(path)
            assert vol > 0, (fname, "inward winding / negative volume", vol)
            uvs, rfaces = read_uvs(path)
            used = {int(uvs[i][0] * build["palette"]["columns"]) for f in rfaces for i in f}
            assert used == {pal[m]["column"] for _, m in faces}, (fname, used)
            lo, hi = info["bbox_min"], info["bbox_max"]
            LO = [min(a, b) for a, b in zip(LO, lo)]
            HI = [max(a, b) for a, b in zip(HI, hi)]
            tot += info["faces"]
            first = meta["colours"][0]
            hx = pal[first]["hex"].lstrip("#")
            out["objects"][oname] = {
                "mesh": fname, "role": meta["role"], "group": meta["group"], "animPart": meta["animPart"],
                "tris": info["faces"], "verts": info["verts"], "bbox": [lo, hi], "size": info["size"],
                "pivot": meta["pivot"], "emissive": meta["emissive"], "starStage": meta["starStage"],
                "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)], "colours": meta["colours"],
            }
            total_files += 1
        size = [round(h - l, 3) for l, h in zip(LO, HI)]
        assert tot <= e["budget"], (bid, "tris", tot, e["budget"])
        assert len(out["objects"]) <= MAX_PARTS, (bid, "parts", len(out["objects"]))
        assert max(abs(LO[0]), abs(HI[0])) * 2 <= FOOTPRINT + 1e-3 and max(abs(LO[2]), abs(HI[2])) * 2 <= FOOTPRINT + 1e-3, (bid, LO, HI)
        assert HI[1] <= e["maxHeight"] + 1e-3 and LO[1] >= -1e-3, (bid, "height", LO[1], HI[1])
        out.update({"tris": tot, "parts": len(out["objects"]), "bbox": [[round(v, 3) for v in LO], [round(v, 3) for v in HI]],
                    "size": size})
        manifest["buildings"][bid] = out
        print("  %-20s %-9s tris %4d/%4d  parts %2d  size %s" % (bid, e["rarity"], tot, e["budget"], len(out["objects"]), size))
    assert total_files == len([f for f in os.listdir(RBX) if f.endswith(".mesh")])
    text = json.dumps(manifest, indent=1)
    with open(os.path.join(EXPORT, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(manifest, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_modern_v1.py from art/export/modern_v1/manifest.json. Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    print("[modern] wrote and re-checked %d .mesh files, manifest.json, studio/ModernManifest.luau" % total_files)
    return manifest


def check():
    base = load_base()
    man = json.load(open(os.path.join(EXPORT, "manifest.json"), encoding="utf-8"))
    n = 0
    for bid, b in man["buildings"].items():
        tot = 0
        for oname, o in b["objects"].items():
            info = base.check_mesh(os.path.join(RBX, o["mesh"]))
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (bid, oname)
            assert signed_volume(os.path.join(RBX, o["mesh"])) > 0, (bid, oname)
            tot += info["faces"]
            n += 1
        assert tot == b["tris"] <= b["budget"] and b["parts"] <= MAX_PARTS, (bid, tot)
        print("  %-20s %-9s tris %4d/%4d parts %2d size %s OK" % (bid, b["rarity"], tot, b["budget"], b["parts"], b["size"]))
    print("re-checked %d .mesh files" % n)


# ================================================================== main
if IN_BLENDER:

    def tidy_and_save():
        win = bpy.context.window
        if win:
            win.scene = bpy.data.scenes["hac_modern"]
        for s in list(bpy.data.scenes):
            if s.name != "hac_modern":
                for ob in list(s.collection.objects):
                    bpy.data.objects.remove(ob, do_unlink=True)
                bpy.data.scenes.remove(s)
        for ob in list(bpy.data.objects):
            if ob.users == 0:
                bpy.data.objects.remove(ob)
        purge_orphans()
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            if sig and ("%s.full.%s" % (bid, next(iter(anim_objects(bid))))) in bpy.data.actions:
                assign_variant(bid, "full")
        sc = bpy.data.scenes["hac_modern"]
        sc.frame_start, sc.frame_end = 0, int(3.5 * FPS)
        sc.frame_set(sc.frame_end)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND)

    def main(mode):
        sc, info = build()
        for bid in info:
            for ob, meta in info[bid]:
                ob["hac_rest_loc"] = list(ob.location)
        st, ok = stats(info)
        result = {"stats": st, "ok": ok}
        if mode == "lineup":
            result["lineup"] = render_lineup(globals().get("HAC_TAG") or "lineup")
            tidy_and_save()
            return result
        authored = build_motions()
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            rest_pose(bid)
        export_all(info)
        result["manifest"] = list(convert()["buildings"])
        motion = export_motion(authored)
        for bid, name, fam, rar, sig, hmax in BUILDINGS:
            rest_pose(bid)
        if mode in ("all", "render"):
            result["lineup"] = render_lineup("lineup_final")
            for bid in ("md_lantern_lofts", "md_skylight_market", "md_aurora_tower", "md_garden_spire"):
                result["beauty_" + bid] = render_beauty(bid)
                result["sheet_" + bid] = render_contact_sheet(bid, motion)
        tidy_and_save()
        return result

    _argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    MODE = (_argv[0] if _argv else None) or globals().get("HAC_MODE") or os.environ.get("HAC_MODE") or "all"
    if len(_argv) > 1:
        HAC_TAG = _argv[1]
    if __name__ == "__main__":
        RESULT = main(MODE)
        print("[modern] RESULT", json.dumps({k: v for k, v in RESULT.items() if k != "stats"}, default=str))
        if not RESULT["ok"]:
            print("[modern] WARNING: a building is over budget / envelope (see table above)")
else:
    if __name__ == "__main__":
        if "--check" in sys.argv:
            check()
        elif "--convert" in sys.argv:
            convert()
        else:
            print(__doc__)
