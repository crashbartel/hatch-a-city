"""decor_sizes.py: decoration footprints from the authored art (M15 A2, worker W1).

The art bounds of every decoration live in the three import manifests (studio/DecorManifest.luau, DecorManifestM14A.luau,
DecorManifestM14B.luau: JSON inside a Luau long string). src/shared/Decor.luau carries, per row, `art = { X, Z }`:
the PIVOT-SYMMETRIC authored extent in studs (2 x the farthest reach from the piece origin on local X / local Z, the
manifest's own per-piece `scale` included). Decor.luau turns that into the footprint at load:

    eighths = ceil(art * factor * 8 / cell - slack)     clamped to at least 1
    size    = min(eighths / 8, 0.95) cells              (cell = 8 studs: one eighth = one stud)

factor = the draw factor of decoration art (Config GRID art.decorScale x the row's optional `scale`). This tool
recomputes the same numbers offline, so the lead can see the table for another factor before changing Config.

Usage (run from the tree's root, e.g. inside a lane):
    python tools/decor_sizes.py                    table for factor 0.5
    python tools/decor_sizes.py --factor 0.65      table for another factor
    python tools/decor_sizes.py --check            exit 1 unless every `art` in Decor.luau equals the manifests
    python tools/decor_sizes.py --write            rewrite the `art = { .. }` fields in Decor.luau from the manifests
    python tools/decor_sizes.py --luau             the table as a Luau literal (the pinned table in DecorSpec.luau)
    python tools/decor_sizes.py --slack 0.05       tolerate that much overhang (studs of total extent) when rounding up
Writes nothing unless --write is given.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFESTS = ("studio/DecorManifest.luau", "studio/DecorManifestM14A.luau", "studio/DecorManifestM14B.luau")
DECOR = ROOT / "src/shared/Decor.luau"
CELL = 8.0
MAX = 0.95
SNAP_SLOTS = (0.125, 0.25, 0.5, 1.0)


def load_art() -> dict[str, tuple[float, float, str]]:
    """decor id -> (X, Z, manifest file): pivot-symmetric extent in studs, the piece's own scale applied."""
    out: dict[str, tuple[float, float, str]] = {}
    for rel in MANIFESTS:
        text = (ROOT / rel).read_text(encoding="utf-8")
        m = re.search(r"\[==\[(.*)\]==\]", text, re.S)
        if not m:
            sys.exit(f"{rel}: no JSON long string found")
        data = json.loads(m.group(1))
        for piece in data["pieces"].values():
            did = piece.get("decorId")
            if not did:
                continue  # not a placeable decoration (the Garden Stall)
            scale = piece.get("scale", 1.0)
            sx, sz = (scale[0], scale[2]) if isinstance(scale, list) else (scale, scale)
            lo, hi = piece["bbox"]
            x = 2 * max(abs(lo[0]), abs(hi[0])) * sx
            z = 2 * max(abs(lo[2]), abs(hi[2])) * sz
            out[did] = (round(x, 3), round(z, 3), rel)
    return out


def eighths(extent: float, factor: float, slack: float) -> float:
    n = max(1, math.ceil(extent * factor * 8.0 / CELL - slack - 1e-9))
    return min(n / 8.0, MAX)


def slot(size: float) -> float:
    for s in SNAP_SLOTS:
        if size <= s + 1e-9:
            return s
    return 1.0


def num(v: float) -> str:
    return ("%.3f" % v).rstrip("0").rstrip(".")


def rows_in_decor() -> dict[str, tuple[float, float] | None]:
    out: dict[str, tuple[float, float] | None] = {}
    for line in DECOR.read_text(encoding="utf-8").splitlines():
        m = re.match(r'\s*\{ id = "([a-z_0-9]+)"', line)
        if not m:
            continue
        a = re.search(r"art = \{ ([0-9.]+), ([0-9.]+) \}", line)
        out[m.group(1)] = (float(a.group(1)), float(a.group(2))) if a else None
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--factor", type=float, default=0.5)
    ap.add_argument("--slack", type=float, default=0.0)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--luau", action="store_true")
    args = ap.parse_args()

    art = load_art()
    rows = rows_in_decor()

    if args.write:
        text = DECOR.read_text(encoding="utf-8")
        changed = 0
        for did, (x, z, _) in art.items():
            want = f"art = {{ {num(x)}, {num(z)} }}"
            pat = re.compile(r'(\{ id = "' + re.escape(did) + r'",[^\n]*?)(, art = \{ [0-9.]+, [0-9.]+ \})?( \},)')
            new, n = pat.subn(lambda m: m.group(1) + ", " + want + m.group(3), text, count=1)
            if n != 1:
                sys.exit(f"Decor.luau: no row for {did}")
            if new != text:
                changed += 1
            text = new
        DECOR.write_text(text, encoding="utf-8", newline="\n")
        print(f"Decor.luau: {changed} row(s) rewritten")
        rows = rows_in_decor()

    bad = 0
    if args.check or args.write:
        for did, (x, z, rel) in art.items():
            have = rows.get(did)
            if have is None or abs(have[0] - x) > 5e-4 or abs(have[1] - z) > 5e-4:
                print(f"MISMATCH {did}: Decor.luau {have}, {rel} ({x}, {z})")
                bad += 1
        for did, have in rows.items():
            if did not in art and have is not None:
                print(f"MISMATCH {did}: Decor.luau has art {have} but no manifest lists it")
                bad += 1
        print(f"check: {len(art)} manifest pieces, {len(rows)} Decor rows, {bad} mismatch(es)")

    if args.luau:
        print(f"-- python tools/decor_sizes.py --luau --factor {num(args.factor)}  (eighths of a cell: w, d)")
        parts = []
        for did in rows:
            if did in art:
                x, z, _ = art[did]
                parts.append(f"{did} = {{ {round(eighths(x, args.factor, args.slack) * 8, 1):g}, {round(eighths(z, args.factor, args.slack) * 8, 1):g} }}")
        for i in range(0, len(parts), 5):
            print("\t" + ", ".join(parts[i:i + 5]) + ",")
        return 1 if bad else 0

    print(f"factor {num(args.factor)}, slack {num(args.slack)} stud(s); cell {num(CELL)} studs; sizes never above {MAX} cell")
    print(f"{'id':16s} {'authored X x Z':>16s} {'scaled':>15s} {'studs':>9s} {'cells':>15s} {'snap slot x, z':>15s}")
    for did in rows:
        if did not in art:
            print(f"{did:16s} {'(no art row)':>16s} {'':>15s} {'7.6 x 7.6':>9s} {'0.95 x 0.95':>15s} {'1, 1':>15s}")
            continue
        x, z, _ = art[did]
        w, d = eighths(x, args.factor, args.slack), eighths(z, args.factor, args.slack)
        print(f"{did:16s} {num(x) + ' x ' + num(z):>16s} {num(x * args.factor) + ' x ' + num(z * args.factor):>15s} "
              f"{num(w * CELL) + ' x ' + num(d * CELL):>9s} {num(w) + ' x ' + num(d):>15s} {num(slot(w)) + ', ' + num(slot(d)):>15s}")
    missing = [d for d in art if d not in rows]
    if missing:
        print("in a manifest but not in Decor.luau:", ", ".join(missing))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
