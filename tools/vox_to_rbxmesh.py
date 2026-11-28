#!/usr/bin/env python3
"""Egg art v2: OBJ (from art/blender/hac_eggs_v2.py) -> Roblox .mesh v2.00 with real UVs + split fallback + manifest.

Reuses the verified reader / writer / checker of tools/obj_to_rbxmesh.py (same axes, scale, winding, v flip):
the OBJ is already Roblox Y-up / front -Z in studs (Blender (x,y,z) -> Roblox (x,z,-y)), positions are copied as is.

Writes (Python 3 stdlib only):
  art/export/eggs_v2/rbxmesh/<egg>_<Role>.mesh             one per object, 36-byte vertices, UVs into the palette
  art/export/eggs_v2/rbxmesh_split/<egg>_<Role>__<mat>.mesh  fallback: one per (object, palette colour), 36-byte
  art/export/eggs_v2/manifest.json                         per egg -> per role {mesh, tris, bbox, pivot, emissive,
                                                           textured, fallback:[{mesh, color, emissive, tris}]}
  studio/EggManifest.luau                                  return [==[<manifest json>]==]

Self-checks (raises on failure): every file re-read (header, byte size, index range, unit normals); triangle count of
each file equals the OBJ faces it came from; every face's UVs sit inside the palette column of its material (so a
textured part shows exactly the fallback colours); per object the split triangle total equals the textured mesh;
budgets from docs/EGG_PASS.md (stage <= 900, ShellTop + ShellBottom <= 900, egg type <= 5,000).

Usage:  python tools/vox_to_rbxmesh.py            (after running hac_eggs_v2.py in Blender)
        python tools/vox_to_rbxmesh.py --check    (only re-read the files listed in manifest.json)
"""
import argparse, glob, json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import obj_to_rbxmesh as base  # noqa: E402  (verified .mesh v2.00 reader/writer/checker)

PROJ = os.path.normpath(os.path.join(HERE, ".."))
EXPORT = os.path.join(PROJ, "art", "export", "eggs_v2")
OUT_TEX = os.path.join(EXPORT, "rbxmesh")
OUT_SPLIT = os.path.join(EXPORT, "rbxmesh_split")
LUAU = os.path.join(PROJ, "studio", "EggManifest.luau")
MESH_PREFIX = "rbxasset://HAC/eggs_v2/"
SPLIT_PREFIX = "rbxasset://HAC/eggs_v2_split/"
STAGES = ("Snug", "Crack", "Peek", "Ready")
ROLE_ORDER = ["Snug", "Crack", "Peek", "Ready", "ShellTop", "ShellBottom", "Shard1", "Shard2", "Shard3", "CrackGlow", "Ring"]
BUDGET_STAGE, BUDGET_SHELL, BUDGET_EGG = 900, 900, 5000


def r4(v):
    return [round(x, 4) for x in v]


def read_uvs(path):
    """re-read a 36/40-byte .mesh and return [(u, v)] per vertex and the faces"""
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    off, uvs = 25, []
    for _ in range(nv):
        u, v = struct.unpack_from("<2f", data, off + 24)
        uvs.append((u, v))
        off += vsize
    faces = [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]
    return uvs, faces


def signed_volume(path):
    """sum of signed tetra volumes of the re-read mesh; > 0 means the faces wind outward (closed voxel meshes)"""
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P = [struct.unpack_from("<3f", data, 25 + vsize * i) for i in range(nv)]
    off = 25 + vsize * nv
    vol = 0.0
    for i in range(nf):
        a, b, c = (P[x] for x in struct.unpack_from("<3I", data, off + 12 * i))
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return vol / 6.0


def column_of(u, columns):
    return int(u * columns)


def band_of(v):
    """palette band (Suburban pass): band 0 = rows 64..191 (v 0.25..0.75), band 1 = the outer rows (v < .25 or > .75),
    symmetric, so the OBJ v and the flipped mesh v give the same band"""
    return 0 if 0.25 <= v <= 0.75 else 1


def convert_egg(egg, e, palette, columns):
    obj_path = os.path.join(EXPORT, e["obj"])
    objects, _, V, T, N = base.read_obj(obj_path)
    by_name = {n: f for n, f in objects if f}
    out = {"family": e["family"], "objects": {}}
    for oname in sorted(by_name, key=lambda n: ROLE_ORDER.index(e["objects"][n]["role"])):
        faces = by_name[oname]
        meta = e["objects"][oname]
        role = meta["role"]
        # textured: one mesh, UVs point at palette columns; check every face's UVs against its material column
        for corners, mat in faces:
            col = palette[mat]["column"]
            band = palette[mat].get("band", 0)
            for _, ti, _ in corners:
                assert ti is not None, (oname, "face without UV")
                assert column_of(T[ti][0], columns) == col, (oname, mat, T[ti], col)
                assert band_of(T[ti][1]) == band, (oname, mat, T[ti], band)
        verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
        expected = sum(len(c) - 2 for c, _ in faces)
        fname = oname + ".mesh"
        path = os.path.join(OUT_TEX, fname)
        base.write_mesh(path, verts, tris, color=False)
        info = base.check_mesh(path)
        assert info["vertex_size"] == 36 and info["faces"] == expected == len(tris), (fname, info, expected)
        vol = signed_volume(path)
        assert vol > 0, (fname, "inward winding / negative volume", vol)   # outward faces = CCW, as in v1
        uvs, rfaces = read_uvs(path)
        used_cols = {(column_of(uvs[i][0], columns), band_of(uvs[i][1])) for f in rfaces for i in f}
        assert used_cols == {(palette[m]["column"], palette[m].get("band", 0)) for _, m in faces}, (fname, used_cols)
        # fallback: one mesh per palette colour
        mats, order = {}, []
        for f in faces:
            if f[1] not in mats:
                mats[f[1]] = []
                order.append(f[1])
            mats[f[1]].append(f)
        order.sort(key=lambda m: (palette[m].get("band", 0), palette[m]["column"]))
        fallback, split_tris = [], 0
        for m in order:
            sv, st = base.build_mesh(mats[m], {}, V, T, N, color=False)
            sname = "%s__%s.mesh" % (oname, m)
            spath = os.path.join(OUT_SPLIT, sname)
            base.write_mesh(spath, sv, st, color=False)
            si = base.check_mesh(spath)
            assert si["vertex_size"] == 36 and si["faces"] == len(st) == sum(len(c) - 2 for c, _ in mats[m]), sname
            split_tris += si["faces"]
            hx = palette[m]["hex"].lstrip("#")
            fallback.append({"mesh": sname, "material": m,
                             "color": [int(hx[i:i + 2], 16) for i in (0, 2, 4)],
                             "emissive": bool(palette[m]["emissive"]), "tris": si["faces"]})
        assert split_tris == info["faces"], (oname, split_tris, info["faces"])
        lo, hi = info["bbox_min"], info["bbox_max"]
        if role.startswith("Shard"):
            pivot = r4([(a + b) / 2 for a, b in zip(lo, hi)])   # shard: its own centre (bbox centre, Roblox axes)
        else:
            pivot = r4(meta["pivot"])
        out["objects"][role] = {
            "mesh": fname, "tris": info["faces"], "verts": info["verts"],
            "bbox": [r4(lo), r4(hi)], "size": r4(info["size"]), "pivot": pivot,
            "emissive": bool(meta["emissive"]), "textured": True, "fallback": fallback,
        }
        print("  %-28s tris %4d  verts %4d  fallback parts %d  size %s  pivot %s"
              % (fname, info["faces"], info["verts"], len(fallback), r4(info["size"]), pivot))
    objs = out["objects"]
    for s in STAGES:
        assert objs[s]["tris"] <= BUDGET_STAGE, (egg, s, objs[s]["tris"])
    shell = objs["ShellTop"]["tris"] + objs["ShellBottom"]["tris"]
    assert shell <= BUDGET_SHELL, (egg, "shell", shell)
    out["tris"] = sum(o["tris"] for o in objs.values())
    assert out["tris"] <= BUDGET_EGG, (egg, out["tris"])
    out["shell_tris"] = shell
    out["parts_textured"] = len(objs)
    out["parts_fallback"] = sum(len(o["fallback"]) for o in objs.values())
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="only re-read the files listed in manifest.json")
    a = ap.parse_args(argv)
    if a.check:
        man = json.load(open(os.path.join(EXPORT, "manifest.json"), encoding="utf-8"))
        n = 0
        for egg, e in man["eggs"].items():
            for role, o in e["objects"].items():
                assert base.check_mesh(os.path.join(OUT_TEX, o["mesh"]))["faces"] == o["tris"], (egg, role)
                assert sum(base.check_mesh(os.path.join(OUT_SPLIT, f["mesh"]))["faces"] for f in o["fallback"]) == o["tris"]
                n += 1 + len(o["fallback"])
        print("re-checked %d .mesh files" % n)
        return 0
    build = json.load(open(os.path.join(EXPORT, "eggs_v2_build.json"), encoding="utf-8"))
    pal = build["palette"]
    palette = {c["name"]: c for c in pal["colours"]}
    for d in (OUT_TEX, OUT_SPLIT):
        os.makedirs(d, exist_ok=True)
        for old in glob.glob(os.path.join(d, "*.mesh")):
            os.remove(old)
    manifest = {
        "format": "hac-eggs-v2/1",
        "generator": "tools/vox_to_rbxmesh.py (from art/blender/hac_eggs_v2.py, Blender %s)" % build["blender"],
        "axes": "Roblox axes, studs: +Y up, egg front faces -Z (LookVector); origin = egg bottom centre; "
                "geometry is stored relative to the egg origin (not recentred)",
        "mesh_id_prefix": MESH_PREFIX,
        "split_mesh_id_prefix": SPLIT_PREFIX,
        "texture": MESH_PREFIX + pal["file"],
        "vertex_size": 36,
        "voxel": build["voxel"], "seam_y": build["seam_y"], "ready_lean_deg": build["lean_deg"],
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "band": c.get("band", 0),
                     "emissive": c["emissive"]} for c in pal["colours"]],
        "eggs": {},
    }
    for egg, e in build["eggs"].items():
        print("==", egg)
        manifest["eggs"][egg] = convert_egg(egg, e, palette, pal["columns"])
    files_tex = len(glob.glob(os.path.join(OUT_TEX, "*.mesh")))
    files_split = len(glob.glob(os.path.join(OUT_SPLIT, "*.mesh")))
    assert files_tex == sum(len(e["objects"]) for e in manifest["eggs"].values())
    assert files_split == sum(e["parts_fallback"] for e in manifest["eggs"].values())
    text = json.dumps(manifest, indent=1)
    with open(os.path.join(EXPORT, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text + "\n")
    compact = json.dumps(manifest, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by tools/vox_to_rbxmesh.py from art/export/eggs_v2/manifest.json. Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    print("wrote and re-checked %d textured + %d fallback .mesh files, manifest.json, studio/EggManifest.luau"
          % (files_tex, files_split))
    for egg, e in manifest["eggs"].items():
        st = " ".join("%s %d" % (s, e["objects"][s]["tris"]) for s in STAGES)
        print("  %-15s total %4d tris | %s | shell %d | parts textured %d fallback %d"
              % (egg, e["tris"], st, e["shell_tris"], e["parts_textured"], e["parts_fallback"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
