"""Snowy roof palettes for the snowfall event (M10 A26, docs/m10/A26_snowfall_plan.md, ruling R-X2).

Every themed building's Base mesh samples one 8 px column of its set's 512 x 512 palette PNG per face
(art/blender/hac_suburban_kit.py PALETTE / COLS). For each set whose roofs have their OWN palette colours this writes
    art/export/<set>/hac_<name>_palette_snow.png
= the set's palette with only those roof columns repainted snow white. World.luau swaps the Base mesh's TextureId to it
while it snows. No geometry, no re-export, no re-import; existing files are never written.
tools/install_content.py copies every PNG under art/export/<set>/ (outside obj / fbx / renders / preview) to
<Studio content>/HAC/<set>/, so the new files are installed with no installer change.

    python tools/snow_palettes.py                   write the 14 snowy PNGs (deterministic; refuses to overwrite an
                                                     existing palette that is not a *_snow.png; a twin that is already
                                                     right is reported "unchanged" and not rewritten)
    python tools/snow_palettes.py --check           re-read every generated file and assert: size = base palette size;
                                                     only the roof columns differ, and they hold the snow colour; every
                                                     ELIGIBLE building's roof faces sample snow through their real OBJ
                                                     UVs (and every other face samples exactly its base colour); the
                                                     eligibility rule recomputed from the generated PNGs gives ELIGIBLE;
                                                     World.luau's SNOW ids (if present) = ELIGIBLE + CLASSIC
    python tools/snow_palettes.py --check --world docs/m10/work_A26/src/client/World.luau   same, another World copy
    python tools/snow_palettes.py --report          per-building roof coverage table
    ... --export K2_scratch/export                  any mode, on a COPY of art/export (a dry run that never touches art/)

M14 Part 4 (review RV2 section 9, director's ruling): every `<theme>_v2` set owns its palette PNG and, for the snow
themes, its snowy twin; this tool generates the twins (art workers never hand-write them). Each set reads only its own
folder's OBJs and its own manifest.json palette columns. v1 files are never written by a v2 row (each row writes only
inside its own folder). Contemporary, Cyberpunk and Art Deco have no snow set.

Standard library only (zlib PNG codec for the 8-bit RGB, filter-0 PNGs the kit writes; anything else stops).
"""
import glob, json, math, os, re, struct, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE_ROOT = ROOT  # the tree whose src/client/World.luau is checked (a lane, or the project root)
while ROOT and not os.path.isdir(os.path.join(ROOT, "art", "export")):  # M14 K1: art lives only in the project root
    if os.path.dirname(ROOT) == ROOT:
        sys.exit("art/export not found above " + LANE_ROOT)
    ROOT = os.path.dirname(ROOT)
EXPORT = os.path.join(ROOT, "art", "export")
if "--export" in sys.argv:  # M14 K2: run on a copy of the art folders (dry run / tests)
    EXPORT = os.path.abspath(sys.argv[sys.argv.index("--export") + 1])

SNOW = "F0F4F8"        # snow on a roof (slightly cool white: pure white blows out under Brightness 3)
SNOW_SHADE = "D9E1EA"  # the set's darker roof shade becomes shaded snow, so roof planes keep some contrast
# set folder -> (palette png, {roof colour: snow hex}). Roof colours = colours whose Base faces are roofs only (no or
# almost no wall faces), measured from the OBJ exports (--report).
SETS = {
    "suburban_v1": ("hac_suburban_palette.png", {"roof_slate": SNOW, "roof_charcoal": SNOW,
                                                 "roof_slate_dark": SNOW_SHADE, "roof_charcoal_dark": SNOW_SHADE}),
    "victorian_v1": ("hac_victorian_palette.png", {"vc_slate": SNOW}),
    "japanese_v1": ("hac_japanese_palette.png", {"tile_slate": SNOW, "tile_dark": SNOW_SHADE}),
    "medieval_v1": ("hac_medieval_palette.png", {"terracotta": SNOW, "copper": SNOW, "slate": SNOW_SHADE}),
    "industrial_v1": ("hac_industrial_palette.png", {"roof_charcoal": SNOW}),
    # teapot_blue and mush_red left out (A26 renders): they are the Teapot Tearoom's whole body and the Toadstool's
    # whole cap, which turned into an all-white teapot / mushroom, not a snowy roof
    "storybook_v1": ("hac_storybook_palette.png", {"roof_plum": SNOW}),
    "wildwest_v1": ("hac_wildwest_palette.png", {"tile": SNOW, "tile_dk": SNOW_SHADE}),
    "modern_v1": ("hac_modern_palette.png", {"roof_navy": SNOW}),
    "seaside_v1": ("hac_seaside_palette.png", {"navy": SNOW}),
    # M14 Part 4 (RV2 section 9): the new buildings' sets own their palette and twin; same PNG name and roof map as v1
    "suburban_v2": ("hac_suburban_palette.png", {"roof_slate": SNOW, "roof_charcoal": SNOW,
                                                 "roof_slate_dark": SNOW_SHADE, "roof_charcoal_dark": SNOW_SHADE}),
    "victorian_v2": ("hac_victorian_palette.png", {"vc_slate": SNOW}),
    "japanese_v2": ("hac_japanese_palette.png", {"tile_slate": SNOW, "tile_dark": SNOW_SHADE}),
    "medieval_v2": ("hac_medieval_palette.png", {"terracotta": SNOW, "copper": SNOW, "slate": SNOW_SHADE}),
    "industrial_v2": ("hac_industrial_palette.png", {"roof_charcoal": SNOW}),
}
COVER_MIN, WALL_MAX = 0.30, 5.0  # eligible: snow covers >= 30 % of the roof-like area, <= 5 sq studs of wall turn white
ELIGIBLE = sorted([
    "sb_cape_cottage", "sb_dormer_house", "sb_foursquare", "sb_maple_ranch", "sb_porch_bungalow", "sb_stone_cottage",
    "sb_stonegate_lodge", "sb_turret_house", "sb_twin_gable", "sb_wraparound",
    "vc_gabled_manor", "vc_painted_cottage", "vc_raven_tower_house", "vc_turret_mansion",
    "jp_bamboo_teahouse", "jp_garden_villa", "jp_lake_pavilion", "jp_lantern_shop", "jp_machiya_house", "jp_ryokan_inn",
    "jp_sky_pagoda", "jp_tea_stall", "jp_three_tier_pagoda",
    "mv_blacksmith_forge", "mv_cobble_bakery", "mv_guild_tower", "mv_market_hall", "mv_mill_house", "mv_timber_cottage",
    "in_boiler_house", "in_brick_workshop", "in_sawtooth_factory",
    "st_cuckoo_clock_shop",
    "ww_general_store", "ww_goldwind_mill", "ww_sunset_depot", "md_maple_bungalow", "ss_boathouse",
    "jp_pottery_stall", "jp_umbrella_shop", "mv_cloth_stall", "mv_potion_shop", "sb_pet_shop", "sb_playground", "vc_bandstand", "vc_hat_shop", "vc_sweet_shop",  # M14 Part 4 v2 sets
])
# classic art: untextured per-material parts; World colours their `roof*` parts instead (no palette)
COLW = 8  # every palette column is 8 px wide: 64 columns on the kit's 512 px PNGs, 32 on the 256 px Wild West / Modern ones
CLASSIC = sorted(["cozy_cottage", "corner_bakery", "brick_rowhouse", "blue_townhouse", "treehouse_flat", "clocktower_manor"])


def read_png(path):
    d = open(path, "rb").read()
    assert d[:8] == b"\x89PNG\r\n\x1a\n", f"{path}: not a PNG"
    i, idat, ihdr = 8, b"", None
    while i < len(d):
        n, = struct.unpack(">I", d[i:i + 4])
        t = d[i + 4:i + 8]
        if t == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", d[i + 8:i + 21])
        elif t == b"IDAT":
            idat += d[i + 8:i + 8 + n]
        i += 12 + n
    w, h, depth, ctype, _, _, interlace = ihdr
    assert depth == 8 and ctype == 2 and interlace == 0, f"{path}: only 8-bit RGB, non-interlaced is supported"
    raw = zlib.decompress(idat)
    stride = 1 + 3 * w
    assert len(raw) == stride * h, f"{path}: bad image data length"
    rows = []
    for y in range(h):
        line = raw[y * stride:(y + 1) * stride]
        assert line[0] == 0, f"{path}: row {y} uses PNG filter {line[0]} (only 0 is supported)"
        rows.append(bytearray(line[1:]))
    return w, h, rows


def encode_png(w, h, rows):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)

    def chunk(t, data):
        c = struct.pack(">I", len(data)) + t + data
        return c + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def hex_rgb(h):
    return bytes(int(h[k:k + 2], 16) for k in (0, 2, 4))


def palette_of(folder):
    m = json.load(open(os.path.join(EXPORT, folder, "manifest.json"), encoding="utf-8"))
    return {p["name"]: p["column"] for p in m["palette"]}


def paths(folder):
    png = SETS[folder][0]
    return os.path.join(EXPORT, folder, png), os.path.join(EXPORT, folder, png.replace("_palette.png", "_palette_snow.png"))


def snowy_rows(folder):
    src, _ = paths(folder)
    w, h, rows = read_png(src)
    col_of = palette_of(folder)
    colw = COLW
    for name, hexv in SETS[folder][1].items():
        c = col_of[name]  # KeyError = the colour left the set's palette: fix SETS
        rgb = hex_rgb(hexv)
        for r in rows:
            for x in range(c * colw, (c + 1) * colw):
                r[3 * x:3 * x + 3] = rgb
    return w, h, rows


def write_all():
    for folder in SETS:
        src, dst = paths(folder)
        assert dst != src and dst.endswith("_palette_snow.png")
        assert os.path.dirname(dst) == os.path.join(EXPORT, folder)  # a row writes only inside its own set folder
        data = encode_png(*snowy_rows(folder))
        if os.path.exists(dst) and open(dst, "rb").read() == data:
            print(f"{folder}: unchanged {os.path.relpath(dst, ROOT)}")
            continue
        with open(dst, "wb") as fh:
            fh.write(data)
        print(f"{folder}: wrote {os.path.relpath(dst, ROOT)} ({len(SETS[folder][1])} roof columns, {len(data)} bytes)")


def obj_faces(path):
    """Base-object triangles of an OBJ: (material, area, normal y, centroid y, [u of each corner])."""
    V, VT, out, obj, mat = [], [], [], None, None
    for line in open(path, encoding="utf-8", errors="replace"):
        if line.startswith("v "):
            V.append(tuple(map(float, line.split()[1:4])))
        elif line.startswith("vt "):
            VT.append(tuple(map(float, line.split()[1:3])))
        elif line.startswith("o "):
            obj = line[2:].strip()
        elif line.startswith("usemtl"):
            mat = line.split()[1]
        elif line.startswith("f ") and obj and obj.endswith("_Base"):
            idx = [t.split("/") for t in line.split()[1:]]
            pts = [V[int(t[0]) - 1] for t in idx]
            us = [VT[int(t[1]) - 1][0] if len(t) > 1 and t[1] else None for t in idx]
            for k in range(1, len(pts) - 1):
                a, b, c = pts[0], pts[k], pts[k + 1]
                u = [b[i] - a[i] for i in range(3)]
                v = [c[i] - a[i] for i in range(3)]
                n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
                ar = 0.5 * math.sqrt(sum(x * x for x in n))
                if ar > 0:
                    out.append((mat, ar, n[1] / (2 * ar), (a[1] + b[1] + c[1]) / 3, [us[0], us[k], us[k + 1]]))
    return out


def buildings(folder):
    # each set reads only its OWN folder's OBJs: a `<theme>_v2` building is judged against the `<theme>_v2` palette and
    # twin that World actually loads (World.luau swaps "_palette.png" -> "_palette_snow.png" in the same folder)
    return sorted(glob.glob(os.path.join(EXPORT, folder, "**", "obj", "*.obj"), recursive=True))


def check(world_path):
    fails = []
    eligible = []
    for folder in SETS:  # M14 K2: a v2 row is its v1 row in another folder (RV2 section 9), with the same roof columns
        if folder.endswith("_v2"):
            v1 = folder[:-3] + "_v1"
            if SETS.get(v1) != SETS[folder]:
                fails.append(f"{folder}: PNG name / roof map differ from {v1}")
            elif any(palette_of(folder).get(n) != palette_of(v1).get(n) for n in SETS[folder][1]):
                fails.append(f"{folder}: a roof colour sits in another palette column than in {v1}")
    for folder, (_, cols) in SETS.items():
        src, dst = paths(folder)
        bw, bh, base = read_png(src)
        assert os.path.exists(dst), f"missing {dst}: run python tools/snow_palettes.py"
        w, h, snow = read_png(dst)
        if (w, h) != (bw, bh):
            fails.append(f"{folder}: size {w}x{h} != base {bw}x{bh}")
        col_of = palette_of(folder)
        colw = COLW
        want = {col_of[n]: hex_rgb(hx) for n, hx in cols.items()}
        changed = set()
        for y in range(h):
            for x in range(w):
                s, b = bytes(snow[y][3 * x:3 * x + 3]), bytes(base[y][3 * x:3 * x + 3])
                c = x // colw
                if c in want:
                    if s != want[c]:
                        fails.append(f"{folder}: column {c} pixel ({x},{y}) is not the snow colour")
                        break
                    changed.add(c)
                elif s != b:
                    fails.append(f"{folder}: non-roof column {c} pixel ({x},{y}) differs from the base palette")
                    break
        if changed != set(want):
            fails.append(f"{folder}: repainted columns {sorted(changed)} != roof columns {sorted(want)}")
        if encode_png(*snowy_rows(folder)) != open(dst, "rb").read():
            fails.append(f"{folder}: file is not what the generator writes now (not deterministic / stale)")

        def sample(rows, u):  # UV u -> palette pixel in the middle row (rows are identical)
            x = min(w - 1, max(0, int(u * w)))
            return bytes(rows[h // 2][3 * x:3 * x + 3])
        snow_rgbs = set(want.values())
        for f in buildings(folder):
            bid = os.path.basename(f)[:-4]
            roof = cover = wall = 0.0
            mapped = bad = 0
            for mat, ar, ny, cy, us in obj_faces(f):
                if None in us:
                    continue
                is_snow = all(sample(snow, u) in snow_rgbs for u in us) and all(sample(base, u) != sample(snow, u) for u in us)
                if mat in cols:  # a roof-colour face must land in a repainted cell
                    mapped += 1
                    bad += 0 if is_snow else 1
                elif any(sample(snow, u) != sample(base, u) for u in us):
                    bad += 1  # a non-roof face would change colour
                if ny > 0.25 and cy > 2.2:
                    roof += ar
                    cover += ar if is_snow else 0
                elif abs(ny) <= 0.25 and is_snow:
                    wall += ar
            ok = roof > 0 and cover / roof >= COVER_MIN and wall <= WALL_MAX
            if ok:
                eligible.append(bid)
            if bad:
                fails.append(f"{bid}: {bad} faces sample the wrong cell in the snowy palette")
            if bid in ELIGIBLE and mapped == 0:
                fails.append(f"{bid}: eligible but has no roof-colour face")
    eligible.sort()
    if eligible != ELIGIBLE:
        fails.append(f"eligibility recomputed from the PNGs differs: +{sorted(set(eligible) - set(ELIGIBLE))} "
                     f"-{sorted(set(ELIGIBLE) - set(eligible))}")
    world_note = "World.luau: no SNOW ids table (skipped)"
    if os.path.exists(world_path):
        text = open(world_path, encoding="utf-8").read()
        m = re.search(r"\bids = \{(.*?)\n\t\},", text, re.S)
        if m:
            ids = sorted(re.findall(r"([a-z_]+) = true", m.group(1)))
            if ids != sorted(ELIGIBLE + CLASSIC):
                fails.append(f"World SNOW ids differ: +{sorted(set(ids) - set(ELIGIBLE + CLASSIC))} "
                             f"-{sorted(set(ELIGIBLE + CLASSIC) - set(ids))}")
            world_note = f"World.luau SNOW ids: {len(ids)} = {len(ELIGIBLE)} palette + {len(CLASSIC)} classic"
    for line in fails:
        print("FAIL", line)
    per = {f: sum(1 for b in eligible if any(b == os.path.basename(p)[:-4] for p in buildings(f))) for f in SETS}
    print(f"palettes {len(SETS)}; eligible {len(eligible)} {per}; {world_note}")
    print("CHECK OK" if not fails else f"CHECK FAILED ({len(fails)})")
    return not fails


def report():
    for folder, (_, cols) in SETS.items():
        for f in buildings(folder):
            roof = cover = wall = 0.0
            for mat, ar, ny, cy, _ in obj_faces(f):
                if ny > 0.25 and cy > 2.2:
                    roof += ar
                    cover += ar if mat in cols else 0
                elif abs(ny) <= 0.25 and mat in cols:
                    wall += ar
            bid = os.path.basename(f)[:-4]
            ok = roof > 0 and cover / roof >= COVER_MIN and wall <= WALL_MAX
            print(f"{'ELIG' if ok else '    '} {bid:26s} cover {100 * cover / roof if roof else 0:3.0f}%  wall {wall:5.1f}")


if __name__ == "__main__":
    if "--report" in sys.argv:
        report()
    elif "--check" in sys.argv:
        wp = sys.argv[sys.argv.index("--world") + 1] if "--world" in sys.argv else os.path.join(LANE_ROOT, "src", "client", "World.luau")
        sys.exit(0 if check(wp) else 1)
    else:
        write_all()
