"""check_player_text.py: find leftover player-facing "Joy" or "Charm" in Luau string literals.

Hatch a City renamed the player-facing "Joy" to "City Charm" (docs/CITY_CHARM.md), and the themes pass then replaced
City Charm with City Level (docs/THEMES_PASS.md section 6): no player-facing "Charm" either. Internal names stay
(`state.joy`, `Joy.luau`, `MAPLE_LANE_JOY`, wish kind `joy`, save keys, the leaderboard attribute "Charm"). This tool
scans every `.luau` file under `src/client` and `src/shared`, tokenises it (comments and identifiers are skipped), and
reports any STRING LITERAL that contains the whole word "joy" or "charm" (case-insensitive), unless the literal is an
internal key (allow-list below). "Board_Charm" style names never match (the underscore joins the word).

Allow-list (documented in docs/CITY_CHARM.md and docs/INVENTORY_UI.md):
  1. Index keys: a literal used as `t["joy"]` (a `[` before it and a `]` after it).
  2. Instance/module names: the first argument of WaitForChild / FindFirstChild / FindFirstAncestor /
     FindFirstChildOfClass / FindFirstChildWhichIsA / GetService / GetAttribute / SetAttribute / require,
     e.g. `Shared:WaitForChild("Joy")` (the module `Joy.luau`).
  3. Exact internal values: a literal whose whole text is one of INTERNAL_VALUES (the wish kind "joy" and its icon key
     "wish_joy"; both lowercase keys, never shown to players).
  4. A line carrying the marker comment `-- player-text: ok` (escape hatch; none are used today).
  5. Attribute-name fields: a literal that is the value of a table field `attr = "..."` / `attribute = "..."`
     (internal attribute names such as the leaderboard's "Charm" score attribute).

Usage: python tools/check_player_text.py [repo_root]
Exit code 0 when clean, 1 with `file:line: "literal"` lines on any hit, 2 on a usage error.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SCAN_DIRS = ("src/client", "src/shared")
# M14 M1 (contract M14_PART2 4.2): the player word is "Rebirth" now; "Charter" is internal only (the Charter action,
# state.charter, the request key "charter", the menu's kit name "Charter", the debug command "charter")
WORD = re.compile(r"\b(joy|charm|charters?)\b", re.IGNORECASE)
INTERNAL_VALUES = {"joy", "wish_joy", "charm", "Charter", "charter"}
ATTR_FIELD = re.compile(r"\b(attr|attribute)\s*=\s*$")
NAME_CALLS = {
    "WaitForChild", "FindFirstChild", "FindFirstAncestor", "FindFirstChildOfClass", "FindFirstChildWhichIsA",
    "GetService", "GetAttribute", "SetAttribute", "require",
}
MARKER = "player-text: ok"


class Lit:
    __slots__ = ("text", "line", "start", "end")

    def __init__(self, text: str, line: int, start: int, end: int):
        self.text, self.line, self.start, self.end = text, line, start, end


def long_bracket_level(src: str, i: int) -> int | None:
    """At src[i] == '[': return the level of a long bracket `[==[`, or None."""
    j = i + 1
    while j < len(src) and src[j] == "=":
        j += 1
    if j < len(src) and src[j] == "[":
        return j - i - 1
    return None


def lex(src: str) -> list[Lit]:
    """Return every string literal (interpolated strings: their literal parts) with its line number.
    Comments are skipped. Escapes are kept raw (enough for a word search)."""
    lits: list[Lit] = []
    i, n, line = 0, len(src), 1
    # stack of brace depths for `...{expr}...` interpolation: when an expression's braces close we resume the string
    interp: list[int] = []
    depth = 0

    def read_backtick(i: int, line: int) -> tuple[int, int, bool]:
        """Read literal text of an interpolated string from i (just after ` or }). Returns (i, line, entered_expr)."""
        start, sline = i, line
        buf = []
        while i < n:
            c = src[i]
            if c == "\\" and i + 1 < n:
                buf.append(src[i:i + 2])
                if src[i + 1] == "\n":
                    line += 1
                i += 2
                continue
            if c == "`":
                lits.append(Lit("".join(buf), sline, start, i))
                return i + 1, line, False
            if c == "{":
                lits.append(Lit("".join(buf), sline, start, i))
                return i + 1, line, True
            if c == "\n":
                line += 1
            buf.append(c)
            i += 1
        lits.append(Lit("".join(buf), sline, start, i))
        return i, line, False

    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        # comments
        if src.startswith("--", i):
            if i + 2 < n and src[i + 2] == "[":
                lvl = long_bracket_level(src, i + 2)
                if lvl is not None:
                    close = "]" + "=" * lvl + "]"
                    j = src.find(close, i + 2)
                    j = n if j < 0 else j + len(close)
                    line += src.count("\n", i, j)
                    i = j
                    continue
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        # quoted strings
        if c in "\"'":
            q, start, sline = c, i, line
            i += 1
            buf = []
            while i < n and src[i] != q:
                if src[i] == "\\" and i + 1 < n:
                    if src[i + 1] == "\n":
                        line += 1
                    buf.append(src[i:i + 2])
                    i += 2
                    continue
                if src[i] == "\n":  # unterminated: stop at end of line
                    break
                buf.append(src[i])
                i += 1
            lits.append(Lit("".join(buf), sline, start, i))
            i += 1
            continue
        # long strings [[ ]] / [==[ ]==]
        if c == "[":
            lvl = long_bracket_level(src, i)
            if lvl is not None:
                close = "]" + "=" * lvl + "]"
                body_start = i + lvl + 2
                j = src.find(close, body_start)
                j = n if j < 0 else j
                lits.append(Lit(src[body_start:j], line, i, j))
                line += src.count("\n", i, j)
                i = j + len(close)
                continue
        # interpolated strings
        if c == "`":
            i, line, entered = read_backtick(i + 1, line)
            if entered:
                interp.append(depth)
                depth = 0
            continue
        if c == "{":
            depth += 1
            i += 1
            continue
        if c == "}":
            if interp and depth == 0:
                depth = interp.pop()
                i, line, entered = read_backtick(i + 1, line)
                if entered:
                    interp.append(depth)
                    depth = 0
                continue
            depth -= 1
            i += 1
            continue
        i += 1
    return lits


def prev_code(src: str, i: int) -> str:
    """Code text before position i on the same logical stretch (trailing whitespace stripped)."""
    return src[max(0, i - 80):i].rstrip()


def next_char(src: str, i: int) -> str:
    j = i + 1  # i = index of the closing quote
    while j < len(src) and src[j] in " \t":
        j += 1
    return src[j] if j < len(src) else ""


def allowed(src: str, lit: Lit, line_text: str) -> bool:
    if MARKER in line_text:
        return True
    if lit.text in INTERNAL_VALUES:
        return True
    before = prev_code(src, lit.start)
    if before.endswith("[") and next_char(src, lit.end) == "]":
        return True
    m = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*$", before)
    if m and m.group(1) in NAME_CALLS:
        return True
    if ATTR_FIELD.search(before):
        return True
    return False


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    if not (root / "src").is_dir():
        print(f"usage: {argv[0]} [repo_root]  (no src/ under {root})")
        return 2
    hits, files, literals = [], 0, 0
    for d in SCAN_DIRS:
        for path in sorted((root / d).rglob("*.luau")):
            files += 1
            src = path.read_text(encoding="utf-8")
            lines = src.split("\n")
            for lit in lex(src):
                literals += 1
                m = WORD.search(lit.text)
                if m and not allowed(src, lit, lines[lit.line - 1]):
                    rel = path.relative_to(root).as_posix()
                    hits.append(f'{rel}:{lit.line}: [{m.group(1).lower()}] "{lit.text}"')
    for h in hits:
        print(h)
    if hits:
        print(f"FAIL: {len(hits)} player-facing 'joy'/'charm'/'charter' in {files} files ({literals} string literals scanned)")
        return 1
    print(f"OK: 0 player-facing 'joy'/'charm'/'charter' in {files} files ({literals} string literals scanned)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
