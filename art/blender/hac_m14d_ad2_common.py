"""Hatch a City - M14 Part 4 wave 3 add-on engine for worker AD2 (Cyberpunk + Art Deco).
Contract: docs/M14_PART4_CONTRACT.md 5d; plan: docs/m14/D5_detail_and_motion_two_list.md 1.2, 1.5, 2.3, 3.1, 3.2.
Report: docs/m14/AD2_addon_art_cyberpunk_artdeco.md.

Shared by art/blender/hac_cyberpunk_m14d.py and art/blender/hac_artdeco_m14d.py (each runs in its own process: both
v1 scripts re-point the same shared kit). Nothing here writes outside art/export/<theme>_m14d/, the theme's NEW
studio/<Theme>ManifestM14D.luau, evidence/2026-11-20/m14/AD2/ and AD2_scratch/.

What it does (Blender, headless):
  1. imports the theme's SHIPPED v1 OBJ for each target building (read-only) as the modelling / clearance reference,
  2. builds the add-on objects (rarity mark, detail, moving parts) in the same building space with the shared kit's
     Builder (palette-column UVs of the theme's existing palette, one colour per face),
  3. checks: triangle ceilings, every vertex inside the building's v1 CollisionBox (the v1 manifest bbox) and at or
     below its top (movers: over the swept motion), the mover reach against MC2's declared radius, and the clearance
     of every mover to the building (v1 meshes + static add-ons + the other mover) over 64 phases of its motion
     (D5's 16 phases are every 4th sample) with an exact triangle-triangle distance,
  4. exports OBJ + FBX per building and converts every object to a Roblox .mesh v2.00 (36-byte vertices + UVs),
     writes manifest.json (format hac-addon-m14/1) and the Luau manifest,
  5. renders the evidence sheets.
Plain Python: check() re-reads everything from disk (v1 byte guard, meshes, ceilings, box rule, clearance again with
the same exact distance over D5's 16 phases).
"""
import os, sys, json, math, hashlib, struct

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
FORMAT = "hac-addon-m14/1"
MIN_CLEAR = 0.08
PHASES_BLENDER = 64          # Blender side: 64 samples (D5's 16 are i * 4)
PHASES_CHECK = 16            # plain-Python --check: D5's 16
MARK_SCALE = 2.0      # director's ruling 2026-11-20: every mark at twice D5's size (AD1's recipe x 2)
MARK = {"Legendary": {"height": 0.6 * MARK_SCALE, "allowance": 48, "shape": "orb on a spindle"},
        "Mythic": {"height": 0.8 * MARK_SCALE, "allowance": 80, "shape": "ringed orb"},
        "Celestial": {"height": 1.0 * MARK_SCALE, "allowance": 120, "shape": "star crown"}}
# round 2 (AD2b): the recipe text, Legendary / Mythic word for word as AD1's art/export/suburban_m14d/manifest.json
MARK_SHAPES = {
    "ruling": "director 2026-11-20: marks are built at TWICE D5's size (Legendary 1.2 tall, Mythic 1.6, Celestial "
              "2.0), same shapes, proportions and triangle counts; all numbers below are the x2 values",
    "Legendary": "Orb: UV sphere 6 x 4 (36 tris), radius 0.36 (0.72 wide), centre 0.84 above the roof point, gold; "
                 "spindle = open octagonal cone (8 tris), radius 0.12 at the roof (base buried 0.30) to a point in "
                 "the orb centre, dark metal; 1.20 tall above the roof point; 44 tris (D5 ceiling 48)",
    "Mythic": "Ringed orb: the Legendary orb + spindle with the orb centre 1.24 above the roof point, plus a ring of 6 "
              "segments with a triangular section (36 tris; radius 0.42 to 0.60, so 1.20 wide; 0.088 thick) round "
              "the orb centre tilted 20 degrees about X toward the front, dark metal; 1.60 tall; 80 tris",
    "Celestial": "Star crown (contract 5e ruling 1, AD4's recipe): spindle = open octagonal cone (8 tris), radius 0.12 "
                 "at the roof, base buried 0.30, apex at 1.66, dark metal; orb UV sphere 6 x 4 (36 tris), radius "
                 "0.36, centre 1.00, gold; the Mythic ring (36 tris; radius 0.42 to 0.60, 0.088 thick, 6 segments, "
                 "tilted 20 degrees about X toward the front) round the orb centre, dark metal; star = five-point "
                 "bipyramid (12 verts, 20 tris) facing the front, one point up, centre 1.66, points at radius 0.34, "
                 "inner corners 0.153 (rotated 36 degrees), front and back apexes at +-0.14, gold; 2.00 tall; "
                 "100 tris",
    "colours": "5e ruling 2: orb + star in the theme's gold (Art Deco: the lightest warm yellow of the palette), "
               "spindle + ring in the darkest metal / neutral that contrasts with it; per theme in `mark`",
}
SHEET_SUFFIX = "_r2"         # round 2 (AD2b): new sheets get the suffix; the round-1 sheets are kept
AXES = ("as v1: Roblox axes, studs, +Y up, building front faces -Z, origin = bottom centre of the footprint; vertices "
        "are stored in building space (every Part sits at the v1 parts' identity CFrame); pivot / axis in the same space")
SCRATCH = os.path.join(PROJ, "AD2_scratch")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "AD2")
BASELINE = os.path.join(SCRATCH, "v1_baseline_sha256.json")

try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ====================================================================== plain maths (Blender AND plain Python)
def bl_to_rbx(p):
    return [p[0], p[2], -p[1]]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def motion_angle(motions, phase):
    """rotation angle (radians) of D5 3.1's rotating types at phase 0..1 (w = 2 pi phase); the movers of this batch
    only rotate (spin / turn / swing / flutter)"""
    w = 2 * math.pi * phase
    ang = 0.0
    for kind, v in motions.items():
        if kind == "spin":
            assert float(v).is_integer(), "spin k must be whole"
            ang += 2 * math.pi * v * phase
        elif kind == "turn":
            ang += math.radians(v) * math.sin(w + math.pi / 3)
        elif kind == "swing":
            ang += math.radians(v) * math.sin(w)
        elif kind == "flutter":
            ang += math.radians(v) * (math.sin(w) + 0.3 * math.sin(3 * w + 1.1)) / 1.3
        else:
            raise AssertionError("motion type not used by AD2: %s" % kind)
    return ang


def tip_speed(motions, reach, period):
    """brief G: spin 2 pi k reach / period; flutter reach x amp x (2 pi / period) x 1.12; turn and swing
    reach x amp x 2 pi / period (art units per second)"""
    v = 0.0
    for kind, a in motions.items():
        if kind == "spin":
            v += 2 * math.pi * a * reach / period
        elif kind == "flutter":
            v += reach * math.radians(a) * 2 * math.pi / period * 1.12
        elif kind in ("turn", "swing"):
            v += reach * math.radians(a) * 2 * math.pi / period
    return v


def rotate_about(p, piv, axis, ang):
    """Rodrigues rotation of point p about the line (piv, unit axis) by ang radians"""
    v = _sub(p, piv)
    c, s = math.cos(ang), math.sin(ang)
    k = axis
    r = _add(_add(_mul(v, c), _mul(_cross(k, v), s)), _mul(k, _dot(k, v) * (1 - c)))
    return _add(r, piv)


def axis_dist(p, piv, axis):
    """distance of p from the line through piv along the unit vector axis (5e ruling 7: a mover's `reach`)"""
    v = _sub(p, piv)
    c = _cross(v, axis)
    return math.sqrt(_dot(c, c))


def pose(points, piv, axis, motions, phase):
    ang = motion_angle(motions, phase)
    return [rotate_about(p, piv, axis, ang) for p in points]


# ---------------------------------------------------------------------- exact triangle-triangle distance
def _closest_pt_tri(p, a, b, c):
    """Ericson, Real-Time Collision Detection 5.1.5"""
    ab, ac, ap = _sub(b, a), _sub(c, a), _sub(p, a)
    d1, d2 = _dot(ab, ap), _dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return a
    bp = _sub(p, b)
    d3, d4 = _dot(ab, bp), _dot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return b
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        return _add(a, _mul(ab, d1 / (d1 - d3)))
    cp = _sub(p, c)
    d5, d6 = _dot(ab, cp), _dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return c
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        return _add(a, _mul(ac, d2 / (d2 - d6)))
    va = d3 * d6 - d5 * d4
    if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
        return _add(b, _mul(_sub(c, b), (d4 - d3) / ((d4 - d3) + (d5 - d6))))
    den = 1.0 / (va + vb + vc)
    v, w = vb * den, vc * den
    return _add(a, _add(_mul(ab, v), _mul(ac, w)))


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _seg_seg2(p1, q1, p2, q2):
    """squared distance between segments (Ericson 5.1.9)"""
    d1, d2, r = _sub(q1, p1), _sub(q2, p2), _sub(p1, p2)
    a, e, f = _dot(d1, d1), _dot(d2, d2), _dot(d2, r)
    eps = 1e-12
    if a <= eps and e <= eps:
        return _dot(r, r)
    if a <= eps:
        s, t = 0.0, _clamp(f / e, 0.0, 1.0)
    else:
        c = _dot(d1, r)
        if e <= eps:
            t, s = 0.0, _clamp(-c / a, 0.0, 1.0)
        else:
            b = _dot(d1, d2)
            den = a * e - b * b
            s = _clamp((b * f - c * e) / den, 0.0, 1.0) if den > eps else 0.0
            t = (b * s + f) / e
            if t < 0:
                t, s = 0.0, _clamp(-c / a, 0.0, 1.0)
            elif t > 1:
                t, s = 1.0, _clamp((b - c) / a, 0.0, 1.0)
    c1, c2 = _add(p1, _mul(d1, s)), _add(p2, _mul(d2, t))
    d = _sub(c1, c2)
    return _dot(d, d)


def _seg_hits_tri(p, q, a, b, c):
    """Moeller-Trumbore, segment p..q against triangle abc"""
    d = _sub(q, p)
    e1, e2 = _sub(b, a), _sub(c, a)
    h = _cross(d, e2)
    det = _dot(e1, h)
    if abs(det) < 1e-12:
        return False
    inv = 1.0 / det
    s = _sub(p, a)
    u = inv * _dot(s, h)
    if u < 0 or u > 1:
        return False
    qv = _cross(s, e1)
    v = inv * _dot(d, qv)
    if v < 0 or u + v > 1:
        return False
    t = inv * _dot(e2, qv)
    return 0.0 <= t <= 1.0


def tri_tri_dist(A, B):
    for T, U in ((A, B), (B, A)):
        for i in range(3):
            if _seg_hits_tri(T[i], T[(i + 1) % 3], U[0], U[1], U[2]):
                return 0.0
    best = 1e30
    for T, U in ((A, B), (B, A)):
        for p in T:
            cp = _closest_pt_tri(p, U[0], U[1], U[2])
            d = _sub(p, cp)
            best = min(best, _dot(d, d))
    for i in range(3):
        for j in range(3):
            best = min(best, _seg_seg2(A[i], A[(i + 1) % 3], B[j], B[(j + 1) % 3]))
    return math.sqrt(best)


def _aabb(pts):
    return ([min(p[0] for p in pts), min(p[1] for p in pts), min(p[2] for p in pts)],
            [max(p[0] for p in pts), max(p[1] for p in pts), max(p[2] for p in pts)])


def _aabb_gap(a, b):
    g = 0.0
    for i in range(3):
        d = max(a[0][i] - b[1][i], b[0][i] - a[1][i], 0.0)
        g += d * d
    return math.sqrt(g)


def min_distance(mover_tris, world_tris, start=0.6):
    """exact smallest distance between two triangle sets (lists of 3-tuples of points), AABB-prefiltered;
    returns min(start, true distance)"""
    best = start
    wb = [(t, _aabb(t)) for t in world_tris]
    ma = _aabb([p for t in mover_tris for p in t])
    near = [(t, bb) for t, bb in wb if _aabb_gap(bb, ma) < best]
    for mt in mover_tris:
        mb = _aabb(mt)
        for wt, bb in near:
            if _aabb_gap(mb, bb) >= best:
                continue
            d = tri_tri_dist(mt, wt)
            if d < best:
                best = d
                if best == 0.0:
                    return 0.0
    return best


def swept_clearance(mover_tris, piv, axis, motions, world_tris, phases, other=None):
    """min over phases of the distance mover(phase) <-> world (+ the other mover at every phase of its own motion);
    returns (clearance, phase_of_min, swept_bbox)"""
    pts = [p for t in mover_tris for p in t]
    best, at, lo, hi = 1e9, 0.0, [1e9] * 3, [-1e9] * 3
    other_posed = []
    if other:
        o_tris, o_piv, o_axis, o_motions = other
        for j in range(phases):
            ang = motion_angle(o_motions, j / phases)
            other_posed.append([tuple(rotate_about(p, o_piv, o_axis, ang) for p in t) for t in o_tris])
    for i in range(phases):
        ph = i / phases
        ang = motion_angle(motions, ph)
        posed = [tuple(rotate_about(p, piv, axis, ang) for p in t) for t in mover_tris]
        for p in (q for t in posed for q in t):
            for k in range(3):
                lo[k], hi[k] = min(lo[k], p[k]), max(hi[k], p[k])
        d = min_distance(posed, world_tris, start=min(best, 0.6))
        for ot in other_posed:
            d = min(d, min_distance(posed, ot, start=min(best, d, 0.6)))
        if d < best:
            best, at = d, ph
    return best, at, [lo, hi]


# ---------------------------------------------------------------------- .mesh v2.00 reader (positions + faces)
def read_mesh(path):
    data = open(path, "rb").read()
    assert data[:13] == b"version 2.00\n", path
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P = [struct.unpack_from("<3f", data, 25 + vsize * i) for i in range(nv)]
    off = 25 + vsize * nv
    F = [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]
    return P, F


def mesh_tris(path):
    P, F = read_mesh(path)
    return [(P[a], P[b], P[c]) for a, b, c in F]


# ---------------------------------------------------------------------- v1 byte guard
def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def v1_files(theme):
    Theme = theme[0].upper() + theme[1:]
    lst = []
    for d, _, fs in os.walk(os.path.join(PROJ, "art", "export", theme + "_v1")):
        for f in fs:
            lst.append(os.path.relpath(os.path.join(d, f), PROJ).replace("\\", "/"))
    lst += ["art/blender/hac_%s_v1.py" % theme, "art/blender/hac_%s_v1.blend" % theme,
            "studio/%sManifest.luau" % Theme, "art/blender/hac_suburban_kit.py"]
    return sorted(lst)


def guard_now(theme):
    return {p: sha(os.path.join(PROJ, p)) for p in v1_files(theme)}


def guard_assert(theme, ref, when):
    now = guard_now(theme)
    assert set(now) == set(ref), (when, "v1 file set changed", sorted(set(now) ^ set(ref)))
    bad = [p for p in ref if now[p] != ref[p]]
    assert not bad, (when, "v1 files changed", bad)
    print("[AD2 %s] v1 guard %s: %d files byte-identical to the baseline" % (theme, when, len(ref)))
    return len(ref)


# ====================================================================== Blender side
if IN_BLENDER:

    class Engine:
        """cfg keys: theme, Theme, set, V1 (module), K (kit), gold, metal, ids {bid: rarity}, detail_ceiling {bid: n},
        motion_target {(bid, piece): n}, radius {(bid, piece): r}, names {bid: name}, lineup {elev, rz, zc, spacing},
        declare (fn(engine)), generator"""

        def __init__(self, cfg):
            self.c = cfg
            self.K = cfg["K"]
            self.V1 = cfg["V1"]
            self.pieces = []          # dicts: bid, piece, group, kind, builder, pivot, motions, period, phase, axis
            self.objs = {}            # name -> object
            self.v1man = json.load(open(os.path.join(PROJ, "art", "export", cfg["theme"] + "_v1", "manifest.json"),
                                        encoding="utf-8"))
            self.export = os.path.join(PROJ, "art", "export", cfg["set"])

        # ------------------------------------------------------------------ scene, palette, references
        def setup(self):
            K = self.K
            os.makedirs(SCRATCH, exist_ok=True)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            pal = os.path.join(SCRATCH, "%s_palette_check.png" % self.c["set"])
            K.write_palette(pal)
            v1pal = os.path.join(PROJ, "art", "export", self.c["theme"] + "_v1", self.V1.PALETTE_FILE)
            assert open(pal, "rb").read() == open(v1pal, "rb").read(), "kit palette differs from the shipped v1 PNG"
            self.mats = K.make_materials(K.get_palette_image(pal))
            self.sc = bpy.context.scene
            self.sc.name = "ad2_" + self.c["set"]
            for bid in self.c["ids"]:
                self.import_v1(bid)

        def import_v1(self, bid):
            path = os.path.join(PROJ, "art", "export", self.c["theme"] + "_v1", "obj", bid + ".obj")
            before = set(bpy.data.objects)
            bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
            new = [o for o in bpy.data.objects if o not in before]
            coll = bpy.data.collections.new(bid)
            self.sc.collection.children.link(coll)
            for ob in new:
                for c in list(ob.users_collection):
                    c.objects.unlink(ob)
                coll.objects.link(ob)
                ob.data.transform(ob.matrix_basis)
                ob.matrix_basis = Matrix.Identity(4)
                ob["hac_group"] = ob.name[len(bid) + 1:].split(".")[0]
                ob["hac_rest_loc"] = [0.0, 0.0, 0.0]
                for slot in ob.material_slots:
                    nm = slot.material.name.split(".")[0] if slot.material else ""
                    if nm in self.mats:
                        slot.material = self.mats[nm]
            tris = sum(len(p.vertices) - 2 for o in new for p in o.data.polygons)
            assert tris == self.v1man["buildings"][bid]["tris"], (bid, "v1 OBJ tris", tris)
            coll.hide_render = False
            return coll

        # ------------------------------------------------------------------ declaring pieces
        def piece(self, bid, piece, group, kind="detail"):
            assert group in ("Base", "stage1_lights", "stage2_extras")
            for p in self.pieces:
                assert not (p["bid"] == bid and p["piece"] == piece), (bid, piece)
            b = self.K.Builder("%s_m14_%s" % (bid, piece))
            self.pieces.append(dict(bid=bid, piece=piece, group=group, kind=kind, builder=b, pivot=(0.0, 0.0, 0.0)))
            return b

        def mover(self, bid, piece, pivot, motions, period, phase=0.0, axis=(0.0, 0.0, 1.0)):
            b = self.K.Builder("%s_m14_%s" % (bid, piece), pivot=pivot)
            self.pieces.append(dict(bid=bid, piece=piece, group="Motion", kind="motion", builder=b,
                                    pivot=tuple(pivot), motions=dict(motions), period=period, phase=phase,
                                    axis=tuple(axis)))
            return b

        def mark_colours(self):
            """(orb + star, spindle + ring): round 2 lets a theme set its own mark colours (5e ruling 2)"""
            return self.c.get("mark_gold", self.c["gold"]), self.c.get("mark_metal", self.c["metal"])

        def mark(self, bid, at, embed=None):
            """the rarity mark (D5 2.3) standing on the roof point `at` (Blender design studs); `embed` overrides the
            spindle burial (studs) where a ruling asks for it"""
            rar = self.c["ids"][bid]
            b = self.piece(bid, "Mark", "Base", kind="mark")
            g, m = self.mark_colours()
            mark_shape(b, rar, at, g, m, embed=embed)
            for p in self.pieces:
                if p["builder"] is b:
                    p["at"] = tuple(at)
                    p["embed"] = 0.30 if embed is None else embed
            return b

        def build(self):
            self.c["declare"](self)
            colls = {}
            for p in self.pieces:
                bid = p["bid"]
                if bid not in colls:
                    colls[bid] = bpy.data.collections.new(bid + "__m14")
                    self.sc.collection.children.link(colls[bid])
                b = p["builder"]
                assert b.tris() > 0, (bid, p["piece"])
                ob = b.finish(colls[bid], self.mats)
                ob["hac_group"] = p["group"]
                ob["hac_rest_loc"] = list(ob.location)
                if p["kind"] == "motion":
                    ob["hac_motion"] = json.dumps({"motions": p["motions"], "axis": p["axis"], "pivot": p["pivot"]})
                p["obj"] = ob
                self.objs[ob.name] = ob
            bpy.context.view_layer.update()

        # ------------------------------------------------------------------ geometry access
        @staticmethod
        def tris_of(ob, rbx=True):
            me = ob.data
            me.calc_loop_triangles()
            M = ob.matrix_world
            V = [M @ v.co for v in me.vertices]
            out = []
            for lt in me.loop_triangles:
                t = tuple(tuple(V[i]) for i in lt.vertices)
                out.append(tuple(tuple(bl_to_rbx(p)) for p in t) if rbx else t)
            return out

        def world_tris(self, bid, exclude=None):
            """the building as it stands: v1 objects (all four groups) + this batch's static add-ons (Roblox axes)"""
            out = []
            for ob in bpy.data.collections[bid].objects:
                out += self.tris_of(ob)
            for p in self.pieces:
                if p["bid"] == bid and p["kind"] != "motion" and p["obj"] is not exclude:
                    out += self.tris_of(p["obj"])
            return out

        # ------------------------------------------------------------------ checks
        def check_all(self, phases=PHASES_BLENDER):
            K = self.K
            res = {}
            ok = True
            for bid, rar in self.c["ids"].items():
                vb = self.v1man["buildings"][bid]
                lo, hi = vb["bbox"]
                top = hi[1]
                row = {"rarity": rar, "tris_v1": vb["tris"], "budget": vb["budget"], "bbox_v1": vb["bbox"],
                       "detail": 0, "mark": 0, "motion": 0, "support": 0, "objects": {}}
                world = None
                for p in [q for q in self.pieces if q["bid"] == bid]:
                    ob = p["obj"]
                    t = sum(len(f.vertices) - 2 for f in ob.data.polygons)
                    tr = self.tris_of(ob)
                    pts = [q for x in tr for q in x]
                    o = {"tris": t, "group": p["group"], "kind": p["kind"]}
                    if p["kind"] == "motion":
                        piv = tuple(bl_to_rbx(p["pivot"]))
                        ax = tuple(bl_to_rbx(p["axis"]))
                        if world is None:
                            world = self.world_tris(bid)
                        others = [q for q in self.pieces if q["bid"] == bid and q["kind"] == "motion" and q is not p]
                        other = None
                        if others:
                            q = others[0]
                            other = (self.tris_of(q["obj"]), tuple(bl_to_rbx(q["pivot"])),
                                     tuple(bl_to_rbx(q["axis"])), q["motions"])
                        clr, at, sw = swept_clearance(tr, piv, ax, p["motions"], world, phases, other)
                        reach = max(axis_dist(q, piv, ax) for q in pts)       # 5e ruling 7: from the axis
                        o.update({"pivot": [round(v, 4) for v in piv], "axis": list(ax), "clearance_min": round(clr, 4),
                                  "clearance_phase": at, "swept_bbox": [[round(v, 4) for v in sw[0]],
                                                                         [round(v, 4) for v in sw[1]]],
                                  "reach": round(reach, 3), "radius_mc2": self.c["radius"][(bid, p["piece"])],
                                  "target": self.c["motion_target"][(bid, p["piece"])]})
                        good = (clr >= MIN_CLEAR and reach <= o["radius_mc2"] + 1e-6 and t <= o["target"])
                        blo, bhi = sw
                        row["motion"] += t
                    else:
                        blo, bhi = _aabb(pts)
                        good = True
                        if p["kind"] == "mark":
                            row["mark"] += t
                            a = MARK[rar]
                            mtop = bhi[1]
                            o.update({"at": [round(v, 4) for v in bl_to_rbx(p["at"])], "top": round(mtop, 4),
                                      "height": round(mtop - bl_to_rbx(p["at"])[1], 4), "allowance": a["allowance"]})
                            good = t <= a["allowance"] and abs(o["height"] - a["height"]) < 1e-3
                        elif p["kind"] == "support":
                            row["support"] += t
                        else:
                            row["detail"] += t
                    inside = all(lo[k] - 1e-4 <= blo[k] and bhi[k] <= hi[k] + 1e-4 for k in range(3)) \
                        and bhi[1] <= top + 1e-4
                    o["bbox"] = [[round(v, 4) for v in blo], [round(v, 4) for v in bhi]]
                    o["inside_box"] = inside
                    o["ok"] = good and inside
                    ok = ok and o["ok"]
                    row["objects"][p["piece"]] = o
                ceil = self.c["detail_ceiling"].get(bid)
                row["detail_ceiling"] = ceil
                if ceil is not None:
                    ok = ok and row["detail"] <= ceil
                elif row["detail"]:
                    ok = False
                row["tris_total"] = vb["tris"] + row["detail"] + row["mark"] + row["motion"] + row["support"]
                res[bid] = row
                print("[AD2 %s] %-20s %-9s v1 %4d  detail %3d/%s  mark %3d  motion %3d  support %2d" % (
                    self.c["theme"], bid, rar, vb["tris"], row["detail"], ceil, row["mark"], row["motion"],
                    row["support"]))
                for nm, o in row["objects"].items():
                    extra = ""
                    if o["kind"] == "motion":
                        extra = "clear %.3f @%.3f reach %.3f/%.2f target %d" % (
                            o["clearance_min"], o["clearance_phase"], o["reach"], o["radius_mc2"], o["target"])
                    if o["kind"] == "mark":
                        extra = "at %s top %.3f height %.3f" % (o["at"], o["top"], o["height"])
                    print("      %-14s %-13s %-7s tris %4d box %s %s %s" % (nm, o["group"], o["kind"], o["tris"],
                                                                        "in" if o["inside_box"] else "OUT", extra,
                                                                        "OK" if o["ok"] else "FAIL"))
            return res, ok

        def mark_gap(self, bid):
            """smallest distance from the mark to the building, ignoring the contact patch under the spindle"""
            p = [q for q in self.pieces if q["bid"] == bid and q["kind"] == "mark"][0]
            tr = self.tris_of(p["obj"])
            atz = bl_to_rbx(p["at"])[1]
            upper = [t for t in tr if min(q[1] for q in t) > atz + 0.3]
            return min_distance(upper, self.world_tris(bid, exclude=p["obj"]), start=0.5)

        # ------------------------------------------------------------------ export
        def export_all(self):
            K = self.K
            objdir, fbxdir, rbx = (os.path.join(self.export, d) for d in ("obj", "fbx", "rbxmesh"))
            for d in (objdir, fbxdir, rbx):
                os.makedirs(d, exist_ok=True)
            for d in (objdir, fbxdir, rbx):
                for f in os.listdir(d):
                    os.remove(os.path.join(d, f))
            vl = self.sc.view_layers[0]
            win = bpy.context.window
            if win:
                win.scene = self.sc
            for bid in self.c["ids"]:
                objs = [p["obj"] for p in self.pieces if p["bid"] == bid]
                for ob in self.sc.objects:
                    ob.select_set(False, view_layer=vl)
                for ob in objs:
                    ob.select_set(True, view_layer=vl)
                vl.objects.active = objs[0]
                bpy.ops.wm.obj_export(filepath=os.path.join(objdir, bid + "_m14d.obj"), export_selected_objects=True,
                                      export_animation=False, apply_modifiers=True, export_uv=True,
                                      export_normals=True, export_colors=False, export_materials=True,
                                      export_triangulated_mesh=True, export_object_groups=False,
                                      export_material_groups=False, export_vertex_groups=False,
                                      export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y",
                                      global_scale=1.0, path_mode="STRIP")
                bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, bid + "_m14d.fbx"), use_selection=True,
                                         object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                         mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP",
                                         add_leaf_bones=False)
                for ob in objs:
                    ob.select_set(False, view_layer=vl)

        def convert(self, checks):
            """OBJ -> .mesh v2.00 per object, self-checked; then manifest.json + the Luau manifest"""
            K = self.K
            sys.path.insert(0, os.path.join(PROJ, "tools"))
            import obj_to_rbxmesh as base
            ncols = K.COLS
            rbx = os.path.join(self.export, "rbxmesh")
            man = {
                "format": FORMAT, "set": self.c["set"], "theme": self.c["theme"],
                "mesh_id_prefix": "rbxasset://HAC/%s/" % self.c["set"],
                "generator": "%s + art/blender/hac_m14d_ad2_common.py + %s (v1 read-only) + "
                             "art/blender/hac_suburban_kit.py (read-only, re-pointed) (Blender %s)" % (
                                 self.c["generator"], "art/blender/hac_%s_v1.py" % self.c["theme"],
                                 bpy.app.version_string),
                "axes": AXES, "vertex_size": 36,
                "texture": "none in this set: the recipe gives every textured add-on the template's own Base "
                           "TextureId (UVs address the columns of the shipped %s_v1 palette %s; snow swap safe)" % (
                               self.c["theme"], self.V1.PALETTE_FILE),
                "uv_palette": "art/export/%s_v1/%s" % (self.c["theme"], self.V1.PALETTE_FILE),
                "copy": "art/export/%s/rbxmesh/*.mesh into <Studio content>/HAC/%s/ (tools/install_content.py)" % (
                    self.c["set"], self.c["set"]),
                "groups": "Base / stage1_lights / stage2_extras = extra Parts M14_<piece> in that existing group "
                          "Model; Motion = one Part <piece> in the NEW child Model Motion (pivot -> PivotOffset)",
                "clearance": "exact triangle-triangle distance of each Motion part to the v1 Base + stage meshes, "
                             "this set's static add-ons and the building's other Motion part, at %d phases of its "
                             "motion (D5's 16 phases are every 4th); must be >= %.2f" % (PHASES_BLENDER, MIN_CLEAR),
                "mark": {r: dict(v, colours=list(self.mark_colours())) for r, v in MARK.items()},
                "markShapes": MARK_SHAPES,
                "exceptions": self.c.get("exceptions", {}),
                "order": list(self.c["ids"]),
                "buildings": {},
            }
            n = 0
            for bid in self.c["ids"]:
                objects, mats, V, T, N = base.read_obj(os.path.join(self.export, "obj", bid + "_m14d.obj"))
                by = {nm: f for nm, f in objects if f}
                row = checks[bid]
                e = {"name": self.c["names"][bid], "rarity": row["rarity"], "budget": row["budget"],
                     "tris_v1": row["tris_v1"], "tris_detail": row["detail"], "tris_detail_ceiling": row["detail_ceiling"],
                     "tris_mark": row["mark"], "tris_motion": row["motion"], "tris_motion_support": row["support"],
                     "tris_total": row["tris_total"], "collision_box": row["bbox_v1"], "objects": {}}
                for p in [q for q in self.pieces if q["bid"] == bid]:
                    oname = p["obj"].name
                    faces = by[oname]
                    verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
                    fname = oname + ".mesh"
                    assert not fname.endswith("_Base.mesh")
                    path = os.path.join(rbx, fname)
                    base.write_mesh(path, verts, tris, color=False)
                    info = base.check_mesh(path)
                    assert info["vertex_size"] == 36 and info["faces"] == sum(len(c) - 2 for c, _ in faces)
                    assert K.signed_volume(path) > 0, (fname, "winding")
                    uvs, rf = K.read_mesh_uvs(path)
                    cols = sorted({m for _, m in faces})
                    assert {int(uvs[i][0] * ncols) for f in rf for i in f} == {K.PIDX[c] for c in cols}, fname
                    emissive = all(c in K.EMISSIVE for c in cols)
                    assert emissive or not any(c in K.EMISSIVE for c in cols), (fname, "mixed emissive")
                    assert not emissive or len(cols) == 1, (fname, "emissive object must be one colour")
                    assert emissive == (p["group"] == "stage1_lights" or (p["group"] == "Motion" and emissive))
                    golds = (self.mark_colours()[0],) if p["kind"] == "mark" else (self.c["gold"],)
                    c0 = cols[0] if emissive else ([c for c in cols if c in golds] or cols)[0]
                    hx = K.PALETTE[K.PIDX[c0]][1]
                    o = row["objects"][p["piece"]]
                    ent = {"mesh": fname, "group": p["group"], "piece": p["piece"], "kind": p["kind"],
                           "part": p["piece"] if p["group"] == "Motion" else "M14_" + p["piece"],
                           "tris": info["faces"], "verts": info["verts"], "bbox": [info["bbox_min"], info["bbox_max"]],
                           "size": info["size"], "pivot": [round(v, 4) + 0.0 for v in bl_to_rbx(p["pivot"])],
                           "emissive": emissive, "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)],
                           "colours": cols, "starStage": None}
                    if p["kind"] == "mark":
                        ent.update({"at": o["at"], "top": o["top"], "height": o["height"],
                                    "allowance": o["allowance"], "shape": MARK[row["rarity"]]["shape"],
                                    "spindle_buried": p["embed"]})
                    if p["group"] == "Motion":
                        ent.update({"axis": o["axis"], "motion": p["motions"], "period": p["period"],
                                    "phaseShift": p["phase"], "swept_bbox": o["swept_bbox"],
                                    "clearance_min": o["clearance_min"], "clearance_phase": o["clearance_phase"],
                                    "reach": o["reach"], "radius_mc2": o["radius_mc2"], "MotionPart": p["piece"],
                                    "tip_speed": round(tip_speed(p["motions"], o["reach"], p["period"]), 3)})
                    e["objects"][oname] = ent
                    n += 1
                man["buildings"][bid] = e
            files = sorted(f for f in os.listdir(rbx) if f.endswith(".mesh"))
            assert len(files) == n and not any(f.endswith("_Base.mesh") for f in files), files
            with open(os.path.join(self.export, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(man, indent=1) + "\n")
            compact = json.dumps(man, separators=(",", ":"))
            assert "]==]" not in compact
            with open(self.c["luau"], "w", encoding="utf-8", newline="\n") as fh:
                fh.write("-- Generated by %s (mode all) from art/export/%s/manifest.json. Do not hand-edit.\n" % (
                    self.c["generator"], self.c["set"]))
                fh.write("return [==[" + compact + "]==]\n")
            print("[AD2 %s] wrote %d .mesh files + manifest.json + %s" % (self.c["theme"], n,
                                                                         os.path.basename(self.c["luau"])))
            return man

        # ------------------------------------------------------------------ renders
        def place(self, sc, bid, x, y, rz, include=None, after=True, phase=0.0):
            emp = bpy.data.objects.new("inst_" + bid, None)
            emp.location = (x, y, 0)
            emp.rotation_euler = (0, 0, math.radians(rz))
            sc.collection.objects.link(emp)
            colls = [bid] + ([bid + "__m14"] if after and (bid + "__m14") in bpy.data.collections else [])
            for cn in colls:
                for ob in bpy.data.collections[cn].objects:
                    if include and ob["hac_group"] not in include and not (
                            ob["hac_group"] == "Motion" and "Motion" in include):
                        continue
                    c = ob.copy()
                    c.location = Vector(ob.get("hac_rest_loc", ob.location))
                    c.rotation_mode = "XYZ"
                    c.rotation_euler = (0, 0, 0)
                    c.scale = (1, 1, 1)
                    if "hac_motion" in ob:
                        mm = json.loads(ob["hac_motion"])
                        ang = motion_angle(mm["motions"], phase)
                        R = Matrix.Rotation(ang, 4, Vector(mm["axis"]))
                        c.matrix_basis = Matrix.Translation(Vector(mm["pivot"])) @ R
                    c.parent = emp
                    sc.collection.objects.link(c)
            return emp

        def stitch(self, paths, out_path, vertical=False):
            import numpy as np
            arrs = []
            for p in paths:
                img = bpy.data.images.load(p, check_existing=False)
                a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
                img.pixels.foreach_get(a)
                arrs.append(a.reshape(img.size[1], img.size[0], 4))
                bpy.data.images.remove(img)
                os.remove(p)
            full = np.concatenate(arrs[::-1], axis=0) if vertical else np.concatenate(arrs, axis=1)
            out = bpy.data.images.new("ad2_stitch", full.shape[1], full.shape[0], alpha=False)
            out.pixels.foreach_set(full.ravel())
            out.filepath_raw = out_path
            out.file_format = "PNG"
            out.save()
            bpy.data.images.remove(out)
            return out_path

        def shot(self, path, bid, target, dist, elev, az, res=(800, 800), night=False, after=True, phase=0.0,
                 lens=50, include=None):
            K = self.K
            sc = K.new_render_scene("ad2_shot", res, night=night)
            K.tile(sc, 0, 0, 0)
            self.place(sc, bid, 0, 0, 0, include=include, after=after, phase=phase)
            K.persp_camera(sc, target, dist, elev, az, lens=lens)
            K.do_render(sc, path)
            bpy.data.scenes.remove(sc)
            return path

        def lineup(self, path, after, night=False):
            K = self.K
            L = self.c["lineup"]
            ids = list(self.c["ids"])
            n = len(ids)
            sp = L["spacing"]
            sc = K.new_render_scene("ad2_lineup", (L["res"][0], L["res"][1]), night=night)
            xs = [i * sp for i in range(n)]
            for i, bid in enumerate(ids):
                x = xs[n - 1 - i]
                K.tile(sc, x, 0, L["rz"])
                self.place(sc, bid, x, 0, L["rz"], after=after)
                K.label(sc, "%s\n%s %s" % (self.c["names"][bid], self.c["ids"][bid], "after" if after else "before"),
                        x, 8.4, L["elev"], 0.72, z=2.1)
            K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, L["zc"], L["elev"], sp * n + 1.5)
            K.do_render(sc, path)
            bpy.data.scenes.remove(sc)
            return path

        def renders(self, which=("lineup", "marks", "movers", "detail")):
            """round 2: every sheet is written with SHEET_SUFFIX (the round-1 sheets stay); phase sheets only for the
            movers listed in cfg `changed_movers`, phases 0 / 0.25 / 0.5 / 0.75 (labels: AD2b_scratch/label_r2.py)"""
            os.makedirs(EVID, exist_ok=True)
            th = self.c["theme"]
            sx = SHEET_SUFFIX
            out = {}
            if "lineup" in which:
                for night in (False, True):
                    tag = "night" if night else "day"
                    a = self.lineup(os.path.join(EVID, "tmp_a.png"), after=False, night=night)
                    b = self.lineup(os.path.join(EVID, "tmp_b.png"), after=True, night=night)
                    out["lineup_" + tag] = self.stitch(
                        [a, b], os.path.join(EVID, "AD2_%s_lineup_%s%s.png" % (th, tag, sx)), vertical=True)
            if "marks" in which:
                tmp = []
                for i, bid in enumerate(self.c["ids"]):
                    p = [q for q in self.pieces if q["bid"] == bid and q["kind"] == "mark"][0]
                    h = MARK[self.c["ids"][bid]]["height"]
                    at = Vector(p["at"]) + Vector((0, 0, h * 0.45))
                    tmp.append(self.shot(os.path.join(EVID, "tmp_m%d.png" % i), bid, at, 9.0 + h * 3, 28.0, -32.0,
                                         res=(760, 760)))
                out["marks"] = self.stitch(tmp, os.path.join(EVID, "AD2_%s_marks_close%s.png" % (th, sx)))
            if "movers" in which:
                changed = set(self.c.get("changed_movers", ()))
                for p in [q for q in self.pieces if q["kind"] == "motion" and (q["bid"], q["piece"]) in changed]:
                    r = self.c["radius"][(p["bid"], p["piece"])]
                    for night in (False, True):
                        tmp = []
                        for k, ph in enumerate((0.0, 0.25, 0.5, 0.75)):
                            tmp.append(self.shot(os.path.join(EVID, "tmp_v%d.png" % k), p["bid"], p["pivot"],
                                                 3.5 + r * 5.0, 26.0, -32.0, res=(720, 720), phase=ph, night=night))
                        out["mover_%s_%s" % (p["piece"], night)] = self.stitch(
                            tmp, os.path.join(EVID, "AD2_%s_%s_%s_phases%s%s.png" % (
                                th, p["bid"], p["piece"], "_night" if night else "", sx)))
            if "detail" in which:
                for bid in self.c["detail_ceiling"]:
                    h = self.v1man["buildings"][bid]["bbox"][1][1]
                    tgt = (0, 0, h * 0.46)
                    d = 6.0 + h * 1.35
                    tmp = []
                    k = 0
                    for az, night, after in ((-34.0, False, False), (-34.0, False, True), (146.0, False, False),
                                             (146.0, False, True), (-34.0, True, True), (146.0, True, True)):
                        tmp.append(self.shot(os.path.join(EVID, "tmp_d%d.png" % k), bid, tgt, d, 24.0, az,
                                             res=(720, 960), night=night, after=after))
                        k += 1
                    out["detail_" + bid] = self.stitch(tmp, os.path.join(EVID, "AD2_%s_%s_detail%s.png" % (
                        th, bid, sx)))
            return out

    # ================================================================== shape helpers (all closed shells unless noted)
    def spindle(b, x, y, z0, z1, zeq, hw, mat):
        """square bipyramid (8 tris), equator corners rotated 45 degrees"""
        bm = b.bm
        lo = bm.verts.new((x, y, z0))
        hi = bm.verts.new((x, y, z1))
        eq = [bm.verts.new((x + hw * math.cos(math.radians(45 + 90 * i)), y + hw * math.sin(math.radians(45 + 90 * i)),
                            zeq)) for i in range(4)]
        for i in range(4):
            j = (i + 1) % 4
            b._face((eq[i], eq[j], hi), mat)
            b._face((eq[j], eq[i], lo), mat)

    def band_ring(b, c, r_in, r_out, t, n, mat, R=None):
        """thin flat ring: top and bottom annulus surfaces only (2 x n quads = 4n tris), rims open; the faces keep
        their outward normals (finish() does not recalc them)"""
        R = R if R is not None else Matrix.Identity(3)
        C = Vector(c)
        bm = b.bm

        def P(r, a, z):
            return C + R @ Vector((r * math.cos(a), r * math.sin(a), z))
        for z, up in ((t / 2, True), (-t / 2, False)):
            o = [bm.verts.new(P(r_out, 2 * math.pi * i / n, z)) for i in range(n)]
            ii = [bm.verts.new(P(r_in, 2 * math.pi * i / n, z)) for i in range(n)]
            for i in range(n):
                j = (i + 1) % n
                vs = (o[i], o[j], ii[j], ii[i]) if up else (ii[i], ii[j], o[j], o[i])
                f = b._face(vs, mat)
                f[b.keep] = 1

    def tri_ring(b, c, r_in, r_out, h, n, mat, R=None, rot=0.0):
        """closed ring, triangular cross-section (inner edge, outer top, outer bottom): 6n tris"""
        R = R if R is not None else Matrix.Identity(3)
        C = Vector(c)
        bm = b.bm
        rings = []
        for r, z in ((r_in, 0.0), (r_out, h / 2), (r_out, -h / 2)):
            rings.append([bm.verts.new(C + R @ Vector((r * math.cos(math.radians(rot) + 2 * math.pi * i / n),
                                                        r * math.sin(math.radians(rot) + 2 * math.pi * i / n), z)))
                          for i in range(n)])
        for i in range(n):
            j = (i + 1) % n
            for a, bb in ((0, 1), (1, 2), (2, 0)):
                b._face((rings[a][i], rings[a][j], rings[bb][j], rings[bb][i]), mat)

    def quad_ring(b, c, r_in, r_out, h, n, mat, rot=0.0):
        """closed ring, rectangular cross-section: 8n tris"""
        bm = b.bm
        C = Vector(c)
        rings = []
        for r, z in ((r_in, -h / 2), (r_out, -h / 2), (r_out, h / 2), (r_in, h / 2)):
            rings.append([bm.verts.new(C + Vector((r * math.cos(math.radians(rot) + 2 * math.pi * i / n),
                                                   r * math.sin(math.radians(rot) + 2 * math.pi * i / n), z)))
                          for i in range(n)])
        for i in range(n):
            j = (i + 1) % n
            for a in range(4):
                bb = (a + 1) % 4
                b._face((rings[a][i], rings[a][j], rings[bb][j], rings[bb][i]), mat)

    def star_bipyramid(b, c, r, inner, depth, mat, R=None):
        """3D five-point star: 10 outline points in the plane facing +Y (front) + a front and a back apex: 20 tris"""
        R = R if R is not None else Matrix.Identity(3)
        C = Vector(c)
        bm = b.bm
        ring = []
        for i in range(10):
            a = math.radians(90 + 36 * i)
            rr = r if i % 2 == 0 else r * inner
            ring.append(bm.verts.new(C + R @ Vector((rr * math.cos(a), 0.0, rr * math.sin(a)))))
        f = bm.verts.new(C + R @ Vector((0.0, depth, 0.0)))
        k = bm.verts.new(C + R @ Vector((0.0, -depth, 0.0)))
        for i in range(10):
            j = (i + 1) % 10
            b._face((ring[i], ring[j], f), mat)
            b._face((ring[j], ring[i], k), mat)

    def octa(b, c, r, mat, sz=(1.0, 1.0, 1.0), R=None):
        """octahedron bead (8 tris)"""
        R = R if R is not None else Matrix.Identity(3)
        C = Vector(c)
        bm = b.bm
        ax = [bm.verts.new(C + R @ Vector(v)) for v in ((r * sz[0], 0, 0), (0, r * sz[1], 0), (-r * sz[0], 0, 0),
                                                         (0, -r * sz[1], 0))]
        top = bm.verts.new(C + R @ Vector((0, 0, r * sz[2])))
        bot = bm.verts.new(C + R @ Vector((0, 0, -r * sz[2])))
        for i in range(4):
            j = (i + 1) % 4
            b._face((ax[i], ax[j], top), mat)
            b._face((ax[j], ax[i], bot), mat)

    def tetra_spike(b, base_c, out_dir, up, length, w, mat):
        """3-sided pyramid spike (4 tris): a triangle base at base_c across `up`, apex at base_c + out_dir * length"""
        d = Vector(out_dir).normalized()
        u = Vector(up).normalized()
        s = d.cross(u).normalized()
        C = Vector(base_c)
        bm = b.bm
        vs = [bm.verts.new(C + u * w), bm.verts.new(C - u * w * 0.5 + s * w * 0.87),
              bm.verts.new(C - u * w * 0.5 - s * w * 0.87)]
        ap = bm.verts.new(C + d * length)
        b._face((vs[0], vs[2], vs[1]), mat)
        for i in range(3):
            b._face((vs[i], vs[(i + 1) % 3], ap), mat)

    def lathe(b, c, prof, sides, mats, rot=0.0):
        """closed solid of revolution about Z through c; prof = [(r, z)] bottom to top (r > 0); mats[i] colours
        band i (between profile points i and i+1); flat caps"""
        bm = b.bm
        C = Vector(c)
        rings = [[bm.verts.new(C + Vector((r * math.cos(math.radians(rot) + 2 * math.pi * i / sides),
                                           r * math.sin(math.radians(rot) + 2 * math.pi * i / sides), z)))
                  for i in range(sides)] for r, z in prof]
        b._face(list(reversed(rings[0])), mats[0])
        b._face(rings[-1], mats[-1])
        for k in range(len(rings) - 1):
            for i in range(sides):
                j = (i + 1) % sides
                b._face((rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]), mats[min(k, len(mats) - 1)])

    def mark_shape(b, rarity, at, gold, metal, scale=MARK_SCALE, embed=None):
        """THE rarity mark: worker AD1's recipe (art/blender/hac_suburban_m14d.py `mark`, manifest `markShapes`),
        at the director's x2 size; `at` = roof point under it (design studs). Numbers below are D5 size x `scale`.
        Legendary  orb on a spindle: open octagonal cone spindle (8; radius 0.06 at the roof, base buried 0.15, to a
                   point in the orb centre) + 6 x 4 UV-sphere orb radius 0.18 (36), centre H - 0.18   = 44 tris, H 0.6
        Mythic     ringed orb: the same orb + spindle + a 6-segment ring with a triangular section (36; radius
                   0.21 to 0.30, 0.044 thick) round the orb centre, tilted 20 degrees about X       = 80 tris, H 0.8
        Celestial  ONE star crown (contract 5e ruling 1, AD4's recipe; round 2): orb (centre 0.50) + the Mythic
                   ring round it + a 3D five-point star (bipyramid, 20; radius 0.17, inner 0.45 x = 0.0765, apexes
                   +-0.07, facing front, one point up) above it, centre 0.83 + the spindle running up into the star
                   = 100 tris, H 1.0  (x2: orb centre 1.00, star centre 1.66, radius 0.34, inner 0.153, +-0.14)
        Colours: orb + star = the theme's gold (Art Deco round 2: the lightest warm yellow), spindle + ring = the
        theme's darkest metal (5e ruling 2). `embed` (studs, x2 units) overrides the 0.30 spindle burial where a
        ruling asks for it (ad_crown_tower, 5e ruling 5)."""
        s = scale
        x, y, z = at
        H, r = MARK[rarity]["height"], 0.18 * s
        embed = 0.15 * s if embed is None else embed
        zc = z + H - r if rarity != "Celestial" else z + 0.50 * s
        ztop_spindle = zc if rarity != "Celestial" else z + 0.83 * s
        bm = b.bm
        ring = [bm.verts.new((x + 0.06 * s * math.cos(2 * math.pi * i / 8), y + 0.06 * s * math.sin(2 * math.pi * i / 8),
                              z - embed)) for i in range(8)]
        apex = bm.verts.new((x, y, ztop_spindle))
        for i in range(8):
            f = b._face((ring[i], ring[(i + 1) % 8], apex), metal)
            f[b.keep] = 1                              # open cone: keep the outward creation winding
        b.sphere((x, y, zc), r, gold, u=6, vseg=4)
        if rarity in ("Mythic", "Celestial"):
            R = Matrix.Rotation(math.radians(20), 3, "X")
            C = Vector((x, y, zc))
            secs = []
            for i in range(6):
                a = 2 * math.pi * i / 6
                rad = Vector((math.cos(a), math.sin(a), 0))
                pts = [rad * 0.30 * s, rad * 0.21 * s + Vector((0, 0, 0.022 * s)),
                       rad * 0.21 * s - Vector((0, 0, 0.022 * s))]
                secs.append([bm.verts.new(C + R @ q) for q in pts])
            for i in range(6):
                A, B = secs[i], secs[(i + 1) % 6]
                for k in range(3):
                    b._face((A[k], B[k], B[(k + 1) % 3], A[(k + 1) % 3]), metal)
        if rarity == "Celestial":
            star_bipyramid(b, (x, y, z + 0.83 * s), 0.17 * s, 0.45, 0.07 * s, gold)


# ====================================================================== plain-Python check (re-reads from disk)
def check(theme, set_name, luau, ids, detail_ceiling, motion_target, radius, K):
    print("[AD2 %s] --check" % theme)
    guard_path = os.path.join(PROJ, "art", "export", set_name, "v1_guard_sha256.json")
    ref = json.load(open(guard_path, encoding="utf-8"))
    guard_assert(theme, ref, "check")
    base_ref = json.load(open(BASELINE, encoding="utf-8"))[theme]
    assert ref == base_ref, "the guard in the export folder differs from the pre-work baseline"
    exp = os.path.join(PROJ, "art", "export", set_name)
    man = json.load(open(os.path.join(exp, "manifest.json"), encoding="utf-8"))
    luau_txt = open(luau, encoding="utf-8").read()
    assert json.loads(luau_txt[luau_txt.index("[==[") + 4: luau_txt.rindex("]==]")]) == man, "Luau out of sync"
    assert man["format"] == FORMAT and man["set"] == set_name and man["theme"] == theme
    assert man["markShapes"] == MARK_SHAPES and isinstance(man["exceptions"], dict), "markShapes / exceptions (5e 4)"
    assert list(man["buildings"]) == list(ids), "ids"
    v1 = json.load(open(os.path.join(PROJ, "art", "export", theme + "_v1", "manifest.json"), encoding="utf-8"))
    rbx = os.path.join(exp, "rbxmesh")
    files = sorted(f for f in os.listdir(rbx))
    assert not any(f.endswith("_Base.mesh") for f in files), "a file ends in _Base.mesh"
    listed = sorted(o["mesh"] for b in man["buildings"].values() for o in b["objects"].values())
    assert files == listed, (files, listed)
    sys.path.insert(0, os.path.join(PROJ, "tools"))
    import obj_to_rbxmesh as base
    n = 0
    for bid, b in man["buildings"].items():
        vb = v1["buildings"][bid]
        lo, hi = vb["bbox"]
        assert b["rarity"] == ids[bid] == vb["rarity"] and b["collision_box"] == vb["bbox"], bid
        world = []
        for o in vb["objects"].values():
            world += mesh_tris(os.path.join(PROJ, "art", "export", theme + "_v1", "rbxmesh", o["mesh"]))
        sums = {"detail": 0, "mark": 0, "motion": 0, "support": 0}
        movers = []
        for oname, o in b["objects"].items():
            p = os.path.join(rbx, o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, oname
            assert K.signed_volume(p) > 0, oname
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {K.PIDX[c] for c in o["colours"]}, oname
            assert o["emissive"] == all(c in K.EMISSIVE for c in o["colours"]), oname
            tr = mesh_tris(p)
            pts = [q for t in tr for q in t]
            sums[o["kind"]] += o["tris"]
            if o["group"] == "Motion":
                movers.append((oname, o, tr))
                ang_pts = []
                for i in range(64):
                    ang_pts += pose(pts, tuple(o["pivot"]), tuple(o["axis"]), o["motion"], i / 64)
                blo, bhi = _aabb(ang_pts)
                reach = max(axis_dist(q, tuple(o["pivot"]), tuple(o["axis"])) for q in pts)
                assert abs(reach - o["reach"]) < 2e-3, (oname, "reach differs from the manifest", reach, o["reach"])
                assert reach <= radius[(bid, o["piece"])] + 1e-4, (oname, "reach", reach)
                assert abs(o["tip_speed"] - tip_speed(o["motion"], o["reach"], o["period"])) < 2e-3, oname
                assert o["tris"] <= motion_target[(bid, o["piece"])], (oname, "tris")
            else:
                blo, bhi = _aabb(pts)
                world += tr
                if o["kind"] == "mark":
                    a = MARK[b["rarity"]]
                    assert o["tris"] <= a["allowance"], (oname, "mark allowance")
                    assert abs((bhi[1] - o["at"][1]) - a["height"]) < 2e-3, (oname, "mark height")
            for k in range(3):
                assert lo[k] - 1e-3 <= blo[k] and bhi[k] <= hi[k] + 1e-3, (oname, "outside the CollisionBox", k)
            assert bhi[1] <= hi[1] + 1e-3, (oname, "above the building top")
            n += 1
        ceil = detail_ceiling.get(bid)
        assert (sums["detail"] == 0) if ceil is None else (sums["detail"] <= ceil), (bid, "detail ceiling")
        assert sums["detail"] == b["tris_detail"] and sums["mark"] == b["tris_mark"] and \
            sums["motion"] == b["tris_motion"], bid
        line = "  %-20s %-9s detail %3d/%s mark %3d motion %3d" % (bid, b["rarity"], sums["detail"], ceil,
                                                                  sums["mark"], sums["motion"])
        for oname, o, tr in movers:
            others = [m for m in movers if m[0] != oname]
            other = None
            if others:
                q = others[0][1]
                other = (others[0][2], tuple(q["pivot"]), tuple(q["axis"]), q["motion"])
            clr, at, _ = swept_clearance(tr, tuple(o["pivot"]), tuple(o["axis"]), o["motion"], world, PHASES_CHECK,
                                         other)
            assert clr >= MIN_CLEAR, (oname, "clearance", clr)
            assert abs(clr - o["clearance_min"]) < 1e-3 or clr >= o["clearance_min"], (oname, clr, o["clearance_min"])
            line += "  %s clear %.3f (16 phases; manifest %.3f at 64) reach %.3f period %g tip %.3f" % (
                o["piece"], clr, o["clearance_min"], o["reach"], o["period"], o["tip_speed"])
        print(line)
    print("[AD2 %s] check OK: %d add-on meshes, v1 untouched, ceilings, box rule, clearance >= %.2f, Luau in sync"
          % (theme, n, MIN_CLEAR))
    return n
