"""Candy Core (Roblox game 3): the music brief in requests/CandyCore.md. Its own sound, kept apart from the other
games: D major bubblegum pop at 124 BPM, a sugary lead of xylophone doubled by a plucky synth, a bright clean electric
guitar skanking on the off-beats, a bouncy FM synth bass, steel-drum candy-shop colour, claps and shakers on a punchy
kick; candy sounds made here (a cork "pop", fizzing pop rocks, a sugar-glass crunch). Every jingle is built on the
Sugar Town hook's head (D F# A, B A).
- Sugar Town (main loop), Deep Cake (layers 4-5: the same key and tempo, more low end and sparkle), Sweet Shop (a swung
  rhodes-and-vibes browse): seamless loops at -14 LUFS.
- Sugar Rush (10 s burst, 150 BPM, climbing a step every two bars), New Layer, Golden Candy, Core Cracked: play once.
Renders through tools/cozy_music.py into listening/candy-core/ (.ogg, .mid, info.json, index.html).
Usage: python tools/candy_core_music.py [out folder]
"""
import html
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402
from build_a_pet_audio import finish_shot, level_shot, loudness, ogg_jump, render_loop  # noqa: E402
from cozy_music import at, chords, melody  # noqa: E402
from goo_lab_music import _pan, hz  # noqa: E402

from mouthmixer.arrange.render import write_audio  # noqa: E402

SR = C.SR
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "candy-core"
C.TONES.update({"D": [2, 6, 9], "A": [9, 1, 4], "Bm": [11, 2, 6], "Em": [4, 7, 11], "F#m": [6, 9, 1], "A7": [9, 1, 4, 7],
                "Gmaj7": [7, 11, 2, 6], "Em7": [4, 7, 11, 2], "F#7": [6, 10, 1, 4], "Bm7": [11, 2, 6, 9],
                "E": [4, 8, 11], "F#": [6, 10, 1], "B": [11, 3, 6]})
C.ROOT.update({"D": 2, "A": 9, "Bm": 11, "Em": 4, "F#m": 6, "A7": 9, "Gmaj7": 7, "Em7": 4, "F#7": 6, "Bm7": 11,
               "E": 4, "F#": 6, "B": 11})

# ---- Sugar Town (D major): A = the two-bar hook (D F# A, F# A B A), answered; B = syncopated, climbing to C#6
HOOK = [
    (0, .5, 74), (.5, .5, 78), (1, .5, 81), (2, .5, 78), (2.5, .5, 81), (3, .5, 83), (3.5, .5, 81),
    (4, .5, 83), (4.5, .5, 81), (5, .5, 79), (5.5, .5, 78), (6, 1, 76), (7, .5, 74), (7.5, .5, 76),
    (8, .5, 78), (8.5, .5, 81), (9, .5, 78), (9.5, .5, 74), (10, 1, 74), (11, .5, 71), (11.5, .5, 73),
    (12, 1.5, 76), (13.5, .5, 73), (14, 1, 69), (15, .5, 71), (15.5, .5, 73),
    (16, .5, 74), (16.5, .5, 78), (17, .5, 81), (18, .5, 78), (18.5, .5, 81), (19, .5, 83), (19.5, .5, 81),
    (20, .5, 83), (20.5, .5, 81), (21, .5, 79), (21.5, .5, 78), (22, 1, 76), (23, .5, 74), (23.5, .5, 76),
    (24, .5, 79), (24.5, .5, 78), (25, .5, 76), (25.5, .5, 79), (26, .5, 81), (26.5, .5, 79), (27, 1, 76),
    (28, 1.5, 74), (29.5, .5, 69), (30, .5, 74), (30.5, .5, 78), (31, 1, 81),
]
CH_A = ["D", "G", "Bm", "A", "D", "G", "Em A", "D"]
HOOK_B = [
    (0, .75, 83), (.75, .75, 81), (1.5, .5, 79), (2, 2, 78),
    (4, .75, 85), (4.75, .75, 83), (5.5, .5, 81), (6, 2, 76),
    (8, .75, 81), (8.75, .75, 78), (9.5, .5, 73), (10, 2, 78),
    (12, .75, 78), (12.75, .75, 74), (13.5, .5, 71), (14, 2, 74),
    (16, .5, 79), (16.5, .5, 81), (17, .5, 83), (17.5, .5, 86), (18, 1.5, 83), (19.5, .5, 81),
    (20, .5, 81), (20.5, .5, 83), (21, .5, 85), (21.5, .5, 88), (22, 2, 85),
    (24, .5, 83), (24.5, .5, 79), (25, .5, 76), (25.5, .5, 79), (26, 1, 83), (27, 1, 79),
    (28, .5, 76), (28.5, .5, 79), (29, .5, 81), (29.5, .5, 85), (30, 1, 88), (31, 1, 85),
]
CH_B = ["Gmaj7", "A", "F#m", "Bm", "G", "A", "Em7", "A7"]
CH_DEEP = ["Bm", "G", "D", "A", "Bm", "G", "Em", "F#7"]
DEEP = [  # Deep Cake's own line in B minor over the hook's chords, low and rolling (the hook comes back on bells)
    (0, .5, 71), (.5, .5, 74), (1, .5, 78), (1.5, .5, 74), (2, 1, 76), (3, .5, 74), (3.5, .5, 71),
    (4, .5, 71), (4.5, .5, 74), (5, .5, 79), (5.5, .5, 78), (6, 1.5, 74), (7.5, .5, 73),
    (8, .5, 74), (8.5, .5, 78), (9, .5, 81), (9.5, .5, 78), (10, 1, 81), (11, .5, 78), (11.5, .5, 76),
    (12, 1.5, 73), (13.5, .5, 76), (14, 1, 81), (15, 1, 76),
    (16, .5, 71), (16.5, .5, 74), (17, .5, 78), (17.5, .5, 74), (18, 1, 76), (19, .5, 74), (19.5, .5, 71),
    (20, .5, 71), (20.5, .5, 74), (21, .5, 79), (21.5, .5, 83), (22, 1.5, 81), (23.5, .5, 79),
    (24, .5, 79), (24.5, .5, 78), (25, .5, 76), (25.5, .5, 74), (26, 1, 71), (27, 1, 76),
    (28, 1, 78), (29, .5, 73), (29.5, .5, 76), (30, 1, 78), (31, 1, 70),
]
SHOP = [  # Sweet Shop: the hook's head, swung and lazy, a jazzy b9 / 6th colour (8 bars)
    (0, .5, 74), (.5, .5, 78), (1, 1, 81), (2.5, .5, 83), (3, 1, 81),
    (4, .5, 79), (4.5, .5, 78), (5, .5, 76), (5.5, .5, 74), (6, 1.5, 71), (7.5, .5, 73),
    (8, .5, 74), (8.5, .5, 76), (9, 1, 78), (10.5, .5, 81), (11, 1, 83),
    (12, .5, 81), (12.5, .5, 79), (13, .5, 76), (13.5, .5, 73), (14, 2, 74),
    (16, .5, 74), (16.5, .5, 78), (17, 1, 81), (18.5, .5, 83), (19, 1, 85),
    (20, .5, 86), (20.5, .5, 83), (21, .5, 81), (21.5, .5, 78), (22, 1.5, 76), (23.5, .5, 73),
    (24, .5, 74), (24.5, .5, 76), (25, .5, 78), (25.5, .5, 81), (26, 1, 79), (27, .5, 76), (27.5, .5, 73),
    (28, 2.5, 74), (30.5, .5, 69), (31, 1, 73),
]
CH_SHOP = ["Gmaj7", "F#m", "Em7", "A7", "Gmaj7", "F#7", "Em7 A7", "D A7"]


def nv(notes, vel=100, shift=0):
    return [(b, l, p + shift, vel) for b, l, p in notes]


def swing(notes, amt=0.16):  # (beat, len, pitch, vel): off-beat eighths pushed late
    return [(b + (amt if (b * 2) % 2 == 1 else 0), l, p, v) for b, l, p, v in notes]


def bass_bubble(prog, vel=94, shift=0):
    """The candy bass: root on 1, the octave on the and of 1, a skip on the and of 2, the fifth on 3, the octave on
    the and of 3, a pickup on 4 - bouncy eighths with a gap to breathe."""
    out = []
    for st, ln, n in C.chords_at(prog):
        r = 33 + (C.ROOT[n] + shift - 9) % 12
        for k, d, v in ((0, 0, 0), (.5, 12, -14), (1.5, 0, -8), (2, 7, -4), (2.5, 19, -16), (3.5, 12, -10)):
            if k < ln:
                out.append((st + k, .3, r + d, vel + v))
    return out


def bass_walk(prog, vel=86):
    """A walking bass: chord tones on the beats, a chromatic step into the next chord."""
    out = []
    cs = C.chords_at(prog)
    for i, (st, ln, n) in enumerate(cs):
        r = 38 + (C.ROOT[n] - 2) % 12
        nxt = 38 + (C.ROOT[cs[(i + 1) % len(cs)][2]] - 2) % 12
        third = 3 if n.endswith("m") or "m7" in n else 4
        tones = [r, r + third, r + 7, nxt - 1]
        for k in range(int(ln)):
            out.append((st + k, .9, tones[k] if ln == 4 else (r, nxt - 1)[k % 2], vel - (6 if k % 2 else 0)))
    return out


def skank(prog, low=62, vel=78):
    """Bright guitar chops on the off-beats, a sixteenth pickup before beat 3."""
    out = []
    for st, ln, n in C.chords_at(prog):
        ps = C.voicing(n, 0, low)
        for k in range(int(ln)):
            out += [(st + k + .5, .22, p, vel) for p in ps]
        if ln == 4:
            out += [(st + 1.75, .15, p, vel - 18) for p in ps]
    return out


def arp16(prog, low=74, vel=66):
    out = []
    for st, ln, n in C.chords_at(prog):
        ps = C.voicing(n, 0, low)
        seq = ps + [ps[0] + 12, ps[1] + 12] + [ps[0] + 12] + ps[::-1][:-1]
        for k in range(int(ln * 4)):
            out.append((st + k * .25, .2, seq[k % len(seq)], vel - (14 if k % 2 else 0)))
    return out


def candy_drums(bars, style="town"):
    """kit:cozy: town = a kick on 1, the and of 2 and 3, claps on 2 and 4, a shaker on sixteenths (accented eighths),
    a tambourine on 4's off-beat, a clap pickup into every 8th bar; deep = the same with a four-on-the-floor kick."""
    out = []
    for bar in range(bars):
        o = bar * 4
        kicks = (0, 1, 2, 3) if style == "deep" else (0, 1.5, 2)
        out += [(o + k, .2, 36, 100 if k in (0, 2) else 84) for k in kicks]
        out += [(o + 1, .2, 39, 100), (o + 3, .2, 39, 104)]
        out += [(o + k * .25, .1, 70 if k % 2 == 0 else 82, (92, 60, 78, 60)[k % 4]) for k in range(16)]
        out += [(o + 3.5, .1, 54, 84)]
        if bar % 8 == 7:
            out += [(o + 3.5, .1, 39, 84), (o + 3.75, .1, 39, 96)]
        if bar % 8 == 0:
            out += [(o, .5, 49, 70 if style == "town" else 84)]
    return out


def shop_drums(bars, sw=0.16):
    """Brushes for the shop: a soft kick on 1 and 3, a swung brush ride-tap, a cross-stick on 4."""
    out = []
    for bar in range(bars):
        o = bar * 4
        out += [(o, .2, 36, 60), (o + 2, .2, 36, 54), (o + 3, .2, 37, 70)]
        out += [(o + k, .2, 51, 70) for k in range(4)] + [(o + k + .5 + sw, .1, 51, 54) for k in (1, 3)]
    return out


# ---- candy sounds made here: f(notes [(start s, length s, pitch, vel)], total s) -> (2, n)
def _bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "bandpass", fs=SR, output="sos"), x)


def _place(out, x, t, v, pan=0.0):
    i = int(t * SR)
    m = min(len(x), out.shape[1] - i)
    if m > 0:
        out[:, i:i + m] += _pan(x[:m], pan) * (v / 127)


def pop(ns, total):
    """A cork / candy-wrapper "pop": a 1 ms click, a hollow tone dropping from the note an octave down in 30 ms, a
    puff of air."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(61)
    n = int(0.12 * SR)
    tt = np.arange(n) / SR
    for t, l, p, v in ns:
        f = hz(p) * (0.5 + 0.5 * np.exp(-tt / 0.012))
        tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.025)
        click = rng.standard_normal(n) * np.exp(-tt / 0.0007)
        puff = _bp(rng.standard_normal(n), 700, 3000) * np.exp(-tt / 0.03) * 0.3
        _place(out, tone + click + puff, t, v, rng.uniform(-.3, .3))
    return out


def fizz(ns, total):
    """Pop-rocks fizz: tiny crackles (single-sample-ish clicks through a high band) at a rate that rises then falls
    over the note, spread wide."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(67)
    for t, l, p, v in ns:
        k = int(l * 260)
        for j in range(k):
            s = t + l * rng.beta(1.6, 2.2)
            n = int(0.004 * SR)
            x = _bp(rng.standard_normal(n), 4000, 14000) * np.exp(-np.arange(n) / SR / 0.0008)
            _place(out, x * rng.uniform(.2, 1), s, v, rng.uniform(-1, 1))
    return out


def crunch(ns, total):
    """A sugar-glass crunch / crack: a sharp crack (wide noise, 3 ms), then a cluster of brittle crackles and small
    shards over the note, with a low thump under it."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(71)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        crack = rng.standard_normal(n) * np.exp(-tt / 0.006) * 1.6
        thump = np.sin(2 * np.pi * np.cumsum(60 + 90 * np.exp(-tt / .03)) / SR) * np.exp(-tt / 0.12) * 1.4
        _place(out, crack + thump, t, v, 0)
        for j in range(int(l * 60)):
            s = t + l * rng.random() ** 2
            m = int(rng.uniform(.004, .015) * SR)
            f0 = rng.uniform(2000, 7000)
            x = _bp(rng.standard_normal(m), f0, min(f0 * 1.8, 18000)) * np.exp(-np.arange(m) / SR / 0.003)
            _place(out, x * rng.uniform(.3, 1), s, v * 0.8, rng.uniform(-.8, .8))
    return out


def shimmer(ns, total):
    """Sugar sparkle: high sine pings with a bell-like inharmonic partial, short and spread around."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(73)
    n = int(0.4 * SR)
    tt = np.arange(n) / SR
    for t, l, p, v in ns:
        ph = 2 * np.pi * hz(p) * tt
        x = (np.sin(ph) + 0.3 * np.sin(4.2 * ph) * np.exp(-tt / 0.02)) * np.exp(-tt / 0.1) * np.minimum(1, tt / 0.001)
        _place(out, x, t, v, rng.uniform(-.8, .8))
    return out


def riser(ns, total):
    """A sugary riser: a saw-ish tone sweeping up two octaves under band-passed noise that opens up, both swelling."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(79)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        k = tt / l
        ph = np.cumsum(hz(p + 24 * k ** 1.4)) / SR % 1
        tone = (2 * ph - 1) * 0.3
        noise = rng.standard_normal(n)
        y = np.zeros(n)
        for j in range(0, n, 1024):
            c = 800 + 7000 * k[j] ** 1.5
            y[j:j + 1024] = _bp(noise[max(0, j - 2048):j + 1024], c * .6, min(c * 1.5, 18000))[-len(y[j:j + 1024]):]
        x = (tone + y * 0.6) * k ** 2 * np.minimum(1, (l - tt) / 0.01)
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        out[:, i:i + m] += np.stack([x[:m], np.roll(x, 60)[:m]]) * (v / 127)
    return out


def sub(prog):  # a held sub-bass root, D1 to C#2
    return [(st, ln * .95, 26 + (C.ROOT[n] - 2) % 12, 90) for st, ln, n in C.chords_at(prog)]


def chord(t, l, ps, v):
    return [(t, l, p, v) for p in ps]


def roll(start, end, vel0=30, vel1=100, step=.04, note=38):
    k = int((end - start) / step)
    return [(start + j * step, .05, note, int(vel0 + (vel1 - vel0) * (j / max(1, k - 1)) ** 2)) for j in range(k)]


# ---- the loops: name -> (bpm, beats, [(instrument, notes, gain dB)], description)
def loops():
    M = {}
    pops = [(b * 4 + 3.5, .1, 84, 70) for b in range(0, 16, 2)]
    M["01 Sugar Town"] = (124, 64, [
        ("sfz:xylophone", nv(HOOK, 104) + at(nv(HOOK_B, 96), 32), 0),
        ("synth:pluck", nv(HOOK, 84) + at(nv(HOOK_B, 80), 32), -7),
        ("sfz:glockenspiel", at(melody(HOOK_B, 12, 72, every=2), 32), -13),
        ("gm:steel_drums", nv([(b + 2.5, .4, p) for b, l, p in HOOK[::6]], 70, -12), -14),
        ("sfz:guitar_clean", skank(CH_A) + at(skank(CH_B), 32), -11),
        ("synth:fm_bass", bass_bubble(CH_A) + at(bass_bubble(CH_B, 90), 32), -4),
        (pop, pops, -16),
        ("kit:cozy", candy_drums(16), -7)],
        "The hook (D F# A, F# A B A) on xylophone doubled by a plucky synth, then a syncopated B section climbing to "
        "C#6 with glockenspiel on top; a bright clean guitar on the off-beats, steel-drum answers, a bouncy FM synth "
        "bass, claps, sixteenth shakers, a tambourine, a candy pop every other bar.")
    M["02 Deep Cake"] = (124, 64, [
        ("sfz:marimba", nv(DEEP, 96, -12), -2), ("synth:pluck", nv(DEEP, 76), -9),
        ("sfz:celesta_real", at(nv(HOOK, 90), 32), -4),
        ("sfz:glockenspiel", at(melody(HOOK, 12, 70, every=2), 32), -12),
        ("synth:pluck", arp16(CH_DEEP, 74, 60) + at(arp16(CH_A, 74, 60), 32), -15),
        ("synth:fm_bass", bass_bubble(CH_DEEP, 96) + at(bass_bubble(CH_A, 96), 32), -3),
        ("synth:sub_bass", sub(CH_DEEP) + at(sub(CH_A), 32), -6),
        (shimmer, [(b * 2 + 1.75, .1, (98, 102, 105, 109)[b % 4], 60) for b in range(32)], -15),
        (fizz, [(b * 8 + 6, 1.8, 90, 70) for b in range(8)], -18),
        ("kit:cozy", candy_drums(16, "deep"), -7)],
        "Deeper in the cake, same key and tempo: a rolling B minor line on low marimba and pluck, then the Sugar Town "
        "hook back on celesta and glockenspiel; sixteenth pluck arpeggios, the FM bass with a sub bass under it, a "
        "four-on-the-floor kick, sparkles and a pop-rocks fizz.")
    M["03 Sweet Shop"] = (100, 32, [
        ("sfz:vibraphone", swing(nv(SHOP, 96)), 0),
        ("sfz:rhodes", swing(chords(CH_SHOP, "offbeat", 0, 57, 64)), -9),
        ("sfz:rhodes", chords(CH_SHOP, "held", low=50, vel=44), -16),
        ("sfz:basses_pizz", bass_walk(CH_SHOP), -4),
        ("gm:steel_drums", swing(nv([(b + 3.5, .4, p) for b, l, p in SHOP[::5]], 70)), -15),
        ("gm:kit:brush", shop_drums(8), -10)],
        "Browsing: the hook's head lazy and swung on vibraphone, jazzy rhodes chords (Gmaj7 F#m Em7 A7), a walking "
        "pizzicato bass, a few steel-drum answers, brushes.")
    return M


# ---- the jingles (seconds at 60 BPM, or beats at the given BPM): name -> (bpm, seconds, parts, LUFS, description)
def jingles():
    J = {}
    rush = []  # the hook's first bar climbing a whole step every two bars (D, E, F#), then a hit
    for k, s in enumerate((0, 2, 4)):
        rush += [(b + 8 * k, l, p + s) for b, l, p in HOOK[:7]] + [(b + 8 * k + 4, l, p + s) for b, l, p in HOOK[:7]]
    rush_ch = [(0, 4, "D"), (4, 4, "G"), (8, 4, "E"), (12, 4, "A"), (16, 4, "F#"), (20, 4, "B")]
    J["04 Sugar Rush"] = (150, 25, [
        ("sfz:xylophone_hard", nv(rush, 108), 0), ("synth:pluck", nv(rush, 90, 12), -8),
        ("synth:fm_bass", [(b + k * .5, .3, 33 + (C.ROOT[n] - 9) % 12 + 12 * (k % 2), 100) for b, l, n in rush_ch
                           for k in range(8)] + [(24, .8, 38, 120)], -3),
        ("synth:pluck", [(b + k * .25, .2, p, 66) for b, l, n in rush_ch for k in range(16)
                         for p in [C.voicing(n, 0, 74)[k % 3]]], -14),
        ("sfz:guitar_clean", [(b + k + .5, .2, p, 84) for b, l, n in rush_ch for k in range(4)
                              for p in C.voicing(n, 0, 62)] + chord(24, .8, (62, 66, 69, 74), 110), -10),
        (riser, [(0, 24, 62, 100)], -14),
        ("kit:cozy", [(k * 1.0, .2, 36, 104) for k in range(24)] + [(k + .5, .1, 54, 80) for k in range(24)]
         + [(k * .5 + .25, .1, 70, 84) for k in range(48)] + [(k * 2 + 1, .2, 39, 104) for k in range(12)]
         + roll(22, 24, 50, 110, .125) + [(24, .2, 36, 124), (24, 1, 49, 124), (24, .2, 39, 120)], -5),
        (shimmer, [(24 + k * .1, .1, (98, 102, 105, 110)[k % 4], 80) for k in range(8)], -12)], -13.0,
        "A 10 s burst at 150 BPM: the hook's first bar on hard xylophone and pluck, climbing a whole step every two "
        "bars (D, E, F#) over a driving kick, tambourine and shakers, a riser and a snare build into a D major hit.")
    J["05 New Layer"] = (60, 2.4, [
        (crunch, [(0, .35, 60, 110)], -4), (pop, [(.05, .1, 79, 100), (.11, .1, 84, 90)], -8),
        ("sfz:xylophone_hard", [(.2, .1, 74, 104), (.3, .1, 78, 104), (.4, .1, 81, 108)] + chord(.5, 1.2, (74, 78, 81, 86), 112), -2),
        ("synth:pluck", chord(.5, .8, (62, 66, 69, 74), 100), -8),
        ("sfz:glockenspiel", chord(.5, 1.2, (86, 90, 93), 104), -8),
        ("synth:fm_bass", [(.5, 1.7, 38, 120)], -6),
        ("kit:cozy", [(.5, .2, 36, 124), (.5, 1, 49, 116), (.5, .2, 39, 116), (.5, .4, 54, 100)], -4),
        (shimmer, [(.55 + k * .05, .1, (98, 102, 105, 110)[k % 4], 80) for k in range(10)], -11)], -12.0,
        "Breaking through: a sugar-glass crunch and two candy pops, then ta-ta-ta-DA (D F# A, the hook's head) on hard "
        "xylophone into a D major chord with pluck, glockenspiel, a crash, a clap and sparkles.")
    gliss = [(k * .03, .12, p, 70 + 2 * k) for k, p in enumerate((74, 76, 78, 79, 81, 83, 85, 86, 88, 90, 91, 93, 95, 97, 98))]
    J["06 Golden Candy"] = (60, 3.6, [
        ("sfz:glockenspiel", gliss, -4), ("sfz:harp", [(k * .035, .4, p - 12, 84) for k, p in enumerate(
            (74, 78, 81, 86, 90, 93, 98))], -9),
        (shimmer, [(.05 + k * .045, .1, 98 + (k * 5) % 14, 70) for k in range(40)], -12),
        ("gm:brass_section", [(.6, .15, 74, 104), (.78, .15, 78, 106), (.96, .15, 81, 108)]
         + chord(1.14, 1.6, (62, 66, 69, 74, 78), 116), -4),
        ("sfz:xylophone_hard", [(.6, .15, 86, 100), (.78, .15, 90, 104), (.96, .15, 93, 106), (1.14, .4, 98, 112)], -6),
        ("gm:steel_drums", chord(1.14, .8, (74, 78, 81), 100), -10),
        ("gm:choir", chord(1.14, 1.8, (62, 66, 69, 74), 96), -11),
        ("synth:fm_bass", [(1.14, 2.3, 38, 120)], -6), ("gm:timpani", [(1.14, 2.3, 38, 120)], -8),
        ("kit:cozy", [(1.14, .2, 36, 124), (1.14, 1.6, 49, 124), (1.14, 1.2, 83, 110), (1.14, .6, 81, 110)], -5),
        (fizz, [(1.2, 2, 90, 90)], -16)], -11.0,
        "A magical glockenspiel and harp shimmer with sparkles, then a triumphant D F# A fanfare (brass and hard "
        "xylophone) landing on a big D major chord with steel drums, choir, timpani, a crash, sleigh bells and a "
        "fizz of pop rocks.")
    fan = [(1.6, .15, 74), (1.8, .15, 78), (2.0, .15, 81), (2.2, .4, 83), (2.6, .15, 81), (2.8, 2.6, 86)]
    J["07 Core Cracked"] = (60, 7.5, [
        ("kit:cozy", roll(0, 1.5, 25, 110), -3), ("gm:timpani", roll(0, 1.5, 20, 100, .06, 38), -6),
        (riser, [(0, 1.5, 62, 110)], -8),
        (crunch, [(1.5, .9, 52, 127)], -2), (fizz, [(1.5, 4, 90, 110)], -14),
        ("gm:brass_section", nv(fan, 114) + chord(2.8, 2.6, (50, 62, 66, 69, 74, 78), 118), -3),
        ("sfz:trumpet", nv(fan, 116, 12), -6),
        ("sfz:xylophone_hard", nv(fan, 108, 12) + [(3.2 + k * .2, .15, p, 100) for k, p in enumerate(
            (86, 90, 93, 98, 93, 90, 86, 90, 93, 98))], -6),
        ("synth:pluck", [(2.8 + k * .1, .1, (74, 78, 81, 86)[k % 4], 76) for k in range(24)], -12),
        ("gm:choir", chord(2.8, 3.2, (62, 66, 69, 74, 78), 110), -8),
        ("gm:steel_drums", chord(2.8, 1, (74, 78, 81), 100), -10),
        ("synth:fm_bass", [(1.6, .2, 38, 110), (1.8, .2, 42, 110), (2.0, .2, 45, 110), (2.2, .5, 47, 112),
                           (2.8, 4.5, 38, 124)], -5),
        ("gm:timpani", [(2.8, 2, 38, 124)], -6),
        ("kit:cozy", [(1.5, .2, 36, 124), (1.5, 1, 49, 124), (2.8, .2, 36, 124), (2.8, 2.5, 49, 124),
                      (2.8, 2, 83, 116), (2.8, .2, 39, 120)] + [(3.2 + k * .4, .2, 39, 96) for k in range(6)], -4),
        (pop, [(2.8 + k * .12 + .05 * np.sin(k), .1, (79, 84, 86, 91)[k % 4], 80) for k in range(20)], -12),
        (shimmer, [(2.8 + k * .06, .1, 98 + (k * 7) % 16, 76) for k in range(60)], -12)], -10.0,
        "The finale: a snare and timpani roll with a riser, the core cracking (a big sugar-glass crunch and a long "
        "fizz), then the hook's head as a full fanfare (D F# A B A, up to D) on brass, trumpet and hard xylophone over "
        "a held D major chord with choir, steel drums, timpani, pluck arpeggios, claps, a crash and a shower of candy "
        "pops and sparkles.")
    return J


def page(info):
    rows = "".join(
        f'<tr><td><b>{html.escape(i["name"][3:])}</b><br><span class="m">{html.escape(i["desc"])}</span></td>'
        f'<td>{i["seconds"]} s{", " + str(i["bpm"]) + " BPM" if i.get("bpm") else ""}{", loop" if i["loop"] else ""}'
        f'<br><span class="m">{i["lufs"]} LUFS, peak {i["peak_db"]} dBFS</span></td>'
        f'<td><audio controls{" loop" if i["loop"] else ""} preload="none" src="{html.escape(i["name"])}.ogg"></audio>'
        f'</td></tr>' for i in info)
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Candy Core music</title>\n<style>:root{--bg:#fdf3f6;--fg:#24191d;--line:#ecd3dc;--m:#8a6f79}'
            '@media (prefers-color-scheme:dark){:root{--bg:#1a1316;--fg:#f0e4e8;--line:#3d2e34;--m:#a8909a}}'
            'body{font:15px/1.5 system-ui;background:var(--bg);color:var(--fg);max-width:960px;margin:24px auto;'
            'padding:0 16px}table{border-collapse:collapse;width:100%}td{border:1px solid var(--line);padding:8px;'
            'vertical-align:top}.m{color:var(--m);font-size:.9em}audio{width:260px;max-width:100%}</style>\n'
            '<h1>Candy Core music</h1><p class="m">Loops at -14 LUFS (the players loop like the game); jingles play '
            'once. Each .mid opens in Blocks (Song &rarr; Import MIDI).</p>\n<table>' + rows + '</table>\n')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    info = []
    for name, (bpm, beats, parts, desc) in loops().items():
        y = render_loop(parts, bpm, beats)
        write_audio(y, OUT / f"{name}.ogg")
        C.midi(parts, bpm, 4, OUT / f"{name}.mid")
        rms, pk, jump = C.check(y, True)
        info.append({"name": name, "bpm": bpm, "seconds": round(y.shape[1] / SR, 2), "loop": True, "loop_jump": jump,
                     "loop_jump_ogg": ogg_jump(OUT / f"{name}.ogg"), "lufs": round(loudness(y), 1), "peak_db": pk,
                     "desc": desc})
        print(info[-1], flush=True)
    for name, (bpm, length, parts, target, desc) in jingles().items():
        secs = length * 60 / bpm
        y = finish_shot(C.render(parts, bpm, length, False, -16), secs, -1.0, mono=False, fade=0.3 if bpm == 60 else 0.04)
        y = level_shot(y, target)
        write_audio(y, OUT / f"{name}.ogg")
        C.midi(parts, bpm, 4, OUT / f"{name}.mid")
        _, pk, _ = C.check(y, False)
        info.append({"name": name, "bpm": bpm if bpm != 60 else None, "seconds": round(y.shape[1] / SR, 2),
                     "loop": False, "lufs": round(loudness(y), 1), "peak_db": pk, "desc": desc})
        print(info[-1], flush=True)
    (OUT / "info.json").write_text(json.dumps(info, indent=1))
    (OUT / "index.html").write_text(page(info), encoding="utf-8")
