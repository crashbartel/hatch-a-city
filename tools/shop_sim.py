"""Hatch a City egg shop mirror (SIMULATION ONLY, not measured play data).

Python 3 stdlib only. Bit-for-bit mirror of src/shared/Shop.luau:
  * the 32-bit hash (hash32 / fmix32 / mul32 / name_hash),
  * Shop.families (stable order: base price, then name),
  * Shop.lineup (presence by chance, quantity uniform in qty, cheapest family always present),
  * Shop.price (base x (1 + PRICE_STEP x min(count, PRICE_STEPS_MAX)), nearest PRICE_ROUND_TO).

Tuning is read from src/shared/Tuning.luau (regex over the SHOP block and scalar fields), so the
numbers here follow the same single table the game reads.

Usage:  python tools/shop_sim.py            -> full report (stdout)
        python tools/shop_sim.py --spec     -> only the values embedded in src/tests/ShopSpec.luau
"""

from __future__ import annotations

import datetime as _dt
import math
import os
import re
import sys

TWO32 = 4294967296
TWO16 = 65536
SEED = 0x2545F491
M1 = 0x85EBCA6B
M2 = 0xC2B2AE35
SALT_PRESENCE = 0x68E31DA4
SALT_QTY = 0xB5297A4D

# First window of 2026-11-12 00:00:00 UTC (1794441600 / 300). The spec and the notes use this range.
SPEC_START = 5981472
LONG_RUN = 1_000_000


# ---------------------------------------------------------------- tuning
def load_tuning() -> dict:
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "..", "src", "shared", "Tuning.luau")
    with open(path, encoding="utf-8") as f:
        src = f.read()

    def scalar(name: str) -> float:
        m = re.search(r"\b" + name + r"\s*=\s*([0-9.]+)", src)
        if not m:
            raise SystemExit(f"Tuning.luau: {name} not found")
        v = float(m.group(1))
        return int(v) if v == int(v) and "." not in m.group(1) else v

    def num(s: str):
        return float(s) if "." in s else int(s)

    def block(name: str) -> list[str]:
        # lines of the top-level `name = { ... }` table (comments stripped), by brace depth
        m = re.search(r"(?m)^\s*" + name + r"\s*=\s*\{", src)
        if not m:
            raise SystemExit(f"Tuning.luau: {name} block not found")
        out, depth = [], 0
        for line in src[m.start():].splitlines():
            line = line.split("--", 1)[0]
            out.append(line)
            depth += line.count("{") - line.count("}")
            if depth <= 0:
                return out
        raise SystemExit(f"Tuning.luau: {name} block not closed")

    # One row per line, fields in any order (Shop.luau: a row has EITHER `base` coins OR flat `gems`, M14 P3).
    shop = {}
    for line in block("SHOP")[1:]:
        m = re.match(r"\s*(\w+)\s*=\s*\{(.*)\}\s*,?\s*$", line)
        if not m:
            continue
        body = m.group(2)
        d = {}
        for k in ("egg", "event"):
            f = re.search(r"\b" + k + r"\s*=\s*\"(\w+)\"", body)
            if f:
                d[k] = f.group(1)
        for k in ("base", "gems", "chance", "step", "stepsMax"):
            f = re.search(r"\b" + k + r"\s*=\s*([0-9.]+)", body)
            if f:
                d[k] = num(f.group(1))
        q = re.search(r"\bqty\s*=\s*\{\s*([0-9]+)\s*,\s*([0-9]+)\s*\}", body)
        if q:
            d["qty"] = (int(q.group(1)), int(q.group(2)))
        d.setdefault("chance", 0.0)
        shop[m.group(1)] = d
    if not shop:
        raise SystemExit("Tuning.luau: SHOP block has no rows")

    # EVENTS: name -> [(start, stop)] or an alias string (mirror of Events.active; math.huge = no end)
    events = {}
    for line in block("EVENTS")[1:]:
        m = re.match(r"\s*(\w+)\s*=\s*(.*?),?\s*$", line)
        if not m:
            continue
        if m.group(2).startswith('"'):
            events[m.group(1)] = m.group(2).strip('"')
        else:
            events[m.group(1)] = [
                (float(a), math.inf if b == "math.huge" else float(b))
                for a, b in re.findall(r"\{\s*([0-9.]+)\s*,\s*([0-9.]+|math\.huge)\s*\}", m.group(2))
            ]
    return {
        "SHOP_WINDOW_SECONDS": scalar("SHOP_WINDOW_SECONDS"),
        "SHOP": shop,
        "EVENTS": events,
        "PRICE_STEP": scalar("PRICE_STEP"),
        "PRICE_STEPS_MAX": scalar("PRICE_STEPS_MAX"),
        "PRICE_ROUND_TO": scalar("PRICE_ROUND_TO"),
    }


# ---------------------------------------------------------------- hash (mirror of Shop.luau)
def mul32(a: int, b: int) -> int:
    # Same split as the Luau: b = bh * 2^16 + bl. Every intermediate stays < 2^49.
    bl = b % TWO16
    bh = (b - bl) // TWO16
    return ((a * bh) % TWO16 * TWO16 + a * bl) % TWO32


def fmix32(h: int) -> int:
    h ^= h >> 16
    h = mul32(h, M1)
    h ^= h >> 13
    h = mul32(h, M2)
    h ^= h >> 16
    return h


def name_hash(s: str) -> int:
    h = 0
    for b in s.encode("utf-8"):
        h = (h * 31 + b) % TWO32
    return h


def hash32(idx: int, family: str, salt: int) -> int:
    h = fmix32(SEED ^ (idx % TWO32))
    h = fmix32(h ^ name_hash(family))
    h = fmix32(h ^ salt)
    return h


# ---------------------------------------------------------------- shop (mirror of Shop.luau)
def gem_price(d):
    g = d.get("gems")
    return g if isinstance(g, (int, float)) and g >= 1 and g == math.floor(g) else None


def valid_def(d) -> bool:
    # exactly one price: coins (`base` > 0, no `gems`) or gems (whole `gems` >= 1, no `base`)
    if not (isinstance(d, dict) and isinstance(d.get("egg"), str)):
        return False
    if "gems" not in d:
        return isinstance(d.get("base"), (int, float)) and d["base"] > 0
    return "base" not in d and gem_price(d) is not None


def families(T: dict) -> list[str]:
    # coin rows by base, then gem rows by gems; then name (Shop.families)
    out = [f for f, d in T["SHOP"].items() if valid_def(d)]
    out.sort(key=lambda f: (gem_price(T["SHOP"][f]) is not None, gem_price(T["SHOP"][f]) or T["SHOP"][f]["base"], f))
    return out


def event_active(name: str, now: float, T: dict) -> bool:
    ev = T.get("EVENTS", {})
    lst = ev.get(name)
    if isinstance(lst, str):  # alias, one level
        lst = ev.get(lst)
    return isinstance(lst, list) and any(a <= now < b for a, b in lst)


def qty_range(d) -> tuple[int, int]:
    q = d.get("qty") or (1, 1)
    lo = max(1, math.floor(q[0]))
    hi = max(lo, math.floor(q[1]))
    return lo, hi


def lineup(idx: int, T: dict) -> dict:
    fams = families(T)
    anchor = fams[0] if fams else None
    out = {}
    for f in fams:
        d = T["SHOP"][f]
        chance = d["chance"] if 0 <= d["chance"] else 0.0
        event_off = "event" in d and not event_active(d["event"], idx * T["SHOP_WINDOW_SECONDS"], T)
        present = not event_off and (f == anchor or hash32(idx, f, SALT_PRESENCE) < chance * TWO32)
        if present:
            lo, hi = qty_range(d)
            out[f] = {"egg": d["egg"], "qty": lo + hash32(idx, f, SALT_QTY) % (hi - lo + 1)}
    return out


def price(family: str, count: int, T: dict) -> int:
    d = T["SHOP"][family]
    if gem_price(d) is not None:  # gem row: flat, in gems (M14 P3)
        return gem_price(d)
    steps_max = max(0, math.floor(d["stepsMax"] if d.get("stepsMax", -1) >= 0 else T["PRICE_STEPS_MAX"]))
    step = max(0.0, d["step"] if d.get("step", -1) >= 0 else T["PRICE_STEP"])
    round_to = max(1, T["PRICE_ROUND_TO"])
    n = min(max(0, math.floor(count)), steps_max)
    raw = d["base"] * (1 + step * n)
    p = math.floor(raw / round_to + 0.5) * round_to
    return max(p, round_to)


def window_index(now: float, T: dict) -> int:
    w = T["SHOP_WINDOW_SECONDS"]
    idx = math.floor(now / w)
    if idx * w > now:
        idx -= 1
    elif (idx + 1) * w <= now:
        idx += 1
    return idx


# ---------------------------------------------------------------- report helpers
def fmt_lineup(lu: dict, fams: list[str]) -> str:
    return "  ".join(f"{f}={lu[f]['qty']}" if f in lu else f"{f}=-" for f in fams)


def utc(ts: int) -> str:
    return _dt.datetime.fromtimestamp(ts, _dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def presence(T: dict, start: int, n: int) -> dict:
    fams = families(T)
    seen = {f: 0 for f in fams}
    qty_sum = {f: 0 for f in fams}
    qty_hist = {f: {} for f in fams}
    for i in range(start, start + n):
        lu = lineup(i, T)
        for f, o in lu.items():
            seen[f] += 1
            qty_sum[f] += o["qty"]
            qty_hist[f][o["qty"]] = qty_hist[f].get(o["qty"], 0) + 1
    return {"seen": seen, "qty_sum": qty_sum, "qty_hist": qty_hist}


def examples(T: dict, family: str, start: int, n: int = 2) -> tuple[list[int], list[int]]:
    absent, present = [], []
    i = start
    # bounded: with every live row at chance 1.00 a row is never absent (the old unbounded loop hung here)
    while (len(absent) < n or len(present) < n) and i < start + 10_000:
        lu = lineup(i, T)
        if family in lu:
            if len(present) < n:
                present.append(i)
        elif len(absent) < n:
            absent.append(i)
        i += 1
    return absent, present


def main() -> None:
    T = load_tuning()
    fams = families(T)
    W = T["SHOP_WINDOW_SECONDS"]
    rare = min(fams, key=lambda f: (T["SHOP"][f]["chance"], f))  # least likely family (Shop / market)

    print("# Hatch a City egg shop mirror (simulation, not play data)")
    print(f"window {W} s; families in display order: {', '.join(fams)}; rare family: {rare}")
    print(f"hash constants SEED={SEED:#010x} M1={M1:#010x} M2={M2:#010x} SALT_PRESENCE={SALT_PRESENCE:#010x} SALT_QTY={SALT_QTY:#010x}")
    print(f"name hashes: " + ", ".join(f"{f}={name_hash(f)}" for f in fams))
    print()

    print(f"## First 20 windows from index {SPEC_START} ({utc(SPEC_START * W)})")
    print("index    | start (unix) | start (UTC)             | lineup (qty, '-' = not this time)")
    for i in range(SPEC_START, SPEC_START + 20):
        print(f"{i} | {i * W:>12} | {utc(i * W)} | {fmt_lineup(lineup(i, T), fams)}")
    print()
    print("## First 10 windows from index 0 (also checked in ShopSpec)")
    for i in range(0, 10):
        print(f"{i:>7} | {fmt_lineup(lineup(i, T), fams)}")
    print()

    for label, start, n in (("10,000 windows from SPEC_START (ShopSpec range)", SPEC_START, 10_000),
                            (f"{LONG_RUN:,} windows from SPEC_START (long run)", SPEC_START, LONG_RUN)):
        st = presence(T, start, n)
        print(f"## Presence, {label}")
        print("family | chance | observed | diff pp | mean qty when present | qty histogram | eggs / window")
        for f in fams:
            d = T["SHOP"][f]
            obs = st["seen"][f] / n
            mean_q = st["qty_sum"][f] / max(1, st["seen"][f])
            hist = ", ".join(f"{q}:{c}" for q, c in sorted(st["qty_hist"][f].items()))
            print(f"{f:6} | {d['chance']:.2f} | {obs * 100:7.3f}% | {(obs - d['chance']) * 100:+6.3f} | {mean_q:.4f} | {hist} | {st['qty_sum'][f] / n:.4f}")
        per_hour = 3600 / W
        print(f"expected eggs available per hour per player (limit = stock, {per_hour:.0f} windows/h):")
        for f in fams:
            print(f"  {f}: {st['qty_sum'][f] / n * per_hour:.3f} / h")
        print()

    # theoretical
    print("## Theory (independent windows)")
    for f in fams:
        d = T["SHOP"][f]
        lo, hi = qty_range(d)
        c = 1.0 if f == fams[0] else min(1.0, max(0.0, d["chance"]))
        print(f"  {f}: P(in stock) {c:.2f}, mean qty {(lo + hi) / 2:.2f}, eggs/h {3600 / W * c * (lo + hi) / 2:.2f}, "
              f"P(absent 3 windows in a row) {(1 - c) ** 3:.4f}")
    print()

    print("## Price ladder (lifetime purchases of that family before this one -> price)")
    for f in fams:
        d = T["SHOP"][f]
        if gem_price(d) is not None:
            print(f"  {f}: {gem_price(d)} gems, flat (gem row: no climb)")
            continue
        b = d["base"]
        sm = int(d["stepsMax"] if d.get("stepsMax", -1) >= 0 else T["PRICE_STEPS_MAX"])
        st = d["step"] if d.get("step", -1) >= 0 else T["PRICE_STEP"]
        ladder = [price(f, k, T) for k in range(0, sm + 1)]
        print(f"  {f} (base {b}): " + ", ".join(str(p) for p in ladder) + f"  | cap {ladder[-1]} = {ladder[-1] / b:.3f}x base (raw cap {b * (1 + st * sm):.1f})")
        total = sum(ladder)
        print(f"      coins to buy the first {len(ladder)}: {total}")
    print()

    print(f"## Example windows for the rare family ({rare})")
    absent, present = examples(T, rare, SPEC_START)
    for tag, lst in (("absent", absent), ("present", present)):
        for i in lst:
            print(f"  {tag:7} index {i} start {i * W} ({utc(i * W)}), offset +{(i - SPEC_START) * W} s from SPEC_START: {fmt_lineup(lineup(i, T), fams)}")
    print()

    # Home (the other non-anchor family) examples too, handy for QA
    for f in fams[1:]:
        if f == rare:
            continue
        a, p = examples(T, f, SPEC_START)
        print(f"  {f}: absent {a}, present {p}")

    # window-edge sanity
    print()
    print("## windowIndex edges")
    for now in (SPEC_START * W - 1, SPEC_START * W - 0.001, SPEC_START * W, SPEC_START * W + 299.999):
        print(f"  now={now!r} -> index {window_index(now, T)}, endsAt {(window_index(now, T) + 1) * W}")


def spec() -> None:
    T = load_tuning()
    fams = families(T)
    print("-- first 20 from SPEC_START")
    for i in range(SPEC_START, SPEC_START + 20):
        lu = lineup(i, T)
        print("{ " + ", ".join(str(lu[f]["qty"]) if f in lu else "0" for f in fams) + " },")
    print("-- first 10 from 0")
    for i in range(0, 10):
        lu = lineup(i, T)
        print("{ " + ", ".join(str(lu[f]["qty"]) if f in lu else "0" for f in fams) + " },")
    st = presence(T, SPEC_START, 10_000)
    print("-- presence 10k", st["seen"], st["qty_sum"])
    rare = min(fams, key=lambda f: (T["SHOP"][f]["chance"], f))
    print("-- examples", rare, examples(T, rare, SPEC_START))
    for f in fams:
        print(f, [price(f, k, T) for k in range(0, 41)])
    print("-- hashes", [hash32(i, f, s) for i in (0, 1, SPEC_START) for f in fams for s in (SALT_PRESENCE, SALT_QTY)])


if __name__ == "__main__":
    if "--spec" in sys.argv:
        spec()
    else:
        main()
