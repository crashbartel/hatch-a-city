"""Read-only check of a local .rbxlx place file. Opens nothing in Studio and writes nothing.

1. Place vs disk source: every file that tools/sync.py would send (src/shared, src/client, src/server, src/tests,
   studio/*.luau) is compared with the script of the same name and class at its destination inside the place.
2. Place vs place (optional second file): instance count, per-class counts, and the source of every script by path.
   Use this instead of a byte / hash comparison: Studio rewrites a place file when it opens or saves it, so two
   copies of the same build are normally NOT byte-identical.

Usage (from the project root):
    python tools/verify_place.py place/HatchACity_local.rbxlx
    python tools/verify_place.py place/HatchACity_local.rbxlx checkpoints/2026-11-13_comfort_build_done/HatchACity_comfort_build.rbxlx
Exit code 0 = everything matched, 1 = at least one difference.

What it does NOT establish: that non-script properties (part positions, colours, service settings, attributes)
are equal between two files, or that the place runs. Run the spec suites and a Play smoke test for that.
"""
import collections
import glob
import hashlib
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sync  # GROUPS, SPECIAL, classify: the same mapping the real sync uses  # noqa: E402

SCRIPT_CLASSES = ("Script", "LocalScript", "ModuleScript")


def norm(text):
    return (text or "").replace("\r", "")


def digest(text):
    return hashlib.sha256(norm(text).encode("utf-8")).hexdigest()[:16]


def load(path):
    """Returns (instance_count, Counter of classes, {(path, class): source}, duplicate script paths)."""
    root = ET.parse(path).getroot()
    classes = collections.Counter()
    scripts = {}
    dupes = []
    total = 0
    stack = [(item, "") for item in root.findall("Item")]
    while stack:
        item, parent = stack.pop()
        total += 1
        cls = item.get("class")
        classes[cls] += 1
        props = item.find("Properties")
        name, source = cls, None
        if props is not None:
            for p in props:
                if p.get("name") == "Name":
                    name = p.text or ""
                elif p.get("name") == "Source":
                    source = p.text or ""
        full = f"{parent}/{name}" if parent else name
        if cls in SCRIPT_CLASSES:
            key = (full, cls)
            if key in scripts:
                dupes.append(full)
            scripts[key] = norm(source)
        for child in item.findall("Item"):
            stack.append((child, full))
    return total, classes, scripts, dupes


def disk_scripts():
    out = {}
    for pattern, dest in sync.GROUPS:
        for path in sorted(glob.glob(os.path.join(sync.REPO, pattern))):
            rel = os.path.relpath(path, sync.REPO).replace("\\", "/")
            cls, name = sync.classify(path)
            with open(path, "r", encoding="utf-8") as f:
                out[(f"{sync.SPECIAL.get(rel, dest)}/{name}", cls)] = (rel, norm(f.read()))
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    bad = 0
    a_path = sys.argv[1]
    total, classes, scripts, dupes = load(a_path)
    print(f"A: {a_path}")
    print(f"   sha256 {hashlib.sha256(open(a_path, 'rb').read()).hexdigest()}")
    print(f"   {total} instances, {len(scripts)} scripts, {len(classes)} classes")
    if dupes:
        print(f"   NOTE {len(dupes)} script paths occur more than once (last one wins here): {sorted(set(dupes))[:5]}")

    disk = disk_scripts()
    same, diff, missing = 0, [], []
    for key, (rel, src) in sorted(disk.items()):
        if key not in scripts:
            missing.append(f"{rel} -> {key[0]} ({key[1]})")
        elif scripts[key] != src:
            diff.append(f"{rel} -> {key[0]}  disk {digest(src)} ({len(src)} chars)  place {digest(scripts[key])} ({len(scripts[key])} chars)")
        else:
            same += 1
    print(f"\nPlace vs disk source: {same} of {len(disk)} files identical")
    for line in diff:
        print(f"   DIFFERENT {line}")
    for line in missing:
        print(f"   NOT IN PLACE {line}")
    bad += len(diff) + len(missing)
    extra = sorted(k for k in scripts if k not in disk)
    print(f"   {len(extra)} scripts in the place have no file on disk (place-only helpers, UI pack, etc.):")
    for path, cls in extra:
        print(f"      {path} ({cls}, {len(scripts[(path, cls)])} chars)")

    if len(sys.argv) > 2:
        b_path = sys.argv[2]
        b_total, b_classes, b_scripts, _ = load(b_path)
        print(f"\nB: {b_path}")
        print(f"   sha256 {hashlib.sha256(open(b_path, 'rb').read()).hexdigest()}")
        print(f"   {b_total} instances, {len(b_scripts)} scripts")
        print("A vs B:")
        if total != b_total:
            bad += 1
            print(f"   DIFFERENT instance count {total} vs {b_total}")
        cls_diff = {c: (classes[c], b_classes[c]) for c in set(classes) | set(b_classes) if classes[c] != b_classes[c]}
        if cls_diff:
            bad += 1
            print(f"   DIFFERENT class counts {cls_diff}")
        s_diff = [k[0] for k in set(scripts) | set(b_scripts) if scripts.get(k) != b_scripts.get(k)]
        if s_diff:
            bad += len(s_diff)
            for p in sorted(s_diff):
                print(f"   DIFFERENT script {p}")
        if total == b_total and not cls_diff and not s_diff:
            print(f"   same instance count ({total}), same per-class counts, all {len(scripts)} script sources identical")

    print("\nRESULT:", "OK" if bad == 0 else f"{bad} difference(s)")
    sys.exit(0 if bad == 0 else 1)


if __name__ == "__main__":
    main()
