"""Static QA checks for the egg pass (W5). Runs now (files only) and again after integration.

Usage:  python tools/qa_static.py            (text report; exit 1 when any check FAILs)
        python tools/qa_static.py --out FILE (also write the report to FILE)

Checks (docs/QA_EGG_PASS.md section "Static checks"):
  S1  every Fx.play / Sfx.play name used in src/client is in the contract list (docs/EGG_PASS.md); Fx.luau / Sfx.luau exist
  S2  no TextBox in src/ or studio/ (code, comments excluded)
  S3  no MarketplaceService; no HttpService web requests; DataStoreService only in src/server/Store.luau
  S4  no `while true do` in src/client without a wait / yield in its body
  S5  no whole-word "Joy" in string literals of src/client + src/shared (player-facing text -> "City Charm"),
      except literals that are clearly internal names (module / child lookups)
  S6  every Request action name the client sends exists in Rules.ACTIONS
  S7  debug tools are guarded (Studio, or the private playtest place for admins): Game.debug and the hooks sit inside an
      `if ...IsStudio()` block, and every Game.debug command re-checks IsStudio in its own body
Only reads files. Never edits anything.
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FX_NAMES = {
    "egg_ready_pulse", "cradle_wake", "crack_light", "hatch_pop", "building_land",
    "rarity_ring", "star_pop", "wish_claim", "maple_lane",
    # themes pass (T7 signatures): the shared names; per-building effects are signature_<name> from SignatureData
    "signature_mythic", "signature_celestial",
}
SFX_NAMES = FX_NAMES | {"chime_common", "chime_uncommon", "flourish_rare", "ui_tap", "signature_glint", "signature_thump"}
# per-building signature effects live only in Fx (Signature picks them through Fx.has)
FX_NAMES = FX_NAMES | {
    "signature_mill_unfold", "signature_depot_lanterns", "signature_lodge_stack", "signature_observatory_open",
    "signature_lofts_lightup", "signature_market_unfold", "signature_tower_rise", "signature_spire_bloom",
}
# Suburban pass (docs/SUBURBAN_PASS.md section 3, docs/VFX_NOTES.md sections 1 and 4; worker 10): placement effects, the
# shop pedestal idle (Fx.idle) and the Lantern Hill Estate signature. Sfx has place_settle and place_first (one cue,
# opts.rarity) plus the _common / _rare / _legendary variants; Uncommon / Mythic / Celestial map onto those inside Sfx.
PLACE_FIRST = {"place_first_" + r for r in ("common", "uncommon", "rare", "legendary", "mythic", "celestial")}
FX_NAMES = FX_NAMES | {"place_settle", "shop_egg_idle", "signature_estate_lights"} | PLACE_FIRST
# M10 (A06 hatch rework): the Legendary presentation light (Fx) and A07's hatch_v1 cues called by HatchSequence (Sfx)
FX_NAMES = FX_NAMES | {"rim_light"}
SFX_NAMES = SFX_NAMES | {"hatch_tap_1", "hatch_tap_2", "hatch_tap_3", "hatch_reveal_common", "hatch_buildup_legendary",
                         "hatch_sting_legendary"}
SFX_NAMES = SFX_NAMES | {"place_settle", "place_first"} | PLACE_FIRST


def rel(p):
    return os.path.relpath(p, REPO).replace("\\", "/")


def luau_files(*dirs):
    out = []
    for d in dirs:
        root = os.path.join(REPO, d)
        for dp, _dn, fns in os.walk(root):
            for fn in sorted(fns):
                if fn.endswith(".luau") or fn.endswith(".lua"):
                    out.append(os.path.join(dp, fn))
    return sorted(out)


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


# --- a small Luau lexer: splits source into code / comment / string tokens ------------------------------------
def lex(src):
    """Yields (kind, text, line, start) with kind in {"code", "comment", "string"}. Strings include their quotes.
    Interpolated `...` strings: the {expr} parts are reported as code, the literal parts as one string token."""
    i, n, line = 0, len(src), 1
    code_start, code_line = 0, 1
    toks = []

    def flush(upto):
        nonlocal code_start, code_line
        if upto > code_start:
            toks.append(("code", src[code_start:upto], code_line, code_start))

    def long_bracket(at):
        m = re.match(r"\[(=*)\[", src[at:])
        if not m:
            return None
        close = "]" + m.group(1) + "]"
        end = src.find(close, at + len(m.group(0)))
        return (len(src) if end < 0 else end + len(close))

    while i < n:
        c = src[i]
        if c == "-" and src.startswith("--", i):
            flush(i)
            lb = long_bracket(i + 2)
            end = lb if lb else (src.find("\n", i) if src.find("\n", i) >= 0 else n)
            toks.append(("comment", src[i:end], line, i))
            line += src.count("\n", i, end)
            i = end
            code_start, code_line = i, line
            continue
        if c == "[" and re.match(r"\[=*\[", src[i:]):
            flush(i)
            end = long_bracket(i)
            toks.append(("string", src[i:end], line, i))
            line += src.count("\n", i, end)
            i = end
            code_start, code_line = i, line
            continue
        if c in "\"'":
            flush(i)
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            end = min(j + 1, n)
            toks.append(("string", src[i:end], line, i))
            i = end
            code_start, code_line = i, line
            continue
        if c == "`":
            flush(i)
            j, depth, buf_start, parts = i + 1, 0, i, []
            text = []
            while j < n:
                ch = src[j]
                if depth == 0:
                    if ch == "\\":
                        text.append(src[j:j + 2])
                        j += 2
                        continue
                    if ch == "`":
                        j += 1
                        break
                    if ch == "{":
                        depth = 1
                        text.append(" ")  # placeholder where an expression sits
                        expr_start = j + 1
                        j += 1
                        continue
                    if ch == "\n":
                        line += 1
                    text.append(ch)
                    j += 1
                else:
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            for t in lex(src[expr_start:j]):  # strings inside {expr} are real literals too
                                toks.append((t[0], t[1], line, expr_start + t[3]))
                    j += 1
            toks.append(("string", "`" + "".join(text) + "`", line, i))
            i = j
            code_start, code_line = i, line
            continue
        if c == "\n":
            line += 1
        i += 1
    flush(n)
    return toks


def code_only(src):
    """Source with comments blanked (strings kept), line structure preserved."""
    out = []
    for kind, text, _line, _s in lex(src):
        if kind == "comment":
            out.append(re.sub(r"[^\n]", " ", text))
        else:
            out.append(text)
    return "".join(out)


def line_of(src, pos):
    return src.count("\n", 0, pos) + 1


results = []  # (id, status, title, details[])


def report(cid, status, title, details=None):
    results.append((cid, status, title, details or []))


# S1 Fx / Sfx names -----------------------------------------------------------------------------------------------
# call shapes seen in src/client: Fx.play("x", ...), call("Fx", "play", "x", ...) (HatchSequence), and the guarded
# local wrappers fx("x", ...) / sfx("x", ...) (Hud). Definitions (`function Fx.play(`) are skipped.
FX_CALLS = [
    (re.compile(r"\b(Fx|Sfx)\s*\.\s*play\s*\(\s*([^,)]*)"), None),
    (re.compile(r"\bcall\s*\(\s*\"(Fx|Sfx)\"\s*,\s*\"play\"\s*,\s*([^,)]*)"), None),
    (re.compile(r"(?<![\w.:])(fx|sfx)\s*\(\s*([^,)]*)"), {"fx": "Fx", "sfx": "Sfx"}),
    # Suburban pass wrappers: Placement playFx("x", ...), World fxCall("Fx" | "Sfx", "x", ...), Boards fxCall("idle", key, "x")
    (re.compile(r"(?<![\w.:])(playFx)\s*\(\s*(\"[^,)]*)"), {"playFx": "Fx"}),  # string first arg only (Signature has its own playFx(rec, stage))
    (re.compile(r"(?<![\w.:])fxCall\s*\(\s*\"(Fx|Sfx)\"\s*,\s*([^,)]*)"), None),
    (re.compile(r"(?<![\w.:])fxCall\s*\(\s*\"(idle)\"\s*,\s*[^,]*,\s*([^,)]*)"), {"idle": "Fx"}),
]


def check_fx():
    details, bad, dynamic, used = [], 0, 0, {"Fx": set(), "Sfx": set()}
    for p in luau_files("src/client"):
        if os.path.basename(p) in ("Fx.luau", "Sfx.luau"):
            continue
        src = code_only(read(p))
        for pat, alias in FX_CALLS:
            for m in pat.finditer(src):
                mod = alias[m.group(1)] if alias else m.group(1)
                arg = m.group(2).strip()
                ln = line_of(src, m.start())
                if re.search(r"function\s+$", src[max(0, m.start() - 12):m.start()]):
                    continue  # a definition (function Fx.play / local function fx), not a call
                lit = re.fullmatch(r"([\"'])([^\"']*)\1", arg)
                if not lit:
                    dynamic += 1
                    details.append(f"WARN {rel(p)}:{ln} {mod} name not a literal ({arg[:50]}): check by hand")
                    continue
                name = lit.group(2)
                used[mod].add(name)
                allowed = FX_NAMES if mod == "Fx" else SFX_NAMES
                if name not in allowed:
                    bad += 1
                    details.append(f"FAIL {rel(p)}:{ln} {mod} name \"{name}\" not in the contract list")
    details.insert(0, f"info Fx names used: {', '.join(sorted(used['Fx'])) or '(none)'}")
    details.insert(1, f"info Sfx names used: {', '.join(sorted(used['Sfx'])) or '(none)'}")
    missing = []
    for mod, names in (("Fx", FX_NAMES), ("Sfx", SFX_NAMES)):
        path = os.path.join(REPO, "src", "client", mod + ".luau")
        if not os.path.exists(path):
            missing.append(mod)
            details.append(f"FAIL src/client/{mod}.luau does not exist (W3 deliverable)")
            continue
        code = code_only(read(path))
        absent = sorted(n for n in names if not re.search(r"\b" + n + r"\b", code))
        if absent:
            details.append(f"WARN src/client/{mod}.luau does not mention contract name(s): {', '.join(absent)}")
            dynamic += 1
        if not re.search(r"function\s+" + mod + r"\._stats\b", code):
            details.append(f"WARN src/client/{mod}.luau has no {mod}._stats() (QA_BusyPlot reads it)")
            dynamic += 1
    status = "FAIL" if bad or missing else ("WARN" if dynamic else "PASS")
    report("S1", status, "Fx/Sfx names used in src/client are in the contract list; Fx.luau + Sfx.luau exist and cover it", details)


# S2 TextBox ---------------------------------------------------------------------------------------------------------
def check_textbox():
    details = []
    for p in luau_files("src", "studio"):
        # studio/QA_*.luau are detectors: they name the class only to find and forbid it (IsA("TextBox") / report text)
        if re.match(r"QA_.*\.luau$", os.path.basename(p)):
            continue
        # the owner's playtest console (2026-11-18): one text box, created only in Studio (S7 guards the hook block)
        if os.path.basename(p) == "PlaytestConsole.luau":
            continue
        src = code_only(read(p))
        for m in re.finditer(r"\bTextBox\b", src):
            details.append(f"FAIL {rel(p)}:{line_of(src, m.start())} TextBox")
    report("S2", "FAIL" if details else "PASS", "no TextBox in src/ or studio/ (code)", details)


# S3 purchases / web requests / DataStores --------------------------------------------------------------------------
def check_services():
    details = []
    for p in luau_files("src", "studio"):
        r = rel(p)
        src = code_only(read(p))
        for m in re.finditer(r"\bMarketplaceService\b|PromptPurchase|PromptProductPurchase|PromptGamePass", src):
            details.append(f"FAIL {r}:{line_of(src, m.start())} {m.group(0)}")
        for m in re.finditer(r"\b(RequestAsync|HttpGet|HttpPost|HttpGetAsync|HttpPostAsync)\b|HttpService\s*:\s*(GetAsync|PostAsync)", src):
            details.append(f"FAIL {r}:{line_of(src, m.start())} HTTP request {m.group(0)}")
        if r != "src/server/Store.luau":
            for m in re.finditer(r"\bDataStoreService\b|:\s*GetDataStore\s*\(|:\s*(GetAsync|SetAsync|UpdateAsync)\s*\(", src):
                details.append(f"FAIL {r}:{line_of(src, m.start())} DataStore use outside Store.luau: {m.group(0)}")
    report("S3", "FAIL" if details else "PASS",
           "no MarketplaceService, no HttpService web requests, DataStoreService only in src/server/Store.luau", details)


# S4 while true without a wait (client) -------------------------------------------------------------------------------
YIELD = re.compile(r"\b(task\.wait|wait|task\.delay)\s*\(|:\s*Wait\s*\(|\bcoroutine\.yield\s*\(|:\s*InvokeServer\s*\(|\bWaitForChild\s*\(")


def check_loops():
    details = []
    for p in luau_files("src/client"):
        src = code_only(read(p))
        lines = src.split("\n")
        for idx, ln in enumerate(lines):
            if not re.search(r"\bwhile\s+true\s+do\b", ln):
                continue
            indent = len(ln) - len(ln.lstrip())
            body = []
            rest = ln.split("do", 1)[1] if "do" in ln else ""
            body.append(rest)
            for nxt in lines[idx + 1:]:
                if nxt.strip() == "":
                    continue
                ind = len(nxt) - len(nxt.lstrip())
                if ind <= indent:
                    break
                body.append(nxt)
            if not YIELD.search("\n".join(body)):
                details.append(f"FAIL {rel(p)}:{idx + 1} while true do without a wait/yield in its body")
    report("S4", "FAIL" if details else "PASS", "no `while true do` without a wait in src/client", details)


# S5 leftover player-facing "Joy" ------------------------------------------------------------------------------------
INTERNAL_CALL = re.compile(r"(WaitForChild|FindFirstChild|FindFirstChildOfClass|FindFirstAncestor|GetAttribute|SetAttribute|GetService|require)\s*\(\s*$")


def check_joy():
    details, internal = [], 0
    for p in luau_files("src/client", "src/shared"):
        raw = read(p)
        toks = lex(raw)
        for k, (kind, text, line, _start) in enumerate(toks):
            if kind != "string" or not re.search(r"\bJoy\b", text):
                continue
            prev = toks[k - 1][1] if k > 0 and toks[k - 1][0] == "code" else ""
            if INTERNAL_CALL.search(prev) or re.search(r"\.\s*$", prev):
                internal += 1
                details.append(f"info {rel(p)}:{line} internal name, ignored: {text[:60]}")
                continue
            details.append(f"FAIL {rel(p)}:{line} {text[:80]}")
    fails = [d for d in details if d.startswith("FAIL")]
    report("S5", "FAIL" if fails else "PASS",
           f"no whole-word \"Joy\" in string literals of src/client + src/shared ({internal} internal-name literal(s) ignored)",
           details)


# S6 client Request actions exist ------------------------------------------------------------------------------------
def rules_actions():
    src = read(os.path.join(REPO, "src", "server", "Rules.luau"))
    m = re.search(r"local\s+ACTIONS\s*=\s*\{(.*?)\}", src, re.S)
    return set(re.findall(r"\"(\w+)\"", m.group(1))) if m else set()


def check_actions():
    actions = rules_actions()
    details, used = [], set()
    pats = [
        re.compile(r"\b(?:State\s*\.\s*)?request\s*\(\s*\"(\w+)\""),
        re.compile(r":\s*InvokeServer\s*\(\s*\"(\w+)\""),
        re.compile(r"\bInvokeServer\s*\(\s*\w+\s*,\s*\"(\w+)\""),
    ]
    for p in luau_files("src/client"):
        src = code_only(read(p))
        for pat in pats:
            for m in pat.finditer(src):
                name = m.group(1)
                used.add(name)
                if name not in actions:
                    details.append(f"FAIL {rel(p)}:{line_of(src, m.start())} Request action \"{name}\" is not in Rules.ACTIONS")
    details.insert(0, f"info client sends: {', '.join(sorted(used)) or '(none found)'}")
    details.insert(1, f"info Rules.ACTIONS: {', '.join(sorted(actions))}")
    if not actions:
        details.append("FAIL could not read Rules.ACTIONS")
    fails = [d for d in details if d.startswith("FAIL")]
    report("S6", "FAIL" if fails else "PASS", "every Request action the client sends exists in Rules.ACTIONS", details)


# S7 Studio guards ----------------------------------------------------------------------------------------------------
def enclosing_studio_guard(lines, idx):
    """True if some enclosing block (a previous line with smaller indentation) is an `if ... IsStudio()` line."""
    ind = len(lines[idx]) - len(lines[idx].lstrip())
    for j in range(idx - 1, -1, -1):
        s = lines[j]
        if not s.strip():
            continue
        jind = len(s) - len(s.lstrip())
        if jind < ind:
            # owner, 2026-11-18: Playtest.devPlace() = Studio or the private playtest place (checked below)
            if re.search(r"\bif\b.*(IsStudio|devPlace)\s*\(\s*\)", s):
                return True
            ind = jind
            if jind == 0:
                return False
    return False


def check_guards():
    details = []
    files = luau_files("src")
    for p in files:
        r = rel(p)
        src = code_only(read(p))
        lines = src.split("\n")
        for idx, ln in enumerate(lines):
            hook = re.search(r"Name\s*=\s*\"(HAC_Debug|HAC_ClientDebug)\"", ln)
            dbg = re.match(r"\s*Game\.debug\s*=", ln)
            if hook or dbg:
                what = hook.group(1) if hook else "Game.debug"
                if enclosing_studio_guard(lines, idx):
                    details.append(f"ok   {r}:{idx + 1} {what} created inside an IsStudio() block")
                else:
                    details.append(f"FAIL {r}:{idx + 1} {what} created outside an IsStudio() block")
    # every Game.debug command re-checks IsStudio in its own body
    gp = os.path.join(REPO, "src", "server", "Game.luau")
    src = code_only(read(gp))
    m = re.search(r"Game\.debug\s*=\s*\{", src)
    if not m:
        details.append("FAIL src/server/Game.luau: Game.debug table not found")
    else:
        lines = src[m.end():].split("\n")
        base = line_of(src, m.end())
        cmd, body, cmd_line = None, [], 0

        def close():
            if cmd is None:
                return
            text = "\n".join(body)
            if re.search(r"IsStudio\s*\(|studioOnly\s*\(", text):
                details.append(f"ok   src/server/Game.luau:{cmd_line} debug.{cmd} re-checks IsStudio")
            else:
                details.append(f"FAIL src/server/Game.luau:{cmd_line} debug.{cmd} has no IsStudio re-check")

        for k, ln in enumerate(lines):
            if re.match(r"\t\}\s*$", ln):  # end of the Game.debug table (one tab in)
                break
            fm = re.match(r"\t\t(\w+)\s*=\s*function\b", ln)
            if fm:
                close()
                cmd, body, cmd_line = fm.group(1), [], base + k
                continue
            body.append(ln)
        close()
        if "studioOnly" in src and not re.search(r"local function studioOnly\(\)[^\n]*\n\s*return Playtest\.devPlace\(\)", src):
            details.append("FAIL src/server/Game.luau: studioOnly() is not `return Playtest.devPlace()`")
    for name, pat in (("Clock.setOffset", r"function Clock\.setOffset"), ("Profiles.wipe", r"function Profiles\.wipe"),
                      ("Profiles.loadSaved", r"function Profiles\.loadSaved")):
        fpath = os.path.join(REPO, "src", "server", name.split(".")[0] + ".luau")
        s = code_only(read(fpath))
        mm = re.search(pat + r".*?\nend", s, re.S)
        if not mm:
            details.append(f"WARN {name} not found")
        elif "IsStudio" in mm.group(0) or "Playtest.devPlace()" in mm.group(0):
            details.append(f"ok   {name} refuses outside Studio / the playtest place")
        else:
            details.append(f"FAIL {name} has no IsStudio / Playtest.devPlace check")
    # owner, 2026-11-18 ("Yes, for me only"): the tools may also run on the private playtest place, for admins only.
    # The one rule lives in src/shared/Playtest.luau; the console remote must check Console.allowed first; the admin
    # list must stay in the server module.
    pt = code_only(read(os.path.join(REPO, "src", "shared", "Playtest.luau")))
    if "return RunService:IsStudio() or (Tuning.PLAYTEST_PLACE_ID ~= 0 and game.PlaceId == Tuning.PLAYTEST_PLACE_ID)" in pt:
        details.append("ok   Playtest.devPlace = Studio or the playtest place")
    else:
        details.append("FAIL src/shared/Playtest.luau: devPlace() is not `IsStudio() or the playtest place`")
    main = code_only(read(os.path.join(REPO, "src", "server", "Main.server.luau")))
    if re.search(r"OnServerInvoke = function\(player: Player, line: any\): any\s*if not Console\.allowed\(player\) then\s*return", main):
        details.append("ok   the console remote refuses players who are not allowed")
    else:
        details.append("FAIL src/server/Main.server.luau: the console remote does not check Console.allowed first")
    for f in luau_files("src"):
        if "ADMINS" in code_only(read(f)) and os.path.basename(f) != "Console.luau":
            details.append(f"FAIL {rel(f)}: an admin list outside src/server/Console.luau")
    fails = [d for d in details if d.startswith("FAIL")]
    report("S7", "FAIL" if fails else "PASS", "debug tools guarded: Studio or the playtest place; every Game.debug command re-checks; console admins only", details)


# S8 reply codes -> player words (comfort M1, docs/COMFORT_BUILD.md R4) ------------------------------------------------
# The client word table (src/client/State.luau FRIENDLY) cannot be loaded by RulesSpec (State needs Remotes), so the
# sync lives here: every code the server sources can put in a Request reply must be in Rules.REPLY_CODES, every listed
# code must have words, the table has no entry for a code nobody sends, no entry is a bare "Try again", and the
# client's nonce action list matches Rules.NONCE_ACTIONS.
DEBUG_ONLY_CODES = {"bad_grant"}  # Rules.devGrant: only Game.debug.grant (Studio) answers it


def lua_strings(block):
    return re.findall(r"\"(\w+)\"", block)


def table_block(src, start_pat):
    m = re.search(start_pat, src)
    if not m:
        return None
    i, depth = m.end() - 1, 0  # at the opening brace
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i + 1:j]
    return None


def check_reply_words():
    details = []
    rules = code_only(read(os.path.join(REPO, "src", "server", "Rules.luau")))
    state = code_only(read(os.path.join(REPO, "src", "client", "State.luau")))
    listed_block = table_block(rules, r"Rules\.REPLY_CODES\s*=\s*\{")
    if listed_block is None:
        report("S8", "FAIL", "reply codes -> words", ["FAIL Rules.REPLY_CODES not found"])
        return
    listed = set(lua_strings(listed_block))
    # what the server sources can send
    sent = {}

    def add(code, where):
        if code not in DEBUG_ONLY_CODES:
            sent.setdefault(code, where)

    for pat in (r"\bfail\(\s*\"(\w+)\"", r"\bfail\(\s*\w+\s+or\s+\"(\w+)\"", r"\bposeFail\(\s*\"(\w+)\"",
                r"\bposeFail\(\s*\w+\s+or\s+\"(\w+)\"", r"\bfailShort\(\s*\"(\w+)\"", r"\berr\s*=\s*\"(\w+)\""):
        for m in re.finditer(pat, rules):
            add(m.group(1), f"Rules.luau:{line_of(rules, m.start())}")
    legacy = table_block(rules, r"local\s+LEGACY_ERR[^=]*=\s*\{")
    for v in re.findall(r"=\s*\"(\w+)\"", legacy or ""):
        add(v, "Rules.luau LEGACY_ERR")
    for mod, name in (("Shop", "Shop.ERRORS"), ("Land", "Land.ERRORS")):
        s = code_only(read(os.path.join(REPO, "src", "shared", mod + ".luau")))
        blk = table_block(s, re.escape(name) + r"\s*=\s*\{")
        if blk is None:
            details.append(f"FAIL {name} not found")
            continue
        for c in lua_strings(blk):
            add(c, name)
    for fn in ("Footprint.luau",):
        s = code_only(read(os.path.join(REPO, "src", "shared", fn)))
        for m in re.finditer(r"return\s+false\s*,\s*\"(\w+)\"", s):
            add(m.group(1), f"{fn}:{line_of(s, m.start())}")
    prof = code_only(read(os.path.join(REPO, "src", "server", "Profiles.luau")))
    for m in re.finditer(r"return\s+false\s*,\s*\"(\w+)\"", prof):
        add(m.group(1), f"Profiles.luau:{line_of(prof, m.start())}")
    game = code_only(read(os.path.join(REPO, "src", "server", "Game.luau")))
    hm = re.search(r"local function handle\(", game)
    he = re.search(r"function Game\.request\(", game)
    if not (hm and he):
        details.append("FAIL Game.luau handle() not found")
    else:
        body = game[hm.start():he.start()]
        for m in re.finditer(r"\berr\s*=\s*\"(\w+)\"", body):
            add(m.group(1), f"Game.luau:{line_of(game, hm.start() + m.start())}")
    unlisted = sorted(c for c in sent if c not in listed)
    for c in unlisted:
        details.append(f"FAIL code \"{c}\" ({sent[c]}) is not in Rules.REPLY_CODES")
    # the client words
    fblock = table_block(state, r"local\s+FRIENDLY\s*=\s*\{")
    cblock = table_block(state, r"State\.CLIENT_CODES\s*=\s*\{")
    if fblock is None or cblock is None:
        details.append("FAIL State.luau FRIENDLY / State.CLIENT_CODES not found")
    else:
        words = dict(re.findall(r"^\s*(\w+)\s*=\s*([^\n]+?),?\s*$", fblock, re.M))
        client = set(lua_strings(cblock))
        for c in sorted(listed | client):
            if c not in words:
                details.append(f"FAIL code \"{c}\" has no words in State.luau FRIENDLY")
        for c in sorted(words):
            if c not in listed and c not in client:
                details.append(f"FAIL State.luau FRIENDLY has \"{c}\", which no server code or State.CLIENT_CODES entry sends")
            if re.fullmatch(r"\"\s*Try again\.?\s*\"", words[c].strip()):
                details.append(f"FAIL State.luau FRIENDLY.{c} is a bare \"Try again\"")
        details.insert(0, f"info {len(listed)} server codes + {len(client)} client codes; {len(words)} word entries")
    # nonce actions in sync
    rn = table_block(rules, r"Rules\.NONCE_ACTIONS\s*=\s*\{")
    sn = table_block(state, r"State\.NONCE_ACTIONS\s*=\s*\{")
    ra = set(re.findall(r"(\w+)\s*=\s*true", rn or ""))
    sa = set(re.findall(r"(\w+)\s*=\s*true", sn or ""))
    if not ra or ra != sa:
        details.append(f"FAIL Rules.NONCE_ACTIONS {sorted(ra)} != State.NONCE_ACTIONS {sorted(sa)}")
    else:
        details.append(f"ok   nonce actions in sync: {', '.join(sorted(ra))}")
    fails = [d for d in details if d.startswith("FAIL")]
    report("S8", "FAIL" if fails else "PASS",
           "every server reply code is in Rules.REPLY_CODES and has player words in State.luau (no dead / bare \"Try again\" entries)",
           details)


def main():
    out_path = None
    if "--out" in sys.argv:
        out_path = sys.argv[sys.argv.index("--out") + 1]
    for fn in (check_fx, check_textbox, check_services, check_loops, check_joy, check_actions, check_guards, check_reply_words):
        try:
            fn()
        except Exception as e:  # a crashed check is a failed check
            report(fn.__name__, "FAIL", "check crashed", [repr(e)])
    lines = ["qa_static (Hatch a City, egg pass W5)  repo " + REPO.replace("\\", "/"), ""]
    for cid, status, title, details in results:
        lines.append(f"[{status}] {cid} {title}")
        for d in details:
            lines.append("    " + d)
    counts = {s: sum(1 for r in results if r[1] == s) for s in ("PASS", "WARN", "FAIL")}
    lines.append("")
    lines.append(f"summary: {counts['PASS']} pass, {counts['WARN']} warn, {counts['FAIL']} fail")
    text = "\n".join(lines)
    print(text)
    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
