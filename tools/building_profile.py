"""building_profile.py: the SHAPE of every building, for SeeThrough's "is the camera inside it" test (M15 PB, FX5).

SeeThrough (src/client/SeeThrough.luau) used to test the camera against a building's CollisionBox, the art's bounding
box. A tapered tower (a stargazer, a pagoda, a spire) fills only the bottom of that box, so a camera in the free air
beside its roof faded the whole building (QB1 F1). This tool cuts every building into K horizontal slices of its
CollisionBox and keeps, per slice, the horizontal bounds of the geometry that lies in that slice (each triangle clipped
to the slice). src/shared/BuildingProfile.luau tests a point against those slices.

Inputs (read only):
  * the building templates in a place file (.rbxlx XML): ReplicatedStorage.HAC.Assets.Buildings. Every BasePart of a
    template with its CFrame and size; for a SpecialMesh FileMesh its MeshId, Scale and Offset. Default: this tree's
    own place file (place/HatchACity_<tree>.rbxlx, or place/HatchACity_local.rbxlx in the main tree).
  * the mesh files: rbxasset://HAC/<folder>/<file> is looked up under art/export/<folder>/ (any depth), then under the
    running Studio's content/HAC/<folder>/ (both are the same bytes; the export is the source of truth).
Output: src/shared/BuildingProfileData.luau (data only; one line per building id), K slices of 4 numbers each
(x0, x1, z0, z1) as fractions of the CollisionBox size in the box's own frame (-0.5 .. 0.5). An empty slice is written
as 1, -1, 1, -1 (min above max). Templates without a CollisionBox are skipped (SeeThrough never fades them).

Usage (from the tree's root, e.g. lanes/pb_after):
    python tools/building_profile.py                 write src/shared/BuildingProfileData.luau
    python tools/building_profile.py --check         exit 1 unless the file equals what would be written
    python tools/building_profile.py --place <path>  read another place file
    python tools/building_profile.py --report        per id: how much of the box above the eaves is air (ranked)
"""

from __future__ import annotations

import argparse
import math
import os
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT.parent.parent if ROOT.parent.name == "lanes" else ROOT
OUT = ROOT / "src/shared/BuildingProfileData.luau"
K = 8  # slices over the box height


# --- place file ------------------------------------------------------------------------------------------------------
def default_place() -> Path:
    if ROOT.parent.name == "lanes":
        p = ROOT / "place" / f"HatchACity_{ROOT.name}.rbxlx"
        if p.exists():
            return p
    return PROJECT / "place" / "HatchACity_local.rbxlx"


def props_of(item: ET.Element) -> ET.Element:
    p = item.find("Properties")
    return p if p is not None else ET.Element("Properties")


def name_of(item: ET.Element) -> str:
    for e in props_of(item):
        if e.get("name") == "Name":
            return e.text or ""
    return ""


def prop(item: ET.Element, name: str):
    for e in props_of(item):
        if e.get("name") == name:
            return e
    return None


def vec3(e) -> tuple:
    return tuple(float(e.find(k).text) for k in ("X", "Y", "Z"))


def cframe(e) -> tuple:
    keys = ("X", "Y", "Z", "R00", "R01", "R02", "R10", "R11", "R12", "R20", "R21", "R22")
    v = [float(e.find(k).text) for k in keys]
    return (v[0], v[1], v[2]), ((v[3], v[4], v[5]), (v[6], v[7], v[8]), (v[9], v[10], v[11]))


def find_buildings(root: ET.Element) -> ET.Element:
    # ReplicatedStorage > HAC > Assets > Buildings
    for rs in root.iter("Item"):
        if rs.get("class") == "ReplicatedStorage":
            for hac in rs.findall("Item"):
                if name_of(hac) == "HAC":
                    for assets in hac.findall("Item"):
                        if name_of(assets) == "Assets":
                            for b in assets.findall("Item"):
                                if name_of(b) == "Buildings":
                                    return b
    sys.exit("ReplicatedStorage.HAC.Assets.Buildings not found in the place file")


PART_CLASSES = ("Part", "WedgePart", "MeshPart", "CornerWedgePart", "TrussPart")


def walk_parts(item: ET.Element):
    for ch in item.findall("Item"):
        if ch.get("class") in PART_CLASSES:
            yield ch
        yield from walk_parts(ch)


# --- meshes ----------------------------------------------------------------------------------------------------------
def load_mesh(path: Path):
    b = path.read_bytes()
    nl = b.index(b"\n")
    ver = b[:nl].decode(errors="replace").strip()
    if not ver.startswith("version 2"):
        raise ValueError(f"{path.name}: {ver} (only version 2.00 is read)")
    o = nl + 1
    hs, vs, fs = struct.unpack_from("<HBB", b, o)
    nv, nf = struct.unpack_from("<II", b, o + 4)
    o += hs
    verts = [struct.unpack_from("<3f", b, o + i * vs) for i in range(nv)]
    o += nv * vs
    faces = [struct.unpack_from("<3I", b, o + i * fs) for i in range(nf)]
    return verts, faces


_mesh_index: dict | None = None


def content_dir() -> Path | None:
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "(Get-Process RobloxStudioBeta -ErrorAction SilentlyContinue | Select-Object -First 1).Path"],
                             capture_output=True, text=True).stdout.strip()
    except OSError:
        return None
    return Path(os.path.dirname(out)) / "content" / "HAC" if out else None


def resolve(url: str) -> Path | None:
    global _mesh_index
    if not url.startswith("rbxasset://HAC/"):
        return None
    folder, _, file = url[len("rbxasset://HAC/"):].rpartition("/")
    if _mesh_index is None:
        _mesh_index = {}
        for p in (PROJECT / "art" / "export").rglob("*.mesh"):
            _mesh_index.setdefault(p.name, []).append(p)
    cands = _mesh_index.get(file, [])
    for p in cands:
        if folder and folder in p.parts:
            return p
    if cands:
        return cands[0]
    cd = content_dir()
    if cd and (cd / folder / file).exists():
        return cd / folder / file
    return None


# --- geometry --------------------------------------------------------------------------------------------------------
def mat_apply(r, v):
    return (r[0][0] * v[0] + r[0][1] * v[1] + r[0][2] * v[2],
            r[1][0] * v[0] + r[1][1] * v[1] + r[1][2] * v[2],
            r[2][0] * v[0] + r[2][1] * v[1] + r[2][2] * v[2])


def mat_t_apply(r, v):  # transpose (inverse of a rotation)
    return (r[0][0] * v[0] + r[1][0] * v[1] + r[2][0] * v[2],
            r[0][1] * v[0] + r[1][1] * v[1] + r[2][1] * v[2],
            r[0][2] * v[0] + r[1][2] * v[1] + r[2][2] * v[2])


def box_tris(size):
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    c = [(sx * hx, sy * hy, sz * hz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    quads = [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
    tris = []
    for a, b, cc, d in quads:
        tris.append((c[a], c[b], c[cc]))
        tris.append((c[a], c[cc], c[d]))
    return tris


def clip_y(poly, y0, y1):
    def clip(pts, keep, y):
        out = []
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            ka, kb = keep(a[1]), keep(b[1])
            if ka:
                out.append(a)
            if ka != kb and b[1] != a[1]:
                t = (y - a[1]) / (b[1] - a[1])
                out.append((a[0] + (b[0] - a[0]) * t, y, a[2] + (b[2] - a[2]) * t))
        return out
    p = clip(poly, lambda y: y >= y0, y0)
    if not p:
        return p
    return clip(p, lambda y: y <= y1, y1)


def profile_of(model: ET.Element, warn) -> tuple | None:
    box = None
    parts = []
    for p in walk_parts(model):
        nm = name_of(p)
        if nm == "CollisionBox":
            box = p
        elif nm != "Root":
            parts.append(p)
    if box is None:
        return None
    bpos, brot = cframe(prop(box, "CFrame"))
    bsize = vec3(prop(box, "size"))
    tris_box = []  # triangles in the box's own frame (studs)

    def to_box(w):
        return mat_t_apply(brot, (w[0] - bpos[0], w[1] - bpos[1], w[2] - bpos[2]))

    for p in parts:
        ppos, prot = cframe(prop(p, "CFrame"))
        psize = vec3(prop(p, "size"))
        local_tris = None
        sm = next((c for c in p.findall("Item") if c.get("class") == "SpecialMesh"), None)
        if sm is not None:
            mt = prop(sm, "MeshType")
            url_e = prop(sm, "MeshContent")  # newer files: MeshContent <uri>; older: MeshId <url>
            if url_e is None:
                url_e = prop(sm, "MeshId")
            url = ((url_e.findtext("uri") or url_e.findtext("url") or url_e.text or "").strip()
                   if url_e is not None else "")
            if mt is not None and mt.text == "5" and url:  # FileMesh
                path = resolve(url)
                if path is None:
                    warn(f"{name_of(model)}: mesh not found {url}: its part box is used")
                else:
                    scale = vec3(prop(sm, "Scale")) if prop(sm, "Scale") is not None else (1, 1, 1)
                    off = vec3(prop(sm, "Offset")) if prop(sm, "Offset") is not None else (0, 0, 0)
                    verts, faces = load_mesh(path)
                    vv = [(v[0] * scale[0] + off[0], v[1] * scale[1] + off[1], v[2] * scale[2] + off[2]) for v in verts]
                    local_tris = [(vv[a], vv[b], vv[c]) for a, b, c in faces]
        if local_tris is None:
            if p.get("class") == "MeshPart":
                warn(f"{name_of(model)}: MeshPart {name_of(p)}: its part box is used")
            local_tris = box_tris(psize)  # blocks, balls, wedges: their box (conservative)
        for t in local_tris:
            w = [mat_apply(prot, v) for v in t]
            tris_box.append(tuple(to_box((x[0] + ppos[0], x[1] + ppos[1], x[2] + ppos[2])) for x in w))

    h = bsize[1]
    y_lo = -h / 2
    step = h / K
    slices = [[math.inf, -math.inf, math.inf, -math.inf] for _ in range(K)]
    for t in tris_box:
        ys = [v[1] for v in t]
        i0 = max(0, int(math.floor((min(ys) - y_lo) / step)))
        i1 = min(K - 1, int(math.floor((max(ys) - y_lo) / step)))
        for i in range(i0, i1 + 1):
            poly = clip_y(list(t), y_lo + i * step, y_lo + (i + 1) * step)
            s = slices[i]
            for v in poly:
                s[0] = min(s[0], v[0]); s[1] = max(s[1], v[0])
                s[2] = min(s[2], v[2]); s[3] = max(s[3], v[2])
    out = []
    for s in slices:
        if s[0] > s[1]:
            out.append((1.0, -1.0, 1.0, -1.0))
        else:
            out.append((s[0] / bsize[0], s[1] / bsize[0], s[2] / bsize[2], s[3] / bsize[2]))
    return bsize, out


def fmt(x: float) -> str:
    s = f"{x:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def render(profiles: dict) -> str:
    lines = [
        "--!strict",
        "-- GENERATED by tools/building_profile.py (M15 PB FX5): do not edit by hand. Per building id, K horizontal slices of",
        "-- its CollisionBox, bottom first; per slice the horizontal bounds of the art in that slice as fractions of the box",
        "-- size in the box's own frame: x0, x1, z0, z1 (-0.5 .. 0.5). An empty slice is 1, -1, 1, -1. Read by",
        "-- src/shared/BuildingProfile.luau (the rule) for SeeThrough; regenerate after any art import: the --check mode",
        "-- says when it is stale.",
        "return {",
        f"\tK = {K},",
        "\tids = {",
    ]
    for bid in sorted(profiles):
        _, sl = profiles[bid]
        nums = ", ".join(fmt(v) for s in sl for v in s)
        lines.append(f"\t\t{bid} = {{ {nums} }},")
    lines += ["\t},", "}", ""]
    return "\n".join(lines)


def air_share(sl) -> float:
    """share of the box volume above the widest slice that is air (a rough "tapered" measure for the report)"""
    areas = [max(0.0, s[1] - s[0]) * max(0.0, s[3] - s[2]) for s in sl]
    return 1.0 - sum(areas) / len(areas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--place", type=Path, default=None)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    place = a.place or default_place()
    warnings: list[str] = []
    tree = ET.parse(place)
    bfolder = find_buildings(tree.getroot())
    profiles = {}
    skipped = []
    for m in bfolder.findall("Item"):
        bid = name_of(m)
        r = profile_of(m, warnings.append)
        if r is None:
            skipped.append(bid)
        else:
            profiles[bid] = r
    text = render(profiles)
    for w in warnings:
        print("WARN", w)
    print(f"place {place.name}: {len(profiles)} profiles, {len(skipped)} templates without a CollisionBox skipped "
          f"({', '.join(sorted(skipped))}); {len(text)} bytes")
    if a.report:
        rank = sorted(profiles.items(), key=lambda kv: -air_share(kv[1][1]))
        print("rank id                               air share of the box   top slices (x0 x1 z0 z1)")
        for i, (bid, (size, sl)) in enumerate(rank, 1):
            top = " | ".join(" ".join(fmt(v) for v in s) for s in sl[-3:])
            print(f"{i:4} {bid:34} {air_share(sl):.2f}   size {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f}   {top}")
    if a.check:
        old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if old != text:
            print("STALE: src/shared/BuildingProfileData.luau differs from the place and the meshes")
            sys.exit(1)
        print("OK: src/shared/BuildingProfileData.luau is current")
        return
    if not a.report:
        OUT.write_text(text, encoding="utf-8", newline="\n")
        print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
