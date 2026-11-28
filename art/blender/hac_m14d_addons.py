"""Hatch a City - M14 wave 3 add-on art, shared helpers for art/blender/hac_medieval_m14d.py and hac_japanese_m14d.py
(worker AD4; round 2 AD4b). Contract: docs/M14_PART4_CONTRACT.md 5d + 5e (round 2: markShapes / exceptions in the
manifest, mark colours, `reach` per mover, the mover-to-support joint exempt from clearance via `clearance_exempt`);
plan: docs/m14/D5_detail_and_motion_two_list.md 1.2, 1.5, 2.3, 3.

Shipped v1 meshes are never re-exported or changed: the theme script imports its v1 script READ-ONLY, rebuilds the v1
building in a scratch scene only as a modelling / render reference (palette written to AD4_scratch, never to the v1
folder), builds the ADD-ON objects in the same building space and exports ONLY those to art/export/<theme>_m14d/:
  obj/<id>.obj, fbx/<id>.fbx (add-ons only), rbxmesh/<id>_m14_<Piece>.mesh (.mesh v2.00, 36-byte vertices, UVs into the
  theme's v1 palette columns), manifest.json (format hac-addon-m14/1), build json, v1 baseline hashes.
Clearance and the box rule are measured against the SHIPPED v1 OBJ (art/export/<theme>_v1/obj/<id>.obj), not the rebuild.
"""
import os, sys, json, math, hashlib, struct

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(PROJ, "tools")):
    if p not in sys.path:
        sys.path.insert(0, p)
import hac_suburban_kit as K          # noqa: E402  shared kit, read-only

FORMAT = "hac-addon-m14/1"
EVID = os.path.join(PROJ, "evidence", "2026-11-20", "m14", "AD4")
SCRATCH = os.path.join(PROJ, "AD4_scratch")          # round 1: read only (pristine v1 hashes)
SCRATCH2 = os.path.join(PROJ, "AD4b_scratch")        # round 2 (AD4b): render-only palette copy, logs
R2 = "_r2"                                           # round-2 sheets get this suffix; round-1 sheets are kept
CLEAR_MIN = 0.08
TIP_MAX = 0.51          # contract 5e ruling 7: spec ceiling (art units / s at scale 1)
TIP_FLAG = 0.45         # "about 0.45": tips above this are flagged in the report, not refused
PHASES = 16
GROUPS = ("Base", "stage1_lights", "stage2_extras", "Motion")

# ------------------------------------------------------------------ the rarity mark
# AD1's recipe (art/export/suburban_m14d/manifest.json markShapes, art/blender/hac_suburban_m14d.py mark()) at TWICE
# the size (director's ruling, 2026-11-20): every dimension x 2.
# Legendary "Orb": 6 x 4 UV orb r 0.36 (36 tris), centre 0.84 above the roof point; spindle = open octagonal cone
#   (8 tris) r 0.12 at the roof, base buried 0.30, apex in the orb centre; 1.20 tall; 44 tris
# Mythic "Ringed orb": same, orb centre 1.24; ring 6 segments, triangular section (36 tris), r 0.42 .. 0.60,
#   0.088 thick, round the orb centre, tilted 20 degrees toward the front; 1.60 tall; 80 tris
# Celestial "Star crown" (D5 2.3 at the same scale): orb centre 1.00 + the ring round it + a 3D five-point star
#   (bipyramid, 20 tris) r 0.34, 0.14 deep, centre 1.66 (top 2.00); the spindle is longer: its apex in the star centre;
#   2.00 tall; 100 tris
SC = 2.0
MARK = {
    "Legendary": {"tris": 44, "height": 0.60 * SC, "apex": 0.42 * SC, "orb": 0.42 * SC, "ring": False, "star": None},
    "Mythic": {"tris": 80, "height": 0.80 * SC, "apex": 0.62 * SC, "orb": 0.62 * SC, "ring": True, "star": None},
    "Celestial": {"tris": 100, "height": 1.00 * SC, "apex": 0.83 * SC, "orb": 0.50 * SC, "ring": True,
                  "star": (0.83 * SC, 0.17 * SC, 0.07 * SC)},
}
ORB_R, SPINDLE_R, EMBED = 0.18 * SC, 0.06 * SC, 0.15 * SC
RING_IN, RING_OUT, RING_T = 0.21 * SC, 0.30 * SC, 0.044 * SC
RING_TILT = 20.0
MARK_TARGET = {"Legendary": 48, "Mythic": 80, "Celestial": 120}     # D5 / contract 5d numbers (for the report)


def mark_shapes(gold, metal):
    """the `markShapes` manifest block (contract 5e rulings 1, 2, 4): AD1's Legendary / Mythic text (same numbers as
    art/export/suburban_m14d/manifest.json) + the ONE Celestial star crown (this engine's, as built)"""
    return {
        "ruling": "director 2026-11-20: marks are built at TWICE D5's size (Legendary 1.2 tall, Mythic 1.6, Celestial "
                  "2.0), same shapes, proportions and triangle counts; all numbers below are the x2 values. Contract "
                  "5e ruling 1: ONE Celestial star crown (this recipe); ruling 2: spindle and ring in the darkest "
                  "metal / neutral of the theme that contrasts with its gold, orb and star in the theme's gold",
        "Legendary": "Orb: UV sphere 6 x 4 (36 tris), radius 0.36 (0.72 wide), centre 0.84 above the roof point, "
                     "gold; spindle = open octagonal cone (8 tris), radius 0.12 at the roof (base buried 0.30) to a "
                     "point in the orb centre, dark metal; 1.20 tall above the roof point; 44 tris (D5 ceiling 48)",
        "Mythic": "Ringed orb: the Legendary orb + spindle with the orb centre 1.24 above the roof point, plus a ring of "
                  "6 segments with a triangular section (36 tris; radius 0.42 to 0.60, so 1.20 wide; 0.088 thick) "
                  "round the orb centre tilted 20 degrees about X toward the front, dark metal; 1.60 tall; 80 tris",
        "Celestial": "Star crown: spindle = open octagonal cone (8 tris), radius 0.12 at the roof, base buried 0.30, "
                     "apex at 1.66 (the star centre), dark metal; orb UV sphere 6 x 4 (36 tris), radius 0.36, centre "
                     "1.00, gold; the Mythic ring (radius 0.42 to 0.60, 0.088 thick, 6 segments, tilted 20 degrees "
                     "toward the front, 36 tris) round the orb centre, dark metal; star = five-point bipyramid (12 "
                     "verts, 20 tris) facing the front, one point straight up, centre 1.66, outer points at radius "
                     "0.34, inner corners at 0.153 (rotated 36 degrees), front and back apexes at +-0.14, gold; "
                     "100 tris, 2.00 tall",
        "colours": {"orb": gold, "star": gold, "spindle": metal, "ring": metal},
    }


def rbx_to_bl(p):
    return (p[0], -p[2], p[1])


def bl_to_rbx(p):
    return [p[0], p[2], -p[1]]


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def tree_hashes(paths):
    out = {}
    for root in paths:
        full = os.path.join(PROJ, root)
        if os.path.isdir(full):
            for dp, dn, fn in os.walk(full):
                for f in fn:
                    p = os.path.join(dp, f)
                    out[os.path.relpath(p, PROJ).replace(os.sep, "/")] = sha(p)
        elif os.path.exists(full):
            out[root.replace(os.sep, "/")] = sha(full)
    return out


def v1_paths(theme):
    T = theme.capitalize()
    return ["art/export/%s_v1" % theme, "studio/%sManifest.luau" % T, "art/blender/hac_%s_v1.py" % theme,
            "art/blender/hac_%s_v1.blend" % theme]


def guard_paths(theme):
    """v1 + v2 of the theme + the shared kit: hashed before and after every Blender run"""
    T = theme.capitalize()
    return v1_paths(theme) + ["art/export/%s_v2" % theme, "studio/%sManifestV2.luau" % T,
                              "art/blender/hac_suburban_kit.py"]


def baseline_file(theme):
    return os.path.join(PROJ, "art", "export", "%s_m14d" % theme, "v1_baseline_sha256.json")


def write_baseline(theme):
    """the v1 hashes as they were BEFORE AD4 ran anything (AD4_scratch/pristine_sha256.json, taken first); refuses
    to replace an existing baseline"""
    path = baseline_file(theme)
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    pristine = json.load(open(os.path.join(SCRATCH, "pristine_sha256.json"), encoding="utf-8"))
    now = tree_hashes(v1_paths(theme))
    base = {k: v for k, v in pristine.items() if k in now}
    assert set(base) == set(now), ("baseline file sets differ", set(base) ^ set(now))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"note": "sha256 of every v1 file of the theme before AD4 (2026-11-20); --check compares",
                   "files": base}, fh, indent=1)
        fh.write("\n")
    return json.load(open(path, encoding="utf-8"))


def assert_v1_identical(theme):
    base = json.load(open(baseline_file(theme), encoding="utf-8"))["files"]
    now = tree_hashes(v1_paths(theme))
    diff = sorted(k for k in set(base) | set(now) if base.get(k) != now.get(k))
    assert not diff, ("v1 files changed / added / removed", diff)
    return len(now)


# ------------------------------------------------------------------ motion maths (D5 3.1; MotionPlan.pieceOffset)
def motion_offset(mot, phase):
    """(angle_rad about the axis, translation in Roblox axes) of a piece at this phase"""
    w = 2 * math.pi * phase
    ang, tr = 0.0, [0.0, 0.0, 0.0]
    if "spin" in mot:
        ang += 2 * math.pi * mot["spin"] * phase
    if "flutter" in mot:
        ang += math.radians(mot["flutter"]) * (math.sin(w) + 0.3 * math.sin(3 * w + 1.1)) / 1.3
    if "swing" in mot:
        ang += math.radians(mot["swing"]) * math.sin(w)
    if "turn" in mot:
        ang += math.radians(mot["turn"]) * math.sin(w + math.pi / 3)
    if "slide" in mot:
        a = mot.get("axis", [1, 0, 0])
        d = mot["slide"] * (0.5 - 0.5 * math.cos(w))
        tr = [tr[i] + a[i] * d for i in range(3)]
    if "bob" in mot:
        tr[1] += mot["bob"] * (0.5 - 0.5 * math.cos(2 * w))
    return ang, tr


def rot_axis(axis, ang):
    x, y, z = axis
    n = math.sqrt(x * x + y * y + z * z)
    x, y, z = x / n, y / n, z / n
    c, s, C = math.cos(ang), math.sin(ang), 1 - math.cos(ang)
    return ((c + x * x * C, x * y * C - z * s, x * z * C + y * s),
            (y * x * C + z * s, c + y * y * C, y * z * C - x * s),
            (z * x * C - y * s, z * y * C + x * s, c + z * z * C))


def apply_motion_rbx(pts, pivot, rot_axis_rbx, mot, phase):
    """Roblox-axis points of a piece at a phase: pivot * T(tr) * R(axis, ang) * pivot^-1 (MotionPlan.pieceCFrame)"""
    ang, tr = motion_offset(mot, phase)
    R = rot_axis(rot_axis_rbx, ang)
    out = []
    for p in pts:
        q = [p[i] - pivot[i] for i in range(3)]
        r = [sum(R[i][j] * q[j] for j in range(3)) for i in range(3)]
        out.append((r[0] + tr[0] + pivot[0], r[1] + tr[1] + pivot[1], r[2] + tr[2] + pivot[2]))
    return out


# ------------------------------------------------------------------ plain-Python geometry (for --check)
def read_obj_objects(path):
    """{object name: [triangles as 3 (x, y, z) tuples]} in the OBJ's (Roblox) axes; polygons fanned"""
    V, objs, cur = [], {}, None
    for line in open(path, encoding="utf-8"):
        if line.startswith("o "):
            cur = line.split()[1]
            objs.setdefault(cur, [])
        elif line.startswith("v "):
            V.append(tuple(float(t) for t in line.split()[1:4]))
        elif line.startswith("f "):
            idx = [int(t.split("/")[0]) - 1 for t in line.split()[1:]]
            for k in range(1, len(idx) - 1):
                objs[cur].append((V[idx[0]], V[idx[k]], V[idx[k + 1]]))
    return objs


def read_mesh_tris(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P = [struct.unpack_from("<3f", data, 25 + vsize * i) for i in range(nv)]
    off = 25 + vsize * nv
    return [tuple(P[x] for x in struct.unpack_from("<3I", data, off + 12 * i)) for i in range(nf)]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def closest_on_tri(p, a, b, c):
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
        v = d1 / (d1 - d3)
        return (a[0] + v * ab[0], a[1] + v * ab[1], a[2] + v * ab[2])
    cp = _sub(p, c)
    d5, d6 = _dot(ab, cp), _dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return c
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        w = d2 / (d2 - d6)
        return (a[0] + w * ac[0], a[1] + w * ac[1], a[2] + w * ac[2])
    va = d3 * d6 - d5 * d4
    if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return (b[0] + w * (c[0] - b[0]), b[1] + w * (c[1] - b[1]), b[2] + w * (c[2] - b[2]))
    den = 1.0 / (va + vb + vc)
    v, w = vb * den, vc * den
    return (a[0] + ab[0] * v + ac[0] * w, a[1] + ab[1] * v + ac[1] * w, a[2] + ab[2] * v + ac[2] * w)


def tri_samples(t, n=3):
    a, b, c = t
    out = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            u, v = i / n, j / n
            w = 1 - u - v
            out.append((a[0] * w + b[0] * u + c[0] * v, a[1] * w + b[1] * u + c[1] * v, a[2] * w + b[2] * u + c[2] * v))
    return out


def _bbox(pts, pad=0.0):
    return ([min(p[i] for p in pts) - pad for i in range(3)], [max(p[i] for p in pts) + pad for i in range(3)])


def _tri_in_box(t, lo, hi):
    return all(min(p[i] for p in t) <= hi[i] and max(p[i] for p in t) >= lo[i] for i in range(3))


def _in_cyl(v, e):
    p, d, r, (lo, hi) = e["p"], e["d"], e["r"], e["h"]
    n = math.sqrt(_dot(d, d))
    q = _sub(v, p)
    s = _dot(q, d) / n
    rad = math.sqrt(max(0.0, _dot(q, q) - s * s))
    return lo - 1e-6 <= s <= hi + 1e-6 and rad <= r + 1e-6


def exempt_filter(tris, exempt):
    """contract 5e ruling 10: the joint of a mover with its support (pole / hook / water) is exempt from the clearance
    measure. `exempt` = list of cylinders {p, d, r, h=[lo, hi]} (Roblox axes, building space); a building / static
    triangle is left out of the measure when ALL its corners lie inside one of them (the pole, the hook, the water
    face), so everything else stays measured"""
    if not exempt:
        return tris
    return [t for t in tris if not any(all(_in_cyl(v, e) for v in t) for e in exempt)]


def reach_of(pts, pivot, axis):
    """largest distance of any vertex from the motion axis through the pivot (Roblox axes)"""
    n = math.sqrt(_dot(axis, axis))
    best = 0.0
    for v in pts:
        q = _sub(v, pivot)
        s = _dot(q, axis) / n
        best = max(best, math.sqrt(max(0.0, _dot(q, q) - s * s)))
    return round(best, 3)


def clearance_plain(piece_tris, bld_tris, pivot, axis, mot, phases=PHASES, reach=0.6):
    """min distance (studs) between a moving piece and the building over `phases` phases, both directions:
    piece surface samples -> building triangles, building vertices -> piece triangles (plain Python, slow but
    independent of Blender's BVH)"""
    best = 1e9
    pts0 = sorted({p for t in piece_tris for p in tri_samples(t)})
    for k in range(phases):
        ph = k / phases
        tri_m = [tuple(apply_motion_rbx(t, pivot, axis, mot, ph)) for t in piece_tris]
        pts = apply_motion_rbx(pts0, pivot, axis, mot, ph)
        lo, hi = _bbox(pts, reach)
        near = [t for t in bld_tris if _tri_in_box(t, lo, hi)]
        for p in pts:
            for t in near:
                q = closest_on_tri(p, *t)
                d = math.dist(p, q)
                if d < best:
                    best = d
        bverts = {v for t in near for v in t}
        for v in bverts:
            for t in tri_m:
                q = closest_on_tri(v, *t)
                d = math.dist(v, q)
                if d < best:
                    best = d
    return best


def inverted_islands(obj_path):
    """closed OBJ islands with negative signed volume (the BD2 round-2 check, art/blender/hac_medieval_v2.py)"""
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
    bad, nclosed = [], 0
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
        nclosed += closed
        if closed and vol < -1e-6:
            bad.append((sorted({m for _, m in fs}), round(vol, 4)))
    return bad, len(isl), nclosed


# ------------------------------------------------------------------ convert + manifest (plain Python OK)
def convert(cfg, build):
    """OBJ (add-ons only) -> .mesh v2.00 per object; manifest + Luau. build = the build json written in Blender"""
    base = K._load_rbx_tool()
    exp = cfg["export"]
    rbx = os.path.join(exp, "rbxmesh")
    os.makedirs(rbx, exist_ok=True)
    for old in os.listdir(rbx):
        if old.endswith(".mesh"):
            os.remove(os.path.join(rbx, old))
    v1 = json.load(open(os.path.join(cfg["v1_export"], "manifest.json"), encoding="utf-8"))
    pal = {c["name"]: c for c in v1["palette"]}
    man = {"format": FORMAT, "set": cfg["set"], "theme": cfg["theme"],
           "mesh_id_prefix": "rbxasset://HAC/%s/" % cfg["set"],
           "generator": "%s + art/blender/hac_m14d_addons.py + %s (read-only) + art/blender/hac_suburban_kit.py "
                        "(read-only) (Blender %s)" % (cfg["generator"], cfg["v1_script"], build["blender"]),
           "axes": "as v1 (Roblox axes, front -Z, origin bottom centre); vertices in building space, Part CFrame = "
                   "the v1 parts' identity CFrame; pivot = PivotOffset position",
           "texture_note": "no palette here: every part takes the template's own Base TextureId (UVs are the v1 "
                           "palette columns of %s)" % cfg["v1_palette"],
           "copy": "art/export/%s/rbxmesh/*.mesh into <Studio content>/HAC/%s/ (one flat folder)" % (cfg["set"],
                                                                                                    cfg["set"]),
           "vertex_size": 36, "markShapes": mark_shapes(cfg["gold"], cfg["metal"]), "exceptions": {},
           "order": [], "buildings": {}}
    for bid, e in build["buildings"].items():
        objects, _, V, T, N = base.read_obj(os.path.join(exp, "obj", bid + ".obj"))
        by_name = {n: f for n, f in objects if f}
        assert set(by_name) == set(e["objects"]), (bid, set(by_name) ^ set(e["objects"]))
        b1 = v1["buildings"][bid]
        out = {"name": b1["name"], "rarity": b1["rarity"], "budget": b1["budget"], "tris_v1": b1["tris"],
               "collision_box": b1["bbox"], "tris_detail": 0, "tris_detail_ceiling": e.get("detail_ceiling"),
               "tris_mark": 0, "tris_motion": 0, "tris_static": 0, "objects": {}}
        for oname in sorted(by_name, key=lambda n: (GROUPS.index(e["objects"][n]["group"]), n)):
            faces, meta = by_name[oname], e["objects"][oname]
            for corners, mat in faces:
                for _, ti, _ in corners:
                    assert ti is not None and int(T[ti][0] * K.COLS) == pal[mat]["column"], (oname, mat)
            verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
            fname = oname + ".mesh"
            assert not fname.endswith("_Base.mesh"), fname
            path = os.path.join(rbx, fname)
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36 and info["faces"] == sum(len(c) - 2 for c, _ in faces), fname
            assert K.signed_volume(path) > 0, (fname, "negative volume")
            hx = pal[meta["colours"][0]]["hex"].lstrip("#")
            o = {"mesh": fname, "group": meta["group"], "piece": meta["piece"], "tris": info["faces"],
                 "verts": info["verts"], "bbox": [info["bbox_min"], info["bbox_max"]], "pivot": meta["pivot"],
                 "emissive": meta["emissive"], "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)],
                 "colours": meta["colours"], "kind": meta["kind"], "sha256": sha(path)}
            for k in ("axis", "motion", "period", "phase", "swept_bbox", "clearance_min", "clearance_phases",
                      "tip_speed", "reach", "clearance_exempt", "sigTrack", "place", "rest_clearance"):
                if k in meta:
                    o[k] = meta[k]
            if meta.get("exception"):
                man["exceptions"]["%s/%s" % (bid, meta["piece"])] = meta["exception"]
            out["objects"][oname] = o
            key = {"mark": "tris_mark", "detail": "tris_detail", "motion": "tris_motion", "static": "tris_static"}
            out[key[meta["kind"]]] += info["faces"]
        man["buildings"][bid] = out
        man["order"].append(bid)
    p = os.path.join(exp, "manifest.json")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(man, indent=1) + "\n")
    compact = json.dumps(man, separators=(",", ":"))
    assert "]==]" not in compact
    with open(cfg["luau"], "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by %s from art/export/%s/manifest.json (format %s). Do not hand-edit.\n"
                 % (cfg["generator"], cfg["set"], FORMAT))
        fh.write("return [==[" + compact + "]==]\n")
    return man


def check(cfg, recompute=True):
    """plain Python: v1 byte-identical, every .mesh re-read, palette columns, no _Base.mesh, triangle ceilings and mark
    counts, the box rule (static bbox and swept bbox inside the v1 CollisionBox, top <= the building top), clearance
    >= 0.08 (recomputed here without Blender over 16 phases), no inside-out closed island, Luau in sync"""
    base = K._load_rbx_tool()
    n_v1 = assert_v1_identical(cfg["theme"])
    print("[%s] v1 files byte-identical to the pre-AD4 baseline: %d files" % (cfg["set"], n_v1))
    exp = cfg["export"]
    man = json.load(open(os.path.join(exp, "manifest.json"), encoding="utf-8"))
    assert man["format"] == FORMAT and man["set"] == cfg["set"], "format / set"
    assert man["mesh_id_prefix"] == "rbxasset://HAC/%s/" % cfg["set"]
    assert man["markShapes"] == mark_shapes(cfg["gold"], cfg["metal"]), "markShapes missing / stale"
    assert isinstance(man["exceptions"], dict), "exceptions must be an object"
    v1 = json.load(open(os.path.join(cfg["v1_export"], "manifest.json"), encoding="utf-8"))
    cols = {c["name"]: c["column"] for c in v1["palette"]}
    files = sorted(os.listdir(os.path.join(exp, "rbxmesh")))
    assert not [f for f in files if f.endswith("_Base.mesh")], "a file ends in _Base.mesh"
    assert not [f for f in os.listdir(exp) if f.endswith(".png")], "no palette copy in the add-on set"
    listed = sorted(o["mesh"] for b in man["buildings"].values() for o in b["objects"].values())
    assert listed == files, ("rbxmesh folder != manifest", set(listed) ^ set(files))
    assert set(man["buildings"]) == set(cfg["expect"]), ("building ids", set(man["buildings"]) ^ set(cfg["expect"]))
    for bid, b in man["buildings"].items():
        exp_b = cfg["expect"][bid]
        b1 = v1["buildings"][bid]
        lo, hi = b1["bbox"]
        assert b["collision_box"] == b1["bbox"] and b["rarity"] == b1["rarity"] and b["tris_v1"] == b1["tris"], bid
        obj_tris = read_obj_objects(os.path.join(cfg["v1_export"], "obj", bid + ".obj"))
        bld = [t for ts in obj_tris.values() for t in ts]
        statics = []
        for oname, o in b["objects"].items():
            p = os.path.join(exp, "rbxmesh", o["mesh"])
            info = base.check_mesh(p)
            assert info["faces"] == o["tris"] and info["vertex_size"] == 36 and sha(p) == o["sha256"], oname
            assert K.signed_volume(p) > 0, (oname, "winding")
            uvs, faces = K.read_mesh_uvs(p)
            assert {int(uvs[i][0] * K.COLS) for f in faces for i in f} == {cols[c] for c in o["colours"]}, oname
            assert all(c in cols for c in o["colours"]), (oname, "colour not in the v1 palette")
            assert o["group"] in GROUPS and o["group"] != "stage3_resident", oname
            assert not o["piece"].lower().startswith("roof") and "stage" not in o["piece"] and o["piece"] != "Mesh"
            if o["group"] == "stage1_lights":
                assert o["emissive"] and o["colours"] == ["lit"], (oname, "stage1 add-on must be lit only")
            box = o["swept_bbox"] if o["group"] == "Motion" else o["bbox"]
            for i in range(3):
                assert box[0][i] >= lo[i] - 1e-3 and box[1][i] <= hi[i] + 1e-3, (oname, "outside the CollisionBox",
                                                                                   box, b1["bbox"])
            if o["kind"] != "motion":
                statics += read_mesh_tris(p)
        # ceilings and marks
        mk = [o for o in b["objects"].values() if o["kind"] == "mark"]
        assert len(mk) == 1 and mk[0]["piece"] == "Mark" and mk[0]["group"] == "Base", (bid, "one M14_Mark in Base")
        assert mk[0]["tris"] == MARK[b["rarity"]]["tris"], (bid, "mark tris", mk[0]["tris"])
        mh = mk[0]["bbox"][1][1] - mk[0]["place"]["roof"][1]
        assert abs(mh - MARK[b["rarity"]]["height"]) < 0.02, (bid, "mark height", mh)
        assert mk[0]["rest_clearance"] > 0.0, (bid, "the mark's orb / ring / star touches the building")
        if exp_b.get("detail_ceiling"):
            assert b["tris_detail"] <= exp_b["detail_ceiling"], (bid, "detail over the ceiling", b["tris_detail"])
        else:
            assert b["tris_detail"] == 0, (bid, "detail on a building without a detail row")
        movers = sorted(o["piece"] for o in b["objects"].values() if o["group"] == "Motion")
        assert movers == sorted(exp_b.get("movers", [])), (bid, movers)
        bad, nisl, ncl = inverted_islands(os.path.join(exp, "obj", bid + ".obj"))
        assert not bad, (bid, "inside-out closed islands", bad)
        print("  %-22s %-9s mark %3d (%s) detail %3d%s motion %3d static %2d  islands %d (closed %d) inside-out 0"
              % (bid, b["rarity"], b["tris_mark"], MARK_TARGET[b["rarity"]], b["tris_detail"],
                 (" / %d" % exp_b["detail_ceiling"]) if exp_b.get("detail_ceiling") else "", b["tris_motion"],
                 b["tris_static"], nisl, ncl))
        for oname, o in b["objects"].items():
            if o["group"] != "Motion":
                continue
            assert o["clearance_min"] >= CLEAR_MIN and o["clearance_phases"] >= PHASES, (oname, o["clearance_min"])
            assert o["tip_speed"] <= TIP_MAX + 1e-6, (oname, "tip speed over the ceiling", o["tip_speed"])
            pt = read_mesh_tris(os.path.join(exp, "rbxmesh", o["mesh"]))
            rc = reach_of({p for t in pt for p in t}, o["pivot"], o["axis"])
            assert abs(rc - o["reach"]) <= 1.5e-3, (oname, "reach", rc, o["reach"])
            if o.get("clearance_exempt"):
                assert man["exceptions"].get("%s/%s" % (bid, o["piece"])), (oname, "exempt joint not in exceptions")
            if recompute:
                c = clearance_plain(pt, exempt_filter(bld + statics, o.get("clearance_exempt")), o["pivot"],
                                    o["axis"], o["motion"])
                assert c >= CLEAR_MIN - 1e-4, (oname, "recomputed clearance", c)
                print("      %-12s pivot %s axis %s clearance %.3f (Blender BVH %.3f)  tip %.3f studs/s  reach %.3f%s"
                      % (o["piece"], o["pivot"], o["axis"], c, o["clearance_min"], o["tip_speed"], o["reach"],
                         "  (joint exempt)" if o.get("clearance_exempt") else ""))
    luau = open(cfg["luau"], encoding="utf-8").read()
    body = luau[luau.index("[==[") + 4: luau.rindex("]==]")]
    assert json.loads(body) == man, "Luau out of sync with manifest.json"
    print("[%s] check OK: %d meshes, %d buildings, Luau in sync" % (cfg["set"], len(files), len(man["buildings"])))


# ================================================================== Blender side
try:
    import bpy, bmesh
    from mathutils import Vector, Matrix
    from mathutils.bvhtree import BVHTree
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

if IN_BLENDER:
    rot_xyz = K.rot_xyz

    # -------------------------------------------------------------- mark geometry (design studs, Blender axes)
    def bipyramid(b, p0, p1, r, sides, mat, rot=45.0):
        """spindle: apex p0 (bottom), apex p1 (top), equator ring of `sides` points at the middle (2 * sides tris)"""
        p0, p1 = Vector(p0), Vector(p1)
        mid = (p0 + p1) / 2
        bm = b.bm
        ring = [bm.verts.new(mid + Vector((x, y, 0))) for x, y in K.ngon_pts(0, 0, r, sides, rot)]
        a, c = bm.verts.new(p0), bm.verts.new(p1)
        for i in range(sides):
            j = (i + 1) % sides
            b._face((ring[j], ring[i], a), mat)
            b._face((ring[i], ring[j], c), mat)

    def flat_ring(b, c, r_out, r_in, t, mat, segs=8, R=None):
        """thin flat ring: triangular section (inner edge t thick, outer edge sharp), 6 * segs tris"""
        R = R or Matrix.Identity(3)
        bm = b.bm
        rings = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            d = Vector((math.cos(a), math.sin(a), 0))
            rings.append([bm.verts.new(Vector(c) + R @ (d * r_in + Vector((0, 0, t / 2)))),
                          bm.verts.new(Vector(c) + R @ (d * r_in - Vector((0, 0, t / 2)))),
                          bm.verts.new(Vector(c) + R @ (d * r_out))])
        for k in range(segs):
            A, B = rings[k], rings[(k + 1) % segs]
            for i in range(3):
                j = (i + 1) % 3
                b._face((A[i], A[j], B[j], B[i]), mat)

    def star3d(b, c, r, depth, mat, inner=0.45, R=None):
        """3D five-point star: 10-point outline in the local XZ plane, apexes +-depth along local Y (20 tris)"""
        R = R or Matrix.Identity(3)
        bm = b.bm
        c = Vector(c)
        pts = []
        for i in range(10):
            a = math.radians(90 + 36 * i)
            rr = r if i % 2 == 0 else r * inner
            pts.append(bm.verts.new(c + R @ Vector((rr * math.cos(a), 0, rr * math.sin(a)))))
        f, k = bm.verts.new(c + R @ Vector((0, depth, 0))), bm.verts.new(c + R @ Vector((0, -depth, 0)))
        for i in range(10):
            j = (i + 1) % 10
            b._face((pts[i], pts[j], f), mat)
            b._face((pts[j], pts[i], k), mat)

    def build_mark(b, rarity, roof_pt, gold, metal):
        """the rarity mark (AD1's recipe, doubled) on the roof point roof_pt; the spindle base is buried EMBED below
        it, so the visible height above the roof point is MARK[rarity]["height"]"""
        m = MARK[rarity]
        x, y, z = roof_pt
        bm = b.bm
        ring = [bm.verts.new((x + SPINDLE_R * math.cos(2 * math.pi * i / 8),
                              y + SPINDLE_R * math.sin(2 * math.pi * i / 8), z - EMBED)) for i in range(8)]
        apex = bm.verts.new((x, y, z + m["apex"]))
        for i in range(8):
            f = b._face((ring[i], ring[(i + 1) % 8], apex), metal)
            f[b.keep] = 1                                   # open cone: keep the outward creation winding
        C = Vector((x, y, z + m["orb"]))
        b.sphere(C, ORB_R, gold, u=6, vseg=4)
        if m["ring"]:
            R = rot_xyz(x=RING_TILT)
            secs = []
            for i in range(6):
                a = 2 * math.pi * i / 6
                rad = Vector((math.cos(a), math.sin(a), 0))
                pts = [rad * RING_OUT, rad * RING_IN + Vector((0, 0, RING_T / 2)),
                       rad * RING_IN - Vector((0, 0, RING_T / 2))]
                secs.append([bm.verts.new(C + R @ p) for p in pts])
            for i in range(6):
                A_, B_ = secs[i], secs[(i + 1) % 6]
                for k in range(3):
                    b._face((A_[k], B_[k], B_[(k + 1) % 3], A_[(k + 1) % 3]), metal)
        if m["star"]:
            sc_, sr, sd = m["star"]
            star3d(b, Vector((x, y, z + sc_)), sr, sd, gold)

    # -------------------------------------------------------------- shipped OBJ -> BVH (Blender axes)
    def obj_tris_bl(path, groups=None):
        objs = read_obj_objects(path)
        tris = []
        for name, ts in objs.items():
            if groups and not any(name.endswith("_" + g) for g in groups):
                continue
            tris += [tuple(rbx_to_bl(p) for p in t) for t in ts]
        return tris

    def bvh_of(tris):
        verts, polys, idx = [], [], {}
        for t in tris:
            f = []
            for p in t:
                k = (round(p[0], 5), round(p[1], 5), round(p[2], 5))
                if k not in idx:
                    idx[k] = len(verts)
                    verts.append(Vector(p))
                f.append(idx[k])
            polys.append(f)
        return BVHTree.FromPolygons(verts, polys, all_triangles=True), verts

    def ob_tris_bl(ob, M=None):
        M = M if M is not None else ob.matrix_world
        me = ob.data
        out = []
        for p in me.polygons:
            vs = [M @ me.vertices[i].co for i in p.vertices]
            for k in range(1, len(vs) - 1):
                out.append((tuple(vs[0]), tuple(vs[k]), tuple(vs[k + 1])))
        return out

    def peak_near(tris, x, y, r, zmin=0.0):
        """highest building vertex within xy radius r of (x, y) (the tip of a roof corner / ridge end)"""
        best = None
        for t in tris:
            for p in t:
                if p[2] >= zmin and math.hypot(p[0] - x, p[1] - y) <= r and (best is None or p[2] > best[2]):
                    best = p
        return best

    def surface_z(bvh, x, y, ztop=40.0):
        hit = bvh.ray_cast(Vector((x, y, ztop)), Vector((0, 0, -1)))
        return hit[0].z if hit[0] is not None else None

    # -------------------------------------------------------------- motion in Blender axes
    def motion_matrix(pivot_rbx, axis_rbx, mot, phase):
        ang, tr = motion_offset(mot, phase)
        Pv = Vector(rbx_to_bl(pivot_rbx))
        ax = Vector(rbx_to_bl(axis_rbx)).normalized()
        return (Matrix.Translation(Pv + Vector(rbx_to_bl(tr))) @ Matrix.Rotation(ang, 4, ax)
                @ Matrix.Translation(-Pv))

    def measure_mover(ob, bld_tris, pivot_rbx, axis_rbx, mot, period, phases=PHASES):
        """clearance (BVH, both directions, sampled faces), swept bbox (Roblox axes, 64 phases), tip speed"""
        bvh_b, bverts = bvh_of(bld_tris)
        base_tris = ob_tris_bl(ob)
        clear, at = 1e9, None
        for k in range(phases):
            M = motion_matrix(pivot_rbx, axis_rbx, mot, k / phases)
            tm = [tuple(tuple(M @ Vector(p)) for p in t) for t in base_tris]
            bvh_p, _ = bvh_of(tm)
            if bvh_p.overlap(bvh_b):
                return {"clearance_min": -1.0, "at": k / phases}
            pts = {p for t in tm for p in tri_samples(t, 3)}
            lo, hi = _bbox(list(pts), 0.6)
            for p in pts:
                hit = bvh_b.find_nearest(Vector(p))
                if hit[0] is not None and hit[3] < clear:
                    clear, at = hit[3], k / phases
            for v in bverts:
                if all(lo[i] <= v[i] <= hi[i] for i in range(3)):
                    hit = bvh_p.find_nearest(v)
                    if hit[0] is not None and hit[3] < clear:
                        clear, at = hit[3], k / phases
        allp = []
        prev, speed = None, 0.0
        n = 256
        vs = [Vector(v.co) for v in ob.data.vertices]
        Mw = ob.matrix_world
        vs = [Mw @ v for v in vs]
        for k in range(n + 1):
            M = motion_matrix(pivot_rbx, axis_rbx, mot, k / n)
            cur = [M @ v for v in vs]
            if k % 4 == 0:
                allp += [bl_to_rbx(p) for p in cur]
            if prev is not None:
                speed = max(speed, max((a - b_).length for a, b_ in zip(cur, prev)) / (period / n))
            prev = cur
        lo, hi = _bbox(allp)
        return {"clearance_min": round(clear, 4), "clearance_at": at, "clearance_phases": phases,
                "swept_bbox": [[round(v, 3) for v in lo], [round(v, 3) for v in hi]], "tip_speed": round(speed, 3)}

    # -------------------------------------------------------------- inside-out fix (BD2's, on add-on objects)
    def fix_inside_out(objs, tag):
        flipped = []
        for ob in objs:
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            seen, changed = set(), False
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
                    flipped.append((ob.name, len(isl), round(vol, 5)))
                    changed = True
            if changed:
                bm.to_mesh(ob.data)
                ob.data.update()
            bm.free()
        for row in flipped:
            print("[%s] fixed an inside-out island: %s (%d faces, volume %.5f)" % ((tag,) + row))
        return flipped

    # -------------------------------------------------------------- the add-on set of one theme
    class AddOnSet:
        def __init__(self, cfg, V1, specs):
            self.cfg, self.V1, self.specs = cfg, V1, specs
            self.pre = tree_hashes(guard_paths(cfg["theme"]))
            os.makedirs(SCRATCH2, exist_ok=True)
            K.PALETTE_PATH = os.path.join(SCRATCH2, "m14d_%s_palette_render_only.png" % cfg["theme"])
            K.EXPORT_ROOT = cfg["export"]
            K.MESH_PREFIX = "rbxasset://HAC/%s/" % cfg["set"]
            self.sc, self.info = K.build_buildings("hac_%s" % cfg["set"], specs, V1.BUILD_FN,
                                                   palette_path=K.PALETTE_PATH)
            self.mats = K.make_materials(K.get_palette_image(K.PALETTE_PATH))
            self.addons = {b[0]: [] for b in specs}      # bid -> [(ob, meta)]
            self.bld = {}
            for bid, *_ in specs:
                self.bld[bid] = obj_tris_bl(os.path.join(cfg["v1_export"], "obj", bid + ".obj"))
            self.rebuild_dev = self.compare_rebuild()

        def compare_rebuild(self):
            """largest distance from a rebuilt v1 vertex to the shipped OBJ surface (the rebuild is only used for
            renders; clearance uses the shipped OBJ)"""
            worst = {}
            for bid, objs in self.info.items():
                bvh, _ = bvh_of(self.bld[bid])
                w = 0.0
                for ob, meta in objs:
                    for v in ob.data.vertices:
                        hit = bvh.find_nearest(ob.matrix_world @ v.co)
                        w = max(w, hit[3])
                worst[bid] = round(w, 5)
            print("[%s] rebuilt v1 vs shipped OBJ, worst vertex distance: %s" % (self.cfg["set"], worst))
            return worst

        def builder(self, bid, piece, pivot=(0, 0, 0)):
            return K.Builder("%s_m14_%s" % (bid, piece), pivot)

        def add(self, bid, piece, b, group, kind, motion=None):
            coll = bpy.data.collections[bid]
            ob = b.finish(coll, self.mats)
            ob["hac_group"] = group
            ob["hac_addon"] = 1
            ob["hac_rest_loc"] = list(ob.location)
            meta = {"piece": piece, "group": group, "kind": kind,
                    "pivot": [round(v, 4) + 0.0 for v in bl_to_rbx(ob["hac_rest_loc"])]}
            if motion:
                meta.update(motion)
            self.addons[bid].append((ob, meta))
            return ob

        def statics_bl(self, bid):
            out = []
            for ob, meta in self.addons[bid]:
                if meta["group"] != "Motion":
                    out += ob_tris_bl(ob)
            return out

        def finish(self):
            objs = [ob for v in self.addons.values() for ob, _ in v]
            fix_inside_out(objs, self.cfg["set"])
            bpy.context.view_layer.update()
            # movers: clearance against the shipped v1 meshes + this building's static add-ons
            self.report = {}
            for bid, items in self.addons.items():
                rows = {}
                for ob, meta in items:
                    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
                    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
                    rows[meta["piece"]] = {"tris": tris, "group": meta["group"]}
                    if meta["group"] == "Motion":
                        ex = [{"p": rbx_to_bl(e["p"]), "d": rbx_to_bl(e["d"]), "r": e["r"], "h": e["h"]}
                              for e in meta.get("clearance_exempt", [])]
                        res = measure_mover(ob, exempt_filter(self.bld[bid] + self.statics_bl(bid), ex),
                                            meta["pivot"], meta["axis"], meta["motion"], meta["period"])
                        res["reach"] = reach_of([bl_to_rbx(p) for p in pts], meta["pivot"], meta["axis"])
                        meta.update({k: res[k] for k in res if k != "clearance_at"})
                        rows[meta["piece"]].update(res)
                    else:
                        lo, hi = _bbox([bl_to_rbx(p) for p in pts])
                        rows[meta["piece"]]["bbox"] = [lo, hi]
                    if meta["kind"] == "mark":
                        # orb / ring / star (everything above the spindle's lower part) against the shipped v1 mesh
                        bvh, _ = bvh_of(self.bld[bid])
                        zr = meta["place"]["roof"][1]
                        free = [p for p in pts if p.z > zr + 0.35]
                        rc = min(bvh.find_nearest(p)[3] for p in free)
                        tm = [t for t in ob_tris_bl(ob) if min(q[2] for q in t) > zr + 0.35]
                        if bvh_of(tm)[0].overlap(bvh):
                            rc = -1.0
                        meta["rest_clearance"] = round(rc, 4)
                        rows[meta["piece"]]["rest_clearance"] = meta["rest_clearance"]
                self.report[bid] = rows
                print("[%s] %s %s" % (self.cfg["set"], bid, json.dumps(rows)))
            return self.report

        def export(self):
            exp = self.cfg["export"]
            for d in ("obj", "fbx"):
                os.makedirs(os.path.join(exp, d), exist_ok=True)
                for old in os.listdir(os.path.join(exp, d)):
                    os.remove(os.path.join(exp, d, old))
            vl = self.sc.view_layers[0]
            win = bpy.context.window
            if win:
                win.scene = self.sc
            build = {"format": "hac-addon-m14-build/1", "blender": bpy.app.version_string, "buildings": {}}
            for bid, items in self.addons.items():
                if not items:
                    continue
                for ob in self.sc.objects:
                    ob.select_set(False, view_layer=vl)
                for ob, _ in items:
                    ob.select_set(True, view_layer=vl)
                vl.objects.active = items[0][0]
                bpy.ops.wm.obj_export(filepath=os.path.join(exp, "obj", bid + ".obj"), export_selected_objects=True,
                                      export_animation=False, apply_modifiers=True, export_uv=True,
                                      export_normals=True, export_colors=False, export_materials=True,
                                      export_triangulated_mesh=True, export_object_groups=False,
                                      export_material_groups=False, export_vertex_groups=False,
                                      export_smooth_groups=False, forward_axis="NEGATIVE_Z", up_axis="Y",
                                      global_scale=1.0, path_mode="STRIP")
                bpy.ops.export_scene.fbx(filepath=os.path.join(exp, "fbx", bid + ".fbx"), use_selection=True,
                                         object_types={"MESH"}, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                                         apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                         mesh_smooth_type="FACE", bake_anim=False, path_mode="STRIP",
                                         add_leaf_bones=False)
                e = {"objects": {}, "detail_ceiling": self.cfg["expect"][bid].get("detail_ceiling")}
                for ob, meta in items:
                    cols = sorted({ob.data.materials[p.material_index].name for p in ob.data.polygons})
                    emissive = all(c in K.EMISSIVE for c in cols)
                    assert emissive or not any(c in K.EMISSIVE for c in cols), (ob.name, "mixed emissive")
                    if emissive:
                        assert len(cols) == 1
                    m = dict(meta)
                    m["emissive"] = emissive
                    m["colours"] = cols
                    e["objects"][ob.name] = m
                    ob.select_set(False, view_layer=vl)
                build["buildings"][bid] = e
            with open(os.path.join(exp, "%s_build.json" % self.cfg["set"]), "w", encoding="utf-8",
                      newline="\n") as fh:
                json.dump(build, fh, indent=1)
                fh.write("\n")
            return build

        def post_guard(self):
            post = tree_hashes(guard_paths(self.cfg["theme"]))
            diff = sorted(k for k in set(self.pre) | set(post) if self.pre.get(k) != post.get(k))
            assert not diff, ("protected files changed during the run", diff)
            print("[%s] protected files unchanged during the run: %d" % (self.cfg["set"], len(post)))

        # ---------------------------------------------------------- renders
        def place(self, sc, bid, x, y, rz, include=None, addons=True, phase=None, groups_v1=None):
            emp = bpy.data.objects.new("inst_" + bid, None)
            emp.location = (x, y, 0)
            emp.rotation_euler = (0, 0, math.radians(rz))
            sc.collection.objects.link(emp)
            for ob in bpy.data.collections[bid].objects:
                if ob.get("hac_addon"):
                    if not addons:
                        continue
                    if include and ob["hac_group"] not in include and ob["hac_group"] != "Motion":
                        continue
                elif include and ob["hac_group"] not in include:
                    continue
                c = ob.copy()
                c.parent = emp
                c.location = Vector(ob.get("hac_rest_loc", ob.location))
                c.rotation_euler = (0, 0, 0)
                c.scale = (1, 1, 1)
                if ob.get("hac_addon") and ob["hac_group"] == "Motion" and phase is not None:
                    meta = next(m for o, m in self.addons[bid] if o == ob)
                    M = motion_matrix(meta["pivot"], meta["axis"], meta["motion"], phase)
                    c.matrix_parent_inverse = Matrix.Identity(4)
                    c.matrix_basis = M @ Matrix.Translation(c.location)
                sc.collection.objects.link(c)
            return emp

        def cam_label(self, sc, cam, text, size=0.32, light=False, lens=50, ortho=None, res=None):
            cu = bpy.data.curves.new("plabel", "FONT")
            cu.body = text
            ob = bpy.data.objects.new("plabel", cu)
            ob.data.materials.append(K.flat_material("ad4_label_light" if light else "ad4_label",
                                                     (0.92, 0.94, 1.0) if light else (0.08, 0.1, 0.18), emit=True))
            ob.parent = cam
            if ortho:
                cu.size = ortho * 0.025
                ob.location = (-ortho / 2 + ortho * 0.015, ortho / 2 * res[1] / res[0] - ortho * 0.04, -10.0)
            else:
                k = 50.0 / lens * 0.05            # round 2: the label sits 0.5 in front of the lens (was 10), so
                cu.size = size * k                # close mover views can no longer hide it behind the building
                rx, ry = res
                if rx >= ry:
                    hw = 3.6 * k
                    hh = hw * ry / rx
                else:
                    hh = 3.6 * k
                    hw = hh * rx / ry
                ob.location = (-hw + 0.15 * k, hh - 0.45 * k, -0.5)
            ob.visible_shadow = False
            sc.collection.objects.link(ob)

        def lineup(self, path, ids, addons, night, title):
            """the v1 line-up camera (ortho, elevation 28, buildings turned 32 degrees, 9.6 spacing, zc per theme)"""
            n = len(ids)
            sp = 9.6
            res = (int(520 * n), self.cfg["lineup_h"])
            sc = K.new_render_scene("ad4_lineup", res, night=night)
            xs = [i * sp for i in range(n)]
            names = {b[0]: (b[1], b[3]) for b in self.specs}
            for i, bid in enumerate(ids):
                x = xs[n - 1 - i]
                K.tile(sc, x, 0, 32.0)
                self.place(sc, bid, x, 0, 32.0, addons=addons)
                lb = K.label(sc, "%s\n%s" % names[bid], x, 8.4, 28.0, 0.78, z=2.1)
                if night:
                    lb.data.materials[0] = K.flat_material("ad4_label_light", (0.92, 0.94, 1.0), emit=True)
            ortho = sp * n + 1.5
            cam = K.ortho_camera(sc, (xs[0] + xs[-1]) / 2, self.cfg["lineup_zc"], 28.0, ortho)
            self.cam_label(sc, cam, title, light=night, ortho=ortho, res=res)
            K.do_render(sc, path)
            bpy.data.scenes.remove(sc)
            return path

        def persp_view(self, path, bid, target, dist, elev, az, res, addons=True, phase=None, text="", night=False,
                       lens=50, include=None):
            sc = K.new_render_scene("ad4_view", res, night=night)
            K.tile(sc, 0, 0, 0)
            self.place(sc, bid, 0, 0, 0, include=include, addons=addons, phase=phase)
            cam = K.persp_camera(sc, target, dist, elev, az, lens=lens)
            if text:
                self.cam_label(sc, cam, text, light=night, lens=lens, res=res)
            K.do_render(sc, path)
            bpy.data.scenes.remove(sc)
            return path

        def stitch(self, paths, out, cols):
            import numpy as np
            arrs = []
            for p in paths:
                img = bpy.data.images.load(p, check_existing=False)
                a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
                img.pixels.foreach_get(a)
                arrs.append(a.reshape(img.size[1], img.size[0], 4))
                bpy.data.images.remove(img)
                os.remove(p)
            w = max(a.shape[1] for a in arrs)
            arrs = [a if a.shape[1] == w else np.pad(a, ((0, 0), (0, w - a.shape[1]), (0, 0)), constant_values=1.0)
                    for a in arrs]
            rows = [np.concatenate(arrs[i:i + cols], axis=1) for i in range(0, len(arrs), cols)]
            rw = max(r.shape[1] for r in rows)
            rows = [r if r.shape[1] == rw else np.pad(r, ((0, 0), (0, rw - r.shape[1]), (0, 0)), constant_values=1.0)
                    for r in rows]
            full = np.concatenate(list(reversed(rows)), axis=0)
            o = bpy.data.images.new("ad4_stitch", full.shape[1], full.shape[0], alpha=False)
            o.pixels.foreach_set(full.ravel())
            o.filepath_raw = out
            o.file_format = "PNG"
            o.save()
            bpy.data.images.remove(o)
            return out

        def validate(self):
            """box rule, clearance, tip speed, ceilings on the measured report; returns a list of problems"""
            v1 = json.load(open(os.path.join(self.cfg["v1_export"], "manifest.json"), encoding="utf-8"))
            bad = []
            for bid, items in self.addons.items():
                lo, hi = v1["buildings"][bid]["bbox"]
                det = 0
                for ob, meta in items:
                    row = self.report[bid][meta["piece"]]
                    box = row["swept_bbox"] if meta["group"] == "Motion" else row["bbox"]
                    for i in range(3):
                        if box[0][i] < lo[i] - 1e-3 or box[1][i] > hi[i] + 1e-3:
                            bad.append((bid, meta["piece"], "outside the box", i, box, [lo, hi]))
                    if meta["group"] == "Motion":
                        if row["clearance_min"] < CLEAR_MIN:
                            bad.append((bid, meta["piece"], "clearance", row["clearance_min"], row.get("clearance_at")))
                        if row["tip_speed"] > TIP_MAX:
                            bad.append((bid, meta["piece"], "tip speed", row["tip_speed"]))
                        elif row["tip_speed"] > TIP_FLAG:
                            print("[%s] FLAG tip speed above %.2f: %s %s %.3f" % (self.cfg["set"], TIP_FLAG, bid,
                                                                              meta["piece"], row["tip_speed"]))
                    if meta["kind"] == "detail":
                        det += row["tris"]
                    if meta["kind"] == "mark" and row["rest_clearance"] <= 0:
                        bad.append((bid, "Mark", "touches the building", row["rest_clearance"]))
                ceil = self.cfg["expect"][bid].get("detail_ceiling", 0)
                if det > ceil:
                    bad.append((bid, "detail tris", det, ceil))
                print("[%s] %-22s detail %d / %d" % (self.cfg["set"], bid, det, ceil))
            for row in bad:
                print("[%s] PROBLEM %s" % (self.cfg["set"], row))
            return bad

        def mark_point(self, bid):
            for ob, meta in self.addons[bid]:
                if meta["kind"] == "mark":
                    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
                    return sum(pts, Vector()) / len(pts)

        def renders(self, only=None):
            os.makedirs(EVID, exist_ok=True)
            th = self.cfg["theme"]
            ids = [b[0] for b in self.specs]
            out = {}
            if not only or "lineup" in only:
                for night in (False, True):
                    tag = "night" if night else "day"
                    stem = os.path.join(EVID, "AD4_%s_lineup_%s" % (th, tag))
                    t = [self.lineup(stem + "_a.png", ids, False, night, "BEFORE (v1 as shipped), %s, 3 stars" % tag),
                         self.lineup(stem + "_b.png", ids, True, night, "AFTER round 2 (v1 + m14d add-ons, movers at "
                                                                       "rest), %s, 3 stars" % tag)]
                    out["lineup_" + tag] = self.stitch(t, stem + R2 + ".png", 1)
            if not only or "marks" in only:
                t = []
                for bid in ids:
                    c = self.mark_point(bid)
                    t.append(self.persp_view(os.path.join(EVID, "_%s_m_%s.png" % (th, bid)), bid, c, 8.0, 22.0, -32.0,
                                             (640, 640), text=bid))
                out["marks"] = self.stitch(t, os.path.join(EVID, "AD4_%s_marks_close%s.png" % (th, R2)), len(t))
            if not only or "movers" in only:
                for bid, items in self.addons.items():
                    for ob, meta in items:
                        if meta["group"] != "Motion" or meta["piece"] not in self.cfg.get("changed_movers", ()):
                            continue
                        view = self.cfg["mover_views"][meta["piece"]]
                        t = [self.persp_view(os.path.join(EVID, "_%s_v_%d.png" % (th, k)), bid, view["target"], view["dist"],
                                             view.get("elev", 20.0), view.get("az", -32.0), (720, 720),
                                             phase=ph, text="%s\n%s  phase %.2f" % (bid, meta["piece"], ph))
                             for k, ph in enumerate((0.0, 0.25, 0.5, 0.75))]
                        out["mover_" + meta["piece"]] = self.stitch(
                            t, os.path.join(EVID, "AD4_%s_mover_%s_%s%s.png" % (th, bid, meta["piece"], R2)), 4)
            if only and "detail" in only:
                for bid in self.cfg.get("detail_ids", []):
                    h = max(p[2] for t_ in self.bld[bid] for p in t_)
                    t = []
                    for az, side in ((-32.0, "front"), (148.0, "back")):
                        for addons in (False, True):
                            t.append(self.persp_view(os.path.join(EVID, "_%s_d_%s_%d.png" % (th, side, addons)), bid,
                                                     (0, 0, h * 0.5), 12.0 + h * 1.3, 24.0, az, (760, 900),
                                                     addons=addons, text="%s %s, %s" % (
                                                         side, "AFTER" if addons else "BEFORE", bid)))
                    out["detail_" + bid] = self.stitch(t, os.path.join(EVID, "AD4_%s_detail_%s%s.png" % (th, bid, R2)), 4)
            return out


    # ================================================================== driver
    def run(cfg, V1, specs, build_addons, mode="all", args=()):
        write_baseline(cfg["theme"])
        S = AddOnSet(cfg, V1, specs)
        build_addons(S)
        S.finish()
        bad = S.validate()
        result = {"problems": [str(r) for r in bad], "rebuild_dev": S.rebuild_dev}
        if mode == "all":
            assert not bad, bad
            build = S.export()
            convert(cfg, build)
            S.post_guard()
            check(cfg, recompute=False)
            result["renders"] = S.renders()
        elif mode == "renders":
            result["renders"] = S.renders(args[0].split(",") if args else None)
        S.post_guard()
        print("[%s] RESULT %s" % (cfg["set"], json.dumps(result, default=str)))
        return result
