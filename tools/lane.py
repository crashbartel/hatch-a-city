"""Parallel feature lanes: full copies of src/studio/tools (plus a place copy) under lanes/<name>/, merged back per file.

Usage (from the project root; standard library + git only):
    python tools/lane.py create <name>    copy src, studio, tools to lanes/<name>/ and lanes/<name>/base/, copy the place
    python tools/lane.py status <name>    per file: unchanged / changed in lane / main / both (clean or CONFLICT) / added / deleted
    python tools/lane.py merge <name>     lane -> main (three-way, per file); writes nothing if any conflict; never touches place/
    python tools/lane.py refresh <name>   main -> lane (same rules), then base := main's current tree
    python tools/lane.py selftest [dir]   builds a fake main + lane in a temp folder and checks every case
Exit code 0 = OK, 1 = a problem (conflict, missing lane, bad name, ...).
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDERS = ("src", "studio", "tools")
PLACE = os.path.join("place", "HatchACity_local.rbxlx")


def files(top):
    """{relpath with '/': bytes} for every file under top/src, top/studio, top/tools (no __pycache__)."""
    out = {}
    for folder in FOLDERS:
        for dirpath, dirs, names in os.walk(os.path.join(top, folder)):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for n in names:
                full = os.path.join(dirpath, n)
                with open(full, "rb") as f:
                    out[os.path.relpath(full, top).replace("\\", "/")] = f.read()
    return out


def merge3(cur, base, other):
    """git merge-file -p into a temp file. Returns (bytes, number of conflict markers)."""
    with tempfile.TemporaryDirectory(prefix="lane_merge_") as d:
        paths = []
        for n, data in (("cur", cur), ("base", base), ("other", other)):
            paths.append(os.path.join(d, n))
            with open(paths[-1], "wb") as f:
                f.write(data)
        out = os.path.join(d, "out")
        with open(out, "wb") as f:
            r = subprocess.run(["git", "merge-file", "-p", "-L", "target", "-L", "base", "-L", "incoming"] + paths,
                               stdout=f)
        if r.returncode < 0 or r.returncode > 127:
            sys.exit(f"git merge-file failed ({r.returncode})")
        with open(out, "rb") as f:
            data = f.read()
    return data, sum(1 for line in data.split(b"\n") if line.startswith(b"<<<<<<<"))


def plan(base, src, dst, s, d):
    """Changes of src (named s) since base, to apply onto dst (named d).
    Returns [(rel, label, action, payload)], action in none / copy / delete / write / conflict."""
    rows = []
    for rel in sorted(set(base) | set(src) | set(dst)):
        b, x, y = base.get(rel), src.get(rel), dst.get(rel)
        if x == y:
            rows.append((rel, "unchanged" if b == x else "same change in both", "none", None))
        elif b == y:  # only src changed
            if x is None:
                rows.append((rel, f"deleted in {s}", "delete", None))
            elif b is None:
                rows.append((rel, f"added in {s}", "copy", x))
            else:
                rows.append((rel, f"changed in {s} only", "copy", x))
        elif b == x:  # only dst changed
            label = f"deleted in {d}" if y is None else f"added in {d}" if b is None else f"changed in {d} only"
            rows.append((rel, label, "none", None))
        elif None in (b, x, y):
            what = "added in both, different" if b is None else "deleted in one, changed in the other"
            rows.append((rel, f"CONFLICT ({what})", "conflict", None))
        else:
            data, n = merge3(y, b, x)
            if n:
                rows.append((rel, f"changed in both: CONFLICT ({n} conflict markers)", "conflict", None))
            else:
                rows.append((rel, "changed in both: clean", "write", data))
    return rows


def lane_dir(root, name):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name in ("main", "base"):
        sys.exit(f"bad lane name {name!r}: lowercase letters, digits, _ ; not 'main' or 'base'")
    if os.path.basename(os.path.dirname(root)) == "lanes":
        sys.exit("run lane.py from the project root's tools folder, not from a lane's copy")
    return os.path.join(root, "lanes", name)


def need_lane(root, name):
    ld = lane_dir(root, name)
    for sub in ("base",) + FOLDERS:
        if not os.path.isdir(os.path.join(ld, sub)):
            print(f"lane {name}: missing {os.path.join(ld, sub)}")
            return None
    return ld


def show(rows, verbose_unchanged=False):
    counts = {}
    for rel, label, _, _ in rows:
        key = label.split(" (")[0] if label.startswith("CONFLICT") else label.split(":")[0] if "both:" in label else label
        counts[key] = counts.get(key, 0) + 1
        if label != "unchanged" or verbose_unchanged:
            print(f"  {label:<44} {rel}")
    print("  totals: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    return [r[0] for r in rows if r[2] == "conflict"]


def write_file(top, rel, data):
    p = os.path.join(top, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)


def backup(store, top, rels, tag):
    """Copy top/<rel> (when it exists) into store/<tag>/<rel>; returns the list of rels that did not exist."""
    new = []
    for rel in rels:
        p = os.path.join(top, rel)
        if os.path.exists(p):
            os.makedirs(os.path.dirname(os.path.join(store, tag, rel)), exist_ok=True)
            shutil.copy2(p, os.path.join(store, tag, rel))
        else:
            new.append(rel)
    return new


def apply(rows, top):
    written = []
    for rel, _, action, data in rows:
        if action in ("copy", "write"):
            write_file(top, rel, data)
            written.append(f"wrote   {rel}")
        elif action == "delete":
            os.remove(os.path.join(top, rel))
            written.append(f"deleted {rel}")
    return written


def stamp_dir(ld, prefix):
    p = os.path.join(ld, prefix + time.strftime("%Y%m%d_%H%M%S"))
    n = 1
    while os.path.exists(p if n == 1 else f"{p}_{n}"):
        n += 1
    return p if n == 1 else f"{p}_{n}"


def log(ld, line):
    with open(os.path.join(ld, "LANE.md"), "a", encoding="utf-8") as f:
        f.write(f"- {time.strftime('%Y-%m-%d %H:%M:%S')} {line}\n")


def cmd_create(root, name):
    ld = lane_dir(root, name)
    if os.path.exists(ld):
        print(f"lane {name}: {ld} already exists; refusing")
        return 1
    place = os.path.join(root, PLACE)
    if not os.path.isfile(place):
        print(f"main place missing: {place}")
        return 1
    ignore = shutil.ignore_patterns("__pycache__")
    for dest in (ld, os.path.join(ld, "base")):
        for folder in FOLDERS:
            shutil.copytree(os.path.join(root, folder), os.path.join(dest, folder), ignore=ignore)
    os.makedirs(os.path.join(ld, "place"))
    lane_place = os.path.join(ld, "place", f"HatchACity_{name}.rbxlx")
    shutil.copy2(place, lane_place)
    with open(place, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    counts = {}
    for rel in files(ld):
        counts[rel.split("/")[0]] = counts.get(rel.split("/")[0], 0) + 1
    with open(os.path.join(ld, "LANE.md"), "w", encoding="utf-8") as f:
        f.write(f"# Lane {name}\n\n- created {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"- main place {PLACE.replace(os.sep, '/')} sha256 {sha}\n"
                f"- files: " + ", ".join(f"{k} {counts.get(k, 0)}" for k in FOLDERS) + "\n"
                f"- lane place: place/HatchACity_{name}.rbxlx (disposable; never saved unless a brief says so)\n\n## Log\n")
    with open(os.path.join(ld, "PLACE_STEPS.md"), "w", encoding="utf-8") as f:
        f.write(f"# Lane {name}: place changes the lead must repeat on main (idempotent studio\\ recipes, in order)\n")
    print(f"created lane {name}: {ld}")
    print("  files: " + ", ".join(f"{k} {counts.get(k, 0)}" for k in FOLDERS) + " (same again in base/)")
    print(f"  place: {lane_place}")
    print(f"  main place sha256 {sha}")
    return 0


def cmd_status(root, name):
    ld = need_lane(root, name)
    if not ld:
        return 1
    print(f"lane {name} vs main (base = lanes/{name}/base)")
    conflicts = show(plan(files(os.path.join(ld, "base")), files(ld), files(root), "lane", "main"))
    if conflicts:
        print(f"  {len(conflicts)} CONFLICT(s): a merge would write nothing")
        return 1
    return 0


def cmd_merge(root, name):
    ld = need_lane(root, name)
    if not ld:
        return 1
    base, lane = files(os.path.join(ld, "base")), files(ld)
    rows = plan(base, lane, files(root), "lane", "main")
    print(f"merge lane {name} -> main")
    conflicts = show(rows)
    if conflicts:
        print(f"NOTHING WRITTEN: {len(conflicts)} conflicted file(s):")
        for rel in conflicts:
            print(f"  {rel}")
        return 1
    todo = [r for r in rows if r[2] != "none"]
    if not todo:
        print("nothing to merge")
        return 0
    store = stamp_dir(ld, "premerge_")
    new = backup(store, root, [r[0] for r in todo], "main")
    # base moves to the lane's version of every file main now holds from the lane (lane-side ancestor)
    synced = [r[0] for r in rows if r[2] != "none" or r[1] == "same change in both"]
    backup(store, os.path.join(ld, "base"), synced, "base")
    os.makedirs(store, exist_ok=True)  # M15 PB: a merge that only ADDS files backs nothing up, so the folder did not exist
    with open(os.path.join(store, "MANIFEST.txt"), "w", encoding="utf-8") as f:
        f.write("Undo: copy main/* back over the project root, delete the 'new' files, copy base/* back over the lane's base.\n")
        f.writelines(f"new {rel}\n" for rel in new)
    written = apply(rows, root)
    for rel in synced:
        p = os.path.join(ld, "base", rel)
        if rel in lane:
            write_file(os.path.join(ld, "base"), rel, lane[rel])
        elif os.path.exists(p):
            os.remove(p)
    log(ld, f"merged into main: {len(written)} file(s), backup {os.path.basename(store)}")
    print(f"written to main ({len(written)}), backup of replaced files in {store}:")
    for line in written:
        print(f"  {line}")
    print(f"place\\ was not touched. NOW repeat lanes\\{name}\\PLACE_STEPS.md on main, then sync main.")
    return 0


def cmd_refresh(root, name):
    ld = need_lane(root, name)
    if not ld:
        return 1
    main = files(root)
    rows = plan(files(os.path.join(ld, "base")), main, files(ld), "main", "lane")
    print(f"refresh lane {name} <- main")
    conflicts = show(rows)
    if conflicts:
        print(f"NOTHING WRITTEN: {len(conflicts)} conflicted file(s):")
        for rel in conflicts:
            print(f"  {rel}")
        return 1
    store = stamp_dir(ld, "prerefresh_")
    todo = [r[0] for r in rows if r[2] != "none"]
    new = backup(store, ld, todo, "lane")
    shutil.copytree(os.path.join(ld, "base"), os.path.join(store, "base"))
    with open(os.path.join(store, "MANIFEST.txt"), "w", encoding="utf-8") as f:
        f.write("Undo: copy lane/* back over the lane, delete the 'new' files, replace the lane's base/ with base/.\n")
        f.writelines(f"new {rel}\n" for rel in new)
    written = apply(rows, ld)
    for folder in FOLDERS:
        shutil.rmtree(os.path.join(ld, "base", folder))
        shutil.copytree(os.path.join(root, folder), os.path.join(ld, "base", folder),
                        ignore=shutil.ignore_patterns("__pycache__"))
    log(ld, f"refreshed from main: {len(written)} file(s), base reset to main, backup {os.path.basename(store)}")
    print(f"written to lane ({len(written)}), backup in {store}:")
    for line in written:
        print(f"  {line}")
    print("base/ now equals main. Sync the lane (python lanes/<name>/tools/sync.py, then HAC_SyncNow in its Studio).")
    return 0


def selftest(scratch=None):
    top = tempfile.mkdtemp(prefix="lane_selftest_", dir=scratch)
    root = os.path.join(top, "Hatch a City Dev")
    lines = [f"line {i}\n" for i in range(1, 11)]

    def put(t, rel, text):
        write_file(t, rel, text.encode())

    def get(t, rel):
        p = os.path.join(t, rel)
        return open(p, "rb").read().decode() if os.path.exists(p) else None

    def edit(t, rel, i, new):
        ls = get(t, rel).splitlines(True)
        ls[i] = new
        put(t, rel, "".join(ls))

    def labels(rows):
        return {r[0]: r[1] for r in rows if r[1] != "unchanged"}

    def check(cond, what):
        print(("  ok   " if cond else "  FAIL ") + what)
        if not cond:
            raise SystemExit(1)

    for rel in ("src/shared/A.luau", "src/shared/B.luau", "src/shared/C.luau", "studio/R.luau", "tools/t.py",
                "src/client/K.luau"):
        put(root, rel, "".join(lines))
    put(root, PLACE, "<roblox/>")
    put(root, "tools/__pycache__/x.pyc", "junk")

    print("create")
    check(cmd_create(root, "t") == 0, "create t")
    ld = os.path.join(root, "lanes", "t")
    check(cmd_create(root, "t") == 1, "create refuses an existing lane")
    check(get(ld, "place/HatchACity_t.rbxlx") == "<roblox/>" and len(files(ld)) == 6 and
          len(files(os.path.join(ld, "base"))) == 6, "tree, base and place copied, __pycache__ skipped")
    check(not os.path.exists(os.path.join(ld, "tools", "__pycache__")), "no __pycache__ in lane")

    edit(ld, "src/shared/A.luau", 1, "lane A\n")          # lane only
    edit(root, "src/shared/B.luau", 2, "main B\n")        # main only
    edit(ld, "src/shared/C.luau", 0, "lane C\n")          # both, clean
    edit(root, "src/shared/C.luau", 8, "main C\n")
    put(ld, "src/server/N.luau", "new in lane\n")         # added in lane
    put(root, "src/server/M.luau", "new in main\n")       # added in main
    os.remove(os.path.join(ld, "studio/R.luau"))          # deleted in lane
    os.remove(os.path.join(root, "tools/t.py"))           # deleted in main
    snap_main, snap_lane = files(root), files(ld)
    print("status")
    rows = plan(files(os.path.join(ld, "base")), files(ld), files(root), "lane", "main")
    want = {"src/shared/A.luau": "changed in lane only", "src/shared/B.luau": "changed in main only",
            "src/shared/C.luau": "changed in both: clean", "src/server/N.luau": "added in lane",
            "src/server/M.luau": "added in main", "studio/R.luau": "deleted in lane", "tools/t.py": "deleted in main"}
    check(labels(rows) == want, f"status labels {labels(rows)}")
    check(cmd_status(root, "t") == 0 and files(root) == snap_main and files(ld) == snap_lane, "status changes nothing")

    print("merge (clean)")
    check(cmd_merge(root, "t") == 0, "merge t")
    c = get(root, "src/shared/C.luau")
    check(get(root, "src/shared/A.luau") == get(ld, "src/shared/A.luau"), "lane-only change copied")
    check("lane C" in c and "main C" in c, "both-changed file merged with both edits")
    check(get(root, "src/server/N.luau") == "new in lane\n", "lane addition copied")
    check(get(root, "studio/R.luau") is None, "lane deletion applied")
    check(get(root, "src/server/M.luau") == "new in main\n" and "main B" in get(root, "src/shared/B.luau")
          and get(root, "tools/t.py") is None, "main-only changes kept")
    check(get(root, PLACE) == "<roblox/>", "place untouched")
    pm = [d for d in os.listdir(ld) if d.startswith("premerge_")]
    check(len(pm) == 1 and "line 1\n" in get(os.path.join(ld, pm[0]), "main/src/shared/C.luau")
          and get(os.path.join(ld, pm[0]), "main/studio/R.luau") is not None, "premerge backup holds replaced files")
    check(cmd_merge(root, "t") == 0 and len([d for d in os.listdir(ld) if d.startswith("premerge_")]) == 1,
          "second merge: nothing to do, no backup")

    print("merge again after more lane work on the same file")
    edit(ld, "src/shared/C.luau", 4, "lane C again\n")
    check(cmd_merge(root, "t") == 0 and "lane C again" in get(root, "src/shared/C.luau")
          and "main C" in get(root, "src/shared/C.luau"), "re-merge of a previously merged file is clean")

    print("conflict")
    edit(root, "src/client/K.luau", 5, "main K\n")
    edit(ld, "src/client/K.luau", 5, "lane K\n")
    edit(ld, "src/shared/A.luau", 9, "lane A2\n")          # a clean change that must NOT be written either
    snap = files(root)
    dirs = set(os.listdir(ld))
    check(cmd_status(root, "t") == 1, "status reports the conflict (exit 1)")
    check(cmd_merge(root, "t") == 1, "merge refuses (exit 1)")
    check(files(root) == snap and set(os.listdir(ld)) == dirs, "conflict: nothing written, no backup folder")

    print("refresh")
    check(cmd_refresh(root, "t") == 1 and files(root) == snap, "refresh with the same conflict writes nothing")
    put(ld, "src/client/K.luau", get(root, "src/client/K.luau"))    # lane takes main's K: no conflict left
    put(root, "src/shared/B.luau", "".join(lines).replace("line 3\n", "main B\n").replace("line 10\n", "main B2\n"))
    edit(ld, "src/shared/B.luau", 6, "lane B\n")               # B: lane line 7, main lines 3 and 10 -> clean
    put(root, "src/shared/Z.luau", "added in main later\n")
    os.remove(os.path.join(root, "src/server/M.luau"))
    lane_a = get(ld, "src/shared/A.luau")
    check(cmd_refresh(root, "t") == 0, "refresh t")
    b = get(ld, "src/shared/B.luau")
    check("main B" in b and "main B2" in b and "lane B" in b, "both-changed file merged into lane")
    check(get(ld, "src/shared/Z.luau") == "added in main later\n", "main addition copied to lane")
    check(get(ld, "src/server/M.luau") is None, "main deletion applied to lane")
    check(get(ld, "src/shared/A.luau") == lane_a, "lane-only work kept")
    check(files(os.path.join(ld, "base")) == files(root), "base equals main")
    check(len([d for d in os.listdir(ld) if d.startswith("prerefresh_")]) == 1, "prerefresh backup made")
    rows = plan(files(os.path.join(ld, "base")), files(ld), files(root), "lane", "main")
    check(labels(rows) == {"src/shared/A.luau": "changed in lane only", "src/shared/B.luau": "changed in lane only"},
          f"after refresh status shows only lane work {labels(rows)}")
    check(cmd_merge(root, "t") == 0 and files(root) == files(ld), "final merge: main equals lane")
    shutil.rmtree(top)
    print("SELFTEST PASSED")
    return 0


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("create", "status", "merge", "refresh", "selftest"):
        sys.exit(__doc__)
    if sys.argv[1] == "selftest":
        sys.exit(selftest(sys.argv[2] if len(sys.argv) > 2 else None))
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit({"create": cmd_create, "status": cmd_status, "merge": cmd_merge, "refresh": cmd_refresh}[sys.argv[1]](
        ROOT, sys.argv[2]))


if __name__ == "__main__":
    main()
