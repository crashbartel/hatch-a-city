"""Hatch a City: original hatch sound cues, synthesised from code (A07, M10).

Python 3 standard library only (wave, math, struct, random with a fixed seed, array). Deterministic: the same
script writes byte-identical files. Every sound here is ORIGINAL (made by this code, no samples, no third-party
audio), so it is cleared for the game. Nobody has listened to these files yet: they are "original, unheard"
until the owner plays them. Cues marked DRAFT are temp motifs, not final.

Output: art/audio/hatch_v1/<cue>.wav  (44.1 kHz, 16-bit, mono) + MANIFEST.txt
Family: one key, F major (F G A Bb C D E); soft mallets, bells, wood, warm brass, a little air.
Every file is peak-normalised to -3 dBFS with 5 ms linear fades at both ends.

Usage:
  python tools/synth_sfx.py           # render all cues and print the analysis table
  python tools/synth_sfx.py --check   # re-read every file: format, length, peak < 0 dBFS, non-silence,
                                      # silent ends, and byte-identical re-render (determinism)
"""

from __future__ import annotations

import array
import math
import os
import random
import struct
import sys
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "art", "audio", "hatch_v1")
SR = 44100
PEAK_DB = -3.0
FADE_S = 0.005
SEED = 20261116
TAU = 2 * math.pi


def midi(n: int) -> float:
    return 440.0 * 2 ** ((n - 69) / 12)


# F major note numbers used by the family
F2, F3, C4, F4, G4, A4, C5, D5, F5, G5, A5, C6, D6, F6, A6, C7 = 41, 53, 60, 65, 67, 69, 72, 74, 77, 79, 81, 84, 86, 89, 93, 96


def ns(sec: float) -> int:
    return int(round(sec * SR))


def buf(sec: float) -> array.array:
    return array.array("d", bytes(8 * ns(sec)))


def mix(dst: array.array, src, at: float = 0.0, gain: float = 1.0) -> None:
    o = ns(at)
    n = min(len(src), len(dst) - o)
    for i in range(n):
        dst[o + i] += src[i] * gain


def noise(n: int, rng: random.Random) -> array.array:
    return array.array("d", (rng.uniform(-1.0, 1.0) for _ in range(n)))


def lowpass(x, fc) -> array.array:
    """One-pole low-pass. fc = Hz or a function of time (s) -> Hz."""
    y, out = 0.0, array.array("d", bytes(8 * len(x)))
    fixed = not callable(fc)
    a = 1 - math.exp(-TAU * fc / SR) if fixed else 0.0
    for i, v in enumerate(x):
        if not fixed:
            a = 1 - math.exp(-TAU * fc(i / SR) / SR)
        y += a * (v - y)
        out[i] = y
    return out


def highpass(x, fc: float) -> array.array:
    lp = lowpass(x, fc)
    return array.array("d", (v - l for v, l in zip(x, lp)))


def partials(f: float, sec: float, parts, attack: float = 0.003, vib: float = 0.0) -> array.array:
    """Additive tone. parts = [(ratio, amp, decay_s)]; exponential decays, linear attack."""
    n = ns(sec)
    out = array.array("d", bytes(8 * n))
    na = max(1, ns(attack))
    for ratio, amp, dec in parts:
        fr = f * ratio
        if fr >= SR * 0.45:
            continue
        k = math.exp(-1 / (dec * SR))
        e, ph, w = amp, 0.0, TAU * fr / SR
        for i in range(n):
            a = e * (i / na if i < na else 1.0)
            if vib:
                ph += w * (1 + vib * math.sin(TAU * 5.0 * i / SR) * min(1.0, i / (0.25 * SR)))
                out[i] += a * math.sin(ph)
            else:
                out[i] += a * math.sin(w * i)
            e *= k
    return out


def mallet(f: float, sec: float, decay: float = 0.18, bright: float = 1.0) -> array.array:
    """Soft marimba-like mallet: fundamental + the 3.93 and 9.2 bar modes, short felt click."""
    return partials(f, sec, [(1.0, 1.0, decay), (3.93, 0.22 * bright, decay * 0.25), (9.2, 0.05 * bright, decay * 0.08)], 0.003)


def bell(f: float, sec: float, decay: float = 0.5, bright: float = 1.0) -> array.array:
    """Warm bell: near-harmonic low partials (a slight beat on the fundamental) and soft inharmonic upper ones."""
    return partials(f, sec, [
        (1.0, 1.0, decay), (1.004, 0.35, decay), (2.0, 0.42, decay * 0.6), (2.76, 0.22 * bright, decay * 0.4),
        (5.4, 0.09 * bright, decay * 0.22), (8.93, 0.035 * bright, decay * 0.12)], 0.004)


_TABLES: dict = {}


def table(harm) -> array.array:
    key = tuple(harm)
    if key not in _TABLES:
        n = 2048
        t = array.array("d", (sum(a * math.sin(TAU * (k + 1) * i / n) for k, a in enumerate(harm) if a) for i in range(n)))
        m = max(abs(v) for v in t)
        _TABLES[key] = array.array("d", (v / m for v in t))
    return _TABLES[key]


def osc(tab, f, sec: float, env, vib: float = 0.0, vib_hz: float = 5.0, phase: float = 0.0) -> array.array:
    """Wavetable oscillator. f = Hz or function of t; env = function of t -> amplitude."""
    n, L = ns(sec), len(tab)
    out = array.array("d", bytes(8 * n))
    ph = phase * L
    fixed = not callable(f)
    for i in range(n):
        t = i / SR
        fr = f if fixed else f(t)
        if vib:
            fr *= 1 + vib * math.sin(TAU * vib_hz * t) * min(1.0, t / 0.3)
        j = int(ph)
        fpart = ph - j
        out[i] = env(t) * (tab[j % L] * (1 - fpart) + tab[(j + 1) % L] * fpart)
        ph += fr * L / SR
    return out


def adsr(a: float, d: float, s: float, hold: float, r: float):
    """Envelope function: attack a, decay d to sustain s, held until `hold` (s), release r."""
    def e(t):
        if t < a:
            return t / a
        if t < a + d:
            return 1 - (1 - s) * (t - a) / d
        if t < hold:
            return s
        return max(0.0, s * (1 - (t - hold) / r))
    return e


BRASS = [1 / (k ** 1.5) for k in range(1, 11)]  # warm saw-ish, 10 harmonics


def brass(f: float, sec: float, hold: float, attack: float = 0.03, vib: float = 0.003) -> array.array:
    """Soft horn: saw-ish wavetable through a low-pass that opens with the envelope (brighter when louder)."""
    env = adsr(attack, 0.12, 0.7, hold, max(0.05, sec - hold))
    raw = osc(table(BRASS), f, sec, env, vib=vib)
    return lowpass(raw, lambda t: f * 1.5 + f * 4.5 * env(t))


def knock(f: float, sec: float, rng: random.Random) -> array.array:
    """Wood knock on a shell: a short pitch-dropping body tone, a second mode and a tiny filtered noise tap."""
    n = ns(sec)
    out = array.array("d", bytes(8 * n))
    ph = 0.0
    for i in range(n):
        t = i / SR
        fr = f * (1 + 0.15 * math.exp(-t / 0.008))
        ph += TAU * fr / SR
        out[i] = math.exp(-t / 0.022) * (math.sin(ph) + 0.35 * math.sin(2.31 * ph) * math.exp(-t / 0.008))
    tap = noise(ns(0.012), rng)
    tap = lowpass(highpass(tap, f * 1.5), f * 5)
    for i in range(len(tap)):
        out[i] += 0.6 * tap[i] * math.exp(-i / (0.0025 * SR))
    return out


def thump(sec: float = 0.3, f0: float = 130.0, f1: float = 52.0) -> array.array:
    """Low soft drum: sine sweeping f0 -> f1, ~0.12 s decay."""
    n = ns(sec)
    out = array.array("d", bytes(8 * n))
    ph = 0.0
    for i in range(n):
        t = i / SR
        ph += TAU * (f1 + (f0 - f1) * math.exp(-t / 0.03)) / SR
        out[i] = math.sin(ph) * math.exp(-t / 0.12) * min(1.0, t / 0.002)
    return out


def air(sec: float, rng: random.Random, fc, env) -> array.array:
    x = lowpass(noise(ns(sec), rng), fc)
    x = highpass(x, 150)
    return array.array("d", (v * env(i / SR) for i, v in enumerate(x)))


def delay(x: array.array, sec: float, fb: float, wet: float, lp: float = 3000.0, tail: float = 0.0) -> array.array:
    """Feedback delay with a low-pass in the loop (each repeat is softer and darker). Adds `tail` s of length."""
    n = len(x) + ns(tail)
    d = ns(sec)
    line = array.array("d", bytes(8 * n))
    out = array.array("d", bytes(8 * n))
    a = 1 - math.exp(-TAU * lp / SR)
    y = 0.0
    for i in range(n):
        dry = x[i] if i < len(x) else 0.0
        back = line[i - d] if i >= d else 0.0
        y += a * (back - y)
        line[i] = dry + fb * y
        out[i] = dry + wet * y
    return out


def fit(x: array.array, sec: float) -> array.array:
    n = ns(sec)
    if len(x) >= n:
        return x[:n]
    return x + array.array("d", bytes(8 * (n - len(x))))


# --- cues ----------------------------------------------------------------------------------------------------------

def cue_tap(k: int):
    def make(rng):
        f = midi((C5, D5, F5)[k - 1])
        sec = (0.10, 0.11, 0.12)[k - 1]
        return fit(knock(f, sec, rng), sec)
    return make


def cue_crack(k: int):
    def make(rng):
        sec = (0.22, 0.25, 0.28)[k - 1]
        out = buf(sec)
        # dry crack: 3 / 4 / 5 tiny band-passed noise impulses inside the first 30 ms
        for j in range(2 + k):
            at = 0.002 + 0.028 * j / (1 + k) + rng.uniform(0, 0.003)
            b = noise(ns(0.02), rng)
            b = lowpass(highpass(b, 1200), 4500)
            g = 0.9 - 0.12 * j
            mix(out, array.array("d", (v * math.exp(-i / (0.004 * SR)) for i, v in enumerate(b))), at, g)
        mix(out, knock(midi((F4, G4, A4)[k - 1]), 0.12, rng), 0.0, 0.45)  # shell body under the crack
        tick = partials(midi((F6, A6, C7)[k - 1]), 0.08, [(1.0, 1.0, 0.014), (2.0, 0.25, 0.006)], 0.001)
        mix(out, tick, 0.012, 0.35)  # tiny bright tick, rising per crack
        return delay(out, 0.045, 0.15, 0.12, 2500)[:ns(sec)]
    return make


def cue_pop(rng):
    sec = 0.35
    out = buf(sec)
    n = ns(0.12)
    blo = array.array("d", bytes(8 * n))
    ph = 0.0
    for i in range(n):  # cork "bloop": a quick upward sweep 330 -> 990 Hz
        t = i / SR
        ph += TAU * (330 + 660 * (1 - math.exp(-t / 0.018))) / SR
        blo[i] = math.sin(ph) * math.exp(-t / 0.03) * min(1.0, t / 0.002)
    mix(out, blo, 0.0, 0.8)
    mix(out, air(0.05, rng, 3000, lambda t: math.exp(-t / 0.01)), 0.0, 0.35)
    mix(out, mallet(midi(F5), 0.3, decay=0.09), 0.012, 0.55)
    mix(out, mallet(midi(C6), 0.25, decay=0.07, bright=0.6), 0.05, 0.3)
    return delay(out, 0.07, 0.2, 0.15, 3000)[:ns(sec)]


def cue_reveal_common(rng):
    sec = 0.6
    out = buf(sec)
    mix(out, bell(midi(C6), 0.6, decay=0.13), 0.0, 0.8)
    mix(out, bell(midi(F6), 0.46, decay=0.13), 0.14, 0.9)
    return delay(out, 0.12, 0.25, 0.2, 3500)[:ns(sec)]


def cue_buildup_legendary(rng):
    sec = 1.2  # EXACT (lead ruling R-H5; was 1.6): ends on a clean cut at 1200 ms so the sting can land on it
    T = sec
    out = buf(sec)
    # accelerating bell arpeggio up the F major chord, softer early, louder late
    chord = [F5, A5, C6, F6, A6, C7]
    t, gap, i = 0.0, 0.17, 0
    while t < T - 0.03:
        f = midi(chord[i % len(chord)])
        g = 0.12 + 0.38 * (t / T) ** 1.5
        mix(out, bell(f, min(0.4, T - t), decay=0.12, bright=0.7), t, g)
        t += gap
        gap = max(0.045, gap * 0.88)
        i += 1
    # warm pad F4 + C5 swelling in, with a gentle 6 Hz shimmer
    sw = lambda t: (t / T) ** 2 * (0.85 + 0.15 * math.sin(TAU * 6 * t))
    mix(out, osc(table(BRASS[:5]), midi(F4), sec, sw), 0, 0.28)
    mix(out, osc(table(BRASS[:5]), midi(C5), sec, sw, phase=0.3), 0, 0.22)
    # one-octave glide F4 -> F5 (the "rising" line)
    mix(out, osc(table([1, 0.3, 0.1]), lambda t: midi(F4) * 2 ** (t / T), sec, lambda t: 0.2 * (t / T) ** 1.5), 0, 1.0)
    # air swell: noise whose low-pass opens 400 -> 6000 Hz
    mix(out, air(sec, rng, lambda t: 400 + 5600 * (t / T) ** 2, lambda t: 0.35 * (t / T) ** 2.5), 0, 1.0)
    return out


def note_bb(f: float, sec: float, hold: float, bell_g: float = 0.6, brass_g: float = 0.5) -> array.array:
    """Bell-brass voice: a bell strike on top of a soft horn of the same pitch."""
    out = bell(f, sec, decay=0.45, bright=0.8)
    for i, v in enumerate(brass(f, sec, hold, attack=0.025)):
        out[i] = out[i] * bell_g + v * brass_g
    return out


def cue_sting_legendary(rng):
    tail = 0.8
    sec = 1.4
    out = buf(sec)
    # motif C5 - F5 - A5 - C6 (5-1-3-5 rising fanfare), last note held to ~1.4 s
    motif = [(C5, 0.0, 0.14), (F5, 0.15, 0.14), (A5, 0.30, 0.16), (C6, 0.48, 0.75)]
    for n, at, hold in motif:
        mix(out, note_bb(midi(n), sec - at, hold), at, 0.55 if n != C6 else 0.62)
    mix(out, thump(0.35), 0.0, 0.9)  # low thump on the first note
    mix(out, brass(midi(F3), 0.3, 0.1, attack=0.01, vib=0), 0.0, 0.35)
    # warm chord under the held top note: F3 + C4 + A4, swell and release by 1.4 s
    for n, g in ((F3, 0.3), (C4, 0.24), (A4, 0.2)):
        mix(out, brass(midi(n), sec - 0.48, 0.6, attack=0.08), 0.48, g)
    mix(out, bell(midi(F6), 0.9, decay=0.3, bright=0.5), 0.5, 0.18)  # high sparkle on the top note
    return delay(out, 0.13, 0.35, 0.25, 3000, tail=tail)


def cue_hush(rng):
    sec = 0.4
    T = sec
    out = buf(sec)
    # breath: noise swelling in as its low-pass opens, ends at full just before the reveal
    mix(out, air(sec, rng, lambda t: 300 + 2200 * (t / T) ** 2, lambda t: (t / T) ** 3), 0, 0.6)
    rev = bell(midi(C6), sec, decay=0.12, bright=0.6)
    rev.reverse()  # reverse bell swell
    mix(out, rev, 0, 0.45)
    return out


def cue_sting_mythic(rng):
    """DRAFT: a descending answer phrase (glassy bells) over a pulsing low F."""
    tail = 0.8
    sec = 1.8
    out = buf(sec)
    for n, at in ((A6, 0.0), (F6, 0.14), (D6, 0.28), (C6, 0.42), (F5, 0.62)):
        mix(out, bell(midi(n), sec - at, decay=0.5 if n == F5 else 0.3, bright=1.2), at, 0.5 if n != F5 else 0.6)
    pulse = lambda t: (0.5 - 0.5 * math.cos(TAU * 4 * t)) * min(1.0, t / 0.1) * max(0.0, 1 - max(0.0, t - 1.2) / 0.5)
    mix(out, osc(table([1, 0.25, 0.08]), midi(F2), sec, pulse), 0, 0.55)
    mix(out, osc(table([1, 0.2]), midi(F3), sec, pulse, phase=0.25), 0, 0.25)
    return delay(out, 0.17, 0.4, 0.28, 2800, tail=tail)


def choir_table(f: float) -> array.array:
    """'ah' vowel: harmonics of f weighted by formant peaks at 700, 1150 and 2600 Hz."""
    def w(hz):
        return (math.exp(-((hz - 700) / 160) ** 2) + 0.6 * math.exp(-((hz - 1150) / 180) ** 2)
                + 0.15 * math.exp(-((hz - 2600) / 260) ** 2) + 0.12 * (200 / max(hz, 200)))
    return table([w(f * k) / k ** 0.3 if f * k < 4000 else 0 for k in range(1, 24)])


def cue_sting_celestial(rng):
    """DRAFT: a slow rising open-fifth choir pad (F3, C4, G4 enter in turn) and one high bell."""
    tail = 0.8
    sec = 3.0
    out = buf(sec)
    for n, at, g in ((F3, 0.0, 0.32), (C4, 0.5, 0.28), (G4, 1.0, 0.24)):
        f = midi(n)
        env = adsr(0.8, 0.2, 0.85, 2.4 - at, 0.55)
        for cents, ph in ((-6, 0.0), (6, 0.37)):  # two slightly detuned voices per pitch = a small choir
            mix(out, osc(choir_table(f), f * 2 ** (cents / 1200), sec - at, env, vib=0.004, vib_hz=4.6 + cents / 30, phase=ph), at, g)
    mix(out, air(sec, rng, 1800, adsr(1.0, 0.3, 0.6, 2.3, 0.6)), 0, 0.08)
    mix(out, bell(midi(C7), 1.4, decay=0.45, bright=0.6), 1.6, 0.55)  # the single high bell
    return delay(out, 0.21, 0.45, 0.3, 2500, tail=tail)


# name -> (maker, expected seconds, length tolerance s, purpose, label)
CUES = {
    "hatch_tap_1": (cue_tap(1), 0.10, 0.001, "shell knock 1 (C5 523 Hz)", "final-candidate"),
    "hatch_tap_2": (cue_tap(2), 0.11, 0.001, "shell knock 2 (D5 587 Hz)", "final-candidate"),
    "hatch_tap_3": (cue_tap(3), 0.12, 0.001, "shell knock 3 (F5 698 Hz)", "final-candidate"),
    "hatch_crack_1": (cue_crack(1), 0.22, 0.001, "crack 1: 3 impulses, body F4, tick F6 1397 Hz", "final-candidate"),
    "hatch_crack_2": (cue_crack(2), 0.25, 0.001, "crack 2: 4 impulses, body G4, tick A6 1760 Hz", "final-candidate"),
    "hatch_crack_3": (cue_crack(3), 0.28, 0.001, "crack 3: 5 impulses, body A4, tick C7 2093 Hz", "final-candidate"),
    "hatch_pop": (cue_pop, 0.35, 0.001, "ordinary open: bloop 330->990 Hz + mallets F5, C6", "final-candidate"),
    "hatch_reveal_common": (cue_reveal_common, 0.60, 0.001, "two-note chime C6 -> F6", "final-candidate"),
    "hatch_buildup_legendary": (cue_buildup_legendary, 1.20, 0.0, "rising shimmer, clean cut at 1200 ms", "final-candidate"),
    "hatch_sting_legendary": (cue_sting_legendary, 2.20, 0.001, "signature motif C5-F5-A5-C6 + thump, 1.4 s + 0.8 s tail", "final-candidate"),
    "hatch_hush": (cue_hush, 0.40, 0.001, "breath + reverse bell swell before a reveal", "final-candidate"),
    "hatch_sting_mythic": (cue_sting_mythic, 2.60, 0.001, "DRAFT descending A6-F6-D6-C6-F5 over pulsing F2", "DRAFT"),
    "hatch_sting_celestial": (cue_sting_celestial, 3.80, 0.001, "DRAFT open-fifth choir F3/C4/G4 + bell C7 at 1.6 s", "DRAFT"),
}


def finish(x: array.array) -> array.array:
    """5 ms linear fades at both ends, then peak-normalise to -3 dBFS."""
    nf = ns(FADE_S)
    n = len(x)
    for i in range(nf):
        g = i / nf
        x[i] *= g
        x[n - 1 - i] *= g
    pk = max(abs(v) for v in x) or 1.0
    k = 10 ** (PEAK_DB / 20) / pk
    return array.array("d", (v * k for v in x))


def to_pcm(x: array.array) -> bytes:
    return array.array("h", (max(-32767, min(32767, int(round(v * 32767)))) for v in x)).tobytes()


def render(name: str) -> bytes:
    maker = CUES[name][0]
    rng = random.Random(f"{SEED}:{name}")
    return to_pcm(finish(maker(rng)))


def read(path: str):
    with wave.open(path, "rb") as w:
        p = (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes())
        data = array.array("h", w.readframes(w.getnframes()))
    return p, data


# --- analysis ------------------------------------------------------------------------------------------------------

def db(v: float) -> float:
    return 20 * math.log10(v) if v > 0 else -200.0


def analyse(data) -> dict:
    x = [v / 32768 for v in data]
    n = len(x)
    pk = max(abs(v) for v in x)
    rms = math.sqrt(sum(v * v for v in x) / n)
    # 5 ms RMS windows: hit point = loudest window start
    w = ns(0.005)
    wins = [math.sqrt(sum(v * v for v in x[i:i + w]) / w) for i in range(0, n - w + 1, w)]
    hit = max(range(len(wins)), key=lambda i: wins[i]) * 5
    pk_i = max(range(n), key=lambda i: abs(x[i]))
    # sparkline: 16 buckets of RMS, ASCII ramp, scaled to the loudest bucket
    ramp = " .:-=+*#%@"
    b = 16
    buckets = []
    for k in range(b):
        s = x[k * n // b:(k + 1) * n // b] or [0.0]
        buckets.append(math.sqrt(sum(v * v for v in s) / len(s)))
    top = max(buckets) or 1.0
    spark = "".join(ramp[min(len(ramp) - 1, int(round((len(ramp) - 1) * v / top)))] for v in buckets)
    # spectral centroid: plain DFT on a 2x decimated copy (22.05 kHz), 512-point Hann frames,
    # the 8 loudest frames, power-weighted
    d = [(x[i] + x[i + 1]) / 2 for i in range(0, n - 1, 2)]
    sr2 = SR / 2
    N = 512
    hann = [0.5 - 0.5 * math.cos(TAU * i / (N - 1)) for i in range(N)]
    frames = list(range(0, max(1, len(d) - N), N // 2)) or [0]
    frames.sort(key=lambda s: -sum(v * v for v in d[s:s + N]))
    num = den = 0.0
    cos_t = [math.cos(TAU * i / N) for i in range(N)]
    sin_t = [math.sin(TAU * i / N) for i in range(N)]
    for s in frames[:8]:
        seg = d[s:s + N]
        seg = [v * h for v, h in zip(seg + [0.0] * (N - len(seg)), hann)]
        for kbin in range(1, N // 2):
            re = im = 0.0
            for i, v in enumerate(seg):
                j = (kbin * i) % N
                re += v * cos_t[j]
                im -= v * sin_t[j]
            p = re * re + im * im
            num += p * kbin * sr2 / N
            den += p
    return {"dur": n / SR, "peak": db(pk), "rms": db(rms), "centroid": num / den if den else 0.0,
            "hit_ms": hit, "peak_ms": pk_i * 1000 / SR, "spark": spark}


def table_row(name: str, a: dict) -> str:
    return (f"{name:<24} {a['dur'] * 1000:7.1f} {a['peak']:7.2f} {a['rms']:7.2f} {a['centroid']:8.0f} "
            f"{a['hit_ms']:6d} {a['peak_ms']:7.1f}  [{a['spark']}]  {CUES[name][4]}")


HEADER = (f"{'cue':<24} {'ms':>7} {'pk dB':>7} {'rms dB':>7} {'cent Hz':>8} {'hit':>6} {'pk ms':>7}  "
          f"{'envelope (16 RMS buckets)':<18}  label")


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    check = "--check" in sys.argv[1:]
    print(HEADER)
    rows, fails = [], []
    for name, (_, sec, tol, purpose, label) in CUES.items():
        path = os.path.join(OUT, name + ".wav")
        if not check:
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(render(name))
        (ch, sw, sr, nfr), data = read(path)
        a = analyse(data)
        row = table_row(name, a)
        print(row)
        rows.append(row)
        if check:
            def need(ok, what):
                if not ok:
                    fails.append(f"{name}: {what}")
            need(ch == 1 and sw == 2 and sr == SR, f"format {ch}ch {sw * 8}bit {sr} Hz")
            need(abs(nfr / SR - sec) <= tol + 0.5 / SR, f"length {nfr / SR:.4f} s, expected {sec} +- {tol}")
            need(a["peak"] < 0.0 and abs(a["peak"] - PEAK_DB) < 0.1, f"peak {a['peak']:.2f} dBFS (want -3, < 0)")
            need(a["rms"] > -40.0, f"near-silent: RMS {a['rms']:.1f} dBFS")
            need(abs(data[0]) <= 1 and abs(data[-1]) <= 1, f"ends not faded ({data[0]}, {data[-1]})")
            need(read(path)[1].tobytes() == render(name), "re-render differs (not deterministic)")
    if check:
        print(f"\ncheck: {len(CUES)} files, {len(fails)} failures")
        for f in fails:
            print("  FAIL", f)
        sys.exit(1 if fails else 0)
    with open(os.path.join(OUT, "MANIFEST.txt"), "w", encoding="utf-8", newline="\n") as m:
        m.write("Hatch a City hatch audio v1 (A07, M10). ORIGINAL: synthesised by tools/synth_sfx.py, no samples or\n"
                "third-party audio. Cleared for the game. STATUS: original, UNHEARD (nobody has listened yet).\n"
                "DRAFT = temp motif, not final. Re-generate: python tools/synth_sfx.py ; verify: --check\n"
                f"Format: {SR} Hz, 16-bit, mono, peak {PEAK_DB} dBFS, 5 ms fades. Key: F major. Seed {SEED}.\n\n")
        m.write(HEADER + "\n" + "\n".join(rows) + "\n\n")
        for name, (_, sec, _, purpose, label) in CUES.items():
            m.write(f"{name}.wav  {label}  {purpose}\n")
    print(f"\nwrote {len(CUES)} files + MANIFEST.txt to {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
