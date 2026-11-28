"""Static QA checks for the Classic Suburban pass, assignment 12 (placement, saves, perf, regressions).
Runs now (files only) and again after integration. Only reads files; never edits anything.

Usage:  python tools/qa_placement.py              (text report; exit 1 when any check FAILs)
        python tools/qa_placement.py --out FILE   (also write the report to FILE)
        python tools/qa_placement.py --strict     (P1 GRID findings in src/ count as FAIL: use once grid option B is on)

Checks (docs/QA_PLACEMENT.md section 6):
  P1  literal 8 / 64 / 32 / 0..7 / "8x8" grid assumptions outside Config / Tuning (file:line, classified)
  P2  every Place / Move / Store request path in src/client reaches World.onPlaceReply after a successful reply
  P3  placement effects (place_settle, place_first*, Signature.play) are not triggered from load / render / state paths
  P4  no "finger-up places": no Place / Move request or Placement.confirm inside an input-ended / touch-ended handler
  P5  a viewport / orientation listener re-lays out each dialog: land dialog, Plot view, Build view, Inventory, shop panel,
      reveal card
  P6  rotation stays in integer quarter turns (Placement.rotate uses % 4; ghost pivot is rebuilt from the cell, not
      accumulated)
  P7  the client debug hooks the QA recipes call exist (placeInfo, placeAt, pickUp, cancelPlace, setViewport)
  P8  Fx reports a VFX mesh count with a cap of 12 in Fx._stats()
Statuses: PASS, FAIL, FINDING (needs a human read; not a failure), PENDING (the code it checks has not landed yet), WARN.
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRICT = "--strict" in sys.argv


def rel(p):
    return os.path.relpath(p, REPO).replace("\\", "/")


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def luau_files(*dirs):
    out = []
    for d in dirs:
        root = os.path.join(REPO, d)
        for dp, _dn, fns in os.walk(root):
            for fn in fns:
                if fn.endswith(".luau") or fn.endswith(".lua"):
                    out.append(os.path.join(dp, fn))
    return sorted(out)


# --- lexing: blank comments (always) and string contents (optional), keeping offsets and line structure -------------
def _long_bracket_end(src, at):
    m = re.match(r"\[(=*)\[", src[at:])
    if not m:
        return None
    close = "]" + m.group(1) + "]"
    end = src.find(close, at + len(m.group(0)))
    return len(src) if end < 0 else end + len(close)


def blank(src, strings=True):
    """Returns (code, string_spans). code = src with comments blanked (and string bodies blanked when strings=True);
    same length and newlines as src. string_spans = [(start, end)] of every string literal (quotes included).
    Interpolated `...{expr}...` strings: only the literal parts count as string; {expr} stays code."""
    out = list(src)
    spans = []
    i, n = 0, len(src)

    def wipe(a, b):
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        c = src[i]
        if c == "-" and src.startswith("--", i):
            lb = _long_bracket_end(src, i + 2)
            end = lb if lb else (src.find("\n", i) if src.find("\n", i) >= 0 else n)
            wipe(i, end)
            i = end
            continue
        if c == "[" and re.match(r"\[=*\[", src[i:]):
            end = _long_bracket_end(src, i)
            spans.append((i, end))
            if strings:
                wipe(i + 1, end - 1)
            i = end
            continue
        if c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            end = min(j + 1, n)
            spans.append((i, end))
            if strings:
                wipe(i + 1, end - 1)
            i = end
            continue
        if c == "`":
            j, depth, seg = i + 1, 0, i
            while j < n:
                ch = src[j]
                if depth == 0:
                    if ch == "\\":
                        j += 2
                        continue
                    if ch == "`":
                        j += 1
                        break
                    if ch == "{":
                        spans.append((seg, j))
                        if strings:
                            wipe(seg + 1, j)
                        depth = 1
                        j += 1
                        continue
                    j += 1
                else:
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            seg = j
                    j += 1
            spans.append((seg, j))
            if strings:
                wipe(seg + 1, max(seg + 1, j - 1))
            i = j
            continue
        i += 1
    return "".join(out), spans


def line_of(src, pos):
    return src.count("\n", 0, pos) + 1


def line_text(src, ln):
    lines = src.split("\n")
    return lines[ln - 1].strip() if 0 < ln <= len(lines) else ""


# --- blocks: a rough Luau block matcher on comment/string-blanked code ------------------------------------------------
KW = re.compile(r"\b(function|if|do|repeat|end|until|elseif)\b")


def _is_statement_if(code, pos):
    """`if` opens a block only as a statement (Luau also has if-then-else EXPRESSIONS, which have no `end`).
    Statement if: first token on its line, or right after `then` / `do` / `else` / `;`."""
    k = pos - 1
    while k >= 0 and code[k] in " \t":
        k -= 1
    if k < 0 or code[k] == "\n" or code[k] == ";":
        return True
    before = code[max(0, k - 5):k + 1]
    return bool(re.search(r"\b(then|do|else)$", before))


def block_end(code, start):
    """start = offset of an opener keyword (function / if / do / repeat). Returns the offset just after its `end` /
    `until` (or len(code) if unbalanced)."""
    depth = 0
    for m in KW.finditer(code, start):
        w = m.group(1)
        if w == "elseif":
            continue
        if w == "if" and not _is_statement_if(code, m.start()):
            continue
        if w in ("function", "if", "do", "repeat"):
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return m.end()
    return len(code)


def functions(code):
    """[(start, end, name)] for every `function` in code (name '' for anonymous)."""
    out = []
    for m in re.finditer(r"\bfunction\b", code):
        nm = re.match(r"\s*([A-Za-z_][\w.:]*)?\s*\(", code[m.end():])
        name = (nm.group(1) or "") if nm else ""
        if not name:
            # local name = function(...) / X.y = function(...)
            pre = code[max(0, m.start() - 80):m.start()]
            am = re.search(r"([A-Za-z_][\w.:]*)\s*=\s*$", pre)
            if am:
                name = am.group(1)
        out.append((m.start(), block_end(code, m.start()), name))
    return out


def enclosing(funcs, pos):
    """innermost (start, end, name) containing pos, or None."""
    best = None
    for f in funcs:
        if f[0] < pos < f[1] and (best is None or f[0] > best[0]):
            best = f
    return best


results = []  # (id, status, title, details[])


def report(cid, status, title, details=None):
    results.append((cid, status, title, details or []))


SRC_FILES = luau_files("src")
STUDIO_FILES = luau_files("studio")
CLIENT = os.path.join(REPO, "src", "client")


def client_file(name):
    p = os.path.join(CLIENT, name)
    return p if os.path.exists(p) else None


# ----------------------------------------------------------------------------------------------------------------------
# P1 grid literals
ALLOWED_GRID_FILES = {"src/shared/Config.luau", "src/shared/Tuning.luau"}
NUM = re.compile(r"(?<![\w.])(8|64|32)(?![\w.])")
RANGE = re.compile(r"\bfor\s+\w+\s*=\s*0\s*,\s*7\b|\b0\s*,\s*7\s*,\s*0\s*,\s*7\b|\{\s*7\s*,\s*7\s*\}|\{\s*0\s*,\s*7\s*\}|"
                   r"\{\s*7\s*,\s*0\s*\}|\b[xz]\w*\s*<=?\s*7\b|\b[xz]\w*\s*>=?\s*8\b|(?<![\w.])0\s*\.\.\s*7(?![\w.])")
NOT_GRID_CTX = re.compile(r"UDim2|fromOffset|fromScale|Color3|fromRGB|TextSize|Padding|CornerRadius|rotDeg|#\w+\s*<=|"
                          r"nonce|Thickness|ZIndex|ImageRect|Rect\.new|Vector2\.new|\bpx\b|font|Font|label\(|LineHeight")
# words that make a literal 8 / 32 / 64 on the same line a grid assumption (strong ones win over UI words)
GRID_STRONG = re.compile(r"\b(CELL|HALF)\b|CELL_STUDS|GRID_SIZE|cellTo|cellCFrame|localToCell|Cell[XZ]|[Ff]loor|\.plot\.|"
                         r"\b[xz][01]\b|\blx\b|\blz\b|[Bb]ounds")
GRID_WEAK = re.compile(r"\b(SIZE|N)\b|\b[Cc]ells?\b|\bplot\b|\bx\s*=\s*-?\d|\bz\s*=\s*-?\d")
# arithmetic shapes of the 8-stud cell maths: 8 * x, x * 8, (c + 0.5) * 8 - 32, CFrame.new(-32, ...), Floor 64 x 1 x 64
GRID_MATH = re.compile(r"\b8\s*\*\s*\(?[xzc]\w*|\b[xzc]\w*\)?\s*\*\s*8\b|\)\s*\*\s*8\s*-\s*32|CFrame\.new\(\s*-?32\s*,|"
                       r"/\s*8\s*\)|\b(64|32)\s*,\s*1\s*,\s*(64|32)\b|[-+]\s*32\s*\)\s*/\s*8")
TEXT_8x8 = re.compile(r"8\s*[x×]\s*8|64\s*cells")
# data tables whose numbers are weights / keyframes, never grid maths (skipped for the "review" class only)
DATA_FILES = {"src/shared/Eggs.luau", "src/shared/Buildings.luau", "src/client/SignatureData.luau",
              "src/client/HatchMotionData.luau", "src/shared/Shop.luau", "src/shared/Economy.luau"}


def classify(path_rel, line):
    strong = GRID_STRONG.search(line) or GRID_MATH.search(line)
    if NOT_GRID_CTX.search(line) and not strong:
        return "ui/other"
    if strong or GRID_WEAK.search(line):
        return "GRID"
    return "ui/other" if path_rel in DATA_FILES else "review"


p1_grid, p1_review, p1_range, p1_text = [], [], [], []
p1_ui = 0


def scan_p1(r, src, area, line0=0, tag=""):
    """Classify literals in src (a file, or a CLIENT_* snippet inside a [==[ ]==] string; line0 = its line offset)."""
    global p1_ui
    code, spans = blank(src, strings=True)
    seen_lines = set()
    for m in NUM.finditer(code):
        ln = line_of(code, m.start())
        if (ln, "n") in seen_lines:
            continue
        seen_lines.add((ln, "n"))
        cl = classify(r, line_text(code, ln))
        entry = f"{r}:{ln + line0} [{area}{tag}] {line_text(src, ln)[:150]}"
        if cl == "GRID":
            p1_grid.append((area, entry))
        elif cl == "review":
            p1_review.append((area, entry))
        else:
            p1_ui += 1
    for m in RANGE.finditer(code):
        ln = line_of(code, m.start())
        if (ln, "r") in seen_lines:
            continue
        seen_lines.add((ln, "r"))
        lt = line_text(src, ln)
        if re.search(r"Tuning|LAND|bounds\s*=\s*\{", lt) and area != "game":
            continue
        p1_range.append((area, f"{r}:{ln + line0} [{area}{tag}] {lt[:150]}"))
    for a, b in spans:
        s = src[a:b]
        if s.startswith("[") and area == "QA/studio" and b - a > 200:
            # a CLIENT_* snippet: its body is Luau code run on a client; scan it as code
            inner_start = src.index("[", a + 1) + 1
            scan_p1(r, src[inner_start:b], area, line0 + line_of(src, inner_start) - 1, " snippet")
            continue
        if TEXT_8x8.search(s):
            ln = line_of(src, a)
            p1_text.append((area, f"{r}:{ln + line0} [{area}{tag}] {line_text(src, ln)[:150]}"))


for path in SRC_FILES + STUDIO_FILES:
    r = rel(path)
    if r in ALLOWED_GRID_FILES:
        continue
    area = "spec" if r.startswith("src/tests/") else ("QA/studio" if r.startswith("studio/") else "game")
    scan_p1(r, read(path), area)

game_grid = [e for a, e in p1_grid if a == "game"]
detail = []
for title, lst in (("GRID (cell / stud maths with a literal 8, 32 or 64)", p1_grid),
                   ("RANGE (0..7 / 0, 7 / <= 7: the start 8x8 as a constant)", p1_range),
                   ("TEXT (\"8x8\" / \"64 cells\" in a string literal)", p1_text),
                   ("review (literal 8 / 32 / 64, context unclear)", p1_review)):
    detail.append(f"{title}: {len(lst)}")
    for area in ("game", "QA/studio", "spec"):
        sub = [e for a, e in lst if a == area]
        if sub:
            detail.append(f"  {area}: {len(sub)}")
            if title.startswith("review") and area != "game":
                continue  # counts only: unclear literals in QA / specs are listed when they matter (read with --verbose)
            if area == "spec" and "--verbose" not in sys.argv:
                detail.append("    (spec lines listed with --verbose; specs assert the start 8x8 on purpose until mode B)")
                continue
            detail.extend("    " + e for e in sub)
detail.append(f"ui/other literals ignored (UDim2, colours, nonce lengths, ...): {p1_ui}")
detail.append("Allowed: src/shared/Config.luau, src/shared/Tuning.luau. A GRID/RANGE line in game code breaks grid option B "
              "(6-stud cells) unless it is dead code or reads Config first; in studio/ it breaks that QA check in mode B.")
if STRICT and game_grid:
    report("P1", "FAIL", f"grid literals in game code ({len(game_grid)} GRID in src/, --strict)", detail)
else:
    report("P1", "FINDING" if (p1_grid or p1_range or p1_text) else "PASS",
           f"grid literal assumptions: {len(p1_grid)} GRID, {len(p1_range)} RANGE, {len(p1_text)} TEXT, {len(p1_review)} review "
           f"({len(game_grid)} GRID in game code)", detail)

# ----------------------------------------------------------------------------------------------------------------------
# P2 Place / Move / Store request paths -> World.onPlaceReply
REQ = re.compile(r"\bState\s*\.\s*request\s*\(\s*\"(Place|Move|Store)\"")
REQ_RAW = re.compile(r"InvokeServer\s*\([^)]*\"(Place|Move|Store)\"")
REQ_DYN = re.compile(r"\bState\s*\.\s*request\s*\(\s*([A-Za-z_][\w.]*)\s*,")
world_path = client_file("World.luau")
world_src = read(world_path) if world_path else ""
world_code, _ = blank(world_src)
hooked = bool(re.search(r"Placement\.onPlaced\s*=\s*function[\s\S]{0,300}?onPlaceReply", world_code))
has_route = "function World.onPlaceReply" in world_code
p2 = []
p2_fail, p2_warn = 0, 0
def views(src):
    """(structure, text): structure = comments AND string bodies blanked (for block matching); text = comments blanked,
    strings kept (for matching names like "Place"). Same offsets."""
    return blank(src, strings=True)[0], blank(src, strings=False)[0]


for path in luau_files("src/client"):
    src = read(path)
    struct, code = views(src)
    funcs = functions(struct)
    r = rel(path)
    sites = list(REQ.finditer(code)) + list(REQ_RAW.finditer(code))
    # State.request(job.action, ...) in a module that builds Place / Move payloads: a dynamic Place / Move path
    if re.search(r"\"(Place|Move)\"", code):
        sites += [m for m in REQ_DYN.finditer(code)]
    for m in sites:
        action = m.group(1) if m.re is not REQ_DYN else f"{m.group(1)} (dynamic Place/Move)"
        f = enclosing(funcs, m.start())
        body = code[m.end():f[1]] if f else code[m.end():m.end() + 2000]
        direct = "onPlaceReply" in body
        via_hook = bool(re.search(r"\bonPlaced\s*\(", body)) and hooked
        ok = direct or via_hook
        ln = line_of(code, m.start())
        how = "World.onPlaceReply direct" if direct else ("Placement.onPlaced -> World.onPlaceReply (World.start hook)" if via_hook else "NOT routed")
        st = "ok" if ok else ("WARN" if action == "Store" else "FAIL")
        if st == "FAIL":
            p2_fail += 1
        elif st == "WARN":
            p2_warn += 1
        p2.append(f"{st:4} {r}:{ln} {action} in {f[2] if f and f[2] else '?'}(): {how}")
p2.insert(0, f"World.onPlaceReply defined: {has_route}; World.start hooks Placement.onPlaced -> onPlaceReply: {hooked}")
p2.append("Store: the contract names place_settle for placements and moves only; a Store that is not routed is a WARN "
          "(an optimistic local pick-up/settle would need it).")
if not p2[1:]:
    report("P2", "PENDING", "no Place / Move / Store request found in src/client", p2)
elif p2_fail or not has_route:
    report("P2", "FAIL", f"Place / Move request paths not routed to World.onPlaceReply: {p2_fail}", p2)
else:
    report("P2", "WARN" if p2_warn else "PASS", f"{len(p2) - 2} request sites; Place/Move routed; Store not routed: {p2_warn}", p2)

# ----------------------------------------------------------------------------------------------------------------------
# P3 effects not triggered from load / render / state paths
EFFECT = re.compile(r"\"(place_settle|place_first\w*)\"|\bSignature\s*\.\s*play\s*\(|\bplaySettle\s*\(|\bplaceSettle\s*\(")
OK_FUNCS = re.compile(r"onPlaceReply|playSignature|confirm|onPlaced|[Ss]ettle|[Pp]lace[A-Z]\w*Fx|signatureDebugHook|"
                      r"maybeObserveSignature|^$|OnInvoke|preview|debug|Debug|onConfirm|optimistic|[Pp]laceFirst")
BAD_CTX = re.compile(r"render|sync|trackItem|applyStars|onState|refresh|rebuild|load|Load|ChildAdded|DescendantAdded|"
                     r"StateChanged|State\.changed|CharacterAdded|reconnect|join|catchUp|onAway|welcome", re.I)
p3, p3_fail, p3_find = [], 0, 0
CLIENT_SRC = {}
for path in luau_files("src/client"):
    s = read(path)
    st_, cd_ = views(s)
    CLIENT_SRC[rel(path)] = (cd_, functions(st_))


def chain_at(code, funcs, pos):
    chain = []
    f = enclosing(funcs, pos)
    while f:
        chain.append(f[2] or "<anon>")
        pre = code[max(0, f[0] - 160):f[0]]
        cm = re.search(r"([\w.:]+)\s*:\s*Connect\s*\(\s*$", pre)
        if cm:
            chain.append("Connect(" + cm.group(1) + ")")
        f = enclosing(funcs, f[0])
    return chain


def callers_of(name):
    """[(file, line, chain)] of every call of the function `name` (short name) in src/client."""
    short = re.split(r"[.:]", name)[-1]
    if not short or short in ("<anon>", "OnInvoke", "play"):
        return []
    out = []
    pat = re.compile(r"(?<![\w.:])(?:[\w]+[.:])?" + re.escape(short) + r"\s*\(")
    for fr, (cd, fs) in CLIENT_SRC.items():
        for m in pat.finditer(cd):
            if re.search(r"function\s+[\w.:]*$", cd[max(0, m.start() - 40):m.start()]):
                continue
            out.append((fr, line_of(cd, m.start()), chain_at(cd, fs, m.start())))
    return out


for r, (code, funcs) in CLIENT_SRC.items():
    if r.endswith(("/Signature.luau", "/SignatureData.luau", "/Fx.luau", "/Sfx.luau")):
        continue  # definitions / name tables / internal routing of the effect modules themselves
    for m in EFFECT.finditer(code):
        ln = line_of(code, m.start())
        if re.match(r"\s*function\b", line_text(code, ln)):
            continue
        chain = chain_at(code, funcs, m.start())
        ctx = " <- ".join(chain) if chain else "<top level>"
        # one level up: who calls the function that plays the effect
        up = []
        named = next((c for c in chain if c != "<anon>" and not c.startswith("Connect(")), None)
        if named and not named.startswith("Connect("):
            for fr, fl, ch in callers_of(named):
                up.append((fr, fl, ch))
        bad = [c for c in chain if BAD_CTX.search(c)]
        up_bad = [f"{fr}:{fl} via {' <- '.join(ch) or '<top level>'}" for fr, fl, ch in up
                  if any(BAD_CTX.search(c) for c in ch) and not any(OK_FUNCS.search(c) for c in ch[:1])]
        inner = chain[0] if chain else ""
        if (bad and not OK_FUNCS.search(inner)) or up_bad:
            st = "FAIL" if not up_bad or bad else "FIND"
            if st == "FAIL":
                p3_fail += 1
            else:
                p3_find += 1
        elif bad:
            st = "FIND"
            p3_find += 1
        else:
            st = "ok"
        callers = "; ".join(f"{fr.split('/')[-1]}:{fl} {(ch[0] if ch else '<top>')}" for fr, fl, ch in up[:6])
        p3.append(f"{st:4} {r}:{ln} {m.group(0)} in {ctx}" + (f"  | called from: {callers}" if callers else ""))
        for u in up_bad:
            p3.append(f"       caller on a load/render/state path: {u}")
p3.append("World.maybeObserveSignature (other players' first placement) is reached from trackItem / SignatureAt changes and "
          "is guarded by the 3 s SignatureAt freshness (World.SIGNATURE_FRESH): a FIND there is that guard, read it.")
if not p3[:-1]:
    report("P3", "PENDING", "no placement effect call site found", p3)
else:
    has_settle = any("place_settle" in x for x in p3)
    report("P3", "FAIL" if p3_fail else ("FINDING" if p3_find else "PASS"),
           f"{len(p3) - 1} effect call sites; {p3_fail} from a load/render/state path, {p3_find} to read"
           + ("" if has_settle else "; place_settle / place_first not wired yet (PENDING worker 9/10)"), p3)

# ----------------------------------------------------------------------------------------------------------------------
# P4 no finger-up places
ENDED = re.compile(r"\b(InputEnded|TouchEnded|TouchTap|MouseButton1Up|TouchLongPress|TouchSwipe|PointerUp)\b\s*:\s*Connect\s*\(")
PLACE_CALL = re.compile(r"\bconfirm\s*\(|State\s*\.\s*request\s*\(\s*\"(Place|Move)\"|\bplaceAt\s*\(|\bcommit\w*\s*\(")
p4, p4_fail = [], 0
for path in luau_files("src/client"):
    src = read(path)
    struct, code = views(src)
    r = rel(path)
    for m in ENDED.finditer(code):
        fm = re.compile(r"\bfunction\b").search(code, m.end())
        if not fm or fm.start() - m.end() > 40:
            p4.append(f"FIND {r}:{line_of(code, m.start())} {m.group(1)} connects a named handler: read it by hand")
            continue
        body = code[fm.start():block_end(struct, fm.start())]
        hits = [h.group(0) for h in PLACE_CALL.finditer(body)]
        ln = line_of(code, m.start())
        if hits:
            p4_fail += 1
            p4.append(f"FAIL {r}:{ln} {m.group(1)} handler calls {', '.join(sorted(set(hits)))}")
        else:
            p4.append(f"ok   {r}:{ln} {m.group(1)} handler: no place / move / confirm")
    # who calls Placement.confirm: must be a button handler (onClick / Activated / debounce), a key handler or a hook
    for m in re.finditer(r"\bPlacement\s*\.\s*confirm\b|\btask\.spawn\s*\(\s*Placement\.confirm", code):
        if re.match(r"\s*function\b", line_text(code, line_of(code, m.start()))):
            continue
        ln = line_of(code, m.start())
        around = code[max(0, m.start() - 300):m.start()]
        funcs_here = functions(struct)
        enc_f = enclosing(funcs_here, m.start())
        enc_name = enc_f[2] if enc_f else ""
        began = code.rfind("InputBegan", 0, m.start())
        ended = code.rfind("InputEnded", 0, m.start())
        if r.endswith("HACClient.client.luau") or re.search(r"OnInvoke", around):
            p4.append(f"ok   {r}:{ln} Placement.confirm from the Studio debug hook")
        elif enc_name.endswith("placeAt"):
            p4.append(f"ok   {r}:{ln} Placement.confirm inside Placement.placeAt (QA / automation path)")
        elif began > ended and re.search(r"MouseButton1\b", code[max(0, m.start() - 250):m.start()]):
            p4.append(f"ok   {r}:{ln} Placement.confirm on a mouse PRESS (InputBegan MouseButton1, desktop click): not finger-up; "
                      f"Touch input takes the drag branch")
        elif re.search(r"onClick|Activated|MouseButton1Click|debounce|KeyCode|ContextAction|BindAction", around):
            p4.append(f"ok   {r}:{ln} Placement.confirm from a button / key")
        else:
            p4.append(f"FIND {r}:{ln} Placement.confirm caller not recognised as a button: read it")
pl = client_file("Placement.luau")
if pl and "never places" in read(pl):
    p4.append("note: Placement.luau states 'finger/mouse up never places' at its InputEnded handler")
report("P4", "FAIL" if p4_fail else ("FINDING" if any(x.startswith("FIND") for x in p4) else "PASS"),
       f"finger-up handlers checked: {sum(1 for x in p4 if 'handler' in x)}; place on release: {p4_fail}", p4)

# ----------------------------------------------------------------------------------------------------------------------
# P5 viewport / orientation listeners per dialog
LISTENER = re.compile(r"(UI\s*\.\s*layoutChanged|GetPropertyChangedSignal\s*\(\s*\"(?:ViewportSize|AbsoluteSize)\"\s*\)|"
                      r"\bonViewport\w*|\bsetViewport\b)\s*:\s*Connect\s*\(\s*")
handler_bodies = {}  # file rel -> [body text]
for path in luau_files("src/client"):
    src = read(path)
    struct, code = views(src)
    r = rel(path)
    bodies = []
    funcs = functions(struct)
    for m in LISTENER.finditer(code):
        after = code[m.end():]
        fm = re.match(r"function\b", after)
        if fm:
            st = m.end()
            bodies.append(code[st:block_end(struct, st)])
        else:
            nm = re.match(r"([\w.]+)", after)
            if nm:
                name = nm.group(1).split(".")[-1]
                for f in funcs:
                    if f[2] and f[2].split(".")[-1].split(":")[-1] == name:
                        bodies.append(code[f[0]:f[1]])
    if bodies:
        handler_bodies[r] = bodies


def listened(file_hint, pattern):
    pat = re.compile(pattern)
    for r, bodies in handler_bodies.items():
        if file_hint and not r.endswith(file_hint):
            continue
        for b in bodies:
            if pat.search(b):
                return r
    return None


DIALOGS = [
    ("land dialog (Hud.confirmLand / landKit)", None, r"landKit|confirmLand|buildLand|[Ll]and[A-Z]?\w*[Dd]ialog"),
    ("Plot view (Placement.plotView)", "Placement.luau", r"plotView"),
    ("Build view (Placement.active)", "Placement.luau", r"Placement\.active[\s\S]{0,120}buildView|buildView"),
    ("Inventory (Hud.layout reopen / Inventory relayout)", None, r"openInventory|Inv\(\)|Inventory|inventoryKit"),
    ("shop panel (ShopPanel)", "ShopPanel.luau", r"\w"),
    ("reveal card (Hud.showReveal / revealKit)", None, r"[Rr]eveal"),
]
p5, p5_fail = [], 0
for name, hint, pat in DIALOGS:
    where = listened(hint, pat)
    if where:
        p5.append(f"ok   {name}: handled in a layout listener in {where}")
    else:
        p5_fail += 1
        p5.append(f"MISS {name}: no viewport / layoutChanged listener re-lays it out")
p5.append("listener files: " + ", ".join(f"{k} ({len(v)})" for k, v in sorted(handler_bodies.items())))
p5.append("Known gap (THEMES_PASS_RESULTS 6): turning the phone with the land dialog or Plot view open keeps the old layout. "
          "Worker 9 owns the fix; a MISS here before that lands is expected, after integration it is a FAIL.")
report("P5", "FAIL" if p5_fail else "PASS", f"dialogs without a re-layout listener: {p5_fail} of {len(DIALOGS)}", p5)

# ----------------------------------------------------------------------------------------------------------------------
# P6 rotation in integer quarter turns
p6 = []
if pl:
    src = read(pl)
    code, _ = blank(src)
    funcs = functions(code)
    rot = [f for f in funcs if f[2] in ("Placement.rotate",)]
    if rot:
        body = code[rot[0][0]:rot[0][1]]
        p6.append(("ok   " if re.search(r"%\s*4", body) else "FAIL ") + "Placement.rotate wraps with % 4: " + re.sub(r"\s+", " ", body)[:160])
    else:
        p6.append("FAIL Placement.rotate not found")
    acc = re.findall(r"ghost\s*:\s*PivotTo\s*\(\s*ghost\s*:\s*GetPivot\s*\(\s*\)\s*\*", code)
    p6.append(("FAIL " if acc else "ok   ") + f"ghost pivot accumulated from its own pivot (drift risk): {len(acc)}")
    tween = re.findall(r"TweenService|:Lerp\s*\(", code)
    p6.append(f"info easing present in Placement (snap <= 60 ms ease): {len(tween)} TweenService/Lerp uses; the LOGICAL cell must "
              f"stay exact (CLIENT_ROTATION checks 100 rotations)")
    report("P6", "FAIL" if any(x.startswith("FAIL") for x in p6) else "PASS", "rotation in integer steps, no accumulated pivot", p6)
else:
    report("P6", "PENDING", "src/client/Placement.luau missing")

# ----------------------------------------------------------------------------------------------------------------------
# P7 client debug hooks
hookf = client_file("HACClient.client.luau")
hook_src = read(hookf) if hookf else ""
want = ["placeInfo", "placeAt", "pickUp", "cancelPlace", "setViewport"]
have = [w for w in want if re.search(r"cmd\s*==\s*\"" + w + r"\"", hook_src)]
missing = [w for w in want if w not in have]
report("P7", "PASS" if not missing else "PENDING",
       f"HAC_ClientDebug placement hooks present: {len(have)}/{len(want)}",
       [f"present: {', '.join(have) or '-'}", f"missing (worker 9): {', '.join(missing) or '-'}",
        "QA_Placement CLIENT_* snippets fall back to Placement / UI.setPreview when a hook is missing (labelled)."])

# ----------------------------------------------------------------------------------------------------------------------
# P8 Fx VFX mesh cap
fx = client_file("Fx.luau")
fx_src = read(fx) if fx else ""
stats_m = re.search(r"function Fx\._stats\(\)[\s\S]*?\nend", fx_src)
stats = stats_m.group(0) if stats_m else ""
mesh_key = re.search(r"\b(meshes)\s*=", stats) or re.search(r"(\w*[Mm]esh\w*)\s*=", stats)
cap12 = re.search(r"(MAX_\w*MESH\w*|MAX_VFX\w*)\s*=\s*12\b", fx_src)
p8 = [f"Fx._stats found: {bool(stats)}", f"mesh key in stats: {mesh_key.group(1) if mesh_key else '-'}",
      f"cap constant = 12: {cap12.group(1) if cap12 else '-'}"]
report("P8", "PASS" if (mesh_key and cap12) else "PENDING", "VFX mesh count in Fx._stats with a cap of 12 (worker 10)", p8)

# ----------------------------------------------------------------------------------------------------------------------
def main():
    lines = ["qa_placement.py (Suburban pass, assignment 12): static placement / grid / layout checks",
             f"repo {REPO}", f"strict={STRICT}", ""]
    counts = {}
    for cid, st, title, det in results:
        counts[st] = counts.get(st, 0) + 1
        lines.append(f"[{st}] {cid} {title}")
        for d in det:
            lines.append("    " + d)
        lines.append("")
    summary = "SUMMARY " + " ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    lines.insert(3, summary)
    text = "\n".join(lines)
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(text)
    return 1 if counts.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
