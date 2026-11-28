"""Static QA checks for the neighbourhood blockout (N3). Runs now (files only) and again after integration.

Usage:  python tools/qa_neighborhood.py            (text report; exit 1 when any FAIL)
        python tools/qa_neighborhood.py --out FILE (also write the report to FILE)

Sections (docs/QA_NEIGHBORHOOD.md section 6):
  A  orientation / position / sentinel assumptions in src/server, src/client, src/shared, src/tests, studio Luau
     (comments stripped; data files and this QA's own recipe skipped). Each hit: file:line, rule, what breaks.
  B  contract layout (docs/NEIGHBORHOOD.md, coordinates copied below): no overlaps between the six plot zones
     (floor + porch, and the Border part), the street bands, crossings, the shop and the Mayor plot; gaps; paths touch
     the sidewalks; Build view camera positions per plot (plot-relative vs the current world-axis code).
  C  docs/STREET_NOTES.md (N1), if present: its rectangle table checked against the contract (skipped when absent).
Only reads files. Never edits anything. Severity: FAIL (contract broken) / FINDING (code assumption that breaks on a
rotated or moved plot, or with Local Server ids) / WARN / INFO / OK.
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCAN_DIRS = ["src/server", "src/client", "src/shared", "src/tests", "studio"]
SKIP = {
    "studio/ArtManifest.luau", "studio/EggManifest.luau", "src/client/HatchMotionData.luau",
    "studio/QA_Neighborhood.luau",  # holds the contract coordinates on purpose
}

out_lines = []
counts = {"FAIL": 0, "FINDING": 0, "WARN": 0, "INFO": 0, "OK": 0}


def emit(sev, msg):
    if sev in counts:
        counts[sev] += 1
    out_lines.append(f"{sev:<7} {msg}" if sev else msg)


def rel(p):
    return os.path.relpath(p, REPO).replace("\\", "/")


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def strip_comments(src):
    """Blank out Luau comments (keeps strings and newlines, so line numbers stay right)."""
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "-" and src.startswith("--", i):
            m = re.match(r"--\[(=*)\[", src[i:])
            if m:
                close = "]" + m.group(1) + "]"
                j = src.find(close, i + len(m.group(0)))
                j = n if j < 0 else j + len(close)
            else:
                j = src.find("\n", i)
                j = n if j < 0 else j
            out.append(re.sub(r"[^\n]", " ", src[i:j]))
            i = j
            continue
        if c in "\"'`":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            out.append(src[i:j + 1])
            i = j + 1
            continue
        m = re.match(r"\[(=*)\[", src[i:i + 8]) if c == "[" else None
        if m:
            close = "]" + m.group(1) + "]"
            j = src.find(close, i + len(m.group(0)))
            j = n if j < 0 else j + len(close)
            out.append(src[i:j])
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out)


def luau_files():
    files = []
    for d in SCAN_DIRS:
        root = os.path.join(REPO, d)
        for dp, _dn, fns in os.walk(root):
            for fn in sorted(fns):
                if fn.endswith(".luau") or fn.endswith(".lua"):
                    p = os.path.join(dp, fn)
                    if rel(p) not in SKIP:
                        files.append(p)
    return sorted(files)


NUM = r"-?\d+(?:\.\d+)?"


def literal(s):
    s = s.strip()
    return re.fullmatch(NUM, s) is not None


def xz_nonzero(args):
    parts = [a.strip() for a in args.split(",")]
    if len(parts) != 3:
        return None
    x, z = parts[0], parts[2]
    nz = lambda a: not (literal(a) and float(a) == 0)  # noqa: E731
    return nz(x) or nz(z)


# --- section A ----------------------------------------------------------------------------------------------------
def section_a():
    emit("", "== A  orientation / position / sentinel assumptions in Luau " + "=" * 50)
    emit("", "   (FINDING = breaks or misbehaves on a rotated or moved plot, or with Local Server ids -1, -2, ...)")
    floor_uses = {}
    for p in luau_files():
        r = rel(p)
        src = strip_comments(read(p))
        lines = src.split("\n")
        raw_lines = read(p).split("\n")

        def hit(sev, ln, rule, reason):
            code = raw_lines[ln - 1].strip() if ln - 1 < len(raw_lines) else ""
            if len(code) > 150:
                code = code[:147] + "..."
            emit(sev, f"{r}:{ln} [{rule}] {reason}\n          :: {code}")

        # camera offsets count as plot-relative only when this file maps them through the plot CFrame
        # (origin:PointToWorldSpace(offset) / origin * CFrame.new(offset)); otherwise A3 reports them as world axes
        offset_plot_relative = re.search(r"PointToWorldSpace\(\s*offset\s*\)|\*\s*CFrame\.new\(\s*offset\s*\)", src) is not None
        for idx, line in enumerate(lines):
            ln = idx + 1
            if re.search(r"(?i)floor\.CFrame|plotOrigin\(|cellCFrame\(", line):
                floor_uses[r] = floor_uses.get(r, 0) + 1
            # A1 world-axis XZ offset added to a world position
            for m in re.finditer(r"([\w\.\]\)]*Position)\s*[+-]\s*Vector3\.new\(([^()]*)\)", line):
                if xz_nonzero(m.group(2)):
                    reason = ("world-axis X/Z offset added to a world position: on a plot turned 180 deg (bottom row) "
                              "or 90 deg (Mayor) it lands on the wrong side; use cf:PointToWorldSpace / cf * CFrame.new")
                    if "lookAt" in line or "target" in line:
                        reason = ("Build view camera target pushed along WORLD +Z: on the bottom row (+Z is the back of "
                                  "the plot) and on the Mayor plot (entrance -X) the aim point moves away from the porch")
                    hit("FINDING", ln, "A1 world-offset", reason)
            for m in re.finditer(r"partPos\([^,]+,\s*Vector3\.new\(([^()]*)\)", line):
                if xz_nonzero(m.group(1)):
                    hit("FINDING", ln, "A1 world-offset",
                        "UI pin offset along WORLD Z (part.Position + offset): the ghost's Free/Taken mark sits on the "
                        "porch side only on top-row plots; on the bottom row it sits behind the ghost (far side from the "
                        "Build view camera), on the Mayor plot beside it")
            # A2 camera from a world offset
            if re.search(r"CFrame\.lookAt\(\s*[\w\.]+\.Position\s*\+\s*\w+", line):
                hit("FINDING", ln, "A2 camera-world-offset",
                    "Build view / Plot view camera = plot centre + offset in WORLD axes: correct only for plots whose "
                    "entrance faces world +Z (top row). Bottom row: camera hangs over the back of the plot, looking "
                    "toward the street (view from behind, porch at the top of the screen). Mayor: side view. "
                    "Fix: origin * CFrame.new(offset) / origin:PointToWorldSpace(offset)")
            # A3 hard-coded world positions (large literals)
            for m in re.finditer(r"(Vector3|CFrame)\.new\(\s*(" + NUM + r")\s*,\s*(" + NUM + r")\s*,\s*(" + NUM + r")\s*\)", line):
                x, z = float(m.group(2)), float(m.group(4))
                if abs(x) >= 16 or abs(z) >= 16:
                    prefix = line[:m.start()]
                    relative = "*" in prefix  # an offset composed onto another CFrame (plot-relative)
                    plot_list = re.search(r"for\s+_,\s*\w+\s+in\s*\{", line) and line.count("Vector3.new(") >= 2
                    if re.search(r"\.Size\s*=\s*$", prefix) or re.search(r"\bSize\s*=\s*$", prefix):
                        pass  # a part size, not a position (allow-list: e.g. World.luau YourPlotBeacon)
                    elif "offset" in line and "portrait" in line:
                        if offset_plot_relative:
                            hit("INFO", ln, "A3 camera-offset",
                                f"camera offset {m.group(0)} is plot-relative: this file applies it with "
                                "PointToWorldSpace(offset) / * CFrame.new(offset) (entrance side on every rotation)")
                        else:
                            hit("FINDING", ln, "A3 world-literal",
                                f"camera offset {m.group(0)} is applied in WORLD axes (see the lookAt line): it must be "
                                "plot-relative so the Build view sits on the entrance side of every plot")
                    elif plot_list:
                        pass  # reported once by A4
                    elif not relative:
                        what, sev = "hard-coded world position", "FINDING"
                        if "SpawnLocation" in "".join(lines[max(0, idx - 4):idx + 1]) or "stock" in line:
                            # allowed only if the parked spot is outside every contract rectangle (plots, Mayor, street, shop)
                            inside = contract_rects_at(x, z)
                            sev = "FINDING" if inside else "INFO"
                            what = (f"stock SpawnLocation parked at world ({x:g}, {z:g}): "
                                    + ("INSIDE " + ", ".join(inside) if inside else
                                       "outside every plot / Mayor / Border / street / crossing / ASSUMED shop rectangle"))
                        elif "MayorPlot" in line:
                            sev = "INFO" if (x, z) == (float(MAYOR[0]), float(MAYOR[1])) else "FINDING"
                            what = (f"Mayor plot centre hard-coded at ({x:g}, {z:g}); contract: x = +{MAYOR[0]}, z = {MAYOR[1]}, "
                                    "entrance facing -X" + (" (matches)" if sev == "INFO" else " (MISMATCH)"))
                        hit(sev, ln, "A3 world-literal", what)
            # A4 four-plot assumptions
            if re.search(r"for\s+_,\s*\w+\s+in\s*\{", line) and line.count("Vector3.new(") >= 2:
                k = line.count("Vector3.new(")
                hit("FINDING", ln, "A4 plot-list",
                    f"{k} hard-coded plot centres, all built with the same (unrotated) Floor CFrame (contract: 6 plots, "
                    "bottom row rotated 180 deg, PlotNumber attribute)")
            m = re.search(r"for\s+\w+\s*=\s*1\s*,\s*4\s+do", line)
            if m and any("Plot" in l for l in lines[max(0, idx - 3):idx + 4]):
                hit("FINDING", ln, "A4 plot-count", "loop 1..4 next to Plot code (contract: Plot1..Plot6)")
            for m in re.finditer(r"\"(Plot[1-9])\"", line):
                hit("INFO", ln, "A4 plot-name", f"literal plot name {m.group(1)}: fine only if PlotNumber/ownership is not assumed")
            # A5 Mayor sentinel -1
            if re.search(r"\bMAYOR_(USER_)?ID\b", line):
                reason = "Mayor sentinel -1 = the UserId of Local Server Player1"
                if "FireAllClients" in line:
                    reason += ": a Mayor reaction is broadcast with target -1, so Player1's client takes it as a reaction to itself (owner toast)"
                elif "GetPlayerByUserId" in line or "~=" in line:
                    reason += ": a reaction aimed at Player1 (-1) is treated as aimed at the Mayor (no guestbook, no toast)"
                elif "mayorPlot" in line:
                    reason += ": Visit {target = -1} (Player1's id) goes to the Mayor plot instead of Player1's plot"
                elif "ownerId ==" in line or "v.ownerId" in line:
                    reason += ": standing on Player1's plot shows \"Mayor's street\" and waves there count as Mayor waves"
                elif "if target ==" in line or "== MAYOR" in line:
                    reason += ": -1 always passes as a target (Player1 is indistinguishable from the Mayor)"
                elif "local MAYOR" in line:
                    reason += " (definition)"
                hit("FINDING", ln, "A5 mayor-sentinel", reason)
            elif re.search(r"OwnerUserId\"\s*,\s*-1\)", line) or re.search(r"buildPlot\([^)]*,\s*-1\)", line):
                hit("FINDING", ln, "A5 mayor-sentinel",
                    "MayorPlot.OwnerUserId = -1 (= Local Server Player1). Contract: IsMayor = true + a non-user owner marker")
            elif re.search(r"target(UserId)?\s*=\s*-1\b", line) or re.search(r"==\s*-1\b", line) and "target" in line:
                # allow-list: RulesSpec negative tests that assert -1 is a PLAYER id (refused when no such player is in the
                # server, accepted as that player with a Local Server visitTargets table), never the Mayor
                negative = r.startswith("src/tests/") and (
                    "is not the Mayor" in line or "exLocal" in line or "Local Server Player1 (-1)" in line)
                if negative:
                    hit("INFO", ln, "A5 mayor-sentinel", "test asserts -1 is a player id, not the Mayor (new marker); allowed")
                else:
                    hit("FINDING", ln, "A5 mayor-sentinel", "test/code uses -1 as the Mayor target; update with the new marker")
            # A6 negative-id filters
            m = re.search(r"\b(\w*[iI]d)\s*>\s*0\b", line)
            if m and "Owner" in "".join(lines[max(0, idx - 2):idx + 1]):
                hit("FINDING", ln, "A6 negative-id",
                    f"`{m.group(0)}` drops owners with negative ids: Local Server players are -1, -2, ..., so in "
                    "Test > Local Server the Visit list never shows the other player (two-client test cannot pass)")
            # A7 GetPlayerByUserId(owner)
            if re.search(r"GetPlayerByUserId\(\s*owner", line):
                why = "owner id -> Player: the Mayor's -1 resolves to Local Server Player1 (Mayor plot treated as Player1's)"
                ctx = "".join(lines[max(0, idx - 6):idx + 1])
                if re.search(r"type\(\s*owner\w*\s*\)\s*[~=]=\s*\"number\"", ctx) and not re.search(r"\bMAYOR_(USER_)?ID\b|==\s*-1\b", ctx):
                    hit("INFO", ln, "A7 owner-lookup",
                        "owner id -> Player behind a type(owner) == \"number\" guard: the Mayor marker is a string, so it "
                        "never resolves to a player; negative numbers are Local Server players (intended)")
                    continue_a7 = False
                else:
                    continue_a7 = True
            if re.search(r"GetPlayerByUserId\(\s*owner", line) and continue_a7:
                if "observeHatch" in "".join(lines[max(0, idx - 8):idx]):
                    why += "; low impact here (Mayor cradles hold no eggs)"
                elif "ownerName" in "".join(lines[max(0, idx - 6):idx + 1]):
                    why += "; guarded today by the MAYOR_ID test just above, so it moves with the sentinel"
                hit("FINDING", ln, "A7 owner-lookup", why)
            # A8 simulated ids that collide with Local Server
            if re.search(r"\(\s*-2\s*,\s*\"", line):
                hit("FINDING", ln, "A8 fake-id",
                    "SIMULATED sender id -2 = Local Server Player2: in a 2-player Local Server the fake reaction looks like Player2's")
            # A9 sort by Name
            if re.search(r"a\.Name\s*<\s*b\.Name", line) and any("Plot" in l for l in lines[max(0, idx - 8):idx + 3]):
                hit("INFO", ln, "A9 name-sort",
                    "plots ordered by Name (string): fine for Plot1..Plot9; PlotNumber is the contract's number")
            # A10 visit button truncation
            m = re.search(r"#name\s*>\s*(\d+)", line)
            if m:
                hit("FINDING", ln, "A10 visit-label",
                    f"Visit button cuts names longer than {m.group(1)} BYTES: \"Plot n · DisplayName\" (the '·' is 2 "
                    f"bytes) loses the name after {int(m.group(1)) - 10} characters. Widen or size the label to fit")
            # A11 porch zone in plot-local space
            m = re.search(r"lp\.Z\s*<=\s*h\s*\+\s*(\d+)", line)
            if m:
                reach = 32 + int(m.group(1))
                hit("INFO", ln, "A11 porch-zone",
                    f"plotAtCharacter counts plot-local z up to {reach} as 'on the plot' (porch ends at 46, front path at "
                    f"50): plot-local, so rotation-safe, but it reaches {reach - 50} studs onto the sidewalk, so walking "
                    "the sidewalk past a plot shows the Visiting bar for it")
    emit("", "")
    emit("", "   plot-local maths present (Floor.CFrame / plotOrigin uses per file, rotation-safe):")
    for r, k in sorted(floor_uses.items()):
        emit("OK", f"{r}: {k}")


# --- section B: contract layout -------------------------------------------------------------------------------
class Rect:
    def __init__(self, name, x0, x1, z0, z1, group):
        self.name, self.x0, self.x1, self.z0, self.z1, self.group = name, min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1), group

    def overlaps(self, o):  # touching edges are fine
        return self.x0 < o.x1 and o.x0 < self.x1 and self.z0 < o.z1 and o.z0 < self.z1

    def __repr__(self):
        return f"{self.name} x {self.x0:g}..{self.x1:g} z {self.z0:g}..{self.z1:g}"


HALF, PORCH, PATH, BORDER_X, BORDER_BACK, BORDER_FRONT = 32, 14, 4, 34, 34, 48
PLOTS = {1: (-84, -73, 1), 2: (0, -73, 1), 3: (84, -73, 1), 4: (-84, 73, -1), 5: (0, 73, -1), 6: (84, 73, -1)}
MAYOR = (215, 0)  # entrance faces -X
STREET_X = (-150, 150)
BANDS = [("north sidewalk", -23, -15), ("upper lane", -15, -3), ("median", -3, 3), ("lower lane", 3, 15), ("south sidewalk", 15, 23)]
CROSSINGS = [-42, 42, -138]
CROSS_W = 8
SHOP = (-168, 0)
SHOP_ASSUMED = (24, 32)  # ASSUMED footprint (x, z); the contract gives only the centre
BUILD_VIEW = {"landscape": (0, 46, 40), "portrait": (0, 84, 66)}
ARRIVAL_LOCAL = (-4.5, 45)  # Spawn local (-9, 40) (BuildWorld: SIZE / 2 + 8) * CFrame.new(4.5, 3, 5) (PlotService.moveToPlot)


def placement_camera_plot_relative():
    """True when src/client/Placement.luau maps the Build view offset through the plot CFrame (N2's fix)."""
    p = os.path.join(REPO, "src/client/Placement.luau")
    if not os.path.exists(p):
        return False
    src = strip_comments(read(p))
    return re.search(r"CFrame\.lookAt\(\s*\w+:PointToWorldSpace\(\s*offset\s*\)", src) is not None


def contract_rects_at(x, z):
    """Names of the contract rectangles (plot zones, Border parts, Mayor, street bands, crossings, ASSUMED shop) holding (x, z)."""
    rects = []
    for n in PLOTS:
        rects += [r for r in plot_rects(n) if "front path" not in r.name]
    rects += list(mayor_rects())
    rects += [Rect(nm, STREET_X[0], STREET_X[1], a, b, "street") for nm, a, b in BANDS]
    rects += [Rect(f"crosswalk x={c}", c - CROSS_W / 2, c + CROSS_W / 2, -15, 15, "crossing") for c in CROSSINGS]
    sw, sd = SHOP_ASSUMED
    rects.append(Rect("Shop (ASSUMED)", SHOP[0] - sw / 2, SHOP[0] + sw / 2, SHOP[1] - sd / 2, SHOP[1] + sd / 2, "shop"))
    return sorted({r.name for r in rects if r.x0 <= x <= r.x1 and r.z0 <= z <= r.z1})


def local_to_world_zfacing(cx, cz, face, lx, lz):
    # top row (face +1): local axes = world axes; bottom row (face -1): 180 deg turn
    return cx + face * lx, cz + face * lz


def plot_rects(n):
    cx, cz, f = PLOTS[n]
    fl = Rect(f"Plot{n} floor", cx - HALF, cx + HALF, cz - HALF, cz + HALF, "plot")
    z_a, z_b = cz + f * HALF, cz + f * (HALF + PORCH)
    porch = Rect(f"Plot{n} porch", cx - HALF, cx + HALF, z_a, z_b, "plot")
    zone = Rect(f"Plot{n} floor+porch", cx - HALF, cx + HALF, cz - f * HALF, z_b, "plot")
    path = Rect(f"Plot{n} front path zone", cx - HALF, cx + HALF, z_b, cz + f * (HALF + PORCH + PATH), "path")
    border = Rect(f"Plot{n} Border part", cx - BORDER_X, cx + BORDER_X, cz - f * BORDER_BACK, cz + f * BORDER_FRONT, "plot")
    return fl, porch, zone, path, border


def mayor_rects():
    cx, cz = MAYOR
    # entrance faces -X: local +Z -> world -X, local +X -> world +Z (or -Z; symmetric for rectangles)
    fl = Rect("Mayor floor", cx - HALF, cx + HALF, cz - HALF, cz + HALF, "mayor")
    porch = Rect("Mayor porch", cx - HALF - PORCH, cx - HALF, cz - HALF, cz + HALF, "mayor")
    zone = Rect("Mayor floor+porch", cx - HALF - PORCH, cx + HALF, cz - HALF, cz + HALF, "mayor")
    path = Rect("Mayor front path zone", cx - HALF - PORCH - PATH, cx - HALF - PORCH, cz - HALF, cz + HALF, "path")
    border = Rect("Mayor Border part", cx - BORDER_FRONT, cx + BORDER_BACK, cz - BORDER_X, cz + BORDER_X, "mayor")
    return fl, porch, zone, path, border


def section_b():
    emit("", "")
    emit("", "== B  contract layout (docs/NEIGHBORHOOD.md) " + "=" * 64)
    bands = [Rect(n, STREET_X[0], STREET_X[1], a, b, "street") for n, a, b in BANDS]
    # B1 bands tile with no gap / overlap
    ok = all(bands[i].z1 == bands[i + 1].z0 for i in range(len(bands) - 1))
    emit("OK" if ok else "FAIL", "B1 street bands tile z -23..+23 with no gap or overlap: " + ", ".join(f"{b.name} {b.z0:g}..{b.z1:g}" for b in bands))
    plots = {n: plot_rects(n) for n in PLOTS}
    mayor = mayor_rects()
    cross = [Rect(f"crosswalk x={c}", c - CROSS_W / 2, c + CROSS_W / 2, -15, 15, "crossing") for c in CROSSINGS]
    sw, sd = SHOP_ASSUMED
    shop = Rect("Shop (ASSUMED 24 x 32 footprint)", SHOP[0] - sw / 2, SHOP[0] + sw / 2, SHOP[1] - sd / 2, SHOP[1] + sd / 2, "shop")
    for n in PLOTS:
        fl, porch, zone, path, border = plots[n]
        emit("INFO", f"Plot{n}: {fl}; {porch}; {path}; {border}")
    emit("INFO", f"Mayor: {mayor[0]}; {mayor[1]}; {mayor[3]}; {mayor[4]}")
    emit("INFO", f"{shop}")
    # B2 pairwise overlaps
    zones = [plots[n][2] for n in PLOTS] + [mayor[2]]
    borders = [plots[n][4] for n in PLOTS] + [mayor[4]]
    others = bands + cross + [shop]
    bad = []
    for group in (zones, borders):
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                if group[i].overlaps(group[j]):
                    bad.append(f"{group[i].name} x {group[j].name}")
            for o in others:
                if group[i].overlaps(o):
                    bad.append(f"{group[i].name} x {o.name}")
    for c in cross:
        if c.overlaps(shop):
            bad.append(f"{c.name} x {shop.name}")
    for b in bands:
        if b.overlaps(shop):
            bad.append(f"{b.name} x {shop.name}")
    emit("FAIL" if bad else "OK", "B2 no overlaps between plot zones (floor+porch), Border parts, street bands, crossings, shop, Mayor"
         + (": " + "; ".join(bad) if bad else f" ({len(zones)} zones, {len(borders)} borders, {len(others)} street/shop rects)"))
    # B3 paths touch the sidewalk
    for n in PLOTS:
        cx, cz, f = PLOTS[n]
        end = cz + f * (HALF + PORCH + PATH)
        edge = -23 if f == 1 else 23
        emit("OK" if end == edge else "FAIL", f"B3 Plot{n} porch + 4-stud front path ends at z {end:g} = sidewalk edge {edge}")
    mp = mayor[3]
    gap = mp.x0 - STREET_X[1]
    emit("WARN" if gap > 0 else "OK", f"B3 Mayor front path starts at x {mp.x0:g}; the street ends at x {STREET_X[1]}: "
         f"{gap:g} studs with no walkway in the contract (reachability() decides; STREET_NOTES should name the link)")
    # B4 neighbour gaps
    for row in ((1, 2, 3), (4, 5, 6)):
        for a, b in zip(row, row[1:]):
            g = plots[b][0].x0 - plots[a][0].x1
            gb = plots[b][4].x0 - plots[a][4].x1
            emit("OK" if g >= 20 else "FAIL", f"B4 gap Plot{a}-Plot{b}: floors {g:g} studs (contract >= 20); Border parts {gb:g}")
    # B5 crossings between plot columns, inside the street
    for c in cross:
        cxm = (c.x0 + c.x1) / 2
        inside = c.x0 >= STREET_X[0] and c.x1 <= STREET_X[1]
        between = None
        for row in ((1, 2, 3),):
            cols = [plots[n][0] for n in row]
            for a, b in zip(cols, cols[1:]):
                if c.x0 >= a.x1 and c.x1 <= b.x0:
                    between = f"between {a.name} and {b.name}"
            if c.x1 <= cols[0].x0:
                between = f"west of {cols[0].name} (in front of the shop)"
        emit("OK" if inside and between else "FAIL", f"B5 crosswalk x={cxm:g} inside the street: {inside}; {between or 'overlaps a plot column'}")
    # B6 shop storefront side
    emit("OK" if shop.x1 <= STREET_X[0] else "WARN", f"B6 shop (ASSUMED footprint) ends at x {shop.x1:g}, west of the street end {STREET_X[0]}; "
         f"storefront faces +X toward the crosswalk at x {CROSSINGS[2]}")
    # B7 Build view camera positions
    emit("", "")
    rel_cam = placement_camera_plot_relative()
    emit("", "   Build view camera (Placement.buildView offsets; plot centre top = floor top): code applies the offset "
         + ("PLOT-RELATIVE (origin:PointToWorldSpace(offset))" if rel_cam else "in WORLD axes (Position + offset)"))
    for n in list(PLOTS) + ["Mayor"]:
        if n == "Mayor":
            cx, cz, f = MAYOR[0], MAYOR[1], None
        else:
            cx, cz, f = PLOTS[n]
        for mode, (ox, oy, oz) in BUILD_VIEW.items():
            if rel_cam:
                # plot-relative: local (ox, oy, oz) -> world via the plot's rotation; local +Z = entrance side by construction
                if f is None:
                    wx, wz = cx - oz, cz  # Mayor: local +Z -> world -X
                else:
                    wx, wz = local_to_world_zfacing(cx, cz, f, ox, oz)
                street_side = (wz - cz) * (-cz) > 0 if f is not None else wx < cx  # toward the street (z = 0) / street end
                emit("OK" if street_side else "FAIL",
                     f"B7 {'Plot' + str(n) if n != 'Mayor' else 'Mayor'} {mode}: plot-relative camera at world "
                     f"({wx:g}, {oy + 1:g}, {wz:g}) = {'ENTRANCE (street) side' if street_side else 'NOT the street side'}")
                continue
            # current code: world offset; plot-local z of the camera = how far toward the entrance it sits
            if f is None:  # Mayor: local +Z = world -X, so a world +Z offset is sideways in plot-local terms
                cur_side = "SIDE (world +Z is plot-local +X)"
                want = (cx - oz, cz)
            else:
                cur_local_z = f * oz
                cur_side = "ENTRANCE side" if cur_local_z > 0 else "BACK side (behind the plot, looking toward the street)"
                want = local_to_world_zfacing(cx, cz, f, 0, oz)
            sev = "OK" if cur_side.startswith("ENTRANCE") else "FAIL"
            emit(sev, f"B7 {'Plot' + str(n) if n != 'Mayor' else 'Mayor'} {mode}: current code puts the camera at world "
                 f"({cx + ox:g}, {oy + 1:g}, {cz + oz:g}) = {cur_side}; plot-relative fix: ({want[0]:g}, {oy + 1:g}, {want[1]:g})")
    # B8 arrival points
    emit("", "")
    for n in PLOTS:
        cx, cz, f = PLOTS[n]
        wx, wz = local_to_world_zfacing(cx, cz, f, *ARRIVAL_LOCAL)
        emit("INFO", f"B8 Plot{n} Visit/spawn arrival (Spawn * (4.5, 3, 5)) at world x {wx:g}, z {wz:g} (plot-local z {ARRIVAL_LOCAL[1]:g}: on the porch 32..46)")
    return bands, plots, mayor, cross, shop


# --- section C: STREET_NOTES ----------------------------------------------------------------------------------
RANGE = re.compile(r"(" + NUM + r")\s*(?:\.\.|\bto\b|\u2013|\u2014)\s*(" + NUM + r")")


def parse_tables(text):
    rows, header = [], None
    for line in text.split("\n"):
        s = line.strip()
        if not s.startswith("|"):
            header = None
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if header is None:
            header = [c.lower() for c in cells]
            continue
        rows.append((header, cells))
    return rows


def section_c(bands, plots, mayor, cross, shop):
    emit("", "")
    emit("", "== C  docs/STREET_NOTES.md (N1) vs the contract " + "=" * 61)
    path = os.path.join(REPO, "docs", "STREET_NOTES.md")
    if not os.path.exists(path):
        emit("INFO", "C0 docs/STREET_NOTES.md not present yet: SKIPPED (re-run after N1 writes it)")
        return
    text = read(path)
    rects = []
    prev_x, prev_z = [], []
    for header, cells in parse_tables(text):
        def col(*keys):
            for i, h in enumerate(header):
                if any(h == k or h.startswith(k) for k in keys) and i < len(cells):
                    return cells[i]
            return None
        name = cells[0]
        xs, zs = col("x"), col("z")
        if xs is None or zs is None:
            continue
        xr = [(float(a), float(b)) for a, b in RANGE.findall(xs)]
        zr = [(float(a), float(b)) for a, b in RANGE.findall(zs)]
        if not xr and "same" in xs.lower():
            xr = prev_x
        if not zr and ("above" in zs.lower() or "same" in zs.lower()):
            zr = prev_z
        if not xr or not zr:
            continue
        prev_x, prev_z = xr, zr
        k = 0
        for xa, xb in xr:
            for za, zb in zr:
                k += 1
                suffix = f" #{k}" if len(xr) * len(zr) > 1 else ""
                rects.append(Rect(name + suffix, xa, xb, za, zb, "notes"))
    if not rects:
        emit("WARN", "C0 STREET_NOTES.md has no table with x/z ranges this tool can read (columns 'x ...' and 'z ...' as 'a .. b')")
        return
    emit("INFO", f"C0 {len(rects)} rectangles read from STREET_NOTES.md (multi-range cells expanded)")
    # C1 nothing inside a plot / Mayor floor or porch (touching edges allowed)
    zones = [plots[n][0] for n in plots] + [plots[n][1] for n in plots] + [mayor[0], mayor[1]]
    bad = [f"{r} x {z.name}" for r in rects for z in zones if r.overlaps(z)]
    emit("FAIL" if bad else "OK", "C1 no STREET_NOTES surface inside a plot or Mayor floor/porch" + (": " + "; ".join(bad) if bad else f" ({len(rects)} rects)"))
    # C2 band containment
    for r in rects:
        n = r.name.lower().replace(" ", "")
        want = None
        if "sidewalk_north" in n or "kerb_north" in n:
            want = ("north sidewalk", -23, -15)
        elif "sidewalk_south" in n or "kerb_south" in n:
            want = ("south sidewalk", 15, 23)
        elif n.startswith("median"):
            want = ("median", -3, 3)
        elif n.startswith("road"):
            want = ("road (lanes + median)", -15, 15)
        if want:
            ok = r.z0 >= want[1] - 0.01 and r.z1 <= want[2] + 0.01 and r.x0 >= STREET_X[0] - 0.01 and r.x1 <= STREET_X[1] + 0.01
            emit("OK" if ok else "FAIL", f"C2 {r} inside contract {want[0]} z {want[1]}..{want[2]}, x -150..150")
    # C3 crossings
    for r in rects:
        if "crossing" in r.name.lower():
            cxm = (r.x0 + r.x1) / 2
            near = min(CROSSINGS, key=lambda c: abs(c - cxm))
            ok = abs(near - cxm) < 0.5 and abs((r.x1 - r.x0) - CROSS_W) < 0.5
            emit("OK" if ok else "FAIL", f"C3 {r.name}: centre x {cxm:g}, width {r.x1 - r.x0:g} vs contract crosswalk x {near}, width {CROSS_W}")
    # C4 front paths: centred on the plot, from the porch end onto the sidewalk
    for n in PLOTS:
        cx, cz, f = PLOTS[n]
        fp = [r for r in rects if r.name.lower().replace(" ", "").endswith(f"frontpath_plot{n}")]
        if not fp:
            emit("FAIL", f"C4 no FrontPath_Plot{n} in STREET_NOTES")
            continue
        r = fp[0]
        porch_end = cz + f * (HALF + PORCH)
        # top row (f = +1): porch end is the path's -z edge, the sidewalk lies toward +z (z >= -23); bottom row mirrored
        touches = abs((r.z0 if f == 1 else r.z1) - porch_end) < 0.01
        reaches = (r.z1 >= -23 - 0.01) if f == 1 else (r.z0 <= 23 + 0.01)
        centred = abs((r.x0 + r.x1) / 2 - cx) < 0.5
        emit("OK" if touches and reaches and centred else "FAIL",
             f"C4 FrontPath_Plot{n} {r}: starts at the porch end z {porch_end} {touches}, reaches the sidewalk {reaches}, centred on x {cx} {centred} (width {r.x1 - r.x0:g})")
    # C5 Mayor link: walkable surfaces cover z = 0 from the street end x 150 to the Mayor porch x 169
    link = sorted([r for r in rects if r.z0 <= 0 <= r.z1 and r.x1 > STREET_X[1] - 0.01], key=lambda r: r.x0)
    reach, gaps = STREET_X[1], []
    for r in link:
        if r.x0 > reach + 0.01:
            gaps.append(f"{reach:g}..{r.x0:g}")
        reach = max(reach, r.x1)
    mayor_porch = mayor[1].x0
    if reach < mayor_porch - 0.01:
        gaps.append(f"{reach:g}..{mayor_porch:g}")
    emit("OK" if not gaps else "FAIL", f"C5 street end x 150 -> Mayor porch x {mayor_porch:g} covered at z 0 by: "
         + ", ".join(r.name for r in link) + (f"; gaps {gaps}" if gaps else ""))
    # C6 shop plaza and shop body
    for r in rects:
        if "plaza" in r.name.lower():
            emit("OK" if abs(r.x1 - STREET_X[0]) < 0.01 else "WARN", f"C6 {r} meets the street end x {STREET_X[0]}")
    m = re.search(r"Body x (" + NUM + r")\s*\.\.\s*(" + NUM + r"), z (" + NUM + r")\s*\.\.\s*(" + NUM + r")", text)
    if m:
        body = Rect("Shop Body (STREET_NOTES)", *(float(g) for g in m.groups()), "shop")
        hit = [b.name for b in bands if body.overlaps(b)] + [z.name for z in zones if body.overlaps(z)]
        cxm, czm = (body.x0 + body.x1) / 2, (body.z0 + body.z1) / 2
        emit("OK" if not hit else "FAIL", f"C6 {body}: centre ({cxm:g}, {czm:g}) vs contract (-168, 0); overlaps: {', '.join(hit) or 'none'}")
    else:
        emit("WARN", "C6 no 'Body x a..b, z c..d' line for the shop in STREET_NOTES (section B keeps the ASSUMED footprint)")


def main():
    args = sys.argv[1:]
    out = None
    if "--out" in args:
        out = args[args.index("--out") + 1]
    emit("", "qa_neighborhood.py  static checks for the neighbourhood blockout (N3). Files only; nothing in Studio.")
    emit("", "")
    section_a()
    bands, plots, mayor, cross, shop = section_b()
    section_c(bands, plots, mayor, cross, shop)
    emit("", "")
    emit("", "SUMMARY " + "  ".join(f"{k}={v}" for k, v in counts.items()))
    text = "\n".join(out_lines) + "\n"
    sys.stdout.write(text)
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
    sys.exit(1 if counts["FAIL"] else 0)


if __name__ == "__main__":
    main()
