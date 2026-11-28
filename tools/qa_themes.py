"""Static QA checks for the themes pass (T8). Files only; runs before and after integration.

RETIRED (M14 Part 4, K1, 2026-11-20): keeps hard-coded copies of the older 10 / 12-building pools and was NOT updated for
the 14 / 16-building pools (docs/m14/D2_new_buildings_list.md). Historical only; the live models are tools/m13_fast_sim.py
and tools/m13_charter_sim.py, which read the catalogue from src/.

Usage:  python tools/qa_themes.py            (text report; exit 1 when any check FAILs)
        python tools/qa_themes.py --out FILE (also write the report to FILE)

Contract: docs/THEMES_PASS.md. Plan: docs/QA_THEMES.md (section "Static checks").
Statuses: PASS, FAIL (contract broken), FINDING (code assumption that breaks with land / themes: a to-do for its owner),
WARN (human look: heuristic hit), PENDING (the file or field the check needs does not exist yet).
Every finding is `file:line` plus a classification. Only reads files. Never edits anything.

  T1  catalog: the 16 themed ids in src/shared/Buildings.luau with the contract name / theme / family / rarity /
      signature; no other ww_/md_ ids; the 15 classic ids carry theme "classic"; catalog fields present
  T2  egg pools: Eggs `wildwest` / `modern` weights reference only their theme's 8 ids with the contract weights
      (Rare 35, Legendary 11, Mythic 3.5, Celestial 0.5 each); classic eggs (sprout/cozy/market + starters) only classic ids
  T3  no free decor: Decor catalogue has no `free = true`; Place(decor) checks ownership (decorOwned); Store(decor) returns
      it; wishes never ask for decor; every decorOwned write is in migrate / Place / Store / devGrant
  T4  no free egg path (qa_economy X1 reused) and no themed egg in Rules.newProfile
  T5  land / themed-egg / pick-cost tuning literals only in src/shared/Tuning.luau
  T6  8x8 assumptions left in src/server, src/client, src/shared (GRID_SIZE, Grid.inBounds, 0..7 loops, clamps, x >= 0,
      half-size 32, 64-stud floor): FINDING per file:line for T2 / T3 (src/tests and Fixtures listed as INFO)
  T7  player-facing strings (src/client, src/shared, Rules, studio/BuildStreet + BuildWorld world text): no whole-word
      "Charm" / "Joy" / "Mayor"; building names free of alcohol / weapon / gambling words
  T8  every Request action the client sends exists in Rules.ACTIONS; BuyLand is an action
  T9  signature names used in code (Buildings, Fx/Sfx "signature_<name>", SignatureData) exist in the contract and sit on
      the contract building
  T10 art manifests (art/export/<theme>_v1/manifest.json, studio/<Theme>Manifest.luau): every referenced mesh file exists;
      triangles per building within the rarity budget; <= 10 mesh parts per building
  T11 land geometry (Tuning.LAND vs the contract map): every level in every slot (incl. the rotated bottom row) clear of the
      street, sidewalks, crossings, shop, plazas, own porch / path / posts, a fully expanded neighbour (>= 4 studs) and
      street props (BuildStreet coordinates, propClear 6); Build view camera framing of each level in both phone frames
      with the CURRENT Placement camera offsets (static estimate, FINDING when a corner falls outside)
  T12 contract numbers present: Tuning.LAND / SHOP WildWest + Modern / INCOME_PER_MIN / THEME_PICK_COST
  T13 City Level wiring: Rules.cityScore no longer the Joy total; boards titled "City Level"; no "City Charm" title;
      inventory replaces the tray (Inventory.luau exists; Hud has no tray)
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qa_static import REPO, code_only, lex, line_of, luau_files, read, rel, rules_actions  # noqa: E402

results = []  # (id, status, title, details)
ORDER = ["FAIL", "FINDING", "PENDING", "WARN", "PASS"]


def report(cid, status, title, details=None):
    results.append((cid, status, title, details or []))


def path(*parts):
    return os.path.join(REPO, *parts)


def exists(r):
    return os.path.isfile(path(*r.split("/")))


def src_of(r):
    return read(path(*r.split("/")))


def worst(details, default="PASS"):
    """status from detail prefixes"""
    for s in ORDER[:-1]:
        if any(d.startswith(s) for d in details):
            return s
    return default


STRING_RE = re.compile(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`[^`]*`|\[(=*)\[.*?\]\1\]", re.S)


def code_no_strings(src):
    c = code_only(src)
    return STRING_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), c)


TOP_FN = re.compile(r"^(?:local\s+)?function\s+([\w.:]+)|^([\w.]+(?:\[[^\]]*\])?)\s*=\s*function\b", re.M)


def top_functions(src):
    return [(line_of(src, m.start()), m.group(1) or m.group(2)) for m in TOP_FN.finditer(src)]


def enclosing(fns, line):
    name = "(top level)"
    for ln, nm in fns:
        if ln <= line:
            name = nm
        else:
            break
    return name


def function_body(src, name):
    fns = list(TOP_FN.finditer(src))
    for i, m in enumerate(fns):
        if (m.group(1) or m.group(2)) == name:
            end = fns[i + 1].start() if i + 1 < len(fns) else len(src)
            return src[m.start():end], line_of(src, m.start())
    return None, None


def brace_block(src, pos):
    """(start, end) of the innermost {...} enclosing pos, or None."""
    depth, i = 0, pos
    while i >= 0:
        c = src[i]
        if c == "}":
            depth += 1
        elif c == "{":
            if depth == 0:
                break
            depth -= 1
        i -= 1
    if i < 0:
        return None
    start, depth, j = i, 0, i
    while j < len(src):
        c = src[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return start, j + 1
        j += 1
    return None


def strings_in(text):
    return [s[1:-1] for s in re.findall(r"\"[^\"\n]*\"", text)]


# --- contract (docs/THEMES_PASS.md section 2) -----------------------------------------------------------------------
CATALOG = [
    ("ww_adobe_casita", "Adobe Casita", "wildwest", "Home", "Rare", None),
    ("ww_general_store", "Dusty General Store", "wildwest", "Shop", "Rare", None),
    ("ww_pueblo_tower", "Pueblo Tower", "wildwest", "Home", "Legendary", None),
    ("ww_soda_parlor", "Sarsaparilla Parlor", "wildwest", "Shop", "Legendary", None),
    ("ww_goldwind_mill", "Goldwind Mill", "wildwest", "Green", "Mythic", "mill_unfold"),
    ("ww_sunset_depot", "Sunset Depot", "wildwest", "Shop", "Mythic", "depot_lanterns"),
    ("ww_starfall_lodge", "Starfall Mesa Lodge", "wildwest", "Home", "Celestial", "lodge_stack"),
    ("ww_sunstone_observatory", "Sunstone Observatory", "wildwest", "Green", "Celestial", "observatory_open"),
    ("md_maple_bungalow", "Maple Bungalow", "modern", "Home", "Rare", None),
    ("md_corner_cafe", "Glass Corner Cafe", "modern", "Shop", "Rare", None),
    ("md_balcony_row", "Balcony Row", "modern", "Home", "Legendary", None),
    ("md_pocket_park", "Rooftop Pocket Park", "modern", "Green", "Legendary", None),
    ("md_lantern_lofts", "Lantern Lofts", "modern", "Home", "Mythic", "lofts_lightup"),
    ("md_skylight_market", "Skylight Market", "modern", "Shop", "Mythic", "market_unfold"),
    ("md_aurora_tower", "Aurora Tower", "modern", "Home", "Celestial", "tower_rise"),
    ("md_garden_spire", "Sky Garden Spire", "modern", "Green", "Celestial", "spire_bloom"),
]
CLASSIC = ["cozy_cottage", "brick_rowhouse", "blue_townhouse", "treehouse_flat", "clocktower_manor",
           "oak_tree", "flower_garden", "lily_pond", "topiary_arch", "rainbow_fountain",
           "corner_bakery", "fruit_stand", "book_nook", "ice_cream_parlor", "grand_market_hall"]
BY_ID = {c[0]: c for c in CATALOG}
THEME_IDS = {t: [c[0] for c in CATALOG if c[2] == t] for t in ("wildwest", "modern")}
SIGNATURES = {c[5]: c[0] for c in CATALOG if c[5]}
# Suburban pass contract (docs/SUBURBAN_PASS.md section 2): the Mythic showpiece's named signature
SIGNATURES["estate_lights"] = "sb_lantern_estate"
RARITY_WEIGHT = {"Rare": 35, "Legendary": 11, "Mythic": 3.5, "Celestial": 0.5}
TRI_BUDGET = {"Rare": 1600, "Legendary": 2400, "Mythic": 3200, "Celestial": 4200}
HEIGHT_MAX = {"Rare": 11, "Legendary": 15, "Mythic": 19, "Celestial": 27}
MAX_PARTS = 10
CONTRACT_LAND = [(0, (0, 7, 0, 7)), (400, (0, 7, -2, 7)), (1500, (0, 7, -4, 7)), (5000, (-1, 8, -4, 7)), (15000, (-1, 8, -7, 7))]
CLASSIC_EGGS = ["sprout", "cozy", "market", "starter_cozy", "starter_sprout", "starter_market"]
CATALOG_FIELDS = ["theme", "family", "rarity", "likes", "wildcard", "footprint", "maxHeight", "signature", "art"]


# T1 catalog ----------------------------------------------------------------------------------------------------------
def check_catalog():
    r = "src/shared/Buildings.luau"
    raw = src_of(r)
    src = code_only(raw)
    details = []
    themed_present = 0
    for bid, name, theme, fam, rar, sig in CATALOG:
        m = re.search(r"\"" + bid + r"\"", src)
        if not m:
            details.append(f"PENDING {bid} not in {r} yet (T4)")
            continue
        themed_present += 1
        blk = brace_block(src, m.start())
        text = src[blk[0]:blk[1]] if blk else src[m.start():m.start() + 300]
        strs = strings_in(text)
        ln = line_of(src, m.start())
        miss = [f"{k}={v!r}" for k, v in (("name", name), ("theme", theme), ("family", fam), ("rarity", rar)) if v not in strs]
        if sig and sig not in strs:
            miss.append(f"signature={sig!r}")
        other_sigs = [s for s in strs if s in SIGNATURES and s != sig]
        if other_sigs:
            miss.append(f"carries another building's signature {other_sigs}")
        if miss:
            details.append(f"FAIL {r}:{ln} {bid}: missing / wrong {', '.join(miss)} (row: {' | '.join(strs)[:120]})")
        else:
            details.append(f"OK   {r}:{ln} {bid} = {name} / {theme} / {fam} / {rar}" + (f" / {sig}" if sig else ""))
    for m in re.finditer(r"\"((?:ww|md)_\w+)\"", src):
        if m.group(1) not in BY_ID:
            details.append(f"FAIL {r}:{line_of(src, m.start())} id {m.group(1)} is not in the contract table (IDs are final)")
    if themed_present:
        # classic ids carry theme "classic" (per row, or a default applied in code)
        default_classic = re.search(r"theme\s*=\s*[^\n]*\bor\s*\"classic\"|\"classic\"\s*(?:,|\})", src) is not None
        bad = []
        for cid in CLASSIC:
            m = re.search(r"\"" + cid + r"\"", src)
            if not m:
                details.append(f"FAIL {r} classic id {cid} missing")
                continue
            blk = brace_block(src, m.start())
            text = src[blk[0]:blk[1]] if blk else ""
            if "classic" not in strings_in(text):
                bad.append(cid)
        if bad and not default_classic:
            details.append(f"FAIL {r}: classic buildings without theme \"classic\": {', '.join(bad)}")
        elif bad:
            m2 = re.search(r"\"classic\"\s*(?:,|\})", src)
            details.append(f"OK   {r}:{line_of(src, m2.start()) if m2 else '?'} classic rows get theme \"classic\" in code (not in each row); "
                           "QA_Themes.pools() checks Buildings.byId[id].theme at run time")
        for f in CATALOG_FIELDS:
            if not re.search(r"\b" + f + r"\b", src):
                details.append(f"PENDING {r} has no catalog field `{f}` yet (contract section 2)")
    # building names: no alcohol / weapon / gambling / brand words (all buildings)
    for kind, text, ln, _s in lex(raw):
        if kind == "string" and BAD_NAME.search(text) and len(text) < 60:
            details.append(f"FAIL {r}:{ln} building text with an excluded word: {text}")
    status = worst(details)
    report("T1", status, "catalog: 16 themed ids with contract name / theme / family / rarity / signature; classic = theme \"classic\"", details)


BAD_NAME = re.compile(r"\b(saloon|bar|beer|wine|whisk(e)?y|liquor|brew\w*|pub|tavern|cocktail|booze|rum|vodka|gin|ale|"
                      r"gun\w*|rifle|pistol|revolver|bullet|ammo|sword|cannon|dynamite|bomb|weapon|holster|"
                      r"casino|poker|gambl\w*|slot machine|roulette|blackjack|jail|prison)\b", re.I)


# T2 egg pools --------------------------------------------------------------------------------------------------------
def egg_block(src, key):
    """text of the egg table `key = { ... }` or `{ id = "key", ... }` (a table with weights), or (None, None)"""
    for pat in (r"(?<![\w.])\[?\"?" + key + r"\"?\]?\s*=\s*\{", r"\bid\s*=\s*\"" + key + r"\""):
        for m in re.finditer(pat, src):
            pos = m.end() if m.group(0).endswith("{") else m.start()
            blk = brace_block(src, pos)
            if blk and "weights" in src[blk[0]:blk[1]]:
                return src[blk[0]:blk[1]], line_of(src, m.start())
    return None, None


def check_pools():
    r = "src/shared/Eggs.luau"
    src = code_only(src_of(r))
    details = []
    theme_of = {c[0]: c[2] for c in CATALOG}
    for t in ("wildwest", "modern"):
        blk, ln = egg_block(src, t)
        if blk is None:
            details.append(f"PENDING egg type `{t}` not in {r} yet (T4)")
            continue
        pairs = re.findall(r"id\s*=\s*\"(\w+)\"\s*,\s*weight\s*=\s*([\d.]+)", blk)
        ids = re.findall(r"\"(\w+)\"", blk)
        if not pairs:
            bids = [i for i in ids if i in theme_of or i in CLASSIC]
            details.append(f"WARN {r}:{ln} `{t}` weights not written as literal {{id, weight}} pairs (built in code?): ids seen {bids}; "
                           "QA_Themes.pools() checks the real roll")
            for i in bids:
                if theme_of.get(i) != t:
                    details.append(f"FAIL {r}:{ln} `{t}` references {i} (theme {theme_of.get(i, 'classic')})")
            continue
        got = {}
        for bid, w in pairs:
            got[bid] = got.get(bid, 0) + float(w)
        total = sum(got.values()) or 1
        for bid, w in got.items():
            pct = w * 100 / total
            if theme_of.get(bid) != t:
                details.append(f"FAIL {r}:{ln} `{t}` weight entry {bid} is not a {t} building (theme {theme_of.get(bid, 'classic / unknown')})")
            elif abs(pct - RARITY_WEIGHT[BY_ID[bid][4]]) > 1e-6:
                details.append(f"WARN {r}:{ln} `{t}` {bid} = {pct:g}% != contract {RARITY_WEIGHT[BY_ID[bid][4]]}% ({BY_ID[bid][4]}; W4 may retune: check THEMES_SIM)")
        missing = [i for i in THEME_IDS[t] if i not in got]
        if missing:
            details.append(f"FAIL {r}:{ln} `{t}` cannot hatch {', '.join(missing)}")
        ok_all = not missing and all(theme_of.get(b) == t and abs(w * 100 / total - RARITY_WEIGHT[BY_ID[b][4]]) < 1e-6 for b, w in got.items())
        details.append(f"{'OK  ' if ok_all else 'WARN'} {r}:{ln} `{t}`: {len(got)} ids, weights total {total:g} -> per building "
                       + ", ".join(f"{b} {w * 100 / total:g}%" for b, w in got.items()))
        hs = re.search(r"hatchSeconds\s*=\s*([\w.]+)", blk)
        details.append(f"info {r}:{ln} `{t}` hatchSeconds = {hs.group(1) if hs else '?'} (contract 2700; first themed egg 300)")
    for e in CLASSIC_EGGS:
        blk, ln = egg_block(src, e)
        if blk is None:
            details.append(f"WARN classic egg `{e}` not found in {r}")
            continue
        for bid, _w in re.findall(r"id\s*=\s*\"(\w+)\"\s*,\s*weight\s*=\s*([\d.]+)", blk):
            if bid not in CLASSIC:
                details.append(f"FAIL {r}:{ln} classic egg `{e}` references {bid} (not a classic building)")
    report("T2", worst(details), "egg pools: themed eggs hatch only their theme (contract weights); classic eggs only classic ids", details)


# T3 no free decor ---------------------------------------------------------------------------------------------------
def check_decor():
    details = []
    d = "src/shared/Decor.luau"
    dsrc = code_only(src_of(d))
    for m in re.finditer(r"free\s*=\s*true", dsrc):
        details.append(f"FAIL {d}:{line_of(dsrc, m.start())} decor still `free = true` (the free catalogue is gone)")
    rules_r = "src/server/Rules.luau"
    rules = code_only(src_of(rules_r))
    place, pln = function_body(rules, "handlers.Place")
    if place is None:
        details.append("WARN handlers.Place not found in Rules.luau")
    else:
        dec = re.search(r"kind\s*==\s*\"decor\"(.*?)(?:else\s*\n\s*return fail|elseif|\n\tend\n)", place, re.S)
        branch = dec.group(1) if dec else place
        if not re.search(r"decorOwned", branch):
            details.append(f"PENDING {rules_r}:{pln} Place(decor) does not check `decorOwned` yet: any decor id can be placed for free (T3)")
        else:
            details.append(f"OK   {rules_r}:{pln} Place(decor) reads decorOwned")
    store, sln = function_body(rules, "handlers.Store")
    if store is not None:
        # decorOwned counts copies owned INCLUDING placed ones (Rules header): storing must not decrement it
        if re.search(r"decorOwned\s*\[[^\]]*\]\s*=\s*[^\n]*-\s*1", store):
            details.append(f"FAIL {rules_r}:{sln} Store(decor) decrements decorOwned (a stored decor must stay owned)")
        else:
            details.append(f"OK   {rules_r}:{sln} Store(decor) leaves decorOwned alone (owned copies incl. placed: the stored one is free to place again)")
    mig, mln = function_body(rules, "Rules.migrate")
    if mig is not None and not re.search(r"decorOwned", mig):
        details.append(f"PENDING {rules_r}:{mln} Rules.migrate does not count placed decor into `decorOwned` yet (T3)")
    # every decorOwned write
    allowed_fns = ("migrat", "handlers.place", "handlers.store", "devgrant", "handlers.move")
    for p in luau_files("src/server", "src/shared"):
        rp = rel(p)
        s = code_only(read(p))
        fns = top_functions(s)
        for m in re.finditer(r"decorOwned\s*(?:\[[^\]]*\])?\s*=(?!=)", s):
            fn = enclosing(fns, line_of(s, m.start()))
            if rp == "src/server/Fixtures.luau":
                continue
            ok = any(a in fn.lower() for a in allowed_fns) or rp.startswith("src/shared/Decor")
            if fn == "Rules.newProfile":
                line = s[m.start():s.find("\n", m.start())]
                ok = re.search(r"=\s*\{\s*\}", line) is not None
            details.append(f"{'OK  ' if ok else 'FAIL'} {rp}:{line_of(s, m.start())} decorOwned write in {fn}"
                           + ("" if ok else " (a decor grant outside migrate / Place / Store / devGrant)"))
    # wishes never ask for decor
    w = "src/shared/Wishes.luau"
    ws = code_only(src_of(w))
    callers = [f"{rel(p)}:{line_of(code_only(read(p)), mm.start())}" for p in luau_files("src/server", "src/shared", "src/client")
               for mm in re.finditer(r"(?<!function Wishes\.)\b(tutorialWish\s*\(|Wishes\s*\.\s*TUTORIAL\b)", code_only(read(p)))]
    for m in re.finditer(r"(?<![A-Z_])KINDS\b[^\n]*\"decor\"|kind\s*=\s*\"decor\"", ws):
        ln = line_of(ws, m.start())
        above = "\n".join(ws.split("\n")[max(0, ln - 6):ln])
        if re.search(r"TUTORIAL|tutorialWish", above):
            details.append(f"{'PENDING' if callers else 'INFO'} {w}:{ln} old tutorial decor wish definition"
                           + (f" still referenced at {', '.join(callers[:3])}" if callers else " (no caller: never generated)"))
        else:
            details.append(f"PENDING {w}:{ln} a wish of kind \"decor\" can still be generated (contract 7: never ask for decor; T3)")
    for m in re.finditer(r"\bdecor\s*=\s*\d+", code_only(src_of("src/shared/Tuning.luau"))):
        details.append(f"WARN src/shared/Tuning.luau WISH_COIN_REWARD still has a decor reward (dead once decor wishes are gone)")
    report("T3", worst(details), "no free decor: catalogue not free; placing needs an owned copy; storing returns it; no decor wishes", details)


# T4 no free egg path ----------------------------------------------------------------------------------------------------
def check_eggs():
    details = []
    try:
        import qa_economy
        qa_economy.results.clear()
        qa_economy.check_egg_sites()
        cid, st, title, det = qa_economy.results[-1]
        details += [f"econ-X1 {d}" if not re.match(r"(OK|INFO|FAIL|PENDING|WARN)", d) else d for d in det]
        if st == "FAIL":
            details.insert(0, "FAIL qa_economy X1 reports a free egg path (see the FAIL lines)")
    except Exception as e:  # noqa: BLE001
        details.append(f"WARN qa_economy X1 could not be reused: {e!r}")
    rules = code_only(src_of("src/server/Rules.luau"))
    body, ln = function_body(rules, "Rules.newProfile")
    if body:
        for t in ("wildwest", "modern"):
            if re.search(r"eggType\s*=\s*\"" + t + r"\"", body):
                details.append(f"FAIL src/server/Rules.luau:{ln} newProfile gives a {t} egg")
    st = "FAIL" if any(d.startswith("FAIL") for d in details) else ("WARN" if any(d.startswith("WARN") for d in details) else "PASS")
    report("T4", st, "no free egg path (economy X1 reused: only newProfile starters and BuyEgg create eggs); no themed starter", details)


# T5 tuning literals --------------------------------------------------------------------------------------------------
# (numbers, nearby words): a literal only counts when one of its words is within two lines
T5_RULES = [
    ({"400", "1500", "5000", "15000"}, re.compile(r"\b(land\w*|expan\w*|price\w*|cost\w*)\b", re.I), "land price"),
    ({"600"}, re.compile(r"\b(egg\w*|price\w*|base|shop\w*|wildwest|modern|theme\w*)\b", re.I), "themed egg base price"),
    ({"2700"}, re.compile(r"\b(hatch\w*|egg\w*|seconds|secs)\b", re.I), "themed hatch time"),
    ({"12", "30", "80", "200"}, re.compile(r"\b(pick\w*|stamps?|blueprint\w*|THEME_PICK\w*)\b", re.I), "themed pick cost"),
    ({"55", "180"}, re.compile(r"\b(income\w*|per_?min\w*|rate)\b", re.I), "income per minute"),
]
NOT_TUNING = re.compile(r"task\.(delay|wait)\s*\(|TweenInfo|UDim2?|Vector[23]|Color3|fromRGB|NumberRange|NumberSequence|"
                        r"\b(width|height|size|Size|Transparency|Thickness|TextSize|ZIndex|Position|DisplayOrder|Offset)\b")
T5_STRICT = {"src/shared/Land.luau", "src/shared/CityLevel.luau", "src/shared/Shop.luau", "src/shared/Blueprint.luau",
             "src/server/Rules.luau", "src/client/Inventory.luau", "src/client/LandView.luau"}
# Eggs.luau holds the egg tables by contract ("numbers live in Tuning/Eggs tables")
T5_SKIP = {"src/shared/Tuning.luau", "src/shared/Eggs.luau", "src/server/Fixtures.luau", "src/client/HatchMotionData.luau",
           "src/client/SignatureData.luau"}


def check_tuning():
    details = []
    for p in luau_files("src/server", "src/shared", "src/client"):
        r = rel(p)
        if r in T5_SKIP:
            continue
        lines = code_no_strings(read(p)).split("\n")
        for i, line in enumerate(lines):
            nums = [m.group(1) for m in re.finditer(r"(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])", line)]
            ctx = "\n".join(lines[max(0, i - 2):i + 3])
            hits = []
            for numset, words, label in T5_RULES:
                found = [n for n in nums if n in numset]
                if found and words.search(ctx):
                    hits.append(f"{label} {'/'.join(found)}")
            bounds = re.search(r"\{\s*-?\d+\s*,\s*-?\d+\s*,\s*-\d+\s*,\s*-?\d+\s*\}", line)
            if bounds and re.search(r"\b(bounds|LAND|land)\b", ctx):
                hits.append("land bounds " + bounds.group(0))
            if not hits or (NOT_TUNING.search(line) and not bounds):
                continue
            st = "FAIL" if r in T5_STRICT else "WARN"
            details.append(f"{st:4} {r}:{i + 1} {'; '.join(hits)}: {line.strip()[:110]}")
    t = code_only(src_of("src/shared/Tuning.luau"))
    for key in ("LAND", "THEME_PICK_COST", "WildWest", "Modern"):
        if not re.search(r"\b" + key + r"\b", t):
            details.append(f"PENDING Tuning.luau has no {key} yet (Fable)")
    r = "src/shared/Land.luau"
    if exists(r):
        if not re.search(r"\bLAND\b", code_only(src_of(r))):
            details.append(f"FAIL {r} never reads Tuning.LAND (land prices and bounds must come from it)")
        else:
            details.append(f"OK   {r} reads Tuning.LAND")
    report("T5", worst(details), "land / themed egg / pick-cost / income numbers only in src/shared/Tuning.luau (egg weights in Eggs.luau)", details)


# T6 8x8 assumptions --------------------------------------------------------------------------------------------------
T6_PATS = [
    ("Config.GRID_SIZE", re.compile(r"\bGRID_SIZE\b")),
    ("Grid.SIZE / SIZE from Grid", re.compile(r"\bGrid\s*\.\s*SIZE\b")),
    ("Grid.inBounds (fixed 0..SIZE-1)", re.compile(r"\bGrid\s*\.\s*inBounds\b")),
    ("loop 0..7", re.compile(r"\bfor\s+\w+\s*=\s*0\s*,\s*7\b")),
    ("loop 0..GRID_SIZE-1", re.compile(r"\bfor\s+\w+\s*=\s*0\s*,\s*[\w.]*(GRID_SIZE|SIZE)\s*-\s*1\b")),
    ("clamp to 0..7 / 0..SIZE-1", re.compile(r"math\.clamp\s*\([^)]*,\s*0\s*,\s*([\w.]*(GRID_SIZE|SIZE)\s*-\s*1|7)\s*\)")),
    ("lower bound x/z >= 0", re.compile(r"\b[xz]\w*\s*>=\s*0\b|\b[xz]\w*\s*<\s*0\b")),
    ("upper bound < 8 / <= 7 / < SIZE", re.compile(r"\b[xz]\w*\s*(<\s*8|<=\s*7|>\s*7|>=\s*8|<\s*[\w.]*(GRID_SIZE|SIZE)\b)")),
    ("plot half-size 32 / 64-stud floor", re.compile(r"(?<![\w.])(32|64)(?![\w.])")),
    ("cell count 64 / GRID_SIZE^2", re.compile(r"GRID_SIZE\s*\*\s*[\w.]*GRID_SIZE")),
]
T6_DIRS = ["src/server", "src/client", "src/shared", "src/tests", "studio"]
T6_SKIP = {"src/client/HatchMotionData.luau", "studio/ArtManifest.luau", "studio/EggManifest.luau", "studio/QA_Themes.luau",
           "studio/QA_Neighborhood.luau", "studio/QA_Economy.luau", "studio/QA_Overlap.luau"}
# 32 / 64 only count near plot words (UI sizes are everywhere)
PLOT_WORDS = re.compile(r"\b(HALF|half|floor|Floor|plot|Plot|cell|Cell|grid|Grid|tiles?|Tiles?|CELL|SIZE)\b")


def check_grid():
    details = []
    per_file = {}
    for p in luau_files(*T6_DIRS):
        r = rel(p)
        if r in T6_SKIP or os.path.basename(r).endswith("Manifest.luau"):
            continue
        lines = code_no_strings(read(p)).split("\n")
        for i, line in enumerate(lines):
            for label, pat in T6_PATS:
                m = pat.search(line)
                if not m:
                    continue
                if label.startswith("plot half-size") and (not PLOT_WORDS.search(line) or NOT_TUNING.search(line) and "CFrame" not in line):
                    continue
                if label.startswith("lower bound") and not re.search(r"\b(cell|x|z|cx|cz|fx|fz|nx|nz)\b", line):
                    continue
                prev_line = lines[i - 1] if i > 0 else ""
                if r.startswith("src/tests/") or r == "src/server/Fixtures.luau" or r.startswith("studio/"):
                    sev = "INFO"
                elif re.search(r"==\s*nil\s+then\s*$", prev_line) or re.search(r"\bor\s+[\w.]*GRID_SIZE", line):
                    sev = "INFO"  # fallback when the land bounds are missing
                elif r == "src/shared/Config.luau" and label == "Config.GRID_SIZE":
                    sev = "INFO"
                elif r in ("src/shared/Land.luau", "src/shared/Grid.luau"):
                    sev = "INFO"  # the land module / the start-area origin anchor: callers are what matter
                else:
                    sev = "FINDING"
                per_file.setdefault(r, []).append(f"{sev:7} {r}:{i + 1} [{label}] {line.strip()[:110]}")
                break
    land = exists("src/shared/Land.luau")
    for r in sorted(per_file):
        details += per_file[r]
    if not land:
        details.insert(0, "PENDING src/shared/Land.luau not written yet (T2): every FINDING below is a site that must read the "
                          "profile's land level (contract 5: \"never a constant 8\")")
    n = sum(1 for d in details if d.startswith("FINDING"))
    details.insert(0, f"info {n} FINDING site(s) in src/server, src/client, src/shared (owners: Rules/Profiles/Wishes T3, "
                      "Grid/Placement/PlotService/World T2; src/tests + studio listed as INFO)")
    st = "FINDING" if n else ("PENDING" if not land else "PASS")
    report("T6", st, "8x8 assumptions left (bounds must come from the land level, not GRID_SIZE / 0..7)", details)


# T7 player-facing strings ----------------------------------------------------------------------------------------------
NAME_CALLS = re.compile(r"(WaitForChild|FindFirstChild|FindFirstAncestor|FindFirstChildOfClass|FindFirstChildWhichIsA|GetService|"
                        r"GetAttribute|SetAttribute|require|GetChildren|warn|print|error)\s*\(\s*$|"
                        r"\b\w*[Aa]ttr\w*\s*\(\s*[\w.:]+\s*,\s*$")
T7_WORDS = re.compile(r"\b(Charm|Joy|Mayor)\b", re.I)
T7_INTERNAL = {"joy", "wish_joy", "charm"}


def check_text():
    details = []
    files = luau_files("src/client", "src/shared") + [path("src", "server", "Rules.luau"), path("src", "server", "Leaderboard.luau"),
                                                     path("studio", "BuildStreet.luau"), path("studio", "BuildWorld.luau")]
    for p in files:
        if not os.path.isfile(p):
            continue
        r = rel(p)
        raw = read(p)
        lines = raw.split("\n")
        for kind, text, ln, start in lex(raw):
            if kind != "string":
                continue
            body = text.strip("\"'`")
            m = T7_WORDS.search(body)
            if not m:
                continue
            before = raw[max(0, start - 60):start].rstrip()
            after = raw[start + len(text):start + len(text) + 3].lstrip()
            if body in T7_INTERNAL or NAME_CALLS.search(before) or (before.endswith("[") and after.startswith("]")):
                continue
            if "player-text: ok" in lines[ln - 1]:
                continue
            word = m.group(1)
            # key = "Charm" style data keys are internal unless they are titles shown to players
            keyish = re.fullmatch(r"\w+", body) is not None and re.search(r"\b(key|Key|name|Name|kind)\s*=\s*$", before)
            sev = "WARN" if keyish else "FAIL"
            details.append(f"{sev:4} {r}:{ln} whole-word \"{word}\" in a string ({'internal key? check' if keyish else 'player-facing'}): {body[:90]}")
    report("T7", worst(details), "no player-facing \"Charm\" / \"Joy\" / \"Mayor\" (src/client, src/shared, Rules, Leaderboard, world text)", details)


# T8 Request actions -----------------------------------------------------------------------------------------------------
REQ_PATS = [
    re.compile(r"\b(?:State\s*\.\s*)?request\s*\(\s*\"(\w+)\""),
    re.compile(r":\s*InvokeServer\s*\(\s*\"(\w+)\""),
    re.compile(r"\bInvokeServer\s*\(\s*\w+\s*,\s*\"(\w+)\""),
]


def check_actions():
    actions = rules_actions()
    details, used = [], {}
    for p in luau_files("src/client"):
        src = code_only(read(p))
        for pat in REQ_PATS:
            for m in pat.finditer(src):
                name = m.group(1)
                used.setdefault(name, []).append(f"{rel(p)}:{line_of(src, m.start())}")
                if name not in actions:
                    details.append(f"FAIL {rel(p)}:{line_of(src, m.start())} Request action \"{name}\" is not in Rules.ACTIONS")
    details.insert(0, "info client sends: " + (", ".join(sorted(used)) or "(none found)"))
    details.insert(1, "info Rules.ACTIONS: " + ", ".join(sorted(actions)))
    if "BuyLand" not in actions:
        details.append("PENDING BuyLand is not in Rules.ACTIONS yet (T3)")
    if "BuyLand" not in used:
        details.append("PENDING the client never sends BuyLand yet (T2 LandView / T1)")
    else:
        for site in used["BuyLand"]:
            f, ln = site.rsplit(":", 1)
            s = code_only(src_of(f)).split("\n")
            ctx = "\n".join(s[max(0, int(ln) - 12):int(ln) + 3])
            for key in ("level", "price", "nonce"):
                if not re.search(r"\b" + key + r"\b", ctx):
                    details.append(f"WARN {site} BuyLand payload: no `{key}` near the call")
    report("T8", worst(details), "client Request actions exist in Rules.ACTIONS; BuyLand {level, price, nonce} present", details)


# T9 signature names ---------------------------------------------------------------------------------------------------
def check_signatures():
    details = []
    seen = {}
    for p in luau_files("src"):
        r = rel(p)
        src = code_only(read(p))
        for m in re.finditer(r"signature\s*=\s*\"(\w+)\"", src):
            seen.setdefault(m.group(1), []).append(f"{r}:{line_of(src, m.start())}")
        for m in re.finditer(r"\"signature_(\w+)\"", src):
            seen.setdefault(m.group(1), []).append(f"{r}:{line_of(src, m.start())} (Fx/Sfx name)")
        if r.endswith("SignatureData.luau"):
            for m in re.finditer(r"\[?\"?(\w+)\"?\]?\s*=\s*\{", src):
                if m.group(1) in SIGNATURES or "_" in m.group(1) and re.match(r"[a-z]+_[a-z]+$", m.group(1)):
                    seen.setdefault(m.group(1), []).append(f"{r}:{line_of(src, m.start())} (motion data)")
    # shared tier effects (lead ruling, also in qa_static.py's Fx/Sfx name list): not per-building signatures
    shared_tier = {"mythic", "celestial", "glint", "thump"}
    for name, where in sorted(seen.items()):
        if name in shared_tier and all("(Fx/Sfx name)" in w for w in where):
            details.append(f"OK   shared tier effect \"signature_{name}\" ({len(where)} use(s); in qa_static.py's name list)")
        elif name not in SIGNATURES and all("(Fx/Sfx name)" in w for w in where):
            details.append(f"WARN {where[0]} Fx/Sfx \"signature_{name}\" is not a contract signature name (a shared tier effect? "
                           f"the lead adds it to the Fx/Sfx name list) ({len(where)} use(s))")
        elif name not in SIGNATURES:
            details.append(f"FAIL {where[0]} signature \"{name}\" is not in the contract ({len(where)} use(s))")
        else:
            details.append(f"OK   signature \"{name}\" ({SIGNATURES[name]}) used at {', '.join(where[:3])}")
    for name, bid in SIGNATURES.items():
        if name not in seen:
            details.append(f"PENDING contract signature \"{name}\" ({bid}) not used anywhere yet (T4 catalog / T7)")
    if exists("src/client/Signature.luau"):
        s = code_only(src_of("src/client/Signature.luau"))
        for key in ("reducedMotion", "Fx"):
            if key not in s:
                details.append(f"WARN src/client/Signature.luau does not mention {key} (contract 8)")
    else:
        details.append("PENDING src/client/Signature.luau not written yet (T7)")
    report("T9", worst(details), "signature names in code exist in the contract and sit on the contract building", details)


# T10 manifests ------------------------------------------------------------------------------------------------------
def walk_buildings(obj, out):
    """collect {building id: subtree} for contract ids at any depth"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in BY_ID:
                out.setdefault(k, v)
            else:
                walk_buildings(v, out)
        if obj.get("id") in BY_ID:
            out.setdefault(obj["id"], obj)
    elif isinstance(obj, list):
        for v in obj:
            walk_buildings(v, out)


def walk_objects(sub, objs, prefix=""):
    if isinstance(sub, dict):
        if isinstance(sub.get("objects"), (dict, list)):
            walk_objects(sub["objects"], objs)
            return
        if "mesh" in sub:
            objs.append(sub)
            return
        for k, v in sub.items():
            walk_objects(v, objs, k)
    elif isinstance(sub, list):
        for v in sub:
            walk_objects(v, objs)


def check_manifests():
    details = []
    for theme, cap in (("wildwest", "WildWest"), ("modern", "Modern")):
        base = f"art/export/{theme}_v1"
        mf = f"{base}/manifest.json"
        if not exists(mf):
            details.append(f"PENDING {mf} not written yet (T5/T6)")
        else:
            try:
                data = json.loads(src_of(mf))
            except Exception as e:  # noqa: BLE001
                details.append(f"FAIL {mf} is not valid JSON: {e}")
                data = None
            if data is not None:
                found = {}
                walk_buildings(data, found)
                for bid in THEME_IDS[theme]:
                    if bid not in found:
                        details.append(f"PENDING {mf}: no entry for {bid} yet")
                        continue
                    objs = []
                    walk_objects(found[bid], objs)
                    tris = sum(o.get("tris", 0) for o in objs if isinstance(o.get("tris", 0), (int, float)))
                    meshes = [o.get("mesh") for o in objs if isinstance(o.get("mesh"), str)]
                    rar = BY_ID[bid][4]
                    missing = [m for m in meshes if not (exists(f"{base}/rbxmesh/{os.path.basename(m)}") or exists(f"{base}/{m}") or exists(m))]
                    st = "OK  "
                    notes = []
                    if tris > TRI_BUDGET[rar]:
                        st = "FAIL"
                        notes.append(f"over the {rar} budget {TRI_BUDGET[rar]}")
                    if len(meshes) > MAX_PARTS:
                        st = "FAIL"
                        notes.append(f"{len(meshes)} mesh parts > {MAX_PARTS}")
                    if missing:
                        st = "FAIL"
                        notes.append(f"missing files {missing[:4]}")
                    if not meshes:
                        st = "WARN"
                        notes.append("no mesh entries found (schema?)")
                    hmax = None
                    for o in objs:
                        bb = o.get("bbox")
                        top = None
                        if isinstance(bb, dict) and isinstance(bb.get("max"), list) and len(bb["max"]) == 3:
                            top = bb["max"][1]
                        elif isinstance(bb, list) and len(bb) == 2 and isinstance(bb[1], list) and len(bb[1]) == 3:
                            top = bb[1][1]  # [[min], [max]], Y up (Roblox axes)
                        if isinstance(top, (int, float)):
                            hmax = max(hmax or 0, top)
                        sz = o.get("size")
                        if isinstance(sz, list) and len(sz) == 3 and max(sz[0], sz[2]) > 7.4 + 0.01:
                            st = "WARN" if st == "OK  " else st
                            notes.append(f"{o.get('mesh')} footprint {sz[0]:g} x {sz[2]:g} > 7.4 studs (envelope)")
                    if hmax is not None and hmax > HEIGHT_MAX[rar] + 0.01:
                        st = "WARN" if st == "OK  " else st
                        notes.append(f"bbox top {hmax:g} > {rar} height {HEIGHT_MAX[rar]} (axis guessed)")
                    details.append(f"{st} {mf} {bid} ({rar}): {tris} tris, {len(meshes)} mesh objects" + (" :: " + "; ".join(notes) if notes else ""))
        lm = f"studio/{cap}Manifest.luau"
        if not exists(lm):
            details.append(f"PENDING {lm} not written yet (T5/T6)")
        else:
            s = src_of(lm)
            refs = re.findall(r"rbxasset://HAC/(" + theme + r"_v1/[\w./-]+)", s)
            bad = [x for x in refs if not (exists(f"art/export/{theme}_v1/rbxmesh/{os.path.basename(x)}") or exists(f"art/export/{x}"))]
            details.append(f"{'FAIL' if bad else 'OK  '} {lm}: {len(refs)} rbxasset references"
                           + (f", {len(bad)} without a file under art/export/{theme}_v1: {bad[:5]}" if bad else ", all files exist"))
            other = re.findall(r"rbxasset://HAC/(?!" + theme + r"_v1/)[\w./-]+", s)
            if other:
                details.append(f"WARN {lm} references assets outside {theme}_v1: {other[:3]}")
    report("T10", worst(details), "art manifests reference existing files; triangles and mesh parts within budget", details)


# T11 land geometry ---------------------------------------------------------------------------------------------------
CELL, HALF, PORCH, PATH = 8, 32, 14, 4
PLOTS = {1: (-84, -73, 1), 2: (0, -73, 1), 3: (84, -73, 1), 4: (-84, 73, -1), 5: (0, 73, -1), 6: (84, 73, -1)}
STREET_RECTS = [  # x0, x1, z0, z1 (docs/NEIGHBORHOOD.md, docs/STREET_NOTES.md, studio/BuildStreet.luau constants)
    ("street + sidewalks", -150, 150, -23, 23),
    ("shop plaza", -157, -150, -23, 23),
    ("shop", -179, -157, -15, 15),
    ("east landing", 150, 158, -23, 23),
    ("leaderboard plaza", 158, 192, -17, 17),
]
NEIGHBOUR_GAP = 4
PROP_CLEAR = 6


class Rect:
    def __init__(self, name, x0, x1, z0, z1):
        self.name, self.x0, self.x1, self.z0, self.z1 = name, min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1)

    def gap(self, o):
        dx = max(o.x0 - self.x1, self.x0 - o.x1, 0)
        dz = max(o.z0 - self.z1, self.z0 - o.z1, 0)
        if dx == 0 and dz == 0:
            ox = min(self.x1, o.x1) - max(self.x0, o.x0)
            oz = min(self.z1, o.z1) - max(self.z0, o.z0)
            return -min(ox, oz)  # negative = overlap depth
        return math.hypot(dx, dz)

    def __repr__(self):
        return f"x {self.x0:g}..{self.x1:g} z {self.z0:g}..{self.z1:g}"


def land_levels():
    t = code_only(src_of("src/shared/Tuning.luau"))
    m = re.search(r"LAND\s*=\s*\{", t)
    if not m:
        return None, "Tuning.LAND missing"
    blk = brace_block(t, m.end())
    body = t[blk[0]:blk[1]] if blk else ""
    lv = []
    for mm in re.finditer(r"price\s*=\s*(\d+)\s*,\s*bounds\s*=\s*\{\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\}", body):
        lv.append((int(mm.group(1)), tuple(int(mm.group(i)) for i in range(2, 6))))
    return lv, None


def land_rect(n, b, name=None):
    cx, cz, f = PLOTS[n]
    x0, x1, z0, z1 = b
    lx0, lx1 = x0 * CELL - HALF, (x1 + 1) * CELL - HALF
    lz0, lz1 = z0 * CELL - HALF, (z1 + 1) * CELL - HALF
    return Rect(name or f"Plot{n} land", cx + f * lx0, cx + f * lx1, cz + f * lz0, cz + f * lz1)


def plot_extras(n):
    """own porch / front path / posts (plot-local rects mapped to world)"""
    cx, cz, f = PLOTS[n]
    out = []
    for nm, lx0, lx1, lz0, lz1 in (("porch", -HALF, HALF, HALF, HALF + PORCH), ("front path zone", -HALF, HALF, HALF + PORCH, HALF + PORCH + PATH),
                                   ("sign post", -29.3, -28.7, 42.7, 43.3), ("entrance post", 3.7, 6.3, 47.7, 50.3),
                                   ("cradles", -15, 15, 34, 40)):
        out.append(Rect(f"Plot{n} {nm}", cx + f * lx0, cx + f * lx1, cz + f * lz0, cz + f * lz1))
    return out


def street_props():
    """(name, x, z) of BuildStreet props given as absolute { x = n, z = n } entries"""
    p = path("studio", "BuildStreet.luau")
    if not os.path.isfile(p):
        return []
    s = code_only(read(p))
    out = []
    for m in re.finditer(r"\{\s*x\s*=\s*(-?[\d.]+)\s*,\s*z\s*=\s*(-?[\d.]+)([^}\n]*)\}", s):
        out.append((f"studio/BuildStreet.luau:{line_of(s, m.start())}", float(m.group(1)), float(m.group(2))))
    return out


def camera_fits(b, offset, target, aspect, vfov=70.0):
    """all four corners of the land (plot-local) inside the view frustum of a camera at `offset` looking at `target`"""
    x0, x1, z0, z1 = b
    pts = [(x * CELL - HALF + (CELL if x == x1 else 0), z * CELL - HALF + (CELL if z == z1 else 0)) for x in (x0, x1) for z in (z0, z1)]
    ox, oy, oz = offset
    tx, ty, tz = target
    fwd = (tx - ox, ty - oy, tz - oz)
    nf = math.sqrt(sum(c * c for c in fwd))
    fwd = tuple(c / nf for c in fwd)
    up0 = (0, 1, 0)
    right = (fwd[1] * up0[2] - fwd[2] * up0[1], fwd[2] * up0[0] - fwd[0] * up0[2], fwd[0] * up0[1] - fwd[1] * up0[0])
    nr = math.sqrt(sum(c * c for c in right))
    right = tuple(c / nr for c in right)
    up = (right[1] * fwd[2] - right[2] * fwd[1], right[2] * fwd[0] - right[0] * fwd[2], right[0] * fwd[1] - right[1] * fwd[0])
    tv = math.tan(math.radians(vfov / 2))
    th = tv * aspect
    worst_x, worst_y = 0.0, 0.0
    for px, pz in pts:
        d = (px - ox, 0 - oy, pz - oz)
        f = sum(a * b for a, b in zip(d, fwd))
        if f <= 0:
            return False, 9.9, 9.9
        sx = sum(a * b for a, b in zip(d, right)) / f / th
        sy = sum(a * b for a, b in zip(d, up)) / f / tv
        worst_x, worst_y = max(worst_x, abs(sx)), max(worst_y, abs(sy))
    return worst_x <= 1 and worst_y <= 1, worst_x, worst_y


def check_land_geometry():
    details = []
    levels, err = land_levels()
    if not levels:
        report("T11", "PENDING", "land geometry vs the map", [f"PENDING {err or 'no levels parsed from Tuning.LAND'}"])
        return
    if levels != CONTRACT_LAND:
        details.append(f"info Tuning.LAND differs from the contract section 5 table: {levels} (W2/W4 may have adjusted it)")
    max_b = levels[-1][1]
    for i, (price, b) in enumerate(levels, 1):
        x0, x1, z0, z1 = b
        cells = (x1 - x0 + 1) * (z1 - z0 + 1)
        prev = levels[i - 2][1] if i > 1 else None
        gain = cells - ((prev[1] - prev[0] + 1) * (prev[3] - prev[2] + 1) if prev else 0)
        details.append(f"info level {i}: price {price}, bounds x {x0}..{x1} z {z0}..{z1} = {cells} cells (+{gain} over the previous level)")
        if prev and not (x0 <= prev[0] and x1 >= prev[1] and z0 <= prev[2] and z1 >= prev[3]):
            details.append(f"FAIL level {i} does not contain level {i - 1} (an expansion would take cells away)")
        if i == 1 and b != (0, 7, 0, 7):
            details.append("FAIL level 1 is not the start area x 0..7, z 0..7 (existing saves keep their cells)")
        if z1 > 7:
            details.append(f"FAIL level {i} grows past z = 7 into the porch / street side")
        if x0 < -1 or x1 > 8:
            details.append(f"FAIL level {i} grows more than ONE column to a side (x {x0}..{x1}; contract 5)")
        if i > 1 and levels[i - 2][0] >= price:
            details.append(f"WARN level {i} price {price} not above level {i - 1} ({levels[i - 2][0]})")
    obstacles = [Rect(*r) for r in STREET_RECTS]
    props = street_props()
    bad = 0
    for n in PLOTS:
        for i, (_price, b) in enumerate(levels, 1):
            lr = land_rect(n, b)
            hits = []
            for o in obstacles:
                g = lr.gap(o)
                if g < 0:
                    hits.append(f"overlaps {o.name} ({o})")
            for o in plot_extras(n):
                if lr.gap(o) < 0:
                    hits.append(f"overlaps own {o.name}")
            for m in PLOTS:
                if m == n:
                    continue
                nb = land_rect(m, max_b, f"Plot{m} fully expanded")
                for o in [nb] + plot_extras(m):
                    g = lr.gap(o)
                    if g < NEIGHBOUR_GAP:
                        hits.append(f"{'overlaps' if g < 0 else f'only {g:.1f} studs from'} {o.name}")
            for where, px, pz in props:
                pr = Rect("prop", px, px, pz, pz)
                g = lr.gap(pr)
                if g < PROP_CLEAR:
                    hits.append(f"street prop at ({px:g}, {pz:g}) {where} within {g:.1f} studs (propClear {PROP_CLEAR})")
            if hits:
                bad += 1
                details.append(f"FAIL Plot{n} level {i} ({lr}): " + "; ".join(sorted(set(hits))[:6]))
            elif i == len(levels):
                details.append(f"OK   Plot{n} level {i} ({lr}): clear of street, shop, plazas, own porch/path/posts, "
                               f"fully expanded neighbours (>= {NEIGHBOUR_GAP} studs) and street props (>= {PROP_CLEAR})")
    top = land_rect(1, max_b)
    details.append(f"info fully expanded top row reaches world z {top.z0:g} (was -105); bottom row mirrored to z {-top.z0:g}. "
                   "Nothing behind the plots is modelled (contract 5); the map edge / baseplate is not checked here")
    # Build view camera (static estimate with the CURRENT Placement offsets; FieldOfView 70 vertical)
    pl = code_only(src_of("src/client/Placement.luau"))
    m = re.search(r"offset\s*=\s*if\s+portrait\s+then\s+Vector3\.new\(([^)]*)\)\s*else\s+Vector3\.new\(([^)]*)\)", pl)
    t = re.search(r"target\s*=\s*origin:PointToWorldSpace\(Vector3\.new\(([^)]*)\)\)", pl)
    if m and t:
        def vec(s):
            return tuple(float(v) for v in s.split(","))
        offs = {"portrait 390x844": (vec(m.group(1)), 390 / 844), "landscape 844x390": (vec(m.group(2)), 844 / 390)}
        tgt = vec(t.group(1))
        ln = line_of(pl, m.start())
        for i, (_p, b) in enumerate(levels, 1):
            for orient, (off, aspect) in offs.items():
                ok, sx, sy = camera_fits(b, off, tgt, aspect)
                tag = "OK     " if ok else "FINDING"
                details.append(f"{tag} src/client/Placement.luau:{ln} Build view {orient} level {i}: corners at {sx:.2f} x / {sy:.2f} y of the "
                               f"half-frame ({'fits' if ok else 'a corner is OFF SCREEN: the camera must follow the land bounds (T2)'})")
    else:
        details.append("info Placement.buildView no longer uses fixed offsets (land-aware?): verify with QA_Themes.CLIENT_BUILDVIEW_LAND")
    if re.search(r"\bLand\s*\.\s*camera\b", pl):
        details.append("OK      src/client/Placement.luau calls Land.camera (land-aware Build view)")
    # Land.CAMERA_DEFAULTS (T2) through the same plain frustum (no HUD safe box: Land's own fit is stricter)
    if exists("src/shared/Land.luau"):
        ls = code_only(src_of("src/shared/Land.luau"))
        cams = {}
        for mm in re.finditer(r"\[\"(-?\d+),(-?\d+),(-?\d+),(-?\d+)\"\]\s*=\s*\{\s*landscape\s*=\s*\{([^}]*)\}\s*,\s*portrait\s*=\s*\{([^}]*)\}", ls):
            key = tuple(int(mm.group(i)) for i in range(1, 5))
            cams[key] = (line_of(ls, mm.start()), [float(v) for v in mm.group(5).split(",")], [float(v) for v in mm.group(6).split(",")])
        for i, (_p, b) in enumerate(levels, 1):
            if b not in cams:
                details.append(f"info Land.CAMERA_DEFAULTS has no entry for level {i} bounds {b} (Land.fitCamera computes one)")
                continue
            ln, lsc, por = cams[b]
            for orient, v, aspect in (("landscape 844x390", lsc, 844 / 390), ("portrait 390x844", por, 390 / 844)):
                ok, sx, sy = camera_fits(b, tuple(v[:3]), tuple(v[3:6]), aspect)
                details.append(f"{'OK     ' if ok else 'FINDING'} src/shared/Land.luau:{ln} CAMERA_DEFAULTS level {i} {orient}: corners at "
                               f"{sx:.2f} x / {sy:.2f} y of the half-frame ({'fits' if ok else 'OFF SCREEN (T2)'})")
    st = "FAIL" if bad or any(d.startswith("FAIL") for d in details) else ("FINDING" if any(d.startswith("FINDING") for d in details) else "PASS")
    report("T11", st, "land: every level fits all six slots (map clearances) and the Build view frames it (static estimate)", details)


# T12 contract numbers -------------------------------------------------------------------------------------------------
def check_contract_numbers():
    details = []
    t = code_only(src_of("src/shared/Tuning.luau"))
    for k, v in (("Legendary", 55), ("Mythic", 100), ("Celestial", 180)):
        m = re.search(r"\b" + k + r"\s*=\s*(\d+)", t)
        details.append(f"{'OK  ' if m and int(m.group(1)) == v else ('WARN' if m else 'PENDING')} INCOME_PER_MIN.{k} = {m.group(1) if m else '?'} (contract {v})")
    for fam, egg in (("WildWest", "wildwest"), ("Modern", "modern")):
        m = re.search(fam + r"\s*=\s*\{([^}]*)\}", t)
        if not m:
            details.append(f"PENDING Tuning.SHOP.{fam} missing")
            continue
        body = m.group(1)
        ok = f'"{egg}"' in body and re.search(r"base\s*=\s*600\b", body) and re.search(r"chance\s*=\s*0\.50?\b", body)
        details.append(f"{'OK  ' if ok else 'WARN'} Tuning.SHOP.{fam} = {{{body.strip()}}} (contract egg {egg}, base 600, chance 0.5, qty 1..2)")
    m = re.search(r"THEME_PICK_COST\s*=\s*\{([^}]*)\}", t)
    if m:
        got = dict((k, int(v)) for k, v in re.findall(r"(\w+)\s*=\s*(\d+)", m.group(1)))
        want = {"Rare": 12, "Legendary": 30, "Mythic": 80, "Celestial": 200}
        details.append(f"{'OK  ' if got == want else 'WARN'} THEME_PICK_COST {got} (contract {want})")
    else:
        details.append("PENDING Tuning.THEME_PICK_COST missing")
    levels, _ = land_levels()
    details.append(f"{'OK  ' if levels == CONTRACT_LAND else 'WARN'} Tuning.LAND {levels} (contract {CONTRACT_LAND})")
    report("T12", worst(details), "contract numbers present in Tuning.luau (owner Fable; W4 may tune)", details)


# T13 City Level wiring, inventory ----------------------------------------------------------------------------------------
def check_wiring():
    details = []
    rules = code_only(src_of("src/server/Rules.luau"))
    body, ln = function_body(rules, "Rules.cityScore")
    if body is None:
        details.append("FAIL Rules.cityScore missing")
    elif re.search(r"Joy\.compute\([^)]*\)\.total", body):
        details.append(f"PENDING src/server/Rules.luau:{ln} Rules.cityScore still returns the Joy total (T3: City Level)")
    else:
        details.append(f"OK   src/server/Rules.luau:{ln} Rules.cityScore no longer returns the Joy total")
    for r in ("src/shared/CityLevel.luau", "src/shared/Land.luau", "src/client/Inventory.luau", "src/client/LandView.luau",
              "src/client/Signature.luau", "src/tests/CatalogSpec.luau", "src/tests/LandSpec.luau", "src/tests/CityLevelSpec.luau"):
        details.append(f"{'OK  ' if exists(r) else 'PENDING'} {r} {'exists' if exists(r) else 'not written yet'}")
    for r in ("studio/BuildStreet.luau", "src/client/Boards.luau", "src/server/Leaderboard.luau"):
        if not exists(r):
            continue
        raw = src_of(r)
        for kind, text, l2, s0 in lex(raw):
            if kind == "string" and "City Charm" in text and not re.search(r"\b(warn|print|error)\s*\(\s*$", raw[max(0, s0 - 30):s0]):
                details.append(f"PENDING {r}:{l2} board title still \"City Charm\" (T3: \"City Level\")")
        if r != "src/server/Leaderboard.luau" and "City Level" not in raw:
            details.append(f"PENDING {r} has no \"City Level\" text yet")
    hud = src_of("src/client/Hud.luau")
    trays = [line_of(hud, m.start()) for m in re.finditer(r"\btray\b|\"Tray\"|Name\s*=\s*\"Tray", code_only(hud))]
    if trays:
        details.append(f"PENDING src/client/Hud.luau still builds the bottom tray ({len(trays)} references, first at line {trays[0]}; T1 replaces it with the Inventory button)")
    if "Inventory" not in hud and not exists("src/client/Inventory.luau"):
        details.append("PENDING no Inventory button / menu yet (T1)")
    report("T13", worst(details), "City Level replaces City Charm (score, boards); Inventory replaces the tray; new modules present", details)


def main():
    out_path = None
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    for fn in (check_catalog, check_pools, check_decor, check_eggs, check_tuning, check_grid, check_text, check_actions,
               check_signatures, check_manifests, check_land_geometry, check_contract_numbers, check_wiring):
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - a crashed check is a failed check
            import traceback
            report(fn.__name__, "FAIL", "check crashed", [repr(e)] + traceback.format_exc().splitlines()[-4:])
    present = [f for f in ("src/shared/Land.luau", "src/shared/CityLevel.luau", "src/client/Inventory.luau", "src/client/LandView.luau",
                           "src/client/Signature.luau", "src/client/SignatureData.luau", "art/export/wildwest_v1/manifest.json",
                           "art/export/modern_v1/manifest.json") if exists(f)]
    lines = ["qa_themes (Hatch a City, themes pass T8)  repo " + REPO.replace("\\", "/"),
             "themes files present: " + (", ".join(present) or "(none)"), ""]
    for cid, status, title, details in results:
        lines.append(f"[{status}] {cid} {title}")
        for d in details:
            lines.append("    " + d)
    counts = {s: sum(1 for r in results if r[1] == s) for s in ORDER}
    lines.append("")
    lines.append("summary: " + ", ".join(f"{counts[s]} {s.lower()}" for s in ("PASS", "WARN", "PENDING", "FINDING", "FAIL")))
    text = "\n".join(lines)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(text)
    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
