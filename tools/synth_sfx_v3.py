"""Hatch a City: Void Legendary reveal + city wall build audio (B64, M13 Part 3), synthesised from code.

Python standard library only. Reuses the helpers of tools/synth_sfx.py (v1) and tools/synth_sfx_v2.py (glass,
bandpass, scaled); neither file nor their sets are touched. Deterministic (fixed seed per cue name). Every sound here
is ORIGINAL (made by this code, no samples), cleared for the game, and UNHEARD: nobody has listened to these files.
Same family: F major, 44.1 kHz, 16-bit, mono, peak -3 dBFS, 5 ms fades. Cue names: docs/M13_PART3_CONTRACT.md s3.

Key: the Legendary sting (hatch_v1/hatch_sting_legendary) is F major, motif C5-F5-A5-C6 (first note C5, the
dominant). The six Void ticks climb the F major scale D5-E5-F5-G5-A5-Bb5, so the next step of the run is C: the
sting enters on C5 (same pitch class, an octave down, with its thump) and its held top note C6 (+0.48 s) is the
literal next step above tick 6 (Bb5).

Output: art/audio/void_v1/<cue>.wav + MANIFEST.txt

Usage:
  python tools/synth_sfx_v3.py             # render all cues, print the table
  python tools/synth_sfx_v3.py selfcheck   # re-read every file: format, length, peak -3 / no clipping, RMS inside the
                                           # hatch_v2 range, no DC, faded ends, silence trimmed, clean cut (void_charge),
                                           # byte-identical re-render, rising tick fundamentals
  python tools/synth_sfx_v3.py mix         # B64_scratch/: void_reveal_mix.wav, wall_build_mix.wav + 50 ms profiles
"""

from __future__ import annotations

import array
import hashlib
import math
import os
import random
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth_sfx as v1  # noqa: E402
from synth_sfx import (SR, TAU, PEAK_DB, FADE_S, midi, ns, buf, mix, noise, lowpass, highpass, partials, mallet,  # noqa: E402
                       bell, table, osc, knock, thump, air, delay, fit, to_pcm, read, db)
from synth_sfx_v2 import glass, bandpass, scaled, norm1  # noqa: E402

ROOT = v1.ROOT
OUT = os.path.join(ROOT, "art", "audio", "void_v1")
SCRATCH = os.path.join(ROOT, "B64_scratch")
SEED = 20261118

F3, C4, F4, G4, A4, C5, D5, E5, F5, G5, A5, BB5, C6, D6, F6, G6, A6, C7, D7, F7 = (
    53, 60, 65, 67, 69, 72, 74, 76, 77, 79, 81, 82, 84, 86, 89, 91, 93, 96, 98, 101)
TICKS = (D5, E5, F5, G5, A5, BB5)
NOTE = {53: "F3", 60: "C4", 65: "F4", 67: "G4", 69: "A4", 72: "C5", 74: "D5", 76: "E5", 77: "F5", 79: "G5",
        81: "A5", 82: "Bb5", 84: "C6", 86: "D6", 89: "F6", 91: "G6", 93: "A6", 96: "C7", 98: "D7", 101: "F7"}


def grains(rng, sec, n, lo, hi, gain):
    """A few tiny band-limited noise grains (stone grit), spread over `sec`."""
    out = buf(sec + 0.02)
    for _ in range(n):
        g = noise(ns(0.006), rng)
        g = lowpass(highpass(g, lo), hi)
        g = array.array("d", (v * math.exp(-i / (0.0015 * SR)) for i, v in enumerate(g)))
        mix(out, g, rng.uniform(0, sec), gain * rng.uniform(0.4, 1.0))
    return out


# --- Void Legendary reveal -----------------------------------------------------------------------------------------

def cue_void_charge(rng):
    """EXACT 1.40 s: starry inward swell. Soft F/C fifth pad, reversed glass notes A5 / C6 / F6 swelling INTO their
    peaks (the last one at 1.40 s: a clean cut for the lid), twinkles thickening, air opening. High-passed 160 Hz."""
    T = 1.4
    out = buf(T)
    sw = lambda t: 0.25 + 0.75 * (t / T) ** 1.6
    for n, g, ph in ((F4, 0.16, 0.0), (C5, 0.12, 0.3)):
        for cents in (-4, 4):
            mix(out, osc(table([1, 0, 0.12]), midi(n) * 2 ** (cents / 1200), T, sw, vib=0.003, vib_hz=4.5, phase=ph), 0, g)
    for n, end, length, g in ((A5, 0.75, 0.6, 0.3), (C6, 1.08, 0.7, 0.36), (F6, 1.40, 0.9, 0.44)):
        r = glass(midi(n), length, decay=length * 0.35)
        r.reverse()  # swells inward to its peak
        mix(out, r, end - length, g)
    t = 0.1
    while t < T - 0.06:  # twinkles: sparse at first, denser toward the end
        n = rng.choice((F6, G6, A6, C7))
        mix(out, glass(midi(n), 0.12, decay=0.035), t, 0.05 + 0.1 * (t / T))
        t += 0.16 - 0.1 * (t / T) + rng.uniform(0, 0.03)
    mix(out, air(T, rng, lambda t: 500 + 3500 * (t / T) ** 2, lambda t: 0.25 * (t / T) ** 2), 0, 1.0)
    return highpass(out, 160)


def cue_void_lid(rng):
    """0.35 s: soft hinge-and-whoosh. Felt-soft wood knock F4, a small rising 'tilt' glide F4 -> C5, a band-limited
    whoosh swelling to 120 ms, one faint glass C6 for the stars."""
    sec = 0.35
    out = buf(sec)
    mix(out, lowpass(knock(midi(F4), 0.12, rng), 1800), 0, 0.45)
    gl = osc(table([1, 0.15]), lambda t: midi(F4) * 2 ** (7 / 12 * t / 0.12), 0.12, lambda t: math.sin(math.pi * t / 0.12))
    mix(out, lowpass(gl, 1500), 0.01, 0.16)
    hump = lambda t: (t / 0.12) ** 1.5 if t < 0.12 else math.exp(-(t - 0.12) / 0.06)
    mix(out, air(0.34, rng, lambda t: 600 + 2400 * math.sin(math.pi * min(t, 0.3) / 0.3), hump), 0.005, 0.55)
    mix(out, glass(midi(C6), 0.3, decay=0.08), 0.06, 0.1)
    return highpass(lowpass(lowpass(out, 5000), 6000), 150)


def cue_void_tick(k: int):
    def make(rng):
        sig = k == 6
        sec = 0.25 if sig else 0.22
        f = midi(TICKS[k - 1])
        out = buf(sec)
        mix(out, glass(f, sec, decay=0.08 if sig else 0.055), 0, 0.8)
        mix(out, mallet(f, sec, decay=0.04, bright=0.8), 0, 0.3)  # the pluck
        tap = highpass(lowpass(noise(ns(0.004), rng), 6000), 2000)
        mix(out, scaled(tap, lambda t: math.exp(-t / 0.0008)), 0, 0.12)
        if sig:  # the signature piece: a chorused second voice (+7 cents) and a soft octave above, a little longer
            mix(out, glass(f * 2 ** (7 / 1200), sec, decay=0.09), 0.003, 0.35)
            mix(out, glass(f * 2, sec, decay=0.06), 0.006, 0.18)
        return delay(out, 0.06, 0.15, 0.12, 4000)[:ns(sec)]
    return make


def cue_void_sparkle(rng):
    """0.8 s: light rising glitter: 12 glass pings climbing the F pentatonic C6 -> F7 over 0.55 s (quieter at the
    top), a little high air; low-passed 7 kHz (gentle highs), high-passed 400 Hz."""
    sec = 0.8
    out = buf(sec)
    ladder = [C6, D6, F6, G6, A6, C7, D7, F7]
    for j in range(12):
        u = j / 11
        at = 0.55 * u ** 0.85 + rng.uniform(0, 0.012)
        n = ladder[min(len(ladder) - 1, int(u * (len(ladder) - 1) + rng.uniform(0, 1.2)))]
        mix(out, glass(midi(n), sec - at, decay=rng.uniform(0.035, 0.065)), at, 0.32 - 0.14 * u)
    mix(out, highpass(air(0.7, rng, 6000, lambda t: math.sin(math.pi * t / 0.7) ** 2), 2000), 0, 0.1)
    return highpass(lowpass(delay(out, 0.09, 0.25, 0.2, 4500)[:ns(sec)], 7000), 400)


# --- City wall build -----------------------------------------------------------------------------------------------

def stone_hit(rng, f, sec, tau=0.025, modes=((1.0, 1.0), (1.58, 0.6), (2.37, 0.35))):
    """Stone 'clack': a 3 ms noise burst rung through a few inharmonic resonators, plus a dry knock at f."""
    n = ns(sec)
    burst = noise(n, rng)
    for i in range(n):
        burst[i] *= math.exp(-i / (0.0008 * SR)) if i < ns(0.003) else 0.0
    out = array.array("d", bytes(8 * n))
    for ratio, g in modes:
        fr = f * ratio * (1 + rng.uniform(-0.01, 0.01))
        mix(out, norm1(bandpass(burst, fr, q=math.pi * fr * tau)), 0, g)
    mix(out, norm1(lowpass(highpass(burst, 800), 4000)), 0, 0.35)  # the click of contact
    mix(out, knock(f, sec, rng), 0, 0.4)
    return out


def cue_wall_post(rng):
    """0.30 s: soft stone thud. Thump 140 -> 80 Hz with a 5 ms attack (low end kept modest), stone body knocks
    F3 / C4 and a 400 Hz stone mode (what a phone speaker plays), a little grit."""
    sec = 0.3
    out = buf(sec)
    mix(out, lowpass(scaled(thump(sec, 170, 110), lambda t: min(1.0, t / 0.005)), 600), 0, 0.35)
    mix(out, lowpass(knock(midi(F3), 0.2, rng), 1500), 0.001, 0.55)
    mix(out, lowpass(knock(midi(C4), 0.15, rng), 1800), 0.003, 0.35)
    mix(out, stone_hit(rng, 400, 0.2, tau=0.04), 0.002, 0.3)
    mix(out, grains(rng, 0.06, 6, 1200, 3500, 0.08), 0.008, 1.0)
    return highpass(highpass(out, 120), 120)


BAY_NOTES = (G4, A4, C5, D5)


def cue_wall_bay(k: int):
    def make(rng):
        sec = (0.16, 0.15, 0.14, 0.13)[k - 1]
        f = midi(BAY_NOTES[k - 1])
        out = stone_hit(rng, f, sec, tau=0.022)
        return highpass(lowpass(out, 5000), 200)
    return make


def cue_wall_arch(rng):
    """0.45 s: heavier, satisfying set-down: thump, F3 / C4 knocks, grit, a small settle clack at 70 ms and a soft
    warm F4 / C5 / F5 bloom (the 'done' feeling, in the family key)."""
    sec = 0.45
    out = buf(sec)
    mix(out, lowpass(scaled(thump(0.4, 160, 105), lambda t: min(1.0, t / 0.006)), 600), 0, 0.4)
    mix(out, lowpass(knock(midi(F3), 0.22, rng), 1600), 0.001, 0.6)
    mix(out, lowpass(knock(midi(C4), 0.18, rng), 2000), 0.004, 0.35)
    mix(out, stone_hit(rng, 350, 0.25, tau=0.05), 0.002, 0.3)
    mix(out, grains(rng, 0.1, 9, 1000, 3000, 0.08), 0.01, 1.0)
    mix(out, stone_hit(rng, midi(A4), 0.12, tau=0.02), 0.07, 0.18)  # settle
    for n, g in ((F4, 0.2), (C5, 0.15)):
        mix(out, mallet(midi(n), 0.4, decay=0.14, bright=0.5), 0.015, g)
    mix(out, bell(midi(F5), 0.4, decay=0.15, bright=0.4), 0.02, 0.1)
    return highpass(highpass(delay(out, 0.08, 0.2, 0.12, 2500)[:ns(sec)], 120), 120)


def cue_wall_ring(rng):
    """0.90 s: soft chime swell as the ground ring spreads: F5 / A5 / C6 bells with an 80 ms attack entering 30 ms
    apart, a glass F6 on top, a faint airy swell, a short echo."""
    sec = 0.9
    out = buf(sec)
    for j, (n, g) in enumerate(((F5, 0.4), (A5, 0.32), (C6, 0.3))):
        tone = partials(midi(n), sec, [(1.0, 1.0, 0.35), (1.003, 0.3, 0.35), (2.0, 0.3, 0.2), (2.76, 0.08, 0.1)], 0.08)
        mix(out, tone, 0.03 * j, g)
    mix(out, partials(midi(F6), sec, [(1.0, 1.0, 0.25), (2.0, 0.15, 0.1)], 0.06), 0.09, 0.14)
    mix(out, air(0.6, rng, 2500, lambda t: 0.5 * math.sin(math.pi * t / 0.6) ** 2), 0, 0.12)
    return highpass(delay(out, 0.12, 0.3, 0.22, 3500)[:ns(sec)], 200)


# --- registry ------------------------------------------------------------------------------------------------------
# name -> (maker, (min s, max s), exact?, designed pitch, Sfx row (volume, fallback, motion-only), purpose)
CUES = {
    "void_charge": (cue_void_charge, (1.4, 1.4), True, "F4/C5 pad, A5-C6-F6", (0.35, "hatch_buildup_legendary", True),
                    "void charge 0-1.40 s: inward starry swell, clean cut at 1400 ms"),
    "void_lid": (cue_void_lid, (0.3, 0.35), False, "F4 knock, F4->C5", (0.35, "hatch_pop", True),
                 "lid hinges back: soft knock, tilt glide, whoosh"),
}
for _k in range(1, 7):
    CUES[f"void_tick_{_k}"] = (cue_void_tick(_k), (0.15, 0.25 if _k == 6 else 0.22), False, NOTE[TICKS[_k - 1]],
                               (round(0.23 + 0.01 * _k + (0.01 if _k == 6 else 0), 2), f"star_tick_{min(_k, 5)}", True),
                               f"piece {_k} pops in: plucked glass {NOTE[TICKS[_k - 1]]}" + (" + F6 + Bb4 (signature)" if _k == 6 else ""))
CUES.update({
    "void_sparkle": (cue_void_sparkle, (0.7, 0.8), False, "C6..F7 rising", (0.3, "signature_glint", True),
                     "sparkle rising off the last piece: glass glitter C6 -> F7"),
    "wall_post": (cue_wall_post, (0.25, 0.3), False, "F3/C4 body", (0.35, "building_land", True),
                  "gate post rises: soft stone thud"),
})
for _k in range(1, 5):
    CUES[f"wall_bay_{_k}"] = (cue_wall_bay(_k), (0.12, 0.18), False, NOTE[BAY_NOTES[_k - 1]], (0.2, "place_settle", True),
                              f"wall bay pops up: stone clack, variant {_k} ({NOTE[BAY_NOTES[_k - 1]]})")
CUES.update({
    "wall_arch": (cue_wall_arch, (0.4, 0.45), False, "F3/C4 + F4-C5-F5", (0.4, "building_land", True),
                  "arch sets down on the gate posts: heavier thud + warm bloom"),
    "wall_ring": (cue_wall_ring, (0.8, 0.9), False, "F5-A5-C6 + F6", (0.3, "chime_common", False),
                  "ground ring spreads: soft chime swell"),
})

TRIM_DB = -60.0  # trailing samples below this (dBFS, after normalising) are cut, then the 5 ms fade


def finish3(x: array.array, exact: bool, max_s: float) -> array.array:
    x = fit(x, max_s)
    if not exact:
        pk = max(abs(v) for v in x) or 1.0
        thr = pk * 10 ** ((TRIM_DB - PEAK_DB) / 20)
        last = max(i for i, v in enumerate(x) if abs(v) > thr)
        x = x[:min(len(x), last + ns(FADE_S) + 1)]
    return v1.finish(x)


def render(name: str) -> bytes:
    maker, (lo, hi), exact = CUES[name][0], CUES[name][1], CUES[name][2]
    rng = random.Random(f"{SEED}:{name}")
    return to_pcm(finish3(maker(rng), exact, hi))


# --- analysis ------------------------------------------------------------------------------------------------------

def fundamental(x) -> tuple:
    """Autocorrelation pitch on 2048 samples starting 5 ms after the loudest 5 ms window. Returns (Hz, clarity 0..1);
    clarity = normalised autocorrelation at the chosen lag (low = noisy / inharmonic, the number means little)."""
    w = ns(0.005)
    starts = range(0, max(1, len(x) - w), w)
    s0 = max(starts, key=lambda s: sum(v * v for v in x[s:s + w])) + w
    seg = x[s0:s0 + 2048]
    if len(seg) < 1024:
        seg = x[max(0, len(x) - 2048):]
    n = len(seg)
    r0 = sum(v * v for v in seg) or 1e-12
    lo, hi = int(SR / 2500), int(SR / 70)
    r = [0.0] * (hi + 2)
    for lag in range(lo, hi + 2):
        r[lag] = sum(seg[i] * seg[i + lag] for i in range(n - lag)) / r0 * n / (n - lag)
    j = lo
    while j < hi and r[j] > 0:  # skip the zero-lag lobe
        j += 1
    best = max(range(j, hi + 1), key=lambda i: r[i])
    peak = r[best]
    for i in range(j, hi + 1):  # first lag reaching 90 % of the best (avoids octave-down errors)
        if r[i] >= 0.9 * peak and r[i] >= r[i - 1] and r[i] >= r[i + 1]:
            best = i
            break
    a, b, c = r[best - 1], r[best], r[best + 1]
    d = (a - c) / (2 * (a - 2 * b + c)) if (a - 2 * b + c) else 0.0
    return SR / (best + d), max(0.0, min(1.0, r[best]))


def note_name(f: float) -> str:
    m = 69 + 12 * math.log2(f / 440)
    names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    k = round(m)
    return f"{names[k % 12]}{k // 12 - 1}{(m - k) * 100:+.0f}c"


def band_shares(x) -> tuple:
    """Share of power below 150 Hz and above 6 kHz: 1024-point DFT (43 Hz bins) on the 4 loudest Hann frames."""
    N = 1024
    hann = [0.5 - 0.5 * math.cos(TAU * i / (N - 1)) for i in range(N)]
    frames = list(range(0, max(1, len(x) - N), N // 2)) or [0]
    frames.sort(key=lambda s: -sum(v * v for v in x[s:s + N]))
    cs = [math.cos(TAU * i / N) for i in range(N)]
    sn = [math.sin(TAU * i / N) for i in range(N)]
    low = high = tot = 0.0
    for s in frames[:4]:
        seg = x[s:s + N]
        seg = [v * h for v, h in zip(list(seg) + [0.0] * (N - len(seg)), hann)]
        for k in range(1, N // 2):
            re = im = 0.0
            for i, v in enumerate(seg):
                j = (k * i) % N
                re += v * cs[j]
                im -= v * sn[j]
            p = re * re + im * im
            hz = k * SR / N
            tot += p
            if hz < 150:
                low += p
            elif hz > 6000:
                high += p
    return (low / tot if tot else 0.0), (high / tot if tot else 0.0)


def measure(data) -> dict:
    a = v1.analyse(data)
    x = [v / 32768 for v in data]
    a["f0"], a["clar"] = fundamental(x)
    a["low"], a["high"] = band_shares(x)
    a["dc"] = sum(x) / len(x)
    a["clip"] = sum(1 for v in data if abs(v) >= 32767)
    lead_thr, tail_thr = 10 ** (-50 / 20) * 32768, 10 ** (TRIM_DB / 20) * 32768
    a["lead_ms"] = next(i for i, v in enumerate(data) if abs(v) > lead_thr) * 1000 / SR
    last = max(i for i, v in enumerate(data) if abs(v) > tail_thr)
    a["tail_ms"] = (len(data) - 1 - last) * 1000 / SR
    e = v2_energies(x, 50, 10)
    a["end_gap"] = db(math.sqrt(max(e))) - db(math.sqrt(e[-1]))
    return a


def v2_energies(x, win_ms, hop_ms):
    c = [0.0]
    for v in x:
        c.append(c[-1] + v * v)
    w, h = ns(win_ms / 1000), ns(hop_ms / 1000)
    return [(c[i + w] - c[i]) / w for i in range(0, len(x) - w + 1, h)]


HEADER = (f"{'cue':<14} {'ms':>6} {'pk dB':>6} {'rms dB':>6} {'cent Hz':>7} {'f0 Hz':>7} {'f0 note':>9} {'clar':>4} "
          f"{'<150Hz':>6} {'>6kHz':>6}  {'envelope':<16}  designed")


def row(name: str, a: dict) -> str:
    return (f"{name:<14} {a['dur'] * 1000:6.1f} {a['peak']:6.2f} {a['rms']:6.2f} {a['centroid']:7.0f} {a['f0']:7.1f} "
            f"{note_name(a['f0']):>9} {a['clar']:4.2f} {a['low'] * 100:5.1f}% {a['high'] * 100:5.1f}%  [{a['spark']}]  {CUES[name][3]}")


V2_RMS = (-22.92, -14.96)  # hatch_v2 range (MANIFEST.txt)


def sfx_rows() -> str:
    lines = ["\tlocal VOID_V1 = { -- name = { volume, fallback cue, motion-only (skipped in reduced motion) }"]
    for name, c in CUES.items():
        vol, fb, mo = c[4]
        lines.append(f'\t\t{name} = {{ {vol}, "{fb}", {"true" if mo else "false"} }},')
    lines.append("\t}  -- SOURCES[name] = { \"rbxasset://HAC/audio/void_v1/\" .. name .. \".wav\" }")
    return "\n".join(lines)


def build(check: bool) -> None:
    os.makedirs(OUT, exist_ok=True)
    print(HEADER)
    rows, fails, hashes = [], [], []
    ticks_f0 = []
    for name, (_, (lo, hi), exact, pitch, sfx, purpose) in CUES.items():
        path = os.path.join(OUT, name + ".wav")
        if not check:
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(render(name))
        (ch, sw, sr, nfr), data = read(path)
        a = measure(data)
        r = row(name, a)
        print(r, flush=True)
        rows.append(r)
        hashes.append(f"{hashlib.sha256(data.tobytes()).hexdigest()[:16]}  {name}.wav")
        if name.startswith("void_tick_"):
            ticks_f0.append(a["f0"])
        if check:
            def need(ok, what):
                if not ok:
                    fails.append(f"{name}: {what}")
            need(ch == 1 and sw == 2 and sr == SR, f"format {ch}ch {sw * 8}bit {sr} Hz")
            if exact:
                need(nfr == ns(hi), f"length {nfr} samples, expected exactly {ns(hi)}")
            else:
                need(ns(lo) - 1 <= nfr <= ns(hi), f"length {nfr / SR:.4f} s outside {lo}..{hi} s")
            need(abs(a["peak"] - PEAK_DB) < 0.1, f"peak {a['peak']:.2f} dBFS (want -3)")
            need(a["clip"] == 0, f"{a['clip']} clipped samples")
            need(V2_RMS[0] - 0.5 <= a["rms"] <= V2_RMS[1] + 0.5, f"RMS {a['rms']:.2f} outside hatch_v2 range {V2_RMS}")
            need(abs(a["dc"]) < 0.001, f"DC offset {a['dc']:.5f}")
            need(abs(data[0]) <= 1 and abs(data[-1]) <= 1, f"ends not faded ({data[0]}, {data[-1]})")
            edge = ns(0.001)  # inside the 5 ms ramps the gain is <= 0.2 for the first / last 1 ms: no click
            lim = 0.25 * 32767 * 10 ** (PEAK_DB / 20)
            need(max(abs(v) for v in data[:edge]) <= lim and max(abs(v) for v in data[-edge:]) <= lim,
                 "first / last 1 ms above 25 % of peak (fade missing)")
            need(a["lead_ms"] <= 10.0, f"leading quiet {a['lead_ms']:.1f} ms (want <= 10)")
            need(a["tail_ms"] <= 10.0, f"trailing quiet {a['tail_ms']:.1f} ms below {TRIM_DB} dBFS (want <= 10)")
            need(a["low"] < 0.25, f"{a['low'] * 100:.0f}% of power below 150 Hz (want < 25%)")
            need(a["high"] < 0.05, f"{a['high'] * 100:.1f}% of power above 6 kHz (want < 5%)")
            if exact:
                need(a["end_gap"] <= 6.0, f"not a clean cut: last 50 ms {a['end_gap']:.1f} dB below the loudest")
            need(read(path)[1].tobytes() == render(name), "re-render differs (not deterministic)")
    rising = all(b > a * 1.04 for a, b in zip(ticks_f0, ticks_f0[1:]))
    notes = [f"void_charge: clean cut, last 50 ms {measure(read(os.path.join(OUT, 'void_charge.wav'))[1])['end_gap']:.1f} dB "
             f"below the loudest 50 ms",
             "void ticks f0: " + " < ".join(f"{f:.0f}" for f in ticks_f0) + (" (rising)" if rising else " (NOT RISING)")]
    for n in notes:
        print(n)
    if check:
        if not rising:
            fails.append("void ticks: fundamentals do not rise by at least a semitone-ish step")
        print(f"\nselfcheck: {len(CUES)} files, {len(fails)} failures")
        for f in fails:
            print("  FAIL", f)
        print("\nsha256 (first 16 hex):\n" + "\n".join(hashes))
        sys.exit(1 if fails else 0)
    with open(os.path.join(OUT, "MANIFEST.txt"), "w", encoding="utf-8", newline="\n") as m:
        m.write("Hatch a City Void reveal + city wall audio v1 (B64, M13 Part 3). ORIGINAL: synthesised by\n"
                "tools/synth_sfx_v3.py (helpers from tools/synth_sfx.py and synth_sfx_v2.py), no samples or third-party\n"
                "audio. Cleared for the game. STATUS: original, UNHEARD (nobody has listened yet).\n"
                "Re-generate: python tools/synth_sfx_v3.py ; verify: selfcheck ; previews: mix\n"
                f"Format: {SR} Hz, 16-bit, mono, peak {PEAK_DB} dBFS, 5 ms fades, tails trimmed at {TRIM_DB} dBFS. "
                f"Key: F major. Seed {SEED}.\n"
                "Ticks D5-E5-F5-G5-A5-Bb5 lead into the Legendary sting (C5-F5-A5-C6): next step after Bb is C.\n\n")
        m.write(HEADER + "\n" + "\n".join(rows) + "\n\n" + "\n".join(notes) + "\n\nsha256 (first 16 hex)\n"
                + "\n".join(hashes) + "\n\n")
        for name, c in CUES.items():
            m.write(f"{name}.wav  {c[5]}\n")
        m.write("\nSuggested Sfx.luau rows:\n" + sfx_rows() + "\n")
    print(f"\nwrote {len(CUES)} files + MANIFEST.txt to {os.path.relpath(OUT, ROOT)}")


# --- mix previews --------------------------------------------------------------------------------------------------

STING = os.path.join(ROOT, "art", "audio", "hatch_v1", "hatch_sting_legendary.wav")
STING_VOL = 0.45  # Sfx.luau HATCH_V1


def void_events():
    ev = [(0.0, "void_charge"), (1.4, "void_lid")]
    ev += [(1.6 + 0.25 * i, f"void_tick_{i + 1}") for i in range(6)]
    ev += [(3.1, "hatch_sting_legendary"), (3.35, "void_sparkle")]
    return ev


def wall_events():
    ev = [(0.0, "wall_post"), (0.12, "wall_post")]
    step = 0
    plan = [(0.25, 0.1, 4), (0.65, 1.1 / 8, 8), (1.75, 0.225, 4)]  # front 4+4, sides 2x8, back 4+4 (both ends inward)
    for start, dt, count in plan:
        for i in range(count):
            t = start + dt * i
            ev.append((t, f"wall_bay_{1 + step % 4}"))
            ev.append((t, f"wall_bay_{1 + (step + 2) % 4}"))
            step += 1
    ev += [(2.95, "wall_arch"), (3.0, "wall_ring")]
    return ev


def load(name):
    path = STING if name == "hatch_sting_legendary" else os.path.join(OUT, name + ".wav")
    vol = STING_VOL if name == "hatch_sting_legendary" else CUES[name][4][0]
    return [v / 32768 * vol for v in read(path)[1]]


def render_mix(events, sec):
    """Sum every cue at its Sfx volume (master 1). One voice per name, as Sfx.luau does: a new call of the same name
    cuts the old one (hard cut, the engine's restart). Returns the float mix and the cut points."""
    out = [0.0] * ns(sec)
    cuts = []
    events = sorted(events)
    for k, (t, name) in enumerate(events):
        x = load(name)
        o = ns(t)
        end = o + len(x)
        nxt = next((ns(t2) for t2, n2 in events[k + 1:] if n2 == name and ns(t2) > o), None)
        if nxt is not None and nxt < end:
            end = nxt
            cuts.append((t, name, (nxt - o) * 1000 / SR))
        for i in range(o, min(end, len(out))):
            out[i] += x[i - o]
    return out, cuts


def goertzel(x, f):
    w = TAU * f / SR
    c = 2 * math.cos(w)
    s1 = s2 = 0.0
    for v in x:
        s1, s2 = v + c * s1 - s2, s1
    return s1 * s1 + s2 * s2 - c * s1 * s2


def profile(out, events, cuts, title):
    lines = [title, f"{'t s':>5} {'rms dB':>7} {'pk dB':>6}  {'bar (rms, 1 # = 2 dB above -60)':<32} starts"]
    hop = ns(0.05)
    for i in range(0, len(out), hop):
        seg = out[i:i + hop]
        rms = math.sqrt(sum(v * v for v in seg) / len(seg))
        pk = max(abs(v) for v in seg)
        t0, t1 = i / SR, (i + hop) / SR
        st = [n for t, n in events if t0 - 1e-9 <= t < t1 - 1e-9]
        bar = "#" * max(0, int((db(rms) + 60) / 2))
        lines.append(f"{t0:5.2f} {db(rms):7.1f} {db(pk):6.1f}  {bar:<32} {' '.join(st)}")
    pk = max(abs(v) for v in out)
    lines.append(f"\nmix peak {db(pk):.2f} dBFS (limit {PEAK_DB} dBFS: {'OK' if db(pk) <= PEAK_DB else 'OVER'}); "
                 f"mix RMS {db(math.sqrt(sum(v * v for v in out) / len(out))):.1f} dBFS")
    lines.append("voice cuts (same name restarted before its file ended): "
                 + ("; ".join(f"{n} @ {t:.2f}s cut after {ms:.0f} ms" for t, n, ms in cuts) if cuts else "none"))
    return lines, db(pk)


def mix_main():
    os.makedirs(SCRATCH, exist_ok=True)
    report = []
    for fname, events, sec, title in (
            ("void_reveal_mix", void_events(), 5.4, "Void Legendary reveal preview (Sfx volumes, master 1)"),
            ("wall_build_mix", wall_events(), 4.0, "City wall build preview (Sfx volumes, master 1)")):
        out, cuts = render_mix(events, sec)
        lines, pk = profile(out, events, cuts, title)
        if fname == "void_reveal_mix":  # which F-major note is strongest 5..85 ms after each tick, IN THE MIX
            cand = list(range(62, 87))
            seen = []
            for t, n in events:
                if n.startswith("void_tick_") or n == "hatch_sting_legendary":
                    seg = out[ns(t + 0.005):ns(t + 0.085)]
                    best = max(cand, key=lambda m: goertzel(seg, midi(m)))
                    seen.append((t, n, best))
            lines.append("strongest note 5-85 ms after each event, measured in the mix: "
                         + ", ".join(f"{n} @{t:.2f}s -> {note_name(midi(m))[:-3]}" for t, n, m in seen))
            ms = [m for t, n, m in seen if n.startswith("void_tick_")]
            lines.append("ticks rise in the mix: " + ("YES" if all(b > a for a, b in zip(ms, ms[1:])) else "NO"))
        with wave.open(os.path.join(SCRATCH, fname + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(array.array("h", (max(-32767, min(32767, int(round(v * 32767)))) for v in out)).tobytes())
        with open(os.path.join(SCRATCH, fname + "_profile.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        report += lines[-4:] if fname == "void_reveal_mix" else lines[-2:]
        print(f"wrote {fname}.wav + {fname}_profile.txt (peak {pk:.2f} dBFS)")
    print("\n".join(report))
    print("\nSuggested Sfx.luau rows:\n" + sfx_rows())


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "mix":
        mix_main()
    else:
        build(arg == "selfcheck")
