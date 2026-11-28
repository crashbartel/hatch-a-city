"""Hatch a City - Wild West building set v1 (worker T5).

Procedural generator for the eight `ww_*` buildings of docs/THEMES_PASS.md, built from a small reusable kit
(adobe blocks with rounded corners and taper, parapet rings, sandstone quoins, vigas, deep-set windows, plank doors,
clay-tile roofs, stacked tiers, lanterns, barrels/crates, awnings, a wind-sail kit, a petal-dome kit).

Conventions (same as hac_set_v1.py / hac_eggs_v2.py): 1 Blender unit = 1 stud, Z up, FRONT faces Blender +Y,
origin = bottom centre of the footprint. Every face is UV-mapped to the centre of its colour column in ONE palette
texture (art/export/wildwest_v1/hac_wildwest_palette.png, 32 columns x 8 px), so each object is one textured mesh.
Emissive objects (stage1_lights, lanterns, star, sunstone) are single-colour and become Neon parts in Studio.

Headless only:
    "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
        --python art/blender/hac_wildwest_v1.py -- <mode>
modes: lineup (build + line-up render), build, export, motion, render, all (default).
WARNING: wipes the open file's data. Run it only on its own file (it saves art/blender/hac_wildwest_v1.blend).
"""
import bpy, bmesh, math, os, sys, json, struct, zlib
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
EXPORT = os.path.join(PROJ, "art", "export", "wildwest_v1")
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "themes")
BLEND = os.path.join(HERE, "hac_wildwest_v1.blend")
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = ARGV[0] if ARGV else globals().get("HAC_MODE", "all")
TAG = ARGV[1] if len(ARGV) > 1 else ""

# ------------------------------------------------------------------ palette (sRGB); one texture column each
PALETTE = [
    ("adobe", "E9AF76", False),      # main adobe walls
    ("adobe_lt", "F8D9A8", False),   # parapets, lit tops
    ("adobe_rose", "E58E6A", False), # sunset adobe
    ("adobe_dk", "C47F50", False),   # plinths, base bands
    ("sand", "F3CD8C", False),       # sandstone blocks, frames
    ("sand_dk", "CF9A5E", False),    # second quoin shade, mesa rock
    ("tile", "DC6239", False),       # clay tile
    ("tile_dk", "A9482C", False),    # tile ribs
    ("timber", "8E5A33", False),     # beams, vigas, posts
    ("timber_dk", "5A3720", False),  # door braces, dark wood
    ("plank", "BC844C", False),      # plank walls, doors
    ("glass", "2E4B78", False),      # dark window panes
    ("turq", "2BB3A6", False),       # turquoise trim
    ("turq_lt", "8BE2D4", False),    # glass / light trim
    ("sky", "4B8EDB", False),
    ("navy", "2C3C82", False),       # night-sky accents
    ("canvas", "FFF1DA", False),     # sails, awning stripes
    ("red", "E14B3B", False),
    ("gold", "FFC234", False),
    ("brass", "C88B2C", False),
    ("iron", "4B4553", False),
    ("cactus", "5EB04B", False),
    ("cactus_dk", "3B7F38", False),
    ("pink", "FF8EB0", False),
    ("mint", "9FE7C4", False),
    ("skin", "FFC9A0", False),
    ("eye", "2A2230", False),
    ("denim", "4F7CC9", False),
    ("glow", "FFD35C", True),        # lit windows + lanterns (Neon)
    ("star_glow", "FFE97F", True),   # star lantern (Neon)
    ("sun_glow", "FF9B2E", True),    # sunstone (Neon)
    ("white", "FFF8EE", False),
]
COLS, TEX = 32, 256
COLW = TEX // COLS
PIDX = {n: i for i, (n, _, _) in enumerate(PALETTE)}
PHEX = {n: h for n, h, _ in PALETTE}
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


def srgb_to_lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# ------------------------------------------------------------------ catalog (docs/THEMES_PASS.md section 2)
CATALOG = [
    ("ww_adobe_casita", "Adobe Casita", "Home", "Rare", None),
    ("ww_general_store", "Dusty General Store", "Shop", "Rare", None),
    ("ww_pueblo_tower", "Pueblo Tower", "Home", "Legendary", None),
    ("ww_soda_parlor", "Sarsaparilla Parlor", "Shop", "Legendary", None),
    ("ww_goldwind_mill", "Goldwind Mill", "Green", "Mythic", "mill_unfold"),
    ("ww_sunset_depot", "Sunset Depot", "Shop", "Mythic", "depot_lanterns"),
    ("ww_starfall_lodge", "Starfall Mesa Lodge", "Home", "Celestial", "lodge_stack"),
    ("ww_sunstone_observatory", "Sunstone Observatory", "Green", "Celestial", "observatory_open"),
]
BUDGET = {"Rare": 1600, "Legendary": 2400, "Mythic": 3200, "Celestial": 4200}
HMAX = {"Rare": 11.0, "Legendary": 15.0, "Mythic": 19.0, "Celestial": 27.0}
FOOT = 7.4
MAX_PARTS = 10


# ------------------------------------------------------------------ geometry builder
def trs(loc=(0, 0, 0), rot=None, scale=(1, 1, 1)):
    R = rot if rot is not None else Matrix.Identity(3)
    if not isinstance(R, Matrix):
        R = Matrix(R)
    if len(R) == 3:
        R = R.to_4x4()
    return Matrix.Translation(Vector(loc)) @ R @ Matrix.Diagonal((*scale, 1.0))


def rot_xyz(x=0, y=0, z=0):
    return (Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(y), 3, "Y")
            @ Matrix.Rotation(math.radians(x), 3, "X"))


class Builder:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []
        self.pivot = None   # Blender coords; set for anim parts

    def mi(self, mat):
        assert mat in PIDX, mat
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def _part(self, verts, mat, bevel=0.0, segs=1):
        idx = self.mi(mat)
        faces = {f for v in verts for f in v.link_faces}
        for f in faces:
            f.material_index = idx
            f.smooth = False
        if bevel > 0:
            edges = list({e for v in verts for e in v.link_edges})
            res = bmesh.ops.bevel(self.bm, geom=edges + list(verts), offset=bevel, offset_type="OFFSET",
                                  segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True, material=idx)
            for f in res["faces"]:
                f.smooth = False
                f.material_index = idx
        return verts

    def box(self, c, size, mat, bevel=0.0, R=None):
        v = bmesh.ops.create_cube(self.bm, size=1.0, matrix=trs(c, R, size))["verts"]
        return self._part(v, mat, bevel)

    def cyl(self, base, r, h, mat, sides=8, r2=None, R=None, scale=(1, 1, 1), rz=0.0):
        Rm = (R if R is not None else Matrix.Identity(3)).to_4x4()
        M = (Matrix.Translation(Vector(base)) @ Rm @ Matrix.Translation((0, 0, h / 2))
             @ Matrix.Rotation(math.radians(rz), 4, "Z") @ Matrix.Diagonal((*scale, 1)))
        v = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=sides, radius1=r,
                                  radius2=(r if r2 is None else r2), depth=h, matrix=M)["verts"]
        return self._part(v, mat)

    def sphere(self, c, r, mat, u=8, vseg=5, scale=(1, 1, 1), R=None):
        v = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=vseg, radius=r, matrix=trs(c, R, scale))["verts"]
        return self._part(v, mat)

    def ico(self, c, r, mat, sub=1, scale=(1, 1, 1), R=None):
        v = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=r, matrix=trs(c, R, scale))["verts"]
        return self._part(v, mat)

    def poly_prism(self, prof, y0, y1, mat, M=None):
        """Closed (x, z) profile extruded along Y from y0 to y1 (then transformed by M)."""
        M = M or Matrix.Identity(4)
        bm = self.bm
        a = [bm.verts.new(M @ Vector((x, y0, z))) for x, z in prof]
        b = [bm.verts.new(M @ Vector((x, y1, z))) for x, z in prof]
        n = len(prof)
        bm.faces.new(a)
        bm.faces.new(list(reversed(b)))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[j], a[i], b[i], b[j]))
        return self._part(a + b, mat)

    def loft(self, rings, mats, M=None, cap0=True, cap1=True):
        """rings: [(pts2d, z, (ox, oy))] same point count; mats: one material or one per segment."""
        M = M or Matrix.Identity(4)
        bm = self.bm
        vs = [[bm.verts.new(M @ Vector((x + o[0], y + o[1], z))) for x, y in pts] for pts, z, o in rings]
        n = len(vs[0])
        if isinstance(mats, str):
            mats = [mats] * (len(rings) - 1)
        allv = [v for r in vs for v in r]
        for v in allv:
            pass
        faces = []
        if cap0:
            f = bm.faces.new(list(reversed(vs[0])))
            f.material_index = self.mi(mats[0])
            faces.append(f)
        if cap1:
            f = bm.faces.new(vs[-1])
            f.material_index = self.mi(mats[-1])
            faces.append(f)
        for k, (a, c) in enumerate(zip(vs, vs[1:])):
            for i in range(n):
                j = (i + 1) % n
                f = bm.faces.new((a[i], a[j], c[j], c[i]))
                f.material_index = self.mi(mats[k])
                faces.append(f)
        for f in faces:
            f.smooth = False
        return allv

    def wedge(self, p0, p1, normal, w, h, mat, embed=0.05, extend=0.03):
        """Triangular rib from p0 to p1 lying on a surface with the given normal."""
        p0, p1 = Vector(p0), Vector(p1)
        X = p1 - p0
        L = X.length
        X.normalize()
        Z = Vector(normal)
        Z = (Z - X * Z.dot(X)).normalized()
        Y = Z.cross(X)
        bm = self.bm
        prof = [(-w / 2, -embed), (w / 2, -embed), (0, h)]
        a = [bm.verts.new(p0 + X * (-extend) + Y * y + Z * z) for y, z in prof]
        b = [bm.verts.new(p0 + X * (L + extend) + Y * y + Z * z) for y, z in prof]
        bm.faces.new(a)
        bm.faces.new(list(reversed(b)))
        for i in range(3):
            j = (i + 1) % 3
            bm.faces.new((a[j], a[i], b[i], b[j]))
        return self._part(a + b, mat)

    def tris(self):
        return sum(len(f.verts) - 2 for f in self.bm.faces)

    def finish(self, collection, transform_all=None):
        bm = self.bm
        if transform_all is not None:
            bmesh.ops.transform(bm, matrix=transform_all, verts=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.mats:
            me.materials.append(bpy.data.materials[m])
        uvl = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            u, v = uv_of(self.mats[p.material_index])
            for li in p.loop_indices:
                uvl.data[li].uv = (u, v)
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        collection.objects.link(ob)
        if self.pivot is not None:
            pv = Vector(self.pivot)
            me.transform(Matrix.Translation(-pv))
            me.update()
            ob.location = pv
        ob.rotation_mode = "YZX"   # Roblox CFrame.Angles(x, y, z) order (see rbx_to_bl_rot)
        return ob


# ------------------------------------------------------------------ kit: shapes
def rrect(w, d, r, segs):
    r = min(r, w / 2 - 1e-3, d / 2 - 1e-3)
    if r <= 1e-3 or segs == 0:
        return [(w / 2, d / 2), (-w / 2, d / 2), (-w / 2, -d / 2), (w / 2, -d / 2)]
    pts = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        cx, cy = sx * (w / 2 - r), sy * (d / 2 - r)
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def circle(r, n, a0=0.0):
    return [(r * math.cos(a0 + 2 * math.pi * i / n), r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def adobe(b, c, w, d, h, mat, r=0.4, segs=2, taper=0.1, soft=0.12, top=None, M=None):
    """Rounded, slightly tapered adobe mass with a soft (chamfered) top edge. c = bottom centre."""
    x, y, z = c
    o = (x, y)
    p0 = rrect(w, d, r, segs)
    p1 = rrect(w - 2 * taper, d - 2 * taper, r, segs)
    rings = [(p0, z, o)]
    if soft > 0:
        rings.append((p1, z + h - soft, o))
        rings.append((rrect(w - 2 * taper - 2 * soft, d - 2 * taper - 2 * soft, max(r - soft, 0.05), segs), z + h, o))
        mats = [mat, top or mat]
    else:
        rings.append((p1, z + h, o))
        mats = [mat]
    return b.loft(rings, mats, M=M)


def ring_wall(b, outer, inner, z0, z1, mat, o=(0, 0), M=None):
    """Hollow ring (parapet / rail): outer and inner point lists with the same count."""
    M = M or Matrix.Identity(4)
    bm = b.bm
    ob = [bm.verts.new(M @ Vector((x + o[0], y + o[1], z0))) for x, y in outer]
    ot = [bm.verts.new(M @ Vector((x + o[0], y + o[1], z1))) for x, y in outer]
    ib = [bm.verts.new(M @ Vector((x + o[0], y + o[1], z0))) for x, y in inner]
    it = [bm.verts.new(M @ Vector((x + o[0], y + o[1], z1))) for x, y in inner]
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ob[i], ob[j], ot[j], ot[i]))
        bm.faces.new((ib[j], ib[i], it[i], it[j]))
        bm.faces.new((ot[i], ot[j], it[j], it[i]))
        bm.faces.new((ib[i], ib[j], ob[j], ob[i]))
    return b._part(ob + ot + ib + it, mat)


def parapet(b, c, w, d, h, t, mat, r=0.35, segs=2):
    """Parapet ring sitting on a roof: outer size w x d (bottom at c.z)."""
    ring_wall(b, rrect(w, d, r, segs), rrect(w - 2 * t, d - 2 * t, max(r - t, 0.04), segs), c[2], c[2] + h, mat,
              o=(c[0], c[1]))


def facade(side, dist, cx=0.0, cy=0.0):
    U, W = {"front": ((1, 0, 0), (0, 1, 0)), "back": ((-1, 0, 0), (0, -1, 0)),
            "right": ((0, -1, 0), (1, 0, 0)), "left": ((0, 1, 0), (-1, 0, 0))}[side]
    U, W, Z = Vector(U), Vector(W), Vector((0, 0, 1))
    R = Matrix((U, W, Z)).transposed()
    C = Vector((cx, cy, 0))

    def at(u, w, v):
        return C + W * dist + U * u + W * w + Z * v
    return R, at


class Face:
    """A wall face: side, distance from the block centre, block centre (cx, cy)."""
    def __init__(self, side, dist, cx=0.0, cy=0.0):
        self.side, self.dist, self.cx, self.cy = side, dist, cx, cy
        self.R, self.at = facade(side, dist, cx, cy)


def deep_window(b, F, u, v, w=0.8, h=0.85, lit=None, frame="turq", lintel="timber", cross=False, sill=True):
    R, at = F.R, F.at
    b.box(at(u, 0.02, v), (w, 0.08, h), "glass", 0, R)
    b.box(at(u - w / 2 - 0.09, 0.1, v), (0.18, 0.24, h + 0.04), frame, 0, R)
    b.box(at(u + w / 2 + 0.09, 0.1, v), (0.18, 0.24, h + 0.04), frame, 0, R)
    if sill:
        b.box(at(u, 0.12, v - h / 2 - 0.08), (w + 0.46, 0.3, 0.16), "sand", 0, R)
    b.box(at(u, 0.14, v + h / 2 + 0.11), (w + 0.62, 0.32, 0.22), lintel, 0, R)
    if cross:
        b.box(at(u, 0.09, v), (0.09, 0.06, h), frame, 0, R)
        b.box(at(u, 0.09, v), (w, 0.06, 0.09), frame, 0, R)
    if lit is not None:
        lit.box(at(u, 0.065, v), (w - 0.03, 0.03, h - 0.03), "glow", 0, R)


def round_window(b, F, u, v, r=0.42, lit=None, frame="sand", pane="glass"):
    R, at = F.R, F.at
    Rf = R @ rot_xyz(x=-90)
    b.cyl(at(u, -0.05, v), r + 0.16, 0.2, frame, sides=8, R=Rf, rz=22.5)
    b.cyl(at(u, -0.05, v), r, 0.22, pane, sides=8, R=Rf, rz=22.5)
    if lit is not None:
        lit.cyl(at(u, 0.15, v), r - 0.03, 0.03, "glow", sides=8, R=Rf, rz=22.5)


def plank_door(b, F, u, z0, w=1.0, h=1.9, frame="sand", plank="plank", brace="timber_dk", lintel="timber"):
    R, at = F.R, F.at
    b.box(at(u, 0.04, z0 + h / 2), (w, 0.1, h), plank, 0, R)
    b.box(at(u - w / 2 - 0.1, 0.11, z0 + h / 2), (0.2, 0.26, h), frame, 0, R)
    b.box(at(u + w / 2 + 0.1, 0.11, z0 + h / 2), (0.2, 0.26, h), frame, 0, R)
    b.box(at(u, 0.15, z0 + h + 0.13), (w + 0.7, 0.34, 0.26), lintel, 0, R)
    b.box(at(u, 0.1, z0 + h * 0.78), (w - 0.06, 0.05, 0.13), brace, 0, R)
    b.box(at(u, 0.1, z0 + h * 0.22), (w - 0.06, 0.05, 0.13), brace, 0, R)
    ang = math.degrees(math.atan2(h * 0.56, w - 0.12))
    b.box(at(u, 0.1, z0 + h * 0.5), (math.hypot(h * 0.56, w - 0.12), 0.05, 0.12), brace, 0, R @ rot_xyz(y=-ang))


def viga(b, F, u, v, out=0.4, r=0.12, mat="timber"):
    b.cyl(F.at(u, -0.12, v), r, out + 0.12, mat, sides=5, R=F.R @ rot_xyz(x=-90))


def vigas(b, F, us, v, out=0.4, r=0.12):
    for u in us:
        viga(b, F, u, v, out, r)


def quoins(b, F, u, z0, z1, size=0.46, out=0.1):
    """Alternating sandstone corner blocks on a wall corner at facade coordinate u."""
    n = max(2, int((z1 - z0) / (size * 1.25)))
    step = (z1 - z0) / n
    for i in range(n):
        wide = (i % 2 == 0)
        sx = size * (1.25 if wide else 0.9)
        b.box(F.at(u, out - 0.1, z0 + step * (i + 0.5)), (sx, 0.3, step * 0.86), "sand" if wide else "sand_dk", 0, F.R)


def wall_lantern(b, lit, F, u, v):
    R, at = F.R, F.at
    b.box(at(u, 0.22, v + 0.34), (0.08, 0.46, 0.08), "iron", 0, R)
    b.box(at(u, 0.42, v - 0.24), (0.32, 0.32, 0.07), "iron", 0, R)
    b.cyl(at(u, 0.42, v + 0.2), 0.27, 0.2, "iron", sides=4, r2=0.04, R=R, rz=45)
    lit.box(at(u, 0.42, v - 0.02), (0.24, 0.24, 0.42), "glow", 0, R)


def post_lantern(b, lit, p, h=1.6):
    x, y, z = p
    b.cyl((x, y, z), 0.09, h, "iron", sides=6)
    b.box((x, y, z + h + 0.03), (0.34, 0.34, 0.06), "iron", 0)
    b.cyl((x, y, z + h + 0.48), 0.27, 0.2, "iron", sides=4, r2=0.04, rz=45)
    lit.box((x, y, z + h + 0.27), (0.24, 0.24, 0.4), "glow", 0)


def tile_gable(b, cx, cy, z0, length, half, rise, axis="y", thick=0.16, ribs=5, over=0.25):
    """Clay-tile gable roof; ridge along `axis`. z0 = eave height."""
    hs = half + over
    prof = [(-hs, z0 - over * rise / half), (0, z0 + rise), (hs, z0 - over * rise / half),
            (hs, z0 - over * rise / half + thick), (0, z0 + rise + thick), (-hs, z0 - over * rise / half + thick)]
    # build along Y with poly_prism (profile in x,z), rotate for axis x
    M = Matrix.Translation((cx, cy, 0))
    if axis == "x":
        M = M @ Matrix.Rotation(math.radians(90), 4, "Z")
    b.poly_prism(prof, -length / 2, length / 2, "tile", M)
    # barrel ribs down both slopes + ridge roll
    ze = z0 - over * rise / half + thick
    zr = z0 + rise + thick
    for s in (-1, 1):
        n = Vector((s * rise, 0, hs)).normalized()
        for k in range(ribs):
            yy = -length / 2 + length * (k + 0.5) / ribs
            p0 = M @ Vector((s * hs, yy, ze))
            p1 = M @ Vector((0, yy, zr))
            nn = (M.to_3x3() @ n)
            b.wedge(p0, p1, nn, 0.26, 0.12, "tile_dk", embed=0.04, extend=0.0)
    b.cyl(M @ Vector((0, -length / 2 - 0.05, zr - 0.02)), 0.15, length + 0.1, "tile_dk", sides=6,
          R=(M.to_3x3() @ rot_xyz(x=-90)))


def shed_roof(b, p0, p1, width, mat="tile", ribs=4, thick=0.14):
    """Sloped slab from p0 (high, at wall) to p1 (low, outer edge); width across."""
    p0, p1 = Vector(p0), Vector(p1)
    X = p1 - p0
    L = X.length
    X.normalize()
    Y = Vector((0, 0, 1)).cross(X).normalized()
    if Y.length < 0.5:
        Y = Vector((1, 0, 0))
    Z = X.cross(Y).normalized()
    if Z.z < 0:
        Z = -Z
        Y = -Y
    R = Matrix((X, Y, Z)).transposed()
    c = (p0 + p1) / 2
    b.box(c, (L + 0.1, width, thick), mat, 0, R)
    if ribs:
        for k in range(ribs):
            off = -width / 2 + width * (k + 0.5) / ribs
            a = p0 + Y * off + Z * (thick / 2)
            e = p1 + Y * off + Z * (thick / 2)
            b.wedge(a, e, Z, 0.24, 0.11, "tile_dk", embed=0.03, extend=0.05)


def ladder(b, p0, p1, w=0.6, rungs=5, mat="timber"):
    p0, p1 = Vector(p0), Vector(p1)
    X = p1 - p0
    L = X.length
    Xn = X.normalized()
    side = Vector((0, 0, 1)).cross(Xn)
    if side.length < 1e-3:
        side = Vector((1, 0, 0))
    side.normalize()
    if abs(side.x) < abs(side.y):   # keep rails apart along the wall
        pass
    Z = Xn
    Y = Z.cross(side).normalized()
    R = Matrix((side, Y, Z)).transposed()
    for s in (-1, 1):
        b.box(p0 + side * (s * w / 2) + Xn * (L / 2), (0.1, 0.1, L), mat, 0, R)
    for k in range(rungs):
        t = (k + 0.7) / (rungs + 0.4)
        b.box(p0 + Xn * (L * t), (w, 0.08, 0.08), "timber_dk", 0, R)


def barrel(b, p, r=0.3, h=0.75):
    x, y, z = p
    rings = [(circle(r * 0.86, 8), z, (x, y)), (circle(r * 0.95, 8), z + 0.13, (x, y)),
             (circle(r * 0.95, 8), z + h - 0.13, (x, y)), (circle(r * 0.86, 8), z + h, (x, y))]
    b.loft(rings, ["iron", "plank", "iron"])


def crate(b, p, s=0.6, rz=0.0):
    x, y, z = p
    R = rot_xyz(z=rz)
    b.box((x, y, z + s / 2), (s, s, s), "plank", 0, R)
    b.box((x, y, z + s / 2), (s + 0.04, s * 0.22, s + 0.04), "timber_dk", 0, R)


def pot(b, p, r=0.24, h=0.36, mat="tile"):
    b.cyl(p, r * 0.75, h, mat, sides=8, r2=r)


def saguaro(b, p, h=1.4, s=1.0):
    x, y, z = p
    b.cyl((x, y, z), 0.2 * s, h, "cactus", sides=6, r2=0.17 * s)
    b.cyl((x, y, z + h), 0.17 * s, 0.14 * s, "cactus", sides=6, r2=0.08 * s)
    for sx, hh, ln in ((1, 0.45, 0.55), (-1, 0.62, 0.4)):
        b.cyl((x, y, z + h * hh), 0.11 * s, 0.32 * s, "cactus", sides=6, R=rot_xyz(y=90 * sx))
        b.cyl((x + sx * 0.3 * s, y, z + h * hh - 0.06), 0.11 * s, ln * s + 0.06, "cactus", sides=6, r2=0.08 * s)


def prickly_pear(b, p, s=1.0, potted=True):
    x, y, z = p
    if potted:
        pot(b, (x, y, z), 0.26 * s, 0.32 * s)
        z += 0.3 * s
    b.ico((x, y, z + 0.28 * s), 0.26 * s, "cactus", 1, scale=(1, 0.38, 1.15))
    b.ico((x + 0.2 * s, y, z + 0.58 * s), 0.18 * s, "cactus_dk", 1, scale=(1, 0.38, 1.15), R=rot_xyz(y=35))
    b.ico((x - 0.18 * s, y, z + 0.52 * s), 0.16 * s, "cactus", 1, scale=(1, 0.38, 1.15), R=rot_xyz(y=-30))
    b.ico((x + 0.02 * s, y + 0.05, z + 0.62 * s), 0.07 * s, "pink", 1)


def flower_bed(b, p, w, d, cols=("pink", "gold", "red")):
    x, y, z = p
    b.box((x, y, z + 0.12), (w, d, 0.24), "timber", 0)
    b.box((x, y, z + 0.27), (w - 0.12, d - 0.12, 0.1), "cactus_dk", 0)
    n = max(2, int(w / 0.4))
    for i in range(n):
        b.ico((x - w / 2 + w * (i + 0.5) / n, y + (0.08 if i % 2 else -0.08), z + 0.42), 0.13, cols[i % len(cols)], 1)


def ristra(b, p, n=4):
    x, y, z = p
    b.box((x, y, z + 0.05), (0.04, 0.04, 0.2), "timber_dk", 0)
    for i in range(n):
        b.cyl((x, y, z - 0.18 * (i + 1)), 0.09, 0.16, "red", sides=5, r2=0.04)


def awning(b, F, u0, u1, v_top, depth, drop, colours, stripes):
    R, at = F.R, F.at
    tilt = math.degrees(math.atan2(drop, depth))
    L = math.hypot(depth, drop)
    sw = (u1 - u0) / stripes
    Rt = R @ Matrix.Rotation(-math.radians(tilt), 3, "X")
    for i in range(stripes):
        uc = u0 + sw * (i + 0.5)
        b.box(at(uc, depth / 2, v_top - drop / 2), (sw, L, 0.1), colours[i % 2], 0, Rt)
        b.box(at(uc, depth + 0.02, v_top - drop - 0.12), (sw - 0.02, 0.07, 0.26), colours[i % 2], 0, R)


def star_prism(b, c, ro, ri, depth, mat, R=None, points=5):
    """Flat star facing +Y (front), fan-triangulated (no concave n-gons)."""
    R = R or Matrix.Identity(3)
    c = Vector(c)
    bm = b.bm
    pts = []
    for i in range(points * 2):
        a = math.pi / 2 + math.pi * i / points
        r = ro if i % 2 == 0 else ri
        pts.append((r * math.cos(a), r * math.sin(a)))
    fr = [bm.verts.new(c + R @ Vector((x, depth / 2, z))) for x, z in pts]
    bk = [bm.verts.new(c + R @ Vector((x, -depth / 2, z))) for x, z in pts]
    cf = bm.verts.new(c + R @ Vector((0, depth / 2 + 0.06, 0)))
    cb = bm.verts.new(c + R @ Vector((0, -depth / 2 - 0.06, 0)))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((cf, fr[i], fr[j]))
        bm.faces.new((cb, bk[j], bk[i]))
        bm.faces.new((fr[j], fr[i], bk[i], bk[j]))
    return b._part(fr + bk + [cf, cb], mat)


def torus(b, c, R, r, U, V, mat, Rm=None):
    Rm = Rm or Matrix.Identity(3)
    c = Vector(c)
    bm = b.bm
    grid = []
    for i in range(U):
        a = 2 * math.pi * i / U
        ring = []
        for j in range(V):
            t = 2 * math.pi * j / V
            rr = R + r * math.cos(t)
            ring.append(bm.verts.new(c + Rm @ Vector((rr * math.cos(a), rr * math.sin(a), r * math.sin(t)))))
        grid.append(ring)
    for i in range(U):
        for j in range(V):
            i2, j2 = (i + 1) % U, (j + 1) % V
            bm.faces.new((grid[i][j], grid[i2][j], grid[i2][j2], grid[i][j2]))
    return b._part([v for r_ in grid for v in r_], mat)


def person(b, base, facing_R=None, shirt="denim", hat="plank", apron=False, wave=True, s=0.8, hat_kind="brim"):
    R = facing_R or Matrix.Identity(3)

    def P(x, y, z):
        return Vector(base) + R @ Vector((x * s, y * s, z * s))
    b.box(P(-0.13, 0, 0.22), (0.18 * s, 0.2 * s, 0.44 * s), "timber_dk", 0, R)
    b.box(P(0.13, 0, 0.22), (0.18 * s, 0.2 * s, 0.44 * s), "timber_dk", 0, R)
    b.cyl(P(0, 0, 0.4), 0.3 * s, 0.75 * s, shirt, sides=8, r2=0.24 * s, R=R)
    if apron:
        b.box(P(0, 0.22, 0.75), (0.36 * s, 0.1 * s, 0.6 * s), "white", 0, R)
    b.sphere(P(0, 0, 1.45), 0.32 * s, "skin", u=8, vseg=4)
    if hat_kind == "brim":
        b.cyl(P(0, 0, 1.62), 0.52 * s, 0.06 * s, hat, sides=8)
        b.cyl(P(0, 0, 1.66), 0.27 * s, 0.32 * s, hat, sides=6, r2=0.22 * s)
    elif hat_kind == "cap":
        b.cyl(P(0, 0, 1.6), 0.31 * s, 0.22 * s, hat, sides=8, r2=0.29 * s)
        b.box(P(0, 0.3, 1.63), (0.4 * s, 0.25 * s, 0.05 * s), hat, 0, R)
    elif hat_kind == "soda":
        b.cyl(P(0, 0, 1.62), 0.3 * s, 0.26 * s, hat, sides=8)
    for ex in (-0.11, 0.11):
        b.box(P(ex, 0.29, 1.5), (0.07 * s, 0.05 * s, 0.09 * s), "eye", 0, R)
    b.box(P(-0.36, 0, 0.82), (0.13 * s, 0.13 * s, 0.5 * s), shirt, 0, R @ rot_xyz(y=-12))
    if wave:
        Ra = R @ rot_xyz(y=35)
        b.box(P(0.48, 0, 1.38), (0.13 * s, 0.13 * s, 0.55 * s), shirt, 0, Ra)
        b.box(P(0.66, 0, 1.68), (0.17 * s, 0.15 * s, 0.17 * s), "skin", 0, Ra)
    else:
        b.box(P(0.36, 0, 0.82), (0.13 * s, 0.13 * s, 0.5 * s), shirt, 0, R @ rot_xyz(y=12))


def railing(b, p0, p1, h=0.7, posts=5, mat="timber"):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    a = math.degrees(math.atan2(d.y, d.x))
    for k in range(posts):
        p = p0 + d * (k / (posts - 1))
        b.box(p + Vector((0, 0, h / 2)), (0.1, 0.1, h), mat, 0)
    b.box((p0 + p1) / 2 + Vector((0, 0, h)), (L + 0.12, 0.12, 0.1), mat, 0, rot_xyz(z=a))
    b.box((p0 + p1) / 2 + Vector((0, 0, h * 0.5)), (L, 0.07, 0.07), mat, 0, rot_xyz(z=a))


# ------------------------------------------------------------------ the eight buildings
def new_parts(bid, anim=()):
    P = {"Base": Builder(bid + "_Base"), "stage1_lights": Builder(bid + "_stage1_lights"),
         "stage2_extras": Builder(bid + "_stage2_extras"), "stage3_resident": Builder(bid + "_stage3_resident"),
         "anim": {}}
    for a in anim:
        P["anim"][a] = Builder("%s_anim_%s" % (bid, a))
    return P


def build_casita(bid):
    P = new_parts(bid)
    b, lit, ex, res = P["Base"], P["stage1_lights"], P["stage2_extras"], P["stage3_resident"]
    adobe(b, (0, 0, 0), 5.9, 5.0, 0.28, "adobe_dk", r=0.5, segs=1, taper=0.04, soft=0)
    W, D, Z0, H, T = 5.2, 4.4, 0.26, 3.2, 0.12
    adobe(b, (0, 0, Z0), W, D, H, "adobe", r=0.5, segs=2, taper=T, soft=0.14)
    zt = Z0 + H
    tw, td = W - 2 * T - 0.1, D - 2 * T - 0.1
    parapet(b, (0, 0, zt - 0.08), tw, td, 0.42, 0.3, "adobe_lt", r=0.4)
    adobe(b, (0, td / 2 - 0.16, zt + 0.2), 1.9, 0.32, 0.6, "adobe_lt", r=0.12, segs=1, taper=0.05, soft=0.08)
    Ff = Face("front", D / 2 - 0.04)
    Fr = Face("right", W / 2 - 0.04)
    Fl = Face("left", W / 2 - 0.04)
    Fb = Face("back", D / 2 - 0.04)
    vigas(b, Ff, (-2.05, 0.75, 1.5, 2.2), 2.95, out=0.42)
    vigas(b, Fr, (-1.3, 0.0, 1.3), 2.95, out=0.42)
    plank_door(b, Ff, -0.85, Z0, w=0.95, h=1.85)
    deep_window(b, Ff, 1.25, 1.75, 0.85, 0.85, lit, frame="turq", cross=True)
    deep_window(b, Fr, 0.0, 1.75, 0.85, 0.85, lit, frame="turq")
    deep_window(b, Fl, 0.0, 1.75, 0.8, 0.8, lit, frame="turq")
    deep_window(b, Fb, 0.6, 1.75, 0.8, 0.8, lit, frame="turq", sill=False)
    wall_lantern(b, lit, Ff, 0.25, 2.25)
    # portal over the door (posts + beam + small tile shed roof)
    yo = D / 2 + 0.95
    for x in (-1.85, 0.15):
        b.box((x, yo, Z0 + 1.15), (0.2, 0.2, 2.3), "timber", 0)
        b.box((x, yo, Z0 + 2.32), (0.34, 0.34, 0.12), "timber_dk", 0)
    b.box((-0.85, yo, Z0 + 2.45), (2.5, 0.24, 0.22), "timber", 0)
    shed_roof(b, (-0.85, D / 2 - 0.15, Z0 + 2.95), (-0.85, yo + 0.35, Z0 + 2.5), 2.7, ribs=4)
    # round kiva chimney on the roof (back right)
    b.cyl((1.55, -1.05, zt - 0.1), 0.46, 0.95, "adobe_lt", sides=8, r2=0.34)
    b.cyl((1.55, -1.05, zt + 0.82), 0.36, 0.14, "adobe_dk", sides=8, r2=0.3)
    # stage 2: potted prickly pear, saguaro, ristra, flower pot on the window sill
    prickly_pear(ex, (-2.25, 2.75, 0.0), 1.0)
    saguaro(ex, (2.9, -0.9, 0.0), 1.5, 1.0)
    ristra(ex, (-1.85, yo + 0.13, Z0 + 2.2), 3)
    pot(ex, (1.25, D / 2 + 0.16, 1.23), 0.16, 0.22)
    ex.ico((1.25, D / 2 + 0.16, 1.56), 0.18, "pink", 1)
    # stage 3: resident by the door
    person(res, (0.55, D / 2 + 0.85, 0.26), s=0.78, shirt="red", hat="plank")
    return P


def build_store(bid):
    P = new_parts(bid)
    b, lit, ex, res = P["Base"], P["stage1_lights"], P["stage2_extras"], P["stage3_resident"]
    b.box((0, 2.5, 0.15), (7.0, 1.9, 0.3), "timber", 0)                 # boardwalk
    b.box((0, -0.6, 0.13), (6.0, 4.7, 0.26), "sand_dk", 0)
    BW, BD, Z0, BH = 5.6, 4.2, 0.26, 3.5
    yc = -0.6
    b.box((0, yc, Z0 + BH / 2), (BW, BD, BH), "plank", 0)
    for x in (-BW / 2, BW / 2):                                           # corner boards
        b.box((x, yc + BD / 2 - 0.06, Z0 + BH / 2), (0.22, 0.22, BH), "timber_dk", 0)
    tile_gable(b, 0, yc - 0.2, Z0 + BH, BD + 0.3, BW / 2, 1.35, axis="y", ribs=4)
    yf = yc + BD / 2
    prof = [(-3.1, 0.26), (3.1, 0.26), (3.1, 4.75), (2.4, 4.75), (2.4, 5.45), (1.25, 5.45), (1.25, 6.15),
            (-1.25, 6.15), (-1.25, 5.45), (-2.4, 5.45), (-2.4, 4.75), (-3.1, 4.75)]
    b.poly_prism(prof, yf, yf + 0.32, "sand")
    for (x0, x1, z) in ((-1.25, 1.25, 6.15), (1.25, 2.4, 5.45), (-2.4, -1.25, 5.45), (2.4, 3.1, 4.75), (-3.1, -2.4, 4.75)):
        b.box(((x0 + x1) / 2, yf + 0.16, z + 0.08), (x1 - x0 + 0.24, 0.5, 0.18), "timber_dk", 0)
    for x in (-2.95, 2.95):
        b.box((x, yf + 0.36, 2.5), (0.3, 0.2, 4.5), "timber_dk", 0)
    # sign board with a coin emblem (no text)
    Fs = Face("front", yf + 0.32)
    b.box(Fs.at(0, 0.05, 5.15), (2.9, 0.1, 0.95), "red", 0, Fs.R)
    b.box(Fs.at(0, 0.08, 5.15), (2.6, 0.1, 0.72), "canvas", 0, Fs.R)
    b.cyl(Fs.at(0, 0.06, 5.15), 0.3, 0.12, "gold", sides=8, R=Fs.R @ rot_xyz(x=-90), rz=22.5)
    for sx in (-1, 1):
        b.box(Fs.at(sx * 0.8, 0.12, 5.15), (0.32, 0.06, 0.32), "turq", 0, Fs.R @ rot_xyz(y=45))
    # porch awning + posts
    Ff = Face("front", yf + 0.32)
    awning(b, Ff, -3.0, 3.0, 3.55, 1.65, 0.6, ["red", "canvas"], 5)
    for x in (-2.95, 2.95):
        b.box((x, 3.25, 0.3 + 1.3), (0.18, 0.18, 2.6), "timber", 0)
    plank_door(b, Ff, 0.0, 0.3, w=1.25, h=2.05, frame="timber_dk", plank="plank")
    deep_window(b, Ff, -1.85, 1.55, 1.2, 1.25, lit, frame="turq", cross=True)
    deep_window(b, Ff, 1.85, 1.55, 1.2, 1.25, lit, frame="turq", cross=True)
    Fr = Face("right", BW / 2, 0, yc)
    deep_window(b, Fr, 0.3, 1.9, 0.9, 0.9, lit, frame="turq")
    wall_lantern(b, lit, Face("front", yf + 0.46), -2.95, 3.05)
    wall_lantern(b, lit, Face("front", yf + 0.46), 2.95, 3.05)
    barrel(b, (2.55, 2.4, 0.3), 0.3, 0.75)
    crate(b, (-2.55, 2.5, 0.3), 0.62, 10)
    crate(b, (-2.5, 2.5, 0.92), 0.48, -8)
    # stage 2: sacks, cart wheel, cactus barrel
    for i, (x, y) in enumerate(((-1.6, 2.95), (-1.25, 3.05))):
        ex.ico((x, y, 0.55), 0.3, "canvas", 1, scale=(1, 0.85, 0.9))
    ex.cyl((3.35, 0.4, 0.62), 0.6, 0.12, "timber", sides=10, R=rot_xyz(x=90, z=90))
    ex.cyl((3.35, 0.4, 0.62), 0.18, 0.2, "timber_dk", sides=6, R=rot_xyz(x=90, z=90))
    prickly_pear(ex, (1.55, 3.0, 0.3), 0.8)
    # stage 3: shopkeeper with apron
    person(res, (-0.85, 2.85, 0.3), s=0.8, shirt="turq", hat="timber", apron=True)
    return P


def build_pueblo(bid):
    P = new_parts(bid)
    b, lit, ex, res = P["Base"], P["stage1_lights"], P["stage2_extras"], P["stage3_resident"]
    adobe(b, (0, 0, 0), 7.2, 6.8, 0.3, "adobe_dk", r=0.6, segs=1, taper=0.05, soft=0)
    tiers = [((0.0, 0.0), 6.5, 6.0, 0.28, 3.3, "adobe"),
             ((-0.6, -0.7), 4.5, 4.1, 3.5, 3.0, "adobe_rose"),
             ((-1.0, -1.15), 2.9, 2.7, 6.42, 2.8, "adobe")]
    tops = []
    for (cx, cy), w, d, z0, h, mat in tiers:
        adobe(b, (cx, cy, z0), w, d, h, mat, r=0.45, segs=2, taper=0.1, soft=0.12)
        parapet(b, (cx, cy, z0 + h - 0.06), w - 0.4, d - 0.4, 0.34, 0.26, "adobe_lt", r=0.35, segs=1)
        tops.append(z0 + h)
    # tier A
    FA = Face("front", 2.97)
    FAr = Face("right", 3.22)
    vigas(b, FA, (-2.6, 0.2, 1.5, 2.6), 3.1, out=0.45)
    vigas(b, FAr, (-1.8, 0.0, 1.8), 3.1, out=0.45)
    plank_door(b, FA, -1.0, 0.28, 0.95, 1.85, frame="sand", plank="turq", brace="timber_dk")
    deep_window(b, FA, 1.0, 1.75, 0.75, 0.75, lit, frame="turq")
    deep_window(b, FAr, 0.6, 1.75, 0.75, 0.75, lit, frame="turq")
    quoins(b, FA, -3.05, 0.3, 3.4)
    quoins(b, FA, 3.05, 0.3, 3.4)
    wall_lantern(b, lit, FA, -0.0, 2.3)
    # tier B
    FB = Face("front", 1.98, -0.6, -0.7)
    FBr = Face("right", 2.2, -0.6, -0.7)
    vigas(b, FB, (-1.7, 0.0, 1.7), 6.15, out=0.42)
    vigas(b, FBr, (-1.0, 1.0), 6.15, out=0.42)
    deep_window(b, FB, -0.75, 5.0, 0.7, 0.7, lit, frame="turq")
    deep_window(b, FB, 0.9, 5.0, 0.7, 0.7, lit, frame="turq")
    deep_window(b, FBr, 0.4, 5.0, 0.7, 0.7, lit, frame="turq")
    # tier C
    FC = Face("front", 1.28, -1.0, -1.15)
    FCr = Face("right", 1.38, -1.0, -1.15)
    vigas(b, FC, (-0.8, 0.8), 8.9, out=0.4)
    deep_window(b, FC, 0.0, 7.8, 0.65, 0.65, lit, frame="turq", cross=True)
    deep_window(b, FCr, 0.0, 7.8, 0.6, 0.6, lit, frame="turq")
    # ramada (shade) on top of tier C: 4 posts + latilla roof
    zc = tops[2] + 0.2
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((-1.0 + sx * 1.05, -1.15 + sy * 0.95, zc + 0.7), (0.16, 0.16, 1.4), "timber", 0)
    for k in range(2):
        b.box((-1.0, -1.15 - 0.95 + k * 1.9, zc + 1.45), (2.7, 0.18, 0.16), "timber", 0)
    for k in range(4):
        b.box((-1.0 - 0.95 + k * 0.633, -1.15, zc + 1.6), (0.16, 2.6, 0.12), "timber_dk", 0)
    # ladders
    ladder(b, (2.2, 3.55, 0.3), (2.2, 3.1, 4.2), 0.6, 4)
    ladder(b, (0.75, 2.05, tops[0]), (0.75, 1.42, tops[1] + 0.7), 0.55, 4)
    # horno (beehive oven) on tier A roof
    b.sphere((2.15, 1.55, tops[0] - 0.05), 0.75, "adobe_lt", u=8, vseg=4, scale=(1, 1, 0.85))
    b.box((2.15, 2.2, tops[0] + 0.22), (0.36, 0.22, 0.36), "timber_dk", 0)
    # stage 2: ristras, pots, cactus garden
    ristra(ex, (-1.85, 3.2, 2.85), 3)
    for i, (x, y) in enumerate(((-2.4, 1.0), (-1.9, 1.1))):
        pot(ex, (x, y, tops[0] - 0.02), 0.2, 0.3, ("tile", "turq")[i])
    prickly_pear(ex, (-2.9, 3.05, 0.3), 0.9)
    saguaro(ex, (3.1, -2.4, 0.3), 1.6, 1.0)
    # stage 3: resident on tier A roof, waving
    person(res, (1.2, 2.0, tops[0] - 0.02), s=0.75, shirt="turq", hat="plank")
    return P


def mission_curve(x):
    ax = abs(x)
    if ax <= 1.25:
        return 7.15 + 0.8 * math.sqrt(max(0.0, 1 - (ax / 1.25) ** 2))
    if ax <= 1.6:
        return 7.15
    t = (ax - 1.6) / (2.75 - 1.6)
    return 6.35 + 0.8 * (1 - t) + 0.35 * math.sin(t * math.pi)


def build_parlor(bid):
    P = new_parts(bid)
    b, lit, ex, res = P["Base"], P["stage1_lights"], P["stage2_extras"], P["stage3_resident"]
    adobe(b, (0, 0.1, 0), 7.0, 6.6, 0.28, "sand_dk", r=0.5, segs=1, taper=0.04, soft=0)
    W, D, Z0, H = 5.5, 4.4, 0.26, 6.1
    yc = -0.8
    adobe(b, (0, yc, Z0), W, D, H, "adobe_lt", r=0.3, segs=2, taper=0.06, soft=0.1)
    yf = yc + D / 2 - 0.03
    b.box((0, yc, Z0 + 0.35), (W + 0.12, D + 0.12, 0.7), "sand", 0)             # stone base course
    b.box((0, yc, Z0 + 3.35), (W + 0.1, D + 0.1, 0.22), "pink", 0)              # floor band
    # Mission parapet: curved gable front with a pink coping
    xs = [-2.75 + 5.5 * i / 12 for i in range(13)]
    top = [(x, mission_curve(x)) for x in xs]
    prof = [(-2.75, 5.9)] + [(x, z) for x, z in top] + [(2.75, 5.9)]
    prof = list(reversed(prof))
    b.poly_prism(prof, yf - 0.05, yf + 0.3, "adobe_lt")
    band = [(x, z + 0.16) for x, z in top] + [(x, z - 0.06) for x, z in reversed(top)]
    b.poly_prism(band, yf - 0.1, yf + 0.38, "pink")
    # round window in the parapet
    Fp = Face("front", yf + 0.3)
    round_window(b, Fp, 0.0, 6.95, 0.38, lit, frame="mint")
    # corner buttresses
    for sx in (-1, 1):
        adobe(b, (sx * 2.75, yf - 0.1, Z0), 0.85, 0.85, 4.4, "adobe_lt", r=0.3, segs=1, taper=0.14, soft=0.12)
        b.box((sx * 2.75, yf - 0.1, Z0 + 4.45), (0.62, 0.62, 0.16), "pink", 0)
    Ff = Face("front", yf)
    plank_door(b, Ff, 0.0, Z0 + 0.02, w=1.25, h=2.1, frame="pink", plank="mint", brace="turq", lintel="pink")
    deep_window(b, Ff, -1.62, 1.75, 1.05, 1.3, lit, frame="pink", lintel="pink", cross=True)
    deep_window(b, Ff, 1.62, 1.75, 1.05, 1.3, lit, frame="pink", lintel="pink", cross=True)
    awning(b, Ff, -2.35, 2.35, 3.05, 1.05, 0.45, ["pink", "white"], 7)
    for u in (-1.5, 1.5):                                                   # upper windows with mint shutters
        deep_window(b, Ff, u, 4.55, 0.75, 1.0, lit, frame="pink", lintel="pink", sill=True)
        for s in (-1, 1):
            b.box(Ff.at(u + s * 0.68, 0.06, 4.55), (0.36, 0.08, 1.05), "mint", 0, Ff.R)
    # little balcony over the door
    b.box(Ff.at(0, 0.32, 3.75), (1.5, 0.64, 0.14), "timber", 0, Ff.R)
    railing(b, Ff.at(-0.7, 0.58, 3.82), Ff.at(0.7, 0.58, 3.82), 0.55, 4, "turq")
    deep_window(b, Ff, 0.0, 4.65, 0.7, 1.15, lit, frame="pink", lintel="pink", sill=False)
    Fr = Face("right", W / 2 - 0.03, 0, yc)
    deep_window(b, Fr, -0.2, 1.8, 1.1, 1.0, lit, frame="pink", lintel="pink")
    awning(b, Fr, -0.95, 0.55, 2.75, 0.7, 0.3, ["mint", "white"], 3)
    deep_window(b, Fr, -0.2, 4.6, 0.8, 0.9, lit, frame="pink", lintel="pink")
    wall_lantern(b, lit, Ff, -0.95, 2.6)
    wall_lantern(b, lit, Ff, 0.95, 2.6)
    # rooftop float glass (soda float with straw and cherry)
    gx, gy, gz = 0.0, yc + 0.5, 6.9
    b.cyl((gx, gy, gz - 0.55), 0.55, 0.3, "pink", sides=8, r2=0.45)
    b.cyl((gx, gy, gz - 0.25), 0.18, 0.5, "turq_lt", sides=8)
    b.cyl((gx, gy, gz + 0.2), 0.42, 1.7, "turq_lt", sides=8, r2=0.7)
    b.cyl((gx, gy, gz + 0.45), 0.47, 0.9, "plank", sides=8, r2=0.63)          # sarsaparilla inside
    b.sphere((gx, gy, gz + 2.05), 0.72, "white", u=8, vseg=4, scale=(1, 1, 0.62))          # foam scoop
    b.ico((gx + 0.12, gy + 0.1, gz + 2.62), 0.2, "red", 1)                   # cherry
    b.box((gx - 0.35, gy, gz + 2.55), (0.12, 0.12, 1.5), "red", 0, rot_xyz(y=-18))
    b.box((gx - 0.35, gy, gz + 2.55), (0.13, 0.13, 0.25), "white", 0, rot_xyz(y=-18))
    # stage 2: parasol table + flower pots
    tx, ty = 2.5, 2.65
    ex.cyl((tx, ty, 0.28), 0.06, 1.75, "iron", sides=5)
    ex.cyl((tx, ty, 0.95), 0.42, 0.08, "white", sides=8)
    ex.cyl((tx, ty, 1.95), 0.95, 0.4, "pink", sides=8, r2=0.05)
    ex.cyl((tx, ty, 1.85), 0.95, 0.1, "white", sides=8)
    for u in (-2.5, -2.0):
        pot(ex, (u, 2.4, 0.28), 0.22, 0.32, "tile")
        ex.ico((u, 2.4, 0.72), 0.24, "cactus", 1)
        ex.ico((u + 0.08, 2.48, 0.92), 0.1, "gold", 1)
    for u in (-1.5, 1.5):
        ex.box(Ff.at(u, 0.3, 3.88), (0.95, 0.32, 0.22), "tile", 0, Ff.R)
        ex.box(Ff.at(u, 0.3, 4.02), (0.85, 0.24, 0.1), "cactus_dk", 0, Ff.R)
        for k in (-0.3, 0.0, 0.3):
            ex.cyl(Ff.at(u + k, 0.32, 4.06), 0.11, 0.16, "pink" if k else "gold", sides=4)
    # stage 3: soda jerk in a white cap
    person(res, (1.0, 2.75, 0.28), s=0.8, shirt="pink", hat="white", apron=True, hat_kind="soda")
    return P


def sail(b, angle, hub, L=3.6, width=1.05):
    """One windmill sail in the XZ plane at Blender y = hub.y (pointing at `angle` deg from +X, CCW seen from front)."""
    hub = Vector(hub)
    a = math.radians(angle)
    d = Vector((math.cos(a), 0, math.sin(a)))
    n = Vector((-math.sin(a), 0, math.cos(a)))     # sail side (trailing)
    R = Matrix((d, Vector((0, 1, 0)), n)).transposed()
    b.box(hub + d * (L / 2 + 0.1) + Vector((0, 0.06, 0)), (L + 0.2, 0.16, 0.18), "timber", 0, R)
    r0, r1 = 0.95, L - 0.05
    b.box(hub + d * ((r0 + r1) / 2) + n * (width / 2 + 0.06) + Vector((0, 0.1, 0)),
          (r1 - r0, 0.06, width), "canvas", 0, R)
    b.box(hub + d * ((r0 + r1) / 2) + n * (width + 0.06) + Vector((0, 0.12, 0)),
          (r1 - r0, 0.08, 0.1), "red", 0, R)
    for t in (r0, (r0 + r1) / 2, r1):
        b.box(hub + d * t + n * (width / 2 + 0.06) + Vector((0, 0.16, 0)), (0.08, 0.08, width + 0.12), "timber", 0, R)
    b.box(hub + d * (L + 0.12) + Vector((0, 0.06, 0)), (0.26, 0.22, 0.26), "gold", 0, R)


def build_mill(bid):
    P = new_parts(bid, ("Hub", "Sail1", "Sail2", "Sail3", "Sail4"))
    b, lit, ex, res = P["Base"], P["stage1_lights"], P["stage2_extras"], P["stage3_resident"]
    b.cyl((0, 0, 0), 3.62, 0.42, "sand_dk", sides=12, rz=15)
    ring_wall(b, circle(3.45, 12, math.radians(15)), circle(2.65, 12, math.radians(15)), 0.42, 0.6, "cactus")
    b.cyl((0, 0, 0.42), 2.6, 0.12, "sand", sides=12, rz=15)
    # tapered round tower
    Z0, Z1, R0, R1 = 0.5, 10.6, 2.2, 1.6
    rings = [(circle(R0, 10), Z0, (0, 0)), (circle(R1, 10), Z1, (0, 0))]
    b.loft(rings, "adobe")

    def rad_at(z):
        return R0 + (R1 - R0) * (z - Z0) / (Z1 - Z0)
    for z, h in ((Z0, 0.55), (5.3, 0.3), (Z1 - 0.45, 0.45)):
        r = rad_at(z) + 0.08
        b.cyl((0, 0, z), r, h, "sand", sides=10, r2=rad_at(z + h) + 0.08)
    # cap: timber eave ring + conical tile roof with ribs + gold finial
    b.cyl((0, 0, Z1 - 0.05), 2.05, 0.22, "timber", sides=10)
    b.cyl((0, 0, Z1 + 0.15), 1.95, 2.7, "tile", sides=10, r2=0.18)
    for k in range(10):
        a = 2 * math.pi * (k + 0.5) / 10
        p0 = Vector((1.95 * math.cos(a), 1.95 * math.sin(a), Z1 + 0.15))
        p1 = Vector((0.2 * math.cos(a), 0.2 * math.sin(a), Z1 + 2.85))
        nrm = Vector((math.cos(a) * 2.7, math.sin(a) * 2.7, 1.77)).normalized()
        b.wedge(p0, p1, nrm, 0.3, 0.13, "tile_dk", embed=0.05, extend=0.0)
    b.cyl((0, 0, Z1 + 2.8), 0.12, 0.9, "gold", sides=6)
    b.ico((0, 0, Z1 + 3.75), 0.36, "gold", 1)
    # door + windows on the round wall
    zf = 0.5
    Ff = Face("front", rad_at(1.5) - 0.05)
    plank_door(b, Ff, 0.0, zf, 1.0, 2.0, frame="sand", plank="plank")
    b.box(Ff.at(0, 0.2, zf + 2.25), (1.4, 0.36, 0.36), "sand", 0, Ff.R)
    for ang, z in ((35, 4.3), (-40, 6.7), (150, 4.0), (210, 7.6), (90, 8.6)):
        a = math.radians(ang)
        r = rad_at(z) - 0.05
        F = Face("front", r)
        Rz = Matrix.Rotation(a, 3, "Z")
        F.R = Rz @ F.R
        F.at = (lambda Rz_, r_: (lambda u, w, v: Rz_ @ Vector((u, r_ + w, v))))(Rz, r)
        deep_window(b, F, 0.0, z, 0.6, 0.7, lit, frame="turq")
    # axle + hub mount
    HUB = Vector((0, 2.5, 11.2))
    b.cyl((0, 0.8, HUB.z), 0.22, 1.75, "timber", sides=6, R=rot_xyz(x=-90))
    b.box((0, 1.75, HUB.z - 0.05), (0.7, 0.9, 0.6), "timber_dk", 0)
    # water trough + garden (green family)
    b.box((-2.3, 1.75, 0.62), (1.3, 0.62, 0.42), "timber", 0, rot_xyz(z=-38))
    b.box((-2.3, 1.75, 0.84), (1.15, 0.48, 0.04), "sky", 0, rot_xyz(z=-38))
    for ang in (60, 125, 235, 300):
        a = math.radians(ang)
        saguaro(b, (3.0 * math.cos(a), 3.0 * math.sin(a), 0.5), 0.9 + 0.2 * (ang % 3), 0.7)
    post_lantern(b, lit, (2.45, 2.25, 0.42), 1.5)
    post_lantern(b, lit, (-2.9, -1.3, 0.42), 1.5)
    # anim parts: hub + 4 sails (pivots at the hub centre)
    hb = P["anim"]["Hub"]
    hb.cyl((0, HUB.y - 0.15, HUB.z), 0.5, 0.42, "gold", sides=8, R=rot_xyz(x=-90), rz=22.5)
    hb.cyl((0, HUB.y + 0.27, HUB.z), 0.36, 0.2, "brass", sides=8, R=rot_xyz(x=-90), r2=0.12, rz=22.5)
    hb.pivot = tuple(HUB)
    for i in range(4):
        sb = P["anim"]["Sail%d" % (i + 1)]
        sail(sb, 45 + 90 * i, HUB + Vector((0, 0.05, 0)))
        sb.pivot = tuple(HUB)
    # stage 2: flower beds + more cacti + grain sacks
    flower_bed(ex, (1.9, -2.3, 0.42), 1.5, 0.5)
    flower_bed(ex, (-1.6, -2.55, 0.42), 1.3, 0.5, ("gold", "pink"))
    prickly_pear(ex, (2.95, 0.3, 0.42), 0.9, potted=False)
    for i, (x, y) in enumerate(((1.25, 2.85), (1.65, 2.95))):
        ex.ico((x, y, 0.75), 0.28, "canvas", 2, scale=(1, 0.85, 0.95))
    # stage 3: farmer
    person(res, (-1.05, 2.75, 0.42), s=0.8, shirt="denim", hat="gold")
    return P


def build_depot(bid):
    P = new_parts(bid, ("HourHand", "MinuteHand", "Lantern1", "Lantern2", "Lantern3", "SteamCap"))
    b, lit, ex, res = P["Base"], P["stage1_lights"], P["stage2_extras"], P["stage3_resident"]
    b.box((0, 0, 0.17), (7.2, 6.8, 0.34), "timber", 0)
    b.box((0, 3.3, 0.17), (7.25, 0.2, 0.34), "timber_dk", 0)
    b.box((0, -1.2, 0.4), (6.7, 4.0, 0.14), "sand_dk", 0)
    Z0, HW, HD, HH, yc = 0.34, 6.3, 3.6, 3.7, -1.2
    adobe(b, (0, yc, Z0), HW, HD, HH, "adobe_rose", r=0.25, segs=1, taper=0.06, soft=0.1)
    yf = yc + HD / 2 - 0.03
    b.box((0, yc, Z0 + 0.3), (HW + 0.1, HD + 0.1, 0.6), "sand", 0)
    # big tile roof: long front slope over the platform
    zr, ye, ze, yb, zb = 5.25, 2.85, 3.25, -3.25, 3.9
    prof_x = 3.55
    t = 0.18
    prof = [(yb, zb), (yc, zr), (ye, ze), (ye, ze + t), (yc, zr + t), (yb, zb + t)]
    prof = [(y, z) for y, z in prof]
    M = Matrix.Rotation(math.radians(90), 4, "Z")
    b.poly_prism([(y, z) for y, z in prof], -prof_x, prof_x, "tile", M)
    # ribs on the front slope
    nf = Vector((0, ze - zr, -(ye - yc))).normalized()
    nf = Vector((0, -nf.y, -nf.z)) if nf.z < 0 else nf
    nf = Vector((0, (zr - ze), (ye - yc))).normalized()
    for k in range(7):
        x = -prof_x + 2 * prof_x * (k + 0.5) / 7
        b.wedge((x, ye, ze + t), (x, yc, zr + t), nf, 0.28, 0.12, "tile_dk", embed=0.04, extend=0.0)
    b.cyl((-prof_x - 0.05, yc, zr + t - 0.02), 0.15, 2 * prof_x + 0.1, "tile_dk", sides=6, R=rot_xyz(y=90))
    # canopy posts + braces
    for x in (-3.15, -1.05, 1.05, 3.15):
        b.box((x, 2.6, Z0 + 1.45), (0.2, 0.2, 2.9), "timber", 0)
        b.box((x, 2.2, Z0 + 2.75), (0.12, 0.9, 0.12), "timber", 0, rot_xyz(x=-35))
    b.box((0, 2.6, Z0 + 2.95), (6.6, 0.24, 0.22), "timber", 0)
    # clock tower
    TX, TY, TW = 0.0, -1.0, 2.2
    b.box((TX, TY, 7.2), (TW, TW, 6.6), "sand", 0)
    Ft = Face("front", TY + TW / 2, TX, 0)
    Ft = Face("front", TW / 2, TX, TY)
    quoins(b, Ft, -TW / 2, 4.6, 10.4, 0.42, 0.06)
    quoins(b, Ft, TW / 2, 4.6, 10.4, 0.42, 0.06)
    b.box((TX, TY, 10.55), (TW + 0.5, TW + 0.5, 0.3), "timber", 0)
    b.cyl((TX, TY, 10.7), 1.95, 2.5, "tile", sides=4, r2=0.12, rz=45)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        p0 = Vector((TX + 1.95 * math.cos(a), TY + 1.95 * math.sin(a), 10.7))
        p1 = Vector((TX + 0.1 * math.cos(a), TY + 0.1 * math.sin(a), 13.15))
        nrm = Vector((math.cos(a), math.sin(a), 0.8)).normalized()
        b.wedge(p0, p1, nrm, 0.28, 0.14, "tile_dk", embed=0.05, extend=0.0)
    b.cyl((TX, TY, 13.1), 0.08, 0.55, "gold", sides=6)
    b.cyl((TX, TY + 0.05, 14.0), 0.42, 0.1, "gold", sides=8, R=rot_xyz(x=-90))
    for k in range(8):
        a = 2 * math.pi * k / 8
        b.box((TX + 0.62 * math.cos(a), TY + 0.05, 14.0 + 0.62 * math.sin(a)), (0.3, 0.06, 0.1), "gold", 0,
              rot_xyz(y=-math.degrees(a)))
    # clock face
    CZ = 8.55
    CY = TY + TW / 2
    Rf = rot_xyz(x=-90)
    b.cyl((TX, CY - 0.05, CZ), 1.0, 0.17, "gold", sides=12, R=Rf)
    b.cyl((TX, CY - 0.05, CZ), 0.84, 0.21, "canvas", sides=12, R=Rf)
    for k in range(4):
        a = math.pi / 2 * k
        b.box((TX + 0.66 * math.cos(a), CY + 0.17, CZ + 0.66 * math.sin(a)), (0.12, 0.04, 0.12), "iron", 0)
    b.cyl((TX, CY + 0.14, CZ), 0.09, 0.08, "iron", sides=6, R=Rf)
    hh = P["anim"]["HourHand"]
    hh.box((TX, CY + 0.2, CZ + 0.24), (0.13, 0.04, 0.5), "iron", 0, None)
    hh.pivot = (TX, CY + 0.2, CZ)
    mh = P["anim"]["MinuteHand"]
    mh.box((TX, CY + 0.25, CZ + 0.34), (0.09, 0.04, 0.72), "timber_dk", 0, None)
    mh.pivot = (TX, CY + 0.25, CZ)
    # rotate hands to their rest time (5:50 = sunset) about the clock axis (Blender Y)
    P["_hand_rest"] = {"HourHand": -175.0, "MinuteHand": 60.0}
    for side, u in (("right", 0.0), ("left", 0.0)):
        F = Face(side, TW / 2, TX, TY)
        deep_window(b, F, u, 7.0, 0.55, 0.9, lit, frame="turq", sill=False)
    deep_window(b, Ft, 0.0, 6.4, 0.55, 0.8, lit, frame="turq", sill=False)
    # hall front: double door + ticket windows
    Ff = Face("front", yf + 0.0)
    plank_door(b, Ff, 0.0, Z0 + 0.06, 1.35, 2.15, frame="sand", plank="turq", brace="timber_dk")
    deep_window(b, Ff, -1.95, 1.85, 1.0, 1.05, lit, frame="turq", cross=True)
    deep_window(b, Ff, 1.95, 1.85, 1.0, 1.05, lit, frame="turq", cross=True)
    Fr = Face("right", HW / 2, 0, yc)
    deep_window(b, Fr, 0.0, 1.9, 0.9, 0.9, lit, frame="turq")
    Fl = Face("left", HW / 2, 0, yc)
    deep_window(b, Fl, 0.0, 1.9, 0.9, 0.9, lit, frame="turq")
    # steam stack (right side of the roof) + cap (anim)
    SX, SY = 2.35, -1.75
    b.cyl((SX, SY, 4.0), 0.3, 2.7, "iron", sides=8)
    b.cyl((SX, SY, 6.6), 0.3, 0.6, "iron", sides=8, r2=0.52)
    b.cyl((SX, SY, 5.0), 0.36, 0.14, "brass", sides=8)
    cap = P["anim"]["SteamCap"]
    cap.cyl((SX, SY, 7.22), 0.56, 0.12, "brass", sides=8)
    cap.cyl((SX, SY, 7.34), 0.5, 0.36, "iron", sides=8, r2=0.14)
    cap.ico((SX, SY, 7.78), 0.12, "brass", 1)
    cap.pivot = (SX, SY, 7.22)
    # lantern row: hooks + caps in Base, glow globes animated
    for i, x in enumerate((-2.1, 0.0, 2.1)):
        hz = Z0 + 2.95
        b.box((x, 2.6, hz - 0.32), (0.05, 0.05, 0.45), "iron", 0)
        b.cyl((x, 2.6, hz - 0.62), 0.24, 0.12, "iron", sides=6, r2=0.08)
        lg = P["anim"]["Lantern%d" % (i + 1)]
        lg.cyl((x, 2.6, hz - 1.1), 0.18, 0.5, "glow", sides=6, r2=0.22)
        lg.pivot = (x, 2.6, hz - 0.62)
    # bench
    b.box((-2.4, 1.95, 0.75), (1.4, 0.45, 0.1), "plank", 0)
    for sx in (-0.55, 0.55):
        b.box((-2.4 + sx, 1.95, 0.55), (0.1, 0.4, 0.42), "timber_dk", 0)
    # stage 2: luggage stack + hand cart + potted cactus
    ex.box((2.3, 2.1, 0.62), (0.9, 0.55, 0.56), "red", 0, rot_xyz(z=8))
    ex.box((2.3, 2.1, 1.1), (0.7, 0.45, 0.4), "turq", 0, rot_xyz(z=-6))
    ex.box((2.3, 2.1, 1.38), (0.25, 0.08, 0.14), "brass", 0)
    ex.box((1.5, 2.7, 0.66), (0.45, 0.4, 0.6), "canvas", 0)
    prickly_pear(ex, (-3.15, 1.6, 0.34), 0.9)
    prickly_pear(ex, (3.2, 1.55, 0.34), 0.8)
    # stage 3: station agent in a cap
    person(res, (-0.95, 2.05, 0.34), s=0.8, shirt="navy", hat="navy", hat_kind="cap")
    return P


def build_lodge(bid):
    P = new_parts(bid, ("Tier1", "Tier2", "Tier3", "StarLantern"))
    b, lit, ex, res = P["Base"], P["stage1_lights"], P["stage2_extras"], P["stage3_resident"]
    # mesa rock base (strata)
    adobe(b, (0, 0, 0), 7.35, 7.2, 0.55, "sand_dk", r=0.9, segs=2, taper=0.12, soft=0.08)
    adobe(b, (0, -0.1, 0.55), 6.9, 6.6, 0.45, "sand", r=0.8, segs=2, taper=0.1, soft=0.08)
    b.box((0, 3.35, 0.27), (1.8, 0.5, 0.54), "sand", 0)
    b.box((0, 3.05, 0.6), (1.6, 0.5, 0.5), "sand_dk", 0)
    Z0, W, D, H, yc = 1.0, 6.2, 5.4, 4.6, -0.25
    adobe(b, (0, yc, Z0), W, D, H, "adobe", r=0.45, segs=2, taper=0.1, soft=0.12)
    ztop = Z0 + H
    parapet(b, (0, yc, ztop - 0.06), W - 0.4, D - 0.4, 0.42, 0.28, "adobe_lt", r=0.35)
    yf = yc + D / 2 - 0.02
    Ff = Face("front", yf)
    Fr = Face("right", W / 2 - 0.02, 0, yc)
    Fl = Face("left", W / 2 - 0.02, 0, yc)
    quoins(b, Ff, -W / 2 + 0.1, Z0, ztop, 0.5)
    quoins(b, Ff, W / 2 - 0.1, Z0, ztop, 0.5)
    plank_door(b, Ff, 0.0, Z0, 1.3, 2.1, frame="sand", plank="navy", brace="gold", lintel="timber")
    for u in (-1.85, 1.85):
        deep_window(b, Ff, u, 2.1, 0.85, 0.9, lit, frame="turq", cross=True)
        deep_window(b, Ff, u, 4.55, 0.8, 0.9, lit, frame="turq")
    deep_window(b, Ff, 0.0, 4.6, 0.7, 0.9, lit, frame="turq")
    deep_window(b, Fr, 0.0, 2.2, 0.85, 0.9, lit, frame="turq")
    deep_window(b, Fr, 0.0, 4.5, 0.75, 0.85, lit, frame="turq")
    deep_window(b, Fl, 0.0, 2.2, 0.85, 0.9, lit, frame="turq")
    vigas(b, Ff, (-2.4, -1.2, 0.0, 1.2, 2.4), 3.3, out=1.05, r=0.14)          # balcony joists
    vigas(b, Fr, (-1.8, -0.6, 0.6, 1.8), ztop - 0.45, out=0.4)
    b.box(Ff.at(0, 0.62, 3.5), (5.6, 1.1, 0.16), "plank", 0, Ff.R)            # balcony deck
    railing(b, Ff.at(-2.75, 1.1, 3.58), Ff.at(2.75, 1.1, 3.58), 0.6, 7, "timber")
    wall_lantern(b, lit, Ff, -1.0, 2.2)
    wall_lantern(b, lit, Ff, 1.0, 2.2)
    # tiers (anim): each with parapet, windows, vigas
    tiers = [("Tier1", (0.25, -0.65), 4.5, 4.0, ztop - 0.05, 3.7, "adobe_rose"),
             ("Tier2", (-0.15, -0.95), 3.2, 2.9, ztop - 0.05 + 3.7, 3.6, "adobe"),
             ("Tier3", (0.05, -1.05), 2.2, 2.1, ztop - 0.05 + 7.3, 3.5, "adobe_rose")]
    for name, (cx, cy), w, d, z0, h, mat in tiers:
        tb = P["anim"][name]
        tb.pivot = (cx, cy, z0)
        adobe(tb, (cx, cy, z0), w, d, h, mat, r=0.38, segs=2, taper=0.08, soft=0.1)
        F = Face("front", d / 2 - 0.02, cx, cy)
        Fr_ = Face("right", w / 2 - 0.02, cx, cy)
        if name != "Tier3":
            parapet(tb, (cx, cy, z0 + h - 0.06), w - 0.3, d - 0.3, 0.36, 0.24, "adobe_lt", r=0.3)
            vigas(tb, F, [(-w / 2 + 0.6) + k * (w - 1.2) / 3 for k in range(4)], z0 + h - 0.45, out=0.38)
        if name == "Tier1":
            for u in (-1.1, 1.1):
                deep_window(tb, F, u, z0 + 1.7, 0.75, 0.85, lit, frame="turq", cross=True)
            deep_window(tb, Fr_, 0.0, z0 + 1.7, 0.7, 0.8, lit, frame="turq")
            shed_roof(tb, F.at(0, -0.05, z0 + 2.6), F.at(0, 0.85, z0 + 2.25), 3.6, ribs=5)
        elif name == "Tier2":
            plank_door(tb, F, -0.55, z0 + 0.0, 0.75, 1.55, frame="sand", plank="turq")
            deep_window(tb, F, 0.75, z0 + 1.55, 0.6, 0.75, lit, frame="turq")
            deep_window(tb, Fr_, 0.0, z0 + 1.6, 0.6, 0.75, lit, frame="turq")
            tb.box(F.at(0, 0.45, z0 + 0.02), (3.0, 0.9, 0.14), "plank", 0, F.R)
            railing(tb, F.at(-1.35, 0.85, z0 + 0.06), F.at(1.35, 0.85, z0 + 0.06), 0.5, 5, "timber")
        else:
            round_window(tb, F, 0.0, z0 + 1.7, 0.42, lit, frame="gold", pane="navy")
            round_window(tb, Fr_, 0.0, z0 + 1.7, 0.36, lit, frame="gold", pane="navy")
            # crown: ring + 8 gold-capped merlons
            parapet(tb, (cx, cy, z0 + h - 0.06), w + 0.2, d + 0.2, 0.3, 0.3, "adobe_lt", r=0.3)
            for k in range(8):
                a = 2 * math.pi * (k + 0.5) / 8
                px, py = cx + (w / 2) * 1.0 * math.cos(a), cy + (d / 2) * 1.0 * math.sin(a)
                tb.box((px, py, z0 + h + 0.45), (0.4, 0.4, 0.42), "gold" if k % 2 else "adobe_lt", 0, rot_xyz(z=math.degrees(a)))
            tb.cyl((cx, cy, z0 + h), 0.14, 3.2, "timber", sides=6)
            tb.cyl((cx, cy, z0 + h + 0.25), 0.3, 0.3, "gold", sides=6, r2=0.16)
            torus(tb, (cx, cy + 0.0, z0 + h + 4.75), 1.65, 0.08, 12, 4, "gold", Rm=rot_xyz(x=90))
            for k in (-1, 1):
                tb.box((cx + k * 1.66, cy, z0 + h + 4.75), (0.14, 0.14, 0.3), "gold", 0)
    ztier3 = tiers[2][4] + tiers[2][5]
    st = P["anim"]["StarLantern"]
    SC = (tiers[2][1][0], tiers[2][1][1], ztier3 + 4.75)
    star_prism(st, SC, 1.3, 0.56, 0.42, "star_glow")
    st.pivot = SC
    # stage 2: cactus garden on the mesa, pots on the balcony, ristras
    saguaro(ex, (-3.0, 2.6, 1.0), 1.4, 0.9)
    saguaro(ex, (3.05, -2.6, 1.0), 1.7, 1.0)
    prickly_pear(ex, (2.9, 2.75, 1.0), 0.9)
    for u in (-2.3, 2.3):
        pot(ex, Ff.at(u, 0.85, 3.58), 0.18, 0.28, "tile")
        ex.ico(Ff.at(u, 0.85, 3.98), 0.2, "cactus", 1)
    # stage 3: resident on the balcony
    person(res, Ff.at(1.4, 0.6, 3.58), s=0.75, shirt="navy", hat="gold")
    return P


def petal_geo(b, d_ang, R, z0, thick, open_deg, steps_t=4, steps_p=4):
    """Quarter dome over azimuth d_ang +- 45 deg, built closed then rotated open about its hinge."""
    bm = b.bm
    a0 = math.radians(d_ang)
    outer, inner = [], []
    for i in range(steps_p + 1):
        phi = math.radians(90.0 * i / steps_p)
        ro, ri = [], []
        for j in range(steps_t + 1):
            th = a0 + math.radians(-45 + 90.0 * j / steps_t)
            if i == steps_p and j > 0:
                ro.append(ro[0])
                ri.append(ri[0])
                continue
            ro.append(bm.verts.new((R * math.cos(phi) * math.cos(th), R * math.cos(phi) * math.sin(th), z0 + R * math.sin(phi))))
            rr = R - thick
            ri.append(bm.verts.new((rr * math.cos(phi) * math.cos(th), rr * math.cos(phi) * math.sin(th), z0 + rr * math.sin(phi))))
        outer.append(ro)
        inner.append(ri)
    gold_cols = {0, steps_t - 1}
    faces = []
    for i in range(steps_p):
        for j in range(steps_t):
            q = [outer[i][j], outer[i][j + 1], outer[i + 1][j + 1], outer[i + 1][j]]
            q2 = [inner[i][j + 1], inner[i][j], inner[i + 1][j], inner[i + 1][j + 1]]
            for qq, mat in ((q, "gold" if j in gold_cols else "turq"), (q2, "sky")):
                uniq = []
                for v in qq:
                    if v not in uniq:
                        uniq.append(v)
                f = bm.faces.new(uniq)
                f.material_index = b.mi(mat)
                faces.append(f)
    for j in range(steps_t):     # rim
        f = bm.faces.new((inner[0][j], inner[0][j + 1], outer[0][j + 1], outer[0][j]))
        f.material_index = b.mi("gold")
    for jj in (0, steps_t):      # meridian sides
        for i in range(steps_p):
            vs = [outer[i][jj], outer[i + 1][jj], inner[i + 1][jj], inner[i][jj]]
            uniq = []
            for v in vs:
                if v not in uniq:
                    uniq.append(v)
            f = bm.faces.new(uniq)
            f.material_index = b.mi("gold")
    for f in bm.faces:
        f.smooth = False
    dvec = Vector((math.cos(a0), math.sin(a0), 0))
    hinge = dvec * (R * 0.93) + Vector((0, 0, z0))
    axis = Vector((0, 0, 1)).cross(dvec).normalized()
    Mo = Matrix.Translation(hinge) @ Matrix.Rotation(math.radians(open_deg), 4, axis) @ Matrix.Translation(-hinge)
    return hinge, axis, Mo


PETAL_OPEN = 48.0


def build_observatory(bid):
    P = new_parts(bid, ("Petal1", "Petal2", "Petal3", "Petal4", "Sunstone"))
    b, lit, ex, res = P["Base"], P["stage1_lights"], P["stage2_extras"], P["stage3_resident"]
    b.cyl((0, 0, 0), 3.66, 0.6, "sand_dk", sides=14)
    ring_wall(b, circle(3.55, 14), circle(3.05, 14), 0.6, 0.8, "cactus")
    b.cyl((0, 0, 0.6), 3.05, 0.6, "sand", sides=14)
    b.box((0, 3.35, 0.3), (1.5, 0.6, 0.6), "sand", 0)
    b.box((0, 3.0, 0.75), (1.3, 0.5, 0.3), "sand", 0)
    Z0, Z1, R0, R1 = 1.2, 14.4, 2.15, 1.75

    def rad_at(z):
        return R0 + (R1 - R0) * (z - Z0) / (Z1 - Z0)
    b.loft([(circle(R0, 12), Z0, (0, 0)), (circle(R1, 12), Z1, (0, 0))], "adobe_lt")
    for z, h in ((Z0, 0.5), (5.0, 0.28), (9.2, 0.28)):
        b.cyl((0, 0, z), rad_at(z) + 0.08, h, "sand", sides=12, r2=rad_at(z + h) + 0.08)
    # buttresses on the diagonals
    for k in range(4):
        a = math.radians(45 + 90 * k)
        M = Matrix.Translation((math.cos(a) * (R0 + 0.1), math.sin(a) * (R0 + 0.1), 0)) @ Matrix.Rotation(a, 4, "Z")
        rings = [(rrect(1.3, 0.75, 0.1, 0), Z0, (0, 0)), (rrect(0.55, 0.55, 0.1, 0), 7.2, (-0.25, 0))]
        b.loft(rings, "adobe", M=M)
        b.box(M @ Vector((-0.25, 0, 7.25)), (0.7, 0.7, 0.18), "sand", 0, rot_xyz(z=math.degrees(a)))
    # door + windows
    Ff = Face("front", rad_at(2.0) - 0.06)
    plank_door(b, Ff, 0.0, Z0, 1.05, 2.05, frame="sand", plank="navy", brace="gold")
    b.cyl(Ff.at(0, -0.1, Z0 + 2.2), 0.72, 0.36, "sand", sides=8, R=Ff.R @ rot_xyz(x=-90), scale=(1, 0.55, 1))
    for ang, z in ((90, 4.2), (60, 7.6), (120, 7.6), (0, 6.0), (180, 6.0), (90, 11.4), (20, 11.6), (160, 11.6)):
        a = math.radians(ang - 90)
        r = rad_at(z) - 0.06
        F = Face("front", r)
        Rz = Matrix.Rotation(a, 3, "Z")
        F.R = Rz @ F.R
        F.at = (lambda Rz_, r_: (lambda u, w, v: Rz_ @ Vector((u, r_ + w, v))))(Rz, r)
        deep_window(b, F, 0.0, z, 0.45, 0.9, lit, frame="turq", sill=False)
    # balcony ring + gold rail + telescope
    ZB = 9.5
    ring_wall(b, circle(rad_at(ZB) + 0.85, 12), circle(rad_at(ZB) - 0.1, 12), ZB, ZB + 0.22, "timber")
    ring_wall(b, circle(rad_at(ZB) + 0.85, 12), circle(rad_at(ZB) + 0.72, 12), ZB + 0.6, ZB + 0.72, "gold")
    for k in range(12):
        a = 2 * math.pi * (k + 0.5) / 12
        rr = rad_at(ZB) + 0.78
        b.box((rr * math.cos(a), rr * math.sin(a), ZB + 0.44), (0.08, 0.08, 0.5), "gold", 0)
    tp = Vector((1.85, 1.25, ZB + 0.22))
    b.box(tp + Vector((0, 0, 0.35)), (0.3, 0.3, 0.7), "brass", 0)
    Rt = rot_xyz(y=38, z=-30)
    b.cyl(tp + Vector((0, 0, 0.75)) + Rt @ Vector((0, 0, -0.8)), 0.2, 2.5, "brass", sides=8, r2=0.3, R=Rt)
    b.cyl(tp + Vector((0, 0, 0.75)) + Rt @ Vector((0, 0, 1.6)), 0.33, 0.14, "gold", sides=8, R=Rt)
    # ring of vigas under the drum + a second one under the balcony (adobe language on the round tower)
    for zv, n in ((Z1 - 0.55, 10), (ZB - 0.35, 10)):
        for k in range(n):
            a = 2 * math.pi * (k + 0.5) / n
            d = Vector((math.cos(a), math.sin(a), 0))
            b.cyl(d * (rad_at(zv) - 0.15) + Vector((0, 0, zv)), 0.12, 0.6, "timber", sides=5,
                  R=Matrix.Rotation(math.atan2(d.y, d.x) - math.pi / 2, 3, "Z") @ rot_xyz(x=-90))
    # drum + rim + inner floor + pedestal + holder ring
    b.cyl((0, 0, Z1 - 0.05), 2.0, 0.85, "turq", sides=12)
    b.cyl((0, 0, Z1 + 0.78), 2.12, 0.2, "gold", sides=12)
    b.cyl((0, 0, Z1 + 0.96), 1.6, 0.06, "navy", sides=12)
    b.cyl((0, 0, Z1 + 0.98), 0.55, 0.85, "gold", sides=8, r2=0.3)
    torus(b, (0, 0, Z1 + 1.85), 0.75, 0.08, 12, 4, "gold")
    zr = Z1 + 0.98
    for i, ang in enumerate((90, 0, 270, 180)):       # front, right, back, left
        pb = P["anim"]["Petal%d" % (i + 1)]
        hinge, axis, Mo = petal_geo(pb, ang, 2.05, zr, 0.14, PETAL_OPEN)
        bmesh.ops.transform(pb.bm, matrix=Mo, verts=pb.bm.verts)
        pb.pivot = tuple(hinge)
        P.setdefault("_petal", {})["Petal%d" % (i + 1)] = (tuple(axis), PETAL_OPEN)
    sb = P["anim"]["Sunstone"]
    SZ = Z1 + 3.35
    sb.cyl((0, 0, SZ - 1.0), 0.05, 1.0, "sun_glow", sides=8, r2=0.95, rz=22.5)
    sb.cyl((0, 0, SZ), 0.95, 1.35, "sun_glow", sides=8, r2=0.05, rz=22.5)
    for k in range(8):
        a = 2 * math.pi * k / 8
        d = Vector((math.cos(a), math.sin(a), 0))
        p0 = Vector((0, 0, SZ)) + d * 1.2
        p1 = Vector((0, 0, SZ)) + d * 2.0 + Vector((0, 0, 0.35))
        sb.wedge(p0, p1, Vector((0, 0, 1)), 0.34, 0.22, "sun_glow", embed=0.1, extend=0.0)
    sb.pivot = (0, 0, SZ)
    # stage 2: garden on the terrace (cacti, flower beds, round shrubs)
    for k, ang in enumerate((30, 150, 215, 325)):
        a = math.radians(ang)
        p = (3.32 * math.cos(a), 3.32 * math.sin(a), 0.6)
        if k % 2:
            saguaro(ex, p, 1.2, 0.75)
        else:
            ex.ico((p[0], p[1], 1.05), 0.36, "cactus", 1)
            ex.ico((p[0] + 0.1, p[1] + 0.1, 1.38), 0.1, "pink", 1)
    flower_bed(ex, (2.3, -1.6, 1.2), 1.2, 0.45, ("gold", "pink"))
    flower_bed(ex, (-2.2, -1.7, 1.2), 1.2, 0.45, ("pink", "red"))
    for sx in (-1, 1):
        prickly_pear(ex, (sx * 1.3, 2.75, 1.2), 0.75)
    # stage 3: astronomer on the balcony
    person(res, (-1.3, 2.25, ZB + 0.22), s=0.72, shirt="navy", hat="navy", hat_kind="cap")
    post_lantern(b, lit, (2.4, 2.45, 1.2), 1.3)
    post_lantern(b, lit, (-2.4, 2.45, 1.2), 1.3)
    return P


BUILDERS = {
    "ww_adobe_casita": build_casita, "ww_general_store": build_store, "ww_pueblo_tower": build_pueblo,
    "ww_soda_parlor": build_parlor, "ww_goldwind_mill": build_mill, "ww_sunset_depot": build_depot,
    "ww_starfall_lodge": build_lodge, "ww_sunstone_observatory": build_observatory,
}
ROLE_ORDER = ["Base", "stage1_lights", "stage2_extras", "stage3_resident"]


# ------------------------------------------------------------------ materials + scene
def get_palette_image(path):
    img = bpy.data.images.get("hac_wildwest_palette.png")
    if img is None:
        img = bpy.data.images.load(path)
    else:
        img.filepath = path
        img.reload()
    return img


def make_materials(img):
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
                bsdf.inputs["Emission Strength"].default_value = 2.0
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        rgb = hex_rgb(hx)
        m.diffuse_color = (srgb_to_lin(rgb[0]), srgb_to_lin(rgb[1]), srgb_to_lin(rgb[2]), 1.0)


def wipe():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.actions,
                 bpy.data.cameras, bpy.data.lights, bpy.data.collections, bpy.data.worlds):
        for item in list(coll):
            coll.remove(item)
    for img in list(bpy.data.images):
        bpy.data.images.remove(img)
    keep = bpy.data.scenes[0]
    for sc in list(bpy.data.scenes)[1:]:
        bpy.data.scenes.remove(sc)
    return keep


def purge_orphans():
    for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)


def build():
    sc = wipe()
    sc.name = "hac_wildwest"
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    os.makedirs(EXPORT, exist_ok=True)
    pal = os.path.join(EXPORT, "hac_wildwest_palette.png")
    palette_png(pal)
    make_materials(get_palette_image(pal))
    info = {}
    for bid, name, fam, rar, sig in CATALOG:
        coll = bpy.data.collections.new(bid)
        sc.collection.children.link(coll)
        P = BUILDERS[bid](bid)
        objs = {}
        for role in ROLE_ORDER:
            bl = P[role]
            if bl.tris() == 0:
                bl.bm.free()
                continue
            objs[role] = bl.finish(coll)
        for part, bl in P["anim"].items():
            assert bl.pivot is not None, (bid, part)
            ob = bl.finish(coll)
            objs["anim_" + part] = ob
        # depot clock hands: turn to their rest time about the clock axis (Blender Y through the pivot)
        for part, ang in P.get("_hand_rest", {}).items():
            ob = objs["anim_" + part]
            ob.data.transform(Matrix.Rotation(math.radians(ang), 4, "Y"))
            ob.data.update()
        info[bid] = {"objects": {k: v.name for k, v in objs.items()},
                     "petal": P.get("_petal", {})}
    return sc, info


# ------------------------------------------------------------------ stats
def mesh_world_bbox(ob):
    M = ob.matrix_world
    pts = [M @ v.co for v in ob.data.vertices]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return lo, hi


def stats(info):
    bpy.context.view_layer.update()
    out = {}
    for bid, name, fam, rar, sig in CATALOG:
        objs = [bpy.data.objects[n] for n in info[bid]["objects"].values()]
        rows = {}
        lo, hi = [1e9] * 3, [-1e9] * 3
        for ob in objs:
            t = sum(len(p.vertices) - 2 for p in ob.data.polygons)
            l, h = mesh_world_bbox(ob)
            lo = [min(a, b) for a, b in zip(lo, l)]
            hi = [max(a, b) for a, b in zip(hi, h)]
            rows[ob.name] = t
        tot = sum(rows.values())
        out[bid] = {"tris": tot, "budget": BUDGET[rar], "parts": len(objs), "objects": rows,
                    "size": [round(hi[i] - lo[i], 2) for i in range(3)], "min": [round(x, 2) for x in lo],
                    "max": [round(x, 2) for x in hi], "hmax": HMAX[rar]}
    return out


def check_stats(st):
    problems = []
    for bid, s in st.items():
        if s["tris"] > s["budget"]:
            problems.append("%s tris %d > %d" % (bid, s["tris"], s["budget"]))
        if s["max"][2] > s["hmax"]:
            problems.append("%s height %.2f > %.1f" % (bid, s["max"][2], s["hmax"]))
        if s["min"][2] < -1e-3:
            problems.append("%s below ground %.3f" % (bid, s["min"][2]))
        for i in range(2):
            if max(abs(s["min"][i]), abs(s["max"][i])) > FOOT / 2 + 1e-3:
                problems.append("%s footprint axis %d: %.2f..%.2f" % (bid, i, s["min"][i], s["max"][i]))
        if s["parts"] > MAX_PARTS:
            problems.append("%s parts %d > %d" % (bid, s["parts"], MAX_PARTS))
    return problems


# ------------------------------------------------------------------ renders
def engine_id():
    items = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    return "BLENDER_EEVEE" if "BLENDER_EEVEE" in items else ("BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in items else items[0])


def simple_mat(name, rgb, emit=False):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if emit:
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*rgb, 1.0)
        em.inputs["Strength"].default_value = 1.0
        nt.links.new(em.outputs[0], out.inputs["Surface"])
    else:
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bs.inputs["Base Color"].default_value = (*rgb, 1.0)
        bs.inputs["Roughness"].default_value = 0.95
        nt.links.new(bs.outputs[0], out.inputs["Surface"])
    return m


def render_setup(name, res):
    old = bpy.data.scenes.get(name)
    if old:
        for ob in list(old.collection.all_objects):
            if ob.name.startswith(name + "__"):
                bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.scenes.remove(old)
    purge_orphans()
    sc = bpy.data.scenes.new(name)
    sc.render.engine = engine_id()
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
    try:
        sc.eevee.use_shadows = True
    except Exception:
        pass
    w = bpy.data.worlds.get("hac_ww_world") or bpy.data.worlds.new("hac_ww_world")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.55, 0.68, 0.85, 1.0)
        bg.inputs["Strength"].default_value = 0.55
    sc.world = w
    coll = sc.collection
    me = bpy.data.meshes.new(name + "__floor")
    s = 200.0
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(simple_mat("hac_ww_floor", (0.62, 0.45, 0.30)))
    fl = bpy.data.objects.new(name + "__floor", me)
    coll.objects.link(fl)
    sun = bpy.data.lights.new(name + "__sun", "SUN")
    sun.energy = 3.2
    sun.angle = math.radians(6)
    sun.color = (1.0, 0.95, 0.86)
    so = bpy.data.objects.new(name + "__sun", sun)
    so.rotation_euler = (math.radians(48), 0.0, math.radians(200))
    coll.objects.link(so)
    fill = bpy.data.lights.new(name + "__fill", "SUN")
    fill.energy = 0.9
    fill.color = (0.75, 0.82, 1.0)
    fill.specular_factor = 0.0
    try:
        fill.use_shadow = False
    except Exception:
        pass
    fo = bpy.data.objects.new(name + "__fill", fill)
    fo.rotation_euler = (math.radians(65), 0.0, math.radians(-110))
    coll.objects.link(fo)
    return sc


def add_label(sc, text, loc, elev, size=0.75, rot_z=180.0):
    cu = bpy.data.curves.new("%s__label_%s" % (sc.name, text), "FONT")
    cu.body = text
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.size = size
    ob = bpy.data.objects.new(sc.name + "__lbl_" + text, cu)
    ob.data.materials.append(simple_mat("hac_ww_label", (0.10, 0.08, 0.12), emit=True))
    ob.visible_shadow = False
    ob.location = loc
    ob.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(rot_z))
    sc.collection.objects.link(ob)
    return ob


def add_camera(sc, center, elev, ortho, dist=80.0, azim=0.0):
    cam = bpy.data.cameras.new(sc.name + "__cam")
    cam.type = "ORTHO"
    cam.ortho_scale = ortho
    cam.clip_end = 500
    co = bpy.data.objects.new(sc.name + "__cam", cam)
    e = math.radians(elev)
    a = math.radians(azim)
    cx, cy, cz = center
    co.location = (cx - dist * math.cos(e) * math.sin(a), cy + dist * math.cos(e) * math.cos(a), cz + dist * math.sin(e))
    co.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180 + azim))
    sc.collection.objects.link(co)
    sc.camera = co
    return co


def dup_into(sc, src, M):
    ob = src.copy()
    ob.animation_data_clear()
    ob.name = sc.name + "__" + src.name
    sc.collection.objects.link(ob)
    ob.matrix_world = M @ src.matrix_basis
    return ob


def do_render(sc, path):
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


LINEUP_RZ = 28.0


def lineup_positions():
    xs, x = [], 0.0
    for i in range(8):
        xs.append(x)
        x += 9.6 if i % 2 == 0 else 12.6
    mid = (xs[0] + xs[-1]) / 2
    return [mid - v for v in xs]   # image right = world -X (camera looks from +Y)


def render_lineup(info, path, roles=None, elev=30.0):
    os.makedirs(EVID, exist_ok=True)
    sc = render_setup("render_lineup", (3600, 1500))
    xs = lineup_positions()
    for i, (bid, name, fam, rar, sig) in enumerate(CATALOG):
        M = Matrix.Translation((xs[i], 0, 0)) @ Matrix.Rotation(math.radians(LINEUP_RZ), 4, "Z")
        for role, oname in info[bid]["objects"].items():
            if roles and role not in roles:
                continue
            dup_into(sc, bpy.data.objects[oname], M)
        add_label(sc, name, (xs[i], 7.0, 0.7), elev, 0.8)
        add_label(sc, rar, (xs[i], 8.5, 0.5), elev, 0.7)
    add_camera(sc, (0, 2.0, 8.6), elev, 92.0)
    do_render(sc, path)
    greyscale_copy(path, path[:-4] + "_grey.png")
    return path


# ------------------------------------------------------------------ signature motion (hatch-motion v2 schema)
FPS = 100
EASE_TO_BL = {
    "linear": ("LINEAR", "AUTO"), "constant": ("CONSTANT", "AUTO"),
    "sine_in": ("SINE", "EASE_IN"), "sine_out": ("SINE", "EASE_OUT"), "sine_inout": ("SINE", "EASE_IN_OUT"),
    "quad_in": ("QUAD", "EASE_IN"), "quad_out": ("QUAD", "EASE_OUT"), "quad_inout": ("QUAD", "EASE_IN_OUT"),
    "cubic_out": ("CUBIC", "EASE_OUT"), "back_out": ("BACK", "EASE_OUT"),
}
BL_TO_EASE = {v: k for k, v in EASE_TO_BL.items()}
SIG_OF = {bid: sig for bid, _, _, _, sig in CATALOG if sig}


def rbx_to_bl_pos(p):
    return (p[0], -p[2], p[1])


def bl_to_rbx_pos(b):
    return [b[0], b[2], -b[1]]


def rbx_to_bl_rot(r):  # degrees (Roblox CFrame.Angles x, y, z) -> radians Blender euler, rotation_mode YZX
    return (math.radians(r[0]), math.radians(-r[2]), math.radians(r[1]))


def bl_to_rbx_rot(b):
    return [math.degrees(b[0]), math.degrees(b[2]), -math.degrees(b[1])]


def rbx_to_bl_scale(s):
    return (s[0], s[2], s[1])


def bl_to_rbx_scale(b):
    return [b[0], b[2], b[1]]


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
    if t <= keys[0]["t"]:
        k = keys[0]
        return k[field] if field == "fade" else k[field][i]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            u = (t - a["t"]) / (b["t"] - a["t"])
            e = ease_fn(a["ease"], u)
            va = a[field] if field == "fade" else a[field][i]
            vb = b[field] if field == "fade" else b[field][i]
            return va + (vb - va) * e
    k = keys[-1]
    return k[field] if field == "fade" else k[field][i]


def K(t, pivot, off=(0, 0, 0), rot=(0, 0, 0), sc=1.0, fade=0.0, ease="sine_inout"):
    if isinstance(sc, (int, float)):
        sc = (sc, sc, sc)
    return {"t": round(t, 4), "pos": [pivot[i] + off[i] for i in range(3)], "rotDeg": list(rot), "scale": list(sc),
            "fade": fade, "ease": ease}


def reduced_tracks(pieces, lights):
    """<= 0.5 s: shell parts settle in place from 92 % and fade in; lights simply switch on at 0.25 s."""
    tr = {}
    for name, pv in pieces.items():
        if name in lights:
            tr[name] = [K(0.0, pv, fade=1.0, ease="constant"), K(0.25, pv, ease="linear"), K(0.5, pv)]
        else:
            tr[name] = [K(0.0, pv, sc=0.92, fade=1.0, ease="quad_out"), K(0.4, pv, ease="linear"), K(0.5, pv)]
    return tr, {"start": 0.0, "settle": 0.4, "end": 0.5}


def motion_mill(pv):
    m = {"start": 0.0, "unfold": 0.15, "spin": 0.95, "settle": 2.75, "end": 3.0}
    S = -900.0      # 2.5 turns; spins clockwise (seen from the front) up to the rest pose
    tr = {"Hub": [K(0.0, pv["Hub"], rot=(0, 0, S), sc=0.01, fade=1.0, ease="back_out"),
                  K(0.4, pv["Hub"], rot=(0, 0, S), ease="linear"),
                  K(m["spin"], pv["Hub"], rot=(0, 0, S), ease="quad_inout"),
                  K(m["settle"], pv["Hub"], ease="linear"), K(m["end"], pv["Hub"])]}
    for i in range(4):
        n = "Sail%d" % (i + 1)
        t0 = m["unfold"] + 0.13 * i
        tr[n] = [K(0.0, pv[n], rot=(0, 0, S), sc=0.01, fade=1.0, ease="linear"),
                 K(t0, pv[n], rot=(0, 0, S), sc=0.01, fade=1.0, ease="back_out"),
                 K(t0 + 0.38, pv[n], rot=(0, 0, S), ease="linear"),
                 K(m["spin"], pv[n], rot=(0, 0, S), ease="quad_inout"),
                 K(m["settle"], pv[n], ease="linear"), K(m["end"], pv[n])]
    return tr, m, []


def motion_depot(pv):
    m = {"start": 0.0, "clock": 0.1, "lantern1": 1.25, "lantern2": 1.55, "lantern3": 1.85, "steam": 2.2,
         "settle": 2.95, "end": 3.2}
    tr = {}
    for n, a in (("MinuteHand", -720.0), ("HourHand", -60.0)):
        tr[n] = [K(0.0, pv[n], rot=(0, 0, a), ease="linear"), K(m["clock"], pv[n], rot=(0, 0, a), ease="quad_inout"),
                 K(1.2, pv[n], ease="linear"), K(m["end"], pv[n])]
    for i in range(3):
        n = "Lantern%d" % (i + 1)
        t0 = m["lantern%d" % (i + 1)]
        tr[n] = [K(0.0, pv[n], sc=0.01, fade=1.0, ease="linear"), K(t0, pv[n], sc=0.01, fade=1.0, ease="back_out"),
                 K(t0 + 0.28, pv[n], rot=(14, 0, 0), ease="sine_inout"),
                 K(t0 + 0.55, pv[n], rot=(-7, 0, 0), ease="sine_inout"),
                 K(t0 + 0.8, pv[n], ease="linear"), K(m["end"], pv[n])]
    n = "SteamCap"
    tr[n] = [K(0.0, pv[n], off=(0, -0.12, 0), sc=(1.05, 0.7, 1.05), ease="linear"),
             K(m["steam"], pv[n], off=(0, -0.12, 0), sc=(1.05, 0.7, 1.05), ease="quad_out"),
             K(2.38, pv[n], off=(0, 0.75, 0), rot=(0, 0, 14), sc=(0.9, 1.2, 0.9), ease="quad_in"),
             K(2.62, pv[n], sc=(1.15, 0.8, 1.15), ease="quad_out"),
             K(2.78, pv[n], off=(0, 0.12, 0), rot=(0, 0, -4), ease="quad_in"),
             K(2.92, pv[n], ease="linear"), K(m["end"], pv[n])]
    return tr, m, ["Lantern1", "Lantern2", "Lantern3"]


LODGE_H = {"Tier1": 3.7, "Tier2": 3.6, "Tier3": 3.5}


def motion_lodge(pv):
    m = {"start": 0.0, "tier1": 0.15, "tier2": 0.75, "tier3": 1.35, "star": 1.95, "settle": 2.85, "end": 3.1}
    tr = {}
    for i in range(3):
        n = "Tier%d" % (i + 1)
        t0 = m["tier%d" % (i + 1)]
        low = (0, -LODGE_H[n] * 0.85, 0)
        tr[n] = [K(0.0, pv[n], off=low, sc=(0.8, 0.5, 0.8), fade=1.0, ease="linear"),
                 K(t0, pv[n], off=low, sc=(0.8, 0.5, 0.8), fade=1.0, ease="back_out"),
                 K(t0 + 0.55, pv[n], ease="linear"), K(m["end"], pv[n])]
    n = "StarLantern"
    tr[n] = [K(0.0, pv[n], rot=(0, -360, 0), sc=0.01, fade=1.0, ease="linear"),
             K(m["star"], pv[n], rot=(0, -360, 0), sc=0.01, fade=1.0, ease="quad_out"),
             K(2.3, pv[n], rot=(0, -90, 0), sc=1.3, ease="sine_inout"),
             K(2.6, pv[n], ease="linear"), K(m["end"], pv[n])]
    return tr, m, ["StarLantern"]


def motion_observatory(pv, closed):
    m = {"start": 0.0, "open": 0.2, "rise": 1.15, "glow": 2.2, "settle": 3.0, "end": 3.3}
    tr = {}
    for i in range(4):
        n = "Petal%d" % (i + 1)
        t0 = m["open"] + 0.1 * i
        tr[n] = [K(0.0, pv[n], rot=closed[n], ease="linear"), K(t0, pv[n], rot=closed[n], ease="back_out"),
                 K(t0 + 0.85, pv[n], ease="linear"), K(m["end"], pv[n])]
    n = "Sunstone"
    tr[n] = [K(0.0, pv[n], off=(0, -2.6, 0), rot=(0, -180, 0), sc=0.4, fade=1.0, ease="linear"),
             K(m["rise"], pv[n], off=(0, -2.6, 0), rot=(0, -180, 0), sc=0.4, fade=1.0, ease="cubic_out"),
             K(1.95, pv[n], off=(0, 0.35, 0), ease="sine_inout"),
             K(m["glow"], pv[n], ease="quad_out"),
             K(2.45, pv[n], sc=1.25, ease="sine_inout"),
             K(2.75, pv[n], ease="linear"), K(m["end"], pv[n])]
    return tr, m, ["Sunstone"]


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


def author_action(ob, name, keys, markers):
    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name)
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
    assert fcs, "no fcurves for " + name
    for fc in fcs:
        assert len(fc.keyframe_points) == len(keys), (name, fc.data_path, len(fc.keyframe_points), len(keys))
        for kp, k in zip(fc.keyframe_points, keys):
            interp, easing = EASE_TO_BL[k["ease"]]
            kp.interpolation = interp
            kp.easing = easing
            if interp == "BACK":
                kp.back = 1.70158
        fc.update()
    for mname, t in markers.items():
        pm = act.pose_markers.new(mname)
        pm.frame = int(round(t * FPS))
    return act


def read_back(act):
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
            k2 = fc.keyframe_points[j]
            assert abs(k2.co[0] - frame) < 1e-4 and BL_TO_EASE[(k2.interpolation, k2.easing)] == ease, (act.name, fc.data_path)
        keys.append({
            "t": round(frame / FPS, 4),
            "pos": [round(v, 4) + 0.0 for v in bl_to_rbx_pos([fc.keyframe_points[j].co[1] for fc in loc])],
            "rotDeg": [round(v, 3) + 0.0 for v in bl_to_rbx_rot([fc.keyframe_points[j].co[1] for fc in rot])],
            "scale": [round(v, 4) + 0.0 for v in bl_to_rbx_scale([fc.keyframe_points[j].co[1] for fc in scl])],
            "fade": round(fad.keyframe_points[j].co[1], 4) + 0.0,
            "ease": ease,
        })
    worst = 0.0
    f = 0.0
    end = keys[-1]["t"] * FPS + 5
    while f <= end:
        t = f / FPS
        rb_pos = bl_to_rbx_pos([fc.evaluate(f) for fc in loc])
        rb_rot = bl_to_rbx_rot([fc.evaluate(f) for fc in rot])
        rb_scl = bl_to_rbx_scale([fc.evaluate(f) for fc in scl])
        for i in range(3):
            worst = max(worst, abs(eval_track(keys, t, "pos", i) - rb_pos[i]))
            worst = max(worst, abs(eval_track(keys, t, "rotDeg", i) - rb_rot[i]) / 100.0)
            worst = max(worst, abs(eval_track(keys, t, "scale", i) - rb_scl[i]))
        worst = max(worst, abs(eval_track(keys, t, "fade", 0) - fad.evaluate(f)))
        f += 0.5
    return keys, worst


def petal_closed_rot(axis, open_deg):
    """Relative rotation that closes a petal: -open about its hinge axis, as a single Roblox Euler channel."""
    ax = Vector(axis)
    bl = [0.0, 0.0, 0.0]
    i = max(range(3), key=lambda k: abs(ax[k]))
    assert abs(abs(ax[i]) - 1) < 1e-6, axis
    bl[i] = math.radians(-open_deg) * (1 if ax[i] > 0 else -1)
    return [round(v, 4) + 0.0 for v in bl_to_rbx_rot(bl)]


def anim_objects(info, bid):
    return {k[5:]: bpy.data.objects[v] for k, v in info[bid]["objects"].items() if k.startswith("anim_")}


def build_motion(info):
    out = {
        "version": 2, "format": "hac-signature-motion/1",
        "source": "art/blender/hac_wildwest_v1.blend (generator art/blender/hac_wildwest_v1.py), actions <id>.<variant>.<Part>",
        "schema": "hatch-motion v2 (art/export/hatch_motion_v2.json): tracks[part] = [{t, pos, rotDeg, scale, fade, ease}]",
        "fps": FPS, "units": "studs",
        "axes": "Roblox: +X right, +Y up, -Z front (building front); the client may turn the whole model, tracks are model-local",
        "space": "relative to the building model pivot (bottom centre); pos = the part pivot (= the Part's PivotOffset at rest)",
        "rotation": "rotDeg = CFrame.Angles(rad(x), rad(y), rad(z)) about the part pivot, relative to rest; each channel "
                    "interpolated separately (every authored rotation uses one channel)",
        "scale": "multiplier about the part pivot. The mesh Part sits at the model origin, so apply it as "
                 "SpecialMesh.Scale = s and SpecialMesh.Offset = pivot * (1 - s) (component-wise, part space)",
        "fade": "0 = shown, 1 = hidden (LocalTransparencyModifier); clamp to [0, 1] (back_out segments overshoot)",
        "ease": "easing of the segment that starts at this key (names as in hatch_motion_v2.json)",
        "pose": "part CFrame = model:GetPivot() * CFrame.new(pos) * CFrame.Angles(rot) * PivotOffset:Inverse()",
        "rest": "every track ends at pos = pivot, rotDeg 0, scale 1, fade 0 (= the finished building)",
        "lightsHint": "stage1_lights is static: keep it hidden until the 'settle' marker (lit panes on rising tiers "
                      "would float otherwise)",
        "buildings": {},
    }
    worst = 0.0
    for bid, sig in SIG_OF.items():
        objs = anim_objects(info, bid)
        pv = {n: [round(v, 4) for v in bl_to_rbx_pos(o.location)] for n, o in objs.items()}
        if bid == "ww_goldwind_mill":
            full, mk, lights = motion_mill(pv)
        elif bid == "ww_sunset_depot":
            full, mk, lights = motion_depot(pv)
        elif bid == "ww_starfall_lodge":
            full, mk, lights = motion_lodge(pv)
        else:
            closed = {n: petal_closed_rot(*info[bid]["petal"][n]) for n in objs if n.startswith("Petal")}
            full, mk, lights = motion_observatory(pv, closed)
        red, rmk = reduced_tracks(pv, lights)
        assert set(full) == set(objs) == set(red), (bid, set(full), set(objs))
        assert 2.0 <= mk["end"] <= 3.5 and rmk["end"] <= 0.5, (bid, mk["end"], rmk["end"])
        b = {"signature": sig, "markerNames": {"full": list(mk), "reduced": list(rmk)},
             "pieces": {n: {"pivot": pv[n], "object": objs[n].name, "emissive": n in lights} for n in sorted(objs)},
             "variants": {}}
        for variant, tracks, markers in (("full", full, mk), ("reduced", red, rmk)):
            vt = {}
            for n, keys in tracks.items():
                assert keys[-1]["t"] == markers["end"], (bid, n, keys[-1]["t"])
                act = author_action(objs[n], "%s.%s.%s" % (bid, variant, n), keys, markers)
                rk, w = read_back(act)
                worst = max(worst, w)
                last = rk[-1]
                assert all(abs(last["pos"][i] - pv[n][i]) < 1e-3 for i in range(3)), (bid, n, "end pos")
                assert all(abs(x) < 1e-3 for x in last["rotDeg"]) and all(abs(x - 1) < 1e-4 for x in last["scale"])
                assert last["fade"] == 0.0
                vt[n] = rk
            b["variants"][variant] = {"duration": markers["end"], "markers": markers, "tracks": vt}
        out["buildings"][bid] = b
    assert worst < 2e-3, "export does not match Blender evaluation (worst %f)" % worst
    print("[ww] motion export matches fcurve.evaluate (worst abs diff %.6f)" % worst)
    os.makedirs(EXPORT, exist_ok=True)
    with open(os.path.join(EXPORT, "signature_motion.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    assign_variant(info, "full")
    return out


def assign_variant(info, variant):
    for bid in SIG_OF:
        for n, ob in anim_objects(info, bid).items():
            act = bpy.data.actions.get("%s.%s.%s" % (bid, variant, n))
            if ob.animation_data is None:
                ob.animation_data_create()
            ob.animation_data.action = act
            try:
                if act is not None:
                    ob.animation_data.action_slot = act.slots[0]
            except Exception:
                pass


def rest_pose(info):
    """Unassign actions and put every anim part at its rest transform (pivot, no rotation, scale 1)."""
    for bid in SIG_OF:
        for n, ob in anim_objects(info, bid).items():
            if ob.animation_data:
                ob.animation_data.action = None
            ob.location = Vector(ob["hac_pivot_bl"])
            ob.rotation_euler = (0, 0, 0)
            ob.scale = (1, 1, 1)
            ob["fade"] = 0.0
    bpy.context.view_layer.update()


# ------------------------------------------------------------------ export (OBJ + FBX per building, build json)
def role_of(key):
    if key.startswith("anim_"):
        return "anim", key[5:]
    return key, None


def export_all(info):
    rest_pose(info)
    objdir, fbxdir = os.path.join(EXPORT, "obj"), os.path.join(EXPORT, "fbx")
    os.makedirs(objdir, exist_ok=True)
    os.makedirs(fbxdir, exist_ok=True)
    sc = bpy.data.scenes["hac_wildwest"]
    win = bpy.context.window
    if win:
        win.scene = sc
    vl = sc.view_layers[0]
    build = {
        "format": "hac-wildwest-v1-build/1", "generator": "art/blender/hac_wildwest_v1.py",
        "blender": bpy.app.version_string,
        "palette": {"file": "hac_wildwest_palette.png", "size": [TEX, TEX], "columns": COLS, "column_px": COLW,
                    "colours": [{"name": n, "hex": "#" + h, "column": PIDX[n], "emissive": e, "uv": list(uv_of(n))}
                                for n, h, e in PALETTE]},
        "buildings": {},
    }
    for bid, name, fam, rar, sig in CATALOG:
        objs = [bpy.data.objects[n] for n in info[bid]["objects"].values()]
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
        try:
            bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, bid + ".fbx"), use_selection=True,
                                     axis_forward="-Z", axis_up="Y", apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                                     bake_anim=False, mesh_smooth_type="FACE", path_mode="STRIP", object_types={"MESH"})
        except Exception as e:  # FBX is a convenience copy for a later MeshPart import
            print("[ww] FBX export failed for", bid, e)
        e = {"name": name, "family": fam, "rarity": rar, "signature": sig, "budget": BUDGET[rar], "heightMax": HMAX[rar],
             "obj": "obj/%s.obj" % bid, "fbx": "fbx/%s.fbx" % bid, "objects": {}}
        for key, oname in info[bid]["objects"].items():
            ob = bpy.data.objects[oname]
            role, part = role_of(key)
            mats = [m.name for m in ob.data.materials]
            emis = all(m in EMISSIVE for m in mats)
            assert emis == any(m in EMISSIVE for m in mats), (oname, "mixed emissive/non-emissive colours", mats)
            if emis:
                assert len(mats) == 1, (oname, "emissive object must be one colour", mats)
            e["objects"][oname] = {
                "role": role, "animPart": part, "emissive": emis, "colours": mats,
                "colour": PHEX[mats[0]] if emis else None,
                "pivot": [round(v, 4) + 0.0 for v in bl_to_rbx_pos(ob.location)] if part else [0.0, 0.0, 0.0],
            }
        build["buildings"][bid] = e
        for ob in objs:
            ob.select_set(False, view_layer=vl)
    with open(os.path.join(EXPORT, "wildwest_v1_build.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(build, fh, indent=1)
        fh.write("\n")
    assign_variant(info, "full")
    return build


# ------------------------------------------------------------------ final renders
def render_beauty(info, bid, path):
    sc = render_setup("render_beauty", (1600, 1800))
    M = Matrix.Rotation(math.radians(32), 4, "Z")
    for role, oname in info[bid]["objects"].items():
        dup_into(sc, bpy.data.objects[oname], M)
    st = stats_one(info, bid)
    h = st["max"][2]
    cam = add_camera(sc, (0, 0, h * 0.47), 26.0, max(h * 1.12, 12.0))
    do_render(sc, path)
    return path


def stats_one(info, bid):
    bpy.context.view_layer.update()
    lo, hi = [1e9] * 3, [-1e9] * 3
    for oname in info[bid]["objects"].values():
        l, h = mesh_world_bbox(bpy.data.objects[oname])
        lo = [min(a, b) for a, b in zip(lo, l)]
        hi = [max(a, b) for a, b in zip(hi, h)]
    return {"min": lo, "max": hi}


SHEET_TIMES = {
    "ww_goldwind_mill": [0.0, 0.3, 0.6, 1.4, 2.1, 2.75],
    "ww_sunset_depot": [0.0, 0.7, 1.45, 1.9, 2.4, 2.95],
    "ww_starfall_lodge": [0.0, 0.45, 1.0, 1.6, 2.2, 2.85],
    "ww_sunstone_observatory": [0.0, 0.6, 1.2, 1.6, 2.45, 3.0],
}


def render_sheet(info, bid, path):
    import numpy as np
    rest_pose(info)
    assign_variant(info, "full")
    sc = render_setup("render_sheet", (760, 1000))
    sc.render.fps = FPS
    keep = ("Base", "stage1_lights")
    linked = []
    for key, oname in info[bid]["objects"].items():
        if key.startswith("anim_") or key in keep:
            ob = bpy.data.objects[oname]
            sc.collection.objects.link(ob)
            linked.append((key, ob))
    rest_h = stats_one(info, bid)["max"][2]
    add_camera(sc, (0, 0, rest_h * 0.44), 24.0, max(rest_h * 1.2, 11.0), azim=-32.0)
    mk = json.load(open(os.path.join(EXPORT, "signature_motion.json"), encoding="utf-8"))["buildings"][bid]["variants"]["full"]["markers"]
    lbl = add_label(sc, "t", (2.2, 4.0, 1.2), 24.0, max(rest_h * 0.055, 0.6), rot_z=180 - 32)
    frames = []
    for i, t in enumerate(SHEET_TIMES[bid]):
        f = int(round(t * FPS))
        sc.frame_set(f)
        name = [m for m, v in mk.items() if abs(v - t) < 1e-6]
        lbl.data.body = "%.2f s%s" % (t, (" " + name[0]) if name else "")
        for key, ob in linked:
            if key == "stage1_lights":
                ob.hide_render = t < mk["settle"] - 1e-6
            elif key.startswith("anim_"):
                fade = ob.get("fade", 0.0)
                ob.hide_render = fade > 0.5
        p = os.path.join(EVID, "_tmp_sheet_%d.png" % i)
        do_render(sc, p)
        frames.append(p)
    for key, ob in linked:
        ob.hide_render = False
        sc.collection.objects.unlink(ob)
    arrs = []
    for p in frames:
        img = bpy.data.images.load(p, check_existing=False)
        w, h = img.size
        a = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(a)
        arrs.append(a.reshape(h, w, 4))
        bpy.data.images.remove(img)
        os.remove(p)
    full = np.concatenate(arrs, axis=1)
    out = bpy.data.images.new("hac_sheet_tmp", full.shape[1], full.shape[0], alpha=False)
    out.pixels.foreach_set(full.ravel())
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    rest_pose(info)
    assign_variant(info, "full")
    sc.frame_set(0)
    return path


def render_all(info):
    rest_pose(info)
    paths = [render_lineup(info, os.path.join(EVID, "wildwest_lineup_final.png"))]
    for bid, name, fam, rar, sig in CATALOG:
        if rar in ("Mythic", "Celestial"):
            paths.append(render_beauty(info, bid, os.path.join(EVID, "wildwest_beauty_%s.png" % bid)))
    for bid, sig in SIG_OF.items():
        paths.append(render_sheet(info, bid, os.path.join(EVID, "wildwest_signature_%s.png" % sig)))
    assign_variant(info, "full")
    return paths


# ------------------------------------------------------------------ main
def save():
    try:
        bpy.context.preferences.filepaths.save_version = 0
    except Exception:
        pass
    win = bpy.context.window
    if win:
        win.scene = bpy.data.scenes["hac_wildwest"]
    for s in list(bpy.data.scenes):
        if s.name.startswith("render_"):
            for ob in list(s.collection.all_objects):
                if ob.name.startswith(s.name + "__"):
                    bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.scenes.remove(s)
    purge_orphans()
    sc = bpy.data.scenes["hac_wildwest"]
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 0, 340
    sc.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


def main():
    result = {}
    sc, info = build()
    for bid in info:
        for key, oname in info[bid]["objects"].items():
            ob = bpy.data.objects[oname]
            ob["hac_pivot_bl"] = list(ob.location)
    st = stats(info)
    probs = check_stats(st)
    for bid, s in st.items():
        print("[ww] %-26s tris %5d / %5d  parts %2d  size %s  max z %.2f" % (bid, s["tris"], s["budget"], s["parts"],
                                                                          s["size"], s["max"][2]))
        for k, v in s["objects"].items():
            print("        %-44s %5d" % (k, v))
    print("[ww] problems:", probs or "none")
    assert not probs, probs
    with open(os.path.join(EXPORT, "wildwest_v1_build_stats.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"stats": st, "problems": probs}, fh, indent=1)
    bpy.data.scenes["hac_wildwest"]["hac_info"] = json.dumps(info)
    if MODE == "lineup":
        p = os.path.join(EVID, "wildwest_lineup%s.png" % (("_" + TAG) if TAG else ""))
        render_lineup(info, p)
        print("[ww] lineup", p)
    if MODE in ("motion", "export", "render", "all"):
        build_motion(info)
    if MODE in ("export", "all"):
        export_all(info)
    if MODE in ("render", "all"):
        for p in render_all(info):
            print("[ww] render", p)
    if MODE == "sheet":
        build_motion(info)
        for bid, sig in SIG_OF.items():
            if not TAG or TAG in bid:
                print("[ww] sheet", render_sheet(info, bid, os.path.join(EVID, "wildwest_signature_%s.png" % sig)))
    save()
    return result


if __name__ == "__main__":
    RESULT = main()
