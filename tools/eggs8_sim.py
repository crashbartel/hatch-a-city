"""Hatch a City: eight shop eggs economy model (TUNING ESTIMATES (SIMULATION), not measured play data).

RETIRED (M14 Part 4, K1, 2026-11-20): keeps hard-coded copies of the older 10 / 12-building pools and was NOT updated for
the 14 / 16-building pools (docs/m14/D2_new_buildings_list.md). Historical only; the live models are tools/m13_fast_sim.py
and tools/m13_charter_sim.py, which read the catalogue from src/.

Owner: assignment 3 of docs/SUBURBAN_PASS.md. Python 3 stdlib only, deterministic (seeded), multiprocessing for speed.

What it reads from the game (so it follows the live tables):
  * src/shared/Tuning.luau: INCOME_PER_MIN, INCOME_STAR_BONUS, OFFLINE_INCOME_RATE, OFFLINE_INCOME_CAP_SECONDS,
    SHOP_WINDOW_SECONDS, PRICE_STEP, PRICE_STEPS_MAX, PRICE_ROUND_TO, LAND (prices + bounds), THEME_PICK_COST.
  * src/shared/Config.luau: CRADLES_START, CRADLES_MAX, SHELF_CAP, BLUEPRINT_COST, STAMPS_NEW, STAMPS_DUPLICATE.
  * src/shared/Buildings.luau: the catalogue (classic 4-string rows, themed 6/7-string rows). Missing Suburban /
    Storybook / Seaside rows are filled from FALLBACK_CATALOG below (ids final for Suburban, placeholders otherwise).
  * src/shared/CityLevel.luau: XP table and LEVELS (3rd cradle at level 3).
  * tools/shop_sim.py: the bit-exact mirror of Shop.luau's hash32 (presence + quantity per 5-minute window). New shop
    keys (Suburban, Garden, ...) get their rotation from the same function, so the cheapest key is always present.
AS SHIPPED (default, --tuning shipped; Suburban-pass reconciliation by QA #12): the eight-egg table is READ from the Luau:
  * src/shared/Tuning.luau SHOP (base, chance, qty, step, stepsMax per row) in SHOP_LADDER order, INCOME_PER_MIN, LAND,
    THEME_PICK_COST, WALLET_CAP;
  * src/shared/Eggs.luau weights, hatchSeconds and firstHatchSeconds per egg (no firstHatchSeconds = Config
    FIRST_RANDOM_HATCH_SECONDS, 60 s: the five old eggs keep their shipped odds and times).
  A self-check (`--check`, also run before every shipped report) fails loudly when the parsed tables are inconsistent
  (row / egg / ladder mismatch, weights not summing to 100 / 1000, an egg rolling outside its theme, a reachable price
  above WALLET_CAP) or when they DRIFT from SHIPPED_PIN below (the numbers docs/ECONOMY_8EGGS.md "As shipped" reports):
  after a retune, update SHIPPED_PIN, re-run, and append a new "As shipped" section.
EGGS_CONTRACT (the contract's starting values) and EGGS_PROPOSED (worker 3's proposal) are kept for history.

Usage:
  python tools/eggs8_sim.py                    full report on the SHIPPED tables (all scenarios, 20,000 players each)
  python tools/eggs8_sim.py --players 2000     faster
  python tools/eggs8_sim.py --only opening     one block: table|opening|sessions|exploit|unlucky|sensitivity|closed|luau|shipped
  python tools/eggs8_sim.py --only shipped     the "As shipped" summary (egg table + first shop egg / Legendary / Mythic)
  python tools/eggs8_sim.py --check            self-check of the parsed shipped tables only (exit 1 on drift)
  python tools/eggs8_sim.py --tuning proposed  worker 3's proposal; --tuning contract the contract starting values

Model (every assumption is listed again in docs/ECONOMY_8EGGS.md):
  * income: INCOME_PER_MIN[rarity] x (1 + STAR_BONUS x stars) per PLACED building. Stars are approximated from the
    family mix (Home likes Green/Shop, Green/Shop like Home, classic Rares are wildcards): liked edges
    E = min(H x N, 3 x min(H, N)); Home buildings share min(3H, E) stars, the others min(3N, E). A sensible player
    who alternates families reaches this; a Home-only city earns no stars. No grid geometry.
  * plot capacity = cells of the land level (64 / 80 / 96 / 120 / 150). When full, a new building replaces the
    lowest-earning placed one if it earns more (the old one goes to storage, earns 0).
  * offline: 25 % of the online rate for at most 4 h per gap. Eggs in cradles keep warming offline and are hatched at
    the start of the next session; eggs on the shelf do not warm.
  * cradles 2, the 3rd at City Level 3 (CityLevel XP: first placement by rarity, new peak, land, theme tiers).
  * shop: real windows (300 s), presence chance and quantity from the real hash; per-player allowance per window;
    lifetime price ladder base x (1 + step x min(n, stepsMax)) rounded to 5 (Shop.price).
  * stamps: new +1, duplicate +2 into the egg's book; classic books pay BLUEPRINT_COST (24) for any building; theme
    books pay THEME_PICK_COST[rarity]. Policy: save for the RAREST missing building of the book, pick when affordable.
  * player ("sensible climber"): buys the first egg of a new tier as soon as it is in stock and affordable, and saves
    for it when it is in stock and at most 10 minutes of income away; when the wallet holds 3x the price of the
    highest in-stock egg whose collection is open, buys that one; otherwise keeps at most cradles + 2 eggs in hand by
    buying the offer with the best value per minute of cost (value = expected income gain + the building's income
    again if never owned; cost = price / income + hatch minutes / cradles). Land: bought when the plot has <= 2 free cells; the player
    saves for it (buys no eggs) when it is <= 60 minutes of income away. Buying, loading and hatching take no time;
    the starters are placed 15 s and 40 s after join (tutorial, as in ECONOMY_SIM.md).
"""

from __future__ import annotations

import argparse
import math
import multiprocessing as mp
import os
import random
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SHARED = os.path.join(ROOT, "src", "shared")
sys.path.insert(0, HERE)
import shop_sim as SS  # noqa: E402  (bit-exact Shop.luau hash mirror; importing it reads no files)

RARITIES = ["Common", "Uncommon", "Rare", "Legendary", "Mythic", "Celestial"]
RANK = {r: i + 1 for i, r in enumerate(RARITIES)}
DAY = 86400

# --------------------------------------------------------------------------------------------- the eight eggs
# Per-building weights by rarity (every building of that rarity in the egg's theme gets that weight). Integer weights:
# sum 100 for the classic three, sum 1000 for the others (Eggs.luau convention). `hatch` / `first` in seconds.
# `step` / `stepsMax` = Tuning.SHOP per-key ladder override (None = the global PRICE_STEP / PRICE_STEPS_MAX).

# The contract's STARTING values (docs/SUBURBAN_PASS.md section 1) + today's repeat rules, hatch times and weights.
# Suburban odds and hatch are not in the contract: the proposal's are used so the baseline can run.
EGGS_CONTRACT = [
    dict(key="Suburban", egg="suburban", theme="suburban", base=30, step=None, stepsMax=None, chance=1.00, qty=(2, 3),
         hatch=300, first=60, w={"Common": 170, "Rare": 55, "Legendary": 30, "Mythic": 10}),
    dict(key="Garden", egg="sprout", theme="garden", base=150, step=None, stepsMax=None, chance=0.80, qty=(1, 2),
         hatch=300, first=60, w="luau"),
    dict(key="Cottage", egg="cozy", theme="cottage", base=400, step=None, stepsMax=None, chance=0.70, qty=(1, 2),
         hatch=900, first=60, w="luau"),
    dict(key="Market", egg="market", theme="marketstreet", base=900, step=None, stepsMax=None, chance=0.60, qty=(1, 2),
         hatch=1800, first=60, w="luau"),
    dict(key="Storybook", egg="storybook", theme="storybook", base=2000, step=2.5, stepsMax=72, chance=0.50,
         qty=(1, 2), hatch=2700, first=300, w={"Rare": 350, "Legendary": 110, "Mythic": 35, "Celestial": 5}),
    dict(key="WildWest", egg="wildwest", theme="wildwest", base=4500, step=2.5, stepsMax=72, chance=0.45, qty=(1, 2),
         hatch=2700, first=300, w="luau"),
    dict(key="Modern", egg="modern", theme="modern", base=10000, step=2.5, stepsMax=72, chance=0.40, qty=(1, 1),
         hatch=2700, first=300, w="luau"),
    dict(key="Seaside", egg="seaside", theme="seaside", base=25000, step=2.5, stepsMax=72, chance=0.30, qty=(1, 1),
         hatch=2700, first=300, w={"Rare": 350, "Legendary": 110, "Mythic": 35, "Celestial": 5}),
]

# The PROPOSAL (docs/ECONOMY_8EGGS.md has the reasoning for every number).
EGGS_PROPOSED = [
    dict(key="Suburban", egg="suburban", theme="suburban", base=30, step=1.0, stepsMax=60, chance=1.00, qty=(2, 3),
         hatch=300, first=20, w={"Common": 170, "Rare": 55, "Legendary": 30, "Mythic": 10}),
    dict(key="Garden", egg="sprout", theme="garden", base=150, step=1.0, stepsMax=40, chance=0.80, qty=(1, 2),
         hatch=600, first=45, w={"Common": 15, "Uncommon": 25, "Rare": 20}),
    dict(key="Cottage", egg="cozy", theme="cottage", base=600, step=1.0, stepsMax=40, chance=0.70, qty=(1, 2),
         hatch=900, first=60, w={"Common": 12, "Uncommon": 25, "Rare": 26}),
    dict(key="Market", egg="market", theme="marketstreet", base=2000, step=0.75, stepsMax=40, chance=0.60,
         qty=(1, 2), hatch=1200, first=90, w={"Common": 10, "Uncommon": 25, "Rare": 30}),
    dict(key="Storybook", egg="storybook", theme="storybook", base=10000, step=0.5, stepsMax=60, chance=0.50,
         qty=(1, 2), hatch=1800, first=180, w={"Rare": 400, "Legendary": 75, "Mythic": 22, "Celestial": 3}),
    dict(key="WildWest", egg="wildwest", theme="wildwest", base=40000, step=0.3, stepsMax=60, chance=0.45, qty=(1, 2),
         hatch=2700, first=300, w={"Rare": 350, "Legendary": 110, "Mythic": 35, "Celestial": 5}),
    dict(key="Modern", egg="modern", theme="modern", base=120000, step=0.15, stepsMax=40, chance=0.40, qty=(1, 1),
         hatch=2700, first=300, w={"Rare": 300, "Legendary": 135, "Mythic": 50, "Celestial": 15}),
    dict(key="Seaside", egg="seaside", theme="seaside", base=300000, step=0.05, stepsMax=40, chance=0.30, qty=(1, 1),
         hatch=3600, first=300, w={"Rare": 250, "Legendary": 150, "Mythic": 75, "Celestial": 25}),
]
# Proposed Tuning overrides (anything not listed is read from Tuning.luau).
TUNING_PROPOSED = {
    "INCOME_PER_MIN": {"Common": 10, "Uncommon": 20, "Rare": 30, "Legendary": 45, "Mythic": 65, "Celestial": 90},
    "LAND_PRICES": [0, 40000, 120000, 350000, 800000],
    "THEME_PICK_COST": {"Common": 5, "Rare": 10, "Legendary": 25, "Mythic": 60, "Celestial": 120},
}

# Catalogue rows used only when Buildings.luau does not have the theme yet: (id, theme, family, rarity).
# Suburban ids are final (contract section 2). Storybook / Seaside ids and families are PLACEHOLDERS (worker 4 picks).
FALLBACK_CATALOG = [
    ("sb_porch_bungalow", "suburban", "Home", "Common"), ("sb_cape_cottage", "suburban", "Home", "Common"),
    ("sb_maple_ranch", "suburban", "Home", "Common"), ("sb_twin_gable", "suburban", "Home", "Common"),
    ("sb_foursquare", "suburban", "Home", "Rare"), ("sb_stone_cottage", "suburban", "Home", "Rare"),
    ("sb_garden_colonial", "suburban", "Home", "Rare"), ("sb_dormer_house", "suburban", "Home", "Rare"),
    ("sb_wraparound", "suburban", "Home", "Legendary"), ("sb_turret_house", "suburban", "Home", "Legendary"),
    ("sb_stonegate_lodge", "suburban", "Home", "Legendary"), ("sb_lantern_estate", "suburban", "Home", "Mythic"),
    ("st_rare_a", "storybook", "Home", "Rare"), ("st_rare_b", "storybook", "Shop", "Rare"),
    ("st_leg_a", "storybook", "Green", "Legendary"), ("st_leg_b", "storybook", "Home", "Legendary"),
    ("st_myth_a", "storybook", "Shop", "Mythic"), ("st_myth_b", "storybook", "Home", "Mythic"),
    ("st_cel_a", "storybook", "Green", "Celestial"), ("st_cel_b", "storybook", "Home", "Celestial"),
    ("ss_rare_a", "seaside", "Home", "Rare"), ("ss_rare_b", "seaside", "Shop", "Rare"),
    ("ss_leg_a", "seaside", "Shop", "Legendary"), ("ss_leg_b", "seaside", "Home", "Legendary"),
    ("ss_myth_a", "seaside", "Green", "Mythic"), ("ss_myth_b", "seaside", "Home", "Mythic"),
    ("ss_cel_a", "seaside", "Shop", "Celestial"), ("ss_cel_b", "seaside", "Home", "Celestial"),
]
CLASSIC_THEME = {"Home": "cottage", "Green": "garden", "Shop": "marketstreet"}
ESTATE = "sb_lantern_estate"

# What docs/ECONOMY_8EGGS.md "As shipped" reports (2026-11-12). The parser reads the live Luau; --check compares it with
# this pin so a retune can never silently leave the doc's numbers stale. key: (egg, base, step, stepsMax, chance, qty,
# hatch, first, {rarity: weight per building}).
SHIPPED_PIN = {
    "Suburban": ("suburban", 30, 1.0, 60, 1.00, (2, 3), 300, 20, {"Common": 170, "Rare": 55, "Legendary": 30, "Mythic": 10}),
    "Garden": ("sprout", 150, 1.0, 40, 0.80, (1, 2), 300, 60, {"Common": 30, "Uncommon": 16, "Rare": 8}),
    "Cottage": ("cozy", 600, 1.0, 40, 0.70, (1, 2), 900, 60, {"Common": 32, "Uncommon": 15, "Rare": 6}),
    "Market": ("market", 2000, 0.75, 40, 0.60, (1, 2), 1800, 60, {"Common": 32, "Uncommon": 15, "Rare": 6}),
    "Storybook": ("storybook", 10000, 0.5, 60, 0.50, (1, 2), 1800, 180, {"Rare": 400, "Legendary": 75, "Mythic": 22, "Celestial": 3}),
    "WildWest": ("wildwest", 40000, 0.3, 60, 0.45, (1, 2), 2700, 300, {"Rare": 350, "Legendary": 110, "Mythic": 35, "Celestial": 5}),
    "Modern": ("modern", 120000, 0.15, 40, 0.40, (1, 1), 2700, 300, {"Rare": 350, "Legendary": 110, "Mythic": 35, "Celestial": 5}),
    "Seaside": ("seaside", 300000, 0.05, 40, 0.30, (1, 1), 3600, 300, {"Rare": 250, "Legendary": 150, "Mythic": 75, "Celestial": 25}),
}
SHIPPED_PIN_OTHER = {
    "INCOME_PER_MIN": {"Common": 10, "Uncommon": 20, "Rare": 30, "Legendary": 45, "Mythic": 65, "Celestial": 90},
    "LAND_PRICES": [0, 20000, 120000, 350000, 800000],
    "THEME_PICK_COST": {"Common": 5, "Rare": 10, "Legendary": 25, "Mythic": 60, "Celestial": 120},
}


# --------------------------------------------------------------------------------------------- read the Luau
def _read(name):
    with open(os.path.join(SHARED, name), encoding="utf-8") as f:
        return f.read()


def _num(s):
    v = float(s)
    return int(v) if v == int(v) else v


def _scalar(src, key):
    m = re.search(r"\b" + key + r"\s*=\s*([0-9.]+)(\s*\*\s*([0-9.]+))?", src)
    if not m:
        raise SystemExit("Tuning/Config: " + key + " not found")
    v = float(m.group(1)) * (float(m.group(3)) if m.group(3) else 1)
    return int(v) if v == int(v) else v


def _table(src, key):
    m = re.search(r"\b" + key + r"\s*=\s*\{([^}]*)\}", src)
    return {k: _num(v) for k, v in re.findall(r"(\w+)\s*=\s*([0-9.]+)", m.group(1))} if m else {}


def load_luau():
    tun, cfg = _read("Tuning.luau"), _read("Config.luau")
    T = {k: _scalar(tun, k) for k in ("INCOME_STAR_BONUS", "OFFLINE_INCOME_RATE", "OFFLINE_INCOME_CAP_SECONDS",
                                      "SHOP_WINDOW_SECONDS", "PRICE_STEP", "PRICE_STEPS_MAX", "PRICE_ROUND_TO")}
    T["INCOME_PER_MIN"] = _table(tun, "INCOME_PER_MIN")
    T["THEME_PICK_COST"] = _table(tun, "THEME_PICK_COST")
    T["LAND"] = [(int(p), tuple(int(v) for v in re.findall(r"-?\d+", bd)))
                 for p, bd in re.findall(r"\{\s*price\s*=\s*(\d+),\s*bounds\s*=\s*\{([^}]*)\}", tun)]
    T["WALLET_CAP"] = _scalar(tun, "WALLET_CAP")
    for k in ("CRADLES_START", "CRADLES_MAX", "SHELF_CAP", "BLUEPRINT_COST", "STAMPS_NEW", "STAMPS_DUPLICATE"):
        T[k] = _scalar(cfg, k)
    # catalogue
    src = _read("Buildings.luau")
    cat = {}
    for bid, _n, fam, rar in re.findall(r"\{\s*\"(\w+)\",\s*\"([^\"]*)\",\s*\"(\w+)\",\s*\"(\w+)\"\s*\}", src):
        if fam in CLASSIC_THEME and rar in RANK:
            cat[bid] = {"theme": CLASSIC_THEME[fam], "family": fam, "rarity": rar, "wild": rar == "Rare", "classic": True}
    for m in re.finditer(r"\{\s*\"(\w+)\",\s*\"([^\"]*)\",\s*\"(\w+)\",\s*\"(\w+)\",\s*\"(\w+)\"((?:,\s*\"\w*\")*)\s*\}", src):
        bid, theme, fam, rar = m.group(1), m.group(3), m.group(4), m.group(5)
        if fam in CLASSIC_THEME and rar in RANK and theme not in ("classic",) and bid not in cat:
            cat[bid] = {"theme": theme, "family": fam, "rarity": rar, "wild": False, "classic": False}
    have = {b["theme"] for b in cat.values()}
    fallback_used = []
    for bid, theme, fam, rar in FALLBACK_CATALOG:
        if theme not in have:
            cat[bid] = {"theme": theme, "family": fam, "rarity": rar, "wild": False, "classic": False}
            if theme not in fallback_used:
                fallback_used.append(theme)
    T["CATALOG"] = cat
    T["FALLBACK_THEMES"] = fallback_used
    # existing classic / themed egg weights (for w = "luau")
    eggs = _read("Eggs.luau")
    W, H = {}, {}
    heads = list(re.finditer(r"\bid = \"(\w+)\",[ \t]*\r?\n", eggs))
    for k, m in enumerate(heads):
        chunk = eggs[m.end():heads[k + 1].start() if k + 1 < len(heads) else len(eggs)]
        W[m.group(1)] = [(i, int(w)) for i, w in re.findall(r"id = \"(\w+)\", weight = (\d+)", chunk)]
        hs = re.search(r"hatchSeconds = (\d+)", chunk)
        fs = re.search(r"firstHatchSeconds = (\d+)", chunk)
        H[m.group(1)] = (int(hs.group(1)) if hs else None, int(fs.group(1)) if fs else None)
    T["LUAU_HATCH"] = H
    T["LUAU_WEIGHTS"] = W
    # City Level
    cl = _read("CityLevel.luau")
    T["XP_FIRST"] = _table(cl, "FIRST_PLACE")
    T["XP_TIER"] = _table(cl, "TIER")
    T["XP_PEAK"] = _scalar(cl, "PEAK")
    T["XP_LAND"] = _scalar(cl, "LAND")
    T["LEVELS"] = [int(x) for x in re.search(r"LEVELS[^=]*=\s*\{([^}]*)\}", cl).group(1).split(",")]
    T["CRADLE3_LEVEL"] = _scalar(cl, "CRADLE3_LEVEL")
    T["FIRST_RANDOM_HATCH_SECONDS"] = _scalar(cfg, "FIRST_RANDOM_HATCH_SECONDS")
    # Suburban pass: the shop rows as shipped (Tuning.SHOP, Tuning.SHOP_LADDER)
    shop = {}
    sm = re.search(r"\bSHOP\s*=\s*\{(.*?)\n\t\},", tun, re.S)
    for m in re.finditer(r"(\w+)\s*=\s*\{\s*egg\s*=\s*\"(\w+)\",\s*base\s*=\s*([0-9.]+),\s*chance\s*=\s*([0-9.]+),\s*"
                         r"qty\s*=\s*\{\s*(\d+),\s*(\d+)\s*\}((?:,\s*\w+\s*=\s*[0-9.]+)*)(?:,\s*vendor\s*=\s*\"\w+\")?\s*\}",  # M12 B34: vendor
                         sm.group(1) if sm else ""):
        extra = dict((k, _num(v)) for k, v in re.findall(r"(\w+)\s*=\s*([0-9.]+)", m.group(7)))
        shop[m.group(1)] = {"egg": m.group(2), "base": _num(m.group(3)), "chance": float(m.group(4)),
                            "qty": (int(m.group(5)), int(m.group(6))), "step": extra.get("step"),
                            "stepsMax": extra.get("stepsMax")}
    T["SHOP_ROWS"] = shop
    lm = re.search(r"\bSHOP_LADDER\s*=\s*\{([^}]*)\}", tun)
    T["SHOP_LADDER"] = re.findall(r"\"(\w+)\"", lm.group(1)) if lm else []
    # egg -> theme (Eggs.luau THEMED_TYPES `theme = "..."`; classic eggs: their buildings' theme)
    themes = {}
    for k, m in enumerate(heads):
        chunk = eggs[m.end():heads[k + 1].start() if k + 1 < len(heads) else len(eggs)]
        tm = re.match(r"\s*theme\s*=\s*\"(\w+)\"", chunk)
        if tm:
            themes[m.group(1)] = tm.group(1)
    T["LUAU_EGG_THEME"] = themes
    return T


LUAU = load_luau()


def shipped_eggs(L):
    """The eight shop rows exactly as shipped: Tuning.SHOP in SHOP_LADDER order + Eggs.luau weights / hatch times."""
    out = []
    for key in L["SHOP_LADDER"]:
        row = L["SHOP_ROWS"].get(key)
        if row is None:
            raise SystemExit("eggs8_sim: Tuning.SHOP_LADDER names %s but Tuning.SHOP has no such row" % key)
        h, f = L["LUAU_HATCH"].get(row["egg"], (None, None))
        if h is None:
            raise SystemExit("eggs8_sim: Eggs.luau has no hatchSeconds for egg %s (row %s)" % (row["egg"], key))
        pool = L["LUAU_WEIGHTS"].get(row["egg"])
        theme = L["CATALOG"][pool[0][0]]["theme"] if pool else None
        out.append(dict(key=key, egg=row["egg"], theme=theme, base=row["base"], step=row["step"],
                        stepsMax=row["stepsMax"], chance=row["chance"], qty=row["qty"], hatch=h,
                        first=f if f is not None else L["FIRST_RANDOM_HATCH_SECONDS"], w="luau"))
    return out


def build_tuning(name, overrides=None):
    """Tuning dict for a run: Luau values + the egg table (+ the proposal's overrides)."""
    T = {k: (dict(v) if isinstance(v, dict) else list(v) if isinstance(v, list) else v) for k, v in LUAU.items()}
    if name == "shipped":
        eggs = shipped_eggs(LUAU)
    else:
        eggs = [dict(e) for e in (EGGS_PROPOSED if name == "proposed" else EGGS_CONTRACT)]
    if name == "proposed":
        T["INCOME_PER_MIN"] = dict(TUNING_PROPOSED["INCOME_PER_MIN"])
        T["THEME_PICK_COST"] = dict(TUNING_PROPOSED["THEME_PICK_COST"])
        T["LAND"] = [(p, LUAU["LAND"][i][1]) for i, p in enumerate(TUNING_PROPOSED["LAND_PRICES"])]
    for k, v in (overrides or {}).items():
        if k.startswith("egg."):           # egg.Suburban.base = 45
            _, key, field = k.split(".")
            for e in eggs:
                if e["key"] == key:
                    e[field] = v
        else:
            T[k] = v
    cat = T["CATALOG"]
    if name == "contract":
        for e in eggs:
            if T["LUAU_WEIGHTS"].get(e["egg"]):
                e["w"] = "luau"
                h, f = T["LUAU_HATCH"].get(e["egg"], (None, None))
                e["hatch"] = h or e["hatch"]
                e["first"] = f or 60       # Config.FIRST_RANDOM_HATCH_SECONDS for classic eggs
    for e in eggs:
        if e["w"] == "luau":
            e["pool"] = list(T["LUAU_WEIGHTS"][e["egg"]])
        else:
            ids = [b for b in cat if cat[b]["theme"] == e["theme"]]
            e["pool"] = [(b, e["w"][cat[b]["rarity"]]) for b in ids if e["w"].get(cat[b]["rarity"], 0) > 0]
        tot = sum(w for _, w in e["pool"])
        e["probs"] = [(b, w / tot) for b, w in e["pool"]]
        e["cum"] = []
        acc = 0
        for b, w in e["pool"]:
            acc += w
            e["cum"].append((acc / tot, b))
        e["ids"] = [b for b in cat if cat[b]["theme"] == e["theme"]]
        e["book"] = cat[e["ids"][0]]["family"] if cat[e["ids"][0]]["classic"] else e["theme"]
    T["EGGS"] = eggs
    T["NAME"] = name
    return T


def price(T, e, n):
    """Shop.price: base x (1 + step x min(n, stepsMax)), nearest PRICE_ROUND_TO, at least one PRICE_ROUND_TO."""
    step = e["step"] if e.get("step") is not None else T["PRICE_STEP"]
    smax = e["stepsMax"] if e.get("stepsMax") is not None else T["PRICE_STEPS_MAX"]
    raw = e["base"] * (1 + step * min(n, smax))
    r = T["PRICE_ROUND_TO"]
    return max(int(math.floor(raw / r + 0.5) * r), r)


def egg_mean_income(T, e):
    inc = T["INCOME_PER_MIN"]
    return sum(p * inc[T["CATALOG"][b]["rarity"]] for b, p in e["probs"])


def rarity_odds(T, e):
    out = {}
    for b, p in e["probs"]:
        r = T["CATALOG"][b]["rarity"]
        out[r] = out.get(r, 0) + p
    return out


_LINEUP_CACHE = {}


def lineup(T, idx):
    key = (T["NAME"], id(T["EGGS"]), idx)
    lu = _LINEUP_CACHE.get(key)
    if lu is None:
        tt = {"SHOP": {e["key"]: {"egg": e["egg"], "base": e["base"], "chance": e["chance"], "qty": e["qty"]}
                       for e in T["EGGS"]}}
        lu = {f: o["qty"] for f, o in SS.lineup(idx, tt).items()}
        if len(_LINEUP_CACHE) > 400000:
            _LINEUP_CACHE.clear()
        _LINEUP_CACHE[key] = lu
    return lu


# --------------------------------------------------------------------------------------------- income model
def rate_of(T, hc, hb, nc, nb):
    """Coins per minute of the placed city from Home count/base sum and non-Home count/base sum (see header)."""
    bonus = T["INCOME_STAR_BONUS"]
    e = min(hc * nc, 3 * min(hc, nc))
    r = 0.0
    if hc:
        r += hb * (1 + bonus * min(3 * hc, e) / hc)
    if nc:
        r += nb * (1 + bonus * min(3 * nc, e) / nc)
    return r


# --------------------------------------------------------------------------------------------- player
SCHEDULES = {
    "opening": [(0, 60 * 60)],
    "short": [(19 * 3600, 10 * 60)],
    "regular": [(8 * 3600, 20 * 60), (18 * 3600, 20 * 60)],
    "long": [(10 * 3600, 90 * 60), (18 * 3600, 90 * 60)],
}
MAX_DAYS = {"opening": 1, "short": 180, "regular": 90, "long": 30}
SAVE_TIER_MIN = 10
SAVE_LAND_MIN = 60
PLAY_SNAPS = [10, 30, 60, 120, 300, 600, 1200]           # minutes of play
DAY_SNAPS = [1, 3, 7, 14, 30, 60]
BUCKETS = [(0, 30), (30, 120), (120, 300), (300, 1200), (1200, 10 ** 9)]  # minutes of play


class Player:
    def __init__(self, T, kind, seed, policy="climber", picks=True, forced=None):
        self.T, self.kind, self.policy, self.picks_on, self.forced = T, kind, policy, picks, forced
        self.rng = random.Random(seed)
        self.offset = self.rng.randrange(0, 100000) * 300 + self.rng.randrange(0, 300) + 1794441600
        self.eggs = T["EGGS"]
        self.inc = T["INCOME_PER_MIN"]
        self.cat = T["CATALOG"]
        self.t = 0.0
        self.play = 0.0
        self.coins = 0.0
        self.hc = self.nc = 0
        self.hb = self.nb = 0.0
        self.rate = 0.0
        self.placed = {}            # (grp, rarity) -> count
        self.storage = 0
        self.cradles = []           # [egg index, ready t]
        self.unlocked = T["CRADLES_START"]
        self.shelf = []             # egg indexes
        self.count = [0] * len(self.eggs)
        self.window = None
        self.stock = {}
        self.bought = {}
        self.first_done = set()
        self.owned = set()
        self.owned_count = {}
        self.stamps = {}
        self.land = 1
        self.xp = 0
        self.level = 1
        self.peak = 0
        self.tiers = set()
        self.ms = {}                # milestone -> (play min, day)
        self.snap_play = {}
        self.snap_day = {}
        self.buckets = [[0.0, 0.0, 0.0, 0.0] for _ in BUCKETS]   # online s: coins, cradles, stock/other, total
        self.sub_hatched = 0
        self.sub_hatch_at = {}      # milestone -> Suburban eggs hatched by then
        self.buys = []              # (play min, key, price) - opening only
        self.spent_eggs = 0
        self.spent_land = 0
        self.estate_how = None

    # ---------------------------------------------------------------- helpers
    def mark(self, k, **extra):
        if k not in self.ms:
            self.ms[k] = (self.play / 60, int(self.t // DAY) + 1)
            if extra:
                self.ms[k + ":x"] = extra

    def cells(self):
        x0, x1, z0, z1 = self.T["LAND"][self.land - 1][1]
        return (x1 - x0 + 1) * (z1 - z0 + 1)

    def n_placed(self):
        return self.hc + self.nc

    def free(self):
        return self.cells() - self.n_placed()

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
        self.rate = rate_of(self.T, self.hc, self.hb, self.nc, self.nb)

    def weakest(self):
        best = None
        for (g, r), n in self.placed.items():
            if n > 0:
                v = self.inc[r]
                if best is None or v < best[0] or (v == best[0] and ((g == "H") == (self.hc >= self.nc))):
                    best = (v, g, r)
        return best

    def gain(self, b):
        """Income per minute gained by placing b now (replacing the weakest when the plot is full)."""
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
        return rate_of(self.T, hc, hb, nc, nb) - self.rate

    def place(self, b):
        g, r = self.grp(b), self.cat[b]["rarity"]
        v = self.inc[r]
        if self.free() <= 0:
            w = self.weakest()
            if w is None or v <= w[0]:
                self.storage += 1
                return False
            self.placed[(w[1], w[2])] -= 1
            self._add(w[1], w[0], -1)
            self.storage += 1
        self.placed[(g, r)] = self.placed.get((g, r), 0) + 1
        self._add(g, v)
        self.recompute()
        if self.free() <= 2:
            self.mark("plot_full_%d" % self.land)
        n = self.n_placed()
        if n > self.peak:
            self.add_xp((n - self.peak) * self.T["XP_PEAK"])
            self.peak = n
        return True

    def add_xp(self, x):
        self.xp += x
        L = self.T["LEVELS"]
        while self.level < len(L) and self.xp >= L[self.level]:
            self.level += 1
        if self.level >= self.T["CRADLE3_LEVEL"] and self.unlocked < self.T["CRADLES_MAX"]:
            self.unlocked = self.T["CRADLES_MAX"]
            self.mark("cradle3")

    def gain_building(self, b, how, egg_i=None):
        c = self.cat[b]
        was = b in self.owned
        if egg_i is not None:
            e = self.eggs[egg_i]
            self.stamps[e["book"]] = self.stamps.get(e["book"], 0) + (self.T["STAMPS_DUPLICATE"] if was else self.T["STAMPS_NEW"])
        self.owned.add(b)
        self.owned_count[b] = self.owned_count.get(b, 0) + 1
        if not was:
            self.add_xp(self.T["XP_FIRST"].get(c["rarity"], 10))
            key = (c["theme"], c["rarity"])
            if key not in self.tiers and all(x in self.owned for x in self.cat if self.cat[x]["theme"] == c["theme"]
                                             and self.cat[x]["rarity"] == c["rarity"]):
                self.tiers.add(key)
                self.add_xp(self.T["XP_TIER"].get(c["rarity"], 20))
        if c["theme"] != "starter":
            rk = RANK[c["rarity"]]
            for r in ("Rare", "Legendary", "Mythic", "Celestial"):
                if rk >= RANK[r]:
                    self.mark("first_" + r, how=how)
            if c["theme"] == "suburban":
                if b == ESTATE:
                    self.mark("estate", how=how)
                    if self.estate_how is None:
                        self.estate_how = how
                        self.sub_hatch_at["estate"] = self.sub_hatched
                if all(x in self.owned for x in self.eggs[0]["ids"]):
                    self.mark("suburban_set")
                    self.sub_hatch_at.setdefault("suburban_set", self.sub_hatched)
                if c["rarity"] == "Legendary":
                    self.sub_hatch_at.setdefault("sub_legendary", self.sub_hatched)
        self.place(b)

    # ---------------------------------------------------------------- shop
    def roll_window(self):
        w = int((self.t + self.offset) // self.T["SHOP_WINDOW_SECONDS"])
        if w != self.window:
            self.window = w
            self.stock = lineup(self.T, w)
            self.bought = {}

    def left(self, i):
        k = self.eggs[i]["key"]
        return self.stock.get(k, 0) - self.bought.get(k, 0)

    def price(self, i):
        return price(self.T, self.eggs[i], self.count[i])

    def buy(self, i):
        pr = self.price(i)
        self.coins -= pr
        self.spent_eggs += pr
        self.count[i] += 1
        k = self.eggs[i]["key"]
        self.bought[k] = self.bought.get(k, 0) + 1
        self.shelf.append(i)
        self.mark("egg_" + k)
        if self.kind == "opening" and len(self.buys) < 40:
            self.buys.append((self.play / 60, k, pr))

    def next_land(self):
        return self.T["LAND"][self.land][0] if self.land < len(self.T["LAND"]) else None

    def wants_land(self):
        return self.next_land() is not None and self.free() <= 2

    def hatch_secs(self, i):
        e = self.eggs[i]
        return e["hatch"] if e["key"] in self.first_done else e["first"]

    def egg_value(self, i):
        """Expected value of one egg i in coins/min: income gain of placing it now, plus the building's own income
        once more when it is a building the player has never owned (collection pull)."""
        tot = 0.0
        for b, p in self.eggs[i]["probs"]:
            g = self.gain(b)
            if b not in self.owned:
                g += self.inc[self.cat[b]["rarity"]]
            tot += p * g
        return tot

    def score(self, i):
        """Value per minute of cost: the price in minutes of current income + the cradle-minutes the egg occupies."""
        cost = self.price(i) / max(self.rate, 1.0) + self.hatch_secs(i) / 60 / max(1, self.unlocked)
        return self.egg_value(i) / cost

    def queue_room(self, cap=None):
        """Normal buying keeps at most cradles + 2 eggs in hand; a new tier or a top egg may use the whole shelf."""
        if len(self.shelf) >= self.T["SHELF_CAP"]:
            return False
        return cap == "shelf" or len(self.shelf) + len(self.cradles) < self.unlocked + 2

    def offers(self):
        return [i for i in range(len(self.eggs)) if self.left(i) > 0]

    def theme_open(self, i):
        return any(b not in self.owned for b in self.eggs[i]["ids"])

    def choose(self):
        """-> ('buy', i) | ('wait_coins', i) | ('full'|'stock'|'none', None)."""
        if not self.queue_room("shelf"):
            return "full", None
        offers = self.offers()
        if not offers:
            return "stock", None
        if self.policy == "spam":
            if self.left(0) > 0 and self.queue_room():
                return ("buy", 0) if self.coins >= self.price(0) else ("wait_coins", 0)
            return ("full", None) if self.left(0) > 0 else ("stock", None)
        if self.policy == "climber":
            # 1. a tier never bought: buy it, or save for it when it is <= SAVE_TIER_MIN minutes of income away
            new = [i for i in offers if self.count[i] == 0]
            if new:
                i = max(new)
                pr = self.price(i)
                if self.coins >= pr:
                    return "buy", i
                if self.rate > 0 and (pr - self.coins) / self.rate <= SAVE_TIER_MIN:
                    return "wait_coins", i
            # 2. rich: the highest in-stock tier whose collection is open, when the wallet holds 3x its price
            #    (or the wallet is at least half full)
            top = [i for i in offers if self.theme_open(i)]
            if top:
                i = max(top)
                pr = self.price(i)
                if self.coins >= 3 * pr or (self.coins >= pr and self.coins >= self.T["WALLET_CAP"] / 2):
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
            nl = self.next_land()
            if nl is not None and self.coins >= nl:
                self.mark("land_afford_%d" % (self.land + 1))
            if self.wants_land():
                if self.coins >= nl:
                    self.coins -= nl
                    self.spent_land += nl
                    self.land += 1
                    self.add_xp(self.T["XP_LAND"])
                    self.mark("land_%d" % self.land)
                    # buildings in storage go back out (best first) once there is room
                    continue
                if self.rate > 0 and (nl - self.coins) / self.rate <= SAVE_LAND_MIN:
                    return "coins"
            what, i = self.choose()
            if what == "buy":
                self.buy(i)
                self.load()
                continue
            return {"wait_coins": "coins", "full": "cradles", "stock": "stock", "none": "stock"}[what]

    # ---------------------------------------------------------------- eggs
    def load(self, leaving=False):
        while len(self.cradles) < self.unlocked and self.shelf:
            # online: the highest tier first (the exciting egg); leaving: the longest hatch first (it warms offline)
            if leaving:
                self.shelf.sort(key=lambda i: (-self.hatch_secs(i), -i))
            else:
                self.shelf.sort(key=lambda i: -i)
            i = self.shelf.pop(0)
            secs = self.hatch_secs(i)
            self.first_done.add(self.eggs[i]["key"])
            self.cradles.append([i, self.t + secs])

    def roll(self, i):
        e = self.eggs[i]
        if self.forced == "dupes":
            # named worst case: every hatch is the most common building of the egg, so after the first hatches
            # everything is a duplicate and no Legendary / Mythic ever comes by luck
            ordered = sorted(e["probs"], key=lambda bp: -bp[1])
            owned = [b for b, _ in ordered if b in self.owned]
            return owned[0] if owned else ordered[0][0]
        r = self.rng.random()
        for c, b in e["cum"]:
            if r < c:
                return b
        return e["cum"][-1][1]

    def hatch(self):
        for slot in list(self.cradles):
            if slot[1] <= self.t:
                self.cradles.remove(slot)
                i = slot[0]
                if i == 0:
                    self.sub_hatched += 1
                self.gain_building(self.roll(i), "luck", i)

    def picks(self):
        if not self.picks_on:
            return
        for e in self.eggs:
            book = e["book"]
            while True:
                missing = [b for b in e["ids"] if b not in self.owned]
                if not missing:
                    break
                tgt = max(missing, key=lambda b: (RANK[self.cat[b]["rarity"]], -e["ids"].index(b)))
                if self.cat[tgt]["classic"]:
                    cost = self.T["BLUEPRINT_COST"]
                else:
                    cost = self.T["THEME_PICK_COST"].get(self.cat[tgt]["rarity"])
                if cost is None:
                    # rarity without a pick price: target the rarest PRICED missing building instead
                    priced = [b for b in missing if self.T["THEME_PICK_COST"].get(self.cat[b]["rarity"])]
                    if not priced:
                        break
                    tgt = max(priced, key=lambda b: RANK[self.cat[b]["rarity"]])
                    cost = self.T["THEME_PICK_COST"][self.cat[tgt]["rarity"]]
                if self.stamps.get(book, 0) < cost:
                    break
                self.stamps[book] -= cost
                self.gain_building(tgt, "pick")

    # ---------------------------------------------------------------- time
    def snapshot(self):
        return (self.rate, self.coins, self.land, self.n_placed(), len(self.owned))

    def advance(self, t2, state):
        if t2 <= self.t:
            return
        dt = t2 - self.t
        pm = self.play / 60
        bi = next(i for i, (a, b) in enumerate(BUCKETS) if a <= pm < b)
        bk = self.buckets[bi]
        bk[3] += dt
        if state == "coins":
            bk[0] += dt
        elif state == "cradles":
            bk[1] += dt
        else:
            bk[2] += dt
        before = self.play
        self.play += dt
        self.t = t2
        self.coins = min(self.T["WALLET_CAP"], self.coins + self.rate * dt / 60)
        for s in PLAY_SNAPS:
            if before < s * 60 <= self.play:
                self.snap_play[s] = self.snapshot()

    def step(self):
        self.roll_window()
        self.hatch()
        self.picks()
        self.load()
        st = self.shop_loop()
        self.load()
        # an egg waiting on the shelf for a free cradle means the cradles are the limit
        return "cradles" if self.shelf else st

    def next_event(self, end, state):
        c = [end, (math.floor((self.t + self.offset) / 300) + 1) * 300 - self.offset]
        c += [s[1] for s in self.cradles if s[1] > self.t]
        if self.rate > 0:
            tgt = []
            nl = self.next_land()
            if nl is not None and self.coins < nl:
                tgt.append(nl)
            for i in self.offers():
                p = self.price(i)
                if p > self.coins:
                    tgt.append(p)
            if tgt:
                need = min(tgt) - self.coins
                c.append(self.t + max(1.0, need * 60 / self.rate + 1e-6))
        return max(self.t + 1, min(x for x in c if x > self.t + 1e-9))

    def session(self, start, length, first):
        if not first:
            gap = start - self.t
            self.coins = min(self.T["WALLET_CAP"], self.coins + self.rate * self.T["OFFLINE_INCOME_RATE"]
                             * min(gap, self.T["OFFLINE_INCOME_CAP_SECONDS"]) / 60)
        self.t = float(start)
        end = start + length
        if first:
            self.advance(start + 15, "tutorial")
            self.gain_building("cozy_cottage", "starter")
            self.advance(start + 40, "tutorial")
            self.gain_building("oak_tree", "starter")
            self.mark("starters_placed")
        while True:
            st = self.step()
            if self.t >= end:
                break
            self.advance(min(end, self.next_event(end, st)), st)
        self.load(leaving=True)

    def done(self):
        need = ["egg_" + e["key"] for e in self.eggs] + ["estate", "suburban_set", "first_Mythic", "first_Celestial"]
        need += ["land_%d" % (k + 1) for k in range(1, len(self.T["LAND"]))]
        return all(k in self.ms for k in need)

    def run(self, max_days=None):
        first = True
        days = max_days or MAX_DAYS[self.kind]
        for day in range(days):
            for start, length in SCHEDULES[self.kind]:
                self.session(day * DAY + start, length, first)
                first = False
            d = day + 1
            if d in DAY_SNAPS:
                self.snap_day[d] = self.snapshot()
            if max_days is None and self.done() and d >= 14:
                break
        return self


# --------------------------------------------------------------------------------------------- running
def _one(args):
    tname, overrides, kind, seed, policy, picks, forced, max_days = args
    T = _tuning_cached(tname, overrides)
    p = Player(T, kind, seed, policy, picks, forced).run(max_days)
    return {"ms": p.ms, "snap_play": p.snap_play, "snap_day": p.snap_day, "buckets": p.buckets,
            "sub_hatch_at": p.sub_hatch_at, "buys": p.buys if kind == "opening" else None,
            "count": p.count, "spent": (p.spent_eggs, p.spent_land), "stamps_left": p.stamps.get("suburban", 0)}


_TCACHE = {}


def _tuning_cached(tname, overrides):
    key = (tname, repr(sorted((overrides or {}).items())))
    if key not in _TCACHE:
        _TCACHE[key] = build_tuning(tname, overrides)
    return _TCACHE[key]


POOL = None


def run_many(tname, kind, n, seed, policy="climber", picks=True, overrides=None, max_days=None, forced=None):
    jobs = [(tname, overrides, kind, seed * 1000003 + k, policy, picks, forced, max_days) for k in range(n)]
    if POOL is not None and n >= 200:
        return POOL.map(_one, jobs, chunksize=max(1, n // 200))
    return [_one(j) for j in jobs]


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


def ms_row(res, k):
    hits = [r["ms"][k] for r in res if k in r["ms"]]
    n = len(res)
    if not hits:
        return "0%", "-", "-"
    reach = len(hits) / n
    plays = [h[0] for h in hits]
    days = [h[1] for h in hits]
    # p90 over ALL players: unreached counts as "beyond the horizon"
    if reach >= 0.9:
        p90p, p90d = fmt_min(pct(plays, 0.9 / reach if reach < 1 else 0.9)), str(pct(days, 0.9 / reach if reach < 1 else 0.9))
    else:
        p90p, p90d = ">horizon", ">horizon"
    if reach >= 0.5:
        medp, medd = fmt_min(pct(plays, 0.5 / reach)), str(pct(days, 0.5 / reach))
    else:
        medp, medd = ">horizon", ">horizon"
    return "%.0f%%" % (reach * 100), "%s / %s" % (medp, p90p), "%s / %s" % (medd, p90d)


# --------------------------------------------------------------------------------------------- report blocks
def header(T):
    print("All numbers below: TUNING ESTIMATES (SIMULATION), tools/eggs8_sim.py, not measured play data.")
    print("Tuning set: %s. Catalogue themes filled from the fallback table (not yet in Buildings.luau): %s"
          % (T["NAME"], ", ".join(T["FALLBACK_THEMES"]) or "none"))
    print()


def table_eggs(T):
    print("| # | key (egg id) | theme | base | first 6 prices | cap | stock | hatch / first | rarity odds | mean income/building |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for n, e in enumerate(T["EGGS"], 1):
        ps = [price(T, e, k) for k in range(6)]
        cap = price(T, e, 10 ** 6)
        ro = rarity_odds(T, e)
        odds = ", ".join("%s %.1f%%" % (r[0] if r != "Celestial" else "Cel", ro[r] * 100) for r in RARITIES if r in ro)
        print("| %d | %s (%s) | %s | %s | %s | %s | %s %d-%d | %ds / %ds | %s | %.1f |" % (
            n, e["key"], e["egg"], e["theme"], fmt_k(e["base"]), ", ".join(fmt_k(p) for p in ps), fmt_k(cap),
            "always" if e["chance"] >= 1 else "%.2f" % e["chance"], e["qty"][0], e["qty"][1], e["hatch"], e["first"],
            odds, egg_mean_income(T, e)))
    print()


def block_opening(T, n, seed):
    print("## OPENING (one 60-minute first session, %d players; times are minutes:seconds after JOIN)" % n)
    res = run_many(T["NAME"], "opening", n, seed, overrides=T.get("_ov"))
    keys = [("starters_placed", "both starters placed"), ("egg_Suburban", "1st shop egg (Suburban) bought"),
            ("egg_Garden", "1st Garden egg"), ("egg_Cottage", "1st Cottage egg"), ("egg_Market", "1st Market egg"),
            ("first_Rare", "1st Rare or better"), ("first_Legendary", "1st Legendary or better"),
            ("cradle3", "3rd cradle (City Level 3)"), ("land_afford_2", "coins first >= land level 2 price")]
    print("| event | reached in 60 min | median | p90 |")
    print("|---|---|---|---|")
    for k, label in keys:
        hits = [r["ms"][k][0] for r in res if k in r["ms"]]
        if hits:
            reach = len(hits) / n
            med = fmt_min(pct(hits, min(1, 0.5 / reach))) if reach >= 0.5 else ">60"
            p90 = fmt_min(pct(hits, min(1, 0.9 / reach))) if reach >= 0.9 else ">60"
        else:
            reach, med, p90 = 0, ">60", ">60"
        print("| %s | %.0f%% | %s | %s |" % (label, reach * 100, med, p90))
    print()
    # purchase sequences
    seqs = {}
    for r in res:
        s = " ".join(k[0] for _, k, _ in r["buys"][:6])
        seqs[s] = seqs.get(s, 0) + 1
    top = sorted(seqs.items(), key=lambda kv: -kv[1])[:5]
    print("First six purchases (S = Suburban, G = Garden, C = Cottage, M = Market), most common orders: "
          + "; ".join("%s %.0f%%" % (s, c * 100 / n) for s, c in top))
    for j in range(6):
        ts = [r["buys"][j][0] for r in res if len(r["buys"]) > j]
        ps = [r["buys"][j][2] for r in res if len(r["buys"]) > j]
        ks = {}
        for r in res:
            if len(r["buys"]) > j:
                ks[r["buys"][j][1]] = ks.get(r["buys"][j][1], 0) + 1
        print("  purchase %d: median %s, p90 %s, median price %d, mix %s" % (
            j + 1, fmt_min(pct(ts, .5)), fmt_min(pct(ts, .9)), pct(ps, .5),
            ", ".join("%s %.0f%%" % (k, v * 100 / len(ts)) for k, v in sorted(ks.items(), key=lambda kv: -kv[1]))))
    print()
    print("Income (coins/min) at 10 / 30 / 60 min of play: median %s / %s / %s; eggs bought by 60 min: median %d" % (
        fmt_k(pct([r["snap_play"][10][0] for r in res], .5)), fmt_k(pct([r["snap_play"][30][0] for r in res], .5)),
        fmt_k(pct([r["snap_play"][60][0] for r in res], .5)), pct([sum(r["count"]) for r in res], .5)))
    print()
    return res


def opening_analytic(T):
    """The 'next move' comparison right after egg #1 hatches (deterministic)."""
    inc = T["INCOME_PER_MIN"]
    base = rate_of(T, 1, inc["Common"], 1, inc["Common"])           # cottage + oak adjacent: 24/min
    sub = T["EGGS"][0]
    p0 = price(T, sub, 0)
    print("### Opening arithmetic (closed form, starters adjacent)")
    print("Starters: Cozy Cottage (Home, Common) + Oak Tree (Green, Common) side by side = 1 star each = %.1f coins/min." % base)
    coins_at_tree = inc["Common"] * 25 / 60
    t1 = 40 + max(0, p0 - coins_at_tree) / base * 60
    print("Egg #1 (Suburban, %d coins): affordable %.0f s after join (%.0f s after the tree), hatches %d s later." % (
        p0, t1, t1 - 40, sub["first"]))
    # after a Common Suburban
    r_common = rate_of(T, 2, 2 * inc["Common"], 1, inc["Common"])
    ev = 0.0
    for b, p in sub["probs"]:
        v = inc[T["CATALOG"][b]["rarity"]]
        ev += p * (rate_of(T, 2, inc["Common"] + v, 1, inc["Common"]) - base)
    print("A Common pull: %.1f -> %.1f coins/min (+%.0f%%); expected gain of one Suburban egg here: +%.1f/min." % (
        base, r_common, (r_common / base - 1) * 100, ev))
    print()
    print("| next move after egg #1 | price | affordable after (min, at %.0f/min, wallet 0) | expected income gain | payback (min) |" % r_common)
    print("|---|---|---|---|---|")
    rows = []
    sub2 = price(T, sub, 1)
    rows.append(("Suburban egg #2", sub2, ev))
    g = T["EGGS"][1]
    evg = 0.0
    for b, p in g["probs"]:
        v = inc[T["CATALOG"][b]["rarity"]]
        evg += p * (rate_of(T, 2, 2 * inc["Common"], 2, inc["Common"] + v) - r_common)
    rows.append(("Garden egg (rung 2)", price(T, g, 0), evg))
    for e in T["EGGS"][2:4]:
        eve = 0.0
        for b, p in e["probs"]:
            c = T["CATALOG"][b]
            v = inc[c["rarity"]]
            if c["family"] == "Home" and not c["wild"]:
                eve += p * (rate_of(T, 3, 2 * inc["Common"] + v, 1, inc["Common"]) - r_common)
            else:
                eve += p * (rate_of(T, 2, 2 * inc["Common"], 2, inc["Common"] + v) - r_common)
        rows.append(("%s egg" % e["key"], price(T, e, 0), eve))
    rows.append(("Land level 2 (+16 cells)", T["LAND"][1][0], 0.0))
    for label, pr, gain in rows:
        print("| %s | %s | %.1f | %+.1f/min | %s |" % (label, fmt_k(pr), pr / r_common, gain,
                                                       "%.1f" % (pr / gain) if gain > 0 else "never (plot has 61 free cells)"))
    print()


def block_sessions(T, n, seed, kinds=("short", "regular", "long")):
    allres = {}
    for kind in kinds:
        allres[kind] = run_many(T["NAME"], kind, n, seed + {"short": 11, "regular": 22, "long": 33}[kind], overrides=T.get("_ov"))
    print("## Player types (%d players each). Play time h:mm (or m:ss) of ONLINE play, and calendar day (day 1 = join)" % n)
    print("Schedules: short = 1 x 10 min/day (19:00); regular = 2 x 20 min/day (08:00, 18:00); long = 2 x 90 min/day "
          "(10:00, 18:00). Horizon: short %d days, regular %d, long %d ('>horizon' = not reached by enough players)."
          % (MAX_DAYS["short"], MAX_DAYS["regular"], MAX_DAYS["long"]))
    print()
    keys = [("egg_Suburban", "1st shop egg"), ("first_Rare", "1st Rare+"), ("first_Legendary", "1st Legendary+"),
            ("first_Mythic", "1st Mythic+ (any egg)"), ("estate", "Lantern Hill Estate (Suburban Mythic)"),
            ("suburban_set", "Suburban set 12/12"), ("first_Celestial", "1st Celestial (any egg)")]
    keys += [("egg_" + e["key"], "1st %s egg (tier %d, %s)" % (e["key"], i + 1, fmt_k(e["base"])))
             for i, e in enumerate(T["EGGS"]) if i > 0]
    keys += [("cradle3", "3rd cradle")]
    for k in range(1, len(T["LAND"])):
        keys += [("plot_full_%d" % k, "plot <= 2 free cells at land level %d (%d cells)" % (k, _cells(T, k))),
                 ("land_afford_%d" % (k + 1), "coins first >= land level %d price" % (k + 1)),
                 ("land_%d" % (k + 1), "land level %d bought (%s, +%d cells)" % (k + 1, fmt_k(T["LAND"][k][0]),
                                                                       _cells(T, k + 1) - _cells(T, k)))]
    print("| milestone | " + " | ".join("%s reached / play median / p90 / day median / p90" % k for k in kinds) + " |")
    print("|---|" + "---|" * len(kinds))
    for k, label in keys:
        cells = []
        for kind in kinds:
            reach, play, day = ms_row(allres[kind], k)
            cells.append("%s / %s / %s" % (reach, play, day))
        print("| %s | %s |" % (label, " | ".join(cells)))
    print()
    # estate by luck vs pick
    print("Lantern Hill Estate: share by luck vs by stamp pick; Suburban eggs hatched when it arrived (median / p90):")
    for kind in kinds:
        res = allres[kind]
        hows = [r["ms"]["estate:x"]["how"] for r in res if "estate:x" in r["ms"]]
        cnt = [r["sub_hatch_at"]["estate"] for r in res if "estate" in r["sub_hatch_at"]]
        if hows:
            print("  %s: luck %.0f%%, pick %.0f%% (of %d reached); eggs hatched %d / %d" % (
                kind, 100 * hows.count("luck") / len(hows), 100 * hows.count("pick") / len(hows), len(hows),
                pct(cnt, .5), pct(cnt, .9)))
    print()
    # income
    print("### Coins per minute (online rate, median) and wallet")
    print("| player | " + " | ".join("play %s" % fmt_min(m) for m in PLAY_SNAPS) + " | " +
          " | ".join("end of day %d" % d for d in DAY_SNAPS) + " |")
    print("|---|" + "---|" * (len(PLAY_SNAPS) + len(DAY_SNAPS)))
    for kind in kinds:
        res = allres[kind]
        cells = []
        for m in PLAY_SNAPS:
            v = [r["snap_play"][m][0] for r in res if m in r["snap_play"]]
            cells.append("%s/min (%d%%)" % (fmt_k(pct(v, .5)), 100 * len(v) // len(res)) if len(v) >= len(res) / 2 else "-")
        for d in DAY_SNAPS:
            v = [r["snap_day"][d] for r in res if d in r["snap_day"]]
            cells.append("%s/min, land %d, %d placed" % (fmt_k(pct([x[0] for x in v], .5)), pct([x[2] for x in v], .5),
                                                         pct([x[3] for x in v], .5)) if len(v) >= len(res) / 2 else "-")
        print("| %s | %s |" % (kind, " | ".join(cells)))
    print()
    print("### What limits the player (share of ONLINE time): coins / cradles / stock-or-nothing-wanted")
    print("| player | " + " | ".join("play %s-%s" % (fmt_min(a), fmt_min(b) if b < 10 ** 8 else "end") for a, b in BUCKETS) + " |")
    print("|---|" + "---|" * len(BUCKETS))
    for kind in kinds:
        res = allres[kind]
        cells = []
        for bi in range(len(BUCKETS)):
            tot = sum(r["buckets"][bi][3] for r in res)
            if tot <= 0:
                cells.append("-")
                continue
            c, cr, o = (sum(r["buckets"][bi][j] for r in res) / tot for j in range(3))
            cells.append("%.0f%% / %.0f%% / %.0f%%" % (c * 100, cr * 100, o * 100))
        print("| %s | %s |" % (kind, " | ".join(cells)))
    print()
    return allres


def _cells(T, level):
    x0, x1, z0, z1 = T["LAND"][level - 1][1]
    return (x1 - x0 + 1) * (z1 - z0 + 1)


def block_exploit(T, n, seed):
    print("## EXPLOIT CHECK: spam the always-stocked Suburban egg vs climb the ladder (regular player, %d each)" % n)
    rows = []
    for policy, label in (("climber", "climber (default policy)"), ("greedy", "greedy: best income per coin, no novelty"),
                          ("spam", "Suburban only (+ land)")):
        res = run_many(T["NAME"], "regular", n, seed + 77, policy=policy, overrides=T.get("_ov"), max_days=30)
        rows.append((label, res))
    print("| policy | income/min at play 1h / 2h / 5h / 10h (median) | end of day 7 / 14 / 30 income | land at day 30 | 1st Mythic+ day median | eggs bought by day 30 (median) |")
    print("|---|---|---|---|---|---|")
    for label, res in rows:
        inc = []
        for m in (60, 120, 300, 600):
            v = [r["snap_play"][m][0] for r in res if m in r["snap_play"]]
            inc.append(fmt_k(pct(v, .5)) if v else "-")
        dd = []
        for d in (7, 14, 30):
            v = [r["snap_day"][d][0] for r in res if d in r["snap_day"]]
            dd.append(fmt_k(pct(v, .5)) if v else "-")
        land = pct([r["snap_day"][30][2] for r in res if 30 in r["snap_day"]], .5)
        _, _, day = ms_row(res, "first_Mythic")
        print("| %s | %s | %s | %d | %s | %d |" % (label, " / ".join(inc), " / ".join(dd), land, day.split(" / ")[0],
                                                  pct([sum(r["count"]) for r in res], .5)))
    print()
    # per-egg economics at the base price and at the cap
    print("Per-egg economics (base income, no stars): coins per (coin/min of expected income) = payback minutes")
    print("| egg | mean income/building | payback at 1st price | at 6th price | at cap | income per cradle-hour |")
    print("|---|---|---|---|---|---|")
    for e in T["EGGS"]:
        m = egg_mean_income(T, e)
        print("| %s | %.1f | %.0f | %.0f | %.0f | %.1f |" % (e["key"], m, price(T, e, 0) / m, price(T, e, 5) / m,
                                                             price(T, e, 10 ** 6) / m, m * 3600 / e["hatch"]))
    print()


def block_unlucky(T, n, seed):
    print("## UNLUCKY RUNS (regular player)")
    res = run_many(T["NAME"], "regular", n, seed + 991, overrides=T.get("_ov"))
    for k, label in (("first_Legendary", "1st Legendary+"), ("estate", "Lantern Hill Estate"),
                     ("suburban_set", "Suburban set 12/12"), ("first_Mythic", "1st Mythic+")):
        hits = sorted(r["ms"][k][0] for r in res if k in r["ms"])
        days = sorted(r["ms"][k][1] for r in res if k in r["ms"])
        if hits:
            print("  %s: median %s (day %d), p90 %s (day %d), p99 %s (day %d), worst %s (day %d)" % (
                label, fmt_min(pct(hits, .5)), pct(days, .5), fmt_min(pct(hits, .9)), pct(days, .9),
                fmt_min(pct(hits, .99)), pct(days, .99), fmt_min(hits[-1]), days[-1]))
    cnt = sorted(r["sub_hatch_at"]["suburban_set"] for r in res if "suburban_set" in r["sub_hatch_at"])
    print("  Suburban eggs hatched to complete the set (stamps on): median %d, p90 %d, worst %d" % (
        pct(cnt, .5), pct(cnt, .9), cnt[-1]))
    print()
    # named worst case
    T2 = _tuning_cached(T["NAME"], T.get("_ov"))
    p = Player(T2, "regular", seed, "climber", True, forced="dupes").run(60)
    print("Named worst case 'Dupe Dana' (regular player; EVERY hatch is the egg's most common building, so after the "
          "first hatches every pull is a duplicate and nothing above Common/Rare ever comes by luck):")
    for k in ("egg_Suburban", "first_Rare", "first_Legendary", "estate", "suburban_set", "first_Mythic",
              "egg_Garden", "egg_Market", "egg_Storybook", "egg_WildWest", "egg_Modern", "egg_Seaside", "land_2"):
        if k in p.ms:
            how = p.ms.get(k + ":x", {}).get("how", "")
            print("  %-16s play %s, day %d %s" % (k, fmt_min(p.ms[k][0]), p.ms[k][1], ("(" + how + ")") if how else ""))
        else:
            print("  %-16s not reached in 60 days" % k)
    print("  Suburban eggs hatched when the Estate arrived: %s; set complete at %s" % (
        p.sub_hatch_at.get("estate"), p.sub_hatch_at.get("suburban_set")))
    print()
    return res


def stamp_path(T):
    """Deterministic stamp guarantee for one theme book (all duplicates after the first new building)."""
    e = T["EGGS"][0]
    cat = T["CATALOG"]
    cost = T["THEME_PICK_COST"]
    order = sorted(e["ids"], key=lambda b: (-RANK[cat[b]["rarity"]], e["ids"].index(b)))
    print("### Stamp guarantee, Suburban book (worst case: first hatch new, every later hatch a duplicate)")
    print("Stamps after k eggs = 1 + 2 (k - 1). Picks in order of the policy (rarest missing first):")
    stamps_needed = 0
    eggs_total = 1
    owned_by_luck = {sorted(e["probs"], key=lambda bp: -bp[1])[0][0]}
    rows = []
    for b in order:
        if b in owned_by_luck:
            continue
        c = cost.get(cat[b]["rarity"])
        if c is None:
            rows.append((b, "-", "not pickable (no THEME_PICK_COST for %s)" % cat[b]["rarity"]))
            continue
        stamps_needed += c
        k = 1 + math.ceil(max(0, stamps_needed - 1) / 2)
        rows.append((b, c, k))
    for b, c, k in rows:
        print("  %-20s %-9s cost %-4s -> guaranteed by Suburban egg #%s" % (b, cat[b]["rarity"], c, k))
    print()


def block_closed(T, n, seed):
    print("## CROSS-CHECK: simulation vs closed form")
    e = T["EGGS"][0]
    ro = rarity_odds(T, e)
    rng = random.Random(seed)
    pL = ro.get("Legendary", 0) + ro.get("Mythic", 0)
    pM = ro.get("Mythic", 0)
    # (1) eggs until first Legendary-or-better from Suburban alone, luck only
    def draws_until(p_hit_ids):
        k = 0
        while True:
            k += 1
            r = rng.random()
            for c, b in e["cum"]:
                if r < c:
                    break
            if b in p_hit_ids:
                return k
    hi_ids = {b for b, _ in e["probs"] if RANK[T["CATALOG"][b]["rarity"]] >= RANK["Legendary"]}
    xs = [draws_until(hi_ids) for _ in range(n)]
    N = 1 / pL
    print("(1) Suburban eggs until the first Legendary-or-better (luck only), p = %.3f, N = 1/p = %.1f:" % (pL, N))
    print("    closed form median 0.69 N = %.1f (exact discrete ceil(ln 0.5 / ln(1-p)) = %d), p90 2.30 N = %.1f (exact %d)" % (
        0.693 * N, math.ceil(math.log(0.5) / math.log(1 - pL)), 2.303 * N, math.ceil(math.log(0.1) / math.log(1 - pL))))
    print("    simulation (%d draws): median %d, p90 %d, mean %.2f (closed-form mean N = %.2f)" % (
        n, pct(xs, .5), pct(xs, .9), statistics.mean(xs), N))
    xs2 = [draws_until({ESTATE}) for _ in range(n)]
    N2 = 1 / pM
    print("(1b) Lantern Hill Estate by luck alone, p = %.3f: closed form median %.0f (exact %d), p90 %.0f (exact %d); "
          "simulation median %d, p90 %d" % (pM, 0.693 * N2, math.ceil(math.log(0.5) / math.log(1 - pM)), 2.303 * N2,
                                              math.ceil(math.log(0.1) / math.log(1 - pM)), pct(xs2, .5), pct(xs2, .9)))
    # (2) coupon collector, unequal probabilities: E[T] = integral_0^inf (1 - prod(1 - e^{-p_i t})) dt (Poissonised)
    ps = [p for _, p in e["probs"]]

    def surv(t):
        prod = 1.0
        for p in ps:
            prod *= 1 - math.exp(-p * t)
        return 1 - prod
    h = 0.05
    integ = 0.0
    t = 0.0
    while t < 5000:
        integ += (surv(t) + surv(t + h)) / 2 * h
        t += h
    # median / p90 of the (Poissonised) completion count
    def cdf(t):
        return 1 - surv(t)
    def inv(q):
        lo, hi = 0.0, 10000.0
        for _ in range(80):
            mid = (lo + hi) / 2
            if cdf(mid) < q:
                lo = mid
            else:
                hi = mid
        return lo
    ids = [b for b, _ in e["probs"]]

    def collect():
        have = set()
        k = 0
        while len(have) < len(ids):
            k += 1
            r = rng.random()
            for c, b in e["cum"]:
                if r < c:
                    break
            have.add(b)
        return k
    ys = [collect() for _ in range(n)]
    print("(2) Suburban set 12/12 by luck alone (coupon collector with unequal odds, E[T] = integral of 1 - prod(1 - e^-p_i t)):")
    print("    closed form mean %.1f eggs, median %.0f, p90 %.0f; simulation (%d players) mean %.1f, median %d, p90 %d" % (
        integ, inv(0.5), inv(0.9), n, statistics.mean(ys), pct(ys, .5), pct(ys, .9)))
    eq = len(ids) * sum(1 / k for k in range(1, len(ids) + 1))
    print("    (equal-odds coupon collector n H(n) for n = 12 would be %.1f: the 1%% Mythic dominates the unequal case)" % eq)
    print()


def block_sensitivity(T, n, seed):
    print("## SENSITIVITY OF THE OPENING (one 60-minute first session, %d players per row)" % n)
    rows = [("proposal", {})]
    for p in (20, 45, 60):
        rows.append(("Suburban base %d" % p, {"egg.Suburban.base": p}))
    rows.append(("Suburban step 0.5 (flatter)", {"egg.Suburban.step": 0.5}))
    rows.append(("Suburban step 2.0 (steeper)", {"egg.Suburban.step": 2.0}))
    rows.append(("odds Common-heavy 20/4/2/0.5 per bldg", {"egg.Suburban.w": {"Common": 200, "Rare": 40, "Legendary": 20, "Mythic": 5}}))
    rows.append(("odds Rare-heavy 13/8.5/4/1 per bldg", {"egg.Suburban.w": {"Common": 130, "Rare": 85, "Legendary": 40, "Mythic": 10}}))
    rows.append(("Suburban hatch 120 s", {"egg.Suburban.hatch": 120}))
    rows.append(("Suburban qty 1-2 (instead of 2-3)", {"egg.Suburban.qty": (1, 2)}))
    print("| variant | egg #1 bought (median) | eggs bought by 10 / 30 / 60 min | income 10 / 30 / 60 min | 1st Rare+ (median / p90) | 1st Legendary+ (median / p90, in 60 min) | 1st Garden egg (median) |")
    print("|---|---|---|---|---|---|---|")
    for label, ov in rows:
        ov2 = dict(T.get("_ov") or {}, **ov)
        res = run_many(T["NAME"], "opening", n, seed + 5, overrides=ov2)

        def med(k, q=.5):
            hits = [r["ms"][k][0] for r in res if k in r["ms"]]
            if not hits or len(hits) / n < q:
                return ">60"
            return fmt_min(pct(hits, q * n / len(hits)))

        def nb(m):
            return pct([sum(1 for b in r["buys"] if b[0] <= m) for r in res], .5)
        inc = " / ".join(fmt_k(pct([r["snap_play"][m][0] for r in res], .5)) for m in (10, 30, 60))
        print("| %s | %s | %d / %d / %d | %s | %s / %s | %s / %s | %s |" % (
            label, med("egg_Suburban"), nb(10), nb(30), nb(60), inc, med("first_Rare"), med("first_Rare", .9),
            med("first_Legendary"), med("first_Legendary", .9), med("egg_Garden")))
    print()


def block_luau(T):
    print("## Ready-to-paste Luau (proposal)")
    print("```luau")
    inc = T["INCOME_PER_MIN"]
    print("\tINCOME_PER_MIN = { " + ", ".join("%s = %d" % (r, inc[r]) for r in RARITIES) + " },")
    print("\tSHOP = {")
    for e in T["EGGS"]:
        s = "\t\t%s = { egg = \"%s\", base = %d, chance = %.2f, qty = { %d, %d }" % (
            e["key"], e["egg"], e["base"], e["chance"], e["qty"][0], e["qty"][1])
        if e.get("step") is not None:
            s += ", step = %s, stepsMax = %d" % (repr(e["step"]), e["stepsMax"])
        print(s + " },")
    print("\t},")
    print("\tLAND = {")
    for p, b in T["LAND"]:
        print("\t\t{ price = %d, bounds = { %d, %d, %d, %d } }," % ((p,) + tuple(b)))
    print("\t},")
    pc = T["THEME_PICK_COST"]
    print("\tTHEME_PICK_COST = { " + ", ".join("%s = %d" % (r, pc[r]) for r in RARITIES if r in pc) + " },")
    print("```")
    print()
    print("Egg weight tables (Eggs.luau `weights`, `hatchSeconds`, `firstHatchSeconds`):")
    print("```luau")
    for e in T["EGGS"]:
        print("-- %s (%s): hatchSeconds = %d, firstHatchSeconds = %d, total %d" % (
            e["egg"], e["key"], e["hatch"], e["first"], sum(w for _, w in e["pool"])))
        print("weights = {")
        for b, w in e["pool"]:
            print("\t{ id = \"%s\", weight = %d }, -- %s %.2f%%" % (b, w, T["CATALOG"][b]["rarity"],
                                                                   w * 100 / sum(x for _, x in e["pool"])))
        print("},")
    print("```")
    print()


# --------------------------------------------------------------------------------------------- as shipped
def self_check(T, pin=True):
    """Consistency of the parsed shipped tables (+ drift from SHIPPED_PIN). Returns a list of problems (empty = ok)."""
    bad = []
    L = LUAU
    if sorted(L["SHOP_LADDER"]) != sorted(L["SHOP_ROWS"]):
        bad.append("Tuning.SHOP_LADDER %s and Tuning.SHOP keys %s differ" % (L["SHOP_LADDER"], sorted(L["SHOP_ROWS"])))
    if len(L["SHOP_LADDER"]) != 8:
        bad.append("expected 8 shop rows, found %d" % len(L["SHOP_LADDER"]))
    bases = [L["SHOP_ROWS"][k]["base"] for k in L["SHOP_LADDER"] if k in L["SHOP_ROWS"]]
    if bases != sorted(bases):
        bad.append("SHOP_LADDER is not cheapest-first: %s" % bases)
    for e in T["EGGS"]:
        tot = sum(w for _, w in e["pool"])
        if tot not in (100, 1000):
            bad.append("%s weights sum %d (Eggs.luau convention: 100 classic, 1000 others)" % (e["egg"], tot))
        themes = {T["CATALOG"][b]["theme"] for b, _ in e["pool"] if b in T["CATALOG"]}
        if len(themes) != 1 or any(b not in T["CATALOG"] for b, _ in e["pool"]):
            bad.append("%s rolls outside one theme / unknown ids: %s" % (e["egg"], themes))
        lt = L["LUAU_EGG_THEME"].get(e["egg"])
        if lt and themes and lt not in themes:
            bad.append("%s theme %s but rolls %s" % (e["egg"], lt, themes))
        top = price(T, e, 10 ** 6)
        if top > T["WALLET_CAP"]:
            bad.append("%s top price %d > WALLET_CAP %d" % (e["key"], top, T["WALLET_CAP"]))
        if pin:
            p = SHIPPED_PIN.get(e["key"])
            if p is None:
                bad.append("DRIFT: row %s not in SHIPPED_PIN" % e["key"])
                continue
            by = {}
            for b, w in e["pool"]:
                r = T["CATALOG"][b]["rarity"]
                by.setdefault(r, set()).add(w)
            got_w = {r: (min(ws) if len(ws) == 1 else tuple(sorted(ws))) for r, ws in by.items()}
            got = (e["egg"], e["base"], float(e["step"] if e["step"] is not None else T["PRICE_STEP"]),
                   int(e["stepsMax"] if e["stepsMax"] is not None else T["PRICE_STEPS_MAX"]), round(e["chance"], 4),
                   tuple(e["qty"]), e["hatch"], e["first"], got_w)
            want = (p[0], p[1], float(p[2]), p[3], round(p[4], 4), tuple(p[5]), p[6], p[7], p[8])
            if got != want:
                bad.append("DRIFT %s: Luau %s vs SHIPPED_PIN %s" % (e["key"], got, want))
    if pin:
        if T["INCOME_PER_MIN"] != SHIPPED_PIN_OTHER["INCOME_PER_MIN"]:
            bad.append("DRIFT INCOME_PER_MIN %s" % T["INCOME_PER_MIN"])
        if [p for p, _ in T["LAND"]] != SHIPPED_PIN_OTHER["LAND_PRICES"]:
            bad.append("DRIFT LAND prices %s" % [p for p, _ in T["LAND"]])
        if T["THEME_PICK_COST"] != SHIPPED_PIN_OTHER["THEME_PICK_COST"]:
            bad.append("DRIFT THEME_PICK_COST %s" % T["THEME_PICK_COST"])
    return bad


def _ms_stats(res, k, qs=(.5, .9)):
    """(reach, [play minutes at q], [day at q]); None for a quantile beyond the reached share (not reached)."""
    hits = sorted(r["ms"][k][0] for r in res if k in r["ms"])
    days = sorted(r["ms"][k][1] for r in res if k in r["ms"])
    n = len(res)
    reach = len(hits) / n if n else 0
    out_p, out_d = [], []
    for q in qs:
        if hits and reach >= q:
            out_p.append(pct(hits, min(1, q / reach)))
            out_d.append(pct(days, min(1, q / reach)))
        else:
            out_p.append(None)
            out_d.append(None)
    return reach, out_p, out_d


def block_shipped(T, n, seed):
    """docs/ECONOMY_8EGGS.md "As shipped": the egg table and first shop egg / Legendary / Mythic per scenario."""
    print("## AS SHIPPED (simulation, tuning estimates; tools/eggs8_sim.py --only shipped, %d players per scenario)" % n)
    print()
    print("| # | theme (row / egg) | base price | repeat price | stock per 5-min window | hatch first / later | odds by rarity | top building to work toward |")
    print("|---|---|---|---|---|---|---|---|")
    for i, e in enumerate(T["EGGS"], 1):
        step = e["step"] if e["step"] is not None else T["PRICE_STEP"]
        smax = e["stepsMax"] if e["stepsMax"] is not None else T["PRICE_STEPS_MAX"]
        ro = rarity_odds(T, e)
        odds = ", ".join("%s %s%%" % (r, ("%.1f" % (ro[r] * 100)).rstrip("0").rstrip(".")) for r in RARITIES if r in ro)
        top = max(e["ids"], key=lambda b: (RANK[T["CATALOG"][b]["rarity"]], -e["ids"].index(b)))
        stock = ("always" if e["chance"] >= 1 else "%d%% of windows" % round(e["chance"] * 100)) + ", %s per player" % (
            "%d" % e["qty"][0] if e["qty"][0] == e["qty"][1] else "%d-%d" % e["qty"])
        print("| %d | %s (%s / %s) | %s | +%s%% of base per earlier purchase, %d steps max (top %s) | %s | %s / %s | %s | %s (%s) |" % (
            i, e["theme"], e["key"], e["egg"], "{:,}".format(e["base"]), ("%g" % (step * 100)), smax,
            "{:,}".format(price(T, e, 10 ** 6)), stock, fmt_secs(e["first"]), fmt_secs(e["hatch"]), odds, top,
            T["CATALOG"][top]["rarity"]))
    print()
    scen = [
        ("opening session (one 60-min first session)", run_many(T["NAME"], "opening", n, seed + 1)),
        ("short sessions (1 x 10 min/day, 180 days)", run_many(T["NAME"], "short", n, seed + 11)),
        ("regular sessions (2 x 20 min/day, 90 days)", run_many(T["NAME"], "regular", n, seed + 22)),
        ("duplicate-heavy run (regular; EVERY hatch = the egg's most common building, stamps on)",
         run_many(T["NAME"], "regular", max(200, n // 10), seed + 44, forced="dupes", max_days=90)),
    ]
    unl = scen[2][1]
    print("| scenario | 1st shop egg (median / p90) | 1st Legendary or better (median / p90) | 1st Mythic or better (median / p90) |")
    print("|---|---|---|---|")
    for label, res in scen:
        cells = []
        for k in ("egg_Suburban", "first_Legendary", "first_Mythic"):
            reach, ps, ds = _ms_stats(res, k)
            if reach == 0:
                cells.append("not reached")
                continue
            parts = []
            for p, d in zip(ps, ds):
                parts.append("not reached" if p is None else ("%s play" % fmt_min(p) + ("" if label.startswith("opening") else ", day %d" % d)))
            cells.append(" / ".join(parts) + ("" if reach >= 0.999 else " (reached by %.0f%%)" % (reach * 100)))
        print("| %s | %s |" % (label, " | ".join(cells)))
    # unlucky = the tail of the regular players
    cells = []
    for k in ("egg_Suburban", "first_Legendary", "first_Mythic"):
        reach, ps, ds = _ms_stats(unl, k, (.9, .99))
        cells.append(" / ".join("not reached" if p is None else "%s play, day %d" % (fmt_min(p), d) for p, d in zip(ps, ds)))
    print("| unlucky run (regular players, p90 / p99) | %s |" % " | ".join(cells))
    print()
    # how the first Legendary / Mythic arrive
    for label, res in scen[1:]:
        for k in ("first_Legendary", "first_Mythic"):
            hows = [r["ms"][k + ":x"]["how"] for r in res if k + ":x" in r["ms"]]
            if hows:
                print("  %s, %s: by luck %.0f%%, by stamp pick %.0f%%" % (label.split(" (")[0], k, 100 * hows.count("luck") / len(hows),
                                                                    100 * hows.count("pick") / len(hows)))
    print()
    # first land / next egg (QA_Eggs8.opening() compares these)
    reach, ps, _ = _ms_stats(scen[0][1], "egg_Suburban")
    nx = [r["buys"][1][0] for r in scen[0][1] if r["buys"] and len(r["buys"]) > 1]
    print("Opening reference (QA_Eggs8.opening): egg #1 median %s; next egg (purchase 2) median %s; first land: see the"
          " short / regular rows of the full report (land level 2 price %s)." % (
              fmt_min(ps[0]) if ps[0] is not None else "-", fmt_min(pct(nx, .5)) if nx else "-", "{:,}".format(T["LAND"][1][0])))
    for label, res in scen[1:3]:
        r2, p2, d2 = _ms_stats(res, "land_2")
        print("  first land (level 2) %s: median %s, p90 %s (reached by %.0f%%)" % (
            label.split(" (")[0], "-" if p2[0] is None else "%s play, day %d" % (fmt_min(p2[0]), d2[0]),
            "-" if p2[1] is None else "%s play, day %d" % (fmt_min(p2[1]), d2[1]), r2 * 100))
    print()


def fmt_secs(s):
    s = int(s)
    if s < 60:
        return "%d s" % s
    if s < 3600:
        return "%d min" % (s // 60) if s % 60 == 0 else "%d min %d s" % divmod(s, 60)
    return "%g h" % (s / 3600)


def main():
    global POOL
    ap = argparse.ArgumentParser()
    ap.add_argument("--players", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=20261112)
    ap.add_argument("--only", default="all")
    ap.add_argument("--tuning", default="shipped", choices=["shipped", "proposed", "contract"])
    ap.add_argument("--procs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--check", action="store_true", help="self-check the parsed shipped tables and exit")
    a = ap.parse_args()
    T = _tuning_cached(a.tuning, None)
    if a.tuning == "shipped" or a.check:
        TS = T if a.tuning == "shipped" else _tuning_cached("shipped", None)
        problems = self_check(TS)
        if problems:
            print("SELF-CHECK FAILED (the shipped Luau tables are inconsistent or drifted from SHIPPED_PIN):")
            for p in problems:
                print("  " + p)
            sys.exit(1)
        print("self-check ok: 8 shop rows parsed from Tuning.luau / Eggs.luau match SHIPPED_PIN (incomes, land, picks too)")
        if a.check:
            return
    if a.procs > 1:
        POOL = mp.Pool(a.procs)
    header(T)
    only = a.only
    if only == "shipped":
        block_shipped(T, a.players, a.seed)
    if only in ("all", "table"):
        print("## Egg table (%s)" % a.tuning)
        table_eggs(T)
    if only in ("all", "opening"):
        opening_analytic(T)
        block_opening(T, a.players, a.seed)
    if only in ("all", "closed"):
        block_closed(T, a.players, a.seed)
        stamp_path(T)
    if only in ("all", "sessions"):
        block_sessions(T, a.players, a.seed)
    if only in ("all", "unlucky"):
        block_unlucky(T, a.players, a.seed)
    if only in ("all", "exploit"):
        block_exploit(T, max(1000, a.players // 4), a.seed)
    if only in ("all", "sensitivity"):
        block_sensitivity(T, max(1000, a.players // 4), a.seed)
    if only in ("all", "luau"):
        block_luau(T)
    if POOL is not None:
        POOL.close()


if __name__ == "__main__":
    main()
