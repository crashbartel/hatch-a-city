#!/usr/bin/env python3
"""OBJ -> Roblox binary mesh, format "version 2.00" (Python 3 stdlib only).

One .mesh file is written per OBJ object ("o" line). Colour: per-material flat colour
taken from the MTL "Kd" (Blender writes Kd in LINEAR space, so it is converted back to
sRGB bytes) and baked into per-vertex RGBA. Materials listed in TINT_WHITE are written
as white so MeshPart.Color can tint them (vertex colour multiplies with Color).

Layout written (little-endian):
    b"version 2.00\\n"                               13 bytes, ASCII
    MeshHeader  uint16 sizeof_MeshHeader = 12
                uint8  sizeof_Vertex     = 40 (36 with --no-color)
                uint8  sizeof_Face       = 12
                uint32 numVerts
                uint32 numFaces
    Vertex      float32 px, py, pz, nx, ny, nz, u, v, w(=0)   (36 bytes)
                uint8   r, g, b, a                            (+4 bytes when sizeof_Vertex = 40)
    Face        uint32  a, b, c   (0-based, counter-clockwise front face, same as OBJ)
UV: v is flipped (v_mesh = 1 - v_obj) because Roblox meshes use a top-left UV origin.
Positions are copied unchanged: the OBJ is already exported Y-up / -Z forward in studs.

Usage:
    python obj_to_rbxmesh.py                      # all OBJs in ../art/export -> ../art/export/rbxmesh
    python obj_to_rbxmesh.py a.obj b.obj --out DIR [--no-color]
    python obj_to_rbxmesh.py --check FILE.mesh    # only re-read and print a .mesh
"""
import argparse, glob, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_IN = os.path.normpath(os.path.join(HERE, "..", "art", "export"))
DEFAULT_OUT = os.path.join(DEFAULT_IN, "rbxmesh")
TINT_WHITE = {"roof_tip_tint"}
VERSION = b"version 2.00\n"


def lin_to_srgb_byte(c):
    c = max(0.0, min(1.0, c))
    s = c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
    return int(round(s * 255))


def read_mtl(path):
    mats, cur = {}, None
    if not os.path.exists(path):
        return mats
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            p = line.split()
            if not p:
                continue
            if p[0] == "newmtl":
                cur = " ".join(p[1:])
                mats[cur] = (255, 255, 255)
            elif p[0] == "Kd" and cur is not None:
                mats[cur] = tuple(lin_to_srgb_byte(float(x)) for x in p[1:4])
    return mats


def read_obj(path):
    """Returns (objects, materials). objects: list of (name, [(corners, material)]),
    corners = [(vi, ti, ni)] with 0-based indices (ti/ni may be None)."""
    V, T, N = [], [], []
    objects, cur, mat, mats = [], None, None, {}
    base = os.path.dirname(path)
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            p = line.split()
            if not p or p[0].startswith("#"):
                continue
            k = p[0]
            if k == "v":
                V.append(tuple(float(x) for x in p[1:4]))
            elif k == "vt":
                T.append((float(p[1]), float(p[2]) if len(p) > 2 else 0.0))
            elif k == "vn":
                N.append(tuple(float(x) for x in p[1:4]))
            elif k == "mtllib":
                mats.update(read_mtl(os.path.join(base, " ".join(p[1:]))))
            elif k == "usemtl":
                mat = " ".join(p[1:])
            elif k in ("o", "g"):
                if k == "o" or cur is None:
                    cur = (" ".join(p[1:]) or "object", [])
                    objects.append(cur)
            elif k == "f":
                if cur is None:
                    cur = (os.path.splitext(os.path.basename(path))[0], [])
                    objects.append(cur)
                corners = []
                for tok in p[1:]:
                    parts = tok.split("/")
                    def idx(s, n):
                        if s == "" or s is None:
                            return None
                        i = int(s)
                        return i - 1 if i > 0 else n + i
                    vi = idx(parts[0], len(V))
                    ti = idx(parts[1], len(T)) if len(parts) > 1 else None
                    ni = idx(parts[2], len(N)) if len(parts) > 2 else None
                    corners.append((vi, ti, ni))
                cur[1].append((corners, mat))
    return objects, mats, V, T, N


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    l = (a[0] ** 2 + a[1] ** 2 + a[2] ** 2) ** 0.5 or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


def build_mesh(faces, mats, V, T, N, color=True):
    verts, lookup, tris = [], {}, []
    for corners, mat in faces:
        rgb = (255, 255, 255) if (mat in TINT_WHITE or mat not in mats) else mats[mat]
        fn = None
        ids = []
        for vi, ti, ni in corners:
            if ni is None:
                if fn is None:
                    a, b, c = (V[x[0]] for x in corners[:3])
                    fn = _norm(_cross(_sub(b, a), _sub(c, a)))
                n = fn
            else:
                n = N[ni]
            uv = T[ti] if ti is not None else (0.0, 0.0)
            key = (vi, uv, n, rgb if color else None)
            if key not in lookup:
                lookup[key] = len(verts)
                verts.append((V[vi], n, (uv[0], 1.0 - uv[1]), rgb))
            ids.append(lookup[key])
        for i in range(1, len(ids) - 1):  # fan (OBJ is already triangulated by the exporter)
            tris.append((ids[0], ids[i], ids[i + 1]))
    return verts, tris


def write_mesh(path, verts, tris, color=True):
    vsize = 40 if color else 36
    with open(path, "wb") as fh:
        fh.write(VERSION)
        fh.write(struct.pack("<HBBII", 12, vsize, 12, len(verts), len(tris)))
        for p, n, uv, rgb in verts:
            fh.write(struct.pack("<9f", p[0], p[1], p[2], n[0], n[1], n[2], uv[0], uv[1], 0.0))
            if color:
                fh.write(struct.pack("<4B", rgb[0], rgb[1], rgb[2], 255))
        for t in tris:
            fh.write(struct.pack("<3I", *t))


def check_mesh(path):
    """Re-read a .mesh written by this tool; returns a dict and raises on inconsistency."""
    data = open(path, "rb").read()
    assert data[:13] == VERSION, "bad version line %r" % data[:13]
    hsize, vsize, fsize, nv, nf = struct.unpack_from("<HBBII", data, 13)
    assert hsize == 12 and fsize == 12 and vsize in (36, 40), (hsize, vsize, fsize)
    expect = 13 + hsize + nv * vsize + nf * fsize
    assert len(data) == expect, "size %d != expected %d" % (len(data), expect)
    off = 13 + hsize
    lo, hi, colours = [1e30] * 3, [-1e30] * 3, set()
    for i in range(nv):
        px, py, pz, nx, ny, nz, u, v, w = struct.unpack_from("<9f", data, off)
        for k, c in enumerate((px, py, pz)):
            lo[k], hi[k] = min(lo[k], c), max(hi[k], c)
        nl = (nx * nx + ny * ny + nz * nz) ** 0.5
        assert 0.98 < nl < 1.02, "normal not unit at vertex %d" % i
        if vsize == 40:
            colours.add(struct.unpack_from("<4B", data, off + 36))
        off += vsize
    for i in range(nf):
        a, b, c = struct.unpack_from("<3I", data, off)
        assert max(a, b, c) < nv, "face %d index out of range" % i
        off += 12
    return {"verts": nv, "faces": nf, "vertex_size": vsize,
            "bbox_min": [round(x, 3) for x in lo], "bbox_max": [round(x, 3) for x in hi],
            "size": [round(h - l, 3) for l, h in zip(lo, hi)], "colours": len(colours)}


def convert(obj_path, out_dir, color=True):
    objects, mats, V, T, N = read_obj(obj_path)
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for name, faces in objects:
        if not faces:
            continue
        verts, tris = build_mesh(faces, mats, V, T, N, color)
        expected_tris = sum(len(c) - 2 for c, _ in faces)
        out = os.path.join(out_dir, name + ".mesh")
        write_mesh(out, verts, tris, color)
        info = check_mesh(out)
        assert info["faces"] == expected_tris, (name, info["faces"], expected_tris)
        rows.append((out, info))
        print("%-34s verts %5d  tris %5d  vsize %d  colours %2d  bbox min %s max %s  size %s"
              % (name + ".mesh", info["verts"], info["faces"], info["vertex_size"], info["colours"],
                 info["bbox_min"], info["bbox_max"], info["size"]))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("objs", nargs="*")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--no-color", action="store_true", help="write 36-byte vertices without RGBA")
    ap.add_argument("--check", action="store_true", help="treat inputs as .mesh files and only verify them")
    a = ap.parse_args(argv)
    if a.check:
        for p in a.objs:
            print(p, check_mesh(p))
        return 0
    objs = a.objs or sorted(glob.glob(os.path.join(DEFAULT_IN, "*.obj")))
    total = 0
    for o in objs:
        print("==", o)
        total += len(convert(o, a.out, color=not a.no_color))
    print("wrote and re-checked %d .mesh files into %s" % (total, a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
