"""Static QA checks for the economy pass (E6). Files only; runs before and after integration.

Usage:  python tools/qa_economy.py            (text report; exit 1 when any check FAILs)
        python tools/qa_economy.py --out FILE (also write the report to FILE)

Contract: docs/ECONOMY_PASS.md. Plan: docs/QA_ECONOMY.md (section "Static checks").
Statuses: PASS, FAIL (contract broken), WARN (needs a human look: heuristic hit), PENDING (the file the check needs does
not exist yet: expected before the other workers land). Every finding is `file:line` plus a classification.

  X1  egg creation sites in src/server + src/shared: every shelf insert / cradle-slot write / literal-uid egg, classified
      starter (Rules.newProfile) | purchase (BuyEgg) | move (LoadCradle: shelf -> cradle) | Studio-only (devGrant) |
      fixture data (Fixtures.luau) | OTHER = FAIL (a free egg path). Also every "starter_market" grant in code.
  X2  no Mayor / VisitWave / `visit` wish remnants in src/ (code; comments ignored). Allow-list: functions whose name
      contains "migrat" (migration of old saves), src/server/Fixtures.luau (old saves), src/tests (tests asserting removal).
  X3  tuning numbers live only in src/shared/Tuning.luau: distinctive literals (prices 30/90/180, 0.12, 0.2, 0.25, 300,
      999999, 14400, 4*3600, 2.8) near economy words, outside Tuning.luau. FAIL inside Economy/Shop/ShopPanel/Leaderboard,
      WARN elsewhere (a human decides). Also: Economy.luau / Shop.luau / ShopPanel.luau read Tuning at all.
  X4  every Request action the client sends exists in Rules.ACTIONS; BuyEgg is an action; VisitWave is not; the client's
      BuyEgg payload carries price and nonce.
  X5  no Robux / MarketplaceService / developer products / game passes / HTTP / OrderedDataStore / MessagingService /
      MemoryStore; DataStoreService only in src/server/Store.luau.
  X6  player-facing strings (string literals in src/client + src/shared + Rules publicState): no "Mayor"; wishes do not
      promise or pay eggs (ClaimWish never inserts into the shelf; publicState wish reward is {coins = n}).
  X7  Prompts range constants (PROMPT_RANGE, fade distance) defined once, in src/client/Prompts.luau; no ProximityPrompt
      MaxActivationDistance literals elsewhere.
  X8  new profile: exactly two starter eggs (starter_cozy, starter_sprout), no starter_market, starterGranted set;
      Rules.migrate sets starterGranted / coins / lifetimeCoins / shop.
  X9  tutorial step list equals the contract list; Rules.cityScore exists; new economy/UI files do not read joy.total.
Only reads files. Never edits anything.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qa_static import REPO, code_only, lex, line_of, luau_files, read, rel, rules_actions  # noqa: E402

results = []  # (id, status, title, details)


def report(cid, status, title, details=None):
    results.append((cid, status, title, details or []))


def path(*parts):
    return os.path.join(REPO, *parts)


def exists(r):
    return os.path.isfile(path(*r.split("/")))


STRING_RE = re.compile(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`[^`]*`|\[(=*)\[.*?\]\1\]", re.S)


def code_no_strings(src):
    """comments AND string literals blanked (line structure kept)."""
    c = code_only(src)
    return STRING_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), c)


TOP_FN = re.compile(r"^(?:local\s+)?function\s+([\w.:]+)|^([\w.]+(?:\[[^\]]*\])?)\s*=\s*function\b", re.M)


def top_functions(src):
    """[(line, name)] for top-level (column 0) function starts."""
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
    """Source text of a top-level function by name (until the next top-level function start), or None."""
    fns = list(TOP_FN.finditer(src))
    for i, m in enumerate(fns):
        if (m.group(1) or m.group(2)) == name:
            end = fns[i + 1].start() if i + 1 < len(fns) else len(src)
            return src[m.start():end], line_of(src, m.start())
    return None, None


def files(*dirs, exclude_tests=True):
    out = []
    for p in luau_files(*dirs):
        r = rel(p)
        if exclude_tests and r.startswith("src/tests/"):
            continue
        out.append(p)
    return out


# X1 egg creation sites ------------------------------------------------------------------------------------------------
X1_PATTERNS = [
    ("shelf insert", re.compile(r"table\.insert\s*\(\s*[\w.\[\]]*shelf\s*,")),
    ("cradle slot write", re.compile(r"slots\s*\[[^\]]+\]\s*=\s*\{")),
    ("literal-uid egg", re.compile(r"\{\s*eggUid\s*=\s*\"")),
    ("shelf assign", re.compile(r"\bshelf\s*\[[^\]]+\]\s*=\s*\{")),
]


def classify_egg_site(r, fn, body):
    if r == "src/server/Fixtures.luau":
        return "fixture data (Studio-only saves)", "INFO"
    if r.startswith("src/server/") or r.startswith("src/shared/"):
        low = fn.lower()
        if fn.endswith("newProfile"):
            return "starter (new profile)", "OK"
        if "buyegg" in low or "purchase" in low:
            return "purchase (BuyEgg)", "OK"
        if "devgrant" in low:
            return "Studio-only devGrant", "INFO"
        if fn.endswith("LoadCradle") and body and re.search(r"table\.remove\s*\(\s*profile\.shelf", body):
            return "move (shelf -> cradle, egg removed from the shelf)", "OK"
    return "OTHER: a free egg path", "FAIL"


def check_egg_sites():
    details, fails = [], 0
    for p in files("src/server", "src/shared"):
        r = rel(p)
        src = code_only(read(p))
        fns = top_functions(src)
        for label, pat in X1_PATTERNS:
            for m in pat.finditer(src):
                ln = line_of(src, m.start())
                fn = enclosing(fns, ln)
                body, _ = function_body(src, fn)
                cls, st = classify_egg_site(r, fn, body)
                if st == "FAIL":
                    fails += 1
                details.append(f"{st:4} {r}:{ln} {label} in {fn} -> {cls}")
        # starter_market grants in code (Eggs.luau defines the type; Fixtures are old saves)
        if r in ("src/shared/Eggs.luau", "src/server/Fixtures.luau"):
            continue
        for kind, text, ln, _s in lex(read(p)):
            if kind == "string" and "starter_market" in text:
                fn = enclosing(fns, ln)
                st = "INFO" if "migrat" in fn.lower() else "FAIL"
                if st == "FAIL":
                    fails += 1
                details.append(f"{st:4} {r}:{ln} \"starter_market\" in {fn} -> "
                               + ("migration (old saves)" if st == "INFO" else "old tutorial / wish payout remnant (never granted again)"))
    buy = "BuyEgg" in rules_actions()
    if not buy:
        details.insert(0, "PENDING BuyEgg is not in Rules.ACTIONS yet (E3)")
    report("X1", "FAIL" if fails else ("PENDING" if not buy else "PASS"),
           "no egg is created except new-profile starters and BuyEgg (file:line, classified)", details)


# X2 Mayor / VisitWave / visit wish remnants ------------------------------------------------------------------------------
# `visit` the wish kind only: kind = / kind == "visit", or "visit" inside a KINDS list (Visit = player visits stays)
X2_PAT = re.compile(r"\bMAYOR\b|\bmayor\w*|\bMayor\w*|\bVisitWave\b|\bvisitWave\b|\bvisitsAt\b|"
                    r"kind\s*==?\s*\"visit\"|KINDS[^\n]*\"visit\"")


def check_mayor():
    details, fails = [], 0
    for p in files("src", exclude_tests=False):
        r = rel(p)
        raw = read(p)
        src = code_only(raw)
        fns = top_functions(src)
        for m in X2_PAT.finditer(src):
            ln = line_of(src, m.start())
            fn = enclosing(fns, ln)
            if r.startswith("src/tests/"):
                st, why = "INFO", "test (should assert the removal)"
            elif r == "src/server/Fixtures.luau":
                st, why = "INFO", "old-save fixture"
            elif "migrat" in fn.lower():
                st, why = "INFO", "migration code"
            elif re.search(r"=\s*nil\b", src[src.rfind("\n", 0, m.start()) + 1:src.find("\n", m.end())]):
                st, why = "INFO", "removal guard (`= nil`)"
            elif re.match(r"kind\s*==", m.group(0)):
                st, why = "WARN", "reads the old kind (compatibility for unmigrated data; dead after migration)"
            elif m.group(0) == "visitsAt":
                st, why = "WARN", "visit-wish bookkeeping field (harmless in old saves; should not be read by new code)"
            else:
                st, why = "FAIL", "remnant"
                fails += 1
            details.append(f"{st:4} {r}:{ln} {m.group(0)} in {fn} -> {why}")
    # "visits" profile counter is an existing save key (kept); only the wish kind / VisitWave go
    warned = any(d.startswith("WARN") for d in details)
    report("X2", "FAIL" if fails else ("WARN" if warned else "PASS"),
           "no Mayor / VisitWave / visit-wish remnants in src/ (migration, fixtures and tests allow-listed)", details)


# X3 tuning numbers ---------------------------------------------------------------------------------------------------------
DISTINCT = {"30", "90", "180", "0.12", "0.2", "0.20", "0.25", "300", "999999", "14400", "2.8", "3600"}
ECON_WORDS = re.compile(r"\b(coins?|price\w*|shop\w*|income\w*|wallet|window\w*|stock|rewards?|offline|lifetime\w*|"
                        r"purchase\w*|buy\w*|tuning|cost)\b", re.I)
# timing / layout literals are never tuning numbers
NOT_TUNING = re.compile(r"task\.(delay|wait)\s*\(|TweenInfo|UDim2?|Vector[23]|Color3|\b(width|height|size|Size|Transparency|"
                        r"Thickness|TextSize|zIndex|ZIndex|Position)\b")
STRICT_FILES = {"src/shared/Economy.luau", "src/shared/Shop.luau", "src/client/ShopPanel.luau", "src/server/Leaderboard.luau"}
SKIP_FILES = {"src/shared/Tuning.luau", "src/server/Fixtures.luau"}
NUM = re.compile(r"(?<![\w.])(\d+\.\d+|\d+)(?![\w.])")


def check_tuning():
    details, fails, warns = [], 0, 0
    if not exists("src/shared/Tuning.luau"):
        report("X3", "FAIL", "src/shared/Tuning.luau missing", [])
        return
    for p in files("src"):
        r = rel(p)
        if r in SKIP_FILES:
            continue
        src = code_no_strings(read(p))
        lines = src.split("\n")
        for i, line in enumerate(lines):
            hits = [m.group(1) for m in NUM.finditer(line) if m.group(1) in DISTINCT]
            if re.search(r"\b4\s*\*\s*3600\b", line):
                hits.append("4*3600")
            if not hits or NOT_TUNING.search(line):
                continue
            ctx = "\n".join(lines[max(0, i - 3):i + 4])
            if not ECON_WORDS.search(ctx):
                continue
            strict = r in STRICT_FILES
            st = "FAIL" if strict else "WARN"
            if strict:
                fails += 1
            else:
                warns += 1
            details.append(f"{st:4} {r}:{i + 1} literal {', '.join(hits)} near economy words: {line.strip()[:110]}")
    for r in ("src/shared/Economy.luau", "src/shared/Shop.luau"):  # ShopPanel shows server values: no Tuning needed
        if not exists(r):
            details.append(f"PENDING {r} not written yet")
            continue
        src = code_only(read(path(*r.split("/"))))
        if not re.search(r"\bTuning\b", src):
            fails += 1
            details.append(f"FAIL {r} never mentions Tuning (numbers must come from Tuning.luau)")
        else:
            details.append(f"OK   {r} reads Tuning")
    status = "FAIL" if fails else ("WARN" if warns else "PASS")
    report("X3", status, "tuning numbers only in src/shared/Tuning.luau (literal prices / rates outside it)", details)


# X4 Request actions --------------------------------------------------------------------------------------------------------
REQ_PATS = [
    re.compile(r"\b(?:State\s*\.\s*)?request\s*\(\s*\"(\w+)\""),
    re.compile(r":\s*InvokeServer\s*\(\s*\"(\w+)\""),
    re.compile(r"\bInvokeServer\s*\(\s*\w+\s*,\s*\"(\w+)\""),
]


def check_actions():
    actions = rules_actions()
    details, fails, used = [], 0, {}
    for p in files("src/client"):
        src = code_only(read(p))
        for pat in REQ_PATS:
            for m in pat.finditer(src):
                name = m.group(1)
                ln = line_of(src, m.start())
                used.setdefault(name, []).append(f"{rel(p)}:{ln}")
                if name not in actions:
                    fails += 1
                    details.append(f"FAIL {rel(p)}:{ln} Request action \"{name}\" is not in Rules.ACTIONS")
                if name == "BuyEgg":
                    call = src[m.start():m.start() + 300]
                    var = re.match(r"[^(]*\(\s*\"BuyEgg\"\s*,\s*(\w+)\s*[,)]", call)
                    if var:  # payload built in a local just before the call
                        defs = list(re.finditer(r"local\s+" + var.group(1) + r"\s*=\s*\{[^\n]*", src[:m.start()]))
                        if defs:
                            call = defs[-1].group(0)
                    for key in ("family", "price", "nonce"):
                        if not re.search(r"\b" + key + r"\s*=", call):
                            details.append(f"WARN {rel(p)}:{ln} BuyEgg payload: no `{key} =` in the call (may be built elsewhere)")
    details.insert(0, "info client sends: " + (", ".join(sorted(used)) or "(none found)"))
    details.insert(1, "info Rules.ACTIONS: " + ", ".join(sorted(actions)))
    pending = False
    if "BuyEgg" not in actions:
        details.append("PENDING BuyEgg not in Rules.ACTIONS yet (E3)")
        pending = True
    if "BuyEgg" not in used:
        details.append("PENDING the client never sends BuyEgg yet (E4 ShopPanel)")
        pending = True
    if "VisitWave" in actions:
        fails += 1
        details.append("FAIL VisitWave is still in Rules.ACTIONS")
    if not actions:
        fails += 1
        details.append("FAIL could not read Rules.ACTIONS")
    report("X4", "FAIL" if fails else ("PENDING" if pending else "PASS"),
           "client Request actions exist in Rules.ACTIONS; BuyEgg present (price, nonce); VisitWave gone", details)


# X5 money / services -------------------------------------------------------------------------------------------------------
X5_FAIL = re.compile(r"\bMarketplaceService\b|PromptPurchase|PromptProductPurchase|PromptGamePass\w*|ProcessReceipt|"
                     r"UserOwnsGamePassAsync|DeveloperProduct\w*|\bRobux\b|GetOrderedDataStore|OrderedDataStore|"
                     r"\bMessagingService\b|\bMemoryStoreService\b|\b(RequestAsync|HttpGet|HttpPost|HttpGetAsync|HttpPostAsync)\b|"
                     r"HttpService\s*:\s*(GetAsync|PostAsync)")
X5_DS = re.compile(r"\bDataStoreService\b|:\s*GetDataStore\s*\(|:\s*(GetAsync|SetAsync|UpdateAsync|IncrementAsync)\s*\(")


def check_money():
    details = []
    for p in luau_files("src", "studio"):
        r = rel(p)
        src = code_only(read(p))
        qa_file = r.startswith("studio/QA_")  # QA recipes name the forbidden words in their own checks
        for m in X5_FAIL.finditer(src):
            if qa_file and m.group(0) == "Robux":
                continue
            details.append(f"FAIL {r}:{line_of(src, m.start())} {m.group(0)}")
        if r != "src/server/Store.luau":
            for m in X5_DS.finditer(src):
                details.append(f"FAIL {r}:{line_of(src, m.start())} DataStore use outside Store.luau: {m.group(0)}")
        # player-facing "Robux" in strings too
        for kind, text, ln, _s in ([] if qa_file else lex(read(p))):
            if kind == "string" and re.search(r"robux", text, re.I):
                details.append(f"FAIL {r}:{ln} string mentions Robux: {text[:80]}")
    report("X5", "FAIL" if details else "PASS",
           "no Robux / Marketplace / products / passes / HTTP / OrderedDataStore / MessagingService / MemoryStore; "
           "DataStore only in Store.luau", details)


# X6 player-facing text -----------------------------------------------------------------------------------------------------
NAME_CALL = re.compile(r"(WaitForChild|FindFirstChild|FindFirstAncestor|GetAttribute|SetAttribute|FindFirstChildWhichIsA)\s*\(\s*$")


def check_text():
    details, fails = [], 0
    for p in files("src/client", "src/shared") + [path("src", "server", "Rules.luau")]:
        r = rel(p)
        raw = read(p)
        for kind, text, ln, start in lex(raw):
            if kind != "string":
                continue
            if re.search(r"mayor", text, re.I):
                before = raw[max(0, start - 40):start]
                internal = bool(NAME_CALL.search(before))
                fails += 1
                details.append(f"FAIL {r}:{ln} \"Mayor\" in a string literal"
                               + (" (instance/attribute name: the Mayor plot must be gone too)" if internal else "")
                               + f": {text[:90]}")
            if r == "src/shared/Wishes.luau" and re.search(r"\begg", text, re.I):
                details.append(f"WARN {r}:{ln} wish text mentions an egg (wishes pay coins now): {text[:90]}")
    # Hud / UI strings that promise an egg for a wish
    for p in files("src/client"):
        r = rel(p)
        for kind, text, ln, _s in lex(read(p)):
            if kind == "string" and re.search(r"\begg\b", text, re.I) and re.search(r"wish|claim|reward", text, re.I):
                details.append(f"WARN {r}:{ln} wish/claim text mentions an egg: {text[:90]}")
    rules = code_only(read(path("src", "server", "Rules.luau")))
    body, ln0 = function_body(rules, "handlers.ClaimWish")
    if body is None:
        details.append("WARN handlers.ClaimWish not found in Rules.luau")
    else:
        if re.search(r"table\.insert\s*\(\s*profile\.shelf", body):
            fails += 1
            details.append(f"FAIL src/server/Rules.luau:{ln0} ClaimWish still inserts an egg into the shelf")
        if not re.search(r"WISH_COIN_REWARD|\w*[Rr]eward\w*\s*\(", body):  # directly or through a reward helper
            fails += 1
            details.append(f"FAIL src/server/Rules.luau:{ln0} ClaimWish does not use Tuning.WISH_COIN_REWARD")
    ps, ln1 = function_body(rules, "Rules.publicState")
    if ps is not None:
        m = re.search(r"reward\s*=\s*([^\n]*)", ps)
        if m and ("familyEgg" in m.group(1) or "starter_market" in m.group(1)):
            fails += 1
            details.append(f"FAIL src/server/Rules.luau:{ln1 + ps[:m.start()].count(chr(10))} publicState wish reward is an egg type: "
                           f"{m.group(1).strip()[:80]}")
        elif m and "coins" not in m.group(1):
            details.append(f"WARN src/server/Rules.luau publicState wish reward is not {{coins = n}}: {m.group(1).strip()[:80]}")
    report("X6", "FAIL" if fails else ("WARN" if details else "PASS"),
           "player-facing text: no \"Mayor\"; wishes pay coins, never eggs", details)


# X7 prompt range constants -------------------------------------------------------------------------------------------------
def check_prompts():
    details, fails = [], 0
    defs = []
    for p in files("src"):
        src = code_no_strings(read(p))
        # definitions only (not `Prompts.PROMPT_RANGE = CONFIG.PROMPT_RANGE` re-exports)
        for m in re.finditer(r"(?<![.\w])(PROMPT_RANGE|PROMPT_FADE\w*|FADE_RANGE|FADE_END)\s*=(?!=)", src):
            defs.append(f"{rel(p)}:{line_of(src, m.start())} {m.group(1)}")
        for m in re.finditer(r"MaxActivationDistance\s*=\s*([\d.]+)", src):
            if rel(p) != "src/client/Prompts.luau":
                details.append(f"WARN {rel(p)}:{line_of(src, m.start())} MaxActivationDistance literal {m.group(1)}")
    if not exists("src/client/Prompts.luau"):
        details.insert(0, "PENDING src/client/Prompts.luau not written yet (E4)")
        report("X7", "PENDING", "Prompts range constants defined once (PROMPT_RANGE = 16, fade 20)", details + [f"info def {d}" for d in defs])
        return
    names = {}
    for d in defs:
        names.setdefault(d.split()[-1], []).append(d)
    if "PROMPT_RANGE" not in names:
        fails += 1
        details.append("FAIL PROMPT_RANGE is not defined anywhere")
    for nm, where in names.items():
        if len(where) > 1:
            fails += 1
            details.append(f"FAIL {nm} defined {len(where)} times: {'; '.join(where)}")
        else:
            details.append(f"OK   {nm} defined once: {where[0]}")
    # literal 16 / 20 near "prompt"/"range"/"distance" in client files other than Prompts.luau
    for p in files("src/client"):
        r = rel(p)
        if r == "src/client/Prompts.luau":
            continue
        lines = code_no_strings(read(p)).split("\n")
        for i, line in enumerate(lines):
            if re.search(r"(?<![\w.])(16|20)(?![\w.])", line) and re.search(r"(?<![A-Za-z])(prompt|range|distance)", line, re.I):
                details.append(f"WARN {r}:{i + 1} literal 16/20 near prompt/range/distance: {line.strip()[:100]}")
    report("X7", "FAIL" if fails else ("WARN" if any(d.startswith("WARN") for d in details) else "PASS"),
           "Prompts range constants defined once (PROMPT_RANGE = 16, fade 20)", details)


# X8 starters + migration ---------------------------------------------------------------------------------------------------
def check_starters():
    details, fails, pending = [], 0, False
    rules = code_only(read(path("src", "server", "Rules.luau")))
    body, ln = function_body(rules, "Rules.newProfile")
    if body is None:
        report("X8", "FAIL", "Rules.newProfile not found", [])
        return
    eggs = re.findall(r"eggType\s*=\s*\"(\w+)\"", body)
    details.append(f"info newProfile eggs (src/server/Rules.luau:{ln}): {eggs}")
    if sorted(eggs) != ["starter_cozy", "starter_sprout"]:
        fails += 1
        details.append("FAIL newProfile must create exactly starter_cozy + starter_sprout")
    if re.search(r"shelf\s*=\s*\{\s*\{", body):
        fails += 1
        details.append("FAIL newProfile puts an egg on the shelf")
    for key in ("starterGranted", "coins", "lifetimeCoins", "incomeAt", "shop"):
        if not re.search(r"\b" + key + r"\s*=", body):
            pending = True
            details.append(f"PENDING newProfile has no `{key} =` yet (E3)")
    mig, mln = function_body(rules, "Rules.migrate")
    if mig is None:
        fails += 1
        details.append("FAIL Rules.migrate not found")
    else:
        for key in ("starterGranted", "coins", "lifetimeCoins", "incomeAt", "shop"):
            if not re.search(r"\b" + key + r"\b", mig):
                pending = True
                details.append(f"PENDING Rules.migrate (src/server/Rules.luau:{mln}) does not fill `{key}` yet (E3)")
        if re.search(r"starterGranted\s*=\s*false", mig):
            fails += 1
            details.append("FAIL Rules.migrate sets starterGranted = false (old saves would get starters again)")
        if re.search(r"table\.insert\s*\(\s*profile\.shelf|slots\s*\[[^\]]+\]\s*=\s*\{", mig):
            fails += 1
            details.append("FAIL Rules.migrate creates an egg")
    report("X8", "FAIL" if fails else ("PENDING" if pending else "PASS"),
           "new profile = exactly two starters; migration never re-issues them", details)


# X9 tutorial steps, cityScore, joy.total reads -----------------------------------------------------------------------------
CONTRACT_STEPS = ["hatch_cottage", "place_cottage", "hatch_tree", "place_tree", "earn_coins", "buy_egg", "warm_egg", "done"]
NEW_FILES = ["src/shared/Economy.luau", "src/shared/Shop.luau", "src/client/ShopPanel.luau", "src/client/Prompts.luau",
             "src/client/Boards.luau", "src/server/Leaderboard.luau"]


def check_steps():
    details, fails, pending = [], 0, False
    rules = code_only(read(path("src", "server", "Rules.luau")))
    m = re.search(r"local\s+TUTORIAL_STEPS\s*=\s*\{(.*?)\}", rules, re.S)
    steps = re.findall(r"\"(\w+)\"", m.group(1)) if m else []
    details.append(f"info Rules TUTORIAL_STEPS: {steps}")
    if steps != CONTRACT_STEPS:
        pending = True
        details.append(f"PENDING steps differ from the contract {CONTRACT_STEPS} (E3)")
    if not re.search(r"function\s+Rules\.cityScore\s*\(", rules):
        pending = True
        details.append("PENDING Rules.cityScore(profile) not defined yet (E3)")
    for r in NEW_FILES:
        if not exists(r):
            details.append(f"PENDING {r} not written yet")
            pending = True
            continue
        src = code_only(read(path(*r.split("/"))))
        # Joy.compute(...) for STARS is fine (income star bonus); reading the TOTAL score is not
        for mm in re.finditer(r"\bjoy\s*\.\s*total\b|Joy\s*\.\s*compute\s*\([^)]*\)\s*\.\s*total", src):
            fails += 1
            details.append(f"FAIL {r}:{line_of(src, mm.start())} reads {mm.group(0)} (use Rules.cityScore / the published score)")
    report("X9", "FAIL" if fails else ("PENDING" if pending else "PASS"),
           "tutorial steps = contract; Rules.cityScore exists; new files do not read joy.total", details)


def main():
    out_path = None
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    for fn in (check_egg_sites, check_mayor, check_tuning, check_actions, check_money, check_text, check_prompts,
               check_starters, check_steps):
        try:
            fn()
        except Exception as e:  # a crashed check is a failed check
            report(fn.__name__, "FAIL", "check crashed", [repr(e)])
    present = [f for f in ["src/shared/Tuning.luau"] + NEW_FILES if exists(f)]
    lines = ["qa_economy (Hatch a City, economy pass E6)  repo " + REPO.replace("\\", "/"),
             "economy files present: " + (", ".join(present) or "(none)"), ""]
    for cid, status, title, details in results:
        lines.append(f"[{status}] {cid} {title}")
        for d in details:
            lines.append("    " + d)
    counts = {s: sum(1 for r in results if r[1] == s) for s in ("PASS", "WARN", "PENDING", "FAIL")}
    lines.append("")
    lines.append(f"summary: {counts['PASS']} pass, {counts['WARN']} warn, {counts['PENDING']} pending, {counts['FAIL']} fail")
    text = "\n".join(lines)
    print(text)
    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
