#!/usr/bin/env python3
"""Wild West set v1: OBJ (from art/blender/hac_wildwest_v1.py) -> Roblox .mesh v2.00 with UVs + manifest.

Reuses the verified reader / writer / checker of tools/obj_to_rbxmesh.py (same axes, scale, winding, v flip as the
eggs): the OBJ is already Roblox Y-up / front -Z in studs (Blender (x, y, z) -> Roblox (x, z, -y)); positions are
copied as is, geometry stays relative to the building origin (bottom centre), never recentred.

Writes (Python 3 stdlib only):
  art/export/wildwest_v1/rbxmesh/<object>.mesh   one per object, 36-byte vertices, UVs into the palette
  art/export/wildwest_v1/manifest.json           per building -> objects {mesh, tris, verts, bbox, size, pivot,
                                                 emissive, color, role, child, animPart}
  studio/WildWestManifest.luau                   return [==[<manifest json>]==]

Self-checks (raises on failure): every file re-read (header, byte size, index range, unit normals); triangle count
equals the OBJ faces it came from; every face's UVs sit in the palette column of its material; positive signed
volume (outward winding); emissive objects are one colour; per building: tris <= rarity budget, mesh parts <= 10,
height <= rarity limit, footprint <= 7.4 x 7.4 centred, nothing below y = 0; required objects present; the four
signature buildings have their anim parts; signature_motion.json pivots equal the manifest pivots.

Usage:  python art/blender/hac_wildwest_v1_convert.py           (after the Blender export)
        python art/blender/hac_wildwest_v1_convert.py --check   (only re-read the files listed in manifest.json)
"""
import argparse, glob, json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(PROJ, "tools"))
import obj_to_rbxmesh as base  # noqa: E402  (verified .mesh v2.00 reader/writer/checker)

EXPORT = os.path.join(PROJ, "art", "export", "wildwest_v1")
OUT = os.path.join(EXPORT, "rbxmesh")
LUAU = os.path.join(PROJ, "studio", "WildWestManifest.luau")
PREFIX = "rbxasset://HAC/wildwest_v1/"
FOOT, MAX_PARTS = 7.4, 10
ROLE_CHILD = {"Base": "Base", "stage1_lights": "stage1_lights", "stage2_extras": "stage2_extras",
              "stage3_resident": "stage3_resident"}
ANIM_EXPECT = {
    "ww_goldwind_mill": {"Hub", "Sail1", "Sail2", "Sail3", "Sail4"},
    "ww_sunset_depot": {"HourHand", "MinuteHand", "Lantern1", "Lantern2", "Lantern3", "SteamCap"},
    "ww_starfall_lodge": {"Tier1", "Tier2", "Tier3", "StarLantern"},
    "ww_sunstone_observatory": {"Petal1", "Petal2", "Petal3", "Petal4", "Sunstone"},
}


def r4(v):
    return [round(x, 4) + 0.0 for x in v]


def read_mesh(path):
    data = open(path, "rb").read()
    _, vsize, _, nv, nf = struct.unpack_from("<HBBII", data, 13)
    P, UV = [], []
    for i in range(nv):
        o = 25 + vsize * i
        P.append(struct.unpack_from("<3f", data, o))
        UV.append(struct.unpack_from("<2f", data, o + 24))
    off = 25 + vsize * nv
    F = [struct.unpack_from("<3I", data, off + 12 * i) for i in range(nf)]
    return P, UV, F


def signed_volume(P, F):
    vol = 0.0
    for f in F:
        a, b, c = (P[x] for x in f)
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]))
    return vol / 6.0


def convert_building(bid, e, palette, columns):
    objects, _, V, T, N = base.read_obj(os.path.join(EXPORT, e["obj"]))
    by_name = {n: f for n, f in objects if f}
    assert set(by_name) == set(e["objects"]), (bid, sorted(by_name), sorted(e["objects"]))
    out = {"name": e["name"], "theme": "wildwest", "family": e["family"], "rarity": e["rarity"],
           "signature": e["signature"], "budget": e["budget"], "heightMax": e["heightMax"], "objects": {}}
    lo_all, hi_all = [1e9] * 3, [-1e9] * 3
    for oname in sorted(by_name):
        faces, meta = by_name[oname], e["objects"][oname]
        for corners, mat in faces:
            col = palette[mat]["column"]
            for _, ti, _ in corners:
                assert ti is not None, (oname, "face without UV")
                assert int(T[ti][0] * columns) == col, (oname, mat, T[ti], col)
        verts, tris = base.build_mesh(faces, {}, V, T, N, color=False)
        expected = sum(len(c) - 2 for c, _ in faces)
        fname = oname + ".mesh"
        path = os.path.join(OUT, fname)
        base.write_mesh(path, verts, tris, color=False)
        info = base.check_mesh(path)
        assert info["vertex_size"] == 36 and info["faces"] == expected == len(tris), (fname, info, expected)
        P, UV, F = read_mesh(path)
        vol = signed_volume(P, F)
        assert vol > 0, (fname, "inward winding / negative volume", vol)
        used = {int(UV[i][0] * columns) for f in F for i in f}
        assert used == {palette[m]["column"] for _, m in faces}, (fname, used)
        mats = sorted({m for _, m in faces}, key=lambda m: palette[m]["column"])
        emis = bool(meta["emissive"])
        if emis:
            assert len(mats) == 1 and palette[mats[0]]["emissive"], (fname, mats)
        else:
            assert not any(palette[m]["emissive"] for m in mats), (fname, "emissive colour in a textured part", mats)
        lo, hi = info["bbox_min"], info["bbox_max"]
        lo_all = [min(a, b) for a, b in zip(lo_all, lo)]
        hi_all = [max(a, b) for a, b in zip(hi_all, hi)]
        role = meta["role"]
        o = {"mesh": fname, "role": role, "child": "Anim" if role == "anim" else ROLE_CHILD[role],
             "animPart": meta["animPart"], "tris": info["faces"], "verts": info["verts"],
             "bbox": [r4(lo), r4(hi)], "size": r4(info["size"]), "pivot": r4(meta["pivot"]),
             "emissive": emis, "colours": mats,
             "color": [int(palette[mats[0]]["hex"][i:i + 2], 16) for i in (1, 3, 5)]}
        out["objects"][oname] = o
        print("  %-46s tris %4d verts %4d size %s pivot %s%s" % (fname, o["tris"], o["verts"], o["size"], o["pivot"],
                                                                " NEON" if emis else ""))
    objs = out["objects"]
    roles = {o["role"] for o in objs.values()}
    assert {"Base", "stage1_lights"} <= roles, (bid, roles)
    anim = {o["animPart"] for o in objs.values() if o["role"] == "anim"}
    assert anim == ANIM_EXPECT.get(bid, set()), (bid, anim)
    out["tris"] = sum(o["tris"] for o in objs.values())
    out["parts"] = len(objs)
    out["bbox"] = [r4(lo_all), r4(hi_all)]
    out["size"] = r4([h - l for l, h in zip(lo_all, hi_all)])
    assert out["tris"] <= e["budget"], (bid, "tris", out["tris"], e["budget"])
    assert out["parts"] <= MAX_PARTS, (bid, "parts", out["parts"])
    assert hi_all[1] <= e["heightMax"] + 1e-3, (bid, "height", hi_all[1])
    assert lo_all[1] >= -1e-3, (bid, "below ground", lo_all[1])
    for k in (0, 2):
        assert max(abs(lo_all[k]), abs(hi_all[k])) <= FOOT / 2 + 1e-3, (bid, "footprint", k, lo_all[k], hi_all[k])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    if a.check:
        man = json.load(open(os.path.join(EXPORT, "manifest.json"), encoding="utf-8"))
        n = 0
        for bid, b in man["buildings"].items():
            for oname, o in b["objects"].items():
                assert base.check_mesh(os.path.join(OUT, o["mesh"]))["faces"] == o["tris"], (bid, oname)
                n += 1
        print("re-checked %d .mesh files" % n)
        return 0
    build = json.load(open(os.path.join(EXPORT, "wildwest_v1_build.json"), encoding="utf-8"))
    pal = build["palette"]
    palette = {c["name"]: c for c in pal["colours"]}
    os.makedirs(OUT, exist_ok=True)
    for old in glob.glob(os.path.join(OUT, "*.mesh")):
        os.remove(old)
    manifest = {
        "format": "hac-wildwest-v1/1",
        "generator": "art/blender/hac_wildwest_v1_convert.py (from art/blender/hac_wildwest_v1.py, Blender %s)" % build["blender"],
        "axes": "Roblox axes, studs: +Y up, building front faces -Z (LookVector); origin = bottom centre of the "
                "footprint; geometry is stored relative to that origin (not recentred); pivot = Roblox position of "
                "the part's authored pivot (PivotOffset when the part sits at the origin)",
        "mesh_id_prefix": PREFIX, "texture": PREFIX + pal["file"], "vertex_size": 36,
        "palette": [{"name": c["name"], "hex": c["hex"], "column": c["column"], "emissive": c["emissive"]}
                    for c in pal["colours"]],
        "motion": "art/export/wildwest_v1/signature_motion.json",
        "buildings": {},
    }
    for bid, e in build["buildings"].items():
        print("==", bid)
        manifest["buildings"][bid] = convert_building(bid, e, palette, pal["columns"])
    # pivots in the motion file must equal the manifest pivots
    mot = json.load(open(os.path.join(EXPORT, "signature_motion.json"), encoding="utf-8"))
    for bid, mb in mot["buildings"].items():
        b = manifest["buildings"][bid]
        assert b["signature"] == mb["signature"], bid
        for part, pc in mb["pieces"].items():
            o = b["objects"][pc["object"]]
            assert o["animPart"] == part and all(abs(x - y) < 1e-3 for x, y in zip(o["pivot"], pc["pivot"])), (bid, part)
            assert o["emissive"] == pc["emissive"], (bid, part, "emissive")
    files = len(glob.glob(os.path.join(OUT, "*.mesh")))
    assert files == sum(b["parts"] for b in manifest["buildings"].values())
    with open(os.path.join(EXPORT, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(manifest, indent=1) + "\n")
    compact = json.dumps(manifest, separators=(",", ":"))
    assert "]==]" not in compact
    with open(LUAU, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("-- Generated by art/blender/hac_wildwest_v1_convert.py from art/export/wildwest_v1/manifest.json. "
                 "Do not hand-edit.\n")
        fh.write("return [==[" + compact + "]==]\n")
    print("wrote and re-checked %d .mesh files, manifest.json, studio/WildWestManifest.luau" % files)
    for bid, b in manifest["buildings"].items():
        print("  %-26s %-9s tris %4d / %4d  parts %2d  size %s" % (bid, b["rarity"], b["tris"], b["budget"], b["parts"], b["size"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
