"""M13 B42: the owner's "unassisted hour" report (studio/QA_M13_Autopilot.luau). Standard library only.

  python tools/m13_hour_report.py collect <tag> <outdir>   rebuild the dumped files from Studio's log files
  python tools/m13_hour_report.py report <outdir> [out.md]  one Markdown report (default <outdir>/report.md)
  python tools/m13_hour_report.py selfcheck                  the report on a tiny canned log

collect: the recipe's dump prints `HACQA|<tag>|<stream>|i/n|<chunk>~` lines; Studio writes them to
%LOCALAPPDATA%\\Roblox\\logs\\*.log. Streams: summary, csv1.., profile, rebirths (server), autopilot (client).
Files written: summary.json, session_log.csv (all pages joined), profile.json, rebirths.json, autopilot.json.
Times in the report are real seconds since the autopilot started (its startWall; session-log rows by `wall`).
"""
import csv
import glob
import io
import json
import os
import sys
import tempfile

MARK = b"HACQA|"


def collect(tag, outdir):
    logs = sorted(glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Roblox", "logs", "*.log")), key=os.path.getmtime)
    streams, parts = {}, {}
    want = tag.encode() + b"|"
    for path in logs:
        with open(path, "rb") as f:
            for line in f:
                at = line.find(MARK)
                if at < 0 or not line[at + len(MARK):].startswith(want):
                    continue
                bits = line[at + len(MARK):].rstrip(b"\r\n").split(b"|", 3)
                if len(bits) < 4 or not bits[3].endswith(b"~"):
                    continue
                stream = bits[1].decode()
                i, n = (int(x) for x in bits[2].split(b"/"))
                if i == 1:
                    parts[stream] = []
                buf = parts.get(stream)
                if buf is None or len(buf) != i - 1:
                    parts.pop(stream, None)  # a gap: wait for a fresh i == 1
                    continue
                buf.append(bits[3][:-1])
                if i == n:
                    streams[stream] = b"".join(buf).decode("utf-8")  # the last complete dump wins
    if not streams:
        sys.exit(f"no HACQA lines for tag {tag}")
    os.makedirs(outdir, exist_ok=True)
    pages = sorted((k for k in streams if k.startswith("csv")), key=lambda k: int(k[3:]))
    if pages:
        lines = []
        for k in pages:
            text = json.loads(streams[k]).split("\n")
            lines += text if not lines else text[1:]
        with open(os.path.join(outdir, "session_log.csv"), "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(lines) + "\n")
    for k in ("summary", "profile", "rebirths", "autopilot"):
        if k in streams:
            with open(os.path.join(outdir, k + ".json"), "w", encoding="utf-8") as f:
                json.dump(json.loads(streams[k]), f, indent=1)
    print(f"collected {sorted(streams)} into {outdir}")


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def mmss(t):
    if t is None:
        return "not reached"
    t = max(0, t)
    return f"{int(t // 60)}:{int(t % 60):02d}"


def load(outdir):
    def j(name):
        p = os.path.join(outdir, name + ".json")
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    rows = []
    p = os.path.join(outdir, "session_log.csv")
    if os.path.exists(p):
        rows = list(csv.DictReader(open(p, encoding="utf-8")))
    return j("autopilot") or {}, rows, j("summary") or {}, j("rebirths") or {}, j("profile") or {}


def analyse(ap, rows, summary, reb):
    t0 = ap.get("startWall") or 0
    ticks = ap.get("ticks") or []
    for r in rows:
        r["_t"] = (num(r.get("wall")) or t0) - t0
    acts = [r for r in rows if r.get("kind") == "action" and r.get("ok") == "true" and r.get("repeat") != "true"]
    buys = [r for r in acts if r.get("action") == "BuyEgg"]
    hatches = [r for r in acts if r.get("action") == "Hatch"]
    bought_h = [r["_t"] for r in hatches if not (r.get("egg") or "").startswith("starter_")]
    out = {"t0": t0}
    out["first_buy"] = buys[0]["_t"] if buys else None
    out["hatch5"] = bought_h[4] if len(bought_h) >= 5 else None
    end = num(ap.get("endT"))
    marks = [m for m in (3, 10, 30, 60) if end is None or end >= m * 60 - 5]  # only minutes the run reached
    out["hatched_by"] = {m: (sum(1 for r in hatches if r["_t"] <= m * 60), sum(1 for x in bought_h if x <= m * 60)) for m in marks}
    row_first = {}
    for r in buys:
        row_first.setdefault(r.get("what"), (r["_t"], r.get("price")))
    out["row_first"] = row_first
    out["lands"] = [(r["_t"], r.get("what"), r.get("price")) for r in acts if r.get("action") == "BuyLand"]
    samples = [r for r in rows if r.get("kind") == "sample"]

    def at(m, seq, key):
        best = None
        for x in seq:
            if x.get("_t", x.get("t", 0)) <= m * 60:
                best = x.get(key)
        return best
    out["at"] = {m: (at(m, ticks, "coins"), at(m, samples, "rate"), at(m, ticks, "level")) for m in marks}
    notes = reb.get("notes") or []
    readies = [n for n in notes if n.get("kind") == "rebirth_ready"]
    done = [n for n in notes if n.get("kind") == "rebirth" and n.get("ok")]
    out["rebirths"] = [((n.get("wall") or t0) - t0, n.get("fee"), n.get("rebirths")) for n in readies]
    runs, prev = [], 0.0
    for n in done:
        tt = (n.get("wall") or t0) - t0
        runs.append((tt, tt - prev))
        prev = tt
    out["runs"] = runs
    out["fees"] = reb.get("fees")
    out["no_fees"] = any(n.get("kind") == "no_rebirth_fees" for n in notes)
    out["log_ready"] = [(r["_t"], r.get("rebirths"), r.get("coins")) for r in rows if r.get("kind") == "rebirth_ready"]  # Game.luau's own row
    levels, nests, last_l, last_n = [], [], None, None
    land_aff = plot_full = None
    for k in ticks:
        if k.get("level") != last_l:
            if last_l is not None:
                levels.append((k["t"], k.get("level")))
            last_l = k.get("level")
        if k.get("unlocked") != last_n:
            if last_n is not None:
                nests.append((k["t"], k.get("unlocked")))
            last_n = k.get("unlocked")
        if land_aff is None and k.get("landAfford"):
            land_aff = k["t"]
        if plot_full is None and k.get("free") == 0:
            plot_full = k["t"]
    out.update(levels=levels, nests=nests, land_afford=land_aff, plot_full=plot_full)
    # longest stall: consecutive ticks with no egg ready AND nothing affordable (no shop row, no land)
    best, cur = None, None
    for i, k in enumerate(ticks):
        stalled = not k.get("ready") and not k.get("best") and not k.get("landAfford")
        if stalled:
            cur = cur or {"start": k["t"], "ticks": []}
            cur["ticks"].append(k)
            cur["end"] = ticks[i + 1]["t"] if i + 1 < len(ticks) else k["t"]
            if best is None or cur["end"] - cur["start"] > best["end"] - best["start"]:
                best = cur
        else:
            cur = None
    if best:
        tk = best["ticks"]
        best["could"] = {
            "eggs warming": any(k.get("warming") for k in tk),
            "eggs on the shelf": any(k.get("shelf") for k in tk),
            "an empty nest": any(k.get("empty") for k in tk),
            "open goals": any(k.get("goals") for k in tk),
            "a goal to claim": any(k.get("claim") for k in tk),
            "a Book pick affordable": any(k.get("book") for k in tk),
            "a building in storage": any(k.get("stored") for k in tk),
        }
        best["did"] = sorted({k.get("did") for k in tk})
    out["stall"] = best
    out["busy_frac"] = (sum(1 for k in ticks if k.get("did") != "idle") / len(ticks)) if ticks else None
    out["ticks"] = len(ticks)
    acts_ap = ap.get("actions") or []
    out["ap_actions"] = len(acts_ap)
    out["ap_fail"] = [a for a in acts_ap if not a.get("ok")]
    out["source"] = sorted({r.get("source") for r in rows if r.get("kind") == "action"})
    return out


def report(outdir, md=None):
    ap, rows, summary, reb, prof = load(outdir)
    a = analyse(ap, rows, summary, reb)
    L = [f"# Hour report: `{os.path.basename(os.path.normpath(outdir))}`", ""]
    L.append(f"Driver: pace {ap.get('pace')} s, {ap.get('minutes')} min asked, ran {mmss(ap.get('endT'))}, seed {ap.get('seed')}. "
             f"Buyer rule: {ap.get('rule')}. Ticks {a['ticks']}, did something {a['busy_frac'] * 100:.0f} %" if a["busy_frac"] is not None else "No ticks.")
    L.append("")
    L.append("| Measure | Value |")
    L.append("|---|---|")
    L.append(f"| First purchase | {mmss(a['first_buy'])} |")
    L.append(f"| 5th bought egg hatched | {mmss(a['hatch5'])} |")
    for m, (al, bo) in a["hatched_by"].items():
        L.append(f"| Eggs hatched by {m} min (all / bought) | {al} / {bo} |")
    for m, (c, rate, lvl) in a["at"].items():
        L.append(f"| At {m} min: coins / income per min (last sample) / City Level | {c} / {rate} / {lvl} |")
    L.append(f"| Land first affordable | {mmss(a['land_afford'])} |")
    L.append(f"| Land bought | {', '.join(f'{mmss(t)} {w} ({p})' for t, w, p in a['lands']) or 'never'} |")
    L.append(f"| Plot full (0 free cells) | {mmss(a['plot_full'])} |")
    L.append(f"| City Level changes | {', '.join(f'{mmss(t)} L{v}' for t, v in a['levels']) or 'none'} |")
    L.append(f"| Nest unlocks | {', '.join(f'{mmss(t)} -> {v}' for t, v in a['nests']) or 'none'} |")
    if a["no_fees"]:
        L.append("| Rebirths | REBIRTH_FEES absent in this build: no rebirth stand-in ran |")
    else:
        L.append(f"| rebirth_ready (time, fee) | {', '.join(f'{mmss(t)} ({f})' for t, f, _ in a['rebirths']) or 'never'} |")
        L.append(f"| Session log `rebirth_ready` rows (time, rebirths before) | {', '.join(f'{mmss(t)} ({n})' for t, n, _ in a['log_ready']) or 'none'} |")
        L.append(f"| Rebirths done (time, run length) | {', '.join(f'{mmss(t)} ({mmss(d)})' for t, d in a['runs']) or 'none'} |")
    L += ["", "First purchase per shop row:", ""]
    for k, (t, p) in sorted(a["row_first"].items(), key=lambda kv: kv[1][0]):
        L.append(f"- {k}: {mmss(t)} at {p}")
    st = a["stall"]
    L += ["", "## Longest stall (no egg ready and nothing affordable)", ""]
    if st:
        L.append(f"{mmss(st['start'])} to {mmss(st['end'])} ({st['end'] - st['start']:.0f} s, {len(st['ticks'])} ticks). "
                 f"What the driver did meanwhile: {', '.join(st['did'])}.")
        L.append("")
        L.append("What existed during it (from the tick log): " + "; ".join(f"{k}: {'yes' if v else 'no'}" for k, v in st["could"].items()) + ".")
    else:
        L.append("No stall tick.")
    tot = summary.get("totals") or {}
    for uid, per in tot.items():
        if "stallMax" in per or "stallAt" in per:
            L.append(f"Session log stallMax {per.get('stallMax')} at {per.get('stallAt')} (user {uid}).")
    L += ["", "## Run integrity", ""]
    L.append(f"- Session log: debugUsed `{json.dumps(summary.get('debugUsed'))}`, hookRequests {summary.get('hookRequests')}, "
             f"offsetSeen {summary.get('offsetSeen')}, realTimeOnly {summary.get('realTimeOnly')}, rows {summary.get('rows')}; "
             f"request sources {a['source']}.")
    L.append(f"- Client hook calls per command: `{json.dumps(dict(sorted((ap.get('counts') or {}).items())))}`")
    L.append(f"- Autopilot actions {a['ap_actions']}, not ok {len(a['ap_fail'])}; driver errors {len(ap.get('errors') or [])}.")
    for f in a["ap_fail"][:15]:
        L.append(f"  - {mmss(f.get('t'))} {f.get('what')}: {f.get('err')}")
    if prof:
        L.append(f"- Final profile: coins {prof.get('coins')}, lifetime {prof.get('lifetimeCoins')}, rebirths {prof.get('rebirths', 0)}.")
    text = "\n".join(L) + "\n"
    md = md or os.path.join(outdir, "report.md")
    with open(md, "w", encoding="utf-8") as f:
        f.write(text)
    print(text)
    return a


def put(d, name, obj):
    with open(os.path.join(d, name), "w", encoding="utf-8") as f:
        json.dump(obj, f)


def selfcheck():
    d = tempfile.mkdtemp(prefix="m13_hour_")
    t0 = 1000.0
    ap = {"startWall": t0, "pace": 4, "minutes": 5, "seed": 1, "rule": "r", "endT": 300, "counts": {"state": 3}, "errors": [],
          "actions": [{"t": 1, "what": "Hatch nest 1", "ok": True}, {"t": 5, "what": "Buy Suburban", "ok": False, "err": "x"}],
          "ticks": [
              {"t": 0, "coins": 0, "ready": 1, "best": False, "landAfford": False, "level": 1, "unlocked": 2, "free": 5, "did": "hatch"},
              {"t": 10, "coins": 30, "ready": 0, "best": False, "landAfford": False, "level": 1, "unlocked": 2, "free": 4, "warming": 1, "shelf": 1, "did": "idle"},
              {"t": 50, "coins": 40, "ready": 0, "best": False, "landAfford": False, "level": 2, "unlocked": 3, "free": 4, "goals": 1, "did": "idle"},
              {"t": 70, "coins": 60, "ready": 0, "best": "Suburban", "landAfford": True, "level": 2, "unlocked": 3, "free": 0, "did": "shop"},
              {"t": 200, "coins": 5, "ready": 0, "best": False, "landAfford": False, "level": 2, "unlocked": 3, "free": 0, "did": "idle"},
          ]}
    cols = ["t", "wall", "kind", "action", "ok", "repeat", "what", "price", "egg", "rate"]
    rows = [
        {"wall": t0 + 20, "kind": "action", "action": "BuyEgg", "ok": "true", "what": "Suburban", "price": "25"},
        {"wall": t0 + 30, "kind": "action", "action": "BuyEgg", "ok": "true", "repeat": "true", "what": "Suburban"},
        {"wall": t0 + 40, "kind": "action", "action": "Hatch", "ok": "true", "egg": "starter_cozy"},
    ] + [{"wall": t0 + 60 + i * 20, "kind": "action", "action": "Hatch", "ok": "true", "egg": "suburban"} for i in range(5)] + [
        {"wall": t0 + 120, "kind": "sample", "rate": "12"}]
    with open(os.path.join(d, "session_log.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)
    put(d, "autopilot.json", ap)
    put(d, "summary.json", {"debugUsed": {}, "hookRequests": 0, "offsetSeen": False, "rows": 9})
    put(d, "rebirths.json", {"fees": [100], "notes": [{"kind": "rebirth_ready", "wall": t0 + 250, "fee": 100}, {"kind": "rebirth", "ok": True, "wall": t0 + 250}]})
    a = report(d)
    assert a["first_buy"] == 20 and a["hatch5"] == 140, a
    assert a["hatched_by"] == {3: (6, 5)} and list(a["at"]) == [3], a["hatched_by"]
    assert a["at"][3] == (60, "12", 2), a["at"]
    assert a["stall"]["start"] == 10 and a["stall"]["end"] == 70, a["stall"]
    assert a["stall"]["could"]["eggs warming"] and a["stall"]["could"]["open goals"] and not a["stall"]["could"]["a building in storage"]
    assert a["land_afford"] == 70 and a["plot_full"] == 70 and a["levels"] == [(50, 2)] and a["nests"] == [(50, 3)]
    assert a["runs"] == [(250, 250)] and abs(a["busy_frac"] - 0.4) < 1e-9 and len(a["ap_fail"]) == 1
    print("selfcheck OK")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["collect"] and len(args) == 3:
        collect(args[1], args[2])
    elif args[:1] == ["report"] and len(args) in (2, 3):
        report(args[1], args[2] if len(args) == 3 else None)
    elif args[:1] == ["selfcheck"]:
        selfcheck()
    else:
        sys.exit(__doc__)
