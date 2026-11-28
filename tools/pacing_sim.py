"""Hatch a City pacing simulator (SIMULATION ONLY, not measured play data).

Python 3 stdlib only, deterministic seed. Models the locked first-playable rules from
docs/ARCHITECTURE.md for a player chasing Clocktower Manor (Cozy egg, 6%):

  * Wish Board: one slot per family, cap 2 wishes; a slot regains 1 wish every 1800 s (online or
    offline) while below cap. The refill timer starts when the slot first drops below cap.
    Wishes never expire. Completing a wish pays one egg of the slot's family onto the shelf;
    blocked while the shelf is full.
  * Egg shelf cap 6. Cradles: 2 at start, optional 3rd from Maple Lane (variant flag).
  * Hatch times: cozy 900 s, sprout 300 s, market 1800 s; the first random egg of each family 60 s
    (the flag is consumed when that egg is loaded into a cradle). Nothing speeds an egg.
  * Blueprint: starter building owned at 0 stamps; +1 new, +2 duplicate; at 24 the player picks
    Clocktower Manor immediately.
  * Maple Lane (3rd cradle variant): reached when owned buildings allow Joy >= 20 with all three
    families, approximated as >= 4 Home and >= 4 Green/Shop (2x4 checkerboard = Joy 20), or 3 Home
    and >= 10 Green/Shop. Starters count. Rares counted as their own family (conservative).

Player behaviour (assumptions, stated in docs/PACING.md):
  * Each wish takes WISH_SECONDS of play to complete; hatch/load taps take no time.
  * Home wishes first. Green/Shop wishes are claimed only while the shelf keeps 2 free spaces
    for Cozy eggs.
  * Cradle priority: Cozy eggs first. A Green/Shop egg is loaded in-session only when no Cozy egg
    is on the shelf and no Home wish is waiting; in-session it prefers an egg that finishes before
    the session ends. Before leaving, every free cradle is loaded (Cozy first, then longest).
  * Day 1, session 1 opens with a 180 s tutorial (starter eggs), after which every slot holds 2.
"""

from __future__ import annotations

import argparse
import math
import random
import statistics

DAY = 86400
WISH_SECONDS = 60
TUTORIAL_SECONDS = 180
SHELF_CAP = 6
SLOT_CAP = 2
REFILL = 1800
BLUEPRINT = 24
FIRST_RANDOM = 60
HATCH = {"Home": 900, "Green": 300, "Shop": 1800}
SHELF_RESERVE_FOR_COZY = 2

COZY = [("cozy_cottage", 32), ("brick_rowhouse", 32), ("blue_townhouse", 15), ("treehouse_flat", 15),
        ("clocktower_manor", 6)]
SPROUT = [("oak_tree", 30), ("flower_garden", 30), ("lily_pond", 16), ("topiary_arch", 16), ("rainbow_fountain", 8)]
MARKET = [("corner_bakery", 32), ("fruit_stand", 32), ("book_nook", 15), ("ice_cream_parlor", 15),
          ("grand_market_hall", 6)]
WEIGHTS = {"Home": COZY, "Green": SPROUT, "Shop": MARKET}
STARTER = {"Home": "cozy_cottage", "Green": "oak_tree", "Shop": "corner_bakery"}

PLAYER_TYPES = {
    # name: list of (start second within the day, length seconds)
    "A": [(9 * 3600, 20 * 60), (17 * 3600, 20 * 60)],  # two 20-min sessions, 8 h apart
    "B": [(19 * 3600, 15 * 60)],                        # one 15-min session
}


def roll(rng: random.Random, table) -> str:
    r = rng.random() * 100
    acc = 0
    for bid, w in table:
        acc += w
        if r < acc:
            return bid
    return table[-1][0]


class Player:
    def __init__(self, rng: random.Random, third_cradle: bool, blueprint: bool):
        self.rng = rng
        self.third_cradle = third_cradle
        self.blueprint = blueprint
        self.cradles: list = [None, None]          # (family, ready_at) or None
        self.shelf: list[str] = []                 # families
        self.wish = {f: [SLOT_CAP, None] for f in HATCH}  # [count, next_refill_at]
        self.first_random_done = {f: False for f in HATCH}
        self.owned = {f: {STARTER[f]} for f in HATCH}
        self.stamps = {f: 0 for f in HATCH}
        self.counts = {f: 1 for f in HATCH}        # buildings owned per family (for Maple Lane)
        self.maple = False
        self.cozy_hatched_by_day: dict[int, int] = {}
        self.cozy_eggs = 0
        self.got_day: int | None = None
        self.got_egg: int | None = None
        self.got_by: str | None = None
        self.blocked_claims = 0

    # ---- wish slots
    def refill(self, now: float):
        for slot in self.wish.values():
            while slot[1] is not None and now >= slot[1]:
                slot[0] += 1
                slot[1] = slot[1] + REFILL if slot[0] < SLOT_CAP else None

    def next_refill(self) -> float:
        times = [s[1] for s in self.wish.values() if s[1] is not None]
        return min(times) if times else math.inf

    def claim(self, family: str, now: float):
        slot = self.wish[family]
        slot[0] -= 1
        if slot[1] is None:
            slot[1] = now + REFILL
        self.shelf.append(family)

    # ---- hatching
    def hatch_ready(self, now: float):
        for i, c in enumerate(self.cradles):
            if c is not None and c[1] <= now:
                self.cradles[i] = None
                self.on_hatch(c[0], c[1] if c[1] > 0 else now, now)

    def on_hatch(self, family: str, ready_at: float, now: float):
        bid = roll(self.rng, WEIGHTS[family])
        new = bid not in self.owned[family]
        self.owned[family].add(bid)
        self.counts[family] += 1
        if not self.maple and self.third_cradle:
            h = self.counts["Home"]
            n = self.counts["Green"] + self.counts["Shop"]
            if (h >= 4 and n >= 4) or (h >= 3 and n >= 10):
                self.maple = True
                self.cradles.append(None)
        if family != "Home":
            return
        day = int(now // DAY) + 1
        self.cozy_eggs += 1
        self.cozy_hatched_by_day[day] = self.cozy_hatched_by_day.get(day, 0) + 1
        if self.got_day is not None:
            return
        if bid == "clocktower_manor":
            self.got_day, self.got_egg, self.got_by = day, self.cozy_eggs, "luck"
            return
        self.stamps[family] += 1 if new else 2
        if self.blueprint and self.stamps[family] >= BLUEPRINT:
            self.stamps[family] -= BLUEPRINT
            self.got_day, self.got_egg, self.got_by = day, self.cozy_eggs, "blueprint"

    def load(self, family: str, now: float, idx: int):
        self.shelf.remove(family)
        if not self.first_random_done[family]:
            self.first_random_done[family] = True
            t = FIRST_RANDOM
        else:
            t = HATCH[family]
        self.cradles[idx] = (family, now + t)

    def free_cradle(self) -> int | None:
        for i, c in enumerate(self.cradles):
            if c is None:
                return i
        return None

    def egg_time(self, family: str) -> int:
        return HATCH[family] if self.first_random_done[family] else FIRST_RANDOM

    def load_in_session(self, now: float, end: float):
        while (idx := self.free_cradle()) is not None and self.shelf:
            if "Home" in self.shelf:
                self.load("Home", now, idx)
                continue
            if self.wish["Home"][0] > 0 and len(self.shelf) < SHELF_CAP:
                return  # keep the cradle for the Cozy egg about to be claimed
            fits = [f for f in self.shelf if now + self.egg_time(f) <= end]
            if fits:
                self.load(min(fits, key=self.egg_time), now, idx)
            else:
                return  # nothing finishes in-session: keep cradles for the leave-time load

    def load_before_leaving(self, now: float):
        while (idx := self.free_cradle()) is not None and self.shelf:
            fam = "Home" if "Home" in self.shelf else max(self.shelf, key=self.egg_time)
            self.load(fam, now, idx)

    def pick_wish(self) -> str | None:
        if self.wish["Home"][0] > 0:
            if len(self.shelf) < SHELF_CAP:
                return "Home"
            self.blocked_claims += 1
        for f in ("Green", "Shop"):
            if self.wish[f][0] > 0 and len(self.shelf) < SHELF_CAP - SHELF_RESERVE_FOR_COZY:
                return f
        return None

    def session(self, start: float, length: float, tutorial: bool):
        now = start + (TUTORIAL_SECONDS if tutorial else 0)
        end = start + length
        while True:
            self.refill(now)
            self.hatch_ready(now)
            self.load_in_session(now, end)
            fam = self.pick_wish()
            if fam is not None and now + WISH_SECONDS <= end:
                now += WISH_SECONDS
                self.refill(now)
                self.claim(fam, now)
                continue
            nxt = min([c[1] for c in self.cradles if c is not None] + [self.next_refill()])
            if nxt <= end and nxt > now:
                now = nxt
                continue
            break
        self.refill(end)
        self.hatch_ready(end)
        self.load_before_leaving(end)


def simulate(kind: str, players: int, seed: int, third_cradle: bool, blueprint: bool, min_days: int,
             max_days: int):
    rng = random.Random(seed)
    out = []
    for _ in range(players):
        p = Player(rng, third_cradle, blueprint)
        first = True
        for day in range(max_days):
            for (s, length) in PLAYER_TYPES[kind]:
                p.session(day * DAY + s, length, first)
                first = False
            if p.got_day is not None and day + 1 >= min_days:
                break
        out.append(p)
    return out


def pct(sorted_vals, q):
    # nearest-rank percentile
    k = max(0, math.ceil(q * len(sorted_vals)) - 1)
    return sorted_vals[k]


def report(kind, players, label):
    got = sorted(p.got_day for p in players if p.got_day is not None)
    eggs = sorted(p.got_egg for p in players if p.got_egg is not None)
    missing = sum(1 for p in players if p.got_day is None)
    luck = sum(1 for p in players if p.got_by == "luck")
    per_day = []
    for d in range(1, 8):
        per_day.append(statistics.mean(p.cozy_hatched_by_day.get(d, 0) for p in players))
    blocked = statistics.mean(p.blocked_claims for p in players)
    maple = sum(1 for p in players if p.maple) / len(players)
    print(f"[{kind}] {label}")
    print("  Cozy eggs hatched per day, days 1..7 (mean): " + " ".join(f"{x:.2f}" for x in per_day)
          + f"  | days 2-7 avg {statistics.mean(per_day[1:]):.2f}")
    if got:
        print(f"  Clocktower day: median {pct(got, 0.5)}, p90 {pct(got, 0.9)}, p99 {pct(got, 0.99)}, "
              f"max {got[-1]}  (not obtained in window: {missing})")
        print(f"  Cozy eggs to Clocktower: median {pct(eggs, 0.5)}, p90 {pct(eggs, 0.9)}, max {eggs[-1]};"
              f" by luck {100 * luck / len(players):.1f}%")
    print(f"  Home-wish claims blocked by full shelf (mean per player): {blocked:.2f}; "
          f"Maple Lane reached in window: {100 * maple:.1f}%")


def luck_only_eggs(n: int, seed: int):
    rng = random.Random(seed)
    s = []
    for _ in range(n):
        k = 1
        while roll(rng, COZY) != "clocktower_manor":
            k += 1
        s.append(k)
    s.sort()
    return s


def blueprint_bounds():
    """Exhaustive worst/best Cozy eggs until the Home card reaches 24 (starter owned, 0 stamps)."""
    ids = [b for b, _ in COZY]
    from functools import lru_cache

    @lru_cache(None)
    def rec(mask, stamps):
        if stamps >= BLUEPRINT:
            return 0, 0
        res = [rec(mask | 1 << k, stamps + (2 if mask >> k & 1 else 1)) for k in range(len(ids))]
        return 1 + max(r[0] for r in res), 1 + min(r[1] for r in res)
    return rec(1 << ids.index("cozy_cottage"), 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--players", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=20261111)
    ap.add_argument("--max-days", type=int, default=120)
    ap.add_argument("--wish-seconds", type=int, default=WISH_SECONDS)
    ap.add_argument("--cozy-hatch", type=int, default=HATCH["Home"])
    ap.add_argument("--no-sensitivity", action="store_true")
    args = ap.parse_args()
    set_rules(args.wish_seconds, args.cozy_hatch)

    print("SIMULATION (not measured play data). seed", args.seed, "players per run", args.players)
    print(f"Assumptions: cozy hatch {HATCH['Home']} s, wish {WISH_SECONDS} s each, tutorial {TUTORIAL_SECONDS} s, shelf {SHELF_CAP}, "
          f"slot cap {SLOT_CAP}, refill {REFILL} s, blueprint {BLUEPRINT}")
    w, b = blueprint_bounds()
    print(f"Blueprint cap (exhaustive): worst {w} Cozy eggs, best {b} Cozy eggs")
    s = luck_only_eggs(args.players, args.seed)
    print(f"Luck-only Cozy eggs to Clocktower (6%): median {pct(s, 0.5)}, p90 {pct(s, 0.9)}, "
          f"p99 {pct(s, 0.99)}  (closed form median {math.log(0.5) / math.log(0.94):.1f}, "
          f"p90 {math.log(0.1) / math.log(0.94):.1f})")
    print()
    for kind in ("A", "B"):
        for i, (third, bp, label) in enumerate((
                (True, True, "3rd cradle at Maple Lane, blueprint on"),
                (False, True, "2 cradles only, blueprint on"),
                (True, False, "3rd cradle at Maple Lane, blueprint OFF (luck only)"))):
            players = simulate(kind, args.players, args.seed + 1000 * i + (0 if kind == "A" else 7),
                               third, bp, 7, args.max_days)
            report(kind, players, label)
        print()
    if args.no_sensitivity:
        return
    print("Sensitivity (3rd cradle at Maple Lane, blueprint on; Clocktower day median/p90; Cozy/day = days 2-7 mean)")
    for cozy_hatch in (900, 600):
        for wish_s in (30, 60, 120, 180):
            set_rules(wish_s, cozy_hatch)
            cells = []
            for kind in ("A", "B"):
                ps = simulate(kind, args.players, args.seed + 5, True, True, 7, args.max_days)
                got = sorted(p.got_day for p in ps)
                per = statistics.mean(
                    statistics.mean(p.cozy_hatched_by_day.get(d, 0) for p in ps) for d in range(2, 8))
                d1 = statistics.mean(p.cozy_hatched_by_day.get(1, 0) for p in ps)
                cells.append(f"{kind}: day1 {d1:.2f}, cozy/day {per:.2f}, day {pct(got, 0.5)}/{pct(got, 0.9)}")
            print(f"  cozy hatch {cozy_hatch:4d} s, wish {wish_s:3d} s | " + " | ".join(cells))
    set_rules(args.wish_seconds, args.cozy_hatch)


def set_rules(wish_seconds: int, cozy_hatch: int):
    global WISH_SECONDS
    WISH_SECONDS = wish_seconds
    HATCH["Home"] = cozy_hatch


if __name__ == "__main__":
    main()
