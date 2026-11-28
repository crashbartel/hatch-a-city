"""FK4 (M15 Part B): OBJ -> split .mesh + manifest for the starter buildings' new windows, with the assertions.

Run after hac_set_v1_fk4_mullions.py (plain Python 3 + the project's tools/, no Blender):
    python art/blender/hac_set_v1_fk4_post.py [--set classic_fix_m15] [--tag m15n]
Round 1 used the tag m15m (mullions only); round 2 (mullions + recessed panes, the final files) uses m15n.
Writes (NEW files only; refuses to touch rbxmesh / rbxmesh_split; replaces only this set's own .mesh files):
    art/export/<set>/rbxmesh_split/<object>__<material>__<tag>.mesh   (installs to content/HAC/<set>_split/)
    art/export/<set>/rbxmesh_split/manifest.json                    (mesh_id_prefix rbxasset://HAC/<set>_split/)
    art/export/<set>/ASSERTIONS.txt                                 (this script's output)
Asserts against the SHIPPED set (studio/ArtManifest.luau = what ImportArt read for main, art/export/<id>.obj,
art/export/rbxmesh_split/*.mesh, art/export/rbxmesh/<id>.mesh):
  A1 manifest: the asset bbox / size (= the CollisionBox and footprint ImportArt builds), every object's role, the
     Base object's bbox, the part count, and every part's material, colour, emissive and tint flags are identical.
     Per-mesh bbox / tris / verts may differ only for the window meshes: Base trim_white and window_dark,
     stage1_lights window_lit (listed with old -> new numbers).
  A2 OBJ triangles (positions + UVs + normals, per object and material): every removed or added triangle lies inside
     a window (frame outline + 0.03, depth -0.07..0.25 from the wall) and is trim_white / window_dark / window_lit;
     every other triangle identical (n-gon caps split along another diagonal by the exporter are accepted when the
     corners and the area are the same).
  A3 every .mesh other than the window meshes is byte- or geometrically identical to the shipped rbxmesh_split file.
  A4 the hatch-outline profile (tools/outline_data.profile) of the new Base meshes equals that of the shipped
     rbxmesh/<id>.mesh (so src/client/HatchOutlineData.luau needs no regeneration).
  A5 inside the windows (Base + stage1_lights together): no two same-facing parallel triangles that overlap lie
     closer than 0.02 (and none is coplanar), the round-2 rule; the shipped files are scanned the same way for
     comparison.
"""
import glob, hashlib, json, math, os, re, struct, sys

ROOT = r"D:\Vault\Roblox\Hatch a City Dev"
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "BI2_scratch"))
import obj_to_rbxmesh_split as split  # noqa: E402
import outline_data  # noqa: E402
import coplanar  # noqa: E402  (BI1/BI2's overlap test, read-only)

ARGS = sys.argv[1:]
SET = ARGS[ARGS.index("--set") + 1] if "--set" in ARGS else "classic_fix_m15"
TAG = ARGS[ARGS.index("--tag") + 1] if "--tag" in ARGS else "m15n"
EXP = os.path.join(ROOT, "art", "export")
SET_DIR = os.path.join(EXP, SET)
OBJ_DIR = os.path.join(SET_DIR, "obj")
OUT = os.path.join(SET_DIR, "rbxmesh_split")
PREFIX = f"rbxasset://HAC/{SET}_split/"
IDS = ["cozy_cottage", "corner_bakery"]
WINDOW_MESHES = {("base", "trim_white"), ("base", "window_dark"), ("stage1_lights", "window_lit")}
WINDOW_MATS = {"trim_white", "window_dark", "window_lit"}
assert SET not in ("rbxmesh", "rbxmesh_split") and os.path.isdir(OBJ_DIR), SET
# the converter compares each object's triangle total with the SHIPPED unsplit rbxmesh/<object>.mesh; the round-2
# windows add triangles on purpose (A1 lists them), so that comparison is switched off here (unsplit_tris = null)
split.UNSPLIT_DIR = os.path.join(SET_DIR, "no_unsplit_comparison")
assert not os.path.exists(split.UNSPLIT_DIR)
LOG = []


def say(s):
    print(s)
    LOG.append(s)


def old_manifest():
    text = open(os.path.join(ROOT, "studio", "ArtManifest.luau"), encoding="utf-8").read()
    return json.loads(text[text.index("[==[") + 4:text.rindex("]==]")])


def obj_tris(path):
    """{(object, material): {triangle: count}}, a triangle = sorted tuple of (pos, uv, normal) rounded."""
    V, VT, VN, out, obj, mat = [], [], [], {}, None, None
    for line in open(path, encoding="utf-8"):
        p = line.split()
        if not p:
            continue
        if p[0] == "v":
            V.append(tuple(round(float(x), 4) for x in p[1:4]))
        elif p[0] == "vt":
            VT.append(tuple(round(float(x), 4) for x in p[1:3]))
        elif p[0] == "vn":
            VN.append(tuple(round(float(x), 3) for x in p[1:4]))
        elif p[0] == "o":
            obj = p[1]
        elif p[0] == "usemtl":
            mat = p[1]
        elif p[0] == "f":
            corners = []
            for t in p[1:]:
                i = t.split("/")
                corners.append((V[int(i[0]) - 1], VT[int(i[1]) - 1] if len(i) > 1 and i[1] else None,
                                VN[int(i[2]) - 1] if len(i) > 2 and i[2] else None))
            assert len(corners) == 3
            k = (obj, mat)
            key = tuple(sorted(corners))
            out.setdefault(k, {})
            out[k][key] = out[k].get(key, 0) + 1
    return out


FACADE = {"front": ((1, 0, 0), (0, 1, 0)), "back": ((-1, 0, 0), (0, -1, 0)),
          "right": ((0, -1, 0), (1, 0, 0)), "left": ((0, 1, 0), (-1, 0, 0)), "attic": ((1, 0, 0), (0, 1, 0))}


def window_boxes():
    """Every rebuilt window as an AABB in OBJ (Roblox) space: frame outline + 0.03, depth -0.07..0.25 from the wall."""
    res = {}
    for ln in open(os.path.join(OBJ_DIR, "windows.txt")).read().splitlines():
        asset, side, dist, u, v, ow, oh = ln.split()
        dist, u, v, ow, oh = map(float, (dist, u, v, ow, oh))
        U, W = FACADE[side]
        pts = []
        for du in (-ow - 0.03, ow + 0.03):
            for dv in (-oh - 0.03, oh + 0.03):
                for w in (-0.07, 0.25):
                    p = [W[i] * (dist + w) + U[i] * (u + du) + (dv + v if i == 2 else 0) for i in range(3)]
                    pts.append((p[0], p[2], -p[1]))  # Blender (x, y, z) -> OBJ (x, z, -y)
        res.setdefault(asset, []).append((tuple(min(p[i] for p in pts) for i in range(3)),
                                          tuple(max(p[i] for p in pts) for i in range(3))))
    return res


def area(tri):
    a, b, c = (v[0] for v in tri)
    u = [b[i] - a[i] for i in range(3)]
    w = [c[i] - a[i] for i in range(3)]
    n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
    return 0.5 * sum(x * x for x in n) ** 0.5


def same_surface(old_tris, new_tris):
    """Two triangle lists cover the same polygons, only split along other diagonals: per normal, the same corner set
    (position, UV, normal), the same count and area."""
    def groups(ts):
        g = {}
        for t in ts:
            e = g.setdefault(t[0][2], [set(), 0.0, 0])
            e[0].update(t)
            e[1] += area(t)
            e[2] += 1
        return g
    go, gn = groups(old_tris), groups(new_tris)
    return set(go) == set(gn) and all(go[k][0] == gn[k][0] and abs(go[k][1] - gn[k][1]) < 1e-3 and go[k][2] == gn[k][2] for k in go)


def mesh_geom(path):
    data = open(path, "rb").read()
    hsize, vsize, fsize, nv, nf = struct.unpack_from("<HBBII", data, 13)
    off = 13 + hsize
    V = []
    for _ in range(nv):
        V.append(tuple(round(x, 4) for x in struct.unpack_from("<8f", data, off)))
        off += vsize
    A = 0.0
    for _ in range(nf):
        i = struct.unpack_from("<3I", data, off)
        off += fsize
        A += area([(V[k][:3],) for k in i])
    return nf, sorted(set(V)), round(A, 3)


def inside(tri, boxes, eps=1e-3):
    return any(all(all(b[0][i] - eps <= v[0][i] <= b[1][i] + eps for i in range(3)) for v in tri) for b in boxes)


def near_parallel(path, boxes, objs):
    """Same-facing parallel overlapping triangle pairs closer than 0.02 among the window triangles of `objs`."""
    recs = []
    for (obj, mat, a, b, c) in coplanar.load([path]):
        if obj not in objs or not inside(((a,), (b,), (c,)), boxes):
            continue
        n = coplanar.cross(coplanar.sub(b, a), coplanar.sub(c, a))
        L = math.sqrt(coplanar.dot(n, n))
        if L < 1e-9:
            continue
        n = tuple(x / L for x in n)
        recs.append((obj + "/" + mat, (a, b, c), n, coplanar.dot(n, a)))
    hits = []
    for i in range(len(recs)):
        for j in range(i + 1, len(recs)):
            ri, rj = recs[i], recs[j]
            if coplanar.dot(ri[2], rj[2]) < 0.9995:
                continue  # not same-facing parallel
            gap = abs(ri[3] - rj[3])
            if gap >= 0.02 - 1e-6:
                continue
            if coplanar.overlap(ri[1], rj[1], ri[2]) < 1e-4:
                continue  # neighbours in one plane that only share an edge
            hits.append((round(gap, 4), ri[0], rj[0], [round(sum(p[t] for p in ri[1]) / 3, 3) for t in range(3)]))
    return hits


def main():
    fails = []
    os.makedirs(OUT, exist_ok=True)
    for old in glob.glob(os.path.join(OUT, "*.mesh")):
        os.remove(old)  # only this set's own folder
    om = old_manifest()
    new = {"format": "hac-rbxmesh-split/1", "generator": "art/blender/hac_set_v1_fk4_post.py (tools/obj_to_rbxmesh_split.convert)",
           "mesh_id_prefix": PREFIX, "axes": om["axes"], "vertex_size": 36, "assets": {}}
    wins = window_boxes()
    for aid in IDS:
        _, data = split.convert(os.path.join(OBJ_DIR, aid + ".obj"), OUT)
        for o in data["objects"].values():
            for e in o["meshes"]:
                newname = e["mesh"][:-5] + "__" + TAG + ".mesh"
                os.replace(os.path.join(OUT, e["mesh"]), os.path.join(OUT, newname))
                e["mesh"] = newname
        new["assets"][aid] = data
        oa = om["assets"][aid]
        # A1
        for k in ("bbox_min", "bbox_max", "size", "parts"):
            if data[k] != oa[k]:
                fails.append(f"A1 {aid}: asset {k} {data[k]} != {oa[k]}")
        if set(data["objects"]) != set(oa["objects"]):
            fails.append(f"A1 {aid}: objects differ")
        changed = []
        for name, o in data["objects"].items():
            oo = oa["objects"][name]
            if o["role"] != oo["role"]:
                fails.append(f"A1 {aid}: role of {name}")
            if o["role"] == "base" and (o["bbox_min"], o["bbox_max"]) != (oo["bbox_min"], oo["bbox_max"]):
                fails.append(f"A1 {aid}: Base bbox {o['bbox_min']}..{o['bbox_max']} != {oo['bbox_min']}..{oo['bbox_max']}")
            if [(e["material"], e["color"], e["emissive"], e["tint"]) for e in o["meshes"]] != \
                    [(e["material"], e["color"], e["emissive"], e["tint"]) for e in oo["meshes"]]:
                fails.append(f"A1 {aid}: parts / palette of {name} differ")
            for e, eo in zip(o["meshes"], oo["meshes"]):
                vals = ("tris", "verts", "bbox_min", "bbox_max")
                if any(e[k] != eo[k] for k in vals):
                    if (o["role"], e["material"]) in WINDOW_MESHES:
                        changed.append(f"{name}/{e['material']} tris {eo['tris']}->{e['tris']} verts {eo['verts']}->{e['verts']} "
                                       f"bbox {eo['bbox_min']}..{eo['bbox_max']} -> {e['bbox_min']}..{e['bbox_max']}")
                    else:
                        fails.append(f"A1 {aid}: {name}/{e['material']} changed")
            if o["role"] != "base" and (o["bbox_min"], o["bbox_max"]) != (oo["bbox_min"], oo["bbox_max"]):
                changed.append(f"{name} (object) bbox {oo['bbox_min']}..{oo['bbox_max']} -> {o['bbox_min']}..{o['bbox_max']}")
        say(f"A1 {aid}: asset bbox {data['bbox_min']} .. {data['bbox_max']}, size {data['size']}, parts {data['parts']}, "
            f"roles, Base bbox and every part's material / colour / flags identical; tris {oa['tris']} -> {data['tris']}")
        for c in changed:
            say(f"   window mesh changed: {c}")
        # A2
        old_t, new_t = obj_tris(os.path.join(EXP, aid + ".obj")), obj_tris(os.path.join(OBJ_DIR, aid + ".obj"))
        removed = added = retri = 0
        for k in set(old_t) | set(new_t):
            o, n = old_t.get(k, {}), new_t.get(k, {})
            rem_other, add_other = [], []
            for tri, c in o.items():
                for _ in range(max(c - n.get(tri, 0), 0)):
                    if k[1] in WINDOW_MATS and inside(tri, wins[aid]):
                        removed += 1
                    else:
                        rem_other.append(tri)
            for tri, c in n.items():
                for _ in range(max(c - o.get(tri, 0), 0)):
                    if k[1] in WINDOW_MATS and inside(tri, wins[aid]):
                        added += 1
                    else:
                        add_other.append(tri)
            if rem_other or add_other:
                if same_surface(rem_other, add_other):
                    retri += len(rem_other)
                else:
                    fails.append(f"A2 {aid} {k}: {len(rem_other)} / {len(add_other)} triangles changed outside the windows")
        say(f"A2 {aid}: {len(wins[aid])} windows rebuilt; {removed} window triangles removed, {added} added (all inside "
            f"the windows, trim_white / window_dark / window_lit); every other surface identical in position, UV and "
            f"normal ({retri} n-gon cap triangles split along other diagonals: same corners, same area)")
        # A3
        same = geo = diff = 0
        for name, o in data["objects"].items():
            for e in o["meshes"]:
                oldf = os.path.join(EXP, "rbxmesh_split", e["mesh"].replace("__" + TAG + ".mesh", ".mesh"))
                newf = os.path.join(OUT, e["mesh"])
                if open(oldf, "rb").read() == open(newf, "rb").read():
                    same += 1
                elif mesh_geom(oldf) == mesh_geom(newf):
                    geo += 1
                else:
                    diff += 1
                    if (o["role"], e["material"]) not in WINDOW_MESHES:
                        fails.append(f"A3 {aid}: {e['mesh']} differs from the shipped file")
        say(f"A3 {aid}: shipped rbxmesh_split files: {same} byte-identical, {geo} geometrically identical, "
            f"{diff} different (window meshes only: Base trim_white / window_dark, stage1 window_lit)")
        # A4
        verts, tris = [], []
        for e in data["objects"][aid]["meshes"]:
            v, t = outline_data.read_mesh(os.path.join(OUT, e["mesh"]))
            k = len(verts)
            verts += v
            tris += [(a + k, b + k, c + k) for a, b, c in t]
        pn = outline_data.profile(verts, tris)
        po = outline_data.profile(*outline_data.read_mesh(os.path.join(EXP, "rbxmesh", aid + ".mesh")))
        fm = lambda p: (outline_data.fmt(p["h"]), outline_data.fmt(p["eave"]), [outline_data.fmt(c) for xy in p["l"] for c in xy],
                        [outline_data.fmt(c) for xy in p["r"] for c in xy])
        if fm(pn) != fm(po):
            fails.append(f"A4 {aid}: outline profile differs {fm(pn)} vs {fm(po)}")
        else:
            say(f"A4 {aid}: hatch-outline profile identical {fm(pn)}")
        # A5
        objs = {aid, aid + "_stage1_lights"}
        hn = near_parallel(os.path.join(OBJ_DIR, aid + ".obj"), wins[aid], objs)
        ho = near_parallel(os.path.join(EXP, aid + ".obj"), wins[aid], objs)
        if hn:
            fails.append(f"A5 {aid}: {len(hn)} same-facing overlapping pairs closer than 0.02 in the windows, e.g. {hn[:3]}")
        say(f"A5 {aid}: same-facing overlapping parallel pairs closer than 0.02 inside the windows: shipped {len(ho)}"
            f"{' e.g. ' + str(ho[:2]) if ho else ''}; new {len(hn)}")
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(new, fh, indent=1)
        fh.write("\n")
    for f in sorted(glob.glob(os.path.join(OUT, "*"))):
        say(f"  {os.path.basename(f)}  {hashlib.sha256(open(f, 'rb').read()).hexdigest()[:16]}")
    for f in fails:
        say("FAIL " + f)
    say("ALL ASSERTIONS PASS" if not fails else f"FAILED ({len(fails)})")
    with open(os.path.join(SET_DIR, "ASSERTIONS.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(LOG) + "\n")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
