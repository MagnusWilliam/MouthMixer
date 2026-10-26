"""Goo Lab music: a Roblox simulator about collecting specimens in a lab (they make money) and escaping rising goo.
Two melodies again: LAB (C major with a mad-science lydian F# and a chromatic slide, staccato and mischievous) and
GOO (A harmonic minor, urgent). The lab sounds are made here: goo bubbles (rising sine chirps), a theremin (a sine
voice gliding between notes with vibrato), an alarm, a noise riser and a big goo "blorp".
- 01 Lab: the main simulator loop (clarinet + bassoon in octaves, then a theremin; pizzicato, oom-pah tuba, a
  tick-tock lab clock on woodblocks, bubbles).
- 02 Specimen Vault: the collection / shop screen (celesta, vibes, slow bubbles), swung.
- 03-05 Goo Rising 1-3: the escape, three intensity levels of one loop (same tempo, key and length), each the one
  before plus more, so the game can crossfade up as the goo rises.
- 06-11 Specimen found: Common -> Uncommon -> Rare -> Epic -> Legendary -> Mythic, longer, higher, richer and louder
  per tier, all built on LAB's opening "discovery" arpeggio (G C E G).
- 12 Cash in, 13 Escaped, 14 Caught by the goo.
Renders through tools/cozy_music.py (seamless loops, levelled, OGG + MIDI) into listening/goo-lab-music/.
Usage: python tools/goo_lab_music.py [out folder]
"""
import html
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402
from cozy_music import at, chords, melody  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "goo-lab-music"
C.TONES.update({"D7": [2, 6, 9, 0], "Ab": [8, 0, 3], "Fm": [5, 8, 0], "E7": [4, 8, 11, 2]})
C.ROOT.update({"D7": 2, "Ab": 8, "Fm": 5, "E7": 4})

LAB = [  # C major, mischievous: the "discovery" arpeggio, a lydian F#, a chromatic slide up through Ab
    (0, .5, 67), (.5, .5, 72), (1, .5, 76), (1.5, .5, 79), (2.5, .5, 78), (3, 1, 79),
    (4, .5, 81), (4.5, .5, 79), (5, .5, 76), (5.5, .5, 72), (6, 1.5, 74), (7.5, .5, 71),
    (8, .5, 72), (8.5, .5, 75), (9, .5, 76), (9.5, .5, 79), (10, 1, 81), (11, 1, 79),
    (12, .5, 77), (12.5, .5, 76), (13, .5, 74), (13.5, .5, 71), (14, 2, 72),
    (16, .5, 67), (16.5, .5, 72), (17, .5, 76), (17.5, .5, 79), (18.5, .5, 78), (19, 1, 79),
    (20, .5, 84), (20.5, .5, 83), (21, .5, 81), (21.5, .5, 79), (22, 1, 78), (23, 1, 79),
    (24, .5, 77), (24.5, .5, 76), (25, .5, 74), (25.5, .5, 72), (26, .5, 71), (26.5, .5, 72), (27, 1, 74),
    (28, 2, 72), (30, .5, 74), (30.5, .5, 71), (31, 1, 69),
]
LAB_CHORDS = ["C", "D7 G7", "Ab C", "F G7", "C", "D7 G7", "F Fm", "C G7"]
GOO = [  # A harmonic minor, urgent eighths
    (0, .5, 69), (.5, .5, 72), (1, .5, 76), (1.5, .5, 75), (2, .5, 76), (2.5, .5, 72), (3, 1, 69),
    (4, .5, 68), (4.5, .5, 71), (5, .5, 74), (5.5, .5, 72), (6, .5, 74), (6.5, .5, 71), (7, 1, 68),
    (8, .5, 65), (8.5, .5, 69), (9, .5, 72), (9.5, .5, 71), (10, .5, 72), (10.5, .5, 69), (11, .5, 65), (11.5, .5, 64),
    (12, 1, 64), (13, .5, 68), (13.5, .5, 71), (14, 1, 76), (15, 1, 74),
    (16, .5, 69), (16.5, .5, 72), (17, .5, 76), (17.5, .5, 75), (18, .5, 76), (18.5, .5, 79), (19, 1, 81),
    (20, .5, 80), (20.5, .5, 77), (21, .5, 74), (21.5, .5, 71), (22, 1, 74), (23, 1, 76),
    (24, .5, 77), (24.5, .5, 76), (25, .5, 74), (25.5, .5, 72), (26, .5, 71), (26.5, .5, 72), (27, .5, 74), (27.5, .5, 71),
    (28, 2, 69), (30, .5, 64), (30.5, .5, 68), (31, 1, 71),
]
GOO_CHORDS = ["Am", "E7", "F", "E7", "Am", "E7", "Dm E7", "Am E7"]
C.TONES.setdefault("Dm", [2, 5, 9])


def hz(p):
    return 440.0 * 2 ** ((np.asarray(p, float) - 69) / 12)


def _pan(x, pos):  # pos -1..1, equal power
    a = (pos + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)])


# ---- the lab's own sounds: f(notes [(start s, length s, pitch, vel)], total s) -> (2, n)
def bubbles(ns, total):
    """Goo bubbles: a sine chirping up ~1.3 octaves in 50-120 ms with a fast decay, each panned a little."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(7)
    for t, l, p, v in ns:
        d = 0.05 + 0.07 * rng.random()
        n = int(d * 1.6 * SR)
        tt = np.arange(n) / SR
        f = hz(p) * (1 + 1.4 * np.clip(tt / d, 0, 1) ** 0.6)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / (d * 0.45)) * np.minimum(1, tt / 0.001)
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        if m > 0:
            out[:, i:i + m] += _pan(x[:m], rng.uniform(-.6, .6)) * (v / 127)
    return out


def theremin(ns, total):
    """A theremin: a sine (a touch of 2nd and 3rd harmonic) that glides from the last note when they nearly touch,
    vibrato growing in after 150 ms, a soft attack and release."""
    out = np.zeros(int(total * SR))
    prev, prev_end = None, -9.0
    for t, l, p, v in sorted(ns):
        n = int((l + 0.15) * SR)
        tt = np.arange(n) / SR
        start = prev if prev is not None and t - prev_end < 0.12 else p
        pitch = p + (start - p) * np.exp(-tt / 0.035)
        pitch = pitch + 0.3 * np.sin(2 * np.pi * 5.6 * tt) * np.clip((tt - 0.15) / 0.25, 0, 1)
        ph = 2 * np.pi * np.cumsum(hz(pitch)) / SR
        x = np.sin(ph) + 0.12 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph)
        env = np.minimum(1, tt / 0.04) * np.clip((l + 0.15 - tt) / 0.15, 0, 1)
        i = int(t * SR)
        m = min(n, len(out) - i)
        if m > 0:
            out[i:i + m] += (x * env)[:m] * (v / 127)
        prev, prev_end = p, t + l
    return np.stack([out, out]).astype(np.float32)


def alarm(ns, total):
    """A lab alarm: two notes a fourth apart swapping every quarter second, a soft triangle wave, short ramps."""
    out = np.zeros(int(total * SR))
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        pitch = p + 5 * (np.floor(tt / 0.25) % 2)
        ph = np.cumsum(hz(pitch)) / SR % 1
        x = (1 - 4 * np.abs(ph - 0.5)) * np.minimum(1, tt / 0.01) * np.minimum(1, (l - tt) / 0.03)
        i = int(t * SR)
        m = min(n, len(out) - i)
        if m > 0:
            out[i:i + m] += x[:m] * (v / 127)
    return np.stack([out, out]).astype(np.float32)


def riser(ns, total):
    """A build-up: a sine sweeping up two octaves plus noise, getting louder, cut off at the note's end."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(3)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        k = tt / l
        sw = np.sin(2 * np.pi * np.cumsum(hz(p + 24 * k ** 1.5)) / SR)
        noise = np.convolve(rng.standard_normal(n), np.ones(6) / 6, "same") * 0.5
        x = (0.6 * sw + noise) * k ** 2 * np.minimum(1, (l - tt) / 0.02)
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        out[:, i:i + m] += np.stack([x[:m], np.roll(x, 40)[:m]]) * (v / 127)
    return out


def blorp(ns, total):
    """A big goo blorp: a low sine dropping an octave with a 9 Hz wobble, and a few bubbles popping off it."""
    out = np.zeros((2, int(total * SR)), np.float32)
    for t, l, p, v in ns:
        n = int(0.55 * SR)
        tt = np.arange(n) / SR
        pitch = p - 12 * np.clip(tt / 0.4, 0, 1) + 1.5 * np.sin(2 * np.pi * 9 * tt)
        x = np.sin(2 * np.pi * np.cumsum(hz(pitch)) / SR) * np.minimum(1, tt / 0.004) * np.exp(-tt / 0.18)
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        out[:, i:i + m] += np.stack([x[:m], x[:m]]) * (v / 127)
    pops = bubbles([(t + 0.08 + 0.05 * k, .1, p + 24 + 3 * k, v * 0.5) for t, l, p, v in ns for k in range(4)], total)
    return out + pops


# ---- patterns
def bubble_bed(beats, per_bar=2, low=60, high=84, vel=80, seed=1):
    """Bubbles on random eighths (deterministic, so a loop's passes match)."""
    rng = np.random.default_rng(seed)
    out = []
    for bar in range(int(beats // 4)):
        for k in sorted(rng.choice(8, per_bar, replace=False)):
            out.append((bar * 4 + k * 0.5, .2, int(rng.integers(low, high)), vel))
    return out


def drums(bars, style):
    out = []
    for bar in range(bars):
        o = bar * 4
        if style == "lab":  # kick 1 and 3, claps 2 and 4, a tick-tock lab clock on high / low woodblock
            out += [(o, .2, 36, 80), (o + 2, .2, 36, 72), (o + 1, .2, 39, 88), (o + 3, .2, 39, 88)]
            out += [(o + k * 0.5, .1, 76 if k % 2 == 0 else 77, 100 if k % 2 == 0 else 86) for k in range(8)]
            if bar % 4 == 3:
                out += [(o + 3.5, .1, 39, 80), (o + 3.75, .1, 39, 90)]
        elif style == "vault":  # soft and swung: claves, a small shaker
            out += [(o, .2, 36, 60), (o + 2, .2, 36, 56), (o + 1, .1, 75, 100), (o + 3, .1, 75, 100)]
            out += [(o + k * 0.5 + (0.16 if k % 2 else 0), .1, 82, 115 if k % 2 else 95) for k in range(8)]
        elif style == "stir":  # a heartbeat kick on every beat, shaker eighths
            out += [(o + k, .2, 36, 84 if k % 2 == 0 else 66) for k in range(4)]
            out += [(o + k * 0.5, .1, 70, 92 if k % 2 else 70) for k in range(8)]
        elif style in ("rise", "run"):  # driving: snare + claps on 2 and 4, eighth hats, a tom run every 4th bar
            out += [(o, .2, 36, 105), (o + 1.5, .2, 36, 88), (o + 2, .2, 36, 100), (o + 2.5, .2, 36, 80),
                    (o + 1, .2, 38, 98), (o + 3, .2, 38, 102), (o + 1, .2, 39, 96), (o + 3, .2, 39, 96)]
            out += [(o + k * 0.5, .1, 42, 72 if k % 2 else 88) for k in range(8)]
            if style == "run":
                out += [(o + k * 0.5 + 0.25, .1, 70, 92) for k in range(8)]
                if bar % 2 == 0:
                    out += [(o, .3, 49, 96)]
            if bar % 4 == 3:
                out += [(o + 3 + k * 0.25, .2, [50, 48, 47, 45][k], 98) for k in range(4)]
    return out


# ---- the loops: name -> (bpm, beats, [(instrument, notes, gain dB)], description)
def loops():
    T = {}
    lab_pass = lambda f: f(0) + at(f(0), 32)  # noqa: E731  (the accompaniment twice under the two leads)
    T["01 Lab"] = (124, 64, [
        ("sfz:clarinet_stac", melody(LAB, 0, 96), 0), ("sfz:bassoon_stac", melody(LAB, -24, 90), -8),
        (theremin, at(melody(LAB, 0, 100), 32), -3), ("sfz:glockenspiel", at(melody(LAB, 12, 74, every=2), 32), -13),
        ("sfz:strings_pizz", lab_pass(lambda s: chords(LAB_CHORDS, "offbeat", s, 60, 72)), -11),
        ("sfz:tuba_stac", lab_pass(lambda s: C.bass(LAB_CHORDS, "hop", s, 92)), -5),
        ("kit:cozy", drums(16, "lab"), -8), (bubbles, bubble_bed(64, 2, 62, 86, 90), -13)],
        "The main simulator loop: clarinet and bassoon two octaves apart, then a theremin with a glockenspiel; "
        "pizzicato, oom-pah tuba, claps, a tick-tock lab clock on woodblocks, goo bubbles.")
    T["02 Specimen Vault"] = (100, 32, [
        ("sfz:celesta_real", melody(LAB, 0, 90, swing=0.16), 0),
        ("sfz:vibraphone", chords(LAB_CHORDS, "held", low=55, vel=60), -12),
        ("sfz:basses_pizz", C.bass(LAB_CHORDS, "hop", vel=84), -6), ("kit:cozy", drums(8, "vault"), -12),
        (bubbles, bubble_bed(32, 1, 55, 72, 70, seed=4), -16)],
        "The collection / shop screen: the LAB melody swung on celesta, vibraphone chords, pizzicato bass, claves, "
        "slow bubbles.")
    stir = [("gm:synth_bass", C.bass(GOO_CHORDS, "drive", vel=96), -4),
            ("gm:tremolo_strings", chords(GOO_CHORDS, "held", low=52, vel=60), -15),
            (theremin, melody(GOO, -12, 90, every=2), -8), (bubbles, bubble_bed(32, 4, 45, 66, 96, seed=9), -11)]
    rise = stir + [("synth:chip_pulse", melody(GOO, 0, 100), -5), ("sfz:xylophone_hard", melody(GOO, 12, 84, every=2), -13)]
    run = rise + [("synth:chip_thin", melody(GOO, 12, 84), -13),
                  ("gm:brass_section", chords(GOO_CHORDS, "stab", low=57, vel=96), -9),
                  (alarm, [(0, 4, 76, 70), (16, 4, 76, 70)], -16)]
    T["03 Goo Rising 1 - Stirring"] = (156, 32, stir + [("kit:cozy", drums(8, "stir"), -9)],
                                       "Level 1 of the escape: driving synth bass, tremolo strings, a low theremin, "
                                       "a heartbeat kick and lots of low bubbles.")
    T["04 Goo Rising 2 - Rising"] = (156, 32, rise + [("kit:cozy", drums(8, "rise"), -7)],
                                     "Level 2: plus the GOO melody on a pulse wave doubled by hard xylophone, full drums.")
    T["05 Goo Rising 3 - Run!"] = (156, 32, run + [("kit:cozy", drums(8, "run"), -6)],
                                   "Level 3: plus a pulse an octave up, brass stabs, an alarm, crashes and shakers.")
    return T


# ---- the jingles: name -> (bpm, [(instrument, notes, gain dB)], level dB RMS, description)
def jingles():
    N = lambda notes, shift=0, vel=100: [(b, l, p + shift, vel) for b, l, p in notes]  # noqa: E731
    chord = lambda walk, low, vel, shift=0, short=False: [  # noqa: E731
        (b, .4 if short else l, p, vel) for b, l, n in walk for p in C.voicing(n, shift, low)]
    roots = lambda walk, shift=0: [(b, l, 36 + (C.ROOT[n] + shift) % 12, 96) for b, l, n in walk]  # noqa: E731
    roll = lambda start, beats, note=38: [(start + k * 0.125, .1, note, int(40 + 70 * k / (beats * 8)))  # noqa: E731
                                          for k in range(int(beats * 8))]
    J = {}
    J["06 Specimen - Common"] = (124, [
        (bubbles, [(0, .2, 64, 100)], -4), ("sfz:glockenspiel", [(0.25, 1, 84, 84)], 0)], -22.0,
        "One bubble and a glockenspiel ding.")
    J["07 Specimen - Uncommon"] = (124, [
        (bubbles, [(0, .2, 60, 100), (.25, .2, 67, 100)], -4),
        ("sfz:xylophone", [(.5, .25, 72, 96), (.75, 1, 79, 100)], 0), ("kit:cozy", [(.75, .1, 82, 110)], -12)],
        -20.5, "Two bubbles and a two-note xylophone hop up.")
    disc = [(0, .25, 67), (.25, .25, 72), (.5, .25, 76), (.75, 1.25, 79)]  # LAB's discovery arpeggio
    J["08 Specimen - Rare"] = (124, [
        (bubbles, [(k * 0.0625, .1, 60 + 3 * k, 90) for k in range(6)], -6),
        ("sfz:xylophone", N(disc, 14, 100), 0), ("sfz:glockenspiel", N(disc, 14, 80), -10),
        ("sfz:strings_pizz", [(.75, 1, p, 96) for p in (50, 62, 66, 69)], -7),
        ("kit:cozy", [(.75, .5, 81, 115), (.75, .2, 54, 100)], -10)], -19.0,
        "A run of rising bubbles, the discovery arpeggio up a step (D) on xylophone and glockenspiel, a pizzicato "
        "chord and a triangle.")
    J["09 Specimen - Epic"] = (124, [
        ("kit:cozy", [(k * 0.25, .2, [50, 50, 48, 48][k], 70 + 8 * k) for k in range(4)]
         + [(2, .3, 49, 115), (2, .2, 36, 110), (2, .2, 39, 110)], -6),
        ("synth:chip_pulse", [(1, .25, 71, 100), (1.25, .25, 76, 100), (1.5, .25, 80, 100), (1.75, .25, 83, 100), (2, 2, 88, 104)], -3),
        (theremin, [(1.5, .5, 76, 90), (2, 2, 88, 100)], -8),
        ("gm:brass_section", [(2, 2, p, 100) for p in (64, 68, 71, 76)], -7), ("sfz:tuba", [(2, 2, 40, 100)], -6),
        (bubbles, [(2 + k * 0.0625, .1, 70 + 2 * k, 90) for k in range(8)], -8)], -17.5,
        "A tom pickup, the arpeggio in E on a pulse wave with a theremin swooping up to the top note, a brass chord, "
        "a crash and a burst of bubbles.")
    fan = [(2, .5, 67), (2.5, .5, 72), (3, .5, 76), (3.5, 1, 79), (4.5, .25, 78), (4.75, .25, 79), (5, .5, 81),
           (5.5, .5, 83), (6, 3, 84)]
    walk = [(2, 2.5, "C"), (4.5, .5, "D7"), (5, 1, "G7"), (6, 3, "C")]
    sparkle = [(6 + k * 0.125, .3, p, 84) for k, p in enumerate((84, 86, 88, 90, 91, 93, 95, 96))]
    J["10 Specimen - Legendary"] = (124, [
        (riser, [(0, 2, 60, 100)], -10), ("kit:cozy", roll(0, 2) + [(6, .3, 49, 120), (6, .2, 36, 115),
                                                                    (6, .2, 39, 115), (6, .5, 83, 115), (2, .2, 49, 90)], -5),
        ("synth:chip_pulse", N(fan, 5, 104), -4), ("sfz:xylophone_hard", N(fan, 17, 96), -8), (theremin, N(fan, -7, 90), -10),
        ("gm:brass_section", chord(walk, 55, 98, 5), -7), ("gm:choir", [(6, 3, p, 90) for p in C.voicing("C", 5, 60)], -9),
        ("sfz:glockenspiel", [(b, l, p + 5, v) for b, l, p, v in sparkle], -8), ("sfz:tuba", roots(walk, 5), -5),
        ("gm:timpani", [(6, 1, 41, 120)], -8), (bubbles, [(6 + k * 0.08, .1, 72 + k, 90) for k in range(12)], -10)], -16.0,
        "A riser and snare roll, then the LAB fanfare in F (with its lydian B natural) on pulse wave, hard xylophone and "
        "theremin over brass (C D7 G7 C), a choir on the last chord, glockenspiel sparkle, timpani, sleigh bells, a crash "
        "and a fountain of bubbles.")
    fan2 = [(3, .25, 67), (3.25, .25, 72), (3.5, .25, 76), (3.75, .75, 79), (4.5, .25, 79), (4.75, .25, 81), (5, .5, 83),
            (5.5, .5, 84)]
    fan3 = [(6, .25, 67), (6.25, .25, 72), (6.5, .25, 76), (6.75, .75, 79), (7.5, .25, 81), (7.75, .25, 83), (8, 4, 84)]
    walk2 = [(3, 1.5, "C"), (4.5, .5, "D7"), (5, 1, "G7")]
    walk3 = [(6, 1.5, "C"), (7.5, .5, "G7"), (8, 4, "C")]
    arps = [(3 + k * 0.25, .2, p, 84) for k, p in enumerate(
        [p for b, l, n in walk2 + walk3[:2] for p in C.voicing(n, 8 if b < 6 else 10, 72) * int(l * 4)][:20])]
    J["11 Specimen - Mythic"] = (130, [
        (blorp, [(0, .5, 43, 120)], -2), (theremin, [(.25, .75, 48, 100), (1, .75, 55, 100), (1.75, .75, 60, 100), (2.5, .5, 67, 100)], -6),
        (riser, [(0, 3, 55, 110)], -8),
        ("kit:cozy", roll(1, 2) + [(t, .3, 49, 120) for t in (3, 6, 8)] + [(t, .2, 36, 118) for t in (3, 6, 8)]
         + [(8, .6, 83, 120), (8, .2, 39, 120), (6, .2, 39, 110)], -5),
        ("synth:chip_pulse", N(fan2, 8, 104) + N(fan3, 10, 108), -4),
        ("sfz:xylophone_hard", N(fan2, 20, 96) + N(fan3, 22, 100), -8), (theremin, N(fan3, -2, 96), -10),
        ("gm:brass_section", chord(walk2, 55, 100, 8) + chord(walk3, 55, 104, 10), -7),
        ("gm:choir", chord(walk3, 60, 96, 10), -8), ("gm:tremolo_strings", chord(walk2, 60, 80, 8) + chord(walk3, 60, 84, 10), -12),
        ("synth:chip_thin", arps, -14), ("gm:tubular_bells", [(8, 4, p, 110) for p in (82, 86, 89)], -9),
        ("sfz:tuba", roots(walk2, 8) + roots(walk3, 10), -5), ("gm:timpani", [(t, 1, 43, 124) for t in (3, 6, 8)], -7),
        (bubbles, [(8 + k * 0.1, .1, 64 + (k * 5) % 30, 96) for k in range(20)], -9)], -15.0,
        "A goo blorp and a theremin wailing upward over a riser and a drum roll, then the LAB fanfare in A-flat lifting "
        "to B-flat: pulse wave, hard xylophone, theremin, brass, choir and tremolo strings, chiptune arpeggios, tubular "
        "bells, timpani on every arrival, sleigh bells, crashes and a shower of bubbles.")
    J["12 Cash in"] = (124, [
        ("kit:cozy", [(0, .1, 56, 110), (0.12, .1, 75, 110), (.5, .3, 83, 100)], -4),
        ("synth:chip_square", [(.25, .12, 83, 100), (.38, .8, 88, 100)], -3), (bubbles, [(.5, .1, 79, 80)], -12)], -18.0,
        "Ka-ching: a cowbell and claves 'register', a two-note coin and a sleigh-bell shimmer.")
    win = [(0, .25, 69), (.25, .25, 72), (.5, .25, 76), (.75, 1, 81), (2, .25, 79), (2.25, .25, 81), (2.5, 2, 84)]
    J["13 Escaped"] = (132, [
        ("synth:chip_pulse", N(win, 0, 100), -3), ("sfz:xylophone_hard", N(win, 12, 92), -8),
        ("gm:brass_section", [(2.5, 2, p, 96) for p in (60, 64, 69)], -8), ("sfz:tuba", [(2.5, 2, 45, 100)], -6),
        ("kit:cozy", [(2.5, .3, 49, 115), (2.5, .2, 36, 110), (2.5, .2, 39, 110)], -6),
        (bubbles, [(2.5 + k * 0.1, .1, 72 + 3 * k, 80) for k in range(6)], -12)], -16.0,
        "Out of the goo: the GOO melody's opening turned into an A major fanfare with brass, a crash and bubbles.")
    J["14 Caught by the goo"] = (90, [
        (blorp, [(0, .5, 40, 120)], 0), (theremin, [(0.25, .5, 72, 96), (.75, .5, 67, 96), (1.25, .5, 63, 96), (1.75, 2, 57, 96)], -4),
        ("sfz:tuba", [(1.75, 2, 33, 100)], -6), (bubbles, [(2 + k * 0.2, .1, 48 - k, 90) for k in range(6)], -10)], -16.0,
        "A goo blorp, the theremin sliding sadly down to a low A, a tuba, bubbles sinking.")
    return J


def page(info):
    rows = "".join(
        f'<tr><td><b>{html.escape(i["name"][3:])}</b><br><span class="m">{html.escape(i["desc"])}</span></td>'
        f'<td>{i["bpm"]} BPM<br>{i["seconds"]} s{" loop" if i["loop"] else ""}</td>'
        f'<td><audio controls{" loop" if i["loop"] else ""} src="{html.escape(i["name"])}.ogg"></audio></td><td></td></tr>'
        for i in info)
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Goo Lab music</title>\n<style>body{font:15px/1.5 system-ui;background:#eef3ee;color:#1b211c;'
            'max-width:980px;margin:24px auto;padding:0 16px}\n@media (prefers-color-scheme:dark){body{background:#121612;'
            'color:#e3ece3}td{border-color:#2f3a30!important}}\ntable{border-collapse:collapse;width:100%}td{border:1px solid '
            '#cddacd;padding:8px;vertical-align:top}.m{color:#7a877b;font-size:.9em}audio{width:280px;max-width:100%}</style>\n'
            '<h1>Goo Lab music</h1><p class="m">Collect specimens, make money, escape the rising goo. Two melodies (LAB, '
            'mischievous; GOO, urgent). Goo Rising 1-3 are one loop at three intensities (same tempo, key and length): '
            'play them together and crossfade up as the goo rises. The specimen jingles get longer, higher, richer and '
            'louder per rarity. Files (.ogg) upload straight to Roblox (Looped = true for the loops); the .mid next to '
            'each opens in Blocks.</p>\n<table><tr><th>Track</th><th></th><th>Listen</th><th>Your note</th></tr>'
            + rows + '</table>\n')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    info = []
    items = [(n, bpm, beats, parts, C.LEVEL_DB, d) for n, (bpm, beats, parts, d) in loops().items()]
    items += [(n, bpm, 0, parts, lvl, d) for n, (bpm, parts, lvl, d) in jingles().items()]
    for name, bpm, beats, parts, level, desc in items:
        loop = bool(beats)
        n = beats or max(b + l for _, ns, _ in parts for b, l, p, v in ns) + 1
        y = C.render(parts, bpm, n, loop, level)
        write_audio(y, OUT / f"{name}.ogg")
        C.midi(parts, bpm, 4, OUT / f"{name}.mid")
        rms, pk, jump = C.check(y, loop)
        info.append({"name": name, "bpm": bpm, "seconds": round(y.shape[1] / SR, 1), "loop": loop, "desc": desc,
                     "rms_db": rms, "peak_db": pk, "loop_jump": jump})
        print(name, bpm, "BPM", round(y.shape[1] / SR, 1), "s", "rms", rms, "peak", pk, "loop jump", jump, flush=True)
    (OUT / "info.json").write_text(json.dumps(info, indent=1))
    (OUT / "index.html").write_text(page(info), encoding="utf-8")
