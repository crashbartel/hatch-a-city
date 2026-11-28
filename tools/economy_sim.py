"""Hatch a City economy simulator (SIMULATION ONLY, not measured play data).

Python 3 stdlib only, deterministic. Reads the live numbers from src/shared/Tuning.luau, Config.luau,
Buildings.luau and Eggs.luau (regex, so the sim cannot drift from the tables), mirrors
src/shared/Economy.luau exactly (milli-coin rates, explicit incomeRemainder, offline rule, wallet cap) and
re-implements the egg-shop maths from docs/ECONOMY_PASS.md (E2 owns the real Shop.luau; the lineup hash here is
our own, so only the statistics of the lineup match, not the exact windows).

Loop modelled: two starter eggs (starter_cozy ready at join, starter_sprout at 25 s) -> place -> earn coins ->
buy eggs at the shop -> load cradles -> hatch (real weights) -> place -> income grows. Neighbor Likes stars are
computed on a real 8x8 grid with the real like rules. Maple Lane (Charm >= 20 and all three families placed)
unlocks the 3rd cradle. Wish coin rewards are NOT modelled (conservative: real players earn a little more).

Usage:
  python tools/economy_sim.py            # full report (docs/ECONOMY_SIM.md)
  python tools/economy_sim.py --check    # mirror of every number asserted in src/tests/EconomySpec.luau
  options: --salts N --windows N --phase-step S --long-runs N --load-delay S --seed N
"""

from __future__ import annotations

import argparse
import copy
import math
import os
import random
import re
import statistics

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SHARED = os.path.join(ROOT, "src", "shared")


# ----------------------------------------------------------------------------- read the Luau tables

def _read(name: str) -> str:
    with open(os.path.join(SHARED, name), encoding="utf-8") as f:
        return f.read()


def _scalar(text: str, key: str) -> float:
    m = re.search(r"\b" + key + r"\s*=\s*([0-9.]+)(?:\s*\*\s*([0-9.]+))?", text)
    if not m:
        raise SystemExit("missing " + key)
    v = float(m.group(1))
    if m.group(2):
        v *= float(m.group(2))
    return v


def load_tables():
    tun = _read("Tuning.luau")
    cfg = _read("Config.luau")
    T = {}
    for k in ("INCOME_STAR_BONUS", "INCOME_TICK_SECONDS", "OFFLINE_INCOME_RATE", "OFFLINE_INCOME_CAP_SECONDS",
              "OFFLINE_GRACE_SECONDS", "WALLET_CAP", "SHOP_WINDOW_SECONDS", "PRICE_STEP", "PRICE_STEPS_MAX",
              "PRICE_ROUND_TO"):
        T[k] = _scalar(tun, k)
    inc = re.search(r"INCOME_PER_MIN\s*=\s*\{([^}]*)\}", tun).group(1)
    T["INCOME_PER_MIN"] = {k: float(v) for k, v in re.findall(r"(\w+)\s*=\s*([0-9.]+)", inc)}
    T["SHOP"] = {}
    for fam, egg, base, chance, lo, hi in re.findall(
            r"(\w+)\s*=\s*\{\s*egg\s*=\s*\"(\w+)\",\s*base\s*=\s*(\d+),\s*chance\s*=\s*([0-9.]+),\s*"
            r"qty\s*=\s*\{\s*(\d+),\s*(\d+)\s*\}", tun):
        T["SHOP"][fam] = {"egg": egg, "base": int(base), "chance": float(chance), "qty": (int(lo), int(hi))}
    C = {k: int(_scalar(cfg, k)) for k in ("GRID_SIZE", "MAX_STARS", "MAPLE_LANE_JOY", "FIRST_RANDOM_HATCH_SECONDS",
                                          "CRADLES_START", "CRADLES_MAX", "SHELF_CAP")}
    B = {}
    for bid, fam, rar in re.findall(r"\{\s*\"(\w+)\",\s*\"[^\"]*\",\s*\"(\w+)\",\s*\"(\w+)\"\s*\}", _read("Buildings.luau")):
        B[bid] = {"family": fam, "rarity": rar, "wildcard": rar == "Rare"}
    E = {}
    eggs = _read("Eggs.luau")
    body = eggs[eggs.index("local types"):eggs.index("local FAMILY_EGG")]
    for chunk in re.split(r"\n\t(?=\w+ = \{)", body)[1:]:
        m = re.match(r"(\w+) = \{\s*id = \"\w+\",\s*family = \"(\w+)\",\s*hatchSeconds = (\d+),\s*starter = (\w+),", chunk)
        E[m.group(1)] = {"family": m.group(2), "hatch": int(m.group(3)), "starter": m.group(4) == "true",
                         "weights": [(i, int(w)) for i, w in re.findall(r"id = \"(\w+)\", weight = (\d+)", chunk)]}
    return T, C, B, E


if "WALLET_CAP" not in _read("Tuning.luau"):
    raise SystemExit(
        "economy_sim.py is STALE and does not model the current game: it mirrors the M1 loop (three shop families\n"
        "Green / Home / Shop with Joy likes and a wallet cap). The live Tuning has no WALLET_CAP (M13 B40), the shop\n"
        "rows are the eight-egg ladder plus gem rows (Void 60 gems, Christmas 15 gems), and income uses THEME_INCOME.\n"
        "Use tools/m13_charter_sim.py or tools/m13_fast_sim.py instead (they read the live tables).")

T, C, B, E = load_tables()
FAMILY_LIKES = {"Home": ("Green", "Shop"), "Green": ("Home",), "Shop": ("Home",)}
FAMILIES = ("Green", "Home", "Shop")   # shop panel order
EPS = 1e-7


# ----------------------------------------------------------------------------- mirror of Joy + Economy.luau

def likes(b: dict, other: dict) -> bool:
    if other["wildcard"]:
        return True
    if b["wildcard"]:
        return True
    return other["family"] in FAMILY_LIKES[b["family"]]


def stars_of(items: list) -> list:
    g = C["GRID_SIZE"]
    cell = {}
    for it in items:
        if it["id"] in B and 0 <= it["x"] < g and 0 <= it["z"] < g:
            cell[(it["x"], it["z"])] = B[it["id"]]
    out = []
    for it in items:
        s = 0
        b = B.get(it["id"])
        if b and 0 <= it["x"] < g and 0 <= it["z"] < g:
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = cell.get((it["x"] + dx, it["z"] + dz))
                if nb is not None and likes(b, nb):
                    s += 1
            s = min(s, C["MAX_STARS"])
        out.append(s)
    return out


def lua_round(x: float) -> int:  # math.round: half away from zero (values here are >= 0)
    return int(math.floor(x + 0.5))


def base_rate(rarity: str) -> float:
    if rarity in T["INCOME_PER_MIN"]:
        return T["INCOME_PER_MIN"][rarity]
    return max(T["INCOME_PER_MIN"].values())


def milli_per_item(items: list, stars=None) -> list:
    stars = stars if stars is not None else stars_of(items)
    out = []
    for i, it in enumerate(items):
        b = B.get(it["id"])
        out.append(lua_round(base_rate(b["rarity"]) * 1000 * (1 + T["INCOME_STAR_BONUS"] * stars[i])) if b else 0)
    return out


def rate_per_minute(items: list) -> float:
    return sum(milli_per_item(items)) / 1000


def accrue(p: dict, now: float, online: bool, milli=None) -> dict:
    """Mirror of Economy.accrue. `milli` lets the sim pass a cached layout rate."""
    res = {"earned": 0, "seconds": 0, "offline": False, "capped": False}
    coins = max(0, math.floor(p.get("coins", 0)))
    life = max(0, math.floor(p.get("lifetimeCoins", 0)))
    rem = p.get("incomeRemainder", 0)
    if rem < 0 or rem >= 1:
        rem = 0
    p["coins"], p["lifetimeCoins"], p["incomeRemainder"] = coins, life, rem
    at = p.get("incomeAt")
    if at is None or at > now:
        p["incomeAt"] = now
        return res
    elapsed = now - at
    if elapsed <= 0:
        return res
    res["seconds"] = elapsed
    paid, factor = elapsed, 1
    if not online and elapsed >= T["OFFLINE_GRACE_SECONDS"]:
        paid, factor = min(elapsed, T["OFFLINE_INCOME_CAP_SECONDS"]), T["OFFLINE_INCOME_RATE"]
        res["offline"] = True
    if milli is None:
        milli = sum(milli_per_item(p["items"]))
    total = rem + milli * factor * paid / 60000
    whole = math.floor(total + EPS)
    new_rem = total - whole
    if new_rem < EPS:
        new_rem = 0
    room = max(0, T["WALLET_CAP"] - coins)
    added = min(whole, room)
    if added < whole:
        res["capped"] = True
        new_rem = 0
    p["coins"], p["lifetimeCoins"], p["incomeRemainder"], p["incomeAt"] = coins + added, life + added, new_rem, now
    res["earned"] = added
    return res


def time_to_afford(p: dict, price: float) -> float:
    need = price - p["coins"] - p.get("incomeRemainder", 0)
    if need <= 0:
        return 0
    milli = sum(milli_per_item(p["items"]))
    return math.inf if milli <= 0 else need * 60000 / milli


# ----------------------------------------------------------------------------- shop maths (re-implemented from the contract)

PRICE_INCOME_MINUTES = None   # what-if only: {family: minutes}; price = max(ladder, minutes x income per minute)


def price(fam: str, count: int, rate: float = 0.0) -> int:
    s = T["SHOP"][fam]
    raw = s["base"] * (1 + T["PRICE_STEP"] * min(count, T["PRICE_STEPS_MAX"]))
    if PRICE_INCOME_MINUTES is not None and count >= PRICE_INCOME_MINUTES.get("from", 0):
        raw = max(raw, PRICE_INCOME_MINUTES[fam] * rate)
    r = T["PRICE_ROUND_TO"]
    return int(math.floor(raw / r + 0.5) * r)


def _mix(x: int) -> int:  # murmur3 fmix32
    x &= 0xFFFFFFFF
    x ^= x >> 16
    x = (x * 0x85EBCA6B) & 0xFFFFFFFF
    x ^= x >> 13
    x = (x * 0xC2B2AE35) & 0xFFFFFFFF
    x ^= x >> 16
    return x


def lineup(index: int, salt: int) -> dict:
    out = {}
    for k, fam in enumerate(FAMILIES):
        s = T["SHOP"][fam]
        h = _mix(index * 2654435761 + salt * 97 + k * 7919 + 1)
        if h / 4294967296 < s["chance"]:
            lo, hi = s["qty"]
            out[fam] = lo + _mix(h ^ 0x5BD1E995) % (hi - lo + 1)
    return out


def roll(egg: str, rng: random.Random) -> str:
    w = E[egg]["weights"]
    total = sum(x for _, x in w)
    r = rng.random()
    acc = 0
    for bid, x in w:
        acc += x
        if r < acc / total:
            return bid
    return w[-1][0]


# ----------------------------------------------------------------------------- player simulation

TUT_COTTAGE_PLACED = 15   # assumption: hatch tap + showpiece + place, seconds after join
TUT_TREE_PLACED = 40      # starter_sprout ready at 25 s; hatch + showpiece + place
SPACING = {"careless": ((1, 1), (6, 6)), "sensible": ((3, 3), (4, 3)), "optimiser": ((3, 3), (4, 3))}


class Player:
    def __init__(self, kind: str, join: int, salt: int, seed: int, load_delay: int):
        self.kind, self.join, self.salt, self.load_delay = kind, join, salt, load_delay
        self.rng = random.Random(seed)
        self.place_rng = random.Random(seed * 31 + 7)
        a, b = SPACING[kind]
        self.p = {"coins": 0, "lifetimeCoins": 0, "incomeRemainder": 0, "incomeAt": join, "items": []}
        self.t = join
        self.cradles = []                      # [egg, readyAt]
        self.unlocked = C["CRADLES_START"]
        self.shelf = []                        # [egg, loadableAt]
        self.first_done = {f: False for f in FAMILIES}
        self.window = None
        self.stock = {}
        self.bought = {f: 0 for f in FAMILIES}
        self.count = {f: 0 for f in FAMILIES}
        self.purchases = []                    # (t - join, family, price)
        self.hatched = 0
        self.stored = 0
        self.full_at = None
        self.maple_at = None
        self.milli = 0
        self.rate_log = [(0, 0)]               # (t - join, milli) step function
        # tutorial: cottage at TUT_COTTAGE_PLACED, tree at TUT_TREE_PLACED
        self._advance(join + TUT_COTTAGE_PLACED)
        self._place("cozy_cottage", a)
        self._advance(join + TUT_TREE_PLACED)
        self._place("oak_tree", b)

    # time ------------------------------------------------------------------
    def _advance(self, t: int):
        if t > self.t:
            accrue(self.p, t, True, self.milli)
            self.t = t

    def _roll_window(self):
        w = self.t // int(T["SHOP_WINDOW_SECONDS"])
        if w != self.window:
            self.window = w
            self.stock = lineup(w, self.salt)
            self.bought = {f: 0 for f in FAMILIES}

    # layout ----------------------------------------------------------------
    def _free(self):
        used = {(it["x"], it["z"]) for it in self.p["items"]}
        g = C["GRID_SIZE"]
        return [(x, z) for z in range(g) for x in range(g) if (x, z) not in used]

    def _place(self, bid: str, cell=None):
        if cell is None:
            if not self._free():   # plot full: the building waits in storage and earns 0
                self.stored += 1
                if self.full_at is None:
                    self.full_at = self.t - self.join
                return
            cell = self._choose_cell(bid)
        self.p["items"].append({"id": bid, "x": cell[0], "z": cell[1]})
        self.milli = sum(milli_per_item(self.p["items"]))
        self.rate_log.append((self.t - self.join, self.milli))
        if self.maple_at is None:
            st = stars_of(self.p["items"])
            fams = {B[it["id"]]["family"] for it in self.p["items"]}
            if sum(st) >= C["MAPLE_LANE_JOY"] and len(fams) == 3:
                self.maple_at = self.t - self.join
                self.unlocked = C["CRADLES_MAX"]

    def _choose_cell(self, bid: str):
        free = self._free()
        if self.kind == "careless":
            return self.place_rng.choice(free)
        items = self.p["items"]
        if self.kind == "optimiser":
            best, best_cell = -1, free[0]
            for c in free:
                m = sum(milli_per_item(items + [{"id": bid, "x": c[0], "z": c[1]}]))
                if m > best:
                    best, best_cell = m, c
            return best_cell
        # sensible: first free cell (reading order) touching a building it likes or that likes it
        me = B[bid]
        at = {(it["x"], it["z"]): B[it["id"]] for it in items}
        touching = None
        for c in free:
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = at.get((c[0] + dx, c[1] + dz))
                if nb is not None:
                    if likes(me, nb) or likes(nb, me):
                        return c
                    touching = touching or c
        return touching or free[0]

    # eggs ------------------------------------------------------------------
    def _hatch_ready(self):
        for slot in list(self.cradles):
            if slot[1] <= self.t:
                self.cradles.remove(slot)
                self.hatched += 1
                self._place(roll(slot[0], self.rng))

    def _load(self):
        while len(self.cradles) < self.unlocked:
            ready = [e for e in self.shelf if e[1] <= self.t]
            if not ready:
                return
            if self.kind == "optimiser":   # shortest hatch first (first-random eggs are 60 s)
                ready.sort(key=lambda e: self._hatch_time(e[0]))
            e = ready[0]
            self.shelf.remove(e)
            fam = E[e[0]]["family"]
            secs = self._hatch_time(e[0])
            self.first_done[fam] = True
            self.cradles.append([e[0], self.t + secs])

    def _hatch_time(self, egg: str) -> int:
        return E[egg]["hatch"] if self.first_done[E[egg]["family"]] else C["FIRST_RANDOM_HATCH_SECONDS"]

    # shop ------------------------------------------------------------------
    def _price(self, fam: str) -> int:
        return price(fam, self.count[fam], self.milli / 1000)

    def _left(self, fam: str) -> int:
        return self.stock.get(fam, 0) - self.bought[fam]

    def _buyable(self, fam: str) -> bool:
        return self._left(fam) > 0 and len(self.shelf) < C["SHELF_CAP"]

    def _want(self):
        """The family the player is saving for now, or None."""
        waiting = len(self.shelf)
        if self.kind == "careless":
            opts = [f for f in FAMILIES if self._buyable(f)]
            return min(opts, key=lambda f: self._price(f)) if opts else None
        if self.kind == "sensible":
            if waiting >= 2:
                return None
            for f in FAMILIES:
                if self._buyable(f):
                    return f
            return None
        # optimiser: keep exactly enough eggs queued for the cradles; Sprout first; Home/Shop when Green is out,
        # or a missing family once the city has 6+ buildings (Maple Lane = 3rd cradle)
        if waiting + len(self.cradles) >= self.unlocked + 1:
            return None
        placed = {B[it["id"]]["family"] for it in self.p["items"]}
        queued = {E[e[0]]["family"] for e in self.shelf} | {E[c[0]]["family"] for c in self.cradles}
        if len(self.p["items"]) >= 6:
            for f in ("Shop", "Home"):
                if f not in placed and f not in queued and self._buyable(f):
                    return f
        for f in FAMILIES:
            if self._buyable(f):
                return f
        return None

    def _buy_loop(self):
        while True:
            if self.kind == "careless":   # buys the first affordable offer in panel order
                fam = next((f for f in FAMILIES if self._buyable(f)
                            and self.p["coins"] >= self._price(f)), None)
            else:
                fam = self._want()
                if fam is not None and self.p["coins"] < self._price(fam):
                    fam = None
            if fam is None:
                return
            pr = self._price(fam)
            self.p["coins"] -= pr
            self.bought[fam] += 1
            self.count[fam] += 1
            self.purchases.append((self.t - self.join, fam, pr))
            self.shelf.append([T["SHOP"][fam]["egg"], self.t + self.load_delay])
            self._load()

    def _next_event(self, end: int) -> int:
        cands = [end, (self.t // int(T["SHOP_WINDOW_SECONDS"]) + 1) * int(T["SHOP_WINDOW_SECONDS"])]
        cands += [c[1] for c in self.cradles if c[1] > self.t]
        cands += [e[1] for e in self.shelf if e[1] > self.t]
        fam = self._want()
        if fam is not None and self.milli > 0:
            need = self._price(fam) - self.p["coins"] - self.p["incomeRemainder"]
            cands.append(self.t + max(1, math.ceil(need * 60000 / self.milli - 1e-9)))
        return max(self.t + 1, min(c for c in cands if c > self.t))

    def run_until(self, end: int):
        end = self.join + end
        while True:
            self._roll_window()
            self._hatch_ready()
            self._load()
            self._buy_loop()
            if self.t >= end:
                return
            self._advance(self._next_event(end))

    def rate_at(self, rel: int) -> float:
        m = 0
        for t, x in self.rate_log:
            if t <= rel:
                m = x
        return m / 1000

    def snapshot(self):
        return {"rate": self.milli / 1000, "coins": self.p["coins"], "life": self.p["lifetimeCoins"],
                "count": dict(self.count), "buildings": len(self.p["items"]), "cradles": self.unlocked,
                "shelf": len(self.shelf), "hatched": self.hatched}


# ----------------------------------------------------------------------------- reports

def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))]


def fmt_t(s):
    return "--" if s is None else "%d:%02d" % (s // 60, s % 60)


def early(args):
    print("## 1. Time to the first three purchases (SIMULATION)")
    print("Join times: %d shop salts x %d windows x phases 0..%d step %d s; one hatch seed per run." %
          (args.salts, args.windows, int(T["SHOP_WINDOW_SECONDS"]) - args.phase_step, args.phase_step))
    print("Times are m:ss after JOIN (tutorial: cottage placed at 0:15, tree at 0:40) and, in brackets, after the")
    print("second starter is placed. load delay (walk back to the cradle) %d s.\n" % args.load_delay)
    print("| player | n | 1st median / worst | 2nd median / worst | 3rd median / worst | within 8 min | 1st buy family mix |")
    print("|---|---|---|---|---|---|---|")
    results = {}
    for kind in ("careless", "sensible", "optimiser"):
        firsts = ([], [], [])
        within8 = 0
        n = 0
        fams = {}
        for salt in range(args.salts):
            for w in range(args.windows):
                for ph in range(0, int(T["SHOP_WINDOW_SECONDS"]), args.phase_step):
                    join = (1000 + w * 37 + salt * 5000) * int(T["SHOP_WINDOW_SECONDS"]) + ph
                    pl = Player(kind, join, salt, args.seed + n, args.load_delay)
                    pl.run_until(20 * 60)
                    n += 1
                    for i in range(3):
                        firsts[i].append(pl.purchases[i][0] if len(pl.purchases) > i else 10 ** 9)
                    if len(pl.purchases) >= 3 and pl.purchases[2][0] <= 8 * 60:
                        within8 += 1
                    key = "".join(f[0] for _, f, _ in pl.purchases[:3])
                    fams[key] = fams.get(key, 0) + 1
        cells = []
        for i in range(3):
            med, worst = statistics.median(firsts[i]), max(firsts[i])
            cells.append("%s / %s (%s / %s)" % (fmt_t(int(med)), fmt_t(worst), fmt_t(int(med) - TUT_TREE_PLACED),
                                               fmt_t(worst - TUT_TREE_PLACED)))
        top = ", ".join("%s %d%%" % (k, round(100 * v / n)) for k, v in sorted(fams.items(), key=lambda kv: -kv[1])[:3])
        print("| %s | %d | %s | %s | %s | %.1f%% | %s |" % (kind, n, cells[0], cells[1], cells[2], 100 * within8 / n, top))
        results[kind] = firsts
    print("\n(family mix: first letters of the first three purchases, G = Sprout, H = Cozy, S = Market)\n")
    return results


def long_runs(args):
    print("## 2. Income, egg throughput and the binding constraint (SIMULATION, %d runs per player type)\n" % args.long_runs)
    checkpoints = [10 * 60, 30 * 60, 2 * 3600, 5 * 3600]
    rows = {}
    for kind in ("careless", "sensible", "optimiser"):
        data = {c: [] for c in checkpoints}
        early_rate, maple, cap_hit, full = [], [], [], []
        offline = []
        for r in range(args.long_runs):
            salt = r % 7
            join = (3000 + r * 11) * int(T["SHOP_WINDOW_SECONDS"]) + (r * 37) % int(T["SHOP_WINDOW_SECONDS"])
            pl = Player(kind, join, salt, args.seed + 100000 + r, args.load_delay)
            prev_buys, prev_t = 0, 0
            for c in checkpoints:
                pl.run_until(c)
                snap = pl.snapshot()
                # purchases in the hour after the checkpoint (actual), and lifetime coins over that hour
                ahead = copy.deepcopy(pl)
                l0, b0 = ahead.p["lifetimeCoins"], len(ahead.purchases)
                ahead.run_until(c + 3600)
                snap["buys_next_h"] = len(ahead.purchases) - b0
                snap["coins_next_h"] = ahead.p["lifetimeCoins"] - l0
                snap["next_sprout"] = pl._price("Green")
                snap["sprout_count"] = pl.count["Green"]
                data[c].append(snap)
                if c == 2 * 3600:
                    # 8 h away from the 2 h state: offline income on a copy of the wallet
                    q = dict(pl.p)
                    res = accrue(q, q["incomeAt"] + 8 * 3600, False, pl.milli)
                    offline.append((res["earned"], pl.milli / 1000, pl._price("Green")))
            # time-weighted income over the first 30 min
            acc = 0
            log = pl.rate_log + [(30 * 60, None)]
            for (t0, m), (t1, _) in zip(log, log[1:]):
                if t0 >= 30 * 60:
                    break
                acc += m / 1000 * (min(t1, 30 * 60) - t0)
            early_rate.append(acc / 30 / 60)
            maple.append(pl.maple_at)
            hit = next((t for t, f, _ in pl.purchases if f == "Green" and _ == price("Green", 15)), None)
            cap_hit.append(hit)
            full.append(pl.full_at)
        rows[kind] = (data, early_rate, maple, cap_hit, offline, full)
    return rows, checkpoints


def label(c):
    return "%d min" % (c // 60) if c < 3600 else "%d h" % (c // 3600)


def med_time(xs):
    got = [x for x in xs if x is not None]
    if not got:
        return "never"
    return "%s (%d%% of runs)" % (fmt_t(int(statistics.median(got))), round(100 * len(got) / len(xs)))


def print_long(rows, checkpoints):
    print("Medians. Income = coins per minute of the layout at that moment; the 0-30 min column is the time-weighted mean.\n")
    print("| player | income 10 min | income 30 min (mean 0-30) | income 2 h | income 5 h | wallet 30 min / 2 h / 5 h | buildings placed 2 h / 5 h | Maple Lane (3rd cradle) | plot full (64) |")
    print("|---|---|---|---|---|---|---|---|---|")
    c10, c30, c2, c5 = checkpoints
    for kind, (data, er, maple, cap_hit, off, full) in rows.items():
        def m(c, k):
            return statistics.median(s[k] for s in data[c])
        print("| %s | %.0f/min | %.0f/min (%.0f) | %.0f/min | %.0f/min | %d / %d / %d | %d / %d | %s | %s |" % (
            kind, m(c10, "rate"), m(c30, "rate"), statistics.median(er), m(c2, "rate"), m(c5, "rate"),
            m(c30, "coins"), m(c2, "coins"), m(c5, "coins"), m(c2, "buildings"), m(c5, "buildings"),
            med_time(maple), med_time(full)))
    print("\nEggs per hour (medians). coin-limited = income x 60 / next Sprout price; cradle-limited = cradles x 3600 / 300 s")
    print("(all-Sprout best case); allowance = Green 2.5 avg per 5-min window = 30/h. actual = purchases in the next hour.\n")
    print("| player | at | income/min | next Sprout | coin-limited | cradle-limited | actual next hour | binding |")
    print("|---|---|---|---|---|---|---|---|")
    for kind, (data, *_rest) in rows.items():
        for c in checkpoints:
            ds = data[c]
            rate = statistics.median(s["rate"] for s in ds)
            nxt = statistics.median(s["next_sprout"] for s in ds)
            coin_lim = rate * 60 / nxt
            cr = statistics.median(s["cradles"] for s in ds)
            cradle_lim = cr * 3600 / E["sprout"]["hatch"]
            actual = statistics.median(s["buys_next_h"] for s in ds)
            binding = "cradles" if cradle_lim < coin_lim else "coins"
            print("| %s | %s | %.0f | %d | %.0f | %.0f | %.0f | %s |" % (kind, label(c),
                                                                     rate, nxt, coin_lim, cradle_lim, actual, binding))
    print()
    print("## 3. Price cap (2.8x) and offline income (SIMULATION)\n")
    cap = {f: price(f, int(T["PRICE_STEPS_MAX"])) for f in FAMILIES}
    print("Capped prices (count >= %d): Sprout %d, Cozy %d, Market %d." % (T["PRICE_STEPS_MAX"], cap["Green"], cap["Home"], cap["Shop"]))
    print("Sprout price ladder: " + ", ".join(str(price("Green", k)) for k in range(17)))
    for kind, (data, er, maple, cap_hit, off, full) in rows.items():
        hits = [h for h in cap_hit if h is not None]
        r2 = statistics.median(s["rate"] for s in data[checkpoints[2]])
        r5 = statistics.median(s["rate"] for s in data[checkpoints[3]])
        print("- %s: Sprout reaches the cap at %s (median, %d%% of runs within 5 h). At the 2 h income (%.0f/min) a capped"
              " Sprout takes %.0f s, Cozy %.0f s, Market %.0f s to earn; at 5 h (%.0f/min): %.0f s / %.0f s / %.0f s."
              % (kind, fmt_t(int(statistics.median(hits))) if hits else "never", round(100 * len(hits) / len(cap_hit)),
                 r2, cap["Green"] * 60 / r2, cap["Home"] * 60 / r2, cap["Shop"] * 60 / r2,
                 r5, cap["Green"] * 60 / r5, cap["Home"] * 60 / r5, cap["Shop"] * 60 / r5))
    print()
    print("8 h away, starting from the 2 h state (online=false: %.0f%% of the rate, capped at %.0f h):" %
          (100 * T["OFFLINE_INCOME_RATE"], T["OFFLINE_INCOME_CAP_SECONDS"] / 3600))
    for kind, (data, er, maple, cap_hit, off, full) in rows.items():
        earned = statistics.median(o[0] for o in off)
        rate = statistics.median(o[1] for o in off)
        pr = statistics.median(o[2] for o in off)
        print("- %s: earns %d coins offline (= %.0f min of online play; online for 8 h would be %d), "
              "about %.1f Sprouts at the current price %d; the window allowance lets the player buy 2-3 Sprouts on return."
              % (kind, earned, earned / rate, rate * 480, earned / pr, pr))
    print()


def check():
    """Every number asserted in src/tests/EconomySpec.luau, computed with the Python mirror."""
    def it(i, x, z):
        return {"id": i, "x": x, "z": z}

    def prof(items, coins=0, at=1000):
        return {"coins": coins, "lifetimeCoins": 0, "incomeRemainder": 0, "incomeAt": at, "items": items}

    apart = [it("cozy_cottage", 1, 1), it("oak_tree", 5, 5)]
    adj = [it("cozy_cottage", 3, 3), it("oak_tree", 4, 3)]
    three = [it("cozy_cottage", 3, 3), it("oak_tree", 4, 3), it("oak_tree", 2, 3), it("oak_tree", 3, 4)]
    four = three + [it("oak_tree", 3, 2)]
    mixed = [it("clocktower_manor", 3, 3), it("lily_pond", 4, 3), it("corner_bakery", 3, 4), it("fruit_stand", 5, 5)]
    print("apart", rate_per_minute(apart), [m / 1000 for m in milli_per_item(apart)])
    print("adjacent", rate_per_minute(adj), [m / 1000 for m in milli_per_item(adj)])
    print("three-star", rate_per_minute(three), [m / 1000 for m in milli_per_item(three)], stars_of(three))
    print("four oaks (cap 3)", rate_per_minute(four), [m / 1000 for m in milli_per_item(four)])
    print("mixed", rate_per_minute(mixed), [m / 1000 for m in milli_per_item(mixed)], stars_of(mixed))
    print("lone lily / clocktower / decor", rate_per_minute([it("lily_pond", 0, 0)]),
          rate_per_minute([it("clocktower_manor", 0, 0)]), rate_per_minute([it("flowerbed", 0, 0)]))
    print("future rarity fallback", base_rate("Mythic"), lua_round(base_rate("Mythic") * 1000 * 1.4) / 1000)
    for name, items in (("apart", apart), ("adj", adj), ("three", three), ("mixed", mixed)):
        p = prof(items)
        seq = []
        for k in range(1, 1001):
            seq.append(accrue(p, 1000 + 5 * k, True)["earned"])
        blocks = {sum(seq[i:i + 12]) for i in range(0, 996, 12)}
        one = prof(items)
        accrue(one, 6000, True)
        print("ticks %s: first12=%s sum12=%d blocks=%s after1000=%d rem=%.6f one-shot=%d" %
              (name, seq[:12], sum(seq[:12]), blocks, p["coins"], p["incomeRemainder"], one["coins"]))
    for secs in (30, 59, 60, 600, 4 * 3600, 3 * 86400):
        p = prof(apart)
        r = accrue(p, 1000 + secs, False)
        print("offline %6d s: earned %d offline=%s rem=%.4f" % (secs, r["earned"], r["offline"], p["incomeRemainder"]))
    p = prof(apart)
    print("online 600 s:", accrue(p, 1600, True)["earned"])
    p = prof(apart, coins=999990)
    r1 = accrue(p, 1060, True)
    r2 = accrue(p, 1120, True)
    print("cap: first", r1, p["coins"], p["lifetimeCoins"], "second", r2)
    p = prof(apart)
    print("idempotent:", accrue(p, 1060, True)["earned"], accrue(p, 1060, True)["earned"], p["coins"])
    p = prof(apart, at=2000)
    print("skew:", accrue(p, 1000, True), p["incomeAt"], "then", accrue(p, 1060, True)["earned"])
    p = prof([])
    print("empty 600 s:", accrue(p, 1600, True)["earned"], p["incomeAt"])
    p["items"] = [it("cozy_cottage", 0, 0)]
    print("then a cottage 60 s:", accrue(p, 1660, True)["earned"])
    p = prof(apart)
    a = accrue(p, 1060, True)["earned"]
    p["items"] = adj
    b = accrue(p, 1120, True)["earned"]
    print("layout change: %d then %d" % (a, b))
    p = prof(apart)
    s1 = accrue(p, 1005, True)["earned"]
    rem1 = p["incomeRemainder"]
    p["items"] = []
    s2 = accrue(p, 1105, True)["earned"]
    rem2 = p["incomeRemainder"]
    p["items"] = adj
    s3 = accrue(p, 1110, True)["earned"]
    print("remainder survives: %d (rem %.4f), stored %d (rem %.4f), adjacent %d (rem %.4f) total %d" %
          (s1, rem1, s2, rem2, s3, p["incomeRemainder"], p["coins"]))
    print("timeToAfford 30: apart %.1f adj %.1f; coins 10 rem 0.5 apart %.1f" % (
        time_to_afford(prof(apart), 30), time_to_afford(prof(adj), 30),
        time_to_afford({**prof(apart, coins=10), "incomeRemainder": 0.5}, 30)))
    print("shop prices:", {f: [price(f, k) for k in range(17)] for f in FAMILIES})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--salts", type=int, default=5)
    ap.add_argument("--windows", type=int, default=40)
    ap.add_argument("--phase-step", type=int, default=10)
    ap.add_argument("--long-runs", type=int, default=300)
    ap.add_argument("--load-delay", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20261112)
    ap.add_argument("--no-variants", action="store_true")
    args = ap.parse_args()
    if args.check:
        check()
        return
    print("# economy_sim.py output (SIMULATION, seed %d)\n" % args.seed)
    print("Tuning read from src/shared/Tuning.luau: income %s, star bonus %.2f, offline %.2f x up to %d s, grace %d s;"
          % (T["INCOME_PER_MIN"], T["INCOME_STAR_BONUS"], T["OFFLINE_INCOME_RATE"], T["OFFLINE_INCOME_CAP_SECONDS"],
             T["OFFLINE_GRACE_SECONDS"]))
    print("shop %s; price step %.2f max %d steps, round to %d.\n" % (
        {f: (s["base"], s["chance"], s["qty"]) for f, s in T["SHOP"].items()}, T["PRICE_STEP"], T["PRICE_STEPS_MAX"],
        T["PRICE_ROUND_TO"]))
    early(args)
    rows, cps = long_runs(args)
    print_long(rows, cps)
    if not args.no_variants:
        variants(args)


VARIANTS = [(0.12, 15, None), (0.12, 100, None), (0.50, 200, None), (1.00, 400, None),
            (0.12, 15, {"Green": 1.25, "Home": 3.75, "Shop": 7.5}),
            (0.12, 15, {"Green": 2.5, "Home": 7.5, "Shop": 15.0}),
            (0.12, 15, {"Green": 2.5, "Home": 7.5, "Shop": 15.0, "from": 3})]


def variants(args):
    """What-if price ladders (NOT applied to Tuning.luau). Reduced sample sizes."""
    print("## 4. What-if price ladders (SIMULATION; Tuning.luau unchanged)\n")
    print("PRICE_STEP / PRICE_STEPS_MAX overridden in the sim only. 3rd purchase: careless and sensible, 2 salts x 10 windows x")
    print("phases step 20 s (300 joins each). Later columns: sensible player, 60 runs, medians.\n")
    print("| step / max | 3rd buy careless med / worst | 3rd buy sensible med / worst | Sprout price at 30 min / 2 h | time to afford next Sprout at 30 min / 2 h | wallet at 2 h | binding at 30 min / 2 h |")
    print("|---|---|---|---|---|---|---|")
    saved = (T["PRICE_STEP"], T["PRICE_STEPS_MAX"])
    win = int(T["SHOP_WINDOW_SECONDS"])
    global PRICE_INCOME_MINUTES
    for step, mx, scaled in VARIANTS:
        T["PRICE_STEP"], T["PRICE_STEPS_MAX"] = step, mx
        PRICE_INCOME_MINUTES = scaled
        third = {}
        for kind in ("careless", "sensible"):
            xs, n = [], 0
            for salt in range(2):
                for w in range(10):
                    for ph in range(0, win, 20):
                        pl = Player(kind, (1000 + w * 37 + salt * 5000) * win + ph, salt, args.seed + n, args.load_delay)
                        pl.run_until(20 * 60)
                        n += 1
                        xs.append(pl.purchases[2][0] if len(pl.purchases) > 2 else 10 ** 9)
            third[kind] = "%s / %s" % (fmt_t(int(statistics.median(xs))), fmt_t(max(xs)) if max(xs) < 10 ** 9 else ">20:00")
        snaps = {1800: [], 7200: []}
        for r in range(60):
            pl = Player("sensible", (3000 + r * 11) * win + (r * 37) % win, r % 7, args.seed + 100000 + r, args.load_delay)
            for c in (1800, 7200):
                pl.run_until(c)
                pr = pl._price("Green")
                snaps[c].append((pr, max(0, pr - pl.p["coins"]) * 60 / max(pl.milli / 1000, 1e-9), pl.p["coins"],
                                 pl.milli / 1000 * 60 / pr, pl.unlocked * 3600 / E["sprout"]["hatch"]))

        def m(c, i):
            return statistics.median(x[i] for x in snaps[c])

        bind = ["cradles" if m(c, 4) < m(c, 3) else "coins" for c in (1800, 7200)]
        name = "%.2f / %d (cap %.1fx)" % (step, mx, 1 + step * mx)
        if scaled:
            name += " + income-scaled floor (Sprout %.3g min of income%s)" % (
                scaled["Green"], ", from the 4th purchase of a family" if scaled.get("from") else "")
        print("| %s | %s | %s | %d / %d | %.0f s / %.0f s | %d | %s / %s |" % (
            name, third["careless"], third["sensible"], m(1800, 0), m(7200, 0), m(1800, 1), m(7200, 1),
            m(7200, 2), bind[0], bind[1]))
    T["PRICE_STEP"], T["PRICE_STEPS_MAX"] = saved
    PRICE_INCOME_MINUTES = None
    print("\n(time to afford = seconds of income still needed for the next Sprout at that moment; 0 s = already in the wallet)\n")


if __name__ == "__main__":
    main()
