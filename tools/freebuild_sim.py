"""Hatch a City: free-build pass economy model, eight architecture eggs (assignment 11, docs/FREEBUILD_PASS.md).

RETIRED (M14 Part 4, K1, 2026-11-20): keeps hard-coded copies of the older 10 / 12-building pools and was NOT updated for
the 14 / 16-building pools (docs/m14/D2_new_buildings_list.md). Historical only; the live models are tools/m13_fast_sim.py
and tools/m13_charter_sim.py, which read the catalogue from src/.

EVERY NUMBER THIS PRINTS IS A TUNING ESTIMATE (SIMULATION), not measured play data. Python 3 stdlib only, seeded
(same command -> same output), multiprocessing for speed. Proposes numbers; the lead applies them to Tuning / Eggs.

What it reads (read-only) through tools/eggs8_sim.py (which parses the live Luau):
  * Tuning.luau (income, star bonus, offline rule, shop window, rounding, wallet cap, land bounds, pick costs, SHOP rows),
  * Config.luau (cradles, shelf, stamps, classic pick cost), Buildings.luau (starters, Suburban ids, the old themes),
  * Eggs.luau (shipped weights and hatch times), CityLevel.luau (XP table, LEVELS, cradle unlock level),
  * tools/shop_sim.py (the bit-exact Shop.luau hash: which rows are in stock in each 5-minute window, and how many).
The eight free-build themes: ids from docs/FREEBUILD_PASS.md section 1; families read from Buildings.luau (worker 09)
when the id is there, otherwise a placeholder guessed from the id (fam_guess).

Models compared (same player policy, same classifier, same seeds):
  shipped   = Tuning.luau / Eggs.luau exactly as they are today (2026-11-12: the free-build rows with the lead's PLACEHOLDER
              prices and worker 09's weights / hatch times).
  proposal  = PROPOSAL below on the new eight rows (numbers only + the cradle unlocks; see LEVERS for code needs).
  Lever variants (--only levers): the proposal with one lever switched off or on, to show what each lever buys.

Usage:
  python tools/freebuild_sim.py                      full report (shipped vs proposal), 5,000 players per scenario
  python tools/freebuild_sim.py --players 1000       quick
  python tools/freebuild_sim.py --only table|compare|levers|unlucky|closed|luau|check
  python tools/freebuild_sim.py --check              proposal self-check (prices <= WALLET_CAP, weights 1000, pools)

Model in one paragraph (all assumptions are listed again in docs/ECONOMY_FREEBUILD.md section 7):
  income = INCOME_PER_MIN[rarity] x (1 + STAR_BONUS x stars) per PLACED building; stars approximated from the family mix
  (eggs8_sim.rate_of: Home likes Green / Shop and back; no geometry). Plot capacity = land cells (64/80/96/120/150);
  when full a better building replaces the weakest. Offline: OFFLINE_INCOME_RATE of the rate for at most
  OFFLINE_INCOME_CAP_SECONDS per gap. Eggs in cradles warm by wall clock (also offline); shelf eggs warm offline only
  with the `offline_queue` lever. Shop: real windows / hash / per-player allowance / lifetime price ladder. Stamps: new
  +1, duplicate +2 into the theme's book; picks target the rarest missing building. Player = eggs8_sim's "sensible
  climber" (new tier first, rich rule, best value per minute of cost, keeps at most cradles + 2 eggs in hand, buys
  land when the plot has <= 2 free cells). Buying, loading, hatching and placing take no time.
"""

from __future__ import annotations

import argparse
import math
import multiprocessing as mp
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eggs8_sim as E8  # noqa: E402  (Luau parser, shipped tables, star model)
import shop_sim as SS  # noqa: E402  (bit-exact Shop.luau hash)

RARITIES = E8.RARITIES
RANK = E8.RANK
DAY = 86400
LUAU = E8.LUAU

# --------------------------------------------------------------------------------------------- the eight new themes
# Contract section 1 (ids final, rarity order as listed). Families are placeholders until worker 09 assigns them.
THEMES = [
    ("Suburban", "suburban", "suburban", None),  # pool read from Buildings.luau (4 C, 4 R, 3 L, 1 M; all Home)
    ("Contemporary", "contemporary", "contemporary", {
        "Common": ["ct_glass_bungalow", "ct_cube_house", "ct_courtyard_home"],
        "Rare": ["ct_cantilever_villa", "ct_skyline_duplex", "ct_garden_pavilion"],
        "Legendary": ["ct_terrace_tower", "ct_infinity_residence", "ct_atrium_lofts"],
        "Mythic": ["ct_skygarden_tower"]}),
    ("Cyberpunk", "cyberpunk", "cyberpunk", {
        "Common": ["cy_noodle_bar", "cy_capsule_flat", "cy_arcade_corner"],
        "Rare": ["cy_holo_market", "cy_stack_apartments", "cy_neon_garage"],
        "Legendary": ["cy_data_spire", "cy_skybridge_block", "cy_synth_club"],
        "Mythic": ["cy_arcology_core"]}),
    ("Victorian", "victorian", "victorian", {
        "Common": ["vc_painted_cottage", "vc_row_house"],
        "Rare": ["vc_gabled_manor", "vc_tea_parlor", "vc_widow_walk_house"],
        "Legendary": ["vc_turret_mansion", "vc_clock_conservatory"],
        "Mythic": ["vc_raven_tower_house", "vc_moonlit_manor"], "Celestial": ["vc_star_observatory"]}),
    ("ArtDeco", "artdeco", "artdeco", {
        "Common": ["ad_corner_diner", "ad_brass_flats"],
        "Rare": ["ad_cinema_palace", "ad_zigzag_apartments", "ad_sunburst_bank"],
        "Legendary": ["ad_stepped_tower", "ad_grand_hotel"],
        "Mythic": ["ad_sunray_spire", "ad_golden_terminal"], "Celestial": ["ad_crown_tower"]}),
    ("Medieval", "medieval", "medieval", {
        "Common": ["mv_timber_cottage", "mv_cobble_bakery"],
        "Rare": ["mv_blacksmith_forge", "mv_market_hall", "mv_mill_house"],
        "Legendary": ["mv_guild_tower", "mv_stone_keep"],
        "Mythic": ["mv_wizard_spire", "mv_gatehouse_castle"], "Celestial": ["mv_skyhold_castle"]}),
    ("Japanese", "japanese", "japanese", {
        "Common": ["jp_machiya_house", "jp_tea_stall"],
        "Rare": ["jp_bamboo_teahouse", "jp_ryokan_inn", "jp_lantern_shop"],
        "Legendary": ["jp_garden_villa", "jp_three_tier_pagoda"],
        "Mythic": ["jp_blossom_castle", "jp_lake_pavilion"], "Celestial": ["jp_sky_pagoda"]}),
    ("Industrial", "industrial", "industrial", {
        "Common": ["in_brick_workshop", "in_loading_dock"],
        "Rare": ["in_sawtooth_factory", "in_water_tower_lofts", "in_boiler_house"],
        "Legendary": ["in_gasworks_studio", "in_concrete_library"],
        "Mythic": ["in_smokestack_foundry", "in_crane_yard"], "Celestial": ["in_monolith_powerhouse"]}),
]
SHOP_WORDS = ("bar", "market", "shop", "stall", "diner", "bank", "cinema", "hotel", "club", "bakery", "forge",
              "factory", "workshop", "dock", "terminal", "garage", "parlor", "library", "arcade", "foundry",
              "inn", "teahouse", "hall", "powerhouse", "boiler", "gasworks", "crane")
GREEN_WORDS = ("garden", "pavilion", "conservatory", "observatory", "pagoda", "mill", "skygarden")


def fam_guess(bid):
    """Placeholder family from the id (worker 09 owns the real ones, about 60 / 25 / 15 % Home / Shop / Green)."""
    for w in GREEN_WORDS:
        if w in bid:
            return "Green"
    for w in SHOP_WORDS:
        if w in bid:
            return "Shop"
    return "Home"


# --------------------------------------------------------------------------------------------- THE PROPOSAL
# Per-egg: base price, repeat ladder (step, stepsMax), stock (chance, qty), hatch (later, first), and the weight of EACH
# building of a rarity (integers; every egg sums to exactly 1000 = tenths of a percent).
PROPOSAL_EGGS = [
    dict(key="Suburban", egg="suburban", base=25, step=0.25, stepsMax=40, chance=1.00, qty=(1, 2),
         hatch=120, first=15, w={"Common": 170, "Rare": 63, "Legendary": 21, "Mythic": 5}),
    dict(key="Contemporary", egg="contemporary", base=250, step=0.50, stepsMax=40, chance=0.85, qty=(1, 2),
         hatch=180, first=30, w={"Common": 195, "Rare": 95, "Legendary": 40, "Mythic": 10}),
    dict(key="Cyberpunk", egg="cyberpunk", base=1500, step=0.50, stepsMax=40, chance=0.75, qty=(1, 2),
         hatch=240, first=45, w={"Common": 160, "Rare": 110, "Legendary": 60, "Mythic": 10}),
    dict(key="Victorian", egg="victorian", base=5000, step=0.50, stepsMax=40, chance=0.75, qty=(1, 3),
         hatch=300, first=60, w={"Common": 215, "Rare": 110, "Legendary": 60, "Mythic": 40, "Celestial": 40}),
    dict(key="ArtDeco", egg="artdeco", base=20000, step=0.50, stepsMax=40, chance=0.55, qty=(1, 2),
         hatch=360, first=90, w={"Common": 180, "Rare": 120, "Legendary": 80, "Mythic": 40, "Celestial": 40}),
    dict(key="Medieval", egg="medieval", base=60000, step=0.50, stepsMax=30, chance=0.50, qty=(1, 2),
         hatch=420, first=120, w={"Common": 145, "Rare": 120, "Legendary": 100, "Mythic": 50, "Celestial": 50}),
    dict(key="Japanese", egg="japanese", base=150000, step=0.50, stepsMax=10, chance=0.45, qty=(1, 1),
         hatch=480, first=150, w={"Common": 115, "Rare": 120, "Legendary": 115, "Mythic": 60, "Celestial": 60}),
    dict(key="Industrial", egg="industrial", base=300000, step=0.50, stepsMax=4, chance=0.40, qty=(1, 1),
         hatch=600, first=180, w={"Common": 95, "Rare": 120, "Legendary": 120, "Mythic": 70, "Celestial": 70}),
]
PROPOSAL = dict(
    INCOME_PER_MIN={"Common": 10, "Uncommon": 20, "Rare": 30, "Legendary": 45, "Mythic": 65, "Celestial": 90},
    OFFLINE_INCOME_RATE=0.25,
    OFFLINE_INCOME_CAP_SECONDS=4 * 3600,
    LAND_PRICES=[0, 20000, 120000, 350000, 800000],
    THEME_PICK_COST={"Common": 5, "Rare": 10, "Legendary": 25, "Mythic": 40, "Celestial": 50},
    CRADLES_START=2,
    # City Level -> cradles unlocked. Level 2 (40 XP) = both starters placed, so the 3rd cradle is there from the
    # first minute (number only: CityLevel.CRADLE3_LEVEL = 2). The 4th and 5th need code (CityLevel.UNLOCKS entries,
    # Rules.applyCityUnlocks generalised, Config.CRADLES_MAX = 5, porch positions for 5 cradles).
    CRADLE_UNLOCKS={2: 3, 4: 4, 7: 5},
    offline_queue=False,              # lever: shelf eggs keep warming offline (needs code: Rules load-time catch-up)
    count_mode="lifetime",            # repeat-price count: "lifetime" (shipped rule) | "daily" (reset each day)
)

# Lever variants for --only levers: (name, description, overrides on PROPOSAL / PROPOSAL_EGGS)
LEVERS = [
    ("proposal", "the proposal as written (3rd cradle at level 2, 4th at 4, 5th at 7)", {}),
    ("cradles_as_shipped", "proposal numbers, cradles as shipped (2, 3rd at level 3)", {
        "CRADLE_UNLOCKS": {3: 3}}),
    ("three_cradles", "proposal numbers, 3rd cradle at level 2, no 4th / 5th (numbers only)", {
        "CRADLE_UNLOCKS": {2: 3}}),
    ("four_cradles", "proposal, 4th cradle at level 4, no 5th", {"CRADLE_UNLOCKS": {2: 3, 4: 4}}),
    ("plus_queue", "proposal + shelf eggs keep warming offline (code)", {"offline_queue": True}),
    ("daily_reset", "proposal + repeat-price counts reset every day (code)", {"count_mode": "daily"}),
    ("slow_hatch", "proposal with every later hatch time x3 (long timers, same prices)", {"hatch_x": 3.0}),
    ("offline_2h", "proposal with the offline cap at 2 h instead of 4 h", {"OFFLINE_INCOME_CAP_SECONDS": 2 * 3600}),
    ("old_repeat", "proposal with the shipped +100 % Suburban step (60 steps)", {
        "egg.Suburban.step": 1.0, "egg.Suburban.stepsMax": 60}),
]
# --------------------------------------------------------------------------------------------- scenarios
SCHEDULES = {
    "opening": [(19 * 3600, 60 * 60)],
    "d10": [(19 * 3600, 10 * 60)],                               # 10 min a day
    "d2x20": [(8 * 3600, 20 * 60), (18 * 3600, 20 * 60)],        # 2 x 20 min a day
    "d60": [(19 * 3600, 60 * 60)],                               # 60 min a day
}
MAX_DAYS = {"opening": 1, "d10": 150, "d2x20": 90, "d60": 60}
LABEL = {"opening": "opening session (first 60 min)", "d10": "10 min/day", "d2x20": "2 x 20 min/day",
         "d60": "60 min/day", "dupes": "duplicate-heavy (2 x 20 min/day)", "dupes10": "duplicate-heavy (10 min/day)"}
PHASES = [(0, 30), (30, 120), (120, 300), (300, 1200), (1200, 10 ** 9)]      # minutes of ONLINE play
PHASE_NAMES = ["0-30 min", "30 min-2 h", "2-5 h", "5-20 h", "20 h+"]
SESSION_PHASES = [(1, 1), (2, 7), (8, 30), (31, 10 ** 6)]                      # calendar days
SAVE_TIER_MIN = 10
SAVE_LAND_MIN = 60


# --------------------------------------------------------------------------------------------- build a model
def _catalog_freebuild():
    cat = {}
    for bid, c in LUAU["CATALOG"].items():
        if c["theme"] == "suburban" or bid in ("cozy_cottage", "oak_tree"):
            cat[bid] = dict(c)
    for key, egg, theme, pool in THEMES:
        if pool is None:
            continue
        for rar, ids in pool.items():
            for bid in ids:
                live = LUAU["CATALOG"].get(bid)
                if live is not None and live["theme"] == theme and live["rarity"] == rar:
                    cat[bid] = dict(live)          # worker 09's real family from Buildings.luau
                else:
                    cat[bid] = {"theme": theme, "family": fam_guess(bid), "rarity": rar, "wild": False, "classic": False}
    return cat


def _finish_eggs(M, eggs):
    cat = M["CATALOG"]
    for e in eggs:
        ids = [b for b in cat if cat[b]["theme"] == e["theme"]]
        if "pool" not in e:
            e["pool"] = [(b, e["w"][cat[b]["rarity"]]) for b in ids if e["w"].get(cat[b]["rarity"], 0) > 0]
        tot = sum(w for _, w in e["pool"])
        e["probs"] = [(b, w / tot) for b, w in e["pool"]]
        e["cum"], acc = [], 0
        for b, w in e["pool"]:
            acc += w
            e["cum"].append((acc / tot, b))
        e["ids"] = [b for b, _ in e["pool"]]
        e["book"] = cat[e["ids"][0]]["family"] if cat[e["ids"][0]]["classic"] else e["theme"]
        e["mean_inc"] = sum(p * M["INCOME_PER_MIN"][cat[b]["rarity"]] for b, p in e["probs"])
    M["EGGS"] = eggs
    M["SHOPT"] = {"SHOP": {e["key"]: {"egg": e["egg"], "base": e["base"], "chance": e["chance"], "qty": e["qty"]}
                           for e in eggs}}
    return M


def _cradle_unlocks_on_disk():
    """CityLevel.UNLOCKS entries `[level] = "cradle_N"` on disk -> {level: N} (empty if none; then the old one-cradle
    rule CRADLE3_LEVEL -> CRADLES_MAX is used)."""
    import re
    path = os.path.join(os.path.dirname(HERE), "src", "shared", "CityLevel.luau")
    with open(path, encoding="utf-8") as f:
        src = f.read()
    m = re.search(r"local UNLOCKS[^=]*=\s*\{(.*?)\n\}", src, re.S)
    return {int(lv): int(n) for lv, n in re.findall(r'\[(\d+)\]\s*=\s*"cradle_(\d+)"', m.group(1) if m else "")}


def applied_diff(MS, MP):
    """Differences between the files on disk (MS = build_model("shipped")) and the proposal (MP)."""
    out = []
    if len(MS["EGGS"]) != len(MP["EGGS"]):
        return ["shipped has %d rows, proposal %d" % (len(MS["EGGS"]), len(MP["EGGS"]))]
    for s_, p_ in zip(MS["EGGS"], MP["EGGS"]):
        for k in ("key", "egg", "base", "step", "stepsMax", "chance", "qty", "hatch", "first"):
            a, b = s_.get(k), p_.get(k)
            if isinstance(a, float) or isinstance(b, float):
                same = a is not None and b is not None and abs(a - b) < 1e-9
            else:
                same = (tuple(a) if isinstance(a, (list, tuple)) else a) == (tuple(b) if isinstance(b, (list, tuple)) else b)
            if not same:
                out.append("%s.%s: on disk %r, proposal %r" % (p_["key"], k, a, b))
        if [tuple(x) for x in s_["pool"]] != [tuple(x) for x in p_["pool"]]:
            out.append("%s pool/weights differ: on disk %r" % (p_["key"], s_["pool"]))
    for k in ("THEME_PICK_COST", "CRADLE_UNLOCKS", "CRADLES_START", "CRADLES_MAX"):
        if MS[k] != MP[k]:
            out.append("%s: on disk %r, proposal %r" % (k, MS[k], MP[k]))
    return out


def build_model(name, ov=None):
    ov = dict(ov or {})
    M = {k: LUAU[k] for k in ("INCOME_STAR_BONUS", "SHOP_WINDOW_SECONDS", "PRICE_ROUND_TO", "WALLET_CAP", "SHELF_CAP",
                               "BLUEPRINT_COST", "STAMPS_NEW", "STAMPS_DUPLICATE", "XP_FIRST", "XP_TIER", "XP_PEAK",
                               "XP_LAND", "LEVELS")}
    M["NAME"] = name
    M["OV"] = ov
    if name == "shipped":
        T = E8.build_tuning("shipped")
        M["CATALOG"] = T["CATALOG"]
        M["INCOME_PER_MIN"] = dict(T["INCOME_PER_MIN"])
        M["OFFLINE_INCOME_RATE"] = LUAU["OFFLINE_INCOME_RATE"]
        M["OFFLINE_INCOME_CAP_SECONDS"] = LUAU["OFFLINE_INCOME_CAP_SECONDS"]
        M["LAND"] = [(p, (b[1] - b[0] + 1) * (b[3] - b[2] + 1)) for p, b in LUAU["LAND"]]
        M["THEME_PICK_COST"] = dict(LUAU["THEME_PICK_COST"])
        M["CRADLES_START"] = LUAU["CRADLES_START"]
        M["CRADLE_UNLOCKS"] = _cradle_unlocks_on_disk() or {LUAU["CRADLE3_LEVEL"]: LUAU["CRADLES_MAX"]}
        M["offline_queue"] = False
        M["count_mode"] = "lifetime"
        eggs = []
        for e in T["EGGS"]:
            step = e["step"] if e.get("step") is not None else LUAU["PRICE_STEP"]
            smax = e["stepsMax"] if e.get("stepsMax") is not None else LUAU["PRICE_STEPS_MAX"]
            eggs.append(dict(key=e["key"], egg=e["egg"], theme=e["theme"], base=e["base"], step=step, stepsMax=smax,
                             chance=e["chance"], qty=tuple(e["qty"]), hatch=e["hatch"], first=e["first"],
                             pool=list(e["pool"])))
    else:
        P = dict(PROPOSAL)
        P.update({k: v for k, v in ov.items() if k in P or k == "OFFLINE_INCOME_CAP_SECONDS"})
        M["CATALOG"] = _catalog_freebuild()
        M["INCOME_PER_MIN"] = dict(P["INCOME_PER_MIN"])
        M["OFFLINE_INCOME_RATE"] = P["OFFLINE_INCOME_RATE"]
        M["OFFLINE_INCOME_CAP_SECONDS"] = P["OFFLINE_INCOME_CAP_SECONDS"]
        M["LAND"] = [(p, (b[1] - b[0] + 1) * (b[3] - b[2] + 1)) for p, (_, b) in zip(P["LAND_PRICES"], LUAU["LAND"])]
        M["THEME_PICK_COST"] = dict(P["THEME_PICK_COST"])
        M["CRADLES_START"] = P["CRADLES_START"]
        M["CRADLE_UNLOCKS"] = dict(P["CRADLE_UNLOCKS"])
        M["offline_queue"] = P["offline_queue"]
        M["count_mode"] = P["count_mode"]
        hx = ov.get("hatch_x", 1.0)
        eggs = []
        for e0, (key, egg, theme, _) in zip(PROPOSAL_EGGS, THEMES):
            e = dict(e0)
            e["theme"] = theme
            e["w"] = dict(e0["w"])
            e["hatch"] = int(e["hatch"] * hx)
            for k, v in ov.items():
                if k.startswith("egg." + key + "."):
                    e[k.split(".")[2]] = v
            eggs.append(e)
    M["CRADLES_MAX"] = max([M["CRADLES_START"]] + list(M["CRADLE_UNLOCKS"].values()))
    return _finish_eggs(M, eggs)


def price(M, e, n):
    """Shop.price: base x (1 + step x min(n, stepsMax)), nearest PRICE_ROUND_TO, at least one PRICE_ROUND_TO."""
    raw = e["base"] * (1 + e["step"] * min(n, e["stepsMax"]))
    r = M["PRICE_ROUND_TO"]
    return max(int(math.floor(raw / r + 0.5) * r), r)


_LU = {}


def lineup(M, idx):
    key = (M["NAME"], repr(sorted(M["OV"].items())), idx)
    lu = _LU.get(key)
    if lu is None:
        lu = {f: o["qty"] for f, o in SS.lineup(idx, M["SHOPT"]).items()}
        if len(_LU) > 300000:
            _LU.clear()
        _LU[key] = lu
    return lu


# --------------------------------------------------------------------------------------------- player
class Player:
    def __init__(self, M, kind, seed, forced=None):
        self.M, self.kind, self.forced = M, kind, forced
        self.rng = random.Random(seed)
        self.offset = self.rng.randrange(0, 100000) * 300 + self.rng.randrange(0, 300) + 1794441600
        self.eggs, self.inc, self.cat = M["EGGS"], M["INCOME_PER_MIN"], M["CATALOG"]
        self.top_base = max(e["base"] for e in self.eggs)
        self.t = self.play = self.coins = 0.0
        self.hc = self.nc = 0
        self.hb = self.nb = 0.0
        self.rate = 0.0
        self.placed = {}
        self.cradles = []
        self.unlocked = M["CRADLES_START"]
        self.shelf = []
        self.count = [0] * len(self.eggs)
        self.count_day = 0
        self.window = None
        self.stock, self.bought = {}, {}
        self.first_done = set()
        self.owned, self.stamps = set(), {}
        self.land, self.xp, self.level, self.peak = 1, 0, 1, 0
        self.tiers = set()
        self.ms = {}
        self.ph = [[0.0, 0.0, 0.0, 0.0, 0.0] for _ in PHASES]   # coins, cradles, other, total, at-cap (online s)
        self.earned = 0.0
        self.lost = 0.0
        self.sess_buys = []          # (day, purchases this session)
        self._buys = 0
        self.snap = {}

    # ---------------------------------------------------------------- helpers
    def mark(self, k, **x):
        if k not in self.ms:
            self.ms[k] = (self.play / 60, int(self.t // DAY) + 1)
            if x:
                self.ms[k + ":x"] = x

    def cells(self):
        return self.M["LAND"][self.land - 1][1]

    def free(self):
        return self.cells() - self.hc - self.nc

    def grp(self, b):
        c = self.cat[b]
        if c["wild"]:
            return "N" if self.hc >= self.nc else "H"
        return "H" if c["family"] == "Home" else "N"

    def _add(self, g, v, k=1):
        if g == "H":
            self.hc += k
            self.hb += v * k
        else:
            self.nc += k
            self.nb += v * k

    def recompute(self):
        self.rate = E8.rate_of(self.M, self.hc, self.hb, self.nc, self.nb)

    def weakest(self):
        best = None
        for (g, r), n in self.placed.items():
            if n > 0:
                v = self.inc[r]
                if best is None or v < best[0] or (v == best[0] and ((g == "H") == (self.hc >= self.nc))):
                    best = (v, g, r)
        return best

    def gain(self, b):
        g, v = self.grp(b), self.inc[self.cat[b]["rarity"]]
        hc, hb, nc, nb = self.hc, self.hb, self.nc, self.nb
        if self.free() <= 0:
            w = self.weakest()
            if w is None or v <= w[0]:
                return 0.0
            if w[1] == "H":
                hc, hb = hc - 1, hb - w[0]
            else:
                nc, nb = nc - 1, nb - w[0]
        if g == "H":
            hc, hb = hc + 1, hb + v
        else:
            nc, nb = nc + 1, nb + v
        return E8.rate_of(self.M, hc, hb, nc, nb) - self.rate

    def place(self, b):
        g, r = self.grp(b), self.cat[b]["rarity"]
        v = self.inc[r]
        if self.free() <= 0:
            w = self.weakest()
            if w is None or v <= w[0]:
                return
            self.placed[(w[1], w[2])] -= 1
            self._add(w[1], w[0], -1)
        self.placed[(g, r)] = self.placed.get((g, r), 0) + 1
        self._add(g, v)
        self.recompute()
        n = self.hc + self.nc
        if n > self.peak:
            self.add_xp((n - self.peak) * self.M["XP_PEAK"])
            self.peak = n

    def add_xp(self, x):
        self.xp += x
        L = self.M["LEVELS"]
        while self.level < len(L) and self.xp >= L[self.level]:
            self.level += 1
        for lv, n in self.M["CRADLE_UNLOCKS"].items():
            if self.level >= lv and self.unlocked < n:
                self.unlocked = n
                self.mark("cradle_%d" % n)

    def gain_building(self, b, how, egg_i=None):
        c = self.cat[b]
        was = b in self.owned
        if egg_i is not None:
            book = self.eggs[egg_i]["book"]
            self.stamps[book] = self.stamps.get(book, 0) + (self.M["STAMPS_DUPLICATE"] if was else self.M["STAMPS_NEW"])
        self.owned.add(b)
        if not was:
            self.add_xp(self.M["XP_FIRST"].get(c["rarity"], 10))
            key = (c["theme"], c["rarity"])
            if key not in self.tiers and all(x in self.owned for x in self.cat if self.cat[x]["theme"] == c["theme"]
                                             and self.cat[x]["rarity"] == c["rarity"]):
                self.tiers.add(key)
                self.add_xp(self.M["XP_TIER"].get(c["rarity"], 20))
        if egg_i is not None or how == "pick":
            rk = RANK[c["rarity"]]
            for r in ("Rare", "Legendary", "Mythic", "Celestial"):
                if rk >= RANK[r]:
                    self.mark("first_" + r, how=how)
            for e in self.eggs:
                if e["theme"] == c["theme"] and all(x in self.owned for x in e["ids"]):
                    self.mark("set_" + e["key"])
        self.place(b)

    # ---------------------------------------------------------------- shop
    def roll_window(self):
        w = int((self.t + self.offset) // self.M["SHOP_WINDOW_SECONDS"])
        if w != self.window:
            self.window = w
            self.stock = lineup(self.M, w)
            self.bought = {}
        if self.M["count_mode"] == "daily":
            d = int(self.t // DAY)
            if d != self.count_day:
                self.count_day = d
                self.count = [0] * len(self.eggs)

    def left(self, i):
        k = self.eggs[i]["key"]
        return self.stock.get(k, 0) - self.bought.get(k, 0)

    def price(self, i):
        return price(self.M, self.eggs[i], self.count[i])

    def buy(self, i):
        pr = self.price(i)
        self.coins -= pr
        self.count[i] += 1
        k = self.eggs[i]["key"]
        self.bought[k] = self.bought.get(k, 0) + 1
        self.shelf.append(i)
        self._buys += 1
        self.mark("egg_" + k)

    def next_land(self):
        return self.M["LAND"][self.land][0] if self.land < len(self.M["LAND"]) else None

    def hatch_secs(self, i):
        e = self.eggs[i]
        return e["hatch"] if e["key"] in self.first_done else e["first"]

    def egg_value(self, i):
        tot = 0.0
        for b, p in self.eggs[i]["probs"]:
            g = self.gain(b)
            if b not in self.owned:
                g += self.inc[self.cat[b]["rarity"]]
            tot += p * g
        return tot

    def score(self, i):
        cost = self.price(i) / max(self.rate, 1.0) + self.hatch_secs(i) / 60 / max(1, self.unlocked)
        return self.egg_value(i) / cost

    def queue_room(self, cap=None):
        if len(self.shelf) >= self.M["SHELF_CAP"]:
            return False
        return cap == "shelf" or len(self.shelf) + len(self.cradles) < self.unlocked + 2

    def offers(self):
        return [i for i in range(len(self.eggs)) if self.left(i) > 0]

    def theme_open(self, i):
        return any(b not in self.owned for b in self.eggs[i]["ids"])

    def choose(self):
        """eggs8_sim's 'sensible climber' -> ('buy', i) | ('wait_coins', i) | ('full'|'stock'|'none', None)."""
        if not self.queue_room("shelf"):
            return "full", None
        offers = self.offers()
        if not offers:
            return "stock", None
        new = [i for i in offers if self.count[i] == 0 and self.eggs[i]["key"] not in self.first_done]
        if new:
            i = max(new)
            pr = self.price(i)
            if self.coins >= pr:
                return "buy", i
            if self.rate > 0 and (pr - self.coins) / self.rate <= SAVE_TIER_MIN:
                return "wait_coins", i
        top = [i for i in offers if self.theme_open(i)]
        if top:
            i = max(top)
            pr = self.price(i)
            if self.coins >= 3 * pr or (self.coins >= pr and self.coins >= self.M["WALLET_CAP"] / 2):
                return "buy", i
        if not self.queue_room():
            return "full", None
        scored = [(self.score(i), i) for i in offers]
        scored = [(sc, i) for sc, i in scored if sc > 0]
        if not scored:
            return "none", None
        scored.sort(reverse=True)
        s_best, i_best = scored[0]
        aff = [(sc, i) for sc, i in scored if self.coins >= self.price(i)]
        if aff and (aff[0][1] == i_best or aff[0][0] * 1.5 >= s_best):
            return "buy", aff[0][1]
        pr = self.price(i_best)
        if self.rate > 0 and (pr - self.coins) / self.rate <= 5:
            return "wait_coins", i_best
        if aff:
            return "buy", aff[0][1]
        return "wait_coins", i_best

    def shop_loop(self):
        while True:
            if self.coins >= self.top_base:
                self.mark("all8_afford")
            nl = self.next_land()
            if self.wants_land():
                if self.coins >= nl:
                    self.coins -= nl
                    self.land += 1
                    self.add_xp(self.M["XP_LAND"])
                    self.mark("land_%d" % self.land)
                    continue
                if self.rate > 0 and (nl - self.coins) / self.rate <= SAVE_LAND_MIN:
                    return "coins"
            what, i = self.choose()
            if what == "buy":
                self.buy(i)
                self.load()
                continue
            return {"wait_coins": "coins", "full": "cradles", "stock": "other", "none": "other"}[what]

    def wants_land(self):
        return self.next_land() is not None and self.free() <= 2

    # ---------------------------------------------------------------- eggs
    def load(self, leaving=False, at=None):
        while len(self.cradles) < self.unlocked and self.shelf:
            if leaving:
                self.shelf.sort(key=lambda i: (-self.hatch_secs(i), -i))
            else:
                self.shelf.sort(key=lambda i: -i)
            i = self.shelf.pop(0)
            secs = self.hatch_secs(i)
            self.first_done.add(self.eggs[i]["key"])
            self.cradles.append([i, (self.t if at is None else at) + secs])

    def roll(self, i):
        e = self.eggs[i]
        if self.forced == "dupes":
            ordered = sorted(e["probs"], key=lambda bp: -bp[1])
            owned = [b for b, _ in ordered if b in self.owned]
            return owned[0] if owned else ordered[0][0]
        r = self.rng.random()
        for c, b in e["cum"]:
            if r < c:
                return b
        return e["cum"][-1][1]

    def hatch(self):
        for slot in sorted(self.cradles, key=lambda s: s[1]):
            if slot[1] <= self.t:
                self.cradles.remove(slot)
                self.gain_building(self.roll(slot[0]), "luck", slot[0])

    def offline_queue(self, now):
        """Lever: a free cradle pulls the next shelf egg at the moment the previous one finished, while offline."""
        while self.shelf:
            ready = sorted(self.cradles, key=lambda s: s[1])
            if len(self.cradles) < self.unlocked:
                at = self.t
            elif ready and ready[0][1] <= now:
                at = ready[0][1]
                self.cradles.remove(ready[0])
                self.gain_building(self.roll(ready[0][0]), "luck", ready[0][0])
            else:
                break
            self.load(leaving=True, at=at)

    def picks(self):
        for e in self.eggs:
            book = e["book"]
            while True:
                missing = [b for b in e["ids"] if b not in self.owned]
                if not missing:
                    break
                tgt = max(missing, key=lambda b: (RANK[self.cat[b]["rarity"]], -e["ids"].index(b)))
                cost = (self.M["BLUEPRINT_COST"] if self.cat[tgt]["classic"]
                        else self.M["THEME_PICK_COST"].get(self.cat[tgt]["rarity"]))
                if cost is None or self.stamps.get(book, 0) < cost:
                    break
                self.stamps[book] -= cost
                self.gain_building(tgt, "pick")

    # ---------------------------------------------------------------- time
    def credit(self, amount):
        cap = self.M["WALLET_CAP"]
        self.earned += amount
        room = max(0.0, cap - self.coins)
        if amount > room:
            self.lost += amount - room
            self.coins = cap
        else:
            self.coins += amount

    def advance(self, t2, state):
        if t2 <= self.t:
            return
        dt = t2 - self.t
        pm = self.play / 60
        bk = self.ph[next(i for i, (a, b) in enumerate(PHASES) if a <= pm < b)]
        bk[3] += dt
        bk[{"coins": 0, "cradles": 1}.get(state, 2)] += dt
        if self.coins >= self.M["WALLET_CAP"] - 0.5:
            bk[4] += dt
        before = self.play
        self.play += dt
        self.t = t2
        self.credit(self.rate * dt / 60)
        for s in (10, 30, 60, 120, 300, 600, 1200):
            if before < s * 60 <= self.play:
                self.snap[s] = self.rate

    def step(self):
        self.roll_window()
        self.hatch()
        self.picks()
        self.load()
        st = self.shop_loop()
        self.load()
        if self.coins >= self.top_base:
            self.mark("all8_afford")
        return "cradles" if self.shelf else st

    def next_event(self, end):
        c = [end, (math.floor((self.t + self.offset) / 300) + 1) * 300 - self.offset]
        c += [s[1] for s in self.cradles if s[1] > self.t]
        if self.rate > 0:
            tgt = [self.top_base] if self.coins < self.top_base else []
            nl = self.next_land()
            if nl is not None and self.coins < nl:
                tgt.append(nl)
            for i in self.offers():
                p = self.price(i)
                if p > self.coins:
                    tgt.append(p)
            if tgt:
                c.append(self.t + max(1.0, (min(tgt) - self.coins) * 60 / self.rate + 1e-6))
        return max(self.t + 1, min(x for x in c if x > self.t + 1e-9))

    def session(self, start, length, first):
        if not first:
            gap = start - self.t
            if self.M["offline_queue"]:
                self.offline_queue(start)
            self.credit(self.rate * self.M["OFFLINE_INCOME_RATE"] * min(gap, self.M["OFFLINE_INCOME_CAP_SECONDS"]) / 60)
        self.t = float(start)
        end = start + length
        self._buys = 0
        if first:
            self.advance(start + 15, "other")
            self.gain_building("cozy_cottage", "starter")
            self.advance(start + 40, "other")
            self.gain_building("oak_tree", "starter")
        while True:
            st = self.step()
            if self.t >= end:
                break
            self.advance(min(end, self.next_event(end)), st)
        self.load(leaving=True)
        self.sess_buys.append((int(start // DAY) + 1, self._buys))

    def done(self):
        need = ["first_Celestial", "all8_afford"] + ["set_" + e["key"] for e in self.eggs[:4]]
        return all(k in self.ms for k in need)

    def run(self):
        first = True
        days = MAX_DAYS[self.kind]
        for day in range(days):
            for start, length in SCHEDULES[self.kind]:
                self.session(day * DAY + start, length, first)
                first = False
            if day + 1 == 14:
                self.cnt14 = list(self.count)
            if self.done() and day + 1 >= 30:
                break
        return self


# --------------------------------------------------------------------------------------------- running
_MC = {}


def model_cached(name, ovkey):
    k = (name, ovkey)
    if k not in _MC:
        _MC[k] = build_model(name, dict(ovkey))
    return _MC[k]


def _one(args):
    name, ovkey, kind, seed, forced = args
    M = model_cached(name, ovkey)
    sk = "d2x20" if kind == "dupes" else "d10" if kind == "dupes10" else kind
    p = Player(M, sk, seed, forced="dupes" if kind.startswith("dupes") else None).run()
    return {"ms": p.ms, "ph": p.ph, "earned": p.earned, "lost": p.lost, "sess": p.sess_buys, "snap": p.snap,
            "cnt14": getattr(p, "cnt14", list(p.count)),
            "unlocked": p.unlocked}


POOL = None


def run_many(name, ov, kind, n, seed):
    ovkey = tuple(sorted((ov or {}).items(), key=lambda kv: kv[0]))
    ovkey = tuple((k, tuple(sorted(v.items())) if isinstance(v, dict) else tuple(v) if isinstance(v, list) else v)
                  for k, v in ovkey)
    jobs = [(name, _ovdict(ovkey), kind, seed * 1000003 + k, None) for k in range(n)]
    if POOL is not None and n >= 200:
        return POOL.map(_one_wrap, jobs, chunksize=max(1, n // 400))
    return [_one_wrap(j) for j in jobs]


def _ovdict(ovkey):
    return tuple(ovkey)


def _one_wrap(job):
    name, ovkey, kind, seed, forced = job
    return _one((name, ovkey, kind, seed, forced))


def _ov_from_key(ovkey):
    out = {}
    for k, v in ovkey:
        out[k] = dict(v) if isinstance(v, tuple) and v and isinstance(v[0], tuple) else v
    return out


# build_model receives dict(ovkey); restore nested dicts
_build_model_raw = build_model


def build_model(name, ov=None):  # noqa: F811
    if isinstance(ov, dict):
        ov = {k: (dict(v) if isinstance(v, tuple) and v and isinstance(v[0], tuple) else v) for k, v in ov.items()}
    return _build_model_raw(name, ov)


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))]


def fmt_min(m):
    if m is None:
        return "-"
    sec = int(round(m * 60))
    if sec < 3600:
        return "%d:%02d" % divmod(sec, 60)
    return "%dh%02d" % (sec // 3600, (sec % 3600) // 60)


def fmt_k(v):
    if v >= 10000:
        return "%dk" % round(v / 1000)
    if v >= 1000:
        return "%.1fk" % (v / 1000)
    return "%d" % round(v)


def stat(res, k, q):
    """(play min, day) at quantile q over ALL players (unreached = beyond the horizon -> None)."""
    hits = [r["ms"][k] for r in res if k in r["ms"]]
    n = len(res)
    if len(hits) < q * n or not hits:
        return None
    plays = sorted(h[0] for h in hits)
    days = sorted(h[1] for h in hits)
    j = min(len(hits) - 1, int(q * (n - 1) + 0.5))
    return plays[j], days[j]


def cell(res, k, q=0.5, cal=True):
    s = stat(res, k, q)
    if s is None:
        return ">hz"
    return "%s, d%d" % (fmt_min(s[0]), s[1]) if cal else fmt_min(s[0])


def phase_share(res):
    """Online-time share per phase: (coins, cradles, other, at-cap) in %, plus the 'after 30 min' aggregate."""
    out = []
    agg = [0.0] * 5
    for j in range(len(PHASES)):
        tot = [sum(r["ph"][j][x] for r in res) for x in range(5)]
        if j > 0:
            for x in range(5):
                agg[x] += tot[x]
        out.append(tuple(100 * tot[x] / tot[3] for x in (0, 1, 2, 4)) if tot[3] > 0 else None)
    out.append(tuple(100 * agg[x] / agg[3] for x in (0, 1, 2, 4)) if agg[3] > 0 else None)
    return out


def sess_stats(res):
    out = []
    for a, b in SESSION_PHASES:
        xs = [n for r in res for d, n in r["sess"] if a <= d <= b]
        out.append((sum(xs) / len(xs), pct(xs, .5)) if xs else None)
    return out


def lost_share(res):
    e = sum(r["earned"] for r in res)
    return 100 * sum(r["lost"] for r in res) / e if e else 0.0


# --------------------------------------------------------------------------------------------- reports
def print_table(M):
    print("| # | row (egg) | base | prices n=0,1,5,10,20 | cap | stock | hatch first / later | odds C/R/L/M/Cel | mean income |")
    print("|---|---|---|---|---|---|---|---|---|")
    for n, e in enumerate(M["EGGS"], 1):
        ro = {}
        for b, p in e["probs"]:
            r = M["CATALOG"][b]["rarity"]
            ro[r] = ro.get(r, 0) + p
        odds = " / ".join("%s %.1f%%" % (r[:3] if r != "Uncommon" else "Unc", ro[r] * 100) for r in RARITIES if r in ro)
        print("| %d | %s (%s) | %s | %s | %s | %s %d-%d | %ss / %ss | %s | %.1f |" % (
            n, e["key"], e["egg"], fmt_k(e["base"]), ", ".join(fmt_k(price(M, e, k)) for k in (0, 1, 5, 10, 20)),
            fmt_k(price(M, e, 10 ** 6)), "always" if e["chance"] >= 1 else "%.2f" % e["chance"], e["qty"][0],
            e["qty"][1], e["first"], e["hatch"], odds, e["mean_inc"]))
    print()


KINDS = ["opening", "d10", "d2x20", "d60", "dupes", "dupes10"]


def run_all(name, ov, n, seed, kinds=KINDS):
    return {k: run_many(name, ov, k, n, seed + 17 * (i + 1)) for i, k in enumerate(kinds)}


def milestone_keys(M):
    ks = [("egg_" + M["EGGS"][0]["key"], "first shop egg"), ("first_Legendary", "first Legendary+"),
          ("first_Mythic", "first Mythic+"), ("first_Celestial", "first Celestial")]
    ks += [("set_" + e["key"], "%s set complete" % e["key"]) for e in M["EGGS"]]
    ks += [("all8_afford", "all eight eggs affordable (wallet >= top base)")]
    ks += [("land_%d" % k, "land level %d bought (%s)" % (k, fmt_k(M["LAND"][k - 1][0]))) for k in range(2, len(M["LAND"]) + 1)]
    return ks


def block_compare(models, n, seed):
    R = {}
    for label, name, ov in models:
        M = build_model(name, ov)
        print("### %s: egg table" % label)
        print_table(M)
        R[label] = (M, run_all(name, ov, n, seed))
    for label, (M, res) in R.items():
        print("## %s (%d players per scenario). Cells: median ACTIVE play time, calendar day (p90 below)" % (label, n))
        kinds = KINDS
        print("| milestone | " + " | ".join(LABEL[k] for k in kinds) + " |")
        print("|---|" + "---|" * len(kinds))
        for k, lab in milestone_keys(M):
            print("| %s (median) | %s |" % (lab, " | ".join(
                cell(res[kd], k, .5, kd != "opening") for kd in kinds)))
            print("| %s (p90) | %s |" % (lab, " | ".join(
                cell(res[kd], k, .9, kd != "opening") for kd in kinds)))
        print()
        print("Unlucky players (same runs): median / p90 / p99 of ALL players (play, calendar day)")
        print("| milestone | " + " | ".join(LABEL[kd] for kd in ("d10", "d2x20", "d60")) + " |")
        print("|---|---|---|---|")
        for k in ("first_Legendary", "first_Mythic", "first_Celestial", "set_Suburban", "set_Victorian"):
            print("| %s | %s |" % (k, " | ".join(" / ".join(cell(res[kd], k, q) for q in (.5, .9, .99))
                                                for kd in ("d10", "d2x20", "d60"))))
        hows = {}
        for kd in ("d10", "d2x20", "d60", "dupes"):
            hs = [r["ms"]["first_Celestial:x"]["how"] for r in res[kd] if "first_Celestial:x" in r["ms"]]
            hows[kd] = "luck %.0f%% / pick %.0f%% (of %d%% reached)" % (
                100 * hs.count("luck") / max(1, len(hs)), 100 * hs.count("pick") / max(1, len(hs)),
                100 * len(hs) // len(res[kd])) if hs else "-"
        print("First Celestial by luck vs stamp pick: " + "; ".join("%s %s" % (LABEL[k], v) for k, v in hows.items()))
        print()
        print("Online-time share by phase (play minutes): coins-limited / WAITING ON CRADLES / other / wallet at cap")
        print("| scenario | " + " | ".join(PHASE_NAMES) + " | after the first 30 min | coins lost to the cap |")
        print("|---|" + "---|" * (len(PHASE_NAMES) + 2))
        for kd in kinds:
            sh = phase_share(res[kd])
            cells = ["-" if s is None else "%.0f / **%.0f** / %.0f / %.0f" % s for s in sh]
            print("| %s | %s | %.1f%% |" % (LABEL[kd], " | ".join(cells), lost_share(res[kd])))
        print()
        print("Purchases per session (mean / median): day 1 | days 2-7 | days 8-30 | day 31+")
        for kd in kinds:
            ss = sess_stats(res[kd])
            print("  %s: %s" % (LABEL[kd], " | ".join("-" if s is None else "%.1f / %d" % s for s in ss)))
        print("Income per minute (median online rate) at 10 min / 1 h / 5 h / 20 h of play: " + "; ".join(
            "%s %s" % (LABEL[kd], " / ".join(fmt_k(pct([r["snap"][s] for r in res[kd] if s in r["snap"]], .5))
                                              if sum(1 for r in res[kd] if s in r["snap"]) > len(res[kd]) / 2 else "-"
                                              for s in (10, 60, 300, 1200))) for kd in ("d10", "d2x20", "d60")))
        print()
    return R


def block_levers(n, seed):
    print("## Lever comparison (%d players per scenario; 10 min/day and 2 x 20 min/day)" % n)
    print("| variant | what | cradle-wait share after 30 min (10/day, 2x20) | coins-limited share (10/day, 2x20) "
          "| 1st Celestial median / p90 day (10/day) | 1st Celestial median day (2x20) | Suburban set median play (2x20) "
          "| lost to cap (2x20) |")
    print("|---|---|---|---|---|---|---|---|")
    for name, what, ov in [("shipped", "Tuning.luau / Eggs.luau as they are today (placeholder free-build rows)", None)] + \
            [(nm, w, o) for nm, w, o in LEVERS]:
        model = "shipped" if name == "shipped" else "proposal"
        r10 = run_many(model, ov, "d10", n, seed + 101)
        r20 = run_many(model, ov, "d2x20", n, seed + 202)
        s10, s20 = phase_share(r10)[-1], phase_share(r20)[-1]
        c50, c90, c20 = stat(r10, "first_Celestial", .5), stat(r10, "first_Celestial", .9), stat(r20, "first_Celestial", .5)
        sub = stat(r20, "set_Suburban", .5)
        print("| %s | %s | %.0f%% / %.0f%% | %.0f%% / %.0f%% | %s / %s | %s | %s | %.1f%% |" % (
            name, what, s10[1], s20[1], s10[0], s20[0], "-" if c50 is None else "d%d" % c50[1],
            "-" if c90 is None else "d%d" % c90[1], "-" if c20 is None else "d%d" % c20[1],
            "-" if sub is None else fmt_min(sub[0]), lost_share(r20)))
    print()


def block_closed(M):
    """Closed-form luck-only odds (vault note: n = ln(1 - X) / ln(1 - p))."""
    print("### Closed form: eggs of ONE kind until X % of players have a rarity by luck alone (stamps off)")
    print("| egg | p(Legendary+) | p(Mythic+) | p(Celestial) | Celestial by luck: eggs for 50 / 90 / 99 % | stamp floor for its Celestial (all dupes) |")
    print("|---|---|---|---|---|---|")
    for e in M["EGGS"]:
        ro = {}
        for b, p in e["probs"]:
            r = M["CATALOG"][b]["rarity"]
            ro[r] = ro.get(r, 0) + p
        pl = sum(v for r, v in ro.items() if RANK[r] >= RANK["Legendary"])
        pm = sum(v for r, v in ro.items() if RANK[r] >= RANK["Mythic"])
        pc = ro.get("Celestial", 0)
        if pc > 0:
            ns = " / ".join("%d" % math.ceil(math.log(1 - x) / math.log(1 - pc)) for x in (.5, .9, .99))
            cost = M["THEME_PICK_COST"]["Celestial"]
            floor = 1 + math.ceil((cost - 1) / M["STAMPS_DUPLICATE"])
        else:
            ns, floor = "-", "-"
        print("| %s | %.1f%% | %.1f%% | %.1f%% | %s | %s |" % (e["key"], pl * 100, pm * 100, pc * 100, ns, floor))
    print()


def self_check(M):
    probs = []
    cap = M["WALLET_CAP"]
    for e in M["EGGS"]:
        tot = sum(w for _, w in e["pool"])
        if tot != 1000:
            probs.append("%s weights sum %d (want 1000)" % (e["key"], tot))
        top = price(M, e, 10 ** 6)
        if top > cap:
            probs.append("%s top price %d > WALLET_CAP" % (e["key"], top))
        rs = {M["CATALOG"][b]["rarity"] for b in e["ids"]}
        if "Celestial" in rs and M["EGGS"].index(e) < 3:
            probs.append("%s rolls a Celestial (only eggs 4-8 may)" % e["key"])
        byr = {}
        for b, w in e["pool"]:
            byr.setdefault(RANK[M["CATALOG"][b]["rarity"]], set()).add(w)
        ks = sorted(k for k in byr if k >= RANK["Rare"])   # top eggs may weight Commons below Rares on purpose
        for a, b2 in zip(ks, ks[1:]):
            if min(byr[a]) < max(byr[b2]):
                probs.append("%s: a rarer building outweighs a commoner one (rank %d vs %d)" % (e["key"], b2, a))
        th = {M["CATALOG"][b]["theme"] for b in e["ids"]}
        if th != {e["theme"]}:
            probs.append("%s rolls outside its theme: %s" % (e["key"], th))
    shape = {0: (4, 4, 3, 1, 0), 1: (3, 3, 3, 1, 0), 2: (3, 3, 3, 1, 0)}
    for i, e in enumerate(M["EGGS"]):
        want = shape.get(i, (2, 3, 2, 2, 1))
        got = tuple(sum(1 for b in e["ids"] if M["CATALOG"][b]["rarity"] == r)
                    for r in ("Common", "Rare", "Legendary", "Mythic", "Celestial"))
        if got != want:
            probs.append("%s pool shape %s, contract %s" % (e["key"], got, want))
    lu = SS.lineup(0, M["SHOPT"])
    if M["EGGS"][0]["key"] not in lu:
        probs.append("egg 1 not forced in stock")
    return probs


def block_luau(M):
    print("```lua")
    print("\t-- free-build pass (assignment 11, docs/ECONOMY_FREEBUILD.md; SIMULATED tuning estimates)")
    print("\tSHOP = {")
    for e in M["EGGS"]:
        print("\t\t%s = { egg = \"%s\", base = %d, chance = %.2f, qty = { %d, %d }, step = %.2f, stepsMax = %d }," % (
            e["key"], e["egg"], e["base"], e["chance"], e["qty"][0], e["qty"][1], e["step"], e["stepsMax"]))
    print("\t},")
    print("\tSHOP_LADDER = { %s }," % ", ".join('"%s"' % e["key"] for e in M["EGGS"]))
    print("```")
    print()
    print("| egg type | hatchSeconds | firstHatchSeconds | weight per building C / R / L / M / Cel | sum |")
    print("|---|---|---|---|---|")
    for e0, e in zip(PROPOSAL_EGGS, M["EGGS"]):
        w = e0["w"]
        print("| %s | %d | %d | %s | %d |" % (e["egg"], e["hatch"], e["first"], " / ".join(
            str(w.get(r, "-")) for r in ("Common", "Rare", "Legendary", "Mythic", "Celestial")),
            sum(wt for _, wt in e["pool"])))
    print()


def main():
    global POOL
    ap = argparse.ArgumentParser()
    ap.add_argument("--players", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=20261112)
    ap.add_argument("--only", default="all")
    ap.add_argument("--procs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    MP = build_model("proposal")
    problems = self_check(MP)
    if problems:
        print("PROPOSAL SELF-CHECK FAILED:")
        for p in problems:
            print("  " + p)
        sys.exit(1)
    print("self-check ok: 8 rows, pool shapes as contract, weights 1000 each, Celestials only in eggs 4-8, every "
          "reachable price <= WALLET_CAP (top %s), egg 1 forced in stock" % fmt_k(max(price(MP, e, 10 ** 6) for e in MP["EGGS"])))
    if a.check or a.only == "check":
        MS = build_model("shipped")
        probs = self_check(MS) + applied_diff(MS, MP)
        if probs:
            print("APPLIED FILES CHECK FAILED (Tuning.luau / Eggs.luau / CityLevel.luau / Config.luau vs the proposal):")
            for p in probs:
                print("  " + p)
            sys.exit(1)
        print("applied files ok: Tuning.SHOP / THEME_PICK_COST, Eggs weights + timers, cradles %s (max %d) on disk = the "
              "proposal; self-check passes on the files too" % (MS["CRADLE_UNLOCKS"], MS["CRADLES_MAX"]))
        return
    print("All numbers below: TUNING ESTIMATES (SIMULATION), tools/freebuild_sim.py, seed %d. Not measured play data." % a.seed)
    print()
    if a.procs > 1:
        POOL = mp.Pool(a.procs)
    if a.only in ("all", "table"):
        print("## Proposal egg table")
        print_table(MP)
    if a.only in ("all", "closed"):
        block_closed(MP)
    if a.only in ("all", "compare"):
        block_compare([("AS SHIPPED", "shipped", None), ("PROPOSAL", "proposal", None)], a.players, a.seed)
    if a.only in ("all", "levers"):
        block_levers(max(1000, a.players // 2), a.seed)
    if a.only in ("all", "luau"):
        block_luau(MP)
    if POOL is not None:
        POOL.close()


if __name__ == "__main__":
    main()
