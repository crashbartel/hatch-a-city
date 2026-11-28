"""Roblox binary meshes ("version 2.00", written by tools/obj_to_rbxmesh.py) -> .glb batches for upload (stdlib only).

Why: the art is loaded from local files (rbxasset://HAC/...). A published place needs Roblox assets, and the Open Cloud
Assets API takes .glb (a Model of MeshParts), not raw .mesh files. This writes the exact vertex data (position, normal,
UV, vertex colour) of every mesh the saved place references into batches, one glTF node per mesh, named m0001 ...

Usage:  python tools/mesh_to_glb.py                 (all meshes the place references -> publish/glb/, publish/meshes.json)
        python tools/mesh_to_glb.py --only walls_v1 (one set, for a proof)
"""
import json, os, re, struct, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLACE = os.path.join(ROOT, "place", "HatchACity_local.rbxlx")
OUT = os.path.join(ROOT, "publish", "glb")
BATCH = 40  # meshes per .glb


def content_dir() -> str:
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-Process RobloxStudioBeta | Select-Object -First 1).Path"],
                         capture_output=True, text=True).stdout.strip()
    if not out:
        sys.exit("Roblox Studio is not running")
    return os.path.join(os.path.dirname(out), "content", "HAC")


def read_mesh(path):
    data = open(path, "rb").read()
    assert data[:13] == b"version 2.00\n", "not a version 2.00 mesh: " + path
    hsize, vsize, fsize, nv, nf = struct.unpack_from("<HBBII", data, 13)
    assert hsize == 12 and fsize == 12 and vsize in (36, 40), (path, hsize, vsize, fsize)
    pos, nrm, uv, col = [], [], [], []
    off = 13 + hsize
    for _ in range(nv):
        px, py, pz, nx, ny, nz, u, v, _w = struct.unpack_from("<9f", data, off)
        pos.append((px, py, pz)); nrm.append((nx, ny, nz)); uv.append((u, v))
        if vsize == 40:
            col.append(struct.unpack_from("<4B", data, off + 36))
        off += vsize
    idx = list(struct.unpack_from("<%dI" % (nf * 3), data, off))
    return pos, nrm, uv, col, idx


EPS = 0.002  # studs: the size of the two padding triangles (far below a pixel at any play distance)


def for_import(pos, nrm, uv, col, idx):
    """What Roblox's importer does to a .glb mesh, measured on 2026-11-18 with walls_v1 (asset 113022804470094):
    it turns the mesh half a turn about Y (x -> -x, z -> -z) and moves it so its bounding-box centre is the origin.
    The game's SpecialMeshes need the ORIGINAL mesh space (the mesh origin is the model origin; code scales and offsets
    around it), so: (1) turn the mesh half a turn here, which the importer undoes; (2) add one tiny triangle at each of
    two opposite corners of a box that is symmetric about the origin, so the importer's centring moves nothing."""
    lo = [min(p[i] for p in pos) for i in range(3)]
    hi = [max(p[i] for p in pos) for i in range(3)]
    m = [max(abs(lo[i]), abs(hi[i]), EPS * 2) for i in range(3)]
    pos = list(pos) + [(m[0], m[1], m[2]), (m[0] - EPS, m[1], m[2]), (m[0], m[1] - EPS, m[2]),
                       (-m[0], -m[1], -m[2]), (-m[0], -m[1] + EPS, -m[2]), (-m[0] + EPS, -m[1], -m[2])]
    n0 = len(nrm)
    nrm = list(nrm) + [(0.0, 0.0, 1.0)] * 3 + [(0.0, 0.0, -1.0)] * 3
    uv = list(uv) + [uv[0]] * 6
    if col:
        col = list(col) + [col[0]] * 6
    idx = idx + [n0, n0 + 1, n0 + 2, n0 + 3, n0 + 4, n0 + 5]
    pos = [(-x, y, -z) for x, y, z in pos]
    nrm = [(-x, y, -z) for x, y, z in nrm]
    return pos, nrm, uv, col, idx


def write_glb(path, meshes):
    """meshes: [(node name, pos, nrm, uv, col, idx)]"""
    blob = bytearray()
    views, accessors, gl_meshes, nodes = [], [], [], []

    def add(raw, comp, typ, count, target, minmax=None, normalized=False):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw), "target": target})
        blob.extend(raw)
        acc = {"bufferView": len(views) - 1, "componentType": comp, "count": count, "type": typ}
        if minmax:
            acc["min"], acc["max"] = minmax
        if normalized:
            acc["normalized"] = True
        accessors.append(acc)
        return len(accessors) - 1

    for name, pos, nrm, uv, col, idx in meshes:
        lo = [min(p[i] for p in pos) for i in range(3)]
        hi = [max(p[i] for p in pos) for i in range(3)]
        attrs = {
            "POSITION": add(b"".join(struct.pack("<3f", *p) for p in pos), 5126, "VEC3", len(pos), 34962, (lo, hi)),
            "NORMAL": add(b"".join(struct.pack("<3f", *n) for n in nrm), 5126, "VEC3", len(nrm), 34962),
            "TEXCOORD_0": add(b"".join(struct.pack("<2f", *t) for t in uv), 5126, "VEC2", len(uv), 34962),
        }
        if col:
            attrs["COLOR_0"] = add(b"".join(struct.pack("<4B", *c) for c in col), 5121, "VEC4", len(col), 34962, normalized=True)
        indices = add(struct.pack("<%dI" % len(idx), *idx), 5125, "SCALAR", len(idx), 34963)
        gl_meshes.append({"name": name, "primitives": [{"attributes": attrs, "indices": indices, "mode": 4}]})
        nodes.append({"name": name, "mesh": len(gl_meshes) - 1})
    while len(blob) % 4:
        blob.append(0)
    doc = {"asset": {"version": "2.0", "generator": "hac mesh_to_glb"}, "scene": 0,
           "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": gl_meshes,
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(blob)))
        fh.write(struct.pack("<I4s", len(js), b"JSON")); fh.write(js)
        fh.write(struct.pack("<I4s", len(blob), b"BIN\0")); fh.write(blob)


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    src = content_dir()
    refs = sorted(set(re.findall(r"rbxasset://HAC/([A-Za-z0-9_./-]+\.mesh)", open(PLACE, encoding="utf-8", errors="ignore").read())))
    if only:
        refs = [r for r in refs if r.startswith(only + "/")]
    os.makedirs(OUT, exist_ok=True)
    table, by_set = {}, {}
    for r in refs:
        by_set.setdefault(r.split("/")[0], []).append(r)
    n = 0
    for set_name, files in by_set.items():
        for k in range(0, len(files), BATCH):
            batch_name = "%s__%02d.glb" % (set_name, k // BATCH)
            meshes = []
            for r in files[k:k + BATCH]:
                n += 1
                node = "m%04d" % n
                pos, nrm, uv, col, idx = read_mesh(os.path.join(src, *r.split("/")))
                meshes.append((node,) + for_import(pos, nrm, uv, col, idx))
                lo = [min(p[i] for p in pos) for i in range(3)]
                hi = [max(p[i] for p in pos) for i in range(3)]
                table[r] = {"node": node, "glb": batch_name, "verts": len(pos), "tris": len(idx) // 3,
                            "colours": bool(col), "lo": lo, "hi": hi}
            write_glb(os.path.join(OUT, batch_name), meshes)
    name = "meshes_%s.json" % only if only else "meshes.json"
    with open(os.path.join(ROOT, "publish", name), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(table, fh, indent=0, sort_keys=True)
    glbs = sorted(set(v["glb"] for v in table.values()))
    print("%d meshes (%d with vertex colours) in %d .glb files, largest %.1f MB -> publish/%s" % (
        len(table), sum(v["colours"] for v in table.values()), len(glbs),
        max(os.path.getsize(os.path.join(OUT, g)) for g in glbs) / 1048576, name))


if __name__ == "__main__":
    main()
