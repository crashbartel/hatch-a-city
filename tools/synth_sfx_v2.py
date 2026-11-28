"""Hatch a City: hatch audio v2 (Mythic / Celestial sequences + Santa), synthesised from code (B04, M11).

Python standard library only. Reuses the oscillators, envelopes, filters, mixing, normalising, WAV and analysis
helpers of tools/synth_sfx.py (v1; that file and art/audio/hatch_v1 are not touched). Deterministic (fixed seed per
cue). Every sound here is ORIGINAL (made by this code, no samples), cleared for the game, and UNHEARD: nobody has
listened to these files yet. Same key family as v1: F major. Beat spec: docs/m11/HATCH_TIERS_SPEC.md.

Output: art/audio/hatch_v2/<cue>.wav  (44.1 kHz, 16-bit, mono) + MANIFEST.txt

Usage:
  python tools/synth_sfx_v2.py           # render all cues and print the analysis table
  python tools/synth_sfx_v2.py --check   # re-read every file: format, exact lengths, peak < 0 dBFS, non-silence,
                                         # fades (loop continuity for star_linger), deterministic re-render,
                                         # each stated hit point, and the Mythic sting's quiet lead-in (>= 24 dB)
"""

from __future__ import annotations

import array
import math
import os
import random
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth_sfx as v1  # noqa: E402
from synth_sfx import (SR, TAU, PEAK_DB, FADE_S, midi, ns, buf, mix, noise, lowpass, highpass, partials, mallet,  # noqa: E402
                       bell, table, osc, adsr, BRASS, brass, knock, thump, air, delay, fit, note_bb, choir_table,
                       to_pcm, read, db)

ROOT = v1.ROOT
OUT = os.path.join(ROOT, "art", "audio", "hatch_v2")
SEED = 20261116

# F major note numbers (v1's set plus a few more)
F2, C3, F3, A3, C4, F4, A4, C5, D5, F5, G5, A5, C6, D6, F6, G6, A6, C7, D7, F7, A7, C8 = (
    41, 48, 53, 57, 60, 65, 69, 72, 74, 77, 79, 81, 84, 86, 89, 91, 93, 96, 98, 101, 105, 108)


# --- small helpers new in v2 ---------------------------------------------------------------------------------------

def scaled(x, g) -> array.array:
    """x times g, where g is a number or a function of t."""
    if callable(g):
        return array.array("d", (v * g(i / SR) for i, v in enumerate(x)))
    return array.array("d", (v * g for v in x))


def glass(f: float, sec: float, decay: float = 0.18) -> array.array:
    """Soft glassy bell: almost a pure tone, a quiet octave and a quick faint 4.2x shimmer."""
    return partials(f, sec, [(1.0, 1.0, decay), (1.002, 0.3, decay), (2.0, 0.18, decay * 0.5), (4.2, 0.05, decay * 0.15)], 0.004)


def bandpass(x, f: float, q: float) -> array.array:
    """Two-pole resonator (RBJ band-pass, 0 dB peak). High q = narrow, long ring."""
    w0 = TAU * f / SR
    al = math.sin(w0) / (2 * q)
    a0 = 1 + al
    b0, b2, a1, a2 = al / a0, -al / a0, -2 * math.cos(w0) / a0, (1 - al) / a0
    out = array.array("d", bytes(8 * len(x)))
    x1 = x2 = y1 = y2 = 0.0
    for i, v in enumerate(x):
        y = b0 * v + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, v, y1, y
        out[i] = y
    return out


def norm1(x) -> array.array:
    m = max(abs(v) for v in x) or 1.0
    return array.array("d", (v / m for v in x))


def jingle_bell(rng: random.Random, base: float, sec: float = 0.16) -> array.array:
    """One sleigh bell: a 3 ms noise burst rung through four narrow resonators (inharmonic, slightly detuned)."""
    n = ns(sec)
    burst = noise(n, rng)
    for i in range(n):
        burst[i] *= math.exp(-i / (0.0012 * SR)) if i < ns(0.003) else 0.0
    out = array.array("d", bytes(8 * n))
    for ratio, g in ((1.0, 1.0), (1.47, 0.7), (2.09, 0.45), (2.76, 0.25)):
        f = base * ratio * (1 + rng.uniform(-0.01, 0.01))
        if f > 9000:
            continue
        r = norm1(bandpass(burst, f, q=f * 0.05))  # q ~ pi f tau / pi: ring of about 50 ms
        mix(out, r, 0, g)
    shk = highpass(lowpass(burst, 7000), 2500)  # the "shk" of the pellet
    mix(out, norm1(shk), 0, 0.35)
    return out


def shake(out, at: float, rng: random.Random, gain: float, bells: int = 5) -> None:
    """A shake of the strap: several bells struck within ~25 ms."""
    for _ in range(bells):
        base = midi(rng.choice((F7, A7, C8))) * 0.75
        mix(out, jingle_bell(rng, base), at + rng.uniform(0, 0.025), gain * rng.uniform(0.6, 1.0))


# --- Mythic --------------------------------------------------------------------------------------------------------

def cue_buildup_mythic(rng):
    """EXACT 1.00 s: accelerating low heartbeat under a tightening tremolo shimmer, ends at full on a clean cut."""
    T = 1.0
    out = buf(T)
    beats = buf(T)
    t, p, k = 0.02, 0.24, 0
    while t < T - 0.05:
        g = 0.4 + 0.5 * (t / T)
        body = thump(0.3, 110, 55)
        mix(body, mallet(midi(F3), 0.3, decay=0.07, bright=0.5), 0, 0.6)  # pitched body: audible on phone speakers
        mix(beats, body, t, g)
        if p > 0.15:  # "lub-dub" while it is still slow
            mix(beats, body, t + 0.38 * p, g * 0.45)
        t += p
        p *= 0.86
        k += 1
    mix(out, lowpass(beats, 700), 0, 1.0)
    # tightening shimmer: F6 + C7 with a tremolo whose rate rises 5 -> 22 Hz and whose level swells
    trem_ph = [0.0]

    def shim_env(tt):
        trem_ph[0] += TAU * (5 + 17 * (tt / T) ** 1.5) / SR
        return 0.3 * (tt / T) ** 2 * (0.55 + 0.45 * math.sin(trem_ph[0]))
    sh = osc(table([1, 0, 0.15]), midi(F6), T, shim_env)
    trem_ph[0] = 0.0
    sh2 = osc(table([1, 0.1]), midi(C7), T, shim_env)
    mix(out, sh, 0, 1.0)
    mix(out, sh2, 0, 0.6)
    # a quiet rising line C4 -> C5 (the dominant, which leans toward the F of the pop)
    mix(out, osc(table(BRASS[:4]), lambda tt: midi(C4) * 2 ** (tt / T), T, lambda tt: 0.16 * (tt / T) ** 1.5), 0, 1.0)
    mix(out, air(T, rng, lambda tt: 500 + 5500 * (tt / T) ** 2, lambda tt: 0.25 * (tt / T) ** 2.5), 0, 1.0)
    return out


def cue_false_pop(rng):
    """0.30 s: the start of a bright pop, gated shut after 110 ms, then a tiny 'aww' deflating glide."""
    sec = 0.30
    burst = buf(0.2)
    n = ns(0.12)
    blo = array.array("d", bytes(8 * n))
    ph = 0.0
    for i in range(n):  # brighter, faster bloop than v1's pop
        tt = i / SR
        ph += TAU * (400 + 1000 * (1 - math.exp(-tt / 0.015))) / SR
        blo[i] = math.sin(ph) * math.exp(-tt / 0.04) * min(1.0, tt / 0.002)
    mix(burst, blo, 0, 0.7)
    mix(burst, air(0.08, rng, 6000, lambda tt: math.exp(-tt / 0.025)), 0, 0.35)
    for f, at in ((F6, 0.0), (A6, 0.035), (C7, 0.07)):  # rising sparkle that never reaches its top
        mix(burst, bell(midi(f), 0.2, decay=0.2, bright=1.0), at, 0.4)
    gate = lambda tt: 1.0 if tt < 0.11 else math.exp(-(tt - 0.11) / 0.008)
    out = buf(sec)
    mix(out, scaled(burst, gate), 0, 1.0)
    # deflate: a soft low-passed glide F5 -> C5, 110 -> 210 ms
    gl = osc(table([1, 0.2]), lambda tt: midi(F5) * 2 ** (-5 / 12 * tt / 0.1), 0.1,
             lambda tt: 0.12 * math.sin(math.pi * tt / 0.1))
    mix(out, lowpass(gl, 1500), 0.11, 1.0)
    return out


def cue_slam(rng):
    """0.45 s: soft-edged low thud, wooden knock, a tiny dust hiss."""
    sec = 0.45
    out = buf(sec)
    th = scaled(thump(sec, 120, 58), lambda tt: min(1.0, tt / 0.006))  # 6 ms attack: soft edge
    mix(out, lowpass(th, 700), 0, 1.0)
    mix(out, lowpass(knock(midi(F3), 0.15, rng), 1800), 0.002, 0.7)
    mix(out, lowpass(knock(midi(C4), 0.12, rng), 2200), 0.004, 0.3)
    hiss = highpass(air(0.35, rng, 5000, lambda tt: min(1.0, tt / 0.02) * math.exp(-tt / 0.1)), 2000)
    mix(out, hiss, 0.01, 0.12)
    return out


H_MYTH = 0.625  # hit point of the Mythic sting (requirement 625 ms +- 10)


def cue_sting_mythic(rng):
    """2.8 s: 625 ms of faint rising breath, then the hit, a descending-then-rising answer over a pulsing low F."""
    H = H_MYTH
    tail = 0.8
    sec = 2.0
    out = buf(sec)
    # the silent beat: only a faint breath, low-pass opening 300 -> 2500 Hz, rising
    mix(out, air(H, rng, lambda tt: 300 + 2200 * (tt / H) ** 2, lambda tt: (tt / H) ** 2), 0, 0.08)
    # the hit: soft thump + F major horn stab + bell A6 (first note of the phrase) + its lower octave
    mix(out, thump(0.4, 120, 55), H, 0.8)
    for n, g in ((F3, 0.3), (C4, 0.26), (F4, 0.24), (A4, 0.2)):
        mix(out, brass(midi(n), 0.5, 0.12, attack=0.004, vib=0), H, g)
    mix(out, bell(midi(A6), 0.9, decay=0.3, bright=1.0), H, 0.55)
    mix(out, bell(midi(A5), 0.9, decay=0.3, bright=0.6), H, 0.3)
    # descending A6 - F6 - D6 - C6, then rising D6 - F6 - A6 (held: lands on the roof peak, 1.625 s in the file)
    for n, dt, g in ((F6, 0.14, 0.42), (D6, 0.28, 0.4), (C6, 0.42, 0.4), (D6, 0.62, 0.36), (F6, 0.80, 0.4)):
        mix(out, bell(midi(n), sec - H - dt, decay=0.3, bright=0.9), H + dt, g)
    top = H + 1.0
    mix(out, note_bb(midi(A6), sec - top, 0.25, bell_g=0.6, brass_g=0.35), top, 0.45)
    for n, g in ((F3, 0.2), (C4, 0.16), (F4, 0.13)):  # warm chord under the top note
        mix(out, brass(midi(n), sec - top, 0.45, attack=0.1), top, g)
    # pulsing low F (4 Hz), from the hit, fading out by +1.4 s
    pulse = lambda tt: (0.5 - 0.5 * math.cos(TAU * 4 * tt)) * max(0.0, 1 - max(0.0, tt - 0.9) / 0.5)
    mix(out, osc(table([1, 0.25, 0.08]), midi(F2), 1.4, pulse), H, 0.45)
    mix(out, osc(table([1, 0.2]), midi(F3), 1.4, pulse, phase=0.25), H, 0.2)
    return delay(out, 0.17, 0.4, 0.28, 2800, tail=tail)


def chime(f: float, sec: float) -> array.array:
    out = bell(f, sec, decay=0.22, bright=0.5)
    mix(out, mallet(f, sec, decay=0.15, bright=0.6), 0, 0.5)
    return out


def cue_window_wave(rng):
    """1.80 s: chimes rising up the F pentatonic to A6 at 0.85 s, then falling back."""
    sec = 1.8
    out = buf(sec)
    up = [F5, G5, A5, C6, D6, F6, G6, A6]
    down = [G6, F6, D6, C6, A5, G5, F5]
    step = 0.85 / (len(up) - 1)
    for i, n in enumerate(up):
        at = i * step
        mix(out, chime(midi(n), sec - at), at, 0.28 + 0.24 * i / (len(up) - 1) + (0.2 if n == A6 else 0))
    for i, n in enumerate(down):
        at = 0.85 + (i + 1) * 0.105
        mix(out, chime(midi(n), sec - at), at, 0.42 - 0.035 * i)
    glow = lambda tt: 0.05 * math.sin(math.pi * tt / sec) ** 2
    mix(out, osc(table([1, 0.1]), midi(F5), sec, glow), 0, 1.0)
    mix(out, osc(table([1, 0.1]), midi(C6), sec, glow, phase=0.3), 0, 0.8)
    return delay(out, 0.11, 0.25, 0.18, 3500)[:ns(sec)]


def cue_land_heavy(rng):
    """0.6 s: low thump, short rattle of small knocks, one small bright ring."""
    sec = 0.6
    out = buf(sec)
    mix(out, lowpass(scaled(thump(0.5, 130, 50), lambda tt: min(1.0, tt / 0.004)), 800), 0, 1.0)
    mix(out, lowpass(knock(midi(F3), 0.15, rng), 2000), 0.002, 0.45)
    for j in range(6):  # rattle: pieces settling
        at = 0.03 + 0.022 * j + rng.uniform(0, 0.008)
        mix(out, knock(midi(rng.choice((A4, C5, D5, F5))), 0.06, rng), at, 0.24 * (1 - j / 7))
    mix(out, bell(midi(F6), 0.55, decay=0.28, bright=0.6), 0.012, 0.28)
    return delay(out, 0.08, 0.2, 0.12, 3000)[:ns(sec)]


# --- Celestial -----------------------------------------------------------------------------------------------------

def cue_buildup_celestial(rng):
    """EXACT 1.20 s: airy pad opening upward, an 'ah' choir, rising glass notes; ends at full on a clean cut."""
    T = 1.2
    out = buf(T)
    mix(out, highpass(air(T, rng, lambda tt: 800 + 7200 * (tt / T) ** 2, lambda tt: 0.3 * (tt / T) ** 1.5), 300), 0, 1.0)
    for n, at, g in ((F4, 0.0, 0.22), (C5, 0.0, 0.18), (A5, 0.6, 0.14)):  # A5 enters: the pad opens upward
        f = midi(n)
        env = lambda tt, at=at: ((tt) / (T - at)) ** 1.3
        for cents, ph in ((-5, 0.0), (5, 0.41)):
            mix(out, osc(choir_table(f), f * 2 ** (cents / 1200), T - at, env, vib=0.004, vib_hz=4.8, phase=ph), at, g)
    for n, at, g in ((C6, 0.30, 0.18), (F6, 0.55, 0.22), (A6, 0.78, 0.26), (C7, 0.98, 0.3)):
        mix(out, glass(midi(n), T - at, decay=0.3), at, g)
    return highpass(out, 180)


def cue_star_tick(k: int):
    def make(rng):
        sec = 0.35
        f = midi((C6, D6, F6, G6, A6)[k - 1])
        out = buf(sec)
        mix(out, glass(f, sec, decay=0.12), 0, 0.8)
        mix(out, glass(f * 2, sec, decay=0.05), 0.002, 0.12)
        return delay(out, 0.09, 0.2, 0.15, 4000)[:ns(sec)]
    return make


def cue_pop_celestial(rng):
    """0.5 s: breathy high burst + a scatter of tiny high glass pings; no low end at all."""
    sec = 0.5
    out = buf(sec)
    br = highpass(lowpass(noise(ns(0.3), rng), 9000), 1500)
    mix(out, scaled(br, lambda tt: min(1.0, tt / 0.004) * math.exp(-tt / 0.05)), 0, 0.6)
    mix(out, glass(midi(C7), 0.45, decay=0.15), 0.004, 0.35)
    for j in range(14):
        at = 0.03 + 0.28 * (j / 14) ** 1.6 + rng.uniform(0, 0.01)
        n = rng.choice((F6, G6, A6, C7, D7, F7))
        mix(out, glass(midi(n), 0.15, decay=rng.uniform(0.04, 0.08)), at, 0.4 * math.exp(-at / 0.15))
    return highpass(delay(out, 0.09, 0.25, 0.2, 5000)[:ns(sec)], 500)


H_CEL = 1.61  # the single high bell (requirement 1,610 ms +- 10): touchdown


def cue_sting_celestial(rng):
    """4.2 s: rising open-fifth choir (F3, C4, G4) for the descent, the bell C7 at 1.61 s with the warm F major
    chord resolving under it, then a long gentle tail."""
    H = H_CEL
    tail = 0.8
    sec = 3.4
    out = buf(sec)
    for n, at, g in ((F3, 0.0, 0.3), (C4, 0.4, 0.26), (G4, 0.8, 0.22)):
        f = midi(n)
        env = adsr(0.8, 0.2, 0.85, H - at, 0.35)  # releases into the resolved chord at the bell
        for cents, ph in ((-6, 0.0), (6, 0.37)):
            mix(out, osc(choir_table(f), f * 2 ** (cents / 1200), H + 0.4 - at, env, vib=0.004, vib_hz=4.6 + cents / 30, phase=ph), at, g)
    mix(out, air(H, rng, lambda tt: 800 + 2500 * (tt / H), lambda tt: 0.6 * (tt / H) ** 2), 0, 0.08)
    mix(out, bell(midi(C7), 1.6, decay=0.5, bright=0.6), H, 0.7)  # the single high bell
    for n, g in ((F3, 0.24), (C4, 0.2), (F4, 0.17), (A4, 0.15), (C5, 0.12)):  # resolved F major chord
        f = midi(n)
        env = adsr(0.12, 0.3, 0.8, 1.35, 0.45)
        mix(out, osc(choir_table(f), f, sec - H, env, vib=0.003, vib_hz=4.4), H, g)
        mix(out, brass(f, sec - H, 1.3, attack=0.15), H, g * 0.4)
    return delay(out, 0.21, 0.45, 0.3, 2500, tail=tail)


G4 = 67
LINGER_N = ns(2.5)  # 110,250 samples; every component repeats exactly in this length


def cue_star_linger(rng):
    """2.5 s seamless loop: high twinkling F major partials, a faint warm F/C bed, a little air. Every frequency is a
    multiple of 0.4 Hz and every LFO a whole number of cycles per 2.5 s, so sample N equals sample 0 again."""
    N = LINGER_N
    P = N / SR
    q = lambda f: round(f * P) / P  # nearest frequency with a whole number of cycles in the loop
    out = array.array("d", bytes(8 * N))
    twinkle = [(F6, 2, 0.25), (A6, 3, 0.22), (C7, 2, 0.2), (F7, 3, 0.12), (A6, 1, 0.12)]
    for n, m, g in twinkle:
        f = q(midi(n)) + (0.8 if n == A6 and m == 1 else 0.0)  # one slow beat between two A6 voices
        ph0 = rng.uniform(0, TAU)
        w, wl = TAU * f / SR, TAU * m / N
        for i in range(N):
            e = (0.5 - 0.5 * math.cos(wl * i + ph0)) ** 3
            out[i] += g * e * math.sin(w * i)
    for n, g in ((F4, 0.12), (C5, 0.09)):
        w = TAU * q(midi(n)) / SR
        for i in range(N):
            out[i] += g * (0.8 + 0.2 * math.sin(TAU * i / N)) * math.sin(w * i)
    nz = noise(N, rng)
    two = nz + nz  # filter two periods and keep the second: the filter state is periodic too
    two = highpass(lowpass(two, 8000), 3000)
    for i in range(N):
        out[i] += 0.12 * two[N + i] * (0.6 + 0.4 * math.sin(2 * TAU * i / N))
    # rotate the loop so it starts at an upward zero crossing (quietest seam)
    k = min((i for i in range(N - 1) if out[i] <= 0.0 < out[i + 1]), key=lambda i: abs(out[i]) + abs(out[i + 1]))
    return out[k + 1:] + out[:k + 1]


# --- Santa ---------------------------------------------------------------------------------------------------------

def cue_santa_bells(rng):
    """1.2 s: sleigh bells shaken in a jangling rhythm (ta, ta-ta, ta-ta-ta, taa)."""
    sec = 1.2
    out = buf(sec)
    for at, g in ((0.0, 0.8), (0.2, 0.6), (0.3, 0.65), (0.45, 0.6), (0.55, 0.62), (0.65, 0.68), (0.8, 0.9)):
        shake(out, at, rng, g)
    mix(out, glass(midi(F6), 0.4, decay=0.15), 0.8, 0.25)  # tiny tonal button on the last shake
    return lowpass(delay(out, 0.1, 0.2, 0.15, 5000)[:ns(sec)], 7000)


def cue_santa_sold(rng):
    """0.8 s: happy rising two-note bell F5 -> C6 with a jingle on the second note."""
    sec = 0.8
    out = buf(sec)
    mix(out, bell(midi(F5), sec, decay=0.3, bright=0.7), 0, 0.6)
    mix(out, bell(midi(C6), sec - 0.16, decay=0.35, bright=0.7), 0.16, 0.7)
    mix(out, bell(midi(A5), sec - 0.16, decay=0.3, bright=0.5), 0.16, 0.25)
    shake(out, 0.16, rng, 0.35, bells=4)
    return delay(out, 0.12, 0.25, 0.2, 4000)[:ns(sec)]


# --- registry ------------------------------------------------------------------------------------------------------
# name -> (maker, seconds, exact?, hit (ms, tolerance ms, method) or None, purpose, label)
#   methods: "onset" = the strongest rise in 5 ms window energy; "loud" = the loudest 5 ms window;
#            "end" = a clean cut: the last 50 ms are within 6 dB of the loudest 50 ms (hit = file length)
CUES = {
    "hatch_buildup_mythic": (cue_buildup_mythic, 1.00, True, (1000, 0, "end"),
                             "Mythic build-up: accelerating heartbeat + tightening tremolo, clean cut at 1000 ms", "final-candidate"),
    "hatch_false_pop": (cue_false_pop, 0.30, False, (0, 10, "onset"),
                        "Mythic false pop: bright burst gated at 110 ms + deflating glide", "final-candidate"),
    "hatch_slam": (cue_slam, 0.45, False, (0, 10, "onset"), "Mythic lid slam: soft thud 120->58 Hz, wood knock F3/C4, dust hiss", "final-candidate"),
    "hatch_sting_mythic": (cue_sting_mythic, 2.80, False, (625, 10, "onset"),
                           "Mythic sting: breath, hit at 625 ms, A6-F6-D6-C6 / D6-F6-A6 over pulsing F2", "final-candidate"),
    "window_wave": (cue_window_wave, 1.80, True, (850, 25, "loud"),
                    "street windows: chimes F5..A6 rising to 850 ms, falling to F5", "final-candidate"),
    "hatch_land_heavy": (cue_land_heavy, 0.60, False, (0, 10, "onset"), "Mythic landing: thump, rattle, small F6 ring", "final-candidate"),
    "hatch_buildup_celestial": (cue_buildup_celestial, 1.20, True, (1200, 0, "end"),
                                "Celestial build-up: air + 'ah' choir F4/C5/A5 + glass C6-F6-A6-C7, clean cut at 1200 ms", "final-candidate"),
    "star_tick_1": (cue_star_tick(1), 0.35, False, (0, 10, "onset"), "constellation star 1: glass C6", "final-candidate"),
    "star_tick_2": (cue_star_tick(2), 0.35, False, (0, 10, "onset"), "constellation star 2: glass D6", "final-candidate"),
    "star_tick_3": (cue_star_tick(3), 0.35, False, (0, 10, "onset"), "constellation star 3: glass F6", "final-candidate"),
    "star_tick_4": (cue_star_tick(4), 0.35, False, (0, 10, "onset"), "constellation star 4: glass G6", "final-candidate"),
    "star_tick_5": (cue_star_tick(5), 0.35, False, (0, 10, "onset"), "constellation star 5: glass A6", "final-candidate"),
    "hatch_pop_celestial": (cue_pop_celestial, 0.50, False, (0, 10, "onset"),
                            "Celestial pop: breathy burst + glass scatter, high-passed 500 Hz", "final-candidate"),
    "hatch_sting_celestial": (cue_sting_celestial, 4.20, False, (1610, 10, "onset"),
                              "Celestial sting: open-fifth choir F3/C4/G4, bell C7 at 1610 ms, F major chord, tail", "final-candidate"),
    "star_linger": (cue_star_linger, 2.50, True, None,
                    "lingering star bed, SEAMLESS LOOP 0..110250 (whole file), no fades by design", "final-candidate"),
    "santa_bells": (cue_santa_bells, 1.20, False, (0, 10, "onset"), "Santa greeting: sleigh-bell shakes (resonator bells)", "final-candidate"),
    "santa_sold": (cue_santa_sold, 0.80, False, (160, 10, "onset"), "Santa purchase: bells F5, then C6 + jingle at 160 ms", "final-candidate"),
}
LOOP = {"star_linger"}


def finish_loop(x: array.array) -> array.array:
    """Loop cues: peak-normalise only (fades would put a dip in the seam)."""
    pk = max(abs(v) for v in x) or 1.0
    k = 10 ** (PEAK_DB / 20) / pk
    return array.array("d", (v * k for v in x))


def render(name: str) -> bytes:
    rng = random.Random(f"{SEED}:{name}")
    x = CUES[name][0](rng)
    x = fit(x, CUES[name][1])
    return to_pcm(finish_loop(x) if name in LOOP else v1.finish(x))


# --- analysis ------------------------------------------------------------------------------------------------------

def energies(x, win_ms: float = 5.0, hop_ms: float = 1.0):
    """Mean power of [j*hop, j*hop + win) for every hop."""
    c = [0.0]
    for v in x:
        c.append(c[-1] + v * v)
    w, h = ns(win_ms / 1000), ns(hop_ms / 1000)
    return [(c[i + w] - c[i]) / w for i in range(0, len(x) - w + 1, h)]


def onset_ms(x) -> int:
    """Strongest attack: the 1 ms step whose 5 ms window gains the most power over the mean of the 20 ms before it
    (ending where the window starts); then walked back to the first step reaching half of that gain."""
    e = energies(x)
    gain = [e[j] - (sum(e[max(0, j - 25):j - 5]) / len(e[max(0, j - 25):j - 5]) if j >= 6 else 0.0) for j in range(len(e))]
    best = max(range(len(gain)), key=lambda j: gain[j])
    j = best
    while j > 0 and best - j < 10 and gain[j - 1] >= 0.5 * gain[best]:
        j -= 1
    return j


def loud_ms(x) -> int:
    e = energies(x)
    return max(range(len(e)), key=lambda j: e[j])


def end_gap_db(x) -> float:
    """dB between the loudest 50 ms block and the last 50 ms (0 = the file ends at full level)."""
    e = energies(x, 50, 10)
    return db(math.sqrt(max(e))) - db(math.sqrt(e[-1]))


def lead_in_db(x, hit_ms: float) -> float:
    """dB between the loudest 5 ms window after the hit (100 ms) and the loudest one in the lead-in (before hit-5 ms)."""
    e = energies(x)
    h = int(hit_ms)
    return db(math.sqrt(max(e[h:h + 100]))) - db(math.sqrt(max(e[:h - 5])))


def measure(name: str, data) -> dict:
    a = v1.analyse(data)
    x = [v / 32768 for v in data]
    a["onset"] = onset_ms(x)
    hit = CUES[name][3]
    a["want"] = "-" if hit is None else f"{hit[0]}+-{hit[1]}"
    if hit is None:
        a["hit"] = None
    elif hit[2] == "onset":
        a["hit"] = a["onset"]
    elif hit[2] == "loud":
        a["hit"] = loud_ms(x)
    else:
        a["hit"] = round(len(x) * 1000 / SR)
        a["end_gap"] = end_gap_db(x)
    if name == "hatch_sting_mythic":
        a["lead_in"] = lead_in_db(x, H_MYTH * 1000)
    return a


HEADER = (f"{'cue':<24} {'ms':>7} {'pk dB':>7} {'rms dB':>7} {'cent Hz':>8} {'onset':>6} {'hit':>6} {'want':>9}  "
          f"{'envelope (16 RMS buckets)':<18}  label")


def row(name: str, a: dict) -> str:
    hit = "-" if a["hit"] is None else str(a["hit"])
    return (f"{name:<24} {a['dur'] * 1000:7.1f} {a['peak']:7.2f} {a['rms']:7.2f} {a['centroid']:8.0f} {a['onset']:6d} "
            f"{hit:>6} {a['want']:>9}  [{a['spark']}]  {CUES[name][5]}")


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    check = "--check" in sys.argv[1:]
    print(HEADER)
    rows, fails, notes = [], [], []
    for name, (_, sec, exact, hit, purpose, label) in CUES.items():
        path = os.path.join(OUT, name + ".wav")
        if not check:
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(render(name))
        (ch, sw, sr, nfr), data = read(path)
        a = measure(name, data)
        r = row(name, a)
        print(r)
        rows.append(r)
        if "end_gap" in a:
            notes.append(f"{name}: clean cut, last 50 ms is {a['end_gap']:.1f} dB below the loudest 50 ms")
        if "lead_in" in a:
            notes.append(f"{name}: lead-in (0-620 ms) is {a['lead_in']:.1f} dB below the hit")
        if name in LOOP:
            x = data
            jump = abs(x[-1] - x[0])
            steps = max(abs(x[i + 1] - x[i]) for i in range(len(x) - 1))
            notes.append(f"{name}: loop 0..{len(x)} samples; seam step {jump} vs largest in-file step {steps}; "
                         f"first {x[0]}, last {x[-1]}")
        if check:
            def need(ok, what):
                if not ok:
                    fails.append(f"{name}: {what}")
            need(ch == 1 and sw == 2 and sr == SR, f"format {ch}ch {sw * 8}bit {sr} Hz")
            if exact:
                need(nfr == ns(sec), f"length {nfr} samples, expected exactly {ns(sec)}")
            else:
                need(abs(nfr - ns(sec)) <= ns(0.001), f"length {nfr / SR:.4f} s, expected {sec} +- 1 ms")
            need(a["peak"] < 0.0 and abs(a["peak"] - PEAK_DB) < 0.1, f"peak {a['peak']:.2f} dBFS (want -3, < 0)")
            need(a["rms"] > -40.0, f"near-silent: RMS {a['rms']:.1f} dBFS")
            if name in LOOP:
                need(abs(data[0]) <= 0.005 * 32767, f"loop does not start near zero ({data[0]})")
                need(jump <= steps, f"loop seam step {jump} > largest in-file step {steps}")
            else:
                need(abs(data[0]) <= 1 and abs(data[-1]) <= 1, f"ends not faded ({data[0]}, {data[-1]})")
            need(read(path)[1].tobytes() == render(name), "re-render differs (not deterministic)")
            if hit is not None:
                need(abs(a["hit"] - hit[0]) <= hit[1], f"hit {a['hit']} ms, want {hit[0]} +- {hit[1]} ({hit[2]})")
                if hit[2] == "end":
                    need(a["end_gap"] <= 6.0, f"not a clean cut: last 50 ms {a['end_gap']:.1f} dB below the loudest")
            if "lead_in" in a:
                need(a["lead_in"] >= 24.0, f"lead-in only {a['lead_in']:.1f} dB below the hit (want >= 24)")
    print()
    for n in notes:
        print(n)
    if check:
        print(f"\ncheck: {len(CUES)} files, {len(fails)} failures")
        for f in fails:
            print("  FAIL", f)
        sys.exit(1 if fails else 0)
    with open(os.path.join(OUT, "MANIFEST.txt"), "w", encoding="utf-8", newline="\n") as m:
        m.write("Hatch a City hatch audio v2 (B04, M11). ORIGINAL: synthesised by tools/synth_sfx_v2.py (helpers from\n"
                "tools/synth_sfx.py), no samples or third-party audio. Cleared for the game. STATUS: original, UNHEARD\n"
                "(nobody has listened yet). Re-generate: python tools/synth_sfx_v2.py ; verify: --check\n"
                f"Format: {SR} Hz, 16-bit, mono, peak {PEAK_DB} dBFS, 5 ms fades (star_linger: none, seamless loop). "
                f"Key: F major. Seed {SEED}.\n"
                "onset = strongest 5 ms energy rise (ms); hit = the measured hit point checked against want (ms).\n\n")
        m.write(HEADER + "\n" + "\n".join(rows) + "\n\n" + "\n".join(notes) + "\n\n")
        for name, (_, sec, _, _, purpose, label) in CUES.items():
            m.write(f"{name}.wav  {label}  {purpose}\n")
    print(f"\nwrote {len(CUES)} files + MANIFEST.txt to {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
