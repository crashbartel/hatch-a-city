"""Check a clip luminance series (from tools/clip_luma.html) against the M11 no-strobe limits, ruling R11-8 (stdlib only).

usage:
  python tools/clip_luma.py check series.json [--baseline START,END] [--out report.txt]
  python tools/clip_luma.py --selftest
  python tools/clip_luma.py serve [--port 8765] [--out-dir evidence/2026-11-16/m11]

Rules (M11_CONTRACT section 2; L = mean relative luminance of the frame, 0..1, full scale = 1; all times are sample
timestamps, never frame counts):
  swing      : a leg between consecutive zigzag pivots of L that differ by >= 0.10 (a pivot is a local extreme confirmed
               by a reversal of >= 0.10; no smoothing). Consecutive swings always alternate in direction. A swing is
               timed when its change first reaches 0.10 from its start pivot.
  R1 flashes : a flash is a pair of opposing swings. In every window [t, t+1 s) (t = each swing time), flashes =
               floor(swings timed in the window / 2). FAIL if any window has more than 2. Single swings are reported.
  R2 bright  : FAIL if L rises by >= 0.10 between two samples less than 0.15 s apart. The same fall is a darkening:
               WARNING with its time, not a failure. Overlapping hits merge into one event per direction.
  R3 white   : near-white = pixel luminance > 0.9. Baseline = median near-white fraction over the first 1 s of the
               series (or --baseline START,END). FAIL if near-white exceeds baseline + 0.05 for longer than 0.15 s
               (span from the first to the last exceeding sample, plus one median sample interval).
  R4 red     : saturated-red fraction, same zigzag with a 0.05 threshold; a red flash is a pair of opposing swings.
               FAIL on any red flash.
"""
import argparse, json, math, os, random, re, statistics, sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial

SWING, MAX_FLASHES, RAMP_DT, WHITE_RISE, WHITE_DT, RED_SWING = 0.10, 2, 0.15, 0.05, 0.15, 0.05
EPS = 1e-9


def pivots(vals, thr):
    """Zigzag pivots: indices of alternating extremes where each leg changes by >= thr."""
    if not vals:
        return []
    lo = hi = 0; direction = 0; piv = []; ext = 0
    for i in range(1, len(vals)):
        x = vals[i]
        if direction == 0:
            if x > vals[hi]: hi = i
            if x < vals[lo]: lo = i
            if vals[hi] - vals[lo] >= thr - EPS:
                if hi > lo: piv, direction, ext = [lo], 1, hi
                else: piv, direction, ext = [hi], -1, lo
        elif direction == 1:
            if x > vals[ext]: ext = i
            elif vals[ext] - x >= thr - EPS: piv.append(ext); direction, ext = -1, i
        else:
            if x < vals[ext]: ext = i
            elif x - vals[ext] >= thr - EPS: piv.append(ext); direction, ext = 1, i
    if direction:
        piv.append(ext)
    return piv


def swings(ts, vals, thr):
    """(start, when, end, d): start/end are the pivot times; `when` is the first sample where the leg reaches thr,
    i.e. when the change happened (the end pivot of a flat noisy stretch can sit anywhere in it)."""
    p = pivots(vals, thr); out = []
    for a, b in zip(p, p[1:]):
        k = next(k for k in range(a + 1, b + 1) if abs(vals[k] - vals[a]) >= thr - EPS)
        out.append((ts[a], ts[k], ts[b], vals[b] - vals[a]))
    return out


def worst_window(sw, length=1.0):
    """(max flashes, swings in that window, window start) over windows [t, t+length) starting at each swing's `when`."""
    ends = sorted(w for _, w, _, _ in sw); best = (0, 0, None)
    for i, t in enumerate(ends):
        n = sum(1 for e in ends[i:] if e < t + length - EPS)
        if n > best[1]: best = (n // 2, n, t)
    return best


def ramps(ts, vals):
    """Merged events (start, end, steepest dL) of |dL| >= SWING within < RAMP_DT; returns (brightenings, darkenings)."""
    out = {1: [], -1: []}
    for i in range(len(ts)):
        j = i + 1
        while j < len(ts) and ts[j] - ts[i] < RAMP_DT - EPS:
            d = vals[j] - vals[i]
            if abs(d) >= SWING - EPS:
                ev = out[1 if d > 0 else -1]
                if ev and ts[i] <= ev[-1][1] + EPS:
                    e = ev[-1]; e[1] = max(e[1], ts[j])
                    if abs(d) > abs(e[2]): e[2] = d
                else:
                    ev.append([ts[i], ts[j], d])
            j += 1
    return out[1], out[-1]


def white_runs(ts, nw, limit, dt):
    runs, cur = [], None
    for t, f in zip(ts, nw):
        if f > limit + EPS:
            if cur and t - cur[1] <= 1.5 * dt: cur[1] = t; cur[2] = max(cur[2], f)
            else: cur = [t, t, f]; runs.append(cur)
        else:
            cur = None
    return [(a, b, peak, b - a + dt) for a, b, peak in runs]


def ascii_plot(ts, vals, nw, wlimit, marks, warns, width=72, height=12):
    if not ts: return "(no frames)"
    cols = [[] for _ in range(width)]; wcol = [0.0] * width; mrow = [" "] * width
    t0, t1 = ts[0], ts[-1] if ts[-1] > ts[0] else ts[0] + 1
    col = lambda t: min(width - 1, int((t - t0) / (t1 - t0) * width))
    for t, v, w in zip(ts, vals, nw):
        c = col(t); cols[c].append(v); wcol[c] = max(wcol[c], w)
    for spans, ch in ((warns, "d"), (marks, "^")):
        for a, b in spans:
            for c in range(col(a), col(b) + 1): mrow[c] = ch
    vmax = max(0.1, math.ceil(max(vals) * 10 + 0.5) / 10)
    rows = []
    for r in range(height, 0, -1):
        top, bot = vmax * r / height, vmax * (r - 1) / height
        rows.append(f"{top:5.2f} |" + "".join("#" if c and min(c) <= top and max(c) >= bot else " " for c in cols) + "|")
    rows.append("      +" + "-" * width + "+")
    rows.append("white |" + "".join("W" if w > wlimit else " " for w in wcol) + "|")
    rows.append("flags |" + "".join(mrow) + "|")
    rows.append(f"       {t0:<8.2f}s" + " " * max(0, width - 18) + f"{t1:8.2f}s")
    return "\n".join(rows)


def check(data, baseline=None, title=""):
    fr = data["frames"]; ts = [f["t"] for f in fr]; L = [f["L"] for f in fr]
    nw = [f.get("nw", 0.0) for f in fr]; red = [f.get("red", 0.0) for f in fr]
    dt = statistics.median(b - a for a, b in zip(ts, ts[1:])) if len(ts) > 1 else 1 / data.get("fps", 30)
    span = ts[-1] - ts[0] + dt
    reps = sum(f.get("dup", 0) for f in fr)
    out = [f"clip_luma check (R11-8): {title or data.get('clip', '?')}"]
    if data.get("crop"): out.append(f"crop {data['crop']} (px {data.get('cropPx')}), video {data.get('video')}, canvas {data.get('canvas')}")
    out.append(f"samples {len(fr)} at {1 / dt:.1f} /s over {ts[0]:.3f}-{ts[-1]:.3f} s; repeated frames {reps}; "
               f"distinct frames {len(fr) - reps} = {(len(fr) - reps) / span:.1f} fps real")
    out.append(f"L min {min(L):.3f} max {max(L):.3f} mean {sum(L) / len(L):.3f}; red max {max(red):.4f}")
    res, marks, warns = {}, [], []

    sw = swings(ts, L, SWING); fl, n, at = worst_window(sw)
    res["R1"] = fl <= MAX_FLASHES
    out.append(f"\nR1 flashes (opposing swing pairs >= {SWING:.2f}) per 1 s: {'PASS' if res['R1'] else 'FAIL'}  "
               f"worst window {fl} flash(es) / {n} swing(s)" + (f" in [{at:.2f}, {at + 1:.2f}) s" if at is not None else "")
               + f"; single swings in clip {len(sw)}")
    for a, w, b, d in sw: out.append(f"   swing {a:7.3f} -> {b:7.3f} s  dL {d:+.3f}  (10 % reached at {w:.3f} s)")
    if not res["R1"]: marks.append((at, at + 1))

    up, down = ramps(ts, L); res["R2"] = not up
    out.append(f"R2 brightening (dL >= +{SWING:.2f} in < {RAMP_DT} s): {'PASS' if res['R2'] else 'FAIL'}  {len(up)} event(s)")
    for a, b, d in up: out.append(f"   brighten {a:7.3f} -> {b:7.3f} s  steepest dL {d:+.3f}  <- FAIL"); marks.append((a, b))
    for a, b, d in down: out.append(f"   WARNING darkening {a:7.3f} -> {b:7.3f} s  steepest dL {d:+.3f}"); warns.append((a, b))
    if not up:
        rises = [L[j] - L[i] for i in range(len(ts)) for j in range(i + 1, len(ts)) if ts[j] - ts[i] < RAMP_DT - EPS]
        out.append(f"   largest rise in < {RAMP_DT} s: {max(rises + [0]):+.3f}")

    if baseline:
        bvals = [f for t, f in zip(ts, nw) if baseline[0] - EPS <= t <= baseline[1] + EPS]; bsrc = f"{baseline[0]:.2f}-{baseline[1]:.2f} s"
    else:
        bvals = [f for t, f in zip(ts, nw) if t < ts[0] + 1.0 - EPS]; bsrc = "first 1 s"
    base = statistics.median(bvals) if bvals else 0.0; limit = base + WHITE_RISE
    wr = white_runs(ts, nw, limit, dt); bad = [r for r in wr if r[3] > WHITE_DT + EPS]
    res["R3"] = not bad
    out.append(f"R3 white-out (near-white > baseline + {WHITE_RISE * 100:.0f} pts for > {WHITE_DT} s): {'PASS' if res['R3'] else 'FAIL'}  "
               f"baseline {base * 100:.2f} % ({bsrc}), limit {limit * 100:.2f} %, peak {max(nw) * 100:.2f} % at {ts[nw.index(max(nw))]:.2f} s")
    for a, b, peak, dur in wr: out.append(f"   above limit {a:7.3f} -> {b:7.3f} s  {dur:.3f} s  peak {peak * 100:.2f} %{'  <- FAIL' if dur > WHITE_DT + EPS else ''}")
    for a, b, _, _ in bad: marks.append((a, b))

    rs = swings(ts, red, RED_SWING); res["R4"] = len(rs) < 2
    out.append(f"R4 saturated-red flashes (opposing red-fraction swing pairs >= {RED_SWING}): {'PASS' if res['R4'] else 'FAIL'}  "
               f"{len(rs) // 2} flash(es), {len(rs)} swing(s)")
    for a, w, b, d in rs[:20]: out.append(f"   red swing {a:7.3f} -> {b:7.3f} s  d {d:+.3f}")
    if not res["R4"]: marks.append((rs[0][0], rs[-1][2]))

    ok = all(res.values())
    out.append(f"\nOVERALL: {'PASS' if ok else 'FAIL'}  (" + ", ".join(f"{k} {'PASS' if v else 'FAIL'}" for k, v in res.items())
               + f"; {len(down)} darkening warning(s))\n")
    out.append("mean luminance (# = range in column), W = near-white above limit, ^ = failing span, d = darkening warning")
    out.append(ascii_plot(ts, L, nw, limit, [m for m in marks if m[0] is not None], warns))
    res["warnings"] = len(down)
    return ok, "\n".join(out), res


def synth(fn, dur=3.0, fps=30, white=None, noise=0.004, seed=1):
    rnd = random.Random(seed); fr = []
    for k in range(int(dur * fps)):
        t = (k + 0.5) / fps; L = min(1.0, max(0.0, fn(t) + rnd.uniform(-noise, noise)))
        fr.append({"t": round(t, 4), "L": L, "nw": (white(t) if white else (0.6 if L > 0.9 else 0.0)), "red": 0.0, "dup": 0})
    return {"fps": fps, "frames": fr}


def red_case():
    d = synth(lambda t: 0.3)
    for f in d["frames"]: f["red"] = 0.2 if int(f["t"] * 8) % 2 else 0.0
    return d


def saw(n):
    """n gentle-rise (0.15 over 0.24 s), instant-drop pulses from t = 1.0 s, every 0.3 s: n flashes within 1 s."""
    def f(t):
        k = int((t - 1.0) // 0.3)
        if t < 1.0 or k >= n: return 0.3
        u = (t - 1.0) - 0.3 * k
        return 0.3 + 0.15 * min(1.0, u / 0.24) if u < 0.24 else 0.3
    return f


def selftest():
    ramp = lambda t, a, b, t0, t1: a + (b - a) * min(1, max(0, (t - t0) / (t1 - t0)))
    slow_white = lambda t: ramp(t, 0.3, 0.92, 0.2, 1.4) if t < 1.9 else ramp(t, 0.92, 0.3, 1.9, 3.1)
    # name, data, overall PASS?, rules that must FAIL, minimum darkening warnings
    cases = [
        ("a steady light", synth(lambda t: 0.35), True, (), 0),
        ("b slow 1 s ramp 0.2->0.6", synth(lambda t: ramp(t, 0.2, 0.6, 1.0, 2.0)), True, (), 0),
        ("c 2 Hz gentle pulse 0.06 p-p", synth(lambda t: 0.4 + 0.03 * math.sin(4 * math.pi * t)), True, (), 0),
        ("c2 1 Hz pulse 0.20 p-p (1 flash/s)", synth(lambda t: 0.4 + 0.10 * math.sin(2 * math.pi * t)), True, (), 0),
        ("c3 2 Hz pulse 0.20 p-p (rise too fast)", synth(lambda t: 0.4 + 0.10 * math.sin(4 * math.pi * t)), False, ("R2",), 0),
        ("d 6 Hz strobe 0.3 p-p", synth(lambda t: 0.3 + 0.3 * (int(t * 12) % 2)), False, ("R1", "R2"), 0),
        ("e single sharp flash 0.3->0.8, 2 frames", synth(lambda t: 0.8 if 1.5 <= t < 1.567 else 0.3), False, ("R2",), 1),
        ("f white-out 0.5 s", synth(lambda t: 0.95 if 1.0 <= t < 1.5 else 0.3), False, ("R2", "R3"), 1),
        ("g slow white-out to 0.92 (60 % near-white)", synth(slow_white), False, ("R3",), 0),
        ("h red 4 Hz flash at steady L", red_case(), False, ("R4",), 0),
        ("i single fast darkening 0.43->0.11", synth(lambda t: 0.43 if t < 1.5 else 0.11), True, (), 1),
        ("j single fast brightening 0.11->0.43", synth(lambda t: 0.11 if t < 1.5 else 0.43), False, ("R2",), 0),
        ("k near-white baseline 3 % rising to 6 %", synth(lambda t: 0.4, white=lambda t: 0.06 if 1.2 <= t < 2.2 else 0.03), True, (), 0),
        ("l near-white baseline 3 %, 12 % for 0.3 s", synth(lambda t: 0.4, white=lambda t: 0.12 if 1.5 <= t < 1.8 else 0.03), False, ("R3",), 0),
        ("m exactly 2 flashes in 1 s", synth(saw(2)), True, (), 2),
        ("n 3 flashes in 1 s", synth(saw(3)), False, ("R1",), 3),
    ]
    bad = 0
    for name, data, want, fails, nwarn in cases:
        ok, rep, res = check(data, None, name)
        good = ok == want and all(not res[r] for r in fails) and res["warnings"] >= nwarn
        if not want and set(fails) and set(fails) != {k for k in ("R1", "R2", "R3", "R4") if not res[k]}: good = False
        bad += not good
        rl = " ".join(f"{k}={'P' if res[k] else 'F'}" for k in ("R1", "R2", "R3", "R4"))
        print(f"{'ok ' if good else 'BAD'} {name:44s} expect {'PASS' if want else 'FAIL'} got {'PASS' if ok else 'FAIL'}  [{rl} warn={res['warnings']}]")
    sw = swings([0, 1, 2, 3, 4, 5], [0.1, 0.25, 0.1, 0.12, 0.3, 0.29], 0.1)
    assert [round(d, 2) for _, _, _, d in sw] == [0.15, -0.15, 0.2], sw
    print("ok  zigzag unit check (0.1,.25,.1,.12,.3 -> +0.15,-0.15,+0.20)")
    print(f"selftest: {len(cases) + 1 - bad}/{len(cases) + 1} ok" + ("" if not bad else "  FAILED"))
    return bad == 0


class Handler(SimpleHTTPRequestHandler):
    out_dir = "."

    def do_POST(self):
        m = re.fullmatch(r"/save\?name=([A-Za-z0-9_.-]+\.(?:png|jpg|jpeg|json|txt))", self.path)
        if not m or ".." in m.group(1):
            self.send_error(400, "name must be [A-Za-z0-9_.-]+.(png|jpg|json|txt)"); return
        n = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(n)
        os.makedirs(self.out_dir, exist_ok=True); p = os.path.join(self.out_dir, m.group(1))
        with open(p, "wb") as f: f.write(body)
        msg = f"{p} ({n} bytes)".encode(); self.send_response(200)
        self.send_header("Content-Length", str(len(msg))); self.end_headers(); self.wfile.write(msg)


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        sys.exit(0 if selftest() else 1)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("json"); c.add_argument("--baseline"); c.add_argument("--out")
    s = sub.add_parser("serve"); s.add_argument("--port", type=int, default=8765)
    s.add_argument("--out-dir", default=os.path.join(root, "evidence", "2026-11-16", "m11"))
    a = ap.parse_args()
    if a.cmd == "serve":
        Handler.out_dir = os.path.abspath(a.out_dir)
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), partial(Handler, directory=root))
        print(f"serving {root} on http://127.0.0.1:{a.port}/  (POST /save -> {Handler.out_dir})", flush=True)
        srv.serve_forever()
    data = json.load(open(a.json, encoding="utf-8"))
    ok, rep, _ = check(data, tuple(map(float, a.baseline.split(","))) if a.baseline else None, os.path.basename(a.json))
    print(rep)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(rep + "\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
