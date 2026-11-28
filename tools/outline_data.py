"""Building front silhouettes for the hatch outline / constellation (M11, B21).

Reads every building's meshes in art/export (<set>/**/rbxmesh/<id>_Base.mesh + <id>_anim_*.mesh, never the star-stage
meshes; the classic rbxmesh/<id>.mesh), clips their
triangles into 16 height bands, takes each band's x extent (Roblox axes, studs, front = -Z, origin = bottom centre),
and writes src/client/HatchOutlineData.luau: { [building id] = { h, l = {x, y, ...}, r = {x, y, ...}, eave } } where l / r
are the left / right side profiles from the base corner up to the roof peak (flat lists, at most 6 points each).
Fx.outline maps them through the mesh part's CFrame and Scale. Run from anywhere: python lanes/hatch/tools/outline_data.py
(--check: regenerate in memory and compare with the file on disk).
"""
import glob
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
ROOT = HERE
while ROOT and not os.path.isdir(os.path.join(ROOT, "art", "export")):
    parent = os.path.dirname(ROOT)
    if parent == ROOT:
        sys.exit("art/export not found above " + HERE)
    ROOT = parent
OUT = os.path.join(LANE, "src", "client", "HatchOutlineData.luau")
BANDS = 16
SKIP = ("calib_", "cradle", "egg")
NOT_BUILDINGS = ("winter_v1", "santa_corner_v1", "santa_v1", "nightsky_v1", "street_v1")  # landscape / street / vendor kits, never hatched


def read_mesh(path):
    data = open(path, "rb").read()
    assert data[:13] == b"version 2.00\n", path
    hsize, vsize, fsize, nv, nf = struct.unpack_from("<HBBII", data, 13)
    off = 13 + hsize
    verts = []
    for _ in range(nv):
        verts.append(struct.unpack_from("<3f", data, off))
        off += vsize
    tris = []
    for _ in range(nf):
        tris.append(struct.unpack_from("<3I", data, off))
        off += fsize
    return verts, tris


def clip(poly, y, keep_above):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ina = a[1] >= y if keep_above else a[1] <= y
        inb = b[1] >= y if keep_above else b[1] <= y
        if ina:
            out.append(a)
        if ina != inb:
            t = (y - a[1]) / (b[1] - a[1])
            out.append((a[0] + (b[0] - a[0]) * t, y))
    return out


def profile(verts, tris):
    ys = [v[1] for v in verts]
    y0, y1 = min(ys), max(ys)
    h = y1 - y0
    if h < 0.05:
        return None
    lo = [1e9] * BANDS
    hi = [-1e9] * BANDS
    for a, b, c in tris:
        tri = [(verts[i][0], verts[i][1]) for i in (a, b, c)]
        ty0, ty1 = min(p[1] for p in tri), max(p[1] for p in tri)
        k0 = max(0, int((ty0 - y0) / h * BANDS))
        k1 = min(BANDS - 1, int((ty1 - y0) / h * BANDS))
        for k in range(k0, k1 + 1):
            bl, bh = y0 + h * k / BANDS, y0 + h * (k + 1) / BANDS
            poly = clip(clip(tri, bl, True), bh, False)
            if len(poly) >= 2:
                xs = [p[0] for p in poly]
                lo[k], hi[k] = min(lo[k], min(xs)), max(hi[k], max(xs))
    bands = [(y0 + h * k / BANDS, y0 + h * (k + 1) / BANDS, lo[k], hi[k]) for k in range(BANDS) if lo[k] < hi[k]]
    if not bands:
        return None
    w = max(b[3] for b in bands) - min(b[2] for b in bands)
    top = bands[-1]
    peak = ((top[2] + top[3]) / 2, y1)
    eave = bands[0]
    for b in bands:
        if b[3] - b[2] >= 0.85 * w:
            eave = b

    def side(i):
        pts = [(bands[0][i], y0)]
        cur = bands[0][i]
        for b in bands:
            if abs(b[i] - cur) > 0.06 * w:
                pts.append((cur, b[0]))
                if abs(b[i] - cur) > 0.15 * w:
                    pts.append((b[i], b[0]))  # a big step (a tower on a podium): a ledge, not a slope
                cur = b[i]
        pts.append((cur, top[0]))
        pts.append(peak)
        out = []
        for p in pts:
            if not out or abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) > 0.05:
                out.append(p)
        while len(out) > 6:
            # drop the interior point whose removal bends the line least
            best, bi = 1e9, 1
            for j in range(1, len(out) - 1):
                (ax, ay), (bx, by), (cx, cy) = out[j - 1], out[j], out[j + 1]
                d = abs((cx - ax) * (ay - by) - (ax - bx) * (cy - ay))
                if d < best:
                    best, bi = d, j
            out.pop(bi)
        return out

    return {"h": h, "l": side(2), "r": side(3), "eave": eave[1]}


def fmt(v):
    s = "%.2f" % v
    return "0" if s in ("0.00", "-0.00") else s.rstrip("0").rstrip(".")


def build():
    groups = []  # (building id, [mesh paths]): the Base mesh + its anim parts (upper floors), never the star stages
    for base in sorted(glob.glob(os.path.join(ROOT, "art", "export", "**", "rbxmesh", "*_Base.mesh"), recursive=True)):
        bid = os.path.basename(base)[:-len("_Base.mesh")]
        folder = os.path.dirname(base)
        if any(os.sep + n + os.sep in folder + os.sep for n in NOT_BUILDINGS):
            continue
        # M14 K1: decoration and wall-kit sets (decor_*, walls_*) are never hatched: no outline entry
        if os.path.relpath(folder, os.path.join(ROOT, "art", "export")).split(os.sep)[0].startswith(("decor", "walls")):
            continue
        parts = [p for p in sorted(glob.glob(os.path.join(folder, bid + "_*.mesh"))) if "_stage" not in p]
        groups.append((bid, parts))
    for p in sorted(glob.glob(os.path.join(ROOT, "art", "export", "rbxmesh", "*.mesh"))):
        if "_stage" not in p and not os.path.basename(p).startswith(SKIP):
            groups.append((os.path.splitext(os.path.basename(p))[0], [p]))
    lines = [
        "-- GENERATED by tools/outline_data.py (M11, B21) from art/export building meshes: do not edit.",
        "-- [building id] = { h, l = {x, y, ...}, r = {x, y, ...}, eave }: the front silhouette of its Base + anim meshes in mesh",
        "-- space (studs, Roblox axes, front -Z, origin bottom centre); l / r run from the base corner up to the roof peak.",
        "return {",
    ]
    n = 0
    for stem, parts in groups:
        verts, tris = [], []
        for p in parts:
            v, t = read_mesh(p)
            k = len(verts)
            verts += v
            tris += [(a + k, b + k, c + k) for a, b, c in t]
        pr = profile(verts, tris)
        if not pr:
            continue
        n += 1
        flat = lambda pts: ", ".join(fmt(c) for xy in pts for c in xy)
        lines.append('\t["%s"] = { h = %s, eave = %s, l = { %s }, r = { %s } },' % (
            stem, fmt(pr["h"]), fmt(pr["eave"]), flat(pr["l"]), flat(pr["r"])))
    lines.append("}")
    return "\n".join(lines) + "\n", n


def main():
    text, n = build()
    if "--check" in sys.argv:
        same = os.path.exists(OUT) and open(OUT, encoding="utf-8").read() == text
        print("outline data %s (%d buildings)" % ("up to date" if same else "DIFFERS", n))
        sys.exit(0 if same else 1)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote %s (%d buildings)" % (OUT, n))


if __name__ == "__main__":
    main()
