#!/usr/bin/env python3
"""OBJ -> Roblox binary mesh v2.00, split per (object, material) (Python 3 stdlib only).

Why: a SpecialMesh (FileMesh, no TextureId) renders in Part.Color and ignores baked vertex colours, so each
palette colour must be its own part. This writes one `.mesh` per (OBJ object, material) with 36-byte vertices
(no RGBA), named `<object>__<material>.mesh`, plus `manifest.json` holding the colour, emissive flag, triangle
count and bounding boxes that `studio/ImportArt.luau` needs.

Conventions are exactly those of `obj_to_rbxmesh.py` (whose reader/writer/checker are reused): positions copied
unchanged (the OBJ is already Roblox Y-up / front -Z, in studs), counter-clockwise front faces, v flipped.

Self-check: every file is re-read (header, size, index range, unit normals), its triangle count must equal the
OBJ faces of that material, and per object the split triangle total must equal the unsplit
`art/export/rbxmesh/<object>.mesh` when that file exists.

Usage:
    python obj_to_rbxmesh_split.py              # all OBJs in ../art/export -> ../art/export/rbxmesh_split
    python obj_to_rbxmesh_split.py a.obj --out DIR
"""
import argparse, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import obj_to_rbxmesh as base  # noqa: E402  (reuse the verified reader/writer/checker)

DEFAULT_IN = base.DEFAULT_IN
DEFAULT_OUT = os.path.join(DEFAULT_IN, "rbxmesh_split")
UNSPLIT_DIR = base.DEFAULT_OUT
# whole "_"-separated tokens only, so "straw_light" / "leaf_light" (pale colours) are NOT emissive; MTL Ke > 0 also counts
EMISSIVE_WORDS = ("lit", "glow", "neon", "lamp", "emissive")
TINT = base.TINT_WHITE  # materials meant to be tinted at runtime (egg roof tip)


def read_mtl_full(path):
    """{material: {"rgb": (r,g,b) sRGB bytes, "ke": (r,g,b) linear floats}}"""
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
                mats[cur] = {"rgb": (255, 255, 255), "ke": (0.0, 0.0, 0.0)}
            elif cur is not None and p[0] == "Kd":
                mats[cur]["rgb"] = tuple(base.lin_to_srgb_byte(float(x)) for x in p[1:4])
            elif cur is not None and p[0] == "Ke":
                mats[cur]["ke"] = tuple(float(x) for x in p[1:4])
    return mats


def is_emissive(name, info):
    by_name = any(w in name.lower().replace("-", "_").split("_") for w in EMISSIVE_WORDS)
    by_ke = info is not None and max(info["ke"]) > 0.0
    return bool(by_name or by_ke)


def r3(v):
    return [round(x, 4) for x in v]


def safe(s):
    return "".join(c if (c.isalnum() or c in "_-") else "_" for c in s)


def role_of(asset, obj):
    """'base' for the asset's own object, else the suffix after '<asset>_' (stage1_lights, Snug, Peek_rooftip...)."""
    if obj == asset:
        return "base"
    if obj.startswith(asset + "_"):
        return obj[len(asset) + 1:]
    return obj


def merge_box(box, lo, hi):
    if box is None:
        return [list(lo), list(hi)]
    return [[min(a, b) for a, b in zip(box[0], lo)], [max(a, b) for a, b in zip(box[1], hi)]]


def convert(obj_path, out_dir):
    asset = os.path.splitext(os.path.basename(obj_path))[0]
    objects, _, V, T, N = base.read_obj(obj_path)
    mtl = {}
    with open(obj_path, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("mtllib "):
                mtl.update(read_mtl_full(os.path.join(os.path.dirname(obj_path), line[7:].strip())))
    os.makedirs(out_dir, exist_ok=True)
    a_out = {"source": os.path.basename(obj_path), "objects": {}}
    a_box = None
    for name, faces in objects:
        if not faces:
            continue
        by_mat, order = {}, []
        for f in faces:
            m = f[1] or "default"
            if m not in by_mat:
                by_mat[m] = []
                order.append(m)
            by_mat[m].append(f)
        o_box, meshes, o_tris = None, [], 0
        for m in order:
            mfaces = by_mat[m]
            verts, tris = base.build_mesh(mfaces, {}, V, T, N, color=False)
            expected = sum(len(c) - 2 for c, _ in mfaces)
            fname = "%s__%s.mesh" % (safe(name), safe(m))
            path = os.path.join(out_dir, fname)
            base.write_mesh(path, verts, tris, color=False)
            info = base.check_mesh(path)
            assert info["vertex_size"] == 36, (fname, info)
            assert info["faces"] == expected == len(tris), (fname, info["faces"], expected)
            mi = mtl.get(m)
            meshes.append({
                "mesh": fname, "material": m,
                "color": list(mi["rgb"]) if mi else [255, 255, 255],
                "emissive": is_emissive(m, mi), "tint": m in TINT,
                "tris": info["faces"], "verts": info["verts"],
                "bbox_min": info["bbox_min"], "bbox_max": info["bbox_max"],
            })
            o_tris += info["faces"]
            o_box = merge_box(o_box, info["bbox_min"], info["bbox_max"])
        unsplit = os.path.join(UNSPLIT_DIR, name + ".mesh")
        unsplit_tris = base.check_mesh(unsplit)["faces"] if os.path.exists(unsplit) else None
        if unsplit_tris is not None:
            assert unsplit_tris == o_tris, ("triangle total differs from unsplit", name, o_tris, unsplit_tris)
        a_out["objects"][name] = {
            "role": role_of(asset, name), "tris": o_tris, "unsplit_tris": unsplit_tris,
            "bbox_min": r3(o_box[0]), "bbox_max": r3(o_box[1]),
            "size": r3([h - l for l, h in zip(*o_box)]), "meshes": meshes,
        }
        a_box = merge_box(a_box, o_box[0], o_box[1])
        print("%-30s role %-16s parts %2d  tris %4d  unsplit %-5s  size %s" % (
            name, role_of(asset, name), len(meshes), o_tris, unsplit_tris, r3([h - l for l, h in zip(*o_box)])))
    a_out["bbox_min"], a_out["bbox_max"] = r3(a_box[0]), r3(a_box[1])
    a_out["size"] = r3([h - l for l, h in zip(*a_box)])
    a_out["tris"] = sum(o["tris"] for o in a_out["objects"].values())
    a_out["parts"] = sum(len(o["meshes"]) for o in a_out["objects"].values())
    return asset, a_out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("objs", nargs="*")
    ap.add_argument("--out", default=DEFAULT_OUT)
    a = ap.parse_args(argv)
    objs = a.objs or sorted(glob.glob(os.path.join(DEFAULT_IN, "*.obj")))
    for old in glob.glob(os.path.join(a.out, "*.mesh")):  # no stale files from renamed materials
        os.remove(old)
    manifest = {
        "format": "hac-rbxmesh-split/1",
        "generator": "tools/obj_to_rbxmesh_split.py",
        "mesh_id_prefix": "rbxasset://HAC/meshes_split/",
        "axes": "Roblox axes, studs: +Y up, front faces -Z (model LookVector); origin = bottom centre of the footprint",
        "vertex_size": 36,
        "assets": {},
    }
    files = 0
    for o in objs:
        print("==", o)
        asset, data = convert(o, a.out)
        manifest["assets"][asset] = data
        files += data["parts"]
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=1)
        fh.write("\n")
    on_disk = len(glob.glob(os.path.join(a.out, "*.mesh")))
    assert on_disk == files, (on_disk, files)
    print("wrote and re-checked %d .mesh files + manifest.json into %s" % (files, a.out))
    for k, v in manifest["assets"].items():
        print("  %-16s parts %3d  tris %5d  size %s" % (k, v["parts"], v["tris"], v["size"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
