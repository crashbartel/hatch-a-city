"""Hatch a City M13: fast economy with rebirths (worker S01). Standard library only, Python 3.

Reads the live catalogue (Buildings.luau: theme / family / rarity; Eggs.luau: hatch weights; Tuning.luau: land bounds)
and takes every FITTED number from the FIT dict below. After the game's Tuning carries the fitted values, set
USE_SOURCE = True and the shop rows, hatch times, theme factors, fees, land prices and tutorial rewards are read from
the source instead (field names: see read_source()).

Commands (from the project root):
  python tools/m13_fast_sim.py selfcheck          stock hash + price rule == the source on known values
  python tools/m13_fast_sim.py table              table 1: the fitted table (no simulation)
  python tools/m13_fast_sim.py results [runs]     table 2: casual / slow / brisk, 70 min
  python tools/m13_fast_sim.py targets [runs]     table 4: targets met / missed
  python tools/m13_fast_sim.py sessions [runs]    three 10-min casual sessions, gaps 2 h and 20 h
  python tools/m13_fast_sim.py all [runs]         everything (default 2000 runs)
"""
import math
import os
import random
import re
import sys
from multiprocessing import Pool

ROOT = os.environ.get("HAC_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # HAC_ROOT: a lane
USE_SOURCE = False  # flip to True once src/shared/Tuning.luau / Eggs.luau carry the fitted values

# ===================================================================================================== FITTED VALUES
# rows: base price, price step, stepsMax, per-window quantity per player (lo, hi), hatch s, first-of-theme hatch s,
# theme factor (income x), tier = rebirths needed to unlock. Every row is always in stock (chance 1.0).
FIT = {
    "rows": {
        "Suburban":     dict(base=20,         step=0.10, smax=10, qty=(8, 10), hatch=10,  first=5,  factor=1,       tier=0),
        "Contemporary": dict(base=250,        step=0.10, smax=10, qty=(5, 6),  hatch=20,  first=10, factor=16,      tier=0),
        "Cyberpunk":    dict(base=2000,       step=0.10, smax=10, qty=(5, 6),  hatch=30,  first=15, factor=45,      tier=1),
        "Victorian":    dict(base=30000,      step=0.10, smax=10, qty=(4, 6),  hatch=45,  first=20, factor=1000,    tier=1),
        "ArtDeco":      dict(base=250000,     step=0.10, smax=10, qty=(4, 5),  hatch=60,  first=30, factor=2500,    tier=2),
        "Medieval":     dict(base=10000000,   step=0.10, smax=10, qty=(3, 4),  hatch=90,  first=45, factor=250000,  tier=2),
        "Japanese":     dict(base=100000000,  step=0.10, smax=10, qty=(3, 4),  hatch=120, first=60, factor=600000,  tier=3),
        "Industrial":   dict(base=5000000000, step=0.10, smax=10, qty=(2, 3),  hatch=150, first=60, factor=9000000, tier=3),
    },
    # themes not sold: tied to a ladder neighbour (a row name) or a number
    "factor_other": dict(garden=1, cottage=1, marketstreet=1, christmas="Contemporary", storybook="Contemporary",
                         seaside="Contemporary", modern="Contemporary", wildwest="Cyberpunk"),
    "fees": [7000, 800000, 2000000000, 250000000000],  # rebirth 1..4 (4 provisional)
    "land": [0, 300000, 1000000, 2500000, 5000000],  # level 1..5
    "tutorial": dict(cottage=50, bakery=50, first_egg=100),
}
# ===================================================================================================== MODEL (not fitted)
TRIP = 12.0  # s each way (lead, MEASURED: 4.2-16.9 s walk; Visit button)
PLAYERS = dict(casual=4.0, slow=8.0, brisk=2.5)  # s per UI action (lead)
REVEAL = dict(Common=1.5, Uncommon=1.5, Rare=2.1, Legendary=4.0, Mythic=5.4, Celestial=6.0)  # s (lead)
TARGET_LEN = [10, 20, 40, 80]  # min, run k target length (lead; run 4 = 2 x run 3, provisional)
SAVE_MIN = 1.0  # ASSUMED: stop buying once the fee is <= 1 min of income away
SHOP_WAIT = 15.0  # ASSUMED: wait up to 15 s for the best row instead of buying a cheaper one
WAIT_NEW = 60.0  # ASSUMED: ... and up to 60 s for a row never bought before (the newly unlocked egg)
SHOP_WAIT_VISIT = 60.0  # ASSUMED: at most 60 s of waiting at the counter per visit
HORIZON = 5400  # s simulated (90 min, so rebirth 3 near 70 min is seen); stalls are counted in the first 70 min
LAND_RESERVE_MIN = 3.0  # ASSUMED: save for land (<= 8 free cells) only while it costs <= 3 min of income
GOAL_AFTER = 120  # ASSUMED: an ordinary goal is done 120 s after it appears
ROWS = ["Suburban", "Contemporary", "Cyberpunk", "Victorian", "ArtDeco", "Medieval", "Japanese", "Industrial"]
EGG_OF = dict(Suburban="suburban", Contemporary="contemporary", Cyberpunk="cyberpunk", Victorian="victorian",
              ArtDeco="artdeco", Medieval="medieval", Japanese="japanese", Industrial="industrial")
DECOR = {"oak_tree", "flower_garden", "lily_pond", "topiary_arch", "rainbow_fountain", "st_wishing_well",
         "st_hedge_maze", "ss_tide_pool_park", "ss_kite_dunes"}  # lead: give and get no Likes
FAMILY_LIKES = {"Home": {"Green", "Shop"}, "Green": {"Home"}, "Shop": {"Home"}}  # Buildings.luau:123-127
STAR_BONUS, MAX_STARS, SHELF_CAP = 0.20, 3, 6  # Tuning.luau:6, Config.luau:71, 78
XP_FIRST = {"Common": 10, "Uncommon": 15, "Rare": 25, "Legendary": 40, "Mythic": 60, "Celestial": 100}  # CityLevel:36
XP_TIER = {"Common": 20, "Uncommon": 30, "Rare": 40, "Legendary": 60, "Mythic": 90, "Celestial": 140}  # CityLevel:41
XP_PEAK, XP_LAND = 10, 25  # CityLevel.luau:38-39
LEVELS = [0, 40, 130, 230, 350, 500, 680, 890, 1130, 1400, 1700, 2030, 2390, 2780, 3200]  # CityLevel.luau:47
WINDOW = 300  # Tuning.luau:13
WISH_REFILL = 1800  # Config.luau:89
OFFLINE_RATE, OFFLINE_CAP, OFFLINE_GRACE = 0.25, 4 * 3600, 60  # Tuning.luau:8-10
CLASSIC = {"garden", "cottage", "marketstreet"}


def _src(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()


# ===================================================================================================== catalogue (READ)
def load_catalog():
    T = _src("src/shared/Tuning.luau")
    income = {k: int(v) for k, v in re.findall(r"(\w+) = (\d+)", re.search(r"INCOME_PER_MIN = \{([^}]*)\}", T)[1])}
    bounds = [tuple(int(v) for v in b.split(",")) for _, b in
              re.findall(r"\{ price = (\d+), bounds = \{ ([-\d, ]+) \} \}", T)]  # Tuning.luau:37-43
    B = _src("src/shared/Buildings.luau")
    ct = {"Green": "garden", "Home": "cottage", "Shop": "marketstreet"}
    bld = {}
    for m in re.finditer(r"\{ \"(\w+)\", \"[^\"]+\", \"(Home|Green|Shop)\", \"(\w+)\" \}", B):
        bld[m[1]] = (ct[m[2]], m[2], m[3])
    for m in re.finditer(r"\{ \"(\w+)\", \"[^\"]+\", \"(\w+)\", \"(Home|Green|Shop)\", \"(\w+)\", \"[^\"]*\" \}", B):
        bld[m[1]] = (m[2], m[3], m[4])
    E = _src("src/shared/Eggs.luau")
    eggs = {}
    for m in re.finditer(r"\{\s*id = \"(\w+)\",\s*theme = \"(\w+)\",(.*?)\n\t\},", E, re.S):
        body = m[3]
        eggs[m[1]] = dict(theme=m[2], hatch=int(re.search(r"hatchSeconds = (\d+)", body)[1]),
                          first=int(re.search(r"firstHatchSeconds = (\d+)", body)[1]),
                          weights=[(i, int(w)) for i, w in re.findall(r"\{ id = \"(\w+)\", weight = (\d+) \}", body)])
    return income, bounds, bld, eggs, T


INCOME, LAND_BOUNDS, BLD, EGGS, TUNING_SRC = load_catalog()
TIER_SIZE = {}
for _b, (_th, _f, _r) in BLD.items():
    _k = ("classic" if _th in CLASSIC else _th, _r)
    TIER_SIZE[_k] = TIER_SIZE.get(_k, 0) + 1


def read_source():
    """The FIT dict rebuilt from the source (USE_SOURCE = True). Expected Tuning fields (not there yet):
    SHOP rows with `unlock = n` (rebirths needed); THEME_FACTOR = { suburban = 1, ... }; REBIRTH_FEES = { F1, F2, ... };
    LAND prices (existing); TUTORIAL_REWARD = { cottage = n, bakery = n, firstEgg = n }. Hatch times from Eggs.luau."""
    T = TUNING_SRC
    fit = {"rows": {}, "factor_other": {}}
    tf = re.search(r"THEME_FACTOR = \{([^}]*)\}", T)
    fees = re.search(r"REBIRTH_FEES = \{([^}]*)\}", T)
    tut = re.search(r"TUTORIAL_REWARD = \{([^}]*)\}", T)
    if not (tf and fees and tut):
        raise SystemExit("USE_SOURCE: Tuning.luau lacks THEME_FACTOR / REBIRTH_FEES / TUTORIAL_REWARD")
    factor = {k: float(v) for k, v in re.findall(r"(\w+) = ([\d.]+)", tf[1])}
    for r in ROWS:
        m = re.search(r"\b" + r + r" = \{([^}]*\{[^}]*\}[^}]*)\}", T)
        if not m or "unlock" not in m[1]:
            raise SystemExit("USE_SOURCE: Tuning.SHOP." + r + " lacks unlock")
        row = m[1]
        g = lambda f: re.search(f + r" = ([\d.]+)", row)[1]
        q = re.search(r"qty = \{ (\d+), (\d+) \}", row)
        e = EGGS[EGG_OF[r]]
        fit["rows"][r] = dict(base=float(g("base")), step=float(g("step")), smax=int(g("stepsMax")),
                              qty=(int(q[1]), int(q[2])), hatch=e["hatch"], first=e["first"],
                              factor=factor[EGG_OF[r]], tier=int(g("unlock")))
    for th, v in factor.items():
        fit["factor_other"][th] = v
    fit["fees"] = [float(v) for v in re.findall(r"[\d.]+", fees[1])]
    fit["land"] = [int(p) for p, _ in re.findall(r"\{ price = (\d+), bounds = \{ ([-\d, ]+) \} \}", T)]
    tv = dict(re.findall(r"(\w+) = (\d+)", tut[1]))
    fit["tutorial"] = dict(cottage=int(tv["cottage"]), bakery=int(tv["bakery"]), first_egg=int(tv["firstEgg"]))
    return fit


# ===================================================================================================== shop (Shop.luau)
TWO32, TWO16 = 4294967296, 65536
SEED, M1, M2 = 0x2545F491, 0x85EBCA6B, 0xC2B2AE35
SALT_PRESENCE, SALT_QTY = 0x68E31DA4, 0xB5297A4D


def mul32(a, b):  # Shop.luau:81-85 (copied from tools/shop_sim.py)
    bl = b % TWO16
    bh = (b - bl) // TWO16
    return ((a * bh) % TWO16 * TWO16 + a * bl) % TWO32


def fmix32(h):  # Shop.luau:87-94
    h ^= h >> 16
    h = mul32(h, M1)
    h ^= h >> 13
    h = mul32(h, M2)
    h ^= h >> 16
    return h


def name_hash(s):  # Shop.luau:96-102
    h = 0
    for b in s.encode("utf-8"):
        h = (h * 31 + b) % TWO32
    return h


def hash32(idx, family, salt):  # Shop.luau:104-109
    return fmix32(fmix32(fmix32(SEED ^ (idx % TWO32)) ^ name_hash(family)) ^ salt)


def lineup(idx, rows):  # Shop.luau:329-345 with chance 1.0 on every row: always present, qty from the hash
    out = {}
    for f in ROWS:
        d = rows[f]
        if f == "Suburban" or hash32(idx, f, SALT_PRESENCE) < d.get("chance", 1.0) * TWO32:
            lo, hi = d["qty"]
            out[f] = lo + hash32(idx, f, SALT_QTY) % (hi - lo + 1)
    return out


def price(d, count):  # Shop.luau:355-366: base x (1 + step x min(count, stepsMax)), nearest 5, at least 5
    n = min(count, d["smax"])
    return max(5, math.floor(d["base"] * (1 + d["step"] * n) / 5 + 0.5) * 5)


# ===================================================================================================== model
_MODEL = {}


def model(fit):
    key = repr(fit)
    if key in _MODEL:
        return _MODEL[key]
    rows = fit["rows"]
    factor = {EGGS[EGG_OF[r]]["theme"]: rows[r]["factor"] for r in ROWS}
    for th, v in fit["factor_other"].items():
        factor[th] = rows[v]["factor"] if isinstance(v, str) else v
    info = {}
    for b, (th, fam, rar) in BLD.items():
        wild = th in CLASSIC and rar == "Rare"
        info[b] = (b, fam, INCOME[rar] * factor.get(th, 1), b in DECOR, {"Home", "Green", "Shop"} if wild else
                   FAMILY_LIKES[fam], wild, ("classic" if th in CLASSIC else th, rar), rar, th)
    eggs = {}
    for r in ROWS:
        e = EGGS[EGG_OF[r]]
        tot = sum(w for _, w in e["weights"])
        cum, acc, dist = [], 0, []
        for b, w in e["weights"]:
            acc += w
            cum.append((acc / tot, info[b]))
            dist.append((w / tot, info[b][2]))
        eggs[r] = dict(theme=e["theme"], cum=cum, dist=dist, E=sum(p * v for p, v in dist))
    M = dict(fit=fit, rows=rows, info=info, eggs=eggs, fees=fit["fees"], land=fit["land"], tut=fit["tutorial"])
    _MODEL[key] = M
    return M


def likes(a, b):
    if a[3] or b[3]:
        return False
    return b[5] or b[1] in a[4]


def nbrs(c):
    x, z = c
    return ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))


class Sim:
    def __init__(self, M, A, seed, horizon, sessions, variant):
        self.M, self.A, self.variant = M, A, variant
        self.rows, self.eggs, self.info = M["rows"], M["eggs"], M["info"]
        self.rng = random.Random(seed)
        self.w0 = self.rng.randrange(0, 2 ** 31)
        self.phase = self.rng.random() * WINDOW
        self.lu = {}
        self.t = 0.0  # absolute time
        self.ot = 0.0  # online time
        self.horizon = horizon
        self.sessions = sessions  # [(online seconds, gap after)]
        self.si, self.sess_end = 0, sessions[0][0]
        self.coins, self.rate = 0.0, 0.0
        self.grid, self.cells, self.land_lv = {}, set(), 1
        self.add_land(1)
        self.nests = [(None, 0.0, "cozy_cottage"), (None, 25.0, "corner_bakery")]  # lead: cottage 0 s, bakery 25 s
        self.shelf, self.storage = [], []
        self.counts = {r: 0 for r in ROWS}
        self.bought, self.bought_win = {}, None
        self.first_done, self.hatched_themes = set(), set()
        self.xp, self.level, self.peak, self.distinct, self.tiers = 0, 1, 0, set(), set()
        self.rebirths, self.run_start, self.r_deadline = 0, 0.0, None
        self.goal_pay = []
        self.stall_cur, self.stall_from = 0.0, 0.0
        self.marks = [60 * m for m in range(1, 91)] + [180]
        self.marks = sorted(set(self.marks))
        self.mi = 0
        self.o = dict(marks={}, hatched=0, hatched_bought=0, fifth=None, reb=[], first_buy={}, aff={}, lvl={},
                      land={}, plot64=None, stall_max=0.0, stall_at=None, buys=0, sess=[], unlock_t={0: 0.0})

    # ---------------------------------------------------------------- helpers
    def add_land(self, lv):
        x0, x1, z0, z1 = LAND_BOUNDS[lv - 1]
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                self.cells.add((x, z))

    def win(self):
        return self.w0 + int((self.phase + self.t) // WINDOW)

    def lineup(self):
        i = self.win()
        if i not in self.lu:
            self.lu[i] = lineup(i, self.rows)
        if self.bought_win != i:
            self.bought, self.bought_win = {}, i
        return self.lu[i]

    def unlocked(self, r):
        return self.rows[r]["tier"] <= self.rebirths

    def fee(self):
        f = self.M["fees"]
        return f[self.rebirths] if self.rebirths < len(f) else math.inf

    def pending(self):
        return len(self.shelf) + len(self.storage) + sum(1 for n in self.nests if n is not None)

    def free(self):
        return len(self.cells) - len(self.grid)

    def credit(self, a):
        self.coins += a

    def own(self, rec):
        return rec[0][2] * (1 + STAR_BONUS * min(MAX_STARS, rec[1]))

    def stalled(self):
        if any(n is not None and n[1] <= self.t for n in self.nests):
            return False
        lu = self.lineup()
        for r, q in lu.items():
            if self.unlocked(r) and self.bought.get(r, 0) < q and price(self.rows[r], self.counts[r]) <= self.coins:
                return False
        return True

    def advance(self, dur):
        if dur <= 0:
            return
        if self.ot < 4200 and self.stalled():
            if self.stall_cur == 0:
                self.stall_from = self.ot
            self.stall_cur += dur
            if self.stall_cur > self.o["stall_max"]:
                self.o["stall_max"], self.o["stall_at"] = self.stall_cur, self.stall_from
        else:
            self.stall_cur = 0.0
        for r in ROWS:  # first time each unlocked row is affordable
            if r not in self.o["aff"] and self.unlocked(r) and self.coins >= price(self.rows[r], self.counts[r]):
                self.o["aff"][r] = self.t
        end = self.ot + dur
        while self.mi < len(self.marks) and self.marks[self.mi] <= end:
            m = self.marks[self.mi]
            self.o["marks"][m] = (self.coins + self.rate * (m - self.ot) / 60, self.rate, len(self.grid),
                                  self.o["hatched_bought"], self.o["hatched"], self.rebirths)
            self.mi += 1
        self.coins += self.rate * dur / 60
        self.t += dur
        self.ot = end
        while self.goal_pay and self.goal_pay[0] <= self.t:
            self.goal_pay.pop(0)
            self.credit(max(20.0, 2 * self.rate))  # lead: max(20, 2 min of income)

    # ---------------------------------------------------------------- grid
    def delta(self, c, bi):
        cnt, d = 0, 0.0
        for n in nbrs(c):
            r = self.grid.get(n)
            if r:
                if likes(bi, r[0]):
                    cnt += 1
                if likes(r[0], bi) and r[1] < MAX_STARS:
                    d += r[0][2] * STAR_BONUS
        return d + bi[2] * (1 + STAR_BONUS * min(MAX_STARS, cnt))

    def put(self, c, bi):
        rec = [bi, 0]
        for n in nbrs(c):
            r = self.grid.get(n)
            if r:
                if likes(bi, r[0]):
                    rec[1] += 1
                if likes(r[0], bi):
                    b0 = self.own(r)
                    r[1] += 1
                    self.rate += self.own(r) - b0
        self.grid[c] = rec
        self.rate += self.own(rec)

    def remove(self, c):
        rec = self.grid.pop(c)
        self.rate -= self.own(rec)
        for n in nbrs(c):
            r = self.grid.get(n)
            if r and likes(r[0], rec[0]):
                b0 = self.own(r)
                r[1] -= 1
                self.rate += self.own(r) - b0

    def level_up(self):
        lv = self.level
        while lv < len(LEVELS) and self.xp >= LEVELS[lv]:
            lv += 1
        if lv > self.level:
            for L in (2, 4, 7):
                if self.level < L <= lv:
                    self.o["lvl"][L] = self.ot
            self.level = lv
            want = 2 + (lv >= 2) + (lv >= 4) + (lv >= 7)  # CityLevel.luau:63
            while len(self.nests) < want:
                self.nests.append(None)

    def placed_xp(self, bi):  # CityLevel.onPlaced
        if bi[0] not in self.distinct:
            self.distinct.add(bi[0])
            self.xp += XP_FIRST[bi[7]]
            tk = bi[6]
            if tk not in self.tiers and sum(1 for b in self.distinct if self.info[b][6] == tk) == TIER_SIZE[tk]:
                self.tiers.add(tk)
                self.xp += XP_TIER[bi[7]]
        if len(self.grid) > self.peak:
            self.xp += (len(self.grid) - self.peak) * XP_PEAK
            self.peak = len(self.grid)
        self.level_up()

    # ---------------------------------------------------------------- buyer
    def pick(self, coins, rate, surplus_only=False):
        """('buy', row, price) | ('wait', s) | None. Rule (ASSUMED, simple):
        1. saving: if the next fee is <= SAVE_MIN minutes of income away, buy nothing (variant buy60: only coins above
           the fee may be spent); 2. land reserve; 3. candidates = unlocked rows with allowance left whose payback
           (price / expected income of one hatch, or the gain over the weakest building when no cell is left) is
           shorter than the time left to the run's target length (at least 2 min); 4. the highest-income candidate that
           is affordable; if a higher-income one is affordable within SHOP_WAIT s, wait for it instead."""
        fee = self.fee()
        if surplus_only:
            avail = coins - fee
        else:
            if fee - coins <= rate * SAVE_MIN:
                return None
            avail = coins
        room = self.free() - self.pending()
        if self.land_lv < 5 and room <= 8 and self.M["land"][self.land_lv] <= LAND_RESERVE_MIN * rate:
            avail -= self.M["land"][self.land_lv]
        weakest = None
        if room <= 0 and self.grid:
            weakest = min(r[0][2] for r in self.grid.values())
        k = min(self.rebirths, len(TARGET_LEN) - 1)
        left = max(2.0, (self.run_start + 60 * TARGET_LEN[k] - self.t) / 60)
        lu = self.lineup()
        cands = []
        for r, q in lu.items():
            if not self.unlocked(r) or self.bought.get(r, 0) >= q:
                continue
            e = self.eggs[r]
            v = e["E"] if weakest is None else sum(p * max(0.0, x - weakest) for p, x in e["dist"])
            if v <= 0:
                continue
            p = price(self.rows[r], self.counts[r])
            if p / v < left:
                cands.append((e["E"], r, p))
        cands.sort(reverse=True)
        for E, r, p in cands:
            if p <= avail:
                return ("buy", r, p)
            if rate > 0 and (p - avail) / rate * 60 <= (WAIT_NEW if self.counts[r] == 0 else SHOP_WAIT):
                return ("wait", (p - avail) / rate * 60)
        return None

    # ---------------------------------------------------------------- actions
    def rebirth(self):
        self.advance(self.A)
        self.coins = 0.0
        self.rebirths += 1
        self.run_start = self.t
        self.r_deadline = None
        self.o["reb"].append(self.ot)
        self.o["unlock_t"][self.rebirths] = self.t

    def hatch(self, i):
        row, _, starter = self.nests[i]
        if row is None:
            bi = self.info[starter]
        else:
            x = self.rng.random()
            bi = next(b for c, b in self.eggs[row]["cum"] if x < c)
        self.advance(self.A + REVEAL[bi[7]])
        self.nests[i] = None
        self.storage.append(bi)
        self.o["hatched"] += 1
        if row is not None:
            self.hatched_themes.add(self.eggs[row]["theme"])
            self.o["hatched_bought"] += 1
            if self.o["hatched_bought"] == 5:
                self.o["fifth"] = self.ot

    def load(self):
        r = max(self.shelf, key=lambda r: self.eggs[r]["E"])
        self.advance(self.A)
        self.shelf.remove(r)
        th = self.eggs[r]["theme"]
        secs = self.rows[r]["hatch"] if th in self.first_done else self.rows[r]["first"]
        self.first_done.add(th)
        i = self.nests.index(None)
        self.nests[i] = (r, self.t + secs, None)
        if not self.goal_pay and "tut" not in self.o:  # tutorial done -> goal slots start (Rules.luau:434-453)
            self.o["tut"] = self.ot
            for kk in range(0, int(self.horizon * 50 // WISH_REFILL) + 1):
                for _ in range(3):
                    self.goal_pay.append(self.t + kk * WISH_REFILL + GOAL_AFTER)

    def place(self):
        bi = max(self.storage, key=lambda b: b[2])
        free = [c for c in self.cells if c not in self.grid]
        if not free:
            weakest = min(self.grid, key=lambda c: (self.grid[c][0][2], c[1], c[0]))
            if self.grid[weakest][0][2] >= bi[2]:
                self.storage.remove(bi)  # stays in storage, earns nothing (dropped from the model)
                return
            self.advance(2 * self.A)
            self.storage.remove(bi)
            self.remove(weakest)
            self.put(weakest, bi)
        else:
            self.advance(2 * self.A)
            self.storage.remove(bi)
            c = max(free, key=lambda c: (round(self.delta(c, bi), 6), -c[1], -c[0]))
            self.put(c, bi)
        self.placed_xp(bi)
        if bi[0] == "cozy_cottage" and "cottage" not in self.o:
            self.o["cottage"] = 1
            self.credit(self.M["tut"]["cottage"])
        if bi[0] == "corner_bakery" and "bakery" not in self.o:
            self.o["bakery"] = 1
            self.credit(self.M["tut"]["bakery"])
        if self.o["plot64"] is None and len(self.grid) >= 64:
            self.o["plot64"] = self.ot

    def shop(self):
        self.advance(TRIP)
        waited, seen = 0.0, set()
        while len(self.shelf) < SHELF_CAP:
            ch = self.pick(self.coins, self.rate, self.r_deadline is not None)
            if ch is None:
                break
            if ch[0] == "wait":
                if waited + ch[1] > SHOP_WAIT_VISIT:
                    break
                self.advance(ch[1] + 0.01)
                waited += ch[1] + 0.01
                continue
            _, r, p = ch
            if not (self.variant == "multibuy" and r in seen):  # variant: "buy several" = one action per row
                self.advance(self.A)
            seen.add(r)
            p = price(self.rows[r], self.counts[r])
            self.lineup()
            if self.coins < p or self.bought.get(r, 0) >= self.lu[self.win()][r]:
                continue
            self.coins -= p
            self.counts[r] += 1
            self.bought[r] = self.bought.get(r, 0) + 1
            self.shelf.append(r)
            self.o["buys"] += 1
            self.o["first_buy"].setdefault(r, self.ot)
            if self.o["buys"] == 1:
                self.credit(self.M["tut"]["first_egg"])
        self.advance(TRIP)

    def go_offline(self, gap):
        if gap >= OFFLINE_GRACE:  # Economy.luau:136-141
            pay = self.rate * OFFLINE_RATE * min(gap, OFFLINE_CAP) / 60
        else:
            pay = self.rate * gap / 60
        before = self.coins
        self.coins += pay
        self.t += gap
        self.goal_pay = [max(g, self.t + GOAL_AFTER) for g in self.goal_pay]
        self.o["sess"].append(dict(end_ot=self.ot, coins_before=before, offline=pay, coins=self.coins,
                                   rate=self.rate, rebirths=self.rebirths, fee=self.fee(),
                                   prices={r: price(self.rows[r], self.counts[r]) for r in ROWS}))

    def step(self):
        A = self.A
        fee = self.fee()
        if self.coins >= fee:
            if self.variant == "buy60":
                if self.r_deadline is None:
                    self.r_deadline = self.t + 60
                if self.t >= self.r_deadline:
                    return self.rebirth()
            else:
                return self.rebirth()
        saving = fee - self.coins <= self.rate * SAVE_MIN
        if (self.land_lv < 5 and self.free() - self.pending() <= 8 and not saving
                and self.coins >= self.M["land"][self.land_lv]):
            self.advance(A)
            self.coins -= self.M["land"][self.land_lv]
            self.land_lv += 1
            self.add_land(self.land_lv)
            self.o["land"][self.land_lv] = self.ot
            self.xp += XP_LAND
            self.level_up()
            return
        ready = [i for i, n in enumerate(self.nests) if n is not None and n[1] <= self.t]
        if ready:
            return self.hatch(min(ready, key=lambda i: self.nests[i][1]))
        if self.shelf and None in self.nests:
            return self.load()
        if self.storage:
            return self.place()
        if len(self.shelf) < SHELF_CAP:
            proj = self.coins + self.rate * TRIP / 60
            ch = self.pick(proj, self.rate, self.r_deadline is not None)
            if ch is not None and (ch[0] == "buy" or ch[1] <= TRIP):  # a longer wait is spent at home
                return self.shop()
        self.advance(1.0)

    def run(self):
        while self.ot < self.horizon:
            if self.ot >= self.sess_end:
                gap = self.sessions[self.si][1]
                self.go_offline(gap)
                self.si += 1
                if self.si >= len(self.sessions):
                    break
                self.sess_end += self.sessions[self.si][0]
            self.step()
        return self.o


def one(job):
    fit, player, variant, seed, horizon, sessions = job
    M = model(fit)
    return Sim(M, PLAYERS[player], seed, horizon, sessions, variant).run()


POOL = None


def many(player, n, fit=None, variant="plain", horizon=HORIZON, sessions=None, seed=1):
    fit = fit or current_fit()
    sessions = sessions or [(horizon, 0)]
    jobs = [(fit, player, variant, seed * 7919 + i, horizon, sessions) for i in range(n)]
    if POOL is None:
        return [one(j) for j in jobs]
    return POOL.map(one, jobs, chunksize=20)


def current_fit():
    return read_source() if USE_SOURCE else FIT


# ===================================================================================================== reporting
INF = float("inf")


def q(xs, p):
    xs = sorted(INF if x is None else x for x in xs)
    return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))]


def mmss(s):
    if s is None or s == INF:
        return "none"
    return "%d:%02d" % (s // 60, s % 60)


def big(v):
    if v == INF:
        return "none"
    for lim, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(v) >= max(lim, 1e4):
            return ("%.3g" % (v / lim)) + suf
    return "%.0f" % v


def three(xs, f=mmss):
    return "%s (%s / %s)" % (f(q(xs, .5)), f(q(xs, .1)), f(q(xs, .9)))


def table1(fit=None):
    fit = fit or current_fit()
    M = model(fit)
    print("Table 1 - fitted economy (USE_SOURCE=%s)" % USE_SOURCE)
    print("row | tier | base | step / stepsMax | top price | qty/window | hatch / first s | factor | E per hatch | payback base min")
    for r in ROWS:
        d = fit["rows"][r]
        E = M["eggs"][r]["E"]
        print("%s | %d | %s | %.2f / %d | %s | %d-%d | %d / %d | %s | %s | %.1f" % (
            r, d["tier"], big(d["base"]), d["step"], d["smax"], big(price(d, 10 ** 9)), d["qty"][0], d["qty"][1],
            d["hatch"], d["first"], big(d["factor"]), big(E), d["base"] / E))
    print("fees F1-F4: " + " / ".join(big(f) for f in fit["fees"]))
    print("land 2-5: " + " / ".join(big(p) for p in fit["land"][1:]))
    print("tutorial rewards cottage / bakery / first egg: %(cottage)d / %(bakery)d / %(first_egg)d" % fit["tutorial"])
    print("other themes: " + ", ".join("%s=%s" % kv for kv in fit["factor_other"].items()))


def summarize(res):
    S = {}
    S["fifth"] = [r["fifth"] for r in res]
    for m in (3, 10, 30, 70):
        S["hb%d" % m] = [r["marks"][m * 60][3] for r in res]
        S["coins%d" % m] = [r["marks"][m * 60][0] for r in res]
        S["rate%d" % m] = [r["marks"][m * 60][1] for r in res]
    for k in range(3):
        S["reb%d" % (k + 1)] = [r["reb"][k] if len(r["reb"]) > k else None for r in res]
    S["gap2"] = [r["reb"][1] - r["reb"][0] if len(r["reb"]) > 1 else None for r in res]
    S["gap3"] = [r["reb"][2] - r["reb"][1] if len(r["reb"]) > 2 else None for r in res]
    for row in ROWS:
        S["buy_" + row] = [r["first_buy"].get(row) for r in res]
    S["plot64"] = [r["plot64"] for r in res]
    for L in (2, 3, 4, 5):
        S["land%d" % L] = [r["land"].get(L) for r in res]
    for L in (2, 4, 7):
        S["lvl%d" % L] = [r["lvl"].get(L) for r in res]
    S["stall"] = [r["stall_max"] for r in res]
    S["stall_at"] = [r["stall_at"] for r in res]
    # target 4: first new egg affordable after rebirth k; second egg's first affordable as a share of the run
    for k in (1, 2, 3):
        a, b = ROWS[2 * k], ROWS[2 * k + 1]
        d1, fr = [], []
        for r in res:
            if len(r["reb"]) < k:
                d1.append(None)
                fr.append(None)
                continue
            u = r["unlock_t"][k]
            d1.append(r["aff"][a] - u if a in r["aff"] else None)
            end = r["unlock_t"].get(k + 1, u + 60 * TARGET_LEN[k])
            fr.append((r["aff"][b] - u) / (end - u) if b in r["aff"] else None)
        S["new%d" % k], S["frac%d" % k] = d1, fr
    S["eggs_per_min"] = [r["marks"][4200][4] / 70 for r in res]
    return S


def results(n):
    print("Table 2 - 70 min, %d runs per player; median (p10 / p90). Times m:ss online." % n)
    out = {}
    for p in ("casual", "slow", "brisk"):
        out[p] = summarize(many(p, n))
    rows = [("5th bought egg hatched", "fifth", mmss)]
    rows += [("bought eggs hatched by %d min" % m, "hb%d" % m, lambda v: "%d" % v if v != INF else "none")
             for m in (3, 10, 30, 70)]
    rows += [("eggs hatched per min (70 min, all)", "eggs_per_min", lambda v: "%.2f" % v)]
    rows += [("rebirth %d" % k, "reb%d" % k, mmss) for k in (1, 2, 3)]
    rows += [("rebirth 1->2 gap", "gap2", mmss), ("rebirth 2->3 gap", "gap3", mmss)]
    for m in (3, 10, 30, 70):
        rows += [("income/min at %d min" % m, "rate%d" % m, big), ("coins at %d min" % m, "coins%d" % m, big)]
    rows += [("first %s bought" % r, "buy_" + r, mmss) for r in ROWS]
    rows += [("64 buildings placed", "plot64", mmss)] + [("land %d bought" % L, "land%d" % L, mmss) for L in (2, 3, 4, 5)]
    rows += [("longest stall s", "stall", lambda v: "%.0f" % v), ("  it starts at", "stall_at", mmss)]
    rows += [("City Level %d (nest %d)" % (L, {2: 3, 4: 4, 7: 5}[L]), "lvl%d" % L, mmss) for L in (2, 4, 7)]
    rows += [("after rebirth %d: %s affordable after" % (k, ROWS[2 * k]), "new%d" % k, mmss) for k in (1, 2, 3)]
    rows += [("after rebirth %d: %s first affordable, share of run" % (k, ROWS[2 * k + 1]), "frac%d" % k,
              lambda v: "%.0f%%" % (100 * v) if v != INF else "none") for k in (1, 2, 3)]
    print("metric | casual | slow | brisk")
    for lab, key, f in rows:
        print("%s | %s" % (lab, " | ".join(three(out[p][key], f) for p in ("casual", "slow", "brisk"))))
    return out


def share(xs, cond):
    return sum(1 for x in xs if x is not None and x != INF and cond(x)) / len(xs)


def targets(n, out=None):
    out = out or {p: summarize(many(p, n)) for p in ("casual", "slow", "brisk")}
    C, Sl, Br = out["casual"], out["slow"], out["brisk"]
    v = []

    def add(name, ok, got):
        v.append((name, "MET" if ok else "MISSED", got))

    s5 = share(C["fifth"], lambda x: x <= 180)
    add("1a 5 bought eggs hatched by 3:00 in >= 90% casual", s5 >= .9, "%.0f%% (median %s)" % (100 * s5, mmss(q(C["fifth"], .5))))
    add("1b slow median 5th bought hatch <= 3:00", q(Sl["fifth"], .5) <= 180, mmss(q(Sl["fifth"], .5)))
    r1 = C["reb1"]
    add("2 rebirth 1 median 9:00-11:00, p10-p90 in 8:00-13:00",
        540 <= q(r1, .5) <= 660 and q(r1, .1) >= 480 and q(r1, .9) <= 780, three(r1))
    add("3a rebirth 2 is 18-22 min after rebirth 1", 1080 <= q(C["gap2"], .5) <= 1320, three(C["gap2"]))
    add("3b rebirth 3 is 36-44 min after rebirth 2", 2160 <= q(C["gap3"], .5) <= 2640, three(C["gap3"]))
    for k in (1, 2, 3):
        d, fr = C["new%d" % k], C["frac%d" % k]
        add("4 after rebirth %d: %s affordable <= 60 s (90 s max)" % (k, ROWS[2 * k]), q(d, .5) <= 60 and q(d, .9) <= 90,
            three(d))
        add("4 after rebirth %d: %s first affordable at 30-55%% of run" % (k, ROWS[2 * k + 1]),
            .30 <= q(fr, .5) <= .55, three(fr, lambda x: "%.0f%%" % (100 * x) if x != INF else "none"))
    add("5 longest stall median <= 45 s, p90 <= 90 s", q(C["stall"], .5) <= 45 and q(C["stall"], .9) <= 90,
        "%.0f / %.0f s" % (q(C["stall"], .5), q(C["stall"], .9)))
    add("6 >= 20 eggs hatched (bought) in first 10 min", q(C["hb10"], .5) >= 20, "%d (p10 %d)" % (q(C["hb10"], .5),
                                                                                     q(C["hb10"], .1)))
    add("7a slow rebirth 1 median <= 15:00", q(Sl["reb1"], .5) <= 900, three(Sl["reb1"]))
    add("7b brisk rebirth 1 median >= 7:00", q(Br["reb1"], .5) >= 420, three(Br["reb1"]))
    print("Table 4 - targets (casual unless named)")
    print("target | verdict | value: median (p10 / p90)")
    for a, b, c in v:
        print("%s | %s | %s" % (a, b, c))


def variant_buy60(n):
    S = summarize(many("casual", n, variant="buy60"))
    print("variant: casual spends coins above the fee for 60 s before rebirthing")
    print("rebirth 1 / 2 / 3: %s | %s | %s" % (three(S["reb1"]), three(S["reb2"]), three(S["reb3"])))
    print("income/min at 30 / 70 min: %s | %s" % (three(S["rate30"], big), three(S["rate70"], big)))
    for p in ("slow", "casual"):
        S = summarize(many(p, n, variant="multibuy"))
        print("variant multibuy (buying several eggs of one row = 1 action): %s 5th bought hatch %s, <= 3:00 in %.0f%%,"
              " rebirth 1 %s" % (p, three(S["fifth"]), 100 * share(S["fifth"], lambda x: x <= 180), three(S["reb1"])))


def land_check(n):
    res = many("casual", n)
    fit = current_fit()
    print("land check (casual, %d runs): when each land level is 80%% full, income then, and the next level's price" % n)
    cells = [0]
    for b in LAND_BOUNDS:
        cells.append((b[1] - b[0] + 1) * (b[3] - b[2] + 1))
    for lv in (1, 2, 3, 4):
        need = 0.8 * cells[lv]
        ts, inc = [], []
        for r in res:
            for m in sorted(r["marks"]):
                if r["marks"][m][2] >= need and (lv == 1 or r["land"].get(lv) is not None):
                    ts.append(m)
                    inc.append(r["marks"][m][1])
                    break
        if not ts:
            print("level %d: never 80%% full" % lv)
            continue
        P = fit["land"][lv]
        print("level %d (%d cells) 80%% full at %s (reached in %d%% of runs), income %s/min; land %d costs %s = %.1f min" % (
            lv, cells[lv], mmss(q(ts, .5)), 100 * len(ts) // n, big(q(inc, .5)), lv + 1, big(P), P / q(inc, .5)))


def sessions(n):
    print("Short sessions (casual): 10 min online, offline 2 h, 10 min, offline 20 h, 10 min; %d runs" % n)
    res = many("casual", n, horizon=1800, sessions=[(600, 7200), (600, 72000), (600, 0)])
    for i, lab in ((0, "after session 1 + 2 h away"), (1, "after session 2 + 20 h away")):
        ss = [r["sess"][i] for r in res if len(r["sess"]) > i]
        print("%s: income %s/min, coins before leaving %s, offline pay %s, coins on return %s; rebirths done %s; "
              "next fee %s; coins on return / next fee = %.2f" % (
                  lab, big(q([s["rate"] for s in ss], .5)), big(q([s["coins_before"] for s in ss], .5)),
                  big(q([s["offline"] for s in ss], .5)), big(q([s["coins"] for s in ss], .5)),
                  q([s["rebirths"] for s in ss], .5), big(q([s["fee"] for s in ss], .5)),
                  q([s["coins"] / s["fee"] for s in ss], .5)))
        fees = current_fit()["fees"]
        pays = [sum(1 for f in fees[s["rebirths"]:] if f <= s["coins"]) for s in ss]
        print("   fees the return wallet could pay at once (each resets coins, so 1 at most is real): median %d" %
              q(pays, .5))
        pr = {r: q([s["prices"][r] for s in ss], .5) for r in ROWS}
        print("   next egg prices: " + ", ".join("%s %s" % (r, big(pr[r])) for r in ROWS))
    print("rebirths reached by end of session 3 (30 min online): median %d" % q([len(r["reb"]) for r in res], .5))


def selfcheck():
    # stock hash: the 18 known values of src/tests/ShopSpec.luau:228-232 (parity with tools/shop_sim.py)
    want = [1123899890, 931153876, 2114324612, 4186284550, 3921207201, 2560221228,
            1555885665, 3583353988, 174936184, 2082137994, 478208014, 2618560559,
            3727874512, 606340277, 3257303698, 2168257314, 2081341740, 2043101000]
    got = [hash32(i, f, s) for i in (0, 1, 5981472) for f in ("Green", "Home", "Shop") for s in (SALT_PRESENCE, SALT_QTY)]
    assert got == want, got
    assert hash32(-1, "Suburban", SALT_QTY) == hash32(4294967295, "Suburban", SALT_QTY)
    # price rule (Shop.luau:355-366) on the live Tuning rows (Tuning.luau:19-26)
    live = {}
    for m in re.finditer(r"(\w+) = \{ egg = \"(\w+)\", base = (\d+), chance = ([\d.]+), qty = \{ (\d+), (\d+) \}, "
                         r"step = ([\d.]+), stepsMax = (\d+)", TUNING_SRC):
        live[m[1]] = dict(base=int(m[3]), chance=float(m[4]), qty=(int(m[5]), int(m[6])), step=float(m[7]), smax=int(m[8]))
    if "rebirths" not in TUNING_SRC:  # values valid for the pre-M13 Tuning only (rows carry `rebirths` since Part 1)
        assert [price(live["Suburban"], n) for n in (0, 1, 2, 3, 40, 999)] == [25, 30, 40, 45, 275, 275]
        assert price(live["Medieval"], 30) == 960000 and price(live["Medieval"], 31) == 960000
        assert price(live["Industrial"], 4) == 900000 and price(live["Contemporary"], 1) == 375
        assert price(dict(base=25, step=0.25, smax=40), 1) == 30  # 31.25 -> 30 (nearest 5, floor(x / 5 + 0.5))
    # lineup with the live chances on a known window: Suburban always present, qty inside its range
    for i in (0, 1, 5981472, 5981473):
        lu = lineup(i, live)
        assert "Suburban" in lu and live["Suburban"]["qty"][0] <= lu["Suburban"] <= live["Suburban"]["qty"][1]
    # the fitted rows: every row present in every window (chance 1.0)
    fit = current_fit()
    for i in range(5981472, 5981572):
        assert set(lineup(i, fit["rows"])) == set(ROWS)
    # fitted bounds from the brief
    caps = dict(Suburban=20, Contemporary=45, Cyberpunk=60, Victorian=90, ArtDeco=120, Medieval=180, Japanese=240,
                Industrial=300)
    for a, b in zip(ROWS, ROWS[1:]):
        assert fit["rows"][b]["base"] >= 8 * fit["rows"][a]["base"], (a, b)
    for r in ROWS:
        d = fit["rows"][r]
        assert d["hatch"] <= caps[r] and d["first"] <= d["hatch"] and d["factor"] >= 1 and d["base"] % 5 == 0, r
    print("selfcheck OK: 18 hash values, price rule, lineup, fitted bounds")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    if what == "selfcheck":
        selfcheck()
        sys.exit(0)
    if what == "table":
        table1()
        sys.exit(0)
    POOL = Pool()
    if what in ("results", "all"):
        out = results(n)
        if what == "all":
            targets(n, out)
    if what == "targets":
        targets(n)
    if what in ("sessions", "all"):
        sessions(n)
    if what in ("extra", "all"):
        variant_buy60(n)
        land_check(n)
