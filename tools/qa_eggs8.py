"""Static QA checks for the Classic Suburban pass, half A (assignment 11): the eight shop eggs, the exact 12-building

RETIRED (M14 Part 4, K1, 2026-11-20): keeps hard-coded copies of the older 10 / 12-building pools and was NOT updated for
the 14 / 16-building pools (docs/m14/D2_new_buildings_list.md). Historical only; the live models are tools/m13_fast_sim.py
and tools/m13_charter_sim.py, which read the catalogue from src/.
Classic Suburban pool, the two-starter economy. Files only; runs before and after integration.

Usage:  python tools/qa_eggs8.py            (text report; exit 1 when any check FAILs)
        python tools/qa_eggs8.py --out FILE (also write the report to FILE)

Contract: docs/SUBURBAN_PASS.md (sections 1-3). Plan: docs/QA_EGGS8.md (section "Static checks").
Statuses: PASS, FAIL (contract broken), FINDING (code that will break with the new shop keys / themes: a to-do for its
owner), WARN (human look: heuristic hit or a retuned starting value), PENDING (the file / field the check needs is not
there yet: expected before workers 3 / 4 / 10 land). Every hit is `file:line`. Only reads files. Never edits anything.

  E1  Classic Suburban catalog: the 12 ids with the contract names and rarities, family Home, 1 x 1, art "blender",
      counts 4 Common / 4 Rare / 3 Legendary / 1 Mythic / 0 Celestial, no other sb_ ids, signature estate_lights on the
      Mythic only
  E2  rest of the catalog: Storybook (st_*) and Seaside (ss_*) 8 each, 2 per rarity Rare..Celestial, art "placeholder";
      the classic 15 keep ids/families/rarities and move to garden / cottage / marketstreet by family; byTheme.classic
      kept as the union for old callers
  E3  egg pools (src/shared/Eggs.luau): the eight shop eggs exist with the contract theme; every weight entry is a
      building of that egg's theme; weights are integers summing to the scale (100 / 1000 / 10000); the Suburban egg
      can hatch all 12 and nothing else; starters unchanged (starter_cozy -> cozy_cottage, starter_sprout -> oak_tree)
  E4  Tuning.SHOP: exactly the eight contract keys selling the contract egg ids; bases strictly increasing in contract
      order (= Shop.families display order); Suburban the cheapest with chance 1.0; chances / qty / bases vs the
      contract starting values (WARN when retuned: worker 3 tunes, Fable applies)
  E5  egg-price literals only in src/shared/Tuning.luau (the eight bases and the contract start prices near egg / price /
      shop words in src/server, src/shared, src/client)
  E6  no free egg path (qa_economy X1 reused: only newProfile starters and BuyEgg create eggs); newProfile issues
      exactly starter_cozy + starter_sprout (no Suburban or other shop egg)
  E7  coins only (qa_economy X5 reused: no Robux / Marketplace / products / passes / HTTP / OrderedDataStore ...)
  E8  player-facing egg names: the eight contract names exist in a client name table; no old / wrong names
      ("Sprout egg", "Cozy egg", "Market egg", "Suburban egg" without "Classic", "Garden egg", ...); names built from
      the egg id (`upper(sub(id, 1, 1)) .. " egg"`) flagged; no whole-word "Charm" / "Joy" / "Mayor"
  E9  old shop keys (Green / Home / Shop) still used as SHOP keys outside migration / fixtures / tests (FINDING: the
      rows are Suburban / Garden / Cottage / Market now); migration maps Green -> Garden, Home -> Cottage,
      Shop -> Market (PENDING until Rules.migrate shows it)
  E10 shop row contract: publicState offers carry price / next price / state / hatch time / theme; the panel has a
      labelled "Odds" button and a "working toward" line; Eggs.odds still reads the roll's table
  E11 docs/ECONOMY_8EGGS.md and docs/CATALOG_8EGGS.md present (the band QA_Eggs8.opening() compares against)
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qa_static import REPO, code_only, lex, line_of, luau_files, read, rel  # noqa: E402

results = []  # (id, status, title, details)
ORDER = ["FAIL", "FINDING", "PENDING", "WARN", "PASS"]


def report(cid, status, title, details=None):
    results.append((cid, status, title, details or []))


def path(*parts):
    return os.path.join(REPO, *parts)


def exists(r):
    return os.path.isfile(path(*r.split("/")))


def src_of(r):
    return read(path(*r.split("/"))) if exists(r) else ""


def worst(details, default="PASS"):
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


def num(s):
    return float(s.replace("_", ""))


# --- contract (docs/SUBURBAN_PASS.md) ---------------------------------------------------------------------------------
SUBURBAN = [
    ("sb_porch_bungalow", "Porchlight Bungalow", "Common"),
    ("sb_cape_cottage", "Cape Cottage", "Common"),
    ("sb_maple_ranch", "Maple Ranch", "Common"),
    ("sb_twin_gable", "Twin Gable Duplex", "Common"),
    ("sb_foursquare", "Craftsman Foursquare", "Rare"),
    ("sb_stone_cottage", "Stone Chimney Cottage", "Rare"),
    ("sb_garden_colonial", "Garden Colonial", "Rare"),
    ("sb_dormer_house", "Blue Dormer House", "Rare"),
    ("sb_wraparound", "Wraparound Porch House", "Legendary"),
    ("sb_turret_house", "Turret Corner House", "Legendary"),
    ("sb_stonegate_lodge", "Stonegate Lodge", "Legendary"),
    ("sb_lantern_estate", "Lantern Hill Estate", "Mythic"),
]
SUBURBAN_IDS = [s[0] for s in SUBURBAN]
SUBURBAN_COUNTS = {"Common": 4, "Rare": 4, "Legendary": 3, "Mythic": 1, "Celestial": 0}
SUBURBAN_SIGNATURE = ("sb_lantern_estate", "estate_lights")

# shop key, egg id, theme id, player name, base price AS SHIPPED (Fable applied docs/ECONOMY_8EGGS.md: SUBURBAN_PASS.md
# "Tuning applied"; the contract start prices were 30 / 150 / 400 / 900 / 2,000 / 4,500 / 10,000 / 25,000), chance, qty lo, qty hi
SHOP8 = [
    ("Suburban", "suburban", "suburban", "Classic Suburban egg", 30, 1.0, 2, 3),
    ("Garden", "sprout", "garden", "Garden Park egg", 150, 0.8, 1, 2),
    ("Cottage", "cozy", "cottage", "Cottage Lane egg", 600, 0.7, 1, 2),
    ("Market", "market", "marketstreet", "Market Street egg", 2000, 0.6, 1, 2),
    ("Storybook", "storybook", "storybook", "Storybook Village egg", 10000, 0.5, 1, 2),
    ("WildWest", "wildwest", "wildwest", "Wild West egg", 40000, 0.45, 1, 2),
    ("Modern", "modern", "modern", "Modern egg", 120000, 0.4, 1, 1),
    ("Seaside", "seaside", "seaside", "Seaside Boardwalk egg", 300000, 0.3, 1, 1),
]
OLD_KEY_MAP = {"Green": "Garden", "Home": "Cottage", "Shop": "Market"}
FAMILY_THEME = {"Home": "cottage", "Green": "garden", "Shop": "marketstreet"}
CLASSIC = {
    "cozy_cottage": ("Home", "Common"), "brick_rowhouse": ("Home", "Common"), "blue_townhouse": ("Home", "Uncommon"),
    "treehouse_flat": ("Home", "Uncommon"), "clocktower_manor": ("Home", "Rare"),
    "oak_tree": ("Green", "Common"), "flower_garden": ("Green", "Common"), "lily_pond": ("Green", "Uncommon"),
    "topiary_arch": ("Green", "Uncommon"), "rainbow_fountain": ("Green", "Rare"),
    "corner_bakery": ("Shop", "Common"), "fruit_stand": ("Shop", "Common"), "book_nook": ("Shop", "Uncommon"),
    "ice_cream_parlor": ("Shop", "Uncommon"), "grand_market_hall": ("Shop", "Rare"),
}
THEME_IDS = {"suburban", "garden", "cottage", "marketstreet", "storybook", "wildwest", "modern", "seaside", "classic"}
PREFIX_THEME = {"sb_": "suburban", "st_": "storybook", "ss_": "seaside", "ww_": "wildwest", "md_": "modern"}
RARITIES = ["Common", "Uncommon", "Rare", "Legendary", "Mythic", "Celestial"]
STARTERS = {"starter_cozy": "cozy_cottage", "starter_sprout": "oak_tree"}

BUILDINGS = "src/shared/Buildings.luau"
EGGS = "src/shared/Eggs.luau"
TUNING = "src/shared/Tuning.luau"
RULES = "src/server/Rules.luau"


# --- catalogue parse ----------------------------------------------------------------------------------------------
def building_row(src, bid):
    """(strings of the row that defines bid, line) or (None, None). The row = innermost {...} holding "bid"."""
    for m in re.finditer(r"\"" + re.escape(bid) + r"\"", src):
        blk = brace_block(src, m.start())
        if not blk:
            continue
        text = src[blk[0]:blk[1]]
        strs = strings_in(text)
        # a definition row has the id first (array row) or as `id = "..."`
        if (strs and strs[0] == bid) or re.search(r"\bid\s*=\s*\"" + re.escape(bid) + r"\"", text):
            return text, strs, line_of(src, m.start())
    return None, None, None


def classic_theme_derived(src):
    """True when Buildings maps classic families to garden / cottage / marketstreet in code."""
    return all(re.search(r"\"" + t + r"\"", src) for t in ("garden", "cottage", "marketstreet"))


def theme_of_building(src, bid):
    """theme id from the catalogue source (row string, prefix, or family mapping), or None"""
    text, strs, _ = building_row(src, bid)
    if strs:
        for s in strs[1:]:
            if s in THEME_IDS:
                return s
    for p, t in PREFIX_THEME.items():
        if bid.startswith(p):
            return t
    if bid in CLASSIC:
        return FAMILY_THEME[CLASSIC[bid][0]] if classic_theme_derived(src) else "classic"
    return None


# E1 ---------------------------------------------------------------------------------------------------------------
def check_suburban_catalog():
    raw = src_of(BUILDINGS)
    src = code_only(raw)
    details = []
    counts = {r: 0 for r in RARITIES}
    present = 0
    for bid, name, rar in SUBURBAN:
        text, strs, ln = building_row(src, bid)
        if text is None:
            details.append(f"PENDING {bid} ({name}, {rar}) not in {BUILDINGS} yet (worker 4)")
            continue
        present += 1
        rr = [r for r in RARITIES if r in strs]
        if rr:
            counts[rr[0]] += 1
        miss = []
        if name not in strs:
            miss.append(f"name {name!r}")
        if rar not in strs:
            miss.append(f"rarity {rar!r} (row has {rr})")
        if len(rr) > 1:
            miss.append(f"two rarity words {rr}")
        if "Home" not in strs:
            miss.append("family \"Home\"")
        if "suburban" not in strs and not re.search(r"\bsuburban\b", src):
            miss.append("theme \"suburban\"")
        if re.search(r"footprint\s*=\s*\{\s*(?!1\s*,\s*1\s*\})", text):
            miss.append("footprint not {1, 1}")
        if "placeholder" in strs:
            miss.append("art \"placeholder\" (contract: \"blender\")")
        sig = SUBURBAN_SIGNATURE[1]
        if bid == SUBURBAN_SIGNATURE[0] and sig not in strs and not re.search(r"\"" + sig + r"\"", src):
            miss.append(f"signature {sig!r}")
        if bid != SUBURBAN_SIGNATURE[0] and sig in strs:
            miss.append(f"carries {sig!r} (Mythic only)")
        if miss:
            details.append(f"FAIL {BUILDINGS}:{ln} {bid}: missing / wrong {', '.join(miss)}")
        else:
            details.append(f"OK   {BUILDINGS}:{ln} {bid} = {name} / {rar} / Home")
    for m in re.finditer(r"\"(sb_\w+)\"", src):
        if m.group(1) not in SUBURBAN_IDS:
            details.append(f"FAIL {BUILDINGS}:{line_of(src, m.start())} id {m.group(1)} is not in the contract table (ids final)")
    if present:
        want = ", ".join(f"{k} {v}" for k, v in SUBURBAN_COUNTS.items())
        got = ", ".join(f"{k} {counts[k]}" for k in SUBURBAN_COUNTS)
        st = "OK  " if all(counts[k] == v for k, v in SUBURBAN_COUNTS.items()) and present == 12 else "FAIL"
        details.insert(0, f"{st} {present}/12 Suburban ids present; rarity counts {got} (contract {want}); Celestial must be 0")
    elif not exists(BUILDINGS):
        details.append(f"PENDING {BUILDINGS} missing")
    report("E1", worst(details), "Classic Suburban catalog: exactly the 12 contract ids / names / rarities (4/4/3/1/0), Home, 1x1", details)


# E2 ---------------------------------------------------------------------------------------------------------------
def check_other_catalog():
    src = code_only(src_of(BUILDINGS))
    details = []
    for prefix, theme in (("st_", "storybook"), ("ss_", "seaside")):
        ids = sorted(set(re.findall(r"\"(" + prefix + r"\w+)\"", src)))
        rows = []
        for bid in ids:
            text, strs, ln = building_row(src, bid)
            if text is not None:
                rows.append((bid, strs, ln))
        if not rows:
            details.append(f"PENDING no {theme} ({prefix}*) buildings in {BUILDINGS} yet (worker 4)")
            continue
        per = {r: 0 for r in RARITIES}
        for bid, strs, ln in rows:
            rr = [r for r in RARITIES if r in strs]
            if rr:
                per[rr[0]] += 1
            if "placeholder" not in strs and not re.search(r"\"placeholder\"", src):
                details.append(f"WARN {BUILDINGS}:{ln} {bid} art not \"placeholder\" (contract: placeholder art this pass)")
        want = {"Common": 0, "Uncommon": 0, "Rare": 2, "Legendary": 2, "Mythic": 2, "Celestial": 2}
        ok = len(rows) == 8 and all(per[k] == v for k, v in want.items())
        details.append(f"{'OK  ' if ok else 'FAIL'} {theme}: {len(rows)} ids ({', '.join(b for b, _s, _l in rows)}); "
                       + ", ".join(f"{k} {per[k]}" for k in RARITIES) + " (contract 8: 2 per rarity Rare..Celestial)")
    # classic 15: ids / families / rarities kept; theme by family
    derived = classic_theme_derived(src)
    bad = []
    for bid, (fam, rar) in CLASSIC.items():
        text, strs, ln = building_row(src, bid)
        if text is None:
            bad.append(f"{bid} missing")
            continue
        if fam not in strs or rar not in strs:
            bad.append(f"{bid} family/rarity changed ({' | '.join(strs)[:60]})")
        theme = theme_of_building(src, bid)
        if derived and theme != FAMILY_THEME[fam] and any(t in strs for t in THEME_IDS):
            bad.append(f"{bid} theme {theme} (contract {FAMILY_THEME[fam]})")
    if bad:
        details.append("FAIL classic 15: " + "; ".join(bad))
    else:
        details.append("OK   classic 15 keep ids / families / rarities")
    if not derived:
        details.append(f"PENDING {BUILDINGS}: classic buildings still theme \"classic\" (contract: garden / cottage / marketstreet by family; worker 4)")
    else:
        details.append(f"OK   {BUILDINGS} names garden / cottage / marketstreet")
        if not re.search(r"byTheme\s*(\.\s*classic|\[\s*\"classic\"\s*\])", src):
            details.append(f"FAIL {BUILDINGS}: no byTheme.classic union (contract: must keep working for old callers and tests)")
        else:
            details.append(f"OK   {BUILDINGS} keeps byTheme.classic")
    for t in ("storybook", "seaside", "suburban", "garden", "cottage", "marketstreet"):
        if not re.search(r"\"" + t + r"\"", src):
            details.append(f"PENDING theme id \"{t}\" not in {BUILDINGS} THEMES yet")
    report("E2", worst(details), "rest of the catalog: Storybook / Seaside 8 placeholders each; classic 15 by family; byTheme.classic kept", details)


# E3 ---------------------------------------------------------------------------------------------------------------
def egg_block(src, key):
    for pat in (r"(?<![\w.])\[?\"?" + key + r"\"?\]?\s*=\s*\{", r"\bid\s*=\s*\"" + key + r"\""):
        for m in re.finditer(pat, src):
            pos = m.end() if m.group(0).endswith("{") else m.start()
            blk = brace_block(src, pos)
            if blk and "weights" in src[blk[0]:blk[1]]:
                return src[blk[0]:blk[1]], line_of(src, m.start())
    return None, None


def check_pools():
    esrc = code_only(src_of(EGGS))
    bsrc = code_only(src_of(BUILDINGS))
    details = []
    for key, egg, theme, pname, *_rest in SHOP8:
        blk, ln = egg_block(esrc, egg)
        if blk is None:
            details.append(f"PENDING egg type `{egg}` ({pname}) not in {EGGS} yet (worker 4)")
            continue
        th = re.search(r"\btheme\s*=\s*\"(\w+)\"", blk)
        if th and th.group(1) != theme:
            details.append(f"FAIL {EGGS}:{ln} `{egg}` theme {th.group(1)!r} (contract {theme!r})")
        elif not th:
            fam = re.search(r"\bfamily\s*=\s*\"(\w+)\"", blk)
            if fam and re.search(r"CLASSIC_THEME_BY_FAMILY", esrc) and FAMILY_THEME.get(fam.group(1)) == theme:
                details.append(f"OK   {EGGS}:{ln} `{egg}` theme set in code from family {fam.group(1)} (CLASSIC_THEME_BY_FAMILY -> {theme})")
            else:
                details.append(f"PENDING {EGGS}:{ln} `{egg}` has no theme {theme!r} (literal or by family; worker 4)")
        pairs = re.findall(r"id\s*=\s*\"(\w+)\"\s*,\s*weight\s*=\s*([\d._]+)", blk)
        if not pairs:
            details.append(f"WARN {EGGS}:{ln} `{egg}` weights not literal {{id, weight}} pairs: QA_Eggs8.pools() checks the real roll")
            continue
        got = {}
        for bid, w in pairs:
            got[bid] = got.get(bid, 0) + num(w)
        total = sum(got.values())
        nonint = [b for b, w in got.items() if w != int(w)]
        if nonint:
            details.append(f"FAIL {EGGS}:{ln} `{egg}` non-integer weights {nonint}")
        wrong = [f"{b} ({theme_of_building(bsrc, b)})" for b in got if theme_of_building(bsrc, b) != theme]
        if wrong:
            details.append(f"FAIL {EGGS}:{ln} `{egg}` rolls buildings outside theme {theme}: {', '.join(wrong)}")
        scale_ok = int(total) in (100, 1000, 10000) and total == int(total)
        if not scale_ok:
            details.append(f"WARN {EGGS}:{ln} `{egg}` weights sum to {total:g} (not 100 / 1000 / 10000); Eggs.odds still divides by the total")
        zero = [b for b, w in got.items() if w <= 0]
        if zero:
            details.append(f"FAIL {EGGS}:{ln} `{egg}` zero / negative weight: {zero}")
        if egg == "suburban":
            missing = [b for b in SUBURBAN_IDS if b not in got]
            extra = [b for b in got if b not in SUBURBAN_IDS]
            if missing or extra:
                details.append(f"FAIL {EGGS}:{ln} `suburban` pool is not exactly the 12: missing {missing}, extra {extra}")
            rar = {}
            for b, w in got.items():
                r = next((s[2] for s in SUBURBAN if s[0] == b), "?")
                rar[r] = rar.get(r, 0) + w
            details.append(f"info {EGGS}:{ln} `suburban` per rarity: " + ", ".join(f"{r} {w * 100 / total:g}%" for r, w in rar.items())
                           + "; per building: " + ", ".join(f"{b} {w * 100 / total:g}%" for b, w in got.items()))
        details.append(f"{'OK  ' if not wrong and not nonint and scale_ok else 'WARN'} {EGGS}:{ln} `{egg}` ({theme}): {len(got)} ids, total {total:g}")
    for st, bid in STARTERS.items():
        blk, ln = egg_block(esrc, st)
        if blk is None:
            details.append(f"FAIL starter `{st}` missing from {EGGS}")
            continue
        ids = re.findall(r"id\s*=\s*\"(\w+)\"\s*,\s*weight", blk)
        if ids != [bid]:
            details.append(f"FAIL {EGGS}:{ln} starter `{st}` rolls {ids} (contract: only {bid})")
        else:
            details.append(f"OK   {EGGS}:{ln} starter `{st}` -> {bid} only")
    if not re.search(r"function\s+Eggs\.odds", esrc):
        details.append(f"FAIL {EGGS}: Eggs.odds missing")
    report("E3", worst(details), "egg pools: every shop egg rolls only its own theme; integer weights on one scale; Suburban = the 12; starters unchanged", details)


# E4 ---------------------------------------------------------------------------------------------------------------
def shop_entries(tsrc):
    """{key: {egg, base, chance, qlo, qhi, line}} from Tuning.SHOP, or None when SHOP is missing"""
    m = re.search(r"\bSHOP\s*=\s*\{", tsrc)
    if not m:
        return None
    blk = brace_block(tsrc, m.end())
    if not blk:
        return None
    body_start, body_end = blk[0] + 1, blk[1] - 1
    out = {}
    i, depth = body_start, 0
    while i < body_end:
        c = tsrc[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif depth == 0:
            km = re.match(r"\[?\"?(\w+)\"?\]?\s*=\s*\{", tsrc[i:body_end])
            if km and (i == body_start or not re.match(r"\w", tsrc[i - 1])):
                eb = brace_block(tsrc, i + km.end())
                text = tsrc[eb[0]:eb[1]] if eb else ""

                def field(name, pat=r"([\d._]+)"):
                    fm = re.search(r"\b" + name + r"\s*=\s*" + pat, text)
                    return fm.group(1) if fm else None
                q = re.search(r"\bqty\s*=\s*\{\s*([\d_]+)\s*,\s*([\d_]+)\s*\}", text)
                out[km.group(1)] = {
                    "egg": field("egg", r"\"(\w+)\""), "base": field("base"), "chance": field("chance"),
                    "qlo": q.group(1) if q else None, "qhi": q.group(2) if q else None,
                    "step": field("step"), "stepsMax": field("stepsMax"), "line": line_of(tsrc, i),
                }
                i = eb[1] if eb else i + 1
                continue
        i += 1
    return out


def check_shop_tuning():
    tsrc = code_only(src_of(TUNING))
    details = []
    shop = shop_entries(tsrc)
    if shop is None:
        report("E4", "FAIL", "Tuning.SHOP: eight keys", [f"FAIL {TUNING} has no SHOP table"])
        return
    keys = [s[0] for s in SHOP8]
    missing = [k for k in keys if k not in shop]
    extra = [k for k in shop if k not in keys]
    if missing:
        details.append(f"PENDING {TUNING}: SHOP lacks {missing} (Fable applies worker 3's tuning)")
    if extra:
        old = [k for k in extra if k in OLD_KEY_MAP]
        sev = "PENDING" if old and missing else "FAIL"
        details.append(f"{sev} {TUNING}: SHOP has keys outside the contract: {extra}" + (" (old keys: renamed in this pass)" if old else ""))
    bases = []
    for key, egg, theme, pname, price, chance, qlo, qhi in SHOP8:
        e = shop.get(key)
        if not e:
            continue
        ln = e["line"]
        if e["egg"] != egg:
            details.append(f"FAIL {TUNING}:{ln} SHOP.{key}.egg = {e['egg']!r} (contract {egg!r})")
        b = num(e["base"]) if e["base"] else None
        c = num(e["chance"]) if e["chance"] else None
        if b is None:
            details.append(f"FAIL {TUNING}:{ln} SHOP.{key} has no literal base")
        else:
            bases.append((key, b))
            if b != price:
                details.append(f"WARN {TUNING}:{ln} SHOP.{key}.base {b:g} (contract start {price}; retuned?)")
        if c is not None and c != chance:
            details.append(f"WARN {TUNING}:{ln} SHOP.{key}.chance {c:g} (contract start {chance})")
        if e["qlo"] and (int(e["qlo"]) != qlo or int(e["qhi"]) != qhi):
            details.append(f"WARN {TUNING}:{ln} SHOP.{key}.qty {{{e['qlo']}, {e['qhi']}}} (contract start {qlo}-{qhi})")
        details.append(f"info {TUNING}:{ln} {key}: egg {e['egg']} base {e['base']} chance {e['chance']} qty {e['qlo']}-{e['qhi']}"
                       + (f" step {e['step']} stepsMax {e['stepsMax']}" if e["step"] or e["stepsMax"] else " (global PRICE_STEP / PRICE_STEPS_MAX)"))
    if "Suburban" in shop:
        e = shop["Suburban"]
        c = num(e["chance"]) if e["chance"] else None
        if c != 1.0:
            details.append(f"FAIL {TUNING}:{e['line']} SHOP.Suburban.chance {e['chance']} (must be 1.0: the first row is always stocked)")
        if bases and min(b for _k, b in bases) != dict(bases).get("Suburban"):
            details.append(f"FAIL {TUNING}: Suburban is not the cheapest base (Shop.lineup forces the CHEAPEST family present)")
    # Fable's ruling: no reachable egg price may exceed the wallet cap (999,999)
    def glob(name, default):
        gm = re.search(r"\b" + name + r"\s*=\s*([\d._]+)(?:\s*\*\s*([\d._]+))?", tsrc)
        if not gm:
            return default
        v = num(gm.group(1))
        return v * num(gm.group(2)) if gm.group(2) else v
    g_step, g_max = glob("PRICE_STEP", 0.12), glob("PRICE_STEPS_MAX", 15)
    round_to, cap = glob("PRICE_ROUND_TO", 5), glob("WALLET_CAP", 999999)
    for key, e in shop.items():
        if not e.get("base"):
            continue
        step = num(e["step"]) if e["step"] else g_step
        smax = num(e["stepsMax"]) if e["stepsMax"] else g_max
        top = max(round_to, int(num(e["base"]) * (1 + step * smax) / round_to + 0.5) * round_to)
        st = "OK  " if top <= cap else "FAIL"
        details.append(f"{st} {TUNING}:{e['line']} {key} top of ladder {top:,} (step {step:g} x {smax:g}) vs WALLET_CAP {cap:,.0f}")
    order = [k for k, _b in bases]
    if len(bases) >= 2:
        incr = all(bases[i][1] < bases[i + 1][1] for i in range(len(bases) - 1))
        bad = "PENDING" if missing else "FAIL"  # the old themes-pass tuning had WildWest = Modern = 1000
        details.append(f"{'OK  ' if incr else bad} bases strictly increasing in contract order {order}: "
                       + ", ".join(f"{k} {b:g}" for k, b in bases) + " (Shop.families sorts by base = the row order)")
    report("E4", worst(details), "Tuning.SHOP: the eight contract keys in ladder order, Suburban cheapest with chance 1.0", details)


# E5 ---------------------------------------------------------------------------------------------------------------
PRICE_WORDS = re.compile(r"\b(egg\w*|price\w*|base|shop\w*|cost\w*|Suburban|Garden|Cottage|Market|Storybook|Seaside|WildWest|Modern)\b", re.I)
NOT_TUNING = re.compile(r"task\.(delay|wait)\s*\(|TweenInfo|UDim2?|Vector[23]|Color3|fromRGB|NumberRange|NumberSequence|"
                        r"\b(width|height|size|Size|Transparency|Thickness|TextSize|ZIndex|Position|DisplayOrder|Offset|weight)\b")
E5_STRICT = {"src/shared/Shop.luau", "src/client/ShopPanel.luau", "src/server/Rules.luau", "src/client/Boards.luau"}
E5_SKIP = {"src/shared/Tuning.luau", "src/server/Fixtures.luau", "src/client/HatchMotionData.luau", "src/client/SignatureData.luau"}


def check_price_literals():
    details = []
    shop = shop_entries(code_only(src_of(TUNING))) or {}
    prices ={str(s[4]) for s in SHOP8} | {str(int(num(e["base"]))) for e in shop.values() if e.get("base")}
    prices.discard("30")  # far too common; only counted next to the word Suburban below
    for p in luau_files("src/server", "src/shared", "src/client"):
        r = rel(p)
        if r in E5_SKIP or r.startswith("src/tests/"):
            continue
        lines = code_no_strings(read(p)).split("\n")
        for i, line in enumerate(lines):
            nums = {re.sub("_", "", m.group(1)) for m in re.finditer(r"(?<![\w.])(\d[\d_]*)(?![\w.])", line)}
            hit = sorted(n for n in nums if n in prices)
            if "30" in nums and re.search(r"\bSuburban\b", line):
                hit.append("30")
            if not hit or NOT_TUNING.search(line):
                continue
            ctx = "\n".join(lines[max(0, i - 2):i + 3])
            if not PRICE_WORDS.search(ctx):
                continue
            st = "FAIL" if r in E5_STRICT else "WARN"
            details.append(f"{st:4} {r}:{i + 1} egg price literal {'/'.join(hit)}: {line.strip()[:110]}")
    report("E5", worst(details), "egg-price literals only in src/shared/Tuning.luau", details)


# E6 ---------------------------------------------------------------------------------------------------------------
def check_free_eggs():
    details = []
    try:
        import qa_economy
        qa_economy.results.clear()
        qa_economy.check_egg_sites()
        _cid, st, _title, det = qa_economy.results[-1]
        details += det
        if st == "FAIL":
            details.insert(0, "FAIL qa_economy X1 reports a free egg path (FAIL lines below)")
    except Exception as e:  # noqa: BLE001
        details.append(f"WARN qa_economy X1 could not be reused: {e!r}")
    rules = code_only(src_of(RULES))
    body, ln = function_body(rules, "Rules.newProfile")
    if body is None:
        details.append(f"FAIL {RULES}: Rules.newProfile not found")
    else:
        types = re.findall(r"eggType\s*=\s*\"(\w+)\"", body)
        if sorted(types) != ["starter_cozy", "starter_sprout"]:
            details.append(f"FAIL {RULES}:{ln} newProfile issues {types} (contract: exactly starter_cozy + starter_sprout)")
        else:
            details.append(f"OK   {RULES}:{ln} newProfile issues exactly starter_cozy + starter_sprout")
    # wishes / welcome back / city level unlocks never insert an egg (beyond X1): any eggType literal of a shop egg in Rules
    for kind, text, l2, _s in lex(src_of(RULES)):
        if kind == "string" and text.strip("\"'") in {s[1] for s in SHOP8} and "suburban" in text:
            fns = top_functions(rules)
            details.append(f"WARN {RULES}:{l2} \"suburban\" literal in {enclosing(fns, l2)} (check it is not an egg grant)")
    st = "FAIL" if any(d.startswith("FAIL") for d in details) else ("WARN" if any(d.startswith("WARN") for d in details) else "PASS")
    report("E6", st, "no free egg path: only the two starters (newProfile) and BuyEgg create eggs", details)


# E7 ---------------------------------------------------------------------------------------------------------------
def check_coins_only():
    details = []
    try:
        import qa_economy
        qa_economy.results.clear()
        qa_economy.check_money()
        _cid, st, _title, det = qa_economy.results[-1]
        details += det
        if not det:
            details.append("OK   no Robux / MarketplaceService / products / passes / HTTP / OrderedDataStore / MessagingService / MemoryStore; DataStore only in Store.luau")
    except Exception as e:  # noqa: BLE001
        details.append(f"WARN qa_economy X5 could not be reused: {e!r}")
    report("E7", worst(details), "coins only (earned coins; no Robux, paid randomness, products, passes)", details)


# E8 ---------------------------------------------------------------------------------------------------------------
# "Starter Cottage egg" etc. are starter names (the contract names only the eight shop eggs): not flagged
BAD_NAMES = [
    (re.compile(r"(?<!Starter )\bSprout egg\b", re.I), "Garden Park egg"),
    (re.compile(r"(?<!Starter )\bCozy egg\b", re.I), "Cottage Lane egg"),
    (re.compile(r"(?<!Street )(?<!Starter )\bMarket egg\b", re.I), "Market Street egg"),
    (re.compile(r"(?<!Classic )\bSuburban egg\b", re.I), "Classic Suburban egg"),
    (re.compile(r"(?<!Starter )\bGarden egg\b|\bGarden Park Egg\b"), "Garden Park egg"),
    (re.compile(r"(?<!Starter )\bCottage egg\b", re.I), "Cottage Lane egg"),
    (re.compile(r"\bStorybook egg\b", re.I), "Storybook Village egg"),
    (re.compile(r"\bSeaside egg\b", re.I), "Seaside Boardwalk egg"),
    (re.compile(r"\bWild ?west egg\b(?<!Wild West egg)"), "Wild West egg"),
    (re.compile(r"\b(Green|Home|Shop) egg\b"), "the egg's own name"),
]
T_WORDS = re.compile(r"\b(Charm|Joy|Mayor)\b", re.I)
NAME_CALLS = re.compile(r"(WaitForChild|FindFirstChild|FindFirstAncestor|FindFirstChildOfClass|FindFirstChildWhichIsA|GetService|"
                        r"GetAttribute|SetAttribute|require|GetChildren|warn|print|error)\s*\(\s*$")


def check_names():
    details = []
    files = luau_files("src/client", "src/shared") + [path("src", "server", "Rules.luau")] + \
        [path("studio", f) for f in ("BuildStreet.luau", "BuildWorld.luau", "BuildPlaceholders.luau")]
    found = {s[3]: [] for s in SHOP8}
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
            for pname in found:
                if pname in body:
                    found[pname].append(f"{r}:{ln}")
            starter_line = "starter_" in lines[ln - 1] if ln - 1 < len(lines) else False
            for pat, want in BAD_NAMES:
                m = pat.search(body)
                if m:
                    sev = "WARN" if starter_line else "FAIL"
                    details.append(f"{sev:4} {r}:{ln} egg name {m.group(0)!r} (contract: {want}){' [starter row: name not set by the contract]' if starter_line else ''}: {body[:80]}")
            m = T_WORDS.search(body)
            if m:
                before = raw[max(0, start - 60):start].rstrip()
                after = raw[start + len(text):start + len(text) + 3].lstrip()
                if body.lower() in {"joy", "wish_joy", "charm"} or NAME_CALLS.search(before) or (before.endswith("[") and after.startswith("]")):
                    continue
                if "player-text: ok" in lines[ln - 1]:
                    continue
                keyish = re.fullmatch(r"\w+", body) is not None and re.search(r"\b(key|Key|name|Name|kind|attr\w*)\s*=\s*$", before)
                details.append(f"{'WARN' if keyish else 'FAIL'} {r}:{ln} whole-word \"{m.group(1)}\" in a string: {body[:80]}")
        # names built from the egg id ("Suburban egg", "Storybook egg"): only a name table gets the contract words
        code = code_only(raw)
        for m in re.finditer(r"string\.upper\s*\(\s*string\.sub\s*\(\s*(\w+)[^\n]*\.\.\s*\"\s*egg\"", code):
            details.append(f"FINDING {r}:{line_of(code, m.start())} egg name built from the id `{m.group(1)}` "
                           "(\"suburban\" -> \"Suburban egg\", not \"Classic Suburban egg\"): use the shared name table")
    for pname, where in found.items():
        if where:
            details.append(f"OK   \"{pname}\" at {', '.join(where[:3])}")
        else:
            details.append(f"PENDING \"{pname}\" not in any client/shared string yet (UI / Shop name table: workers 4 / 9)")
    report("E8", worst(details), "player-facing egg names = the contract names; no Charm / Joy / Mayor", details)


# E9 ---------------------------------------------------------------------------------------------------------------
OLD_KEY_USE = [
    ("Shop.price / priceFor / canBuy with an old key", re.compile(r"Shop\s*\.\s*(price|priceFor|canBuy|applyPurchase)\s*\(\s*[^,]*?\"(Green|Home|Shop)\"|Shop\s*\.\s*price\s*\(\s*\"(Green|Home|Shop)\"")),
    ("SHOP[old key] / SHOP.old key", re.compile(r"SHOP\s*(\[\s*\"(Green|Home|Shop)\"\s*\]|\.\s*(Green|Home|Shop)\b)")),
    ("shop.count / bought / lineup with an old key", re.compile(r"\b(count|bought)\s*(\.\s*(Green|Home|Shop)\b|\[\s*\"(Green|Home|Shop)\"\s*\])|\blineup\s*\.\s*(Green|Home|Shop)\b")),
    ("BuyEgg family = old key", re.compile(r"family\s*=\s*\"(Green|Home|Shop)\"[^\n]*price|BuyEgg[^\n]*\"(Green|Home|Shop)\"")),
]


def check_old_keys():
    details = []
    for p in luau_files("src/server", "src/shared", "src/client"):
        r = rel(p)
        if r.startswith("src/tests/") or r == "src/server/Fixtures.luau":
            continue
        src = code_only(read(p))
        fns = top_functions(src)
        for label, pat in OLD_KEY_USE:
            for m in pat.finditer(src):
                ln = line_of(src, m.start())
                fn = enclosing(fns, ln)
                if "migrat" in fn.lower() or "zerocounts" in fn.lower():
                    details.append(f"INFO {r}:{ln} [{label}] in {fn} (migration: allowed)")
                    continue
                details.append(f"FINDING {r}:{ln} [{label}] in {fn}: {src.split(chr(10))[ln - 1].strip()[:100]}")
    # migration maps the old history onto the new keys
    rules = code_only(src_of(RULES))
    mig, mln = function_body(rules, "Rules.migrate")
    if mig is None:
        details.append(f"FAIL {RULES}: Rules.migrate missing")
    else:
        # the map may live in Rules (a table) or be spelled in migrate itself; either way the new keys must be named
        mapped = all(re.search(r"\b" + new + r"\b", mig) or (re.search(r"\b" + new + r"\b", rules) and re.search(r"\b" + old + r"\b", mig))
                     for old, new in OLD_KEY_MAP.items())
        if re.search(r"Shop\s*\.\s*migrateKeys\s*\(", mig):
            shop_src = code_only(src_of("src/shared/Shop.luau"))
            lk = re.search(r"LEGACY_KEYS\s*=\s*\{([^}]*)\}", shop_src)
            pairs = dict(re.findall(r"(\w+)\s*=\s*\"(\w+)\"", lk.group(1))) if lk else {}
            ok = pairs == OLD_KEY_MAP
            details.append(f"{'OK  ' if ok else 'FAIL'} {RULES}:{mln} Rules.migrate calls Shop.migrateKeys; Shop.LEGACY_KEYS = {pairs} "
                           f"(contract map {OLD_KEY_MAP}; QA_Eggs8.saves() checks it at run time)")
        elif mapped:
            details.append(f"OK   {RULES}:{mln} Rules.migrate names Garden / Cottage / Market (QA_Eggs8.saves() checks the mapping at run time)")
        else:
            details.append(f"PENDING {RULES}:{mln} Rules.migrate does not map shop.count/bought Green -> Garden, Home -> Cottage, Shop -> Market yet (worker 4)")
    report("E9", worst(details), "old shop keys (Green / Home / Shop) gone from shop code; history mapped by migration", details)


# E10 --------------------------------------------------------------------------------------------------------------
def check_row_contract():
    details = []
    rules = code_only(src_of(RULES))
    body, ln = function_body(rules, "shopView") if "shopView" in rules else (None, None)
    if body is None:
        m = re.search(r"local function shopView", rules)
        if m:
            blk_end = rules.find("\nend", m.start())
            body, ln = rules[m.start():blk_end], line_of(rules, m.start())
    shop_src = code_only(src_of("src/shared/Shop.luau"))
    for field, words in (("nextPrice", r"\bnext\w*[Pp]rice\b|\bpriceNext\b"), ("hatchSeconds", r"\bhatchSeconds\b"), ("theme", r"\btheme\b"),
                         ("odds", r"\bodds\b"), ("working toward / top building", r"\b(top|working|toward|goal)\w*\b")):
        where = [n for n, s in (("Rules.shopView", body or ""), ("Shop.view", shop_src)) if re.search(words, s)]
        if where:
            details.append(f"OK   offer field `{field}` set in {', '.join(where)}")
        else:
            sev = "PENDING" if field in ("nextPrice", "working toward / top building", "odds") else "FAIL"
            details.append(f"{sev} offer field `{field}` not set by Rules.shopView / Shop.view (contract 1: each row shows it; worker 4)"
                           + (" [the client may compute it from Eggs.odds / Shop.price: check CLIENT_SHOP8]" if sev == "PENDING" else ""))
    panel = src_of("src/client/ShopPanel.luau")
    lits = [t.strip("\"'`") for k, t, _l, _s in lex(panel) if k == "string"]
    for label, pat in (("labelled \"Odds\" button", r"^Odds\b|\bOdds$"), ("\"working toward\" line", r"(?i)working toward"),
                       ("stock words \"left\"", r"\bleft\b"), ("\"Sold out\"", r"Sold out"), ("\"Not today\"", r"Not today"),
                       ("next price wording", r"(?i)\bnext\b|\bthen\b")):
        hit = any(re.search(pat, s) for s in lits)
        details.append(f"{'OK  ' if hit else 'PENDING'} ShopPanel string for {label}" + ("" if hit else " (worker 4)"))
    # Fable's ruling: all eight eggs on pedestals in the world (Boards.luau rendered only the three classic ones)
    bsrc = code_only(src_of("src/client/Boards.luau"))
    if re.search(r"Shop\s*\.\s*(rows|LADDER|families)\b|Tuning\s*\.\s*SHOP\b|shop\s*\.\s*offers", bsrc):
        details.append("OK   src/client/Boards.luau pedestals come from the shop rows (Shop.rows / LADDER / SHOP / offers)")
    else:
        details.append("PENDING src/client/Boards.luau: pedestals not built from the eight shop rows yet (ruling: all eight eggs visible; worker 4)")
    fixed3 = re.search(r"\{\s*\"Green\"\s*,\s*\"Home\"\s*,\s*\"Shop\"\s*\}", bsrc)
    if fixed3:
        details.append(f"FINDING src/client/Boards.luau:{line_of(bsrc, fixed3.start())} fixed three-row list {{Green, Home, Shop}}")
    esrc = code_only(src_of(EGGS))
    if re.search(r"function\s+Eggs\.odds[\s\S]*?weights", esrc):
        details.append(f"OK   {EGGS} Eggs.odds reads the weights table the roll uses")
    else:
        details.append(f"FAIL {EGGS} Eggs.odds no longer reads the roll's weights")
    report("E10", worst(details), "shop row contract: price, next price, stock, hatch time, theme, Odds button, working toward", details)


# E11 --------------------------------------------------------------------------------------------------------------
def check_docs():
    details = []
    for d, who in (("docs/ECONOMY_8EGGS.md", "worker 3"), ("docs/CATALOG_8EGGS.md", "worker 4")):
        if exists(d):
            txt = src_of(d)
            details.append(f"OK   {d} present ({len(txt)} chars)")
            if d.endswith("ECONOMY_8EGGS.md"):
                for w in ("egg #1", "first land", "next egg"):
                    if w.lower() not in txt.lower():
                        details.append(f"WARN {d}: no \"{w}\" figure found (QA_Eggs8.opening() compares egg #1 / next egg / first land)")
        else:
            details.append(f"PENDING {d} not written yet ({who})")
    report("E11", worst(details), "economy + catalog docs present (the bands the Studio recipes compare against)", details)


def main():
    out_path = None
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    for fn in (check_suburban_catalog, check_other_catalog, check_pools, check_shop_tuning, check_price_literals,
               check_free_eggs, check_coins_only, check_names, check_old_keys, check_row_contract, check_docs):
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - a crashed check is a failed check
            import traceback
            report(fn.__name__, "FAIL", "check crashed", [repr(e)] + traceback.format_exc().splitlines()[-4:])
    lines = ["qa_eggs8 (Hatch a City, Classic Suburban pass, QA half A)  repo " + REPO.replace("\\", "/"), ""]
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
