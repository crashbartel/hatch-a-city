"""Hatch a City themes-pass simulator (SIMULATION ONLY, not measured play data).

Python 3 stdlib only, deterministic (seeded). Extends tools/economy_sim.py (its Tuning/Config/Eggs parsing, its exact
mirror of Economy.accrue: milli-coin rates, incomeRemainder, offline 25 % for at most 4 h, wallet cap) and
tools/shop_sim.py (bit-exact mirror of Shop.luau's lineup hash), and adds the themes pass: the 31-building catalogue
and themed eggs read from src/shared/Buildings.luau / Eggs.luau, Tuning.LAND, Tuning.THEME_PICK_COST, theme Blueprint
books, land expansion, sessions over many days with offline egg growth and offline income.

Usage:
  python tools/themes_sim.py                 # full report (docs/THEMES_SIM.md): baseline and proposed tuning
  python tools/themes_sim.py --check         # mirror of every number asserted in src/tests/CatalogSpec.luau
  options: --runs N (per player type, default 120) --seed N --days-casual N --only baseline|proposed

Model (everything not in a contract is an ASSUMPTION, stated in docs/THEMES_SIM.md):
  * sessions: casual 1 x 15 min/day (19:00), regular 2 x 20 min/day (08:00, 18:00), long 2 x 90 min/day (10:00,
    18:00). Eggs keep warming offline; hatching needs the player (next session). Offline income via Economy.accrue
    (online = false at session start).
  * tutorial as economy_sim (cottage at 0:15, tree at 0:40, side by side); the 3rd cradle at 40 min of play
    (City Level stands in for Maple Lane; the sensible player reached Maple Lane at 39 min in ECONOMY_SIM.md).
  * shop: the real Shop.luau hash (shop_sim.lineup), per-player allowance per window, lifetime price ladder,
    shelf cap 6. A random window offset per run so lineups differ between runs.
  * policy ("collector"): buy themed eggs whenever in stock, allowance left, shelf room and affordable (the theme
    with fewer distinct buildings first); while the plot has room keep ONE cradle on classic eggs (Sprout, else Cozy,
    else Market) to grow the city, all other cradles and every cradle at log-off on themed eggs; when the plot has <= 2
    free cells buy the next land as soon as possible and save for it (no eggs) when it costs <= 60 min of income.
    Placement: the free cell with the largest income gain (stars); when the plot is full a new building replaces the
    lowest-rarity placed one if it earns more (the old one goes to storage).
    Stamp picks: theme book; target = the rarest building of that theme not yet owned; pick as soon as affordable.
  * wish coin rewards, moving buildings and decor are not modelled.
"""

from __future__ import annotations

import argparse
import copy
import math
import os
import random
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import economy_sim as ES  # noqa: E402  (Tuning/Config/classic eggs parsing + Economy.accrue mirror)
import shop_sim as SS  # noqa: E402  (Shop.luau hash mirror)

SHARED = ES.SHARED


# ----------------------------------------------------------------------------- read the Luau tables (themes pass)

def _read(name):
    with open(os.path.join(SHARED, name), encoding="utf-8") as f:
        return f.read()


def load_catalog():
    src = _read("Buildings.luau")
    B = {}
    for bid, name, fam, rar in re.findall(r"\{\s*\"(\w+)\",\s*\"([^\"]*)\",\s*\"(\w+)\",\s*\"(\w+)\"\s*\}", src):
        B[bid] = {"id": bid, "name": name, "theme": "classic", "family": fam, "rarity": rar, "signature": None}
    for bid, name, theme, fam, rar, sig in re.findall(
            r"\{\s*\"(\w+)\",\s*\"([^\"]*)\",\s*\"(\w+)\",\s*\"(\w+)\",\s*\"(\w+)\",\s*\"(\w*)\"\s*\}", src):
        if theme not in ("wildwest", "modern"):
            continue  # e.g. the RARITIES list literal
        B[bid] = {"id": bid, "name": name, "theme": theme, "family": fam, "rarity": rar, "signature": sig or None}
    order = list(B)
    for b in B.values():
        b["wildcard"] = b["theme"] == "classic" and b["rarity"] == "Rare"
    eggs = _read("Eggs.luau")
    E = copy.deepcopy(ES.E)
    for e in E.values():
        e["theme"] = "classic"
        e["first"] = None
    body = eggs[eggs.index("local THEMED_TYPES"):eggs.index("local THEME_EGG")]
    for chunk in body.split("\t{\n\t\tid = ")[1:]:
        m = re.match(r"\"(\w+)\",\s*theme = \"(\w+)\",\s*hatchSeconds = (\d+),\s*firstHatchSeconds = (\d+),\s*starter = (\w+),",
                     chunk)
        E[m.group(1)] = {"family": None, "theme": m.group(2), "hatch": int(m.group(3)), "first": int(m.group(4)),
                         "starter": m.group(5) == "true",
                         "weights": [(i, int(w)) for i, w in re.findall(r"id = \"(\w+)\", weight = (\d+)", chunk)]}
    tun = _read("Tuning.luau")
    land = [(int(p), tuple(int(v) for v in re.findall(r"-?\d+", bd)))
            for p, bd in re.findall(r"\{\s*price\s*=\s*(\d+),\s*bounds\s*=\s*\{([^}]*)\}\s*\}", tun)]
    pick = {k: int(v) for k, v in re.findall(r"(\w+)\s*=\s*(\d+)", re.search(r"THEME_PICK_COST\s*=\s*\{([^}]*)\}", tun).group(1))}
    return B, order, E, land, pick


B, ORDER, E, LAND, PICK = load_catalog()
RARITIES = ["Common", "Uncommon", "Rare", "Legendary", "Mythic", "Celestial"]
RANK = {r: i + 1 for i, r in enumerate(RARITIES)}
FAMILY_LIKES = {"Home": ("Green", "Shop"), "Green": ("Home",), "Shop": ("Home",)}
THEMES = ("wildwest", "modern")
THEME_IDS = {th: [b for b in ORDER if B[b]["theme"] == th] for th in THEMES}
SHOP_KEY = {"wildwest": "WildWest", "modern": "Modern"}
CLASSIC_FAMS = ("Green", "Home", "Shop")


# ----------------------------------------------------------------------------- Eggs.luau mirror

def roll(egg, r):
    """Mirror of Eggs.roll(eggType, rand01): cumulative integer weights, r < acc / total (same IEEE operations)."""
    w = E[egg]["weights"]
    total = sum(x for _, x in w)
    if r != r or r < 0:
        r = 0
    acc = 0
    for bid, x in w:
        acc += x
        if r < acc / total:
            return bid
    return w[-1][0]


def odds(egg):
    w = E[egg]["weights"]
    total = sum(x for _, x in w)
    return [(bid, x * 100 / total) for bid, x in w]


def lcg(seed):
    state = seed

    def nxt():
        nonlocal state
        state = (1664525 * state + 1013904223) % 4294967296
        return state / 4294967296
    return nxt


# ----------------------------------------------------------------------------- tuning sets

def load_shop():
    """Tuning.SHOP with the optional per-family `step` / `stepsMax` (written after qty). shop_sim.load_tuning's regex
    needs the entry to close right after qty, so it is not reused here."""
    tun = _read("Tuning.luau")
    shop = {}
    for m in re.finditer(r"(\w+)\s*=\s*\{\s*egg\s*=\s*\"(\w+)\"\s*,\s*base\s*=\s*([0-9.]+)\s*,\s*chance\s*=\s*([0-9.]+)\s*,"
                         r"\s*qty\s*=\s*\{\s*(\d+)\s*,\s*(\d+)\s*\}((?:\s*,\s*\w+\s*=\s*[0-9.]+)*)\s*,?\s*\}", tun):
        d = {"egg": m.group(2), "base": float(m.group(3)) if "." in m.group(3) else int(m.group(3)),
             "chance": float(m.group(4)), "qty": (int(m.group(5)), int(m.group(6))), "step": None, "stepsMax": None}
        for k, v in re.findall(r"(\w+)\s*=\s*([0-9.]+)", m.group(7) or ""):
            if k in ("step", "stepsMax"):
                d[k] = float(v) if k == "step" else int(float(v))
        shop[m.group(1)] = d
    if "WildWest" not in shop or "Modern" not in shop:
        raise SystemExit("Tuning.luau: SHOP.WildWest / SHOP.Modern not found")
    return shop


def baseline_tuning():
    T = copy.deepcopy(ES.T)
    T["SHOP"] = load_shop()
    T["LAND"] = list(LAND)
    T["THEME_PICK_COST"] = dict(PICK)
    T["THEME_HATCH"] = {th: E[th]["hatch"] for th in THEMES}
    T["THEME_FIRST"] = {th: E[th]["first"] for th in THEMES}
    T["THEME_WEIGHTS"] = {th: list(E[th]["weights"]) for th in THEMES}
    return T


def proposed_tuning():
    T = baseline_tuning()
    # see docs/THEMES_SIM.md "Proposal" for the reasoning of every number
    for key in ("WildWest", "Modern"):
        # 1,000 then +2,500 per earlier egg of that theme, at most 72 steps (181,000): about 20 min of income per egg
        T["SHOP"][key].update({"base": 1000, "chance": 0.5, "qty": (1, 2), "step": 2.5, "stepsMax": 72})
    T["LAND"] = [(0, LAND[0][1]), (30000, LAND[1][1]), (60000, LAND[2][1]), (120000, LAND[3][1]), (250000, LAND[4][1])]
    T["THEME_PICK_COST"] = {"Rare": 10, "Legendary": 25, "Mythic": 60, "Celestial": 120}
    T["INCOME_PER_MIN"] = dict(T["INCOME_PER_MIN"], Legendary=45, Mythic=65, Celestial=90)
    return T


TUNINGS = {"baseline": baseline_tuning, "proposed": proposed_tuning}


def apply_sets(T, sets):
    """--set name=value overrides for exploring (themed.base/step/stepsMax/chance, land=a,b,c,d, pick=r,l,m,c,
    income=l,m,c, hatch=s)."""
    for kv in sets or []:
        k, v = kv.split("=", 1)
        if k.startswith("themed."):
            f = k.split(".", 1)[1]
            for key in ("WildWest", "Modern"):
                T["SHOP"][key][f] = float(v) if f in ("step", "chance") else int(v)
        elif k == "land":
            prices = [int(x) for x in v.split(",")]
            T["LAND"] = [T["LAND"][0]] + [(p, T["LAND"][i + 1][1]) for i, p in enumerate(prices)]
        elif k == "pick":
            T["THEME_PICK_COST"] = dict(zip(("Rare", "Legendary", "Mythic", "Celestial"), (int(x) for x in v.split(","))))
        elif k == "income":
            for r, x in zip(("Legendary", "Mythic", "Celestial"), v.split(",")):
                T["INCOME_PER_MIN"][r] = int(x)
        elif k == "hatch":
            for th in THEMES:
                T["THEME_HATCH"][th] = int(v)
        else:
            raise SystemExit("unknown --set " + k)
    return T


def shop_price(T, fam, count):
    """Shop.price with the optional per-family step / stepsMax overrides (Shop.luau reads them when present)."""
    d = T["SHOP"][fam]
    step = d["step"] if d.get("step") is not None else T["PRICE_STEP"]
    smax = d["stepsMax"] if d.get("stepsMax") is not None else T["PRICE_STEPS_MAX"]
    n = min(max(0, int(count)), int(smax))
    raw = d["base"] * (1 + step * n)
    r = T["PRICE_ROUND_TO"]
    return max(int(math.floor(raw / r + 0.5) * r), int(r))


def lineup(T, idx):
    tt = {"SHOP": {f: {"egg": d["egg"], "base": d["base"], "chance": d["chance"], "qty": d["qty"]} for f, d in T["SHOP"].items()}}
    return SS.lineup(idx, tt)


# ----------------------------------------------------------------------------- city (grid with land bounds, stars, income)

def likes(b, other):
    if other["wildcard"] or b["wildcard"]:
        return True
    return other["family"] in FAMILY_LIKES[b["family"]]


NB = ((1, 0), (-1, 0), (0, 1), (0, -1))


class City:
    def __init__(self, T):
        self.T = T
        self.grid = {}            # (x, z) -> building id
        self.level = 1
        self.bounds = T["LAND"][0][1]
        self.milli = 0
        self.cell_milli = {}

    def cells(self):
        x0, x1, z0, z1 = self.bounds
        return [(x, z) for z in range(z0, z1 + 1) for x in range(x0, x1 + 1)]

    def free(self):
        return [c for c in self.cells() if c not in self.grid]

    def n_cells(self):
        x0, x1, z0, z1 = self.bounds
        return (x1 - x0 + 1) * (z1 - z0 + 1)

    def _liked(self, cell, b):
        n = 0
        for dx, dz in NB:
            o = self.grid.get((cell[0] + dx, cell[1] + dz))
            if o is not None and likes(b, B[o]):
                n += 1
        return n

    def _m(self, b, stars):
        return ES.lua_round(self.T["INCOME_PER_MIN"][b["rarity"]] * 1000 * (1 + self.T["INCOME_STAR_BONUS"] * min(stars, 3)))

    def _refresh(self, cells):
        for c in cells:
            old = self.cell_milli.pop(c, 0)
            self.milli -= old
            bid = self.grid.get(c)
            if bid is not None:
                m = self._m(B[bid], self._liked(c, B[bid]))
                self.cell_milli[c] = m
                self.milli += m

    def _around(self, c):
        return [c] + [(c[0] + dx, c[1] + dz) for dx, dz in NB]

    def gain(self, bid, c):
        b = B[bid]
        g = self._m(b, self._liked(c, b))
        for dx, dz in NB:
            n = (c[0] + dx, c[1] + dz)
            o = self.grid.get(n)
            if o is not None and likes(B[o], b):
                ob = B[o]
                k = self._liked(n, ob)
                if k < 3:
                    g += self._m(ob, k + 1) - self._m(ob, k)
        return g

    def place(self, bid, c):
        self.grid[c] = bid
        self._refresh(self._around(c))

    def remove(self, c):
        bid = self.grid.pop(c)
        self._refresh(self._around(c))
        return bid

    def best_cell(self, bid):
        best, bc = -1, None
        for c in self.free():
            g = self.gain(bid, c)
            if g > best:
                best, bc = g, c
        return bc

    def add(self, bid):
        """Place a new building; returns True when placed (False: stays in storage)."""
        c = self.best_cell(bid)
        if c is None:
            # plot full: replace the lowest-rarity placed building if the new one earns more
            worst = min(self.grid, key=lambda k: (RANK[B[self.grid[k]]["rarity"]], self.cell_milli.get(k, 0)))
            if self.T["INCOME_PER_MIN"][B[bid]["rarity"]] <= self.T["INCOME_PER_MIN"][B[self.grid[worst]]["rarity"]]:
                return False
            self.remove(worst)
            c = self.best_cell(bid)
        self.place(bid, c)
        return True


# ----------------------------------------------------------------------------- player

SCHEDULES = {
    "casual": [(19 * 3600, 15 * 60)],
    "regular": [(8 * 3600, 20 * 60), (18 * 3600, 20 * 60)],
    "long": [(10 * 3600, 90 * 60), (18 * 3600, 90 * 60)],
}
DAY = 86400
THIRD_CRADLE_PLAY = 40 * 60
LOAD_DELAY = 10
SAVE_FOR_LAND_MIN = 60
SNAP_PLAY = [30 * 60, 2 * 3600, 5 * 3600, 20 * 3600]
SNAP_DAYS = [1, 3, 7, 14, 30]
BLOCK_BUCKETS = [(0, 1800), (1800, 7200), (7200, 18000), (18000, 72000), (72000, 10 ** 9)]


class Player:
    def __init__(self, T, kind, seed, max_days):
        self.T, self.kind, self.max_days = T, kind, max_days
        self.rng = random.Random(seed)
        self.offset = random.Random(seed * 7919 + 1).randrange(0, 100000) * 300 + 1794441600
        self.city = City(T)
        self.p = {"coins": 0, "lifetimeCoins": 0, "incomeRemainder": 0, "incomeAt": 0, "items": []}
        self.t = 0
        self.play = 0
        self.online = False
        self.cradles = []                  # [egg, readyAt]
        self.unlocked = 2
        self.shelf = []                    # [egg, loadableAt]
        self.first_done = {}
        self.count = {f: 0 for f in T["SHOP"]}
        self.bought = {}
        self.window = None
        self.stock = {}
        self.owned = set()
        self.storage = 0
        self.stamps = {th: 0 for th in THEMES}
        self.spent = {"eggs_themed": 0, "eggs_classic": 0, "land": 0}
        self.ev = {}                       # milestone -> dict
        self.land_affordable = {}
        self.snap_play = {}
        self.snap_day = {}
        self.blocked = [0] * len(BLOCK_BUCKETS)
        self.online_in = [0] * len(BLOCK_BUCKETS)
        self.themed_hatched = 0
        self.picks = {"Mythic": 0, "Celestial": 0, "Legendary": 0, "Rare": 0}

    # bookkeeping ------------------------------------------------------------
    def mark(self, key, **extra):
        if key not in self.ev:
            d = {"play": self.play, "day": self.t // DAY + 1, "spent": sum(self.spent.values()),
                 "life": self.p["lifetimeCoins"]}
            d.update(extra)
            self.ev[key] = d

    def rate(self):
        return self.city.milli / 1000

    def snapshot(self):
        return {"coins": self.p["coins"], "rate": self.rate(), "land": self.city.level,
                "buildings": len(self.city.grid), "themed": self.themed_hatched,
                "distinct": len([b for b in self.owned if B[b]["theme"] != "classic"]), "life": self.p["lifetimeCoins"],
                "spent": dict(self.spent)}

    def advance(self, t2):
        """Move time to t2 (online). Accrues coins and books coin-blocked time."""
        if t2 <= self.t:
            return
        dt = t2 - self.t
        blocked = self.coin_blocked()
        bi = next(i for i, (a, b) in enumerate(BLOCK_BUCKETS) if a <= self.play < b)
        self.online_in[bi] += dt
        if blocked:
            self.blocked[bi] += dt
        before = self.play
        self.play += dt
        self.t = t2
        ES.accrue(self.p, self.t + 0.0, True, self.city.milli)
        for s in SNAP_PLAY:
            if before < s <= self.play and s not in self.snap_play:
                self.snap_play[s] = self.snapshot()
        if self.unlocked < 3 and self.play >= THIRD_CRADLE_PLAY:
            self.unlocked = 3

    # shop -------------------------------------------------------------------
    def roll_window(self):
        w = (self.t + self.offset) // 300
        if w != self.window:
            self.window = w
            self.stock = lineup(self.T, w)
            self.bought = {}

    def left(self, fam):
        s = self.stock.get(fam)
        return (s["qty"] if s else 0) - self.bought.get(fam, 0)

    def price(self, fam):
        return shop_price(self.T, fam, self.count[fam])

    def buy(self, fam):
        pr = self.price(fam)
        self.p["coins"] -= pr
        self.count[fam] += 1
        self.bought[fam] = self.bought.get(fam, 0) + 1
        egg = self.T["SHOP"][fam]["egg"]
        self.spent["eggs_themed" if egg in THEMES else "eggs_classic"] += pr
        self.shelf.append([egg, self.t + LOAD_DELAY])
        if egg in THEMES:
            self.mark("first_themed_bought")

    def theme_need(self):
        """Themes ordered by fewest distinct owned; complete themes dropped."""
        out = []
        for th in THEMES:
            have = len([b for b in THEME_IDS[th] if b in self.owned])
            if have < len(THEME_IDS[th]):
                out.append((have, th))
        return [th for _, th in sorted(out)]

    def next_land(self):
        if self.city.level < len(self.T["LAND"]):
            return self.T["LAND"][self.city.level][0]
        return None

    def wants_land(self):
        return self.next_land() is not None and len(self.city.free()) <= 2

    def wanted_prices(self):
        """Prices of the things the player wants right now and could buy if it had the coins."""
        out = []
        if self.wants_land():
            out.append(self.next_land())
        if len(self.shelf) < 6:
            for th in self.theme_need():
                fam = SHOP_KEY[th]
                if self.left(fam) > 0:
                    out.append(self.price(fam))
        return out

    def coin_blocked(self):
        ws = self.wanted_prices()
        return bool(ws) and all(self.p["coins"] < w for w in ws)

    def shop_loop(self):
        for lvl in range(self.city.level, len(self.T["LAND"])):
            if self.p["coins"] >= self.T["LAND"][lvl][0] and lvl not in self.land_affordable:
                self.land_affordable[lvl] = {"play": self.play, "day": self.t // DAY + 1}
        if self.wants_land():
            self.mark("need_land_%d" % (self.city.level + 1))
        while True:
            if self.wants_land() and self.p["coins"] >= self.next_land():
                pr = self.next_land()
                self.p["coins"] -= pr
                self.spent["land"] += pr
                self.city.level += 1
                self.city.bounds = self.T["LAND"][self.city.level - 1][1]
                self.mark("land_%d" % self.city.level)
                continue
            # saving for land: when the plot is (nearly) full and the next level costs at most SAVE_FOR_LAND_MIN minutes
            # of current income, the player stops buying eggs until it can pay for the land
            if self.wants_land() and self.city.milli > 0 and                     self.next_land() - self.p["coins"] <= SAVE_FOR_LAND_MIN * self.city.milli / 1000:
                return
            done = False
            room = len(self.city.free()) > 2
            classic_busy = any(E[c[0]]["theme"] == "classic" for c in self.cradles + self.shelf)
            # the "city cradle": while the plot has room, one cradle works on classic eggs (cheap, fast buildings);
            # also any cradle that would otherwise stay empty
            if len(self.shelf) < 6 and room and (not classic_busy or (len(self.cradles) < self.unlocked and not self.shelf)):
                for fam in CLASSIC_FAMS:
                    if self.left(fam) > 0 and self.p["coins"] >= self.price(fam):
                        self.buy(fam)
                        done = True
                        break
            if done:
                continue
            if len(self.shelf) < 6:
                for th in self.theme_need():
                    fam = SHOP_KEY[th]
                    if self.left(fam) > 0 and self.p["coins"] >= self.price(fam):
                        self.buy(fam)
                        done = True
                        break
            if not done:
                return

    # eggs -------------------------------------------------------------------
    def hatch_time(self, egg):
        e = E[egg]
        key = e["family"] or e["theme"]
        if egg in THEMES:
            return self.T["THEME_HATCH"][egg] if self.first_done.get(key) else self.T["THEME_FIRST"][egg]
        return e["hatch"] if self.first_done.get(key) else ES.C["FIRST_RANDOM_HATCH_SECONDS"]

    def load(self, leaving=False):
        while len(self.cradles) < self.unlocked:
            ready = [e for e in self.shelf if e[1] <= self.t or leaving]
            if not ready:
                return
            need = self.theme_need()
            themed = [e for e in ready if e[0] in THEMES]
            classic = [e for e in ready if e[0] not in THEMES]
            city_cradle = (not leaving and classic and len(self.city.free()) > 2
                           and not any(E[c[0]]["theme"] == "classic" for c in self.cradles))
            if city_cradle:
                classic.sort(key=lambda e: self.hatch_time(e[0]))
                e = classic[0]
            elif themed:
                themed.sort(key=lambda e: need.index(e[0]) if e[0] in need else 9)
                e = themed[0]
            else:
                ready.sort(key=lambda e: self.hatch_time(e[0]) * (-1 if leaving else 1))
                e = ready[0]
            self.shelf.remove(e)
            secs = self.hatch_time(e[0])
            self.first_done[E[e[0]]["family"] or E[e[0]]["theme"]] = True
            self.cradles.append([e[0], self.t + secs])

    def gain_building(self, bid, how):
        b = B[bid]
        if b["theme"] != "classic":
            was = bid in self.owned
            if how == "luck":
                self.stamps[b["theme"]] += 2 if was else 1
            # "first Legendary" = first Legendary-or-better (players think in "at least"); Celestial is the top
            for r in ("Legendary", "Mythic", "Celestial"):
                if RANK[b["rarity"]] >= RANK[r]:
                    self.mark("first_" + r.lower(), how=how)
        self.owned.add(bid)
        if not self.city.add(bid):
            self.storage += 1
        for th in THEMES:
            if all(x in self.owned for x in THEME_IDS[th]):
                self.mark("full_" + th)
        if all(x in self.owned for th in THEMES for x in THEME_IDS[th]):
            self.mark("full_both")
        if any(all(x in self.owned for x in THEME_IDS[th]) for th in THEMES):
            self.mark("full_one")

    def hatch(self):
        for slot in list(self.cradles):
            if slot[1] <= self.t:
                self.cradles.remove(slot)
                bid = roll(slot[0], self.rng.random())
                if slot[0] in THEMES:
                    self.themed_hatched += 1
                    self.mark("first_themed_hatched")
                self.gain_building(bid, "luck")

    def picks_loop(self):
        for th in THEMES:
            while True:
                missing = [b for b in THEME_IDS[th] if b not in self.owned]
                if not missing:
                    break
                target = max(missing, key=lambda b: (RANK[B[b]["rarity"]], -THEME_IDS[th].index(b)))
                cost = self.T["THEME_PICK_COST"][B[target]["rarity"]]
                if self.stamps[th] < cost:
                    break
                self.stamps[th] -= cost
                self.picks[B[target]["rarity"]] += 1
                self.gain_building(target, "pick")

    # loop -------------------------------------------------------------------
    def step_online(self):
        self.roll_window()
        self.hatch()
        self.picks_loop()
        self.load()
        self.shop_loop()
        self.load()

    def next_event(self, end):
        c = [end, ((self.t + self.offset) // 300 + 1) * 300 - self.offset]
        c += [s[1] for s in self.cradles if s[1] > self.t]
        c += [e[1] for e in self.shelf if e[1] > self.t]
        if self.city.milli > 0:
            for w in self.wanted_prices():
                need = w - self.p["coins"] - self.p["incomeRemainder"]
                if need > 0:
                    c.append(self.t + max(1, math.ceil(need * 60000 / self.city.milli - 1e-9)))
        return max(self.t + 1, min(x for x in c if x > self.t))

    def session(self, start, length, first):
        # load-time catch-up: offline income for the gap (Economy.accrue online = false)
        self.t = start
        ES.accrue(self.p, self.t + 0.0, False, self.city.milli)
        end = start + length
        if first:
            self.p["incomeAt"] = start
            self.advance(start + 15)
            self.owned.add("cozy_cottage")
            self.city.place("cozy_cottage", (3, 3))
            self.advance(start + 40)
            self.owned.add("oak_tree")
            self.city.place("oak_tree", (4, 3))
        while True:
            self.step_online()
            if self.t >= end:
                break
            self.advance(self.next_event(end))
        self.load(leaving=True)

    def run(self):
        first = True
        for day in range(self.max_days):
            for start, length in SCHEDULES[self.kind]:
                self.session(day * DAY + start, length, first)
                first = False
                if "full_both" in self.ev:
                    break
            d = day + 1
            if d in SNAP_DAYS:
                self.snap_day[d] = self.snapshot()
            if "full_both" in self.ev:
                break
        return self


# ----------------------------------------------------------------------------- reports

def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))]


def fmt_play(s):
    if s is None:
        return "--"
    h, m = divmod(int(s) // 60, 60)
    return "%d:%02d" % (h, m)


def fmt_k(v):
    if v is None:
        return "--"
    if v >= 10000:
        return "%.0fk" % (v / 1000)
    if v >= 1000:
        return "%.1fk" % (v / 1000)
    return "%d" % v


MILESTONES = [("first_themed_bought", "1st themed egg bought"), ("first_themed_hatched", "1st themed hatch"),
              ("first_legendary", "1st Legendary or better"), ("first_mythic", "1st Mythic or better"), ("first_celestial", "1st Celestial"),
              ("full_one", "one theme complete"), ("full_both", "both themes complete")]


def run_all(T, kinds, runs, seed, max_days):
    out = {}
    for kind in kinds:
        out[kind] = [Player(T, kind, seed + 1000 * i + {"casual": 1, "regular": 2, "long": 3}[kind], max_days[kind]).run() for i in range(runs)]
    return out


def milestone_table(res, kinds):
    print("| player | milestone | reached | play time median / p90 (h:mm) | day median / p90 | coins spent by then (median) | by stamp pick |")
    print("|---|---|---|---|---|---|---|")
    for kind in kinds:
        ps = res[kind]
        for key, label in MILESTONES:
            hits = [p.ev[key] for p in ps if key in p.ev]
            n = len(ps)
            if not hits:
                print("| %s | %s | 0%% | -- | -- | -- | -- |" % (kind, label))
                continue
            # unreached runs count as +infinity for the percentiles
            inf = 10 ** 12
            plays = [h["play"] for h in hits] + [inf] * (n - len(hits))
            days = [h["day"] for h in hits] + [inf] * (n - len(hits))
            spent = statistics.median(h["spent"] for h in hits)
            how = [h.get("how") for h in hits if h.get("how")]
            pick = ("%d%%" % round(100 * how.count("pick") / len(how))) if how else ""

            def f(v, fn):
                return ">" if v >= inf else fn(v)
            print("| %s | %s | %d%% | %s / %s | %s / %s | %s | %s |" % (
                kind, label, round(100 * len(hits) / n), f(pct(plays, 0.5), fmt_play), f(pct(plays, 0.9), fmt_play),
                f(pct(days, 0.5), str), f(pct(days, 0.9), str), fmt_k(spent), pick))


def wallet_table(res, kinds):
    print("| player | at | reached | wallet median | income/min median | wallet = minutes of income | land level | buildings placed | themed hatched | coins spent eggs/land (median) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for kind in kinds:
        ps = res[kind]
        rows = [("play %s" % fmt_play(s), [p.snap_play.get(s) for p in ps]) for s in SNAP_PLAY]
        rows += [("end of day %d" % d, [p.snap_day.get(d) for p in ps]) for d in SNAP_DAYS]
        for label, snaps in rows:
            snaps = [s for s in snaps if s]
            if not snaps:
                continue
            med = lambda k: statistics.median(s[k] for s in snaps)  # noqa: E731
            mins = statistics.median(s["coins"] / s["rate"] if s["rate"] > 0 else 0 for s in snaps)
            se = statistics.median(s["spent"]["eggs_themed"] + s["spent"]["eggs_classic"] for s in snaps)
            sl = statistics.median(s["spent"]["land"] for s in snaps)
            print("| %s | %s | %d%% | %s | %.0f | %.0f | %.0f | %.0f | %.0f | %s / %s |" % (
                kind, label, round(100 * len(snaps) / len(ps)), fmt_k(med("coins")), med("rate"), mins, med("land"),
                med("buildings"), med("themed"), fmt_k(se), fmt_k(sl)))


def blocked_table(res, kinds):
    print("| player | " + " | ".join("play %s-%s" % (fmt_play(a), fmt_play(b) if b < 10 ** 8 else "end") for a, b in BLOCK_BUCKETS) + " |")
    print("|---|" + "---|" * len(BLOCK_BUCKETS))
    for kind in kinds:
        ps = res[kind]
        cells = []
        for i in range(len(BLOCK_BUCKETS)):
            on = sum(p.online_in[i] for p in ps)
            bl = sum(p.blocked[i] for p in ps)
            cells.append("--" if on == 0 else "%.0f%%" % (100 * bl / on))
        print("| %s | %s |" % (kind, " | ".join(cells)))


def land_table(res, kinds, T):
    print("| player | level (price) | plot full (needs it): play median | bought: play median (h:mm) / day median | wait full -> bought (median) | coins first >= price: play median | reached |")
    print("|---|---|---|---|---|---|---|")
    for kind in kinds:
        ps = res[kind]
        for lvl in range(2, len(T["LAND"]) + 1):
            hits = [p.ev["land_%d" % lvl] for p in ps if "land_%d" % lvl in p.ev]
            aff = [p.land_affordable[lvl - 1]["play"] for p in ps if (lvl - 1) in p.land_affordable]
            need = [p.ev["need_land_%d" % lvl]["play"] for p in ps if "need_land_%d" % lvl in p.ev]
            waits = [p.ev["land_%d" % lvl]["play"] - p.ev["need_land_%d" % lvl]["play"] for p in ps
                     if "land_%d" % lvl in p.ev and "need_land_%d" % lvl in p.ev]
            med = lambda xs: fmt_play(statistics.median(xs)) if xs else "--"  # noqa: E731
            print("| %s | %d (%s) | %s | %s | %s | %s | %d%% |" % (
                kind, lvl, fmt_k(T["LAND"][lvl - 1][0]), med(need),
                ("%s / %d" % (med([h["play"] for h in hits]), statistics.median(h["day"] for h in hits))) if hits else "--",
                med(waits), med(aff), round(100 * len(hits) / len(ps))))


def report(name, T, args):
    kinds = ("casual", "regular", "long")
    max_days = {"casual": args.days_casual, "regular": args.days_casual // 2, "long": 60}
    res = run_all(T, kinds, args.runs, args.seed, max_days)
    print("### %s tuning (SIMULATION, %d runs per player type, seed %d)" % (name, args.runs, args.seed))
    print()
    sh = {k: T["SHOP"][k] for k in ("WildWest", "Modern")}
    print("Themed shop: " + "; ".join("%s base %d chance %.2f qty %s step %s cap %s steps (top price %d)" % (
        k, d["base"], d["chance"], "-".join(map(str, d["qty"])), d["step"] if d.get("step") is not None else T["PRICE_STEP"],
        d["stepsMax"] if d.get("stepsMax") is not None else int(T["PRICE_STEPS_MAX"]), shop_price(T, k, 10 ** 6)) for k, d in sh.items()))
    print("Land: " + " / ".join(fmt_k(p) for p, _ in T["LAND"][1:]) + "; picks: " + ", ".join(
        "%s %d" % kv for kv in T["THEME_PICK_COST"].items()) + "; income Legendary/Mythic/Celestial: %d / %d / %d; themed hatch %d s (first %d s)" % (
        T["INCOME_PER_MIN"]["Legendary"], T["INCOME_PER_MIN"]["Mythic"], T["INCOME_PER_MIN"]["Celestial"],
        T["THEME_HATCH"]["wildwest"], T["THEME_FIRST"]["wildwest"]))
    print("Max days simulated: casual %d, regular %d, long %d (unreached = '>' in the percentiles)." % (
        max_days["casual"], max_days["regular"], max_days["long"]))
    print()
    print("#### Milestones")
    print()
    milestone_table(res, kinds)
    print()
    print("#### Wallet and income")
    print()
    wallet_table(res, kinds)
    print()
    print("#### Share of online time the player is waiting for COINS (wants an in-stock themed egg or the next land, cannot afford it)")
    print()
    blocked_table(res, kinds)
    print()
    print("#### Land")
    print()
    land_table(res, kinds, T)
    print()
    picks = {k: sum(sum(p.picks.values()) for p in res[k]) / len(res[k]) for k in kinds}
    eggs = {k: statistics.median(p.themed_hatched for p in res[k]) for k in kinds}
    print("Themed eggs hatched until the run ended (median): " + ", ".join("%s %.0f" % kv for kv in eggs.items())
          + "; stamp picks per run (mean): " + ", ".join("%s %.1f" % kv for kv in picks.items()))
    print()
    return res


ABLATIONS = [
    ("baseline (Tuning today)", "baseline", []),
    ("+ themed ladder only (1000, +2500, 72 steps)", "baseline",
     ["themed.base=1000", "themed.step=2.5", "themed.stepsMax=72"]),
    ("+ ladder + land 30k/60k/120k/250k", "baseline",
     ["themed.base=1000", "themed.step=2.5", "themed.stepsMax=72", "land=30000,60000,120000,250000"]),
    ("+ ladder + land + picks 10/25/60/120", "baseline",
     ["themed.base=1000", "themed.step=2.5", "themed.stepsMax=72", "land=30000,60000,120000,250000", "pick=10,25,60,120"]),
    ("proposed (all, income 45/65/90)", "proposed", []),
    ("proposed but income 55/100/180", "proposed", ["income=55,100,180"]),
    ("proposed with hatch 1800 s", "proposed", ["hatch=1800"]),
]


def ablation(args):
    kinds = ("casual", "regular", "long")
    max_days = {"casual": args.days_casual, "regular": args.days_casual // 2, "long": 60}
    print("| variant | player | both themes: day median / p90 | 1st Celestial: day median | coin-waiting 0:30-2:00 / 2-5 h / 5-20 h | wallet in minutes of income, day 7 / day 30 | wallet at cap (999,999) day 30 |")
    print("|---|---|---|---|---|---|---|")
    for label, base, sets in ABLATIONS:
        T = apply_sets(TUNINGS[base](), sets)
        res = run_all(T, kinds, args.runs, args.seed, max_days)
        for kind in kinds:
            ps = res[kind]
            inf = 10 ** 9
            both = [p.ev["full_both"]["day"] if "full_both" in p.ev else inf for p in ps]
            cel = [p.ev["first_celestial"]["day"] if "first_celestial" in p.ev else inf for p in ps]
            sh = []
            for i in (1, 2, 3):
                on = sum(p.online_in[i] for p in ps)
                sh.append("--" if on == 0 else "%.0f%%" % (100 * sum(p.blocked[i] for p in ps) / on))
            wm = []
            for d in (7, 30):
                sn = [p.snap_day[d] for p in ps if d in p.snap_day]
                wm.append("%.0f" % statistics.median(x["coins"] / x["rate"] for x in sn) if sn else "--")
            capped = [p.snap_day[30]["coins"] >= 999000 for p in ps if 30 in p.snap_day]
            f = lambda v: ">" if v >= inf else str(v)  # noqa: E731
            print("| %s | %s | %s / %s | %s | %s | %s | %s |" % (
                label, kind, f(pct(both, 0.5)), f(pct(both, 0.9)), f(pct(cel, 0.5)), " / ".join(sh), " / ".join(wm),
                ("%d%%" % round(100 * sum(capped) / len(capped))) if capped else "--"))


def stamp_vs_luck(T):
    """Expected themed eggs of ONE theme to get one specific building by luck vs by the stamp pick (closed form)."""
    print("| rarity | chance per egg (one building) | eggs by luck: median / p90 | stamps per pick | eggs to earn the pick (~1.9 stamps/egg) |")
    print("|---|---|---|---|---|")
    w = T["THEME_WEIGHTS"]["wildwest"]
    tot = sum(x for _, x in w)
    for r in ("Rare", "Legendary", "Mythic", "Celestial"):
        p = next(x for b, x in w if B[b]["rarity"] == r) / tot
        med = math.log(0.5) / math.log(1 - p)
        p90 = math.log(0.1) / math.log(1 - p)
        cost = T["THEME_PICK_COST"][r]
        print("| %s | %.2f%% | %.0f / %.0f | %d | %.0f |" % (r, 100 * p, med, p90, cost, cost / 1.9))


# ----------------------------------------------------------------------------- --check (CatalogSpec mirror)

def check():
    print("catalog: %d buildings; themed %d" % (len(B), len([b for b in B.values() if b["theme"] != "classic"])))
    for th in THEMES:
        for r in ("Rare", "Legendary", "Mythic", "Celestial"):
            ids = [b for b in THEME_IDS[th] if B[b]["rarity"] == r]
            print(" ", th, r, ids)
    for egg in ("sprout", "cozy", "market", "wildwest", "modern"):
        w = E[egg]["weights"]
        print("egg %s total %d odds %s sum %.10f" % (egg, sum(x for _, x in w), [(b, o) for b, o in odds(egg)],
                                                     sum(o for _, o in odds(egg))))
    # deterministic rolls with the spec's LCG (seed 12345 + k), 200,000 per egg
    for k, egg in enumerate(("sprout", "cozy", "market", "wildwest", "modern")):
        nxt = lcg(12345 + k)
        counts = {}
        for _ in range(200000):
            b = roll(egg, nxt())
            counts[b] = counts.get(b, 0) + 1
        themes = {B[b]["theme"] for b in counts}
        worst = max(abs(counts.get(b, 0) / 200000 * 100 - o) for b, o in odds(egg))
        print("rolls %s seed %d: %s themes %s max |obs-odds| %.3f pp" % (egg, 12345 + k, [counts.get(b, 0) for b, _ in E[egg]["weights"]],
                                                                        sorted(themes), worst))
    # band edges: the last r that rolls each building and the first r of the next band
    for egg in ("wildwest", "modern"):
        w = E[egg]["weights"]
        tot = sum(x for _, x in w)
        acc = 0
        edges = []
        for b, x in w:
            acc += x
            edges.append((b, acc / tot))
        print("edges", egg, edges)
    print("roll(wildwest, 0.9999999)", roll("wildwest", 0.9999999), "roll(modern, 0)", roll("modern", 0),
          "roll(wildwest, nan)", roll("wildwest", float("nan")), "roll(modern, 1.5)", roll("modern", 1.5))
    print("pick costs", PICK, "land", LAND)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=120)
    ap.add_argument("--seed", type=int, default=20261112)
    ap.add_argument("--days-casual", type=int, default=240)
    ap.add_argument("--only", choices=list(TUNINGS))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--ablation", action="store_true", help="compact table: each proposal change on its own")
    ap.add_argument("--set", action="append", help="override, e.g. themed.step=1.0 (exploration only)")
    args = ap.parse_args()
    if args.check:
        check()
        return
    if args.ablation:
        ablation(args)
        return
    print("## Themes pass simulation (SIMULATION: tools/themes_sim.py, not measured play data)")
    print()
    for name in ([args.only] if args.only else list(TUNINGS)):
        T = apply_sets(TUNINGS[name](), args.set)
        print("#### Luck vs stamp pick, one theme (%s, closed form)" % name)
        print()
        stamp_vs_luck(T)
        print()
        report(name, T, args)


if __name__ == "__main__":
    main()
