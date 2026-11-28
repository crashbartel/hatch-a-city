"""Hatch a City: seller character sounds (SX1, M14 Part 5), synthesised from code.

Python standard library only. Reuses the helpers of tools/synth_sfx.py (v1), tools/synth_sfx_v2.py (glass) and the
analysis of tools/synth_sfx_v3.py (fundamental, band shares); none of those files or their sets are touched.
Deterministic (fixed seed per cue name). Every sound here is ORIGINAL (made by this code, no samples), cleared for the
game, and UNHEARD: nobody has listened to these files. Same family: F major, 44.1 kHz, 16-bit, mono, peak -3 dBFS,
5 ms fade in, 15 ms fade out. Cue names: docs/M14_PART5_CONTRACT.md s4 and s5 ("Sounds").

Output: art/audio/chars_v1/<cue>.wav + MANIFEST.txt

Usage:
  python tools/synth_sfx_chars_v1.py           # render all cues, print the table, write MANIFEST.txt
  python tools/synth_sfx_chars_v1.py --check   # re-read every file: format, length window, peak -3 / no clipping,
                                               # RMS, no DC, faded ends, quiet last 20 ms, little power below
                                               # 150 Hz, byte-identical re-render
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
from synth_sfx import (SR, TAU, PEAK_DB, FADE_S, midi, ns, buf, mix, noise, lowpass, highpass, partials,  # noqa: E402
                       knock, table, osc, fit, to_pcm, read, db)
from synth_sfx_v2 import glass  # noqa: E402
from synth_sfx_v3 import fundamental, band_shares, note_name, v2_energies  # noqa: E402

ROOT = v1.ROOT
OUT = os.path.join(ROOT, "art", "audio", "chars_v1")
SEED = 20261120
FADE_OUT_S = 0.015

A4, C5, F5, A5, C6, F6, A6, C7, F7 = 69, 72, 77, 81, 84, 89, 93, 96, 101


# --- helpers -------------------------------------------------------------------------------------------------------

def chirp(f0: float, f1: float, glide: float, sec: float, tau: float, attack: float = 0.002,
          harm: float = 0.0) -> array.array:
    """Sine whose pitch moves f0 -> f1 (exponential, time constant `glide`), decaying with `tau`.
    harm = level of a soft 2nd harmonic."""
    n = ns(sec)
    out = array.array("d", bytes(8 * n))
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = f1 + (f0 - f1) * math.exp(-t / glide)
        ph += TAU * f / SR
        out[i] = (math.sin(ph) + harm * math.sin(2 * ph)) * math.exp(-t / tau) * min(1.0, t / attack)
    return out


def soft_note(f: float, sec: float, attack: float, tau: float, droop: float = 0.0) -> array.array:
    """Rounded 'oo' voice (wooden-flute-ish): fundamental + faint 2nd/3rd, gentle attack, exponential decay; `droop`
    = semitones the pitch sags over the note (a sigh)."""
    tab = table([1.0, 0.22, 0.06])
    env = lambda t: min(1.0, t / attack) * math.exp(-max(0.0, t - attack) / tau)
    fr = (lambda t: f * 2 ** (-droop / 12 * (t / sec) ** 2)) if droop else f
    return osc(tab, fr, sec, env, vib=0.004, vib_hz=5.5)


# --- cues ----------------------------------------------------------------------------------------------------------

def cue_pip(rng):
    """0.16 s: Standard Eggs. A small egg-shell tap (knock at C6) with a tiny upward 'bwip' (A5 -> C6 chirp: the
    hint of a cluck), then a quieter bounce tap 70 ms later (a little higher, F6). Low-passed, no low end."""
    sec = 0.16
    out = buf(sec)
    mix(out, lowpass(knock(midi(C6), 0.08, rng), 3500), 0, 0.55)
    mix(out, chirp(midi(A5) * 0.94, midi(C6), 0.012, 0.09, 0.022, attack=0.003, harm=0.25), 0.002, 0.5)
    mix(out, lowpass(knock(midi(F6), 0.06, rng), 4000), 0.07, 0.22)  # bounce
    mix(out, chirp(midi(C6), midi(F6), 0.008, 0.05, 0.012, attack=0.002), 0.071, 0.16)
    return highpass(out, 250)


def cue_ting(rng):
    """0.60 s: Premium Eggs. One clean glass ting at A6 with a quiet C7/F7 shimmer that beats slowly (detuned pair)
    and dies away by ~0.5 s. No reverb tail, high-passed at 400 Hz."""
    sec = 0.60
    out = buf(sec)
    mix(out, glass(midi(A6), sec, decay=0.11), 0, 0.8)
    for n, det, g, dec in ((C7, 1.0, 0.16, 0.10), (C7, 1.0035, 0.12, 0.10), (F7, 1.0, 0.07, 0.06), (F7, 0.997, 0.05, 0.06)):
        mix(out, partials(midi(n) * det, sec - 0.012, [(1.0, 1.0, dec)], 0.006), 0.012, g)
    tick = highpass(lowpass(noise(ns(0.004), rng), 9000), 3000)  # the tiny contact click of the glass
    mix(out, array.array("d", (v * math.exp(-i / (0.0008 * SR)) for i, v in enumerate(tick))), 0, 0.12)
    return highpass(out, 400)


def drop(rng, f0: float, f1: float, gain: float) -> array.array:
    """One water drop: a sine that rises fast f0 -> f1 (the bubble), short decay, plus a faint wet tick."""
    out = chirp(f0, f1, 0.010, 0.10, 0.018, attack=0.0015)
    t = highpass(lowpass(noise(ns(0.006), rng), 6000), 1500)
    mix(out, array.array("d", (v * math.exp(-i / (0.001 * SR)) for i, v in enumerate(t))), 0, 0.15)
    return array.array("d", (v * gain for v in out))


def cue_plip(rng):
    """0.26 s: Garden Stall. Two water drops: 'plip' (rising ~700 -> 1400 Hz, ends near F6) and a smaller, higher
    one 130 ms later (ends near A6). High-passed at 300 Hz."""
    sec = 0.26
    out = buf(sec)
    mix(out, drop(rng, 700, midi(F6) * 0.98, 1.0), 0, 1.0)
    mix(out, drop(rng, 950, midi(A6) * 0.97, 0.55), 0.13, 1.0)
    return highpass(out, 300)


def cue_shrug(rng):
    """0.42 s: shared 'not enough'. A soft two-note 'oh well': D5 then C5 (a falling whole tone: the director's ruling,
    contract 5f 1: the first build's falling minor third C5 -> A4 could read as sad; was 'the playful
    'cuckoo' interval), rounded flute-ish voice, 15-20 ms attacks, the second note sags a quarter tone at its end.
    Low-passed at 2.5 kHz, high-passed at 200 Hz: no buzz, no low end."""
    sec = 0.42
    out = buf(sec)
    mix(out, soft_note(midi(74), 0.16, attack=0.015, tau=0.09), 0, 0.8)  # D5
    mix(out, soft_note(midi(C5), 0.29, attack=0.02, tau=0.075, droop=0.25), 0.13, 0.85)
    return highpass(lowpass(out, 2500), 200)


# name -> (maker, seconds, brief window (lo, hi) s, purpose)
CUES = {
    "char_pip": (cue_pip, 0.16, (0.15, 0.30),
                 "Standard Eggs shopkeeper: egg-shell tap C6 + tiny A5->C6 'bwip', bounce tap F6 at 70 ms"),
    "char_ting": (cue_ting, 0.60, (0.40, 0.80),
                  "Premium Eggs shopkeeper: glass ting A6 + slow-beating C7/F7 shimmer, no reverb tail"),
    "char_plip": (cue_plip, 0.26, (0.20, 0.50),
                  "Garden Stall gardener: two water drops, rising chirps ending near F6 then A6 (130 ms apart)"),
    "char_shrug": (cue_shrug, 0.42, (0.30, 0.50),
                   "shared 'not enough': soft falling D5 -> C5 'oh well', flute-ish, gentle sag at the end"),
}


def finish(x: array.array) -> array.array:
    """5 ms linear fade in, 15 ms linear fade out, then peak-normalise to -3 dBFS."""
    n = len(x)
    nfi, nfo = ns(FADE_S), ns(FADE_OUT_S)
    for i in range(nfi):
        x[i] *= i / nfi
    for i in range(nfo):
        x[n - 1 - i] *= i / nfo
    pk = max(abs(v) for v in x) or 1.0
    k = 10 ** (PEAK_DB / 20) / pk
    return array.array("d", (v * k for v in x))


def render(name: str) -> bytes:
    maker, sec = CUES[name][0], CUES[name][1]
    rng = random.Random(f"{SEED}:{name}")
    return to_pcm(finish(fit(maker(rng), sec)))


# --- analysis ------------------------------------------------------------------------------------------------------

def measure(data) -> dict:
    a = v1.analyse(data)
    x = [v / 32768 for v in data]
    a["f0"], a["clar"] = fundamental(x)
    a["low"], a["high"] = band_shares(x)
    a["dc"] = sum(x) / len(x)
    a["clip"] = sum(1 for v in data if abs(v) >= 32767)
    e = v2_energies(x, 20, 5)
    a["end20"] = db(math.sqrt(e[-1])) if e[-1] > 0 else -200.0  # RMS of the last 20 ms, dBFS
    a["first"], a["last"] = data[0], data[-1]
    return a


HEADER = (f"{'cue':<11} {'ms':>6} {'pk dB':>6} {'rms dB':>6} {'cent Hz':>7} {'f0 Hz':>7} {'f0 note':>9} {'clar':>4} "
          f"{'<150Hz':>6} {'>6kHz':>6} {'end20':>6} {'first':>5} {'last':>5}  envelope (16 RMS buckets)")


def row(name: str, a: dict) -> str:
    return (f"{name:<11} {a['dur'] * 1000:6.1f} {a['peak']:6.2f} {a['rms']:6.2f} {a['centroid']:7.0f} {a['f0']:7.1f} "
            f"{note_name(a['f0']):>9} {a['clar']:4.2f} {a['low'] * 100:5.1f}% {a['high'] * 100:5.1f}% "
            f"{a['end20']:6.1f} {a['first']:5d} {a['last']:5d}  [{a['spark']}]")


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    check = "--check" in sys.argv[1:]
    print(HEADER)
    rows, fails, hashes = [], [], []
    for name, (_, sec, (lo, hi), purpose) in CUES.items():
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
        if check:
            def need(ok, what):
                if not ok:
                    fails.append(f"{name}: {what}")
            need(ch == 1 and sw == 2 and sr == SR, f"format {ch}ch {sw * 8}bit {sr} Hz")
            need(nfr == ns(sec) and lo <= sec <= hi, f"length {nfr / SR:.4f} s (want {sec}, brief {lo}..{hi})")
            need(abs(a["peak"] - PEAK_DB) < 0.1 and a["peak"] <= -2.9, f"peak {a['peak']:.2f} dBFS (want -3)")
            need(a["clip"] == 0, f"{a['clip']} clipped samples")
            need(-30.0 <= a["rms"] <= -10.0, f"RMS {a['rms']:.2f} dBFS outside -30..-10")
            need(abs(a["dc"]) < 0.001, f"DC offset {a['dc']:.5f}")
            need(abs(data[0]) <= 1 and abs(data[-1]) <= 1, f"ends not faded ({data[0]}, {data[-1]})")
            need(a["end20"] <= -35.0, f"last 20 ms RMS {a['end20']:.1f} dBFS (want <= -35: no hanging tail)")
            need(a["low"] < 0.02, f"{a['low'] * 100:.1f}% of power below 150 Hz (want < 2%)")
            need(read(path)[1].tobytes() == render(name), "re-render differs (not deterministic)")
    if check:
        print(f"\ncheck: {len(CUES)} files, {len(fails)} failures")
        for f in fails:
            print("  FAIL", f)
        print("\nsha256 (first 16 hex):\n" + "\n".join(hashes))
        sys.exit(1 if fails else 0)
    with open(os.path.join(OUT, "MANIFEST.txt"), "w", encoding="utf-8", newline="\n") as m:
        m.write("Hatch a City seller character sounds v1 (SX1, M14 Part 5). ORIGINAL: synthesised by\n"
                "tools/synth_sfx_chars_v1.py (helpers from tools/synth_sfx.py, synth_sfx_v2.py, synth_sfx_v3.py), no\n"
                "samples or third-party audio. Cleared for the game. STATUS: original, UNHEARD (nobody has listened yet).\n"
                "Re-generate: python tools/synth_sfx_chars_v1.py ; verify: --check\n"
                f"Format: {SR} Hz, 16-bit, mono, peak {PEAK_DB} dBFS, 5 ms fade in, 15 ms fade out. Key: F major. "
                f"Seed {SEED}.\n"
                "f0 = autocorrelation pitch after the loudest 5 ms (clar = how tonal, 0..1); <150Hz / >6kHz = share of\n"
                "power; end20 = RMS of the last 20 ms (dBFS); first / last = first and last sample (16-bit).\n\n")
        m.write(HEADER + "\n" + "\n".join(rows) + "\n\nsha256 (first 16 hex)\n" + "\n".join(hashes) + "\n\n")
        for name, c in CUES.items():
            m.write(f"{name}.wav  original, synthesised by tools/synth_sfx_chars_v1.py  {c[3]}\n")
    print(f"\nwrote {len(CUES)} files + MANIFEST.txt to {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
