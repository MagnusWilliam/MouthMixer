"""Cozy game music (Tomodachi Life / Bee Swarm Simulator feel) for small Roblox games: two melodies, many moods.
Toy-like instruments (vibraphone, music box, celesta, toy piano, pizzicato strings, flute, harp), light percussion,
major keys for the happy themes, the second melody in minor for the dark ones. Every theme is a seamless loop (rendered
twice; the second pass carries the first pass's tails into its start), plus two short jingles. Also writes each
theme's MIDI (open it in Blocks with Song > Import MIDI to change it).
Usage: python tools/cozy_music.py [out folder]
"""
import json
import sys
from pathlib import Path

import numpy as np
import pretty_midi

from mouthmixer.app import blocks as B  # the synthesized keyboards (celesta, music box, toy piano, vibes, bells)
from mouthmixer.arrange import instruments as I
from mouthmixer.arrange import styles  # noqa: F401
from mouthmixer.arrange.render import write_audio
from mouthmixer.studio import refkit as K

SR = 44100
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "listening" / "cozy-game-music"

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


def chords_at(prog):
    """[(start beat, length, name)] for 8 bars."""
    out = []
    for bar, c in enumerate(prog):
        names = c.split()
        for k, n in enumerate(names):
            ln = 4 / len(names)
            out.append((bar * 4 + k * ln, ln, n))
    return out


def to_major(notes):  # the second melody in C major (Exploring): A minor degrees moved to C major, G#->G
    m = {69: 72, 72: 76, 71: 74, 64: 67, 67: 71, 74: 77, 76: 79, 65: 69, 68: 71}
    return [(b, l, m.get(p, p + 3)) for b, l, p in notes]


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


def bass(prog, pattern="hop", shift=0, vel=92):
    out = []
    for st, ln, n in chords_at(prog):
        r = 36 + (ROOT[n] + shift) % 12
        if pattern == "hop":  # bouncy root - fifth eighths with rests
            for k in range(int(ln * 2)):
                if k % 2 == 0:
                    out.append((st + k * 0.5, 0.35, r if k % 4 == 0 else r + 7, vel))
        elif pattern == "drive":
            for k in range(int(ln * 2)):
                out.append((st + k * 0.5, 0.4, r + (12 if k % 4 == 3 else 0), vel))
        elif pattern == "long":
            out.append((st, ln * 0.95, r, vel - 10))
    return out


def chords(prog, style="offbeat", shift=0, low=60, vel=64):
    out = []
    for st, ln, n in chords_at(prog):
        ps = sorted(low + (t + shift - low) % 12 for t in TONES[n])
        if style == "offbeat":  # ukulele-ish chops on the off-beats
            for k in range(int(ln)):
                out += [(st + k + 0.5, 0.3, p, vel) for p in ps]
        elif style == "held":
            out += [(st, ln * 0.98, p, vel) for p in ps]
        elif style == "arp":  # harp / music-box arpeggio up and down
            seq = ps + [ps[0] + 12] + ps[::-1][1:]
            for k in range(int(ln * 2)):
                out.append((st + k * 0.5, 0.9, seq[k % len(seq)], vel))
    return out


def drums(bars=8, style="light"):
    out = []
    for bar in range(bars):
        o = bar * 4
        if style == "light":  # kick on 1 and 3, side stick on 2 and 4, soft shaker-like hats
            out += [(o, .2, 36, 80), (o + 2, .2, 36, 72), (o + 1, .2, 37, 70), (o + 3, .2, 37, 70)]
            out += [(o + k * 0.5, .1, 42, 50 if k % 2 else 62) for k in range(8)]
        elif style == "brush":
            out += [(o + 1, .2, 37, 55), (o + 3, .2, 37, 55)] + [(o + k * 0.5 + (0.08 if k % 2 else 0), .1, 42, 40) for k in range(8)]
        elif style == "boss":  # driving but bouncy, a tom run into every 4th bar
            out += [(o, .2, 36, 105), (o + 1.5, .2, 36, 90), (o + 2, .2, 36, 100), (o + 1, .2, 38, 100), (o + 3, .2, 38, 105)]
            out += [(o + k * 0.5, .1, 42, 70 if k % 2 else 85) for k in range(8)]
            if bar % 4 == 3:
                out += [(o + 3 + k * 0.25, .2, [50, 48, 47, 45][k], 95) for k in range(4)]
        elif style == "toms":  # darkness: a soft heartbeat
            out += [(o, .3, 45, 60), (o + 0.5, .3, 45, 45)]
    return out


# ---- the themes: bpm, then [(instrument, notes, gain dB)]
def themes():
    T = {}
    T["01 Main - Daytime"] = (116, [
        ("ekey:vibes", melody(MAIN), 0), ("sfz:violins_pizz", melody(MAIN, -12, 70, every=2), -10),
        ("sfz:piano@cyn", chords(MAIN_CHORDS, "offbeat"), -9), ("sfz:bass_finger@ptt", bass(MAIN_CHORDS, "hop"), -4),
        ("kit:muldjord", drums(8, "light"), -9)])
    T["02 Shop - Menu"] = (100, [
        ("ekey:musicbox", melody(MAIN, 12, 90, swing=0.12), -2), ("ekey:celesta", chords(MAIN_CHORDS, "arp", low=60, vel=55), -11),
        ("sfz:bass_finger@ptt", bass(MAIN_CHORDS, "hop", vel=80), -7), ("kit:muldjord", drums(8, "brush"), -12)])
    T["03 Night"] = (84, [
        ("ekey:celesta", melody(MAIN, 0, 80), -2), ("sfz:harp", chords(MAIN_CHORDS, "arp", low=55, vel=60), -7),
        ("sfz:violins", chords(MAIN_CHORDS, "held", low=55, vel=40), -18), ("sfz:cellos", bass(MAIN_CHORDS, "long", 12, 60), -14)])
    T["04 Darkness - Cave"] = (72, [
        ("ekey:bells", melody(SECOND, -12, 75, every=2), -6), ("sfz:cellos", bass(SECOND_CHORDS, "long", 0, 70), -8),
        ("sfz:violins", chords(SECOND_CHORDS, "held", low=52, vel=35), -18), ("kit:muldjord", drums(8, "toms"), -12)])
    T["05 Boss battle"] = (150, [
        ("sfz:trumpet_ff@ptt", melody(SECOND, 0, 100), -6), ("ekey:toy", melody(SECOND, 12, 80), -14),
        ("sfz:violins_spic@ptt", chords(SECOND_CHORDS, "arp", low=57, vel=80), -10),
        ("sfz:bass_finger@ptt", bass(SECOND_CHORDS, "drive"), -3), ("kit:unruly", drums(8, "boss"), -7)])
    T["06 Exploring"] = (108, [
        ("sfz:flute", melody(to_major(SECOND), 0, 90), -3), ("ekey:vibes", chords(MAIN_CHORDS, "offbeat", low=60, vel=55), -11),
        ("sfz:violins_pizz", bass(MAIN_CHORDS, "hop", 24, 70), -12), ("sfz:bass_finger@ptt", bass(MAIN_CHORDS, "hop"), -6),
        ("kit:muldjord", drums(8, "light"), -11)])
    return T


def jingles():
    win = [(0, .25, 67), (.25, .25, 72), (.5, .25, 76), (.75, 1.25, 79), (2.25, .25, 77), (2.5, .25, 79), (2.75, 2, 84)]
    lose = [(0, .5, 72), (.5, .5, 71), (1, .5, 69), (1.5, 1, 68), (2.5, 2.5, 64)]
    return {"07 Victory jingle": (120, [("ekey:vibes", [(b, l, p, 100) for b, l, p in win], 0),
                                       ("ekey:toy", [(b, l, p - 12, 80) for b, l, p in win], -8),
                                       ("sfz:piano@cyn", [(2.75, 2, p, 70) for p in (60, 64, 67, 72)], -6),
                                       ("kit:muldjord", [(2.75, .2, 49, 90), (2.75, .2, 36, 90)], -8)]),
            "08 Game over jingle": (90, [("ekey:celesta", [(b, l, p, 90) for b, l, p in lose], 0),
                                         ("sfz:cellos", [(2.5, 2.5, 40, 60)], -10)])}


def render(parts, bpm, beats, loop):
    spb = 60 / bpm
    total = beats * spb * (2 if loop else 1) + 3.0
    mix = np.zeros((2, int(total * SR)), np.float32)
    rng = np.random.default_rng(1)
    for inst, notes, gain in parts:
        ns = [(b * spb, max(0.05, l * spb), p, v) for b, l, p, v in notes]
        if loop:
            ns += [(t + beats * spb, l, p, v) for t, l, p, v in ns]
        if inst.startswith("ekey:"):  # the synthesized keyboards come from the Blocks studio's sample renders
            y = np.zeros_like(mix)
            for t, l, p, v in ns:
                import soundfile as sf

                smp, _ = sf.read(B.render_sample(inst, int(p), 110 if v >= 88 else 64))
                smp = smp.T.astype(np.float32)
                n = min(smp.shape[1], int((l + 0.25) * SR))
                env = np.ones(n, np.float32)
                cut = int(l * SR)
                if cut < n:
                    env[cut:] = np.linspace(1, 0, n - cut)
                i = int(t * SR)
                y[:, i:i + n] += smp[:, :n] * env * (v / 110)
        else:
            y = I.render(K.register(inst), ns, total, rng)
            y = np.asarray(y, np.float32)
            if y.ndim == 1:
                y = np.stack([y, y])
        y = y[:, : mix.shape[1]]
        pk = np.abs(y).max() or 1.0
        mix[:, : y.shape[1]] += y / pk * 10 ** (gain / 20) * 0.5
    if loop:  # the second pass: it starts with the first pass's tails, so it loops without a click or a gap
        a = int(beats * spb * SR)
        mix = mix[:, a:2 * a]
    else:
        nz = np.nonzero(np.abs(mix).max(axis=0) > 1e-4)[0]
        mix = mix[:, : (nz[-1] + 1) if len(nz) else 1]
    return mix / (np.abs(mix).max() + 1e-9) * 0.89


def midi(parts, bpm, path):
    pm = pretty_midi.PrettyMIDI(initial_tempo=bpm)
    spb = 60 / bpm
    for inst, notes, _ in parts:
        drum = inst.startswith("kit:")
        ins = pretty_midi.Instrument(program=0, is_drum=drum, name=inst.split(":")[-1].split("@")[0])
        for b, l, p, v in notes:
            ins.notes.append(pretty_midi.Note(int(v), int(p), b * spb, (b + l) * spb))
        pm.instruments.append(ins)
    pm.write(str(path))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    info = []
    for name, (bpm, parts) in {**themes(), **jingles()}.items():
        loop = "jingle" not in name
        beats = 32 if loop else max(b + l for _, ns, _ in parts for b, l, p, v in ns) + 1
        y = render(parts, bpm, beats, loop)
        write_audio(y, OUT / f"{name}.ogg")
        midi(parts, bpm, OUT / f"{name}.mid")
        info.append({"name": name, "bpm": bpm, "seconds": round(y.shape[1] / SR, 1), "loop": loop})
        print(name, bpm, "BPM", round(y.shape[1] / SR, 1), "s", flush=True)
    (OUT / "info.json").write_text(json.dumps(info, indent=1))
