"""Hatch a City - M14 Part 4 wave 3 ADD-ON art for the shipped Void buildings (worker AD5).
Report: docs/m14/AD5_addon_art_void_christmas.md. Plan: docs/m14/D5_detail_and_motion_two_list.md (1.2, 1.5, 2.3, 3.1,
3.2), fixed by docs/M14_PART4_CONTRACT.md section 5d.

What it makes (ONLY add-ons; no shipped mesh, palette or manifest is ever written):
  * the rarity mark `M14_Mark` (group Base) on the 7 Void buildings on sale (3 Legendary orbs, 2 Mythic ringed orbs,
    2 Celestial star crowns), shapes and sizes of D5 2.3, colours vd_gold (orb, star) / vd_iron (ring, spindle;
    round 2, contract 5e ruling 2; round 1 used vd_brass);
  * the layer-two moving parts (group Motion, pivot + axis in the manifest) of D5 3.2:
      void_orrery_tower          Planet     spin k 1 about Y (33 s)  a pink fifth planet with a moon on a fine arm (1.5x)
      void_nebula_conservatory   CometVane  turn A 30 about Y (11 s) a comet vane round the spire over the teal lantern
      void_eclipse_observatory   Moon       spin k 1 about Y (36 s)  a violet moon (2x, + a twinkle star) round the tripod
                                 CometVane  turn A 30 about Y (11 s) a comet vane under the star of the right turret
      void_constellation_palace  Comet      spin k 1 about Y (24 s)  a comet circling the great spire (1.5x)
                                 Crescent   bob B 0.30 (6 s)          a crescent moon beside the lowest corner spire
  (round 2, AD5b: numbers above; both vanes carry a collar round their pole; contract 5e rulings 1 to 4, 7 to 11)

The shipped buildings are read from their exported .mesh files (art/export/void_v1, void_v2: read only) and used
as the modelling reference, for the box / top rules and for the clearance of every mover (16 phases of its motion,
exact triangle-triangle distance, >= 0.08 studs). Add-on UVs point at the columns of the palette the template's Base
already uses (void_v1 / void_v2 legendary / void_v2 high palettes differ in column order), so the import recipe can
reuse the Base TextureId (D5 1.2) and no palette file is written.

Run HEADLESS only (no Blender MCP, no Studio):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --background --factory-startup \\
      --python art/blender/hac_void_m14d.py -- <mode>
Modes: stats    build the add-ons, print tris / positions (no files)
       export   build, OBJ + FBX + .mesh + manifest.json + studio/VoidManifestM14D.luau, then the full check
       renders  build + evidence renders (needs nothing exported)
       all      export + renders
Plain Python 3 (stdlib only):
  python art/blender/hac_void_m14d.py --check
      shipped Void files byte-identical to the recorded hashes, every .mesh re-read (faces, vertex size, winding,
      UV columns = the building palette), no inside-out closed shell, no file ending in _Base.mesh, triangle ceilings,
      box rule (inside the CollisionBox, marks at or below the building top), clearance >= 0.08 over 16 phases
      recomputed from the .mesh files, swept boxes, tip speed, Luau in sync.

The engine part (everything above CONFIG) is shared with art/blender/hac_christmas_m14d.py, which imports this file
read-only; importing it has no side effects.
"""
import hashlib, json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
EXPORT_ROOT = os.path.join(PROJ, "art", "export")
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "AD5")
FORMAT = "hac-addon-m14/1"
COLS = 64
MIN_CLEAR = 0.08
CLEAR_CAP = 1.0          # clearance numbers are exact below this; 1.0 means "1.0 or more"
PHASES = 16              # clearance phases (D5 1.5)
SWEEP_PHASES = 64        # swept box phases (a spin sampled at 16 points under-reads its circle by ~2 %)
MAX_TIP_SPEED = 0.45     # D5 3.1: no tip faster than about 0.45 studs per second
MARK = {                 # D5 2.3 / contract 5d tris allowance; height = the director's doubled size
    "Legendary": {"ceiling": 48, "height": 1.2},
    "Mythic": {"ceiling": 80, "height": 1.6},
    "Celestial": {"ceiling": 120, "height": 2.0},
}
BUDGET = {"Legendary": 2400, "Mythic": 3200, "Celestial": 4200}

try:
    import bpy
    from mathutils import Vector, Matrix
    from mathutils.bvhtree import BVHTree
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ====================================================================== small vector maths (plain Python)
def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def norm(a):
    l = length(a) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


def rot_axis(axis, ang):
    """3x3 rotation (rows) about a unit axis, right-handed"""
    x, y, z = norm(axis)
    c, s = math.cos(ang), math.sin(ang)
    C = 1 - c
    return ((c + x * x * C, x * y * C - z * s, x * z * C + y * s),
            (y * x * C + z * s, c + y * y * C, y * z * C - x * s),
            (z * x * C - y * s, z * y * C + x * s, c + z * z * C))


def mat_vec(M, v):
    return (dot(M[0], v), dot(M[1], v), dot(M[2], v))


def mat_mul(A, B):
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3))


IDENT = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def bl_to_rbx(p):
    """Blender (x, y = front, z = up) -> Roblox (x, y = up, z = back); proper rotation (det +1)"""
    return (p[0], p[2], -p[1])


def rbx_to_bl(p):
    return (p[0], -p[2], p[1])


# ====================================================================== motion (D5 3.1), in ROBLOX axes
def motion_xf(motions, phase, axis):
    """(R, t) for one phase: p' = pivot + R (p - pivot) + t. Types: spin {k}, turn {A}, swing {A}, bob {B}.
    w = 2 pi phase; spin angle = 2 pi k phase; turn yaw = A sin(w + pi/3); swing = A sin w; bob lift = B (0.5 - 0.5
    cos 2w) along +Y (up only). Rest (Less motion, far plots) = identity = the authored pose."""
    w = 2 * math.pi * phase
    R, t = IDENT, (0.0, 0.0, 0.0)
    for m in motions:
        typ = m["type"]
        if typ == "spin":
            R = mat_mul(rot_axis(axis, 2 * math.pi * m["k"] * phase), R)
        elif typ == "turn":
            R = mat_mul(rot_axis(axis, math.radians(m["A"]) * math.sin(w + math.pi / 3)), R)
        elif typ == "swing":
            R = mat_mul(rot_axis(axis, math.radians(m["A"]) * math.sin(w)), R)
        elif typ == "bob":
            t = add(t, (0.0, m["B"] * (0.5 - 0.5 * math.cos(2 * w)), 0.0))
        else:
            raise ValueError("unknown motion type " + typ)
    return R, t


def apply_xf(pts, pivot, R, t):
    return [add(add(pivot, mat_vec(R, sub(p, pivot))), t) for p in pts]


def max_angular_speed(motions, period):
    """rad/s (rotation part) and studs/s (translation part) maxima over the period"""
    om, lin = 0.0, 0.0
    for m in motions:
        if m["type"] == "spin":
            om += 2 * math.pi * abs(m["k"]) / period
        elif m["type"] in ("turn", "swing"):
            om += math.radians(m["A"]) * 2 * math.pi / period
        elif m["type"] == "bob":
            lin += m["B"] * 2 * math.pi / period
    return om, lin


# ====================================================================== .mesh reading (plain Python)
def read_mesh(path):
    """Roblox mesh v2.00 -> (positions in Roblox axes, u per vertex, faces)"""
    d = open(path, "rb").read()
    assert d[:13] == b"version 2.00\n", path
    hs, vs, fs, nv, nf = struct.unpack_from("<HBBII", d, 13)
    off = 13 + hs
    P, U = [], []
    for _ in range(nv):
        P.append(struct.unpack_from("<3f", d, off))
        U.append(struct.unpack_from("<2f", d, off + 24)[0])
        off += vs
    F = [struct.unpack_from("<3I", d, off + 12 * i) for i in range(nf)]
    return P, U, F, vs


def mesh_signed_volume(P, F):
    v = 0.0
    for a, b, c in F:
        v += dot(P[a], cross(P[b], P[c]))
    return v / 6.0


def tris_of(P, F):
    return [(P[a], P[b], P[c]) for a, b, c in F]


def bbox(pts):
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return lo, hi


def r3(v):
    return [round(x, 3) + 0.0 for x in v]


# ====================================================================== exact triangle-triangle distance
def _pt_tri(p, a, b, c):
    """distance from p to triangle abc (Ericson, Real-Time Collision Detection 5.1.5)"""
    ab, ac, ap = sub(b, a), sub(c, a), sub(p, a)
    d1, d2 = dot(ab, ap), dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return length(ap)
    bp = sub(p, b)
    d3, d4 = dot(ab, bp), dot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return length(bp)
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        v = d1 / (d1 - d3)
        return length(sub(p, add(a, mul(ab, v))))
    cp = sub(p, c)
    d5, d6 = dot(ab, cp), dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return length(cp)
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        w = d2 / (d2 - d6)
        return length(sub(p, add(a, mul(ac, w))))
    va = d3 * d6 - d5 * d4
    if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return length(sub(p, add(b, mul(sub(c, b), w))))
    den = va + vb + vc
    if abs(den) < 1e-18:
        return min(length(ap), length(bp), length(cp))
    v, w = vb / den, vc / den
    return length(sub(p, add(a, add(mul(ab, v), mul(ac, w)))))


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _seg_seg(p1, q1, p2, q2):
    """distance between segments p1q1 and p2q2 (Ericson 5.1.9)"""
    d1, d2, r = sub(q1, p1), sub(q2, p2), sub(p1, p2)
    a, e, f = dot(d1, d1), dot(d2, d2), dot(d2, r)
    eps = 1e-14
    if a <= eps and e <= eps:
        return length(r)
    if a <= eps:
        s, t = 0.0, _clamp(f / e, 0.0, 1.0)
    else:
        c = dot(d1, r)
        if e <= eps:
            t, s = 0.0, _clamp(-c / a, 0.0, 1.0)
        else:
            b = dot(d1, d2)
            den = a * e - b * b
            s = _clamp((b * f - c * e) / den, 0.0, 1.0) if den > eps else 0.0
            t = (b * s + f) / e
            if t < 0.0:
                t, s = 0.0, _clamp(-c / a, 0.0, 1.0)
            elif t > 1.0:
                t, s = 1.0, _clamp((b - c) / a, 0.0, 1.0)
    return length(sub(add(p1, mul(d1, s)), add(p2, mul(d2, t))))


def _seg_hits_tri(p, q, a, b, c):
    """does segment pq cross triangle abc (Moller-Trumbore, t in [0, 1])"""
    d = sub(q, p)
    e1, e2 = sub(b, a), sub(c, a)
    h = cross(d, e2)
    det = dot(e1, h)
    if abs(det) < 1e-14:
        return False
    inv = 1.0 / det
    s = sub(p, a)
    u = inv * dot(s, h)
    if u < 0.0 or u > 1.0:
        return False
    qq = cross(s, e1)
    v = inv * dot(d, qq)
    if v < 0.0 or u + v > 1.0:
        return False
    t = inv * dot(e2, qq)
    return 0.0 <= t <= 1.0


def tri_tri(A, B):
    for i in range(3):
        if _seg_hits_tri(A[i], A[(i + 1) % 3], *B) or _seg_hits_tri(B[i], B[(i + 1) % 3], *A):
            return 0.0
    d = min(min(_pt_tri(p, *B) for p in A), min(_pt_tri(p, *A) for p in B))
    for i in range(3):
        for j in range(3):
            d = min(d, _seg_seg(A[i], A[(i + 1) % 3], B[j], B[(j + 1) % 3]))
    return d


def _tbox(T):
    return (min(T[0][0], T[1][0], T[2][0]), min(T[0][1], T[1][1], T[2][1]), min(T[0][2], T[1][2], T[2][2]),
            max(T[0][0], T[1][0], T[2][0]), max(T[0][1], T[1][1], T[2][1]), max(T[0][2], T[1][2], T[2][2]))


def _box_gap(a, b):
    g = 0.0
    for i in range(3):
        d = max(a[i] - b[i + 3], b[i] - a[i + 3], 0.0)
        g += d * d
    return math.sqrt(g)


def min_distance(mover_tris, static_tris, cap=CLEAR_CAP):
    """exact minimum distance between two triangle soups, capped (pairs farther than cap are skipped)"""
    mb = [_tbox(T) for T in mover_tris]
    lo = (min(b[0] for b in mb) - cap, min(b[1] for b in mb) - cap, min(b[2] for b in mb) - cap)
    hi = (max(b[3] for b in mb) + cap, max(b[4] for b in mb) + cap, max(b[5] for b in mb) + cap)
    cand = []
    for T in static_tris:
        b = _tbox(T)
        if b[3] < lo[0] or b[0] > hi[0] or b[4] < lo[1] or b[1] > hi[1] or b[5] < lo[2] or b[2] > hi[2]:
            continue
        cand.append((T, b))
    best = cap
    for T, tb in zip(mover_tris, mb):
        for S, sb in cand:
            if _box_gap(tb, sb) >= best:
                continue
            d = tri_tri(T, S)
            if d < best:
                best = d
                if best <= 0.0:
                    return 0.0
    return best


# ====================================================================== OBJ islands (inside-out shells)
def inverted_islands(obj_path):
    """closed mesh islands of an OBJ whose faces point inwards (negative signed volume): the BD round-2 finding (bmesh
    normal recalculation can flip a closed shell; renders hide it, Roblox draws its back faces as holes). Same rule as
    art/blender/hac_medieval_v2.inverted_islands (copied, that module re-points the kit on import)."""
    verts, objs, cur = [], {}, None
    with open(obj_path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("v "):
                verts.append(tuple(float(t) for t in line.split()[1:4]))
            elif line.startswith("o "):
                cur = line.split()[1]
                objs[cur] = []
            elif line.startswith("f "):
                objs[cur].append([int(t.split("/")[0]) - 1 for t in line.split()[1:]])
    bad, report = [], {}
    for oname, faces in objs.items():
        parent = {}

        def find(i):
            parent.setdefault(i, i)
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for idx in faces:
            for j in idx[1:]:
                a, b = find(idx[0]), find(j)
                if a != b:
                    parent[a] = b
        isl = {}
        for idx in faces:
            isl.setdefault(find(idx[0]), []).append(idx)
        rows = []
        for fs in isl.values():
            edges, vol = {}, 0.0
            for idx in fs:
                for k in range(len(idx)):
                    e = (idx[k], idx[(k + 1) % len(idx)])
                    edges[e] = edges.get(e, 0) + 1
                p0 = verts[idx[0]]
                for k in range(1, len(idx) - 1):
                    vol += dot(p0, cross(verts[idx[k]], verts[idx[k + 1]])) / 6.0
            closed = all(edges.get((b, a), 0) == n for (a, b), n in edges.items())
            rows.append((closed, round(vol, 5)))
            if closed and vol < -1e-6:
                bad.append((oname, round(vol, 5)))
        report[oname] = rows
    return bad, report


# ====================================================================== hashes of the shipped set
def file_hashes(paths):
    out = {}
    for p in paths:
        with open(os.path.join(PROJ, p), "rb") as fh:
            out[p] = hashlib.sha256(fh.read()).hexdigest()
    return out


def verify_shipped(cfg):
    """every file recorded before the add-on work (shipped_sha256.json, written once by AD5 before any export)
    must still exist byte-identical, and the shipped folders must hold no new file"""
    rec = json.load(open(os.path.join(cfg["export"], "shipped_sha256.json"), encoding="utf-8"))
    now = file_hashes(list(rec["files"]))
    changed = [p for p, h in rec["files"].items() if now[p] != h]
    assert not changed, ("shipped files changed", changed)
    present = set()
    for d in cfg["shipped_dirs"]:
        for dp, _, names in os.walk(os.path.join(PROJ, d)):
            for n in names:
                present.add(os.path.relpath(os.path.join(dp, n), PROJ).replace("\\", "/"))
    extra = sorted(present - set(rec["files"]))
    assert not extra, ("new files inside a shipped folder", extra)
    return len(rec["files"])


# ====================================================================== the shipped template of a building
def template_objects(b):
    """[(object name, group, mesh path, emissive)] of the placed template Assets.Buildings[id]"""
    m = json.load(open(os.path.join(EXPORT_ROOT, b["manifest"]), encoding="utf-8"))
    ent = m[b["kind"]][b["key"]]
    out = []
    for on, o in ent["objects"].items():
        out.append((on, o["group"], os.path.join(EXPORT_ROOT, b["rbxdir"], "rbxmesh", o["mesh"]), o["emissive"]))
    return out, ent, m


def building_palette(b):
    m = json.load(open(os.path.join(EXPORT_ROOT, b["manifest"]), encoding="utf-8"))
    return {p["name"]: p for p in m["palette"]}, m["texture"]


def template_tris(b):
    objs, ent, _ = template_objects(b)
    T = []
    for on, g, path, em in objs:
        P, U, F, vs = read_mesh(path)
        T += tris_of(P, F)
    return T


# ====================================================================== pure-Python geometry (Blender axes)
class Geo:
    """shared-vertex polygons, one palette colour per face; every face is oriented on creation so that its normal
    points away from a reference point given by the primitive (convex / star-shaped primitives: their centre)"""

    def __init__(self, name, piece, group):
        self.name, self.piece, self.group = name, piece, group
        self.V, self.F = [], []

    def v(self, p):
        self.V.append(tuple(float(c) for c in p))
        return len(self.V) - 1

    def normal(self, idx):
        n = [0.0, 0.0, 0.0]
        pts = [self.V[i] for i in idx]
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            n[0] += (a[1] - b[1]) * (a[2] + b[2])
            n[1] += (a[2] - b[2]) * (a[0] + b[0])
            n[2] += (a[0] - b[0]) * (a[1] + b[1])
        return tuple(n)

    def centroid(self, idx):
        k = len(idx)
        return tuple(sum(self.V[i][c] for i in idx) / k for c in range(3))

    def face(self, idx, col, ref):
        idx = list(idx)
        if dot(self.normal(idx), sub(self.centroid(idx), ref)) < 0:
            idx.reverse()
        self.F.append((tuple(idx), col))

    def tris(self):
        return sum(len(f) - 2 for f, _ in self.F)

    def colours(self):
        return sorted({c for _, c in self.F})

    def tri_list(self):
        out = []
        for f, _ in self.F:
            for k in range(1, len(f) - 1):
                out.append((self.V[f[0]], self.V[f[k]], self.V[f[k + 1]]))
        return out

    # -------------------------------------------------------------- primitives
    def uvsphere(self, c, r, col, u=6, vseg=4, col_fn=None, rot=0.0):
        top = self.v((c[0], c[1], c[2] + r))
        rings = []
        a0 = math.radians(rot)
        for k in range(1, vseg):
            th = math.pi * k / vseg
            rings.append([self.v((c[0] + r * math.sin(th) * math.cos(a0 + 2 * math.pi * i / u),
                                  c[1] + r * math.sin(th) * math.sin(a0 + 2 * math.pi * i / u), c[2] + r * math.cos(th)))
                          for i in range(u)])
        bot = self.v((c[0], c[1], c[2] - r))
        pick = col_fn or (lambda band, i: col)
        for i in range(u):
            j = (i + 1) % u
            self.face((top, rings[0][i], rings[0][j]), pick(0, i), c)
            for k in range(len(rings) - 1):
                self.face((rings[k][i], rings[k + 1][i], rings[k + 1][j], rings[k][j]), pick(k + 1, i), c)
            self.face((bot, rings[-1][j], rings[-1][i]), pick(vseg - 1, i), c)

    def bipyramid(self, z0p, z1p, r, col, n=6, frac=0.35, rot=0.0):
        """spindle: apex z0p (bottom) .. apex z1p (top), widest ring (radius r) at frac of the way up"""
        mid = add(z0p, mul(sub(z1p, z0p), frac))
        a = self.v(z0p)
        b = self.v(z1p)
        ring = [self.v((mid[0] + r * math.cos(math.radians(rot) + 2 * math.pi * i / n),
                        mid[1] + r * math.sin(math.radians(rot) + 2 * math.pi * i / n), mid[2])) for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            self.face((ring[i], ring[j], b), col, mid)
            self.face((ring[j], ring[i], a), col, mid)

    def star(self, c, nrm, r, col, points=5, inner=0.42, depth=0.07, spin=0.0):
        """3D bipyramid star (4 x points tris), outward normal nrm, first ray towards the frame's up"""
        n = norm(nrm)
        up = (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (0.0, 1.0, 0.0)
        x = norm(cross(up, n))
        y = cross(n, x)
        rg = []
        for i in range(2 * points):
            rr = r if i % 2 == 0 else r * inner
            a = math.radians(spin) + math.pi / 2 + math.pi * i / points
            rg.append(self.v(add(c, add(mul(x, rr * math.cos(a)), mul(y, rr * math.sin(a))))))
        t = self.v(add(c, mul(n, depth)))
        bt = self.v(sub(c, mul(n, depth)))
        for i in range(2 * points):
            j = (i + 1) % (2 * points)
            self.face((rg[i], rg[j], t), col, c)
            self.face((rg[j], rg[i], bt), col, c)

    def flat_ring(self, c, r_in, r_out, R, col, segs=8):
        """thin flat ring (zero thickness, closed: the top and bottom sheets share the rim vertices and are split on
        opposite diagonals): segs x 4 tris; R = 3x3 rows, local Z = the ring axis"""
        n = mat_vec(R, (0.0, 0.0, 1.0))
        inn, out = [], []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            inn.append(self.v(add(c, mat_vec(R, (r_in * math.cos(a), r_in * math.sin(a), 0.0)))))
            out.append(self.v(add(c, mat_vec(R, (r_out * math.cos(a), r_out * math.sin(a), 0.0)))))
        for i in range(segs):
            j = (i + 1) % segs
            a_, b_, c_, d_ = inn[i], out[i], out[j], inn[j]
            for tri, sgn in (((a_, b_, c_), 1), ((a_, c_, d_), 1), ((b_, a_, d_), -1), ((b_, d_, c_), -1)):
                cen = self.centroid(tri)
                self.face(tri, col, sub(cen, mul(n, sgn)))

    def band(self, c, r, h, col, n=5, rot=0.0):
        """round 2 (ruling 10): an open sleeve / collar round a vertical pole: n-sided band, centre c, radius r, height h,
        sides only (2 n tris), faces outward; it joins a turning piece to its pole"""
        lo, hi = [], []
        for i in range(n):
            a = math.radians(rot) + 2 * math.pi * i / n
            lo.append(self.v((c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2] - h / 2)))
            hi.append(self.v((c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2] + h / 2)))
        for i in range(n):
            j = (i + 1) % n
            self.face((lo[i], lo[j], hi[j], hi[i]), col, c)

    def ico(self, c, r, col, col_fn=None):
        """icosahedron (20 tris) - the faceted planets of the shipped orrery are kit ico(sub=1)"""
        p = (1 + 5 ** 0.5) / 2
        raw = [(-1, p, 0), (1, p, 0), (-1, -p, 0), (1, -p, 0), (0, -1, p), (0, 1, p), (0, -1, -p), (0, 1, -p),
               (p, 0, -1), (p, 0, 1), (-p, 0, -1), (-p, 0, 1)]
        ids = [self.v(add(c, mul(norm(q), r))) for q in raw]
        fs = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
              (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11),
              (6, 2, 10), (8, 6, 7), (9, 8, 1)]
        for k, f in enumerate(fs):
            tri = tuple(ids[i] for i in f)
            self.face(tri, col_fn(k, self.centroid(tri)) if col_fn else col, c)

    def rod(self, p0, p1, w, col, sides=4, rot=45.0):
        """n-sided prism between two points (closed), 4 sides = 12 tris"""
        d = norm(sub(p1, p0))
        up = (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)
        x = norm(cross(up, d))
        y = cross(d, x)
        A, B = [], []
        for i in range(sides):
            a = math.radians(rot) + 2 * math.pi * i / sides
            off = add(mul(x, w * math.cos(a)), mul(y, w * math.sin(a)))
            A.append(self.v(add(p0, off)))
            B.append(self.v(add(p1, off)))
        m = mul(add(p0, p1), 0.5)
        self.face(A, col, m)
        self.face(B, col, m)
        for i in range(sides):
            j = (i + 1) % sides
            self.face((A[i], A[j], B[j], B[i]), col, m)

    def prism(self, outline, origin, U, W, depth, col):
        """closed prism: outline = CCW 2D points (u, v) in the plane spanned by U (along) and up = W x U ... the
        plane is (U, Vv) with Vv = cross(W, U); extruded +-depth/2 along W (the face normal). Caps ear-clipped."""
        Vv = cross(W, U)
        P = lambda u, vv, s: add(origin, add(add(mul(U, u), mul(Vv, vv)), mul(W, s)))  # noqa: E731
        n = len(outline)
        F = [self.v(P(u, vv, depth / 2)) for u, vv in outline]
        Bk = [self.v(P(u, vv, -depth / 2)) for u, vv in outline]
        for a, b, c in ear_clip(outline):
            cf = self.centroid((F[a], F[b], F[c]))
            self.face((F[a], F[b], F[c]), col, sub(cf, W))
            cb = self.centroid((Bk[a], Bk[b], Bk[c]))
            self.face((Bk[a], Bk[b], Bk[c]), col, add(cb, W))
        for i in range(n):
            j = (i + 1) % n
            (u0, v0), (u1, v1) = outline[i], outline[j]
            outward2 = (v1 - v0, -(u1 - u0))          # CCW outline: outward normal of edge i->j
            mid = P((u0 + u1) / 2, (v0 + v1) / 2, 0.0)
            ref = sub(mid, add(mul(U, outward2[0]), mul(Vv, outward2[1])))
            self.face((F[i], F[j], Bk[j], Bk[i]), col, ref)

    def wedge(self, base_a, base_b, tip, W, depth, col):
        """flat triangle (base_a, base_b, tip) extruded +-depth/2 along W: 8 tris (convex)"""
        pts = [base_a, base_b, tip]
        F = [self.v(add(p, mul(W, depth / 2))) for p in pts]
        Bk = [self.v(sub(p, mul(W, depth / 2))) for p in pts]
        c = mul(add(add(base_a, base_b), tip), 1 / 3)
        self.face(F, col, c)
        self.face(Bk, col, c)
        for i in range(3):
            j = (i + 1) % 3
            self.face((F[i], F[j], Bk[j], Bk[i]), col, c)

    def tube(self, path, radii, col, sides=3, spin=90.0):
        """tapering tube along a polyline (convex n-gon section; last radius 0 = a point): open start capped"""
        rings = []
        for k, (p, r) in enumerate(zip(path, radii)):
            a = path[min(k + 1, len(path) - 1)]
            b = path[max(k - 1, 0)]
            d = norm(sub(a, b))
            up = (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)
            x = norm(cross(up, d))
            y = cross(d, x)
            if r <= 1e-9:
                rings.append([self.v(p)])
            else:
                rings.append([self.v(add(p, add(mul(x, r * math.cos(math.radians(spin) + 2 * math.pi * i / sides)),
                                                    mul(y, r * math.sin(math.radians(spin) + 2 * math.pi * i / sides)))))
                              for i in range(sides)])
        d0 = norm(sub(path[1], path[0]))
        self.face(rings[0], col, add(path[0], d0))
        for k in range(len(rings) - 1):
            A, B = rings[k], rings[k + 1]
            m = mul(add(path[k], path[k + 1]), 0.5)
            for i in range(sides):
                j = (i + 1) % sides
                if len(B) == 1:
                    self.face((A[i], A[j], B[0]), col, m)
                else:
                    self.face((A[i], A[j], B[j], B[i]), col, m)


def ear_clip(pts):
    """triangulate a simple CCW polygon (indices)"""
    idx = list(range(len(pts)))

    def area2(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def inside(p, a, b, c):
        return area2(a, b, p) >= 0 and area2(b, c, p) >= 0 and area2(c, a, p) >= 0
    out = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if area2(a, b, c) <= 1e-12:
                continue
            if any(inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            out.append((i0, i1, i2))
            idx.pop(k)
            break
    out.append(tuple(idx))
    return out


def geo_island_check(g):
    """every closed island of a Geo: signed volume >= 0 (the flat ring has 0): fail early, before any export"""
    parent = list(range(len(g.V)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for f, _ in g.F:
        for j in f[1:]:
            a, b = find(f[0]), find(j)
            if a != b:
                parent[a] = b
    isl = {}
    for f, _ in g.F:
        isl.setdefault(find(f[0]), []).append(f)
    out = []
    for fs in isl.values():
        edges, vol = {}, 0.0
        for f in fs:
            for k in range(len(f)):
                e = (f[k], f[(k + 1) % len(f)])
                edges[e] = edges.get(e, 0) + 1
            for k in range(1, len(f) - 1):
                vol += dot(g.V[f[0]], cross(g.V[f[k]], g.V[f[k + 1]])) / 6.0
        closed = all(edges.get((b, a), 0) == n for (a, b), n in edges.items())
        out.append((closed, vol))
        if closed:          # the mark's spindle is AD1's OPEN cone (its base is buried in the roof)
            assert vol > -1e-7, (g.name, "inside-out island", vol)
    return out


# ====================================================================== the rarity mark (D5 2.3), one shape for all
MARK_SCALE = 2.0   # director's ruling 2026-11-20: every mark at TWICE D5's size (AD1's markShapes recipe x 2)
MARK_SHAPES = {    # contract 5e ruling 4: the recipe text in every manifest (Legendary / Mythic = AD1's words and numbers)
    "ruling": "director 2026-11-20: marks are built at TWICE D5's size (Legendary 1.2 tall, Mythic 1.6, Celestial 2.0), "
              "same shapes, proportions and triangle counts; all numbers below are the x2 values",
    "Legendary": "Orb: UV sphere 6 x 4 (36 tris), radius 0.36 (0.72 wide), centre 0.84 above the roof point, gold; "
                 "spindle = open octagonal cone (8 tris), radius 0.12 at the roof (base buried 0.30) to a point in the "
                 "orb centre, dark metal; 1.20 tall above the roof point; 44 tris (D5 ceiling 48)",
    "Mythic": "Ringed orb: the Legendary orb + spindle with the orb centre 1.24 above the roof point, plus a ring of 6 "
              "segments with a triangular section (36 tris; radius 0.42 to 0.60, so 1.20 wide; 0.088 thick) round the "
              "orb centre tilted 20 degrees about X toward the front, dark metal; 1.60 tall; 80 tris",
    "Celestial": "Star crown (contract 5e ruling 1, AD4's recipe): spindle = open octagonal cone (8 tris), radius 0.12, "
                 "base buried 0.30, apex at 1.66 (the star centre), dark metal; orb = UV sphere 6 x 4 (36 tris), radius "
                 "0.36, centre 1.00, gold; the Mythic ring (36 tris, radius 0.42 to 0.60, 0.088 thick, 6 segments, tilted "
                 "20 degrees toward the front) round the orb centre, dark metal; star = five-point bipyramid (12 verts, "
                 "20 tris) facing the front, one point straight up, centre 1.66, points at radius 0.34, inner corners "
                 "0.153, front and back tips at +-0.14, gold; 100 tris, 2.00 tall",
    "orb_orientation": "as AD1: a 6 x 4 orb whose bbox is 0.624 in x and 0.72 in z (round 2 turned AD5's orb 90 deg)",
}


def _open_cone(g, base_c, apex, r, col, n=8):
    """AD1's spindle: an open octagonal cone (8 tris), base buried in the roof, apex in the orb"""
    ring = [g.v((base_c[0] + r * math.cos(2 * math.pi * i / n), base_c[1] + r * math.sin(2 * math.pi * i / n),
                 base_c[2])) for i in range(n)]
    a = g.v(apex)
    ref = add(base_c, mul(sub(apex, base_c), 0.2))
    for i in range(n):
        g.face((ring[i], ring[(i + 1) % n], a), col, ref)


def _tri_ring(g, c, R, s, col, segs=6):
    """AD1's ring: 6 segments, triangular section (outer edge 0.30 s, inner 0.21 s +- 0.022 s): 36 tris"""
    secs = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        rad = (math.cos(a), math.sin(a), 0.0)
        pts = [mul(rad, 0.30 * s), add(mul(rad, 0.21 * s), (0, 0, 0.022 * s)), sub(mul(rad, 0.21 * s), (0, 0, 0.022 * s))]
        secs.append([g.v(add(c, mat_vec(R, p))) for p in pts])
    for i in range(segs):
        A, B = secs[i], secs[(i + 1) % segs]
        am = 2 * math.pi * (i + 0.5) / segs
        ref = add(c, mat_vec(R, (0.24 * s * math.cos(am), 0.24 * s * math.sin(am), 0.0)))
        for k in range(3):
            g.face((A[k], B[k], B[(k + 1) % 3], A[(k + 1) % 3]), col, ref)


def build_mark(g, base, rarity, gold, metal, s=MARK_SCALE):
    """base = the roof contact point (Blender axes). AD1's shared recipe (art/export/suburban_m14d/manifest.json
    markShapes) at the director's doubled size: orb = UV sphere 6 x 4 radius 0.18 s, its top at the mark height
    (0.6 s Legendary, 0.8 s Mythic); spindle = open octagonal cone radius 0.06 s, base 0.15 s under the roof point,
    apex in the orb centre; Mythic ring = 6 segments, triangular section, 0.21 s .. 0.30 s, tilted 20 deg about X.
    Celestial = the ONE star crown of contract 5e ruling 1 (AD4's recipe): orb + ring centre 1.00 (0.50 s), star =
    five-point bipyramid (20 tris) radius 0.34, inner 0.153, front / back tips +-0.14 (0.07 s), centre 1.66, the
    spindle running up to the star centre; 2.00 tall, 100 tris. Round 2 (AD5b): the orb is turned 90 degrees to AD1's
    orientation (a face, not a vertex column, towards the front: bbox 0.624 in x, 0.72 in z)."""
    x, y, z = base
    R20 = rot_axis((1.0, 0.0, 0.0), math.radians(20))
    r = 0.18 * s
    root = (x, y, z - 0.15 * s)
    if rarity == "Legendary":
        oc = (x, y, z + 0.6 * s - r)
        _open_cone(g, root, oc, 0.06 * s, metal)
        g.uvsphere(oc, r, gold, 6, 4, rot=90.0)
    elif rarity == "Mythic":
        oc = (x, y, z + 0.8 * s - r)
        _open_cone(g, root, oc, 0.06 * s, metal)
        g.uvsphere(oc, r, gold, 6, 4, rot=90.0)
        _tri_ring(g, oc, R20, s, metal)
    elif rarity == "Celestial":
        sr = 0.17 * s
        oc, sc = (x, y, z + 0.50 * s), (x, y, z + 1.0 * s - sr)
        _open_cone(g, root, sc, 0.06 * s, metal)
        g.uvsphere(oc, r, gold, 6, 4, rot=90.0)
        _tri_ring(g, oc, R20, s, metal)
        g.star(sc, (0.0, 1.0, 0.0), sr, gold, points=5, inner=0.45, depth=0.07 * s)
    else:
        raise ValueError(rarity)
    return g


# ====================================================================== the moving parts (Blender axes)
def build_comet_vane(g, P, s, cols, flip=False):
    """comet-shaped vane round a pole at P (its axis = Blender Z): a 3D five-point star head on a short arm on one
    side, a pale tail on the other. Round 2 (ruling 10): a collar (open 5-sided sleeve, radius s['collar'] = pole
    radius + 0.03) round the pole joins the arm and the tail, which now start on the collar; the tail is a flat
    two-sided pennant (2 tris) and the arm a 3-sided rod so the piece stays at 40 tris: 20 + 8 + 2 + 10."""
    sg = -1.0 if flip else 1.0
    ex = (sg, 0.0, 0.0)
    rc, hx, hr, tail, hh = s["collar"], s["head"], s["head_r"], s["tail"], s["tail_h"]
    head = add(P, mul(ex, hx))
    g.star(head, (0.0, 1.0, 0.0), hr, cols["head"], points=5, inner=0.45, depth=s.get("depth", 0.06))
    g.rod(add(P, mul(ex, rc * 0.9)), add(P, mul(ex, hx - hr * 0.35)), s.get("arm_w", 0.035), cols["arm"], sides=3,
          rot=90.0)
    a, b, t = add(P, (-sg * rc * 0.9, 0.0, hh)), add(P, (-sg * rc * 0.9, 0.0, -hh)), add(P, (-sg * tail, 0.0, 0.0))
    # two-sided flat pennant: a front and a back triangle on their own vertices (no duplicate face for Blender)
    g.face((g.v(a), g.v(b), g.v(t)), cols["tail"], add(P, (-sg * tail * 0.5, -1.0, 0.0)))
    g.face((g.v(a), g.v(b), g.v(t)), cols["tail"], add(P, (-sg * tail * 0.5, 1.0, 0.0)))
    g.band(P, rc, max(2 * hh, 0.12), cols["arm"], n=5, rot=90.0)
    return g


def build_planet(g, C, cols, s=1.5):
    """the orrery's fifth planet (ico 20) with a moon (ico 20) on a fine arm (12): 52 tris. Round 2 (ruling 11): 1.5
    times larger. Ruling 10's arm to the orrery centre is NOT built (exception in the manifest): the orrery's own pale
    moon hangs on an arm that runs from the brown nut on the lantern cap out at y 13.3 to 13.6, through the pale moon
    and up a curved arm into the rings; with the rings above and the cap below, every rigid arm from the axis to an
    orbit clear of the rings crosses it (AD5b tried three routes: straight, level-then-down, cranked under)"""
    pr, mr = 0.27 * s, 0.11 * s
    moon = add(C, (0.36 * s, 0.0, 0.12 * s))
    band = lambda k, cen: cols["band"] if abs(cen[2] - C[2]) < pr * 0.35 else cols["planet"]  # noqa: E731
    g.ico(C, pr, cols["planet"], col_fn=band)
    g.ico(moon, mr, cols["moon"])
    d = norm(sub(moon, C))
    g.rod(add(C, mul(d, pr * 0.8)), sub(moon, mul(d, mr * 0.7)), 0.022 * s, cols["arm"])
    return g


def build_moon(g, C, cols, s=2.0):
    """a faceted moon (ico 20, three craters) with a small gold twinkle star (4 points, 16): 36 tris. Round 2 (ruling
    11): twice as large, the star moved to the side along the orbit's tangent (Blender x) so the reach stays <= 2.2"""
    crater = {3, 9, 16}
    g.ico(C, 0.27 * s, cols["moon"], col_fn=lambda k, cen: cols["crater"] if k in crater else cols["moon"])
    g.star(add(C, (0.26 * s, 0.0, 0.36 * s)), (0.0, 1.0, 0.0), 0.14 * s, cols["star"], points=4, inner=0.4,
           depth=0.05 * s)
    return g


def build_comet(g, P, r, z, a_head, cols, s=1.0):
    """a comet on a circular orbit of radius r round P (axis Z): a 3D five-point star head facing outwards and two
    curved tapering tails trailing along the orbit (pale long, violet short). 20 + 22 + 16 = 58 tris. Round 2 (ruling
    11): s = size factor of the head, the tails' thickness and their radial / vertical offsets"""
    def at(a, rr, dz=0.0):
        return (P[0] + rr * math.cos(math.radians(a)), P[1] + rr * math.sin(math.radians(a)), z + dz * s)
    head = at(a_head, r)
    g.star(head, (math.cos(math.radians(a_head)), math.sin(math.radians(a_head)), 0.0), 0.25 * s, cols["head"],
           points=5, inner=0.45, depth=0.07 * s)
    path = [at(a_head - 10, r, 0.01), at(a_head - 22, r, 0.03), at(a_head - 34, r, 0.05), at(a_head - 46, r, 0.07),
            at(a_head - 58, r, 0.09)]
    g.tube(path, [0.12 * s, 0.1 * s, 0.075 * s, 0.045 * s, 0.0], cols["tail"], sides=3)
    path2 = [at(a_head - 9, r - 0.06 * s, -0.07), at(a_head - 21, r - 0.1 * s, -0.1), at(a_head - 32, r - 0.13 * s, -0.12),
             at(a_head - 42, r - 0.15 * s, -0.13)]
    g.tube(path2, [0.075 * s, 0.06 * s, 0.035 * s, 0.0], cols["tail2"], sides=3)
    return g


def crescent_outline(R=0.37, r=0.31, d=0.17, n_out=7, n_in=4, tilt=25.0):
    """CCW crescent (outer circle R at 0, inner circle r at (d, 0)), opening towards +u, turned by tilt degrees"""
    xh = (d * d + R * R - r * r) / (2 * d)
    yh = math.sqrt(R * R - xh * xh)
    a0 = math.atan2(yh, xh)
    pts = []
    for i in range(n_out):                          # outer arc, CCW, top horn -> bottom horn through 180 deg
        a = a0 + (2 * math.pi - 2 * a0) * i / (n_out - 1)
        pts.append((R * math.cos(a), R * math.sin(a)))
    b0 = math.atan2(-yh, xh - d) + 2 * math.pi       # inner arc back, CW round (d, 0), interior points only
    b1 = math.atan2(yh, xh - d)
    for i in range(1, n_in + 1):
        b = b0 + (b1 - b0) * i / (n_in + 1)
        pts.append((d + r * math.cos(b), r * math.sin(b)))
    t = math.radians(tilt)
    return [(u * math.cos(t) - v * math.sin(t), u * math.sin(t) + v * math.cos(t)) for u, v in pts]


def build_crescent(g, C, cols, mirror=False):
    """a small 3D crescent moon facing the front (+Y), 0.12 thick: 11-point outline -> 40 tris"""
    pts = crescent_outline()
    if mirror:
        pts = [(-u, v) for u, v in reversed(pts)]
    g.prism(pts, C, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.12, cols["moon"])
    return g


# ====================================================================== the add-on pipeline (Blender side)
if IN_BLENDER:
    def lin(hexc):
        h = hexc.lstrip("#")
        out = []
        for i in (0, 2, 4):
            c = int(h[i:i + 2], 16) / 255
            out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
        return out

    _MATS = {}

    def flat_mat(name, hexc, emit=False):
        k = (name, hexc, emit)
        if k in _MATS:
            return _MATS[k]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bs = m.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value = (*lin(hexc), 1.0)
        bs.inputs["Roughness"].default_value = 0.75
        if "Specular IOR Level" in bs.inputs:
            bs.inputs["Specular IOR Level"].default_value = 0.2
        if emit:
            bs.inputs["Emission Color"].default_value = (*lin(hexc), 1.0)
            bs.inputs["Emission Strength"].default_value = 0.55
        m["hac_emit"] = emit
        m.diffuse_color = (*lin(hexc), 1.0)
        _MATS[k] = m
        return m

    def set_glow(night):
        for m in bpy.data.materials:
            if m.get("hac_emit"):
                bs = m.node_tree.nodes.get("Principled BSDF")
                bs.inputs["Emission Strength"].default_value = 0.95 if night else 0.45

    def load_template(b):
        """the placed template's shipped meshes (read only) as Blender objects in collection ref_<id>"""
        name = "ref_" + b["id"]
        if name in bpy.data.collections:
            return bpy.data.collections[name]
        objs, ent, m = template_objects(b)
        pal = {p["column"]: p["hex"] for p in m["palette"]}
        coll = bpy.data.collections.new(name)
        for on, grp, path, em in objs:
            P, U, F, vs = read_mesh(path)
            me = bpy.data.meshes.new(on)
            me.from_pydata([rbx_to_bl(p) for p in P], [], F)
            cols = [pal.get(int(U[f[0]] * COLS), "#FF00FF") for f in F]
            ul = sorted(set(cols))
            for c in ul:
                me.materials.append(flat_mat("ref_" + c.lstrip("#") + ("_e" if em else ""), c, em))
            for p, c in zip(me.polygons, cols):
                p.material_index = ul.index(c)
            me.update()
            ob = bpy.data.objects.new("ref_" + on, me)
            ob["hac_group"] = grp
            coll.objects.link(ob)
        return coll

    def template_bvh(b):
        coll = load_template(b)
        V, F = [], []
        for ob in coll.objects:
            off = len(V)
            V += [tuple(v.co) for v in ob.data.vertices]
            F += [tuple(off + i for i in p.vertices) for p in ob.data.polygons]
        return BVHTree.FromPolygons(V, F)

    def roof_point(b, spec):
        """the mark's roof contact point: a ray straight down at (x, y), or the highest hit in a small window
        (spec 'peak' = (x, y, half-width)) for a cone or tree tip"""
        tree = template_bvh(b)
        if "peak" in spec:
            x0, y0, hw = spec["peak"]
            best = None
            n = 41
            for i in range(n):
                for j in range(n):
                    x, y = x0 - hw + 2 * hw * i / (n - 1), y0 - hw + 2 * hw * j / (n - 1)
                    hit = tree.ray_cast(Vector((x, y, 80.0)), Vector((0, 0, -1)))
                    if hit[0] is not None and hit[0].z <= spec.get("zmax", 1e9) and (best is None or hit[0].z > best[2]):
                        best = (x, y, hit[0].z)
            return best
        x, y = spec["at"]
        # round 2: 'zmax' starts the ray below an overhang (the Stargazer's telescope tube, the Eclipse's disc)
        hit = tree.ray_cast(Vector((x, y, spec.get("zmax", 80.0))), Vector((0, 0, -1)))
        assert hit[0] is not None, (b["id"], "no roof under the mark", spec)
        return (x, y, hit[0].z + spec.get("dz", 0.0))

    def geo_object(g, pal, coll):
        """Geo -> mesh object: flat colour materials named by palette colour, UVs at the BUILDING palette column"""
        me = bpy.data.meshes.new(g.name)
        me.from_pydata(g.V, [], [list(f) for f, _ in g.F])
        cols = g.colours()
        for c in cols:
            assert c in pal, (g.name, "colour not in the building palette", c)
            me.materials.append(flat_mat(c, pal[c]["hex"]))
        uvl = me.uv_layers.new(name="UVMap")
        for p, (_, c) in zip(me.polygons, g.F):
            p.material_index = cols.index(c)
            p.use_smooth = False
            u = (pal[c]["column"] + 0.5) / COLS
            for li in p.loop_indices:
                uvl.data[li].uv = (u, 0.5)
        me.update()
        ob = bpy.data.objects.new(g.name, me)
        coll.objects.link(ob)
        return ob


# ====================================================================== the driver (shared by Void and Christmas)
def make_geos(cfg, b, contact=None):
    """all add-on Geos of one building, in rest pose (Blender axes). contact = the mark's roof point"""
    out = []
    gold, metal = cfg["gold"], cfg["metal"]
    if contact is not None:
        g = Geo("%s_m14_Mark" % b["id"], "Mark", "Base")
        build_mark(g, contact, b["rarity"], gold, metal)
        out.append(g)
    for mv in b.get("movers", []):
        g = Geo("%s_m14_%s" % (b["id"], mv["piece"]), mv["piece"], "Motion")
        mv["build"](g)
        out.append(g)
    for g in out:
        geo_island_check(g)
    return out


def mover_spec(b, piece):
    return next(m for m in b["movers"] if m["piece"] == piece)


def joint_of(b, piece):
    """the exempt joint of a mover (contract 5e ruling 10), Roblox axes: {'radius': R, 'y': [y0, y1]} = a vertical
    cylinder of radius R round the motion axis through the pivot, between heights y0 and y1; None when there is none"""
    return next((m.get("joint") for m in b.get("movers", []) if m["piece"] == piece), None)


def joint_split(mover_tris, static_tris, piv, jt):
    """drop the joint from the clearance measure: the mover's triangles lying wholly inside the joint cylinder (the
    collar) and the static triangles whose box reaches into it (the pole the collar hugs). The rest is measured.
    Returns (mover kept, static kept, mover dropped)."""
    R, (y0, y1) = jt["radius"], jt["y"]

    def inside(p):
        return math.hypot(p[0] - piv[0], p[2] - piv[2]) <= R + 1e-9 and y0 - 1e-9 <= p[1] <= y1 + 1e-9
    keep_m = [T for T in mover_tris if not all(inside(p) for p in T)]
    drop_m = [T for T in mover_tris if all(inside(p) for p in T)]
    box = (piv[0] - R, y0, piv[2] - R, piv[0] + R, y1, piv[2] + R)
    keep_s = []
    for T in static_tris:
        b = _tbox(T)
        if b[3] < box[0] or b[0] > box[3] or b[4] < box[1] or b[1] > box[4] or b[5] < box[2] or b[2] > box[5]:
            keep_s.append(T)
    return keep_m, keep_s, drop_m


def analyse(cfg, b, pal, rows):
    """plain-Python numbers of one building from its EXPORTED .mesh files (rows: manifest objects); used by the
    export (to write them) and by --check (to re-assert them)"""
    lo_box, hi_box = b["box"]
    top = hi_box[1]
    static = template_tris(b)
    meshes = {}
    for on, o in rows.items():
        P, U, F, vs = read_mesh(os.path.join(cfg["export"], "rbxmesh", o["mesh"]))
        meshes[on] = (P, U, F, vs)
    for on, o in rows.items():                         # static add-ons join the building for mover clearance
        if o["group"] != "Motion":
            P, U, F, vs = meshes[on]
            static += tris_of(P, F)
    res = {}
    movers = [on for on, o in rows.items() if o["group"] == "Motion"]
    swept = {}
    for on, o in rows.items():
        P, U, F, vs = meshes[on]
        lo, hi = bbox(P)
        r = {"tris": len(F), "verts": len(P), "bbox": [r3(lo), r3(hi)], "vsize": vs,
             "volume": mesh_signed_volume(P, F),
             "uvcols": sorted({int(U[i] * COLS) for f in F for i in f})}
        if o["group"] == "Motion":
            piv, ax, mot = tuple(o["pivot"]), tuple(o["axis"]), o["motion"]["motions"]
            pts = []
            for k in range(SWEEP_PHASES):
                R, t = motion_xf(mot, k / SWEEP_PHASES, ax)
                pts += apply_xf(P, piv, R, t)
            slo, shi = bbox(pts)
            swept[on] = (slo, shi)
            rest = tris_of(P, F)
            stat = static
            jt = joint_of(b, o["piece"])
            if jt:                                     # ruling 10: the sleeve / collar joint is exempt (both sides)
                rest, stat, _ = joint_split(rest, static, piv, jt)
            clear = []
            for k in range(PHASES):
                R, t = motion_xf(mot, k / PHASES, ax)
                moved = [tuple(apply_xf(T, piv, R, t)) for T in rest]
                clear.append(round(min_distance(moved, stat), 4))
            om, linv = max_angular_speed(mot, o["motion"]["period"])
            rad = max(math.hypot(*[c for i, c in enumerate(sub(p, piv)) if i != 1]) if ax == (0, 1, 0)
                      else length(sub(p, piv)) for p in P)
            r.update({"swept_bbox": [r3(slo), r3(shi)], "clearance_phases": clear, "clearance_min": min(clear),
                      "radius": round(rad, 3), "reach": round(rad, 3), "tip_speed": round(om * rad + linv, 3)})
        res[on] = r
    pair_gap = None
    if len(movers) > 1:                               # two movers on one building: their swept boxes stay apart
        a, c = swept[movers[0]], swept[movers[1]]
        pair_gap = round(_box_gap(tuple(a[0]) + tuple(a[1]), tuple(c[0]) + tuple(c[1])), 3)
    return res, pair_gap, top, (lo_box, hi_box)


def assert_rules(cfg, b, rows, res, pair_gap, top, box, pal):
    lo_box, hi_box = box
    tot_motion = 0
    for on, o in rows.items():
        r = res[on]
        assert r["vsize"] == 36 and r["tris"] == o["tris"], (on, "faces / vertex size")
        assert r["volume"] > 0, (on, "negative mesh volume (winding)")
        want = sorted({pal[c]["column"] for c in o["colours"]})
        assert r["uvcols"] == want, (on, "UV columns", r["uvcols"], want)
        assert not o["mesh"].endswith("_Base.mesh") and o["mesh"].startswith(b["id"] + "_m14_"), on
        lo, hi = (r["swept_bbox"] if o["group"] == "Motion" else r["bbox"])
        for i in range(3):
            assert lo[i] >= lo_box[i] - 1e-3 and hi[i] <= hi_box[i] + 1e-3, (on, "outside the CollisionBox", lo, hi,
                                                                              box)
        if o["piece"] == "Mark":
            assert o["tris"] <= MARK[b["rarity"]]["ceiling"], (on, "mark tris", o["tris"])
            assert r["bbox"][1][1] <= top + 1e-3, (on, "mark above the building top")
            h = r["bbox"][1][1] - o["contact"][1]
            assert abs(h - MARK[b["rarity"]]["height"]) < 0.02, (on, "mark height", h)
        if o["group"] == "Motion":
            spec = mover_spec(b, o["piece"])
            assert o["tris"] <= spec["ceiling"], (on, "mover over its ceiling", o["tris"], spec["ceiling"])
            assert r["clearance_min"] >= MIN_CLEAR, (on, "clearance", r["clearance_min"])
            assert r["tip_speed"] <= spec.get("max_speed", MAX_TIP_SPEED) + 1e-9, (on, "tip speed", r["tip_speed"])
            tot_motion += o["tris"]
    assert b["tris_v1"] + tot_motion <= BUDGET[b["rarity"]], (b["id"], "v1 + movers over the rarity budget")
    if pair_gap is not None:
        assert pair_gap >= MIN_CLEAR, (b["id"], "two movers' swept boxes overlap", pair_gap)


def write_luau(cfg, m):
    compact = json.dumps(m, separators=(",", ":"))
    assert "]==]" not in compact
    with open(cfg["luau"], "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by %s from %s/manifest.json (M14 Part 4 wave 3, AD5). Do not hand-edit.\n"
                 % (cfg["generator"], os.path.relpath(cfg["export"], PROJ).replace("\\", "/")))
        fh.write("return [==[" + compact + "]==]\n")


def check(cfg):
    """plain Python: everything an import or a reviewer relies on, re-derived from the files on disk"""
    n = verify_shipped(cfg)
    print("[%s] shipped files byte-identical to the recorded hashes: %d" % (cfg["set"], n))
    m = json.load(open(os.path.join(cfg["export"], "manifest.json"), encoding="utf-8"))
    assert m["format"] == FORMAT and m["set"] == cfg["set"] and m["mesh_id_prefix"] == cfg["prefix"], "header"
    assert m.get("markShapes") == MARK_SHAPES and isinstance(m.get("exceptions"), dict), "markShapes / exceptions"
    assert m["markColours"]["spindle_ring"] == cfg["metal"] and m["markColours"]["orb_star"] == cfg["gold"], "colours"
    rbx = os.path.join(cfg["export"], "rbxmesh")
    files = sorted(os.listdir(rbx))
    assert not any(f.endswith("_Base.mesh") for f in files), "a file ends in _Base.mesh"
    listed = sorted(o["mesh"] for bb in m["buildings"].values() for o in bb["objects"].values())
    assert files == listed, ("rbxmesh folder != manifest", set(files) ^ set(listed))
    assert list(m["buildings"]) == [b["id"] for b in cfg["buildings"]], "building ids / order"
    for b in cfg["buildings"]:
        mb = m["buildings"][b["id"]]
        pal, tex = building_palette(b)
        assert mb["texture_expected"] == tex, (b["id"], "texture")
        res, pair_gap, top, box = analyse(cfg, b, pal, mb["objects"])
        assert_rules(cfg, b, mb["objects"], res, pair_gap, top, box, pal)
        bad, _ = inverted_islands(os.path.join(cfg["export"], "obj", b["id"] + ".obj"))
        assert not bad, (b["id"], "inside-out closed islands", bad)
        for on, o in mb["objects"].items():
            r = res[on]
            assert r["bbox"] == o["bbox"], (on, "bbox in manifest is stale")
            if o["group"] == "Motion":
                assert r["swept_bbox"] == o["swept_bbox"], (on, "swept bbox stale")
                assert abs(r["clearance_min"] - o["clearance_min"]) < 1e-3, (on, "clearance stale")
                assert abs(r["reach"] - o["reach"]) < 1e-3, (on, "reach stale")
                spec = mover_spec(b, o["piece"])
                assert o.get("joint") == spec.get("joint"), (on, "joint stale")
                if spec.get("max_reach"):
                    assert r["reach"] <= spec["max_reach"] + 1e-9, (on, "reach over the ruling", r["reach"])
        line = "  %-26s %-9s v1 %4d + motion %3d = %4d / %4d" % (
            b["id"], b["rarity"], b["tris_v1"], mb["tris_motion"], b["tris_v1"] + mb["tris_motion"],
            BUDGET[b["rarity"]])
        print(line)
        for on, o in mb["objects"].items():
            r = res[on]
            extra = ""
            if o["group"] == "Motion":
                extra = " clearance %.3f (16 phases)  swept %s..%s  radius %.2f  tip %.2f st/s" % (
                    r["clearance_min"], r["swept_bbox"][0], r["swept_bbox"][1], r["radius"], r["tip_speed"])
            else:
                extra = " top %.3f (building top %.3f)" % (r["bbox"][1][1], top)
            print("     %-36s %-6s tris %3d / %3d%s" % (on, o["group"], o["tris"], o["ceiling"], extra))
    luau = open(cfg["luau"], encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == m, "Luau manifest out of sync with manifest.json"
    print("[%s] check OK: %d add-on meshes, Luau in sync" % (cfg["set"], len(files)))
    return len(files)


if IN_BLENDER:
    def build_all(cfg, which=None):
        """Blender scene: reference templates + add-on objects; returns {id: [(Geo, object)]}, contacts"""
        coll = bpy.data.collections.get("addons")
        if coll is None:
            coll = bpy.data.collections.new("addons")
            bpy.context.scene.collection.children.link(coll)
        out, contacts = {}, {}
        for b in cfg["buildings"]:
            if which and b["id"] not in which:
                continue
            pal, tex = building_palette(b)
            contact = roof_point(b, b["mark"])
            contacts[b["id"]] = contact
            if "movers" in b:
                for mv in b["movers"]:
                    mv["build"] = mv["make"](cfg)
            geos = make_geos(cfg, b, contact)
            out[b["id"]] = [(g, geo_object(g, pal, coll)) for g in geos]
        return out, contacts

    def export(cfg, built, contacts):
        """OBJ + FBX per building (add-ons only), .mesh per object, manifest + Luau, then check()"""
        sys.path.insert(0, os.path.join(PROJ, "tools"))
        import obj_to_rbxmesh as RB
        ex = cfg["export"]
        for sub_ in ("obj", "fbx", "rbxmesh"):
            os.makedirs(os.path.join(ex, sub_), exist_ok=True)
            for f in os.listdir(os.path.join(ex, sub_)):
                os.remove(os.path.join(ex, sub_, f))
        sc = bpy.context.scene
        vl = sc.view_layers[0]
        for ob in bpy.data.objects:
            if ob.name not in vl.objects:
                continue
            ob.select_set(False)
        man = {"format": FORMAT, "set": cfg["set"], "theme": cfg["theme"], "mesh_id_prefix": cfg["prefix"],
               "generator": "%s (Blender %s, headless); reference = the shipped .mesh files (read only)"
                            % (cfg["generator"], bpy.app.version_string),
               "axes": "as the shipped v1 / v2 meshes: Roblox axes, studs, +Y up, front -Z; origin = the building's "
                       "bottom centre; vertices carry their offsets (1 x 1 x 1 holder parts at the origin, CFrame "
                       "identity like every v1 part); pivot = PivotOffset of the part, in the same axes",
               "uv": "every face samples ONE palette column of the palette named in texture_expected (the Base "
                     "TextureId of the template); no palette file is shipped with this set",
               "phases": {"clearance": PHASES, "swept_bbox": SWEEP_PHASES, "min_clearance": MIN_CLEAR,
                          "clearance_cap": CLEAR_CAP},
               "motionMaths": "D5 3.1: w = 2 pi phase; spin angle = 2 pi k phase about axis; turn yaw = A sin(w + "
                              "pi/3) about axis; bob lift = B (0.5 - 0.5 cos 2w) up; rest pose = identity",
               "markShapes": MARK_SHAPES,
               "markColours": {"orb_star": cfg["gold"], "spindle_ring": cfg["metal"],
                               "ruling": "contract 5e ruling 2: spindle and ring in the darkest metal / neutral of the "
                                         "palette that contrasts with the theme gold; orb and star in the theme gold"},
               "exceptions": {},
               "buildings": {}}
        for b in cfg["buildings"]:
            for mv in b.get("movers", []):
                if mv.get("joint"):
                    man["exceptions"]["%s.%s" % (b["id"], mv["piece"])] = mv["joint"]["why"]
                if mv.get("ruling_exception"):
                    man["exceptions"]["%s.%s.ruling" % (b["id"], mv["piece"])] = mv["ruling_exception"]
        for b in cfg["buildings"]:
            bid = b["id"]
            if bid not in built:
                continue
            pal, tex = building_palette(b)
            objs = [ob for g, ob in built[bid]]
            for ob in bpy.data.objects:
                if ob.name in vl.objects:
                    ob.select_set(False)
            for ob in objs:
                ob.hide_set(False)
                ob.select_set(True)
            vl.objects.active = objs[0]
            objp = os.path.join(ex, "obj", bid + ".obj")
            bpy.ops.wm.obj_export(filepath=objp, export_selected_objects=True, export_animation=False,
                                  apply_modifiers=True, export_uv=True, export_normals=True, export_colors=False,
                                  export_materials=True, export_triangulated_mesh=True, export_object_groups=False,
                                  export_material_groups=False, export_vertex_groups=False,
                                  export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y",
                                  global_scale=1.0, path_mode="STRIP")
            bpy.ops.export_scene.fbx(filepath=os.path.join(ex, "fbx", bid + ".fbx"), use_selection=True,
                                     object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                     apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                     mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP",
                                     add_leaf_bones=False)
            for ob in objs:
                ob.select_set(False)
            objects, mats, V, T, N = RB.read_obj(objp)
            by_name = {n_: f for n_, f in objects if f}
            geos = {g.name: g for g, ob in built[bid]}
            assert set(by_name) == set(geos), (bid, set(by_name) ^ set(geos))
            rows = {}
            for gname, g in geos.items():
                faces = by_name[gname]
                for corners, mt in faces:
                    for _, ti, _ in corners:
                        assert int(T[ti][0] * COLS) == pal[mt]["column"], (gname, mt)
                verts, tris = RB.build_mesh(faces, {}, V, T, N, color=False)
                fname = gname + ".mesh"
                RB.write_mesh(os.path.join(ex, "rbxmesh", fname), verts, tris, color=False)
                info = RB.check_mesh(os.path.join(ex, "rbxmesh", fname))
                assert info["faces"] == g.tris() == len(tris), (gname, info, g.tris())
                hx = pal[g.colours()[0]]["hex"].lstrip("#")
                row = {"mesh": fname, "group": g.group, "piece": g.piece, "part": ("M14_" + g.piece
                       if g.group != "Motion" else g.piece), "tris": info["faces"], "verts": info["verts"],
                       "bbox": [info["bbox_min"], info["bbox_max"]], "size": info["size"],
                       "pivot": [0.0, 0.0, 0.0], "emissive": False, "castShadow": False,
                       "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)], "colours": g.colours()}
                if g.group == "Motion":
                    spec = mover_spec(b, g.piece)
                    row.update({"pivot": r3(bl_to_rbx(spec["pivot"])), "axis": list(spec["axis"]),
                                "motion": {"motions": spec["motions"], "period": spec["period"],
                                           "phaseShift": spec.get("phase", 0.0)},
                                "ceiling": spec["ceiling"], "what": spec["what"]})
                    if spec.get("joint"):
                        row["joint"] = spec["joint"]
                else:
                    row.update({"contact": r3(bl_to_rbx(contacts[bid])), "ceiling": MARK[b["rarity"]]["ceiling"],
                                "what": "rarity mark (%s)" % b["rarity"]})
                rows[gname] = row
            # numbers from the written .mesh files (the same code --check runs)
            order = sorted(rows, key=lambda n_: (rows[n_]["group"] == "Motion", n_))
            rows = {k: rows[k] for k in order}
            res, pair_gap, top, box = analyse(cfg, b, pal, rows)
            for on, o in rows.items():
                o["bbox"] = res[on]["bbox"]
                if o["group"] == "Motion":
                    for k in ("swept_bbox", "clearance_min", "clearance_phases", "radius", "reach", "tip_speed"):
                        o[k] = res[on][k]
            assert_rules(cfg, b, rows, res, pair_gap, top, box, pal)
            bad, rep = inverted_islands(objp)
            assert not bad, (bid, "inside-out closed islands", bad)
            tm = sum(o["tris"] for o in rows.values() if o["group"] == "Motion")
            tk = sum(o["tris"] for o in rows.values() if o["piece"] == "Mark")
            man["buildings"][bid] = {
                "name": b["name"], "rarity": b["rarity"], "budget": BUDGET[b["rarity"]], "tris_v1": b["tris_v1"],
                "tris_detail": 0, "tris_mark": tk, "tris_motion": tm,
                "template": "Assets.Buildings/%s (from %s %s)" % (bid, b["manifest"], b["key"]),
                "texture_expected": tex, "collisionBox": [r3(box[0]), r3(box[1])], "top": round(top, 3),
                "moverSwept": pair_gap, "objects": rows}
            print("[%s] %-26s mark %3d tris at %s, motion %3d tris" % (cfg["set"], bid, tk,
                                                                     r3(bl_to_rbx(contacts[bid])), tm))
        with open(os.path.join(ex, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(man, indent=1) + "\n")
        write_luau(cfg, man)
        check(cfg)
        return man

    # ------------------------------------------------------------------ renders
    SNOW = ("E6ECF3", "D3E6D8", "C8DFCD")
    R2 = "_r2"   # round 2 (AD5b): new sheets get the suffix; the round-1 sheets are kept

    def new_scene(name, res, night=False, samples=32):
        old = bpy.data.scenes.get(name)
        if old:
            bpy.data.scenes.remove(old)
        sc = bpy.data.scenes.new(name)
        sc.render.engine = "BLENDER_EEVEE"
        sc.render.resolution_x, sc.render.resolution_y = res
        sc.render.resolution_percentage = 100
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        sc.view_settings.view_transform = "Standard"
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
        w = bpy.data.worlds.new("w_" + name)
        w.use_nodes = True
        bg = w.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (0.62, 0.80, 0.95, 1.0) if not night else (0.03, 0.04, 0.12, 1.0)
        bg.inputs["Strength"].default_value = 0.55 if not night else 0.5
        sc.world = w
        me = bpy.data.meshes.new("floor")
        s = 300.0
        me.from_pydata([(-s, -s, -0.02), (s, -s, -0.02), (s, s, -0.02), (-s, s, -0.02)], [], [(0, 1, 2, 3)])
        me.materials.append(flat_mat("g_snow" + ("_n" if night else ""), SNOW[0] if not night else "9AA6C4"))
        sc.collection.objects.link(bpy.data.objects.new("floor", me))
        sun = bpy.data.lights.new("sun_" + name, "SUN")
        sun.energy = 2.6 if not night else 0.35
        sun.angle = math.radians(6)
        so = bpy.data.objects.new("sun", sun)
        so.rotation_euler = (math.radians(48), 0.0, math.radians(145))
        sc.collection.objects.link(so)
        fill = bpy.data.lights.new("fill_" + name, "SUN")
        fill.energy = 0.7 if not night else 0.25
        fill.specular_factor = 0.0
        fo = bpy.data.objects.new("fill", fill)
        fo.rotation_euler = (math.radians(60), 0.0, math.radians(-110))
        sc.collection.objects.link(fo)
        set_glow(night)
        return sc

    def tile_floor(sc, x, y, half=3.95, night=False):
        me = bpy.data.meshes.new("tile")
        me.from_pydata([(-half, -half, 0), (half, -half, 0), (half, half, 0), (-half, half, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(flat_mat("g_tile" + ("_n" if night else ""), SNOW[1] if not night else "8E9DB8"))
        ob = bpy.data.objects.new("tile", me)
        ob.location = (x, y, 0.0)
        sc.collection.objects.link(ob)

    def place(sc, b, x, y, built=None, phase=None, with_addons=True, rest=False):
        """the shipped template (+ the add-ons; movers at a phase of their motion, or at rest)"""
        emp = bpy.data.objects.new("inst_" + b["id"], None)
        emp.location = (x, y, 0.0)
        sc.collection.objects.link(emp)
        for ob in load_template(b).objects:
            c = ob.copy()
            c.parent = emp
            sc.collection.objects.link(c)
        if with_addons and built and b["id"] in built:
            for g, ob in built[b["id"]]:
                c = ob.copy()
                c.parent = emp
                if g.group == "Motion" and phase is not None and not rest:
                    spec = mover_spec(b, g.piece)
                    R, t = motion_xf(spec["motions"], phase, tuple(spec["axis"]))
                    # Roblox-axes motion -> Blender axes: conjugate by the axis map
                    Rb = Matrix(R)
                    A = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))      # bl -> rbx
                    Rbl = A.inverted() @ Rb @ A
                    piv = Vector(spec["pivot"])
                    tb = Vector(rbx_to_bl(t))
                    M = Matrix.Translation(piv + tb) @ Rbl.to_4x4() @ Matrix.Translation(-piv)
                    c.matrix_parent_inverse = Matrix.Identity(4)
                    c.matrix_basis = M
                sc.collection.objects.link(c)
        return emp

    def look_cam(sc, loc, target, lens=None, ortho=None, vfov=None):
        cam = bpy.data.cameras.new("cam")
        if ortho is not None:
            cam.type = "ORTHO"
            cam.ortho_scale = ortho
        if lens is not None:
            cam.lens = lens
        if vfov is not None:
            cam.sensor_fit = "VERTICAL"
            cam.angle_y = math.radians(vfov)
        cam.clip_end = 3000
        co = bpy.data.objects.new("cam", cam)
        co.location = Vector(loc)
        co.rotation_euler = (Vector(target) - Vector(loc)).normalized().to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(co)
        sc.camera = co
        return co

    def orbit(dist, elev, az, target):
        e, a = math.radians(elev), math.radians(az)
        t = Vector(target)
        return t + Vector((dist * math.cos(e) * math.sin(a), dist * math.cos(e) * math.cos(a), dist * math.sin(e)))

    def cam_label(sc, cam, text, nx, ny, size=0.05, light=False, align="LEFT"):
        col = (0.92, 0.9, 0.75) if light else (0.10, 0.12, 0.22)
        m = flat_mat("lab_" + ("l" if light else "d"), "EBE6BF" if light else "1A1F38", emit=True)
        m.node_tree.nodes.get("Principled BSDF").inputs["Emission Strength"].default_value = 1.0
        cu = bpy.data.curves.new("label", "FONT")
        cu.body = text
        cu.align_x = align
        cu.align_y = "TOP"
        cu.size = size
        ob = bpy.data.objects.new("label", cu)
        ob.data.materials.append(m)
        ob.visible_shadow = False
        ob.parent = cam
        cd = cam.data
        rx, ry = sc.render.resolution_x, sc.render.resolution_y
        if cd.type == "ORTHO":
            hw = cd.ortho_scale / 2 if rx >= ry else cd.ortho_scale / 2 * rx / ry
            hh = hw * ry / rx
            z = -1.0
        else:
            hh = math.tan(cd.angle_y / 2) if cd.sensor_fit == "VERTICAL" else \
                (cd.sensor_width / 2 / cd.lens) * ry / rx if rx >= ry else cd.sensor_width / 2 / cd.lens
            hw = hh * rx / ry
            z = -1.0
        ob.location = (nx * 2 * hw, ny * 2 * hh, z)
        sc.collection.objects.link(ob)
        del col
        return ob

    def render(sc, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True, scene=sc.name)
        bpy.data.scenes.remove(sc)
        return path

    def stitch(paths, out, cols):
        import numpy as np
        arrs = []
        for p in paths:
            img = bpy.data.images.load(p, check_existing=False)
            a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(a)
            arrs.append(a.reshape(img.size[1], img.size[0], 4))
            bpy.data.images.remove(img)
        w = max(a.shape[1] for a in arrs)
        arrs = [a if a.shape[1] == w else np.concatenate(
            [a, np.ones((a.shape[0], w - a.shape[1], 4), dtype=np.float32)], axis=1) for a in arrs]
        rows = []
        for i in range(0, len(arrs), cols):
            row = arrs[i:i + cols]
            while len(row) < cols:
                row.append(np.ones_like(arrs[0]))
            rows.append(np.concatenate(row, axis=1))
        full = np.concatenate(list(reversed(rows)), axis=0)
        img = bpy.data.images.new("st", full.shape[1], full.shape[0], alpha=False)
        img.pixels.foreach_set(np.ascontiguousarray(full).ravel())
        img.filepath_raw = out
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        for p in paths:
            os.remove(p)
        return out

    def lineup(cfgs, built, path, night, with_addons, title):
        """the shipped Void line-up camera (hac_void_v2_high.r_sheet): ortho, elevation 10, from the front,
        10-stud spacing, target height 11.6"""
        ents = [(cfg, b) for cfg in cfgs for b in cfg["buildings"]]
        n = len(ents)
        sc = new_scene("lineup", (3000, 1800), night=night, samples=48)
        sp = 10.0
        xs = [(n - 1 - i - (n - 1) / 2) * sp for i in range(n)]
        for i, (cfg, b) in enumerate(ents):
            tile_floor(sc, xs[i], 0.0, night=night)
            place(sc, b, xs[i], 0.0, built, phase=None, with_addons=with_addons, rest=True)
        tgt = Vector((0, 0, 11.6))
        W = sp * n + 1.0
        cam = look_cam(sc, orbit(150.0, 10.0, 0.0, tgt), tgt, ortho=W)
        for i, (cfg, b) in enumerate(ents):
            cam_label(sc, cam, "%s\n%s" % (b["name"], b["rarity"]), -xs[i] / W, -0.445, size=0.42 * 2.0,
                      light=night, align="CENTER")
        cam_label(sc, cam, title, -0.49, 0.48, size=0.8, light=night)
        return render(sc, path)

    def mark_close(cfg, b, built, contacts, path, night=False, context=False):
        sc = new_scene("close", (900, 800), night=night, samples=48)
        tile_floor(sc, 0, 0, night=night)
        place(sc, b, 0, 0, built, rest=True)
        c = Vector(contacts[b["id"]])
        if context:
            h = b["box"][1][1]
            tgt = Vector((0, 0, h * 0.5))
            cam = look_cam(sc, orbit(h * 1.45 + 12.0, 28.0, -32.0, tgt), tgt, lens=50)
        else:
            tgt = c + Vector((0, 0, 0.45))
            az = b["mark"].get("view_az", -32.0)
            cam = look_cam(sc, orbit(b["mark"].get("view_dist", 6.0), 24.0, az, tgt), tgt, lens=50)
        cam_label(sc, cam, "%s (%s)%s" % (b["name"], b["rarity"], "" if context else ": M14_Mark"),
                  -0.48, 0.48, size=0.035, light=night)
        return render(sc, path)

    def mover_tile(cfg, b, built, piece, phase, path, rest=False):
        spec = mover_spec(b, piece)
        sc = new_scene("mover", (640, 600), samples=32)
        tile_floor(sc, 0, 0)
        place(sc, b, 0, 0, built, phase=phase, rest=rest)
        tgt = Vector(spec["view"]["target"])
        cam = look_cam(sc, orbit(spec["view"]["dist"], spec["view"].get("elev", 22.0), spec["view"].get("az", -30.0),
                                 tgt), tgt, lens=50)
        txt = "%s %s: %s" % (b["name"], piece, "rest pose (authored)" if rest else "phase %.2f" % phase)
        cam_label(sc, cam, txt, -0.48, 0.48, size=0.033)
        return render(sc, path)

    def renders(cfgs, built, contacts, tag):
        os.makedirs(EVID, exist_ok=True)
        out = []
        for night in (False, True):
            t = "night" if night else "day"
            a = lineup(cfgs, built, os.path.join(EVID, "_tmp_before.png"), night, False,
                       "BEFORE (shipped) - %s - shipped Void line-up camera (ortho, elevation 10)" % t)
            b_ = lineup(cfgs, built, os.path.join(EVID, "_tmp_after.png"), night, True,
                        "AFTER (+ M14_Mark, movers at rest) - %s" % t)
            out.append(stitch([a, b_], os.path.join(EVID, "AD5_lineup_before_after_%s%s.png" % (t, R2)), 1))
        for kind in ("close", "context"):
            tmp = []
            for cfg in cfgs:
                for b in cfg["buildings"]:
                    tmp.append(mark_close(cfg, b, built, contacts, os.path.join(EVID, "_tmp_%s_%s.png" % (kind, b["id"])),
                                          context=(kind == "context")))
            out.append(stitch(tmp, os.path.join(EVID, "AD5_marks_%s%s.png" % (kind, R2)), 4))
        for cfg in cfgs:            # round 2: one phases sheet per mover (every mover changed in round 2)
            for b in cfg["buildings"]:
                for mv in b.get("movers", []):
                    tmp = [mover_tile(cfg, b, built, mv["piece"], 0.0,
                                      os.path.join(EVID, "_tmp_mv_%s_%s_r.png" % (b["id"], mv["piece"])), rest=True)]
                    for k, ph in enumerate((0.0, 0.25, 0.5, 0.75)):
                        tmp.append(mover_tile(cfg, b, built, mv["piece"], ph,
                                              os.path.join(EVID, "_tmp_mv_%s_%s_%d.png" % (b["id"], mv["piece"], k))))
                    out.append(stitch(tmp, os.path.join(EVID, "AD5_phases_%s_%s%s.png" % (b["id"], mv["piece"], R2)),
                                      5))
        return out


# ====================================================================== CONFIG: the Void set
VOID_P = {"void_orrery_tower": (-0.95, -0.75), "void_eclipse_observatory": (0.0, -0.55),
          "void_constellation_palace": (0.0, -0.75), "void_nebula_conservatory": (0.0, -0.35)}


TUNE = {   # round 2 (AD5b) mover numbers, in one place (Blender axes)
    "planet": {"piv": (-0.95, -0.75, 13.45), "orbit": 1.85, "z": 13.45, "s": 1.5},
    "moon": {"piv": (0.0, -0.55, 14.5), "orbit": 1.96, "s": 2.0, "moon": "vd_violet", "crater": "vd_star_pale"},
    "comet": {"r": 1.05, "s": 1.5},
}


def _planet(cfg):
    T = TUNE["planet"]
    piv = T["piv"]
    return lambda g: build_planet(g, (piv[0], piv[1] + T["orbit"], T["z"]),
                                  {"planet": "flower_pink", "band": "flower_lilac", "moon": "vd_star_pale",
                                   "arm": "vd_brass_dark"}, s=T["s"])


def _nebula_vane(cfg):
    P = (0.0, -0.35, 13.62)
    return lambda g: build_comet_vane(g, P, {"collar": 0.12, "head": 0.68, "head_r": 0.27, "tail": 1.1,
                                             "tail_h": 0.16},
                                      {"head": "vd_gold", "arm": "vd_brass", "tail": "vd_star_pale"})


def _eclipse_moon(cfg):
    T = TUNE["moon"]
    return lambda g: build_moon(g, (T["piv"][0], T["piv"][1] + T["orbit"], T["piv"][2]),
                                {"moon": T["moon"], "crater": T["crater"], "star": "vd_gold"}, s=T["s"])


def _eclipse_vane(cfg):
    P = (-2.88, 2.3, 9.08)
    return lambda g: build_comet_vane(g, P, {"collar": 0.12, "head": 0.5, "head_r": 0.19, "tail": 0.62,
                                             "tail_h": 0.11, "arm_w": 0.03, "depth": 0.05},
                                      {"head": "vd_gold", "arm": "vd_brass", "tail": "vd_star_pale"})


def _palace_comet(cfg):
    T = TUNE["comet"]
    return lambda g: build_comet(g, (0.0, -0.75, 0.0), T["r"], 20.9, 90.0,
                                 {"head": "vd_gold", "tail": "vd_star_pale", "tail2": "vd_violet"}, s=T["s"])


def _palace_crescent(cfg):
    return lambda g: build_crescent(g, (3.18, 1.12, 11.78), {"moon": "vd_star_pale"})


VOID = {
    "theme": "void", "set": "void_m14d",
    "export": os.path.join(EXPORT_ROOT, "void_m14d"),
    "luau": os.path.join(PROJ, "studio", "VoidManifestM14D.luau"),
    "prefix": "rbxasset://HAC/void_m14d/",
    "generator": "art/blender/hac_void_m14d.py",
    "shipped_dirs": ["art/export/void_v1", "art/export/void_v2"],
    # round 2 (contract 5e ruling 2): spindle and ring in vd_iron (3B3F55, the near-black navy metal of all three Void
    # palettes); AD5b rendered it against vd_brass_dark (8F6024, the reviewer's pick): iron reads clearly darker
    # against vd_gold and the sky, brass_dark reads as one more brown-gold (AD5b_scratch/probe/cmp_orrery.png)
    "gold": "vd_gold", "metal": "vd_iron",
    "buildings": [
        {"id": "void_stargazer_cottage", "name": "Stargazer Cottage", "rarity": "Legendary", "tris_v1": 2386,
         "manifest": "void_v1/manifest.json", "kind": "assets", "key": "void_stargazer_cottage_full",
         "rbxdir": "void_v1",
         # round 2 (RA5 FAIL: behind the telescope, gold on brass): the deck rim on the +X front side (screen left),
         # under the raised objective end of the tube, sky behind it; the ray starts under the tube (zmax)
         "mark": {"at": (0.82, 0.28), "zmax": 10.0}},
        {"id": "void_comet_bakery", "name": "Comet Bakery", "rarity": "Legendary", "tris_v1": 2170,
         "manifest": "void_v2/manifest_legendary.json", "kind": "assets", "key": "void_comet_bakery_full",
         "rbxdir": "void_v2",
         # the barrel roof's ridge, at its front end (the comet vane stands mid-ridge, the chimney is not a roof)
         "mark": {"at": (0.0, 1.45)}},
        {"id": "void_moonwell_garden", "name": "Moonwell Garden", "rarity": "Legendary", "tris_v1": 2092,
         "manifest": "void_v2/manifest_legendary.json", "kind": "assets", "key": "void_moonwell_garden_full",
         "rbxdir": "void_v2",
         # a walled garden: the floating moon is the signature, both pines and the back pillars carry gold sparkle
         # finials, the front pillars lanterns: the moon gate's bare crown (front centre, its star sits lower on the face)
         "mark": {"peak": (0.0, 2.88, 0.08), "view_az": -20.0, "view_dist": 7.0}},
        {"id": "void_orrery_tower", "name": "Orrery Tower", "rarity": "Mythic", "tris_v1": 3114,
         "manifest": "void_v2/manifest_high.json", "kind": "buildings", "key": "void_orrery_tower", "rbxdir": "void_v2",
         # the keeper's study: the barrel roof's ridge at its front end (the tower top is the orrery)
         "mark": {"at": (1.7, 1.9)},
         "movers": [{"piece": "Planet", "make": _planet, "pivot": TUNE["planet"]["piv"], "axis": (0, 1, 0),
                     "motions": [{"type": "spin", "k": 1}], "period": 33.0, "ceiling": 80, "max_reach": 2.3,
                     "ruling_exception": "Planet: ruling 10's brass arm to the orrery centre is not built. The "
                                        "orrery's own pale moon hangs on an arm from the brown nut on the lantern cap "
                                        "(out at y 13.3 to 13.6), through the pale moon and up a curved arm into the "
                                        "rings; with the rings above and the cap below, every rigid arm from the axis "
                                        "to an orbit clear of the rings cuts it (three routes tried: straight, level "
                                        "then down, cranked under). 1.5x and 33 s as ruled; it still flies free",
                     "what": "a pink fifth planet (1.5x, round 2) with a pale moon on a fine arm, on an outer orbit "
                             "below the three rings (orbit radius 1.85 round the orrery axis)",
                     "view": {"target": (-0.95, -0.4, 14.6), "dist": 11.0, "elev": 20.0, "az": -25.0}}]},
        {"id": "void_nebula_conservatory", "name": "Nebula Conservatory", "rarity": "Mythic", "tris_v1": 3150,
         "manifest": "void_v2/manifest_high.json", "kind": "buildings", "key": "void_nebula_conservatory",
         "rbxdir": "void_v2",
         # round 2 (RA5 FAIL: lost in front of the gold-framed glass): the pink dome's shoulder beside the teal
         # lantern, +X front (screen left), orb and star against the sky
         "mark": {"at": (1.15, 0.55), "view_az": -38.0},
         "movers": [{"piece": "CometVane", "make": _nebula_vane, "pivot": (0.0, -0.35, 13.62), "axis": (0, 1, 0),
                     "motions": [{"type": "turn", "A": 30}], "period": 11.0, "ceiling": 50,
                     "joint": {"radius": 0.14, "y": [13.45, 13.79],
                               "why": "CometVane: its collar hugs the spire (gap 0.03) at y 13.46 to 13.78; joint "
                                      "exempt (ruling 10), clearance_min measured against the rest"},
                     "what": "a comet vane (gold star head on a brass arm, pale tail) round the spire over the teal "
                             "lantern, between the gold ball and the tilted ring; a brass collar round the spire "
                             "joins head and tail (round 2)",
                     "view": {"target": (0.0, -0.35, 13.9), "dist": 6.5, "elev": 18.0, "az": -20.0}}]},
        {"id": "void_eclipse_observatory", "name": "Eclipse Observatory", "rarity": "Celestial", "tris_v1": 3598,
         "manifest": "void_v2/manifest_high.json", "kind": "buildings", "key": "void_eclipse_observatory",
         "rbxdir": "void_v2",
         # round 2 (RA5 FAIL: its star sat on a drum wall star): the terrace has no seat clear of the drum's ornament
         # band and the dome rises straight off the drum (no cornice ledge: the ring would cut the dome), so the mark
         # sits on the dome's upper +X flank, left of the tripod leg, orb and star against the sky (zmax: the ray
         # starts under the eclipse disc)
         "mark": {"at": (1.55, -0.65), "zmax": 12.5, "view_az": -15.0, "view_dist": 8.0},
         "movers": [{"piece": "Moon", "make": _eclipse_moon, "pivot": TUNE["moon"]["piv"], "axis": (0, 1, 0),
                     # ruling 11 asks 2x, reach <= 2.2, 32 s. The tripod's front legs stand at radius 1.25 to 1.8
                     # from the dome axis at every height and its back leg crosses the axis, so a 2x moon (r 0.54)
                     # with reach <= 2.2 always cuts a leg. Closest legal: 2x kept, the orbit moved outside the legs
                     # (reach about 2.5) and the period lengthened so the tip stays under 0.45 (exception)
                     "motions": [{"type": "spin", "k": 1}], "period": 36.0, "ceiling": 48, "max_reach": 2.55,
                     "ruling_exception": "Moon: 2x as ruled, but reach about 2.5 (ruling: at most 2.2) and period 36 s "
                                        "(ruling: 32 s): inside 2.2 a 2x moon always cuts a tripod leg; at 36 s the "
                                        "tip stays under 0.45",
                     "what": "a violet moon with pale craters and a gold twinkle star (2x, round 2) circling the "
                             "crown tripod above the dome, between the struts and the eclipse disc",
                     "view": {"target": (0.0, -0.4, 14.4), "dist": 12.0, "elev": 20.0, "az": -25.0}},
                    {"piece": "CometVane", "make": _eclipse_vane, "pivot": (-2.88, 2.3, 9.08), "axis": (0, 1, 0),
                     "motions": [{"type": "turn", "A": 30}], "period": 11.0, "phase": 0.37, "ceiling": 40,
                     "joint": {"radius": 0.14, "y": [8.96, 9.2],
                               "why": "CometVane (Eclipse): its collar hugs the turret cone's tip (gap about 0.02 to "
                                      "0.03) at y 8.97 to 9.19; joint exempt (ruling 10), clearance_min measured "
                                      "against the rest"},
                     "what": "a comet vane on the tip of the right turret's violet cap, under its star finial; a "
                             "brass collar round the tip joins head and tail (round 2)",
                     "view": {"target": (-2.88, 2.3, 9.3), "dist": 4.5, "elev": 8.0, "az": 20.0}}]},
        {"id": "void_constellation_palace", "name": "Constellation Palace", "rarity": "Celestial", "tris_v1": 3874,
         "manifest": "void_v2/manifest_high.json", "kind": "buildings", "key": "void_constellation_palace",
         "rbxdir": "void_v2",
         # round 2 (RA5 FAIL: on the gold ledge among gold frames and constellation stars, ring touching the belfry):
         # the gallery ledge is 0.55 wide, too narrow for the 1.2 ring to clear the belfry; the gable apex is backed by
         # a lit lancet and a constellation line. The mark moves to the main roof's -X hip (screen right), between
         # the great spire and the right corner tower, against the sky; ring 0.09 clear of the spire
         "mark": {"at": (-1.74, -0.75), "view_az": -80.0, "view_dist": 8.0},
         "movers": [{"piece": "Comet", "make": _palace_comet, "pivot": (0.0, -0.75, 20.9), "axis": (0, 1, 0),
                     "motions": [{"type": "spin", "k": 1}], "period": 24.0, "ceiling": 60, "max_reach": 1.6,
                     "what": "a comet (gold star head, pale and violet tails; 1.5x, round 2) circling the great "
                             "spire, between the needle's gold rings and the constellation lines",
                     "view": {"target": (0.0, -0.75, 21.0), "dist": 9.0, "elev": 18.0, "az": -25.0}},
                    {"piece": "Crescent", "make": _palace_crescent, "pivot": (3.18, 1.12, 11.78), "axis": (0, 1, 0),
                     "motions": [{"type": "bob", "B": 0.30}], "period": 6.0, "phase": 0.37, "ceiling": 40,
                     "what": "a small pale crescent moon floating beside the lowest corner spire (front left), "
                             "bobbing up 0.30 (round 2, ruling 11)",
                     "view": {"target": (2.9, 1.12, 11.6), "dist": 6.0, "elev": 12.0, "az": -10.0}}]},
    ],
}
for _b in VOID["buildings"]:
    _m = json.load(open(os.path.join(EXPORT_ROOT, _b["manifest"]), encoding="utf-8"))
    _e = _m[_b["kind"]][_b["key"]]
    _b["box"] = (_e["bbox"][0], _e["bbox"][1])
    assert _e["tris"] == _b["tris_v1"], (_b["id"], _e["tris"])


def main(cfgs, mode, which=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    built, contacts = {}, {}
    for cfg in cfgs:
        bt, ct = build_all(cfg, which)
        built.update(bt)
        contacts.update(ct)
    for cfg in cfgs:
        for b in cfg["buildings"]:
            if b["id"] not in built:
                continue
            for g, ob in built[b["id"]]:
                print("[%s] %-38s %-6s tris %3d colours %s" % (cfg["set"], g.name, g.group, g.tris(), g.colours()))
            print("     contact (Blender) %s" % (r3(contacts[b["id"]]),))
    res = {}
    if mode in ("export", "all"):
        for cfg in cfgs:
            res[cfg["set"]] = export(cfg, built, contacts)
    if mode in ("renders", "all"):
        res["renders"] = renders(cfgs, built, contacts, mode)
    return res


if __name__ == "__main__":
    if IN_BLENDER:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        main([VOID], argv[0] if argv else "stats", argv[1:] or None)
    elif "--check" in sys.argv:
        check(VOID)
    else:
        print(__doc__)
