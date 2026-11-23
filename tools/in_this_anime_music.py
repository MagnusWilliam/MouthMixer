"""Underscore for "In this anime..." Episode 1 (a 95.75 s comedy Short): the brief in requests/InThisAnime.md.
Six cues on the episode clock, written in seconds so the hit points sit where the picture needs them:
- cue 1 (0.00-15.06) "Tiptoe": C major, 117.65 BPM. A sly pizzicato hook (C E G, F# G E: a chromatic lower neighbour
  on each bar), pizzicato basses and celli, a woodblock; accents at 2.20 and 7.30; a deflating fall into the dip at 11.8.
- cue 2 (15.06-38.03) "Mister Mighty": C major, 131.87 BPM (so bar 3 lands on 18.70). The same oom-pah with a tuba and
  a parade snare, the HERO fanfare's first bar on "I am here!", a glitter sting at 33.30, a held C augmented chord.
- cue 3 (38.03-46.30) "Ten months": A minor, 72 BPM. The hook slow on a lone low clarinet, a ticking run 41.3-42.3.
- cue 4 (46.30-71.80) "Tremble": C minor, 71.11 BPM (bar 1 on 48.06, bar 7 on 68.31). A swell, the hit, a low tuba /
  trombone line over a slow timpani and bass pulse, a rising chromatic run, a dead stop at 68.31 with a little
  bassoon fall, a cautious restart at 69.90, cut off at 71.80.
- silence 71.80-78.70 (digital zero).
- cue 5 (78.70-85.24) "Number one": C major, 132 BPM. Nothing until 80.2, the HERO fanfare with its downbeat on 80.74,
  running out of players before its last note; out by 84.0.
- cue 6 (85.24-95.75) "Number two": C major, 84 BPM. HERO on a lone harmon-muted trumpet, missing its top note; the
  cue 1 hook comes back at 93.5; a one-chord pizzicato button at 95.40.
Every sound is MouthMixer's own engine (arrange/instruments.py, the SFZ player and synths; a few General MIDI
parts from GeneralUser GS): no samples of, or quotes from, existing music.
Writes listening/in-this-anime-ep1/: ep1_music_full.wav (48 kHz, 95.75 s), cue1..cue6.wav, info.json, NOTES.md, and
alternates/ep1_music_full_sparse.wav (no hook or trumpet answers under the dialogue; cue 6 on a toy piano).
Usage: python tools/in_this_anime_music.py [--check]     (--check only measures the files already written)
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cozy_music as C  # noqa: E402

from mouthmixer.app import blocks as B  # noqa: E402
from mouthmixer.arrange import critic  # noqa: E402
from mouthmixer.arrange import instruments as I  # noqa: E402
from mouthmixer.arrange import render as R  # noqa: E402
from mouthmixer.arrange.arranger import Track  # noqa: E402
from mouthmixer.studio import refkit as K  # noqa: E402

SR = C.SR            # the engine renders at 44.1 kHz
OUT_SR = 48000       # the video wants 48 kHz
TOTAL = 95.75
OUT = Path(__file__).resolve().parents[1] / "listening" / "in-this-anime-ep1"
CUES = [(0.00, 15.06), (15.06, 38.03), (38.03, 46.30), (46.30, 71.80), (78.70, 85.24), (85.24, 95.75)]
SILENCE = (71.80, 78.70)
HITS = {"I am here! (brass stab)": 18.70, "villain lands (downbeat)": 48.06, "fanfare downbeat": 80.74}
TARGET_LUFS = -20.0
CUE_LUFS = [-20.5, -19.5, -21.5, -19.5, -19.0, -21.5]   # before the overall level; all within 2.5 LU
CEILING_DB = -3.6
# how long each instrument takes to reach half of its peak (measured on one note): its notes start this much early
LAT = {"sfz:basses_pizz": .015, "sfz:celli_pizz": .02, "sfz:trumpet_stac": .01, "sfz:trumpet": .01, "sfz:trumpet_ff": .06,
       "sfz:trombone": .03, "sfz:horn": .11, "sfz:tuba": .08, "sfz:tuba_stac": .04, "sfz:clarinet": .035,
       "sfz:cellos": .04, "sfz:bassoon_stac": .035, "sfz:cellos_spic": .035, "sfz:violins_spic": .09,
       "sfz:trumpet_harmon": .02, "gm:brass_section": .04, "gm:timpani": .007, "sfz:celesta_real": .006}


# ---- the two ideas everything is built on: (beat, length, pitch)
HOOK = [(0, .4, 72), (.5, .4, 76), (1, .4, 79), (2, .4, 78), (2.5, .4, 79), (3, .4, 76),        # C:  C E G . F# G E
        (4, .4, 74), (4.5, .4, 77), (5, .4, 81), (6, .4, 80), (6.5, .4, 81), (7, .4, 77),        # Dm: D F A . G# A F
        (8, .4, 79), (8.5, .4, 76), (9, .4, 72), (10, .4, 71), (10.5, .4, 72), (11, .4, 74),     # C:  G E C . B C D
        (12, .4, 74), (12.5, .4, 77), (13, .4, 74), (14, .4, 71), (15, .4, 72)]                  # G7: D F D . B C
HERO = [(-1, .75, 72), (-.25, .25, 72), (0, 2, 79), (2, .5, 76), (2.5, .5, 79), (3, 1, 84),      # C C | G . E G C'
        (4, .5, 81), (4.5, .5, 79), (5, .5, 77), (5.5, .5, 79), (6, 2, 84)]                      # A G F G C'
VILLAIN = [(0, 2, 36), (2, 1, 39), (3, 1, 38), (4, 3, 35), (8, 2, 36), (10, 1, 41), (11, 1, 39),  # C Eb D | B | C F Eb
           (12, 2, 38), (14, 2, 37), (16, 3.5, 36)]                                               # D Db | C


def grid(t0, spb, notes, vel=90, shift=0):
    """(beat, length, pitch[, vel]) on a beat grid -> (seconds on the episode clock, seconds, pitch, vel)."""
    return [(t0 + n[0] * spb, n[1] * spb, n[2] + shift, n[3] if len(n) > 3 else vel) for n in notes]


def chord(t, l, ps, v):
    return [(t, l, p, v) for p in ps]


def roll(t0, t1, pitch, v0, v1, step):
    n = max(2, int(round((t1 - t0) / step)))
    return [(t0 + (t1 - t0) * k / n, step * .9, pitch, int(v0 + (v1 - v0) * (k / (n - 1)) ** 1.5)) for k in range(n)]


def ramp(t0, t1, g0=0.0, g1=1.0, power=2.0):
    """A level curve for a part: g0 before t0, g1 after t1 (episode seconds)."""
    return lambda t: g0 + (g1 - g0) * np.clip((t - t0) / (t1 - t0), 0, 1) ** power


def thud(ns, total):
    """A soft orchestral bass-drum thud under a hit: a sine falling from the note to 38 Hz, with a short knock."""
    out = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(7)
    for t, l, p, v in ns:
        n = int(l * SR)
        tt = np.arange(n) / SR
        f = 38 + (440 * 2 ** ((p - 69) / 12) - 38) * np.exp(-tt / .06)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / (l * .3))
        knock = sosfilt(butter(2, [150, 1200], "bandpass", fs=SR, output="sos"), rng.standard_normal(n)) * np.exp(-tt / .012)
        x = (x + knock * .5) * np.minimum(1, (l - tt) / .03).clip(0)
        i = int(t * SR)
        m = min(n, out.shape[1] - i)
        out[:, i:i + m] += x[:m] * (v / 127)
    return out


def toned(inst, hz):
    """An instrument through a gentle low-pass (12 dB per octave above `hz`): takes the edge off a bright sample."""
    def f(ns, total):
        return sosfilt(butter(2, hz, "lowpass", fs=SR, output="sos"), render_part(inst, ns, total), axis=1)
    f.__name__ = inst
    return f


# ---- the cues: each a list of segments (start, end, fade-in s, fade-out s, parts); a part is
# (instrument, notes on the episode clock, gain dB[, level curve]); a segment is silent outside start..end
def cue1(sparse):
    t0, s = 0.16, 0.51                       # beat 4 = 2.20, beat 14 = 7.30
    g = lambda notes, **k: grid(t0, s, notes, **k)  # noqa: E731
    bars = ["C", "Dm", "C", "G7", "C", "C"]
    root = {"C": (48, 43), "Dm": (50, 45), "G7": (43, 50)}   # an octave above the usual bass: it has to reach a phone
    third = {"C": (52, 55), "Dm": (53, 57), "G7": (53, 59)}
    hook = [n for n in HOOK] + [(b + 16, l, p) for b, l, p in HOOK[:6]] + [(20, .4, 72), (20.5, .4, 76), (21, .4, 79)]
    if sparse:  # the hook only where nobody is speaking over it: the first bar and the fall
        hook = HOOK[:6] + [(20, .4, 72), (20.5, .4, 76), (21, .4, 79)]
    fall = [(21.5, .4, 78, 80), (21.9, .4, 77, 70), (22.3, .4, 76, 58), (22.72, .6, 75, 46)]   # ends hanging on Eb
    bass, off, wood = [], [], []
    for i, c in enumerate(bars):
        o = i * 4
        bass += [(o, .6, root[c][0], 92)] + ([(o + 2, .6, root[c][1], 80)] if i < 5 else [])
        off += [(o + k, .4, p, 62) for k in ((1, 3) if i < 5 else (1,)) for p in third[c]]
        if 1 <= i < 5:
            wood += [(o + 1.5, .1, 76, 62), (o + 3.5, .1, 76, 70)]
    whoosh = [(2.20 + k * .045, .2, p, 70 + 6 * k) for k, p in enumerate((84, 86, 88, 91, 93, 96))]   # she shoots up
    poof = [(7.30 + k * .018, .9, p, 84) for k, p in enumerate((88, 84, 79, 76, 72))]                   # poof: a bus
    parts = [
        ("sfz:strings_pizz", g(hook, vel=84) + g(fall), -4), ("sfz:strings_pizz", chord(2.20, .3, (60, 64, 67), 104), -9),
        ("sfz:basses_pizz", g(bass), -8), ("sfz:celli_pizz", g(off), -9), ("kit:cozy", g(wood), -16),
        ("sfz:xylophone", whoosh, -11), ("sfz:glockenspiel", [(2.20 + 5 * .045, .5, 96, 80), (7.30, .6, 96, 70)], -15),
        ("sfz:celesta_real", poof, -9), ("sfz:tuba_stac", [(7.30, .3, 36, 96)], -8),
        ("kit:cozy", [(7.30, .2, 54, 88)], -16),
        ("sfz:cellos", [(12.35, .95, 56, 60), (13.25, 1.0, 55, 50)], -15, ramp(13.3, 14.4, 1, 0, 1)),  # the sigh: Ab, G
        ("kit:cozy", roll(14.60, 15.04, 38, 26, 78, .04), -13)]
    return [(0.0, 15.06, 0, .02, parts)]


def cue2(sparse):
    t0, s = 15.06, 0.455                     # bar 3 (beat 8) = 18.70; bar 11 (beat 40) = 33.26
    g = lambda notes, **k: grid(t0, s, notes, **k)  # noqa: E731
    bars = ["C", "G7", "C", "C", "F", "C", "F", "G7", "C", "G7"]
    root = {"C": (36, 43), "G7": (43, 38), "F": (41, 36)}
    tri = {"C": (60, 64, 67), "G7": (59, 62, 65), "F": (60, 65, 69)}
    tuba, off, snare, shaker = [], [], [], []
    for i, c in enumerate(bars):
        o = i * 4
        loud = i < 2
        beats = (0, 2) if i != 2 else (2,)
        tuba += [(o + k, .5, root[c][0 if k == 0 else 1], 96 if loud else 74) for k in beats]
        if i == 9:
            off += [(o + 1, .4, p, 54) for p in tri[c]]
            continue
        if i != 2:
            off += [(o + k, .4, p, 70 if loud else 54) for k in (1, 3) for p in tri[c]]
        if i == 0:
            snare += [(o + k, .1, 38, v) for k, v in ((0, 84), (.75, 50), (1, 78), (2, 84), (2.5, 56), (2.75, 50), (3, 80))]
        elif i >= 3:
            snare += [(o + 1, .1, 38, 44), (o + 3, .1, 38, 48)]
            shaker += [(o + k * .5, .1, 70, 58 if k % 2 else 44) for k in range(8)]
    snare += [(4, .1, 38, 84), (5, .1, 38, 80)]
    stab = t0 + 8 * s
    hero = [n for n in HERO[:2]] + [(0, 1.6, 79), (2, .5, 76), (2.5, .5, 79), (3, .9, 84)]
    answers = [] if sparse else g([(22.5, .4, 67, 62), (23, .5, 72, 66), (30.5, .4, 67, 58), (31, .5, 71, 62)])
    glitter = [(33.30 + k * .045, .9, p, 62 + 4 * k) for k, p in enumerate((84, 88, 91, 95, 96, 100, 103))]
    groove = [
        ("sfz:tuba_stac", g(tuba), -5), ("sfz:strings_pizz", g(off), -14),
        ("kit:cozy", g(snare) + [(t0 + 6 * s + t, l, p, v) for t, l, p, v in roll(0, 2 * s - .03, 38, 30, 100, .045)], -10),
        ("kit:cozy", g(shaker), -24),
        ("sfz:trumpet", grid(stab, s, hero, vel=112), -6),
        ("gm:brass_section", chord(stab, 1.5 * s, (48, 55, 60, 64, 67, 72), 118) + chord(stab + 3 * s, .9 * s, (55, 60, 64, 72), 104), -5),
        ("gm:timpani", [(stab, .8, 48, 122), (stab + 3 * s, .6, 48, 100), (stab + 3.5 * s, .5, 43, 92)], -6),
        ("kit:band", [(stab, 1.5, 49, 104)], -13),
        ("sfz:glockenspiel", [(stab, .8, 91, 90), (stab + 3 * s, .8, 96, 80)], -13),
        ("sfz:tuba", [(stab, 1.4 * s, 36, 112)], -7),
        ("sfz:trumpet_stac", answers, -16)]
    sting = [
        ("sfz:glockenspiel", glitter, -14), ("sfz:celesta_real", [(t, l, p - 12, v) for t, l, p, v in glitter], -14),
        ("kit:cozy", [(33.30, .5, 83, 70), (33.30, .5, 81, 64)], -20),
        ("sfz:basses_pizz", [(33.26, .8, 48, 70)], -14)]
    held = [   # C augmented, low and soft: "...and you gotta swallow"
        ("sfz:cellos", [(34.95, 2.35, 48, 62)], -20), ("sfz:violins", [(34.85, 2.4, 64, 56), (34.85, 2.4, 68, 52)], -23),
        ("sfz:basses_pizz", [(35.08, .9, 48, 64)], -18)]
    return [(15.06, 33.20, 0, .25, groove), (33.20, 34.85, .001, .25, sting), (34.80, 38.00, .001, .5, held)]


def cue3(sparse):
    cl = [(38.20, .78, 57, 78), (39.03, .78, 60, 76), (39.87, 1.25, 64, 80),             # A C E...
          (42.60, .78, 63, 72), (43.43, .78, 64, 74), (44.27, .80, 60, 66), (45.10, .95, 59, 54)]   # D# E C, B (left open)
    ticks = [(41.30 + k * .1, .05, 76 if k % 2 == 0 else 75, 56 + 4 * k) for k in range(10)]
    run = [(41.30 + k * .1, .12, p, 50 + 2 * k) for k, p in enumerate((88, 86, 84, 83, 81, 79, 77, 76, 74, 72))]
    return [(38.03, 46.30, .001, .4, [
        ("sfz:clarinet", cl, -4), ("sfz:basses_pizz", [(38.20, 1.2, 45, 66), (42.60, 1.2, 45, 60)], -9),
        ("kit:cozy", ticks, -12), ("sfz:xylophone", run, -17)])]


def cue4(sparse):
    hit, s = 48.06, 0.84375                  # bar 7 (beat 24) = 68.31
    g = lambda notes, **k: grid(hit, s, notes, **k)  # noqa: E731
    line_lvl = lambda t: np.where(t < hit + 4 * s, 1.0, 0.55)  # noqa: E731  (loud once, then under the scolding)
    pulse_t, pulse_b, drone = [], [], []
    roots = [(36, 43), (35, 43), (36, 43), (38, 43), (36, 43)]
    for bar in range(1, 5):
        o = bar * 4
        pulse_t += [(o, .6, 48, 82), (o + 2, .6, 43, 70)]
        pulse_b += [(o + k, .5, 36 if k != 3 else 43, 88 if k == 0 else 70) for k in range(4)]
        drone += [(o, 3.9, p, 60) for p in roots[bar] + (48,)]
    pulse_b += [(k, .5, 36, 80) for k in (1, 2, 3)]
    rise = [(20 + k * .5, .3, 48 + k) for k in range(4)] + [(22 + k * .25, .2, 52 + k) for k in range(8)]   # C3 up to B3
    rise = [(b, l, p, int(62 + 5 * i)) for i, (b, l, p) in enumerate(rise)]
    a = [
        ("sfz:cellos", chord(46.30, 1.7, (36, 43), 90), -6, ramp(46.30, 47.95)),
        ("synth:sub_bass", [(46.30, 1.72, 36, 90)], -12, ramp(46.30, 47.95)),
        ("gm:tremolo_strings", chord(46.30, 1.7, (48, 49), 80), -12, ramp(46.30, 47.95)),
        ("gm:timpani", roll(47.25, 48.0, 43, 36, 104, .07) + [(hit, 1.2, 48, 127), (hit, 1.2, 43, 120)] + g(pulse_t)
         + [(hit + (22 + k * .25) * s, .2, 48, 70 + 6 * k) for k in range(8)], -4),
        (thud, [(hit, 1.4, 45, 127)], -5),
        ("kit:band", [(hit, 2.0, 49, 110), (hit, .3, 36, 120)]
         + [(hit + 20 * s + t, l, p, v) for t, l, p, v in roll(0, 4 * s - .005, 38, 22, 112, .04)], -9),
        ("synth:organ_gospel", chord(hit, 2.4, (36, 43, 48, 51, 55), 110), -9),
        ("gm:brass_section", chord(hit, 1.6, (36, 48, 55, 60, 63), 122), -6),
        ("sfz:horn", chord(hit, 1.6, (51, 55), 110), -12),
        ("sfz:tuba", g(VILLAIN, vel=104), -5, line_lvl),
        ("sfz:trombone", g(VILLAIN, vel=100, shift=12), -6, line_lvl),
        ("sfz:basses_pizz", g(pulse_b), -8), ("sfz:celli_pizz", g(pulse_b, shift=12), -11),
        ("synth:organ_soft", g(drone), -19),
        ("sfz:cellos_spic", g(rise), -7), ("sfz:violins_spic", g(rise, shift=12), -11),
        ("gm:tremolo_strings", chord(64.70, 3.7, (43, 55), 90), -7, ramp(64.70, 68.2, .1, 1)),
        ("sfz:trombone", [(hit + 20 * s, 4.2 * s, 43, 100)], -8, ramp(hit + 20 * s, 68.25, .25, 1)),
        ("sfz:tuba", [(hit + 20 * s, 4.2 * s, 31, 100)], -8, ramp(hit + 20 * s, 68.25, .25, 1))]
    b = [("sfz:bassoon_stac", [(68.31, .16, 55, 84), (68.50, .16, 51, 68), (68.70, .3, 48, 54)], -14),
         ("sfz:basses_pizz", [(68.70, .6, 36, 50)], -17)]
    c = [("gm:timpani", [(69.90, .6, 48, 64), (69.90 + s, .6, 43, 70), (69.90 + 2 * s, .6, 48, 80)], -11),
         ("sfz:basses_pizz", [(69.90, .5, 36, 72), (69.90 + s, .5, 36, 76), (69.90 + 2 * s, .5, 36, 84)], -13),
         ("sfz:celli_pizz", [(69.90, .5, 48, 72), (69.90 + s, .5, 48, 76), (69.90 + 2 * s, .5, 48, 84)], -15),
         ("sfz:tuba", [(69.90 + s, 1.3, 36, 84)], -12, ramp(70.7, 71.8, .5, 1)),
         ("sfz:trombone", [(69.90 + s, 1.3, 48, 84), (69.90 + 2 * s, .5, 51, 96)], -12, ramp(70.7, 71.8, .5, 1)),
         ("synth:organ_soft", chord(69.95, 2.1, (36, 43, 48), 80), -19, ramp(69.95, 71.8, .15, 1))]
    return [(46.30, 68.31, .01, .006, a), (68.31, 69.88, 0, .2, b), (69.90, 71.796, 0, .008, c)]


def cue5(sparse):
    hit, s = 80.74, 60 / 132
    hero = [(-1, .75, 72, 96), (-.25, .25, 72, 100), (0, 2, 79, 116), (2, .5, 76, 108), (2.5, .5, 79, 110), (3, 1, 84, 118),
            (4, .5, 81, 100), (4.5, .5, 79, 84), (5, .55, 77, 64), (5.62, .8, 79, 44)]   # ...and never reaches the top
    down = ramp(hit + 3.6 * s, hit + 5.2 * s, 1, .12, 1)
    parts = [
        ("kit:band", roll(80.22, 80.72, 38, 28, 108, .035) + [(hit, 2.0, 49, 116), (hit, .3, 36, 110),
                                                               (hit + 3 * s, 1.5, 57, 100)], -8),
        ("gm:timpani", roll(80.30, 80.72, 43, 40, 100, .06) + [(hit, .9, 48, 124), (hit + 2 * s, .3, 43, 96),
                                                                (hit + 2.5 * s, .3, 43, 100), (hit + 3 * s, .8, 48, 118),
                                                                (hit + 4 * s, .6, 41, 90)], -5),
        ("sfz:trumpet", grid(hit, s, hero), -5),
        ("sfz:trumpet_ff", grid(hit, s, hero[2:7], shift=-12), -12, down),
        ("gm:brass_section", chord(hit, 1.9 * s, (48, 55, 60, 64, 67, 72), 120) + chord(hit + 3 * s, .95 * s, (48, 55, 60, 64, 72), 118)
         + chord(hit + 4 * s, .9 * s, (53, 57, 60, 65), 100), -5, down),
        ("sfz:horn", chord(hit, 1.9 * s, (55, 60, 64), 110) + chord(hit + 3 * s, .95 * s, (55, 60, 64), 108), -12, down),
        ("sfz:tuba", [(hit, 1.8 * s, 36, 112), (hit + 3 * s, .9 * s, 36, 108), (hit + 4 * s, .9 * s, 41, 90)], -8, down),
        ("sfz:glockenspiel", [(hit, .8, 91, 96), (hit + 3 * s, .8, 96, 96)], -12),
        ("gm:tubular_bells", [(hit, 1.5, 72, 100), (hit + 3 * s, 1.2, 72, 96)], -12),
        (thud, [(hit, 1.0, 45, 110)], -9)]
    return [(80.20, 83.96, .003, .28, parts)]


def cue6(sparse):
    t0, s = 86.214, 60 / 84
    lead = [(-1, .5, 72, 70), (-.25, .2, 72, 66), (0, 1.2, 79, 78), (2, .45, 76, 66), (2.5, .45, 79, 70),
            (3, 1.3, 83, 74), (4.4, 1.1, 82, 54)]                       # reaches for C, lands on B, sags to Bb
    echo = [(6, .45, 69, 70), (6.5, .45, 67, 64), (7, 1.3, 65, 56)]     # A G F... and gives up
    voice = "ekey:toy" if sparse else toned("sfz:trumpet_harmon", 2000)
    limp = [(voice, grid(t0, s, lead), -6), (voice, grid(t0, s, echo), -11)]
    limp += [
        ("sfz:tuba_stac", grid(t0, s, [(0, .4, 36, 70), (2, .4, 43, 60), (4, .4, 36, 62), (6, .4, 41, 54)]), -9),
        ("sfz:celli_pizz", grid(t0, s, [(k, .4, p, 50) for k in (1, 3, 5) for p in (52, 55)] + [(7, .4, 53, 44), (7, .4, 57, 44)]), -13)]
    h0, hs = 93.50, 0.475
    back = [
        ("sfz:strings_pizz", grid(h0, hs, HOOK[:6], vel=80), -5), ("sfz:strings_pizz", chord(95.40, .3, (48, 55, 60, 64, 72), 118), -4),
        ("sfz:basses_pizz", [(h0, .5, 48, 84), (h0 + 2 * hs, .5, 43, 76)], -9), ("sfz:basses_pizz", [(95.40, .3, 36, 112)], -6),
        ("sfz:celli_pizz", [(h0 + hs, .3, 52, 56), (h0 + hs, .3, 55, 56), (h0 + 3 * hs, .3, 52, 56), (h0 + 3 * hs, .3, 55, 56)], -10),
        ("sfz:celli_pizz", [(95.40, .3, 48, 104)], -9),
        ("kit:cozy", [(h0 + 1.5 * hs, .1, 76, 60), (95.40, .1, 76, 96), (95.40, .2, 36, 84)], -14),
        ("sfz:xylophone", [(95.40, .2, 84, 90)], -14)]
    return [(85.45, 92.40, 0, .2, limp), (93.48, 95.75, 0, .05, back)]


CUE_FN = [cue1, cue2, cue3, cue4, cue5, cue6]
META = [  # name, bpm, key, what it is
    ("Tiptoe", 117.65, "C major", "Pizzicato strings play the sly hook (C E G, F# G E) over pizzicato basses and celli and a "
     "woodblock; a xylophone whoosh at 2.20, a celesta 'poof' with a tuba bump at 7.30; the hook falls away into the dip "
     "at 11.8, a two-note cello sigh, a soft snare roll into cue 2."),
    ("Mister Mighty", 131.87, "C major", "Tuba oom-pah, pizzicato off-beats and a parade snare; the hero fanfare's first bar "
     "on trumpet, brass, timpani and a cymbal with its downbeat on 18.70; a quiet groove under the dialogue with two "
     "small trumpet answers; glockenspiel and celesta glitter at 33.30; a held C augmented chord on low strings."),
    ("Ten months", 72.0, "A minor", "The hook at walking pace on one low clarinet (A C E, then D# E C, ending open on B), "
     "two bass notes, a woodblock and xylophone ticking run for the calendar at 41.3-42.3."),
    ("Tremble", 71.11, "C minor", "A low swell under the shadow, the hit on 48.06 (timpani, bass drum, organ, low brass), "
     "a tuba and trombone line (C Eb D B, C F Eb D Db C) over a slow timpani and bass pulse, a chromatic run with snare "
     "and timpani rolls from 64.9, a dead stop at 68.31 with a three-note bassoon fall, a restart at 69.90, cut at 71.80."),
    ("Number one", 132.0, "C major", "Silent to 80.2; a snare roll, then the hero fanfare with its downbeat on 80.74 on full "
     "brass, timpani, cymbals and bells; the players drop out through the second bar and it stops short of its last note."),
    ("Number two", 84.0, "C major", "The hero fanfare on one harmon-muted trumpet that reaches for the top C, lands on B "
     "and sags; a limp tuba and pizzicato; a rest; the hook again at 93.5 and a one-chord pizzicato button at 95.40.")]


# ---- rendering
def render_part(inst, notes, total):
    """One part on a private clock (notes in seconds) -> (2, n) float32 at SR."""
    rng = np.random.default_rng(11)
    if not notes:
        return np.zeros((2, int(total * SR)), np.float32)
    if callable(inst):
        y = inst(notes, total)
    elif inst.startswith("ekey:"):
        import soundfile as sf

        y = np.zeros((2, int(total * SR)), np.float32)
        for t, l, p, v in notes:
            smp, _ = sf.read(B.render_sample(inst, int(p), 110 if v >= 88 else 64))
            smp = smp.T.astype(np.float32)
            n = min(smp.shape[1], int((l + .25) * SR))
            env = np.ones(n, np.float32)
            cut = int(l * SR)
            if cut < n:
                env[cut:] = np.linspace(1, 0, n - cut)
            i = int(t * SR)
            y[:, i:i + n] += smp[:, :n] * env * (v / 110)
    elif inst.startswith("gm:"):
        y = R.render_track(Track(inst, "lead", inst[3:], list(notes)), 60, total, rng)   # 60 BPM: beats are seconds
    else:
        y = I.render(K.register(inst), list(notes), total, rng)
    y = np.asarray(y, np.float32)
    if y.ndim == 1:
        y = np.stack([y, y])
    out = np.zeros((2, int(total * SR)), np.float32)
    n = min(out.shape[1], y.shape[1])
    out[:, :n] = y[:, :n]
    return out


def render_cue(i, sparse=False):
    """The cue as (2, n) at SR, its first sample on the cue's In time, silent where its segments are."""
    c0, c1 = CUES[i]
    n = int(round((c1 - c0) * SR))
    out = np.zeros((2, n), np.float32)
    pad, tail = 0.5, 3.0
    for s0, s1, fin, fout, parts in CUE_FN[i](sparse):
        total = (s1 - s0) + pad + tail
        mix = np.zeros((2, int(total * SR)), np.float32)
        t = np.arange(mix.shape[1]) / SR + s0 - pad          # the episode clock of each sample
        for part in parts:
            inst, notes, gain = part[:3]
            name = inst if isinstance(inst, str) else inst.__name__
            ns = [(st - s0 + pad - LAT.get(name, 0.0), l, p, v) for st, l, p, v in notes]
            y = render_part(inst, ns, total)
            pk = np.abs(y).max() or 1.0
            y = y / pk * 10 ** (gain / 20) * 0.5
            if len(part) > 3:
                y = y * part[3](t).astype(np.float32)
            mix += y
        env = np.ones(mix.shape[1], np.float32)
        env[t < s0] = 0
        env[t >= s1] = 0
        if fin:
            k = (t >= s0) & (t < s0 + fin)
            env[k] = (t[k] - s0) / fin
        if fout:
            k = (t >= s1 - fout) & (t < s1)
            env[k] = ((s1 - t[k]) / fout) ** 2
        mix *= env
        a = int(round((s0 - c0) * SR)) - int(round(pad * SR))
        lo, hi = max(0, a), min(n, a + mix.shape[1])
        out[:, lo:hi] += mix[:, lo - a:hi - a]
    return out


def lufs(y, sr=SR):
    import pyloudnorm as pyln

    return float(pyln.Meter(sr).integrated_loudness(np.ascontiguousarray(y.T, dtype=np.float64)))


def mono_lows(y, hz=120):
    """X9: below about 120 Hz both channels carry the same signal."""
    sos = butter(4, hz, "lowpass", fs=SR, output="sos")
    low = sosfiltfilt(sos, y, axis=1)
    return (y - low + low.mean(axis=0, keepdims=True)).astype(np.float32)


def true_peak_db(y, sr):
    up = resample_poly(y, 4, 1, axis=1)
    return float(20 * np.log10(max(np.abs(up).max(), np.abs(y).max()) + 1e-12))


def master(cues):
    """Each cue to its loudness, all laid on the episode clock, the whole to TARGET_LUFS under the peak ceiling,
    resampled to 48 kHz, and the silences set to exact zero (the resampler's filter would ring into them)."""
    full = np.zeros((2, int(round(TOTAL * SR))), np.float32)
    for (c0, c1), y, tgt in zip(CUES, cues, CUE_LUFS):
        y = mono_lows(y) * 10 ** ((tgt - lufs(y)) / 20)
        a = int(round(c0 * SR))
        full[:, a:a + y.shape[1]] += y[:, :full.shape[1] - a]
    gain, ceil = 1.0, CEILING_DB
    for _ in range(6):
        over = db(np.abs(full * gain).max()) - ceil
        x = R.limit(full * gain, ceiling_db=ceil)
        y = resample_poly(x.astype(np.float64), 160, 147, axis=1)
        n = int(round(TOTAL * OUT_SR))
        y = np.pad(y, ((0, 0), (0, max(0, n - y.shape[1]))))[:, :n]
        err = TARGET_LUFS - lufs(y, OUT_SR)
        tp = true_peak_db(y, OUT_SR)
        if abs(err) < 0.05 and tp < -3.05:
            break
        gain *= 10 ** (err / 20)
        if tp >= -3.05:
            ceil -= tp + 3.2
    t = np.arange(y.shape[1]) / OUT_SR
    keep = np.zeros(y.shape[1], bool)
    for i in range(len(CUES)):
        for s0, s1, *_ in CUE_FN[i](False):
            keep |= (t >= s0) & (t < s1)
    y[:, ~keep] = 0.0
    f = int(.03 * OUT_SR)
    y[:, -f:] *= np.linspace(1, 0, f) ** .5     # the button rings to the last frame, then the file ends clean
    print("limiter: the loudest peak was turned down by", round(max(0.0, over), 1), "dB", flush=True)
    return y.astype(np.float32)


def write_wav(y, path):
    import soundfile as sf

    tmp = path.with_name("." + path.stem + ".tmp.wav")   # OneDrive or a player never sees a half-written file
    sf.write(str(tmp), np.ascontiguousarray(y.T), OUT_SR, subtype="PCM_24")
    tmp.replace(path)


# ---- checks, all on the written 48 kHz files
def level_curve(y, sr, win=.004):
    """Peak level in 4 ms windows every 1 ms: (times, level)."""
    m = np.abs(y).max(axis=0)
    hop, w = sr // 1000, int(win * sr)
    k = (len(m) - w) // hop
    idx = np.arange(k)[:, None] * hop + np.arange(w)[None, :]
    return np.arange(k) * hop / sr + win / 2, m[idx].max(axis=1)


def onset(t, lv, target, pre=(-.30, -.06), look=.12):
    """Where the level first climbs halfway from what came before (its 90th percentile) to the peak just after."""
    before = np.percentile(lv[(t >= target + pre[0]) & (t < target + pre[1])], 90)
    k = (t >= target - look) & (t <= target + look)
    peak = lv[k].max()
    thr = before + .5 * (peak - before)
    above = np.nonzero(k & (lv >= thr))[0]
    return float(t[above[0]]), float(20 * np.log10(peak / (before + 1e-9)))


def db(x):
    return float(20 * np.log10(x + 1e-12))


def band_share(y, sr, lo=300, hi=3000):
    """The share of the energy between lo and hi, in dB relative to the whole signal."""
    sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
    return float(10 * np.log10((sosfilt(sos, y, axis=1) ** 2).sum() / ((y ** 2).sum() + 1e-20) + 1e-20))


def check(folder=OUT, name="ep1_music_full.wav"):
    import soundfile as sf

    y, sr = sf.read(str(folder / name), always_2d=True)
    y = y.T
    t, lv = level_curve(y, sr)
    seg = lambda a, b: y[:, int(round(a * sr)):int(round(b * sr))]  # noqa: E731
    rep = {"file": name, "sample_rate": sr, "samples": int(y.shape[1]), "seconds": y.shape[1] / sr,
           "lufs": round(lufs(y, sr), 2), "true_peak_db": round(true_peak_db(y, sr), 2),
           "silence_71.80_78.70_peak_db": round(db(np.abs(seg(*SILENCE)).max()), 1),
           "silence_78.70_80.20_peak_db": round(db(np.abs(seg(78.70, 80.20)).max()), 1),
           "silence_84.00_85.24_peak_db": round(db(np.abs(seg(84.00, 85.24)).max()), 1)}
    hits = {}
    for label, target in HITS.items():
        at, rise = onset(t, lv, target)
        hits[label] = {"target": target, "measured": round(at, 4), "error_ms": round((at - target) * 1000, 1),
                       "rise_db": round(rise, 1)}
    # the dead stop at 68.31, measured on the whole mix and on the band above 2 kHz (the snare roll and violins)
    th, lh = level_curve(sosfilt(butter(4, 2000, "highpass", fs=sr, output="sos"), y, axis=1), sr)
    k = (th >= 67.8) & (th < 68.31 + .15)
    hf_last = th[np.nonzero(k & (lh > np.percentile(lh[(th >= 67.9) & (th < 68.25)], 90) * 10 ** (-12 / 20)))[0][-1]]
    loud = np.percentile(lv[(t >= 67.9) & (t < 68.25)], 50)      # the build's usual level in its last third of a second
    k = (t >= 67.8) & (t < 68.31 + .15)
    last = t[np.nonzero(k & (lv > loud * 10 ** (-6 / 20)))[0][-1]]  # the last moment within 6 dB of it
    hits["almost-sneeze stop"] = {"target": 68.31, "measured": round(float(last), 4),
                                  "error_ms": round((float(last) - 68.31) * 1000, 1),
                                  "level_100ms_after_db": round(db(lv[(t >= 68.41) & (t < 68.46)].max()) - db(loud), 1),
                                  "last_snare_or_string_hit": round(float(hf_last), 4)}
    # the out at 71.80: the last sample above -70 dBFS
    m = np.abs(y).max(axis=0)
    idx = np.nonzero(m[:int(78.0 * sr)] > 10 ** (-70 / 20))[0][-1]
    hits["hard out"] = {"target": 71.80, "measured": round(idx / sr, 4), "error_ms": round((idx / sr - 71.80) * 1000, 1),
                        "level_last_50ms_db": round(db(np.abs(seg(71.74, 71.79)).max()), 1)}
    rep["hits"] = hits
    rep["cues"] = [{"cue": i + 1, "lufs": round(lufs(seg(a, b), sr), 2), "peak_db": round(db(np.abs(seg(a, b)).max()), 1),
                    "band_300_3000_db": round(band_share(seg(a, b), sr), 1),
                    "above_200hz_db": round(band_share(seg(a, b), sr, 200, 16000), 1)} for i, (a, b) in enumerate(CUES)]
    ls = [c["lufs"] for c in rep["cues"]]
    rep["cue_lufs_spread"] = round(max(ls) - min(ls), 2)
    rep["cue5_doorbell_clear_from"] = round(float(np.nonzero(m[:int(85.0 * sr)] > 10 ** (-70 / 20))[0][-1]) / sr, 3)
    rep["button_onset"] = round(onset(t, lv, 95.40, pre=(-.25, -.05), look=.08)[0], 4)
    return rep


def melody_report():
    v = lambda ns: [(b, l, p, 90) for b, l, p in ns]  # noqa: E731
    return {"hook": critic.melody_rules(v(HOOK)), "hero": critic.melody_rules(v([(b + 1, l, p) for b, l, p in HERO])),
            "villain": critic.melody_rules(v(VILLAIN))}


NOTES = """# "In this anime..." Episode 1 underscore (made {date} with tools/in_this_anime_music.py)

**Nobody has listened to this yet.** It was written and checked by numbers only (loudness, peaks, onsets, spectra).

**Style:** a small comedy pit orchestra, not a track: pizzicato strings, tuba, woodblock, celesta and one clarinet, with
real brass and timpani only at the three moments the picture asks for them. Chosen because plucked and low instruments
decay fast and sit mostly under 300 Hz or in short notes, so near-constant dialogue stays clear, and because playing the
hero and villain music completely straight is what makes the sneeze and the bathrobe funny. Two ideas carry it: a sly
tiptoe hook (cues 1, 3 and the very end) and a hero fanfare (cue 2 at "I am here!", cue 5 too grand, cue 6 limp on a
muted trumpet that misses its top note). Original notes; no existing tune is quoted or imitated.

**Alternate:** `alternates/ep1_music_full_sparse.wav` (same timings and levels): the hook plays only where nobody is
speaking, the trumpet answers in cue 2 are gone, and cue 6's fanfare is on a toy piano instead of the muted trumpet.

**Could not do / know:** no listening test; the hits are placed from the brief's timestamps, not checked against the
picture; cue 3 uses a soft bass note and the calendar ticks besides the one clarinet. The harmon-muted trumpet in cue 6
is bright even after a 2 kHz low-pass (about as much energy above 3 kHz as below): if it pokes through Mighty's lines,
use the sparse alternate's toy piano. Cue 4 is mostly below 300 Hz, so on a phone speaker it reads quieter than the rest.

{table}
"""


def main():
    import datetime

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "alternates").mkdir(exist_ok=True)
    if "--check" not in sys.argv:
        for sparse, path in ((False, OUT / "ep1_music_full.wav"), (True, OUT / "alternates" / "ep1_music_full_sparse.wav")):
            cues = []
            for i in range(len(CUES)):
                cues.append(render_cue(i, sparse))
                print("rendered cue", i + 1, "sparse" if sparse else "", flush=True)
            y = master(cues)
            write_wav(y, path)
            if not sparse:
                for i, (a, b) in enumerate(CUES):
                    write_wav(y[:, int(round(a * OUT_SR)):int(round(b * OUT_SR))], OUT / f"cue{i + 1}.wav")
    rep = check()
    alt = check(OUT / "alternates", "ep1_music_full_sparse.wav")
    info = {"title": "In this anime... Episode 1 underscore", "file": "ep1_music_full.wav", "sample_rate": OUT_SR,
            "seconds": TOTAL, "listened_to": False,
            "cues": [{"file": f"cue{i + 1}.wav", "name": META[i][0], "start": a, "end": b, "bpm": META[i][1], "key": META[i][2],
                      "lufs": rep["cues"][i]["lufs"], "peak_db": rep["cues"][i]["peak_db"],
                      "band_300_3000_db": rep["cues"][i]["band_300_3000_db"], "desc": META[i][3]}
                     for i, (a, b) in enumerate(CUES)],
            "silence": {"start": SILENCE[0], "end": SILENCE[1]}, "checks": rep, "alternate_checks": alt,
            "critic_melody_rules": melody_report(),
            "credits": "Sounds: VSCO-2 CE, VCSL (Versilian Studios, CC0); Sonatina Symphonic Orchestra (CC Sampling Plus); "
                       "FreePats Clarinet (CC0); Unruly Drums (Karoryfer, CC0); MuldjordKit (DrumGizmo team, CC-BY 4.0); "
                       "GeneralUser GS (S. Christian Collins); MouthMixer's own synths."}
    (OUT / "info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    rows = ["| Check | Result |", "|---|---|",
            f"| Length | {rep['samples']} samples at {rep['sample_rate']} Hz = {rep['seconds']:.3f} s |",
            f"| Loudness | {rep['lufs']} LUFS integrated, true peak {rep['true_peak_db']} dBFS |",
            f"| Silence 71.80-78.70 | peak {rep['silence_71.80_78.70_peak_db']} dBFS (digital zero) |"]
    rows += [f"| {k} ({v['target']}) | {v['measured']} s ({v['error_ms']:+} ms) |" for k, v in rep["hits"].items()]
    rows += [f"| Cue {c['cue']} | {c['lufs']} LUFS, 300-3000 Hz share {c['band_300_3000_db']} dB |" for c in rep["cues"]]
    rows += [f"| Cue loudness spread | {rep['cue_lufs_spread']} LU |"]
    (OUT / "NOTES.md").write_text(NOTES.format(date=datetime.date.today().isoformat(), table="\n".join(rows)), encoding="utf-8")
    print(json.dumps({"main": rep, "sparse": alt, "melody": info["critic_melody_rules"]}, indent=1))


if __name__ == "__main__":
    main()
