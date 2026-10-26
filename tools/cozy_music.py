"""Cozy game music (Tomodachi Life / Bee Swarm Simulator feel) for small Roblox games: two melodies, many moods.
Each theme comes in two instrument sets on the same notes: "Toybox" (docs/COZY_MUSIC_RESEARCH.md: xylophone, glockenspiel,
kalimba, toy piano, ukulele and
acoustic guitar strums, recorder / ocarina / accordion / clarinet leads, hand percussion (claps, woodblock, shakers,
claves) on a soft kick; day themes fast and bright, the second section lifted a whole step, night slowed to a waltz,
danger themes in minor with the drums stripped or driving) and "Undertale" (docs/UNDERTALE_MUSIC_RESEARCH.md: a
plain General MIDI soundfont, 12.5% / 25% pulse and triangle waves, a standard GM kit). Every theme is a seamless loop (rendered twice; the second
pass carries the first pass's tails into its start), plus two short jingles, all levelled to the same loudness. Also
writes each theme's MIDI (open it in Blocks with Song > Import MIDI to change it) and the listening page.
Usage: python tools/cozy_music.py [out folder]
"""
import html
import json
import sys
from pathlib import Path

import numpy as np
import pretty_midi

from mouthmixer.app import blocks as B  # the synthesized keyboards (celesta, music box, toy piano, vibes, bells)
from mouthmixer.arrange import instruments as I
from mouthmixer.arrange import render as R
from mouthmixer.arrange import styles  # noqa: F401
from mouthmixer.arrange.arranger import Track
from mouthmixer.arrange.render import write_audio
from mouthmixer.studio import refkit as K

SR = 44100
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "cozy-game-music"
LEVEL_DB = -16.0  # every file's RMS (dBFS), so switching tracks in game never jumps in loudness

# ---- the two melodies, (beat, length, MIDI pitch), 8 bars each
MAIN = [  # C major, bouncy: a little hop up, an answer, home
    (0, .5, 67), (.5, .5, 64), (1, .5, 67), (1.5, .5, 69), (2, 1, 67), (3, 1, 64),
    (4, .5, 65), (4.5, .5, 67), (5, .5, 69), (5.5, .5, 71), (6, 1.5, 72), (7.5, .5, 71),
    (8, .5, 69), (8.5, .5, 67), (9, .5, 65), (9.5, .5, 64), (10, 1, 62), (11, 1, 67),
    (12, .5, 64), (12.5, .5, 62), (13, 2, 60), (15, 1, 67),
    (16, .5, 67), (16.5, .5, 64), (17, .5, 67), (17.5, .5, 69), (18, 1, 67), (19, 1, 64),
    (20, .5, 65), (20.5, .5, 67), (21, .5, 69), (21.5, .5, 71), (22, 1, 72), (23, 1, 74),
    (24, .5, 76), (24.5, .5, 74), (25, .5, 72), (25.5, .5, 71), (26, 1, 69), (27, 1, 71),
    (28, 2.5, 72), (30.5, .5, 67), (31, 1, 71),
]
MAIN_CHORDS = ["C", "F G7", "F", "C G7", "C", "F G", "Am F", "C G7"]  # per bar (two names = half a bar each)
SECOND = [  # A minor, curious / mysterious; in major (C) for Exploring
    (0, 1, 69), (1, .5, 72), (1.5, .5, 71), (2, .5, 69), (2.5, .5, 64), (3, 1, 69),
    (4, .5, 67), (4.5, .5, 69), (5, .5, 71), (5.5, .5, 72), (6, 1, 74), (7, 1, 71),
    (8, 1, 72), (9, .5, 71), (9.5, .5, 69), (10, .5, 67), (10.5, .5, 64), (11, 1, 65),
    (12, 2, 64), (14, .5, 64), (14.5, .5, 68), (15, 1, 71),
    (16, 1, 69), (17, .5, 72), (17.5, .5, 71), (18, .5, 69), (18.5, .5, 64), (19, 1, 69),
    (20, .5, 67), (20.5, .5, 69), (21, .5, 71), (21.5, .5, 72), (22, 1, 74), (23, 1, 76),
    (24, .5, 72), (24.5, .5, 74), (25, 1, 76), (26, .5, 74), (26.5, .5, 72), (27, 1, 71),
    (28, 3, 69), (31, 1, 64),
]
SECOND_CHORDS = ["Am", "G", "F", "E", "Am", "G", "F E", "Am"]
TONES = {"C": [0, 4, 7], "F": [5, 9, 0], "G": [7, 11, 2], "G7": [7, 11, 2, 5], "Am": [9, 0, 4], "E": [4, 8, 11], "Dm": [2, 5, 9]}
ROOT = {"C": 0, "F": 5, "G": 7, "G7": 7, "Am": 9, "E": 4, "Dm": 2}


def chords_at(prog, bar_len=4, first_only=False):
    """[(start beat, length, name)] for 8 bars."""
    out = []
    for bar, c in enumerate(prog):
        names = c.split()[:1] if first_only else c.split()
        for k, n in enumerate(names):
            ln = bar_len / len(names)
            out.append((bar * bar_len + k * ln, ln, n))
    return out


def to_major(notes):  # the second melody in C major (Exploring): A minor degrees moved to C major, G#->G
    m = {69: 72, 72: 76, 71: 74, 64: 67, 67: 71, 74: 77, 76: 79, 65: 69, 68: 71}
    return [(b, l, m.get(p, p + 3)) for b, l, p in notes]


def waltz(notes):
    """A 4/4 melody as a 3/4 waltz (Tomodachi Life's night map is in 3/4): each bar squeezed to three beats on an
    eighth grid; a note landing on a taken eighth is dropped."""
    out, taken = [], set()
    for b, l, p in notes:
        bar, w = divmod(b, 4)
        nb = bar * 3 + round(w * 1.5) / 2
        if nb in taken:
            continue
        taken.add(nb)
        out.append((nb, max(.5, round(l * 1.5) / 2), p))
    return out


def at(notes, offset):  # a part moved later by `offset` beats (the second section of a 16-bar loop)
    return [(b + offset, l, p, v) for b, l, p, v in notes]


# ---- part makers (notes in beats: (beat, length, pitch, velocity))
def melody(notes, shift=0, vel=96, every=1, swing=0.0):
    out = []
    for i, (b, l, p) in enumerate(notes):
        if every > 1 and i % every:
            continue
        if swing and (b * 2) % 2 == 1:
            b += swing
        out.append((b, l * 0.92, p + shift, vel))
    return out


def voicing(n, shift, low):
    return sorted(low + (t + shift - low) % 12 for t in TONES[n])


def bass(prog, pattern="hop", shift=0, vel=92, bar_len=4):
    out = []
    for st, ln, n in chords_at(prog, bar_len, first_only=bar_len == 3):
        r = 36 + (ROOT[n] + shift) % 12
        if pattern == "hop":  # bouncy root - fifth on the beats
            for k in range(int(ln)):
                out.append((st + k, 0.4, r if k % 2 == 0 else r + 7, vel))
        elif pattern == "drive":
            for k in range(int(ln * 2)):
                out.append((st + k * 0.5, 0.4, r + (12 if k % 4 == 3 else 0), vel))
        elif pattern == "long":
            out.append((st, ln * 0.95, r, vel - 10))
    return out


def chords(prog, style="offbeat", shift=0, low=60, vel=64, swing=0.0, bar_len=4):
    out = []
    for st, ln, n in chords_at(prog, bar_len, first_only=bar_len == 3):
        ps = voicing(n, shift, low)
        if style == "offbeat":  # accordion / guitar chops on the off-beats
            for k in range(int(ln)):
                out += [(st + k + 0.5 + swing, 0.3, p, vel) for p in ps]
        elif style == "strum":  # ukulele: down, down-up, up-down-up (notes together = one strum in gtr: mode)
            for k in (0, 1, 1.5, 2.5, 3, 3.5):
                if k < ln:
                    out += [(st + k, 0.45, p, vel - (10 if k % 1 else 0)) for p in ps]
        elif style == "held":
            out += [(st, ln * 0.98, p, vel) for p in ps]
        elif style == "stab":  # boss brass: short hits on 1 and the and of 2
            for k in (0, 1.5, 3):
                if k < ln:
                    out += [(st + k, 0.25, p, vel) for p in ps]
        elif style == "waltz":  # harp: the root low on 1, the chord on 2 and 3
            out.append((st, 1.8, 36 + 12 + (ROOT[n] + shift) % 12, vel + 8))
            out += [(st + k, 0.9, p, vel) for k in (1, 2) for p in ps]
        elif style == "arp":
            seq = ps + [ps[0] + 12] + ps[::-1][1:]
            for k in range(int(ln * 2)):
                out.append((st + k * 0.5, 0.9, seq[k % len(seq)], vel))
    return out


# GM notes on kit:cozy: 36 kick, 38 snare, 42 hat, 39 clap, 76 woodblock, 77 log drum, 75 claves, 70 shaker hit,
# 69 shaker shake, 82 small shaker, 54 tambourine, 81 triangle, 83 sleigh bells, 49 crash, 45-50 toms
def drums(bars=8, style="cozy", swing=0.0):
    out = []
    for bar in range(bars):
        o = bar * 4
        fill = bar % 8 == 7
        if style == "cozy":  # Bee Swarm field feel: soft kick, claps on 2 and 4, a shaker on every eighth
            out += [(o, .2, 36, 78), (o + 2, .2, 36, 70), (o + 2.5, .2, 36, 52), (o + 1, .2, 39, 92), (o + 3, .2, 39, 92)]
            out += [(o + k * 0.5, .1, 70, 100 if k % 2 else 78) for k in range(8)]
            out += [(o + 3.5, .1, 76, 105)] if bar % 2 else [(o + 1.5, .1, 76, 90)]
            if fill:
                out += [(o + 3.5, .1, 39, 80), (o + 3.75, .1, 39, 86)]
        elif style == "shop":  # swung woodblock and claves, a soft kick, a small shaker
            out += [(o, .2, 36, 66), (o + 2, .2, 36, 60), (o + 1, .1, 75, 110), (o + 3, .1, 75, 110)]
            out += [(o + k + 0.5 + swing, .1, 76, 95) for k in range(4)]
            out += [(o + k * 0.5 + (swing if k % 2 else 0), .1, 82, 120 if k % 2 else 100) for k in range(8)]
        elif style == "explore":  # walking: kick on 1 and the and of 2, claps soft, claves on the off-beats
            out += [(o, .2, 36, 74), (o + 1.5, .2, 36, 58), (o + 2, .2, 36, 66), (o + 1, .2, 39, 76), (o + 3, .2, 39, 76)]
            out += [(o + k * 0.5, .1, 69 if k % 2 else 70, 90) for k in range(8)]
            out += [(o + 1.5, .1, 75, 95), (o + 3.5, .1, 75, 95)]
            if fill:
                out += [(o + 3, .1, 76, 100), (o + 3.25, .1, 76, 95), (o + 3.5, .1, 77, 105)]
        elif style == "dark":  # a heartbeat on the log drum, a slow shaker breath
            out += [(o, .3, 77, 100), (o + 0.5, .3, 77, 78)]
            if bar % 2:
                out += [(o + 2, .5, 69, 90)]
        elif style in ("gm", "gm_soft"):  # a plain kit (Undertale's STANDARD 1): kick, snare, eighth hats, a tom fill
            soft = style == "gm_soft"
            sn = 37 if soft else 38
            out += [(o, .2, 36, 80), (o + 2, .2, 36, 72), (o + 1, .2, sn, 84), (o + 3, .2, sn, 88)]
            out += [(o + k * 0.5, .1, 42, 62 if k % 2 else 78) for k in range(8)]
            if fill and not soft:
                out += [(o + 3 + k * 0.25, .2, [50, 48, 47, 45][k], 86) for k in range(4)]
        elif style == "night":  # a triangle at the top of every four (3/4) bars
            if bar % 4 == 0:
                out += [(bar * 3, .5, 81, 70)]
        elif style == "boss":  # driving but bouncy: claps on the snare, a tom run into every 4th bar
            out += [(o, .2, 36, 105), (o + 1.5, .2, 36, 90), (o + 2, .2, 36, 100), (o + 1, .2, 38, 96), (o + 3, .2, 38, 100),
                    (o + 1, .2, 39, 100), (o + 3, .2, 39, 100)]
            out += [(o + k * 0.5, .1, 42, 70 if k % 2 else 85) for k in range(8)]
            out += [(o + k * 0.5 + 0.25, .1, 70, 90) for k in range(8)]
            if bar % 4 == 3:
                out += [(o + 3 + k * 0.25, .2, [50, 48, 47, 45][k], 95) for k in range(4)]
    return out


# ---- the themes: name -> (bpm, beats, meter, {instrument set: ([(instrument, notes, gain dB)], description)})
# Two instrument sets per theme, same notes: "Toybox" (real toy-band instruments, no marimba) and "Undertale" (a plain
# General MIDI soundfont, chip pulses and a GM kit, after docs/UNDERTALE_MUSIC_RESEARCH.md).
def themes():
    T = {}
    up = 2  # Daytime's second half lifted a whole step (C -> D)
    both = lambda f: f() + [(b + 32, l, p, v) for b, l, p, v in f(up)]  # noqa: E731
    T["01 Main - Daytime"] = (132, 64, 4, {
        "Toybox": ([
            ("ekey:toy", melody(MAIN, 0, 100), -1), ("sfz:glockenspiel", melody(MAIN, 24, 80, every=2), -12),
            ("sfz:recorder", at(melody(MAIN, 12 + up, 92), 32), -2),
            ("sfz:xylophone", at(melody(MAIN, 12 + up, 80, every=2), 32), -9),
            ("gtr:sfz:ukulele", both(lambda s=0: chords(MAIN_CHORDS, "strum", s, 60, 80)), -6),
            ("sfz:strings_pizz", at(chords(MAIN_CHORDS, "offbeat", up, 67, 70), 32), -14),
            ("sfz:basses_pizz", both(lambda s=0: bass(MAIN_CHORDS, "hop", s)), -4), ("kit:cozy", drums(16, "cozy"), -7)],
            "Toy piano with a glockenspiel on top, then a whole step up on recorder and xylophone; strummed ukulele, "
            "pizzicato strings and basses, claps, shaker and woodblock."),
        "Undertale": ([
            ("gm:piano", melody(MAIN, 0, 100), -1), ("gm:glockenspiel", melody(MAIN, 12, 84, every=2), -12),
            ("synth:chip_pulse", at(melody(MAIN, 12 + up, 96), 32), -6),
            ("gm:vibraphone", at(melody(MAIN, up, 80, every=2), 32), -10),
            ("gm:pizzicato", both(lambda s=0: chords(MAIN_CHORDS, "offbeat", s, 60, 72)), -10),
            ("gm:synth_bass", both(lambda s=0: bass(MAIN_CHORDS, "hop", s, 88)), -5), ("gm:kit:standard", drums(16, "gm"), -8)],
            "Snowdin-style: GM piano with a glockenspiel, then a 25% pulse lead and vibraphone a whole step up; "
            "pizzicato off-beats, a synth bass, the standard GM kit.")})
    T["02 Shop - Menu"] = (112, 32, 4, {
        "Toybox": ([
            ("sfz:xylophone", melody(MAIN, 12, 90, swing=0.16), -1),
            ("sfz:accordion", chords(MAIN_CHORDS, "offbeat", 0, 55, 60, 0.16), -9),
            ("sfz:tuba_stac", bass(MAIN_CHORDS, "hop", vel=84), -6), ("kit:cozy", drums(8, "shop", 0.16), -10)],
            "Swung and relaxed: soft xylophone, accordion off-beats, an oom-pah tuba, woodblock, claves, a small shaker."),
        "Undertale": ([
            ("sfz:clarinet", melody(MAIN, 0, 92), -2), ("gm:glockenspiel", melody(MAIN, 12, 80, every=3), -13),
            ("gm:pizzicato", chords(MAIN_CHORDS, "offbeat", 0, 60, 70), -10),
            ("gm:slow_strings", chords(MAIN_CHORDS, "held", low=55, vel=50), -17),
            ("gm:synth_bass", bass(MAIN_CHORDS, "hop", vel=86), -6), ("gm:kit:standard", drums(8, "gm_soft"), -12)],
            "Like Undertale's Shop: clarinet lead, a few glockenspiel notes, pizzicato, slow strings, synth bass.")})
    T["03 Night"] = (88, 24, 3, {
        "Toybox": ([
            ("ekey:musicbox", melody(waltz(MAIN), 12, 84), -2),
            ("sfz:celesta_real", melody(waltz(MAIN), 0, 70, every=2), -10),
            ("sfz:folk_harp", chords(MAIN_CHORDS, "waltz", 0, 60, 58, bar_len=3), -7),
            ("sfz:violins", chords(MAIN_CHORDS, "held", low=55, vel=40, bar_len=3), -19), ("kit:cozy", drums(8, "night"), -18)],
            "A slow waltz (3/4, like Tomodachi Life's night map): music box and celesta, folk harp, soft strings."),
        "Undertale": ([
            ("gm:music_box", melody(waltz(MAIN), 12, 90), -1),
            ("gm:nylon_guitar", chords(MAIN_CHORDS, "waltz", 0, 55, 62, bar_len=3), -6),
            ("gm:slow_strings", chords(MAIN_CHORDS, "held", low=55, vel=45, bar_len=3), -18)],
            "Like Undertale's Home: GM music box over a nylon guitar waltz and slow strings, no drums.")})
    T["04 Darkness - Cave"] = (76, 32, 4, {
        "Toybox": ([
            ("sfz:kalimba", melody(SECOND, -12, 88), -2), ("sfz:ocarina", melody(SECOND, 12, 70, every=3), -12),
            ("sfz:cellos", bass(SECOND_CHORDS, "long", 0, 70), -8),
            ("sfz:violins", chords(SECOND_CHORDS, "held", low=52, vel=35), -20), ("kit:cozy", drums(8, "dark"), -10)],
            "Low and careful in A minor: kalimba, a distant ocarina, cellos, a log-drum heartbeat."),
        "Undertale": ([
            ("gm:sine_lead", melody(SECOND, 0, 84), -4), ("gm:sine_lead", melody(SECOND, 12, 60), -14),
            ("gm:piano", chords(SECOND_CHORDS, "held", low=52, vel=50), -12),
            ("synth:chip_triangle", bass(SECOND_CHORDS, "long", 12, 80), -6),
            ("gm:strings", chords(SECOND_CHORDS, "held", low=57, vel=40), -19)],
            "Ruins-style: a sine 'flute' on two octaves, soft piano chords, a triangle-wave bass, strings.")})
    T["05 Boss battle"] = (150, 32, 4, {
        "Toybox": ([
            ("sfz:xylophone_hard", melody(SECOND, 12, 100), -3), ("sfz:recorder", melody(SECOND, 12, 80, every=2), -12),
            ("sfz:trumpet_stac", chords(SECOND_CHORDS, "stab", low=57, vel=96), -9),
            ("sfz:tuba_stac", bass(SECOND_CHORDS, "drive", vel=96), -4), ("kit:cozy", drums(8, "boss"), -6)],
            "Fast in A minor: hard xylophone lead, brass stabs, a driving tuba, drums with claps and a tom run."),
        "Undertale": ([
            ("synth:chip_pulse", melody(SECOND, 0, 100), -5), ("synth:chip_thin", melody(SECOND, 12, 80), -14),
            ("gm:xylophone", melody(SECOND, 12, 86, every=2), -12),
            ("gm:brass_section", chords(SECOND_CHORDS, "stab", low=57, vel=92), -11),
            ("gm:tuba", bass(SECOND_CHORDS, "drive", vel=96), -5), ("gm:kit:standard", drums(8, "boss"), -6)],
            "Bonetrousle-style: 25% pulse lead with a 12.5% pulse an octave up, xylophone, brass stabs, tuba, GM kit.")})
    T["06 Exploring"] = (116, 32, 4, {
        "Toybox": ([
            ("sfz:recorder", melody(to_major(SECOND), 12, 90), -3),
            ("sfz:glockenspiel", melody(to_major(SECOND), 12, 78, every=2), -12),
            ("gtr:sfz:acoustic_guitar", chords(MAIN_CHORDS, "strum", low=52, vel=74), -8),
            ("sfz:basses_pizz", bass(MAIN_CHORDS, "hop"), -5), ("kit:cozy", drums(8, "explore"), -9)],
            "The second melody in major: recorder lead, glockenspiel answers, strummed acoustic guitar, claves, shaker."),
        "Undertale": ([
            ("gm:vibraphone", melody(to_major(SECOND), 0, 96), -1),
            ("gm:xylophone", melody(to_major(SECOND), 12, 80, every=2), -11),
            ("gm:pizzicato", chords(MAIN_CHORDS, "offbeat", 0, 60, 70), -10),
            ("gm:piano", chords(MAIN_CHORDS, "held", low=55, vel=45), -15),
            ("gm:synth_bass", bass(MAIN_CHORDS, "hop"), -6), ("gm:kit:standard", drums(8, "gm"), -10)],
            "Snowdin Town-style: vibraphone and xylophone, pizzicato, soft piano, synth bass, the standard GM kit.")})
    return T


def jingles():
    win = [(0, .25, 67), (.25, .25, 72), (.5, .25, 76), (.75, 1.25, 79), (2.25, .25, 77), (2.5, .25, 79), (2.75, 2, 84)]
    lose = [(0, .5, 72), (.5, .5, 71), (1, .5, 69), (1.5, 1, 68), (2.5, 2.5, 64)]
    W = lambda shift, vel: [(b, l, p + shift, vel) for b, l, p in win]  # noqa: E731
    return {
        "07 Victory jingle": (120, 0, 4, {
            "Toybox": ([
                ("sfz:xylophone_hard", W(0, 100), 0), ("sfz:glockenspiel", W(12, 80), -10),
                ("gtr:sfz:ukulele", [(t, .4 if t < 2.75 else 2, p, 84) for t in (.75, 2.75) for p in (60, 64, 67, 72)], -6),
                ("kit:cozy", [(2.75, .2, 49, 90), (2.75, .2, 36, 90), (.75, .2, 39, 90), (2.75, .2, 39, 100)], -8)],
                "Hard xylophone and glockenspiel, a ukulele strum, claps and a cymbal."),
            "Undertale": ([
                ("synth:chip_pulse", W(0, 100), -2), ("synth:chip_triangle", W(-24, 90), -6),
                ("gm:piano", [(2.75, 2, p, 80) for p in (60, 64, 67, 72)], -8),
                ("gm:kit:standard", [(2.75, .2, 49, 100), (2.75, .2, 36, 100)], -9)],
                "A pulse-wave fanfare over a triangle bass, a piano chord and a crash.")}),
        "08 Game over jingle": (90, 0, 4, {
            "Toybox": ([
                ("sfz:clarinet", [(b, l, p - 12, 90) for b, l, p in lose], 0),
                ("sfz:bassoon_stac", [(b, min(l, .5), p - 24, 80) for b, l, p in lose], -10),
                ("sfz:accordion", [(2.5, 2.5, p, 60) for p in (57, 60, 64)], -9)],
                "A sliding-down clarinet with a bassoon below, over a held accordion chord."),
            "Undertale": ([
                ("gm:piano", [(b, l, p, 84) for b, l, p in lose], 0),
                ("gm:slow_strings", [(1.5, 3.5, p, 60) for p in (57, 60, 64)], -10),
                ("gm:music_box", [(2.5, 2.5, 76, 70)], -12)],
                "A falling piano line over slow strings, a music-box note at the end.")}),
        **rarity_jingles()}


# rarity jingles get louder up the ladder (the loops and win / lose stay at LEVEL_DB)
LEVELS = {"09 Rarity - Common": -21.0, "10 Rarity - Rare": -18.5, "11 Rarity - Legendary": -16.0}


def rarity_jingles():
    """Found-an-item jingles, more exciting per tier, all built on the main melody's opening hop (G E G A):
    Common a two-note blip, Rare the hop climbing to a chord with a triangle, Legendary a snare roll into a fanfare
    with a chord walk (C F G C), a glockenspiel sparkle run and a crash."""
    blip = [(0, .25, 79), (.25, 1, 84)]
    rare = [(0, .25, 67), (.25, .25, 64), (.5, .25, 67), (.75, .25, 69), (1, .25, 72), (1.25, .25, 76), (1.5, 1.5, 79)]
    leg = [(2, .5, 67), (2.5, .5, 72), (3, .5, 76), (3.5, 1, 79), (4.5, .25, 77), (4.75, .25, 79), (5, .5, 81),
           (5.5, .5, 83), (6, 3, 84)]
    walk = [(2, 2.5, "C"), (4.5, .5, "F"), (5, 1, "G"), (6, 3, "C")]
    N = lambda notes, shift=0, vel=100: [(b, l, p + shift, vel) for b, l, p in notes]  # noqa: E731
    chord = lambda low, vel, short=False: [(b, .4 if short else l, p, vel) for b, l, n in walk for p in voicing(n, 0, low)]  # noqa: E731
    roots = [(b, l, 36 + ROOT[n] + (12 if n != "C" or b < 6 else 0), 96) for b, l, n in walk]
    roll = [(k * 0.125, .1, 38, int(40 + 60 * k / 16)) for k in range(16)]  # 16 thirty-seconds, crescendo
    sparkle = [(6 + k * 0.125, .3, p) for k, p in enumerate((84, 86, 88, 91, 93, 96, 100, 103))]
    return {
        "09 Rarity - Common": (120, 0, 4, {
            "Toybox": ([("sfz:glockenspiel", N(blip, 0, 84), 0), ("sfz:ukulele", [(.25, 1, 72, 80)], -8),
                        ("kit:cozy", [(0, .1, 82, 110)], -14)],
                       "A two-note glockenspiel blip with a ukulele pluck."),
            "Undertale": ([("gm:music_box", N(blip, 0, 90), 0), ("synth:chip_triangle", [(.25, .6, 60, 80)], -10)],
                          "A two-note music-box blip over a triangle-wave note.")}),
        "10 Rarity - Rare": (132, 0, 4, {
            "Toybox": ([("sfz:xylophone", N(rare, 12, 100), 0), ("sfz:glockenspiel", N(rare, 24, 76), -12),
                        ("gtr:sfz:ukulele", [(1.5, 1.5, p, 86) for p in (60, 64, 67, 72)], -6),
                        ("kit:cozy", [(1.5, .5, 81, 110), (1.5, .2, 54, 100), (1.5, .2, 36, 70)], -9)],
                       "The main melody's hop climbing on xylophone and glockenspiel to a ukulele chord and a triangle."),
            "Undertale": ([("synth:chip_pulse", N(rare, 12, 100), -2), ("gm:glockenspiel", N(rare, 12, 76), -12),
                           ("gm:pizzicato", [(1.5, 1, p, 90) for p in (48, 60, 64, 67)], -8),
                           ("gm:kit:standard", [(1.5, .5, 81, 100), (1.5, .2, 49, 64)], -10)],
                          "The hop climbing on a pulse wave and glockenspiel to a pizzicato chord and a triangle.")}),
        "11 Rarity - Legendary": (120, 0, 4, {
            "Toybox": ([("sfz:xylophone_hard", N(leg, 12, 104), -1), ("sfz:recorder", N(leg, 12, 92), -6),
                        ("sfz:glockenspiel", N(sparkle, 0, 84), -8),
                        ("gtr:sfz:ukulele", chord(60, 90, short=True), -6), ("sfz:tuba", roots, -5),
                        ("kit:cozy", roll + [(6, .2, 49, 110), (6, .2, 36, 110), (6, .2, 39, 110), (6, .5, 83, 110),
                                             (2, .2, 49, 80)], -6)],
                       "A snare roll, then a fanfare on hard xylophone and recorder over ukulele and tuba (C F G C), "
                       "a glockenspiel sparkle, sleigh bells and a crash."),
            "Undertale": ([("synth:chip_pulse", N(leg, 12, 104), -3), ("synth:chip_thin", N(leg, 24, 80), -14),
                           ("gm:brass_section", chord(55, 96), -8), ("gm:glockenspiel", N(sparkle, -12, 90), -8),
                           ("synth:chip_triangle", roots, -6), ("gm:timpani", [(k * 0.25, .25, 43, 50 + 6 * k) for k in range(8)]
                                                               + [(6, 1, 36, 120)], -8),
                           ("gm:kit:standard", roll + [(6, .2, 49, 120), (6, .2, 36, 110)], -7)],
                          "A drum and timpani roll, then a pulse-wave fanfare with brass chords (C F G C), a triangle "
                          "bass, a glockenspiel sparkle and a crash.")}),
    }


def render(parts, bpm, beats, loop, level_db=LEVEL_DB):
    spb = 60 / bpm
    total = beats * spb * (3 if loop else 1) + 3.0
    mix = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(1)
    for inst, notes, gain in parts:
        ns = [(b * spb, max(0.05, l * spb), p, v) for b, l, p, v in notes]
        if loop:
            ns += [(t + k * beats * spb, l, p, v) for k in (1, 2) for t, l, p, v in ns]
        if callable(inst):  # a synth defined by the calling script: f(notes in seconds, total seconds) -> (2, n)
            y = np.asarray(inst(ns, total), np.float32)
        elif inst.startswith("ekey:"):  # the synthesized keyboards come from the Blocks studio's sample renders
            import soundfile as sf

            y = np.zeros_like(mix)
            for t, l, p, v in ns:
                smp, _ = sf.read(B.render_sample(inst, int(p), 110 if v >= 88 else 64))
                smp = smp.T.astype(np.float32)
                n = min(smp.shape[1], int((l + 0.25) * SR))
                env = np.ones(n, np.float32)
                cut = int(l * SR)
                if cut < n:
                    env[cut:] = np.linspace(1, 0, n - cut)
                i = int(t * SR)
                y[:, i:i + n] += smp[:, :n] * env * (v / 110)
        elif inst.startswith("gm:"):  # General MIDI from GeneralUser GS ("gm:square_lead", "gm:kit:tr808")
            beat_notes = [(b + k * beats, l, p, v) for k in ((0, 1, 2) if loop else (0,)) for b, l, p, v in notes]
            y = R.render_track(Track(inst, "lead", inst[3:], beat_notes), bpm, total, rng)
        else:
            y = I.render(K.register(inst), ns, total, rng)
            y = np.asarray(y, np.float32)
            if y.ndim == 1:
                y = np.stack([y, y])
        y = y[:, : mix.shape[1]]
        pk = np.abs(y).max() or 1.0
        mix[:, : y.shape[1]] += y / pk * 10 ** (gain / 20) * 0.5
    # same loudness for every file: levelled on the part that ships, the peaks caught by a limiter (run over the whole
    # render, before the loop is cut, so the limiter is already settled at the loop point)
    from pedalboard import Limiter

    a = int(round(beats * spb * SR))
    if not loop:  # a jingle ends where its last tail does
        nz = np.nonzero(np.abs(mix).max(axis=0) > 1e-4 * np.abs(mix).max())[0]
        mix = mix[:, : (nz[-1] + 1) if len(nz) else 1]
    part = (lambda x: x[:, a:2 * a]) if loop else (lambda x: x)
    raw, g = mix, 10 ** (level_db / 20) / (np.sqrt(np.mean(part(mix) ** 2)) + 1e-9)
    for _ in range(5):  # the limiter (JUCE's: it scales its threshold up to 0 dBFS) changes the level; settle on the target
        mix = Limiter(threshold_db=-3, release_ms=80)(raw * g, SR) * np.float32(10 ** (-1 / 20))  # ceiling -1 dBFS
        g *= 10 ** (level_db / 20) / (np.sqrt(np.mean(part(mix) ** 2)) + 1e-9)
    keep = part(mix)
    if loop:  # the middle of three passes: it starts with the first pass's tails, so it loops without a gap; its
        # first 20 ms fade in from what followed its own end (the third pass's start), so the loop point is seamless
        # even where a part's timing is humanised differently on each pass
        f = int(0.02 * SR)
        r = np.linspace(0, 1, f, dtype=np.float32)
        keep = keep.copy()
        keep[:, :f] = keep[:, :f] * r + mix[:, 2 * a:2 * a + f] * (1 - r)
        mix = keep
    else:
        f = min(int(0.02 * SR), mix.shape[1])
        mix[:, -f:] *= np.linspace(1, 0, f)
    return mix


def check(y, loop):
    """RMS (dBFS), peak (dBFS) and, for loops, the jump across the loop point relative to the track's usual
    sample-to-sample step (99th percentile); near 1 or below = no click."""
    rms = 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-12)
    pk = 20 * np.log10(np.abs(y).max() + 1e-12)
    jump = None
    if loop:
        step = np.percentile(np.abs(np.diff(y, axis=1)), 99)
        jump = float(np.abs(y[:, 0] - y[:, -1]).max() / (step + 1e-12))
    return round(float(rms), 1), round(float(pk), 1), None if jump is None else round(jump, 2)


def midi(parts, bpm, meter, path):
    pm = pretty_midi.PrettyMIDI(initial_tempo=bpm)
    pm.time_signature_changes.append(pretty_midi.TimeSignature(meter, 4, 0))
    spb = 60 / bpm
    for inst, notes, _ in parts:
        name = inst if isinstance(inst, str) else inst.__name__
        ins = pretty_midi.Instrument(program=0, is_drum=name.startswith(("kit:", "gm:kit:")),
                                     name=name.split(":")[-1].split("@")[0])
        for b, l, p, v in notes:
            ins.notes.append(pretty_midi.Note(int(v), int(p), b * spb, (b + l) * spb))
        pm.instruments.append(ins)
    pm.write(str(path))


def page(info):
    rows = []
    for name in dict.fromkeys(i["theme"] for i in info):
        vs = [i for i in info if i["theme"] == name]
        v0 = vs[0]
        players = "".join(
            f'<div><b>{html.escape(i["set"])}</b> <span class="m">{html.escape(i["desc"])}</span><br>'
            f'<audio controls{" loop" if i["loop"] else ""} src="{html.escape(i["file"])}.ogg"></audio></div>' for i in vs)
        rows.append(f'<tr><td><b>{html.escape(name[3:])}</b><br><span class="m">{v0["bpm"]} BPM'
                    f'{" (3/4)" if v0["meter"] == 3 else ""}, {v0["seconds"]} s{" loop" if v0["loop"] else ""}</span></td>'
                    f'<td>{players}</td><td></td></tr>')
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Cozy game music</title>\n<style>body{font:15px/1.5 system-ui;background:#f6f4ef;color:#1d1c1a;'
            'max-width:980px;margin:24px auto;padding:0 16px}\n@media (prefers-color-scheme:dark){body{background:#161513;'
            'color:#ece8df}td{border-color:#38352f!important}}\ntable{border-collapse:collapse;width:100%}td{border:1px solid '
            '#ddd8cc;padding:8px;vertical-align:top}td div{margin-bottom:10px}.m{color:#888;font-size:.9em}'
            'audio{width:300px;max-width:100%}</style>\n'
            '<h1>Cozy game music</h1><p class="m">Two melodies in different moods, each theme in two instrument sets with '
            'the same notes: <b>Toybox</b> (toy piano, glockenspiel, recorder, ukulele, accordion, hand percussion; '
            'research: docs/COZY_MUSIC_RESEARCH.md) and <b>Undertale</b> (a plain General MIDI soundfont, chip pulse waves, '
            'a standard drum kit; research: docs/UNDERTALE_MUSIC_RESEARCH.md). The players loop like the game would. '
            'Files (.ogg) upload straight to Roblox (set the Sound\'s Looped = true for the themes); all are levelled to the '
            'same loudness. The .mid next to each opens in Blocks (Song &#9662; &rarr; Import MIDI).</p>\n'
            '<table><tr><th>Theme</th><th>Listen</th><th>Your note</th></tr>' + "".join(rows) + '</table>\n')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.*"):  # files from earlier versions of the set (names without an instrument set)
        if old.suffix in (".ogg", ".mid") and " - Toybox" not in old.stem and " - Undertale" not in old.stem:
            old.unlink()
    info = []
    for name, (bpm, beats, meter, sets) in {**themes(), **jingles()}.items():
        loop = bool(beats)  # themes have a fixed length and loop; jingles (length 0 = as long as their notes) play once
        for set_name, (parts, desc) in sets.items():
            n = beats or max(b + l for _, ns, _ in parts for b, l, p, v in ns) + 1
            y = render(parts, bpm, n, loop, LEVELS.get(name, LEVEL_DB))
            file = f"{name} - {set_name}"
            write_audio(y, OUT / f"{file}.ogg")
            midi(parts, bpm, meter, OUT / f"{file}.mid")
            rms, pk, jump = check(y, loop)
            info.append({"theme": name, "set": set_name, "file": file, "bpm": bpm, "meter": meter,
                         "seconds": round(y.shape[1] / SR, 1), "loop": loop, "desc": desc, "rms_db": rms, "peak_db": pk,
                         "loop_jump": jump})
            print(file, bpm, "BPM", round(y.shape[1] / SR, 1), "s", "rms", rms, "peak", pk, "loop jump", jump, flush=True)
    (OUT / "info.json").write_text(json.dumps(info, indent=1))
    (OUT / "index.html").write_text(page(info), encoding="utf-8")
