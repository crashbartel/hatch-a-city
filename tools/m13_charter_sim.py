"""Hatch a City M13 Part 3: Charter (rebirth) model (worker S03). Standard library only, Python 3. SIMULATION ONLY.

Reuses tools/m13_fast_sim.py (imported, never edited) for the live catalogue (Buildings / Eggs / Tuning), the shop stock
hash, the price rule, Likes and the CityLevel XP table. What is new here:
  * a CLICK model calibrated to the real automated runs (B42, Q22): every UI action costs `pace` + 0.04 s, and a bought
    egg costs the clicks the UI really asks for (Buy; Inventory + Eggs row; Hatch; card Place; aim; Place; Done),
    shop trips are Visit + Visit shop + vendor ... close + Visit + Visit home (teleport, no walking);
  * a replica of the autopilot driver (studio/QA_M13_Autopilot.luau) used ONLY to calibrate against the measured runs;
  * two player buyers: `payback` (S01's rule) and `collector` (chases new buildings and Book completion, takes Book
    picks with the real stamp rules: new +1, duplicate +2, starters 0; picks cost THEME_PICK_COST by rarity);
  * Charter rule sets: eligibility (coins / coins + collection meter / coins + City Level), coin rule (reset to 0 /
    pay the fee and keep the rest), repeat-price steps (kept / reset), income bonus (none / +25 % per Charter,
    additive), the Void Egg (Premium, unlock at Charter k, pool of 7 Legendary / Mythic / Celestial buildings).

Commands (from the project root; fixed seeds, so every figure re-runs to the same value):
  python tools/m13_charter_sim.py selfcheck            fast checks (catalogue, price rule, odds maths, determinism)
  python tools/m13_charter_sim.py calibrate [runs]     model vs measured (B42 / Q22) table
  python tools/m13_charter_sim.py collection [runs]    distinct buildings, Books, City Levels; both buyers
  python tools/m13_charter_sim.py eligibility [runs]   Charter 1 time under rules A / B / C
  python tools/m13_charter_sim.py coinrule [runs]      reset-to-0 vs pay-and-keep
  python tools/m13_charter_sim.py steps [runs]         price steps kept vs reset
  python tools/m13_charter_sim.py income [runs]        no bonus vs +25 % per Charter
  python tools/m13_charter_sim.py fit [runs]           fees F1..F3 for the plain and the recommended rule sets
  python tools/m13_charter_sim.py void [runs]          Void Egg odds, payback tables, unlock at Charter 1..4
  python tools/m13_charter_sim.py table [runs]         the draft approval table (recommended rule set)
  python tools/m13_charter_sim.py gems [runs]          M14 P3 live rules: gem Void / Christmas rows, goal and Rebirth gems
  (fees are the live 2,500 / 410,000 / 700M since M14 E1; the fit commands still search their own fees)
  python tools/m13_charter_sim.py all [runs]           everything (default 2000 runs)
"""
import math
import os
import random
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m13_fast_sim as F  # noqa: E402  (read-only reuse: catalogue, hash, price rule, XP table)

ROWS = F.ROWS
WINDOW = F.WINDOW
INF = float("inf")

# ===================================================================================================== CALIBRATION
OVH = 0.04  # s added to every action (MEASURED: B42 / Q22 action logs, median 4.02-4.08 s at pace 4)
BAKERY_READY = 0.0  # s after the first click (MEASURED: the driver hatched nest 2 at 10.06 s (2.5) / 16.06 s (4) OK)
GOAL_MEAN = 1800.0  # s, mean time for an open goal to become claimable (CALIBRATED: 3 (2-5) claims / 65 min; measured 3 and 5)
GOAL_REFILL = float(F.WISH_REFILL)  # 1800 s (Config.luau:89)
GOAL_SLOTS = 3
HATCH_POLL = 0.25  # the driver polls for the card every 0.25 s after the action's pace (autopilot)
# action counts per UI step (CODE: studio/QA_M13_Autopilot.luau; R13-13)
N_HATCH = 1  # Hatch (then the card's reveal plays; waiting only if the reveal outlasts the pace)
N_PLACE = 4  # card Place, aim, Place, Done (the two tutorial placements have no Done)
N_LOAD = 2  # Inventory, Eggs row
N_TRIP_IN, N_TRIP_OUT = 3, 3  # Visit, Visit shop, talk to vendor / close shop, Visit, Visit home
N_CLAIM = 3  # Goals, Claim, close
N_LAND = 2  # Expand, Buy land
N_CHARTER = 2  # ASSUMED: open the Charter panel, hold to confirm (no such UI exists yet)
N_PICK = 3  # ASSUMED: open the Book, choose, confirm; then placing from storage costs N_STORE_PLACE
N_STORE_PLACE = 5  # Inventory, pick, aim, Place, Done
N_REPLACE_EXTRA = 2  # ASSUMED: pick up the weakest building and Store it before placing over its cell
N_STORE_CARD = 1  # plot full and the new building is not better: the card's Store
IDLE_PLAYER = 1.0  # s, a player waiting for a timer looks again after 1 s (driver: one pace)

# player buyer (S01's assumptions, unchanged: docs/m13/S01_fit.md section 2)
SAVE_MIN, SHOP_WAIT, WAIT_NEW, SHOP_WAIT_VISIT = F.SAVE_MIN, F.SHOP_WAIT, F.WAIT_NEW, F.SHOP_WAIT_VISIT
TARGET_LEN = [10, 20, 40, 80]
LAND_RESERVE_MIN = F.LAND_RESERVE_MIN
PACES = (2.5, 4.0, 8.0)

# ===================================================================================================== RULE SETS
PICK_COST = dict(Common=5, Rare=10, Legendary=25, Mythic=40, Celestial=50)  # Tuning.THEME_PICK_COST (no Uncommon)
VOID_POOL = [  # Eggs.luau `void` / Buildings.luau (CODE, M13P3 B72); weights x10 of 22 / 22 / 22 / 12 / 12 / 5 / 5 %
    ("void_stargazer_cottage", "Home", "Legendary", 220), ("void_comet_bakery", "Shop", "Legendary", 220),
    ("void_moonwell_garden", "Green", "Legendary", 220), ("void_orrery_tower", "Home", "Mythic", 120),
    ("void_nebula_conservatory", "Green", "Mythic", 120), ("void_eclipse_observatory", "Green", "Celestial", 50),
    ("void_constellation_palace", "Home", "Celestial", 50),
]
FEES_NOW = [2500, 410000, 700000000]  # Tuning.REBIRTH_FEES (CODE, M13P3 B70: three Charters, no fourth)
# M14 P3 (owner-approved, contract M14_PART3 4.1): earned gems. Tuning.WISH_GEMS / REBIRTH_GEMS; the Void and Christmas
# rows cost gems only, flat (Tuning.SHOP.Void.gems / SHOP.Christmas.gems), same stock per window, Void needs Rebirth 1.
WISH_GEMS = 5
REBIRTH_GEMS = [60, 150, 400]
VOID_GEMS = dict(unlock=1, gems=60, qty=(1, 2), hatch=180, first=90, factor=60)  # the M14 Void row
XMAS_GEMS = dict(unlock=0, gems=15, qty=(1, 2), hatch=20, first=10)  # Santa's row; factor = christmas (Contemporary)


def ruleset(**kw):
    # gems: pay WISH_GEMS / REBIRTH_GEMS; xmas: Santa's gem row (XMAS_GEMS) or None; goals: "s03" (S03's calibrated
    # stand-in) or "code" (Rules.catchUp / ClaimWish: 3 slots, cap 2, one refill per slot per 1,800 s while below cap);
    # gem_policy: "void_first" | "xmas_first" (ASSUMED buyer of gem eggs); gem_picks: spend Void / Christmas stamps on the
    # cheapest missing building for every buyer (the collector always picks)
    r = dict(fees=list(FEES_NOW), coin="reset", steps="keep", bonus=0.0, elig=[("coins",)] * 4, void=None, name="",
             gems=False, xmas=None, goals="s03", gem_policy="void_first", gem_picks=False)
    r.update(kw)
    return r


PLAIN = dict(coin="reset", steps="keep", bonus=0.0)  # what the test command does today (CODE Rules.rebirth)
SOFT = dict(coin="keep", steps="keep", bonus=0.0)  # recommended: soft prestige, fee spent, everything else kept


# ===================================================================================================== catalogue
def _egg_row(info, eggs, pools, name, theme, weights):
    tot = sum(w for _, w in weights)
    cum, acc, dist = [], 0, []
    for b, w in weights:
        acc += w
        cum.append((acc / tot, info[b]))
        dist.append((w / tot, info[b][2]))
    eggs[name] = dict(theme=theme, cum=cum, dist=dist, E=sum(p * v for p, v in dist))
    pools[name] = list(weights)


def build_model(void=None, xmas=None):
    M = F.model(F.FIT)  # FIT == the live Tuning since R13-9 (selfcheck compares them)
    info = dict(M["info"])
    eggs = dict(M["eggs"])
    rows = {r: dict(M["rows"][r]) for r in ROWS}
    pools = {}
    for r in ROWS:
        e = F.EGGS[F.EGG_OF[r]]
        pools[r] = [(b, w) for b, w in e["weights"]]
    tier_size = dict(F.TIER_SIZE)  # already counts the Void and Christmas buildings of Buildings.luau
    if void:
        for b, fam, rar, w in VOID_POOL:
            info[b] = (b, fam, F.INCOME[rar] * void["factor"], False, F.FAMILY_LIKES[fam], False, ("void", rar), rar,
                       "void")
        _egg_row(info, eggs, pools, "Void", "void", [(b, w) for b, _, _, w in VOID_POOL])
        if "gems" in void:  # M14 P3: a gem row (flat price in gems, no coin price fields)
            rows["Void"] = dict(gems=void["gems"], qty=void["qty"], hatch=void["hatch"], first=void["first"],
                                factor=void["factor"], tier=void["unlock"])
        else:
            rows["Void"] = dict(base=void["base"], step=void["step"], smax=void["smax"], qty=void["qty"],
                                hatch=void["hatch"], first=void["first"], factor=void["factor"], tier=void["unlock"])
    if xmas:  # Santa's Christmas row (Eggs.luau `christmas`, Tuning.SHOP.Christmas), gems only since M14 P3
        _egg_row(info, eggs, pools, "Christmas", "christmas", F.EGGS["christmas"]["weights"])
        rows["Christmas"] = dict(gems=xmas["gems"], qty=xmas["qty"], hatch=xmas["hatch"], first=xmas["first"],
                                 tier=xmas["unlock"])
    books = {}
    for b, t in ((b, i[8]) for b, i in info.items()):
        books.setdefault(t, []).append(b)
    return dict(info=info, eggs=eggs, rows=rows, pools=pools, tier_size=tier_size, books=books,
                land=F.FIT["land"], tut=F.FIT["tutorial"])


_MODELS = {}


def get_model(void, xmas=None):
    k = repr((void, xmas))
    if k not in _MODELS:
        _MODELS[k] = build_model(void, xmas)
    return _MODELS[k]


def likes(a, b):
    if a[3] or b[3]:
        return False
    return b[5] or b[1] in a[4]


def nbrs(c):
    x, z = c
    return ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1))


# ===================================================================================================== simulation
class Sim:
    def __init__(self, rules, buyer, pace, seed, horizon):
        self.R, self.buyer, self.pace, self.horizon = rules, buyer, pace, horizon
        self.M = get_model(rules["void"], rules.get("xmas"))
        self.rows, self.eggs, self.info = self.M["rows"], self.M["eggs"], self.M["info"]
        # coin rows (bought by pick / driver_best) and gem rows (bought by gem_step only)
        self.gem_rows = [r for r in ("Void", "Christmas") if r in self.rows and "gems" in self.rows[r]]
        self.order = ROWS + (["Void"] if rules["void"] and "Void" not in self.gem_rows else [])
        self.gems, self.gems_earned = 0, 0
        self.slots = None  # goals = "code": per slot [list of claimable_at, nextRefillAt]
        self.driver = buyer.startswith("driver")
        self.rng = random.Random(seed)
        self.w0 = self.rng.randrange(0, 2 ** 31)
        self.phase = self.rng.random() * WINDOW
        self.lu, self.bought, self.bought_win = {}, {}, None
        self.t = 0.0
        self.coins, self.base_rate = 0.0, 0.0
        self.grid, self.cells, self.land_lv = {}, set(), 1
        self.add_land(1)
        self.nests = [[None, 0.0, "cozy_cottage"], [None, BAKERY_READY, "corner_bakery"]]
        self.shelf, self.storage = [], []
        self.steps = {r: 0 for r in self.order}  # price steps (lifetime unless the rule resets them)
        self.first_done = set()
        self.xp, self.level, self.peak, self.placed_ids, self.tiers = 0, 1, 0, set(), set()
        self.owned, self.stamps = set(), {}
        self.charters, self.run_start = 0, 0.0
        self.places = 0
        self.goals = None  # [claimable_at] per slot once the tutorial ends
        self.chasing = False
        self.marks = list(range(60, horizon + 1, 60))
        self.mi = 0
        self.o = dict(marks={}, hb=0, fifth=None, ch=[], first_buy={}, lvl={}, land={}, distinct={}, book={},
                      buys={}, ch_info=[], claims=0, cready={}, mready={}, void_buys=0, std_after_void=0, void_open=None,
                      void_coins=0.0, gem_marks={}, gem_first={}, gem_buys={}, full=None, claims_at=[], goals_on=None)

    # -------------------------------------------------------------- helpers
    def add_land(self, lv):
        x0, x1, z0, z1 = F.LAND_BOUNDS[lv - 1]
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                self.cells.add((x, z))

    def mult(self):
        return 1.0 + self.R["bonus"] * self.charters

    def rate(self):
        return self.base_rate * self.mult()

    def win(self):
        return self.w0 + int((self.phase + self.t) // WINDOW)

    def lineup(self):
        i = self.win()
        if i not in self.lu:
            lu = F.lineup(i, F.FIT["rows"])
            for r in ("Void", "Christmas"):  # chance 1.0 (Christmas: the event is on all year, Tuning.EVENTS)
                if r in self.rows:
                    lo, hi = self.rows[r]["qty"]
                    lu[r] = lo + F.hash32(i, r, F.SALT_QTY) % (hi - lo + 1)
            self.lu[i] = lu
        if self.bought_win != i:
            self.bought, self.bought_win = {}, i
        return self.lu[i]

    def unlocked(self, r):
        return self.rows[r]["tier"] <= self.charters

    def fee(self):
        f = self.R["fees"]
        return f[self.charters] if self.charters < len(f) else INF

    def price(self, r):
        d = self.rows[r]
        return d["gems"] if "gems" in d else F.price(d, self.steps[r])  # a gem row: flat, in gems

    def free(self):
        return len(self.cells) - len(self.grid)

    def pending(self):
        return len(self.shelf) + len(self.storage) + sum(1 for n in self.nests if n is not None)

    def theme_owned(self, th):
        return sum(1 for b in self.M["books"].get(th, ()) if b in self.owned)

    def meter_ok(self, k=None):
        k = self.charters if k is None else k
        if k >= len(self.R["elig"]):
            return True
        e = self.R["elig"][k]
        if e[0] == "coins":
            return True
        if e[0] == "distinct":
            return len(self.owned) >= e[1]
        if e[0] == "book":
            return self.theme_owned(e[1]) >= e[2]
        if e[0] == "level":
            return self.level >= e[1]
        raise ValueError(e)

    def eligible(self):
        return self.coins >= self.fee() and self.meter_ok()

    def act(self, n=1, extra=0.0):
        self.advance(n * (self.pace + OVH) + extra)

    # -------------------------------------------------------------- time
    def advance(self, dur):
        while dur > 1e-9:
            step = dur
            rpm = self.rate() / 60
            if self.driver and rpm > 0 and self.fee() < INF:  # server stand-in: rebirth the second coins >= fee
                need = (self.fee() - self.coins) / rpm
                if need <= 0:
                    self.charter()
                    continue
                if need < step:
                    step = need + 1e-7
            end = self.t + step
            while self.mi < len(self.marks) and self.marks[self.mi] <= end:
                m = self.marks[self.mi]
                self.o["marks"][m] = (self.coins + rpm * (m - self.t), self.rate(), self.o["hb"], self.charters,
                                      len(self.owned), self.level, self.theme_owned("suburban"))
                self.o["gem_marks"][m] = (self.gems, self.gems_earned, self.theme_owned("void"),
                                          self.theme_owned("christmas"), self.o["claims"])
                self.mi += 1
            self.coins += rpm * step
            self.t = end
            dur -= step

    # -------------------------------------------------------------- grid / XP
    def own_inc(self, rec):
        return rec[0][2] * (1 + F.STAR_BONUS * min(F.MAX_STARS, rec[1]))

    def delta(self, c, bi):
        cnt, d = 0, 0.0
        for n in nbrs(c):
            r = self.grid.get(n)
            if r:
                if likes(bi, r[0]):
                    cnt += 1
                if likes(r[0], bi) and r[1] < F.MAX_STARS:
                    d += r[0][2] * F.STAR_BONUS
        return d + bi[2] * (1 + F.STAR_BONUS * min(F.MAX_STARS, cnt))

    def put(self, c, bi):
        rec = [bi, 0]
        for n in nbrs(c):
            r = self.grid.get(n)
            if r:
                if likes(bi, r[0]):
                    rec[1] += 1
                if likes(r[0], bi):
                    b0 = self.own_inc(r)
                    r[1] += 1
                    self.base_rate += self.own_inc(r) - b0
        self.grid[c] = rec
        self.base_rate += self.own_inc(rec)

    def remove(self, c):
        rec = self.grid.pop(c)
        self.base_rate -= self.own_inc(rec)
        for n in nbrs(c):
            r = self.grid.get(n)
            if r and likes(r[0], rec[0]):
                b0 = self.own_inc(r)
                r[1] -= 1
                self.base_rate += self.own_inc(r) - b0
        return rec[0]

    def level_up(self):
        lv = self.level
        while lv < len(F.LEVELS) and self.xp >= F.LEVELS[lv]:
            lv += 1
        for L in range(self.level + 1, lv + 1):
            self.o["lvl"][L] = self.t
        if lv > self.level:
            self.level = lv
            want = 2 + (lv >= 2) + (lv >= 4) + (lv >= 7)  # CityLevel.CRADLE_LEVELS
            while len(self.nests) < want:
                self.nests.append(None)

    def placed_xp(self, bi):
        if bi[0] not in self.placed_ids:
            self.placed_ids.add(bi[0])
            self.xp += F.XP_FIRST[bi[7]]
            tk = bi[6]
            if tk not in self.tiers and sum(1 for b in self.placed_ids if self.info[b][6] == tk) == \
                    self.M["tier_size"][tk]:
                self.tiers.add(tk)
                self.xp += F.XP_TIER[bi[7]]
        if len(self.grid) > self.peak:
            self.xp += (len(self.grid) - self.peak) * F.XP_PEAK
            self.peak = len(self.grid)
        self.level_up()

    def gain(self, bi, stamps_too, starter=False):
        new = bi[0] not in self.owned
        if stamps_too and not starter:
            th = bi[8]
            self.stamps[th] = self.stamps.get(th, 0) + (1 if new else 2)
        self.owned.add(bi[0])
        n = len(self.owned)
        if new and n not in self.o["distinct"]:
            self.o["distinct"][n] = self.t
        th = bi[8]
        if th in ("suburban", "contemporary", "void", "christmas") and self.theme_owned(th) == len(self.M["books"][th]):
            self.o["book"].setdefault(th, self.t)

    # placing a building that is in hand (from a card or from storage); n0 = clicks before aim
    def place_new(self, bi, n_before):
        free = [c for c in self.cells if c not in self.grid]
        if free:
            tut = self.places < 2
            self.act(n_before + 1)  # ... aim; the building stands from the Place click
            c = max(free, key=lambda c: (round(self.delta(c, bi), 6), -c[1], -c[0]))
            self.put(c, bi)
            self.act(1 if tut else 2)  # Place (+ Done; the two tutorial placements have none)
        else:
            if self.o["full"] is None:  # no free cell: Wishes.generate makes no layout goal on a full plot
                self.o["full"] = self.t
            weakest = min(self.grid, key=lambda c: (self.grid[c][0][2], c[1], c[0]))
            if self.driver:  # the autopilot aims, finds no cell, Cancels: the building goes to storage
                self.act(n_before + 2)
                self.storage.append(bi)
                return
            if self.grid[weakest][0][2] >= bi[2]:
                self.act(N_STORE_CARD)
                self.storage.append(bi)
                return
            self.act(n_before + 1 + N_REPLACE_EXTRA)
            self.storage.append(self.remove(weakest))
            self.put(weakest, bi)
            self.act(2)
        self.places += 1
        self.placed_xp(bi)
        if bi[0] == "cozy_cottage" and "cottage" not in self.o:
            self.o["cottage"] = 1
            self.coins += self.M["tut"]["cottage"]
        if bi[0] == "corner_bakery" and "bakery" not in self.o:
            self.o["bakery"] = 1
            self.coins += self.M["tut"]["bakery"]

    # -------------------------------------------------------------- actions
    def hatch(self, i):
        row, _, starter = self.nests[i]
        if row is None:
            bi = self.info[starter]
        else:
            x = self.rng.random()
            bi = next(b for c, b in self.eggs[row]["cum"] if x < c)
        reveal = F.REVEAL[bi[7]]
        wait = 0.0
        if reveal > self.pace:
            wait = math.ceil((reveal - self.pace) / HATCH_POLL) * HATCH_POLL
        self.nests[i] = None  # the server hatches at the click (the measured "5th hatched" is this moment)
        self.gain(bi, True, starter=row is None)
        if row is not None:
            self.o["hb"] += 1
            if self.o["hb"] == 5:
                self.o["fifth"] = self.t
        self.act(N_HATCH, wait)
        self.place_new(bi, 1)  # card Place, then aim / Place / Done

    def load(self):
        if self.driver:
            r = self.shelf[0]  # the autopilot always loads shelf[1]
        else:
            r = max(self.shelf, key=lambda r: self.eggs[r]["E"])
        self.act(N_LOAD - 1)  # Inventory; the egg loads at the Eggs-row click
        self.shelf.remove(r)
        th = self.eggs[r]["theme"]
        secs = self.rows[r]["hatch"] if th in self.first_done else self.rows[r]["first"]
        self.first_done.add(th)
        self.nests[self.nests.index(None)] = [r, self.t + secs, None]
        self.act(1)
        if self.goals is None:  # tutorial ends with the first bought egg loaded: goal slots start (Rules.luau)
            self.goals = [self.t + self.rng.expovariate(1 / self.R.get("goal_mean", GOAL_MEAN)) for _ in range(GOAL_SLOTS)]
            self.o["goals_on"] = self.t
            if self.R.get("goals") == "code":  # Rules onEnterStep("done"): one goal per slot, timer now + 1,800 s
                self.slots = [[[self.goal_ready(self.t)], self.t + GOAL_REFILL] for _ in range(GOAL_SLOTS)]

    def goal_ready(self, appear):
        """when a goal that appears at `appear` is claimable (ASSUMED: exponential, mean goal_mean)"""
        return appear + self.rng.expovariate(1 / self.R.get("goal_mean", GOAL_MEAN))

    def goal_refill(self):
        """Rules.catchUp (CODE): a slot below WISH_SLOT_CAP (2) gains one goal per WISH_REFILL_SECONDS on a fixed cadence;
        at the cap the timer stops (0). Generation is ASSUMED always to find a doable goal (no 60 s retries)."""
        for s in self.slots:
            if len(s[0]) >= 2:
                s[1] = 0.0
            elif s[1] <= 0:
                s[1] = self.t + GOAL_REFILL
            elif self.t >= s[1]:
                due = int((self.t - s[1]) // GOAL_REFILL) + 1
                k = 0
                while k < due and len(s[0]) < 2:
                    s[0].append(self.goal_ready(s[1] + k * GOAL_REFILL))
                    k += 1
                s[1] = 0.0 if len(s[0]) >= 2 else s[1] + due * GOAL_REFILL

    def claim(self, i, j=None):
        self.act(N_CLAIM)
        self.coins += max(20.0, 2 * self.rate())
        self.o["claims"] += 1
        self.o["claims_at"].append(self.t)
        if self.R.get("gems"):
            self.gems += WISH_GEMS
            self.gems_earned += WISH_GEMS
        if j is not None:  # handlers.ClaimWish (CODE): a claim restarts the timer only from the cap or a stopped timer
            s = self.slots[i]
            was_cap = len(s[0]) >= 2
            s[0].pop(j)
            if was_cap or s[1] <= 0:
                s[1] = self.t + GOAL_REFILL
            return
        self.goals[i] = self.t + GOAL_REFILL + self.rng.expovariate(1 / self.R.get("goal_mean", GOAL_MEAN))

    def buy_land(self):
        self.act(N_LAND)
        self.coins -= self.M["land"][self.land_lv]
        self.land_lv += 1
        self.add_land(self.land_lv)
        self.o["land"][self.land_lv] = self.t
        self.xp += F.XP_LAND
        self.level_up()

    def charter(self):
        k = self.charters + 1
        fee = self.fee()
        before = self.coins
        pr_before = {r: self.price(r) for r in self.order}
        if not self.driver:
            self.act(N_CHARTER - 1)  # open the panel; the Charter happens at the confirm
            before = self.coins
        self.coins = 0.0 if self.R["coin"] == "reset" else self.coins - fee
        if self.R["steps"] == "reset":
            for r in self.steps:
                self.steps[r] = 0
        self.charters = k
        if self.R.get("gems") and k <= len(REBIRTH_GEMS):  # Rules.payRebirthGems (CODE): once per Rebirth
            self.gems += REBIRTH_GEMS[k - 1]
            self.gems_earned += REBIRTH_GEMS[k - 1]
        self.run_start = self.t
        self.chasing = False
        self.o["ch"].append(self.t)
        self.o["ch_info"].append(dict(t=self.t, before=before, after=self.coins, rate=self.rate(), fee=fee,
                                      pb=pr_before, pa={r: self.price(r) for r in self.order}, new2=0,
                                      std=dict(), level=self.level, distinct=len(self.owned),
                                      void_coins=self.o["void_coins"], gems=self.gems, claims=self.o["claims"]))
        if self.R["void"] and self.R["void"]["unlock"] == k:
            self.o["void_open"] = self.t
        if not self.driver:
            self.act(1)

    def do_buy(self, r):
        p = self.price(r)
        self.lineup()
        if self.coins < p or self.bought.get(r, 0) >= self.lu[self.win()].get(r, 0) or len(self.shelf) >= F.SHELF_CAP:
            self.act(1)
            return False
        self.coins -= p  # the egg is charged at the click; the pace follows (end of this function)
        self.steps[r] += 1
        self.bought[r] = self.bought.get(r, 0) + 1
        self.shelf.append(r)
        self.o["buys"][r] = self.o["buys"].get(r, 0) + 1
        self.o["first_buy"].setdefault(r, self.t)
        if sum(self.o["buys"].values()) == 1:
            self.coins += self.M["tut"]["first_egg"]
        if self.o["ch_info"]:
            ci = self.o["ch_info"][-1]
            ci["std"][r] = ci["std"].get(r, 0) + 1
            if self.t - ci["t"] <= 120 and self.rows[r]["tier"] == self.charters:
                ci["new2"] += 1
        if r == "Void":
            self.o["void_buys"] += 1
            self.o["void_coins"] += p  # coins the old coin-priced Void row absorbed
        elif self.o["void_open"] is not None:
            self.o["std_after_void"] += 1
        self.act(1)
        return True

    # -------------------------------------------------------------- driver (calibration only)
    def driver_best(self):
        if len(self.shelf) >= F.SHELF_CAP:
            return None
        lu = self.lineup()
        best = None
        for r in self.order:
            if not self.unlocked(r) or self.bought.get(r, 0) >= lu.get(r, 0):
                continue
            p = self.price(r)
            if p <= self.coins and (best is None or p > best[1]):
                best = (r, p)
        return best

    def driver_trip(self):
        self.act(N_TRIP_IN)
        for _ in range(12):
            b = self.driver_best()
            if not b:
                break
            if not self.do_buy(b[0]):
                break
        self.act(N_TRIP_OUT)

    def driver_step(self):
        ready = [i for i, n in enumerate(self.nests) if n is not None and n[1] <= self.t]
        if ready:
            return self.hatch(ready[0])
        if self.shelf and None in self.nests:
            return self.load()
        if self.goals:
            for i, g in enumerate(self.goals):
                if g <= self.t:
                    return self.claim(i)
        land_ok = (self.land_lv < 5 and self.free() <= 8 and self.coins >= self.M["land"][self.land_lv])
        if self.buyer == "driver_q22" and land_ok:
            return self.buy_land()
        if self.driver_best():
            return self.driver_trip()
        if self.buyer == "driver_b42" and land_ok:
            return self.buy_land()
        self.act(1)

    # -------------------------------------------------------------- players
    def p_new(self, r):
        pool = self.M["pools"][r]
        tot = sum(w for _, w in pool)
        return sum(w for b, w in pool if b not in self.owned) / tot

    def collecting(self):
        return self.buyer in ("collector", "book") or self.chasing

    def target_book_row(self):
        """`book` buyer: the first unlocked ladder row whose theme Book is not complete."""
        for r in ROWS:
            if self.unlocked(r) and self.p_new(r) > 0:
                return r
        return None

    def pick(self, coins):
        """('buy', row) | ('wait', s) | None"""
        rate = self.rate()
        fee = self.fee()
        if self.meter_ok() and fee - coins <= rate * SAVE_MIN:
            return None  # saving for the Charter
        avail = coins
        room = self.free() - self.pending()
        if self.land_lv < 5 and room <= 8 and self.M["land"][self.land_lv] <= LAND_RESERVE_MIN * rate:
            avail -= self.M["land"][self.land_lv]
        weakest = None
        if room <= 0 and self.grid:
            weakest = min(r[0][2] for r in self.grid.values())
        lu = self.lineup()
        k = min(self.charters, len(TARGET_LEN) - 1)
        left = max(2.0, (self.run_start + 60 * TARGET_LEN[k] - self.t) / 60)
        cands = []
        mult = self.mult()
        tgt = self.target_book_row() if self.buyer == "book" else None
        for r in self.order:
            if not self.unlocked(r) or self.bought.get(r, 0) >= lu.get(r, 0):
                continue
            e = self.eggs[r]
            p = self.price(r)
            if self.collecting():
                pn = self.p_new(r)
                if pn > 0:
                    cands.append(((2 if r == tgt else 1, pn, -p), r, p))
                    continue
            v = e["E"] if weakest is None else sum(q * max(0.0, x - weakest) for q, x in e["dist"])
            v *= mult
            if v > 0 and p / v < left:
                cands.append(((0, e["E"], 0), r, p))
        cands.sort(reverse=True)
        for _, r, p in cands:
            if p <= avail:
                return ("buy", r)
            if rate > 0 and (p - avail) / rate * 60 <= (WAIT_NEW if self.steps[r] == 0 else SHOP_WAIT):
                return ("wait", (p - avail) / rate * 60)
        return None

    def player_trip(self):
        self.act(N_TRIP_IN)
        waited = 0.0
        while len(self.shelf) < F.SHELF_CAP:
            ch = self.pick(self.coins)
            if ch is None:
                break
            if ch[0] == "wait":
                if waited + ch[1] > SHOP_WAIT_VISIT:
                    break
                self.advance(ch[1] + 0.01)
                waited += ch[1] + 0.01
                continue
            if not self.do_buy(ch[1]):
                break
        self.act(N_TRIP_OUT)

    def book_pick(self):
        """collector: the cheapest missing pick of any book it can pay (the game's own `cheapestMissing` hint)."""
        best = None
        for th, n in self.stamps.items():
            for b in self.M["books"].get(th, ()):
                if b in self.owned:
                    continue
                c = PICK_COST.get(self.info[b][7])
                if c is not None and c <= n and (best is None or c < best[0]):
                    best = (c, th, b)
        return best

    def book_done(self, th):
        return self.theme_owned(th) == len(self.M["books"][th])

    def gem_want(self):
        """the gem row this player buys next, or None (ASSUMED policies; a gem egg is bought only when affordable)"""
        # void_first: every gem saved for the Void Egg (none spent before Rebirth 1) until the Void Book is full, then
        # Christmas; xmas_first: Christmas until its Book is full, then Void
        order = ("Christmas", "Void") if self.R.get("gem_policy") == "xmas_first" else ("Void", "Christmas")
        for r in order:
            if r in self.gem_rows and not self.book_done(self.eggs[r]["theme"]):
                return r if self.unlocked(r) else None
        return None

    def gem_step(self):
        """buy one gem egg when the wanted row is affordable, in stock this window and the shelf has room (Shop.canBuy)"""
        r = self.gem_want()
        if r is None or self.gems < self.rows[r]["gems"] or len(self.shelf) >= F.SHELF_CAP:
            return False
        lu = self.lineup()
        if self.bought.get(r, 0) >= lu.get(r, 0):
            return False
        self.act(N_TRIP_IN)
        self.gems -= self.rows[r]["gems"]
        self.bought[r] = self.bought.get(r, 0) + 1
        self.shelf.append(r)
        self.o["gem_buys"][r] = self.o["gem_buys"].get(r, 0) + 1
        self.o["gem_first"].setdefault(r, self.t)
        if r == "Void":
            self.o["void_buys"] += 1
        self.act(1 + N_TRIP_OUT)
        return True

    def gem_pick(self):
        """Void / Christmas stamps on the cheapest missing building (Blueprint.cheapestMissing; THEME_PICK_COST)"""
        for th in ("void", "christmas"):
            n = self.stamps.get(th, 0)
            miss = [b for b in self.M["books"].get(th, ()) if b not in self.owned]
            if not miss:
                continue
            b = min(miss, key=lambda b: PICK_COST.get(self.info[b][7], INF))
            c = PICK_COST.get(self.info[b][7])
            if c is not None and c <= n:
                self.act(N_PICK)
                self.stamps[th] -= c
                self.gain(self.info[b], False)
                self.storage.append(self.info[b])
                return True
        return False

    def player_step(self):
        ck = self.charters
        if ck not in self.o["cready"] and self.coins >= self.fee():
            self.o["cready"][ck] = self.t
        if ck not in self.o["mready"] and self.meter_ok():
            self.o["mready"][ck] = self.t
        if self.eligible():
            return self.charter()
        if not self.meter_ok() and self.coins >= self.fee():
            self.chasing = True  # the button says what is missing: chase it
        saving = self.meter_ok() and self.fee() - self.coins <= self.rate() * SAVE_MIN
        if (self.land_lv < 5 and self.free() - self.pending() <= 8 and not saving
                and self.coins >= self.M["land"][self.land_lv]):
            return self.buy_land()
        ready = [i for i, n in enumerate(self.nests) if n is not None and n[1] <= self.t]
        if ready:
            return self.hatch(min(ready, key=lambda i: self.nests[i][1]))
        if self.shelf and None in self.nests:
            return self.load()
        if self.storage and self.free() > 0:
            bi = max(self.storage, key=lambda b: b[2])
            self.storage.remove(bi)
            return self.place_new(bi, 2)
        if self.collecting():
            bp = self.book_pick()
            if bp:
                c, th, b = bp
                self.act(N_PICK)
                self.stamps[th] -= c
                self.gain(self.info[b], False)
                self.storage.append(self.info[b])
                return
        if self.gem_rows and self.gem_step():
            return
        if self.R.get("gem_picks") and self.gem_pick():
            return
        if self.slots is not None:
            self.goal_refill()
            for i, s in enumerate(self.slots):
                for j, g in enumerate(s[0]):
                    if g <= self.t:
                        return self.claim(i, j)
        elif self.goals:
            for i, g in enumerate(self.goals):
                if g <= self.t:
                    return self.claim(i)
        if len(self.shelf) < F.SHELF_CAP:
            proj = self.coins + self.rate() * (N_TRIP_IN * (self.pace + OVH)) / 60
            ch = self.pick(proj)
            if ch is not None and (ch[0] == "buy" or ch[1] <= N_TRIP_IN * self.pace):
                return self.player_trip()
        self.advance(IDLE_PLAYER)

    def run(self, stop_after=None):
        off = self.R.get("offline")  # (leave at s, away s): one return with Economy's offline pay (25 %, <= 4 h)
        while self.t < self.horizon:
            if stop_after is not None and self.charters >= stop_after:
                break
            if off and "offline_pay" not in self.o and self.t >= off[0]:
                pay = self.rate() * F.OFFLINE_RATE * min(off[1], F.OFFLINE_CAP) / 60
                self.coins += pay
                self.o["offline_pay"] = pay
            if self.driver:
                self.driver_step()
            else:
                self.player_step()
        o = self.o
        o["end"] = self.t
        return o


def one(job):
    rules, buyer, pace, seed, horizon, stop_after = job
    return Sim(rules, buyer, pace, seed, horizon).run(stop_after)


POOL = None


def many(rules, buyer, pace, n, horizon=5400, stop_after=None, seed=1):
    jobs = [(rules, buyer, pace, seed * 100003 + i, horizon, stop_after) for i in range(n)]
    if POOL is None:
        return [one(j) for j in jobs]
    return POOL.map(one, jobs, chunksize=max(1, n // 96))


# ===================================================================================================== reporting helpers
def q(xs, p):
    xs = sorted(INF if x is None else x for x in xs)
    return xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))]


def mmss(s):
    if s is None or s == INF:
        return "never"
    s = int(round(s))
    return "%d:%02d" % (s // 60, s % 60)


def big(v):
    if v is None or v == INF:
        return "never"
    for lim, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(v) >= max(lim, 1e4):
            return ("%.3g" % (v / lim)) + suf
    return "%.0f" % v


def three(xs, f=mmss):
    return "%s (%s / %s)" % (f(q(xs, .5)), f(q(xs, .1)), f(q(xs, .9)))


def share(xs, cond):
    return sum(1 for x in xs if x is not None and x != INF and cond(x)) / max(1, len(xs))


def ch(res, k):
    return [r["ch"][k - 1] if len(r["ch"]) >= k else None for r in res]


def gap(res, k):
    return [r["ch"][k - 1] - r["ch"][k - 2] if len(r["ch"]) >= k else None for r in res]


def mark(res, m, i):
    return [r["marks"][m][i] if m in r["marks"] else None for r in res]


def first_row(res, row):
    return [r["first_buy"].get(row) for r in res]


def hdr(title):
    print()
    print("### " + title)
    print()


# ===================================================================================================== 1. calibration
MEASURED = {  # B42 (Part 1) and Q22 (Part 2) automated runs, driver time (PLAY + HOOK)
    4.0: dict(fifth=["3:29", "3:29"], c1=["12:30", "13:54"], c2=["34:34", "31:57"], g2=["22:04", "18:03"],
              c3=["not in 65 min", "not in 65 min"], hb3=[4, 4], hb10=[14, 15], hb30=[46, 46], hb60=[96, 95],
              inc10=[1289, 1262], inc30=[129107, 154000], cont=["4:21", "4:21"], cyb=["13:26", "15:19"],
              vic=["22:35", "22:15"], lv5=["9:32", "9:04"], lv7=["19:29", "19:29"]),
    2.5: dict(fifth=["2:06"], c1=["11:11"], hb3=[6], hb10=[22], inc10=[2522], cont=["4:35"], lv5=["9:08"]),
    8.0: dict(fifth=["6:41"], c1=["not in 12 min"], hb3=[1], hb10=[6], inc10=[114], cont=["9:30"]),
}


def calibrate(n):
    hdr("Calibration: driver replica vs the measured runs (SIM vs PLAY); today's fees 7,000 / 800,000 / 2B")
    rs = ruleset(**PLAIN)
    print("| Measure | pace | Measured (B42 / Q22) | Replica, B42 land rule | Replica, Q22 land rule | "
          "S01 model (old) |")
    print("|---|---|---|---|---|---|")
    s01 = {4.0: dict(fifth="2:11", c1="10:29", g2="20:59", hb10="21", inc10="3,175", cont="3:25"),
           2.5: dict(fifth="1:35", c1="9:16", hb10="25", inc10="3,700", cont="2:59"),
           8.0: dict(fifth="3:38", c1="14:55", hb10="12", inc10="964", cont="5:45")}
    out = {}
    for pace in (4.0, 2.5, 8.0):
        hz = 3900 if pace == 4.0 else 1500
        a = many(rs, "driver_b42", pace, n, hz)
        b = many(rs, "driver_q22", pace, n, hz)
        out[pace] = (a, b)
        me = MEASURED[pace]
        ss = s01[pace]
        lines = [("5th bought egg hatched", "fifth", lambda res: three([r["fifth"] for r in res])),
                 ("bought eggs hatched by 3 min", "hb3", lambda res: three(mark(res, 180, 2), lambda v: "%d" % v)),
                 ("bought eggs hatched by 10 min", "hb10", lambda res: three(mark(res, 600, 2), lambda v: "%d" % v)),
                 ("income/min at 10 min", "inc10", lambda res: three(mark(res, 600, 1), big)),
                 ("first Contemporary bought", "cont", lambda res: three(first_row(res, "Contemporary"))),
                 ("City Level 5", "lv5", lambda res: three([r["lvl"].get(5) for r in res])),
                 ("Charter 1 (rebirth 1) payable", "c1", lambda res: three(ch(res, 1)))]
        if pace == 4.0:
            lines += [("bought eggs hatched by 30 min", "hb30", lambda res: three(mark(res, 1800, 2), lambda v: "%d" % v)),
                      ("bought eggs hatched by 60 min", "hb60", lambda res: three(mark(res, 3600, 2), lambda v: "%d" % v)),
                      ("income/min at 30 min", "inc30", lambda res: three(mark(res, 1800, 1), big)),
                      ("first Cyberpunk bought", "cyb", lambda res: three(first_row(res, "Cyberpunk"))),
                      ("first Victorian bought", "vic", lambda res: three(first_row(res, "Victorian"))),
                      ("City Level 7 (nest 5)", "lv7", lambda res: three([r["lvl"].get(7) for r in res])),
                      ("Charter 2 payable", "c2", lambda res: three(ch(res, 2))),
                      ("gap 1 -> 2", "g2", lambda res: three(gap(res, 2))),
                      ("Charter 3 payable", "c3", lambda res: three(ch(res, 3)))]
        for lab, key, f in lines:
            m = me.get(key)
            mtxt = " / ".join(big(x) if isinstance(x, (int, float)) else x for x in m) if m else "-"
            print("| %s | %s | %s | %s | %s | %s |" % (lab, pace, mtxt, f(a), f(b), ss.get(key, "-")))
    # inside-the-band check
    a, b = out[4.0]
    ok = []
    for lab, xs, lo, hi in (("C1 p10-p90 covers 12:30 and 13:54", ch(a, 1) + ch(b, 1), 750, 834),
                            ("fifth within 3 s of 3:29", [r["fifth"] for r in a], 212, 206)):
        ok.append("%s: %s" % (lab, "YES" if q(xs, .1) <= lo and q(xs, .9) >= hi else "NO (%s-%s)" % (
            mmss(q(xs, .1)), mmss(q(xs, .9)))))
    print()
    print("Band check (SIM): " + "; ".join(ok))
    return out


# ===================================================================================================== 2. collection
def collection(n):
    hdr("Collection: when each milestone happens; 3 buyers x 3 paces (coins-only Charter at today's 7,000 / 800,000 / "
        "2B, SOFT coin rule; median (p10 / p90); 'never' = not within 90 min)")
    rs = ruleset(**SOFT)
    B = ("payback", "collector", "book")
    res = {(b, p): many(rs, b, p, n, 5400) for b in B for p in PACES}
    rows = [("%d different buildings owned (the 2 starters count)" % k, lambda r, k=k: r["distinct"].get(k))
            for k in (5, 10, 13, 15, 20)]
    rows += [("Suburban Book complete (12/12)", lambda r: r["book"].get("suburban")),
             ("Suburban + Contemporary Books complete", lambda r: max(r["book"]["suburban"], r["book"]["contemporary"])
              if "suburban" in r["book"] and "contemporary" in r["book"] else None)]
    rows += [("City Level %d" % L, lambda r, L=L: r["lvl"].get(L)) for L in (4, 5, 6, 7, 8, 10)]
    rows += [("Charter 1 (coins only, 7,000)", lambda r: r["ch"][0] if r["ch"] else None),
             ("Charter 2 (800,000)", lambda r: r["ch"][1] if len(r["ch"]) > 1 else None),
             ("Charter 3 (2B)", lambda r: r["ch"][2] if len(r["ch"]) > 2 else None)]
    for pace in PACES:
        print()
        print("**%.1f s per action**" % pace)
        print()
        print("| Milestone | " + " | ".join(B) + " |")
        print("|---|---|---|---|")
        for lab, f in rows:
            print("| %s | %s |" % (lab, " | ".join(three([f(r) for r in res[(b, pace)]]) for b in B)))
        print("| different buildings owned at 10:00 | %s |" % " | ".join(
            three(mark(res[(b, pace)], 600, 4), lambda v: "%d" % v) for b in B))
        print("| City Level at 10:00 | %s |" % " | ".join(
            three(mark(res[(b, pace)], 600, 5), lambda v: "%d" % v) for b in B))
        print("| Suburban Book entries owned at 10:00 (of 12) | %s |" % " | ".join(
            three(mark(res[(b, pace)], 600, 6), lambda v: "%d" % v) for b in B))
    return res


# ===================================================================================================== 2b. eligibility
ELIG = [("A coins only", ("coins",)), ("B1 own 10 different buildings", ("distinct", 10)),
        ("B2 own 12 different buildings", ("distinct", 12)), ("B3 Suburban Book 7 of 12", ("book", "suburban", 7)),
        ("B4 Suburban Book 12 of 12", ("book", "suburban", 12)), ("C1 City Level 5", ("level", 5)),
        ("C2 City Level 6", ("level", 6))]


def fit_f1(base_rules, buyer, pace, target, n, lo=500, hi=200000):
    """bisection (log) on F1 so the median Charter 1 time is `target` s. Returns (fee, results)."""
    for _ in range(14):
        mid = math.sqrt(lo * hi)
        rs = dict(base_rules, fees=[mid] + base_rules["fees"][1:])
        m = q(ch(many(rs, buyer, pace, n, 1500, stop_after=1), 1), .5)
        if m > target:
            hi = mid
        else:
            lo = mid
    fee = round_fee(math.sqrt(lo * hi))
    return fee


def round_fee(x):
    e = 10 ** max(0, int(math.floor(math.log10(x))) - 1)
    return int(round(x / e) * e)


def eligibility(n):
    hdr("Charter 1 under eligibility rules A / B / C. F1 refitted per rule so the 4 s payback buyer's MEDIAN is 10:00 "
        "(SOFT coin rule); 'fit floor' = no fee reaches 10:00 because the meter, not coins, is the limit")
    print("| Rule | F1 | buyer | C1 at 2.5 s | C1 at 4 s | C1 at 8 s | 4 s: share of runs <= 11:00 | 4 s unlucky decile "
          "(p90) | 4 s: meter is the last thing missing |")
    print("|---|---|---|---|---|---|---|---|---|")
    out = {}
    for lab, e in ELIG:
        base = ruleset(**SOFT, elig=[e] + [("coins",)] * 3)
        f1 = fit_f1(base, "payback", 4.0, 600, max(300, n // 5))
        floor = f1 <= 600
        for fee, buyers in ((7000, ("payback",)), (f1, ("payback", "collector", "book"))):
            rs = dict(base, fees=[fee] + FEES_NOW[1:])
            for buyer in buyers:
                res = {p: many(rs, buyer, p, n, 3600, stop_after=1) for p in PACES}
                c4 = ch(res[4.0], 1)
                out[(lab, fee, buyer)] = res
                lim = [1 if r["mready"].get(0, INF) > r["cready"].get(0, INF) else 0 for r in res[4.0]]
                print("| %s | %s | %s | %s | %s | %s | %.0f %% | %s | %.0f %% |" % (
                    lab, "{:,}".format(fee) + (" (fit floor)" if fee == f1 and floor else " (fit)" if fee == f1 else ""),
                    buyer, three(ch(res[2.5], 1)), three(c4), three(ch(res[8.0], 1)),
                    100 * share(c4, lambda x: x <= 660), mmss(q(c4, .9)),
                    100 * share(lim, lambda v: v > 0)))
    return out


# ===================================================================================================== fee fitting
def fit_fees(base, n, buyer="payback", pace=4.0, targets=(600, 1200, 2400)):
    """F1 so the median C1 = 10:00, then F2 so the median gap = 20:00, then F3 so the median gap = 40:00."""
    fees = list(base["fees"])
    for k in range(3):
        lo, hi = (500, 1e6) if k == 0 else (fees[k - 1], fees[k - 1] * 1e5)
        for _ in range(16):
            mid = math.sqrt(lo * hi)
            rs = dict(base, fees=fees[:k] + [mid] + fees[k + 1:])
            res = many(rs, buyer, pace, n, int(sum(targets[:k + 1]) * 2.2) + 600, stop_after=k + 1)
            v = q(ch(res, 1), .5) if k == 0 else q(gap(res, k + 1), .5)
            if v > targets[k]:
                hi = mid
            else:
                lo = mid
        fees[k] = round_fee(math.sqrt(lo * hi))
    return fees


def describe(rs, n, title, horizon=6000, buyers=("payback", "collector", "book", "driver_q22"), stop=3):
    hdr(title)
    print("Fees: " + " / ".join(big(f) for f in rs["fees"]) + "; coin rule %s; steps %s; income bonus %s; eligibility %s; "
          "Void %s" % (rs["coin"], rs["steps"], rs["bonus"], " / ".join(str(e) for e in rs["elig"]),
                       "Charter %d" % rs["void"]["unlock"] if rs["void"] else "none"))
    print()
    cols = ["5th bought hatch"] + ["C%d" % (k + 1) + ("" if k == 0 else " (median gap)") for k in range(stop)]
    print("| buyer | pace | " + " | ".join(cols) + " | Standard eggs bought per run | owned different at each C | "
          "meter last missing at C1 / C2 / C3 |")
    print("|---|---|" + "---|" * (len(cols) + 3))
    out = {}
    for b in buyers:
        for p in PACES:
            res = many(rs, b, p, n, horizon, stop_after=stop)
            out[(b, p)] = res
            cells = [three([r["fifth"] for r in res]), three(ch(res, 1))]
            for k in range(2, stop + 1):
                cells.append("%s (%s)" % (three(ch(res, k)), mmss(q(gap(res, k), .5))))
            runs = []
            for k in range(stop):
                xs = []
                for r in res:
                    if k == 0:
                        d = {row: r["buys"].get(row, 0) - sum(ci["std"].get(row, 0) for ci in r["ch_info"])
                             for row in ROWS}
                    elif len(r["ch_info"]) >= k:
                        d = r["ch_info"][k - 1]["std"]
                    else:
                        xs.append(None)
                        continue
                    xs.append(sum(v for kk, v in d.items() if kk != "Void"))
                runs.append("%d" % q(xs, .5) if q(xs, .5) != INF else "-")
            dist = []
            for k in range(stop):
                v = q([r["ch_info"][k]["distinct"] if len(r["ch_info"]) > k else None for r in res], .5)
                dist.append("%d" % v if v != INF else "-")
            bind = []
            for k in range(min(3, stop)):
                xs = [1 if r["mready"].get(k, INF) > r["cready"].get(k, INF) else 0 for r in res
                      if len(r["ch_info"]) > k]
                bind.append("%.0f %%" % (100 * sum(xs) / len(xs)) if xs and not b.startswith("driver") else "-")
            print("| %s | %s | %s | %s | %s | %s |" % (b, p, " | ".join(cells), " / ".join(runs), " / ".join(dist),
                                                     " / ".join(bind)))
    return out


# ===================================================================================================== 3. coin rule
def coinrule(n, plain_fees, rec):
    hdr("Coin rule: (i) coins reset to 0 vs (ii) pay the fee and keep the rest. 'new-row eggs' = eggs of the two rows "
        "the Charter just opened, bought in the first 2 minutes after it")
    scen = [("coins only, continuous play", dict(elig=[("coins",)] * 4, fees=plain_fees), ("payback", "collector")),
            ("recommended meters, continuous play", dict(elig=rec["elig"], fees=rec["fees"]), ("payback", "collector")),
            ("coins only, away 2 h at 8:00 then back", dict(elig=[("coins",)] * 4, fees=plain_fees,
                                                           offline=(480, 7200)), ("payback",)),
            ("coins only, away 20 h at 25:00 then back", dict(elig=[("coins",)] * 4, fees=plain_fees,
                                                             offline=(1500, 72000)), ("payback",))]
    print("| scenario | rule | buyer | pace | coins before C1 | coins right after C1 | new-row eggs in 2 min after C1 | "
          "coins right after C2 | new-row eggs in 2 min after C2 | C2 | C3 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for lab, kw, buyers in scen:
        for coin in ("reset", "keep"):
            rs = ruleset(**dict(kw, coin=coin))
            for b in buyers:
                for p in PACES:
                    res = many(rs, b, p, n, 6000, stop_after=3)

                    def ci(k, key):
                        return [r["ch_info"][k][key] if len(r["ch_info"]) > k else None for r in res]
                    print("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                        lab, "reset to 0" if coin == "reset" else "pay fee, keep rest", b, p, three(ci(0, "before"), big),
                        three(ci(0, "after"), big), three(ci(0, "new2"), lambda v: "%d" % v),
                        three(ci(1, "after"), big), three(ci(1, "new2"), lambda v: "%d" % v), three(ch(res, 2)),
                        three(ch(res, 3))))


# ===================================================================================================== 4. steps
def steps(n, rec):
    hdr("Repeat egg prices: steps kept vs reset at each Charter (recommended rules otherwise; same fees %s)"
        % " / ".join(map(big, rec["fees"][:3])))
    for st in ("keep", "reset"):
        rs = dict(rec, steps=st)
        res = many(rs, "payback", 4.0, n, 6000, stop_after=3)
        print("**steps %s**, payback buyer 4 s: C1 %s, C2 %s (gap %s), C3 %s (gap %s)" % (
            st, three(ch(res, 1)), three(ch(res, 2)), three(gap(res, 2)), three(ch(res, 3)), three(gap(res, 3))), end="")
        for p in (2.5, 8.0):
            r2 = many(rs, "payback", p, n, 6000, stop_after=3)
            print("; %.1f s: C1 %s, gaps %s / %s" % (p, mmss(q(ch(r2, 1), .5)), mmss(q(gap(r2, 2), .5)),
                                                    mmss(q(gap(r2, 3), .5))), end="")
        print()
        print()
        print("| Charter | " + " | ".join(ROWS) + " |")
        print("|---|" + "---|" * len(ROWS))
        for k in range(3):
            infos = [r["ch_info"][k] for r in res if len(r["ch_info"]) > k]
            if not infos:
                continue
            cells = []
            for row in ROWS:
                b = q([i["pb"][row] for i in infos], .5)
                a = q([i["pa"][row] for i in infos], .5)
                cells.append("%s -> %s" % (big(b), big(a)))
            print("| %d (median next price before -> after) | %s |" % (k + 1, " | ".join(cells)))
        print()
        print("| run (median eggs bought) | " + " | ".join(ROWS) + " | all Standard |")
        print("|---|" + "---|" * 9)
        for k in range(3):
            if k == 0:
                per = [{row: r["buys"].get(row, 0) - sum(ci["std"].get(row, 0) for ci in r["ch_info"])
                        for row in ROWS} for r in res if r["ch_info"]]
            else:
                per = [r["ch_info"][k - 1]["std"] for r in res if len(r["ch_info"]) > k]
            if not per:
                continue
            print("| %d | %s | %d |" % (k + 1, " | ".join("%d" % q([d.get(row, 0) for d in per], .5) for row in ROWS),
                                        q([sum(d.values()) for d in per], .5)))
        print()
    f = fit_fees(dict(rec, steps="reset"), max(300, n // 4))
    print("Fees refitted for steps reset (payback 4 s, same targets): %s" % " / ".join(map(big, f)))
    return f


# ===================================================================================================== 5. income
def income(n, rec):
    hdr("Income: no bonus vs +25 %% per Charter (additive), recommended rules otherwise, same fees %s"
        % " / ".join(map(big, rec["fees"][:3])))
    print("| bonus | pace | C1 | gap 1->2 | gap 2->3 | income/min just after C1 (multiplier included) | just after C2 |")
    print("|---|---|---|---|---|---|---|")
    for bonus in (0.0, 0.25):
        rs = dict(rec, bonus=bonus)
        for p in PACES:
            res = many(rs, "payback", p, n, 6000, stop_after=3)
            r1 = [r["ch_info"][0]["rate"] if r["ch_info"] else None for r in res]
            r2 = [r["ch_info"][1]["rate"] if len(r["ch_info"]) > 1 else None for r in res]
            print("| %s | %s | %s | %s | %s | %s | %s |" % (
                "+25 %" if bonus else "none", p, three(ch(res, 1)), three(gap(res, 2)), three(gap(res, 3)),
                three(r1, big), three(r2, big)))
    f = fit_fees(dict(rec, bonus=0.25), max(300, n // 4))
    print()
    print("Fees refitted with +25 %% (payback 4 s, same targets): %s" % " / ".join(map(big, f)))
    return f


# ===================================================================================================== 7. Void
def void_odds(trials=200000, seed=7):
    """exact chance per rarity; eggs to own one chosen building and all seven, hatch only and with Book picks
    (Void book: new +1 stamp, duplicate +2; picks L 25 / M 40 / C 50, the cheapest missing first)."""
    tot = sum(w for *_, w in VOID_POOL)
    pr = {}
    for b, fam, rar, w in VOID_POOL:
        pr[rar] = pr.get(rar, 0) + w / tot
    out = dict(rarity=pr)
    # one chosen building, hatch only: geometric
    for rar, p in (("Legendary", .22), ("Mythic", .12), ("Celestial", .05)):
        out["one_" + rar] = (1 / p, math.ceil(math.log(0.1) / math.log(1 - p)))
    # all seven, hatch only: E[T] = sum_n P(T > n), inclusion-exclusion over subsets
    ps = [w / tot for *_, w in VOID_POOL]
    subs = []
    for mask in range(1, 1 << 7):
        s = sum(ps[i] for i in range(7) if mask >> i & 1)
        subs.append((bin(mask).count("1"), s))

    def p_done(nn):
        return 1 - sum((-1) ** (c + 1) * (1 - s) ** nn for c, s in subs)
    e, nn, p90 = 0.0, 0, None
    while True:
        pd = p_done(nn)
        if p90 is None and pd >= 0.9:
            p90 = nn
        e += 1 - pd
        nn += 1
        if pd > 1 - 1e-12:
            break
    out["all_hatch"] = (e, p90)
    # with picks (simulation)
    rng = random.Random(seed)
    cum, acc = [], 0
    for b, fam, rar, w in VOID_POOL:
        acc += w
        cum.append((acc / tot, b, rar))
    cost = {b: PICK_COST[rar] for b, _, rar, _ in VOID_POOL}
    one = {"Legendary": "void_stargazer_cottage", "Mythic": "void_aurora_lofts", "Celestial": "void_constellation_spire"}
    res_one = {k: [] for k in one}
    res_all = []
    for _ in range(trials):
        for rar, target in one.items():  # save every stamp for the one building
            owned, st, k = set(), 0, 0
            while target not in owned:
                k += 1
                x = rng.random()
                b = next(bb for c, bb, _ in cum if x < c)
                st += 2 if b in owned else 1
                owned.add(b)
                if target not in owned and st >= cost[target]:
                    owned.add(target)
            res_one[rar].append(k)
        owned, st, k = set(), 0, 0
        while len(owned) < 7:
            k += 1
            x = rng.random()
            b = next(bb for c, bb, _ in cum if x < c)
            st += 2 if b in owned else 1
            owned.add(b)
            while True:
                miss = [bb for bb in cost if bb not in owned]
                if not miss:
                    break
                c = min(miss, key=lambda bb: cost[bb])
                if st >= cost[c]:
                    st -= cost[c]
                    owned.add(c)
                else:
                    break
        res_all.append(k)
    for rar in one:
        xs = res_one[rar]
        out["one_pick_" + rar] = (sum(xs) / len(xs), q(xs, .9), max(xs))
    out["all_pick"] = (sum(res_all) / len(res_all), q(res_all, .9), max(res_all))
    return out




def void_unit():
    """expected base income of one Void hatch per unit of theme factor (no stars)."""
    tot = sum(w for *_, w in VOID_POOL)
    return sum(F.INCOME[rar] * w / tot for _, _, rar, w in VOID_POOL)


VOID_PROPOSALS = {  # unlock charter -> PROPOSAL. price ~ 8 min of the median 4 s income in the middle of the run it
    # opens in; factor so one egg pays back in ~30 min (C1, C2) / ~38 min (C3, C4), longer than every Standard row
    1: dict(unlock=1, base=100000, step=0.10, smax=10, qty=(1, 2), hatch=180, first=90, factor=60),
    2: dict(unlock=2, base=15000000, step=0.10, smax=10, qty=(1, 2), hatch=180, first=90, factor=9000),
    3: dict(unlock=3, base=25000000000, step=0.10, smax=10, qty=(1, 2), hatch=180, first=90, factor=12000000),
    4: dict(unlock=4, base=50000000000, step=0.10, smax=10, qty=(1, 2), hatch=180, first=90, factor=25000000),
}


def payback_table(void):
    """minutes of income one egg costs (price / expected coins per minute of one hatch, no stars): Void vs Standard."""
    M = get_model(void)
    rows = [r for r in ROWS if M["rows"][r]["tier"] <= void["unlock"]] + ["Void"]
    cells = []
    for r in rows:
        d = M["rows"][r]
        E = M["eggs"][r]["E"]
        cells.append((r, E, d["base"] / E, F.price(d, 10) / E))
    return cells


def void(n, base_rules):
    hdr("Void Egg: odds (exact / SIM 200,000 trials)")
    od = void_odds()
    print("| Rarity | chance per egg | eggs to own ONE chosen building, hatch only: mean / p90 | with Book picks "
          "(all stamps saved for it): mean / p90 / worst |")
    print("|---|---|---|---|")
    for rar in ("Legendary", "Mythic", "Celestial"):
        a = od["one_" + rar]
        b = od["one_pick_" + rar]
        print("| %s | %.0f %% (each of its buildings %s) | %.1f / %d | %.1f / %d / %d |" % (
            rar, 100 * od["rarity"][rar], {"Legendary": "22 %", "Mythic": "12 %", "Celestial": "5 %"}[rar], a[0], a[1],
            b[0], b[1], b[2]))
    a, b = od["all_hatch"], od["all_pick"]
    print("| all seven | - | %.1f / %d | %.1f / %d / %d (cheapest missing pick first) |" % (a[0], a[1], b[0], b[1], b[2]))
    print()
    print("Expected base income of one Void hatch = %.1f x factor coins/min (66 %% Legendary 45, 24 %% Mythic 65, "
          "10 %% Celestial 90)." % void_unit())
    for k, vp in VOID_PROPOSALS.items():
        hdr("Void Egg unlocked at Charter %d (PROPOSAL: base %s, step %.2f x %d, qty %d-%d per window, hatch %d s "
            "(first %d), factor %s)" % (k, big(vp["base"]), vp["step"], vp["smax"], vp["qty"][0], vp["qty"][1],
                                         vp["hatch"], vp["first"], big(vp["factor"])))
        print("| Row | coins/min per hatch (E, no stars) | payback at base, min | payback at top price, min |")
        print("|---|---|---|---|")
        for r, E, pb0, pb1 in payback_table(vp):
            print("| %s | %s | %.1f | %.1f |" % (r, big(E), pb0, pb1))
        rs = dict(base_rules, void=vp)
        for b in ("payback", "collector"):
            res = many(rs, b, 4.0, n, int(sum([600, 1200, 2400, 4800][:k]) * 1.3) + 2400, stop_after=k + 1)
            opened = [r for r in res if r["void_open"] is not None]
            if not opened:
                print("\n%s 4 s: Void never opened in the horizon" % b)
                continue
            vb = [r["void_buys"] for r in opened]
            sb = [r["std_after_void"] for r in opened]
            fv = [r["first_buy"].get("Void", INF) - r["void_open"] for r in opened]
            nxt = ch(opened, k + 1)
            print("\n%s buyer, 4 s (%d runs; to the next Charter or the horizon): Void opens at %s; first Void egg %s "
                  "after it opens; Void eggs bought %s; Standard eggs bought after it opens %s; share of runs that "
                  "still buy Standard eggs %.0f %%; next Charter %s" % (
                      b, len(opened), three([r["void_open"] for r in opened]), three(fv),
                      three(vb, lambda v: "%d" % v), three(sb, lambda v: "%d" % v), 100 * share(sb, lambda v: v > 0),
                      three(nxt)))
    return od


# ===================================================================================================== F4
def f4(n, rs, gap_target=4800):
    """F4 (GUESS): fee so the median gap 3 -> 4 is 80 min (the owner's doubling pattern continued)."""
    fees = list(rs["fees"])
    lo, hi = fees[2], fees[2] * 1e6
    for _ in range(14):
        mid = math.sqrt(lo * hi)
        r2 = dict(rs, fees=fees[:3] + [mid])
        res = many(r2, "payback", 4.0, n, 600 + 1200 + 2400 + gap_target * 2 + 1200, stop_after=4)
        v = q(gap(res, 4), .5)
        if v > gap_target:
            hi = mid
        else:
            lo = mid
    return round_fee(math.sqrt(lo * hi))


# ===================================================================================================== selfcheck
def selfcheck():
    F.selfcheck()
    # FIT == live Tuning (so the imported FIT is the game's table)
    T = F.TUNING_SRC
    for r in ROWS:
        d = F.FIT["rows"][r]
        assert ("%s = { egg = \"%s\", base = %d," % (r, F.EGG_OF[r], d["base"])) in T, r
        e = F.EGGS[F.EGG_OF[r]]
        assert e["hatch"] == d["hatch"] and e["first"] == d["first"], r
    assert "REBIRTH_FEES = { %s }" % ", ".join("%d" % f for f in FEES_NOW) in T
    # M14 P3 gems (Tuning.luau after S1): goal / Rebirth gems and the two gem rows, flat, no coin price fields
    assert "REBIRTH_GEMS = { %s }," % ", ".join(map(str, REBIRTH_GEMS)) in T and "WISH_GEMS = %d," % WISH_GEMS in T
    assert ("Void = { egg = \"void\", gems = %d, chance = 1.00, qty = { %d, %d }, vendor = \"premium\", rebirths = %d }"
            % (VOID_GEMS["gems"], VOID_GEMS["qty"][0], VOID_GEMS["qty"][1], VOID_GEMS["unlock"])) in T
    assert ("Christmas = { egg = \"christmas\", gems = %d, chance = 1.00, qty = { %d, %d }, event = \"christmas\", "
            "vendor = \"santa\", rebirths = %d }" % (XMAS_GEMS["gems"], XMAS_GEMS["qty"][0], XMAS_GEMS["qty"][1],
                                                    XMAS_GEMS["unlock"])) in T
    for egg, d in (("void", VOID_GEMS), ("christmas", XMAS_GEMS)):
        assert F.EGGS[egg]["hatch"] == d["hatch"] and F.EGGS[egg]["first"] == d["first"], egg
    assert [(b, w) for b, _, _, w in VOID_POOL] == F.EGGS["void"]["weights"]
    assert all(F.BLD[b] == ("void", fam, rar) for b, fam, rar, _ in VOID_POOL)
    assert "THEME_PICK_COST = { Common = 5, Rare = 10, Legendary = 25, Mythic = 40, Celestial = 50 }" in T
    rb = F._src("src/server/Rules.luau")
    # the approved Charter (R13-32): pay the fee, keep the rest (the SOFT rule set models it)
    assert "profile.coins = plan.coinsAfter\n\tprofile.rebirths = plan.next" in rb
    # pools are only themed, Suburban book = 16, Contemporary = 14 (M14 Part 4: was 12 / 10)
    M = get_model(None)
    assert len(M["books"]["suburban"]) == 16 and len(M["books"]["contemporary"]) == 14
    # Void pool: only Legendary / Mythic / Celestial, odds 100 %
    assert sum(w for *_, w in VOID_POOL) == 1000
    assert {rar for _, _, rar, _ in VOID_POOL} == {"Legendary", "Mythic", "Celestial"}
    assert abs(void_unit() - 54.3) < 1e-9
    # determinism: same seed, same run
    rs = ruleset(**SOFT)
    a = Sim(rs, "payback", 4.0, 11, 900).run()
    b = Sim(rs, "payback", 4.0, 11, 900).run()
    assert a["ch"] == b["ch"] and a["fifth"] == b["fifth"]
    # driver opening: 52 actions to the 5th bought hatch (R13-13) -> 3:28-3:30 at 4 s
    d = Sim(ruleset(**PLAIN), "driver_q22", 4.0, 3, 400).run()
    assert 200 <= d["fifth"] <= 215, d["fifth"]
    # income never drops at a Charter (the grid is untouched; only coins / steps / multiplier change)
    s = Sim(ruleset(**dict(SOFT, bonus=0.25)), "payback", 4.0, 5, 2000)
    s.run(stop_after=1)
    before = s.base_rate
    assert s.o["ch_info"][0]["rate"] == before * 1.25 and len(s.grid) > 0
    print("selfcheck OK: fast_sim selfcheck, live tables, test-command rule, books, Void pool, determinism, "
          "driver opening %s" % mmss(d["fifth"]))


# ===================================================================================================== main
REC_ELIG = [("distinct", 10), ("distinct", 20), ("distinct", 35), ("distinct", 55)]  # PROPOSAL (SIM-checked)


def main():
    global POOL
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    if what == "selfcheck":
        selfcheck()
        return
    POOL = Pool()
    fit_n = max(300, n // 4)
    if what in ("calibrate", "all"):
        calibrate(n)
    if what in ("collection", "all"):
        collection(n)
    if what in ("eligibility", "all"):
        eligibility(n)
    if what in ("fit", "coinrule", "steps", "income", "void", "table", "all"):
        plain_fees = fit_fees(ruleset(**PLAIN), fit_n)
        rec = ruleset(**SOFT, elig=REC_ELIG)
        rec["fees"] = fit_fees(rec, fit_n)
        print("\nFITTED fees (SIM; payback buyer, 4 s, median targets 10:00 / +20:00 / +40:00; %d runs per probe): "
              "plain (coins only, reset to 0, steps kept, no bonus) %s; recommended (pay fee keep rest, steps kept, no "
              "bonus, meters own 10 / 20 / 35 / 55 different) %s" % (
                  fit_n, " / ".join(map(big, plain_fees[:3])), " / ".join(map(big, rec["fees"][:3]))))
    if what in ("fit", "all"):
        describe(ruleset(**PLAIN, fees=plain_fees), n, "Plain rule set (coins only, coins to 0, steps kept, no bonus), "
                 "fitted fees")
        describe(rec, n, "Recommended rule set, fitted fees")
        describe(ruleset(**PLAIN), n, "Plain rule set with today's fees 7,000 / 800,000 / 2B")
    if what in ("coinrule", "all"):
        coinrule(n, plain_fees, rec)
    if what in ("steps", "all"):
        steps(n, rec)
    if what in ("income", "all"):
        income(n, rec)
    if what in ("void", "all"):
        void(n, rec)
    if what in ("table", "all"):
        g4 = f4(fit_n, rec)
        print("\nF4 (GUESS, gap 3 -> 4 = 80 min for the 4 s payback buyer, recommended rules): %s" % big(g4))
        final = dict(rec, fees=rec["fees"][:3] + [g4], void=VOID_PROPOSALS[1])
        describe(final, n, "Draft approval table timings (recommended rules, fitted F1-F3, F4 guess, Void at Charter 1)",
                 horizon=600 + 1200 + 2400 + 4800 * 2, buyers=("payback", "collector", "book"), stop=4)
    if what in ("gems", "all"):  # M14 P3: the approved rules as built (fees, gem Void + gem Christmas, CODE goal slots)
        live = ruleset(**SOFT, void=VOID_GEMS, xmas=XMAS_GEMS, gems=True, gem_picks=True, goals="code")
        describe(live, n, "M14 P3 live rules: fees 2,500 / 410K / 700M, Void 60 gems, Christmas 15 gems, goals per CODE "
                 "(goal_mean %d s)" % GOAL_MEAN, horizon=4 * 3600, buyers=("payback", "collector"), stop=3)


if __name__ == "__main__":
    main()
