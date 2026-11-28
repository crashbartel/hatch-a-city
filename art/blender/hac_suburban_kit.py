"""Hatch a City - Classic Suburban SHARED kit + palette (owner: worker 5). Contract: docs/SUBURBAN_PASS.md section 2.

Imported read-only by the three Suburban generators:
  art/blender/hac_suburban_common_v1.py  (worker 5, Commons)    -> art/export/suburban_v1/common/
  art/blender/hac_suburban_rare_v1.py    (worker 6, Rares)      -> art/export/suburban_v1/rare/
  art/blender/hac_suburban_high_v1.py    (worker 7, Leg+Mythic) -> art/export/suburban_v1/high/

Usage inside a background Blender script:
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import hac_suburban_kit as K
    K.FOOT = 7.4                     # optional: the ONE number for a rescale (see "Scale" below)

Importing has NO side effects (no scene changes, no files written). The palette / UV / converter / manifest helpers also
work in plain Python 3 (no bpy); the geometry, material and render helpers need Blender (5.2, --background works).

Conventions (same as the themes pass, docs/THEMES_PASS.md section 3):
  * 1 unit = 1 stud; origin = bottom centre of the footprint; FRONT (door side) faces Blender +Y (Roblox -Z after export).
  * Every face carries ONE palette colour (stored as the palette index in face.material_index while building);
    Builder.finish() turns that into material slots + UVs at the colour's column centre of the palette texture.
  * Objects per building: <id>_Base, <id>_stage1_lights (lit panes + lanterns, emissive, ONE colour), optional
    <id>_stage2_extras (yard dressing), <id>_stage3_resident, and for signature buildings <id>_anim_<Part>.
  * Scale: you author in DESIGN studs for a 7.4-stud footprint (FOOT_REF). Builder.finish() multiplies everything by
    scale() = FOOT / FOOT_REF, so changing FOOT rescales every building (heights and limits scale with it).

API index (details in docs/ART_SUBURBAN_COMMON.md):
  palette .......... PALETTE, PIDX, EMISSIVE, COLS, TEX, uv_of(name), hex_rgb(h), write_palette(path), palette_rows()
  envelope ......... FOOT, FOOT_REF, scale(), HEIGHT_LIMIT, BUDGET, MAX_PARTS, height_limit(rarity)
  geometry core .... Builder(name, pivot): box, bounds, prism, prism_x, cbox, cyl, cone, ico, sphere, tris, finish
                     Parts(bid): std() -> (base, lights, extras, resident), add(role, pivot, anim, star)
                     trs, rot_xyz, facade(side, dist, C), oct_pts, ngon_pts
  walls ............ walls, plinth, belt, corner_boards, lap_siding, shingle_band
  roofs ............ gable_roof (axis "x" or "y"), hip_roof, shed_roof, cross_gable, gable_dormer, shed_dormer,
                     rafter_tails, knee_brace, chimney
  porch ............ craftsman_porch, porch_steps, tapered_column, pier
  openings ......... window, window_group, bay_window, door, shutters, garage_door, round_window
  round ............ round_wall, cone_roof, turret
  lights ........... wall_lantern, post_lantern, hanging_lantern
  yard ............. lot, path_strip, stepping_stones, hedge, shrub, flower_bed, small_tree, maple_tree, mailbox,
                     picket_fence
  people ........... resident
  materials ........ make_materials(img), get_palette_image(path)
  build/stats ...... build_buildings(scene_name, specs, build_fns), building_stats(info, specs, tag)
  export ........... export_set(scene, specs, info, export_dir, build_json, generator)
  convert/check .... convert_set(export_dir, build_json, manifest_name, theme_note)  (plain Python OK)
                     check_manifest(export_dir, manifest_name)                     (plain Python OK)
  render ........... new_render_scene, tile, place_copy, label, ortho_camera, persp_camera, do_render,
                     greyscale_copy, render_lineup(entries, path, include=None, ...), render_closeups(...)

Kit change log: see docs/ART_SUBURBAN_COMMON.md section "Kit change log" (additive changes only after first publish).
"""
import os, sys, json, math, struct, zlib

KIT_VERSION = "1.2"
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
EXPORT_ROOT = os.path.join(PROJ, "art", "export", "suburban_v1")
PALETTE_FILE = "hac_suburban_palette.png"
PALETTE_PATH = os.path.join(EXPORT_ROOT, PALETTE_FILE)
MESH_PREFIX = "rbxasset://HAC/suburban_v1/"
EVID = os.path.join(PROJ, "evidence", "2026-11-12", "suburban")

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:  # plain Python: palette / converter / checks only
    IN_BLENDER = False

# ====================================================================== envelope (docs/SUBURBAN_PASS.md section 2)
FOOT_REF = 7.4          # design footprint the builders are authored at
FOOT = 7.4              # THE rescale number: footprint edge in studs (heights scale with it)
HEIGHT_LIMIT = {"Common": 8.0, "Rare": 11.0, "Legendary": 15.0, "Mythic": 19.0}   # at FOOT_REF
BUDGET = {"Common": 1300, "Rare": 1600, "Legendary": 2400, "Mythic": 3200}
MAX_PARTS = 10
LOT = 7.2               # default lawn plate edge (design studs), leaves 0.1 margin each side
OPEN_BACKS = False      # kit 1.1, opt-in: facade-mounted boxes of windows/doors/shutters/garage doors drop their
                        # hidden back face (10 instead of 12 tris); their normals are kept from creation (never
                        # recalculated), so winding stays outward. Set K.OPEN_BACKS = True before building.


def scale():
    return FOOT / FOOT_REF


def height_limit(rarity):
    return HEIGHT_LIMIT[rarity] * scale()


# ====================================================================== palette (sRGB hex); one texture column each
# APPEND-ONLY: never reorder or remove (columns are baked into UVs of every exported mesh).
PALETTE = [
    # name               hex       emissive  use
    ("roof_slate",       "5D7391", False),   # slate-blue roofs
    ("roof_slate_dark",  "455672", False),   # slate roof shade / ridge caps
    ("roof_charcoal",    "51555F", False),   # charcoal roofs
    ("roof_charcoal_dark", "3A3D45", False),
    ("siding_cream",     "F3E4C4", False),   # siding colours
    ("siding_sage",      "AFC49E", False),
    ("siding_blue",      "97B1CC", False),
    ("siding_grey",      "C2B6A6", False),   # warm grey
    ("shingle_honey",    "D2A877", False),   # cedar shingle accents (gables, bands)
    ("trim_white",       "FBF8F0", False),   # trim, fascia, columns, frames
    ("stone_light",      "CFC5B4", False),   # fieldstone light
    ("stone_dark",       "978B7C", False),   # fieldstone dark / pier caps
    ("brick",            "B9654B", False),
    ("porch_wood",       "BE8758", False),   # deck, beams
    ("wood_dark",        "7A5238", False),   # rafter tails, braces, trunks
    ("door_red",         "C9483E", False),
    ("door_teal",        "3F8F8B", False),
    ("door_navy",        "3A5684", False),
    ("shutter_green",    "50805C", False),
    ("shutter_navy",     "3E5276", False),
    ("glass_dark",       "3E5876", False),   # unlit window glass
    ("glass_light",      "A9D3E7", False),   # sunroom / greenhouse glass (not lit)
    ("lawn",             "8DC765", False),
    ("hedge",            "56A24A", False),
    ("leaf_dark",        "3D7D39", False),   # hedge / canopy undersides
    ("maple",            "E9783D", False),   # maple canopy
    ("maple_dark",       "C35B2F", False),
    ("flower_pink",      "F592B3", False),
    ("flower_yellow",    "FFD65F", False),
    ("flower_lilac",     "B89DEA", False),
    ("path_stone",       "D8CDBA", False),   # paths, steps, stepping stones
    ("concrete",         "C9C3B8", False),   # driveway, carport slab
    ("metal",            "4C505B", False),   # lantern frames, mailbox, gutters
    ("skin",             "FFC9A0", False),   # resident
    ("hair",             "6E4428", False),
    ("shirt",            "5C90D8", False),
    ("eye",              "2A2230", False),
    ("lit",              "FFC85E", True),    # lit windows + lanterns (stage1_lights, Neon in Studio)
    ("lit_warm",         "FFAA4A", True),    # deeper amber glow (e.g. a cupola lantern anim part)
]
COLS = 64               # 64 columns x 8 px on a 512 x 512 texture; 25 spare columns for APPENDED colours
TEX = 512
COLW = TEX // COLS
PIDX = {n: i for i, (n, _, _) in enumerate(PALETTE)}
EMISSIVE = {n for n, _, e in PALETTE if e}
assert len(PALETTE) <= COLS and len(PIDX) == len(PALETTE)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def uv_of(name):
    """UV (u, v) at the centre of the colour's column (Blender convention, v up)."""
    return ((PIDX[name] + 0.5) / COLS, 0.5)


def palette_rows():
    return [{"name": n, "hex": "#" + h, "column": PIDX[n], "emissive": e, "uv": list(uv_of(n))} for n, h, e in PALETTE]


def _write_png(path, w, h, pix):
    raw = bytearray()
    row = None
    for y in range(h):
        if row is None:  # every row is identical (columns only)
            row = bytearray()
            for x in range(w):
                row.extend(pix(x, y))
        raw.append(0)
        raw.extend(row)

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def write_palette(path=PALETTE_PATH):
    """512 x 512 PNG, column i (8 px wide) = PALETTE[i]; unused columns mid grey."""
    def pix(x, y):
        c = x // COLW
        return hex_rgb(PALETTE[c][1]) if c < len(PALETTE) else (128, 128, 128)
    _write_png(path, TEX, TEX, pix)
    return path


# ====================================================================== axes (Blender -> Roblox)
def bl_to_rbx_pos(b):
    return [b[0], b[2], -b[1]]


# ====================================================================== Blender side
if IN_BLENDER:

    def trs(loc=(0, 0, 0), R=None, scale_=(1, 1, 1)):
        R = R if R is not None else Matrix.Identity(3)
        if not isinstance(R, Matrix):
            R = Matrix(R)
        if len(R) == 3:
            R = R.to_4x4()
        return Matrix.Translation(Vector(loc)) @ R @ Matrix.Diagonal((*scale_, 1.0))

    def rot_xyz(x=0, y=0, z=0):
        return (Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(y), 3, "Y")
                @ Matrix.Rotation(math.radians(x), 3, "X"))

    def oct_pts(cx, cy, w, d, c):
        x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2
        if c <= 0:
            return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c),
                (x0, y0 + c)]

    def ngon_pts(cx, cy, r, n, rot=0.0):
        return [(cx + r * math.cos(math.radians(rot) + 2 * math.pi * i / n),
                 cy + r * math.sin(math.radians(rot) + 2 * math.pi * i / n)) for i in range(n)]

    SIDES = {"front": ((1, 0, 0), (0, 1, 0)), "back": ((-1, 0, 0), (0, -1, 0)),
             "right": ((0, -1, 0), (1, 0, 0)), "left": ((0, 1, 0), (-1, 0, 0))}

    def facade(side, dist, C=(0, 0)):
        """Facade frame. R maps local (u, w, v) = (along the wall, outward, up) to world; at(u, w, v) = world point.
        side: front (+Y), back (-Y), right (+X), left (-X); dist = distance of the wall plane from C (x, y);
        u runs left->right as seen from outside that wall."""
        U, W = (Vector(t) for t in SIDES[side])
        Z = Vector((0, 0, 1))
        R = Matrix((U, W, Z)).transposed()
        C3 = Vector((C[0], C[1], 0))

        def at(u, w, v):
            return C3 + W * (dist + w) + U * u + Z * v
        return R, at

    # ------------------------------------------------------------------ builder: bmesh shells, one colour per face
    class Builder:
        """Accumulates closed low-poly shells in one bmesh. Every face gets one palette colour (material_index =
        palette index until finish()). Positions are DESIGN studs; finish() applies scale()."""

        def __init__(self, name, pivot=(0, 0, 0)):
            self.name = name
            self.bm = bmesh.new()
            self.pivot = Vector(pivot)
            self.keep = self.bm.faces.layers.int.new("hac_keep_normals")

        def _paint(self, verts, mat):
            idx = PIDX[mat]
            for f in {f for v in verts for f in v.link_faces}:
                f.material_index = idx
                f.smooth = False
            return verts

        def _face(self, vs, mat):
            f = self.bm.faces.new(vs)
            f.material_index = PIDX[mat]
            f.smooth = False
            return f

        def box(self, c, size, mat, R=None):
            v = bmesh.ops.create_cube(self.bm, size=1.0, matrix=trs(c, R, size))["verts"]
            return self._paint(v, mat)

        def fbox(self, c, size, mat, R=None):
            """facade box: like box(), but with OPEN_BACKS the face pointing along R's local -Y (into the wall)
            is removed; the remaining faces keep their (outward) creation normals"""
            if not OPEN_BACKS:
                return self.box(c, size, mat, R)
            res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=trs(c, R, size))
            v = res["verts"]
            faces = list({f for vv in v for f in vv.link_faces})
            back = (R if R is not None else Matrix.Identity(3)) @ Vector((0, -1, 0))
            for f in faces:
                f.normal_update()
            worst = max(faces, key=lambda f: f.normal.dot(back))
            bmesh.ops.delete(self.bm, geom=[worst], context="FACES_ONLY")
            v = [vv for vv in v if vv.is_valid]
            for f in {f for vv in v for f in vv.link_faces}:
                f[self.keep] = 1
            return self._paint(v, mat)

        def bounds(self, x0, x1, y0, y1, z0, z1, mat):
            return self.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), mat)

        def ring_solid(self, A, B, mat, side_mats=None, cap_a=None, cap_b=None):
            """closed solid between two vertex rings A, B (lists of world Vectors, same length)"""
            bm = self.bm
            a = [bm.verts.new(p) for p in A]
            b = [bm.verts.new(p) for p in B]
            n = len(A)
            self._face(list(reversed(a)), cap_a or mat)
            self._face(b, cap_b or mat)
            for i in range(n):
                j = (i + 1) % n
                self._face((a[i], a[j], b[j], b[i]), side_mats[i] if side_mats else mat)
            return a + b

        def prism(self, pts, z0, z1, mat, M=None, side_mats=None, top=None, bottom=None):
            """closed polygon in XY extruded from z0 to z1, then transformed by M"""
            M = M or Matrix.Identity(4)
            return self.ring_solid([M @ Vector((x, y, z0)) for x, y in pts], [M @ Vector((x, y, z1)) for x, y in pts],
                                   mat, side_mats, bottom, top)

        def prism_x(self, prof, x0, x1, mat, M=None, edge_mats=None, cap=None):
            """closed (y, z) profile extruded along X from x0 to x1, then M. edge_mats[i] colours the side face
            between profile points i and i+1; cap colours both end caps."""
            M = M or Matrix.Identity(4)
            return self.ring_solid([M @ Vector((x0, y, z)) for y, z in prof], [M @ Vector((x1, y, z)) for y, z in prof],
                                   mat, edge_mats, cap, cap)

        def prism_y(self, prof, y0, y1, mat, M=None, edge_mats=None, cap=None):
            """kit 1.2 (worker 6 request): closed (x, z) profile extruded along Y from y0 to y1, then M"""
            M = M or Matrix.Identity(4)
            return self.ring_solid([M @ Vector((x, y0, z)) for x, z in prof], [M @ Vector((x, y1, z)) for x, z in prof],
                                   mat, edge_mats, cap, cap)

        def cbox(self, cx, cy, w, d, z0, z1, mat, c=0.15, top=None):
            return self.prism(oct_pts(cx, cy, w, d, c), z0, z1, mat, top=top)

        def cyl(self, base, r, h, mat, sides=8, r2=None, R=None, scale_=(1, 1, 1), rot=0.0, top=None):
            """frustum/cylinder standing on base (radius r bottom, r2 top); R rotates about base"""
            Rm = (R if R is not None else Matrix.Identity(3)).to_4x4()
            M = Matrix.Translation(Vector(base)) @ Rm @ Matrix.Diagonal((*scale_, 1))
            r2 = r if r2 is None else r2
            A = [M @ Vector((x, y, 0)) for x, y in ngon_pts(0, 0, r, sides, rot)]
            B = [M @ Vector((x, y, h)) for x, y in ngon_pts(0, 0, r2, sides, rot)]
            return self.ring_solid(A, B, mat, cap_b=top)

        def cone(self, base, r, h, mat, sides=8, R=None, rot=0.0, under=None):
            """true cone (apex vertex, no degenerate cap)"""
            Rm = (R if R is not None else Matrix.Identity(3)).to_4x4()
            M = Matrix.Translation(Vector(base)) @ Rm
            bm = self.bm
            ring = [bm.verts.new(M @ Vector((x, y, 0))) for x, y in ngon_pts(0, 0, r, sides, rot)]
            apex = bm.verts.new(M @ Vector((0, 0, h)))
            self._face(list(reversed(ring)), under or mat)
            for i in range(sides):
                self._face((ring[i], ring[(i + 1) % sides], apex), mat)
            return ring + [apex]

        def ico(self, c, r, mat, sub=2, scale_=(1, 1, 1), R=None, under=None, cut=-0.3):
            """faceted blob; sub=1 is 20 tris, sub=2 is 80; faces pointing down (normal.z < cut) get `under`"""
            v = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=r, matrix=trs(c, R, scale_))["verts"]
            self._paint(v, mat)
            if under:
                ui = PIDX[under]
                for f in {f for vv in v for f in vv.link_faces}:
                    f.normal_update()
                    if f.normal.z < cut:
                        f.material_index = ui
            return v

        def sphere(self, c, r, mat, u=7, vseg=4, scale_=(1, 1, 1), R=None, under=None, cut=-0.3):
            v = bmesh.ops.create_uvsphere(self.bm, u_segments=u, v_segments=vseg, radius=r, matrix=trs(c, R, scale_))["verts"]
            self._paint(v, mat)
            if under:
                ui = PIDX[under]
                for f in {f for vv in v for f in vv.link_faces}:
                    f.normal_update()
                    if f.normal.z < cut:
                        f.material_index = ui
            return v

        def tris(self):
            return sum(len(f.verts) - 2 for f in self.bm.faces)

        def finish(self, coll, mats):
            """bmesh -> mesh object (scaled by scale(), origin at pivot), palette materials + UVs, flat shading"""
            bm = self.bm
            s = scale()
            bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if not f[self.keep]])
            if abs(s - 1.0) > 1e-9:
                bmesh.ops.scale(bm, vec=(s, s, s), verts=bm.verts)
            piv = self.pivot * s
            bmesh.ops.translate(bm, vec=-piv, verts=bm.verts)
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
            ob.location = piv
            ob.rotation_mode = "YZX"
            coll.objects.link(ob)
            return ob

    class Parts:
        """the objects of one building; std() returns the four standard builders"""
        ROLES = ("Base", "stage1_lights", "stage2_extras", "stage3_resident")

        def __init__(self, bid):
            self.bid = bid
            self.parts = []   # (Builder, meta)

        def add(self, role, pivot=(0, 0, 0), anim=None, star=None):
            name = "%s_%s" % (self.bid, role if anim is None else "anim_" + anim)
            group = role if role in self.ROLES else "Anim"
            b = Builder(name, pivot)
            self.parts.append((b, {"role": role if anim is None else "anim", "group": group, "animPart": anim,
                                   "pivot_bl": list(pivot), "starStage": star}))
            return b

        def std(self):
            return tuple(self.add(r) for r in self.ROLES)

    FRONT = Matrix.Identity(3)

    # ================================================================== walls
    def walls(b, x0, x1, y0, y1, z0, z1, mat="siding_cream", chamfer=0.0):
        """the main wall volume (a closed box, or chamfered prism)"""
        if chamfer > 0:
            return b.cbox((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, z0, z1, mat, chamfer)
        return b.bounds(x0, x1, y0, y1, z0, z1, mat)

    def plinth(b, x0, x1, y0, y1, z0, z1, mat="stone_light", out=0.07, cap=None):
        """foundation band slightly proud of the walls (+ optional thin cap course)"""
        b.bounds(x0 - out, x1 + out, y0 - out, y1 + out, z0, z1, mat)
        if cap:
            b.bounds(x0 - out - 0.03, x1 + out + 0.03, y0 - out - 0.03, y1 + out + 0.03, z1 - 0.08, z1 + 0.02, cap)

    def belt(b, x0, x1, y0, y1, z, h=0.14, out=0.06, mat="trim_white"):
        """horizontal trim band around a wall box (frieze / water table / floor line)"""
        b.bounds(x0 - out, x1 + out, y0 - out, y1 + out, z - h / 2, z + h / 2, mat)

    def corner_boards(b, x0, x1, y0, y1, z0, z1, mat="trim_white", t=0.16, out=0.04, which=(0, 1, 2, 3)):
        """vertical trim boards at the wall corners (crisp edges); which: 0=(x0,y0) 1=(x1,y0) 2=(x1,y1) 3=(x0,y1)"""
        cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for i in which:
            x, y = cs[i]
            b.box((x, y, (z0 + z1) / 2), (t + 2 * out, t + 2 * out, z1 - z0), mat)

    def lap_siding(b, side, dist, u0, u1, v0, v1, C=(0, 0), step=0.45, mat="siding_cream", depth=0.07):
        """clapboard shadow lines: thin wedge strips (8 tris each) across a facade from v0 to v1"""
        R, at = facade(side, dist, C)
        n = int((v1 - v0) / step)
        M = R.to_4x4()
        for i in range(1, n + 1):
            v = v0 + i * step
            p = at(0, 0, v)
            Mi = Matrix.Translation(p) @ M
            # wedge in local (u along, w out, v up): profile in (w, v)
            prof = [(0.0, -0.02), (depth, -0.06), (depth, 0.0), (0.0, 0.03)]
            a = [Mi @ Vector((u0, w, vv)) for w, vv in prof]
            bb = [Mi @ Vector((u1, w, vv)) for w, vv in prof]
            b.ring_solid(a, bb, mat)

    def shingle_band(b, side, dist, u0, u1, v0, v1, C=(0, 0), mat="shingle_honey", teeth=6, tooth=0.16, out=0.05):
        """shingle panel with a saw-tooth lower edge (one solid; reads as cedar shingles)"""
        R, at = facade(side, dist, C)
        w = (u1 - u0) / teeth
        pts = [(u0, v1)]
        pts.append((u0, v0))
        for i in range(teeth):
            pts.append((u0 + w * (i + 0.5), v0 - tooth))
            pts.append((u0 + w * (i + 1), v0))
        pts.append((u1, v1))
        pts = list(reversed(pts))
        A = [at(u, -0.01, v) for u, v in pts]
        B = [at(u, out, v) for u, v in pts]
        # concave outline: triangulate the caps by fan from a point is unsafe -> use bmesh then triangulate caps
        vs = b.ring_solid(A, B, mat)
        caps = [f for f in {f for v in vs for f in v.link_faces} if len(f.verts) > 4]
        if caps:
            bmesh.ops.triangulate(b.bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")
        return vs

    # ================================================================== roofs
    def gable_roof(b, cx, cy, w, d, z, rise, axis="x", over=0.35, ext=0.3, t=0.22, roof="roof_slate", fill=None,
                   trim="trim_white", soffit="trim_white", fill_mat=None):
        """Pitched roof. axis "x": ridge along X (eaves front/back, gables at the sides); axis "y": ridge along Y
        (the GABLE faces the front). w = wall length along the ridge, d = wall width across it, z = wall top.
        The rake edges (end caps) and eave fascias are `trim` (white rake trim for free); the underside is `soffit`.
        fill: colour of the triangular gable infill (None = no infill, e.g. when a wall below already covers it).
        Returns the ridge height."""
        half = d / 2
        slope = rise / half
        D = half + over
        zr = z + rise
        ze = zr - D * slope
        prof = [(-D, ze), (0, zr), (D, ze), (D, ze - t), (0, zr - t * 1.25), (-D, ze - t)]
        if axis == "x":
            M = Matrix.Translation((cx, cy, 0))
            x0, x1 = -w / 2 - ext, w / 2 + ext
        else:
            M = Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z")
            x0, x1 = -w / 2 - ext, w / 2 + ext
        b.prism_x(prof, x0, x1, roof, M, edge_mats=[roof, roof, trim, soffit, soffit, trim], cap=trim)
        fill = fill or fill_mat
        if fill:
            b.prism_x([(-half, z - 0.02), (half, z - 0.02), (0, zr - 0.12)], -w / 2, w / 2, fill, M)
        return zr

    def roof_z(ridge, half, z, rise, p):
        """top-surface height of a gable_roof (ridge line at coordinate `ridge`, wall half-width `half`, wall top z)
        at coordinate p across the ridge (use it to seat dormers and chimneys)"""
        return z + rise - abs(p - ridge) * rise / half

    def hip_roof(b, cx, cy, w, d, z, rise, over=0.35, t=0.22, roof="roof_slate", trim="trim_white",
                 soffit="trim_white"):
        """Hip roof over a w (X) x d (Y) wall box whose top is z; ridge along the longer axis (pyramid if square).
        Returns the ridge height."""
        W2, D2 = w / 2 + over, d / 2 + over
        run = min(w, d) / 2
        slope = rise / run
        ze = z - over * slope
        zr = z + rise
        bm = b.bm
        top = [bm.verts.new((cx + sx * W2, cy + sy * D2, ze)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        bot = [bm.verts.new((cx + sx * W2, cy + sy * D2, ze - t)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        b._face(list(reversed(bot)), soffit)
        for i in range(4):
            j = (i + 1) % 4
            b._face((bot[i], bot[j], top[j], top[i]), trim)
        if abs(w - d) < 1e-6:
            ap = bm.verts.new((cx, cy, zr))
            for i in range(4):
                b._face((top[i], top[(i + 1) % 4], ap), roof)
        elif w > d:
            L = W2 - D2
            r0 = bm.verts.new((cx - L, cy, zr))
            r1 = bm.verts.new((cx + L, cy, zr))
            b._face((top[0], top[1], r1, r0), roof)      # back slope
            b._face((top[1], top[2], r1), roof)          # right hip
            b._face((top[2], top[3], r0, r1), roof)      # front slope
            b._face((top[3], top[0], r0), roof)          # left hip
        else:
            L = D2 - W2
            r0 = bm.verts.new((cx, cy - L, zr))
            r1 = bm.verts.new((cx, cy + L, zr))
            b._face((top[0], top[1], r0), roof)
            b._face((top[1], top[2], r1, r0), roof)
            b._face((top[2], top[3], r1), roof)
            b._face((top[3], top[0], r0, r1), roof)
        return zr

    def shed_roof(b, x0, x1, y0, y1, z_low, z_high, low="front", t=0.18, roof="roof_slate", trim="trim_white",
                  soffit="trim_white"):
        """single-slope slab covering x0..x1 / y0..y1 (overhang included by the caller); `low` = side of the low
        edge: front (+Y), back (-Y), right (+X), left (-X)"""
        def zt(x, y):
            if low == "front":
                f = (y1 - y) / (y1 - y0)
            elif low == "back":
                f = (y - y0) / (y1 - y0)
            elif low == "right":
                f = (x1 - x) / (x1 - x0)
            else:
                f = (x - x0) / (x1 - x0)
            return z_low + (z_high - z_low) * f
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        A = [Vector((x, y, zt(x, y) - t)) for x, y in pts]
        B = [Vector((x, y, zt(x, y))) for x, y in pts]
        return b.ring_solid(A, B, trim, cap_a=soffit, cap_b=roof)

    def cross_gable(b, main, wing, roof="roof_slate", fill="siding_cream", wing_fill=None, trim="trim_white"):
        """main = (cx, cy, w, d, z, rise) ridge along X; wing = (cx, cy, w, d, z, rise) ridge along Y (front gable).
        Returns (main ridge z, wing ridge z)."""
        zm = gable_roof(b, *main[:4], main[4], main[5], axis="x", roof=roof, fill=fill, trim=trim)
        zw = gable_roof(b, *wing[:4], wing[4], wing[5], axis="y", roof=roof, fill=wing_fill or fill, trim=trim)
        return zm, zw

    def gable_dormer(b, lit, x, y_face, z0, w=1.3, h=1.1, depth=1.6, rise=0.75, wall="siding_cream",
                     roof="roof_slate", trim="trim_white", win=(0.62, 0.62), fill=None, corners=True, muntins=1):
        """small gabled dormer whose front wall is at y_face (facing +Y); walls from z0 (bury z0 in the main roof)
        to z0 + h; a window on its face"""
        b.bounds(x - w / 2, x + w / 2, y_face - depth, y_face, z0, z0 + h, wall)
        gable_roof(b, x, y_face - depth / 2, depth, w, z0 + h, rise, axis="y", over=0.14, ext=0.12, t=0.14,
                   roof=roof, fill=fill or wall, trim=trim)
        if corners:
            corner_boards(b, x - w / 2, x + w / 2, y_face - depth, y_face, z0, z0 + h, trim, t=0.1, out=0.02,
                          which=(2, 3))
        if win:
            window(b, lit, "front", y_face, 0.0, z0 + h * 0.52, win[0], win[1], C=(x, 0), style="dh",
                   muntins=muntins, sill=False, head=False)

    def shed_dormer(b, lit, x0, x1, y_face, z0, h, depth, slope_drop=0.35, wall="siding_cream", roof="roof_slate",
                    trim="trim_white", windows=None):
        """long shed dormer: walls x0..x1, front at y_face, z0..z0+h; shed roof rising back into the main roof.
        windows: list of (u_centre, w, h) on its face (u relative to the dormer centre)"""
        b.bounds(x0, x1, y_face - depth, y_face, z0, z0 + h, wall)
        shed_roof(b, x0 - 0.15, x1 + 0.15, y_face - depth - 0.05, y_face + 0.25, z0 + h - 0.02,
                  z0 + h + slope_drop, low="front", t=0.14, roof=roof, trim=trim)
        corner_boards(b, x0, x1, y_face - depth, y_face, z0, z0 + h, trim, t=0.1, out=0.02, which=(2, 3))
        for (u, ww, hh) in (windows or []):
            window(b, lit, "front", y_face, u, z0 + h * 0.5, ww, hh, C=((x0 + x1) / 2, 0), style="dh", muntins=1,
                   sill=False, head=False)

    def rafter_tails(b, x0, x1, y, z, n=6, length=0.3, size=0.1, mat="wood_dark", axis="x", dirn=1):
        """exposed rafter tails poking out under an eave: n small blocks spread x0..x1 at the eave line y, height z
        (axis "y": spread along Y at x = `y`, poking along X)"""
        for i in range(n):
            p = x0 + (x1 - x0) * (i + 0.5) / n
            if axis == "x":
                b.box((p, y + dirn * length / 2, z), (size, length, size * 1.3), mat)
            else:
                b.box((y + dirn * length / 2, p, z), (length, size, size * 1.3), mat)

    def knee_brace(b, side, dist, u, v, size=0.55, C=(0, 0), mat="wood_dark", t=0.1, strut_only=False):
        """triangular Craftsman knee brace under a gable eave: a diagonal strut from the wall out to the eave
        (+ the horizontal arm unless strut_only)"""
        R, at = facade(side, dist, C)
        L = size * 1.414
        b.box(at(u, size / 2, v - size / 2), (t, L, t * 1.2), mat, R @ Matrix.Rotation(math.radians(-45), 3, "X"))
        if not strut_only:
            b.box(at(u, size / 2, v), (t, size, t), mat, R)

    def chimney(b, x, y, z0, z1, w=0.75, d=0.75, mat="stone_light", cap="stone_dark", band=None, pot=True):
        """chimney stack from z0 to z1 with a cap slab (and optional contrasting band + a pot)"""
        b.box((x, y, (z0 + z1) / 2), (w, d, z1 - z0), mat)
        if band:
            b.box((x, y, z1 - 0.55), (w + 0.06, d + 0.06, 0.2), band)
        b.box((x, y, z1 + 0.07), (w + 0.18, d + 0.18, 0.14), cap)
        if pot:
            b.cyl((x, y, z1 + 0.14), 0.13, 0.28, "brick" if mat != "brick" else "stone_dark", sides=6)

    # ================================================================== porch
    def pier(b, x, y, z0, h, w=0.62, mat="stone_light", cap="stone_dark"):
        """square stone/brick pier with a cap slab; returns its top z"""
        b.box((x, y, z0 + h / 2), (w, w, h), mat)
        b.box((x, y, z0 + h + 0.06), (w + 0.12, w + 0.12, 0.12), cap)
        return z0 + h + 0.12

    def tapered_column(b, x, y, z0, z1, w0=0.44, w1=0.26, mat="trim_white", capital=True):
        """square Craftsman column tapering from w0 (bottom) to w1 (top); 4-sided frustum aligned to the axes"""
        r0, r1 = w0 / math.sqrt(2), w1 / math.sqrt(2)
        b.cyl((x, y, z0), r0, z1 - z0, mat, sides=4, r2=r1, rot=45)
        if capital:
            b.box((x, y, z1 - 0.05), (w1 + 0.12, w1 + 0.12, 0.1), mat)      # capital

    def porch_steps(b, x, y_front, z_top, w=1.2, n=2, tread=0.32, mat="path_stone", z_ground=0.2, side_mat=None):
        """n steps going DOWN towards +Y from a deck edge at y_front, top z_top, to z_ground"""
        rise = (z_top - z_ground) / (n + 1)
        for i in range(n):
            zt = z_top - rise * (i + 1)
            b.bounds(x - w / 2, x + w / 2, y_front - 0.05, y_front + tread * (i + 1), z_ground - 0.02, zt, mat)
        if side_mat:
            for sx in (-1, 1):
                b.bounds(x + sx * (w / 2 + 0.08) - 0.08, x + sx * (w / 2 + 0.08) + 0.08, y_front, y_front + tread * n,
                         z_ground, z_top - 0.05, side_mat)

    def craftsman_porch(b, x0, x1, y_wall, depth, z_deck, cols, beam_z, z_ground=0.2, pier_h=0.9,
                        pier_mat="stone_light", pier_cap="stone_dark", col_mat="trim_white", deck="porch_wood",
                        skirt="stone_light", beam="trim_white", step_x=None, step_w=1.2, n_steps=2,
                        braces=True, brace_mat="trim_white", lit=None, ceiling=None, capitals=True,
                        col_w=(0.44, 0.26)):
        """Deck from x0..x1, y_wall..y_wall+depth, top z_deck (skirt below in `skirt`); a pier + tapered column at
        each x in cols on the front edge; a beam across at beam_z (its underside); steps at step_x.
        braces: small brackets either side of the inner columns. Returns the beam top z (put a roof on it)."""
        y1 = y_wall + depth
        b.bounds(x0, x1, y_wall, y1, z_ground, z_deck - 0.08, skirt)
        b.bounds(x0 - 0.06, x1 + 0.06, y_wall, y1 + 0.06, z_deck - 0.08, z_deck, deck)
        yc = y1 - 0.34
        for x in cols:
            zt = pier(b, x, yc, z_deck, pier_h, mat=pier_mat, cap=pier_cap)
            tapered_column(b, x, yc, zt, beam_z, w0=col_w[0], w1=col_w[1], mat=col_mat, capital=capitals)
        bh = 0.3
        b.bounds(x0 - 0.05, x1 + 0.05, yc - 0.2, yc + 0.2, beam_z, beam_z + bh, beam)
        if braces:
            for i, x in enumerate(cols):
                for sx in (-1, 1):
                    if (i == 0 and sx < 0 and x - x0 < 0.5) or (i == len(cols) - 1 and sx > 0 and x1 - x < 0.5):
                        continue
                    b.box((x + sx * 0.32, yc, beam_z - 0.2), (0.42, 0.1, 0.1), brace_mat,
                          Matrix.Rotation(math.radians(45 * sx), 3, "Y"))
        if ceiling:
            b.bounds(x0, x1, y_wall, y1, beam_z + bh - 0.06, beam_z + bh, ceiling)
        if step_x is not None:
            porch_steps(b, step_x, y1, z_deck, w=step_w, n=n_steps, z_ground=z_ground)
        return beam_z + bh

    # ================================================================== openings
    def window(b, lit, side, dist, u, v, w, h, C=(0, 0), frame="trim_white", style="dh", muntins=1, sill=True,
               head=True, glass="glass_dark"):
        """Framed window centred at (u, v) on a facade. style: "dh" double-hung (meeting rail + `muntins` vertical
        bars in the upper sash), "single" (plain), "cross" (4 lights), "picture" (wide, slim side lights).
        Layers outward: frame -0.04..0.10, glass 0.04..0.12, lit 0.12..0.15 (in `lit`), bars 0.10..0.18."""
        R, at = facade(side, dist, C)
        b.fbox(at(u, 0.03, v), (w + 0.24, 0.14, h + 0.24), frame, R)
        b.fbox(at(u, 0.08, v), (w, 0.08, h), glass, R)
        if lit is not None:
            lit.fbox(at(u, 0.135, v), (w - 0.06, 0.03, h - 0.06), "lit", R)
        if style == "dh":
            b.fbox(at(u, 0.14, v), (w, 0.08, 0.09), frame, R)
            for i in range(muntins):
                uu = u - w / 2 + w * (i + 1) / (muntins + 1)
                b.fbox(at(uu, 0.14, v + h / 4), (0.07, 0.08, h / 2), frame, R)
        elif style == "cross":
            b.fbox(at(u, 0.14, v), (w, 0.08, 0.08), frame, R)
            b.fbox(at(u, 0.14, v), (0.08, 0.08, h), frame, R)
        elif style == "picture":
            for du in (-w / 2 + w * 0.22, w / 2 - w * 0.22):
                b.fbox(at(u + du, 0.14, v), (0.09, 0.08, h), frame, R)
        if sill:
            b.fbox(at(u, 0.1, v - h / 2 - 0.14), (w + 0.42, 0.24, 0.1), frame, R)
        if head:
            b.fbox(at(u, 0.09, v + h / 2 + 0.17), (w + 0.42, 0.2, 0.12), frame, R)

    def window_group(b, lit, side, dist, u, v, w, h, n=2, C=(0, 0), frame="trim_white", gap=0.14, muntins=1,
                     style="dh", sill=True, head=True):
        """n double-hung windows ganged in one frame (Craftsman pair/triple); w = each sash width"""
        R, at = facade(side, dist, C)
        total = n * w + (n - 1) * gap
        b.fbox(at(u, 0.03, v), (total + 0.24, 0.14, h + 0.24), frame, R)
        for i in range(n):
            uu = u - total / 2 + w / 2 + i * (w + gap)
            b.fbox(at(uu, 0.08, v), (w, 0.08, h), "glass_dark", R)
            if lit is not None:
                lit.fbox(at(uu, 0.135, v), (w - 0.06, 0.03, h - 0.06), "lit", R)
            if style == "dh":
                b.fbox(at(uu, 0.14, v), (w, 0.08, 0.09), frame, R)
                for k in range(muntins):
                    ux = uu - w / 2 + w * (k + 1) / (muntins + 1)
                    b.fbox(at(ux, 0.14, v + h / 4), (0.07, 0.08, h / 2), frame, R)
        if sill:
            b.fbox(at(u, 0.1, v - h / 2 - 0.14), (total + 0.42, 0.24, 0.1), frame, R)
        if head:
            b.fbox(at(u, 0.09, v + h / 2 + 0.17), (total + 0.42, 0.2, 0.12), frame, R)

    def bay_window(b, lit, side, dist, u, z0, w=1.9, h=1.3, depth=0.6, C=(0, 0), wall="siding_cream",
                   roof="roof_slate", frame="trim_white", base_mat=None, v_win=None):
        """3-sided bay projecting `depth` from a facade: angled box from z0 to z0+h+0.7, windows on its faces,
        a small hipped cap. v_win = window centre height (default z0 + 0.35 + h/2)"""
        R, at = facade(side, dist, C)
        inset = depth * 0.8
        top = z0 + h + 0.75
        pts = [(-w / 2, 0.0), (w / 2, 0.0), (w / 2 - inset, depth), (-w / 2 + inset, depth)]
        A = [at(u + p, wv, z0) for p, wv in pts]
        B = [at(u + p, wv, top) for p, wv in pts]
        b.ring_solid(A, B, wall, side_mats=[wall, wall, wall, wall], cap_a=base_mat or wall, cap_b=wall)
        # roof cap: slightly larger outline rising to the wall
        o = 0.14
        pts2 = [(-w / 2 - o, -0.02), (w / 2 + o, -0.02), (w / 2 - inset + o * 0.4, depth + o), (-w / 2 + inset - o * 0.4, depth + o)]
        A2 = [at(u + p, wv, top) for p, wv in pts2]
        B2 = [at(u + p * 0.85, wv * 0.25, top + 0.45) for p, wv in pts2]
        b.ring_solid(A2, B2, roof, side_mats=[roof, roof, roof, roof], cap_a=frame, cap_b=roof)
        vw = v_win if v_win is not None else z0 + 0.38 + h / 2
        # front face window
        fw = w - 2 * inset
        Rf, atf = facade(side, dist + depth, C)
        window(b, lit, side, dist + depth, u, vw, fw - 0.3, h, C=C, frame=frame, style="dh", muntins=1, sill=False,
               head=False)
        # angled side windows
        for sgn in (-1, 1):
            mid_u = u + sgn * (w / 2 - inset / 2)
            ang = math.degrees(math.atan2(depth, inset)) * (-sgn)
            Rs = R @ Matrix.Rotation(math.radians(ang), 3, "Z")
            p = at(mid_u, depth / 2, vw)
            n = Rs @ Vector((0, 1, 0))
            sw = math.hypot(inset, depth) - 0.32
            b.fbox(p + n * 0.03, (sw + 0.16, 0.12, h + 0.16), frame, Rs)
            b.fbox(p + n * 0.08, (sw, 0.08, h), "glass_dark", Rs)
            if lit is not None:
                lit.fbox(p + n * 0.13, (sw - 0.06, 0.03, h - 0.06), "lit", Rs)
        b.fbox(at(u, depth * 0.5 + 0.06, vw - h / 2 - 0.16), (w + 0.1, depth + 0.12, 0.1), frame, R)

    def door(b, lit, side, dist, u, z0, w=0.95, h=1.95, C=(0, 0), mat="door_red", frame="trim_white", lights=3,
             knob="flower_yellow", head=True, mullions=True):
        """Craftsman door: frame, slab, a row of small lit lights in the top third (lights = count, 0 = none)"""
        R, at = facade(side, dist, C)
        b.fbox(at(u, 0.02, z0 + h / 2 + 0.06), (w + 0.28, 0.14, h + 0.12), frame, R)
        b.fbox(at(u, 0.08, z0 + h / 2), (w, 0.1, h), mat, R)
        if lights:
            gh = h * 0.2
            gv = z0 + h * 0.78
            b.fbox(at(u, 0.11, gv), (w * 0.72, 0.06, gh), "glass_dark", R)
            if lit is not None:
                lit.fbox(at(u, 0.135, gv), (w * 0.68, 0.03, gh - 0.05), "lit", R)
            if mullions:
                for i in range(1, lights):
                    b.fbox(at(u - w * 0.36 + w * 0.72 * i / lights, 0.15, gv), (0.05, 0.05, gh), mat, R)
                b.fbox(at(u, 0.14, z0 + h * 0.62), (w * 0.8, 0.05, 0.07), mat, R)   # dentil shelf
        if knob:
            b.fbox(at(u + w * 0.33, 0.16, z0 + h * 0.47), (0.09, 0.08, 0.09), knob, R)
        if head:
            b.fbox(at(u, 0.09, z0 + h + 0.2), (w + 0.5, 0.22, 0.14), frame, R)

    def shutters(b, side, dist, u, v, w, h, C=(0, 0), mat="shutter_green", louvres=False, rail=True):
        """pair of shutters beside a window of width w (frame included), height h"""
        R, at = facade(side, dist, C)
        sw = w * 0.42
        for sx in (-1, 1):
            uu = u + sx * (w / 2 + 0.12 + sw / 2)
            b.fbox(at(uu, 0.06, v), (sw, 0.08, h + 0.1), mat, R)
            if rail:
                b.fbox(at(uu, 0.11, v), (sw * 0.6, 0.04, 0.08), mat, R)   # rail

    def garage_door(b, lit, side, dist, u, z0, w=2.4, h=1.9, C=(0, 0), mat="trim_white", frame="trim_white",
                    panels=3, windows=4, groove="siding_grey"):
        """sectional garage door with panel grooves and a top row of small windows (lit)"""
        R, at = facade(side, dist, C)
        b.fbox(at(u, 0.02, z0 + h / 2 + 0.06), (w + 0.3, 0.14, h + 0.14), frame, R)
        b.fbox(at(u, 0.07, z0 + h / 2), (w, 0.1, h), mat, R)
        for i in range(1, panels):
            b.fbox(at(u, 0.12, z0 + h * i / (panels + 1)), (w - 0.1, 0.04, 0.05), groove, R)
        if windows:
            gv = z0 + h * panels / (panels + 1) + h / (panels + 1) / 2
            ww = (w - 0.3) / windows
            for i in range(windows):
                uu = u - (w - 0.3) / 2 + ww * (i + 0.5)
                b.fbox(at(uu, 0.1, gv), (ww - 0.12, 0.06, h / (panels + 1) * 0.55), "glass_dark", R)
                if lit is not None:
                    lit.fbox(at(uu, 0.13, gv), (ww - 0.17, 0.03, h / (panels + 1) * 0.5), "lit", R)

    def round_window(b, lit, side, dist, u, v, r=0.36, C=(0, 0), frame="trim_white", sides=8):
        """small round/octagonal gable window"""
        R, at = facade(side, dist, C)
        Rr = R @ rot_xyz(x=-90)
        b.cyl(at(u, -0.02, v), r + 0.11, 0.16, frame, sides=sides, R=Rr, rot=22.5)
        b.cyl(at(u, 0.06, v), r, 0.08, "glass_dark", sides=sides, R=Rr, rot=22.5)
        if lit is not None:
            lit.cyl(at(u, 0.12, v), r - 0.04, 0.03, "lit", sides=sides, R=Rr, rot=22.5)
        b.box(at(u, 0.15, v), (r * 2, 0.06, 0.07), frame, R)

    # ================================================================== round pieces (turret)
    def round_wall(b, cx, cy, r, z0, z1, mat="siding_cream", sides=10, rot=0.0):
        return b.cyl((cx, cy, z0), r, z1 - z0, mat, sides=sides, rot=rot)

    def cone_roof(b, cx, cy, r, z, h, mat="roof_slate", sides=10, over=0.25, trim="trim_white", rot=0.0,
                  finial="metal"):
        """cone roof with an overhanging trim ring; returns the apex z"""
        b.cyl((cx, cy, z - 0.12), r + over, 0.12, trim, sides=sides, rot=rot)
        b.cone((cx, cy, z), r + over, h, mat, sides=sides, rot=rot, under=trim)
        if finial:
            b.cyl((cx, cy, z + h - 0.15), 0.05, 0.6, finial, sides=4)
            b.ico((cx, cy, z + h + 0.48), 0.1, finial, sub=1)
        return z + h

    def turret(b, lit, cx, cy, r, z0, z1, roof_h, sides=10, wall="siding_cream", roof="roof_slate",
               band="trim_white", windows=(), win_size=(0.5, 0.9), shingles=None):
        """round corner turret: wall cylinder z0..z1, belt at the top, cone roof, windows at angles (degrees,
        0 = +X, 90 = front +Y) and heights: windows = [(angle_deg, v_centre), ...]; shingles = colour of an upper
        shingle band (patterned turrets)"""
        round_wall(b, cx, cy, r, z0, z1, wall, sides)
        if shingles:
            b.cyl((cx, cy, z1 - 1.0), r + 0.04, 0.9, shingles, sides=sides)
        b.cyl((cx, cy, z1 - 0.12), r + 0.08, 0.16, band, sides=sides)
        for ang, v in windows:
            a = math.radians(ang)
            n = Vector((math.cos(a), math.sin(a), 0))
            Rw = Matrix.Rotation(a - math.pi / 2, 3, "Z")
            p = Vector((cx, cy, v)) + n * (r * math.cos(math.pi / sides))
            ww, hh = win_size
            b.box(p + n * 0.03, (ww + 0.2, 0.14, hh + 0.2), band, Rw)
            b.box(p + n * 0.08, (ww, 0.08, hh), "glass_dark", Rw)
            if lit is not None:
                lit.box(p + n * 0.135, (ww - 0.06, 0.03, hh - 0.06), "lit", Rw)
            b.box(p + n * 0.14, (ww, 0.08, 0.08), band, Rw)
        return cone_roof(b, cx, cy, r, z1, roof_h, roof, sides, trim=band)

    # ================================================================== lights
    def wall_lantern(b, lit, side, dist, u, v, C=(0, 0), mat="metal", s=1.0):
        """wall-mounted porch lantern: bracket + housing + cap in Base, glowing glass in `lit`"""
        R, at = facade(side, dist, C)
        b.box(at(u, 0.07 * s, v - 0.05 * s), (0.08 * s, 0.14 * s, 0.32 * s), mat, R)
        b.box(at(u, 0.2 * s, v - 0.2 * s), (0.24 * s, 0.24 * s, 0.05 * s), mat, R)
        b.cone(at(u, 0.2 * s, v + 0.11 * s), 0.2 * s, 0.14 * s, mat, sides=4, R=R, rot=45)
        if lit is not None:
            lit.box(at(u, 0.2 * s, v - 0.04 * s), (0.18 * s, 0.18 * s, 0.28 * s), "lit", R)

    def post_lantern(b, lit, x, y, z=0.2, h=1.5, mat="metal", s=1.0):
        b.cyl((x, y, z), 0.06 * s, h, mat, sides=6)
        b.box((x, y, z + h), (0.3 * s, 0.3 * s, 0.05 * s), mat)
        b.cone((x, y, z + h + 0.34 * s), 0.25 * s, 0.17 * s, mat, sides=4, rot=45)
        if lit is not None:
            lit.box((x, y, z + h + 0.18 * s), (0.22 * s, 0.22 * s, 0.3 * s), "lit")

    def hanging_lantern(b, lit, x, y, z_top, drop=0.35, mat="metal", s=1.0):
        b.box((x, y, z_top - drop / 2), (0.04, 0.04, drop), mat)
        b.cone((x, y, z_top - drop), 0.18 * s, 0.12 * s, mat, sides=4, rot=45)
        b.box((x, y, z_top - drop - 0.3 * s), (0.18 * s, 0.18 * s, 0.04), mat)
        if lit is not None:
            lit.box((x, y, z_top - drop - 0.15 * s), (0.16 * s, 0.16 * s, 0.26 * s), "lit")

    # ================================================================== yard
    def lot(b, w=LOT, d=LOT, h=0.2, mat="lawn", edge="path_stone", c=0.35, edge_w=0.0):
        """lawn plate (top at h) with chamfered corners; optional stone kerb ring of width edge_w"""
        if edge_w > 0:
            b.cbox(0, 0, w, d, 0, h - 0.04, edge, c)
            b.cbox(0, 0, w - 2 * edge_w, d - 2 * edge_w, h - 0.06, h, mat, max(0.05, c - edge_w * 0.4))
        else:
            b.cbox(0, 0, w, d, 0, h, mat, c, top=mat)
            # thin darker skirt reads as the lot edge
        return h

    def path_strip(b, x0, x1, y0, y1, z=0.2, t=0.04, mat="path_stone"):
        b.bounds(x0, x1, y0, y1, z - 0.02, z + t, mat)

    def stepping_stones(b, pts, z=0.2, size=(0.55, 0.42), mat="path_stone", t=0.05, chamfer=0.1):
        """flat chamfered slabs at pts [(x, y) or (x, y, rot_deg)]"""
        for p in pts:
            x, y = p[0], p[1]
            rz = p[2] if len(p) > 2 else 0.0
            M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(rz), 4, "Z")
            b.prism(oct_pts(0, 0, size[0], size[1], chamfer), z - 0.02, z + t, mat, M)

    def hedge(b, x0, x1, y0, y1, z=0.2, h=0.55, mat="hedge", top=None, c=0.12):
        """clipped hedge block (chamfered)"""
        b.cbox((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, z, z + h, mat, c, top=top)

    def shrub(b, x, y, z=0.2, r=0.38, mat="hedge", under="leaf_dark", squash=0.8, u=7, sub=None):
        """round low-poly shrub (42 tris; sub=1 -> a 20-tri faceted icosphere bush)"""
        if sub:
            return b.ico((x, y, z + r * squash * 0.8), r, mat, sub=sub, scale_=(1, 1, squash), under=under)
        b.sphere((x, y, z + r * squash * 0.85), r, mat, u=u, vseg=4, scale_=(1, 1, squash), under=under)

    def flower_bed(b, x0, x1, y0, y1, colours=("flower_pink", "flower_yellow"), z=0.2, n=4, edge="stone_dark",
                   leaf="hedge", r=0.14, seed=0):
        """raised bed: low edge kerb + leafy mound + n flower heads (20 tris each)"""
        b.bounds(x0, x1, y0, y1, z - 0.02, z + 0.12, edge)
        b.bounds(x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05, z + 0.12, z + 0.22, leaf)
        long_x = (x1 - x0) >= (y1 - y0)
        for i in range(n):
            f = (i + 0.5) / n
            jit = ((i * 37 + seed * 11) % 7 - 3) * 0.03
            if long_x:
                p = (x0 + (x1 - x0) * f, (y0 + y1) / 2 + jit)
            else:
                p = ((x0 + x1) / 2 + jit, y0 + (y1 - y0) * f)
            b.ico((p[0], p[1], z + 0.3 + 0.04 * (i % 2)), r, colours[i % len(colours)], sub=1)

    def small_tree(b, x, y, z=0.2, h=2.6, r=0.9, mat="hedge", under="leaf_dark", trunk="wood_dark", lean=0.0,
                   second=True):
        """trunk + faceted canopy (+ a smaller second blob); ~130 tris"""
        th = h - r * 1.1
        b.cyl((x, y, z), 0.14, th, trunk, sides=5, r2=0.1, R=rot_xyz(y=lean))
        tx = x + math.sin(math.radians(lean)) * th
        b.ico((tx, y, z + th + r * 0.55), r, mat, sub=2, scale_=(1, 1, 0.9), under=under, cut=-0.25)
        if second:
            b.ico((tx + r * 0.45, y + r * 0.2, z + th + r * 1.05), r * 0.55, mat, sub=1, under=under)
        return z + th + r * 1.4

    def flower_box(b, side, dist, u, v_sill, w, C=(0, 0), box="trim_white", leaf="hedge",
                   colours=("flower_pink", "flower_yellow"), n=2, depth=0.28, h=0.22):
        """kit 1.2 (worker 6 request): window box hanging under a sill whose underside is at v_sill:
        box + leafy top + n flower heads (36 + 20 n tris)"""
        R, at = facade(side, dist, C)
        b.box(at(u, depth / 2 + 0.02, v_sill - h / 2), (w, depth, h), box, R)
        b.box(at(u, depth / 2 + 0.02, v_sill + 0.04), (w - 0.08, depth - 0.08, 0.1), leaf, R)
        for i in range(n):
            uu = u - w / 2 + w * (i + 0.5) / n
            b.ico(at(uu, depth / 2 + 0.04, v_sill + 0.14), 0.12, colours[i % len(colours)], sub=1)

    def topiary_cone(b, x, y, z=0.2, h=1.1, r=0.35, mat="hedge", pot="brick", sides=6):
        """kit 1.2 (worker 6 request): clipped cone shrub, optionally in a pot (pot=None)"""
        if pot:
            b.cyl((x, y, z), r * 0.75, 0.3, pot, sides=sides, r2=r * 0.9)
            z += 0.3
        b.cone((x, y, z), r, h, mat, sides=sides, under="leaf_dark")

    def maple_tree(b, x, y, z=0.2, h=2.8, r=1.0, lean=0.0):
        return small_tree(b, x, y, z, h, r, mat="maple", under="maple_dark", lean=lean)

    def mailbox(b, x, y, z=0.2, mat="door_navy", post="trim_white", flag="door_red", R=None, s=1.0, simple=False):
        """post + rounded-top box (6-sided half cylinder) + flag; box opens towards +Y (street)"""
        R = R or Matrix.Identity(3)
        def P(px, py, pz):
            return Vector((x, y, z)) + R @ Vector((px * s, py * s, pz * s))
        b.box(P(0, 0, 0.45), (0.1 * s, 0.1 * s, 0.9 * s), post, R)
        b.box(P(0, 0, 0.98), (0.26 * s, 0.5 * s, 0.18 * s), mat, R)
        if not simple:
            b.cyl(P(0, -0.25, 1.07), 0.13 * s, 0.5 * s, mat, sides=6, R=R @ rot_xyz(x=-90), rot=0)
            b.box(P(0.16, -0.05, 1.18), (0.03 * s, 0.06 * s, 0.26 * s), flag, R)
        b.box(P(0.16, 0.03, 1.27), (0.03 * s, 0.16 * s, 0.1 * s), flag, R)

    def picket_fence(b, x0, x1, y, z=0.2, h=0.6, n=7, mat="trim_white", axis="x", gap_at=None, gap_w=0.0, rails=2):
        """picket fence segment along X (axis "x", at y) or along Y (axis "y", at x = y): two rails + n pointed
        pickets (16 tris each). gap_at/gap_w leave an opening (a gate gap) centred at gap_at."""
        def seg(a0, a1):
            if a1 - a0 < 0.05:
                return
            levels = ((0.3, 0.4), (0.68, 0.78)) if rails == 2 else ((0.5, 0.62),)
            for r0, r1 in levels:
                if axis == "x":
                    b.bounds(a0, a1, y - 0.03, y + 0.03, z + h * r0, z + h * r1, mat)
                else:
                    b.bounds(y - 0.03, y + 0.03, a0, a1, z + h * r0, z + h * r1, mat)
        if gap_at is not None:
            seg(x0, gap_at - gap_w / 2)
            seg(gap_at + gap_w / 2, x1)
        else:
            seg(x0, x1)
        pw = 0.13
        prof = [(-pw / 2, 0), (pw / 2, 0), (pw / 2, h - 0.1), (0, h), (-pw / 2, h - 0.1)]
        for i in range(n):
            a = x0 + (x1 - x0) * (i + 0.5) / n
            if gap_at is not None and abs(a - gap_at) < gap_w / 2 + pw / 2:
                continue
            if axis == "x":
                M = Matrix.Translation((a, y + 0.06, z)) @ Matrix.Rotation(math.radians(90), 4, "X")
            else:
                M = Matrix.Translation((y + 0.06, a, z)) @ Matrix.Rotation(math.radians(90), 4, "Z") @ \
                    Matrix.Rotation(math.radians(90), 4, "X")
            pts3 = [(px, pz) for px, pz in prof]
            A = [M @ Vector((px, pz, -0.03)) for px, pz in pts3]
            B = [M @ Vector((px, pz, 0.03)) for px, pz in pts3]
            b.ring_solid(A, B, mat)

    # ================================================================== people
    def resident(b, base, R=None, shirt="shirt", s=0.62, hair="hair", hat=None, wave=True, apron=None,
                 legs="metal", detail=True):
        """small friendly resident (~150 tris; detail=False ~110: boxy hair, no separate hand), facing R's +Y"""
        R = R if R is not None else Matrix.Identity(3)

        def P(x, y, z):
            return Vector(base) + R @ Vector((x * s, y * s, z * s))
        b.box(P(0, 0, 0.22), (0.42 * s, 0.2 * s, 0.44 * s), legs, R)
        b.cyl(P(0, 0, 0.4), 0.3 * s, 0.75 * s, shirt, sides=6, r2=0.24 * s, R=R)
        if apron:
            b.box(P(0, 0.22, 0.75), (0.36 * s, 0.08 * s, 0.6 * s), apron, R)
        b.sphere(P(0, 0, 1.45), 0.32 * s, "skin", u=6, vseg=4 if detail else 3)
        if not detail and not hat:
            b.box(P(0, -0.05, 1.64), (0.6 * s, 0.56 * s, 0.24 * s), hair, R)
        elif hat:
            b.cyl(P(0, 0, 1.62), 0.42 * s, 0.06 * s, hat, sides=8)
            b.cyl(P(0, 0, 1.66), 0.27 * s, 0.2 * s, hat, sides=6)
        else:
            b.sphere(P(0, -0.06, 1.6), 0.3 * s, hair, u=6, vseg=3, scale_=(1.05, 1.0, 0.7))
        for ex in (-0.11, 0.11):
            b.box(P(ex, 0.29, 1.5), (0.07 * s, 0.05 * s, 0.09 * s), "eye", R)
        b.box(P(-0.36, 0, 0.82), (0.13 * s, 0.13 * s, 0.5 * s), shirt, R @ rot_xyz(y=-12))
        if wave:
            Ra = R @ rot_xyz(y=35)
            b.box(P(0.5, 0, 1.4), (0.13 * s, 0.13 * s, 0.6 * s), shirt, Ra)
            if detail:
                b.box(P(0.68, 0, 1.72), (0.17 * s, 0.15 * s, 0.17 * s), "skin", Ra)
        else:
            b.box(P(0.36, 0, 0.82), (0.13 * s, 0.13 * s, 0.5 * s), shirt, R @ rot_xyz(y=12))

    # ================================================================== materials
    def _srgb_to_lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    def get_palette_image(path=PALETTE_PATH):
        img = bpy.data.images.get(os.path.basename(path))
        if img is None:
            img = bpy.data.images.load(path)
        else:
            img.filepath = path
            img.reload()
        return img

    def make_materials(img, emit_strength=1.2):
        """one material per palette colour, all sampling the palette texture (Closest); emissive ones glow"""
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
                bsdf.inputs["Roughness"].default_value = 0.75
            if emis:
                if "Emission Color" in bsdf.inputs:
                    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = emit_strength
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
            rgb = hex_rgb(hx)
            m.diffuse_color = (_srgb_to_lin(rgb[0]), _srgb_to_lin(rgb[1]), _srgb_to_lin(rgb[2]), 1.0)
            mats[name] = m
        return mats

    # ================================================================== build + stats
    def build_buildings(scene_name, specs, build_fns, palette_path=PALETTE_PATH):
        """Fresh file (read_factory_settings), writes the shared palette, builds every spec into its own collection.
        specs: [(id, name, family, rarity, signature, max_height)], build_fns: {id: fn(Parts)}.
        Returns (scene, info) with info[id] = [(object, meta)]."""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        write_palette(palette_path)
        mats = make_materials(get_palette_image(palette_path))
        sc = bpy.context.scene
        sc.name = scene_name
        sc.unit_settings.system = "METRIC"
        sc.unit_settings.scale_length = 1.0
        info = {}
        for bid, name, fam, rar, sig, hmax in specs:
            coll = bpy.data.collections.new(bid)
            sc.collection.children.link(coll)
            S = Parts(bid)
            build_fns[bid](S)
            objs = []
            for bld, meta in S.parts:
                if bld.tris() == 0:
                    bld.bm.free()
                    continue
                ob = bld.finish(coll, mats)
                ob["hac_role"] = meta["role"]
                ob["hac_group"] = meta["group"]
                ob["hac_anim"] = meta["animPart"] or ""
                ob["hac_star"] = meta["starStage"] or 0
                ob["hac_rest_loc"] = list(ob.location)
                objs.append((ob, meta))
            info[bid] = objs
        return sc, info

    def _ob_stats(ob):
        me = ob.data
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        M = ob.matrix_world
        pts = [M @ v.co for v in me.vertices]
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        return tris, lo, hi

    def building_stats(info, specs, tag="suburban", verbose=True):
        """per building: tris vs budget, parts, height vs limit, footprint vs FOOT, nothing below ground"""
        bpy.context.view_layer.update()
        out, ok = {}, True
        for bid, name, fam, rar, sig, hmax in specs:
            T, LO, HI, rows = 0, [1e9] * 3, [-1e9] * 3, []
            for ob, meta in info[bid]:
                t, lo, hi = _ob_stats(ob)
                T += t
                LO = [min(a, c) for a, c in zip(LO, lo)]
                HI = [max(a, c) for a, c in zip(HI, hi)]
                rows.append((ob.name, t, [round(x, 2) for x in lo], [round(x, 2) for x in hi]))
            fx = max(abs(LO[0]), abs(HI[0])) * 2
            fy = max(abs(LO[1]), abs(HI[1])) * 2
            hm = hmax * scale()
            good = (T <= BUDGET[rar] and fx <= FOOT + 1e-6 and fy <= FOOT + 1e-6 and HI[2] <= hm + 1e-6
                    and len(info[bid]) <= MAX_PARTS and LO[2] >= -1e-6)
            ok = ok and good
            out[bid] = {"tris": T, "budget": BUDGET[rar], "parts": len(info[bid]), "height": round(HI[2], 2),
                        "maxHeight": round(hm, 3), "footprint": [round(fx, 2), round(fy, 2)], "ok": good,
                        "objects": {r[0]: r[1] for r in rows}}
            if verbose:
                print("[%s] %-20s %-9s tris %4d/%4d parts %2d height %5.2f/%5.2f footprint %.2f x %.2f %s"
                      % (tag, bid, rar, T, BUDGET[rar], len(info[bid]), HI[2], hm, fx, fy, "OK" if good else "OVER"))
                for r in rows:
                    print("           %-40s %4d  %s %s" % r)
        return out, ok

    # ================================================================== export (OBJ + FBX + build json)
    def export_set(sc, specs, info, export_dir, build_json, generator):
        """OBJ + FBX per building (Roblox axes: -Z forward, Y up, studs) + a build json the converter reads"""
        objdir = os.path.join(export_dir, "obj")
        fbxdir = os.path.join(export_dir, "fbx")
        os.makedirs(objdir, exist_ok=True)
        os.makedirs(fbxdir, exist_ok=True)
        win = bpy.context.window
        if win:
            win.scene = sc
        vl = sc.view_layers[0]
        build_info = {
            "format": "hac-suburban-v1-build/1", "generator": generator, "kit": "art/blender/hac_suburban_kit.py",
            "kitVersion": KIT_VERSION, "blender": bpy.app.version_string, "foot": FOOT, "scale": scale(),
            "palette": {"file": PALETTE_FILE, "size": [TEX, TEX], "columns": COLS, "column_px": COLW,
                        "colours": palette_rows()},
            "buildings": {},
        }
        for bid, name, fam, rar, sig, hmax in specs:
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
            e = {"name": name, "family": fam, "rarity": rar, "signature": sig, "maxHeight": round(hmax * scale(), 3),
                 "budget": BUDGET[rar], "obj": "obj/%s.obj" % bid, "fbx": "fbx/%s.fbx" % bid, "objects": {}}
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
        with open(os.path.join(export_dir, build_json), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(build_info, fh, indent=1)
            fh.write("\n")
        return build_info


# ====================================================================== converter + checks (Blender AND plain Python)
GROUP_ORDER = ["Base", "stage1_lights", "stage2_extras", "stage3_resident", "Anim"]
AXES_NOTE = ("Roblox axes, studs: +Y up, building front faces -Z (Blender +Y); origin = bottom centre of the "
             "footprint; geometry is stored relative to the building origin (not recentred); World turns the model "
             "180 degrees at clone time so the front faces the porch")


def _load_rbx_tool():
    p = os.path.join(PROJ, "tools")
    if p not in sys.path:
        sys.path.insert(0, p)
    import obj_to_rbxmesh as base   # verified v2.00 reader/writer/checker (axes, winding, v flip)
    return base


def read_mesh_uvs(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    off, uvs = 25, []
    for _ in range(nv):
        uvs.append(struct.unpack_from("<2f", data, off + 24))
        off += vsize
    faces = [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]
    return uvs, faces


def signed_volume(path):
    """> 0 for outward winding of closed shells (after the Roblox axis conversion)"""
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P = [struct.unpack_from("<3f", data, 25 + vsize * i) for i in range(nv)]
    off = 25 + vsize * nv
    vol = 0.0
    for i in range(nf):
        a, b, c = (P[x] for x in struct.unpack_from("<3I", data, off + 12 * i))
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return vol / 6.0


def convert_set(export_dir, build_json, manifest_name, theme_note="suburban", rbx_sub="rbxmesh"):
    """Reads <export_dir>/<build_json> + the OBJs, writes <export_dir>/rbxmesh/<object>.mesh (v2.00, 36-byte
    vertices with UVs) and <export_dir>/<manifest_name> (same schema as art/export/modern_v1/manifest.json).
    Self-checks every file: face count, vertex size, positive signed volume (winding), UV columns == colours,
    tri budget, parts, footprint (FOOT of the build), height limit, nothing below ground."""
    base = _load_rbx_tool()
    build = json.load(open(os.path.join(export_dir, build_json), encoding="utf-8"))
    pal = {c["name"]: c for c in build["palette"]["colours"]}
    ncols = build["palette"]["columns"]
    foot = build.get("foot", FOOT)
    rbx = os.path.join(export_dir, rbx_sub)
    os.makedirs(rbx, exist_ok=True)
    ids = tuple(build["buildings"])
    for old in os.listdir(rbx):
        if old.endswith(".mesh") and old.startswith(ids):
            os.remove(os.path.join(rbx, old))
    manifest = {
        "format": "hac-suburban-v1/1",
        "theme": "suburban",
        "part": theme_note,
        "generator": "%s + %s (Blender %s)" % (build["generator"], build["kit"], build["blender"]),
        "axes": AXES_NOTE,
        "mesh_id_prefix": MESH_PREFIX,
        "texture": MESH_PREFIX + build["palette"]["file"],
        "vertex_size": 36,
        "foot": foot,
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                    for c in build["palette"]["colours"]],
        "buildings": {},
    }
    total_files = 0
    for bid, e in build["buildings"].items():
        objects, _, V, T, N = base.read_obj(os.path.join(export_dir, e["obj"]))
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
                    assert int(T[ti][0] * ncols) == pal[mat]["column"], (oname, mat, T[ti])
            verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
            expected = sum(len(c) - 2 for c, _ in faces)
            fname = oname + ".mesh"
            path = os.path.join(rbx, fname)
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == expected == len(tris), (fname, info, expected)
            vol = signed_volume(path)
            assert vol > 0, (fname, "inward winding / negative volume", vol)
            uvs, rfaces = read_mesh_uvs(path)
            used = {int(uvs[i][0] * ncols) for f in rfaces for i in f}
            assert used == {pal[m]["column"] for _, m in faces}, (fname, used)
            lo, hi = info["bbox_min"], info["bbox_max"]
            LO = [min(a, c) for a, c in zip(LO, lo)]
            HI = [max(a, c) for a, c in zip(HI, hi)]
            tot += info["faces"]
            hx = pal[meta["colours"][0]]["hex"].lstrip("#")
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
        assert max(abs(LO[0]), abs(HI[0])) * 2 <= foot + 1e-3 and max(abs(LO[2]), abs(HI[2])) * 2 <= foot + 1e-3, (bid, LO, HI)
        assert HI[1] <= e["maxHeight"] + 1e-3 and LO[1] >= -1e-3, (bid, "height", LO[1], HI[1])
        assert any(o["group"] == "Base" for o in out["objects"].values()), (bid, "no Base")
        lights = [o for o in out["objects"].values() if o["group"] == "stage1_lights"]
        assert all(o["emissive"] for o in lights), (bid, "stage1_lights must be emissive-only")
        out.update({"tris": tot, "parts": len(out["objects"]),
                    "bbox": [[round(v, 3) for v in LO], [round(v, 3) for v in HI]], "size": size})
        manifest["buildings"][bid] = out
        print("  %-20s %-9s tris %4d/%4d  parts %2d  size %s" % (bid, e["rarity"], tot, e["budget"],
                                                                  len(out["objects"]), size))
    n_files = len([f for f in os.listdir(rbx) if f.endswith(".mesh") and f.startswith(ids)])
    assert total_files == n_files, (total_files, n_files)
    with open(os.path.join(export_dir, manifest_name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(manifest, indent=1) + "\n")
    print("[suburban kit] wrote and re-checked %d .mesh files + %s" % (total_files, manifest_name))
    return manifest


def check_manifest(export_dir, manifest_name, rbx_sub="rbxmesh"):
    """re-read every .mesh listed in a manifest and re-assert counts, winding and budgets (plain Python OK)"""
    base = _load_rbx_tool()
    man = json.load(open(os.path.join(export_dir, manifest_name), encoding="utf-8"))
    ncols = COLS
    n = 0
    for bid, b in man["buildings"].items():
        tot = 0
        for oname, o in b["objects"].items():
            p = os.path.join(export_dir, rbx_sub, o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, (bid, oname)
            assert signed_volume(p) > 0, (bid, oname)
            uvs, faces = read_mesh_uvs(p)
            cols = {int(uvs[i][0] * ncols) for f in faces for i in f}
            assert cols == {PIDX[c] for c in o["colours"]}, (bid, oname, cols)
            tot += info["faces"]
            n += 1
        assert tot == b["tris"] <= b["budget"] and b["parts"] <= MAX_PARTS, (bid, tot)
        print("  %-20s %-9s tris %4d/%4d parts %2d size %s OK" % (bid, b["rarity"], tot, b["budget"], b["parts"],
                                                                   b["size"]))
    print("re-checked %d .mesh files" % n)
    return n


# ====================================================================== render helpers (Blender)
if IN_BLENDER:
    LABEL_COLOUR = (0.13, 0.17, 0.25)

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
            bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
            bs.inputs["Base Color"].default_value = (*rgb, 1.0)
            bs.inputs["Roughness"].default_value = 0.95
            nt.links.new(bs.outputs[0], out.inputs["Surface"])
        return m

    def new_render_scene(name, res, night=False):
        """EEVEE scene with ground, sun + fill (Modern line-up look). night=True: dim blue dusk, for light checks"""
        old = bpy.data.scenes.get(name)
        if old:
            for ob in list(old.collection.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.scenes.remove(old)
        sc = bpy.data.scenes.new(name)
        engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
        sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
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
        w = bpy.data.worlds.get("hac_world_" + name) or bpy.data.worlds.new("hac_world_" + name)
        w.use_nodes = True
        bg = w.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.62, 0.80, 0.95, 1.0) if not night else (0.12, 0.16, 0.32, 1.0)
            bg.inputs["Strength"].default_value = 0.55 if not night else 0.35
        sc.world = w
        coll = sc.collection
        me = bpy.data.meshes.new(name + "_floor")
        s = 200.0
        me.from_pydata([(-s, -s, -0.02), (s, -s, -0.02), (s, s, -0.02), (-s, s, -0.02)], [], [(0, 1, 2, 3)])
        me.materials.append(flat_material("hac_ground", (0.36, 0.62, 0.27)))
        coll.objects.link(bpy.data.objects.new(name + "_floor", me))
        sun = bpy.data.lights.new(name + "_sun", "SUN")
        sun.energy = 2.6 if not night else 0.35
        sun.angle = math.radians(6)
        so = bpy.data.objects.new(name + "_sun", sun)
        so.rotation_euler = (math.radians(48), 0.0, math.radians(145))
        coll.objects.link(so)
        fill = bpy.data.lights.new(name + "_fill", "SUN")
        fill.energy = 0.7 if not night else 0.25
        fill.specular_factor = 0.0
        try:
            fill.use_shadow = False
        except Exception:
            pass
        fo = bpy.data.objects.new(name + "_fill", fill)
        fo.rotation_euler = (math.radians(60), 0.0, math.radians(-110))
        coll.objects.link(fo)
        return sc

    def tile(sc, x, y, rz=0.0, half=None):
        """the plot cell under a building (8-stud cell scaled with FOOT)"""
        me = bpy.data.meshes.new("tile")
        h = half if half is not None else 3.95 * scale()
        me.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(flat_material("hac_tile", (0.55, 0.80, 0.42)))
        ob = bpy.data.objects.new("tile", me)
        ob.location = (x, y, -0.005)
        ob.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(ob)

    def place_copy(sc, bid, x, y, rz, include=None):
        """linked duplicates of a building's objects (rest pose) under an empty at (x, y) rotated rz degrees;
        include = set of groups to show (e.g. {"Base"} for the 0-star look)"""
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
            c.location = Vector(ob.get("hac_rest_loc", ob.location))
            c.rotation_euler = (0, 0, 0)
            c.scale = (1, 1, 1)
            c.parent = emp
            sc.collection.objects.link(c)
        return emp

    def label(sc, text, x, y, elev, size=0.75, z=2.1):
        lm = flat_material("hac_label", LABEL_COLOUR, emit=True)
        cu = bpy.data.curves.new("label", "FONT")
        cu.body = text
        cu.align_x = "CENTER"
        cu.align_y = "TOP"
        cu.size = size
        ob = bpy.data.objects.new("label", cu)
        ob.data.materials.append(lm)
        ob.visible_shadow = False
        ob.location = (x, y, z)
        ob.rotation_euler = (math.radians(90 - elev), 0.0, math.radians(180))
        sc.collection.objects.link(ob)
        return ob

    def ortho_camera(sc, cx, zc, elev, scale_, d=120.0):
        cam = bpy.data.cameras.new("cam")
        cam.type = "ORTHO"
        cam.ortho_scale = scale_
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
        return dst

    def render_lineup(entries, path, include=None, spacing=9.6, rz=32.0, elev=24.0, res=None, ortho=None,
                      zc=None, grey=True, label_size=0.8, night=False):
        """Labelled three-quarter line-up (Modern line-up camera). entries = [(bid, "Name\\nRarity")], left to
        right in the image. include = groups to show (None = all; {"Base"} = 0 stars). Writes path (+ _grey)."""
        n = len(entries)
        sc = new_render_scene("render_lineup", res or (max(1200, 620 * n), 1150), night=night)
        xs = [i * spacing * scale() for i in range(n)]
        for i, (bid, text) in enumerate(entries):
            x = xs[n - 1 - i]       # camera looks from +Y: image right = world -X
            tile(sc, x, 0, rz)
            place_copy(sc, bid, x, 0, rz, include)
            label(sc, text, x, 8.6 * scale(), elev, label_size * scale(), z=2.1 * scale())
        cx = (xs[0] + xs[-1]) / 2
        ortho_camera(sc, cx, zc if zc is not None else 5.2 * scale(), elev, ortho or (spacing * n + 2.5) * scale())
        do_render(sc, path)
        if grey:
            greyscale_copy(path, os.path.splitext(path)[0] + "_grey.png")
        return path

    def render_closeups(bids, path, elev=30.0, az=-38.0, dist=26.0, res=(1100, 950), include=None, night=False):
        """one perspective close-up per building, stitched horizontally into path"""
        import numpy as np
        tmp = []
        for bid in bids:
            sc = new_render_scene("render_close", res, night=night)
            tile(sc, 0, 0, 0)
            place_copy(sc, bid, 0, 0, 0, include)
            persp_camera(sc, (0, 0, 2.6 * scale()), dist * scale(), elev, az, lens=50)
            p = os.path.splitext(path)[0] + "_tmp_%s.png" % bid
            do_render(sc, p)
            tmp.append(p)
        arrs = []
        for p in tmp:
            img = bpy.data.images.load(p, check_existing=False)
            iw, ih = img.size
            a = np.empty(iw * ih * 4, dtype=np.float32)
            img.pixels.foreach_get(a)
            arrs.append(a.reshape(ih, iw, 4))
            bpy.data.images.remove(img)
        full = np.concatenate(arrs, axis=1)
        h, w = full.shape[0], full.shape[1]
        out = bpy.data.images.new("hac_stitch_tmp", w, h, alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        for p in tmp:
            os.remove(p)
        return path
