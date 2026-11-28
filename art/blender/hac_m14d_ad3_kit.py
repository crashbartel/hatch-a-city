"""Hatch a City - M14 Part 4 wave 3 ADD-ON kit (worker AD3: Victorian + Industrial). Theme-agnostic helpers shared by
art/blender/hac_victorian_m14d.py and art/blender/hac_industrial_m14d.py (contract docs/M14_PART4_CONTRACT.md 5d,
plan docs/m14/D5_detail_and_motion_two_list.md sections 1.2, 1.5, 2.3, 3.1, 3.2).

What it does (nothing here edits a shipped file):
  * the RARITY MARK (D5 2.3): Legendary orb on a spindle (48 tris, 0.6 tall), Mythic ringed orb (80, 0.8), Celestial
    star crown (120, 1.0); orb 0.36 wide, ring 0.6 wide tilted 20 degrees toward the front; orb / star in the theme's
    gold, ring and spindle in the theme's darker metal; built at a roof point found by a ray cast on the shipped mesh.
  * small primitives with explicit winding (bipyramid, orb, annulus, 3D star, swept ribbon, hex ring, pennant).
  * motion maths (D5 3.1): spin, flutter, turn, swing, slide, bob, as an angle about the piece's axis through its pivot.
  * EXACT clearance in plain Python on the exported .mesh files (vertex-triangle both ways, edge-edge, edge-triangle
    intersection), sampled over 16 (and 64) phases: the number written to the manifest is re-computed by --check.
  * export of the add-on objects only (OBJ + FBX per building, .mesh v2.00 per object, never a name ending _Base.mesh),
    the hac-addon-m14/1 manifest, the Luau ModuleScript, and the checks (v1 files byte-identical, triangle targets and
    ceilings, CollisionBox / top rule, clearance >= 0.08, no inside-out closed shape, Luau in sync).
  * evidence renders (line-ups before / after, mark close-ups, movers at 4 phases, detail before / after).

Coordinates: building code works in Blender design studs (front +Y, Z up, origin bottom centre, scale 1); the
manifest is in Roblox axes (x, y up, z = -Blender y), exactly as the v1 sets.
"""
import os, sys, json, math, struct, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
FORMAT = "hac-addon-m14/1"
CLEAR_MIN = 0.08          # studs, D5 1.5
TIP_MAX = 0.51            # art units per second: the spec ceiling (5e ruling 7: "about 0.45", ceiling 0.51; ruling 8:
                          # the pennant flutter's fastest moment is 1.42 x A x 2 pi / T, 7.0 to 7.6 s); > 0.45 is flagged
TIP_AIM = 0.45
MARK_TRIS = {"Legendary": 44, "Mythic": 80, "Celestial": 100}   # AD1 recipe; Celestial = contract 5e ruling 1 (AD4's)
MARK_H = {"Legendary": 0.6, "Mythic": 0.8, "Celestial": 1.0}   # D5 size; built x MARK_SCALE (2)
BAD_NAME_START = ("roof",)


def bl_to_rbx(p):
    return [round(p[0], 4) + 0.0, round(p[2], 4) + 0.0, round(-p[1], 4) + 0.0]


def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def guard_paths(theme):
    """every shipped v1 / v2 file of the theme + their generators, the shared kit and the theme's Luau manifests"""
    out = []
    for sub in ("_v1", "_v2"):
        root = os.path.join(PROJ, "art", "export", theme + sub)
        for dp, dn, fn in os.walk(root):
            for f in fn:
                out.append(os.path.relpath(os.path.join(dp, f), PROJ).replace("\\", "/"))
    cap = theme.capitalize()
    out += ["art/blender/hac_%s_v1.py" % theme, "art/blender/hac_%s_v2.py" % theme, "art/blender/hac_suburban_kit.py",
            "art/blender/hac_%s_v1.blend" % theme, "studio/%sManifest.luau" % cap, "studio/%sManifestV2.luau" % cap]
    return sorted(out)


def guard_hashes(theme):
    return {p: sha256(os.path.join(PROJ, p)) for p in guard_paths(theme)}


def baseline(theme):
    """hashes recorded by AD3 before any work (AD3_scratch/baseline_sha256.json), restricted to this theme"""
    p = os.path.join(PROJ, "AD3_scratch", "baseline_sha256.json")
    allh = json.load(open(p, encoding="utf-8"))
    return {k: v for k, v in allh.items() if k in set(guard_paths(theme))}


def assert_guard(theme, ref):
    now = guard_hashes(theme)
    assert set(now) == set(ref), ("a v1 / v2 file appeared or vanished", set(now) ^ set(ref))
    bad = [k for k in now if now[k] != ref[k]]
    assert not bad, ("shipped v1 / v2 files changed", bad)
    return len(now)


# ====================================================================== motion maths (D5 3.1), angle about the axis
def motion_angle(motions, phase):
    """radians about the piece axis for rotational motions; (angle, slide_offset, lift) in general"""
    w = 2 * math.pi * phase
    ang, slide, lift = 0.0, 0.0, 0.0
    for kind, v in motions.items():
        if kind == "spin":
            ang += 2 * math.pi * v * phase
        elif kind == "flutter":
            ang += math.radians(v) * (math.sin(w) + 0.3 * math.sin(3 * w + 1.1)) / 1.3
        elif kind == "turn":
            ang += math.radians(v) * math.sin(w + math.pi / 3)
        elif kind == "swing":
            ang += math.radians(v) * math.sin(w)
        elif kind == "slide":
            slide += v * (0.5 - 0.5 * math.cos(w))
        elif kind == "bob":
            lift += v * (0.5 - 0.5 * math.cos(2 * w))
        else:
            raise ValueError(kind)
    return ang, slide, lift


def reach_of(tris, pivot, axis):
    """round 2 (5e ruling 7): the largest distance of any vertex from the motion axis through the pivot"""
    best = 0.0
    for t in tris:
        for p in t:
            d = _sub(p, pivot)
            c = _cross(d, axis)
            best = max(best, math.sqrt(_dot(c, c)))
    return best


def max_ang_speed(motions, period, n=4000):
    """max |d angle / dt| in rad/s (numeric)"""
    best = 0.0
    for i in range(n):
        p0, p1 = i / n, (i + 1) / n
        a0 = motion_angle(motions, p0)[0]
        a1 = motion_angle(motions, p1)[0]
        best = max(best, abs(a1 - a0) / (period / n))
    return best


def rot_axis(p, piv, ax, ang):
    """rotate point p about the axis through piv with unit direction ax by ang (Rodrigues, right-handed)"""
    x, y, z = p[0] - piv[0], p[1] - piv[1], p[2] - piv[2]
    c, s = math.cos(ang), math.sin(ang)
    kx, ky, kz = ax
    d = kx * x + ky * y + kz * z
    cx, cy, cz = ky * z - kz * y, kz * x - kx * z, kx * y - ky * x
    return (x * c + cx * s + kx * d * (1 - c) + piv[0], y * c + cy * s + ky * d * (1 - c) + piv[1],
            z * c + cz * s + kz * d * (1 - c) + piv[2])


def pose_point(p, mv, phase):
    ang, slide, lift = motion_angle(mv["motions"], phase)
    q = rot_axis(p, mv["pivot"], mv["axis"], ang) if ang else tuple(p)
    if slide:
        sa = mv.get("slideAxis", mv["axis"])
        q = (q[0] + sa[0] * slide, q[1] + sa[1] * slide, q[2] + sa[2] * slide)
    if lift:
        q = (q[0], q[1] + lift, q[2])
    return q


# ====================================================================== .mesh reading + exact distances (plain Python)
def read_mesh(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P = [struct.unpack_from("<3f", data, 25 + vsize * i) for i in range(nv)]
    off = 25 + vsize * nv
    F = [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]
    return P, F


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def pt_tri_d2(p, a, b, c):
    """squared distance from p to triangle abc (Ericson, Real-Time Collision Detection 5.1.5)"""
    ab, ac, ap = _sub(b, a), _sub(c, a), _sub(p, a)
    d1, d2 = _dot(ab, ap), _dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        q = a
    else:
        bp = _sub(p, b)
        d3, d4 = _dot(ab, bp), _dot(ac, bp)
        if d3 >= 0 and d4 <= d3:
            q = b
        else:
            vc = d1 * d4 - d3 * d2
            if vc <= 0 and d1 >= 0 and d3 <= 0:
                v = d1 / (d1 - d3)
                q = (a[0] + ab[0] * v, a[1] + ab[1] * v, a[2] + ab[2] * v)
            else:
                cp = _sub(p, c)
                d5, d6 = _dot(ab, cp), _dot(ac, cp)
                if d6 >= 0 and d5 <= d6:
                    q = c
                else:
                    vb = d5 * d2 - d1 * d6
                    if vb <= 0 and d2 >= 0 and d6 <= 0:
                        w = d2 / (d2 - d6)
                        q = (a[0] + ac[0] * w, a[1] + ac[1] * w, a[2] + ac[2] * w)
                    else:
                        va = d3 * d6 - d5 * d4
                        if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
                            w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
                            q = (b[0] + (c[0] - b[0]) * w, b[1] + (c[1] - b[1]) * w, b[2] + (c[2] - b[2]) * w)
                        else:
                            den = 1.0 / (va + vb + vc)
                            v, w = vb * den, vc * den
                            q = (a[0] + ab[0] * v + ac[0] * w, a[1] + ab[1] * v + ac[1] * w, a[2] + ab[2] * v + ac[2] * w)
    d = _sub(p, q)
    return _dot(d, d)


def seg_seg_d2(p1, q1, p2, q2):
    """squared distance between segments p1q1 and p2q2 (Ericson 5.1.9)"""
    d1, d2, r = _sub(q1, p1), _sub(q2, p2), _sub(p1, p2)
    a, e, f = _dot(d1, d1), _dot(d2, d2), _dot(d2, r)
    eps = 1e-12
    if a <= eps and e <= eps:
        return _dot(r, r)
    if a <= eps:
        s, t = 0.0, min(1.0, max(0.0, f / e))
    else:
        c = _dot(d1, r)
        if e <= eps:
            t, s = 0.0, min(1.0, max(0.0, -c / a))
        else:
            b = _dot(d1, d2)
            den = a * e - b * b
            s = min(1.0, max(0.0, (b * f - c * e) / den)) if den > eps else 0.0
            t = (b * s + f) / e
            if t < 0:
                t, s = 0.0, min(1.0, max(0.0, -c / a))
            elif t > 1:
                t, s = 1.0, min(1.0, max(0.0, (b - c) / a))
    c1 = (p1[0] + d1[0] * s, p1[1] + d1[1] * s, p1[2] + d1[2] * s)
    c2 = (p2[0] + d2[0] * t, p2[1] + d2[1] * t, p2[2] + d2[2] * t)
    d = _sub(c1, c2)
    return _dot(d, d)


def seg_hits_tri(p, q, a, b, c):
    """True when segment pq crosses triangle abc (Moller-Trumbore, both sides)"""
    d = _sub(q, p)
    e1, e2 = _sub(b, a), _sub(c, a)
    h = _cross(d, e2)
    det = _dot(e1, h)
    if abs(det) < 1e-12:
        return False
    inv = 1.0 / det
    s = _sub(p, a)
    u = _dot(s, h) * inv
    if u < 0 or u > 1:
        return False
    qq = _cross(s, e1)
    v = _dot(d, qq) * inv
    if v < 0 or u + v > 1:
        return False
    t = _dot(e2, qq) * inv
    return 0.0 <= t <= 1.0


def _aabb(pts):
    return ([min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)])


def _near(box, pts, cut):
    lo, hi = box
    return all(min(p[i] for p in pts) <= hi[i] + cut and max(p[i] for p in pts) >= lo[i] - cut for i in range(3))


class Geo:
    """a triangle soup with its vertices and unique edges"""

    def __init__(self, tris):
        self.tris = tris
        vs, es = {}, set()
        for t in tris:
            for k in range(3):
                vs[t[k]] = 1
                a, b = t[k], t[(k + 1) % 3]
                es.add((a, b) if a < b else (b, a))
        self.verts = list(vs)
        self.edges = list(es)


def mesh_tris(path):
    P, F = read_mesh(path)
    return [(tuple(P[a]), tuple(P[b]), tuple(P[c])) for a, b, c in F]


def clearance(mover_tris, static_tris, mv, phases, cut=0.6):
    """smallest distance between the posed mover and the static triangles over the phases (exact for distances
    below `cut`; returns `cut` when nothing static is that close). 0.0 when they intersect."""
    swept = [pose_point(p, mv, ph) for ph in phases for t in mover_tris for p in t]
    sbox = _aabb(swept)
    near_static = [t for t in static_tris if _near(sbox, t, cut)]
    best = cut * cut
    for ph in phases:
        mt = [tuple(pose_point(p, mv, ph) for p in t) for t in mover_tris]
        box = _aabb([p for t in mt for p in t])
        st = [t for t in near_static if _near(box, t, cut)]
        if not st:
            continue
        mg, sg = Geo(mt), Geo(st)
        for e in mg.edges:
            for t in st:
                if seg_hits_tri(e[0], e[1], *t):
                    return 0.0
        for e in sg.edges:
            for t in mt:
                if seg_hits_tri(e[0], e[1], *t):
                    return 0.0
        for p in mg.verts:
            for t in st:
                d = pt_tri_d2(p, *t)
                if d < best:
                    best = d
        for p in sg.verts:
            for t in mt:
                d = pt_tri_d2(p, *t)
                if d < best:
                    best = d
        for e1 in mg.edges:
            for e2 in sg.edges:
                d = seg_seg_d2(e1[0], e1[1], e2[0], e2[1])
                if d < best:
                    best = d
    return math.sqrt(best)


def swept_bbox(mover_tris, mv, phases):
    pts = [pose_point(p, mv, ph) for ph in phases for t in mover_tris for p in t]
    lo, hi = _aabb(pts)
    return [[round(v, 3) for v in lo], [round(v, 3) for v in hi]]


def inverted_islands(obj_path):
    """closed mesh islands of an OBJ whose faces point inwards (negative signed volume); same test as
    art/blender/hac_medieval_v2.py inverted_islands (copied, that file imports another theme)"""
    verts, faces, mat = [], [], None
    with open(obj_path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("v "):
                verts.append(tuple(float(t) for t in line.split()[1:4]))
            elif line.startswith("usemtl "):
                mat = line.split()[1].split(".")[0]
            elif line.startswith("f "):
                faces.append(([int(t.split("/")[0]) - 1 for t in line.split()[1:]], mat))
    parent = list(range(len(verts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for idx, _ in faces:
        for j in idx[1:]:
            a, b = find(idx[0]), find(j)
            if a != b:
                parent[a] = b
    isl = {}
    for idx, m in faces:
        isl.setdefault(find(idx[0]), []).append((idx, m))
    bad, open_n = [], 0
    for fs in isl.values():
        edges = {}
        vol = 0.0
        for idx, m in fs:
            for k in range(len(idx)):
                e = (idx[k], idx[(k + 1) % len(idx)])
                edges[e] = edges.get(e, 0) + 1
            p0 = verts[idx[0]]
            for k in range(1, len(idx) - 1):
                p1, p2 = verts[idx[k]], verts[idx[k + 1]]
                vol += (p0[0] * (p1[1] * p2[2] - p1[2] * p2[1]) - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0])
                        + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0])) / 6.0
        closed = all(edges.get((b, a), 0) == n for (a, b), n in edges.items())
        if not closed:
            open_n += 1
        if closed and vol < -1e-6:
            bad.append((sorted({m for _, m in fs}), round(vol, 4)))
    return bad, open_n


# ====================================================================== converter + manifest + checks (plain Python)
def static_for(v1static, rbx, objects, mover):
    """what a mover's clearance is measured against: every v1 mesh, every other add-on piece of the building (the
    other mover at rest) EXCEPT the pieces listed in its `clearanceExempt` (the joint of 5e ruling 10: the sleeve
    round its own pole; listed in the manifest's `exceptions`)"""
    ex = set(mover.get("clearanceExempt", []))
    st = list(v1static)
    for o2 in objects.values():
        if o2 is not mover and o2["piece"] not in ex:
            st += mesh_tris(os.path.join(rbx, o2["mesh"]))
    return st


def convert_and_measure(ctx, build):
    """build = the json written by the Blender side (objects per building with group / piece / motion meta).
    Writes rbxmesh/*.mesh, measures tris / bboxes / clearance, returns the manifest dict."""
    K = ctx["K"]
    tool = K._load_rbx_tool()
    exp = ctx["export"]
    rbx = os.path.join(exp, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for f in os.listdir(rbx):
        if f.endswith(".mesh"):
            os.remove(os.path.join(rbx, f))
    pal = {c["name"]: c for c in build["palette"]}
    v1m = json.load(open(os.path.join(ctx["v1_export"], "manifest.json"), encoding="utf-8"))
    man = {"format": FORMAT, "set": ctx["set"], "theme": ctx["theme"],
           "mesh_id_prefix": "rbxasset://HAC/%s/" % ctx["set"],
           "generator": "%s + art/blender/hac_m14d_ad3_kit.py (+ %s and art/blender/hac_suburban_kit.py read-only; "
                        "Blender %s)" % (ctx["generator"], ctx["v1_generator"], build["blender"]),
           "axes": "as v1 (Roblox axes, studs, front -Z, origin bottom centre; vertices carry the offsets, every "
                   "Part sits at the template's identity CFrame like the v1 parts)",
           "texture": "the template's own Base TextureId (the v1 palette %s; snow swap works as for the Base)"
                      % v1m["texture"],
           "copy": "art/export/%s/rbxmesh/*.mesh into <Studio content>/HAC/%s/ (no palette copy: add-ons use the "
                   "template's Base texture)" % (ctx["set"], ctx["set"]),
           "palette_columns": "v1 palette of %s (columns unchanged; no new colour)" % ctx["v1_set"],
           "partNames": "group Base / stage1_lights / stage2_extras: Part 'M14_<piece>'; group Motion: Part '<piece>' "
                        "in the new child Model 'Motion' (PivotOffset = pivot)",
           "ruling": "contract 5d: detail targets cut by 20 %% and used as ceilings; marks outside the rarity budgets",
           "markShapes": build["markShapes"], "exceptions": ctx.get("exceptions", {}), "buildings": {}}
    for bid, e in build["buildings"].items():
        vb = v1m["buildings"][bid]
        lo_box, hi_box = vb["bbox"]
        objects, _, V, T, N = tool.read_obj(os.path.join(exp, e["obj"]))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
        out = {"name": vb["name"], "rarity": vb["rarity"], "budget": vb["budget"], "tris_v1": vb["tris"],
               "collisionBox": vb["bbox"], "top": hi_box[1], "objects": {}}
        sums = {"detail": 0, "mark": 0, "motion": 0, "motion_static": 0}
        for oname in sorted(by_name, key=lambda n: (["Base", "stage1_lights", "stage2_extras", "Motion"].index(
                e["objects"][n]["group"]), n)):
            faces = by_name[oname]
            meta = e["objects"][oname]
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None and int(T[ti][0] * 64) == pal[mat]["column"], (oname, mat)
            verts, tris = tool.build_mesh(faces, {}, V, T, N, color=False)
            fname = oname + ".mesh"
            assert not fname.endswith("_Base.mesh")
            path = os.path.join(rbx, fname)
            tool.write_mesh(path, verts, tris, color=False)
            info = tool.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == len(tris) == sum(len(c) - 2 for c, _ in faces)
            assert K.signed_volume(path) > 0, (fname, "negative / zero total volume")
            uvs, rf = K.read_mesh_uvs(path)
            assert {int(uvs[i][0] * 64) for f in rf for i in f} == {pal[m]["column"] for _, m in faces}, fname
            cols = meta["colours"]
            hx = pal[cols[0]]["hex"].lstrip("#")
            o = {"mesh": fname, "group": meta["group"], "piece": meta["piece"],
                 "part": meta["piece"] if meta["group"] == "Motion" else "M14_" + meta["piece"],
                 "kind": meta["kind"], "tris": info["faces"], "verts": info["verts"],
                 "bbox": [info["bbox_min"], info["bbox_max"]], "size": info["size"],
                 "pivot": meta.get("pivot", [0.0, 0.0, 0.0]), "emissive": meta["emissive"],
                 "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)], "colours": cols}
            if meta["group"] == "Motion":
                o.update({k: meta[k] for k in ("axis", "motions", "period", "phaseShift", "tipRadius")})
                if meta.get("clearanceExempt"):
                    o["clearanceExempt"] = list(meta["clearanceExempt"])
            out["objects"][oname] = o
            sums[meta["kind"]] += info["faces"]
        # motion: swept boxes + exact clearance against the v1 meshes and every static add-on of this building
        v1static = []
        for gname, ob in vb["objects"].items():
            v1static += mesh_tris(os.path.join(ctx["v1_export"], "rbxmesh", ob["mesh"]))
        movers = {n: o for n, o in out["objects"].items() if o["group"] == "Motion"}
        for oname, o in movers.items():
            mv = {"pivot": o["pivot"], "axis": o["axis"], "motions": o["motions"]}
            mt = mesh_tris(os.path.join(rbx, o["mesh"]))
            static = static_for(v1static, rbx, out["objects"], o)   # the other mover at rest counts as static
            p16 = [i / 16 for i in range(16)]
            p64 = [i / 64 for i in range(64)]
            o["swept_bbox"] = swept_bbox(mt, mv, p64)
            o["clearance_min"] = round(clearance(mt, static, mv, p16), 3)
            o["clearance_min_64"] = round(clearance(mt, static, mv, p64), 3)
            o["reach"] = round(reach_of(mt, o["pivot"], o["axis"]), 3)
            o["tipRadius"] = o["reach"]
            o["tipSpeedMax"] = round(max_ang_speed(o["motions"], o["period"]) * o["reach"], 3)
        out.update({"tris_detail": sums["detail"], "ceiling_detail": e["ceiling_detail"], "tris_mark": sums["mark"],
                    "tris_motion": sums["motion"], "tris_motion_static": sums["motion_static"],
                    "tris_after": vb["tris"] + sums["detail"] + sums["motion"] + sums["motion_static"],
                    "mark": e["mark"]})
        man["buildings"][bid] = out
    man["order"] = [b for b in ctx["order"] if b in man["buildings"]]
    man["v1Guard"] = {"files": len(ctx["guard"]), "sha256": ctx["guard"]}
    return man


def write_outputs(ctx, man):
    p = os.path.join(ctx["export"], "manifest.json")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    with open(ctx["luau"], "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by %s from art/export/%s/manifest.json (format %s). Do not hand-edit.\n"
                 % (ctx["generator"], ctx["set"], FORMAT))
        fh.write("return [==[" + compact + "]==]\n")


def check(ctx, recompute=True):
    """the --check: v1 files unchanged, every .mesh re-read, tris / ceilings / marks, box + top rule, clearance
    (re-computed from the .mesh files), names, no inside-out closed shape, Luau in sync"""
    K = ctx["K"]
    tool = K._load_rbx_tool()
    exp = ctx["export"]
    man = json.load(open(os.path.join(exp, "manifest.json"), encoding="utf-8"))
    assert man["format"] == FORMAT and man["set"] == ctx["set"]
    assert isinstance(man.get("exceptions"), dict) and man.get("markShapes"), "markShapes / exceptions (5e ruling 4)"
    n_guard = assert_guard(ctx["theme"], man["v1Guard"]["sha256"])
    base = baseline(ctx["theme"])
    assert base == man["v1Guard"]["sha256"], "manifest guard differs from the pre-work baseline"
    rbx = os.path.join(exp, "rbxmesh")
    listed = {o["mesh"] for b in man["buildings"].values() for o in b["objects"].values()}
    disk = {f for f in os.listdir(rbx)}
    assert listed == disk, ("stray / missing files in rbxmesh", listed ^ disk)
    assert not any(f.endswith("_Base.mesh") for f in disk)
    v1m = json.load(open(os.path.join(ctx["v1_export"], "manifest.json"), encoding="utf-8"))
    pidx = {c["name"]: c["column"] for c in v1m["palette"]}
    assert set(man["order"]) == set(ctx["spec"]), ("building set", set(man["order"]) ^ set(ctx["spec"]))
    rows = []
    for bid in man["order"]:
        b = man["buildings"][bid]
        sp = ctx["spec"][bid]
        vb = v1m["buildings"][bid]
        lo_box, hi_box = vb["bbox"]
        assert b["collisionBox"] == vb["bbox"] and b["rarity"] == sp["rarity"] == vb["rarity"], bid
        bad, n_open = inverted_islands(os.path.join(exp, "obj", bid + "_m14.obj"))
        assert not bad, (bid, "inside-out closed shapes", bad)
        kinds = {"detail": 0, "mark": 0, "motion": 0, "motion_static": 0}
        pieces = set()
        for oname, o in b["objects"].items():
            p = os.path.join(rbx, o["mesh"])
            info = tool.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36, oname
            assert K.signed_volume(p) > 0, oname
            uvs, rf = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * 64) for f in rf for i in f} == {pidx[c] for c in o["colours"]}, oname
            assert o["emissive"] == all(c in ("lit", "lit_warm") for c in o["colours"]), oname
            if o["emissive"]:
                assert o["colours"] == ["lit_warm"], oname
            assert o["group"] in ("Base", "stage1_lights", "stage2_extras", "Motion"), oname
            assert (o["group"] == "stage1_lights") == (o["emissive"] and o["group"] != "Motion"), oname
            pc = o["piece"]
            assert not pc.lower().startswith(BAD_NAME_START) and "stage" not in pc.lower() and pc != "Mesh", pc
            assert o["part"] == (pc if o["group"] == "Motion" else "M14_" + pc)
            pieces.add(pc)
            kinds[o["kind"]] += o["tris"]
            lo, hi = o["bbox"] if o["group"] != "Motion" else o["swept_bbox"]
            for i in range(3):
                assert lo[i] >= lo_box[i] - 1e-3 and hi[i] <= hi_box[i] + 1e-3, (oname, "outside CollisionBox", i,
                                                                                  lo, hi, vb["bbox"])
            assert hi[1] <= hi_box[1] + 1e-3, (oname, "above the building top")
            if o["group"] == "Motion":
                ms = sp["movers"][pc]
                assert o["motions"] == ms["motions"] and abs(o["period"] - ms["period"]) < 1e-9, (oname, "motion")
                assert o["tris"] <= ms["tris"], (oname, "mover tris", o["tris"], ms["tris"])
                assert o["clearance_min"] >= CLEAR_MIN and o["clearance_min_64"] >= CLEAR_MIN, (oname, "clearance")
                assert o["tipSpeedMax"] <= TIP_MAX + 1e-6, (oname, "tip speed", o["tipSpeedMax"])
                for k, v in o["motions"].items():
                    if k == "spin":
                        assert float(v).is_integer() and o["period"] / abs(v) >= 5.0, (oname, "spin")
                    if k == "flutter":
                        assert v <= 25
                ex = o.get("clearanceExempt", [])
                for pc_ex in ex:          # a joint exemption is declared in the manifest's `exceptions` (5e ruling 10)
                    assert pc_ex in {o2["piece"] for o2 in b["objects"].values()}, (oname, "exempt piece", pc_ex)
                    assert pc in man["exceptions"].get(bid, {}), (oname, "joint exemption not listed in exceptions")
                mt = mesh_tris(p)
                assert abs(reach_of(mt, o["pivot"], o["axis"]) - o["reach"]) < 2e-3, (oname, "reach")
                assert abs(max_ang_speed(o["motions"], o["period"]) * o["reach"] - o["tipSpeedMax"]) < 2e-3, oname
                if recompute:
                    mv = {"pivot": o["pivot"], "axis": o["axis"], "motions": o["motions"]}
                    v1static = []
                    for ob in vb["objects"].values():
                        v1static += mesh_tris(os.path.join(ctx["v1_export"], "rbxmesh", ob["mesh"]))
                    static = static_for(v1static, rbx, b["objects"], o)
                    c16 = clearance(mt, static, mv, [i / 16 for i in range(16)])
                    assert abs(c16 - o["clearance_min"]) < 2e-3 and c16 >= CLEAR_MIN, (oname, "clearance", c16)
                    assert swept_bbox(mt, mv, [i / 64 for i in range(64)]) == o["swept_bbox"], (oname, "swept")
        assert kinds["mark"] == MARK_TRIS[sp["rarity"]] == b["tris_mark"], (bid, "mark tris", kinds["mark"])
        mk = [o for o in b["objects"].values() if o["piece"] == "Mark"][0]
        assert mk["group"] == "Base" and abs(mk["bbox"][1][1] - b["mark"]["roofY"] - 2 * MARK_H[sp["rarity"]]) < 0.01, (
            bid, "mark height", mk["bbox"][1][1] - b["mark"]["roofY"])
        assert kinds["detail"] == b["tris_detail"] <= sp["ceiling"], (bid, "detail over the ceiling", kinds["detail"])
        assert set(sp["movers"]) <= pieces, (bid, "missing mover", set(sp["movers"]) - pieces)
        assert b["tris_v1"] + kinds["detail"] + kinds["motion"] + kinds["motion_static"] <= b["budget"], bid
        rows.append((bid, sp["rarity"], kinds["mark"], kinds["detail"], sp["ceiling"], kinds["motion"],
                     kinds["motion_static"], min([o["clearance_min"] for o in b["objects"].values()
                                                  if o["group"] == "Motion"] or [None]) if any(
                         o["group"] == "Motion" for o in b["objects"].values()) else "-"))
    luau = open(ctx["luau"], encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == man, "%s out of sync with manifest.json" % ctx["luau"]
    for r in rows:
        print("  %-24s %-9s mark %3d  detail %3d / %3d  motion %3d (+%2d static)  clearance %s" % r)
    print("[%s] check OK: %d v1/v2 files byte-identical, %d .mesh files, manifest + Luau in sync"
          % (ctx["set"], n_guard, len(disk)))
    return True


# ====================================================================== Blender side
try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    from mathutils.bvhtree import BVHTree
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

if IN_BLENDER:
    def setup(K, v1_export, palette_file):
        """fresh file; palette materials sampling the SHIPPED v1 palette PNG (loaded read-only, never written)"""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        img = bpy.data.images.load(os.path.join(v1_export, palette_file))
        mats = K.make_materials(img)
        m = bpy.data.materials.get("lit_warm")
        bs = m.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Emission Strength"].default_value = 0.55
        return mats

    def import_v1(K, v1_export, bid, mats):
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=os.path.join(v1_export, "obj", bid + ".obj"), forward_axis="NEGATIVE_Z",
                              up_axis="Y")
        coll = bpy.data.collections.new(bid)
        bpy.context.scene.collection.children.link(coll)
        for ob in [o for o in bpy.data.objects if o not in before]:
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            coll.objects.link(ob)
            for slot in ob.material_slots:
                nm = slot.material.name.split(".")[0] if slot.material else ""
                if nm in mats:
                    slot.material = mats[nm]
            ob.data.transform(ob.matrix_basis)
            ob.matrix_basis = Matrix.Identity(4)
            ob["hac_group"] = ob.name[len(bid) + 1:].split(".")[0]
            ob["hac_addon"] = 0
        return coll

    def v1_object(bid, group="Base"):
        return [o for o in bpy.data.collections[bid].objects if o.get("hac_addon") == 0
                and o["hac_group"] == group][0]

    def roof_z(bid, x, y, groups=("Base",)):
        """highest surface z of the shipped mesh under (x, y) (ray from above)"""
        best = None
        for ob in bpy.data.collections[bid].objects:
            if ob.get("hac_addon") != 0 or ob["hac_group"] not in groups:
                continue
            me = ob.data
            bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
            hit = bvh.ray_cast(Vector((x, y, 200.0)), Vector((0, 0, -1)))
            if hit[0] is not None and (best is None or hit[0].z > best):
                best = hit[0].z
        assert best is not None, (bid, x, y, "no roof under this point")
        return best

    # ------------------------------------------------------------------ explicit-winding primitives
    def _face(b, vs, mat):
        f = b.bm.faces.new(vs)
        f.material_index = b_pidx(mat)
        f.smooth = False
        f[b.keep] = 1
        return f

    _PIDX = {}

    def b_pidx(mat):
        return _PIDX[mat]

    def orient(b, faces):
        """flip a closed shell so its signed volume is positive"""
        vol = 0.0
        for f in faces:
            p0 = f.verts[0].co
            for k in range(1, len(f.verts) - 1):
                vol += p0.dot(f.verts[k].co.cross(f.verts[k + 1].co)) / 6.0
        if vol < 0:
            bmesh.ops.reverse_faces(b.bm, faces=faces)
        return abs(vol)

    def shell(b, pts, faces, mats, M=None):
        """closed shell from local points + index faces (consistent winding), each face its colour; oriented"""
        M = M or Matrix.Identity(4)
        vs = [b.bm.verts.new(M @ Vector(p)) for p in pts]
        fs = []
        for i, fi in enumerate(faces):
            fs.append(_face(b, [vs[k] for k in fi], mats if isinstance(mats, str) else mats[i]))
        orient(b, fs)
        return fs

    def bipyramid(b, M, n, r, z_lo, z_mid, z_hi, mat, rot=0.0):
        pts = [(r * math.cos(math.radians(rot) + 2 * math.pi * i / n), r * math.sin(math.radians(rot) + 2 * math.pi * i / n),
                z_mid) for i in range(n)] + [(0, 0, z_lo), (0, 0, z_hi)]
        faces = [(i, (i + 1) % n, n + 1) for i in range(n)] + [((i + 1) % n, i, n) for i in range(n)]
        return shell(b, pts, faces, mat, M)

    def orb(b, M, rr, zr, rp, mat, n=10):
        """UV orb: n segments, 3 rows (poles + two rings at +-zr of radius rr, poles at +-rp): 4n tris"""
        pts = [(rr * math.cos(2 * math.pi * i / n), rr * math.sin(2 * math.pi * i / n), -zr) for i in range(n)]
        pts += [(rr * math.cos(2 * math.pi * i / n), rr * math.sin(2 * math.pi * i / n), zr) for i in range(n)]
        pts += [(0, 0, -rp), (0, 0, rp)]
        faces = [(n + i, n + (i + 1) % n, 2 * n + 1) for i in range(n)]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        faces += [((i + 1) % n, i, 2 * n) for i in range(n)]
        return shell(b, pts, faces, mat, M)

    def annulus(b, M, ri, ro, mat, n=8):
        """flat ring, zero thickness, two single-sided faces per segment (top up, bottom down): 4n tris"""
        top = [b.bm.verts.new(M @ Vector((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), 0)))
               for r in (ri, ro) for i in range(n)]
        bot = [b.bm.verts.new(M @ Vector((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), 0)))
               for r in (ri, ro) for i in range(n)]
        up = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
        for i in range(n):
            j = (i + 1) % n
            f = _face(b, [top[i], top[n + i], top[n + j], top[j]], mat)
            f.normal_update()
            assert f.normal.dot(up) > 0.99
            g = _face(b, [bot[j], bot[n + j], bot[n + i], bot[i]], mat)
            g.normal_update()
            assert g.normal.dot(up) < -0.99

    def star3d(b, M, ro, ri, t, d, mat):
        """5-point star facing +Y: rim band (thickness 2t) + a pyramid front and back (apex depth d): 40 tris"""
        rim = []
        for k in range(10):
            a = math.radians(90 + 36 * k)
            r = ro if k % 2 == 0 else ri
            rim.append((r * math.cos(a), r * math.sin(a)))
        pts = [(x, t, z) for x, z in rim] + [(x, -t, z) for x, z in rim] + [(0, d, 0), (0, -d, 0)]
        faces = [(k, (k + 1) % 10, 20) for k in range(10)]
        faces += [(10 + (k + 1) % 10, 10 + k, 21) for k in range(10)]
        faces += [(10 + k, 10 + (k + 1) % 10, (k + 1) % 10, k) for k in range(10)]
        return shell(b, pts, faces, mat, M)

    def star_bipyramid(b, M, ro, ri, d, mat):
        """flat-rim 5-point star bipyramid facing +Y: 20 tris"""
        rim = []
        for k in range(10):
            a = math.radians(90 + 36 * k)
            r = ro if k % 2 == 0 else ri
            rim.append((r * math.cos(a), 0.0, r * math.sin(a)))
        pts = rim + [(0, d, 0), (0, -d, 0)]
        faces = [(k, (k + 1) % 10, 10) for k in range(10)] + [((k + 1) % 10, k, 11) for k in range(10)]
        return shell(b, pts, faces, mat, M)

    def prism_pts(b, M, poly, t, mats, cap=None):
        """closed prism from a convex (u, v) polygon in the local XZ plane, thickness 2t along local Y"""
        n = len(poly)
        pts = [(u, t, v) for u, v in poly] + [(u, -t, v) for u, v in poly]
        faces = [tuple(range(n)), tuple(n + k for k in reversed(range(n)))]
        faces += [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)]
        mm = mats if not isinstance(mats, str) else [mats] * len(faces)
        if cap:
            mm = [cap, cap] + list(mm[2:])
        return shell(b, pts, faces, mm, M)

    def box_m(b, M, size, mat):
        """box of `size` centred at M's origin (explicit winding)"""
        sx, sy, sz = (s / 2 for s in size)
        pts = [(x, y, z) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
        faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
        return shell(b, pts, faces, mat, M)

    def beam_m(b, p0, p1, w, h, mat, up=None):
        """box from p0 to p1 with cross-section w x h"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        R = d.normalized().to_track_quat("X", up or ("Z" if abs(d.normalized().z) < 0.98 else "Y")).to_matrix()
        M = Matrix.Translation((p0 + p1) / 2) @ R.to_4x4()
        return box_m(b, M, (d.length, w, h), mat)

    def tri_rod(b, p0, p1, r, mat):
        """triangular rod from p0 to p1 (8 tris), for rungs and thin posts"""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        R = d.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
        M = Matrix.Translation(p0) @ R
        pts = [(r * math.cos(2 * math.pi * k / 3), r * math.sin(2 * math.pi * k / 3), z) for z in (0.0, d.length)
               for k in range(3)]
        faces = [(2, 1, 0), (3, 4, 5)] + [(k, (k + 1) % 3, 3 + (k + 1) % 3, 3 + k) for k in range(3)]
        return shell(b, pts, faces, mat, M)

    def ngon_cyl(b, c, r, z0, z1, mat, n=8, rot=0.0, r2=None, top=None):
        r2 = r if r2 is None else r2
        pts = [(c[0] + r * math.cos(math.radians(rot) + 2 * math.pi * k / n),
                c[1] + r * math.sin(math.radians(rot) + 2 * math.pi * k / n), z0) for k in range(n)]
        pts += [(c[0] + r2 * math.cos(math.radians(rot) + 2 * math.pi * k / n),
                 c[1] + r2 * math.sin(math.radians(rot) + 2 * math.pi * k / n), z1) for k in range(n)]
        faces = [tuple(reversed(range(n))), tuple(n + k for k in range(n))]
        faces += [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
        mm = [mat, top or mat] + [mat] * n
        return shell(b, pts, faces, mm)

    def ribbon(b, path, side, w, t, mat):
        """rectangular bar swept along a polyline: path = [(point, outward normal)], side = unit vector across"""
        S = Vector(side)
        pts = []
        for p, nrm in path:
            P, Nn = Vector(p), Vector(nrm).normalized()
            for su, sn in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                pts.append(tuple(P + S * (su * w / 2) + Nn * (sn * t / 2)))
        m = len(path)
        faces = [(0, 1, 2, 3), tuple(4 * (m - 1) + k for k in (3, 2, 1, 0))]
        for i in range(m - 1):
            for k in range(4):
                a, c = 4 * i + k, 4 * i + (k + 1) % 4
                faces.append((a, a + 4, c + 4, c))
        return shell(b, pts, faces, mat)

    # ------------------------------------------------------------------ THE RARITY MARK (D5 2.3 shapes, AD1's recipe,
    # director's ruling 2026-11-20: twice D5's size). Same recipe as art/blender/hac_suburban_m14d.py `mark`
    # (markShapes in art/export/suburban_m14d/manifest.json); the Celestial star crown follows D5 2.3 at that scale.
    MARK_SHAPES = {
        "ruling": "director 2026-11-20: marks at TWICE D5's size (Legendary 1.2 tall, Mythic 1.6, Celestial 2.0); "
                  "orb, spindle and ring exactly as AD1's markShapes (art/export/suburban_m14d/manifest.json)",
        "Legendary": "orb UV sphere 6 x 4 (36 tris), radius 0.36, centre 0.84 above the roof point, gold; spindle = open "
                     "octagonal cone (8 tris), radius 0.12 at its base buried 0.30 below the roof point, apex at the orb "
                     "centre, dark metal; 1.20 tall; 44 tris",
        "Mythic": "the Legendary orb + spindle with the orb centre 1.24 above the roof point, plus a ring of 6 segments "
                  "with a triangular section (36 tris; radius 0.42 to 0.60; 0.088 thick) round the orb centre, tilted "
                  "20 degrees about X (rot_xyz(x=20), as AD1), dark metal; 1.60 tall; 80 tris",
        "Celestial": "star crown, contract 5e ruling 1 (AD4's recipe as built on mv_skyhold_castle): spindle = open "
                     "octagonal cone (8 tris), radius 0.12, base buried 0.30, apex at 1.66 (the star centre); orb UV "
                     "sphere 6 x 4 (36 tris), radius 0.36, centre 1.00; the Mythic ring (radius 0.42 to 0.60, 0.088 "
                     "thick, 6 segments, 36 tris) round the orb, tilted 20 degrees toward the front; star = 20-triangle "
                     "five-point bipyramid facing the front, one point up, centre 1.66, points at radius 0.34, inner "
                     "corners 0.153, front and back tips at +-0.14; 2.00 tall; 100 tris",
        "colours": "contract 5e ruling 2: orb and star in the theme's gold; spindle and ring in the darkest metal of "
                   "the theme palette that contrasts with that gold (Victorian vc_gold / vc_iron, Industrial mustard / "
                   "steel_black)",
    }
    MARK_SCALE = 2.0

    def mark(b, rarity, at, gold, metal):
        """the rarity mark with its base on the roof point `at` (x, y, z)"""
        s = MARK_SCALE
        x, y, z = at
        H, r, embed = MARK_H[rarity] * s, 0.18 * s, 0.15 * s
        if rarity == "Celestial":
            zc, zs = z + 1.00, z + 1.66                      # 5e ruling 1
        else:
            zc = zs = z + H - r
        bm = b.bm
        ring = [bm.verts.new((x + 0.06 * s * math.cos(2 * math.pi * i / 8), y + 0.06 * s * math.sin(2 * math.pi * i / 8),
                              z - embed)) for i in range(8)]
        apex = bm.verts.new((x, y, zs))
        for i in range(8):                                   # open cone: outward creation winding kept
            _face(b, (ring[i], ring[(i + 1) % 8], apex), metal)
        b.sphere((x, y, zc), r, gold, u=6, vseg=4)
        if rarity in ("Mythic", "Celestial"):
            R = Matrix.Rotation(math.radians(20), 3, "X")
            C = Vector((x, y, zc))
            secs = []
            for i in range(6):
                a = 2 * math.pi * i / 6
                rad = Vector((math.cos(a), math.sin(a), 0))
                pts = [rad * 0.30 * s, rad * 0.21 * s + Vector((0, 0, 0.022 * s)), rad * 0.21 * s - Vector((0, 0, 0.022 * s))]
                secs.append([bm.verts.new(C + R @ p) for p in pts])
            fs = []
            for i in range(6):
                A, B = secs[i], secs[(i + 1) % 6]
                for k in range(3):
                    fs.append(_face(b, (A[k], B[k], B[(k + 1) % 3], A[(k + 1) % 3]), metal))
            orient(b, fs)
        if rarity == "Celestial":                            # 20-tri bipyramid, r 0.34 / 0.153, tips +-0.14
            star_bipyramid(b, Matrix.Translation((x, y, zs)), 0.34, 0.153, 0.14, gold)
        return z + H

    # ------------------------------------------------------------------ pennant (flutter about the staff axis)
    def pennant(b, axis_xy, z_top, d0, length, h, direction, cloth, tip, t=0.02, bend=0.04):
        """two-part pennant (cloth trapezoid + tip triangle, 20 tris) whose hoist edge is d0 from a vertical axis;
        points along `direction` degrees (0 = +X); its top edge at z_top"""
        R = Matrix.Rotation(math.radians(direction), 4, "Z")
        M = Matrix.Translation((axis_xy[0], axis_xy[1], 0)) @ R
        u1 = d0 + length * 0.62
        h1 = h * 0.62
        zc = z_top - h / 2

        def bent(u):
            return bend * math.sin(math.pi * (u - d0) / length)
        quad = [(d0, z_top), (u1, zc + h1 / 2), (u1, zc - h1 / 2), (d0, z_top - h)]
        tri = [(u1, zc + h1 / 2), (d0 + length, zc), (u1, zc - h1 / 2)]
        for poly, mat in ((quad, cloth), (tri, tip)):
            n = len(poly)
            pts = [(u, bent(u) + t, v) for u, v in poly] + [(u, bent(u) - t, v) for u, v in poly]
            faces = [tuple(range(n)), tuple(n + k for k in reversed(range(n)))]
            faces += [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)]
            shell(b, pts, faces, mat, M)

    def pennant_r2(b, axis_xy, z_top, direction, cloth, length=0.9, h=0.45, pole_r=0.035, t=0.02, bend=0.05):
        """round 2, contract 5e ruling 8 (one pennant for all six): a triangular flag `length` from the pole axis to the
        tip and `h` tall at the hoist, plus a slim cloth sleeve round the pole (as tall as the hoist; its width 2 x
        (pole_r + t) is the pole plus the flag's thickness), so cloth and pole meet with no gap. The flag points along
        `direction` degrees (0 = +X); its top edge at z_top. Flutter turns it about the pole axis, so the sleeve
        never meets the pole (the joint, exempt from clearance by ruling 10). 34 tris."""
        R = Matrix.Rotation(math.radians(direction), 4, "Z")
        M = Matrix.Translation((axis_xy[0], axis_xy[1], 0)) @ R
        rs = pole_r + t                                   # sleeve radius
        n = 6
        pts = [(rs * math.cos(2 * math.pi * k / n + math.pi / 6), rs * math.sin(2 * math.pi * k / n + math.pi / 6), zz)
               for zz in (z_top - h, z_top) for k in range(n)]
        faces = [tuple(reversed(range(n))), tuple(n + k for k in range(n))]
        faces += [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
        shell(b, pts, faces, cloth, M)
        u0, ut = rs * 0.7, length                        # hoist edge inside the sleeve, tip on the reach
        um = (u0 + ut) / 2

        def bent(u):
            return bend * math.sin(math.pi * (u - u0) / (ut - u0))
        outline = [(u0, z_top), (um, z_top - h / 4), (um, z_top - 3 * h / 4), (u0, z_top - h)]
        f = [(u, bent(u) + t, v) for u, v in outline]
        k_ = [(u, bent(u) - t, v) for u, v in outline]
        pts = f + k_ + [(ut, 0.0, z_top - h / 2)]
        T_ = 8
        faces = [(0, 1, 2), (0, 2, 3), (1, T_, 2),                       # front
                 (4, 6, 5), (4, 7, 6), (5, 6, T_),                       # back
                 (0, 4, 5, 1), (1, 5, T_), (2, T_, 6), (2, 6, 7, 3), (3, 7, 4, 0)]
        shell(b, pts, faces, cloth, M)

    # ------------------------------------------------------------------ the add-on registry
    class AddOns:
        """records every add-on object: (bid, piece, group, kind, meta) -> K.Builder"""

        def __init__(self, K, mats):
            self.K, self.mats = K, mats
            _PIDX.clear()
            _PIDX.update(K.PIDX)
            self.rows = []      # (bid, piece, builder, meta)

        def new(self, bid, piece, group, kind, **meta):
            b = self.K.Builder("%s_m14_%s" % (bid, piece))
            meta.update({"piece": piece, "group": group, "kind": kind})
            self.rows.append((bid, piece, b, meta))
            return b

        def finish(self):
            out = {}
            for bid, piece, b, meta in self.rows:
                if b.tris() == 0:
                    b.bm.free()
                    continue
                coll = bpy.data.collections[bid]
                if meta["group"] == "stage1_lights" or meta.get("emissive"):
                    for f in b.bm.faces:                  # one emissive colour per object (as the v1 sets)
                        f.material_index = self.K.PIDX["lit_warm"]
                ob = b.finish(coll, self.mats)
                ob["hac_addon"] = 1
                ob["hac_group"] = meta["group"]
                ob["hac_kind"] = meta["kind"]
                if meta["group"] == "Motion":
                    ob["hac_meta"] = {"pivot": list(meta["pivot"]), "axis": list(meta.get("axis", (0, 0, 1))),
                                      "motions": dict(meta["motions"])}
                fix_inside_out(ob)
                out.setdefault(bid, []).append((ob, meta))
            return out

    def fix_inside_out(ob):
        """flip closed islands left inside-out by bmesh's normal recalculation (as hac_medieval_v2.fix_inside_out)"""
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        seen, flipped = set(), 0
        for f0 in bm.faces:
            if f0 in seen:
                continue
            isl, stack = {f0}, [f0]
            while stack:
                f = stack.pop()
                for e in f.edges:
                    for g in e.link_faces:
                        if g not in isl:
                            isl.add(g)
                            stack.append(g)
            seen |= isl
            if any(len(e.link_faces) != 2 for f in isl for e in f.edges):
                continue
            vol = 0.0
            for f in isl:
                p0 = f.verts[0].co
                for k in range(1, len(f.verts) - 1):
                    vol += p0.dot(f.verts[k].co.cross(f.verts[k + 1].co)) / 6.0
            if vol < -1e-6:
                bmesh.ops.reverse_faces(bm, faces=list(isl))
                flipped += 1
        if flipped:
            bm.to_mesh(ob.data)
            ob.data.update()
            print("[m14d] flipped %d inside-out island(s) in %s" % (flipped, ob.name))
        bm.free()
        return flipped

    def tris_of(ob):
        return sum(len(p.vertices) - 2 for p in ob.data.polygons)

    # ------------------------------------------------------------------ export (OBJ + FBX per building) + build json
    def export(K, ctx, objs, spec):
        exp = ctx["export"]
        objdir, fbxdir = os.path.join(exp, "obj"), os.path.join(exp, "fbx")
        for d in (objdir, fbxdir):
            os.makedirs(d, exist_ok=True)
            for f in os.listdir(d):
                os.remove(os.path.join(d, f))
        sc = bpy.context.scene
        vl = sc.view_layers[0]
        build = {"blender": bpy.app.version_string, "palette": K.palette_rows(), "markShapes": MARK_SHAPES,
                 "buildings": {}}
        for bid in ctx["order"]:
            if bid not in objs:
                continue
            obs = [o for o, m in objs[bid]]
            for o in sc.objects:
                o.select_set(False, view_layer=vl)
            for o in obs:
                o.select_set(True, view_layer=vl)
            vl.objects.active = obs[0]
            fn = bid + "_m14"
            bpy.ops.wm.obj_export(filepath=os.path.join(objdir, fn + ".obj"), export_selected_objects=True,
                                  export_animation=False, apply_modifiers=True, export_uv=True, export_normals=True,
                                  export_colors=False, export_materials=True, export_triangulated_mesh=True,
                                  export_object_groups=False, export_material_groups=False,
                                  export_vertex_groups=False, export_smooth_groups=False, forward_axis="NEGATIVE_Z",
                                  up_axis="Y", global_scale=1.0, path_mode="STRIP")
            bpy.ops.export_scene.fbx(filepath=os.path.join(fbxdir, fn + ".fbx"), use_selection=True,
                                     object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                     apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                     mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP",
                                     add_leaf_bones=False)
            e = {"obj": "obj/%s.obj" % fn, "fbx": "fbx/%s.fbx" % fn, "ceiling_detail": spec[bid]["ceiling"],
                 "mark": spec[bid]["mark_info"], "objects": {}}
            for ob, meta in objs[bid]:
                cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                em = all(c in K.EMISSIVE for c in cols)
                assert em or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive / textured")
                o = {"group": meta["group"], "piece": meta["piece"], "kind": meta["kind"], "emissive": em,
                     "colours": cols}
                if meta["group"] == "Motion":
                    o.update({"pivot": bl_to_rbx(meta["pivot"]), "axis": bl_to_rbx(meta.get("axis", (0, 0, 1))),
                              "motions": meta["motions"], "period": meta["period"],
                              "phaseShift": meta.get("phaseShift", 0.0), "tipRadius": meta["tipRadius"]})
                    if meta.get("clearanceExempt"):
                        o["clearanceExempt"] = list(meta["clearanceExempt"])
                    o["axis"] = [abs(v) if abs(v) < 1e-9 else v for v in o["axis"]]
                e["objects"][ob.name] = o
            build["buildings"][bid] = e
            for o in obs:
                o.select_set(False, view_layer=vl)
        return build

    # ------------------------------------------------------------------ renders
    def night_glow(on):
        m = bpy.data.materials.get("lit_warm")
        bs = m.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Emission Strength"].default_value = 3.0 if on else 0.55

    def pose_matrix(meta, phase):
        piv = Vector(meta["pivot"])
        ax = Vector(meta.get("axis", (0, 0, 1))).normalized()
        ang, slide, lift = motion_angle(meta["motions"], phase)
        M = Matrix.Translation(piv) @ Matrix.Rotation(ang, 4, ax) @ Matrix.Translation(-piv)
        return M

    def place(sc, bid, x, y, rz, groups=None, addons=True, phase=None):
        """copies of a building under an empty; groups = shown groups (None = all); addons False = v1 only;
        phase None = movers at their rest pose (the authored look)"""
        emp = bpy.data.objects.new("inst_" + bid, None)
        emp.location = (x, y, 0)
        emp.rotation_euler = (0, 0, math.radians(rz))
        sc.collection.objects.link(emp)
        for ob in bpy.data.collections[bid].objects:
            g = ob.get("hac_group")
            if ob.get("hac_addon") == 1 and not addons:
                continue
            if groups is not None and g not in groups:
                continue
            c = ob.copy()
            c.parent = emp
            c.matrix_parent_inverse = Matrix.Identity(4)
            c.matrix_basis = Matrix.Identity(4)
            if g == "Motion" and phase is not None:
                c.matrix_basis = pose_matrix(ob["hac_meta"], phase)
            sc.collection.objects.link(c)
        return emp

    def stitch(paths, dst, axis=1):
        import numpy as np
        arrs = []
        for p in paths:
            im = bpy.data.images.load(p, check_existing=False)
            a = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
            im.pixels.foreach_get(a)
            arrs.append(a.reshape(im.size[1], im.size[0], 4))
            bpy.data.images.remove(im)
            os.remove(p)
        if axis == 0:
            w = max(a.shape[1] for a in arrs)
            arrs = [np.pad(a, ((0, 0), (0, w - a.shape[1]), (0, 0)), constant_values=1.0) for a in arrs]
            full = np.concatenate(arrs[::-1], axis=0)
        else:
            full = np.concatenate(arrs, axis=1)
        out = bpy.data.images.new("st", full.shape[1], full.shape[0], alpha=False)
        out.pixels.foreach_set(full.ravel())
        out.filepath_raw = dst
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        return dst

    def lineup(K, ctx, ids, path, after, night, zc, res=(2600, 1900), spacing=9.6, elev=28.0, rz=32.0):
        """the v1 line-up camera (ortho, 28 degrees, buildings turned 32 degrees, 9.6 spacing)"""
        night_glow(night)
        sc = K.new_render_scene("ad3_lineup", res, night=night)
        n = len(ids)
        xs = [i * spacing for i in range(n)]
        for i, bid in enumerate(ids):
            x = xs[n - 1 - i]
            K.tile(sc, x, 0, rz)
            place(sc, bid, x, 0, rz, addons=after)
            K.label(sc, "%s\n%s %s" % (ctx["names"][bid], ctx["rarity"][bid], "+ M14 add-ons" if after else "v1"),
                    x, 8.4, elev, 0.7, z=2.1)
        if night:
            lm = bpy.data.materials.get("hac_label")
            for nd in lm.node_tree.nodes:
                if nd.type == "EMISSION":
                    nd.inputs["Color"].default_value = (0.85, 0.88, 0.95, 1.0)
        K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, zc, elev, spacing * n + 1.5)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        night_glow(False)
        return path

    def closeup(K, bid, target, dist, elev, az, path, res=(760, 760), groups=None, addons=True, phase=None,
                night=False, lens=50):
        night_glow(night)
        sc = K.new_render_scene("ad3_close", res, night=night)
        K.tile(sc, 0, 0, 0)
        place(sc, bid, 0, 0, 0, groups=groups, addons=addons, phase=phase)
        K.persp_camera(sc, target, dist, elev, az, lens=lens)
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        night_glow(False)
        return path

    def renders(K, ctx, objs, tag="final"):
        """the evidence set: line-ups before / after (day, night), mark close-ups, movers at 4 phases, detail strips"""
        E = ctx["evid"]
        os.makedirs(E, exist_ok=True)
        th, ids, out = ctx["theme"], ctx["order"], {}
        for night in (False, True):
            nm = "night" if night else "day"
            a = lineup(K, ctx, ids, os.path.join(E, th + "_a.png"), False, night, ctx["lineup_zc"])
            b = lineup(K, ctx, ids, os.path.join(E, th + "_b.png"), True, night, ctx["lineup_zc"])
            out["lineup_" + nm] = stitch([a, b], os.path.join(E, "AD3_%s_lineup_%s.png" % (th, nm)), axis=0)
        tiles = []
        for bid in ids:
            mi = ctx["spec"][bid]["mark_info"]
            x, y, z = mi["at_bl"]
            tiles.append(closeup(K, bid, (x, y, z + mi["height"] * 0.5), 6.5, 26.0, -32.0 if x < 0 else 32.0,
                                 os.path.join(E, th + "_m_%s.png" % bid)))
        out["marks"] = stitch(tiles, os.path.join(E, "AD3_%s_marks.png" % th))
        rows = []
        for bid in ids:
            for ob, meta in objs.get(bid, []):
                if meta["group"] != "Motion":
                    continue
                px, py, pz = meta["pivot"]
                d = 3.2 + meta["tipRadius"] * 3.0
                t = []
                for k, ph in enumerate((0.0, 0.25, 0.5, 0.75)):
                    t.append(closeup(K, bid, (px, py, pz), d, 24.0, -32.0, os.path.join(E, th + "_p%d.png" % k),
                                     res=(640, 640), phase=ph))
                rows.append(stitch(t, os.path.join(E, th + "_row_%s_%s.png" % (bid, meta["piece"]))))
        if rows:
            out["movers"] = stitch(rows, os.path.join(E, "AD3_%s_movers_phases.png" % th), axis=0)
        for bid in ctx["detail_ids"]:
            h = ctx["spec"][bid]["top_bl"]
            tgt = (0, 0, h * 0.52)
            dist = 7.0 + h * 1.05
            t = [closeup(K, bid, tgt, dist, 24.0, -32.0, os.path.join(E, th + "_d0.png"), res=(700, 1000), addons=False),
                 closeup(K, bid, tgt, dist, 24.0, -32.0, os.path.join(E, th + "_d1.png"), res=(700, 1000)),
                 closeup(K, bid, tgt, dist, 24.0, 148.0, os.path.join(E, th + "_d2.png"), res=(700, 1000), addons=False),
                 closeup(K, bid, tgt, dist, 24.0, 148.0, os.path.join(E, th + "_d3.png"), res=(700, 1000)),
                 closeup(K, bid, tgt, dist, 24.0, -32.0, os.path.join(E, th + "_d4.png"), res=(700, 1000),
                         groups={"Base", "stage1_lights", "Motion"}),
                 closeup(K, bid, tgt, dist, 24.0, 148.0, os.path.join(E, th + "_d5.png"), res=(700, 1000), night=True)]
            out["detail_" + bid] = stitch(t, os.path.join(E, "AD3_%s_detail.png" % bid))
        return out

    # ------------------------------------------------------------------ round 2 renders (AD3b): new files only
    def lineup_zoom(K, bid, target, scale, path, res=(600, 600), phase=None, night=False, addons=True, rz=32.0,
                    elev=28.0):
        """the LINE-UP camera angle (ortho, 28 degrees, building turned 32 degrees) zoomed on a building-space point"""
        night_glow(night)
        sc = K.new_render_scene("ad3_zoom", res, night=night)
        K.tile(sc, 0, 0, rz)
        place(sc, bid, 0, 0, rz, addons=addons, phase=phase)
        P = Matrix.Rotation(math.radians(rz), 4, "Z") @ Vector(target)
        cam = bpy.data.cameras.new("zcam")
        cam.type = "ORTHO"
        cam.ortho_scale = scale
        cam.clip_end = 1000
        co = bpy.data.objects.new("zcam", cam)
        e = math.radians(elev)
        co.location = P + Vector((0, 120 * math.cos(e), 120 * math.sin(e)))
        co.rotation_euler = (math.radians(90) - e, 0.0, math.radians(180))
        sc.collection.objects.link(co)
        sc.camera = co
        K.do_render(sc, path)
        bpy.data.scenes.remove(sc)
        night_glow(False)
        return path

    def renders_r2(K, ctx, objs):
        """round 2 evidence: line-ups day / night (round-1 camera) as *_r2.png in the evidence folder, plus the tiles
        of the marks sheet, the movers-phases sheet (EVERY mover, 4 phases) and the crane-yard detail pair in the
        scratch folder, with a tiles.json that `compose_r2` (plain Python, PIL) turns into labelled *_r2 sheets"""
        E, S = ctx["evid"], ctx["scratch"]
        th, ids = ctx["theme"], ctx["order"]
        TD = os.path.join(S, "tiles")
        os.makedirs(TD, exist_ok=True)
        for f in os.listdir(TD):
            os.remove(os.path.join(TD, f))
        out = {}
        for night in (False, True):
            nm = "night" if night else "day"
            a = lineup(K, ctx, ids, os.path.join(S, "lu_a.png"), False, night, ctx["lineup_zc"])
            b = lineup(K, ctx, ids, os.path.join(S, "lu_b.png"), True, night, ctx["lineup_zc"])
            out["lineup_" + nm] = stitch([a, b], os.path.join(E, "AD3_%s_lineup_%s_r2.png" % (th, nm)), axis=0)
        sheets = {}
        tiles = []
        for bid in ids:
            mi = ctx["spec"][bid]["mark_info"]
            x, y, z = mi["at_bl"]
            for night in (False, True):
                p = lineup_zoom(K, bid, (x, y, z + mi["height"] * 0.5), 5.0,
                                os.path.join(TD, "mark_%s_%s.png" % (bid, "night" if night else "day")), night=night)
                tiles.append([p, "%s  %s mark  %s" % (bid, ctx["rarity"][bid],
                                                                     "night" if night else "day")])
        sheets["AD3_%s_marks_r2.png" % th] = {"cols": 2, "tiles": tiles}
        tiles = []
        for bid in ids:
            for ob, meta in objs.get(bid, []):
                if meta["group"] != "Motion":
                    continue
                px, py, pz = meta["pivot"]
                sc_ = max(2.4, 2.0 * meta["tipRadius"] + 1.4)
                for k, ph in enumerate((0.0, 0.25, 0.5, 0.75)):
                    p = lineup_zoom(K, bid, (px, py, pz), sc_,
                                    os.path.join(TD, "mv_%s_%s_p%d.png" % (bid, meta["piece"], k)), phase=ph)
                    deg = math.degrees(motion_angle(meta["motions"], ph)[0])
                    tiles.append([p, "%s  %s  phase %.2f  (%+.0f deg)" % (bid, meta["piece"], ph, deg)])
        sheets["AD3_%s_movers_phases_r2.png" % th] = {"cols": 4, "tiles": tiles}
        for bid, tgt, sc_ in ctx.get("detail_r2", []):
            t = [[lineup_zoom(K, bid, tgt, sc_, os.path.join(TD, "det_%s_v1.png" % bid), res=(800, 800), addons=False),
                  "%s  v1 (line-up angle)" % bid],
                 [lineup_zoom(K, bid, tgt, sc_, os.path.join(TD, "det_%s_r2.png" % bid), res=(800, 800)),
                  "%s  + add-ons, round 2" % bid]]
            sheets["AD3_%s_detail_r2.png" % bid] = {"cols": 2, "tiles": t}
        with open(os.path.join(S, "tiles.json"), "w", encoding="utf-8") as fh:
            json.dump(sheets, fh, indent=1)
        return out


def compose_r2(ctx):
    """plain Python (PIL): the labelled round-2 sheets from the tiles Blender rendered (renders_r2)"""
    from PIL import Image, ImageDraw, ImageFont
    S, E = ctx["scratch"], ctx["evid"]
    sheets = json.load(open(os.path.join(S, "tiles.json"), encoding="utf-8"))
    try:
        font = ImageFont.load_default(size=22)
    except TypeError:
        font = ImageFont.load_default()
    for name, sh in sheets.items():
        ims = [(Image.open(p).convert("RGB"), lab) for p, lab in sh["tiles"]]
        w, h = ims[0][0].size
        bar = 34
        cols = sh["cols"]
        rows = (len(ims) + cols - 1) // cols
        out = Image.new("RGB", (cols * w, rows * (h + bar)), (255, 255, 255))
        d = ImageDraw.Draw(out)
        for i, (im, lab) in enumerate(ims):
            x, y = (i % cols) * w, (i // cols) * (h + bar)
            d.rectangle([x, y, x + w - 1, y + bar - 1], fill=(30, 30, 36))
            d.text((x + 8, y + 5), lab, fill=(255, 255, 255), font=font)
            out.paste(im, (x, y + bar))
            d.rectangle([x, y, x + w - 1, y + h + bar - 1], outline=(255, 255, 255), width=2)
        out.save(os.path.join(E, name))
        print("  wrote", os.path.join(E, name), out.size)
